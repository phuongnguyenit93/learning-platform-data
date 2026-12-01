# Sử dụng tín hiệu kiểm tra liên tục qua toàn bộ đường cảnh báo

Một hệ thống cảnh báo có thể trông khỏe mạnh trong dashboard nhưng vẫn không đánh thức được người trực khi có sự cố. Prometheus có thể đánh giá rule, Alertmanager có thể nhận alert, nhưng webhook tới hệ thống paging có thể lỗi; integration có thể trả HTTP 200 nhưng không tạo được incident; hoặc notification được gửi tới kênh không có người theo dõi. Nếu chỉ kiểm tra từng process hoặc chỉ nhìn số alert đang firing, đội vận hành không biết toàn bộ đường truyền có hoạt động từ đầu đến cuối hay không.

Trong module DEVOPS_ALERTING_STRATEGY, tín hiệu kiểm tra liên tục (synthetic signal) giúp xác minh đường cảnh báo bằng một sự kiện thử nghiệm có kiểm soát. Tín hiệu đi qua nguồn telemetry, Prometheus scrape và rule evaluation, Alertmanager, routing, notification integration, hệ thống nhận và bước xác nhận cuối. Một bộ giám sát độc lập theo dõi xem tín hiệu có đến đúng hạn hay không, từ đó phát hiện cả trường hợp pipeline ngừng gửi hoàn toàn.

Bài học này trình bày cách thiết kế canary alert, heartbeat và dead man's switch; phân biệt kiểm tra từng chặng với kiểm tra end-to-end; đo độ trễ và tỷ lệ giao nhận; tránh tự giám sát theo vòng lặp; và vận hành kiểm thử liên tục mà không tạo page giả cho lịch trực production.

## 1. Đường cảnh báo gồm nhiều chặng độc lập

Một alert thường đi qua nhiều thành phần trước khi trở thành hành động của con người:

~~~text
Synthetic source / probe scheduler
            |
            v
Exporter hoặc metric endpoint
            |
            v
Prometheus scrape / remote ingestion
            |
            v
Rule evaluation và alert state
            |
            v
Alertmanager nhận alert
            |
            v
Route / grouping / inhibition / silence
            |
            v
Notification queue và integration
            |
            v
Webhook / paging / ticket / chat provider
            |
            v
Destination nhận và ghi nhận receipt
            |
            v
Independent watchdog xác minh heartbeat
~~~

Mỗi chặng có thể lỗi theo cách khác nhau:

- Probe scheduler không chạy hoặc không phát tín hiệu.
- Exporter không phản hồi, mất quyền hoặc trả metric cũ.
- Prometheus không scrape được, không ingest dữ liệu hoặc rule evaluation lỗi.
- Alertmanager không nhận alert, cluster không ổn định hoặc config chưa reload.
- Route chọn sai receiver, grouping trì hoãn notification, silence hoặc inhibition chặn alert ngoài dự kiến.
- Integration queue bị nghẽn, retry quá lâu hoặc provider rate limit.
- Webhook trả lỗi, token hết hạn hoặc endpoint đích không xử lý payload.
- Provider xác nhận request nhưng message không xuất hiện trong kênh hoặc incident không được tạo.
- Không có hệ thống độc lập phát hiện heartbeat đã bị mất.

Một health endpoint chỉ xác nhận một thành phần có thể trả lời HTTP. Nó không chứng minh toàn bộ đường cảnh báo hoạt động. Cần kết hợp health check từng chặng với synthetic transaction đi xuyên pipeline và một watchdog quan sát kết quả từ bên ngoài.

## 2. Phân biệt health check, canary alert và end-to-end probe

Các loại kiểm tra bổ sung cho nhau:

| Loại kiểm tra | Phạm vi | Điều chứng minh |
|---|---|---|
| Component health check | Một process/API/cluster | Thành phần đang phản hồi và đạt điều kiện health cơ bản |
| Telemetry heartbeat | Exporter hoặc nguồn metric tới Prometheus | Dữ liệu mới được tạo và thu thập |
| Rule canary | Prometheus rule engine | Rule được đánh giá và tạo alert theo điều kiện thử |
| Alertmanager canary | Prometheus tới Alertmanager | Alert được tiếp nhận và tồn tại trong alert state |
| Notification canary | Alertmanager tới integration | Notification được tạo và gửi qua connector |
| Destination receipt | Hệ thống nhận cuối | Endpoint đích đã nhận và xử lý sự kiện |
| End-to-end synthetic probe | Từ nguồn thử tới receipt cuối | Đường cảnh báo hoạt động trong phạm vi đã kiểm tra |

