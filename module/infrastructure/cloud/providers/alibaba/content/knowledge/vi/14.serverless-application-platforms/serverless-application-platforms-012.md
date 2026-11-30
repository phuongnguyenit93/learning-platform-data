# So sánh chi phí và giới hạn vận hành giữa FC, SAE và ECS

Khi chọn nơi chạy một ứng dụng trên Alibaba Cloud, câu hỏi “dịch vụ nào rẻ nhất?” có thể gây hiểu nhầm. Một **Function Compute (FC)** chạy 500 mili giây để xử lý file mới có cách tính phí hoàn toàn khác **Serverless App Engine (SAE)** giữ hai ứng dụng luôn sẵn sàng và **Elastic Compute Service (ECS)** giữ hai máy ảo chạy 24/7. Cùng yêu cầu nghiệp vụ nhưng mỗi giải pháp có chi phí compute, mạng, lưu trữ, giám sát và vận hành khác nhau. Không thể so một đơn giá vCPU hoặc một đơn vị **CU** rồi kết luận ngay.

**FC** hướng tới thực thi function theo HTTP request hoặc sự kiện; **SAE** host ứng dụng/web/microservices với vòng đời ứng dụng được quản lý; **ECS** trao cho người dùng quyền điều khiển VM/OS, cùng trách nhiệm cấu hình bảo mật, patch và vận hành. “Serverless” không có nghĩa miễn phí hay không có giới hạn. FC vẫn có quota, cold start, retry, thời gian thực thi tối đa và phí giữ instance ấm; SAE không mặc nhiên scale-to-zero cho mọi microservice; ECS có thể rất kinh tế khi workload ổn định và tận dụng các loại cam kết hoặc Spot.

Bài học thuộc chương **Serverless và nền tảng ứng dụng** của module **CLOUD_PROVIDERS_ALIBABA**. Module hướng dẫn xây dựng ứng dụng trên Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS và cơ sở dữ liệu tới container, serverless và tích hợp sự kiện, với mục tiêu bảo mật, mở rộng, giám sát và kiểm soát chi phí. Tình huống xuyên suốt gồm **pipeline xử lý ảnh theo OSS event**, **API Spring Boot đặt hàng 24/7** và **batch theo lịch**.

> **Mốc tham chiếu: 29/11/2026.** Hạn mức, phương thức tính phí, hỗ trợ khu vực, phiên bản ứng dụng và giá có thể thay đổi. Các hệ số CU bên dưới được diễn giải từ tài liệu Alibaba Cloud công bố trong năm 2026; **giá USD minh họa không phải báo giá cho tài khoản thực**. Trước khi chi tiền, lấy giá từ Billing/Price Calculator cho region, edition, account, chương trình ưu đãi và ngày thực hiện.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **FaaS**, **managed application hosting** và **IaaS** qua FC, SAE, ECS.
2. Lập mô hình **FC CU từ invocation, active/idle vCPU, RAM và disk**, không dùng một giá phẳng/request.
3. Tính **SAE CU từ resource-seconds theo application edition**, hiểu phí khi replicas còn chạy.
4. Tính **ECS instance-hours/seconds**, nhận biết Subscription, Pay-as-you-go, Spot, Saving Plans và phí disk/EIP.
5. Giải thích **scale-to-zero**, cold start và điều kiện hỗ trợ khác nhau giữa FC và SAE.
6. So sánh quota, maximum runtime/memory, payload, network, OS/runtime, concurrency và tính sẵn sàng.
7. Thiết kế capacity cho burst, API thường trực, batch và nhu cầu nhiều Availability Zones.
8. Đưa **RDS, OSS, ALB/CLB, NAT, EIP, SLS/ARMS, EventBridge/SMQ và công vận hành** vào TCO.
9. Đọc đúng điểm hòa vốn, chạy sensitivity analysis và xây dựng ma trận ra quyết định theo SLO.
10. Hoàn thành lab tính toán và thẩm định phương án **mà không triển khai tài nguyên tính phí**.

## 2. So sánh kiến trúc ở ba mức trừu tượng

~~~mermaid
flowchart TB
    USER["Client / OSS event / API request"]
    USER --> F["FC: function + trigger + runtime"]
    USER --> S["SAE: application + managed replicas"]
    USER --> LB["ALB / CLB"]
    LB --> E["ECS: VM + OS + process"]
    F --> D["RDS / OSS / Tablestore"]
    S --> D
    E --> D
    F -. "Metric / logs" .-> OBS["CloudMonitor / SLS / Billing"]
    S -. "Metric / logs" .-> OBS
    E -. "Metric / logs" .-> OBS
~~~

| Tiêu chí | Function Compute 3.0 | Serverless App Engine 2.0 | Elastic Compute Service |
|---|---|---|---|
| Đơn vị deploy | Function, code/image, trigger, version/alias | Application và instances/replicas | ECS VM và ứng dụng trên OS |
| Kích hoạt | HTTP/event/async/cron | Web/microservice/job theo lifecycle | Process/service/cron/consumer |
| Công quản trị OS | Nền tảng đảm nhiệm | Nền tảng đảm nhiệm | Do đội ứng dụng/SRE |
| Billing compute | **CU** từ invocation và tài nguyên active/idle | **CU** từ vCPU/RAM/disk resource-seconds | Instance price × thời gian giữ compute |
| Khi không có request | Min=0 thường không dùng compute; min>0 có thể phí idle | Replica còn chạy thường vẫn có usage; zero có điều kiện | Running vẫn tính instance |
| Co giãn | Theo invocation/quota, instance concurrency | Auto scaling app-level theo metric/lịch | ESS Auto Scaling quản lý VM |
| Cold start | Runtime/image/initializer/VPC | Image/JVM/registration/readiness | VM boot, user data và app warmup |
| HTTP web | HTTP trigger/custom runtime | App/web endpoints, load balancer | Service trên VM + LB |
| Sự kiện OSS | Native/EventBridge trigger | Consumer/app integration riêng | Consumer/worker riêng |
| Runtime giới hạn | Timeout, memory, event payload, instance resources | Linux container, image/quotas, application edition | Instance family, OS và quota |
| Persistent state | Đưa ra RDS/OSS/Tablestore/NAS | Đưa ra RDS/OSS/NAS | Có EBS, vẫn cần backup/HA |
| Quyền hệ thống | Ít quyền host | Application/container-level | Root/OS/kernel theo chính sách |
| Chọn ban đầu | Job ngắn/burst/event-driven | Spring Boot/Spring Cloud, web/microservice | Custom OS, daemon, baseline lâu dài |

**Không nhất thiết chọn một nền tảng cho cả hệ thống.** Một API đặt hàng trên SAE có thể phát event để FC resize ảnh; database trên RDS, data ở OSS, batch chạy trên ECS Spot. Điều quan trọng là mỗi thành phần đáp ứng đúng hợp đồng xử lý và SLO.

### 2.1. FC: function là đơn vị công việc

Trong **FC 3.0**, triển khai handler và chọn HTTP/event trigger, CPU/RAM/disk, role, VPC, logging và lifecycle. Invocation synchronous chờ kết quả; asynchronous có queue và chính sách retry/callback. FC quản lý provisioning và instance reuse, nhưng code phải tự chịu trách nhiệm idempotency, authorization, retries của nghiệp vụ và độ bền dữ liệu.

### 2.2. SAE: application là đơn vị công việc

**SAE** cho phép deploy Java JAR/WAR, image hoặc artifact theo loại ứng dụng; hỗ trợ Spring Cloud/Dubbo, service discovery, release/canary, cấu hình, QPS/response time-based scaling và monitoring. Không cần vận hành một Kubernetes cluster, nhưng vẫn phải chọn spec, min/max replicas, startup/readiness và network đúng.

### 2.3. ECS: VM là đơn vị công việc

**ECS** cấp máy ảo, system/data disk, image, VPC/security group, RAM role. Nhóm vận hành quản lý daemon, patch, process, metrics, deployment, firewall và disk lifecycle. Dùng **Auto Scaling (ESS)**, launch templates, ALB, nhiều vSwitch/zone và policies khi cần co giãn.

## 3. Muốn so chi phí phải khóa cùng workload và SLO

Chỉ số cần ghi trước khi mở Price Calculator:

| Tham số | Cần đo bằng cách nào? |
|---|---|
| Traffic | RPS 1 phút/5 phút, peak, request count/tháng, idle hours |
| Duration | Handler duration hoặc request CPU/wall time, p50/p95/p99 |
| Memory/CPU | Peak RSS, heap, GC, CPU throttling, I/O wait |
| Concurrency | RPS × duration, request queue, active DB connections |
| Availability | Min healthy replicas, zone failure, uptime, RTO/RPO |
| Cold start | Startup time, frequency, impact đến p95/p99 |
| Dependency | RDS, Redis, OSS, network endpoints, queue/message broker |
| Storage | Temporary, persistent EBS/NAS/OSS, snapshot/backup |
| Runtime | Java/JVM, Python, Windows/Linux, native libraries, root/daemon |
| Security/compliance | RAM roles, VPC, data residency, KMS, audit |
| Deployment | Có cần canary/blue-green, downtime window, rollback? |
| Observability | SLS ingested GB, log retention, tracing sampling, alerts |
| Pricing | Region, edition, time horizon, subscription/plan/Spot, discounts |

**Ví dụ ba tải rất khác:**

- **A — 1.000.000 ảnh/tháng**: mỗi ảnh xử lý 0,5 giây, event đến theo đợt; người dùng không chờ HTTP response.
- **B — API giao dịch 24/7**: p95 yêu cầu dưới 200 ms, ít nhất 2 backend khỏe tại nhiều zone, RDS private.
- **C — Batch 2 giờ/ngày**: xử lý theo lịch, có thể tạm dừng/tạo lại, kết quả được lưu OSS.

Một bảng giá chung không đủ quyết định cho cả ba.

## 4. Billing Function Compute 3.0: không chỉ tính invocation

Theo **FC Billing overview 08/2026**, usage của **elastic CPU instances** được đổi sang **Compute Units (CU)**:

| Billable item | Hệ số FC CPU | Đơn vị gốc |
|---|---:|---|
| Function invocation | **75 CU** | Mỗi 10.000 invocations |
| Active vCPU | **1,0 CU** | 1 vCPU-second |
| Active memory | **0,15 CU** | 1 GB-second |
| Active disk tính phí | **0,05 CU** | 1 GB-second |
| Light-sleep vCPU | **0 CU** | 1 vCPU-second |
| Light-sleep memory | **0,15 CU** | 1 GB-second |
| Light-sleep disk tính phí | **0,05 CU** | 1 GB-second |

Tài liệu nêu **10 GB temporary disk miễn phí** trong active/light-sleep; deep sleep, snapshot, resident instances và GPU có **các hệ số/quy tắc riêng**. Không dùng bảng CPU elastic này để báo giá GPU, resident pool hoặc account hưởng ưu đãi khác.

### 4.1. Công thức FC tối giản

Với min=0, không có idle provisioned, disk dưới mức miễn phí và instance concurrency=1:

\[
CU_{FC}
=N_{\mathrm{invocations}}\frac{75}{10000}
+T_{\mathrm{active}}(v+0.15m)
\]

Trong đó:

- `N_invocations`: số function invocations, **bao gồm các lần retry nếu thực sự chạy**.
- `T_active`: tổng instance active-seconds tính phí, không được nhầm với wall-clock time của cả tháng.
- `v` và `m`: số vCPU và GB RAM được **cấu hình** cho function, không phải CPU thực sự sử dụng.
- Thực tế còn active disk, minimum instances, GPU và state-specific billing.

**Quan trọng:** với instance concurrency >1, nhiều requests chạy chồng lên nhau trong cùng instance; không được cộng thẳng duration của từng request thành instance active time khi chúng chia sẻ khoảng thời gian.

### 4.2. Active, light sleep và deep sleep

| Trạng thái FC | Đặc tính chi phí |
|---|---|
| **Active** | Tính vCPU + RAM + disk hợp lệ; request lỗi sau khi function thực thi vẫn có usage |
| **Light sleep/idle** | vCPU không tính phí, RAM/disk hợp lệ vẫn tính; min>0 có thể giữ instance ấm |
| **Deep sleep** | Theo hệ số và đối tượng lưu snapshot riêng; không được coi là 0 tuyệt đối |
| **Min=0 và không invocation** | Thường không có compute usage, nhưng event bus/OSS/SLS/NAT vẫn có thể phát sinh phí |

**Minimum instances** giảm cold start nhưng không miễn phí. FC có **elastic, resident, hybrid** theo loại instance; pricing và cold-start trade-off khác nhau.

### 4.3. Đơn giá FC và hạn khuyến mãi

Tài liệu pay-as-you-go 2026 công bố giá tier đầu **0,000020 USD/CU**. Một ưu đãi giá đã nêu trong tài liệu có mốc hết hạn **27/08/2026**; tại **29/11/2026** không tự áp mức khuyến mãi đã hết hạn. Giá thực tế còn phụ thuộc region, tier usage, hợp đồng, resource plan và thời điểm.

**Vì sao 404/500 không có nghĩa miễn phí:** nếu invocation đã tới instance và code thực thi, CU vẫn có thể được tính dù handler trả lỗi. Nếu gateway từ chối trước khi có instance chạy, cách tính khác theo quy tắc của FC.

## 5. Billing SAE 2.0: CU nhưng không giống FC CU

**SAE** dùng **Cost Units (CU)** từ runtime instance vCPU/RAM/disk, nhưng hệ số và đơn giá khác FC. Tại **SAE Billing 05/2026**, bản **Standard Edition, default server** có:

| Billable item | Hệ số SAE Standard |
|---|---:|
| vCPU usage | **1 CU/vCPU-second** |
| Memory usage | **0,25 CU/GB-second** |
| Temporary disk vượt quota 20 GiB/instance | **0,015 CU/GiB-second** |

**Lightweight** và **Professional** có hệ số khác; tài liệu 2026 mô tả hai edition này trong giai đoạn **invite-only beta**. Người dùng chưa được cấp có thể chỉ triển khai Standard. SAE cung cấp **20 GiB temporary disk miễn phí/instance** theo billing; đừng đồng nhất với persistent data disk cho database.

### 5.1. Công thức SAE Standard

\[
CU_{SAE}=
\sum_{i=1}^{N_{\mathrm{instances}}}
T_i(1.0\,v_i+0.25\,m_i)
+CU_{\mathrm{disk-extra}}
\]

Trong đó `T_i` là số giây instance `i` còn chạy theo billing mode, không phải chỉ thời gian handler CPU-bound. Đơn giá **Singapore Standard** công bố **0,00001069 USD/CU** trên trang cập nhật 05/2026, chỉ để minh họa; cần đối chiếu **bảng giá của account và ứng dụng edition thực tế**.

**Không lấy CU của SAE nhân USD/CU của FC hay ngược lại.** Cùng một chữ “CU” là hai công thức quy đổi do hai sản phẩm quy định riêng, không phải một loại coin có thể chuyển giữa dịch vụ.

### 5.2. Không phải mọi SAE app được scale-to-zero

Theo FAQ SAE 2.0 04/2026, **scale-to-zero chỉ hỗ trợ web scenarios dùng chế độ CPU allocated when request arrives**; **microservice scenarios không được hỗ trợ scale-to-zero mặc định**. Java/Spring Cloud thường có cold start đáng kể, nên không thể dự toán mọi service sẽ có 0 compute fee lúc ban đêm.

- **SAE Standard microservice 2 replicas 24/7:** có resource-seconds dù ít traffic.
- **SAE web đủ điều kiện scale-to-zero:** có thể dừng toàn bộ replicas khi không có request, nhưng phải đo wake latency và kiểm tra billing state thực.
- **Scheduled start/stop của môi trường dev/staging:** có thể tiết kiệm, nhưng downtime cần được chấp nhận.
- **Application edition, CPU allocation mode và quota** quyết định hành vi cuối cùng, không chỉ nút Auto Scaling.

### 5.3. Chính sách co giãn SAE

SAE hỗ trợ scaling theo **CPU, memory, QPS, response time, TCP connections, CLB metrics** hoặc lịch theo tài liệu. Phải đặt min/max, thresholds, đánh giá time window và warmup. Với Java microservice, startup còn bao gồm JVM, image, registry discovery và DB pool.

Không lấy **CPU=40%** làm bằng chứng ứng dụng còn headroom nếu p95 cao vì chờ RDS.

## 6. Billing ECS: instance-hours, subscription và Spot

| Hình thức | Cách mua | Phù hợp | Nhược điểm |
|---|---|---|---|
| **Subscription** | Trả trước theo kỳ | Workload 24/7 có capacity dự báo được | Dừng VM không hoàn lại phần thời gian đã mua |
| **Pay-as-you-go** | Trả theo thời gian dùng, settled theo chu kỳ | Dev/test, biến động, ngắn hạn | VM idle vẫn tính phí khi giữ compute |
| **Spot** | Giá biến động, có thể bị thu hồi | Batch/stateless overflow | Không bảo đảm đủ capacity khi cần |
| **Savings Plans/Reserved Instances** | Ưu đãi theo commitment/điều kiện | Baseline dài hạn | Underutilized commitment làm giảm hiệu quả |

