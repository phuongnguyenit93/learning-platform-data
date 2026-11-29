# Content-Encoding và Transfer-Encoding: biểu diễn với truyền tải

## 1. Vì sao một body JSON có thể xuất hiện dưới nhiều dạng byte?

Client gửi yêu cầu tra cứu sản phẩm:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Encoding: gzip

```

Server có thể trả JSON không nén, JSON đã nén gzip, hoặc cùng những byte JSON/gzip ấy được chia thành nhiều HTTP/1.1 chunk. Nếu nhìn qua Network panel, bạn thậm chí có thể thấy `Content-Length` khác độ dài chuỗi JSON sau khi browser hiển thị.

**Có ba câu hỏi khác nhau:**

1. **Nội dung đó có ý nghĩa gì?** Ví dụ `Content-Type: application/json` xác định media type của representation.
2. **Representation đã được mã hóa/nén thế nào?** Ví dụ `Content-Encoding: gzip` cho biết content coding áp dụng lên representation.
3. **Các byte được phân định thành một HTTP message thế nào?** Trong HTTP/1.1, `Transfer-Encoding: chunked` là một transfer coding có vai trò message framing. Trong HTTP/2–3, đó là DATA/stream framing riêng.

> **Quy tắc trung tâm:** `Content-Encoding` mô tả **cách biểu diễn nội dung đã được mã hóa**; `Transfer-Encoding` mô tả **coding áp dụng trong quá trình truyền thông điệp ở một hop HTTP/1.1**, thường để xác định ranh giới bằng chunked. Hai field không đồng nghĩa, không thay thế nhau và không được cùng áp dụng bằng cách đoán.

Bài thuộc chương **Truyền nội dung** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu của module là hiểu hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản và kết nối, từ đó thực hành cache, redirect, content negotiation và chẩn đoán lỗi truyền tải đúng ngữ nghĩa.

### Sau bài học, bạn có thể

- Đọc đúng `Content-Type`, `Content-Encoding`, `Accept-Encoding`, `Transfer-Encoding`, `TE`, `Content-Length`.
- Mô tả **thứ tự áp dụng/gỡ nén và dechunk** khi content gzip được gửi bằng chunked.
- Giải thích vì sao `Content-Length` tính theo **byte content đã encode**, không tính theo số ký tự JSON đã giải nén.
- Phân biệt H1 chunked với HTTP/2–3 stream framing, không dùng chunked ở các phiên bản mới.
- Phân tích tác động của nén tới cache, ETag, `Vary`, byte ranges và gateway transformations.
- Viết client Java hoặc JavaScript nhận đúng representation, quan sát bằng `curl` và nhận biết lỗi gzip/truncation/bộ nhớ.

## 2. Đặt khái niệm đúng tầng: resource, representation, content và transfer

Giả sử hệ thống có sản phẩm `P-42`, được truy cập tại URI `https://api.shop.example/v1/products/P-42`.

- **Resource**: thông tin sản phẩm mà URI nhận diện.
- **Representation**: dạng thể hiện resource đã chọn, ví dụ một JSON document.
- **Media type**: `application/json`, cho bên nhận biết cách diễn giải JSON.
- **Content coding**: `gzip` nếu JSON representation được nén.
- **Transfer coding**: `chunked` nếu message HTTP/1.1 cần chia content ra các chunk để xác định điểm kết thúc.
- **Transport/security**: TCP/TLS của HTTP/1.1 hoặc QUIC của HTTP/3, không phải một trong hai HTTP field encoding phía trên.

| Tầng | Ví dụ | Điều nó trả lời |
|---|---|---|
| Nghiệp vụ | Sản phẩm `P-42` có giá 120000 | Dữ liệu đó có nghĩa gì? |
| Representation/media type | `{"id":"P-42","price":120000}`, `Content-Type: application/json` | Body là loại nội dung nào? |
| Content coding | `Content-Encoding: gzip` | Byte representation đã được mã hóa/nén thế nào? |
| Transfer coding H1 | `Transfer-Encoding: chunked` | Byte của HTTP/1.1 message được đóng khung thế nào? |
| Truyền thông | TCP segments, TLS records | Byte đi qua mạng ra sao? |

**Không có ánh xạ 1–1** giữa một HTTP chunk, một TCP packet và một business record. Một chunk có thể chứa nhiều dòng NDJSON; một ký tự UTF-8 có thể bị chia giữa hai chunk. HTTP parser phải gỡ transfer coding trước khi parser dữ liệu nghiệp vụ làm việc.

## 3. `Content-Encoding` là gì?

`Content-Encoding` chỉ ra content coding đã được áp dụng lên representation. Các content codings thường gặp:

| Coding | Mục đích | Lưu ý |
|---|---|---|
| `gzip` | Nén theo định dạng gzip | Phổ biến cho text/JSON |
| `br` | Brotli compression | Phổ biến cho nội dung web; tương thích tùy client |
| `deflate` | Định dạng deflate theo HTTP coding registry | Có khác biệt lịch sử về triển khai; dùng đúng chuẩn/thư viện |
| `zstd` | Zstandard content coding khi các phía hỗ trợ | Không được giả định mọi HTTP client đều hiểu |
| `identity` | Không áp dụng content coding | Chủ yếu gặp trong negotiation; thông thường **không cần** phát `Content-Encoding: identity` |

Ví dụ server chọn JSON gzip:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 135

[135 byte gzip thực, không phải ký tự trong ngoặc vuông]
```

**Đây là response minh họa:** phần trong ngoặc vuông là lời chú thích, không phải 135 byte gzip thật. Khi nén, content truyền trên HTTP là byte gzip. Ứng dụng muốn đọc JSON cần giải mã content coding trước khi giải mã ký tự và parse JSON.

### Nén có làm đổi “loại nội dung” không?

Không theo cách một lập trình viên ứng dụng thường nghĩ. `Content-Type: application/json` vẫn mô tả media type JSON; `Content-Encoding: gzip` nói rằng bytes cần được **giải nén** để thu lại JSON representation cho parser.

Việc content coding là metadata của **representation** rất quan trọng với cache, validator và range requests. Một representation JSON đã gzip và cùng JSON không gzip có thể có byte sequences, content lengths và ETags khác nhau.

## 4. `Transfer-Encoding` là gì?

`Transfer-Encoding` biểu thị các **transfer codings đã được áp dụng cho message body** nhằm truyền nội dung đúng cách trên **HTTP/1.1**. Phổ biến nhất:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

```

Về byte, phần transfer-coded body là:

```text
5\r\nhello\r\n0\r\n\r\n
```

Phần này dài **15 byte**, còn content mà application nhận được sau dechunk chỉ có **5 byte** `hello`.

Chunked giúp bên nhận tìm ra **điểm kết thúc message** mà không cần biết trước tổng số content bytes. Một chunk có dạng `chunk-size` hệ 16 + CRLF + đúng N byte data + CRLF; last chunk size 0 và trailer section kết thúc báo body hoàn tất.

### Transfer coding không phải nội dung nghiệp vụ

- Chunk size `5` không phải một ký tự của content `hello`.
- CRLF của chunk framing không thuộc body text sau dechunk.
- Trailer fields là HTTP metadata cuối message, không phải những dòng JSON cuối.
- Receiver **không được parse JSON trực tiếp từ byte chunked thô** khi chưa gỡ transfer coding.

### Một transfer coding khác chunked có thể xuất hiện không?

Theo ngữ nghĩa HTTP/1.1, `Transfer-Encoding` có thể liệt kê nhiều coding, ví dụ `gzip, chunked`, khi các bên/hop hỗ trợ. Tuy nhiên, nén thường được ứng dụng web thể hiện bằng **`Content-Encoding: gzip`**, còn `Transfer-Encoding: chunked` đảm nhiệm framing. Không tự giả định `Transfer-Encoding: gzip` tương đương `Content-Encoding: gzip`.

## 5. Sơ đồ xuyên suốt: từ JSON đến bytes trên kết nối

```mermaid
flowchart TD
    A["Object sản phẩm trong ứng dụng"] --> B["Serialize thành JSON text"]
    B --> C["Encode ký tự thành UTF-8 bytes"]
    C --> D{"Content-Encoding được chọn?"}
    D -- "gzip" --> E["Nén content bytes → gzip representation"]
    D -- "Không nén" --> F["Content bytes dạng JSON"]
    E --> G{"HTTP version / cách truyền?"}
    F --> G
    G -- "HTTP/1.1 chunked" --> H["Tạo chunk-size, chunk-data, last chunk"]
    G -- "HTTP/1.1 length" --> I["Content-Length theo content bytes"]
    G -- "HTTP/2 hoặc HTTP/3" --> J["DATA frames và stream end"]
    H --> K["Transport: TCP / TLS"]
    I --> K
    J --> L["Transport theo phiên bản"]
```

Ở phía nhận, quy trình logic đi ngược lại:

