# Tổ chức quy tắc cảnh báo và quy tắc ghi sẵn

Prometheus thu thập chuỗi thời gian và đánh giá biểu thức PromQL theo chu kỳ. Khi hệ thống có nhiều service, môi trường, vùng và loại workload, việc đặt toàn bộ cảnh báo vào một vài biểu thức rời rạc sẽ nhanh chóng trở nên khó bảo trì. Quy tắc cảnh báo (*alerting rules*) xác định điều kiện cần chú ý và tạo alert; quy tắc ghi sẵn (*recording rules*) tính trước những biểu thức thường dùng và lưu kết quả thành metric mới để dashboard, cảnh báo và phân tích có thể tái sử dụng.

Tổ chức rule tốt giúp giảm truy vấn lặp, thống nhất cách tính SLI, giữ ngưỡng cảnh báo dễ kiểm soát và định tuyến đúng đội trực. Trong phạm vi **DEVOPS_ALERTING_STRATEGY**, rule phải phản ánh sức khỏe dịch vụ, SLO và ảnh hưởng tới người dùng; Alertmanager tiếp nhận alert đã được Prometheus tạo ra để grouping, inhibition, routing và gửi thông báo.

Sau bài học, người học có thể:

- Phân biệt alerting rule và recording rule, chọn đúng loại cho từng nhu cầu.
- Tổ chức rule file và rule group theo service, SLO hoặc miền vận hành.
- Đặt tên metric và rule nhất quán, thiết kế labels và annotations phục vụ routing và triage.
- Viết PromQL có aggregation, rate window và điều kiện chống cảnh báo nhiễu.
- Tạo recording rule để tái sử dụng SLI và giảm chi phí truy vấn.
- Hiểu chu kỳ đánh giá, trạng thái pending/firing, dependency giữa các rule và hành vi khi thiếu dữ liệu.
- Kiểm tra rule bằng promtool trước khi triển khai và xác nhận đường truyền tới Alertmanager.

## 1. Alerting rule và recording rule giải quyết hai việc khác nhau

### Alerting rule

Alerting rule đánh giá một biểu thức PromQL. Khi biểu thức trả về một hoặc nhiều time series thỏa điều kiện, Prometheus tạo alert instance tương ứng với từng bộ nhãn. Alert có thể ở trạng thái pending trong khoảng thời gian cấu hình bằng trường for; khi điều kiện duy trì đủ lâu, alert chuyển sang firing và được gửi tới Alertmanager.

Alerting rule trả lời câu hỏi: **Điều kiện nào cần người hoặc hệ thống phản ứng?**

Ví dụ:

- Tỷ lệ request lỗi của checkout vượt ngưỡng trong nhiều phút.
- Burn rate của SLO cao trong cửa sổ ngắn và cửa sổ dài.
- Queue age vượt SLA xử lý.
- Pool connection có waiter kéo dài và timeout tăng.
- Target quan trọng mất scrape hoặc telemetry không còn cập nhật.

### Recording rule

Recording rule đánh giá biểu thức PromQL theo chu kỳ rồi lưu kết quả thành một time series mới có tên do người vận hành đặt. Kết quả có thể được dùng lại trong dashboard, alerting rule hoặc biểu thức khác.

Recording rule trả lời câu hỏi: **Phép tính nào nên được chuẩn hóa và tái sử dụng?**

Ví dụ:

- Tính request rate theo service.
- Tính error ratio theo service và region.
- Tính latency quantile từ histogram.
- Chuẩn hóa queue throughput hoặc connection utilization.
- Tính SLI hoặc burn rate dùng chung cho nhiều dashboard và alert.

### So sánh

| Tiêu chí | Alerting rule | Recording rule |
|---|---|---|
| Mục tiêu | Phát hiện điều kiện cần phản ứng | Lưu kết quả phép tính để tái sử dụng |
| Kết quả | Alert instance với labels và annotations | Time series mới có tên metric |
| Trường quan trọng | expr, for, labels, annotations | record, expr, labels tùy chọn |
| Nơi sử dụng | Prometheus tạo alert, gửi tới Alertmanager | Dashboard, alert rule, truy vấn phân tích |
| Ví dụ | Error ratio kéo dài vượt ngưỡng | Error ratio theo service mỗi 5 phút |