ECS instance type đóng gói vCPU/RAM và một số đặc tính hardware; **cloud disks, paid images/licenses, public bandwidth/EIP, snapshots, ALB/CLB và RDS** có thể tính riêng. VM không được charge dựa trên HTTP requests.

### 6.1. Stop ECS chưa chắc hết phí

Một **pay-as-you-go ECS Running** tính phí compute dù CPU utilization rất thấp. **Stop Standard Mode** vẫn có thể tiếp tục bill. **Economical Mode** dành cho cấu hình pay-as-you-go/Spot đủ điều kiện mới dừng phí vCPU/RAM và một số phần đi kèm, nhưng **disk/EIP/snapshots** vẫn có phí, system-assigned public IP có thể đổi và **khởi động lại có thể thất bại khi zone thiếu hàng**.

**Lệnh `shutdown` từ trong OS không tự kích hoạt Economical Mode.** Phải chọn stop mode trong Console/API/OOS theo quy định, rồi kiểm tra billing thực. Subscription khi stop không hoàn tiền kỳ đã mua.

### 6.2. Công thức ECS compute

Với số instance `N(t)` và giá theo giờ `P_ECS`:

\[
C_{ECS,\mathrm{compute}}\approx
P_{ECS}\int N(t)\,dt_{\mathrm{hours}}
\]

Nếu giữ **2 ECS suốt 30 ngày**, số instance-hours bằng **2 × 720 = 1.440**. Chi phí compute là **`1440 × P_ECS(hour)`**, cộng disk, network, image và support.

**Auto Scaling (ESS) miễn phí dịch vụ scaling**, nhưng các ECS/SLB/storage/RDS được tạo không miễn phí. Scale-in mà chỉ detach một ECS do operator thêm thủ công có thể để VM còn chạy và tiếp tục tính phí theo lifecycle ownership.

## 7. So sánh đồng hồ tính phí khi nhàn rỗi

~~~mermaid
flowchart LR
  T["Traffic: burst rồi idle"] --> FC["FC min=0"]
  T --> SAE["SAE giữ replicas"]
  T --> ECS["ECS chạy liên tục"]
  FC --> A["CU theo invocation + active duration"]
  SAE --> B["CU theo instance runtime seconds"]
  ECS --> C["Instance price × occupied time"]
  A --> K["TCO + SLO + quota"]
  B --> K
  C --> K
~~~

| Khi nào | FC | SAE | ECS |
|---|---|---|---|
| 0 request, min=0 | Thường 0 compute usage | Chỉ 0 khi mode thật sự có scale-to-zero | Running vẫn chiếm/bill compute |
| 0 request, giữ warm | Memory/disk idle hoặc provisioned fees | Replicas vẫn tạo resource-seconds | VM vẫn tính instance fee |
| Handler lỗi | Request/resource usage vẫn tính nếu đã chạy | Running instance usage vẫn tính | Instance fee vẫn tính |
| Burst 10x | Tăng concurrency/resource usage theo quota | Tăng replicas theo policy | ESS tăng VM, có boot/warmup |
| Scale-in | Giảm active instances nhưng có min/idle | Giảm replicas, tùy min | Release hoặc stop phù hợp để giảm compute |
| Data/DB traffic | OSS/RDS/NAT phí ngoài FC | Phí tương tự ngoài SAE | Phí tương tự ngoài ECS |

**Hai kết luận cần tránh:** “CU của SAE rẻ hơn nên SAE rẻ hơn FC” và “ECS CPU chỉ dùng 10% nên trả 10% tiền”. Cả hai bỏ qua **conversion coefficient, billable duration và architecture**.

## 8. Bài toán A — 1 triệu ảnh/tháng theo OSS event

**Giả định minh họa:** 1 triệu invocations; mỗi function chạy **0,5 giây, 0,5 vCPU, 1 GB RAM**; min FC=0, concurrency=1, không retry/idle/disk billing. Đối chứng SAE/ECS giữ **2 worker thường trực 720 giờ/tháng**, một giả định availability chứ không phải kiến trúc tối ưu duy nhất.

### 8.1. Tính FC

\[
T_{\mathrm{active}}=1\,000\,000\times0.5=500\,000\ \mathrm{s}
\]

\[
CU_{FC}=1\,000\,000\frac{75}{10000}
+500\,000(0.5+0.15\times1)
\]

\[
CU_{FC}=\boxed{7\,500+250\,000+75\,000=332\,500\ CU}
\]

Với **0,000020 USD/CU (tier đầu, tham khảo)**: **USD 6,65** cho phần FC compute/invocation đơn giản. Không tính OSS GET/PUT, storage, SLS, EventBridge, retries, min instances, network.

### 8.2. Tính SAE Standard

Hai instances mỗi chiếc **1 vCPU/2 GB RAM**, cả 30 ngày:

\[
T_{\mathrm{month}}=30\times24\times3600=2\,592\,000\ \mathrm{s}
\]

\[
CU_{SAE}=2\times2\,592\,000(1+2\times0.25)
=\boxed{7\,776\,000\ CU}
\]

Với **USD 0,00001069/CU (Singapore, bản Standard, tham khảo)**: **khoảng USD 83,13** cho resource usage, chưa tính network/monitoring/discount và không đảm bảo throughput thực.

### 8.3. Tính ECS

Giả sử 2 ECS, cùng nhóm công việc:

\[
C_{\mathrm{ECS}}=1440\ \text{instance-hours}\times P_{\mathrm{ECS/hour}}
\]

Nếu dùng **giá giả lập 0,04 USD/instance-hour** (không phải đơn giá thực của Alibaba Cloud) thì tính được **USD 57,60 compute**, cộng phí EBS, EIP, ALB và vận hành.

| Lựa chọn | Compute/resource ước tính | Giả định mang tính quyết định |
|---|---:|---|
| FC | 6,65 USD | Chỉ trả khi invocation thực thi, min=0 |
| SAE Standard | 83,13 USD | 2 workers được giữ sẵn suốt 720 giờ |
| ECS | 57,60 USD | 2 VMs 720 giờ, đơn giá giả lập 0,04 USD/h |

**Không đọc bảng này thành “FC luôn rẻ hơn”.** Nếu phải giữ FC warm instances, hoặc xử lý nặng hơn, số khác; nếu SAE start/stop theo lịch hoặc ECS dùng subscription/Spot, số khác. Còn phải bảo đảm **cùng throughput peak, queue latency và khả năng phục hồi** trước khi so.

## 9. Điểm hòa vốn cho API thường trực

Giả sử một API có request CPU/wall time **0,05 giây**, FC cấu hình **1 vCPU, 2 GB RAM**, không disk billable và không idle. SAE Standard giữ **một instance 1 vCPU, 2 GB** suốt 30 ngày; đây chỉ là bài toán kinh tế, chưa tính HA.

\[
CU_{FC/request}=\frac{75}{10000}
+0.05(1+2\times0.15)=\boxed{0.0725}
\]

\[
CU_{SAE/month}=2\,592\,000(1+2\times0.25)
=\boxed{3\,888\,000}
\]

Với đơn giá tham khảo FC **0,000020 USD/CU**, SAE Singapore **0,00001069 USD/CU**:

\[
C_{SAE}\approx 41.56\ \mathrm{USD/month}
\]

\[
C_{FC}\approx Q\times0.0725\times0.000020
\]

Giải phương trình hòa vốn:

\[
Q^*\approx\frac{41.56}{0.0725\times0.000020}
\approx 28.7\ \text{triệu request/tháng}
\]

**28,7 triệu không phải ngưỡng khuyến nghị production.** Một replica SAE có thể không chịu được peak, FC có cold starts, instance concurrency thay đổi cách tính active seconds, và real requests thường có duration phân bố không đều. Một API còn bắt buộc **2 replicas đa zone** sẽ có model baseline SAE khác. Hãy dùng phép tính này để hiểu **phương pháp**, không phê duyệt kiến trúc chỉ dựa vào nó.

### 9.1. Sensitivity thay đổi kết quả

| Thay đổi | FC | SAE | ECS |
|---|---|---|---|
| RPS ×10, duration giữ nguyên | Invocation/active CU tăng | Có thể giữ replicas nếu còn headroom | Có thể giữ VM nếu còn headroom |
| Handler chậm ×3 vì RDS | Resource duration/concurrency tăng | Có thể tăng replicas nhưng DB vẫn nghẽn | Tương tự |
| SLO p95 chặt hơn | Giữ warm instances, tăng idle fees | Min replicas cao hơn | Min VMs cao hơn |
| No traffic ban đêm | Min=0 tiết kiệm | Chỉ tiết kiệm nếu eligible zero/stop | Chỉ giảm nếu release/economical |
| Giá Spot/subscription ưu đãi | Không áp trực tiếp cho elastic FC | Resource plans có điều kiện | Có thể giảm nhiều nếu baseline rõ |
| Logs ×5 | SLS tăng | SLS/APM tăng | SLS/agent tăng |

