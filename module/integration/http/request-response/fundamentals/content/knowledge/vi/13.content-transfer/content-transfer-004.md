# Phân biệt một chunk truyền tải với một bản ghi dữ liệu nghiệp vụ

## 1. Câu hỏi cốt lõi: server gửi một chunk thì client nhận một bản ghi?

Giả sử một API phát cập nhật trạng thái đơn hàng. Bên server có hai bản ghi:

```text
{"id":1,"status":"created"}
{"id":2,"status":"paid"}
```

Bạn nhìn thấy hai dòng JSON và nghĩ server sẽ gửi **hai HTTP chunk**, mỗi chunk chứa một dòng. Đây là giả định **không có bảo đảm**. Tầng HTTP có thể chia nội dung theo kích thước buffer, thời điểm flush hoặc điều kiện kết nối. Một chunk có thể chứa **nửa bản ghi**, **nhiều bản ghi**, thậm chí **nửa ký tự UTF-8**. Ngược lại, một bản ghi có thể nằm vắt qua nhiều chunk.

Hai câu hỏi phải tách riêng:

1. **Chunk truyền tải:** phần byte được một tầng truyền tải hoặc framing gửi/nhận trong một đợt. Với HTTP/1.1 có `Transfer-Encoding: chunked`, mỗi chunk khai báo độ dài byte riêng.
2. **Bản ghi nghiệp vụ (business record):** một đơn vị dữ liệu có ý nghĩa đối với ứng dụng, được hợp đồng định nghĩa và phân tách theo **định dạng nội dung** như JSON Lines, CSV, SSE, protobuf có length prefix hoặc một giao thức ứng dụng riêng.

> **Quy tắc quan trọng nhất:** không có quan hệ **1 chunk = 1 record** nếu hợp đồng **ở tầng ứng dụng** không tự định nghĩa và bảo đảm điều đó. Chỉ thị HTTP `Transfer-Encoding: chunked` **không** tạo ra một format bản ghi nghiệp vụ.

Bài thuộc chương **Truyền nội dung** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Trọng tâm là biết đọc hành trình HTTP request–response qua URL, method, status, header, body, phiên bản giao thức và kết nối; sau đó tránh lỗi khi streaming, cache, redirect, content negotiation hoặc đường truyền bị ngắt giữa dữ liệu.

### Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

- Giải thích khác biệt giữa **TCP read**, **HTTP/1.1 chunk**, **HTTP/2/3 DATA frame**, **body content** và **bản ghi ứng dụng**.
- Chứng minh bằng byte rằng một record có thể trải nhiều chunk và một chunk có thể chứa nhiều record.
- Đọc chuỗi byte `Transfer-Encoding: chunked` rồi khôi phục content **trước khi** parse record.
- Viết consumer đọc NDJSON theo luồng mà không phụ thuộc vào kích thước buffer hoặc số lần `read()`.
- Phân biệt dấu xuống dòng của JSON Lines, trường quoted CSV, khoảng trắng giữa sự kiện SSE và boundary multipart.
- Xử lý UTF-8 chia giữa các buffer, body chưa hoàn chỉnh, giới hạn kích thước record và lỗi retry.

## 2. Bản đồ các tầng: đừng đặt nhầm ranh giới

```mermaid
flowchart TD
    A["Resource / nghiệp vụ: đơn hàng, sự kiện, bản ghi"] --> B["Representation: JSONL, CSV, SSE, multipart, protobuf..."]
    B --> C["HTTP content: chuỗi byte của representation"]
    C --> D["HTTP/1.1 message framing: Content-Length / chunked / quy tắc khác"]
    D --> E["HTTP/1.1 qua TCP (+ TLS nếu HTTPS)"]
    E --> F["Bên nhận gỡ framing để khôi phục content bytes"]
    F --> G["Giải mã content coding và charset"]
    G --> H["Parser theo hợp đồng ứng dụng"]
    H --> I["Record được validation và xử lý nghiệp vụ"]
```

Đó là các lớp tương tác theo **ngữ nghĩa**, không phải sơ đồ bắt buộc triển khai mỗi bước thành một thành phần riêng. Một framework có thể thực hiện nhiều bước bên trong thư viện.

| Lớp | Đơn vị được xem xét | Ai quyết định ranh giới? | Có thể cắt ngang record? |
|---|---|---|---|
| TCP | Byte stream, segment, buffer đọc | TCP, OS, mạng, kích thước buffer | **Có** |
| TLS | Record bảo vệ byte stream | TLS stack | **Có** |
| HTTP/1.1 chunked | Chunk với chunk-size bằng hex | HTTP sender / parser | **Có** |
| HTTP/2 | DATA frame trên từng stream | HTTP/2 framing | **Có** |
| HTTP/3 | DATA frame/QUIC stream | HTTP/3 và QUIC framing | **Có** |
| Nội dung ứng dụng | JSONL line, CSV row, SSE event, length-prefixed record | **Hợp đồng dữ liệu** | **Đây mới là ranh giới record** |

Không suy ngược từ “tôi gọi `out.write()` hai lần” thành “sẽ có hai TCP packets, hai HTTP chunks hoặc hai JSON records ở client”. Các lớp có thể buffer, chia nhỏ và gộp dữ liệu.

## 3. Nhắc lại cú pháp chunked trong HTTP/1.1

Với HTTP/1.1, nếu sender chọn:

```http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson
Transfer-Encoding: chunked

7
{"id":1
8
}
{"id":
3
2}
0

```

thì đoạn hiện trong Markdown **không phải biểu diễn byte-for-byte đáng tin**: những dòng xuống hàng có thể gây nhầm đâu là dấu phân cách chunk và đâu là một byte newline của content. Để phân tích đúng, dùng ký hiệu byte escape:

```text
7\r\n{"id":1\r\n8\r\n}\n{"id":\r\n3\r\n2}\n\r\n0\r\n\r\n
```

Ở đây:

- `7`, `8`, `3` là **chunk sizes hệ 16**, tương ứng 7, 8 và 3 byte.
- `\r\n` bao quanh chunk-size và chunk-data là **cú pháp framing HTTP**.
- `\n` xuất hiện **bên trong chunk-data** sau dấu `}` là newline thật của **JSON Lines**.
- `0\r\n\r\n` là zero-sized last chunk và trailer section rỗng: HTTP body đã hết.

**Không được đánh đồng hai loại newline:**

- CRLF của chunk framing: metadata ở tầng HTTP, bị loại khi dechunk.
- LF của NDJSON: **byte nội dung**, còn lại sau dechunk và được parser JSONL sử dụng để tách record.

Một chunk thông thường theo logic là:

```text
<chunk-size-hex>[;extension] CRLF
<đúng N byte chunk-data> CRLF
```

Sau các chunk là last chunk 0, trailer fields nếu có, rồi dòng trống. Chunk-size **đếm octet**, không đếm ký tự Unicode hoặc record.

## 4. Giải mã mẫu chính xác: hai record nhưng ba chunk

Ta chọn hai JSON Lines tối giản, tất cả đều là ASCII:

```text
{"id":1}\n
{"id":2}\n
```

Mỗi record gồm 8 byte JSON và **một byte LF** kết thúc dòng, tổng cộng **9 byte/record**. Body content ghép lại có **18 byte**:

```text
{"id":1}\n{"id":2}\n
```

Giả sử HTTP/1.1 sender chia 18 byte content thành ba chunk:

| Chunk | Chuỗi chunk-data, dùng `\n` biểu thị byte LF | Byte data | Chunk-size hệ 16 | Điều nhìn thấy ở tầng ứng dụng |
|---|---|---:|---|---|
| 1 | `{"id":1` | 7 | `7` | **Chưa hoàn tất** record 1 |
| 2 | `}\n{"id":` | 8 | `8` | Hoàn tất record 1, bắt đầu record 2 |
| 3 | `2}\n` | 3 | `3` | Hoàn tất record 2 |

**Byte stream chunked đầy đủ** (ký hiệu escape, không phải text body đã dechunk):

```text
7\r\n{"id":1\r\n8\r\n}\n{"id":\r\n3\r\n2}\n\r\n0\r\n\r\n
```

Chi tiết số byte:

| Phần HTTP/1.1 | Số byte |
|---|---:|
| `7\r\n` + 7 byte data + `\r\n` | 3 + 7 + 2 = 12 |
| `8\r\n` + 8 byte data + `\r\n` | 3 + 8 + 2 = 13 |
| `3\r\n` + 3 byte data + `\r\n` | 3 + 3 + 2 = 8 |
| `0\r\n\r\n` kết thúc | 5 |
| **Tổng byte của transfer-coded body** | **38** |
| **Số byte content sau dechunk** | **18** |
| **Số record nghiệp vụ** | **2** |

**Kết luận thực nghiệm:** 3 chunk chứa 2 record và tạo ra 38 byte truyền ở phần transfer-coded body, nhưng parser NDJSON chỉ cần **18 byte content** để rút ra hai record. Header/status line **không** nằm trong con số 38; overhead HTTP/TCP/TLS khác cũng không được tính ở đây.

## 5. Một chunk chứa nhiều record; một record nằm trong nhiều chunk

Không có phép ánh xạ cố định giữa số chunk và số record.

### Trường hợp A: hai record trong một chunk

Sender có thể phát một chunk có **18 byte** content:

```text
12\r\n{"id":1}\n{"id":2}\n\r\n0\r\n\r\n
```

`12` (hex) bằng **18** (decimal). Client gỡ chunked nhận hai dòng. **Một chunk, hai record.**

### Trường hợp B: một record trải qua hai chunk

Content chỉ là:

```text
{"id":1}\n
```

Sender chia thành:

```text
4\r\n{"id\r\n5\r\n":1}\n\r\n0\r\n\r\n
```

Chunk 1 gồm `{"id` (4 byte), chunk 2 gồm `":1}\n` (5 byte). Tổng 9 byte content tạo **một** record. Không được cố parse chunk 1 như JSON riêng.

### Trường hợp C: không có record hoàn chỉnh ở bất kỳ chunk đầu nào

Một record dài có thể được chia qua hàng trăm chunk hoặc lần đọc socket. Parser record phải **tích lũy đủ các byte theo delimiter/schema** rồi mới parse, đồng thời đặt giới hạn để tránh giữ dữ liệu vô hạn.

| Dữ liệu nhận trong một lần đọc | Hành vi đúng |
|---|---|
| Nửa JSON object | Giữ phần chưa đủ; **chưa parse** |
| Một object + newline + đầu object khác | Phát record đã hoàn chỉnh; giữ phần dư |
| Nhiều dòng JSON hoàn chỉnh | Có thể phát nhiều record trong **một lần đọc** |
| Chỉ newline của record vừa hoàn tất | Phát record đúng thời điểm delimiter được xác nhận |
| EOF khi vẫn còn phần dở dang | Xử lý theo hợp đồng: chấp nhận record cuối không LF **nếu hoàn chỉnh và được phép**, hoặc báo lỗi |

## 6. Vì sao một lần `read()` của socket cũng không phải một chunk?

HTTP/1.1 chạy trên TCP, một **byte stream không lưu ranh giới các lần ghi**. Ví dụ:

```mermaid
sequenceDiagram
    participant P as HTTP sender
    participant T as TCP + TLS + mạng
    participant R as Socket / HTTP reader
    P->>T: Chunk 1 (7 byte data)
    P->>T: Chunk 2 (8 byte data)
    P->>T: Chunk 3 (3 byte data)
    T-->>R: Lần read A: một phần chunk 1
    T-->>R: Lần read B: phần còn lại chunk 1 + chunk 2
    T-->>R: Lần read C: chunk 3 + last chunk
```

Sơ đồ chỉ minh họa một khả năng. Các ranh giới có thể bị chia/gộp theo nhiều cách khác, kể cả khi ứng dụng bên gửi gọi `write()` rồi `flush()`.

### So sánh ba loại “đợt”

| Từ ngữ | Nghĩa kỹ thuật | Điều nó không hứa |
|---|---|---|
| **TCP packet/segment** | Đơn vị truyền tải trên mạng | Không hứa chứa đúng một chunk |
| **HTTP/1.1 chunk** | Một phần content được đóng khung bằng size + CRLF | Không hứa đúng một JSON/CSV/SSE record |
| **Buffer từ `InputStream.read()`** | Byte hiện có mà API trả về trong lần đọc | Không hứa bắt đầu/kết thúc tại chunk hay record |

Thư viện HTTP bình thường còn **tự dechunk**. Code xử lý body của Java `HttpClient` hay browser `fetch()` thường **không thấy chunk-size lines**, chỉ nhận content bytes qua stream. Vì vậy việc mã ứng dụng “nhận buffer A, B, C” không cho biết server thật sự đã tạo bao nhiêu HTTP chunk.

## 7. Unicode: chunk có thể cắt giữa một ký tự UTF-8

Giả sử content text là `Sổ`. Khi encode UTF-8, nó gồm:

```text
S   = 53
ổ   = E1 BB 95
Tổng = 4 byte: 53 E1 BB 95
```

Sender được phép chia content bytes:

| Chunk | Dữ liệu hex | Ý nghĩa |
|---|---|---|
| 1 | `53 E1` | `S` và **byte đầu** của chữ `ổ` |
| 2 | `BB 95` | Hai byte còn lại của chữ `ổ` |

Sau dechunk, bộ giải mã UTF-8 phải ghép thành `53 E1 BB 95` rồi mới biểu diễn thành chuỗi `Sổ`. Nếu cố tạo String độc lập từ từng chunk, byte `E1` chưa đủ có thể bị thay bằng ký tự lỗi hoặc gây exception.

**Đúng:** sử dụng **stateful UTF-8 decoder** qua các buffer, hoặc tích lũy byte trọn record rồi decode. **Sai:** coi mọi phần `byte[]` nhận được là một chuỗi UTF-8 hoàn chỉnh.

