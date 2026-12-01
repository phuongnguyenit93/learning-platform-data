# Giảm cảnh báo trùng lặp, nhiễu và chuỗi cảnh báo phụ thuộc

Khi một dependency gặp sự cố, nhiều thành phần phía trên có thể đồng thời phát cảnh báo: API timeout, worker retry tăng, queue backlog lớn, trang checkout giảm tỷ lệ hoàn tất và dashboard database báo kết nối lỗi. Nếu mỗi tín hiệu tạo một page riêng, người trực có thể nhận hàng trăm thông báo cho cùng một sự cố. Họ phải đọc và phân loại cảnh báo thay vì tập trung khôi phục dịch vụ. Ngược lại, nếu gộp hoặc suppress quá mạnh, một lỗi độc lập có thể bị che khuất.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, nhóm cần giảm cảnh báo trùng lặp, nhiễu và chuỗi cảnh báo phụ thuộc để người trực nhận được thông tin có thể hành động. Mục tiêu là nhóm các tín hiệu cùng nguyên nhân, giữ lại triệu chứng có giá trị, giảm thông báo lặp trong cùng một incident và vẫn phát hiện được sự cố độc lập. Chính sách phải có owner, điều kiện áp dụng, thời hạn và cách kiểm chứng để suppression không trở thành điểm mù.

## Phân biệt cảnh báo trùng lặp, nhiễu và cảnh báo phụ thuộc

Ba vấn đề này thường xuất hiện cùng lúc nhưng cần cách xử lý khác nhau.

| Loại | Biểu hiện | Ví dụ | Hướng xử lý |
|---|---|---|---|
| Trùng lặp (duplicate) | Cùng một điều kiện được phát nhiều lần hoặc từ nhiều replica của bộ đánh giá | Cùng alert `DatabaseUnavailable` được gửi từ nhiều Prometheus replica | Tạo fingerprint ổn định, deduplicate ở alert receiver |
| Nhiễu (noise) | Cảnh báo không cần hành động, thoáng qua, thiếu ngữ cảnh hoặc không phản ánh impact | CPU tăng 1 phút do batch bình thường; một pod restart nhưng service vẫn khỏe | Điều chỉnh điều kiện, cửa sổ, threshold, severity và actionability |
| Phụ thuộc (dependent/cascading) | Một nguyên nhân tạo nhiều triệu chứng ở các thành phần phụ thuộc | Database mất kết nối khiến API 5xx, worker retry và queue backlog | Mô hình dependency, nhóm theo incident, inhibition có điều kiện và giữ tín hiệu gốc |
| Flapping | Alert liên tục chuyển firing/resolved quanh một ngưỡng | Latency dao động ngay sát threshold | Dùng cửa sổ duy trì, hysteresis và thời gian phục hồi ổn định |
| Storm | Số lượng alert tăng đột biến trong thời gian ngắn | Một vùng mạng lỗi khiến hàng nghìn node báo unreachable | Giới hạn fan-out, aggregation, rate control và incident-level grouping |

Một cảnh báo có thể là duplicate nhưng vẫn mang thêm thông tin nếu nó đến từ vùng khác hoặc service khác. Trước khi gộp, hãy xác định những chiều dữ liệu nào làm thay đổi phạm vi ảnh hưởng và quyết định vận hành.

## Bắt đầu từ chất lượng của từng alert

Deduplication không thể sửa một alert được định nghĩa sai. Trước hết, mỗi alert cần mô tả một điều kiện có ý nghĩa và dẫn đến hành động cụ thể.

Một alert tốt nên trả lời:

- Điều gì đang xảy ra và bắt đầu từ khi nào?
- Service, environment, region và dependency nào bị ảnh hưởng?
- Người dùng hoặc hành trình nghiệp vụ nào có thể bị tác động?
- Điều kiện kích hoạt, cửa sổ đánh giá và mức độ nghiêm trọng là gì?
- Ai là owner và ai là escalation contact?
- Dashboard, log, trace hoặc runbook nào giúp xác minh?
- Điều kiện nào chứng minh tình trạng đã phục hồi?

