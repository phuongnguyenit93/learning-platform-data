# Chống cảnh báo lặp, dao động quanh ngưỡng và sai lệch do dữ liệu muộn

> **Chương:** Dashboard và cảnh báo. **Phạm vi:** thiết kế alert ổn định cho telemetry InfluxDB; phân biệt deduplication của alert instance với grouping của notification; giảm flapping bằng hysteresis, pending period và keep-firing; xử lý sự kiện đến muộn bằng event-time window, allowed lateness và quy trình correction. Ví dụ dùng database/bucket **telemetry**, table/measurement **env_sensor**, tags **site**/**device_id** và field **temperature_c**.

Một hệ thống cảnh báo time-series có thể gửi quá nhiều thông báo dù chỉ có một sự cố. Một cảm biến dao động quanh ngưỡng có thể làm alert chuyển liên tục giữa firing và resolved. Nhiều thiết bị cùng lỗi có thể tạo hàng chục thông báo riêng. Dữ liệu gửi trễ có thể khiến cảnh báo xuất hiện muộn, biến mất rồi xuất hiện lại, hoặc không được phát hiện nếu timestamp đã rơi khỏi cửa sổ truy vấn.

Giải quyết ba vấn đề này cần ba cơ chế khác nhau:

- **Deduplication và grouping:** xác định một alert instance bằng bộ labels ổn định, sau đó gom nhiều instance liên quan thành notification phù hợp.
- **Hysteresis và lifecycle:** dùng ngưỡng kích hoạt/ngưỡng phục hồi riêng, pending period và keep-firing để trạng thái không đổi theo từng dao động ngắn.
- **Event-time và allowed lateness:** phân biệt thời điểm sự kiện xảy ra với thời điểm dữ liệu đến; chỉ kết luận một cửa sổ đã hoàn tất sau khoảng trễ cho phép và có cách xử lý dữ liệu đến muộn hơn giới hạn đó.

Các cơ chế này bổ trợ nhau nhưng không thay thế nhau. Group wait không phải thời gian chờ dữ liệu; pending period không phải watermark; keep-firing không tự chống ghi trùng; và việc InfluxDB nhận một point muộn không có nghĩa một alert rule đã đánh giá lại toàn bộ lịch sử.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt alert instance, notification group, notification deduplication và idempotency ở receiver.
2. Chọn labels ổn định để nhận diện thiết bị, dịch vụ, site và mức độ cảnh báo.
3. Cấu hình notification policy để gom cảnh báo và đặt group wait, group interval, repeat interval.
4. Giải thích vì sao repeat interval chỉ gửi nhắc lại, không sửa lỗi flapping.
5. Thiết kế hysteresis với firing threshold và recovery threshold.
6. Dùng pending period và keep-firing để lọc dao động ngắn và giữ trạng thái trong giai đoạn phục hồi.
7. Phân biệt No Data với một alert instance bị stale do thiếu một series.
8. Phân biệt event time, ingest time, processing time và thời điểm Grafana đánh giá.
9. Thiết kế cửa sổ truy vấn có allowed lateness và watermark.
10. Viết truy vấn InfluxQL, Flux và SQL có time range phù hợp.
11. Xử lý dữ liệu đến sau watermark bằng replay/backfill hoặc correction record.
12. Tránh dựa vào duplicate-point overwrite để sửa dữ liệu trên InfluxDB 3.
13. Kiểm thử notification dedup, hysteresis, late data và recovery trước khi bật production.
14. Thiết lập runbook để điều tra cảnh báo trùng, dao động hoặc sai lệch thời gian.

## 2. Phân biệt alert instance và notification

### 2.1 Alert rule có thể tạo nhiều alert instance

Một Grafana-managed alert rule có thể trả về nhiều series. Mỗi bộ dimensions/labels tạo một alert instance riêng. Ví dụ rule kiểm tra nhiệt độ cao có thể tạo các instance:

| alertname | site | device_id | severity |
|---|---|---|---|
| TemperatureHigh | hcm | sensor-01 | warning |
| TemperatureHigh | hcm | sensor-02 | warning |
| TemperatureHigh | dn | sensor-07 | critical |

Mỗi instance có lifecycle và trạng thái riêng. Một rule có thể đang Firing cho sensor-01, Pending cho sensor-02 và Normal cho sensor-07. Không nên coi một alert rule là một cảnh báo duy nhất cho mọi thiết bị.

### 2.2 Notification là thông điệp gửi đến contact point

Sau khi alert instance chuyển trạng thái cần thông báo, notification policy quyết định:

- Contact point nhận thông báo.
- Alert nào được gom vào cùng notification.
- Thời điểm gửi thông báo đầu tiên.
- Khi nào gửi thông báo về thay đổi trong nhóm.
- Khi nào nhắc lại một nhóm vẫn đang firing.

Vì vậy, 10 alert instance có thể được gửi trong một notification nếu cùng notification group. Việc gom không xóa 10 instance và cũng không làm thay đổi trạng thái của chúng.

### 2.3 Ba lớp chống trùng

| Lớp | Câu hỏi cần trả lời | Cơ chế |
|---|---|---|
| Alert identity | Hai kết quả có phải cùng một alert instance không? | Bộ labels ổn định của instance |
| Notification grouping | Nhiều instance có nên được gửi chung không? | Notification policy và Group by |
| Receiver idempotency | Một notification/request bị gửi lại có tạo tác dụng phụ lần nữa không? | Idempotency key hoặc dedup logic ở hệ thống nhận |

Grafana/Alertmanager deduplicate notification dựa trên trạng thái và fingerprint của alert labels. Nếu receiver tạo ticket, gửi SMS hoặc gọi webhook có tác dụng phụ, receiver vẫn nên có cơ chế chống tạo ticket/message trùng theo alert identity hoặc incident key.

## 3. Thiết kế labels ổn định

### 3.1 Labels dùng để định danh và định tuyến

Một bộ labels phù hợp cho cảnh báo cảm biến:

```text
alertname = TemperatureHigh
environment = production
team = platform
site = hcm
device_id = sensor-01
severity = warning
```

Chọn labels theo hai mục tiêu:

- Định danh đúng thực thể bị ảnh hưởng: site, device_id, service, cluster.
- Định tuyến đúng đội/người xử lý: team, severity, environment.

Một alert instance chỉ nên đại diện cho một thực thể hoặc một nhóm thực thể có cùng hành động xử lý. Nếu cần theo dõi từng thiết bị riêng, giữ device_id trong labels. Nếu mục tiêu là cảnh báo ở cấp site, query phải aggregate theo site và không trả riêng từng device.

### 3.2 Không đưa giá trị thay đổi liên tục vào labels

Không dùng các giá trị sau làm label nếu chúng thay đổi theo mỗi lần đánh giá:

- Giá trị đo hiện tại như temperature=81.7.
- Timestamp của lần query.
- Request ID ngẫu nhiên.
- UUID sinh mới mỗi lần chạy.
- Nội dung error message có chứa giá trị động.

Nếu giá trị thay đổi trở thành label, fingerprint của alert thay đổi; hệ thống có thể coi đó là instance mới và gửi thông báo mới dù sự cố thực tế không đổi.

Đưa thông tin động vào **annotations** như summary, description, current_value, event_time hoặc runbook_url. Labels dùng để nhận diện; annotations dùng để mô tả.

### 3.3 Giữ cardinality ở mức có chủ đích

device_id có thể tạo nhiều alert instance, nhưng đó là lựa chọn có chủ đích khi cần xử lý từng thiết bị. Tránh đưa event_id, timestamp nanosecond hoặc request UUID vào labels. Các nhãn có giá trị gần như duy nhất cho mỗi sample làm số alert instance tăng mạnh và khiến grouping kém hiệu quả.

Nếu hàng nghìn cảm biến cùng lỗi do một gateway/site, có thể tạo thêm rule tổng hợp ở cấp gateway/site để báo nguyên nhân chung; giữ rule per-device để phục vụ drill-down khi cần.

### 3.4 Một bộ labels mẫu

| Thuộc tính | Đặt ở đâu | Lý do |
|---|---|---|
| alertname | Label | Tên loại sự cố |
| team | Label | Định tuyến |
| severity | Label | Ưu tiên xử lý |
| site | Label | Nhóm theo địa điểm |
| device_id | Label khi cần alert per-device | Nhận diện thiết bị |
| current_temperature | Annotation | Thay đổi theo lần đánh giá |
| threshold | Annotation | Giá trị cấu hình/mô tả |
| event_time | Annotation | Thời điểm dữ liệu |
| runbook_url | Annotation | Hướng dẫn xử lý |

## 4. Notification policy: grouping, dedup và repeat

Grafana notification policies là một cây policy. Alert instance được so khớp bằng labels; policy phù hợp chọn contact point, grouping và timing.

### 4.1 Group by

Mặc định Grafana group theo alert rule, cụ thể theo labels alertname và grafana_folder. Có thể thay đổi Group by theo mục tiêu vận hành.

Ví dụ:

| Group by | Kết quả |
|---|---|
| alertname, team | Gom các instance cùng loại sự cố và cùng đội |
| team, site | Một notification cho các sự cố tại cùng site/đội |
| alertname, site | Gom theo loại cảnh báo tại một địa điểm |
| alertname, team, device_id | Hầu như mỗi thiết bị thành một nhóm riêng |
| Không có labels trong Group by | Một nhóm chung cho mọi alert khớp policy |

Grafana group những alert có cùng chính xác giá trị của các labels được chọn. Nếu Group by gồm device_id, hai thiết bị khác nhau không nằm cùng nhóm.

Ví dụ một site có 20 cảm biến vượt ngưỡng. Nếu Group by là team, site, Grafana có thể gửi một notification gồm 20 alert instances cho đội phụ trách site đó. Nếu Group by có thêm device_id, sẽ có nhiều notification group hơn.

### 4.2 Ba timer không có cùng chức năng

| Timer | Mặc định thường gặp | Ý nghĩa |
|---|---:|---|
| Group wait | 30 giây | Chờ alert liên quan đến nhóm mới đến trước notification đầu tiên |
| Group interval | 5 phút | Khoảng chờ giữa các lần kiểm tra thay đổi của nhóm sau notification đầu |
| Repeat interval | 4 giờ | Nhắc lại nếu nhóm không đổi nhưng vẫn firing |

Các giá trị mặc định có thể thay đổi theo phiên bản hoặc cấu hình; kiểm tra deployment thực tế trước khi dùng chúng làm SLA.

**Group wait** giúp gom những alert đến gần nhau vào notification đầu tiên. Nó không trì hoãn evaluation và không chờ InfluxDB nhận dữ liệu muộn.

**Group interval** quyết định nhịp gửi thông báo khi nhóm có thay đổi, ví dụ một instance mới firing hoặc một instance được resolved.

**Repeat interval** gửi nhắc lại khi nhóm vẫn không thay đổi và còn firing. Repeat interval phải lớn hơn hoặc bằng group interval và là bội số của group interval; nếu không, Grafana điều chỉnh lên bội số phù hợp.

### 4.3 Ví dụ cấu hình notification policy

Giả sử đội Platform muốn nhận một thông báo cho mỗi site có cảm biến nhiệt độ cao:

- Matching labels: severity=~"warning|critical" và team="platform".
- Group by: alertname, team, site.
- Group wait: 30 giây.
- Group interval: 5 phút.
- Repeat interval: 4 giờ.
- Contact point: kênh on-call của Platform.

Nếu có một sự cố ảnh hưởng 12 cảm biến cùng site, notification đầu tiên có thể chứa các instance đã đến trong group wait. Khi một instance mới xuất hiện sau đó, thay đổi được gửi theo group interval.

Không chọn repeat interval quá ngắn chỉ để bù cho việc notification đầu tiên thiếu thông tin. Hãy kiểm tra query, labels và group wait trước.

## 5. Inhibition, silence và mute timing

### 5.1 Inhibition cho sự cố nguyên nhân gốc

Inhibition suppress notification của alert phụ khi một alert nguyên nhân gốc đang firing và labels thỏa điều kiện khớp.

Ví dụ:

- Source alert: GatewayDown, labels site=hcm, gateway_id=gw-01.
- Target alerts: SensorUnreachable, labels site=hcm, gateway_id=gw-01, device_id=....

Khi GatewayDown firing, notification của các SensorUnreachable tương ứng có thể bị inhibit. Các alert phụ vẫn tồn tại để xem trong Grafana; inhibition chỉ ngăn notification bị trùng lặp về cùng một nguyên nhân.

Theo tài liệu Grafana hiện hành, inhibition rules được ghi nhận từ Grafana 13 trở lên, quản lý qua App Platform API v1beta1 và chưa có giao diện quản trị chuyên dụng. Cấu hình sai matcher có thể âm thầm suppress cảnh báo quan trọng. Chỉ dùng khi đã kiểm thử matcher và hiểu rõ hệ quả; với bảo trì có thời gian xác định, silence hoặc mute timing thường dễ kiểm soát hơn.

### 5.2 Silence

Silence suppress notification cho các alert khớp label matcher trong khoảng thời gian cố định. Nó không dừng evaluation và không xóa alert instance.

Dùng silence cho một incident đang được xử lý hoặc một đợt bảo trì có thời gian bắt đầu/kết thúc cụ thể. Matcher phải đủ hẹp, ví dụ site=hcm, device_id=sensor-01, alertname=TemperatureHigh; tránh silence toàn bộ severity=critical nếu không có chủ đích.

### 5.3 Mute timing và active time interval

Mute timing suppress notification theo lịch lặp, ví dụ thời gian bảo trì định kỳ. Active time interval chỉ cho phép notification trong các khoảng thời gian đã khai báo. Chúng không ngừng alert evaluation và chỉ được gắn vào child notification policy theo tài liệu hiện hành.

### 5.4 Phân biệt các cơ chế

| Cơ chế | Dừng evaluation? | Suppress notification? | Trường hợp dùng |
|---|---|---|---|
| Pause alert rule | Có | Có, vì không tạo alert instance mới | Tạm dừng rule để điều chỉnh |
| Silence | Không | Có | Incident/maintenance có thời hạn |
| Mute timing | Không | Có | Lịch bảo trì định kỳ |
| Inhibition | Không | Có, khi source alert khớp | Suppress alert phụ do cùng nguyên nhân |
| Notification grouping | Không | Gom nhiều alert thành ít notification | Giảm số thông điệp |
| Repeat interval | Không | Điều tiết nhắc lại | Nhắc sự cố kéo dài |

Không dùng silence hoặc mute timing để sửa một rule sai. Rule vẫn đánh giá và alert instance vẫn xuất hiện; chỉ thông báo bị chặn.

## 6. Hysteresis: tách ngưỡng kích hoạt và ngưỡng phục hồi

### 6.1 Vì sao một ngưỡng tạo flapping?

Giả sử nhiệt độ đo được quanh ngưỡng 80°C:

```text
79.8 → 80.2 → 79.9 → 80.4 → 79.7 → 80.1
```

Nếu rule fire khi temperature > 80 và resolve ngay khi temperature <= 80, trạng thái có thể đổi nhiều lần trong vài phút. Mỗi lần chuyển sang firing/resolved có thể tạo notification mới.

### 6.2 Dùng recovery threshold

Hysteresis đặt hai ngưỡng:

- **Firing threshold:** bắt đầu cảnh báo khi nhiệt độ đạt hoặc vượt 80°C.
- **Recovery threshold:** chỉ cho phép phục hồi khi nhiệt độ giảm xuống 75°C hoặc thấp hơn.

```mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Pending: value >= 80
    Pending --> Normal: value <= 75 before pending expires
    Pending --> Alerting: value >= 80 for pending period
    Alerting --> Recovering: value <= 75
    Recovering --> Alerting: value >= 80 before keep-firing ends
    Recovering --> Normal: keep-firing period elapsed
```

Khi giá trị từ 80.2 giảm về 79.9, alert vẫn ở trạng thái firing vì chưa xuống ngưỡng phục hồi 75. Điều này tránh việc một dao động nhỏ quanh 80 tạo chuỗi firing/resolved.

### 6.3 Cấu hình Custom recovery threshold trong Grafana

Với Grafana-managed alert rule, Threshold expression có thể cấu hình **Custom recovery threshold**:

1. Query trả về giá trị cần theo dõi, ví dụ maximum temperature theo device.
2. Thêm Reduce expression để lấy giá trị cuối, max hoặc reducer phù hợp với query.
3. Thêm Threshold expression với điều kiện Is above or equal to 80.
4. Bật Custom recovery threshold và đặt ngưỡng phục hồi 75.
5. Đặt Threshold expression làm alert condition.
6. Preview với dữ liệu vượt ngưỡng, dữ liệu giảm nhẹ và dữ liệu xuống dưới recovery threshold.

Recovery threshold áp dụng khi Threshold expression là alert condition. Không giả định mọi kiểu expression hoặc mọi datasource-managed alert rule đều có cùng chức năng; kiểm tra phiên bản Grafana và loại rule đang dùng.

### 6.4 Chọn ngưỡng theo đặc tính thiết bị

Không lấy khoảng cách giữa hai ngưỡng theo cảm tính. Xem xét:

- Sai số cảm biến và độ phân giải phép đo.
- Biên độ dao động bình thường.
- Tốc độ thay đổi nhiệt độ/áp suất.
- Thiệt hại nếu phát hiện trễ.
- Khoảng cách an toàn giữa ngưỡng cảnh báo và ngưỡng nguy hiểm.

Ví dụ, nếu sai số cảm biến ±0.5°C và dao động bình thường ±1°C, đặt recovery threshold thấp hơn firing threshold 0.1°C có thể chưa đủ để chống flapping. Nếu nhiệt độ tăng rất nhanh, recovery threshold quá thấp có thể giữ alert firing lâu sau khi sự cố đã được khắc phục. Hãy kiểm thử trên dữ liệu lịch sử.

## 7. Pending period và Keep firing for

### 7.1 Pending period lọc vi phạm ngắn

Khi điều kiện lần đầu đúng, alert instance vào Pending. Nếu điều kiện tiếp tục đúng đủ thời gian pending, instance mới chuyển sang Alerting/Firing.

Ví dụ:

- Evaluation interval: 30 giây.
- Firing threshold: 80°C.
- Pending period: 2 phút.

Một spike 10 giây vượt 80°C rồi trở lại bình thường có thể hết trước khi pending period hoàn tất. Spike kéo dài qua các lần đánh giá mới chuyển sang firing.

Pending period không bảo đảm mọi sample trong khoảng thời gian đều vượt ngưỡng; nó phụ thuộc kết quả của từng lần evaluation và query/aggregation đang dùng.

### 7.2 Keep firing for giữ trạng thái trong giai đoạn phục hồi

Khi điều kiện không còn đúng hoặc alert đạt recovery threshold, Keep firing for có thể giữ instance ở Recovering trước khi chuyển Normal/Resolved.

Ví dụ đặt Keep firing for 1 phút để tránh một lần đọc thấp bất thường làm alert resolved ngay. Nếu điều kiện trở lại trong thời gian này, alert quay lại firing mà không tạo chuỗi notification mới.

### 7.3 Không cộng nhầm ba khoảng thời gian

| Tham số | Mục đích | Ảnh hưởng |
|---|---|---|
| Allowed lateness / query offset | Chờ dữ liệu đến muộn | Trễ thời điểm đánh giá sự kiện |
| Pending period | Xác nhận điều kiện tồn tại đủ lâu | Trễ thời điểm bắt đầu firing |
| Keep firing for | Giữ alert sau khi điều kiện đã phục hồi | Trễ thời điểm resolved |

Tổng thời gian từ lúc sự kiện xảy ra đến lúc thông báo có thể gồm cả allowed lateness, pending period, evaluation interval và group wait. Cần tính latency budget để không làm cảnh báo quan trọng đến quá trễ.

### 7.4 Ví dụ timeline

Giả sử:

- Allowed lateness: 2 phút.
- Evaluation interval: 30 giây.
- Pending period: 2 phút.
- Group wait: 30 giây.
- Keep firing for: 1 phút.

Một sự kiện xảy ra lúc 10:00, được ingest lúc 10:01:20. Cửa sổ event-time kết thúc tại 10:00 chưa được coi là hoàn tất cho tới khi watermark vượt 10:00, tức khoảng 10:02. Sau đó rule cần xác nhận điều kiện trong pending period; notification đầu tiên còn có thể chờ group wait. Vì vậy thông báo có thể đến muộn vài phút sau event time.

Các giá trị trên chỉ minh họa. Đặt allowed lateness dựa trên phân bố ingest lag thực tế và mức trễ nghiệp vụ cho phép.

## 8. No Data và stale alert instance

Dữ liệu muộn có thể khiến một series chưa xuất hiện ở lần evaluation đầu, rồi xuất hiện ở lần sau. Cần phân biệt:

- **No Data:** query chạy thành công nhưng toàn bộ kết quả rỗng hoặc null theo điều kiện No Data.
- **Stale alert instance:** query vẫn trả về các series khác, nhưng một dimensions/series từng có trước đó biến mất trong nhiều lần evaluation liên tiếp.

Grafana-managed alert rules có thiết lập **Missing series evaluations to resolve**. Tài liệu hiện hành mô tả mặc định 2 evaluation intervals trước khi instance bị coi là stale và resolved. Điều chỉnh số lần này nếu nguồn dữ liệu thường đến trễ, nhưng không tăng vô hạn để che giấu lỗi ingest.

Ví dụ rule trả về 100 thiết bị; sensor-01 biến mất nhưng 99 thiết bị khác vẫn có dữ liệu. Đây là trường hợp stale instance của sensor-01. Nếu query không trả về thiết bị nào, đó có thể là No Data hoặc lỗi query tùy trạng thái evaluation.

Đặt chính sách No Data riêng với cảnh báo nhiệt độ. Mất dữ liệu cảm biến có thể là một sự cố khác cần cảnh báo SensorDataMissing, không nên mặc định coi giá trị rỗng là nhiệt độ bình thường.

## 9. Dữ liệu muộn: event time và ingest time

### 9.1 Bốn khái niệm thời gian

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Event time | Thời điểm sự kiện thực sự xảy ra | Cảm biến đo lúc 10:00 |
| Ingest time | Thời điểm server nhận dữ liệu | Telegraf gửi lúc 10:01:20 |
| Processing time | Thời điểm pipeline xử lý batch | Worker xử lý lúc 10:01:25 |
| Evaluation time | Thời điểm Grafana đánh giá alert rule | Rule chạy lúc 10:02 |

InfluxDB time column thường đại diện event timestamp được gửi trong Line Protocol. Query lọc theo time sẽ tìm theo timestamp đó, không theo thứ tự dữ liệu đến server.

Nếu cảm biến gửi sample có event time 10:00 nhưng đến InfluxDB lúc 10:05, query WHERE time >= now() - 1m lúc 10:05 sẽ không thấy sample đó. Dữ liệu vẫn tồn tại trong database nếu được ghi thành công, nhưng cửa sổ truy vấn hiện tại không bao phủ timestamp cũ.

### 9.2 Lưu dấu ingest lag

Ở collector hoặc ingestion service, tính:

```text
ingest_lag_ms = received_at - event_time
```

Có thể ghi ingest_lag_ms thành field số để đo phân bố trễ. Nếu cần điều tra chính xác, giữ thêm source event ID và timestamp nhận dữ liệu trong hệ thống ingest/audit.

Ví dụ Line Protocol minh họa:

```text
env_sensor,site=hcm,device_id=s-01 temperature_c=82.4,ingest_lag_ms=145000i 1796647200000000000
```

Trong ví dụ, timestamp cuối là event time của phép đo; ingest_lag_ms là độ trễ do collector tính. Đồng bộ clock bằng NTP và kiểm tra event timestamp từ thiết bị để tránh clock skew bị hiểu nhầm là late arrival.

### 9.3 Không thay event time bằng ingest time tùy tiện

Nếu ghi time=received_at thay vì event time, biểu đồ phản ánh lúc hệ thống nhận dữ liệu chứ không phải lúc sự kiện xảy ra. Điều đó có thể làm sai phân tích tốc độ thay đổi, tổng hợp theo phút và tương quan giữa cảm biến.

Nếu cần cả hai trục thời gian, giữ event time là timestamp chính của measurement phục vụ phân tích sự kiện; lưu ingest lag hoặc received-at metadata riêng. Với pipeline cần audit correction, cân nhắc một bảng append-only riêng có timestamp nhận dữ liệu làm time và event ID/event time gốc làm field.

## 10. Allowed lateness và watermark

### 10.1 Allowed lateness là gì?

Allowed lateness là khoảng thời gian hệ thống chấp nhận một event đến sau event time mà vẫn được tính vào cửa sổ phân tích ban đầu.

Ví dụ, nếu phần lớn sample đến trong vòng 90 giây và có một số trường hợp tới 110 giây, có thể đặt allowed lateness 2 phút sau khi xác minh bằng số liệu. Đây là tham số thiết kế của pipeline/alert query; không nên mặc định InfluxDB hoặc Grafana tự suy ra giới hạn này.

### 10.2 Watermark là mốc hoàn tất do ứng dụng xác định

Một cách định nghĩa đơn giản:

```text
watermark = current_processing_time - allowed_lateness
```

Một cửa sổ event-time [10:00, 10:01) chỉ được coi là hoàn tất khi watermark đã vượt 10:01. Trước mốc đó, dữ liệu muộn vẫn có thể đến và làm thay đổi kết quả của cửa sổ.

Watermark trong ví dụ là chính sách của hệ thống, không phải một cột hay tính năng tự động của InfluxDB. Grafana alert rule cũng không tự duy trì watermark cho mọi measurement. Bạn phải thể hiện chính sách bằng query window, query offset, scheduled aggregation hoặc logic của ứng dụng.

### 10.3 Cửa sổ có độ trễ

Giả sử:

- Window cần đánh giá: 10 phút.
- Allowed lateness: 2 phút.
- Evaluation hiện tại: 10:20.

Cửa sổ đã đủ điều kiện kết thúc là [10:08, 10:18), vì watermark bằng 10:18. Query có thể đọc từ 10:08 tới trước 10:18 thay vì bao gồm hai phút gần nhất.

```mermaid
flowchart LR
    A["Event time window<br/>10:08–10:18"] --> B["Allowed lateness<br/>2 phút"]
    B --> C["Watermark<br/>10:18"]
    C --> D["Evaluation<br/>10:20"]
    D --> E["Alert result"]
```

Cách này tăng độ trễ phát hiện nhưng giảm khả năng kết luận sai do dữ liệu chưa đến. Với cảnh báo an toàn cần phản ứng tức thời, có thể dùng một rule nhanh trên ingest/processing time và một rule event-time đã chờ đủ lateness để xác nhận/correction.

### 10.4 Chọn allowed lateness bằng dữ liệu

Đo ingest lag trong một khoảng đủ dài, theo site, thiết bị, loại mạng và thời điểm tải cao. Xem percentile (ví dụ p95/p99), độ lệch clock và thời gian retry của collector. Chọn giới hạn phù hợp với yêu cầu nghiệp vụ; đừng chọn chỉ dựa trên giá trị trung bình.

Nếu allowed lateness quá ngắn, nhiều event hợp lệ đến sau watermark và phải correction. Nếu quá dài, cảnh báo chậm và query phải đọc lại cửa sổ rộng hơn.

## 11. Truy vấn time window theo từng thế hệ InfluxDB

Ví dụ chung: rule đánh giá nhiệt độ cực đại theo thiết bị trong cửa sổ 10 phút đã kết thúc trước hiện tại 2 phút. Grafana đánh giá mỗi 30 giây. Khoảng [now-12m, now-2m) là event-time window; 2 phút cuối là allowed lateness.

### 11.1 InfluxQL cho InfluxDB 1.x và compatibility API

Ví dụ query:

```sql
SELECT max("temperature_c") AS "max_temperature_c"
FROM "env_sensor"
WHERE $timeFilter
  AND time < now() - 2m
  AND "site" = 'hcm'
GROUP BY time(1m), "device_id"
fill(null)
```

Cấu hình query range của alert rule để bắt đầu từ now-12m và kết thúc ở now. Điều kiện bổ sung time < now() - 2m loại phần thời gian chưa vượt watermark. Nếu Grafana/datasource phiên bản đang dùng không áp dụng $timeFilter trong alert query, đặt relative time range tương ứng trong query options và kiểm tra query thực tế trong Query inspector.

GROUP BY time(1m) tạo bucket phút; max() lấy peak trong mỗi bucket. Nếu muốn một giá trị duy nhất cho mỗi device trong cả 10 phút, dùng Reduce expression phù hợp trong Grafana hoặc query tổng hợp theo device mà không group theo time.

### 11.2 Flux cho InfluxDB 2.x

```flux
from(bucket: "telemetry")
  |> range(start: -12m, stop: -2m)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> filter(fn: (r) => r.site == "hcm")
  |> aggregateWindow(
      every: 1m,
      fn: max,
      createEmpty: false
  )
  |> group(columns: ["site", "device_id"])
```

stop: -2m loại hai phút gần nhất khỏi event-time window. Khi dùng trong Grafana, kiểm tra query editor và time range của alert rule để bảo đảm range được áp dụng như dự định. Không dùng Flux cho InfluxDB 3.x.

### 11.3 SQL cho InfluxDB 3.x

Ví dụ với Grafana SQL macro:

```sql
SELECT
  $__dateBin(time) AS time,
  site,
  device_id,
  MAX(temperature_c) AS max_temperature_c
FROM env_sensor
WHERE $__timeFilter(time)
  AND time < now() - INTERVAL '2 minutes'
  AND site = 'hcm'
GROUP BY $__dateBin(time), site, device_id
ORDER BY time
```

Đặt query range của alert rule từ now-12m tới now. Macro $__timeFilter(time) giới hạn phần đầu; điều kiện time < now() - INTERVAL '2 minutes' áp dụng allowed lateness. Query phải trả cột time nếu cần time-series frame. Dùng Query inspector để xác nhận SQL cuối cùng có đúng cả lower bound và upper bound.

### 11.4 Tránh cửa sổ trượt làm gửi lại cùng sự cố

Nếu mỗi lần evaluation query một cửa sổ trượt và trả lại cùng device, alert instance phải có labels ổn định để Grafana giữ cùng fingerprint. Không gắn window_start hoặc query_time thay đổi vào labels nếu muốn một incident kéo dài là cùng một alert instance.

Nếu cần mỗi cửa sổ là một sự kiện riêng (ví dụ báo cáo từng batch bị lỗi), tạo incident key theo window trong một hệ thống sự kiện riêng; không biến timestamp mỗi lần evaluation thành alert label cho cảnh báo trạng thái liên tục.

## 12. Dữ liệu đến sau watermark

### 12.1 Điều gì xảy ra nếu event đến muộn hơn allowed lateness?

Ví dụ cửa sổ [10:00, 10:01) đã được đánh giá lúc watermark vượt 10:01. Sau đó một sample có event time 10:00:40 mới đến lúc 10:05.

Nếu query chỉ xem cửa sổ gần nhất, sample này có thể không được nhìn thấy trong evaluation tiếp theo. Có ba cách xử lý:

1. **Rolling re-evaluation:** mỗi lần query đọc lại một horizon lịch sử đủ dài để bao phủ độ trễ tối đa dự kiến.
2. **Correction/backfill:** xác định event/window bị ảnh hưởng và chạy lại phép tổng hợp cho phạm vi đó.
3. **Late-data alert riêng:** đo ingest lag và cảnh báo khi tỷ lệ hoặc số lượng event vượt allowed lateness.

Không giả định Grafana sẽ tự chạy lại một alert rule cho mọi timestamp cũ chỉ vì InfluxDB vừa nhận thêm point.

### 12.2 Tách cảnh báo vận hành và cảnh báo chất lượng dữ liệu

Nên có các rule riêng:

- TemperatureHigh: giá trị nhiệt độ vượt ngưỡng trên event-time window.
- SensorDataLate: ingest lag vượt mức cho phép.
- SensorDataMissing: thiết bị không có sample trong khoảng kỳ vọng.
- LateCorrectionDetected: có correction/backfill ảnh hưởng một cửa sổ đã được đánh giá.

Cách tách này giúp người trực biết hệ thống đang gặp sự cố nhiệt độ thật, mất kết nối, hay chỉ là dữ liệu đến muộn.

### 12.3 Re-evaluate một horizon lịch sử

Nếu dữ liệu thường đến muộn tối đa 5 phút, có thể để alert query đọc lại một horizon 10–15 phút và chỉ phát notification khi trạng thái của incident thay đổi. Cách này làm query tốn thêm tài nguyên nhưng có thể phát hiện event đến trễ trong horizon.

Nếu cần đảm bảo tính đúng đắn cho cửa sổ đã đóng, dùng scheduled backfill/correction job với event ID và window key rõ ràng. Ghi log window_start, window_end, run_id, số event mới và số aggregate thay đổi để truy vết.

## 13. Duplicate point và correction theo phiên bản InfluxDB

### 13.1 InfluxDB 1.x/2.x (TSM)

Trong InfluxDB 1.x/2.x, point được nhận diện bởi measurement, tag set và timestamp. Ghi lại cùng identity sẽ hợp nhất field set; khi trùng field key, giá trị từ lần ghi mới được ưu tiên theo tài liệu TSM.

Điều đó có thể hữu ích khi collector gửi lại cùng một sample chưa đổi. Tuy nhiên, vẫn cần hiểu rằng đây là hành vi xử lý duplicate point của storage, không phải transaction hay idempotency cho webhook/notification.

### 13.2 InfluxDB 3 Core

Trong InfluxDB 3 Core, identity là table, tag set và timestamp. Duplicate writes hợp nhất field set, nhưng nếu hai write cùng đặt một field key với giá trị khác nhau thì kết quả giữ lại **không được bảo đảm theo thứ tự ghi**. Tài liệu cảnh báo không dựa vào overwrite cùng (time, tags) để tạo last-value view.

Vì vậy, không gửi một correction với cùng table/tag/timestamp và mong giá trị mới luôn thắng. Thời điểm flush, buffer, snapshot, compaction và node nhận write có thể ảnh hưởng kết quả.

### 13.3 Mô hình correction append-only

Với InfluxDB 3, một cách an toàn hơn là ghi correction thành record riêng, có timestamp nhận/correction mới để tạo identity riêng. Ví dụ table sensor_corrections:

```text
sensor_corrections,site=hcm,device_id=s-01 source_event_id="evt-9081",event_time_ns=1796647200000000000i,corrected_temperature_c=82.4,revision=2i 1796647500000000000
```

Trong ví dụ, time của record correction là thời điểm nhận correction; event_time_ns giữ thời điểm gốc của sự kiện. Ứng dụng/query có thể đối chiếu source_event_id và revision để xác định correction mới nhất. Đây là bảng audit/correction, không phải thay thế trực tiếp raw event table.

Nếu cần query ra một giá trị cuối cùng cho mỗi event, dùng logic chọn revision mới nhất ở lớp query/application hoặc materialize bảng dẫn xuất theo quy trình kiểm soát. Không dùng cùng point identity để ghi đè.

### 13.4 Dùng event identity và retention phù hợp

Giữ source event ID trong dữ liệu để tìm lại bản ghi bị sửa. Tránh thêm một tag ngẫu nhiên cho mọi correction nếu cardinality tăng quá nhanh; chọn tag dimensions có ích cho truy vấn và lưu ID/revision dưới dạng field nếu phù hợp.

Correction/audit table có thể có retention riêng vì thời gian lưu correction không nhất thiết giống raw telemetry. Sau khi backfill xong, xác minh số row, revision cuối và kết quả dashboard.

## 14. Thiết kế notification idempotent ở receiver

Grafana có thể deduplicate notification theo alert state và labels, nhưng một webhook receiver có thể nhận lại request do retry mạng, timeout hoặc cấu hình gửi nhiều lần.

Nếu receiver tạo ticket hoặc gọi API có tác dụng phụ:

1. Xác định incident key ổn định từ alertname, site, device_id hoặc service identity.
2. Lưu key và trạng thái xử lý trong kho có uniqueness/transaction.
3. Nếu key đã tồn tại, cập nhật incident hiện tại thay vì tạo ticket mới.
4. Khi alert resolved, đóng hoặc cập nhật cùng incident key.
5. Đặt TTL/chính sách lưu key đủ dài hơn repeat interval và thời gian retry tối đa.

Không dùng current value hoặc timestamp query làm incident key. Một alert instance có thể có nhiều giá trị đo khác nhau trong suốt incident nhưng vẫn là cùng một sự cố.

Ví dụ payload có các labels ổn định và annotations thay đổi:

```json
{
  "labels": {
    "alertname": "TemperatureHigh",
    "team": "platform",
    "site": "hcm",
    "device_id": "sensor-01",
    "severity": "warning"
  },
  "annotations": {
    "summary": "Nhiệt độ thiết bị vượt ngưỡng",
    "current_temperature": "82.4",
    "firing_threshold": "80",
    "recovery_threshold": "75"
  }
}
```

Receiver dùng labels để tìm incident; annotations cập nhật nội dung ticket/notification. Không tạo một ticket mới chỉ vì current_temperature thay đổi.

## 15. Quy trình điều tra cảnh báo lặp hoặc dao động

Khi một cảnh báo gửi quá nhiều hoặc đổi trạng thái liên tục:

1. **Xác định instance:** so sánh labels giữa các notification; xem device_id, site, alertname có ổn định không.
2. **Xác định nguồn trùng:** alert instance mới, notification group mới, repeat reminder hay receiver retry.
3. **Xem state history:** kiểm tra Normal → Pending → Alerting → Recovering → Normal.
4. **Xem query result:** so sánh giá trị thô và giá trị sau Reduce/Threshold.
5. **Kiểm tra ngưỡng:** thêm recovery threshold có đủ hysteresis không.
6. **Kiểm tra thời gian:** pending period, evaluation interval và keep-firing có phù hợp không.
7. **Kiểm tra grouping:** Group by có chứa label quá chi tiết hoặc label động không.
8. **Kiểm tra policy timers:** group wait, group interval và repeat interval.
9. **Kiểm tra receiver:** có idempotency key và logic update incident không.
10. **Kiểm tra dữ liệu:** event time, ingest lag, clock skew và late arrival.
11. **Kiểm tra No Data/stale:** instance biến mất vì thiếu sample hay query trả rỗng toàn bộ.
12. **Sửa ở đúng lớp:** query/labels, alert lifecycle, notification policy hoặc receiver.
13. **Chạy thử:** dùng dữ liệu replay/test để xác nhận trạng thái và số notification.
14. **Theo dõi sau sửa:** kiểm tra state history và notification log qua ít nhất một chu kỳ sự cố.

Không tăng repeat interval để che flapping. Repeat interval chỉ ảnh hưởng nhắc lại một nhóm không đổi; flapping cần recovery threshold, pending/keep-firing hoặc sửa query.

## 16. Kiểm thử các tình huống dữ liệu muộn

Một bộ test nên có các kịch bản:

| Kịch bản | Input | Kết quả mong đợi |
|---|---|---|
| Giá trị vượt ngưỡng ngắn | 81°C trong 20 giây, sau đó 79°C | Pending hết mà không firing nếu chưa đủ thời gian |
| Dao động quanh ngưỡng | 79.8, 80.2, 79.9, 80.3 | Không liên tục resolve khi chưa xuống recovery threshold |
| Phục hồi thật | 80.5 giảm về 74.5 | Instance vào Recovering rồi Normal theo keep-firing |
| Nhiều thiết bị cùng site lỗi | 10 device_id cùng firing | Nhiều instances nhưng được gom theo site/team |
| Alert phụ do gateway down | GatewayDown và SensorUnreachable cùng firing | Inhibition chỉ suppress target phù hợp nếu cấu hình hỗ trợ |
| Sample đến trong allowed lateness | Event 10:00 đến 10:01:30, lateness 2m | Sample được tính trước khi window hoàn tất |
| Sample đến sau watermark | Event 10:00 đến 10:05 | Late-data metric/rule hoặc correction job nhận diện |
| Một series mất dữ liệu | Chỉ sensor-01 biến mất, các series khác còn | Missing-series policy xử lý sau số evaluation đã chọn |
| Toàn bộ query rỗng | Không có series nào | No Data behavior riêng được kích hoạt |
| Retry webhook | Receiver nhận lại cùng incident | Cập nhật cùng incident, không tạo ticket mới |
| Duplicate point InfluxDB 3 | Cùng table/tag/time nhưng field khác | Không dựa vào overwrite để xác định revision cuối |

Dùng dữ liệu test riêng, không tạo cảnh báo thử trên contact point production nếu chưa có mute/silence và thông báo trước cho đội nhận.

## 17. Checklist vận hành

- [ ] Mỗi alert instance có labels ổn định và đủ để nhận diện thực thể.
- [ ] Không đưa timestamp/query value/request ID ngẫu nhiên vào labels.
- [ ] Giá trị đo động nằm trong annotations.
- [ ] Notification policy group theo team/site/alertname đúng mục tiêu.
- [ ] Group wait, group interval và repeat interval được chọn có chủ đích.
- [ ] Receiver có incident key/idempotency nếu tạo ticket hoặc side effect.
- [ ] Có recovery threshold khác firing threshold cho metric dễ dao động.
- [ ] Pending period lọc spike ngắn theo evaluation interval.
- [ ] Keep firing for phù hợp thời gian phục hồi và không che sự cố kéo dài.
- [ ] No Data và missing series được cấu hình riêng.
- [ ] Missing series evaluations to resolve phản ánh độ trễ dữ liệu thực tế.
- [ ] Event time được giữ riêng với ingest time/processing time.
- [ ] Collector/server clocks được đồng bộ và event timestamp được kiểm tra.
- [ ] Ingest lag được đo theo site/device hoặc nguồn dữ liệu.
- [ ] Allowed lateness dựa trên percentile ingest lag và SLA.
- [ ] Watermark được định nghĩa rõ trong query/pipeline, không giả định InfluxDB tự tạo.
- [ ] Query alert có time bounds và re-evaluation horizon phù hợp.
- [ ] Dữ liệu sau watermark có quy trình late-data alert hoặc backfill.
- [ ] InfluxDB 3 không dùng duplicate overwrite làm correction strategy.
- [ ] Correction/audit records có source event ID và revision.
- [ ] Dashboard/alert được kiểm thử với sample đến đúng giờ, muộn và trùng.
- [ ] Notification state history và delivery log được kiểm tra sau triển khai.

## 18. Kết luận

Chống cảnh báo lặp bắt đầu bằng alert identity ổn định và notification grouping đúng dimensions. Recovery threshold tạo khoảng cách giữa ngưỡng fire và ngưỡng resolve; pending period lọc vi phạm ngắn; keep-firing làm dịu giai đoạn phục hồi. Group wait, group interval và repeat interval chỉ điều khiển cách gửi notification, không thay đổi việc query và đánh giá dữ liệu.

Dữ liệu muộn cần được xử lý theo event time. Hãy đo ingest lag, chọn allowed lateness, định nghĩa watermark và chỉ coi cửa sổ đã hoàn tất khi vượt giới hạn đó. Query cần đọc lại một horizon phù hợp hoặc có quy trình correction/backfill cho event đến muộn hơn. Đặc biệt, InfluxDB 3 không bảo đảm overwrite duplicate point theo thứ tự ghi; hãy dùng record correction append-only và revision rõ ràng. Khi tách đúng alert identity, alert lifecycle, notification delivery và event-time processing, hệ thống giảm được thông báo trùng mà vẫn giữ khả năng phát hiện và truy vết sự cố.

### Tài liệu chính thức

- [Grafana — Alert rule evaluation](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/).
- [Grafana — Queries and conditions, including recovery threshold](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rules/queries-conditions/).
- [Grafana — Group alert notifications](https://grafana.com/docs/grafana/latest/alerting/fundamentals/notifications/group-alert-notifications/).
- [Grafana — Notification policies](https://grafana.com/docs/grafana/latest/alerting/fundamentals/notifications/notification-policies/).
- [Grafana — Inhibition rules](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/inhibition-rules/).
- [Grafana — Silences](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/create-silence/).
- [Grafana — Mute timings and active time intervals](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/mute-timings/).
- [Grafana — Stale alert instances](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/stale-alert-instances/).
- [InfluxDB 3 Core — Line Protocol and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB 3 Core — SQL basic query and time boundaries](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/).
- [InfluxDB 2 OSS — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
- [InfluxDB 1 OSS — Line Protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
