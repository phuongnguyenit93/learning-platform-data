# Authorization, User-Agent, correlation ID và header tùy chỉnh

> **Chương:** Yêu cầu HTTP  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ: từ URI, header, method và response đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Đối tượng:** Lập trình viên Java tích hợp API qua JDK `HttpClient`, Spring `RestClient` hoặc `WebClient`.

## 1. Header giúp một request “có ngữ cảnh” như thế nào?

HTTP request gồm method, đích yêu cầu, các **header fields** và phần nội dung (body) nếu có. Header mang metadata về cách xử lý request: nội dung mong muốn, danh tính để xác thực, thông tin về client, dấu vết xuyên dịch vụ và các thông số riêng được hai bên thỏa thuận.

Ví dụ một ứng dụng đồng bộ hóa kho gọi dịch vụ sản phẩm:

```http
GET /v1/products/42 HTTP/1.1
Host: catalog.example.test
Accept: application/json
Authorization: Bearer <access-token>
User-Agent: inventory-sync/1.4
X-Correlation-ID: 9db18bac-a6d0-42f2-94c8-8bcdbfc1724e
X-Tenant-ID: tenant-42
```

Ở đây:

- `Authorization` mang thông tin để **đích nhận** kiểm tra quyền truy cập.
- `User-Agent` tự mô tả phần mềm khởi tạo request, giúp chẩn đoán và tương thích vận hành.
- `X-Correlation-ID` cho phép nối log của nhiều thành phần thành một chuỗi xử lý.
- `X-Tenant-ID` là ví dụ **header tùy chỉnh**, chỉ có nghĩa khi API đích định nghĩa hợp đồng cho nó.
- `Accept` là header chuẩn về kiểu response mong muốn; `Host` là thành phần định tuyến HTTP/1.1, không phải thông tin xác thực.

Trong HTTP/1.1, các dòng `Tên: giá trị` là cách biểu diễn văn bản quen thuộc. HTTP/2 và HTTP/3 truyền header bằng định dạng khung và nén header; **ngữ nghĩa field vẫn cần được hiểu như HTTP**, không nên tự xây request bằng cách nối dòng CRLF vào một chuỗi.

Sau bài học này, bạn có thể chọn và gửi các header trên đúng phạm vi, phân biệt xác thực với định danh giám sát, xử lý an toàn khi request đi qua gateway/proxy hoặc retry, và kiểm thử header thật mà server nhận được.

## 2. Phân nhóm: header chuẩn, header ứng dụng và header theo từng hop

| Nhóm | Ví dụ | Chức năng | Điều phải lưu ý |
| --- | --- | --- | --- |
| Header request chuẩn | `Authorization`, `User-Agent`, `Accept`, `Content-Type`, `If-Match` | Ngữ nghĩa đã được chuẩn hóa | Hiểu đúng hợp đồng chuẩn; không dùng một field cho mục đích khác |
| Header quan sát | `traceparent`, `tracestate`, `X-Correlation-ID`, `X-Request-ID` | Liên kết dấu vết/log qua các dịch vụ | Correlation ID không chứng minh danh tính hay quyền truy cập |
| Header ứng dụng tự định nghĩa | `X-Tenant-ID`, `X-Client-Version`, `Idempotency-Key` khi API đích quy định | Mang metadata thỏa thuận giữa caller và server | Phải định nghĩa định dạng, nguồn tin cậy, giới hạn độ dài và chính sách forward |
| Header dành cho kết nối/từng hop | `Connection`, `TE` trong ngữ cảnh cụ thể, `Proxy-Authorization` | Điều khiển kết nối hoặc xác thực với proxy | Không tự chuyển tiếp mọi header qua gateway; HTTP/2 có quy tắc riêng |
| Header response liên quan | `WWW-Authenticate`, `Retry-After`, `Vary` | Server thông báo challenge, thời gian retry, nội dung dùng để biến thể cache | Đọc response để quyết định hành vi request tiếp theo |

**Tên header không phân biệt chữ hoa/chữ thường** về ngữ nghĩa: `authorization` và `Authorization` là cùng tên field. Trong HTTP/2, tên field được biểu diễn chữ thường. Không dựa vào cách viết hoa để phân biệt hai header; dùng API `HttpHeaders` hoặc builder của client.

**Giá trị header có quy tắc riêng theo từng field.** Không nên tự động gộp mọi giá trị lặp bằng dấu phẩy, vì có header không chấp nhận cách kết hợp đó. Chẳng hạn một request thông thường nên chỉ có một giá trị `Authorization` hợp lệ. Với metadata tùy chỉnh cần nhiều giá trị, API phải quy định rõ liệu dùng header lặp, danh sách phân tách hay định dạng có cấu trúc.

## 3. Authorization: credential dùng để truy cập tài nguyên

### 3.1. Cú pháp và vai trò

`Authorization` là request header thường dùng để gửi credential cho server đích, ví dụ:

```http
Authorization: Bearer eyJ...example...signature
```

Mẫu tổng quát là tên **authentication scheme** và thông tin xác thực theo scheme đó. Một số cơ chế thông dụng:

| Cơ chế | Ví dụ hoặc hình thức | Cân nhắc |
| --- | --- | --- |
| Bearer token | `Authorization: Bearer <token>` | Bất kỳ ai sở hữu token còn hiệu lực có thể sử dụng theo phạm vi token; phải bảo vệ kênh truyền và tránh ghi log |
| HTTP Basic | `Authorization: Basic <base64(username:password)>` | Base64 **không phải mã hóa bảo mật**; không dùng qua HTTP không được bảo vệ |
| Scheme ký request/challenge khác | Theo giao thức đối tác | Có thể yêu cầu nonce, timestamp, chữ ký, canonical request; không suy diễn từ Bearer |
| API key trong header riêng | Ví dụ `X-API-Key: <key>` nếu API yêu cầu | Không phải `Authorization` theo chuẩn trừ khi API thiết kế như vậy; vẫn là bí mật cần bảo vệ |
| mTLS | Chứng chỉ client trong bắt tay TLS | Xác thực cấp kết nối; có thể đi cùng credential cấp HTTP, không đồng nhất với `Authorization` |

