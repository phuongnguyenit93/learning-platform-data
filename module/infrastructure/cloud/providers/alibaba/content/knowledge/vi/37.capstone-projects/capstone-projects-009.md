# Thiết lập SLO và diễn tập phục hồi sau lỗi availability zone

Khi ứng dụng thương mại điện tử chạy trên Alibaba Cloud, việc tạo nhiều ECS hoặc Kubernetes pods không tự động bảo đảm dịch vụ vẫn hoạt động nếu một **availability zone (AZ)** bị cô lập. ALB có thể được triển khai trên nhiều zone nhưng backend chỉ nằm trong một zone; RDS có thể dùng High-availability Edition nhưng primary và secondary lại ở cùng zone; OSS có thể đang dùng locally redundant storage; hay các pod còn lại không đủ công suất chịu toàn bộ lưu lượng. Khi sự cố xảy ra, “có hạ tầng dự phòng” và “khách hàng vẫn đặt hàng được” là hai tuyên bố rất khác nhau.

Trong chương **Dự án thực hành tổng hợp** của module **CLOUD_PROVIDERS_ALIBABA**, người học vận dụng kiến thức về tài khoản/RAM, VPC, ECS, OSS, cơ sở dữ liệu, ACK, phân phối lưu lượng, giám sát, bảo mật, quản lý thay đổi và chi phí để thiết kế, triển khai và **diễn tập khả năng chịu lỗi AZ** cho một ứng dụng mẫu. Đầu ra không chỉ là sơ đồ HA mà còn có **SLI/SLO đo được, error budget, runbook, kịch bản lỗi, dữ liệu kiểm chứng và báo cáo RTO/RPO thực tế**.

**Phạm vi:** dự án đặt trong **một Alibaba Cloud region có ít nhất hai AZ** với dịch vụ và instance types được vùng đó hỗ trợ. Mất một AZ khác với mất toàn bộ region: multi-AZ không thay thế chiến lược cross-region disaster recovery (DR), backup định kỳ hoặc kiểm thử khôi phục dữ liệu.

> **Nguyên tắc trung tâm:** xác định trải nghiệm người dùng cần bảo vệ → chọn chỉ số SLI và ngưỡng SLO → kiến trúc không có điểm lỗi đơn ở cấp AZ → diễn tập bằng fault injection có ranh giới an toàn → đo mất dịch vụ, tính đúng dữ liệu, khả năng phục hồi và chi phí → cải tiến rồi diễn tập lại.

## 1. Đề bài và sản phẩm bàn giao

### 1.1. Câu chuyện nghiệp vụ

Một doanh nghiệp vận hành hệ thống `shop-platform` bằng Spring Boot:

- `shop-web`/`order-api` nhận HTTP requests qua **Application Load Balancer (ALB)**.
- `order-api` chạy trên **Container Service for Kubernetes (ACK)**, kết nối **ApsaraDB RDS for MySQL** để đọc và tạo đơn hàng.
- Ảnh sản phẩm, hóa đơn test lưu ở **Object Storage Service (OSS)**.
- Một background worker xử lý sự kiện đơn hàng, có thể chạy trên ACK hoặc hệ thống sự kiện được hỗ trợ.
- **CloudMonitor**, **ARMS Application Monitoring**, **Simple Log Service (SLS)** và, nếu đã có triển khai **Alibaba Cloud Service Mesh (ASM)**, khả năng giám sát **SLO** cung cấp telemetry.
- RAM/STS/KMS và VPC security groups bảo vệ đường truy cập; CI/CD hoặc IaC quản lý rollout.

Ứng dụng phải giữ **checkout và truy vấn đơn hàng** có ý nghĩa khi AZ chứa một phần pod hoặc primary RDS gặp sự cố. Để có thể đo, dự án dùng giao dịch **giả lập** và giả lập nguồn thanh toán; không kết nối payment provider thật.

### 1.2. Mục tiêu kỹ thuật minh họa

| Mục tiêu | Giá trị giả định cho capstone | Cách đo và chứng minh |
|---|---|---|
| Availability SLO | 99,9% requests hợp lệ thành công trong rolling 30 ngày | SLI request success ở ingress/giao dịch |
| Latency SLO | 99% requests checkout hoàn thành dưới 1.200 ms trong rolling 30 ngày | Histogram/traces end-to-end, loại dữ liệu thử theo chính sách |
| RTO sau lỗi một AZ | ≤ 10 phút từ thời điểm fault được kích hoạt đến khi user journey phục hồi ổn định | Timestamp UTC của fault, synthetic probe và thời gian quan sát |
| RPO dữ liệu giao dịch | ≤ 5 phút theo chính sách nghiệp vụ lab; ưu tiên không mất giao dịch đã ack | Đối soát order IDs, commit outcomes, recovery points |
| Không nhân side effect | 0 đơn hàng trùng/0 thanh toán mô phỏng bị xử lý hai lần | Idempotency keys, unique constraints, event log |
| Khả năng chịu tải sau lỗi | Các AZ còn lại phục vụ ít nhất 100% **tải lab đã phê duyệt** | Load test đo request rate, latency, error rate, resource headroom |
| Chi phí | Không vượt ngân sách sandbox và không giữ tài nguyên lỗi/test quá hạn | Billing/Expenses and Costs, instance/node metrics |

Các giá trị trên **không phải SLA, RTO hay RPO do Alibaba Cloud cam kết**. Nhóm thực hiện phải thương lượng giá trị phù hợp với product owner và quy mô test. Riêng **RPO 5 phút** là mục tiêu **không thể suy từ việc dùng RDS Multi-zone**: RDS High-availability Edition có thể dùng replication bán đồng bộ hoặc bất đồng bộ, có khả năng giảm cấp sang async; phải xác minh dữ liệu và cấu hình thực tế.

### 1.3. Sản phẩm đầu ra bắt buộc

1. Sơ đồ kiến trúc, danh sách region/AZ, data flow, fault domains và ranh giới quyền.
2. Bản định nghĩa SLI/SLO chính thức: công thức, phân loại request, nguồn dữ liệu, cửa sổ đo, owner, cảnh báo và error budget.
3. IaC hoặc manifest được review cho ALB, ACK topology spread/node pools, RDS đa AZ, OSS redundancy, backup, RAM và observability.
4. Báo cáo preflight: capacity còn lại, trạng thái app/DB/OSS, readiness, backups và phương án khôi phục.
5. Kế hoạch diễn tập: fault được mô phỏng, phạm vi, phê duyệt, stop conditions, rollback và thời gian thực hiện.
6. Log bằng chứng timeline UTC: khi nào tạo lỗi, khi nào cảnh báo, khi nào hành động, khi nào phục hồi; có request IDs và metric snapshots.
7. Báo cáo sau thử nghiệm: SLI, error-budget consumption, RTO/RPO quan sát, số giao dịch đúng/sai, chi phí và corrective actions.
8. Bộ runbook có thể dùng lại cho sự cố một AZ và checklist bảo vệ production.

## 2. Từ SLA đến SLI, SLO, error budget và RTO/RPO

Các khái niệm này thường bị dùng lẫn. Dự án phải viết rõ chúng ngay từ đầu.

| Thuật ngữ | Định nghĩa thực hành | Ví dụ |
|---|---|---|
| **SLI** (Service Level Indicator) | Phép đo có thể quan sát về chất lượng dịch vụ. | Tỷ lệ request checkout hợp lệ thành công. |
| **SLO** (Service Level Objective) | Mục tiêu cho một SLI trong cửa sổ thời gian xác định. | Checkout availability ≥ 99,9% trong rolling 30 ngày. |
| **SLA** (Service Level Agreement) | Cam kết hợp đồng với điều kiện và biện pháp theo thỏa thuận. | Cam kết cung cấp dịch vụ, không đồng nghĩa SLO nội bộ. |
| **Error budget** | Tỷ lệ/lượng request “được phép không đạt” trước khi vi phạm SLO. | Với 99,9%, budget 0,1% request hợp lệ. |
| **Burn rate** | Tốc độ tiêu hao budget tại thời điểm đo so với tốc độ bình quân cho phép. | Error rate 1% với budget 0,1% cho burn rate ≈ 10×. |
| **RTO** (Recovery Time Objective) | Thời gian tối đa cho phép để **phục hồi dịch vụ** sau sự cố. | ≤ 10 phút cho bài lab. |
| **RPO** (Recovery Point Objective) | Lượng dữ liệu có thể mất theo **độ cũ của điểm phục hồi**. | ≤ 5 phút trong bài lab, phải đo từ dữ liệu. |
| **MTTD / MTTA / MTTR** | Thời gian phát hiện, xác nhận, khôi phục theo định nghĩa tổ chức. | Alert lúc 09:02, ack 09:03, phục hồi 09:06. |

**SLO là mục tiêu thống kê trong cửa sổ; RTO/RPO là mục tiêu khi xảy ra sự cố.** Một hệ thống có thể đạt SLO tháng nhưng thất bại RTO của một sự cố lớn, hoặc phục hồi trong RTO nhưng tiêu tốn nhiều error budget do lỗi lặp đi lặp lại.

### 2.1. Định nghĩa availability SLI

Đối với HTTP API đồng bộ, lấy **requests hợp lệ được tiếp nhận tại ingress** làm mẫu số. Ví dụ:

\[
\operatorname{AvailabilitySLI} =
\frac{N_{\mathrm{good}}}
     {N_{\mathrm{eligible}}} \times 100\%
\]

Trong đó:
- `N_eligible`: requests hợp lệ đến endpoint được đo (ví dụ `POST /orders` và `GET /orders/{id}`), sau khi loại traffic test/healthcheck theo chính sách rõ ràng.
- `N_good`: request tạo kết quả hợp lệ về nghiệp vụ. Một `200` giả trả dù không lưu đơn **không** được tính là good.
- `5xx`, `429` vì hệ thống quá tải, upstream timeout và failed checkout được tính **bad**, trừ các ngoại lệ được định nghĩa và phê duyệt rõ.
- `4xx` do người dùng truyền dữ liệu không hợp lệ thường **không** làm lỗi availability của hệ thống; tuy nhiên `403` sai do IAM rollout hay `404` cho đơn hàng đã tồn tại cần điều tra theo business correctness.
- Client disconnect, proxy error và requests không đến app có thể không xuất hiện trong application metrics; nên đo thêm ALB/gateway và synthetic external probes.

Để tránh dashboard “đẹp giả”, trước khi chọn query cần xác định response nào là `good`, `bad`, `excluded`; mọi nhóm phải được mapping từ status/code/route. Nếu `N_eligible=0` trong cửa sổ, trả **NO DATA / chưa đủ mẫu**, không coi tỷ lệ là 100%.

### 2.2. Định nghĩa latency SLI

