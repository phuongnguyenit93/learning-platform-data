# Giới hạn độ dài URL, số trường và kích thước nội dung theo hệ thống

“URL tối đa được bao nhiêu ký tự?”, “Một HTTP request được gửi bao nhiêu header?”, “Body JSON có thể lớn đến đâu?” là những câu hỏi rất thực tế khi tích hợp client và server. Câu trả lời quan trọng nhất là: **HTTP không quy định một mức giới hạn số học chung cho mọi URL, mọi trường HTTP hay mọi request body**. Giới hạn thực tế được quyết định bởi trình duyệt/thư viện client, gateway, CDN, reverse proxy, web server, framework, bộ phân tích dữ liệu và chính sách của ứng dụng.

Một request có thể đúng cú pháp HTTP nhưng vẫn bị từ chối vì vượt khả năng hoặc giới hạn đã cấu hình ở **một chặng bất kỳ**. Lỗi thường được thể hiện bằng **`414 URI Too Long`** (target URI quá dài), **`431 Request Header Fields Too Large`** (các request header fields quá lớn) hoặc **`413 Content Too Large`** (request content vượt mức server muốn hoặc có thể xử lý). Tuy nhiên, một số thành phần có thể trả lỗi khác, đóng kết nối hoặc reset stream trước khi ứng dụng nhận request.

Đây là bài thuộc chương **Yêu cầu HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu module là hiểu toàn bộ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, đồng thời thực hành phân tích cache, redirect, content negotiation và lỗi truyền tải. Bài này đi sâu vào **giới hạn dung lượng và số lượng** để thiết kế API có thể hoạt động ổn định qua nhiều lớp hệ thống.

Sau bài học, bạn có thể:

- Phân biệt giới hạn **request-target/URI**, **số lượng HTTP fields**, **độ lớn từng field/toàn bộ field section** và **request content/body**.
- Giải thích vì sao không có “URL tối đa 2.048 ký tự” hay “body HTTP tối đa 10 MB” như một quy tắc chung của giao thức.
- Phân tích đúng `413`, `414`, `431`, các lỗi framing và tình huống **không nhận được HTTP response**.
- Thiết kế giới hạn theo **byte**, số phần tử, độ sâu dữ liệu, thời gian và bộ nhớ thay vì chỉ theo số ký tự.
- Cấu hình, quan sát và kiểm thử giới hạn giữa client, CDN/proxy, Spring Boot và backend.

## 1. Mô hình: nhiều loại giới hạn trên cùng một request

Xét request upload tài liệu:

```http
POST /v1/documents?folder=reports HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Content-Type: application/pdf
Content-Length: 1048576

[1 MiB dữ liệu PDF, minh họa]
```

Đoạn ví dụ mô tả ý định và phần header; dòng ghi chú trong ngoặc vuông **không phải 1 MiB byte thật**. Nếu được gửi đúng trên wire, `Content-Length: 1048576` phải tương ứng chính xác với byte content thực tế và HTTP/1.1 dùng CRLF để ngăn cách các dòng.

Có ít nhất năm nhóm giới hạn khác nhau:

| Nhóm giới hạn | Phần của request | Ví dụ tình huống | Phản ứng có thể gặp |
|---|---|---|---|
| Độ dài target URI/request-target | Path + query và các thành phần URI liên quan | Bộ lọc tìm kiếm bị nhồi vào query rất dài | `414 URI Too Long` |
| Số lượng HTTP fields | Số trường trong header section | Hàng trăm trường tùy chỉnh hoặc cookie được tách/gộp bởi các tầng | `431`, `400` hoặc từ chối theo triển khai |
| Kích thước HTTP fields | Độ dài một trường hoặc toàn bộ header section | Bearer token lớn, `Cookie` quá dài | `431 Request Header Fields Too Large` |
| Kích thước request content | Số byte body đã nhận/truyền | JSON lớn, ảnh hoặc video upload vượt quota | `413 Content Too Large` |
| Giới hạn xử lý nội dung | Kích thước sau giải nén, số phần multipart, độ sâu JSON, thời gian xử lý | “Zip bomb”, JSON lồng nhau quá sâu, hàng nghìn file part | `413`, `400`, `422` hoặc lỗi theo chính sách |

**Request size** là một cách nói mơ hồ nếu không nêu rõ đang đo **phần nào**, bằng **đơn vị nào**, **tại tầng nào**, và **trước hay sau biến đổi nào**. Một proxy có thể áp giới hạn trên số byte của request-target đã mã hóa, còn ứng dụng có thể áp giới hạn trên số phần tử sau khi JSON đã parse.

```mermaid
flowchart LR
    C[Client / Browser] --> E[CDN / WAF]
    E --> P[Reverse proxy / Ingress]
    P --> S[Web server / Servlet container]
    S --> A[API / Parser / Business logic]
    C -. Giới hạn URL và thư viện .-> C
    E -. URI, fields, body, rate .-> E
    P -. Request line, header, body .-> P
    S -. Header, framing, upload .-> S
    A -. JSON depth, schema, quota .-> A
```

Nếu một request vượt giới hạn ở chặng **CDN**, nó có thể bị từ chối **trước khi** reverse proxy, servlet container hoặc controller Java nhìn thấy. Vì vậy, chỉ tăng cấu hình ở ứng dụng không đảm bảo giải quyết được lỗi.

## 2. Giới hạn độ dài URL và request-target

### 2.1. Đừng nhầm URL đầy đủ với request-target trên wire

Ví dụ URL:

```text
https://api.example.test/v1/products?category=books&page=2#details
└─ scheme/authority ──┘└─ path ────┘└─ query ─────────┘└ fragment
```

Với request HTTP/1.1 gửi trực tiếp tới origin, dạng phổ biến là **origin-form**:

```http
GET /v1/products?category=books&page=2 HTTP/1.1
Host: api.example.test

```

Trong ví dụ:

- Request-line mang **`/v1/products?category=books&page=2`**, không cần lặp lại scheme và authority của URL.
- `Host` cung cấp authority trong HTTP/1.1.
- `#details` là fragment dùng ở phía client và **không được đưa vào request-target**.
- Khi đi qua một **forward proxy** truyền thống, client HTTP/1.1 có thể gửi **absolute-form** như `GET http://api.example.test/v1/products?... HTTP/1.1`; phần request-target lúc này dài hơn.

Giới hạn mà server/proxy đặt ra đôi khi được gọi là “maximum URL length”, nhưng về mặt kỹ thuật có thể là **maximum request-line**, **maximum request-target**, **maximum path**, **maximum query** hoặc một giới hạn nội bộ khác. Chúng **không tương đương**. Nếu chỉ biết “tối đa 8 KB”, cần hỏi nó tính trên phần nào của request.

### 2.2. Không có mức tối đa phổ quát 2.048 hoặc 8.192 ký tự

Những con số như “URL tối đa 2.048 ký tự” thường xuất phát từ giới hạn lịch sử của **một sản phẩm hoặc môi trường**, không phải giới hạn chung của HTTP/1.1, HTTP/2 hay HTTP/3. HTTP yêu cầu các bên có khả năng xử lý URI trong một phạm vi hợp lý, nhưng không đặt một giá trị cứng bắt buộc cho mọi hệ thống.

