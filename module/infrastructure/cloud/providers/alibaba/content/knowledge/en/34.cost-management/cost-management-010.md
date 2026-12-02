# Ước lượng chi phí FC, SAE và workload container trên Alibaba Cloud

## 1. Mục tiêu học tập và bối cảnh

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, phân quyền RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, tích hợp sự kiện, giám sát và kiểm soát chi phí. Chương **Quản lý chi phí** đưa câu hỏi kiến trúc sang câu hỏi kinh tế: *cùng một khối lượng công việc, lựa chọn nền tảng tính toán nào phù hợp với cả hiệu năng, độ tin cậy và ngân sách?*

Bài **Ước lượng chi phí FC, SAE và workload container** tập trung vào bốn cách chạy ứng dụng:

1. **Function Compute (FC)**: chạy hàm theo sự kiện hoặc HTTP, tính phí trên số lần gọi và mức tài nguyên/thời gian thực thi theo cơ chế hiện hành.
2. **Serverless App Engine (SAE)**: chạy ứng dụng web và microservice như Spring Boot trên PaaS serverless, tính theo cấu hình vCPU/memory/disk và thời gian hoạt động quy đổi sang CU.
3. **Container Service for Kubernetes (ACK) trên ECS**: chạy các pod trên ECS worker nodes, tính chi phí cluster và hạ tầng nodes **kể cả khi pods dùng ít CPU**.
4. **Container serverless**: **Elastic Container Instance (ECI)** và **Container Compute Service (ACS)** tính theo pod và tài nguyên được cấp; không phải mua ECS nodes cố định.

Sau bài học, người học có thể:

- Phân biệt **đơn vị định giá**, **mức tài nguyên cấu hình**, **mức sử dụng thực tế** và **thời gian được tính phí** của FC, SAE, ACK/ECS, ECI và ACS.
- Lập bảng đầu vào: request count, request duration, vCPU, memory, replicas, lịch hoạt động, peak concurrency, storage, network và shared service cost.
- Tính thử **CU** của FC/SAE và chi phí hằng tháng theo **giả định đơn giá được ghi rõ**.
- Xác định tại sao **autoscaling**, **minimum instances**, **cold start**, JVM heap, HPA và pod placement có thể đổi chi phí dù traffic không đổi.
- Chuyển từ **ước lượng trước triển khai** sang **đối chiếu hóa đơn thực tế** và cảnh báo ngân sách bằng Expenses and Costs/Cost Analysis.
- Chọn phương án phù hợp trong khi vẫn đáp ứng latency/SLO, HA/DR, bảo mật và chi phí vận hành.

**Tình huống xuyên suốt:** nền tảng bán hàng có `order-service` Spring Boot (API đơn hàng hoạt động liên tục), `invoice-generator` (xử lý hóa đơn khi có sự kiện), `nightly-export` (batch 1 lần/ngày), RDS MySQL lưu đơn hàng, OSS lưu hóa đơn và SLS/ARMS để giám sát. Nhóm cần dự toán chạy các thành phần này trên FC, SAE hoặc Kubernetes, đồng thời phân bổ phí cho từng dịch vụ.

> **Lưu ý về giá:** Alibaba Cloud có giá theo region, edition, billing tier, cấu hình và chính sách thương mại. Các hệ số/đơn giá có ghi ngày trong bài lấy từ tài liệu chính thức năm 2026 để **học cách tính**, không phải báo giá ràng buộc cho tài khoản của bạn. Trước khi mua, tra Pricing Calculator, màn hình đặt mua và hóa đơn thực tế; giá ưu đãi hết hạn không được coi là giá hiện hành.

## 2. Nguyên tắc đầu tiên: tổng chi phí không chỉ là tiền vCPU

```mermaid
flowchart TD
  Work["Workload / traffic / SLO"] --> Meter["Đơn vị tính của FC / SAE / ACK / ECI / ACS"]
  Meter --> Compute["Compute: vCPU, memory, GPU, replicas, duration"]
  Work --> Edge["ALB/API Gateway/NAT/CDT, network egress"]
  Work --> Data["RDS, OSS, NAS/ESSD, backup"]
  Work --> Obs["SLS, ARMS, CloudMonitor, Prometheus"]
  Work --> Ops["Vận hành: deploy, security, on-call, test DR"]
  Compute --> Total["Total Cost of Ownership (TCO)"]
  Edge --> Total
  Data --> Total
  Obs --> Total
  Ops --> Total
```

Công thức tổng quát:

```text
TCO_tháng =
  Compute_runtime
+ Cluster_control_plane (nếu có)
+ Networking / ingress / egress / CDT
+ Storage / backup / database
+ Logging / tracing / monitoring
+ Registry / CI-CD / security / DR standby
+ Nhân công vận hành (khi phân tích TCO)
- Các ưu đãi/credits/resource plan áp dụng hợp lệ
```

Khi **so sánh cùng một workload**, phải quyết định chi phí nào **giống nhau** và chi phí nào **thay đổi theo lựa chọn nền tảng**. Nếu mọi phương án đều dùng cùng RDS và OSS thì nên trình bày:

- **Compute-only:** giúp hiểu hiệu quả đóng gói workload.
- **Incremental cost:** phần chi phí mới/tăng thêm nếu triển khai phương án đó.
- **Fully loaded cost:** gồm các phần chung được phân bổ (RDS, ALB, logs, NAT, backup, CI/CD).
- **TCO:** cộng cả vận hành, rủi ro phát hành và độ tin cậy.

Không lấy **FC compute-only** so với **ACK đầy đủ ALB/RDS/NAT** rồi kết luận FC rẻ hơn; mẫu so sánh đó đã đếm thiếu chi phí ở một phía.

## 3. Mô hình hóa workload trước khi tính tiền

### 3.1. Chọn đúng profile thay vì dùng một QPS trung bình

| Profile | Đặc điểm | Ví dụ | Hướng cần đánh giá |
| --- | --- | --- | --- |
| **Event-driven, bursty** | Ít việc khi rảnh, nhiều invocation thời điểm ngắn | Sinh PDF hóa đơn khi có đơn | FC; ECI/ACS Jobs |
| **HTTP API 24/7** | Phải phục vụ liên tục, p95/p99 chặt, giữ connection pool | `order-service` Spring Boot | SAE hoặc ACK/ECI/ACS; FC tùy cold start và model |
| **Scheduled batch** | Chạy theo giờ, có thể kết thúc hoàn toàn | Export đơn lúc 02:00 | FC nếu thời lượng/giới hạn phù hợp, container Job |
| **Steady compute** | CPU/memory ổn định nhiều giờ, ít idle | Consumer, worker liên tục | SAE hoặc ACK/ECS Reserved/Savings Plan |
| **Peak lớn, baseline nhỏ** | 2 replicas thường xuyên, scale 10 khi sale | Catalog/search API | SAE autoscale, ACK+HPA/Cluster Autoscaler, ECI/ACS burst |
| **GPU** | Cần VRAM, model load, warm-up, batch | Inference/hình ảnh | FC GPU/ECI GPU/ACS GPU/ECS GPU theo support và giá |

Đừng chỉ nhập “100 request/giây” rồi suy ra số pods. Cần **p50/p95 latency**, CPU time/request, memory working set, JVM startup, kết nối RDS, số request đồng thời, kích thước payload, retries và tỷ lệ lỗi.

### 3.2. Bộ đầu vào tối thiểu

| Biến | Ký hiệu | Đơn vị | Cách xác định |
| --- | --- | --- | --- |
| Số request tháng | `N` | invocations/month | Logs/Gateway/FC/ALB metrics |
| Thời gian xử lý bình quân | `t` | giây/request | APM/ARMS, tải mẫu, phân vị |
| Số vCPU cấu hình | `c` | vCPU/instance | Function config, SAE app spec, pod limit |
| Memory cấu hình | `m` | GB hoặc GiB/instance | Phân biệt đơn vị sản phẩm |
| Số replicas tối thiểu | `r_min` | instances | HA/SLO, cấu hình min instances |
| Số replicas tối đa | `r_max` | instances | Peak capacity/quota |
| Thời gian hoạt động | `H` | giờ/tháng | 24×30=720 giờ hoặc lịch thật |
| Cửa sổ traffic peak | `H_peak` | giờ/tháng | Marketing calendar/metrics |
| Storage tạm/persistent | `d` | GB/GiB | Function/SAE/ECI/ACS/PVC |
| Traffic ra Internet | `E` | GiB/month | CDT, OSS/CDN, ALB, NAT |
| Kết nối RDS | `q` | concurrent connections | Connection pool × replicas |
| Phương án dự phòng | `d_r` | replicas ở region khác | SLO/DR requirement |

**Lỗi phổ biến:** xem **CPU utilization 20%** rồi định giá dựa trên **0,2 vCPU**, trong khi ECI/SAE/FC tính theo **tài nguyên cấu hình/đã cấp và thời gian**, còn ACK/ECS thường tính theo **số node đang chạy**. Utilization thấp là tín hiệu **rightsizing**, không phải đơn vị billing mặc định.

### 3.3. Từ request rate đến concurrency và capacity

Có thể ước lượng sơ bộ theo Little's Law:

```text
Concurrency trung bình ≈ request rate trung bình × average response time

Ví dụ:
  50 requests/s × 0.2 s/request ≈ 10 requests đang xử lý đồng thời
```

Nhưng **10 concurrent requests** không suy trực tiếp ra **10 vCPU**. Một request có thể chờ database/network, nhiều request chia CPU, Java threads/virtual threads có giới hạn riêng. Số replicas phải được **đo từ throughput thực mỗi instance ở mức p95 latency và CPU/memory an toàn**, thêm headroom cho AZ failure, rolling update và peak burst.

### 3.4. Ba scenario dự toán

