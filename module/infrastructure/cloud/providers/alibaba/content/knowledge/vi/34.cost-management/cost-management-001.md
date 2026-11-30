# Mô hình pay-as-you-go, subscription và cam kết sử dụng

Một ứng dụng Spring Boot chạy liên tục trên **Alibaba Cloud Elastic Compute Service (ECS)** có thể tiết kiệm khi chọn **subscription** hoặc mua một gói **Savings Plan**, nhưng lựa chọn tương tự cho môi trường kiểm thử chỉ hoạt động vài giờ/ngày có thể làm doanh nghiệp trả tiền cho tài nguyên không sử dụng. Ngược lại, chuyển toàn bộ máy chạy 24/7 sang **pay-as-you-go** mà không đánh giá mức sử dụng ổn định có thể khiến hóa đơn cao không cần thiết. Chi phí không nằm riêng ở CPU: hệ thống còn trả tiền cho disk, snapshot, RDS, OSS storage/request/traffic, EIP/NAT, load balancer, ACK, logs, đường truyền và nhiều dịch vụ khác.

Bài thuộc chương **Quản lý chi phí** của module **CLOUD_PROVIDERS_ALIBABA**. Theo phạm vi module, người học cần thiết kế và vận hành ứng dụng trên Alibaba Cloud từ tài khoản/RAM, VPC, ECS, OSS, RDS đến container/serverless và sự kiện, đồng thời bảo đảm an toàn, mở rộng, giám sát và kiểm soát chi phí. Chủ đề này giải thích cách chọn **pay-as-you-go (trả theo sử dụng)**, **subscription (đặt mua trả trước)** và **các mô hình cam kết/khấu trừ** như **Savings Plans, Reserved Instances và resource plans**, kèm bài toán định lượng, rủi ro thanh toán, vận hành và ví dụ cho Java/Spring Boot trên ECS/ACK.

**Nguyên tắc:** Một cơ chế giảm giá chỉ có giá trị khi **đúng sản phẩm, đúng loại chi phí, đúng Region/quy tắc khớp và dùng đủ công suất đã cam kết**. Không coi bất kỳ tỉ lệ giảm giá quảng cáo, giá USD/giờ hoặc hình thức “trả trước” nào là giá có hiệu lực cho tài khoản thật. Giá, quota, điều kiện đổi phương thức và hoàn tiền có thể thay đổi theo Region, edition, hợp đồng và thời điểm mua; phải xác minh qua Pricing Calculator, trang mua và hóa đơn thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **billable item** (thứ được tính tiền) với **billing method** (cách trả tiền) và **discount/commitment plan** (cơ chế khấu trừ).
2. Giải thích PAYG, subscription, Spot, ECS Savings Plans, Reserved Instances (RI), OSS resource plans, SCU và data transfer plans.
3. Nêu rõ sự khác biệt giữa **cam kết chi tiêu** và **đặt trước năng lực cung cấp tài nguyên**; xác định quyền lợi, giới hạn và tính linh hoạt.
4. Đọc hóa đơn ECS/ACK/RDS/OSS và phát hiện phí còn phát sinh ngoài phạm vi subscription hoặc discount plan.
5. Tính chi phí theo giờ sử dụng, điểm hòa vốn, tỷ lệ phủ (coverage), tỷ lệ sử dụng cam kết (utilization), phần chi tiêu vượt cam kết và lãng phí.
6. Chọn mô hình phù hợp cho hệ Java 24/7, workload dao động, môi trường dev/test, batch job có thể bị gián đoạn và dữ liệu lưu trữ.
7. Hiểu hệ quả của dừng ECS theo chế độ thường so với **economical mode**, và rủi ro của việc giải phóng ECS/RDS có dữ liệu.
8. Thiết kế danh mục **baseline PAYG + commitment phù hợp + burst PAYG/Spot**, không overcommit.
9. Thiết lập **cost allocation tags, budget alerts, Cost Analysis, chargeback/showback** và guardrail cho CI/IaC.
10. Viết báo cáo đề xuất mua/đổi hình thức thanh toán có phương án kiểm chứng, điều kiện gia hạn và exit plan.

## 2. Phân biệt ba lớp: tài nguyên, phương thức và khấu trừ

~~~mermaid
flowchart TD
    APP["Ứng dụng Java / ACK"] --> RES["Tài nguyên: ECS, RDS, OSS, ALB, NAT, Disk, SLS"]
    RES --> ITEM["Billable items: compute, GiB-month, requests, traffic, CU/LCU"]
    ITEM --> METHOD["Billing methods: PAYG, Subscription, Spot, Serverless"]
    METHOD --> DISCOUNT["Đơn vị khấu trừ: Savings Plan, RI, Resource Plan, SCU"]
    DISCOUNT --> BILL["Bill theo billing account, Region, product, item"]
    BILL --> REVIEW["Budget / Cost Analysis / Allocation / Optimization"]
~~~

Ba lớp có vai trò độc lập:

- **Billable item:** ECS vCPU/RAM, disk capacity, snapshot GiB, EIP public bandwidth/traffic, OSS storage/request/outbound transfer, RDS compute+storage, NAT CU, ALB LCU, v.v.
- **Billing method:** trả trước một kỳ (subscription), trả theo phần dùng (PAYG), Spot có giá biến động, hoặc Serverless tính theo đơn vị năng lực tiêu thụ.
- **Discount/commitment instrument:** công cụ giảm giá/khấu trừ **một số billable items đủ điều kiện**, ví dụ Savings Plan cho ECS/ECI PAYG, RI cho compute phù hợp, resource plan cho dung lượng/traffic OSS.

Một ECS subscription không có nghĩa mọi sản phẩm gắn với ECS đều được trả trước. Một savings plan không phải máy chủ mới; mua xong nhưng không có compute PAYG đủ điều kiện vẫn phát sinh nghĩa vụ tài chính.

## 3. Bảng so sánh nhanh các mô hình

| Mô hình | Cách trả | Được bảo đảm về tài nguyên? | Hợp nhất cho | Rủi ro đặc trưng |
|---|---|---|---|---|
| **ECS pay-as-you-go** | Hậu trả theo thời gian sử dụng/đơn vị được tính | Không tự đặt trước capacity dài hạn | Dev/test, burst, autoscaling, thử sản phẩm | Quên xóa/dừng đúng chế độ gây phí |
| **ECS subscription** | Trả trước thời hạn tháng/năm theo tùy chọn | Nguồn lực instance đã mua cho kỳ thuê, theo điều kiện sản phẩm | App chạy liên tục, quy mô tương đối ổn định | Nhàn rỗi vẫn đã trả phí, renewal/expiry |
| **Spot instance** | Hậu trả theo giá thị trường, có thể bị thu hồi | Không bảo đảm duy trì | Batch, stateless worker, queue có retry | Preemption, mất tiến trình cục bộ |
| **Savings Plan** | Cam kết chi tiêu theo giờ trong 1/3 năm, ưu đãi PAYG đủ điều kiện | **Không** đặt trước instance/capacity | Nhiều ECS/ECI PAYG chạy ổn định nhưng đổi type/Region | Trả cả commitment khi thiếu usage |
| **Reserved Instance (RI)** | Mua quyền giảm phí compute PAYG trong kỳ hạn | **Zonal RI có reservation; regional RI không** | Cần giá ổn định hoặc zonal capacity | Matching không khớp, cam kết không dùng hết |
| **Resource Plan/SCU** | Trả trước quota/đơn vị sử dụng | Không đồng nghĩa cấp phát bucket/disk | OSS storage/traffic, ECS storage items đủ điều kiện | Sai storage class/Region/loại item, quota dư/hết hạn |
| **RDS serverless** | Theo RCU/dung lượng và các billable items thực | Tự scale theo giới hạn dịch vụ | DB có nhu cầu không đều | Tính phí compute và storage khác, scale/performance limits |

Theo tài liệu **Expenses and Costs** của Alibaba Cloud, cách gọi tổng quát có hai họ PAYG và subscription/trả trước, trong đó Savings Plan/resource plan là biến thể cam kết. Trong quản trị kỹ thuật, nên gọi tách từng loại vì **logic tài nguyên và tiền trả trước khác nhau đáng kể**.

## 4. PAYG: linh hoạt nhưng phải hiểu tài nguyên nào còn bị tính phí

### 4.1. ECS PAYG được tính theo thời gian

Đối với **ECS instance compute**, tài liệu 2026 mô tả tính tiền theo giây và chốt hóa đơn theo giờ. Dù chỉ chạy 30 phút của một giờ thì phí compute được tính theo khoảng thời gian thực được tính tiền; không nên suy ra mọi sản phẩm khác đều có cùng đơn vị hoặc minimum billing period.

Ví dụ đơn giá **giả định** 0,12 USD/giờ cho compute ECS:

\[
C_{\mathrm{compute}} =
H_{\mathrm{billable}}\times 0.12
\]

- Chạy 100 giờ: 12 USD tiền **compute**.
- Chạy 730 giờ: 87,60 USD tiền **compute**.
- Các khoản disk, snapshot, EIP, bandwidth, OS image/license và các dịch vụ liên quan có thể được tính riêng.

Số giờ 730 là giả định tháng ước lượng, không đại diện chính xác mọi tháng: PAYG tính theo thời gian và kỳ thực, subscription theo **calendar month/year** tương ứng điều kiện đăng ký.

### 4.2. Stop thường không có nghĩa ngừng tính compute

Với ECS PAYG:

| Trạng thái | Compute vCPU/RAM | Disk/snapshot | EIP/khác | Rủi ro |
|---|---|---|---|---|
| `Running` | Bị tính phí | Bị tính phí | Theo billing item | Dùng tài nguyên |
| `Stopped - standard` | **Vẫn tính phí** vì vẫn giữ compute | Bị tính phí | Theo item | Tưởng “stop = miễn phí” |
| `Stopped - economical` | Phí compute dừng nếu đủ điều kiện | **Vẫn tính phí** | EIP/snapshot v.v. vẫn có thể phát sinh | Restart có thể thiếu capacity; system-assigned public IP đổi |
| `Released` | Không tính compute cho instance đã xóa | Disk/data tùy retention/detach, snapshot còn tồn tại vẫn tính | EIP/NAT/khác không nhất thiết tự xóa | **Mất dữ liệu và cấu hình** nếu xóa sai |

