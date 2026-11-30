# API Gateway và quản lý vòng đời API

## 1. Bài toán: một điểm vào API phải quản lý được cả thay đổi và rủi ro

Một doanh nghiệp thương mại điện tử chạy **Spring Boot** trên **Elastic Compute Service (ECS)** và **Container Service for Kubernetes (ACK)**; dịch vụ đơn hàng dùng **ApsaraDB RDS**, ảnh sản phẩm lưu ở **Object Storage Service (OSS)**, một số xử lý bất đồng bộ dùng **Function Compute (FC)** và **EventBridge**. Mobile app, website, đối tác giao vận và dashboard nội bộ đều cần gọi API. Khi mỗi nhóm tự đưa ra URL công khai, hệ thống gặp:

- Nhiều hostname/certificate và cách xác thực không nhất quán; bí mật API bị đặt trong JavaScript frontend.
- Người dùng A có thể thử `GET /orders/{orderId}` của người dùng B nếu backend thiếu authorization.
- Một đối tác gửi 10.000 requests/giây khiến backend RDS cạn connections trong khi các đối tác khác bị ảnh hưởng.
- Triển khai phiên bản mới làm đổi trường JSON, client cũ lỗi; không có versioning và canary.
- Không phân biệt lỗi gateway `route_not_found`, lỗi authentication và backend `503`.
- Đội phát triển sửa route trong console production mà không có OpenAPI contract, test, rollback hoặc audit.
- Chi phí gateway, public traffic, WAF, SLS và backend tăng nhưng không có owner và usage dashboard.

**API Gateway** tạo một lớp tiếp nhận và quản trị traffic: nhận request trên domain được kiểm soát, match route/operation, áp chính sách bảo mật và lưu lượng, chọn backend, ghi metrics/logs và hỗ trợ xuất bản/thu hồi API. Tuy vậy **gateway không thay thế authorization nghiệp vụ, database transactions, event orchestration hay API design review**.

Trong module **CLOUD_PROVIDERS_ALIBABA**, bài thuộc chương **API và điều phối ứng dụng**. Người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản/RAM, VPC/ECS/OSS/RDS, ACK/FC đến tích hợp sự kiện, giám sát, bảo mật và FinOps. Ở đây trọng tâm là **vòng đời API từ ý tưởng tới deprecation**, kết nối mạng/backend và kiểm soát thay đổi ở tầng API.

### Mục tiêu học tập

1. Phân biệt **Cloud-native API Gateway**, **Traditional API Gateway**, **AI Gateway**, ingress/load balancer và backend business service.
2. Hiểu mô hình **gateway instance, domain, REST API, operation, route, service/endpoint, consumer, policy/plugin, version và publish history**.
3. Thiết kế API contract theo **OpenAPI 3**, URI/method/status/error, pagination, idempotency, compatibility.
4. Triển khai luồng **design → review → implement → test/mock → publish → observe → evolve → deprecate/unpublish**.
5. Cấu hình đường mạng private từ Cloud-native API Gateway tới ACK/Nacos/FC/fixed endpoint, cùng HTTPS domain và certificate.
6. Phân biệt **API key, HMAC, JWT**, consumer authorization và **authorization của chính nghiệp vụ**.
7. Xây chính sách **throttling, concurrency, retry, timeout, circuit breaker, health check, canary và rollback** phù hợp tải.
8. Quản lý shared API version qua Path/Query/Header, môi trường test/prod bằng instances riêng, publish history.
9. Gắn quan sát **QPS, latency, gateway/backend status, SLS access logs, ARMS traces**, audit và cảnh báo.
10. Thực hành lab an toàn, kiểm thử lỗi/tính nhất quán, sizing, FinOps và di chuyển từ Traditional.

**Phạm vi:** dùng **Cloud-native API Gateway** làm tuyến triển khai mới theo tài liệu Alibaba Cloud **2026**; phần Traditional chỉ dành cho hệ đang vận hành và migration. Ví dụ API, tài nguyên và traffic là **giả định**. Không phát hành domain công khai, tạo gateway tính phí, cấp AppSecret hay chỉnh route production chỉ để đọc bài.

## 2. Chọn đúng sản phẩm trước khi thiết kế API

Tài liệu Alibaba Cloud hiện có các tên gần nhau nhưng mô hình quản lý khác:

| Sản phẩm/lớp | Vai trò | Trường hợp dùng |
| --- | --- | --- |
| **Cloud-native API Gateway** | Gateway quản trị traffic/microservices/API, tích hợp ACK/Nacos/FC và REST/HTTP/WebSocket, plugin policies | **Lựa chọn chính cho API mới** |
| **Traditional API Gateway** | Hệ cũ với **API Group → API → Stage/Environment → App authorization** | Bảo trì và **di chuyển** hệ hiện có |
| **AI Gateway** | Truy cập LLM/MCP models và policies theo tokens/AI workload | Học riêng khi xây AI applications |
| **Application Load Balancer (ALB)** | HTTP(S) load balancing/routing host/path, health checks | Phân phối lưu lượng web; không tự cung cấp mọi chức năng quản trị API lifecycle |
| **Nginx Ingress / Kubernetes Gateway API** | Cấu hình ingress/routing trong K8s | Ingress backend; cần vận hành gateway/controller |
| **EventBridge / MNS** | Event routing, asynchronous messaging | Không thay HTTP API front door |
| **Spring Boot application** | Authentication context, domain rules, transactions, data access | Không nên nhờ gateway quyết định mọi quyền truy cập record |

### 2.1. Mốc ngừng cung cấp Traditional API Gateway

Theo trang **Traditional API Gateway – Product introduction** cập nhật 23/07/2026, Alibaba Cloud công bố:

| Ngày/giờ **UTC+8** | Thay đổi |
| --- | --- |
| **23/08/2026 00:00** | Ngừng mua mới Traditional API Gateway |
| **21/03/2027 00:00** | Ngừng gia hạn và nâng cấp phiên bản |
| **21/09/2027 00:00** | Ngừng dịch vụ Traditional API Gateway hoàn toàn |

Vì hiện tại là cuối **tháng 11/2026**, không nên hướng dẫn người học tạo **hệ Traditional mới** như phương án production dài hạn. Hãy ưu tiên **Cloud-native API Gateway**, lưu ý lộ trình migration/contract compatibility cho khách hàng cũ. Mốc có thể được nhà cung cấp cập nhật, nên kiểm [thông báo chính thức](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/product-overview/what-is-api-gateway) khi lập kế hoạch sản xuất.

### 2.2. Khái niệm Traditional không ánh xạ 1:1 sang Cloud-native

| Traditional API Gateway | Cloud-native API Gateway | Ý nghĩa |
| --- | --- | --- |
| **API Group** | Thường tương ứng **REST API** theo mô hình OpenAPI | Nhóm nhiều endpoints/operations |
| **API trong Group** | **Operation** của REST API | Một method + operation path |
| **Environment/Stage** (RELEASE, PRE, TEST theo cơ chế cũ) | **Không có môi trường cùng kiểu**; dùng gateway **instances** riêng để cô lập | Không copy trực tiếp logic stage routing |
| Application + **AppKey/AppSecret** | **Consumer** + API key/JWT/HMAC policy/authorization theo khả năng hiện hành | Phải rà phương thức xác thực |
| Xuất bản một API trong stage | Publish REST API/operations lên gateway instance và domain | Có scope/publish history khác |

Tài liệu migration tháng 08/2026 xác nhận **Cloud-native không có khái niệm environments** tương đương Traditional. Không gọi instance `staging` là một **Stage object** giống hệ cũ.

## 3. Kiến trúc tham chiếu: Edge đến backend private

~~~mermaid
flowchart TB
    WEB["Web / Mobile / Partner clients"] --> DNS["Custom domain + DNS + HTTPS"]
    DNS --> GW["Cloud-native API Gateway (VPC, multiple nodes)"]
    GW --> AUTH["Consumer auth + authorization"]
    AUTH --> POL["Rate limit / WAF / CORS / routing"]
    POL --> SVC{"Service destination"}
    SVC --> ACK["ACK service: order-api"]
    SVC --> ECS["ECS/CLB fixed or DNS endpoint"]
    SVC --> FC["Function Compute"]
    ACK --> RDS["RDS MySQL private"]
    ACK --> OSS["OSS document storage"]
    FC --> EVT["EventBridge asynchronous events"]
    GW -. "Access logs" .-> SLS["SLS"]
    GW -. "Traces/metrics" .-> OBS["ARMS / gateway observability"]
~~~

*Sơ đồ logic:* plugin order cụ thể do gateway config quyết định; WAF không phải tự nhiên bật cho mọi route. Gateway và backend cần **VPC/SG/route** phù hợp; không có chuyện mọi ECS/ACK/FC trong tài khoản mặc nhiên truy cập được. DNS domain và TLS là điều kiện trước khi expose public endpoint.

### 3.1. Đường đi một request

1. Client resolve `api.example.test` (domain minh họa, không dùng làm endpoint thật).
2. TLS handshake tới listener HTTPS gateway; certificate/hostname phải hợp lệ.
3. Gateway chọn domain → REST API base path → **operation method/path** → route policy.
4. Policy kiểm **consumer authentication** và **consumer authorization**, rate limits, WAF/filters nếu bật.
5. Gateway chuyển request đến backend **service** đã đăng ký và health checks bảo đảm còn healthy endpoints.
6. Backend kiểm user/tenant/record permission, thực hiện nghiệp vụ/RDS transaction/OSS operation.
7. Response đi ngược lại, gateway ghi access log/metrics, client nhận status/body.

**Kết luận về trust boundary:** `JWT valid` ở gateway chỉ xác minh token theo policy cấu hình; backend vẫn phải kiểm `tenantId`, `orderId`, scope và quyền truy cập thực tế. Không biến `X-User-Id` do client tự gửi thành trusted identity.

### 3.2. Gateway không phải database or orchestration engine

API Gateway xử lý **HTTP request flow**; không bảo đảm distributed transaction giữa RDS + OSS + FC. Tác vụ dài như tạo báo cáo 20 phút nên dùng **202 Accepted + job ID**, đẩy work qua EventBridge/MNS/FC/ACK worker và cung cấp API tra trạng thái, thay vì giữ HTTP connection cho đến khi xong.

## 4. Từ API contract tới API lifecycle

~~~mermaid
flowchart LR
    NEED["Business need / ownership"] --> DESIGN["OpenAPI contract + review"]
    DESIGN --> BUILD["Backend implementation"]
    BUILD --> TEST["Contract/security/performance tests"]
    TEST --> PUBLISH["Publish to test gateway"]
    PUBLISH --> RELEASE["Approve + publish production"]
    RELEASE --> OBS["Observe metrics / incidents"]
    OBS --> CHANGE{"Breaking change?"}
    CHANGE -->|No| REVISE["Compatible update"]
    CHANGE -->|Yes| VERSION["New version + migration window"]
    REVISE --> TEST
    VERSION --> TEST
    OBS --> DEPRECATE["Deprecated / sunset"]
    DEPRECATE --> UNPUB["Unpublish after consumers migrate"]
~~~

**API lifecycle không kết thúc khi nhận HTTP 200 lần đầu.** Thay đổi payload, auth policy, quota, backend hostname và SDK có thể phá client sau ngày publish. Mỗi thay đổi cần version/change owner, test và rollback plan.

### 4.1. Ma trận trách nhiệm theo giai đoạn

| Giai đoạn | Đầu ra | Người chịu trách nhiệm |
| --- | --- | --- |
| Discover | Use cases, personas, clients, data classification, SLA | Product/API owner |
| Design | OpenAPI, schemas, error contract, auth, deprecation policy | Backend architect + API consumers |
| Implement | Spring Boot/FC service, health endpoint, data permission | Service owner |
| Test | Unit/contract/integration/security/load test, mock | QA/Security/SRE |
| Provision | Gateway instance/VPC/SG/domain/certificate | Platform/Network |
| Publish | Consumer grants, route policies, production release | Release manager |
| Operate | SLO, logs, tracing, quotas, cost, incidents | SRE/API owner |
| Evolve | Compatible releases, major version, SDK migration | API owner + client teams |
| Retire | Sunset notice, migration, revoke access/unpublish | API governance |

## 5. Ba loại API trong Cloud-native Gateway

| Loại | Mô hình | Khi chọn |
| --- | --- | --- |
| **REST API** | Business API với operations (method + path), request/response definitions, version, SDK/docs | Hợp đồng API hướng client và quản trị vòng đời rõ |
| **HTTP API** | Route-based API nhẹ, forwarding HTTP traffic và policies | Expose K8s ingress/microservices nhanh, không cần REST contract chi tiết |
| **WebSocket API** | Upgrade connection, trao đổi song công lâu dài | Chat realtime, push, collaboration |

Trong bài, ta dùng **REST API** vì cần **OpenAPI contract, consumer authentication, versioning, publish/unpublish và SDK**. Không tự coi HTTP API là tên khác của một REST API operation; UI/routes và khả năng quản trị có khác biệt.

### 5.1. REST API bên ngoài và bên trong instance

Tài liệu **Create a REST API and add an operation** phân biệt:

- **Shared API (outside an instance):** definition quản lý tập trung, có thể publish lên nhiều instances và hỗ trợ **version management**.
- **Instance-scoped API (inside an instance):** definition trong instance, phù hợp cô lập tài nguyên hoặc API chỉ thuộc một gateway, **không hỗ trợ add versions** theo hướng dẫn quản lý hiện hành.

**Điểm thực hành quan trọng:** muốn cung cấp API `v1` và `v2` có contract/version khác nhau, **xác nhận dùng Shared API** nếu cần version feature có sẵn. Không tự hứa instance-scoped API có menu Add Version.

## 6. Mô hình resource: instance, domain, API, operation, service