| Scenario | Traffic | Cấu hình | Mục đích |
| --- | --- | --- | --- |
| **Base** | Traffic tuần bình thường | Min replicas + autoscale vừa đủ | Budget trung tâm |
| **Peak** | Sale/event tăng 3–10 lần (giả định) | Max replicas + network/db scaling | Dự toán rủi ro và quota |
| **Failure/DR** | Mất 1 AZ/region | Standby, traffic chuyển vùng, extra logs/egress | Khả năng vẫn đáp ứng SLO |

Giả định phải ghi bằng số và có owner. Một ước lượng tốt không chỉ có một khoản tổng; nó thể hiện **độ nhạy theo biến** và thời điểm cần cập nhật khi traffic thay đổi.

## 4. Function Compute (FC): quy đổi invocation và thời gian thành CU

### 4.1. Nguyên lý tính phí FC hiện hành

Theo tài liệu **Function Compute Billing** cập nhật 2026, FC dùng **Compute Unit (CU)** làm đơn vị định giá. Các nhân tố chính:

- **Invocations**: số lần function được thực thi, bao gồm event triggers và HTTP invocations.
- **Active vCPU time**: số vCPU cấu hình × thời gian instance hoạt động ở trạng thái active.
- **Memory time**: GB memory cấu hình × số giây được tính phí active hoặc idle phù hợp.
- **Temporary disk time**: phần disk vượt quota miễn phí × thời gian tính phí.
- **Idle/provisioned instances**: có thể phát sinh tiền ngay cả khi không nhận request.
- **GPU**: nếu chọn GPU, còn tính số GPU memory/VRAM và active/idle duration theo GPU series.
- **Outbound Internet traffic**: ghi nhận theo **Cloud Data Transfer (CDT)** hoặc dịch vụ mạng liên quan, không phải luôn nằm trong CU.

FC có **trial CU quota**, **pay-as-you-go** và **resource plans**. Không dùng free quota mặc định trong bản budget dài hạn khi quyền hưởng ưu đãi không chắc chắn.

### 4.2. Hệ số minh họa cho FC CPU elastic instances

Tài liệu pay-as-you-go cập nhật **25/08/2026** mô tả:

| Thành phần | Đơn vị đo thô | Hệ số quy đổi CU |
| --- | --- | ---: |
| Active vCPU | vCPU-second | **1 CU / vCPU-second** |
| Active memory | GB-second | **0,15 CU / GB-second** |
| Invocation | 10.000 calls | **75 CU / 10.000 calls** = 0,0075 CU/call |
| Active/idle disk vượt 10 GB free quota | GB-second | **0,05 CU / GB-second** |
| Light sleep/idle vCPU | vCPU-second | **0** |
| Light sleep/idle memory | GB-second | **0,15 CU / GB-second** |

Có thêm **deep sleep và snapshot charges** với cách tính riêng. Không lấy hệ số của **SAE Standard** hoặc **FC GPU** thay cho FC CPU. Với instance sử dụng delayed release, session affinity, minimum count hoặc các trạng thái ngủ khác, phải đọc quy tắc trạng thái trước khi áp công thức.

```text
FC_CU =
  Invocations * 0.0075
+ Active_vCPU_seconds * 1
+ Active_memory_GB_seconds * 0.15
+ Idle_memory_GB_seconds * 0.15
+ Billable_disk_GB_seconds * 0.05
+ GPU/deep_sleep/snapshot_CU (nếu có)
```

**Chi phí CU** tính theo **bậc giá lũy tiến mỗi region/tháng**, rồi chịu quy tắc làm tròn/hóa đơn hourly và các ưu đãi/resource plans. Tài liệu pay-as-you-go nêu **đơn giá tiêu chuẩn Tier 1 USD 0,000020/CU**, còn website discounted price của một chương trình có thời hạn kết thúc **27/08/2026**; **không sử dụng mức ưu đãi đó cho dự toán sau ngày hết hạn mà không có bằng chứng ưu đãi mới**. Các tier cao hơn có đơn giá khác, phải tách lũy tiến.

**Quy tắc phí tối thiểu:** FC có mức phí tối thiểu **USD 0,01 cho một function trong một giờ có invocation/chiếm tài nguyên** nếu phí CU của function trong giờ đó thấp hơn mức này. Với workload rất ít request rải rác nhiều giờ, điều này ảnh hưởng rõ đến dự toán; không chỉ nhân tổng CU cả tháng rồi kết luận.

### 4.3. Ví dụ tính FC on-demand: invoice-generator

Giả định **một tháng 30 ngày**, cấu hình CPU function và traffic thử nghiệm:

- 1.000.000 invocations/tháng, xử lý trung bình **200 ms** mỗi invocation.
- Mỗi instance cấu hình **0,5 vCPU và 1 GB RAM**, disk tạm dưới 10 GB miễn phí.
- **Minimum instances = 0**, không đặt delayed release làm phát sinh idle CU, không có GPU.
- Giả định **concurrency = 1**, tổng thời gian instance active tương đương tổng thời gian request; không phát sinh thời gian active nền hoặc cold start đáng kể.
- Áp đơn giá **tham chiếu giả định** Tier 1: `P_FC = USD 0,000020/CU`; không xét trial, discount, phí tối thiểu nếu đã vượt trong các giờ, SLS/network/OSS.

Tính:

```text
Active instance seconds = 1,000,000 × 0.2 = 200,000 s
Invocation CU            = 1,000,000 × 0.0075 = 7,500 CU
vCPU CU                  = 200,000 × 0.5 × 1 = 100,000 CU
Memory CU                = 200,000 × 1 × 0.15 = 30,000 CU
Disk CU                  = 0

Total                   = 137,500 CU
Compute-only estimate   = 137,500 × USD 0.000020
                        = USD 2.75 / month (mô hình lý tưởng)
```

**Cách đọc kết quả:** USD 2,75 là **giá trị bài toán với các giả định**, **không phải báo giá hóa đơn thực tế**. Thời gian cold start, retries, active background work, concurrency, provisioned minimum instances, billing granularity và hourly minimum có thể làm phí cao hơn. Nếu cần tải/ghi 1 triệu tệp OSS, SLS logs hoặc outbound response qua Internet, phí các dịch vụ đó có thể lớn hơn phí FC compute.

### 4.4. Minimum instances và chi phí giữ nóng Java

FC đặt **minimum instance count = 0** có thể co về không khi idle; thường không tính phí FC khi không có invocation hoặc tài nguyên còn lưu. Đổi lại, Java Spring Boot hoặc image lớn có thể gặp **cold start** tác động p95/p99 latency.

Nếu đặt `minInstances = 1`, instance giữ nóng có thể được tính phí cả thời gian idle. Dùng cùng cấu hình ở mục 4.3, giả định một instance tồn tại trọn **720 giờ = 2.592.000 giây**, có 200.000 giây active và 2.392.000 giây idle hợp lệ:

```text
Idle memory CU = 2,392,000 × 1 GB × 0.15 = 358,800 CU
Incremental idle compute cost ≈ 358,800 × 0.000020
                             ≈ USD 7.18 / month

Total CU estimate = 137,500 + 358,800 = 496,300 CU
Total compute estimate ≈ USD 9.93 / month
```

Giả định này chỉ để cho thấy **chênh lệch chi phí giữ nóng**. Trong thực tế một tháng có thể cần nhiều instances để xử lý spike, phân bố các active/idle windows khác, có rounding cho provisioned execution, hoặc delayed release. FC 2026 còn có trạng thái light/deep sleep với quy tắc tính phí khác; phải dùng **FC Resource Usage Details** để hiệu chỉnh.

**Không suy ra rằng minInstances=1 chỉ tốn USD 9,93 cho mọi Java service**; điều đó phụ thuộc vCPU/memory, số phiên bản giữ nóng, số instances, thời gian, traffic và điều kiện giá.

### 4.5. FC cho GPU, async và workload dài

Khi function xử lý AI/inference, phải bổ sung **GPU VRAM × active/idle seconds**, CPU, memory, disk và inference requests. Những giới hạn duration/concurrency, latency/cold start, resource pooling và GPU series phải kiểm tra ở đúng region, không dùng công thức CPU đơn thuần.

Với tác vụ bất đồng bộ:

- Số invocation có thể gồm **retry** khi lỗi và các sự kiện phát lại.
- Nếu dùng queue, OSS triggers hoặc EventBridge, chính nguồn sự kiện/queue/storage cũng có hóa đơn riêng.
- Processing job dài cần kiểm tra runtime limits; nếu vượt, cân nhắc container Job trên ECI/ACS hoặc ứng dụng worker dài hạn trên SAE/ACK.
- Các request bị trả HTTP 4xx/5xx sau khi function instance đã chạy **vẫn phát sinh phí thực thi**; HTTP status code không làm miễn tiền.
- Dùng **idempotency** để giảm xử lý lại và tránh duplicate orders/payment, đồng thời giảm các lần invocation không cần thiết.

### 4.6. Khi nào FC là lựa chọn kinh tế?

FC thường hấp dẫn khi traffic rời rạc, xử lý theo event, không cần giữ tài nguyên nóng 24/7, chức năng độc lập hoặc batch ngắn. Nhưng API latency-sensitive cần min instances, long-lived connections, workflow kéo dài hoặc database connection pool có thể làm mô hình FC khác biệt; **phải thử tải và ước lượng cả cold/warm behavior** trước khi quyết định.

## 5. Serverless App Engine (SAE): chi phí theo CU và thời gian sống của ứng dụng

### 5.1. Cơ chế tính phí SAE hiện hành

SAE quản lý hạ tầng chạy JAR, WAR, container image và ứng dụng Spring Cloud/Dubbo/microservice; ứng dụng cấu hình **instances × vCPU × memory** và autoscaling. Tài liệu **SAE Billing** cập nhật **27/05/2026** dùng đơn vị **CU**, nhưng **hệ số không giống FC**.