```mermaid
flowchart LR
    A["Byte đã nhận"] --> B["HTTP parser xác định message/stream"]
    B --> C["Gỡ transfer coding nếu có (dechunk)"]
    C --> D["Content bytes theo Content-Encoding"]
    D --> E["Giải nén gzip/br nếu được chọn"]
    E --> F["Giải mã UTF-8"]
    F --> G["Parse JSON, CSV, HTML..."]
    G --> H["Validate schema và xử lý nghiệp vụ"]
```

Đây là sơ đồ **logic**: với H2/H3 không có chunked để gỡ; browser hoặc framework có thể tự giải nén trước khi trả `Response.body`/`InputStream`. Vì vậy hãy kiểm tra **API cụ thể cung cấp bytes ở tầng nào** trước khi tự giải nén lần nữa.

## 6. Ba response cho cùng nội dung: identity, gzip, gzip + chunked

Chọn JSON compact:

```json
{"id":"P-42","price":120000}
```

Chuỗi này có **28 byte UTF-8** nếu không có newline cuối, không serialize lại và không nén.

### Trường hợp A — representation không nén, HTTP/1.1 length

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28

{"id":"P-42","price":120000}
```

Parser H1 đọc đúng 28 byte content. JSON parser thấy cùng 28 byte ASCII sau bước framing.

### Trường hợp B — gzip và Content-Length

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: N

[N byte gzip thực]
```

Đây là **sơ đồ**: `N` phải được server thay bằng **một số nguyên thập phân thực**, còn dòng chú thích phải thay bằng byte gzip thực. N là độ dài **bytes sau gzip**, không phải 28 và không phải số ký tự của nội dung khi giải nén.

### Trường hợp C — gzip và chunked

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked

[chunk-size hex, các chunk-data chứa byte gzip, last chunk 0]
```

Đây cũng là sơ đồ, không phải raw message hoàn chỉnh. Server đã tạo content bytes gzip rồi áp dụng **chunked transfer coding**. Bên nhận dechunk trước, giải nén gzip sau, rồi mới parse JSON.

| Câu hỏi | A: JSON không nén | B: JSON gzip + CL | C: JSON gzip + chunked |
|---|---|---|---|
| `Content-Type` | `application/json` | `application/json` | `application/json` |
| `Content-Encoding` | Không có/identity | `gzip` | `gzip` |
| `Transfer-Encoding` | Không có | Không có | `chunked` |
| `Content-Length` | 28 | N = gzip bytes | **Không gửi** với TE |
| Điểm kết thúc body H1 | Đủ 28 byte | Đủ N byte gzip | Last chunk và trailer end |
| Byte đưa vào JSON parser | JSON sau framing | JSON sau giải nén | JSON sau dechunk + giải nén |

**Cùng resource không có nghĩa cùng representation bytes.** Con số N không nên đoán từ kích thước 28 byte ban đầu: độ dài gzip có overhead, cấu trúc mã hóa và có thể khác theo nội dung/implementation.

## 7. `Content-Length` đếm byte ở lớp nào?

Khi `Content-Length` được dùng để phân định content của một HTTP/1.1 message **không có `Transfer-Encoding`**, nó biểu thị **số octet của content hiện được gửi**. Nếu có `Content-Encoding`, content bytes này là representation đã áp dụng coding.

| Đối tượng đang đo | Có dùng để khai báo CL khi đã gzip? |
|---|---|
| Kích thước object Java/JavaScript trước serialization | **Không** |
| Số ký tự của JSON string | **Không** |
| Độ dài UTF-8 JSON chưa nén | **Không**, nếu thực gửi gzip |
| Độ dài gzip bytes sẽ đưa cho HTTP stack | **Có**, nếu CL phù hợp và framing dùng CL |
| Tổng chunk-size lines + CRLF + gzip chunks | **Không**; không khai báo CL cùng TE |
| Byte của TLS record/TCP segments | **Không** |

### Sai khác đặc biệt với tiếng Việt và emoji

```text
Sổ tay A5   = 9 UTF-16 code units, 11 byte UTF-8
😊           = 2 UTF-16 code units, 4 byte UTF-8
```

Ngay **trước bước gzip**, số byte UTF-8 có thể khác `String.length()` hoặc `string.length`. Sau bước gzip, số byte lại thay đổi. Do đó, nếu buộc phải tính một con số CL, hãy đo **byte array cuối cùng mà tầng HTTP coi là content**, không lấy một số ở bước trước rồi sao chép.

### Gzip stream chưa hoàn tất thì có biết N không?

Nếu nội dung được sinh và nén dần, server có thể **chưa biết tổng số byte gzip** trước khi gửi headers. Với HTTP/1.1, chunked là một cách framing hợp lệ cho trường hợp này. Buffer toàn bộ output chỉ để tính CL có thể tốn nhiều RAM và tăng độ trễ; streaming cần giới hạn, backpressure và xử lý hủy/timeout.

## 8. `Content-Encoding: gzip` khác `Transfer-Encoding: gzip`

Hai dòng sau **không có ngữ nghĩa giống nhau**:

```text
Content-Encoding: gzip
Transfer-Encoding: gzip
```

| Góc nhìn | `Content-Encoding: gzip` | `Transfer-Encoding: gzip` |
|---|---|---|
| Thuộc tầng | Representation/content coding | Transfer coding của message ở H1 |
| Mục đích | Mô tả representation đã gzip | Mô tả encoding áp dụng trong quá trình truyền |
| Tác động cache/validator | Quan trọng: representation được mã hóa | Không được coi là metadata biểu diễn lưu vĩnh viễn như CE |
| Liên hệ negotiation | `Accept-Encoding` | `TE` có ngữ nghĩa chấp nhận transfer codings |
| Thứ tự decode | Sau khi gỡ transfer coding | Trước khi giải `Content-Encoding` |
| Thực tế thường gặp | Rất phổ biến | Ít gặp; cần kiểm tra hỗ trợ hop |

Ví dụ khái niệm:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Transfer-Encoding: gzip, chunked

[chunked frames chứa bytes qua transfer gzip]
```

Với danh sách transfer codings trên, sender áp dụng `gzip` rồi `chunked`; receiver **dechunk trước rồi giải mã transfer gzip**. Đây không phải cách thay thế phổ quát cho `Content-Encoding: gzip`; client/gateway có thể không hỗ trợ transfer coding đó và phản hồi lỗi phù hợp.

**Không nên tự triển khai transfer gzip chỉ để nén JSON** trong các hệ thống tích hợp thông thường. Nén representation qua `Content-Encoding` và dùng framing đúng phiên bản HTTP rõ ràng, dễ tương thích và thuận tiện cho cache hơn.

## 9. Nhiều content codings: thứ tự trong header có ý nghĩa

HTTP cho phép biểu diễn chuỗi content codings. Nếu một representation đã được áp dụng `gzip` rồi `br`, metadata có thể thể hiện:

```http
Content-Encoding: gzip, br
```

Đọc từ trái sang phải là **thứ tự áp dụng coding** lên representation. Receiver phải **gỡ từ phải sang trái**: decode `br` trước, decode `gzip` sau. Đây là ví dụ học thuật về thứ tự; **đa số HTTP API không cần nén chồng hai lớp**.

```mermaid
flowchart LR
    A["JSON bytes"] -->|"Content coding gzip"| B["Gzip bytes"]
    B -->|"Content coding br"| C["Brotli bytes"]
    C -->|"Receiver decode br"| D["Gzip bytes"]
    D -->|"Receiver decode gzip"| E["JSON bytes"]
```

Nếu có transfer coding bên ngoài, receiver phải gỡ phần **transfer coding** trước chuỗi content codings. Không đổi thứ tự giải mã vì “gzip thường đứng trước”.

### Những lỗi chồng coding

- Field khai báo `Content-Encoding: gzip, br` nhưng thực tế chỉ có gzip.
- Gateway đã giải nén gzip nhưng vẫn chuyển tiếp header `Content-Encoding: gzip`.
- Client/browser tự giải nén, ứng dụng lại tạo `GZIPInputStream` trên bytes đã giải nén.
- Một lớp middleware nén lần hai nhưng không cập nhật metadata hoặc validator.

Các lỗi này thường biểu hiện thành `invalid gzip header`, lỗi decoder, dữ liệu có ký tự lạ hoặc JSON parser không hiểu payload.

## 10. Client chọn content coding bằng `Accept-Encoding`

Ví dụ client có thể gửi:

```http
GET /v1/reports/R-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Encoding: gzip, br

```

Server xem khả năng client hỗ trợ coding và chọn một representation đáp ứng các quy tắc của resource và content negotiation.

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: private, max-age=30
Content-Length: 135

