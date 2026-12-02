# Kết hợp Auto Scaling và lịch tắt môi trường ngoài giờ

Trong quá trình học và triển khai ứng dụng trên Alibaba Cloud, môi trường phát triển (`dev`), kiểm thử (`test`), tích hợp (`staging`) và demo thường chỉ có người dùng trong giờ làm việc. Tuy nhiên, các ECS instance hoặc worker nodes vẫn có thể chạy cả đêm và cuối tuần, trong khi ứng dụng không phát sinh giao dịch có ích. Ngược lại, việc dừng mọi máy lúc 18:00 để cắt chi phí có thể khiến **Auto Scaling tạo lại máy**, làm thất lạc dữ liệu tạm, phá vỡ lịch CI/CD hoặc không kịp khôi phục môi trường vào sáng hôm sau.

Bài thuộc chương **Quản lý chi phí** của module `CLOUD_PROVIDERS_ALIBABA`. Với định hướng thiết kế và vận hành an toàn trên Alibaba Cloud, từ tài khoản, RAM, VPC, ECS, OSS, ApsaraDB RDS đến container, serverless, tích hợp sự kiện và quan sát hệ thống, mục tiêu là xây dựng một chính sách có thể **tự tăng năng lực khi cần, giảm hoặc dừng tài nguyên khi không cần và đo được chi phí thật** mà không làm suy giảm mức phục vụ đã cam kết.

Hai cơ chế liên quan nhưng **không tương đương**:

- **Auto Scaling (ESS):** điều chỉnh số lượng ECS hoặc tài nguyên hỗ trợ trong **scaling group** theo lịch (scheduled tasks) hoặc điều kiện đo được (event-triggered/target tracking tasks). Scale-in thường **loại bỏ hoặc giải phóng instance do nhóm quản lý** theo lifecycle, không phải chỉ tắt hệ điều hành.
- **CloudOps Orchestration Service (OOS):** lên lịch **start/stop** những ECS độc lập hoặc các loại tài nguyên được hỗ trợ, với chế độ dừng và điều kiện tính phí riêng. Không nên dùng OOS tắt thủ công máy đang bị Auto Scaling/ACK node pool điều khiển vì controller có thể phục hồi instance hoặc thay node.

**Thông điệp chính:** giảm số lượng máy, đưa máy vào trạng thái `Stopped` và thực sự dừng tính phí compute là **ba kết quả khác nhau**. Muốn tiết kiệm, phải hiểu **ai đang quản lý vòng đời instance**, billing mode, nguồn dữ liệu cần giữ và hiệu quả đo được trên hóa đơn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt scheduled scaling, metric-based scaling, scheduled start/stop và tự động scale-to-zero; chọn đúng kỹ thuật theo loại workload.
2. Thiết kế lịch hoạt động cho môi trường dev/test theo thời gian địa phương, ngày làm việc, ngày nghỉ, maintenance window và ngoại lệ `keep-alive`.
3. Phối hợp **minimum, maximum, expected instance count** với scaling rules mà không gây xung đột giữa lịch và metric.
4. Sử dụng OOS để dừng ECS **pay-as-you-go** bằng Economical Mode khi đủ điều kiện; xác minh phần chi phí nào tiếp tục tính.
5. Đảm bảo ECS/ACK, application, CI/CD, RDS, OSS, lưu trữ và mạng được **drain/start** theo thứ tự an toàn.
6. Tính toán số **instance-hours**, dự báo mức tiết kiệm và xác minh bằng Expenses and Costs, resource tags và monitoring.
7. Xây dựng guardrails, quy trình rollback và bài thực hành chứng minh môi trường tự khởi động đúng lịch, tự mở rộng khi có tải và không hoạt động ngoài giờ trái phép.

## 1. Kịch bản hệ thống và vấn đề tối ưu

Giả sử doanh nghiệp có ba môi trường:

| Môi trường | Mục đích | Thời gian cần phục vụ | Chính sách ban đầu |
|---|---|---|---|
| `prod` | Khách hàng tạo đơn, thanh toán, xử lý sự kiện. | 24/7 theo SLO. | Duy trì capacity tối thiểu an toàn; Auto Scaling điều chỉnh theo traffic, **không tự scale về 0**. |
| `staging` | Kiểm thử release, tích hợp, UAT. | Chủ yếu ngày làm việc; có thể có test đêm. | Scheduled baseline + event-based scaling; có ngoại lệ khi chạy test. |
| `dev` | Môi trường theo nhóm hoặc dự án cá nhân. | Thứ Hai–Thứ Sáu, ví dụ 09:00–18:00 giờ Việt Nam. | Có thể scale group về 0 hoặc stop ECS độc lập ngoài giờ sau khi kiểm tra workload. |
| `performance-lab` | Load test định kỳ. | Theo lịch chạy test được phê duyệt. | Tạo/cấp phát trước test; giám sát, tự giải phóng sau test. |

Tài nguyên gắn vào các môi trường có thể gồm ECS (máy chạy Spring Boot), worker ACK, ALB, VPC, NAT Gateway, RDS, OSS, SLS và backup/snapshot. Không phải tất cả đều tiết kiệm chỉ bằng cách tắt ECS:

- **Compute:** trả theo thời gian sử dụng hoặc cam kết mua; có thể giảm khi scale-in hoặc một số stop modes.
- **Đĩa và dữ liệu:** system/data disks, snapshots, OSS objects, RDS storage và backup có vòng đời tính phí riêng.
- **Mạng:** EIP, NAT Gateway, ALB và data transfer có thể tiếp tục tính phí theo cấu hình.
- **Platform:** phí quản lý ACK, dịch vụ cơ sở dữ liệu, telemetry và các dịch vụ đi kèm có thể tồn tại kể cả khi số pod/instance bằng 0.
- **License/commitment:** subscription, reserved capacity, savings plans hay cam kết có thể có chi phí không biến mất khi tắt VM.

### 1.1. Quan hệ giữa các bộ điều khiển

~~~mermaid
flowchart TD
  CI[CI/CD + lịch làm việc] --> POLICY[Policy controller / lịch đã duyệt]
  POLICY -->|Scheduled tasks| ESS[Auto Scaling group]
  POLICY -->|Scheduled start/stop| OOS[CloudOps Orchestration Service]
  METRIC[CloudMonitor: CPU / QPS / metric] -->|Event triggered| ESS
  ESS --> ECS[ECS trong scaling group]
  OOS --> SOLO[ECS độc lập dev/test]
  ACK[ACK HPA + node autoscaling] --> NODES[ACK managed node pools]
  RDS[(RDS / OSS / SLS / backup)] -. phụ thuộc .-> ECS
  RDS -. phụ thuộc .-> SOLO
  FIN[Expenses and Costs + tagging] -. đo chi phí .-> POLICY
  OBS[ARMS / CloudMonitor / SLS] -. health + alerts .-> POLICY
~~~

**Tránh nhiều controller cùng thay một tài nguyên:** một ECS instance nằm trong ESS scaling group có thể bị hệ thống tự bảo trì/recreate khi thiếu capacity; OOS `StopInstance` trực tiếp trên instance đó không phải cách đóng scaling group đáng tin cậy. Tương tự, node ACK được quản lý qua node pool và cluster autoscaler, cần thao tác ở tầng workload/node pool thích hợp.

### 1.2. Chọn chiến lược theo loại tài nguyên

| Loại tài nguyên | Giải pháp ưu tiên | Tại sao? | Điều kiện kiểm tra |
|---|---|---|---|
| ECS stateless trong ESS scaling group | Scheduled task chỉnh minimum/expected capacity; metrics vẫn quản lý phần elastic. | Tập trung thay đổi desired state qua controller có quyền sở hữu. | Scale-in policy, warm-up, tags, lifecycle hooks, khả năng min=0. |
| ECS độc lập chạy dev/test | OOS scheduled start/stop với Economical Mode khi đủ điều kiện. | Giữ instance identity và disks, giảm phí compute ngoài giờ. | Pay-as-you-go/VPC, instance type hỗ trợ, nguy cơ không có capacity lúc restart. |
| ACK worker nodes | Kubernetes workload scaling + ACK node autoscaling/node pool policy. | Pod scheduling và node lifecycle gắn với nhau. | HPA minReplicas, PDB, daemonsets, local storage, cluster fee. |
| RDS dev/test | Đánh giá OOS stop/start **chỉ với loại RDS đủ điều kiện**. | Dừng DB có thể giảm một phần chi phí nhưng không giống ECS. | Engine, edition, billing, backup, storage, HA, khởi động lại và SLA. |
| OSS, snapshots, backup | Lifecycle/retention policy, tối ưu storage class và dung lượng. | Không có trạng thái “tắt OSS” tương đương dừng ECS. | RPO/RTO, compliance, retrieval, chi phí API/egress. |
| ALB/NAT/EIP/SLS | Tối ưu cấu hình hoặc giải phóng khi thật sự không cần qua IaC/change review. | Phí nền tảng có thể tồn tại dù backend bằng 0. | Phụ thuộc DNS/network, retention log và khả năng dựng lại. |
| Workload sự kiện/serverless | Khả năng scale theo event/concurrency của dịch vụ. | Tránh duy trì VM chờ khi tác vụ thưa. | Startup latency, concurrency, timeouts, quotas và chi phí theo invocation. |

## 2. Auto Scaling theo lịch và theo metric bổ sung cho nhau

ESS hỗ trợ **scheduled tasks** đặt thời điểm thực thi một scaling rule hoặc trực tiếp điều chỉnh **Minimum, Maximum, Expected Number of Instances** của scaling group. Nó cũng hỗ trợ event-triggered tasks/target tracking để điều chỉnh khi CPU hoặc các metric khác vượt điều kiện.

### 2.1. Hiểu đúng minimum, maximum và expected capacity

