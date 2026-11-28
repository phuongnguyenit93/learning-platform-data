# Lập inventory cho REST API

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao REST API là một phần quan trọng của bề mặt tấn công ứng dụng.
- Xác định phạm vi, nguồn dữ liệu và phương pháp khám phá REST API có kiểm soát.
- Chuẩn hóa API theo host, version, resource, path, method và operation.
- Ghi nhận authentication, authorization, input, output, dữ liệu nhạy cảm và dependency.
- Phân biệt API đang hoạt động, API legacy, endpoint ẩn, endpoint trùng và endpoint chưa xác minh.
- Thiết kế inventory có owner, bằng chứng, trạng thái, mức exposure và mức độ tin cậy.
- Dùng inventory để ưu tiên kiểm thử, phát hiện khoảng trống và quản lý thay đổi API.

## 1. Bối cảnh: vì sao cần inventory REST API?

REST API cho phép ứng dụng, dịch vụ và đối tác trao đổi dữ liệu thông qua các resource và HTTP method. Một sản phẩm có thể có API public cho khách hàng, API nội bộ giữa microservice, API quản trị, API dành cho mobile client và API tích hợp với vendor. Các endpoint này có thể được triển khai trên nhiều host, gateway, version và môi trường.

Nếu chỉ kiểm kê website hoặc domain, tổ chức chưa có bức tranh đầy đủ về các thao tác mà hệ thống thực hiện. Một API có thể đọc hồ sơ, thay đổi trạng thái đơn hàng, tạo giao dịch, tải file, cấp quyền, gửi webhook hoặc truy cập dữ liệu phía sau. Mỗi operation là một điểm tương tác cần được hiểu về danh tính, quyền, dữ liệu và dependency.

**REST API inventory** là danh mục có cấu trúc về các API mà tổ chức sở hữu hoặc được phép quản lý, bao gồm endpoint, method, mục đích, chủ sở hữu, môi trường, authentication, authorization, dữ liệu, dependency, exposure, trạng thái và bằng chứng xác minh.

Trong module SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, inventory REST API hỗ trợ:

- Xác định điểm vào và bề mặt tương tác thực tế của ứng dụng.
- Phân loại API public, partner, internal và management.
- Tìm endpoint thiếu tài liệu, version cũ và API không còn owner.
- Nối operation với dữ liệu, identity, service và trust boundary.
- Ưu tiên kiểm thử theo exposure, quyền, dữ liệu và business impact.
- Theo dõi API mới hoặc thay đổi sau mỗi lần release.

Inventory có giá trị khi có thể trả lời endpoint nào tồn tại, ai chịu trách nhiệm, ai được gọi, dữ liệu nào đi qua và bằng chứng nào chứng minh thông tin đó.

## 2. REST API và các thành phần cần kiểm kê

REST (Representational State Transfer) là phong cách kiến trúc sử dụng các resource, representation và giao thức HTTP. Trong thực tế, nhiều API được gọi là REST dù chỉ áp dụng một phần các ràng buộc REST. Khi lập inventory, tập trung vào giao diện HTTP và hành vi thực tế thay vì chỉ dựa vào nhãn sản phẩm.

### 2.1 API, resource, endpoint và operation

- **API:** giao diện cho phép client hoặc service tương tác với một hệ thống.
- **Resource:** đối tượng hoặc tập đối tượng được API quản lý, ví dụ customer, order, invoice hoặc payment.
- **Endpoint:** địa chỉ và đường dẫn dùng để truy cập một resource hoặc chức năng.
- **HTTP method:** hành động được yêu cầu trên endpoint, ví dụ GET, POST, PUT, PATCH hoặc DELETE.
- **Operation:** một tổ hợp cụ thể của host, path, method, version và hành vi nghiệp vụ.

Một path có thể hỗ trợ nhiều method với quyền và tác động khác nhau. Ví dụ, GET /orders/{orderId} đọc đơn hàng, PATCH /orders/{orderId} cập nhật một số trường, còn DELETE /orders/{orderId} có thể hủy hoặc xóa đơn theo policy. Inventory phải tách từng operation để đánh giá chính xác.

### 2.2 Các trường nhận diện API

| Thành phần | Ví dụ | Câu hỏi cần ghi nhận |
|---|---|---|
| Scheme/host | https://api.example.test | Host có thuộc tổ chức và scope không? |
| Base path | /v1 | API version được xác định ở đâu? |
| Resource path | /orders/{orderId} | Resource và định danh được biểu diễn thế nào? |
| Method | GET, POST, PATCH | Operation thực hiện hành động gì? |
| Content type | application/json | API nhận và trả representation nào? |
| Authentication | OAuth access token | Caller được xác thực ra sao? |
| Authorization | order:read, tenant ownership | Caller được phép thao tác trên resource nào? |
| Schema | Request/response fields | Input và output chứa dữ liệu gì? |
| Dependency | Order service, database | API gọi hoặc gửi dữ liệu tới đâu? |
| Exposure | Public, partner, internal | Những vùng mạng hoặc principal nào có thể truy cập? |

