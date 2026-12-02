# CloudMonitor và giám sát tài nguyên Alibaba Cloud

> **Chương:** Quan sát hệ thống  
> **Phạm vi:** Alibaba Cloud (CLOUD_PROVIDERS_ALIBABA) — theo dõi tài nguyên, phát hiện bất thường, gửi cảnh báo và điều tra sự cố trong hệ thống triển khai trên Alibaba Cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của **CloudMonitor (CMS)** trong giám sát ECS, cơ sở dữ liệu, mạng, lưu trữ và các dịch vụ được hỗ trợ trên Alibaba Cloud.
2. Phân biệt giám sát **dịch vụ đám mây**, giám sát **hệ điều hành qua CloudMonitor agent**, giám sát **sự kiện**, kiểm tra **tính sẵn sàng từ bên ngoài** và giám sát ứng dụng.
3. Đọc đúng một chuỗi số liệu theo **metric, dimension, statistic, period** và thời gian; nhận biết tình huống thiếu dữ liệu.
4. Tạo một quy tắc cảnh báo có phạm vi, ngưỡng, số chu kỳ liên tiếp, mức độ ưu tiên và nhóm nhận phù hợp; kiểm chứng đường đi của thông báo.
5. Sử dụng dashboard, application group, event subscription và dữ liệu từ dịch vụ liên quan để khoanh vùng lỗi.
6. Nhận biết khi nào cần kết hợp Cloud Monitor 2.0, Simple Log Service (SLS) và Application Real-Time Monitoring Service (ARMS).

Trong lộ trình xây dựng và vận hành ứng dụng trên Alibaba Cloud, CloudMonitor là lớp quan sát hạ tầng giúp người vận hành trả lời ba câu hỏi: **tài nguyên hiện hoạt động ra sao, khi nào cần phản ứng, và dấu hiệu nào giúp điều tra nguyên nhân**. Số liệu hạ tầng là đầu vào quan trọng nhưng chưa đủ để kết luận trải nghiệm người dùng có tốt hay không.

## 2. CloudMonitor giải quyết vấn đề gì?

Giả sử một ứng dụng bán hàng dùng ECS chạy Spring Boot, ApsaraDB RDS lưu dữ liệu, Object Storage Service (OSS) chứa ảnh và một bộ cân bằng tải phục vụ lưu lượng web. Trong giờ cao điểm, khách báo thanh toán chậm. Nếu chỉ đăng nhập từng máy để xem CPU, đội vận hành dễ bỏ qua nghẽn kết nối cơ sở dữ liệu, lỗi ở đường truyền hoặc tỷ lệ HTTP 5xx tăng.

CloudMonitor tập hợp các **metric (số liệu theo thời gian)** của dịch vụ được hỗ trợ, cung cấp biểu đồ, quy tắc cảnh báo và kênh thông báo. Nó cũng có khả năng theo dõi hệ điều hành bằng agent, quản lý nhóm tài nguyên và xử lý sự kiện. Theo tài liệu Alibaba Cloud, giám sát dịch vụ đám mây có thể tự phát hiện tài nguyên thuộc tài khoản, song **metric hiện có thay đổi tùy loại dịch vụ, vùng và cấu hình**.

Một luồng xử lý điển hình:

~~~mermaid
flowchart LR
    A["ECS và CloudMonitor agent"] --> C["CloudMonitor / CMS"]
    B["RDS, SLB, OSS và tài nguyên hỗ trợ"] --> C
    C --> D["Biểu đồ / dashboard"]
    C --> E["Quy tắc cảnh báo"]
    E --> F["Nhóm nhận / webhook / event subscription"]
    C --> G["Cloud Monitor 2.0"]
    H["SLS: logs"] --> G
    I["ARMS: APM / traces"] --> G
~~~

**Phân biệt các lớp quan sát:**

| Lớp | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Metrics hạ tầng | Tài nguyên có quá tải hay hết dung lượng không? | CPU ECS, dung lượng RDS, kết nối, băng thông |
| Sự kiện | Có thay đổi hoặc sự cố được dịch vụ ghi nhận không? | Sự kiện bảo trì, thay đổi trạng thái tài nguyên |
| Kiểm tra bên ngoài | Người truy cập từ mạng Internet còn tới được dịch vụ không? | HTTP/HTTPS site monitoring, độ trễ, khả dụng |
| Logs | Điều gì đã xảy ra trong một thao tác? | Log ứng dụng, log truy cập, lỗi SQL |
| Traces/APM | Request chậm tại dịch vụ hoặc lời gọi nào? | Chuỗi gọi API, thời gian truy vấn DB |