| Thuộc tính | Ý nghĩa | Tác dụng với lịch tắt |
|---|---|---|
| `MinSize` / Minimum Instances | Mức sàn ESS cần duy trì. | Nếu còn 1, không thể yêu cầu group duy trì 0 ổn định. |
| `MaxSize` / Maximum Instances | Số lượng trần group được phép mở rộng. | Giới hạn chi phí/quota trong giờ làm việc và ngoài giờ. |
| `ExpectedNumber` / Expected Instances | Số instance mục tiêu khi group đã bật tính năng expected instances. | Scheduled task có thể đổi giá trị để đẩy group về capacity cần thiết. |
| `Scaling rule` | Quy tắc thêm/bớt hoặc target tracking theo metric. | Cho phép burst trên mức nền nếu min/max hợp lệ. |
| `Scheduled task` | Tác vụ thực hiện tại giờ cố định/lặp lại. | Chuyển baseline giữa giờ làm việc và ngoài giờ. |
| `Cooldown` / warm-up | Thời gian tránh hoặc điều tiết scaling quá dày và đợi instance sẵn sàng. | Cần tính trong lịch khởi động trước giờ làm việc. |

Theo tài liệu **Auto Scaling – Overview of scheduled tasks** (17/07/2026), nếu scaling group **không bật Expected Instances khi tạo**, scheduled task chỉ có thể cấu hình minimum/maximum; nếu **đã bật expected instances**, khi task đặt min/max thì phải đặt cả expected, nếu không activity có thể bị từ chối. Đọc cấu hình group thực tế trước khi áp mẫu.

### 2.2. Mẫu base + elastic capacity

Thay vì để CPU rule và scheduled task tranh nhau thay desired count, chia trách nhiệm:

- **Scheduled task:** xác định **mức nền tối thiểu** theo giờ làm việc và sau giờ.
- **Target tracking/event-based scaling:** tăng/giảm **phần công suất đàn hồi** phía trên mức nền trong min/max.
- **Cost guardrail:** giới hạn upper bound, loại máy, region và tổng chi phí.

Ví dụ `staging` cần 2 ECS trong giờ UAT, có thể mở tới 5 khi chạy test:

| Giai đoạn | Min | Expected | Max | Metric-based scaling |
|---|---:|---:|---:|---|
| Trước UAT | 0 | 0 | 2 | Có thể tắt hoặc giữ theo policy; nếu bật, có thể kích hoạt scale-out. |
| 08:30–18:30 ngày làm việc | 2 | 2 | 5 | Cho phép scale out khi nhu cầu tăng và scale in không thấp hơn 2. |
| Sau UAT | 0 | 0 | 2 | Cần tránh metric cũ/cảnh báo kích hoạt lại tài nguyên không mong muốn. |

Tài liệu chính thức **Best practices for coordinating scheduled and event-triggered tasks** (17/07/2026) nêu rõ việc chỉ sửa **Expected Instances** có thể bị target tracking/event task ghi đè trước khi hoạt động scaling hoàn tất. Cách được khuyến nghị là đặt **đồng thời Minimum và Expected Instances** khi muốn bảo vệ baseline, còn event tasks mở rộng bên trên mức nền.

**Một điểm cần thận trọng:** thiết lập `min=0` và `expected=0` **không tự bảo đảm duy trì zero** nếu vẫn còn event-triggered scaling rule có quyền nâng expected. Muốn ngoài giờ thật sự bằng 0, phải thiết kế guardrail kiểm soát trigger, ví dụ giới hạn max theo lịch khi hợp lệ, tạm tắt event task theo quy trình hoặc tách nhóm theo mục đích. Sau thay đổi, kiểm tra thực tế rằng group không tự khởi tạo lại.

### 2.3. Không dùng một quy tắc tuyệt đối cho production

Trong `prod`, scale-in về 0 có thể phá SLO. Một nhóm ALB backend cần luôn có số replica khỏe, khả năng chống lỗi AZ và năng lực xử lý lưu lượng nền hoặc webhook chưa dự báo. Vì vậy lựa chọn thường là **sàn capacity cao hơn 0 + scheduled baseline + elastic burst**. Với môi trường dev/test có lịch sử dụng chắc chắn, có thể dùng min 0, nhưng phải có đường **prewarm trước giờ làm việc** và phương án start thủ công khi cần.

~~~mermaid
flowchart LR
  WK[Giờ làm việc / UAT] --> BASE[Scheduled task đặt min + expected]
  LOAD[CPU / QPS / custom metric] --> BURST[Event-triggered scaling]
  BASE --> GROUP[ESS Group]
  BURST --> GROUP
  GROUP --> CAP[Capacity thực tế: trong min/max]
  CAP --> HEALTH[Kiểm tra ECS + ALB + ứng dụng]
  HEALTH -. cảnh báo .-> WK
~~~

## 3. Lập lịch: giờ địa phương, ngày nghỉ và thời gian khởi động

### 3.1. Lịch ví dụ ở Việt Nam

Giả định nhóm làm việc **thứ Hai–thứ Sáu, 09:00–18:00 (Asia/Ho_Chi_Minh, UTC+7)**. Môi trường cần 20 phút để cấp ECS, khởi động Spring Boot, chờ RDS và kiểm tra synthetic API. Lịch hợp lý hơn là:

| Thời điểm địa phương | Hoạt động | Mục tiêu |
|---|---|---|
| **08:40** | Scheduled scale-out / OOS start. | Có thời gian warm-up trước 09:00. |
| **08:40–09:00** | Boot, readiness, smoke test, đồng bộ secrets/cấu hình. | Môi trường phục vụ tốt lúc người dùng bắt đầu. |
| **09:00–18:00** | Target tracking/Auto Scaling theo metric và policy. | Tăng giảm công suất theo tải, giới hạn chi phí. |
| **18:00–18:20** | Đợi CI/CD/test kết thúc, drain kết nối, lưu trạng thái. | Không cắt phiên/giao dịch đang chạy. |
| **18:20** | Scheduled scale-in hoặc OOS stop. | Giảm compute ngoài giờ. |
| **Ngoài giờ / cuối tuần** | Giữ mức nền được phê duyệt, kiểm tra alarm và ngoại lệ. | Không phục hồi trái ý hoặc mất khả năng can thiệp khẩn cấp. |

Các mốc **08:40/18:20** chỉ là ví dụ, phụ thuộc giờ sử dụng thực tế; lịch chạy tác vụ scaling không đồng nghĩa ứng dụng đã **Ready** ngay lúc đó.

### 3.2. Auto Scaling cron dùng UTC

Tài liệu **Overview of scheduled tasks** của Auto Scaling nêu cron có **5 trường** theo thứ tự phút, giờ, ngày tháng, tháng, thứ trong tuần; biểu thức cron sử dụng **UTC+0**, cần chuyển từ giờ địa phương.

Ví dụ các mốc mỗi ngày (chưa lọc thứ Bảy/Chủ nhật):

~~~text
08:40 Asia/Ho_Chi_Minh  = 01:40 UTC  -> 40 1 * * ?
18:20 Asia/Ho_Chi_Minh  = 11:20 UTC  -> 20 11 * * ?
~~~

**Không áp trực tiếp hai cron mỗi ngày nếu mục tiêu chỉ chạy ngày làm việc.** Dùng recurrence theo tuần (thứ Hai–thứ Sáu) hoặc cron có trường day-of-week được kiểm tra chính xác với tài liệu/giao diện hiện hành; kiểm tra cách biểu diễn thứ trong tuần, lịch nghỉ và *Execution Time Preview* trước khi bật production. Một số ví dụ tài liệu có quy ước day-of-week khác nhau, vì vậy không nên đoán ký hiệu chỉ từ thói quen crontab của Linux.

- Nếu team hoạt động theo múi giờ có **DST**, dùng lịch và quy trình chuyển đổi có xem xét daylight saving; UTC cố định không tự bám giờ địa phương khi DST đổi.
- Với cron Auto Scaling, **first execution** và **recurrence end time** phải phù hợp; theo tài liệu, thời điểm Executed At không vượt quá **90 ngày** từ ngày tạo/sửa scheduled task. Nên kiểm tra cách nền tảng định nghĩa recurrence cho tác vụ chạy dài hạn.
- Một cron scheduled task đơn lẻ được hỗ trợ chạy **không quá một lần mỗi 5 phút**; không dùng cron nhiều lần/giây để mô phỏng event-based scaling.
- Đừng quên **ngày nghỉ lễ, đợt load test cuối tuần, ca đêm, demo khách hàng hoặc chạy migration**. Cần owner phê duyệt ngoại lệ có thời hạn và tự động quay lại chính sách chuẩn sau ngoại lệ.

### 3.3. Quy tắc ưu tiên khi lịch và metric xung đột

Lịch tắt và metric scaling có thể tạo “đấu kéo”:

~~~text
18:20 scheduled task đặt expected=0
18:20:30 event-triggered task thấy CPU cao từ batch cuối ngày
18:21 Auto Scaling tăng expected/instance
18:30 controller muốn tắt lại
... tài nguyên tạo rồi xóa liên tục, phát sinh lỗi và chi phí ...
~~~

**Giải pháp:** xác định thứ tự và quyền sở hữu:

1. Ngoài giờ **không có traffic cần phục vụ**: pause batch/test có kiểm soát, hạ HPA/metric triggers hoặc giới hạn capacity phù hợp theo khả năng ESS. Xác minh group hội tụ về 0 và không tự scale out.
2. Ngoài giờ **vẫn có test hoặc background job**: không yêu cầu 0; giữ số instance nền cần thiết hoặc đưa job sang scheduled serverless/worker theo SLA đã định.
3. Trong giờ làm việc: đặt min/expected để prewarm, sau đó metric-based scaling mở rộng trên nền khi có load.
4. Khi on-call **override** lịch vì sự cố: dùng một override flag/record có owner, lý do, TTL và log thay đổi. Không sửa lịch vĩnh viễn chỉ để xử lý một lần demo.

**Ghi nhớ:** Auto Scaling là bộ điều khiển desired state. Việc vừa đặt lịch giảm capacity vừa gọi `StopInstance` thủ công trên thành viên của group là thiết kế sai về ranh giới quản lý.