~~~text
Region: Singapore (ví dụ)
  VPC: vpc-shop
    Gateway instance: apig-shop-staging
      Domain: api-staging.example.test
      Service: order-api ACK / FC (backend)
    Gateway instance: apig-shop-prod
      Domain: api.example.test
      Service: order-api-prod (backend)

  Shared REST API: retail-orders
    Base path: /shop
    Version usage: Path
    v1:
      GET    /orders/{orderId}
      POST   /orders
      GET    /orders/{orderId}/status
    v2:
      GET    /orders/{orderId}
      POST   /orders
  Publish binding:
    retail-orders v1 → staging, test
    retail-orders v1 → production, approved
~~~

**Lưu ý:** API global/shared vẫn có scope/Region và attachment rules của sản phẩm; không suy `Shared API` nghĩa API tự chạy trên mọi Region hoặc tự có public endpoint. Domain name, TLS, gateway instance và backend service phải được cấu hình/publish đúng.

### 6.1. Cách tính URL khi bật version theo Path

Với domain `api.example.test`, base path `/shop`, version `v1`, operation `/orders/{orderId}`:

~~~http
GET /shop/v1/orders/ord-demo-1001 HTTP/1.1
Host: api.example.test
Authorization: Bearer <REDACTED_JWT>
Accept: application/json
~~~

Giá trị `v1` là cách **đặt version identifier minh họa**; kiểm định dạng version actual trong console. Nếu chọn version usage **Query** hoặc **Header**, request URL/path tương ứng thay đổi; đừng định nghĩa cả `v1` trên path rồi lại yêu cầu header version khi không có quy ước.

### 6.2. Hậu quả của operation routing không rõ

`GET /orders/{id}` và `GET /orders/search` có khả năng trùng pattern nếu không định tuyến cẩn thận; tránh wildcard quá rộng, overlap domains/base paths và những route catch-all có thể nhận request sai. Kiểm **HTTP method + exact operation path** trong staging và negative tests `405/404` trước publish.

## 7. Thiết kế API-first với OpenAPI 3

Một hợp đồng API tốt mô tả **endpoint, schemas, auth, error responses, pagination, idempotency và backward compatibility**, độc lập với implementation cụ thể trong Spring Boot/FC.

~~~yaml
openapi: 3.0.3
info:
  title: Retail Orders API
  version: "1.0.0"
  description: Contract mẫu không chứa dữ liệu thật.
servers:
  - url: https://api.example.test/shop/v1
paths:
  /orders/{orderId}:
    get:
      operationId: getOrderById
      summary: Lấy chi tiết đơn hàng
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: orderId
          required: true
          schema: { type: string, minLength: 1, maxLength: 64 }
      responses:
        "200":
          description: OK
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "401": { description: Unauthenticated }
        "403": { description: Forbidden }
        "404": { description: Order not found }
        "429": { description: Throttled }
  /orders:
    post:
      operationId: createOrder
      summary: Tạo đơn có idempotency key
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema: { type: string, maxLength: 128 }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [sku, quantity]
              properties:
                sku: { type: string }
                quantity: { type: integer, minimum: 1, maximum: 100 }
      responses:
        "201": { description: Created }
        "400": { description: Invalid input }
        "401": { description: Unauthenticated }
        "409": { description: Conflict/idempotency mismatch }
        "429": { description: Throttled }
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Order:
      type: object
      required: [id, status, total]
      properties:
        id: { type: string }
        status: { type: string, enum: [PENDING, PAID, CANCELLED] }
        total: { type: number, format: double }
~~~

**Lưu ý:** Đây là **OpenAPI mô tả interface**, không phải config Alibaba Cloud thực thi tự động. `total` dùng number/double cho dễ đọc; hệ thống tiền tệ nên dùng **integer minor units hoặc decimal-safe string**, không sử dụng floating point để tính số tiền thật. Domain `example.test` chỉ là địa chỉ minh họa.

### 7.1. Định nghĩa không đồng nghĩa runtime validation

Tài liệu Cloud-native **Create REST API and add operation** ghi rõ **Request Definition** và **Response Definition** trên operation được dùng cho **SDK/document generation**, **không tự validate nội dung ở runtime**. Muốn chặn `quantity=-3` hoặc JSON sai định dạng cần **validation tại backend** hoặc policy/plugin được hỗ trợ đã cấu hình rõ; đừng nghĩ import OpenAPI đã biến gateway thành schema validator.

### 7.2. REST semantics cần thống nhất

| Method / status | Ý nghĩa đề xuất | Điều phải kiểm |
| --- | --- | --- |
| GET /orders/{id} → 200 | Đọc tài nguyên | Không rò rỉ order của tenant khác |
| GET → 404 | Không tồn tại **hoặc che giấu tài nguyên** theo security policy | Không tạo enumeration side-channel |
| POST /orders → 201 | Tạo tài nguyên | Idempotency key và duplicate handling |
| POST /jobs → 202 | Chấp nhận tác vụ bất đồng bộ | Cung cấp job ID/status API |
| PATCH → 200/204 | Cập nhật một phần | ETag/version/precondition nếu cạnh tranh |
| 400/422 | Input invalid theo contract | Lỗi có code rõ, không lộ stack trace |
| 401 | Chưa xác thực | Chỉ ra nhu cầu credentials, không log tokens |
| 403 | Không được phép | Backend vẫn kiểm ACL/tenant |
| 409 | Conflict | Version mismatch/idempotency mismatch |
| 429 | Rate limit | Retry-After theo khả năng và bounded retries |
| 5xx | Server/gateway/backend lỗi | Trace ID, SLO, retry policy |

**API governance** còn gồm thống nhất query pagination (`cursor`), sorting, timezone, error shape và backward compatibility. Không dùng `GET` cho hành động ghi dữ liệu vì browser/cache/crawler có thể gửi lại GET.

## 8. Tư duy contract versioning trước khi phát hành

| Thay đổi | Có breaking change? | Cách xử lý |
| --- | --- | --- |
| Thêm optional response field | Thường **không** nếu clients tolerant | Contract test |
| Thêm required request field | Có | New major version hoặc migration |
| Đổi kiểu `total` number → string | Có thể | Version rõ ràng |
| Đổi HTTP status / error code semantics | Có thể | Consumer contract review |
| Bỏ `GET /orders/{id}` | Có | Deprecated window + unpublish |
| Chuyển auth public → JWT | Có với clients cũ | Phased rollout, consumer grants và docs |
| Đổi backend implementation nhưng giữ contract | Không nhất thiết | Canary và regression |
| Thêm rate limit rất thấp | Có thể là compatibility issue vận hành | Notify clients + quota policy |

**Không ép mọi API thay đổi vào `v2`**; version chỉ khi contract/behavior công khai bị phá vỡ đáng kể. Đồng thời “non-breaking” chỉ là giả thuyết cần test: một client codegen strict có thể lỗi khi gặp enum value mới.

## 9. Chuẩn bị Cloud-native API Gateway instance

Theo tài liệu **Create a gateway instance** cập nhật 25/08/2026, cần xác nhận trước:

1. **Region** cùng backend hoặc đường kết nối mạng có thể truy cập.
2. **VPC + vSwitch** đã được tạo, nên đặt gateway cùng VPC với services khi tích hợp mặc định.
3. **Service-linked role** cần thiết cho tích hợp ACK/VPC/SLB/MSE và FC được cấp theo quy trình IAM.
4. **Instance specification/capacity** và billing mode được duyệt; sandbox cũng có thể tính phí.
5. **Domain certificate** hợp lệ, sở hữu domain và DNS plan.
6. **Service discovery** và security group rules cho gateway → backend.
7. **Observability** SLS/metrics cùng data classification/retention.

Tài liệu nêu service-linked roles như `AliyunServiceRoleForNativeApiGw` và role policy liên quan invoke FC; **không dùng root AccessKey hoặc cấp admin toàn account** cho developer chỉ vì muốn kết nối backend.

### 9.1. Network access phải đi qua đường cho phép

~~~text
Gateway (VPC A/vSwitch A)
  → ENI/private network
  → ACK service endpoints in same reachable VPC
  → or fixed address / DNS / FC connector with permissions

Nếu backend ở VPC B:
  cần CEN/PrivateLink/route theo docs, SG ingress/egress, DNS.

Nếu backend public Internet:
  có thể cần NAT Internet egress theo kiến trúc và docs.
~~~

Không tự suy rằng một `service` trong gateway UI tự mở route mạng. Với ACK, gateway cần quyền khám phá service endpoints và SG cho phép đúng port. Backend RDS **không nên expose trực tiếp qua API Gateway**; business API trên ACK/ECS quyết định query và quyền dữ liệu.

### 9.2. Health checks, readiness và failover

Một backend còn TCP reachable nhưng không kết nối được RDS vẫn có thể trả lỗi. Tùy kiến trúc, dùng **health/readiness** tách liveness, kiểm load balancer/gateway active health-check settings, circuit breaking và deployment graceful shutdown. Tránh readiness sâu làm mọi Pod `unready` cùng lúc vì dependency chung bị chập chờn.

## 10. Tạo REST API, operation và backend service

Luồng console trong Cloud-native:

1. **Cloud-native API Gateway → API → Create API → REST API** để tạo **Shared API**, hoặc vào **Instance → API → Create API** cho instance-scoped API.
2. Đặt `API Name`, `Base path`, version management/usage (nếu supported), description và resource group.
3. Chọn/đăng ký **domain name** có HTTPS certificate, rồi định nghĩa operation `GET /orders/{orderId}` / `POST /orders`.
4. Gắn request/response definitions và **backend service** vào routes; với Shared API có thể chọn instance/domain/scenario khi publish.
5. Cấu hình **consumer auth/authorization**, limit, security plugins và logging trước public release.
6. Test trên sandbox/staging instance, publish, kiểm endpoint thực và version.

**Backend service sources theo docs** bao gồm **ACK**, **MSE Nacos**, **fixed IP**, **DNS name** và **Function Compute**. Có thể tạo route tới service có sẵn; nếu chưa nhận service endpoints, kiểm đồng bộ/refresh, registry và SG. Không trỏ production route tới DNS/IP của staging do copy cấu hình.

### 10.1. Backend vs OpenAPI operation path

~~~text
Public API:
  Host: api.example.test
  GET /shop/v1/orders/ord-1001

Gateway route:
  Match base=/shop, version=v1, operation=/orders/{orderId}
  Auth: consumer JWT + authorization
  Backend service: order-api-prod (ACK, port 8080)

Backend implementation có thể nhận:
  GET /internal/orders/ord-1001

Path mapping/rewrite phải được cấu hình cụ thể nếu khác public path.
~~~

**Không mặc định gateway tự rewrite** `/shop/v1/orders/ord-1001` thành `/internal/orders/ord-1001`; kiểm route policy/transformation plugin và integration tests.

## 11. HTTPS domain, TLS certificate và DNS

Một API public production phải dùng **custom domain** do tổ chức quản lý và **TLS**; không dùng domain mặc định hoặc HTTP plaintext để truyền token/PII. Cloud-native API Gateway hỗ trợ HTTP/HTTPS, và theo tài liệu **Create a domain name** cập nhật 01/09/2026, domain có thể cấu hình HTTPS certificates, luôn sử dụng HTTPS và HTTP/2 theo điều kiện gateway.

| Thành phần | Cần làm | Sai lầm phổ biến |
| --- | --- | --- |
| DNS zone | `api.shop.example.com`, record trỏ tới gateway ingress theo docs | Trỏ nhầm production qua staging |
| Certificate | Certificate đúng hostname, còn hạn, chain/cipher phù hợp | Wildcard cert không khớp nhiều cấp subdomain |
| TLS policy | Bật HTTPS, TLS version/cipher suite phù hợp | Để token chạy qua HTTP |
| Gateway domain | Bind domain với gateway/REST API đúng scope | Chỉ tạo DNS mà chưa publish API |
| Rotation | Alert trước expiry, test chứng chỉ mới | Đợi cert hết hạn |
| Rollback | TTL/DNS plan, old gateway trong transition | Xóa old listener ngay sau đổi DNS |

### 11.1. Wildcard DNS không đồng nghĩa wildcard certificate ở mọi cấp

Ví dụ `*.shop.example.com` thường chỉ bao phủ **một cấp** như `api.shop.example.com`, không bao phủ `v1.api.shop.example.com` theo semantics TLS certificate wildcard. Phải test hostname/SNI và certificate chain. Tài liệu cloud-native domain management còn chú ý wildcard domain matching có thể rộng hơn certificate wildcard, nên **match route** và **chứng chỉ** là hai việc khác nhau.

### 11.2. ICP filing khi triển khai tại Trung Quốc đại lục

Với custom domain gắn Cloud-native API Gateway ở Region Trung Quốc đại lục, cần **ICP filing** theo quy định và hướng dẫn Alibaba Cloud. Các Region ngoài Trung Quốc đại lục có điều kiện khác; kiểm dữ liệu và vùng pháp lý trước khi chọn Region.

### 11.3. Client TLS và backend TLS là hai chặng khác nhau

~~~text
Mobile client ── HTTPS/TLS ──► Gateway ── HTTP hoặc HTTPS ──► ACK service
        Chặng 1                              Chặng 2
~~~

Chặng client→gateway có HTTPS **không tự đảm bảo** gateway→backend cũng mã hóa. Khi có yêu cầu bảo mật end-to-end, cấu hình upstream HTTPS/mTLS và chứng thư tin cậy theo policy sản phẩm, kiểm host verification. Trong VPC, **private** chỉ hạn chế phạm vi mạng, không tự thay IAM và encryption.

## 12. Consumer authentication: API key, JWT và HMAC

