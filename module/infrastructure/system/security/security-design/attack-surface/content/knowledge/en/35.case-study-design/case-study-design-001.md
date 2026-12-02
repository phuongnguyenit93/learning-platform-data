# Vẽ attack surface của web app

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích attack surface của web application và mục đích của sơ đồ attack surface.
- Xác định scope, actor, asset, entry point, component, data store, integration và trust boundary.
- Thu thập thông tin từ kiến trúc, DNS, gateway, API inventory, code, cloud và telemetry.
- Vẽ sơ đồ kiến trúc và luồng dữ liệu ở mức đủ chi tiết để review bảo mật.
- Nhận diện public endpoint, giao diện quản trị, API, identity flow, upload/download và dependency bên thứ ba.
- Gắn threat, control và attack path vào từng thành phần hoặc luồng.
- Xác minh sơ đồ bằng evidence, đánh dấu giả định và cập nhật theo thay đổi hệ thống.

## 1. Bối cảnh: vì sao cần vẽ attack surface?

Một web application thường không chỉ là một web server. Người dùng có thể truy cập qua domain, CDN, WAF, load balancer, reverse proxy hoặc API gateway; frontend gọi nhiều API; backend sử dụng identity provider, database, cache, object storage, message broker và dịch vụ của vendor. Hệ thống còn có môi trường staging, giao diện quản trị, endpoint health/metrics, pipeline CI/CD và các kênh vận hành.

Nếu chỉ nhìn vào trang web hoặc danh sách server, nhiều điểm vào và đường truyền dữ liệu sẽ bị bỏ sót. Một API cũ vẫn có thể được mobile client sử dụng; một storage bucket có thể được truy cập trực tiếp; một webhook có thể nhận request từ vendor; một service identity có thể truy cập database qua đường mạng nội bộ. Những quan hệ này quyết định attack surface thực tế.

**Attack surface của web app** là tập hợp các điểm tương tác, tài sản, dịch vụ, danh tính, luồng dữ liệu và ranh giới tin cậy mà người dùng, hệ thống hoặc đối tượng bên ngoài có thể tác động tới. Vẽ attack surface là quá trình mô tả các thành phần và quan hệ đó bằng sơ đồ có thể kiểm chứng.

Trong module SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, sơ đồ giúp:

- Nhìn thấy ứng dụng công bố những điểm vào nào.
- Xác định dữ liệu đi từ actor tới component và data store nào.
- Phân biệt vùng public, partner, application, data và management.
- Nhận diện trust boundary và điểm chuyển quyền.
- Nối vulnerability finding với asset và attack path.
- Xác định vị trí cần control, monitoring và kiểm thử.
- Phát hiện component, endpoint hoặc dependency chưa có owner.

Sơ đồ không phải bằng chứng rằng hệ thống an toàn. Nó là mô hình để đặt câu hỏi, xác minh bằng cấu hình/runtime evidence và theo dõi thay đổi.

## 2. Attack surface và các khái niệm liên quan

### 2.1 Attack surface

Attack surface gồm các điểm mà một actor có thể tương tác với hệ thống hoặc ảnh hưởng tới trạng thái, dữ liệu và hoạt động của nó. Với web app, các điểm đó có thể là:

- Domain, subdomain, IP, port, listener và TLS endpoint.
- Trang web, form, route, API endpoint và HTTP method.
- Authentication, session, token, password reset và account recovery.
- Upload, download, export, import, webhook và callback.
- Admin, debug, health, metrics và management endpoint.
- API giữa microservice và service identity.
- Database, cache, object storage, queue và search index.
- CI/CD, source repository, package registry và deployment interface.
- SaaS, analytics, payment, email/SMS và các tích hợp bên ngoài.

### 2.2 Entry point

Entry point là điểm mà actor hoặc hệ thống khác bắt đầu tương tác với ứng dụng. Ví dụ: HTTPS public ingress, API gateway, SSO callback, webhook endpoint, VPN, admin console hoặc service-to-service listener.

Một hostname không nhất thiết tương ứng với một entry point duy nhất. Một host có thể định tuyến nhiều path tới nhiều service; một API gateway có thể có nhiều listener hoặc route; một endpoint có thể được gọi từ nhiều trust zone.

### 2.3 Trust boundary

Trust boundary là ranh giới nơi dữ liệu, request hoặc quyền đi từ một vùng có mức tin cậy/chính sách khác sang vùng khác. Ví dụ:

- Internet tới public ingress.
- Browser tới backend API.
- Partner network tới integration gateway.
- Application service tới database.
- Workload identity tới cloud control plane.
- CI/CD runner tới production deployment.
- SaaS vendor tới webhook receiver.

Tại mỗi boundary, xác định ai gửi, ai nhận, dữ liệu nào đi qua, danh tính được xác minh ra sao và control nào áp dụng.

