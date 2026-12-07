# Checks, notification rules và endpoints trong InfluxDB 2.x

> **Chương: Dashboard và cảnh báo.** Bài học thuộc module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, tập trung vào cách tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này trình bày hệ thống monitoring và alerting của InfluxDB OSS 2.x theo ba thành phần độc lập: check đánh giá dữ liệu và tạo trạng thái; notification rule chọn trạng thái, tag và lịch để quyết định lúc gửi; notification endpoint lưu thông tin kết nối tới dịch vụ nhận cảnh báo. Mục tiêu là xây dựng một đường cảnh báo có thể kiểm thử, truy vết và vận hành mà không nhầm trạng thái metric với thông báo đã gửi.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích luồng check → statuses → notification rule → endpoint → notifications trong InfluxDB 2.x.
2. Phân biệt threshold check, deadman check và custom check bằng Flux Task.
3. Chọn bucket, measurement, field, tag set, hàm aggregate và chu kỳ đánh giá phù hợp.
4. Hiểu các mức trạng thái crit, warn, info và ok.
5. Đọc các trường _level, _message, _check_id và tag tùy chỉnh trong dữ liệu trạng thái.
6. Tạo notification rule theo status, tag, Schedule Every và Offset.
7. Tạo endpoint HTTP, Slack Incoming Webhook hoặc PagerDuty.
8. Kiểm tra lịch sử trạng thái và lịch sử gửi notification.
9. Dùng monitor.check(), monitor.from(), monitor.logs() và các hàm state-change trong Flux.
10. Thiết kế điều kiện cảnh báo để giảm báo động giả, lặp thông báo và mất cảnh báo khi dữ liệu ngừng đến.
11. Quản lý tài nguyên monitoring qua HTTP API v2.
12. Phân biệt cơ chế InfluxDB 2.x với các hệ thống alerting của InfluxDB 3.x.

## 2. Kiến trúc monitoring và alerting của InfluxDB 2.x

Trong InfluxDB 2.x, check và notification không phải cùng một đối tượng. Một check tạo ra trạng thái từ dữ liệu chuỗi thời gian. Notification rule đọc trạng thái đó và quyết định có gửi thông báo hay không. Endpoint mô tả nơi gửi và thông tin xác thực cần thiết.

```mermaid
flowchart TD
    A["Telegraf / ứng dụng ghi metrics"] --> B["Bucket dữ liệu"]
    B --> C["Check: query + điều kiện"]
    C --> D["statuses trong _monitoring"]
    D --> E["Notification rule: status + tags + schedule"]
    E --> F["Notification endpoint"]
    F --> G["HTTP / Slack / PagerDuty"]
    E --> H["notifications trong _monitoring"]
    H --> I["Notification history"]
    D --> J["Check status history"]
```

Luồng có năm bước:

1. **Thu thập:** Telegraf hoặc ứng dụng ghi metrics vào bucket, ví dụ measurement disk với field used_percent và tag host.
2. **Đánh giá:** check chạy query theo lịch, áp dụng ngưỡng hoặc kiểm tra dữ liệu không còn xuất hiện.
3. **Lưu trạng thái:** InfluxDB ghi kết quả vào measurement statuses trong system bucket _monitoring.
4. **Chọn thông báo:** notification rule lọc trạng thái theo mức _level và tag, rồi đánh giá theo lịch riêng.
5. **Gửi và ghi nhận:** endpoint chuyển thông báo tới hệ thống bên ngoài; InfluxDB lưu sự kiện notification trong measurement notifications của _monitoring.

Hai measurement hệ thống này giúp tách biệt “điều kiện đang ở trạng thái nào” và “thông báo nào đã được tạo”. Một trạng thái crit có thể tồn tại ngay cả khi chưa có notification rule phù hợp hoặc endpoint gửi thất bại.

### 2.1. Vai trò của ba đối tượng

| Đối tượng | Câu hỏi nó trả lời | Nội dung chính |
|---|---|---|
| Check | Dữ liệu hiện tại có bất thường không? | Query, điều kiện, lịch đánh giá, trạng thái và message |
| Notification rule | Trạng thái nào cần gửi, gửi khi nào? | Mức trạng thái, tag filter, Schedule Every, Offset và endpoint |
| Notification endpoint | Gửi tới đâu và xác thực thế nào? | Destination type, URL/webhook, credentials hoặc routing key |

Ví dụ: check disk usage phát trạng thái warn hoặc crit cho từng host. Rule chỉ chọn trạng thái crit có tag environment=prod và team=platform. Endpoint Slack gửi cảnh báo vào kênh trực ca. Nếu host chuyển về ok, check tiếp tục ghi trạng thái ok; rule chỉ gửi khi điều kiện status của rule khớp.

### 2.2. Phạm vi phiên bản

Bài này dùng **InfluxDB OSS 2.x và Flux monitoring package** làm phạm vi chính. Các khái niệm checks, notification rules, notification endpoints, system bucket _monitoring và HTTP API /api/v2 thuộc mô hình InfluxDB 2.x.

- Check threshold và deadman được tạo trong Alerts UI.
- Custom check có thể được triển khai bằng Flux Task và monitor.check().
- Flux monitor package có các hàm monitor.check(), monitor.deadman(), monitor.from(), monitor.notify(), monitor.logs(), monitor.stateChanges() và monitor.stateChangesOnly().
- InfluxDB 2.x API quản lý các đối tượng này qua /api/v2/checks, /api/v2/notificationRules và /api/v2/notificationEndpoints.

Không áp dụng nguyên xi cấu hình UI, Flux Task và system bucket _monitoring của InfluxDB 2.x cho InfluxDB 3.x. InfluxDB 3 có kiến trúc truy vấn, công cụ và mô hình cảnh báo riêng; khi chuyển thế hệ phải thiết kế lại phần alerting theo tài liệu đúng sản phẩm.

## 3. Check là gì?

Check là một truy vấn cùng cấu hình điều kiện. Truy vấn xác định dữ liệu cần theo dõi; cấu hình check gán một mức trạng thái cho mỗi dòng dữ liệu phù hợp.

Một check thường gồm:

- **Query:** bucket, measurement, field và tag set cần giám sát.
- **Schedule:** tần suất chạy.
- **Offset:** độ trễ trước khi đánh giá để chờ dữ liệu đến muộn.
- **Conditions:** các điều kiện để gán crit, warn, info hoặc ok.
- **Status message:** nội dung giải thích vì sao dòng dữ liệu nhận trạng thái đó.
- **Tags:** metadata bổ sung để phân loại check và lọc notification rule.

Kết quả được ghi vào measurement statuses trong bucket hệ thống _monitoring. Các trường thường gặp gồm:

| Trường | Ý nghĩa |
|---|---|
| _level | Mức trạng thái: crit, warn, info hoặc ok |
| _message | Nội dung mô tả trạng thái |
| _check_id | Định danh check |
| _check_name | Tên check |
| _type | Loại check: threshold, deadman hoặc custom |
| _source_measurement | Measurement nguồn được đánh giá |
| _time | Thời điểm của bản ghi trạng thái |
| Tag tùy chỉnh | Nhóm, môi trường, dịch vụ, khu vực hoặc chủ sở hữu |

