# Cooldown, warm-up và xử lý dao động số lượng instance trên Alibaba Cloud

## 1. Vì sao hệ thống Auto Scaling dễ bị dao động?

Một nền tảng học trực tuyến trên Alibaba Cloud có thể chỉ cần hai máy **Elastic Compute Service (ECS)** khi ít học viên, nhưng cần tám máy vào giờ thi trực tuyến. Auto Scaling có thể tăng hoặc giảm số máy theo metric và scaling rule. Nếu thiết kế không xét độ trễ khởi động, metric dao động và thời gian rút máy an toàn, nhóm ECS sẽ liên tục **scale-out → scale-in → scale-out** mà ứng dụng không ổn định hơn.

Hiện tượng này thường gọi là **scaling oscillation**, **flapping** hoặc **thrashing**. Các hậu quả gồm:

- Nhiều ECS mới được tạo rồi thu hồi khi chưa đóng góp đáng kể vào tải.
- Cache, JVM JIT, thread pool và database connections phải khởi động lại liên tục.
- HTTP 5xx hoặc độ trễ p95/p99 tăng khi máy vừa thêm chưa healthy hoặc máy bị rút vẫn còn request.
- Tăng chi phí compute, disk, log và công sức vận hành, dù số request phục vụ thành công không tăng.
- CloudMonitor có dữ liệu đến chậm, khiến policy hiểu sai tác động của lần co giãn trước.

Trong module **CLOUD_PROVIDERS_ALIBABA**, bài này thuộc chương **Co giãn và lựa chọn compute**, liên quan trực tiếp đến ECS, VPC, RAM role, OSS, database, container, serverless, giám sát và kiểm soát chi phí.

**Mục tiêu học tập:** Sau bài học, người học có thể phân biệt cooldown với warm-up, hiểu giới hạn từng loại scaling rule của Alibaba Cloud, thiết kế hysteresis và evaluation window, xác định capacity floor, bảo vệ scale-in, đo thời gian khởi động Spring Boot, kiểm thử tải và chẩn đoán dao động bằng bằng chứng.

## 2. Các thành phần trong một vòng điều khiển co giãn

### 2.1. Scaling group và scaling rule

**Scaling group** quản lý tập ECS hoặc loại tài nguyên co giãn được hỗ trợ. Nhóm xác định ranh giới **Minimum Number of Instances (MinSize)**, **Maximum Number of Instances (MaxSize)**, cấu hình sức chứa mong muốn khi áp dụng, các vSwitch/zone và cách đăng ký backend với load balancer.

**Scaling configuration hoặc launch template** mô tả instance mới: family/vCPU/RAM, image, disk, vSwitch, Security Group, instance RAM role, user data và những tùy chọn được hỗ trợ.

**Scaling rule** là logic điều chỉnh capacity. Theo tài liệu Auto Scaling năm 2026, các nhóm ECS hỗ trợ bốn kiểu chính:

| Loại rule | Mục đích | Cơ chế đáng chú ý |
| --- | --- | --- |
| Simple scaling | Cộng, trừ hoặc đặt số máy theo mức xác định | Có thể cấu hình cooldown riêng trên simple rule |
| Step scaling | Điều chỉnh theo bậc vượt ngưỡng metric | Có Instance Warmup Time |
| Target tracking | Điều chỉnh để metric gần giá trị mục tiêu | Có warm-up, số lần đánh giá tăng/giảm và cơ chế ổn định |
| Predictive scaling | Dự báo tải từ lịch sử để thay đổi ranh giới/scheduled capacity theo khả năng sản phẩm | Hỗ trợ chuẩn bị trước tải dự đoán được |

**ECI-type scaling group** không có cùng phạm vi loại rule với ECS-type group. Không chuyển nguyên cấu hình ECS sang ECI mà chưa kiểm tra compatibility và quota.

### 2.2. Các trạng thái không đồng nghĩa với nhau

Một instance được tạo qua Auto Scaling trải qua những mốc khác nhau:

~~~mermaid
flowchart LR
    METRIC["CloudMonitor có mẫu tải"] --> ALERT["Alarm đạt điều kiện"]
    ALERT --> ACT["Scaling activity bắt đầu"]
    ACT --> ECS["ECS được cấp / Running"]
    ECS --> BOOT["User data, JVM, app bootstrap"]
    BOOT --> READY["Readiness và LB healthy"]
    READY --> SERVE["Bắt đầu phục vụ ổn định"]
    ACT -. "Activity hoàn tất theo workflow" .-> COOL["Cooldown event-triggered"]
    ECS -. "Loại trừ metric theo rule hỗ trợ" .-> WARM["Instance warm-up"]
~~~

Các đường nét đứt mô tả **cơ chế thời gian riêng**, không phải bước thực hiện tuần tự bắt buộc.

- **Running:** máy ảo và OS hoạt động; chưa chắc ứng dụng Java đã listen cổng.
- **Ready:** Spring Boot vượt readiness check; LB có thể điều phối request theo health policy.
- **Warming:** instance mới chưa được xem là nguồn metric/capacity ổn định đối với loại rule hỗ trợ.
- **Scaling activity complete:** thao tác tạo/thu hồi tài nguyên đạt trạng thái hoàn tất theo Auto Scaling.
- **Cooldown:** giới hạn các yêu cầu co giãn sau activity đối với nguồn kích hoạt chịu áp dụng.

**Không có công thức warm-up = cooldown.** Warm-up là một tham số về tính ổn định của **instance/metric**; cooldown là quy tắc giới hạn **kích hoạt activity** theo sự kiện.

## 3. Cooldown thực sự có tác dụng gì?

### 3.1. Phạm vi áp dụng theo Alibaba Cloud

Tài liệu **Cooldown period** của Alibaba Cloud cập nhật ngày **23/07/2026** mô tả cooldown là khoảng khóa sau khi scaling activity có thay đổi số lượng instance hoàn tất. Trong khoảng này, Auto Scaling **từ chối các yêu cầu scaling mới do CloudMonitor event-triggered tasks gửi tới**.

Những điểm cần thuộc:

1. Scaling group có **Default Cool-down Time**.
2. **Simple scaling rule** có thể có **Cooldown Time** riêng; nếu không cấu hình, dùng giá trị mặc định của group.
3. Nếu cả group và simple rule có giá trị, cooldown của rule được ưu tiên cho activity đó.
4. Bộ đếm cooldown bắt đầu khi **instance cuối cùng được thêm vào hoặc loại khỏi group thành công** trong activity thay đổi số lượng. Nếu activity không thay đổi số máy thì không khởi động cooldown mới theo quy tắc đó.
5. **Manual execution**, **scheduled tasks**, những thay đổi min/max hoặc phương thức API tương ứng **không bị cooldown chặn theo cách này**.
6. Disable rồi enable lại scaling group có thể **reset cooldown** đang hoạt động.