Với Java, `InputStreamReader(..., StandardCharsets.UTF_8)` có decoder giữ trạng thái giữa các lần đọc. Với browser, `TextDecoder.decode(value, {stream: true})` hoặc `TextDecoderStream` phù hợp khi đọc các mảnh byte.

Hãy phân biệt cả **Unicode code point**, **UTF-16 code unit** và **UTF-8 byte**: `String.length()` trong Java hoặc `string.length` trong JavaScript không dùng để xác định kích thước HTTP chunk hay số byte content.

## 8. Hợp đồng bản ghi: JSON Lines/NDJSON khác một JSON array

Hai cách biểu diễn sau có mục đích và ranh giới khác nhau.

### JSON array: một tài liệu JSON

```json
[
  {"id": 1},
  {"id": 2}
]
```

Toàn bộ body là **một JSON document**. Dấu xuống dòng và khoảng trắng được phép trong cú pháp JSON, **không** xác định record độc lập. Ứng dụng có thể dùng parser JSON streaming để đọc phần tử array nếu parser hỗ trợ, nhưng không được tách bằng LF để lấy object.

### JSON Lines/NDJSON: một JSON value trên mỗi dòng

```text
{"id":1}
{"id":2}
```

Trong hợp đồng NDJSON, mỗi dòng được kết thúc bằng newline là một JSON text riêng. Media type thường gặp là `application/x-ndjson`; API cần công bố rõ format và schema thay vì mặc định mọi `application/json` đều là NDJSON.

| Tiêu chí | JSON array | NDJSON/JSON Lines |
|---|---|---|
| Đơn vị nội dung | Một JSON document chứa array | Mỗi dòng là một JSON value |
| Dấu phân cách record | Cấu trúc phần tử trong JSON array | LF hoặc CRLF theo quy ước được công bố |
| Có thể xử lý dần? | Có, khi dùng parser streaming nhận thức cú pháp JSON | Dễ hơn theo line parser và schema |
| Được parse mỗi HTTP chunk độc lập? | Không | **Cũng không** |
| Thể hiện được object chứa escaped newline? | Có | Có, newline **bên trong JSON string phải được escape** |

Trong JSON string, ký hiệu `"line1\nline2"` khi nằm trong văn bản JSON thực chất gồm **hai ký tự escape** `\` và `n`, không phải một byte LF dùng để tách record. Ngược lại, newline thực **bên ngoài** JSON text có thể là delimiter trong NDJSON.

### Record cuối có cần newline không?

Các biến thể JSON Lines có quy ước khác nhau. JSON Lines khuyến nghị kết thúc dòng cuối bằng LF, nhưng thường cho phép một JSON value cuối không có newline nếu nó hoàn chỉnh. **Hợp đồng API phải chọn rõ**: chấp nhận record cuối không delimiter, hay chỉ chấp nhận record đã được kết thúc bằng LF. Nếu kết nối ngắt bất thường trước khi HTTP framing hoàn tất thì record trông có vẻ hợp lệ cũng **không đủ để chứng minh toàn bộ response đã hoàn thành**.

## 9. CSV: dấu xuống dòng chưa chắc kết thúc một record

CSV thường là dạng dữ liệu theo dòng, nhưng **một trường được đặt trong dấu ngoặc kép có thể chứa CRLF hoặc LF** theo dialect CSV. Ví dụ:

```csv
id,description,amount
1,"Giao tại kho
cửa hàng số 2",120000
2,"Giao tận nhà",90000
```

Đoạn này thể hiện **header + hai data records**, dù số dòng vật lý nhìn thấy nhiều hơn ba. Nếu tự `split("\n")` và coi mỗi dòng là một bản ghi CSV, dữ liệu sẽ bị hỏng.

Các tầng phân tách:

1. HTTP parser gỡ chunked để tạo byte content.
2. Charset decoder chuyển byte thành text theo encoding.
3. **CSV parser đúng dialect** xử lý dấu `"`, dấu phẩy, escape, CRLF và quoted field.
4. Ứng dụng kiểm tra các cột `id`, `description`, `amount` theo schema.

**Đừng viết CSV parser chỉ bằng `readLine()`** khi hợp đồng cho phép newline bên trong quoted fields. Dùng thư viện parser CSV phù hợp; HTTP chunk boundary không sửa được lỗi này.

## 10. SSE: sự kiện phân cách bằng dòng trống, không bằng chunk

Server-Sent Events (SSE) có response content type `text/event-stream`:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
Transfer-Encoding: chunked

[các byte SSE được chunked encode thực tế]
```

Dòng trong ngoặc vuông chỉ là chú thích, **không phải phần chunked hợp lệ trên dây**. Sau dechunk, client có thể nhận:

```text
id: 101
event: progress
data: {"jobId":"J-42","progress":35}

id: 102
event: completed
data: {"jobId":"J-42","resultUrl":"/reports/R-42"}

```

Trong SSE, **dòng trống** kết thúc một event; các dòng `data:` liên tiếp có thể ghép thành payload của **cùng event** theo quy tắc SSE. Một HTTP chunk có thể chứa một nửa dòng `data:`, hai events hoặc nhiều hơn. Cả chuỗi SSE event vẫn có thể nằm trong **một HTTP response mở lâu**.

### Những điều dễ nhầm với SSE

- **Một SSE event ≠ một HTTP chunk.**
- **Một event ID ≠ một chunk ID.** Event ID giúp cơ chế reconnect/resume ở tầng ứng dụng nếu server có dữ liệu replay.
- Dấu `\n\n` phân cách events là **nội dung SSE**, không phải last chunk `0\r\n\r\n`.
- Các dòng bắt đầu bằng `:` có thể là comment/heartbeat; không phải record nghiệp vụ.
- Browser `EventSource` parse event stream theo định dạng SSE, thuận tiện hơn việc tự split theo chunk của `fetch()`.

Nếu cần kiểm soát việc replay sự kiện sau reconnect, backend phải lưu sự kiện hoặc nguồn trạng thái đủ để khôi phục. Chunked **không tự bảo đảm** delivery, replay hoặc exactly-once.

## 11. Multipart: boundary phân tách phần nội dung, không định message end

Với upload form file, có thể gặp:

```http
POST /v1/files HTTP/1.1
Host: api.shop.example
Content-Type: multipart/form-data; boundary=BOUNDARY123
Transfer-Encoding: chunked