Cloud-native REST API hỗ trợ **API key, JSON Web Token (JWT), HMAC** ở policy tương ứng. Traditional có **AppCode, AppKey/AppSecret signature, JWT** với mô hình authorization khác. Không sao chép AppCode vào REST API Cloud-native rồi giả định cùng semantics.

| Cách xác thực | Cách hoạt động | Phù hợp | Rủi ro và yêu cầu |
| --- | --- | --- | --- |
| **API key** | Client đưa key, gateway tra consumer | Server-to-server/lab | Key lộ → impersonation; rotate, HTTPS |
| **HMAC** | Signature từ secret + canonical request | Đối tác backend-to-backend | Clock, canonicalization, replay protection |
| **JWT** | Signed token chứa claims, gateway verify | Mobile/web/API consumers có IdP | Validate issuer/audience/alg/expiry; backend RBAC/ABAC |
| **Không auth** | Bỏ credential ở gateway | Chỉ health/mock public không nhạy cảm nếu được phép | **Không** dùng với đơn hàng/PII |
| **Traditional AppCode/digest** | Cơ chế hệ cũ | Migration | Không lưu AppSecret vào frontend |

**Quan trọng theo docs Cloud-native 2026:** sau khi bật **consumer authentication**, phải **gắn consumer authorization vào REST API/route**; nếu không, request có thể bị từ chối dù token/key hợp lệ. Thay đổi policy auth có thể phải **republish API** mới có hiệu lực.

### 12.1. Authentication khác authorization

~~~mermaid
flowchart LR
    REQ["GET /orders/ord-1001 + JWT"] --> JWT{"Signature/iss/aud/exp hợp lệ?"}
    JWT -->|No| E401["401 unauthenticated"]
    JWT -->|Yes| CONS{"Consumer có quyền gọi API?"}
    CONS -->|No| E403["403 unauthorized"]
    CONS -->|Yes| BACK["Spring Boot / ACK backend"]
    BACK --> ACL{"user thuộc tenant và sở hữu order?"}
    ACL -->|No| E404["404/403 theo contract"]
    ACL -->|Yes| OK["200 order details"]
~~~

*HTTP codes trong sơ đồ là quy ước thiết kế; gateway thực tế trả mã theo policy và engine version.* JWT có chữ ký hợp lệ **không** cấp quyền xem mọi `orderId`. Backend phải lấy user/tenant identity từ verified claims/đường trusted, không tin `tenantId` do URL/query tự khai.

### 12.2. Checklist JWT

- Allowlist **thuật toán ký**, từ chối `alg=none`/mismatch.
- Verify **issuer (`iss`)**, **audience (`aud`)**, expiry (`exp`), not-before (`nbf`) và clock skew.
- Quản lý **JWKS/key rotation** và cache TTL, có runbook khi IdP outage.
- Kiểm **scope/consumer mapping** của gateway policy.
- Áp **business authorization** theo user ID/tenant ID, order ownership.
- Tránh đưa access token vào **query string**, log hoặc client bundle.
- Không log JWT toàn vẹn; dùng request ID và masked subject khi cần.

### 12.3. API key và secret hygiene

API key/HMAC secret là bí mật. Lưu trong secrets manager/CI secret store được duyệt, rotate, phân quyền per consumer, disable khi bị lộ, không đưa vào Git, OpenAPI hay SLS. Key trong HTTPS vẫn có thể lộ ở browser devtools và logs.

### 12.4. HMAC không tự nhiên chống replay

HMAC chứng minh bên gửi có secret và message không bị thay đổi theo canonicalization. Chống replay cần **timestamp, nonce, request ID, replay cache/expiration** nếu tính năng hỗ trợ hoặc backend thực hiện. Tài liệu migration tháng 08/2026 nêu **Cloud-native khi đó chưa có anti-replay feature** tương đương Traditional; kiểm engine version hiện hành trước khi chuyển API tài chính.

## 13. Consumer và cấp quyền truy cập

Một đối tác giao hàng và ứng dụng web nội bộ nên có **consumer identities** riêng theo ứng dụng, môi trường và phạm vi:

| Consumer | API được phép | Quota minh họa | Owner |
| --- | --- | --- | --- |
| `partner-shipping-prod` | `GET /orders/{id}/status` | 50 req/s | Partner integration |
| `mobile-shop-prod` | `GET /orders/{id}`, `POST /orders` | Theo capacity | Mobile/Identity |
| `internal-reporting` | Aggregate read-only | 10 req/s | Data platform |
| `sandbox-load-test` | Chỉ staging | 5 req/s | QA |

**Không** dùng cùng một API key cho tất cả đối tác: nếu rò rỉ không thể revoke/trace riêng. Per-consumer quotas hỗ trợ fairness khi có noisy neighbor.

### 13.1. Quy trình cấp quyền

1. API owner xác định operations/data classification được phép.
2. Consumer owner đăng ký identity, purpose, contact và expiry.
3. Security duyệt phương thức auth, scopes/network restrictions nếu cần.
4. Platform tạo consumer/credentials, **gắn authorization** tới API/operations theo khả năng UI.
5. Client test bằng sandbox credentials và **negative tests** tới API khác.
6. Ghi audit, áp quota, rotate và thu hồi quyền khi hợp đồng kết thúc.

### 13.2. Consumer authorization không thay tenant isolation

Consumer `partner-shipping-prod` được gọi `GET /orders/{id}/status` không có nghĩa xem được mọi order của mọi partner. Backend kiểm `order.partnerId == authenticatedPartnerId` hoặc ACL tương đương; ngăn **IDOR (Insecure Direct Object References)**.

## 14. Throttling, concurrency và circuit breaking

Gateway là nơi bảo vệ backend trước burst/retry storm nhưng **không tự tăng khả năng xử lý SQL/RDS của dịch vụ**.

| Chính sách | Kiểm soát | Ví dụ |
| --- | --- | --- |
| **Rate/QPS limiting** | Số requests trong một cửa sổ | 100 req/s cho route đọc |
| **Key-based limiting** | Per consumer/header/query field đã tin cậy | 20 req/s/partner |
| **Concurrency limit** | Số requests đang xử lý | Tối đa 50 in-flight/route |
| **Circuit breaker** | Cô lập backend lỗi/chậm theo điều kiện | Ngắt tạm tới unhealthy service |
| **Timeout** | Thời gian tối đa tại mỗi hop | Client > gateway > backend budget |
| **Retry** | Thử lại transient failures | Bounded, idempotent-only |
| **WAF/security** | Lọc traffic đáng ngờ | Injection patterns và flood |

### 14.1. QPS limit có thể phân chia theo gateway nodes

Tài liệu Cloud-native **Configure a throttling policy** (23/06/2026) nêu quota cấu hình **ở mức gateway** có thể được chia theo số nodes:

\[
\text{QPS mỗi node}=\left\lceil\frac{\text{gateway-level QPS}}{\text{number of nodes}}\right\rceil.
\]

Ví dụ QPS=1001, gateway có 2 nodes → **501 QPS/node**. Đây **không bảo đảm** toàn cluster giới hạn chính xác 1001 requests trong mọi cửa sổ do phân phối traffic và local counters. Nếu cần quota toàn cluster nghiêm ngặt, đánh giá **cluster-key-rate-limit plugin backed by Redis/Tair** hoặc service quota theo engine version, và benchmark.

### 14.2. Rate limiting key phải được xác minh

Nếu rule dựa trên `X-Tenant-ID` do client tự gửi không qua auth, người gửi có thể đổi header để nhận quota mới. Lấy key từ **verified consumer/JWT claim** hoặc trusted header do auth plugin tạo, strip giá trị spoof. Rate-limit theo IP cần kiểm proxy/CDN và `X-Forwarded-For` trust boundary.

### 14.3. 429 khác 503

`429 Too Many Requests` biểu thị **rate limit**, có thể trả `Retry-After` nếu policy hỗ trợ; `503 Service Unavailable` có thể do không còn healthy upstream endpoints/circuit breaker/backend overload. Không tự retry mọi `POST /orders` khi không có idempotency key, vì dễ tạo đơn trùng.

### 14.4. Capacity budget minh họa

Giả sử `order-api` chạy 8 ACK Pods, mỗi Pod chịu được **100 requests/s** theo benchmark đã bao gồm database calls:

\[
8 \times 100 = 800\ \text{requests/s backend peak (ước lượng)}.
\]

Không cho gateway 5.000 req/s chỉ vì gateway instance đủ mạnh; chọn safety margin, ví dụ **600–700 requests/s total** và quotas từng consumer theo chính sách. ACK autoscale còn chịu giới hạn **RDS connections, locks và downstream dependencies**. **Số liệu chỉ minh họa, không phải benchmark sản phẩm.**

## 15. Traffic management và canary releases

Cloud-native API Gateway hỗ trợ các kịch bản routing khi publish REST API:

| Scenario | Cách chọn backend | Khi dùng |
| --- | --- | --- |
| **Single Service** | Một backend | Stable release |
| **By Percentage (Multi-service)** | Phân phối theo tỷ trọng | Canary 5/95, 20/80 |
| **By Content (Multi-service)** | Match query/header bằng rule | Cohort/internal traffic |
| **By Tag / proportion-based** | Chọn service versions theo tag/trọng số | Microservice governance |
| **Mock** | Trả response cấu hình từ operation | Contract test trước khi có backend |

Với percentage routing, **tổng weights của backend services phải bằng 100%**. Mock chỉ hỗ trợ khi operations có mock config và đúng API creation mode theo docs; không coi mọi instance-scoped API đều có mock publication.

### 15.1. Kịch bản canary có approval

~~~mermaid
flowchart LR
    GW["Cloud-native Gateway: incoming requests"] --> SPLIT{"Canary routing"}
    SPLIT -->|95%| STABLE["order-api v1: ACK stable"]
    SPLIT -->|5%| NEW["order-api v2: ACK canary"]
    STABLE --> DB["RDS shared database"]
    NEW --> DB
    GW -. "metrics by backend version" .-> SLO["SLS/ARMS release dashboard"]
~~~

1. Deploy backend v2 cùng health/readiness và **database migration backward compatible**.
2. Publish route dùng traffic 95/5 ở staging trước, rồi production khi duyệt.
3. Đo 5xx, p95/p99, timeout, DB errors và business correctness riêng v1/v2.
4. Tăng 5% → 20% → 50% → 100% khi đạt exit criteria từng giai đoạn.
5. Nếu metric xấu, **đưa trọng số v2 về 0** hoặc route về v1, rollback code nếu cần.

**Canary không bảo đảm rollback schema:** nếu v2 ghi định dạng không tương thích vào RDS, chuyển route về v1 vẫn có thể lỗi. Dùng **expand-and-contract migration**, dual-read/dual-write có kiểm soát và compatibility tests.

### 15.2. Header canary không cấp quyền đặc biệt

Canary header chỉ để chọn backend cohort; người dùng có thể tự gắn header nếu public. Muốn route thử nghiệm kín, dùng verified consumer/allowlist/signed claims và backend ACL, không dựa trên chuỗi header đơn thuần.

## 16. Timeout, retry và idempotency

Mỗi request có **latency budget**:

~~~text
Client total timeout:      5.0 s  (giả định)
Gateway request timeout:   4.0 s
Backend service timeout:   3.0 s
RDS/OSS call budget:       theo endpoint/business operation

Nếu backend commit đơn hàng ở 3.2 s nhưng client timeout:
  Client nhận timeout KHÔNG có nghĩa thao tác chưa xảy ra.
~~~

### 16.1. Quy tắc retry

| Request | Retry tự động? | Vì sao |
| --- | --- | --- |
| `GET /products/{id}` | Có thể với transient 502/503, bounded | Read-only |
| `GET /orders/{id}` | Có thể nếu backend idempotent | Không side effects |
| `POST /orders` | **Chỉ** nếu có `Idempotency-Key` và server dedup | Tránh duplicate orders |
| `POST /payments` | Chính sách riêng rất chặt | Có thể charge trùng/unknown commit |
| `DELETE /resources/{id}` | Khi business logic idempotent | Không phải mọi DELETE đều safe |

### 16.2. Idempotency ở backend

~~~text
Client:
  POST /shop/v1/orders
  Idempotency-Key: client-generated-uuid-1234
  Body: {"sku":"sku-01","quantity":2}

Backend:
  Verify caller + tenant.
  Compute request fingerprint.
  In RDS transaction, insert idempotency record with unique (tenant, key).
  If key reused with identical request: return stored result.
  If key reused with different request: reject 409.
  Commit order and idempotency state atomically where possible.
~~~

**API Gateway không tự lưu idempotency state của nghiệp vụ**. Khi client retry do 504, backend phải xử lý trường hợp “đã commit nhưng response thất lạc”.

## 17. Request/response transformation, CORS và header trust

Khi thay backend URL hoặc di chuyển legacy API sang Cloud-native, có thể cần **path rewriting, header mutation, response mapping, CORS** qua plugin theo engine version.

| Policy | Dùng khi | Nguy cơ |
| --- | --- | --- |
| Rewrite `public /v1/...` → `internal /...` | Backend path khác public | Sai path gây 404 |
| Add authenticated identity header | Gateway đã verify JWT/consumer | Header spoof nếu không strip client value |
| CORS | Browser cross-origin frontend | `*` + credentials hoặc allowlist sai |
| Remove sensitive backend headers | Không lộ stack/security details | Vẫn phải sanitize response body |
| Transform query/body | Legacy compatibility | Mapping lỗi hoặc HMAC mismatch |
| Cache responses | Public read-heavy API | Cache leak dữ liệu theo tenant |

### 17.1. CORS không phải authentication

Browser CORS policy chỉ quản lý JavaScript cross-origin access; attacker dùng `curl`/server-to-server vẫn có thể gọi API. Không dùng `Access-Control-Allow-Origin` làm access control.

