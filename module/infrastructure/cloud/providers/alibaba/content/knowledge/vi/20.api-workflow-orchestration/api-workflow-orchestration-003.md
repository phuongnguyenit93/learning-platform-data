# Kết nối API Gateway với backend trong VPC

## 1. Bối cảnh và mục tiêu học tập

Một doanh nghiệp triển khai ứng dụng bán hàng Spring Boot trên **Alibaba Cloud**. Backend chạy trên **Elastic Compute Service (ECS)** hoặc **Container Service for Kubernetes (ACK)** bên trong **Virtual Private Cloud (VPC)**, sử dụng **ApsaraDB RDS** và **Tair** bằng địa chỉ nội bộ. Đội ngũ muốn công khai API `https://api.example.com/v1/orders` cho mobile/web nhưng **không cấp public IP cho các máy chủ ứng dụng**. Đường đi dự kiến:

```text
Internet client -> API Gateway -> private backend inside VPC -> RDS/Tair
```

Tuy nhiên, triển khai thành công cần giải quyết nhiều câu hỏi: gateway thuộc sản phẩm nào, chạy ở VPC nào, có hỗ trợ kết nối trực tiếp ECS/CLB/ACK không, backend dùng port nào, cần allowlist IP nguồn nào, dùng TLS ở chặng nào, xác thực người gọi ra sao, làm thế nào kiểm lỗi 502/504, và ai chịu chi phí Internet?

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng/vận hành ứng dụng trên Alibaba Cloud từ tài khoản/RAM, VPC, ECS, OSS, RDS đến container, serverless và tích hợp sự kiện; chú trọng khả năng mở rộng, bảo mật, giám sát và tối ưu chi phí. Bài thuộc chương **API và điều phối ứng dụng**, tập trung vào **kết nối API Gateway với backend trong VPC** theo cả đường **Traditional API Gateway** và **Cloud-native API Gateway**.

Sau bài này, người học có thể:

- Phân biệt **client → gateway** với **gateway → private backend**, tránh nhầm `VPC inbound access` và `VPC backend access`.
- Chọn giữa **Traditional API Gateway thông thường**, **VPC-integrated dedicated instance** và **Cloud-native API Gateway**.
- Thiết kế kiến trúc **public API edge, private ECS/CLB hoặc ACK backend**, không expose application trực tiếp.
- Hiểu yêu cầu **VPC, vSwitch, security group, CLB ACL, DNS, route, service discovery, port, TLS/Host/SNI**.
- Cấu hình **VPC Access Authorization** cho Traditional và **Service / Service Source + Route** cho Cloud-native.
- Xây dựng tích hợp backend Spring Boot, health/readiness, forwarding headers, authorization, rate limiting và timeout budgets.
- Chẩn đoán 401/403/404/502/503/504 bằng **connectivity tests, logs, distributed traces và backend metrics**.
- Lập thử nghiệm có kiểm chứng, phương án rollout/rollback, HA, monitoring, quota và cost.

> **Phạm vi theo tài liệu 2026:** Alibaba Cloud có các nhánh sản phẩm/giao diện riêng. Tài liệu **Traditional API Gateway** dùng thuật ngữ **API Group, VPC Access Authorization, API/AppCode**; tài liệu **Cloud-native API Gateway** dùng **Gateway Instance, Service Source, Service, HTTP/REST API, Route, Consumer Authentication**. Không mang nguyên cấu hình menu, supported backend types hoặc security model từ nhánh này sang nhánh kia. Tính năng thay đổi theo **region, instance type và edition**. Mọi CIDR, tên miền, API và tài nguyên trong bài là ví dụ, không phải hạ tầng thật.

## 2. Hai hướng VPC hoàn toàn khác nhau

### 2.1. Hướng A: Client truy cập API Gateway

Đây là hướng **phía trước**:

```mermaid
flowchart LR
    INTERNET["Internet client"]
    VCLIENT["Client ECS/VPC"]
    GW["API Gateway endpoint"]
    INTERNET -->|"Public HTTPS nếu bật"| GW
    VCLIENT -->|"VPC/private endpoint nếu được cấu hình"| GW
```

Gateway có thể được tiếp cận từ **Internet**, **private network/VPC** hoặc cả hai theo sản phẩm và loại instance. Một API chỉ phục vụ nhân viên nội bộ có thể đặt ingress **private**, trong khi mobile app cần public endpoint và authentication chặt.

### 2.2. Hướng B: API Gateway gọi backend private

Đây là hướng **phía sau**:

```mermaid
flowchart LR
    GW["API Gateway"]
    NET["VPC integration / authorized private backend"]
    CLB["Internal CLB / service endpoint"]
    ECS["Private ECS / ACK services"]
    DB["RDS + Tair"]
    GW --> NET --> CLB --> ECS --> DB
```

**Backend trong VPC không có nghĩa gateway nhất thiết chỉ có private ingress.** Thiết kế rất thường gặp là **public HTTPS trước gateway**, nhưng chặng từ gateway tới application được kết nối **qua private VPC**.

### 2.3. Bảng phân biệt

| Câu hỏi | Client → gateway (ingress) | Gateway → backend (upstream/egress) |
|---|---|---|
Mục đích | Ai được gọi API? | Gateway tới service nội bộ thế nào? |
Endpoint | Gateway public/private domain | ECS private IP, internal CLB, ACK Pod/Service endpoint |
Điều khiển | Network type, gateway domain, auth | VPC authorization hoặc Service/Service Source, security groups |
TLS | Client ↔ Gateway | Gateway ↔ Backend, cấu hình **riêng** |
Khả năng mở rộng | Gateway nodes/instance QPS | Load balancer, Pods/ECS replicas, backend pool |
Lỗi điển hình | DNS/TLS/auth 401/403 | 502/503/504, wrong port, SG, Host routing |

**Cần kiểm hai hướng độc lập.** Một request trả 401 có thể bị gateway chặn trước khi gọi backend; ngược lại, connectivity test tới VPC thành công nhưng API vẫn trả 404 vì route/path/backend application không khớp.

## 3. Chọn đúng sản phẩm và loại instance của API Gateway

### 3.1. Ma trận quan trọng theo tài liệu Alibaba Cloud 2026

| Mô hình | Vị trí/kiểu kết nối | Backend VPC | Điểm cần nhớ |
|---|---|---|---|
**Traditional API Gateway – conventional/serverless hoặc dedicated instance** | Gateway dùng cơ chế sản phẩm quản lý, tạo VPC Access | ECS hoặc **internal CLB** đã authorize với resource + port | Phải tạo **VPC Access Authorization** cho từng tài nguyên phù hợp |
**Traditional API Gateway – VPC-integrated dedicated** | Gateway có **private egress IP trong VPC đã chọn** | Nhiều resources trong VPC đó qua private addressing | Không phải tạo per-resource VPC access authorization; cần ENI/vSwitch/CIDR planning |
**Cloud-native API Gateway** | Gateway instance gắn **VPC + vSwitch** của backend | ACK/ACS, MSE Nacos, fixed IP/DNS, Function Compute theo integration | Tạo **Service Source** khi cần discovery, **Service + Route**; không dùng menu VPC Authorization kiểu Traditional |

### 3.2. Khi nào Traditional VPC Access là lựa chọn phù hợp?

- Hệ thống đang có **Traditional API Gateway API groups** và AppCode/auth model sẵn.
- Backend là một hoặc vài **private ECS** hoặc **internal CLB**.
- Cần migration tối thiểu, không muốn đổi toàn bộ API lifecycle.
- Nhiều backend nằm ở **nhiều VPC**, conventional dedicated instance có thể tạo nhiều VPC access authorizations theo tài liệu.

### 3.3. Khi nào Traditional VPC-integrated dedicated phù hợp?

- Cùng một VPC có **nhiều** private backends, cần private egress/source IP của gateway.
- Muốn kết nối trực tiếp nhiều resource mà không tạo authorization riêng cho từng port/resource.
- Có mô hình **hybrid cloud** qua mạng riêng cần source IP của gateway thuộc VPC.
- Có quyền cấp **service-linked role** và chuẩn bị vSwitch CIDR/ENI/security group.

**Giới hạn cần nhớ:** Traditional VPC-integrated dedicated **không hỗ trợ DataWorks Data Service integration** theo tài liệu 25/08/2026, và không tự truy cập mọi tài nguyên ở mọi VPC khác; nếu cần multi-VPC phải thiết kế kết nối mạng thích hợp, hoặc chọn conventional dedicated với các VPC authorizations theo supported topology.

### 3.4. Khi nào Cloud-native API Gateway phù hợp?

- Ứng dụng chạy trên **ACK**, **ACS**, **MSE Nacos**, hoặc nhiều microservices đăng ký service discovery.
- Cần route/policy, **canary**, traffic splitting, JWT/OIDC/consumer authentication, active health checks, observability.
- Muốn quản lý **HTTP APIs, REST APIs, services và versions** trong gateway control plane.
- Backend nằm trong cùng VPC/region phù hợp và cluster/source type được gateway hỗ trợ.

Alibaba Cloud yêu cầu **Cloud-native API Gateway cùng region và cùng VPC với backend services** khi tạo instance; ACK/MSE service sources cũng có ràng buộc cùng VPC. Không tạo gateway ở một VPC bất kỳ rồi giả định attach ACK cluster ở VPC khác qua console mà không có phương án được sản phẩm hỗ trợ.

### 3.5. Không nhầm tên sản phẩm

Tên **API Gateway**, **Cloud-native API Gateway** và **AI Gateway** có thể cùng xuất hiện trong tài liệu/console 2026 nhưng không phải cùng resource model. Bài chỉ tập trung **HTTP/REST routing tới backend VPC**, không đi sâu AI model routing hay orchestration qua Function Compute/CloudFlow. Khi hướng dẫn đồng nghiệp, ghi rõ **sản phẩm, edition, region và instance type** trước mỗi lệnh/cấu hình.

## 4. Kiến trúc tham chiếu: private Spring Boot sau API Gateway

```mermaid
flowchart TB
    CLIENT["Web / Mobile / B2B client"]
    DNS["api.example.com<br/>Custom domain + TLS cert"]
    GW["API Gateway<br/>WAF/Auth/Rate limit/Route"]
    VPC["Alibaba Cloud VPC<br/>10.20.0.0/16 (ví dụ)"]
    LB["Internal CLB hoặc<br/>Cloud-native service endpoints"]
    APP1["Spring Boot ECS/ACK replica A"]
    APP2["Spring Boot ECS/ACK replica B"]
    RDS["RDS MySQL private endpoint"]
    CACHE["Tair private endpoint"]
    OBS["CloudMonitor / ARMS / SLS"]
    CLIENT -->|"HTTPS"| DNS --> GW
    GW -->|"VPC backend integration"| VPC --> LB
    LB --> APP1
    LB --> APP2
    APP1 --> RDS
    APP2 --> RDS
    APP1 --> CACHE
    APP2 --> CACHE
    GW -. "Access logs / metrics" .-> OBS
    APP1 -. "Traces / logs" .-> OBS
```

**Chỉ minh họa logic.** Với Cloud-native API Gateway tích hợp ACK, gateway có thể **route trực tiếp tới Pod IPs/service endpoints** được discovery, **không nhất thiết cần internal CLB** ở giữa. Với Traditional conventional, backend được authorize theo **ECS/internal CLB + port**, nên internal CLB là pattern HA rất dễ quản lý.

### 4.1. Biên tin cậy (trust boundaries)

| Biên | Thành phần | Kiểm soát |
|---|---|---|
Internet → gateway | Client, DNS, HTTPS listener | TLS, WAF nếu cần, rate limits, authentication |
Gateway → private backend | VPC routing, SG/ACL, backend listener | Port allowlist, service identity, optional TLS/mTLS |
Backend → DB/cache | ECS/ACK → RDS/Tair | Private endpoints, DB credentials, RAM/Secrets |
Operations | RAM, gateway control plane, ActionTrail | Least privilege, review changes, audit |
Telemetry | SLS/ARMS traces/access logs | Redact tokens/PII, limited retention |

### 4.2. Gateway là reverse proxy, không thay nghiệp vụ

API Gateway có thể xác thực token, định tuyến, giới hạn lưu lượng, rewrite headers và thu logs; nhưng backend vẫn chịu trách nhiệm **kiểm tra quyền ở mức bản ghi** (ví dụ user A không được xem order của user B), idempotency, transaction, data validation và business rate limits. Nếu gateway bị bypass do backend lỡ có public IP, những bảo vệ chỉ nằm ở gateway có thể không còn tác dụng.

## 5. Các thành phần VPC cần chuẩn bị

### 5.1. VPC và vSwitch

Ví dụ không gian địa chỉ test:

```text
Region: <region-supported-by-products>
VPC: vpc-commerce-test, CIDR 10.20.0.0/16
vSwitch zone A: 10.20.10.0/24
vSwitch zone B: 10.20.20.0/24

Private ECS/ACK backend port: 8080
Traditional internal CLB listener: 80 -> backend:8080
Cloud-native gateway: service source ACK, port 8080
```

CIDR chỉ là ví dụ; phải tránh xung đột với VPC hiện có, CEN/VPN/hybrid networks và những CIDR **gateway reserved**. Đối với Traditional VPC-integrated dedicated, Alibaba Cloud yêu cầu **không trùng subnet với CIDRs dành riêng của API Gateway**.