Alert chỉ dựa trên một metric tài nguyên thường dễ gây nhiễu. Ví dụ CPU 90% có thể là dấu hiệu cần điều tra, nhưng nếu latency, error rate và queue đều bình thường thì chưa chắc cần page on-call. Ngược lại, completion rate của một hành trình critical giảm mạnh có thể cần page ngay cả khi CPU thấp.

Ưu tiên alert theo SLO, impact và khả năng hành động. Dùng ticket hoặc dashboard annotation cho tín hiệu cần theo dõi nhưng không cần người trực phản hồi ngay. Tránh gửi page cho mọi threshold vượt ngưỡng ngắn hạn.

## Xây dựng fingerprint ổn định để nhận diện duplicate

Fingerprint là định danh được tạo từ các thuộc tính ổn định của alert. Các alert có cùng fingerprint được coi là cùng một loại sự kiện trong phạm vi deduplication.

Ví dụ một fingerprint có thể dựa trên:

~~~text
alertname + service + environment + region + dependency
~~~

Không nên đưa mọi label vào fingerprint một cách máy móc. Nếu thêm `pod`, `instance`, `container_id` hoặc request ID, mỗi replica có thể tạo một fingerprint khác nhau và không deduplicate được. Nếu bỏ `region` hoặc `dependency`, các sự cố độc lập có thể bị gộp nhầm.

Một cách thiết kế:

| Label | Thường nên đưa vào fingerprint? | Lý do |
|---|---|---|
| alertname | Có | Phân biệt loại điều kiện |
| service | Có | Giữ phạm vi dịch vụ |
| environment | Có | Không gộp staging với production |
| region/zone | Tùy tác động | Giữ riêng nếu vùng cần xử lý độc lập |
| dependency | Có khi alert phụ thuộc dependency cụ thể | Phân biệt nguyên nhân |
| severity | Thường không | Một alert có thể được nâng mức độ mà vẫn là cùng incident |
| pod/instance | Thường không khi muốn gộp sự cố theo service | Tránh một thông báo cho mỗi replica |
| request_id/user_id | Không | Cardinality cao và không đại diện loại sự cố |
| runbook/owner | Không | Metadata điều phối, không phải định danh sự kiện |

Fingerprint cần nhất quán qua các lần đánh giá và restart của alerting system. Không dùng timestamp hiện tại, giá trị ngẫu nhiên hoặc ID mỗi lần gửi làm thành phần chính, vì như vậy mỗi lần sẽ trở thành một alert mới.

### Ví dụ alert có label được chuẩn hóa

~~~yaml
labels:
  alertname: ServiceDependencyUnavailable
  service: orders-api
  environment: production
  region: ap-southeast-1
  dependency: orders-database
  severity: page
annotations:
  summary: "orders-api không kết nối được orders-database"
  impact: "Tạo và tra cứu đơn hàng có thể thất bại"
  runbook: "runbooks/orders-database-unavailable"
~~~

Đây là ví dụ minh họa. Tập label phải được thống nhất giữa instrumentation, rule và alert receiver. Giữ `pod` trong annotation hoặc nhóm chi tiết nếu cần điều tra, thay vì dùng nó để tách mọi page.

## Nhóm alert theo incident thay vì gửi từng sự kiện

Grouping gom nhiều alert có liên quan vào một notification. Người trực có thể nhận một thông báo tóm tắt với số lượng instance bị ảnh hưởng, thay vì một thông báo cho từng pod hoặc từng target.

Các chiều thường dùng để group:

- `service` và `environment` để gom sự cố của cùng dịch vụ trong cùng môi trường.
- `cluster` hoặc `region` để giới hạn blast radius.
- `alertname` để tách loại triệu chứng khi cách xử lý khác nhau.
- `dependency` hoặc `team` để định tuyến đến owner phù hợp.
- `incident_key` hoặc `business_journey` nếu hệ thống có correlation key ổn định.

Không nên group tất cả alert chỉ theo `environment=production`. Một thông báo có thể chứa sự cố database, chứng thư TLS, queue và payment provider hoàn toàn độc lập. Group quá rộng làm người trực bỏ lỡ các nguyên nhân khác nhau.

### Các khoảng thời gian trong grouping