**Lỗi hiểu phổ biến:** “Trong cooldown không có bất kỳ hành động thêm/bớt máy nào được thực hiện”. Khẳng định này sai vì cooldown được giới hạn theo loại yêu cầu kích hoạt.

**Lưu ý loại rule:** tham số **Cooldown** trên API CreateScalingRule chỉ áp dụng cho **simple scaling rule**. Step/target tracking có những tham số và hành vi riêng; không mặc định chúng dùng trường Cooldown y hệt simple rule.

### 3.2. Ví dụ timeline cooldown

Giả sử group đặt mặc định **300 giây**, simple rule Add2 đặt **600 giây**, CloudMonitor đủ điều kiện gọi Add2:

~~~text
10:00  CPU cao, CloudMonitor tạo sự kiện cho Add2.
10:01  Activity tạo ECS bắt đầu.
10:05  ECS cuối được thêm thành công; activity hoàn tất.
10:05  Cooldown 600 giây bắt đầu, dự kiến kết thúc khoảng 10:15.
10:08  Yêu cầu mới do event-triggered task -> từ chối vì cooldown.
10:10  Scheduled/manual action phù hợp -> không bị chặn chỉ vì cooldown.
10:15  Request CloudMonitor mới có thể được đánh giá theo rule hiện hành.
~~~

Đây là **số liệu ví dụ**, không phải đảm bảo instance sẽ cấp xong trong bốn phút hoặc alarm xảy ra chính xác đến giây. Khi điều tra phải dùng scaling activity history của tài khoản thật.

### 3.3. Cooldown quá ngắn và quá dài

| Thiết kế | Lợi ích | Rủi ro |
| --- | --- | --- |
| Quá ngắn | Phản ứng nhanh hơn với alarm tiếp theo | Activity đến dồn dập khi backend/metric chưa ổn định |
| Phù hợp | Có thời gian quan sát tác động của activity | Vẫn cần đo time-to-ready và metric |
| Quá dài | Giảm số hoạt động do alarm | Spike mới có thể chờ lâu mới scale-out |
| Bằng 0 | Không tạo khoảng tạm nghỉ theo tham số này | Dễ flapping trong hệ thống nhiễu metric |

Vì cooldown có thể làm chậm **cả yêu cầu scale-out do CloudMonitor**, không tăng cooldown vô hạn chỉ để giảm hóa đơn. Cần cân bằng SLO, thời gian boot và nhu cầu ứng cứu tải.

## 4. Warm-up: khi nào instance mới tạo ra năng lực thực?

### 4.1. Khởi động ECS khác sẵn sàng phục vụ Spring Boot

Một ECS mới thường phải:

1. Được cấp ở vSwitch/zone phù hợp; gắn ENI, disk và Security Group.
2. Boot OS, chạy cloud-init/user data.
3. Tải cấu hình/secret qua RAM instance role nếu cần; chạy Java.
4. Khởi tạo Spring Context, connection pool, cache và dependency.
5. Trả readiness thành công; vượt health check của ALB/CLB.
6. Nhận traffic và đạt CPU, latency, throughput ổn định dưới tải.

**ECS Running không đồng nghĩa với Spring Boot Ready.** Chỉ kiểm tra port 8080 mở còn có thể đưa LB vào máy đang cold start, gây lỗi và làm metric dao động.

### 4.2. Instance Warmup Time theo loại rule

Tài liệu Auto Scaling mô tả **Instance Warmup Time** cho **step scaling** và **target tracking**, với tham số API **EstimatedInstanceWarmup**.

Trong giai đoạn này, instance mới được thêm vào scaling group nhưng các metric của nó **không được tính vào metric tổng hợp** dùng cho rule theo cơ chế sản phẩm. Instance đang warm-up cũng được loại khỏi **base capacity** trong các phép tính co giãn thích hợp.

Ví dụ tài liệu chính thức: group có 2 instance ổn định, thêm 5 instance với warm-up 300 giây. Nếu một tính toán scale-out khác được xem xét khi 5 máy còn warming, hệ thống có thể dùng **2 instance ổn định** làm cơ sở, thay vì giả định 7 máy đã đạt công suất đầy đủ.

Đọc kỹ: warm-up liên quan **dữ liệu giám sát và cách tính capacity**; thời điểm thực thi rule còn chịu các điều kiện khác. Không suy luận rằng mọi rule luôn được phép scale lần nữa trong warm-up hoặc chắc chắn tất cả rule bị khóa suốt giai đoạn này.

**Simple scaling rule không có cùng tham số warm-up** như step/target tracking. Khi dùng simple rule, cần thiết kế cooldown, số kỳ alarm, health check và capacity buffer để bù.

### 4.3. Đo warm-up thực thay vì sao chép 300 giây

Một bài đo mẫu:

| Lần chạy | ECS Running | Spring Boot Ready | LB healthy | Metric ổn định |
| --- | ---: | ---: | ---: | ---: |
| Test A | 50 s | 142 s | 171 s | 218 s |
| Test B | 55 s | 158 s | 190 s | 247 s |
| Test C | 48 s | 151 s | 181 s | 236 s |

Các số liệu **hoàn toàn giả định** tính từ lúc bắt đầu cấp ECS. Từ đây nhóm có thể thử warm-up **270–300 giây**, rồi đánh giá nhiều lần boot hơn, nhiều zone và các giai đoạn tải khác nhau.

Các thành phần khiến warm-up thay đổi:

- Image quá lớn, container image pull hoặc package download từ Internet.
- Java class loading, JIT, GC, Spring Context và migration.
- RDS/Redis/OSS phản hồi chậm hoặc connection pool tạo quá nhiều kết nối cùng lúc.
- Thiếu IP/vSwitch capacity, ECS type thiếu stock ở zone được chọn.
- Health check LB phải xác nhận nhiều lần trước khi đánh dấu healthy.
- Secret fetching, IAM role hoặc endpoint mạng chưa sẵn sàng.

**Warm-up ngắn quá** đưa mẫu chưa ổn định vào tính toán. **Warm-up dài quá** giữ máy đã hữu ích ngoài các phép tính liên quan quá lâu. Chọn thời gian bằng baseline thực và kiểm thử.

