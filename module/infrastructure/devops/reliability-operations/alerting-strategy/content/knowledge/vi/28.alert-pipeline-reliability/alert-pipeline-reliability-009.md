# Giới hạn chi phí, số chuỗi thời gian và tải truy vấn

Một hệ thống giám sát có thể trở thành nguồn gây mất ổn định nếu thu thập quá nhiều chuỗi thời gian, giữ dữ liệu quá lâu hoặc chạy các truy vấn đắt trên mỗi lần đánh giá alert. Một label chứa request ID có thể tạo ra hàng triệu series; một histogram với nhiều bucket nhân lên theo mọi tổ hợp label; một dashboard có nhiều panel cùng truy vấn range rộng có thể làm query engine quá tải. Khi đó, chính hệ thống quan sát có thể chậm, mất dữ liệu hoặc không đánh giá cảnh báo đúng lúc.

Trong DEVOPS_ALERTING_STRATEGY, độ tin cậy của alert pipeline bao gồm khả năng vận hành hệ thống metrics với chi phí và tải có thể dự đoán. Cần quản lý cardinality, ingest rate, retention, query complexity và concurrency như các tài nguyên có ngân sách.

## 1. Ba nguồn chi phí cần phân biệt

| Lớp | Thành phần tạo tải | Câu hỏi cần trả lời |
| --- | --- | --- |
| Ingest | Số series hoạt động, samples/giây, scrape frequency, label churn, remote write | Mỗi phút có bao nhiêu mẫu mới phải xử lý? |
| Storage | Số mẫu, index/metadata, replication, retention, compaction, downsampling | Dữ liệu cần giữ bao lâu và chiếm bao nhiêu dung lượng? |
| Query/evaluation | Số series phải đọc, cửa sổ thời gian, query step, aggregation, concurrency, rule evaluation | Mỗi truy vấn phải đọc và tính toán bao nhiêu dữ liệu? |

Ba lớp liên quan nhưng không thay thế nhau. Giảm retention có thể giảm dung lượng lưu lâu dài nhưng không tự giảm số series đang ingest. Tăng scrape interval có thể giảm samples/giây nhưng không nhất thiết giảm cardinality. Recording rules có thể giảm công việc lặp lại khi dashboard dùng kết quả đã tính, nhưng metric nguồn vẫn được ingest như cũ.

Khi chi phí tăng, trước tiên cần xác định lớp nào đang tăng: active series, series mới mỗi ngày, ingest samples, bytes lưu trữ, query CPU/memory hay số lần đánh giá rule.

## 2. Time series và cardinality

Một time series được xác định bởi tên metric cùng toàn bộ tập label và giá trị label của nó. Ví dụ:

~~~text
http_requests_total{service="checkout",environment="production",region="ap-southeast-1"}
~~~

Mỗi tổ hợp label khác nhau là một series riêng. Nếu metric có 5 service, 3 environment, 4 region, 4 method và 5 status class, cardinality lý thuyết tối đa là 1.200 series. Khi thêm label có 100.000 request ID khác nhau, số series có thể tăng gần tương ứng với số ID đó.

Cardinality không chỉ là tổng số series. Cần theo dõi active series, new series, series churn, samples per second và cardinality theo metric, job, service, label. Một metric có 10.000 series ổn định có thể dễ vận hành hơn metric chỉ có 2.000 series nhưng mỗi phút tạo và hủy hàng chục nghìn series mới.

## 3. Ước lượng cardinality trước khi phát hành metric

Trước khi thêm label, hãy ước lượng số giá trị có thể xuất hiện và nhân với các chiều hiện có. Ví dụ metric có 12 service, 3 environment, 4 region, 5 method, 5 status class và 20 endpoint group. Cardinality tối đa lý thuyết là 12 × 3 × 4 × 5 × 5 × 20 = 360.000 series nếu mọi tổ hợp xuất hiện.

Đây là giới hạn trên để lập kế hoạch, không phải dự báo chính xác. Nếu thêm user_id có 200.000 giá trị, ước lượng lý thuyết tăng lên 72 tỷ tổ hợp. Trong thực tế không phải tất cả tổ hợp cùng xuất hiện, nhưng ngay cả một phần nhỏ cũng có thể vượt ngân sách.

Một quy trình review metric nên yêu cầu tên và loại metric, danh sách label, ý nghĩa từng label, số giá trị tối đa, cardinality dự kiến, dashboard/alert sử dụng metric, owner và cách loại bỏ metric nếu cardinality vượt ngưỡng.