CloudMonitor tập trung mạnh vào giám sát tài nguyên và cảnh báo; truy vết luồng request và phân tích log chuyên sâu thường cần ARMS/SLS hoặc trải nghiệm hợp nhất của Cloud Monitor 2.0.

## 3. Hiểu đúng dữ liệu giám sát

### 3.1. Metric, dimension, statistic và period

- **Metric:** đại lượng định lượng theo thời gian, ví dụ tỷ lệ CPU, số kết nối hoặc lưu lượng mạng.
- **Dimension:** nhãn xác định đối tượng đo, ví dụ instance ID, region hoặc một cổng/thiết bị, tùy metric. Hai chuỗi có metric cùng tên nhưng dimension khác nhau đại diện cho các đối tượng khác nhau.
- **Statistic:** phương pháp tổng hợp dữ liệu trong một chu kỳ, ví dụ Average, Maximum, Minimum hoặc Sum nếu metric hỗ trợ.
- **Period:** khoảng thời gian tổng hợp một điểm dữ liệu, ví dụ 60 giây hoặc 300 giây khi metric cho phép.
- **Timestamp:** thời điểm của điểm đo; cần kiểm tra múi giờ và khoảng thời gian khi đối chiếu với sự cố ứng dụng.

Ví dụ: CPU ECS có số liệu **Average = 45%** trong một phút nhưng **Maximum = 96%**. Hai giá trị không mâu thuẫn: máy có thể tăng tải đột ngột rồi giảm. Với cảnh báo thiếu năng lực xử lý, lựa chọn Average hay Maximum thay đổi đáng kể độ nhạy và số lần báo giả.

**Đừng đánh đồng “không có điểm dữ liệu” với “giá trị bằng 0”.** Một khoảng trống có thể do agent ngừng, máy không liên lạc được, quyền truy cập, metric không được hỗ trợ hoặc chậm thu thập. Quy tắc cần có cách xử lý thiếu dữ liệu phù hợp với rủi ro kinh doanh.

### 3.2. Các nhóm chỉ số đáng theo dõi

| Thành phần | Dấu hiệu hữu ích | Cách diễn giải và giới hạn |
| --- | --- | --- |
| **ECS** | CPU, network in/out, trạng thái instance | CPU cao liên tục có thể báo thiếu năng lực; vẫn cần xem lưu lượng và tác vụ đang chạy |
| **Hệ điều hành ECS** | Memory, phân vùng đĩa, load, tiến trình | Thường cần CloudMonitor agent; metric từ agent và từ hạ tầng có thể khác nhau |
| **ApsaraDB RDS** | CPU, dung lượng, số kết nối, I/O hoặc độ trễ nếu hỗ trợ | Kết nối tăng không tự động chứng minh lỗi DB; cần đối chiếu slow query và tải ứng dụng |
| **SLB (ALB/CLB/NLB theo dịch vụ)** | Lưu lượng, kết nối, tỷ lệ lỗi, backend health nếu hỗ trợ | Xem đúng loại cân bằng tải và cấp metric; lỗi 5xx có thể xuất phát từ backend |
| **OSS** | Số request, traffic, lỗi truy cập và độ trễ theo metric có sẵn | Phân biệt lỗi xác thực/quyền với nghẽn hạ tầng |
| **Mạng/EIP** | Băng thông, lưu lượng, tình trạng kết nối | Đối chiếu giới hạn cấu hình và mẫu traffic trước khi mở rộng |
| **ACK/container hoặc ứng dụng** | CPU/memory pod, restart, tỷ lệ lỗi, p95 latency | Có thể cần Prometheus/ARMS hay dịch vụ tích hợp; không giả định mọi chỉ số đều có sẵn trong CMS Basic |

Đây là **nhóm chỉ số gợi ý**, không phải danh sách tên API/metric cố định. Hãy chọn sản phẩm và metric thực sự xuất hiện trong console hoặc danh mục metric chính thức. Một số chỉ số đo từ phía host, một số từ phía dịch vụ quản lý, nên có độ trễ và đơn vị khác nhau.

### 3.3. Giám sát ECS từ hạ tầng và từ agent