## 4. Thực hành A: Scheduled tasks trên Auto Scaling group

Đây là phương án dành cho **nhóm ECS do ESS quản lý**. Các thao tác dưới đây được mô tả theo khả năng của Auto Scaling console năm 2026; tên tab có thể thay đổi. Nên thực hành trước trên scaling group lab không chứa dữ liệu production.

### 4.1. Chuẩn bị scaling group

1. **Kiểm tra group hiện tại:** account, region, VPC/vSwitch, security groups, instance configuration, launch template, tags, health check, Min/Max/Expected Instances và danh sách scaling rules. Chỉ làm trên resource có owner rõ.
2. **Xác định tính chất workload:** instance được xem là stateless hoặc có dữ liệu đã được đưa ra OSS/RDS/NAS và backup thích hợp. Không dựa vào dữ liệu duy nhất trong ổ đĩa local của member instance.
3. **Kiểm tra billing và chi phí:** ECS có thể là pay-as-you-go, subscription hoặc spot; việc group scale-in có tác động khác so với chỉ Stop. Kiểm tra life cycle/release policy, dữ liệu đĩa, load balancer registration và warm-up.
4. **Đánh giá giới hạn:** định nghĩa giờ sử dụng, số instance thấp nhất và cao nhất, giới hạn vùng/loại máy, ngân sách, thời gian tạo mới và tài nguyên cần sống suốt giờ ngoài.
5. **Đảm bảo ứng dụng sẵn sàng:** cấu hình start scripts/launch template, secret injection, dependency startup, ALB health check và log/monitoring. Nếu instance mới phải được cấu hình thủ công, lịch scale-to-zero sẽ khiến môi trường khó phục hồi.

### 4.2. Tạo scheduled scale-out trước giờ làm việc

Trong **Auto Scaling console → Scaling Groups → chọn group → Scaling Rules and Tasks / Scheduled Tasks → Create Scheduled Task**:

1. Đặt tên dễ tìm: `dev-shop-ess-start-workday`.
2. Chọn `Scaling Method = Configure Number of Instances in Scaling Group` nếu group hỗ trợ.
3. Với nhóm lab bật Expected Instances, đặt **Minimum = 2, Expected = 2**, và Maximum đủ cho burst (ví dụ 4 hoặc 5) theo cấu hình/validation của group.
4. Đặt `Executed At` thành **08:40 giờ Việt Nam** tương ứng timezone/cron theo giao diện, recurrence các ngày làm việc.
5. Chọn cửa sổ retry của scheduled task theo chính sách, và ghi nhận điều kiện on-call khi scale-out thất bại.
6. Xác minh **first run, recurring next run, policy impact**, sau đó dùng trang scaling activity và ECS instances kiểm tra việc thực thi.

Nếu group **không bật Expected Instances** từ khi tạo, không áp các field expected theo mẫu trên; dùng biến thể chỉ chỉnh min/max hoặc scaling rules mà tài liệu cho phép, đảm bảo kết quả đủ 2 instance sau warm-up. Tính năng/cách cấu hình cần xác nhận theo loại group.

### 4.3. Tạo scheduled scale-in và kiểm tra hội tụ

Tạo task thứ hai `dev-shop-ess-stop-workday`:

- Chạy lúc **18:20 ngày làm việc**, sau cửa sổ drain.
- Với môi trường cho phép scale-to-zero, đặt **Minimum = 0, Expected = 0** và trần Maximum phù hợp. Để thực sự ngăn scale-out ngoài giờ, phải xem policy event-triggered và max tương ứng. Không giả định thay expected luôn giữ được zero.
- Với môi trường cần một worker nền, dùng **Minimum = 1, Expected = 1** để vẫn phục vụ job theo lịch.
- Đặt stop condition: không có job quan trọng đang chạy, không có dữ liệu duy nhất trên disk, readiness/trạng thái workload cho phép scale-in và có backup.

**Đặc biệt quan trọng:** khi scale-in, ESS có thể loại bỏ hoặc release ECS instances theo logic group/lifecycle. Điều này **không giống** dừng ECS và giữ instance ID + system disk trong Economical Mode. Với dữ liệu lưu trên instance, xác minh chính sách storage/lifecycle; không chọn scale-to-zero nếu việc mất một member instance sẽ làm mất dữ liệu.

### 4.4. Phối hợp target tracking/metric scaling

Ví dụ target tracking CPU với Min=2 trong giờ làm việc và Max=5:

| Mốc | Min | Expected gốc | CPU metric | Hành vi cần quan sát |
|---|---:|---:|---|---|
| 08:40 | 2 | 2 | Thấp | Prewarm 2 ECS. |
| 10:00 | 2 | ≥2 | Cao | ESS có thể scale lên 3–5 theo chính sách. |
| 16:00 | 2 | ≥2 | Thấp | ESS có thể giảm xuống, nhưng không dưới 2. |
| 18:20 | 0 | 0 | Cao do job còn chạy | **Xung đột có thể xảy ra**; cần xử lý job/metric task. |
| 19:00 | 0 | 0 | Không còn nhu cầu | Group về 0 nếu không có rule nào đưa lên. |

Không dùng `CPU < 30%` như bằng chứng chắc chắn môi trường có thể tắt. Có thể còn build job, test giữ session, cron, message backlog hoặc long-running transaction. Trước khi thay capacity, đo **nghiệp vụ đang chạy** và cho phép graceful drain.

### 4.5. Cấu hình idempotency và khôi phục lỗi

- Scheduled task nên có **tên/logical purpose riêng**, không tạo task mới mỗi lần CI/CD chạy. Sử dụng IaC/state hoặc reconcile để sửa task hiện có.
- Dừng job không có nghĩa giảm capacity đã thành công; kiểm tra **actual instance count, scaling activities và ALB backend readiness**.
- Nếu xảy ra lỗi quota hoặc vùng thiếu capacity, thử instance types/vSwitch ở nhiều AZ đã được phê duyệt, tăng prewarm window hoặc điều chỉnh thiết kế.
- Nếu có alert nhóm instance dưới baseline, phân biệt **giờ làm việc** và **ngoài giờ** để tránh cảnh báo giả liên tục.
- Đối với sự cố, giữ chức năng **manual override** với quyền có kiểm soát và TTL; không xóa scheduled task không có biên bản.

## 5. Thực hành B: OOS scheduled stop/start cho ECS độc lập

Với máy dev/test **không nằm trong scaling group/node pool**, Alibaba Cloud cung cấp **CloudOps Orchestration Service (OOS)** để tự động start/stop. Theo tài liệu OOS cập nhật tháng 9/2026, các tác vụ scheduled startup/shutdown hỗ trợ **ECS và một số ApsaraDB RDS instances** theo khả năng dịch vụ, cùng các tùy chọn lịch, timezone, stop mode và rate control.

### 5.1. Economical Mode của ECS: khi nào thực sự tiết kiệm?

| Tình trạng ECS | Compute billing | Storage / network / rủi ro |
|---|---|---|
| `Running`, pay-as-you-go | Tiếp tục tính theo cấu hình compute. | Đĩa, EIP, snapshots và dịch vụ đi kèm có phí riêng. |
| `Stopped`, **Standard Mode** (pay-as-you-go) | **Vẫn có thể tính phí compute** như khi chạy. | Dữ liệu và capacity được giữ, restart thường thuận lợi hơn. |
| `Stopped`, **Economical Mode** (pay-as-you-go đủ điều kiện) | Ngừng tính compute vCPU/memory/GPU và một số thành phần tương ứng theo quy định. | **Disks, EIP, snapshots** và các thành phần khác vẫn có thể tính phí; public IP do hệ thống tự cấp có thể thay đổi sau start. |
| `Stopped`, subscription | Tiền subscription vẫn gắn với thời hạn trả trước, stop không hoàn lại phí đã trả. | Vẫn phải tính storage/network phụ thuộc, không tối ưu bằng stop để giảm phí cam kết. |
| ECS **released** | Không tiếp tục tính compute của instance đã giải phóng. | Nguy cơ mất system/data disks, metadata, dữ liệu theo chính sách release; không dùng như thao tác stop bảo toàn dữ liệu. |

**Điều kiện Economical Mode** theo tài liệu ECS gồm: instance **pay-as-you-go** (bao gồm trường hợp spot phù hợp), **thuộc VPC**, instance family **không có local disk** và **không dùng persistent memory**. Khi dừng chế độ này, tài nguyên compute được trả về kho capacity của vùng; nếu hết inventory, **khởi động lại có thể thất bại** (`OperationDenied.NoStock`). Public IP do ECS tự cấp có thể bị giải phóng và đổi khi start lại; EIP có thể giữ định danh mạng theo cấu hình nhưng bản thân EIP tiếp tục phát sinh phí.

**Sai lầm phổ biến:** chạy `shutdown`, `halt` hay `poweroff` bên trong OS **không kích hoạt Economical Mode**; phải dùng thao tác stop đúng qua **ECS console/API/CLI hoặc OOS** với stop mode phù hợp. Cũng không suy đoán stop vào Economical Mode chỉ từ API response thành công: với instance không đủ điều kiện, hệ thống có thể đưa vào Standard Mode mà không báo lỗi tương ứng; kiểm tra trạng thái/mode sau khi dừng và billing thực tế.

### 5.2. Tạo lịch trong OOS

Một quy trình an toàn theo tài liệu **CloudOps Orchestration Service – Scheduled startup/shutdown**:

1. **Gắn tags cho ECS độc lập** đã được owner duyệt, ví dụ `environment=dev`, `auto_schedule=true`, `owner=platform-lab`. Nếu dùng tag selection, phải bảo vệ quyền sửa tag để người không có quyền không thể đưa instance production vào phạm vi.
2. Vào **OOS → Common O&M Tasks → Scheduled startup/shutdown → Create**.
3. Nhập **Task Name**, chọn **Execution Cycle**, **Task Type** (`Startup Before Stop` hoặc `Stop Before Startup` tùy chu kỳ), **Time Zone**, **Shutdown time**, **Startup time** và thời gian kết thúc.
4. Chọn **Resource Type = ECS**, chọn instance theo tag hoặc danh sách đã kiểm tra, đúng region. Với nhiều region, xem **Quick Setup → scheduled startup/shutdown**.
5. Chọn **Stop Mode = Economical Mode** nếu instance đủ điều kiện và môi trường chấp nhận rủi ro restart; nếu không, dùng Standard Mode nhưng **không báo cáo tiết kiệm compute như Economical Mode**.
6. Trong **Advanced Options** chọn rate control/concurrency hoặc batch control, error threshold phù hợp để không stop/start hàng loạt gây storm.
7. Lưu task, xem **Execution Time Preview**, **Pending Executions** và **Historical Executions**; chạy thử một máy lab trước khi mở rộng.
8. Sau mỗi lần stop/start, kiểm tra trạng thái instance, stop mode, ứng dụng và bill để biết tác vụ đã đạt mục tiêu.

**Lưu ý:** OOS cung cấp template và tính năng lặp theo lịch; không tự bảo đảm services trong OS start lại thành công. Cấu hình `systemd`/container runtime/Java service và startup dependencies phải bảo đảm máy mới có thể boot vào trạng thái phục vụ mà không cần thao tác thủ công.

### 5.3. Ví dụ CLI để hiểu stop mode (không chạy trên production)

Dưới đây là lệnh **minh họa API** được tài liệu ECS mô tả. Chỉ sử dụng trên instance lab do bạn sở hữu và khi đã hiểu tác động:

~~~bash
# Thay region và instance ID lab; lệnh Stop thực sự gây gián đoạn.
aliyun ecs StopInstance \
  --RegionId cn-hangzhou \
  --InstanceId i-example-lab-instance \
  --StoppedMode StopCharging \
  --ForceStop false \
  --DryRun false
~~~

- `StoppedMode=StopCharging` yêu cầu Economical Mode, còn `KeepCharging` là Standard Mode.
- `ForceStop=false` cho phép dừng bình thường; không dùng force stop như lựa chọn mặc định vì có thể làm mất dữ liệu chưa flush.
- API `StopInstance` hoạt động **bất đồng bộ**: `Stopping` chưa phải `Stopped`. Truy vấn `DescribeInstances` hoặc `DescribeInstanceStatus` để xác nhận.
- Mục tiêu tối ưu chi phí chỉ đạt khi đúng **Economical Mode**, không phải chỉ thấy chữ `Stopped`. Sau start, kiểm tra inventory, địa chỉ IP, health check và connection tới phụ thuộc.

### 5.4. Rủi ro khi khởi động trở lại

| Rủi ro | Cách phát hiện | Hành động phòng ngừa |
|---|---|---|
| Không có capacity cho instance type/AZ | `OperationDenied.NoStock` hoặc trạng thái start không đạt. | Prewarm sớm hơn, cân nhắc instance type/AZ thay thế theo change review. |
| Public IP thay đổi | Health check/DNS/client còn trỏ IP cũ. | Dùng EIP hoặc ALB/DNS abstraction thích hợp; tính phí còn lại. |
| Service không tự chạy | ECS `Running` nhưng API health fail. | `systemd` restart policy, cloud-init, kiểm tra secret/config và readiness. |
| Disk đầy hoặc filesystem cần kiểm tra | Boot/service fail sau shutdown hoặc patch. | Theo dõi CloudMonitor/log, kiểm tra storage và backup trước khi thay đổi. |
| CI/CD hoặc test cần môi trường vào buổi tối | Người dùng báo test bị cắt. | Có override có TTL và request flow; không tắt nhầm job. |
| Environment chứa state duy nhất trên máy | Bị gián đoạn/mất dữ liệu do xử lý không đúng. | Backup, externalize state và chọn Standard Mode/không dừng khi bắt buộc. |

**Phân biệt rõ:** một **standalone ECS được stop trong Economical Mode** giữ system/data cloud disks và private IP theo điều kiện, còn **instance bị scale-in/release bởi ESS** có lifecycle khác và có thể mất đĩa. Không dùng hai từ “stop” và “scale-in” thay cho nhau trong runbook.

## 6. ACK và các dịch vụ phụ thuộc: scale application khác scale node

Một kiến trúc **ACK** có ít nhất hai tầng đàn hồi:

1. **Workload/pod scaling:** số replica Deployment hoặc HPA thay đổi theo CPU, traffic hoặc custom metrics.
2. **Node scaling:** số ECS nodes tăng/giảm trong node pool khi pod scheduling demand và chính sách cluster cho phép.

Muốn tiết kiệm ngoài giờ, phải kiểm soát **cả hai**. Nếu HPA giữ 10 pods ngoài giờ, node autoscaler có thể tiếp tục giữ hoặc tạo nodes. Nếu node pool ép về 0 trong khi Deployment vẫn yêu cầu 10 pods, tất cả pods có thể rơi vào `Pending` và cluster autoscaler sẽ thử cấp node trở lại.

### 6.1. Trình tự scale-down an toàn ở môi trường dev/test ACK

1. Chụp trạng thái: namespace, Deployments, ReplicaSets, HPA, node pools, `PodDisruptionBudget`, pending jobs, storage/PVC và services.
2. Đợi CI/CD, migration, integration tests, queue consumers hoàn tất theo deadline; yêu cầu owner `keep-alive` nếu cần.
3. Dừng nhận công việc mới hoặc bật maintenance mode, graceful shutdown để không hủy transaction đang chạy; xác minh drain và backup.
4. Điều chỉnh **desired replicas/HPA minReplicas** của **workload đã được duyệt** về mức thấp hoặc 0. Thao tác tay vào `Deployment.spec.replicas` sẽ có thể bị HPA/GitOps ghi đè; phải phối hợp controller và trạng thái declarative.
5. Để ACK node autoscaling giảm nodes hoặc thay đổi policy/node pool đúng theo khả năng hỗ trợ; **không dùng OOS dừng trực tiếp ECS node**.
6. Kiểm tra `Pending` pods, node lifecycle, load balancer health và trạng thái resource group. Đừng xóa nodes có local data/`hostPath` hoặc stateful workload khi chưa xử lý dữ liệu.
7. Ngoài giờ, theo dõi phát sinh nodes mới, ECS instance-hours, logs và lỗi báo động do scale-down chủ ý.

Theo tài liệu **ACK node pool** (2026), khi node pool scale-in, hệ thống có thể **release ECS node và các disks gắn theo lifecycle của node**; dữ liệu trên local disks có thể bị mất vĩnh viễn. Đây là lý do bảo vệ dữ liệu qua PVC/storage backend có quy trình phù hợp, không lưu state nghiệp vụ duy nhất vào `hostPath`.

### 6.2. Trình tự khởi động sáng hôm sau

1. Đảm bảo nguồn dữ liệu RDS/Redis/OSS được dùng và connection/network sẵn sàng; nếu có lịch riêng, bật dependency trước.
2. Khôi phục policy/node pool capacity phù hợp, chờ ECS nodes join cluster và `Ready`.
3. Đưa HPA/replica target về mức business hours; kiểm tra image pull, secrets, config, DNS và readiness.
4. Chờ rollout đạt `Available`, smoke test API qua ALB và thử một transaction giả lập an toàn.
5. Mở lại traffic/test runners, xác nhận metrics/alerts có dữ liệu mới; nếu không đạt deadline bắt đầu làm việc, gửi cảnh báo cho on-call.

### 6.3. Những thành phần không được tự coi là “tắt được”

| Thành phần | Cẩn trọng |
|---|---|
| ACK control plane / managed components | Không dừng như ECS member tùy tiện; phí cluster/quản lý có thể tồn tại. |
| CoreDNS, CNI, monitoring, ingress controller | Thường cần cho chính việc boot và vận hành cluster; không giảm về 0 nếu làm mất chức năng cần thiết. |
| Persistent Volume / NAS / OSS | Có lifecycle, phí và quyền riêng; không xóa dữ liệu để bớt node. |
| RDS/Redis | Dừng có thể làm lỗi các service còn chạy, backup và test; cần thứ tự, policy theo engine. |
| ALB/NAT/EIP | Có thể phát sinh phí dù nodes không còn; thay đổi cần IaC/review. |
| HPA, GitOps/ArgoCD, KEDA (nếu dùng) | Các controller có thể tự đưa replica lên lại nếu desired state không đổi. |
| CronJobs, scheduled tests và MQ consumers | Có thể đánh thức workload ngoài giờ; cần lịch hoặc pause độc lập. |

Mục tiêu giảm chi phí không phải “càng ít pod càng tốt”, mà là **số lượng tài nguyên vừa đủ và đúng thời điểm, không mất khả năng khôi phục**.

## 7. Dừng cơ sở dữ liệu và xử lý phụ thuộc đúng thứ tự

OOS có tài liệu về scheduled startup/shutdown cho **ECS và ApsaraDB RDS**. Điều đó **không đồng nghĩa mọi RDS edition/engine/billing mode đều có thể dừng** hoặc việc dừng sẽ loại bỏ toàn bộ chi phí. Phải kiểm tra tính năng start/stop và billing của **instance cụ thể** trước khi đưa vào lịch.

Ví dụ một môi trường dev/test:

~~~mermaid
flowchart TD
  subgraph Down["Shutdown ngoài giờ"]
    A[Dừng nhận test/job mới] --> B[Đợi và drain request]
    B --> C[Flush dữ liệu, xác minh backup]
    C --> D[Scale down app/consumer]
    D --> E[Stop ECS và các tài nguyên đủ điều kiện]
    E --> F[Cuối cùng mới dừng DB nếu được hỗ trợ]
  end
  subgraph Up["Start trước giờ làm việc"]
    G[Khởi động DB/cache/dependency]
    G --> H[Chờ health và schema]
    H --> I[Start ECS hoặc scale nodes]
    I --> J[Đợi app readiness + smoke test]
    J --> K[Mở CI/CD và traffic]
  end