## 4. Thiết kế label có cardinality thấp

Label nên mô tả các chiều hữu hạn, ổn định và có ích cho phân tích hoặc định tuyến:

| Nên dùng | Tránh dùng | Lý do |
| --- | --- | --- |
| service=checkout | request_id duy nhất theo request | Request ID gần như duy nhất cho từng request |
| method=GET hoặc POST | full_url có query string | URL có thể chứa ID, token hoặc tham số tự do |
| status_class=2xx, 4xx, 5xx | error_message nguyên văn | Message có thể khác nhau ở từng request |
| region=ap-southeast-1 | client_ip | IP có thể có hàng triệu giá trị |
| endpoint_group=orders_read | raw route có ID trong path | ID trong path làm số giá trị tăng liên tục |
| result=success, timeout, error | exception stack trace | Stack trace có cardinality rất cao |

Các định danh cần điều tra một request như trace ID, order ID hoặc user ID nên nằm trong log hoặc trace có kiểm soát truy cập. Dùng exemplars để liên kết một sample metric với trace khi hệ thống hỗ trợ; không biến trace ID thành label của time series.

## 5. Histogram và tác động nhân cardinality

Histogram cổ điển tạo nhiều series cho mỗi tổ hợp label vì mỗi bucket là một time series riêng, thường cộng thêm series _sum và _count. Nếu metric có 100 tổ hợp label và 12 bucket, số series xấp xỉ:

100 × (12 + 2) = 1.400 series

Khi thiết kế histogram:

- Chọn bucket theo mục tiêu latency và SLO, không thêm bucket dày ở mọi khoảng không cần thiết.
- Giữ các bucket có ý nghĩa quanh ngưỡng SLO và vùng phân bố thường gặp.
- Dùng cùng bucket layout ở các instance cần aggregate để phép tính quantile có ý nghĩa.
- Hạn chế label trên histogram; không gắn request ID, user ID hoặc URL động.
- Đánh giá native histogram nếu backend và client hỗ trợ, đồng thời kiểm tra tương thích và chi phí trước khi chuyển đổi.

Summary có quantile tính ở phía client thường không thể aggregate chính xác giữa nhiều instance như histogram bucket. Chọn loại metric dựa trên nhu cầu tổng hợp, độ chính xác và khả năng hỗ trợ của hệ thống metrics.

## 6. Series churn và label không ổn định

Cardinality cao gây tốn tài nguyên, còn churn cao làm tăng chi phí quản lý index, head block, compaction và metadata. Một workload tạo series mới liên tục có thể khiến TSDB phải cấp phát và dọn dẹp nhiều đối tượng ngay cả khi active series trung bình không quá lớn.

Nguyên nhân thường gặp gồm label chứa pod name hoặc container ID thay đổi liên tục, URL hoặc request ID, timestamp, ephemeral job, exception tự do, service discovery thay đổi liên tục hoặc exporter xuất label khác nhau sau mỗi lần restart.

Không phải mọi label pod/instance đều sai. Phân rã theo pod có ích khi cần điều tra; tuy nhiên, hãy xem tuổi đời workload, số replica tối đa và tốc độ thay thế. Nếu alert chỉ cần service-level, aggregate theo service/cluster và giữ thông tin instance trong log hoặc dashboard drill-down.

## 7. Scrape interval và ingest volume

Với các series ổn định, tốc độ ingest mẫu có thể ước lượng:

~~~text
samples_per_second ≈ active_series / scrape_interval_seconds
samples_per_day ≈ active_series × 86.400 / scrape_interval_seconds
~~~

Ví dụ 500.000 active series với scrape interval 30 giây:

- Samples/giây xấp xỉ 500.000 / 30 = 16.667.
- Samples/ngày xấp xỉ 500.000 × 86.400 / 30 = 1,44 tỷ mẫu.

Đây là ước lượng thô. Thực tế phụ thuộc target availability, scrape failures, series churn, metric relabeling, remote write và số sample mỗi lần scrape.

Giảm scrape interval từ 30 giây xuống 15 giây gần như nhân đôi số mẫu nếu số series giữ nguyên. Đổi lại, độ trễ phát hiện biến động ngắn có thể giảm. Không chọn interval ngắn nhất cho mọi metric; hãy dựa trên mục tiêu phát hiện, tốc độ sự cố và chi phí. Scrape timeout thường phải nhỏ hơn scrape interval để tránh lần scrape chồng lấn.

## 8. Chọn tần suất scrape theo mức độ quan trọng

