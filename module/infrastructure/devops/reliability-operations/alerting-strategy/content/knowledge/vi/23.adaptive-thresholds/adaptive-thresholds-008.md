# Giải thích lý do kích hoạt để người trực kiểm chứng

Trong **DEVOPS_ALERTING_STRATEGY**, một cảnh báo chỉ hữu ích khi người trực hiểu được vì sao nó kích hoạt và có thể kiểm chứng nhận định đó bằng dữ liệu. Một notification chỉ ghi “latency cao” hoặc “anomaly score vượt ngưỡng” buộc người nhận phải tự tìm metric, tự đoán cửa sổ đánh giá và tự xác định điều kiện nào đã đúng. Điều này làm chậm phản ứng, tăng khả năng hiểu sai và khiến các ca trực xử lý cùng một loại cảnh báo theo những cách khác nhau.

Một alert explanation tốt cần trả lời rõ: **tín hiệu nào kích hoạt, giá trị quan sát là bao nhiêu, so với ngưỡng hoặc baseline nào, trong phạm vi và khoảng thời gian nào, điều gì đã được xác minh, điều gì vẫn chưa biết, và người trực cần kiểm tra gì tiếp theo**. Mục tiêu là giúp người nhận tái tạo được lý do kích hoạt mà không phải suy đoán nguyên nhân gốc từ một metric đơn lẻ.

## 1. Phân biệt điều kiện kích hoạt, bằng chứng và nguyên nhân

Một alert thường có ba lớp thông tin khác nhau:

1. **Điều kiện kích hoạt (trigger condition):** biểu thức hoặc quy tắc khiến alert chuyển sang firing, ví dụ error ratio lớn hơn 5% trong 5 phút và duy trì liên tục 3 phút.
2. **Bằng chứng (evidence):** giá trị thực tế, threshold, baseline, số mẫu, phạm vi labels, thời điểm và các tín hiệu liên quan.
3. **Nguyên nhân (root cause):** lý do sâu hơn khiến hệ thống có triệu chứng, cần được xác minh qua log, trace, thay đổi triển khai, dependency hoặc điều tra khác.

Alert rule thường chứng minh được điều kiện kích hoạt, không tự chứng minh root cause. Ví dụ, alert `CheckoutHigh5xxRate` chứng minh tỷ lệ HTTP 5xx vượt ngưỡng theo truy vấn đã định nghĩa. Nó không chứng minh database, network hay bản phát hành mới là nguyên nhân.

Hãy phân biệt nội dung trong notification:

| Loại thông tin | Cách diễn đạt | Ví dụ |
|---|---|---|
| Đã quan sát | Nêu dữ liệu và thời điểm | “5xx ratio là 7,4% trong cửa sổ 5 phút gần nhất” |
| Điều kiện đã thỏa | Nêu quy tắc và thời gian duy trì | “Vượt ngưỡng 5% liên tục 3 phút” |
| Đã đối chiếu | Nêu tín hiệu bổ trợ đã kiểm tra | “Synthetic checkout thất bại tại cùng region” |
| Giả thuyết | Nêu rõ chưa xác nhận | “Latency của Payment Gateway đồng thời tăng; đang kiểm tra khả năng liên quan” |
| Chưa biết | Nêu giới hạn dữ liệu | “Chưa xác định số người dùng duy nhất bị ảnh hưởng” |

Không biến giả thuyết thành kết luận. Việc ghi rõ điều chưa biết giúp người trực tập trung xác minh thay vì đi theo một nguyên nhân có thể sai.

## 2. Sáu câu hỏi của một alert explanation

Một người trực nên có thể trả lời các câu hỏi sau từ notification và các liên kết đi kèm:

1. **Alert nào firing?** Tên alert, service, environment, region/cluster và severity.
2. **Điều kiện nào đúng?** Biểu thức hoặc mô tả logic, ngưỡng, cửa sổ đánh giá và thời gian `for`.
3. **Giá trị thực tế là bao nhiêu?** Giá trị hiện tại, đơn vị, mẫu số/số lượng mẫu và baseline nếu là adaptive threshold.
4. **Phạm vi nào bị ảnh hưởng?** Endpoint, operation, tenant group, vùng hoặc luồng nghiệp vụ; ghi rõ nếu chưa xác định được user impact.
5. **Vì sao cần chú ý ngay lúc này?** SLO burn, xu hướng tăng, thời lượng, saturation hoặc rủi ro nếu tiếp tục chờ.
6. **Người trực kiểm chứng và hành động thế nào?** Dashboard, truy vấn, runbook, bước kiểm tra đầu tiên và owner.

Không phải notification nào cũng cần một đoạn văn dài. Summary nên giúp nhận diện nhanh; description cung cấp bằng chứng; dashboard và runbook chứa chi tiết điều tra. Những trường cốt lõi phải nhất quán giữa các alert để người trực biết tìm thông tin ở đâu.

## 3. Giải thích đầy đủ điều kiện kích hoạt

Một câu như “giá trị vượt ngưỡng” chưa đủ. Hãy ghi:

- Tên metric hoặc tín hiệu nghiệp vụ.
- Phép đo: ratio, count, percentile, rate, age hoặc trạng thái.
- Ngưỡng và chiều so sánh: `>`, `<`, `>=` hoặc điều kiện boolean.
- Cửa sổ truy vấn, ví dụ 5 phút hoặc 30 phút.
- Thời gian duy trì trước khi firing (`for`).
- Phạm vi labels: service, environment, region, operation hoặc dependency.
- Đơn vị và cách diễn giải giá trị.

Ví dụ diễn đạt:

> Alert kích hoạt vì tỷ lệ HTTP 5xx của `checkout` tại `ap-southeast-1` đạt 7,4%, vượt ngưỡng 5% trên cửa sổ truy vấn 5 phút. Điều kiện đã duy trì liên tục 3 phút (`for: 3m`).

Thông tin này giúp người trực hiểu logic và tái kiểm tra truy vấn. Nếu dùng adaptive threshold, cần nêu cả giá trị hiện tại, upper/lower bound, phiên bản hoặc thời điểm cập nhật baseline và khoảng lịch sử được dùng để so sánh.

### Phân biệt query window và `for`

Hai khoảng thời gian này thường bị nhầm:

- **Query window** là khoảng dữ liệu được dùng để tính metric, ví dụ `rate(...[5m])`.
- **`for`** là khoảng thời gian điều kiện của alert phải tiếp tục đúng trước khi alert chuyển từ pending sang firing.

Với `rate(...[5m])` và `for: 3m`, alert không chỉ đo lỗi trong 3 phút. Nó tính rate trên cửa sổ 5 phút ở mỗi lần đánh giá, rồi yêu cầu biểu thức tiếp tục đúng trong 3 phút.

Nếu có `keep_firing_for`, mô tả thêm rằng alert được giữ firing sau khi điều kiện không còn đúng trong khoảng đó. Không diễn giải `keep_firing_for` như thời gian phát hiện hoặc thời gian query.

## 4. Cung cấp giá trị, đơn vị và mẫu số

Con số phải có ngữ cảnh. “7,4” không cho biết đó là phần trăm, giây hay số request. “Latency 1,2” cũng không cho biết percentile và đơn vị.

Với ratio, nên đưa cả tử số và mẫu số khi hữu ích:

> 7,4% request trả HTTP 5xx: 888 request lỗi trên 12.000 request trong cửa sổ 5 phút.

Điều này giúp người trực đánh giá độ tin cậy của tỷ lệ. 7,4% trên 12.000 request khác với 7,4% trên 14 request. Nếu dữ liệu không đủ, nêu rõ số mẫu thấp hoặc không thể tính tỷ lệ đáng tin cậy.

Với latency, ghi percentile và đơn vị:

> p99 latency là 1,25 giây, cao hơn mục tiêu 800 ms; p50 hiện tại là 110 ms.

Với queue:

> Message lâu nhất đã chờ 14 phút; mục tiêu xử lý là 5 phút; backlog hiện có 3.200 message.