## 10. Quota/giới hạn của Function Compute

Tài liệu **FC Quotas and Limits 09/2026** mô tả một số mức tham khảo:

| Giới hạn | Giá trị tài liệu | Hệ quả |
|---|---:|---|
| Instances/account/region | **300** mặc định ở Quota Center | Có thể phải xin quota tăng |
| Triggers/function | **50** mặc định ở Quota Center | Không routing vô hạn bằng triggers |
| Concurrency/instance | **1–200** | Có điều kiện runtime/custom image |
| RAM tối đa/function | **32 GB** | Job cần 64 GB không vừa một function |
| Runtime tối đa | **86.400 s (24 giờ)** | Không dùng suy đoán timeout 15 phút từ cloud khác |
| Temporary disk CPU | **10 GB** | Dữ liệu lớn đưa OSS/NAS |
| Temporary disk GPU | **60 GB** | GPU theo SKU riêng |
| Sync invocation payload | **32 MB** | File lớn nên lưu OSS |
| Async invocation payload | **128 KB**, điều chỉnh tối đa **256 KB** theo điều kiện | Chỉ gửi metadata/key |
| Initializer | **300 s** | Không loading vô hạn |

Các trang cũ đôi khi có quota khác; phải **xem Quota Center của account/region, mục Fixed limits và tài liệu version đang dùng**. Quota chưa được cấp khiến production có thể bị **429/throttle** dù billing estimate rất thấp.

Đối với FC, **instance concurrency >1** được mô tả cho custom runtimes/custom images theo điều kiện; không mặc định built-in event function nào cũng có thể xử lý 200 requests trên một instance.

## 11. Quota/giới hạn của SAE và ECS

### 11.1. SAE theo tài liệu Limits 04/2026

| Giới hạn SAE | Mức tham khảo |
|---|---|
| Instances/application | **50** |
| Total instances/region/account | **300** |
| Network | **VPC bắt buộc**, classic network không hỗ trợ |
| Container OS | **Linux**, không hỗ trợ Windows containers |
| Image registry | Theo hỗ trợ **Alibaba Cloud Container Registry** |
| System disk | **20 GiB** mặc định theo giới hạn sản phẩm |
| Zero replicas | Chỉ web mode phù hợp, không mặc định microservices |

Quyền, region, edition, service version và quota tăng qua support có thể thay đổi giới hạn. SAE xử lý deployment và resource lifecycle nhưng không tự cung cấp network Internet outbound nếu app trong VPC chưa có **NAT/route** phù hợp.

### 11.2. ECS có giới hạn theo nhiều trục

ECS chịu **vCPU/instances quota**, inventory theo Availability Zone, ENI/vSwitch IP, instance family, disk attach, OS/architecture, cloud product access và Spot supply. Không có một giới hạn VM duy nhất áp cho mọi tài khoản.

ECS Auto Scaling cần bảo đảm:

- Có ít nhất hai zones/vSwitches nếu SLO yêu cầu.
- Nhiều instance types đã benchmark để tránh thiếu hàng.
- Launch template/golden image khởi động nhanh.
- ALB health/readiness hoạt động.
- MaxInstances không làm RDS quá tải.
- Scale-in có drain/backup và không làm mất state.

**Tóm lại:** FC có ít OS ops nhưng có runtime/event limits; SAE có ứng dụng được quản lý nhưng quotas/edition restrictions; ECS linh hoạt nhất ở OS nhưng đòi capacity và operational planning.

## 12. Khởi động và mở rộng: thời gian thực khác quảng cáo

~~~mermaid
flowchart LR
  EVT["Traffic spike"] --> F["FC cold/warm instance"]
  EVT --> S["SAE new app replica"]
  EVT --> E["ECS Auto Scaling instance"]
  F --> FA["Handler ready + dependencies"]
  S --> SA["Image/JVM/Nacos/readiness"]
  E --> EA["VM boot/user data/ALB health"]
  FA --> SLO["p95/p99 latency + success rate"]
  SA --> SLO
  EA --> SLO
~~~

Latency tổng có thể ước lượng:

\[
T_{\mathrm{end-to-end}}=
T_{\mathrm{routing/queue}}+
T_{\mathrm{provision/warmup}}+
T_{\mathrm{handler}}+
T_{\mathrm{downstream}}
\]

- **FC**: image/package loading, runtime initialization, VPC connection, SDK client, minimum instances.
- **SAE**: image pull, JVM startup, registry discovery, ConfigMap/secrets, readiness, CLB/ALB registration.
- **ECS**: VM inventory, boot, cloud-init, OS packages, application bootstrap và ALB health.

Đừng dùng một câu “SAE scale trong vài giây” để chứng minh mọi Spring Cloud service có cold start vài giây. Cần đo **p95/p99 dưới tải thực, including rollout và reset instance**.

### Capacity theo Little’s Law

\[
C\approx\lambda\times W
\]

Ví dụ **40 req/s × 0,5 s = 20 concurrent requests**. FC instance concurrency=1 cần khoảng **20 instances** ở steady peak. Khi cho phép concurrency=10, số instance có thể giảm, nhưng CPU/RAM/threads/socket và DB pool vẫn phải xử lý 20 requests; **tăng concurrency không tự tăng throughput**.

Với SAE/ECS, benchmark cho biết **safe RPS/replica**, rồi:

\[
N_{\mathrm{required}}=
\left\lceil\frac{R_{\mathrm{peak}}}
{R_{\mathrm{safe\ per\ instance}}}\right\rceil
+N_{\mathrm{buffer}}
\]

Chọn buffer theo tình huống mất một instance, zone failure, deployment rollout và startup lag. Dự toán chi phí sau khi có số replicas/instances cần thật, không ngược lại.

## 13. Vận hành và trách nhiệm: “managed” không phải “không cần SRE”

**FC** và **SAE** cắt giảm đáng kể nhiệm vụ quản trị host, nhưng không xóa trách nhiệm về code, dữ liệu, bảo mật, latency, quota và kinh phí. **ECS** cho phép tự chủ hơn nhưng bổ sung nhiệm vụ vá OS, bảo vệ SSH, xử lý sự cố VM, golden image, disk và HA.

| Công việc | FC | SAE | ECS |
|---|---|---|---|
| Patch nền tảng compute/host | Alibaba Cloud | Alibaba Cloud | User vận hành |
| Runtime/application dependencies | User | User | User |
| Cấu hình role và IAM | User | User | User |
| Khả năng phục hồi compute | Theo dịch vụ + quota | Replicas/cấu hình ứng dụng | ASG, multi-zone, image |
| Backup dữ liệu nghiệp vụ | User thiết kế ở OSS/RDS | User thiết kế ở OSS/RDS | User thiết kế EBS/RDS/OSS |
| Session/state | External state, idempotency | External state, graceful shutdown | OS/local state cần quản lý cẩn trọng |
| Triển khai ứng dụng | Function version/alias | Application release/canary | Image/VM/CI-CD/rolling update |
| Giám sát business SLO | User | User | User |
| Debug host/root/daemon | Giới hạn | Giới hạn | Kiểm soát đầy đủ |
| Tối ưu chi phí idle | Min instances/concurrency/async | Replica/mode/schedule | Instance hours/discount/economical |
| Khôi phục sau lỗi dữ liệu | User | User | User |

### 13.1. Stateful vs stateless

Một function hoặc container được tái sử dụng **không được coi là kho dữ liệu bền vững**. FC có local temporary disk, SAE có filesystem của container; cả hai có thể mất khi instance được thay. Với ECS, dữ liệu có thể tồn tại trên EBS nhưng vẫn có nguy cơ bị xóa theo **Release with Instance**, snapshot retention hoặc lỗi operator.

Ứng dụng đặt hàng cần RDS/PolarDB/Tablestore phù hợp; upload nên vào OSS; session nên ở Redis/token hoặc data store bền vững. Chuyển trạng thái ra ngoài compute giúp cả ba nền tảng scale-in an toàn hơn.

### 13.2. Scale-in và shutdown

- **FC:** handler phải chịu retry sau timeout, failure destination, duplicate events; không dựa vào cleanup hook để commit transaction.
- **SAE:** cấu hình readiness/liveness, graceful shutdown, thời gian drain của CLB/ALB và xử lý in-flight requests.
- **ECS:** dùng lifecycle hooks/ALB connection draining, drain worker jobs và quan sát activity history trước khi release.

Nếu tác vụ tạo dữ liệu bằng cách PUT lên OSS rồi lỗi trước khi cập nhật RDS, **retry có thể tạo tác dụng phụ trùng** trên mọi nền tảng. Cần idempotency key, output key ổn định và reconciliation.

