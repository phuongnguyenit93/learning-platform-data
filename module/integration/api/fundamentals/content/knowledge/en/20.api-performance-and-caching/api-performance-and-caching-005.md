# Nén dữ liệu, truyền dữ liệu lớn và các đánh đổi về tài nguyên

## 1. Dữ liệu lớn làm chậm API ở những đâu?

Một hệ thống tích hợp cho phép đối tác tải danh sách 800.000 đơn hàng. Mỗi đơn có vài chục trường JSON, kích thước không nén khoảng 160 MB. Một phương án ngây thơ có thể là:

```http
GET /v1/orders?limit=800000 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Accept: application/json
```

Server thực hiện `SELECT` lớn, chuyển toàn bộ kết quả thành một mảng trong RAM, serialize thành JSON, nén rồi mới trả. Client cũng đợi đủ body mới parse. Thiết kế này có thể gặp đồng thời:

- **Latency đến byte đầu tiên cao** vì chờ truy vấn/serialize/nén.
- **Peak memory lớn** vì giữ DB rows, object và chuỗi JSON cùng lúc.
- **Băng thông cao** nếu không nén hoặc response quá rộng.
- **CPU tốn kém** nếu nén quá mạnh hoặc giải nén nhiều request cùng lúc.
- **Timeout** tại client, reverse proxy, API gateway và upstream.
- **Khó phục hồi** khi đứt mạng ở gần cuối file.
- **Rủi ro bảo mật** nếu một caller có thể tạo phản hồi nặng làm cạn tài nguyên chung.

Giải pháp không phải luôn bật nén mức cao nhất. Có những lựa chọn ở các tầng khác nhau:

1. **Không gửi dữ liệu không cần thiết**: filtering, sparse fields, pagination, delta sync.
2. **Nén nội dung**: gzip, Brotli, Zstandard tùy client/server và môi trường.
3. **Truyền theo luồng**: đọc, tạo, gửi và xử lý từng phần với backpressure.
4. **Truyền theo phần có thể tiếp tục**: byte ranges, chunked uploads hoặc resumable protocol được định nghĩa rõ.
5. **Tận dụng cache/CDN/object storage** khi phù hợp với quyền truy cập và tính mới dữ liệu.
6. **Đặt ngân sách tài nguyên**: CPU, RAM, I/O, concurrency, bytes và độ sâu/chi phí truy vấn.

Trong chương **Hiệu năng, bộ nhớ đệm và sử dụng tài nguyên** của module `INTEGRATION_API_FUNDAMENTALS`, bài học này đặt các kỹ thuật đó vào **hợp đồng giao tiếp giữa các hệ thống**: client phải biết biểu diễn nào được trả, encoding nào được dùng, cách nhận kết quả từng phần, hành vi khi đứt kết nối, cache và lỗi HTTP. Ta sẽ luôn xem xét đồng thời bảo mật, độ tin cậy, hiệu năng và tính tương thích.

## 2. Bốn thước đo không được đánh đồng

Một response “nhanh hơn” có thể nhanh theo nghĩa này nhưng tốn hơn theo nghĩa khác.

| Thước đo | Câu hỏi | Điểm đánh đổi |
| --- | --- | --- |
| **Latency** | Bao lâu client nhận byte đầu tiên và hoàn tất công việc? | Nén mạnh giảm byte nhưng có thể tăng CPU và thời gian đợi. |
| **Throughput** | Bao nhiêu request hoặc MB mỗi giây có thể phục vụ? | Nén và parse cùng lúc có thể dùng nhiều lõi CPU. |
| **Peak memory** | Server/client giữ tối đa bao nhiêu dữ liệu cùng lúc? | Buffer toàn body đơn giản hơn stream nhưng có nguy cơ O(size). |
| **Network/IO cost** | Bao nhiêu byte thật sự truyền qua đường mạng và đọc/ghi lưu trữ? | Nén giảm bytes, nhưng có thể tăng CPU, cache variants và temporary files. |

Thường còn phải đo **TTFB** (*time to first byte*), **time to complete**, p95/p99, số kết nối đang mở, mức sử dụng CPU, garbage collection, băng thông outbound, pin thiết bị di động và tỷ lệ request đứt giữa chừng.

### 2.1. Ước lượng mô hình chi phí

Một cách đơn giản để đặt câu hỏi, không phải công thức dự báo chính xác:

```text
Thời gian hoàn tất ≈
  thời gian chờ/truy vấn DB
  + thời gian serialize
  + thời gian nén
  + thời gian truyền bytes trên mạng
  + thời gian giải nén/parse
  + thời gian đợi do queue/backpressure
```

Các bước có thể **chồng lấp** khi streaming, vì vậy phép cộng chỉ để phân rã nguồn chi phí. Nếu pipeline hoạt động song song, tổng thời gian chịu ảnh hưởng của đường găng, tốc độ từng stage, số worker và mức buffer; không đơn thuần là tổng của mọi thời gian.

### 2.2. Ví dụ định lượng có điều kiện

Giả sử JSON 20 MiB, sau gzip còn 4 MiB. Số byte tải giảm khoảng 80% trong ví dụ đó. Nhưng nếu mạng rất nhanh và server CPU đang bão hòa, việc nén thêm có thể khiến **latency cuối tăng**. Trên mạng di động chậm, lượng bytes giảm thường có ích hơn, nhưng giải nén trên thiết bị yếu cũng tiêu tốn CPU và năng lượng.

**Không suy một tỷ lệ nén cố định cho mọi dữ liệu.** JSON nhiều field lặp có thể nén tốt; ảnh JPEG, video MP4 hoặc file đã nén thường nén bổ sung rất ít.

## 3. Ba tầng dễ nhầm: representation, content coding và framing

HTTP phân biệt **định dạng dữ liệu**, **mã hóa nội dung** và **cách thông điệp được truyền**.

| Tầng | Ví dụ | Nói về điều gì? |
| --- | --- | --- |
| Media type / representation | `Content-Type: application/json` | Cách hiểu nội dung ứng dụng sau khi xử lý content codings. |
| Content coding | `Content-Encoding: gzip` | Representation content được mã hóa/nén theo coding được công bố. |
| HTTP message framing / transport | `Transfer-Encoding: chunked` ở HTTP/1.1; DATA frames ở HTTP/2/3 | Cách truyền và xác định ranh giới body trên kết nối. |
| Ứng dụng phân đoạn | NDJSON records, multipart upload parts, cursor pages | Ranh giới và ý nghĩa các phần theo hợp đồng ứng dụng. |

### 3.1. Content-Encoding không đổi JSON thành định dạng khác

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

<gzip-compressed bytes representing JSON>
```

Sau khi giải mã content coding gzip, client nhận **JSON**. `Content-Type` không phải `application/gzip` chỉ vì representation JSON đang được nén bằng HTTP content coding.

Ngược lại, nếu endpoint cho tải **một file .gz như tài nguyên riêng**, API có thể trả media type của file đó, và không nhất thiết gắn `Content-Encoding: gzip`. Hai trường hợp có semantics khác nhau cho cache, giải nén và download.

### 3.2. `Transfer-Encoding: chunked` không phải gzip

Trong HTTP/1.1, `Transfer-Encoding: chunked` cho phép gửi body theo các chunk có framing, chẳng hạn khi không biết kích thước cuối. Nó **không giảm số byte của nội dung bằng nén**. Trong HTTP/2 và HTTP/3, framing diễn ra qua các frames/streams của giao thức; không áp dụng chunked transfer coding kiểu HTTP/1.1.

“Trả response theo chunk” có thể chỉ **chuyển dần byte qua network**, không có nghĩa các chunk trùng với một JSON object, một dòng NDJSON hay một record nghiệp vụ. Client phải parse theo **ngữ pháp ứng dụng**, không dựa vào boundary của TCP hay HTTP DATA frames.

### 3.3. Content-Length và dữ liệu đã nén

Với một response có `Content-Encoding: gzip` và `Content-Length`, length thể hiện **số octet của content được truyền ở dạng đã được content-encoded** theo HTTP semantics, không phải kích thước JSON sau giải nén. Nếu truyền streaming không xác định trước độ dài, server có thể không gửi `Content-Length`; HTTP framing sẽ đảm bảo ranh giới thông điệp.

Không tính `Content-Length` bằng độ dài chuỗi JSON chưa nén rồi gắn vào response đã gzip: điều đó có thể gây truncation, parsing failure hoặc desynchronization.

## 4. Thương lượng nén bằng Accept-Encoding

Client cho server biết những content codings có thể chấp nhận qua `Accept-Encoding`:

```http
GET /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Encoding: br, gzip;q=0.8, identity;q=0.5
```

`q` là **quality value** (mức ưu tiên tương đối) trong khoảng 0 đến 1. Ví dụ này cho biết client chấp nhận Brotli (`br`) ưu tiên cao hơn gzip (`q=0.8`), và cho phép dạng không content coding (`identity`) với mức ưu tiên thấp hơn.

Nếu server hỗ trợ và có lý do nén, nó có thể đáp:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
Vary: Accept-Encoding
Cache-Control: private, no-store

<Brotli-encoded JSON bytes>
```

**`Accept-Encoding` không phải một lệnh bắt buộc server phải nén.** Provider có thể chọn identity khi phù hợp, ví dụ response nhỏ hoặc loại dữ liệu đã nén, miễn đáp ứng các ràng buộc chấp nhận của request và contract.

### 4.1. `q=0` có nghĩa không chấp nhận

```http
Accept-Encoding: gzip;q=0, br;q=1
```

Trong ví dụ, **không được chọn gzip** vì client đã từ chối. Dùng cách dò substring `header.includes("gzip")` mà không parse quality values là anti-pattern: nó có thể chọn một coding client đã cấm.

`identity` thường được xem là chấp nhận được trừ khi bị loại trừ rõ bằng `identity;q=0` hoặc wildcard `*;q=0` theo quy tắc `Accept-Encoding`. Nếu server không thể tạo một representation với content coding được chấp nhận, có thể gặp `406 Not Acceptable` theo ngữ nghĩa thương lượng nội dung; không tự bỏ qua sở thích đã biểu thị để phát nội dung client không giải mã được.

### 4.2. `Accept-Encoding` vắng mặt không đồng nghĩa phải gzip

Theo HTTP, một request không có `Accept-Encoding` không biểu đạt ràng buộc lựa chọn coding như khi client đã đưa danh sách. Tuy nhiên, vì lý do tương thích, provider thường có thể chọn **identity** nếu không rõ client có hỗ trợ một coding mới hay không. Không được giả định mọi client đều đọc được `br` hoặc `zstd`.

### 4.3. Ai quyết định codec?

Origin server, reverse proxy hoặc CDN có thể thực hiện thương lượng/nén tùy deployment. Quan trọng là response tới client có **`Content-Encoding` chính xác, `Vary` thích hợp, `Content-Length` đúng nếu có, và body tương ứng**. Nếu gateway nén hoặc giải nén, nó phải điều chỉnh metadata/ETag/cache behavior đúng; không gửi header nói gzip khi body là JSON thuần.

## 5. gzip, Brotli, Zstandard và dữ liệu vốn đã nén

| Coding/định dạng | Đặc điểm khái quát | Dùng trong API khi nào? | Đánh đổi |
| --- | --- | --- | --- |
| **gzip** | Phổ biến và tương thích rộng với HTTP clients. | JSON, XML, CSV, text theo nhu cầu. | Compression level cao hơn có thể tốn CPU. |
| **Brotli (`br`)** | Thường đạt tỷ lệ nén tốt với nhiều nội dung text, đặc biệt asset tĩnh. | JSON/text khi client và hạ tầng hỗ trợ. | Encoder ở cấu hình mạnh có thể tốn CPU/latency; cần benchmark. |
| **Zstandard (`zstd`)** | Có các cấu hình tốc độ/tỷ lệ nén đa dạng, hỗ trợ một số workload hiện đại. | Truyền dữ liệu lớn giữa các consumer có hỗ trợ; file/log pipelines theo hợp đồng. | Phải xác minh client/proxy/SDK hỗ trợ content coding và dictionary nếu áp dụng. |
| **identity** | Không áp content coding thêm. | Dữ liệu nhỏ, đã nén, hoặc cần byte offsets ổn định. | Có thể truyền nhiều byte hơn với dữ liệu text. |
| **File format đã nén** | JPEG, MP4, ZIP, PDF tùy cấu trúc nội bộ. | Download/upload tài nguyên tương ứng. | Thêm gzip toàn payload thường ít lợi, có thể tăng CPU hoặc phình dữ liệu. |