## 3. Xác định phạm vi inventory

Trước khi thu thập, thống nhất inventory cần bao phủ những API nào và quyền thu thập đến đâu.

### 3.1 Phân loại phạm vi

- **Public API:** được công bố cho người dùng hoặc ứng dụng bên ngoài.
- **Partner API:** chỉ dành cho đối tác hoặc nhà cung cấp đã tích hợp.
- **Internal API:** phục vụ giao tiếp giữa các dịch vụ hoặc ứng dụng nội bộ.
- **Management API:** dùng để quản trị, cấu hình, vận hành hoặc điều khiển nền tảng.
- **Mobile/backend API:** được ứng dụng mobile hoặc desktop client sử dụng.
- **Legacy API:** phiên bản cũ còn được duy trì hoặc có consumer chưa chuyển đổi.
- **Third-party API:** API do nhà cung cấp vận hành; cần ghi nhận dependency và điều kiện hợp đồng.

### 3.2 Xác định ranh giới

Ghi rõ:

1. Domain, hostname, IP, API gateway và load balancer thuộc scope.
2. Account, project, subscription, cluster hoặc environment liên quan.
3. API version và service owner.
4. Consumer nội bộ, client bên ngoài và đối tác.
5. Tài sản bên thứ ba, SaaS hoặc vendor không được phép kiểm thử.
6. Các operation có side effect cần loại trừ hoặc chỉ thực hiện trong môi trường thử nghiệm.

Không tự động đưa API của vendor vào phạm vi kiểm thử chỉ vì API đó xuất hiện trong cấu hình ứng dụng. Với API bên ngoài, có thể ghi nhận tên, host, mục đích, dữ liệu trao đổi và owner nội bộ; mọi tương tác chủ động phải tuân thủ quyền và điều khoản của nhà cung cấp.

## 4. Nguồn dữ liệu để khám phá REST API

Inventory tốt được xây dựng từ nhiều nguồn. Mỗi nguồn có độ bao phủ và giới hạn khác nhau.

### 4.1 API specification

OpenAPI/Swagger thường mô tả server, path, method, parameter, request body, response, schema, security scheme và tag. Đây là nguồn tốt để hiểu thiết kế dự kiến và tạo baseline.

Tuy nhiên, spec có thể thiếu endpoint mới, chưa xóa route cũ hoặc khác với runtime. Ghi lại phiên bản, thời điểm cập nhật và repository sở hữu spec. Không coi mọi operation trong tài liệu là đang hoạt động.

### 4.2 API gateway và reverse proxy

Gateway configuration có thể cung cấp hostname, route, method, backend service, authentication policy, quota, rate limit và transformation. Access log giúp xác định operation được sử dụng và tần suất quan sát.

Log có thể không bao phủ traffic đi thẳng tới service, traffic nội bộ hoặc request bị xử lý ở lớp khác. Cần ghi rõ gateway nào được quan sát và thời gian dữ liệu.

### 4.3 Application code và route configuration

Route registration, controller, router, middleware và schema trong source code có thể chỉ ra endpoint được triển khai. Đối chiếu branch/release với phiên bản thực tế đang chạy. Code có thể chứa route không được deploy hoặc feature flag chưa bật.

### 4.4 Browser, mobile client và integration

Luồng thao tác bằng tài khoản test có thể phát hiện API mà người dùng thực sự gọi. Mobile app, desktop client, webhook và service integration có thể sử dụng endpoint không xuất hiện trong web frontend.

Chỉ phân tích client và host thuộc phạm vi được phép. Không gửi request tới endpoint vendor hoặc endpoint chưa xác nhận scope.

### 4.5 DNS, certificate và service catalog

DNS và certificate giúp xác định host/API domain; service catalog cung cấp owner, purpose, criticality và dependency. Những nguồn này hỗ trợ nối host với dịch vụ nhưng không tự chứng minh endpoint đang hoạt động.

### 4.6 Runtime telemetry

Access log, tracing, WAF log, service mesh telemetry và application metrics giúp xác minh operation thực tế. Cần kiểm soát quyền truy cập, che dữ liệu nhạy cảm và xác định cửa sổ quan sát.

### 4.7 Cloud và container configuration

Load balancer, ingress, API gateway, service mesh, Kubernetes Service và deployment manifest có thể cho biết cách API được công bố và backend được định tuyến. Đối chiếu cấu hình khai báo với trạng thái runtime để phát hiện drift.

## 5. Quy trình lập inventory REST API