## 14. Phân tích network, security và data-plane limits

### 14.1. VPC và kết nối downstream

**FC** cần bật VPC access khi function phải gọi RDS/NAS/ECS private trong VPC theo hướng dẫn. **SAE** yêu cầu VPC/vSwitch; instance bên trong VPC không tự có quyền Internet outbound nếu chưa có NAT/route phù hợp. **ECS** triển khai VM với VPC/SG và có quyền cấu hình network sâu hơn.

| Nhu cầu | Câu hỏi phải kiểm tra |
|---|---|
| RDS private | Route/vSwitch/SG có cho phép TCP cổng database? |
| OSS | Dùng endpoint nội bộ đúng region, bucket policy/RAM role hợp lệ? |
| Download image/dependency | Có ACR access, NAT/EIP hoặc private endpoint? |
| Public API | Dùng HTTP trigger/custom domain, ALB/CLB, TLS và WAF thế nào? |
| Cross-zone | Có phí hoặc latency liên zone không; data egress được tính ở đâu? |
| Connection limit | RDS connection pool có chịu được FC concurrency/SAE replicas/ECS count? |
| Observability | Log ingress/egress có bị tính phí hoặc lộ dữ liệu nhạy cảm? |

**VPC reachability khác IAM authorization.** IAM role có quyền OSS `GetObject` không tự mở đường tới private RDS; security group mở cổng không đồng nghĩa DB credentials hợp lệ.

### 14.2. Runtime và OS flexibility

| Ràng buộc | FC | SAE | ECS |
|---|---|---|---|
| Linux/Windows kernel modules | Không cấp quyền host tùy ý | Linux containers, quyền kernel hạn chế | Chọn OS/instance family tương thích |
| Long-lived connections | Cần runtime/instance lifecycle đáp ứng | App-level connections phù hợp hơn | Chủ động TCP service |
| File locking/mount | NAS/OSS integrations có giới hạn | PVC/file mounts theo tính năng | EBS/NAS/raw block tùy kiến trúc |
| GPU | FC GPU SKU có giới hạn/thanh toán riêng | Theo khả năng edition/tính năng | ECS GPU families đa dạng hơn |
| Memory >32 GB/đơn vị chạy | Vượt giới hạn FC function hiện hành | Kiểm tra SAE instance spec/quota | Chọn ECS high-memory type |
| Custom network daemon/agent | Không phải host OS của user | Không có full node control | Có quyền cấu hình host |
| Quản trị thời gian OS | Không dành cho privileged jobs | Container runtime hạn chế | Có cron/daemon/service manager |

Không chọn ECS chỉ vì “cần chạy Java”. SAE triển khai được Java/Spring Cloud; FC cũng có Java/custom runtime. **Lý do chọn ECS phải là yêu cầu kiểm soát, giới hạn, economics hoặc vận hành cụ thể**, không phải một định kiến về ngôn ngữ.

## 15. High availability, SLO và khả năng chịu lỗi

### 15.1. Công thức SLO trước khi so bill

Giả sử một API có **99,9% requests phải dưới 200 ms**. Một kịch bản scale-to-zero tiết kiệm nhưng tạo cold start 3 giây cho 0,5% requests **không đạt yêu cầu**. Một cặp ECS/SAE chạy ở một zone cũng có rủi ro outage cả zone.

Trước so chi phí, ghi:

- **p95/p99 latency** với warm và cold traffic.
- Số backend tối thiểu còn khỏe khi một instance/zone lỗi.
- Thời gian scale-out khi có burst và thời gian readiness sau deploy.
- RTO/RPO của hệ thống ứng dụng, database và object storage.
- Cách traffic fail over, retry, rate limiting và queue backup.
- Ngưỡng lỗi 429/5xx, CPU/GC và DB connection count.

### 15.2. Capacity không đồng nghĩa availability

| Thiết kế | Rủi ro |
|---|---|
| FC min=0 với API latency 100 ms | Cold start/queue wait làm tail latency cao |
| FC min>0 nhưng quota 300 và peak cần 500 | Throttles/429 dù instance ấm |
| SAE 1 replica | Pod/container crash có thể gây gián đoạn |
| SAE 2 replicas cùng zone | Không đáp ứng yêu cầu zone failure |
| ECS 2 VMs nhưng không có health check | Client vẫn gửi đến VM hỏng |
| ECS multi-zone nhưng RDS chỉ một AZ | Compute HA chưa bảo đảm service HA |

**Chọn cùng SLA** cho các phương án trước khi so USD. Nếu FC phải giữ 2 minimum instances để đạt SLA, chi phí sẽ khác ví dụ A; nếu SAE/ECS cần 4 replicas thay vì 2 để chịu peak, chi phí tăng tương ứng.

### 15.3. Monitoring để chứng minh SLO

- **FC:** invocations, errors, duration, cold starts, throttles, async queue backlog, expired messages, async failure destination, instance metrics.
- **SAE:** replicas desired/ready, CPU/RAM, QPS/RT, application errors, JVM/GC, failed deployments, CLB/ALB healthy backends.
- **ECS:** ECS status, node CPU/memory/disk/network, autoscaling activities, host patch/agent health, ALB health, RDS metrics.
- **Chung:** application traces, HTTP 4xx/5xx, p95/p99, SLA burn rate, SLS ingestion, budget burn và external dependencies.

Ngưỡng alert phải dựa trên **baseline workload**, không phải một ngưỡng CPU/latency chung cho mọi platform.

## 16. Bài toán C — Batch chỉ chạy 2 giờ mỗi tối

**Giả định:** batch cần **2 vCPU, 4 GB RAM**, chạy **2 giờ/ngày trong 30 ngày**, không GPU, có thể khởi chạy lại và lưu checkpoint trong OSS/RDS. Tổng thời gian chạy **60 giờ = 216.000 giây/tháng**.

### 16.1. FC active billing

\[
CU_{FC,\mathrm{active}}=
216000(2+4\times0.15)=561600\ CU
\]

Với mức tham khảo 0,000020 USD/CU, resource cost **≈11,23 USD**, cộng invocation, disk, retries và integrations. Job nằm dưới giới hạn runtime 24 giờ của FC 2026 nhưng vẫn phải xác minh **memory, CPU, payload, queue TTL và timeout đã cấu hình**. Nếu task có nhiều bước/side effects, dùng CloudFlow/SMQ có thể giúp orchestration và recovery.

### 16.2. SAE Standard chạy đúng 60 giờ

\[
CU_{SAE}=216000(2+4\times0.25)=648000\ CU
\]

Với mức tham khảo Singapore 0,00001069 USD/CU, phí compute **≈6,93 USD**. Đây là mô hình ứng dụng chỉ hoạt động **60 giờ thật sự**; phải xác nhận app/job có thể **start/stop theo lịch** phù hợp và không cần replicas giữ 24/7.

Nếu SAE vẫn chạy một instance 2 vCPU/4 GB suốt **720 giờ**:

\[
CU_{SAE,24/7}=2\,592\,000(2+1)=7\,776\,000\ CU
\]

Tức resource estimate **≈83,13 USD/tháng** theo cùng đơn giá. Sự khác biệt nằm ở **runtime và khả năng dừng an toàn**, không chỉ ở đơn giá CU.

### 16.3. ECS 2 vCPU/4 GB

Nếu tạo ECS pay-as-you-go theo lịch và **release** sau job, hoặc dừng **Economical Mode** hợp lệ, compute hours gần **60 giờ** (có thể thêm boot/runtime/rounding), tức `60 × P_ECS(hour)`. Nếu giữ ECS Running 24/7 thì **720 × P_ECS(hour)**, gấp **12 lần instance-hours**.

Không vì muốn giảm phí mà xóa một ECS chứa file duy nhất hoặc snapshot quan trọng. Để batch stateless: dùng OSS làm source/target, checkpoint ngoài máy, golden image/container artifact, idempotent resume và kiểm tra dữ liệu trước cleanup.

### Kết luận tình huống C

Không thể khẳng định “FC luôn rẻ nhất cho batch”. **FC thường đơn giản cho event-driven**, nhưng **SAE được start/stop đúng lịch** hoặc **ECS Spot/Paygo** có thể cạnh tranh về compute khi workload đủ dài. Điểm quyết định là **khả năng scheduling, startup overhead, quota, SLO, checkpoint, điều kiện dừng và phí storage/network**.

## 17. TCO: chi phí cloud bill chỉ là một phần

Mô hình **Total Cost of Ownership** nên gồm:

\[
TCO=
C_{\mathrm{compute}}
+C_{\mathrm{storage}}
+C_{\mathrm{network}}
+C_{\mathrm{monitoring}}
+C_{\mathrm{security}}
+C_{\mathrm{support}}
+C_{\mathrm{operations}}
+C_{\mathrm{risk}}
\]