Không có “mức nén tốt nhất” áp cho mọi loại payload. Brotli mức cao có thể thích hợp cho **tài nguyên tĩnh nén trước** nhưng không thích hợp cho response động phải trả trong vài mili-giây. Zstandard có thể rất hiệu quả trong một hệ tích hợp đã kiểm soát cả hai đầu, nhưng khả năng tương thích của browser, proxy, API gateway và SDK cần được kiểm thử thực tế.

### 5.1. Chọn theo dữ liệu và SLO, không chỉ benchmark kích thước

Một bảng đánh giá nên gồm:

```text
payloadSizeBefore / payloadSizeAfter
compressionWallTime / decompressionWallTime
CPU time và memory peak
TTFB / total response time / p95-p99
cache hit ratio / outgoing bytes
failure rate / client compatibility
```

Nếu nén mạnh giúp giảm thêm 2% bytes nhưng làm CPU tăng 80% và p99 xấu đi, cấu hình đó có thể không phù hợp với API động. Đây chỉ là ví dụ đánh đổi, **không phải tỷ lệ nén hay chi phí chung**.

### 5.2. Cẩn thận khi nén nhiều lớp

```http
Content-Encoding: gzip, br
```

Nếu có nhiều content codings, chúng được liệt kê **theo thứ tự áp dụng khi mã hóa**; client cần giải mã theo chiều ngược lại. Thiết kế nhiều lớp có thể làm tăng độ phức tạp, CPU và lỗi tương thích; không nên tự xếp gzip rồi br chỉ vì nghĩ “hai lần nén tốt hơn một lần”.

## 6. Vary, ETag và cache cho representation được nén

Một URI có thể có nhiều **biến thể representation** tùy content coding:

```http
GET /v1/catalog HTTP/1.1
Accept-Encoding: gzip
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
ETag: "catalog-v17-gzip"
Cache-Control: public, max-age=120
```

Client khác:

```http
GET /v1/catalog HTTP/1.1
Accept-Encoding: identity
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Encoding
ETag: "catalog-v17-identity"
Cache-Control: public, max-age=120
```

`Vary: Accept-Encoding` cho cache biết việc chọn representation phụ thuộc request header `Accept-Encoding`. Nếu thiếu `Vary`, shared cache có nguy cơ tái sử dụng body gzip cho client không hỗ trợ gzip hoặc ngược lại.

### 6.1. Strong ETag và encoded bytes

Strong ETag biểu thị sự tương đương chặt của selected representations. Hai variants có content codings khác nhau có **representation data khác nhau**, nên không dùng cùng **strong ETag** cho gzip và identity khi bytes khác. Một `W/"catalog-v17"` weak validator có thể được dùng cho các variants có ý nghĩa tương đương nếu chính sách phù hợp; nhưng **`If-Range` yêu cầu strong validator thích hợp**.

ETag không nhất thiết là hash mật mã; không dùng nó thay content integrity/security signature. Và đừng tự thay ETag sau gzip mà không thống nhất with origin/CDN validators.

### 6.2. 304 và revalidation

```http
GET /v1/catalog HTTP/1.1
Accept-Encoding: gzip
If-None-Match: "catalog-v17-gzip"
```

Nếu điều kiện thỏa và theo HTTP semantics, server có thể trả `304 Not Modified` để client dùng cached representation phù hợp. `304` **không chứa response content mới**; nó không có nghĩa server gửi lại body gzip kích thước 0. Cần nhất quán cache metadata/variant, đặc biệt khi CDN tự động chuyển encoding.

### 6.3. Dữ liệu riêng tư không nên shared cache chỉ vì đã nén

`Content-Encoding: gzip` không làm dữ liệu riêng tư trở thành công khai. Với order, statement hoặc report của từng user, cân nhắc:

```http
Cache-Control: private, no-store
Vary: Accept-Encoding
```

`private` ngăn shared cache lưu response theo cache semantics; `no-store` yêu cầu cache không lưu response. Phải cấu hình gateway/CDN đúng, tránh cache theo URL mà bỏ qua caller/tenant. `Vary` không thay authorization.

## 7. Nén có điều kiện: threshold, content type, tính động và latency

Mô hình quyết định:

```mermaid
flowchart TD
    A["Response được tạo"] --> B{"Có payload đủ lớn để nén?"}
    B -->|Không| I["Identity"]
    B -->|Có| C{"Content type và dữ liệu có nén tốt?"}
    C -->|Không / đã nén| I
    C -->|Có| D{"Client chấp nhận codec phù hợp?"}
    D -->|Không| I
    D -->|Có| E{"CPU, latency, privacy và streaming policy cho phép?"}
    E -->|Có| F["Dùng content coding được chọn"]
    E -->|Không| I
    F --> G["Đúng Content-Encoding, Vary, validator"]
    I --> G
```

Đây là **decision flow minh họa**, không phải thuật toán thương lượng đầy đủ theo HTTP. Nếu client cấm identity và mọi coding khả dụng cũng bị cấm, phải xử lý điều kiện thương lượng thay vì luôn chọn identity.

### 7.1. Vì sao response nhỏ thường không đáng nén?

Một JSON 180 bytes có thể phình ra do framing/header và chi phí thiết lập stream nén; tỷ lệ bytes giảm không chắc bù overhead CPU. Trên kết nối có RTT cao, thời gian network round-trip có thể chi phối hơn vài chục bytes payload. Threshold nên benchmark theo **loại nội dung và workload**, không lấy một con số cứng cho mọi hệ thống.

### 7.2. Nén trước hay nén khi trả?

- **Precompression:** hợp với asset tĩnh/versioned như CSS, JS, file catalog xuất bản; có thể tạo sẵn gzip/br variants và cache.
- **On-the-fly compression:** hợp với JSON động; tiêu tốn CPU ở mỗi cache miss/request, cần concurrency budget.
- **Compression tại edge:** giảm outbound bytes từ CDN tới client; phải điều chỉnh headers/cache variants/ETags đúng và cân nhắc truyền từ origin tới edge.

Đối với JSON cá nhân hóa, không precompress toàn bộ biến thể theo từng user một cách bừa bãi vì storage, invalidation và nguy cơ lộ dữ liệu qua shared cache.

### 7.3. Đừng nén dữ liệu chỉ vì middleware tự bật

Middleware compression đặt toàn cục có thể vô tình nén file ZIP, video, output SSE cần flush liên tục hoặc body chứa bí mật xen lẫn attacker-controlled input. Cần policy loại media, kích thước, TLS threat model, response streaming và hạ tầng.

## 8. Bảo mật khi nén: zip bomb, lộ bí mật và cạn tài nguyên

Nén không phải một cơ chế bảo mật. Nó tạo thêm những nguy cơ đặc thù.

### 8.1. Decompression bomb

Một request body nén có thể chỉ 200 KiB trên mạng nhưng giải nén thành hàng trăm MiB hoặc nhiều GiB. Nếu server chỉ kiểm tra `Content-Length` trên **bytes đã nén**, attacker có thể ép parser chiếm RAM/CPU cực lớn.

Biện pháp:

- Giới hạn cả **compressed bytes** lẫn **decompressed bytes** và thời gian/CPU xử lý.
- Giới hạn tỷ lệ nở, nesting depth, số file entries, kích thước uncompressed của archive khi nhận ZIP.
- Giải nén bằng streaming khi có thể, áp hard limit trước khi tạo object/JSON tree.
- Đặt timeout, queue/concurrency budgets và ngắt request khi vượt ngưỡng.
- Không sử dụng tên file/path từ archive mà thiếu kiểm tra traversal, zip-slip, symlink và loại file.

### 8.2. Compression side channel

Nếu một response nén cùng lúc chứa **secret** và dữ liệu do attacker kiểm soát hoặc khiến attacker có thể đo kích thước response lặp đi lặp lại, tỷ lệ nén có thể tiết lộ thông tin về secret (những họ tấn công như BREACH trong ngữ cảnh thích hợp). HTTPS/TLS **không tự loại bỏ** side channel dựa trên kích thước ciphertext.

Tùy threat model, có thể:

- Không phản chiếu dữ liệu attacker-controlled cùng secret trong một compression context.
- Tách response bí mật và public data, hạn chế cross-origin access.
- Không nén response cực kỳ nhạy cảm có cấu trúc dễ khai thác.
- Thiết kế CSRF/XSS và session protections thích hợp; chống probing/rate limit.
- Cân nhắc padding/rotation secrets khi thực sự cần, nhưng không coi padding đơn lẻ là cách chữa toàn diện.

Không đưa password, API key, session token hoặc private key vào JSON response chỉ vì đang dùng nén/TLS.

### 8.3. Nén input không bỏ qua xác thực và validation

Pipeline request hợp lý về logic:

```text
HTTP framing và giới hạn input bytes
  → xác định Content-Encoding được hỗ trợ
  → giải nén có giới hạn/chống bomb
  → parse media type và schema
  → xác thực/phân quyền
  → business validation và transaction
```

Vị trí thực tế của authentication, quota và rejection sớm có thể khác vì cần chặn request không tin cậy trước khi tiêu tốn CPU giải nén. **Điều bắt buộc là không bỏ kiểm tra bảo mật ở bất kỳ ranh giới nào** và không cho parser nhận dữ liệu chưa qua giới hạn phù hợp.

## 9. Streaming: xử lý từng phần thay vì giữ toàn bộ trong RAM

Để giảm memory peak, server có thể:

1. Đọc dữ liệu từ DB theo cursor hoặc pages có giới hạn.
2. Serialize từng record.
3. Đưa từng phần qua optional compression stream.
4. Gửi ra network khi downstream sẵn sàng nhận.
5. Client decode/parse từng phần và cập nhật kết quả theo contract.

```mermaid
flowchart LR
    DB["DB cursor/pages"] --> S["Serializer từng record"]
    S --> C["Optional compression stream"]
    C --> N["HTTP response stream"]
    N --> D["Client decompressor"]
    D --> P["Incremental parser"]
    P --> B["Business consumer"]
```

**Streaming không đồng nghĩa dữ liệu cuối ít hơn.** Nếu client vẫn yêu cầu tất cả 800.000 đơn, tổng byte không nén có thể giữ nguyên. Lợi ích nằm ở **TTFB, peak memory và khả năng xử lý sớm**, kèm đánh đổi là kết nối lâu hơn và xử lý lỗi sau khi đã gửi headers.

### 9.1. Backpressure: không được tạo dữ liệu nhanh hơn nơi nhận

Nếu DB đọc 100.000 rows/s nhưng network/client chỉ tiêu thụ 1.000 rows/s, một pipeline không có backpressure sẽ buffer tăng liên tục. Streaming đúng cần cho phép tầng downstream báo chậm, để upstream **tạm dừng đọc hoặc giảm tốc**, giữ memory bounded.

Các runtime như Node streams, Java reactive streams, async iterators hoặc HTTP/2 flow control cung cấp những thành phần hỗ trợ, nhưng **không tự đảm bảo cả pipeline end-to-end** nếu code giữa đường tự gom tất cả rows vào mảng.

### 9.2. Độ lớn buffer và concurrency

Memory peak của một kết nối thường bao gồm buffers tại DB driver, serializer, compression library, HTTP stack và client parser. Nếu có 1.000 downloads đồng thời, mỗi download giữ 4 MiB buffer, riêng tầng buffer giả định đã cần khoảng 4 GiB RAM. Đây là phép ước lượng minh họa, không kể hệ điều hành, app objects hoặc allocator overhead.

Vì vậy, phải đặt concurrency limit, chunk size/buffer thresholds và cancellation policy phù hợp; không đơn giản bật streaming rồi cho số luồng vô hạn.

## 10. Chọn cấu trúc dữ liệu cho response truyền theo luồng

Một JSON array lớn:

```json
[
  {"id":"ORD-1","status":"paid"},
  {"id":"ORD-2","status":"shipped"}
]
```

có thể streaming từng byte, nhưng **đa số JSON parsers thông thường cần đủ cấu trúc JSON** trước khi trả một object hoàn chỉnh. Muốn parse incremental, cần parser streaming có hiểu mảng, chuỗi escape và nesting.

### 10.1. NDJSON / JSON Lines

```text
{"id":"ORD-1","status":"paid"}
{"id":"ORD-2","status":"shipped"}
{"id":"ORD-3","status":"delivered"}
```

