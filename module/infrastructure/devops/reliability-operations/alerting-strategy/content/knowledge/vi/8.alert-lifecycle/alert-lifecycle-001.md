# Các trạng thái bình thường, chờ xác nhận, đang kích hoạt và đã kết thúc

Một cảnh báo không chỉ có hai trạng thái “có lỗi” và “hết lỗi”. Trong suốt vòng đời, điều kiện có thể chưa vi phạm, vừa vi phạm nhưng cần chờ xác nhận, đã đủ điều kiện phát cảnh báo, hoặc đã phục hồi. Sau đó, hệ thống thông báo còn có thể đang chờ gom nhóm, đã gửi, bị silence hoặc được gửi lại theo chu kỳ. Nếu không phân biệt các bước này, đội vận hành dễ nhầm một alert đang `pending` với một sự cố đã được báo, hoặc nhầm trạng thái `resolved` với việc người dùng đã xác nhận sự cố được xử lý hoàn toàn.

Trong `DEVOPS_ALERTING_STRATEGY`, hiểu đúng vòng đời cảnh báo giúp đặt thời gian chờ hợp lý, giảm thông báo chớp tắt, định tuyến đúng đội trực và kiểm thử được toàn bộ đường truyền. Bài học này tập trung vào bốn trạng thái mà người vận hành thường gặp: **bình thường**, **chờ xác nhận**, **đang kích hoạt** và **đã kết thúc**; đồng thời giải thích mối liên hệ giữa trạng thái rule, trạng thái alert instance và trạng thái thông báo.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Mô tả ý nghĩa và điều kiện chuyển đổi giữa Normal/Inactive, Pending, Firing và Resolved.
- Phân biệt trạng thái đánh giá rule với việc Alertmanager hoặc hệ thống thông báo đã gửi thông báo hay chưa.
- Giải thích tác dụng của `for`, `keep_firing_for`, evaluation interval và chu kỳ nhóm thông báo.
- Nhận biết alert chớp tắt, dữ liệu stale, no-data, thay đổi nhãn và nhiều alert instance.
- Thiết kế nội dung và routing để người trực hiểu alert đang ở trạng thái nào và cần hành động gì.
- Kiểm thử các chuyển đổi trạng thái, thông báo firing/resolved và tình huống phục hồi.

## 1. Vòng đời của một cảnh báo

### Bốn trạng thái chính

Trong mô hình rule phổ biến như Prometheus, một alert instance được đánh giá qua các trạng thái sau:

| Trạng thái | Ý nghĩa | Điều kiện điển hình |
|---|---|---|
| Bình thường (Normal/Inactive) | Biểu thức cảnh báo hiện không trả về alert instance tương ứng | Điều kiện vi phạm chưa đúng hoặc đã hết đúng |
| Chờ xác nhận (Pending) | Điều kiện đã đúng nhưng chưa kéo dài đủ thời gian yêu cầu | Biểu thức trả về kết quả và bộ đếm `for` chưa hoàn tất |
| Đang kích hoạt (Firing) | Điều kiện đã được xác nhận và alert cần được xử lý theo chính sách | Điều kiện vẫn đúng sau thời gian chờ; hoặc đã firing và đang trong thời gian giữ trạng thái nếu có cấu hình |
| Đã kết thúc (Resolved) | Alert instance đã ngừng firing vì điều kiện không còn đúng hoặc đã hết thời gian giữ | Hệ thống đánh giá trạng thái phục hồi và gửi sự kiện resolved nếu tích hợp thông báo hỗ trợ |

Tên trạng thái có thể khác nhau giữa các nền tảng. Prometheus biểu diễn trạng thái rule alert là `inactive`, `pending` hoặc `firing`; `resolved` thường là trạng thái kết thúc của alert được gửi tới Alertmanager hoặc hệ thống thông báo. Các nền tảng khác có thể hiển thị Normal, OK, Closed hoặc Completed. Hãy kiểm tra cách công cụ đang dùng định nghĩa từng trạng thái.

### Sơ đồ chuyển trạng thái

```mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Pending: Điều kiện cảnh báo đúng
    Pending --> Normal: Điều kiện hết đúng trước thời gian for
    Pending --> Firing: Điều kiện liên tục đúng đủ thời gian for
    Firing --> Resolved: Điều kiện phục hồi và hết thời gian giữ
    Resolved --> Normal: Chu kỳ đánh giá tiếp theo không còn vi phạm
    Resolved --> Pending: Điều kiện vi phạm lại
```

Sơ đồ thể hiện cách hiểu khái quát. Trong Prometheus, khi biểu thức không còn trả về một alert instance, instance đó được xem là inactive; Alertmanager có thể nhận một cập nhật resolved nếu trước đó nó đã nhận firing và cấu hình gửi thông báo resolved được bật. Không phải công cụ nào cũng giữ `Resolved` như một trạng thái kéo dài trong giao diện.

## 2. Bình thường: điều kiện đang được đáp ứng

### Ý nghĩa

Trạng thái Normal hoặc Inactive cho biết rule không phát hiện điều kiện vi phạm tại lần đánh giá hiện tại. Ví dụ, tỷ lệ lỗi checkout đang dưới ngưỡng, độ trễ vẫn nằm trong SLO hoặc hàng đợi chưa vượt giới hạn.

Normal không phải bằng chứng tuyệt đối rằng dịch vụ khỏe. Nó chỉ có nghĩa là rule không trả về alert instance. Kết quả có thể sai lệch nếu:

- Metric không được thu thập hoặc target biến mất.
- Biểu thức có mẫu số bằng không hoặc không có dữ liệu.
- Metric không đại diện cho hành trình người dùng cần bảo vệ.
- Nhãn hoặc bộ lọc loại nhầm một nhóm request.
- Rule chưa được triển khai hoặc không được đánh giá.

Vì vậy, cần có tín hiệu theo dõi chính hệ thống quan sát, như scrape failure, missing series, evaluation error và độ trễ ingest. Không được coi “không có alert” là “không có sự cố” nếu chưa xác nhận dữ liệu vẫn được thu thập và rule vẫn chạy.

### Khi nào alert trở về Normal?

Khi biểu thức không còn thỏa điều kiện, một alert chưa từng firing có thể trở lại inactive. Một alert đã firing có thể chuyển sang resolved sau khi điều kiện phục hồi và mọi khoảng giữ trạng thái đã kết thúc. Nếu công cụ hỗ trợ `keep_firing_for`, alert có thể tiếp tục ở firing trong một khoảng sau khi biểu thức đã hết đúng nhằm tránh phục hồi giả do một mẫu tốt đơn lẻ.

Khi xem dashboard, hãy phân biệt thời điểm điều kiện phục hồi với thời điểm trạng thái alert thực sự kết thúc. Hai mốc có thể khác nhau do evaluation interval, `keep_firing_for`, độ trễ dữ liệu hoặc xử lý thông báo.

## 3. Chờ xác nhận (Pending): điều kiện vừa vi phạm

### Vì sao cần Pending?

Một metric có thể vượt ngưỡng trong thời gian ngắn do burst tải, một lần retry, một mẫu bị lỗi hoặc biến động bình thường. Nếu phát page ngay ở lần đầu tiên, người trực có thể nhận nhiều cảnh báo thoáng qua. Pending cho phép hệ thống chờ xem điều kiện có tiếp tục tồn tại hay không.

Ví dụ, rule cảnh báo khi tỷ lệ lỗi 5xx vượt 5% và có `for: 3m`. Khi biểu thức bắt đầu trả về alert instance, trạng thái chuyển từ inactive sang pending. Nếu điều kiện hết đúng trước khi đủ ba phút, alert trở về inactive mà không phát thông báo firing. Nếu điều kiện tiếp tục đúng đủ thời gian, alert chuyển sang firing.

### Thời gian `for` và nhịp đánh giá

Trong Prometheus, `for` là thời gian biểu thức phải liên tục trả về alert instance trước khi trạng thái chuyển từ pending sang firing. Việc kiểm tra chỉ xảy ra tại các lần evaluation, vì vậy thời điểm chuyển trạng thái thực tế có thể muộn hơn một chút so với đúng thời lượng `for`.

Ví dụ:

```yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum(rate(http_requests_total{service="checkout", code=~"5.."}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m])) > 0.05
        for: 3m
        labels:
          severity: page
          service: checkout
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt 5%"
          description: "Kiểm tra tỷ lệ lỗi theo operation và trace của các phụ thuộc."
```