Không gọi một HTTP GET tới Alertmanager là end-to-end test. Nó chỉ kiểm tra API hoặc process. Không gọi một test webhook trực tiếp là kiểm tra toàn pipeline nếu nó bỏ qua Prometheus và Alertmanager.

Một thiết kế tốt có ít nhất ba lớp: component checks để khoanh vùng, synthetic alert để kiểm tra đường đi, và independent watchdog để phát hiện việc không còn nhận được tín hiệu.

## 3. Xác định điều gì cần được kiểm tra liên tục

Trước khi triển khai probe, hãy định nghĩa mục tiêu vận hành:

- Alert quan trọng có được tạo sau khi điều kiện thử xuất hiện không?
- Prometheus có scrape được nguồn probe và đánh giá rule đúng không?
- Alertmanager có nhận alert trong thời gian dự kiến không?
- Labels có đi qua pipeline đầy đủ để route đúng nhánh không?
- Notification có tới integration và destination không?
- Destination có tạo receipt, ticket hoặc test event không?
- Firing và resolved có được xử lý theo chính sách không?
- Khi một chặng ngừng hoạt động, watchdog có phát hiện trong giới hạn thời gian không?

Không nhất thiết mọi loại alert đều cần cùng một synthetic test. Hãy ưu tiên các tuyến page quan trọng, các integration có lịch trực và những failure domain mà nếu mất cảnh báo sẽ gây rủi ro lớn. Với kênh ticket hoặc digest, có thể chọn chu kỳ kiểm tra thưa hơn.

## 4. Thiết kế một synthetic signal có danh tính ổn định

Một synthetic alert cần dễ phân biệt với alert thật, có owner và có thể theo dõi qua nhiều chặng. Dùng một tập labels hữu hạn:

~~~yaml
labels:
  pipeline_probe: "true"
  probe_name: "prometheus-to-receiver"
  service: "alerting"
  team: "observability"
  environment: "production"
  severity: "info"
~~~

Các label này là ví dụ; cần khớp vocabulary và schema trong môi trường. Không đưa timestamp, UUID, request ID hoặc giá trị thay đổi mỗi lần chạy vào labels vì chúng làm fingerprint thay đổi liên tục và tạo cardinality lớn.

Mỗi lần chạy có thể có một correlation ID riêng, nhưng nên đặt ID đó trong annotation hoặc payload/log của probe, không dùng làm label định danh. Ví dụ:

~~~yaml
annotations:
  summary: "Synthetic alert pipeline heartbeat"
  probe_run_id: "run-20261201T120000Z"
  expected_destination: "observability-test-inbox"
~~~

Trong hệ thống thực, probe_run_id phải được sinh theo từng lần chạy và được giữ nhất quán từ scheduler tới receipt. Annotation động không làm thay đổi alert fingerprint như labels, nhưng cần xác nhận receiver/template có giữ trường này trong payload.

## 5. Chọn mô hình kiểm tra: heartbeat, pulse hay transaction

Có ba cách phát tín hiệu phổ biến:

**Heartbeat liên tục:** một alert chuyên dụng luôn firing và Alertmanager gửi lại theo repeat interval. Watchdog bên ngoài chờ notification định kỳ. Cách này đơn giản và phù hợp để phát hiện việc đường gửi dừng lại.

**Pulse có chu kỳ:** probe cập nhật metric hoặc trạng thái trong một khoảng ngắn, khiến alert chuyển firing rồi resolved. Cách này có thể kiểm tra cả hai trạng thái, nhưng phải tính đến scrape interval, evaluation interval, for, group_wait và group_interval để không bỏ lỡ pulse.

**Transaction theo từng lần chạy:** scheduler tạo một lần kiểm tra có correlation ID, theo dõi event tới receipt và đo latency. Đây là cách giàu bằng chứng nhất, nhưng cần receiver/observer có khả năng ghi receipt và đối chiếu run ID.

Có thể kết hợp heartbeat để kiểm tra sự sống liên tục và transaction định kỳ để kiểm tra payload, route, receiver và acknowledgement. Không nên tạo quá nhiều loại probe trùng lặp nếu chúng không kiểm tra thêm một failure mode cụ thể.

## 6. Dùng DeadMansSwitch để kiểm tra đường notification

Một alert kiểu dead man's switch thường luôn firing. Alertmanager gửi notification lặp theo repeat_interval; một hệ thống bên ngoài kỳ vọng nhận được heartbeat trong một khoảng thời gian xác định.

Ví dụ Prometheus rule:

~~~yaml
groups:
  - name: alert-pipeline-canary
    interval: 30s
    rules:
      - alert: AlertPipelineDeadMansSwitch
        expr: vector(1)
        labels:
          pipeline_probe: "true"
          probe_name: "alertmanager-delivery"
          service: "alerting"
          team: "observability"
          environment: "production"
          severity: "info"
        annotations:
          summary: "Synthetic heartbeat từ alert pipeline"
          description: "Alert này phải được gửi định kỳ tới receiver kiểm tra."
~~~

Biểu thức `vector(1)` tạo một alert luôn đúng khi rule được đánh giá. Cấu hình route có thể dùng receiver thử nghiệm với repeat_interval ngắn, ví dụ vài phút. Watchdog ghi lại thời điểm notification cuối cùng và phát hiện khi heartbeat quá hạn.

Cần hiểu giới hạn: một alert đang firing có thể còn được Alertmanager giữ trong một khoảng thời gian nếu Prometheus ngừng cập nhật. Vì vậy, watchdog phải đặt ngưỡng chờ lớn hơn chu kỳ gửi dự kiến và khoảng timeout/resolve của alert, nhưng đủ ngắn để phát hiện mất pipeline. Kiểm thử hành vi expiry thực tế với phiên bản và cấu hình đang dùng.

DeadMansSwitch không tự chứng minh metric ingestion hoặc từng rule nghiệp vụ đều đúng. Nó chủ yếu kiểm tra rule heartbeat, đường Alertmanager và notification destination. Cần có probe riêng cho scrape/telemetry và rule tests.

## 7. Theo dõi freshness của nguồn probe

Một probe source có thể phát metric chứa thời điểm thành công gần nhất:

~~~text
alert_pipeline_probe_last_success_timestamp_seconds{
  probe="metrics-source",
  environment="production"
} 1796126400
~~~

Prometheus có thể cảnh báo khi metric quá cũ:

~~~yaml
groups:
  - name: alert-pipeline-source-health
    rules:
      - alert: AlertPipelineProbeStale
        expr: |
          time() -
          alert_pipeline_probe_last_success_timestamp_seconds{
            probe="metrics-source"
          } > 180
        for: 1m
        labels:
          severity: warning
          team: observability
          service: alerting
        annotations:
          summary: "Nguồn synthetic probe không cập nhật"
          description: "Heartbeat của metrics-source đã cũ hơn 3 phút."
~~~

Metric và ngưỡng 180 giây chỉ là ví dụ. Chọn ngưỡng dựa trên chu kỳ probe, scrape interval, evaluation interval và độ trễ cho phép.

Nếu series biến mất hoàn toàn, biểu thức so sánh timestamp không trả kết quả. Có thể thêm rule riêng:

~~~yaml
- alert: AlertPipelineProbeMetricMissing
  expr: absent(alert_pipeline_probe_last_success_timestamp_seconds{probe="metrics-source"})
  for: 1m
  labels:
    severity: warning
    team: observability
    service: alerting
  annotations:
    summary: "Không tìm thấy metric synthetic probe"
~~~

Cần kiểm tra cách gắn labels tĩnh cho kết quả absent và bảo đảm rule này không tạo alert trùng với cảnh báo target scrape down. Một rule khác có thể theo dõi `up{job="alert-pipeline-probe"}` bằng 0; nếu target bị xóa khỏi service discovery, cần kiểm tra cả trường hợp series up biến mất.

## 8. Kiểm tra từ metric source tới rule evaluation

Để xác minh chặng đầu, nên theo dõi:

- Probe scheduler có chạy đúng lịch không.
- Exporter endpoint có phản hồi và cung cấp sample mới không.
- Prometheus scrape target có up không.
- Sample timestamp có mới hơn giới hạn cho phép không.
- Rule group có được load và evaluation có thành công không.
- Alert instance có xuất hiện trong trạng thái Pending/Firing như dự kiến không.

Các tín hiệu Prometheus thường dùng gồm target `up`, trạng thái rule group, evaluation failures và duration. Tên metric nội bộ có thể khác theo phiên bản; hãy xem endpoint `/metrics` và tài liệu đúng phiên bản thay vì hard-code một tên chưa xác minh.

Một probe metric có thể được scrape thành công nhưng không được dùng trong rule do selector sai hoặc label mapping thay đổi. Vì vậy, kiểm tra cả dữ liệu trong Prometheus và kết quả alert state. Nếu probe source được thu thập qua remote_write hoặc cloud integration, cần thêm xác minh ingest delay và dữ liệu đến backend đích.

## 9. Kiểm tra Prometheus tới Alertmanager

Chặng này cần xác nhận:

- Prometheus đang cấu hình đúng Alertmanager endpoint.
- Kết nối mạng, DNS và TLS hoạt động.
- Alert được gửi với labels và annotations dự kiến.
- Alertmanager nhận alert và hiển thị trong API/UI.
- External labels không làm thay đổi route identity ngoài ý muốn.
- Khi Prometheus restart hoặc Alertmanager failover, alert vẫn được gửi lại theo cơ chế hỗ trợ.

Không chỉ kiểm tra cấu hình endpoint. Hãy dùng canary alert có labels ổn định và xác nhận nó xuất hiện trong Alertmanager. Theo dõi log gửi alert, lỗi kết nối và số alert được nhận. Với HA, thực hiện thử nghiệm qua các replica và xác nhận receiver không nhận các incident trùng ngoài chính sách.

## 10. Kiểm tra route, grouping, inhibition và silence

Synthetic alert cần được thiết kế để kiểm tra đúng phần routing mong muốn. Các điểm cần xác nhận:

- Labels có khớp route cha và route con dự kiến không?
- Receiver cuối có đúng không?
- group_by có gom alert theo ý định không?
- group_wait và group_interval có làm trễ notification vượt ngưỡng không?
- Có inhibition rule nào vô tình chặn probe không?
- Có silence rộng nào đang khớp probe không?
- continue có làm alert đi tới nhiều receiver ngoài dự kiến không?

Một route riêng cho probe có thể gửi tới receiver kiểm thử:

~~~yaml
route:
  receiver: default
  routes:
    - matchers:
        - 'pipeline_probe="true"'
      receiver: alert-pipeline-probe
      group_by: ["alertname", "probe_name"]
      group_wait: 0s
      group_interval: 1m
      repeat_interval: 5m

receivers:
  - name: alert-pipeline-probe
    webhook_configs:
      - url: "https://probe-receiver.example/alertmanager"
        send_resolved: true
~~~

Endpoint là địa chỉ minh họa; môi trường thật phải dùng endpoint thử nghiệm và quản lý credential an toàn. Route probe cần được đặt ở vị trí có chủ đích trong cây route. Không để matcher probe rộng hơn mức cần thiết hoặc vô tình chặn alert thật.

Route riêng chứng minh đường notification tới receiver probe. Nó không tự chứng minh từng nhánh production team đang định tuyến đúng. Dùng `amtool config routes test` với labels đại diện cho từng service/team/environment để kiểm tra matcher production; dùng canary riêng cho từng receiver hoặc một bài diễn tập có kiểm soát để kiểm tra giao nhận thực tế.

## 11. Không để synthetic test tạo page giả cho người trực

Mục tiêu là kiểm tra đường cảnh báo mà không gây gián đoạn ngoài kế hoạch. Có thể chọn các mức thử:

| Mức | Cách làm | Điều được xác minh |
|---|---|---|
| Unit/route test | amtool và test fixture | Matcher, receiver selection và cấu trúc route |
| Receiver sandbox | Gửi qua integration tới test inbox | Kết nối, payload và xử lý phía nhận |
| Team canary | Một probe cho mỗi route/receiver tới test schedule hoặc test queue | Ánh xạ team và connector |
| Controlled production drill | Gửi test page tới lịch trực thật trong cửa sổ đã thông báo | Toàn bộ trải nghiệm on-call thực tế |

Không gắn severity page production cho probe chạy liên tục nếu nó sẽ đánh thức người trực. Dùng nhãn probe rõ ràng và receiver test có owner. Nếu cần kiểm tra paging thật, lên lịch diễn tập, thông báo cho đội liên quan, xác định người điều phối và tiêu chí dừng.

Cũng không được tạo một route probe quá riêng biệt rồi tuyên bố nó đã kiểm tra toàn bộ routing production. Cần ghi rõ phần nào dùng route test, phần nào dùng receiver sandbox và phần nào đã được xác minh trong diễn tập thực tế.

## 12. Xác minh receipt ở destination, không chỉ HTTP response

Một webhook trả HTTP 2xx có thể chỉ xác nhận request đã tới gateway. Nó không nhất thiết chứng minh message đã xuất hiện trong chat, ticket đã được tạo hoặc paging provider đã đánh thức đúng schedule.

Hãy phân biệt các mốc:

1. Alertmanager tạo notification.
2. Integration gửi request.
3. Endpoint nhận trả response.
4. Provider ghi nhận message/event.
5. Destination hiển thị message hoặc tạo incident.
6. Hệ thống nhận phát receipt hoặc acknowledgement có thể đối chiếu.

Nếu API đích trả message ID hoặc incident ID, lưu ID đó cùng probe_run_id. Nếu destination không có receipt API, có thể dùng bot/app test đọc lại inbox hoặc một observer kiểm tra event xuất hiện. Tránh coi log “HTTP 200” là bằng chứng cuối.

