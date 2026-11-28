# Web application entry point

Web application entry point là điểm mà một yêu cầu, dữ liệu hoặc phiên làm việc có thể đi vào ứng dụng web và kích hoạt xử lý. Điểm vào thường là một URL kết hợp với HTTP method, nhưng cũng có thể là callback đăng nhập, webhook, kênh WebSocket, giao diện quản trị, API, điểm tải tệp hoặc một endpoint nội bộ được gọi bởi dịch vụ khác.

Trong quản lý attack surface, việc lập inventory các điểm vào giúp tổ chức biết ứng dụng nhận yêu cầu từ đâu, chức năng nào được phơi lộ, dữ liệu nào có thể đi vào, danh tính nào được chấp nhận và kiểm soát bảo mật được thực hiện ở lớp nào. Danh sách chỉ gồm domain hoặc trang chủ sẽ bỏ sót nhiều đường truy cập có ý nghĩa, chẳng hạn endpoint đổi mật khẩu, route quản trị, API phiên bản cũ, webhook và chức năng upload.

Một điểm vào cần được hiểu trong toàn bộ đường đi của request. Yêu cầu có thể đi qua DNS, CDN, WAF, load balancer, API gateway, reverse proxy, middleware, router, controller và các dịch vụ phía sau. Mỗi lớp có thể thay đổi host, path, header, danh tính hoặc cách định tuyến. Vì vậy, inventory phải liên kết điểm vào công khai với route thực tế và thành phần xử lý bên trong, đồng thời ghi nhận nguồn dữ liệu, owner và thời điểm xác minh.

## 1. Web application entry point là gì?

Entry point là giao diện mà qua đó một tác nhân bên ngoài hoặc một thành phần khác có thể yêu cầu ứng dụng thực hiện hành động hoặc tiếp nhận dữ liệu. Trong web application, điểm vào thường được xác định bởi một tổ hợp thuộc tính:

- **Host hoặc domain:** tên miền, subdomain hoặc virtual host tiếp nhận request.
- **Path hoặc route:** đường dẫn được router ánh xạ đến chức năng, ví dụ `/api/v1/orders/{orderId}`.
- **HTTP method:** GET, POST, PUT, PATCH, DELETE hoặc method khác được hỗ trợ.
- **Giao thức và kiểu nội dung:** HTTP/HTTPS, JSON, form data, multipart upload hoặc giao thức mở rộng.
- **Cơ chế xác thực:** anonymous, session cookie, bearer token, mutual TLS hoặc danh tính workload.
- **Quyền truy cập:** hành động và đối tượng mà caller được phép sử dụng.
- **Ngữ cảnh xử lý:** controller, handler, service, queue hoặc tài nguyên dữ liệu được tác động.

Ví dụ, `https://shop.example.test/orders/123` có thể hiển thị trang đơn hàng qua GET; `POST /api/v1/orders` tạo đơn hàng; `GET /api/v1/orders/{orderId}` đọc đơn hàng theo ID; và `POST /webhooks/payment` nhận sự kiện từ cổng thanh toán. Các request này có thể đi đến cùng một dịch vụ nhưng có caller, quyền, dữ liệu và rủi ro khác nhau.

Không nên đồng nhất một trang web với một entry point. Một trang có thể gọi nhiều API; một route có thể hỗ trợ nhiều method; một API gateway có thể định tuyến nhiều host hoặc path đến backend khác nhau. Ngược lại, nhiều URL có thể chỉ là alias hoặc route rewrite đến cùng một handler. Inventory cần ghi nhận ở mức đủ chi tiết để đánh giá từng hành vi và quyền truy cập.

## 2. Các nhóm điểm vào thường gặp

Một web application có nhiều loại giao diện. Khi lập inventory, nên phân nhóm để không bỏ sót chức năng ít được nhìn thấy trong luồng sử dụng thông thường.

| Nhóm | Ví dụ | Câu hỏi bảo mật chính |
|---|---|---|
| Trang web và route giao diện | Trang chủ, tìm kiếm, hồ sơ, giỏ hàng, trang thanh toán | Có dữ liệu đầu vào nào và nội dung nào được hiển thị theo người dùng? |
| Form và hành động người dùng | Đăng ký, đăng nhập, đổi email, cập nhật hồ sơ | Xác thực, CSRF, kiểm tra dữ liệu và xác minh quyền được thực hiện ở đâu? |
| API REST/HTTP | `/api/v1/orders`, `/api/users/{id}` | Caller nào được gọi, method nào được hỗ trợ và quyền được kiểm tra theo đối tượng ra sao? |
| GraphQL | `/graphql` với query, mutation và subscription | Operation nào được phép, giới hạn độ sâu/chi phí và quyền ở resolver như thế nào? |
| Webhook | Sự kiện thanh toán, giao hàng, CRM hoặc CI/CD | Chữ ký, timestamp, chống phát lại và xác minh nguồn được thực hiện thế nào? |
| Callback xác thực | OAuth/OIDC redirect URI, SAML ACS endpoint | `state`, nonce, chữ ký và liên kết phiên có được xác minh không? |
| Tải lên và tải xuống tệp | Avatar, tài liệu, báo cáo, export | Loại tệp, kích thước, lưu trữ, quyền truy cập và xử lý nội dung được kiểm soát ra sao? |
| Kết nối thời gian thực | WebSocket, Server-Sent Events | Danh tính và quyền có được kiểm tra khi mở kênh và trong từng message không? |
| Giao diện quản trị | Admin console, support portal, internal dashboard | Ai được truy cập, có yêu cầu truy cập đặc quyền và ghi nhận thao tác không? |
| Endpoint vận hành | Health, readiness, metrics, debug, diagnostics | Có lộ thông tin nội bộ hoặc cho phép hành động quản trị không? |
| Tích hợp máy-máy | Service callback, API đối tác, gRPC hoặc gRPC-Web | Danh tính workload, quyền và giới hạn caller được quản lý thế nào? |
| Tài nguyên tĩnh | JavaScript bundle, source map, file cấu hình công khai | Có vô tình chứa secret, endpoint nội bộ hoặc metadata nhạy cảm không? |