### 5.2. Security group và ACL

- **Traditional conventional:** nếu API Gateway gọi ECS hoặc internal CLB có ACL, phải allowlist **API Gateway egress IPs** do gateway console/doc cung cấp trên **port đã authorize**.
- **Traditional VPC-integrated dedicated:** egress source là **private IP trong VPC/vSwitch được chỉ định**, nên cần SG/ACL/routes cho nguồn đó.
- **Cloud-native + ACK:** gateway có thể gọi trực tiếp **Pod IP**, do đó phải đảm bảo **node pool/Pod networking/security group port** được phép. Không suy từ việc truy cập được Kubernetes ClusterIP nội bộ rằng gateway đã có quyền vào Pod.
- Kiểm **Network ACL, routes, vSwitch CIDR, Kubernetes NetworkPolicy**, không chỉ ECS SG.

**Không mở `0.0.0.0/0:8080` để chữa lỗi 502**. Chỉ cho phép IP/CIDR hoặc principal/SG phù hợp, ở đúng port, và lưu bằng chứng trong change request.

### 5.3. Endpoint và DNS

| Endpoint | Ví dụ | Ai dùng |
|---|---|---|
Public gateway domain | `api.example.com` | Web/mobile/B2B client |
Private gateway domain | Domain nội bộ cấp cho gateway/API group | ECS/VPC clients |
Internal CLB VIP | Private IP/CNAME của CLB | Traditional backend access |
ECS private IP | `10.20.10.11:8080` | Traditional ECS access/VPC-integrated route |
ACK Service/Endpoints | Kubernetes service discovery | Cloud-native gateway |
MSE Nacos service | Registered service name + endpoints | Cloud-native gateway |
RDS/Tair private endpoint | Managed database DNS | Backend, không trực tiếp public |

Một domain có thể phân giải khác khi truy vấn từ laptop Internet và từ ECS trong VPC. Cần kiểm **DNS resolver, private zone, split-horizon, TTL, Host header và TLS SNI**, không pin IP lâu dài.

### 5.4. Không dùng public backend chỉ vì dễ kết nối

Nếu gateway nhận public requests rồi gọi ECS public IP, ứng dụng đang mở thêm public attack surface, có thể phát sinh public traffic và khó đảm bảo người dùng chỉ đi qua WAF/auth ở gateway. Nếu yêu cầu là **backend trong VPC**, ưu tiên private access được sản phẩm hỗ trợ.

## 6. Traditional API Gateway: VPC Access Authorization

Đây là cơ chế chính trong tài liệu Traditional API Gateway cập nhật **08/06/2026**, áp dụng cho conventional gateway instances và loại backend VPC được hỗ trợ.

### 6.1. Supported resources và giới hạn

| Thuộc tính | Hành vi được mô tả |
|---|---|
Backend resource | **ECS instance** hoặc **Classic Load Balancer (CLB)** trong VPC |
CLB type | **Chỉ internal CLB**, không dùng public CLB cho VPC-type backend |
Authorization key | VPC ID + resource instance ID/private IP + **port** + name |
Port scope | Authorize 80 **không** cho phép tự động 443/8080 |
Reachability | Chỉ cấp quyền gateway gọi resource+port đã khai báo |
SG/CLB ACL | Phải allow gateway egress IPs nếu rule đang chặn |
HA gợi ý | Internal CLB trước nhiều ECS backend nodes |

Không khẳng định trực tiếp **ALB/NLB** là một resource được nhập vào cửa sổ **Traditional VPC Access Authorization** nói trên. Nếu dùng ALB/NLB cho kiến trúc khác, cần xem đúng integration model theo API Gateway instance/edition; đây là điểm dễ nhầm giữa loại SLB và cloud-native service endpoints.

### 6.2. Quy trình cấu hình

1. Tạo private backend ECS hoặc **internal CLB** cùng VPC/region được hỗ trợ; đặt port listener.
2. Kiểm direct private access từ một máy kiểm thử **có quyền trong VPC**: `GET /actuator/health/readiness` trên port tương ứng.
3. Trong **Traditional API Gateway Console → Manage APIs → VPCs / VPC Access Authorization**, tạo một authorization.
4. Nhập **VPC Access Name, VPC ID, Instance ID hoặc private IP, Port Number**. Nếu backend định tuyến theo virtual host, cấu hình **Host** phù hợp.
5. Bổ sung allowlist **gateway egress IP** vào ECS security group hoặc internal CLB ACL nếu cần.
6. Bấm **Test Connectivity** cho đúng gateway instance; đọc lỗi DNS/port/connectivity.
7. Tạo **API Group**, tiếp đó **API** với backend type `HTTP-VPC` hoặc backend VPC tương ứng và chọn **VPC Access Name**.
8. Cấu hình client request path/method, backend path/method, mapping parameters, timeout, auth, stage và domain.
9. Deploy API vào test stage, debug trực tiếp trong Console hoặc gọi qua SDK/AppCode/auth đã cấu hình.
10. Ghi nhận log/traces, thử positive/negative authorization và load trước khi đưa production.

> **Lưu ý:** Menu có thể ghi `Manage APIs > VPCs` hoặc `VPC Authorization` tùy console version. Tên **HTTP-VPC** cũng xuất hiện trong hướng dẫn **Swagger import extension** của Traditional; đây không phải cấu hình mặc định cho Cloud-native route.

### 6.3. Ví dụ một VPC authorization

```text
VPC Access Name: commerce-internal-clb-test
VPC ID: <vpc-id-of-backend>
Backend resource type: CLB / ECS
Resource ID: <internal-clb-instance-id>
Port Number: 80
Host (optional): shop-internal.example.test

API group: commerce-api-test
Frontend: GET /v1/products/{id}
Backend:  GET /products/{id}
Backend type: HTTP-VPC
Backend VPC access name: commerce-internal-clb-test
```

**Host** dùng để khớp virtual host nếu backend load balancer/Nginx có rule host-based. Nó **không mặc định** tạo DNS record public hay chứng chỉ TLS, và không được dùng để spoof một host không được phép. Kiểm SNI/Host khi backend HTTPS.

### 6.4. Swagger/OpenAPI extension minh họa

Trong tài liệu Traditional Swagger import (08/2026), backend type `HTTP-VPC` có thể được khai báo bằng extension. Pseudo-YAML sau chỉ trích cấu trúc quan trọng, không phải toàn bộ tài liệu OpenAPI có thể import trực tiếp:

```yaml
# Partial Traditional API Gateway Swagger extension.
x-aliyun-apigateway-backend:
  type: HTTP-VPC
  vpcAccessName: commerce-internal-clb-test
  path: /products/{id}
  method: GET
  timeout: 10000
```

Tài liệu import nêu `timeout` có default **10.000 ms**, dải **500–30.000 ms** cho extension HTTP-VPC. **Không áp con số này làm giới hạn cho mọi Cloud-native route hoặc mọi gateway edition**; kiểm config page/API schema hiện hành.

### 6.5. Tại sao cần internal CLB thay vì một ECS?

```mermaid
flowchart LR
    GW["Traditional API Gateway"]
    AUTH["VPC Authorization<br/>internal CLB:80"]
    CLB["Internal CLB listener"]
    A["ECS A:8080"]
    B["ECS B:8080"]
    GW --> AUTH --> CLB
    CLB --> A
    CLB --> B
```

Authorize trực tiếp một ECS IP tạo **single backend point of failure** nếu ECS bị lỗi/maintenance. Internal CLB cho phép health checks và chia tải trên nhiều ECS; vẫn phải kiểm CLB listener, ECS SG và backend health. Với Cloud-native ACK service discovery, không bắt buộc thêm CLB tầng này.

## 7. Traditional VPC-integrated dedicated: khi không muốn per-resource authorization

Traditional **VPC-integrated dedicated instance** được Alibaba mô tả riêng (25/08/2026):

- Khi mua instance, chọn **VPC integration instance**, VPC/vSwitch và specifications.
- Instance sử dụng **private egress IP trong VPC** được chọn và quản lý ENIs qua service-linked role.
- Có thể forward tới **nhiều resources trong cùng VPC** bằng địa chỉ private mà không tạo VPC authorization riêng cho từng resource.
- Một số scenario hybrid cần source IP thuộc VPC để hệ thống on-prem nhận diện.

### 7.1. So sánh với conventional dedicated

| Yếu tố | VPC-integrated dedicated | Conventional dedicated |
|---|---|---|
Gateway egress tới backend | Private IP trong VPC | Egress IP của gateway theo mô hình sản phẩm |
Backends trong một VPC | Thuận tiện với nhiều resources | Phải authorize từng backend/port |
Nhiều VPC resources | Cần tự nối VPCs nếu muốn reach | Có thể quản lý nhiều VPC authorizations |
Service discovery | Thuận tiện cho private DNS/Nacos | Hạn chế dynamic config qua per-resource auth |
DataWorks Data Service integration | **Không hỗ trợ** theo tài liệu 2026 | Chọn conventional instance nếu cần |
Mạng yêu cầu | ENI, vSwitch CIDR, route, SG | Source egress IP allowlist cho resource |

### 7.2. Lỗi thường gặp

- vSwitch không đủ IP/CIDR overlap với gateway reserved ranges.
- Backend security group không cho phép gateway ENI private egress.
- Private hostname phân giải được từ ECS nhưng không từ gateway integration context.
- Backend nằm ở **VPC khác** chưa có CEN/VPC peering/routing được hỗ trợ.
- Instance type có constraint với integration khác như DataWorks.

Đừng nhầm VPC-integrated dedicated của **Traditional** với **Cloud-native API Gateway**: cả hai đều có VPC affinity nhưng khác API/resource/policy models.

## 8. Cloud-native API Gateway: Service Source, Service và Route

### 8.1. Các thành phần quản lý

| Tài nguyên | Vai trò | Ví dụ |
|---|---|---|
**Gateway Instance** | Data plane + VPC/vSwitch + public/private endpoints | `commerce-gateway-test` |
**Service Source** | Kết nối discovery tới ACK/ACS hoặc MSE Nacos | ACK cluster `commerce-ack` |
**Service** | Backend upstream/endpoint set mà gateway dùng | `orders-svc` |
**HTTP/REST API** | Contract và quản lý API | `commerce-orders-api` |
**Route/Operation** | Host + path + method → service/port, policy | `GET /v1/orders/{id}` |
**Consumer/Auth policy** | Kiểm soát caller | JWT/OIDC/consumer key |
**Observability** | Metrics, SLS logs, ARMS/tracing | Upstream latency/5xx |

### 8.2. Service Sources được hỗ trợ

Theo docs **Manage service sources (21/09/2026)**:

- **ACK / ACS / ACK Serverless clusters** được add làm Service Source theo tích hợp, cùng VPC.
- **MSE Nacos** làm service registry source.
- Với **fixed IP/DNS backend**, có thể tạo **Service trực tiếp**; **không cần tạo Service Source ACK/Nacos**.
- Function Compute cũng xuất hiện trong danh sách backend Service types nhưng liên kết cần service-linked role/quyền FC riêng; không phải ECS VPC listener.

Gateway theo dõi Kubernetes **Service/Endpoints** của ACK source để đồng bộ địa chỉ backend. **Fixed endpoint** không có discovery tự động: nếu Pod IP/ECS IP đổi, phải cập nhật Service hoặc dùng DNS/service registry thích hợp.

### 8.3. Quy trình Cloud-native với ACK

1. Trong ACK test cùng region/VPC, triển khai Deployment/Service có port và health checks rõ.
2. Tạo **Cloud-native API Gateway Instance** với VPC/vSwitch của backend, chọn **Internet / Private / Public + Private** tùy client.
3. Đảm bảo service-linked role `AliyunServiceRoleForNativeApiGw` được phê duyệt để gateway xem các tài nguyên cần thiết. Role FC invocation chỉ cần khi tích hợp FC.
4. Trong **Service → Source → Create Source**, chọn ACK cluster được hỗ trợ và kiểm SG/network.
5. Tạo **Service** lấy endpoints từ ACK Service/namespace; xác minh backend port và healthy endpoints.
6. Tạo **HTTP API** hoặc REST API, thêm **Route/Operation** với host/path/method và backend service/port.
7. Cấu hình rate limit, auth, path rewrite, backend TLS và active health checks theo nhu cầu.
8. Gắn domain/cert theo **Certificate Management Service**, publish route.
9. Dùng gateway **Debug Route**, `curl` test từ client, đối chiếu logs/traces và A/B/canary behavior.

Trong docs Cloud-native **Expose an ACK application through an HTTP API (26/08/2026)**, flow là **tạo gateway → HTTP API → route → ACK service source → service → debug**. Đây là lộ trình khởi đầu chính xác hơn việc tìm menu **VPC Authorization** của Traditional.

### 8.4. Cloud-native không nhất thiết dùng internal CLB

Gateway có thể chuyển request **trực tiếp tới Pod IP** trong ACK; FAQ mới nêu rõ cần mở đúng **Pod service port ở node pool security group**. Chỉ cấu hình Kubernetes Service type `ClusterIP` không tự làm port khả dụng với gateway nếu SG/NetworkPolicy chặn. Kiểm **Pod IP reachability**, không chỉ Service DNS trong một Pod.

### 8.5. Backend Fixed IP hoặc DNS