Một check có thể tạo nhiều dòng trạng thái, ví dụ một dòng cho mỗi host hoặc mỗi cặp host/path. Vì vậy, việc giữ group key và tag trong query có ảnh hưởng trực tiếp tới độ chi tiết của cảnh báo.

## 4. Bốn mức trạng thái

InfluxDB 2.x dùng bốn mức chuẩn:

| _level | Ý nghĩa | Cách sử dụng thường gặp |
|---|---|---|
| crit | Tình trạng nghiêm trọng | Cần hành động ngay hoặc paging |
| warn | Có dấu hiệu bất thường | Điều tra trong thời gian ngắn |
| info | Thông tin cần chú ý | Theo dõi, chưa cần paging |
| ok | Điều kiện bình thường | Ghi nhận phục hồi hoặc trạng thái lành mạnh |

Không nên xem info, warn và crit chỉ là ba con số ngưỡng. Đây là các trạng thái có thể được notification rule lọc độc lập. Ví dụ, rule gửi crit tới PagerDuty, warn tới Slack của nhóm vận hành, còn info chỉ lưu trong lịch sử.

Nếu điều kiện không được định nghĩa rõ, một số giá trị có thể không rơi vào bất kỳ predicate nào. Khi thiết kế check, xác định đầy đủ miền giá trị và cách xử lý khoảng trống giữa các ngưỡng. Với custom Flux, monitor.check() mặc định predicate ok là true nếu không truyền hàm ok; hãy khai báo ok rõ ràng khi logic yêu cầu.

## 5. Threshold check: cảnh báo khi giá trị vượt ngưỡng

Threshold check phù hợp khi cần theo dõi giá trị có thể so sánh với ngưỡng, ví dụ:

- CPU usage hoặc memory usage.
- Disk used_percent.
- Nhiệt độ cảm biến.
- Độ trễ request.
- Số lỗi trong một khoảng thời gian.
- Số kết nối đang hoạt động.

Trong UI, threshold check có thể gán trạng thái khi giá trị ở trên, dưới, bên trong hoặc bên ngoài một ngưỡng hay khoảng ngưỡng.

### 5.1. Chọn đúng dữ liệu đầu vào

Ví dụ Telegraf ghi measurement disk:

```text
disk,host=edge-01,path=/ used_percent=93.5
disk,host=edge-02,path=/ used_percent=76.2
```

Trong schema này:

- Measurement là disk.
- Field cần kiểm tra là used_percent.
- Tag host xác định máy chủ.
- Tag path xác định filesystem hoặc mount point.

Khi tạo check, chọn đúng bucket chứa Telegraf data, measurement disk, field used_percent và tag sets phù hợp. Nếu chỉ muốn cảnh báo filesystem root, lọc path=/; nếu muốn theo dõi mọi filesystem, giữ path làm chiều phân nhóm.

Không lọc bỏ tag host hoặc path nếu cần biết chính xác máy nào hay filesystem nào vượt ngưỡng. Ngược lại, không giữ các tag có cardinality quá cao nếu chúng không giúp phân biệt đối tượng cảnh báo.

### 5.2. Aggregate trước khi so ngưỡng

Metrics thường được ghi nhiều lần trong một check interval. Nếu so từng sample, một spike ngắn có thể tạo trạng thái crit dù mức sử dụng trung bình vẫn an toàn. Nếu dùng aggregate, check đánh giá một giá trị đại diện cho khoảng thời gian.

Ví dụ chọn mean mỗi 5 phút:

- Check interval: 5 phút.
- Aggregate interval: 5 phút.
- Aggregate function: mean.
- Mỗi host/path có một giá trị đại diện cho cửa sổ 5 phút.

Chọn hàm aggregate theo ý nghĩa metric:

| Metric | Aggregate gợi ý | Lý do |
|---|---|---|
| CPU usage | mean hoặc max | Mean phản ánh tải kéo dài; max bắt spike |
| Disk used_percent | last hoặc max | Dung lượng không nên bỏ qua mức cao cuối kỳ |
| Temperature | mean hoặc max | Mean theo dõi nhiệt nền; max bắt đỉnh nhiệt |
| Request latency | percentile nếu query hỗ trợ | Trung bình có thể che tail latency |
| Error count | sum | Đếm tổng lỗi trong cửa sổ |

Không dùng mean cho mọi metric. Ví dụ disk usage là một gauge tăng dần; max hoặc last có thể phù hợp hơn mean khi mục tiêu là phát hiện dung lượng sắp đầy.

### 5.3. Đặt ngưỡng không chồng lấn

Giả sử disk used_percent có các mức:

| Giá trị | Trạng thái |
|---|---|
| Trên 90% | crit |
| Trên 80% đến 90% | warn |
| Trên 70% đến 80% | info |
| Từ 0% đến 70% | ok |

Các khoảng được xác định rõ để không có một giá trị đồng thời thuộc hai mức. Với check UI, cấu hình điều kiện cho từng mức theo lựa chọn above/below/inside/outside. Kiểm tra dữ liệu preview để xác nhận các giá trị ở ranh giới được phân loại như mong muốn.

Nếu một metric dao động liên tục quanh 80%, trạng thái có thể chuyển qua lại giữa info và warn. Điều đó không nhất thiết là lỗi của InfluxDB; có thể ngưỡng quá sát với độ nhiễu của dữ liệu. Hãy cân nhắc aggregate dài hơn, ngưỡng phù hợp với SLO hoặc logic stateful trong custom Flux.

## 6. Deadman check: phát hiện dữ liệu ngừng đến

Threshold check chỉ đánh giá những giá trị mà query trả về. Nếu Telegraf ngừng gửi dữ liệu, query có thể không có dòng nào để so sánh. Deadman check giải quyết tình huống này bằng cách phát hiện series hoặc nhóm không báo cáo trong một khoảng thời gian xác định.

Ví dụ:

- Một host phải gửi CPU metric mỗi 10 giây.
- Nếu host không gửi dữ liệu trong 5 phút, đánh dấu crit.
- Nếu host tiếp tục gửi dữ liệu, trạng thái trở lại bình thường khi check có dữ liệu mới.
- Có thể đặt thời gian ngừng kiểm tra sau một khoảng nhất định nếu thiết bị được dự kiến tắt hoặc bảo trì.

### 6.1. Cấu hình deadman trong UI

Trong Alerts > Alerts:

1. Chọn Create và chọn loại deadman.
2. Chọn bucket, measurement, field và các tag set để xác định nhóm cần theo dõi.
3. Trong Schedule Every, chọn chu kỳ chạy check.
4. Trong trường for, nhập khoảng không có dữ liệu được xem là dead, ví dụ 5m.
5. Chọn trạng thái áp dụng cho series dead, ví dụ crit.
6. Nếu cần, nhập And stop checking after để ngừng theo dõi sau thời gian đã định.
7. Đặt status message để người nhận biết host hoặc nhóm nào đã ngừng báo cáo.
8. Lưu check.