Economical mode dành cho ECS PAYG phù hợp **VPC và instance không có local disks/persistent memory theo hỗ trợ**. Nó giải phóng compute capacity, có thể giải phóng system-assigned public IP, làm mất CPU credits tích lũy của burstable instance, và **không bảo đảm instance sẽ khởi động lại nếu Zone hết capacity**.

Vì vậy:
- Dev/test có thể lên lịch chạy 09:00–18:00 bằng Operation Orchestration Service (OOS), khi nghiệp vụ chấp nhận rủi ro.
- Không dùng economical mode bừa cho một node database/critical API cần restart tức thì.
- Nếu ứng dụng cần IP public ổn định, xem EIP/DNS/ALB và chi phí của chúng.
- Không “release để tiết kiệm” khi chưa có snapshot/backup đã thử khôi phục và quyền owner.

### 4.3. PAYG ngoài ECS

RDS PAYG tính theo tài nguyên instance/compute/storage và chu kỳ tương ứng; một RDS còn tồn tại không tự miễn phí vì Java app ngừng gọi DB. OSS PAYG tính storage, requests, public outbound traffic và dịch vụ giá trị gia tăng; một bucket không có request vẫn có thể tốn **storage phí**. NAT Gateway, ALB, EIP, cloud disks, snapshot, ARMS/SLS vẫn có billable items riêng.

**PAYG là quyền linh hoạt tạo và giải phóng tài nguyên, không phải lời hứa chỉ trả tiền khi ứng dụng nhận request.**

## 5. Subscription: trả trước đổi lấy chi phí đơn vị thấp hơn

**Subscription** là hình thức mua thời hạn, thường một hoặc nhiều tháng/năm, trả tiền trước khi dùng theo mức giá/discount của sản phẩm và Region. Với ECS, subscription có thể bao gồm instance type, images, system/data disks và bandwidth theo phương thức đã chọn. Với RDS, subscription là một lựa chọn bên cạnh PAYG và serverless.

### 5.1. Khi subscription hợp lý

- Java API hoặc website chạy **24/7**, không có kế hoạch loại bỏ trong kỳ thuê.
- Nhu cầu vCPU/RAM tương đối ổn định, đã đo p95 CPU, memory, concurrency và load test.
- Có khả năng dự toán và vốn trả trước, ít nguy cơ thay Region/type.
- Dự án có owner và kế hoạch renew/exit rõ.
- Với HA, từng AZ/instance cần được tính đúng vòng đời, không chỉ một server.

### 5.2. Subscription không bao hết hóa đơn

Một ECS subscription có thể vẫn phát sinh PAYG cho:

- Public bandwidth **pay-by-traffic** hoặc EIP theo cơ chế của EIP.
- NAT Gateway, SLB/ALB và các tài nguyên mạng được tạo riêng.
- ESSD AutoPL provisioned performance/burst, nếu cấu hình theo PAYG.
- Manual/automatic snapshots và custom images.
- Pay-as-you-go data disk gắn thêm.
- CPU credits bổ sung của burstable instance unlimited mode.
- RDS, OSS, SLS, ARMS, WAF và các dịch vụ bên ngoài ECS.

Tương tự, trả trước RDS instance không tự miễn phí backup vượt quota, lưu lượng liên Region, OSS snapshots hoặc tất cả I/O add-ons. **Hóa đơn phải được chia theo billable item**, không dừng ở instance-level price.

### 5.3. Expiration, auto-renew và hoàn tiền

Subscription có **ngày hết hạn**: việc dừng/giải phóng và khôi phục tài nguyên khi quá hạn phụ thuộc sản phẩm. Với ECS, tài liệu mô tả instance có thể bị dừng khi hết hạn rồi bị thu hồi sau thời gian xử lý không gia hạn. Không dựa vào giả định “hết hạn vẫn chạy miễn phí”. Kiểm tra:

1. Tính phí là theo **calendar month**, không mặc định 30 ngày.
2. Có bật auto-renew không, tài khoản đủ balance/phương thức thanh toán không?
3. Mốc hết hạn có sát kỳ kinh doanh/holiday/DR window không?
4. Nếu cần downgrade/unsubscribe, có được refund theo chính sách sản phẩm không và có mất phí?
5. Khi đổi sang PAYG, resource nào chuyển theo và resource nào giữ billing cũ?
6. Nếu hết hạn/không gia hạn, **khả năng phục hồi dữ liệu** và lưu trữ retention ra sao?

**Trả trước không phải khoản tiền hoàn lại 100% khi ngừng dùng sớm**. Mọi đề xuất subscription dài hạn cần điều khoản và kịch bản chấm dứt cụ thể.

## 6. Spot instance: giảm giá mạnh bằng việc chấp nhận mất capacity

**Spot** là loại ECS PAYG dùng nguồn lực dư thừa, giá thay đổi theo cung cầu và có thể bị Alibaba Cloud **reclaim** khi không còn capacity hoặc điều kiện giá vượt bid. Giá giảm có thể đáng kể (tài liệu có mô tả mức tối đa lên tới 90% so với PAYG), nhưng **không được dùng tỷ lệ đó để lập ngân sách chắc chắn**.

| Phù hợp | Không nên dùng đơn độc |
|---|---|
| Batch tạo thumbnail, chuyển file OSS, ETL có checkpoint | RDS primary/DB chứa dữ liệu độc nhất |
| CI build runner ephemeral, container image builds có retry | Một API Java duy nhất không thể mất phiên |
| Worker RocketMQ/Kafka-like queue có idempotency và retry | Job tài chính không checkpoint được |
| Stateless ACK node pool có baseline On-Demand | Control-plane hoặc critical service thiếu fallback |
| Parallel map/reduce, inference batch không cần SLA chặt | Workload đòi guaranteed capacity |

Spot cần **interruption handling**: drain, preStop, checkpoint, job queue ack đúng thời điểm, idempotency, lưu output ở OSS/RDS thay vì local disk. Trong ACK, autoscaling cần bổ sung PAYG node pool baseline để không rơi hết capacity nếu Spot được thu hồi đồng thời.

**Spot không được phủ bởi ECS Savings Plan hoặc RI** theo tài liệu billing hiện hành. Không hứa tiết kiệm kép bằng hai discount trên cùng Spot compute.

## 7. Savings Plan: cam kết chi tiêu mỗi giờ, không giữ chỗ ECS

Theo Alibaba Cloud ECS Savings Plans (cập nhật 30/10/2026), một **Savings Plan** áp giảm giá cho **ECS/ECI pay-as-you-go đủ điều kiện, không bao gồm Spot**, với **cam kết chi tiêu theo USD/giờ** trong **1 hoặc 3 năm**. Người mua có thể có tùy chọn all upfront/partial/no upfront theo sản phẩm/tài khoản. Kỳ hạn vẫn phát sinh cam kết dù không có ECS/ECI nào sử dụng.

**Điểm quan trọng:**
- Savings Plan **không cấp máy ảo**, không giữ capacity của một Zone.
- PAYG instance vẫn được tạo, resize, release hoặc chạy autoscaling bình thường.
- Trong mỗi giờ, plan khấu trừ **discounted eligible spend** đến mức hourly commitment; phần usage vượt commitment được tính theo PAYG hoặc cơ chế ưu đãi khác hợp lệ.
- Nếu usage thấp hơn commitment, vẫn trả **đủ hourly commitment**; phần chưa dùng của giờ đó không tự trở thành “credit” chuyển sang giờ sau.
- Có quy tắc match Region, instance family, OS, loại phí và ưu tiên sử dụng; kiểm tra phần **Eligible items / Offset Rules** trước khi mua.

### 7.1. Hai loại Savings Plans

| Loại | Độ linh hoạt | Khi nào chọn |
|---|---|---|
| **ECS Compute Savings Plan** | Gắn với một **instance family và Region** theo điều kiện sản phẩm, thường cho discount tốt hơn | Baseline ổn định trong cùng family/Region |
| **General-purpose Savings Plan** | Phạm vi **rộng hơn qua Regions/families/OS**, theo danh mục đủ điều kiện | Workload thay instance family, mở nhiều Region, dịch chuyển công suất |

Đừng hiểu “general-purpose” là giảm giá mọi dịch vụ Alibaba Cloud. Tài liệu savings plan ECS xác định chủ yếu **ECS và ECI PAYG** và liệt kê những billable items hỗ trợ cụ thể; **RDS, OSS, NAT, ALB** không tự được khấu trừ bởi ECS Savings Plan.

### 7.2. Chi trả upfront khác số tiền cam kết

- **Hourly spend commitment** là mức tiền plan phải tiêu mỗi giờ cho tới hết kỳ.
- **Payment option** quyết định trả trước nhiều/ít và phần thanh toán theo kỳ.
- **Actual usage coverage** là tổng các charge đủ điều kiện được plan khấu trừ.
- **Uncovered usage** tiếp tục tính theo PAYG hoặc discount được hỗ trợ.
- **Unused commitment** là chi phí cơ hội/lãng phí nếu mua vượt baseline.

Nếu chọn 3 năm chỉ vì đơn giá hiệu quả cao hơn mà workload có thể kết thúc sau 6 tháng, rủi ro lãng phí có thể lớn hơn phần giảm giá.

### 7.3. Savings Plan không giải quyết availability

Khi một Alibaba Cloud AZ hết capacity, Savings Plan vẫn có thể tiếp tục tính commitment dù bạn không tạo được instance matching. Nhu cầu **đặt trước capacity** là bài toán khác, cần xem subscription/Capacity Reservation/Zonal RI theo sản phẩm — đừng chỉ mua Savings Plan để bảo đảm chỗ chạy cho workload quan trọng.

## 8. Reserved Instance (RI): ưu đãi compute PAYG theo quy tắc khớp

**Reserved Instance** trong hệ ECS là một **cơ chế khấu trừ hóa đơn cho instance PAYG khớp thuộc tính**, không phải một ECS instance thực. RI có kỳ hạn và phương thức thanh toán all upfront/partial/no upfront theo điều kiện hỗ trợ; chi phí RI vẫn phát sinh dù không có instance matching.

| Tiêu chí | **Regional RI** | **Zonal RI** |
|---|---|---|
| Phạm vi | Theo Region, có linh hoạt Zone và instance size trong family phù hợp | Theo Region + **Availability Zone + instance type** cụ thể |
| Đặt trước capacity | **Không** | **Có** theo mô tả sản phẩm |
| Giảm bill PAYG | Có khi match | Có khi match |
| Đổi workload | Linh hoạt hơn trong Region/family | Hẹp hơn, có rủi ro khớp sai |
| Hợp cho | Workload ổn định theo family nhưng chuyển AZ | Critical workload cần bảo đảm capacity tại một AZ |