Độ dài URL chịu ảnh hưởng của:

1. Trình duyệt và công cụ tạo URL.
2. SDK hoặc thư viện HTTP có kiểm tra chuỗi đầu vào.
3. CDN, WAF, load balancer, ingress và reverse proxy.
4. HTTP server, router và framework.
5. Quy tắc ứng dụng về độ dài path segment, query parameter hoặc số lượng tham số.

**Giới hạn hữu dụng nhỏ nhất trên đường đi** thường là giới hạn đầu tiên khiến request bị từ chối. Nhưng lỗi cụ thể vẫn phụ thuộc nơi và cách kiểm tra: có chặng trả `414`, chặng khác có thể trả `400` hoặc đóng kết nối khi request-line không parse được.

### 2.3. Đo byte sau khi mã hóa, không chỉ đếm ký tự

Chuỗi URL nhìn thấy trên giao diện có thể khác nhiều so với các **byte thực tế** trong request target. Ví dụ dấu cách được percent-encode thành `%20`, tức **3 byte ASCII** trong request-target đã mã hóa. Một ký tự Unicode có thể được biểu diễn bằng nhiều byte UTF-8, rồi mỗi byte được percent-encode dưới dạng `%HH`.

```text
Giá trị tìm kiếm:       java http
Query đã mã hóa:       q=java%20http

Giá trị tìm kiếm:       C++ & Java
Query đã mã hóa:       q=C%2B%2B%20%26%20Java
```

Ví dụ thứ hai có nhiều ký tự phải escape, nên độ dài request-target tăng. Khi thử ngưỡng độ dài, hãy đo **biểu diễn URI mà client thực sự gửi**, không chỉ số ký tự Unicode trong ô tìm kiếm.

Đặc biệt, dấu `+` trong `application/x-www-form-urlencoded` thường được giải mã thành dấu cách, nhưng không phải mọi thành phần URI đều diễn giải `+` như vậy. Nên dùng thư viện URI/HTTP thay vì tự nối và escape chuỗi.

### 2.4. Query dài gây hệ quả ngoài `414`

Một endpoint tìm kiếm như:

```text
GET /v1/orders?customerId=c-1&customerId=c-2&customerId=c-3&...
```

có thể gặp thêm những vấn đề sau:

- Proxy có giới hạn **request-target** hoặc request-line.
- Framework có giới hạn **số tham số được parse**, kể cả khi tổng URL chưa vượt ngưỡng byte.
- Log/access tracing phình to, tăng chi phí lưu trữ hoặc cắt mất phần cuối URI.
- URL được bookmark/chia sẻ hoặc xuất hiện trong lịch sử, không thích hợp cho dữ liệu bí mật.
- Một cache hoặc proxy chuẩn hóa query khác client, làm thay đổi khóa cache hoặc chữ ký URL.

Với bộ lọc gọn, `GET /orders?status=paid&page=2` là biểu diễn tự nhiên và thuận tiện cho cache. Với tập điều kiện quá lớn, cân nhắc **`POST /orders/search` với JSON body** hoặc cơ chế tạo **tài nguyên truy vấn có URI riêng**. Không mặc định chuyển JSON vào **GET request body**, vì HTTP không định nghĩa ngữ nghĩa chung cho content của GET, và nhiều client/cache/proxy không xử lý giống nhau.

## 3. Giới hạn số lượng trường HTTP và kích thước header

HTTP fields (thường được gọi là headers) mang metadata như `Host`, `Authorization`, `Accept`, `Content-Type`, `Cookie` và các điều kiện HTTP. Một request có thể bị chặn vì **một trường quá lớn** hoặc vì **tổng header section quá lớn**, dù body chỉ vài byte.

```http
GET /v1/me HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Accept: application/json
Cookie: session=SESSION_REDACTED

```

### 3.1. Đếm số field khác đo dung lượng field

| Kiểu giới hạn | Định nghĩa | Ví dụ dễ gặp |
|---|---|---|
| **Số lượng field** | Đếm số field line/field entry mà bộ nhận cho phép | API gateway chỉ chấp nhận tối đa một số trường nhất định |
| **Độ dài một field** | Tên + giá trị (hoặc giá trị) của một trường | `Authorization` có token đặc biệt dài |
| **Kích thước tổng header section** | Tổng trường và overhead được triển khai tính theo quy tắc riêng | Nhiều trường `Cookie`, tracing headers, metadata |
| **Số/độ dài cookie** | Giới hạn ở trình duyệt hoặc ứng dụng và header `Cookie` | Ứng dụng lưu quá nhiều dữ liệu vào cookie |
| **Tổng số tham số được parse** | Không nhất thiết là header; có thể gồm query/form fields | Một request có hàng nghìn tham số nhỏ |

**Đừng lấy giới hạn số field suy ra giới hạn byte**. Mười trường dài 10 KB có thể tốn hơn nhiều trăm trường ngắn, và một trường dài có thể bị chặn ngay cả khi tổng số trường còn rất ít.

HTTP không bắt buộc mọi server hỗ trợ cùng một **số lượng header fields tối đa**, **giới hạn giá trị trường** hay **tổng header bytes**. Mỗi sản phẩm thường có giá trị mặc định, tùy biến và cách đo khác nhau, có thể thay đổi theo phiên bản; do đó cần kiểm tra cấu hình của **toàn bộ chuỗi triển khai**.

### 3.2. Vì sao cookie và token dễ làm header quá lớn?

`Cookie` là **request field** do trình duyệt tạo từ những cookie phù hợp với domain/path và chính sách cookie. Khi ứng dụng tăng kích thước dữ liệu phiên lưu trong cookie hoặc chia sẻ nhiều cookie giữa các dịch vụ, header request có thể tăng nhanh.

`Authorization: Bearer ...` cũng có thể lớn khi token chứa nhiều claims, metadata hoặc bị ghép thêm thông tin không cần thiết. Không nên dùng `Cookie` hoặc `Authorization` như kho lưu trữ JSON lớn; giảm payload, lưu trạng thái phía server khi phù hợp và không ghi token thật vào log.

Một lỗi header-size không nhất thiết do chính ứng dụng đang gọi API tạo ra: browser có thể tự đính kèm cookie, proxy có thể bổ sung `Forwarded`, `Via` hoặc tracing headers và làm tổng header section vượt ngưỡng ở chặng sau.

### 3.3. `431 Request Header Fields Too Large`

Ví dụ response minh họa:

```http
HTTP/1.1 431 Request Header Fields Too Large
Content-Type: text/plain; charset=utf-8
Content-Length: 26

Request headers too large.
```

Ở ví dụ này, nội dung ASCII `Request headers too large.` có **26 byte**. `431` cho biết server không muốn xử lý request vì các trường header của nó quá lớn; vấn đề có thể là **một field** hoặc **tổng field section**. Một server có thể trả chi tiết về field gây lỗi, nhưng không nên lộ nội dung nhạy cảm của token/cookie.

Không phải mọi server phải trả `431` trong mọi trường hợp. Request có thể bị từ chối ở mức thấp hơn vì cú pháp không hợp lệ, bị đóng kết nối hoặc bị gateway xử lý bằng thông báo lỗi riêng. Một header `Host` trùng trong HTTP/1.1 là vấn đề **cú pháp và định tuyến** cần trả `400`, không phải mặc định `431`.