### 6.2. Deadman không giống giá trị zero

Hai tình huống sau khác nhau:

- Thiết bị gửi temperature=0: có dữ liệu và giá trị là zero.
- Thiết bị không gửi temperature: không có bản ghi mới.

Không dùng threshold value==0 để thay cho deadman. Nếu cảm biến hợp lệ có thể đo 0°C, điều kiện zero sẽ gây cảnh báo sai. Deadman kiểm tra sự vắng mặt của dữ liệu trong thời gian đã định.

### 6.3. Chọn group key cho deadman

Nếu muốn biết từng host nào mất heartbeat, query cần giữ host làm chiều phân nhóm. Nếu group tất cả host thành một bảng duy nhất, check có thể chỉ phản ánh dữ liệu của nhóm chung, làm mất khả năng chỉ ra host riêng lẻ.

Một vấn đề khác: deadman chỉ có thể đánh giá các nhóm có mặt trong đầu vào của truy vấn. Nếu một host biến mất hoàn toàn khỏi khoảng dữ liệu mà query đọc, không còn bảng của host đó để so sánh. Với hệ thống cần phát hiện thiết bị chưa từng gửi hoặc mất dữ liệu quá lâu, duy trì inventory/registry của thiết bị mong đợi và đối chiếu inventory với heartbeat là cách chắc chắn hơn.

## 7. Tạo check trong InfluxDB UI

Đường dẫn phổ biến trong InfluxDB OSS 2.x:

1. Mở Alerts > Alerts.
2. Chọn Create.
3. Chọn threshold hoặc deadman.
4. Đặt tên check dễ nhận diện.
5. Cấu hình query.
6. Chạy preview để xem dữ liệu thô và giá trị aggregate.
7. Chuyển sang Configure Check.
8. Cấu hình Schedule Every và Offset.
9. Thêm custom tags nếu cần.
10. Viết Status Message Template.
11. Cấu hình điều kiện của từng mức trạng thái.
12. Lưu check.

### 7.1. Schedule Every

Schedule Every là tần suất check chạy. Với threshold check có aggregate interval, chu kỳ check cần khớp với khoảng aggregate. Ví dụ aggregate mỗi 5 phút thì lịch check cũng nên chạy mỗi 5 phút để tránh đọc các cửa sổ không tương ứng.

Nếu check chạy nhanh hơn dữ liệu đến, nhiều lần đánh giá có thể dùng lại cùng một cửa sổ. Nếu check chạy chậm hơn, thời điểm phát hiện sự cố bị kéo dài.

### 7.2. Offset để chờ dữ liệu đến muộn

Offset trì hoãn lúc chạy check nhằm cho phép dữ liệu đến muộn được ghi trước khi đánh giá.

Ví dụ:

- Schedule Every: 5m.
- Offset: 1m.
- Check đợi thêm 1 phút trước khi đánh giá cửa sổ dữ liệu.
- Offset phải ngắn hơn check interval.

Đối với check, offset trì hoãn thời điểm thực thi nhưng không tự thay đổi khoảng thời gian query. Vì vậy, query vẫn phải chọn đúng time range cho dữ liệu cần đánh giá.

Offset quá ngắn có thể khiến dữ liệu đến muộn chưa kịp xuất hiện. Offset quá dài làm tăng độ trễ cảnh báo. Chọn dựa trên độ trễ thực tế của Telegraf, network và ingest pipeline.

### 7.3. Custom tags

Custom tag thêm metadata vào mỗi dòng status. Ví dụ:

| Tag | Giá trị | Mục đích |
|---|---|---|
| environment | prod | Phân biệt production với staging |
| team | platform | Định tuyến tới nhóm phụ trách |
| service | telemetry | Xác định dịch vụ |
| region | ap-southeast | Phân nhóm theo khu vực |

Các tag này có thể được dùng trong notification rule để chỉ gửi cảnh báo cho một nhóm hoặc môi trường cụ thể. Giữ tên tag nhất quán giữa các check. Không tạo tag có giá trị thay đổi theo từng event ID nếu không cần, vì sẽ làm tăng số nhóm và gây khó quản lý rule.

### 7.4. Status message template

Status message cần giúp người trực hiểu điều gì xảy ra mà không phải mở query ngay lập tức.

Một thông điệp tốt nên có:

- Tên check.
- Host hoặc thiết bị.
- Metric và giá trị hiện tại.
- Mức trạng thái.
- Ngưỡng đã vi phạm.
- Thời gian hoặc cửa sổ đánh giá.
- Link runbook hoặc dashboard nếu tổ chức có quy ước.

Ví dụ nội dung:

```text
Disk usage is critical on edge-01 at mount /.
Current used_percent: 93.5%.
Critical threshold: greater than 90%.
Environment: prod. Team: platform.
```

Status message được lưu trong cột _message của statuses measurement. Notification rule có thể dùng message này làm nội dung gửi đi.

## 8. Custom check bằng Flux Task

Hai loại check UI threshold và deadman đáp ứng nhiều tình huống phổ biến. Khi cần biến đổi dữ liệu phức tạp, kết hợp nhiều field, thêm logic tùy chỉnh hoặc tạo trạng thái dựa trên điều kiện riêng, có thể viết Flux Task sử dụng monitor.check().

Custom check vẫn ghi status theo mô hình monitoring của InfluxDB 2.x. Tuy nhiên, tạo custom check không tự gửi email hoặc Slack message. Cần có notification rule và endpoint phù hợp để gửi thông báo theo trạng thái đã tạo.

### 8.1. Ví dụ custom threshold check cho disk

Ví dụ dưới đây đánh giá mean của disk used_percent trong từng cửa sổ 5 phút.

```flux
import "influxdata/influxdb/monitor"

option task = {
    name: "Disk used percent check",
    every: 5m,
    offset: 1m,
}

from(bucket: "telegraf")
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == "disk" and
        r._field == "used_percent"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
    |> monitor.check(
        crit: (r) => r._value > 90.0,
        warn: (r) => r._value > 80.0 and r._value <= 90.0,
        info: (r) => r._value > 70.0 and r._value <= 80.0,
        ok: (r) => r._value <= 70.0,
        messageFn: (r) =>
            "Disk on " + r.host +
            " is " + string(v: r._value) +
            "% with level " + r._level,
        data: {
            _check_id: "diskusedpercent1",
            _check_name: "Disk used percentage",
            _type: "threshold",
            tags: {
                environment: "prod",
                team: "platform",
            },
        },
    )
```

Các điểm cần chú ý:

- option task khai báo tên, chu kỳ và offset.
- range(start: -task.every) đọc dữ liệu trong cửa sổ gần nhất theo chu kỳ task.
- filter chọn đúng measurement và field.
- aggregateWindow gom dữ liệu trước khi so ngưỡng.
- monitor.check() gán _level và tạo _message.
- data chứa check ID, tên, loại và tag bổ sung.
- host được giữ trong group key để trạng thái chỉ ra máy chủ cụ thể.