Mỗi dòng là một JSON text độc lập, cho phép xử lý từng record. Media type `application/x-ndjson` được dùng khá phổ biến theo quy ước; **không mặc nhiên là media type chuẩn được mọi client hiểu**. Hợp đồng phải nói encoding (thường UTF-8), delimiter newline, xử lý blank lines, escape, max line length và semantics record cuối.

### 10.2. Server-Sent Events (SSE)

```text
event: order.updated
id: evt-102
data: {"id":"ORD-2","status":"shipped"}

```

SSE có `Content-Type: text/event-stream`, format event riêng và phù hợp **push thông báo một chiều**. Nó không mặc định thay thế file download, không có bảo đảm exactly-once và cần lưu ý reconnect/replay (`Last-Event-ID`), auth, proxy buffering và CORS.

### 10.3. Trang dữ liệu và file export

| Hình thức | Khi hợp lý | Giới hạn |
| --- | --- | --- |
| Paginated JSON | Client cần duyệt một phần, sắp xếp/lọc, UI thông thường. | Cần cursor/consistency và nhiều requests. |
| NDJSON stream | Consumer backend xử lý từng record tuần tự. | Lỗi giữa stream, không tự có random access/resume. |
| SSE | Thông báo tiến độ/events liên tục. | Kết nối lâu, replay/backpressure cần policy. |
| CSV/Parquet file export | Dataset lớn, ETL/warehouse/đối soát. | Job async, storage, URL expiry, schema/format/metadata. |
| Byte-range download | File đã có và cần resume hoặc đọc đoạn. | Representation/version phải ổn định. |

**“Có thể stream” không có nghĩa “khả năng resume miễn phí”.** Resume cần một **checkpoint/offset/operation version hoặc byte range** có semantics rõ.

## 11. Server-side streaming với backpressure: ví dụ Node.js

Một server có thể stream NDJSON từ DB cursor thay vì tạo một mảng lớn:

```javascript
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";

async function streamOrders(req, res, db, auth) {
  // Middleware trước đó phải xác thực và xác định auth.tenantId tin cậy.
  // Query/cursor phải áp row-level authorization và có timeout/cost budget.
  const cursor = db.iterateAuthorizedOrders({
    tenantId: auth.tenantId,
    maxRows: 50000
  });

  async function* encodeRows() {
    for await (const row of cursor) {
      yield JSON.stringify({
        id: row.id,
        status: row.status,
        totalMinor: row.totalMinor
      }) + "\n";
    }
  }

  res.writeHead(200, {
    "Content-Type": "application/x-ndjson; charset=utf-8",
    "Cache-Control": "private, no-store"
  });

  try {
    // pipeline quản lý backpressure và truyền lần lượt chunks.
    await pipeline(Readable.from(encodeRows()), res);
  } catch (err) {
    // Headers/body có thể đã gửi. Không được đổi thành HTTP 500 lúc này.
    // Ghi audit/correlation với thông tin đã lọc; dọn cursor/connection.
    logStreamingFailure(err, req);
  } finally {
    await cursor.close?.();
  }
}
```

Đây là **mẫu ý tưởng**: `db.iterateAuthorizedOrders`, `auth`, `logStreamingFailure` và một số APIs phụ thuộc driver là những thành phần ứng dụng cần triển khai. Mẫu chưa tự giải quyết deadline, authorization theo từng resource, proxy buffering, compression negotiation hoặc đóng cursor khi client ngắt.

### 11.1. Vì sao phải dùng pipeline?

Nếu code gọi `res.write()` trong vòng lặp mà **bỏ qua** tín hiệu write trả `false` và không đợi `drain`, buffers có thể tăng nhanh. `pipeline` với Node streams giúp truyền áp lực ngược, nhưng vẫn phải kiểm tra tầng DB/cursor không prefetch vô hạn.

### 11.2. Lỗi sau khi đã bắt đầu response

Khi headers `200` và vài dòng đã gửi, một exception ở record thứ 1000 **không thể sửa status code của response đã bắt đầu thành 500**. Client chỉ thấy kết nối bị cắt, NDJSON chưa hoàn chỉnh hoặc một số dòng đã nhận.

Để xử lý đúng:

- Định nghĩa policy **partial result**: dữ liệu đã nhận có được commit hay phải bỏ?
- Có record footer/completion marker hoặc checksum/end-of-stream protocol nếu cần xác nhận hoàn tất.
- Có checkpoint/cursor để resume mà không tạo duplicate business effects.
- Không dựa duy nhất vào việc “reader đã hết stream” để nói nghiệp vụ thành công, trừ khi framing/transport và contract bảo đảm đủ dữ liệu.

### 11.3. Nén streaming

Có thể đặt `createGzip()` hoặc compression stream giữa source và response, nhưng phải thương lượng `Accept-Encoding` đúng, đặt `Content-Encoding: gzip`, `Vary: Accept-Encoding` và đo buffer/flush behavior. Compression middleware/gateway có thể giữ dữ liệu để tạo block lớn, làm TTFB hoặc tiến độ từng dòng chậm hơn. Với SSE, flush và proxy buffering đặc biệt quan trọng.

## 12. Client-side incremental parsing: không dùng `response.json()` cho NDJSON

Đối với browser hoặc runtime có Fetch/Web Streams, API có thể đọc `ReadableStream` từng chunk:

```javascript
async function consumeNdjson(response, onRow, signal) {
  if (!response.ok) throw new Error("HTTP " + response.status);
  if (!response.body) throw new Error("Streaming body unavailable");

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  const maxBufferedChars = 1_000_000;
  let buffer = "";

  async function processLines() {
    for (;;) {
      const newline = buffer.indexOf("\n");
      if (newline < 0) break;
      let line = buffer.slice(0, newline);
      buffer = buffer.slice(newline + 1);
      if (line.endsWith("\r")) line = line.slice(0, -1);
      if (!line.trim()) continue; // Theo contract minh họa: bỏ dòng rỗng.
      if (line.length > maxBufferedChars) {
        throw new Error("NDJSON record too large");
      }
      await onRow(JSON.parse(line));
    }
    if (buffer.length > maxBufferedChars) {
      throw new Error("NDJSON buffer too large");
    }
  }

  try {
    for (;;) {
      if (signal?.aborted) throw new Error("cancelled by caller");
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      await processLines();
    }
    buffer += decoder.decode(); // Flush UTF-8 decoder.
    await processLines();
    if (buffer.trim()) {
      if (buffer.length > maxBufferedChars) {
        throw new Error("Trailing record too large");
      }
      await onRow(JSON.parse(buffer)); // Cho phép final line thiếu LF.
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}
```

### 12.1. Giới hạn của ví dụ

Mẫu trên chặn một record/buffer quá dài sau khi nhận chunk; với threat model rất nghiêm, nên giới hạn cả **tổng số bytes đã xử lý**, kích thước chunks, thời gian, nesting depth và concurrency. `onRow` có thể chậm; việc `await` callback giúp giảm áp lực ngược ở phía consumer nhưng không bảo đảm mọi proxy/DB đều ngừng đọc đúng nhịp.

Fetch runtime/browser có thể **tự giải nén HTTP content codings** trước khi `response.body` được trao cho JavaScript. Không tự giải nén gzip lần thứ hai chỉ vì nhìn thấy `Content-Encoding` trên network trace; hãy xác minh semantics của runtime đang dùng.

### 12.2. Đừng commit các record như toàn bộ dữ liệu nếu stream đứt

Nếu dữ liệu được dùng để đối soát số tiền, consumer không nên ghi “đã tải đầy đủ 100%” khi stream chỉ nhận 80%. Có thể cần **manifest/checksum/tổng số records, final marker hoặc snapshot ID**, và một checkpoint resume bảo đảm đúng tập dữ liệu. JSON Lines chỉ giúp parse incremental, không định nghĩa giao thức completeness.

## 13. Tải xuống file lớn: Range và 206 Partial Content

Khi file đã tồn tại dưới một representation ổn định, client có thể yêu cầu **một khoảng byte** thay vì tải lại từ đầu:

```http
GET /v1/reports/REPORT-18/download HTTP/1.1
Authorization: Bearer <access-token>
Range: bytes=0-1048575
Accept-Encoding: identity
```

Giả sử selected representation là **identity** và file dài 10 MiB (10.485.760 bytes), server có thể phản hồi:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Accept-Ranges: bytes
Content-Range: bytes 0-1048575/10485760
Content-Length: 1048576
ETag: "report-18-v1-identity"
Cache-Control: private, no-store

<1048576 selected representation octets>
```

**`206 Partial Content`** nghĩa server đang trả phần được yêu cầu của selected representation, không phải response bị lỗi giữa chừng. Đoạn `0–1048575` chứa 1.048.576 bytes vì hai đầu đều **inclusive**.

### 13.1. Các thành phần của byte range

| Header/status | Ý nghĩa |
| --- | --- |
| `Range: bytes=START-END` | Client xin một dải byte; tính theo selected representation. |
| `206 Partial Content` | Server đáp ứng một phần range request. |
| `Content-Range: bytes START-END/TOTAL` | Mô tả khoảng byte và kích thước selected representation khi biết. |
| `Accept-Ranges: bytes` | Báo hỗ trợ byte ranges; thiếu header này không tuyệt đối chứng minh không hỗ trợ. |
| `ETag` | Validator representation/version, giúp an toàn khi resume. |
| `If-Range` | Nếu validator phù hợp thì xử lý Range, nếu không server gửi representation đầy đủ. |
| `416 Range Not Satisfiable` | Requested range không thể thỏa theo semantics. |

HTTP server có thể **bỏ qua `Range`** và trả `200 OK` với full representation theo điều kiện cho phép; client phải kiểm status. Không giả định đã nhận `206` chỉ vì request có header Range.

### 13.2. Resume với If-Range

Giả sử client đã có 1 MiB đầu của file với strong ETag `"report-18-v1-identity"`:

```http
GET /v1/reports/REPORT-18/download HTTP/1.1
Authorization: Bearer <access-token>
Range: bytes=1048576-
If-Range: "report-18-v1-identity"
Accept-Encoding: identity
```

Nếu representation chưa đổi, server có thể trả phần còn lại bằng `206`. Nếu file/version đã đổi, server có thể trả **`200` toàn bộ representation mới** để client không ghép hai phiên bản. Client phải kiểm status, `Content-Range`, `ETag` và kích thước trước khi nối vào file.

`If-Range` không dùng weak ETag để làm strong match; nếu yêu cầu resume ở mức byte, nên dùng một validator mạnh và giữ ổn định encoding/version.

### 13.3. Range không thỏa

Với file 10 MiB, request `Range: bytes=20000000-` nằm ngoài cuối file có thể nhận:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */10485760
```

Client nên kiểm lại file size/version, không retry range sai vô hạn. Server cũng cần chống yêu cầu hàng nghìn ranges nhỏ hoặc multipart ranges quá phức tạp gây amplification.

## 14. Range kết hợp nén: byte offset của biểu diễn nào?

Đây là một trong những chỗ dễ sai nhất. Theo HTTP, **Range áp vào selected representation**, tức representation được chọn theo các đặc trưng bao gồm **content coding**. Khi chọn variant `Content-Encoding: gzip`, byte offsets của encoded representation **khác** byte offsets của JSON/file sau giải nén.

Không được làm:

```text
Client: Range bytes=1000-1999 của file identity
Server: nén gzip rồi cắt bytes=1000-1999 trên kết quả gzip
Client: ghép trực tiếp vào identity file đã có
→ Dữ liệu bị hỏng vì hai hệ tọa độ byte khác nhau.
```

### 14.1. Những chiến lược hợp lý

- **Chỉ phục vụ byte ranges trên identity variant** của tài nguyên, với strong ETag và offset ổn định.
- **Precompress một variant thành file ổn định**, cho phép range trên **encoded bytes của chính variant đó** nếu client hiểu và giữ phiên bản nhất quán.
- Không hỗ trợ Range cho dynamic compressed streaming; nếu client gửi Range, server có thể trả full `200` theo hợp đồng/HTTP.
- Với file phân đoạn logic, dùng giao thức **chunk IDs/part offsets** riêng, không coi chúng là HTTP byte range tự động.

Khi CDN chuyển gzip/br/identity, phải kiểm `Vary`, `ETag`, `Content-Range` và cách cache `206`. Không ghép các phần đã lấy từ hai content codings hoặc hai phiên bản tài nguyên khác nhau.

### 14.2. Multi-range và Content-Type