[body multipart được chunked encode]
```

Body multipart **sau dechunk** chứa các delimiter kiểu:

```text
--BOUNDARY123\r\n
Content-Disposition: form-data; name="title"\r\n
\r\n
Bao cao\r\n
--BOUNDARY123\r\n
Content-Disposition: form-data; name="file"; filename="a.csv"\r\n
Content-Type: text/csv\r\n
\r\n
id,amount\r\n
1,120000\r\n
--BOUNDARY123--\r\n
```

Đây là **minh họa ký hiệu escape** để thấy byte CRLF và multipart parts. Một boundary có thể nằm vắt qua nhiều HTTP chunk hoặc socket buffers. Parser multipart phải tích lũy đúng bytes và áp dụng các quy tắc boundary/headers của từng part, không nhận diện dựa trên “mỗi lần read một part”.

**Hai cấp kết thúc khác nhau:**

- `--BOUNDARY123--` kết thúc các phần multipart **ở tầng media type**.
- Last HTTP chunk `0\r\n\r\n` kết thúc body **theo HTTP/1.1 transfer coding**.

Điều này cũng áp dụng với `multipart/byteranges` của response `206 Partial Content`. Multipart boundaries không thay `Content-Length`, chunked hoặc ranh giới stream theo phiên bản HTTP.

## 12. Định dạng nhị phân: length prefix của record vẫn khác chunk-size

Không phải hệ thống streaming nào cũng dùng newline. Một ứng dụng có thể định nghĩa record:

```text
[record_length: 4 byte big-endian][record_payload: record_length byte]
[record_length: 4 byte big-endian][record_payload: record_length byte]
...
```

Đây là một **định dạng ứng dụng minh họa**, không phải cách HTTP/1.1 đánh dấu chunk. Nó có thể được chuyển trong HTTP body dài tùy ý, qua HTTP/1.1 chunked hoặc HTTP/2–3 DATA frames.

Ví dụ ba byte record prefix còn nằm ở buffer A, byte cuối prefix và một phần payload ở buffer B. Parser ứng dụng phải giữ trạng thái tới khi đọc đủ **4 byte prefix**, rồi mới tính số byte payload cần nhận. Nó không được đồng nhất prefix với HTTP chunk-size.

### Phân biệt ba con số độ dài

| Con số | Đơn vị | Quyết định điều gì? |
|---|---|---|
| `Content-Length: N` | Byte content của HTTP message theo quy tắc | Độ dài content của **cả HTTP message** |
| Chunk-size `A` | 10 byte của một HTTP/1.1 chunk | Độ dài **một chunk-data** |
| Record length prefix `0000000A` | 10 byte payload của **một record do ứng dụng định nghĩa** | Độ dài **một bản ghi ứng dụng** |

Ba con số có thể bằng nhau trong một ví dụ may mắn, nhưng **không liên quan bắt buộc** về mặt giao thức.

## 13. HTTP/2 và HTTP/3: “DATA frame” cũng không phải record

HTTP/2 và HTTP/3 dùng cùng ngữ nghĩa HTTP (method, status, headers, content), nhưng **không dùng `Transfer-Encoding: chunked`** để framing.

| Tiêu chí | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Phần truyền nội dung | Chunked hoặc framing khác | DATA frames trên stream | DATA frames trong QUIC request stream |
| Dấu kết thúc | Last chunk / CL / một số close-delimited response | `END_STREAM` và quy tắc frame | Kết thúc QUIC stream hợp lệ |
| Có chunk-size hex? | Có khi dùng chunked | **Không** | **Không** |
| Một frame/chunk có đúng một business record? | **Không** | **Không** | **Không** |
| Định dạng record do đâu quyết định? | NDJSON, CSV, SSE, protobuf... | Vẫn cùng format ứng dụng | Vẫn cùng format ứng dụng |

```mermaid
sequenceDiagram
    participant C as Client HTTP/2
    participant S as Server HTTP/2
    C->>S: HEADERS: GET /v1/orders/stream, END_STREAM
    S-->>C: HEADERS: 200, content-type: application/x-ndjson
    S-->>C: DATA frame A: một phần record 1
    S-->>C: DATA frame B: hết record 1 và đầu record 2
    S-->>C: DATA frame C: hết record 2, END_STREAM
    Note over C: Ghép content rồi parse 2 NDJSON records
```

Ở HTTP/3, QUIC có stream độc lập; TCP packet hay QUIC packet vẫn **không quyết định ranh giới record**. Một gateway có thể nhận HTTP/2 và chuyển tiếp HTTP/1.1 dùng chunked: chunk boundaries ở phía upstream có thể hoàn toàn khác cách server ban đầu đóng DATA frames.

**Hệ quả:** code nghiệp vụ không được phụ thuộc vào các ranh giới bên dưới nếu muốn hoạt động đúng qua HTTP/1.1, HTTP/2, HTTP/3, reverse proxy và CDN.

## 14. Kiến trúc parser đúng: tách transport adapter khỏi record decoder

Một thiết kế stream consumer bền vững có thể tách ba trách nhiệm:

```mermaid
flowchart LR
    A["HTTP client / thư viện"] -->|"content bytes sau dechunk, stream-end"| B["Record framer theo media type"]
    B -->|"record bytes hoặc text đã hoàn chỉnh"| C["Schema parser/validator"]
    C --> D["Business handler"]
    A --> E["HTTP status, headers, lỗi mạng"]
    E --> F["Retry/resume/monitoring"]