Check ID trong custom check cần tuân theo định dạng mà tài liệu InfluxDB yêu cầu; dùng một ID ổn định, không đổi sau mỗi lần chạy. Tên và ID cần duy nhất trong phạm vi monitoring mà tổ chức quản lý.

### 8.2. monitor.check() và dữ liệu statuses

monitor.check() nhận các predicate crit, warn, info và ok. Hàm trả stream có các cột trạng thái, trong đó có _level và _message, đồng thời ghi status vào measurement statuses trong bucket _monitoring theo cơ chế monitor package của InfluxDB 2.x.

Nếu cần xem Flux query được tạo cho check UI, dùng API GET /api/v2/checks/{checkID}/query. Đây là cách hữu ích để học cấu trúc query của check được tạo trong giao diện rồi điều chỉnh cho custom task.

### 8.3. Custom deadman

Với custom task, monitor.deadman() có thể đánh dấu nhóm không có dữ liệu mới kể từ thời điểm t. Hàm giữ bản ghi mới nhất của mỗi bảng đầu vào và thêm cột dead.

Khi tự viết deadman task:

- Query phải có time range đủ rộng để vẫn giữ được nhóm cần kiểm tra.
- Group theo các tag nhận diện thiết bị, ví dụ host hoặc device_id.
- Chọn ngưỡng thời gian t dựa trên chu kỳ gửi dữ liệu và độ trễ cho phép.
- Dùng monitor.check() để chuyển dead thành crit/ok và tạo message.
- Nếu cần phát hiện cả thiết bị không có bất kỳ bản ghi nào trong cửa sổ query, đối chiếu với inventory thiết bị mong đợi.

Đừng chỉ dùng một range quá ngắn bằng đúng thời gian deadman. Nếu host không có dòng nào trong range, không có bảng của host đó để monitor.deadman() đánh giá.

## 9. Notification rule: quyết định lúc gửi cảnh báo

Notification rule đọc statuses và quyết định status nào cần gửi tới endpoint. Rule có thể lọc theo:

- Mức trạng thái _level.
- Một hoặc nhiều cặp tag key-value.
- Lịch chạy Schedule Every.
- Offset.
- Endpoint đích.

Ví dụ một rule chỉ gửi khi:

- status bằng crit.
- environment bằng prod.
- team bằng platform.
- Rule chạy mỗi phút.
- Offset 15 giây để chờ status mới được ghi.

Một check có thể tạo status cho nhiều host, còn rule dùng tag để lọc đúng nhóm cần nhận cảnh báo.

### 9.1. Tạo notification rule trong UI

1. Mở Alerts > Alerts.
2. Chọn Notification Rules.
3. Chọn Create.
4. Nhập Name và mô tả dễ hiểu.
5. Chọn Schedule Every.
6. Chọn Offset nếu cần chờ status đến muộn.
7. Trong Conditions, chọn status cần theo dõi, ví dụ crit.
8. Thêm điều kiện tag, ví dụ environment=prod và team=platform.
9. Trong Message, chọn endpoint cần nhận thông báo.
10. Tạo notification rule.

Notification rule có lịch riêng. Không nhất thiết phải chạy đúng cùng thời điểm với check, nhưng lịch cần phù hợp để không bỏ lỡ trạng thái mới và không tạo độ trễ quá lớn.

### 9.2. Schedule Every và Offset của rule

Schedule Every là tần suất rule kiểm tra statuses. Offset trì hoãn lúc thực thi rule. Với notification rule, time range trong task được tính tương đối với thời điểm thực thi đã được dịch bởi offset.

Ví dụ:

| Cấu hình | Giá trị |
|---|---|
| Check Every | 5m |
| Check Offset | 1m |
| Rule Every | 1m |
| Rule Offset | 15s |
| Rule condition | _level = crit, environment = prod |

Check tạo status sau khi đánh giá dữ liệu. Rule chạy sau đó và tìm status phù hợp. Cần chọn độ trễ sao cho rule không đánh giá quá sớm trước khi status được ghi.

### 9.3. Tag filter giúp định tuyến

Giả sử hệ thống có các tag:

| Tag | Giá trị |
|---|---|
| environment | prod |
| team | platform |
| service | telemetry |
| region | ap-southeast |

Có thể tạo các rule riêng:

- crit + environment=prod + team=platform → endpoint PagerDuty.
- warn + environment=prod + team=platform → endpoint Slack.
- crit + environment=staging → endpoint Slack thử nghiệm.

Việc định tuyến theo tag giúp tái sử dụng check cho nhiều môi trường. Tuy nhiên, hãy giữ tag keys ổn định và tránh tạo quá nhiều rule có điều kiện gần giống nhau.

### 9.4. Rule không thay thế check

Nếu check không tạo status, notification rule không có dữ liệu để khớp. Nếu check tạo status crit nhưng rule chỉ lọc warn, không có notification. Nếu rule khớp nhưng endpoint sai hoặc không truy cập được, trạng thái vẫn tồn tại nhưng thông báo không tới người nhận.

Khi điều tra, kiểm tra từng lớp theo thứ tự: dữ liệu nguồn, check query, statuses, điều kiện rule, endpoint và notification history.

## 10. Notification endpoint: nơi nhận cảnh báo

Notification endpoint lưu thông tin kết nối tới dịch vụ bên ngoài. InfluxDB OSS 2.x tài liệu hóa ba loại endpoint tích hợp:

| Endpoint | Cách kết nối | Trường cấu hình quan trọng |
|---|---|---|
| HTTP | POST notification tới URL | URL, auth method, credentials/token |
| Slack | Incoming Webhook | Webhook URL |
| PagerDuty | Integration event | Routing key và Client URL |

### 10.1. HTTP endpoint

HTTP endpoint phù hợp khi tổ chức có alert gateway hoặc dịch vụ nhận webhook riêng.

Có thể cấu hình:

- URL nhận notification.
- None nếu endpoint không yêu cầu authentication.
- Basic với username/password.
- Bearer với API token.

Trong production, ưu tiên HTTPS và xác thực. Endpoint không xác thực chỉ phù hợp với mạng nội bộ được kiểm soát và có chính sách bảo vệ rõ ràng.

### 10.2. Slack endpoint

Để tạo Slack endpoint:

1. Tạo Incoming Webhook trong Slack workspace.
2. Chọn Alerts > Alerts > Notification Endpoints.
3. Chọn Create.
4. Chọn Slack.
5. Nhập tên và mô tả.
6. Dán Incoming Webhook URL.
7. Lưu endpoint.

Webhook URL là thông tin bí mật. Người có URL có thể gửi message tới nơi webhook được cấu hình. Không đưa URL vào Git, tài liệu công khai hoặc log.

### 10.3. PagerDuty endpoint

Để tạo PagerDuty endpoint:

1. Tạo service trong PagerDuty.
2. Thêm integration phù hợp cho service.
3. Sao chép integration key.
4. Trong InfluxDB chọn Alerts > Alerts > Notification Endpoints > Create.
5. Chọn PagerDuty.
6. Nhập Routing Key.
7. Cấu hình Client URL để người trực có đường dẫn điều tra.
8. Lưu endpoint.