Alertmanager và các hệ thống tương tự thường có các khái niệm:

- **Group wait:** chờ một khoảng ngắn để các alert liên quan đến cùng nhóm xuất hiện trước khi gửi notification đầu tiên.
- **Group interval:** khoảng cách tối thiểu giữa các notification cập nhật cho một group đang mở.
- **Repeat interval:** khoảng thời gian trước khi gửi lại notification nếu group vẫn còn firing.

Các giá trị phải cân bằng giữa tốc độ cảnh báo và khả năng gom các alert đến gần nhau. Group wait quá dài làm chậm page cho sự cố nghiêm trọng; group interval quá ngắn tạo nhiều cập nhật; repeat interval quá dài khiến người trực quên một incident chưa được xử lý. Có thể dùng route riêng cho alert severity cao để giảm thời gian chờ.

### Ví dụ cấu hình grouping

~~~yaml
route:
  receiver: platform-oncall
  group_by:
    - alertname
    - service
    - environment
    - region
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: primary-oncall
      group_wait: 10s
      group_interval: 2m
      repeat_interval: 1h
~~~

Đây là ví dụ về cấu trúc, không phải bộ giá trị mặc định. Cần kiểm tra cú pháp theo phiên bản Alertmanager đang dùng và thử nghiệm với luồng alert thực tế. Một route con cũng cần có quy tắc match và receiver rõ ràng để tránh định tuyến nhầm.

## Giảm cảnh báo phụ thuộc bằng mô hình quan hệ dịch vụ

Một service thường phụ thuộc vào database, cache, message broker, DNS, identity provider và nhà cung cấp bên ngoài. Khi một dependency lỗi, các thành phần phía trên có thể phát alert do triệu chứng của cùng nguyên nhân.

Ví dụ:

~~~mermaid
flowchart TD
    DB[Database unavailable] --> API[API connection errors]
    DB --> WORKER[Worker retry failures]
    WORKER --> QUEUE[Queue backlog grows]
    API --> JOURNEY[Checkout completion drops]
    QUEUE --> JOURNEY
~~~

Nếu database là nguyên nhân gốc, người trực cần biết database đang unavailable, đồng thời thấy API, worker, queue và checkout bị ảnh hưởng. Không nhất thiết phải page riêng cho từng triệu chứng nếu chúng không đòi hỏi hành động độc lập.

Để làm được điều này, nhóm cần lưu dependency map:

- Service nào gọi hoặc nhận dữ liệu từ thành phần nào?
- Dependency là bắt buộc hay tùy chọn?
- Lỗi dependency gây ra triệu chứng nào ở caller?
- Có fallback, cache, queue hoặc degraded mode không?
- Ai sở hữu dependency và ai sở hữu caller?
- Có metric hoặc trace nào xác nhận mối quan hệ?

Dependency map cần được cập nhật khi thêm service, thay endpoint, đổi luồng event hoặc chuyển nhà cung cấp. Một sơ đồ lỗi thời có thể khiến inhibition suppress nhầm cảnh báo.

## Dùng inhibition để giảm triệu chứng thứ cấp

Inhibition là cơ chế suppress một alert khi có alert khác đang firing và thỏa điều kiện quan hệ đã định nghĩa. Ví dụ, khi `DatabaseUnavailable` đang firing cho cùng cluster, có thể suppress `DatabaseConnectionPoolExhausted` ở các service phụ thuộc nếu cả hai thuộc cùng môi trường và cluster.

Inhibition cần có:

- Alert nguồn (source) đại diện cho điều kiện gốc.
- Alert đích (target) có thể bị suppress.
- Các label phải giống nhau để giới hạn phạm vi, chẳng hạn `environment`, `cluster` hoặc `region`.
- Điều kiện source đang firing và target tương ứng.
- Quy tắc tránh source/target tự khớp ngoài ý muốn.

Ví dụ cấu hình Alertmanager:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="DatabaseUnavailable"
    target_matchers:
      - alertname=~"DatabaseConnectionPoolExhausted|DatabaseQueryFailures"
    equal:
      - environment
      - cluster
~~~

