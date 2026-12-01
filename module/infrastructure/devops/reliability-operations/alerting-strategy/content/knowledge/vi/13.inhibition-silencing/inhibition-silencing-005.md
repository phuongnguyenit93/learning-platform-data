# Giới hạn thời gian, chủ sở hữu và lý do tạm tắt

Tạm tắt cảnh báo (silence) là một thao tác vận hành có chủ đích để ngăn thông báo được gửi trong một khoảng thời gian và phạm vi đã xác định. Silence hữu ích khi bảo trì có kế hoạch, xử lý một alert đã được tiếp nhận, hoặc khi một tín hiệu đã biết sẽ tạo thông báo không cần hành động trong thời gian ngắn. Tuy nhiên, silence quá rộng, không có thời hạn hoặc không có người chịu trách nhiệm có thể khiến sự cố thật bị bỏ sót.

Trong `DEVOPS_ALERTING_STRATEGY`, mọi silence cần trả lời được bốn câu hỏi: **tắt những cảnh báo nào**, **bắt đầu và kết thúc lúc nào**, **ai chịu trách nhiệm**, và **vì sao cần tạm tắt**. Bài học này hướng dẫn cách giới hạn matcher, đặt thời gian hết hạn, ghi owner và lý do, quản lý gia hạn, kiểm tra tác động và lưu dấu vết để giảm nhiễu mà vẫn bảo vệ khả năng phát hiện sự cố.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Giải thích silence làm gì và không làm gì trong vòng đời cảnh báo.
- Phân biệt silence với inhibition, grouping, maintenance mode và tắt rule.
- Chọn matcher đủ hẹp để chỉ chặn đúng notification cần tạm dừng.
- Đặt thời điểm bắt đầu, kết thúc và múi giờ rõ ràng.
- Ghi chủ sở hữu, lý do, ticket/change reference và kế hoạch kiểm tra trước khi hết hạn.
- Thiết kế quy trình tạo, rà soát, gia hạn, kết thúc và kiểm toán silence.
- Kiểm thử để chắc chắn alert vẫn được đánh giá và notification quan trọng không bị chặn ngoài dự kiến.

## 1. Silence là gì?

### Silence chặn notification theo điều kiện và thời gian

Trong Alertmanager, silence là một quy tắc tạm thời khớp với alert thông qua tập matcher trên labels. Khi alert khớp một silence đang có hiệu lực, Alertmanager không gửi notification cho alert đó trong khoảng thời gian silence. Silence thường được tạo từ giao diện Alertmanager hoặc API; các công cụ tích hợp có thể cung cấp thêm quy trình phê duyệt và quản lý.

Silence **không dừng việc đánh giá rule** ở Prometheus. Rule vẫn có thể chuyển Pending hoặc Firing; alert vẫn tồn tại trong giao diện và có thể tiếp tục được cập nhật. Silence chủ yếu tác động đến bước gửi notification. Khi silence hết hạn, alert vẫn còn firing có thể được gửi thông báo theo trạng thái và chính sách notification hiện tại.

Ví dụ: đội vận hành dự kiến bảo trì một cụm `catalog` từ 22:00 đến 23:00 UTC. Họ tạo silence khớp `service="catalog"`, `environment="production"` và `maintenance_window="change-1234"` trong đúng một giờ. Nếu trong khoảng đó alert thuộc phạm vi này firing, notification được chặn theo matcher; rule vẫn được đánh giá để đội có thể xem trạng thái trên dashboard.

### Silence không phải là xóa cảnh báo

Các thao tác sau có tác động khác nhau:

| Cơ chế | Tác động chính | Khi phù hợp |
|---|---|---|
| Silence | Tạm chặn notification của alert khớp matcher trong khoảng thời gian xác định | Bảo trì, xử lý sự cố đã biết, nhiễu có thời hạn |
| Inhibition | Chặn notification của alert phụ khi alert nguồn đang firing và điều kiện nhãn khớp | Nhiều triệu chứng do cùng một sự cố gốc |
| Grouping | Gom nhiều alert liên quan thành một notification | Nhiều instance cùng service hoặc cùng nguyên nhân |
| Tắt rule | Ngừng đánh giá hoặc phát sinh alert từ rule đó | Thay đổi cấu hình có kiểm soát khi rule không còn hợp lệ |
| Maintenance mode của nền tảng | Có thể điều phối nhiều hệ thống, lịch bảo trì và trạng thái dịch vụ | Bảo trì cần quản lý đồng bộ trên nhiều công cụ |

