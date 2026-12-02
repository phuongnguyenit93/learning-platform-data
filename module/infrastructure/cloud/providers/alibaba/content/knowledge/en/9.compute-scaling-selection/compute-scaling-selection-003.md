# Co giãn theo lịch, theo ngưỡng và theo tải mục tiêu trên Alibaba Cloud

## 1. Mục tiêu và bài toán cần giải quyết

Trong chương **Co giãn và lựa chọn compute** của module **CLOUD_PROVIDERS_ALIBABA**, chúng ta đã có thể triển khai ứng dụng trên ECS, tổ chức mạng bằng VPC, gắn backend sau ALB/NLB, lưu đối tượng trong OSS và sử dụng các dịch vụ dữ liệu. Bài tiếp theo là **điều chỉnh số lượng tài nguyên compute theo nhu cầu thật**: không để thiếu năng lực vào giờ cao điểm nhưng cũng không trả tiền cho những máy chủ nhàn rỗi suốt ngày.

Bài học tập trung vào ba phương pháp:

1. **Co giãn theo lịch (scheduled scaling):** chủ động thay đổi số instance vào thời điểm đã biết.
2. **Co giãn theo ngưỡng (threshold/event-triggered scaling):** thực hiện một quy tắc khi metric vượt hoặc xuống dưới ngưỡng.
3. **Co giãn theo tải mục tiêu (target tracking):** tự điều chỉnh số instance để giữ một metric gần giá trị mục tiêu.

Trong Alibaba Cloud, dịch vụ **Auto Scaling** có thể điều chỉnh số lượng **ECS** hoặc **Elastic Container Instance (ECI)** trong các scaling group theo cấu hình. Bài sử dụng **ECS scaling group** làm ví dụ chính. Auto Scaling không tự thay đổi số **vCPU/RAM** của từng ECS đã có; điều đó thuộc bài toán chọn/thay đổi loại instance hoặc các công cụ khác.

Sau bài này, người học có thể:

- Giải thích scaling group, instance configuration, scaling rule, scheduled task và event-triggered task.
- Phân biệt **minimum**, **maximum**, **expected** và **actual** instance count.
- Chọn chính sách theo lịch, ngưỡng hoặc tải mục tiêu cho từng mẫu traffic; biết khi nào nên phối hợp chúng.
- Thiết kế metric CloudMonitor, cửa sổ quan sát, cooldown, instance warmup và xử lý scale-in an toàn.
- Tính sơ bộ năng lực và chi phí theo lịch tải, hiểu vì sao scale-out không xảy ra tức thì.
- Kiểm tra hiệu lực cấu hình với load balancer, VPC, RAM, health check và vòng đời ECS.
- Thực hành triển khai sandbox, thử đợt tải và phân tích nguyên nhân khi không scale đúng kỳ vọng.

**Phạm vi:** Bài giải thích điều khiển **số lượng instance**, không thay thế sizing vCPU/RAM, kiến trúc container autoscaling hoặc tối ưu database. Tên nút Console, quota, metric có sẵn và khả năng rule phụ thuộc loại scaling group, region và phiên bản dịch vụ; khi triển khai phải xác nhận trong tài liệu Alibaba Cloud hiện hành.

## 2. Scale-up và scale-out không phải một

**Scale-up (vertical scaling)** tăng cấu hình một máy, ví dụ chuyển ECS 2 vCPU/8 GiB sang 4 vCPU/16 GiB. Tùy instance type và chính sách sản phẩm, thao tác này có thể yêu cầu dừng máy, thay type hoặc khởi tạo lại.

**Scale-out (horizontal scaling)** thêm replica, ví dụ từ hai ECS thành sáu ECS, thường qua **Auto Scaling** và load balancer. **Scale-in** là giảm replica khi tải giảm.

| Góc nhìn | Scale-up | Scale-out |
| --- | --- | --- |
| Đơn vị điều chỉnh | Tài nguyên của một instance | Số lượng instance |
| Ứng dụng thích hợp | Khó phân tán, license đặc biệt, một số workload stateful | Web/API stateless, worker, dịch vụ có khả năng chia tải |
| Giới hạn | Trần size, downtime chuyển type | Quota, capacity theo AZ, thời gian boot, ứng dụng cần khả năng nhiều replica |
| High availability | Một máy mạnh vẫn là điểm lỗi đơn lẻ | Có thể trải replica qua nhiều AZ |
| Công cụ | Chọn instance type, orchestration theo loại tài nguyên | Scaling group, rule, scheduler và monitoring |
| Nguy cơ | Thay type không tương thích, tăng chi phí mà không giải bottleneck | Session state, database connection spike, thay đổi topology và scale-in quá sớm |

**Auto Scaling theo lịch/ngưỡng/target** thuộc nhóm **horizontal scaling**. Nếu mỗi ECS bị nghẽn do một tác vụ đơn luồng, thêm replica chỉ giúp khi tải có thể chia thành tác vụ/request độc lập. Nếu database đã chạm trần IOPS, thêm API replicas có thể còn làm database quá tải hơn.

## 3. Các thành phần của Alibaba Cloud Auto Scaling

Để một rule có tác dụng, cần nhiều hơn một biểu thức “CPU > 70%”.

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Scaling group** | Tập instance cho cùng một loại công việc và các ràng buộc số lượng | Nhóm ECS chạy Spring Boot API |
| **Instance configuration source** | Nguồn cấu hình khi tạo instance mới | Scaling configuration, launch template hoặc nguồn được hỗ trợ |
| **Minimum instances** | Mức sàn nhóm phải duy trì | 2 |
| **Maximum instances** | Mức trần, giới hạn mở rộng và chi phí/rủi ro | 12 |
| **Expected instances** (nếu bật) | Số instance đích được nhóm duy trì, có thể bị cập nhật bởi các cơ chế scaling | 4 |
| **Scaling rule** | Xác định cách thay số lượng hoặc mục tiêu metric | Add 2 ECS, step rule, CPU target 55% |
| **Scheduled task** | Chạy hành động tại thời điểm/lịch lặp lại | 08:30 các ngày làm việc |
| **Event-triggered task** | Theo dõi metric CloudMonitor và kích hoạt rule theo điều kiện | CPU cao liên tục ba kỳ đo |
| **Scaling activity** | Bản ghi một lần thêm/bớt instance hoặc thay giới hạn | Thêm hai ECS lúc 09:05 |
| **Health check / lifecycle** | Bảo đảm instance được thêm vào, rời nhóm và phục vụ traffic đúng quy trình | Backend healthy rồi mới nhận request |
| **Load balancer / server group** | Phân phối request tới những backend đang phục vụ | ALB server group cho API |

Theo tài liệu Alibaba Cloud, một scaling group và nguồn cấu hình instance là phần bắt buộc; các rule/task là cơ chế bổ sung để thực hiện tự động hóa theo nhu cầu. Với ECS, Auto Scaling có thể kết hợp với ALB/CLB hoặc các tích hợp được hỗ trợ; không tự giả định mọi loại load balancer hay backend đều cấu hình giống nhau.

### 3.1. Minimum, maximum, expected và actual

Giả sử:

~~~text
minimum = 2
maximum = 12
expected = 4
actual = 4
~~~

Số instance kỳ vọng thỏa:

\[
N_{\min} \leq N_{\text{expected}} \leq N_{\max}
\]

Nếu một rule muốn tăng lên 15 nhưng **maximum = 12**, scaling group không được vượt trần theo cách đó. Nếu target tracking muốn giảm về 1 nhưng **minimum = 2**, nhóm không được scale-in dưới 2.

**Actual** có thể tạm thời khác **expected** vì instance đang khởi tạo, health check, lifecycle hook, thiếu capacity, lỗi quota hoặc một scaling activity đang chạy. Không đánh giá lỗi chỉ từ việc hai số chưa khớp trong một khoảnh khắc.

