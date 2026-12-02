# Giới hạn kích thước đầu vào và kiểm tra cú pháp thông điệp

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

1. Phân biệt **cú pháp HTTP message** với **ngữ nghĩa HTTP** và **cấu trúc payload** do ứng dụng quy định.
2. Đặt giới hạn riêng cho **request target/URI**, dòng bắt đầu, số lượng và kích thước header, body, nội dung sau giải nén, số phần multipart, mức lồng JSON và thời gian nhận dữ liệu.
3. Giải thích **message framing** trong HTTP/1.1: `Content-Length`, `Transfer-Encoding: chunked`, kết thúc header bằng CRLF, sự khác biệt giữa payload bytes và độ dài của chuỗi Java.
4. Nhận diện cách parser không nhất quán giữa proxy và origin có thể dẫn tới **HTTP request smuggling/desynchronization**; chọn chính sách từ chối thông điệp mơ hồ tại ranh giới.
5. Phân biệt HTTP/1.1 với HTTP/2/HTTP/3 về header, pseudo-header, framing, flow control và những trường kết nối bị cấm.
6. Chọn status code có ý nghĩa: `400`, `408`, `413`, `414`, `415`, `422`, `431` cùng các trường hợp `411`, `417` và `429`.
7. Kết hợp kiểm tra **Content-Type**, **Content-Encoding**, charset, JSON schema, multipart metadata và URL percent encoding mà không lẫn chúng với kiểm tra kích thước.
8. Thiết kế các giới hạn chống cạn tài nguyên: concurrency, slow client, backpressure, upload quotas, disk temp và chống payload giải nén quá lớn.
9. Dùng ví dụ Java và cấu hình reverse proxy để thực thi kiểm tra ở **nhiều tầng nhất quán**, không tự viết parser HTTP từ byte thô.
10. Xây test matrix gồm request hợp lệ, vượt ngưỡng, lỗi framing, dữ liệu bị cắt, parser differential và tình huống retry sau lỗi.

Bài thuộc chương **Bảo mật HTTP** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module giải thích hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành cache, redirect, content negotiation và lỗi truyền tải để client–server giao tiếp đúng ngữ nghĩa. Bài này tập trung vào việc **chấp nhận, phân tích và giới hạn một HTTP message ngay tại ranh giới tin cậy**.

> **Nguyên tắc cốt lõi:** Mọi đầu vào từ mạng đều không đáng tin cho đến khi **cú pháp, độ dài, cách xác định ranh giới, encoding và hợp đồng ứng dụng** được kiểm tra. Mỗi giới hạn nên có đơn vị rõ ràng, áp dụng ở đúng lớp, và được giám sát; **không chỉ dựa vào một header do client tự khai**.

---

## 1. Vì sao kích thước và cú pháp là vấn đề bảo mật?

Một API đơn giản:

```http
POST /assignments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 29

{"title":"Bài tập tuần một"}
```

có vẻ chỉ cần deserialize JSON rồi tạo tài nguyên. Nhưng server có thể gặp:

- Request target dài hàng megabyte.
- Hàng chục nghìn HTTP headers.
- Header có ký tự điều khiển hoặc cấu trúc không hợp lệ.
- Body dài hơn giới hạn bộ nhớ.
- Body khai báo `Content-Length` không đúng thực tế.
- Các tầng hiểu `Content-Length` và `Transfer-Encoding` khác nhau.
- JSON lồng hàng nghìn cấp.
- Chuỗi JSON rất dài hoặc số có hàng triệu chữ số.
- File upload chứa hàng nghìn multipart parts.
- Payload nén nhỏ nhưng phình ra rất lớn.
- Client gửi từng byte cực chậm, giữ connection/worker.
- Body hợp lệ cú pháp nhưng dữ liệu không hợp lệ nghiệp vụ.

Nếu server đọc toàn bộ request vào RAM rồi mới kiểm tra, nó đã **tiêu tốn tài nguyên trước khi từ chối**.

### Ba mục tiêu bảo vệ

1. **Tính sẵn sàng:** Một request không được chiếm vô hạn CPU, memory, disk, thread hoặc connection.
2. **Tính toàn vẹn cách hiểu:** Proxy, gateway và origin phải thống nhất **một HTTP request bắt đầu/kết thúc ở đâu**.
3. **Tính chính xác nghiệp vụ:** Ứng dụng chỉ xử lý dữ liệu đúng schema, encoding, quyền và giới hạn.

## 2. Mô hình nhiều lớp của một thông điệp

```mermaid
flowchart TD
    A[Socket / TLS / QUIC] --> B[HTTP framing và parser]
    B --> C[HTTP method URI headers]
    C --> D[Body bytes và content coding]
    D --> E[Media-type parser: JSON / form / multipart]
    E --> F[Schema và quy tắc ứng dụng]
    F --> G[Authorization và business operation]
    B --> X[Giới hạn framing và connection]
    C --> Y[Giới hạn URI / header / method]
    D --> Z[Giới hạn byte mã hóa / giải mã]
    E --> W[Giới hạn depth / fields / files]
    F --> V[Giới hạn miền giá trị / quota]
```

Một validation ở lớp này **không tự thay thế** lớp khác.

Ví dụ:

- `Content-Length: 100` không chứng minh body JSON hợp lệ.
- JSON hợp lệ không chứng minh caller có quyền tạo order.
- HTTPS hợp lệ không chứng minh header/body không độc hại.
- `Content-Type: application/json` không đảm bảo body thực sự là JSON.
- Giới hạn body 1 MiB không ngăn một URI 5 MiB nếu URI limit chưa có.

## 3. Cần phân loại những loại kích thước nào?

| Phạm vi | Đơn vị gợi ý | Ví dụ kiểm soát |
| --- | --- | --- |
| Request line / request target | Byte/octet | Path/query tối đa N byte |
| Một header field | Byte sau biểu diễn/parsing phù hợp | Không nhận value quá dài |
| Tổng header section | Byte sau giải mã header compression khi cần | Tránh nhiều field làm cạn RAM |
| Số header fields | Số lượng | Chặn hàng nghìn field nhỏ |
| Body trên đường truyền | Byte | Không nhận upload vô hạn |
| Body sau giải nén | Byte | Chống gzip expansion |
| Tỷ lệ giải nén | Tỷ số | Giảm rủi ro compressed bomb |
| JSON depth | Mức lồng | Giới hạn arrays/objects lồng |
| Số thuộc tính/array elements | Số lượng | Tránh tập hợp quá lớn |
| Độ dài một string JSON | Ký tự hoặc byte, khai báo rõ | Tránh string khổng lồ |
| Multipart parts | Số phần | Tránh hàng nghìn metadata entries |
| File upload | Byte/file, số file | Giới hạn dung lượng và số file |
| Thời gian đọc headers/body | Duration | Chống slow client |
| In-flight requests | Số request/connections | Admission/concurrency control |
| Tổng dữ liệu theo user/tenant | Quota theo thời gian | Tránh chia nhỏ để vượt per-request limit |

**Mọi ngưỡng trong bài là ví dụ thiết kế**, không phải con số HTTP chuẩn áp dụng toàn cầu.

## 4. Mô hình chính sách kích thước theo endpoint

Không nên chọn một `MAX_BODY_SIZE` chung để phục vụ cả login và upload video.

Ví dụ minh họa:

| Route | Method | Limit body nhận | Limit sau giải nén | Giới hạn thêm |
| --- | --- | ---: | ---: | --- |
| `/login` | POST | 16 KiB | 16 KiB | JSON depth ≤ 8 |
| `/profiles/me` | PATCH | 64 KiB | 64 KiB | Field count ≤ 40 |
| `/assignments` | POST | 256 KiB | 256 KiB | JSON depth ≤ 32 |
| `/attachments` | POST | 10 MiB | Theo file contract | ≤ 5 files, ≤ 20 parts |
| `/health` | GET | Không chấp nhận body theo contract | — | Ít headers |
| `/search` | GET | Không chấp nhận body theo contract | — | Query params có giới hạn |

Giá trị chỉ để minh họa. Khi thiết kế thật cần dựa vào dữ liệu hợp lệ lớn nhất, nhu cầu client, định dạng, overhead, bottleneck và threat model.

### Bảo vệ đa tầng

- **Edge:** ngăn request quá lớn trước khi làm tốn downstream.
- **Gateway:** hạn chế theo route/tenant, normalize routing.
- **Application:** giới hạn thực tế trước parser, schema và nghiệp vụ.
- **Storage:** quota, file limits, retention.
- **Observability:** không ghi payload hoặc cardinality quá lớn.

Các tầng có thể có ngưỡng khác nhau, nhưng phải **không mâu thuẫn theo hướng tạo bypass**.

## 5. Cú pháp HTTP/1.1: start-line, header section, body

Một request HTTP/1.1 có dạng khái niệm:

```text
request-line CRLF
*(header-field CRLF)
CRLF
optional message body
```

Ví dụ:

```http
GET /lessons/42?lang=vi HTTP/1.1
Host: api.example.test
Accept: application/json

```

Các dòng in trong code block được hiển thị thân thiện; trên dây HTTP/1.1, dấu kết thúc dòng chuẩn là cặp byte **CRLF** (`\r\n`).

### Request line gồm

```text
method SP request-target SP HTTP-version CRLF
```

Ví dụ:

```text
GET /lessons/42 HTTP/1.1
```

Ở tầng parser, cần xác định chính xác các dấu phân cách. **Không tự dùng `String.split(" ")` trên raw TCP bytes** để phân tích HTTP trong production.

### Parser chuẩn có trách nhiệm gì?

- Đọc start-line và headers theo cú pháp/version hợp lệ.
- Xác định message framing.
- Xử lý connection persistence.
- Ngăn việc hai request ghép nối bị hiểu sai.
- Áp giới hạn byte/time/resource.
- Đưa dữ liệu đã được phân tích cho ứng dụng qua API server.

Ứng dụng **không nên viết lại parser HTTP/1.1** bằng regex hoặc xử lý chuỗi tùy ý.

## 6. Giới hạn request target và `414 URI Too Long`

Một request target có thể chứa path và query rất dài:

```http
GET /search?q=...very-long-query... HTTP/1.1
Host: api.example.test

```

Status phù hợp khi server từ chối vì request target quá dài là:

```http
HTTP/1.1 414 URI Too Long
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"URI Too Long","status":414}
```

### Nguy cơ khi URI dài