Không dùng silence để che một rule sai trong thời gian dài. Nếu cảnh báo luôn không có giá trị, hãy sửa biểu thức, ngưỡng, labels hoặc routing theo quy trình thay đổi cấu hình.

## 2. Bốn thành phần bắt buộc của một silence an toàn

### Phạm vi: chỉ khớp alert cần tạm dừng

Matcher xác định alert nào được silence. Phạm vi cần đủ cụ thể để không chặn các cảnh báo độc lập hoặc quan trọng khác. Thông thường nên cân nhắc các label như:

- `alertname`: tên rule cần tạm tắt.
- `service`: dịch vụ chịu ảnh hưởng.
- `environment`: production, staging hoặc môi trường khác.
- `region`: vùng triển khai cụ thể nếu bảo trì chỉ giới hạn ở một vùng.
- `operation`: hành trình hoặc thao tác liên quan nếu rule có label này.
- `team`: đội sở hữu khi nhãn này được chuẩn hóa.

Tránh matcher quá rộng như chỉ `severity="warning"`, chỉ `environment="production"` hoặc regex khớp mọi dịch vụ. Một silence dành cho một lần bảo trì catalog không nên chặn cảnh báo payment, identity hay các alert bảo mật không liên quan.

### Thời gian: luôn có điểm kết thúc

Mỗi silence cần thời điểm bắt đầu và kết thúc rõ ràng. Thời lượng nên gắn với cửa sổ công việc đã được lên lịch, cộng một khoảng dự phòng hợp lý nếu có lý do. Không tạo silence vô thời hạn hoặc để thời hạn mặc định quá dài mà không rà soát.

Ghi timestamp có múi giờ, tốt nhất lưu và trao đổi bằng UTC trong hệ thống vận hành. Nếu lịch bảo trì được công bố theo giờ địa phương, ghi cả hai cách để tránh nhầm lẫn. Ví dụ: `2026-12-03 22:00 ICT (15:00 UTC)`.

### Chủ sở hữu: một người hoặc vai trò chịu trách nhiệm

Silence phải có owner có thể liên hệ. Owner chịu trách nhiệm:

- Xác nhận lý do và matcher đúng phạm vi.
- Theo dõi công việc trong thời gian silence.
- Kiểm tra alert và tác động trước khi hết hạn.
- Gia hạn khi có lý do được xác nhận, hoặc để silence tự hết hạn.
- Gỡ silence sớm khi công việc kết thúc và notification cần hoạt động lại.
- Cập nhật ticket/change hoặc incident record.

Không chỉ ghi tên đội chung chung nếu không rõ ai đang theo dõi. Có thể dùng tên người trực hoặc vai trò on-call có lịch phân công, kèm mã công việc để ca sau tìm được ngữ cảnh.

### Lý do: nói rõ điều gì đang diễn ra

Lý do cần mô tả sự kiện thực tế, không chỉ ghi “noise”, “ignore” hoặc “maintenance”. Một lý do tốt nêu:

- Hoạt động hoặc sự cố nào đang diễn ra.
- Vì sao notification cụ thể không cần gửi trong khoảng này.
- Ticket, change request hoặc incident ID liên quan.
- Hệ thống và người dùng có thể bị ảnh hưởng như thế nào.
- Điều kiện nào phải được kiểm tra trước khi silence hết hạn.

Ví dụ: “Bảo trì rolling restart cụm catalog production theo CHG-4821; alert instance restart và latency của service catalog có thể phát sinh trong cửa sổ 22:00–23:00 UTC. Owner: on-call Catalog. Kiểm tra synthetic probe và error ratio trước khi kết thúc.”