Client URL được gửi trong trigger event như client_url. Có thể trỏ tới Monitoring & Alerting History hoặc runbook/dashboard của tổ chức nếu phù hợp.

### 10.4. Quản lý credential

- Dùng HTTPS cho HTTP endpoint.
- Dùng token riêng cho endpoint, có quyền tối thiểu.
- Giới hạn người có quyền xem/sửa endpoint.
- Xoay webhook URL hoặc routing key khi lộ hoặc thay đổi nhân sự.
- Không ghi credential vào Flux script hoặc message template.
- Không để notification message chứa token, mật khẩu hoặc payload nhạy cảm.
- Kiểm tra DNS, TLS certificate, firewall và khả năng InfluxDB server kết nối tới endpoint.

## 11. Custom notification và monitor.notify()

Notification rule được tạo trong UI là đường triển khai phổ biến. Với workflow tùy biến, Flux monitor package có monitor.notify() để gửi notification qua một endpoint function và ghi receipt vào measurement notifications trong _monitoring.

monitor.notify() yêu cầu:

- Stream trạng thái đầu vào.
- Endpoint function biết cách gửi dữ liệu tới đích.
- Notification metadata gồm rule ID/name và endpoint ID/name.

Custom notification task có thể dùng monitor.from() để đọc statuses rồi chuyển qua monitor.notify(). Đây là đường tùy biến bằng Flux Task; không nhầm với việc tạo notification endpoint và rule trong UI.

### 11.1. Giảm thông báo lặp trong custom task

Khi một trạng thái crit tồn tại qua nhiều lần đánh giá, custom task có thể muốn chỉ gửi thông báo khi trạng thái thay đổi.

Flux monitor package có:

- monitor.stateChanges(): chọn các lần chuyển từ một mức trạng thái sang mức khác.
- monitor.stateChangesOnly(): giữ bản ghi đại diện cho mỗi lần trạng thái thay đổi.

monitor.stateChangesOnly() yêu cầu Flux 0.65.0 trở lên. monitor.stateChanges() có từ Flux 0.42.0. Kiểm tra phiên bản Flux đi kèm server trước khi sử dụng.

Đây là kỹ thuật cho custom Flux pipeline. Không mặc định rằng mọi notification rule tạo trong UI đều tự động có cùng semantics state-change-only. Hãy kiểm tra lịch sử notification trong môi trường thử nghiệm để biết rule hiện tại đang gửi theo từng lần đánh giá hay chỉ khi chuyển trạng thái.

## 12. Theo dõi trạng thái và lịch sử notification

InfluxDB 2.x lưu trạng thái và notification trong system bucket _monitoring:

| Measurement | Nội dung |
|---|---|
| statuses | Trạng thái được tạo bởi checks |
| notifications | Sự kiện notification được tạo bởi rule hoặc monitor pipeline |

Có thể xem trong UI:

- Check history: xem các trạng thái mà check tạo ra.
- Notification rule history: xem status và notification liên quan đến rule.
- Endpoint history: xem trạng thái và notification đã gửi tới endpoint.

Khi thông báo không tới người nhận, xem history để phân biệt:
- Check không tạo status.
- Status được tạo nhưng rule không khớp.
- Rule khớp nhưng endpoint gặp lỗi.
- Notification được ghi nhận nhưng hệ thống đích không hiển thị theo cách mong muốn.

### 12.1. Đọc critical statuses bằng Flux

Dùng monitor.from() để đọc statuses:

```flux
import "influxdata/influxdb/monitor"

monitor.from(
    start: -1h,
    fn: (r) => r._level == "crit",
)
```

Ví dụ này lấy các trạng thái crit trong một giờ gần nhất. Có thể bổ sung điều kiện tag để chỉ xem một environment hoặc team.

### 12.2. Đọc notification events

Dùng monitor.logs() để truy vấn notification events:

```flux
import "influxdata/influxdb/monitor"

monitor.logs(
    start: -24h,
    fn: (r) => true,
)
```

Nếu cần kiểm tra một endpoint hoặc rule cụ thể, lọc thêm các cột metadata của notification theo schema thực tế trả về từ monitor.logs(). Trước khi xây dựng dashboard lịch sử, xem raw output để xác nhận tên field và tag của phiên bản đang chạy.

### 12.3. Không xóa system bucket tùy tiện

_bucket _monitoring chứa statuses và notification history. Nếu xóa dữ liệu hệ thống hoặc làm retention quá ngắn, nhóm vận hành có thể mất bằng chứng để điều tra sự cố cũ.

Hãy kiểm tra chính sách lưu giữ và quyền truy cập của bucket hệ thống trước khi thay đổi. Không dùng _monitoring làm bucket lưu metrics nghiệp vụ tùy ý.

## 13. HTTP API v2 để quản lý checks, rules và endpoints

InfluxDB OSS 2.x cung cấp HTTP API v2 cho ba loại tài nguyên. Các request dùng Authorization: Bearer với token có quyền phù hợp trong organization.

### 13.1. Checks

Các route thường dùng:

| Method | Route | Mục đích |
|---|---|---|
| GET | /api/v2/checks?orgID=ORGID | Liệt kê checks trong organization |
| POST | /api/v2/checks | Tạo check |
| GET | /api/v2/checks/CHECKID | Đọc check |
| PATCH | /api/v2/checks/CHECKID | Cập nhật một số thuộc tính |
| PUT | /api/v2/checks/CHECKID | Thay thế cấu hình check |
| DELETE | /api/v2/checks/CHECKID | Xóa check |
| GET | /api/v2/checks/CHECKID/query | Đọc Flux query của check |

Ví dụ đọc danh sách checks:

```bash
curl --request GET \
  "http://localhost:8086/api/v2/checks?orgID=ORGID" \
  --header "Authorization: Bearer INFLUX_TOKEN"
```

### 13.2. Notification endpoints

| Method | Route | Mục đích |
|---|---|---|
| GET | /api/v2/notificationEndpoints?orgID=ORGID | Liệt kê endpoints |
| POST | /api/v2/notificationEndpoints | Tạo endpoint |
| GET | /api/v2/notificationEndpoints/ENDPOINTID | Đọc endpoint |
| PUT | /api/v2/notificationEndpoints/ENDPOINTID | Thay thế endpoint |
| PATCH | /api/v2/notificationEndpoints/ENDPOINTID | Cập nhật thuộc tính hỗ trợ |
| DELETE | /api/v2/notificationEndpoints/ENDPOINTID | Xóa endpoint |

Ví dụ đọc danh sách endpoints:

```bash
curl --request GET \
  "http://localhost:8086/api/v2/notificationEndpoints?orgID=ORGID" \
  --header "Authorization: Bearer INFLUX_TOKEN"
```

### 13.3. Notification rules