### 2.4 Data flow và attack path

Data flow mô tả dữ liệu hoặc request di chuyển qua component nào. Attack path mô tả chuỗi bước mà một actor có thể tận dụng để đạt mục tiêu, ví dụ từ public API tới service identity rồi tới database.

Một sơ đồ attack surface tốt thể hiện được cả luồng hợp lệ và các điểm có thể bị lạm dụng. Không tự giả định một kết nối đồng nghĩa với quyền truy cập; cần ghi rõ authentication, authorization và network policy.

## 3. Xác định scope trước khi vẽ

Trước khi lập sơ đồ, thống nhất phạm vi để tránh thiếu hoặc đưa nhầm tài sản vào mô hình.

### 3.1 Scope ứng dụng

Ghi nhận:

- Tên ứng dụng, service owner và business owner.
- Domain, subdomain, hostname, API host và environment.
- Production, staging, development, test và disaster recovery.
- Cloud account, subscription, project, region, cluster hoặc network zone.
- Frontend, backend, API, admin, worker và scheduled job.
- Data store, file storage, backup và message infrastructure.
- Identity provider, SSO, service identity và privileged account.
- Vendor, SaaS, payment, email, analytics và partner integration.

### 3.2 In scope và out of scope

Đánh dấu rõ component được phép review và component chỉ được thể hiện như dependency. Ví dụ, một web app gọi payment provider có thể cần vẽ provider và data flow, nhưng kiểm thử trực tiếp provider có thể nằm ngoài quyền được cấp.

Không mở rộng scope chỉ vì phát hiện hostname, IP hoặc dependency trong quá trình vẽ. Ghi nhận quan hệ, owner và câu hỏi cần xác minh; mọi hoạt động kiểm tra chủ động phải tuân thủ ủy quyền.

### 3.3 Mục tiêu của sơ đồ

Chọn mục tiêu cụ thể:

- External attack surface: điểm vào từ Internet và partner.
- Internal attack surface: service, port và luồng giữa các zone.
- Identity attack surface: user, role, token, service identity và quyền.
- Data attack surface: nguồn, nơi lưu, nơi xử lý và nơi chia sẻ dữ liệu.
- Management/operations surface: admin, CI/CD, monitoring và control plane.
- End-to-end application surface: tổng hợp các lớp trên cho một business workflow.

Một sơ đồ có thể có nhiều view. Không cố nhồi mọi chi tiết vào một hình khiến quan hệ khó đọc.

## 4. Thu thập thông tin để dựng sơ đồ

Kết hợp tài liệu, cấu hình và bằng chứng runtime. Không dựa hoàn toàn vào một bản kiến trúc cũ.

### 4.1 Tài liệu kiến trúc và service catalog

Thu thập architecture diagram, deployment diagram, API specification, data flow diagram, service catalog, owner, criticality, RTO/RPO và dependency. Ghi version, thời điểm cập nhật và người xác nhận.

### 4.2 DNS, certificate và edge configuration

Đối chiếu domain/subdomain, A/AAAA/CNAME, certificate SAN, CDN, WAF, load balancer, reverse proxy và API gateway. Xác định listener, routing rule, TLS termination và backend target.

### 4.3 Cloud và network configuration

Thu thập resource inventory, VPC/VNet, subnet, route, firewall, security group, network ACL, private endpoint, NAT, peering, ingress và egress policy. Xác định public IP, private IP, IPv6 và đường quản trị.

### 4.4 Application/API inventory

Dùng route list, OpenAPI, gateway route, browser traffic và application log được phép để xác định path, method, version, auth requirement, input/output và consumer. Tách endpoint public, internal, admin và legacy.

### 4.5 Identity và secrets

Xác định identity provider, OAuth/OIDC flow, SAML, session store, MFA, role, group, service account, workload identity, secret manager, API key và certificate. Ghi quan hệ quyền ở mức đủ để hiểu đường truy cập.

### 4.6 Data store và luồng dữ liệu

Đối chiếu database, cache, object storage, file share, queue, search, backup và analytics. Ghi loại dữ liệu, classification, encryption, retention, replication và consumer.

### 4.7 Runtime telemetry

Access log, trace, flow log, WAF, service mesh, DNS resolver và audit event có thể xác nhận kết nối thực tế. Chú ý giới hạn thời gian quan sát và che dữ liệu nhạy cảm.

## 5. Xác định actor và tài sản

### 5.1 Actor

Actor là người dùng hoặc hệ thống tương tác với ứng dụng:

- Anonymous visitor.
- Customer hoặc end user.
- Support/operator.
- Administrator.
- Partner application.
- Mobile/desktop client.
- Internal service hoặc background worker.
- Vendor/SaaS integration.
- CI/CD automation identity.