Các tài nguyên tĩnh thường không phải route xử lý nghiệp vụ, nhưng vẫn là phần bề mặt web cần rà soát. Chúng có thể tiết lộ cấu trúc ứng dụng, API path, tên môi trường hoặc thông tin build. Không đưa secret vào client-side bundle vì mọi nội dung được gửi xuống trình duyệt đều có thể được người dùng xem.

## 3. Nhìn entry point theo đường đi của request

Một request có thể đi qua nhiều thành phần trước khi đến handler. Sơ đồ dưới đây minh họa một đường đi phổ biến:

```mermaid
flowchart LR
    C[Browser hoặc API client] --> D[DNS]
    D --> E[CDN / WAF]
    E --> L[Load Balancer]
    L --> G[API Gateway / Reverse Proxy]
    G --> M[Middleware: session, auth, validation]
    M --> R[Router / Controller]
    R --> S[Application Service]
    S --> DB[(Database)]
    S --> Q[Queue / External Service]
```

Mỗi lớp có trách nhiệm khác nhau:

- DNS và CDN xác định nơi request được gửi đến, có thể kết thúc TLS hoặc cache nội dung.
- WAF và gateway có thể lọc request, áp dụng giới hạn tốc độ, xác thực hoặc định tuyến.
- Load balancer và reverse proxy chuyển tiếp request, có thể rewrite host/path hoặc thêm header.
- Middleware xử lý session, xác thực, kiểm tra CSRF, validation và logging trước khi gọi handler.
- Router/controller ánh xạ method và path đến chức năng cụ thể.
- Service layer thực hiện quy tắc nghiệp vụ và truy cập database, queue hoặc dịch vụ bên ngoài.

Không mặc định rằng một kiểm soát ở edge bảo vệ mọi đường đến backend. Nếu backend có thể được truy cập trực tiếp qua địa chỉ hoặc route khác, request có thể bỏ qua WAF hoặc gateway. Ngược lại, một route được khai báo trong ứng dụng có thể không thể tiếp cận từ Internet do gateway hoặc firewall giới hạn. Cần xác định cả đường đi dự kiến và đường đi thực tế.

## 4. Thiết kế inventory cho web entry point

Một bản ghi entry point nên đủ chi tiết để nhóm bảo mật trả lời ai có thể gọi, chức năng làm gì, dữ liệu nào bị tác động và kiểm soát nằm ở đâu. Nên dùng route template thay vì lưu một URL có giá trị động như `/orders/12345`.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Entry point ID, application ID, service ID | Liên kết với tài sản ứng dụng |
| Địa chỉ | Host/domain, base path, route template, API version | Xác định điểm vào |
| Request | HTTP method, content type, protocol, headers liên quan | Xác định hình thức gọi |
| Chức năng | Business purpose, handler/controller, operation name | Hiểu hành động được thực hiện |
| Caller | Public user, authenticated user, partner, service identity | Xác định ai hoặc hệ thống nào gọi được |
| Xác thực | Anonymous, session, OAuth/OIDC, API key, mTLS | Xác định danh tính được xác minh thế nào |
| Phân quyền | Role, scope, tenant, object-level policy | Xác định quyền được kiểm tra ở đâu |
| Dữ liệu | Input fields, output category, data classification | Đánh giá dữ liệu đi vào và đi ra |
| Exposure | Internet, partner, internal, admin-only, restricted | Hiểu phạm vi tiếp cận |
| Kiểm soát | CSRF, validation, rate limit, WAF, logging | Ghi nhận biện pháp bảo vệ |
| Phụ thuộc | Backend service, database, queue, third party | Theo dõi đường đi và tác động |
| Trách nhiệm | Business owner, technical owner, operations contact | Giao rà soát và xử lý |
| Trạng thái | Active, deprecated, retired, exception | Quản lý vòng đời |
| Bằng chứng | Source, observed_at, review date, change reference | Truy vết và đánh giá độ mới |

Ví dụ bản ghi cho một API tạo đơn hàng:

```yaml
entry_point_id: orders-api-create-v1
application: commerce-web
service: orders-api
host: api.example.test
route: /api/v1/orders
method: POST
protocol: HTTPS
content_type:
  - application/json
purpose: Create a customer order
caller:
  type: authenticated_customer
authentication: oauth2_access_token
authorization:
  policy: customer_can_create_own_order
  checks: [tenant_context, product_access, purchase_limits]
input_data:
  classification: confidential
  categories: [cart_items, shipping_address]
exposure: internet
controls:
  - schema_validation
  - rate_limit
  - audit_event
dependencies:
  - orders-service
  - orders-database
owner: commerce-platform
lifecycle_status: active
```

Các giá trị trong ví dụ chỉ minh họa. Schema thực tế cần chuẩn hóa tên trường, enum, ID và cách tham chiếu đến service catalog. Không lưu token, cookie, mật khẩu hoặc dữ liệu khách hàng thật trong inventory.

## 5. Thu thập điểm vào từ nhiều nguồn

Không có một nguồn đơn lẻ luôn chứa đầy đủ web entry point. Hãy kết hợp mã nguồn, cấu hình triển khai, tài liệu API, gateway và dữ liệu runtime.

| Nguồn | Có thể phát hiện | Giới hạn cần lưu ý |
|---|---|---|
| Router và controller trong mã nguồn | Route, method, handler, middleware, tham số | Có thể chứa route không được deploy hoặc thiếu cấu hình runtime |
| OpenAPI/Swagger | API path, method, schema, security scheme | Tài liệu có thể cũ hoặc không liệt kê endpoint nội bộ |
| GraphQL schema | Query, mutation, subscription, type và resolver | Một URL có thể chứa nhiều operation khác nhau |
| API gateway/ingress/reverse proxy | Public host, route, rewrite, auth policy, backend mapping | Có thể bỏ sót route được truy cập trực tiếp vào backend |
| CDN/WAF và access log | Request thực tế, host, path, method, status, source | Chỉ thấy lưu lượng đi qua điểm thu thập và trong thời gian lưu log |
| Frontend bundle và browser network | API được gọi từ trình duyệt, route và callback | Không thấy mọi API chỉ dành cho máy-máy hoặc quản trị |
| Identity provider | Login, redirect URI, logout, SSO và callback | Cần liên kết với ứng dụng và route thực tế |
| IaC và deployment manifest | Domain, listener, ingress, environment và policy | Cấu hình mong muốn có thể khác trạng thái đang chạy |
| Service catalog/CMDB | Owner, mục đích, phân loại và phụ thuộc | Thường không có đầy đủ route và method |
| Webhook/partner registry | Callback, đối tác, sự kiện và secret reference | Có thể tồn tại tích hợp ngoài luồng quản lý ứng dụng |

### Kết hợp static discovery và runtime evidence

Phân tích tĩnh giúp tìm route được khai báo trong router, controller, annotation, framework config và OpenAPI. Runtime evidence cho biết route nào thực sự được triển khai và có request đi qua. Cả hai đều có thể thiếu thông tin nếu đứng riêng.

Một route trong mã nguồn có thể không được deploy ở môi trường production; một endpoint cũ có thể vẫn tồn tại trong gateway sau khi code đã bị xóa; một route nội bộ có thể chỉ được gọi từ job định kỳ và không xuất hiện trong browser traffic. Đối chiếu các nguồn giúp phát hiện route mồ côi, endpoint chưa tài liệu hóa và khác biệt giữa cấu hình với runtime.

Không nên coi access log là danh sách đầy đủ. Endpoint ít được sử dụng, chỉ hoạt động trong quy trình khôi phục hoặc chỉ được gọi bởi một đối tác có thể không xuất hiện trong khoảng thời gian quan sát ngắn. Hãy ghi thời gian và phạm vi dữ liệu log khi đánh giá độ bao phủ.

## 6. Chuẩn hóa route, method và phiên bản API

Để inventory có thể so sánh, cần chuẩn hóa cách biểu diễn route. Ví dụ `/api/v1/orders/1001` và `/api/v1/orders/1002` thường là cùng route template `/api/v1/orders/{orderId}`. Không lưu từng ID thực tế thành một entry point riêng.

Các quy tắc chuẩn hóa nên thống nhất:

- Ghi hostname hoặc virtual host cùng route; cùng path trên hai domain khác nhau có thể có exposure và owner khác nhau.
- Lưu HTTP method riêng; GET và DELETE trên cùng path là hai hành vi khác nhau.
- Dùng tham số mẫu cho path động, ví dụ `{userId}`, `{orderId}` hoặc `{fileId}`.
- Phân biệt query parameter với path parameter và ghi các trường quan trọng theo schema.
- Ghi API version và trạng thái hỗ trợ; route v1 có thể còn tồn tại khi v2 đã phát hành.
- Chuẩn hóa trailing slash, chữ hoa/chữ thường và URL encoding theo cách router thực sự xử lý.
- Ghi route rewrite ở gateway và route nội bộ mà backend nhận được.
- Với route đa chức năng, ghi operation hoặc handler riêng nếu quyền và dữ liệu khác nhau.