Bearer token thường được cấp qua cơ chế OAuth hoặc nhà cung cấp danh tính, nhưng **token không nhất thiết phải là JWT**. Client không nên mặc định có thể tự xác minh/đọc claim của mọi token. Server hoặc gateway chịu trách nhiệm xác minh chữ ký hoặc introspection, hạn dùng, audience, scope và chính sách phân quyền theo hợp đồng.

**Bảo mật tối thiểu cho `Authorization`:**

1. Lấy token từ cơ chế quản lý credential phù hợp: credential provider, secret manager hoặc quy trình cấp token; không hard-code trong source.
2. Chỉ gửi token tới endpoint/authority đã được cho phép, qua HTTPS với xác minh chứng chỉ và hostname đúng.
3. Không ghi nguyên giá trị token vào log, trace, metric labels, exception, URL hoặc thông báo lỗi.
4. Không chia sẻ token giữa tenant/downstream nếu chưa chứng minh quyền và audience của nó phù hợp.
5. Không tự động chuyển tiếp token sang host khác sau redirect hoặc từ inbound request sang upstream không tin cậy.

### 3.2. 401, 403 và 407 trả lời ba câu hỏi khác nhau

```mermaid
sequenceDiagram
    participant App as Ứng dụng gọi
    participant Client as HTTP client
    participant Gateway as Gateway / Origin
    App->>Client: Gửi request + Bearer token
    Client->>Gateway: Authorization: Bearer ...
    alt Credential thiếu, hết hạn hoặc không hợp lệ
        Gateway-->>Client: HTTP 401 + WWW-Authenticate (khi phù hợp)
    else Đã nhận diện nhưng không đủ quyền theo chính sách
        Gateway-->>Client: HTTP 403
    else Có quyền
        Gateway-->>Client: HTTP 2xx
    end
    Client-->>App: Status / response hoặc ngoại lệ theo API client
```

| Quan sát | Thường có nghĩa gì? | Cách xử lý ứng dụng |
| --- | --- | --- |
| `401 Unauthorized` | Request thiếu hoặc không có credential hợp lệ theo challenge của tài nguyên đích | Kiểm tra `WWW-Authenticate`, nguồn credential, token hết hạn; có thể làm mới token có kiểm soát |
| `403 Forbidden` | Server hiểu yêu cầu nhưng từ chối đáp ứng theo quyền/chính sách | Kiểm tra scope, role, tenant, policy; retry y nguyên thường vô ích |
| `407 Proxy Authentication Required` | **Forward proxy** cần xác thực để chuyển tiếp | Cấu hình xác thực proxy riêng; không gửi bearer token của API vào `Proxy-Authorization` |

`WWW-Authenticate` là response header mô tả challenge của tài nguyên. `Proxy-Authenticate` dùng trong ngữ cảnh xác thực proxy. Không nhầm `Authorization` (đích) với `Proxy-Authorization` (proxy); một lời gọi qua proxy có thể cần hai loại credential khác nhau.

**401 không mặc định có nghĩa “thử lại vô hạn”.** Nếu token thật sự hết hạn và hệ thống hỗ trợ refresh, caller có thể lấy token mới rồi gửi lại **một cách giới hạn**, đồng thời xem xét khả năng request đã được xử lý hoặc tính idempotent trước khi phát lại body. Nếu token sai audience/scope, refresh lặp đi lặp lại không chữa được lỗi cấu hình.

### 3.3. Authorization qua nhiều tầng

Một chuỗi gọi có thể là:

```mermaid
flowchart LR
    A["Caller<br/>Bearer token A"] --> B["API Gateway<br/>xác minh token A"]
    B --> C["Service nội bộ<br/>xác minh ngữ cảnh"]
    C --> D["Downstream API<br/>có thể cần token B"]
```

Gateway có thể xác thực token ở điểm vào. Dịch vụ phía sau vẫn phải thực thi quyền truy cập theo ranh giới tin cậy của hệ thống. Nếu service gọi downstream khác, **không mặc định forward token A**; có thể cần token dành riêng cho downstream B hoặc cơ chế token exchange/delegation đúng hợp đồng.

Header `X-Tenant-ID` do client gửi chỉ là dữ liệu khai báo. Nếu server dùng nó để chọn tenant, phải đối chiếu với danh tính/quyền từ nguồn tin cậy; không cho phép caller tự thay header để truy cập dữ liệu tenant khác.

## 4. User-Agent: nhận diện loại client để vận hành

`User-Agent` cho biết thông tin tự khai về phần mềm đang gửi request. Giá trị ví dụ:

```http
User-Agent: inventory-sync/1.4
```

Nhiều ứng dụng chọn dạng **tên ứng dụng/phiên bản** ngắn, ổn định. Có thể thêm định danh môi trường hoặc liên hệ vận hành nếu chính sách tổ chức cho phép, nhưng không thêm thông tin cá nhân hoặc bí mật.

### 4.1. User-Agent hữu ích ở đâu?

- Phân tích khách hàng dùng API theo **loại phần mềm/phiên bản** khi điều tra một lỗi triển khai.
- Nhận diện ứng dụng tích hợp đã nâng bản mới hay chưa, đặc biệt khi API đối tác thay đổi hợp đồng.
- Hỗ trợ nhóm vận hành phân biệt luồng tự động từ dịch vụ nội bộ với các client phổ biến khác.
- Hỗ trợ một số dịch vụ áp dụng quy tắc tương thích công khai cho các client đã biết.

### 4.2. User-Agent không phải danh tính đáng tin cậy