### 4.4. Readiness khác warm-up và khác cooldown

| Cơ chế | Câu hỏi nó trả lời | Không đảm bảo điều gì? |
| --- | --- | --- |
| Spring Boot readiness | Máy đã sẵn sàng xử lý request chưa? | Không bảo đảm policy tính metric đúng |
| LB health check | Có thể chuyển traffic tới backend chưa? | Không xác định cooldown của scaling group |
| Instance warm-up | Có nên tính metric/capacity của instance mới chưa? | Không thay mã ứng dụng để nó boot nhanh hơn |
| Cooldown | Có nhận yêu cầu scaling mới từ CloudMonitor lúc này không? | Không chứng minh backend đã healthy |

Thiết kế đúng đòi hỏi kiểm soát **cả bốn**, tránh kỳ vọng một tham số đơn lẻ giải quyết mọi vấn đề.

## 5. Tại sao số lượng instance dao động?

### 5.1. Auto Scaling là bộ điều khiển có độ trễ

~~~mermaid
flowchart LR
    LOAD["Demand: RPS / jobs"] --> MEASURE["CloudMonitor metrics"]
    MEASURE --> POLICY["Scaling rule"]
    POLICY --> CHANGE["Create / remove ECS"]
    CHANGE --> CAP["Capacity có hiệu lực sau bootstrap"]
    CAP --> MEASURE
    DB["Database / Cache / Queue"] -. "Tác động tới tín hiệu" .-> MEASURE
~~~

Đầu vào của bộ điều khiển được quan sát **sau** khi trạng thái hệ thống thay đổi. Nếu cứ thấy CPU cao là thêm máy, trong khi những máy vừa thêm cần vài phút để phục vụ, controller có thể yêu cầu thêm tiếp khi chưa thấy kết quả của lần trước.

### 5.2. Nguyên nhân cần phân biệt

- **Threshold sát nhau:** scale-out CPU trên 60%, scale-in dưới 59%, dao động nhỏ đã đảo chiều.
- **Evaluation window ngắn:** chỉ một mẫu đã kích hoạt hoạt động.
- **Không loại metric warm-up:** máy mới chưa nhận tải làm CPU trung bình giảm ảo.
- **Scale-in quá gắt:** giảm nhiều ECS khiến tải dồn về các máy còn lại và scale-out lại.
- **Metric không phản ánh capacity:** tổng số request không giảm khi thêm ECS, hoặc DB đang là nút thắt.
- **Cold-start và healthcheck:** load balancer chưa khỏe; capacity tổng khác capacity đang phục vụ.
- **Nhiều policy xung đột:** target tracking CPU, simple alarm CPU và scheduled desired capacity cùng điều khiển group.
- **Metric thiếu, đến chậm hoặc chứa outlier:** quyết định dựa trên snapshot không ổn định.

Cần xem cả **số lượng ECS, healthy backend, CPU theo máy, RPS, p95/p99, queue lag và activity history** trên cùng timeline.

### 5.3. Hysteresis: tách ngưỡng tăng và giảm

**Hysteresis** dùng hai điều kiện đủ xa nhau để một thay đổi nhỏ không lập tức đảo chiều.

Ví dụ cho một group ECS thử nghiệm với **simple rules**:

~~~text
Scale-out:
  CPU trung bình >= 70% trong 3 kỳ liên tiếp, mỗi kỳ 60 giây
  -> Add 2 ECS

Scale-in:
  CPU trung bình <= 30% trong 12 kỳ liên tiếp, mỗi kỳ 60 giây
  -> Remove 1 ECS

Scaling group:
  MinSize = 2
  MaxSize = 10
  DefaultCooldown = 300 giây

Simple scaling rules:
  Add2: Cooldown = 300 giây
  Remove1: Cooldown = 600 giây
~~~

Đây là **ngưỡng minh họa**, không phải cấu hình tối ưu mặc định. Cooldown của Remove1 có thể cản alarm scale-out nếu spike tăng trở lại ngay sau scale-in; phải thử độ nhạy và phương án dự phòng.

### 5.4. Scale-out nhanh, scale-in thận trọng

Phần lớn API trực tuyến chịu thiệt hại khi thiếu capacity ngay lúc spike, trong khi giữ thêm một ECS trong một khoảng ngắn chủ yếu ảnh hưởng chi phí. Chiến lược thường thấy:

1. Tăng sớm khi có nhiều mẫu CPU/QPS thật sự cao.
2. Giảm chậm khi tải thấp đủ lâu và không còn backlog.
3. Bớt từng bước để tránh chuyển tải quá lớn sang máy còn lại.
4. Giữ **MinSize** cho hoạt động nền và HA.
5. Pre-scale theo lịch nếu giờ học/thi được dự báo trước.
6. Với các job dài, không giảm chỉ vì CPU thấp khi queue vẫn còn nhiệm vụ.

Đây là nguyên tắc thiết kế, không phải đảm bảo mọi ứng dụng cần cùng ngưỡng hoặc cùng số giây.

## 6. Chọn rule phù hợp để chống flapping

### 6.1. Simple và step scaling

**Simple scaling** phù hợp cho các thay đổi cụ thể: thêm hai ECS hoặc bớt một ECS. Có thể dùng cooldown group/rule và event-triggered tasks với số kỳ alarm.

**Step scaling** phù hợp khi mức tải khác nhau cần hành động khác nhau, ví dụ CPU 80–90% thêm 2 máy, trên 90% thêm 3 máy theo rule hợp lệ. Step scaling hỗ trợ warm-up để tránh đưa metric chưa ổn định vào quyết định.

Đừng lập rule mà **một lần tải vượt ngưỡng đã add 10 máy** khi chưa thử giới hạn DB/OSS. Cần khống chế MinSize/MaxSize, giá và tốc độ thay đổi.

### 6.2. Target tracking

Target tracking tự tính số lượng để giữ metric gần **TargetValue**, chẳng hạn CPU bình quân khoảng 50% hoặc ALB QPS per backend theo một target đã load-test.

Các tham số thường gặp:

| Tham số | Tác dụng |
| --- | --- |
| **TargetValue** | Giá trị mục tiêu của metric |
| **EstimatedInstanceWarmup** | Loại trừ instance mới khỏi metric/capacity theo rule |
| **ScaleOutEvaluationCount** | Số lần liên tiếp đạt điều kiện scale-out |
| **ScaleInEvaluationCount** | Số lần liên tiếp đạt điều kiện scale-in |
| **DisableScaleIn** | Có cho rule tự giảm instance không |
| **MinSize/MaxSize** | Ranh giới capacity do group quản lý |