Có thể dùng SLI “tỷ lệ requests hợp lệ hoàn thành trong 1.200 ms”:

\[
\operatorname{LatencySLI} =
\frac{N_{\mathrm{eligible, success, \le 1200ms}}}
     {N_{\mathrm{eligible}}} \times 100\%
\]

Đặt SLO `LatencySLI ≥ 99%` trong 30 ngày. Nếu định nghĩa này bao gồm thất bại vào mẫu số, **cả request lỗi và request quá chậm** đều tiêu latency budget. Một cách khác là tính latency chỉ trên success requests và có availability SLO riêng; cả hai cách đều có tradeoff. **Đội phải chọn một cách nhất quán và nêu rõ định nghĩa**, không trộn percentile p99 từ success-only với tỷ lệ good end-to-end.

Tránh dùng **mean latency** làm SLI duy nhất vì một số request cực chậm làm hỏng trải nghiệm mà mean có thể chưa thay đổi nhiều. Ghi cả p50/p95/p99, timeout và sampling coverage.

### 2.3. Ví dụ tính error budget

Giả sử trong rolling 30 ngày có **1.200.000 requests hợp lệ**:

\[
B_{\mathrm{bad}} = 1.200.000 \times (1-0{,}999)=1.200
\]

Hệ thống được phép tối đa **1.200 bad requests** trong cửa sổ nếu muốn giữ availability SLO 99,9%. Nếu đã có 800 bad requests, còn:

\[
B_{\mathrm{remaining}} = 1.200 - 800 = 400
\]

Nếu một incident AZ làm thêm 500 requests thất bại thì tổng bad=1.300, SLO tháng bị vi phạm dù phục hồi sau vài phút.

**Quy đổi sang thời gian:** với yêu cầu uptime liên tục và giả định tải đều, 0,1% của 30 ngày là **43,2 phút**. Đây chỉ là một phép xấp xỉ *time-based downtime budget*, **không được thay** cho request-based budget trong một hệ thống tải dao động: 2 phút lỗi lúc flash sale có thể đốt nhiều budget hơn 20 phút lỗi giữa đêm.

### 2.4. Burn rate và cảnh báo hai cửa sổ

Cho một mục tiêu 99,9%, tỷ lệ lỗi được phép là `0,001`. Khi trong cửa sổ 5 phút error rate=2%, burn rate:

\[
\mathrm{BurnRate} = \frac{0{,}02}{0{,}001} = 20
\]

Nghĩa là hệ thống đang đốt error budget ở **20 lần tốc độ bình quân** nếu tình trạng kéo dài. Chọn alert có **cửa sổ dài + ngắn** để tránh cảnh báo do vài requests lỗi ngẫu nhiên và để phát hiện nhanh sự cố lớn.

Ví dụ minh họa, không phải mặc định ASM:

| Mức | Điều kiện tối thiểu | Hành động |
|---|---|---|
| Page trực | Burn rate > 14× trong cả 1 giờ **và** 5 phút; đủ số requests. | SEV theo ảnh hưởng, kiểm tra ALB/ACK/RDS ngay. |
| Ticket ưu tiên | Burn rate > 6× trong cả 6 giờ **và** 30 phút. | Điều tra tăng lỗi kéo dài, chuẩn bị remediation. |
| Alert latency | Latency SLI xấu, p99 tăng, synthetic checkout fail. | Kiểm tra dependency, capacity AZ còn lại. |
| No data | Thiếu metrics trong lúc synthetic hoặc ALB vẫn thấy traffic. | Phục hồi telemetry, không kết luận hệ thống khỏe. |

Cần hiệu chỉnh ngưỡng theo traffic, error budget và cách tính SLI. Nếu ASM đã được triển khai, có thể dùng hệ thống SLO của **Alibaba Cloud Service Mesh**; nếu không, triển khai bằng **ARMS, CloudMonitor, SLS** hoặc hệ thống metrics của ứng dụng. Đừng cấu hình một trang ASM SLO khi cluster **không dùng ASM** rồi báo đã giám sát đầy đủ.

### 2.5. Thử nghiệm AZ và RTO/RPO

Quy ước trước khi đo:

- `T_fault`: lúc bắt đầu fault injection thực sự ảnh hưởng đến thành phần thí nghiệm.
- `T_detect`: khi alert giám sát phát hiện.
- `T_ack`: khi on-call nhận xử lý.
- `T_service_recovered`: lúc **user journey thực** đạt điều kiện phục hồi liên tục trong cửa sổ quan sát (ví dụ ba cửa sổ 60 giây hoặc 5 phút theo chính sách).
- `T_restore_point`: thời điểm dữ liệu cuối cùng có thể khôi phục mà đã xác minh.

\[
\mathrm{MeasuredRTO} =
T_{\mathrm{service\_recovered}} - T_{\mathrm{fault}}
\]

\[
\mathrm{MeasuredRPO} =
T_{\mathrm{incident}} - T_{\mathrm{restore\_point}}
\]

Với hệ thống có primary/secondary failover và **không dùng backup restore**, hãy đo **sự toàn vẹn của giao dịch được xác nhận trước và trong lỗi**, không suy ra RPO=0 chỉ vì RDS “Running” sau failover. Nếu không thể xác minh điểm dữ liệu đã commit hoặc thời điểm khôi phục, kết quả RPO là **chưa xác nhận**, không điền số 0 để đạt báo cáo.

## 3. Kiến trúc tham chiếu đa AZ trên Alibaba Cloud

~~~mermaid
flowchart TD
  C[Client / synthetic probe] --> D[DNS / ALB domain]
  D --> A[ALB multi-zone]
  subgraph V["Một Region / VPC"]
    subgraph AZA["Availability Zone A"]
      A1[ACK node pool A]
      P1[order-api replicas A]
      A1 --> P1
      R1[(RDS primary hoặc secondary)]
    end
    subgraph AZB["Availability Zone B"]
      B1[ACK node pool B]
      P2[order-api replicas B]
      B1 --> P2
      R2[(RDS secondary hoặc primary)]
    end
    subgraph SHARED["Regional managed services"]
      O[(OSS ZRS khi hỗ trợ)]
      T[CloudMonitor / ARMS / SLS]
    end
  end
  A --> P1
  A --> P2
  P1 --> R1
  P2 --> R1
  R1 <-. replication / failover .-> R2
  P1 --> O
  P2 --> O
  T -. health, SLI, events .-> A
  T -. logs / tracing .-> P1
  T -. logs / tracing .-> P2
~~~

Sơ đồ biểu diễn **khả năng bố trí**, không ấn định RDS primary phải ở AZ A trong suốt vòng đời. Ứng dụng **kết nối bằng endpoint RDS** được hỗ trợ, không hardcode địa chỉ primary riêng. Khi switchover xảy ra, endpoint có thể giữ nguyên nhưng các kết nối TCP hiện tại bị ngắt và app phải **kết nối lại an toàn**.

### 3.1. Ma trận tránh điểm lỗi đơn

| Thành phần | Yêu cầu đa AZ | Kiểm tra có thể đo |
|---|---|---|
| **Region/VPC** | Ít nhất hai AZ độc lập với vSwitch/CIDR/IP khả dụng; network route/SG đã xét các vSwitch. | Inventory region/AZ, vSwitch available IPs, VPC routes. |
| **ALB** | Tạo ALB ở **ít nhất hai AZ** trong vùng được hỗ trợ; backend healthy ở nhiều AZ. | ALB zone config, server groups, health checks, access logs. |
| **ACK/ECS** | Node pools trải trên nhiều AZ; có placement/scheduling giúp pods phân tán. | Node labels `topology.kubernetes.io/zone`, pod distribution. |
| **Kubernetes workload** | ≥ 2 replicas, đủ năng lực ở zone còn lại, readiness/liveness/startup đúng chức năng. | Pods Ready, EndpointSlices, topology spread, PDB. |
| **RDS MySQL** | Chọn High-availability/Cluster Edition **triển khai multi-zone**, primary/secondary khác AZ. | RDS edition, topology, switchover logs, DB health. |
| **OSS** | Bucket dùng **ZRS** tại vùng/storage class được hỗ trợ nếu muốn bảo vệ mất AZ; LRS không đủ. | OSS redundancy type, upload/read/correct checksum. |
| **State/session** | Session/idempotency state không nằm duy nhất trên một pod hay disk local AZ. | Restart pod và xác minh user session/data consistency. |
| **Observability** | Metrics và logs còn đủ từ zone sống, synthetic từ ngoài cluster. | SLI sources, no-data alerts, log retention/permissions. |
| **Backup/DR** | Restore được dữ liệu, key và role sau sự cố; kịch bản **mất region** có kế hoạch riêng. | Backup status, restore drill, IAM/KMS và DR test. |

### 3.2. Những giới hạn cần biết trước khi hứa HA

**ALB:** triển khai multi-zone hỗ trợ chịu lỗi một zone nhưng không tự tạo backend khỏe ở zone khác. ALB có thể thay đổi đường định tuyến và backend health theo hành vi dịch vụ; client lâu sống hoặc DNS cache vẫn có thể gặp gián đoạn. Không viết “ALB đa AZ thì HTTP không bao giờ lỗi”.

**ACK:** số lượng pods=6 không chứng minh phân tán. Scheduler có thể đặt cả sáu lên hai nodes cùng một AZ nếu không có constraints, capacity hoặc labels phù hợp. PDB hỗ trợ thao tác **voluntary eviction** (như drain) nhưng không chặn mất node đột ngột khi AZ thực sự hỏng.

**RDS:** Basic Edition không có standby cho kiểu failover này. RDS High-availability Edition có primary/secondary, nhưng có thể cấu hình **single-zone**. Multi-zone giữ primary/secondary ở hai AZ, song switchover gây gián đoạn kết nối; replication mode có thể async nên không thể khẳng định mọi commit đều luôn đạt RPO 0.

**OSS:** **ZRS** bảo vệ dữ liệu ở nhiều AZ trong cùng region khi hỗ trợ, không bảo vệ toàn bộ region; cần backup, versioning và cross-region strategy cho rủi ro rộng hơn. OSS ZRS có mức phí cao hơn LRS theo sản phẩm/storage class thực tế.

**SLS và telemetry:** logging/metrics cũng có loại lưu trữ và giới hạn theo region. Không assume log luôn còn sẵn sau mất AZ nếu Logstore/ingest được cấu hình thiếu redundancy; có nguồn giám sát dự phòng và lưu audit với retention phù hợp.

## 4. Thiết kế ứng dụng: một AZ mất, AZ còn lại vẫn phục vụ được

### 4.1. Phân phối node pools và pods trên ACK

Trước khi chạy workload:

1. Chọn region thật sự có ít nhất hai AZ hỗ trợ **loại ECS instance** và vSwitch cần dùng.
2. Tạo/kiểm tra vSwitch ở mỗi AZ, subnet IP, NAT/SG/routes, kết nối RDS và OSS. Không chỉ chọn zone trên UI mà chưa xác minh đường mạng.
3. Tạo ACK node pools có thể triển khai nhiều vSwitch/AZ, sử dụng chính sách **Distribution Balancing** khi phù hợp; hoặc có node pool riêng mỗi AZ để dễ kiểm soát capacity/drill.
4. Đảm bảo mỗi AZ có đủ nodes, resource requests/limits và khả năng scale-out của node pool. Đừng tính năng lực phục vụ từ `kubectl get nodes` mà không xem CPU, memory, Disk I/O và app throughput.
5. Dùng Kubernetes `topologySpreadConstraints` và/hoặc preferred pod anti-affinity để workload không tập trung một nơi; kiểm tra placement thực tế, không chỉ manifest.
6. Thêm readiness/startup probes; chỉ mở traffic tới backend sau khi ứng dụng đã sẵn sàng nhận request trong SLO.
7. Với workload **có trạng thái**, xem xét storage class, PVC access mode và đặc tính zone affinity. Không dùng `hostPath` hoặc một local disk trong AZ như nơi lưu dữ liệu giao dịch duy nhất.

Ví dụ deployment cho **ứng dụng stateless** và mục tiêu dàn 6 replicas ra hai AZ. Đây là mẫu thực hành cần điều chỉnh image, resources, namespace, host, probes và labels theo hạ tầng lab:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: shop-lab
spec:
  replicas: 6
  selector:
    matchLabels:
      app: order-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: order-api
    spec:
      terminationGracePeriodSeconds: 45
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: order-api
      containers:
        - name: order-api
          image: registry.example.invalid/shop/order-api:v1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: "lab"
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1000m"
              memory: "1024Mi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-api-pdb
  namespace: shop-lab
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: order-api
~~~

**Giải thích điểm quan trọng:**

- `whenUnsatisfiable: ScheduleAnyway` là **soft spreading**: cố gắng cân bằng nhưng vẫn cho scheduler đặt pod vào zone còn sống khi một zone mất. Nó **không bảo đảm** phân phối ban đầu 3–3 nếu một AZ thiếu capacity. Đội phải **đo placement thực tế và sửa thiếu headroom**; nếu muốn phân phối nghiêm ngặt, cân nhắc `DoNotSchedule` cùng thiết kế failover để tránh pod Pending khi AZ biến mất.
- `minAvailable: 3` cho phép xử lý một số **voluntary evictions** nhưng không làm cho AZ bất khả xâm phạm. PDB không ngăn **involuntary disruption** như node crash hoặc mất điện. Cần thử giá trị với số pods, rolling upgrades và zone loss thực tế.
- Readiness phục vụ **loại pod khỏi routing** khi chưa sẵn; liveness không nên phụ thuộc quá mạnh vào RDS ngoài hệ thống, khiến database failover làm toàn bộ pods restart đồng loạt.
- `maxUnavailable: 1` quản lý rolling rollout, **không** đặt giới hạn số pods thực sự có thể mất khi một AZ mất. Pod topology và capacity mới quyết định tác động.
- `registry.example.invalid` là **placeholder không truy cập được**. Thay bằng registry/image lab được ký/kiểm tra bảo mật trước khi apply; mẫu không có secrets trong YAML.
- App cần bật các health endpoints Spring Boot Actuator tương ứng; nếu chưa bật readiness/liveness probe paths thì chỉnh theo phiên bản Spring và kiểm tra 200/503 đúng semantics.

**Khi dùng Kubernetes Service + ALB Ingress**: cấu hình phù hợp theo ACK ALB Ingress Controller đang dùng, đảm bảo backend server group phản ánh pod/node health ở nhiều AZ. Không coi riêng việc ALB đã chọn hai AZ đồng nghĩa endpoints được trải đều hai AZ.

### 4.2. Bảng budget năng lực phục vụ nếu mất một zone

Giả sử ở baseline, traffic peak lab là **120 requests/s**, mỗi healthy pod đã benchmark phục vụ **25 req/s** trong SLO khi RDS khỏe.

| Kịch bản | Số pods Ready | Năng lực tính toán sơ bộ | Kết luận |
|---|---:|---:|---|
| Hai AZ, 3 pods/AZ | 6 | 6 × 25 = 150 req/s | Vừa đủ headroom 30 req/s. |
| Mất AZ A, còn 3 pods AZ B | 3 | 3 × 25 = 75 req/s | **Không đủ** giữ 120 req/s nếu chưa kịp scale. |
| Mất AZ A, AZ B có sẵn 5 pods Ready | 5 | 5 × 25 = 125 req/s | Về lý thuyết đủ, headroom rất thấp; phải đo p99/DB. |
| Mất AZ A, còn 3 rồi HPA/node autoscaler lên 6 | 6 sau warm-up | 150 req/s sau scale | RTO phụ thuộc thời gian phát hiện, scheduler, node allocation, image pull và readiness. |

Những số liệu đều **giả lập**; `25 req/s` là throughput mỗi pod **ở đúng request shape, concurrency và SLO thử nghiệm**, không phải số cố định cho Spring Boot. RDS có thể không chịu được tổng 120 req/s dù ACK đã đủ pods.

**Quyết định kiến trúc:** nếu business yêu cầu **không gián đoạn ngay khi mất AZ**, phải có **warm capacity đủ trong các zone còn lại** (mô hình N+1) hoặc mức load shedding được nghiệp vụ chấp thuận. Nếu RTO cho phép 5–10 phút, có thể dùng autoscaling để bổ sung capacity, nhưng cần có metric/alerts và readiness gating.

### 4.3. RDS MySQL multi-zone và tính đúng dữ liệu

Chọn RDS for MySQL **High-availability Edition** (primary + secondary) hoặc **Cluster Edition** phù hợp, cấu hình **multi-zone deployment**, xác minh primary/secondary nằm ở AZ khác nhau. Nếu đang dùng Basic Edition hoặc HA **single-zone**, không tự báo hệ thống đáp ứng AZ failure.

Cần kiểm tra:

- Endpoint database mà app dùng; **không hardcode primary host IP**.
- Replication mode thực tế (`semi-sync` hay `async`), phiên bản DB và hỗ trợ failover.
- Connection pool (HikariCP), socket/read timeouts, transaction timeouts, max connections và retry behavior.
- Trạng thái backup/PITR, RDS switchover log, CloudMonitor DB metrics.
- Mỗi node/app instance mới có thể mở DB pool; total connections có thể tăng đột biến sau scale-out.

**Khi RDS switchover**, kết nối hiện có có thể bị ngắt; app phải reconnect và xử lý trạng thái transaction không rõ. **Không retry thao tác ghi chỉ vì socket timeout** — commit có thể đã xảy ra. Với `POST /orders`, lưu idempotency key, trả trạng thái có thể truy vấn và đối soát dữ liệu trước khi tạo đơn lần hai.

**RPO không đương nhiên bằng 0.** Tài liệu RDS High-availability nêu semi-synchronous có thể fallback sang asynchronous khi standby/network bất thường; với asynchronous replication, mất primary có thể để lại độ lệch dữ liệu giữa primary và standby. Xác minh tất cả order IDs được hệ thống thừa nhận thành công trong fault window.

### 4.4. OSS ZRS, caching và lưu trữ trạng thái

Trước ngày diễn tập:

- Kiểm tra bucket có **ZRS** trong region/storage class hỗ trợ; bucket LRS có thể không truy cập được khi AZ gắn với nó mất. Không giả định mọi bucket OSS tự có multi-zone redundancy.
- Test upload/read object qua SDK từ pod ở cả AZ, kiểm tra size/checksum và quyền RAM, bucket policy.
- Dùng object key/version/ETag phù hợp; với multipart upload, **ETag không luôn là MD5 hoặc SHA-256 của nội dung**.
- Nếu ứng dụng có Redis session/cache, đặt phiên bản dịch vụ có khả năng HA phù hợp hoặc thiết kế reconnect/rebuild; Redis chạy một pod single-AZ là SPOF dù app có sáu replicas.
- Idempotency store, queue offset, trạng thái payment và token không được giữ duy nhất trong bộ nhớ pod bị lỗi.
- Dữ liệu sinh ra trong bài tập là giả; không public-read bucket hay tắt encryption để “cho test dễ qua”.

### 4.5. ALB, DNS và health checks

- Xác minh ALB thực sự có ít nhất hai AZ, mỗi AZ có vSwitch đủ IP và backend trong zone còn lại.
- Bật health checks với path/liveness phù hợp; mức unhealthy threshold và interval quyết định phần độ trễ failover.
- Ghi nhận **status code tại ALB**, backend healthy count, request latency, 5xx/502/503/504 và timeout; ứng dụng lỗi có thể bị ALB 502/503 mà không hiện trong app logs.
- Nếu client sử dụng DNS CNAME tới ALB, vẫn có caching/connection reuse. Không hứa cutover DNS hoàn toàn tức thời.
- Xem cả **readiness application** lẫn **ALB health**; pod Ready nhưng routing ALB sai SG/port sẽ không phục vụ được người dùng.
- Nếu một AZ bị hỏng thật, route/endpoint đa AZ của ALB được hỗ trợ; **drain một node lab không kiểm thử toàn bộ cơ chế thất bại của ALB zone-level**.

## 5. Thiết lập quan sát SLI và cảnh báo

### 5.1. Tập nguồn dữ liệu và quyền truy cập

| Nguồn | Metric/record cần có | Công việc trước drill |
|---|---|---|
| **ALB** | Inbound request, 5xx/4xx, response latency, backend/server group health, zone-level signals khi có. | Bật access logs/monitoring, xác minh IAM/retention, biết metric có chậm bao lâu. |
| **ACK / Kubernetes** | Node `Ready`, pod `Ready`, restart, Pending, pod zone placement, events, EndpointSlices. | Cấu hình metrics, kiểm tra node labels và on-call access read-only. |
| **ARMS** | Request latency/error, throughput, traces đến RDS/OSS, dependency timings. | Đảm bảo instrumentation và trace sampling đủ dùng cho root cause. |
| **CloudMonitor** | RDS instance status, switchovers, CPU/connections, ALB/ECS/ACK metrics và service events. | Alert routing và retention đã thử; có dashboard source khác. |
| **SLS** | App logs, ALB logs, health probe, correlation IDs, event trail. | Index field cần tìm, che PII/secrets, no-data alert. |
| **ASM SLO** (nếu dùng) | Availability/latency SLI, error budget/burn rate, SLO windows. | Chỉ dùng khi cluster thật sự có ASM và telemetry tương ứng. |
| **Synthetic probes** | HTTP từ ngoài ACK, giả lập request read và checkout an toàn. | Đo endpoint thật, interval/timeouts, ghi kết quả tại vùng quan sát độc lập. |
| **Business database** | Order IDs, idempotency keys, outcome records, checksum/tổng tiền giả. | Có query read-only và audit evidence được phê duyệt. |