Với evaluation interval 30 giây và `for: 3m`, rule cần quan sát điều kiện đúng qua các lần đánh giá trong khoảng ba phút. Thời điểm firing có thể trễ thêm gần một evaluation interval tùy thời điểm điều kiện bắt đầu so với lịch đánh giá. Range window `[5m]` trong biểu thức là cửa sổ dữ liệu để tính tỷ lệ; nó không phải thời gian Pending. `for` và range window giải quyết hai vấn đề khác nhau.

### Chọn `for` theo mức độ ảnh hưởng

Không có một giá trị `for` phù hợp với mọi rule. Hãy xem xét:

- Sự cố có thể gây hậu quả đáng kể sau bao lâu?
- Một spike ngắn có phải là điều cần xử lý không?
- SLI có đủ mẫu và ổn định không?
- Evaluation interval và độ trễ ingest là bao nhiêu?
- Người trực cần được thông báo trước khi error budget bị tiêu thụ đến mức nào?

Với lỗi đăng nhập diện rộng, thời gian chờ có thể ngắn. Với dung lượng đĩa tăng chậm hoặc độ trễ batch, có thể dùng thời gian xác nhận dài hơn. Nếu sự kiện đơn lẻ có hậu quả nghiêm trọng, chẳng hạn phát hiện mất dữ liệu đã xác nhận, không nên thêm `for` dài chỉ để giảm nhiễu.

## 4. Đang kích hoạt (Firing): cần xử lý theo chính sách

### Ý nghĩa

Firing có nghĩa điều kiện cảnh báo đã được xác nhận theo rule. Đây là lúc alert cần được chuyển tới nơi có trách nhiệm theo mức độ nghiêm trọng và chính sách routing. Firing không nhất thiết có nghĩa người trực đã nhận hoặc đọc thông báo. Alert có thể đang chờ Alertmanager gom nhóm, đang bị silence, bị inhibition hoặc gặp lỗi ở kênh gửi.

Do đó cần tách hai câu hỏi:

1. **Rule state:** điều kiện có đang firing không?
2. **Notification state:** thông báo đã được gửi, bị trì hoãn, bị silence, bị inhibition hay thất bại?

Dashboard rule và lịch sử notification cần được đối chiếu khi điều tra sự cố “alert đã firing nhưng không ai nhận được”.

### Nội dung alert cần đủ ngữ cảnh

Một alert firing nên cung cấp:

- Tên dịch vụ và hành trình bị ảnh hưởng.
- Triệu chứng hoặc SLI vi phạm, giá trị hiện tại và ngưỡng/mục tiêu.
- Mức độ ảnh hưởng, vùng, operation hoặc nhóm người dùng nếu có dữ liệu.
- Severity và đội sở hữu.
- Liên kết dashboard, log, trace và runbook.
- Hành động đầu tiên người trực nên thực hiện.

Tránh annotation chung chung như “CPU high” hoặc “service down” nếu không có thông tin để xác định tác động và bước điều tra. Nếu alert chỉ là cảnh báo nội bộ sớm, hãy ghi rõ đó là nguy cơ cần theo dõi hay yêu cầu can thiệp ngay.

### Định danh alert instance và nhãn

Alert instance thường được nhận diện bởi tập nhãn của nó. Các nhãn như `service`, `environment`, `region`, `operation` và `severity` có thể giúp phân biệt các instance cần định tuyến riêng. Nếu một nhãn thay đổi theo thời gian hoặc có giá trị quá chi tiết, hệ thống có thể coi đó là alert instance mới.

Ví dụ, nếu đưa `request_id` hoặc timestamp vào label, mỗi request có thể tạo ra một alert instance khác nhau, làm tăng số lượng cảnh báo và gây khó khăn cho grouping. Định danh request phù hợp hơn trong log hoặc trace. Giữ nhãn alert ở mức ổn định, có ý nghĩa vận hành và giới hạn cardinality.

## 5. Đã kết thúc (Resolved): điều kiện đã phục hồi

### Resolved có nghĩa gì?