1. **Xác định scope:** liệt kê host, service, environment, account, version và ngoại lệ.
2. **Thu thập nguồn:** lấy spec, route code, gateway configuration, log, service catalog và client traffic được phép.
3. **Chuẩn hóa:** thống nhất host, base path, version, path template, method và content type.
4. **Tách operation:** mỗi tổ hợp method/path/version có bản ghi riêng nếu hành vi hoặc policy khác nhau.
5. **Mô tả mục đích:** xác định resource, business action, consumer và owner.
6. **Phân loại truy cập:** ghi authentication, role, scope, tenant và object-level authorization.
7. **Phân loại dữ liệu:** ghi input, output, data classification và nơi dữ liệu tiếp tục đi tới.
8. **Nối dependency:** xác định gateway, service, database, queue, storage và vendor liên quan.
9. **Xác minh runtime:** kiểm tra endpoint trong môi trường và thời gian được phép.
10. **Đánh dấu lifecycle:** active, deprecated, inactive candidate, unknown hoặc out of scope.
11. **Đánh giá exposure và rủi ro:** ưu tiên API public, quyền cao, dữ liệu nhạy cảm và operation có side effect.
12. **Lưu bằng chứng và owner:** ghi source, timestamp, confidence và người chịu trách nhiệm.
13. **Đối soát định kỳ:** cập nhật inventory sau release, thay đổi gateway, migration và decommission.

~~~mermaid
flowchart TD
    A[Scope và owner] --> B[Spec / Code / Gateway / Client / Logs]
    B --> C[Chuẩn hóa host, version, path, method]
    C --> D[Tách operation và gắn resource]
    D --> E[Authn, authz và data classification]
    E --> F[Dependency và exposure]
    F --> G[Runtime verification]
    G --> H[Inventory có evidence và lifecycle]
    H --> I[Review, ưu tiên và theo dõi drift]
~~~

## 6. Chuẩn hóa định danh API

Nếu không có quy tắc định danh, cùng một operation có thể xuất hiện thành nhiều bản ghi hoặc các API khác nhau bị gộp nhầm.

### 6.1 Khóa định danh gợi ý

Một định danh operation có thể dựa trên:

- API/service ID.
- Environment.
- Host hoặc gateway identity.
- API version.
- HTTP method.
- Path template.

Ví dụ khóa logic:

~~~text
orders-api | production | api.example.test | v1 | GET | /orders/{orderId}
~~~

Không dùng giá trị cụ thể như order ID hoặc customer ID làm định danh endpoint. Path template giúp gom các request tới cùng một route mà không lưu dữ liệu nghiệp vụ.

### 6.2 Chuẩn hóa path và parameter

- Chuẩn hóa dấu slash, casing và cách biểu diễn path theo quy tắc của hệ thống.
- Thay giá trị định danh động bằng placeholder, ví dụ /customers/{customerId}.
- Giữ nguyên method vì cùng path có thể thực hiện các hành động khác nhau.
- Ghi query parameter theo tên, kiểu, required/optional và mục đích.
- Không lưu giá trị token, session, email hoặc dữ liệu cá nhân vào inventory.
- Ghi version trong URL, header hoặc gateway mapping.
- Phân biệt endpoint redirect, alias và canonical route.

### 6.3 API version

Version có thể xuất hiện trong path (/v1), header, media type hoặc cấu hình gateway. Ghi rõ cách version được chọn, thời điểm phát hành, trạng thái hỗ trợ và ngày dự kiến ngừng.

API version cũ có thể vẫn được mobile client, đối tác hoặc batch job sử dụng. Trước khi đánh dấu deprecated hoặc xóa, xác minh consumer, traffic, owner và kế hoạch migration.

## 7. Ghi nhận HTTP method và tác động nghiệp vụ

| Method | Ngữ nghĩa thường gặp | Điểm cần inventory |
|---|---|---|
| GET | Đọc representation của resource. | Dữ liệu trả về, lọc, phân trang và authorization. |
| POST | Tạo resource hoặc thực hiện action. | Side effect, idempotency, validation và quyền tạo. |
| PUT | Thay thế representation của resource. | Phạm vi trường bị thay thế và quyền cập nhật. |
| PATCH | Cập nhật một phần resource. | Field-level authorization và mass assignment. |
| DELETE | Xóa hoặc đánh dấu xóa resource. | Khả năng khôi phục, cascade và quyền xóa. |
| HEAD | Lấy metadata tương tự GET, không có response body. | Thông tin metadata bị lộ và policy truy cập. |
| OPTIONS | Công bố method hoặc capability theo cấu hình. | CORS và method được phép. |

Method không tự quyết định mức rủi ro. GET có thể lộ dữ liệu nhạy cảm; POST có thể tạo giao dịch; PATCH có thể thay đổi trường quản trị; DELETE có thể ảnh hưởng nhiều bản ghi qua cascade. Inventory phải ghi hành vi nghiệp vụ và side effect, không chỉ tên method.