Mỗi actor có mục tiêu, credential, quyền và vùng mạng khác nhau. Không gộp tất cả actor đã đăng nhập thành một nhóm nếu họ có role hoặc tenant khác nhau.

### 5.2 Asset

Các nhóm asset cần thể hiện:

- Business application và microservice.
- Domain, API, listener và network endpoint.
- Identity, role, token và secret.
- Database, bucket, queue và file store.
- Container, VM, cluster, function và managed service.
- Repository, artifact, build runner và deployment target.
- Certificate, DNS zone và cloud control plane.

Gắn asset ID hoặc tên chuẩn từ inventory nếu có. Nếu chưa xác minh, dùng nhãn unknown và ghi nguồn cần kiểm tra.

## 6. Vẽ các lớp kiến trúc web app

Một sơ đồ có thể chia thành các lớp từ bên ngoài vào bên trong:

1. Actor và client.
2. DNS, Internet edge, CDN, WAF và load balancer.
3. Reverse proxy, ingress và API gateway.
4. Frontend/web application.
5. Backend/API và business service.
6. Identity, session và authorization service.
7. Data store và message infrastructure.
8. External/vendor integration.
9. Management, monitoring và CI/CD.

Không phải ứng dụng nào cũng có đủ các lớp này. Chỉ thể hiện thành phần có bằng chứng hoặc đánh dấu giả định.

~~~mermaid
flowchart TB
    U[Customer / Browser / Mobile] --> DNS[Public DNS]
    DNS --> EDGE[CDN / WAF / Load Balancer]
    EDGE --> GW[Ingress / API Gateway]
    GW --> WEB[Web Frontend]
    GW --> API[Application API]
    WEB --> API
    API --> IDP[Identity Provider]
    API --> DB[(Application Database)]
    API --> OBJ[(Object Storage)]
    API --> MQ[Message Broker]
    MQ --> WORKER[Background Worker]
    WORKER --> VENDOR[Email / Payment Vendor]
    OPS[Admin / Operations] --> MGMT[Management Gateway]
    MGMT --> API
    CI[CI/CD Pipeline] --> DEPLOY[Deployment Platform]
    DEPLOY --> WEB
    DEPLOY --> API
~~~

Sơ đồ trên là ví dụ tổng quát. Khi dựng sơ đồ thật, thay các node bằng asset đã xác minh, ghi rõ environment, owner và trust boundary. Nếu frontend được phục vụ trực tiếp qua CDN hoặc backend có nhiều gateway, biểu diễn đúng routing thực tế.

## 7. Xác định entry point và interface

Với mỗi entry point, ghi:

- Hostname, IP, port và protocol.
- Public, partner, internal hay management exposure.
- Listener và routing rule.
- Authentication và authorization.
- Rate limit, WAF, API policy và TLS.
- Consumer và chức năng nghiệp vụ.
- Owner, environment và trạng thái lifecycle.

Các entry point thường bị bỏ sót:

- API version cũ hoặc route không xuất hiện trên menu.
- Admin/debug/health/metrics endpoint.
- Upload/import/export endpoint.
- Webhook và callback.
- SSO redirect URI và identity federation endpoint.
- WebSocket hoặc giao thức thời gian thực.
- IPv6 listener và UDP/QUIC endpoint.
- Direct backend access bỏ qua gateway.
- Service-to-service listener trong private network.

### Bảng entry point mẫu

| ID | Entry point | Actor | Exposure | Chức năng | Control cần xác minh |
|---|---|---|---|---|---|
| EP-01 | HTTPS public website | Visitor/customer | Public | Frontend | TLS, WAF, session, input validation |
| EP-02 | REST API gateway | Web/mobile client | Public | Business API | OAuth, authorization, rate limit |
| EP-03 | SSO callback | Identity provider | Public | Authentication callback | State/nonce, redirect validation |
| EP-04 | Admin portal | Operator | Management | Quản trị | MFA, privileged access, source restriction |
| EP-05 | Webhook receiver | Vendor | Partner | Nhận event | Signature, replay protection, schema validation |
| EP-06 | Internal service listener | Backend workload | Internal | Service-to-service | Workload identity, mTLS, network policy |

Bảng là ví dụ minh họa. Không gán exposure chỉ từ tên endpoint; xác minh DNS, routing, firewall và network path.

## 8. Vẽ data flow và trust boundary

Data flow diagram cần thể hiện:

- Source và destination.
- Actor hoặc process khởi tạo.
- Protocol và direction.
- Loại dữ liệu và classification.
- Identity hoặc credential được dùng.
- Trust boundary bị đi qua.
- Control xác thực, authorization, encryption, validation và logging.

### 8.1 Luồng request web

Ví dụ luồng customer xem đơn hàng:

1. Browser resolve hostname qua DNS.
2. Request đi qua CDN/WAF và load balancer.
3. API gateway xác minh token hoặc chuyển request tới identity validation.
4. Order API xác định principal và tenant.
5. Service kiểm tra object ownership.
6. Service đọc database và trả dữ liệu đã lọc.
7. Audit event được ghi và trace ID được trả về client.

~~~mermaid
sequenceDiagram
    participant C as Customer Browser
    participant E as CDN/WAF/Gateway
    participant I as Identity Provider
    participant A as Order API
    participant D as Orders DB
    C->>E: HTTPS request + access token
    E->>A: Forward request
    A->>I: Validate token / claims
    I-->>A: Principal and claims
    A->>A: Check tenant and object authorization
    A->>D: Read permitted order
    D-->>A: Order data
    A-->>E: Filtered response
    E-->>C: HTTPS response
~~~

### 8.2 Luồng dữ liệu nhạy cảm

Đối với PII, payment data, credential hoặc file:

- Xác định nơi dữ liệu được tạo, đọc, xử lý, lưu, truyền và xóa.
- Ghi encryption in transit và at rest.
- Xác định ai có quyền đọc, sửa, export hoặc chia sẻ.
- Xác định log có vô tình ghi payload hoặc secret không.
- Xác định backup, replica, analytics và vendor copy.
- Ghi retention và deletion lifecycle.

### 8.3 Trust boundary

Đánh dấu boundary rõ trên sơ đồ, ví dụ:

- Internet / public zone.
- Edge / DMZ.
- Application zone.
- Data zone.
- Management zone.
- Partner/vendor boundary.
- Cloud account/project boundary.
- CI/CD to production boundary.

Tại mỗi boundary, nêu control thực thi. Ví dụ, từ public zone vào application zone có WAF, gateway authentication và rate limit; từ application zone vào data zone có network policy, workload identity và database authorization.

## 9. Identity và privilege flow

Web app có nhiều loại danh tính. Sơ đồ cần phân biệt:

- Human user identity.
- Session và access token.
- Administrator/privileged identity.
- Service account và workload identity.
- CI/CD automation identity.
- Vendor integration identity.

Với mỗi identity, ghi:

- Issuer và cơ chế xác thực.
- Role, scope, audience và tenant.
- Thời hạn token và cơ chế thu hồi.
- Nơi secret/key được lưu và cấp.
- Service nào tin identity đó.
- Quyền tới API, database, storage hoặc control plane.

Một user token có thể chỉ gọi API nhưng API service identity lại có quyền rộng tới database hoặc cloud storage. Đây là điểm chuyển quyền quan trọng trong attack path. Không mô tả chỉ một mũi tên “API truy cập DB”; hãy ghi identity và quyền ở giữa.

## 10. Xác định dependency và third-party integration

Các dependency có thể tạo trust boundary mới:

- Payment gateway.
- Email/SMS provider.
- Identity/Social login provider.
- Analytics, tag manager và advertising script.
- CDN, WAF và managed hosting.
- Object storage hoặc document processing service.
- Partner API, webhook và data exchange.
- Package registry, source hosting và CI/CD service.

Với mỗi dependency, ghi provider, owner nội bộ, dữ liệu gửi/nhận, authentication, network direction, contract/scope và phương án khi vendor không khả dụng.

Không vẽ vendor như một phần nội bộ được tin cậy mặc định. Đánh dấu external boundary và các control như TLS, token scope, signature validation, allowlist, data minimization và audit.

## 11. Vẽ attack path trên sơ đồ

Attack path là chuỗi bước mà một actor có thể đi qua để đạt mục tiêu. Mỗi path cần chỉ ra:

1. Actor hoặc điểm khởi đầu.
2. Entry point.
3. Weakness hoặc điều kiện khai thác.
4. Identity/privilege đạt được.
5. Trust boundary bị vượt qua.
6. Asset hoặc data store đích.
7. Tác động có thể xảy ra.
8. Control đang ngăn hoặc phát hiện từng bước.

### Ví dụ attack path

Một API public có lỗi object authorization có thể tạo path:

~~~mermaid
flowchart LR
    A[External customer] --> B[Public API]
    B --> C[Missing object authorization]
    C --> D[Order Service identity]
    D --> E[(Orders Database)]
    E --> F[Other tenant data]
~~~

Đây là kịch bản minh họa. Trong đánh giá thật, xác minh quyền service, policy database, tenant isolation và bằng chứng test. Không suy ra rằng một lỗi authorization chắc chắn cho phép truy cập toàn bộ database.

### Phân biệt path hợp lệ và path rủi ro

Một đường kết nối có thể là cần thiết cho nghiệp vụ nhưng vẫn cần control. Ví dụ, API phải đọc database; rủi ro xuất hiện khi caller có thể khiến API đọc object ngoài quyền hoặc khi service identity có quyền quá rộng.