- Cạn buffer/heap tại gateway.
- Log storage và tracing attributes quá lớn.
- Cache key không giới hạn độ dài.
- Regex hoặc routing xử lý tốn CPU.
- Tăng số lượng query params và nguy cơ parse chậm.
- URL chứa PII/secret có thể bị nhân bản trong log.

### Phân biệt status

- **`414`:** request target/URI quá dài.
- **`431`:** header fields quá lớn.
- **`413`:** request content/body quá lớn.
- **`400`:** thông điệp không hợp lệ cú pháp.

Không trả `413` cho mọi thứ “dài”; nên phân biệt để chẩn đoán và điều chỉnh chính sách.

## 7. Percent encoding trong path/query

Một URL có thể chứa percent-encoded bytes:

```text
/files/report%20november.pdf
/search?q=a%2Bb
```

Khi phân tích phải phân biệt:

- Giá trị **encoded** trên request target.
- Giá trị **decoded** theo quy tắc URI.
- Ký tự Unicode sau giải mã charset khi áp dụng.
- Hình thức chuẩn hóa dùng cho route/authorization/cache key.

### Những trường hợp đáng kiểm tra

| Đầu vào | Rủi ro |
| --- | --- |
| Percent triplet sai cú pháp | Parser khác nhau có thể xử lý khác |
| Encoded slash `%2F` | Route/proxy/backend có thể phân đoạn khác |
| Encoded dot segments | Path normalization/traversal |
| Double encoding | Tầng A decode một lần, tầng B decode thêm |
| Null/control characters | Lỗi parser/headers/log |
| Quá nhiều query parameters | CPU/memory, map collisions |
| Các key lặp | Parser chọn first/last/all khác nhau |
| Unicode dạng tương đương | Cache key, authorization, uniqueness khác nhau |

### Quy tắc hữu ích

**Không decode tùy tiện nhiều lần.** Chọn một điểm canonicalization, kiểm tra đầu vào sau chuẩn hóa, và đảm bảo routing, authorization, cache và application nhìn thấy cùng một resource identity.

### Ví dụ sai

```text
Gateway authorize path đã decode một lần.
Application decode lần hai và xử lý path khác.
```

Ngay cả khi HTTP message đúng framing, **parser differential ở URI** vẫn có thể tạo lỗ hổng bảo mật.

## 8. Header name phải có cú pháp hợp lệ

Header field name trong HTTP có ràng buộc cú pháp token. Những tên tùy ý chứa khoảng trắng, dấu hai chấm nhúng hoặc control chars không thể được coi là field name hợp lệ.

Ví dụ hợp lệ về hình thức:

```http
Content-Type: application/json
X-Request-ID: req-123
```

Ví dụ không hợp lệ:

```text
Bad Header: value
Foo:Bar: value     # phân tích không đúng nếu xem toàn bộ là tên
```

### Vì sao quan trọng?

Nếu proxy và origin khác nhau về ranh giới field name/value, chúng có thể đưa ra các quyết định khác nhau:

- Gateway cho phép, backend hiểu là một header khác.
- Một header bảo mật bị ghi đè.
- Request routing đổi nghĩa.
- HTTP message framing trở nên không nhất quán.

### Không tự parse header từ text thô

Dùng HTTP server stack đã được duy trì và áp chính sách chặt. Ứng dụng có thể kiểm tra **giá trị và số lượng field** sau khi parser xác định cú pháp, nhưng không nên tự thay thế validation của HTTP parser.

## 9. Header value và ký tự điều khiển

Header value có quy tắc ký tự/byte cho phép của version HTTP đang dùng. Những byte như CR hoặc LF đặt sai vị trí có thể làm parser hoặc logger hiểu nhầm ranh giới field.

Một đầu vào chứa xuống dòng:

```text
X-Display-Name: Alice\r\nInjected-Header: unexpected
```

không được chấp nhận như một giá trị vô hại trong API tạo header.

### Hậu quả của header injection/response splitting

- Tạo header không mong muốn.
- Thay đổi response caching/cookies.
- Sửa `Location`.
- Phá cấu trúc log.
- Gây khác biệt giữa proxy và origin.

### Cách phòng vệ

- Dùng API thư viện để xây header, không nối chuỗi HTTP thô.
- Validate dữ liệu đầu vào theo schema trước khi dùng làm response header.
- Từ chối CR/LF/control chars không hợp lệ.
- Không copy untrusted `User-Agent`/`Referer` sang output header.
- Không để một hệ thống “sửa” header sai cú pháp rồi một hệ thống khác xử lý nghĩa khác.

## 10. `obs-fold`: gấp dòng header kiểu cũ

Một số cú pháp HTTP lịch sử cho phép header folding bằng dòng tiếp theo bắt đầu khoảng trắng/tab. Trong HTTP hiện đại, đây là dạng **obsolete** và tạo rủi ro parser differential.

Ví dụ dạng cũ không nên phát:

```text
X-Example: value-one
 value-two
```

### Rủi ro

- Proxy A gộp thành một giá trị.
- Server B coi như một header mới hoặc lỗi.
- Bộ lọc bảo mật chỉ kiểm dòng đầu.
- Ranh giới request/headers bị hiểu khác nhau.

Một sender hiện đại **không được tạo obs-fold** trong field bình thường. Recipient phải xử lý theo protocol rules; với request, **từ chối là một phương án phòng thủ rõ ràng**, và cần nhất quán giữa các hop.

## 11. Giới hạn một header và tổng header section

Một request có thể chứa một header rất dài:

```http
Cookie: session=<very-long-value>
```

hoặc hàng nghìn headers nhỏ:

```text
X-A: 1
X-B: 1
X-C: 1
...
```

Vì vậy cần **ít nhất hai loại giới hạn**:

1. Kích thước **một field hoặc line**, tùy parser/protocol.
2. Kích thước **tổng header section**.

Thêm **số lượng headers** cũng hữu ích vì nhiều field nhỏ có chi phí xử lý trên từng entry.

### Các giá trị ví dụ

```text
maxHeaderFieldBytes = 8 KiB
maxHeaderSectionBytes = 32 KiB
maxHeaderCount = 100
```

Đây là ví dụ policy; không phải bắt buộc từ chuẩn HTTP.

### Sau header compression

Với HTTP/2 hoặc HTTP/3, header block có thể được nén bằng HPACK/QPACK; **độ lớn trên dây nhỏ không có nghĩa header section sau giải nén nhỏ**. Áp giới hạn thích hợp trên representation sau giải mã.

## 12. `431 Request Header Fields Too Large`

Khi header fields lớn hơn khả năng/chính sách server, có thể trả:

```http
HTTP/1.1 431 Request Header Fields Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Request headers exceed the allowed limit","status":431}
```

### Nguyên nhân thực tế

- Cookie browser tăng không kiểm soát.
- JWT/session metadata quá lớn trong header.
- Nhiều tracing baggage entries.
- Header custom chứa JSON blob.
- Authentication proxy thêm quá nhiều headers.
- Client gửi quá nhiều header fields.

### Có nên echo tên/value gây lỗi?

Có thể mô tả **loại lỗi**; không nên echo nguyên `Cookie`/`Authorization`/baggage vào response hoặc log.

### Phân biệt `400` và `431`

- Header sai cú pháp: `400` có thể phù hợp.
- Header quá lớn: `431` thể hiện rõ vấn đề nếu stack còn có thể trả response đúng.
- Nếu parser từ chối trước tầng ứng dụng, gateway có thể chọn response/đóng kết nối theo implementation; ứng dụng không luôn kiểm soát body lỗi.

## 13. `Content-Length`: độ dài theo byte, không phải ký tự

Trong HTTP/1.1, `Content-Length` biểu thị số **octets** của phần content theo ngữ nghĩa framing khi được sử dụng hợp lệ.

Ví dụ:

```http
POST /notes HTTP/1.1
Host: api.example.test
Content-Type: text/plain; charset=utf-8
Content-Length: 5

hello
```

Ở đây 5 byte ASCII tương ứng 5 ký tự.

Nhưng tiếng Việt dùng UTF-8 có thể gồm ký tự nhiều byte. Ví dụ chuỗi `"ắ"` có **1 Unicode code point**, nhưng khi encode UTF-8 thành nhiều octets. Nếu tự đặt `Content-Length` dựa trên `String.length()` của Java, có thể sai.

### Quy tắc

```java
byte[] body = text.getBytes(StandardCharsets.UTF_8);
int contentLength = body.length;
```

Java `String.length()` đếm UTF-16 code units, **không phải kích thước HTTP body byte**.

### Đừng tự đặt header nếu HTTP client quản lý

Với Java `HttpClient` và thư viện HTTP hiện đại, hãy để `BodyPublisher`/HTTP stack quyết định framing/`Content-Length` theo khả năng. Việc tự override có thể làm server đọc thiếu/thừa hoặc từ chối request.

## 14. `Content-Length` sai, trùng hoặc không hợp lệ

Một message có thể gặp:

```text
Content-Length: abc
Content-Length: -1
Content-Length: 1.5
Content-Length: 99999999999999999999999999999
```

Đây không phải các giá trị thập phân không âm hợp lệ được xử lý bằng cách “đoán” tùy ý.

### Trường hợp trùng

```text
Content-Length: 10
Content-Length: 10
```

hoặc một danh sách có các giá trị giống nhau có các quy tắc xử lý riêng trong HTTP/1.1. Các triển khai có thể được phép từ chối hoặc chuẩn hóa **những giá trị nhất quán hợp lệ** trong trường hợp cụ thể.

Nhưng:

```text
Content-Length: 10
Content-Length: 12
```

là framing mâu thuẫn, không được chọn “giá trị mình thích” rồi xử lý bình thường.

### Chính sách phòng thủ

- Không tạo `Content-Length` trùng ở client/proxy.
- Reject framing mơ hồ/mâu thuẫn tại edge.
- Normalize một lần theo protocol nếu implementation chọn hỗ trợ.
- Không để proxy và origin dùng các luật khác nhau.
- Không forward raw malformed headers qua tầng đã “sửa một nửa”.
- Kiểm tra số byte thực đã nhận, không tin một con số client khai.

## 15. `Transfer-Encoding: chunked` trong HTTP/1.1

HTTP/1.1 có cơ chế transfer coding `chunked` để truyền content theo từng chunk mà không cần biết trước tổng độ dài.

Ví dụ biểu diễn:

```http
POST /events HTTP/1.1
Host: api.example.test
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
0

```

