# Phân tích failure domain và điểm lỗi đơn

> **Chương:** Thiết kế độ tin cậy  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Thiết kế và vận hành ứng dụng trên Alibaba Cloud qua RAM, VPC, ECS, OSS, RDS, ACK, cân bằng tải, serverless và các dịch vụ tích hợp; bảo đảm khả năng mở rộng, quan sát, bảo mật và kiểm soát chi phí.
>
> **Ví dụ xuyên suốt:** Hệ thống đặt hàng Java/Spring Boot chạy trên Container Service for Kubernetes (ACK), nhận traffic qua DNS và Application Load Balancer (ALB), dùng ApsaraDB RDS lưu đơn hàng, OSS lưu hóa đơn và hàng đợi xử lý sự kiện.

## 1. Vì sao tăng số bản sao chưa chắc tăng độ tin cậy?

Giả sử một đội triển khai có ba Pod checkout-api và tuyên bố ứng dụng đã có high availability. Nhưng cả ba Pod chạy trên cùng một ECS node, trong cùng availability zone (AZ); chúng lại dùng một RDS database đơn. Khi node, AZ hoặc database gặp sự cố, **mọi Pod có thể mất khả năng phục vụ cùng lúc**. Đây là sai lầm phổ biến: đếm replicas mà không kiểm tra các thành phần có chia sẻ **failure domain** hay không.

Một hệ thống khác có nhiều AZ nhưng chỉ dùng chung một credential STS không thể refresh, một KMS key bị vô hiệu hóa, một cấu hình NetworkPolicy lỗi hoặc một GitOps commit sai triển khai đồng loạt. Những nguyên nhân này vẫn ảnh hưởng nhiều bản sao bất kể chúng nằm trên host và AZ khác nhau.

Cần hỏi:

1. Thành phần nào có thể hỏng cùng nhau bởi **một nguyên nhân**?
2. Thành phần nào hỏng sẽ làm chức năng người dùng mất hoàn toàn?
3. Lỗi của một thành phần có lan sang các thành phần khác không?
4. Phần còn lại có đủ **capacity** phục vụ sau khi một miền lỗi bị mất không?
5. Cơ chế failover và phục hồi đã được **diễn tập có bằng chứng** chưa?

Bài học giúp phân tích **failure domain**, **single point of failure (SPOF)**, lỗi tương quan và cách cô lập blast radius, từ đó lựa chọn thiết kế phù hợp với sản phẩm Alibaba Cloud.

### 1.1. Mục tiêu học tập

Sau bài, bạn có thể:

- Phân biệt failure domain, fault isolation, SPOF, common-mode failure và blast radius.
- Vẽ dependency graph theo đường phục vụ request và đường khôi phục.
- Tìm các minimal cut sets và xây bảng rủi ro kiến trúc.
- Tính toán availability đơn giản với giả định độc lập rõ ràng.
- Thiết kế multi-AZ trên ECS/ACK, ALB và RDS; chọn redundancy OSS phù hợp.
- Nhận diện SPOF logic ở RAM, KMS, DNS, NAT, CI/CD, queue và phụ thuộc bên thứ ba.
- Tách biệt HA, backup, replication và disaster recovery (DR).
- Thiết kế capacity N-1, health checks, circuit breakers, timeout, graceful degradation.
- Thực hiện game day an toàn và đo kết quả theo SLI/SLO, RTO/RPO.
- Cân bằng độ tin cậy, latency, chi phí và giới hạn tuân thủ.

## 2. Những khái niệm nền tảng

| Thuật ngữ | Giải thích | Ví dụ |
|---|---|---|
| **Failure domain** | Một tập tài nguyên có thể cùng bị ảnh hưởng từ nguyên nhân lỗi chung | Các Pod ở một node hoặc tài nguyên trong một AZ |
| **SPOF** | Một điểm lỗi đơn có thể khiến một chức năng thiết yếu mất hoàn toàn | Database đơn mà mọi request checkout phải ghi |
| **Common-mode failure** | Nhiều bản sao hỏng vì cùng một nguyên nhân | Một cấu hình sai được rollout đến toàn bộ Pods |
| **Blast radius** | Phạm vi người dùng hoặc dịch vụ bị ảnh hưởng | Một node, một AZ, một region, mọi tenant |
| **Fault isolation** | Ngăn sự cố ở một miền ảnh hưởng đến miền khác | Phân tán node/AZ và cô lập namespace/tài nguyên |
| **Fault containment** | Hạn chế lỗi lan rộng | Timeout, rate limit, bulkhead, circuit breaker |
| **Redundancy** | Có thành phần thay thế về tài nguyên hoặc dữ liệu | Nhiều ECS nodes/RDS standby/OSS ZRS |
| **Failover** | Chuyển hoạt động sang thành phần lành | RDS primary-secondary switchover |
| **Graceful degradation** | Vẫn cung cấp một phần chức năng đúng khi dependency hỏng | Đặt hàng hoạt động dù email xác nhận bị trì hoãn |
| **Quorum** | Tối thiểu số thành phần đồng thuận để tiếp tục | Hệ thống cần 2 trong 3 nodes |
| **HA** | Thiết kế giảm gián đoạn khi lỗi | Multi-zone workload và database failover |
| **DR** | Phục hồi sau sự cố quy mô lớn | Khôi phục toàn region khác |
| **RPO/RTO** | Mức mất dữ liệu và thời gian phục hồi mục tiêu | Tối đa 5 phút dữ liệu và 30 phút outage |
| **SLI/SLO** | Chỉ số và mục tiêu chất lượng dịch vụ | 99,9% thao tác đặt hàng hợp lệ thành công |

Một kiến trúc chịu được lỗi **một Pod** không có nghĩa chịu được lỗi **một node**. Một kiến trúc chịu được lỗi **một AZ** không bảo đảm chịu được lỗi **toàn region**. Khả năng chịu lỗi phải luôn được phát biểu theo **failure scenario cụ thể**.

## 3. Các tầng failure domain trên Alibaba Cloud

### 3.1. Fault domains vật lý và logic

~~~mermaid
flowchart TD
    REGION["Alibaba Cloud Region"] --> AZA["Availability Zone A"]
    REGION --> AZB["Availability Zone B"]
    AZA --> N1["ECS host / ACK node A1"]
    AZA --> N2["ACK node A2"]
    AZB --> N3["ACK node B1"]
    AZB --> N4["ACK node B2"]
    N1 --> P1["checkout Pod A"]
    N3 --> P2["checkout Pod B"]
    REGION --> COMMON["Phụ thuộc logic dùng chung"]
    COMMON --> IAM["RAM / KMS / DNS"]
    COMMON --> DB["RDS / ACR / config"]
~~~

Các lớp thường cần xét:

1. **Process/Pod:** JVM crash, OOM, thread starvation, config sai.
2. **VM/node/physical host:** ECS instance, host và mạng cục bộ.
3. **Rack/switch/storage path:** nhiều VM có thể phụ thuộc phần cứng hoặc network chung.
4. **Availability Zone:** khu vực hạ tầng độc lập trong một region, được thiết kế để cô lập sự cố cấp AZ.
5. **Region:** nhiều AZ cùng region vẫn chịu một số rủi ro chung.
6. **Account/IAM/control plane:** sự cố quyền, quota, API hoặc thao tác quản trị có thể ảnh hưởng nhiều AZ/region.
7. **Software/data/configuration:** bad release, lỗi migration, key bị thu hồi, xóa dữ liệu đã replicate.
8. **Third party:** DNS registrar, IdP, payment provider, nhà cung cấp kết nối.