Một request có thể xin nhiều ranges; server có thể trả `206` với `Content-Type: multipart/byteranges` theo đúng format. Đây là **định dạng response multipart cho các byte ranges**, không phải `multipart/form-data` dùng để upload file từ browser. Không nhầm hai khái niệm vì cùng chứa từ “multipart”.

## 15. Tải file lớn an toàn: object storage, CDN và quyền truy cập

Với báo cáo vài GiB, API application không nhất thiết phải giữ HTTP connection và stream mọi byte qua CPU của mình. Một kiến trúc thường dùng:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant W as Export Worker
    participant S as Object Storage/CDN
    C->>A: POST /report-exports
    A-->>C: 202 + operation ID
    W->>S: Tạo file và metadata
    W->>A: Commit operation succeeded + result ref
    C->>A: GET /operations/{id}
    A-->>C: succeeded + link download được cấp quyền
    C->>A: GET /reports/{id}/download
    A-->>C: 302 redirect hoặc URL/token giới hạn tùy hợp đồng
    C->>S: GET file (Range khi được hỗ trợ)
    S-->>C: 200 / 206 + bytes
```

### 15.1. Lợi ích

- File được tạo một lần, có thể tái sử dụng khi retry download.
- Object storage/CDN thường phù hợp hơn để phục vụ byte ranges và tải lớn.
- App API có thể dành CPU/worker cho nghiệp vụ thay vì copy bytes qua nhiều tầng.
- Client có cơ chế tải tiếp, kiểm version và kiểm tra kết quả.

### 15.2. Không biến signed URL thành quyền truy cập vĩnh viễn

Một pre-signed download URL hay bearer download token **là credential**, có thể bị lộ qua logs, browser history, referrers hoặc analytics. Cần:

- TTL ngắn phù hợp UX, scope một object/action và chính sách quyền rõ.
- TLS, hạn chế logging và không nhúng URL vào tài liệu công khai.
- Đối chiếu authorization khi tạo URL; xác định cách xử lý khi quyền của user bị thu hồi.
- Cân nhắc `Content-Disposition`, filename và cache policy không lộ PII.
- Chặn path traversal, SSRF/open redirect nếu URL/object key có nguồn không tin cậy.
- Không tin `Host` hoặc một URL tải được client gửi lại mà không validate origin.

### 15.3. Kết quả export có tính thời điểm

Một file báo cáo là snapshot của dữ liệu tại một thời điểm/ranh giới nhất quán được công bố. Khi người dùng tải tiếp bằng Range, **phiên bản file không được thay bên dưới cùng URI/version**. Nếu file được tái tạo, nên dùng object version/ETag mới thay vì vô tình ghép bytes từ hai file khác nhau.

## 16. Tải lên dữ liệu lớn: không bắt toàn bộ file đi qua application RAM

Trong nhiều hệ thống, request tải lên còn nguy hiểm hơn download vì dữ liệu đến từ **caller không tin cậy**. Một request:

```http
POST /v1/documents HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: multipart/form-data; boundary=----example
Content-Length: 125829120

<multipart body with a 120 MiB document>
```

có thể tạo áp lực lên network, request body buffer, parser multipart, temporary disk, antivirus scanner, database và storage. Tránh “đọc toàn bộ body thành byte array rồi mới lưu” khi file lớn hoặc concurrency cao.

### 16.1. Hai mô hình phổ biến

| Mô hình | Luồng | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **Upload qua application** | Client → API → storage. | API trực tiếp kiểm auth, metadata, scan và biến đổi. | Server phải chuyển bytes; egress nội bộ và RAM/CPU tăng nếu buffering. |
| **Direct-to-object-storage** | Client xin quyền từ API, rồi upload trực tiếp tới storage. | Giảm tải byte trên application, tận dụng upload multipart/resume của storage. | Cần policy ký URL, object key, file validation, completion callback và cleanup. |

Direct upload không có nghĩa API bỏ kiểm tra bảo mật. API vẫn nên quyết định **ai được upload**, loại dữ liệu, dung lượng/quota, object key, expiry và xác nhận **object thực sự đã tồn tại hợp lệ** trước khi công bố cho consumer khác.

### 16.2. Quy trình upload trực tiếp minh họa

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant S as Object Storage
    participant W as Scanner/Worker
    C->>A: POST /upload-sessions (metadata, size)
    A-->>C: Upload session + scoped authorization
    C->>S: Upload bytes/parts theo policy
    S-->>C: ETag/part receipts
    C->>A: POST /upload-sessions/{id}/complete
    A->>S: Verify object size, identity, integrity
    A->>W: Quét/kiểm tra định dạng
    W-->>A: Approved hoặc rejected
    A-->>C: Trạng thái kết quả theo contract
```

Không phát hành object công khai chỉ vì storage báo upload 2xx. File có thể cần kiểm MIME thực tế, virus/malware, nội dung archive, quyền tenant, metadata và kích thước sau giải nén. Nếu scan bất đồng bộ, dùng trạng thái như `uploaded`, `scanning`, `ready`, `rejected` thay vì giả rằng “upload xong = được phép sử dụng”.

### 16.3. `multipart/form-data` khác object-storage multipart upload

`multipart/form-data` là **media type của một HTTP request** chứa nhiều form fields/file parts. “Multipart upload” của object storage thường là **protocol/session chia file thành nhiều parts độc lập**, có ID, receipts và thao tác complete/abort. Hai khái niệm đều có nhiều phần nhưng **không dùng chung semantics hay giới hạn**.

## 17. Resumable upload: phiên, offset, checksum và commit cuối

Nếu một file 8 GiB tải lên qua mạng di động bị đứt ở 95%, retry nguyên file rất tốn kém. **Resumable upload** cho phép tiếp tục từ phần đã được server xác nhận.

Một giao thức ứng dụng minh họa (tự định nghĩa, **không tuyên bố tuân thủ tus hay một chuẩn upload cụ thể**):

### 17.1. Tạo upload session

```http
POST /v1/uploads HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: upload-invoice-batch-20261127
Content-Type: application/json

{
  "filename": "invoices-2026-11.csv",
  "mediaType": "text/csv",
  "totalBytes": 16777216
}
```

```http
HTTP/1.1 201 Created
Location: /v1/uploads/UP-77
Content-Type: application/json

{
  "id": "UP-77",
  "status": "receiving",
  "committedOffset": 0,
  "maxPartBytes": 4194304,
  "expiresAt": "2026-11-28T09:00:00Z"
}
```

`201` xác nhận **upload session resource** đã được tạo, không khẳng định file cuối đã có. `committedOffset` là số byte đã được ghi/khẳng định bền vững theo contract; đừng dùng số bytes client **đã gửi** làm tiến độ server chắc chắn đã nhận.

### 17.2. Gửi một phần theo offset

Ví dụ contract cho phép `PATCH` nhận raw binary ở offset đã biết:

```http
PATCH /v1/uploads/UP-77 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/offset+octet-stream
Upload-Offset: 0
Content-Length: 4194304

<4 MiB binary bytes>
```

```http
HTTP/1.1 204 No Content
Upload-Offset: 4194304
```

**Các headers `Upload-Offset`, media type `application/offset+octet-stream` và behavior ở đây là lựa chọn của protocol minh họa**; API thực phải công bố đầy đủ quy tắc. Chúng gần với các khái niệm trong giao thức resumable upload như tus, nhưng **không đủ để tuyên bố tương thích tus** (tus còn có version negotiation và quy tắc khác).

Server phải kiểm tra:

1. Caller được quyền với `UP-77` và upload session chưa expired/completed.
2. Offset đúng **committed offset** hiện tại; không chồng lấp hoặc bỏ lỗ hổng byte trừ khi protocol hỗ trợ rõ.
3. Part size trong giới hạn, file tổng không vượt `totalBytes` và quota.
4. Chunks có checksum/receipt theo contract nếu yêu cầu integrity.
5. Commit offset nguyên tử sau khi bytes đã được lưu đủ bền.
6. Retry cùng part sau timeout được xử lý **idempotently hoặc trả expected offset rõ ràng**, không ghi bytes trùng.

### 17.3. Truy vấn trạng thái sau mất kết nối

```http
GET /v1/uploads/UP-77 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```json
{
  "id": "UP-77",
  "status": "receiving",
  "committedOffset": 4194304,
  "totalBytes": 16777216
}
```

Sau timeout, client nên **hỏi server đã commit tới đâu**, rồi tiếp tục theo offset đã được xác nhận; không dựa duy nhất vào buffer đã được gửi từ client. Nếu nhiều upload workers có thể ghi cùng session, cần serialize writes hoặc protocol quản lý parts song song bằng part IDs/ETags.

### 17.4. Hoàn tất upload là một transition riêng

```http
POST /v1/uploads/UP-77/completion HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: complete-UP-77
```

Chỉ khi server xác minh đủ parts, byte count, tính toàn vẹn và điều kiện security mới đánh dấu `completed` hoặc tiếp nhận `scanning`/`processing`. Với scan chậm, có thể trả `202 Accepted` kèm operation monitor. Nếu caller gửi complete hai lần, không tạo hai tài nguyên hay hai lần phát hành file.

### 17.5. Không coi Content-Range của GET là giao thức upload

`Range`/`Content-Range` trong HTTP là cơ chế cốt lõi cho **partial retrieval**. Gắn `Content-Range` tùy tiện vào `PUT` rồi hy vọng server “tự hiểu” là append part **không phải resumable upload được HTTP mặc nhiên định nghĩa**. Phải chọn một protocol partial upload rõ ràng (ví dụ API PATCH cụ thể, tus khi triển khai đúng, object-storage multipart API hoặc part resources) và công bố offset, checksum, finalization, retry và concurrency behavior.

## 18. Kiểm tra integrity: checksum, digest và chữ ký

Kích thước file đủ không chứng minh nội dung đúng. File có thể bị lỗi ghi đĩa, upload nhầm, thiếu parts hoặc ghép sai thứ tự.

| Công cụ | Có thể bảo đảm gì? | Không tự bảo đảm |
| --- | --- | --- |
| **Checksum/digest (SHA-256, ...) của bytes** | Phát hiện thay đổi dữ liệu khi so với giá trị kỳ vọng đáng tin. | Caller có được quyền upload, nguồn đáng tin, payload không độc hại. |
| **Per-part checksum** | Phát hiện part lỗi và retry đúng phần. | Thứ tự/đủ parts hoặc tính toàn vẹn file cuối nếu không có manifest. |
| **Whole-object digest** | Kiểm tra file cuối sau khi ghép. | Semantics nghiệp vụ của file. |
| **TLS** | Bảo vệ kênh truyền theo cấu hình tin cậy. | Nội dung cố tình độc hại từ client đã xác thực. |
| **Chữ ký số/HMAC** | Xác thực nguồn/toàn vẹn theo khóa và protocol. | File an toàn để parse hoặc được phép công bố. |
| **ETag** | HTTP validator của selected representation. | Không mặc nhiên là SHA-256 hoặc digest của file. |

**RFC 9530 — Digest Fields** định nghĩa các field HTTP cho digest content/representation. Nếu dùng chúng, phải tuân theo chính xác semantics của từng field và thứ tự content coding (digest bytes đang kiểm tra là bytes nào), không tự đổi thành header `X-SHA256` rồi nhận là chuẩn.

### 18.1. Digest phải đi cùng phạm vi và định nghĩa bytes

Một upload có thể được gzip trước khi gửi. Digest tính trên **bytes đã nén** khác digest tính trên **file sau giải nén**. Contract cần xác định đang xác minh content coding hay dữ liệu nghiệp vụ sau decoding; nếu không, client và server có thể cùng đúng thuật toán SHA-256 nhưng so hai chuỗi bytes khác nhau.

### 18.2. Không tin checksum client như bằng chứng nguồn trung thực

Một attacker có thể gửi file độc hại **và đúng checksum của chính file đó**. Checksum giúp phát hiện truyền lỗi; còn xác thực, authorization, malware scanning, parser hardening và policy file type phải được thực thi độc lập.

## 19. Request nén: Content-Encoding khi tải lên và giới hạn sau giải nén

Nén không chỉ áp cho response. Một client có thể gửi request body JSON đã gzip nếu API hỗ trợ:

```http
POST /v1/imports HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 250000