[135 byte gzip thực]
```

Ở đây server chọn `gzip` chứ không bắt buộc chọn cả gzip và br. `Vary: Accept-Encoding` báo cache rằng request header này ảnh hưởng selected representation.

### Quality values và các ngoại lệ

```text
Accept-Encoding: br;q=1.0, gzip;q=0.6, identity;q=0.2
```

`q` là **trọng số chấp nhận** trong negotiation, không phải tỉ lệ nén. `q=0` biểu thị coding đó **không được chấp nhận**. Các trường hợp `*` và `identity` có quy tắc đặc biệt về khả năng chấp nhận representation không mã hóa; không nên viết server chỉ bằng phép `header.includes("gzip")` vì câu `gzip;q=0` vẫn chứa chữ gzip.

Nếu không thể cung cấp bất kỳ representation nào client chấp nhận, server có thể trả `406 Not Acceptable`; một số tình huống HTTP còn cho phép chọn cách xử lý khác theo chuẩn/chính sách. **Không mặc định cứ có `Accept-Encoding` là server phải nén**.

### `Accept-Encoding` và `Content-Encoding` thuộc hai chiều khác nhau

| Field | Ai thường gửi? | Ý nghĩa |
|---|---|---|
| `Accept-Encoding` | Client trong request | Coding client sẵn sàng nhận trong **response** |
| `Content-Encoding` | Server trong response | Coding **thực tế được áp dụng** lên response content |
| `Content-Encoding` trong request | Client nếu request content được mã hóa | Server cần hỗ trợ hoặc từ chối theo hợp đồng |
| `Accept-Encoding` trong response | Có thể xuất hiện theo ngữ nghĩa riêng khi server từ chối request content coding | Không phải chỉ thị “response vừa được gzip” |

Đừng đoán content coding bằng `Content-Type: application/json`. Header này mô tả media type, không nói dữ liệu trên dây đã nén hay chưa.

## 11. `TE` khác `Transfer-Encoding` và `Accept-Encoding`

Ba tên field dễ nhầm:

```http
Accept-Encoding: gzip
TE: trailers
Transfer-Encoding: chunked
```

| Field | Chức năng | Lưu ý phiên bản |
|---|---|---|
| `Accept-Encoding` | Negotiation cho **content coding** của representation | Dùng xuyên HTTP versions theo semantics |
| `TE` | Request field chỉ định transfer codings/trailers client chấp nhận | Với HTTP/2/3 chỉ có trường hợp rất hạn chế cho giá trị `trailers` |
| `Transfer-Encoding` | Transfer codings thực sự áp dụng vào H1 message | Không được gửi trong HTTP/2/3 |

Trong HTTP/1.1, `TE: trailers` liên quan khả năng xử lý trailer fields và được quản lý như thông tin của hop hiện tại. **Không** có nghĩa request/response đang được chunked; muốn biết thực sự có chunked phải xem `Transfer-Encoding`.

**Ghi nhớ:** `Accept-Encoding` **không** bật chunked. `Transfer-Encoding: chunked` **không** yêu cầu client chấp nhận gzip. Chúng phục vụ hai nhiệm vụ độc lập.

## 12. HTTP/1.1: tránh xung đột `Content-Length` và `Transfer-Encoding`

HTTP/1.1 sender **không được** tạo message chứa cả hai:

```text
Content-Length: 135
Transfer-Encoding: chunked
```

Đây chỉ là ví dụ **cặp header sai**, không phải request khai thác. Nếu cả hai xuất hiện, transfer coding có precedence trong các quy tắc nhận H1, nhưng message từ sender không hợp lệ và có thể là dấu hiệu nguy cơ phân tích ranh giới khác nhau qua proxy/origin.

### Tình huống đúng

| Cấu hình H1 | Hợp lệ về framing? | Lý do |
|---|---|---|
| `Content-Encoding: gzip` + `Content-Length: 135`, không TE | **Có**, nếu đúng 135 byte gzip | CL mô tả content bytes đã nén |
| `Content-Encoding: gzip` + `Transfer-Encoding: chunked`, không CL | **Có** | Chunked phân định gzip bytes được gửi |
| `Content-Encoding: gzip`, response close-delimited phù hợp | **Có thể** | Content kết thúc khi connection đóng; kém khả năng nhận ra truncation |
| `Transfer-Encoding: chunked` + `Content-Length: 135` | **Không** đối với sender | Hai cơ chế length cùng hiện diện |
| `Content-Length` trùng với giá trị khác nhau | **Không** | Framing mâu thuẫn; không đoán |
| Chunk-size 0 chưa có, connection đã đóng | **Không hoàn chỉnh** | Thiếu last chunk |

**Bảo mật:** proxy/gateway phải từ chối framing mơ hồ hoặc xử lý theo quy tắc đầy đủ; nếu chuyển tiếp message có TE, không được giữ CL nhận được. Parser nhiều hop xác định request boundary khác nhau có thể dẫn đến request desynchronization/smuggling.

## 13. Nén theo luồng: thời điểm `flush()` không tạo record boundary

Hãy tưởng tượng server có một báo cáo CSV lớn và nén gzip khi đang tạo:

```mermaid
sequenceDiagram
    participant A as Ứng dụng server
    participant G as Gzip encoder
    participant H as HTTP/1.1 stack
    participant C as HTTP client
    A->>G: Record CSV 1
    G->>H: Một phần gzip bytes
    H-->>C: Chunked DATA ở H1
    A->>G: Record CSV 2 và 3
    G->>H: Thêm gzip bytes
    H-->>C: Chunked DATA ở H1
    A->>G: Kết thúc content
    G->>H: Gzip footer/stream end
    H-->>C: Last chunk 0 + trailers nếu có
    Note over C: Dechunk → giải nén hoàn chỉnh → CSV parser
```

**Không có bảo đảm**:

- Một CSV row tương ứng một gzip block.
- Một gzip block tương ứng một HTTP chunk.
- Một lần `OutputStream.write()`/`flush()` tương ứng một TCP packet hay một lần `InputStream.read()`.
- Bất kỳ chunk nào riêng lẻ là một gzip stream hoàn chỉnh để tự giải nén.

Gzip có thể có checksum/trailer ở **cuối luồng nén**; nếu content bị cắt giữa chừng, decoder có thể phát hiện lỗi dù HTTP framing close-delimited đã quan sát EOF. Tuy nhiên không được xem chỉ một checksum như lời hứa mọi bản ghi nghiệp vụ đã được tạo đủ.

### Backpressure và giới hạn

Streaming có thể giảm bộ nhớ, nhưng cần giới hạn byte trước/sau giải nén, thời gian, số connection/stream, buffer và tốc độ sản sinh. Một client chậm có thể khiến server phải chờ; gzip encoder và HTTP writer cần tôn trọng backpressure, không tích lũy payload vô hạn trong RAM.

## 14. HTTP/2 và HTTP/3: có Content-Encoding, không có HTTP chunked

Ngữ nghĩa content coding của HTTP **không biến mất** khi nâng cấp phiên bản, nhưng transfer framing có thay đổi:

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Content-Type/Content-Encoding | Có | Có | Có |
| Accept-Encoding | Có | Có | Có |
| Content-Length | Có, điều khiển H1 framing khi áp dụng | Có thể có để kiểm tra lượng content | Có thể có để kiểm tra lượng content |
| `Transfer-Encoding: chunked` | **Có** cho message H1 thích hợp | **Không** | **Không** |
| Cách báo body end | CL, chunked, hoặc close và ngoại lệ | Stream framing + `END_STREAM` | QUIC stream kết thúc hợp lệ |
| Nhiều response đồng thời trên connection | Không multiplex kiểu H2/H3 | Có nhiều streams | Có nhiều streams |

Một response HTTP/2 hoàn toàn có thể có:

```text
:status: 200
content-type: application/json
content-encoding: gzip
content-length: 135

DATA frame(s): 135 byte gzip content
END_STREAM
```

Đây là ký hiệu **logic**, không phải raw wire dump. Không có chunk-size lines `5\r\n...0\r\n\r\n` trong các DATA frames H2.

### Gateway chuyển H2/H3 sang H1

Khi nhận bytes từ H2/H3 stream rồi gửi tới H1 origin, gateway phải tạo **H1 framing mới**: CL nếu biết tổng bytes, hoặc chunked nếu stream chưa biết trước. **Không** chuyển nguyên `Transfer-Encoding` từ một message H2/H3 hay giữ CL sai khi đã biến đổi content coding.

Nếu H2/H3 message có CL không khớp số content bytes, đó là malformed message theo quy tắc phiên bản; gateway **không** được coi như một representation bình thường rồi âm thầm sửa để forward.

## 15. Response không có body: vẫn có metadata Content-Encoding

Những response đặc biệt cần được xử lý **trước** khi quyết định đọc body theo CL/TE:

| Loại response | Có body hiện tại? | Ý nghĩa metadata |
|---|---|---|
| Response cho `HEAD` | **Không** | Content-Type/Encoding/Length có thể mô tả GET tương ứng |
| `1xx Informational` | **Không** | Thông tin tạm, có thể còn response cuối |
| `204 No Content` | **Không** | Thành công không content; không được gửi CL/TE |
| `304 Not Modified` | **Không** | Metadata cập nhật/xác nhận representation trong cache |
| `205 Reset Content` | **Không được tạo content** | Zero-length phải được biểu thị hợp lệ |
| `2xx` cho CONNECT truyền thống H1 | Không có body HTTP thông thường | Sau headers chuyển sang tunnel |

Ví dụ HEAD:

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept-Encoding: gzip

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 135
Vary: Accept-Encoding

```