| Loại tín hiệu | Tần suất minh họa | Lý do |
| --- | --- | --- |
| SLI quan trọng và saturation nhanh | 10–15 giây | Phát hiện nhanh sự cố ảnh hưởng người dùng |
| Metrics service thông thường | 30 giây | Cân bằng độ phân giải và ingest |
| Quota/capacity thay đổi chậm | 1–5 phút | Nguồn dữ liệu không đổi nhanh |
| Inventory/config drift | 5–15 phút hoặc theo sự kiện | Trạng thái thay đổi ít thường xuyên |
| Batch/job completion | Theo sự kiện hoặc chu kỳ job | Phù hợp vòng đời công việc |

Các khoảng trên chỉ minh họa. Cần xem độ trễ scrape, alert evaluation, notification và mục tiêu phản ứng. Một cảnh báo SLO burn nhanh không thể dựa vào metric chỉ được scrape mỗi 10 phút.

Không giảm tần suất scrape cho metric quan trọng chỉ để đạt ngân sách mà chưa đo ảnh hưởng tới detection delay. Có thể giảm interval cho metric ít quan trọng, giảm label hoặc bỏ metric không sử dụng trước.

## 9. Ước lượng dung lượng lưu trữ và retention

Dung lượng lưu trữ phụ thuộc samples, encoding/compression, index, label metadata, replication, compaction và backend. Không có một hệ số bytes/sample đúng cho mọi hệ thống.

~~~text
daily_samples = active_series × 86.400 / scrape_interval_seconds
retained_samples = daily_samples × retention_days
estimated_storage = retained_samples × effective_bytes_per_sample
~~~

Ví dụ với 500.000 series, scrape mỗi 30 giây và retention 30 ngày, có khoảng 1,44 tỷ samples/ngày và 43,2 tỷ samples trong 30 ngày.

Muốn chuyển số samples thành dung lượng, phải đo effective_bytes_per_sample trên chính backend với dữ liệu đại diện. Hệ số thay đổi theo cardinality, label length, compression, index và replication. Dùng số đo thực tế từ môi trường staging/production thay vì lấy một con số chung làm cam kết.

Retention cần phân lớp: raw/high-resolution data cho điều tra gần thời điểm sự cố; aggregated/downsampled data cho xu hướng dài hạn; audit/config/change events theo chính sách riêng; log/trace có retention và sampling riêng. Downsampling có thể làm mất spike ngắn hoặc chi tiết phân bố. Không dùng average để thay thế dữ liệu tail latency nếu cần điều tra p99.

## 10. Giới hạn chi phí theo team và service

Một ngân sách metrics cần được phân bổ để một service noisy không làm ảnh hưởng toàn nền tảng. Theo dõi active series, series mới mỗi ngày, samples/second, ingest bytes/day, retention bytes, top metric theo cardinality, query CPU/time, samples scanned, concurrency, remote write backlog và dropped samples.

Ví dụ ngân sách nội bộ minh họa:

| Mức | Active series/service | Tín hiệu vượt ngân sách |
| --- | ---: | --- |
| Small | Dưới 5.000 | Warning khi tăng nhanh hoặc vượt dự toán |
| Medium | 5.000–25.000 | Review khi metric mới làm tăng hơn 20% |
| Large | 25.000–100.000 | Cần owner, dashboard và kế hoạch cardinality |
| Exceptional | Trên 100.000 | Cần phê duyệt capacity/retention và lý do phân rã |

Đây không phải giới hạn chung cho Prometheus hay mọi vendor. Một hệ thống nhỏ có thể cần ngân sách thấp hơn; nền tảng lớn có thể quản lý hàng triệu series. Hãy lấy capacity thực tế, SLO của observability platform và chi phí đơn vị để đặt ngưỡng.

Ngân sách nên được review khi service tăng trưởng, thêm region hoặc thêm metric. Đừng coi budget là hard cap duy nhất; một số tín hiệu critical có thể cần ngoại lệ được phê duyệt, trong khi metric ít giá trị nên bị loại bỏ.

## 11. Kiểm soát cardinality tại nguồn và tại ingest

Biện pháp tốt nhất là ngăn label không phù hợp từ instrumentation. Có thể bổ sung kiểm soát tại scrape/ingest:

1. Review label schema trong code và thư viện instrumentation.
2. Chuẩn hóa route, error class và operation name.
3. Loại label không cần thiết bằng metric relabeling hoặc processor phù hợp.
4. Dùng allowlist metric/label cho các job có nguy cơ cao.
5. Đặt giới hạn samples/series per scrape và theo tenant nếu backend hỗ trợ.
6. Theo dõi metric bị drop và lý do.
7. Có quy trình rollback khi một release làm cardinality tăng đột biến.