Trong byte stream thực, từng chunk gồm kích thước biểu diễn hexadecimal, CRLF, chunk bytes, CRLF; kết thúc bằng zero-size chunk và phần trailer phù hợp.

### Đừng hiểu nhầm chunk size

`5` ở trên nghĩa **5 bytes** của một chunk. Nó **không phải** `Content-Length: 5` của toàn request nếu message có nhiều chunk.

### Giới hạn body với chunked

Không thể chỉ so `Content-Length`, vì request có thể không có header này. Server phải **đếm tổng bytes đã được nhận/giải framing** và ngắt khi vượt ngưỡng theo policy.

### Trailer

Chunked cho phép trailer fields theo quy tắc HTTP. Parser phải kiểm tra trailer, kích thước/số field và không để trailer vượt qua chính sách bảo mật hoặc ghi đè những trường ranh giới quan trọng.

## 16. Khi `Transfer-Encoding` và `Content-Length` cùng xuất hiện

Một HTTP/1.1 request có cả:

```text
Transfer-Encoding: chunked
Content-Length: 123
```

là dấu hiệu **mơ hồ nguy hiểm** khi đi qua nhiều HTTP recipients.

Theo quy tắc HTTP/1.1, transfer coding có thứ tự ưu tiên nhất định trong việc xác định message body length; sự đồng thời này có thể là dấu hiệu cố tình gây request smuggling. Đặc biệt, **không được forward nguyên một request còn giữ cả hai chỉ thị gây nhầm lẫn**.

### Chính sách thực tế ở security boundary

**Từ chối request có cả `Transfer-Encoding` và `Content-Length`** là một chính sách phòng thủ chặt và dễ kiểm toán.

### Tuyệt đối không thiết kế

```text
Gateway tin Content-Length.
Origin tin Transfer-Encoding.
```

Nếu hai thành phần xác định **điểm kết thúc request khác nhau**, attacker có thể khiến một phần byte stream bị hiểu thành request tiếp theo.

### Cần gì ngoài rule này?

- HTTP parser được duy trì theo chuẩn hiện hành.
- Kiểm tra duplicate/invalid framing.
- Proxy normalization hợp lệ, không tạo parser differential.
- Không reuse một connection khi framing không thể xác định an toàn.
- Fault-injection tests giữa các hop.

## 17. HTTP request smuggling/desynchronization là gì?

Đây là nhóm rủi ro trong đó **một byte stream hoặc chuỗi request được các thành phần HTTP phân tích khác nhau**, khiến dữ liệu được ghép vào ranh giới request không mong muốn.

Ví dụ mô hình khái niệm:

```mermaid
sequenceDiagram
    participant C as Client không tin cậy
    participant G as Gateway
    participant O as Origin
    C->>G: HTTP bytes có framing mơ hồ
    Note over G: Parser G chọn ranh giới A
    G->>O: Forward bytes
    Note over O: Parser O chọn ranh giới B
    Note over G,O: A khác B => connection desync
    O-->>G: Response lệch request
```

### Hậu quả có thể xảy ra

- Gán request của người này vào request khác.
- Vượt qua một số bộ lọc dựa vào route/header.
- Gây response mix-up hoặc cache poisoning.
- Tạo request trái dự kiến ở backend.
- Lộ thông tin khi ranh giới message bị trộn.

### Phòng vệ theo thiết kế

1. Từ chối framing mơ hồ.
2. Không cho raw malformed HTTP xuyên qua proxy.
3. Chuẩn hóa và tái tạo message framing khi forward.
4. Giữ parser/proxy/server được cập nhật.
5. Kiểm tra behavior khác nhau giữa HTTP/1.1, HTTP/2 downgrade và gateway.
6. Đóng hoặc không reuse connection có trạng thái framing bất định.
7. Ghi telemetry theo **loại lỗi**, không dump request bí mật.

Bài này tập trung **nhận biết và phòng vệ**, không xây payload khai thác.

## 18. HTTP/1.1 persistent connections làm sai framing nguy hiểm hơn

Khi nhiều requests dùng chung một TCP connection:

```text
[Request A bytes][Request B bytes][Request C bytes]
```

server và proxy phải thống nhất nơi **A kết thúc** trước khi bắt đầu B.

Nếu A có độ dài sai hoặc framing không được xử lý nhất quán:

- Các byte đầu của B có thể bị coi là body A.
- Các byte cuối A có thể bị xem là phần bắt đầu B.
- Response mapping tới request có thể sai.

### Không tiếp tục đọc mù sau lỗi framing

Nếu parser không xác định được ranh giới request:

- Từ chối message theo protocol.
- Tránh tái sử dụng connection cho request sau khi trạng thái byte stream đã bất định.
- Không cố “bỏ qua vài byte” rồi tiếp tục vì có thể làm lỗi lan rộng.
- Tuân theo hành vi đóng stream/connection phù hợp protocol version.

**Đây là vấn đề HTTP framing**, không thể sửa chỉ bằng kiểm tra JSON schema.

## 19. Chunked body bị cắt hoặc chunk size sai

Một client có thể ngắt kết nối khi chưa gửi đủ chunk hoặc body như khai báo.

### Các trường hợp

- Hex chunk size sai cú pháp.
- Chunk dài hơn số bytes thực nhận.
- Thiếu CRLF cần thiết.
- Chưa có zero-size chunk kết thúc.
- Trailer malformed.
- Kết nối đóng sớm.
- Timeout giữa body.

### Cách xử lý

- Không coi body chưa hoàn tất là request thành công.
- Không tạo business side effect trước khi các điều kiện cần thiết được bảo đảm, trừ khi workflow streaming được thiết kế có transaction/recovery rõ.
- Cleanup temporary buffers/files khi phù hợp.
- Log mã lỗi và số bytes nhận theo policy, không dump payload.
- Phân biệt network timeout với application validation error.

### Với upload streaming

Một hệ thống có thể xử lý từng chunk để tiết kiệm RAM. Khi thất bại, cần đánh dấu upload **INCOMPLETE/ABORTED** và xóa hoặc đối soát các part đã ghi, không công bố tệp hoàn chỉnh.

## 20. `Expect: 100-continue` giúp gì?

Client có thể gửi headers trước:

```http
POST /attachments HTTP/1.1
Host: api.example.test
Expect: 100-continue
Content-Length: 5000000
Content-Type: application/octet-stream

```

Sau khi thấy header, server có thể quyết định:

- Cho tiếp tục gửi body qua response informational `100 Continue`.
- Từ chối sớm theo auth, media type hoặc size nếu đã biết.

Ví dụ response từ chối:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Connection: close

{"title":"Upload limit exceeded","status":413}
```

### Không hiểu nhầm

- `100 Continue` **không chứng minh** body hợp lệ hoặc sẽ được chấp nhận.
- Không phải mọi client đều đợi; có client gửi body sau timeout hoặc ngay theo quy tắc của nó.
- Nếu `Content-Length` nhỏ nhưng stream thực vượt ngưỡng, vẫn phải đếm bytes.
- Proxy/gateway có thể có behavior riêng.
- Từ chối trước body giúp giảm chi phí, nhưng **không thay streaming limits**.

### `417 Expectation Failed`

Nếu server không thể đáp ứng expectation đã nhận theo ngữ nghĩa HTTP, `417` có thể phù hợp. Không dùng `417` làm status mặc định cho mọi body lớn; `413` rõ nghĩa hơn cho giới hạn content.

## 21. `413 Content Too Large` và giới hạn body

Khi content vượt giới hạn:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Request content exceeds allowed size","status":413}
```

`413` còn được biết dưới tên lịch sử **Payload Too Large** trong một số phần mềm/tài liệu. Tên hiện hành theo HTTP semantics là **Content Too Large**.

### Server có thể biết sớm hoặc biết khi đọc

- **Biết sớm:** `Content-Length` hợp lệ và lớn hơn limit.
- **Biết sau:** chunked, HTTP/2/3 streaming, body không công bố độ dài hoặc kích thước thực khác dự kiến.
- **Sau giải nén:** content mã hóa có thể nhỏ nhưng output quá lớn.

### Hậu quả với kết nối

Nếu còn body chưa đọc, việc giữ connection alive hoặc trả response có thể cần xử lý đặc biệt để không làm sai framing. HTTP server stack/proxy nên chịu trách nhiệm về việc drain/close phù hợp. Không chỉ trả `413` từ ứng dụng rồi mặc định connection vẫn an toàn để reuse.

### `Retry-After` khi nào có ý nghĩa?

Một server có thể dùng `Retry-After` với `413` nếu tình trạng là tạm thời. Nhưng nếu API có **giới hạn kích thước cố định**, client không nên tự gửi lại **cùng body quá lớn** vô hạn.

## 22. `411 Length Required` không phải quy tắc toàn cầu

Status `411 Length Required` có thể xuất hiện khi server từ chối nhận request vì yêu cầu phải có content length đã định nghĩa.

Tuy nhiên:

- HTTP/1.1 có transfer coding và chunked framing hợp lệ.
- HTTP/2/3 có cơ chế framing stream khác.
- Một HTTP request không có `Content-Length` **không tự là malformed** trong mọi hoàn cảnh.
- Gateway và origin phải có hợp đồng rõ cho endpoint nào yêu cầu biết kích thước trước.

### Tránh lỗi

Không bắt mọi request HTTP mang `Content-Length`, kể cả GET không body, rồi gọi những request khác là attack. **Chuẩn HTTP phân biệt phương pháp xác định độ dài và yêu cầu riêng của server.**

## 23. HTTP/2: không dùng chunked như HTTP/1.1

HTTP/2 biểu diễn requests bằng **frames/streams**, với headers và DATA frames. Không có chunked transfer coding HTTP/1.1 cho body của HTTP/2.

### Những điểm cần xác minh

- Pseudo-headers bắt đầu bằng dấu `:`, ví dụ `:method`, `:scheme`, `:authority`, `:path`.
- Pseudo-headers phải theo quy tắc thứ tự/độ xuất hiện của protocol.
- Field names phải ở lowercase theo HTTP/2.
- Connection-specific header fields từ HTTP/1.1 không được truyền tùy tiện.
- `Transfer-Encoding` không hợp lệ như trong HTTP/1.1.
- Trường `TE` trong HTTP/2 chỉ có phạm vi rất hạn chế, nổi bật là giá trị `trailers`.
- Nếu có `content-length`, giá trị phải nhất quán với lượng content thực theo quy tắc protocol.
- Kết thúc DATA stream không tương đương body được ứng dụng cho phép xử lý.