**Tính năng expected instances là tùy chọn**: nếu group không bật tính năng này lúc tạo, một số thao tác cấu hình target count qua scheduled task không khả dụng. Khi thiết kế, phải xác nhận group đang dùng có expected count hay chỉ min/max và scaling rule.

### 3.2. Quy trình từ metric tới backend

~~~mermaid
flowchart LR
    Traffic["Người dùng / lượng việc"] --> LB["ALB hoặc hàng đợi"]
    LB --> App["ECS đang phục vụ"]
    App --> Metric["CloudMonitor / custom metrics"]
    Metric --> Policy{"Scheduled / threshold / target tracking"}
    Policy --> AS["Auto Scaling group"]
    AS --> EC2["Tạo, thêm hoặc loại ECS"]
    EC2 --> Ready["Bootstrap + health check"]
    Ready --> LB
~~~

Sơ đồ là luồng điều khiển logic; một **scheduled task** không cần chờ metric để kích hoạt, còn **target tracking** sử dụng metric. Với queue worker, load balancer có thể được thay bằng hàng đợi và quy trình consumer.

## 4. Trước khi bật autoscaling: ứng dụng phải sẵn sàng scale ngang

Không có chính sách nào sửa được một ứng dụng được thiết kế chỉ chạy trên một máy.

### 4.1. Tách trạng thái khỏi ECS có thể bị loại

Một ECS trong scaling group có thể được tạo hoặc thu hồi mà không giữ danh tính cố định. Vì vậy:

- **Session web** không nên chỉ nằm trong bộ nhớ của đúng một ECS nếu request có thể tới replica khác; dùng giải pháp session chung hoặc thiết kế stateless khi phù hợp.
- **File upload** nên được đưa vào OSS hoặc hệ thống lưu trữ dùng chung được thiết kế, không đặt bản duy nhất trên local disk của một replica.
- **Job dài** cần checkpoint, visibility timeout, lease hoặc cơ chế retry/idempotency; scale-in không được làm mất việc.
- **Database migrations** phải được thực hiện bởi pipeline có kiểm soát, không để mọi ECS mới tự chạy migration cạnh tranh với nhau.
- **Secrets/credentials** nên đi qua RAM role và cơ chế phân phối an toàn, không hard-code AccessKey trong image hoặc startup script.
- **Log và telemetry** phải gửi tới hệ thống tập trung; khi ECS bị loại, log cục bộ có thể không còn.

### 4.2. Tạo một ECS mới phải tái lập được

Instance configuration/launch template nên mô tả image đúng kiến trúc, instance type hoặc danh sách type phù hợp, VPC/vSwitch, Security Group, disk, tagging, bootstrap và các tham số cần thiết.

Một quy trình khởi tạo điển hình:

~~~mermaid
flowchart TD
    A["Auto Scaling cần thêm instance"] --> B["Chọn type/AZ/vSwitch còn capacity"]
    B --> C["Tạo ECS từ image / template"]
    C --> D["Khởi động app, agent, cấu hình an toàn"]
    D --> E{"Readiness & health check đạt?"}
    E -->|Có| F["Nhận traffic từ LB hoặc nhận job"]
    E -->|Chưa| G["Không gửi traffic production; điều tra"]
    F --> H["CloudMonitor có dữ liệu để đánh giá tải"]
~~~

Thời gian tạo ECS, kéo container image, chạy Java startup, đăng ký load balancer và đạt health check có thể kéo dài vài phút. Nếu traffic tăng trong 30 giây nhưng cold start mất 8 phút, **threshold scaling đơn thuần có thể phản ứng quá muộn**. Cần chủ động dự phòng hoặc theo lịch.

### 4.3. High availability và capacity

Nếu cần chịu lỗi một AZ, scaling group phải có vSwitch/zone và backend đủ điều kiện để tạo instance ở nhiều AZ khi sản phẩm hỗ trợ. Chỉ đặt **minimum = 2** không bảo đảm hai ECS nằm ở hai AZ khác nhau; cần xem cấu hình multi-zone distribution và kết quả thực tế.

Nên chuẩn bị nhiều instance type tương thích trong launch template để giảm rủi ro hết hàng tại một AZ, nhưng không tự chọn loại CPU/architecture khác nếu image hoặc binary không tương thích.

## 5. Co giãn theo lịch: Scheduled Scaling

**Scheduled scaling** chạy một hành động vào thời điểm định trước, một lần hoặc lặp lại. Đây là cách phù hợp khi mô hình traffic **có thể dự báo theo đồng hồ hoặc lịch kinh doanh**.

Ví dụ:

- Sàn thương mại điện tử có cao điểm hàng ngày lúc 09:00–18:00.
- Hệ thống báo cáo xử lý dữ liệu vào 01:00 mỗi ngày.
- Buổi học trực tuyến có lịch cố định.
- Marketing biết trước giờ bắt đầu chiến dịch.
- Hệ thống kế toán tăng tải cuối tháng.

### 5.1. Hai cách tác động theo lịch

Tài liệu Auto Scaling mô tả hai lựa chọn thường gặp:

1. **Chạy một simple scaling rule đã có:** tại giờ hẹn, thêm/bớt N instance, thay đổi theo phần trăm hoặc điều chỉnh đến một lượng cố định theo rule.
2. **Cấu hình số lượng instance của scaling group:** thay **minimum**, **maximum** và **expected** (nếu group bật expected count) theo thời điểm.

Scheduled task **không đồng nghĩa** được chọn bất kỳ rule nào: theo tài liệu hiện hành, lựa chọn *Run existing rule* trong scheduled task hỗ trợ **simple scaling rule**; các rule target tracking có cơ chế event-triggered riêng.

### 5.2. Lập lịch tăng trước lúc traffic đến

Giả sử giờ cao điểm dự kiến bắt đầu lúc **09:00**, ECS mới cần 6–8 phút để khởi động và health check. Nếu lập lịch lúc 09:00, năng lực mới có thể chỉ sẵn sàng sau khi người dùng đã vào đông.

Một cách chuẩn bị:

| Giờ minh họa | Mức nền mong muốn | Hành động |
| --- | ---: | --- |
| 00:00–08:45 | 3 ECS | Duy trì năng lực ngoài cao điểm |
| 08:45 | 8 ECS | Scheduled scale-out trước traffic |
| 09:00–18:00 | Tối thiểu 8 ECS | Cho phép rule theo tải bổ sung nếu cần |
| 18:30 | Trở về tối thiểu 3 ECS | Scheduled giảm mức nền, có thể scale-in dần |
| Ngoài giờ | 3 ECS | Vẫn để rule theo tải ứng phó bất thường |

Lịch phải dựa vào **thời gian bootstrap đo được** và khoảng dự phòng, không chọn một offset cố định cho mọi ứng dụng.

### 5.3. Bài toán múi giờ, ngày nghỉ và lịch lặp

Khi thiết lập recurring scheduled task:

- Xác minh múi giờ được Console/API sử dụng; không tự hiểu giờ local là UTC hoặc ngược lại.
- Kiểm tra cron syntax/giới hạn được Auto Scaling hỗ trợ; không bê nguyên một cron của Linux nếu định dạng khác.
- Xác định ngày nghỉ, chiến dịch ngoại lệ và thời hạn kết thúc recurrence.
- Kiểm tra có cần scheduled task **scale-in tương ứng** để giảm capacity sau giờ cao điểm.
- Theo dõi task thất bại, retry và actual count thay vì chỉ nhìn lịch đã được tạo.

**Điểm mạnh:** có thể chủ động cấp capacity trước khi metric tăng.

**Giới hạn:** lịch không tự biết chiến dịch bất thường, tăng traffic đột xuất hay sự cố hệ thống; nếu dự đoán sai, vẫn có thể thừa hoặc thiếu instance.

## 6. Co giãn theo ngưỡng: Threshold / Event-triggered Scaling

Với tải khó dự báo, có thể dùng **CloudMonitor** theo dõi metric và tạo **event-triggered task** kích hoạt **scaling rule** khi điều kiện thỏa.

Ví dụ chính sách:

~~~text
Nếu CPU trung bình nhóm > 70% trong 3 khoảng đo liên tiếp:
    Thêm 2 ECS (simple rule)

Nếu CPU trung bình nhóm < 30% trong 10 khoảng đo liên tiếp:
    Giảm 1 ECS (simple rule)
~~~

Đây là **mẫu logic để học**, không phải nội dung cấu hình có thể import nguyên xi. Hãy kiểm tra đơn vị metric, phương pháp thống kê, số lần liên tiếp, loại trigger, rule và quota được hỗ trợ tại Console.

### 6.1. Thành phần của một trigger

| Tham số | Câu hỏi | Ví dụ minh họa |
| --- | --- | --- |
| Metric | Đo điều gì? | ECS Average CPU Utilization |
| Statistical method | Average/Maximum/Minimum? | Average |
| Reference period | Gộp metric theo cửa sổ nào? | 1 phút |
| Comparator/threshold | Điều kiện kích hoạt? | CPU > 70% |
| Triggered After | Cần bao nhiêu kỳ liên tục? | 3 kỳ |
| Effective period | Rule hoạt động thời gian nào? | Mọi giờ |
| Triggered rule | Khi điều kiện thỏa, phải làm gì? | Add 2 ECS |
| Cooldown/warmup | Bao giờ đánh giá hành động tiếp theo? | Theo cấu hình rule/group |

Nếu metric thu thập theo các khoảng trễ hoặc thiếu dữ liệu, một trigger có thể không kích hoạt đúng lúc. Cần xem dashboard CloudMonitor và **lịch sử sự kiện**, không giả định dữ liệu luôn tới tức thì.

### 6.2. Simple scaling và step scaling

**Simple scaling rule:** làm một hành động tương đối đơn giản, chẳng hạn:

- Thêm 2 instance.
- Giảm 1 instance.
- Tăng/giảm theo tỷ lệ.
- Đặt về một số instance cụ thể.

**Step scaling rule:** quy định các mức điều chỉnh khác nhau tùy độ lệch so với ngưỡng báo động, khi loại scaling group hỗ trợ.

Ví dụ **diễn giải ý định**:

| Mức độ quá tải so với ngưỡng | Đề xuất step |
| --- | --- |
| Nhỉnh hơn ngưỡng | +1 ECS |
| Cao đáng kể | +3 ECS |
| Rất cao | +5 ECS |

Phạm vi step, khoảng độ lệch và quy tắc tính số instance phải tuân theo cú pháp Auto Scaling hiện hành. Không mặc định Step Scaling cùng cách xử lý cho ECS và ECI: tài liệu hiện hành cho biết **ECS-type** hỗ trợ simple, step, target tracking và predictive; **ECI-type** chỉ hỗ trợ simple và target tracking trong tập rule đó.

### 6.3. Hysteresis để tránh nhấp nháy

Nếu scale-out ở CPU > 60% và scale-in ở CPU < 60%, metric dao động quanh 60% có thể làm nhóm liên tục tăng rồi giảm instance (**flapping**).

Tốt hơn là:

- **Scale-out nhanh hơn**, ví dụ vượt 70% đủ 3 kỳ.
- **Scale-in thận trọng hơn**, ví dụ dưới 35% đủ 10–15 kỳ.
- Dùng warmup/cooldown hợp lý.
- Giới hạn tốc độ thay đổi và duy trì minimum để chịu lỗi.

Con số trên là **giá trị minh họa**, phải hiệu chỉnh theo thời gian bootstrap, tải thực tế và SLO.

### 6.4. Metric nào đáng dùng?

CPU là điểm bắt đầu phổ biến khi mỗi request tạo chi phí CPU tương đối ổn định. Nhưng:

- API chờ database có thể nghẽn với **CPU thấp**.
- Worker chờ queue cần nhìn **backlog và tốc độ xử lý**.
- HTTP server có thể quan tâm **QPS trên mỗi backend**, error rate và latency.
- Ứng dụng memory-bound cần xem memory hoặc cache pressure; khả năng target tracking theo memory phụ thuộc metric agent/loại group và cấu hình giám sát.
- Network-bound worker cần xem bandwidth/packet rate hoặc metric phù hợp do sản phẩm hỗ trợ.

Không dùng một metric chỉ vì nó dễ lấy. Metric phải có quan hệ với **khả năng xử lý bằng cách thêm replica**, nếu không autoscaling có thể tăng số máy vô ích.

## 7. Co giãn theo tải mục tiêu: Target Tracking

**Target tracking scaling rule** nhận một metric CloudMonitor và một **target value**, rồi điều chỉnh số instance để giữ metric gần mục tiêu. Thay vì tự khai báo “CPU > 70% thì +2”, người vận hành khai báo “cố gắng duy trì CPU trung bình xấp xỉ 55%”.

Ví dụ:

~~~text
Scaling group:      api-prod
Metric:             ECS Average CPU Utilization
Target:             55%
Minimum instances:  3
Maximum instances:  16
Scale-in:           enabled
Instance warmup:    theo thời gian khởi tạo thực tế
~~~

Auto Scaling xử lý cách thay số lượng và điều khiển các event-triggered task theo cơ chế target tracking. Theo tài liệu, tạo target tracking rule tự tạo **hai event-triggered task** tương ứng scale-out và scale-in; chúng được quản lý qua rule, không phải chỉnh tay như event-triggered task độc lập.

### 7.1. Cách suy luận số instance cần thiết

Nếu công việc chia đều giữa các instance và metric CPU tỷ lệ với lượng tải mỗi instance, có thể dùng **ước lượng toán học** để hiểu hướng điều khiển:

\[
N_{\text{estimated}} \approx \left\lceil N_{\text{current}}\times\frac{M_{\text{current}}}{M_{\text{target}}}\right\rceil
\]

Giả sử:

- Hiện có **6 ECS**.
- CPU trung bình đo được **78%**.
- Mục tiêu là **55%**.

\[
N_{\text{estimated}}\approx\left\lceil6\times\frac{78}{55}\right\rceil
=\lceil8.51\rceil=9
\]

Nghĩa là về mặt trực giác có thể cần khoảng 9 instance để giảm tải trên mỗi instance. **Đây không phải thuật toán nội bộ chính xác của Alibaba Cloud**: kết quả thực tế còn phụ thuộc lịch sử metric, min/max, warmup, quy tắc làm tròn, trạng thái scaling activity, điều kiện hỗ trợ và khả năng chia đều tải.

### 7.2. Metric phù hợp cho target tracking

Một metric tốt thường:

1. **Phản ánh tải tổng thể** của nhóm.
2. **Giảm khi bổ sung instance có ích**, với cùng tổng lượng việc, hoặc tăng tương ứng khi instance bị loại.
3. Được thu thập đầy đủ và đều đặn.
4. Không tăng chỉ vì đã thêm máy, nếu hành động đó không xử lý được nhu cầu.
5. Có target diễn giải được thành năng lực và SLO.

Tài liệu Alibaba Cloud mô tả các metric target tracking tùy nhóm, gồm **ECS Average CPU Utilization**, traffic nội bộ/public, **ALB QPS per Backend Server** và một số metric memory khi agent/cấu hình đáp ứng. Với ECI, tập metric và cách đo khác ECS. Có thể có **custom target tracking metric** qua Hybrid Cloud Monitoring khi bài toán nâng cao cần.

Ví dụ với hàng đợi:

\[
BacklogPerInstance=\frac{QueueActiveMessages}{RunningInstanceCount}
\]

Nếu target backlog là **10 message/instance** và queue có **180 message** đang chờ, ước tính cần khoảng **18 worker** nếu throughput của mỗi worker đáp ứng. Tuy nhiên, metric tùy chỉnh phải được đăng ký và cấu hình theo khả năng sản phẩm; không giả định mọi queue đều xuất hiện sẵn trong danh sách metric Auto Scaling.

### 7.3. Target tracking khác threshold như thế nào?