Giá trị do client chủ động chọn có thể bị giả mạo, để trống hoặc bị gateway thay đổi. **Không dùng `User-Agent` để xác thực, phân quyền hoặc tin chắc nguồn request.** API cần auth, mTLS, policy gateway và các cơ chế an ninh phù hợp.

Đừng đưa vào User-Agent:

- Access token, mật khẩu, khóa API, session ID hoặc user ID.
- Hostname nội bộ, email nhân viên, thông tin máy cá nhân nếu không được phép công bố.
- Dữ liệu biến đổi theo từng request khiến metrics có quá nhiều nhãn (high cardinality).

Nên cấu hình giá trị User-Agent **cố định theo phiên bản client/service**, còn `X-Correlation-ID` là giá trị thay đổi theo request. Hai mục tiêu khác nhau nên dùng hai trường khác nhau.

## 5. Correlation ID: theo dấu một công việc xuyên dịch vụ

### 5.1. Tại sao cần một định danh chung?

Giả sử ứng dụng đặt hàng gọi API kho rồi API vận chuyển. Khi nhận lỗi `504`, chỉ nhìn log của một thành phần khó xác định mất thời gian ở đâu. **Correlation ID** cho phép tìm các bản ghi liên quan đến **cùng một công việc/luồng xử lý**.

```mermaid
sequenceDiagram
    participant U as Caller
    participant O as Order Service
    participant I as Inventory Service
    participant S as Shipping Service
    U->>O: POST /orders + X-Correlation-ID: corr-123
    O->>I: GET /stock + X-Correlation-ID: corr-123
    I-->>O: 200
    O->>S: POST /shipments + X-Correlation-ID: corr-123
    S-->>O: 503
    O-->>U: Lỗi nghiệp vụ / thông báo phù hợp
    Note over U,S: Tra log các dịch vụ theo corr-123
```

Trong tình huống thật, định danh có thể là UUID v4 hoặc một chuỗi được cấp theo chuẩn nội bộ. `corr-123` trên sơ đồ chỉ là ví dụ dễ đọc. Nếu nghiệp vụ có nhiều workflow con, nên quy định quan hệ giữa request ID, workflow ID và correlation ID, tránh gộp mọi khái niệm vào một trường.

### 5.2. Những phạm vi khác nhau

| Khái niệm | Phạm vi thường dùng | Ví dụ | Mục đích |
| --- | --- | --- | --- |
| **Request ID** | Một HTTP request hoặc một lần xử lý tại ingress | `X-Request-ID` | Tìm access log của một request |
| **Correlation ID** | Một luồng nghiệp vụ hoặc nhóm request liên quan | `X-Correlation-ID` | Ghép log nhiều dịch vụ cùng xử lý công việc |
| **Trace ID** | Một distributed trace | Trường `trace-id` trong `traceparent` | Liên kết các span của hệ thống tracing |
| **Span ID** | Một thao tác cụ thể trong trace | Trường `parent-id`/span ID | Biểu diễn quan hệ cha–con của các thao tác |
| **Idempotency key** | Một thao tác có side effect cần tránh xử lý lặp | `Idempotency-Key` theo hợp đồng API | Giúp server nhận ra lần thử lại cùng một thao tác |

Đây là **các khái niệm khác nhau**. Correlation ID dùng để tìm log không đảm bảo một POST chỉ được xử lý đúng một lần; muốn chống tạo giao dịch trùng cần **idempotency key và triển khai phía server**. Một span ID cũng không nên thay cho định danh công việc nếu span thay đổi ở mỗi hop.

### 5.3. Có nên dùng traceparent thay X-Correlation-ID?

`traceparent` thuộc **W3C Trace Context**, phục vụ trao đổi thông tin trace xuyên dịch vụ. Mẫu biểu diễn phiên bản `00` thường có cấu trúc:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Trường này không phải một UUID tùy ý: nó có phiên bản, trace ID, parent ID và flags theo định dạng quy định. `tracestate` mang ngữ cảnh tracing theo vendor và có quy tắc kích thước/định dạng riêng. Thông thường nên để **OpenTelemetry hoặc instrumentation của framework** tạo và propagate trace context; tránh tự chế chuỗi `traceparent`, vì dễ sai định dạng hoặc làm đứt liên kết span.

**Một hệ thống có thể giữ cả hai**:

- `traceparent`/`tracestate`: dữ liệu liên kết span trong hệ thống distributed tracing.
- `X-Correlation-ID`: một mã vận hành đơn giản, xuất hiện trong log, phản hồi hỗ trợ hoặc phiếu điều tra; cần quy định nhất quán trong toàn hệ thống.

Không phải mọi request có correlation ID đều có distributed trace được thu thập; tracing có thể sampling. Ngược lại, nếu đã có trace ID trong log và truy vấn tốt, có thể không cần header correlation tự đặt. Lựa chọn tùy năng lực quan sát của tổ chức.

### 5.4. Tạo, nhận và truyền correlation ID thế nào?

Một chính sách thực dụng:

1. **Tại ranh giới ingress tin cậy**, nếu request đã có correlation ID hợp lệ từ bên được phép, có thể giữ lại; nếu thiếu/không hợp lệ thì tạo định danh mới.
2. Giới hạn **độ dài, tập ký tự và nguồn tin cậy** của ID; đừng nhận chuỗi tùy ý từ Internet rồi dùng nó làm log key, path hoặc metric label.
3. Đặt ID vào **ngữ cảnh xử lý của công việc**, sử dụng khi tạo log, tracing và các request outbound liên quan.
4. Propagate sang những downstream được thỏa thuận tin cậy và có hỗ trợ header này. Nếu bên ngoài không chấp nhận header tùy chỉnh, vẫn giữ ID ở log nội bộ và trace.
5. Khi retry cùng một **lời gọi logic**, có thể giữ correlation ID chung để ghép lịch sử; phân biệt từng lần thử qua attempt number, span riêng hoặc request-attempt ID.
6. Không dùng correlation ID để chứng minh quyền truy cập, xác định tenant đáng tin cậy hay làm khóa idempotency nếu server không có hợp đồng rõ.