## 8. Authentication và authorization

### 8.1 Authentication

Ghi nhận cách API xác định caller:

- Anonymous/public access.
- Session cookie.
- OAuth 2.0 hoặc OpenID Connect access token.
- API key.
- Mutual TLS.
- Service identity hoặc workload identity.
- Cơ chế xác thực riêng của hệ thống.

Với token, ghi loại token, issuer, audience, scope, expiry và cơ chế thu hồi ở mức mô tả. Không ghi giá trị token hoặc secret vào inventory.

### 8.2 Authorization

Ghi nhận quyền được kiểm tra ở các cấp:

- **Function-level:** caller có được phép thực hiện chức năng không?
- **Object-level:** caller có được phép thao tác trên resource cụ thể không?
- **Field-level:** caller có được đọc hoặc sửa từng trường không?
- **Tenant-level:** caller có bị giới hạn trong tenant của mình không?
- **Property/state-level:** thao tác có phù hợp trạng thái hiện tại của resource không?

API có authentication vẫn có thể thiếu authorization. Ví dụ, một user đã đăng nhập có thể thay orderId trong path để xem đơn hàng của người khác nếu server chỉ kiểm tra token mà không kiểm tra quyền sở hữu.

### 8.3 Ma trận quyền

| Operation | Anonymous | Customer | Support | Admin |
|---|---|---|---|---|
| GET /products | Có | Có | Có | Có |
| GET /orders/{orderId} | Không | Đơn của mình | Theo policy | Theo policy |
| POST /orders | Không | Có | Theo workflow | Có |
| PATCH /orders/{orderId} | Không | Trường được phép | Theo policy | Theo policy |
| GET /admin/audit-events | Không | Không | Giới hạn | Có |

Đây là ví dụ minh họa. Owner phải xác nhận ma trận thực tế, kể cả trường hợp service-to-service và quyền hỗ trợ. Không mặc định admin được đọc mọi dữ liệu hoặc support được vượt mọi tenant boundary.

## 9. Inventory input, output và data classification

Mỗi operation cần ghi loại dữ liệu đi vào và đi ra:

| Vị trí | Thông tin cần mô tả | Rủi ro cần xem xét |
|---|---|---|
| Path parameter | Resource ID, tenant ID, slug. | IDOR/BOLA, tenant confusion, enumeration. |
| Query parameter | Search, filter, sort, pagination. | Injection, excessive data exposure, resource exhaustion. |
| Header | Authorization, tenant context, trace ID. | Trusting header do client kiểm soát, token leakage. |
| Cookie | Session và preference. | Session theft, CSRF, scope sai. |
| Request body | JSON/XML/form và field. | Validation, mass assignment, business rule bypass. |
| File | Upload/import và metadata. | File parsing, malware, storage exposure. |
| Response body | PII, financial, internal metadata. | Excessive data exposure, cross-tenant disclosure. |
| Error response | Error code, stack trace, internal detail. | Information disclosure. |

Phân loại dữ liệu theo policy của tổ chức, ví dụ public, internal, confidential, restricted hoặc các mức tương đương. Ghi loại dữ liệu và mục đích xử lý, không sao chép payload thật nếu không cần.

Đặc biệt chú ý API trả nhiều trường hơn giao diện sử dụng. Client ẩn một field không có nghĩa server đã bảo vệ field đó.

## 10. Xác định dependency và trust boundary

Một REST API thường là lớp trung gian giữa client và các dịch vụ khác. Ghi lại:

- API gateway hoặc reverse proxy.
- Identity provider và token validation service.
- Application service và service identity.
- Database, cache, search index và object storage.
- Message broker, event bus và background worker.
- Webhook, callback và vendor API.
- Logging, monitoring và analytics.

Với mỗi quan hệ, ghi source, destination, protocol, identity, loại dữ liệu, mục đích và ranh giới tin cậy. Xác định nơi xác thực token, kiểm tra quyền, validate input, mã hóa dữ liệu và ghi audit.

~~~mermaid
flowchart LR
    C[Client] --> G[API Gateway]
    G --> A[REST API]
    A --> I[Identity Provider]
    A --> O[Order Service]
    O --> D[(Orders DB)]
    O --> P[Payment Service]
    O --> Q[Message Broker]
    Q --> W[Notification Worker]
    W --> V[Email/SMS Provider]
~~~

Sơ đồ là mô hình tham khảo. Khi lập inventory thực tế, xác minh từng kết nối bằng API spec, cấu hình, service catalog, trace hoặc bằng chứng runtime. Không suy ra quyền truy cập chỉ từ sơ đồ kiến trúc.