Không cần tạo recording rule cho mọi biểu thức. Một phép tính đơn giản, chỉ dùng một lần và không tốn tài nguyên có thể giữ trực tiếp trong alert rule. Hãy tạo recording rule khi biểu thức được dùng nhiều nơi, tốn kém, cần chuẩn hóa hoặc cần một định nghĩa SLI thống nhất.

## 2. Tổ chức rule file và rule group

Prometheus nạp rule từ các file được khai báo trong cấu hình chính qua trường rule_files. Mỗi file chứa một hoặc nhiều group. Một group có tên, chu kỳ đánh giá tùy chọn và danh sách rule.

Ví dụ cấu hình nạp rule:

~~~yaml
rule_files:
  - /etc/prometheus/rules/service-sli.yml
  - /etc/prometheus/rules/database.yml
  - /etc/prometheus/rules/infrastructure.yml
~~~

Một cách chia file thường gặp:

| File | Nội dung |
|---|---|
| service-sli.yml | SLI, error ratio, latency và SLO burn rate theo service |
| database.yml | Connection pool, lock wait, query latency và replication |
| background-jobs.yml | Queue age, throughput, job failure và SLA xử lý |
| infrastructure.yml | CPU, memory, disk, network và node availability |
| telemetry.yml | Scrape failure, exporter down và mất dữ liệu quan sát |

Chia file theo miền vận hành giúp tìm rule nhanh, phân quyền review và giảm xung đột khi nhiều đội cùng thay đổi. Tránh chia quá nhỏ đến mức một thay đổi SLI phải sửa nhiều file không liên quan.

### Rule group

Group gom các rule có quan hệ về miền nghiệp vụ hoặc chu kỳ đánh giá. Ví dụ một group có thể chứa recording rule tính request rate và error ratio, sau đó là alert rule sử dụng kết quả đó.

~~~yaml
groups:
  - name: checkout-sli
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (service) (rate(http_requests_total[5m]))

      - record: service:http_errors:rate5m
        expr: sum by (service) (rate(http_requests_total{status=~"5.."}[5m]))

      - record: service:http_error_ratio:rate5m
        expr: |
          service:http_errors:rate5m
          /
          service:http_requests:rate5m

      - alert: CheckoutHighErrorRatioFromGroupExample
        expr: |
          service:http_error_ratio:rate5m{service="checkout"} > 0.05
        for: 5m
        labels:
          severity: page
          team: payments
        annotations:
          summary: "Tỷ lệ lỗi HTTP của checkout tăng cao"
          description: "Kiểm tra dashboard checkout và dependency liên quan."
~~~

Các rule trong cùng group được đánh giá theo thứ tự khai báo trong group. Khi một alert rule sử dụng recording rule vừa tính, đặt recording rule trước alert rule trong cùng group hoặc tổ chức dependency một cách rõ ràng. Không tạo chuỗi phụ thuộc vòng giữa các recording rule. Nếu các phép tính có chu kỳ hoặc yêu cầu dữ liệu khác nhau, cân nhắc tách group và xác nhận độ trễ dữ liệu trước khi sử dụng.

### Chọn interval

Trường interval của group quy định chu kỳ đánh giá. Interval ngắn làm alert phản ứng nhanh hơn nhưng tăng số lần truy vấn và tải lên Prometheus. Interval dài giảm chi phí nhưng có thể làm phát hiện chậm.

Hãy chọn interval dựa trên:

- Mức độ khẩn cấp và thời gian phản ứng cần thiết.
- Độ phân giải và tần suất scrape của metric nguồn.
- Chi phí biểu thức PromQL và số lượng series.
- Độ dài cửa sổ rate hoặc histogram.
- Mức độ trễ mà SLO/SLA có thể chấp nhận.