Một receiver probe có thể ghi nhận:

~~~json
{
  "probe_name": "alertmanager-delivery",
  "probe_run_id": "run-20261201T120000Z",
  "received_at": "2026-12-01T12:00:18Z",
  "destination": "observability-test-inbox",
  "provider_message_id": "msg-test-123",
  "status": "accepted"
}
~~~

Dữ liệu trên chỉ minh họa. Receipt thật nên ghi timestamp, correlation ID, destination, provider response và kết quả cuối. Không lưu access token, webhook secret hoặc nội dung người dùng không cần thiết.

## 13. Thiết kế independent watchdog và dead-man alert

Watchdog phải quan sát heartbeat từ một failure domain độc lập với pipeline đang kiểm tra. Nếu watchdog cũng phụ thuộc cùng Prometheus, Alertmanager, receiver và network path, nó có thể mất khả năng báo lỗi đúng lúc pipeline ngừng hoạt động.

Một kiến trúc có thể gồm:

- Alertmanager gửi heartbeat tới probe receiver.
- Probe receiver ghi nhận receipt và thời điểm cuối.
- Watchdog bên ngoài kiểm tra receipt có mới hơn giới hạn cho phép không.
- Khi quá hạn, watchdog gửi cảnh báo qua một kênh độc lập như cloud monitoring khác, status monitor, SMS/paging provider khác hoặc cơ chế escalation đã được phê duyệt.

Không gửi cảnh báo watchdog qua chính Alertmanager đang bị nghi ngờ. Nếu không có kênh hoàn toàn độc lập, ít nhất cần một đường báo lỗi khác về network, credential hoặc provider. Ghi rõ failure domain còn dùng chung để biết giới hạn của phép kiểm tra.

Watchdog cũng cần được giám sát. Một watchdog không cập nhật trạng thái có thể khiến dashboard hiển thị “không có lỗi” dù nó đã chết. Dùng heartbeat riêng cho watchdog hoặc monitor dịch vụ của nó từ một hệ thống khác.

## 14. Đo latency và delivery SLI

Một synthetic run nên có các timestamp:

- scheduled_at: lúc probe dự kiến chạy.
- emitted_at: lúc source tạo tín hiệu.
- scraped_at hoặc observed_at: lúc backend nhận sample.
- alert_fired_at: lúc rule chuyển Firing.
- notification_sent_at: lúc integration gửi notification.
- destination_received_at: lúc đích nhận.
- acknowledged_at: lúc receipt/ack được ghi nhận.

Có thể đo:

`pipeline_e2e_latency = acknowledged_at - scheduled_at`

`notification_latency = destination_received_at - alert_fired_at`

`source_lag = scraped_at - emitted_at`

Một delivery SLI có thể là tỷ lệ probe được destination xác nhận trong deadline:

`delivery_success_ratio = timely_acknowledged_probes / expected_probes`

Mẫu số phải lấy từ lịch probe dự kiến, không chỉ đếm số probe đã gửi. Nếu scheduler chết và không phát probe, mẫu số dựa trên observed probes cũng giảm về 0 và che mất lỗi. Watchdog hoặc scheduler độc lập cần biết số lần chạy đáng lẽ phải xảy ra.

Ví dụ mục tiêu minh họa: 99% synthetic alert được receipt trong vòng 60 giây trong cửa sổ 30 ngày. Mục tiêu thật cần dựa trên mức độ quan trọng của alert, độ trễ integration và yêu cầu phản ứng. Không áp một deadline chung cho page, ticket và digest.

## 15. Metric cho probe receiver và watchdog

Probe receiver có thể xuất metric đã chuẩn hóa:

~~~text
alert_pipeline_probe_expected_total{probe="full-path"}
alert_pipeline_probe_received_total{probe="full-path"}
alert_pipeline_probe_ack_total{probe="full-path",destination="test-inbox"}
alert_pipeline_probe_last_ack_timestamp_seconds{probe="full-path"}
alert_pipeline_probe_delivery_duration_seconds_bucket{probe="full-path",le="..."}
alert_pipeline_probe_failures_total{probe="full-path",stage="destination"}
~~~

Tên metric và labels là schema ví dụ do tổ chức tự định nghĩa. Giữ labels có cardinality hữu hạn như probe, stage, destination class và environment. Không dùng probe_run_id, message ID hoặc timestamp làm labels; giữ các giá trị đó trong log/trace/receipt.

Các metric Alertmanager về notification count, failures và latency cũng có thể bổ sung góc nhìn. Tên metric và label có thể thay đổi theo phiên bản; kiểm tra endpoint `/metrics` của bản đang chạy trước khi viết rule. Không suy ra destination receipt chỉ từ metric integration success.