`C_operations` có thể ước lượng bằng **giờ SRE/DevOps × chi phí nhân sự**, nhưng cần nguồn số liệu thật. `C_risk` có thể biểu diễn chi phí kỳ vọng do outage, mất dữ liệu hoặc trễ SLO theo phương pháp doanh nghiệp; nó không phải mục charge trực tiếp của Alibaba Cloud.

### 17.1. Danh mục phụ phí thường bị bỏ sót

| Phụ phí | FC | SAE | ECS |
|---|---|---|---|
| **OSS** | Event input/output, API requests, storage | App upload/download, assets | App upload/download, backup |
| **RDS/Redis** | DB connections và instance fee | Tương tự | Tương tự |
| **ALB/CLB** | Nếu đứng trước function/API gateway | Public ingress, Service | Web/API load balancing |
| **EIP/NAT** | Tùy VPC/Internet access | Tùy outbound VPC | Public IP/NAT/network |
| **SLS/ARMS** | Function logs/traces | SAE logs/APM theo edition | Agent/log ingestion |
| **EventBridge/SMQ** | Trigger routing/retries/destination | Consumer integrations | Worker/queue integrations |
| **EBS/NAS** | NAS mount/temp storage theo giới hạn | Shared filesystem theo edition | System/data disks, snapshot |
| **KMS/Secrets** | Function keys/RAM | Runtime secrets | OS/application secrets |
| **Backup/DR** | External data restoration | External data restoration | Disk/db/image + DR |
| **Human ops** | Trigger/handler/cost guardrails | Deploy/scale/microservice ops | OS, patch, VM, HA, scaling, security |

### 17.2. Cùng mức quan sát mới so được công bằng

Nếu FC bật SLS 30 ngày nhưng ECS không gửi logs, bảng giá sẽ thiên về ECS chỉ vì **mức quan sát thấp hơn**. Cần quy đổi về cùng **log retention, tracing sampling, alerts, backups, audit evidence, RPO/RTO**.

Với SAE **Standard/Lightweight/Professional** có gói monitoring khác nhau, không lấy phí app Standard rồi cộng hoặc bỏ qua các khả năng của Professional sai thực tế. Với ECS, CPU VM rẻ có thể bù lại bằng công vận hành OS/agent/security đắt.

### 17.3. Chi phí của sai lầm hệ thống

FC recursive OSS trigger có thể tăng invocation hàng nghìn lần; SAE auto scaling dựa CPU thiếu guardrails có thể tạo quá nhiều replicas khi DB bottleneck; ECS Auto Scaling có thể giữ disk/EIP cũ sau scale-in. Các thiết kế cần **budget alert, quotas/min-max, tagging, anomaly detection, audit và cleanup runbook**.

## 18. Bảo mật và phân quyền theo nền tảng

### 18.1. Quyền không phải một lớp duy nhất

| Lớp | FC | SAE | ECS |
|---|---|---|---|
| **Control plane** | RAM quyền Create/UpdateFunction, trigger/alias | RAM quyền deploy/configure app | RAM quyền ECS/Create/Stop/Release |
| **Workload identity** | Function execution RAM role + STS | Identity/role theo ứng dụng | ECS instance RAM role + STS |
| **Network** | VPC/SG khi gọi private resources | VPC/vSwitch/SG/NAT | VPC/SG/NACL/OS firewall |
| **OS control** | Không tự quản host | Không tự quản host | Root/users/SSH/patch |
| **Secrets** | Secrets Manager/KMS/env theo chính sách | Secure config/secret manager | Secret manager, OS file permissions |
| **Audit** | ActionTrail/API + FC logs | ActionTrail + app logs | ActionTrail + OS/application audit |

Không đặt **AccessKey Secret** dài hạn trong FC environment, SAE image hoặc ECS user data. Dùng RAM role và credentials ngắn hạn. **VPC reachability không cấp quyền API**, và RAM policy cho phép OSS không tự mở TCP đến RDS private.

### 18.2. Kiểm soát đầu vào và tiêu hao tài nguyên

- FC HTTP trigger public có thể bị lạm dụng gây **CU bill**; bật auth, rate limit và WAF/API Gateway khi cần.
- FC OSS event handler phải validate bucket/key và tránh recursive output prefix.
- SAE public CLB/ALB cần TLS/WAF, health check, auth và bảo vệ QPS.
- ECS cần OS patch, SSH lockdown, security group least privilege và image scanning.
- Cả ba cần egress restriction, IAM least privilege, backup test và nhật ký đủ để điều tra.

**Nền tảng managed không biến code không an toàn thành code an toàn.**

## 19. Chọn theo workload: bảng quyết định

| Trường hợp | Lựa chọn ban đầu | Khi phải đánh giá lại |
|---|---|---|
| Resize ảnh khi OSS ObjectCreated | **FC + OSS trigger** | Job nặng/đòi GPU hoặc data staging lớn |
| HTTP webhook vài lần mỗi ngày | **FC** | Cold start không đạt latency hoặc cần persistent socket |
| API Spring Boot 24/7 | **SAE** | Cần root/kernel tùy biến → ECS; request cực ít → xem FC |
| Spring Cloud/Dubbo microservices | **SAE** | Cần full K8s/CRD/node control → ACK/ECS |
| Batch 2 giờ/ngày | **FC/SAE/ECS tùy số đo** | Duration, price, startup, Spot, job restart |
| Web ít traffic, chịu được cold start | **FC hoặc SAE web đủ điều kiện zero** | SLO p99 nghiêm ngặt → warm capacity |
| CPU-bound workload luôn chạy 24/7 | **SAE/ECS kiểm tra trước** | FC resident/offer đặc biệt có thể cạnh tranh |
| Privileged daemon hoặc custom kernel | **ECS** | Managed FC/SAE không đáp ứng OS control |
| Stateful database trên filesystem | **RDS/PolarDB hoặc ECS + EBS** | Không dùng local temp filesystem của function làm DB |
| Streaming service connection dài | **SAE/ECS** | FC chỉ khi runtime/lifecycle/limits đáp ứng |
| Fan-out routing | **EventBridge + FC/queue** | Nếu cần stateful workflow dài dùng CloudFlow |
| GPU training/large-memory job | **ECS GPU/PAI/ACK hoặc FC GPU theo spec** | Kiểm tra quota, runtime, network và data pipeline |

### 19.1. Chấm điểm bằng hard constraints trước

Quy trình gợi ý:

1. Loại các phương án **không đạt OS/kernel, memory, runtime, protocol và quota**.
2. Loại các phương án **không đạt SLO, availability, RTO/RPO** trong thử tải.
3. Với các phương án còn lại, tính **30/90/365-day TCO** ở normal/peak/failure.
4. Xem vận hành, skill team, tốc độ deploy và mức phụ thuộc sản phẩm.
5. Chọn phương án có **tổng hiệu quả**, không chỉ đơn giá cloud thấp nhất.

### 19.2. Kiến trúc lai thường là đáp án hợp lý

~~~mermaid
flowchart LR
  W["Web/mobile clients"] --> ALB["ALB HTTPS"]
  ALB --> API["SAE: Orders API"]
  API --> DB["RDS / Redis"]
  W --> UP["OSS: Product images"]
  UP --> EVT["EventBridge / OSS trigger"]
  EVT --> FC["FC: Resize / validate"]
  FC --> OUT["OSS: Processed images"]
  B["Scheduled report"] --> ECS["ECS Spot / Paygo batch"]
  ECS --> DB
  ECS --> OUT
  API --> MON["SLS / CloudMonitor"]
  FC --> MON
  ECS --> MON
~~~

Một API chạy SAE liên tục, ảnh xử lý FC theo upload, và batch chuyển ECS theo lịch có thể tối ưu cả công sức quản trị lẫn bill hơn mô hình bắt buộc mọi workload dùng một nền tảng.

## 20. Checklist FinOps và guardrails

| Hạng mục | Câu hỏi xác nhận |
|---|---|
| **Giá** | Đúng region/account/edition/tier, không dùng promo đã hết hạn? |
| **FC min instances** | Có giữ instance ấm không? Có phí idle/snapshot không? |
| **FC retry** | Có exponential backoff, failure destination và idempotency không? |
| **FC concurrency** | Có quota và giới hạn max, không bão hòa RDS? |
| **SAE replicas** | Min/Max và CPU allocation mode có đúng? |
| **SAE scale-to-zero** | App có thật sự đủ điều kiện web mode không? |
| **ECS Running/Stop mode** | VM đã release hay chỉ Stop Standard? |
| **ECS Spot** | Có checkpoint/replace strategy và on-demand fallback? |
| **Disk/OSS** | Có unattached disks, snapshots, noncurrent versions, multipart uploads? |
| **Network** | NAT/EIP/ALB/egress bill theo đường đi nào? |
| **Observability** | SLS/ARMS retention, index, sampling có phù hợp? |
| **SLO** | p95/p99, startup lag, failover và health test đạt? |
| **RTO/RPO** | Có backup/restore test và owner? |
| **Tags** | owner, project, environment, cost-center, billing tags đủ? |
| **Alerts** | Budget, traffic anomaly, 429, error retry, backend unhealthy đã bật? |