Nếu scrape mỗi 30 giây, đặt rule chạy mỗi 1 giây không tạo thêm dữ liệu hữu ích và có thể chỉ làm tăng tải. Ngược lại, một cảnh báo phát hiện lỗi diện rộng có thể cần chu kỳ đánh giá ngắn hơn so với rule báo cáo xu hướng dài hạn. Không dùng interval thay cho for: interval điều khiển lúc đánh giá; for yêu cầu điều kiện tồn tại liên tục bao lâu trước khi firing.

## 3. Quy ước đặt tên metric và rule

Tên nhất quán giúp người đọc hiểu loại dữ liệu, phạm vi aggregation và cửa sổ thời gian.

### Recording rule

Quy ước phổ biến:

~~~text
level:metric:operations
~~~

Ví dụ:

- service:http_requests:rate5m
- service:http_errors:rate5m
- service:http_error_ratio:rate5m
- service:http_request_duration_seconds:p95
- job:completed:rate15m
- database:connection_utilization:ratio

Tên nên mô tả metric đầu ra, không mô tả chi tiết implementation không ổn định. Hậu tố cửa sổ như rate5m giúp người đọc nhận ra phép tính dựa trên khoảng thời gian nào.

### Alerting rule

Tên alert nên mô tả điều kiện hoặc tác động:

- ServiceHighErrorRatio
- ServiceHighLatency
- ServiceSLOBurnRateHigh
- DatabaseConnectionPoolSaturated
- BackgroundJobAgeTooHigh
- PrometheusTargetMissing

Tránh tên quá chung như HighMetric hoặc Alert1. Tên alert thường được dùng trong dashboard, notification, silence và báo cáo incident nên cần ổn định.

### Nhất quán đơn vị và loại metric

- Counter là giá trị tăng đơn điệu; thường dùng rate hoặc increase để tính tốc độ hoặc số lượng tăng trong cửa sổ.
- Gauge có thể tăng hoặc giảm; không áp dụng rate một cách máy móc.
- Histogram cần dùng bucket và hàm histogram_quantile cho quantile ước lượng.
- Duration nên dùng đơn vị giây; byte nên dùng byte; ratio nên là giá trị từ 0 tới 1.
- Tên recording rule phải thể hiện phép tính và cửa sổ nếu điều đó ảnh hưởng cách diễn giải.

## 4. Viết PromQL cho recording rule có thể tái sử dụng

### Dùng rate trước khi aggregate counter

Counter thường reset khi process khởi động lại. Với counter request, hãy tính rate theo từng series trước rồi mới tổng hợp:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Không nên cộng counter của nhiều instance trước rồi mới áp dụng rate nếu việc reset riêng lẻ có thể bị che khuất. Thứ tự rate rồi aggregate giúp Prometheus xử lý reset của từng series.

### Tính request rate và error ratio

Giả sử metric http_requests_total có label service và status:

~~~yaml
- record: service:http_requests:rate5m
  expr: |
    sum by (service) (
      rate(http_requests_total[5m])
    )

- record: service:http_errors:rate5m
  expr: |
    sum by (service) (
      rate(http_requests_total{status=~"5.."}[5m])
    )

- record: service:http_error_ratio:rate5m
  expr: |
    service:http_errors:rate5m
    /
    service:http_requests:rate5m
~~~

Phép chia ghép hai vector theo bộ label còn lại; ở đây cả hai đều chỉ giữ label service. Nếu một bên có thêm region hoặc job, cần quyết định có giữ label đó hay không và dùng vector matching phù hợp. Không xóa label tùy tiện vì có thể ghép nhầm các series.

Tỷ lệ lỗi không có mẫu số hoặc mẫu số bằng 0 sẽ không tạo ra một giá trị ratio hợp lệ. Dashboard và alert cần xử lý tình trạng không có traffic riêng, không diễn giải no data thành error ratio bằng 0.

### Tính latency quantile từ histogram

Với histogram có metric bucket kết thúc bằng le:

~~~yaml
- record: service:http_request_duration_seconds:p95
  expr: |
    histogram_quantile(
      0.95,
      sum by (service, le) (
        rate(http_request_duration_seconds_bucket[5m])
      )
    )
~~~

Giữ label le trong phép tổng hợp trước histogram_quantile. Nếu bỏ le quá sớm, histogram không còn bucket để tính quantile. Quantile từ histogram là ước lượng theo bucket, chất lượng phụ thuộc cách thiết kế bucket.

### Chọn cửa sổ rate

Cửa sổ quá ngắn có thể nhạy với nhiễu và ít sample; cửa sổ quá dài làm chậm phản ứng và làm mượt mất spike. Cửa sổ phải tương thích với scrape interval, lưu lượng và thời gian phản ứng mong muốn. Thường nên có cửa sổ đủ nhiều sample để rate ổn định; kiểm thử trên dữ liệu thực tế trước khi chọn.

### Kiểm soát cardinality

Mỗi tổ hợp label tạo ra một time series. Nếu đưa user_id, request_id, session_id hoặc URL có path động vào label, số series có thể tăng rất nhanh và làm Prometheus tốn RAM, CPU, disk và thời gian query.

Recording rule không tự giảm cardinality nếu vẫn giữ tất cả label đầu vào. Hãy aggregation về các chiều thực sự cần cho alert và dashboard, chẳng hạn service, region, environment hoặc workload. Chi tiết request nên tra cứu qua logs/traces có hệ thống kiểm soát riêng.

## 5. Thiết kế alerting rule có thể hành động

Một alert tốt cần trả lời: điều gì xảy ra, ở đâu, ảnh hưởng gì, khi nào cần phản ứng và người trực nên bắt đầu từ đâu.

### Các trường chính

- expr: biểu thức PromQL xác định điều kiện firing.
- for: khoảng thời gian điều kiện phải duy trì trước khi alert chuyển từ pending sang firing.
- keep_firing_for: tùy phiên bản Prometheus, có thể giữ alert firing thêm một khoảng sau khi điều kiện không còn đúng để tránh chập chờn; xác nhận hỗ trợ trước khi dùng.
- labels: metadata ổn định như severity, team, service, environment và region để routing/grouping.
- annotations: mô tả động như summary, description, runbook_url và dashboard_url.

Không đưa nội dung thay đổi liên tục vào labels. Thay đổi label có thể tạo alert instance mới và làm deduplication kém hiệu quả. Giá trị đo như $value hoặc mô tả chi tiết nên đặt trong annotations.

### Pending và firing

Khi expr bắt đầu trả về series thỏa điều kiện, alert instance ở pending nếu có cấu hình for. Nếu điều kiện duy trì đủ thời gian, alert chuyển sang firing. Nếu điều kiện biến mất trước khi đủ for, alert có thể trở về inactive mà không phát page.

for giúp lọc spike ngắn nhưng cũng làm tăng độ trễ phát hiện. Không đặt for dài chỉ để giảm số alert nếu sự cố cần phản ứng ngay. Hãy hiệu chỉnh bằng dữ liệu thực tế và xác định mức độ trễ có thể chấp nhận.

### Ví dụ alert theo error ratio và traffic floor

~~~yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            service:http_error_ratio:rate5m{service="checkout"} > 0.05
          )
          and on (service)
          (
            service:http_requests:rate5m{service="checkout"} > 1
          )
        for: 3m
        labels:
          severity: page
          team: payments
          service: checkout
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt ngưỡng"
          description: "Error ratio hiện tại là {{ $value | humanizePercentage }}. Kiểm tra dashboard và dependency."
          runbook_url: "https://runbooks.example/checkout-errors"
~~~

Ngưỡng 5%, traffic floor 1 request/giây và for 3 phút chỉ là giá trị minh họa. Chúng phải được thay bằng mục tiêu SLO, baseline, traffic profile và mức độ quan trọng của checkout. Traffic floor giúp tránh page vì một vài request lỗi khi lưu lượng rất thấp; tuy nhiên không được dùng nó để bỏ qua một giao dịch quan trọng hoặc một SLO theo event.