Nếu backend là ứng dụng Spring Boot chạy trên ECS, không qua ACK:

- Tạo Service kiểu **fixed endpoints** với IP private/DNS/port theo console.
- Đảm bảo vSwitch/SG/routes tới ECS, và có health check.
- Nếu ECS autoscaling thay IP, **fixed IP không tự cập nhật** như ACK/Nacos; nên dùng private DNS/service discovery/internal load balancer có phù hợp hoặc quản lý endpoint updates bằng quy trình.
- Nếu backend dùng HTTPS, cấu hình chứng chỉ/CA/Host/SNI đúng ở **upstream traffic rules**.

Một fixed domain resolve ra public IP có thể làm request thoát khỏi VPC. Muốn thực sự là **private backend**, phải kiểm DNS trả private address và đường đi mạng được phê duyệt, không chỉ ghi chữ “internal” trong tên Service.

## 9. Tạo route: Host, Path, Method và backend forwarding

### 9.1. Frontend path và backend path có thể khác

Ví dụ public contract:

```text
Client:
  GET https://api.example.com/v1/orders/1001

Gateway route:
  Host = api.example.com
  Method = GET
  Match prefix = /v1/orders/
  Rewrite prefix /v1/orders/ -> /internal/orders/

Backend ECS/ACK:
  GET http://<private-upstream>:8080/internal/orders/1001
```

Nếu gateway **không rewrite** mà ứng dụng chỉ expose `/internal/orders/1001`, client nhận 404 dù TCP đến upstream đã thành công. Bảng route nên ghi đủ **incoming method/path/host**, **upstream method/path/host**, **rewrite rule** và **auth requirement**.

### 9.2. Route precedence và canary

| Route | Match | Upstream | Cảnh báo |
|---|---|---|---|
`GET /v1/orders/{id}` | Specific REST path | `orders-read` | Phải ưu tiên đúng trước generic catch-all |
`POST /v1/orders` | Method POST | `orders-write` | Auth+idempotency chặt, tránh retry bừa |
`/v1/orders/*` | Prefix fallback | `orders-service` | Có thể che route cụ thể nếu priority sai |
`/v2/orders/*` | Versioned prefix | `orders-v2` | Không nhầm v1/v2 |
Canary header/weight | 5% tới v2 | `orders-v2` + `orders-v1` | Session consistency, release rollback |

Cloud-native REST APIs hỗ trợ **single-service** và **canary** theo tỉ lệ, nội dung request hoặc tag theo docs **2026**. Nếu split 5% vào v2, cả v1 và v2 phải tương thích data/schema/side effects; canary không tự đảm bảo business transaction safety.

### 9.3. Headers cần chủ đích

| Header | Nguồn | Xử lý |
|---|---|---|
`Host` / HTTP/2 `:authority` | Client/gateway | Match virtual hosts và upstream routing |
`X-Forwarded-For` | Proxy chain | Không tin giá trị client tự giả mạo; chỉ trust gateway |
`X-Forwarded-Proto` | Proxy | Backend biết public request là HTTPS |
`X-Request-Id` / `traceparent` | Client/gateway/tracing | Correlation để debug |
`Authorization` | Client | Validate ở gateway/backend theo contract; không log bearer token |
`X-Forwarded-Host` | Proxy | Tạo external URLs nếu backend trust proxy |
`Content-Type` | Client | Kiểm serialization/capability |

**Không tự coi `X-Forwarded-For` là IP thật đáng tin** nếu backend có thể được gọi trực tiếp hoặc gateway không xử lý headers từ client. Backend nên chỉ trust những reverse proxies đã biết; có thể cần gateway **overwrite** client-supplied headers nhạy cảm.

### 9.4. Method, query và body

API Gateway có thể map query/path/header parameters, nhưng controller Spring Boot vẫn phải parse/validate. Với DELETE/POST/PUT, **không bật auto-retry không giới hạn** ở gateway khi kết quả transaction chưa chắc chắn. Giới hạn **max body size** của instance/API và không đưa file lớn qua gateway khi có thể dùng **OSS pre-signed upload** với quyền/time-to-live phù hợp.

## 10. TLS hai chặng, Host/SNI và chứng chỉ

### 10.1. Ba chế độ thường gặp

```text
Mode A:
  Client --HTTPS--> Gateway --HTTP private VPC--> Backend

Mode B:
  Client --HTTPS--> Gateway --HTTPS private VPC--> Backend

Mode C (nếu product/policy hỗ trợ):
  Client --HTTPS--> Gateway --mTLS private VPC--> Backend
```

Mode A có thể phù hợp lab/private traffic theo risk acceptance, nhưng **private VPC không tự đồng nghĩa end-to-end encryption**. Với dữ liệu nhạy cảm hoặc policy yêu cầu encryption-in-transit, chọn backend HTTPS/mTLS và quản lý chứng chỉ, trusted CAs, rotation.

### 10.2. Lỗi TLS do Host/SNI không khớp

Ví dụ backend Nginx có TLS cert cho `orders.internal.example.com`, nhưng gateway cấu hình backend IP `10.20.10.11:8443`, gửi SNI hoặc Host như `api.example.com`. Tùy client/gateway, TLS handshake hoặc HTTP virtual host routing có thể thất bại.

Khắc phục:

1. Cấp chứng chỉ backend có **SAN** cho private DNS name đúng.
2. Cấu hình **upstream host/SNI** theo cách gateway product hỗ trợ.
3. Đảm bảo private DNS trả IP của backend tương ứng.
4. Giữ certificate verification bật; không sử dụng `curl -k`/`insecureSkipVerify` như biện pháp production.
5. Nếu dùng mTLS, kiểm client certificate trust và rotation.

### 10.3. Cert phía public gateway

Cloud-native API Gateway tích hợp **Alibaba Cloud Certificate Management Service** để liên kết custom HTTPS certificates vào domain; không lưu certificate private key trong Git/IaC plaintext. Traditional gateway cũng có domain/certificate configuration riêng. Chứng chỉ **public client-facing** khác với chứng chỉ **gateway → upstream backend**, nên cần rotation/testing ở cả hai chặng.

## 11. Xác thực, phân quyền và bảo vệ API

### 11.1. Phân biệt Cloud RAM và caller authorization

| Cơ chế | Ai dùng | Mục đích |
|---|---|---|
**Alibaba RAM** | DevOps/CI/CD/admin, service-linked role | Ai được tạo gateway, routes, grant integration, xem logs |
**Client authentication** | Mobile/web/partner API caller | Ai được gọi `GET /orders` hoặc `POST /orders` |
**Backend service auth** | Gateway hoặc upstream workloads | Ai được kết nối và thực hiện request lên backend |
**Database authorization** | Spring Boot service account | App được thao tác bảng RDS/Tair nào |

Một RAM principal có quyền `CreateRoute` **không** tự có quyền đọc đơn hàng của người dùng; ngược lại một client có JWT hợp lệ **không** được quyền thay gateway route config.

### 11.2. Traditional AppCode / AppKey / Signatures

Traditional API Gateway có mô hình API Group, API definitions và **application authorization**. AppCode là cơ chế đơn giản để gọi API trong tình huống phù hợp, nhưng nếu lưu AppCode dài hạn trong frontend public có thể bị trích xuất. Đối với API cần xác thực người dùng cuối, nên xét JWT/OIDC hoặc backend identity mechanism phù hợp. Không copy hướng dẫn **AppCode header** sang Cloud-native API Gateway mà chưa kiểm API/route auth model.

### 11.3. Cloud-native JWT/OIDC và Consumer Authentication

Cloud-native hỗ trợ:

- **Global authentication** (ví dụ JWT/OIDC/custom auth) cho các tuyến cần bảo vệ.
- **Consumer authentication** ở HTTP/REST API/route với API Key, JWT hoặc HMAC theo policy.
- **Consumer authorization** gắn consumer với API sau khi bật authentication.
- IP allowlist/denylist, rate limiting và các policy liên quan.

Docs **Configure a consumer authentication policy (17/06/2026)** cảnh báo: **sau khi bật consumer authentication phải bind consumer authorization vào API**, nếu không API có thể không truy cập được. Vì vậy 403 sau khi bật auth không nhất thiết là backend SG.

### 11.4. JWT không đồng nghĩa object-level authorization

Gateway có thể xác minh token `iss/aud/signature/exp` và đưa claims đến backend theo policy. Nhưng backend vẫn phải kiểm:

```text
Caller sub=user-123
GET /v1/orders/1001

Backend must verify:
  Does order_id=1001 belong to user-123?
  Is account active and allowed to view it?
  Is tenant_id matched and not spoofed?
```

Nếu chỉ kiểm token hợp lệ mà không kiểm owner/tenant, API có nguy cơ **Broken Object Level Authorization (BOLA/IDOR)**.

### 11.5. CORS không phải authentication

Browser CORS policy kiểm soát trình duyệt có cho JavaScript ở một origin khác truy cập response không. `Access-Control-Allow-Origin: *` hoặc whitelist không ngăn `curl`/server-side clients gửi request. API cần JWT/OIDC/HMAC/API key, network restrictions và rate limits theo loại client. Tránh bật `Allow-Credentials=true` với wildcard origins trên đường auth có cookies.

### 11.6. WAF, rate limiting và IP access control

- WAF giúp lọc một số mẫu tấn công ở ingress khi tích hợp được.
- Rate limits giới hạn QPS theo route/client/IP/token tùy edition và policy.
- IP rules phù hợp B2B allowlist hoặc mạng nội bộ.
- Backend cần **own rate limiting/authorization** cho rủi ro khó thể hiện tại gateway, như fraud hoặc quota theo tài khoản.
- Không cho gateway lỗi rồi bypass trực tiếp public ECS IP để “tạm khắc phục” khi security posture không cho phép.

## 12. Security group và đường đi gói tin: cách kiểm lớp mạng

### 12.1. Checklist theo bốn bước TCP

```mermaid
flowchart TD
    S["Gateway route selected"]
    DNS{"Resolve upstream DNS/IP?"}
    ROUTE{"Private route / SG / ACL allow?"}
    TCP{"Connect TCP target port?"}
    TLS{"TLS handshake / certificate if HTTPS?"}
    HTTP["Backend receives HTTP request"]
    S --> DNS
    DNS -- "Yes" --> ROUTE
    ROUTE -- "Yes" --> TCP
    TCP -- "Yes" --> TLS
    TLS -- "Yes" --> HTTP
```

Nếu lỗi ở DNS, route, SG, port hoặc TLS, backend Spring Boot **chưa hề xử lý application request**, nên debug controller/repository trước là sai thứ tự.

### 12.2. Tầng nào cần cấu hình?

| Tầng | Câu hỏi | Công cụ/bằng chứng |
|---|---|---|
VPC/region | Gateway và backend có cùng VPC/region theo model? | Instance IDs, vSwitch IDs |
Subnet/route | Gateway ENI/egress IP có route tới target CIDR? | VPC routes/NACL, CEN nếu có |
SG/ACL | Port 8080/80/443 allow đúng source? | ECS SG, CLB ACL, ACK SG |
DNS | Private hostname resolve đúng? | Resolver logs, `nslookup/dig` từ một host có quyền |
TCP listener | Backend thực sự listening đúng IP/port? | `ss -lnt` trên ECS (test), health checks |
HTTP Host/path | Nginx/ALB/controller nhận Host, prefix đúng? | Backend access logs/traces |
TLS/SNI | Cert/CA/hostname khớp? | TLS handshake logs, configured upstream TLS |
Identity | Gateway token/client authorization có pass? | Gateway auth logs, 401/403 |

### 12.3. Health check khác lệnh Debug API

**Traditional VPC authorization Test Connectivity** kiểm khả năng gateway kết nối resource+port; **Cloud-native Service active health checks** kiểm backend node theo probe; **API debug request** kiểm thêm route/auth/HTTP semantics. Có thể **connectivity PASS nhưng business request FAIL** vì wrong Host header, rewrite, JWT policy hoặc DB outage.

### 12.4. Không kiểm bằng cách mở lỗ bảo mật

Không mở public inbound 8080, tắt SG, bỏ TLS validation hoặc thêm `oss:*`/`AdministratorAccess` chỉ để tìm lỗi nhanh. Chọn test host trong cùng VPC, temporary narrow SG rule, trace/request ID và logs; sau test khôi phục policy đã được phê duyệt.

## 13. Spring Boot backend tối thiểu để kiểm routing

### 13.1. Controller kiểm đường đi

```java
// Spring Boot 3.x, Java 17+; chỉ là health/demo endpoint cho LAB.
// Các imports được IDE tổ chức khi đưa vào project.
@RestController
@RequestMapping("/internal")
public class DiagnosticController {

    @GetMapping("/orders/{id}")
    public ResponseEntity<Map<String, Object>> getOrder(
            @PathVariable long id,
            @RequestHeader(value = "X-Request-Id", required = false)
            String requestId) {

        Map<String, Object> result = Map.of(
            "orderId", id,
            "status", "TEST_ONLY",
            "requestId", requestId == null ? "" : requestId,
            "source", "spring-boot-vpc-backend"
        );
        return ResponseEntity.ok(result);
    }
}
```

Đây **không phải API orders production**; code chỉ minh họa backend nhận route đã rewrite. Không cho client quyết định `tenantId`/`userId` thông qua forwarded headers chưa được xác thực. Trong production, controller có service authorization, DB transaction, validation và error handling.