| Khía cạnh | Threshold | Target tracking |
| --- | --- | --- |
| Đầu vào | Ngưỡng cảnh báo và scaling rule | Metric và target value |
| Người vận hành quyết định | Bao nhiêu instance thêm/bớt theo rule/step | Mức metric muốn duy trì |
| Sự kiện điều khiển | Tự tạo event-triggered task, gắn rule | Auto Scaling quản lý các task liên quan |
| Cần hysteresis tự thiết kế? | Thường có | Dịch vụ có cơ chế ổn định/warmup; vẫn cần tuning |
| Phù hợp | Điều kiện cụ thể, kịch bản đặc biệt | Metric có quan hệ ổn định với capacity |
| Rủi ro | Flapping, rule xung đột, điều chỉnh quá ít/quá nhiều | Metric không phù hợp hoặc target quá thấp gây scale vô ích |

Theo tài liệu, trong một scaling group chỉ được tạo **một target tracking rule cho mỗi metric type**. Không nên tìm cách chỉnh trực tiếp các event-triggered task mà nó tạo ra: các task này được quản lý theo vòng đời của target tracking rule.

### 7.4. Scale-in thận trọng hơn scale-out

Target tracking thường phải đáp ứng tải tăng nhanh, nhưng scale-in quá nhanh có thể cắt capacity khi request đang xử lý. Dịch vụ có cơ chế đánh giá ổn định và **instance warmup**, song ứng dụng vẫn phải có khả năng draining, graceful shutdown, session persistence và hàng đợi retry.

Có thể tắt scale-in trong một số target tracking configuration để chỉ sử dụng scale-out, còn việc giảm số máy được quản lý riêng. Đây là lựa chọn vận hành, nhưng nếu không có cơ chế giảm capacity thay thế, chi phí có thể tăng không kiểm soát.

### 7.5. Target tracking không đảm bảo một con số chính xác từng phút

Giá trị CPU có thể dao động quanh target vì request không chia đều, bộ nhớ/CPU theo từng loại instance khác nhau, metric trễ, warmup và giới hạn integer của số máy. Với nhóm rất nhỏ, loại đi một instance có thể thay đổi đáng kể tải trên mỗi instance nên hệ thống có thể giữ nguyên thay vì scale-in.

**Không có metric hoặc dữ liệu không đủ** cũng có thể làm target tracking không thực hiện scaling activity; cần giám sát dữ liệu đầu vào, không chỉ kiểm tra rule đã Enabled.

## 8. So sánh ba phương pháp trong một bảng

| Tiêu chí | Scheduled | Threshold | Target tracking |
| --- | --- | --- | --- |
| Trigger | Đồng hồ/lịch | Metric vượt ngưỡng | Metric lệch khỏi target |
| Khả năng dự báo | Cần biết khung giờ | Không cần biết trước giờ | Không cần biết trước giờ |
| Độ chủ động | Tăng trước đợt tải | Phản ứng sau khi metric vượt ngưỡng | Điều chỉnh liên tục theo target và cơ chế dịch vụ |
| Cấu hình chính | Thời gian, simple rule hoặc min/max/expected | Metric, threshold, cửa sổ, rule | Metric, target, min/max, warmup |
| Điểm mạnh | Đối phó cao điểm biết trước, dự toán dễ | Dễ giải thích, phù hợp điều kiện đặc thù | Giảm thao tác tự chọn số instance từng bước |
| Điểm yếu | Sai dự báo, xử lý kém với traffic bất thường | Dễ dao động hoặc phản ứng chậm | Phụ thuộc metric tỷ lệ đúng với capacity |
| Ví dụ | Mở thêm ECS trước 09:00 | CPU > 75% trong ba kỳ → +2 | Duy trì CPU khoảng 55% |
| Phối hợp | Đặt năng lực nền | Bổ sung khi trigger đặc thù | Co giãn phía trên mức nền |

**Không có lựa chọn “tốt nhất” cho mọi bài toán.** Một workload có cao điểm đều đặn và spike bất thường thường cần **scheduled base + dynamic scaling**, còn batch chạy đúng 01:00 có thể chỉ cần scheduled nếu thời gian xử lý ổn định.

## 9. Kết hợp scheduled với target tracking mà không xung đột

Đây là điểm rất quan trọng với **Expected Instances**.

Giả sử nhóm có min=3, max=16, expected=3. Lúc 08:40, scheduled task chỉ đổi **expected=8**. Trong khoảng thay đổi expected chưa được áp dụng đầy đủ, target tracking có thể đánh giá CPU thấp và kích hoạt hành động scale-in hoặc cập nhật expected theo số máy hiện tại. Kết quả: lịch tăng trước peak có thể bị ghi đè.

Tài liệu Alibaba Cloud nêu một cách phối hợp:

> **Scheduled tasks quản lý mức nền; target tracking/event-triggered rules quản lý phần năng lực đàn hồi phía trên mức nền.**

### 9.1. Thiết kế mức nền theo giờ

Ví dụ với group hỗ trợ expected count:

| Thời điểm | Min | Expected | Max | Ý nghĩa |
| --- | ---: | ---: | ---: | --- |
| Ngoài giờ | 3 | 3 | 16 | Giữ mức tối thiểu 3 ECS |
| 08:40 | 8 | 8 | 16 | Tạo nền trước peak |
| 09:00–18:00 | 8 | ≥8 theo tải | 16 | Target tracking có thể tăng trên 8 |
| 18:30 | 3 | 3, rồi có thể được điều chỉnh theo tải | 16 | Hạ mức sàn, trả capacity khi không cần |

Hai scheduled task đặt **minimum và expected cùng nhau** (nếu group và method hỗ trợ), không chỉ thay expected. Khi min=8, target tracking không scale-in dưới 8 trong giờ cần capacity.

**Điểm cần lưu ý:** Khi hạ min và expected vào cuối giờ, nếu tải vẫn cao, target tracking có thể sớm tăng thêm máy; đây thường là hành vi bảo vệ ứng dụng, không phải task theo lịch thất bại. Nếu tải đã giảm, capacity sẽ được trả dần tùy rule và trạng thái phiên.

### 9.2. Quy tắc bất biến

\[
Minimum\ Instances\le Expected\ Instances\le Maximum\ Instances
\]

Nếu một scheduled task cập nhật min thành 10 khi expected=8, hoặc expected lên 20 khi max=16 mà không điều chỉnh các giới hạn đúng cách, task có thể thất bại. Không nên để hai quy trình tự động cùng sửa min/max/expected mà không thống nhất chủ sở hữu và mục tiêu.

### 9.3. Cấu hình chỉ thay expected có gì nguy hiểm?

Tài liệu hiện hành cảnh báo các event-triggered rule có thể ghi đè expected trong khoảng trễ sau scheduled change, đặc biệt khi rule target tracking liên tục kiểm tra trạng thái. Vì vậy nên dùng cách đặt **capacity floor** rõ ràng hoặc cơ chế phối hợp được khuyến nghị cho loại group.

Không xem scheduled và target tracking là hai bộ điều khiển độc lập hoàn toàn: chúng cùng ảnh hưởng một scaling group và phải chia sẻ giới hạn min/max cũng như kế hoạch capacity.

### 9.4. Khi nào kết hợp threshold với target tracking?

Có thể kết hợp khi metric riêng phục vụ một mục tiêu khác, ví dụ:

- Target tracking CPU giúp giữ mức utilization ổn định.
- Event-triggered task riêng cho một chỉ số backlog quan trọng trong giờ chạy batch.
- Scheduled task dự phòng năng lực theo lịch marketing.

Nhưng nếu các rule mâu thuẫn — một rule cố giảm số ECS, rule khác tăng ngay — hệ thống có thể dao động và gây phí. Thiết kế cần chọn **nguồn sự thật chính của capacity**, xác định min/max và ưu tiên xử lý nghiệp vụ bằng metric thích hợp.

## 10. Cooldown, warmup và vòng đời instance

### 10.1. Tại sao scaling activity không có tác dụng tức thì?