### Cảnh báo theo SLO burn rate

Nếu SLO availability là 99,9%, error budget fraction là 0,001. Burn rate được tính bằng error ratio chia cho error budget fraction:

~~~yaml
- record: service:slo_error_budget_burn:rate5m
  expr: |
    service:http_error_ratio:rate5m / 0.001
~~~

Trong thực tế, mỗi service có thể có SLO khác nhau. Không nên hardcode 0,001 dùng chung nếu mục tiêu khác nhau; hãy quản lý ngưỡng theo service hoặc tạo metric SLO target có cách ghép rõ ràng. Có thể dùng cảnh báo nhiều cửa sổ để xác nhận burn rate cao ở cả cửa sổ ngắn và dài.

### Labels và annotations

Labels dùng cho định danh, grouping và routing. Chỉ giữ các nhãn ổn định, có ý nghĩa vận hành:

- severity: page, ticket hoặc warning theo chính sách nội bộ.
- team: đội sở hữu alert.
- service: service bị ảnh hưởng.
- environment: production, staging hoặc môi trường khác.
- region/cluster: failure domain cần xác định.

Annotations cung cấp ngữ cảnh cho con người:

- summary: một câu mô tả sự kiện.
- description: mức đo, phạm vi hoặc hướng kiểm tra.
- runbook_url: hướng dẫn thao tác.
- dashboard_url: nơi xem dữ liệu chi tiết.

Ví dụ:

~~~yaml
labels:
  severity: page
  team: payments
  service: checkout
  environment: production
annotations:
  summary: "Checkout có tỷ lệ lỗi cao"
  description: "Kiểm tra error ratio, request rate và payment dependency."
  runbook_url: "https://runbooks.example/checkout-errors"
  dashboard_url: "https://monitoring.example/d/checkout"
~~~

## 6. Phụ thuộc giữa recording rules và alerting rules

Một kiến trúc rule có thể gồm ba lớp:

1. Rule nguồn chuẩn hóa metric theo service hoặc workload.
2. Rule SLI/SLO tổng hợp tỷ lệ lỗi, latency, throughput hoặc burn rate.
3. Alert rule dùng SLI/SLO để quyết định khi nào cần phản ứng.

Ví dụ:

~~~text
http_requests_total
        |
        v
service:http_requests:rate5m
service:http_errors:rate5m
        |
        v
service:http_error_ratio:rate5m
        |
        v
CheckoutHighErrorRatio
        |
        v
Alertmanager routing
        |
        v
Payments on-call
~~~

Lợi ích của mô hình này là một định nghĩa error ratio có thể dùng cho dashboard, alert và báo cáo. Khi thay đổi cách tính SLI, đội ngũ có thể review một recording rule chung thay vì sửa nhiều biểu thức rời rạc.

### Tránh dependency khó hiểu

- Đặt recording rule trước alert rule nếu cùng group và có phụ thuộc trong cùng chu kỳ.
- Tránh chuỗi recording rule quá sâu khiến người đọc khó truy nguyên metric đầu vào.
- Ghi rõ cửa sổ thời gian trong tên và tài liệu rule.
- Không để một alert phụ thuộc vào recording metric có thể mất do label mismatch hoặc scrape gap mà không có cảnh báo telemetry riêng.
- Kiểm tra kết quả khi series đầu vào biến mất, counter reset hoặc service không có traffic.

### Rule group và query_offset

Trong môi trường ingest metric có độ trễ, Prometheus hỗ trợ query_offset ở cấp group trong các phiên bản phù hợp. Nó làm rule đánh giá dữ liệu lùi về một khoảng thời gian để tránh đọc sample chưa đến. Chỉ sử dụng khi hiểu rõ độ trễ ingest và chấp nhận tăng độ trễ phát hiện; xác nhận phiên bản Prometheus hỗ trợ trường này trước khi cấu hình.

## 7. Kết nối Prometheus với Alertmanager