### 13.2. application.yml và Actuator readiness

```yaml
server:
  port: 8080
  # Forwarded headers chỉ được tin khi request đến từ proxy đã kiểm soát.
  forward-headers-strategy: framework

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
```

Tùy setup Actuator, health endpoints có thể là `/actuator/health/liveness` và `/actuator/health/readiness`. **Không public expose Actuator sensitive endpoints**, không bật `env`, `beans`, `heapdump` qua API Gateway. Nếu probe yêu cầu auth, cấu hình health-check identity hoặc route riêng thay vì mở toàn bộ actuator.

### 13.3. Readiness quan trọng hơn chỉ mở port

TCP port 8080 có thể đã mở nhưng app đang **không thể kết nối RDS** hoặc quá tải thread pool. Healthy backend phải phản ánh khả năng xử lý yêu cầu theo tiêu chí cân bằng: liveness không nên phụ thuộc DB để tránh restart storm, còn readiness có thể loại instance không phục vụ được. Với CLB/Cloud-native, cấu hình HTTP health check phù hợp.

### 13.4. Giữ request correlation xuyên các hop

```text
Client Request ID / traceparent
  -> API Gateway access log
  -> Spring Boot HTTP server span
  -> RDS query span / Tair query span
  -> response X-Request-Id
```

Nếu gateway tự tạo request ID, backend nên log ID đó cùng trace ID. **Không ghi raw Authorization/JWT** trong log, và không để untrusted client tự đưa header identity mà app coi như đã xác thực.

## 14. ECS + internal CLB: thiết kế và kiểm backend HA

### 14.1. Sơ đồ Traditional phổ biến

```mermaid
flowchart LR
    CLIENT["Client public HTTPS"]
    GW["Traditional API Gateway"]
    VA["VPC Authorization<br/>CLB internal :80"]
    CLB["Internal CLB listener 80"]
    E1["ECS private A:8080"]
    E2["ECS private B:8080"]
    CLIENT --> GW --> VA --> CLB
    CLB --> E1
    CLB --> E2
```

### 14.2. Trình tự chuẩn bị

1. Tạo hai ECS test nodes trong **VPC private**, triển khai cùng phiên bản Spring Boot app port 8080.
2. Kiểm `GET /actuator/health/readiness` nội bộ từ một test ECS được phép; xác minh response.
3. Tạo **internal CLB** (không public CLB) trong cùng VPC; listener 80 → backends 8080, health check tương ứng.
4. Cấu hình CLB/SG, thấy các backends **Healthy**.
5. Tạo Traditional API Gateway VPC authorization trỏ **CLB instance ID + port 80**.
6. Allowlist gateway egress IPs trong CLB ACL/ECS SG nếu policy yêu cầu.
7. Tạo API route external `/v1/orders/{id}` → backend `/internal/orders/{id}`.
8. Test canary/negative cases; tắt một ECS node trong lab để xác minh CLB còn route đến node khỏe.

### 14.3. Không đặt HTTPS ở đâu cũng tùy tiện

Có thể dùng `client HTTPS → gateway HTTPS termination → internal CLB HTTP → ECS` hoặc **TLS end-to-end**. Nếu listener HTTPS ở internal CLB/NGINX, API Gateway upstream phải cấu hình scheme/Host/SNI/cert tương ứng. Chọn theo security policy, latency, operational complexity, không dùng private VPC làm lý do mặc định bỏ encryption.

### 14.4. CLB health check và capacity

Một CLB có thể báo backend Healthy nhưng ứng dụng timeout ở query nặng; đó là hai mức kiểm khác nhau. Cần:

- Readiness và endpoint health phù hợp, không chỉ TCP 8080.
- Minimum 2 instances nếu SLA yêu cầu, phân AZ nếu kiến trúc cho phép.
- Autoscaling/capacity plan theo **concurrent requests**, DB connection pool và p99 latency.
- Graceful shutdown/deregister trước khi scale in.
- Mỗi upstream/gateway timeout budget nhỏ hơn hoặc phù hợp với client SLA.

## 15. Cloud-native + ACK: Pod reachability và service discovery

### 15.1. Mẫu Kubernetes Service (minh họa)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: commerce-test
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: app
          image: <trusted-registry>/orders:<immutable-tag>
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: commerce-test
spec:
  type: ClusterIP
  selector:
    app: orders
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

**Đây là Kubernetes manifest minh họa**, không phải nội dung phải chép nguyên vào project. Replace image placeholder, RBAC/ServiceAccount, limits, liveness, topologySpreadConstraints, PodDisruptionBudget, securityContext và NetworkPolicy theo môi trường thật. Không triển khai image chưa được duyệt.

### 15.2. Gateway có thể lấy endpoints thế nào?

Cloud-native gateway đăng ký **ACK Service Source**, đọc namespace và Service, đồng bộ **Endpoints/Pod IP**. Vì vậy:

- Namespace `commerce-test` và Service `orders` phải tồn tại.
- Gateway source phải đúng ACK cluster/region/VPC.
- Pod network CIDR/SG phải cho phép gateway data plane tới port 8080.
- Nếu Service không có **ready endpoints** hoặc selector sai, gateway có thể không tìm được upstream.
- Nếu deploy rolling update, gateway/service discovery phải cập nhật endpoint list kịp thời.
- Với service type `ClusterIP`, không nhất thiết tạo public ALB/CLB.

### 15.3. Khi nào cần ALB/NLB?

**Application Load Balancer (ALB)** hoặc **Network Load Balancer (NLB)** có thể có vai trò riêng về L7/L4 routing, network scaling, Kubernetes ingress và service exposure. Nhưng nếu mục tiêu là **Cloud-native API Gateway → ACK** qua service discovery, thêm một ALB chỉ để gateway gọi lại ACK có thể tạo **extra hop/cost/health-check complexity**. Dùng ALB/NLB khi có yêu cầu riêng hoặc integration model chính thức, không mặc định tương đương **Traditional VPC Access Authorization** vốn nêu ECS/internal CLB.

### 15.4. Cấu hình routing và auth cho ACK

```text
Gateway Instance:
  Name: commerce-gw-test
  Region/VPC: same as ACK
  Network: Internet + Private (lab, if allowed)

Service Source:
  Type: ACK
  Cluster: commerce-ack-test

Service:
  Namespace: commerce-test
  Kubernetes Service: orders
  Port: 8080

HTTP API Route:
  Host: api.example.com
  Method: GET
  Client path: /v1/orders/{id}
  Upstream: orders:8080
  Rewrite: /internal/orders/{id}
  Auth: JWT/consumer policy (configured and bound)
```

Tên field/phần rewrite phụ thuộc Console. Hãy test thực tế route preview/Debug và log upstream URL; không mặc định syntax wildcard/path parameter của **Traditional** giống Cloud-native HTTP route.

## 16. Dòng request từ Internet tới RDS: kiểm trạng thái từng hop

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant U as Private ECS/ACK
    participant DB as RDS private
    C->>G: GET /v1/orders/1001 + JWT
    G->>G: TLS termination + auth + route
    G->>U: GET /internal/orders/1001
    U->>U: Object-level authorization
    U->>DB: SELECT order WHERE id=1001 and owner=caller
    DB-->>U: Authorized row
    U-->>G: 200 JSON + request ID
    G-->>C: 200 HTTPS response
```

**Không dùng gateway làm database proxy.** Gateway chỉ gọi backend HTTP service, backend dùng **RDS private endpoint** với database credentials/transaction và SQL parameter binding. JWT auth ở gateway và read filtering ở SQL là hai lớp phòng vệ khác nhau.

### 16.1. Nếu response là 401?

Gateway/client auth có thể fail trước route, ví dụ thiếu JWT, signature invalid, wrong audience, expired token. Xem gateway auth log, **không mở SG** để chữa.

### 16.2. Nếu response là 502?

Gateway đã match route nhưng upstream connection hoặc protocol/response fail. Điều tra IP/port, SG, TLS/SNI, connection reset, backend crash, wrong Host/vhost.

### 16.3. Nếu response là 504?

Gateway chờ upstream quá lâu: connect timeout hoặc request/read timeout (tùy product), backend DB query chậm, no healthy endpoints, retry storm. Kiểm **gateway upstream timeout + backend p99 + RDS latency** và deadline budget.

### 16.4. Nếu response là 404?

Có thể route chưa match ở gateway (Host/path/method), hoặc route đã forward nhưng Spring Boot controller path không khớp. Dùng **gateway access log upstream status/request ID** để phân biệt hai tình huống.

## 17. Timeout budget, retries và an toàn giao dịch

### 17.1. Timeout có nhiều lớp

```mermaid
flowchart LR
    C["Client deadline"]
    G["Gateway route timeout"]
    U["Upstream HTTP service timeout"]
    DB["RDS query/transaction deadline"]
    C --> G --> U --> DB
```

Ví dụ **mục tiêu thiết kế** cho API `GET`:

```text
Client timeout:             5.0 s
Gateway route timeout:      4.5 s
Backend work budget:        3.5 s
RDS statement timeout:      2.0 s
Connection/TLS overhead:    < 0.5 s (trong headroom)
```

Đây là số **minh họa**, không phải thông số mặc định hay giới hạn sản phẩm. Các giới hạn backend/connect/read/write timeout theo gateway type khác nhau. Nếu gateway timeout 1 giây mà RDS query mất 10 giây, client có thể nhận **504** trong khi backend vẫn tiếp tục tính toán và chiếm DB connection. Cần quản lý **cancellation/deadline propagation** nếu framework/driver hỗ trợ.

### 17.2. Traditional và Cloud-native có timeout khác nhau

- **Traditional Swagger HTTP-VPC extension:** docs ghi timeout 500–30.000 ms, default 10.000 ms **cho extension đó**.
- **Traditional TCP connection:** cần phân biệt **ConnectionTimeout, WriteTimeout, ReadTimeout**.
- **Cloud-native route:** có **Timeout Policy** và route-level timeout; docs 23/06/2026 ghi **0 hoặc disable policy có thể khiến gateway chờ vô thời hạn** ở policy đó, nên không đặt 0 khi cần bounded latency.

Không suy từ UI của một gateway rằng tất cả gateway types có cùng đơn vị mili-giây/giây và cùng default.

### 17.3. Retry nguy hiểm với POST/PATCH

Cloud-native có route-level **Retry Policy** theo các điều kiện 5xx/connect-failure/reset. Tài liệu **26/08/2026** nêu khi policy disabled, có thể vẫn áp **default retries=2** tùy route/settings; tài liệu tạo route cũng có default **2 retries**.

Tình huống nguy hiểm:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant A as Spring Boot
    participant DB as RDS
    C->>G: POST /v1/orders (Idempotency-Key=K1)
    G->>A: Forward POST
    A->>DB: COMMIT new order
    DB-->>A: COMMIT OK
    A--xG: Response timeout/reset
    G->>A: Automatic retry POST
    A->>DB: Retry K1
    DB-->>A: Same order result (idempotent)
    A-->>G: 200 order created
    G-->>C: 200
```

Nếu backend **không triển khai idempotency key/unique constraint**, retry của gateway có thể tạo **hai đơn hàng**. Với routes có side effects:

1. Xác định **retry policy effective**, không chỉ xem nút Enabled/Disabled.
2. Đặt `Retry Times=0` cho non-idempotent routes nếu chưa có protocol an toàn.
3. Với retry cho POST/PUT, dùng **Idempotency-Key + RDS uniqueness/transaction** và kiểm outcome sau timeout.
4. Giới hạn max attempts, per-try timeout, backoff và downstream concurrency.
5. Test lỗi “RDS commit thành công nhưng response bị mất” trước production.

### 17.4. Rate limit + circuit breaker

API Gateway rate limits bảo vệ entry point nhưng DB/cache có giới hạn riêng; cần **bulkhead/connection pool limits** ở backend để tránh mọi request vượt quá khả năng RDS. Với lỗi upstream liên tục, circuit breaker/fallback phải phân loại nghiệp vụ: có thể trả cached catalog nhưng **không trả giả thanh toán thành công**.

## 18. Health checks, load balancing, canary và rollout

### 18.1. Health check phải hợp mô hình

| Backend | Kiểm healthy | Điều cần tránh |
|---|---|---|
ECS direct | App readiness + OS/network | Một ECS duy nhất làm SPOF |
Internal CLB → ECS | CLB listener/target health checks | TCP healthy nhưng controller 500 |
Cloud-native → ACK | Pod readiness/Endpoint updates + active checks | Gateway cố gọi Pod terminating |
Cloud-native → fixed IP | Gateway active health check | IP đổi nhưng Service không cập nhật |
MSE Nacos | Discovery metadata + service health | Stale registry/registration |

Theo tài liệu Cloud-native **Services (02/06/2026)**, active health checks có thể tạm **loại unhealthy backend nodes khỏi load balancing pool** rồi thêm lại khi phục hồi. Nhưng monitor health status không tự bảo đảm downstream dependency hoạt động đúng business.

### 18.2. Canary theo đường dẫn hoặc trọng số

```text
Route: GET /v1/products/*
Upstream v1: 95%
Upstream v2:  5%

Observe:
  upstream 5xx/p99,
  RDS query and thread pool pressure,
  user/session consistency,
  rollback speed.
```