Một đợt scale-out có thể trải qua:

~~~text
Alarm hoặc scheduled task
  -> Auto Scaling đánh giá và bắt đầu activity
  -> Chọn instance type/AZ/vSwitch
  -> Tạo ECS, attach disk/network
  -> Khởi động hệ điều hành, cloud-init hoặc bootstrap
  -> Tải cấu hình, khởi động ứng dụng
  -> Đăng ký backend và đạt health check
  -> ECS thật sự nhận traffic, metric dần ổn định
~~~

Nếu chỉ nhìn số ECS đã tạo, có thể nhầm rằng capacity đã sẵn sàng. Nên phân biệt **actual instance count**, **InService instances**, **healthy backend count** và **request capacity**.

### 10.2. Cooldown và warmup

**Cooldown** là khoảng kiểm soát để các scaling activity không kích hoạt dồn dập theo cách mất ổn định, tùy chính sách/rule. **Instance warmup** là khoảng thời gian một instance mới chưa nên ảnh hưởng toàn phần tới metric quyết định scale vì nó đang khởi động hoặc vừa nhận tải.

Khái niệm khác nhau:

| Cơ chế | Bảo vệ điều gì? | Sai lầm thường gặp |
| --- | --- | --- |
| Cooldown | Tránh hành động tăng/giảm liên tiếp quá nhanh | Đặt quá dài làm chậm phản ứng |
| Warmup | Tránh coi metric của ECS mới chưa phục vụ tải là tín hiệu đủ capacity | Đặt quá ngắn gây over-scaling, quá dài gây chậm |
| Health check | Bảo đảm backend có thể phục vụ | Chỉ kiểm tra TCP mở, ứng dụng thực tế chưa sẵn sàng |
| Lifecycle hook | Cho phép thực hiện bước chuẩn bị/dọn dẹp trong vòng đời instance | Chờ hook quá lâu, thiếu xử lý timeout |
| Connection draining | Giúp connection còn hoạt động được xử lý khi loại backend | Giảm instance ngay, làm rớt job/stream |

**Không dùng cùng một con số** cho cooldown/warmup/health interval theo thói quen. Hãy đo bootstrap p95, thời gian ALB xác nhận backend healthy, thời gian job, session timeout và đặc điểm metric.

### 10.3. Scale-in an toàn

Khi Auto Scaling muốn giảm ECS:

1. Ngừng nhận request/job mới nếu ứng dụng hỗ trợ.
2. Dùng load balancer deregistration/connection draining hoặc lifecycle hook được hỗ trợ.
3. Chờ công việc đang chạy hoàn tất hoặc checkpoint.
4. Bảo đảm dữ liệu, log và trạng thái phiên không bị mất.
5. Chỉ sau đó kết thúc instance theo lifecycle được phê duyệt.

Cần kiểm tra **scale-in policy** chọn ECS nào bị loại, chế độ bảo vệ instance, cách xử lý instance thuộc hệ thống khác và các hooks cụ thể. Không đưa ECS chứa dữ liệu duy nhất hoặc dịch vụ không thể shutdown an toàn vào nhóm tự động xóa.

## 11. Chọn metric đúng cho workload

### 11.1. Spring Boot REST API sau ALB

Nếu mỗi request tiêu tốn CPU tương đối ổn định, có thể bắt đầu với **ECS Average CPU Utilization target = 55–60%**. Nếu API là I/O-bound, cân nhắc **ALB QPS per Backend Server** (theo tính năng được hỗ trợ) hoặc metric tùy chỉnh gắn với queue/backpressure.

Đồng thời đo:

- p50/p95/p99 latency.
- HTTP 5xx, timeout, số backend healthy.
- CPU average và peak, RAM RSS/heap, GC pauses.
- Database active connections, query latency và saturation.
- Network/IOPS, số lượng ECS và chi phí.

**CPU thấp + latency cao** có thể do database hoặc downstream API; thêm ECS thường không giúp, nên cần điều tra nguyên nhân trước.

### 11.2. Background worker xử lý queue

Metric queue length tổng có thể tăng ngay khi số worker tăng vì traffic nguồn cũng tăng; đây không nhất thiết phản ánh mức tải mỗi worker. Một metric có ý nghĩa là:

\[
BacklogPerWorker=\frac{ActiveMessages}{HealthyWorkers}
\]

Nhưng còn cần đo **message age**, processing time, error rate, retry và throughput/worker. Với job dài, scale-in cần bảo đảm checkpoint và visibility timeout phù hợp.

Có thể chọn threshold scaling theo queue depth hoặc **custom target tracking** nếu đã có metric tích hợp đáp ứng điều kiện và môi trường sử dụng hỗ trợ.

### 11.3. Event consumer / streaming

Nếu mỗi consumer có hạn mức partition/shard, tăng instance vượt số partition có thể không tăng throughput. Trước khi đặt target thấp làm số worker tăng mãi, kiểm tra khả năng chia việc của hệ thống sự kiện, downstream rate limit và cấu trúc consumer group.

### 11.4. Database tự quản lý

Tăng số ECS chạy database thường không phải “thêm replica” đơn giản như web server; cần replication, leader/follower, consistency, backup và quyền truy cập dữ liệu. Với ApsaraDB RDS, việc mở rộng compute có thể là điều chỉnh dịch vụ database theo tính năng riêng, **không áp dụng máy móc scaling group ECS API cho RDS**.

### 11.5. ECS và ECI/Kubernetes

Auto Scaling có thể quản lý ECS hoặc ECI group theo sản phẩm, nhưng **Kubernetes Horizontal Pod Autoscaler (HPA)** thay số lượng Pod, trong khi cluster/node autoscaling có thể thay tài nguyên node. Chúng không phải cùng một điều khiển:

- HPA: replica ứng dụng ở cấp Pod.
- ECS Auto Scaling: replica instance ECS trong group.
- Cluster autoscaler/node scaling: năng lực node để đặt Pod.
- ECI: instance container tùy cơ chế nhóm hoặc workload.

Phải tránh các bộ điều khiển tranh nhau cùng một nguồn capacity hoặc dùng metric có đơn vị không tương thích.

## 12. Thiết kế min/max theo tải, quota và mức phục vụ

### 12.1. Tính số instance từ năng lực thử tải

Giả sử một ECS chạy API đạt **350 RPS** ổn định trong điều kiện vẫn đáp ứng p95 latency mục tiêu. Hệ thống dự báo peak **2.000 RPS**.

Ước tính số instance:

\[
N_{\text{basic}}=\left\lceil\frac{2000}{350}\right\rceil=6
\]

Nếu cần dự phòng một instance lỗi mà vẫn chịu peak, cần thử khả năng **5 hoặc 6 instance còn lại** phục vụ tải, rồi đặt minimum/expected/max phù hợp. Công thức đơn giản không thay kiểm thử tải, vì nhiều instance cùng chia database/cache/network.

Nếu muốn dư capacity để đáp ứng spike mới xuất hiện trước khi autoscaling bắt kịp, mức nền có thể cao hơn số máy tối thiểu trên giấy.

### 12.2. Minimum và yêu cầu HA

Một ứng dụng cần RTO ngắn có thể đặt **minimum >= 2** và đa AZ. Nhưng để chịu một AZ lỗi, không chỉ quan tâm N mà còn phải xem cách phân bố backend, capacity còn ở AZ kia và khả năng failover.

### 12.3. Maximum và quota

Maximum phải xét:

- **Quota ECS**, quota IP trong vSwitch, ENI, cloud disk và các hạn mức khác.
- Sức chứa instance type trong từng AZ; có thể cần danh sách type thay thế.
- Giới hạn ALB/NLB/CLB server group/backend và năng lực downstream.
- Ngân sách compute, traffic Internet, logging và database connections.
- Nguy cơ metric lỗi làm scale-out quá mức.

Một maximum = 50 trên Console **không có nghĩa chắc chắn sẽ tạo được 50 ECS**: capacity và quota thực tế có thể ngăn hoạt động scale-out.