Alibaba Cloud khuyến nghị trong tài liệu 2026 **xem Savings Plans trước RI** vì tính linh hoạt. Tuy nhiên **Zonal RI** vẫn có lý do nếu yêu cầu capacity reservation. Cần kiểm tra điều kiện cụ thể của loại ECS/Zone, ratio matching và rights; RI không khấu trừ Spot và thông thường chủ yếu tính phần **compute**, không giảm tất cả disk/network.

### 8.1. RI không miễn phí nếu không sử dụng

Một tổ chức mua RI ở Region A, sau đó chuyển dịch vụ Java sang Region B sẽ không tự mang quyền lợi RI Regional A theo. Nếu thay instance family không còn match thì chi phí PAYG mới có thể tăng trong khi RI cũ tiếp tục tính. Trước mọi refactor/migration compute, kiểm tra bảng **RI utilization/coverage**.

### 8.2. Sự khác nhau giữa RI và capacity reservation

Một **capacity reservation** đặt trước khả năng cấp tài nguyên theo mô hình được hỗ trợ; một **Savings Plan** chỉ đặt trước chi tiêu và giảm bill. **Zonal RI** kết hợp một phần đặc tính khấu trừ và giữ capacity. Không đồng nhất với “cứ trả trước PAYG thì Alibaba phải cấp được GPU bất kỳ Region nào”.

## 9. Resource Plan, SCU và data transfer plans

Không phải mọi thứ đều nên mua theo instance/month. **Resource plan** là trả trước **quyền khấu trừ lượng tiêu thụ** của một billable item, ví dụ OSS storage theo class hoặc Internet outbound traffic.

### 9.1. OSS resource plans

Theo OSS Billing Overview 2026, OSS mặc định **PAYG**, có thể mua resource plan cho một số billable items thường gặp:

| Loại plan | Có thể khấu trừ | Không tự khấu trừ |
|---|---|---|
| OSS Standard LRS storage plan | Storage capacity **Standard LRS** đủ điều kiện | ZRS/IA/Archive hoặc request/public outbound nếu không đúng plan |
| OSS Standard ZRS storage plan | Storage capacity **Standard ZRS** đủ điều kiện | LRS nếu không trùng loại |
| Outbound Internet data transfer plan | Public Internet outbound traffic đủ điều kiện | OSS cross-region replication traffic và origin traffic không được hỗ trợ |
| Một số class-specific plans | IA/Archive/Cold Archive theo quy tắc riêng | Không tự áp lên mọi storage class |
| Storage Capacity Unit (SCU) | Các storage capacity items được SCU hỗ trợ, có thể gồm nhiều dịch vụ | Requests/traffic hoặc items ngoài scope |

Một bucket OSS không phải “subscription bucket” chỉ vì mua plan. Bucket vẫn tồn tại và sinh usage; hệ thống billing **ưu tiên trừ quota plan phù hợp**, phần vượt quota bị tính PAYG; sau khi plan hết hạn thường quay về PAYG.

### 9.2. Mismatch plan gây lãng phí thật

Ví dụ:
- Bucket thực dùng Standard **ZRS** nhưng mua plan Standard **LRS**: plan không offset phần ZRS.
- Workload tạo 5 triệu requests nhưng chỉ mua storage plan: request fees vẫn là PAYG.
- Copy OSS giữa Regions: **cross-region replication traffic** không được một outbound Internet plan tự giảm giá.
- Mua quota lớn chỉ vì một tháng Black Friday: tháng còn lại có thể không sử dụng hết.

Trước khi mua, xem **Region, redundancy type, storage class, billing item, thời hạn, quota refresh frequency** và cách khấu trừ thể hiện trên billing statement. Không dùng một plan cho nhiều loại item nếu tài liệu không nói có thể.

### 9.3. Ví dụ quota storage

Giả sử storage plan **500 GiB-month equivalent** theo kỳ được công bố, trong tháng dữ liệu đủ điều kiện tương đương **300 GiB-month**:

- 300 được offset theo cơ chế của plan.
- 200 GiB-month equivalent **không được sử dụng** trong kỳ (theo cách đo plan).
- Plan vẫn đã được mua; phần không dùng **không hoàn tiền theo giả định** khi chưa có điều khoản tương ứng.

Nếu tháng sau usage tương đương 600 GiB-month thì:
- 500 được offset nếu còn đầy đủ quota ở chu kỳ đó.
- 100 còn lại **PAYG**, cộng mọi request/traffic và dịch vụ ngoài scope.

**Chú ý:** Storage plans có đơn vị/chu kỳ trừ quota khác nhau tùy class, có loại quota theo GiB mỗi giờ và package có tổng quota. Bài toán minh họa bằng GiB-month chỉ là công cụ ước lượng; phải quy đổi theo **quy tắc trừ phí thực của plan** trước khi đặt mua.

### 9.4. Data Transfer Plan và SCU

- **Data Transfer Plan** của các dịch vụ mạng có scope và thời hạn riêng; đừng suy từ tên chung rằng nó giảm mọi phí cross-region, NAT CU hoặc CDN.
- **Storage Capacity Unit (SCU)** là đơn vị khấu trừ các chi phí storage thuộc danh mục hỗ trợ. Xem đúng loại cloud disk, snapshot, NAS, OSS và conversion factors, không coi SCU là một disk.
- Từng plan/SCU có thể áp ưu tiên trừ trước các discount plans khác. Nếu cùng item được nhiều công cụ khấu trừ, phải kiểm tra **thứ tự chính thức** thay vì cộng phần trăm discount một cách độc lập.

## 10. Thứ tự khấu trừ và tránh “discount stacking” ảo

Theo trang **Eligible resources and deduction rules of savings plans** của Alibaba Cloud 2026, thứ tự ưu tiên tổng quát với compute/storage eligible items có thể là:

1. **Reserved Instances và Storage Capacity Units** (theo item tương ứng).
2. **ECS Compute Savings Plans**.
3. **General-purpose Savings Plans**.
4. **Coupons**.

Có các quy tắc bổ sung cho nhiều savings plans (ngày hết hạn/thời gian mua), product items và billing cycle. Khi plan này đã offset phí hợp lệ, plan khác không phải tự giảm thêm một tỉ lệ lên **cùng một khoản phí**. Những thay đổi offset rules có thể ảnh hưởng hóa đơn đang xử lý.

Ví dụ câu quảng cáo “RI giảm 30%, Savings Plan giảm 20%, coupon giảm 10% nên được giảm tổng 60%” **không hợp lệ** nếu chưa hiểu đối tượng, thứ tự và mức giá được dùng để khấu trừ.

### 10.1. Cách điều tra một khoản không được giảm

- Charge nằm ở **product/billable item** nào?
- Có phải PAYG compute ECS/ECI đủ điều kiện hay đang là Subscription/Spot?
- Có đúng **Region, family, OS, charge type**, billing account không?
- RI/SCU có dùng hết trước đó không?
- Savings Plan đã đạt hourly commitment không?
- Mỗi plan có đang active và đúng payment/term/offset settings không?
- Charge đã phát sinh **trước khi mua** hay ngoài thời gian effective?
- Có delay hạch toán, chưa lên Cost Analysis nhưng đã lên bill detail không?

Kết luận bằng bill line items và plan usage report, không chỉ dựa vào tổng tiền thanh toán mỗi ngày.

## 11. Quyết định chi phí dựa trên đường nhu cầu theo thời gian

~~~mermaid
flowchart TD
    W["Đo workload ít nhất một chu kỳ đại diện"] --> SEG["Tách baseline / peaks / batch / stateful"]
    SEG --> C1{"Có chạy liên tục và ít thay cấu hình?"}
    C1 -->|"Có"| SUB["So Subscription vs Savings Plan/RI vs PAYG"]
    C1 -->|"Không"| PAYG["PAYG / Serverless / scheduled shutdown"]
    SEG --> BATCH{"Có chấp nhận interruption/checkpoint?"}
    BATCH -->|"Có"| SPOT["Spot cho phần burst/batch, có fallback"]
    BATCH -->|"Không"| GUAR["PAYG baseline / capacity protection"]
    SEG --> STORAGE["OSS/Disk/Traffic usage theo billing item"]
    STORAGE --> PACK["Resource plan/SCU khi matching và đủ dùng"]
    SUB --> FIN["Tính breakeven, cash flow, commitment risk"]
    PAYG --> FIN
    SPOT --> FIN
    PACK --> FIN
    FIN --> BUY{"Owner + Finance + SRE approval"}
    BUY --> MON["Theo dõi utilization/coverage/cost anomalies"]
~~~

Đường tải ứng dụng có thể chia thành:

- **Baseline:** 2 ECS API chạy 24/7 giữ SLA.
- **Business-hour traffic:** 3 ECS workers chạy 8 giờ × 22 ngày.
- **Peak:** autoscaling thêm 10 Pods/ECS trong vài giờ.
- **Batch:** 30 workers chạy 2 giờ/ngày, có retry/checkpoint.
- **Stateful:** RDS MySQL/Redis/OSS không thể stop tùy tiện.
- **Managed fees:** ACK cluster, ALB LCU, NAT CU, SLS request/ingest và traffic.

**Chiến lược hỗn hợp** thường hiệu quả hơn áp một mô hình cho toàn account: baseline có cam kết phù hợp, autoscale giữ PAYG, Spot dành cho phần chịu được gián đoạn, storage/traffic mua resource plan theo nhu cầu thực.

## 12. Mô hình tổng chi phí sở hữu (TCO) của ứng dụng Java

Chi phí “một ECS/tháng” không phải chi phí vận hành một hệ Spring Boot có HA và observability. Mô hình định tính:

\[
C_{\mathrm{system}} =
C_{\mathrm{compute}} + C_{\mathrm{storage}} +
C_{\mathrm{database}} + C_{\mathrm{network}} +
C_{\mathrm{managed}} + C_{\mathrm{security}} +
C_{\mathrm{observability}} + C_{\mathrm{backup}} +
C_{\mathrm{operational}}
\]