Không trộn các cửa sổ hoặc bộ lọc khác nhau trong một phép tính. Numerator và denominator của ratio phải dùng cùng service, region, environment và time range. Không nhân tỷ lệ với tổng traffic toàn hệ thống nếu hai nguồn dữ liệu không cùng phạm vi.

## 5. Giải thích baseline và adaptive threshold

Với ngưỡng thích nghi, người trực cần hiểu giá trị hiện tại lệch khỏi baseline thế nào. Chỉ ghi “anomaly score cao” là không đủ.

Notification nên thể hiện:

- Metric đang được đánh giá và scope.
- Baseline trung tâm, chẳng hạn median hoặc expected value.
- Dải bình thường hoặc upper/lower bound.
- Giá trị quan sát hiện tại và độ lệch.
- Cửa sổ hiện tại và cách chọn cửa sổ baseline.
- Số mẫu và mức độ tin cậy của dữ liệu.
- Seasonality hoặc operating mode liên quan nếu có.
- Phiên bản/thời điểm cập nhật model hoặc baseline.

Ví dụ:

> Queue age hiện tại là 11 phút. Upper bound theo baseline của cùng khung giờ trong 4 tuần gần nhất là 4 phút. Giá trị hiện tại cao gấp 2,75 lần bound; có 1.840 message và message lâu nhất vượt SLA xử lý 5 phút.

Không gọi baseline là “ngưỡng SLO” nếu đó chỉ là dải thống kê. Baseline mô tả hành vi thường thấy; SLO thể hiện mục tiêu chất lượng đã cam kết. Nếu baseline lịch sử đã chứa giai đoạn chất lượng kém, mô hình có thể học sai và coi trạng thái đó là bình thường. Vì vậy, SLO guardrail phải độc lập với adaptive detector.

### Nêu rõ giới hạn của anomaly score

Nếu dùng robust z-score, percentile hoặc model score, hãy mô tả cách hiểu và giới hạn. Ví dụ:

> Robust z-score là 4,1 so với baseline cùng khung giờ. Đây là điểm lệch thống kê, không phải xác suất 99% rằng đang có incident.

Không tự diễn giải score thành xác suất hoặc mức độ nghiêm trọng nếu mô hình chưa được hiệu chuẩn và kiểm định theo dữ liệu có nhãn.

## 6. Mô tả phạm vi và tác động người dùng

Alert explanation cần chỉ rõ phạm vi mà dữ liệu hỗ trợ:

- Service và chức năng nghiệp vụ.
- Environment và region/cluster.
- Endpoint hoặc operation nếu metric được phân tách.
- Tỷ lệ request/giao dịch bị ảnh hưởng và số lượng tuyệt đối.
- Tenant hoặc nhóm người dùng nếu có số liệu hợp lệ.
- Phần chưa xác định và bước cần làm để xác minh.

Ví dụ tốt:

> Checkout API tại production, region `ap-southeast-1`, có 7,4% request trả 5xx trong 5 phút. Synthetic payment thất bại ở cùng region. Số người dùng duy nhất chưa xác định; cần kiểm tra transaction dashboard để xác nhận phạm vi.

Tránh viết “toàn bộ khách hàng bị ảnh hưởng” nếu chỉ một region hoặc endpoint có lỗi. Không suy ra số người dùng duy nhất từ số request. Nếu không có telemetry người dùng, ghi “chưa xác định được số người dùng” thay vì “không có người dùng bị ảnh hưởng”.

Không đưa email, số điện thoại, token, session cookie hoặc payload cá nhân vào notification. Dùng số liệu tổng hợp và liên kết tới hệ thống có kiểm soát quyền.

## 7. Dùng labels cho routing, annotations cho lời giải thích

Trong Prometheus alert rule, labels thường xác định danh tính, grouping và routing; annotations chứa nội dung giải thích cho con người.

- Labels nên ổn định: `service`, `team`, `severity`, `environment`, `region`, `alert_scope`.
- Annotations có thể chứa giá trị động: summary, description, runbook URL, dashboard URL, observed value hoặc baseline context.
- Không đưa request ID, timestamp, metric value thay đổi liên tục vào labels; chúng làm thay đổi fingerprint và tạo nhiều alert riêng.
- Không đặt secret hoặc dữ liệu nhạy cảm trong labels/annotations.