Prometheus đánh giá alerting rules và gửi alert tới Alertmanager. Alertmanager đảm nhận grouping, deduplication, inhibition, routing, silence và gửi notification. Phân tách hai vai trò giúp rule tập trung mô tả điều kiện kỹ thuật còn Alertmanager tập trung tổ chức thông báo.

### Khai báo Alertmanager

Ví dụ cấu hình Prometheus:

~~~yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager:9093
~~~

Tên host và port phải khớp môi trường triển khai. Kiểm tra network, TLS/authentication nếu có, và trạng thái endpoint trước khi kết luận rule không hoạt động.

### Route theo labels

Alertmanager có thể định tuyến dựa trên labels do alerting rule gắn vào:

~~~yaml
route:
  receiver: default-notifications
  group_by: [alertname, service, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: oncall-pager
    - matchers:
        - severity="ticket"
      receiver: team-ticket
~~~

Đây là cấu hình minh họa. Thứ tự route, continue, receiver và matcher cần được thiết kế theo cấu trúc thực tế. Nếu alert thiếu label severity hoặc team, route có thể rơi vào receiver mặc định. Cần có kiểm thử cho trường hợp label thiếu hoặc sai.

### Grouping và inhibition

Grouping gom các alert có chung khóa nhóm để gửi một notification. Inhibition có thể giảm alert triệu chứng khi alert nguyên nhân cấp cao hơn đang firing. Cần giữ các alert trực tiếp phản ánh user impact hoặc data integrity nếu chúng vẫn cần thiết để đánh giá incident.

Ví dụ inhibition:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="DatabaseUnavailable"
      - severity="page"
    target_matchers:
      - category="database-dependent"
      - severity="warning"
    equal: [cluster, database]
~~~

Chỉ dùng khi source và target có nhãn cluster/database đáng tin cậy. Nếu equality labels thiếu hoặc không khớp, inhibition có thể không hoạt động như mong đợi. Hãy kiểm tra alert bị ức chế trong giao diện Alertmanager và kiểm thử khi source resolve.

## 8. Kiểm thử rule trước khi triển khai

Rule file là cấu hình vận hành production. Một biểu thức sai có thể gây page giả, bỏ sót sự cố hoặc tạo tải query lớn. Hãy kiểm tra cú pháp và logic trước khi reload.

### Kiểm tra cú pháp

Chạy:

~~~bash
promtool check rules /etc/prometheus/rules/service-sli.yml
promtool check config /etc/prometheus/prometheus.yml
~~~

Kiểm tra cú pháp chỉ xác nhận file có thể được parse; nó không chứng minh biểu thức phản ánh đúng SLO hoặc có hành vi mong muốn khi thiếu dữ liệu.

### Kiểm thử bằng promtool test rules

Prometheus hỗ trợ rule unit test bằng promtool. Một test file có thể khai báo rule file, evaluation interval, input series và kết quả alert mong đợi.

Ví dụ rút gọn:

~~~yaml
rule_files:
  - service-alerts.yml

evaluation_interval: 30s

tests:
  - interval: 1m
    input_series:
      - series: 'http_requests_total{service="checkout",status="200"}'
        values: '0+60x10'
      - series: 'http_requests_total{service="checkout",status="500"}'
        values: '0+10x10'

    alert_rule_test:
      - eval_time: 6m
        alertname: CheckoutHighErrorRatio
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: page
              team: payments
~~~

Ví dụ test này giả định service-alerts.yml chứa cả recording rule tạo error ratio và alert rule CheckoutHighErrorRatio ở phần trước. Dữ liệu đầu vào, tên rule và nhãn phải khớp file rule thật. Khi dùng for, chọn eval_time đủ lâu để alert chuyển sang firing. Nếu muốn kiểm tra annotations, bổ sung toàn bộ giá trị mong đợi theo kết quả template thực tế; nếu test alert có thêm labels mặc định hoặc external labels, kết quả mong đợi cũng phải phản ánh chúng.

Chạy:

~~~bash
promtool test rules /etc/prometheus/tests/service-alerts-test.yml
~~~

Nên kiểm thử cả recording rule và alerting rule: xác nhận giá trị output, label set, trường hợp counter reset, traffic thấp, không có series và dữ liệu bị trễ.

### Kiểm thử hành vi, không chỉ cú pháp

Các tình huống nên có:

- Error ratio tăng đủ lâu thì alert firing; spike ngắn không tạo page nếu policy yêu cầu for.
- Traffic thấp không tạo page giả do mẫu quá nhỏ.
- Counter reset không tạo rate âm hoặc spike giả.
- Service không có request được phân biệt với service có request và không lỗi.
- Series mất scrape kích hoạt cảnh báo telemetry riêng.
- Label service/team/region đưa alert tới đúng route.
- Grouping gom alert trùng lặp và inhibition không che user impact.
- Alert resolve khi dữ liệu phục hồi, nhưng không resolve chỉ vì metric biến mất.

## 9. Triển khai và vận hành rule an toàn

### Quy trình thay đổi

1. Tạo hoặc sửa rule file trong repository có version control.
2. Review PromQL, labels, annotations, SLO và ownership.
3. Chạy promtool check rules và check config.
4. Chạy unit test bằng promtool test rules.
5. Kiểm tra hiệu năng truy vấn và cardinality trên dữ liệu đại diện.
6. Triển khai vào staging hoặc môi trường thử nghiệm nếu có.
7. Reload Prometheus theo quy trình triển khai.
8. Xác nhận rule được load, trạng thái pending/firing đúng và Alertmanager nhận alert.
9. Theo dõi query duration, evaluation failures và notification delivery.
10. Có phương án rollback về phiên bản rule trước nếu alert gây nhiễu hoặc bỏ sót.

### Reload và kiểm tra trạng thái

Prometheus có thể reload cấu hình và rule theo cơ chế triển khai đã bật, ví dụ gửi tín hiệu reload hoặc dùng endpoint reload nếu được cấu hình cho phép. Không mặc định endpoint reload luôn bật. Sau reload, kiểm tra log, trang rules, trạng thái rule evaluation và alert đang active.

Nếu file rule không được nạp, cần xem lỗi parse, đường dẫn rule_files, quyền đọc file và log Prometheus. Không coi một lần deploy thành công là bằng chứng alert đã được gửi tới đúng đội.

### Theo dõi chính hệ thống rule

Nên giám sát:

- Số rule evaluation failures.
- Thời gian đánh giá group và thời gian query.
- Rule group bị trễ hoặc không hoàn tất đúng interval.
- Số alert pending/firing theo service và severity.
- Alert gửi tới Alertmanager và notification delivery failures.
- Số series và cardinality của recording metric.
- Thời gian từ alert firing tới notification và acknowledgement.

Rule quá nặng có thể làm Prometheus đánh giá chậm, khiến cảnh báo quan trọng tới trễ. Recording rule giảm chi phí lặp lại nhưng cũng tạo thêm series lưu trữ; cần cân bằng giữa chi phí tính toán và chi phí lưu trữ.

## 10. Lỗi thường gặp khi tổ chức rule

- **Nhầm recording rule với alerting rule:** recording rule chỉ lưu kết quả metric, không tự gửi thông báo.
- **Đặt mọi rule trong một group:** làm khó review, khó chọn interval và khó tìm dependency.
- **Tạo quá nhiều group nhỏ:** làm cấu hình phân mảnh và khó theo dõi quan hệ giữa rule.
- **Aggregate sai thứ tự:** áp dụng rate sau khi cộng counter có thể che khuất reset của từng series.
- **Mất label cần thiết:** hai vector không ghép đúng hoặc alert không định tuyến được.
- **Giữ cardinality quá cao:** recording rule mang theo request_id/user_id làm số series tăng mạnh.
- **Cửa sổ rate quá ngắn:** tạo dao động và cảnh báo chập chờn.
- **for quá dài:** làm chậm page trong sự cố nghiêm trọng.
- **for quá ngắn:** page vì spike nhất thời hoặc scrape noise.
- **Không xử lý no data:** service mất telemetry có thể bị hiểu nhầm là không có lỗi.
- **Không kiểm thử route:** rule firing nhưng notification tới sai đội hoặc receiver mặc định.
- **Sửa rule trực tiếp trên máy chủ:** khó truy vết, review và rollback.
- **Không kiểm tra chi phí query:** một rule chạy thường xuyên có thể làm Prometheus quá tải.

## 11. Checklist cho người viết và người review rule

### Recording rule

- [ ] Tên metric theo quy ước và thể hiện cửa sổ/aggregation cần thiết.
- [ ] Counter được xử lý bằng rate hoặc increase trước khi aggregate.
- [ ] Label giữ lại đúng chiều phân tích và không tạo cardinality cao.
- [ ] Đơn vị và kiểu metric được ghi rõ.
- [ ] Biểu thức xử lý trường hợp không có series hoặc mẫu số bằng 0.
- [ ] Có dashboard hoặc alert sử dụng kết quả khi rule được tạo để tái sử dụng.

### Alerting rule

- [ ] expr phản ánh SLI/SLO hoặc điều kiện vận hành có ý nghĩa.
- [ ] Ngưỡng dựa trên baseline, SLO và mức độ ảnh hưởng.
- [ ] for phù hợp với urgency và nhiễu của tín hiệu.
- [ ] Labels có severity, team, service và failure domain cần thiết.
- [ ] Annotations có summary, impact, dashboard và runbook.
- [ ] Có kiểm tra no data hoặc telemetry missing nếu metric thiết yếu.
- [ ] Không page chỉ vì một chỉ số hạ tầng chưa có tác động.

### Kiểm thử và triển khai

- [ ] promtool check rules thành công.
- [ ] promtool check config thành công.
- [ ] promtool test rules bao gồm firing, non-firing và dữ liệu biên.
- [ ] Đã kiểm tra label matching và Alertmanager routing.
- [ ] Đã xác nhận grouping/inhibition không che cảnh báo quan trọng.
- [ ] Đã xác nhận reload, trạng thái rule và notification delivery.
- [ ] Có owner, version control và phương án rollback.

## 12. Tự kiểm tra

**Tình huống A:** cùng một phép tính error ratio được dùng trong ba dashboard và bốn alert. Nên đặt phép tính ở đâu?

Trả lời mong đợi: cân nhắc tạo recording rule để chuẩn hóa và tái sử dụng, kiểm tra chi phí query và label set. Alerting rule vẫn quyết định ngưỡng và thời gian duy trì.

**Tình huống B:** một counter request được tổng hợp từ nhiều replica. Có nên sum counter trước rồi mới rate không?

Trả lời mong đợi: tính rate trên từng series trước, sau đó aggregate để xử lý counter reset riêng lẻ chính xác hơn.

**Tình huống C:** alert không firing vì recording metric không có series khi service không có traffic. Có thể xem service là khỏe mạnh không?

Trả lời mong đợi: không thể kết luận chỉ từ việc thiếu series. Cần phân biệt service không có traffic hợp lệ với telemetry bị mất, và có synthetic check hoặc alert missing-data phù hợp.

**Tình huống D:** promtool check rules thành công nhưng page tới nhầm đội. Cần kiểm tra lớp nào?

Trả lời mong đợi: kiểm tra labels do alerting rule tạo ra, route matcher, thứ tự route và receiver trong Alertmanager. Kiểm thử cú pháp không xác nhận routing đúng.

## Kết luận

Alerting rules quyết định khi nào một điều kiện cần phản ứng; recording rules chuẩn hóa các phép tính để dashboard và alert có thể dùng chung. Tổ chức rule theo miền vận hành, đặt tên metric nhất quán, kiểm soát labels/cardinality, chọn interval và for theo mục tiêu phản ứng, rồi kiểm thử cả PromQL lẫn Alertmanager routing. Một rule chỉ có giá trị khi dữ liệu đầu vào đáng tin cậy, điều kiện phản ánh tác động thực tế và thông báo tới đúng đội với runbook có thể hành động.