Một endpoint có thể hỗ trợ nhiều content type. Ví dụ, `POST /files` có thể nhận `multipart/form-data`, trong khi `POST /api/v1/orders` nhận JSON. Content type ảnh hưởng cách parser xử lý dữ liệu và các kiểm soát đầu vào cần thiết.

## 7. Phân loại exposure và caller

Không nên phân loại một entry point chỉ bằng việc nó có public hostname hay không. Cần xác định ai có thể gửi request và từ vùng nào.

| Mức tiếp cận | Ví dụ | Điều cần xác minh |
|---|---|---|
| Internet-facing | Website, public API, OAuth callback | Có xác thực khi cần, phân quyền, rate limit và bảo vệ dữ liệu phù hợp không? |
| Partner-facing | Webhook hoặc API dành cho đối tác | Caller có được xác minh bằng credential/chữ ký và giới hạn theo đối tác không? |
| Internal | API chỉ dành cho mạng hoặc workload nội bộ | Backend có bị truy cập trực tiếp ngoài gateway không? Có kiểm tra danh tính workload không? |
| Administrative | Admin console, support tools, diagnostics | Có kiểm soát truy cập đặc quyền, MFA, audit và phân tách nhiệm vụ không? |
| Restricted | Endpoint chỉ dùng trong quy trình hoặc môi trường cụ thể | Có thể bị gọi qua đường khác hoặc từ môi trường không mong muốn không? |

Phân biệt caller con người với caller máy-máy. Một API nội bộ vẫn cần xác thực workload và phân quyền; vị trí mạng không chứng minh danh tính. Với đối tác, cần biết credential thuộc tổ chức nào, quyền có thể thực hiện, thời hạn và cách thu hồi.

## 8. Xác thực, phiên và luồng tài khoản

Các điểm vào liên quan đến danh tính thường có tác động cao vì chúng tạo, duy trì hoặc thay đổi quyền truy cập. Inventory nên ghi nhận toàn bộ luồng thay vì chỉ route đăng nhập.

Những route và hành động cần xem xét:

- Đăng ký, đăng nhập, logout và xác minh email.
- Khôi phục mật khẩu, đặt lại mật khẩu và đổi thông tin xác thực.
- Thiết lập, thay đổi và khôi phục MFA.
- OAuth/OIDC authorization, token, callback và revoke.
- SAML assertion consumer service (ACS) và Single Logout.
- Liên kết tài khoản, mời người dùng, thay đổi role và chuyển quyền sở hữu.
- Tạo API key, personal access token hoặc credential cho tích hợp.
- Đăng nhập quản trị, hỗ trợ khách hàng và tài khoản khẩn cấp.

Với mỗi luồng, ghi trạng thái xác thực trước và sau request, session hoặc token được tạo ở đâu, quyền nào thay đổi và sự kiện nào được ghi lại. Đặc biệt, endpoint khôi phục tài khoản có thể là con đường vượt qua kiểm soát đăng nhập thông thường nếu quy trình xác minh danh tính yếu.

Nếu ứng dụng dùng cookie để duy trì session, đánh giá thuộc tính `Secure`, `HttpOnly`, `SameSite`, thời hạn và cơ chế xoay vòng session. Với thao tác thay đổi trạng thái được trình duyệt gửi bằng cookie, xem xét CSRF protection. Với OAuth/OIDC, xác minh redirect URI, `state`, nonce và cách liên kết callback với phiên khởi tạo. CORS không thay thế xác thực hoặc phân quyền.

## 9. Dữ liệu đầu vào và hành vi xử lý

Một entry point có thể nhận dữ liệu qua nhiều vị trí. Inventory nên mô tả nhóm đầu vào để nhóm bảo mật biết dữ liệu nào cần validation, giới hạn và kiểm soát theo ngữ cảnh.

| Vị trí dữ liệu | Ví dụ | Kiểm soát cần xem xét |
|---|---|---|
| Path parameter | `/users/{userId}` | Kiểm tra định dạng và quyền trên đúng đối tượng |
| Query parameter | `?sort=createdAt&limit=20` | Allowlist giá trị, giới hạn số lượng và xử lý encoding |
| Request body | JSON, XML, form-urlencoded | Schema validation, giới hạn kích thước và kiểm tra nghiệp vụ |
| Header | Authorization, Content-Type, custom header | Xác minh token, parser, trust proxy và header do client kiểm soát |
| Cookie | Session ID, preference | Cookie flags, session lifecycle và CSRF |
| File upload | Ảnh, PDF, CSV, archive | Giới hạn kích thước, loại nội dung, tên file, storage và malware scanning |
| Webhook payload | Sự kiện từ đối tác | Chữ ký, timestamp, chống replay, schema và idempotency |
| Realtime message | WebSocket JSON event | Xác thực channel, phân quyền từng message, giới hạn kích thước và tốc độ |

Không chỉ ghi dữ liệu đầu vào. Cần biết handler có thể trả về dữ liệu gì, ghi vào đâu, kích hoạt hành động nào và gọi dịch vụ bên ngoài nào. Ví dụ, endpoint upload có thể lưu object vào storage rồi đưa message vào queue để xử lý; đường đi này tạo thêm điểm tin cậy và phụ thuộc.