Ví dụ:

```yaml
groups:
- name: checkout-alerts
  rules:
  - alert: CheckoutHigh5xxRate
    expr: |
      (
        sum by (service, region) (rate(http_requests_total{
          service="checkout",
          environment="production",
          code=~"5.."
        }[5m]))
        /
        sum by (service, region) (rate(http_requests_total{
          service="checkout",
          environment="production"
        }[5m]))
      ) > 0.05
    for: 3m
    labels:
      service: checkout
      team: commerce
      severity: page
      environment: production
    annotations:
      summary: "Checkout 5xx rate vượt 5% tại {{ $labels.region }}"
      description: >-
        Tỷ lệ request HTTP 5xx hiện tại là {{ $value | humanizePercentage }}
        trên cửa sổ 5 phút, vượt ngưỡng 5% và duy trì 3 phút.
        Kiểm tra error breakdown, rollout và dependency của checkout.
      runbook_url: "https://runbooks.example.invalid/checkout-5xx"
      dashboard_url: "https://monitoring.example.invalid/d/checkout"
```

Đây là ví dụ minh họa. Cần xác minh metric và labels có tồn tại, điều kiện mẫu số không bằng 0, và các series numerator/denominator có cùng labels. Nếu `region` không được giữ trong kết quả của biểu thức, template không thể hiển thị `$labels.region` như ví dụ. Hãy kiểm tra rule bằng dữ liệu thực tế và điều chỉnh tên metric theo instrumentation.

`$value` là giá trị của biểu thức alert tại thời điểm đánh giá. Nếu muốn đưa baseline, sample count hoặc một giá trị khác vào notification, phải xuất chúng qua recording rule/metric hoặc cơ chế annotation được hỗ trợ; không giả định template tự truy vấn được mọi dữ liệu.

## 8. Ví dụ một notification có thể kiểm chứng

```text
[P1] Checkout 5xx rate vượt ngưỡng tại ap-southeast-1

Alert: CheckoutHigh5xxRate
Service: checkout
Environment: production
Region: ap-southeast-1
Owner: Commerce On-call
State: FIRING
Started: 2026-12-01 10:03 UTC

Trigger condition:
HTTP 5xx ratio > 5% trên cửa sổ 5 phút, duy trì liên tục 3 phút.

Observed evidence:
Current ratio: 7.4%
Errors: 888 / 12,000 requests
Query window: 5 minutes
For duration: 3 minutes
Synthetic payment: failed in the same region

Impact:
Checkout requests tại ap-southeast-1 đang bị ảnh hưởng.
Unique affected users: chưa xác định.

What is known:
Tỷ lệ 5xx vượt ngưỡng và synthetic payment thất bại.

What is not yet confirmed:
Root cause; chưa có bằng chứng xác nhận database hay Payment Gateway là nguyên nhân.

First checks:
1. Mở error breakdown theo endpoint và status code.
2. So sánh latency và error rate của Payment Gateway.
3. Kiểm tra thay đổi deploy/config gần thời điểm bắt đầu.

Dashboard: <dashboard-link>
Query: <query-link>
Runbook: <runbook-link>
Incident: <incident-link>
```

Thông báo này tách điều kiện, bằng chứng, tác động, phần chưa biết và hành động đầu tiên. Người trực có thể mở dashboard và kiểm tra lại con số thay vì phải đoán alert đang dựa trên metric nào.

## 9. Hướng dẫn người trực kiểm chứng theo trình tự

Alert explanation nên dẫn người nhận tới một quy trình xác minh ngắn:

1. **Xác minh alert state:** alert còn firing hay đã resolved? Thời điểm bắt đầu và fingerprint có khớp notification không?
2. **Tái kiểm tra query:** mở truy vấn đã dùng, giữ đúng labels, cửa sổ và đơn vị; so sánh với observed value.
3. **Kiểm tra dữ liệu:** sample count, scrape status, missing series, counter reset và độ trễ ingestion.
4. **Đối chiếu tín hiệu độc lập:** synthetic check, business success, dependency metrics hoặc dashboard khác.
5. **Kiểm tra phạm vi:** region/endpoint/tenant nào bị ảnh hưởng; có vùng đối chứng đang khỏe không?
6. **Xem thay đổi gần đây:** deployment, config, certificate, quota, routing hoặc maintenance.
7. **Chọn hành động theo runbook:** rollback, giảm traffic, mở circuit breaker, failover hoặc liên hệ owner nếu bằng chứng phù hợp.
8. **Ghi kết quả:** điều đã xác minh, giả thuyết bị loại trừ, hành động và thời điểm cập nhật tiếp theo.

Người trực không cần tái xây dựng toàn bộ mô hình thống kê. Họ cần xác minh rằng dữ liệu đầu vào và điều kiện thực sự đúng, sau đó đánh giá tác động và chọn hành động theo quy trình.

## 10. Cung cấp liên kết có thể tái tạo bằng chứng

Liên kết trong notification nên đưa người trực tới đúng phạm vi đã kích hoạt:

- Dashboard có sẵn bộ lọc service, environment, region và time range.
- Query link chứa expression hoặc truy vấn có thể chạy lại.
- Runbook tương ứng với alert name và hành động đầu tiên.
- Trace/log link có correlation ID hoặc filter phù hợp, nhưng không chứa secret.
- Incident link để xem timeline, owner và các cập nhật hiện tại.
- Baseline/model view nếu alert dùng adaptive threshold.

Tránh link tới trang tổng quan không có bộ lọc, khiến người trực phải tự tìm service và khoảng thời gian. Nếu link cần quyền truy cập, xác nhận đội trực có quyền trước khi đưa alert vào production.

Để tái tạo bằng chứng, lưu hoặc hiển thị thời điểm bắt đầu, time range, timezone và query version. Dữ liệu trên dashboard có thể thay đổi sau khi alert firing; người trực cần biết giá trị được đánh giá lúc nào và có thể xem lịch sử quanh thời điểm đó.

## 11. Phân biệt firing, pending, resolved và dữ liệu không xác định

Notification cần mô tả đúng vòng đời alert:

| Trạng thái | Ý nghĩa | Nội dung cần nói |
|---|---|---|
| Pending | Điều kiện đúng nhưng chưa đủ thời gian `for` | Điều kiện đang thỏa; chưa chuyển firing |
| Firing | Điều kiện đủ thời gian kích hoạt | Nêu giá trị và bằng chứng tại thời điểm firing |
| Resolved | Điều kiện không còn đúng theo logic rule và thời gian giữ | Nêu thời điểm resolved và bằng chứng phục hồi nếu có |
| No data/unknown | Không đủ dữ liệu để đánh giá | Nêu telemetry/query failure; không nói dịch vụ healthy |

Nếu dùng `keep_firing_for`, alert có thể vẫn firing sau khi biểu thức không còn đúng. Notification cần tránh nói “điều kiện hiện vẫn vượt ngưỡng” nếu giá trị mới đã phục hồi; có thể ghi “alert được giữ firing trong thời gian xác nhận phục hồi”.

Resolved không tự động có nghĩa incident đã đóng hoặc mọi công việc khắc phục đã hoàn tất. Nếu backlog, đối soát hoặc tác động người dùng còn tồn tại, incident có thể tiếp tục monitoring.

## 12. Cảnh báo từ adaptive detector và giới hạn diễn giải

Với anomaly detector, notification cần cung cấp đủ thông tin để phân biệt bất thường thống kê với vấn đề vận hành:

- Tên metric và scope được đánh giá.
- Giá trị hiện tại, baseline trung tâm và dải kỳ vọng.
- Độ lệch tuyệt đối hoặc tương đối và anomaly score nếu có.
- Số mẫu, cửa sổ hiện tại và cửa sổ baseline.
- Seasonality/time bucket được dùng để so sánh.
- Model/baseline version và thời điểm cập nhật.
- User SLI/SLO hoặc business signal liên quan.
- Điều kiện nào khiến anomaly trở thành warning/page.

Ví dụ:

> Request rate của `search` tại `eu-west` hiện là 420 req/s, cao hơn upper bound 280 req/s của baseline cùng khung giờ. Có 18.000 request trong cửa sổ 5 phút; error ratio 0,3%, p99 latency 240 ms và SLO vẫn đạt. Detector phát anomaly event mức observation; chưa có bằng chứng cần page.

Ví dụ này giải thích tại sao detector kích hoạt nhưng cũng nói rõ vì sao không page. Nếu error ratio hoặc latency sau đó vượt guardrail SLO, alert SLO độc lập sẽ kích hoạt theo chính sách.

## 13. Xử lý khi dữ liệu không đủ hoặc mâu thuẫn

Không che giấu giới hạn dữ liệu trong notification:

- Nếu mẫu số thấp, ghi số mẫu và mức độ tin cậy hạn chế.
- Nếu query trả vector rỗng, ghi no-data thay vì hiển thị giá trị 0.
- Nếu hai nguồn dữ liệu khác nhau, nêu nguồn và thời điểm của từng số liệu.
- Nếu metric tới trễ, ghi ingestion delay và thời điểm sample cuối.
- Nếu labels thay đổi sau deploy, nêu khả năng series mới/chưa đủ baseline.
- Nếu service SLI tốt nhưng dependency metric xấu, ghi rằng fallback/cache có thể đang che tác động và yêu cầu kiểm tra headroom.

Khi dữ liệu mâu thuẫn, không chọn số liệu thuận tiện nhất để kết luận. Chỉ rõ điều gì đã xác minh, nguồn nào đáng tin cậy hơn cho từng câu hỏi và bước kiểm tra tiếp theo.

## 14. Tránh các kiểu giải thích gây hiểu lầm

| Cách viết kém | Vấn đề | Cách viết tốt hơn |
|---|---|---|
| “CPU cao” | Không có scope, giá trị, thời gian hoặc tác động | “CPU node worker-17 đạt 92% trong 10 phút; service latency vẫn trong SLO, capacity headroom còn 18%” |
| “Anomaly score 9.2, outage” | Score không chứng minh outage hoặc xác suất incident | “Score 9.2; request rate lệch baseline 3,1 lần; user SLI hiện vẫn đạt” |
| “Database gây lỗi checkout” | Khẳng định root cause chưa xác minh | “Checkout 5xx tăng; database latency đồng thời cao, đang kiểm tra quan hệ” |
| “Nhiều người dùng bị ảnh hưởng” | Không có số liệu hoặc phạm vi | “7,4% request lỗi tại region A; số user duy nhất chưa xác định” |
| “Threshold exceeded” | Không nêu ngưỡng, giá trị và cửa sổ | “p99 1,25 s vượt ngưỡng 800 ms trên cửa sổ 5 phút” |
| “Check dashboard” | Không chỉ rõ dashboard và filter | Đưa link dashboard đã lọc theo service, region và thời gian |
| “Resolved, incident closed” | Nhầm trạng thái alert với trạng thái incident | “Alert resolved lúc 10:08 UTC; incident vẫn monitoring để xử lý backlog” |

## 15. Kiểm thử alert explanation trước khi phát hành

Kiểm thử không chỉ xác nhận rule firing; cần xác nhận nội dung notification có thể kiểm chứng:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Giá trị vừa vượt ngưỡng nhưng chưa đủ `for` | Trạng thái pending được diễn giải đúng, chưa gửi page nếu policy không yêu cầu |
| Điều kiện đủ `for` | Summary/description nêu đúng metric, threshold, window và scope |
| Mẫu số thấp hoặc bằng 0 | Không hiển thị tỷ lệ gây hiểu lầm; có minimum sample/no-data handling |
| Series biến mất | Trạng thái unknown/telemetry missing được phân biệt với healthy |
| Adaptive baseline thay đổi | Notification nêu baseline/version/window đang được dùng |
| SLO vi phạm nhưng anomaly detector không kích hoạt | SLO alert vẫn hoạt động và có explanation độc lập |
| Anomaly có score cao nhưng user SLI bình thường | Notification phản ánh đúng observation/warning, không tự gán outage |
| Alert resolved với `keep_firing_for` | Nội dung không khẳng định metric vẫn vượt ngưỡng nếu đã phục hồi |
| Label/region không có trong series | Template không tạo trường rỗng hoặc thông tin sai |
| Dashboard/runbook link lỗi hoặc thiếu quyền | Kiểm thử phát hiện trước khi bật production paging |
| Notification được gửi qua mobile/chat/email | Nội dung cốt lõi vẫn đọc được, không bị cắt mất trigger và next action |