## 16. Cảnh báo khi heartbeat bị mất hoặc delivery suy giảm

Có thể tạo alert cho watchdog khi receipt quá cũ:

~~~yaml
groups:
  - name: alert-pipeline-watchdog
    rules:
      - alert: AlertPipelineHeartbeatMissing
        expr: |
          time() -
          alert_pipeline_probe_last_ack_timestamp_seconds{
            probe="full-path"
          } > 600
        for: 1m
        labels:
          severity: page
          service: alerting
          team: observability
        annotations:
          summary: "Không nhận heartbeat từ alert pipeline"
          description: "Không có receipt end-to-end trong hơn 10 phút."
~~~

Ví dụ này giả định metric last_ack được lấy từ hệ thống quan sát độc lập và 600 giây phù hợp với cadence probe. Nếu series biến mất hoàn toàn, cần thêm absent check hoặc dùng watchdog state có expected schedule. Nếu rule này chạy trong cùng Alertmanager, nó vẫn có thể không phát được khi chính pipeline lỗi; hãy bảo đảm có đường cảnh báo ngoài băng.

Có thể theo dõi tỷ lệ lỗi integration:

~~~promql
sum by (integration) (
  rate(alertmanager_notifications_failed_total[5m])
)
~~~

Tên metric/label cần xác minh với phiên bản Alertmanager. Tỷ lệ lỗi nên được chuẩn hóa theo tổng notification và theo receiver; số lỗi tuyệt đối có thể tăng đơn giản vì lưu lượng tăng. Cần phân biệt lỗi retry tạm thời với delivery failure kéo dài.

## 17. Chọn cadence, timeout và retry cho probe

Probe quá thường xuyên tạo noise và chi phí; probe quá thưa làm tăng thời gian phát hiện. Chọn cadence theo mục tiêu phát hiện và độ trễ chấp nhận được.

| Loại tuyến | Cadence tham khảo | Watchdog deadline tham khảo |
|---|---:|---:|
| Page-critical route | 1–5 phút | 2–3 chu kỳ cộng timeout xử lý |
| Ticket integration | 5–15 phút | Theo SLA tạo ticket |
| Chat notification | 5–10 phút | Theo giới hạn provider |
| Digest/email | Theo lịch gửi | Theo thời điểm digest dự kiến |

Các con số chỉ là điểm bắt đầu. Cần tính tổng độ trễ gồm scheduler, scrape, evaluation, for, group_wait, group_interval, queue, retry và provider. Watchdog deadline phải lớn hơn jitter bình thường nhưng nhỏ hơn thời gian outage có thể chấp nhận.

Retry của probe nên có backoff và jitter để tránh tạo burst khi provider phục hồi. Không retry vô hạn một payload có lỗi vĩnh viễn; ghi nhận failure, phân loại lỗi và cho phép một lần probe mới theo cadence. Receiver nên hỗ trợ idempotency để retry không tạo nhiều incident test.

## 18. Kiểm tra firing, resolved và cập nhật group

Một đường cảnh báo không chỉ gửi firing. Nhiều hệ thống cần resolved để cập nhật incident hoặc đóng ticket. Synthetic test nên xác minh:

- Firing notification đến trong deadline.
- Alertmanager gửi resolved khi rule hết điều kiện và receiver được cấu hình send_resolved.
- Destination liên kết resolved với đúng test event.
- Notification update khi group có thành viên mới không làm mất alert member.
- Repeat notification không tạo incident mới nếu cùng một test heartbeat.
- Grouping và repeat_interval không khiến watchdog hiểu nhầm một lần gửi lặp là một probe run mới.

Nếu dùng alert luôn firing với repeat_interval, watchdog đo heartbeat notification, không đo chu kỳ rule firing/resolved. Nếu cần test cả hai trạng thái, dùng một pulse có thời gian đủ dài và xác nhận group_wait/evaluation không làm mất sự kiện. Tách rõ hai mục tiêu trong dashboard.

## 19. Kiểm thử các failure mode có kiểm soát

Một bài kiểm thử tốt xác nhận watchdog phát hiện lỗi và đội vận hành có thể khoanh vùng. Thực hiện ở staging hoặc receiver sandbox:

| Failure injection | Kết quả mong đợi |
|---|---|
| Dừng probe exporter | Scrape/heartbeat stale alert xuất hiện |
| Chặn scrape target | Prometheus phát hiện target down hoặc series missing |
| Làm rule test không còn match | Rule/expected canary không tạo alert; watchdog phát hiện thiếu receipt |
| Chặn Prometheus tới Alertmanager | Gửi alert thất bại và heartbeat cuối hết hạn |
| Tắt một Alertmanager replica | Replica còn lại tiếp tục xử lý theo kiến trúc HA |
| Làm route matcher sai | Route test fail hoặc probe tới fallback; receipt chỉ ra receiver sai |
| Tạo silence khớp probe | Test phát hiện suppression; review policy |
| Làm webhook receiver trả 5xx | Notification failures/retry tăng, watchdog thấy thiếu receipt |
| Giả lập provider rate limit | Backoff hoạt động, không tạo retry storm |
| Trả HTTP 2xx nhưng không tạo destination event | Destination receipt check thất bại |
| Dừng watchdog | Monitor độc lập phát hiện watchdog không heartbeat |
| Làm mất resolved notification | Test lifecycle phát hiện event không đóng đúng |

Không gây lỗi trên production chỉ để kiểm tra watchdog. Dùng staging có topology tương đương hoặc fault injection được duyệt, có thời gian bắt đầu/kết thúc và người chịu trách nhiệm. Sau mỗi test, xác nhận cấu hình, route và receiver trở lại trạng thái bình thường.

## 20. Bảo vệ synthetic route khỏi silence và inhibition sai

Probe có thể bị suppression bởi chính các cơ chế được dùng để giảm noise. Điều này có thể hữu ích nếu được chủ ý, nhưng nguy hiểm nếu heartbeat bị silence lâu dài.

Các nguyên tắc:

- Dùng label pipeline_probe có giá trị rõ và hữu hạn.
- Có route riêng và receiver test với owner.
- Review inhibition rules để probe không bị target matcher rộng chặn.
- Không tạo silence dài hạn khớp mọi alert của service alerting.
- Có kiểm tra tự động phát hiện silence đang khớp probe.
- Ghi nhận trạng thái suppressed trong observer nếu API cung cấp.
- Kiểm tra route test sau mọi thay đổi labels hoặc route tree.

Một canary alert bị silence vẫn có thể xuất hiện trong Alertmanager nhưng không tạo notification. Watchdog sẽ thấy receipt không đến. Đây là hành vi đúng nếu silence có chủ đích, nhưng cần có ngoại lệ/maintenance annotation để không tạo page giả trong lúc bảo trì pipeline. Ngoại lệ phải có owner, thời hạn và kênh báo thay thế.

## 21. Quản lý credential và dữ liệu của probe

Probe thường cần webhook URL, API token hoặc quyền tạo test event. Các credential này có thể tạo quyền gửi notification hoặc tạo incident, vì vậy phải được quản lý như secret production.

- Dùng credential riêng cho synthetic receiver.
- Cấp quyền tối thiểu: chỉ tạo test event hoặc ghi vào test destination.
- Lưu secret trong secret manager hoặc cơ chế bảo mật của nền tảng.
- Không đưa token, webhook URL bí mật hoặc chữ ký vào labels, annotations, logs hay dashboard.
- Luân chuyển credential và kiểm tra probe sau rotation.
- Giới hạn endpoint nhận probe bằng network policy, authentication và rate limit.
- Không đưa PII hoặc nội dung incident thật vào payload test.
- Ghi audit trail cho thay đổi receiver và quyền probe.

Nếu cần kiểm tra production integration thật, dùng credential và test mode được nhà cung cấp hỗ trợ nếu có. Không tái sử dụng credential cá nhân của người trực cho probe chạy liên tục.

## 22. Dashboard cho sức khỏe alert pipeline

Dashboard nên cho phép nhìn nhanh trạng thái từng chặng:

| Panel | Metric hoặc dữ liệu | Câu hỏi |
|---|---|---|
| Last successful probe | Timestamp receipt cuối | Đường cảnh báo có heartbeat mới không? |
| End-to-end latency | scheduled_at tới acknowledged_at | Notification đến trong deadline không? |
| Delivery success ratio | Timely ack / expected runs | Tỷ lệ probe thành công là bao nhiêu? |
| Stage latency | Source, scrape, evaluation, send, destination | Chặng nào đang chậm? |
| Notification failures | Failed/total theo integration | Provider hoặc connector nào lỗi? |
| Probe state | Firing, resolved, suppressed | Alert có đi qua đúng lifecycle không? |
| Route result | Receiver dự kiến và receiver thực tế | Alert có đi đúng nhánh không? |
| Watchdog health | Last watchdog heartbeat | Monitor độc lập có hoạt động không? |
| Silence/inhibition | Probe bị suppression | Có policy nào chặn canary không? |