Drop metric ở ingest làm giảm dữ liệu được lưu nhưng cũng có thể loại bỏ tín hiệu cần cho alert. Cần biết metric nào bị drop, ở job nào và ảnh hưởng tới rule/dashboard nào. Giới hạn samples per scrape là hàng rào bảo vệ, không phải giải pháp thiết kế; nếu scrape vượt limit, toàn bộ scrape có thể bị từ chối tùy hệ thống và cấu hình.

## 12. Tối ưu truy vấn PromQL và query engine

Chi phí truy vấn phụ thuộc số series được chọn, số sample trong cửa sổ, độ dài range, query step, phép toán và concurrency. Một truy vấn mở rộng quá rộng có thể đọc hàng triệu series cho mỗi lần refresh dashboard.

Nguyên tắc tối ưu:

- Lọc label sớm bằng selector cụ thể, nhất là environment, service và region.
- Tránh regex rộng nếu có thể dùng exact match hoặc allowlist.
- Aggregate trước khi trả dữ liệu cho dashboard nếu không cần từng instance.
- Chọn range vừa đủ cho mục tiêu phân tích.
- Tránh subquery lồng nhau và join nhiều chiều nếu không có lý do.
- Không chạy cùng biểu thức đắt ở nhiều panel hoặc alert rule.
- Dùng recording rules cho phép tính lặp lại và phổ biến.
- Giới hạn dashboard refresh và số panel truy vấn đồng thời.

Ví dụ query quá rộng:

~~~promql
sum(rate(http_requests_total[1h]))
~~~

Nếu hệ thống có nhiều environment và service, biểu thức trên có thể đọc tất cả series. Một truy vấn có phạm vi rõ hơn:

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    environment="production",
    service=~"checkout|identity|orders"
  }[5m])
)
~~~

Truy vấn cụ thể hơn vẫn có thể tốn kém nếu label set rất lớn. Cần đo số series được chọn và thời gian thực thi trong query engine, không chỉ nhìn độ dài câu PromQL.

## 13. Dùng recording rules đúng mục đích

Recording rule tính trước một biểu thức và lưu kết quả thành time series mới để dashboard, alert hoặc truy vấn khác dùng lại:

~~~yaml
groups:
  - name: service-recording-rules
    interval: 30s
    rules:
      - record: service_region:http_requests:rate5m
        expr: |
          sum by (service, region) (
            rate(http_requests_total{
              environment="production"
            }[5m])
          )
~~~

Dashboard có thể đọc series đã aggregate thay vì mỗi panel tự tính lại từ hàng trăm nghìn series instance-level. Recording rule hữu ích khi biểu thức được dùng thường xuyên và aggregation phù hợp với câu hỏi vận hành.

Tuy nhiên, recording rule tạo thêm series đầu ra và cần ingest/storage cho chúng. Nếu giữ quá nhiều chiều trong kết quả, nó không giảm cardinality đáng kể. Recording rule cũng không xóa dữ liệu nguồn và không giảm chi phí scrape/remote write của metric đầu vào.

Đặt tên rule nhất quán, ghi rõ cửa sổ tính toán, label được giữ lại và owner. Không aggregate quá sớm nếu sau này cần phân tích theo region, operation hoặc status class.

## 14. Tối ưu alert rule evaluation

Alert rule thường được đánh giá theo chu kỳ. Một truy vấn đắt chạy mỗi 15 giây trên nhiều series có thể tạo tải liên tục, ngay cả khi không có người mở dashboard.

- Dùng recording rules cho phép tính chung giữa nhiều alert.
- Chọn evaluation interval theo mục tiêu phát hiện và độ phân giải dữ liệu.
- Giữ selector và aggregation ở đúng scope service/environment.
- Hạn chế alert tạo một instance cho mỗi resource nếu hành động chỉ cần ở service level.
- Tránh label động trong alert labels; thông tin thay đổi theo request nên nằm trong annotation hoặc log.
- Đánh giá query time và số series được trả về khi thêm rule.
- Kiểm tra rule group không dồn nhiều truy vấn nặng cùng thời điểm.

Không tăng evaluation interval để che một query quá đắt nếu việc đó làm detection delay vượt mục tiêu. Tối ưu biểu thức, giảm cardinality và chia nhóm rule theo nhu cầu trước.