Quy tắc này chỉ là minh họa. Nó giả định các alert nguồn và đích đều có `environment` và `cluster` chính xác. Nếu label bị thiếu hoặc chuẩn hóa khác nhau, inhibition có thể không hoạt động hoặc áp dụng sai phạm vi.

### Suppress có điều kiện, giữ lại thông tin hữu ích

Không nên suppress mọi cảnh báo từ caller khi dependency lỗi. Một số triệu chứng cho biết blast radius hoặc mức độ nghiêm trọng mà alert gốc không thể hiện. Ví dụ:

- Database unavailable là nguyên nhân.
- Checkout completion giảm là impact nghiệp vụ.
- Một worker queue đang tiến gần giới hạn mất dữ liệu là rủi ro bổ sung.

Trong trường hợp này, có thể ngừng page cho hàng loạt `connection refused` từ từng pod nhưng vẫn giữ một alert tổng hợp cho checkout impact và queue retention risk. Alert bị suppress vẫn cần có trong trạng thái hệ thống hoặc log sự kiện để điều tra sau đó; không được xóa bằng chứng.

### Inhibition không phải dependency discovery

Alertmanager không tự hiểu rằng một service phụ thuộc database chỉ vì nó thấy nhiều alert cùng lúc. Người vận hành phải định nghĩa mối quan hệ bằng labels và rules, hoặc dùng một hệ thống correlation có dependency model. Không suy ra nguyên nhân chỉ từ thứ tự thời gian.

## Phân biệt grouping, deduplication, inhibition, silencing và muting

Các cơ chế này có mục đích khác nhau:

| Cơ chế | Tác dụng | Dùng khi |
|---|---|---|
| Deduplication | Nhận diện cùng một alert/event đã gửi để không gửi lặp | Alert được đánh giá hoặc chuyển tiếp từ nhiều replica |
| Grouping | Gom nhiều alert có liên quan vào một notification | Nhiều instance hoặc triệu chứng cùng service/region |
| Inhibition | Suppress alert đích khi alert nguồn đang firing theo quan hệ đã định nghĩa | Triệu chứng thứ cấp do một nguyên nhân đã biết |
| Silence | Tạm thời ngừng notification theo matcher và thời hạn | Maintenance hoặc sự kiện đã biết, có thời gian kết thúc |
| Mute timing | Không gửi notification trong khoảng thời gian lịch đã định | Alert không cần page ngoài giờ nhưng vẫn cần được ghi nhận |
| Rate limiting | Giới hạn tốc độ notification hoặc sự kiện | Alert storm hoặc receiver đang bị quá tải |

Silence và mute không làm hệ thống khỏe hơn và không sửa alert rule. Chúng chỉ điều khiển việc gửi notification. Cần ghi rõ người tạo, lý do, matcher, thời hạn, người chịu trách nhiệm và điều kiện gỡ bỏ. Silence không có expiry hoặc matcher quá rộng có thể che giấu sự cố thật.

## Giảm flapping bằng cửa sổ, hysteresis và thời gian phục hồi

Một metric dao động quanh ngưỡng có thể làm alert liên tục firing rồi resolved. Điều này tạo nhiễu và khiến người trực không biết sự cố đã thực sự kết thúc hay chưa.

### Pending duration và cửa sổ đánh giá

Chỉ firing khi điều kiện duy trì liên tục trong một khoảng thời gian hoặc vượt ngưỡng trong một cửa sổ đánh giá phù hợp. Ví dụ, latency p95 cao trong 10 phút có ý nghĩa hơn một spike đơn lẻ trong 5 giây đối với một số alert.

Không áp dụng thời gian chờ dài cho mọi điều kiện. Một alert về mất quorum, mất dữ liệu hoặc lỗi giao dịch critical có thể cần kích hoạt ngay. Cửa sổ phải phù hợp với tốc độ thay đổi và impact.

### Hysteresis

Hysteresis dùng ngưỡng khác nhau cho lúc kích hoạt và lúc phục hồi. Ví dụ:

- Firing khi queue depth lớn hơn 10.000 trong 5 phút.
- Chỉ resolve khi queue depth giảm dưới 7.000 và giữ ổn định trong 3 phút.