~~~

Với các dịch vụ **stateful** (RDS, dữ liệu trong ECS), cần đảm bảo backup/snapshot phù hợp RPO, kết nối không còn transaction đang thực thi và không có tác vụ định kỳ chạy sau shutdown. Với OSS và serverless/event processing, không có thao tác stop tương đương; có thể cần tạm dừng producers/consumers hoặc xử lý event backlog vào giờ hoạt động kế tiếp.

**Cảnh báo về dữ liệu:** nếu producer ngoài giờ vẫn ghi message vào RocketMQ nhưng consumer bị scale về 0, backlog và độ trễ fulfillment tăng. Nếu SLA yêu cầu xử lý trong 15 phút, môi trường đó **không thể** đơn giản tắt consumer suốt 14 giờ. Cần giữ một worker nền, dùng Function Compute/event-driven processing phù hợp hoặc thay yêu cầu SLA qua quyết định kinh doanh.

### 7.1. Vì sao cần lịch dạng orchestration thay vì hai đồng hồ độc lập?

Nếu “DB stop 18:00” và “application stop 18:20”, application sẽ lỗi database liên tục trong 20 phút, gây alert và retry storm. Ngược lại, nếu “app start 08:40” và “DB start 09:00”, app có thể không ready đúng giờ.

Dùng **runbook nhiều bước có kiểm tra hậu điều kiện**: dừng workload trước dependency, khởi động dependency trước workload, chờ health ở mỗi bước và có timeout/fallback. Nếu thực tế dùng hai scheduled tasks riêng, phải đặt đủ khoảng đệm, theo dõi trạng thái và bảo đảm không bị xung đột vào ngày nghỉ hoặc khi OOS job trễ.

### 7.2. Ngoại lệ hợp lệ

| Ngoại lệ | Phương án |
|---|---|
| QA chạy automation qua đêm | Override `keep_alive_until` có owner, lý do, thời hạn. |
| Demo khách hàng sáng sớm | Prewarm sớm hơn, chạy synthetic check trước demo. |
| Migration hoặc backup trước ngày nghỉ | Chặn scale-in tới khi job complete và được phê duyệt. |
| Incident production cần staging để debug | On-call có quyền tạm giữ staging, không phá lịch lâu dài. |
| Test ở nhiều múi giờ | Lịch theo team/workload, không hardcode 18:00 Việt Nam. |
| Resource không có backup hoặc dữ liệu không thể dựng lại | Không đặt lịch tắt cho tới khi đạt điều kiện dữ liệu. |

## 8. Bảo mật và guardrails cho tự động hóa tắt/bật

Một lịch dừng máy là **automation có tác động thực**. Nếu policy hoặc tag bị thay nhầm, nó có thể làm ngừng môi trường production, tạo lỗi lan truyền hoặc mất dữ liệu. Vì vậy, cost optimization phải được quản trị như một quy trình change management.

### 8.1. Tagging và tiêu chí chọn tài nguyên

Ví dụ chuẩn tag của tổ chức:

~~~yaml
# CHÍNH SÁCH THIẾT KẾ; không phải file cấu hình OOS/ESS hợp lệ.
resource_classification:
  required_tags:
    environment: [dev, test, staging, production]
    owner: "team-identifier"
    cost_center: "FINOPS-CODE"
    managed_by: [ess, oos, ack, terraform]
  opt_in_schedule:
    auto_schedule: "true"
    schedule_profile: "vn-office-hours"
  protected_tags:
    business_critical: "true"
    data_persistence: "stateful"
    skip_auto_stop: "true"
    keep_alive_until: "timestamp-with-timezone"
  exclusion:
    - "environment == production"
    - "business_critical == true"
    - "skip_auto_stop == true"
    - "owner is missing"
    - "resource is in active incident / maintenance"
~~~

Đây chỉ là **ý tưởng chính sách**, không phải YAML mà cloud console tự thực thi. Cần triển khai bộ kiểm tra riêng, IAM permissions và test trên account lab. Tag `environment=dev` **một mình không đủ** để cho phép dừng máy; nên dùng **explicit opt-in** `auto_schedule=true`, resource allowlist hoặc policy được chủ sở hữu duyệt.

Những vấn đề cần kiểm soát:

- **Tag spoofing:** một principal có quyền sửa tag không được tự đưa instance quan trọng vào phạm vi OOS scheduler mà không qua approval.
- **Chuyển môi trường:** nếu một ECS từ `dev` được dùng tạm cho sự cố production, scheduler phải biết trạng thái bảo vệ mới trước giờ tắt.
- **Tài nguyên mới:** auto-created ECS hoặc ACK nodes có thể chưa mang tag đúng; dùng tagging ở nguồn IaC/scaling template và phát hiện drift.
- **Không có owner:** nên mặc định **không tự động tắt** cho tới khi phân loại, thay vì tự suy đoán “chắc là máy bỏ quên”.
- **Override TTL:** ngoại lệ ngoài giờ phải tự hết hạn và lưu lý do/người cấp, tránh môi trường bị giữ chạy vô thời hạn.

### 8.2. RAM least privilege và audit

Tách role theo nhiệm vụ:

| Role | Quyền cần xem xét | Không nên có |
|---|---|---|
| `schedule-admin` | Tạo/sửa/bật/tắt OOS hoặc ESS scheduled tasks cho tài nguyên được duyệt. | Quyền quản trị toàn tài khoản không liên quan. |
| `schedule-execution-role` | Start/Stop ECS mục tiêu hoặc chỉnh nhóm ESS theo đúng action/resource được hỗ trợ. | `AdministratorAccess` hoặc quyền xóa RDS/OSS tùy tiện. |
| `schedule-auditor` | Xem task, execution history, scaling activities và billing. | Quyền stop/scale hoặc sửa IAM. |
| `emergency-override` | Giữ môi trường chạy có thời hạn theo quy trình on-call. | Quyền vĩnh viễn, không có audit hoặc cấp cho CI runner mặc định. |

- Dùng **RAM roles/STS** và service-linked roles theo cơ chế được OOS/ESS hỗ trợ, không nhúng AccessKey Secret vào CronJob hoặc shell script.
- Giới hạn quyền **theo account, region, resource IDs/tags và API action khi khả dụng**; từng dịch vụ/action có thể có giới hạn hỗ trợ resource-level permissions.
- Tách tài khoản production và dev/test bằng Resource Directory khi thích hợp, tối thiểu xác định ranh giới quyền tắt/bật.
- Bật **ActionTrail** và log OOS/ESS để thấy ai sửa lịch, ai chạy task, resource nào bị dừng/start, lỗi và request IDs.
- Đặt cảnh báo cho `StopInstance` hoặc thay scaling group **ngoài khung giờ được duyệt**, đồng thời cảnh báo khi có người xóa/suspend scheduled task mà không có change request.

**Quy tắc phê duyệt:** scale-down lớn, OOS stop hàng loạt, xóa ECS hoặc giảm RDS/ACK đều phải có cơ chế rollback và owner, nhất là trong môi trường staging dùng để chứng thực release.

### 8.3. Logic kiểm tra trước hành động

~~~mermaid
flowchart TD
  A[Lịch kích hoạt] --> B[Đọc account, region, tags, owner, active jobs]
  B --> C{Tài nguyên thuộc scope được duyệt?}
  C -->|Không| D[Skip + cảnh báo phân loại]
  C -->|Có| E{Incident, override hoặc test đang chạy?}
  E -->|Có| F[Giữ hoạt động, log reason + TTL]
  E -->|Không| G{Có dữ liệu stateful hoặc resource được managed bởi controller khác?}
  G -->|Có| H[Chuyển sang runbook/controller đúng loại]
  G -->|Không| I[Drain + stop/scale theo API đúng]
  H --> J[Kiểm tra hậu điều kiện]
  I --> J
  J --> K{Trạng thái và chi phí phù hợp?}
  K -->|Có| L[Ghi nhận kết quả + metric]
  K -->|Không| M[Escalate / rollback an toàn]
~~~

Trong thiết kế thực tế, nguồn `active_jobs` không nên chỉ dựa trên một flag dễ bị race condition. Cần có lease hoặc trạng thái job đáng tin, thời gian grace period và cơ chế chặn job mới trước khi drain. Nếu chỉ “kiểm tra chưa có job” rồi dừng ngay, một job có thể bắt đầu giữa hai bước. Khi có đồng thời nhiều schedulers, sử dụng lock hoặc cơ chế orchestration thống nhất.

## 9. Tính toán mức tiết kiệm: compute-hours chưa phải hóa đơn

### 9.1. Mô hình chi phí cơ bản

Xét một nhóm `dev` gồm **3 ECS pay-as-you-go** cùng cấu hình. Để đơn giản, giả định mức phí compute **0,25 USD/instance-giờ** và tổng phí cloud disks còn tồn tại là **0,03 USD/instance-giờ**. Hai đơn giá **chỉ dùng cho bài toán giả lập**, **không phải bảng giá Alibaba Cloud**.

Có 168 giờ trong một tuần. Nếu các máy chạy 24/7:

\[
H_{\mathrm{baseline}} = 3 \times 168 = 504\ \text{instance-hours/tuần}
\]

Giả sử chính sách cần 10 giờ/ngày (đã gồm warm-up + drain) trong 5 ngày làm việc:

\[
H_{\mathrm{scheduled}} = 3 \times 10 \times 5 = 150\ \text{instance-hours/tuần}
\]

Số instance-hours tránh được:

\[
H_{\mathrm{saved}} = 504 - 150 = 354
\]

\[
\text{Compute Saving Rate} = \frac{354}{504}\times100\%
\approx 70{,}24\%
\]

Tiền compute trong ví dụ:

- **Trước lịch:** \(504 \times 0{,}25 = 126{,}00\) USD/tuần.
- **Sau lịch:** \(150 \times 0{,}25 = 37{,}50\) USD/tuần.
- **Tiết kiệm compute giả định:** **88,50 USD/tuần**.