Trong ví dụ tài liệu Alibaba Cloud, với mỗi kỳ giám sát 60 giây, scale-out dùng **3 kỳ** liên tiếp và scale-in dùng **15 kỳ** liên tiếp. Đó là ví dụ về cách ưu tiên tăng nhạy hơn giảm, không phải SLO hay thời gian mặc định bất biến của mọi region/metric.

Target tracking đã có logic ổn định riêng. Không tự thêm simple alarm trên cùng CPU để cố sửa sai số lượng instance nếu chưa xác định cách các controller tương tác.

### 6.3. Metric phải thay đổi khi capacity thay đổi

Metric hữu ích cho target tracking nên phản ánh **tải trên một đơn vị capacity**, ví dụ CPU bình quân của ECS hoặc ALB QPS per backend. Khi tải tổng giữ nguyên mà thêm ECS, metric trên mỗi backend thường giảm.

Nếu dùng **tổng request vào hệ thống** làm target mà không chia cho số worker, việc thêm ECS không làm tổng request giảm; controller khó suy ra tác động tăng capacity. Với queue worker, có thể dùng queue depth per worker khi nền tảng hỗ trợ metric tùy chỉnh phù hợp.

### 6.4. Predictive và scheduled scaling

Khi biết giờ thi bắt đầu lúc 08:00, nhóm có thể tăng capacity từ **07:50** hoặc mốc thực tế dựa trên thời gian boot, thay vì chờ CPU tăng đến 08:03 mới tạo máy.

Predictive scaling dựa trên tải lịch sử; tác dụng tốt hơn khi có chu kỳ rõ ràng và dữ liệu đủ. Nó không dự báo chính xác mọi sự kiện bất thường. Cần giới hạn chi phí, kiểm tra hoạt động dự báo và theo dõi SLO thực tế.

**Cooldown không tự chặn mọi scheduled action.** Vì vậy, scheduled scale-in và event-driven scale-out có thể xung đột nếu kế hoạch không có người sở hữu chung.

## 7. Tính nhu cầu capacity và thời gian phản ứng

### 7.1. Dự toán số ECS từ load test

Giả sử một ECS Spring Boot đạt **120 request/giây** ở SLO mong muốn trong bài thử, tải peak cần **600 request/giây**. Nhóm dự định dùng tối đa **70% năng lực đã kiểm thử** cho headroom:

~~~text
Required ECS =
  ceil(Peak RPS / (RPS per ECS at tested SLO × target utilization))

= ceil(600 / (120 × 0.70))
= ceil(7.142857...)
= 8 ECS
~~~

Kết quả **8 ECS** là tính toán trên giả định, không phải chỉ dẫn chọn máy Alibaba Cloud. Cần xác minh lại với các loại request, kích thước payload, instance family, JVM GC, RDS connections, phân bố tải và khả năng của load balancer.

### 7.2. Vì sao tăng MaxSize chưa đủ?

Giả sử nhóm có 2 máy nền, spike tăng từ 150 lên 600 RPS trong 30 giây nhưng cấp máy và khởi động Spring Boot cần 4 phút. Kể cả MaxSize là 20, **capacity cần thiết chưa xuất hiện ngay**.

Thời gian từ spike đến backend có ích có thể gồm:

~~~text
T_effective_capacity ~
  monitor sampling + consecutive evaluation
  + scaling queue + ECS provisioning
  + user-data / JVM bootstrap
  + LB health checks
  + application stabilization
~~~

Các thành phần có thể chồng lấn và thay đổi theo tải; công thức là khung phân tích, không phải phép cộng SLA chính thức.

Những biện pháp thực tế:

- Giữ base capacity đủ xử lý burst trong thời gian boot.
- Dùng scheduled/predictive pre-scaling khi biết giờ cao điểm.
- Giảm bootstrap: image chuẩn, dependency sẵn có, khởi động Spring Boot gọn.
- Dùng CDN/OSS cho tệp tĩnh để giảm tải CPU/IO trên ECS.
- Tránh database bottleneck; cache hoặc batch khi phù hợp.
- Bảo đảm quota, vSwitch IP và stock ECS ở zone đủ dùng.

### 7.3. SLO của ứng dụng mới là mục tiêu

Một group có CPU 45% nhưng p99 HTTP 1.500 ms vẫn có thể gặp vấn đề:

- DB bị lock hoặc thiếu connection.
- Một số ECS quá nóng do phân phối request lệch.
- Hệ thống chờ OSS/API ngoài nhiều lần.
- GC pause, thread pool queue hay quá nhiều retry.
- Một backend mới được đưa vào LB nhưng chưa đủ warm-up.

Do đó, cần theo dõi CPU **và** ALB QPS, healthy backend, p95/p99, 5xx, connection pool, queue lag và downstream latency.

## 8. Thiết kế Spring Boot để tăng/giảm ECS an toàn

### 8.1. Bootstrap có thể lặp lại và quan sát được

Một instance mới cần được khởi tạo giống instance cũ: cùng image/build, cấu hình môi trường và quyền RAM. User data phải **idempotent**, có timeout, không làm lộ AccessKey và không thực hiện database migration phá vỡ tương thích một cách tự động từ mọi máy.

Tối ưu:

- Không tải dependencies khổng lồ từ Internet mỗi lần boot.
- Sử dụng instance RAM role khi cần truy cập OSS/secret thay vì hard-code khóa.
- Có retry theo giới hạn cho dependency khi startup, không retry vô hạn.
- Ghi log mốc: ECS boot, JVM start, Spring Context ready, LB healthy.
- Bật CloudMonitor và agent theo cấu hình phù hợp.
- Thiết kế session không phụ thuộc duy nhất vào bộ nhớ một ECS.

### 8.2. Readiness và graceful shutdown

Ví dụ cấu hình Spring Boot minh họa:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true

server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Với Spring Boot Actuator và phiên bản hỗ trợ, các đường health probe thường gồm:

~~~text
/actuator/health/liveness
/actuator/health/readiness
~~~

Cần kiểm tra cấu hình expose, security filter và health groups của phiên bản thực tế. **Không mở toàn bộ Actuator cho Internet**. Readiness nên phản ánh khả năng nhận request nhưng tránh phụ thuộc những dịch vụ không quan trọng đến mức tất cả instance đồng loạt bị loại khỏi LB.