Sơ đồ nên thể hiện:

- Luồng hợp lệ và control dự kiến.
- Điểm yếu hoặc bypass được xác minh.
- Tài sản đích và mức độ nhạy cảm.
- Phạm vi ảnh hưởng nếu path thành công.

## 12. Áp dụng STRIDE để review sơ đồ

STRIDE là cách phân loại threat theo sáu nhóm. Dùng nó để đặt câu hỏi trên từng component và data flow:

| Nhóm | Câu hỏi với web app | Ví dụ |
|---|---|---|
| Spoofing | Actor có thể giả mạo user, service hoặc webhook sender không? | Token validation yếu, webhook không verify signature. |
| Tampering | Dữ liệu hoặc cấu hình có thể bị thay đổi trái phép không? | Mass assignment, CI/CD artifact bị thay thế. |
| Repudiation | Có thể phủ nhận hành động vì thiếu audit không? | Admin change không ghi actor hoặc request ID. |
| Information disclosure | Dữ liệu có thể bị lộ qua API, log, storage hoặc error không? | BOLA, public bucket, verbose error. |
| Denial of service | Endpoint hoặc dependency có thể bị làm cạn tài nguyên không? | Unbounded query, upload lớn, queue flood. |
| Elevation of privilege | Actor có thể đạt quyền cao hơn không? | Broken function-level authorization, service role quá rộng. |

STRIDE giúp tạo danh sách threat để review, nhưng không tự xác nhận vulnerability. Mỗi threat cần được đánh giá theo kiến trúc, precondition, control và evidence.

## 13. Gắn control vào sơ đồ

Không chỉ vẽ component và connection. Gắn control tại nơi chúng thực thi:

| Vị trí | Control có thể cần |
|---|---|
| DNS/Domain | Registrar MFA/lock, DNSSEC, DNS change monitoring, dangling record review. |
| CDN/WAF/Edge | TLS, WAF policy, rate limit, DDoS protection, origin restriction. |
| API Gateway | Authentication, token validation, schema validation, quota, route policy. |
| Application | Server-side authorization, input validation, output filtering, secure session. |
| Service-to-service | Workload identity, mTLS, least privilege, network policy. |
| Database | Private network, database role, encryption, audit và backup. |
| Object storage | Block public access, signed URL policy, encryption, lifecycle. |
| CI/CD | Branch protection, review, secret scanning, artifact signing, deployment approval. |
| Monitoring | Centralized log, alert, trace, audit và incident response. |

Control phải gắn với objective và scope. Ví dụ, WAF không thay thế authorization trong application; private subnet không tự bảo vệ khỏi service identity bị xâm nhập; encryption at rest không ngăn principal có quyền đọc dữ liệu.

## 14. Case study: vẽ attack surface cho web app bán hàng

### 14.1 Bối cảnh

Một doanh nghiệp vận hành web app bán hàng gồm:

- Website public cho customer.
- Mobile app gọi cùng REST API.
- Admin portal cho nhân viên hỗ trợ.
- API gateway và backend microservices.
- Identity provider cho customer và workforce.
- Orders database, customer database và object storage.
- Payment provider, email/SMS provider và analytics vendor.
- CI/CD pipeline triển khai frontend và backend lên cloud.

Mục tiêu là vẽ attack surface để review public exposure, authorization, data flow, dependency và management access.

### 14.2 Xác định actor và asset

| Actor | Mục tiêu | Identity |
|---|---|---|
| Anonymous visitor | Xem sản phẩm và nội dung công khai | Không đăng nhập |
| Customer | Tạo đơn, xem đơn và quản lý hồ sơ | Customer identity/token |
| Support agent | Tra cứu và xử lý yêu cầu | Workforce identity, support role |
| Administrator | Quản lý cấu hình và user | Privileged identity, MFA |
| Payment provider | Xử lý thanh toán | Vendor credential/signature |
| CI/CD runner | Build và deploy | Automation/workload identity |

Các asset chính: public domain, frontend, API gateway, Order Service, Customer Service, Payment Adapter, Identity Provider, database, object storage, message broker, admin portal, cloud network và deployment pipeline.

### 14.3 Sơ đồ kiến trúc mẫu