## 3. Chọn matcher đúng phạm vi

### Hiểu các loại matcher

Alertmanager hỗ trợ các dạng matcher phổ biến:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| `=` | Giá trị label bằng chính xác chuỗi chỉ định | `service="catalog"` |
| `!=` | Giá trị label khác chuỗi chỉ định | `environment!="staging"` |
| `=~` | Giá trị label khớp biểu thức chính quy | `region=~"ap-southeast-1|ap-southeast-2"` |
| `!~` | Giá trị label không khớp biểu thức chính quy | `alertname!~".*Debug.*"` |

Matcher phải được kiểm tra trên một tập alert thực tế trước khi lưu. Đặc biệt, regex rộng hoặc matcher phủ định có thể khớp nhiều alert hơn dự kiến. Cần hiểu cách công cụ xử lý label vắng mặt và chuỗi rỗng theo phiên bản đang sử dụng.

### Ví dụ phạm vi hẹp

Giả sử chỉ muốn tạm dừng alert latency của catalog tại một vùng production:

```text
alertname = CatalogHighLatency
service = catalog
environment = production
region = ap-southeast-1
```

Phạm vi này tốt hơn một matcher chỉ dựa vào `severity=warning`, vì nó không chặn cảnh báo warning của các dịch vụ khác. Nếu một alertname được dùng cho nhiều service, hãy giữ cả `alertname` và `service` để tránh khớp ngoài ý muốn.

### Kiểm tra matcher trước khi tạo

Trước khi xác nhận silence, hãy xem danh sách alert sẽ khớp:

1. Kiểm tra `alertname` và labels thực tế của alert đang firing.
2. Thêm matcher service và environment.
3. Thêm region, operation hoặc component khi phạm vi bảo trì nhỏ hơn toàn dịch vụ.
4. Xem trước số alert khớp và kiểm tra có alert bảo mật hoặc tính toàn vẹn dữ liệu nào bị ảnh hưởng không.
5. Xác nhận matcher vẫn khớp alert sau khi rollout hoặc thay đổi nhãn dự kiến.

Nếu công cụ không hỗ trợ preview đầy đủ, dùng giao diện alert list hoặc truy vấn labels để xác minh trước khi tạo. Không suy đoán tên label từ tên dashboard.

### Tránh dùng nhãn thay đổi liên tục

Không dùng `request_id`, `trace_id`, timestamp, giá trị metric hoặc nội dung lỗi tự do làm matcher chính nếu các giá trị này thay đổi theo từng alert instance. Những label động có thể khiến silence không khớp alert mới hoặc phải liệt kê quá nhiều matcher. Matcher nên dựa trên nhãn ổn định và có ý nghĩa vận hành.

## 4. Đặt thời gian bắt đầu và kết thúc

### Bắt đầu đúng lúc cần thiết

Nếu silence được tạo trước giờ bảo trì, đặt `startsAt` theo giờ bắt đầu đã được phê duyệt. Tránh tạo hiệu lực quá sớm chỉ để “chuẩn bị sẵn” vì khoảng đó có thể che một sự cố ngoài kế hoạch.

Nếu cần chặn notification ngay khi một công việc khẩn bắt đầu, ghi lại thời điểm thực tế và lý do. Không sửa timestamp sau sự kiện mà không lưu dấu vết thay đổi.

### Kết thúc theo thời hạn công việc

Đặt `endsAt` theo thời gian dự kiến kết thúc và khoảng dự phòng được giải thích. Khoảng dự phòng không thay thế việc theo dõi. Nếu bảo trì dự kiến một giờ, không nên đặt silence cả ngày chỉ để tránh phải gia hạn.

Silence hết hạn không có nghĩa dịch vụ đã phục hồi. Nếu alert vẫn firing, notification có thể được gửi lại theo chính sách Alertmanager. Vì vậy, trước khi hết hạn, owner nên kiểm tra trạng thái dịch vụ và quyết định có cần gỡ sớm hoặc gia hạn hợp lệ.

### Gia hạn phải là một quyết định mới có ghi nhận