```

- **HTTP client/library**: giải quyết Content-Length/chunked/END_STREAM, kiểm tra message hoàn chỉnh, cung cấp status/headers và content bytes.
- **Record framer**: tùy nội dung, giữ buffer một phần record, tìm delimiter newline, parse CSV quoted field hoặc đọc length prefix.
- **Schema parser**: xác minh mỗi record đúng JSON/schema/type, không phụ thuộc cách network gửi mảnh.
- **Business handler**: cập nhật dữ liệu, có chính sách giao dịch và chống lặp phù hợp.

Nguyên tắc này tránh cả hai lỗi cực đoan: **parse từng buffer độc lập** và **đợi gom toàn bộ body rất lớn vào RAM mới xử lý**.

### Stateful decoder cần giữ gì?

Với NDJSON UTF-8, ít nhất cần:

1. Phần bytes/chars chưa khép lại bằng newline.
2. Trạng thái decoder UTF-8 nếu decode qua buffer rời.
3. Tổng byte/record và các giới hạn tài nguyên.
4. Trạng thái HTTP stream có kết thúc hợp lệ hay bị hủy.
5. Offset, record ID hoặc checkpoint nếu nghiệp vụ yêu cầu phục hồi an toàn.

## 15. Java: đọc NDJSON theo dòng, không lệ thuộc HTTP chunk

Đoạn mã Java 11+ sử dụng `HttpClient`, nhận content dưới dạng `InputStream` đã được HTTP stack xử lý framing. `BufferedReader`/`InputStreamReader` giữ trạng thái khi bytes UTF-8 và dòng nằm vắt qua các lần đọc.

```java
import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class NdjsonStreamClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.shop.example/v1/orders/stream"))
            .timeout(Duration.ofSeconds(30))
            .header("Accept", "application/x-ndjson")
            .GET()
            .build();

        HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());

        if (response.statusCode() != 200) {
            try (InputStream ignored = response.body()) {
                throw new IllegalStateException(
                    "HTTP status: " + response.statusCode());
            }
        }

        try (InputStream stream = response.body();
             BufferedReader reader = new BufferedReader(
                 new InputStreamReader(stream, StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.isEmpty()) {
                    throw new IllegalArgumentException("NDJSON: dòng rỗng");
                }
                // Ở production: JSON parse + schema validation từng line.
                System.out.println("NDJSON record: " + line);
            }
        }
    }
}
```

**Ý nghĩa của ví dụ:**

- `BodyHandlers.ofInputStream()` không buộc client đợi toàn bộ body trước khi bắt đầu đọc.
- `BufferedReader.readLine()` trả về các dòng nội dung, **không phải HTTP chunks**; một dòng có thể cần nhiều lần đọc dưới HTTP stack.
- `InputStreamReader` xử lý việc byte UTF-8 của một ký tự rơi vào hai buffer khác nhau.
- Đây là ví dụ **định dạng NDJSON đã được API công bố**; code mới in dòng, **chưa parse JSON thực tế**.

**Giới hạn mẫu:** `readLine()` có thể tích lũy một dòng quá lớn, không phù hợp dữ liệu không tin cậy nếu thiếu giới hạn; ứng dụng thật cần một **bounded record reader**. Nếu API bắt buộc mỗi record kết thúc bằng LF, `readLine()` một mình không phân biệt record cuối thiếu LF và kết thúc đúng — cần chính sách và bộ đọc byte phù hợp. Với một stream sống lâu, timeout yêu cầu có thể phải được thiết kế lại thay vì chọn cố định 30 giây.

Miền `api.shop.example` là miền tài liệu, không phải dịch vụ chạy thật. Đừng chạy ví dụ vào production khi chưa biết hợp đồng, quyền truy cập và ý nghĩa mỗi event/record.

## 16. Java: khi cần kiểm soát byte và giới hạn từng record

Nếu yêu cầu kiểm tra đúng delimiter LF và giới hạn **số byte mỗi record**, có thể xây một lớp record framer trên `InputStream`. Ví dụ chuẩn Java sau hoạt động trên **content stream đã dechunk**:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public class BoundedNdjsonReader {
    private static final int MAX_RECORD_BYTES = 64 * 1024;

    public static void readRecords(InputStream input) throws IOException {
        ByteArrayOutputStream record = new ByteArrayOutputStream();
        byte[] buffer = new byte[4096];
        int count;
        while ((count = input.read(buffer)) != -1) {
            for (int i = 0; i < count; i++) {
                int b = buffer[i] & 0xff;
                if (b == 10) { // LF: kết thúc một record theo hợp đồng
                    emitRecord(record.toByteArray());
                    record.reset();
                } else {
                    if (record.size() >= MAX_RECORD_BYTES) {
                        throw new IOException("NDJSON record vượt giới hạn");
                    }
                    record.write(b);
                }
            }
        }
        if (record.size() > 0) {
            // Hợp đồng ví dụ này yêu cầu mọi record kết thúc bằng LF.
            throw new IOException("Record cuối thiếu LF");
        }
    }

    private static void emitRecord(byte[] raw) throws IOException {
        int len = raw.length;
        if (len > 0 && raw[len - 1] == 13) len--; // bỏ CR trong CRLF
        if (len == 0) throw new IOException("NDJSON có dòng rỗng");
        try {
            String json = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(raw, 0, len))
                .toString();
            // Production: parse JSON và validate schema tại đây.
            System.out.println("record: " + json);
        } catch (CharacterCodingException e) {
            throw new IOException("UTF-8 của record không hợp lệ", e);
        }
    }
}
```

Đây là **phần record decoder**, không phải HTTP parser hay ứng dụng hoàn chỉnh. Người gọi truyền `response.body()` sau khi đã kiểm tra status/media type. Code:

- Không giả định mỗi lần `input.read(buffer)` trả một record.
- Chỉ kết thúc một record khi đọc byte LF **trong content**, không phải CRLF của HTTP chunk framing.
- Cho phép record cắt giữa các buffer, và cho phép **nhiều record trong một buffer**.
- Giới hạn số byte trước LF, rồi decode UTF-8 **sau khi có trọn record**; byte của một ký tự UTF-8 không bị decode riêng giữa hai buffer.
- Chọn chính sách **record cuối phải có LF**. API khác có thể cho phép record cuối không LF nhưng phải validate JSON và hoàn tất HTTP response trước khi chấp nhận.

**Lưu ý tin cậy:** nếu ứng dụng ghi dữ liệu sau từng record, rồi body cuối cùng bị ngắt bất thường, một số record có thể **đã được xử lý** trước khi HTTP client báo lỗi. Cần cơ chế checkpoint/transaction/idempotency phù hợp, không coi lỗi stream là “chưa có record nào xử lý”.

## 17. Browser: `fetch()` và `ReadableStream` trả mảnh bytes tùy ý

Trên browser, `fetch()` có thể trả một đối tượng `Response` sau khi nhận headers. `response.body.getReader()` cung cấp các mảnh `Uint8Array`; **mỗi `value` không phải một HTTP chunk hoặc một NDJSON record**.

Mẫu sau xử lý UTF-8 và giữ phần line chưa hoàn chỉnh:

```javascript
async function consumeNdjson(url) {
  const response = await fetch(url, {
    headers: { Accept: "application/x-ndjson" }
  });
  if (!response.ok) throw new Error("HTTP " + response.status);
  if (!response.body) throw new Error("Response không có stream body");

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  const MAX_PENDING_CHARS = 64 * 1024; // giới hạn minh họa
  let pending = "";

  function handleLine(line) {
    const clean = line.endsWith("\r") ? line.slice(0, -1) : line;
    if (clean.length === 0) throw new Error("NDJSON: dòng rỗng");
    const record = JSON.parse(clean);
    console.log("record", record);
  }

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      pending += decoder.decode(value, { stream: true });

      let pos;
      while ((pos = pending.indexOf("\n")) !== -1) {
        handleLine(pending.slice(0, pos));
        pending = pending.slice(pos + 1);
      }
      if (pending.length > MAX_PENDING_CHARS) {
        throw new Error("NDJSON record quá dài");
      }
    }
    pending += decoder.decode(); // flush decoder tại EOF hợp lệ
    if (pending.length !== 0) {
      // Hợp đồng ví dụ yêu cầu LF cuối mỗi record.
      throw new Error("NDJSON record cuối thiếu LF");
    }
  } finally {
    reader.releaseLock();
  }
}
```

Điểm mấu chốt:

1. `TextDecoder(..., {stream: true})` giữ trạng thái Unicode qua những `Uint8Array` bị cắt giữa ký tự.
2. `pending` giữ text còn thiếu delimiter; một chunk từ reader có thể tạo nhiều record.
3. `JSON.parse` chỉ chạy khi có đủ một line theo **hợp đồng NDJSON**.
4. Nếu stream bị ngắt bất thường, `reader.read()` có thể reject. Không được coi những byte đang thiếu là record hoàn chỉnh.

**Giới hạn cần bổ sung khi dùng thật:** ví dụ giới hạn số UTF-16 code units của `pending`, **không phải giới hạn byte thô**; nên bổ sung budget byte tổng/record ở nơi thích hợp. Nếu `value` cực lớn, code có thể giữ nhiều line trong một lần nối `pending` trước khi tách; production cần giới hạn cả kích thước buffer, schema, tổng record, backpressure và UI workload. `fetch` cũng có thể tự decode HTTP content coding nên byte mà JS thấy không nhất thiết bằng byte nén trên dây.