### 3.4. Header lặp, header gộp và chính sách số trường

HTTP định nghĩa ngữ nghĩa kết hợp giá trị tùy **từng field**; không được tùy tiện nối mọi header cùng tên thành một chuỗi có dấu phẩy. Những trường như `Host` có quy tắc riêng nghiêm ngặt, còn một số trường khác có ngữ nghĩa danh sách.

Với HTTP/2 và HTTP/3, biểu diễn field không giống từng dòng văn bản HTTP/1.1. Gateway khi chuyển đổi phải bảo toàn ngữ nghĩa, xử lý số field và giá trị trùng tên nhất quán, đồng thời tránh tạo request mơ hồ. **Kích thước block đã nén không tương đương kích thước field section sau giải nén.**

## 4. Giới hạn kích thước request body: những con số nào được tính?

Body có thể là JSON, form, PDF, ảnh, tệp nén hay multipart. Câu hỏi “body tối đa bao nhiêu?” phải có ít nhất **bốn tầng kích thước**:

| Thước đo | Ví dụ | Rủi ro nếu bỏ qua |
|---|---|---|
| **Content bytes thực nhận** | Số byte trong payload theo framing HTTP | Client gửi body vượt mức mà ứng dụng muốn xử lý |
| **Kích thước sau giải mã content coding** | Gzip nhỏ được giải nén thành dữ liệu lớn | Decompression bomb, tốn RAM/CPU |
| **Kích thước biểu diễn được parse** | JSON thành object/list, multipart thành nhiều part | Số phần tử và cấu trúc trong bộ nhớ có thể tốn hơn số byte thô |
| **Chi phí thực thi và lưu trữ** | Ghi file, tạo thumbnail, kiểm tra virus, import dữ liệu | CPU, disk, timeout, quota và downstream quá tải |

### 4.1. `Content-Length` là số byte, không phải số ký tự

```http
POST /v1/events HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 13

{"event":"A"}
```

Body ASCII `{"event":"A"}` gồm **13 byte**. Với nội dung UTF-8 chứa tiếng Việt, không thể tính `Content-Length` bằng số ký tự hiển thị. Khi có `Content-Encoding: gzip`, `Content-Length` nếu được gửi phản ánh **số byte content đã mã hóa/nén được truyền**, không phải kích thước văn bản sau giải nén.

Hãy để thư viện HTTP thiết lập `Content-Length` hoặc framing thích hợp. Một `Content-Length` không hợp lệ hoặc mâu thuẫn với framing khác có thể gây lỗi giao thức và rủi ro request smuggling. Trường này cũng **không phải chứng cứ đáng tin** để bỏ qua kiểm tra số byte thực tế đã nhận.

### 4.2. Nếu không biết `Content-Length` từ đầu thì sao?

HTTP/1.1 cho phép sử dụng `Transfer-Encoding: chunked` để đóng khung request content trong những tình huống phù hợp. Khi đó client có thể gửi content theo từng chunk, và server chỉ biết tổng kích thước sau khi đã đọc/đếm các chunk. `Content-Length` không được đồng thời xuất hiện với `Transfer-Encoding` trong cùng request HTTP/1.1.

Với **HTTP/2 và HTTP/3**, content được truyền qua **DATA frames** và kết thúc stream; không dùng `Transfer-Encoding: chunked` của HTTP/1.1. Có thể có `Content-Length` theo ngữ nghĩa HTTP nếu phù hợp, nhưng giá trị đó phải nhất quán với số byte content thực tế.

**Vì vậy, chỉ kiểm tra `Content-Length` trước khi đọc body là chưa đủ.** Một server muốn bảo vệ ngưỡng N byte cần đếm byte khi streaming, dừng xử lý khi vượt ngưỡng, hủy tài nguyên tạm và xử lý kết nối/stream hợp lệ theo giao thức.

### 4.3. `413 Content Too Large`

Khi nội dung yêu cầu lớn hơn mức server muốn hoặc có thể xử lý, một response khả dĩ là:

```http
HTTP/1.1 413 Content Too Large
Content-Length: 0

```

Server có thể từ chối **sớm** nếu `Content-Length` đã vượt ngưỡng, hoặc từ chối trong lúc đọc một upload streaming nếu byte thực nhận vượt ngưỡng. Tùy tình huống, server có thể đóng kết nối để tránh client tiếp tục gửi dữ liệu. Nếu giới hạn là tạm thời, response `413` có thể kèm **`Retry-After`** để client biết thời điểm nên thử lại.

Không nên coi `413` là lỗi “JSON sai schema”: request có thể đúng media type và đúng cú pháp, nhưng **quá lớn để xử lý**. Ngược lại, một JSON nhỏ nhưng chứa hàng triệu phần tử lặp do giải nén/khai triển có thể làm vượt giới hạn ở tầng parser hoặc ứng dụng.

### 4.4. `Expect: 100-continue` có giúp upload lớn?

Với HTTP/1.1, client có thể dùng:

```http
POST /v1/documents HTTP/1.1
Host: api.example.test
Content-Type: application/pdf
Content-Length: 10485760
Expect: 100-continue

```

Ý tưởng: client thông báo trước headers và đợi trong một thời gian phù hợp. Server có thể trả **`100 Continue`** để báo có thể tiếp tục gửi body, hoặc trả **response cuối** như `413` nếu từ chối dựa trên headers. Điều này có thể giảm truyền dữ liệu không cần thiết, nhưng **không phải cơ chế đảm bảo** mọi client/proxy sẽ chờ hoặc server sẽ kiểm tra trước; client có thể bắt đầu gửi content sau thời gian chờ và hệ thống trung gian có hành vi riêng.

**`100 Continue` là response tạm thời, không phải thành công cuối cùng.** Sau khi nhận body, server vẫn có thể trả `400`, `413`, `415` hoặc lỗi nghiệp vụ.

## 5. Giới hạn parser và payload sau giải nén

Một body HTTP nhỏ không bảo đảm xử lý rẻ. Hãy xét nội dung nén hoặc một định dạng có độ phức tạp cao.

### 5.1. Content coding và “decompression bomb”

```text
HTTP content nhận được:         300 KiB gzip
Content sau giải nén:           80 MiB JSON
Đối tượng nội bộ sau parse:     có thể chiếm RAM lớn hơn nữa
```

Các con số trên chỉ **minh họa tình huống giả định**, không phải tỷ lệ nén mặc định. Một giới hạn `Content-Length <= 1 MiB` có thể pass với nội dung nén, trong khi ứng dụng vẫn phải xử lý rất nhiều byte sau giải nén.

Thiết kế phòng vệ theo nhiều ngưỡng:

1. Giới hạn **byte content thô** mà HTTP server nhận.
2. Giới hạn **byte sau giải nén** trước khi phân tích.
3. Giới hạn **tỷ lệ mở rộng** nếu cần, cùng ngân sách CPU/thời gian.
4. Giới hạn **độ sâu JSON**, **số phần tử trong array**, **số field**, **độ dài string** và các cấu trúc gây chi phí xử lý cao.
5. Không deserialize toàn bộ payload vào bộ nhớ nếu có thể dùng **streaming parser** và giới hạn số phần tử.