CloudMonitor cung cấp các phép đo hạ tầng ECS, trong khi **CloudMonitor agent** chạy bên trong hệ điều hành để thu thập dữ liệu chi tiết hơn như memory, disk, CPU ở mức OS và tiến trình. Điều này quan trọng vì số liệu CPU phía hạ tầng và CPU phía guest OS có thể khác do nguồn dữ liệu và cách tính.

Khi cần giám sát bộ nhớ, dung lượng phân vùng hoặc điều tra một tiến trình, hãy kiểm tra agent. Theo hướng dẫn hiện tại, agent **C++ 3.x** được khuyến nghị; các agent Java/Go cũ không còn được duy trì. Tài liệu ECS/host monitoring hướng dẫn kiểm tra trạng thái agent trước khi dựa vào các metric có tiền tố **(Agent)**. Nếu agent ngừng, cảnh báo “CPU không cao” có thể chỉ là do số liệu ngừng cập nhật.

Một ví dụ thực tế: ổ hệ điều hành của ECS đã đạt 92% sử dụng nhưng metric disk I/O trên trang ECS vẫn bình thường. Đây không phải nghịch lý: **dung lượng đã dùng** và **tốc độ đọc/ghi** là hai đại lượng khác nhau, và chỉ số dung lượng bên trong hệ điều hành phụ thuộc khả năng quan sát của agent.

## 4. Bắt đầu giám sát trên console

Các bước dưới đây áp dụng theo luồng CloudMonitor quản lý tài nguyên truyền thống. Giao diện và nhãn điều hướng có thể thay đổi giữa CloudMonitor 1.0 và Cloud Monitor 2.0.

1. **Chuẩn bị tài nguyên và quyền truy cập.** Có ít nhất một ECS đang chạy và, nếu học đầy đủ tình huống, một RDS hoặc bộ cân bằng tải. Sử dụng RAM user/role phù hợp. Vai trò chỉ xem thường có thể dùng chính sách hệ thống **AliyunCloudMonitorReadOnlyAccess**; quản trị quy tắc cần quyền ghi được cấp có kiểm soát.
2. **Mở Cloud Monitor → Cloud Resource Monitoring → Cloud Service Monitoring** (hoặc đường dẫn tương đương trong giao diện hiện tại). Chọn dịch vụ ECS, RDS hoặc dịch vụ muốn khảo sát.
3. **Xác định đúng tài nguyên.** Kiểm tra region, instance ID, tên, môi trường và khoảng thời gian. Xem “Monitoring Charts” và đọc đơn vị trước khi đánh giá biểu đồ.
4. **Đối với ECS, mở Host Monitoring.** Kiểm tra agent đang chạy. Nếu thiếu dữ liệu OS, xem trạng thái cài đặt, phiên bản, kết nối mạng ra ngoài và hướng dẫn cài đặt phù hợp hệ điều hành.
5. **Xác lập đường cơ sở.** So sánh giờ tải bình thường với giờ cao điểm; ưu tiên ít nhất vài chu kỳ dữ liệu trước khi chọn ngưỡng. Ghi nhận các đợt tăng đột biến hợp lệ do batch hoặc backup.
6. **Tổ chức tài nguyên theo ứng dụng.** Với hệ thống có nhiều instance, sử dụng **Application Groups**, tag và quy ước đặt tên nhất quán để quản lý phạm vi cảnh báo. Kiểm tra tài nguyên mới có được bao phủ theo cơ chế nhóm hoặc “all resources” không.
7. **Tạo dashboard phục vụ vận hành.** Đặt các chỉ số quan trọng cạnh nhau: tài nguyên, database, mạng, khả dụng endpoint, và cảnh báo đang mở. Nên có người chịu trách nhiệm duy trì từng dashboard.

**Bài thực hành nhỏ:** Chọn một ECS, xem biểu đồ CPU trong 1 giờ và 24 giờ, ghi lại Average/Maximum, xác định thời điểm cao nhất, rồi đối chiếu biểu đồ network. Nếu không có dữ liệu memory, kiểm tra trạng thái agent trước khi kết luận máy không dùng RAM.

## 5. Thiết kế cảnh báo có thể hành động

### 5.1. Những thành phần cần quyết định

Một quy tắc cảnh báo tốt cần trả lời:

| Thành phần | Câu hỏi khi cấu hình | Gợi ý |
| --- | --- | --- |
| Phạm vi (resource scope) | Một instance, mọi instance hay application group? | Chọn nhóm ứng dụng cho hệ thống có tài nguyên thay đổi động |
| Metric và statistic | Đo gì và tổng hợp theo cách nào? | Đọc định nghĩa metric, đơn vị và dimension |
| Period | Mỗi điểm dữ liệu đại diện bao lâu? | Chọn kỳ ngắn khi cần phát hiện nhanh và metric hỗ trợ |
| Điều kiện/ngưỡng | Khi nào tình trạng cần xử lý? | Đặt ngưỡng từ baseline và năng lực chịu tải |
| Số kỳ liên tiếp | Cần vi phạm bao nhiêu lần trước khi báo? | Giảm báo nhiễu do spike ngắn |
| Severity | Warning hay Critical? | Gắn với tác động và quy trình phản ứng |
| No data | Nếu ngừng nhận dữ liệu thì sao? | Kiểm tra tính năng no-data handling và cảnh báo agent riêng |
| Notification | Ai nhận, bằng kênh nào, lúc nào? | Nhóm trực vận hành, email/webhook, lịch trực |
| Mute/effective period | Khi nào nhắc lại; quy tắc có hiệu lực lúc nào? | Tránh lặp vô ích nhưng không che sự cố kéo dài |
| Recovery/test | Cảnh báo đóng khi nào, ai xác nhận? | Kiểm chứng cả tình huống kích hoạt và hồi phục |

Ví dụ với một ECS phục vụ ứng dụng thật: cảnh báo **Warning khi Maximum CPU ≥ 85% trong 3 chu kỳ liên tiếp**, mỗi chu kỳ 60 giây nếu metric hỗ trợ. Các điểm quan sát minh họa:

~~~text
10:01  CPU Maximum = 87%  -> vi phạm 1
10:02  CPU Maximum = 91%  -> vi phạm 2
10:03  CPU Maximum = 89%  -> vi phạm 3 -> đủ điều kiện cảnh báo
10:04  CPU Maximum = 62%  -> ngưỡng không còn vi phạm
~~~

Điểm lúc 10:04 **không nhất thiết** đồng nghĩa hệ thống gửi thông báo hồi phục ngay. Thời điểm đánh giá, quy tắc phục hồi và độ trễ gửi phụ thuộc cấu hình và dịch vụ. Ngưỡng 85% trong ví dụ là **giả định để học**, không phải ngưỡng chuẩn cho mọi ECS.

### 5.2. Tạo cảnh báo từ CloudMonitor

1. Trong Cloud Monitor, đi đến **Alert Service/Alerts → Alert Rules → Create Alert Rule**; một số màn hình cho phép tạo từ trang dịch vụ hoặc Application Group.
2. Chọn **Product** tương ứng và **Resource Range** phù hợp. Kiểm tra xem phạm vi áp dụng cho instance mới hay chỉ những instance được chọn hiện tại.
3. Chọn metric thực tế trong console, statistic, điều kiện, chu kỳ và số chu kỳ liên tiếp.
4. Gán mức cảnh báo và mô tả hành động. Dùng tên như “prod-checkout-ecs-cpu-high” giúp người trực nhận ra môi trường và thành phần.
5. Chọn **Alert Contact Group** đã kiểm tra thành viên, phương thức nhận và webhook nếu dùng. Thiết lập mute period, effective period và no-data handling theo nhu cầu.
6. Lưu, rồi mở lại quy tắc để kiểm tra phạm vi, trạng thái **enabled** và thông tin người nhận. Thử đường gửi thông báo bằng phương thức kiểm thử an toàn mà dịch vụ hỗ trợ.

Có thể ghi lại quyết định cấu hình như sau. **Đây là tài liệu mô tả chính sách, không phải YAML nhập trực tiếp vào API hoặc console Alibaba Cloud.**

~~~yaml
policy_name: prod-checkout-ecs-cpu-high
service: ECS
resource_scope: application_group_shop_prod
metric: "CPU from CloudMonitor agent (select exact metric in console)"
statistic: Maximum
period: "60 seconds, if supported"
condition: ">= 85%"
consecutive_periods: 3
severity: Warning
recipients: shop-production-oncall
action: "Check traffic, processes, capacity and recent deployment"
~~~