<250000 gzip-coded bytes representing JSON>
```

Server cần decode đúng `Content-Encoding`, sau đó parse JSON theo `Content-Type`. **Không tự động chấp nhận mọi request coding** chỉ vì server có thư viện giải nén; provider có thể giới hạn gzip/identity, cấm nhiều lớp, đặt quota riêng.

### 19.1. Lỗi khi server không hỗ trợ request content coding

Nếu client gửi coding server không hỗ trợ, `415 Unsupported Media Type` có thể phù hợp; HTTP semantics cho phép response chỉ ra các request content codings server sẵn lòng chấp nhận bằng `Accept-Encoding` trong những bối cảnh liên quan. Không nhầm với `406 Not Acceptable` dành cho thương lượng representation của **response**.

### 19.2. Kích thước nén và kích thước giải nén

Đặt **ít nhất hai giới hạn**:

```text
maxEncodedBytes       = ví dụ 8 MiB
maxDecodedBytes       = ví dụ 32 MiB
maxExpansionRatio     = giá trị do threat model chọn
maxDecompressionTime  = deadline/cost budget
```

Các giá trị trên chỉ để minh họa, **không phải mức chuẩn**. Nếu body nén 4 MiB nhưng giải nén thành 500 MiB, phải dừng trước khi parser cấp phát memory quá lớn. Nếu JSON hợp lệ về cú pháp nhưng chứa mảng cực lớn, cần thêm **schema/semantic bounds**: số records, nesting depth, số field, string length và work cost.

### 19.3. `Content-Length` không luôn hiện diện

Trong HTTP/1.1, request streaming có thể dùng framing như `Transfer-Encoding: chunked`; HTTP/2/3 dùng framing của giao thức. Vì vậy, chỉ kiểm `Content-Length` **không đủ** để ngăn request vượt hạn mức. Server phải đếm bytes thực tế khi nhận, giải nén và parse.

Không chấp nhận các trường hợp framing mâu thuẫn giữa proxies (như `Content-Length` và `Transfer-Encoding` không thống nhất) theo cách dẫn đến **request smuggling**. Gateway và origin cần parse nhất quán và từ chối thông điệp nhập nhằng.

## 20. `100 Continue`, `413` và cách từ chối upload sớm

Nếu client định gửi body rất lớn, có thể dùng cơ chế HTTP/1.1 `Expect: 100-continue`:

```http
POST /v1/imports HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/octet-stream
Content-Length: 104857600
Expect: 100-continue
```

Server có thể phản hồi **interim**:

```http
HTTP/1.1 100 Continue
```

sau đó client gửi body. Server cũng có thể gửi response cuối **trước khi nhận body** nếu biết request sẽ bị từ chối, ví dụ do size/quota/auth:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/content-too-large",
  "title": "Nội dung yêu cầu vượt giới hạn",
  "status": 413,
  "code": "REQUEST_BODY_TOO_LARGE"
}
```

`100 Continue` **không bảo đảm body sau đó sẽ được chấp nhận**; server vẫn có thể từ chối nếu nội dung thực tế sai. Proxy/gateway và HTTP client có thể quản lý handshake khác nhau; cần kiểm thử stack thực tế.

### 20.1. 413 không phải 429

| Lỗi | Điều chỉnh phù hợp từ client |
| --- | --- |
| `413 Content Too Large` vì limit cố định | Giảm kích thước, chia file hoặc dùng upload protocol được hỗ trợ; retry body y nguyên thường vô ích. |
| `429 Too Many Requests` | Giảm tần suất/đợi theo `Retry-After` và retry budget. |
| `503 Service Unavailable` | Tạm quá tải/bảo trì; cân nhắc backoff và đối soát trạng thái upload/operation. |
| `415 Unsupported Media Type` | Dùng media type/content coding server chấp nhận. |
| `422 Unprocessable Content` theo API | Sửa business validation sau parse. |

Không gắn `Retry-After` tự động vào `413` với hard limit 2 MiB nếu file 100 MiB sẽ **không bao giờ trở nên hợp lệ** sau vài giây. RFC 9110 có trường hợp `Retry-After` cho `413` khi điều kiện giới hạn tạm thời; phải mô tả đúng policy.

### 20.2. Lỗi xảy ra sau khi đã nhận một phần body

Nếu stream upload bị ngắt vì vượt `maxDecodedBytes`, server có thể đã ghi một phần temporary file. Cần cleanup, quota accounting và rollback/finalization policy; **không đánh dấu upload session completed**, không để file chưa scan được truy cập. Client cần biết phần nào đã **commit bền vững**, không chỉ bytes đã gửi.

## 21. Giới hạn tài nguyên: phòng một request chiếm hết hệ thống

Một hệ thống chịu tải lớn cần đặt giới hạn ở nhiều tầng:

```mermaid
flowchart TD
    C["Caller"] --> G["Gateway: auth/size/rate limits"]
    G --> A["App admission: tenant quota/concurrency"]
    A --> P["Parser: decoded bytes, records, depth"]
    P --> W["Worker: CPU/memory/time budget"]
    W --> DB["DB: row/cost/timeout bounds"]
    W --> S["Storage: upload/download bandwidth"]
    G -->|Reject| E1["413/429/431 hoặc policy error"]
    A -->|No capacity| E2["429/503"]
    P -->|Over limit| E3["413/400/422 theo nguyên nhân"]
```

| Tài nguyên | Giới hạn hữu ích | Điều cần đo |
| --- | --- | --- |
| **Request body bytes** | Encoded/decoded limits, upload session limits. | Bytes nhận/giải nén, 413, CPU. |
| **Response bytes** | `limit` phân trang, fields allowlist, export job. | Byte mỗi response, egress và CDN hit. |
| **Số bản ghi/cost** | Max rows/page, query depth, export quota. | DB reads, p95/p99 query, timeouts. |
| **CPU nén/giải nén** | Codec level, threshold, concurrency semaphore. | CPU seconds/MiB, request queue. |
| **RAM** | Stream buffers, max line/file sizes, concurrent streams. | RSS, heap, GC, OOM. |
| **Disk/temp storage** | Temp-file quota, TTL cleanup, part limits. | Orphaned uploads, disk pressure. |
| **Network** | Per-tenant bandwidth/calls, rate shaping. | Egress/inbound bytes, retries. |
| **Connection time** | Read/write/idle deadlines và backpressure. | Active streams, slow consumers. |
| **External systems** | Object-store calls, DB pool, worker concurrency. | Retries, saturation và 503. |

### 21.1. Phân biệt fairness và overload

Nếu tenant A vượt ngân sách riêng, `429` có thể phù hợp. Nếu toàn hệ thống quá tải tạm thời dù caller chưa vượt quota, `503` thường phản ánh đúng hơn. Đừng gộp hai nguyên nhân khiến client retry hoặc yêu cầu tăng hạn mức sai hướng.

### 21.2. Slow reader / slow sender

Client đọc response rất chậm có thể giữ connection, file descriptor và buffers lâu. Client gửi upload từng byte cũng có thể chiếm tài nguyên. Đặt **minimum read rates hoặc idle timeouts theo hạ tầng**, connection concurrency budgets và cancellation khi không còn consumer. Không cấu hình timeout quá ngắn khiến người dùng có mạng yếu nhưng hợp lệ bị ngắt vô lý; cần benchmark và fairness policy.

### 21.3. Adaptive protection

Khi CPU compression queue dài, API có thể giảm compression level cho response được phép, tạm tắt compression với một số media types, giảm số streams đồng thời hoặc trả `503` để bảo vệ SLA. Tuy nhiên, không được bất ngờ dùng content coding client không chấp nhận hoặc làm thay đổi bytes của một byte-range stream đang tiếp tục.

## 22. Khi nào pagination tốt hơn streaming và ngược lại?

Streaming là một công cụ, không phải lý do để trả một collection không giới hạn.

### 22.1. Danh sách để hiển thị trong UI

```http
GET /v1/orders?limit=50&cursor=<opaque-cursor> HTTP/1.1
Accept: application/json
Accept-Encoding: gzip
```

Phân trang/cursor thường hợp hơn:

- Người dùng chỉ cần các kết quả trước mắt.
- Có thể giữ connection ngắn và retry một trang.
- Có thể cache những trang không nhạy cảm theo policy.
- Client không phải đọc toàn bộ dataset chỉ để lấy 50 records.

### 22.2. ETL cần quét nhiều records

NDJSON streaming hoặc file export thường hợp hơn khi client thực sự cần toàn bộ dữ liệu. Nhưng phải xác định:

- **Snapshot consistency**: dữ liệu tại cùng một thời điểm hay dữ liệu liên tục thay đổi?
- **Dedup/checkpoints**: nếu stream đứt ở record thứ 5 triệu, bắt đầu lại từ đâu?
- **Ordering**: records có thứ tự ổn định không?
- **Authorization**: mỗi row/field có đúng tenant và scope không?
- **Completion**: biết đã nhận toàn bộ số records bằng cách nào?

Nếu phần lớn client cần đồng bộ tăng dần, **delta API với cursor/checkpoint** có thể tốt hơn việc xuất full snapshot lặp lại. Gửi ít dữ liệu hơn thường tối ưu mạnh hơn so với cố nén một khối dữ liệu thừa.

## 23. Truyền dữ liệu lớn và tác vụ bất đồng bộ

Một file export có thể mất phút để tạo. Thay vì cố duy trì một `GET` rất dài, API có thể:

```http
POST /v1/exports HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: export-orders-20261127

{"resource":"orders","format":"ndjson","snapshot":"2026-11-27"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-58
Content-Type: application/json

{"id":"OP-58","status":"queued"}
```

Client poll operation monitor hoặc nhận webhook được xác thực; khi `succeeded`, tải file qua endpoint/object storage có auth và Range/ETag. Một pipeline có thể:

```text
POST export → queued → running
    → snapshot + streaming render vào object storage
    → verify integrity/size/manifest
    → succeeded + versioned download URL
GET download với Range/If-Range
```

**`202` chỉ cam kết đã chấp nhận để xử lý, không phải file đã được tạo.** Client timeout khi POST phải dùng cùng idempotency key/scope để không sinh exports trùng. Nếu export thất bại, operation monitor trả state/error; `HTTP 200` khi GET trạng thái `failed` không có nghĩa export thành công.

### 23.1. Không bắt webhook mang file

Một webhook nên mang operation ID, type, status, statusVersion và URI để consumer đọc kết quả theo quyền. Gửi file 2 GiB trong webhook sẽ làm retry/callback bùng nổ; callback receiver còn phải xác minh chữ ký, lưu và xử lý dữ liệu lớn không cần thiết.

### 23.2. Retention là một phần hợp đồng

Khi download URL hết hạn hoặc file bị xóa sau TTL, client cần biết lúc nào tải lại được; `succeeded` của export không tự đổi thành `failed` chỉ vì file không còn sau nhiều ngày. Operation monitor, idempotency record và result có thể có các TTL khác nhau; cần tài liệu hóa.

## 24. Bảo vệ kết nối và dữ liệu khi ngắt giữa chừng

Với response lớn, lỗi mạng có thể xảy ra **sau khi server đã gửi `200`/`206` và nhiều MB**. HTTP status không thể thay đổi lúc đó.

### 24.1. Một kết nối đứt không tự chứng minh thao tác nghiệp vụ thất bại

| Trường hợp | Client biết gì? | Cách phục hồi |
| --- | --- | --- |
| Tải file `200` bị ngắt | Một phần bytes đã đến; chưa đủ file. | Range + If-Range cùng variant/version nếu hỗ trợ. |
| Tải file `206` bị ngắt | Một phần của requested range đã đến. | Kiểm byte count/checksum, xin tiếp đúng offset. |
| NDJSON stream đứt | Một số records hoàn chỉnh có thể đã parse. | Đối soát checkpoint/dedup; không khẳng định full success. |
| Upload PATCH mất response | Không rõ offset đã commit. | GET/HEAD upload session theo contract rồi tiếp. |
| Export POST mất response | Không rõ operation đã được tạo. | Retry cùng idempotency key hoặc lookup operation. |
| Webhook callback timeout | Provider không biết receiver đã xử lý chưa. | Retry với event ID và dedup ở receiver. |

### 24.2. Kiểm tra completeness

Một số chiến lược tùy mục đích:

- File manifest có object version, size và SHA-256 (giá trị kỳ vọng phải đáng tin).
- Kiểm `Content-Range` và tổng số bytes với file range.
- NDJSON có end marker/record count hoặc checkpoint token được định nghĩa.
- Mỗi batch có page cursor, sequence number và dedup key.
- Operation monitor chỉ `succeeded` khi file/manifest đã commit.
- Audit/reconciliation để phát hiện thiếu/thừa records sau lỗi mạng.