Không tự động gia hạn silence chỉ vì công việc chưa hoàn tất. Mỗi lần gia hạn cần:

- Lý do vì sao thời gian dự kiến không đủ.
- Trạng thái công việc và tác động hiện tại.
- Xác nhận matcher vẫn đúng phạm vi.
- Owner đang chịu trách nhiệm.
- Thời hạn mới và thời điểm rà soát tiếp theo.

Nếu công việc kéo dài nhiều giờ hoặc nhiều ca trực, cân nhắc tạo các khoảng silence ngắn có rà soát thay vì một silence rất dài.

## 5. Ghi owner và lý do có thể kiểm toán

### Trường thông tin nên có

| Trường | Mục đích | Ví dụ |
|---|---|---|
| Owner / created by | Ai tạo và chịu trách nhiệm | `catalog-oncall` hoặc người trực được phân công |
| Reason / comment | Vì sao cần tạm dừng notification | `Rolling restart theo CHG-4821` |
| Change/incident ID | Liên kết công việc hoặc sự cố | `CHG-4821`, `INC-2038` |
| Matchers | Phạm vi alert bị ảnh hưởng | `service=catalog`, `region=ap-southeast-1` |
| Starts at | Bắt đầu hiệu lực | `2026-12-03T15:00:00Z` |
| Ends at | Hết hiệu lực | `2026-12-03T16:00:00Z` |
| Review time | Thời điểm owner cần kiểm tra | `15:45 UTC` |
| Expected validation | Điều kiện kiểm tra sau bảo trì | Synthetic pass, error ratio ổn định, backlog bình thường |

Trong Alertmanager, các trường thường thấy của silence gồm matcher, thời điểm bắt đầu/kết thúc, `createdBy` và `comment`. Ticket ID, review time hoặc kế hoạch xác minh có thể được ghi trong comment hoặc hệ thống quản lý thay đổi liên kết. Cách lưu cụ thể phụ thuộc công cụ tích hợp của tổ chức.

### Ví dụ comment tốt

```text
Owner: Catalog On-call (primary: on-call engineer)
Reason: Rolling restart of catalog production nodes.
Change: CHG-4821
Scope: CatalogHighLatency and CatalogInstanceRestarted in ap-southeast-1 only.
Window: 2026-12-03 15:00-16:00 UTC.
Review: 15:45 UTC; verify synthetic search, p95 latency and 5xx ratio.
End condition: maintenance complete and service health checks pass.
```

Comment cần ngắn đủ để đọc trong giao diện, nhưng phải cho ca trực tiếp theo biết ai đang chịu trách nhiệm và vì sao notification bị chặn.

## 6. Tạo silence bằng giao diện, API hoặc CLI

### Qua giao diện Alertmanager

Quy trình tổng quát:

1. Mở Alertmanager của đúng môi trường.
2. Tìm alert cần tạm dừng và kiểm tra labels.
3. Chọn chức năng tạo silence.
4. Thêm matcher chính xác cho alertname, service, environment và vùng cần thiết.
5. Đặt thời điểm bắt đầu và kết thúc, kiểm tra múi giờ hiển thị.
6. Điền owner/created by và comment có lý do cùng ticket/change ID.
7. Xem lại danh sách alert sẽ khớp rồi xác nhận.
8. Kiểm tra silence xuất hiện trong danh sách và đúng trạng thái/thời hạn.

Tên nút và bố cục có thể khác nhau giữa các phiên bản. Hãy xác nhận đang thao tác trên Alertmanager production hay staging trước khi lưu.

### Qua `amtool`

`amtool` có thể tạo silence từ dòng lệnh. Ví dụ minh họa:

```bash
amtool silence add \
  alertname="CatalogHighLatency" \
  service="catalog" \
  environment="production" \
  region="ap-southeast-1" \
  --duration="1h" \
  --author="catalog-oncall" \
  --comment="CHG-4821: rolling restart; verify SLI before expiry"
```