Nếu toàn bộ ECS trong một nhóm tạo CPU cao trong cùng khoảng thời gian, một quy tắc chung có thể phát sinh nhiều cảnh báo. Hãy cân nhắc **gom nhóm, giảm nhiễu và chính sách leo thang** thay vì gửi từng thông báo lặp tới tất cả thành viên.

### 5.3. Tránh cảnh báo “có số nhưng không có người xử lý”

Một cảnh báo nên có ba thành phần trong mô tả: **tác động**, **đầu mối xử lý** và **bước kiểm tra đầu tiên**. Ví dụ:

> Checkout production: CPU host cao liên tục. Kiểm tra tỷ lệ HTTP 5xx/p95 latency, lượng request, tiến trình chiếm CPU và thay đổi triển khai gần nhất. Nếu ảnh hưởng người dùng, điều phối người trực và chạy runbook mở rộng ECS phù hợp.

Dùng **Critical** khi có tác động rõ tới dịch vụ hoặc vượt ngưỡng nguy hiểm; dùng **Warning** cho rủi ro năng lực cần theo dõi. CPU tăng đơn lẻ trong một khoảng ngắn thường ít hữu ích hơn **CPU tăng cùng p95 latency hoặc tỷ lệ lỗi**. Kết hợp các tín hiệu nếu nền tảng và dữ liệu sẵn có; không đặt điều kiện chéo khi chưa xác minh nguồn metric.

## 6. Sự kiện, event subscription và kiểm tra bên ngoài

**Metric** là chuỗi giá trị liên tục; **event** mô tả một việc xảy ra, chẳng hạn một dịch vụ phát sinh thông báo trạng thái hay bảo trì. Khi thấy ứng dụng chậm sau một thời điểm cụ thể, tra cứu **Event Center → System Event** theo dịch vụ, mức độ, tên sự kiện và khoảng thời gian để đối chiếu.

Alibaba Cloud khuyến nghị **event subscriptions** cho việc đăng ký và gửi thông báo dựa trên sự kiện hệ thống hoặc điều kiện metric. Tính năng này hỗ trợ định tuyến, lọc/gộp và leo thang cảnh báo tùy cấu hình. Các **legacy event alert rules** đã được tài liệu nêu là đang bị loại bỏ dần, vì vậy quy trình mới nên kiểm tra khả năng dùng event subscriptions.

**Site monitoring** kiểm tra tính sẵn sàng từ bên ngoài bằng các phép dò như HTTP/HTTPS, TCP hay DNS. Nó giúp trả lời “dịch vụ có thể được truy cập không?” ngay cả khi CPU/RAM bên trong vẫn bình thường. Một dashboard tốt cho web production thường đặt **HTTP availability**, **độ trễ từ bên ngoài**, **lỗi backend**, **CPU ECS** và **sức khỏe RDS** gần nhau.

Lưu ý rằng event của CloudMonitor không thay thế đầy đủ nhật ký kiểm toán thay đổi API. Nếu cần biết **ai** thay cấu hình và **lệnh nào** đã được gọi, nên đối chiếu thêm dịch vụ kiểm toán như ActionTrail hoặc nguồn log phù hợp.

## 7. Cloud Monitor 2.0 liên quan thế nào?

Cloud Monitor 2.0 là trải nghiệm quan sát hợp nhất, tích hợp dữ liệu và năng lực từ **CloudMonitor/CMS**, **Simple Log Service (SLS)** và **Application Real-Time Monitoring Service (ARMS)**. Mục tiêu là liên kết **metrics, logs, traces, events** và mối quan hệ giữa các thành phần để giảm thời gian điều tra.

| Nhu cầu | Hướng tiếp cận |
| --- | --- |
| Theo dõi CPU ECS, kết nối RDS, tạo cảnh báo ngưỡng | CloudMonitor giám sát dịch vụ đám mây |
| Tìm request checkout lỗi, thông báo exception, dấu vết truy vấn | SLS logs và ARMS APM/tracing |
| Liên hệ cảnh báo ECS với lỗi ứng dụng và luồng gọi DB | Cloud Monitor 2.0 nếu các nguồn dữ liệu được tích hợp |
| Tạo metric nghiệp vụ như tỷ lệ thanh toán thành công | Chọn giải pháp custom metric/Prometheus/Hybrid Cloud Monitoring hiện được hỗ trợ; kiểm tra tài liệu sản phẩm trước khi triển khai |