**Readiness không thay Instance Warmup Time:** một ECS có thể được LB đưa vào phục vụ trong khi metric vẫn nằm ngoài phép tính warm-up của scaling rule.

### 8.3. Graceful scale-in với lifecycle hook

~~~mermaid
sequenceDiagram
    participant AS as Auto Scaling
    participant Hook as Lifecycle Hook
    participant LB as Load Balancer
    participant App as Spring Boot ECS
    participant Q as Queue / Storage
    AS->>Hook: Activity scale-in tới pha chờ
    Hook->>LB: Drain / ngừng gửi request mới
    LB-->>App: Không phân phối phiên mới khi hoàn tất drain
    App->>App: Hoàn tất request / transaction
    App->>Q: Ack hoặc checkpoint công việc
    Hook-->>AS: Complete hook / timeout theo cấu hình
    AS->>App: Reclaim instance
~~~

Lifecycle hook **không tự thực hiện drain**; cần tích hợp thao tác, callback/heartbeat và thời gian chờ theo cơ chế sản phẩm. Nếu có request lâu, websocket, job dài hoặc multipart upload, phải thiết kế reconnect, idempotency hoặc checkpoint.

Tài liệu Alibaba Cloud cảnh báo rằng **trực tiếp dừng, xóa hoặc remove instance** không kích hoạt lifecycle hook như workflow scale-in do scaling group quản lý. Hãy thử đúng con đường điều phối sẽ dùng ở production.

### 8.4. Tránh tạo lỗi mới khi scale-in

- Chỉ giảm nếu các ECS còn lại có đủ healthy capacity.
- Kiểm tra queue backlog, in-flight HTTP request và RDS connections.
- Dùng chính sách loại bỏ instance cân nhắc zone balancing và tài nguyên đặc biệt.
- Không giữ trạng thái quan trọng chỉ trong RAM ECS bị thu hồi.
- Khi một ECS được scale-in, ghi lại ứng dụng đã drain xong hay chưa.
- Nếu scale-in kéo theo HTTP 502/503 hoặc mất job, ưu tiên sửa lifecycle trước khi giảm cooldown.

## 9. Hai cấu hình thực hành: chọn một, không trộn lẫn

### 9.1. Phương án A: simple rules để khảo sát cooldown

| Mục | Giá trị giả định |
| --- | --- |
| Scaling group | learning-api-asg |
| MinSize / MaxSize | 2 / 10 ECS |
| DefaultCooldown | 300 giây |
| Scale-out alarm | CPU ≥ 70%, 3 kỳ liên tiếp, mỗi kỳ 60 giây |
| Rule tăng | Add 2 ECS; Cooldown 300 giây |
| Scale-in alarm | CPU ≤ 30%, 12 kỳ liên tiếp, mỗi kỳ 60 giây |
| Rule giảm | Remove 1 ECS; Cooldown 600 giây |
| Health | Spring Boot readiness + load balancer health |
| Scale-in | Lifecycle hook/drain được kiểm thử |

Ví dụ sau khi rule Add2 hoàn tất lúc 14:04:

~~~text
14:00 CPU tăng và bắt đầu được CloudMonitor ghi nhận.
14:03 Alarm đủ điều kiện, gọi rule Add2.
14:04 Scaling activity hoàn tất, cooldown 300s bắt đầu.
14:06 CPU còn cao, yêu cầu alarm tiếp theo có thể bị từ chối.
14:09 Hết cooldown, alarm mới có thể được xem xét.
14:20 CPU thấp đủ lâu, rule Remove1 có thể được kích hoạt.
14:21 Activity giảm hoàn tất, cooldown 600s bắt đầu.
~~~

Các mốc hoàn toàn **minh họa**. Cooldown đặc thù của Remove1 có thể khiến scale-out do CloudMonitor chậm khi tải quay lại sớm. Đây là đánh đổi cần đo.

Simple rule không có tham số EstimatedInstanceWarmup cùng kiểu; vẫn phải đo thời gian bootstrap để đặt alarm windows, cooldown và MinSize hợp lý.

### 9.2. Phương án B: target tracking với warm-up

| Mục | Giá trị giả định |
| --- | --- |
| Scaling group | ECS group 2–10 instance, tích hợp LB |
| Metric | Average CPU Utilization |
| TargetValue | 50% |
| EstimatedInstanceWarmup | 300 giây |
| ScaleOutEvaluationCount | 3 |
| ScaleInEvaluationCount | 15 |
| DisableScaleIn | false sau khi đã kiểm thử graceful drain |
| Health | Readiness + LB health |
| Bảo vệ scale-in | MinSize, removal policy, lifecycle hook |

Target tracking **tự tính số máy**, không cố định cứ trên 50% là thêm một máy. Nếu hệ thống I/O-bound, cân nhắc ALB QPS/backend hoặc metric tùy chỉnh có ý nghĩa, thay vì CPU.

**Không đồng thời bật các simple alarms ở phương án A để điều khiển cùng CPU** khi thử phương án B. Trộn rule khiến khó xác định nguyên nhân một scaling activity.

### 9.3. Bản ghi thiết kế không phải cấu hình API

~~~yaml
# YAML ghi nhận lựa chọn trong bài tập, KHÔNG phải API schema.
lab:
  workload: "spring-boot-learning-api"
  scalingGroup:
    minimum: 2
    maximum: 10
    zones: ["zone-a", "zone-b"]
  targetTracking:
    metric: "CpuUtilization"
    targetValuePercent: 50
    estimatedInstanceWarmupSeconds: 300
    scaleOutEvaluationCount: 3
    scaleInEvaluationCount: 15
  app:
    readiness: "/actuator/health/readiness"
    ramRoleRequired: true
    gracefulDrainRequired: true
  acceptance:
    p95LatencyMsMax: 300
    http5xxPercentMax: 1
    repeatedCountFlapping: false
~~~

Tất cả con số và SLO là **giả định cho bài lab**, không phải mặc định của Alibaba Cloud.

## 10. Bài thực hành: đo warm-up, kiểm tra scale-out và scale-in

### 10.1. Chuẩn bị môi trường

Tạo môi trường thử nghiệm với:

1. ECS-type scaling group và vSwitch ít nhất hai zone nếu mong muốn kiểm chứng HA.
2. Launch template có image Spring Boot, Security Group, RAM instance role và cấu hình hợp lệ.
3. Load balancer/server group với health check tới readiness.
4. CloudMonitor metric và trang scaling activity history.
5. Một máy tạo tải đã được phê duyệt, có giới hạn request rate và guardrail dừng khi lỗi nhiều.
6. Quan sát Spring Boot p95/p99, CPU, HTTP 5xx, LB healthy backend và database.