~~~mermaid
flowchart TB
    subgraph External["External zone"]
        CUSTOMER[Customer / Mobile]
        SUPPORT[Support user]
        PAY[Payment Provider]
        MSG[Email/SMS Provider]
    end
    subgraph Edge["Public edge"]
        DNS[DNS]
        CDN[CDN / WAF]
        GW[API Gateway]
    end
    subgraph App["Application zone"]
        FE[Web Frontend]
        ADMIN[Admin Portal]
        ORDER[Order Service]
        CUST[Customer Service]
        ADAPTER[Payment Adapter]
        WORKER[Notification Worker]
    end
    subgraph Data["Data zone"]
        ODB[(Orders DB)]
        CDB[(Customer DB)]
        OBJ[(Invoice Storage)]
        QUEUE[Message Queue]
    end
    subgraph Identity["Identity zone"]
        IDP[Identity Provider]
        SECRETS[Secrets Manager]
    end
    CUSTOMER --> DNS --> CDN --> FE
    CUSTOMER --> CDN --> GW
    SUPPORT --> CDN --> ADMIN
    FE --> GW
    ADMIN --> GW
    GW --> IDP
    GW --> ORDER
    GW --> CUST
    ORDER --> ODB
    ORDER --> CDB
    ORDER --> ADAPTER
    ORDER --> OBJ
    ORDER --> QUEUE
    ADAPTER --> PAY
    QUEUE --> WORKER
    WORKER --> MSG
    ORDER --> SECRETS
    CUST --> CDB
~~~

Sơ đồ trên mô tả một kiến trúc giả định. Trong dự án thật, thay node và connection bằng cấu hình được xác minh. Bổ sung owner, environment, port/protocol và control tại các boundary cần thiết.

### 14.4 Data flow và trust boundary

Các luồng quan trọng:

1. Customer browser/mobile tới public edge qua HTTPS.
2. Gateway xác minh token và route request tới backend.
3. Order Service kiểm tra quyền trên order và đọc database.
4. Order Service tạo invoice và lưu vào object storage.
5. Payment Adapter gửi dữ liệu tối thiểu tới payment provider.
6. Message worker gửi thông báo qua email/SMS provider.
7. Support user truy cập admin portal qua workforce identity và privileged policy.
8. CI/CD deploy artifact qua automation identity tới application zone.

Trust boundary chính:

- Internet tới public edge.
- Public edge tới application zone.
- Customer identity tới workforce identity.
- Application zone tới data zone.
- Payment/email vendor boundary.
- CI/CD runner tới production environment.
- Admin portal tới management capability.

### 14.5 Threat và control review

| Threat/finding cần xem xét | Vị trí trên sơ đồ | Control/evidence |
|---|---|---|
| BOLA trên order API | Gateway → Order Service → Orders DB | Object authorization test với hai customer test. |
| Admin portal public | Edge → Admin Portal | Source restriction, MFA, privileged access log. |
| Token bị lộ trong log | Gateway/Application → Logging | Log redaction, secret scanning và log test. |
| Payment webhook giả mạo | Payment Provider → Payment Adapter | Signature validation, timestamp và replay protection. |
| Invoice bucket public | Order Service → Object Storage | Block public access, signed URL và access review. |
| Service identity quá rộng | Backend → Database/Storage | Least privilege và workload identity review. |
| CI/CD credential bị lạm dụng | CI/CD → Deployment Platform | Short-lived identity, approval, artifact signing và audit. |
| Vendor data over-sharing | Payment/Email integration | Data minimization, contract review và egress monitoring. |

### 14.6 Xác minh và cập nhật sơ đồ

Nhóm review:

1. Đối chiếu domain và route với DNS, gateway và certificate inventory.
2. Đối chiếu service và data store với cloud inventory cùng deployment manifest.
3. Dùng trace/log được phép để xác nhận các connection runtime.
4. Xác minh identity và role với IAM configuration.
5. Xác nhận data classification với data owner.
6. Đánh dấu các connection chưa có evidence là assumed hoặc unknown.
7. Review sơ đồ với application owner, network owner, data owner và security reviewer.
8. Ghi version, ngày xác minh, người phê duyệt và thay đổi cần follow-up.

## 15. Cách trình bày sơ đồ để dễ review

Một sơ đồ tốt cần dễ đọc và có thể truy vết:

- Dùng tên component nhất quán với asset/service inventory.
- Nhóm component theo trust zone hoặc responsibility.
- Dùng mũi tên có hướng và nhãn protocol/data khi cần.
- Phân biệt data flow, control flow và deployment relationship.
- Đánh dấu public entry point và management interface.
- Vẽ trust boundary rõ ràng.
- Đánh dấu external/vendor dependency.
- Ghi environment và phạm vi sơ đồ.
- Đánh dấu confirmed, assumed và unknown.
- Dùng ID tham chiếu tới finding hoặc control khi cần.

Không dùng quá nhiều màu hoặc biểu tượng khiến sơ đồ khó đọc. Có thể tách thành các view: context, container/component, data flow, identity và attack path.

### Các view nên có