Tên cờ và cách xác thực có thể khác theo phiên bản `amtool`; kiểm tra `amtool silence add --help` trên môi trường đang dùng trước khi chạy. Lệnh cần trỏ đúng Alertmanager endpoint và thông tin xác thực theo chính sách tổ chức. Không lưu token hoặc mật khẩu vào comment, shell history hay tài liệu bài học.

Có thể liệt kê silence hiện có để rà soát:

```bash
amtool silence query
```

Và xóa một silence cụ thể khi công việc hoàn tất sớm:

```bash
amtool silence expire <silence-id>
```

Đây là ví dụ CLI; hãy xác nhận cú pháp theo phiên bản và kiểm tra ID trước khi expire. Không xóa silence của người khác nếu chưa xác nhận owner và lý do.

### Qua API

Alertmanager API v2 cung cấp endpoint tạo và quản lý silence. Một payload khái quát có dạng:

```json
{
  "matchers": [
    { "name": "alertname", "value": "CatalogHighLatency", "isRegex": false, "isEqual": true },
    { "name": "service", "value": "catalog", "isRegex": false, "isEqual": true },
    { "name": "environment", "value": "production", "isRegex": false, "isEqual": true },
    { "name": "region", "value": "ap-southeast-1", "isRegex": false, "isEqual": true }
  ],
  "startsAt": "2026-12-03T15:00:00Z",
  "endsAt": "2026-12-03T16:00:00Z",
  "createdBy": "catalog-oncall",
  "comment": "CHG-4821: rolling restart; verify SLI before expiry"
}
```

Payload minh họa cần được kiểm tra với schema API của phiên bản Alertmanager đang triển khai. Bảo vệ endpoint bằng xác thực và phân quyền; chỉ cho phép automation tạo silence trong phạm vi dịch vụ được giao. Không đặt API secret trong source code hoặc file cấu hình công khai.

## 7. Rà soát và quản lý silence đang hoạt động

### Có danh sách silence và người chịu trách nhiệm

Đội vận hành nên có dashboard hoặc báo cáo liệt kê:

- Silence đang active hoặc sắp bắt đầu.
- Silence sắp hết hạn trong khoảng thời gian gần.
- Owner và comment/ticket liên quan.
- Matcher và số alert hiện khớp.
- Silence quá hạn công việc hoặc không còn owner xác nhận.

Rà soát danh sách theo ca trực hoặc trước mỗi cửa sổ bảo trì. Silence không có owner, lý do mơ hồ, matcher quá rộng hoặc thời hạn bất thường cần được xác minh.

### Gỡ sớm khi không còn cần thiết

Nếu bảo trì kết thúc trước thời hạn, owner nên kiểm tra health check và gỡ silence sớm để notification hoạt động lại. Đừng để silence tiếp tục chặn alert chỉ vì thời gian kết thúc đã đặt quá dài.

Trước khi gỡ, kiểm tra alert đang firing và trạng thái dịch vụ. Việc gỡ silence có thể làm notification được gửi theo chính sách hiện tại; hãy chuẩn bị người trực tiếp nhận nếu alert vẫn còn hoạt động.

### Không gia hạn theo thói quen

Khi một silence sắp hết hạn, hãy kiểm tra công việc đã hoàn thành hay chưa. Nếu chưa, owner phải xác nhận lý do gia hạn, matcher và thời hạn mới. Nếu owner không phản hồi, silence nên hết hạn theo lịch để hệ thống cảnh báo trở lại, trừ khi có quy trình escalation được phê duyệt khác.

## 8. Silence và inhibition: chọn đúng cơ chế

| Tiêu chí | Silence | Inhibition |
|---|---|---|
| Điều kiện bắt đầu | Người vận hành hoặc automation tạo theo kế hoạch/sự kiện | Alert nguồn đang firing và matcher quan hệ thỏa mãn |
| Thời hạn | Có `startsAt` và `endsAt` | Có hiệu lực theo trạng thái alert nguồn và rule inhibition |
| Owner/lý do | Nên ghi người tạo, owner, comment và ticket | Thường được quản lý trong cấu hình rule và ownership của hệ thống cảnh báo |
| Phạm vi | Matcher được chọn trực tiếp cho thời gian xác định | Alert đích bị chặn khi alert nguồn và các nhãn `equal` phù hợp |
| Ví dụ | Tạm dừng alert restart trong cửa sổ bảo trì đã duyệt | Chặn latency warning khi service unavailable alert đang firing |
| Rủi ro | Silence rộng hoặc kéo dài có thể che sự cố mới | Inhibition quá rộng có thể chặn cảnh báo độc lập |