**Đếm số bytes chưa đủ cho một giao dịch tài chính** nếu dữ liệu có thể sai nội dung hoặc được lấy từ snapshot khác. Cần integrity và business correctness theo mức rủi ro.

### 24.3. Cancellation và cleanup

Khi client hủy download, server cần đóng DB cursor/object stream và giải phóng worker/connections. Khi upload bị hủy, cần xử lý temporary parts, locks và quota đã giữ. Với export job bất đồng bộ, client ngừng tải kết quả **không đồng nghĩa** operation tạo file đã bị hủy; hủy job cần endpoint và trạng thái riêng.

## 25. Ví dụ client tải lên theo từng phần và phục hồi sau timeout

Một client nên tin **committed offset do server công bố**, không chỉ số bytes đã gửi. Ví dụ JavaScript minh họa dùng Fetch API và `Blob.slice` theo **protocol riêng được mô tả ở mục 17**:

```javascript
async function getUploadState(sessionUrl, token, signal) {
  const response = await fetch(sessionUrl, {
    method: "GET",
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/json"
    },
    cache: "no-store",
    redirect: "error",
    signal
  });
  if (!response.ok) {
    throw new Error("Cannot query upload: HTTP " + response.status);
  }
  return response.json();
}

async function uploadParts(file, sessionUrl, token, signal) {
  let retryCount = 0;
  const maxRetryCount = 6;

  for (;;) {
    if (signal?.aborted) throw new Error("Upload stopped by caller");

    // Mỗi vòng lấy committed state từ nguồn có thẩm quyền.
    const state = await getUploadState(sessionUrl, token, signal);
    if (state.status !== "receiving") {
      throw new Error("Upload session is not receiving");
    }
    const offset = state.committedOffset;
    const total = state.totalBytes;
    const maxPart = state.maxPartBytes;
    if (!Number.isSafeInteger(offset) ||
        !Number.isSafeInteger(total) ||
        !Number.isSafeInteger(maxPart) ||
        offset < 0 || total !== file.size ||
        maxPart <= 0 || offset > total) {
      throw new Error("Invalid upload session state");
    }
    if (offset === total) return state; // Upload bytes xong, chưa complete.

    const end = Math.min(offset + maxPart, total);
    const bytes = file.slice(offset, end);

    try {
      const response = await fetch(sessionUrl, {
        method: "PATCH",
        headers: {
          Authorization: "Bearer " + token,
          "Content-Type": "application/offset+octet-stream",
          "Upload-Offset": String(offset)
        },
        body: bytes,
        redirect: "error",
        signal
      });

      if (response.status === 204) {
        const nextHeader = response.headers.get("Upload-Offset");
        const next = nextHeader === null ? NaN : Number(nextHeader);
        if (!Number.isSafeInteger(next) || next !== end) {
          const error = new Error("Unexpected committed offset in response");
          error.nonRetryable = true;
          throw error;
        }
        retryCount = 0;
        continue;
      }

      if (response.status === 409) {
        // Server có thể đã commit part trước đó; hỏi lại trạng thái.
        retryCount++;
      } else if (response.status === 429 || response.status === 503) {
        retryCount++;
        // Production: parse Retry-After, backoff có jitter và retry budget.
      } else {
        const error = new Error("Upload rejected: HTTP " + response.status);
        error.nonRetryable = true;
        throw error;
      }
    } catch (err) {
      if (signal?.aborted || err?.nonRetryable) throw err;
      retryCount++;
      // Timeout/mạng có thể xảy ra SAU khi part đã được commit.
      // Không tự tăng offset hay gửi lại bằng offset cũ mãi.
    }

    if (retryCount > maxRetryCount) {
      throw new Error("Upload retry budget exhausted");
    }
    const jitterDelay = Math.floor(Math.random() * 1000);
    await new Promise((resolve) => setTimeout(resolve, 500 + jitterDelay));
  }
}
```

### 25.1. Hạn chế quan trọng của ví dụ

- `sessionUrl` phải được tạo từ **API origin đã tin cậy**; không gửi access token tới URL có nguồn không tin hoặc redirect ngoài origin.
- Code chưa có **deadline tổng, per-attempt timeout và parser `Retry-After`**, cần bổ sung trước production.
- Browser tự quyết định một số headers như `Content-Length`; đừng tự đặt header này trong Fetch browser khi bị cấm.
- `Blob.slice(start,end)` lấy đoạn byte **[start,end)**; vì vậy số bytes của part là `end - start`, khác quy ước inclusive của HTTP `Range`.
- `committedOffset===totalBytes` chỉ nghĩa **đã nhận đủ bytes**; còn phải gọi completion, scan, checksum và policy khác.
- Nếu upload có nhiều parts song song, một `committedOffset` đơn giản không đủ; phải dùng part IDs/receipts/manifest và quy tắc merge.
- Để tránh xử lý dữ liệu nhạy cảm trong browser memory quá lâu, cần cleanup state và lưu upload session metadata đúng policy.

### 25.2. Upload lại part đã commit không được nhân đôi bytes

Trong server transaction, xác minh expected offset với lock hoặc conditional update. Khi nhận offset cũ do client retry, có thể trả conflict cùng vị trí hiện tại hoặc nhận diện replay part theo digest/part ID. **Không đơn giản append một lần nữa** chỉ vì client gửi PATCH lần hai.

## 26. OpenAPI 3.1: tài liệu hóa streaming, upload session và byte range

OpenAPI mô tả **hợp đồng request/response**, còn compression negotiation, streaming/backpressure và resumable semantics cần phần mô tả và kiểm thử runtime. Ví dụ rút gọn:

```yaml
openapi: 3.1.0
info:
  title: Large Data Integration API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    UploadInit:
      type: object
      additionalProperties: false
      required: [filename, mediaType, totalBytes]
      properties:
        filename:
          type: string
          maxLength: 255
        mediaType:
          type: string
        totalBytes:
          type: integer
          minimum: 1
          maximum: 10737418240
    UploadSession:
      type: object
      required: [id, status, committedOffset, totalBytes, maxPartBytes]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [receiving, scanning, ready, rejected, expired]
        committedOffset:
          type: integer
          minimum: 0
        totalBytes:
          type: integer
          minimum: 1
        maxPartBytes:
          type: integer
          minimum: 1
        expiresAt:
          type: string
          format: date-time
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
paths:
  /orders/stream:
    get:
      summary: Stream những order được cấp quyền ở dạng NDJSON
      description: >
        application/x-ndjson là convention trong API này.
        Mỗi dòng có đúng một JSON object được phân tách bởi LF.
        Có thể sử dụng gzip khi client chấp nhận qua Accept-Encoding.
        Response có thể bị ngắt giữa chừng; consumer cần checkpoint,
        max line/byte bounds và quy tắc completeness riêng.
      security:
        - bearerAuth: []
      responses:
        "200":
          description: >
            NDJSON stream; các bytes có thể đến dần.
            Content-Encoding nếu có và Vary được phát theo
            chính sách HTTP content negotiation.
          content:
            application/x-ndjson:
              example: '{"id":"ORD-1","status":"paid"}'
        "429":
          description: Vượt giới hạn lưu lượng
        "503":
          description: Service tạm không sẵn sàng
  /uploads:
    post:
      summary: Tạo resumable upload session
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/UploadInit"
      responses:
        "201":
          description: Đã tạo session, chưa nhận file đầy đủ
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/UploadSession"
        "409":
          description: Trùng Idempotency-Key với payload khác
  /uploads/{uploadId}:
    parameters:
      - name: uploadId
        in: path
        required: true
        schema:
          type: string
    get:
      summary: Đọc committed offset/status của session
      security:
        - bearerAuth: []
      responses:
        "200":
          description: Session state tại nguồn có thẩm quyền
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/UploadSession"
        "404":
          description: Session không tồn tại hoặc ngoài phạm vi quyền
    patch:
      summary: Ghi một đoạn byte ở offset hiện tại
      description: >
        Protocol riêng của API, không tuyên bố tuân thủ tus.
        Upload-Offset phải bằng committedOffset hiện tại.
        Ghi part phải atomic và không duplicate khi retry.
        Content-Length là số bytes của phần được gửi.
      security:
        - bearerAuth: []
      parameters:
        - name: Upload-Offset
          in: header
          required: true
          schema:
            type: integer
            minimum: 0
      requestBody:
        required: true
        content:
          application/offset+octet-stream:
            schema:
              type: string
              format: binary
      responses:
        "204":
          description: Part đã commit, trả offset tiếp theo
          headers:
            Upload-Offset:
              schema:
                type: integer
                minimum: 0
        "409":
          description: Offset không khớp hoặc trạng thái session xung đột
        "413":
          description: Part/total bytes vượt giới hạn
        "415":
          description: Content-Type hoặc coding không được hỗ trợ
  /uploads/{uploadId}/completion:
    post:
      summary: Hoàn tất và kiểm tra file
      security:
        - bearerAuth: []
      parameters:
        - name: uploadId
          in: path
          required: true
          schema:
            type: string
      responses:
        "202":
          description: Đã nhận yêu cầu verify/scan bất đồng bộ
        "409":
          description: Chưa đủ parts, checksum sai hoặc state không hợp lệ
  /reports/{reportId}/download:
    get:
      summary: Tải file báo cáo được phân quyền
      description: >
        Hỗ trợ HTTP byte ranges trên identity representation
        ổn định. Client dùng If-Range với strong ETag để resume,
        không ghép bytes từ versions hoặc content codings khác nhau.
      security:
        - bearerAuth: []
      parameters:
        - name: reportId
          in: path
          required: true
          schema:
            type: string
        - name: Range
          in: header
          schema:
            type: string
          description: Ví dụ bytes=0-1048575
        - name: If-Range
          in: header
          schema:
            type: string
          description: Strong ETag của identity representation
      responses:
        "200":
          description: Full representation, kể cả khi Range bị bỏ qua
          headers:
            ETag:
              schema:
                type: string
            Accept-Ranges:
              schema:
                type: string
          content:
            application/octet-stream:
              schema:
                type: string
                format: binary
        "206":
          description: Một khoảng byte của selected representation
          headers:
            Content-Range:
              schema:
                type: string
            ETag:
              schema:
                type: string
          content:
            application/octet-stream:
              schema:
                type: string
                format: binary
        "416":
          description: Range không thể thỏa
        "404":
          description: Không tìm thấy hoặc không được tiết lộ
```

### 26.1. Những gì OpenAPI không tự bảo đảm

OpenAPI không tự đặt `Content-Encoding: gzip` đúng với bytes thực, không tạo streaming backpressure, không giới hạn archive bombs, không kiểm strong ETag khi resume, không lưu upload offset atomically, không xác thực virus/tenant và không làm cho `PATCH` “tự hỗ trợ resume”. Những hành vi đó phải được **thực thi bằng runtime/storage**, mô tả chi tiết trong contract và kiểm thử qua gateway/CDN thực.

### 26.2. Điều cần nêu trong tài liệu vận hành

- Media types và supported content codings (response lẫn request) theo endpoint.
- Kích thước giới hạn cho encoded/decoded payload, part và toàn upload.
- Semantics `Range`/`If-Range`, strong validator và behavior của `200` khi Range không được đáp ứng.
- Cách client nhận biết stream hoàn tất, fail partial, resume checkpoint.
- Quota/concurrency, timeout, status/error codes và Retry-After khi phù hợp.
- Tính nhất quán snapshot, dữ liệu nhạy cảm, caching, retention và checksum.
- Các con số giới hạn là cam kết contract hay chỉ là mặc định có thể điều chỉnh.

## 27. Đo hiệu năng và chi phí bằng thí nghiệm có kiểm soát

Không đánh giá nén bằng **tỷ lệ compressed size duy nhất**. Hãy tạo bộ thử phản ánh workload thật.

### 27.1. Một ma trận benchmark

| Dataset | Chọn kích thước/đặc trưng | So sánh |
| --- | --- | --- |
| JSON nhỏ | 0,5–2 KiB, response thường xuyên | identity vs gzip; latency/CPU overhead. |
| JSON vừa | 20–200 KiB, nhiều trường lặp | gzip/br/zstd mức hợp lý. |
| JSON lớn | 5–50 MiB, text dễ nén | buffered vs streaming; RAM/TTFB. |
| NDJSON | Nhiều record, network chậm | stream + identity/gzip; flush và throughput. |
| CSV export | 100 MiB–vài GiB | precompressed file, object storage, resumable download. |
| JPEG/ZIP/MP4 | File vốn đã nén | identity vs double compression. |
| Request gzip | Payload nhỏ và payload giải nén lớn | CPU decode, 413 limits và bomb protection. |
| Range download | File identity có ETag | resume cost, 206, bytes downloaded, integrity. |

