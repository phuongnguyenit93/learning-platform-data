# EDAS và lựa chọn nền tảng quản lý ứng dụng doanh nghiệp trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu

Một doanh nghiệp thương mại điện tử có các dịch vụ **shop-api**, **order-service**, **inventory-service**, **payment-adapter** và worker xử lý dữ liệu. Những dịch vụ này có thể được viết bằng **Spring Boot, Spring Cloud, Apache Dubbo**, được đóng gói thành **JAR/WAR** hoặc container image, chạy trên **ECS** hoặc **ACK**. Khi số dịch vụ tăng, nhóm phát triển phải giải quyết nhiều vấn đề ngoài việc viết code: triển khai bản mới, cấu hình môi trường, tìm service, cân bằng lưu lượng, kiểm soát lỗi dây chuyền, quan sát tracing, phân quyền và rollback.

**Enterprise Distributed Application Service (EDAS)** là nền tảng **Platform as a Service (PaaS)** giúp quản lý vòng đời và quản trị microservices trên hạ tầng Alibaba Cloud. EDAS có thể hỗ trợ vận hành một danh mục ứng dụng doanh nghiệp, nhưng **không phải một loại máy chủ hay runtime serverless thay thế mọi sản phẩm compute**.

Bài **“EDAS và lựa chọn nền tảng quản lý ứng dụng doanh nghiệp”** thuộc chương **Serverless và nền tảng ứng dụng**, trong mô-đun **CLOUD_PROVIDERS_ALIBABA**. Mục tiêu là áp dụng kiến thức của mô-đun về tài khoản, RAM, VPC, ECS, OSS, RDS, container, serverless, xử lý sự kiện, monitoring và chi phí để ra quyết định kiến trúc có cơ sở.

Sau bài học, người học có thể:

1. Giải thích vị trí của **EDAS** trong hệ sinh thái Alibaba Cloud và phân biệt **PaaS quản lý ứng dụng** với **IaaS/Kubernetes/serverless compute**.
2. So sánh **EDAS trên ECS**, **EDAS trên ACK**, **Serverless App Engine (SAE)**, **ACK dùng trực tiếp**, **ECS tự vận hành**, **Function Compute** và vai trò **Microservices Engine (MSE)**.
3. Chọn môi trường phù hợp cho **Spring Cloud, Dubbo, HSF** và ứng dụng đa ngôn ngữ, dựa trên nhu cầu thực.
4. Thiết kế kiến trúc gồm **microservice namespace, runtime cluster, RAM roles, VPC, RDS, OSS, ACR, ARMS/SLS**.
5. Mô tả quy trình triển khai JAR/WAR hoặc image, phát hành canary, rollback, mở rộng instances và giám sát dịch vụ.
6. Hiểu nguyên tắc tính phí EDAS **theo số application instances** bên cạnh chi phí ECS/ACK/cloud resources.
7. Nhận biết rủi ro cấu hình tập trung, đặc biệt là **ACM cũ đã ngừng hoạt động và cần chuyển sang MSE Nacos**.
8. Lập bảng lựa chọn nền tảng cho tình huống doanh nghiệp, có tiêu chí SLO, security, khả năng vận hành, lock-in và tổng chi phí.
9. Thực hành một luồng thử nghiệm có giám sát, rollback và dọn tài nguyên, không làm thay đổi hệ thống production.

## 2. EDAS là gì và giải quyết vấn đề nào?

EDAS cung cấp một mặt phẳng quản lý ứng dụng gồm **deploy, configure, scale, traffic governance, service governance, logs, metrics, release history và troubleshooting**. Ứng dụng vẫn chạy trên tài nguyên compute được cấp bởi ECS hoặc Kubernetes/ACK trong mô hình tương ứng.

~~~mermaid
flowchart TB
    TEAM["Developer / DevOps / Platform team"] --> EDAS["EDAS application management PaaS"]
    EDAS --> RELEASE["Deploy, canary, rollback, scale"]
    EDAS --> GOV["Service governance\nrouting, throttling, graceful shutdown"]
    EDAS --> OBS["Application view, ARMS / SLS / events"]
    RELEASE --> ECS["ECS cluster: JAR/WAR\nJava services"]
    RELEASE --> ACK["ACK cluster: JAR/WAR/image\nJava + polyglot"]
    ECS --> DB["RDS / Redis / OSS"]
    ACK --> DB
    GOV --> REG["Service registry / MSE Nacos\nkhi được cấu hình"]
~~~

EDAS giúp tránh việc mỗi nhóm tự tạo một bộ scripts rời rạc để SSH vào VM, copy JAR, restart ứng dụng, kiểm tra lỗi hoặc sửa từng Kubernetes Deployment. Tính năng quản trị microservices giúp tìm service, triển khai từng nhóm instance, kiểm soát lưu lượng và xử lý suy giảm có điều kiện.

### 2.1. EDAS không thay thế những thành phần nào?

| Thành phần | EDAS hỗ trợ ở mức nào? | Vẫn cần người dùng quyết định |
|---|---|---|
| ECS VM / ACK cluster | Chọn, import và quản lý ứng dụng chạy trên đó | Kích cỡ compute, region/zone, node lifecycle, chi phí hạ tầng |
| VPC/vSwitch/Security Group | Tích hợp với network tài nguyên | CIDR, route, inbound/outbound access, NAT và cô lập |
| RDS/Redis/OSS | Ứng dụng gọi các dịch vụ này | Schema, credentials, backup, latency, permissions |
| ACR registry | Có thể dùng để triển khai image trên ACK | Image provenance, pull credentials, digest, scan |
| CI/CD | Có API/console/plugins/luồng tích hợp | Build/test/security gates/rollback policy |
| Service discovery và config | Cung cấp hoặc kết nối cơ chế governance | Quy hoạch namespace, registry/config service và version |
| Observability | Tích hợp ARMS, SLS, event center | SLO, tracing, log retention, alerts, phản ứng sự cố |
| Cluster security | Cung cấp mô hình quyền quản trị ứng dụng | RAM least privilege, Kubernetes RBAC, secret/key management |

**Điểm then chốt:** **EDAS không phải “serverless compute” chỉ vì nó nằm trong chương Serverless.** Nếu ứng dụng EDAS chạy trên ECS, bạn vẫn trả tiền và quản trị máy ECS; nếu ứng dụng chạy trên ACK, vẫn cần hiểu cluster, Pod và tài nguyên underlying. **SAE** mới là lựa chọn quản lý ứng dụng với runtime và autoscaling được trừu tượng hóa ở mức serverless.

### 2.2. Các năng lực chính của EDAS

- **Application lifecycle:** tạo, deploy, cập nhật, restart, scale, rollback và xóa ứng dụng.
- **Microservice governance:** service discovery, query, service authentication, traffic routing, canary/phased release, throttling, degradation, outlier ejection, graceful shutdown theo framework/tier hỗ trợ.
- **Environment isolation:** microservice namespaces tách dev, staging, production hoặc nhóm ứng dụng.
- **Operation visibility:** application overview, change records, events, logs, metrics và distributed tracing qua các tích hợp.
- **Deployment environments:** ECS cluster, ACK Kubernetes cluster, một số Kubernetes/hybrid environments được đăng ký và nhập đúng quy trình.
- **Java-centric productivity:** hỗ trợ Spring Cloud, Dubbo và High-speed Service Framework (HSF); trên ACK có thể hỗ trợ cả Node.js, Go, Python qua container/service mesh.

**Không có nghĩa mọi tính năng đều miễn phí hoặc hỗ trợ mọi framework như nhau**: một số tính năng phụ thuộc edition, Java agent/service mesh, loại cluster, version SDK, trạng thái các dịch vụ liên quan và gói ARMS/MSE được dùng.

## 3. Các khái niệm cần phân biệt trước khi lựa chọn

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Application** | Đơn vị ứng dụng được EDAS quản lý | order-service |
| **Application instance** | Bản chạy của ứng dụng | 1 ECS có ứng dụng, hoặc 1 Pod trong ACK |
| **Microservice namespace** | Phạm vi cô lập môi trường/quản lý dịch vụ trong EDAS | shop-prod, shop-staging |
| **EDAS ECS cluster** | Nhóm ECS instances phục vụ runtime EDAS | Cụm VM cho Java JAR |
| **EDAS Kubernetes cluster** | ACK/K8s cluster đã được import vào EDAS | ACK prod cluster |
| **Kubernetes namespace** | Phân vùng tài nguyên K8s | commerce-prod |
| **Service registry** | Nơi provider đăng ký endpoint và consumer tìm service | MSE Nacos, framework registry thích hợp |
| **Application configuration** | Tham số môi trường/feature flags/service dependencies | JDBC URL, timeouts, giới hạn retry |
| **Release strategy** | Cách phiên bản mới thay thế phiên bản cũ | Canary, phased, at-a-time |
| **ARMS** | Application Real-Time Monitoring Service | Traces, latency, errors, alert |
| **MSE** | Microservices Engine, Nacos và service governance components | Registry/config, API Gateway khi được chọn |
| **SAE** | Serverless App Engine, dịch vụ hosting ứng dụng không cần tự quản cluster | Spring Cloud API auto-scale |

### 3.1. Namespace EDAS khác Kubernetes namespace

Hai khái niệm tên giống nhau nhưng mục đích và API khác nhau:

- **EDAS microservice namespace** cô lập phạm vi quản trị dịch vụ và config/service discovery theo cơ chế EDAS.
- **Kubernetes namespace** phân tách các resources như Pods, Secrets, Services và ConfigMaps trong một ACK cluster.
- **ACR namespace** nhóm repositories chứa container images và có quyền truy cập riêng.

Một EDAS application có thể được gán microservice namespace **prod**, chạy trong ACK Kubernetes namespace **commerce-prod**, dùng image từ ACR namespace **shop**. **Không tự suy ra** ba namespace phải trùng tên hoặc tự tạo cho nhau quyền RAM/Kubernetes.

### 3.2. ECS EDAS và Kubernetes EDAS

Theo tài liệu sản phẩm:

- Trên **ECS cluster**, mỗi ECS instance chạy **một EDAS application instance**. Đây là cách triển khai phù hợp Java JAR/WAR và nhóm đang quen vận hành VM.
- Trên **Kubernetes cluster**, mỗi Pod là một **application instance** được EDAS quản lý; nhiều Pods có thể chạy trên một ECS node. K8s hỗ trợ deployment bằng JAR/WAR hoặc OCI image tùy runtime.
- Trên **Kubernetes**, EDAS có thể quản lý ứng dụng đa ngôn ngữ qua service mesh theo tính năng đang hỗ trợ, trong khi mô hình **ECS cluster chủ yếu cho Java microservices**.
- **Swarm cluster** của EDAS đang được loại bỏ dần và không dành cho khách hàng bắt đầu mới. Không chọn Docker Swarm trên EDAS để triển khai một sản phẩm mới.

Hệ quả: với **30 Pods EDAS chạy trên 5 ECS worker nodes**, số application instances để tính phí PaaS có thể là **30**, không phải 5. Với **30 ECS instances chạy ứng dụng EDAS**, là **30 application instances**, ngoài chi phí máy.

## 4. So sánh EDAS, SAE, ACK, ECS, Function Compute và MSE

Bảng này chọn **nền tảng quản lý/triển khai**, không phải bảng so sánh thông số phần cứng:

| Nền tảng | Nhóm workload phù hợp | Quản lý compute | Đặc điểm cần cân nhắc |
|---|---|---|---|
| **EDAS trên ECS** | Java legacy, Spring Cloud/Dubbo/HSF cần governance và release | Team vẫn quản ECS capacity | PaaS theo instance + phí VM; quen với JAR/WAR |
| **EDAS trên ACK** | Java/polyglot apps cần EDAS governance trên Kubernetes đã có | Team quản hoặc dùng managed ACK/node pools | EDAS + ACK + node/Pod costs; cần phối hợp hai control planes |
| **SAE (Serverless App Engine)** | Web/API/microservices muốn ít quản hạ tầng, autoscale nhanh | Runtime do cloud quản | Theo application instances/resources; kiểm tra edition, min replicas và feature |
| **ACK Kubernetes trực tiếp** | Team Kubernetes mạnh, Helm/GitOps/operator/network policy chuyên sâu | Team quản cluster/node pools hoặc chọn serverless compute | Linh hoạt, nhiều trách nhiệm platform |
| **ECS tự quản** | VM-based apps, OS access, middleware đặc thù | Team quản VM/OS, deploy, patch, monitor | Toàn quyền nhưng O&M nặng |
| **Function Compute** | Event-driven, request handlers, tác vụ ngắn/không thường xuyên | Cloud quản theo function | Giới hạn duration/concurrency/network; không mặc định phù hợp monolith dài hạn |
| **MSE (Microservices Engine)** | Service registry/config/governance/API gateway | Quản lý từng năng lực middleware | **Không phải hệ thống chạy toàn bộ ứng dụng** thay EDAS/SAE/ACK |
| **Serverless/container compute (ACS/ECI)** | Pod-based batch/burst, chạy Kubernetes without dedicated nodes | Cloud quản runtime Pod | Vẫn cần orchestration/traffic/application lifecycle phù hợp |

### 4.1. Chọn EDAS thay SAE khi nào?

**EDAS có lợi** khi:

- Đã đầu tư vào **Spring Cloud/Dubbo/HSF** và muốn quản trị tập trung trên **ECS/ACK/hybrid** có sẵn.
- Có tiêu chuẩn enterprise về **canary, phased release, change records, service governance** và cần dùng cùng mô hình qua nhiều cluster.
- Muốn **giữ quyền quyết định ECS/ACK runtime**, network topology, node pools, middleware và cách cấp compute.
- Đội có quy trình vận hành hạ tầng riêng và muốn **tăng tính thống nhất ở lớp application PaaS** mà không đổi hết runtime.

**SAE có lợi** khi:

- Muốn deploy **JAR/WAR/image** nhưng **không muốn trực tiếp quản lý ECS node pool hoặc Kubernetes cluster**.
- Ứng dụng stateless, cần autoscale theo CPU/QPS/latency hoặc lịch, tải biến động lớn.
- Nhóm phát triển nhỏ, chi phí platform engineering cao so với quản một ứng dụng.
- Chấp nhận các giới hạn của SAE đối với networking, runtime, instance sizing, scale policies và integrations.

**Không giả định EDAS và SAE miễn phí giống nhau**. EDAS có phí quản lý theo application instances và hạ tầng tính riêng; SAE có bảng giá theo compute/runtime/edition của SAE, không phải phí EDAS áp dụng cho một ứng dụng đang ở SAE.

### 4.2. EDAS so với tự cài MSE/Nacos trên ACK

Một kiến trúc có thể dùng **ACK + MSE Nacos + ARMS + GitOps** để đạt nhiều năng lực tương tự EDAS; nhưng platform team phải tích hợp lifecycle, RBAC, release strategy, monitoring, trace và incident workflow riêng. **EDAS** đem đến một trải nghiệm quản lý ứng dụng thống nhất, song có thể làm đội phụ thuộc thêm vào API/console/quy tắc EDAS.

Câu hỏi quyết định: chi phí license/instance EDAS có nhỏ hơn **công vận hành, rủi ro triển khai và chi phí tích hợp** của nền tảng tự xây không? Trả lời bằng các kịch bản deploy, rollback, incident và cost, không chỉ danh sách feature.

## 5. Ma trận lựa chọn nhanh theo bối cảnh doanh nghiệp

| Tình huống | Hướng nên thử nghiệm | Vì sao |
|---|---|---|
| 5 Spring Boot services chạy JAR trên ECS, cần đổi bản theo batch | **EDAS trên ECS** | Giảm SSH/script release; quản trị Java microservices |
| 60 services đã chạy ACK, team biết Kubernetes và có GitOps | **ACK trực tiếp** hoặc **EDAS trên ACK** | So năng lực governance, bảo trì và phí instance |
| 3 Spring Cloud APIs tăng tải theo giờ, không có đội vận hành K8s | **SAE** | Runtime managed và autoscaling |
| Dịch vụ HSF truyền thống cần roadmap cloud, chưa chuyển container | **EDAS trên ECS** | Hỗ trợ runtime Java tương ứng |
| 1 webhook chuyển object OSS thành thumbnail | **Function Compute** hoặc **SAE/ECI Job** | Mô hình event-driven, không cần VM 24/7 |
| Công ty cần dùng Nacos cho app trên ECS/ACK/SAE | **MSE Nacos** kết hợp runtime thích hợp | Registry/config độc lập với hosting |
| Python/Go/Node.js container có governance và service mesh | **ACK/EDAS K8s** nếu tính năng phù hợp | Phải kiểm tra mesh, admission và network |
| Monolith cần root/OS-specific daemon trên VM | **ECS tự quản** hoặc **EDAS ECS** nếu runtime tương thích | Giữ khả năng truy cập host |
| 1000 Pods batch ngắn từ queue, không cần service discovery | **ACK Jobs/ACS/ECI** hơn là EDAS theo mọi Pod | Tránh overhead quản lý ứng dụng không cần thiết |

**Lưu ý:** mọi hướng đề xuất là **điểm bắt đầu kiểm chứng**; cần xem account/region, gói sản phẩm, framework/version và chính sách bảo mật trước khi chốt.
## 6. EDAS Standard, Professional và Platinum: chọn đúng edition

Theo tài liệu EDAS cập nhật tháng 03/2026, EDAS có **Standard Edition**, **Professional Edition** và **Platinum Edition**. Không có một bản “EDAS Enterprise miễn phí tất cả chức năng” chung cho mọi khách hàng.

| Khía cạnh | Standard | Professional | Platinum |
|---|---|---|---|
| Định vị | Năng lực quản lý microservices tiêu chuẩn | Microservice traffic management/advanced operations | Năng lực Professional và hỗ trợ VIP theo gói |
| Thanh toán | **Pay-as-you-go hoặc subscription** | **Chỉ subscription** | **Chỉ subscription** |
| Framework | Hỗ trợ theo ma trận framework | Năng lực chuyên sâu hơn cho Spring Cloud/Dubbo/HSF | Theo chính sách edition/feature |
| Release/governance | Có các năng lực cơ bản theo edition | Nhiều chính sách canary, traffic và capacity tinh chỉnh | Cần kiểm tra chính xác entitlement |
| Hỗ trợ sản phẩm | Theo gói dịch vụ | Theo gói | VIP support theo điều kiện |
| Có chạy ứng dụng thay ECS/ACK? | **Không** | **Không** | **Không** |
| Cách chọn | Sandbox, ứng dụng đơn giản, giới hạn ngân sách | Production nhiều microservices cần governance mạnh | Tổ chức cần hỗ trợ/hợp đồng nâng cao |

**Không tự khẳng định một feature cụ thể chỉ có ở edition nào** nếu chưa xem bản cập nhật mục **Product series/Edtions** của EDAS. Một số chức năng được cung cấp qua **ARMS, AHAS, SchedulerX, MSE hoặc ASM** có điều kiện bật và phí riêng.

### 6.1. Phí theo application instance không phải theo application name

EDAS tính phí quản lý theo **số application instances**:

- **ECS EDAS:** một ECS instance đang chứa ứng dụng = một application instance; mô hình ECS EDAS quy định một ứng dụng trên mỗi ECS instance.
- **Kubernetes EDAS:** một Pod của ứng dụng = một application instance; nhiều Pods trên một ECS node vẫn tạo nhiều application instances.
- **Pay-as-you-go Standard:** tính theo **số instance cao nhất đang chạy trong ngày**, không cộng mỗi lần restart một instance mới.
- **Subscription:** trả trước cho hạn mức application instances; số instance vượt gói có thể phát sinh phí pay-as-you-go theo điều kiện hợp đồng.
- **Tài nguyên nền** như ECS, ACK, ALB/CLB, EIP, NAT, RDS, OSS, registry, logging và ARMS được tính **riêng**.

Một ứng dụng tên **order-service** có **10 Pod replicas** không phải là “một application được tính một phí duy nhất”. Việc HPA tăng từ 10 lên 100 Pods trong vài giờ có thể làm **đỉnh ngày** tăng lên 100 instances và ảnh hưởng PaaS bill cả ngày.

### 6.2. Ví dụ tính phí Standard Pay-as-you-go

Tài liệu tháng 03/2026 mô tả một chương trình khuyến mại: **5 application instances đầu tiên miễn phí** trong Standard pay-as-you-go, phần vượt mức này được niêm yết **0,31 USD/application instance/ngày** tại thời điểm tài liệu. **Chương trình khuyến mại, giá và điều kiện có thể thay đổi**, nên không dùng con số đó thay bảng giá lúc đặt mua.

Giả sử theo mức giá minh họa trên, một ngày có:

| Kịch bản | Đỉnh replicas/ngày | Số instances tính tiền theo khuyến mại | EDAS management phí ước tính |
|---|---:|---:|---:|
| Dev sandbox | 3 | 0 | 0 USD |
| API thường ngày | 8 | 3 | 0,93 USD/ngày |
| Flash sale | 50 | 45 | 13,95 USD/ngày |
| Flash sale chỉ 20 phút, sau giảm xuống 8 | 50 | 45 | 13,95 USD/ngày |

Đây chỉ là **ví dụ phép tính phí quản lý EDAS**, **không phải chi phí toàn hệ thống**. Nếu chạy 50 Pods trên ACK, vẫn trả phí compute và dịch vụ phụ trợ theo thực tế. Việc scale down ngay sau đỉnh tải làm giảm compute cho thời gian sau, nhưng **không đảo ngược peak application instance count đã ghi nhận cho ngày đó** trong mô hình billing này.

### 6.3. Khi Stop khác Delete

Theo hướng dẫn billing EDAS:

- Một ECS đã Stop trong ECS cluster **có thể vẫn phát sinh EDAS management fee nếu chưa hết hạn và chưa được xóa khỏi cluster**, dù compute/billing của ECS có thể áp dụng stop mode riêng.
- Ứng dụng ECS đã tạo nhưng **không có ECS instance** có thể không tạo EDAS instance fee theo điều kiện.
- Để **dừng phí PaaS pay-as-you-go cho ứng dụng**, tài liệu hướng dẫn **xóa application**; việc này khác dừng app tạm thời và phải có backup/rollback data plan.
- Xóa EDAS application không tự động xóa mọi resource phụ trợ như ALB, RDS, VPC, OSS, snapshot, log hoặc image.

**Đừng xóa ứng dụng production chỉ để thử xem hóa đơn có giảm hay không.** Cần xem lịch sử hóa đơn, instance counts, quyền rollback và ảnh hưởng dependency.

## 7. Kiến trúc tham chiếu cho doanh nghiệp dùng EDAS

Giả sử một nền tảng bán hàng có **shop-api**, **order-service**, **inventory-service** và **notification-worker**. Một phương án triển khai:

~~~mermaid
flowchart TB
    USER["Mobile/Web clients"] --> SLB["ALB / CLB / Gateway HTTPS"]
    SLB --> SHOP["shop-api\nEDAS application"]
    SHOP --> ORDER["order-service\nEDAS application"]
    SHOP --> INV["inventory-service\nEDAS application"]
    ORDER --> RDS["RDS transactions"]
    INV --> RDS
    ORDER --> MQ["Message Queue / events"]
    MQ --> WORK["notification-worker"]
    WORK --> OSS["OSS documents"]
    SHOP --> CONFIG["MSE Nacos\nregistry + config"]
    ORDER --> CONFIG
    INV --> CONFIG
    EDAS["EDAS control plane\nrelease, scale, change records"] -.-> SHOP
    EDAS -.-> ORDER
    EDAS -.-> INV
    EDAS -.-> WORK
    OBS["ARMS + SLS + CloudMonitor"] -.-> SHOP
    OBS -.-> ORDER
    OBS -.-> INV
    OBS -.-> WORK
~~~

Ở kiến trúc này:

1. **ACK/ECS là data plane** thực thi ứng dụng; EDAS quản lý lifecycle và governance.
2. **VPC** cô lập traffic nội bộ, điều phối Security Groups/route cho RDS, MSE, OSS, ACR và Load Balancer.
3. **MSE Nacos** cung cấp registry/config theo cấu hình, không phải một database cho dữ liệu giao dịch.
4. **RDS/OSS** giữ dữ liệu bền vững; ứng dụng được thiết kế stateless để tăng/giảm instances không làm mất đơn hàng.
5. **Message Queue** tách job gửi email/notification khỏi request HTTP, hỗ trợ retry và idempotency.
6. **ARMS/SLS/CloudMonitor** cung cấp tín hiệu hoạt động, nhưng đội vận hành vẫn cần đặt SLO, alert và quy trình incident.
7. **RAM/STS** quy định quyền platform, deploy, secret access và quyền của từng service tới tài nguyên cloud.

### 7.1. Tách các môi trường

~~~mermaid
flowchart LR
    DEV["Git commit + CI"] --> TEST["EDAS namespace staging\nACK staging / ECS test"]
    TEST --> QA["Integration/security/performance tests"]
    QA --> PROMO["Approve release digest/version"]
    PROMO --> PROD["EDAS namespace production\nACK prod / ECS prod"]
    PROD --> OBS["ARMS/SLS release metrics"]
    OBS -->|Regressions| ROLLBACK["Rollback known-good version"]
~~~

Tách **microservice namespaces, IAM permissions, VPC/sensitive resources** theo môi trường, không chỉ đặt nhãn “prod” trong tên app. Hạn chế cho dev credentials truy cập production RDS hoặc sửa EDAS prod app. Với ACK, còn cần phân chia **Kubernetes namespaces, ServiceAccounts và ResourceQuota**.

### 7.2. EDAS và Service Mesh/MSE khác nhau ra sao?

- **EDAS**: mặt phẳng quản trị ứng dụng, release, troubleshooting, policy ở mức microservices.
- **MSE Nacos**: service discovery và centralized configuration, có thể phục vụ ứng dụng chạy ngoài EDAS.
- **MSE Microservices Governance**: traffic/governance capabilities có thể được EDAS hoặc nền tảng khác tích hợp theo loại framework/gói.
- **ASM (Alibaba Cloud Service Mesh)**: service mesh điều khiển traffic/services trong môi trường Kubernetes theo phiên bản được hỗ trợ.
- **ARMS**: application monitoring và tracing/diagnostics; không thay cho deployment manager.

Cần phân biệt **tính năng tích hợp** với **tính năng được tính phí trong một SKU**: việc nhìn thấy menu Service Governance trong EDAS chưa đảm bảo tất cả policy/trace features đã được mua hoặc bật.

## 8. Chuẩn bị EDAS: identity, VPC, runtime và ứng dụng

### 8.1. Checklist preflight

| Nhóm | Điều cần xác nhận | Lỗi nếu thiếu |
|---|---|---|
| Account/billing | EDAS đã được activate, edition/billing/instance quota | Không tạo app hoặc vượt số instance đăng ký |
| RAM | EDAS service-linked roles, quyền import ACK/ECS, ACR/MSE nếu cần | 403 hoặc không thấy tài nguyên |
| Region | EDAS/ACK/ECS, registry và RDS đặt hợp lý | Không import được cluster, tăng network latency |
| VPC/vSwitch | CIDR, route, SG, NAT/OSS endpoint và available IPs | App không gọi RDS/Nacos/registry |
| Runtime ECS | ECS instances, EDAS Agent, OS/JDK runtime hợp lệ | Deploy JAR/WAR thất bại |
| Runtime ACK | ACK cluster đã chạy, kubeconfig/quyền platform, node pool | Pods Pending, không schedule |
| Artifact | JAR/WAR/image đúng OS/Java/framework/version | CrashLoop hoặc thiếu class/runtime |
| Service registry | MSE Nacos hoặc service discovery được chọn | Spring Cloud provider không đăng ký/consumer không thấy |
| Config/Secret | Mật khẩu DB, timeouts, environment config | App khởi động lỗi hoặc lộ secret |
| Monitoring | ARMS, SLS, events/alert policies | Không biết rollout làm tăng 5xx |
| DR/rollback | Artifact trước đó, dữ liệu backup, migration policy | Không thể trở lại phiên bản ổn định |

**Đừng cấp RAM FullAccess toàn account chỉ để deploy thành công lần đầu.** Dùng role theo chức năng, cấp quyền thử trong sandbox, sau đó thu hẹp theo resource/namespace/region thực tế.

### 8.2. Kích hoạt EDAS và phạm vi quyền

Thông thường:

1. Đăng nhập Alibaba Cloud bằng account đủ quyền và hoàn tất real-name verification nếu được yêu cầu.
2. Mở **EDAS product/buy page**, chọn edition/phương thức thanh toán.
3. Nếu đây là lần đầu, thực hiện **cloud resource access authorization** để EDAS được phép quản lý các cloud resources theo service role được cấp.
4. Tạo hoặc kiểm tra **microservice namespace** như **shop-staging**.
5. Xác minh RAM user triển khai có quyền EDAS/ACK/ACR cần thiết, không phải chủ tài khoản root.
6. Xem các dịch vụ được EDAS tích hợp **ARMS, MSE, SchedulerX** có cần activate/mua riêng không.

Không “tự chữa lỗi” bằng cách cấp credential master vào container image hoặc đặt AccessKey trong file config.

### 8.3. Cần tách ba loại credentials

| Credential | Mục đích | Ai giữ? |
|---|---|---|
| RAM user/role cho EDAS admin/CI | Gọi API deploy, quản ứng dụng | CI platform/DevOps được cấp quyền |
| Registry credentials ACR | Pull/push OCI image khi deploy ACK | CI hoặc ACK image pull identity/helper |
| Application secrets | Gọi RDS/Redis/OSS, third-party APIs | Workload identity/secret manager/runtime |

Một lần triển khai thành công **không chứng minh ứng dụng được cấp quyền RDS/OSS đúng**; ứng dụng có thể Running mà readiness fail. Ngược lại, một Pod có quyền đọc OSS đúng nhưng không kéo được image vì ACR policy/network thì không thể khởi động.

## 9. Quy hoạch framework và phiên bản trước khi triển khai

| Framework/ứng dụng | EDAS trên ECS | EDAS trên ACK | Lưu ý |
|---|---|---|---|
| **Spring Cloud** | JAR/WAR Java | JAR/WAR/image | Có thể dùng service discovery/config và microservice governance |
| **Apache Dubbo** | JAR/WAR Java | JAR/WAR/image | Cần kiểm tra registry, protocol, Dubbo/JDK compatibility |
| **HSF (Alibaba framework)** | HSF WAR/FatJar/runtime tương ứng | HSF EDAS-Container theo hỗ trợ | Ràng buộc Ali-Tomcat/Pandora/runtime; không áp canary giống Spring |
| **Spring Boot REST không dùng microservices** | JAR/WAR Java | JAR/WAR/image | Có thể không cần EDAS governance, so sánh SAE/ACK |
| **Node.js/Python/Go** | Không phải hướng ECS Java truyền thống | Container image + service mesh khi hỗ trợ | Cần xác nhận mesh/agent/limits và chi phí |
| **Batch/Job không phục vụ HTTP** | Có thể dùng ECS app runtime nhưng cần workflow | ACK Job hoặc platform phù hợp | Không nhất thiết cần EDAS cho mỗi Job Pod |

Tài liệu EDAS đưa ra ma trận version Java/Dubbo/HSF/Nacos cụ thể. Ví dụ **OpenJDK 17 với Dubbo cũ** có thể không tương thích nếu framework/agent chưa hỗ trợ. **Không chọn JDK mới nhất theo mặc định** cho hệ thống legacy; kiểm tra compatibility matrix và chạy integration test.

### 9.1. Giữ ứng dụng sẵn sàng khi container thay đổi

Trong Java/Spring Boot nên cân nhắc:

~~~properties
# Ví dụ cho Spring Boot có Actuator, không chứa secrets.
server.port=8080
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info
~~~

Phải phối hợp **graceful shutdown timeout** với lifecycle hook/termination grace trong EDAS/ACK/SLB; nếu application stop trong 30 giây nhưng load balancer cắt kết nối ngay, vẫn có request lỗi. Với Dubbo, kiểm tra thời gian deregister/retry và quy trình drain trước khi thay instance.
## 10. Triển khai EDAS trên ECS: Java JAR/WAR có quản lý vòng đời

Tình huống: doanh nghiệp đang chạy **order-service.jar** trên một nhóm ECS VM và không muốn triển khai toàn bộ Kubernetes ngay. EDAS có thể quản lý vòng đời Java service trên ECS cluster, nhưng **vẫn cần trả tiền và vận hành ECS instances** theo cấu hình đã duyệt.

### 10.1. Quy trình tổng thể

~~~mermaid
sequenceDiagram
    autonumber
    participant DEV as Developer / CI
    participant EDAS as EDAS Console/API
    participant ECS as ECS cluster
    participant REG as Service Registry
    participant ARM as ARMS / SLS
    DEV->>DEV: Build & test JAR/WAR
    DEV->>EDAS: Deploy application version
    EDAS->>ECS: Deploy package, start runtime
    ECS->>REG: Register service (theo framework)
    ECS->>ARM: Metrics, trace, application logs
    EDAS-->>DEV: Change record / deployment status
    DEV->>ECS: Smoke test qua endpoint phù hợp
~~~

### 10.2. Các bước triển khai trên Console

1. Trong **ECS Console**, tạo VM thử nghiệm đúng region/VPC/vSwitch và Security Group. Chọn OS/JDK runtime tương thích.
2. Trong **EDAS Console → Resource Management**, tạo hoặc chọn **microservice namespace** cho môi trường.
3. Tạo **ECS cluster** hoặc chọn cluster hợp lệ, nhập ECS instances thuộc quyền sở hữu phù hợp.
4. Cài/kiểm tra **EDAS Agent** và runtime theo tài liệu. Đảm bảo agent truy cập dịch vụ quản lý theo network đã cấu hình.
5. Build JAR/WAR đã qua test, gắn version truy ra commit/build ID.
6. Vào **Application Management → Applications**, tạo ứng dụng và chọn **ECS cluster**, framework/runtime (**Java, Tomcat, HSF-specific**), cluster, instances.
7. Cấp JAR/WAR hoặc package URL an toàn; cấu hình port, JVM options, env, health và release settings.
8. Deploy, theo dõi **Application Overview, Instances, Change Records và Logs**.
9. Xác minh health, service registration, kết nối RDS/OSS và load balancer.
10. Sau khi smoke test thành công mới cho traffic production; ghi release version, instance inventory và rollback target.

**Không mặc định ECS EDAS zero downtime.** Nếu chỉ có một instance, restart/update có thể gián đoạn. Cần nhiều instances, phased release, health check và connection draining để hạn chế mất request.

### 10.3. JAR, WAR và HSF runtime