Trong đó:
- Compute gồm ECS instances/ECI/ACS theo phương thức tương ứng.
- Storage gồm ECS disks, OSS objects/versions, NAS, snapshots, backups.
- Database gồm RDS instance class, storage, proxy, read replicas, backup/IO extras.
- Network gồm EIP outbound, NAT, ALB/CLB/NLB, cross-region traffic và gateway.
- Managed gồm ACK Pro cluster fee, API gateway/queues/serverless, certificate services nếu dùng.
- Observability gồm SLS log ingest/storage/query, ARMS/Prometheus tracing và CloudMonitor add-ons.
- Security gồm WAF/Cloud Firewall/KMS/Secret Manager/Security Center theo edition.
- Operational gồm thời gian đội ngũ, incident/DR drills, migration và cost of downtime.

Không phải mục nào cũng tính phí trong mọi kiến trúc; **liệt kê những dịch vụ thực sự dùng và chọn đơn giá chính thức theo Region**. Việc giảm 30% giá compute có thể chỉ giảm 10% tổng hệ thống nếu network/DB chiếm phần lớn hóa đơn.

### 12.1. Mô hình chi phí theo billable item

| Dịch vụ | Đơn vị cần lấy từ hóa đơn | Thay đổi khi scale | Kế hoạch ưu đãi có thể xem |
|---|---|---|---|
| ECS API | vCPU/RAM instance-hours, image/disk | Số node × thời gian | Subscription/Savings Plan/RI/Spot |
| ACK Pro | Cluster-hours + ECS/ECI/ACS node charges | Số cluster và node/pod-hours | Cluster management resource package khi hỗ trợ, compute plans riêng |
| RDS | Instance/RCU-hour, storage GiB, backup/IO | DB load, replica count, storage | Subscription/PAYG/serverless theo engine |
| OSS | GiB-duration, requests, outbound GiB, class | Dung lượng, objects, traffic | Storage/traffic plan, SCU theo phạm vi |
| ALB/NAT/EIP | LCU/CU/instance-hours, bandwidth/traffic | Requests/connections/bytes | Theo billing riêng; không áp ECS Savings Plan bừa |
| SLS/ARMS | Ingest, storage, query/trace, agents | Log volume, sampling, retention | Theo pricing/edition riêng |
| Backup | Snapshot/backup GiB, cross-region transfer | Retention và data churn | Storage plans khi đúng product/item |

## 13. Tính điểm hòa vốn subscription so với PAYG

Giả sử cùng một cấu hình ECS, **chỉ tính compute**, giá PAYG là \(p\) USD/giờ, subscription tương đương \(S\) USD/tháng. Nếu PAYG compute chỉ bị tính tiền trong \(H\) giờ thật nhờ **release/scheduling/economical mode hợp lệ**:

\[
C_{\mathrm{PAYG}}=p\times H
\qquad
C_{\mathrm{subscription}}=S
\]

Điểm hòa vốn lý thuyết:

\[
H_{\mathrm{break-even}}=\frac{S}{p}
\]

### 13.1. Ví dụ số hoàn toàn giả định

Giả sử:
- ECS PAYG compute: **0,12 USD/giờ**.
- ECS subscription compute tương đương: **58 USD/tháng**.
- Tháng so sánh giả định **730 giờ**.
- Không có disk, EIP, paid image, VAT, giá đặc biệt, refund hoặc phí thay đổi cấu hình trong hai mức trên.

\[
H_{\mathrm{break-even}}=\frac{58}{0.12}\approx483.33\ \text{giờ/tháng}
\]

Tỷ lệ hoạt động hòa vốn \(483.33/730\approx66.2\%\).

| Kiểu chạy | Giờ PAYG tính tiền | PAYG compute (USD) | Subscription compute (USD) | Phương án rẻ hơn trong ví dụ |
|---|---:|---:|---:|---|
| App luôn chạy | 730 | 87,60 | 58,00 | Subscription |
| Worker chỉ 22 ngày × 8 giờ | 176 | 21,12 | 58,00 | PAYG nếu dừng tính compute hợp lệ |
| Nhiệm vụ tạm 300 giờ | 300 | 36,00 | 58,00 | PAYG |
| Gần hòa vốn | 483,33 | ≈58,00 | 58,00 | Tùy điều khoản và rủi ro |
| Peak 600 giờ | 600 | 72,00 | 58,00 | Subscription về riêng compute |

**Không áp công thức sai:** nếu worker 176 giờ `Running` nhưng 554 giờ còn lại bị **Stopped - standard**, ECS PAYG vẫn có thể bị tính compute gần **730 giờ**. Khi đó dùng 176 làm \(H\) là sai. Phải chọn phương thức stop/release thật và tính phí disk/EIP còn giữ.

### 13.2. Vì sao điểm hòa vốn thực tế khác?

- Subscription có discount thay đổi theo thời hạn 1/3/12 tháng và chính sách.
- Thanh toán upfront có **chi phí vốn/cash flow**, không chỉ đơn giá tháng.
- PAYG dễ scale down và đổi instance family; subscription kém linh hoạt hơn.
- Subscription đổi cấu hình hoặc hủy sớm có phí/refund rules.
- Rủi ro restart/availability của economical mode có thể không chấp nhận.
- Tài nguyên còn lại (disk, traffic, snapshot) không được khấu trừ cùng cách.
- Số giờ trong tháng khác 730; dùng hourly actual theo bills và lịch thật.

Do vậy, phép tính hòa vốn là **bộ lọc ban đầu**, chưa phải quyết định mua cuối cùng.

## 14. Tính hiệu quả Savings Plan theo cam kết USD/giờ

**Mô hình đơn giản** để học, không thay thế engine tính bill của Alibaba Cloud:

- Hai ECS PAYG chạy ổn định 24/7.
- Một ECS thứ ba chỉ hoạt động trung bình 25% số giờ.
- PAYG compute mỗi ECS là **0,12 USD/giờ**.
- Giả định Savings Plan giảm phần compute phù hợp **20%**, tức effective price **0,096 USD/giờ** với cùng cấu hình (con số hoàn toàn giả định).
- Mua hourly spend commitment **0,192 USD/giờ** để phủ đúng **hai ECS baseline** khi chúng hoạt động.

### 14.1. Không có Savings Plan

\[
C_0 = 730\times(2+0.25)\times0.12
=197.10\ \mathrm{USD}
\]

### 14.2. Có Savings Plan đủ khớp baseline

Mức cam kết và overage PAYG trong giả định:

\[
C_{\mathrm{commit}}=730\times0.192=140.16
\]

\[
C_{\mathrm{extra}}=730\times0.25\times0.12=21.90
\]

\[
C_{\mathrm{mixed}}=140.16+21.90=162.06\ \mathrm{USD}
\]

Phần tiết kiệm so với PAYG là **35,04 USD/tháng**, tức khoảng **17,78%** trong ví dụ. Đây **không phải mức giảm giá sản phẩm thực**: thực tế matching/deduction, upfront option, eligible billed items và phiên bản instance ảnh hưởng hóa đơn.

### 14.3. Commitment quá lớn gây lãng phí

Nếu mua commitment để phủ ba ECS liên tục \(3\times0.096=0.288\) USD/giờ nhưng ECS thứ ba chỉ chạy 25% thời gian, tiền cam kết là:

\[
730\times0.288=210.24\ \mathrm{USD}
\]

Ngay cả không có overage compute, chi phí này **cao hơn PAYG 197,10 USD** của toàn bộ ví dụ. “Discount 20%” vẫn có thể khiến tổng tiền **tăng** do hourly commitment không được dùng đủ.

**Kết luận lựa chọn:** Ưu tiên mua commitment để phủ **nhu cầu PAYG đủ điều kiện ổn định ở mức thấp đáng tin**, sau đó giữ burst PAYG/Spot; chỉ tăng commitment sau khi có lịch sử sử dụng và dự báo bảo thủ.

## 15. Coverage, utilization, effective discount và waste

Đối với Savings Plan và RI, cần phân biệt:

- **Coverage:** bao nhiêu phần trăm eligible PAYG usage/bill được covered bởi plan.
- **Utilization:** bao nhiêu phần trăm commitment/quyền RI đã thực sự sử dụng để offset các charges đủ điều kiện.
- **Effective savings:** chênh lệch tổng hóa đơn thực của phương án có và không có commitment, đã xét all upfront/partial/payment.
- **Waste:** portion commitment paid nhưng không matched/consumed, hoặc resource plan quota hết hạn.
- **Uncovered cost:** phần usage PAYG vượt khả năng/scope plan.

Công thức học thuật để đo:

\[
\mathrm{coverage} =
\frac{\mathrm{eligible\ usage\ covered}}{\mathrm{total\ eligible\ usage}}
\]

\[
\mathrm{utilization} =
\frac{\mathrm{commitment\ used}}{\mathrm{commitment\ purchased}}
\]

**Chú ý:** Alibaba Cloud báo utilization/coverage theo thước đo riêng và chu kỳ billing, có thể dùng tiền ở discounted rate thay vì raw unit-hours. Không trộn numerator USD discounted với denominator USD on-demand rồi cho rằng tỷ lệ đúng. Dùng báo cáo chính thức **Savings Plan/Reserved Instance Usage and Coverage** làm nguồn cuối cùng.

### 15.1. Các mẫu số liệu cần báo

| Chỉ số | Tín hiệu xấu | Hành động |
|---|---|---|
| SP utilization | 50% trong nhiều tuần | Ngừng mua thêm, kiểm tra chuyển workloads/matching; xem hợp đồng |
| SP coverage | 20% trong khi PAYG compute tăng mạnh | Đánh giá thêm cam kết **nếu baseline đủ ổn định** |
| RI match rate | 0% sau đổi instance family/Zone | Kiểm tra rules/khả năng sửa RI hoặc thay workload phù hợp |
| OSS plan usage | Plan Standard LRS còn dư, ZRS PAYG cao | Mismatch plan/bucket redundancy |
| Subscription idle | ECS dùng CPU rất thấp nhưng trả 24/7 | Rightsize/đánh giá vòng đời; idle CPU chưa đủ để kết luận thừa capacity |
| Spot interruption | Batch fails hoặc recovery cost cao | Tăng baseline PAYG, giảm spot ratio/đổi job design |
| Network overage | NAT/ALB/data transfer vượt budget | Kiểm tra traffic path, cache, internal endpoints, throttle |