### 17.2. Headers ở trust boundary

`X-Forwarded-For`, `X-User-Id`, `X-Tenant-Id`, `X-Forwarded-Proto` có thể bị client spoof nếu proxy chain không strip/overwrite. Xác định trusted proxies và dùng **verified identity**.

## 18. WAF, chống abuse và bảo vệ API

Theo docs **Cloud-native API Gateway + WAF 3.0**, có thể bảo vệ ở **instance-level** hoặc **route-level** theo Region/engine version. WAF giúp lọc khai thác ứng dụng và HTTP flood, nhưng không thay:

- Backend SQL parameterization/validation.
- JWT/consumer authorization và multi-tenant ACL.
- Rate limit/concurrency/circuit breaker.
- DDoS/network defense theo mô hình hạ tầng.
- Secrets rotation, SG và data classification.

**Chi phí:** tích hợp WAF có thể không bị tính phí riêng, nhưng **WAF 3.0 tính phí theo sử dụng**. Một số thao tác bật WAF có thể **restart gateway instance**, cần change approval.

### 18.1. Security baseline

1. HTTPS-only, certificate lifecycle alerts.
2. Deny by default; bắt buộc consumer authentication + authorization.
3. Backend xác minh resource-level/tenant-level access.
4. Restrict gateway→backend SG/port, chặn public backend bypass.
5. Throttle theo verified consumer và có safety cap.
6. WAF và input validation theo nhu cầu.
7. Giới hạn request body size, timeout, media type.
8. SLS logs mask secrets/PII, retention theo policy.
9. IAM least privilege cho người sửa gateway/consumer/route.
10. Test 401/403/404/429 và rate-limit bypass trong staging.

## 19. Publish và environments đúng mô hình Cloud-native

Với **Shared REST API**, docs **Manage REST APIs** 10/08/2026 hướng dẫn Publish chọn:

- **Domain Name** công khai.
- **Gateway Instance** đích; các instances khác nhau cô lập **staging/production**.
- **Scenario** và backend services, có thể canary.
- **Publish Description** ghi bản thay đổi.

Với **Instance-scoped API**, publish vào instance tương ứng và chọn operation scope trong UI. Không có object `RELEASE/PRE/TEST` như Traditional; **tách environments bằng gateway instances, domain và backend resources/configuration**.

### 19.1. Release flow có kiểm soát

~~~mermaid
flowchart LR
    OAS["OpenAPI reviewed in Git"] --> QA["Contract/security/load tests"]
    QA --> STG["Publish staging gateway"]
    STG --> SMOKE["Smoke + consumer auth + route tests"]
    SMOKE --> APPROVE["Change approval"]
    APPROVE --> PROD["Publish production gateway"]
    PROD --> CAN["Canary 5% → 100%"]
    CAN --> VERIFY["SLO + audit + docs/SDK"]
~~~

**Publish** làm API có hiệu lực trên gateway/domain cấu hình, nhưng không tự đảm bảo DNS đúng, backend reachable hay consumer credentials được cấp quyền. Test từ đúng vị trí mạng, gồm positive và negative auth cases.

### 19.2. Publish history và rollback

Docs Cloud-native hiện nêu **last 10 publication records** trong **Publish History**. Đây là bằng chứng cấu hình gần đây, **không phải backup vô hạn** hoặc cam kết rollback một-click cho mọi policy. Lưu **OpenAPI, route/service weights, auth rules, gateway config, certificates** trong version control; rollback bằng known-good configuration/backend routing theo UI/API được hỗ trợ và test lại.

### 19.3. API version khác backend deployment version

**API v1/v2** là **contract với consumer**. **Backend v2.3.7** là implementation: có thể deploy nhiều backend releases mà contract vẫn v1. Canary backend và API contract versioning là hai trục độc lập.

## 20. Version management: Path, Query, Header

Cloud-native **Shared REST API** có thể bật version management lúc tạo API với Usage:

| Usage | Public request minh họa | Đánh đổi |
| --- | --- | --- |
| **Path** | `GET /shop/v1/orders/123` | Rõ trong docs/cache/logs, đổi URL khi major |
| **Query** | `GET /shop/orders/123?api-version=v1` | Path ổn định, cache phải vary theo query |
| **Header** | `GET /shop/orders/123` với `X-API-Version: v1` | URL gọn nhưng CDN/cache phải vary theo header |

Docs nêu **Shared API** hỗ trợ **More → Add Version**, còn **Instance-scoped API không có Add Version**. Khi publish v2, không unpublish v1 trước khi consumer migration xong.

### 20.1. Deprecation metadata

~~~yaml
# API governance metadata; KHÔNG phải Alibaba Cloud API payload.
api: retail-orders
version: v1
status: DEPRECATED
owner: commerce-api
deprecated_at: "2026-11-29"
sunset_at: "2027-06-30"
replacement: "/shop/v2/orders"
consumer_notice_days: 90
migration_guide: "internal approved document"
decommission_gates:
  - consumer_inventory_complete
  - partner_acknowledgements_received
  - no_business_critical_requests_remaining
  - rollback_window_reviewed
~~~

**Ngày chỉ minh họa**, không phải cam kết. Sunset phải được product/legal/security duyệt; đo active clients bằng identifiers đã được phép ghi log, không chỉ gửi một email rồi xóa route.

## 21. Observability: không chỉ đo request đã đi qua gateway

API lifecycle cần phân biệt **gateway errors**, **upstream errors**, **network failures** và **nghiệp vụ trả lỗi hợp lệ**. Cloud-native Gateway hỗ trợ metrics theo REST API và operations; tài liệu cập nhật 08/06/2026 nêu **PV, UV, traffic, method distribution, gateway/backend status, QPS, success rate, latency và request distribution**.

| Lớp | Metrics cần có | Giải thích |
| --- | --- | --- |
| Gateway ingress | Requests/s, bytes, 2xx/4xx/5xx | Traffic thực vào gateway |
| API/operation | QPS, p50/p95/p99 latency, status by version | SLO cho hợp đồng |
| Authentication | 401/403, denied consumer, invalid JWT | Lỗi login khác backend |
| Throttling | 429 count, per-consumer rate, in-flight queue | Overload/abuse |
| Routing | Route-not-found, no healthy upstream, canary weights | Detect route sai |
| Upstream | Connection errors, timeouts, upstream status | ACK/FC/ECS sức khỏe |
| Business | Conversion, duplicate orders, 409 rate | Gateway 200 không đủ |
| Security | WAF blocks, unusual paths/IPs | Điều tra abuse |
| FinOps | Instance/data-processing/egress, WAF/SLS costs | Chi phí API |

### 21.1. Golden signals

**Traffic, Errors, Latency và Saturation** là nền quan sát. SLO nên đo kết quả **client thực nhận**: upstream trả 200 nhưng thiếu dữ liệu quan trọng thì HTTP SLO vẫn xanh, còn **contract correctness** sai. Phải có contract tests và business invariants.

### 21.2. Tách gateway latency khỏi upstream latency

~~~text
End-to-end latency ≈
  network/TLS
  + gateway auth/WAF/routing/plugins
  + upstream connect/service compute/RDS calls
  + response transfer
~~~

Không suy p95 gateway là thời gian SQL; so timing breakdown, trace ID, backend logs và RDS slow queries.

### 21.3. SLO minh họa cho API đơn hàng

| Indicator | Mục tiêu giả định | Window |
| --- | --- | --- |
| Successful GET order | 99.9% requests hợp lệ không 5xx | 30 ngày |
| P95 GET latency | Dưới 300 ms | 5 phút sustained |
| P99 POST order latency | Dưới 1.5 s | 5 phút |
| Throttled 429 | Theo per-consumer quota duyệt | 10 phút |
| Consumer auth failures | Không tăng bất thường sau release | 15 phút |
| Duplicate order incidents | 0 confirmed | Báo ngay |

Ngưỡng **chỉ là ví dụ**, phải lấy baseline, business SLA và error budget thực tế.

## 22. SLS access logs, request ID và ARMS traces

Cloud-native Gateway có thể chuyển access logs tới **Simple Log Service (SLS)**. Theo tài liệu **Enable gateway log delivery** cập nhật 21/09/2026, bật ở **Instance → Parameters → Observability Parameters → Access Log Shipping Settings**. Gateway có thể không thu phí log shipping riêng, nhưng **SLS ingest/storage/query tính phí**.

### 22.1. Các trường log nên hiểu

| Field/nhóm | Dùng để chẩn đoán |
| --- | --- |
| `response_code` và `response_code_details` | Route so với backend HTTP status |
| `response_flags` | `NR`, `UH`, `UC` theo engine/Envoy |
| `upstream_host` | Backend endpoint nhận request |
| `downstream_remote_address` | Network peer trực tiếp |
| `x-forwarded-for` | Forwarded chain, cần trust policy |
| Host/method/path | Route matching, mask query nhạy cảm |
| Request ID/trace ID | Join gateway với ACK/FC/ARMS logs |
| Bytes in/out | Bandwidth và costs |
| Latency | Gateway/upstream timings nếu bật fields |

FAQ Cloud-native nêu `response_code_details: "route_not_found"` khi request không match route, thường có `response_flags = NR`; `503` có thể do `UH` (no healthy upstream) hoặc `UC` (upstream connection closed). **Không tự kết luận từ HTTP status đơn lẻ.**

### 22.2. SLS query minh họa

~~~sql
-- Chọn Logstore và indexed fields phù hợp.
response_code_details: "route_not_found"

-- Ví dụ thống kê các yêu cầu không match:
response_code_details: "route_not_found"
| SELECT COUNT(*) AS unmatched_requests
~~~

Đây là **SLS log-query syntax**, không phải MaxCompute SQL. Index/schema phải được bật trong Logstore; không ghi request bodies chứa PII chỉ để debug 404.

### 22.3. Distributed tracing

Với ARMS và tracing tích hợp, truyền W3C `traceparent` hoặc request ID tin cậy qua gateway, Spring Boot/FC tới RDS calls. Một số traces thiếu nếu `EnableGenerateRequestId` tắt và client không gửi compliant `x-request-id`; kiểm gateway parameters theo docs. **Không tin tracing baggage/headers từ Internet để làm authorization**.

### 22.4. Log redaction

Không ghi JWT nguyên vẹn, API key/HMAC secrets, cookies/session IDs, signed OSS URLs, payment payload và dữ liệu khách hàng. Cần đủ log tìm nguyên nhân nhưng không tạo kho PII mới; thiết lập SLS retention và permissions theo policy.

## 23. Contract testing: OpenAPI không tự làm backend đúng

Một OpenAPI file hợp lệ cú pháp chưa bảo đảm Spring Boot/FC tuân contract. Cần:

| Test | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Schema lint | Parse, operationId unique, references hợp lệ | Detect typo trước import |
| Mock | Client dùng response giả | Mobile SDK trước khi backend sẵn |
| Consumer contract | Backward compatibility | v1 clients không lỗi khi v2 deploy |
| Backend integration | Route → Spring Boot → RDS/OSS | GET đúng order của tenant |
| Auth negative | No key, expired JWT, wrong `aud`, ungranted consumer | Deny |
| Network | VPC/SG → ACK/FC | Không gặp 503 upstream |
| Performance | p95/p99/QPS/DB connection budget | Không overload |
| Resilience | Timeout, Pod eviction, no healthy endpoint | Error/rollback phù hợp |
| Version | Path/Query/Header, v1/v2 | Không route collision |
| Canary | 95/5, rollback stable | Không hỏng data |
| Observability | SLS/request ID/traces/alerts | Đủ root-cause evidence |

### 23.1. Contract assertions

~~~json
{
  "id": "ord-demo-1001",
  "status": "PAID",
  "totalMinorUnits": 125000,
  "currency": "VND",
  "updatedAt": "2026-11-29T04:00:00Z"
}
~~~

Kiểm field types, status enum, UTC timestamps, `totalMinorUnits >= 0` và không trả PII người khác. Response này **khác** ví dụ OpenAPI đầu bài dùng `total` number; đây là minh họa **breaking change cần version/migration**, không tự đổi v1.

### 23.2. Mock không chứng minh backend đã chạy

API publish **Mock scenario** có thể trả 200 khi ACK service chưa được gọi. Trước production phải test **Single Service/Canary** với backend thật trong staging, kiểm `upstream_host` và business state.

## 24. CI/CD và quản trị cấu hình API theo code

Một pipeline phát hành không nên dựa vào sửa console production thủ công:

~~~mermaid
flowchart TD
    PR["Git PR: OpenAPI + route policies"] --> LINT["OAS lint + validation"]
    LINT --> COMPAT["Compatibility + security tests"]
    COMPAT --> BUILD["Build Spring Boot/FC backend"]
    BUILD --> STAGE["Deploy backend staging"]
    STAGE --> APIG["Apply gateway config staging"]
    APIG --> E2E["Contract + auth + load smoke"]
    E2E --> REVIEW["Change approval"]
    REVIEW --> RELEASE["Deploy/publish production"]
    RELEASE --> CHECK["SLO/canary + rollback gates"]
~~~

### 24.1. Source of truth

| Artifact | Nên version | Lưu ý |
| --- | --- | --- |
| OpenAPI YAML/JSON | PR review, contract versions | Không chứa credentials |
| Gateway instance/domain binding | Staging/prod configuration | DNS/cert references theo môi trường |
| Operations/routes/services | Paths, HTTP methods, backend targets | Drift detection |
| Auth policies | Consumer types, claims, grants | Không commit secrets |
| Throttling/WAF plugins | Algorithms, scope, safe limits | Có thể cần republish |
| Canary weights | 95/5 cùng change record | Rollback bằng policy |
| Client SDK | Generate từ approved OAS | Không publish SDK cũ |
| Smoke tests/runbook | Assertions và error codes | Test staging trước prod |