**Điểm cần chú ý khi đọc tài liệu cũ:** Trang tài liệu về *Custom Monitoring* kiểu cũ có ghi tính năng ngừng cung cấp từ **14/09/2024** và khuyến nghị dùng custom monitoring trong **Hybrid Cloud Monitoring**. Một số trang tài liệu mới vẫn mô tả menu và API custom metrics theo từng phạm vi sản phẩm. Vì vậy không nên coi **PutCustomMetric** kiểu cũ là phương án mặc định cho dự án mới; cần xác minh dịch vụ và phiên bản đang dùng, cũng như khả năng tích hợp trên tài khoản và region của mình.

Việc có Cloud Monitor 2.0 không tự làm xuất hiện tracing ứng dụng: phải bật nguồn dữ liệu, gán quyền, cấu hình collection/instrumentation và kiểm tra chi phí tương ứng.

## 8. Tình huống thực tế: ứng dụng thanh toán chậm

**Kiến trúc ví dụ:** Application Load Balancer → hai ECS chạy ứng dụng → ApsaraDB RDS; ảnh và file trên OSS. Trong 10 phút, khách thấy thanh toán mất 6 giây thay vì khoảng 500 ms.

Những gì nhóm trực phát hiện:

1. Dashboard cho thấy **p95 latency** tăng và số request tăng từ đầu khung giờ. Đây là bằng chứng tác động tới ứng dụng.
2. CPU của cả hai ECS lên 90% và có cảnh báo; tuy nhiên dung lượng RAM vẫn ổn. Cần xem tiến trình, log GC, lỗi ứng dụng và deployment.
3. RDS có số kết nối tăng mạnh, trong khi không có cảnh báo hết dung lượng. Đội vận hành xem thêm metric RDS, slow SQL và connection pool.
4. ALB có lỗi 5xx tăng. Nhóm kiểm tra backend health và so sánh timestamp với CPU, RDS và deployment.
5. System events không ghi nhận bảo trì bất thường. Kết quả này **không loại trừ** lỗi ứng dụng hoặc cấu hình.

Nếu log cho thấy pool kết nối bị chờ lâu sau một bản phát hành, nguyên nhân ưu tiên điều tra là thay đổi truy cập dữ liệu; tăng CPU ECS đơn thuần chưa chắc khắc phục. Nếu lượng request tăng thực sự, không có lỗi code và tài nguyên chạm ngưỡng, cân nhắc mở rộng công suất hoặc tối ưu truy vấn dựa trên đo đạc.

**Quy trình phản ứng đề xuất:**

~~~text
Cảnh báo -> Xác nhận tác động tới người dùng -> Chọn khoảng thời gian
         -> So sánh nhiều metric liên quan -> Kiểm tra event / log / trace
         -> Xác định giả thuyết -> Giảm thiểu có kiểm soát
         -> Theo dõi hồi phục -> Ghi nhận nguyên nhân và cải thiện quy tắc
~~~

Sau khi xử lý, ghi lại thời điểm bắt đầu/kết thúc, thành phần gây lỗi, biện pháp khắc phục, người xử lý và cách ngăn tái diễn. Dashboard và cảnh báo chỉ có giá trị khi dẫn tới một hành động vận hành cụ thể.

## 9. Bài thực hành có kiểm chứng

**Mục tiêu:** Tạo quan sát cho một ECS trong môi trường thực hành và thiết kế một cảnh báo mà người trực có thể nhận.

**Điều kiện:** Có tài khoản Alibaba Cloud với quyền xem CloudMonitor; quyền sửa alert rule/contact group nếu thực hiện phần cảnh báo; một ECS đang hoạt động; sử dụng môi trường **dev/test** cho các phép thử tác động đến tải.