Resolved cho biết alert instance đã hết điều kiện firing theo logic và thời gian giữ của hệ thống. Ví dụ, tỷ lệ lỗi checkout đã giảm dưới ngưỡng, hàng đợi đã trở lại giới hạn hoặc probe đã xác nhận endpoint hoạt động trở lại.

Resolved không nhất thiết chứng minh toàn bộ tác động nghiệp vụ đã được khắc phục. Có thể endpoint đã trả lời nhưng các giao dịch tồn đọng vẫn chưa được xử lý, dữ liệu chưa được đối soát hoặc người dùng vẫn cần được hỗ trợ. Hãy phân biệt phục hồi của tín hiệu với hoàn tất xử lý sự cố.

### Thông báo resolved

Thông báo kết thúc giúp người nhận biết alert đã phục hồi và không cần tiếp tục xử lý điều kiện đó. Một thông báo resolved hữu ích nên có:

- Tên alert và các nhãn nhận diện giống với thông báo firing.
- Thời điểm bắt đầu và thời điểm phục hồi.
- Thời lượng alert ở trạng thái firing.
- Giá trị hoặc điều kiện cho thấy tín hiệu đã trở lại bình thường.
- Ghi chú nếu còn bước hậu kiểm, backlog hoặc xác minh nghiệp vụ.

Một số hệ thống có thể cấu hình không gửi thông báo resolved cho một số route. Nếu tắt thông báo này, cần có cách khác để người trực biết alert đã kết thúc, ví dụ dashboard, incident timeline hoặc cập nhật ticket. Không nên để người nhận hiểu rằng cảnh báo vẫn đang hoạt động khi hệ thống đã tự resolve.

### `keep_firing_for` và phục hồi ổn định

Trong Prometheus, `keep_firing_for` có thể giữ alert ở trạng thái firing thêm một khoảng sau khi biểu thức không còn trả về alert instance. Cơ chế này giúp giảm tình trạng resolved rồi firing lại ngay khi tín hiệu dao động quanh ngưỡng.

Ví dụ:

```yaml
groups:
  - name: api-alerts
    rules:
      - alert: ApiLatencyHigh
        expr: histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{service="catalog"}[5m]))) > 0.8
        for: 2m
        keep_firing_for: 5m
        labels:
          severity: ticket
          service: catalog
        annotations:
          summary: "Độ trễ p95 của catalog vượt 800 ms"
          description: "Kiểm tra trace và độ trễ của các phụ thuộc."
```

Trong ví dụ, điều kiện phải đúng đủ hai phút mới firing. Khi biểu thức hết đúng, alert tiếp tục firing tối đa năm phút trước khi resolve, nếu điều kiện không tái xuất hiện. `keep_firing_for` không phải thời gian chờ trước khi firing; nó là khoảng giữ trạng thái sau khi điều kiện đã hết đúng. Hãy kiểm tra phiên bản Prometheus đang chạy có hỗ trợ trường này hay không.

Không dùng thời gian giữ quá dài để che giấu việc rule không ổn định. Nếu tín hiệu liên tục dao động, hãy xem lại SLI, cửa sổ truy vấn, ngưỡng, dữ liệu thiếu và chất lượng telemetry.

## 6. Phân biệt vòng đời alert với vòng đời thông báo

### Alertmanager có các bộ định thời riêng

Sau khi rule firing, alert có thể được gửi tới Alertmanager hoặc một hệ thống quản lý cảnh báo khác. Với Alertmanager, các bộ định thời thường gặp gồm:

| Tham số | Vai trò | Tác động |
|---|---|---|
| `group_wait` | Chờ trước khi gửi thông báo đầu tiên cho một nhóm mới | Cho các alert liên quan khác xuất hiện để gom chung; có thể trì hoãn thông báo đầu |
| `group_interval` | Khoảng chờ trước khi gửi cập nhật cho một nhóm đã thông báo | Gom các thay đổi mới vào thông báo tiếp theo |
| `repeat_interval` | Khoảng thời gian trước khi nhắc lại một nhóm vẫn còn firing | Nhắc người nhận về sự cố kéo dài |

Các bộ định thời này không thay thế `for`. `for` thuộc bước đánh giá rule; các timer của Alertmanager điều khiển thời điểm gửi notification sau khi alert đã được gửi tới Alertmanager.