| Method | Route | Mục đích |
|---|---|---|
| GET | /api/v2/notificationRules?orgID=ORGID | Liệt kê rules |
| GET | /api/v2/notificationRules?orgID=ORGID&checkID=CHECKID | Lọc rules theo check |
| POST | /api/v2/notificationRules | Tạo rule |
| GET | /api/v2/notificationRules/RULEID | Đọc rule |
| PUT | /api/v2/notificationRules/RULEID | Thay thế rule |
| PATCH | /api/v2/notificationRules/RULEID | Cập nhật thuộc tính hỗ trợ |
| DELETE | /api/v2/notificationRules/RULEID | Xóa rule |
| GET | /api/v2/notificationRules/RULEID/query | Đọc Flux query của rule |

Ví dụ liệt kê rules gắn với một check:

```bash
curl --request GET \
  "http://localhost:8086/api/v2/notificationRules?orgID=ORGID&checkID=CHECKID" \
  --header "Authorization: Bearer INFLUX_TOKEN"
```

API hỗ trợ phân trang bằng limit và offset. Khi quản lý tự động, lưu ID được server trả về để cập nhật hoặc xóa đúng tài nguyên. Không dựa vào tên rule để giả định ID có thể tái tạo.

### 13.4. Bật/tắt notification rule

API PATCH cho notification rule hỗ trợ status active hoặc inactive. Có thể tạm tắt rule trong bảo trì mà không xóa toàn bộ cấu hình. Sau bảo trì, xác nhận rule đã được bật lại và endpoint vẫn hợp lệ.

Ví dụ payload minh họa:

```json
{
  "status": "inactive"
}
```

Chỉ gửi các field mà API PATCH của phiên bản đang dùng hỗ trợ. Với API tạo hoặc thay thế tài nguyên, đọc schema API chính thức để xây dựng JSON đầy đủ; không suy đoán payload từ ví dụ rút gọn.

## 14. Quy trình thực hành end-to-end: disk usage

Mục tiêu: khi disk usage của host production vượt 90%, tạo trạng thái crit và gửi tới Slack hoặc PagerDuty.

### Bước 1 — Xác minh dữ liệu

Kiểm tra bucket Telegraf có measurement disk và field used_percent. Xác nhận tag host và path tồn tại, timestamp mới, đơn vị phần trăm từ 0 đến 100.

Query preview:

```flux
from(bucket: "telegraf")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "disk" and
        r._field == "used_percent"
    )
```

Nếu query không có dòng, xử lý ingestion trước khi tạo check. Alert không thể phát hiện đúng một metric mà nguồn chưa ghi hoặc schema filter sai.

### Bước 2 — Tạo threshold check

- Tên: Disk used percentage.
- Query: disk.used_percent.
- Group theo host và path.
- Aggregate: max hoặc mean theo yêu cầu.
- Schedule Every: 5m.
- Offset: 1m.
- crit: trên 90%.
- warn: trên 80% đến 90%.
- info: trên 70% đến 80%.
- ok: từ 0% đến 70%.
- Custom tags: environment=prod, team=platform.
- Message: bao gồm host, path, giá trị và mức trạng thái.

### Bước 3 — Kiểm tra statuses

Mở check history hoặc chạy:

```flux
import "influxdata/influxdb/monitor"

monitor.from(
    start: -30m,
    fn: (r) =>
        r._check_name == "Disk used percentage",
)
```

Xác nhận có trạng thái đúng cho từng host/path và _message có thông tin cần thiết. Nếu không có status, xem lại query, schedule, offset và điều kiện ngưỡng.

### Bước 4 — Tạo endpoint

Chọn HTTP, Slack hoặc PagerDuty. Cấu hình credential, tên và mô tả. Kiểm tra InfluxDB server có thể truy cập destination qua network.

### Bước 5 — Tạo notification rule

- Name: Production disk critical.
- Schedule Every: 1m.
- Offset: 15s.
- Condition: status=crit.
- Tag filters: environment=prod, team=platform.
- Endpoint: chọn endpoint phù hợp với mức độ nghiêm trọng.
- Message: thông tin đủ để trực ca xác định host và mở runbook.

### Bước 6 — Kích hoạt tình huống kiểm thử

Trong môi trường thử nghiệm, ghi một sample có used_percent trên 90% cho host test. Chờ check chạy, xác nhận statuses có crit, sau đó chờ notification rule chạy và kiểm tra endpoint history.

Không cố tình đẩy disk thật vào trạng thái gần đầy để thử alert trên production. Dùng dữ liệu test, host canary hoặc bucket thử nghiệm có cùng schema.

### Bước 7 — Kiểm tra phục hồi

Ghi sample dưới ngưỡng ok. Chờ check đánh giá và xác nhận status trở về ok. Kiểm tra history để hiểu rule có gửi notification cho ok hay chỉ gửi mức đã cấu hình.

## 15. Quy trình thực hành deadman: host ngừng gửi metrics

Mục tiêu: phát hiện host không gửi CPU metric trong 5 phút.

1. Xác định metric heartbeat ổn định, ví dụ cpu.usage_idle.
2. Giữ host làm tag phân nhóm.
3. Tạo deadman check.
4. Đặt Schedule Every phù hợp, ví dụ 1m.
5. Đặt thời gian for là 5m.
6. Chọn trạng thái crit cho nhóm dead.
7. Thêm tag environment và team.
8. Tạo rule status=crit với tag filter production.
9. Gắn endpoint PagerDuty hoặc Slack.
10. Kiểm thử trên host canary bằng cách dừng Telegraf hoặc chặn đường gửi trong môi trường thử nghiệm.
11. Khởi động lại agent và xác nhận dữ liệu mới xuất hiện, check trở về trạng thái lành mạnh.

Nếu agent bị dừng có chủ đích trong maintenance, hãy tạm thời loại host khỏi phạm vi check hoặc điều chỉnh lịch bảo trì. Không tắt toàn bộ deadman check chỉ vì một nhóm host có maintenance window.

## 16. Giảm cảnh báo giả và thông báo lặp

Một alert hữu ích cần phản ánh sự cố có thể hành động. Các nguyên nhân gây noise phổ biến:

| Nguyên nhân | Hậu quả | Cách cải thiện |
|---|---|---|
| Threshold quá sát mức dao động bình thường | Trạng thái thay đổi liên tục | Dùng aggregate window và ngưỡng dựa trên SLO |
| Check chạy nhanh hơn dữ liệu đến | Đọc lại cùng dữ liệu cũ | Chỉnh Schedule Every và Offset |
| Không phân nhóm theo host/device | Không biết đối tượng lỗi | Giữ tag định danh trong query |
| Rule không lọc environment | Staging gửi cảnh báo production | Thêm tag filter |
| Mỗi check có tag key khác nhau | Rule khó tái sử dụng | Chuẩn hóa custom tags |
| Rule gửi mọi mức trạng thái | Quá nhiều thông báo | Tách rule theo mức độ và nhóm nhận |
| Không có deadman | Im lặng bị hiểu là bình thường | Tạo check riêng cho heartbeat |
| Query dùng fill zero cho dữ liệu thiếu | Mất phân biệt giữa zero và không có dữ liệu | Dùng deadman hoặc xử lý missing data rõ ràng |

### 16.1. Tách severity và kênh nhận

Một thiết kế thực tế:

| Trạng thái | Kênh | Mục tiêu |
|---|---|---|
| crit | PagerDuty | Paging người trực |
| warn | Slack nhóm vận hành | Điều tra sớm |
| info | Lịch sử hoặc kênh tổng hợp | Theo dõi xu hướng |
| ok | History hoặc thông báo recovery tùy chính sách | Xác nhận phục hồi |

Không gửi mọi trạng thái ok tới PagerDuty. Nếu cần thông báo phục hồi, tạo rule phù hợp và kiểm tra nội dung để tránh tạo thêm noise.

### 16.2. State change trong custom Flux

Nếu custom notification task chỉ muốn gửi khi mức trạng thái thay đổi, có thể dùng monitor.stateChangesOnly() hoặc monitor.stateChanges(). Ví dụ dữ liệu:

```text
ok → ok → warn → warn → crit
```

stateChangesOnly chỉ giữ các bản ghi đại diện cho chuyển trạng thái:

```text
warn → crit
```

Điều này giảm notification lặp trong custom task. Nhưng nó không thay thế việc chọn đúng Schedule Every, Offset và rule conditions. Hãy xác minh hành vi thực tế trong history trước khi triển khai.

## 17. Bảo vệ chất lượng query và cardinality

Check query là một truy vấn chạy định kỳ. Nếu query đọc quá nhiều dữ liệu hoặc tạo quá nhiều group, chi phí đánh giá có thể tăng nhanh.

Các nguyên tắc:

- Lọc sớm theo measurement và field.
- Dùng time range vừa đủ cho check.
- Chỉ giữ tag cần phân biệt đối tượng cảnh báo.
- Aggregate trước khi áp dụng threshold khi metric có nhiều sample.
- Không group theo tag có giá trị duy nhất cho mỗi event nếu không cần.
- Tránh query join nhiều measurement lớn ở mỗi lần chạy nếu có thể tạo rollup hoặc custom task.
- Kiểm tra query preview trước khi lưu check.
- Theo dõi thời gian thực thi và số dòng output của check.

Nếu một check theo dõi hàng trăm nghìn series, trạng thái cũng có thể tăng tương ứng. Hãy xem xét chia check theo service, environment hoặc khu vực để giới hạn phạm vi và định tuyến rõ ràng.

## 18. Vận hành, lịch sử và xử lý sự cố

### 18.1. Check không tạo status

Kiểm tra:

1. Bucket và organization có đúng không?
2. Query có dữ liệu trong time range không?
3. Measurement, field và tag filter có đúng tên không?
4. Aggregate interval có khớp check interval không?
5. Offset có quá ngắn hoặc quá dài không?
6. Điều kiện có bao phủ giá trị thực tế không?
7. Flux Task hoặc check có đang enabled không?
8. Query có lỗi kiểu dữ liệu hoặc Flux runtime không?

### 18.2. Status tồn tại nhưng không gửi notification

Kiểm tra:

1. Notification rule có active không?
2. Rule có chọn đúng _level không?
3. Tag filter có khớp chính xác key và value không?
4. Schedule Every và Offset có phù hợp không?
5. Rule có gắn endpoint đúng không?
6. Endpoint credentials còn hợp lệ không?
7. InfluxDB có kết nối được endpoint không?
8. Notification history có ghi lỗi hoặc thiếu notification không?

### 18.3. Endpoint history và rule history

Endpoint history giúp xác định trạng thái và notification gửi tới endpoint. Rule history giúp xem status và notification do rule tạo. Check history cho biết đầu vào của rule có được tạo đúng hay không.

Khi điều tra, không chỉ xem Slack/PagerDuty có message hay không. Đối chiếu cả ba lớp history để xác định điểm đứt của pipeline.

### 18.4. Token và quyền

API token dùng để quản lý checks, rules và endpoints cần quyền phù hợp trong organization. Dùng token có phạm vi tối thiểu cần thiết. Không dùng token admin chung cho mọi automation nếu có thể tách quyền theo trách nhiệm.

Trong InfluxDB OSS 2.9.0 trở lên, API tokens được hash trên disk theo mặc định. Token plaintext đã được cấp vẫn dùng để xác thực, nhưng bản lưu trữ hash không thể khôi phục plaintext. Lưu token cần thiết trong secret manager trước khi nâng cấp từ phiên bản cũ.

## 19. Bài tập thực hành có lời giải

### Bài tập 1 — Threshold hay deadman?

Một host gửi CPU usage=0%. Check không báo crit. Sau đó host ngừng gửi hoàn toàn. Nên dùng check nào?

**Đáp án:** threshold check để đánh giá giá trị CPU khi dữ liệu có mặt; deadman check để phát hiện host ngừng gửi. Không dùng threshold bằng zero để phát hiện mất dữ liệu.

### Bài tập 2 — Ý nghĩa _level

Check tạo một dòng có _level=warn. Điều đó có nghĩa Slack đã nhận cảnh báo chưa?

**Đáp án:** chưa. _level chỉ là trạng thái do check tạo. Notification rule phải khớp status và tag; endpoint tiếp tục xử lý gửi message.

### Bài tập 3 — Vai trò của _monitoring

Statuses và notifications được lưu ở đâu?

**Đáp án:** trong system bucket _monitoring, tương ứng measurement statuses và notifications.

### Bài tập 4 — Schedule Every và aggregate interval

Check aggregate mỗi 5 phút nhưng Schedule Every là 1 phút. Có nên giữ như vậy mà không kiểm tra không?

**Đáp án:** không. Lịch check nên khớp khoảng aggregate để tránh đánh giá lặp hoặc lệch cửa sổ. Chỉ chọn lịch khác khi đã hiểu rõ time range và kết quả mong muốn.

### Bài tập 5 — Offset

Dữ liệu Telegraf thường đến muộn khoảng 30 giây. Check chạy mỗi 5 phút. Offset có thể đặt 1 phút không?

**Đáp án:** có thể dùng làm điểm bắt đầu vì offset dài hơn độ trễ quan sát được và ngắn hơn check interval. Cần kiểm tra latency thực tế để tránh cảnh báo quá trễ.

### Bài tập 6 — Notification rule lọc tag

Check có tag environment=prod và team=platform. Rule chỉ lọc environment=staging. Có gửi cảnh báo production không?

**Đáp án:** không, vì status không thỏa tag filter của rule.

### Bài tập 7 — HTTP endpoint

Một HTTP endpoint cần Bearer authentication. Cần cấu hình gì?

**Đáp án:** URL nhận notification, chọn Bearer auth và nhập token. Dùng HTTPS, bảo vệ token như secret và xác minh server nhận được request.

### Bài tập 8 — Custom check

Một Flux Task dùng monitor.check() tạo trạng thái crit. Vì sao chưa có email?

**Đáp án:** monitor.check() tạo và lưu status; nó không tự tạo notification endpoint hoặc notification rule. Cần cấu hình endpoint và rule để gửi thông báo.

### Bài tập 9 — Notification lặp

Custom task gửi cùng cảnh báo mỗi lần chạy khi trạng thái vẫn crit. Cách nào có thể chỉ giữ lần thay đổi trạng thái?