Response HEAD **không gửi 135 byte gzip**. `Content-Encoding: gzip` mô tả selected representation của GET tương ứng, và CL nếu được gửi hợp lệ phải bằng byte length mà GET tương ứng đã có thể gửi.

Tương tự, `304` không có body mới; CL nếu có mô tả content length của `200 OK` tương ứng theo quy tắc, không phải N byte theo sau response `304`. **Không thử giải nén một body không tồn tại**.

## 16. Cache: `Vary: Accept-Encoding` và validator của biến thể nén

Một cache có thể lưu hai variants của cùng resource:

| Request | Response selected representation | Điểm khác |
|---|---|---|
| `Accept-Encoding: gzip` | `Content-Encoding: gzip` | Body gzip, length N |
| Client không chấp nhận gzip | Không Content-Encoding | Body JSON identity, length M |

Nếu server thực sự lựa chọn representation dựa trên `Accept-Encoding`, response thường cần:

```http
Vary: Accept-Encoding
```

Điều này bảo cache phân biệt các request headers ảnh hưởng lựa chọn representation. Nếu thiếu `Vary` phù hợp, cache có nguy cơ phục vụ variant không được client hỗ trợ.

### ETag cũng liên quan byte của representation

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
ETag: "p42-gzip-v7"
Vary: Accept-Encoding

[gzip content bytes]
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "p42-identity-v7"
Vary: Accept-Encoding

{"id":"P-42","price":120000}
```

Đây là **sơ đồ minh họa biến thể**, không phải response byte-for-byte hoàn chỉnh: phần gzip được diễn tả bằng lời và framing details được lược bỏ. Điểm cốt lõi: **strong ETag** không nên dùng giống hệt cho hai representation có bytes khác nhau chỉ vì nội dung nghiệp vụ trông giống nhau. Weak ETag có thể thể hiện sự tương đương ngữ nghĩa theo quy tắc weak comparison khi phù hợp.

### Cache-Control và Content-Encoding độc lập

`Cache-Control: no-store` yêu cầu không lưu theo các quy tắc cache; `no-cache` thường cho phép lưu nhưng đòi xác thực lại trước khi tái sử dụng. Nén gzip **không tự bật/tắt cache**, và chunked **không phải chỉ thị cache**.

Trong response `304 Not Modified`, metadata có thể phản ánh selected encoded representation đang được xác thực; client/cache dùng lại **body đã lưu phù hợp**, không cố giải nén body `304`.

## 17. Byte range và tải tiếp: dải byte thuộc representation nào?

Client có thể yêu cầu một phần tài nguyên:

```http
GET /v1/files/F-42 HTTP/1.1
Host: api.shop.example
Range: bytes=0-99
Accept-Encoding: identity

```

Ví dụ response khi server chấp nhận một dải:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-99/1000
Content-Length: 100

[100 byte của selected representation]
```

**Đây là sơ đồ:** dòng trong ngoặc không phải 100 byte thật. `Content-Length: 100` mô tả **body 100 byte của response hiện tại**; `Content-Range` mô tả dải 0–99 trong selected representation dài 1.000 byte.

### Tại sao nén làm range phức tạp?

Nếu selected representation được `Content-Encoding: gzip`, **byte ranges áp dụng lên representation bytes ở dạng encoded**, không trực tiếp lên vị trí byte của JSON/CSV sau giải nén. Vì vậy:

- Byte thứ 100 của gzip stream **không** tương ứng byte thứ 100 của JSON text.
- Một đoạn bytes gzip cắt từ giữa luồng thường **không giải nén độc lập** được.
- Client muốn resume download cần phối hợp `ETag`/validator và `If-Range` theo hợp đồng, không ghép dải thuộc các encoded variants khác nhau.
- Server có thể bỏ qua Range và trả `200 OK` với toàn representation trong một số điều kiện; client không được nối mù dữ liệu mới vào phần đã lưu.

**`Accept-Encoding: identity`** trong ví dụ thể hiện ý định lấy representation không content coding khi được server hỗ trợ; không phải bảo đảm tuyệt đối mọi server sẽ đáp ứng đúng ý này trong mọi tình huống. Hãy kiểm tra `Content-Encoding`, status và `Content-Range` thực nhận.

### Multipart byte ranges

Nếu server trả nhiều dải dưới `multipart/byteranges`, body còn có boundary và part headers. Khi body HTTP có CL, nó đếm **toàn bộ bytes của multipart content**, không chỉ cộng phần dữ liệu của từng dải. Khi HTTP/1.1 dùng chunked, chunk sizes **không nhất thiết trùng multipart part boundaries**.

## 18. Redirect và content negotiation: mỗi response chọn metadata riêng

Giả sử client yêu cầu `/v1/reports/R-42` và server trả redirect:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/reports/R-42
Content-Length: 0

```

Đây là một **response có content dài 0 byte**. Nếu client theo redirect, nó tạo request mới đến URI trong `Location`. Response đích sau đó có thể chọn JSON gzip, JSON identity hoặc CSV. **Không cộng CL của các response ở các lượt khác nhau**, cũng không coi chunked framing của response đích là phần tiếp theo của redirect response.

| Thành phần | Điều cần quyết định | Điều không nên suy |
|---|---|---|
| `307`/`308` | Nếu theo redirect, bảo toàn method/body request theo semantics | Không tự giải nén/đổi request content coding khi chuyển URI |
| `303` | Theo ngữ nghĩa điều hướng tới resource khác, thường GET | Không nhầm với `304 Not Modified` |
| `Accept` | Chọn media type như JSON/CSV/HTML | Không phải lựa chọn gzip |
| `Accept-Encoding` | Chọn content coding như gzip/br | Không phải lựa chọn media type |
| `Content-Encoding` | Coding thực tế của selected representation | Không có nghĩa đang dùng H1 chunked |
| `Transfer-Encoding` | Coding truyền thông điệp trên H1 hop hiện tại | Không phải thuộc tính kéo dài qua redirect |

Đặc biệt khi redirect sang origin khác, client cần bảo vệ `Authorization` và cookies theo chính sách, không sao chép credential tùy tiện. Nén và chunked không thay thế các quy tắc an toàn redirect.

## 19. Request cũng có thể chứa `Content-Encoding`

Nhiều bài học chỉ minh họa server **nén response**, nhưng client cũng có thể gửi **request content đã mã hóa** khi API hỗ trợ.

Ví dụ ý tưởng upload JSON gzip:

```http
POST /v1/imports HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Content-Encoding: gzip
Content-Length: N

[N byte gzip đại diện JSON request]
```

N phải là kích thước gzip bytes thực gửi, không phải kích thước JSON gốc. Một HTTP/1.1 client gửi request gzip theo stream có thể chọn chunked nếu tổng độ dài chưa biết trước; vẫn **không gửi đồng thời CL và TE**.

### Quy trình server khi nhận request gzip

```mermaid
flowchart TD
    A["HTTP server nhận request"] --> B["Validate HTTP framing và limits"]
    B --> C["Đọc đủ content bytes qua CL/chunked/stream"]
    C --> D{"Content-Encoding được hỗ trợ?"}
    D -- "Có: gzip" --> E["Giải nén có giới hạn"]
    D -- "Không" --> F["Từ chối theo hợp đồng, thường 415"]
    E --> G["Giải mã text / parse JSON"]
    G --> H["Validate schema, authorization và nghiệp vụ"]
```

**`415 Unsupported Media Type`** có thể liên quan request content coding không được hỗ trợ, không chỉ `Content-Type`. Server có thể cung cấp thông tin coding có thể chấp nhận trong response khi chuẩn/implementation cho phép. **`406 Not Acceptable`** lại thường nói về việc không thể chọn một representation response phù hợp với yêu cầu chấp nhận của client.

### Cần phân quyền và giới hạn ở cả hai lớp

Một gzip request nhỏ vài KB có thể giải nén thành dữ liệu rất lớn. Nếu chỉ giới hạn số **compressed bytes** nhận qua HTTP, server vẫn có thể bị tiêu tốn RAM/CPU khi giải nén. Hãy giới hạn cả:

1. Số bytes nhận theo HTTP framing.
2. Số bytes được giải nén.
3. Tỉ lệ giãn nở và thời gian xử lý nếu thích hợp.
4. Độ sâu/độ lớn JSON, số record hoặc độ dài string theo schema.
5. Quyền truy cập và loại dữ liệu cho phép.

**Content-Encoding hợp lệ không chứng minh request đáng tin.** Gzip checksum hợp lệ không thay xác thực, authorization, validation hoặc idempotency.

## 20. Proxy và API gateway: có thể đổi transfer coding, không nên đổi representation ngầm

Một request/response đi qua nhiều hop:

```mermaid
flowchart LR
    C["Client: HTTP/2 hoặc H1"] --> P["CDN / reverse proxy"]
    P --> G["API gateway: xử lý policy"]
    G --> O["Origin: H1/H2"]
    O -->|"Response selected representation"| G
    G -->|"Có thể reframe trên hop tiếp theo"| P
    P --> C