Cloud-native có weight-based/content/tag-based routing theo API/route. Canary **read traffic** thường an toàn hơn write traffic; với checkout/payment, phải xét consistency khi cùng user rơi vào hai versions và compatibility của RDS schema.

### 18.3. Rolling update trên ACK

Khi Pods scale in/rollout:

1. Readiness false trước khi dừng phục vụ.
2. Service endpoints/gateway discovery cập nhật.
3. Drain in-flight requests trong grace period.
4. Đảm bảo gateway upstream idle timeout và app keep-alive tương thích.
5. Theo dõi 503/connection resets và restart behavior.

Nếu gateway dùng **fixed Pod IP** thay service discovery, rolling update có thể phá route ngay khi Pod IP đổi. Vì vậy ưu tiên ACK Service Source cho ACK workload.

### 18.4. Đa AZ không thay DR

Gateway nodes ở nhiều AZ, CLB/ALB targets và ECS/ACK replica nhiều AZ có thể tăng HA vùng đó. Nhưng nếu **region** gặp sự cố, cần multi-region gateway/DNS failover/replication/secret/config plan riêng và đo RTO/RPO. Không tuyên bố “hai vSwitch ở hai AZ = chịu được mất cả region”.

## 19. Ghi log, tracing và quan sát đầy đủ request path

### 19.1. Các chỉ số cốt lõi

| Metric / SLI | Lớp | Vì sao |
|---|---|---|
Request QPS, concurrent requests | Gateway | Sizing và phát hiện burst |
Gateway `2xx/4xx/5xx` | Gateway | Client errors vs server errors |
Upstream status code + response flags | Gateway ↔ backend | 502/503 phát sinh ở đâu |
Gateway total/request latency p50/p95/p99 | Gateway | Public SLO |
Upstream connect latency/TTFB | Gateway ↔ backend | Lỗi VPC/TLS/slow server |
Healthy endpoint count | CLB/Cloud-native Service | Biết còn backend nodes nào |
JWT/Auth reject count | Gateway security | Token/config/abuse |
Rate-limit 429 count | Gateway policy | Throttling vs capacity |
ECS/ACK CPU, memory, worker threads | Backend | Process saturation |
RDS QPS/slow SQL/connection count | Database | Backend bottleneck |
VPC/SG/CLB connection rejects | Networking | Chặn nguồn/port |
Access log bytes/retention | SLS | Cost/privacy |

### 19.2. Cloud-native logs và traces

Theo docs **Observation and Analysis** và **Enable log delivery (21/09/2026)**:

- **Business Monitoring** và **Resource Monitoring** hiển thị gateway metrics.
- **Simple Log Service (SLS)** nhận access logs khi bật delivery.
- **Tracing Analysis/SkyWalking/ARMS** tích hợp distributed tracing.
- Có thể export metrics sang hệ thống giám sát theo tính năng.

**Log shipping Cloud-native có thể không thu thêm phí tại gateway nhưng SLS vẫn tính phí theo usage.** Đặt retention, indexing và sampling phù hợp; không ghi bearer token/body chứa PII.

### 19.3. Đọc response_flags thay vì đoán mã lỗi

Cloud-native FAQ 2026 có các ví dụ:

| HTTP | `response_flags` | Ý nghĩa có thể |
|---|---|---|
429 | `RL` | Throttling rule |
502 | `UPE` | Upstream protocol error, ví dụ header `Transfer-Encoding` trùng |
503 | `UH` | Không có healthy backend IP |
503 | `UC` | Upstream đóng connection trong lúc forward |
503 | `UF` / `URX` | Không kết nối được upstream hoặc retry failure |
503 | `NC` | Không tồn tại/không khớp service config/port |

Nếu `response_flags` rỗng và có `upstream_host`, **backend có thể là nơi trả 5xx**; kiểm Spring Boot/Nginx logs thay vì mặc định quy lỗi cho gateway. Mã cụ thể và ý nghĩa chi tiết tùy gateway version; kiểm FAQ hiện hành.

### 19.4. Một trace đầy đủ

```text
trace_id = trace-synthetic-a1

Gateway:
  route = GET /v1/orders/{id}
  upstream = 10.20.10.13:8080
  client_status = 504
  total_latency = 4501 ms

Spring Boot:
  X-Request-Id = synthetic-a1
  controller = GetOrder
  RDS query = 4200 ms (slow SQL)

Diagnosis:
  Không phải VPC ACL lỗi.
  Sửa RDS query/index, budget và slow-call limits.
```

**Đây là ví dụ giả lập**, không phải số liệu của gateway thực. Nếu backend không có trace/request ID trùng, phải bổ sung instrumentation trước khi kết luận root cause.

## 20. CORS, DNS, domain và quyền truy cập private clients

### 20.1. API công khai cho mobile/web

```text
Public DNS:
  api.example.com -> gateway public endpoint (record theo console)

TLS:
  Certificate Manager -> gateway domain binding

Route:
  Host api.example.com, /v1/* -> private backend

Backend:
  no EIP, private ECS/ACK, RDS private.
```

Không tạo record DNS public trỏ trực tiếp tới private ECS IP; public clients không route được tới IP RFC1918 đó. Cũng không nên bật public IP trên backend chỉ vì chưa cấu hình VPC authorization.

### 20.2. Chỉ internal users gọi API

- Với **Cloud-native**, chọn **Private Network** khi tạo gateway nếu chỉ private clients.
- Với **Traditional**, dùng **VPC-internal domain name** của API group và cấu hình VPC access tương ứng; dedicated instance có ràng buộc VPC authorized theo tài liệu.
- Với hybrid clients qua **CEN/VPN/Express Connect**, cần routing/DNS private và gateway type hỗ trợ; không coi `curl` từ laptop VPN chạy được là bằng chứng mọi subnet đều route được.

### 20.3. Trình duyệt khác Postman/curl

Browser gửi **CORS preflight OPTIONS** khi cần. Nếu route/method/auth chỉ cho GET/POST mà gateway chặn OPTIONS trước CORS policy, frontend có thể báo “CORS error” dù `curl GET` trả 200. Cần:

- Đúng allowed origins, methods và headers (Authorization, Content-Type).
- Xử lý OPTIONS/preflight trước policy đòi bearer token nếu sản phẩm áp flow đó.
- Không dùng `Access-Control-Allow-Origin: *` cộng `Allow-Credentials: true` cho cookies.
- Phân biệt CORS browser-layer với TLS/DNS/firewall-layer.

## 21. Xác minh đường truyền từ VPC: lệnh và bằng chứng

### 21.1. Test từ ECS được phép trong cùng VPC

```bash
# Chạy trên ECS TEST có quyền trong VPC, không phải trên Internet laptop.
# Thay PRIVATE_IP bằng địa chỉ test thực, không dùng trong production.
curl -v --connect-timeout 2 --max-time 5 \
  http://<PRIVATE_IP>:8080/actuator/health/readiness

# Kiểm TCP port; lệnh này minh họa trên Linux có nc.
nc -vz -w 2 <PRIVATE_IP> 8080

# Nếu dùng private DNS:
nslookup orders.internal.example.test
```

Các lệnh cho biết **một ECS có thể kết nối backend**, chưa chứng minh gateway được phép. Traditional cần thêm **VPC Authorization Test Connectivity**, Cloud-native cần test route từ chính gateway.

### 21.2. Kiểm gateway public route

```bash
# API đã được publish, domain/TLS và caller JWT đã cấu hình.
# KHÔNG dùng token thật trong ghi chép/lịch sử terminal công khai.
curl -i --connect-timeout 3 --max-time 8 \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer <TEST_JWT>' \
  -H 'X-Request-Id: lab-req-1001' \
  'https://api.example.com/v1/orders/1001'
```

Nếu không có domain thật, dùng **gateway-provided test/debug endpoint** và Host theo Console, không tự tạo public DNS/TLS giả. `api.example.com` là tên minh họa, không phải endpoint để gọi thật.

### 21.3. Test bằng Host header khi backend có virtual hosts

```bash
# Chỉ trong VPC TEST; với HTTP backend dùng Host thích hợp.
curl -i \
  -H 'Host: orders.internal.example.test' \
  'http://<PRIVATE_IP>:8080/internal/orders/1001'
```

Với HTTPS, không dùng `curl -k`. Sử dụng private DNS name trùng certificate/SAN và CA trust chain được cấu hình; không cho hostname test trỏ nhầm public Internet.

### 21.4. Những bằng chứng cần lưu

- VPC ID, gateway instance ID/edition, backend resource ID/port, route ID.
- VPC authorization connectivity result hoặc Cloud-native Service health state.
- Request ID, timestamp, gateway status/upstream status, backend app log trace.
- SG/ACL rule **source scoped**, evidence negative access denied.
- Private IP path, DNS resolution và TLS certificate hostname match.
- Phụ trách rollback, cost owner và test environment.

Không lưu thông tin nhạy cảm (JWT thật, DB passwords, AccessKeys) vào báo cáo lab hoặc SLS raw headers.

## 22. Phân quyền vận hành, service-linked roles và change management

### 22.1. Tách operator, deployer và caller

| Vai trò | Quyền nên có | Không nên có |
|---|---|---|
Platform admin | Tạo gateway instance/VPC integration, review SG/role | Không tự đọc PII mọi API |
API developer | Tạo/test API routes trong scope project | Không mở public CIDRs/disable WAF toàn hệ thống |
CI/CD service role | Publish route/version có audit | Không giữ permanent root AccessKey |
Security reviewer | Đọc policy, logs, IAM, phê duyệt TLS/auth | Không làm thay người sở hữu dữ liệu |
API consumer | Token/key để gọi API được cấp | Không được CreateGateway hoặc chỉnh route |
Backend ECS/ACK service | RDS/Tair/OSS permissions theo chức năng | Không có admin trên toàn cloud |

### 22.2. Cloud-native service-linked role

**`AliyunServiceRoleForNativeApiGw`** giúp Cloud-native gateway kết nối/đọc thông tin dịch vụ VPC/ACK/SLB/MSE theo tích hợp. Một số role khác dùng cho FC, CloudFlow hoặc KMS theo sản phẩm. Đây là **cloud control-plane integration**, không phải chứng chỉ xác thực client. Cần cho phép chính xác service-linked role theo hướng dẫn console, không gán `AdministratorAccess` cho ECS app chỉ để gateway tìm được Service.

### 22.3. Principle of least privilege ở mạng

- Gateway data plane chỉ nên gọi đúng backend ports.
- Backend không có public EIP nếu không cần.
- Internal CLB ACL/ECS SG giới hạn gateway source IPs.
- ACK NetworkPolicy/SG/ServiceAccount được kiểm theo ranh giới thực.
- RDS/Tair chỉ nhận từ backend, không phải Internet client.
- Tách dev/test/prod bằng accounts/VPCs/roles nếu yêu cầu isolation cao.
- Bật ActionTrail và audit việc đổi gateway route, domain, auth, SG và certificate.

### 22.4. Không mở rộng truy cập trước khi có rollback

Một thay đổi sai ở route hoặc auth global có thể khiến **mọi consumers cùng lỗi**. Phải giữ cấu hình/route version trước, có canary và các phép đo 401/403/5xx. Nếu đổi service-linked role hoặc SG, review blast radius cả với những services dùng chung instance.

## 23. Capacity planning: QPS, connection concurrency và database bottlenecks

### 23.1. QPS không đủ để chọn size gateway

Giả sử gateway nhận 2.000 requests/s, backend trung bình xử lý trong 200 ms:

```text
Little's law (xấp xỉ với hệ thống ổn định):
  Concurrent in-flight ≈ arrival_rate × response_time

  2.000 req/s × 0,2 s = 400 concurrent requests

Nếu p99 latency tăng tới 2 giây, số in-flight
có thể tăng mạnh trong burst, dù QPS không đổi.
```

Không áp p99 trực tiếp vào Little's law cho **giá trị trung bình**; ví dụ nhằm minh họa tail latency làm cạn worker connections/queues. Capacity cần nhìn **QPS, request/response bytes, concurrency, TLS cost, backend p99 và downstream pools**.

### 23.2. Gateway cần đủ node, backend cần đủ replica

Cloud-native docs **Create a gateway instance (25/08/2026)** cảnh báo **single-node gateway không có SLA**, production nên chọn spec nhiều nodes. Với Traditional dedicated, specs có giới hạn max requests/s, concurrent requests và outbound bandwidth. Backend ECS/ACK scale theo thực tế, tránh thêm gateway capacity khi RDS đã hết connections.

### 23.3. Một ví dụ load test

```text
Baseline:
  Gateway QPS = 1.000
  Gateway p99 = 180 ms
  Backend p99 = 130 ms
  RDS connections = 150 / max 500

Burst:
  Gateway QPS = 3.000
  Gateway p99 = 4.500 ms
  Backend p99 = 4.200 ms
  RDS connections = 500 / max 500

Diagnosis:
  Backend DB pool saturated before upgrading gateway.
```

Đây là **số giả định**, không đại diện instance loại nào. Cần thử load trong sandbox, không gửi stress traffic vào production route hoặc RDS shared.

### 23.4. Request body và upload lớn

Body lớn có thể gây 413/buffer limits ở gateway hoặc backend, tăng memory và traffic cost. Với upload ảnh/Excel lên OSS, cân nhắc **short-lived OSS signed upload** hoặc direct upload workflow có quyền hẹp; gateway phát **upload authorization**, không proxy toàn bộ file hàng trăm MB khi không cần.