## 15. Query concurrency, limits và bảo vệ nền tảng

Một query engine cần giới hạn để một dashboard hoặc người dùng không chiếm hết tài nguyên. Tùy nền tảng, các giới hạn có thể gồm query timeout, maximum samples hoặc series mỗi query, maximum range, concurrent queries theo tenant/user, rate limit API, dashboard refresh, memory/CPU quota và queue length.

Khi giới hạn bị chạm, cần thông báo rõ query nào bị từ chối, tenant/service nào gây tải và người dùng có thể thu hẹp phạm vi ra sao. Không chỉ tăng limit vô hạn; việc đó có thể làm query engine OOM hoặc ảnh hưởng mọi tenant.

Dashboard nên có khoảng thời gian mặc định vừa phải, dùng biến lọc service/environment và tránh refresh quá nhanh. Dashboard overview nên dùng recording rules hoặc aggregation cấp cao; drill-down chi tiết chỉ chạy khi người trực chọn service/region cụ thể.

## 16. Kiểm soát remote write và ingest backlog

Với kiến trúc Prometheus remote write hoặc agent gửi dữ liệu tới backend tập trung, cần theo dõi samples được enqueue/gửi thành công, queue depth, số sample pending, retry, backoff, HTTP 429/5xx, dropped samples, remote write latency, series mới và active series theo tenant, WAL growth hoặc disk pressure trên sender.

Khi backend chậm, queue có thể tăng và dữ liệu đến muộn. Khi queue đầy hoặc sender không đủ disk, sample có thể bị mất. Alert pipeline cần cảnh báo về chính đường ingest này qua một kênh độc lập hoặc tín hiệu local, vì nếu chỉ dựa vào metric đã remote write thì có thể không thấy sự cố gửi dữ liệu.

Không tăng retry vô hạn khi backend trả 429 hoặc 5xx. Cần backoff, giới hạn queue, theo dõi WAL/disk và kiểm tra khả năng catch-up sau khi backend phục hồi.

## 17. Giám sát sức khỏe của hệ thống metrics

| Nhóm | Metric/tín hiệu | Ý nghĩa |
| --- | --- | --- |
| Cardinality | Active series, new series, series churn | Phát hiện tăng số chuỗi hoặc tạo chuỗi liên tục |
| Ingest | Samples/sec, bytes/sec, rejected/dropped samples | Đo tốc độ và lỗi tiếp nhận |
| Scrape | Scrape duration, scrape samples, target up, scrape failures | Phát hiện exporter chậm hoặc scrape không thành công |
| Storage | Disk usage, WAL size, compaction duration, retention backlog | Phát hiện thiếu dung lượng hoặc compaction chậm |
| Query | Query duration, samples scanned, timeout, concurrency, queue wait | Phát hiện query engine quá tải |
| Rules | Rule evaluation duration, missed evaluations, pending alerts | Đảm bảo alert được tính đúng hạn |
| Remote write | Pending samples, retry, dropped samples, delivery lag | Đảm bảo dữ liệu tới backend |

Đặt cảnh báo theo cả mức tuyệt đối và tốc độ thay đổi. Ví dụ active series đạt 80% capacity là warning; new series tăng gấp nhiều lần baseline trong vài phút có thể cần cảnh báo sớm dù tổng active series chưa cao.

## 18. Ví dụ alert cho cardinality và tải truy vấn

Tên metric thực tế khác nhau theo Prometheus version, exporter và vendor. Đoạn dưới đây minh họa schema nội bộ:

~~~yaml
groups:
  - name: metrics-platform-capacity
    rules:
      - alert: MetricsActiveSeriesNearBudget
        expr: |
          metrics_active_series
          / metrics_active_series_budget > 0.80
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Active series gần chạm ngân sách"
          description: "Kiểm tra metric cardinality cao và tốc độ tạo series mới."

      - alert: MetricsSeriesChurnHigh
        expr: |
          rate(metrics_new_series_total[5m]) > metrics_new_series_budget_per_second
        for: 5m
        labels:
          severity: high
          team: observability
        annotations:
          summary: "Tốc độ tạo series mới tăng bất thường"

      - alert: MetricsQueryLatencyHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (le, tenant) (
              rate(metrics_query_duration_seconds_bucket[5m])
            )
          ) > 5
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "p95 query latency của metrics backend cao"

      - alert: MetricsSamplesDropped
        expr: |
          increase(metrics_samples_dropped_total[5m]) > 0
        for: 1m
        labels:
          severity: high
          team: observability
        annotations:
          summary: "Nền tảng metrics đang drop samples"