- **Executable JAR:** thường cho Spring Boot embedded server hoặc Java worker.
- **WAR:** khi ứng dụng cần servlet container/Tomcat tương thích.
- **HSF:** có thể đòi **WAR/FatJar, Ali-Tomcat/Pandora hoặc EDAS-Container runtime** phù hợp.
- **JDK 17/21:** phải kiểm tra compatibility matrix của Spring Cloud/Dubbo/HSF, Java agent và container.

Không đổi tên JAR thành WAR rồi kỳ vọng ứng dụng tự chạy trong container khác. Package format, entrypoint, dependencies và runtime version là phần của thiết kế phát hành.

## 11. Triển khai EDAS trên ACK: JAR/WAR hoặc OCI image

Với **ACK cluster** đã tồn tại, EDAS quản lý Kubernetes applications và cung cấp workflow release, governance, change records và quan sát ứng dụng.

### 11.1. Mối quan hệ control plane

~~~mermaid
flowchart LR
    CI["CI build/test"] --> A["JAR/WAR or OCI image"]
    A --> EDAS["EDAS lifecycle"]
    EDAS --> ACK["ACK cluster imported to EDAS"]
    ACK --> POD1["order-service Pod A"]
    ACK --> POD2["order-service Pod B"]
    ACR["ACR private repository"] --> POD1
    ACR --> POD2
    POD1 --> RDS["RDS"]
    POD2 --> RDS
    EDAS -. "ARMS/governance components" .-> ACK
~~~

**ACK** quản Kubernetes API, namespaces, nodes, scheduling, Ingress/Services/CSI; **EDAS** quản application/release theo workflow riêng. Nếu Helm/GitOps cùng lúc trực tiếp thay Deployment do EDAS quản, có thể phát sinh **configuration drift và control-plane contention**. Phải quy định một **nguồn chuẩn** cho từng resource/field.

### 11.2. Import ACK cluster vào EDAS

1. Kiểm tra ACK Running, region, Kubernetes version, node capacity, VPC, RAM role.
2. Trong **EDAS Console → Resource Management → Container Service Kubernetes Clusters**, chọn **Synchronize** rồi **Import** cluster phù hợp.
3. Chọn **microservice namespace**, kiểm tra precheck, cấu hình service mesh nếu thực sự cần.
4. Xem danh sách components được cài, quyền và chi phí; không import shared production cluster khi chưa được duyệt.
5. Đợi cluster hiển thị Running/Imported trong EDAS.
6. Kiểm tra ACK Console và danh sách add-ons để xác nhận cluster không phát sinh lỗi.

Theo hướng dẫn nhập cluster, EDAS có thể cài **ack-ahas-sentinel-pilot, ack-arms-pilot, ack-arms-prometheus**. Phải xác minh components thực sự được cài theo phiên bản và tác động tới memory/CPU, permissions, ARMS/SLS billing. **Import cluster không phải thao tác chỉ đọc**.

### 11.3. Tạo ứng dụng Java trên ACK EDAS

1. Chọn **Application Management → Applications → Create Application**, đúng region và microservice namespace.
2. Chọn **Kubernetes Cluster** và cluster đã import; chọn Kubernetes namespace ứng dụng.
3. Chọn runtime **Java/Tomcat/EDAS-Container (HSF)** phù hợp framework/version.
4. Chọn **JAR/WAR**: upload hoặc URL package; EDAS tạo/quản runtime container theo khả năng được hỗ trợ.
5. Hoặc chọn **Container Image**: OCI image từ **ACR**, nhập đúng registry/repository/tag hoặc digest.
6. Khai báo **Pods/replicas, CPU/memory, env, ports, probes, runtime args, time zone**, volumes và scheduling khi cần.
7. Kiểm tra ACR credential, VPC network, IAM, service registry và rollout options.
8. Deploy; theo dõi Pods trong ACK và application/change records trong EDAS.
9. Smoke test tới RDS/OSS, service discovery và API frontend; ghi image digest/package version.
10. Ghi rollback target và triển khai production qua pipeline được duyệt.

Với **ACR Enterprise Edition** cần VPC access và giải pháp image pull như **aliyun-acr-credential-helper** hoặc phương án được hỗ trợ; CI push image thành công chưa chứng minh ACK có quyền pull.

### 11.4. Ví dụ Dockerfile Spring Boot