Silence phù hợp với một ngoại lệ có thời hạn và có người chịu trách nhiệm. Inhibition phù hợp với quan hệ nguyên nhân/triệu chứng có thể mô tả bằng alert và labels. Không dùng silence dài để thay thế một inhibition rule cần thiết, và không tạo inhibition chỉ để che một đợt bảo trì cụ thể.

## 9. Rủi ro và biện pháp bảo vệ

### Silence quá rộng

Một matcher `service="checkout"` có thể chặn tất cả alert của checkout, bao gồm lỗi dữ liệu, bảo mật hoặc phụ thuộc không nằm trong phạm vi bảo trì. Hãy thêm `alertname`, `region`, `operation` hoặc component khi cần. Xem lại số alert khớp trước khi lưu.

### Silence không có thời hạn hoặc quá dài

Một silence tồn tại nhiều ngày có thể bị quên và che sự cố mới. Luôn đặt end time, giới hạn thời lượng theo chính sách và có rà soát trước khi hết hạn. Nếu cần ngoại lệ dài hạn, hãy xử lý nguyên nhân cảnh báo hoặc thiết kế chính sách riêng có phê duyệt, owner và lịch kiểm tra.

### Owner không còn trực

Nếu người tạo đổi ca hoặc rời nhóm, silence vẫn có thể còn hiệu lực. Ghi owner theo vai trò on-call có thể chuyển giao, thêm ticket ID và yêu cầu bàn giao khi hết ca. Một owner cá nhân vẫn cần có người thay thế hoặc đội chịu trách nhiệm cuối cùng.

### Comment không giải thích lý do

Comment “maintenance” không giúp người khác biết hệ thống nào, thay đổi nào hoặc khi nào cần xác minh. Gắn change/incident ID và tiêu chí kết thúc. Tránh ghi thông tin nhạy cảm hoặc bí mật trong comment.

### Nhầm silence với phục hồi

Silence không thay đổi trạng thái alert thành resolved. Nếu dashboard vẫn cho thấy alert firing, dịch vụ có thể vẫn đang lỗi. Người trực cần theo dõi trạng thái rule và SLI ngay cả khi notification bị chặn.

### Không theo dõi silence của hệ thống quan sát

Nếu notification bị chặn do silence, hệ thống vẫn cần ghi nhận alert và lịch sử. Hãy giám sát số silence active, silence quá dài, matcher quá rộng và việc tạo silence bất thường. Automation tạo silence cần audit log và giới hạn quyền.

## 10. Quy trình vận hành một silence

### Trước khi tạo

1. Xác định công việc hoặc sự cố đã biết cần tạm dừng notification.
2. Xác nhận alert cụ thể và labels thực tế.
3. Chọn matcher hẹp, loại trừ alert độc lập quan trọng.
4. Xác định giờ bắt đầu, giờ kết thúc và múi giờ.
5. Chỉ định owner chính và vai trò thay thế.
6. Ghi lý do, ticket/change/incident ID và điều kiện xác minh.
7. Kiểm tra danh sách alert khớp và xin phê duyệt theo chính sách nếu cần.

### Trong thời gian silence

1. Theo dõi công việc bảo trì hoặc xử lý sự cố.
2. Xem trạng thái alert và SLI trên dashboard; silence không thay thế giám sát.
3. Kiểm tra xem có alert mới ngoài phạm vi silence hay không.
4. Cập nhật ticket và bàn giao owner nếu đổi ca.
5. Nếu công việc kết thúc sớm, kiểm tra dịch vụ và expire silence.

### Trước khi hết hạn