### Lỗi thiết kế

```text
Nhận HTTP/2
  -> bỏ qua validate pseudo-headers
  -> nối thành chuỗi HTTP/1.1 thô với headers không hợp lệ
  -> origin diễn giải khác
```

Đây là rủi ro **HTTP/2 → HTTP/1.1 translation**. Proxy phải tạo request HTTP/1.1 hợp lệ, nhất quán, không copy các pseudo-header thành text raw.

## 24. HTTP/3 và QPACK: giới hạn vẫn cần sau giải mã

HTTP/3 chạy trên QUIC và sử dụng framing/streams phù hợp; header compression dùng QPACK. Nhưng nguyên tắc vẫn là:

- Kiểm tra pseudo-header và các field bị cấm theo HTTP/3.
- Giới hạn số headers và tổng kích thước sau giải mã.
- Giới hạn body đã nhận, dù DATA đến trên streams.
- Áp flow control/admission controls ở cả transport và ứng dụng.
- Không dùng `Transfer-Encoding: chunked` từ HTTP/1.1 trong message HTTP/3.
- Bảo đảm translation sang origin HTTP/1.1 đúng protocol.
- Reject message malformed thay vì chuyển thành representation khác tùy tiện.

### Compression không thay sizing

Một header block QPACK nhỏ trên dây vẫn có thể tạo representation lớn sau giải mã hoặc có chi phí xử lý đáng kể. Cần cấu hình memory/time limits, không chỉ giới hạn số packet.

## 25. Kiểm tra `Content-Type` và media type

Một request:

```http
POST /assignments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"title":"Bài tập"}
```

Server nên xác định **media type được chấp nhận** theo endpoint.

### Một số trường hợp

| Dữ liệu | Vấn đề | Response có thể phù hợp |
| --- | --- | --- |
| `Content-Type: application/json`, body JSON đúng | Hợp lệ nếu schema đạt | 2xx theo contract |
| `Content-Type: text/plain` cho endpoint chỉ JSON | Media type không hỗ trợ | `415` |
| `Content-Type: application/json`, body sai cú pháp JSON | Payload không parse được | `400` |
| JSON đúng cú pháp, thiếu field bắt buộc | Schema/semantic invalid | `422` hoặc `400` theo contract |
| Body nén với content coding không hỗ trợ | Không giải mã được theo policy | `415` có thể phù hợp |
| Không có Content-Type nhưng có body cần parse | Tùy hợp đồng endpoint | `415`/`400` hoặc quy định khác |

### Không chỉ tin header

`Content-Type` là mô tả do client khai. Server vẫn phải parse và validate thực tế. Tránh dựa vào file extension hoặc MIME string để cho phép một payload tùy ý.

## 26. `Content-Encoding` khác `Transfer-Encoding`

Hai header phục vụ mục đích khác nhau:

| Header | Chức năng |
| --- | --- |
| `Content-Type` | Loại representation (`application/json`, `image/png`...) |
| `Content-Encoding` | Content coding của representation, như `gzip` |
| `Transfer-Encoding` | Cơ chế mã hóa truyền tải/framing của HTTP/1.1, như `chunked` |
| `Accept-Encoding` | Client nêu content codings mong muốn cho **response** |

Một request có thể là:

```http
POST /import HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 512

...512 bytes nội dung gzip...
```

Ở đây:

- `Content-Length` là số bytes content **đã được content-encode** trong HTTP message theo trường hợp này.
- Application cần giải mã gzip trước khi parse JSON.
- Body sau giải nén có thể lớn hơn 512 bytes rất nhiều.
- Không được dùng header `Accept-Encoding` làm bằng chứng server chấp nhận request coding; contract xử lý request content riêng.

## 27. Compressed bomb: giới hạn trước và sau giải nén

Giả sử client gửi:

```text
Compressed request body:     100 KiB
After decompression:         200 MiB
Parser materialization:      có thể còn lớn hơn
```

Nếu server chỉ giới hạn **compressed size**, một request rất nhỏ trên dây có thể tiêu tốn rất nhiều memory/CPU sau giải nén.

### Cần kiểm soát nhiều điểm

1. Maximum compressed bytes.
2. Maximum decompressed bytes.
3. Maximum expansion ratio theo policy nếu phù hợp.
4. Maximum CPU/time giải nén.
5. Maximum JSON nesting/string/number/collection size sau giải nén.
6. Concurrency limiter cho các tác vụ giải nén.
7. Quota cho storage/temp.
8. Stop/cleanup khi vượt limit.

### Không chỉ dùng ratio

Một payload 1 MiB → 2 MiB có ratio nhỏ nhưng vẫn có thể lớn quá mức với endpoint login 16 KiB. Một payload 1 byte → 50 KiB có ratio lớn nhưng tổng size có thể nhỏ. Vì vậy **giới hạn tuyệt đối** vẫn là cơ sở; ratio là lớp bổ sung.

### Tránh parse toàn bộ rồi mới kiểm

```text
readAllBytes()
decompressAll()
deserializeAll()
if (size > limit) reject
```

là anti-pattern, vì tài nguyên đã bị tiêu tốn trước khi quyết định.

## 28. JSON đúng cú pháp chưa chắc hợp lệ và an toàn

Một JSON có thể parse được nhưng gây áp lực tài nguyên:

```json
{
  "items": [
    {"name":"one"},
    {"name":"two"}
  ]
}
```

Khi attacker tăng số phần tử, số field, chuỗi và depth lên cực lớn, parser có thể:

- Dùng nhiều stack/memory.
- Tạo hàng triệu objects.
- Tốn CPU trong validation/conversion.
- Gây số học tràn hoặc tạo BigDecimal quá lớn.
- Gây high-cardinality metrics/logs.
- Tạo dữ liệu không phù hợp với business rule.

### Các giới hạn JSON hữu ích

```text
maxBodyBytes = 256 KiB
maxNestingDepth = 32
maxStringChars = 16 KiB
maxNumberChars = 128
maxItems = 1000
maxFieldsPerObject = 100
maxUniqueFields = theo schema
```

Tùy thư viện, “string length” được tính bằng UTF-16 code units, Unicode code points hoặc byte. **Ghi rõ đơn vị theo implementation.**

## 29. Duplicate JSON object keys và kiểu dữ liệu

Ví dụ:

```json
{"role":"viewer","role":"admin"}
```

Một số parser lấy giá trị đầu, một số lấy giá trị cuối, hoặc giữ cả hai. Nếu gateway kiểm tra `viewer` còn ứng dụng dùng `admin`, kết quả authorization có thể sai.

### Phòng vệ

- Chọn parser/library có chính sách rõ đối với duplicate keys.
- Với input nhạy cảm, cân nhắc từ chối duplicate keys.
- Validate schema và kiểu dữ liệu.
- Không tự parse JSON bằng split/regex.
- Không chuyển bất cẩn number → floating point làm mất độ chính xác ở dữ liệu tài chính.
- Không cho unknown fields tạo cơ chế mass assignment ngoài dự kiến.
- Bảo đảm gateway/application dùng cùng một representation sau validation khi cần.

### JSON syntax error và domain error

```text
{"quantity": }                -> cú pháp sai
{"quantity": -1}              -> cú pháp đúng, quy tắc nghiệp vụ có thể sai
{"quantity": "ten"}           -> cú pháp đúng, type sai
```

Các loại lỗi có thể được ánh xạ `400`/`422` theo API contract; không nhất thiết dùng một status cho mọi trường hợp.

## 30. JSON Unicode, UTF-8 và ký tự điều khiển

JSON gửi qua HTTP thường sử dụng UTF-8 theo quy tắc media type/standard. Các vấn đề cần kiểm tra:

- Byte sequence UTF-8 không hợp lệ.
- Chuỗi có Unicode escape không hợp lệ.
- Control characters không được escape đúng.
- Unicode normalization ở tên người dùng/resource ID.
- Truncation giữa multibyte characters.
- Giá trị có vẻ giống nhau về hiển thị nhưng khác code points.

### Không decode bằng charset mặc định máy

```java
new String(bytes)
```

có thể phụ thuộc charset mặc định nếu dùng overload này trong các runtime/cấu hình khác nhau. Với JSON theo contract UTF-8, dùng parser JSON đúng chuẩn hoặc charset rõ ràng khi thao tác text.

### Cần phân biệt

- **HTTP framing bytes**: xác định body đã nhận bao nhiêu octets.
- **Character decoding**: diễn giải octets thành ký tự.
- **JSON parsing**: kiểm tra cấu trúc.
- **Business validation**: kiểm tra giá trị hợp lệ.

Không gộp các bước rồi giả định một kiểm tra đủ.

## 31. Form URL encoded và số lượng tham số

Một form request:

```http
POST /preferences HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded

theme=dark&lang=vi
```

Các rủi ro tương tự:

- Quá nhiều parameters.
- Key lặp nhiều lần.
- Tên/value rất dài.
- Percent encoding sai.
- Charset không nhất quán.
- Parser khác nhau về dấu `+` và space.
- Nested parameter conventions (`a[b]`) gây cấp phát cấu trúc lớn.
- Prototype pollution hoặc mass assignment trong framework không được quản lý.

### Policy ví dụ

```text
maxFormBytes = 64 KiB
maxParameters = 100
maxParameterNameLength = 128 chars
maxParameterValueLength = 4096 chars
duplicateKeyPolicy = REJECT_WHEN_NOT_ALLOWED
```

Đừng chỉ dùng body-size limit: 100.000 tham số cực ngắn vẫn có thể làm parser tốn tài nguyên.

## 32. Multipart/form-data và số lượng parts

Một file upload có dạng:

```http
POST /attachments HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=EXAMPLE

--EXAMPLE
Content-Disposition: form-data; name="file"; filename="lesson.pdf"
Content-Type: application/pdf

...content...
--EXAMPLE--
```

### Giới hạn cần tách riêng

- Tổng body bytes.
- Số parts.
- Số file parts.
- Kích thước mỗi file.
- Kích thước header của từng part.
- Độ dài filename.
- Tổng metadata bytes.
- Tổng disk temp bytes.
- File types/extension/content sniff theo policy.
- Thời gian upload.
- Concurrent uploads theo user/tenant.
- Tổng quota lưu trữ.

### Không tin `filename`

Filename là dữ liệu client gửi. Nó có thể chứa đường dẫn, dấu phân cách hoặc control characters. Không ghép trực tiếp filename với filesystem path để tạo đường dẫn lưu tệp.