Nếu client khai `Content-Encoding: gzip` nhưng gửi dữ liệu gzip sai cú pháp, đó là lỗi giải mã content chứ không phải lỗi “tồn kho không đủ”. Response cụ thể tùy phần mềm và hợp đồng: `400` hoặc xử lý thích hợp; `415 Unsupported Media Type` phù hợp khi server **không hỗ trợ content coding/media type đã khai**.

### 5.2. Multipart: giới hạn tổng request khác giới hạn từng tệp

Một request `multipart/form-data` có thể chứa:

```text
multipart/form-data
  ├── part "file1": ảnh 4 MiB
  ├── part "file2": ảnh 4 MiB
  └── part "description": văn bản
     + headers/boundary/overhead của từng part
```

Nếu ứng dụng giới hạn **5 MiB mỗi file** nhưng **6 MiB tổng request**, hai ảnh 4 MiB riêng lẻ đều dưới ngưỡng mỗi file nhưng **tổng request vượt ngưỡng**. Ngoài kích thước, phải giới hạn **số part**, **kích thước tên tệp**, **loại content**, đường dẫn lưu trữ và quota người dùng.

Đừng hiểu `multipart/form-data` nghĩa là “stream vô hạn” hoặc “được phép upload mọi loại file”. Multipart có định dạng riêng với `boundary` và metadata từng part; server vẫn phải parse đúng cú pháp và xử lý file an toàn.

### 5.3. Form fields và JSON collections

Một form có 50.000 trường, mỗi trường chỉ vài byte, vẫn có thể gây chi phí parse và cấp phát object lớn. Tương tự:

```json
{
  "ids": ["p-1", "p-2", "p-3"]
}
```

API cần quy định không chỉ **body max bytes** mà cả **`ids.length` tối đa**, **giới hạn số trường**, **độ sâu**, **độ dài từng chuỗi**, và **số tác vụ cần thực hiện**. Nếu vượt validation nghiệp vụ đã được định nghĩa, `400` hoặc `422 Unprocessable Content` có thể phù hợp theo contract; nếu content thô vượt khả năng xử lý, `413` là tín hiệu tự nhiên hơn. Không có một mã duy nhất được áp dụng cho mọi dạng “quá nhiều phần tử”.

## 6. Giới hạn và framing ở HTTP/1.1, HTTP/2, HTTP/3

Các phiên bản HTTP khác nhau về cách biểu diễn byte, **không khác về nhu cầu kiểm soát tài nguyên**.

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Method/đích | Request-line và `Host` | `:method`, `:scheme`, `:authority`, `:path` | Pseudo-header tương tự HTTP/2 |
| Header | Các dòng văn bản với CRLF | Header block mã hóa bằng HPACK | Header block mã hóa bằng QPACK |
| Content | `Content-Length` hoặc transfer coding phù hợp | DATA frames trên stream | DATA frames trên QUIC request stream |
| Giới hạn fields | Server/proxy thường đặt giới hạn request-line và header section | Có cơ chế thông báo mức field list mà bên nhận sẵn sàng xử lý, cùng giới hạn nội bộ | Có setting giới hạn field section và giới hạn nội bộ |
| Khi quá giới hạn | Có thể trả status hoặc đóng TCP connection | Có thể trả status hoặc reset stream theo chính sách/giao thức | Có thể trả status hoặc reset stream trên QUIC |

### 6.1. Không nhầm field section đã giải nén với dữ liệu nén

HTTP/2 dùng **HPACK**, HTTP/3 dùng **QPACK** để mã hóa field sections. Một header lặp lại nhiều lần có thể chiếm ít byte trên wire sau nén, nhưng **kích thước các field sau giải mã** và bộ nhớ cần thiết vẫn lớn.

Trong HTTP/2, setting **`SETTINGS_MAX_HEADER_LIST_SIZE`** được dùng để báo dung lượng header list mà peer sẵn sàng chấp nhận; trong HTTP/3 có **`SETTINGS_MAX_FIELD_SECTION_SIZE`**. Các giá trị/cơ chế này không tạo ra giới hạn chung cho toàn Internet. Ngoài mức được quảng bá, triển khai có thể có các giới hạn bảo vệ nội bộ; phần mềm và version khác nhau có thể phản ứng khác nhau khi field section quá lớn.

**Giới hạn kích thước một HTTP/2/3 frame không đồng nghĩa giới hạn kích thước body**. Một body có thể đi qua nhiều DATA frames; muốn giới hạn request content phải theo dõi **tổng byte content của stream**.

### 6.2. Gateway chuyển đổi giao thức

Ví dụ một CDN nhận HTTP/3, proxy nội bộ nói HTTP/2, và ứng dụng nhận HTTP/1.1:

```mermaid
sequenceDiagram
    participant C as Browser (HTTP/3)
    participant D as CDN
    participant G as Gateway (HTTP/2)
    participant A as App server (HTTP/1.1)
    C->>D: Request với :path, fields và content
    Note over D: Kiểm tra URI và field section
    D->>G: Chuyển request đã kiểm tra
    Note over G: Áp giới hạn trên request đã chuyển
    G->>A: Request-line, Host, headers, body hợp lệ
    Note over A: Kiểm tra parser, multipart và business quota
    A-->>G: HTTP response
    G-->>D: HTTP response
    D-->>C: HTTP response
```

Gateway phải đảm bảo **target URI**, field semantics và content length/framing được giữ nhất quán. Những lỗi biến đổi như nhân bản `Content-Length`, mâu thuẫn `Host`/`:authority` hoặc áp dụng các giới hạn theo những cách parser không thống nhất có thể dẫn đến từ chối request hoặc lỗ hổng request smuggling.

Khi debug, hãy ghi nhận **HTTP version ở từng hop**, không mặc định client dùng HTTP/3 thì backend cũng dùng HTTP/3.

## 7. Xác định ngưỡng hệ thống: xem cả chuỗi, không chỉ Spring Boot

Giả sử hệ thống có luồng:

```text
Mobile client
  → CDN/WAF
  → Ingress / reverse proxy
  → Spring Boot / embedded web server
  → JSON parser hoặc multipart resolver
  → business service và database/object storage
```

Ví dụ một **chính sách API giả định**, nhằm minh họa cách thiết kế, **không phải mặc định của bất kỳ nhà cung cấp nào**:

| Phần | Ngưỡng giả định | Ý nghĩa |
|---|---|---|
| Request-target | Tối đa 4 KiB byte sau mã hóa | Tránh query quá dài; trả lỗi `414` khi thích hợp. |
| Toàn bộ request field section | Tối đa 16 KiB theo cách đếm của gateway | Hạn chế token/cookie và metadata lớn. |
| Một HTTP field | Tối đa 8 KiB | Giảm nguy cơ một trường chiếm hầu hết quota. |
| Số HTTP fields | Tối đa 80 | Kiểm soát chi phí parser; tính theo quy tắc gateway. |
| JSON content thô | Tối đa 1 MiB | Chặn request body lớn. |
| JSON sau giải nén | Tối đa 4 MiB | Giới hạn dữ liệu thực tế parser xử lý. |
| Multipart file | Tối đa 5 MiB/tệp | Kiểm soát từng tệp. |
| Tổng multipart | Tối đa 6 MiB/request | Kiểm soát tệp và overhead cộng lại. |
| Array `items` | Tối đa 500 phần tử | Chặn chi phí nghiệp vụ quá lớn dù body nhỏ. |