```text
vCPU_seconds  = Σ(instances_k × vCPU_k × running_seconds_k)
memory_seconds = Σ(instances_k × memory_GB_k × running_seconds_k)
disk_seconds  = Σ(instances_k × max(0, disk_GiB_k - 20 GiB) × running_seconds_k)

SAE_CU =
  vCPU_seconds × factor_CPU(edition, server_type)
+ memory_seconds × factor_memory(edition, server_type)
+ disk_seconds × factor_disk(edition, server_type)

SAE_compute_cost = SAE_CU × price_per_CU(region, commercial_offer)
```

SAE có **20 GiB temporary disk miễn phí cho mỗi app instance** trong trường hợp mặc định được tài liệu mô tả; phần vượt được tính riêng. Runtime được làm tròn tối thiểu 1 giây. Với **SAE Standard** trên **default server**:

| Đơn vị | Hệ số CU |
| --- | ---: |
| 1 vCPU-second | **1 CU** |
| 1 GB memory-second | **0,25 CU** |
| 1 GiB-second disk vượt 20 GiB | **0,015 CU** |

SAE còn có **Lightweight** và **Professional** với hệ số khác; theo tài liệu 2026, hai phiên bản này đang ở **invite-only beta**, người chưa được mời thường được tạo **Standard**. Một số server type như **Hygon** có hệ số riêng. Khi dùng giá SAE trong bảng so sánh, phải ghi **edition, server type, region và ngày giá**.

### 5.2. Ví dụ SAE Standard: order-service 24/7

Giả định ứng dụng Spring Boot với **2 instances** luôn hoạt động:

- Mỗi instance có **1 vCPU + 2 GB RAM**, temporary disk ≤ 20 GiB.
- Chạy **720 giờ/tháng = 2.592.000 giây/instance**.
- Không có biến động autoscaling; cả hai replicas hoạt động đủ tháng.
- **SAE Standard**, **default server**, ví dụ đơn giá tham chiếu tài liệu **Singapore USD 0,00001069/CU** (tài liệu 27/05/2026), không xét resource plan/discount.
- Không tính ALB, RDS, outbound traffic, SLS, ARMS advanced monitoring và MSE.

```text
vCPU_seconds = 2 instances × 1 vCPU × 2,592,000
             = 5,184,000 vCPU-seconds
vCPU_CU      = 5,184,000 × 1 = 5,184,000 CU

Memory_seconds = 2 × 2 GB × 2,592,000
               = 10,368,000 GB-seconds
Memory_CU      = 10,368,000 × 0.25 = 2,592,000 CU

Disk_CU = 0  (nằm trong 20 GiB free/default per instance)

SAE_CU = 5,184,000 + 2,592,000 = 7,776,000 CU
SAE_compute_estimate = 7,776,000 × USD 0.00001069
                     = USD 83.12544 ≈ USD 83.13/month
```

Kết quả **USD 83,13** chỉ là ví dụ theo giá tham chiếu Singapore, chưa áp hóa đơn thương mại thực tế; nếu region khác, dùng `P_SAE_region` tương ứng. Đặc biệt **không cộng phí invocation của FC vào SAE**, vì mô hình SAE đã tính theo app instance × duration/CU.

### 5.3. Ảnh hưởng của autoscaling tới SAE

Giả sử ứng dụng có baseline 2 instances, trong **100 giờ của tháng** cần thêm 3 instances do peak. Mỗi instance vẫn 1 vCPU + 2 GB:

```text
Baseline CU = 7,776,000
Extra instance-seconds = 3 instances × 100 h × 3,600 s/h
                       = 1,080,000 instance-seconds
Extra CU = 1,080,000 × (1 CPU × 1 + 2 GB × 0.25)
         = 1,620,000 CU

Monthly CU estimate = 9,396,000 CU
Extra compute cost ≈ 1,620,000 × 0.00001069
                   ≈ USD 17.32
Total ≈ USD 100.45/month (chưa tính phần khác)
```

Không dùng `maxReplicas=5` và tính như chạy 5 instances suốt tháng nếu autoscale chỉ diễn ra 100 giờ. Nhưng cũng **không dùng average CPU utilization 20% để tự động giảm 80% chi phí**; muốn giảm cần actual scaling/rightsizing và xác nhận min instances, application spec.

SAE billing được ghi nhận theo đơn vị thời gian, **bills có độ trễ sinh**, không xem màn hình billing chậm vài giờ là bằng chứng stop app xong không còn phí.

### 5.4. Scale-to-zero không áp cho mọi Spring Boot microservice

Tài liệu SAE 2.0 cập nhật **01/04/2026** nêu **scale-to-zero chỉ hỗ trợ một số web scenario** trong mode CPU chỉ cấp khi có request; **microservice scenario không hỗ trợ**. Lý do thường liên quan cold start Java và độ trễ phục vụ.

Vì vậy:

- Không đưa **min replicas=0** vào budget của mọi Spring Boot microservice mà không kiểm tra khả năng edition/mode.
- Với web app cho phép scale-to-zero, so sánh số giờ instance thực hoạt động và cold-start cost/SLO.
- Với service dùng service discovery, long-lived connections, scheduled jobs hoặc persistent background work, lập ngân sách baseline khác.
- Khi stop/delete SAE application, các **dịch vụ phụ trợ** như ALB, NAT, RDS, SLS và OSS **không nhất thiết dừng tính phí**.

### 5.5. Phí dịch vụ liên quan SAE

Tài liệu SAE liệt kê các dịch vụ có thể tính riêng:

- **Ingress:** Public/Private ALB, NLB, CLB, API Gateway, MSE cloud-native gateway.
- **Outbound:** NAT Gateway, EIP, CDT và traffic transfer.
- **Data:** RDS/PolarDB, OSS, NAS, Cache, MQ.
- **Service governance:** một số khả năng MSE khác nhau theo SAE Standard/Professional.
- **Observability:** ARMS Advanced Monitoring và SLS có tính phí theo phiên bản/loại tích hợp.
- **Security/DR:** WAF, backups, KMS và region standby nếu dùng.

Một lợi ích của SAE là giảm khối lượng thao tác quản trị node/cluster; lợi ích đó là **TCO vận hành**, không được suy ra là giảm mọi phí dịch vụ kèm theo.

## 6. ACK managed trên ECS: tính theo node, không phải chỉ pod usage

### 6.1. Thành phần hóa đơn ACK

Với **ACK managed clusters**, node chạy workload thường là ECS worker nodes. **ACK managed Pro** theo tài liệu tháng 06/2026 có **cluster management fee theo cluster/giờ**, giá tham chiếu **USD 0,09/cluster-hour**, thay đổi theo region. **ACK managed Basic** không có fee này nhưng vẫn chịu phí cloud resources; không đồng nghĩa “cluster miễn phí”.

Các khoản thường thấy:

| Hạng mục | Đơn vị | Thực tế |
| --- | --- | --- |
| ACK managed Pro control plane | Cluster-hour | Chi phí quản lý, ngay cả khi ít pods |
| ECS worker nodes | Instance-hour hoặc hợp đồng subscription/savings plan | Phát sinh khi nodes vẫn còn chạy, kể cả CPU nhàn rỗi |
| System/data disks | Disk size × duration, snapshots | Tính phí ngoài giá compute tùy cấu hình |
| ALB/CLB/NLB | Instance/LCU và traffic | Ingress và API server tùy kiểu cluster |
| NAT/EIP/CDT | Gateway, CU, bandwidth/traffic | Pod kéo public images, gọi API Internet, trả response |
| NAS/OSS | Storage/requests | Persistent data và object |
| SLS/Prometheus/ARMS | Logs, metrics, traces | Khối lượng thu thập và retention |
| ACR | Registry service/image transfer | Edition và lưu trữ image |
| ECI/ACS virtual nodes (nếu có) | Per pod | Burst compute ngoài ECS node pool |

**ACK dedicated clusters** có mô hình khác, bao gồm việc tự sở hữu ECS master nodes; không lấy công thức managed Pro cho dedicated. **ACK Serverless/ACS** cần xét mô hình riêng ở mục tiếp theo.

### 6.2. Node capacity và bin packing

Kubernetes `requests` dùng để scheduler quyết định đặt pod; `limits` dùng để khống chế tối đa tài nguyên. Trên **ACK ECS nodes**, hóa đơn compute chủ yếu theo **node instance** chứ không theo tổng số requests của pods.

Ví dụ:

```text
Một ECS worker node:
  4 vCPU / 8 GiB memory (nominal)
  Phần dành cho hệ điều hành, kubelet, DaemonSets, system pods: > 0

Một pod order-service:
  requests 0.5 CPU / 1 GiB memory
  limits   1 CPU / 2 GiB memory

Tối đa pod theo lý thuyết raw nominal = min(4/0.5, 8/1) = 8
Thực tế số pod hữu ích < hoặc = 8 do kube/system reserved, memory,
PDB, topology spread, anti-affinity, daemonsets và headroom.
```

Đừng dùng `8 pod/node` làm giả định production mà chưa đo **Node Allocatable** và yêu cầu high availability. Khi trải 2 AZs và cần chịu lỗi một AZ, bạn có thể phải mua nhiều node hơn mức tính toán lý tưởng.

### 6.3. Ví dụ ACK managed Pro: chi phí cố định tối thiểu

Giả định **mô hình đào tạo**, không phải một báo giá ECS thật:

- 1 cluster ACK managed Pro chạy 720 giờ/tháng.
- 3 ECS worker nodes luôn chạy.
- Giả định giá **mỗi ECS node = USD 0,08/giờ**, chỉ để làm phép tính; giá node thật phụ thuộc region, instance family, billing plan.
- Cluster management fee tham chiếu **USD 0,09/giờ**.
- Chưa cộng phí disks, ALB, NAT, ACR, SLS, ARMS, network và RDS.

```text
ACK Pro control plane = 1 × 720 h × $0.09/h = $64.80
Worker compute        = 3 × 720 h × $0.08/h = $172.80
ACK + nodes subtotal  = $237.60/month
```