| View | Nội dung | Câu hỏi trả lời |
|---|---|---|
| Context | Actor, ứng dụng, hệ thống ngoài. | Ai tương tác với app? |
| Component | Frontend, gateway, backend, data store. | App gồm những thành phần nào? |
| Network | Zone, subnet, firewall, route và listener. | Kết nối nào được phép? |
| Data flow | Source, destination, protocol và data class. | Dữ liệu đi đâu và qua boundary nào? |
| Identity | User, role, token, service identity. | Ai có quyền làm gì? |
| Attack path | Entry point, weakness, privilege và target. | Đường khai thác nào có thể xảy ra? |
| Control overlay | Preventive, detective, corrective controls. | Control nào bảo vệ từng bước? |

## 16. Evidence, giả định và confidence

Mỗi component hoặc connection quan trọng cần có nguồn bằng chứng:

- Architecture document và owner confirmation.
- DNS, certificate và gateway configuration.
- Cloud resource ID, route table, security group và firewall rule.
- API spec, source code route và deployment manifest.
- IAM policy, token configuration và service identity.
- Database/storage policy và data classification.
- Flow log, tracing, access log và audit event.
- Test result có scope, timestamp và request ID.

Phân loại:

- **Confirmed:** có evidence trực tiếp hoặc owner xác nhận kèm cấu hình/runtime.
- **Likely:** có nhiều nguồn hỗ trợ nhưng còn một phần chưa kiểm chứng.
- **Assumed:** giả định để mô hình hóa; cần owner xác minh.
- **Unknown:** chưa đủ thông tin về component, flow, owner hoặc control.
- **Out of scope:** được xác nhận không thuộc phạm vi sơ đồ hiện tại.

Không biến assumed thành confirmed chỉ vì sơ đồ đã được review. Ghi rõ ai cần xác minh và thời hạn.

## 17. Kiểm tra chất lượng attack surface diagram

Các câu hỏi review:

1. Tất cả domain, subdomain và public entry point trong scope đã có chưa?
2. Có API version, admin, debug, health, metrics hoặc endpoint legacy bị bỏ sót không?
3. Có phân biệt frontend, gateway, backend và data store không?
4. Các trust boundary có rõ và có control tại từng boundary không?
5. Luồng identity/token và service privilege có được mô tả không?
6. Có data flow tới vendor, SaaS, analytics hoặc payment không?
7. Có đường truy cập trực tiếp bỏ qua gateway hoặc WAF không?
8. Có IPv6, VPN, peering, bastion hoặc management path không?
9. Có CI/CD, repository, artifact registry và deployment identity không?
10. Có backup, replication, logging và monitoring component không?
11. Component/connection nào chưa có owner hoặc evidence?
12. Sơ đồ có phản ánh đúng environment và thời điểm không?

### Kiểm thử đối chiếu

| Nguồn đối chiếu | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| DNS/certificate inventory | Hostname và certificate | Không thiếu domain/host trong scope. |
| API inventory | Route, method, version và consumer | Entry point/API được biểu diễn. |
| Cloud inventory | Resource, network và endpoint | Component và exposure khớp runtime. |
| IAM inventory | Principal, role và trust relationship | Identity flow và privilege được thể hiện. |
| Data catalog | Data store và classification | Luồng dữ liệu nhạy cảm được nối. |
| Access/flow log | Connection thực tế | Các connection quan trọng có evidence. |
| CI/CD configuration | Build, artifact và deploy | Supply chain path được mô tả. |

## 18. Quản lý thay đổi và cập nhật sơ đồ

Attack surface thay đổi khi:

- Thêm domain, subdomain, API hoặc listener.
- Thay CDN, WAF, gateway, load balancer hoặc network route.
- Thêm microservice, database, queue hoặc storage.
- Thay đổi identity provider, role, token scope hoặc service account.
- Tích hợp vendor hoặc thay đổi data sharing.
- Release phiên bản mới hoặc ngừng API cũ.
- Thay đổi cloud account, region, cluster hoặc deployment platform.
- Thay đổi CI/CD runner, artifact registry hoặc production approval.

Đưa sơ đồ vào change process:

1. Yêu cầu change khai báo component/flow bị ảnh hưởng.
2. Cập nhật sơ đồ và asset inventory trong cùng release.
3. Review trust boundary, identity và data classification.
4. Xác minh control và monitoring tại connection mới.
5. Ghi owner, version, ngày hiệu lực và evidence.
6. Review lại sau decommission để loại bỏ component/flow không còn tồn tại.

Có thể lưu sơ đồ dưới dạng source-controlled diagram để review diff. Không chỉ lưu ảnh chụp cuối cùng nếu cần theo dõi lịch sử thay đổi.