```

### Reframing khác transcoding

- **Reframing**: thay đổi cách phân định **cùng content bytes** trên hop tiếp theo. Ví dụ upstream HTTP/1.1 dùng chunked nhưng downstream HTTP/2 dùng DATA frames. Khi không thay content coding, bytes representation có thể được giữ nguyên.
- **Transcoding content**: giải nén gzip rồi gửi identity, hoặc nén identity thành gzip/br. Đây là **thay đổi selected representation bytes** và đòi xử lý metadata liên quan.

| Gateway làm gì? | Điều cần cập nhật/kiểm tra |
|---|---|
| Nhận H1 chunked, gửi H2 | Dechunk, dùng stream framing H2; không sao chép `Transfer-Encoding: chunked` |
| Nhận H2 stream, gửi H1 chưa biết length | Có thể chọn chunked H1 hợp lệ |
| Buffer toàn bộ H1 response rồi gửi CL | CL phải bằng số **content bytes egress**, không phải upstream wire bytes |
| Giải nén gzip trước khi gửi client | Bỏ/đổi `Content-Encoding`; tính lại CL nếu dùng; xem ETag, cache, range |
| Nén JSON thành gzip | Thêm `Content-Encoding: gzip`, metadata/CL phù hợp, `Vary` khi negotiation dùng header |
| Chọn biến thể khác theo request header | Xem `Vary`, validator và cache-key |
| Chuyển H2/H3 sang H1 | Kiểm tra stream completeness và framing hợp lệ; không tạo TE+CL conflict |

**Điểm bảo mật:** giữ `Content-Length` cũ sau khi re-encode hoặc gửi đồng thời TE và CL là lỗi có thể dẫn tới parser disagreement. Proxy/origin parse khác điểm kết thúc message trên connection tái sử dụng có thể tạo request/response desynchronization và nguy cơ request smuggling.

### Hop-by-hop và end-to-end

Về ngữ nghĩa, `Transfer-Encoding` mô tả thông điệp trên hop truyền tải H1 và cần được xử lý khi intermediary forward. `Content-Encoding` mô tả representation được chọn; nếu intermediary giữ nguyên bytes, nó giữ metadata này tương ứng. Nếu nó chủ động biến đổi representation, không được coi tất cả metadata cũ (CL, validator, range, cache) là bất biến.

## 21. Bảo mật và độ bền: nén có những rủi ro gì?

### 21.1. Decompression bomb và áp lực tài nguyên

Nội dung đã nén có thể nhỏ trên dây nhưng mở rộng ra rất lớn. Một API chỉ kiểm tra `Content-Length: 10000` của gzip bytes không thể suy ra decoded body nhỏ hơn 10 KB.

Phòng vệ: giới hạn **compressed input size**, **decoded output size**, thời gian CPU, số stream đồng thời, allocation, số record, độ sâu JSON và rate limits. Đừng giữ toàn bộ dữ liệu sau giải nén trong bộ nhớ nếu không cần.

### 21.2. Compression side channels

Trong một số ngữ cảnh bảo mật, việc nén cùng lúc **secret trong response** và **dữ liệu do attacker kiểm soát** có thể làm kích thước response tiết lộ thông tin qua side channel, kể cả khi đường truyền dùng TLS. Các họ vấn đề này thường được thảo luận cùng kỹ thuật tấn công dựa trên compression.

Giảm thiểu tùy rủi ro: tránh nén response có secret trộn với input không tin cậy, tách dữ liệu nhạy cảm khỏi nội dung phản chiếu, áp dụng token/CSRF policy và đánh giá thiết kế bảo mật. **HTTPS không tự xóa mọi rủi ro về kích thước bản mã**.

### 21.3. Framing ambiguity

HTTP/1.1 TE+CL conflict, duplicated CL mâu thuẫn, chunk-size sai hoặc trailer không hợp lệ có thể khiến proxy và origin hiểu khác nhau. **Từ chối message framing mơ hồ** ở ingress, cập nhật parser/gateway và không tự viết bộ parser dựa trên `parseInt()` + tìm ký tự `}`.

### 21.4. Lỗi dữ liệu nén chưa hoàn chỉnh

Gzip stream có thông tin kết thúc/checksum để decoder phát hiện một số lỗi nội dung. Tuy nhiên, **báo cáo đủ bytes gzip và checksum hợp lệ cũng không chứng minh đầy đủ bản ghi nghiệp vụ** nếu server cố tình hoặc vô tình chỉ nén một phần dataset. Cần kiểm tra schema, record counts, version/checksum nghiệp vụ khi cần.

## 22. Java 11+ HttpClient: yêu cầu gzip và giải nén đúng tầng

Ví dụ dưới sử dụng `java.net.http.HttpClient`, nhận bytes response rồi kiểm tra `Content-Encoding`. Đây là cách minh họa rõ sự khác biệt giữa bytes **sau HTTP transfer framing** và bytes **sau content decoding**.

```java
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.zip.GZIPInputStream;

public class ProductGzipClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8098/gzip-fixed"))
            .timeout(Duration.ofSeconds(8))
            .header("Accept", "application/json")
            .header("Accept-Encoding", "gzip")
            .GET()
            .build();

        HttpResponse<byte[]> response = client.send(
            request, HttpResponse.BodyHandlers.ofByteArray());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                "HTTP status: " + response.statusCode());
        }

        byte[] encodedBytes = response.body();
        String coding = response.headers()
            .firstValue("Content-Encoding")
            .orElse("identity")
            .trim();

        byte[] decodedBytes;
        if (coding.equalsIgnoreCase("gzip")) {
            try (InputStream gzip = new GZIPInputStream(
                    new ByteArrayInputStream(encodedBytes))) {
                // Chỉ dùng readAllBytes cho response nhỏ tại local demo.
                decodedBytes = gzip.readAllBytes();
            }
        } else if (coding.equalsIgnoreCase("identity")) {
            decodedBytes = encodedBytes;
        } else {
            throw new IllegalStateException(
                "Content coding chưa hỗ trợ: " + coding);
        }

        System.out.println("Received HTTP content bytes: " +
            encodedBytes.length);
        System.out.println("Decoded representation bytes: " +
            decodedBytes.length);
        System.out.println(new String(
            decodedBytes, StandardCharsets.UTF_8));
    }
}
```

**Giả định của ví dụ:** dùng Java HttpClient của JDK trong ngữ cảnh trả byte content chưa tự được giải `Content-Encoding`. Với HTTP client/framework khác có **automatic decompression**, API có thể đã trả decoded bytes; lúc đó tự bọc `GZIPInputStream` lần nữa là sai. Luôn đọc tài liệu/kiểm tra khả năng auto-decompression của client đang dùng.

### Các giới hạn phải nêu rõ

- `ofByteArray()` và `readAllBytes()` **giữ toàn bộ dữ liệu trong RAM**, phù hợp ví dụ nhỏ, **không an toàn mặc định** cho payload lớn/không tin cậy.
- Production nên dùng streaming decoder, giới hạn **encoded và decoded bytes**, timeout và chính sách huỷ.
- `Content-Encoding` có thể là danh sách codings; ví dụ này chỉ hỗ trợ **một** coding gzip hoặc identity, từ chối coding khác.
- Gzip stream chưa hoàn chỉnh hoặc checksum không khớp có thể làm `GZIPInputStream` ném exception.
- Không parse JSON hay xử lý business data trước khi content coding được giải mã đúng.

### Vì sao không tự đặt `Content-Length`?

Đối với request, Java HttpClient sở hữu framing. Code client chỉ khai báo `Accept-Encoding` để **chọn response content coding**, không có nghĩa được tự thêm `Transfer-Encoding: chunked` hoặc Content-Length. Để BodyPublisher/HTTP stack quyết định các field framing phù hợp.

## 23. Java HttpServer: ba cách gửi cùng một JSON

Server test sau lắng nghe loopback `127.0.0.1:8098` và cung cấp ba endpoint:

- `/plain`: JSON identity + length cố định.
- `/gzip-fixed`: gzip bytes + length cố định.
- `/gzip-stream`: nén gzip **khi đang ghi ra HTTP/1.1 stream**, để HTTP server gửi chunked.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPOutputStream;

public class ContentCodingDemoServer {
    private enum Mode { PLAIN, GZIP_FIXED, GZIP_STREAM }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8098), 0);

        byte[] json = "{\"id\":\"P-42\",\"price\":120000}"
            .getBytes(StandardCharsets.UTF_8);

        server.createContext("/plain",
            ex -> serve(ex, json, Mode.PLAIN));
        server.createContext("/gzip-fixed",
            ex -> serve(ex, json, Mode.GZIP_FIXED));
        server.createContext("/gzip-stream",
            ex -> serve(ex, json, Mode.GZIP_STREAM));

        server.start();
        System.out.println("Listening: http://127.0.0.1:8098");
    }

    private static byte[] gzip(byte[] bytes) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (GZIPOutputStream gz = new GZIPOutputStream(buffer)) {
            gz.write(bytes);
        }
        return buffer.toByteArray();
    }

    private static void serve(
            HttpExchange exchange, byte[] json, Mode mode)
            throws IOException {
        try {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.sendResponseHeaders(405, -1);
                return;
            }

            exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
            exchange.getResponseHeaders().set(
                "Cache-Control", "no-store");

            if (mode != Mode.PLAIN) {
                exchange.getResponseHeaders().set(
                    "Content-Encoding", "gzip");
            }

            if (mode == Mode.GZIP_STREAM) {
                // JDK HttpServer: responseLength=0 -> chunked H1.
                // Gzip stream hoàn tất khi đóng GZIPOutputStream.
                exchange.sendResponseHeaders(200, 0);
                try (GZIPOutputStream gz = new GZIPOutputStream(
                        exchange.getResponseBody())) {
                    gz.write(json);
                }
            } else {
                byte[] bytes = mode == Mode.GZIP_FIXED
                    ? gzip(json) : json;
                exchange.sendResponseHeaders(200, bytes.length);
                try (OutputStream out = exchange.getResponseBody()) {
                    out.write(bytes);
                }
            }
        } finally {
            exchange.close();
        }
    }
}
```