### Upload và download

Đối với upload, ghi route, method, content type, giới hạn kích thước, loại tệp được chấp nhận, cách đặt tên, vị trí lưu, quyền truy cập và bước xử lý sau upload. Không dựa riêng vào phần mở rộng tên tệp hoặc MIME type do client gửi. File cần được xử lý trong vùng phù hợp và không tự động thực thi.

Đối với download, xác định người dùng có thể tải tệp nào, quyền được kiểm tra theo owner/tenant ra sao, URL có thể chia sẻ công khai hay có thời hạn và liệu response có chứa dữ liệu nhạy cảm. Endpoint export có thể tạo file lớn hoặc chứa nhiều bản ghi hơn một request xem thông thường.

## 10. API, GraphQL và giao diện thời gian thực

API có thể không có trang giao diện tương ứng nhưng vẫn là điểm vào quan trọng. Cần inventory route, method, operation, schema, auth requirement, rate limit và dependency.

Với REST API, ghi path template, method, version, request/response schema và kiểm soát theo tài nguyên. Kiểm tra các route quản trị hoặc phiên bản cũ còn được deploy. Không giả định rằng xác thực ở gateway đảm bảo handler luôn kiểm tra quyền đối tượng.

Với GraphQL, một endpoint như `/graphql` có thể cung cấp nhiều query, mutation và subscription. Inventory ở mức URL là chưa đủ; cần liên kết schema, operation quan trọng, resolver, quyền, giới hạn depth/complexity, pagination và introspection policy. Một query hợp lệ có thể kết hợp nhiều trường và tạo tải lớn nếu không có giới hạn phù hợp.

Với WebSocket, kiểm kê URL handshake, origin policy, cơ chế xác thực khi kết nối, quyền của channel và quy tắc kiểm tra từng message. Không chỉ xác minh người dùng lúc mở kết nối rồi mặc định mọi message sau đó đều hợp lệ; quyền có thể thay đổi trong thời gian session tồn tại.

Với Server-Sent Events (SSE), ghi endpoint mở stream, thời hạn kết nối, xác thực, dữ liệu phát ra và cách đóng/revoke stream khi session hết hiệu lực. Với gRPC-Web hoặc giao thức tương tự, ghi service/method và lớp proxy chuyển đổi.

## 11. Webhook và tích hợp bên thứ ba

Webhook là điểm vào mà một hệ thống bên ngoài gửi sự kiện đến ứng dụng. Chúng thường được gọi tự động, có thể chạy ngoài giờ và ít được quan sát qua browser traffic.

Inventory webhook nên có:

- Tên đối tác và hệ thống gửi.
- Host, route, method và content type.
- Loại sự kiện được chấp nhận.
- Cơ chế xác thực, chữ ký, timestamp và quản lý secret reference.
- Chống replay, idempotency và xử lý sự kiện trùng.
- Giới hạn tốc độ, kích thước payload và timeout.
- Dịch vụ, queue hoặc quy trình nghiệp vụ được kích hoạt.
- Owner hai phía, thời hạn tích hợp và quy trình thu hồi.

Không tin cậy địa chỉ IP nguồn như cơ chế xác thực duy nhất nếu nhà cung cấp có thể thay đổi hạ tầng. Chữ ký webhook cần được kiểm tra trên đúng payload và theo tài liệu của nhà cung cấp; timestamp và cơ chế chống replay giúp hạn chế việc gửi lại một sự kiện hợp lệ. Không ghi secret webhook trực tiếp vào inventory.

Đối với API outbound gọi nhà cung cấp, endpoint của nhà cung cấp không phải entry point inbound của ứng dụng, nhưng vẫn là một phần của bề mặt tích hợp và luồng dữ liệu. Hãy liên kết quan hệ outbound với route hoặc job kích hoạt để hiểu dữ liệu được gửi đi và quyền mà credential tích hợp mang lại.

## 12. Ranh giới tin cậy và luồng dữ liệu

Ranh giới tin cậy xuất hiện khi request chuyển từ một miền kiểm soát hoặc mức tin cậy sang miền khác. Trong web application, ranh giới có thể nằm giữa Internet và CDN, CDN và origin, gateway và backend, người dùng và tenant, ứng dụng và database, hoặc tổ chức và đối tác.

Với từng entry point, hãy xác định:

- Ai tạo request và danh tính được xác minh ở đâu?
- Header hoặc thông tin nào do proxy thêm, thông tin nào client có thể giả mạo?
- Dữ liệu đi qua những lớp nào và được biến đổi ở đâu?
- Quyền được kiểm tra ở gateway, middleware, handler hay service layer?
- Dữ liệu được ghi vào database, object storage, queue hoặc gửi đến bên thứ ba nào?
- Log có lưu đủ ngữ cảnh để truy vết nhưng tránh ghi token, cookie hoặc payload nhạy cảm không?

Ví dụ một luồng tải tệp:

```mermaid
flowchart LR
    U[Người dùng đã đăng nhập] --> W[Web upload endpoint]
    W --> V[Validation và authorization]
    V --> S[(Object Storage quarantine)]
    S --> Q[Scan/processing queue]
    Q --> P[File processing service]
    P --> C[(Approved file storage)]
    C --> D[Download endpoint]
    D --> U
    V --> A[Audit event]
```

Trong luồng này, upload endpoint cần kiểm tra người dùng có quyền gửi tệp vào đúng tenant hoặc hồ sơ không. File chưa được kiểm tra có thể được lưu ở vùng cách ly; dịch vụ xử lý cần quyền tối thiểu và giới hạn loại tệp; download endpoint cần kiểm tra quyền lại khi người dùng yêu cầu lấy tệp. Chỉ kiểm tra quyền ở thời điểm upload là chưa đủ vì quyền có thể thay đổi trước khi download.

## 13. Đánh giá kiểm soát tại từng entry point

Không có một kiểm soát đơn lẻ bảo vệ mọi route. Hãy đánh giá theo hành vi và dữ liệu của từng điểm vào.

| Kiểm soát | Câu hỏi rà soát |
|---|---|
| Authentication | Endpoint có cần xác thực không? Cơ chế có phù hợp với loại caller không? |
| Authorization | Có kiểm tra quyền theo action, object và tenant ở phía server không? |
| Input validation | Path, query, header, body và file có được xác thực theo schema và giới hạn không? |
| CSRF | Với session cookie, thao tác thay đổi trạng thái có cơ chế chống CSRF phù hợp không? |
| CORS | Origin nào được phép đọc response? Cấu hình có khớp nhu cầu và credential mode không? |
| Rate limiting | Có giới hạn theo caller, IP, token, route hoặc tài nguyên để tránh lạm dụng không? |
| Session/token | Token có scope, audience, expiry và cơ chế revoke phù hợp không? |
| Error handling | Response có lộ stack trace, query, internal path hoặc dữ liệu nhạy cảm không? |
| Logging/audit | Có ghi caller, route, action, kết quả và correlation ID mà không lưu secret không? |
| Dependency protection | Backend, queue và third party có xác thực và giới hạn quyền riêng không? |
| Security headers | Các header như CSP, HSTS, frame protection và content type được áp dụng phù hợp không? |

CORS là chính sách của trình duyệt quyết định trang web ở origin khác có thể đọc response hay không; nó không phải cơ chế xác thực caller và không thay thế authorization. WAF có thể chặn một số mẫu request nhưng không thay thế kiểm tra quyền trong ứng dụng. API gateway có thể xác thực token nhưng handler vẫn phải kiểm tra người gọi có quyền với đối tượng cụ thể hay không.

## 14. Ưu tiên rủi ro theo chức năng và tác động

Không phải entry point nào cũng có mức rủi ro như nhau. Ưu tiên dựa trên exposure, chức năng, danh tính, dữ liệu, quyền và hậu quả nếu bị lạm dụng.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Exposure | Internet, partner, internal hay admin-only? Có đường truy cập trực tiếp đến backend không? |
| Authentication | Có anonymous access? Luồng khôi phục hoặc callback có yếu hơn login chính không? |
| Authorization | Có thể truy cập dữ liệu người dùng/tenant khác hoặc thực hiện hành động vượt quyền không? |
| Input | Có nhận file, URL, truy vấn phức tạp hoặc payload lớn không? |
| Data | Có xử lý dữ liệu cá nhân, tài chính, credential hoặc dữ liệu nghiệp vụ nhạy cảm không? |
| Privilege | Handler có quyền quản trị, ghi dữ liệu, phát hành hoặc gọi hệ thống khác không? |
| Dependency | Request có kích hoạt queue, job, cloud API hoặc third-party integration không? |
| Abuse potential | Có thể bị dùng để dò tài khoản, spam, tạo chi phí hoặc gây cạn tài nguyên không? |
| Monitoring | Có audit event, cảnh báo và owner tiếp nhận bất thường không? |
| Business criticality | Endpoint có ảnh hưởng thanh toán, đăng nhập, vận hành hoặc phục hồi không? |

Những điểm vào thường cần xem xét sớm gồm login và password reset, admin console, upload, export, webhook, endpoint thay đổi quyền, API truy cập dữ liệu theo ID, debug/diagnostics và route cũ không còn owner. Một endpoint công khai được thiết kế đúng có thể chấp nhận được; một endpoint nội bộ với quyền rộng và không có kiểm soát danh tính vẫn có thể có rủi ro cao.

## 15. Xác minh entry point có phạm vi

Việc xác minh nên dựa trên tài liệu, cấu hình và kiểm thử an toàn được phê duyệt. Mục tiêu là xác nhận route tồn tại, hành vi mong đợi, caller và kiểm soát; không tự mở rộng sang khai thác hoặc truy cập dữ liệu thật.

Một kế hoạch xác minh nên ghi:

- Host, route, method, môi trường và owner.
- Tài khoản thử nghiệm, role và tenant được phép.
- Endpoint hoặc dữ liệu thử nghiệm được sử dụng.
- Request mẫu, content type, header và response metadata cần lưu.
- Giới hạn tốc độ, số request, thời gian và điều kiện dừng.
- Các hành động bị loại trừ như xóa dữ liệu, gửi thanh toán thật hoặc thay đổi quyền production.
- Người liên hệ và cách xử lý khi kết quả khác với dự kiến.

Các bước xác minh có thể gồm:

1. Đối chiếu route trong router, OpenAPI, gateway và service catalog.
2. Gọi endpoint health hoặc request đọc an toàn bằng tài khoản thử nghiệm.
3. Xác minh response, redirect, authentication requirement và security headers.
4. Dùng role được phê duyệt để kiểm tra quyền trong phạm vi dữ liệu thử nghiệm.
5. Kiểm tra log/audit event có ghi nhận đúng caller, route và action không.
6. So sánh kết quả với cấu hình dự kiến và ghi sai lệch.
7. Sau khắc phục, lặp lại phép thử phù hợp và cập nhật inventory.

Không dùng tài khoản thật của người khác, không thử credential hàng loạt, không tải xuống dữ liệu thật ngoài nhu cầu được duyệt và không gửi payload phá hoại. Nếu phát hiện dấu hiệu truy cập vượt quyền, dừng ở mức bằng chứng tối thiểu cần thiết và chuyển cho owner xử lý theo quy trình bảo mật.

## 16. Quản lý vòng đời và thay đổi route

Entry point thay đổi theo từng lần phát hành. Một route mới có thể được thêm vào backend nhưng chưa được cập nhật tài liệu; gateway có thể giữ route cũ; callback OAuth có thể tồn tại sau khi tích hợp đã ngừng; endpoint thử nghiệm có thể bị đưa vào production.

Những thay đổi cần theo dõi:

- Thêm hoặc xóa host, subdomain, route, method và API version.
- Thay đổi authentication, authorization, role, scope hoặc session policy.
- Thay đổi CORS, CSRF, rate limit, WAF rule hoặc gateway policy.
- Thêm webhook, callback URI, partner hoặc third-party integration.
- Thay đổi upload/download, file storage, export và data retention.
- Thay đổi GraphQL schema, WebSocket channel, SSE stream hoặc API operation.
- Thay đổi backend mapping, middleware, route rewrite và network exposure.
- Route deprecated, endpoint không còn owner hoặc ngoại lệ sắp hết hạn.

Với API và route được quản lý bằng code, đưa thay đổi vào pull request và cập nhật OpenAPI/service catalog cùng lúc. Có thể dùng kiểm tra tự động để so sánh route đã khai báo với tài liệu API và policy gateway. Với endpoint được cấu hình thủ công, lấy sự kiện audit từ gateway, identity provider và cloud platform.

Khi ngừng một route, xác minh không còn caller, callback, client cũ hoặc job định kỳ phụ thuộc. Thu hồi credential liên quan, xóa route khỏi gateway, cập nhật DNS hoặc redirect nếu cần và giữ lịch sử thay đổi theo chính sách. Không đánh dấu retired chỉ vì route không xuất hiện trong access log ngắn hạn.

## 17. Chỉ số quản lý web entry point

Chỉ số cần phản ánh inventory có đầy đủ và hỗ trợ xử lý rủi ro hay không.

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ route production có owner | Đo mức độ rõ ràng của trách nhiệm |
| Tỷ lệ API route có tài liệu hoặc schema | Đo mức độ mô tả giao diện |
| Số endpoint chưa được phân loại exposure | Phát hiện điểm vào chưa rõ phạm vi |
| Số route admin hoặc debug công khai | Theo dõi bề mặt có đặc quyền |
| Số endpoint không có authentication nhưng xử lý dữ liệu nhạy cảm | Phát hiện nguy cơ truy cập trái phép |
| Tỷ lệ route có authorization được xác minh | Đo mức độ kiểm soát quyền |
| Số webhook/callback không có owner hoặc ngày rà soát | Theo dõi tích hợp mồ côi |
| Số route deprecated vẫn nhận request | Phát hiện API cũ còn được sử dụng |
| Thời gian từ khi route mới xuất hiện đến khi được inventory | Đo độ trễ cập nhật |
| Thời gian khắc phục entry point phơi lộ sai | Đo hiệu quả giảm attack surface |

Mỗi chỉ số cần có phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không nên đặt mục tiêu giảm số route bằng mọi giá; ứng dụng cần giao diện để hoạt động. Mục tiêu là mọi entry point quan trọng có mục đích, owner, exposure và kiểm soát phù hợp.

## 18. Ví dụ thực hành: lập inventory điểm vào của ứng dụng thương mại

Một ứng dụng thương mại có website, API cho mobile app, tích hợp thanh toán và giao diện hỗ trợ khách hàng. Ban đầu, service catalog chỉ liệt kê `shop.example.test` và trang chủ. Nhóm bảo mật đối chiếu router, OpenAPI, gateway, identity provider, webhook registry và access log trong một khoảng thời gian đủ đại diện.

Nhóm tìm thấy các điểm vào chính:

| Entry point | Caller | Dữ liệu/hành động | Kiểm soát cần xác minh |
|---|---|---|---|
| `GET /products` | Public user | Đọc danh mục công khai | Validation query, cache policy, rate limit |
| `POST /api/v1/orders` | Customer đã đăng nhập | Tạo đơn hàng và địa chỉ giao | Token, quyền tenant, schema validation, audit |
| `GET /api/v1/orders/{id}` | Customer đã đăng nhập | Đọc đơn hàng | Kiểm tra owner của đúng order ID |
| `POST /webhooks/payment` | Payment provider | Cập nhật trạng thái thanh toán | Chữ ký, timestamp, replay protection, idempotency |
| `POST /account/password-reset` | Public user | Khởi tạo khôi phục tài khoản | Giới hạn tốc độ, token dùng một lần, thông báo an toàn |
| `POST /admin/reports/export` | Support/admin | Tạo file export | MFA, role, phạm vi dữ liệu, audit và download policy |
| `GET /internal/health` | Monitoring system | Trạng thái vận hành | Chỉ cho phép nguồn monitoring, không lộ thông tin nội bộ |

Đối chiếu cho thấy route export chỉ được bảo vệ bằng role `support`, nhưng một số tài khoản support có thể xuất dữ liệu rộng hơn phạm vi ticket đang xử lý. Nhóm ghi nhận đây là vấn đề phân quyền cần owner xác minh, bổ sung kiểm tra phạm vi đối tượng và audit event. Webhook thanh toán được bổ sung thông tin về chữ ký và chống replay; endpoint health được giới hạn theo nguồn monitoring. Inventory sau đó liên kết từng route với service, owner, dữ liệu và dependency để lần rà soát tiếp theo có thể nhận diện thay đổi.

## 19. Sai lầm thường gặp

- **Chỉ kiểm kê domain và trang chủ:** bỏ sót API, callback, webhook, upload, admin và endpoint vận hành.
- **Chỉ dựa vào OpenAPI:** bỏ qua route nội bộ, route cũ, callback hoặc endpoint không được tài liệu hóa.
- **Chỉ dựa vào access log:** không thấy route ít dùng, luồng khôi phục hoặc tích hợp chạy theo lịch.
- **Gộp mọi method vào một route:** bỏ qua khác biệt giữa đọc, tạo, sửa và xóa dữ liệu.
- **Coi xác thực là phân quyền:** người dùng đã đăng nhập vẫn có thể truy cập đối tượng hoặc hành động không thuộc quyền.
- **Coi CORS là kiểm soát truy cập:** CORS không xác thực caller và không thay thế authorization.
- **Tin rằng gateway bảo vệ backend:** bỏ sót đường truy cập trực tiếp đến origin hoặc service nội bộ.
- **Không inventory callback và webhook:** bỏ sót luồng máy-máy và credential tích hợp.
- **Bỏ qua route debug, health và admin:** endpoint phụ trợ có thể lộ thông tin hoặc quyền cao.
- **Không theo dõi route cũ:** API deprecated vẫn có thể nhận request và xử lý dữ liệu thật.
- **Lưu request/response thô không kiểm soát:** có thể làm lộ token, cookie hoặc dữ liệu khách hàng.

## 20. Checklist quản lý Web application entry point

- [ ] Đã liệt kê host, domain, subdomain và môi trường của ứng dụng.
- [ ] Đã thu thập route, method, API version và route rewrite ở gateway/backend.
- [ ] Đã phân loại trang web, form, API, GraphQL, webhook, callback, upload, realtime và admin.
- [ ] Mỗi entry point quan trọng có mục đích, caller, owner và trạng thái vòng đời.
- [ ] Authentication và authorization được mô tả riêng.
- [ ] Dữ liệu đầu vào, đầu ra và phân loại dữ liệu được ghi nhận.
- [ ] Đã xác định trust boundary và dependency phía sau từng điểm vào.
- [ ] Đã rà soát CSRF, CORS, validation, rate limit, session/token và logging theo ngữ cảnh.
- [ ] Backend không thể bị truy cập ngoài dự kiến để bỏ qua gateway/WAF.
- [ ] Webhook và callback có owner, cơ chế xác minh và quy trình thu hồi.
- [ ] Upload/download có giới hạn, quyền theo đối tượng và kiểm soát lưu trữ.
- [ ] Route admin, debug, health và API cũ được rà soát exposure.
- [ ] Kiểm thử entry point có phạm vi, tài khoản và dữ liệu thử nghiệm rõ ràng.
- [ ] Thay đổi route, method, policy và dependency được theo dõi.
- [ ] Route ngừng sử dụng được xác minh không còn caller và credential liên quan.

Quản lý Web application entry point hiệu quả đòi hỏi nhìn từng route trong ngữ cảnh caller, hành động, dữ liệu và đường đi đến backend. Khi inventory được liên kết với owner, trust boundary, kiểm soát và lịch sử thay đổi, tổ chức có thể nhận diện giao diện chưa được quản lý, ưu tiên gia cố chức năng quan trọng và giữ bề mặt web phù hợp với nhu cầu thực tế.