Không chạy stress test gây tác động ngoài phạm vi cho phép hoặc để scale group vượt ngân sách thử nghiệm.

### 10.2. Đo thời gian máy mới đạt sức phục vụ

Ghi các mốc cho từng ECS:

~~~text
t0 = Activity bắt đầu tạo ECS
t1 = ECS Running
t2 = Spring Boot startup completed
t3 = readiness trả HTTP 200
t4 = Load balancer target healthy
t5 = CPU/QPS/latency ổn định dưới tải bình thường
~~~

Dữ liệu ví dụ:

| Test | t3 tính từ t0 | t4 tính từ t0 | t5 tính từ t0 |
| --- | ---: | ---: | ---: |
| 1 | 140 s | 175 s | 220 s |
| 2 | 156 s | 192 s | 247 s |
| 3 | 148 s | 180 s | 233 s |

**Số liệu giả lập** chỉ cho thấy cách ước lượng warm-up quanh 270–300 giây. Một hệ thống production cần nhiều lần thử hơn, gồm trạng thái cache lạnh, zone khác, instance type khác và tải thực tế.

### 10.3. Tạo scaling rule trên Alibaba Cloud

Các bước chung theo console:

1. Vào **Auto Scaling → Scaling Groups**, chọn region và ECS group.
2. Kiểm tra MinSize, MaxSize, vSwitch/zone, launch template và LB liên kết.
3. Vào **Scaling Rules and Tasks → Scaling Rules → Create Scaling Rule**.
4. Chọn **simple** hoặc **target tracking** theo phương án đã định.
5. Với simple, cấu hình rule tăng/giảm, CloudMonitor event-triggered tasks và cooldown.
6. Với target tracking, cấu hình target metric, warm-up, số kỳ scale-out/scale-in và Disable Scale-in.
7. Ghi lại rule ID, ngày thay đổi, người thao tác và phương án rollback.
8. Kiểm tra đủ quota/IP; kiểm tra RAM role và health của ECS được tạo từ launch template.

Giao diện, giới hạn và tên trường có thể đổi; cần xác nhận theo phiên bản sản phẩm. Không sửa ranh giới Min/Max hoặc chạy scheduled tasks xen giữa một bài đo nếu không ghi nhận, vì các thao tác này có thể vượt qua cooldown.

### 10.4. Hồ sơ tải thử nghiệm

~~~text
Phase A: 10 phút tải nền, không dự kiến tăng máy.
Phase B: 15 phút tăng dần tới gần giới hạn đang phục vụ.
Phase C: 10 phút dao động quanh target để quan sát hysteresis.
Phase D: 15 phút giảm và giữ tải thấp để kiểm tra scale-in.
Phase E: Tăng đột ngột sau một hoạt động scale-in.
Phase F: Giảm về tải nền, xác nhận số máy không dưới MinSize.
~~~

Thu thập theo phút hoặc độ phân giải phù hợp:

- Request rate, concurrency, error rate, p95/p99 latency.
- CPU theo từng instance, memory, GC, queue backlog.
- Tổng ECS, ECS Running, ECS đang warm-up, backend healthy.
- Scaling activity ID, nguyên nhân, trạng thái, thời gian hoàn tất.
- Thời điểm CloudMonitor event bị từ chối do cooldown, nếu có.
- Thời gian bootstrap/readiness và tính sẵn sàng sau scale-in.

### 10.5. Đánh giá hành vi bằng timeline

| Thời điểm | Số ECS | Trạng thái tải | Nội dung cần đối chiếu |
| --- | ---: | --- | --- |
| 09:00 | 2 | Nền | Đáp ứng SLO ở MinSize? |
| 09:10 | 2 | Tăng | Đã đủ kỳ alarm chưa? |
| 09:13 | 2 healthy, 2 warming | Cao | Backend mới đã nhận traffic chưa? |
| 09:17 | 4 healthy | Cao | Metric bình quân đã ổn định chưa? |
| 09:35 | 4 | Giảm | Scale-in có bị kích hoạt quá sớm? |
| 09:50 | 3 hoặc 4 | Thấp kéo dài | Lifecycle drain và 5xx thế nào? |
| 10:00 | 3 hoặc 4 | Tăng lại | Cooldown sau scale-in có cản phản ứng? |

Bảng là **ví dụ**, không phải lịch dự kiến chính xác; thay bằng thời gian thật từ activity history.

### 10.6. Kiểm tra graceful scale-in

Tạo vài request hoặc job thử nghiệm có thời lượng kiểm soát, cho rule giảm capacity trong môi trường riêng, sau đó xác minh:

- LB ngừng chuyển request mới tới instance bị rút theo cơ chế được thiết lập.
- Request đang chạy được hoàn tất hoặc xử lý lại đúng ngữ nghĩa.
- Lifecycle hook không treo, có timeout và hoàn tất theo quy trình.
- HTTP 502/503 không tăng đột biến.
- Các ECS còn lại vẫn healthy và đủ khả năng đáp ứng tải.
- Không xóa mất session/job/transaction chưa có checkpoint.

## 11. Đo hiện tượng flapping thay vì phỏng đoán

### 11.1. Các metric vận hành

| Metric | Tại sao hữu ích |
| --- | --- |
| Scaling activities mỗi giờ | Phát hiện quá nhiều lần thay đổi |
| Direction reversals trong cửa sổ T | Phát hiện add rồi remove liên tục |
| Average instance lifetime | Máy có sống quá ngắn để hữu ích không |
| Time-to-ready p95 | Có khớp tham số warm-up không |
| Active/desired/healthy instance count | Năng lực thật có khác capacity đã yêu cầu không |
| Event-triggered requests rejected | Cooldown có đang che spike mới không |
| Scale-in drain duration | Instance có được rút an toàn không |
| HTTP p95/p99, 5xx | Người dùng có hưởng lợi từ scaling không |
| Queue lag, DB latency | Bottleneck có phải ở downstream không |
| Instance-hours / successful request | Có tăng chi phí nhưng không tăng giá trị phục vụ không |

Ví dụ các activity:

~~~text
09:10 +2 ECS
09:16 -2 ECS
09:23 +2 ECS
09:30 -2 ECS

=> 3 lần đổi chiều liên tiếp trong 20 phút.
~~~