Một plan với coverage cao nhưng utilization thấp vẫn có thể lãng phí; một plan utilization 100% nhưng coverage thấp có thể đang quá nhỏ hoặc workload burst thực sự không phù hợp cam kết.

## 16. RDS: subscription, PAYG và serverless không giống ECS

Theo RDS Billing Overview 2026, ApsaraDB RDS có **subscription, PAYG và serverless** theo engine/edition. Serverless tính theo **RDS Capacity Units (RCUs)** thực tế dùng và storage/billable items liên quan, không phải một VPS được mua 24/7 theo fixed instance type.

### 16.1. So sánh RDS theo workload

| Nhu cầu | Phương án nên đánh giá | Lưu ý |
|---|---|---|
| Database production ổn định 24/7 | Subscription hoặc PAYG theo chi phí dài hạn | Tính cả storage, backup, replicas, availability |
| Integration test ngắn ngày | PAYG hoặc serverless hỗ trợ | Có thể vẫn tính storage/backup khi không có query |
| Database tải dao động mạnh | Serverless phù hợp nếu engine hỗ trợ và performance đạt | RCU min/max, cold behavior, SLA và cấu hình |
| Migration tạm/DR rehearsal | PAYG test DB instance có TTL | Kiểm tra quên release và backup retention |
| DR standby | PAYG/subscription/serverless tùy RTO | Warm standby tốn tiền nhưng giúp phục hồi nhanh |

Chuyển billing method của RDS **không phải thao tác rename nhãn**: theo docs, có chuyển PAYG ↔ Subscription cho MySQL/SQL Server/PostgreSQL/MariaDB; PAYG ↔ Serverless có giới hạn engine (ví dụ MySQL được liệt kê trong bảng thời điểm 2026). Kiểm tra edition/charge type và trạng thái, backup trước khi thay cấu hình ảnh hưởng availability.

**Không mua ECS Savings Plan với kỳ vọng RDS compute giảm**. Hai sản phẩm có billing/discount programs khác nhau.

### 16.2. Không tiết kiệm bằng cách làm mất data

RDS còn dữ liệu đơn hàng và backup retention yêu cầu nghiêm ngặt. Release instance PAYG để tránh phí không thể được tự động hóa nếu chưa có data owner approval, snapshot/backup đã restore-test và kế hoạch retention. Đưa resource vào Terraform `prevent_destroy` và cloud-side deletion protection khi hỗ trợ, cộng chính sách budget không tự xóa resources quan trọng.

## 17. ACK/ECI/ACS và chi phí node pool

Một ACK managed cluster có các billable items **tách biệt**:

- **Cluster management fee:** theo loại ACK (tài liệu 2026 ghi ACK Pro có phí quản lý cluster; Basic/Dedicated khác cơ chế).
- **ECS nodes:** mỗi node là ECS instance có billing method riêng.
- **ECI virtual nodes/Pods và ACS:** theo giá của ECI/ACS và ưu đãi **riêng**, không suy ra mọi plan ECS đều phủ mọi dịch vụ container.
- **SLB/ALB/NLB:** ingress/load balancer và API server endpoints.
- **EIP/NAT Gateway:** outbound traffic, NAT CU, public bandwidth.
- **Disks/NAS/OSS:** PV/PVC, container logs, registry artifacts.
- **Observability:** ARMS/SLS/traces/metrics và monitoring agent nếu áp dụng.

### 17.1. HPA không nhất thiết giảm tiền ECS ngay

Trong Kubernetes:
- **Horizontal Pod Autoscaler (HPA)** tăng/giảm số Pod.
- **Cluster Autoscaler/ESS** cần tăng/giảm node capacity khi Pod requests phù hợp.
- Nếu HPA giảm Pod nhưng node pool **không scale down**, ECS nodes vẫn bị tính phí.
- Node pool subscription không thể được xóa và hoàn tiền theo logic PAYG giản đơn khi traffic thấp.
- Một số autoscaled ECS nodes mặc định sử dụng **PAYG**, có thể được Savings Plan/RI khấu trừ khi đủ điều kiện.

Một thiết kế thực tế:
- 2–3 baseline nodes chạy liên tục theo model tối ưu.
- Autoscaling nodes PAYG cho các đợt tăng load.
- Spot pool cho jobs tolerate interruption với taints/tolerations hoặc node selectors phù hợp.
- HPA/VPA/node auto scaling đo CPU/memory/queue lag, không dựa vào cảm tính.

### 17.2. Unit economics cho workload Java

Tạo metrics:
- **USD / 1.000 HTTP requests**.
- **USD / 1.000 orders thành công**.
- **USD / GiB object lưu trữ**.
- **USD / consumer event processed**.

Ví dụ nếu chi phí ACK/ECS/ALB liên quan trong tháng là **1.000 USD giả định**, xử lý **2 triệu orders thành công**, compute-related unit cost là:

\[
\frac{1000}{2{,}000{,}000}\times1000
=0.50\ \mathrm{USD / 1000\ orders}
\]

Không dùng unit cost này làm cost toàn hệ thống nếu chưa thêm RDS/OSS/requests/network/security/DR. Đặc biệt nếu số đơn giảm 50% nhưng commitment giữ nguyên, **unit cost tăng** dù nominal bill không đổi.

## 18. OSS, EIP, NAT, ALB: đừng bỏ qua phí ngoài compute

### 18.1. OSS là nhiều billable items, không chỉ dung lượng

| Item | Ví dụ phát sinh | Biện pháp phù hợp |
|---|---|---|
| Storage capacity | Lưu object 1 TiB quanh năm | Chọn đúng LRS/ZRS và storage class, resource plan/SCU phù hợp |
| Requests | Nhiều GET/LIST/PUT do ứng dụng Java | Cache, batch, access pattern, phù hợp API semantics |
| Public outbound traffic | Người dùng download trực tiếp từ OSS | CDN/cache khi hiệu quả, tối ưu payload, outbound data plan tương ứng |
| Cross-region traffic | CRR/DR copy objects | Chọn RPO/Region, tránh copy không cần thiết |
| Temporary storage/retrieval | Restore archive hoặc convert class | Dự toán retrieval và minimum storage duration |
| Replication/processing | Image processing/acceleration | Chỉ bật theo nghiệp vụ |

Lưu ý: Resource plan outbound Internet traffic **không tự offset cross-region replication traffic** theo OSS traffic billing docs. Đây là nguyên nhân phổ biến của “đã mua gói nhưng hóa đơn vẫn tăng”.

### 18.2. Network path thay đổi hóa đơn

- ECS có public IP khác với đi ra qua EIP/NAT.
- NAT Gateway có instance/CU fees, và Internet egress có khoản tương ứng.
- ALB/NLB/CLB có billing model theo instance/LCU/traffic/edition.
- Cross-zone/cross-region/cross-border traffic có thể có line items.
- Gọi OSS/RDS bằng **private/internal endpoints** có thể tối ưu đường truyền/latency và giảm một số loại traffic fee tùy Region và sản phẩm, nhưng **không suy ra tất cả traffic nội bộ đều miễn phí**.

Chỉ thay PAYG sang subscription cho compute ECS không làm các network charge tự biến mất.

## 19. Chi phí thực tế theo vòng đời tài nguyên

### 19.1. Mua, chạy, dừng, mở rộng, hết hạn

~~~mermaid
flowchart LR
    CREATE["Create ECS/RDS/OSS"] --> RUN["Running/Active usage"]
    RUN --> SCALE["Resize/Autoscale"]
    SCALE --> RUN
    RUN --> STOP["Stop / Economical mode"]
    STOP --> RESTART["Start; capacity may differ"]
    RESTART --> RUN
    RUN --> RETIRE["Release / Expire / Unsubscribe"]
    RETIRE --> LEFT["Remaining disks, snapshots, EIP, backups, logs"]
    LEFT --> BILL["Audit for residual charges"]
~~~

Sau khi xóa ECS, vẫn có thể còn:
- Detached disks, custom images/snapshots.
- EIP/SLB/NAT resources.
- OSS buckets và object versions.
- RDS backups/DR snapshots.
- SLS Logstore retention và ARMS data.
- Unused Savings Plan/RI commitments.

**Không xóa tài nguyên chỉ để làm sạch bảng giá**: tài nguyên data-bearing cần bảo vệ bằng backup/retention, approval và kiểm thử restore. FinOps tốt tối ưu vòng đời nhưng không hy sinh security/availability.

### 19.2. Các bước đổi billing method

1. Xác minh instance ID, product/Region/AZ, state và pricing hiện tại.
2. Đọc docs **Convert Subscription ↔ PAYG** của đúng dịch vụ/edition; một số trạng thái không hỗ trợ.
3. So sánh tiền mua mới, refund/proration hoặc khoản cần thanh toán.
4. Đánh giá service impact (restart, change capacity, disk association, renewal).
5. Phê duyệt bởi owner/SRE/finance khi thay resource production.
6. Thao tác trên sandbox trước khi áp vào tài nguyên quan trọng.
7. Kiểm chứng billing status trong console **và bill detail sau kỳ settlement**.
8. Ghi vào inventory/IaC để automation không tạo lại instance với billing method cũ.

Không sửa `instance_charge_type` trong Terraform rồi apply production mà không đọc plan: đổi billing có thể là update/ForceNew theo resource/provider version và API constraints, cần kế hoạch tránh replacement có dữ liệu.

## 20. FinOps: dữ liệu nào dùng để quyết định mua cam kết?

Một quyết định nên dựa trên ít nhất một chu kỳ nghiệp vụ đại diện:

| Dữ liệu | Cách dùng |
|---|---|
| Hourly eligible compute spend 30–90 ngày | Xác định baseline vững để mua Savings Plan |
| ECS family/Region/OS breakdown | Xác định ECS Compute Savings Plan hay General-purpose/RI |
| Resource count + lifecycle | Phát hiện ECS dev/test idle/Stop standard |
| CloudMonitor CPU/memory/network | Rightsize cùng SLO, không chỉ tìm máy CPU thấp |
| RDS usage/RCU/storage/backup | Đánh giá fixed vs serverless và phí data |
| OSS capacity/class/requests/egress | Chọn plan đúng class/billing item |
| Budget by env/team/product | Giới hạn bất thường và chargeback |
| Deployment/DR forecast | Tránh 3-year lock-in trước migration |
| Utilization/coverage reports | Chứng minh cam kết mới đem lại tiết kiệm |
| Business volume | USD/order, USD/tenant, cost vs customer growth |