### Anti-patterns phổ biến

- **“FC trả theo request nên không tốn phí khi trả 500”**: nếu function thực thi, CU vẫn có thể bị tính.
- **“Giá CU SAE nhỏ hơn thì luôn rẻ hơn FC”**: hai loại CU khác nhau và duration khác.
- **“SAE microservices tự giảm còn 0 khi đêm xuống”**: chỉ web mode đủ điều kiện theo FAQ.
- **“ECS dừng trong OS là miễn phí compute”**: Standard stop vẫn bill; Economical phải chọn đúng.
- **“ECS Spot 90% giảm giá nên nên dùng cho toàn bộ thanh toán”**: gián đoạn có thể phá SLA.
- **“Thêm replicas luôn giảm latency”**: RDS/queue/network bottleneck có thể không được giải quyết.
- **“API trả 202 nghĩa image xử lý xong”**: async acceptance không phải business completion.
- **“FC giới hạn 15 phút như mọi dịch vụ FaaS”**: theo tài liệu FC 2026 max runtime là 24 giờ.
- **“Không cần backup vì đang dùng managed compute”**: compute management khác data durability.
- **“Tắt app/delete VM là hết mọi phí”**: disk, snapshots, LB, SLS, NAT và OSS còn tồn tại.

## 21. Lab A — So sánh tài chính chỉ bằng số liệu giả lập

**Mục tiêu:** tính được ba mô hình phí với cùng workload, hiểu các giả định và chỉ rõ điều kiện mất tính hợp lệ. Không triển khai function/SAE/ECS thật.

### Đầu vào

**Workload X — image processing:**

~~~yaml
# Dữ liệu học tập; không phải YAML nhập vào Alibaba Cloud Console.
workload: image-transform
region: ap-southeast-1
monthlyEvents: 1000000
durationSeconds: 0.5
cpuVcoresPerInvocation: 0.5
memoryGiBPerInvocation: 1
diskExtraGiB: 0
fcMinInstances: 0
retryFactor: 1.0

sae:
  edition: Standard
  instances: 2
  vcpuPerInstance: 1
  memoryGBPerInstance: 2
  hoursPerMonth: 720

ecs:
  instances: 2
  hoursPerMonth: 720
  assumedInstanceHourlyUSD: 0.04 # GIÁ GIẢ LẬP, KHÔNG PHẢI BÁO GIÁ
~~~

### Phần 1 — Viết công thức

- FC CU = `invocations × 75/10000 + active seconds × (vCPU×1 + GB×0.15)`.
- SAE Standard CU = `Σ(instance seconds × [vCPU×1 + GB×0.25])`.
- ECS compute = `instance hours × ECS hourly rate`.
- Phụ trợ = `OSS + RDS + ALB/CLB + SLS + EventBridge/SMQ + NAT/EIP + backups`.

Kiểm tra lần lượt **332.500 CU FC**, **7.776.000 CU SAE**, **1.440 instance-hours ECS**, chưa có phí bổ sung.

### Phần 2 — Bảng tính sensitivity

| Tình huống | FC | SAE | ECS |
|---|---|---|---|
| Traffic 1x | … | … | … |
| Traffic 10x | … | … | … |
| Duration 3x | … | … | … |
| Error/retry thêm 20% | … | … | … |
| FC giữ min=2 / SAE min=2 / ECS min=2 | … | … | … |
| Batch chỉ chạy 60h | … | … | … |
| Yêu cầu 2 AZ HA | … | … | … |
| Tăng log retention từ 30 lên 180 ngày | … | … | … |

Yêu cầu giải thích vì sao **cùng một hệ số traffic** không nhất thiết tăng SAE/ECS phí tức thì nếu còn capacity, trong khi FC invocation/resource billing tăng theo usage.

### Phần 3 — Loại kết quả không hợp lệ

Đánh dấu “invalid comparison” nếu thiếu một trong các điều kiện:

1. Cùng production SLO/availability.
2. Cùng region và các dịch vụ phụ trợ.
3. Cùng workload/traffic và image/package complexity.
4. Cùng logic business và data durability.
5. Giá có hiệu lực, không dùng promo hết hạn.
6. Quota đủ cho peak và có failover.
7. Nhân sự vận hành có mô hình định lượng hoặc đã loại khỏi tất cả phương án nhất quán.

## 22. Lab B — Chọn nền tảng cho API giao dịch 24/7

**Bối cảnh:** API Spring Boot có RDS private, minimum **2 healthy backends**, peak **60 RPS**, benchmark một replica đạt **20 RPS** ở p95 hợp lệ, giờ cao điểm chỉ kéo dài 3 giờ/ngày.

### 22.1. Tính capacity

\[
N_{\mathrm{steady}}=\left\lceil 60/20 \right\rceil=3
\]

Ba replicas chạy đúng ngưỡng benchmark không có dự phòng; đề xuất **4 replicas** khi peak để có headroom, trong khi baseline 2 replicas để chống lỗi một máy (cần kiểm thử cả điều kiện multi-zone).

### 22.2. Phương án SAE

- Giữ 2 replicas trong các giờ thường, tăng 4 trước giờ cao điểm qua scheduled/metric scaling.
- Benchmark startup JVM/Nacos, readiness, graceful shutdown.
- Không giả định scale-to-zero vì đây là **microservice scenario**.
- Chọn Standard/edition được hỗ trợ, tính resource-seconds theo từng khoảng.
- Kiểm tra 50 instances/application quota và chi phí CLB/ALB/monitoring.

### 22.3. Phương án ECS

- Tạo ECS Auto Scaling group có min=2, max thích hợp, nhiều zone/vSwitch, ALB health.
- Dùng launch template/custom image, kiểm tra startup + health.
- So ECS paygo với subscription baseline 2 instances + paygo/Spot overflow (Spot chỉ khi chấp nhận rủi ro).
- Tính EBS system disks, snapshot, EIP/NAT, cloud-init/patch và số giờ SRE.

### 22.4. Phương án FC

- Đóng API theo HTTP function/custom runtime nếu phù hợp.
- Benchmark 60 RPS cùng duration, auth, connection pooling, cold starts, per-instance concurrency.
- Kiểm tra FC quota, max RAM/runtime, min instances và expected CU, tính cả cold start mitigation.
- Đặt async processing cho tác vụ không cần đồng bộ; không đưa DB transaction nhạy cảm vào background mà không có idempotency.

### 22.5. Ma trận quyết định của lab

| Yêu cầu | FC | SAE | ECS |
|---|---|---|---|
| p95 <200 ms đã đo | … | … | … |
| ≥2 healthy backends | … | … | … |
| Multi-zone | … | … | … |
| Scale peak 60 RPS | … | … | … |
| Private RDS | … | … | … |
| Java startup | … | … | … |
| Ngân sách compute 30 ngày | … | … | … |
| Phí LB/RDS/SLS/NAT | … | … | … |
| Tổng giờ ops/tháng | … | … | … |
| RTO/RPO, backup test | … | … | … |
| Quota/region hỗ trợ | … | … | … |
| Quyết định | … | … | … |

**Tiêu chí đạt:** quyết định có **chi phí 30 ngày, kịch bản peak/failure, SLO evidence, quota và chi phí vận hành**, không dựa đơn thuần vào tên “serverless”.

## 23. Runbook kiểm toán chi phí trên account thực (chỉ đọc)

Nếu đã được cấp quyền xem tài khoản Alibaba Cloud, có thể dùng **Billing/CloudMonitor/FC/SAE/ECS Console** theo quyền chỉ đọc:

1. Chọn đúng **account/region/resource group** và mốc thời gian UTC.
2. Trên FC, xuất số invocations, active duration, CPU/memory/disk specs, min instances và CU consumption, kiểm tra async retries/429.
3. Trên SAE, xem edition, app instance-hours/seconds, vCPU/RAM, scaling history, quotas, resource plan deduction và service monitoring.
4. Trên ECS, kiểm tra billing method, instance type, thời gian Running/Stopped, Economical Mode, Auto Scaling group activities và discount coverage.
5. Trong Billing/Cost Management, cộng các phí **EBS/NAS/OSS, ALB/CLB, NAT/EIP, SLS/ARMS, SMQ/EventBridge, snapshots và KMS**.
6. Đối chiếu traffic metrics và usage với business operation count, xem retry amplification/cold starts.
7. Ghi lại **unit prices, effective dates, discount terms, taxes/credit** nếu được phép.
8. Xây bảng **normal, peak, failure/retry**, dự báo 30–90 ngày.
9. Nếu đề xuất thay đổi, tạo change ticket riêng; **không tắt/xóa/scale resources production chỉ để thử tính tiền**.