1. **Khảo sát:** Mở Cloud Service Monitoring, chọn ECS và đúng region. Ghi lại instance ID, 2 metric có sẵn, đơn vị, kỳ thống kê và thời gian thu thập.
2. **Phân biệt nguồn đo:** Mở Host Monitoring và kiểm tra agent. So sánh CPU metric phía ECS với CPU phía OS (nếu có); giải thích vì sao giá trị có thể khác nhau. Nếu memory OS không hiện, ghi kết quả và kiểm tra agent.
3. **Thiết kế quy tắc:** Chọn metric CPU phù hợp và mô tả chính sách “≥ 85% trong ba kỳ liên tiếp”. Chọn chu kỳ mà metric cho phép, nhóm nhận và thông tin hành động. Trước khi lưu, giải thích ngưỡng này là minh họa.
4. **Cấu hình thông báo:** Tạo/kiểm tra alert contact group; tạo rule trong môi trường học hoặc ứng dụng nhóm thực hành. Xác nhận rule được bật và bao phủ đúng ECS. Không cấu hình “all resources” nếu phạm vi có thể tác động nhầm hệ thống production.
5. **Kiểm thử:** Sử dụng chức năng kiểm thử thông báo nếu có. Nếu muốn kiểm chứng kích hoạt bằng tải thực, chỉ làm trong dev/test, có giới hạn thời gian và quyền điều khiển tải, rồi theo dõi hồi phục. Không gây quá tải môi trường dùng chung.
6. **Quan sát sự kiện:** Mở Event Center và lọc sự kiện theo thời gian thực hành; phân biệt “không có event” với “không có vấn đề”.
7. **Lập báo cáo:** Ghi hình hoặc xuất số liệu cần thiết theo quyền cho phép, mô tả điều kiện cảnh báo, trạng thái thông báo, một hạn chế của phép đo và một đề xuất cải thiện.

**Tiêu chí đạt:** Người học chỉ rõ metric và dimension của ECS, phân biệt agent metric với metric hạ tầng, có mô tả alert rule kiểm chứng được, biết nơi kiểm tra thông báo và nêu được ít nhất hai nguồn để điều tra khi cảnh báo xuất hiện.

## 10. Vận hành an toàn, hiệu quả và kiểm soát chi phí

- **Quyền tối thiểu:** Dùng RAM role/user và chính sách chỉ đọc cho người quan sát. Chỉ cấp quyền sửa rule, contact group, webhook cho đối tượng cần thiết; hạn chế dùng tài khoản chủ.
- **Thông tin trong cảnh báo:** Nội dung webhook và metadata không nên chứa mật khẩu, access key, token, dữ liệu cá nhân hoặc chuỗi kết nối. Bảo vệ endpoint webhook và quản lý bí mật ở cơ chế phù hợp.
- **Coverage:** Gán ownership cho từng nhóm tài nguyên, rà soát ECS/RDS mới và tài nguyên ở region khác. Rule trên một instance cố định dễ bỏ sót instance thay thế sau autoscaling.
- **Cardinality:** Không tự tạo dimension theo request ID hay user ID cho chuỗi metric nếu không có lý do và dự toán; độ đa dạng nhãn cao làm tăng dữ liệu và chi phí.
- **Thông báo:** Kiểm thử luồng đến người thực tế trực, điều kiện escalation, mute period và lịch kiểm tra. Đếm tỷ lệ cảnh báo có hành động để cải thiện chất lượng.
- **Lưu trữ và giá:** Thời gian giữ số liệu, số lượt kiểm tra site, metric custom, tích hợp Prometheus/SLS/ARMS và kênh thông báo có thể dùng cách tính phí khác nhau. Kiểm tra bảng giá và giới hạn theo sản phẩm/region trước khi mở rộng. Không mặc định số liệu được giữ vô thời hạn.
- **Độ trễ:** Dữ liệu và cảnh báo không có tính tức thời tuyệt đối; kỳ đo, cách tổng hợp, truyền dữ liệu và tuyến thông báo đều tạo độ trễ. Sử dụng timeout/SLO hợp lý khi đánh giá hiệu quả phát hiện.

Với hệ thống có mục tiêu dịch vụ (SLO), nên theo dõi **availability, tỷ lệ lỗi, độ trễ và lưu lượng** song song các chỉ số tài nguyên. Tín hiệu “CPU 90%” hỗ trợ điều tra; tín hiệu “checkout thất bại vượt error budget” giúp quyết định mức độ khẩn cấp.