1. Kiểm tra công việc đã hoàn tất chưa.
2. Xác minh synthetic check, SLI, error ratio, latency và backlog phù hợp với dịch vụ.
3. Kiểm tra alert còn firing sẽ được thông báo lại như thế nào.
4. Nếu cần gia hạn, ghi lý do mới, owner, phạm vi và thời hạn; không gia hạn tự động.
5. Nếu không có xác nhận gia hạn, để silence hết hạn theo lịch đã đặt.

### Sau khi kết thúc

1. Xác nhận silence đã expired hoặc được expire thủ công.
2. Kiểm tra notification đã hoạt động lại.
3. Ghi lại kết quả, thời gian thực tế và các alert bị khớp trong cửa sổ silence.
4. Rà soát xem có sự cố nào bị chậm phát hiện hoặc cần xử lý hậu kiểm không.
5. Đóng ticket/change theo quy trình và lưu audit trail.

## 11. Ví dụ: bảo trì cụm catalog

Đội Catalog dự kiến rolling restart một vùng production từ 15:00 đến 16:00 UTC. Trong quá trình restart, alert `CatalogInstanceRestarted` và một số alert latency có thể firing ngắn. Đội quyết định tạm dừng notification của hai alert này tại đúng vùng đang bảo trì.

Silence được tạo với:

- Matchers: `service="catalog"`, `environment="production"`, `region="ap-southeast-1"` và alertname thuộc danh sách đã duyệt.
- Bắt đầu: 15:00 UTC.
- Kết thúc: 16:00 UTC.
- Owner: Catalog On-call.
- Lý do: rolling restart theo `CHG-4821`.
- Kiểm tra: synthetic search, p95 latency, tỷ lệ 5xx và trạng thái replica trước 15:50 UTC.

Trong cửa sổ này, Prometheus vẫn đánh giá rule. Đội xem alert trên giao diện và dashboard. Nếu phát hiện lỗi dữ liệu hoặc lỗi bảo mật không nằm trong matcher, notification vẫn được gửi. Nếu restart hoàn tất lúc 15:35 và SLI ổn định, owner expire silence sớm. Nếu công việc chưa xong lúc 15:50, owner rà soát tác động và xin gia hạn đến thời điểm cụ thể; không kéo dài mặc định cả ca trực.

Khi silence hết hạn, alert vẫn firing có thể gửi notification lại. Owner và người trực tiếp nhận cần được thông báo trước về khả năng này để tránh nhầm với một sự cố mới.

## 12. Kiểm thử và kiểm toán

Trước khi đưa quy trình silence vào vận hành, hãy kiểm thử:

| Kịch bản | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| Matcher chính xác | Tạo alert có labels khớp | Notification bị chặn trong đúng khoảng thời gian |
| Matcher ngoài phạm vi | Tạo alert cùng service nhưng khác region hoặc alertname | Notification vẫn được gửi |
| Chưa đến giờ bắt đầu | Tạo silence có `startsAt` trong tương lai | Alert chưa bị silence trước thời điểm bắt đầu |
| Hết hạn | Để silence tới `endsAt` | Silence hết hiệu lực; alert còn firing có thể thông báo lại |
| Expire sớm | Gỡ silence trước hạn | Notification hoạt động lại theo chính sách |
| Gia hạn | Cập nhật thời hạn và comment theo quy trình | Owner, lý do và thời hạn mới được ghi nhận |
| Owner không phản hồi | Không xác nhận gia hạn | Silence tự hết hạn; không bị kéo dài vô hạn |
| Inhibition đồng thời | Alert nguồn và alert đích cùng firing | Inhibition hoạt động độc lập với silence |
| Alert vẫn được đánh giá | Theo dõi rule state trong lúc silence | Alert vẫn hiển thị trạng thái; chỉ notification bị chặn |
| Audit | Xem lịch sử tạo/sửa/xóa silence | Có thể xác định ai tạo, lý do, matcher và thời hạn |

Các chỉ số quản trị có thể theo dõi gồm số silence active, tỷ lệ silence quá thời hạn chính sách, số silence không có ticket, thời gian trung bình, số lần gia hạn và số alert firing trong khi bị silence. Dùng chúng để phát hiện quy trình tạm tắt đang bị lạm dụng hoặc trở thành cách che cảnh báo chất lượng thấp.