Nếu CDN chỉ cho **body 2 MiB**, nhưng ứng dụng quảng bá multipart 6 MiB, những request lớn hơn 2 MiB **không đến được ứng dụng**. Cần điều chỉnh **chính sách công khai và cấu hình các tầng** để thống nhất, không chỉ tăng một property tại backend.

### 7.1. Không đặt tất cả ngưỡng bằng nhau một cách máy móc

Một phương pháp vận hành hiệu quả:

1. **Định nghĩa contract từ nghiệp vụ:** endpoint nào nhận JSON nhỏ, endpoint nào nhận upload; client cần thông báo mức nào.
2. **Xác định những điểm đo:** request-target đã mã hóa, header section sau giải mã, byte body, byte sau giải nén, số part, số phần tử và thời gian.
3. **Lập bản đồ các hop:** client SDK, CDN/WAF, load balancer, ingress, web server, framework, parser và downstream storage.
4. **Cấu hình chủ đích:** đảm bảo giới hạn ở các hop không vô tình phá contract; nếu có giới hạn bảo vệ chặt hơn thì phải phản ánh trong tài liệu/UX.
5. **Kiểm thử ở ranh giới:** nhỏ hơn ngưỡng, bằng ngưỡng, lớn hơn một đơn vị, và request không biết trước Content-Length.
6. **Quan sát lỗi theo chặng:** log request ID, status và trường giới hạn đã kích hoạt ở nơi thực sự phát ra response.

Một giới hạn hiệu quả thường tính theo **byte** và **ngân sách tài nguyên**, không theo số “ký tự Java String”. Tùy cấu hình, số byte lưu trữ, số byte wire và kích thước object trong heap có thể khác nhau.

## 8. Chọn status code và xác định nơi từ chối

| Hiện tượng | HTTP status thường phù hợp | Lưu ý |
|---|---|---|
| Target URI hoặc request-target quá dài | **`414 URI Too Long`** | Có thể do path/query, redirect tạo URI dài hoặc giới hạn proxy. |
| Request header fields quá lớn | **`431 Request Header Fields Too Large`** | Một field dài hoặc tổng field section; một số server từ chối theo cách khác. |
| Request content quá lớn | **`413 Content Too Large`** | Có thể phát hiện trước hoặc trong lúc đọc/giải nén content. |
| Thiếu framing cần thiết cho server | **`411 Length Required`** | Chỉ dùng khi server từ chối vì yêu cầu độ dài được xác định; không phải mọi upload streaming đều sai. |
| Request syntax/framing không hợp lệ | **`400 Bad Request`** hoặc lỗi giao thức | Ví dụ Content-Length sai, Host không hợp lệ; có thể bị đóng kết nối. |
| Media type hoặc content coding không hỗ trợ | **`415 Unsupported Media Type`** | Khác với body quá lớn. |
| JSON parse được nhưng vượt giới hạn dữ liệu nghiệp vụ | **`400`** hoặc **`422 Unprocessable Content`** | API phải mô tả giới hạn số phần tử/schema; không có mapping duy nhất. |
| Quá nhiều request theo quota/rate | **`429 Too Many Requests`** | Rate limit là **tần suất**, không đơn thuần body size. |
| Server tạm thời không phục vụ được | **`503 Service Unavailable`** | Có thể do quá tải hạ tầng, không tự đồng nghĩa payload quá lớn. |

**`413`, `414` và `431` là ba nhóm khác nhau.** Client không nên tự chuyển tất cả thành “payload quá lớn”, vì hành động khắc phục không giống nhau:

- `414`: giảm chiều dài path/query, đổi thiết kế truy vấn nếu cần.
- `431`: giảm số lượng/kích thước headers, xem cookie, token và tracing.
- `413`: giảm body, nén/thay cách upload nếu được hỗ trợ, chia tác vụ theo contract hoặc xin tăng quota.

### 8.1. Có lúc không có HTTP response

Nếu proxy đóng kết nối khi request-line chưa hoàn tất, TLS handshake lỗi, HTTP/2 stream bị reset, upload ngắt giữa chừng hoặc client timeout, client có thể **không nhận được status code**. Đừng gán bừa một `413` hoặc `414` cho lỗi mạng khi không có chứng cứ. Cần đọc log ở chặng gần client và chặng gần ứng dụng.

### 8.2. Error body và mã máy

Nếu đã có HTTP response, server có thể trả Problem Details theo RFC 9457:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/request-too-large",
  "title": "Request content exceeds the upload limit",
  "status": 413,
  "detail": "The maximum accepted upload for this endpoint is 5 MiB.",
  "code": "UPLOAD_LIMIT_EXCEEDED"
}
```

Đây là **đoạn minh họa response logic**; khi truyền HTTP/1.1 thật cần framing phù hợp. `code` là extension member do **API tự định nghĩa**, không phải thành viên bắt buộc của RFC 9457. Không phản chiếu token, cookie, path nội bộ hoặc toàn bộ body gây lỗi vào response. Có thể thêm request ID/correlation ID phù hợp để hỗ trợ truy vết.

## 9. Hệ quả với cache, redirect, xác thực và thương lượng nội dung

### 9.1. Cache và URI chứa tham số

```http
GET /v1/products?page=1 HTTP/1.1
Host: api.example.test

```

```http
GET /v1/products?page=2 HTTP/1.1
Host: api.example.test

```

Hai request có **target URI khác nhau**, nên một HTTP cache đúng cần xét URI tương ứng khi chọn response. Dồn nhiều điều kiện vào một query dài có thể tăng kích thước URL và chi phí cache key/log; nhưng **việc có query không tự khiến response không được cache**.

Khi chọn biến thể theo `Accept-Language` hoặc `Accept-Encoding`, response có thể dùng `Vary` thích hợp. **Không chuyển bộ lọc lớn vào GET body chỉ để rút URL**: body GET không có ngữ nghĩa được HTTP định nghĩa chung, và cache thường không mặc định đưa body vào khóa.

### 9.2. Redirect có thể vô tình tăng URI

Một `Location` trong response redirect có thể chuyển client đến một URI mới. Nếu ứng dụng liên tục nối thêm query parameter vào URL qua nhiều redirect, request sau có thể vượt giới hạn URI và gặp `414`. Cần kiểm tra chuỗi redirect và URI thực tế cuối cùng, không chỉ URL người dùng gõ ban đầu.

Với các request có body, redirect `307`/`308` yêu cầu giữ method theo ngữ nghĩa; client cần khả năng phát lại body và xét chi phí upload. Không tự động retry một POST upload lớn qua redirect không mong đợi hoặc khi chưa xác thực nơi đến; không chuyển tiếp credentials sang origin khác tùy tiện.

### 9.3. Token/cookie và header-size

`Authorization` mang credentials, còn `Cookie` có thể chứa phiên. Tăng kích thước token hoặc lưu cả dữ liệu người dùng vào cookie có thể khiến request chạm giới hạn **header**, không phải giới hạn body. Nếu chỉ nhìn `Content-Length: 0` mà vẫn nhận `431`, hãy kiểm tra header section.

Ngược lại, **giảm kích thước headers không được đánh đổi bằng cách đặt token vào query**: URL dễ lọt vào log, lịch sử trình duyệt và liên kết chia sẻ. Nên giảm token/cookie payload theo chính sách bảo mật thay vì đổi sai vai trò của dữ liệu.

### 9.4. Content negotiation tăng số field nhưng không làm body lớn

Các trường `Accept`, `Accept-Language`, `Accept-Encoding` thông thường nhỏ; nếu client gửi một danh sách quá dài, chúng vẫn góp vào giới hạn **header**. `Content-Type` mô tả media type của **request body**, không nói kích thước của body. `Accept` mô tả response client mong nhận; nó không tự làm `Content-Length` thay đổi.

## 10. Spring Boot: cấu hình và xử lý lỗi upload

Trong Java/Spring Boot, ứng dụng có thể cấu hình một phần các ngưỡng tại web server và multipart parser. Ví dụ **chính sách minh họa** trong `application.yml` cho một ứng dụng Spring Boot 3:

```yaml
server:
  max-http-request-header-size: 16KB