Đây là dấu hiệu để điều tra, **chưa đủ để kết luận policy sai** nếu workload thật sự thay đổi. Cần xem demand, error, capacity và thời gian warm-up cùng với activity.

### 11.2. Cảnh báo thực tế

- CloudMonitor không có đủ metric hoặc ECS warm-up quá dài.
- CPU/group metric có biến động lớn so với các ECS riêng lẻ.
- Backend healthy count thấp hơn số ECS Running trong thời gian dài.
- Scaling activities thất bại do quota, hết IP vSwitch hoặc thiếu instance stock.
- Nhiều lần scale-in khiến 5xx/p99 tăng.
- Có nhiều event-triggered requests bị chặn trong một spike thật.
- Cloud costs vượt ngân sách do capacity tăng mà không giảm sau tải.

Tất cả ngưỡng phải dựa trên **baseline và SLO thực tế**, không sao chép từ bài học thành policy production.

## 12. Chẩn đoán và sửa đúng nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Vừa thêm đã bớt ECS | Ngưỡng sát nhau, cửa sổ đánh giá ngắn | Hysteresis, giảm chậm, review triggers |
| CPU trung bình giảm ngay khi máy vừa Running | Instance mới chưa phục vụ tải nhưng đã vào metric | Warm-up cho step/target tracking, xem launch/readiness |
| Số ECS liên tục tăng nhưng QPS đứng yên | DB/OSS/API ngoài bị giới hạn, bottleneck không ở ECS | Trace, DB pool, retry, circuit breaker |
| Scale-out chậm khi có spike mới | Cooldown chặn alarm hoặc chưa đủ sample | Xem activity history, giảm thời gian điều khiển có kiểm thử |
| Scale-out activity thất bại | Hết quota/stock ECS, thiếu IP, image/user data lỗi | Kiểm tra vSwitch, template, quota và events |
| Tăng 502/503 ngay sau scale-in | Không drain request, LB/backend bị rút quá nhanh | Lifecycle hook, graceful shutdown, deregistration |
| Target tracking giữ sai mục tiêu | Metric không tỉ lệ với capacity hoặc chưa đủ dữ liệu | Chọn metric đúng, kiểm tra warm-up/evaluation |
| CPU thấp nhưng latency cao | DB lock, GC, downstream timeout | Profiling và tracing, không scale-in vội |
| Scheduled task đảo ngược CloudMonitor | Hai controller thay đổi capacity trái chiều | Quy định policy owner, lịch và ranh giới |
| Máy mới hay lỗi OSS AccessDenied | Launch template thiếu RAM role/quyền | Sửa IAM/role, không mở quyền admin |
| Một zone luôn bị rút hết máy | Removal policy/zone priority thiếu cân bằng | Review zone distribution policy |
| Chi phí tăng nhưng p95 vẫn xấu | Scale ECS không cải thiện bottleneck | Tối ưu app/DB, cache/CDN, capacity sizing |

**Quy trình điều tra:** xác định khoảng flapping → đọc scaling activity/event history → kiểm tra manual/scheduled/API actions → so sánh Running, Warming, Healthy và desired → xem CPU/QPS/p99/DB/queue → thay một yếu tố → chạy lại cùng profile tải → ghi bằng chứng và rollback nếu xấu hơn.

### 12.1. Những biện pháp dễ phản tác dụng

**Đặt cooldown thật dài.** Có thể giảm số activity nhưng kéo dài thiếu capacity khi tải đột biến.

**Đặt warm-up bằng 0.** Máy chưa sẵn sàng vẫn có thể ảnh hưởng metric/capacity theo chính sách.

**Nâng MaxSize không giới hạn.** Nếu bottleneck ở RDS, chỉ làm nhiều ECS cùng chờ và tăng chi phí.

**Tắt health check.** Load balancer có thể gửi request cho backend chưa ready.

**Xóa máy trực tiếp thay vì scale-in theo quy trình.** Có thể bỏ qua lifecycle hook và làm mất job.

**Tạo nhiều rule CPU giống nhau.** Nhiều controller cạnh tranh gây khó truy vết.

**Hạ MinSize xuống 0 cho API luôn trực tuyến mà không có thiết kế scale-from-zero.** Có thể khiến người học không được phục vụ khi cold start.

## 13. Khả dụng, bảo mật và chi phí

### 13.1. Thiết kế MinSize với HA

MinSize cần xem xét:

- Số máy tối thiểu để phục vụ tải nền và chịu lỗi instance.
- Nhiều zone, cân bằng load balancer và sức khỏe backend.
- Khả năng hấp thụ spike trong thời gian thêm máy chưa sẵn sàng.
- Nhu cầu database connection và giới hạn downstream.
- Ngân sách compute, disk, NAT/EIP, load balancer, metric và log.

Giữ hai ECS ở hai zone thường là **điểm khởi đầu cho bài tập HA**, không bảo đảm toàn hệ thống HA nếu RDS, DNS, LB hay data layer vẫn có một điểm lỗi duy nhất.

### 13.2. Tính instance-hours

Giả sử giữ **4 ECS nền trong 30 ngày** và **thêm 4 ECS trong 2 giờ/ngày**:

~~~text
Baseline instance-hours = 4 × 24 × 30 = 2.880
Extra instance-hours = 4 × 2 × 30 = 240

Tổng mô hình = 3.120 instance-hours
~~~

Đây là **mô hình số giờ**, chưa phải hóa đơn và chưa tính phương thức billing, disk, network, RDS, LB và log. Một số lượt scale-out/in liên tục có thể làm phát sinh thêm chi phí mà không cải thiện request success rate.

Tiết kiệm chi phí phải so với **SLO, tỷ lệ lỗi, instance-hours và workload hữu ích**, không chỉ đếm ECS ít hơn.

### 13.3. Bảo mật mỗi ECS mới

Mọi instance được Auto Scaling tạo phải có:

- VPC/vSwitch, Security Group cho phép đúng luồng LB → Spring Boot.
- Instance RAM role tối thiểu cho OSS/secret/cloud APIs.
- Image đã bảo trì và user data không chứa secret.
- Readiness/metrics/logs, kết nối RDS private và chính sách TLS phù hợp.
- Không tự động mở EIP/SSH công cộng chỉ vì instance được tạo động.

Nếu một backend mới bị lỗi quyền OSS, route DB hoặc DNS, thêm máy nhiều hơn chỉ làm tăng tỷ lệ backend lỗi. Cần đưa khả năng **xử lý nghiệp vụ** vào readiness và kiểm thử launch template.