### Điều gì thực sự khác ở ba endpoint?

| Endpoint | Content bytes trước HTTP framing | H1 framing |
|---|---|---|
| `/plain` | 28 byte JSON ASCII | `Content-Length: 28` |
| `/gzip-fixed` | Gzip bytes đã tạo đủ trong bộ nhớ | CL bằng kích thước gzip bytes |
| `/gzip-stream` | Gzip bytes sinh trong lúc ghi stream | `Transfer-Encoding: chunked`; không CL |

**Không nên đoán gzip body có bao nhiêu byte** nếu chưa chạy/có bytes thực. Tùy implementation/gzip metadata và nội dung, kích thước encoded có thể khác. Đường `/gzip-stream` dùng `sendResponseHeaders(200, 0)` theo **quy ước của JDK HttpServer** (độ dài chưa biết trước → chunked), **không phải HTTP header `Content-Length: 0`**.

### Giới hạn của server minh họa

- Ba endpoint **cố định** cách gửi để học, không thực hiện `Accept-Encoding` negotiation. Vì vậy đừng gọi `/gzip-fixed` bằng client không hỗ trợ gzip và mong server tự fallback.
- Dữ liệu chỉ là JSON giả, server chỉ mở loopback; không có auth, TLS, shutdown mềm, compression policy, logging hoặc resource limits production.
- `GZIPOutputStream.close()` ghi gzip footer; HTTP stack viết phần last chunk khi response stream đóng.
- Một lần `gz.write(json)` không hứa chỉ một gzip block, một HTTP chunk hay một TCP packet.
- Không viết code tự chèn `Transfer-Encoding` hoặc `Content-Length` vào header; để thư viện quản lý.

## 24. Browser `fetch`: response thường đã được giải nén tự động

Browser quản lý content negotiation và content decoding cho nhiều coding phổ biến. JavaScript nhận được thông qua `response.text()`, `response.json()` hoặc `response.body` **thường đã là dữ liệu sau HTTP framing và content decoding**.

```javascript
async function loadProduct() {
  const response = await fetch("/v1/products/P-42", {
    headers: { Accept: "application/json" }
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const coding = response.headers.get("Content-Encoding");
  const length = response.headers.get("Content-Length");
  const product = await response.json();

  console.log("Declared content coding:", coding);
  console.log("Declared encoded byte length:", length);
  console.log("Decoded product object:", product);
  return product;
}
```

### Ba điều không nên làm trong browser

1. **Không cố đặt `Accept-Encoding` thủ công qua browser Fetch** như một header bình thường: đây là loại header do user agent kiểm soát, và browser quản lý khả năng nén.
2. **Không lấy `response.text().length` đối chiếu trực tiếp với `Content-Length`** của gzip response: chuỗi JS đếm UTF-16 code units, còn CL nói bytes encoded content.
3. **Không tự giải gzip lần nữa** trên `response.body` nếu browser đã giải content coding trước khi trả bytes cho JavaScript.

Trong cross-origin response, việc script đọc một số headers còn phụ thuộc CORS expose policy. `Content-Length` có thể không có khi response dùng streaming/chunked, và `Response` có thể bị giới hạn thông tin trong opaque responses.

### Browser có thể đọc được HTTP chunks không?

Không theo cách API `ReadableStream.getReader()` bảo đảm. Các `Uint8Array` mà JS nhận được là **buffer content đã qua HTTP stack**, không phải những chunk-size lines của H1. Chunk boundaries và TLS packets không phải application record boundaries.

## 25. Dùng `curl` quan sát mã hóa và framing

Khi Java server test đang chạy, lưu code thành `ContentCodingDemoServer.java` rồi biên dịch/chạy trong môi trường học riêng:

```bash
javac --add-modules jdk.httpserver ContentCodingDemoServer.java
java --add-modules jdk.httpserver ContentCodingDemoServer
```

Terminal khác:

```bash
# JSON không nén
curl --http1.1 -i http://127.0.0.1:8098/plain

# Gzip fixed-length: --compressed giúp curl tự giải mã body
curl --http1.1 --compressed -i http://127.0.0.1:8098/gzip-fixed

# Gzip + H1 chunked: --compressed giải content coding khi hiển thị
curl --http1.1 --compressed -i http://127.0.0.1:8098/gzip-stream

# Chỉ xem headers, không in binary gzip lên terminal
curl --http1.1 -sS -D - -o /dev/null http://127.0.0.1:8098/gzip-stream
```

Với Windows PowerShell 5.1, tên `curl` có thể là alias của `Invoke-WebRequest`; dùng `curl.exe` nếu muốn đúng công cụ curl:

```powershell
curl.exe --http1.1 --compressed -i http://127.0.0.1:8098/gzip-fixed
curl.exe --http1.1 -sS -D - -o NUL http://127.0.0.1:8098/gzip-stream
```

| Tùy chọn | Vai trò |
|---|---|
| `--http1.1` | Yêu cầu H1 để quan sát CL hoặc chunked |
| `-i` | In response status/headers với output |
| `-D -` | In headers ra stdout |
| `-o /dev/null` hoặc `-o NUL` | Bỏ nội dung response trong demo hệ điều hành tương ứng |
| `--compressed` | Yêu cầu compression mà curl hỗ trợ và tự giải mã content cho output |
| `--raw` | Tắt việc curl tự decode HTTP transfer/content coding; phù hợp môi trường test khi cần xem bytes thô |
| `-v` | Quan sát request/response headers và thông tin connection |

### Vì sao không dùng `curl -i` đơn thuần với gzip?

Gzip body là **binary data**, in thẳng lên terminal có thể tạo ký tự rác. Với `--compressed`, curl có thể hiển thị **JSON đã giải nén** trong khi response headers vẫn nói `Content-Encoding: gzip` và CL bằng **encoded bytes**. Đó không phải HTTP sai; hai tầng đang được quan sát khác nhau.

Nếu muốn giữ raw coded bytes để phân tích bằng công cụ hex trong test, dùng `--raw` và `-o` trỏ tới **một file test**, không phơi bày binary trực tiếp trên terminal hoặc log nhạy cảm. Lưu ý `--raw` với chunked có thể cho thấy cả metadata chunk framing, nên output đó không phải một file gzip sạch để đưa ngay vào gzip decoder.

### Không nhầm `curl -I` với GET thực tế

`curl -I` gửi **HEAD** để lấy metadata; response HEAD không có content. `Content-Length` và `Content-Encoding` trong HEAD có thể mô tả hypothetical GET, không phải byte gzip đã tải. Để so sánh bytes thực truyền, dùng GET và quan sát đúng phần body/framing tương ứng.

## 26. Tình huống xuyên suốt: API báo cáo CSV trên nhiều HTTP hops

Hệ thống gồm **browser → edge gateway → Java report service**. Người dùng tải báo cáo ở URI:

```text
https://api.shop.example/v1/reports/R-42/download
```

Hợp đồng nghiệp vụ: nếu thành công, response là CSV biểu diễn kết quả của báo cáo `R-42`. Gateway có thể giao tiếp HTTP/2 với browser và HTTP/1.1 với Java service.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser HTTP/2
    participant G as API Gateway
    participant J as Java service HTTP/1.1
    B->>G: GET /v1/reports/R-42/download
    Note over B,G: Browser hỗ trợ gzip/br qua user agent
    G->>J: GET báo cáo trên upstream H1
    J-->>G: 200, Content-Type text/csv, Content-Encoding gzip, TE chunked
    J-->>G: Các chunk chứa gzip bytes
    J-->>G: Last chunk và trailer end
    Note over G: Dechunk và nhận đủ gzip content
    G-->>B: :status 200, content-type text/csv, content-encoding gzip
    G-->>B: HTTP/2 DATA frames chứa gzip bytes
    G-->>B: END_STREAM
    Note over B: Browser decode gzip thành CSV text