Không chụp bí mật, AccessKey, nội dung hợp đồng giá, số tài khoản hoặc thông tin khách hàng vào báo cáo không được phân quyền.

### Mẫu báo cáo hoàn chỉnh

~~~text
Module: CLOUD_PROVIDERS_ALIBABA
Lesson: So sánh chi phí và giới hạn vận hành giữa FC, SAE và ECS
Application / Environment / Region:
Account and project cost center:
Measured request profile (p50, peak, idle):
Per-request duration and CPU/memory specs:
Production SLO and availability requirement:
Persistent state and downstream RDS/OSS:
FC: active/idle CU, invocations, concurrency, min instances:
SAE: edition, CU coefficients, instance seconds and min/max:
ECS: types, billing method, instance-hours, disks:
Unit price source + access/effective date:
Quota and unsupported features:
Cold start / scale-out latency:
Baseline cost 30 days:
Peak/Retry/failure scenario:
ALB/CLB, NAT/EIP, SLS/ARMS, OSS/RDS charges:
Operational hours / maintenance responsibility:
RPO/RTO, security and audit:
Decision + rejected options + owner:
Review and change approval:
~~~

## 24. Câu hỏi tự đánh giá

1. FC/SAE/ECS tương ứng với mô hình service abstraction nào?
2. Vì sao giá “USD/CU” FC và SAE không thể so trực tiếp mà không quy đổi usage?
3. FC elastic CPU dùng bao nhiêu CU cho 10.000 invocations theo bảng 2026?
4. Một function FC có 1 vCPU/2 GB RAM, chạy 100 s: phần active CPU+memory bằng bao nhiêu CU?
5. Nếu FC min=0 và không có invocation, còn loại phí nào của kiến trúc có thể phát sinh?
6. Vì sao function trả HTTP 500 sau khi chạy vẫn có thể có compute bill?
7. SAE Standard vCPU và memory có hệ số CU nào?
8. Vì sao SAE web scale-to-zero không suy ra SAE microservices đều scale về 0?
9. Khi nào ECS economical stop giảm compute fee? Disk/snapshot/EIP có chắc hết phí không?
10. Vì sao gọi `shutdown` trong guest OS không giống ECS StopCharging qua API?
11. Nếu 2 ECS chạy 720 giờ mỗi tháng thì có bao nhiêu instance-hours?
12. Tại sao Spot ECS không phù hợp làm toàn bộ baseline của service cần SLA nghiêm ngặt?
13. FC năm 2026 có max memory/runtime/payload nào cần kiểm tra trước khi triển khai job lớn?
14. Một API cần 60 RPS, một replica chịu 20 RPS: tại sao 3 replicas có thể chưa đủ để giữ SLO khi lỗi?
15. 40 req/s xử lý 0,5 s cần concurrency xấp xỉ bao nhiêu?
16. Tăng FC per-instance concurrency lên 10 có bảo đảm throughput tăng 10 lần không?
17. Khi job chạy 60h/tháng, vì sao SAE/ECS 24/7 lại có chi phí khác rất nhiều?
18. Một bài báo giá lấy FC promotional price đã hết hạn 27/08/2026 có còn đúng ở 29/11/2026 không?
19. Kể ít nhất 6 phí phụ trợ phải cộng vào TCO.
20. Khi nào nên kết hợp API chạy SAE, trigger chạy FC và batch chạy ECS thay vì dùng một nền tảng?
21. Managed OS có tự bảo đảm backup và application correctness không?
22. Một đề xuất thiếu region, edition, pricing date, load test, quota và SLO có đủ để duyệt production không?

## 25. Tài liệu Alibaba Cloud chính thức

Các đường dẫn dưới đây tham khảo tài liệu đã công bố tới cuối **11/2026**. Trước production cần kiểm tra **giá/limit hiện hành, Console và region của account thực**; trang tài liệu không phải cam kết thương mại.

1. [Function Compute — What is Function Compute](https://www.alibabacloud.com/help/en/functioncompute/what-is-function-compute): mô hình event-driven.
2. [FC — Billing overview](https://www.alibabacloud.com/help/en/functioncompute/billing-overview-of-fc): hệ số CU, active/light sleep, usage.
3. [FC — Pay-as-you-go](https://www.alibabacloud.com/help/en/functioncompute/pay-as-you-go-billing-methods): billing tier, disk, resident/elastic notes.
4. [FC — Quotas and limits](https://www.alibabacloud.com/help/en/functioncompute/limits-of-usage): instances, triggers, memory, runtime, payload.
5. [FC — Instance types](https://www.alibabacloud.com/help/en/functioncompute/instance-types-and-specifications): elastic/resident, active/idle/CPU/GPU.
6. [FC — Instance concurrency](https://www.alibabacloud.com/help/en/functioncompute/configure-the-concurrency-of-a-single-instance): concurrency 1–200 và billing.
7. [FC — Synchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/synchronous-invocations): request rate × duration, throttles.
8. [FC — Asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation): queue, retry, callbacks.
9. [FC — Configure network](https://www.alibabacloud.com/help/en/functioncompute/configure-network-settings): VPC và network settings.
10. [FC — Logging](https://www.alibabacloud.com/help/en/functioncompute/configure-the-logging-feature): SLS, request logs, metrics.
11. [SAE — What is Serverless App Engine](https://www.alibabacloud.com/help/en/sae/product-overview/what-is-serverless-app-engine): application hosting và scaling.
12. [SAE — Billing](https://www.alibabacloud.com/help/en/sae/product-overview/billing-new): CU coefficients, editions, region unit price, disk.
13. [SAE — Application editions](https://www.alibabacloud.com/help/en/sae/product-overview/application-version): Standard, Lightweight, Professional.
14. [SAE — Limits](https://www.alibabacloud.com/help/en/sae/product-overview/limits): VPC, instance quotas, container image.
15. [SAE — Can all applications scale to zero?](https://www.alibabacloud.com/help/en/sae/does-sae-2-0-all-applications-support-shrinking-to-0): web-only eligible case.
16. [SAE — Configure auto scaling](https://www.alibabacloud.com/help/en/sae/configure-auto-scaling-new): QPS/CPU/RT, scheduled policies.
17. [SAE — Auto scaling best practices](https://www.alibabacloud.com/help/en/sae/sae-auto-scaling-best-practices-1): JVM warmup, startup, graceful shutdown.
18. [SAE — Deploy Java applications](https://www.alibabacloud.com/help/en/sae/deploy-java-applications-by-using-a-jar-package): Spring Boot/JAR/WAR deployment.
19. [ECS — Billing overview](https://www.alibabacloud.com/help/en/ecs/billing-overview): compute, disk, image, network.
20. [ECS — Billing methods](https://www.alibabacloud.com/help/en/ecs/overview-of-billing-methods): Subscription, Pay-as-you-go, Spot.
21. [ECS — Instance type billing](https://www.alibabacloud.com/help/en/ecs/instance-types): paygo, subscription, spot.
22. [ECS — Pay-as-you-go](https://www.alibabacloud.com/help/en/ecs/pay-as-you-go-1): granularity và stopped fees.
23. [ECS — Economical Mode](https://www.alibabacloud.com/help/en/ecs/user-guide/economical-mode): stop charging compute, disk still billed, restart risk.
24. [Auto Scaling — Billing](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/billing-rules): ESS miễn phí, tài nguyên đi kèm tính phí.
25. [SAE — Microservice scenarios](https://www.alibabacloud.com/help/en/sae/introduction-to-microservice-scenarios): Spring Cloud, Dubbo và service registry.

**Kết luận:** **FC** là lựa chọn tốt khi code thực thi theo sự kiện và tải biến động; **SAE** thuận lợi cho web/microservices muốn giảm vận hành host mà vẫn giữ app lifecycle; **ECS** hữu ích khi cần quyền điều khiển OS hoặc capacity baseline dài hạn. Không có một lựa chọn luôn rẻ nhất: phải lấy **SLO, giới hạn kỹ thuật, quota và bảo mật làm điều kiện tiên quyết**, rồi tính **mỗi dịch vụ theo đúng đơn vị billing**, cộng **storage/network/monitoring/backup, rủi ro và công vận hành**, so trong cùng một traffic profile trước khi phê duyệt.