## 11. Case study: lập inventory cho REST API quản lý đơn hàng

### 11.1 Bối cảnh

Một doanh nghiệp có ứng dụng quản lý đơn hàng cho khách hàng và nhân viên hỗ trợ. Frontend gọi REST API qua API gateway. Backend gồm Order Service, Customer Service, Payment Service và Notification Worker.

Thông tin do owner cung cấp:

- API public: api.shop.example.test.
- API quản trị nội bộ: admin-api.shop.internal.
- API version hiện tại: v1.
- Môi trường: production và staging.
- Consumer: web frontend, mobile app, support console và một số job nội bộ.
- Dữ liệu: customer profile, địa chỉ giao hàng, đơn hàng, giao dịch và audit event.
- Tài khoản kiểm thử: hai customer test và một support test trong staging.

Phạm vi inventory là hai API do doanh nghiệp quản lý. Payment provider và email/SMS provider chỉ được ghi nhận như dependency; không kiểm thử trực tiếp các endpoint của họ.

### 11.2 Thu thập nguồn

Nhóm thực hiện:

1. Lấy OpenAPI spec từ repository được owner xác nhận.
2. Lấy route mapping và gateway configuration cho staging.
3. Dùng tài khoản customer test để duyệt luồng xem sản phẩm, tạo đơn và xem trạng thái.
4. Dùng support test để duyệt chức năng tra cứu và cập nhật theo policy.
5. Đối chiếu access log staging trong cửa sổ kiểm thử.
6. Nối operation với service, database và provider qua service catalog.
7. Ghi lại khác biệt giữa spec, route code và runtime.

Không gửi request tới production trong bài tập này; mọi kiểm tra chủ động diễn ra trên staging theo scope được phê duyệt.

### 11.3 Danh mục operation mẫu

| ID | Method và path | Mục đích | AuthN/AuthZ | Dữ liệu chính | Owner/service |
|---|---|---|---|---|---|
| API-001 | GET /v1/products | Danh sách sản phẩm | Public; dữ liệu công khai | Product metadata | Catalog Service |
| API-002 | GET /v1/products/{productId} | Chi tiết sản phẩm | Public; dữ liệu công khai | Product detail | Catalog Service |
| API-003 | POST /v1/orders | Tạo đơn hàng | Customer token; customer context | Địa chỉ, item, đơn hàng | Order Service |
| API-004 | GET /v1/orders | Liệt kê đơn của caller | Customer token; tenant/owner filter | Order summary | Order Service |
| API-005 | GET /v1/orders/{orderId} | Xem một đơn hàng | Customer token; object ownership | Order detail | Order Service |
| API-006 | PATCH /v1/orders/{orderId} | Cập nhật thông tin được phép | Customer token; state/field policy | Địa chỉ, ghi chú | Order Service |
| API-007 | POST /v1/orders/{orderId}/cancel | Hủy đơn | Customer token; state policy | Order state | Order Service |
| API-008 | GET /v1/orders/{orderId}/invoice | Tải hóa đơn | Customer token; ownership | Invoice file | Document Service |
| API-009 | GET /v1/support/orders/{orderId} | Tra cứu cho support | Support token; case assignment | Order và customer metadata | Support API |
| API-010 | GET /v1/admin/audit-events | Xem audit event | Admin role; privileged scope | Audit metadata | Admin API |

Bảng là inventory minh họa, không phải danh sách endpoint của một hệ thống thật. Khi áp dụng, thay thế bằng dữ liệu có bằng chứng từ ứng dụng thuộc scope.

### 11.4 Mô tả chi tiết một operation

Ví dụ API-005:

| Trường | Giá trị mẫu |
|---|---|
| Operation ID | API-005 |
| Service | Order Service |
| Environment | Staging |
| Host | api-staging.shop.example.test |
| Method/path | GET /v1/orders/{orderId} |
| Purpose | Trả chi tiết đơn hàng |
| Consumer | Web frontend, mobile app |
| Authentication | OAuth access token |
| Authorization | Customer chỉ đọc đơn thuộc mình; support theo case assignment |
| Input | orderId trong path |
| Output | Order summary, line items, trạng thái và địa chỉ đã mask theo policy |
| Data classification | Confidential |
| Dependency | Order DB, Customer Service |
| Exposure | Public qua API gateway |
| Logging | Request ID, principal ID, result code; không log access token |
| Owner | Order Service team |
| Evidence | OpenAPI spec, gateway route, staging request test và access log |
| Lifecycle | Active |
| Confidence | Confirmed |

### 11.5 Xác minh authorization bằng dữ liệu giả

Owner tạo hai customer test A và B, mỗi người có một order giả. Trong staging:

1. Customer A đăng nhập và đọc order của A; request phải thành công.
2. Customer A thử đọc order test của B theo test case đã được phê duyệt; server phải từ chối hoặc không tiết lộ dữ liệu.
3. Support test chỉ đọc order được gán trong case assignment.
4. Kiểm tra response không chứa field nội bộ hoặc dữ liệu của tenant khác.
5. Ghi request ID, status code và kết quả đã khử nhạy cảm.

Không enumerate ID ngẫu nhiên, không truy cập order thật và không mở rộng sang production. Mục tiêu là xác minh policy trên hai tài nguyên test được cấp.

## 12. Thiết kế schema inventory REST API

Một schema thống nhất giúp tự động đối soát và truy vấn. Ví dụ các nhóm trường:

| Nhóm | Trường gợi ý |
|---|---|
| Identity | api_id, operation_id, service_id, owner_team |
| Location | host, base_path, version, environment, gateway |
| Operation | method, path_template, operation_name, purpose |
| Access | exposure, authn_type, issuer, audience, scopes, roles |
| Authorization | function_policy, object_policy, field_policy, tenant_policy |
| Data | input_fields, output_fields, classification, retention |
| Dependency | upstream, downstream, datastore, vendor, identity_provider |
| Control | tls, rate_limit, validation, audit, monitoring |
| Lifecycle | status, first_seen, last_seen, deprecated_at, review_date |
| Evidence | source, observed_at, request_id, spec_version, confidence |

Không đưa secret, token, password, private key hoặc payload chứa dữ liệu cá nhân vào inventory. Lưu tham chiếu tới kho bằng chứng được kiểm soát thay vì sao chép nội dung nhạy cảm.

### Trạng thái lifecycle

- **Active:** được owner xác nhận và có bằng chứng runtime hoặc deployment hiện hành.
- **Documented:** có trong tài liệu nhưng chưa xác minh runtime.
- **Deprecated:** có kế hoạch hoặc thông báo ngừng, nhưng còn cần kiểm tra consumer.
- **Inactive candidate:** chưa thấy hoạt động trong cửa sổ quan sát.
- **Unknown:** chưa xác định owner, mục đích hoặc trạng thái.
- **Removed:** có bằng chứng đã gỡ khỏi route, gateway và runtime.
- **Out of scope:** nằm ngoài phạm vi quản lý hoặc kiểm thử đã xác nhận.

Không chuyển API sang Removed chỉ vì không có request trong một khoảng thời gian. Job theo lịch, consumer ít dùng hoặc đối tác có thể vẫn phụ thuộc endpoint.

## 13. Đánh giá mức exposure và ưu tiên

Inventory nên giúp xác định API cần review trước. Một mô hình ưu tiên có thể xem xét:

- Exposure: public, partner, internal hoặc management.
- Authentication: anonymous, token, mutual TLS hoặc service identity.
- Privilege: quyền user, support, admin hoặc workload.
- Data classification: public, internal, confidential hoặc restricted.
- Operation impact: read, create, update, delete, transfer hoặc privileged action.
- Blast radius: một user, một tenant, nhiều tenant hoặc control plane.
- Dependency: downstream service, database, storage và vendor.
- Evidence: mức độ chắc chắn về trạng thái và điều kiện truy cập.

### Ma trận ưu tiên tham khảo

| Tình trạng API | Hướng review |
|---|---|
| Public, không auth, trả dữ liệu nhạy cảm | Ưu tiên cao; xác minh data exposure và rate limit. |
| Public, có auth, thao tác trên object/tenant | Ưu tiên kiểm tra BOLA/authorization. |
| Admin API có quyền thay đổi cấu hình | Ưu tiên cao; xác minh exposure, identity và audit. |
| Internal API dùng service identity rộng | Rà soát least privilege và network trust boundary. |
| API legacy còn public | Xác định consumer, hỗ trợ, lộ trình deprecation và parity policy. |
| API vendor | Ghi dependency, dữ liệu và hợp đồng; kiểm thử chỉ khi được ủy quyền. |

Không dùng điểm số duy nhất để thay thế phân tích. Kết hợp exposure, khả năng khai thác, dữ liệu, business impact và kiểm soát hiện có.

## 14. Phát hiện khoảng trống và API bất thường

Các dấu hiệu cần điều tra:

- Endpoint runtime không có trong OpenAPI hoặc service catalog.
- Endpoint trong spec không còn tồn tại hoặc trỏ sai backend.
- API version cũ vẫn được gateway route.
- Admin/debug endpoint được công bố qua public gateway.
- Operation có method hoặc schema khác với tài liệu.
- Endpoint không có owner hoặc owner đã thay đổi.
- API trả nhiều field hơn mục đích nghiệp vụ.
- API nhận tenant ID từ client nhưng không kiểm tra quyền ở server.
- API gọi downstream bằng service identity có quyền rộng.
- API mới xuất hiện sau deployment không có change record.