Cloud-native API Gateway có Alibaba Cloud OpenAPI/management actions cho nhiều cấu hình. **Không giả định mọi setting đều có Terraform resource hoặc automation tương đương UI**; trước khi viết IaC, kiểm action/schema/Region/engine version hỗ trợ. Setting buộc làm tay phải có evidence và config drift detection.

### 24.2. Release strategy

1. Deploy backend v2 lên ACK/FC nhưng chưa nhận public traffic.
2. Apply gateway routes/policies tới staging, smoke test.
3. Kiểm cert, DNS, RAM roles, SG, backend health.
4. Đưa production canary 5% có approval; quan sát error budget.
5. Nếu vượt threshold, đổi traffic về stable; không chỉ revert Git nếu gateway đã thay.
6. Sau ổn định, publish docs/SDK và thông báo consumers.

### 24.3. Secrets trong CI

AppKey/HMAC secret, JWT private signing key, SSL private key và cloud AccessKey không vào Git. CI identity nên dùng RAM role/STS hoặc temporary credentials, tách quyền staging/prod. Audit ai thay consumer, WAF, domain và API routing; approval cho unpublish/delete.

## 25. API inventory và governance

Khi có hàng trăm operations, tổ chức cần **API catalog**:

| Metadata | Ví dụ |
| --- | --- |
| API ID/version | `retail-orders/v1` |
| Owner | `commerce-api` |
| Base path/method | `/shop`, GET/POST orders |
| Deployment | Gateway instance/Region/domain |
| Backend | ACK namespace/Service, FC hoặc fixed IP |
| Consumers | Partner IDs, mobile/web, reporting |
| Auth | JWT + scopes, HMAC cho đối tác |
| Data class | Customer/order PII |
| SLO/quotas | p95/availability/QPS |
| Contract | OpenAPI link/commit/version |
| Deprecation | Sunset date và replacement |
| Logs/security | SLS Logstore, WAF policy |
| FinOps | Billing owner/cost allocation tag |

**API catalog khác resource inventory**: một gateway instance phục vụ nhiều APIs, một Shared REST API có thể publish tới nhiều instances, một backend phục vụ nhiều operations. Dùng owner/IDs để truy vết.

### 25.1. Mức độ rủi ro thay đổi

| Change | Mức rủi ro | Review |
| --- | --- | --- |
| Sửa mô tả/docs | Thấp | API owner |
| Thêm optional response field | Thấp/trung | Contract regression |
| Đổi base path/version usage | Cao | Consumer migration |
| Bật JWT cho v1 đang public | Cao | Security + partner readiness |
| Giảm quota 10 lần | Cao | Capacity + consumer notice |
| Đổi WAF/circuit breaker toàn instance | Cao | SRE + maintenance |
| Xóa domain/unpublish đang dùng | Rất cao | Formal change approval |

### 25.2. Quét shadow APIs

Tìm endpoints có traffic nhưng không owner, domain thiếu cert rotation, consumers idle lâu, v1 đã sunset nhưng vẫn có requests và APIs bật **No Authentication**. Không tự xóa API chỉ vì 7 ngày không có traffic; partner có thể gọi hàng tháng/quý.

## 26. Deprecate, sunset và unpublish đúng quy trình

**Deprecation** thông báo contract sẽ hết hỗ trợ; **sunset** là hạn dự kiến ngừng; **unpublish** là thao tác kỹ thuật khiến API không còn được phục vụ ở phạm vi đã chọn. Ba trạng thái **khác nhau**.

### 26.1. Runbook sunset một version

1. Lập danh sách consumers và mức sử dụng thực tế v1.
2. Publish v2 + migration guide, ví dụ đổi `total` sang `totalMinorUnits`.
3. Thông báo deprecated/sunset date và contact owner theo hợp đồng.
4. Gửi thông báo cho đối tác, thu acknowledgements hoặc extensions có approval.
5. Theo dõi request share v1/v2 và các client còn v1.
6. Chỉ giảm quota v1 có kiểm soát nếu policy và thông báo cho phép.
7. Khi đủ gates, **unpublish đúng version/scope/instance**, không xóa cả gateway.
8. Test v2, xác minh behavior v1 theo contract và cập nhật SDK/catalog.
9. Giữ rollback window nếu policy cho phép; không xóa dữ liệu nghiệp vụ vì retire HTTP route.

### 26.2. Sunset headers và chuẩn HTTP

Có thể dùng HTTP deprecation/sunset metadata theo chuẩn và backend/gateway plugin hỗ trợ, nhưng **không mặc định Cloud-native tự tạo các headers này** khi chọn Unpublish. Kiểm qua integration tests và tài liệu consumer.

### 26.3. Unpublish khác delete

Unpublish route không tự xóa RDS orders, OSS objects hoặc consumer credentials. Khi retire hoàn toàn, còn domain/cert/backend/security resources cần được dọn theo asset lifecycle và retention policy riêng. **Không gộp retire API với hủy dữ liệu.**

## 27. Migration từ Traditional API Gateway sang Cloud-native

Tài liệu Alibaba Cloud **Migrate to Cloud-native API Gateway (manual migration)** cập nhật 14/08/2026 đề xuất export **OAS 3.0**, import metadata, cấu hình lại backend/consumer/policy, test và chuyển DNS dần.

### 27.1. Mapping metadata

~~~text
Traditional:
  API Group: shop-group
    API: GET /orders/{id}
    API: POST /orders
    Environments: TEST / PRE / RELEASE
    Apps: AppKey / AppSecret

Cloud-native:
  Shared REST API: shop-group
    Operation: GET /orders/{id}
    Operation: POST /orders
    Separate gateway instances for staging/production
    Consumers: API key / JWT / HMAC plus authorization
~~~

**API group → REST API**, **API → operation** là mapping chính, nhưng stages, plugins, backend signatures, quotas và domain publishing **không ánh xạ 1:1**.

### 27.2. Migration checklist

| Workstream | Kiểm gì |
| --- | --- |
| Inventory | Groups, APIs, stages, domains, certificates, Apps, plugins, traffic |
| Capability gaps | Marketplace integrations, anti-replay, OCSP, wildcard domain parameters, backend support |
| OpenAPI | Export standard OAS 3.0 theo hướng dẫn |
| Network | Cloud-native instance ở VPC backend reachable; ENI/SG/CEN/PrivateLink |
| Backend | VPC auth → fixed address/DNS, ACK/Nacos/FC khi được hỗ trợ |
| Identity | Consumer credentials/auth policy/grants an toàn |
| Routing | URL/headers/body transformation nếu mappings đổi |
| Limits | Benchmark RPS/p95, quotas, throttling |
| Publishing | Shared REST API/operations/instances/domain |
| Monitoring | SLS/ARMS, baseline per operation |
| Cutover | DNS TTL, staged traffic, rollback |

### 27.3. Những trường hợp không migrate máy móc

Tài liệu migration năm 2026 nêu một số tình huống **chưa khuyến nghị chuyển** theo khả năng lúc công bố: Alibaba Cloud Marketplace, OCSP hoặc `ssl_client_s_dn` pass-through, wildcard domain parameters và anti-replay. Một số backend direct integrations của Traditional như **EventBridge, OSS, Dataphin/DMS** không có tương ứng trực tiếp trong bảng migration Cloud-native. Cần dựng FC/ACK adapter hoặc thay kiến trúc; kiểm feature availability theo engine version/Region trước khi quyết định.

### 27.4. Chuyển DNS dần

1. Tạo Cloud-native instance/cert/domain ở VPC phù hợp.
2. Import OAS 3.0, map operations, verify backend path rewrites.
3. Cấu hình consumers/grants và negative auth tests.
4. Gửi controlled traffic tới endpoint mới, so responses.
5. Hạ DNS TTL **trước** cutover theo DNS policy, giữ gateway cũ trong window.
6. Chuyển một phần traffic bằng cơ chế DNS/client routing đã được duyệt, đo SLO.
7. Chuyển toàn bộ khi đạt; tiếp tục theo dõi traffic gateway cũ.
8. Decommission Traditional trước hạn discontinue sau sign-off.

**DNS không bảo đảm mọi client tuân TTL**: mobile app/CDN/keep-alive hoặc đối tác hardcode IP có thể chậm chuyển. Lập inventory và verify usage lâu hơn một TTL window.

## 28. Runbook troubleshooting: phân biệt gateway, mạng và backend

| Triệu chứng | Tầng có thể lỗi | Kiểm tra |
| --- | --- | --- |
| DNS NXDOMAIN, host sai | DNS/domain | Record/zone, custom domain binding |
| TLS handshake/cert expired | Certificate/SNI | Cert hostname/chain/expiry, TLS policy |
| 404 route not found, `NR` | Gateway routing | Host, base path, version, operation/method |
| 405 hoặc route mismatch | API contract | Method/operation path và version usage |
| 401 sau bật auth | Missing/invalid credentials | Consumer, JWT signature/issuer/aud, API key |
| 403 dù token valid | Consumer grant hoặc backend ACL | Auth policy + tenant permission |
| 429 | Rate-limit plugin/quota | Consumer identity, node count, policy scope |
| 503 có `UH` | No healthy upstream | ACK endpoints/readiness, service discovery |
| 503 có `UC` | Upstream connection closed | Idle timeout, backend restarts/network |
| 502/504 | Network/connection/timeout | SG, route, proxy timeout, application timeouts |
| API returns mock 200 | Publish scenario | Mock vs real backend |
| 200 nhưng dữ liệu sai | Business/schema/cache | Backend request/response, RDS state |
| v2 không có hiệu lực | Publish/config scope | Shared/instance API, republish, version header |
| Canary v2 nhận 100% | Rule order/weights/tag | Percent weights, default route/match |
| No tracing | Request ID config hoặc log delivery | `EnableGenerateRequestId`, ARMS/SLS |
| WAF block false positive | WAF policy | WAF event logs, allowlist/review |
| Chi phí tăng bất ngờ | Gateway/DataProcess/Internet/SLS/WAF | Billing breakdown, retries, response size |

### 28.1. Thứ tự điều tra

1. Thu **UTC timestamp, Region, instance ID, domain, method/path, API version, consumer ID, request ID** (không lưu secrets).
2. Phân loại **DNS/TLS** trước khi xem application.
3. Kiểm **gateway route match** và `response_code_details` trong SLS.
4. Kiểm **consumer authentication/authorization**, policies và thứ tự publish.
5. Kiểm **upstream_host**, route destination, VPC/SG, ACK Endpoints, FC permissions.
6. Kiểm **latency breakdown/trace**, backend logs, RDS/OSS dependencies.
7. Nếu lỗi trùng release, so config, backend versions, canary weights và certificate changes.
8. Áp **rollback nhỏ nhất** đã duyệt: route weights, policy hoặc backend release.
9. Xác minh smoke tests positive/negative, SLO, business correctness và cost.
10. Ghi postmortem owner/action items; đừng chỉ nâng rate limit để làm mất 429 rồi gây RDS outage.

### 28.2. Phân biệt mạng và chính sách

Nếu **GET không token** nhận 401, route/backend có thể vẫn hoàn toàn healthy; không sửa SG. Nếu token valid nhưng 503 `UH`, kiểm service discovery/readiness chứ không đổi JWT secret. Nếu `route_not_found`, đối chiếu hostname/base path/version/HTTP method trước khi mở backend logs.

### 28.3. Không bật debug log nhạy cảm vô thời hạn

Để điều tra request body, chỉ thu mẫu có approval, redact tokens/PII, giới hạn retention, bảo vệ Logstore. Debug mode toàn bộ traffic có thể tăng SLS billing và tạo rủi ro dữ liệu.

## 29. FinOps: chi phí gateway không phải chỉ là số API calls

Tài liệu **Cloud-native API Gateway – Billing overview** 18/06/2026 mô tả ba thành phần lớn của dedicated instances: **gateway instance fees, data processing fees và Internet traffic fees**. Gateway instance có integrated load-balancing capability; chi phí phụ trợ vẫn có thể phát sinh tùy kiến trúc.

~~~text
Total API serving cost ≈
    Cloud-native gateway instance hours/subscription
  + gateway data processing
  + Internet data transfer / network services
  + WAF 3.0 service usage
  + SLS ingest/storage/query + ARMS traces
  + ACK/ECS/FC backend compute
  + RDS/OSS/downstream requests
  + retries, excess traffic, canary double-serving
  + TLS certificates/domain management as applicable
~~~

**Giá thay đổi theo Region, gateway spec, billing mode, edition và lưu lượng**; không hardcode giá USD/giờ từ một vùng vào bài. Dùng Billing Console/cost allocation tags, ngân sách và forecast trước khi tạo instance.

### 29.1. Tính traffic trên một route

Giả sử API nhận **200 req/s** liên tục, response trung bình **10 KiB** và tính đơn giản chỉ chiều response:

\[
200 \times 10 \times 86{,}400 = 172{,}800{,}000\ \text{KiB/ngày}
\approx 164.8\ \text{GiB/ngày}.
\]

Đó là traffic **chỉ chiều response**, chưa cộng headers, inbound requests, protocol overhead, compression, retry, logs, cross-zone và billing rules. Nâng response payload từ 10 lên 100 KiB có thể tăng egress gần **10 lần**, dù số API calls không đổi.

### 29.2. Giảm chi phí mà không phá API SLO

- Dùng pagination và chỉ trả các fields cần thiết; tránh full RDS objects quá lớn.
- Cache **public/non-sensitive GET** có invalidation/vary đúng, không cache riêng tư sai key.
- Rate-limit abusive clients để bảo vệ gateway/backend.
- Tối ưu compression nếu có lợi (xem gateway engine support, CPU cost).
- Scale gateway theo metrics thực, không chọn largest spec chỉ vì peak ngắn.
- Giảm verbose logging/tracing sample rate nhưng giữ đủ security evidence.
- Tách staging và production resources rõ, cleanup **sandbox gateway** sau lab theo approval.