## 13. Checklist trước khi xác nhận

- [ ] Đúng Alertmanager và đúng môi trường.
- [ ] Matcher khớp đúng alert cần tạm dừng; không bao phủ dịch vụ hoặc vùng ngoài phạm vi.
- [ ] Đã kiểm tra các alert bảo mật, dữ liệu và hành trình quan trọng không bị chặn ngoài dự kiến.
- [ ] Có `startsAt` và `endsAt` rõ ràng, kèm múi giờ.
- [ ] Thời lượng gắn với lịch công việc và không dài hơn cần thiết.
- [ ] Có owner có thể liên hệ và cách bàn giao khi đổi ca.
- [ ] Comment nêu lý do, ticket/change/incident ID và điều kiện kết thúc.
- [ ] Có thời điểm rà soát trước khi hết hạn.
- [ ] Có dashboard hoặc cách theo dõi alert state trong lúc notification bị chặn.
- [ ] Đã xác định cách xử lý nếu alert vẫn firing khi silence hết hạn.
- [ ] Có audit trail và quyền tạo silence được giới hạn.

## 14. Bài tập thực hành

Giả sử đội Platform cần bảo trì một vùng production trong 45 phút. Trong lúc đó, alert restart instance và latency của một dịch vụ có thể firing; các alert dữ liệu sai, bảo mật và lỗi ở vùng khác vẫn cần được gửi.

1. Viết bộ matcher hẹp để chỉ khớp hai alert trong vùng bảo trì.
2. Chọn `startsAt`, `endsAt`, múi giờ và thời lượng dự phòng hợp lý.
3. Viết comment có owner, change ID, lý do và điều kiện xác minh.
4. Nêu ai chịu trách nhiệm kiểm tra trước khi hết hạn và ai tiếp nhận khi đổi ca.
5. Mô tả cách xử lý nếu bảo trì kết thúc sớm hoặc cần kéo dài.
6. Giải thích alert rule và dashboard hoạt động thế nào trong khi silence có hiệu lực.
7. Lập kiểm thử để chứng minh alert ở vùng khác và alert dữ liệu sai vẫn gửi notification.
8. Đề xuất báo cáo audit để phát hiện silence không owner, quá dài hoặc thường xuyên gia hạn.

Nhờ một người khác rà soát matcher và comment trước khi tạo thử trong môi trường không production. Nếu họ không thể xác định chính xác alert nào bị chặn, ai chịu trách nhiệm hoặc silence kết thúc khi nào, thông tin chưa đủ để xác nhận.

## Mẫu ghi nhận silence

Mẫu YAML sau là tài liệu quy trình tham khảo, không phải schema cấu hình trực tiếp của Alertmanager.

```yaml
silence_request:
  service: catalog
  environment: production
  owner: catalog-oncall
  change_id: CHG-4821
  reason: rolling restart of catalog nodes

  matchers:
    - name: alertname
      operator: equals
      value: CatalogInstanceRestarted
    - name: service
      operator: equals
      value: catalog
    - name: environment
      operator: equals
      value: production
    - name: region
      operator: equals
      value: ap-southeast-1

  window:
    starts_at: "2026-12-03T15:00:00Z"
    ends_at: "2026-12-03T16:00:00Z"
    review_at: "2026-12-03T15:50:00Z"

  validation:
    - synthetic_search_passes
    - p95_latency_within_objective
    - error_ratio_stable
    - replicas_healthy

  renewal:
    requires_owner_confirmation: true
    requires_updated_reason: true
    requires_new_end_time: true
```

Trước khi tạo silence thật, đối chiếu mẫu với alert labels hiện có, lịch bảo trì đã duyệt và schema của công cụ đang triển khai. Khi hết thời hạn, xác minh notification hoạt động lại và lưu kết quả vào ticket. Một silence an toàn luôn có phạm vi hẹp, thời hạn rõ, owner có trách nhiệm và lý do có thể kiểm toán.