Phân loại trước khi xử lý: thay đổi hợp lệ, tài liệu lỗi thời, route chưa đăng ký, cấu hình sai, API legacy hoặc thay đổi đáng ngờ. Lưu bằng chứng và chuyển owner xác minh; không tự xóa route hoặc chặn traffic production khi chưa có quy trình.

## 15. Quản lý thay đổi và drift

REST API thay đổi theo release, migration, tích hợp và điều chỉnh nghiệp vụ. Inventory cần cập nhật theo sự kiện và đối soát định kỳ.

- Yêu cầu API owner cập nhật spec khi thêm hoặc đổi operation.
- Kiểm tra diff OpenAPI trong pull request hoặc pipeline.
- So sánh gateway route và deployment manifest với inventory.
- Phát hiện host, version, method hoặc schema mới.
- Theo dõi thay đổi authentication, scope, role và authorization policy.
- Rà soát API deprecated theo consumer và traffic.
- Cập nhật data classification khi response hoặc workflow thay đổi.
- Ghi nhận owner, thời điểm và lý do thay đổi.
- Khi decommission, xác minh gateway, runtime, DNS, client và consumer đều đã được xử lý.

Tự động hóa có thể phát hiện schema diff nhưng cần review ngữ nghĩa. Một field mới có thể chứa dữ liệu nhạy cảm; một thay đổi scope có thể mở rộng quyền; một endpoint mới có thể tạo side effect hoặc dependency mới.

## 16. Kiểm thử chất lượng inventory

| Ca kiểm thử | Mục tiêu | Kết quả mong đợi |
|---|---|---|
| Spec-to-runtime comparison | Đối chiếu operation trong spec và runtime. | Chênh lệch được phân loại và có owner. |
| Runtime-to-inventory | So sánh gateway route/log với inventory. | Endpoint mới hoặc thiếu được phát hiện. |
| Method separation | Cùng path có nhiều method. | Mỗi operation có policy và record riêng. |
| Version coverage | Kiểm tra các API version đang được route. | Version active/deprecated có owner và consumer. |
| AuthN coverage | Xác minh endpoint có yêu cầu danh tính đúng. | Public và authenticated operation được phân loại rõ. |
| AuthZ matrix | Kiểm tra role/tenant test với tài nguyên giả. | Positive và negative access đúng policy. |
| Data classification | Review request/response schema. | Trường nhạy cảm được phân loại và bảo vệ. |
| Dependency mapping | Đối chiếu service trace và kiến trúc. | Downstream và trust boundary được ghi nhận. |
| Owner coverage | Kiểm tra bản ghi thiếu owner. | Có quy trình gán owner và thời hạn xác minh. |
| Drift detection | Thêm route test trong staging. | Inventory pipeline phát hiện và ghi bằng chứng. |

Các ca kiểm thử phải dùng môi trường, tài khoản và dữ liệu được phê duyệt. Không gọi operation có side effect trên production chỉ để xác nhận inventory.

## 17. Bằng chứng và báo cáo

Mỗi operation nên có evidence có thể truy vết:

- Source: OpenAPI, code, gateway, browser, log, trace hoặc cloud config.
- Timestamp và environment.
- API host, version, method và path template.
- Request ID hoặc deployment/release ID.
- Owner và người xác nhận.
- Authentication/authorization requirement.
- Data classification và dependency.
- Trạng thái lifecycle và confidence.
- Chênh lệch, giới hạn quan sát và hành động tiếp theo.

Che token, cookie, API key, dữ liệu cá nhân, payment data và secret. Nếu cần lưu request/response, dùng fixture test và loại bỏ trường không cần thiết.

### Chỉ số inventory

- API host coverage: tỷ lệ host trong scope đã có bản ghi.
- Operation coverage: tỷ lệ operation đã xác minh so với tập tham chiếu.
- Specification gap: số operation runtime thiếu trong spec.
- Documentation drift: số khác biệt giữa spec và runtime.
- Owner coverage: tỷ lệ operation có owner xác nhận.
- AuthZ coverage: tỷ lệ operation có policy quyền được mô tả.
- Data classification coverage: tỷ lệ operation có phân loại input/output.
- Lifecycle freshness: tỷ lệ bản ghi được review trong thời hạn.
- Unknown/legacy rate: tỷ lệ operation chưa rõ owner hoặc trạng thái.

Mỗi chỉ số cần ghi mẫu số, scope, nguồn tham chiếu và thời điểm. Không báo cáo “100% API coverage” nếu chỉ mới đối chiếu một gateway hoặc một môi trường.