```

### Tại mỗi chặng, điều gì được giữ nguyên?

| Chặng | Nội dung thực | Framing |
|---|---|---|
| Java service → Gateway | **Gzip bytes** của CSV | H1 chunked |
| Gateway sau dechunk | Vẫn **gzip bytes** nếu gateway không transcoding | Bytes content đã khôi phục |
| Gateway → Browser | Cùng gzip bytes (nếu không biến đổi) | H2 DATA frames và stream end |
| Browser → CSV parser | **CSV bytes sau giải nén**, rồi text | Content đã decode, không còn H1 chunk-size |

**Sai lầm dễ mắc:** gateway nhận upstream 20 chunk rồi cố tạo 20 HTTP/2 DATA frames “có cùng ý nghĩa”. Không có quan hệ bắt buộc. Gateway có thể chia/gộp DATA frames theo flow control; CSV parser chỉ cần đúng decoded content.

### Điều gì xảy ra nếu gateway giải nén?

Nếu gateway chủ động giải gzip để gửi **identity CSV** xuống browser:

1. Nó phải **không giữ `Content-Encoding: gzip`** trên response đã giải nén.
2. Nếu dùng `Content-Length`, phải tính độ dài **identity CSV bytes** cuối.
3. `ETag`, `Vary`, cache/validator và Range metadata cần xử lý lại cho variant mới.
4. Response HTTP/2 vẫn kết thúc bằng stream framing, không có chunked.
5. Browser không được phải chạy gzip decoder trên identity CSV.

### Nếu upstream mất kết nối giữa gzip stream?

Nếu Java service dùng chunked mà chưa gửi last chunk, gateway phải coi upstream response **chưa hoàn chỉnh**. Nếu nó đã forward status `200 OK` và một phần body xuống browser, việc thay status thành `500` **không còn đơn giản**. Nó cần kết thúc/hủy stream phù hợp, báo lỗi qua telemetry, và không cache representation chưa hoàn chỉnh.

Nếu upstream kết thúc chunked hợp lệ nhưng gzip bytes bị hỏng, **content decoder** mới có thể phát hiện lỗi. Đây là lỗi **khác tầng** với thiếu last chunk.

## 27. Quy trình chẩn đoán khi content bị lỗi hoặc độ dài không khớp

```mermaid
flowchart TD
    A["Client báo lỗi body, JSON hoặc gzip"] --> B["Xác định HTTP version và hop"]
    B --> C{"Có status/headers hợp lệ?"}
    C -- "Không" --> D["Điều tra DNS, TLS, timeout, network trước response"]
    C -- "Có" --> E{"Method/status cho phép content?"}
    E -- "Không: HEAD/1xx/204/304..." --> F["Không đọc body; kiểm tra metadata semantics"]
    E -- "Có" --> G["Kiểm tra framing: H1 CL/TE hoặc H2/H3 stream"]
    G --> H{"Message body đã đủ theo framing?"}
    H -- "Không" --> I["Truncated/malformed/timeout: xử lý lỗi HTTP layer"]
    H -- "Có" --> J["Kiểm tra Content-Encoding và decoder"]
    J --> K{"Coding được hỗ trợ và decode thành công?"}
    K -- "Không" --> L["Sai metadata, gzip hỏng, thiếu footer hoặc double decoding"]
    K -- "Có" --> M["Giải mã charset và parse media type"]
    M --> N["Validate schema, cache/ETag và nghiệp vụ"]