**Ưu tiên dữ liệu hourly, không chỉ monthly total.** Hai đội cùng tốn 5.000 USD/tháng PAYG compute có thể có mẫu sử dụng khác: đội A đều 24/7, đội B tăng vọt vào 20 giờ cuối tháng. Một commitment tính theo USD/giờ có lợi nhiều hơn với đội A.

### 20.1. Percentile của spend không phải lúc nào cũng đủ

Chọn Savings Plan bằng **p5/p10 hourly spend** (hoặc một baseline bảo thủ) có thể tránh overcommit nhưng phải:
- Loại trừ một số giờ bất thường/incident không đại diện bằng phân tích có lý do.
- Dự báo việc decommission/migrate ECS/ECI trong 1/3 năm.
- Xem từng account/Region/family và các RI đã khấu trừ trước.
- Không lấy tổng PAYG của RDS/OSS/NAT làm eligible savings spend.
- Kiểm tra khối lượng usage mùa vụ, shutdown weekends và tăng trưởng/giảm trưởng.

Dữ liệu quá khứ không bảo đảm tương lai, vì vậy cam kết nên kèm **scenario conservative/base/growth** và break-even analysis.

## 21. Cost allocation tags và Cost Analysis

Alibaba Cloud **Expenses and Costs → Cost Analysis** hỗ trợ lọc theo account, product, Region, billing item, tags và thời gian. **Cost Allocation Tags** giúp phân nhóm/định tuyến chi phí theo team, service, environment, cost center.

### 21.1. Taxonomy cho module Java/Alibaba Cloud

~~~yaml
# Tag policy nội bộ minh họa, KHÔNG phải API schema chính thức.
requiredTags:
  - key: environment
    allowedValues: [dev, staging, prod]
  - key: application
    example: order-service
  - key: owner
    example: team-commerce
  - key: cost-center
    example: cc-42
  - key: data-classification
    allowedValues: [public, internal, confidential]
  - key: lifecycle
    allowedValues: [permanent, temporary]
temporaryResources:
  required:
    - expires-at
    - cleanup-owner
~~~

Tài nguyên phải được **gắn tags thực** và **enable cost allocation tags** trong Expenses and Costs khi dịch vụ cho phép thì mới sử dụng để filter hóa đơn. Không coi mọi sản phẩm hỗ trợ tags và cost allocation ở cùng mức độ. Shared ALB/ACK/SLS/RDS có thể cần **allocation keys** như CPU requests, namespace metrics, tenant traffic hoặc business volume ngoài billing native.

### 21.2. Showback và chargeback

- **Showback:** báo chi phí theo team mà chưa tính tiền nội bộ.
- **Chargeback:** phân bổ chi phí vào ngân sách/cost center theo quy tắc thống nhất.

Với cluster ACK chung, một cách phân bổ compute:
1. Tách baseline shared cluster fee/node fee.
2. Phân theo namespace và CPU/memory requests hoặc actual usage theo policy.
3. Phân traffic/ALB/OSS/RDS shared bằng metric có thể kiểm chứng.
4. Ghi khoản **unallocated/idle** riêng, không ép chia giả gây sai lệch.
5. Đối chiếu tổng phân bổ với hóa đơn **sau discount** và ghi quy tắc phân bổ Savings Plan/RI.

Một ứng dụng đặt hàng có 60% cluster CPU requests không đồng nghĩa tạo ra đúng 60% mọi phí network/database. Cần chọn proxy phân bổ đúng bản chất.

## 22. Budgets, cảnh báo và giới hạn dữ liệu thời gian thực

**Budget Management** của Alibaba Cloud hỗ trợ budget theo tiền và theo usage/coverage cho Savings Plans/RI, cùng cảnh báo khi actual/forecast đạt ngưỡng. **Cost Analysis** hữu ích cho phân tích, nhưng có **độ trễ**: tài liệu 2026 nêu dữ liệu tổng hợp từ bill đã finalized, có thể trễ khoảng một ngày và current-month data thêm khoảng 48 giờ sau khi detailed bills sinh, không bao gồm các charge chưa settle.

Vì vậy **budget alert không phải một hard quota** ngăn resource provision ngay lập tức. Trong khoảng trước khi billing data cập nhật, một worker/bug có thể tạo nhiều tài nguyên và phát sinh chi phí đáng kể.

### 22.1. Quy trình nhiều lớp

1. **Budget:** ngưỡng 50/80/100% actual và forecast; thông báo owner/finance/SRE.
2. **Provisioning guardrail:** Policy-as-code/approval với instance type/GPU/Region, quotas và allowed services.
3. **Monitoring gần real time:** CloudMonitor/ACK node count/EIP traffic/SLS ingest/OSS request volume, vì bill data trễ.
4. **Allocation:** resource groups/tags/account/subscription giúp tìm owner của chi phí bất thường.
5. **Action:** tắt sandbox workers có TTL sau khi kiểm tra không có dữ liệu quan trọng, hoặc hạ autoscaling limit bằng quy trình được duyệt.
6. **Audit:** ghi ai tạo/đổi plan, ai mua SP/RI và vì sao; review saved commit/CR của IaC.
7. **Review:** so budget với actual đã chốt, điều chỉnh forecast/cam kết.

### 22.2. Cảnh báo riêng cho commitment

- Savings Plan/RI **utilization quá thấp** so với ngưỡng nội bộ trong nhiều ngày.
- Sắp hết hạn/hết term và PAYG baseline còn lớn.
- Savings Plan coverage thấp khi eligible spend ổn định tăng.
- OSS resource plan quota sắp hết/hết hạn, chuyển lại PAYG.
- Subscription ECS/RDS sắp hết hạn hoặc auto-renew payment có nguy cơ thất bại.
- Unallocated cloud cost tăng mạnh so với tháng trước.

Không cảnh báo “chi phí giảm hôm nay” là success nếu thực tế production down và không còn người dùng; cost and reliability cần được xem đồng thời.

## 23. Vận hành cam kết dài hạn an toàn

Mua cam kết là quyết định **tài chính và kỹ thuật**; đội platform không nên tự mua 3 năm chỉ dựa vào một tuần dashboard.

### 23.1. Hồ sơ duyệt mua nên có

- Billing account/cross-account sharing được phép hay không.
- Loại plan: subscription, ECS Compute SP, General-purpose SP, Regional/Zonal RI, OSS plan/SCU.
- Phạm vi products/Regions/families/eligible billing items.
- Kỳ hạn/tuỳ chọn upfront, toàn bộ cash commitment.
- Lịch sử eligible hourly spend và forecast cho kỳ cam kết.
- Utilization/coverage ước tính theo conservative/base/growth.
- Rủi ro migration, thay instance family, đóng sản phẩm/Region, autoscaling plan.
- Capacity assurance requirement riêng, nếu có.
- Renewal/expiration, refund/unsubscribe constraints.
- Người owner theo dõi hàng tháng và thời điểm đánh giá lại.

### 23.2. Kịch bản giảm nhu cầu bất ngờ

Giả sử công ty mua Savings Plan 3 năm để phủ 20 ECS nhưng sau 8 tháng chuyển ứng dụng sang RDS serverless và managed functions, chỉ còn 4 ECS. Commitment còn lại **không tự chấm dứt** chỉ vì đã xóa ECS. Phải đánh giá trước **eligible PAYG compute còn giữ** và khả năng dùng plan across families/regions, nhưng không giả định plan có thể hoàn tiền hoặc bán lại.

Với subscription, chuyển instance sang PAYG có thể có refund theo chính sách và điều kiện; với RI/SP trả trước hoặc theo kỳ, xử lý tài chính khác. Không dùng chính sách đổi loại này để suy sang loại kia.

### 23.3. Chiến lược mua tăng dần

1. Chạy PAYG giai đoạn đo nhu cầu.
2. Rightsize và loại bỏ idle resources trước khi mua commitment.
3. Mua commitment đủ phủ baseline bảo thủ.
4. Quan sát một vài kỳ billing và báo cáo utilization/coverage.
5. Chỉ mở rộng commitment khi stable eligible spend tiếp tục tăng.
6. Không mua theo peak giờ lễ hội nếu phần peak không kéo dài đa số giờ.
7. Thiết lập cảnh báo về expiration/renewal và chuẩn bị exit.

## 24. Code/IaC và guardrail chi phí

### 24.1. Không đưa số tiền discount vào resource HCL một cách mơ hồ

Có thể khai báo Alibaba Cloud ECS/RDS billing method trong IaC theo **provider schema/version**; nhưng Savings Plan, RI và resource plans là các **đơn vị tài chính/offset**, không nhất thiết được tạo/đổi bằng cùng resource block hoặc một cú pháp HCL thông thường. Trước khi tự động hóa mua plan, phải kiểm tra API, quota, permission và luồng approve của billing system.

Ví dụ nội dung **policy nội bộ** (không phải Terraform/ROS/OPA schema chạy ngay):

~~~yaml
costPolicy:
  environment: prod
  maxInstanceFamilyChangeWithoutApproval: false
  allowedRegions: ["approved-region-a", "approved-region-b"]
  requireOwnerAndCostCenter: true
  requireBudgetEstimateForNewResources: true
  disallowUnreviewedLongTermCommitment: true
  requireDataBackupBeforeRelease: true
  reviewSubscriptionExpiryDaysBefore: 30
  alertOnSavingsPlanUtilizationBelowPercent: 75
  enforceDevResourceTTL: true
  prodAutoDeleteOnBudgetAlert: false
~~~

Tại sao `prodAutoDeleteOnBudgetAlert: false`? Cảnh báo tiền không cho biết resource nào có dữ liệu, quyền SLO hoặc tình trạng DR. Auto-delete RDS/OSS có thể biến chuyện vượt ngân sách thành **mất dữ liệu nghiêm trọng**.

### 24.2. Build cost check trong CI/CD

~~~text
PR thay đổi hạ tầng (Terraform/ROS/Kubernetes)
  -> Validate syntax + plan review
  -> Detect create/resize/Region change
  -> Estimate incremental run-rate and peak overlap
  -> Check budget/approval/quota
  -> Check destructive data-risk
  -> Deploy canary/staging
  -> Compare actual billable signals
  -> Review invoice and unit economics
~~~