Lưu ý khi dùng `WebClient`: chuỗi reactive có thể đổi thread trong khi thực thi. **Không dựa vào `ThreadLocal` thông thường để propagate ID xuyên mọi bước bất đồng bộ.** Dùng Reactor Context hoặc cơ chế context propagation của framework/instrumentation và kiểm thử rõ việc truyền qua operator, scheduler và callback.

## 6. Header tùy chỉnh: chỉ có giá trị khi hợp đồng API quy định

API đôi khi yêu cầu metadata không có một header chuẩn tương ứng. Ví dụ:

```http
X-Tenant-ID: tenant-42
X-Client-Version: 1.4.0
Idempotency-Key: a24d8a27-0ccd-4f24-a50a-2b8058d9fe62
```

Tên `X-...` phổ biến trong các API cũ hoặc hợp đồng nội bộ, nhưng **không nên mặc định thêm tiền tố `X-` cho mọi field mới**; quy ước tiền tố này không còn là cách làm bắt buộc khi thiết kế field chuẩn. Quan trọng hơn tên gọi là hai phía thống nhất **ý nghĩa, định dạng, nguồn tạo, độ dài, có thể lặp hay không, bảo mật, retry và chính sách chuyển tiếp**.

### 6.1. Khi nào nên dùng header và khi nào không?

| Loại dữ liệu | Nơi phù hợp thường thấy | Lý do |
| --- | --- | --- |
| Credential cho API | `Authorization` hoặc header mà API quy định | Dùng theo auth scheme và cơ chế bảo vệ tương ứng |
| Kiểu response mong muốn | `Accept` | HTTP đã có field chuẩn |
| Định dạng request body | `Content-Type` | Áp dụng cho body, không phải query |
| Version/capability của client | `User-Agent` hoặc field API thỏa thuận | Phục vụ tương thích/quan sát |
| Correlation/tracing | `traceparent` hoặc correlation header thỏa thuận | Metadata xuyên các hop |
| ID của tài nguyên | URI path | Định danh resource trong hợp đồng REST/HTTP |
| Điều kiện lọc, tìm kiếm, phân trang | Query hoặc body theo hợp đồng | Là tham số của thao tác |
| Dữ liệu nghiệp vụ lớn hoặc có cấu trúc | Body JSON/form/multipart | Header không phải nơi chứa payload nghiệp vụ |
| Optimistic concurrency | `If-Match` cùng ETag nếu API hỗ trợ | Tránh tự đặt header thay cho cơ chế HTTP chuẩn |
| Yêu cầu xử lý idempotent theo hợp đồng | `Idempotency-Key` nếu server hỗ trợ | Server cần lưu và so sánh request cùng khóa |

Một số API đặt version trong path, query, `Accept` hoặc header riêng; không có một vị trí đúng cho mọi API. Tôn trọng hợp đồng đang tích hợp và thiết kế nhất quán với các endpoint.

### 6.2. Quy tắc kỹ thuật cho header tùy chỉnh

- **Tên hợp lệ:** dùng ký tự hợp lệ của HTTP field name; thực tế nên chọn chữ cái ASCII, chữ số và dấu gạch ngang. Tránh tên mơ hồ, ký tự trắng, dấu hai chấm trong tên hoặc tên bắt đầu `:` dành cho HTTP/2 pseudo-headers.
- **Giá trị hợp lệ:** không cho CR/LF hoặc ký tự điều khiển không hợp lệ vào header. HTTP client thường chặn, nhưng vẫn phải kiểm tra dữ liệu tại ranh giới đầu vào.
- **Kích thước:** gateway/proxy/server có thể đặt giới hạn kích thước header tổng hoặc từng field; gửi blob JSON lớn, JWT quá dài hoặc danh sách ID dài có thể gặp `400`, `431 Request Header Fields Too Large` hoặc lỗi từ gateway.
- **Multiplicity:** nếu field chỉ cho một giá trị thì đặt một lần; nếu hỗ trợ nhiều giá trị, định nghĩa chính xác quy tắc nối, thứ tự và parser. Header names không phân biệt hoa/thường.
- **Không tin mặc định:** client có thể gửi `X-Tenant-ID` hoặc `X-Role` giả; server phải xác minh thông tin với credential/identity tin cậy. Không dùng một header “nội bộ” làm bằng chứng an ninh nếu điểm vào không loại bỏ hoặc kiểm soát giá trị giả mạo.
- **Chuyển tiếp:** gateway phải có chính sách cho phép/chặn hoặc tái tạo một số header. Không tự động forward mọi header inbound sang mọi outbound API.
- **Cache và ký request:** nếu response thay đổi theo custom header, cần đánh giá `Vary` và cách cache áp dụng. Nếu API dùng chữ ký HTTP, phải tuân thủ canonicalization của đúng protocol, không tự thay case/thứ tự/value tùy ý.

**Header không phải nơi ẩn dữ liệu.** Dù dùng HTTPS, proxy/gateway có TLS termination vẫn có thể truy cập header theo vai trò; access log và tracing có thể ghi header nếu cấu hình thiếu lọc. Với dữ liệu nhạy cảm, cần chính sách redaction riêng.

### 6.3. Chú ý các header “trông giống metadata nhưng thuộc về kết nối”

Trong HTTP/1.1, `Connection` và những field được nó liệt kê là thuộc **hop hiện tại**, không tự động được chuyển tiếp đến hop sau. HTTP/2 không cho phép phần lớn connection-specific headers của HTTP/1.1. Vì vậy:

```text
Ứng dụng A -> Proxy B -> Máy chủ C
            hop 1       hop 2
```

Hai hop có thể có connection pool, phiên bản HTTP và TLS riêng. Hệ thống có thể **propagate** `X-Correlation-ID` theo hợp đồng, nhưng không dùng cùng cơ chế đó để forward `Connection` hoặc `Proxy-Authorization` tùy tiện.