Checklist:

- [ ] Summary nêu alert, service và phạm vi.
- [ ] Trigger condition có metric, operator, threshold, query window và `for`.
- [ ] Giá trị quan sát có đơn vị, sample count hoặc mẫu số phù hợp.
- [ ] Baseline/adaptive bound có nguồn, cửa sổ và version nếu áp dụng.
- [ ] Tác động người dùng và phần chưa biết được ghi trung thực.
- [ ] Dữ kiện, diễn giải và giả thuyết được tách biệt.
- [ ] Có dashboard/query/runbook link đã kiểm tra quyền.
- [ ] Có bước kiểm chứng hoặc hành động đầu tiên rõ ràng.
- [ ] Labels ổn định cho routing/grouping; dữ liệu động nằm trong annotations.
- [ ] No-data, pending, firing, resolved và `keep_firing_for` được diễn giải đúng.
- [ ] Không có token, PII hoặc dữ liệu nhạy cảm trong notification.
- [ ] Nội dung đọc được trên thiết bị mobile và trong kênh có giới hạn ký tự.

## 16. Đo chất lượng explanation

Theo dõi cả tốc độ hiểu và độ chính xác của người trực:

- **Time to understand:** thời gian từ khi nhận page tới khi người trực nêu đúng điều kiện kích hoạt và phạm vi.
- **Time to verify:** thời gian tái kiểm tra query và xác nhận dữ liệu.
- **Time to first useful action:** thời gian tới hành động điều tra/giảm thiểu có ích đầu tiên.
- **Context completeness:** tỷ lệ notification có trigger, observed value, scope, impact, owner và links.
- **Misinterpretation rate:** tỷ lệ incident mà người trực hiểu sai metric, threshold, trạng thái hoặc root cause.
- **Missing evidence rate:** tỷ lệ page không có đủ sample/window/baseline để xác minh.
- **Link usability:** tỷ lệ dashboard/runbook/query link mở được với quyền của đội trực.
- **Actionability feedback:** phản hồi của on-call về bước kiểm tra và hành động có phù hợp không.

Nếu time to verify cao, cải thiện query link, time range và sample context. Nếu misinterpretation rate cao, chuẩn hóa cách mô tả `for`, query window, baseline và trạng thái alert. Nếu người trực thường xuyên hỏi “vì sao page?”, hãy sửa explanation tại nguồn thay vì chỉ thêm tài liệu giải thích chung.

## 17. Quy trình xây dựng explanation cho một alert mới

1. Xác định người nhận, owner và hành động mong đợi.
2. Viết rõ điều kiện rule và kiểm tra bằng dữ liệu đại diện.
3. Xác định các giá trị cần hiển thị: current value, threshold/baseline, sample count, scope và duration.
4. Tách dữ kiện khỏi giả thuyết root cause.
5. Liên kết SLI/SLO hoặc business impact nếu có.
6. Viết summary ngắn và description có cấu trúc.
7. Thêm dashboard, query và runbook link đã kiểm tra.
8. Kiểm thử pending/firing/resolved/no-data và trường hợp thiếu labels.
9. Cho người trực diễn tập xác minh mà không cần tác giả giải thích trực tiếp.
10. Thu thập phản hồi và cập nhật template sau incident review.

Một alert explanation tốt giúp người trực tái tạo được lý do kích hoạt, hiểu giới hạn bằng chứng và biết bước kiểm tra tiếp theo. Khi trigger, giá trị, baseline, phạm vi và tác động được trình bày minh bạch, notification trở thành một đầu mối điều tra đáng tin cậy thay vì một thông điệp khó hiểu khiến người nhận phải đoán nguyên nhân.