## 24. Multi-VPC, hybrid cloud và rủi ro cấu hình nhầm

### 24.1. Cùng VPC là đường ngắn nhất

```mermaid
flowchart LR
    G["Cloud-native API Gateway<br/>VPC A"]
    S["ACK/Backend<br/>VPC A"]
    G -->|"Same VPC, private"| S
```

Đường đơn giản nhất cho Cloud-native là **gateway và service source cùng VPC/region**, có routes/SG/Pod endpoints rõ. Nếu backend ở region khác, phải xem **khả năng product support** và thiết kế connectivity, không giả định tạo Service Source bằng cách nhập VPC khác.

### 24.2. Traditional conventional cho nhiều VPC backends

```mermaid
flowchart LR
    G["Traditional API Gateway<br/>Conventional dedicated"]
    A["VPC Access A<br/>ECS/internal CLB :80"]
    B["VPC Access B<br/>ECS/internal CLB :8080"]
    VA["Backend VPC A"]
    VB["Backend VPC B"]
    G --> A --> VA
    G --> B --> VB
```

Docs **VPC-integrated dedicated vs conventional dedicated (25/08/2026)** mô tả **conventional** thích hợp với backend ở **nhiều VPC** nhờ nhiều VPC access authorizations, còn **VPC-integrated** thích hợp nhiều backends ở **một VPC**. Phải kiểm instance/region/feature cụ thể.

### 24.3. On-prem/backend qua private hybrid link

Nếu Spring Boot chạy trong data center on-premises và công ty có kết nối **CEN/VPN Gateway/Express Connect**, một Traditional VPC-integrated gateway có thể có lợi vì **private egress IP nằm trong VPC**; nhưng cần:

- Routing hai chiều tới on-prem CIDR, không chồng lấn CIDR.
- Firewall allow gateway egress, **return path** và port.
- DNS private cho backend host, xử lý split-horizon.
- TLS/mTLS và certificate SAN phù hợp.
- Bandwidth/latency/retransmission cùng SLA của hybrid link.
- Monitor route/VPN/BGP failures, không chỉ API status.

### 24.4. VPC peering/CEN không thay gateway feature support

Có network connectivity giữa VPC A và B qua CEN **không mặc định** khiến console Cloud-native cho thêm ACK/MSE source từ VPC B như cùng VPC. **Product source integration constraints** và **network reachability** là hai bài toán khác. Nếu cần fixed private endpoint ở VPC khác, phải xác nhận gateway route tới endpoint đó được hỗ trợ/được phép theo topology và security review.

### 24.5. API cho B2B đối tác

Nếu consumer là đối tác trên private interconnect, có thể dùng private gateway access, VPN/CEN và consumer authentication đồng thời. Nhưng **private network không tự xác thực danh tính đối tác**: vẫn cần JWT/mTLS/API key/HMAC và kiểm tenant/authorization trên backend.

## 25. Chi phí: gateway instance, xử lý dữ liệu, Internet, load balancer và logs

### 25.1. Traditional và Cloud-native có cách tính phí khác nhau

| Nhóm | Billing trong tài liệu 2026 | Điều cần dự toán |
|---|---|---|
**Traditional dedicated** | Instance specification fees + outbound Internet traffic | Size theo QPS/concurrency, runtime, băng thông |
**Traditional serverless/shared** | API call charges + outbound Internet traffic | API calls, traffic, quota và network |
**Cloud-native dedicated** | Gateway instance fee + **data processing fee** + Internet traffic/CDT | Node spec, request+response bytes, public/private processing, logs |
**Internal CLB** | Phí SLB/CLB theo model nếu triển khai riêng | Listener/LCU hoặc edition/traffic phù hợp |
**ECS/ACK backend** | VM/Pod/node compute, storage, logs | Backend replicas, autoscale |
**SLS/ARMS** | Log ingestion/index/retention, tracing, metrics theo gói | Tránh logging full bodies/PII |
**VPC/NAT/CEN/transfer** | Phụ thuộc topology | Cross-region, public egress, hybrid circuits |
**RDS/Tair** | Database/cache instances & throughput | Query amplification do retry/canary |

### 25.2. Private network không nghĩa mọi khoản phí bằng 0

Trong hướng dẫn tạo Cloud-native, chọn **Private Network** có thể tránh **public Internet traffic fees** khi clients chỉ gọi private ingress. Nhưng docs **Cloud-native Billing Overview (18/06/2026)** còn liệt kê **data processing charges** cho traffic gateway, kể cả loại **VPC/private**. Vì vậy:

```text
No public Internet traffic charge
    !=
No gateway data processing fee
    !=
No instance fee.
```

Không lấy phát biểu “private traffic no traffic fees” để suy rằng toàn bộ VPC gateway requests là miễn phí.

### 25.3. Ví dụ tính nhanh processing volume

Giả sử:

```text
API request rate:                1.000 requests/s
Average HTTP request body:       1 KiB
Average HTTP response body:      4 KiB
Combined payload:                5 KiB/request

Payload throughput:
  1.000 × 5 KiB/s ≈ 4,88 MiB/s.

30 days at constant load:
  4,88 MiB/s × 2.592.000 s
  ≈ 12,07 TiB of payload.
```

Đây **không phải số billing chính xác**: có headers, TLS/network overhead, payload compression, retries, fan-out, cache hits, spikes, response streaming và thời điểm tính phí. Nhưng phép tính cho thấy **data processing volume** có thể là khoản đáng kể khi response JSON lớn.

### 25.4. Cost of an extra hop

Nếu kiến trúc là:

```text
Cloud-native Gateway -> internal ALB -> internal CLB -> ECS -> RDS
```

các hops bổ sung có thể làm tăng latency, health checks và phí. Chỉ giữ ALB/CLB khi có nhu cầu **L7 path routing, load balancing, central ingress hoặc boundary** mà Cloud-native service discovery không đủ. Ngược lại, với Traditional conventional, **internal CLB trước nhiều ECS** là pattern HA phù hợp để VPC authorization trỏ tới một resource ổn định.

### 25.5. Chi phí vận hành và cleanup

- Cloud-native pay-as-you-go có thể **tính tròn giờ** theo docs, nên instance test để quên vẫn tính phí.
- Gateway data processing, SLS access logs và public CDT traffic cần monitor riêng.
- Sau lab, hủy **route, service source, gateway test instance, CLB test**, nhưng chỉ đúng tài nguyên lab và sau khi xác nhận không còn clients.
- Xóa service-linked role/policy dùng chung có thể phá integration khác; **không xóa IAM system role toàn account** chỉ vì lab kết thúc.
- Thực hiện cost tagging/owner/budget alerts và theo dõi chi phí sau thay đổi canary/retry.

## 26. Runbook chẩn đoán: từ gateway tới VPC backend

### 26.1. Ma trận nguyên nhân và xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Điều tra chính |
|---|---|---|
Client không resolve API domain | DNS sai record, private/public domain confusion | DNS, CNAME/A record theo Console |
TLS handshake fail ở public domain | Certificate expired/SAN mismatch/SNI | Certificate Management + gateway domain |
401 ở gateway | Missing/invalid JWT, API key, AppCode, HMAC | Auth policy, token issuer/audience/clock |
403 sau khi bật consumer auth | Quên bind consumer authorization hoặc IP ACL | Global vs route policy, consumer binding |
404 chỉ trên một endpoint | Host/path/method mismatch, route priority, rewrite | Gateway route match log và Spring path |
405 | Method không được route hoặc WAF rule, tùy gateway | Route/WAF access log |
413 | Gateway connection/body buffer hoặc backend limit | `response_flags` và upstream_host |
429 | Rate limiting | `response_flags=RL` và quota configuration |
502 | Protocol error, TLS issue hoặc backend 502 | `UPE`, upstream host/headers/TLS |
503 `UH` | No healthy upstream | Readiness/health, ACK endpoint list |
503 `UC` | Upstream closed connection | Idle timeout mismatch / app restart |
503 `UF`/`URX` | Gateway không tới IP/port | SG, vSwitch route, backend listener |
503 `NC` | Service không tồn tại hoặc route port sai | Service/port mapping/re-sync |
504 | Upstream timeout/read/connect delay | Gateway timeout, p99 backend, RDS slow SQL |
Traditional VPC authorization connectivity FAIL | Resource ID/port sai, SG/ACL chặn, instance restrictions | VPC authorization, egress IP, test version |
ACK backend biến mất sau rollout | Pod IP đổi, discovery lỗi, selector sai | Service Source/Endpoints readiness |
Direct IP fixed service lỗi sau autoscale | Backend private IP thay, fixed endpoint stale | Update Service hoặc DNS/discovery |
Mixed HTTP/HTTPS lỗi | Wrong upstream protocol, SNI/SAN/trust store | Gateway service traffic TLS rules |
API HTTP works, browser CORS error | Preflight OPTIONS/allowed origin/header | Browser devtools, gateway CORS rule |
Backend trả sai redirect URL HTTP | Không trust proxies, `X-Forwarded-Proto` sai | Forwarded headers strategy, TLS termination |
Slow only through gateway | Extra hop, retries, rate limit, logs, TLS | Per-hop traces and latency budget |
API 200 nhưng user xem nhầm tenant | Backend BOLA/IDOR | Authorization code/data checks |
Cost tăng mạnh | Excess retries, public egress, verbose SLS logging | Billing, route retry config, data volume |

### 26.2. Cây điều tra

```mermaid
flowchart TD
    START["Request thất bại"]
    DNS{"DNS/TLS client ↔ gateway OK?"}
    AUTH{"Gateway authentication OK?"}
    MATCH{"Route Host/path/method match?"}
    BACK{"Gateway can reach upstream IP:port?"}
    APP{"Backend HTTP/controller healthy?"}
    DB{"Backend dependencies RDS/Tair healthy?"}
    DONE["Correlate trace and fix exact layer"]
    START --> DNS
    DNS -- "No" --> D1["DNS/cert/public-private ingress"]
    DNS -- "Yes" --> AUTH
    AUTH -- "No" --> D2["JWT/AppCode/consumer auth/IP policy"]
    AUTH -- "Yes" --> MATCH
    MATCH -- "No" --> D3["Route method/path/host/rewrite"]
    MATCH -- "Yes" --> BACK
    BACK -- "No" --> D4["VPC auth/SG/ACL/DNS/port/TLS"]
    BACK -- "Yes" --> APP
    APP -- "No" --> D5["Pod/ECS readiness/app routing"]
    APP -- "Yes" --> DB
    DB -- "No" --> D6["RDS query/connections/Tair"]
    DB -- "Yes" --> DONE
```

### 26.3. Khi Traditional VPC connectivity test thất bại

1. Đối chiếu **VPC Access Name, VPC ID, ECS/internal CLB resource ID/private IP và port**.
2. Kiểm API Gateway instance version có hỗ trợ connectivity test: docs nêu **3.5.3.791+**.
3. Theo docs VPC connectivity (18/06/2026), test có thể fail nếu instance đang có **access control policy** gây cản trở; đánh giá trong lab, **không gỡ policy production tùy tiện**.
4. Kiểm SG/CLB ACL đang allow **gateway egress IPs** từ đúng instance/region.
5. Kiểm internal CLB listener và ECS health.
6. Nếu connect OK mà request vẫn fail, chuyển kiểm **Host/path/auth/TLS/backend code**.

### 26.4. Khi Cloud-native route 503

1. Mở **SLS access log** để xem `response_flags`, `upstream_host` và upstream cluster.
2. Với `UH`: kiểm backend **healthy endpoints** ở Service; ACK selector, readiness, Pod count.
3. Với `UF/URX`: kiểm backend SG, Pod IP/port, route/TLS; docs FAQ nêu SG thường là nguyên nhân.
4. Với `NC`: kiểm service còn tồn tại, **port đã chọn cố định** không đổi sau service update.
5. Với `UC`: so sánh backend idle timeout với `UpstreamIdleTimeout`; app có thể đóng pooled connections trước gateway.
6. Nếu backend tự trả 503, kiểm Spring Boot/RDS/RabbitMQ/other dependencies, không chỉ gateway nodes.

### 26.5. Khi 504 tăng sau giờ cao điểm

1. Kiểm route timeout thực (kể cả default/0), retries và số upstream attempts.
2. Đo p99 ở gateway và Spring Boot, pool concurrency, thread starvation.
3. Xem RDS CPU/slow queries, connections, Tair latency, outbound HTTP calls.
4. Phân biệt connection timeout ở VPC với backend processing timeout qua traces.
5. Nếu tăng timeout chỉ làm nhiều connections tồn lâu hơn mà không giải quyết DB bottleneck, tối ưu query/scale workload trước.
6. Không bật infinite retries/zero timeout cho API checkout.

### 26.6. Khi auth lỗi sau release

1. Xác định JWT issuer, audience, signing key/JWKS, clock skew.
2. Phân biệt **global authentication** với **consumer auth+authorization**.
3. Kiểm token có được gateway passthrough hay backend đang cần principal claims khác.
4. Test negative cases: token thiếu, token hết hạn, sai tenant, caller khác scope.
5. Không vô hiệu hóa auth global toàn gateway để khắc phục một API route bị 403; rollback chính sách/version hẹp.