## 13. Ví dụ tổng hợp: nền theo lịch và CPU target tracking

### 13.1. Bối cảnh

Một hệ thống bán hàng triển khai API Spring Boot sau ALB, ECS chạy ở nhiều AZ. Dự báo:

- 00:00–08:40: tải thấp, đủ với **3 ECS**.
- 09:00–18:00: mức tải nền cần **8 ECS**.
- Đôi khi có flash sale bất ngờ làm CPU tăng.
- SLO p95 latency dưới 200 ms, không chấp nhận downtime khi một ECS lỗi.
- Boot, cấu hình và health check ECS mới mất khoảng **7 phút** theo số liệu sandbox.

**Thiết kế tham khảo:**

- Group: **min 3**, **max 16**, expected 3 khi ngoài giờ.
- **08:40:** scheduled task đặt **min 8 và expected 8**.
- **18:30:** scheduled task trả **min 3 và expected 3**.
- Target tracking: **ECS Average CPU Utilization khoảng 55%**.
- Backend: ALB server group có health check, deregistration/draining phù hợp.
- Dashboard: số ECS InService, backend healthy, CPU, p95 latency, errors, RPS và cost.

Không nên đặt lịch tăng lúc 09:00 khi đã biết bootstrap cần 7 phút.

~~~mermaid
flowchart TD
    Schedule["Scheduled tasks: mức nền theo giờ"] --> AS["Auto Scaling group (3..16 ECS)"]
    Cloud["CloudMonitor CPU trung bình"] --> TT["Target tracking 55%"]
    TT --> AS
    AS --> ECS["ECS trong các AZ"]
    ALB["ALB HTTPS"] --> ECS
    ECS --> RDS["ApsaraDB RDS"]
    ECS --> OSS["OSS"]
~~~

### 13.2. Bảng diễn biến giả lập

| Thời gian | Tải/metric minh họa | Minimum | Expected/actual dự kiến | Lý do |
| --- | --- | ---: | --- | --- |
| 08:00 | CPU thấp | 3 | 3 ECS | Ngoài giờ |
| 08:40 | Chưa bắt đầu peak | 8 | Tăng dần tới 8 | Scheduled đặt nền |
| 09:05 | CPU khoảng 48–55% | 8 | Khoảng 8 | Đã đón tải |
| 12:10 | CPU khoảng 78% | 8 | Target tracking có thể tăng lên >8 | Spike trưa |
| 13:00 | CPU giảm còn gần target | 8 | Có thể giữ hoặc giảm dần, không dưới 8 | Tránh scale-in sớm |
| 18:30 | Tải giảm | 3 | Có thể giảm dần | Hạ nền và cho rule phản ứng |
| 23:00 | CPU thấp | 3 | 3 ECS | Duy trì mức HA nền |

Đây là **kịch bản dự kiến**, không phải bản log do Auto Scaling đã chạy. Con số instance cuối cùng do quy tắc thực tế, metric, warmup, quotas và trạng thái nhóm quyết định.

### 13.3. Nếu flash sale xảy ra trước lịch?

Scheduled task không biết sự kiện bất ngờ, nhưng target tracking vẫn có thể scale-out trên mức nền ngoài giờ. Nếu flash sale lớn đến quá nhanh, vẫn có khoảng chờ instance mới và có thể gặp lỗi hoặc chậm response. Khi đó cần thêm capacity buffer, caching/rate limiting, hàng đợi hoặc thông báo chiến dịch trước để thay lịch.

### 13.4. Nếu không có enough metrics?

Target tracking cần metric CloudMonitor đầy đủ. Nếu agent lỗi, backend target không được đăng ký đúng hoặc metric chưa được xuất bản, không nên mong rule phản ứng như kế hoạch. Phải có cảnh báo về **missing metric data** hoặc bất thường ở capacity và SLO.

## 14. Ước tính chi phí scheduled scaling

Giả sử có thể giữ **8 ECS** suốt 24 giờ nhưng muốn dùng lịch:

- Ngoài giờ: **3 ECS trong 16 giờ**.
- Giờ cao điểm: **8 ECS trong 8 giờ**.

Số **instance-hours** theo kịch bản lịch:

\[
3\times16+8\times8=112\ \text{instance-hours/day}
\]

Nếu giữ 8 ECS cả ngày:

\[
8\times24=192\ \text{instance-hours/day}
\]

Mức giảm tương đối về **instance-hours**:

\[
\frac{192-112}{192}\times100\%\approx41.7\%
\]

**Đây không phải lời hứa tiết kiệm 41,7% tổng hóa đơn**: target tracking có thể thêm máy trong spike, thời gian tạo/scale-in lệch lịch, ECS billing theo type/phương thức mua, disk, load balancer, Internet, logs và database vẫn phát sinh phí. Nếu dùng subscription đã trả trước, việc scale-in instance không nhất thiết giảm chi phí tương ứng.

Một cách mô hình hóa tổng chi phí:

\[
Cost_{\text{total}}=Cost_{\text{compute}}+Cost_{\text{storage}}+Cost_{\text{network}}+Cost_{\text{LB}}+Cost_{\text{monitoring}}+\ldots
\]

Với compute tính theo thời gian chạy, có thể lấy tổng instance-hours nhân đơn giá hiệu lực của từng loại ECS. Cần kiểm tra **Billing/Cost Management** và giá theo tài khoản, region, discount, EIP, disk và quota trước khi triển khai.

Theo tài liệu Alibaba Cloud, bản thân dịch vụ **Auto Scaling** không thu phí riêng; tổ chức trả phí cho các tài nguyên được nó tạo/quản lý và các dịch vụ đi kèm. Điều này **không có nghĩa autoscaling mặc định rẻ**: một rule sai có thể khiến ECS được tạo không cần thiết.

## 15. Hướng dẫn thực hành trên môi trường sandbox

**Điều kiện:** Người học có tài khoản được cấp quyền, VPC/vSwitch, mẫu ECS phù hợp, một ứng dụng test có health endpoint và ngân sách được phê duyệt. Nếu không có sandbox, hãy hoàn thành bằng cấu hình thiết kế/diễn biến giả lập; không chỉnh nhóm production khi chưa có quy trình thay đổi.

### 15.1. Bước 1 — Chuẩn bị ứng dụng có thể tạo replica

- Tạo một image hoặc launch template có thể tự khởi động service.
- Sử dụng RAM role/credentials theo chuẩn tổ chức, không đưa secret vào script plain text.
- Đưa log ra hệ thống tập trung; lưu state cần thiết ngoài ECS.
- Tạo endpoint readiness như **/health/ready**.
- Bảo đảm Security Group/VPC cho phép ALB tới backend và ECS tới các dependency cần thiết.

### 15.2. Bước 2 — Tạo ECS scaling group

Ví dụ thông số học tập:

~~~yaml
# ĐÂY LÀ TÀI LIỆU THIẾT KẾ, KHÔNG PHẢI YAML IMPORT VÀO ALIBABA CLOUD.
scaling_group:
  name: api-sandbox
  type: ECS
  minimum_instances: 2
  maximum_instances: 8
  expected_instances: 2
  architecture: x86_64
  source: approved-launch-template
  zones: [az-a, az-b]
  backend_group: alb-api-backends
  health_check: /health/ready
~~~

**Expected instances** chỉ dùng nếu đã bật tính năng tương ứng. Các tên field giả định ở trên giúp người học thảo luận, **không phải** tham số API chính thức.

### 15.3. Bước 3 — Tạo scheduled tasks

Tạo hai lịch thử nghiệm, thời điểm cách nhau đủ để bạn quan sát hoạt động:

1. **Scale-out:** vào thời gian T1, đặt minimum và expected lên 4 ECS.
2. **Scale-in:** vào T2, đặt minimum và expected về 2 ECS.

Xác minh mỗi task được lưu đúng timezone và recurrence. Nếu dùng chế độ “Run existing rule”, nhớ rằng scheduled task gắn **simple scaling rule** theo khả năng hiện hành; không gắn trực tiếp target tracking như một simple rule.