## 14. Checklist triển khai và câu hỏi ôn tập

### 14.1. Checklist trước khi bật Auto Scaling trong production

- [ ] Group có MinSize/MaxSize, vSwitch/zone, quota và ngân sách phù hợp.
- [ ] Launch template gắn đúng image, Security Group, RAM role và disk.
- [ ] Đã đo time-to-running, readiness, LB healthy và metric ổn định từ nhiều lần boot.
- [ ] Đã phân biệt rõ cooldown group/simple rule và warm-up step/target tracking.
- [ ] Không hiểu cooldown là ngăn mọi manual/scheduled/API action.
- [ ] Metric có tương quan với tải trên mỗi instance hoặc có logic phù hợp.
- [ ] Scale-out không bị kích hoạt vì một điểm dữ liệu nhiễu.
- [ ] Scale-in chậm hơn, có evaluation window, MinSize và graceful drain.
- [ ] Nếu dùng target tracking, đã kiểm tra warm-up và scale-out/scale-in evaluation counts.
- [ ] Không có nhiều controller cùng điều khiển một metric với mục tiêu trái nhau.
- [ ] Spring Boot Actuator readiness được bảo vệ và LB health đúng chức năng.
- [ ] Lifecycle hook và timeout hoàn tất đã được thử bằng request/job có kiểm soát.
- [ ] Đã thử tải tăng nhanh, giảm chậm, dao động quanh target và tải tăng lại sau scale-in.
- [ ] Đã thử lỗi một ECS/zone trong phạm vi được phép; healthy backend còn đạt SLO.
- [ ] Dashboard có activity history, warming/healthy count, p95/p99 và chi phí.
- [ ] Có runbook để sửa policy và rollback khi scaling gây lỗi.

### 14.2. Câu hỏi tự đánh giá

1. Cooldown khác Instance Warmup Time ở phạm vi và mục tiêu nào?
2. Trong Alibaba Cloud, cooldown chặn nguồn yêu cầu scale nào? Manual và scheduled actions có bị chặn giống vậy không?
3. Khi nào bộ đếm cooldown bắt đầu sau scaling activity có thay đổi số máy?
4. Vì sao ECS Running chưa đủ để bắt đầu nhận HTTP traffic?
5. Vì sao warm-up quá dài có thể làm tính toán capacity sai như warm-up quá ngắn?
6. Simple scaling và target tracking khác nhau như thế nào?
7. Hysteresis với CPU scale-out 70% và scale-in 30% giúp giảm rủi ro gì?
8. Vì sao cần nhiều kỳ tải thấp liên tiếp trước khi scale-in?
9. Lifecycle hook bảo vệ request/job ra sao và vì sao direct stop/delete không tương đương?
10. Nếu CPU 40% nhưng API p99 tăng mạnh, có nên scale-in không?
11. Peak 600 RPS, mỗi ECS 120 RPS và chỉ dùng 70% năng lực kiểm thử: cần bao nhiêu ECS?
12. Tại sao lên lịch thêm ECS trước giờ học có thể cần thiết dù đã bật Auto Scaling?
13. Làm thế nào phát hiện flapping từ activity history?
14. Cooldown dài sau scale-in có thể gây rủi ro gì khi spike xảy ra ngay sau đó?
15. Tại sao đo chi phí ECS mà không đo số request phục vụ thành công là thiếu sót?

**Gợi ý trả lời:** (1) Cooldown giới hạn alarm-triggered activities; warm-up loại dữ liệu/capacity chưa ổn định trong rule hỗ trợ. (2) CloudMonitor event-triggered requests bị chặn theo cơ chế cooldown; manual/scheduled không bị chặn giống vậy. (3) Sau khi instance cuối được thêm/bớt thành công trong activity thay đổi count. (4) JVM, app dependency và LB health có thể chưa sẵn sàng. (5) Quá ngắn dùng metric nhiễu; quá dài giữ machine hữu ích ngoài phép tính liên quan. (6) Simple điều chỉnh số xác định, target tracking điều khiển gần mục tiêu metric. (7) Tránh đảo chiều vì nhiễu nhỏ. (8) Tránh cắt capacity khi tải chỉ tạm giảm. (9) Hook tạo thời gian drain; direct operation có thể bỏ qua workflow. (10) Không, phải kiểm tra bottleneck downstream và request latency. (11) 8 ECS. (12) Cần thời gian cấp và bootstrap trước khi có năng lực. (13) Đếm direction reversals, tuổi ECS và đối chiếu tải. (14) Event-triggered scale-out có thể chậm. (15) Tiết kiệm phải gắn với throughput, SLO và error rate.

## 15. Tài liệu Alibaba Cloud để đối chiếu

Tài liệu kỹ thuật và giao diện sản phẩm có thể thay đổi; kiểm tra đúng loại scaling group, region và phiên bản khi triển khai:

- [Auto Scaling: Cooldown period](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/cooldown-period) — cooldown, phạm vi CloudMonitor, ưu tiên group/rule, thời điểm bắt đầu và ngoại lệ manual/scheduled.
- [Auto Scaling: Target tracking scaling rules](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/target-tracking-scaling-rules) — warm-up, metric, evaluation count và xử lý dao động.
- [Auto Scaling: Configure scaling rules](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-scaling-rules) — simple, step, target tracking và predictive.
- [Auto Scaling: Scaling rules overview](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview-2) — các loại rule và giới hạn.
- [Auto Scaling: Scale-in guide](https://www.alibabacloud.com/help/en/auto-scaling/use-cases/scale-in-guide) — MinSize, giám sát, instance removal policy và lifecycle hook.
- [Auto Scaling: Scaling activities](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview) — workflow ECS scaling activity.
- [CreateScalingRule API](https://www.alibabacloud.com/help/en/auto-scaling/developer-reference/api-ess-2014-08-28-createscalingrule) — phân biệt Cooldown và EstimatedInstanceWarmup, evaluation count.
- [Custom target tracking based on multiple metrics](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/custom-target-tracking-scaling-rule) — thiết kế metric queue per worker và phân bổ capacity.

**Cooldown, warm-up và xử lý dao động số lượng instance** là một bài toán điều khiển có phản hồi và độ trễ, không chỉ là lựa chọn một số giây trong console. Thiết kế tốt phải chứng minh được ECS mới phục vụ thật sự, scale-in không làm mất request, p95/p99 và tỷ lệ lỗi đạt mục tiêu, đồng thời chi phí tăng giảm theo giá trị workload trên Alibaba Cloud.