**Đừng dựa vào duy nhất ARMS traces** cho tỷ lệ SLI vì tracing có thể sampling. Availability SLI cần nguồn **request counter đủ bao phủ** tại ingress hoặc server, có kiểm chứng missing data. Nếu SLS ingest ngừng sau khi AZ lỗi, thiếu log không có nghĩa không còn lỗi.

### 5.2. Metric schema mẫu và PromQL

Một nhóm tự instrument Spring Boot/ingress để xuất counter **tự định nghĩa**, không phải metric mặc định của Alibaba Cloud:

~~~text
shop_checkout_requests_total{
  env="lab",
  region="ap-southeast-1",
  route="/orders",
  result="good|bad|excluded"
}
~~~

Ở đây chuỗi `good|bad|excluded` chỉ minh họa **các giá trị nhãn có thể dùng**, không phải một nhãn thật chứa dấu `|`. Mỗi request được tính một lần vào đúng một loại kết quả. Mẫu query PromQL:

~~~promql
sum(rate(shop_checkout_requests_total{env="lab",result="good"}[5m]))
/
clamp_min(
  sum(rate(shop_checkout_requests_total{env="lab",result=~"good|bad"}[5m])),
  1e-9
)
~~~

Query trên chỉ **minh họa phép chia**. Trong production phải kiểm tra trường hợp denominator thật bằng 0: công cụ quản trị SLO nên xuất **NO DATA**, không âm thầm coi ratio bằng 0% hoặc 100%. Tại tải thấp, phép tính theo 5 phút có thể rất nhiễu; cần kết hợp cửa sổ dài, số mẫu và synthetic traffic.

Nếu đo latency good events có một counter riêng `shop_checkout_under_1200ms_total`, phải bảo đảm sample space và request labels đồng nhất với counter mẫu số. Không lấy percentile histogram từ một đường ứng dụng rồi so với `ALB request count` khác phạm vi mà không điều chỉnh.

### 5.3. SLO policy minh họa

~~~yaml
# Ví dụ HỢP ĐỒNG SLO nội bộ, không phải format API có thể apply trực tiếp.
service: shop-platform
owner: shop-sre
environment: lab
region: ap-southeast-1
objectives:
  availability:
    eligible: "checkout, order-read; exclude synthetic only in business SLO"
    good: "valid business result without system timeout/429/5xx"
    target: 0.999
    rolling_window_days: 30
  latency:
    definition: "eligible requests completed successfully within 1200ms"
    target: 0.99
    rolling_window_days: 30
recovery:
  failure_scope: "one availability zone"
  rto_minutes: 10
  rpo_minutes: 5
alerts:
  multi_window_burn_rate: true
  synthetic_external_probe: true
  missing_metric_signal: true
  oncall: shop-sre-oncall
approval: "lab-owner-and-data-owner"
~~~

Nếu dùng ASM SLO, mapping các điều kiện theo loại SLI **ASM hiện hỗ trợ**, ví dụ availability theo 429/5xx và latency threshold. Các business correctness assertions như “đơn đã lưu đúng” vẫn cần metric/test ngoài ASM.

### 5.4. Chính sách alert cho diễn tập

**Tín hiệu page:** synthetic checkout fail liên tục, error budget burn rate tăng, ALB 5xx đột biến, RDS switchover kèm mất kết nối, ACK mất pods/node theo zone hoặc không đủ backend Healthy. **Tín hiệu ticket:** placement lệch zone, node pool giảm khả năng dự phòng, replication mode khác kỳ vọng, backlog tăng hoặc thiếu backup point mới.

Mỗi alert cần:
- `service`, `env`, `region`, `affected_zone` (khi xác định được), `severity`, `owner`, `runbook_url`;
- time window, sample count, SLO impact và routing tới primary/secondary on-call;
- tiêu chí alert **resolved** và hướng xử lý **no data**;
- cơ chế silence có scope và TTL cho **lab drill**, không mute alert production vì đang thử nghiệm.

**Cảnh báo không thay kiểm chứng:** một rule gửi thông báo đúng chỉ chứng minh notification path, không chứng minh failover của ALB/RDS hay business correctness.

## 6. Preflight: các cửa an toàn bắt buộc trước diễn tập

Trước khi gây lỗi trong lab, chuẩn bị và lưu **evidence**:

1. **Phê duyệt phạm vi:** account/region/ACK namespace/node pool/RDS instance IDs, giờ thử, owner, ngân sách và business/data owner. Production và shared staging **ngoài phạm vi** trừ khi có quy trình riêng.
2. **Kiểm tra không dùng chung:** chọn **node pool hoặc cluster lab chuyên dụng**, không chia nodes với service khác; fault injection không được ảnh hưởng người dùng thật.
3. **Bảo toàn dữ liệu:** backup RDS/OSS và xác minh restore hoặc test query an toàn; synthetic order IDs dùng dữ liệu giả. Có cách khôi phục pipeline/IaC/RAM.
4. **Capacity headroom:** tối thiểu một AZ còn lại phải có đủ vCPU, memory, IP, ECS quota và RDS connections; prewarm nếu mục tiêu RTO không chờ node provision.
5. **Routing:** ALB healthy trên nhiều AZ, VPC/vSwitch/SG và DNS đến đúng account, Spring Boot readiness đã hoạt động.
6. **SLO/observability:** baseline SLI ≥ mục tiêu trong cửa sổ lab, synthetic probes chạy, SLS/ARMS/CloudMonitor metrics hiện tại, alert gửi đúng kênh.
7. **Runbook và quyền:** chỉ người có RAM/Kubernetes RBAC phù hợp được thao tác; lưu Change ID, kế hoạch rollback và liên hệ support.
8. **Stop conditions:** ngay lập tức abort nếu thấy production traffic, shared resource bị ảnh hưởng, backup không dùng được, RDS data divergence, mất giám sát hoặc chi phí/429 vượt budget.
9. **T0 và clock:** tất cả logs chuyển UTC hoặc kèm timezone, ghi rõ nguồn thời gian; tránh so mốc từ máy không đồng bộ.
10. **Dọn dẹp:** xác định ai sẽ `uncordon`, khôi phục replicas, quotas, alerts, xóa tài nguyên lab và so billing sau thử nghiệm.

**Nếu một cửa NO-GO, không chạy fault injection.** Chỉ mô phỏng logic hoặc viết runbook, không giả định vì là lab nên có thể làm mất dữ liệu hoặc dùng tài nguyên khác.

## 7. Kịch bản fault injection: mất workload ở một AZ

**Mục tiêu:** chứng minh rằng khi toàn bộ **workload nodes của AZ A trong môi trường lab** không còn tiếp nhận pods, dịch vụ còn hoạt động trong AZ B, lỗi được phát hiện và công suất phục vụ được khôi phục theo RTO.

**Cảnh báo giới hạn kiểm thử:** `cordon`/`drain` trên các nodes của AZ A là **mô phỏng ở cấp workload/node**, **không phải tắt một availability zone thật**. Nó **không** kiểm thử sự mất điện của toàn AZ, hành vi zone-level DNS/ALB forwarding, ECS infrastructure loss, RDS primary failover, VPC cross-zone routing hoặc OSS ZRS. Các thành phần đó phải kiểm tra bằng kịch bản **riêng** và kết quả bài lab phải ghi đúng phạm vi.

### 7.1. P0 — Xác minh baseline

Các lệnh sau chỉ để **quan sát** trên context và namespace lab đã được phê duyệt:

~~~bash
# Chỉ chạy với kubeconfig/context lab; kiểm tra context trước.
kubectl config current-context

# Hiển thị node placement theo availability zone.
kubectl get nodes -L topology.kubernetes.io/zone

# Pods, số lượng Ready và node placement trong namespace lab.
kubectl -n shop-lab get pods -l app=order-api -o wide
kubectl -n shop-lab get deploy order-api
kubectl -n shop-lab get pdb order-api-pdb
kubectl -n shop-lab get endpointslices \
  -l kubernetes.io/service-name=order-api

# Đọc trạng thái và events của deployment.
kubectl -n shop-lab describe deploy order-api
kubectl -n shop-lab get events --sort-by=.lastTimestamp
~~~

**Mục tiêu trước fault:** sáu pods đang Ready và trải trên các AZ dự kiến; application traffic đang được cân bằng; ALB backend healthy; RDS endpoint, backup, OSS read/write và SLI metrics hoạt động; stress test tải lab đã xác minh công suất vùng còn lại.

Ngoài pods, đo **logical requests** và business orders: tạo 100 order IDs thử nghiệm với idempotency key, ghi `expected_ids` và timestamp, đồng thời cho synthetic request thử `POST /orders` và `GET /orders/{id}` ở lưu lượng thấp. Không tạo giao dịch tài chính thật.

### 7.2. P1 — Gây lỗi một AZ ở lab

**Chỉ thực hiện sau phê duyệt bằng văn bản** và sau khi đã xác minh chính xác tên nodes thuộc **node pool riêng của bài lab**. Ví dụ, chỉ một node chuyên dụng có tên giả `NODE_LAB_A_1`:

~~~bash
# THAO TÁC THAY ĐỔI: chỉ áp dụng trên node LAB ĐÃ ĐƯỢC DUYỆT.
# Mã lệnh là mẫu; thay tên node và kiểm tra toàn bộ pods trên node.
kubectl cordon NODE_LAB_A_1
kubectl drain NODE_LAB_A_1 --ignore-daemonsets --timeout=180s
~~~

**Không tự thêm** các cờ `--force`, `--delete-emptydir-data` hoặc thay node name bằng wildcard để “drain bằng được”. Nếu drain bị PDB, local storage hoặc workload khác ngăn, **dừng**, ghi bằng chứng và review thiết kế, không phá policy để đạt bài thử. Không chạy trên nodes shared hoặc namespace production.

Nếu trong AZ A có **nhiều nodes chuyên dụng** chứa workload lab, quy trình phải được điều phối **từng node trong danh sách đã phê duyệt**, theo dõi live metrics và PDB giữa các bước. Đừng dùng một loop tự sinh trên toàn bộ nodes có label AZ A nếu label/scope chưa được đối chiếu.

Một số sự cố thật xảy ra quá nhanh để PDB can thiệp. Vì `drain` là voluntary eviction có kiểm soát, kết quả thu được **không phải upper bound** của downtime mất AZ đột ngột. Có thể dùng công cụ chaos engineering mô phỏng abrupt node loss/network partition trong **sandbox chuyên dụng**, nhưng phải có blast radius isolation, quota và approval riêng; bài này không cung cấp lệnh phá kết nối diện rộng.