### 27.2. Đo ở nhiều loại mạng/client

Một benchmark chạy giữa hai processes cùng máy không đại diện mạng di động có RTT cao, packet loss và bandwidth thấp. Cần mô phỏng hoặc đo những điều kiện được phép:

- Băng thông thấp/trung bình/cao.
- RTT cao và connection interruption.
- Client mobile CPU yếu hoặc battery-limited.
- Nhiều request/connections đồng thời.
- Có/không CDN cache hit.
- Nén ở origin vs edge và warm/cold cache.

### 27.3. Những metric cần thu

```text
bytes_before_encoding
bytes_transmitted
compression_ratio
compression_cpu_ms / decompression_cpu_ms
peak_rss_mb / stream_buffer_bytes
ttfb_ms / completion_ms / p95_ms / p99_ms
requests_per_second / active_streams
cache_hit_ratio / 206_ratio / resumed_bytes_saved
413_count / 429_count / 503_count
upload_resume_count / checksum_failures
download_abort_rate / partial_result_rate
```

Gắn metric theo **media type, endpoint group, codec, size bucket và policy**, tránh raw user ID, token, email hoặc filename làm labels không giới hạn.

### 27.4. Một ví dụ tối ưu tổng thể

Đội A nén file JSON 200 MiB xuống 40 MiB và giảm đáng kể băng thông tải. Đội B nhận thấy người dùng chỉ cần 2% fields và dữ liệu thay đổi trong ngày; bằng projection + delta sync, mỗi lần đồng bộ chỉ tải 3 MiB JSON chưa nén. Sau đó mới nén thêm.

**Tối ưu giảm lượng dữ liệu cần truyền thường mang lại lợi ích lớn hơn** so với cố tối đa hóa compression ratio trên một payload vốn không cần thiết. Không vì nén mà bỏ qua pagination, caching, query design và delta sync.

## 28. Ma trận kiểm thử nén, truyền dữ liệu lớn và bảo vệ tài nguyên

| Nhóm | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| Compression negotiation | `Accept-Encoding: gzip` | Server chỉ dùng coding được chấp nhận và phát `Content-Encoding` đúng. |
| Quality values | `gzip;q=0, br;q=1` | Không gửi gzip bị cấm; logic không chỉ dò substring. |
| Identity negotiation | Client cấm identity và mọi codec khả dụng | Server xử lý thương lượng theo HTTP, không phát representation client không đọc được. |
| Already compressed | JPEG/ZIP/MP4 | Tránh recompression vô ích hoặc gây phình. |
| Content-Length | Body gzip với Content-Length | Length đúng encoded bytes thực. |
| Streaming compression | NDJSON + gzip | Flush/proxy không phá SLO hoặc làm lỗi framing ứng dụng. |
| Cache variation | gzip vs identity trên cùng URI | `Vary: Accept-Encoding`, không trả nhầm variant. |
| Strong ETag | Hai encoded variants khác bytes | Không dùng cùng strong validator không hợp lệ. |
| Conditional request | `If-None-Match` đúng variant | `304` đúng semantics, không lộ dữ liệu khác quyền. |
| Private cache | GET profile có `Authorization` | Không shared-cache response giữa users/tenants. |
| NDJSON parsing | UTF-8 bị tách giữa chunks | Decoder incremental parse đúng không mất ký tự. |
| Max line | Một record NDJSON cực lớn | Parser ngắt theo limit, không OOM. |
| Backpressure | Client đọc rất chậm | Buffer không tăng vô hạn, file descriptor/DB cursor được giải phóng khi ngắt. |
| Stream interruption | Response đang gửi giữa file/record | Client không đánh dấu full success khi thiếu dữ liệu. |
| Byte range | `Range: bytes=0-1048575` | `206` + Content-Range/Content-Length chính xác trên identity representation. |
| Range ignored | Server chọn full response | Client xử lý `200`, không append nhầm vào partial file. |
| Unsatisfiable range | Offset ngoài file | `416` và metadata phù hợp, không retry vô hạn. |
| If-Range changed | ETag khác | Server trả full representation mới theo contract; client không ghép hai versions. |
| Range + coding | gzip/identity variants | Client/server thống nhất hệ tọa độ byte, không corrupt file. |
| Multi-range abuse | Hàng nghìn tiny ranges | Bounded work và policy rejection phù hợp. |
| Upload happy path | Các parts liên tiếp tới totalBytes | committedOffset tăng đúng, completion/scan xác minh file. |
| Upload retry | PATCH part đã commit, response mất | Không append trùng, GET offset trả state có thẩm quyền. |
| Upload concurrency | Hai clients/threads ghi cùng session | Không chồng lấp offsets; CAS/lock/part IDs đúng. |
| Upload expiry | Session hết TTL, orphaned parts | Từ chối an toàn, cleanup và quota release. |
| Upload checksum | Part/file bị sửa hoặc ghép sai | Không publish file sai, error có cấu trúc. |
| Request compression | `Content-Encoding: gzip` | Giải nén đúng trước parse, không chấp nhận coding ngoài policy. |
| Decompression bomb | Encoded nhỏ, decoded cực lớn | Giới hạn decoded bytes/CPU và trả lỗi an toàn. |
| 100 Continue | Upload lớn với Expect | Server/intermediary xử lý interim và final response đúng. |
| Size error | File 100 MiB trên endpoint 2 MiB | `413`, không tự retry y nguyên. |
| Proxy framing | Content-Length/Transfer-Encoding nhập nhằng | Reject, tránh request smuggling/desync. |
| Rate/overload | Tenant vượt quota hoặc service bão hòa | `429`/`503` đúng nguyên nhân, client backoff. |
| Auth & privacy | File của tenant A bị tenant B đoán ID | Không trả bytes/metadata, kể cả `206/304`. |
| Signed URL | URL hết TTL hoặc scope sai | Không cho tải/upload ngoài quyền. |
| Compression side channel | Secret + attacker-controlled reflection | Policy bảo vệ, không đoán secret qua response sizes dễ khai thác. |
| Content scanner | File upload xong nhưng chưa scan | Không phát file như `ready` trước khi policy hoàn tất. |
| Browser/runtime | Fetch tự decode gzip | Không double-decompress, client đọc đúng media type. |

### 28.1. Kiểm thử qua đường mạng thực

Các middleware/proxy có thể buffer, tự nén, thay `Content-Length`, bỏ `Vary` hoặc tắt Range. Unit test function serialize không đủ; cần kiểm qua TLS termination, API gateway, CDN và client runtime thực. Với upload/resume, kiểm thử **đứt mạng ngay sau commit nhưng trước ACK** — đó là thời điểm lỗi duplicate dễ phát sinh.

### 28.2. Stress test có kiểm soát

Không dùng tài khoản/tenant thật hoặc gửi decompression bombs không kiểm soát lên production. Thử tải với dữ liệu giả, traffic budget, giới hạn thời gian và cơ chế ngắt; giám sát RAM/disk/CPU và tránh làm ảnh hưởng người dùng khác.

## 29. Case study: export dữ liệu lớn bị timeout, nén hai lần và resume sai

### 29.1. Bối cảnh

Một đối tác B2B cần xuất 2 GiB đơn hàng mỗi đêm. API hiện tại:

```http
GET /v1/orders/export?all=true HTTP/1.1
Authorization: Bearer <access-token>
Accept-Encoding: gzip
```

Server tải toàn bộ kết quả vào bộ nhớ, serialize ra JSON rồi gzip. Gateway cũng bật compression; khi response lớn, memory tăng mạnh và client nhận file chậm. Client thấy timeout ở phút thứ 8 và gửi lại request từ đầu. Một phiên bản sửa nhanh bật Range nhưng server lại thực hiện Range trên **JSON identity** rồi nén đoạn đó, trong khi client tưởng đang nối bytes của **gzip representation**.

### 29.2. Các lỗi thiết kế

1. **Không có mục đích dữ liệu tối thiểu:** export toàn bộ fields dù consumer chỉ cần vài cột.
2. **Buffer toàn bộ dataset:** memory tăng theo size, có nguy cơ OOM.
3. **Không có mô hình snapshot:** dữ liệu đổi giữa hai lần retry, consumer có thể có file khác.
4. **Compression policy ở nhiều tầng:** gateway và origin có thể tranh nhau encoding/headers, gây nén lặp hoặc metadata sai.
5. **Không có resume contract:** Range không dùng cùng selected representation và strong ETag.
6. **Thiếu operation ID:** timeout khiến client không biết export đã được tạo hay chưa.
7. **Không có quota/retention:** mỗi retry tạo một export nặng mới, files cũ tích tụ.
8. **Privacy/caching:** response theo tenant đi qua CDN nhưng cache configuration chưa xét caller scope.

### 29.3. Thiết kế lại

**Bước 1 — Rút gọn dữ liệu.** Chỉ giữ fields và records cần; hỗ trợ delta sync hoặc cursor nếu consumer không thật sự cần full snapshot.

**Bước 2 — Tách tác vụ tạo file.** `POST /exports` với idempotency key, trả `202` và operation ID sau durable admission. Worker xây file theo streaming, bounded DB cursor và backpressure.

**Bước 3 — Tạo artifact bền vững.** Lưu file vào object storage cùng snapshot metadata, content type, size và digest/strong validator đúng representation. Chỉ đánh dấu `succeeded` khi artifact đủ điều kiện tải theo contract.

**Bước 4 — Chọn encoding theo nhu cầu.** Có thể lưu file CSV/NDJSON identity để resume byte ranges dễ dàng, hoặc lưu **một file nén versioned** và cho client resume theo encoded bytes của file đó. Không thay coding bất ngờ giữa các ranges.

**Bước 5 — Download an toàn.** Trả URI có quyền/TTL; dùng `GET` với `Range`/`If-Range` và kiểm `206`/`200`/`416`. Cấm shared cache dữ liệu riêng tư trừ khi thiết kế partition đúng.

**Bước 6 — Phục hồi và quan sát.** Client lưu operation ID, file version, downloaded byte offset và checksum. Nếu upload/download bị ngắt, hỏi state có thẩm quyền hoặc resume theo strong ETag thay vì tạo job mới. Đo CPU, bytes, RAM, TTFB, completion, retries và checksum failures.

### 29.4. Hai lựa chọn artifact khác nhau

| Chiến lược | Lợi ích | Rủi ro/chi phí |
| --- | --- | --- |
| **File identity + Range** | Byte offsets đơn giản, kiểm tra dễ; linh hoạt content coding theo response khi không resume. | Truyền nhiều bytes hơn nếu không nén. |
| **File compressed versioned + Range encoded bytes** | Ít bytes trên mạng và storage; có thể tải tiếp file nén ổn định. | Client phải hiểu đang nối **encoded bytes**, giải nén ở bước phù hợp; metadata/ETag/caching phức tạp hơn. |

Không có lựa chọn đúng cho mọi tích hợp. Nếu một consumer tải file mỗi đêm trên đường truyền chậm, file compressed versioned có thể rất hiệu quả; nếu cần random access vào records hoặc clients không hỗ trợ coding, identity hoặc định dạng phân mảnh có index có thể hợp hơn.

### 29.5. Điều gì chứng minh thiết kế mới tốt hơn?

Không chỉ “giảm 75% bytes”. Cần đo cùng dataset/client/network: completion p95/p99, memory peak, CPU cost, egress, retry bytes bị lãng phí, số lần export trùng, khả năng resume thành công và tỷ lệ checksum mismatch. Đồng thời xác nhận không lộ dữ liệu cross-tenant và không phá contract ở các SDK cũ.

## 30. Bài tập vận dụng

**Bài 1 — Content coding.** Response có `Content-Type: application/json` và `Content-Encoding: gzip`. Sau giải nén, parser nhận kiểu dữ liệu gì? `Content-Length` (nếu có) tính byte nào?

**Bài 2 — Thương lượng nén.** Client gửi `Accept-Encoding: gzip;q=0, br;q=1`. Server hỗ trợ cả gzip và br. Có được trả gzip không? Vì sao?

**Bài 3 — Nhỏ và lớn.** Một JSON response 150 bytes và một CSV 200 MiB đều được nén gzip level cao nhất. Điều gì có thể không tối ưu?