## 7. Thực hành JDK HttpClient: đặt header đúng cho từng request

Ví dụ Java 11+ dùng JDK `HttpClient`. Endpoint và dữ liệu trong ví dụ là giả định; code chỉ minh họa cách xây lời gọi, không yêu cầu gửi request thật.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.UUID;

public final class CatalogApi {
    private static final String CORRELATION_HEADER = "X-Correlation-ID";

    // Tái sử dụng HTTP client; không tạo mới cho mỗi yêu cầu.
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public String fetchProduct(long productId, String accessToken,
                               String correlationId)
            throws IOException, InterruptedException {

        if (productId <= 0) {
            throw new IllegalArgumentException("Invalid product ID");
        }
        // Chỉ nhận correlation ID hợp lệ theo quy ước của ví dụ.
        String cid = correlationId != null
                && correlationId.matches("[A-Za-z0-9._-]{1,64}")
                ? correlationId
                : UUID.randomUUID().toString();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://catalog.example.test/v1/products/" + productId))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .setHeader("User-Agent", "inventory-sync/1.4")
                .setHeader("Authorization", "Bearer " + accessToken)
                .setHeader(CORRELATION_HEADER, cid)
                .GET()
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 200) {
            return response.body();
        }
        if (response.statusCode() == 401) {
            throw new IOException(
                    "Catalog authentication failed (correlation=" + cid + ")");
        }
        throw new IOException(
                "Catalog HTTP " + response.statusCode()
                + " (correlation=" + cid + ")");
    }
}
```

Giải thích ranh giới:

- **Ứng dụng** chịu trách nhiệm cung cấp token đang hợp lệ, quyết định có retry hay không và cách map lỗi sang nghiệp vụ. Không log `accessToken`.
- **`HttpRequest.Builder.header(...)`** thêm một giá trị; **`setHeader(...)`** thay giá trị cùng tên đã có trong builder. Chọn một cách nhất quán theo hợp đồng từng field.
- **`HttpClient`** có thể tái sử dụng kết nối; `connectTimeout` là thời gian kết nối mới, `HttpRequest.timeout` áp dụng cho yêu cầu theo hợp đồng JDK. Không thay thế deadline của toàn workflow qua nhiều lời gọi và retry.
- **`HttpClient.send()`** thường trả về `HttpResponse` cho HTTP 401/403/429/5xx; không mặc định ném ngoại lệ chỉ vì status là lỗi. Lỗi transport, timeout, ngắt thread được xử lý qua nhánh ngoại lệ.
- **Redirect đã tắt** nhằm tránh vô tình chuyển request kèm credential sang đích khác; nếu cần redirect, phải định nghĩa allowlist, phạm vi credentials và kiểm thử tình huống chuyển host.
- Kiểm tra correlation ID là ví dụ để giảm nguy cơ log injection, nhưng **định dạng hợp lệ không làm cho ID do bên ngoài cấp trở thành đáng tin**. Tại ingress cần chính sách cấp lại hoặc đánh dấu nguồn.

Trong sản phẩm thực tế, `accessToken` nên được lấy qua credential provider/token manager và quản lý hết hạn/refresh. Không đưa token vào exception, hoặc dùng token làm correlation ID.

## 8. Spring RestClient: tách header mặc định và header theo request

Trong ứng dụng Spring Framework 6.1+ có `RestClient`, những header **cố định theo ứng dụng** như `User-Agent` có thể cấu hình khi tạo client. Credential và correlation ID phải được xác định theo **từng request hoặc ngữ cảnh phù hợp**, đặc biệt khi gọi thay mặt nhiều tenant/user.

```java
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;

public final class SpringCatalogApi {
    private final RestClient rest = RestClient.builder()
            .baseUrl("https://catalog.example.test")
            .defaultHeader(HttpHeaders.USER_AGENT, "inventory-sync/1.4")
            .defaultHeader(HttpHeaders.ACCEPT, "application/json")
            .build();