### 7.3. P2 — Quan sát sự suy giảm

Ngay khi P1 bắt đầu:

1. Ghi `T_fault`, thời gian kubectl commands, change ID và node list.
2. Đọc Kubernetes events: pods terminating/evicted, Pending, replacement pods scheduling trên AZ B hoặc node pool khác; theo dõi `Ready`.
3. Kiểm tra ALB healthy backend count, 502/503/504 và phân phối traffic (nếu metric cung cấp); so với synthetic probes từ ngoài cluster.
4. Theo dõi ARMS traces, request success/latency, RDS connections, CPU, DB lock/slow SQL và OSS errors. Đừng chỉ xem pod Ready.
5. Nếu HPA/node autoscaler tạo pods mới ở AZ B, đo **node provisioning → image pull → pod startup → readiness** và so với RTO.
6. Đếm số requests thất bại/timeout/429 và tính lượng error budget được tiêu trong giai đoạn fault.
7. Liên tục xác minh order IDs và idempotency keys để phát hiện giao dịch commit nhưng response bị mất.
8. Nếu metrics biến mất, dùng synthetic/ALB log dự phòng; gắn trạng thái **observability degraded**, không điền error rate=0.

**Tiêu chí dừng tức thời:** lỗi lan sang production/shared infrastructure; app ghi trùng/mất dữ liệu; RDS CPU/connections vượt guardrail; synthetic checkout mất hoàn toàn quá giới hạn dừng đã đặt; đích có thể chạm phí/quota không kiểm soát hoặc on-call mất khả năng quan sát.

### 7.4. P3 — Phục hồi và hoàn nguyên fault

Khi AZ B đã phục vụ đúng hành trình user hoặc cần abort:

~~~bash
# Thao tác hoàn nguyên node LAB, chỉ sau khi đã review trạng thái.
kubectl uncordon NODE_LAB_A_1

# Kiểm tra controller hồi phục và placement sau uncordon.
kubectl -n shop-lab rollout status deployment/order-api --timeout=300s
kubectl -n shop-lab get pods -l app=order-api -o wide
kubectl get nodes -L topology.kubernetes.io/zone
~~~

**Uncordon không tự bảo đảm pods sẽ được rebalance 3–3**. Scheduler không nhất thiết di chuyển pods đang Ready từ AZ B về AZ A chỉ vì node cũ đã nhận lịch. Muốn cân bằng lại cần quy trình rebalance/rollout có PDB, capacity và approval, **không tự xóa pods hàng loạt**.

Sau khi hết fault:

- Xác nhận HTTP synthetic success, ALB health và RDS/OSS hoạt động theo kỳ quan sát đã định.
- Đối soát giao dịch được xác nhận thành công trong cửa sổ và các request trạng thái không rõ.
- Kiểm tra namespace/node pools không còn taint/cordon/batch job treo và alert silence đã hết hạn.
- Ghi thời điểm `T_service_recovered`, tính RTO và so với 10 phút.
- Xác minh tải phục hồi đủ representative; trường hợp traffic thấp do client đã bỏ đi không phải dấu hiệu hệ thống đã xử lý tải peak.

## 8. Kịch bản RDS switchover: thử đường dữ liệu riêng biệt

**Không thực hiện đồng thời** với thử nghiệm pod eviction lần đầu. Khi đã có baseline ổn, có thể diễn tập **manual primary/secondary switchover** của **RDS MySQL lab instance** chạy High-availability/Cluster Edition được hỗ trợ. Chỉ DBA hoặc người được phê duyệt thực hiện qua console/API chính thức; không tự tắt primary host hoặc dùng network fault injection trên managed database.

### 8.1. Trước thao tác

1. Xác nhận RDS là **multi-zone** với primary và standby/secondary ở AZ khác nhau, engine/version/billing/instance ID đúng.
2. Backup/PITR đang hoạt động và database không chứa dữ liệu có giá trị thật.
3. Có 100 đơn hàng giả/transaction IDs và phép kiểm tra counts/keysets/checksum sau failover.
4. Ứng dụng dùng **RDS endpoint** thay vì IP primary. Connection pool có timeouts, retry budget và reconnection; code ghi có idempotency key.
5. Mở dashboard RDS Service Availability, switchover logs, CloudMonitor, Hikari metrics và ARMS traces.
6. Chọn mốc `T_fault` khi sự kiện switchover thực sự bắt đầu; lịch thực hiện chỉ là reference.

### 8.2. Trong switchover

- DBA sử dụng **Primary/Secondary Switchover** được Alibaba Cloud hỗ trợ cho loại instance đó, giữ timestamp và request ID.
- Application có thể gặp lỗi connection reset/SQL transaction timeout trong thời gian chuyển.
- Theo dõi failed checkout, tình trạng kết nối lại, RDS instance status và log switchover.
- Không “chữa” lỗi bằng cách tắt TLS, tăng connection pool gấp 10 hoặc lặp lại `INSERT` đã có khả năng commit.
- Nếu failover ảnh hưởng nhiều services, incident commander phối hợp theo runbook, không tiếp tục diễn tập để lấy số liệu.

### 8.3. Kết thúc và giới hạn bằng chứng

Tài liệu RDS nêu endpoint vẫn giữ nguyên sau switchover, nhưng connection đang tồn tại **bị đóng**, nên phải kiểm tra ứng dụng tự tái kết nối và retry transaction một cách an toàn. **Thời gian switchover ngắn được công bố không phải bảo đảm toàn bộ user journey chỉ gián đoạn cùng số giây đó**; connection pool, DNS, ORM, transactions và clients có thể kéo dài thời gian phục hồi ứng dụng.

Đối soát từng **acknowledged order ID**, tổng số tiền giả, foreign key references và query kết quả. Nếu replication mode là async hoặc degraded, không khẳng định `RPO=0` từ switchover status một mình.

**Manual switchover** kiểm tra primary/secondary path, nhưng không tái hiện đầy đủ **mất toàn bộ AZ đồng thời** (ALB, network, ACK pods và RDS). Trong báo cáo nêu phạm vi được bao phủ, những đường chưa kiểm tra và lý do.

## 9. Kịch bản OSS và các dependencies phụ trợ

### 9.1. Kiểm chứng OSS ZRS mà không gây sự cố AZ thật

Trong lab:

1. Kiểm tra OSS bucket **Redundancy Type = ZRS** hoặc nguồn metadata được công bố cho bucket tại region/storage class tương ứng.
2. Dùng hai pods ở hai AZ upload và read cùng file test; so checksum chuẩn được ứng dụng tính và access policy.
3. Mô phỏng một pod/AZ workload không còn phục vụ, rồi thử từ AZ sống đọc/ghi OSS thành công.
4. Giả lập OSS client timeout/5xx bằng **mock/stub có kiểm soát**, quan sát retries/backoff/idempotency.
5. Không chạy lệnh thực sự làm hỏng AZ OSS: OSS là managed service và không thể “tắt một zone của OSS” qua kịch bản drain node.

**Chứng minh đạt:** cấu hình redundancy phù hợp và data path từ AZ sống hoạt động; điều này **không chứng minh** failover nội bộ của OSS đã được kích hoạt. Tính năng AZ redundancy được đánh giá dựa trên service design và tài liệu hỗ trợ, không gán kết quả test node là proof của storage infrastructure fault tolerance.

### 9.2. Session, queue và consumer ownership

Nếu `order-api` có session/state nằm duy nhất trong pod memory, khi AZ A lỗi khách hàng có thể bị logout hoặc mất idempotency state. Giải pháp: dùng external session state khi có yêu cầu hoặc stateless JWT thích hợp, nhưng vẫn quản lý revocation/security; không sao chép JWT secret không kiểm soát.

Với message queue:

- Phân biệt producer đã publish, broker đã nhận, consumer đã xử lý và side effect đã commit.
- Consumer ở AZ sống có thể nhận lại event do ACK bị mất trước `ack`; sử dụng event ID/idempotency key và durable dedup.
- Có backpressure, retry budget/DLQ và TTL theo nghiệp vụ. Không xóa backlog để làm metric đẹp.
- Một broker/Redis/mysql bên ngoài ACK nếu lại chỉ có một AZ thì vẫn là SPOF. Kiểm tra kiến trúc HA riêng cho từng dịch vụ, không suy luận từ việc app dùng ACK.
- Nếu dùng ApsaraMQ/RocketMQ hay Redis managed, cần kiểm tra topology/service edition, zone distribution và failover behavior cụ thể trong account/region; bài không khẳng định mọi edition đều tự HA.

### 9.3. Phương án mô phỏng hư hỏng mạng

Một phương án fault-injection khác là **network latency, packet loss hoặc chặn đường tới dependency** trong namespace/node pool lab. Chỉ dùng công cụ có thể giới hạn **đúng pod/namespace/target IP**, có TTL và cách hoàn nguyên; tránh thao tác security group/VPC route toàn VPC hoặc chặn RDS dùng chung.

Để không gây ảnh hưởng ngoài phạm vi, bài mặc định dùng **dependency stub** trả timeout/503 trên một số requests, rồi đo circuit breaker, retry budget và error budget. Đừng gọi đây là “thử mất AZ thật”; đó là bài test **khả năng ứng dụng chịu network/dependency failure**.

### 9.4. Ma trận coverage của các thử nghiệm

| Thử nghiệm | Có thể chứng minh | **Không** thể kết luận |
|---|---|---|
| Cordon/drain nodes AZ A | Voluntary evacuation; scheduling qua AZ B; app/readiness, PDB, capacity. | Hành vi khi toàn AZ mất điện/mạng; PDB khi node crash; ALB zone failover thật. |
| RDS manual switchover | App reconnection, transaction handling, RDS role change, dữ liệu kiểm chứng. | Đồng thời mất ALB/ACK/network ở AZ RDS primary. |
| OSS read/write với AZ A pods bị drain | Network path từ AZ B, bucket policy, client retry/permissions. | Internal OSS ZRS failover ở tầng provider. |
| Mock network loss | Deadline, circuit breaker, DB/OSS client resiliency, retry budgets. | Thời gian khắc phục outage VPC/AZ ngoài đời. |
| Kịch bản tổng hợp đã được duyệt | Tương tác nhiều fault domains trong phạm vi sandbox. | Disaster recovery **toàn region**, nếu không có mô phỏng riêng. |

Đặt **mức độ tin cậy của kết luận** trong báo cáo theo coverage. Không báo “chúng tôi đã chứng minh AZ disaster recovery production” khi mới thử `kubectl drain` một node lab.

## 10. Đo thực tế trong và sau fault

### 10.1. Timeline chuẩn UTC

Ví dụ **dữ liệu giả lập** cho bài thử pod/node:

| UTC | Sự kiện | Nguồn bằng chứng |
|---|---|---|
| 09:00:00 | Fault injection start ở lab node AZ A | Change record / kubectl events |
| 09:00:25 | ALB healthy backend count giảm | ALB monitoring |
| 09:00:40 | Synthetic ghi nhận checkout 5xx tăng | Probe và ingress logs |
| 09:00:55 | On-call nhận thông báo | Alert receiver |
| 09:01:20 | Chuyển/lập lịch pod replacement ở AZ B | ACK events |
| 09:02:50 | Pods AZ B đạt Ready và request p99 giảm | ACK + ARMS |
| 09:04:10 | Checkout SLI đạt điều kiện **3 cửa sổ liên tiếp** | Synthetic/ingress |
| 09:05:00 | Uncordon và bắt đầu hậu kiểm | Change ticket |
| 09:10:00 | Data reconciliation và cleanup hoàn tất | RDS/OSS IDs + runbook |

Theo quy ước `MeasuredRTO=T_service_recovered−T_fault`, bài mô phỏng đạt **4 phút 10 giây**. Không tính từ khi on-call ack đến lúc pod Ready vì như thế sẽ bỏ thời gian phát hiện và thời gian ứng dụng chưa phục vụ được.

### 10.2. Tác động lên SLO và error budget

Giả sử trước drill còn **800 bad requests** trong cửa sổ rolling 30 ngày có 1.200.000 requests hợp lệ. Trong fault window có thêm **250 bad requests**:

\[
B_{\mathrm{used}} = 800 + 250 = 1050
\]

\[
B_{\mathrm{remaining}} = 1200 - 1050 = 150
\]

Cửa sổ SLO **vẫn đạt 99,9%** tại thời điểm tính minh họa, nhưng đã tiêu 87,5% budget (1.050/1.200). Một sự cố khác nhỏ có thể làm vi phạm SLO; cần cân nhắc freeze deployments hay tăng thử nghiệm/phòng ngừa theo chính sách error-budget.

Trong báo cáo thật, rolling request count có thể biến động khi cửa sổ trượt và các requests cũ rời window. Không “cố định mẫu số 1.200.000” để báo cáo hàng tuần nếu traffic đã thay đổi; tính lại SLI từ nguồn dữ liệu thực.

### 10.3. Phép đối soát RPO và tính đúng

Ví dụ lab ghi lại:
- `orders_confirmed_before_fault`: danh sách 10.000 order IDs đã nhận **ack success**.
- `orders_confirmed_during_fault`: danh sách 100 order IDs có response success trong sự cố.
- `orders_ambiguous`: 12 requests timeout nhưng chưa biết transaction đã commit.
- `orders_recovered`: snapshot sau khi AZ ổn định.

Đầu tiên truy vấn order IDs trong **confirmed** và đối chiếu set equality/tổng số tiền giả; không chỉ `COUNT(*)`. Với 12 requests ambiguous, tra cứu bằng **idempotency key** để biết đã tạo chưa rồi mới cho phép replay. Nếu có confirmed order thiếu trong DB phục hồi, ghi **data loss detected** và mở incident: không tự ghi RPO=0.

Có thể so thêm:
- OSS object IDs/checksums tương ứng với confirmed orders;
- event IDs/outbox trạng thái producer–consumer, DLQ và side effects;
- RDS logs/switched primary, binlog/replication mode, backup recoverable point;
- application traces/logs và idempotency store để không double-charge hoặc tạo hóa đơn trùng.

**RPO đo thực tế** khi dùng backup restore phải dựa vào thời điểm restore point và dữ liệu restore được; khi dùng HA failover, nên dùng **watermarks/committed transaction evidence**. Nếu test không thể chứng minh mọi acknowledged write còn tồn tại, kết quả báo cáo là **INCONCLUSIVE** hoặc **FAILED** theo tiêu chí nghiệp vụ, không làm tròn thành 0 phút.

## 11. Runbook RB-AZ-OUTAGE: khi một availability zone suy giảm

**Trigger:** cùng lúc nhiều nodes/pods ở một zone `NotReady` hoặc unreachable, ALB backend healthy giảm, RDS switchover, synthetic checkout 5xx và SLO burn rate tăng. **Owner:** Incident Commander (IC), platform/ACK on-call, DBA, network on-call và service owner.

**Severity:** tùy user impact, không gán SEV chỉ vì tên AZ. Nếu đa số requests checkout thất bại hoặc có rủi ro mất dữ liệu, ưu tiên escalation cao; nếu chỉ một node lab bị drain mà user journey vẫn đạt SLO, severity có thể thấp hơn.

### 11.1. Phút đầu: xác minh vùng lỗi và bảo vệ người dùng

1. **Xác định phạm vi:** account, region, AZ, services, thời điểm đầu tiên, lượng khách hàng bị ảnh hưởng; kiểm tra liệu có chung một deployment/change hay sự cố provider.
2. **Kiểm tra hai nguồn độc lập:** ALB healthy backend/error rate và ACK node Ready/zone events, thêm CloudMonitor/RDS status hoặc synthetic probe từ ngoài cluster. Không kết luận “mất AZ” từ một log app đơn lẻ.
3. **Đóng băng thay đổi không cần thiết:** tạm dừng rollout, node recycle, batch jobs và load tests liên quan theo owner; đừng tiếp tục fault injection trong lúc production thật đang sự cố.
4. **Giảm tải có kiểm soát:** rate limit batch, giảm retries, ưu tiên giao dịch quan trọng, backpressure với queue. Không cắt bỏ toàn bộ traffic cần thiết chỉ để giảm biểu đồ lỗi.
5. **Xem ALB backend và mạng:** còn healthy targets ở AZ sống không? Có SG/VPC route/DNS/connection issue chung nào? Đừng xóa listener/ALB để “ép failover” không có approval.
6. **Xem RDS primary:** có switchover hay không, endpoint vẫn dùng được không, pool reconnect, replication và data correctness. Không ép manual failover lần hai khi chưa hiểu trạng thái.
7. **Xem ứng dụng/ACK:** pods Pending vì topology hard constraint, thiếu vSwitch IP hoặc ECS stock? Node autoscaler được phép scale vào AZ sống không? Có PDB/daemonsets/probes chặn recovery?
8. **Thông báo:** IC ghi incident ID, SLI impact, RTO target, next update, risk to data, từng action và owner.

### 11.2. Kế hoạch mitigation theo nguyên nhân

| Nguyên nhân đã xác minh | Mitigation trước tiên | Điều kiện dừng |
|---|---|---|
| Pods chỉ nằm trong AZ hỏng | Bổ sung/khởi động node capacity ở AZ còn lại, điều chỉnh scheduling qua controller ACK; kiểm tra HPA/PDB. | Không đủ IP/EC2? Kiểm tra EPC/ECS quota và chi phí; không tạo resource sai account. |
| ALB không còn backend healthy | Kiểm tra target registration, health probes, SG, port/path và readiness; chỉ hướng traffic tới backend đã xác minh. | Cần tắt health checks hoặc mở SG rộng bất thường. |
| RDS primary AZ không sẵn | Đợi/kiểm tra automatic switchover, reconnect, query status, DB CPU/connections. | Replication diverged hoặc transaction commit không rõ, cần DBA trước khi ghi lại. |
| RDS vẫn khỏe nhưng pool storm | Giới hạn connection/retry, dùng backpressure/scale hợp lý; theo dõi DB max connections. | Hành động gây thêm downtime hoặc có nguy cơ duplicate payment. |
| OSS LRS hoặc đường OSS không truy cập | Xác định bucket redundancy và endpoint/region; dùng backup/DR được hỗ trợ theo RPO. | Không có đường dữ liệu nhất quán; không công bố ảnh đã khôi phục khi checksum chưa đạt. |
| Thiếu telemetry | Sử dụng synthetic/ALB dự phòng, sửa pipeline SLS/ARMS. | Không có bằng chứng để xác nhận phục hồi; giữ incident mở. |
| Lỗi ở nhiều AZ đồng thời | Mở rộng phạm vi incident tới region/network/shared service, kích hoạt DR tương ứng. | Không ép chuyển region nếu chưa có RPO/RTO, replication và data-owner approval. |

Không hứa “failover sang AZ B trong 30 giây” cho toàn application nếu chưa có dữ liệu thử nghiệm. Hành vi của ALB/RDS/ACK là các quá trình **khác nhau**; RTO end-to-end phụ thuộc đường chậm nhất, user journey, thời gian phát hiện và mức headroom còn lại.

### 11.3. Điều kiện service recovered và đóng incident

Đóng incident chỉ khi:
- Synthetic check và request SLI đạt ngưỡng liên tục trong cửa sổ được thống nhất.
- Có đủ backend healthy/ready pods ở AZ sống để chịu tải thực tế; p95/p99 không xấu vượt SLO.
- RDS endpoint hoạt động, pool có kết nối, replication/failover logs được review; writes được đối soát, không double commit.
- OSS objects và metadata cần thiết truy cập được từ app, checksum/ACL không sai.
- MQ consumers/backlogs trong ngưỡng nghiệp vụ, DLQ không tăng không kiểm soát.
- Monitoring từ SLS/ARMS/CloudMonitor còn hoạt động và alert được gửi đúng on-call.
- Đã hoàn nguyên thay đổi thử nghiệm, giải phóng reserved resources không còn cần thiết, hoặc mở ticket rõ owner/ETA cho phần còn tồn tại.

**RTO phục hồi** và **thời điểm incident resolved** có thể khác nhau: có thể service đã khỏe nhưng người trực vẫn cần một cửa sổ theo dõi, đối soát dữ liệu và dọn thay đổi. Tránh làm đẹp RTO bằng cách dời `T_fault` tới lúc on-call bắt đầu điều tra.

### 11.4. Failback sau khi AZ lỗi phục hồi

Đừng tự chuyển primary RDS về AZ ban đầu hoặc ép pods rebalance ngay khi provider báo một AZ đang lên lại. Cần:

1. Chờ zone health ổn định và dữ liệu/replication status đáng tin.
2. Xem capacity headroom và scheduler placement; pods hiện tại có đủ phân tán theo fault domain không?
3. Nếu cần cân bằng lại, dùng rolling update/drain **có kiểm soát**, PDB và health gating.
4. Đánh giá RDS nếu có lịch primary/secondary switchover; không thực hiện manual failback không cần thiết.
5. Bảo vệ network/instance quota để tránh startup stampede, DB connection storm và chi phí bất thường.
6. Theo dõi ít nhất một chu kỳ traffic đại diện, cập nhật capacity plan và error budget.

**Failback là một change độc lập**, có thể cần maintenance window, phê duyệt và rollback riêng.

## 12. Kế hoạch vận hành và trách nhiệm của đội dự án

### 12.1. Vai trò RACI rút gọn