**Đáp án:** dùng monitor.stateChangesOnly() hoặc monitor.stateChanges() trong custom Flux pipeline, nếu phiên bản Flux hỗ trợ. Kiểm tra history sau khi triển khai.

### Bài tập 10 — Endpoint không nhận message

Check history có crit, nhưng endpoint history không có notification. Nên kiểm tra gì trước?

**Đáp án:** notification rule active, status filter, tag filters, schedule/offset và endpoint được chọn. Nếu rule có notification nhưng đích không nhận, kiểm tra endpoint history, URL/webhook, credentials, TLS và network.

## 20. Checklist production

- [ ] Đã xác định đúng InfluxDB OSS 2.x hoặc Cloud TSM đang sử dụng.
- [ ] Đã xác minh bucket, measurement, field và tag set của dữ liệu nguồn.
- [ ] Đã chọn threshold cho giá trị và deadman cho dữ liệu ngừng đến.
- [ ] Đã xác định aggregate function phù hợp với ý nghĩa metric.
- [ ] Check interval khớp aggregate interval.
- [ ] Offset được chọn theo độ trễ dữ liệu và ngắn hơn check interval.
- [ ] Threshold không chồng lấn và xử lý rõ khoảng giá trị biên.
- [ ] Status message có host/device, metric, value và mức cảnh báo.
- [ ] Custom tags được chuẩn hóa để lọc rule.
- [ ] Notification rule có status và tag conditions đúng.
- [ ] Rule schedule và offset phù hợp với check.
- [ ] Endpoint dùng HTTPS hoặc webhook bảo mật.
- [ ] Slack webhook/PagerDuty routing key được quản lý như secret.
- [ ] Có endpoint và rule riêng theo severity/team khi cần.
- [ ] Đã kiểm tra check history, rule history và endpoint history.
- [ ] Đã xác nhận statuses và notifications trong _monitoring.
- [ ] Đã kiểm thử tình huống crit, warn, ok và deadman.
- [ ] Đã kiểm thử endpoint khi credential sai hoặc dịch vụ đích không truy cập được.
- [ ] Có quy trình maintenance để tránh deadman false positive.
- [ ] Có giới hạn query time range và group cardinality.
- [ ] Có kiểm tra token permissions và quyền organization.
- [ ] Không xóa system bucket _monitoring tùy tiện.
- [ ] Custom Flux dùng monitor.stateChangesOnly() chỉ khi Flux version hỗ trợ.
- [ ] Không giả định UI notification rule tự động chỉ gửi state transition.
- [ ] Có runbook cho check không tạo status và rule không gửi notification.

## 21. Phạm vi tương thích và lưu ý phiên bản

| Thành phần | Phiên bản/điều kiện | Ghi chú |
|---|---|---|
| InfluxDB OSS 2.x Checks UI | InfluxDB 2.x | Tạo threshold và deadman check |
| Flux monitor package | Flux 0.39.0+ cho monitor.check() | Tạo status và custom check |
| monitor.stateChanges() | Flux 0.42.0+ | Lọc chuyển trạng thái từ mức này sang mức khác |
| monitor.stateChangesOnly() | Flux 0.65.0+ | Giữ bản ghi đại diện cho thay đổi trạng thái |
| Notification endpoints | InfluxDB OSS 2.x API/UI | HTTP, Slack, PagerDuty |
| Notification rules | InfluxDB OSS 2.x API/UI | Schedule, offset, status và tag conditions |
| HTTP API | /api/v2/checks, /api/v2/notificationRules, /api/v2/notificationEndpoints | Quản lý tài nguyên theo organization |

Tài liệu InfluxDB OSS v2 hiện hành tiếp tục mô tả các tính năng monitoring và alerting này, nhưng InfluxDB 3 là thế hệ sản phẩm mới hơn. Khi triển khai trên 2.x, khóa version server và Flux, kiểm tra Javadoc/API tương ứng, đồng thời thử nghiệm rule và endpoint trước khi bật paging production.

## 22. Kết luận

Hệ thống cảnh báo InfluxDB 2.x gồm ba thành phần có trách nhiệm riêng. Check truy vấn metrics và gán trạng thái crit, warn, info hoặc ok. Notification rule lọc trạng thái và tag theo lịch để quyết định khi nào gửi. Notification endpoint giữ thông tin kết nối tới HTTP, Slack hoặc PagerDuty.

Statuses và notification receipts được lưu trong _monitoring, giúp truy vết từ dữ liệu đầu vào đến trạng thái và lần gửi thông báo. Threshold check phù hợp với giá trị vượt ngưỡng; deadman check phù hợp với dữ liệu ngừng đến; custom Flux check phù hợp với logic riêng. Để vận hành ổn định, cần chọn aggregate, interval, offset và tag đúng, kiểm tra history từng lớp, bảo vệ webhook/token và kiểm thử cả tình huống dữ liệu bình thường lẫn mất dữ liệu.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB OSS v2 — Monitor data and send alerts, kiến trúc checks, statuses, rules, endpoints và notifications: https://docs.influxdata.com/influxdb/v2/monitor-alert/
2. InfluxDB OSS v2 — Create checks, threshold/deadman, Schedule Every, Offset, tags và status message: https://docs.influxdata.com/influxdb/v2/monitor-alert/checks/create/
3. InfluxDB OSS v2 — Create notification rules, Schedule Every, Offset, status và tag conditions: https://docs.influxdata.com/influxdb/v2/monitor-alert/notification-rules/create/
4. InfluxDB OSS v2 — Create notification endpoints, HTTP authentication, Slack Incoming Webhook và PagerDuty routing key: https://docs.influxdata.com/influxdb/v2/monitor-alert/notification-endpoints/create/
5. InfluxDB OSS v2 — View notification endpoint history: https://docs.influxdata.com/influxdb/v2/monitor-alert/notification-endpoints/view/
6. InfluxDB OSS v2 — View notification rule history: https://docs.influxdata.com/influxdb/v2/monitor-alert/notification-rules/view/
7. Flux — monitor.check(), predicate statuses và ghi statuses vào _monitoring: https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/check/
8. Flux — monitor.deadman(), phát hiện group ngừng gửi dữ liệu: https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/deadman/
9. Flux — monitor.from(), đọc check statuses: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/monitor/from/
10. Flux — monitor.logs(), đọc notification events: https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/logs/
11. Flux — monitor.stateChangesOnly(), giảm bản ghi lặp khi trạng thái không đổi: https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/statechangesonly/
12. Flux — monitor.stateChanges(), lọc thay đổi từ một trạng thái sang trạng thái khác: https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/statechanges/
13. InfluxDB OSS v2 API — Checks: https://docs.influxdata.com/influxdb/v2/api/checks/
14. InfluxDB OSS v2 API — NotificationRules: https://docs.influxdata.com/influxdb/v2/api/notificationrules/
15. InfluxDB OSS v2 API — NotificationEndpoints: https://docs.influxdata.com/influxdb/v2/api/notificationendpoints/