    public String fetchProduct(long productId, String accessToken,
                               String correlationId) {
        return rest.get()
                .uri("/v1/products/{id}", productId)
                .headers(headers -> {
                    headers.setBearerAuth(accessToken);
                    headers.set("X-Correlation-ID", correlationId);
                })
                .retrieve()
                .body(String.class);
    }
}
```

**Đặc điểm cần chú ý:**

- `headers.setBearerAuth(accessToken)` xây giá trị `Authorization: Bearer ...`. Không truyền chuỗi đã có tiền tố `Bearer ` vào phương thức này.
- `defaultHeader` dành cho giá trị không đổi giữa các request. **Không đặt token hoặc correlation ID của một người dùng** làm default header trong một client dùng chung.
- `retrieve()` mặc định áp dụng xử lý status lỗi của Spring; nhiều HTTP 4xx/5xx được biểu diễn bằng ngoại lệ thay vì trả `String` như ví dụ JDK. Kiểm thử mapping `401`, `403`, `429`, `503` theo chính sách ứng dụng.
- Request factory phía dưới quyết định các chi tiết proxy, TLS, connection pool và timeout. Cần cấu hình rõ transport trong hệ thống triển khai; fluent API không bảo đảm tự có retry, tracing hoặc timeout đúng yêu cầu.

Ví dụ hiển thị cách đặt header; ở production cần validate `correlationId` tại ingress, áp timeout và xử lý lỗi trước khi gọi. Khi cần gắn header tự động, có thể dùng interceptor, nhưng interceptor phải biết scope của credential và chỉ propagate metadata được phép sang đúng downstream.

## 9. Spring WebClient: header trong một chuỗi reactive

`WebClient` hỗ trợ việc xây request qua API reactive. Tư duy về metadata không thay đổi: một `User-Agent` cố định có thể nằm ở builder, còn token/correlation ID thay theo request.

```java
import org.springframework.http.HttpHeaders;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveCatalogApi {
    private final WebClient web = WebClient.builder()
            .baseUrl("https://catalog.example.test")
            .defaultHeader(HttpHeaders.USER_AGENT, "inventory-sync/1.4")
            .build();

    public Mono<String> fetchProduct(long id, String accessToken,
                                     String correlationId) {
        return web.get()
                .uri("/v1/products/{id}", id)
                .headers(headers -> {
                    headers.setBearerAuth(accessToken);
                    headers.set("X-Correlation-ID", correlationId);
                    headers.set(HttpHeaders.ACCEPT, "application/json");
                })
                .retrieve()
                .bodyToMono(String.class);
    }
}
```

Ở đây `Mono` mô tả kết quả sẽ phát ra khi được subscribe; **không nên gọi `block()` tùy tiện trong event-loop reactive**. Nếu correlation ID được lấy tự động từ Reactor Context hoặc tracing context, logic lấy/ngữ cảnh phải phù hợp với **thời điểm subscription**. Ví dụ truyền tham số tường minh giúp nhìn thấy scope; khi thêm filter tự động cần kiểm thử context propagation trong callback, retry và scheduler.

`WebClient.retrieve()` cũng có cơ chế báo lỗi status theo Spring WebFlux. Nếu cần đọc chi tiết status/header trước khi phân loại lỗi, xem xét API `exchangeToMono` theo hợp đồng ứng dụng. Bản thân việc dùng reactive không làm credential an toàn hơn, cũng không tự tạo correlation ID chuẩn hoặc retry đúng.

### So sánh trách nhiệm giữa ba API

| Vấn đề | JDK `HttpClient` | `RestClient` | `WebClient` |
| --- | --- | --- | --- |
| Gắn header | `header` / `setHeader` | `header` / `headers`; `defaultHeader` | `header` / `headers`; `defaultHeader` |
| Bearer token | Tạo `Authorization: Bearer ...` theo hợp đồng | `HttpHeaders.setBearerAuth` thuận tiện | `HttpHeaders.setBearerAuth` thuận tiện |
| User-Agent cố định | Cấu hình trong từng `HttpRequest` hoặc wrapper | Có thể dùng `defaultHeader` | Có thể dùng `defaultHeader` |
| Correlation ID động | Builder cho từng request | Request headers/interceptor thích hợp | Request headers/filter với context propagation |
| 4xx/5xx mặc định | `send` trả status để ứng dụng xử lý | `retrieve` thường phát sinh exception | `retrieve` thường tạo error signal |
| Timeout, pooling, proxy | Theo JDK implementation và cấu hình client | Theo request factory/transport | Theo connector/transport |
| Kiểu kết quả | Đồng bộ `send` hoặc `CompletableFuture` | Đồng bộ | Reactive `Mono`/`Flux` |

**Không nên nhầm ví dụ minh họa với triển khai hoàn chỉnh:** mỗi phương án cần thêm hợp đồng lỗi, xác thực/token refresh, timeout/deadline, retry an toàn, logging/tracing và test với transport thật.

## 10. Những rủi ro bảo mật và vận hành thường bị bỏ qua

### 10.1. Rò rỉ header nhạy cảm qua log hoặc redirect

Không ghi đầy đủ mọi request headers vào log rồi chỉ xóa mật khẩu ở body. Các hệ thống APM, HTTP interceptor, reverse proxy hoặc gateway có thể ghi `Authorization`, `Proxy-Authorization`, `Cookie`, `X-API-Key` và custom secret header.

**Chính sách log đề xuất:**

- Cho phép log có chọn lọc: method, route template (không chứa PII), downstream name, status, latency, sanitized correlation/trace ID, số lần thử.
- Chặn hoặc mask giá trị credential, session cookie và các custom headers nhạy cảm ở **mọi tầng ghi log**.
- Không đưa token, toàn bộ JWT, địa chỉ email hoặc định danh người dùng vào metric tags; tránh bùng nổ cardinality và rò rỉ dữ liệu.
- Khi thực hiện redirect, đặc biệt **cross-origin**, xác minh HTTP client có gửi header nào sang host mới và có cần cấm redirect hay không.
- Khi gửi request qua proxy, xác định rõ proxy nào có thể nhìn thấy header sau TLS termination và nơi nào áp dụng redaction.

### 10.2. Header injection và nguồn không tin cậy

Đừng cho giá trị người dùng nhập hoặc header inbound không kiểm tra đi thẳng vào mọi outbound header. Một giá trị có CR/LF có thể gây ra lỗi xây request hoặc nguy cơ injection trong các thành phần xử lý kém. Thư viện HTTP hiện đại có kiểm tra cú pháp, nhưng vẫn cần **validation và giới hạn độ dài** ở ranh giới nghiệp vụ.

Ví dụ kẻ gửi request tự đặt:

```http
X-Tenant-ID: admin
X-Correlation-ID: fake-root
X-Role: superuser
```

Các header này **không có quyền tự chứng minh điều gì**. Gateway/server phải tái tạo thông tin đã xác thực hoặc đối chiếu với danh tính đáng tin cậy. Khi môi trường dùng `Forwarded` hoặc `X-Forwarded-For` để nhận diện IP client, chỉ tin chúng theo danh sách proxy tin cậy và chính sách chuẩn hóa ở ingress.

### 10.3. Retry, thay token và correlation ID

| Trường hợp | Khuyến nghị về header |
| --- | --- |
| Retry GET do `503` | Có thể giữ correlation ID của thao tác logic; tạo attempt/span riêng để phân biệt lần thử; giữ deadline tổng |
| Token hết hạn dẫn đến `401` | Sau khi refresh hợp lệ có thể phát request mới **có giới hạn** với credential mới; không retry vô hạn |
| POST tạo giao dịch nhưng mất response | Không mặc định phát lại; dùng `Idempotency-Key` nếu API hỗ trợ và tra cứu trạng thái khi cần |
| Gateway trả `429` | Xem `Retry-After` nếu có; áp backoff/jitter và giới hạn tổng số lần thử |
| Redirect tới domain khác | Không tự forward `Authorization`/custom secret; có chính sách allowlist và test |
| Service nhận request inbound và gọi API ngoài | Không sao chép tất cả inbound headers; chọn đúng credential và metadata cho downstream |

**Correlation ID không thay thế idempotency key.** Nếu server chưa triển khai lưu trạng thái theo `Idempotency-Key`, việc client tự thêm header đó không làm POST an toàn trước retry.

### 10.4. Header không bảo đảm an ninh xuyên toàn đường mạng

HTTPS bảo vệ kết nối TLS của từng đoạn. Nếu TLS kết thúc ở gateway rồi mở kết nối mới về upstream, gateway có thể đọc header theo vai trò. Cần xác định ranh giới tin cậy, xác minh chứng chỉ và cơ chế xác thực cho từng hop. Một header được giữ lại không có nghĩa caller biết chính xác server nào đã nhận nó, nhất là khi có reverse proxy, load balancer hoặc service mesh.

## 11. Xử lý lỗi HTTP: quan sát được nhưng không lộ bí mật

Giả sử request trả `401` từ gateway, `403` từ origin, hoặc `504` do gateway chờ upstream quá lâu. Header correlation giúp tìm các bản ghi liên quan, nhưng mã status **không luôn chứng minh** tầng nào tạo ra lỗi. Cần đối chiếu access logs, tracing và metadata của các hop.

| Triệu chứng | Nguồn có thể liên quan | Cách điều tra |
| --- | --- | --- |
| `401` sau deploy | Token thiếu/hết hạn, sai audience, gateway đổi policy | Kiểm tra challenge, cấu hình identity, thời gian hết hạn; log mã lỗi, không log token |
| `403` chỉ với một tenant | Phân quyền/tenant scope khác nhau | So sánh quyền từ nguồn đã xác thực, không chỉ `X-Tenant-ID` do client gửi |
| `407` trong mạng doanh nghiệp | Proxy outbound yêu cầu credential | Kiểm tra proxy config và `Proxy-Authenticate` |
| `429` tăng ở một client version | Rate limit hoặc client retry quá mạnh | Nhóm request theo User-Agent **đã sanitize**, downstream, status và retry count |
| `431` hoặc `400` khi thêm tracing/custom metadata | Header quá lớn, cú pháp sai, nhiều giá trị | Đo kích thước tổng header, giới hạn field, loại bỏ metadata thừa |
| Log không nối được giữa hai dịch vụ | ID bị thiếu, bị ghi đè, context không truyền | Kiểm tra cùng correlation ID và traceparent thực tế tại từng hop |
| Client nhận timeout nhưng origin vẫn xử lý | Một hop chậm hoặc phản hồi bị mất | Correlate request/attempt/span; đừng suy luận thao tác chưa thực hiện |
| Chỉ lỗi ở HTTP/2 | Header chứa field không hợp lệ với HTTP/2 hoặc khác transport | Kiểm tra pseudo-header, connection-specific field, cài đặt proxy và client |

**Để vận hành hiệu quả**, log nên có ít nhất: timestamp, tên downstream, route đã chuẩn hóa, method, status hoặc loại exception, latency, correlation/trace ID đã kiểm tra, attempt number. Metrics nên theo nhóm hữu hạn, tránh dùng mỗi correlation ID như một nhãn metric vì số lượng giá trị sẽ tăng không giới hạn.

## 12. Chiến lược kiểm thử header ở các tầng

Một test chỉ xác minh lệnh `builder.header(...)` được gọi là chưa đủ. Nên có test tại **HTTP server cục bộ** để quan sát header thực tế sau khi qua URI builder, interceptor/filter và transport.

### 12.1. Ma trận kiểm thử trọng tâm

| Tình huống | Kỳ vọng xác minh |
| --- | --- |
| Có access token hợp lệ | Server test nhận **đúng một** `Authorization: Bearer ...` tại endpoint dự định |
| Không có credential | Không tạo `Bearer null` hoặc token rỗng; trả lỗi cấu hình/xác thực rõ ràng |
| `401` có `WWW-Authenticate` | Tầng xử lý lỗi phân loại đúng; nếu refresh token thì thử lại có giới hạn |
| `403` | Không retry y nguyên vô ích; giữ ID để điều tra |
| `407` từ proxy test | Credential origin không bị chuyển sang `Proxy-Authorization` |
| User-Agent mặc định | Mọi request dự kiến có cùng tên/version, không chứa PII |
| Correlation ID hợp lệ ở ingress | Được giữ/propagate theo chính sách, xuất hiện trong log và downstream |
| ID thiếu, quá dài hoặc chứa CR/LF | Tạo lại hoặc từ chối theo quy định, không bị injection/log corruption |
| Hai request song song của hai tenant | Không lẫn token/correlation ID hoặc tenant header giữa hai request |
| Retry nhiều lần | Giữ ID logic, phân biệt attempt và không vượt deadline |
| Redirect sang host ngoài allowlist | Không lộ Bearer token hoặc custom secret |
| `X-Tenant-ID` giả mạo | Server không dùng header tự khai để vượt quyền |
| Header name khác case | Đọc đúng field theo ngữ nghĩa không phân biệt hoa/thường |
| Server giới hạn header size | Client xử lý `431` hoặc lỗi kết nối đúng cách |
| Proxy/gateway và HTTP/2 | Chỉ forward header được phép; không gửi connection-specific header sai |
| Logging/trace | Giá trị credential không xuất hiện trong log, metric hoặc span attributes |

Để tránh test không ổn định, dùng mock HTTP server hoặc proxy kiểm soát được, không phụ thuộc Internet ngoài. Unit test của adapter kiểm tra mapping lỗi; integration test cần kiểm tra header **trên wire** qua transport thật. Khi kiểm thử TLS/proxy, dùng chứng chỉ và credential test riêng, không bao giờ tắt xác minh TLS trong production.

### 12.2. Ví dụ test header bằng Java HttpServer

Test sau dùng `jdk.httpserver` để kiểm tra request thật nhận tại server cục bộ. Token `demo-only` chỉ là dữ liệu giả trong test; không sử dụng credential thực.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class RequestHeadersTest {
    @Test
    void sendsAuthUserAgentAndCorrelation() throws Exception {
        var seenAuth = new AtomicReference<String>();
        var seenAgent = new AtomicReference<String>();
        var seenCorrelation = new AtomicReference<String>();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/probe", exchange -> {
            var headers = exchange.getRequestHeaders();
            seenAuth.set(headers.getFirst("Authorization"));
            seenAgent.set(headers.getFirst("User-Agent"));
            seenCorrelation.set(headers.getFirst("X-Correlation-ID"));
            exchange.sendResponseHeaders(204, -1);
            exchange.close();
        });

        server.start();
        try {
            URI uri = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/probe");
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .header("Authorization", "Bearer demo-only")
                    .header("User-Agent", "test-client/1.0")
                    .header("X-Correlation-ID", "test-corr-001")
                    .GET()
                    .build();

            HttpResponse<Void> response = HttpClient.newHttpClient()
                    .send(request, HttpResponse.BodyHandlers.discarding());

            assertEquals(204, response.statusCode());
            assertEquals("Bearer demo-only", seenAuth.get());
            assertEquals("test-client/1.0", seenAgent.get());
            assertEquals("test-corr-001", seenCorrelation.get());
        } finally {
            server.stop(0);
        }
    }
}
```