Nếu cloud disks vẫn được giữ trong cả tuần ở mức giả định 0,03 USD/instance-giờ:

\[
C_{\mathrm{disk}} = 3 \times 168 \times 0{,}03 = 15{,}12\ \mathrm{USD/tuần}
\]

| Khoản | Chạy 24/7 | Có lịch |
|---|---:|---:|
| Compute | 126,00 USD | 37,50 USD |
| Cloud disks vẫn được giữ | 15,12 USD | 15,12 USD |
| **Tổng hai khoản giả định** | **141,12 USD** | **52,62 USD** |
| **Chênh lệch** | | **88,50 USD (~62,7%)** |

Ví dụ này chưa bao gồm ALB, EIP, snapshots, NAT, OSS, RDS, SLS, backup, data transfer, bản quyền, thuế, discounts và các khoản commitment. **Không được báo cáo “giảm 70,24% tổng hóa đơn”** dựa trên tiết kiệm compute 70,24%.

Đối với OOS dừng ECS Economical Mode, giả sử cấu hình và tiêu chí đủ điều kiện, **compute billing** có thể giảm theo giờ dừng nhưng **disks/EIP** tiếp tục có phí. Nếu là Standard Mode hoặc subscription, con số tiết kiệm compute ở trên **không áp dụng**. Với ESS scale-in/release, storage có thể cũng thay đổi chi phí nhưng phải xem lifecycle và bảo toàn dữ liệu, không được so sánh như các instance giữ disk vĩnh viễn.

### 9.2. Sửa công thức theo chi phí thực tế

Khi có billing data, xét:

\[
C_{\mathrm{before}} =
C_{\mathrm{compute}}+C_{\mathrm{storage}}+
C_{\mathrm{network}}+C_{\mathrm{platform}}+
C_{\mathrm{other}}
\]

\[
\text{Net Savings} =
C_{\mathrm{before}} -
C_{\mathrm{after}} -
C_{\mathrm{extra\ automation/restore}}
\]

Trong đó khoản `extra automation/restore` có thể gồm chi phí OOS task, snapshot, extra logs, network/data transfer, các tài nguyên prewarm/restore, và chi phí nhân sự kiểm tra. Không tự mặc định OOS task có mức phí cố định: đối chiếu biểu phí loại tính năng và account/region đang dùng.

**Tránh hai phép so sánh sai:**

1. So tuần ít traffic có lịch với tuần cao điểm không lịch, rồi gán toàn bộ chênh lệch cho scheduler. Nên so cùng loại tuần/traffic và baseline điều chỉnh theo seasonality.
2. Chỉ xem số ECS `Stopped` trong console mà không xem **billing item/savings actual**; Standard Mode vẫn có thể tính compute.

### 9.3. KPI đề xuất

| Chỉ số | Mục đích | Cách kiểm tra |
|---|---|---|
| `scheduled_resource_hours` | Số giờ thực sự cần tài nguyên. | Từ lịch đã duyệt và workload activity. |
| `actual_running_instance_hours` | Compute-hours thực tế. | Resource state history + billing usage; tính theo loại instance. |
| `overnight_running_hours` | Giờ tài nguyên chạy ngoài thời gian cho phép. | Alert theo tag/account/region và OOS/ESS execution history. |
| `scheduled_task_success_rate` | Tác vụ start/stop có thực thi không. | OOS execution status hoặc ESS scaling activities. |
| `economical_mode_coverage` | Bao nhiêu ECS dừng đúng mode. | DescribeInstances/console và hóa đơn. |
| `morning_readiness_slo` | Môi trường Ready đúng giờ hay không. | Synthetic API/ACK readiness/ALB health trước 09:00. |
| `auto_scaling_relaunches` | Scale-to-zero có bị controller bật lại không. | ESS events, instance count ngoài giờ. |
| `cost_per_environment` | Mức chi phí dev/test/prod theo ownership. | Expenses and Costs + cost center tags. |
| `cost_per_test_run` | Chi phí cho một lần CI/integration/performance test. | Billing, runner duration, số resources và job ID. |
| `manual_override_hours` | Giờ môi trường giữ chạy theo ngoại lệ. | Override records có TTL và owner. |

Các tên metric là **schema đo lường đề xuất**, không phải metric sẵn có trong mọi sản phẩm. Dùng một dashboard thể hiện **trước/sau** theo giờ địa phương: desired vs actual instances, scale activity, state/mode của ECS, OOS job status, ALB health và chi phí có độ trễ.

## 10. Quan sát và cảnh báo khi scheduler không đạt mục tiêu

Một giải pháp cost-aware cần hai loại alert đối xứng:

- **Availability alert:** môi trường chưa khởi động hoặc chưa Ready **trước giờ cần phục vụ**.
- **Waste alert:** môi trường vẫn hoạt động **ngoài giờ** mà không có ngoại lệ hợp lệ.

| Cảnh báo | Dấu hiệu | Hành động |
|---|---|---|
| Sáng không khởi động được | Scheduled task failed, ECS `Stopped`, ACK nodes không `Ready`. | Kiểm tra task history, quota, inventory, OOS/ESS role và dependent services. |
| APP chưa sẵn sàng sau start | ECS `Running` nhưng ALB unhealthy, synthetic fail. | Xem startup logs, systemd, container, RDS/Redis/secret/DNS. |
| Không scale-down cuối ngày | Expected/actual còn cao, OOS failed hoặc workload đang bận. | Xác minh override/job; giảm an toàn, không tắt ép nếu có giao dịch. |
| Controller tạo instance lại ngoài giờ | ESS scaling activities sau scheduled scale-in. | Kiểm tra metric/event-triggered tasks, Min/Max/Expected và ACK/HPA/GitOps. |
| Dừng không tiết kiệm compute | ECS `Stopped` nhưng bill compute không giảm. | Kiểm tra Standard vs Economical Mode, subscription và billing latency. |
| RAM/OOS mất quyền | AccessDenied, không execute được task. | Kiểm tra role/trust/policy, credential và ActionTrail; không cấp Admin rộng. |
| Dừng máy có dữ liệu mất | Job hoặc application data bị thiếu sau scale-in. | Kích hoạt backup/restore runbook và incident review; không scale tiếp. |
| Cost không giảm so với dự báo | ALB/EIP/NAT/RDS/SLS/storage còn phí; resources mới. | Phân tích bill theo dịch vụ/region/tag, update mô hình. |

CloudMonitor, ARMS, SLS và **Expenses and Costs** có thể bổ sung nhau. Khi ECS đã chủ đích stopped, thiếu metric CPU không nhất thiết là outage; rule phải nhận biết **đúng thời gian được phép dừng**. Ngược lại, mất metric ở một ECS đáng lẽ phải chạy lúc 09:00 là tín hiệu cần điều tra.

### 10.1. Phân biệt trạng thái task và trạng thái nghiệp vụ

Một OOS execution báo `Success` có thể chỉ chứng minh API StopInstance/StartInstance được gọi đúng, không bảo đảm:

- ECS đã đạt `Stopped` **đúng stop mode**.
- RDS hoặc dependency đã hoàn tất startup.
- Spring Boot đã hoàn thành migration/config và readiness.
- ALB health và synthetic API đã tốt.
- Chi phí theo hóa đơn đã giảm đúng như mô hình.

Vì vậy cần **postcondition checks** sau automation: thực thể trạng thái đích, readiness/synthetic và cost trend. Nếu một postcondition thất bại, không đánh dấu lịch hoàn thành hoàn toàn và cần có owner xử lý.

### 10.2. Chi phí tăng do startup storm

Một môi trường có 30 ECS và hàng trăm pod đều khởi động đúng 08:40 có thể gây:

- ECS API throttling hoặc thiếu inventory trong AZ.
- Docker image pull burst làm network/registry quá tải.
- Spring Boot/JVM warm-up và connection pools dồn vào RDS.
- Startup scripts chạy migration/test cùng lúc.
- ALB backend health trễ, gây 502/503 khi người dùng vừa vào.

**Biện pháp:** giới hạn OOS task concurrency, prewarm theo batch, jitter cho startup, connection pool limits và autoscaling quota; chờ health trước khi mở traffic. Cần cân đối thêm 10–20 phút prewarm với chi phí tiết kiệm và độ tin cậy thực tế.

## 11. Runbook khi lịch tắt/bật gây sự cố

### 11.1. Sáng thứ Hai: môi trường dev không lên đúng giờ

**Trigger:** đã qua thời điểm readiness đã cam kết nhưng synthetic API fail, ECS không đủ số lượng hoặc ACK pods Pending. **Owner:** platform/on-call và service owner.

1. **Xác định scope:** account, region, scaling group, OOS execution ID, scheduled task, override flag và số instance mong đợi.
2. **Kiểm tra lịch:** recurrence/UTC/timezone, ngày nghỉ, ngày đầu tiên thực thi, task enabled/disabled, execution history và lỗi IAM.
3. **Kiểm tra capacity:** group Min/Max/Expected, scaling activities, ECS inventory/quota, instance type, vSwitch/AZ, SG, EIP và launch template.
4. **Kiểm tra dependencies:** RDS/Redis chưa Ready? Node ACK Ready nhưng pod CrashLoopBackOff? Secrets, image registry, ALB health hoặc DNS lỗi?
5. **Phục hồi:** nếu thiếu capacity do OOS Economical Mode, xem khả năng start lại; nếu inventory không có, dùng phương án instance type/zone được duyệt. Nếu scheduled group không đạt target, điều chỉnh qua **controller ESS**, không tạo instance rời ngoài state một cách tùy tiện.
6. **Đánh giá tác động:** nếu môi trường đang chặn release quan trọng, escalate và ghi mốc downtime, không che alert “startup failed”.
7. **Xác minh:** đủ ECS/ACK replicas, service health tốt, synthetic API và một bài test nghiệp vụ an toàn thành công; ghi actual readiness time.

**Không nên:** liên tục `StartInstance` khi gặp `OperationDenied.NoStock`, force restart RDS chưa rõ trạng thái hoặc tạo ECS mới bằng tài khoản cá nhân rồi bỏ quên chi phí.