Ví dụ cấu hình minh họa:

```yaml
route:
  receiver: default-team
  group_by: ["alertname", "service", "severity"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

receivers:
  - name: default-team
    # Khai báo integration thực tế tại đây.
```

Đây là cấu trúc rút gọn để giải thích timer; receiver cần được cấu hình bằng integration thật. Thời gian thực tế có thể chịu thêm độ trễ mạng, retry và giới hạn của hệ thống nhận thông báo.

### Grouping, inhibition và silence ảnh hưởng tới notification

- **Grouping:** gom các alert instance liên quan vào một notification để giảm thông báo lặp.
- **Inhibition:** ngăn thông báo của alert thứ cấp khi một alert cấp cao hơn đang firing và các điều kiện nhãn khớp.
- **Silence:** tạm thời chặn notification theo bộ lọc nhãn và khoảng thời gian được chỉ định.
- **Deduplication:** tránh gửi lại cùng một notification khi trạng thái và nhóm alert chưa thay đổi theo cách cần thông báo.

Những cơ chế này thường ảnh hưởng tới việc gửi thông báo, không làm cho điều kiện trong rule tự biến mất. Một alert vẫn có thể firing trong khi notification bị silence hoặc inhibition. Người vận hành cần kiểm tra lịch sử trạng thái và trạng thái suppression trước khi kết luận alert đã resolve.

## 7. Những tình huống chuyển trạng thái cần hiểu

| Tình huống | Diễn biến có thể thấy | Cách xử lý |
|---|---|---|
| Spike ngắn | Normal → Pending → Normal | Không page nếu thời gian chờ đã được thiết kế đúng; kiểm tra spike có thực sự vô hại không |
| Sự cố kéo dài | Normal → Pending → Firing | Nhận notification, xác nhận ảnh hưởng và làm theo runbook |
| Phục hồi ổn định | Firing → Resolved → Normal/Inactive | Xác minh tín hiệu và kết quả nghiệp vụ đã phục hồi |
| Chập chờn quanh ngưỡng | Firing ↔ Resolved hoặc lặp Pending/Firing | Xem lại cửa sổ, hysteresis, `for` và `keep_firing_for` |
| Mất metric | Alert có thể biến mất hoặc biểu thức trả no-data | Tạo cảnh báo riêng cho scrape failure, missing series và telemetry pipeline |
| Nhãn thay đổi | Alert cũ kết thúc, alert instance mới xuất hiện | Chuẩn hóa label ổn định và tránh nhãn có cardinality cao |
| Bị silence | Rule vẫn firing nhưng không gửi notification theo silence | Kiểm tra người tạo, matcher, lý do và thời hạn silence |
| Bị inhibition | Alert phụ firing nhưng notification bị chặn bởi alert chính | Kiểm tra alert chính và xác nhận inhibition không che sự cố độc lập |
| Gửi thông báo lỗi | Rule firing nhưng receiver không nhận được | Kiểm tra Alertmanager, integration, retry và trạng thái delivery |

Một trạng thái alert có thể không xuất hiện trong dashboard nếu series bị stale hoặc rule không có dữ liệu. Không được coi việc alert biến mất là bằng chứng phục hồi nếu chưa kiểm tra nguyên nhân mất series.

## 8. Ví dụ vòng đời cho dịch vụ checkout

Giả sử rule theo dõi tỷ lệ lỗi 5xx của checkout trong cửa sổ năm phút, ngưỡng 5% và `for: 3m`.