### 26.7. Khi backend bất ngờ có public exposure

Đó là **security incident** khi private-only design bị phá:

- Kiểm EIP/public SLB/listeners và SG/routing đã thay đổi.
- Thu hẹp ingress ngay theo runbook được duyệt, không chỉ đổi hostname.
- Xem access logs/ActionTrail để xác định thời điểm exposure và traffic.
- Xác định có đường bypass JWT/WAF/rate-limit từ client trực tiếp hay không.
- Sửa IaC/policy guardrails và test lại từ **ngoài VPC** để xác nhận private endpoint không truy cập được.

## 27. Bài thực hành: kết nối API Gateway với backend trong VPC

### 27.1. Mục tiêu và giới hạn

Tạo một **Spring Boot test endpoint** trên private ECS hoặc ACK. Dùng **một trong hai hướng**:

- **Track A – Traditional:** API Gateway → VPC Authorization → internal CLB → ECS.
- **Track B – Cloud-native:** Gateway gắn VPC → ACK Service Source → Service → HTTP Route → Pods.

Học viên có thể hoàn thành **một track triển khai thật** và mô tả/so sánh track còn lại. Không cần mua cả hai loại gateway nếu chi phí không cho phép. Chỉ thao tác trong **tài khoản/VPC sandbox đã được cấp quyền**, tránh gateway hoặc database production.

### 27.2. Điều kiện trước

| Resource | Yêu cầu | Guardrail |
|---|---|---|
Alibaba account/region | Dịch vụ gateway + ECS/ACK hỗ trợ trong region | Budget/tags/test resource group |
VPC/vSwitch | CIDR không xung đột, có tối thiểu một subnet backend | Không động SG production |
Backend | Spring Boot private port 8080, health endpoint | Không có public EIP |
Track A | Internal CLB listener 80 → 2 ECS:8080 | Chỉ CLB internal |
Track B | ACK namespace, Deployment, ClusterIP Service | Pod/Node SG allow gateway source |
API auth | JWT test hoặc AppCode theo sản phẩm | Không dùng secret thật trong tài liệu |
TLS | Domain/certificate test hoặc Console Debug | Không tắt validation |
Observability | Gateway access logs, backend logs, request ID | Mask PII/tokens |
Cleanup | Checklist và owner | Không xóa service-linked role đang dùng chung |

### 27.3. Fixture endpoint và kiểm nội bộ

Backend có endpoint `GET /internal/orders/1001` trả JSON:

```json
{
  "orderId": 1001,
  "status": "TEST_ONLY",
  "requestId": "lab-req-1001",
  "source": "spring-boot-vpc-backend"
}
```

Trước khi cấu hình gateway, kiểm từ một ECS **được phép trong VPC** thấy endpoint và health check. **Bài lab không cần kết nối RDS thật** cho positive routing; mô phỏng JSON để tránh tạo tải và rủi ro dữ liệu.

### 27.4. Track A – Traditional VPC Authorization

1. Tạo **hai ECS private** chạy demo Spring Boot port 8080.
2. Tạo **internal CLB** listener 80, backend targets ECS:8080, health pass.
3. Trong Traditional API Gateway, tạo VPC Access Authorization theo VPC/CLB ID/port 80.
4. Kiểm CLB ACL/ECS SG allow gateway egress source/port đúng, **không** open 0.0.0.0/0.
5. Chạy VPC **Test Connectivity**; nếu không được hỗ trợ do version, ghi giới hạn và debug theo tài liệu, không bỏ qua kiểm.
6. Tạo API group, API `GET /v1/orders/{id}`, backend `HTTP-VPC` và map `/internal/orders/{id}`.
7. Cấu hình caller auth phù hợp, deploy vào test stage.
8. Gửi request qua gateway debug/domain, lưu request ID, status, latency.
9. Tạm dừng một ECS trong sandbox; CLB phải còn route đến node khỏe.
10. Test wrong port hoặc wrong VPC access name trong sandbox để thấy lỗi, sau đó rollback.

**Kỳ vọng:** public client không gọi được private ECS IP trực tiếp; gateway gọi được backend qua private CLB, và khi một ECS lỗi vẫn còn endpoint khỏe.

### 27.5. Track B – Cloud-native Gateway tới ACK

1. Tạo/chuẩn bị ACK test cluster đúng VPC/region và namespace `commerce-test`.
2. Deploy `orders` 2 replicas và ClusterIP Service port 8080, readiness probe.
3. Tạo Cloud-native API Gateway instance trong **cùng VPC/region**, chọn network type thích hợp và nhiều nodes nếu cần SLA.
4. Phê duyệt service-linked role `AliyunServiceRoleForNativeApiGw`.
5. Trong **Service → Source**, add ACK cluster. Kiểm source status.
6. Tạo Service liên kết Kubernetes Service `orders` và port 8080.
7. Tạo HTTP API và route `GET /v1/orders/{id}` → backend Service, rewrite đúng internal path.
8. Kiểm node SG/Pod network cho gateway tới **Pod IP:8080**.
9. Cấu hình JWT hoặc consumer auth; nếu dùng consumer auth, bind quyền consumer vào API.
10. Debug route, gửi request qua gateway domain và xem SLS/ARMS/backend logs.
11. Scale Deployment từ 2 lên 3 rồi về 2, quan sát discovery/healthy endpoints.
12. Canary route v2 giả lập 5% traffic, đo p95/5xx và rollback ngay nếu vượt SLO.

**Kỳ vọng:** không cần public IP cho Pod hoặc public LoadBalancer Service, gateway service discovery cập nhật endpoints và route bảo mật đúng scope.

### 27.6. Test cases bắt buộc

| ID | Test | Kỳ vọng |
|---|---|---|
T01 | Private backend curl từ ECS trong VPC được phép | 200 / health correct |
T02 | Public client gọi **private IP backend** trực tiếp | Không kết nối được |
T03 | Public/private gateway gọi đúng path với auth | 200 và đúng JSON |
T04 | Client bỏ JWT/AppCode theo auth đang bật | 401/403, backend không nhận request |
T05 | Caller token sai tenant hoặc scope | 403/404 theo policy, không lộ dữ liệu |
T06 | Wrong route Host | Gateway 404/route miss, không rơi nhầm API |
T07 | Wrong backend port/deny SG sandbox | Gateway connection fail, log upstream flag |
T08 | Wrong upstream path/Host | 404/vhost mismatch dù connectivity pass |
T09 | Pod/ECS backend die | Unhealthy removed, remaining backend phục vụ |
T10 | Deliberate slow backend | Bounded timeout, 504 hoặc lỗi phù hợp |
T11 | POST commit then timeout | Idempotency key ngăn duplicate khi retry |
T12 | Canary 5% v2 | Route weights/metrics rõ, rollback được |
T13 | CORS preflight browser | Allowed origin pass, disallowed origin denied |
T14 | TLS certificate wrong hostname | Fail rõ, không bỏ certificate validation |
T15 | SLS logs và traces | Client request ID khớp gateway/upstream |
T16 | Cost cleanup | Không còn gateway/CLB/ECS test tính phí ngoài window |

Negative tests chỉ chạy trên **resource sandbox cô lập**, không cố gây 504 hoặc block SG của production workloads.

### 27.7. Mẫu báo cáo thực hành

```text
Project / Owner:
Region / VPC ID / vSwitch:
Gateway product type and edition:
Gateway instance ID + network type:
Client-facing domain and TLS:
Backend type (ECS/internal CLB/ACK Service):
Backend private IP/port or Service discovery:
Security group/CLB ACL scoped rules:
Traditional VPC Authorization name (if relevant):
Cloud-native Service Source/Service/Route IDs (if relevant):
Frontend Host/path/method:
Backend path/host/port:
Authentication and negative tests:
Connectivity test / Service health evidence:
HTTP status, total p95/p99, upstream p95/p99:
Request ID/tracing evidence:
Retry policy and POST idempotency:
Health/failover and canary rollback:
Budget/cost summary:
Cleanup confirmation and role/secret treatment:
```

### 27.8. Tiêu chí chấm

Lab đạt khi học viên:

1. Vẽ đúng **hai hướng client → gateway và gateway → VPC backend**.
2. Chọn đúng resource model theo **Traditional vs Cloud-native**.
3. Chứng minh backend **không public exposure** và gateway route qua private path.
4. Cấu hình **đúng Host/path/port/TLS/auth**; xử lý 401/403/404/502/503/504 có bằng chứng.
5. Chứng minh HA/health check, retry/idempotency và logs/traces.
6. Lập **rollback, resource cleanup, least privilege và cost model**.

Chỉ có screenshot API trả 200 qua gateway nhưng ECS cũng mở public IP hoặc chưa test auth/SG **chưa đạt yêu cầu kiến trúc private backend**.

## 28. Những nhầm lẫn phổ biến

| Nhận định sai | Cách hiểu đúng |
|---|---|
“API Gateway nằm ngoài VPC thì không thể truy cập backend private.” | Traditional có **VPC Access Authorization**, Cloud-native gắn VPC; tùy product integration. |
“Backend trong VPC tức mọi API clients bắt buộc ở VPC.” | Ingress có thể public HTTPS, backend vẫn private. |
“Bật private ingress thì tự cho gateway gọi mọi ECS trong VPC.” | Client-facing private access và backend reachability là hai chiều khác nhau. |
“Traditional và Cloud-native đều có menu VPC Authorization.” | Traditional conventional dùng VPC Authorization; Cloud-native dùng Service/Service Source/Route. |
“VPC integrated dedicated là tên khác của Cloud-native API Gateway.” | Là hai product/resource models khác nhau. |
“Traditional VPC Authorization cho phép toàn bộ VPC mọi port.” | Authorize **resource + port** cụ thể; SG/ACL vẫn cần cấu hình. |
“Authorize CLB listener 80 tự dùng được port 443.” | Port scope độc lập, cần chỉnh authorization/listener. |
“Traditional VPC backend trực tiếp hỗ trợ mọi loại SLB.” | Docs Traditional VPC Authorization chỉ nêu **ECS và internal CLB** cho cơ chế đó. |
“Dùng public CLB vẫn là VPC-type private backend.” | Traditional chỉ hỗ trợ **internal CLB** ở VPC access dạng này. |
“Trỏ trực tiếp ECS là đủ HA.” | ECS đơn lẻ là SPOF; internal CLB + replicas giúp health/failover. |
“Cloud-native luôn cần internal CLB giữa gateway và ACK.” | Gateway có thể trực tiếp tới **Pod IP** nhờ ACK discovery. |
“ACK ClusterIP Service tồn tại là gateway chắc chắn truy cập được.” | Còn Service Source, Pod/Node SG, NetworkPolicy, ready endpoints và port. |
“Cloud-native có thể attach ACK từ mọi VPC bất kỳ chỉ bằng CEN.” | Service Source integration có cùng VPC/region constraints; networking và support là hai lớp. |
“Fixed ECS/Pod IP luôn được tự discovery cập nhật.” | Fixed endpoint thường **không** tự cập nhật khi IP thay; dùng ACK/Nacos/DNS phù hợp. |
“Gateway trong VPC mặc định miễn phí mọi request.” | Có thể còn instance và **data processing fees** cả private traffic. |
“Private VPC đồng nghĩa TLS không cần.” | VPC là network isolation, không tự mã hóa end-to-end. |
“TLS public certificate cũng bảo vệ chặng gateway → backend.” | Backend HTTPS/mTLS cần cấu hình riêng và xác minh Host/SNI/cert. |
“Đổi `Host` header là tạo được DNS record.” | Host chỉ là HTTP routing header; DNS/cert là cấu hình khác. |
“Client-controlled `X-Forwarded-For` luôn là IP thật.” | Chỉ trust proxy chain đã biết, không tin spoofed headers. |
“Gateway JWT hợp lệ thì user có quyền xem mọi order.” | Backend vẫn phải kiểm **BOLA/IDOR**, object ownership/tenant. |
“RAM role tạo gateway đồng nghĩa có quyền gọi business API.” | Cloud control-plane IAM khác client authentication. |
“Consumer Authentication bật là API dùng được ngay.” | Phải **bind consumer authorization** theo Cloud-native docs. |
“CORS bảo vệ API khỏi curl/server-side callers.” | CORS là browser policy, không thay auth/ACL. |
“API debug 200 chứng minh backend chỉ private.” | Phải test direct public access negative và kiểm EIP/SG. |
“VPC Test Connectivity PASS đảm bảo ứng dụng trả đúng JSON.” | Chỉ kiểm network reachability, còn Host/path/auth/schema/DB. |
“Một 404 luôn có nghĩa gateway chưa tìm được route.” | Có thể route match nhưng Spring Boot controller trả 404 sau rewrite. |
“Mọi 5xx đều do lỗi gateway.” | Backend có thể trả 502/503; đọc `response_flags`/`upstream_host`. |
“503 là backend đã trả HTTP 503.” | `UH/UF/NC/UC` có thể do route/health/network. |
“Tắt SG là cách xử lý 502 nhanh và an toàn.” | Mở lỗ hổng; phải sửa đúng source CIDR/port. |
“Gateway 504 chỉ cần tăng timeout là ổn.” | Có thể DB pool bão hòa; tăng timeout làm request tích tụ hơn. |
“Đặt timeout=0 nghĩa disable timeout để nhanh hơn.” | Có chế độ chờ vô hạn; cần bounded deadlines. |
“Đã disable retry policy nghĩa chắc chắn không retry.” | Cloud-native có **default retries** ở một số route/policy; kiểm effective config. |
“Tự retry POST là an toàn nếu response 504.” | Backend có thể đã commit; cần idempotency/outcome verification. |
“Tăng QPS capacity gateway chữa được RDS hết connections.” | Backend/RDS vẫn là bottleneck; đo per-hop. |
“Gateway Healthy nghĩa backend business healthy.” | Health check có thể chưa bao gồm RDS readiness/business paths. |
“Một Pod Running nghĩa Service có healthy endpoints.” | Readiness/selector/Pod network vẫn có thể sai. |
“Canary 5% tự bảo đảm không nhân đôi writes.” | Cần data schema compatibility, idempotency và routing strategy. |
“Hai vSwitch AZ đồng nghĩa disaster recovery toàn region.” | Multi-AZ tăng HA, chưa phải cross-region DR. |
“SLS log shipping từ gateway là hoàn toàn miễn phí.” | SLS charge ingest/storage/index, dù gateway log forwarding riêng có thể không tính phí. |
“Ghi full JWT vào log giúp debug nhanh hơn.” | Có nguy cơ lộ credential/PII; dùng request ID và masked claims. |
“Private DNS name hoạt động từ laptop nên chắc hoạt động từ gateway.” | DNS resolver/split horizon và network context có thể khác. |
“Thấy `api.example.com` là hostname test có thể gọi thật.” | Tên miền ví dụ; phải dùng domain/debug endpoint đã cấu hình thật. |
“Backend RDS nên đưa trực tiếp ra API Gateway như database proxy.” | Gateway gọi **HTTP service**, backend tự kết nối RDS private/kiểm quyền. |
“Xóa service-linked role sau lab luôn an toàn.” | Role có thể đang phục vụ các gateway tích hợp khác trong account. |
“Đổi API route trong production không cần rollback vì chỉ là network.” | Route/auth thay đổi có blast radius rộng; phải review/canary/rollback. |