## 18. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| Chỉ lấy OpenAPI làm inventory | Spec có thể thiếu hoặc cũ. | Đối chiếu code, gateway, client và runtime telemetry. |
| Chỉ ghi path, không ghi method | Cùng path có thể có hành vi và quyền khác nhau. | Tách record theo method và operation. |
| Không ghi version | Bỏ sót API cũ vẫn được sử dụng. | Theo dõi version, consumer và lifecycle. |
| Chỉ ghi authentication | Token hợp lệ không bảo đảm quyền trên object/tenant. | Ghi function, object, field và tenant authorization. |
| Bỏ qua dữ liệu response | API có thể trả field nhạy cảm ngoài nhu cầu. | Review schema và data classification hai chiều. |
| Không nối dependency | Không thấy đường tới database, storage hoặc vendor. | Ghi upstream/downstream và trust boundary. |
| Lưu token hoặc payload thật | Inventory trở thành nguồn rò rỉ. | Chỉ lưu metadata và evidence đã khử nhạy cảm. |
| Xóa API ít traffic | Consumer theo lịch hoặc đối tác có thể vẫn cần. | Xác minh owner, consumer, log và kế hoạch deprecation. |
| Đánh giá API nội bộ là an toàn mặc định | Internal network hoặc service identity có thể bị xâm nhập. | Áp dụng least privilege, segmentation và workload identity. |

## 19. Checklist lập inventory REST API

- [ ] Scope, host, environment, API version và owner đã được xác nhận.
- [ ] Public, partner, internal, management và third-party API được phân loại.
- [ ] Spec, code, gateway, client, DNS, service catalog và telemetry được đối chiếu.
- [ ] Mỗi operation có method, path template, version và purpose.
- [ ] Input/output, schema, content type và data classification được ghi nhận.
- [ ] Authentication, issuer, audience, scope và authorization policy được mô tả.
- [ ] Quyền object, field, tenant và state transition được xem xét.
- [ ] Side effect, rate limit, quota, idempotency và export được ghi nhận khi áp dụng.
- [ ] Dependency, data flow, identity và trust boundary được nối với operation.
- [ ] Endpoint có owner, lifecycle, evidence, timestamp và confidence.
- [ ] API legacy, unknown, undocumented và endpoint mới có quy trình xác minh.
- [ ] Secret, token, cookie và dữ liệu nhạy cảm không bị lưu trong inventory.
- [ ] Runtime validation tuân thủ scope, test account và giới hạn tác động.
- [ ] Drift được theo dõi sau release, gateway change và decommission.

## 20. Tự kiểm tra

**Tình huống 1:** OpenAPI có operation GET /v1/customers/{customerId}, nhưng không ghi authorization. Có thể giả định mọi user đã đăng nhập đều được đọc không?

**Gợi ý trả lời:** Không. Cần xác minh policy object và tenant ở server, role của consumer và dữ liệu trả về. Authentication chỉ xác định caller; authorization quyết định caller được đọc customer nào.

**Tình huống 2:** Gateway không ghi nhận traffic tới /v1/reports trong 60 ngày. Có thể xóa endpoint khỏi inventory không?

**Gợi ý trả lời:** Chưa. Xác minh owner, consumer, batch schedule, mobile client, đối tác và cửa sổ quan sát. Có thể đánh dấu inactive candidate và lên lịch deprecation sau khi xác nhận dependency.

**Tình huống 3:** Một endpoint mới xuất hiện trong runtime nhưng không có trong spec. Cần làm gì?

**Gợi ý trả lời:** Ghi source và timestamp, xác định host, method, owner, release và exposure; đối chiếu change record. Phân loại endpoint hợp lệ nhưng thiếu tài liệu, cấu hình ngoài quy trình hoặc thay đổi đáng ngờ rồi chuyển owner xử lý.

**Bài tập áp dụng:** Chọn một REST API staging do tổ chức quản lý. Thu thập OpenAPI spec, gateway route và request phát sinh từ hai tài khoản test. Lập inventory tối thiểu 12 operation với host, version, method, path, purpose, authN, authZ, input/output, data classification, dependency, owner, lifecycle và evidence. Đánh dấu ít nhất ba khoảng trống giữa spec và runtime; thiết kế kiểm thử authorization bằng tài nguyên giả và đề xuất cách theo dõi drift sau release.

## Kết luận

Lập inventory cho REST API biến các route và operation rời rạc thành bản đồ có thể quản lý của bề mặt ứng dụng. Cần kết hợp spec, source code, gateway, client traffic và runtime telemetry; tách từng method/version; ghi authentication, authorization, dữ liệu, dependency, owner và trạng thái. Inventory có bằng chứng và lịch sử thay đổi giúp phát hiện API bị bỏ sót, quyền quá rộng, dữ liệu lộ, endpoint legacy và trust boundary chưa được mô tả. Việc rà soát phải lặp lại theo vòng đời API và luôn tuân thủ phạm vi được phép.