Không giả định cost estimate từ plan bằng actual bill: pricing còn phụ thuộc network traffic, requests, tiering, time in state, negotiated discount và resource plan matching. Cần so sánh **dự toán vs thực tế** và ghi sai số.

## 25. Bài thực hành: chọn mô hình cho hệ bán hàng Spring Boot

**Bối cảnh sandbox:** hệ order-service có hai ECS API chạy 24/7, một worker chạy 8 giờ/ngày làm việc, ACK chạy batch image processing, RDS MySQL lưu đơn hàng, OSS lưu hóa đơn, ALB và NAT Gateway phục vụ public/API egress. Không cần mua tài nguyên đắt hoặc Savings Plan thật để hoàn thành bài; có thể dùng **billing/pricing calculator + dữ liệu giả lập** và chỉ tạo sandbox nhỏ được phép.

### Phần A — Inventory

1. Liệt kê ECS instance IDs/type/Region/AZ/billing method, status, disks, EIPs, snapshots.
2. Liệt kê RDS class/storage/backup, OSS storage class/LRS-ZRS/requests/traffic.
3. Liệt kê ACK cluster type, ECS node pools, ECI/ACS, SLB/ALB/NAT, SLS/ARMS.
4. Gắn tags owner, application, environment, cost-center và lifecycle.
5. Kiểm tra hóa đơn/Cost Analysis theo product, item, Region, owner; không dùng dữ liệu nhận dạng khách hàng.

### Phần B — Mô phỏng lựa chọn compute

1. Giả định PAYG ECS compute 0,12 USD/giờ, subscription 58 USD/tháng, tháng 730 giờ.
2. Tính `H_break-even`, so 24/7, 22×8 giờ, 300 giờ và 600 giờ.
3. Xác minh chi phí PAYG khi **Stopped - standard** khác **Economical Mode**.
4. Dùng model 2 ECS baseline + 1 ECS trung bình 25% thời gian để tính Savings Plan commitment 0,192 USD/giờ theo mức giả định.
5. So sánh khi overcommit commitment 0,288 USD/giờ, giải thích vì sao đắt hơn PAYG.
6. Chọn baseline subscription/SP/RI, autoscale PAYG và Spot batch, nêu rõ availability risk.

### Phần C — Mô phỏng storage/network plan

1. Tính 500 GiB quota plan nhưng chỉ dùng 300 GiB-month equivalent; xác định phần không dùng.
2. Giả lập 600 GiB-month equivalent; xác định phần overage PAYG.
3. Trộn Standard LRS và Standard ZRS để thấy một plan LRS không offset ZRS.
4. Thêm OSS requests và Internet outbound/cross-region traffic; liệt kê các khoản plan không offset.
5. Tính chi phí còn lại của detached disk, snapshot, EIP và SLS sau khi dừng ECS.

### Phần D — Tạo guardrail và báo cáo

1. Tạo budget theo environment/project với ngưỡng 50/80/100%.
2. Dựng tag policy và dashboard phân bổ theo owner/cost center.
3. Tạo checklist trước khi mua 1/3 năm SP/RI và cơ chế owner approval.
4. Thiết kế lifecycle TTL cho dev/test; không tự động release RDS/OSS có dữ liệu.
5. Báo cáo estimated vs observed run-rate, eligible spend, utilization/coverage, monthly bill residuals.
6. Đề xuất danh mục tối ưu trong **3 kịch bản**: conservative, base, peak.
7. Xác định cảnh báo commitment expiration và rollback/change-of-plan theo hợp đồng.

**Tiêu chí đạt:** chọn đúng model theo demand shape, nhận diện rõ phí ngoài compute, công thức hòa vốn đúng, không coi Savings Plan là capacity reservation, không xếp chồng discount ảo và có guardrail bảo vệ dữ liệu.

## 26. Ma trận kiểm thử kiến thức và tính toán

| ID | Trường hợp | Kết quả mong đợi |
|---|---|---|
| C01 | ECS PAYG chạy 100 giờ, compute 0,12 USD/giờ | Compute cost giả định = 12 USD |
| C02 | ECS PAYG stop standard trong 500 giờ | Compute vẫn có thể bị tính phí |
| C03 | ECS PAYG economical mode, phù hợp điều kiện | Compute dừng tính, disk/EIP/snapshot có thể vẫn tính |
| C04 | ECS economical mode restart khi AZ thiếu capacity | Có rủi ro không start được |
| C05 | ECS subscription 24/7 | So full-month PAYG và phí prepaid đúng kỳ |
| C06 | ECS subscription bị stop | Không tự hoàn lại phí |
| C07 | ECS subscription gắn PAYG data disk/EIP | Bill PAYG bổ sung vẫn phát sinh |
| C08 | PAYG instance cần chạy 176 giờ và có thể release/stop economy | PAYG rẻ hơn subscription trong giả định |
| C09 | Subscription 58 USD vs PAYG 0,12/h | Hòa vốn ≈ 483,33 giờ |
| C10 | Savings Plan được mua mà không có ECS/ECI đủ điều kiện | Commitment vẫn phải trả |
| C11 | Savings Plan mua để phủ Spot | Không offset Spot |
| C12 | Savings Plan mua để giảm RDS | Không thuộc ECS/ECI SP scope |
| C13 | Savings Plan commitment 0,192/h trong 730 giờ | 140,16 USD commitment giả định |
| C14 | Baseline 2 ECS, worker chạy 25%, SP 20% discount giả định | Tổng chi phí 162,06 USD |
| C15 | Overcommit 0,288 USD/h | 210,24 USD commitment > PAYG 197,10 USD |
| C16 | Zonal RI so Regional RI | Zonal có capacity reservation theo điều kiện |
| C17 | RI khớp Region sai | Không có discount áp vào instance đó |
| C18 | Subscription ECS đổi Region sau nửa kỳ | Xem conversion/refund constraints, không coi là portable |
| C19 | OSS Standard LRS plan + bucket ZRS | Không match, charges PAYG |
| C20 | OSS outbound plan + cross-region replication | Không offset phí CRR |
| C21 | OSS plan 500 quota vs usage 600 | Phần vượt 100 PAYG nếu quota đúng scope |
| C22 | OSS plan hết hạn | Quay sang PAYG theo cơ chế thông thường |
| C23 | ACK HPA giảm Pod nhưng ECS node không giảm | Vẫn có ECS node fees |
| C24 | ACK Pro cluster dùng ECS nodes | Cluster fee và cloud resource fees riêng |
| C25 | Spot node bị thu hồi | Batch checkpoint/retry, fallback PAYG |
| C26 | ECS released nhưng snapshot còn | Snapshot vẫn có thể bị tính phí |
| C27 | SLS logs tăng 10× vì debug | Cost alert theo ingest chứ không chỉ ECS |
| C28 | Cost Analysis hiện số liệu trễ | Không dùng để kết luận mức spend real time |
| C29 | Budget alert tới 100% | Không tự chặn mọi cloud provisioning |
| C30 | Thêm tag vào resource nhưng chưa enable allocation | Cost Allocation view có thể chưa sử dụng tag |
| C31 | SP utilization 50%, coverage 80% | Cần điều tra overcommit/matching, không mua thêm ngay |
| C32 | Riêng báo cáo monthly total giống nhau nhưng hourly pattern khác | Commitment decision có thể khác |
| C33 | Một sản phẩm thay đổi bill method nhưng addon giữ PAYG | Kiểm tra từng billable item |
| C34 | Đề xuất xóa RDS theo budget | Hard gate backup/approval không cho auto-delete |
| C35 | SP/RI cùng khớp resource | Không cộng thẳng % giảm giá; xem deduction priority |
| C36 | Lập forecast sau migration ECS → serverless | Giảm cam kết compute vì eligible baseline thay đổi |

## 27. Những sai lầm thường gặp

1. **Cho rằng PAYG chỉ trả khi có HTTP requests.** ECS, RDS, disk có thể tính tiền cả lúc ứng dụng nhàn rỗi.
2. **Dừng ECS standard rồi cho rằng tiền compute bằng 0.**
3. **Cho rằng economical mode miễn phí mọi thứ hoặc luôn restart được.**
4. **Mua subscription cho dev/test chỉ chạy vài giờ mỗi ngày.**
5. **Mua commitment 3 năm khi chưa chắc workload còn tồn tại sau migration.**
6. **Coi Savings Plan là máy chủ hoặc bảo đảm GPU/capacity có sẵn.**
7. **Cho rằng Savings Plan offset Spot, RDS, OSS hoặc mọi dịch vụ.**
8. **Nhầm Regional RI với Zonal RI khi cần reserve capacity.**
9. **Mua RI sai Region/instance family rồi trách hóa đơn không giảm.**
10. **Không phân biệt upfront payment, hourly commitment và eligible usage.**
11. **Tính “mua 20% discount” nhưng không tính unused hourly commitment.**
12. **Cộng % RI, SP và coupon trên cùng bill như cộng số học.**
13. **Mua resource plan OSS không đúng LRS/ZRS/storage class.**
14. **Cho rằng OSS storage plan giảm cả GET/PUT và Internet outbound.**
15. **Cho rằng outbound traffic plan giảm cả CRR/cross-region traffic.**
16. **Đo cost một ECS, bỏ qua RDS, NAT, ALB, SLS, backup và cloud disk.**
17. **Nhìn CPU thấp rồi xóa ECS có dữ liệu mà không có backup/owner.**
18. **Chỉ tối ưu chi phí mà bỏ qua SLO và rủi ro Spot interruptions.**
19. **Cho rằng HPA scale down Pod sẽ tự giải phóng ECS node.**
20. **Dùng budget alert làm hard quota và tin số liệu hoàn toàn real time.**
21. **Không gắn tags/cost center, khiến idle resources không có người chịu trách nhiệm.**
22. **Không xem khoản PAYG còn phát sinh bên trong ECS subscription.**
23. **Bỏ qua expiry/renewal; ứng dụng ngừng hoạt động khi subscription hết hạn.**
24. **Không có quyền duyệt mua các cam kết tài chính dài hạn.**
25. **Sửa billing method bằng Terraform nhưng không review khả năng replacement/data loss.**
26. **Không đo SP utilization/coverage, chỉ nhìn “saved rate” trên trang quảng cáo.**
27. **Đánh giá savings bằng một tháng peak không đại diện.**
28. **Không tính cash flow, chi phí vốn, VAT/FX, negotiated discounts và refunds.**