**Giải thích:** ví dụ này mua **3 nodes có thể chạy nhiều workloads**, không chỉ 2 pods order-service. Nếu cluster dùng chung cho 20 microservices, phân bổ cluster/node cost phải theo **requests, usage, reserved shares, namespace hoặc cost center** với quy tắc rõ ràng. Nếu dành nguyên cluster và 3 nodes chỉ cho 2 pods, unit economics sẽ kém hơn so với sử dụng chung có mật độ cao.

### 6.4. Autoscaling trong ACK chưa chắc giảm ngay tiền

- **HPA** tăng/giảm số **pods**, không trực tiếp xóa ECS nodes; HPA giảm từ 10 pods xuống 2 mà vẫn giữ 5 nodes thì phí 5 nodes còn nguyên.
- **Cluster Autoscaler/Auto Scaling** có thể scale node pool khi pods không cần nữa; phải kiểm tra PodDisruptionBudget, daemonsets, cooldown và quy tắc drain.
- **Kubernetes resource limits/requests** không phải hóa đơn trực tiếp của ACK ECS, nhưng ảnh hưởng **bin packing và số nodes phải mua**.
- **Spot/preemptible ECS** hoặc savings plans có thể giảm đơn giá, nhưng rủi ro bị thu hồi/capacity cần workload chịu được.
- **Multi-AZ** phân tán nodes tăng HA nhưng đôi khi giảm bin-packing hiệu quả; đưa chi phí HA vào baseline.
- **Idle node** thường vẫn tính phí; muốn giảm chi phí cần giảm hoặc giải phóng node theo chính sách thực tế.

### 6.5. Tối ưu ACK bằng đúng dữ liệu

Kiểm tra ít nhất:

1. Node billable hours và instance types (giá thực tế).
2. Node allocatable CPU/memory và tỷ lệ requested/used.
3. Distribution pods qua AZs, fragmentation và overprovisioning.
4. Số nodes có thể scale-in an toàn sau khi tính PDB/headroom.
5. ALB/CLB/NAT, PVC, SLS, ACR dùng chung.
6. Workloads chạy 24/7 và Jobs có thể chuyển sang ECI/ACS theo event.
7. Reserved/Savings Plan coverage vs risk dự đoán baseline.
8. Chi phí migrate/scale/DR drill và operational complexity.

Không đặt requests quá thấp chỉ để scheduler nhồi thêm pods: memory OOM, CPU throttling, latency và sự cố khi một AZ chết có thể khiến **chi phí kinh doanh** lớn hơn tiền cloud tiết kiệm.

## 7. Container serverless: ECI, ACS và trạng thái ACK Serverless

### 7.1. ECI: trả theo cấu hình instance/pod

**Elastic Container Instance (ECI)** chạy containerized workloads mà không quản lý ECS nodes. Có hai kiểu compute billing theo tài liệu **26/08/2026**:

- **vCPU + memory pricing**: phí = (`vCPU configured × vCPU rate + memory configured × memory rate`) × thời gian chạy được tính phí.
- **ECS instance type pricing**: phí theo instance type được chọn, thường dùng khi cần GPU hoặc đặc tính phần cứng cụ thể.

ECI được **billed per second** với hóa đơn theo giờ; bắt đầu tính từ lúc **pull image (Pending)** và dừng khi instance kết thúc (Succeeded/Failed) theo quy tắc của sản phẩm. **Billing theo requested/configured resources, không theo CPU utilization.** Spec không được hỗ trợ có thể bị điều chỉnh, vì vậy phải xem **thực tế spec được ECI chọn**, không chỉ YAML bạn mong muốn.

ECI có phí riêng cho image cache, data cache, expanded temporary storage, disk/snapshot, EIP/NAT và các dịch vụ liên quan. Với ACK hybrid, một pod chạy trên ECI virtual node được tính theo ECI; một pod trên ECS node vẫn được bao phủ bởi giá node ECS. Đừng đếm nhầm cả hai cho cùng compute.

### 7.2. ECI ví dụ hai pod hoạt động liên tục

Đơn giá tham chiếu ECI trong tài liệu 2026 cho mô hình vCPU/memory:

- `P_CPU = USD 0,0000077/vCPU-second`.
- `P_MEM = USD 0,00000096/GiB-second`.

Giả sử 2 pods, mỗi pod **1 vCPU và 2 GiB**, hoạt động 720 giờ/tháng, không GPU/expanded storage:

```text
Per-pod per-second = 1 × 0.0000077 + 2 × 0.00000096
                   = USD 0.00000962/s

Total = 2 pods × 2,592,000 s × 0.00000962
      = USD 49.87008 ≈ USD 49.87/month
```

Đây là tính **ECI compute-only** và chỉ đúng khi áp rates đã giả định, không tính phí mạng/storage/vault, quota, spec adjustments và tài nguyên cluster dùng kèm. Nếu pod được tạo/kết thúc mỗi lần batch, đừng dùng 720 giờ; tính theo tổng thời gian từng pod ở trạng thái billable.

### 7.3. ACS: cách tính dựa trên tổng limits và làm tròn spec

**Container Compute Service (ACS)** cung cấp compute cho pods và cluster; tài liệu **09/10/2026** mô tả:

- Tính phí dựa trên **tổng CPU/memory limits của các containers trong pod**.
- Nếu tổng spec không khớp loại hỗ trợ, hệ thống **round up** lên spec hỗ trợ gần nhất.
- Per-second billing, hóa đơn hourly.
- Formula: `(vCPU × rateCPU + memoryGiB × rateMEM + GPU × rateGPU) × billableSeconds`.
- **Ephemeral storage** có quota mặc định miễn phí theo tài liệu (thường 30 GiB với pod đang chạy); phần vượt và tình trạng hibernation có quy tắc riêng.
- Pod class, QoS, architecture và region đổi hệ số giá.

Ví dụ cùng **2 pods, 1 vCPU/2 GiB**, chạy 720 giờ theo đơn giá tham chiếu **ACS general-purpose default QoS ngoài Trung Quốc đại lục**: `P_CPU = USD 0,00000381/vCPU-second`; `P_MEM = USD 0,00000192/GiB-second`.

```text
Per-pod per-second = (1 × 0.00000381 + 2 × 0.00000192)
                   = USD 0.00000765/s
Total = 2 × 2,592,000 × 0.00000765
      = USD 39.6576 ≈ USD 39.66/month
```

Không kết luận **ACS luôn rẻ hơn ECI hoặc SAE** từ bảng này: khác availability, scheduling, service overhead, region, chính sách mua, QoS và resource specs. Nếu pod yêu cầu `1.5 vCPU / 3.5 GiB` nhưng ACS phải làm tròn lên spec được hỗ trợ, phí thực có thể cao hơn mô hình nguyên. Quyết định cần so sánh thông số thực sau launch.

### 7.4. Cập nhật quan trọng về ACK Serverless

Tài liệu Alibaba Cloud **10/10/2026** ghi: từ **17/02/2025**, **người dùng mới không còn được tạo ACK Serverless cluster theo quy trình cũ**. Người đã có quyền/cluster cũ có thể tiếp tục theo quota hiện có. Khi cần serverless Kubernetes mới, xem:

1. **ACS cluster** dùng Container Compute Service.
2. **ACK Managed Cluster Pro** kết hợp serverless compute qua ECI hoặc ACS (nếu hỗ trợ).
3. Các lựa chọn SAE/FC nếu workload không cần Kubernetes API.

Vì vậy **không đưa ACK Serverless mới vào kiến trúc mặc định cho tài khoản mới** chỉ vì một bài viết cũ còn hướng dẫn nó. Nếu tổ chức đã dùng ACK Serverless, chi phí vận hành phụ thuộc ECI và cloud resources; ACK Serverless Pro control-plane có chính sách phí riêng, tại thời điểm tài liệu 03/2026 ghi phí management đang miễn trong preview. Điều này có thể thay đổi, cần xem console/bảng giá.

### 7.5. Vì sao container Job không miễn phí khi ở trạng thái Pending?

ECI/ACS tính thời gian từ lúc image pull bắt đầu theo tài liệu tương ứng. Image lớn, cold pull qua NAT, image cache thiếu hoặc registry endpoint xa có thể tăng **billable seconds** và độ trễ batch, dù job mới xử lý vài giây.

Kỹ thuật tối ưu:

- Image nhỏ, layers cache tốt, tránh kéo dependency ở runtime nếu có thể.
- Dùng registry gần workload, private access cho ACR khi phù hợp.
- Kiểm tra pull time, Pod Pending time và số lần retry trong logs.
- Giữ thời gian start-to-finish thực tế thấp; dừng Job sau hoàn tất.
- Không tăng concurrency quá mức làm RDS/OSS nghẽn và tổng thời gian kéo dài.

## 8. Bảng so sánh cách định giá: chọn cùng đơn vị trước khi chọn nền tảng

| Nền tảng | Meter compute chính | Có baseline khi không có request? | Trạng thái scale-to-zero | Chi phí phụ cần nhớ |
| --- | --- | --- | --- | --- |
| **FC elastic CPU** | Invocations + active vCPU/GB-seconds + idle/disk CU | Không nếu min=0 và không có tài nguyên chiếm phí; có nếu giữ nóng | Có trong một số cấu hình; cold start | CDT, SLS, OSS, triggers, provisioned/GPU |
| **SAE Standard** | Configured instances × CPU/memory/disk seconds → CU | Có nếu app replicas còn chạy | Chỉ các mode/web scenarios hỗ trợ | Ingress, NAT, RDS, SLS/ARMS/MSE |
| **ACK managed Pro + ECS** | Cluster-hour + ECS node-hours (+ dịch vụ phụ) | Có khi cluster/nodes còn hoạt động | Pods về 0 chưa đủ nếu nodes còn | ALB, NAT, PVC, logs, ACR, backup |
| **ECI pods** | vCPU/memory configured hoặc ECS instance type × seconds | Không cho pod đã kết thúc; cloud resources có thể còn | Job/pod có thể kết thúc, phí compute ngừng | Startup/pull time, cache, disk, network |
| **ACS pods** | Tổng CPU/memory limits (rounded spec) × seconds | Không cho pod đã kết thúc; cluster/network có thể còn | Pod/Job theo lifecycle | QoS, architecture, disk, load balancers |
| **ACK Serverless cũ** | ECI compute + cloud resources và management theo gói | Theo số ECI pods hoạt động | Theo pod lifecycle | Không phải lựa chọn mới mặc định cho user mới |