## 19. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| Chỉ vẽ frontend và web server | Bỏ sót API, identity, data store và integration. | Vẽ end-to-end theo component và data flow. |
| Không ghi trust boundary | Không thấy nơi dữ liệu hoặc quyền đổi mức tin cậy. | Đánh dấu zone và control tại boundary. |
| Coi mọi internal component là trusted | Lateral movement vẫn có thể xảy ra. | Ghi identity, authorization và network policy cho service-to-service. |
| Không vẽ admin/management path | Bỏ sót đường có quyền cao. | Thêm admin portal, bastion, control plane và CI/CD. |
| Bỏ qua vendor integration | Không thấy data sharing và external trust. | Vẽ vendor boundary, identity và dữ liệu trao đổi. |
| Chỉ dựa trên tài liệu cũ | Sơ đồ không phản ánh runtime. | Đối chiếu cloud, gateway, log và owner. |
| Không phân biệt fact và assumption | Người review có thể tin nhầm kết nối chưa xác minh. | Gắn confidence, source và người xác minh. |
| Sơ đồ quá chi tiết trong một view | Khó đọc và khó cập nhật. | Tách context, component, data flow, identity và attack path. |
| Không cập nhật sau release | Sơ đồ nhanh chóng lỗi thời. | Tích hợp diagram review vào change/release process. |

## 20. Checklist vẽ attack surface của web app

- [ ] Scope, owner, environment và mục tiêu sơ đồ được xác định.
- [ ] Actor và client được phân loại theo identity và quyền.
- [ ] Domain, subdomain, public endpoint và API gateway được thể hiện.
- [ ] CDN, WAF, load balancer, reverse proxy và ingress được nối đúng.
- [ ] Frontend, backend, microservice, worker và scheduled job được thể hiện.
- [ ] Identity provider, session, token, role và service identity được mô tả.
- [ ] Database, cache, object storage, queue, backup và analytics được thể hiện.
- [ ] Vendor, partner, payment, email/SMS và SaaS được đánh dấu external boundary.
- [ ] Network zone, route, firewall, IPv4/IPv6 và management path được review.
- [ ] Data flow có source, destination, protocol, identity và data classification.
- [ ] Trust boundary và control tại boundary được đánh dấu.
- [ ] Attack path có entry point, weakness, privilege và target.
- [ ] CI/CD, repository, artifact registry và deployment identity được xem xét.
- [ ] Evidence, timestamp, owner và confidence được gắn cho component/connection.
- [ ] Sơ đồ được đối chiếu với DNS, API, cloud, IAM, data catalog và telemetry.
- [ ] Có version, reviewer và quy trình cập nhật theo change/release.

## 21. Tự kiểm tra

**Tình huống 1:** Sơ đồ có browser, web server và database nhưng không có API gateway, identity provider hoặc service identity. Sơ đồ đã đủ để review attack surface chưa?

**Gợi ý trả lời:** Chưa. Cần bổ sung các thành phần định tuyến và xác thực thực tế, service identity, backend service, data flow và trust boundary. Nếu chưa có bằng chứng, đánh dấu unknown và giao owner xác minh.

**Tình huống 2:** Backend service nằm trong private subnet. Có thể đánh dấu kết nối tới database là trusted không?

**Gợi ý trả lời:** Không. Private network chỉ mô tả vị trí mạng. Cần xác minh workload identity, database role, network policy, TLS, authorization và logging. Một workload bị xâm nhập vẫn có thể lạm dụng quyền nội bộ.

**Tình huống 3:** Một vendor webhook gửi event tới API public. Những thông tin nào cần thể hiện?

**Gợi ý trả lời:** Ghi vendor actor, endpoint nhận, protocol, signature/authentication, timestamp/replay protection, schema validation, dữ liệu nhận, downstream service, owner và external trust boundary.

**Bài tập áp dụng:** Chọn một web app staging do tổ chức quản lý. Thu thập domain, API inventory, deployment architecture, network/cloud config, IAM và data catalog. Vẽ context view, component view và data flow view. Đánh dấu ít nhất năm entry point, bốn trust boundary, ba data store và hai external integration. Chọn hai attack path, mô tả weakness giả định, privilege transition, tài sản đích và control cần xác minh. Gắn evidence hoặc confidence cho từng connection, sau đó review với owner để ghi các khoảng trống cần làm rõ. Chỉ kiểm tra hệ thống trong phạm vi được phê duyệt.

## Kết luận

Vẽ attack surface của web app giúp biến kiến trúc và các luồng tương tác thành mô hình có thể review. Cần xác định actor, asset, entry point, identity, data flow, trust boundary, dependency và management path; sau đó nối threat, attack path và control với từng thành phần. Sơ đồ phải dựa trên evidence, phân biệt assumption với thông tin đã xác minh và được cập nhật theo change/release. Khi được duy trì đúng cách, sơ đồ giúp tìm điểm vào bị bỏ sót, hiểu phạm vi ảnh hưởng và ưu tiên kiểm thử cùng biện pháp giảm bề mặt tấn công.