### 15.4. Bước 4 — Tạo threshold rules

Dùng CloudMonitor event-triggered task:

- CPU vượt 70% trong vài kỳ liên tiếp → simple rule thêm 1–2 ECS.
- CPU thấp liên tục trong khoảng dài hơn → simple rule giảm 1 ECS.

Chỉ dùng chúng trong bài thực hành so sánh riêng hoặc tắt khi chuyển sang target tracking để tránh hai bộ điều khiển cùng tác động lên CPU mà không có thiết kế phối hợp. Xác minh trigger period, điều kiện event, rule và cooldown.

### 15.5. Bước 5 — Tạo target tracking rule

Dùng target **ECS Average CPU Utilization = 55%** hoặc metric tương thích được Console cho phép. Cấu hình warmup theo thời gian boot thực tế, min/max hợp lý, kiểm tra scale-in enabled/disabled theo ý định.

Khi tạo, xác minh các event-triggered task được hệ thống sinh ra và gắn với rule. Không sửa các task do target tracking quản lý như task độc lập.

### 15.6. Bước 6 — Tạo tải thử có kiểm soát

Chỉ gửi lưu lượng vào **endpoint sandbox**. Dùng công cụ kiểm thử được tổ chức cho phép (JMeter, k6 hoặc công cụ tương đương) và tăng tải từng nấc, không tạo request phá hoại hoặc flood vào production.

Ghi:

| Thời điểm | RPS test | Avg CPU | ECS InService | Healthy backends | p95 latency | Scaling activity |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| T0 | Baseline | ... | ... | ... | ... | Không |
| T1 | Tăng tải nhẹ | ... | ... | ... | ... | Theo metric |
| T2 | Tăng tải cao | ... | ... | ... | ... | Scale-out nếu đủ điều kiện |
| T3 | Sau warmup | ... | ... | ... | ... | Ổn định |
| T4 | Giảm tải | ... | ... | ... | ... | Scale-in nếu đủ điều kiện |

Chỉ nhập các giá trị thực đo được; không kết luận rule chính xác từ vài số minh họa.

### 15.7. Bước 7 — Kiểm tra negative và failure cases

- Khi CPU chỉ vừa nhỉnh hơn threshold trong một kỳ ngắn, rule có scale không? Vì sao?
- Khi đạt maximum, có scale-out vượt trần không?
- Khi min theo lịch là 4, target tracking có cố giảm xuống 2 không?
- Khi một ECS mới khởi động chưa đạt readiness, nó có nhận traffic production không?
- Khi tắt một ECS test, hệ thống có phát hiện lỗi và bảo đảm mức tối thiểu không?
- Khi metric mất dữ liệu, có cảnh báo và hành vi bảo vệ hệ thống thế nào?
- Khi scale-in, công việc đang chạy và phiên HTTP được bảo toàn thế nào?

Kết thúc bài, trả lại tài nguyên test về trạng thái được phê duyệt và xóa instance/nhóm không cần thiết để tránh phí kéo dài.

## 16. Kiểm tra kết quả: scaling đúng không chỉ là tạo đủ số ECS

Một thí nghiệm đạt yêu cầu khi kiểm tra được:

1. **Control plane:** task/rule đúng trạng thái, scaling activity ghi nhận kết quả, không có thông báo lỗi quota/capacity.
2. **Instance lifecycle:** ECS được tạo và InService, bootstrapping ổn, cloud-init/ứng dụng không lỗi.
3. **Data plane:** backend healthy và thật sự nhận request/job.
4. **SLO:** throughput, p95/p99 latency và error rate không vượt ngưỡng.
5. **Cơ chế phản hồi:** CPU/QPS/queue metric thay đổi đúng hướng khi thêm/bớt instance.
6. **Bảo mật:** ECS mới nhận đúng SG/RAM role; không mở public port hoặc lưu secret trong image.
7. **Chi phí:** instance-hours, EIP/disk/LB và các phí liên quan nằm trong budget.
8. **Khả năng rollback:** có thể tắt các task/rule và đưa min/expected về cấu hình an toàn.

### 16.1. Ví dụ đánh giá hiệu quả

Giả sử sau scale từ 4 lên 6 ECS, CPU trung bình giảm từ 75% còn 50% nhưng p95 latency tăng từ 180 ms lên 400 ms. Auto Scaling có vẻ đã làm đúng phần CPU, nhưng **mục tiêu dịch vụ vẫn thất bại**. Phải kiểm tra database connections, queueing, cache, network, lỗi dependency và cấu hình ALB.

Không tối ưu chỉ số riêng của scaling group mà quên SLA/SLO của người dùng cuối.

## 17. Troubleshooting: Vì sao Auto Scaling không hoạt động như mong đợi?

| Triệu chứng | Nguyên nhân có thể | Bước điều tra |
| --- | --- | --- |
| Scheduled task không chạy | Sai timezone/recurrence, task disabled, thời gian không hợp lệ | Xem task status, lịch và scaling activity |
| Scheduled task chạy nhưng số instance không tăng | Không bật expected, điều kiện min/expected/max sai, quota/capacity | Xem group config và lỗi activity |
| Vừa tăng theo lịch lại giảm | Target/event task ghi đè expected hoặc min chưa tăng | Thiết kế base capacity bằng min+expected |
| CPU vượt ngưỡng nhưng không scale | Alarm chưa đủ số kỳ, metric trễ, task không active, rule disabled | Kiểm tra CloudMonitor và task |
| Target tracking im lặng | Thiếu data, sai metric/server group hoặc target không khả thi | Kiểm tra lịch sử metric và rule |
| Scaling activity thất bại | Không còn quota, instance type không có hàng, VSwitch hết IP, thiếu permission | Xem thông báo lỗi và khả năng thay type/AZ |
| Instance được tạo nhưng backend Unhealthy | Bootstrap lỗi, SG, port, health path, image sai | Xem instance logs/health checks |
| Scale-out nhiều nhưng latency không giảm | Nghẽn DB, downstream, network hoặc session hotspot | Phân tích tracing và saturation |
| Liên tục tăng rồi giảm | Threshold sát nhau, cooldown/warmup sai, noisy metric | Hysteresis, target và quy tắc ổn định |
| Scale-in gây lỗi client | Đóng session/job quá sớm, thiếu draining | Lifecycle hooks, graceful shutdown |
| Không scale-in dù CPU thấp | Min cao, scale-in disabled, bảo vệ instance, metric chưa đủ | Xem min, rule, protection, scaling activity |
| Số instance đúng nhưng quá đắt | Target quá thấp, min quá cao, scale-in chậm, disk/EIP còn phí | So load profile, budget và resource cleanup |
| Chỉ lỗi trong một AZ | Hết hàng instance type, lỗi VSwitch/SG/route | So zone placement, quota và backend health |

### 17.1. Luồng xử lý sự cố

~~~mermaid
flowchart TD
    A["Kỳ vọng scaling không đúng"] --> B{"Task/rule có kích hoạt không?"}
    B -->|Không| C["Kiểm tra lịch, metric, alert window, trạng thái"]
    B -->|Có| D{"Scaling activity thành công?"}
    D -->|Không| E["Quota, capacity AZ, image, RAM permission, VSwitch IP"]
    D -->|Có| F{"ECS InService và backend Healthy?"}
    F -->|Không| G["Bootstrap, health check, SG, app logs"]
    F -->|Có| H{"SLO và metric có cải thiện?"}
    H -->|Không| I["Bottleneck downstream, config, warmup và rule"]
    H -->|Có| J["Đối chiếu chi phí, capacity và tài liệu vận hành"]
~~~

**Đừng sửa bằng cách tăng maximum lên vô hạn hoặc mở toàn bộ Security Group.** Hãy đọc chi tiết scaling activity, metric CloudMonitor và ứng dụng để tìm nguyên nhân đúng lớp.

## 18. Bảo mật và vận hành khi compute co giãn tự động