### Cleanup

Khi request bị cắt hoặc vượt giới hạn:

- Đóng streams.
- Xóa/từ chối temporary files theo policy.
- Không công bố tài nguyên chưa hoàn tất.
- Ghi trạng thái upload thất bại.
- Không lặp vô hạn upload theo retry middleware.

## 33. Upload streaming và memory usage

**Streaming** giúp không cần giữ toàn bộ upload trong RAM.

Một pipeline:

```text
InputStream từ HTTP parser
  -> bounded reader / bytes counter
  -> file type/content checks
  -> temporary storage có quota
  -> finalize atomically
```

### Vì sao vẫn cần total bytes limit?

Streaming chỉ thay đổi **cách tiêu thụ tài nguyên theo thời gian**, không làm dữ liệu vô hạn trở nên an toàn. Một client có thể stream hàng terabyte nếu server không giới hạn.

### Vì sao cần temp disk quota?

Nếu 100 clients mỗi người được upload 100 MiB, tổng dữ liệu tạm có thể lên tới khoảng 10 GiB trước khi finalize. Per-request limit không bảo vệ tổng capacity.

### Thiết kế tối thiểu

- Per-file/per-request limit.
- Per-user/tenant quota.
- Concurrent upload limit.
- Total temp storage budget.
- Cancellation/timeout.
- Atomic commit và cleanup.
- Scan/quarantine nếu áp dụng.
- Idempotency hoặc upload session ID cho resumable upload.

## 34. Slowloris và slow body: thời gian cũng là giới hạn

Một client có thể gửi:

```text
Header byte 1...
(chờ rất lâu)
Header byte 2...
(chờ rất lâu)
...
```

và giữ connection/worker mà không hoàn thành HTTP message.

### Các kiểu giới hạn

| Cơ chế | Mục đích |
| --- | --- |
| Header read timeout | Không chờ headers mãi |
| Body read timeout | Không chờ body vô hạn |
| Overall request deadline | Giới hạn tổng thời gian request |
| Minimum effective data rate | Giảm rủi ro client gửi cực chậm |
| Idle timeout | Đóng connection không hoạt động |
| Max concurrent connections | Không cạn socket |
| Max in-flight requests | Không cạn worker |
| Bounded buffering | Không cạn memory |
| Rate limiting / admission | Hạn chế lượng request theo nguồn |

### Không cấu hình quá khắt khe

Client dùng mạng di động chậm hoặc upload tệp lớn có thể cần deadline khác với JSON 4 KiB. Thiết kế timeout theo endpoint, body size và SLA hợp lệ; không dùng một ngưỡng tùy tiện làm từ chối người dùng thật.

## 35. Backpressure, flow control và queue

HTTP/2/3 có flow-control mechanisms ở transport/stream layer; ứng dụng vẫn phải quản trị **khả năng tiêu thụ**.

Nếu downstream chậm:

- Không đọc và buffer body vô hạn.
- Áp backpressure khi framework hỗ trợ.
- Giới hạn concurrent streams/requests theo capacity.
- Dùng bounded queue.
- Từ chối sớm khi vượt capacity.
- Hủy nguồn streaming sau deadline nếu phù hợp.
- Không tự retry request gây quá tải.

### Concurrency × size

Nếu max body là 10 MiB, có 500 requests đồng thời và mỗi request được buffer đầy đủ:

```text
500 × 10 MiB = 5000 MiB ≈ 4.88 GiB
```

Chỉ một per-request limit không kiểm soát tổng memory. Cần kết hợp **streaming, concurrency, global budgets và temp disk quota**.

## 36. Status code cho input validation

| Status | Dùng khi nào | Ví dụ |
| --- | --- | --- |
| `400 Bad Request` | Message/request syntax hoặc input không thể parse | JSON malformed, framing sai |
| `408 Request Timeout` | Server không nhận request hoàn chỉnh đúng hạn | Header/body quá chậm |
| `411 Length Required` | Server cần xác định length theo contract và từ chối thiếu length | Endpoint/server yêu cầu biết độ dài trước |
| `413 Content Too Large` | Request content lớn hơn mức cho phép | Upload 20 MiB, limit 10 MiB |
| `414 URI Too Long` | Request target/URI quá dài | Query cực dài |
| `415 Unsupported Media Type` | Media type hoặc content coding không hỗ trợ | Gửi XML tới JSON-only endpoint |
| `417 Expectation Failed` | Không đáp ứng expectation hợp lệ nhận được | Header Expect không được hỗ trợ |
| `422 Unprocessable Content` | Cú pháp/loại nội dung đúng nhưng không xử lý được theo semantics | Field nghiệp vụ sai theo contract |
| `429 Too Many Requests` | Rate limiting/quota | Quá nhiều calls trong một cửa sổ |
| `431 Request Header Fields Too Large` | Header fields quá lớn | Cookie 100 KiB |
| `405 Method Not Allowed` | Method biết nhưng không được hỗ trợ ở resource | PUT tới GET-only route |
| `501 Not Implemented` | Server không hỗ trợ chức năng/method theo ngữ nghĩa | Method chưa được hỗ trợ ở server |

### Ví dụ lỗi gọn, không lộ input

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Content Too Large","status":413}
```

Không phản chiếu raw URL, token, body hay header framing sai vào response.

## 37. Khi parser từ chối trước application

Một HTTP server stack có thể phát hiện lỗi start-line, header hoặc framing **trước khi gọi vào controller/handler**.

### Hệ quả

- Không phải mọi lỗi đều đi qua `@ControllerAdvice` hoặc exception mapper của ứng dụng.
- Response code/body có thể do reverse proxy/container tạo.
- Một số lỗi nặng có thể chỉ đóng kết nối hoặc stream reset.
- Thời điểm lỗi quyết định có thể trả HTTP response hợp lệ hay không.
- Cần kiểm tra logs và metrics ở edge/server container.

### Sai lầm

```text
Controller có @RequestBody validation
=> đã chặn mọi malformed HTTP request.
```

Controller chỉ thấy request **sau khi tầng HTTP parser đã chấp nhận đủ phần cần thiết**. Vì vậy phải có giới hạn tại connector/reverse proxy chứ không chỉ trong application code.

## 38. Chọn ranh giới giới hạn trên toàn hệ thống

Một policy minh họa:

```text
Edge:
  request-line/target limit
  header limit
  body bytes limit
  header/body timeouts
  connection/concurrency limits

Gateway:
  route-specific max body
  content coding restrictions
  auth/rate limits
  safe forwarding/normalization

Application:
  streaming max bytes
  JSON/multipart parser constraints
  schema/business validation
  per-tenant quotas

Storage:
  temp disk quotas
  max objects / retention
  atomic finalize / cleanup
```

### Nếu giới hạn giữa các tầng khác nhau?

Ví dụ edge 2 MiB, application 10 MiB: app có thể phục vụ upload 10 MiB khi gọi trực tiếp, nhưng client qua edge không thể. Đó có thể là lỗi hợp đồng API hoặc một chính sách có chủ ý.

### Cần xác định

- Điểm vào nào được public?
- Có đường bypass gateway không?
- Ai chịu trách nhiệm báo lỗi?
- Giới hạn nào là hard limit?
- Có trường hợp endpoint cần kích thước riêng?
- Parser versions có nhất quán?
- Có kiểm thử HTTP/2 → HTTP/1.1 downgrade không?

## 39. NGINX: cấu hình minh họa tại reverse proxy

Ví dụ NGINX dùng cho một HTTPS API (chưa áp dụng trực tiếp vào hệ thống thật):

```nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /secure/certs/api-fullchain.pem;
    ssl_certificate_key /secure/keys/api-private-key.pem;

    # Giới hạn request content/body tại edge.
    client_max_body_size 1m;

    # Giới hạn bộ đệm header; không phải giới hạn
    # mọi HTTP/2/3 header theo cùng cơ chế ở mọi phiên bản.
    large_client_header_buffers 4 8k;

    client_header_timeout 10s;
    client_body_timeout 15s;

    location /api/ {
        # Buffering có chi phí temp memory/disk;
        # phải có quota và cấu hình storage phù hợp.
        proxy_request_buffering on;
        proxy_pass http://127.0.0.1:8080;
    }
}
```

### Giải thích cẩn trọng

- `client_max_body_size` giúp trả lỗi body lớn ở tầng proxy.
- `large_client_header_buffers` ảnh hưởng cách nhận request line/header ở một số ngữ cảnh; chi tiết phụ thuộc version/protocol.
- `client_header_timeout`/`client_body_timeout` là các timeout của NGINX với ngữ nghĩa cụ thể; **không tự tương đương overall deadline cho toàn request**.
- `proxy_request_buffering on` có thể buffer body trước khi forward; cần tính temp disk và latency.
- `proxy_pass http://127.0.0.1:8080` chỉ minh họa một hop loopback; với mạng thực phải cân nhắc TLS/mTLS theo threat model.
- Cần kiểm tra tài liệu version NGINX và settings khác trên deployment thực tế.

**Không xem vài directive trên là cấu hình chống mọi loại HTTP request smuggling.** Cần cập nhật NGINX, origin parser, protocol translation và kiểm thử end-to-end.

## 40. Java `HttpServer`: đọc body có giới hạn trước khi xử lý

Ví dụ Java 11+ sử dụng `com.sun.net.httpserver.HttpServer`, **chỉ để minh họa endpoint local**. Đây không phải HTTP server stack production đầy đủ. Mẫu thực thi:

- Body limit 64 KiB.
- Kiểm tra `Content-Type` theo endpoint.
- Nếu `Content-Length` hợp lệ lớn hơn limit thì từ chối sớm.
- Với stream không biết trước độ dài, đếm bytes thực và dừng khi vượt.
- Không dùng `readAllBytes()` trước khi kiểm tra.
- Không dump body, query hay token vào log.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Locale;

public final class BoundedJsonEndpoint {
    private static final int MAX_BYTES = 64 * 1024;

    static byte[] readBounded(InputStream stream, int limit)
            throws IOException, BodyTooLarge {
        ByteArrayOutputStream result =
            new ByteArrayOutputStream(Math.min(limit, 8192));
        byte[] buffer = new byte[8192];
        int total = 0;

        while (true) {
            // Đọc không nhiều hơn 1 byte vượt giới hạn;
            // phát hiện vượt mà không buffer toàn body.
            int remainingWithSentinel = limit - total + 1;
            int n = stream.read(
                buffer, 0,
                Math.min(buffer.length, remainingWithSentinel));
            if (n == -1) break;
            if (n == 0) continue;

            total += n;
            if (total > limit) throw new BodyTooLarge();
            result.write(buffer, 0, n);
        }
        return result.toByteArray();
    }