~~~dockerfile
# Kiểm tra nguồn, digest, CVE và license trước khi dùng production.
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/order-service.jar app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Nếu build Maven, artifact thường nằm ở **target/** thay vì **build/libs/**. Image phải tương thích JDK, hệ điều hành/CPU architecture, file permissions và health endpoints; **không đưa JDBC password/API keys vào Dockerfile hoặc layer**.

### 11.5. Kubernetes manifest để đọc hiểu kết quả, không quản song song

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: commerce-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      containers:
        - name: order-service
          image: registry.example.com/shop/order-service:1.4.2
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              cpu: "1"
              memory: "2Gi"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
~~~

Đây là **mẫu Kubernetes mang tính minh họa**, không phải YAML do EDAS xuất ra. Khi EDAS là đơn vị sở hữu application resources, sửa từ EDAS/API theo đúng ownership thay vì để GitOps controller và EDAS cùng ghi một Deployment.
## 12. Service governance và quản lý cấu hình tập trung

Với nhiều microservices, ứng dụng **Running** nhưng mất kết nối service discovery hoặc bị lỗi downstream vẫn có thể làm người dùng nhận 5xx. EDAS cung cấp năng lực governance theo framework/tier, song cần **ứng dụng thiết kế đúng timeout, idempotency và transaction boundaries**.

### 12.1. Registry và service discovery

- **Spring Cloud** có thể tìm provider qua registry (ví dụ MSE Nacos) thay vì hardcode IP.
- **Apache Dubbo** dùng service registry/protocol riêng; cần version và serialization tương thích.
- **HSF** có runtime/agent tích hợp riêng và điều kiện EDAS-specific; không coi HSF là một tên khác của Dubbo.
- Ứng dụng Kubernetes đa ngôn ngữ có thể sử dụng **Kubernetes Services** hoặc **service mesh** theo cấu hình.
- **MSE Nacos** là một dịch vụ registry/config trung tâm, có thể dùng cho ứng dụng chạy trên EDAS, SAE hoặc ACK ngoài EDAS.

Quy trình đặt service name nên thống nhất giữa code, registry và EDAS app name. Tách **staging/prod namespaces** hoặc registry instances, tránh việc một service staging ngẫu nhiên gọi provider production vì cùng service name.

### 12.2. Cấu hình mẫu Spring Cloud theo MSE Nacos

Ví dụ dưới chỉ thể hiện **cấu trúc** của Spring Cloud Alibaba trong một dự án tương thích. Giá trị cụ thể (bootstrap/config import, discovery namespace, config refresh) phụ thuộc version starter:

~~~yaml
spring:
  application:
    name: order-service
  cloud:
    nacos:
      discovery:
        server-addr: "mse-nacos-endpoint.example.internal:8848"
        namespace: "staging-namespace-id"
      config:
        server-addr: "mse-nacos-endpoint.example.internal:8848"
        namespace: "staging-namespace-id"
        group: "DEFAULT_GROUP"
server:
  port: 8080
~~~

**Endpoint và namespace đều là placeholder**, không phải hostname thực. Không hardcode credentials, service tokens hoặc mật khẩu trong source repo. Với Spring Boot/Spring Cloud Alibaba mới, cần kiểm tra **spring.config.import**, bootstrap compatibility và security authentication theo tài liệu phiên bản đang dùng.

**Không thêm Nacos client thứ hai** nếu ứng dụng HSF hoặc EDAS runtime đã sử dụng registry khác mà chưa có kế hoạch chuyển đổi. Registry split-brain khiến client không tìm được provider hoặc gọi sai môi trường.

### 12.3. ACM cũ đã ngừng hoạt động

Tài liệu EDAS về Application Configuration Management (ACM) nêu **ACM đã offline** và khuyến nghị **di chuyển sang MSE Nacos**. Với hệ thống tồn tại từ lâu:

1. Kiểm kê **Data ID, Group, namespace, config versions, refresh behavior, ACL**.
2. Xác định service nào dùng ACM endpoints/libraries cũ, service nào đã dùng MSE Nacos.
3. Migrate config tới MSE instance đúng region/VPC, lập quyền và chính sách bảo vệ secrets.
4. Deploy canary vài service, kiểm tra **service discovery, config load, hot reload và restart-required settings**.
5. Ghi rollback plan cho config, không chỉ rollback JAR/image.
6. Sau khi tất cả consumers đổi sang nguồn mới, mới decommission kết nối cũ và cập nhật tài liệu.

Đừng xây bài lab mới dựa trên khả năng tạo ACM cũ. Nacos cũng **không phải secret store mặc định an toàn cho tất cả passwords**; dữ liệu nhạy cảm cần secret manager/KMS, quyền riêng và logging redaction.

### 12.4. Chặn lỗi dây chuyền bằng governance

| Cơ chế | Giảm rủi ro | Điều kiện |
|---|---|---|
| **Timeout** | Không giữ connection/thread mãi | Mức timeout theo SLO và downstream |
| **Bounded retry** | Khắc phục lỗi transient | Giới hạn số lần, exponential backoff, jitter |
| **Circuit breaker/degradation** | Không tiếp tục gọi dependency đang suy sụp | Threshold lỗi, reset policy, fallback |
| **Throttling** | Bảo vệ backend và RDS khi quá tải | Per-service/method, fairness |
| **Outlier ejection** | Tránh provider instance lỗi | Health và số mẫu đủ tin cậy |
| **Service authentication** | Không cho service không tin cậy gọi RPC | Identity, rules và certificate/secret lifecycle |
| **Graceful shutdown** | Giảm rớt request khi deploy | Drain, deregistration, termination timeouts |
| **Canary traffic management** | Giới hạn ảnh hưởng của version mới | Routing thực được xác minh, metrics và rollback |

**Không mặc định governance tự xử lý đúng nghiệp vụ**: các thao tác **POST /orders**, thanh toán, giữ hàng phải có **idempotency**, transactional outbox hoặc cơ chế compensation khi thích hợp. Một retry kỹ thuật có thể làm phát sinh đơn trùng nếu business contract không hỗ trợ chạy lại.

## 13. Release strategies: Canary, phased release và rollback

Trong EDAS có thể cập nhật toàn bộ instances cùng lúc, chia theo batch hoặc canary theo version theo từng loại application/tier hỗ trợ.

### 13.1. Lựa chọn theo mức rủi ro

| Chiến lược | Cách thực hiện | Phù hợp | Rủi ro |
|---|---|---|---|
| **At-a-time release** | Cập nhật toàn bộ instances theo thao tác | Sandbox, demo | Toàn bộ service dễ bị gián đoạn cùng lúc |
| **Phased release** | Cập nhật từng batch với validation giữa các batch | Production nhiều instances | Cần đủ capacity và traffic routing đúng |
| **Canary release** | Một subset instances chạy version mới, kiểm tra metrics rồi promote | Microservice thay đổi quan trọng | Traffic không đi vào canary như dự kiến nếu topology sai |
| **Blue/green** | Tạo hai môi trường, switch traffic | Thay runtime lớn, migration | Tốn tài nguyên song song, DB schema compatibility |

### 13.2. Sơ đồ phát hành canary có kiểm tra

~~~mermaid
flowchart TD
    BUILD["CI test + scan + release artifact"] --> PRE["Preflight: capacity, DB schema, SLO"]
    PRE --> CANARY["EDAS deploy canary subset"]
    CANARY --> HEALTH{"Error rate, p95, traces,\nconsumer compatibility đạt?"}
    HEALTH -->|Không| ROLL["Rollback canary\nvà điều tra"]
    HEALTH -->|Có| APPROVE["Phê duyệt promotion"]
    APPROVE --> PHASE["Phased rollout đến remaining instances"]
    PHASE --> CHECK{"Smoke test + SLO đạt?"}
    CHECK -->|Không| ROLL
    CHECK -->|Có| DONE["Record version + monitor"]
~~~

**Quan trọng với EDAS 2026:**

- Theo hướng dẫn **Kubernetes canary** trên EDAS, phần canary cần **phê duyệt thủ công trước khi promote các batch còn lại**; không giả định EDAS tự động đẩy 100% ngay khi metrics tốt.
- **Dubbo** được hỗ trợ canary theo điều kiện tài liệu.
- **HSF** được tài liệu canary Kubernetes nêu là **không hỗ trợ** ở chức năng này; chọn phased/alternative strategy phù hợp.
- **Spring Cloud** hỗ trợ nhưng có hạn chế: ứng dụng sử dụng **Deployment.Metadata.Name/Uid** để xác định tính năng có thể hành xử không đúng khi canary, phải kiểm tra.
- Với **Ingress/SLB traffic**, một SLB forwarding trực tiếp vào application **không nhất thiết tuân theo canary rule** ở tầng EDAS governance. Có thể cần client/server split hoặc routing solution được hỗ trợ.

Không gọi release là canary chỉ vì còn 1 Pod mới; phải **chứng minh phiên bản mới nhận đúng lượng traffic mong muốn** bằng tracing/metrics/version headers trong môi trường thử.

### 13.3. Checklist trước canary

1. Có **ít nhất hai healthy instances** hoặc capacity đủ để không mất toàn bộ API khi thay.
2. Có known-good artifact/digest, rollback action và người duyệt.
3. Database schema migration tương thích cũ/mới trong rollout window.
4. Client/server protocol, JSON fields, Dubbo serialization và feature flags có khả năng tương thích.
5. Load balancer/Ingress/MSE routing rules đúng với topology.
6. ARMS/SLS traces có thể phân biệt version canary và stable.
7. Định nghĩa SLO p95 latency, 5xx, business conversion và ngưỡng tự hoặc thủ công rollback.
8. Kiểm tra upload/download OSS, RDS connections và job queue trong cả hai version.

### 13.4. Rollback không tự đảo ngược database changes

Nếu phiên bản mới ghi schema/data theo format không còn tương thích với code cũ, EDAS rollback JAR/image **không phục hồi** dữ liệu. Nên dùng migration pattern **expand–migrate–contract**, tách schema addition khỏi breaking removal và kiểm thử rollback với dữ liệu có thật trong staging.

Cũng cần kiểm tra những phiên bản image cũ còn tồn tại ở ACR theo retention, service registry/config vẫn tương thích và scheduler jobs không xử lý trùng khi restart.

## 14. Observability: ARMS, SLS, event center và trách nhiệm on-call

EDAS tích hợp các công cụ quan sát, nhưng nền tảng chỉ hữu ích nếu có **mục tiêu, metrics và phản ứng**.

### 14.1. Bốn lớp theo dõi

| Lớp | Metric/log | Quyết định |
|---|---|---|
| **User experience** | HTTP 5xx, p95/p99, success rate, login/checkout success | Có rollback hay không |
| **Application** | JVM heap, GC pause, thread pool, exceptions, Pod restarts | Thiếu resources hay lỗi code |
| **Microservices** | RPC latency, timeout, service registration, error edges | Dependency nào bị lỗi |
| **Infrastructure** | ECS CPU/RAM/disk, ACK Pod Pending/Ready, ALB targets, VPC/DNS | Cluster/network có phải root cause |
| **Cost** | Peak EDAS instances, ECS/ACK hours, ARMS/SLS usage | Dự toán và tối ưu bill |

### 14.2. Tracing một request checkout

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as shop-api
    participant ORD as order-service
    participant INV as inventory-service
    participant DB as RDS
    C->>API: POST /checkout traceId=X
    API->>ORD: createOrder traceId=X
    ORD->>INV: reserveStock traceId=X
    INV->>DB: UPDATE inventory
    DB-->>INV: commit or error
    INV-->>ORD: result
    ORD-->>API: order status
    API-->>C: HTTP response
~~~

**ARMS** có thể cung cấp APM/tracing tương ứng agent và framework đã bật; **SLS** lưu log ứng dụng/containers và các nguồn log khác theo cấu hình. Đặt **trace ID, request ID, service name, release version, tenant ID đã ẩn danh**, status code và latency trong structured logs. Không ghi raw auth token, AccessKey, card data hoặc PII không cần thiết.

### 14.3. SLO và alert gợi ý

- **Availability SLO:** ví dụ 99,9% successful checkout requests theo cách đo nội bộ.
- **Latency SLO:** p95 checkout dưới 600 ms trong điều kiện tải đo được.
- **Error budget:** giới hạn 5xx theo cửa sổ 5–30 phút cho cảnh báo release.
- **Deployment SLO:** canary phải healthy và smoke test pass trước promotion.
- **Governance alert:** circuit breaker mở bất thường hoặc retry rate tăng nhanh.
- **Infra alert:** instance/Pod không Ready, RDS connection pool gần giới hạn, queue backlog tăng.

Các giá trị chỉ để minh họa, **không phải SLA được Alibaba Cloud cam kết cho ứng dụng**. Một cảnh báo “CPU > 80%” không đủ khi p95 latency/checkout errors có thể bị nghẽn ở RDS hoặc service discovery.

### 14.4. Incident runbook theo lớp

1. Xác nhận **release/version/region/EDAS application/namespace** đang bị ảnh hưởng.
2. Kiểm tra change record có deploy, config update hay scale mới nào đúng thời điểm lỗi không.
3. Xem EDAS application instances; trên ACK kiểm tra Pod readiness/Events, trên ECS kiểm tra agent/runtime.
4. Xem ARMS trace để tìm span/endpoint gây lỗi, SLS logs và dependency RDS/Nacos/OSS.
5. Phân biệt vấn đề **discovery, traffic governance, app code, network, resource exhaustion**.
6. Khi lỗi do release mới, quay về known-good version theo EDAS release workflow; nếu lỗi nằm ở registry/MSE, có thể cần khôi phục registry/config trước.
7. Kiểm tra user journey sau rollback và theo dõi 5xx/latency, tránh tuyên bố hết lỗi chỉ vì Pod Running.
8. Ghi postmortem và guardrail để tránh tái diễn.

## 15. Tự động hóa và CI/CD: EDAS làm phần nào?

EDAS có Console/API và công cụ tích hợp, nhưng **EDAS không thay thế pipeline test/scan build artifact**.

Một pipeline release hợp lý:

~~~mermaid
flowchart LR
    COMMIT["Git commit"] --> BUILD["Build Java / container"]
    BUILD --> TEST["Unit / integration tests"]
    TEST --> SCAN["SAST, SBOM, image scan"]
    SCAN --> ART["JAR/WAR/ACR artifact + digest"]
    ART --> STAGE["EDAS staging deploy"]
    STAGE --> SMOKE["Smoke + performance tests"]
    SMOKE --> APPROVE["Change approval"]
    APPROVE --> PROD["EDAS production canary/phased"]
    PROD --> MON["ARMS/SLS SLO checks"]
    MON -->|Regression| ROLL["EDAS rollback"]
~~~

### 15.1. Trách nhiệm từng thành phần

| Thành phần | Trách nhiệm |
|---|---|
| CI runner | Build/test/scan artifact, lưu provenance |
| ACR/Artifact store | Lưu release artifact và digest/version bất biến |
| EDAS API/Console | Deploy, release strategies, app scale, change record |
| ACK/ECS runtime | Start application instances, networking và storage |
| MSE Nacos | Registry/config khi được chọn |
| ARMS/SLS | Observability và alert theo entitlement |
| Operator/on-call | Approve/reject, rollback, incident ownership |
| Billing governance | Track instance peak, ancillary charges và budget |

### 15.2. Chống thay đổi trùng hoặc sai môi trường

- Ghi **pipeline run ID, artifact digest, EDAS app ID, environment, change ticket**.
- Chỉ một pipeline được deploy một app/environment tại một thời điểm hoặc có lock.
- RAM deploy identity chỉ có quyền trong môi trường/danh mục được ủy quyền.
- Validate region và microservice namespace trước khi gọi EDAS API.
- Không dùng tag **latest** như nguồn xác định release production.
- Đặt **manual approval** khi promote canary/phased vào production.
- Tự động kiểm tra smoke/ARMS metrics rồi thông báo, không giả định API success chứng minh production khỏe.
- Không retry lệnh deploy một cách mù quáng khi HTTP timeout; kiểm tra **change record** xem yêu cầu cũ đã thực hiện chưa.

### 15.3. API scripts và IaC

Có thể tích hợp EDAS APIs với CI theo chức năng hỗ trợ, ví dụ tạo app, deploy bản mới, đọc change records, scale instances. **Không bịa tên API/CLI và tham số theo trí nhớ**: dùng tài liệu EDAS OpenAPI đúng API version cho account/region, SDK tương ứng và ký request qua RAM role/STS.

Với hạ tầng, dùng Terraform/ROS để quản lý ECS/ACK/VPC/ALB/RDS theo khả năng provider hiện có, nhưng không tự coi chúng là nguồn quản lý tất cả field EDAS nếu provider không hỗ trợ. Ghi **ownership matrix** để tránh UI và IaC cùng sửa tài nguyên không đồng bộ.
## 16. Vận hành production: high availability, data integrity và bảo mật

**EDAS quản lý ứng dụng, không tự bảo đảm SLO của cả hệ thống**. Kết quả phụ thuộc số replicas/instances, network, storage, database, API traffic và runbook.

### 16.1. Năng lực phục hồi

| Rủi ro | Kế hoạch |
|---|---|
| ECS VM chết hoặc ACK node bị lỗi | Nhiều application instances/replicas, scale/replace, sức chứa dự phòng |
| Mất một zone | Distribute theo zones khi runtime hỗ trợ; ALB health và data layer HA |
| Registry MSE/Nacos không sẵn sàng | Multi-AZ/HA theo service tier, registry client cache/retry hợp lý |
| RDS bị quá connection | Connection pool limits, backpressure, timeout, capacity |
| OSS lỗi 403/latency | RAM role, endpoint và retry có giới hạn |
| Image không pull được | ACR private pull identity, VPC endpoint, known-good digest |
| API/Java startup chậm | Readiness/startup checks, JVM tuning, warm-up |
| Deployment gây lỗi | Canary/phased, manual approval, rollback |
| Config thay đổi gây lỗi | Versioned config, staged rollout, config rollback |
| DR sang region khác | Artifact replication, networking, RDS/OSS data replication, DNS failover test |

### 16.2. Thành phần stateless và stateful

Nên giữ **application instances càng stateless càng phù hợp**: session lưu ở Redis/session store hoặc token strategy; file upload nằm trên OSS, transaction data ở RDS. Khi EDAS tăng/giảm instances, ứng dụng không mất trạng thái người dùng hoặc file đang được xử lý chỉ vì một ECS/Pod biến mất.

**Không được diễn giải stateless thành “không cần idempotency”**. Order API vẫn cần unique transaction identifiers, retry semantics và ghi RDS nhất quán.

### 16.3. Quyền RAM và cô lập môi trường

- **Platform admin** có quyền activate EDAS, import cluster, quản lý billing/instances theo role.
- **CI deploy role** được phép sửa app trong staging/prod được duyệt, không có wildcard delete account-wide.
- **Developer** có thể xem logs/metrics test nhưng không đọc production secrets.
- **Workload role** được phép đọc đúng prefix OSS, sử dụng queue hoặc tác vụ cloud cụ thể; không kế thừa toàn bộ quyền EDAS admin.
- **Security team** xem audit/scan/exception và đưa policy trước release.
- **Kubernetes RBAC** và **EDAS microservice namespace authorization** phải cùng được kiểm soát; cấp quyền ở một lớp không tự động giới hạn lớp còn lại.

**Không đặt AccessKey Secret** trong Git, JAR resources, Docker image, configuration center plaintext hoặc log. Dùng RAM role, STS, Secrets Manager/KMS và network ACL theo môi trường khi được hỗ trợ.

### 16.4. Network và TLS

Một kiến trúc có thể cần các đường:

~~~mermaid
flowchart LR
    WEB["Client HTTPS"] --> LB["ALB / CLB"]
    LB --> API["EDAS application instances"]
    API --> NACOS["MSE Nacos private"]
    API --> RDS["RDS private"]
    API --> OSS["OSS endpoint"]
    API -. "logs/traces" .-> SLS["ARMS / SLS"]
    CI["CI build runner"] -->|"deploy APIs"| EDAS["EDAS management API"]
    EDAS -. "control" .-> API
~~~

Không mở **0.0.0.0/0** tới RPC ports hoặc registry chỉ để khắc phục lỗi service discovery. Với ECS/ACK VPC, kiểm tra Security Group, NetworkPolicy, NAT/Internet outbound, DNS private zone và certificate trust. TLS/mTLS và service authentication cần theo chính sách của runtime/framework; đừng nhầm **HTTPS từ client đến ALB** với **mTLS giữa microservices**.

## 17. Tổng chi phí sở hữu: EDAS fee + infrastructure + operations

Giá quản lý EDAS là **một trong các hạng mục**, không phải toàn bộ bill ứng dụng:

\[
C_{\mathrm{total}}=
C_{\mathrm{EDAS}}+
C_{\mathrm{compute}}+
C_{\mathrm{network/LB}}+
C_{\mathrm{data}}+
C_{\mathrm{monitoring}}+
C_{\mathrm{registry/config}}+
C_{\mathrm{operations}}
\]

Trong đó:

- **EDAS:** subscription license/capacity hoặc pay-as-you-go theo peak application instances.
- **Compute:** ECS VM hoặc ACK/ECI/ACS Pod underlying resource.
- **Network/LB:** ALB/CLB, NAT, EIP, cross-region data transfer, DNS.
- **Data:** RDS, Redis, OSS, NAS/cloud disk, backup.
- **Monitoring:** ARMS, SLS, CloudMonitor, retention và tracing sampling.
- **Registry/config:** ACR, MSE Nacos/other governance components, khả năng license riêng.
- **Operations:** giờ công platform/on-call, incident recovery, compliance và công cụ CI/CD.

### 17.1. Ví dụ TCO giả định cho shop-api

Giả sử ba phương án chạy cùng workload, cần đáp ứng **p95 dưới 500 ms, 99,9% thành công, 2 instances tối thiểu**. Các mức giá dưới đây **hoàn toàn giả định**, không phải đơn giá Alibaba Cloud.

| Hạng mục/tháng | EDAS + ECS | EDAS + ACK | SAE |
|---|---:|---:|---:|
| Compute | 400 USD | 360 USD | 300 USD |
| Application platform | 100 USD | 120 USD | Đã phản ánh theo mô hình giả định SAE |
| Cluster management | 0 USD | 80 USD | 0 USD |
| Networking/shared dependencies | 140 USD | 140 USD | 140 USD |
| Monitoring/config | 60 USD | 60 USD | 60 USD |
| **Tổng cloud cost giả định** | **700 USD** | **760 USD** | **500 USD** |
| Phí nhân sự O&M/tiêu chí quan trọng | Ít Kubernetes, còn VM | K8s và EDAS cùng cần kiểm soát | Ít node O&M, phụ thuộc giới hạn SAE |

Không dùng bảng giả định để kết luận **SAE luôn rẻ hơn**. Trong tổ chức đã có ACK nodes được sử dụng gần hết capacity, chi phí compute cận biên cho một ứng dụng nhỏ có thể thấp; ngược lại nếu ít người quản Kubernetes, công vận hành ACK/EDAS có thể lớn.

Để so thật cần:

1. Chạy **cùng image/code, dữ liệu và request rate** trong một khung so sánh.
2. Tính **EDAS peak instances/ngày**, đừng chỉ lấy số trung bình.
3. Đo ECS/ACK actual hours, requests/limits, node packing và downtime.
4. Ghi **load balancer, NAT, RDS, OSS, ACR, ARMS/MSE** và traffic.
5. Tính phần **chi phí nhân lực vận hành/incident**, chi phí migration và yêu cầu compliance.
6. Kiểm tra khả năng scale tới tải cao điểm, không chỉ bill tải bình thường.

### 17.2. Rủi ro khi scale-out và billing EDAS

Tình huống: app có 10 Pods thường xuyên, HPA tăng lên 80 Pods trong 30 phút flash sale, sau đó trở lại 10 Pods.

- **Kubernetes compute bill** phụ thuộc mức CPU/node/pod và thời gian thực thi theo mô hình.
- **EDAS Standard pay-as-you-go bill** phụ thuộc **đỉnh số application instances trong ngày** theo tài liệu, nên peak 80 có thể trở thành mức tính phí của ngày.
- **MSE/ARMS/SLB và log** có thể tăng usage/traffic/requests.
- **RDS connection storm** từ 70 Pods mới có thể gây downtime nếu không đặt pool quotas.

Đặt **maxReplicas, rate limiting, capacity guards và budget alerts**, xem xét pre-warm một nhóm Pods có giới hạn khi cần. Giảm instances sau peak là tốt cho compute bill, nhưng không thể “xóa lịch sử đỉnh instance” khi tính EDAS của ngày đã diễn ra.

### 17.3. Khi nào EDAS là đầu tư tốt?

Không chỉ đo giá EDAS instance. Giá trị tăng khi EDAS giúp:

- Giảm số lần deployment failures và thời gian phục hồi (MTTR).
- Thống nhất release/rollback nhiều ứng dụng và môi trường.
- Giảm code tùy chỉnh để quản service governance, routing và observability.
- Cho team Java legacy nâng năng lực cloud native từng bước mà không đổi toàn bộ sang K8s.
- Cung cấp audit, phân quyền và control plane nhất quán theo chính sách.

Nếu một ứng dụng web độc lập dùng **một Docker image**, không có governance đặc biệt, có autoscaling đơn giản, chi phí và độ phức tạp EDAS có thể **không đáng** so với SAE hoặc ACK trực tiếp.

## 18. Quy trình quyết định nền tảng theo trọng số và hard gates

Trước khi cộng điểm, phải vượt các **điều kiện loại trừ**:

- Có hỗ trợ **framework/JDK/runtime/OS/device** đang dùng không?
- Có chạy được ở **region, VPC, tenancy và data residency** yêu cầu không?
- Có đáp ứng **SLA/SLO, RTO/RPO và audit** tối thiểu không?
- Có thể cấp IAM/Secrets mà không cấp quyền quá rộng không?
- Có đủ quota, capacity, licensing và đội ngũ để vận hành không?
- Có đường **rollback/migration** hợp lệ với database schema và sự phụ thuộc?

Sau đó mới chấm điểm cho 4–6 phương án trong phạm vi có thể triển khai.

| Tiêu chí | Trọng số gợi ý | Cách thu thập bằng chứng |
|---|---:|---|
| Availability/SLO và thời gian khôi phục | 25% | Load test, failure drill, canary rollback |
| Total cost tháng (cloud + O&M) | 25% | Billing estimate, usage và staffing |
| Thời gian triển khai/khả năng release | 20% | Deploy một version, rollback và change audit |
| Microservice governance | 15% | Demo traffic split, circuit, service auth, Nacos |
| Security/compliance | 10% | IAM scope, secrets, audit, data handling |
| Portability/lock-in | 5% | Khả năng redeploy image/JAR sang ACK/SAE/ECS |

**Điểm = tổng (trọng số × điểm chuẩn hóa)**, nhưng không để điểm số cao bù cho hard gate thất bại, ví dụ HSF runtime không được hỗ trợ hoặc không thể phân quyền production đúng.

### 18.1. Ví dụ shortlist

| Câu hỏi | EDAS trên ECS | EDAS trên ACK | SAE | ACK trực tiếp |
|---|---|---|---|---|
| Team quen Linux/VM, chưa biết Kubernetes | Dễ chấp nhận | Cần học ACK | Khá thuận lợi | Cần học |
| Có nhiều Java microservices cần governance | Phù hợp | Phù hợp | Phù hợp nếu tính năng đủ | Cần tự tích hợp MSE/mesh |
| Có Kubernetes/GitOps chuẩn hóa sẵn | Ít tận dụng | Có nhưng phải quy hoạch ownership | Không dùng trực tiếp K8s | Phù hợp |
| Workload có tải tăng/giảm nhanh | Scale ECS có thể chậm hơn | HPA + node pool | Managed autoscale | HPA + node pool/ECI |
| Cần root access, daemon riêng | ECS có quyền kiểm soát | Có trên ECS nodes nếu policy cho | Hạn chế | ACK ECS nodes phù hợp |
| Muốn giảm server/cluster O&M | Vẫn quản VM | Vẫn quản ACK | Nhiều ưu thế | Team quản K8s |
| Chi phí tính theo Pod peak | ECS count + EDAS | Pod count + EDAS | Theo SAE SKU/model | Không có EDAS PaaS fee |

Điều quan trọng là **đánh giá từ workload hiện hữu**, không chọn theo thương hiệu hay xu hướng serverless. Nếu mục tiêu chuyển hệ thống HSF legacy lên cloud, EDAS trên ECS có thể giảm rủi ro chuyển đổi; nếu mục tiêu giảm gánh K8s cho app đơn giản, SAE có thể hợp hơn.

## 19. Kế hoạch migration và chống lock-in

### 19.1. Từ ECS scripts sang EDAS ECS

1. Kiểm kê các VM, runtime JDK/Tomcat, cách deploy, ports, configs, cron jobs và state trên disk.
2. Chuẩn hóa JAR/WAR, health checks, startup/shutdown, logging và application version.
3. Tạo EDAS staging cluster với máy thử, import ECS/agent đúng hướng dẫn.
4. Ghi registry/config hiện tại, chạy application vào EDAS nhưng **không cho traffic thật ngay**.
5. Kiểm tra service discovery, dependency RDS/OSS, throughput, logging và chi phí.
6. Canaries/phased release với đường traffic hợp lệ, chuyển từng nhóm instance.
7. Dừng scripts SSH cũ, nhưng giữ đường rollback tới artifact/VM known-good.
8. Đào tạo on-call và cập nhật quyền RAM/monitoring.

### 19.2. Từ EDAS ECS sang EDAS ACK

1. Đóng gói ứng dụng thành image hoặc dùng JAR/WAR managed runtime được EDAS hỗ trợ.
2. Đưa config/secret/dữ liệu ra ngoài VM; không phụ thuộc hostPath hoặc file local.
3. Chuẩn hóa **readiness/liveness/startup probes**, CPU/memory, graceful termination.
4. Đưa images lên **ACR private** và xác minh ACK image pull identity/VPC.
5. Tạo/import ACK staging cluster, xác minh add-ons và quyền EDAS.
6. Deploy cùng version và chạy integration tests/DR drill.
7. Chuyển traffic theo phased/blue-green, theo dõi tracing và DB metrics.
8. Chỉ retire ECS cluster khi data migration, rollback window và billing đã được đối soát.

### 19.3. Từ EDAS sang SAE hoặc ACK trực tiếp

**EDAS → SAE:** cần kiểm tra framework/runtime, registry/config, gateway, scaling semantics, IAM, logging/tracing và chi phí theo SAE. Không thể chỉ “Export EDAS app rồi nhập SAE” như một thao tác chung cho mọi loại app. Trên SAE, không quản ACK cluster trực tiếp, nhưng phải điều chỉnh quy trình release, service discovery và networking.

**EDAS → ACK trực tiếp:** có thể tận dụng OCI images, Kubernetes namespaces, Service/Ingress và GitOps. Phải thay EDAS-specific governance/config/agent bằng **MSE, ARMS, ASM, K8s controllers hoặc công cụ đã chọn**, bảo toàn SLO và audit.

**MSE Nacos portability:** một ứng dụng dùng các APIs Nacos tiêu chuẩn có thể chuyển runtime linh hoạt hơn so với gắn chặt vào scripts/vendor-specific APIs, nhưng vẫn cần kiểm tra auth/endpoint/version và client compatibility.

### 19.4. Quy tắc dữ liệu và rollback

- Chọn **expand–migrate–contract** khi đổi schema RDS để hai version app cùng chạy.
- Không đổi đồng thời **runtime, schema và registry/config** trong một ngày nếu không có migration plan.
- Giữ biết bao nhiêu traffic vẫn qua phiên bản cũ; không dùng DNS TTL như bảo đảm hết kết nối tức thời.
- Đảm bảo queue consumers có **idempotency**, không chạy double workers gây event duplication trong cutover.
- Giữ artifact/digest và configuration snapshots đủ cho RTO/RPO đã cam kết.
- Lập chứng cứ test, điều kiện rollback và người duyệt trước khi tắt môi trường gốc.
## 20. Ma trận xử lý sự cố EDAS và microservices

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không tạo được ứng dụng EDAS | EDAS chưa activate, edition/instance quota, RAM permissions | EDAS account, edition, quota và authorization |
| Không thấy ECS/ACK cluster | Sai region/microservice namespace, chưa synchronize/import, thiếu RAM role | Resource Management, cluster trạng thái, quyền |
| EDAS ECS deploy lỗi | Agent chưa chạy, JDK/Tomcat/HSF runtime sai, package lỗi | EDAS Agent, instance logs, deployment records |
| ACK import lỗi | Cluster version/role, add-on conflict, network/quota | Import precheck, ACK cluster status, components |
| ACK Pod Pending | Thiếu node/vSwitch IP, quota/ResourceQuota, scheduling, PVC | kubectl describe Pod/Events, node/CSI status |
| ACK Pod ImagePullBackOff | ACR private credentials, helper, VPC, image ref | Registry domain, IAM, Events, ACR metadata |
| Java app CrashLoopBackOff | Main class sai, JVM flags, memory, missing secrets | App logs, container exit code, memory/OOM |
| App Running nhưng 503 | Readiness fail, dependency RDS/MSE unreachable, LB backend unhealthy | ARMS traces, probes, network, RDS connections |
| Spring Cloud provider không hiển thị | Nacos namespace/registry endpoint, authentication, service name | MSE service list, config, agent logs |
| Canary không nhận traffic | SLB/Ingress path bypass rule, sai service governance, framework limits | Routing topology, trace version, EDAS canary limits |
| HSF canary không khả dụng | Tính năng canary EDAS K8s không hỗ trợ HSF | Chọn phased/blue-green có kiểm tra |
| Timeout nhiều khi release | Graceful shutdown/drain thiếu, retries bùng nổ | EDAS change record, traces, request logs |
| Phát hiện config sai | ACM cũ, MSE namespace/group, chưa reload | Config version, endpoint, MSE audit, restart policy |
| HPA scale tăng nhưng app vẫn lỗi | RDS pool/ALB/not-ready Pods, image cold start | Healthy instances, DB connections, readiness |
| EDAS bill tăng dù traffic đã giảm | Peak application instances/ngày | Billing, daily peak, subscription overage |
| Chi phí còn khi ECS stopped | EDAS ECS instance chưa bị xóa khỏi cluster; phí disk/EIP độc lập | EDAS inventory, ECS billing, resource retention |
| Logs thiếu dữ liệu | ARMS agent, SLS collection, region, license hoặc retention | EDAS add-ons, SLS project/logstore, ARMS subscription |
| Rollback version cũ lỗi | Image/JAR đã xóa, config/schema không tương thích | Artifact registry, MSE config, RDS migration history |

### 20.1. Trình tự điều tra khi có lỗi sau deploy

1. **Xác định phạm vi:** EDAS app ID, region, microservice namespace, ECS/ACK cluster, runtime version và giờ xảy ra lỗi.
2. **Xem change record:** deploy, scale, restart, configuration change nào vừa diễn ra.
3. **Kiểm tra runtime:** ECS Agent/Java process hoặc Kubernetes Pods/Events/containers.
4. **Kiểm tra artifact:** JAR version/digest, ACR image pull, JDK/memory và configuration.
5. **Kiểm tra registry/config:** MSE Nacos có healthy, service registered và đúng namespace/group.
6. **Kiểm tra request path:** ALB/Ingress/Gateway → application → downstream RPC → RDS/OSS.
7. **Kiểm tra ARMS tracing và SLS logs:** nhận diện lỗi code, timeouts và network.
8. **Đánh giá rollback:** nếu lỗi do release và data schema tương thích, quay về known-good artifact; nếu lỗi registry/network thì sửa dependency tương ứng.
9. **Xác minh lại:** readiness, healthy backend, smoke test, p95 latency và tỷ lệ 5xx.
10. **Ghi postmortem:** nguyên nhân gốc, service impact, chi phí phát sinh và hành động phòng ngừa.

Tránh “chữa cháy” bằng cách tăng toàn bộ CPU/RAM hoặc mở Security Group 0.0.0.0/0 khi chưa biết lỗi. Điều này có thể tăng phí và tạo lỗ hổng mà không sửa đúng nguyên nhân.

### 20.2. Một số lệnh quan sát trong ACK (chỉ đọc)

~~~bash
# Thực hiện trên đúng Kubernetes context/namespace được cấp.
kubectl config current-context
kubectl -n commerce-staging get deployments,pods,services -o wide
kubectl -n commerce-staging get events --sort-by=.lastTimestamp
kubectl -n commerce-staging describe pod <POD_NAME>
kubectl -n commerce-staging logs <POD_NAME> --tail=100
kubectl -n commerce-staging get deployment order-service -o yaml
~~~

Đây là lệnh để **đọc hiện trạng Kubernetes**, không phải thao tác deploy EDAS. Nếu EDAS là owner, không dùng **kubectl set image/scale** song song với EDAS API khi chưa có cơ chế ownership rõ ràng.

## 21. Bài thực hành sandbox: chọn EDAS cho một ứng dụng Java

**Bối cảnh:** có ứng dụng Spring Boot **order-service** phụ thuộc RDS thử nghiệm và một endpoint OSS mock. Nhóm có lựa chọn sử dụng ECS cluster hoặc ACK cluster đã được cấp và muốn so sánh với SAE. **Mục tiêu học tập là hiểu PaaS decision, không bắt buộc tạo hạ tầng có phí.**

### 21.1. Điều kiện an toàn

- Tài khoản thử nghiệm đã được cấp quyền và hạn mức chi phí; không sử dụng credentials production.
- Có quyền EDAS **Standard** hoặc gói phù hợp, một cluster ECS/ACK sandbox với owner rõ ràng.
- Có package JAR/WAR hoặc OCI image demo **không chứa secrets**.
- RDS/OSS sử dụng dữ liệu giả; user không thực hiện thanh toán thật hoặc gửi email khách hàng thật.
- Có công cụ quan sát logs/metrics trong phạm vi cho phép.
- Nếu thiếu account/quota/budget, làm **thiết kế trên giấy**, không tự mua EDAS Professional/Platinum hoặc tạo ACK cluster.

### Phần A — Lập bảng chọn EDAS, SAE và ACK

1. Ghi input: **framework/version, JDK, CPU/RAM, replicas, QPS peak, SLO, storage, external dependencies**.
2. Chọn ba phương án thử: **EDAS ECS**, **EDAS ACK** và **SAE** (hoặc ACK trực tiếp nếu team đã có Kubernetes).
3. Với mỗi phương án, viết **quyền IAM, VPC route, registry/config, health checks, deployment format**.
4. Đánh giá sản phẩm theo hard gates và bảng trọng số mục 18.
5. Nêu rõ tiêu chí sẽ khiến phương án không hợp lệ, ví dụ HSF runtime không tương thích hoặc team không được quản ACK.
6. Dự toán **EDAS instance peak/ngày** và compute riêng.

**Sản phẩm cần nộp:** bảng decision matrix có lý do, không cần chọn EDAS nếu cơ sở dữ liệu chứng minh SAE/ACK hợp hơn.

### Phần B — Triển khai một phiên bản baseline

Chọn **một** môi trường EDAS sandbox đang được cấp:

1. Xác minh **EDAS activation, edition, microservice namespace**, cluster region và quota.
2. Nếu trên ECS, xác nhận EDAS Agent, ECS instance có quyền và package JAR tương thích.
3. Nếu trên ACK, xác nhận cluster đã import và có quyền ACR private image pull nếu dùng OCI image.
4. Tạo application **order-service-lab**, version **1.0.0**, replicas/instances tối thiểu phù hợp ngân sách (ví dụ 1 ở sandbox, không coi là production HA).
5. Deploy qua EDAS Console/API theo hướng dẫn phiên bản.
6. Quan sát trạng thái, health endpoint, logs, service discovery và connection tới fake RDS/OSS.
7. Ghi metadata về version, environment, cluster, compute specs, image digest/package checksum và change record ID.

**Không in** AccessKey, RDS password, registry credentials hoặc signed OSS URLs trong bài nộp.

### Phần C — Thực hành service governance

1. Thêm một **inventory-service-lab** hoặc sử dụng mock downstream.
2. Cho order-service gọi inventory-service qua service discovery được hỗ trợ.
3. Tạo tình huống downstream trả lỗi 5xx hoặc tăng latency giả lập trong sandbox.
4. So sánh behavior trước/sau khi cấu hình **timeout, bounded retry hoặc circuit breaker** (nếu edition/tính năng cho phép).
5. Đo tỷ lệ lỗi, response latency và số retries, xác minh không có đơn hàng giả bị tạo trùng.
6. Ghi ARMS trace/service name cho request thử, hoặc mô tả cách ghi nếu không có entitlement.

**Tiêu chí:** chứng minh policy thực sự tác động traffic; chỉ bật menu governance không được tính là hoàn tất bài.

### Phần D — Canary/phased release

1. Build version **1.1.0** trả thêm response header như **X-App-Version: 1.1.0**, không đổi schema dữ liệu.
2. Chuẩn bị release record và tiêu chí rollback, giữ artifact 1.0.0.
3. Nếu framework và edition hỗ trợ, dùng **canary/phased release** để cập nhật subset instances.
4. Kiểm tra request thực nhận version mới ở đúng tỷ lệ hoặc route được yêu cầu, ARMS error/latency không tăng.
5. **Phê duyệt thủ công** trước khi promote các batch còn lại theo workflow.
6. Trong sandbox, giả lập một lỗi không nguy hiểm ở canary và rollback về 1.0.0.
7. Ghi tình huống **HSF/SLB direct traffic** nếu chức năng canary bị hạn chế; không ép chạy canary sai cách.

Nếu chỉ có một instance trong lab, không chứng minh được traffic splitting có ý nghĩa; có thể thực hiện **phased release giả lập trên giấy** thay vì mua nhiều instances.

### Phần E — Cost and cleanup

1. Đối chiếu số ECS instances/ACK Pods và **EDAS application instances**.
2. Ước lượng peak trong ngày theo Standard pay-as-you-go, cộng compute và các dịch vụ phụ trợ.
3. Ghi ARMS/SLS/MSE/ALB/NAT/RDS/OSS có phí riêng hay không.
4. Đưa service về version known-good hoặc dừng lab theo quy trình.
5. Chỉ xóa **EDAS application lab và compute resources do lab sở hữu** khi đã kiểm tra dependency và quyền; không xóa shared ACK cluster, VPC, MSE Nacos hoặc namespace team khác.
6. Kiểm tra các resource phụ như EIP, SLB, disk, ACR images, logs còn tồn tại theo retention.
7. Theo dõi hóa đơn sau khi có dữ liệu settlement; ghi những nguồn phí chưa ngừng.

**Tiêu chí đạt:** lựa chọn nền tảng có lý do, một lần deploy có health/log, một kiểm thử governance, kế hoạch canary/rollback, bảng phí EDAS + hạ tầng và cleanup checklist.

## 22. Tình huống lựa chọn cho doanh nghiệp thực tế

### 22.1. Công ty A — Di chuyển microservices Java truyền thống

**Hiện trạng:** 15 Spring Cloud và Dubbo services chạy trên ECS VM, mỗi nhóm dùng script SSH khác nhau, lỗi thường do cấu hình môi trường và release không đồng bộ. Nhóm chưa có kỹ sư Kubernetes chuyên sâu.

**Hướng đánh giá:** **EDAS trên ECS** vì giữ runtime Linux/JAR quen thuộc, nâng cấp governance và release có giám sát. Chuẩn bị riêng migration registry/config cũ sang MSE Nacos, chuẩn hóa Java version, ARMS tracing, CI pipeline và quyền RAM.

**Khi nào đổi lựa chọn?** Nếu team không muốn tiếp tục patch/manage VM và workload phù hợp SAE, so sánh **SAE** với EDAS ECS về chi phí/giới hạn trước khi cam kết lâu dài.

### 22.2. Công ty B — Kubernetes đã chuẩn hóa GitOps

**Hiện trạng:** 70 services Java/Go/Node.js chạy trên ACK, có Helm, GitOps, MSE Nacos, ARMS và admission policies. Platform team đã quản release theo digest và traffic policy.

**Hướng đánh giá:** **ACK trực tiếp** có thể phù hợp vì không cần thêm EDAS control plane để lặp lại những quy trình đã có. **EDAS trên ACK** vẫn đáng thử nếu nhóm muốn cải thiện unified service governance, canary/tracing và enterprise support; cần chứng minh không xung đột ownership với GitOps.

**Hard gate:** nếu EDAS import cluster thay đổi components/roles hoặc làm automation hiện hữu không hoạt động, chưa nên nhập production cluster.

### 22.3. Công ty C — Ứng dụng SaaS nhỏ có tải dao động

**Hiện trạng:** 3 Spring Boot APIs, tải thấp ban đêm, đỉnh cao trong 30–60 phút, không có người trực K8s toàn thời gian.

**Hướng đánh giá:** **SAE** vì runtime managed, tự scale và đơn giản vận hành. So sánh CPU/RAM instance sizing, phí khi luôn giữ min replicas, cold start, ARMS/governance entitlements, ALB/NAT/RDS costs với EDAS/ACK.

**Hard gate:** nếu ứng dụng cần quyền truy cập host/kernel hoặc daemon riêng, SAE có thể không phù hợp; cân nhắc ECS/ACK.

### 22.4. Công ty D — HSF và hợp đồng doanh nghiệp

**Hiện trạng:** Hệ thống HSF lâu năm, nhiều nhóm nghiệp vụ, có yêu cầu audit, phân quyền mạnh và hỗ trợ enterprise. Có kế hoạch chuyển dần sang Dubbo/Spring Cloud.

**Hướng đánh giá:** EDAS edition phù hợp cho HSF runtime hiện có, nhưng **không giả định HSF dùng được Kubernetes canary giống Dubbo**. Lập kế hoạch phased deployment, registry migration, OpenJDK compatibility và kiểm thử migration từng domain. So sánh Professional/Platinum theo hỗ trợ/hợp đồng, không mua gói cao chỉ vì tên “enterprise”.

## 23. Câu hỏi tự đánh giá

1. EDAS là PaaS quản lý ứng dụng hay runtime serverless tương đương SAE?
2. Tại sao EDAS trên ECS vẫn cần đội quản ECS capacity, OS và network?
3. EDAS trên Kubernetes khác EDAS trên ECS ở định nghĩa một application instance như thế nào?
4. Spring Cloud/Dubbo/HSF có khả năng triển khai khác nhau trên ECS và ACK ra sao?
5. EDAS microservice namespace có cùng nghĩa với ACK Kubernetes namespace và ACR namespace không?
6. Khi nào dùng EDAS thay vì chỉ ACK + MSE + ARMS + GitOps?
7. Khi nào SAE tốt hơn EDAS cho web API?
8. MSE Nacos giải quyết bài toán nào? Tại sao không coi MSE là môi trường chạy ứng dụng?
9. ACM legacy đã có thay đổi gì và nên chuyển cấu hình tập trung sang đâu?
10. Theo tài liệu Standard pay-as-you-go EDAS, một ngày HPA tăng lên 100 Pods trong 20 phút có ảnh hưởng PaaS fee thế nào?
11. Vì sao cần tính **EDAS fee** và **ECS/ACK compute fee** thành hai hạng mục riêng?
12. Khi nhập ACK cluster vào EDAS, cần quan tâm add-ons, RAM và các ứng dụng đang chạy thế nào?
13. Sự khác nhau giữa Java JAR/WAR trên ECS và container image trên ACK là gì?
14. Tại sao canary có thể không nhận đúng traffic khi SLB chuyển trực tiếp vào ứng dụng?
15. Theo tài liệu EDAS, Kubernetes canary có giới hạn gì với HSF?
16. Khi rollback JAR/image, database schema có tự quay về version cũ không?
17. Một microservice trả 5xx nhiều, vì sao không chỉ tăng số replicas?
18. Nên dùng thông số nào ngoài CPU để kết luận một canary thành công?
19. Vì sao app Running nhưng user vẫn nhận 503?
20. Có thể để EDAS Console và GitOps cùng quản một Deployment không?
21. Cần đưa những gì vào một release record để audit và rollback?
22. Khi nào tự xây platform trên ACK có thể kinh tế hơn dùng EDAS?
23. Những quyền nào cần tách giữa CI deploy role, runtime role và ACR pull identity?
24. Khi xóa EDAS app lab, những cloud resources nào còn có thể tiếp tục phát sinh phí?

**Gợi ý:** (1) EDAS là application PaaS, SAE là managed serverless hosting; (2) compute vẫn chạy ECS; (3) ECS instance so với K8s Pod; (4) framework/runtime/mesh và image support khác nhau; (5) không; (6) khi unified governance/release đáng giá; (7) cần ít O&M/elasticity và không cần K8s control; (8) service registry/config, không chạy code; (9) ACM offline, chuyển MSE Nacos; (10) peak application instances/ngày; (11) hai lớp phí khác nhau; (12) import có thể cài agent/add-ons; (13) OS/agent so với K8s runtime; (14) bypass governance routing; (15) HSF không hỗ trợ Kubernetes canary của EDAS; (16) không; (17) bottleneck ở DB/registry/network; (18) latency, errors, tracing, business metrics; (19) readiness/dependency; (20) không nên nếu không phân ownership; (21) commit/digest/version, config, approver, rollback; (22) đã có GitOps/MSE/ARMS/kỹ sư platform; (23) least privilege; (24) ECS/ACK, RDS, ALB, NAT, disk, OSS, ACR, logs.

## 24. Tài liệu chính thức Alibaba Cloud

Tài liệu công khai dưới đây được dùng để kiểm tra đặc điểm EDAS/SAE **theo các trang cập nhật năm 2026**. Giao diện, region, edition, phí và điều kiện feature có thể thay đổi; trước triển khai production cần đối chiếu cùng account/tier tại thời điểm triển khai.

- [What is EDAS?](https://www.alibabacloud.com/help/en/edas/product-overview/what-is-edas) — định nghĩa PaaS, framework và môi trường ECS/ACK/hybrid.
- [EDAS terms and concepts](https://www.alibabacloud.com/help/en/edas/product-overview/terms) — ECS cluster, Kubernetes cluster, microservice namespace và Swarm phasing out.
- [EDAS editions](https://www.alibabacloud.com/help/en/edas/product-overview/editions) — Standard/Professional/Platinum và billing availability.
- [EDAS billing overview](https://www.alibabacloud.com/help/en/edas/product-overview/billing-overview-1) — phí theo application instances, peak theo ngày, hạ tầng tính riêng.
- [EDAS billable items](https://www.alibabacloud.com/help/en/edas/product-overview/what-are-the-billable-items-for-edas) — quota subscription và pay-as-you-go overage.
- [EDAS workflow](https://www.alibabacloud.com/help/en/edas/getting-started/use-edas-to-create-applications) — tạo cluster, import, create app và monitoring.
- [Choose ECS or Kubernetes deployment environments](https://www.alibabacloud.com/help/en/edas/getting-started/select-an-environment-to-deploy-applications) — khác biệt Java/polyglot.
- [EDAS ECS application management](https://www.alibabacloud.com/help/en/edas/user-guide/overview-10) — JAR/WAR deployment và lifecycle.
- [EDAS Kubernetes application types](https://www.alibabacloud.com/help/en/edas/user-guide/overview-16) — Java agent, polyglot service mesh và artifact methods.
- [Deploy Java JAR/WAR on EDAS ACK](https://www.alibabacloud.com/help/en/edas/user-guide/use-a-jar-or-war-package-to-deploy-an-application-in-an-ack-cluster) — import ACK và runtime/monitoring add-ons.
- [EDAS application O&M](https://www.alibabacloud.com/help/en/edas/user-guide/overview-7) — lifecycle, scale, logs, events và traffic.
- [EDAS Kubernetes canary releases](https://www.alibabacloud.com/help/en/edas/user-guide/use-the-edas-console-to-implement-canary-releases-of-applications-in-kubernetes-clusters) — manual approval, framework/Ingress limitations.
- [EDAS application configuration](https://www.alibabacloud.com/help/en/edas/user-guide/overview-1) — ACM đã offline, chuyển MSE Nacos.
- [EDAS cloud service integrations](https://www.alibabacloud.com/help/en/edas/user-guide/cloud-service-integration) — VPC, ACK, ARMS, SchedulerX.
- [EDAS application development](https://www.alibabacloud.com/help/en/edas/developer-reference/overview-of-application-development) — Spring Cloud, Dubbo, HSF và governance.
- [What is SAE?](https://www.alibabacloud.com/help/en/sae/product-overview/what-is-serverless-app-engine) — application serverless managed hosting và autoscaling.
- [SAE hosting](https://www.alibabacloud.com/help/en/sae/application-deployment-overview) — deploy JAR/WAR/OCI images không cần quản K8s node.
- [SAE scenarios](https://www.alibabacloud.com/help/en/sae/product-overview/scenarios) — Spring Cloud/Dubbo, traffic peaks và CI/CD.

**Kết luận:** **EDAS phù hợp khi doanh nghiệp cần một mặt phẳng vận hành và quản trị microservices trên ECS/ACK/hybrid**, nhất là với hệ thống Java hiện hữu. **SAE** thường phù hợp hơn nếu mục tiêu là giảm mạnh quản lý hạ tầng để chỉ tập trung vào application, còn **ACK trực tiếp** phù hợp khi đội platform đã làm chủ Kubernetes/GitOps. Quyết định cuối phải dựa trên **SLO, framework compatibility, dữ liệu và bảo mật, quản trị release, quyền vận hành, phí application instances EDAS cộng hạ tầng và kế hoạch migration/rollback**.