### 29.3. Chi phí ẩn của retry storm

Nếu app retry 3 lần cho mỗi 503, 1.000 req/s gốc có thể biến thành 4.000 attempted req/s; gateway, ACK/FC, RDS và SLS đều chịu tải. Rate-limit và retry budget **giảm chi phí lẫn downtime**, không chỉ tăng hiệu năng.

## 30. Case study: nền tảng bán lẻ mở API cho mobile và đối tác giao hàng

**Bối cảnh giả định:** ứng dụng có 20.000 concurrent users trong một đợt flash sale; checkout API chạy Spring Boot trên ACK, RDS MySQL lưu đơn, FC phát event `order.created`, đối tác giao hàng chỉ xem trạng thái đơn do họ phụ trách. Yêu cầu API public `api.shop.example.test` phải:

- Không lộ thông tin khách hàng giữa tenants/partners.
- Cho phép client cũ dùng v1 trong giai đoạn nâng cấp v2.
- Giới hạn traffic từng partner, vẫn bảo vệ RDS trước spikes.
- Canary backend checkout v2 có rollback trong phút nếu SLO xấu.
- Ghi logs đủ để chẩn đoán, không chứa JWT/API key/PII.
- Có báo cáo QPS/latency/errors, cost và chủ sở hữu mỗi operation.

### 30.1. Các API và quyền

| Operation | Consumer | Auth | Backend | Risk level |
| --- | --- | --- | --- | --- |
| `GET /shop/v1/products/{sku}` | Mobile/web, có thể public theo policy | Public/cache hoặc auth tùy loại | Catalog ACK + Tair | Low/medium |
| `GET /shop/v1/orders/{id}` | User đã login | JWT + backend ownership | Order API ACK/RDS | High, PII |
| `POST /shop/v1/orders` | User đã login | JWT + idempotency key | Checkout ACK/RDS | High, write/duplicate |
| `GET /shop/v1/orders/{id}/status` | Partner shipping | HMAC/consumer grants + backend partner ACL | Order API ACK/RDS | High |
| `POST /shop/v1/jobs/export` | Internal ops | Strong auth/role | FC/EventBridge async workflow | High, data exfiltration |

### 30.2. Architecture

~~~mermaid
flowchart LR
    CLIENT["Mobile/web/partners"] --> DNS["Custom HTTPS domain"]
    DNS --> GW["Cloud-native API Gateway"]
    GW --> POL["JWT/HMAC + quotas/WAF"]
    POL --> ROUTE{"Operation routing"}
    ROUTE --> CAT["Catalog service ACK"]
    ROUTE --> ORDER["Order service ACK"]
    ROUTE --> EX["Export adapter FC"]
    CAT --> CACHE["Tair cache"]
    ORDER --> DB["RDS MySQL"]
    ORDER --> EVT["EventBridge order events"]
    EX --> OSS["OSS restricted exports"]
    GW -. "Log delivery" .-> SLS["SLS"]
    ORDER -. "Traces" .-> ARMS["ARMS"]
~~~

### 30.3. Capacity planning

Giả định benchmark checkout cho thấy mỗi ACK Pod có thể xử lý **75 POST orders/s** trước khi p95 tăng đáng kể, và HPA cho phép 8 Pods ở trạng thái steady:

\[
8 \times 75 = 600\ \text{POST/s lý thuyết}.
\]

Đây là upper bound minh họa, không phải throughput nhà cung cấp bảo đảm. Một thiết kế an toàn có thể giới hạn **400 POST/s toàn route** và **20 POST/s từng consumer** tùy tính chất traffic, có queue/backpressure với user experience phù hợp. Phải kiểm **RDS connection pool, lock contention và dữ liệu thực trong checkout**; gateway autoscale không tự làm RDS scale.

### 30.4. Canary v2 và rollback gates

| Giai đoạn | Traffic v1/v2 | Đo điều gì | Chuyển tiếp khi |
| --- | --- | --- | --- |
| Staging | Test 100% v2 | Contract/security/DB semantics | Toàn bộ tests pass |
| Prod canary | 95/5 | 5xx, p95, duplicate orders, RDS locks | SLO không xấu |
| Prod expanded | 80/20 | Metrics theo backend version | Stable trong cửa sổ xác định |
| Prod majority | 20/80 | Traffic shape, caches, downstream | Consumer correctness |
| Prod stable | 0/100 | SLO dài hơn + cost | Release sign-off |
| Rollback | 100/0 | Dừng lỗi v2, giữ data correctness | Có approval hoặc emergency policy |

Nếu v2 đưa migration DB không tương thích, route rollback không đủ. Áp dụng **expand schema first → deploy compatible backend → contract switch → remove old fields later**.

### 30.5. Quy trình một sự cố giả

Trong canary 20%, `POST /orders` báo 504 tăng và customer retry:

1. Operation p95 tăng, error budget alert trong gateway dashboard.
2. SLS upstream latency tăng ở backend v2, không có 401/403 spikes.
3. ARMS cho thấy v2 giữ RDS transaction lâu; rollback weights v2 về 0.
4. Kiểm **idempotency ledger** để xác nhận không tạo duplicate orders khi client mất response.
5. Reconcile orders và `order.created` events, không reemit blindly.
6. Lưu incident report, fix code transaction/SQL rồi chạy lại staging và canary.

Case này cho thấy **API management, application transactions, security và observability** phải phối hợp; một dashboard gateway “healthy” chưa chứng minh kết quả nghiệp vụ đúng.

## 31. Spring Boot backend: ranh giới giữa gateway và authorization

Gateway xác thực consumer/JWT và có thể forward identity context; để chắc chắn **business ACL** luôn đúng, backend có thể tự xác minh JWT qua Spring Security OAuth2 Resource Server hoặc sử dụng một **trusted identity channel** được thiết kế có mTLS/header hardening. Mẫu dưới dùng trường hợp backend kiểm JWT trực tiếp:

~~~java
// Imports minh họa cho Spring Boot 3 + Spring Security OAuth2 Resource Server.
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/internal/orders")
public final class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{orderId}")
    public ResponseEntity<OrderDto> getOrder(
            @PathVariable String orderId,
            @AuthenticationPrincipal Jwt jwt) {
        // jwt.subject phải được verify bởi Spring Security filter chain.
        // Business layer kiểm ownership bằng identity thực.
        String userId = jwt.getSubject();
        return orderService.findVisibleOrder(userId, orderId)
                .map(ResponseEntity::ok)
                .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
~~~

**Phụ thuộc chưa khai báo trong snippet:** `OrderService` và `OrderDto` là các loại domain của ứng dụng; ứng dụng phải bật Spring Security resource-server JWT validation với issuer/JWKS/audience phù hợp. Không copy snippet rồi cho rằng nó tự chạy nếu chưa có configuration.

### 31.1. Query an toàn ở data layer

~~~sql
-- Predicate MUST lấy userId/tenantId từ verified identity context.
SELECT order_id, status, total_minor_units
FROM orders
WHERE order_id = :orderId
  AND owner_user_id = :verifiedUserId;
~~~

**Binding parameters** qua JDBC/JPA thay vì string concatenation; xác minh role đối tác nếu path truy cập bởi `partnerId`. Với multi-tenant phức tạp, dùng row-level security/ABAC theo thiết kế, không chỉ dựa vào việc user ID “khó đoán”.

### 31.2. Tránh bypass gateway

Nếu order-api được publish public trực tiếp từ ACK LoadBalancer bên cạnh Gateway, attacker có thể gọi backend để **bỏ qua rate limit/WAF**. Bảo vệ service với private ingress/SG, chỉ cho gateway ENI/subnets truy cập; backend vẫn phải auth. Không dùng “ẩn IP” làm lớp bảo mật duy nhất.

### 31.3. Health endpoint

~~~java
@RestController
public final class HealthController {
    @GetMapping("/internal/health/ready")
    public ResponseEntity<Void> ready() {
        // Thực tế: readiness do Spring Boot Actuator/K8s probes quản lý.
        return ResponseEntity.ok().build();
    }
}
~~~

Snippet chỉ minh họa URI, không chứng minh RDS/OSS healthy. Trong production nên dùng **Spring Boot Actuator readiness/liveness**, kiểm upstream health policy và avoid probing dependencies quá nặng khiến mọi Pod unready khi RDS có latency spike.

## 32. Lab 1: thiết kế OpenAPI contract và migration test không cần cloud

**Mục tiêu:** thực hành API-first mà không tạo gateway instance tính phí.

1. Dùng OpenAPI ở mục 7 làm bản `v1`, kiểm tất cả `operationId`, references và status codes bằng OpenAPI validator bất kỳ được tổ chức phê duyệt.
2. Mô tả consumer mobile gọi `GET /orders/{id}` và partner gọi `GET /orders/{id}/status`.
3. Xác định yêu cầu JWT scopes/consumer grants và **resource-level ACL** cho từng operation.
4. Thêm `409` khi `Idempotency-Key` bị dùng lại với body khác.
5. Tạo hợp đồng v2 đổi `total` sang `totalMinorUnits`; giữ v1 không đổi.
6. Lập **compatibility matrix**: client v1 nhận v1, client v2 nhận v2; test missing fields, unknown enums, wrong content type.
7. Đặt owner, data classification, SLA, rate policy, deprecation notice, rollback strategy trong API catalog.

### 32.1. Kết quả cần nộp

| Deliverable | Tiêu chí |
| --- | --- |
| OpenAPI v1/v2 | Parse được, không credentials, operationIds unique |
| Security matrix | Có 401/403/IDOR negative tests |
| Compatibility matrix | Bảo vệ v1 contract |
| Publish plan | Staging/prod, version Path/Query/Header rõ |
| Deprecation notice | Có replacement, owner, time window, contact |
| Cost note | Xác định phí gateway/egress/SLS/WAF/backends |

**Không cần đăng nhập tài khoản Alibaba Cloud** để hoàn thành lab này.

## 33. Lab 2: REST API sandbox trên Cloud-native Gateway

**Điều kiện:** tài khoản sandbox được cấp budget và quyền; gateway instance, VPC/vSwitch, một backend **ACK/FC/fixed endpoint chỉ chứa dữ liệu giả**, domain/cert sandbox đã được phê duyệt. Không tạo gateway hoặc public DNS production khi chưa có authorization.

### 33.1. Quy trình

1. Chọn Region phù hợp và kiểm billing/capacity budget.
2. Dùng **Cloud-native API Gateway → Instances** để xem/khởi tạo sandbox instance theo quyền.
3. Bind VPC/vSwitch/SG và backend service source như **ACK Service** hoặc Function Compute.
4. Kiểm backend readiness qua private network, đừng expose backend public.
5. Tạo HTTPS domain sandbox (nếu có) và certificate hợp lệ.
6. Tạo **Shared REST API** `retail-orders-lab`, base path `/shop` và version usage **Path**.
7. Thêm operation `GET /health` hoặc `GET /orders/{orderId}` trỏ vào backend sandbox.
8. Trong staging, cấu hình consumer auth policy, tạo/authorize sandbox consumer.
9. **Publish** API tới đúng sandbox instance/domain; test response với auth valid và auth invalid.
10. Xem **SLS access logs, gateway response code, upstream host** và latency.
11. Ghi publish description, operation IDs, screenshots và cấu hình rollback.

### 33.2. Ví dụ curl chỉ dùng placeholder

~~~bash
# Địa chỉ giả: đổi sang domain sandbox thật sau khi được phê duyệt.
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer <SANDBOX_TOKEN_REDACTED>" \
  -H "Accept: application/json" \
  "https://api.example.test/shop/v1/orders/ord-demo-1001"
~~~

**Đây là request minh họa**; token placeholder không hợp lệ, domain `example.test` không là tài nguyên thật. Cú pháp `curl --fail-with-body` cần phiên bản curl có hỗ trợ; nếu không, bỏ flag và xem HTTP status riêng. Khi auth policy dùng API key/HMAC, thay bằng request signing/headers theo hướng dẫn gateway/SDK, không nhét secret vào query string.

### 33.3. Dọn môi trường

Gateway sandbox, service, domain/cert bindings và logging có thể phát sinh phí. Chỉ xóa resource **đúng scope lab và không phục vụ ai khác** sau khi owner phê duyệt; không gọi delete instance/cluster của môi trường dùng chung.

## 34. Lab 3: kiểm consumer authorization và chống IDOR

**Mục tiêu:** thấy `valid token` khác `được phép xem order`.

Thiết kế dữ liệu giả:

| Account | Tenant | Order |
| --- | --- | --- |
| user-A | tenant-a | ord-a-001 |
| user-B | tenant-b | ord-b-001 |
| partner-P | shipping-p | Được xem status của ord-a-001 theo assignment |

### 34.1. Các tests

1. Không có credentials gọi GET order: mong đợi **deny**.
2. JWT signature bị thay một byte: deny.
3. JWT expired/wrong `aud`: deny.
4. JWT valid cho user-A gọi `ord-a-001`: 200 nếu owner hợp lệ.
5. JWT valid cho user-A gọi `ord-b-001`: 403/404 theo contract, **không rò PII**.
6. Partner-P có consumer grant status endpoint, gọi chi tiết địa chỉ shipping: deny.
7. Consumer không được authorize API: deny dù JWT/token valid.
8. Nhập `X-User-Id: user-B` giả, kiểm gateway/backend không tin header.
9. Rotate API key/HMAC secret rồi xác minh credential cũ bị revoke theo policy.
10. Kiểm logs không chứa raw JWT/secrets.

### 34.2. Kết luận cần ghi

Tách rõ **gateway validates caller**, **gateway grants allowed operation** và **backend validates ownership/tenant/business rule**; API Gateway không tự đảm bảo IDOR protection trên dữ liệu RDS.

## 35. Lab 4: giới hạn QPS và kiểm 429 mà không tạo load lớn

**Điều kiện:** gateway sandbox và backend giả; **không** gửi 10.000 req/s để thử. Bài này có thể tính bằng bảng tính nếu không có tài khoản.

### 35.1. Thiết lập dự kiến

| Mục | Giá trị lab giả định |
| --- | --- |
| Gateway nodes | 2 |
| Route QPS limit | 10 requests/s total theo policy |
| Per-consumer limit | 3 requests/s cho `sandbox-client` |
| Backend capacity | Ít nhất 30 req/s cho `/health` trong sandbox |
| Test duration | 10–20 giây có approval |
| Expected exceeded requests | 429 hoặc policy-specific rejection |
| Alert | Per-consumer 429 tăng trong test window |

**Cần test thực tế** vì local per-node QPS làm tròn và policy/plugin có thể khác theo engine version. Với limit 10 gateway-level và 2 nodes, theoretical allocation là 5 QPS/node; request distribution có thể uneven.

### 35.2. Bước thực hành

1. Trong sandbox route, cấu hình low QPS limit và consumer-specific policy nếu hỗ trợ.
2. Gửi vài request hợp lệ từng giây để kiểm không throttle ngoài ý muốn.
3. Tăng lên 4–6 request/giây từ **một** consumer trong 10–20 giây, tuyệt đối không tăng unlimited concurrency.
4. Quan sát 429 và response fields; so with upstream logs để xác nhận những requests bị chặn không vào backend.
5. Nếu cần exact global cap, đánh giá cluster plugin Redis-backed và test theo tài liệu.
6. Tắt/restore policy test sau khi hoàn thành, ghi kết quả và billing impact.

**Không** dùng test load thật để “đốt” gateway instance hoặc làm quá tải RDS chia sẻ.

## 36. Lab 5: canary 95/5 và rollback có kiểm soát

**Mục tiêu:** thao tác release management khi cả stable và canary backend đã tồn tại trong sandbox.

1. Chuẩn bị `orders-stable` và `orders-canary`, mỗi backend trả test header khác nhau (`X-Backend-Version`), không có PII.
2. Kiểm route staging đến từng backend và health checks.
3. Trong Publish scenario **By Percentage**, đặt 95% stable + 5% canary; sum=100.
4. Gửi số lượng request có **rate limit thấp**, ví dụ 100–200 calls trong nhiều cửa sổ, ghi phân bố thực tế. **5% chỉ là expected distribution trên mẫu lớn**, không cam kết đúng 5 calls/100.
5. So p95/5xx của từng backend; thử một canary returning 500 để quan sát alerts.
6. Khi canary fail, đổi weights về 100/0 hoặc route stable theo policy đã duyệt, verify traffic.
7. Ghi publish history, release description, configuration version.
8. Không tự xóa backend canary nếu có clients/deployments khác còn sử dụng.

### 36.1. Bài tập mở rộng

Nếu v2 phải đổi `order_amount` từ `DOUBLE` sang `DECIMAL`, hãy thiết kế **expand-and-contract** sao cho stable v1 vẫn đọc/ghi được trong rollback window; nêu vì sao chỉ đổi gateway weights không phục hồi schema cũ.

## 37. Lab 6: diễn tập di chuyển Traditional Gateway bằng tài liệu

**Mục tiêu:** lập kế hoạch migration mà **không** tạo gateway Traditional mới hoặc đổi DNS thật.

### 37.1. Inventory giả

~~~text
Traditional API Group: delivery-partners
  APIs:
    GET /shipping/{orderId}/status
    POST /shipping/callback
  Environments: TEST, RELEASE
  Caller identity: AppKey/AppSecret signature
  Backend: ECS private via VPC authorization
  Domain: partners.example.test
  Plugin: throttling + request mapping
  Business requirement: callback must be replay-protected
~~~

### 37.2. Bài tập

1. Mapping `delivery-partners` thành **Cloud-native Shared REST API** và hai operations.
2. Quyết định **staging/prod instances** thay cho Traditional environments.
3. Export/import định dạng **standard OAS 3.0** trên giấy; ghi những route parameters cần transform.
4. Chọn fixed address/DNS service cho ECS, kiểm ENI/vSwitch/SG.
5. Thiết kế consumer HMAC/JWT grants; kiểm **replay protection** vì migration docs nêu gap khi công bố.
6. Mô tả cách tạo **nonce+timestamp+dedup** tại backend nếu cần bảo đảm non-replay.
7. Thiết kế staged DNS cutover, metrics song song và rollback.
8. Dự toán billing instances/SLS/WAF/network và lịch dừng Traditional trước **21/09/2027 (UTC+8)** nếu thời hạn không thay đổi.

### 37.3. Kết quả mong đợi

Một migration plan **không** chỉ có bảng mapping endpoints; phải bao gồm **consumer migration, anti-replay behavior, security, network, domain/certificate, versioning, rollback và observability**. Mốc ngừng sản phẩm phải được kiểm lại ở trang chính thức trước release.

## 38. Ma trận kiểm thử nghiệm thu API lifecycle

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| A01 | Tạo API với name/base path hợp lệ | Có REST API definition đúng scope |
| A02 | Thêm GET `/orders/{id}` | Method/path unique trong API |
| A03 | Thêm duplicate method/path | Bị từ chối hoặc ngăn ở validation |
| A04 | Request/Response Definition có `minLength` | **Không** tự runtime validate nếu chưa có plugin/backend |
| A05 | Import OpenAPI malformed | Precheck báo lỗi |
| A06 | Shared API bật version management | Hỗ trợ Path/Query/Header usage theo cấu hình |
| A07 | Instance-scoped API cố Add Version | Không hỗ trợ theo docs hiện hành |
| A08 | Publish Shared API tới staging instance | Route chỉ ở instance/domain được chọn |
| A09 | Publish chưa gắn backend service | Không nhận production traffic thành công |
| A10 | Domain DNS không trỏ gateway | Client không tới API dù đã Publish |
| A11 | HTTPS cert sai hostname/hết hạn | TLS handshake bị từ chối/cảnh báo |
| A12 | Backend ACK in private VPC nhưng SG sai | Network/upstream lỗi, không sửa bằng auth |
| A13 | Backend service source ACK endpoints stale | Phải kiểm discovery/health/refresh |
| A14 | Mock response trả 200 | Không được coi backend thật đã chạy |
| A15 | JWT missing/expired/wrong audience | Auth deny |
| A16 | JWT valid nhưng consumer chưa authorize | Không gọi được API |
| A17 | Consumer hợp lệ gọi tenant/order khác | Backend ACL từ chối, không lộ PII |
| A18 | Client gửi `X-User-Id` giả | Không bypass backend identity |
| A19 | API key/HMAC secret bị rotate | Key cũ không còn quyền theo policy |
| A20 | HTTPS gateway nhưng HTTP backend | Phải đánh giá TLS upstream riêng |
| A21 | Bật WAF route-level | Kiểm Region/cost/restart impact |
| A22 | Gateway throttling QPS=1001, 2 nodes | Local distribution làm tròn theo docs |
| A23 | Header rate limiting từ untrusted tenant header | Không cho bypass quotas |
| A24 | Traffic vượt quota | 429/policy rejection; backend không overload |
| A25 | Không healthy upstream endpoints | Có 503/UH và runbook |
| A26 | Upstream connection đóng sớm | 503/UC hoặc lỗi tương ứng |
| A27 | Host/path/version không match | 404/NR route_not_found |
| A28 | POST order timeout sau DB commit | Idempotency tránh tạo duplicate |
| A29 | Canary 95/5 | Weights=100; kiểm actual distribution |
| A30 | Canary v2 lỗi | Rollback route về stable và verify |
| A31 | Backend DB migration breaking | Gateway rollback **không** tự cứu dữ liệu |
| A32 | Gateway plugin đổi nhưng chưa republish | Xem publish/enable semantics theo policy |
| A33 | Publish history ghi release | Có evidence gần đây, không coi backup vô hạn |
| A34 | SLS access log bật | Query route flags/status được, có phí SLS |
| A35 | Request ID xuyên gateway/ACK/FC | Trace join được hoặc có plan khi thiếu |
| A36 | Logs chứa JWT/query PII | Bị security review chặn |
| A37 | API v1 Deprecated nhưng client còn dùng | Có notice và migration plan, không unpublish sớm |
| A38 | Unpublish v1 | v2 vẫn hoạt động đúng scope, data không bị xóa |
| A39 | Traditional Group export OAS 3.0 | Mapping đúng API→operation |
| A40 | Traditional Stage sang Cloud-native | Tách instances; không giả Stage object |
| A41 | Traditional dùng anti-replay | Compatibility gap được xử lý trước cutover |
| A42 | API cost vượt budget | Có breakdown gateway/data/egress/WAF/SLS/backend |
| A43 | Scale gateway nhưng RDS bão hòa | Quota/concurrency điều chỉnh theo backend |
| A44 | Release không có owner/rollback | Block production approval |
| A45 | Gateway instance/delete domain ngoài sandbox | Bị chặn nếu không có explicit production change |

**Bằng chứng nghiệm thu** gồm `API ID`, `Operation ID`, Region, instance, domain, OAS hash/version, backend service, consumer/policy grants, timestamps, HTTP status, request ID, SLS fields, p95/p99, data correctness và phí. **Không** kết luận chỉ từ một screenshot API Publish thành công.

## 39. Checklist API Gateway trước production

### 39.1. Product và network

- [ ] Đã chọn **Cloud-native API Gateway** cho API mới, không tiếp tục mua Traditional sau mốc dừng.
- [ ] Với Traditional hiện hữu, có migration plan và tracking deadline.
- [ ] Region, VPC/vSwitch và gateway instance spec phù hợp backend và billing.
- [ ] Gateway có quyền service discovery/invoke FC theo least-privilege policy.
- [ ] ACK/Nacos/FC/fixed endpoint service đã đăng ký, health checks và network SG cho phép.
- [ ] Backend không public bypass gateway ngoài những đường được phê duyệt.
- [ ] Custom domain/DNS/SNI/TLS cert đúng, có rotation và HTTPS-only.
- [ ] Nếu China mainland domain, ICP requirements được giải quyết.

### 39.2. Contract và version

- [ ] API-first OpenAPI spec được lint/review, không có secrets hoặc PII samples thật.
- [ ] Paths/methods/operationIds unique, request/response/error schemas rõ.
- [ ] Nhớ **Operation definitions không tự runtime validate** payload.
- [ ] REST API Shared/Instance scope được chọn theo nhu cầu versioning.
- [ ] Version usage Path/Query/Header được test qua gateway thực tế.
- [ ] Các breaking changes có new version và migration notice.
- [ ] SDK/docs generate từ version approved, không phải draft cũ.
- [ ] Có deprecation và sunset policy, owner và consumer inventory.

### 39.3. Security và policy

- [ ] Consumer JWT/API key/HMAC policy được cấu hình, **authorize đúng consumer**.
- [ ] Valid JWT không đồng nghĩa được xem mọi record; backend có tenant ACL.
- [ ] Auth secrets được quản lý bằng secret store, rotate, không lộ trong Git/SLS.
- [ ] Không dùng `X-User-Id` public làm nguồn identity.
- [ ] Có rate/concurrency/timeout budget theo backend capacity và client category.
- [ ] Rate keys không spoofable, local vs cluster limit semantics được hiểu đúng.
- [ ] WAF/CORS/security plugins phù hợp, không nhầm CORS là authentication.
- [ ] API POST có idempotency và bounded retries; không double charge/order.
- [ ] RDS/OSS data policies và retention được tuân thủ.

### 39.4. Release và observability

- [ ] Staging gateway/instance tách production, đã test VPC backend path.
- [ ] Publish scenarios/weights/route conditions được review, canary sum=100%.
- [ ] Change ticket, OpenAPI commit, route policy, backend version và rollback path lưu lại.
- [ ] Theo dõi last publish history và giữ config trong version control.
- [ ] Contract + security + load + failure + rollback tests đạt.
- [ ] SLS log delivery bật theo policy; mask tokens/PII và set retention.
- [ ] Trace/request IDs liên kết gateway và backend, ARMS/SLS có quyền truy cập phù hợp.
- [ ] Có alerts 5xx/429/p95/no healthy upstream/cert expiry/consumer abuse.
- [ ] Billing gateway/data/egress/WAF/SLS/ACK/FC/RDS có budget và tags.
- [ ] Có runbook từ DNS/TLS tới auth/routing/upstream, incident owner và SLA.
- [ ] Không unpublish hoặc delete production khi chưa phê duyệt và xác minh consumer migration.

## 40. Sai lầm phổ biến

| Sai lầm | Hậu quả | Thiết kế đúng |
| --- | --- | --- |
| “Traditional API Gateway vẫn nên mua mới cho lab production” | Sản phẩm đã ngừng mua mới và có EOL | Cloud-native là hướng chính |
| “Cloud-native có Stage TEST/PRE/RELEASE giống Traditional” | Sai config môi trường | Tách gateway instances/domain |
| “API Group cũ là một operation mới” | Route mapping sai | API Group → REST API, API → operation |
| “Instance-scoped API hỗ trợ Add Version như Shared” | Không có menu/tính năng | Dùng Shared API nếu cần version feature |
| “Bật OpenAPI schema là gateway tự validate mọi JSON” | Input invalid vượt gateway | Backend/plugin validation được cấu hình |
| “Publish là DNS/certificate và backend tự sẵn sàng” | Client không gọi được | Test DNS/TLS/network |
| “Gateway HTTPS nghĩa backend cũng HTTPS” | Chặng upstream có thể plaintext | TLS/mTLS upstream theo policy |
| “API key trên frontend an toàn vì HTTPS” | Key bị lộ trong app bundle | User login JWT/IdP, private secrets ở server |
| “JWT hợp lệ = được đọc mọi order” | IDOR/tenant leakage | Backend ACL/ABAC |
| “Bật consumer auth không cần cấp quyền cho consumer” | API bị chặn | Gắn authorization |
| “HMAC luôn chống replay” | Replay POST/payment | Timestamp/nonce/dedup theo capability |
| “Header tenant ID bất kỳ đủ làm rate-limit key” | Caller đổi ID bypass quota | Verified claims/consumer |
| “CORS bảo mật API” | Curl/server clients vẫn truy cập | Auth và resource permissions |
| “WAF thay SQL validation” | Lộ SQL injection/logic bug | Parameterization + WAF |
| “Gateway QPS limit luôn exact global trên multi-node” | Lệch quota theo node | Test local vs cluster algorithm |
| “Gateway autoscale thì RDS không bao giờ nghẽn” | DB saturated | Capacity budget end-to-end |
| “Retry POST sau 504 luôn an toàn” | Duplicate orders/payments | Idempotency ledger |
| “Canary rollback phục hồi database schema” | v1 không đọc được data mới | Expand-and-contract |
| “Mock 200 chứng minh backend đã được gọi” | Không phát hiện network failure | Staging real-upstream tests |
| “X-Forwarded-For từ Internet luôn đáng tin” | Spoof client IP | Trusted proxy rules |
| “Không có access logs thì vẫn debug được mọi lỗi 503” | Không xác định upstream/response flags | SLS + request ID |
| “Publish History giữ mọi version mãi mãi” | Mất config rollback | Source control và backups |
| “Unpublish v1 tức là xóa dữ liệu của v1” | Nhầm API lifecycle với data lifecycle | Decommission theo từng tầng |
| “Cloud-native migration chỉ là đổi DNS” | Mất auth/route/replay/security | Metadata, network, capability gap review |
| “Gateway là nguyên nhân duy nhất của 502/503” | Sửa sai tầng | Route flags, network, health, backend logs |
| “Bật WAF tích hợp tức WAF 3.0 miễn phí” | Surprise bill | WAF service billed separately |
| “SLS shipping không tính phí nghĩa SLS miễn phí” | Log ingest/storage/query phí | FinOps logs |
| “API không có request 7 ngày có thể xóa” | Partner jobs monthly bị gãy | Consumer inventory và sunset notice |

## 41. Câu hỏi tự kiểm tra

**1. API Gateway và ALB khác nhau thế nào?** ALB phân phối HTTP traffic và routing; Cloud-native API Gateway bổ sung lớp quản lý **API lifecycle, operations/consumers/version/auth/plugin policies**.

**2. Alibaba Cloud ưu tiên gateway nào cho API mới trong 11/2026?** Cloud-native API Gateway; Traditional có lộ trình discontinuation.

**3. Khi nào Traditional API Gateway dừng phục vụ hoàn toàn theo thông báo 2026?** **21/09/2027 00:00 UTC+8**, cần kiểm lại khi triển khai.

**4. API Group Traditional tương ứng gì trong Cloud-native?** Một REST API; từng API cũ tương ứng operation.

**5. Cloud-native có Stage TEST/PRE/RELEASE như Traditional không?** Không; tách bằng instances/domain/backend resources.

**6. Shared REST API khác Instance-scoped REST API thế nào?** Shared definition ngoài instance có thể publish nhiều instances và hỗ trợ version management; instance-scoped cô lập trong instance, không Add Version theo docs hiện hành.

**7. Những version usage nào được Cloud-native Shared REST API hỗ trợ?** Path, Query hoặc Header khi cấu hình version management.

**8. Với base path `/shop`, version Path `v1`, operation `/orders/{id}`, đường dẫn public là gì?** `/shop/v1/orders/{id}` trên domain đã publish.

**9. Request Definition của REST operation có tự validate body JSON runtime không?** Không; chủ yếu phục vụ SDK/docs, cần backend/plugin runtime validation.

**10. Consumer authentication khác consumer authorization?** Auth xác minh caller; authorization cho phép consumer gọi API được chọn.

**11. JWT valid có cho phép user-A xem order user-B không?** Không; backend phải kiểm ownership/tenant.

**12. HMAC có tự đảm bảo chống replay không?** Không, phải kiểm nonce/timestamp/dedup và capability thực tế.

**13. API key có nên để trong JavaScript bundle?** Không, có thể bị đọc và sử dụng trái phép.

**14. CORS có ngăn curl gọi API không?** Không; CORS là chính sách browser.

**15. Rate-limit theo `X-Tenant-ID` do client tự gửi an toàn không?** Không, phải dùng verified consumer/identity.

**16. Gateway QPS=1001, hai nodes thì policy có thể tính mỗi node bao nhiêu?** 501 QPS/node theo quy tắc làm tròn trong tài liệu.

**17. Tại sao phải phân biệt rate limit local/cluster?** Local counters và distribution có thể khiến tổng requests không bằng đúng global threshold tuyệt đối.

**18. Khi nhận 429 client nên làm gì?** Bounded retry/backoff theo hợp đồng và `Retry-After` nếu có; không flood.

**19. Khi POST /orders timeout sau DB commit, làm sao tránh trùng?** Server lưu `Idempotency-Key` + request fingerprint và kết quả theo transaction.

**20. Canary 95/5 có nghĩa chính xác 5 request trong 100 luôn tới v2 không?** Không; đó là tỷ lệ mong đợi trên mẫu đủ lớn.

**21. Nếu canary làm sai schema RDS, đưa route về stable đã đủ chưa?** Chưa; cần backward-compatible migration/rollback data plan.

**22. SLS `response_flags = NR` cho biết gì?** Request không match route; kiểm host/base path/version/method.

**23. `UH` và `UC` gợi ý gì?** `UH` no healthy upstream; `UC` upstream connection closed theo FAQ.

**24. SLS log delivery gateway có miễn phí tất cả không?** Không; SLS storage/query/ingest vẫn có phí.

**25. Vì sao cần request ID/trace?** Liên kết gateway errors với ACK/FC/DB calls để tìm root cause.

**26. Publish API xong mà DNS chưa đúng thì sao?** Client vẫn không tới được endpoint đúng.

**27. Gắn HTTPS ở gateway đã mã hóa hop tới ACK chưa?** Không tự động; kiểm upstream TLS riêng.

**28. Publish History có bao nhiêu records theo docs 08/2026?** **10 bản ghi gần nhất**.

**29. Unpublish có tự xóa RDS orders không?** Không; API lifecycle và data lifecycle riêng.

**30. Những chi phí chính của dedicated Cloud-native Gateway?** Instance fees, data processing, Internet traffic, cộng WAF/SLS/backend/network liên quan.

**31. Có thể bỏ qua ICP filing khi custom domain ở China mainland Region?** Không mặc định; xem yêu cầu ICP của Region/domain.

**32. WAF có thay backend SQL injection prevention không?** Không; vẫn dùng parameterized queries/validation.

**33. Cloud-native migration có tự giữ AppKey/AppSecret semantics y hệt Traditional không?** Không, phải map consumer authentication/authorization và kiểm capability gaps.

**34. Backend nhận `X-User-Id` do client gửi có tin được không?** Không nếu không qua trusted gateway/identity verification.

**35. Một API không có owner nhưng vẫn có traffic nên làm gì?** Bổ sung ownership, audit consumers và policy trước khi quyết định deprecate.

**36. Tại sao cần kiểm SLO riêng từng backend version trong canary?** Tổng metrics có thể che lỗi v2 chỉ chiếm 5%.

**37. JWT signature và claims phải được kiểm những gì?** Thuật toán, issuer, audience, expiry, key rotation và business scopes.

**38. Vì sao không log token vào SLS?** Gây rò credentials và tạo kho dữ liệu nhạy cảm.

**39. Một API v1 đã được deprecated thì có phải xóa ngay không?** Không; cần thời gian migration, usage tracking và sunset approvals.

**40. Dấu hiệu gateway 503 nhưng app không có lỗi code là gì?** Có thể không healthy endpoints, SG/network hoặc upstream connection; xem gateway logs/flags và readiness.

## 42. Tài liệu chính thức Alibaba Cloud và tài liệu kỹ thuật

Các nguồn dưới đây được đối chiếu với tài liệu Alibaba Cloud trong **năm 2026** (phần lớn cập nhật từ tháng 05 đến 10/2026), trước ngày viết bài **29/11/2026**. Tính năng, Region, quota, engine version, migration deadline và billing có thể thay đổi sau thời điểm này. Khi triển khai hãy kiểm docs/Console đang áp dụng:

1. [API Gateway – Quick start](https://www.alibabacloud.com/help/en/api-gateway/quick-start) – lựa chọn Cloud-native API Gateway cho microservices và AI Gateway cho AI.
2. [Cloud-native API Gateway – Product overview](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/product-overview/what-is-cloud-native-api-gateway) – kiến trúc gateway traffic, security, API lifecycle.
3. [Traditional API Gateway – Product introduction and retirement](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/product-overview/what-is-api-gateway) – **23/08/2026, 21/03/2027, 21/09/2027 (UTC+8)**.
4. [Traditional → Cloud-native migration](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/use-cases/migrate-existing-api-gateway-instances-to-cloud-native-api-gateway) – API group→API, API→operation, OAS 3.0, domain, VPC, anti-replay và những khác biệt.
5. [Cloud-native API Gateway – API management](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/api-management/) – REST, HTTP, WebSocket API.
6. [Cloud-native – REST API introduction](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/rest-api/) – consumer auth, publishing/import/export, SDK.
7. [Cloud-native – REST API lifecycle](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/getting-started/api-lifecycle-management) – design, define operation, publish, debug, unpublish.
8. [Cloud-native – Create an API and operation](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-an-api-and-add-an-operation) – Shared/Instance-scoped API, base path, version usage, schema docs-only.
9. [Cloud-native – Manage REST APIs](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/manage-rest-apis) – publish scenarios, API versions, last 10 publication records, SDK generation.
10. [Cloud-native – Create a gateway instance](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-gateway) – VPC/vSwitch, roles, capacity và options.
11. [Cloud-native – Service management](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/service/) – ACK/Nacos/FC/DNS/fixed backends, health check và versions.
12. [Cloud-native – Manage service sources](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-service-source) – ACK/MSE registry integration, security groups.
13. [Cloud-native – Create a domain](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-a-domain-name) – HTTPS/cert/wildcard/ICP filing.
14. [Cloud-native – Change domain protocol/certificate](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/change-the-protocol-and-certificate-of-the-domain-name) – TLS certificate update.
15. [Cloud-native – Configure consumer authentication](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-an-authentication-policy) – API key/JWT/HMAC, consumer grants, republish requirement.
16. [Cloud-native – Configure route-level authentication](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-an-authentication-policy-2) – route policy, authorization.
17. [Cloud-native – Configure throttling policies](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-a-throttling-policy) – QPS per gateway and per node, concurrency/circuit breaker.
18. [Cloud-native – Key-rate-limit plugin](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/key-rate-limit-plugin) – throttling by request parameter/header.
19. [Cloud-native – Throttling plugins](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/flow-control/) – cluster-level/Redis-backed policies.
20. [Cloud-native – Platform plugins](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/platform-plug-ins/) – authentication, throttling, security, transmission.
21. [Cloud-native – Enable WAF](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-web-application-firewall) – WAF 3.0 instance/route integration, billing.
22. [Cloud-native – View REST API monitoring](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/view-the-monitoring-data-of-apis-and-operations) – QPS, latency, success, status and traffic.
23. [Cloud-native – Enable gateway log delivery](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-gateway-log-delivery) – SLS access logs and cost.
24. [Cloud-native – FAQ/troubleshooting](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/support/faq) – response flags `NR`, `UH`, `UC` và request ID.
25. [Cloud-native – Billing overview](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/product-overview/billing-overview) – dedicated instance, data processing, Internet traffic.
26. [Cloud-native – Engine versions](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/product-overview/engine-version-description) – feature availability và bản cập nhật.
27. [Traditional – API authentication](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/api-authentication/) – AppCode, AppKey/AppSecret, JWT.
28. [Traditional – API authorization](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/api-authorization) – app grants trong hệ cũ.
29. [Traditional – Digest authentication signing](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/use-digest-authentication-to-call-an-api) – request signature semantics.
30. [Cloud-native – Gateway management](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/gateway-management/) – instance settings, SG, WAF, autoscaling.

### Tổng kết

**API Gateway và quản lý vòng đời API** là bài toán **thiết kế hợp đồng, kiểm soát truy cập, điều phối request, phát hành an toàn và vận hành có chứng cứ**, không phải chỉ dựng một HTTP reverse proxy. Trên Alibaba Cloud cuối năm 2026, nên ưu tiên **Cloud-native API Gateway** cho hệ thống mới; với Traditional hiện hữu phải có kế hoạch migration vì **mốc discontinued năm 2027**.

Một API production đúng cần **OpenAPI được review**, runtime validation ở backend, consumer authentication cùng authorization thực tế, private networking, HTTPS, rate limit bảo vệ RDS, canary/rollback, version/deprecation notice, SLS/ARMS observability, dashboard SLO và FinOps. **Công bố một endpoint thành công chỉ là điểm giữa vòng đời**: phải chứng minh client được phục vụ đúng, dữ liệu an toàn, hệ thống chịu tải, sự cố có thể điều tra và một API cũ được ngừng mà không làm đứt các consumer đang có trách nhiệm hỗ trợ.