Khoảng cách giữa ngưỡng firing và resolve giúp tránh trạng thái liên tục bật/tắt quanh 10.000. Cần xác định ngưỡng theo năng lực thực tế và tuổi message, không chỉ theo số lượng message.

### Cooldown và recovery window

Sau khi alert resolved, một khoảng cooldown có thể ngăn notification lặp lại ngay khi metric dao động nhẹ. Tuy nhiên, cooldown không được trì hoãn một sự cố mới nghiêm trọng hoặc che giấu một lần tái phát có impact. Có thể giữ incident mở trong một khoảng ổn định và ghi nhận các lần tái phát trong cùng incident.

## Chống alert storm và giới hạn fan-out

Alert storm có thể xuất hiện khi:

- Một node, zone hoặc dependency chung gặp sự cố.
- Một rule có cardinality cao tạo alert cho từng pod, route hoặc customer.
- Alert rule được cấu hình sai và mọi evaluation đều tạo một fingerprint mới.
- Một incident làm hàng loạt retry, timeout và health check cùng thất bại.
- Notification receiver hoặc integration bị lỗi, khiến retry gửi notification tiếp tục tăng.

Biện pháp giảm storm:

1. Chuẩn hóa labels và fingerprint để các replica hoặc instance cùng loại được gộp.
2. Group theo service, region hoặc dependency phù hợp.
3. Dùng inhibition cho các triệu chứng thứ cấp đã được xác nhận.
4. Giới hạn cardinality và không đưa định danh người dùng vào label.
5. Rate-limit notification ở receiver hoặc hệ thống paging.
6. Tạo một incident tổng hợp cho một nguyên nhân hoặc blast radius đã biết.
7. Giữ dashboard và event log để người trực có thể xem các alert đã được gom hoặc suppress.
8. Theo dõi số alert firing, số notification gửi, số group và số notification bị giới hạn.

Rate limiting cần có cơ chế xử lý overflow. Nếu chỉ bỏ thông báo khi vượt giới hạn, nhóm có thể không biết có alert critical bị mất. Nên có notification tổng hợp báo rằng alert storm đang xảy ra, đồng thời giữ trạng thái và bằng chứng trong hệ thống để điều tra.

## Correlation theo thời gian và nguyên nhân

Alert correlation là việc liên kết nhiều alert theo một incident hoặc một nguyên nhân có khả năng chung. Có thể dùng:

- Cùng service, dependency, region hoặc cluster.
- Cùng change/release annotation.
- Cùng trace hoặc request correlation khi phù hợp.
- Thời điểm bắt đầu gần nhau.
- Quan hệ phụ thuộc trong service map.
- Cùng failure domain như zone, network segment hoặc provider.

Correlation không chứng minh quan hệ nhân quả. Nếu database và payment provider cùng phát lỗi trong một khoảng thời gian, không có nghĩa một bên gây ra bên kia. Cần kiểm tra bằng trace, log, flow metrics và sự kiện thay đổi.

Một incident có thể có nhiều nguyên nhân hoặc nhiều lỗi độc lập xảy ra đồng thời. Hệ thống correlation nên cho phép tách incident khi bằng chứng cho thấy hai failure domain khác nhau, thay vì cố gộp mọi alert gần nhau về thời gian.

## Ví dụ: database lỗi tạo chuỗi alert ở dịch vụ đơn hàng

Giả sử `orders-api` sử dụng PostgreSQL, worker xử lý đơn và một queue. Khi database mất kết nối:

1. Database exporter phát `DatabaseUnavailable`.
2. Mỗi pod API phát `DatabaseConnectionErrors`.
3. Worker retry và phát `WorkerDependencyFailures`.
4. Queue backlog tăng và phát `QueueOldestMessageTooHigh`.
5. Business metric phát `OrderCompletionRateLow`.

Nhóm phân loại:

| Alert | Vai trò | Notification |
|---|---|---|
| DatabaseUnavailable | Tín hiệu nguyên nhân gốc | Page database/platform on-call |
| DatabaseConnectionErrors | Triệu chứng lặp theo pod | Group hoặc inhibit page theo cluster |
| WorkerDependencyFailures | Triệu chứng ở worker | Gộp theo service/queue, giữ metric chi tiết |
| QueueOldestMessageTooHigh | Rủi ro backlog và tuổi message | Giữ warning/page nếu nguy cơ vượt retention hoặc SLA |
| OrderCompletionRateLow | Impact người dùng | Giữ page cho orders on-call/business incident |