| Hoạt động | Migration/Project lead | SRE/ACK | DBA | Security/IAM | Product owner |
|---|---|---|---|---|---|
| Định nghĩa SLO và chấp nhận user impact | C | R | C | C | **A** |
| Thiết kế multi-AZ, node capacity | C | **A/R** | C | C | I |
| Kiểm chứng RDS multi-zone/RPO | C | C | **A/R** | C | I |
| Quyền lab và fault injection | A | R | R khi DB involved | **R** | I |
| Bắt đầu hoặc dừng game day | **A** | R | C | C | I |
| Theo dõi SLO/alert, RTO | C | **A/R** | R cho DB | I | I |
| Ký duyệt kết quả và corrective actions | **R** | R | R | R | **A** |

`A` = Accountable, `R` = Responsible, `C` = Consulted, `I` = Informed. Mỗi thao tác ảnh hưởng DB/RAM/network phải có **owner có thẩm quyền**; bảng không thay policy của doanh nghiệp.

### 12.2. Các giai đoạn đề xuất cho capstone

| Giai đoạn | Công việc | Điều kiện chuyển bước |
|---|---|---|
| **G1 — Design** | SLI/SLO, RTO/RPO, fault map, architecture, budget và risk register. | Product/SRE/DBA đồng ý định nghĩa. |
| **G2 — Build** | Triển khai ALB, ACK đa AZ, RDS multi-zone, OSS ZRS, IAM/monitoring, smoke tests. | Healthy, correct, quan sát đầy đủ. |
| **G3 — Baseline** | Load test an toàn, đo headroom, data checksum, on-call và error-budget dashboard. | Đạt SLO trước fault, không có NO DATA. |
| **G4 — Game day** | Node pool AZ fault simulation, riêng RDS switchover, OSS dependency tests. | Stop conditions được tôn trọng, có timeline. |
| **G5 — Verify** | Đo RTO/RPO/SLI, đối soát orders, cost, so với tiêu chí. | Evidence đủ để PASS/FAIL/INCONCLUSIVE. |
| **G6 — Improve** | Postmortem, update IaC/runbooks, diễn tập lại phần FAILED. | Corrective actions có owner và cách kiểm thử. |

Người học không cần mua mọi dịch vụ doanh nghiệp ở môi trường nhỏ nếu chi phí vượt khả năng; có thể **mô phỏng** phần không được cấp quota bằng stub, nhưng báo cáo phải đánh dấu rõ **mô phỏng ≠ đã triển khai và kiểm chứng cloud service thật**.

## 13. Mẫu hồ sơ kết quả và bảng chấm điểm

### 13.1. Báo cáo diễn tập dạng YAML quản trị

~~~yaml
# Mẫu báo cáo, KHÔNG phải Alibaba Cloud API config hay kết quả thật.
game_day:
  id: "CAPSTONE-AZ-LAB-01"
  module: "CLOUD_PROVIDERS_ALIBABA"
  environment: "isolated-lab"
  region: "ap-southeast-1"
  affected_zone: "<actual-zone-id>"
  approved_by: "<change-authority>"
  incident_commander: "<owner>"
  scope:
    - "ACK dedicated lab nodes in one zone"
    - "RDS switchover as a separate approved drill"
    - "OSS read/write from surviving zone"
  objectives:
    availability_slo: 0.999
    latency_slo: 0.99
    latency_threshold_ms: 1200
    rolling_window_days: 30
    rto_minutes: 10
    rpo_minutes: 5
  measurements:
    fault_start_utc: "<timestamp>"
    detected_utc: "<timestamp>"
    acknowledged_utc: "<timestamp>"
    service_recovered_utc: "<timestamp>"
    measured_rto_seconds: "<computed>"
    measured_rpo_seconds: "<verified-or-inconclusive>"
    eligible_requests: "<measured>"
    bad_requests: "<measured>"
    error_budget_consumed: "<computed>"
    peak_requests_per_second: "<measured>"
    surviving_zone_pods_ready: "<measured>"
    acknowledged_orders_missing: "<measured>"
    ambiguous_orders_reconciled: "<measured>"
    duplicate_business_effects: "<measured>"
  evidence:
    dashboards: ["<slo-dashboard>", "<alb-metrics>", "<rds-availability>"]
    logs: ["<sls-query>", "<ack-events>", "<change-id>"]
    data_validation: "<checksum-and-id-set-report>"
    cost: "<billing-and-resource-report>"
  assessment:
    design_review: "PENDING"
    preflight: "PENDING"
    rto: "INCONCLUSIVE"
    rpo: "INCONCLUSIVE"
    availability_slo: "INCONCLUSIVE"
    data_integrity: "INCONCLUSIVE"
    cleanup: "PENDING"
    final_status: "INCONCLUSIVE"
~~~

Không đổi `final_status` sang `PASS` chỉ vì mọi pods đã Ready. Cần có **đường dẫn evidence thực tế** và owner xác nhận; có thể đặt `PARTIAL` khi một kịch bản PASS nhưng kịch bản RDS hoặc coverage còn thiếu.

### 13.2. Rubric 100 điểm

| Tiêu chí | Điểm | Cách đánh giá |
|---|---:|---|
| **Định nghĩa SLI/SLO** | 15 | Mẫu số đúng, good/bad/excluded rõ, có error budget/burn-rate và dữ liệu NO DATA. |
| **Kiến trúc đa AZ** | 20 | ALB, ACK placement/capacity, RDS edition/zone, OSS ZRS và stateful dependencies không có SPOF hiển nhiên. |
| **IaC/security** | 10 | RAM least privilege, SG/VPC, secret handling, tags, reproducible manifests. |
| **Quan sát và alerting** | 15 | Ingress + app + DB + synthetic, cảnh báo/tuyến trực và correlation IDs có kiểm tra. |
| **Diễn tập an toàn** | 15 | Preflight, stop conditions, blast radius, đúng scope, fault/rollback logs. |
| **RTO/RPO và dữ liệu** | 15 | Timestamp UTC, service-level RTO, order idempotency/reconciliation, không tự nhận RPO=0. |
| **Chi phí và cải tiến** | 10 | Cost baseline vs failover, postmortem, owner/deadline và repeat drill. |
| **Tổng** | **100** | Mỗi nhóm cần evidence; không có evidence phải ghi INCONCLUSIVE. |

Đề xuất: đạt từ **80/100** và **bắt buộc không có lỗi dữ liệu nghiêm trọng** để công nhận capstone. Nhóm đạt điểm kiến trúc cao nhưng làm mất orders/commit trùng phải **chưa đạt**, dù tổng điểm theo các mục khác cao.

### 13.3. Câu hỏi phản biện khi bảo vệ dự án

1. Vì sao ALB có hai AZ không bảo đảm `order-api` chịu lỗi một AZ nếu toàn bộ pods nằm trong một AZ?
2. Với 6 pods, tải 120 req/s và mỗi pod chịu 25 req/s, vì sao AZ còn 3 pods không đủ capacity?
3. `DoNotSchedule` và `ScheduleAnyway` khác nhau thế nào sau khi một topology domain không còn node?
4. PDB hỗ trợ voluntary eviction nhưng vì sao không bảo vệ được khỏi AZ mất điện đột ngột?
5. Vì sao RDS HA Edition **single-zone** khác **multi-zone**? Điểm khó của ứng dụng khi RDS switchover?
6. Vì sao RDS endpoint giữ nguyên không có nghĩa transaction cũ chắc chắn đã commit?
7. Vì sao bucket OSS LRS không thay thế ZRS cho mục tiêu chịu lỗi AZ?
8. Tại sao một SLO request-based 99,9% không có nghĩa có đúng 43,2 phút downtime bất kể traffic?
9. Làm thế nào phát hiện synthetic probes báo xanh nhưng người dùng thật không tạo được đơn?
10. Trong báo cáo, khi nào phải dùng `INCONCLUSIVE` thay vì `PASS` hoặc `RPO=0`?
11. Nếu failover làm số pods tăng gấp đôi trong AZ sống, rủi ro ở RDS và chi phí là gì?
12. Nếu một service còn lỗi 3% nhưng dùng lỗi giả trả HTTP 200, SLI phải thiết kế thế nào để không bị đánh lừa?

## 14. Chi phí, security, rollback và dọn dẹp

### 14.1. Đánh đổi chi phí của multi-AZ

| Nguồn chi phí | Vì sao phát sinh | Cách kiểm soát |
|---|---|---|
| ECS/ACK worker capacity | Duy trì pods/nodes ở ít nhất hai AZ, extra headroom trước fault. | Rightsizing, HPA/node scaling có giới hạn, đo RTO trước khi giảm warm capacity. |
| ALB và data transfer | ALB capacity, network traffic, traffic chuyển qua các AZ. | Theo dõi LCU/QPS, bandwidth và cấu hình vùng; không giảm AZ vì tiết kiệm ít phí nhưng mất SLO. |
| RDS High-availability/Cluster | Node standby, storage, backup, IOPS/capacity. | Định cỡ đúng theo peak và failover, chọn edition theo RPO/RTO thay vì rẻ nhất. |
| OSS ZRS | Redundancy cao hơn LRS, storage class và requests. | Lựa chọn bucket/class theo yêu cầu dữ liệu, lifecycle/retention có kiểm soát. |
| Telemetry | SLS ingest/retention, ARMS tracing và CloudMonitor. | Sampling phù hợp nhưng không bỏ mất nguồn SLI đủ mẫu; retention theo policy. |
| Drill/chaos | Test nodes, extra provisioned capacity, synthetic requests, network và logs. | Sandbox budget cap, TTL, cleanup, dùng dữ liệu nhỏ và loại bỏ tài nguyên sau test. |

Không có một công thức chi phí chung để nói “HA tăng 30% bill”; giá phụ thuộc region, instance types, backup, storage redundancy, số zone và traffic. Đo **Expenses and Costs**, tags, actual ECS-hours, RDS billing, ALB, OSS và log usage để có **cost per successful checkout** trước/sau drill.

### 14.2. Guardrails về quyền và dữ liệu

- RAM/STS least privilege cho application, monitoring, IaC, drill operator và DBA; không dùng AccessKey root hoặc `AdministratorAccess` cho demo.
- Kubernetes RBAC chỉ cho phép fault injection vào namespace/node pool chuyên dụng, có change ID và audit.
- Không chia sẻ credential, internal IP sensitive, dữ liệu người dùng hoặc payment tokens vào logs và báo cáo.
- Bảo vệ backups và KMS keys riêng khỏi principals có quyền chạy drill; không xóa backup để tiết kiệm chi phí thử nghiệm.
- Khi mô phỏng AZ failure, **không** tác động các thành phần managed/shared: RDS, ALB multi-tenant, VPC routes hoặc OSS nếu không có workflow và approval riêng.
- Alert production không được silence vì các experiments trong sandbox. Nếu cần silence lab alerts, phải ghi scope và TTL.
- Sau thử nghiệm, xóa test data theo retention, thu hồi credentials tạm, tắt test jobs/triggers, kiểm tra billed resources không còn ngoài dự kiến.