Đây là test minh họa có **JUnit Jupiter** và module `jdk.httpserver` (nếu môi trường build yêu cầu khai báo module). Nó chưa kiểm tra TLS/proxy, lọc log, kiểm soát redirect hoặc context propagation; những tình huống đó cần test bổ sung ở tầng tích hợp tương ứng.

### 12.3. Bài thực hành: lỗi lẫn header giữa các tenant

Một ứng dụng Spring có service dùng chung cho hai tenant. Lập trình viên viết:

```java
RestClient shared = RestClient.builder()
        .baseUrl("https://partner.example.test")
        .defaultHeader("Authorization", "Bearer " + tokenForTenantA)
        .defaultHeader("X-Correlation-ID", currentRequestId)
        .build();
```

Sau đó service dùng `shared` cho cả tenant A và tenant B.

**Câu hỏi:**

1. Hai giá trị default trên có thể gây vấn đề gì khi tenant B dùng client?
2. Nên cấu hình header nào là **cố định** ở builder, header nào theo **từng request**?
3. Nếu gọi API qua gateway công ty và nhận `407`, có nên thay `Authorization` thành credential proxy không?
4. Khi request bị `503` và retry hai lần, nên giữ correlation ID nào và ghi attempt nào?
5. Viết ba test: ngăn rò token giữa tenant, không rò header khi redirect khác host, và bảo đảm log đã mask token.