## 18. Java server: hai lần `write()` không hứa hai HTTP chunks

JDK có HTTP server mẫu `com.sun.net.httpserver.HttpServer`. Code này phát **hai JSON lines** từ một stream response; ứng dụng cố ý ghi thành hai lần:

```java
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class NdjsonDemoServer {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8089), 0);
        server.createContext("/records", exchange -> {
            try {
                if (!"GET".equals(exchange.getRequestMethod())) {
                    exchange.sendResponseHeaders(405, -1);
                    return;
                }
                exchange.getResponseHeaders().set(
                    "Content-Type", "application/x-ndjson; charset=utf-8");
                exchange.getResponseHeaders().set("Cache-Control", "no-store");
                // API JDK HttpServer: length=0 chọn stream không biết trước,
                // HTTP/1.1 dùng chunked, KHÔNG phải Content-Length: 0.
                exchange.sendResponseHeaders(200, 0);
                try (OutputStream out = exchange.getResponseBody()) {
                    out.write("{\"id\":1}\n".getBytes(StandardCharsets.UTF_8));
                    out.flush();
                    out.write("{\"id\":2}\n".getBytes(StandardCharsets.UTF_8));
                }
            } finally {
                exchange.close();
            }
        });
        server.start();
        System.out.println("http://127.0.0.1:8089/records");
    }
}
```

### Cách chạy ở môi trường học riêng

Lưu mã thành `NdjsonDemoServer.java` rồi thực hiện trên máy có JDK hỗ trợ:

```bash
javac --add-modules jdk.httpserver NdjsonDemoServer.java
java --add-modules jdk.httpserver NdjsonDemoServer
```

Trong mã, `sendResponseHeaders(200, 0)` là **quy ước tham số của JDK HttpServer** để stream độ dài chưa xác định, không phải header `Content-Length: 0`.

Ngay cả khi code gọi `out.write(...)` hai lần và `flush()` một lần, không có giao kèo HTTP nào hứa phía nhận sẽ thấy đúng hai chunk hay hai lần `InputStream.read()`. Client đúng phải tách theo byte LF của NDJSON **sau khi HTTP library dechunk**.

Server ví dụ chỉ mở loopback, không phải server production: chưa có shutdown handler, cancellation, tracing, giới hạn concurrency hoặc bảo vệ dữ liệu nhạy cảm.

## 19. Thực hành bằng curl: xem content khác framing

Khi server học thử ở mục trước đang chạy:

```bash
curl --http1.1 -i http://127.0.0.1:8089/records
curl --http1.1 --raw -i -N http://127.0.0.1:8089/records
curl --http1.1 -v http://127.0.0.1:8089/records
```

Trong PowerShell 5.1, `curl` có thể là alias `Invoke-WebRequest`. Khi muốn gọi đúng binary, sử dụng `curl.exe`:

```powershell
curl.exe --http1.1 -i http://127.0.0.1:8089/records
curl.exe --http1.1 --raw -i -N http://127.0.0.1:8089/records
```

| Tùy chọn | Vai trò quan sát |
|---|---|
| `--http1.1` | Yêu cầu HTTP/1.1 |
| `-i` | In status/headers kèm body |
| `--raw` | Tắt tự giải mã transfer/content coding của curl để thấy chunk-size metadata nếu thực sự có chunked |
| `-N` | Giảm buffering của output curl |
| `-v` | Xem request/response metadata và kết nối |

Khi không dùng `--raw`, output thường là **hai dòng NDJSON đã dechunk**. Khi có `--raw`, bạn có thể thấy các chunk-size và last chunk; tuy nhiên **số lượng và kích thước chunk không được bảo đảm** bởi hai lần `out.write()` trong Java server. Dùng lệnh xem byte hex tại môi trường kiểm thử để tách rõ CRLF của HTTP framing và LF của NDJSON.

**Không chạy các ví dụ framing sai hoặc payload kiểm thử nguy hiểm lên hệ thống không sở hữu/không có quyền.** Với HTTPS và token thật, `curl -v` có thể lộ thông tin nhạy cảm; luôn che credential khi chia sẻ log.

## 20. Buffering, backpressure và cảm giác “không real-time”

Một API có thể ghi event ngay nhưng browser chỉ hiển thị sau vài giây. Điều đó **không chứng minh** server đã ghép record sai; có thể do buffering ở nhiều lớp:

```mermaid
flowchart LR
    A["Business producer"] --> B["Serializer / app buffer"]
    B --> C["HTTP chunking / stream"]
    C --> D["TCP, TLS, mạng"]
    D --> E["Reverse proxy / gateway buffer"]
    E --> F["Browser HTTP stack"]
    F --> G["Text decoder / record framer"]
    G --> H["UI render"]
```

### Những yếu tố cần đo

- **Thời gian có record ở producer** khác **thời gian flush**.
- **Thời gian tới byte content đầu tiên** khác **thời gian tới record hoàn chỉnh đầu tiên**.
- Proxy/CDN có thể buffer một số loại response; hạ tầng có thể áp dụng compression hoặc cache.
- Trình duyệt hoặc HTTP client có thể trả buffer không tương ứng write/chunk nguyên thủy.
- Một record lớn có thể không có delimiter cho đến khi toàn record được tạo.
- UI có thể render chậm do parse JSON, xử lý dữ liệu hoặc công việc CPU.

**Backpressure:** khi consumer chậm, producer cần giảm tốc hoặc giới hạn lượng đang đệm. Nếu không, server có thể tăng RAM không giới hạn, tạo queue backlog hoặc ngắt kết nối. Chunked bản thân **không cung cấp giao kèo backpressure nghiệp vụ**; phải dựa trên stream APIs, flow control và thiết kế ứng dụng.

## 21. Lỗi mạng: record đã xử lý không đồng nghĩa HTTP response hoàn tất

Xét response chunked NDJSON:

```text
7\r\n{"id":1\r\n
8\r\n}\n{"id":\r\n
```

Nếu socket ngắt ở đây, parser record có thể đã thấy **record 1 hoàn chỉnh** vì đã nhận `{"id":1}\n`. Tuy nhiên HTTP chunked message **chưa thấy last chunk `0\r\n\r\n`**, vì vậy **response chưa hoàn tất về mặt framing**.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: GET /records
    S-->>C: 200 OK + chunked
    S-->>C: Content đủ cho record 1 + một phần record 2
    Note over C: Có thể đã xử lý record 1
    S--xC: Kết nối ngắt trước last chunk
    Note over C: HTTP stream bị lỗi; không kết luận toàn bộ batch thành công