```

### Bảng triệu chứng → nguyên nhân có thể

| Triệu chứng | Kiểm tra đầu tiên | Không vội kết luận |
|---|---|---|
| `Content-Length: 135` nhưng `response.text().length` là 500 | Response có `Content-Encoding: gzip` và browser đã giải nén chưa? | Không nhất thiết server sai CL |
| Thấy `Transfer-Encoding: chunked` nhưng không thấy Content-Length | Đây là H1 chunked hợp lệ? | Không phải “thiếu header” |
| Client đọc JSON gặp ký tự rác | Có đang parse gzip bytes trước khi decode? | Không tự sửa bằng encoding UTF-16 |
| Gzip decoder báo `Not in GZIP format` | Body có thực sự encoded, đã auto-decode hay header bị sai? | Không chắc bytes bị attacker sửa |
| Gzip decoder báo EOF/checksum error | Gzip stream có hoàn chỉnh? HTTP framing có bị ngắt? | Không chỉ là lỗi JSON schema |
| Chunked thiếu last chunk | Có EOF trước phần kết thúc chunked? | Không dùng connection close để hợp thức hóa |
| H2 stream đã kết thúc nhưng CL khác dữ liệu | Content bytes và CL có khớp không? | Không tự thêm/giảm DATA bytes |
| ETag của gzip khác identity | Có hai selected representations khác bytes không? | Khác ETag không tự là lỗi |
| Range resume file gzip không mở được | Dải byte có nằm giữa gzip stream không? | Không tự nối range identity với gzip |
| Response HEAD có Content-Encoding | Có phải HEAD không body? | Không cố đọc gzip bytes |
| Gateway trả 502/504 | Gateway có lỗi từ upstream/timeout không? | Không chắc origin chưa xử lý nghiệp vụ |
| JSON hợp lệ nhưng thiếu record báo cáo | Có business row count/checksum/marker không? | Gzip checksum không chứng minh đầy đủ nghiệp vụ |

### Ba phép đo không được trộn

1. **Transfer-coded wire body bytes:** có thêm chunk sizes/CRLF nếu H1 chunked.
2. **Encoded representation/content bytes:** có thể là gzip hoặc br, chính là lớp mà CL mô tả nếu field áp dụng.
3. **Decoded payload bytes:** sau giải nén; nếu là text có thêm vấn đề charset, Unicode, serializer và JSON whitespace.

Ví dụ với một response **đã gzip và dùng H1 chunked**, ba số có thể là 215, 180 và 500 byte tương ứng. Đây là **ba số giả định để minh họa ba tầng**, không phải kết quả đo một thuật toán gzip cụ thể. Việc chúng khác nhau là bình thường nếu metadata/framing vẫn nhất quán.

## 28. Những hiểu lầm phổ biến

| Nhận định sai | Lý do sai | Cách hiểu đúng |
|---|---|---|
| “Content-Encoding và Transfer-Encoding là hai tên cho gzip.” | Thuộc hai tầng khác nhau | CE là representation, TE là truyền message trên H1 |
| “Gzip nghĩa là phải dùng chunked.” | Nén và framing độc lập | Gzip có thể kết hợp CL hoặc chunked |
| “Chunked nghĩa là JSON được nén.” | Chunked không phải nén | Dùng CE khi có content coding |
| “Content-Length là số ký tự JSON khi giải nén.” | CL tính octet content theo field semantics | Đếm bytes encoded được truyền |
| “Gzip bytes luôn nhỏ hơn JSON gốc.” | Overhead có thể lớn hơn payload nhỏ | Không đoán size; đo bytes thật |
| “Cứ thấy Accept-Encoding: gzip thì response chắc chắn gzip.” | Server chọn theo negotiation/khả năng | Xem Content-Encoding response |
| “Content-Type: application/json đủ để parse trực tiếp bytes.” | Có thể đang gzip | Content decode trước JSON parse |
| “TE: trailers chính là Transfer-Encoding: chunked.” | Hai field khác nhau | TE báo khả năng nhận, TE không thay message coding |
| “Có thể gửi cả TE và CL để phòng lỗi.” | Sender H1 không được gửi cả hai | Chọn framing hợp lệ duy nhất |
| “Một HTTP chunk luôn là một gzip block hoặc CSV row.” | Các tầng chia byte độc lập | Dechunk/decompress rồi parse record |
| “HTTP/2 cũng gửi chunk-size 0.” | H2 dùng frame/stream end | Không dùng H1 chunked |
| “Browser fetch trả bytes gzip nguyên bản.” | Browser thường auto decode | Xác định tầng bytes của API |
| “Mọi body gzip đều có thể giải từ một byte range bất kỳ.” | Gzip stream phụ thuộc trạng thái | Kiểm tra range trên encoded representation |
| “Đổi gzip sang identity không cần sửa ETag.” | Representation bytes/validators có thể đổi | Xử lý metadata/caching đúng |
| “Compressed body nhỏ thì decoded body chắc an toàn.” | Decompression bomb | Giới hạn cả hai chiều byte |
| “HTTPS làm mọi compression side-channel biến mất.” | Kích thước bản mã có thể tiết lộ thông tin | Đánh giá mô hình dữ liệu nhạy cảm |
| “Nhận 200 có nghĩa đã nhận đủ gzip và JSON.” | Body có thể lỗi sau headers | Chờ stream hoàn tất, decoder thành công |
| “204 có Content-Encoding thì client cần giải gzip body.” | 204 không có content | Đọc status trước content coding |

## 29. Bài tập tự kiểm tra và đáp án gợi ý

### Bài 1 — Phân biệt hai header

`Content-Encoding: gzip` và `Transfer-Encoding: chunked` nói về cùng một việc hay hai việc?

**Đáp án:** Hai việc. Content-Encoding mô tả representation gzip; Transfer-Encoding chunked đóng khung gzip content bytes trên H1.

### Bài 2 — Thứ tự nhận

Response H1 có cả CE gzip và TE chunked. Client phải làm gì trước khi parse JSON?

**Đáp án:** HTTP parser **dechunk**, sau đó content decoder **giải gzip**, giải mã text theo charset/media type rồi parse JSON.

### Bài 3 — Không có CL

Response H1 có `Transfer-Encoding: chunked` mà không có CL. Đây có phải lỗi do thiếu thông tin độ dài?

**Đáp án:** Không. Chunked tự xác định body end qua last chunk và trailer end.

### Bài 4 — Gzip và CL

JSON gốc 500 byte, sau gzip 180 byte. Server dùng CL framing và gửi gzip. CL cần là 500 hay 180?

**Đáp án:** **180 byte** content gzip thực gửi.

### Bài 5 — Chunk metadata

Body chunked raw là `5\r\nhello\r\n0\r\n\r\n`. Bao nhiêu byte content? Bao nhiêu byte transfer-coded body?

**Đáp án:** **5 byte content** `hello`, **15 byte transfer-coded body**.

### Bài 6 — JSON tiếng Việt

Chuỗi `Sổ tay A5` dài 9 UTF-16 code units. Có phải 9 byte UTF-8 trước gzip?

**Đáp án:** Không. Nó có **11 byte UTF-8**, vì `ổ` chiếm 3 byte.

### Bài 7 — Gzip có luôn nhỏ hơn không?

Một JSON body dài 10 byte, gzip có thể dài hơn 10 byte không?

**Đáp án:** Có. Gzip có header/trailer và nén dữ liệu rất nhỏ có thể không bù được overhead.

### Bài 8 — Accept-Encoding

Client gửi `Accept-Encoding: gzip`. Có thể chắc chắn server trả gzip?

**Đáp án:** Không. Phải kiểm tra `Content-Encoding` của response và các quy tắc content negotiation.

### Bài 9 — `gzip;q=0`

Một API tự kiểm tra `Accept-Encoding.includes("gzip")`. Nếu request chứa `gzip;q=0`, có được chọn gzip?

**Đáp án:** Không nên. `q=0` biểu thị coding không được chấp nhận; cần parser negotiation đúng grammar.

### Bài 10 — Caching

Server có variant gzip và identity khác byte sequences. Dùng strong ETag giống hệt cho cả hai có nên không?

**Đáp án:** Không. Strong validators phải phản ánh sự tương đương mạnh của representation; cần xử lý variant/ETag và `Vary: Accept-Encoding` đúng chuẩn.

### Bài 11 — Byte range

Client muốn tiếp tục đọc JSON từ byte thứ 100 đã giải nén nhưng gửi `Range: bytes=100-199` cho gzip representation. Hai offset có tương đương?

**Đáp án:** Không. Range byte offsets áp dụng lên **encoded representation bytes**; không khớp offset JSON đã giải nén.

### Bài 12 — HEAD

HEAD response có `Content-Encoding: gzip` và `Content-Length: 135`. Client có tải/giải 135 byte body không?

**Đáp án:** Không. HEAD không có response content; metadata mô tả hypothetical GET nếu hợp lệ.

### Bài 13 — H2/H3

HTTP/2 response dùng `Content-Encoding: gzip`. Có cần thêm `Transfer-Encoding: chunked`?

**Đáp án:** Không. HTTP/2 dùng stream framing, không dùng chunked.

### Bài 14 — Gateway giải nén

Gateway nhận gzip content, giải nén ra identity rồi gửi client. Có được giữ `Content-Encoding: gzip` và CL cũ?

**Đáp án:** Không. Phải cập nhật/bỏ CE, tính lại CL nếu dùng, và đánh giá ETag/Vary/cache/range metadata.

### Bài 15 — Request gzip

Client gửi `Content-Encoding: gzip` trong POST, server không hỗ trợ coding đó. Lỗi HTTP thường thích hợp là gì?

**Đáp án:** `415 Unsupported Media Type` có thể phù hợp do unsupported request content coding; server cần xử lý theo hợp đồng.

### Bài 16 — Gzip stream bị cắt

Client nhận `200 OK` và một phần gzip bytes nhưng chưa nhận last chunk. Có được ghi nhận report hoàn chỉnh?

**Đáp án:** Không. Chunked framing chưa hoàn tất; ngay cả khi đủ chunk, còn cần giải mã gzip và kiểm tra dữ liệu nghiệp vụ.

### Bài 17 — Decompression bomb

Một request gzip dài 8 KB mở rộng thành 2 GB. Giới hạn 10 MB của encoded body đã đủ phòng vệ?

**Đáp án:** Không. Cần decoded-size, resource/time và schema limits, không chỉ encoded body bytes.

### Bài 18 — `curl --compressed`

Header phản hồi báo `Content-Length: 135` nhưng curl hiển thị JSON text dài khác 135 ký tự. Vì sao không nhất thiết lỗi?

**Đáp án:** Curl đã tự giải nén; CL mô tả encoded bytes và text ký tự không tương đương byte length.

### Bài 19 — Multiple codings

`Content-Encoding: gzip, br` nghĩa receiver gỡ coding nào trước?

**Đáp án:** **br trước**, rồi gzip, ngược thứ tự áp dụng.

### Bài 20 — Redirect

Response `307` có CL=0 rồi client theo URI mới, nhận gzip JSON body. Có cộng CL của hai response để xác định một message không?

**Đáp án:** Không. Mỗi response là message riêng với framing riêng, method/redirect theo status semantics.

## 30. Checklist triển khai và điều tra Content-Encoding/Transfer-Encoding

1. **Media type:** `Content-Type` xác định dữ liệu JSON/CSV/HTML nào, độc lập coding/framing?
2. **Negotiation:** đã parse `Accept-Encoding`/`q` đúng, không chỉ tìm chuỗi `gzip`?
3. **Representation:** `Content-Encoding` có mô tả chính xác bytes content đã được mã hóa không?
4. **Encoding order:** nếu có nhiều codings, receiver có gỡ **ngược thứ tự**?
5. **Framing H1:** `Transfer-Encoding: chunked` đúng cú pháp, có last chunk/trailer end?
6. **CL/TE:** sender H1 không gửi đồng thời `Content-Length` và `Transfer-Encoding`?
7. **Byte count:** CL nếu áp dụng có đo **encoded content bytes**, không đo text đã giải nén?
8. **Charset:** UTF-8/Unicode có được tính byte đúng trước khi content encoding?
9. **No-body responses:** HEAD, `1xx`, `204`, `304`, `205`, CONNECT 2xx có được xử lý theo semantics?
10. **HTTP version:** H2/H3 dùng stream framing; gateway không copy `Transfer-Encoding: chunked`?
11. **Gateway:** khi reframe/transcode có điều chỉnh CL/CE/validator/Vary/Range/cache metadata không?
12. **Cache:** có `Vary: Accept-Encoding` khi chọn variant theo header; ETag của từng variant phù hợp?
13. **Ranges:** resume tính trên bytes của **selected encoded representation**, có validator cần thiết?
14. **Streaming:** có backpressure, timeout, giới hạn buffer và xử lý hủy?
15. **Truncation:** H1 thiếu last chunk, H2/H3 stream reset, gzip footer/checksum lỗi có được phát hiện và báo khác nhau?
16. **Memory/CPU:** có giới hạn cả compressed và decompressed bytes, tránh decompression bomb?
17. **Security:** có đánh giá compression side-channel trên response chứa secret và input không tin cậy?
18. **Java client:** đã biết HTTP library có tự giải content coding không trước khi dùng `GZIPInputStream`?
19. **Browser:** có tránh tự đặt `Accept-Encoding` và tránh so `response.text().length` với CL gzip?
20. **curl:** có phân biệt `--compressed` (decode) với `--raw` (raw transfer/content bytes)?
21. **Observability:** có log version, hop, CE/TE, encoded/decoded lengths và error type nhưng không lộ credentials?
22. **Nghiệp vụ:** sau HTTP và content decoding, JSON/schema/record count/idempotency có được kiểm tra riêng?

**Điểm cần ghi nhớ:** `Content-Encoding` trả lời **“representation được mã hóa/nén thế nào?”**, còn `Transfer-Encoding` ở HTTP/1.1 trả lời **“message bytes được truyền và phân định thế nào?”**. Một response có thể là **JSON → gzip content → chunked H1**, với thứ tự nhận **dechunk → giải nén → giải mã ký tự → parse JSON**. `Content-Length` khi áp dụng nói về **byte content đã mã hóa**, không phải số ký tự hiển thị hoặc overhead chunk; HTTP/2/3 không dùng chunked. Khi đi qua cache, CDN, proxy và gateway, cần bảo toàn hoặc cập nhật đúng metadata của selected representation, kiểm soát giới hạn trước/sau giải nén và xử lý stream lỗi trước khi tin dữ liệu nghiệp vụ.