**Gợi ý giải:** `User-Agent` có thể là default header nếu cùng version ứng dụng; token và correlation ID cần lấy từ **ngữ cảnh đúng của mỗi request**. `Proxy-Authorization` là credential riêng của forward proxy. Giữ correlation ID chung cho thao tác logic và đánh dấu attempt để dễ điều tra. Nếu muốn thay token khi `401`, áp chính sách refresh có giới hạn và bảo đảm không chuyển credential sang host ngoài ý muốn.

## 13. Checklist trước khi đưa header vào production

- [ ] `Authorization` sử dụng đúng scheme, đúng audience/scope và nguồn credential; không hard-code hay log token.
- [ ] Phân biệt `Authorization`, `Proxy-Authorization`, `WWW-Authenticate` và `Proxy-Authenticate`.
- [ ] `User-Agent` mô tả phần mềm/phiên bản ở mức vừa đủ, không chứa bí mật và không dùng làm cơ chế auth.
- [ ] Correlation ID có chính sách sinh, nhận, kiểm tra độ dài/ký tự, propagate, logging và retry nhất quán.
- [ ] Dùng `traceparent`/`tracestate` theo W3C Trace Context nếu có tracing; không tự bịa trace context hoặc đồng nhất trace ID với idempotency key.
- [ ] Mỗi header tùy chỉnh có hợp đồng về tên, định dạng, multiplicity, nguồn tin cậy, giới hạn, vòng đời và forwarding.
- [ ] Không chuyển mọi inbound header sang outbound API; xác minh tenant/role từ nguồn danh tính đáng tin.
- [ ] Không gửi credential tới host không được phép qua redirect; TLS và proxy được cấu hình/kiểm thử.
- [ ] Retry/refresh token có giới hạn, có deadline, tương thích tính idempotent của request.
- [ ] Kiểm tra 401/403/407/429/431/5xx và lỗi mạng; tách HTTP response lỗi khỏi timeout/kết nối lỗi.
- [ ] Header nhạy cảm được mask khỏi log, metrics, traces và ngoại lệ ở cả client lẫn gateway.
- [ ] Có integration test qua HTTP transport thật, concurrency test và test thông qua proxy/gateway khi kiến trúc yêu cầu.

**Ghi nhớ:** `Authorization` chứng minh quyền sử dụng tài nguyên theo cơ chế xác thực đã được chấp nhận; `User-Agent` là thông tin tự khai về phần mềm; **correlation ID** giúp ghép hoạt động và log, không cấp quyền; **header tùy chỉnh** chỉ mang ngữ nghĩa mà hai phía đã thỏa thuận và bảo vệ. Thiết kế HTTP client tin cậy đòi hỏi kiểm soát **header nào được tạo, cho ai, từ nguồn tin cậy nào, tồn tại trong bao lâu và qua những hop nào**.