### 14.3. Rollback runbook cho game day

1. **Dừng fault injection:** không mở rộng tác động sang node/zone thứ hai.
2. **Hoàn nguyên các nodes lab:** `uncordon`/gỡ taints theo đúng danh sách và kiểm tra trạng thái Ready; không gỡ taints dùng để bảo vệ production.
3. **Khôi phục workload config** từ manifest/commit được duyệt nếu có thay đổi HPA, PDB, topology spread hoặc traffic routing.
4. **Không tự ép RDS failback:** DBA xác minh new primary và transaction consistency trước bất kỳ thay đổi DB nào.
5. **Khôi phục quan sát:** query SLS, ARMS/CloudMonitor, synthetic và alert notifications hoạt động sau fault.
6. **Đối soát business data:** các requests ambiguous được giải quyết qua idempotency key và query status, không replay hàng loạt.
7. **So cost và cleanup:** dừng synthetic load tests, xóa extra lab instances do game day tạo sau khi chắc không còn cần giữ evidence.
8. **Chốt change:** lưu ảnh/links dashboards, timeline UTC, phạm vi coverage và các ticket cần sửa.

**Tất cả các bước liên quan mất dữ liệu hoặc môi trường production phải được dừng và phê duyệt riêng.** Trạng thái “RTO PASS” không cho phép bỏ qua kiểm tra RPO hoặc bảo mật.

## 15. Hậu kiểm (postmortem) và cải tiến sau diễn tập

Một bài diễn tập tốt là bài **phát hiện được điểm yếu trước khi nó ảnh hưởng khách hàng**. Postmortem không đổ lỗi cho người trực mà tìm nguyên nhân hệ thống.

### 15.1. Cấu trúc báo cáo

~~~text
Exercise ID: CAPSTONE-AZ-LAB-01
Scope: one dedicated ACK lab node pool, zone A
Observed fault: controlled node cordon/drain; not a real AZ outage
Start UTC: 2026-11-29 09:00:00
Detected UTC: 2026-11-29 09:00:40
Service restored UTC: 2026-11-29 09:04:10
Measured RTO: 4m10s
RTO objective: <= 10m  -> PASS (trong scope lab)
Availability SLI: <measured percentage and denominator>
Error budget consumed: <measured requests and fraction>
RPO: <measured or INCONCLUSIVE after data reconciliation>
User impact: <failed/slow requests and retry outcomes>
What went well: synthetic alert routed and AZ B pods took traffic
Gaps: <pending pods, resource headroom, DB connections, missing telemetry>
Action items: <owner, due date, validation and repeat drill>
Coverage limitation: ALB zone/network failure and OSS ZRS internals untested
Approval: <SRE / DBA / product owner>
~~~

Mọi số liệu trong ví dụ là **giả lập**. Khi chạy bài thật, thay bằng timestamps và metric evidence; nếu không có nguồn dữ liệu xác thực, ghi `UNKNOWN` hoặc `INCONCLUSIVE`.

### 15.2. Các dạng corrective actions thường gặp

| Kết quả diễn tập | Cải tiến | Cách chứng minh |
|---|---|---|
| Tất cả pods tập trung AZ A | Thêm topology spread/node pool balancing và capacity per-AZ. | Placement snapshot trước/sau, rerun drain lab. |
| Pods AZ B Ready nhưng thiếu throughput | Prewarm, giới hạn autoscaler latency, tuning CPU/DB, failover capacity. | Load test 100% peak trong một AZ vẫn đạt SLO. |
| ALB unhealthy lâu | Sửa health path, backend registration, SG và readiness. | Access logs/backend healthy, synthetic recovery nhanh hơn. |
| App không reconnect sau DB switch | Timeout/driver/pool retry có giới hạn, idempotency, reconnect tests. | RDS switchover riêng và order reconciliation. |
| Một vài acknowledged orders mất | Rà replication mode, write semantics, backup/RPO và data-owner risk. | Test tập dữ liệu, so idempotency IDs và commit log. |
| Retry storm khi AZ mất | Single retry layer, backoff+jitter, budget, circuit breaker/bulkhead. | Attempts per logical request có giới hạn sau fault. |
| Monitoring không có dữ liệu | Giám sát độc lập, sửa log pipeline và no-data alert. | Canary alert và synthetic probe được nhận. |
| Chi phí tăng cao sau failback | Dọn node pool thừa theo policy và kiểm tra tags. | Billing/inventory không còn resource không được duyệt. |

Nếu chạy lại sau thay đổi, **giữ tải và fault shape tương đương** để biết cải tiến thực sự có hiệu quả, nhưng đồng thời bảo đảm mọi kiểm thử vẫn an toàn và nằm trong ngân sách.

## 16. Checklist cuối cùng trước khi nộp capstone

- [ ] SLO gồm chỉ số availability/latency, phạm vi request, đơn vị, window, target, owner và rules cho missing data.
- [ ] Có tính toán error budget và burn rate bằng **số lượng requests thực**, không chỉ đổi % sang phút.
- [ ] RTO/RPO được định nghĩa với timestamp và hành trình người dùng, không suy từ SLA cloud.
- [ ] ALB được cấu hình đa AZ, backend healthy ở các AZ dự kiến.
- [ ] ACK nodes và pods được kiểm tra actual placement, có capacity/quotas/IP của AZ còn lại.
- [ ] TopologySpread/PDB/health probes đã được hiểu đúng; không gán PDB chức năng ngăn mất node đột ngột.
- [ ] RDS không phải Basic/single-zone cho mục tiêu HA; primary/secondary topology và replication mode được xác nhận.
- [ ] App dùng RDS endpoint, reconnect và idempotency cho tình huống transaction response mất.
- [ ] OSS bucket dùng ZRS khi yêu cầu và được hỗ trợ; checksums/permissions/backup được kiểm tra.
- [ ] External sessions, queues và background jobs không trở thành SPOF trong một AZ.
- [ ] CloudMonitor/ARMS/SLS/synthetic có dashboard, alert routing, no-data signal và trace correlation.
- [ ] Lab fault injection chỉ ảnh hưởng dedicated resources; có approval/stop condition/rollback.
- [ ] Kết quả phân biệt rõ **node drain** với **mất AZ thật**, RDS switch và OSS provider resilience.
- [ ] Bài đo có UTC timeline, user-visible SLI, request counts, p95/p99, burn rate và RTO.
- [ ] Đã đối soát acknowledged/ambiguous order IDs, event IDs, OSS object keys và RPO hoặc ghi INCONCLUSIVE.
- [ ] Manual failover và các thay đổi DB thực hiện riêng, không ép trong production.
- [ ] Báo cáo có RACI, risk register, ngân sách, bằng chứng, score và corrective actions với owner/hạn hoàn thành.
- [ ] Sau drill đã uncordon/dọn resources lab, mở lại alerts và kiểm tra hóa đơn.

## 17. Tài liệu tham khảo chính thức

Tài liệu dưới đây được dùng để đối chiếu hành vi Alibaba Cloud năm 2026. Trước khi thực hành, cần kiểm tra **region/zone, edition, instance type, quyền và phiên bản tài liệu** hiện hành.

1. [Alibaba Cloud ACK — Recommended configurations for cluster high availability architecture](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-high-availability-architecture-recommend-configuration) (2026): node pools đa zone, topology spread, PDB và health checks.
2. [Alibaba Cloud ACK — Auto scaling overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-overview/) (17/09/2026): HPA/compute resource scaling, node provisioning và giới hạn.
3. [Alibaba Cloud ACK — Enable rapid multi-zone auto scaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/configure-auto-scaling-for-cross-zone-deployment) (14/09/2026): giới hạn multi-zone scaling, zone-specific node pools và placeholders.
4. [Alibaba Cloud Service Mesh — DR for zone-level failures](https://www.alibabacloud.com/help/en/asm/sidecar/use-cases/use-asm-to-implement-disaster-recovery-to-deal-with-zone-level-failures) (2026): cách cô lập workloads/nodes và định tuyến khi một AZ suy giảm.
5. [Alibaba Cloud ASM — SLO overview](https://www.alibabacloud.com/help/en/asm/sidecar/use-cases/slo-overview-1694487233437) (21/09/2026): SLI, error budget, burn rate và multi-window alerting.
6. [Alibaba Cloud ALB — High availability and disaster recovery features](https://www.alibabacloud.com/help/en/slb/application-load-balancer/functional-characteristics) (2026): ALB triển khai nhiều AZ.
7. [Alibaba Cloud ALB — Create and manage ALB instances](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances) (10/2026): vSwitch IP planning, chọn AZ và health checks.
8. [Alibaba Cloud ALB — Supported regions and zones](https://www.alibabacloud.com/help/en/slb/application-load-balancer/supported-regions-and-zones) (26/10/2026): vùng hỗ trợ AZ khác nhau.
9. [Alibaba Cloud RDS — Create an RDS for MySQL instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/create-an-apsaradb-rds-for-mysql-instance-1) (2026): HA/Cluster Edition và multi-zone deployment.
10. [Alibaba Cloud RDS — High-availability Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition) (27/10/2026): primary/secondary, replication mode, auto failover và biến động consistency.
11. [Alibaba Cloud RDS — Manage primary/secondary switchover](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/switch-workloads-over-between-primary-and-secondary-apsaradb-rds-for-mysql-instances) (28/09/2026): switchover thủ công, endpoint và kết nối.
12. [Alibaba Cloud RDS — Disaster recovery solution for MySQL](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/instance-disaster-recovery) (2026): multi-zone failover và thử kết nối lại.
13. [Alibaba Cloud OSS — Storage redundancy types](https://www.alibabacloud.com/help/en/oss/user-guide/overview-of-storage-redundancy-types/) (01/09/2026): ZRS/LRS và sự khác biệt giữa mất zone và mất region.
14. [Alibaba Cloud OSS — Create a ZRS bucket](https://www.alibabacloud.com/help/en/oss/user-guide/zrs) (08/10/2026): cấu hình và chi phí redundancy.
15. [Alibaba Cloud SLS — Storage redundancy](https://www.alibabacloud.com/help/en/sls/storage-redundancy) (26/08/2026): tính sẵn sàng của vùng lưu logs.
16. [Alibaba Cloud ActionTrail — Product overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): audit các thay đổi kiểm thử/production.
17. [Kubernetes documentation — Pod topology spread constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): `maxSkew` và `whenUnsatisfiable`.
18. [Kubernetes documentation — Disruptions and PodDisruptionBudget](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary/involuntary disruptions và ranh giới PDB.