    static class BodyTooLarge extends Exception {}

    static void send(HttpExchange exchange, int status, String json)
            throws IOException {
        byte[] payload = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
            "Content-Type", "application/problem+json; charset=utf-8");
        exchange.getResponseHeaders().set(
            "Cache-Control", "no-store");
        exchange.sendResponseHeaders(status, payload.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(payload);
        }
    }

    static void handle(HttpExchange exchange) throws IOException {
        int status = 400;
        String response = "{\"title\":\"Bad Request\",\"status\":400}";

        try {
            if (!"POST".equals(exchange.getRequestMethod())) {
                status = 405;
                exchange.getResponseHeaders()
                    .set("Allow", "POST");
                response = "{\"title\":\"Method Not Allowed\","
                    + "\"status\":405}";
                return;
            }

            String contentType = exchange.getRequestHeaders()
                .getFirst("Content-Type");
            // Ví dụ đơn giản: chỉ JSON không tham số hoặc
            // application/json; charset=utf-8.
            String normalized = contentType == null ? ""
                : contentType.toLowerCase(Locale.ROOT)
                    .replace(" ", "");
            if (!normalized.equals("application/json")
                    && !normalized.equals(
                        "application/json;charset=utf-8")) {
                status = 415;
                response = "{\"title\":\"Unsupported Media Type\","
                    + "\"status\":415}";
                return;
            }

            List<String> lengths = exchange.getRequestHeaders()
                .get("Content-Length");
            if (lengths != null && lengths.size() == 1) {
                try {
                    long length = Long.parseLong(lengths.get(0));
                    if (length < 0) {
                        status = 400;
                        return;
                    }
                    if (length > MAX_BYTES) {
                        status = 413;
                        response = "{\"title\":\"Content Too Large\","
                            + "\"status\":413}";
                        return;
                    }
                } catch (NumberFormatException ex) {
                    status = 400;
                    return;
                }
            }

            byte[] raw = readBounded(
                exchange.getRequestBody(), MAX_BYTES);

            // Parser JSON + schema validation bắt buộc làm tiếp.
            // Java SE không cung cấp parser JSON tổng quát sẵn.
            // Tuyệt đối không coi "raw.length <= MAX_BYTES"
            // là bằng chứng JSON hợp lệ hay được phép.
            if (raw.length == 0) {
                status = 400;
                response = "{\"title\":\"Empty JSON body\","
                    + "\"status\":400}";
                return;
            }

            status = 202;
            response = "{\"status\":202,\"title\":\"Accepted for"
                + " demo validation\"}";
        } catch (BodyTooLarge ex) {
            status = 413;
            response = "{\"title\":\"Content Too Large\","
                + "\"status\":413}";
        } finally {
            // Khi reject sớm, unread bytes có thể còn trên wire.
            // Demo đóng exchange; production HTTP stack cần
            // xử lý drain/close/stream reset đúng protocol.
            try {
                send(exchange, status, response);
            } finally {
                exchange.close();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8080), 0);
        server.createContext("/assignments", BoundedJsonEndpoint::handle);
        server.start();

        System.out.println("Local HTTP test endpoint on 127.0.0.1:8080");
    }
}
```

### Vì sao đây chưa phải server production?

1. `HttpServer` phù hợp cho ví dụ, không thay một connector HTTP được harden/quan sát đầy đủ.
2. Code **không** parse JSON và không validate schema: `202` ở đây **chỉ có nghĩa demo đã nhận bytes theo giới hạn**, không phải thao tác nghiệp vụ đã hoàn tất.
3. Kiểm tra `Content-Type` ở đây cố tình đơn giản; parser media type production cần xử lý parameters/quoted values đúng chuẩn.
4. HTTP parser bên dưới chịu trách nhiệm framing và reject malformed start-line/header. Handler không nhìn thấy mọi raw framing lỗi.
5. Body limit không bao phủ compressed decoding, JSON depth, total concurrency hoặc per-tenant quota.
6. Việc từ chối sớm và chưa tiêu thụ hết body cần HTTP server implementation xử lý kết nối đúng để không phá stream kế tiếp.
7. Không có authentication/authorization, TLS hay storage; **không public endpoint này lên Internet**.
8. Response `202` chỉ minh họa luồng, không nên được dùng để báo job thật được queue nếu chưa ghi bền vững.
9. Lấy `Content-Length` ở application chỉ là kiểm tra bổ sung, **không thay** validation của HTTP parser ở server.
10. Test với chunked và với multiple connection requests để xác minh behavior của server stack đang dùng.

## 41. Cải thiện ví dụ Java: chỉ parser JSON có giới hạn mới chấp nhận JSON

Trong ứng dụng thực, sau khi đọc bounded bytes cần dùng JSON parser được duy trì, có cấu hình giới hạn cấu trúc.

### Ví dụ ý tưởng với Jackson 2.15+ (thư viện bên ngoài Java SE)

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class BoundedJsonParser {
    private static final JsonFactory FACTORY =
        JsonFactory.builder()
            .streamReadConstraints(
                StreamReadConstraints.builder()
                    .maxNestingDepth(32)
                    .maxStringLength(16384)
                    .maxNumberLength(128)
                    .build())
            .build();

    private static final ObjectMapper MAPPER =
        new ObjectMapper(FACTORY);

    public static JsonNode parse(byte[] bytes) throws Exception {
        // bytes đã phải được giới hạn theo max body bytes
        // trước khi gọi hàm này.
        return MAPPER.readTree(bytes);
    }
}
```

### Cần thêm schema validation

```text
document must be a JSON object
title: required string, 1..200 characters
courseId: required opaque identifier
items: array, maximum 100
unknown fields: reject unless explicitly allowed
duplicate keys: reject by configured policy
```

Mẫu Jackson là **minh họa API**; tính sẵn có, behavior về duplicate key và ràng buộc cấu trúc phụ thuộc version/config của thư viện. Không xem max depth/string/number tự giới hạn **số phần tử array hoặc số fields**; cần kiểm tra theo schema/streaming.

### Không parse lại bytes nhiều lần

Nếu gateway/app dùng các parser khác nhau, hãy cố gắng duy trì **một canonical parse và validation** cho lớp nghiệp vụ, tránh raw payload bị diễn giải lại theo những quy tắc mâu thuẫn.

## 42. Java client: `BodyPublisher` và kích thước thực

Java `HttpClient` có thể gửi:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class SizedClientRequest {
    public static void main(String[] args) throws Exception {
        String json = "{\"title\":\"Bài học\"}";
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);

        if (bytes.length > 64 * 1024) {
            throw new IllegalArgumentException("Body too large");
        }

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example.test/assignments"))
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofByteArray(bytes))
            .build();

        HttpClient client = HttpClient.newHttpClient();

        // Demo chỉ tạo request; không gọi network trong bài.
        System.out.println("Prepared " + request.method()
            + " with " + bytes.length + " body bytes");
    }
}
```

### Lưu ý

- Đoạn code tránh dùng `String.length()` làm body byte count.
- `BodyPublishers.ofByteArray` có một bản body cố định trong RAM; phù hợp dữ liệu nhỏ, không cho upload lớn.
- Các publisher stream/file cần được giới hạn theo file size/content reading thực tế.
- Client-side limit giúp UX và giảm traffic, **không thay server-side enforcement**.
- Body có thể thay đổi giữa các attempts nếu nguồn stream không replayable; retry cần xem idempotency và streaming semantics.

## 43. Lỗi body nén: thứ tự kiểm tra quan trọng

Một chuỗi xử lý hợp lý:

```text
1. Parse HTTP message/framing hợp lệ.
2. Giới hạn encoded content bytes.
3. Chọn content coding được endpoint hỗ trợ.
4. Giải mã streaming với output byte limit.
5. Xác định media type / charset đúng.
6. Parse representation với depth/string/field/count limits.
7. Validate schema và business constraints.
8. Authorization/quota đã được kiểm tra đúng thời điểm.
9. Chỉ commit sau khi đủ điều kiện an toàn.
```

### Tại sao authorization có thể cần sớm hơn parse?

Trong một số workflow, ngay sau khi parse headers/cookie an toàn, server có thể xác thực và từ chối client không có quyền **trước khi đọc/upload body rất lớn**. Nhưng không được xử lý business side effect trước khi input hoàn chỉnh và validated, trừ workflow streaming có transaction rõ ràng.

### Không mù quáng giải nén “mọi thứ”

Nếu một endpoint không hỗ trợ gzip request content, trả lỗi phù hợp thay vì tự đoán định dạng. Content coding có thể được khai trong `Content-Encoding`; server phải áp chính sách nhất quán.

## 44. Tiêu chí xác định giới hạn phù hợp

Một cách thiết kế:

1. Thu thập kích thước request hợp lệ theo route và client thực.
2. Chọn ngưỡng chấp nhận có **headroom hợp lý**.
3. Đánh giá khả năng memory/CPU/disk/concurrency của các hop.
4. Đặt các hard limits tránh unbounded allocation.
5. Đặt parser-specific limits theo data schema.
6. Dự đoán worst-case concurrency/fan-out và response/error overhead.
7. Định nghĩa status và error body nhất quán.
8. Kiểm tra legitimate edge cases: Unicode, upload chậm, gzip, mobile.
9. Load/fault-injection trên môi trường được phép.
10. Theo dõi số request bị từ chối và hiệu ứng tới UX/security.

### Không lấy ngưỡng từ “một con số phổ biến” rồi áp mọi route

Một email ngắn và một video 1 GiB có semantics khác. Upload lớn có thể cần **resumable upload protocol** hoặc object storage workflow riêng, không phải tăng global max body trên toàn gateway.

## 45. Observability mà không nhân bản dữ liệu độc hại

Khi request bị từ chối, ghi tối thiểu:

| Trường telemetry | Lý do |
| --- | --- |
| Route template | Biết endpoint nào chịu lỗi |
| Protocol version | Phân biệt HTTP/1.1 và HTTP/2/3 |
| Error category | `URI_TOO_LONG`, `HEADER_TOO_LARGE`... |
| HTTP status / stream reset | Thấy quyết định parser |
| Size bucket | Không log raw body/header |
| Stage | Edge, gateway, app, parser |
| Request/trace ID an toàn | Correlation |
| Client tenant/class đã xác thực | Phân tích abuse nếu được phép |
| Duration bucket | Phát hiện slow clients |
| Bytes received before reject | Kiểm chứng enforcement |
| Connection closure reason | Kiểm tra parser desync handling |

### Không log raw request

Một request malformed có thể chứa:

- Token và cookie.
- Control characters để log injection.
- URL query có PII.
- Huge header values.
- Dữ liệu binary.

Ghi **mã lỗi và kích thước/metadata đã chuẩn hóa** thay vì dump toàn bộ bytes vào log.

### Metrics gợi ý

```text
http_rejected_requests_total{reason,route,protocol}
http_request_body_bytes_bucket{route}
http_header_limit_exceeded_total{route}
http_parser_framing_error_total{edge}
http_slow_body_timeout_total{route}
http_decompression_limit_exceeded_total{route}
http_upload_temp_disk_bytes
http_inflight_requests
```

Không đưa raw URL/query/user ID làm metric label tùy tiện vì cardinality và rủi ro riêng tư.

## 46. Thực hành với `curl`: request body vượt ngưỡng

Chỉ dùng endpoint test `http://127.0.0.1:8080/assignments` hoặc môi trường được cho phép.