1. **Normal:** tỷ lệ lỗi là 0,5%; không có alert instance.
2. **Pending:** tỷ lệ lỗi tăng lên 8%; biểu thức đúng nhưng chưa kéo dài đủ ba phút.
3. **Trở lại Normal:** sau một phút, tỷ lệ lỗi giảm xuống 2%; điều kiện hết đúng trước khi firing. Không gửi page.
4. **Pending lần nữa:** một đợt lỗi mới làm tỷ lệ tăng lên 12%; bộ đếm `for` bắt đầu cho alert instance hiện tại.
5. **Firing:** điều kiện duy trì đủ ba phút; alert được gửi tới Alertmanager và route tới Commerce On-call.
6. **Notification:** Alertmanager có thể chờ `group_wait`, gom các alert liên quan rồi gửi một thông báo. Nếu đang có silence khớp, notification có thể bị chặn trong thời hạn silence.
7. **Phục hồi tín hiệu:** tỷ lệ lỗi giảm dưới ngưỡng. Nếu không có `keep_firing_for`, rule có thể ngừng firing ở lần đánh giá tiếp theo; nếu có cấu hình giữ trạng thái, alert tiếp tục firing trong khoảng đó.
8. **Resolved:** alert được đánh dấu kết thúc và hệ thống có thể gửi thông báo resolved. Đội trực vẫn cần xác nhận backlog giao dịch, trạng thái đơn hàng và đối soát thanh toán đã ổn định.

Ví dụ này cho thấy thời điểm rule chuyển firing, thời điểm notification được gửi và thời điểm sự cố được xác nhận xử lý xong là ba mốc khác nhau.

## 9. Thiết kế nội dung và quy trình xử lý theo trạng thái

Một alert nên giúp người nhận hiểu trạng thái hiện tại và bước tiếp theo. Có thể dùng mẫu nội dung:

| Trạng thái | Thông tin nên hiển thị |
|---|---|
| Normal | Tín hiệu hiện nằm trong giới hạn; dữ liệu được cập nhật gần nhất lúc nào |
| Pending | Điều kiện vi phạm, thời gian đã chờ, thời gian `for` còn lại hoặc thời điểm đánh giá dự kiến |
| Firing | Triệu chứng, ảnh hưởng, severity, owner, dashboard, runbook và hành động đầu tiên |
| Resolved | Thời điểm phục hồi, thời lượng firing, điều kiện phục hồi và bước hậu kiểm còn lại |

Không phải nền tảng nào cũng gửi thông báo khi chuyển sang Pending hoặc Normal. Thông thường chỉ Firing và Resolved được gửi tới đội trực để tránh thông báo quá nhiều. Tuy nhiên, trạng thái Pending và Normal vẫn nên hiển thị trên dashboard hoặc trang rule evaluation để hỗ trợ điều tra.

Runbook nên có các bước riêng cho:

- Xác minh alert có phản ánh ảnh hưởng người dùng thật hay chỉ là lỗi telemetry.
- Xác định phạm vi theo vùng, operation, phiên bản và phụ thuộc.
- Thực hiện hành động giảm thiểu an toàn.
- Theo dõi SLI cho đến khi phục hồi ổn định.
- Xác nhận các công việc tồn đọng hoặc dữ liệu cần đối soát đã hoàn tất.
- Ghi lại thời điểm firing, resolved và thời điểm incident được đóng.

## 10. Kiểm thử vòng đời cảnh báo

Trước khi đưa rule vào production, hãy kiểm thử cả chuyển trạng thái và đường thông báo:

1. **Điều kiện bình thường:** xác nhận rule inactive khi dữ liệu nằm trong giới hạn.
2. **Vi phạm ngắn:** tạo spike ngắn hơn `for`; xác nhận alert pending rồi trở lại inactive mà không page.
3. **Vi phạm kéo dài:** giữ điều kiện quá `for`; xác nhận alert chuyển firing đúng thời điểm dự kiến.
4. **Phục hồi:** đưa metric về bình thường; xác nhận alert resolve theo logic đã cấu hình.
5. **Giữ trạng thái:** nếu có `keep_firing_for`, xác nhận alert không resolve trước khi hết thời gian giữ.
6. **Thông báo:** xác nhận route, grouping, `group_wait`, `group_interval` và repeat hoạt động như dự kiến.
7. **Resolved notification:** xác nhận người nhận biết alert đã kết thúc hoặc có kênh thay thế để xem trạng thái.
8. **Silence và inhibition:** tạo trường hợp kiểm thử có kiểm soát; xác nhận suppression đúng phạm vi và hết hạn đúng lúc.
9. **Mất dữ liệu:** dừng exporter hoặc loại target khỏi service discovery; xác nhận hệ thống phát cảnh báo telemetry riêng.
10. **Chập chờn:** dao động quanh ngưỡng; đo số lần firing/resolved và điều chỉnh cửa sổ hoặc hysteresis.
11. **Lỗi receiver:** mô phỏng kênh gửi không khả dụng; xác nhận có retry, log lỗi và cảnh báo cho pipeline thông báo.