Một scaling group có quyền tự tạo nhiều ECS. Nếu template hoặc quyền bị cấu hình sai, sai sót có thể lan sang tất cả replica mới. Vì vậy:

- Dùng RAM policy **quyền tối thiểu** cho người tạo/sửa group, scaling rule và launch template.
- Tách vai trò của ứng dụng ra khỏi vai trò thao tác control plane; tránh dùng AccessKey của root.
- Giữ image được vá, cấu hình cloud-init/user data được kiểm tra, không chứa secret plaintext.
- Dùng vSwitch private, Security Group chỉ mở các luồng cần; không tự gán EIP cho mọi instance nếu chỉ nhận request qua ALB.
- Áp dụng kiểm soát cấu hình và audit thay đổi task/rule/min/max.
- Đặt alert cho **maximum reached**, **insufficient healthy instances**, **scaling failure**, **metric missing** và **budget exceeded**.
- Rà soát quyền OSS/RDS, network egress và database connections khi số replica tăng.
- Có owner cho rule và ngày rà soát để tránh task tạm tiếp tục chạy sau chiến dịch.

Co giãn có thể làm tăng số máy nhanh hơn nhóm vận hành kịp xem thủ công. **Khả năng tái lập cấu hình và quan sát tự động là yêu cầu thiết kế, không phải tùy chọn sau cùng.**

## 19. Bài tập tình huống và đáp án định hướng

### 19.1. Bài A — Lưu lượng tăng đều hàng ngày

Một ứng dụng đào tạo trực tuyến có giờ cao điểm 19:00–22:00; việc thêm ECS mất 10 phút.

**Câu hỏi:** Chọn chính sách nào và nên tăng lúc nào?

**Gợi ý:** Scheduled scaling để đặt mức nền trước 19:00 (ví dụ 18:45–18:50 tùy số liệu boot), kết hợp target tracking hoặc threshold để ứng phó spike. Hạ nền sau 22:00 nhưng không giảm nếu tải thực còn cao.

### 19.2. Bài B — Traffic không dự báo được

Một API nhận request đến ngẫu nhiên, chi phí CPU gần tỷ lệ với RPS.

**Gợi ý:** Bắt đầu với target tracking CPU hoặc ALB QPS/backend theo khả năng hỗ trợ; đặt min đủ HA, max theo quota/budget, warmup theo thời gian startup. Đo p95 latency và error rate để đánh giá target value.

### 19.3. Bài C — CPU tăng vì database chậm

Hệ thống có CPU app 35%, p95 latency 900 ms; database gần 100% IOPS.

**Gợi ý:** Không tăng số API ECS chỉ vì latency cao. Điều tra/tối ưu database, query, pool, cache hoặc nâng năng lực database. Auto Scaling CPU sẽ không tự giải quyết bottleneck downstream.

### 19.4. Bài D — Flapping khi CPU quanh 60%

Rule scale-out khi CPU > 60%, scale-in khi < 60%, đều chỉ cần một kỳ.

**Gợi ý:** Tách ngưỡng có hysteresis (ví dụ 70% và 35%), tăng số kỳ để scale-in, điều chỉnh cooldown/warmup. Hoặc đánh giá target tracking có cơ chế ổn định hơn nếu metric thích hợp.

### 19.5. Bài E — Scheduled + target tracking không ổn

Lúc 08:40 scheduler đặt expected=8, nhưng 08:41 group vẫn còn 3 và target tracking cập nhật expected xuống thấp vì CPU ít.

**Gợi ý:** Thiết kế scheduled để cùng đặt **min=8, expected=8** trên group hỗ trợ expected, không chỉ đổi expected; kiểm tra constraint min≤expected≤max và các automation khác.

### 19.6. Bài F — Worker queue không scale đúng

Queue backlog tăng, CPU worker chỉ 20% vì phần lớn thời gian chờ I/O.

**Gợi ý:** Metric CPU không phản ánh backlog. Dùng queue depth/age, throughput per worker hoặc backlog per worker và logic riêng; tránh scale vượt khả năng downstream, giới hạn concurrency và kiểm thử idempotency khi scale-in.

## 20. Checklist triển khai production

- [ ] Ứng dụng có thể scale-out/in, không phụ thuộc duy nhất vào local state.
- [ ] Image/launch template có thể tái lập và dùng RAM role/secret an toàn.
- [ ] Scaling group có đúng VPC/vSwitch/AZ, SG, instance type, source config.
- [ ] Minimum đáp ứng HA; maximum theo quota, downstream và ngân sách.
- [ ] Expected instances được dùng đúng theo trạng thái tính năng của group.
- [ ] Scheduled task có giờ chạy, timezone, recurrence và scale-in task tương ứng.
- [ ] Threshold task có metric, reference period, triggered-after và rule đúng.
- [ ] Target tracking dùng metric phản ánh tải/instance và target có căn cứ.
- [ ] Không có rule trùng mục tiêu gây giằng co; scheduled min/expected phối hợp với dynamic rules.
- [ ] Warmup, cooldown, health check, connection draining và lifecycle phù hợp.
- [ ] ALB/backend chỉ đưa ECS sẵn sàng vào phục vụ.
- [ ] Có thử nghiệm spike, khi missing metric, AZ/instance lỗi và scaling group đạt maximum.
- [ ] Theo dõi healthy backends, actual/InService instances, RPS, latency, errors và costs.
- [ ] Có runbook rollback và người chịu trách nhiệm với lịch/tài nguyên tạm.

## 21. Tài liệu tham khảo chính thức

Những trang Alibaba Cloud sau giải thích những tính năng được đề cập. Hãy kiểm tra thông số cụ thể cho **ECS/ECI type, region và Console/API** khi triển khai thực tế:

1. [What is Auto Scaling?](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/what-is-auto-scaling) — phạm vi Auto Scaling, thành phần chính và nguyên tắc tính phí.
2. [How Auto Scaling works](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/how-auto-scaling-works) — scheduled, dynamic, fixed, health và phối hợp chế độ.
3. [Auto Scaling workflow](https://www.alibabacloud.com/help/en/auto-scaling/getting-started/usage-process) — scaling group, instance configuration và scaling rule.
4. [Configure scaling rules](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-scaling-rules) — simple, step, target tracking, predictive và điều kiện theo loại group.
5. [Configure scheduled tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-scheduled-tasks) — lịch, recurrence, simple rule và thay min/max/expected.
6. [Configure scaling group counts using scheduled tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/configure-the-maximum-minimum-and-expected-numbers-of-instances-by-using-scheduled-tasks) — giới hạn min≤expected≤max.
7. [Event-triggered tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview-11) và [Configure event-triggered tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-event-triggered-tasks) — CloudMonitor alarms, statistical period và trigger.
8. [Target tracking scaling rules](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/target-tracking-scaling-rules) — mục tiêu metric, warmup, scale-in và rule tự quản lý event tasks.
9. [Coordinating scheduled and event-triggered tasks](https://www.alibabacloud.com/help/en/auto-scaling/use-cases/use-scheduled-and-event-triggered-tasks) — giải quyết xung đột scheduled expected với target tracking.
10. [Custom target tracking metric](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/custom-target-tracking-scaling-rule) — metric kết hợp như backlog per instance.
11. [Create an ECS scaling group](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-an-ecs-scaling-group) — minimum/maximum, launch template và lựa chọn instance.
12. [Instance lifecycle](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/instance-lifecycles) — instance states, hooks và scale-in.

**Kết luận:** Scheduled scaling chủ động đón tải dự báo được; threshold scaling phản ứng trước điều kiện metric; target tracking điều chỉnh để giữ một mức tải theo mục tiêu. Khi kết hợp đúng **minimum/expected/maximum**, metric, warmup và lifecycle, ba phương pháp này giúp ứng dụng Alibaba Cloud vừa đáp ứng tăng trưởng, vừa duy trì tính sẵn sàng và kiểm soát chi phí mà không phải tăng cố định số ECS cho mọi thời điểm.