Hiển thị timestamp theo UTC và cho phép xem giờ địa phương khi điều phối. Dùng annotations để đánh dấu maintenance, credential rotation, provider incident và release của alerting configuration. Mỗi panel cần ghi rõ nguồn metric, đơn vị, cửa sổ thời gian và giới hạn của phép đo.

## 23. Quy trình vận hành probe liên tục

Một quy trình thực tế:

1. Chọn các tuyến quan trọng cần kiểm tra và định nghĩa mục tiêu delivery.
2. Xác định source, cadence, labels ổn định và correlation ID.
3. Xây receiver/observer có khả năng ghi receipt cuối.
4. Cấu hình Prometheus rule hoặc synthetic transaction phù hợp.
5. Tạo route probe có owner, receiver test và suppression policy rõ.
6. Dùng amtool route tests cho các nhánh production cần xác minh.
7. Kết nối watchdog độc lập với pipeline chính.
8. Chạy test firing/resolved và đo latency trong staging.
9. Đặt expected interval, timeout, retry và escalation.
10. Triển khai theo giai đoạn, theo dõi receipt và lỗi.
11. Kiểm thử failure injection định kỳ.
12. Review probe khi đổi labels, route, receiver, credential hoặc provider.

Mỗi probe cần owner, runbook, lịch bảo trì và tiêu chí thành công. Nếu không có người xử lý khi probe fail, nó chỉ tạo thêm một dashboard mà không cải thiện độ tin cậy.

## 24. Những cách hiểu sai thường gặp

| Cách hiểu sai | Vì sao sai | Cách kiểm tra đúng |
|---|---|---|
| Process healthy nghĩa là alert pipeline khỏe | Không kiểm tra routing và destination | Synthetic end-to-end probe |
| HTTP 200 nghĩa là on-call đã nhận page | Gateway có thể chỉ nhận request | Destination receipt/acknowledgement |
| DeadMansSwitch chứng minh mọi rule đúng | Nó chỉ kiểm tra một alert path tổng quát | Rule tests và canary theo route |
| Probe route riêng chứng minh production routing đúng | Có thể bỏ qua route production | amtool route tests và controlled drill |
| Không có notification failure nghĩa là không mất alert | Có thể không có probe hoặc alert được gửi | Expected schedule và independent watchdog |
| Watchdog trong cùng Alertmanager đủ độc lập | Alertmanager lỗi có thể chặn cả watchdog | Kênh giám sát out-of-band |
| Mỗi probe run cần UUID label | Cardinality và fingerprint tăng | Đưa run ID vào annotation/log |
| Retry vô hạn sẽ bảo đảm giao nhận | Có thể tạo retry storm và duplicate | Bounded retry, backoff, idempotency |
| Silence probe là vô hại | Watchdog sẽ thấy thiếu receipt hoặc mất khả năng kiểm tra | Quản lý maintenance và alternate check |

## 25. Checklist review trước khi đưa probe vào vận hành

**Thiết kế và phạm vi**

- Probe có kiểm tra đúng chặng cần xác minh?
- Có phân biệt component check, route test và end-to-end transaction?
- Labels ổn định, cardinality thấp và có owner?
- Correlation ID được giữ xuyên pipeline mà không thành label?
- Có test firing/resolved nếu lifecycle yêu cầu?

**Giao nhận và watchdog**

- Receipt được xác minh ở destination cuối?
- Watchdog độc lập với đường cảnh báo đang kiểm tra?
- Watchdog có heartbeat riêng?
- Expected schedule không phụ thuộc số probe đã quan sát?
- Timeout tính cả scrape, evaluation, group wait, queue và provider latency?
- Có kênh báo thay thế nếu Alertmanager hoặc receiver chính lỗi?

**An toàn và vận hành**

- Probe chạy vào receiver test hoặc cửa sổ diễn tập được thông báo?
- Không vô tình đánh thức lịch trực production?
- Silence/inhibition không chặn probe ngoài ý muốn?
- Credential được quản lý an toàn và có thể rotate?
- Có owner, runbook và quy trình bảo trì?
- Failure injection được thực hiện trong môi trường phù hợp?
- Dashboard phân biệt notification send, provider receipt và human acknowledgement?

Tín hiệu kiểm tra liên tục biến đường cảnh báo thành một hệ thống có thể quan sát và đo lường. Khi synthetic alert đi qua các chặng đã xác định, receipt được xác minh ở destination, watchdog hoạt động độc lập và các failure mode được thử có kiểm soát, đội vận hành có thể phát hiện sớm việc mất khả năng cảnh báo. Điều quan trọng là ghi rõ probe chứng minh điều gì, phần nào chưa được kiểm tra và ai sẽ hành động khi heartbeat bị mất.