Theo tài liệu Alibaba Cloud, các AZ trong một region kết nối qua mạng nội bộ nhưng được thiết kế cách ly lỗi; **mức hỗ trợ AZ thay đổi theo sản phẩm**. Không thể giả định mọi dịch vụ có cùng các AZ chỉ vì ECS hỗ trợ. [ECS Regions and zones](https://www.alibabacloud.com/help/en/ecs/user-guide/regions-and-zones).

### 3.2. Multi-host, multi-zone và multi-region

| Phân bố | Lỗi có thể chịu tốt hơn | Lỗi còn tiềm ẩn |
|---|---|---|
| Hai Pods cùng node | Một Pod/process hỏng | Node, AZ, region, config chung |
| Hai nodes khác host cùng AZ | Một host/node hỏng | Mất AZ, network zone, DB chung |
| Nodes hai AZ cùng region | Mất một AZ nếu đủ capacity | Mất region, IAM, DNS, config chung |
| Nhiều regions | Mất một region nếu có DR/cutover đúng | Lỗi logic chung, operator, dữ liệu sai được replicate |
| Nhiều accounts/regions | Một số lỗi IAM/account riêng lẻ | IdP/CI/CD/PKI, tổ chức vận hành dùng chung |

**Multi-AZ không tự động là multi-region.** **Multi-region không tự động là active-active.** Một region chính và region dự phòng có thể có RTO dài nếu chưa dựng sẵn tài nguyên, replication và quy trình điều hướng traffic.

### 3.3. Failure domain không chỉ là phần cứng

Một người duy nhất có quyền khôi phục KMS key hoặc thay DNS record cũng có thể là SPOF vận hành. Một pipeline deploy cùng image lỗi lên cả ba AZ có thể tạo **common-mode failure**. Một tính năng dùng chung payment provider có thể ảnh hưởng toàn bộ khách hàng dù cloud infrastructure hoàn toàn khỏe.

Vì vậy phân tích phải gồm **con người, quy trình, cấu hình, dữ liệu, permission và nhà cung cấp ngoài cloud**.

## 4. Bắt đầu từ hành trình người dùng và mục tiêu chất lượng

Không tìm SPOF bằng cách đếm tài nguyên trước; hãy xác định chức năng quan trọng:

| Hành trình | Điều kiện thành công | Tác động khi mất |
|---|---|---|
| Checkout | Đặt đơn hợp lệ, ghi bền vững và xác nhận đúng | Doanh thu và giao dịch |
| Đăng nhập | Xác thực được tài khoản và mở phiên | Không truy cập được ứng dụng |
| Xem catalog | Có dữ liệu sản phẩm trong thời gian chấp nhận | Giảm trải nghiệm, có thể dùng cache |
| Tải hóa đơn | Chỉ người có quyền tải đúng hóa đơn | Ảnh hưởng dữ liệu và tuân thủ |
| Gửi thông báo | Event được xử lý trong deadline | Có thể xử lý trễ nếu business cho phép |
| Admin operations | Người trực có thể quan sát và can thiệp | Tăng MTTR trong incident |

Ví dụ SLO checkout là **99,9% các thao tác hợp lệ thành công trong 30 ngày**. Hãy vẽ đường đi tất cả request phải qua, và ghi rõ phụ thuộc **bắt buộc** hoặc **có thể degrade**.

**Một RDS đơn có thể là SPOF của checkout**, nhưng email notification có thể không phải SPOF nếu việc gửi được tách ra bằng transactional outbox và không chặn xác nhận đơn. SPOF luôn phụ thuộc định nghĩa của **chức năng cần bảo vệ**.

## 5. Vẽ dependency graph theo hai góc nhìn

### 5.1. Serving graph

~~~mermaid
flowchart LR
    USER["Client"] --> DNS["DNS"]
    DNS --> ALB["WAF / ALB"]
    ALB --> API["ACK checkout-api"]
    API --> INV["inventory-api"]
    API --> DB[("RDS orders")]
    API --> OSS[("OSS invoices")]
    API --> Q["Event queue"]
    API --> AUTH["RAM / KMS / IdP"]
~~~

Với từng nút, ghi:

- Có bao nhiêu bản sao và chúng nằm ở host/AZ/region nào?
- Nếu nút lỗi, có đường phục vụ thay thế không?
- Các bản sao có thực sự độc lập hay cùng một upstream dependency?
- Khi failover, mất bao lâu và có mất dữ liệu?
- Một bản sao còn lại có đủ throughput/connection capacity?
- Sự cố có được phát hiện bằng SLI và có owner xử lý?

### 5.2. Recovery graph

~~~mermaid
flowchart LR
    INCIDENT["Node/AZ outage"] --> SCALE["ACK autoscaling / scheduler"]
    SCALE --> NETWORK["VPC / IP / subnet / routes"]
    SCALE --> IMAGE["ACR image digest"]
    SCALE --> SECRETS["RAM / STS / KMS"]
    SCALE --> CONFIG["GitOps / Helm / Config"]
    IMAGE --> READY["New Pods Ready"]
    SECRETS --> READY
    CONFIG --> READY
    NETWORK --> READY
    READY --> ALB["ALB health checks"]
    ALB --> REC["User journey recovered"]
~~~

Một ACR repository **không nhất thiết nằm trên đường request của Pod đang chạy**, nhưng là dependency khi cần pull image cho node mới. Nếu registry không truy cập được, khả năng scale-out hoặc recovery có thể thất bại dù traffic hiện tại chưa lỗi.

Cũng vậy, GitOps, RAM, KMS, DNS và backup có thể không được gọi ở mỗi request nhưng vẫn quyết định RTO.

## 6. Dùng fault tree để phát hiện SPOF

### 6.1. Top event: không thể đặt hàng

~~~mermaid
flowchart TD
    T["Checkout thất bại"] --> OR{"Một trong các nhánh gây lỗi?"}
    OR --> NET["Không vào được API"]
    OR --> APP["API không xử lý được"]
    OR --> DATA["Không commit được order"]
    NET --> DNS["DNS sai"]
    NET --> ROUTE["ALB / Ingress lỗi"]
    APP --> POD["Không còn Pod Ready"]
    APP --> AUTH["Auth/secret dependency lỗi"]
    DATA --> RDS["RDS không hoạt động"]
    DATA --> PERM["Quyền DB bị thu hồi"]
~~~

Fault tree biểu diễn quan hệ **OR/AND** giữa các lỗi. Nếu một điều kiện đơn đủ làm mất chức năng, đó có thể là SPOF; nếu cần hai lỗi độc lập đồng thời thì đó là một cơ chế redundancy có ý nghĩa.

### 6.2. Minimal cut set

**Cut set** là tập các lỗi cùng đủ để gây top event; **minimal cut set** là tập mà bỏ đi bất kỳ một lỗi sẽ không còn đủ gây top event.

Các trường hợp minh họa:

- Hệ thống có duy nhất RDS instance bắt buộc: **{RDS unavailable}** là cut set một phần tử.
- Hai Pods độc lập, mỗi Pod đủ tải: **{Pod A down, Pod B down}** là cut set hai phần tử.
- Hai Pods cùng một node: **{node down}** quay lại cut set một phần tử.
- Hai AZ chạy một config sai đồng loạt: **{bad config rollout}** có thể là cut set một phần tử.

Không đánh giá redundancy bằng “có hai bản sao” mà bằng **những minimal cut sets còn tồn tại** và xác suất lỗi tương quan.

### 6.3. Sổ kiểm kê nguyên nhân lỗi

| Top event | Nguyên nhân đơn | Ảnh hưởng | Kiểm soát |
|---|---|---|---|
| Không vào checkout | DNS record bị cấu hình sai | Toàn bộ client | IaC review, staged DNS change, synthetic checks |
| Không có capacity | Mọi Pods cùng node bị mất | Cả service | Multi-node/multi-AZ scheduling |
| Không ghi order | RDS primary đơn hỏng | Giao dịch | HA RDS multi-zone, app reconnect |
| Không tải hóa đơn | Bucket OSS LRS mất AZ | Chức năng invoice | OSS ZRS khi phù hợp |
| Không giải mã secret | KMS key disabled | Nhiều services | Permission/key governance, recovery plan |
| Scale-out thất bại | ACR/pull network không hoạt động | RTO/elasticity | Registry access, image retention |
| Các vùng hỏng đồng loạt | Bad release/config rollout | Hầu hết người dùng | Canary/phased rollout |

## 7. Công thức availability cơ bản và giả định

### 7.1. Thành phần nối tiếp

Nếu ba thành phần đều **bắt buộc** và các sự kiện lỗi có thể giả định độc lập:

\[
A_{\text{system}}=A_1A_2A_3
\]

Với mỗi thành phần đạt **99,9%**:

\[
0{,}999^3 \approx 0{,}997003
\]

Tức **99,7003%**. Đường request có càng nhiều phụ thuộc bắt buộc, availability toàn chuỗi có thể giảm.

### 7.2. Hai bản sao song song

Nếu hai instance độc lập, mỗi instance có availability \(A\), **một instance đủ capacity** và failover hoạt động:

\[
A_{\text{parallel}} = 1-(1-A)^2
\]

Với \(A=0{,}99\), kết quả bằng **99,99%**. Nhưng nếu cả hai Pods chung AZ, lỗi AZ làm chúng cùng hỏng, nên giả định độc lập không còn đúng.

### 7.3. Quorum hai trong ba

Với ba node độc lập, yêu cầu ít nhất hai node:

\[
A_{2/3}=3A^2(1-A)+A^3 = 3A^2-2A^3
\]

Với \(A=0{,}99\), kết quả **99,9702%**. Quorum thật còn chịu ảnh hưởng network partitions, consensus, leader election, dữ liệu và phân bố địa lý.

### 7.4. MTBF/MTTR

Trong mô hình repairable component đơn giản:

\[
A\approx \frac{MTBF}{MTBF+MTTR}
\]

**MTBF** là mean time between failures, **MTTR** là mean time to repair/restore theo định nghĩa được dùng. Giảm số lần hỏng giúp cải thiện độ tin cậy; giảm thời gian phát hiện và khôi phục giúp giảm downtime.

**Cảnh báo:** các công thức là ví dụ toán học có điều kiện, **không dùng để suy ra SLA thực tế** khi các lỗi cùng AZ/region, cấu hình và account có tương quan. Failover có thể cần thời gian, và replica còn lại có thể quá tải.

## 8. Kiến trúc có nhiều replicas nhưng vẫn còn điểm lỗi đơn

Giả sử:

~~~mermaid
flowchart LR
    U["Client"] --> ALB["ALB chỉ AZ A"]
    ALB --> N["1 ACK node"]
    N --> P1["Pod 1"]
    N --> P2["Pod 2"]
    N --> P3["Pod 3"]
    P1 --> R[("RDS Basic")]
    P2 --> R
    P3 --> R
    P1 --> O[("OSS LRS")]
~~~

Các SPOF hoặc rủi ro:

1. Ba Pods chung node → mất node làm mất toàn bộ API.
2. Node và ALB cùng AZ A → mất AZ A làm mất toàn bộ đường phục vụ.
3. RDS Basic không có standby HA như RDS High-availability Edition.
4. OSS LRS bảo vệ trước một số lỗi phần cứng, không đủ bảo đảm khi toàn AZ ngừng.
5. Một GitOps config sai có thể làm cả ba Pods lỗi.
6. Queue/email/purchase dependencies còn phải được phân loại bắt buộc/tùy chọn.
7. Chưa có phương án khi một region hoặc tài khoản bị sự cố.

**Không kết luận mọi ALB logical instance đơn là SPOF.** ALB là managed service có multi-zone architecture; cần kiểm tra instance settings, server groups, health checks và các backend. Tương tự, một endpoint RDS có thể trỏ đến cụm HA; phải kiểm tra edition và placement.

## 9. Thiết kế multi-AZ chịu mất một AZ

Một cải tiến có thể gồm:

- ALB cấu hình hai hoặc nhiều AZ theo khả năng của region.
- ACK node pools ở vSwitches thuộc AZ khác nhau, có khả năng phân bố cân bằng.
- checkout-api replicas được phân tán theo hostname và zone.
- Capacity dự phòng để một AZ còn đủ sức phục vụ khi AZ còn lại lỗi.
- RDS High-availability/Cluster Edition với primary/standby theo AZ phù hợp.
- OSS ZRS ở region/storage class hỗ trợ nếu yêu cầu chịu mất AZ.
- Messaging và cache có HA/capacity riêng, không tự giả định cùng khả năng với ECS.
- Secret/IAM/DNS/GitOps/ACR có đường phục hồi và thay đổi được kiểm soát.
- Backup/PITR và DR region riêng cho lỗi không thể giải quyết bằng HA.

~~~mermaid
flowchart TD
    U["Users"] --> ALB["ALB multi-zone"]
    ALB --> A["AZ A: ACK nodes / checkout Pods"]
    ALB --> B["AZ B: ACK nodes / checkout Pods"]
    A --> DB["RDS multi-zone HA"]
    B --> DB
    A --> OSS["OSS ZRS trong region"]
    B --> OSS
    A --> Q["Durable queue + outbox"]
    B --> Q
    DB --> BACKUP["PITR/Backup + DR plan"]
~~~

Một hệ thống **không đạt mục tiêu chịu mất AZ** nếu một AZ vẫn phụ thuộc duy nhất vào thành phần khác nằm ở AZ bị mất, hoặc AZ còn lại thiếu network/capacity/permission.

## 10. ECS: host-level isolation và deployment sets

Alibaba Cloud ECS có **deployment sets** để điều khiển placement của instances trên physical hosts/racks/switches theo chiến lược high availability hoặc low latency, tùy instance family và zone được hỗ trợ.

- Spread qua host/rack giúp giảm nguy cơ lỗi phần cứng chung trong AZ.
- Spread qua AZ giúp giảm nguy cơ lỗi toàn một AZ.
- Yêu cầu placement càng nghiêm, có thể càng khó cấp đủ capacity ở AZ/instance family cụ thể.
- Một instance type không hỗ trợ deployment set strategy phải có lựa chọn khác.

[Tài liệu ECS deployment sets](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-43).

### 10.1. Checklist ECS

| Câu hỏi | Vì sao quan trọng |
|---|---|
| Có mấy instances và AZ nào? | Biết miền lỗi thực tế |
| Những instance cùng host/rack không? | Phát hiện lỗi phần cứng chung |
| Autoscaling có thể tạo instance ở AZ còn lại? | Bảo đảm capacity phục hồi |
| Security Group/role có đúng cho instance mới? | Tránh instance được tạo nhưng không phục vụ được |
| Có image/snapshot/IaC và backup dữ liệu không? | Giảm thời gian tái tạo |
| Local disk chứa state quan trọng không? | Tránh mất dữ liệu khi host chết |
| ALB health checks có gỡ instance không khỏe? | Giảm lỗi tới người dùng |

## 11. ACK: phân phối Pods theo failure domain

### 11.1. Deployment replicas không phải topology guarantee

Replicas: 3 biểu thị mong muốn ba Pod hoạt động, **không bảo đảm** chúng ở ba AZ hay ba nodes. ACK hỗ trợ multi-zone node pools và node topology labels; kết hợp với scheduler topology spread constraints có thể cải thiện phân bố.

Thông thường node có:

- **kubernetes.io/hostname** — phân biệt node.
- **topology.kubernetes.io/zone** — phân biệt availability zone.
- **topology.kubernetes.io/region** — phân biệt region.

[Tài liệu ACK cluster HA](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-high-availability-architecture-recommend-configuration).

### 11.2. Deployment YAML minh họa

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: checkout-api
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: checkout-api
      containers:
        - name: checkout-api
          image: registry.example.com/team/checkout-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
~~~

**Giới hạn của ví dụ:**

1. Image digest và domain là placeholder, phải thay bằng artifact thật.
2. Node pools phải có hai AZ với node labels đúng và đủ CPU/memory.
3. Nếu chỉ có một AZ đủ điều kiện, DoNotSchedule có thể khiến Pods Pending.
4. Theo hai AZ, bốn replicas có thể được chia 2–2. Khi một AZ mất, còn hai Pods, nên **hai Pods còn lại phải có đủ capacity** nếu yêu cầu là không giảm throughput.
5. Soft hostname spread không bảo đảm mỗi Pod khác node; muốn hard isolation phải đánh giá thêm pod anti-affinity hoặc DoNotSchedule.
6. Readiness/liveness chỉ hoạt động nếu Spring Boot Actuator được cài và bật probes.
7. Readiness nên xác nhận khả năng xử lý request; liveness không nên restart mọi Pod chỉ vì DB ngừng ngắn hạn.
8. Resource requests/limits, quota và rolling update strategy phải được hiệu chỉnh theo tải thực tế.

### 11.3. Pod anti-affinity

Pod anti-affinity giúp ưu tiên hoặc bắt buộc không đặt các Pod giống nhau lên cùng node/zone. **requiredDuringSchedulingIgnoredDuringExecution** có thể khiến Pod Pending khi thiếu eligible nodes; **preferredDuringSchedulingIgnoredDuringExecution** không bảo đảm kết quả tuyệt đối.

Đừng dùng hard anti-affinity theo zone với ba replicas trong khi chỉ có hai zones eligible nếu mục tiêu là ba Pods đều Ready: replica thứ ba có thể không schedule được.

### 11.4. PodDisruptionBudget

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api-pdb
  namespace: checkout
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: checkout-api
~~~

Với bốn Pods, PDB muốn tối thiểu ba Pods available khi thực hiện **voluntary evictions** tuân theo Eviction API, ví dụ một số thao tác drain node. **PDB không chống được mất điện, lỗi AZ hoặc node đột ngột chết**. Khi mất AZ khiến hai Pods mất, PDB vẫn không thể giữ ba Pods.

Nếu PDB quá chặt, vận hành/drain/upgrade có thể bị chặn lâu. Phải cân bằng với rollout strategy và đủ capacity.

### 11.5. Autoscaling và giới hạn quota

HPA/cluster autoscaler không tự giải quyết mọi sự cố:

- Không đủ IP ở vSwitch → Pod/ENI không cấp được.
- AZ lành không đủ vCPU quota hoặc instance types → node không tạo được.
- Registry ACR inaccessible → image mới không pull được.
- RDS connection limit đầy → thêm Pod làm lỗi nặng hơn.
- Metrics pipeline không còn hoạt động → HPA ra quyết định kém.
- Scale-out mất thời gian lâu hơn RTO.

Để chịu mất AZ, cần **headroom đã đo**, không chỉ một rule autoscaling chưa từng được diễn tập.

## 12. ALB: multi-zone, health checks và giới hạn

Alibaba Cloud Application Load Balancer hỗ trợ multi-zone. Khi region hỗ trợ nhiều AZ, tài liệu khuyến nghị cấu hình ít nhất hai AZ để tăng availability; các vSwitches phải tương ứng với AZ được chọn. [ALB overview](https://www.alibabacloud.com/help/en/slb/application-load-balancer/what-is-alb).

Một review ALB:

1. Instance thực sự bật hai AZ hay chỉ một?
2. Đã cấp đủ IP trong mỗi ALB vSwitch?
3. Server groups có backend ở các AZ lành?
4. Health checks đúng port/path, timeout, thresholds?
5. Security Group cho phép probe/traffic theo topology?
6. Có session stickiness làm traffic dồn vào backend không?
7. Khi một AZ mất, các backend còn lại có đủ RPS không?
8. Có đo 5xx/latency ở ALB và checkout business SLI không?

### 12.1. Health check không thay business health

Ứng dụng có thể trả 200 tại một đường health nhưng vẫn không commit được orders. Vì thế dùng cả **readiness** và **business SLI**.

Đặc tính quan trọng theo tài liệu ALB: khi tất cả backend trong một server group bị coi unhealthy, ALB có thể **tiếp tục forward request theo thuật toán (fail-open)** thay vì từ chối toàn bộ. Không giả định mọi request tự động bị loại khi toàn bộ backend unhealthy. [ALB Health Checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check).

## 13. RDS: điểm lỗi đơn ở đường ghi dữ liệu

RDS là managed service, nhưng availability phụ thuộc **engine, edition và topology**. Ví dụ RDS MySQL:

- **Basic Edition** không có standby high-availability như HA edition.
- **High-availability Edition** có primary/secondary; có thể single-zone hoặc multi-zone.
- **Cluster Edition** có mô hình cluster và khả năng đọc riêng, tùy phiên bản/engine.
- Multi-zone primary/secondary giúp chịu lỗi AZ tốt hơn single-zone.
- Khi switchover, kết nối DB có thể bị đóng và ứng dụng phải reconnect.

[Tài liệu RDS high availability](https://www.alibabacloud.com/help/en/rds/product-overview/high-availability-and-disaster-recovery), [RDS MySQL HA edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition).

### 13.1. Rà soát RDS

| Thiết kế | Rủi ro | Biện pháp |
|---|---|---|
| Một RDS Basic instance | Lỗi instance/AZ ảnh hưởng writes | HA edition và DR theo BIA |
| HA nhưng cùng AZ | Chịu lỗi host, chưa bảo vệ toàn AZ | Primary/secondary khác AZ |
| Có read replica | Replica read-only không tự là write standby | Xem topology/failover semantics |
| App pin IP primary | Sau failover app không reconnect | Dùng endpoint phù hợp và connection handling |
| Quá nhiều DB connections | Mở rộng Pods gây quá tải DB | Pool sizing, limits, monitoring |
| Cùng một DB password lộ/thu hồi | Nhiều services lỗi cùng lúc | Secrets governance, scoped identity |
| Replication nhưng không backup | Lỗi logic lan sang standby | PITR, retention, restore drill |

### 13.2. Xử lý kết nối Java

Khi RDS failover, dùng connection pool có timeout/validation phù hợp, retry có giới hạn với các thao tác idempotent, và kiểm tra transaction semantics. Không retry mù các giao dịch thanh toán hay order creation khi chưa có idempotency key.

Ví dụ Spring Boot YAML, với dữ liệu môi trường đã được cấp an toàn:

~~~yaml
spring:
  datasource:
    url: jdbc:mysql://db.example.internal:3306/orders
    username: app_user
    password: PLACEHOLDER_FROM_SECRET_MANAGER
    hikari:
      maximum-pool-size: 15
      connection-timeout: 3000
      validation-timeout: 1000
~~~

Các chuỗi chỉ là placeholder. **Không lưu password trong source**; triển khai thực phải nạp từ secret store/identity và cấu hình environment chính xác. Các giá trị pool và timeout phải điều chỉnh theo workload/RDS instance limits.

RDS HA giúp giảm gián đoạn do primary lỗi nhưng **không thay backup/PITR**. Một DELETE sai hoặc migration hỏng có thể replicate sang secondary.

## 14. OSS: LRS, ZRS và DR region

Với Object Storage Service:

- **LRS (Locally Redundant Storage):** dữ liệu được nhân bản trên các thiết bị trong một AZ; phù hợp chịu lỗi thiết bị nhưng không bảo đảm truy cập nếu AZ mất.
- **ZRS (Zone-Redundant Storage):** dữ liệu phân tán giữa các AZ trong một region hỗ trợ; chịu lỗi AZ tốt hơn.
- **CRR (Cross-Region Replication):** sao chép giữa regions cho kịch bản DR region, có replication lag và không thay backup history/versioning.

[Tài liệu OSS Storage Redundancy](https://www.alibabacloud.com/help/en/oss/user-guide/overview-of-storage-redundancy-types/).

Ví dụ checkout Pods và RDS đã multi-zone, nhưng hóa đơn ở bucket OSS LRS thuộc failure domain của AZ A. Nếu AZ A ngừng, chức năng tải hóa đơn vẫn có thể hỏng dù application còn hoạt động ở AZ B.

**Durability khác availability:** data copies có thể còn nguyên nhưng dịch vụ tạm không truy cập được. Đồng thời ZRS/CRR không thay thế versioning và backup khi dữ liệu bị ghi đè/xóa nhầm.

## 15. VPC, NAT, DNS và đường đi mạng

Những lỗi ít dễ thấy:

- Hai vSwitch nhưng cùng một AZ.
- ALB multi-zone nhưng backend chạy cùng một AZ.
- vSwitch CIDR cạn IP khi autoscaler tạo Pod mới.
- Một Security Group rule chung chặn mọi backend.
- Một egress proxy/NAT path không có phương án dự phòng phù hợp.
- DNS record, domain registrar hoặc TLS certificate lỗi.
- Một third-party allowlist IP chỉ nhận egress từ AZ chính.

### 15.1. Kiểm tra traffic path

~~~text
Client -> DNS -> ALB/WAF -> ACK service -> RDS/OSS/Queue
               |
               +-> health checks
ACK Pod -> RAM/STS/KMS -> credentials
ACK Pod -> DNS/NAT/private endpoints -> ACR/External APIs
~~~

Đánh giá mỗi bước về lỗi một thành phần, một AZ, region và cấu hình chung.

Managed NAT/ALB/DNS có thể có HA nội bộ; đừng kết luận chúng là SPOF vật lý chỉ từ số resource logical. Cần xem **cam kết/dạng HA thực tế, phụ thuộc route và access model**.

### 15.2. DNS failover có thời gian thực

DNS failover có thể cần thời gian do TTL/cache/client behavior; không tự động tức thời khi đổi record. Khi chuyển region, còn cần xác minh dữ liệu ở region đích nhất quán và không có hai writers gây split-brain.

## 16. RAM, KMS, control plane và common-mode failure

Một số SPOF logic quan trọng:

| Thành phần | Kịch bản | Hậu quả |
|---|---|---|
| RAM role | Policy bị đổi khiến tất cả Pods mất quyền OSS | Nhiều AZ cùng lỗi |
| STS token | Không refresh được credential | Ứng dụng dừng khi credential hết hạn |
| KMS key | Key bị vô hiệu hóa hoặc mất quyền decrypt | Secrets và dữ liệu mã hóa không dùng được |
| IdP | Token validation/issuer không truy cập được | Đăng nhập/auth lỗi hàng loạt |
| CI/CD | Bad image deploy tới mọi AZ | Common-mode software failure |
| GitOps | Sai config đồng bộ tất cả namespaces | Toàn hệ thống hỏng |
| DNS/Certificate | Expired cert hoặc DNS sai | Client không vào được |
| ACR | Không pull được khi node mới được tạo | Giảm recovery/scaling capacity |
| Operations | Chỉ một người biết cách restore | MTTR tăng khi người đó vắng mặt |

Phải phân biệt **data plane** đang xử lý request và **control plane** tạo/đổi tài nguyên. Một control-plane outage có thể không làm Pods đang chạy chết ngay nhưng khiến hệ thống không thể heal, scale hoặc đổi routing.

Để giảm correlated risk:

- RAM roles và secrets theo least privilege.
- Quy trình rotate key/cert đã thử, không đổi đồng loạt thiếu guardrails.
- Tách quyền deploy và sửa audit/config ở những nơi thích hợp.
- Phased rollout, canary, code review và IaC change sets.
- Break-glass access có audit và hơn một operator được đào tạo.
- Kiểm tra recovery graph thay vì chỉ current traffic graph.

## 17. Queue và phụ thuộc bất đồng bộ

Queue có thể giúp **giảm coupling**, nhưng vẫn có fault domains riêng:

- Dịch vụ queue có HA theo edition/scope lỗi cần bảo vệ không?
- Producer có cần queue success trước khi xác nhận order?
- Event có lưu bền vững, TTL/retention, DLQ?
- Consumer replicas có phân bố qua AZ?
- Retry có gây trùng hóa đơn hoặc thanh toán?
- Khi queue lỗi, app có thể ghi outbox rồi phát lại không?
- Có metrics queue age/backlog/consumer errors không?

### 17.1. Transactional outbox

~~~text
POST /orders
  -> DB transaction:
      insert orders
      insert outbox_events (eventId, orderId, type)
  -> commit
  -> trả xác nhận đặt hàng

Worker:
  -> đọc outbox chưa phát
  -> gửi event với eventId bất biến
  -> đánh dấu đã phát
  -> consumer xử lý idempotent
~~~

Cách này giúp checkout không phải chờ broker ngay lúc commit. Nhưng cần idempotency và reconciliation; **không tự bảo đảm exactly-once end-to-end** khi worker retry.

## 18. Cô lập lỗi ở Java: timeout, retry, circuit breaker

### 18.1. Timeout

Nếu inventory service bị chậm, không để vô hạn số request checkout giữ threads và connections. Đặt connection/read/request timeouts với ngân sách tổng hợp theo SLO.

### 18.2. Retry có giới hạn

Dùng backoff+jitter và chỉ retry cho thao tác có thể lặp an toàn. Nếu gateway, service, SDK và DB driver đều retry ba lần, một request có thể tạo rất nhiều truy cập downstream (**retry amplification**), làm sự cố nhỏ thành outage lớn.

### 18.3. Circuit breaker và bulkhead

Circuit breaker tạm ngắt gọi một dependency đang lỗi để giảm áp lực. Bulkhead tách thread pools/concurrency để lỗi inventory không làm nghẽn auth/catalog. Khi dependency phục hồi, hệ thống phải mở lại có kiểm soát.

Ví dụ Resilience4j, chỉ có tác dụng khi ứng dụng đã tích hợp module/decorator phù hợp:

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      inventoryClient:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        waitDurationInOpenState: 10s
  retry:
    instances:
      inventoryClient:
        maxAttempts: 3
        waitDuration: 200ms
~~~

Các ngưỡng là ví dụ, cần đo theo traffic và lỗi thật. Circuit breaker **không tạo database thay thế**. Nếu order phải commit vào RDS, fallback không được giả vờ thành công khi chưa lưu dữ liệu.

### 18.4. Readiness và liveness

- Readiness xác định có nên nhận traffic mới.
- Liveness xác định process bị hỏng cần restart.
- Startup probe giúp ứng dụng khởi động lâu.
- Graceful shutdown tránh cắt request đang xử lý.

**Đừng để liveness phụ thuộc quá trực tiếp vào DB availability.** Khi DB chậm trong vài giây, mọi Pods có thể cùng restart, khiến sự cố thêm nghiêm trọng.

## 19. Capacity N-1 sau khi một AZ lỗi

Multi-AZ chỉ có ý nghĩa nếu phần còn lại đủ năng lực.

Ví dụ tổng tải là **1.000 requests/giây**:

- Bình thường AZ A phục vụ 500 RPS, AZ B phục vụ 500 RPS.
- Nếu mỗi AZ chỉ chịu được 650 RPS thì khi mất AZ A, B thiếu 350 RPS.
- Hệ thống còn Pod và ALB “healthy” nhưng có thể trả 429/5xx vì quá tải.
- Muốn chịu trọn 1.000 RPS khi mất một AZ, AZ B phải có capacity sẵn hoặc mở rộng kịp SLO.

Với ba AZ chia đều, khi mất một AZ, mỗi AZ còn lại từ 1/3 tổng tải phải lên 1/2 tổng tải, tức tăng **50% so với lượng tải bình thường ở từng AZ**, theo giả định phân bố đồng đều.

Cần kiểm tra cả:

- Node vCPU/memory, Pod resource requests và image pull.
- vSwitch IP addresses, ENI và quota.
- NAT/ALB network throughput.
- RDS max connections và DB throughput.
- Queue consumers, backlog và storage write capacity.
- Thời gian autoscaling so với RTO và peak traffic.

**N-1 là yêu cầu vận hành**, không chỉ một phép cộng resource count.

## 20. Khi nào tự động failover, khi nào cần thủ công?

Tự động failover hữu ích khi đã xác định rõ failure mode, backup/replica nhất quán, capacity đủ và cơ chế tránh split-brain.

Cần cân nhắc phê duyệt/kiểm tra thủ công khi:

- Dữ liệu bị corrupt hoặc ransomware có thể lan sang replica.
- Không biết nguồn dữ liệu nào authoritative.
- Cross-region failover có thể vi phạm data residency.
- Payment transactions cần đối soát.
- Hai regions có thể cùng nhận write.
- IAM/control plane đang ở trạng thái không đáng tin.

**HA không thay backup/PITR.** Replication có thể đồng bộ thao tác xóa sai ngay lập tức; backup với retention và game day cần xử lý các failure mode logic.

## 21. Phân tích điểm lỗi đơn theo từng thành phần

| ID | Thành phần | Failure domain | Kịch bản | Phương án | Bằng chứng |
|---|---|---|---|---|---|
| FD-01 | Checkout Pods | Node | Tất cả replicas cùng node | Topology spread/anti-affinity | Pod placement |
| FD-02 | ACK nodes | AZ | Chỉ có node pool một zone | Multi-zone node pools | Node topology |
| FD-03 | ALB | AZ/edge | Single-zone hoặc backend dồn một AZ | Multi-zone ALB và backend | ALB/server group config |
| FD-04 | RDS | Instance/AZ | Basic hoặc HA same-zone | HA multi-zone + reconnect | RDS config + failover test |
| FD-05 | OSS | AZ/region | LRS không đủ cho AZ outage | ZRS, CRR/backup theo BIA | Bucket redundancy |
| FD-06 | Queue | Shared service | Producer bị block khi broker lỗi | Outbox, durable queue, DLQ | Replay test |
| FD-07 | ACR | Recovery | New Pods không pull được | Network+permission+retention | Scale-out smoke test |
| FD-08 | RAM/KMS | Logic/account | Key/policy thay sai | Governance, separation, rotation | Audit/test |
| FD-09 | Network/DNS | Route/config | Sai CNAME/SG/NAT | Phased change, synthetic | Routing test |
| FD-10 | Inventory API | Microservice | Lỗi lan sang checkout threads | Timeout, circuit breaker | Latency injection |
| FD-11 | CI/CD | Global release | Bad image rollout all AZ | Canary/phased deployment | Rollback drill |
| FD-12 | External payment | Third party | Provider outage | Business fallback/manual flow | Provider failure simulation |
| FD-13 | Human operator | Process | Chỉ một người có DR access | Runbook, training, break-glass | Game day |
| FD-14 | Logs/metrics | Monitoring | Không phát hiện lỗi AZ | Multi-source alert + no-data | Alert test |
| FD-15 | Business data | Logical | Delete nhầm replicate mọi nơi | PITR/versioning/backup | Restore drill |

Một risk register nên gắn thêm owner, severity, số người dùng bị ảnh hưởng, thời hạn và kết quả retest. Không chỉ ghi “HA enabled”.

## 22. Giới hạn blast radius của thay đổi

Các nguyên nhân chung có thể làm cả hệ thống hỏng mặc dù phần cứng trải rộng:

- Deploy một image lỗi lên mọi AZ đồng thời.
- Dùng một migration xóa cột mà mọi service đang cần.
- Thay RAM policy làm tất cả Pods mất quyền.
- Đổi NetworkPolicy khiến toàn bộ traffic health check bị chặn.
- Xoay KMS key hoặc chứng chỉ chưa chuẩn bị client compatibility.

Biện pháp:

1. **Canary deployment:** thử một cohort nhỏ, quan sát SLI trước mở rộng.
2. **Phased AZ rollout:** không cập nhật cùng lúc toàn bộ zones.
3. **Blue/green hoặc gradual traffic shift:** có đường quay lại được kiểm chứng.
4. **Feature flag có kill switch:** giảm blast radius logic.
5. **IaC/ROS change review:** xem trước thay đổi tài nguyên, quyền và network.
6. **Expand–migrate–contract** cho database schema để image cũ còn tương thích.
7. **Runbook rollback:** ghi rõ phần nào có thể revert và phần nào cần phục hồi dữ liệu riêng.

Rollback image GitOps **không tự rollback** RDS migration, queue state hay file OSS đã ghi đè.

## 23. Observability theo miền lỗi

| SLI/metric | Phát hiện gì? |
|---|---|
| Checkout business success ratio | Người dùng vẫn đặt hàng thành công? |
| 5xx/latency phân theo AZ/region | Lỗi cục bộ hay lan rộng? |
| ALB healthy targets | Còn bao nhiêu backend có thể nhận traffic? |
| Pod Ready/Pending theo zone | Replicas phân bố và schedule được? |
| Node CPU/memory/ENI/IP pressure | AZ còn lại còn headroom? |
| RDS switchover/DB connection errors | App có chịu được DB failover? |
| OSS object access errors/latency | Tài liệu còn truy cập được? |
| Queue lag/DLQ/retry rate | Sự kiện có đang tồn đọng? |
| ACR image pull errors | Cluster có phục hồi được sau node failure? |
| STS/KMS errors | Credential/key có trở thành nguyên nhân chung? |
| DNS/TLS synthetic journeys | Client ngoài thật có vào được? |
| Telemetry completeness | Có mất metrics từ một AZ không? |

**No data không đồng nghĩa Healthy.** Khi AZ mất, chính scraper hoặc log collector của AZ có thể ngừng gửi dữ liệu. Dashboard cần phân biệt lỗi người dùng, không có traffic và mất telemetry.

Mức alert nên theo **tác động người dùng/SLO burn rate**, kết hợp infrastructure alerts để điều tra. Metric labels tránh orderId/customerId/traceId có cardinality cao; logs và traces dùng những ID này để tìm chi tiết khi cần.

## 24. Game day để xác minh chịu lỗi

### 24.1. Quy tắc an toàn

Chỉ thực hiện fault injection trên **staging/lab được phê duyệt**, có traffic test và dữ liệu không nhạy cảm. Không cố tình phá AZ thật, xóa production DB, vô hiệu hóa KMS key đang dùng hoặc tấn công dịch vụ bên thứ ba.

Mỗi test có:

- Failure scenario và phạm vi.
- Mức tải test, SLI/SLO, RTO/RPO kỳ vọng.
- Người phụ trách, kênh liên lạc, cách dừng và rollback.
- Cách tạo lỗi, dữ liệu/thành phần được phép ảnh hưởng.
- Thời điểm bắt đầu/kết thúc theo UTC.
- Kết quả thực đo và bằng chứng.
- Finding, remediation và retest.

### 24.2. Ma trận test

| Kịch bản | Thử trên lab | Điều cần xác nhận |
|---|---|---|
| Một Pod crash | Delete một Pod test | Deployment tự phục hồi, SLI phù hợp |
| Một node drain | Drain node test có kiểm soát | Pods reschedule, PDB và capacity |
| Mất capacity một AZ | Cô lập pool lab hoặc scheduling tương đương | AZ còn lại vẫn phục vụ mục tiêu |
| Inventory API bị chậm | Latency injection test | Timeout/circuit breaker, không nghẽn request pool |
| RDS failover | Switchover có phê duyệt | Java reconnect, transaction consistent |
| ACR unreachable | Mô phỏng fail pull | Pods cũ chạy, scale-out failure được alert |
| Queue consumer down | Dừng worker test | Outbox/DLQ giữ event, idempotency khi replay |
| Bad deployment | Canary image lỗi trong lab | Tự dừng/revert theo guardrail |
| Restore dữ liệu | Khôi phục RDS/OSS lab | RPO/RTO, data integrity đúng |

### 24.3. Báo cáo test

~~~yaml
experimentId: FD-CHECKOUT-EXAMPLE
environment: staging
service: checkout-api
scenario: single-node-unavailable
scope:
  zone: example-zone-a
  loadRps: 300
targets:
  recoveryMinutes: 3
  noConfirmedLostOrders: true
measurements:
  newPodReadySeconds: 80
  peakErrorRatioPercent: 0.2
  lostCommittedOrders: 0
result: PASS_FOR_TESTED_SCOPE_ONLY
owner: platform-team
notes: "Ví dụ minh họa, không phải kết quả thử thật."
~~~

“Pod đã được tạo lại” chỉ là **một** tín hiệu. Phải kiểm tra business requests, dữ liệu bị mất/trùng, lỗi 5xx, latency và thời gian phục hồi.

## 25. Bài thực hành: cải tiến checkout từ single-AZ thành multi-AZ

**Bài toán giả định:** checkout-api có ba Pods trên một ACK node ở AZ A; ALB chỉ dùng vSwitch A; RDS Basic, OSS LRS, một queue và một registry ACR. Tải bình thường 1.000 RPS.

### Nhiệm vụ A — Vẽ graph và nhận diện SPOF

Vẽ serving graph và recovery graph. Liệt kê ít nhất bảy failure modes. Với mỗi mode ghi:

~~~text
Failure domain:
User journey impacted:
Single cause / correlated causes:
Blast radius:
Existing controls:
Target SLI/RTO/RPO:
Mitigation:
Owner:
Validation test:
~~~

### Nhiệm vụ B — Đề xuất thiết kế

- ALB multi-zone với backend targets qua AZ A/B.
- ACK node pools qua hai AZ, workload topology spread và PDB.
- RDS multi-zone HA nếu BIA yêu cầu ghi DB khi mất AZ.
- OSS ZRS ở region hỗ trợ, có backup/versioning theo rủi ro dữ liệu.
- Queue/outbox, timeout, retry, idempotency và phân tách workload.
- RAM/KMS, DNS/NAT, ACR, GitOps và capacity recovery path.
- Theo dõi SLI/SLO theo region/AZ và nguồn synthetic.

### Nhiệm vụ C — Kiểm tra placement trên ACK

~~~bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n checkout get pods -o wide
kubectl -n checkout get deployment checkout-api -o yaml
kubectl -n checkout get pdb
kubectl -n checkout get events --sort-by=.lastTimestamp
~~~

Chạy chỉ trong cluster được cấp quyền, không xuất secrets hoặc nội dung configuration nhạy cảm vào báo cáo.

### Nhiệm vụ D — Tính availability

Với hai thành phần nối tiếp độc lập có availability 99,9% và 99,95%:

\[
A=0{,}999 \times 0{,}9995 = 0{,}9985005
\]

Tương đương **99,85005%** trong mô hình giả định. Giải thích vì sao chỉ tăng Pod replicas không khắc phục được độ sẵn sàng của RDS hoặc DNS.

### Nhiệm vụ E — Tính N-1 capacity

Giả sử hai AZ, mỗi AZ có capacity tối đa 650 RPS và bình thường chia đều 500 RPS. Khi mất AZ A, B không đủ phục vụ 1.000 RPS, thiếu 350 RPS. Đề xuất capacity hoặc mức degrade có thể chấp nhận được.

### Nhiệm vụ F — Chạy một thử nghiệm

Trên staging, dừng một Pod hoặc drain node test, đo:

1. Số request lỗi và error ratio.
2. Thời gian Pod mới Ready.
3. Traffic cân bằng và capacity node còn lại.
4. DB/queue connectivity.
5. Không có mất hoặc nhân đôi giao dịch.
6. Recovery time và điều kiện PASS/FAIL.

### Nhiệm vụ G — Tạo báo cáo

~~~yaml
assessment: failure-domain-checkout
environment: staging
service: checkout-api
findings:
  - id: FD-01
    failureDomain: node
    issue: all replicas on one node
    mitigation: topology-spread-across-nodes-and-zones
    owner: platform
  - id: FD-02
    failureDomain: database-az
    issue: no verified multi-zone write availability
    mitigation: evaluate-rds-ha-multi-zone-and-restore
    owner: dba
  - id: FD-03
    failureDomain: capacity
    issue: surviving-zone-only-650-rps-vs-1000-rps-required
    mitigation: increase-warm-capacity-or-approve-degraded-mode
    owner: sre
decision: NEEDS_REVIEW
notes: "Dữ liệu minh họa."
~~~

**Tiêu chí nghiệm thu:** graph đầy đủ, rủi ro có owner và evidence, hiểu đúng SPOF/failure domain, tính availability có giả định, capacity N-1 đủ, kiến trúc theo khả năng thực của Alibaba Cloud và có một game day được phép.

## 26. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Ba Pods cùng node được gọi là HA | Một node vẫn làm mất toàn bộ | Spread theo host/AZ |
| ALB multi-zone nhưng backend single-zone | AZ backend là SPOF | Kiểm tra server group topology |
| RDS HA cùng AZ được xem là cross-AZ | Vẫn rủi ro AZ failure | Kiểm tra primary/secondary zones |
| OSS có nhiều bản sao được coi là multi-region | LRS/ZRS không tự bảo vệ mất region | CRR/DR khi BIA yêu cầu |
| Read replica bị coi là writable standby | Write path không được bảo vệ | Phân biệt RDS editions và failover |
| Có replica nhưng không đủ capacity | Traffic overload khi mất AZ | N-1 load test |
| PDB được hiểu là chống AZ failure | Involuntary failure không bị PDB ngăn | Topology/capacity |
| Liveness phụ thuộc trực tiếp DB | DB lag gây restart storm | Thiết kế probe đúng |
| Retry quá nhiều tầng | Khuếch đại lỗi downstream | Budgets, backoff, circuit breaker |
| Bad release deploy mọi zone | Common-mode software outage | Canary/phased rollout |
| Replication được dùng thay backup | Xóa nhầm cũng replicate | PITR/versioning/restore drills |
| RTO tính lúc restore DB xong | Người dùng vẫn chưa dùng được | End-to-end recovery criterion |
| Một RAM role có quyền toàn bộ | Credential/policy gây lỗi diện rộng | Least privilege và tách scope |
| Metrics AZ mất nhưng dashboard vẫn xanh | Không phát hiện lỗi thật | No-data + synthetic monitoring |
| DR runbook chỉ một người biết | Tăng MTTR | Game day và cross-training |

## 27. Checklist trước khi phát hành

| Nhóm | Cần chứng minh |
|---|---|
| Business | User journeys, SLO, BIA, RTO/RPO có owner |
| Inventory | Mọi dependency được gắn fault domain |
| ECS/ACK | Nodes/Pods phân tán đúng AZ/host |
| Capacity | Mất một AZ còn throughput theo mục tiêu |
| ALB | Multi-zone, backend distribution, health checks |
| RDS | HA edition/topology, reconnect, backup/PITR |
| OSS | LRS/ZRS/CRR chọn theo failure scenario |
| Queue | Durable outbox/replay/idempotency |
| Network/DNS | Routing, egress, certificate và failover paths |
| RAM/KMS | Quyền/key lifecycle, break-glass recovery |
| CI/CD | Phased rollout và rollback được diễn tập |
| Monitoring | SLI theo AZ/region, no-data, synthetic |
| Security | Blast radius quyền và dữ liệu được giới hạn |
| DR | Kịch bản mất region và restore riêng khi cần |
| Testing | Game day lab có actual results |
| Cost | Dự phòng không vượt mức rủi ro/giá trị được duyệt |
| Governance | Findings, risk owner, retest dates |

## 28. Câu hỏi tự kiểm tra

1. Failure domain khác SPOF ở điểm nào?
2. Ba Pods trên một node có chịu được lỗi node không?
3. Multi-AZ có chống mất toàn region không?
4. Vì sao bad config có thể làm các replicas ở AZ khác nhau cùng hỏng?
5. Một cut set gồm một lỗi có ý nghĩa gì?
6. Với hai bản sao độc lập 99% và một bản sao đủ tải, availability song song là bao nhiêu?
7. Hệ thống có ba phụ thuộc bắt buộc 99,9%, availability theo mô hình độc lập là bao nhiêu?
8. PDB áp dụng voluntary hay involuntary disruptions?
9. Khi DoNotSchedule với zone spread nhưng chỉ một zone eligible, điều gì có thể xảy ra?
10. Vì sao ALB multi-zone không tự bảo đảm backend multi-zone?
11. ALB làm gì nếu tất cả backend đều unhealthy theo cơ chế fail-open?
12. Vì sao RDS HA same-zone khác RDS HA multi-zone?
13. Khi RDS switchover, Java cần xử lý gì?
14. OSS ZRS bảo vệ failure domain nào? Có thay versioning không?
15. Vì sao ACR là dependency recovery dù Pods đang chạy vẫn phục vụ?
16. Một KMS key bị disable có thể gây lỗi toàn hệ thống thế nào?
17. Transactional outbox giảm SPOF của event broker như thế nào?
18. Retry amplification nguy hiểm ra sao?
19. Một AZ đủ 650 RPS có thể gánh tổng 1.000 RPS khi AZ kia chết không?
20. Khi mất telemetry của một AZ, dashboard nên thể hiện gì?
21. Vì sao auto failover cross-region cần xét split-brain?
22. SLO có thay RPO/RTO không?
23. Chỉ một người có quyền restore có phải là SPOF vận hành?
24. Chỉ có backup nhưng chưa restore test đã chứng minh recovery chưa?

## 29. Kết luận

**Phân tích failure domain** tìm những thành phần có thể cùng hỏng vì một nguyên nhân. **Phân tích SPOF** tìm những điều kiện lỗi đơn khiến một hành trình quan trọng mất chức năng. Hai việc cần được thực hiện từ đường đi của người dùng, không chỉ từ số instances trên console.

Với Alibaba Cloud, phương án thực tế là kết hợp ECS/ACK placement theo host/AZ, ALB multi-zone và backend health, RDS HA phù hợp, OSS redundancy theo phạm vi sự cố, capacity N-1, bảo vệ IAM/KMS/DNS/ACR và thiết kế ứng dụng có timeout, idempotency, rollback. Khi mục tiêu cần chịu mất region hoặc lỗi dữ liệu logic, phải bổ sung **DR/backup/PITR**, không dựa vào HA multi-zone.

Kiến trúc đáng tin cậy là kiến trúc đã **diễn tập sự cố có kiểm soát** và có bằng chứng người dùng tiếp tục được phục vụ ở mức đã cam kết.

## Tài liệu tham khảo

1. [Alibaba Cloud ECS — Regions and zones](https://www.alibabacloud.com/help/en/ecs/user-guide/regions-and-zones): phân biệt region, AZ và fault isolation.
2. [Alibaba Cloud ECS — Deployment sets](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-43): phân tán host/rack/switch.
3. [Alibaba Cloud ACK — Cluster high-availability architecture](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-high-availability-architecture-recommend-configuration): multi-zone nodes, topology labels.
4. [Alibaba Cloud ALB — Overview](https://www.alibabacloud.com/help/en/slb/application-load-balancer/what-is-alb): multi-zone ALB.
5. [Alibaba Cloud ALB — Create/manage instances](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances): zone và vSwitch planning.
6. [Alibaba Cloud ALB — Health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check): backend health và fail-open.
7. [Alibaba Cloud RDS — High availability and DR](https://www.alibabacloud.com/help/en/rds/product-overview/high-availability-and-disaster-recovery): topology RDS.
8. [Alibaba Cloud RDS MySQL — High-availability Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition): primary/secondary, failover.
9. [Alibaba Cloud RDS MySQL — Disaster recovery](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/instance-disaster-recovery): multi-zone và cross-region.
10. [Alibaba Cloud OSS — Storage redundancy](https://www.alibabacloud.com/help/en/oss/user-guide/overview-of-storage-redundancy-types/): LRS/ZRS.
11. [Alibaba Cloud OSS — Data protection overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview): versioning, backup và cross-region replication.
12. [Kubernetes — Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): scheduler distribution.
13. [Kubernetes — PodDisruptionBudget](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): giới hạn voluntary disruptions.
14. [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/): mục tiêu và thước đo trải nghiệm.
15. [Google SRE Book — Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/): lỗi lan truyền và retry amplification.