Alert database được định tuyến đến platform owner; business impact vẫn đến orders on-call. Các lỗi kết nối lặp theo từng pod không tạo hàng chục page. Người trực dùng dashboard để xem blast radius, queue age và completion rate, sau đó phối hợp khôi phục database và kiểm tra worker backlog.

Khi database phục hồi, không resolve incident chỉ vì alert database đã xanh. Cần xác minh connection pool, retry rate, queue backlog và order completion trở về mục tiêu. Nếu queue tiếp tục tăng hoặc giao dịch bị kẹt, đó có thể là một vấn đề thứ cấp cần xử lý riêng.

## Thiết kế route và receiver theo owner

Deduplication chỉ giảm số lượng thông báo; alert vẫn cần đến đúng người. Routing nên dựa trên service, team, environment, severity và failure domain.

Ví dụ:

~~~yaml
route:
  receiver: platform-triage
  group_by: [alertname, service, environment, region]
  routes:
    - matchers:
        - team="database"
      receiver: database-oncall
    - matchers:
        - team="orders"
      receiver: orders-oncall
    - matchers:
        - severity="ticket"
      receiver: operations-ticket
~~~

Đây là cấu hình khái niệm. Cần kiểm tra thứ tự route, matcher, continue behavior và default receiver theo phiên bản đang dùng. Alert không có owner hoặc không khớp route nên được phát hiện qua kiểm thử cấu hình; không để chúng rơi vào một receiver không được theo dõi.

Một notification group có thể chứa alert thuộc nhiều team nếu grouping quá rộng. Nếu owner khác nhau cần hành động độc lập, hãy tách route hoặc group theo team/dependency để người nhận không phải xử lý phần không thuộc trách nhiệm.

## Quản lý silence và maintenance window an toàn

Silence hữu ích khi có maintenance đã lên lịch hoặc một cảnh báo đã được xác nhận là không cần page trong khoảng thời gian cụ thể. Tuy nhiên, nó phải có vòng đời:

1. Tạo silence với matcher hẹp nhất có thể.
2. Ghi lý do, change ID, người tạo và owner.
3. Đặt thời điểm bắt đầu và kết thúc rõ ràng.
4. Xác nhận các alert bị ảnh hưởng đúng với phạm vi dự kiến.
5. Theo dõi các alert critical khác không nằm trong matcher.
6. Kiểm tra silence đã hết hạn hoặc được gỡ sau maintenance.
7. Xác minh alert trở lại hoạt động sau khi thay đổi hoàn tất.

Không tạo silence chung cho toàn bộ `environment=production` để tránh page trong maintenance. Cách đó có thể che giấu sự cố độc lập. Với maintenance ảnh hưởng nhiều service, dùng maintenance orchestration có danh sách đối tượng rõ ràng và vẫn giữ kênh phát hiện lỗi nghiêm trọng ngoài phạm vi.

## Kiểm thử chính sách deduplication và suppression

Trước production, cần kiểm tra cả trường hợp cần gộp và trường hợp không được gộp:

| Tình huống | Kết quả mong đợi |
|---|---|
| Cùng alert từ nhiều evaluator replica | Một notification logic cho cùng fingerprint |
| Nhiều pod cùng một service phát cùng lỗi | Một group với số lượng/instance được thể hiện |
| Hai region độc lập cùng lỗi | Hai nhóm riêng nếu cần xử lý khác nhau |
| Database unavailable kéo theo API connection errors | Page nguyên nhân; triệu chứng được group/inhibit theo policy |
| Database lỗi đồng thời payment provider lỗi | Hai failure domain vẫn được phát hiện |
| Alert flapping quanh threshold | Notification ổn định, không liên tục bật/tắt |
| Silence hết hạn | Alert tiếp tục được gửi nếu điều kiện còn firing |
| Alert không có owner/route | Test phát hiện route thiếu và báo cấu hình |
| Alert storm vượt rate limit | Có cảnh báo tổng hợp và trạng thái chi tiết vẫn lưu |
| Source inhibition resolved | Target alert được đánh giá và thông báo theo trạng thái hiện tại |
| Target có label thiếu | Rule không suppress nhầm alert ở phạm vi khác |
| Một symptom có impact độc lập | Alert impact vẫn được giữ dù root-cause alert đang firing |