### 46.1. Body nhỏ hợp lệ về kích thước

```bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  --data '{"title":"Demo"}' \
  http://127.0.0.1:8080/assignments
```

Với server Java demo ở mục 40, request có thể trả `202` vì chỉ kiểm byte và media type, **chưa parse JSON/commit dữ liệu**.

### 46.2. Sai Content-Type

```bash
curl -i \
  -X POST \
  -H 'Content-Type: text/plain' \
  --data 'not JSON' \
  http://127.0.0.1:8080/assignments
```

Dự kiến demo trả `415`.

### 46.3. Một file lớn hơn 64 KiB

Tạo một file test bằng công cụ phù hợp trên máy test, sau đó:

```bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  --data-binary @oversized-test.json \
  http://127.0.0.1:8080/assignments
```

Dự kiến endpoint demo từ chối `413` nếu content vượt 64 KiB. Không truyền dữ liệu khách hàng thật.

### 46.4. Không tự đặt `Content-Length` mâu thuẫn

Không dùng `curl -H 'Content-Length: ...'` để cố tạo request framing sai với body khác độ dài khi thử hệ thống ngoài phạm vi được phép. Kiểm tra framing sâu bằng **fixture/test harness có kiểm soát** trên môi trường sở hữu và parser-aware test tooling, thay vì tự gửi byte mơ hồ tới production.

### 46.5. Phân biệt TCP/TLS lỗi với response HTTP

Nếu kết nối bị đóng trước response hoặc bị parser từ chối ở gateway, curl có thể hiển thị **network error** thay vì `400`/`413`. Điều đó cần được ghi là một quan sát riêng, không tự suy handler đã chạy.

## 47. Fault injection: kiểm thử bảo mật parser nhất quán

Một ma trận thử nghiệm có thể kiểm tra từng ranh giới:

### Kịch bản A — Framing ambiguous trong HTTP/1.1

- Gửi một fixture malformed qua gateway test.
- Gateway phải từ chối hoặc xử lý theo protocol nhất quán, **không forward thông điệp mơ hồ**.
- Origin không nhìn thấy một “request thứ hai” ngoài dự kiến.
- Connection không bị reuse khi state framing bất định.
- Không ghi raw fixture vào log.

### Kịch bản B — Body stream không báo độ dài

- Dùng chunked hoặc streaming theo giao thức phù hợp.
- Body vượt limit khi tổng bytes tăng.
- Không chỉ dựa `Content-Length`.
- Bảo đảm `413` hoặc stream/connection termination đúng, cleanup đầy đủ.

### Kịch bản C — Header compression và translation

- HTTP/2/3 header section có kích thước decoded lớn.
- Proxy từ chối theo budget sau giải mã.
- Không dùng compressed wire bytes làm giới hạn duy nhất.
- Dịch sang origin HTTP/1.1 không tạo prohibited/duplicate framing.

### Kịch bản D — Body nén có expansion lớn

- Compressed bytes nhỏ, decompressed bytes vượt limit.
- Pipeline dừng sớm mà không materialize output toàn bộ.
- Không commit dữ liệu chưa validated.

### Kịch bản E — Slow uploads

- Nhiều kết nối gửi rất chậm trong môi trường test.
- Server giới hạn timeout/concurrency.
- Một nhóm client không chiếm hết worker.
- Legitimate upload trong SLA vẫn hoạt động.

**Không chạy fault injection trên hệ thống không thuộc quyền kiểm thử.**

## 48. Ma trận 45 tình huống kiểm thử

| Ca | Input hoặc cấu hình | Kết quả mong đợi |
| --- | --- | --- |
| T1 | GET bình thường | Parser nhận đúng method/path |
| T2 | Request target vượt ngưỡng | `414` hoặc kết quả parser tương đương |
| T3 | URI percent encoding lỗi | Từ chối hoặc xử lý theo policy nhất quán |
| T4 | Encoded slash trong route protected | Proxy/origin đồng nhất cách nhìn |
| T5 | Query key trùng | Có policy rõ, không parser differential |
| T6 | Header name sai cú pháp | Reject trước handler |
| T7 | Header value có CRLF bất hợp lệ | Reject, không header injection |
| T8 | Obsolete line folding trong request | Reject/handle theo protocol, không mâu thuẫn |
| T9 | Một header quá lớn | `431` hoặc parser rejection phù hợp |
| T10 | Nhiều headers nhỏ vượt tổng | Reject khi vượt budget |
| T11 | Header count vượt giới hạn | Reject |
| T12 | Content-Length đúng cho UTF-8 | Đọc đủ octets |
| T13 | Content-Length âm | Reject |
| T14 | Content-Length không phải số | Reject |
| T15 | Content-Length quá lớn tràn số | Reject an toàn |
| T16 | Nhiều Content-Length khác nhau | Reject ambiguous framing |
| T17 | Transfer-Encoding và Content-Length đồng thời | Reject tại security boundary |
| T18 | Chunked body hợp lệ | Tổng decoded transfer bytes được đếm |
| T19 | Chunk size sai | Reject parser |
| T20 | Chunked body chưa kết thúc | Không commit content như hoàn chỉnh |
| T21 | Content-Length nhỏ hơn bytes thực | Không hiểu nhầm bytes dư là request hợp lệ |
| T22 | Content-Length lớn hơn bytes thực | Timeout/error; không commit |
| T23 | Expect 100-continue với size quá lớn | Có thể từ chối sớm |
| T24 | Content body vượt limit | `413` hoặc stream termination đúng |
| T25 | Chunked body vượt limit | Enforcement theo bytes thực |
| T26 | HTTP/2 có Transfer-Encoding | Reject prohibited field |
| T27 | HTTP/2 pseudo-header sai | Reject malformed message |
| T28 | HTTP/2 uppercase field name | Reject theo protocol |
| T29 | HTTP/2 content-length mismatch | Reject malformed message |
| T30 | HTTP/3 QPACK decoded headers lớn | Giới hạn sau giải mã |
| T31 | JSON malformed | `400` |
| T32 | JSON đúng cú pháp nhưng schema sai | `400`/`422` theo contract |
| T33 | JSON depth quá cao | Bounded parser reject |
| T34 | JSON string/number quá lớn | Bounded parser reject |
| T35 | JSON duplicate keys | Policy chống ambiguous semantics |
| T36 | Gzip nhỏ nhưng giải nén quá ngưỡng | Chặn theo uncompressed limit |
| T37 | Unsupported Content-Encoding | `415` hoặc contract error |
| T38 | Unsupported Content-Type | `415` |
| T39 | Multipart quá nhiều parts | Reject và cleanup |
| T40 | File quá lớn hoặc quá nhiều files | Reject và cleanup temp |
| T41 | Slow header/body | Timeout/resource limits bảo vệ |
| T42 | Rất nhiều concurrent uploads | Admission/quota chặn overload |
| T43 | Body malformed, parser từ chối trước controller | Gateway/container có telemetry |
| T44 | Handler reject trước khi đọc hết body | Không reuse unsafe connection |
| T45 | Request lỗi có Authorization/PII | Logs/errors không lộ raw values |

### Các assert mô tả

```text
rejectsAmbiguousHttp11Framing()
neverForwardsConflictingLengthAndTransferCoding()
countsActualReceivedBodyBytes()
rejectsOversizedDecodedContent()
enforcesHeaderCountAndDecodedSectionSize()
rejectsMalformedHeaderControlCharacters()
doesNotCommitTruncatedUploads()
limitsJsonDepthStringsFieldsAndElements()
doesNotLogRawMalformedRequests()
doesNotReuseDesynchronizedConnections()
returnsConsistentErrorsAcrossGatewayAndOrigin()
```

Đây là **tên gợi ý kiểm thử**, không phải API được cung cấp sẵn.