## 29. Câu hỏi ôn tập

1. Phân biệt **client → API Gateway** và **API Gateway → VPC backend** về endpoint, port, auth và TLS.
2. Vì sao có thể công khai API HTTPS trong khi ECS backend không có EIP?
3. Traditional API Gateway hỗ trợ kiểu VPC backend nào trong **VPC Access Authorization**?
4. Vì sao Traditional VPC Access chỉ authorize resource/port cụ thể, không cấp quyền toàn VPC?
5. Nêu flow **VPC Authorization → API Group → API HTTP-VPC → Debug**.
6. Vì sao Traditional chỉ dùng **internal CLB** cho VPC-type CLB backend theo tài liệu?
7. So sánh direct ECS access với internal CLB trước hai ECS về HA/health checks.
8. Traditional VPC-integrated dedicated khác conventional dedicated ở source egress IP và per-resource authorization thế nào?
9. Khi nào conventional dedicated phù hợp hơn VPC-integrated nếu có nhiều VPC?
10. Vì sao VPC-integrated dedicated không phù hợp mọi DataWorks Data Service integration?
11. Cloud-native API Gateway yêu cầu VPC/region của backend theo docs ra sao?
12. Service Source, Service, Route và HTTP/REST API trong Cloud-native có vai trò khác nhau thế nào?
13. ACK/Nacos service sources khác fixed IP/DNS service ở discovery và update behavior?
14. Vì sao gateway trực tiếp gọi Pod IP nhưng ClusterIP Service vẫn không đủ nếu security group chặn?
15. Liệt kê điều kiện của **Cloud-native → ACK Service → Pod 8080**.
16. Khi nào cần thêm ALB/NLB vào kiến trúc Cloud-native và khi nào không?
17. Tại sao cố nhập một public CLB vào Traditional VPC authorization là sai?
18. Backend 8080 nhưng gateway authorize port 80: cần mapping listener thế nào?
19. Phân biệt Host header, DNS record và TLS SNI.
20. Một backend certificate chỉ hợp lệ với `orders.internal.example.com`, gateway gọi private IP thì cần cấu hình gì?
21. API client-facing TLS ở gateway có tự bảo đảm TLS đến backend không?
22. Chọn network types Internet, Private, Public+Private của Cloud-native theo mục tiêu nào?
23. Vì sao RAM policy, consumer authentication và backend authorization phải tách riêng?
24. AppCode ở Traditional có phải thay thế đầy đủ JWT/OIDC user identity trong mọi tình huống không?
25. Sau khi bật Cloud-native consumer authentication, còn thao tác nào để client gọi API được?
26. Vì sao CORS không thể thay JWT/API key?
27. Nếu người dùng A gọi `/orders/{id}` của B bằng JWT hợp lệ, backend phải làm gì?
28. Vì sao gateway cần overwrite hoặc validate `X-Forwarded-For` đến từ untrusted client?
29. Viết một route map frontend `/v1/orders/{id}` sang backend `/internal/orders/{id}`.
30. Trong Traditional Swagger backend `HTTP-VPC`, thuộc tính `vpcAccessName` có ý nghĩa gì?
31. Traditional VPC Connectivity Test xác minh điều gì và **không** xác minh điều gì?
32. Nếu 401 ngay gateway, tại sao không nên kiểm SG đầu tiên?
33. Phân biệt gateway-level 404 và backend-level 404 bằng logs/traces.
34. Nếu Cloud-native logs có `response_flags=UH`, hãy nêu ba nguyên nhân.
35. Nếu có `UF` hoặc `URX`, phải kiểm những gì ở mạng VPC và Pod port?
36. Nếu `UC` xuất hiện sau deploy, kiểm idle timeout và connection keep-alive ra sao?
37. Nếu `UPE` xuất hiện với HTTP 502, kiểm protocol/header lỗi nào trước?
38. Vì sao gateway route timeout 4 giây và backend RDS query 10 giây có thể làm API quá tải?
39. Trong Cloud-native Retry Policy, disable policy có mặc định chắc chắn là zero retry không?
40. Tình huống POST order commit rồi 504: idempotency key giải quyết bằng transaction/unique constraint thế nào?
41. Khi nào cần bật circuit breaker/rate limit tại gateway và khi nào app vẫn cần bulkhead?
42. Hãy ước lượng request concurrency cho 2.000 QPS với mean response time 200 ms.
43. Vì sao một gateway nhiều node vẫn có thể gặp lỗi nếu backend RDS max connections?
44. Đối với ACK rollout, readiness/endpoints/Pod termination cần phối hợp thế nào?
45. Canary v2 5% ảnh hưởng route weights và downstream business consistency thế nào?
46. Vì sao Cloud-native **Private Network** có thể không tính public traffic fee mà vẫn có gateway data processing fee?
47. Hãy dự toán payload volume cho 1.000 requests/s, request 1 KiB, response 4 KiB trong 30 ngày.
48. SLS log shipping Cloud-native có những thành phần chi phí/riêng tư nào?
49. Multi-VPC/private hybrid connectivity khác với Cloud-native ACK service-source feature support ở đâu?
50. Nếu backend private ECS bị lộ public EIP, hậu quả gì với mô hình chỉ xác thực tại gateway?
51. Hãy thiết kế positive/negative auth tests cho JWT và consumer authorization.
52. Vì sao read-only `/actuator/health/readiness` vẫn phải giới hạn exposure?
53. Khi health check TCP pass nhưng 503 tăng, check gì ở app và database?
54. Hãy lập runbook 503 `NC` sau khi Kubernetes Service thay port.
55. Những chỉ số nào cần quan sát để biết tăng timeout có thực sự giúp giải quyết 504 không?
56. Cho biết route test public domain và direct private backend test trả kết quả khác nhau nói lên điều gì.
57. Làm sao xác minh backend không expose public mà không phá SG production?
58. Tại sao phải ghi service-linked role/vSwitch IDs và backend port vào báo cáo lab?
59. Khi cần rollback auth/route change đang gây 403 diện rộng, nên rollback phạm vi nào?
60. Viết một checklist go/no-go đưa API qua gateway lên production với connectivity, TLS, JWT, quota, RDS capacity, observability và billing.

## 30. Tài liệu tham khảo chính thức

Các trang dưới đây được đối chiếu theo **Alibaba Cloud Documentation Center** trong **tháng 11/2026**, ưu tiên nội dung Traditional/Cloud-native cập nhật năm 2026. Những trang nằm trong nhánh **traditional-api-gateway** không được suy thành capability của **cloud-native-api-gateway** nếu không có xác nhận trong trang tương ứng.

### Traditional API Gateway và private VPC backend

- [Traditional — Use a resource in a VPC as the backend service of an API](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/use-a-resource-in-a-vpc-as-the-backend-service-of-an-api-operation)
- [Traditional — VPC authorization connectivity test](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/test-the-network-connectivity-of-a-vpc-access-authorization)
- [Traditional — Create an API with a VPC backend](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/getting-started/create-an-api-operation-with-a-resource-in-a-vpc-as-the-backend-service)
- [Traditional — Access API Gateway from a VPC](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/access-api-gateway-over-a-vpc)
- [Traditional — VPC-based API calls](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/call-apis-over-private-networks/)
- [Traditional — VPC-integrated dedicated instance](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/product-overview/vpc-integrated-exclusive-instance)
- [Traditional — Swagger import extension with HTTP-VPC backend](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/import-api-gateway-extensions-based-on-swagger)
- [Traditional — TCP connection/read/write timeout configuration](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/tcp-connection-timeout-configuration)
- [Traditional — Billing overview](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/product-overview/billing-overview)
- [Traditional — Dedicated instance specifications/billing](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/product-overview/dedicated-instance)

### Cloud-native API Gateway: instance, service discovery và route

- [Cloud-native — Create a gateway instance (VPC/vSwitch, network type)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-gateway)
- [Cloud-native — Expose an ACK application through an HTTP API](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/getting-started/configure-gateway-routing-to-implement-microservices-to-provide-external-services)
- [Cloud-native — Manage service sources (ACK, MSE Nacos)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-service-source)
- [Cloud-native — Services, endpoints and health checks](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/service/)
- [Cloud-native — Create routing rules](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-route-1)
- [Cloud-native — Manage operations and backend services](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/interface-management)
- [Cloud-native — REST API creation and consumer authentication](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-an-api-and-add-an-operation)
- [Cloud-native — Service-linked roles](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/security-and-compliance/service-linked-role)
- [Cloud-native — FAQ: 401/403/413/429/502/503 and ACK Pod access](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/support/faq)

### Cloud-native: security, resilience, observability và cost

- [Cloud-native — Configure JWT authentication](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-jwt-authentication)
- [Cloud-native — Configure consumer authentication and authorization](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-consumer-authentication)
- [Cloud-native — Configure route authentication](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-an-authentication-policy-2)
- [Cloud-native — CORS policy](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-a-cross-domain-resource-sharing-policy)
- [Cloud-native — Timeout policy](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-timeout-policy)
- [Cloud-native — Retry policy](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-retry-policy)
- [Cloud-native — Observation and analysis](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/observation-analysis/)
- [Cloud-native — SLS access log delivery](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-gateway-log-delivery)
- [Cloud-native — Billing overview (instance, data processing, Internet)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/product-overview/billing-overview)

### Liên quan đến VPC, backend và bảo mật ứng dụng

- [Alibaba Cloud — Virtual Private Cloud documentation](https://www.alibabacloud.com/help/en/vpc/)
- [Alibaba Cloud — Elastic Compute Service documentation](https://www.alibabacloud.com/help/en/ecs/)
- [Alibaba Cloud — Container Service for Kubernetes documentation](https://www.alibabacloud.com/help/en/ack/)
- [Spring Boot — Web and servlet application reference](https://docs.spring.io/spring-boot/reference/web/servlet.html)
- [Spring Boot — Actuator endpoints and health probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [OWASP API Security Top 10](https://owasp.org/API-Security/)

**Ngày đối chiếu:** 29/11/2026. Các mốc quan trọng: Traditional VPC backend **08/06/2026**, VPC Authorization Connectivity Test **18/06/2026**, Traditional VPC-integrated dedicated **25/08/2026**; Cloud-native Gateway create **25/08/2026**, Cloud-native ACK tutorial **26/08/2026**, service source docs **21/09/2026**, timeout **23/06/2026**, retry **26/08/2026**, SLS access log **21/09/2026** và billing **18/06/2026**. Luôn xem lại release notes, VPC/region support, service-source quotas, Network Type, certificate/role capabilities và phí tại trang mua instance trước production.

**Kết luận:** Để kết nối API Gateway với backend trong VPC an toàn, phải làm đúng **cả hai nửa đường đi**: client tới gateway qua domain/auth/TLS phù hợp, và gateway tới **private ECS/internal CLB hoặc ACK/Nacos/fixed endpoints** qua integration được hỗ trợ. Với **Traditional API Gateway**, trọng tâm là **VPC Access Authorization theo resource + port** hoặc **VPC-integrated dedicated**; với **Cloud-native**, trọng tâm là **gateway instance cùng VPC, Service Source, Service và Route**. Kết nối thành công không chỉ là status 200: cần kiểm **SG/ACL/Host/SNI/TLS, object-level authorization, retries/idempotency, health/failover, per-hop tracing, timeout, QPS và chi phí** trước khi khai thác production.