spring:
  servlet:
    multipart:
      max-file-size: 5MB
      max-request-size: 6MB
```

**Lưu ý quan trọng:** các property trên có ý nghĩa theo **phiên bản Spring Boot và embedded server** đang dùng. `server.max-http-request-header-size` giới hạn request headers ở web server hỗ trợ cấu hình tương ứng; `spring.servlet.multipart.max-file-size` và `max-request-size` chỉ liên quan đến cơ chế **multipart**. Chúng **không tự đặt giới hạn tổng quát cho mọi JSON body**, không điều chỉnh CDN/reverse proxy, và không giới hạn số phần tử sau khi JSON parse. Đơn vị byte/kilobyte/megabyte được cấu hình theo cú pháp DataSize của Spring; hãy xác minh hành vi thực bằng kiểm thử ở biên.

### 10.1. Xử lý multipart vượt giới hạn

Ví dụ ứng dụng Spring MVC có thể ánh xạ exception upload thành HTTP `413`:

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.multipart.MaxUploadSizeExceededException;

@RestControllerAdvice
class UploadErrorHandler {
    @ExceptionHandler(MaxUploadSizeExceededException.class)
    ResponseEntity<ProblemDetail> uploadTooLarge(
            MaxUploadSizeExceededException ex) {
        ProblemDetail detail =
                ProblemDetail.forStatus(HttpStatus.PAYLOAD_TOO_LARGE);
        detail.setType(URI.create(
                "https://api.example.test/problems/upload-too-large"));
        detail.setTitle("Upload limit exceeded");
        detail.setDetail("Choose a smaller file.");
        detail.setProperty("code", "UPLOAD_LIMIT_EXCEEDED");
        return ResponseEntity
                .status(HttpStatus.PAYLOAD_TOO_LARGE)
                .body(detail);
    }
}
```

Tên enum `PAYLOAD_TOO_LARGE` trong Java API có thể phản ánh tên lịch sử của status 413; theo RFC 9110, tên chuẩn hiện tại là **Content Too Large**. `MaxUploadSizeExceededException` chỉ là **một cơ chế lỗi** khi multipart parser của Spring phát hiện vượt ngưỡng; request cũng có thể bị chặn tại connector, reverse proxy hoặc CDN trước khi tới advice này.

### 10.2. API JSON cần giới hạn riêng

Không nên dựa vào multipart settings để chặn mọi POST JSON lớn. Một API JSON nên:

- Có giới hạn request content ở **gateway/web server**, kể cả khi request không có `Content-Length`.
- Có giới hạn byte khi **streaming/đọc request content**, trước khi tạo object lớn trong heap.
- Giới hạn parser (độ sâu, độ dài string, số phần tử) và schema (ví dụ tối đa 500 `items`).
- Xử lý điều kiện bị vượt với response phù hợp, không giữ toàn bộ body trong RAM chỉ để tạo error message.
- Test behavior khi proxy chặn trước khi controller xử lý.

Một pattern bảo vệ byte bằng streaming trong Java (minh họa với `InputStream` đã được cấp hợp lệ):

```java
long maxBytes = 1024L * 1024L; // 1 MiB, chỉ là ví dụ
long total = 0;
byte[] buffer = new byte[8192];
int n;

while ((n = inputStream.read(buffer)) != -1) {
    if (n > maxBytes - total) {
        throw new RequestContentTooLargeException();
    }
    total += n;
    // Ghi từng chunk đến nơi lưu trữ có giới hạn hoặc parser streaming.
    // Tránh tích lũy toàn bộ content lớn trong một ByteArrayOutputStream.
}
```

`inputStream` và `RequestContentTooLargeException` là thành phần giả định do ứng dụng cung cấp; đây **không phải controller hoàn chỉnh**. Phải giải phóng tài nguyên, xóa tệp tạm khi lỗi và xử lý kết thúc stream đúng cách. Nếu dữ liệu được giải nén **trước** khi đến luồng này, hãy giới hạn cả phần content đã nén lẫn luồng đã giải nén ở các vị trí phù hợp.

### 10.3. Kiểm tra cấu hình hiệu lực qua các tầng

Nếu Spring Boot cho phép multipart 6 MB nhưng ingress chỉ cho 2 MB, controller không có cơ hội xử lý upload 4 MB. Vì vậy hãy ghi rõ giới hạn API **từ góc nhìn client**, sau đó đồng bộ cấu hình CDN/WAF, ingress, web server và ứng dụng để contract được giữ nhất quán.

Với header count, request-target và body của JSON, tên property phụ thuộc **HTTP server, container, phiên bản Spring và thiết bị trung gian**; không nên sao chép một tên property chưa kiểm tra rồi giả định áp dụng cho mọi deployment.

## 11. Thực hành với `curl` và quan sát

Các ví dụ dưới đây chỉ dùng với API thử nghiệm do bạn kiểm soát tại `http://localhost:8080`. Không cần tạo lưu lượng quá lớn lên môi trường sản xuất; kiểm thử tải và giới hạn nên chạy trên môi trường test được cấp phép và có quota rõ ràng.

### 11.1. Quan sát URI và query được mã hóa

```bash
curl --http1.1 -i -v --get \
  --data-urlencode 'q=C++ & Java' \
  --data-urlencode 'page=2' \
  'http://localhost:8080/v1/search'
```

`--get` kết hợp `--data-urlencode` đưa dữ liệu vào query, không tạo JSON request body. Đọc request-line trong verbose trace và đối chiếu URI đã mã hóa. Chỉ tăng chiều dài query ở mức thấp trên server test để biết nơi trả `414`; không cần gửi các chuỗi hàng megabyte.

### 11.2. Quan sát body JSON và framing

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/json' \
  --data-binary '{"event":"A"}' \
  'http://localhost:8080/v1/events'