**Không cộng nhiều lần:** nếu đã tính toàn bộ ECS worker nodes cho ACK, không tiếp tục tính `pod requests × CPU unit price` như thể pods đó được ECI host. Ngược lại, pod chạy trên ECI phải tách khỏi ECS node pool bill.

## 9. Một bảng so sánh số minh họa và cách đọc đúng

Giả sử **hai instances/pods Spring Boot chạy 24/7**, mỗi instance/pod 1 vCPU + 2 GB/GiB, trong tháng 720 giờ. Nhiệm vụ này **chưa xét số request** và **không phải workload FC dạng invocation** nên không áp phép tính FC mục 4.3 sang hàng 24/7.

| Phương án | Công thức | Compute/control-plane estimate |
| --- | --- | ---: |
| SAE Standard, giá tham chiếu Singapore | 7.776.000 CU × $0,00001069 | **$83,13** |
| ECI configured vCPU/memory | 2 × 2.592.000 s × ($0,0000077 + 2 × $0,00000096) | **$49,87** |
| ACS general-purpose default QoS ngoài TQ đại lục | 2 × 2.592.000 s × ($0,00000381 + 2 × $0,00000192) | **$39,66** |
| ACK managed Pro, **3 nodes giả định giá $0,08/h** | $0,09 × 720 + 3 × $0,08 × 720 | **$237,60** cho cluster + nodes **dùng chung** |
| FC event-driven ví dụ khác, 1 triệu requests × 200 ms | 137.500 CU × $0,000020 | **$2,75** cho profile **khác** (không so trực tiếp) |

**Bốn cách hiểu bắt buộc:**

1. Bảng trộn **compute-only** và **cluster + node**, nên không phải kết luận dịch vụ nào rẻ nhất cho production. ACK có thể chạy nhiều workload trên ba nodes và cần phân bổ shared cost.
2. Đơn giá SAE, ECI và ACS lấy từ **bảng minh họa chính thức cập nhật 2026**, phụ thuộc region, spec, QoS, hợp đồng/ưu đãi. Bài không coi chúng là báo giá của cùng một offer cho mọi tài khoản.
3. FC event-driven xử lý tổng **200.000 giây request** trong tháng, khác workload **hai replicas chạy 2.592.000 giây mỗi replica**. Muốn so sánh công bằng, phải đo cùng request volume, latency, concurrency, warm minimum và test SLO.
4. **TCO** còn thiếu RDS, OSS, ALB, NAT/CDT, logs/traces, DR, networking, TLS/WAF, storage và nhân công vận hành.

## 10. Xây dựng cost model có thể thay đổi thông số

Một model đủ dùng phải tính **cho từng khoảng thời gian**, không chỉ theo trung bình tháng.

### 10.1. Mẫu input table

| Thông số | Base | Peak | DR | Nguồn |
| --- | --- | --- | --- | --- |
| `Requests` | 1 triệu/tháng | 5 triệu/tháng | 1 triệu/tháng vùng B | CloudMonitor/ALB |
| `Average duration` | 0,2s | 0,3s | 0,25s | ARMS/FC logs |
| `Min replicas` | 2 | 2 | 2 | SLO/HA policy |
| `Max replicas` | 4 | 10 | 10 | Load test/quota |
| `Hours at each size` | 600h base | 120h peak | Theo drill/outage | HPA/SAE metrics |
| `vCPU per instance` | 1 | 1 | 1 | Measured sizing |
| `Memory per instance` | 2 GiB | 2 GiB | 2 GiB | JVM heap + overhead |
| `Internet egress` | 100 GiB | 400 GiB | 200 GiB | CDT |
| `Log ingestion` | 50 GiB | 150 GiB | 70 GiB | SLS |
| `Database` | 1 RDS primary | High IOPS | RDS backup/standby | RDS bill |
| `Storage` | OSS + persistent disks | Traffic-sensitive | Extra backup/copy | OSS/NAS/ESSD |

Các con số **là bài toán giả lập**, không phải account usage. Đừng tự cộng `600h base + 120h peak + 720h DR` như thể DR chạy toàn tháng, trừ khi warm standby thực sự được duy trì 720h. Cần xây timeline scenario không chồng giờ.

### 10.2. Công thức theo giờ

```text
for each hour h:
  FC_CU_h =
      invocation_count_h * k_invocation
    + active_instance_seconds_h * configured_vCPU * k_vCPU
    + (active + idle)_memory_GB_seconds_h * k_memory
    + disk/GPU/deep_sleep contributions

  SAE_CU_h =
      Σ_replicas(seconds_running_h * vCPU * k_SAE_CPU)
    + Σ_replicas(seconds_running_h * memory_GB * k_SAE_MEMORY)
    + disk contribution

  ACK_cost_h =
      ACK_cluster_fee_h
    + Σ_ECS_nodes(actual_node_billable_hours * node_rate)
    + other cloud resources

  ECI_cost_h =
      Σ_ECI_pods[(vCPU * rate_CPU + memory * rate_MEM)
                 * actual_pod_billable_seconds]
    + cache/storage/network

  ACS_cost_h =
      Σ_ACS_pods[(rounded_vCPU * rate_CPU
                 + rounded_memory * rate_MEM)
                 * actual_pod_billable_seconds]
    + cluster/service resources

monthly estimate = Σ_hourly_compute + shared-services
                   - applicable plan/discount credits
```

Đối với **FC**, monthly tiered CU rate, **hourly minimum/rounding** và resource plan có thể khiến kết quả không bằng việc tính duy nhất một giá cả tháng; cần diễn giải **tiers theo region**. Đối với **SAE**, phân loại application version/server type. Đối với **ECS**, chi phí node thực tế có thể theo subscription/RI/savings plan, không đơn giản mỗi giờ × giá pay-as-you-go khi đã cam kết.

### 10.3. Tính phí theo request và theo đơn hàng

```text
Cost per 1,000 requests =
  (Fully loaded cost phân bổ cho service / successful requests) × 1,000

Cost per order =
  (Cost phân bổ cho order workflow) / successful orders

Cloud spend as % gross margin =
  (Total relevant cloud costs / Gross margin) × 100%
```

**Chọn mẫu số đúng:** request retry/4xx/5xx có thể bị tính phí nhưng không tạo doanh thu. Cost per successful order có thể tăng khi lỗi/retry tăng dù tổng request không đổi. Phân bổ chi phí shared database/ALB hợp lý, ghi chính sách phân bổ trong dashboard.

### 10.4. Mức sai số có thể đến từ đâu?

- Traffic burst có **p99 cao hơn** bình quân nên cần thêm replicas/instances.
- Runtime FC chịu cold start, concurrency và idle/provisioned; t ≠ duration tính phí trong mọi trường hợp.
- K8s requests/limits bị **rounded** lên spec ECI/ACS hỗ trợ.
- CPU của Spring Boot có GC, JIT warm-up, class loading, heap headroom và kết nối JDBC.
- Autoscaler cooldown và startup delay khiến actual instance-hours > predicted workload-seconds.
- Node bin-packing bị hạn chế bởi zone spread, DaemonSets, PDB, capacity reservation.
- Logging/tracing sampling thay đổi bill; NAT Gateway hoặc ALB LCU tăng phi tuyến theo traffic.
- Promotion, canary, blue-green và DR làm **tạm thời chạy nhiều phiên bản**.
- Resource plan đã mua có thể được bù trừ theo quy tắc ưu tiên/hết hạn; không tính như tiền mặt cộng trừ đơn giản.
- Tỷ giá, thuế, khu vực thanh toán, hợp đồng và các chương trình ưu đãi có thể làm invoice khác giá công bố.

## 11. Chi phí mạng, storage, database và quan sát cần ghép vào mô hình

### 11.1. Networking

Các thành phần thường bị bỏ sót:

- **ALB/NLB/CLB:** phí instance/capacity (LCU/CU), lưu lượng, rule, static IP tùy loại.
- **NAT Gateway:** instance/usage CU, xử lý egress khi pods/functions dùng Internet; có thể tăng khi kéo public images.
- **EIP/Internet bandwidth:** Internet traffic, outbound payload lớn, domain và API Gateway.
- **CDT:** tính outbound Internet và cross-region traffic của các dịch vụ theo loại transfer; FC đặc biệt có traffic được tổng hợp qua CDT.
- **CDN/ESA/WAF/Anti-DDoS:** tùy entry architecture và yêu cầu bảo mật.
- **Cross-region replication:** nếu có RDS/OSS/ACR image sync hoặc DR, cần dự toán network + storage ở vùng B.

Thực hành: không nhập cùng một egress volume hai lần dưới CDT và EIP, hoặc dưới ALB và CDN, khi bảng giá nói cùng lưu lượng đã được tính ở nơi khác. Đối chiếu **Billable Item** thực trong Expenses and Costs để tránh double-count.

### 11.2. Database và storage

- **RDS/MySQL**: instance class/compute, storage, backup/log backup, read replicas và I/O theo billing model.
- **OSS**: storage class, object requests, lifecycle, replication, retrieval/transfer.
- **NAS/ESSD**: persistent volumes, snapshot, cross-region copy, IOPS/throughput và backup.
- **Ephemeral storage**: miễn phí theo quota của FC/SAE/ACS chỉ trong điều kiện được tài liệu mô tả; phần vượt có phí.
- **Container Registry**: image storage, edition và phân phối image cross-region.

Với serverless, compute rẻ nhưng DB connections có thể bùng nổ khi autoscaling. Nếu mỗi FC/SAE/ECI instance mở pool 20 connections và max instances là 100, RDS có thể nhận **2.000 connections**: cần giới hạn pool, backpressure, concurrency và DB class phù hợp. Chi phí RDS scaling có thể lớn hơn chênh lệch FC vs SAE.