## 11. Sai lầm thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Có ECS nhưng không có biểu đồ memory | Agent chưa hoạt động hoặc không thu được chỉ số OS | Kiểm tra Host Monitoring, phiên bản và trạng thái agent |
| CPU hạ tầng và CPU (Agent) khác nhau | Nguồn đo/cách tổng hợp khác nhau | Đọc định nghĩa metric, statistic, period và timestamp |
| Rule tồn tại nhưng không có email | Sai nhóm nhận, rule disabled, effective period, điều kiện chưa đủ hoặc đường gửi lỗi | Kiểm tra rule, contact group và bản ghi thông báo |
| Cảnh báo CPU liên tục dù hệ thống ổn | Ngưỡng quá thấp, dùng Maximum quá nhạy hoặc không xét chu kỳ liên tiếp | Xem baseline và thiết lập chống nhiễu |
| Không thấy sự cố trong event | Sự cố không sinh system event được hỗ trợ | Dùng metric, log, trace và site probe song song |
| Biểu đồ trống được hiểu là “0% lỗi” | Thiếu dữ liệu hoặc chọn sai region/dimension | Kiểm tra thời gian, nguồn đo, quyền và no-data handling |
| Chỉ theo dõi VM mà bỏ sót ứng dụng | Giám sát hạ tầng không phản ánh trải nghiệm người dùng | Bổ sung availability, latency, error rate và APM |

## 12. Tự kiểm tra kiến thức

1. Một ECS có CPU 20% và ổ đĩa hệ điều hành đầy 98%. Chỉ số CPU có đủ để tuyên bố máy hoạt động tốt không? Cần thêm nguồn dữ liệu nào?
2. Tại sao điều kiện “CPU ≥ 85% trong ba kỳ liên tiếp” ít nhiễu hơn một kỳ? Đổi từ Average sang Maximum có thể làm kết quả khác thế nào?
3. Khi rule không gửi thông báo, cần kiểm tra những thành phần nào trước khi tăng tải để thử lại?
4. CloudMonitor, SLS và ARMS trả lời những câu hỏi khác nhau ra sao khi người dùng báo API chậm?
5. Tại sao phải kiểm tra region, dimension và thời gian khi so sánh biểu đồ ECS với RDS?
6. Với hệ thống tự động thay ECS, tại sao rule gắn cứng vào một instance ID có rủi ro? Nêu cách quản lý phạm vi tốt hơn.

**Gợi ý đáp án:** (1) Không; cần metric đĩa bên trong OS, thường qua agent. (2) Lọc spike ngắn; Maximum nhạy hơn với đỉnh ngắn. (3) Enabled, phạm vi, metric, ngưỡng, kỳ đo, effective period, nhóm liên hệ, lịch sử gửi và thiếu dữ liệu. (4) Tài nguyên/cảnh báo, log sự kiện kỹ thuật, và trace/APM. (5) Tránh so sánh các đối tượng/thời điểm khác nhau. (6) Instance mới có thể chưa được giám sát; dùng application group hoặc phạm vi bao phủ động thích hợp.

## 13. Tài liệu tham khảo chính thức

Các đường dẫn dưới đây thuộc **Alibaba Cloud Documentation Center**; kiểm tra lại phiên bản/giao diện đang áp dụng trước khi cấu hình production.

- [What is CloudMonitor](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/product-overview/what-is-cloudmonitor) — phạm vi, tính năng và luồng giám sát tài nguyên.
- [Cloud service monitoring](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/cloud-service-monitoring) — xem biểu đồ và tạo rule theo dịch vụ.
- [Host monitoring overview](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/host-monitoring/) và [CloudMonitor agent overview](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/cloudmonitor-agent/) — dữ liệu hệ điều hành và agent.
- [Create an alert rule](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/create-an-alert-rule) — phạm vi, ngưỡng và thông báo.
- [Manage event subscriptions](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/manage-notification-policies) — sự kiện, lọc/gộp và định tuyến thông báo.
- [What is Cloud Monitor 2.0](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/what-is-cloud-monitor-2-0) — quan sát hợp nhất metrics/logs/traces/events.
- [Grant permissions to a RAM user](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/grant-permissions-to-a-ram-user) — kiểm soát quyền CloudMonitor.
- [Custom monitoring: legacy notice](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/overview) — lưu ý về tính năng custom monitoring cũ.
- [CloudMonitor limits](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/product-overview/restrictions-on-use) — giới hạn tính năng và thời gian giữ dữ liệu theo loại thu thập.

---

**Điểm cần ghi nhớ:** CloudMonitor giúp quan sát tài nguyên và đưa cảnh báo tới đúng người; quyết định vận hành chính xác còn cần đặt số liệu vào ngữ cảnh ứng dụng, thời gian, sự kiện, logs và traces. Một cấu hình giám sát hoàn chỉnh phải vừa **phát hiện được**, vừa **đưa tới hành động xử lý**, và được kiểm chứng định kỳ.