### 11.2. Sau giờ làm: ECS vẫn chạy dù scheduler đã thực hiện

**Trigger:** cảnh báo `overnight_running_hours` tăng, hóa đơn không giảm hoặc task báo `Success` nhưng ECS vẫn `Running`.

1. Đối chiếu đúng account/region/tag và instance ownership; có thể instance mới không khớp bộ lọc task.
2. Xem **ESS actual vs expected/min**, metric-based scaling rule và lịch có chạy trùng không; xác định liệu HPA/ACK có tạo workload mới.
3. Với ECS độc lập, xem OOS execution history, chế độ dừng, return error và instance system event; task timeout không chứng minh lệnh stop đã thất bại.
4. Nếu môi trường đang có test/CI job hoặc override hợp lệ, ghi nhận **reason** và thời hạn. Không ép tắt vì thấy CPU thấp.
5. Nếu thực sự không có tác vụ, chọn thao tác giảm capacity qua đúng controller, có drain và verification.
6. Đối chiếu billing theo giờ/dịch vụ vào ngày sau vì hóa đơn có thể có độ trễ; không suy diễn từ snapshot console.

### 11.3. Scheduled scale-in làm mất dữ liệu hoặc ngắt giao dịch

Đây là **incident về độ tin cậy**, không phải chỉ là lỗi tối ưu chi phí.

1. Dừng ngay automation giảm capacity đối với những resource tương tự, xác định nguồn dữ liệu đã bị ảnh hưởng.
2. Bảo toàn log và bằng chứng: ESS scaling activities, resource IDs, job trace, OOS execution, CI/CD, retention/backup.
3. Kiểm tra backups/snapshots/OSS/RDS và khả năng restore, không chạy tiếp task có thể xóa instance/stateful disks.
4. Phối hợp application owner/DBA/IC chọn recovery point, rollback hoặc bù giao dịch. Không cố khôi phục bằng cách tạo lại instance trùng tên và giả định dữ liệu cũ còn đó.
5. Chỉ bật lại schedule sau khi có test chứng minh app state đã externalize, drain hoàn tất và scale-in không làm hỏng dữ liệu.

### 11.4. Tạm giữ môi trường cho sự cố hoặc demo

Cần **override theo thời gian**:

~~~yaml
# Mẫu record quản trị, không phải cú pháp thực thi trực tiếp của OOS.
environment: staging
resource_owner: platform-team
override:
  active: true
  reason: "Emergency regression verification"
  approved_by: "incident-commander"
  keep_alive_until: "2026-12-01T03:00:00Z"
  incident_or_change_id: "INC-LAB-123"
  allowed_cap: 5
  budget_limit_usd: 25
  notify_on_expiry: true
~~~

Trước khi hết TTL, hệ thống cần thông báo owner; sau TTL, quay lại **desired schedule** nếu không còn công việc, nhưng vẫn chạy preflight/drain. Đừng tự động xóa hoặc tắt ngay một ứng dụng còn active transaction chỉ vì thời hạn override vừa hết.

## 12. Thiết kế theo IaC: lịch là một phần của desired state

Không nên lập lịch OOS trên console rồi để IaC không biết gì, hoặc cấu hình scheduler bằng cron riêng mà ESS vẫn có scheduled tasks khác. Một thiết kế có thể kiểm toán gồm:

- **Source of truth:** cấu hình cho mỗi environment (owner, time zone, working days, baseline, peak max, exclusions, budget).
- **Controller ownership:** ESS scheduled task cho scaling group; OOS scheduled start/stop cho standalone ECS; ACK node/workload controllers cho Kubernetes.
- **Plan/approval:** mọi thay đổi Min/Max, OOS target filter, stop mode hoặc recurring schedule phải có review và kiểm thử.
- **Drift detection:** so sánh cấu hình lịch hiện hành với IaC, phát hiện người sửa ngoài quy trình.
- **Reconciliation:** khi task bị chạy lại hoặc CI job retry, không tạo lịch trùng; cập nhật đúng scheduled task theo ID.
- **State/history:** lưu schedule ID, task execution, resource IDs, tag filters, version, người phê duyệt, kết quả hậu kiểm.
- **Cost verification:** thời gian/số lượng ECS thực tế, instance families, billing details, leftover services và cost center.

Ví dụ **hợp đồng cấu hình logic** mà một pipeline hoặc policy service có thể đọc để tạo tài nguyên qua SDK/ROS/Terraform phù hợp:

~~~yaml
apiVersion: finops.platform.example/v1
kind: EnvironmentSchedule
metadata:
  name: shop-dev-office-hours
spec:
  account: "lab-nonprod"
  region: "ap-southeast-1"
  timeZone: "Asia/Ho_Chi_Minh"
  recurrence:
    days: ["MON", "TUE", "WED", "THU", "FRI"]
    prewarmAt: "08:40"
    drainAt: "18:00"
    stopAt: "18:20"
  targets:
    essScalingGroups:
      - logicalName: "shop-dev-workers"
        officeHours:
          min: 2
          expected: 2
          max: 5
        offHours:
          min: 0
          expected: 0
          max: 2
        guardEventTriggeredScaling: true
    standaloneEcs:
      tagSelector:
        environment: "dev"
        auto_schedule: "true"
      stopMode: "Economical"
  guardrails:
    excludeProduction: true
    requireOwner: true
    requireApprovedBackup: true
    maxOverrideHours: 24
    requireDryRunPreview: true
    requireMorningSmokeTest: true
~~~

**Không triển khai nguyên YAML trên như manifest Kubernetes, Terraform resource hay OOS template**: đây là **schema thiết kế nội bộ**, chưa có controller nào tự thực thi. Trong production phải chuyển thành các API/DSL tương ứng, có type/validation và xử lý timezone/cron theo đúng dịch vụ.

### 12.1. Tại sao cần preflight khi apply?

Một kế hoạch cần từ chối cấu hình:

- Có `environment=production` nhưng `offHours.expected=0` mà chưa được exception/hồ sơ SLO phê duyệt.
- Có mục tiêu OOS trỏ vào ECS thuộc ESS group hoặc ACK node pool.
- Yêu cầu Economical Mode cho subscription hoặc instance family không đủ điều kiện.
- Có `min > expected`, `expected > max` hoặc min/max không được API nhóm hiện tại hỗ trợ.
- Lịch tắt bắt đầu trước khi CI/CD/test job kết thúc hoặc trước khi job có khả năng checkpoint.
- Có IAM role thiếu quyền, stop mode không xác định, target selection quá rộng hoặc thay nhiều regions ngoài scope.
- Thiếu budget cap, owner, rollback path, recovery test hoặc cảnh báo morning readiness.

**Guardrails chỉ có tác dụng khi được thực thi** tại pipeline hoặc controller. Một comment trong YAML không ngăn được thao tác phá hủy ngoài production.

## 13. Bài thực hành: tiết kiệm chi phí cho môi trường dev/test

**Bối cảnh:** nhóm phát triển hệ thống đặt hàng `shop-dev` có một nhóm ESS gồm tối đa 4 ECS stateless để chạy integration tests, một ECS dev độc lập và một RDS test được dùng trong giờ làm việc. Mục tiêu làm việc **09:00–18:00 thứ Hai–thứ Sáu, Asia/Ho_Chi_Minh**, với readiness trước 09:00. Dùng **sandbox/lab account và dữ liệu giả**, không tự ý tắt production.

### 13.1. Nhiệm vụ theo bước

1. **Inventory:** liệt kê account, region, ESS groups, ECS standalone, ACK nodes (nếu có), RDS, OSS, EIP, ALB, disks, backup, môi trường và cost center. Đánh dấu resource nào **có controller quản lý** và resource nào có dữ liệu stateful.
2. **Phân loại:** chọn ESS scheduled scaling cho group, OOS cho ECS độc lập. Với RDS, đánh giá engine/billing trước khi quyết định có dừng hay không; OSS/backup giữ theo retention.
3. **Thiết kế lịch:** lập bảng local time, UTC, recurrence Mon–Fri, ngày nghỉ, prewarm/drain và override. Tạo preview của 2 kỳ kế tiếp để kiểm tra thứ/ngày.
4. **Đặt group capacity:** xác định Min/Expected/Max trong/ngoài giờ, rule metric-based và phương án ngăn controller tự scale-out sau giờ làm.
5. **Cấu hình OOS:** chọn tag allowlist, stop mode, time zone, startup/shutdown time, rate control. Không dùng ECS thuộc ESS group làm target.
6. **Thực hành scale-out:** gọi chạy task trong lab theo quy trình được hỗ trợ hoặc dùng lịch test, chờ ECS/ACK Ready và synthetic request thành công.
7. **Thực hành scale-down:** kết thúc test, drain request, kiểm tra không còn job, xem ESS thu hẹp về capacity mục tiêu và ECS standalone thực sự dừng đúng mode.
8. **Fault injection an toàn:** mô phỏng OOS task failed, ESS group không có inventory, scheduled task bị disabled hoặc event task scale-out lại ngoài giờ; ghi cách cảnh báo và phục hồi.
9. **Đo chi phí:** dùng mô hình instance-hours và billing details để so sánh một tuần baseline với một tuần có lịch, tách compute/storage/network/platform.
10. **Báo cáo:** trình bày policy, kế hoạch rollback, độ sẵn sàng 09:00, số giờ tránh được và chi phí ròng. Đảm bảo dọn tài nguyên lab và không để lịch vượt thời hạn sử dụng.

### 13.2. Ma trận kiểm thử