### 11.3. Logs, metrics và traces

Mẫu ước lượng:

```text
Log_cost =
  ingestion_GiB × price_ingest
+ retained_GiB × price_storage × time
+ query/index/scan charges (nếu áp dụng)

Tracing_cost =
  ingested_spans / samples × applicable price
+ retention/index storage

Monitor_cost =
  metrics cardinality/samples × unit price
+ alerting/service fees theo chính sách
```

Mỗi request có 20 dòng log, mỗi dòng 2 KB, 1 triệu request tạo khoảng **40 GB dữ liệu log thô** (20 × 2 KB × 1.000.000 ≈ 40 GB theo quy ước đơn vị), trước indexing/compression/metadata. Đây là phép ước lượng minh họa; sản lượng thực tùy encoding, trung bình dòng và sampling. Cắt log vô tội vạ có thể làm mất dữ liệu audit, nên tối ưu bằng **structured logs**, retention tiers, sampling traces hợp lý và loại bỏ PII/secrets.

## 12. Autoscaling, hiệu năng Java và bài toán tối ưu đúng chỗ

### 12.1. Rightsizing trước khi chọn nền tảng

Với Spring Boot:

1. Đo memory RSS, heap, metaspace, direct buffers, native allocations và GC pauses.
2. Đo peak CPU, CPU throttling, p95/p99 latency và throughput per instance.
3. Chọn `requests`/`limits` hoặc SAE/FC config có đủ headroom; không lấy JVM heap bằng 100% memory limit.
4. Thử mức vCPU/memory thấp hơn **ở tải thật**, đo số instances và lỗi.
5. Chạy canary, rollback nếu SLO xấu đi; ghi chi phí theo giá đã xác minh.

Một cấu hình 2 vCPU/4GB có thể xử lý gấp đôi throughput của 1 vCPU/2GB hoặc không, tùy DB-bound vs CPU-bound. Phải đo **cost per successful request**, không chỉ giá/instance.

### 12.2. Tối ưu FC

- Dùng minimum instances = 0 cho function không nhạy cold start, khi phù hợp.
- Nếu có p95 latency nghiêm ngặt, giữ số warm instances **tối thiểu theo khung giờ** và đo phí idle.
- Giảm package/image, khởi tạo SDK/DB client ngoài request handler khi phù hợp, tái sử dụng connection có kiểm soát.
- Chọn CPU/memory theo benchmark, kiểm tra concurrency và event batching để giảm instance-seconds nhưng không gây timeouts.
- Đặt DLQ/retry count và idempotency; tránh function lặp không giới hạn làm phình invocation.
- Kiểm tra logs, OSS data access, outbound traffic và phí tối thiểu theo giờ.

### 12.3. Tối ưu SAE

- Quy định `min/max instances` dựa trên HA và peak; chạy autoscaling theo metrics phù hợp.
- Với app web không stateful, kiểm tra **scale-to-zero có thật sự được hỗ trợ** và chấp nhận cold start hay không.
- Tối ưu Spring Boot startup, heap và dependency initialization để giảm per-instance spec.
- Chọn edition dựa trên tính năng cần, không lấy beta/free trong budget lâu dài.
- Kiểm tra ALB/MSE/Nacos/ARMS/SLS fee theo edition, không cho rằng dùng SAE làm mọi thứ free.
- Stop/delete môi trường dev khi không sử dụng theo quy trình; kiểm tra dependent cloud resources còn tính phí.

### 12.4. Tối ưu ACK/ECS

- Đo actual pod requests vs node allocatable; **bin-pack** đúng nhưng giữ đủ HA/headroom.
- HPA kết hợp Cluster Autoscaler để node count thực sự giảm khi workload giảm.
- Dùng Spot cho batch/stateless có khả năng chịu preemption, giữ baseline on-demand cho critical services.
- Dùng savings plans/RI cho **baseline ổn định đã quan sát**, không cam kết toàn peak.
- Gom nhiều microservices vào cluster dùng chung khi phù hợp isolation/compliance.
- Tắt node pool thừa đúng cách (drain, detach, release) chứ không chỉ scale Deployment xuống 0.
- Dùng ECI/ACS burst cho traffic tăng ngắn thay vì giữ ECS nodes chỉ để chờ đỉnh tải.

### 12.5. Tối ưu ECI/ACS

- Cho Jobs kết thúc hoàn toàn sau xử lý.
- Giảm thời gian image pull và startup; tận dụng ACR image cache/private endpoint hợp lý.
- Đọc **spec thực tế được provisioned/rounded** và QoS class trước khi ước lượng.
- Giảm extra temporary storage và volume không cần; không bỏ persistent data quan trọng.
- Thử sizing CPU/memory/GPU ở từng class, tính cả multi-AZ và scale-out failure.
- Nếu dùng ACK/ACS cluster, cộng phí cloud resources/cluster theo offer thật, không chỉ nhân pod-seconds.

## 13. Cost governance và đối chiếu hóa đơn Alibaba Cloud

### 13.1. Công cụ cần biết

| Công cụ | Dùng cho việc gì | Lưu ý |
| --- | --- | --- |
| **Pricing Calculator** | Ước lượng trước khi tạo tài nguyên, so region/spec | Giá tham chiếu; xác minh offer thực |
| **Expenses and Costs / Billing Details** | Xem số phí thực phát sinh và billing items | Có độ trễ sinh bill |
| **Cost Analysis** | Nhóm chi phí theo product, account, tag, thời gian | Cần cost allocation tags được kích hoạt |
| **Cost Allocation Tags** | Phân bổ theo `project`, `env`, `team` | Chỉ tag keys đã enable được đưa vào bill phù hợp |
| **Cost Centers** | Phân bổ theo đơn vị, phòng ban, ứng dụng, môi trường | Chi phí shared resource cần quy tắc |
| **Budget Management** | Budget và cảnh báo actual/forecast | Không phải cơ chế tự động ngắt dịch vụ |
| **Cost Alerts / Anomaly Detection** | Phát hiện sản phẩm tăng phí bất thường | Chọn owner và ngưỡng phù hợp |
| **ACK Cost Insights** | Phân tích chi phí workload/namespace/node | Cần reconcile với ECS/cluster bills |
| **SAE Billing/Usage Details** | So CU/instance seconds theo app | Application ID, edition, billable items |
| **FC Resource Usage Details** | So invocations, CU và thời gian thực | Lọc theo region/function và trạng thái |

Theo **Cost Allocation Tags** tài liệu cập nhật 09/2026, chỉ các tag keys đã **enable** mới được ghi vào chi phí phân bổ mới; bật hôm nay **không làm split lại hóa đơn lịch sử**. Tag data có thể xuất hiện chậm sau khi gắn/enabled. Vì thế cần chuẩn hóa tag ngay từ lúc tạo tài nguyên.

### 13.2. Taxonomy tag tối thiểu

Ví dụ dùng các keys nhất quán:

```text
project        = learning-shop
environment    = prod | staging | dev
service        = order-service | invoice-generator | export-job
team           = platform | commerce | finance
cost-center    = cc-001 | cc-002
owner          = team-alias
lifecycle      = persistent | temporary
```

Không gắn thông tin nhạy cảm vào tags. Tổ chức cần quyết định shared ALB/NAT/ACK cluster/RDS được **phân bổ theo requests, pod requested CPU-hours, chargeback hay tỷ lệ cố định**. Nếu phân bổ bằng tỷ lệ cố định, ghi rõ cách rà soát để tránh tạo tín hiệu tối ưu sai.

### 13.3. Budget và cảnh báo

Giả sử ngân sách thử nghiệm `learning-shop` là **USD 200/tháng** (giả định), có thể đặt các mức cảnh báo theo chính sách:

| Mốc | Mục đích | Hành động |
| --- | --- | --- |
| 50% budget | Cảnh báo sớm | Kiểm tra spend trend và resource mới |
| 80% budget | Owner review | Xem ACK nodes idle, FC warm instances, SAE min replicas |
| 100% budget | Escalation | Duyệt/hoãn tài nguyên không thiết yếu, không tắt production bừa |
| Forecast vượt 120% | Phát hiện xu hướng | So traffic tăng hay misconfiguration/billing anomaly |

Tài liệu Budget Management 2026 ghi actual/forecast và alerts có **độ trễ** (ví dụ một số alerts phát ngày sau khi vượt threshold). Vì vậy **budget alert không phải hard spending cap**; khi cần guardrail mạnh hơn, dùng quota, RAM permission, automation approval và các chính sách phù hợp, nhưng phải tránh ngắt hệ thống thiết yếu vì một ngưỡng chi phí.

### 13.4. Quy trình reconciliation hàng tháng

1. Lưu forecast trước release gồm giả định traffic, instance hours, CU, storage/network và bảng giá dùng.
2. Sau triển khai, lấy FC/SAE resource usage hoặc ACK/ECI/ACS pod/node usage.
3. Đọc **Billable Item, Region, Application/Instance ID, Time Range** trong Expenses and Costs.
4. So chênh lệch **quantity** trước, rồi **unit price**, **discount/plan** và **shared service fees**.
5. Kiểm tra nguyên nhân: min instances không co xuống, extra node còn chạy, image pull, log volume, traffic egress, RDS scale, backup, region khác.
6. Điều chỉnh forecast, cập nhật runbook tiết kiệm có owner, rollback và SLO validation.
7. Ghi nhận tiết kiệm **theo actual bill** sau thay đổi, không chỉ theo số nodes/pods lý thuyết.

### 13.5. Chỉ số FinOps nên báo cáo