```

### Ba phạm vi thành công khác nhau

| Cấp | Khi nào được coi là xong? |
|---|---|
| **HTTP response header** | Client đã nhận status/headers; có thể vẫn đang chờ body |
| **Business record** | Parser xác định đủ record và schema hợp lệ; handler có thể đã commit tác động |
| **HTTP message/stream** | Body hoàn tất theo Content-Length/chunked/END_STREAM và không có lỗi truyền tải |

Do đó:

1. Nhận `200 OK` không có nghĩa body đủ.
2. Đã xử lý record 1 không có nghĩa stream chứa mọi record mong đợi đã hoàn tất.
3. Retry toàn stream có thể phát lại record 1. Consumer cần **record ID, deduplication, cursor/checkpoint, transactional processing** khi nghiệp vụ đòi tránh xử lý trùng.
4. Một record cuối không có LF và một stream bị truncate là hai tình huống cần kiểm tra riêng.

Với `POST` ghi dữ liệu, client timeout hoặc response bị cắt cụt không chứng minh server chưa thực hiện nghiệp vụ. Idempotency key/chính sách tra cứu trạng thái phải do API thực sự hỗ trợ.

## 22. Bảo mật và giới hạn tài nguyên khi ghép record

Một parser không được giữ vô hạn bytes chỉ vì chưa thấy delimiter record. Tác nhân không tin cậy có thể gửi một chuỗi rất dài không có LF, kích thước chunk nhỏ cực nhiều hoặc body nén giải ra dữ liệu khổng lồ.

| Rủi ro | Cách giảm thiểu |
|---|---|
| Record không có delimiter kéo dài vô hạn | Giới hạn **bytes/record** và tổng thời gian chờ |
| Nhiều chunks quá nhỏ | Giới hạn tốc độ, tổng byte, CPU/overhead theo HTTP stack |
| Body nén giải ra lớn bất thường | Giới hạn cả compressed bytes và decoded bytes |
| JSON sai hoặc schema không mong đợi | Validate từng record, không tin chỉ có dấu LF là hợp lệ |
| CSV multiline không kết thúc quote | Dùng CSV parser có giới hạn và trạng thái, phát hiện EOF sai |
| UTF-8 không hợp lệ | Decoder có chính sách báo lỗi rõ; không âm thầm thay ký tự trong dữ liệu quan trọng |
| Stream lỗi sau khi vài record đã commit | Deduplication/checkpoint, xử lý replay và đối soát |
| Proxy và origin bất đồng về framing | Từ chối `Content-Length`/`Transfer-Encoding` mâu thuẫn, dùng HTTP parser chuẩn cập nhật |
| Record chứa credential/dữ liệu cá nhân | Che log, phân quyền theo resource, bảo vệ HTTPS và dữ liệu lưu |

### Request smuggling liên quan gì?

HTTP request smuggling có thể xảy ra khi các hop hiểu **message boundary ở tầng HTTP** khác nhau, ví dụ request có header `Content-Length` và `Transfer-Encoding` mâu thuẫn. Đó là **vấn đề framing HTTP**, không giải quyết được bằng cách đổi JSONL delimiter. Nếu có dữ liệu dư bị hiểu là request tiếp theo, nguy cơ bảo mật xuất hiện ngay cả khi parser record hoạt động đúng.

Vì vậy, phải giữ hai lớp bảo vệ:

- **HTTP layer**: framing hợp lệ, chunk-size, CL/TE, timeout và giới hạn.
- **Content layer**: decode UTF-8, parse CSV/NDJSON/SSE, validate schema và giới hạn record.

## 23. Cache, redirect và content negotiation không đổi ranh giới record

Các cơ chế HTTP khác vẫn ảnh hưởng cách client nhận content nhưng **không biến chunk thành bản ghi**.

| Cơ chế | Ảnh hưởng đến dữ liệu nhận | Điều vẫn đúng |
|---|---|---|
| `Accept: application/x-ndjson` | Chọn representation NDJSON nếu server hỗ trợ | Record delim dựa trên NDJSON contract, không dựa HTTP chunk |
| `Content-Encoding: gzip` | Body trên dây là bytes nén | Sau dechunk và giải nén mới parse NDJSON/CSV/SSE |
| `Cache-Control: no-store` | Hướng dẫn không lưu response | Không quyết định kích thước chunk |
| `ETag` và `If-None-Match` | Cho cache kiểm tra selected representation | `304` không có content mới; không có NDJSON record mới để parse |
| `Location` với `307`/`308` | Client có thể tạo request mới tại URI khác | Mỗi response có framing/record stream riêng |
| `206 Partial Content` | Chỉ trả một dải byte của representation | Range có thể cắt giữa record; không parse tùy tiện như stream record độc lập |
| `202 Accepted` | Chấp nhận một job nhưng chưa xong nghiệp vụ | JSON job status khác các records ở một stream sau đó |

**Cảnh báo về `206 Partial Content`:** nếu tải một dải byte ở giữa NDJSON file, dải đó có thể bắt đầu ở **giữa một dòng**. Client cần biết offset/record boundary phù hợp và validator (như ETag) khi nối các dải; không được mặc định byte đầu là đầu record.

Với response `304 Not Modified`, cache dùng lại representation đã có theo HTTP semantics. Không được ngồi chờ `0\r\n\r\n` hay JSON body mới chỉ vì response trước đó từng stream theo chunked.

## 24. Những nhầm lẫn thường gặp

| Nhận định | Đúng/sai | Giải thích |
|---|---|---|
| “Một HTTP chunk luôn chứa một record.” | **Sai** | Không có bảo đảm mapping. |
| “Một record luôn phải vừa trong một chunk.” | **Sai** | Có thể trải nhiều chunk hoặc nhiều socket reads. |
| “Một lần `InputStream.read()` trả một chunk.” | **Sai** | HTTP stack dechunk và đọc theo buffer tùy thời điểm. |
| “Dữ liệu JSON có `}` là record xong.” | **Sai** | JSON array/object lồng nhau hoặc chuỗi có `}`; cần schema/parser. |
| “Dòng LF của NDJSON và CRLF của chunk là một.” | **Sai** | LF là **content**; CRLF chunk là **framing**. |
| “Với CSV, mỗi dòng vật lý là một record.” | **Không luôn đúng** | Quoted field có thể chứa newline. |
| “SSE event kết thúc khi HTTP chunk kết thúc.” | **Sai** | Event theo cú pháp `text/event-stream`. |
| “HTTP/2 DATA frame có đúng một record.” | **Sai** | Frame boundary không phải app boundary. |
| “Chunked tự mã hóa/nén gzip.” | **Sai** | Chunked là transfer coding/framing; gzip thuộc content/transfer coding riêng. |
| “Mỗi lần `write()` và `flush()` là một chunk chắc chắn.” | **Sai** | Stack và proxy có thể gộp/chia. |
| “200 OK là đã nhận hết record.” | **Sai** | Body có thể chưa đủ hoặc bị ngắt. |
| “Một record đã xử lý không thể bị phát lại.” | **Sai** | Replay/retry sau lỗi có thể tạo record trùng. |
| “Record framer có thể thay HTTP parser.” | **Sai** | Mỗi lớp có quy tắc ranh giới riêng. |

## 25. Bài tập thực hành và đáp án gợi ý

### Bài 1 — hai record, ba chunk

Cho:

```text
7\r\n{"id":1\r\n8\r\n}\n{"id":\r\n3\r\n2}\n\r\n0\r\n\r\n
```

Có bao nhiêu chunk data và bao nhiêu NDJSON record?

**Đáp án:** Ba chunk data có kích thước 7, 8, 3 byte; content sau dechunk gồm hai JSON lines, mỗi dòng 9 byte. Tổng content 18 byte, transfer-coded body 38 byte.

### Bài 2 — một chunk, hai record

Chunk-size là `12` (hex) và chunk-data gồm `{"id":1}\n{"id":2}\n`. Có phải 12 record?

**Đáp án:** Không. `12` (hex) = 18 byte, không phải số record; có **hai** record.

### Bài 3 — một record chia hai chunk

Chunk 1 chứa `{"id`, chunk 2 chứa `":1}\n`. Có nên parse JSON khi nhận chunk 1 không?

**Đáp án:** Không. Chỉ parse khi có đủ line sau dechunk.

### Bài 4 — byte UTF-8 cắt giữa chừng

Byte UTF-8 của `Sổ` là `53 E1 BB 95`. Nếu buffer A là `53 E1` và buffer B là `BB 95`, có nên tạo hai chuỗi UTF-8 độc lập?

**Đáp án:** Không. Dùng streaming decoder hoặc ghép bytes trước khi giải mã.

### Bài 5 — CSV quoted field

Một ô `description` chứa dấu xuống dòng trong dấu ngoặc kép. Nếu parse mỗi LF thành record có đúng không?

**Đáp án:** Không. Phải dùng CSV parser hiểu quoting và dialect.

### Bài 6 — SSE

Một HTTP chunk chứa phần cuối event 1 và phần đầu event 2. Số event phải xác định bằng gì?

**Đáp án:** Cú pháp SSE sau dechunk, gồm các dòng và dòng trống phân tách event; không phải số chunk.

### Bài 7 — HTTP/2

Server trả NDJSON bằng 4 DATA frames và `END_STREAM`. Có nhất thiết bốn record?

**Đáp án:** Không. Có thể 0, 1, 4 hoặc nhiều record tùy content và schema.

### Bài 8 — last chunk bị mất

Client đã xử lý record 1 từ stream chunked, nhưng kết nối bị mất trước last chunk. Stream có hoàn chỉnh?

**Đáp án:** Không. Một record có thể đã xử lý, nhưng HTTP message chưa hoàn tất; cần recovery/deduplication nếu retry.

### Bài 9 — JSON array

Body là `[{"id":1},{"id":2}]` và được chia thành 20 chunk. Có thể parse mỗi chunk như một JSON record?

**Đáp án:** Không. Đó là một JSON document; dùng parser JSON phù hợp, có thể streaming nếu hỗ trợ.

### Bài 10 — length prefix

Ứng dụng định nghĩa mỗi record bắt đầu bằng 4 byte length. Prefix của record được chia qua hai socket reads. Record framer phải xử lý thế nào?

**Đáp án:** Giữ trạng thái và tích lũy đủ 4 byte prefix trước khi đọc payload theo chiều dài khai báo, với giới hạn chống overflow.

### Bài 11 — byte range

Client tải `Range: bytes=100-199` của một file NDJSON. Có thể giả định byte đầu là dấu `{` đầu record?

**Đáp án:** Không. Range bắt đầu theo offset byte và có thể cắt giữa record; cần căn chỉnh delimiter, validator và quy tắc nối dải.

### Bài 12 — record không có newline cuối

HTTP stream kết thúc hợp lệ nhưng record cuối không có LF. Có tự động coi đó là lỗi?

**Đáp án:** Tùy hợp đồng. JSON Lines thường chấp nhận một JSON value cuối hợp lệ không LF, còn một API có thể quy định LF bắt buộc. Phải validate đúng format và phân biệt với stream bị truncate.

### Bài 13 — response 304

Cache gửi `If-None-Match` và server trả `304 Not Modified`. Có phải một chunk rỗng với một record JSON rỗng?

**Đáp án:** Không. `304` không có response content; cache dùng representation cũ theo quy tắc.

### Bài 14 — giới hạn tài nguyên

Client gửi một NDJSON record 1 GB không có LF nhưng các HTTP chunks đều nhỏ. Có an toàn vì từng chunk nhỏ?

**Đáp án:** Không. Record framer cần giới hạn tổng byte chưa có delimiter, không được chỉ nhìn kích thước chunk.

## 26. Checklist xây dựng consumer stream đúng

1. **Nhận diện media type:** đây là NDJSON, JSON array, CSV, SSE, multipart hay định dạng binary có length prefix?
2. **Phân biệt phiên bản HTTP:** HTTP/1.1 chunked, HTTP/2/3 DATA frames hay một cơ chế framing khác?
3. **Gỡ HTTP framing ở lớp thư viện:** code nghiệp vụ đang nhận đúng content bytes, không có chunk-size lines?
4. **Byte boundary:** có giả định một lần `read()`, một `Uint8Array`, một `DATA` frame hoặc một chunk = một record không?
5. **Unicode:** decoder có giữ trạng thái khi UTF-8 cắt giữa các buffer không?
6. **Record delimiter:** parser có dùng đúng quy tắc NDJSON LF, CSV quoting, SSE blank line hoặc length prefix không?
7. **Buffer:** có giữ mảnh record chưa đủ, phát nhiều records trong một buffer và xử lý record cuối theo hợp đồng không?
8. **Resource limit:** có giới hạn bytes/record, tổng bytes, tốc độ, thời gian chờ và mức giải nén không?
9. **HTTP completeness:** có phân biệt đã nhận headers, đã parse một số records và body thực sự kết thúc hợp lệ không?
10. **Partial success:** record đã commit có thể bị phát lại sau reconnect? Có ID/deduplication/checkpoint không?
11. **Cache/redirect/range:** dữ liệu có đến từ cache, dải byte giữa record hay URI khác? Có kiểm tra validator không?
12. **An toàn bảo mật:** các HTTP hop xử lý CL/TE nhất quán, không tiếp nhận framing mơ hồ hoặc lộ token/log?
13. **Quan sát:** đã kiểm tra content với và không với `curl --raw` mà không suy số record từ số chunk?
14. **Nghiệp vụ:** status HTTP và trạng thái từng record/job đã được hiểu ở các cấp khác nhau chưa?

**Điểm cần ghi nhớ:** **chunk truyền tải** thuộc lớp xác định cách byte đi qua HTTP và kết nối; **bản ghi dữ liệu nghiệp vụ** thuộc lớp content format và hợp đồng của ứng dụng. HTTP/1.1 chunk-size, HTTP/2/3 DATA frames, TCP packets và các buffer đọc **không có quan hệ một-một với NDJSON record, CSV row, SSE event hoặc bản ghi nhị phân**. Hãy để HTTP library hoàn tất framing, giữ các mảnh chưa đủ trong record framer, decode UTF-8 đúng trạng thái, parse/validate theo format và xử lý stream lỗi với giới hạn cùng cơ chế chống trùng phù hợp. Đó là nền tảng để xử lý nội dung HTTP streaming **đúng, an toàn và không phụ thuộc cách mạng chia nhỏ dữ liệu**.