```

`curl` thường chọn `POST` với `--data-binary` và tính framing phù hợp. Với body ASCII này, payload là 13 byte. Nếu server test có limit nhỏ hơn, response có thể là `413`; nếu parser/route khác, có thể là status khác.

### 11.3. Upload multipart

```bash
curl --http1.1 -i -v \
  -F 'description=Monthly report' \
  -F 'file=@./report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/documents'
```

`./report.pdf` là tệp **giả định** có sẵn tại máy thực hành. `curl -F` tự tạo `multipart/form-data` với boundary; tổng kích thước request **lớn hơn kích thước file** vì còn metadata và boundary. Quan sát khác biệt giữa limit **mỗi file** và limit **toàn request**.

### 11.4. Thử `Expect: 100-continue` trên server test

```bash
curl --http1.1 -i -v \
  -H 'Expect: 100-continue' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @./payload.bin \
  'http://localhost:8080/v1/documents/raw'
```

`./payload.bin` là tệp giả định do người thực hành chuẩn bị. Có thể quan sát `100 Continue` hoặc response cuối như `413` nếu server phản hồi sớm. Lưu ý client, proxy và server có thể khác nhau; đừng lấy một lần chạy local để suy ra bảo đảm chung cho toàn HTTP.

### 11.5. Lỗi `431` và cookie

Không cần gửi một token cực lớn để thử. Trong môi trường test, có thể dùng một `Cookie` giả đủ nhỏ để quan sát header được gửi:

```bash
curl --http1.1 -i -v \
  -H 'Cookie: demo=abc123' \
  'http://localhost:8080/v1/me'