- Actual vs budget, forecast đến cuối tháng.
- Compute cost theo platform: FC, SAE, ECS/ACK, ECI/ACS.
- Cost per 1.000 requests và cost per successful order.
- CPU/memory rightsizing opportunity, idle node hours.
- Percent baseline được cover bởi savings plan/RI/resource plan.
- FC cold-start count và idle/provisioned compute hours.
- SAE autoscaling replica-hours và high-water mark.
- SLS log GB/requests, NAT/ALB/CDT egress share.
- Team/project allocation coverage (% chi phí có tag/owner).
- Mức SLO/availability và DR readiness sau tối ưu.

## 14. Chọn platform theo mục tiêu thay vì giá rẻ nhất trong một ví dụ

### 14.1. Ma trận quyết định

| Tiêu chí | FC | SAE | ACK trên ECS | ECI/ACS |
| --- | --- | --- | --- | --- |
| Event-driven xử lý ngắn | Rất phù hợp | Có thể nhưng giữ app | Phù hợp khi đã có cluster | Rất phù hợp với container Jobs |
| Spring Boot API 24/7 | Cần kiểm cold starts/concurrency | Phù hợp | Phù hợp nếu cần Kubernetes | Phù hợp nếu thích pod billing |
| Microservice discovery, service governance | Cần tự tích hợp | Có hỗ trợ tích hợp theo edition | Do nhóm tự quản Kubernetes stack | Thường qua cluster/K8s stack |
| Workload burst mạnh | Elastic theo request | Autoscaling theo policy | HPA + node scale | Elastic pod provisioning |
| Pod-level Kubernetes API/CRDs | Không phải nền tảng Kubernetes | Không lộ mọi K8s control | Mạnh | Có với ACS/ACK+ECI theo model |
| Chi phí idle | Thấp nếu thực sự min=0 | Có nếu instances chạy | Nodes/cluster vẫn trả | Kết thúc pod thì ngừng compute fee |
| Operational control | Ít control runtime | PaaS quản lý app | Linh hoạt nhưng ops nhiều | Quản lý pod không quản node |
| Long-lived connection/streaming | Kiểm FC feature/limits | Thường phù hợp | Phù hợp | Phù hợp tùy spec |
| Network/DB/OSS tích hợp | Có, tính phí riêng | Có, tính phí riêng | Có, tính phí riêng | Có, tính phí riêng |

### 14.2. Quy tắc ra quyết định cho ba thành phần của shop

**invoice-generator:** mỗi đơn mới sinh một PDF; giả sử ít hoặc vừa phải traffic và không đòi HTTP latency đồng bộ. Nên **benchmark FC** trước; nếu job dài hoặc cần native system libraries/headless Chrome khó với FC thì cân nhắc ECI/ACS Job. Dự toán invocation, duration, retry, OSS operations và outbound.

**order-service:** Spring Boot API xử lý đơn hàng 24/7, nhiều connections RDS, yêu cầu p95 thấp và HA đa AZ. Nên so **SAE Standard**, **ACK trên ECS** nếu tổ chức đã có cluster và kỹ năng vận hành, hoặc **ECI/ACS** nếu muốn pod-level billing và hỗ trợ Kubernetes. Chọn dựa trên SLO, baseline replicas, RDS pool, HA và full TCO.

**nightly-export:** một công việc mỗi đêm 15–30 phút (giả định), thường không cần node 24/7. Ưu tiên **FC nếu runtime/limits phù hợp** hoặc **Kubernetes Job trên ECI/ACS**; nếu job chạy trên node ACK vốn đã phải giữ cho services khác và còn spare capacity, **incremental cost** của batch có thể thấp hơn so với tạo container serverless mới.

### 14.3. Khi một nền tảng rẻ hơn trên giấy nhưng đắt hơn vận hành

- FC min=0 giảm idle fee nhưng cold start làm checkout p99 tăng, mất chuyển đổi.
- ACK gom workload lên ít nodes tiết kiệm compute nhưng thiếu headroom khi AZ outage.
- SAE giảm vận hành node nhưng additional MSE/ARMS/ALB/DB cost chưa tính.
- ECI có ít tiền compute nhưng pod cold image pull dài và data traffic đi qua NAT tăng phí.
- ACS có spec rounded lên làm resource charge khác số CPU request.
- Reserved instance mua quá nhiều làm unused commitment tốn hơn on-demand baseline.
- Spot quá nhiều gây preemptions, retry jobs, mất p99/SLO.
- Tắt logging để tiết kiệm chi phí tạo điểm mù khi có sự cố dữ liệu/bảo mật.

## 15. Bài thực hành: lập dự toán và kiểm tra hóa đơn

### 15.1. Mục tiêu lab

Xây một **bảng dự toán tháng** cho ba workloads của `CLOUD_PROVIDERS_ALIBABA` trên Alibaba Cloud:

- `invoice-generator`: 1.000.000 calls/tháng, 200ms/call, 0,5 vCPU/1GB memory.
- `order-service`: Spring Boot chạy 2 replicas, 1 vCPU/2GiB mỗi replica, 24 giờ/ngày, có 100 giờ peak cần thêm 3 replicas.
- `nightly-export`: một Job/container chạy **30 phút/ngày**, cấu hình 2 vCPU/4GiB, 30 ngày/tháng.

Nguồn dữ liệu là **giả định học thuật**, không dùng tài nguyên production nếu không có quyền.

### 15.2. Phần A — Tính FC theo CU

1. Ghi ngày, region, loại function CPU/GPU, billing mode và CU tier.
2. Tính active instance-seconds, invocation CU, vCPU CU, memory CU.
3. Kiểm tra disk free quota, min instances, active/idle và hourly minimum.
4. Ước lượng FC với min=0 và min=1; giải thích tác động cold-start latency.
5. Thêm OSS request/storage, SLS log và CDT egress vào **fully loaded estimate**.

**Minh chứng:** công thức/worksheet và hai kịch bản rõ giả định; không chép mỗi giá USD 2,75 từ ví dụ mà bỏ phí phụ trợ.

### 15.3. Phần B — Tính SAE và autoscaling

1. Chọn SAE Standard/default server ở region hỗ trợ, lấy hệ số vCPU/memory và giá CU theo bảng tham chiếu thời điểm lab.
2. Tính `2 replicas × 720 h` và extra `3 replicas × 100 h`.
3. Xác minh app type có scale-to-zero hay không; không giả định mọi Spring Boot microservice được phép.
4. Thêm ALB/NAT/RDS/SLS/ARMS theo dịch vụ thực dùng.
5. Lập bảng sensitivity cho peak **50, 100 và 200 giờ** thay vì chỉ dựa vào một estimate.

**Minh chứng:** baseline CU, peak CU, compute-only USD và fully loaded USD (hoặc ký hiệu đơn giá nếu region không có quote).

### 15.4. Phần C — Tính ACK/ECS và serverless pod

1. Chọn một ACK managed Pro/Basic phù hợp, xác định cluster management fee.
2. Dự toán số ECS worker nodes đủ cho `order-service` theo `Node Allocatable`, zone spreading, DaemonSets và N+1 headroom.
3. Lấy giá node thật theo Pricing Calculator hoặc ghi **đơn giá giả định** rõ ràng khi chưa có tài khoản.
4. Tính phí cluster + node-hours + disk + ALB/NAT/ACR/logs.
5. Tính ECI Pod compute cho `order-service`, và ACS Pod compute (dựa trên **resource limits** + rounded spec) với giá region thích hợp.
6. Tính `nightly-export`: 30 × 30 phút = **900 phút = 15 giờ** billable work, cộng image pull/setup/pending time theo tình huống.
7. So sánh phương án batch chạy trên ECS nodes **đã mua** với ECI/ACS burst compute.

**Minh chứng:** breakdown rõ compute, cluster fee, storage/network và phần shared costs.

### 15.5. Phần D — Thiết lập cost visibility

Nếu có tài khoản lab được phép:

1. Gắn tags `project=learning-shop`, `env=lab`, `service=...` cho tài nguyên hỗ trợ.
2. Vào **Expenses and Costs → Cost Allocation Tags** và enable các tag keys cần phân bổ.
3. Tạo cost budget lab và alert; ghi độ trễ dữ liệu/alert.
4. Mở FC Resource Usage Details, SAE Usage Details hoặc ACK Cost Insights/ECI bill để lấy sử dụng thực.
5. Đối chiếu hóa đơn theo sản phẩm, region, billable item và resource ID sau khi hệ thống cập nhật.
6. Ghi **delta estimate-to-actual** và nguyên nhân, không sửa giả định ban đầu để che sai số.
7. Xóa/dừng tài nguyên thử nghiệm đúng runbook sau lab và kiểm tra dịch vụ phụ trợ còn tính phí không.

### 15.6. Bảng nộp bài

| Nền tảng | Compute | Management | Shared services | Total/month | Độ tin cậy estimate |
| --- | ---: | ---: | ---: | ---: | --- |
| FC | $... | $0 hoặc theo mode | $... | $... | Base/Peak, latency |
| SAE | $... | Theo giá SAE | $... | $... | Edition/region |
| ACK + ECS | $... | $... | $... | $... | Node capacity/HA |
| ECI pods | $... | Theo cluster nếu có | $... | $... | Real provisioned spec |
| ACS pods | $... | Theo loại cluster | $... | $... | Rounded limits/QoS |

Không ghi “0” cho phí chưa rõ; ghi **TBD** và bổ sung nguồn giá, owner và điều kiện xác minh.

### 15.7. Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng cần có |
| --- | --- |
| Hiểu meter | Giải thích chính xác FC/SAE CU khác ACK node-hour và ECI/ACS pod-second |
| Công thức FC | Có invocation/CPU/memory/idle và hourly minimum khi liên quan |
| Công thức SAE | Dùng đúng Standard CU coefficient và disk vượt free tier |
| ACK/ECS | Tính theo node-hours, cluster fee, node allocatable và services |
| ECI/ACS | Tính pod billable seconds, spec rounding, QoS/limits |
| SLO | Có base/peak/DR scenario; không cắt resources bằng mọi giá |
| Full cost | Có networking, storage, DB, logging/observability |
| Quản trị | Có cost tags, budget, estimate-vs-actual reconciliation |
| Độ trung thực | Phân biệt giá tham chiếu với giá quote/hóa đơn thật |
| Tiết kiệm | Nêu thay đổi khả thi và rủi ro vận hành/rollback |