| Kiểm thử | Điều kiện / lỗi giả lập | Hậu điều kiện bắt buộc |
|---|---|---|
| ESS prewarm | Scheduled task chạy 08:40. | Desired capacity đặt đúng và ứng dụng Ready trước 09:00. |
| Burst tải giờ làm | CPU/QPS tăng có kiểm soát. | Scale lên trong Max và không mất baseline Min. |
| Off-hour scale-in | Không có job active lúc 18:20. | Group về target theo policy, không bị event task mở lại vô ý. |
| Override ngoài giờ | Owner có test hợp lệ và TTL. | Môi trường giữ đủ capacity, có audit, quay về lịch chuẩn sau TTL. |
| OOS Economical Mode | ECS pay-as-you-go VPC đủ điều kiện. | `Stopped` đúng mode; compute item giảm theo billing sau độ trễ. |
| Standard Mode | ECS dừng nhưng stop mode không phải Economical. | Không báo cáo compute savings nếu phí còn tiếp tục. |
| Capacity shortage khi start | Mock response `NoStock`. | Alert và đường thay instance type/AZ được duyệt; không retry vô hạn. |
| State trên ACK node | Pod có `hostPath`/dữ liệu local. | Không scale-in cho tới khi dữ liệu được externalize/backup. |
| RDS chưa lên | DB start trễ hơn app. | App không được mở traffic sớm; chờ dependency + smoke test. |
| Scheduled task bị vô hiệu | Không có execution ngày kế. | Có alert và owner khôi phục; không âm thầm chạy 24/7. |
| Holiday/weekend | Ngày nghỉ hoặc thứ Bảy/Chủ nhật. | Lịch không tự bật nếu không có ngoại lệ/nhu cầu. |
| Sai timezone | Cron nhập 08:40 UTC thay vì 01:40 UTC. | Preview phát hiện lệch 7 giờ trước khi áp dụng. |
| Permission drift | OOS role bị thu hồi quyền. | Task báo AccessDenied, có escalation; không cấp FullAccess rộng. |
| Cost mismatch | ECS stopped nhưng bill compute không giảm. | Chẩn đoán stop mode/billing method/phí lưu trữ trước khi báo cáo. |

### 13.3. Tiêu chí đánh giá

- **An toàn:** không dừng production, không xóa dữ liệu, không chạm ECS do controller khác quản lý.
- **Đúng controller:** ESS và OOS không cùng điều khiển vòng đời một instance.
- **Đúng lịch:** UTC/local timezone được chuyển đúng, có prewarm/health, ngày làm việc/ngoại lệ hợp lý.
- **Tối ưu thực:** group giảm instance đúng policy, ECS standalone dừng Economical Mode khi đủ điều kiện; bill phân tách compute và phí còn lại.
- **Ổn định:** event-triggered tasks không phá baseline, môi trường sẵn sàng sáng hôm sau, giới hạn scale-out và startup storm.
- **Có kiểm chứng:** lưu OOS execution IDs, ESS scaling activities, before/after count, readiness/synthetic test và billing evidence.
- **Có vận hành:** runbook, alerts, RAM least privilege, tags, budget/override TTL và cleanup hoạt động.

## 14. Các sai lầm cần tránh

**“Stop ECS là hết phí.”** Sai với Standard Mode hoặc subscription; ngay cả Economical Mode vẫn có phí cloud disks, EIP và nhiều dịch vụ khác.

**“Chỉ đặt expected=0 lúc tối là được.”** Event-triggered rule có thể ghi đè expected hoặc tăng lại capacity. Phải quản lý cả min/max, rule ownership và actual state.

**“Có Autoscaling nên không cần lịch.”** Autoscaling theo metric không luôn biết rằng không có người cần môi trường ngoài giờ; MinSize cao giữ tài nguyên chạy suốt đêm. Lịch giúp điều chỉnh baseline đã biết trước.

**“Tắt bằng OOS mọi ECS trong tag environment=dev.”** Một số có thể thuộc ESS/ACK và bị recreate hoặc tạo gián đoạn. Cần kiểm tra controller và dùng explicit opt-in.

**“Shutdown trong Linux sẽ dừng compute billing.”** OS shutdown không kích hoạt ECS Economical Mode. Chỉ dừng qua API/console/OOS với stop mode được hỗ trợ mới có ý nghĩa này.

**“ACK có thể scale node về 0 mà không quan tâm pods.”** HPA, daemonsets, pods Pending, node autoscaler và PDB có thể ngăn scale-in hoặc buộc scale-out trở lại; scale-in node còn có nguy cơ làm mất local disk data.

**“Dừng RDS giống dừng một VM.”** RDS là dịch vụ dữ liệu có backup/HA/engine/billing constraints và ứng dụng phụ thuộc; phải kiểm tra hỗ trợ, RPO/RTO và thứ tự tắt/bật.

**“Cứ 09:00 start là 09:00 sử dụng được.”** Còn provisioning, health check, image pull, JVM startup, DB readiness và có thể thiếu inventory. Nên prewarm đủ sớm và đo readiness.

**“Giảm số máy 70% thì hóa đơn giảm 70%.”** Storage, mạng, platform, discounts và chi phí một lần có thể không giảm tương ứng. Chỉ báo savings khi đối chiếu billing.

**“Tiết kiệm chi phí là được phép giảm mọi thứ xuống 0.”** Yêu cầu dịch vụ, dữ liệu, security monitoring và backup quan trọng hơn khoản tiết kiệm nhỏ. Có môi trường phải giữ mức nền hoặc không được lên lịch tắt.

## 15. Checklist triển khai production-ready

- [ ] Mỗi environment có owner, timezone, lịch, exception rules và cost center rõ ràng.
- [ ] Đã inventory resource type, account, region, billing mode, controller và data persistence.
- [ ] Scope OOS/ESS dùng explicit opt-in, loại production và resource critical.
- [ ] ESS Min/Max/Expected được kiểm tra, scheduled rules tương thích event-triggered/target tracking.
- [ ] Không dùng OOS `StopInstance` lên thành viên ESS group hay node pool ACK.
- [ ] ECS Economical Mode đã kiểm tra điều kiện, rủi ro public IP và capacity khi start.
- [ ] ACK HPA/node autoscaler, queue workers, CronJobs và GitOps đã xử lý desired state đúng lịch.
- [ ] RDS/Redis/OSS/ALB/NAT/EIP/backup có chính sách độc lập và không bị dừng trái yêu cầu.
- [ ] Lịch chuyển đúng local time/UTC, có weekend/holiday exceptions và startup preview.
- [ ] Có prewarm, drain, graceful shutdown, thứ tự start/stop và smoke tests trước khi mở traffic.
- [ ] Có RAM least privilege/STS, ActionTrail, OOS/ESS logs và cảnh báo khi lịch bị sửa.
- [ ] Có override có TTL, thủ tục approval và rollback sau incident.
- [ ] Có alert môi trường chưa Ready đúng giờ và cảnh báo ECS còn chạy ngoài giờ.
- [ ] Có báo cáo actual running hours, compute/storage/network/platform cost và cost per environment.
- [ ] Đã diễn tập fail to start, NoStock, disabled task, metric conflict, RDS chậm và thiếu quyền.
- [ ] Đã dọn lab, hủy/sửa lịch không dùng và lập lịch rà lại chính sách khi nhu cầu thay đổi.

## 16. Tài liệu tham khảo chính thức

Những trang sau là nguồn để kiểm tra cú pháp/thao tác hiện hành và giới hạn theo dịch vụ, instance type, region, billing method. Không sử dụng đơn giá giả lập trong bài làm báo giá Alibaba Cloud.

1. [Alibaba Cloud Auto Scaling – Overview of scheduled tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview-8) (cập nhật 17/07/2026): min/max/expected, recurrence và cron UTC.
2. [Alibaba Cloud Auto Scaling – Configure the numbers of instances by scheduled tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/configure-the-maximum-minimum-and-expected-numbers-of-instances-by-using-scheduled-tasks): điều chỉnh capacity qua lịch.
3. [Alibaba Cloud Auto Scaling – Best practices for scheduled and event-triggered tasks](https://www.alibabacloud.com/help/en/auto-scaling/use-cases/use-scheduled-and-event-triggered-tasks) (cập nhật 17/07/2026): xung đột expected count và base + elastic capacity.
4. [Alibaba Cloud Auto Scaling – Scheduled scaling for ECS instances](https://www.alibabacloud.com/help/en/auto-scaling/getting-started/scheduled-automatic-scaling-of-ecs-instances): ví dụ tạo scaling rules và scheduled tasks.
5. [Alibaba Cloud CloudOps Orchestration Service – Scheduled startup/shutdown](https://www.alibabacloud.com/help/en/oos/getting-started/start-or-shut-down-ecs-instances-at-a-scheduled-time) (cập nhật 04/09/2026): ECS/RDS, timezone, stop mode, rate control.
6. [Alibaba Cloud OOS – Reduce costs with scheduled startup and shutdown](https://www.alibabacloud.com/help/en/oos/use-cases/scheduled-startup-and-shutdown) (cập nhật 20/08/2026): tags, multi-region setup và execution history.
7. [Alibaba Cloud ECS – Economical mode for pay-as-you-go instances](https://www.alibabacloud.com/help/en/ecs/user-guide/economical-mode) (cập nhật 20/07/2026): điều kiện, tài nguyên còn tính phí, rủi ro restart và public IP.
8. [Alibaba Cloud ECS – Stop an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/stop-an-instance) (cập nhật 28/04/2026): các mode dừng và tác động billing.
9. [Alibaba Cloud ECS – StopInstance API](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-stopinstance) (cập nhật 14/09/2026): `StoppedMode`, `ForceStop` và trạng thái bất đồng bộ.
10. [Alibaba Cloud ACK – Auto scaling overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-overview/): workload scaling khác node scaling.
11. [Alibaba Cloud ACK – Scale a node pool](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/scale-a-node-pool) (cập nhật 21/09/2026): expected nodes, release node và vòng đời disk.
12. [Alibaba Cloud ACK – Enable node autoscaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-of-nodes): min/max, scheduling và scale-in risks.
13. [Alibaba Cloud Expenses and Costs – Billing troubleshooting](https://www.alibabacloud.com/help/en/user-center/bill-solution-troubleshooting-manual-for-common-consumer-bill-questions): cách rà chi phí ECS không giảm sau stop.