## 49. Các hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Chỉ đặt `Content-Length` limit là đủ.” | Chunked/streaming có thể không có length; phải đếm bytes |
| “Content-Length đếm số ký tự Java.” | Đếm octets/bytes của content |
| “Body nhỏ nghĩa request nhỏ.” | URI/header có thể rất lớn |
| “Giới hạn body 1 MiB ngăn mọi DoS.” | Còn concurrency, depth, header, CPU, time |
| “HTTP/2 cũng dùng chunked như HTTP/1.1.” | HTTP/2/3 có DATA frames/streams riêng |
| “Header đã nén nhỏ nên giải nén chắc nhỏ.” | HPACK/QPACK có expansion và chi phí |
| “Hai Content-Length khác nhau cứ lấy cái đầu.” | Framing mâu thuẫn cần reject |
| “TE và CL cùng có không vấn đề.” | Rủi ro parser differential/smuggling |
| “Gateway và origin có thể parse tùy ý miễn đều trả 200.” | Phải thống nhất framing/identity |
| “Parser lỗi có thể bỏ qua rồi tiếp tục reuse connection.” | Có thể gây desynchronization |
| “Header có CRLF là một value bình thường.” | Có thể gây injection/response splitting |
| “JSON parse được là ứng dụng an toàn.” | Còn schema, auth, size, depth, business rules |
| “Valid JSON không bao giờ có key trùng.” | Cú pháp có thể chứa key trùng, semantics parser khác |
| “Chỉ cần giới hạn compressed bytes.” | Nội dung sau giải nén có thể rất lớn |
| “Stream upload là không cần limit.” | Vẫn tiêu disk/network/time |
| “multipart filename là đường dẫn đáng tin.” | Là input client, cần sanitize/store ID riêng |
| “HSTS/HTTPS sẽ chặn payload malformed.” | TLS chỉ bảo vệ transport, không validate HTTP |
| “`100 Continue` là server đã chấp nhận file.” | Chỉ là tín hiệu tiếp tục gửi body |
| “`413` dùng cho mọi lỗi input.” | `400`/`414`/`415`/`431` có nghĩa riêng |
| “`422` nghĩa JSON bị sai cú pháp.” | `422` thường cho content hiểu cú pháp nhưng không xử lý semantic |
| “`429` là lỗi request quá lớn.” | `429` là rate limiting |
| “Controller validation bắt mọi lỗi HTTP.” | Parser có thể reject trước handler |
| “Logger nên in request raw khi parser lỗi.” | Raw có thể chứa credential/control bytes |
| “Header limit ở proxy bảo đảm JSON parser không OOM.” | Cần limit ở từng lớp |
| “Retry sau 413 sẽ làm body nhỏ hơn.” | Cùng body quá lớn cần sửa request, không retry mù |
| “Sửa parser bằng regex nhanh hơn cập nhật server.” | Tự parse raw HTTP là rủi ro lớn |
| “Status code luôn trả được khi socket lỗi.” | Có thể chỉ đóng connection/stream reset |
| “Một global limit phù hợp mọi API.” | Route upload khác JSON nhỏ |
| “Chỉ giới hạn từng request là đủ.” | Tổng tải = concurrency × per-request cost |
| “Request smuggling chỉ xảy ra với URL xấu.” | Lỗi quan trọng ở message framing/parser differential |

## 50. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Vì sao giới hạn body không thay thế giới hạn request target và headers?

**Câu 2.** `Content-Length` đo bằng bytes hay ký tự Java?

**Câu 3.** Vì sao `String.length()` không nên dùng để tự tính `Content-Length` UTF-8?

**Câu 4.** Nêu ba kiểu framing/body cần kiểm tra khi nhận HTTP/1.1.

**Câu 5.** Một request có cả `Content-Length` và `Transfer-Encoding: chunked`. Tại sao rủi ro?

**Câu 6.** Request smuggling khác với JSON validation error như thế nào?

**Câu 7.** Vì sao duplicate `Content-Length` khác nhau phải bị từ chối?

**Câu 8.** `414`, `431` và `413` khác nhau ở vùng dữ liệu nào?

**Câu 9.** `400` và `422` thường phân biệt cú pháp với ngữ nghĩa ra sao?

**Câu 10.** `415` có thể liên quan ngoài MIME type còn điều gì?

**Câu 11.** Chunked request không có `Content-Length` thì giới hạn body thế nào?

**Câu 12.** `Expect: 100-continue` có bảo đảm server đã chấp nhận toàn bộ upload không?

**Câu 13.** HTTP/2 sử dụng `Transfer-Encoding: chunked` như HTTP/1.1 không?

**Câu 14.** Vì sao limit compressed header bytes không đủ với HTTP/2/3?

**Câu 15.** Tại sao parser/gateway HTTP/2 → HTTP/1.1 cần thận trọng?

**Câu 16.** Một body gzip 80 KiB giải nén thành 200 MiB: server nên giới hạn ở những lớp nào?

**Câu 17.** JSON đúng cú pháp có thể gây DoS bằng những dạng dữ liệu nào?

**Câu 18.** Vì sao duplicate JSON keys có thể gây bypass validation giữa hai parser?

**Câu 19.** Giải thích vì sao UTF-8 decoding phải đi sau framing bytes.

**Câu 20.** Với multipart upload, kể ít nhất sáu giới hạn cần áp.

**Câu 21.** Streaming upload có loại bỏ nhu cầu temp disk quota và concurrency limit không?

**Câu 22.** Slowloris khai thác tài nguyên bằng cách nào?

**Câu 23.** Nếu client đóng kết nối khi mới gửi nửa body, server nên làm gì với dữ liệu đã lưu tạm?

**Câu 24.** Nếu API nhận `Content-Type: text/plain` cho endpoint JSON-only, response nào thường phù hợp?

**Câu 25.** Nếu server không thể xác định framing an toàn, có nên reuse connection không?

**Câu 26.** Vì sao application handler không thể bắt mọi malformed start-line/header?

**Câu 27.** Khi log request bị từ chối, nên ghi những trường nào mà tránh raw payload?

**Câu 28.** Edge giới hạn 1 MiB nhưng app cho 10 MiB: hệ quả gì cho client đi qua edge?

**Câu 29.** Một lỗi `413` với giới hạn cố định có nên tự retry cùng body ngay không?

**Câu 30.** Nêu năm tầng bảo vệ để một API JSON public không bị một request lớn làm cạn tài nguyên.

### Gợi ý trả lời

1. Vì URI/header có thể cực lớn ngay cả body bằng 0; các vùng dùng tài nguyên parser khác.
2. **Octets/bytes**, không phải số ký tự.
3. Java `String.length()` đếm UTF-16 code units, khác UTF-8 byte count.
4. Có thể gồm body xác định bằng Content-Length, chunked transfer coding và các trường hợp framing theo connection/message rules; cần hiểu trạng thái body đầy đủ.
5. Các hop có thể hiểu length khác nhau, tạo request desynchronization; policy phòng thủ reject.
6. Request smuggling xảy ra ở ranh giới HTTP messages giữa parsers; JSON validation là nội dung representation sau framing.
7. Vì không có body length nhất quán; không chọn tùy tiện giá trị đầu/cuối.
8. `414` URI/request target; `431` headers; `413` content/body.
9. `400` thường dùng khi không parse đúng; `422` khi cú pháp/media type hiểu được nhưng nội dung không xử lý được theo contract.
10. Content coding như gzip không được endpoint hỗ trợ.
11. Đếm bytes thực streaming và dừng khi vượt ngưỡng.
12. Không; server chỉ cho phép tiếp tục gửi, vẫn có thể từ chối sau đó.
13. Không; HTTP/2 có DATA frames và stream framing.
14. Vì HPACK/QPACK có thể khiến header section sau giải nén lớn hơn nhiều.
15. Dễ tạo parser differential nếu chuyển pseudo-headers/framing sai.
16. Giới hạn compressed bytes, decompressed bytes, CPU/time, parser depth/collections và concurrency.
17. Object/array lồng sâu, chuỗi rất dài, nhiều fields/elements, số cực lớn.
18. Gateway có thể chọn first value, app chọn last value, tạo meaning khác nhau.
19. HTTP parser phải xác định đúng ranh giới byte trước khi diễn giải charset và text.
20. Tổng bytes, per-file bytes, part count, file count, header length, filename length, temp storage quota, timeouts.
21. Không; streaming vẫn tiêu disk/CPU/connection và có thể chạy vô hạn nếu thiếu limits.
22. Giữ connection bằng cách gửi header/body rất chậm, chiếm worker/socket.
23. Đánh dấu incomplete, cleanup/rollback hoặc đối soát theo upload contract, không commit tài nguyên hoàn chỉnh.
24. `415 Unsupported Media Type`.
25. Không; cần xử lý từ chối/đóng stream hoặc connection phù hợp protocol.
26. HTTP parser/gateway từ chối trước khi request được giao tới application.
27. Route template, error category/status, stage, size bucket, timing, request ID an toàn; không log token/body.
28. Client qua edge chỉ gửi được ≤ 1 MiB, dù app tự xử lý 10 MiB khi truy cập trực tiếp.
29. Không; phải giảm body hoặc thay workflow phù hợp, không retry mù.
30. Ví dụ edge header/URI limits; body streaming byte limit; JSON depth/string/count limits; concurrency/timeouts; tenant quota; log redaction.

## Ghi nhớ

- **Giới hạn input phải đa chiều:** URI, headers, body, encoded/decoded bytes, JSON structure, multipart parts, time và concurrency.
- **HTTP/1.1 framing là ranh giới bảo mật.** `Content-Length` đếm bytes; chunked dùng transfer coding riêng; không để các hop phân tích ranh giới request khác nhau.
- **Reject framing mơ hồ** như Content-Length mâu thuẫn hoặc Transfer-Encoding đi kèm Content-Length theo chính sách phòng thủ. Cập nhật HTTP parser/proxy và tránh raw forwarding.
- **HTTP/2/3 không dùng chunked HTTP/1.1**; cần kiểm tra pseudo-headers, prohibited fields, stream/data length và header section sau HPACK/QPACK decompression.
- **`400` là lỗi request syntax, `413` content quá lớn, `414` URI quá dài, `431` headers quá lớn, `415` media type/content coding không được hỗ trợ**; chọn code theo nguyên nhân thực.
- **Đừng tin `Content-Type` hay `Content-Length` một cách mù quáng**; đo bytes thực, parse định dạng thật và validate schema.
- **Content-Encoding làm xuất hiện hai lớp kích thước**: dữ liệu nén và dữ liệu đã giải nén. Cần giới hạn cả hai và chi phí CPU/time.
- **Streaming không thay các hard limits**: upload vẫn cần quota disk, count, concurrency, deadline và cleanup.
- **`100 Continue` không phải cam kết chấp nhận toàn bộ body**; server có thể từ chối sớm nếu header đã chỉ ra vấn đề.
- **Đặt giới hạn ở edge, gateway, parser, application và storage**, và kiểm thử consistency khi forward HTTP/1.1 ↔ HTTP/2/3.
- **Không log raw malformed request**; chỉ ghi metadata đã chuẩn hóa, tránh nhân bản secret, PII hoặc log injection.
- **Không retry vô hạn request bị `413`/`414`/`431`** khi dữ liệu vẫn vượt giới hạn cố định.

Khi thiết kế một endpoint HTTP, hãy hỏi theo thứ tự: **“Parser biết chắc message kết thúc ở đâu? Có giới hạn byte/time/concurrency trước khi cấp phát lớn chưa? Format và encoding có được kiểm tra đúng không? Cấu trúc payload có bị chặn các trường hợp cực đoan không? Proxy và application có cùng cách hiểu không?”**. Một hệ thống chỉ an toàn khi tất cả câu hỏi đó đều có câu trả lời được triển khai và kiểm thử.