Nên replay alert mẫu hoặc dùng môi trường kiểm thử để xác nhận fingerprint, group key, inhibition và routing. Kiểm tra cả thời điểm firing, resolved, repeat notification và trạng thái khi alert receiver không khả dụng.

## Runbook khi xuất hiện alert storm

### Bước 1: Xác định quy mô

- Xem số alert firing, notification rate và số group đang mở.
- Phân đoạn theo service, region, dependency, severity và thời điểm bắt đầu.
- Xác định một failure domain hay nhiều sự cố độc lập.
- Kiểm tra alert nào phản ánh impact nghiệp vụ trực tiếp.

### Bước 2: Tìm tín hiệu gốc

- So sánh thời điểm phát hiện giữa dependency và caller.
- Kiểm tra dashboard, trace, log, release annotation và network/database metrics.
- Xem service map và owner của các thành phần liên quan.
- Xác minh correlation bằng bằng chứng; không kết luận chỉ từ thứ tự thời gian.

### Bước 3: Giảm nhiễu có kiểm soát

- Group alert theo service, region hoặc dependency đã xác minh.
- Áp dụng inhibition cho triệu chứng thứ cấp có quan hệ rõ.
- Rate-limit notification nếu receiver bị quá tải và có thông báo tổng hợp.
- Tạo silence chỉ khi có maintenance hoặc điều kiện đã biết, với matcher hẹp và expiry.
- Giữ lại alert thể hiện impact, rủi ro dữ liệu hoặc failure domain độc lập.

### Bước 4: Xử lý nguyên nhân và impact

Định tuyến root cause đến owner phù hợp; định tuyến business impact đến service owner/on-call. Theo runbook của dependency để khôi phục. Theo dõi backlog, giao dịch pending và các side effect có thể phát sinh sau khi dependency hoạt động trở lại.

### Bước 5: Xác minh suppression không che giấu sự cố

- Kiểm tra target alert nào đang bị inhibit hoặc group.
- Xác nhận dashboard vẫn thể hiện số instance và phạm vi ảnh hưởng.
- Kiểm tra alert độc lập vẫn đến đúng receiver.
- Xác minh notification được gửi lại khi source resolved nhưng target vẫn firing.
- Gỡ silence không còn cần thiết.

### Bước 6: Đóng incident và cải thiện

Ghi lại số alert ban đầu, số notification sau grouping, alert bị inhibit, thời gian phát hiện, thời gian người trực xác định nguyên nhân và các tín hiệu bị bỏ sót. Cập nhật dependency map, fingerprint, route, rule và runbook. Không chỉ giảm số lượng notification; phải xác minh thời gian phản hồi và khả năng phát hiện không xấu đi.

## Chỉ số đánh giá chất lượng hệ thống alert

Để biết chính sách có hiệu quả, theo dõi:

- Tổng số alert firing và số fingerprint duy nhất.
- Số notification gửi trên mỗi incident.
- Tỷ lệ duplicate hoặc notification được gộp.
- Số alert bị inhibit, silence hoặc rate-limit.
- Tỷ lệ alert không có owner hoặc route.
- Tỷ lệ page được xác nhận là actionable.
- Tỷ lệ page không cần hành động hoặc false positive.
- Thời gian từ alert đầu tiên đến khi xác định incident/root cause.
- Thời gian từ alert đến acknowledgement và mitigation.
- Số incident bị bỏ lỡ hoặc phát hiện muộn do suppression.
- Tần suất flapping và số lần alert tái phát sau resolve.