```

Đối chiếu tổng request fields ở client và logs gateway, rồi thử ngưỡng do nhóm vận hành đã cấu hình bằng dữ liệu giả và công cụ test giới hạn riêng. **Không dùng token/cookie thật trong trace được chia sẻ.**

## 12. Kịch bản debug nhiều hop

Giả sử client nhận **`413 Content Too Large`** với file 4 MiB, trong khi tài liệu API nói tối đa 5 MiB/tệp.

Một cách điều tra có thứ tự:

1. **Xác nhận dạng request:** `multipart/form-data` có bao nhiêu part, file size bao nhiêu, có thêm metadata và boundary hay không.
2. **Đọc response và source:** status/header/body do CDN, ingress, servlet container hay ứng dụng tạo; dùng request ID/correlation ID nếu có.
3. **Đối chiếu ngưỡng:** giới hạn từng file, toàn multipart, giới hạn raw body và quota người dùng.
4. **Kiểm tra dấu vết upload:** ứng dụng có nhận được request không? Nếu không, xem log tại proxy/gateway trước.
5. **Đối chiếu tầng nén/framing:** request có `Content-Encoding` không, body đi bằng `Content-Length` hay streaming, có timeout không.
6. **Khắc phục đúng chỗ:** nếu ingress 2 MiB nhưng API cho phép 5 MiB thì đồng bộ cấu hình/chính sách; nếu tổng multipart > ngưỡng thì giảm file hoặc thiết kế upload khác.

| Triệu chứng | Dấu hiệu nên kiểm tra đầu tiên | Không nên kết luận vội |
|---|---|---|
| GET query dài trả `414` | Request-target đã mã hóa, chuỗi redirect, giới hạn CDN/ingress | “HTTP chỉ cho URL 2.048 ký tự.” |
| Request không có body vẫn trả `431` | Cookie, bearer token, tracing headers, tổng field section | “Body JSON quá lớn.” |
| Upload 4 MiB trả `413` dù file limit 5 MiB | Tổng multipart, proxy body limit, decoded size | “Cần tăng max-file-size ở Spring là đủ.” |
| JSON nhỏ nhưng app hết RAM | Độ sâu/số object, giải nén, cấu hình parser | “Chỉ cần kiểm tra Content-Length.” |
| Client timeout giữa upload | Băng thông, timeout, upload streaming và upstream | “Server chắc chắn đã trả 413.” |
| Browser chạy được nhưng một SDK không | URL encoding, giới hạn SDK, proxy khác nhau | “Server xử lý mọi client giống nhau.” |
| HTTP/2 stream reset mà không có status | HTTP/2/H3 limits, decode fields, stream/connection errors | “Ứng dụng trả 500.” |
| Body đúng dung lượng nhưng vẫn `415` | `Content-Type`/`Content-Encoding`, parser hỗ trợ | “413 và 415 là cùng vấn đề.” |

### 12.1. Log đủ để biết giới hạn nào đã bị vượt

Ví dụ **log cấu trúc do ứng dụng tự định nghĩa**:

```text
requestId=req-812
method=POST
target=/v1/documents
responseStatus=413
rejectionLayer=ingress
limitName=request_body_max_bytes
observedBytes=4194304
configuredLimitBytes=2097152
```

Các trường này không phải field chuẩn của HTTP. Chỉ nên log **metadata cần thiết** và số liệu đã được đo; tránh log toàn URL chứa bí mật, token, cookie, file content hoặc dữ liệu cá nhân. Nếu gateway từ chối request trước khi application tạo request ID, dùng ID do gateway cung cấp và đối chiếu với thông tin khách hàng cung cấp.

## 13. Bài tập tình huống và đáp án

### Bài 1 — Có một URL max chung cho HTTP không?

Một đồng nghiệp nói: “HTTP/2 cho URL dài tối đa 8.192 ký tự; mọi server đều phải chấp nhận đúng ngưỡng đó.” Nhận định có đúng không?

**Đáp án:** Không. HTTP không quy định một mức số học cứng chung cho mọi URL. Giới hạn phụ thuộc client, intermediary, server và cách đo; HTTP/2 dùng `:path`/pseudo-headers thay vì request-line văn bản HTTP/1.1 nhưng vẫn chịu giới hạn triển khai.

### Bài 2 — Chọn đúng `413`, `414` và `431`

Ba trường hợp: A có query rất dài; B có bearer token cực lớn; C có body PDF quá lớn. Chọn status thường phù hợp?

**Đáp án:** A: **`414 URI Too Long`**; B: **`431 Request Header Fields Too Large`**; C: **`413 Content Too Large`**. Đây là status điển hình, không bảo đảm mọi tầng luôn phản hồi giống nhau.

### Bài 3 — Số trường và số byte

Một server cho phép tối đa 80 field và 16 KiB header section. Request có 10 field nhưng tổng 20 KiB. Có vượt giới hạn không?

**Đáp án:** Có thể vượt **giới hạn tổng kích thước header**, dù số field chỉ 10. Hai giới hạn là độc lập. Nếu bị từ chối do header quá lớn, `431` thường phù hợp.

### Bài 4 — Kích thước file và kích thước multipart

Server cho tối đa 5 MiB cho mỗi file, nhưng 6 MiB cho toàn request multipart. Client gửi hai file 4 MiB. Có được chấp nhận không?

**Đáp án:** Không, vì tổng file đã là 8 MiB và còn overhead multipart, vượt tổng request 6 MiB. Mỗi file riêng lẻ dưới 5 MiB không đủ.

### Bài 5 — Chỉ kiểm tra `Content-Length` có đủ không?

API chỉ đọc `Content-Length` rồi kiểm tra `<= 1 MiB`. Client upload bằng streaming không có trường này. Có thể vượt quota không?

**Đáp án:** Có. Server phải **đếm byte thực nhận** khi streaming và dừng ở ngưỡng; việc thiếu `Content-Length` không làm nội dung trở nên nhỏ hoặc an toàn. Server có thể có quy định riêng yêu cầu độ dài và trả `411`, nhưng đó không phải biện pháp tổng quát thay thế việc giới hạn nội dung.

### Bài 6 — Body nén

Client gửi gzip 300 KiB, sau giải nén là 80 MiB. Chỉ giới hạn body thô 1 MiB có ngăn việc parser tiêu thụ 80 MiB không?

**Đáp án:** Không. Dữ liệu nén nhỏ có thể mở rộng lớn; phải áp thêm giới hạn **byte sau giải nén**, số phần tử, độ sâu và chi phí CPU/bộ nhớ.

### Bài 7 — HTTP/2 có loại bỏ giới hạn header không?

Client dùng HTTP/2, header block sau HPACK chỉ vài trăm byte nhưng khi giải mã có 50 KiB field section. Có thể bị từ chối không?

**Đáp án:** Có. Giới hạn áp dụng cho **field list/section theo cách đo của phía nhận**, không chỉ byte đã nén. HTTP/2 có cơ chế khai báo mức field list, nhưng không loại bỏ mọi giới hạn nội bộ.

### Bài 8 — Upload bị chặn trước controller

Spring Boot cho multipart tối đa 6 MB, ingress chỉ cho body 2 MB. Client upload 4 MB và không thấy log ở controller. Nên làm gì?

**Đáp án:** Điều tra **ingress/proxy** trước, vì nó có thể trả `413` và không chuyển request vào Spring. Sau đó căn chỉnh ngưỡng theo contract API; sửa controller sẽ không xử lý được request chưa tới đó.

### Bài 9 — Tham số tìm kiếm quá nhiều

Một client gửi 50.000 product IDs trong query để lọc đơn. URI bị `414`. Có nên đặt toàn bộ IDs vào body của GET để URI ngắn lại?

**Đáp án:** Không nên. GET request content không có ngữ nghĩa được HTTP định nghĩa chung và có nguy cơ không tương thích với cache/proxy. Cân nhắc **POST /search** nhận JSON, hoặc tạo tài nguyên truy vấn riêng; đồng thời giới hạn số IDs vì đưa dữ liệu vào body không làm chi phí xử lý biến mất.

### Bài 10 — `Expect: 100-continue`

Client gửi header `Expect: 100-continue` và nhận `100 Continue`. Có nghĩa upload chắc chắn thành công không?

**Đáp án:** Không. `100 Continue` chỉ là **response tạm thời** để tiếp tục truyền request content; response cuối vẫn có thể là `413`, `415`, `422` hoặc lỗi khác. Client/proxy cũng có thể có chính sách chờ/gửi khác nhau.

### Bài 11 — Unicode và số byte

Client đặt chuỗi có dấu tiếng Việt trong query và đếm ký tự trước khi mã hóa. Vì sao kết quả không dùng trực tiếp để dự đoán giới hạn request-target?

**Đáp án:** URI có thể dùng **UTF-8 percent-encoding**, mỗi byte được thể hiện bằng ba ký tự ASCII `%HH`. Do đó số byte của request-target đã mã hóa có thể lớn hơn nhiều số ký tự Unicode đầu vào. Cần đo request-target thực tế được gửi.

### Bài 12 — Chẩn đoán khi không có status

Client gửi upload lớn và nhận kết nối bị reset, không có HTTP response. Có thể chắc chắn server đã trả `413` không?

**Đáp án:** Không. Có thể do proxy đóng kết nối, timeout, lỗi framing, lỗi stream hoặc giới hạn tài nguyên. Xem log nhiều hop và lỗi kết nối để xác định nơi từ chối; **không tự phát minh status code** khi client không nhận status.

## 14. Checklist trước khi triển khai API

| Câu hỏi | Kết quả mong muốn |
|---|---|
| Giới hạn request-target đo ở đâu? | Nêu rõ phần URI, đơn vị byte, mã hóa và chặng áp dụng. |
| Header count, từng field và tổng field section có được phân biệt? | Có; kiểm soát cookie/token/tracing và quy tắc HTTP version. |
| JSON và multipart có chính sách riêng? | Có giới hạn raw bytes, tổng multipart, từng file, số part, schema/array depth. |
| Có kiểm tra kích thước sau giải nén? | Có, không chỉ tin `Content-Length` hoặc kích thước gzip. |
| Có hỗ trợ streaming an toàn? | Đếm byte, ngắt khi vượt quota, dọn tài nguyên tạm và kiểm soát timeout. |
| Cấu hình nhất quán qua client–CDN–ingress–app? | Contract công khai được chấp nhận ở tất cả hop liên quan. |
| HTTP/1.1 và HTTP/2/3 được xử lý đúng? | Không nhầm frame/header compression với content size; framing nhất quán qua gateway. |
| Status lỗi phản ánh phần vượt giới hạn? | `414`/`431`/`413` hoặc lỗi khác phù hợp với nguyên nhân thực. |
| Client có thể khắc phục mà không retry vô hạn? | Error code ổn định, giới hạn được công bố, hướng dẫn upload/query đúng cách. |
| Có kiểm thử biên và quan sát nguồn phát lỗi? | Test dưới/bằng/trên ngưỡng, đo thực và có correlation ID qua các hop. |
| Có bảo vệ dữ liệu nhạy cảm khi debug? | Token/cookie/body được che, log có quyền truy cập và thời hạn lưu phù hợp. |

## Ghi nhớ

**Không có giới hạn chung duy nhất cho độ dài URL, số header fields hoặc kích thước HTTP request body.** Giới hạn hiệu lực được quyết định bởi client, intermediary, HTTP server, framework, parser và chính sách nghiệp vụ. Khi tìm nguyên nhân lỗi, hãy xác định **phần nào vượt giới hạn**, **cách đo**, **chặng nào từ chối**, và **HTTP version/framing** đang sử dụng.

**`414 URI Too Long`** liên quan đến target URI, **`431 Request Header Fields Too Large`** liên quan đến header fields, còn **`413 Content Too Large`** liên quan đến request content. Ngoài byte thô, luôn xét **kích thước sau giải nén, số phần tử, độ sâu dữ liệu, multipart overhead, CPU, RAM, timeout và quota**. Một API ổn định phải có contract dung lượng rõ ràng, giới hạn đồng bộ giữa các hop và thử nghiệm được bằng request thực tế.

**Nguồn chuẩn tham khảo:** RFC 9110 (*HTTP Semantics*: status 413, 414, 431; request content và fields); RFC 9112 (*HTTP/1.1*: message syntax, framing, request-target); RFC 9113 (*HTTP/2*: field sections, framing, settings); RFC 9114 (*HTTP/3*: field sections, QUIC streams); RFC 9111 (*HTTP Caching*); RFC 3986 (*URI Generic Syntax*); RFC 9457 (*Problem Details for HTTP APIs*) và RFC 7578 (*multipart/form-data*). Với cấu hình cụ thể, phải đối chiếu tài liệu của **đúng phiên bản** Spring Boot, servlet container, CDN và reverse proxy đang triển khai.