## 28. Checklist trước khi lựa chọn mô hình thanh toán

- [ ] Đã xác định cloud account/Region, dịch vụ, edition và tất cả billable items.
- [ ] Có dữ liệu usage hourly đại diện và kế hoạch 1/3 năm nếu định cam kết.
- [ ] Phân loại baseline, peaks, batch interruptible, stateful workloads.
- [ ] So sánh PAYG/subscription/Spot/Serverless bằng cùng đơn vị và assumptions.
- [ ] Khi dùng economical mode, điều kiện hỗ trợ, IP, capacity và disk charges đã được kiểm tra.
- [ ] Đã tính điểm hòa vốn subscription và kỳ hạn/chi phí vốn, tiền trả trước.
- [ ] Savings Plan/RI dùng đúng eligible items, Region/family/OS và billing account.
- [ ] Không coi Savings Plan là capacity reservation.
- [ ] Với RI, đã cân nhắc regional vs zonal và khả năng khớp instance.
- [ ] Hourly commitment được chọn theo baseline bảo thủ, không theo peak.
- [ ] Có forecast utilization, coverage, unused commitment và overage.
- [ ] Resource plans/SCU đúng storage class, redundancy, Region, quota và thời hạn.
- [ ] Có lịch renew/expiration alerts, không để RDS/ECS production hết hạn bất ngờ.
- [ ] Đã xem refund/conversion rules trước khi thay billing method.
- [ ] Tổng chi phí gồm ECS/ACK/RDS/OSS/network/storage/logs/backup/security và residual charges.
- [ ] Có cost allocation tags, cost center/owner và quy tắc shared costs.
- [ ] Có budget alerts và monitoring các chỉ số near real-time, không coi budget là hard quota.
- [ ] Có guardrail IaC/CI cho instance type, Region, dữ liệu có nguy cơ bị xóa.
- [ ] Migration/scale plans không làm commitment trở nên thừa.
- [ ] Có review sau mua bằng hóa đơn thực và utilization/coverage reports.
- [ ] Có owner chịu trách nhiệm tối ưu liên tục và không vi phạm SLO/security.

## 29. Câu hỏi tự kiểm tra

1. Billable item khác billing method và discount plan như thế nào?
2. ECS PAYG compute tính theo đơn vị nào và settling theo chu kỳ nào trong tài liệu hiện tại?
3. Vì sao ECS PAYG ở trạng thái Stopped - standard vẫn có thể mất tiền?
4. Economical mode giải phóng gì, giữ lại gì và có rủi ro restart nào?
5. PAYG khác subscription về linh hoạt thay cấu hình/Region và payment timing?
6. Subscription ECS có thể phát sinh PAYG charge cho những tài nguyên nào?
7. Spot có phù hợp với database primary duy nhất không? Vì sao?
8. Savings Plan là capacity reservation hay discount theo hourly spend commitment?
9. Hai loại Savings Plan có khác nhau về Region/family flexibility?
10. Nếu không có resource eligible trong một giờ, hourly commitment có mất không?
11. Vì sao Savings Plan không tự áp dụng cho RDS hoặc OSS?
12. RI Regional khác RI Zonal ở khả năng đặt trước capacity?
13. Khi nào RI Zonal có thể hữu ích hơn Savings Plan dù kém linh hoạt?
14. Vì sao không cộng số học các phần trăm RI/SP/coupon?
15. OSS Standard LRS plan có dùng để offset ZRS bucket không?
16. Khi resource plan OSS hết quota hoặc hết hạn, bill sẽ ra sao?
17. Công thức tính điểm hòa vốn subscription với PAYG là gì?
18. Với 0,12 USD/giờ và 58 USD/tháng, điểm hòa vốn khoảng bao nhiêu giờ?
19. Tính chi phí PAYG 176 giờ theo giá giả định 0,12 USD/h.
20. Nếu mua hourly commitment 0,288 USD/h cho usage biến động, vì sao có thể tốn hơn PAYG?
21. Coverage và utilization khác nhau ở mẫu số và mục đích?
22. HPA giảm số Pod nhưng không giảm ECS nodes sẽ ảnh hưởng bill thế nào?
23. RDS serverless tính compute bằng gì và có miễn phí storage không?
24. Vì sao một OSS outbound data transfer plan không giảm cross-region replication traffic?
25. Những phí nào bị bỏ sót khi chỉ nhìn giá ECS instance?
26. Vì sao Cost Analysis có thể không phản ánh chi phí phát sinh ngay phút này?
27. Tag resource đã được gắn có đủ để chia được cost center hay cần bật cost allocation tags?
28. Vì sao không được auto-delete RDS/OSS có dữ liệu khi nhận budget alert?
29. Những bằng chứng nào cần trước khi mua commitment 1 hoặc 3 năm?
30. Khi nào nên giữ baseline subscription/SP và burst PAYG/Spot thay vì chọn một hình thức cho tất cả?

## 30. Tài liệu tham khảo chính thức

Các nguồn dưới đây là tài liệu Alibaba Cloud cập nhật trong năm 2026. Trang mua sản phẩm, contract, price calculator và bill detail trong chính tài khoản mới là căn cứ cuối cùng cho **đơn giá, Region, điều kiện thanh toán và quyền lợi**. Các số tiền trong bài đều là giả định để học cách tính, không phải giá chào bán.

### Tổng quan phương thức tính tiền

- [Expenses and Costs — Understand Alibaba Cloud billing methods](https://www.alibabacloud.com/help/en/user-center/product-overview/quickly-understand-the-billing-modes-of-alibaba-cloud-products) — PAYG, subscription, Savings Plan và resource plan.
- [ECS — Overview of billing methods](https://www.alibabacloud.com/help/en/ecs/overview-of-billing-methods) — compute/disk/network, spot, RI, SCU và data transfer plans.
- [ECS — Billing overview](https://www.alibabacloud.com/help/en/ecs/billing-overview) — billable items và tính tiền tài nguyên.
- [ECS — Instance type billing](https://www.alibabacloud.com/help/en/ecs/instance-types) — subscription, PAYG, spot và đặc điểm tính phí.
- [ECS — Pay-as-you-go](https://www.alibabacloud.com/help/en/ecs/pay-as-you-go-1) — tính theo giây, stop/release và economical mode.
- [ECS — Subscription](https://www.alibabacloud.com/help/en/ecs/subscription) — trả trước, expiry, conversion và PAYG add-ons.
- [ECS — Economical mode](https://www.alibabacloud.com/help/en/ecs/user-guide/economical-mode) — phí còn lại và rủi ro restart/capacity.
- [ECS — Change PAYG to Subscription](https://www.alibabacloud.com/help/en/ecs/change-the-billing-method-of-an-ecs-instance-from-pay-as-you-go-to-subscription-1) — prerequisites và phạm vi thành phần chuyển đổi.

### Cam kết, khấu trừ và năng lực

- [ECS — What is a savings plan?](https://www.alibabacloud.com/help/en/ecs/savings-plans) — loại kế hoạch, 1/3 năm, hourly spend, overage, giới hạn.
- [ECS — Savings Plan eligible items and deduction rules](https://www.alibabacloud.com/help/en/ecs/savings-plan-credit-rules) — matching/priority và commitment utilization.
- [ECS — What is a reserved instance?](https://www.alibabacloud.com/help/en/ecs/reserved-instances) — Regional/Zonal RI, payment options, capacity reservation.
- [ECS — Billing method FAQ](https://www.alibabacloud.com/help/en/ecs/billing-method-faqs) — bảng so sánh subscription/RI/SP và các câu hỏi billing.
- [ECS — Purchase resource reservation](https://www.alibabacloud.com/help/en/ecs/user-guide/purchase-a-resource-reservation) — capacity reservation và các ràng buộc.
- [ECS — Spot instance overview](https://www.alibabacloud.com/help/en/ecs/spot-instances) — biến động giá và preemption.

### RDS, ACK, OSS và cost management

- [RDS — Billing overview](https://www.alibabacloud.com/help/en/rds/product-overview/billing-overview) — subscription, PAYG, serverless RCU.
- [ACK — Billing overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/ack-pro-cluster-billing) — management fees và cloud resources.
- [ACK — Cloud resource costs](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/billing-of-cloud-services) — ECS/ECI/ACS, EIP, ALB và NAT.
- [OSS — Billing overview](https://www.alibabacloud.com/help/en/oss/billing-overview) — storage, requests, outbound transfer và plans.
- [OSS — Billing methods](https://www.alibabacloud.com/help/en/oss/billing-method/) — PAYG vs prepaid resource plan/SCU.
- [OSS — Traffic fees](https://www.alibabacloud.com/help/en/oss/traffic-fees) — outbound Internet plan scope, CRR not covered.
- [OSS — Purchase resource plans](https://www.alibabacloud.com/help/en/oss/purchase-resource-plans) — storage class/quota/cycle và áp dụng.
- [OSS — Plan expiry and renewal](https://www.alibabacloud.com/help/en/oss/when-a-resource-plan-is-about-to-expire-or-when-the-plan-expires) — hết hạn quay về PAYG và matching.
- [Expenses and Costs — Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/) — báo cáo, filter, forecast và độ trễ dữ liệu.
- [Expenses and Costs — Budget Management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget) — budgets theo tiền và commitment utilization/coverage.
- [Expenses and Costs — Cost Allocation Tags](https://www.alibabacloud.com/help/en/user-center/cost-label) — tags, cost center và allocation.
- [Expenses and Costs — Resource plan FAQ](https://www.alibabacloud.com/help/en/user-center/support/resource-plan-faq) — quota, overage, hiệu lực và billing delay.

**Kết luận:** Chọn mô hình tài chính đúng cần bắt đầu từ **bản đồ billable items và đường sử dụng thực theo giờ**, không từ một tỷ lệ giảm giá đơn lẻ. **PAYG** tối ưu linh hoạt; **subscription** hợp nhu cầu ổn định và chấp nhận trả trước; **Savings Plan/RI** giảm bill PAYG đủ điều kiện đổi lấy cam kết; **resource plan/SCU** giảm phí storage/traffic đúng phạm vi; **Spot** phù hợp workloads chịu được preemption. Mọi phương án phải được kiểm chứng bằng **hóa đơn, utilization/coverage, cảnh báo chi phí, dự toán rủi ro và SLO**, không tiết kiệm bằng cách phá dữ liệu hoặc giảm độ sẵn sàng.