Ghi lại ít nhất: thời điểm điều kiện bắt đầu, thời điểm pending, firing, notification gửi thành công, điều kiện phục hồi và resolved. So sánh thời gian thực tế với mục tiêu phát hiện và phản hồi đã thống nhất.

## 11. Checklist rà soát một rule

- [ ] Biểu thức phản ánh triệu chứng hoặc rủi ro có ý nghĩa vận hành.
- [ ] Trạng thái Normal không bị nhầm với no-data hoặc scrape failure.
- [ ] `for` được chọn theo tốc độ ảnh hưởng và evaluation interval.
- [ ] Range window được phân biệt rõ với thời gian Pending.
- [ ] Có chính sách phục hồi ổn định; `keep_firing_for` chỉ dùng khi có lý do.
- [ ] Label ổn định và không chứa ID có cardinality cao.
- [ ] Firing được route tới đúng đội và có dashboard/runbook.
- [ ] Grouping, inhibition và silence không che alert độc lập.
- [ ] Resolved được gửi hoặc có cách khác để người trực biết trạng thái đã kết thúc.
- [ ] Đã kiểm thử missing data, flapping, receiver failure và toàn bộ vòng đời.

## 12. Bài tập thực hành

Chọn một rule cảnh báo cho API, hàng đợi hoặc hành trình người dùng. Hoàn thành các bước:

1. Mô tả điều kiện khiến rule chuyển từ Normal sang Pending.
2. Chọn `for` và giải thích vì sao khoảng thời gian đó phù hợp với mức ảnh hưởng.
3. Nêu điều kiện chuyển sang Firing và đội nhận notification.
4. Mô tả điều kiện phục hồi, có cần `keep_firing_for` hay không và vì sao.
5. Xác định thông tin cần có trong notification firing và resolved.
6. Mô phỏng một spike ngắn, một sự cố kéo dài, một lần mất telemetry và một lần receiver không gửi được thông báo.
7. Ghi lại timeline thực tế của các trạng thái và so sánh với mục tiêu phát hiện.

Tự đánh giá bằng câu hỏi: người trực có biết alert đang pending hay đã firing không? Có phân biệt được rule đã resolve với notification đã được gửi không? Có biết khi nào dữ liệu không đủ để kết luận không? Có xác minh được dịch vụ đã phục hồi thay vì chỉ thấy metric tạm giảm không?

## Mẫu rule và vòng đời tham khảo

Đoạn YAML dưới đây minh họa một alert rule và cách đặt ngữ cảnh cho người trực. Đây là mẫu tham khảo, không phải cấu hình hoàn chỉnh cho mọi phiên bản hoặc nền tảng.

```yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum(rate(http_requests_total{service="checkout", code=~"5.."}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m])) > 0.05
        for: 3m
        keep_firing_for: 2m
        labels:
          severity: page
          service: checkout
          team: commerce
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt 5%"
          description: "Xác minh ảnh hưởng giao dịch, trạng thái thanh toán và backlog."
          dashboard: "dashboard-checkout-slo"
          runbook: "runbook-checkout"
```

Với rule này, điều kiện phải đúng liên tục đủ thời gian `for` trước khi firing. Sau khi biểu thức hết đúng, alert được giữ firing thêm khoảng `keep_firing_for` nếu không tái vi phạm, rồi mới resolve. Hệ thống thông báo có thể gửi firing/resolved theo cấu hình riêng. Trong production, cần xử lý trường hợp mẫu số bằng không, thiếu metric, target biến mất và xác nhận phiên bản Prometheus hỗ trợ `keep_firing_for`.

Vòng đời cảnh báo được thiết kế tốt khi trạng thái phản ánh đúng điều kiện, notification tới đúng người đúng lúc và trạng thái resolved chỉ được coi là tín hiệu phục hồi cần xác minh. Khi người trực hiểu rõ Normal, Pending, Firing và Resolved, họ có thể phân biệt cảnh báo thoáng qua, sự cố đang diễn ra, lỗi của hệ thống quan sát và việc phục hồi thực sự.