~~~

Các metric trong ví dụ là metric do nền tảng hoặc exporter nội bộ cung cấp, không phải tên metric chuẩn áp dụng cho mọi backend. Budget phải lớn hơn 0 và cùng scope với usage. Query latency histogram cần có bucket và label tenant phù hợp; nếu backend không hỗ trợ phân tách tenant thì bỏ chiều đó. Điều chỉnh ngưỡng theo SLO của observability platform.

Đừng chỉ cảnh báo khi active series vượt budget. Nếu new series rate tăng mạnh, cần phát hiện sớm để tìm label gây cardinality trước khi series tích lũy. Query latency tăng có thể do concurrency hoặc storage I/O dù cardinality không đổi.

## 19. Quy trình điều tra khi chi phí hoặc tải tăng

1. Xác định ingest, storage hay query là lớp đang vượt ngân sách.
2. Xem active series, new series rate, churn và top metric theo cardinality.
3. Tìm label mới hoặc label value có phân bố bất thường.
4. Kiểm tra release/instrumentation change gần thời điểm bắt đầu.
5. Đo scrape interval, samples per scrape và remote write volume.
6. Xác định retention, replication, WAL và storage compaction có thay đổi không.
7. Xem query top-N theo duration, samples scanned, concurrency và dashboard refresh.
8. Kiểm tra alert rule evaluation duration và recording rule backlog.
9. Chọn giảm label, chuẩn hóa route, bỏ metric không dùng, giảm tần suất phù hợp hoặc tối ưu query.
10. Xác minh không làm mất tín hiệu SLI/SLO hoặc alert quan trọng.

Khi cardinality tăng đột biến, ưu tiên tìm metric và label gây ra thay đổi thay vì giảm retention ngay. Khi query load cao nhưng ingest ổn định, xem dashboard, subquery, range rộng và concurrency. Khi storage đầy, xem retention, replication, compression và dữ liệu không còn cần thiết.

## 20. Ví dụ tổng hợp: request ID làm bùng nổ series

Một release thêm label request_id vào metric http_requests_total. Trước release, metric có khoảng 80.000 active series. Sau một giờ, active series tăng lên 1,8 triệu và new series rate tăng mạnh. Samples/sec, memory TSDB và remote write queue cũng tăng.

Đội observability thực hiện:

1. Đối chiếu thời điểm tăng với release và xác định metric mới có label request_id.
2. Xác nhận label gần như duy nhất cho mỗi request và không cần cho aggregate alert.
3. Kiểm tra dashboard/alert có đang truy vấn metric này không.
4. Sửa instrumentation để bỏ request_id khỏi metric labels; giữ correlation ID trong trace/log.
5. Nếu cần, dùng metric relabeling tạm thời để chặn label/metric ở ingest theo cách đã kiểm thử.
6. Theo dõi active series, new series rate, ingest samples và remote write backlog sau thay đổi.
7. Xác nhận dashboard, SLI và alert vẫn hoạt động với metric đã chuẩn hóa.
8. Ghi nhận cardinality budget và thêm review label vào quy trình phát hành instrumentation.

Giảm retention không giải quyết nguyên nhân label tạo series mới. Recording rule cũng không loại bỏ series nguồn. Phải sửa tại instrumentation hoặc ingest policy để ngăn cardinality tiếp tục tăng.

## 21. Nguyên tắc cần ghi nhớ

- Tách ingest, storage và query thành các ngân sách riêng.
- Cardinality được tạo bởi tên metric và mọi tổ hợp label; label có giá trị gần duy nhất làm số series tăng mạnh.
- Theo dõi active series, new series rate và churn, không chỉ tổng series.
- Dùng label hữu hạn, ổn định; giữ request ID, user ID, trace ID và dữ liệu tự do trong log/trace.
- Tính tác động histogram theo số bucket và các series sum/count.
- Chọn scrape interval theo độ quan trọng và mục tiêu detection delay.
- Ước lượng retention bằng dữ liệu thực tế của backend; không giả định bytes/sample cố định.
- Dùng recording rules để giảm truy vấn lặp lại, hiểu rằng chúng không giảm ingest cardinality nguồn.
- Tối ưu selector, aggregation, query range, step, concurrency và dashboard refresh.
- Theo dõi remote write backlog, dropped samples và rule evaluation lag để bảo vệ alert pipeline.
- Khi giảm chi phí, xác minh SLI/SLO và alert quan trọng vẫn có đủ dữ liệu.