### 15.8. Câu hỏi tự kiểm tra

1. Tại sao FC và SAE cùng dùng CU nhưng không thể dùng chung một bảng coefficient?
2. Với FC 1 triệu invocation, cấu hình 0,5 vCPU/1GB, 200ms, vì sao không nhân 1 triệu với 720 giờ?
3. FC minimum instance count từ 0 lên 1 ảnh hưởng phần phí nào và đánh đổi latency nào?
4. Vì sao request trả HTTP 500 sau khi function chạy vẫn phát sinh phí?
5. Khi nào hourly minimum USD 0,01 của FC quan trọng?
6. Vì sao không dùng promotion kết thúc 27/08/2026 để mặc nhiên định giá các tháng sau?
7. SAE Standard 1 vCPU/2GB có CU/instance-second bằng bao nhiêu theo hệ số mặc định?
8. Vì sao autoscale peak 100 giờ không tương đương chạy maxReplicas trong 720 giờ?
9. SAE microservice Java có luôn scale về 0 được không?
10. ACK HPA giảm số pods có làm hóa đơn ECS nodes giảm ngay không? Vì sao?
11. Vì sao dùng Kubernetes requests/limits sai có thể làm tăng số nodes phải mua?
12. Khi pod ECI đã vào Pending để kéo image, billing bắt đầu lúc nào theo tài liệu?
13. ACS tổng hợp CPU/memory từ requests hay limits và làm tròn thế nào?
14. Tại sao ACK Serverless không còn là đường tạo cluster mới mặc định cho user mới kể từ 2025?
15. Vì sao chi phí NAT/ALB/CDT có thể vượt compute-only của FC event handler?
16. Tại sao có 2 pods 24/7 không đủ xác định chi phí ACK nếu không biết node count?
17. Làm sao phân bổ chi phí ALB/NAT và RDS dùng chung giữa các services?
18. Nếu đã enable cost allocation tag hôm nay, hóa đơn tháng trước có tự được phân bổ lại không?
19. Budget alert có phải hard cap ngăn chi vượt giới hạn ngay lập tức không?
20. Với batch 30 phút/ngày, khi nào chạy trên node ACK đã mua có incremental cost thấp hơn container serverless?

## 16. Sai lầm thường gặp và cách sửa

**Sai lầm 1 – Xem CU của FC và SAE là cùng đơn vị quy đổi.** CU là đơn vị billing riêng của từng service; hệ số/tier của FC CPU khác SAE Standard. Phải áp đúng tài liệu.

**Sai lầm 2 – Chỉ đếm invocation của FC.** FC còn active/idle vCPU/memory, disk/GPU, deep sleep, minimum fee và CDT/SLS.

**Sai lầm 3 – Dùng latency trung bình như thời gian billing tuyệt đối.** Concurrency, cold starts, provisioned instance duration, retry và background tasks làm lệch ước tính.

**Sai lầm 4 – Coi cấu hình thấp CPU utilization là chi phí tự giảm.** SAE/ECI tính spec cấp; ACK/ECS tính nodes. Rightsizing/scale-down mới tạo thay đổi thực trong meter.

**Sai lầm 5 – Cho rằng mọi app SAE scale-to-zero.** Microservice Java/SAE 2.0 có giới hạn mode; xác minh trước khi giả định phí idle bằng 0.

**Sai lầm 6 – Bỏ phí cluster và control plane ACK.** ACK managed Pro có cluster management fee; ECS nodes, CLB/NAT/ALB và observability tính riêng.

**Sai lầm 7 – Dùng pod CPU requests × ECI rate để dự toán node-based ACK.** Hàng hóa đơn ACK/ECS là node-hours; đừng double bill.

**Sai lầm 8 – Giả định ACK Serverless luôn tạo mới được.** Tài liệu 2026 nêu giới hạn người dùng mới; đánh giá ACS hoặc ACK Managed Pro với virtual-node compute.

**Sai lầm 9 – Cho rằng ECI/ACS pods chỉ tính thời gian business logic.** Image pulling/Pending có thể tính tiền; startup và retries cần đưa vào số giây.

**Sai lầm 10 – Tính thiếu storage, NAT, RDS, SLS và backup.** Compute-only và TCO phải trình bày riêng.

**Sai lầm 11 – Dùng giá promotional cũ hoặc giá khác region.** Bảng giá có phiên bản, khu vực và commercial offer; chú thích ngày và nguồn.

**Sai lầm 12 – Mua resource plan/Reserved Instances cho mọi peak.** Không dùng đủ cam kết tạo lãng phí; cần baseline ổn định và đo coverage.

**Sai lầm 13 – Autoscale làm giảm pod nhưng node vẫn giữ nguyên.** Kết hợp Cluster Autoscaler và kiểm tra blockers.

**Sai lầm 14 – Tăng concurrency để giảm giá mà bỏ qua RDS.** DB connection storms, timeouts, retries và scale database làm tổng phí tăng.

**Sai lầm 15 – Bỏ qua HA/DR khi rightsizing.** Một AZ/node failure có thể khiến không còn headroom, gây mất dịch vụ.

**Sai lầm 16 – Xem budget alert là ngắt phí theo thời gian thực.** Billing/alerts có độ trễ; dùng additional guardrails và ownership.

**Sai lầm 17 – Chỉ so tổng USD mà không đo thành công nghiệp vụ.** Nên so **cost per successful order** và p95 latency/SLO, không chỉ số giờ instance.

## 17. Tài liệu tham khảo chính thức

Các nguồn dưới đây là tài liệu Alibaba Cloud và hướng dẫn sản phẩm; hãy đối chiếu lại ngày cập nhật/region và giá ở thời điểm triển khai:

1. [Function Compute – Billing overview](https://www.alibabacloud.com/help/en/functioncompute/billing-overview-of-fc): CU, active/idle, minimum instances, phí network và ví dụ.
2. [Function Compute – Pay-as-you-go](https://www.alibabacloud.com/help/en/functioncompute/pay-as-you-go-billing-methods): coefficients, tiers, minimum hourly charge, granularity.
3. [Function Compute – Billing methods](https://www.alibabacloud.com/help/en/functioncompute/billing-fc/): resource plan, free trial và dịch vụ phụ trợ.
4. [Serverless App Engine – Billing](https://www.alibabacloud.com/help/en/sae/product-overview/billing-new): Standard/Lightweight/Professional coefficients, giá theo region, disk free quota và dịch vụ liên quan.
5. [SAE 2.0 – Can all applications scale to zero?](https://www.alibabacloud.com/help/en/sae/does-sae-2-0-all-applications-support-shrinking-to-0): giới hạn scale-to-zero theo application mode.
6. [SAE – Auto Scaling best practices](https://www.alibabacloud.com/help/en/sae/best-practices-for-configuring-advanced-parameters-in-auto-scaling-policies): policy min/max, stabilization window và capacity.
7. [ACK managed/dedicated – Billing](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/ack-pro-cluster-billing): managed Pro control-plane và ECS/resource costs.
8. [ACK – Billing FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/resource-billing): CLB/NAT/management và charges.
9. [ACK – Cloud resource costs](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/billing-of-cloud-services): ECS workers, storage, monitoring, ACR, virtual nodes.
10. [ACK Serverless – Billing](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/product-overview/ack-serverless-cluster-billing-instructions): ECI resource costs và chính sách cluster management.
11. [ACK Serverless – Create a cluster](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/create-an-ask-cluster-2): thay đổi quyền tạo cluster mới kể từ 17/02/2025.
12. [ECI – Billing overview](https://www.alibabacloud.com/help/en/eci/product-overview/billing-overview): compute, cache, temp storage, VNode.
13. [ECI – Instance billing](https://www.alibabacloud.com/help/en/eci/product-overview/elastic-container-instances): configured specs, per-second pricing và durations.
14. [ECI – Use ECI with ACK](https://www.alibabacloud.com/help/en/eci/getting-started/use-elastic-container-instances): ECI pods trên ACK Serverless và ACK hybrid.
15. [ACK – Specify ECI Pod specifications](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-an-eci-pod): spec requested vs provisioned/billed.
16. [Container Compute Service – ACS Billing](https://www.alibabacloud.com/help/en/cs/product-overview/product-billing-rules): limits, round-up, QoS, ephemeral storage và billing duration.
17. [Expenses and Costs – Cost Allocation Tags](https://www.alibabacloud.com/help/en/user-center/cost-label): enable tags, T+1/T+N billing delay, no retroactive reallocation.
18. [Resource Management – Allocate costs with tags](https://www.alibabacloud.com/help/en/resource-management/tag/use-cases/use-tags-to-allocate-costs): tagging conventions.
19. [Expenses and Costs – Cost alerts](https://www.alibabacloud.com/help/en/user-center/cost-alert): product high-spend, budget và anomaly alerts.
20. [Expenses and Costs – Budget management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget): actual/forecast và alert thresholds.
21. [Expenses and Costs – Cost Centers](https://www.alibabacloud.com/help/en/user-center/cost-center-1): phân bổ chi phí project/team/environment.
22. [Auto Scaling – Scaling policies](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/scaling-policy): distribution và cost optimization node policy.
23. [SAE – Product introduction](https://www.alibabacloud.com/help/en/sae/): định vị workloads Java/Spring Cloud/Dubbo.

**Thông điệp kết thúc:** để ước lượng đúng chi phí FC, SAE và container workload, trước tiên phải hiểu **thước đo tính phí của từng nền tảng**, sau đó đưa vào **tài nguyên thực cấp × thời gian thực chạy × giá đúng region**, bổ sung network/data/observability và kiểm chứng bằng hóa đơn. Tối ưu có ý nghĩa khi **chi phí trên một kết quả nghiệp vụ thành công** giảm mà độ tin cậy, bảo mật và SLO vẫn đạt yêu cầu.