**Bài 4 — JSON vs JPEG.** Vì sao việc nén thêm JPEG/MP4 có thể tốn CPU mà ít giảm băng thông?

**Bài 5 — Vary/cache.** Hai clients cùng GET catalog nhưng một dùng gzip, một dùng identity. Shared cache chỉ key theo URL, không xét `Accept-Encoding`. Điều gì có thể xảy ra?

**Bài 6 — ETag variants.** Server trả cùng strong ETag cho identity và gzip bytes khác nhau. Điều này có phù hợp semantics strong validator không?

**Bài 7 — Transfer-Encoding.** `Transfer-Encoding: chunked` ở HTTP/1.1 có tự nén dữ liệu không? HTTP/2 có dùng cùng chunked framing không?

**Bài 8 — Backpressure.** DB đọc 50.000 records/s, client xử lý 100 records/s, server luôn append vào array. Rủi ro gì? Nên thay đổi gì?

**Bài 9 — NDJSON.** Client dùng `response.json()` trên một stream nhiều JSON objects phân tách newline. Kết quả có chắc đúng không? Cần parser nào?

**Bài 10 — Truncated stream.** Server đã gửi HTTP `200` và 90% NDJSON thì connection đứt. Client có được coi export thành công không? Nên có cơ chế nào?

**Bài 11 — Byte range.** Với file dài 10.485.760 bytes, `Range: bytes=0-1048575` yêu cầu bao nhiêu bytes? Status và `Content-Range` khi server đáp ứng?

**Bài 12 — If-Range.** Client tải được 1 MiB của version v1, server đã thay file sang v2. Vì sao ghép bytes của v2 vào v1 nguy hiểm? `If-Range` giúp gì?

**Bài 13 — Range + gzip.** Client lưu 1 MiB đầu của identity file, sau đó xin Range trên gzip variant. Có thể ghép trực tiếp hai phần không?

**Bài 14 — 416.** Client xin bytes từ offset 20 triệu của file 10 MiB. Server nên phản hồi gì và client cần xử lý thế nào?

**Bài 15 — Upload timeout.** Client PATCH 4 MiB part, server đã commit nhưng response mất. Client nên tự tăng offset, gửi lại cùng offset hay hỏi committed offset?

**Bài 16 — Resumable upload.** Vì sao `Content-Range` trong một request PUT không tự biến endpoint thành protocol upload từng phần? Cần định nghĩa thêm gì?

**Bài 17 — Decompression bomb.** File nén 100 KiB mở ra 3 GiB. Chỉ có giới hạn `Content-Length <= 1 MiB` đã đủ bảo vệ API chưa?

**Bài 18 — Digest.** Client gửi file độc hại và SHA-256 chính xác của chính file đó. Digest có chứng minh file an toàn hoặc caller đáng tin không?

**Bài 19 — Expect.** `Expect: 100-continue` giúp gì cho upload lớn? Sau `100 Continue`, server có thể vẫn trả `413` không?

**Bài 20 — 202 vs download.** API nhận export job và trả `202`. Vì sao client không nên tiếp tục giữ HTTP connection chờ CSV trong chính response đó nếu contract là job bất đồng bộ?

**Bài 21 — Signed URL.** Object-storage URL có chữ ký và hết hạn sau 10 phút bị ghi vào access log công khai. Những rủi ro gì?

**Bài 22 — Chọn giải pháp.** UI chỉ hiển thị 30 đơn đầu, nhưng backend stream toàn bộ 1 triệu đơn. Thiết kế phù hợp hơn có thể là gì?

<details>
<summary>Gợi ý đáp án</summary>

1. Sau giải nén, parser hiểu JSON. `Content-Length` nếu hiện diện cho content đã gzip mô tả encoded bytes được truyền, không phải JSON uncompressed length.
2. Không. `q=0` loại gzip; `br` được chấp nhận. Server phải theo negotiation hoặc xử lý không có representation phù hợp.
3. JSON quá nhỏ có overhead làm nén không lợi; CSV lớn nếu nén level tối đa có thể dùng quá nhiều CPU/TTFB. Cần threshold, streaming và benchmark.
4. Những formats đó đã có cơ chế nén hiệu quả theo cấu trúc riêng; nén chồng thường ít giảm bytes, thậm chí tăng kích thước/CPU.
5. Cache có thể trả gzip body cho client identity hoặc ngược lại. Dùng `Vary: Accept-Encoding` và đúng cache key/variant policy.
6. Thường không phù hợp. Strong validator cho các representation bytes khác nhau cần được phân biệt; weak validator chỉ khi semantics cho phép.
7. Không. Chunked là framing HTTP/1.1, không phải compression. HTTP/2/3 có cơ chế frames/streams khác.
8. Buffer phình theo tốc độ chênh lệch, OOM và GC pressure. Dùng cursor/stream/backpressure, bounded buffers và concurrency limits.
9. Không. NDJSON là nhiều JSON texts, không phải một JSON document. Dùng TextDecoder streaming và parser theo từng dòng với giới hạn size.
10. Không. Cần completeness marker/count/checksum/checkpoint, hoặc tải tiếp đúng snapshot để đối soát; HTTP 200 ban đầu không xác nhận full completion.
11. 1.048.576 bytes; `206 Partial Content` và `Content-Range: bytes 0-1048575/10485760` nếu đáp ứng range của identity file đó.
12. Có thể làm file corrupt vì hai versions khác bytes. `If-Range` với strong ETag cho phép server gửi range nếu vẫn cùng variant/version, ngược lại trả full representation.
13. Không. Range áp trên **selected representation encoded bytes**; offset gzip khác identity. Cần giữ cùng variant và validator.
14. `416 Range Not Satisfiable`, có thể kèm `Content-Range: bytes */10485760`; client kiểm file size/version và sửa offset.
15. Hỏi committed offset có thẩm quyền, rồi resume theo protocol; không tự giả định ACK thành công hoặc retry append mù.
16. Range retrieval và upload update khác semantics. Cần protocol rõ về method, offset/part IDs, session, checksum, concurrency, completion và retry; không dùng PUT+Content-Range tùy tiện.
17. Chưa. Cần max decoded bytes, ratio/time/CPU limits, parser bounds và streaming cleanup.
18. Không. Digest chỉ giúp kiểm tính toàn vẹn với giá trị kỳ vọng; không xác thực chủ thể, không quét malware hay chứng minh file hợp lệ nghiệp vụ.
19. Cho server cơ hội chấp nhận/từ chối trước khi client gửi body lớn. `100` là interim, không bảo đảm content sau đó sẽ hợp lệ; server vẫn có thể `413`.
20. `202` chấp nhận job để xử lý sau; client nên theo dõi operation monitor hoặc webhook và tải artifact qua endpoint riêng khi ready.
21. URL là credential; người đọc log có thể tải file trong TTL/scope, tiết lộ dữ liệu. Cần TTL/least privilege, không log URL, bảo vệ logs và kiểm soát quyền khi phát hành.
22. Pagination/cursor với `limit=30` và sparse fields, cộng cache hợp lệ, thường giảm đáng kể bytes/DB cost so với stream toàn bộ tập dữ liệu.

</details>

## 31. Checklist thiết kế nén và truyền dữ liệu lớn

1. **Mục đích:** consumer có thực sự cần toàn bộ dữ liệu hay chỉ một projection/page/delta?
2. **Media type:** JSON/NDJSON/CSV/file binary có schema và delimiter/framing rõ?
3. **Content coding:** supported gzip/br/zstd/identity, quality values và fallback được xử lý đúng?
4. **Headers:** `Content-Type`, `Content-Encoding`, `Content-Length` và `Vary` có phản ánh đúng bytes được truyền?
5. **Cache:** variant ETag, `304`, shared cache, privacy và CDN transform đã được thiết kế?
6. **Threshold:** không nén response quá nhỏ hoặc dữ liệu vốn đã nén một cách mù quáng?
7. **CPU/latency:** compression level, TTFB/p95/p99, client decode cost và bandwidth được benchmark?
8. **Streaming:** DB cursor → serializer → compression → network → parser có backpressure end-to-end?
9. **Memory:** peak buffers, concurrency, max records/chunks và cleanup khi client abort có giới hạn?
10. **Completeness:** stream bị cắt có checkpoint/manifest/checksum để không coi partial result là success?
11. **Range:** `206`/`416`/`Content-Range`/`Accept-Ranges` và behavior của `200` khi Range bị bỏ qua đã rõ?
12. **Resume:** `If-Range` với strong ETag, variant/version không đổi; offsets đúng selected representation?
13. **Upload:** direct storage hoặc app streaming, session/parts/offset/expiry và finalization hợp đồng rõ?
14. **Integrity:** per-part và whole-object digest, bytes scope và malware/format validation có đầy đủ?
15. **Limits:** encoded/decompressed bytes, ratio, parser depth, request cost, disk và timeout được enforce?
16. **Framing:** HTTP/1.1 chunked khác content compression; HTTP/2/3, gateway và request smuggling được kiểm thử?
17. **Early rejection:** `Expect: 100-continue` khi hỗ trợ, `413`/`415`/`429`/`503` đúng nguyên nhân?
18. **Security:** compressed side channels, SSRF, path traversal, zip bombs, raw tokens và PII được bảo vệ?
19. **Authorization:** file, stream, cache, signed URL, upload session và byte range đều phải kiểm quyền?
20. **Async:** export lâu có `202`, operation ID, idempotency, status/result/retention và webhook phù hợp?
21. **Client recovery:** mất response, timeout hoặc retry không tạo duplicate export/upload business effects?
22. **Testing:** codec variants, gzip auto-decode, ranges, partial streams, upload races, CDN transform và failure injection?
23. **Observability:** CPU/memory, compression ratios, egress, abort/resume/checksum failures và cost per tenant được đo?
24. **Compatibility:** có kế hoạch cho clients/proxies không hiểu codec, Range hoặc streaming media type mới?

## 32. Tài liệu tham khảo và điểm ghi nhớ

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `Accept-Encoding`, `Content-Encoding`, `Vary`, `Content-Length`, `Range`, `If-Range`, `206`, `413`, `415`, `416`, `100 Continue` và validators.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): `Cache-Control`, `Vary`, freshness và revalidation.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing và chunked transfer coding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): frames/streams và flow control của HTTP/2.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): cách HTTP/3 vận hành trên QUIC streams.
- [RFC 7932 — Brotli Compressed Data Format](https://www.rfc-editor.org/rfc/rfc7932): định dạng Brotli.
- [RFC 8878 — Zstandard Compression and the application/zstd Media Type](https://www.rfc-editor.org/rfc/rfc8878): định dạng Zstandard và media type file zstd; **không đồng nghĩa mọi HTTP client bắt buộc hỗ trợ `Content-Encoding: zstd`**.
- [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530): `Content-Digest` và `Repr-Digest` cho tính toàn vẹn content/representation theo semantics chuẩn.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): trả lỗi có cấu trúc, ví dụ `413`/`409` theo contract.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): PATCH semantics và partial updates, không tự định nghĩa resumable upload.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): request/response descriptions, media types và binary content.
- [tus Resumable Upload Protocol](https://tus.io/protocols/resumable-upload): tham khảo một protocol có quy tắc rõ về sessions/offsets/version negotiation, không tự tương thích chỉ vì dùng `Upload-Offset`.
- [OWASP API Security Top 10 (2023) — API4 Unrestricted Resource Consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/): hạn chế tài nguyên và tính năng tốn kém.
- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): kiểm MIME/extension, loại file, path, malware và lưu trữ upload an toàn.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): HTTPS, auth, giới hạn và bảo vệ đầu vào/đầu ra API.

**Điểm ghi nhớ:** **Nén** giảm bytes nếu nội dung nén tốt nhưng tiêu tốn CPU/bộ nhớ và có thể tạo side channels; **streaming** giảm buffering/TTFB nhưng không tự giảm tổng dữ liệu hay bảo đảm resume; **byte-range download** cho phép tải từng phần khi giữ đúng selected representation, ETag và offsets; **resumable upload** cần một protocol ứng dụng rõ về session, offset, integrity và finalization; **cache/CDN** chỉ giúp khi representation variants và quyền truy cập được phân tách đúng. Thiết kế API phù hợp không cố nén mọi thứ: nó **gửi đúng dữ liệu cần thiết, chọn codec/format theo client, đặt ngân sách tài nguyên, có cách phục hồi khi đứt mạng và đo hiệu quả thực tế** trên toàn đường từ backend đến consumer.