Một chỉ số như “giảm 80% notification” không đủ để kết luận thành công. Nếu số page giảm nhưng incident được phát hiện muộn hơn hoặc impact tăng, chính sách đã làm giảm độ nhạy quá mức. Đánh giá cả noise reduction và detection effectiveness.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- Alert inventory có tên, severity, owner, điều kiện và runbook.
- Fingerprint dùng labels ổn định, không chứa cardinality cao hoặc định danh người dùng.
- Grouping phù hợp theo service, environment, region và dependency.
- Dependency map thể hiện caller, dependency, failure domain và owner.
- Inhibition rules có source, target, label equality và phạm vi rõ ràng.
- Silence có matcher hẹp, lý do, owner và expiry; maintenance window được kiểm soát.
- Rate limiting có cách báo storm và không âm thầm bỏ alert critical.
- Business impact alerts vẫn được giữ khi suppress symptom kỹ thuật.
- Route/receiver được kiểm thử và không có alert rơi vào default receiver không được giám sát.
- Dashboard cho thấy trạng thái alert đã group, inhibit, silence hoặc rate-limit.
- Test cases bao gồm duplicate, multi-region, flapping, dependency failure và lỗi độc lập đồng thời.
- Runbook có quy trình xử lý alert storm và xác minh suppression.
- Metrics đánh giá noise, actionability, detection time và missed incident.
- Có owner định kỳ rà soát rule và thay đổi dependency map.

Nếu đội ngũ không biết alert nào bị suppress, không có cách nhận diện incident độc lập hoặc silence production không có expiry, hệ thống cảnh báo có thể tạo điểm mù vận hành. ORR cần ghi rõ rủi ro, owner và điều kiện phải hoàn tất trước khi bàn giao.

## Những sai lầm thường gặp

- **Gộp quá rộng:** sự cố độc lập bị đưa vào cùng một notification và khó định tuyến.
- **Fingerprint có pod ID:** mỗi pod tạo alert riêng, không giảm được storm.
- **Fingerprint bỏ region/environment:** gộp nhầm sự cố ở failure domain khác nhau.
- **Inhibit tất cả symptom:** che khuất business impact hoặc rủi ro dữ liệu.
- **Dựa vào thời gian để kết luận nguyên nhân:** hai alert xuất hiện gần nhau chưa chắc có quan hệ nhân quả.
- **Silence không expiry:** cảnh báo production có thể bị tắt vô thời hạn.
- **Rate-limit không có overflow signal:** alert critical có thể bị bỏ mà không ai biết.
- **Group wait quá dài:** làm chậm page khi có sự cố nghiêm trọng.
- **Repeat interval quá ngắn:** người trực nhận quá nhiều thông báo lặp.
- **Không kiểm tra route mặc định:** alert không có owner vẫn bị gửi đến nơi không ai theo dõi.
- **Chỉ đo số notification:** giảm noise nhưng không đo missed incident hoặc detection delay.
- **Không kiểm thử sau khi đổi dependency:** inhibition rule cũ có thể suppress sai phạm vi.

## Duy trì chính sách sau khi triển khai

Service owner chịu trách nhiệm về alert gắn với hành trình và SLO; team owner duy trì route và runbook; platform/observability team quản lý alerting pipeline, grouping, deduplication, inhibition và rate limiting; dependency owner duy trì service map và xác nhận quan hệ lỗi; SRE/operations đánh giá noise, actionability và hiệu quả phát hiện.

Rà soát lại khi thêm service hoặc dependency, đổi label, chuyển region, thay alert receiver, thay SLO hoặc thay cấu trúc on-call. Sau mỗi incident, kiểm tra alert nào bị lặp, alert nào đến muộn, rule nào suppress quá rộng và thông tin nào người trực còn thiếu. Định kỳ thử nghiệm expiry của silence, route fallback và hành vi khi alert receiver bị gián đoạn.

Giảm cảnh báo trùng lặp, nhiễu và chuỗi cảnh báo phụ thuộc giúp người trực tập trung vào nguyên nhân và tác động thực tế. Khi fingerprint ổn định, grouping đúng phạm vi, inhibition có điều kiện, silence có thời hạn và alert nghiệp vụ vẫn được giữ, hệ thống cảnh báo có thể giảm tải thông báo mà vẫn duy trì khả năng phát hiện sự cố cần hành động.
