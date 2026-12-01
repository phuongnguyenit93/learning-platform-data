# Đánh giá phân vị độ trễ và tỷ lệ vượt ngưỡng từ histogram

Histogram là một cách ghi nhận phân phối độ trễ của nhiều request mà vẫn có thể tổng hợp giữa các instance. Từ dữ liệu histogram, đội vận hành có thể trả lời hai câu hỏi khác nhau: phân vị độ trễ như p95/p99 đang ở mức nào, và bao nhiêu phần trăm request vượt một ngưỡng thời gian cụ thể. Hai phép đo này bổ trợ nhau khi thiết kế cảnh báo: percentile giúp quan sát tail latency, còn tỷ lệ vượt ngưỡng cho biết trực tiếp phần traffic không đáp ứng mục tiêu trải nghiệm hoặc SLO.

Trong **DEVOPS_ALERTING_STRATEGY**, truy vấn histogram cần phản ánh đúng sức khỏe dịch vụ và mức ảnh hưởng tới người dùng. Bài này hướng dẫn đọc cấu trúc histogram, viết PromQL cho classic và native histogram, tổng hợp đúng giữa các replica, tính tỷ lệ request chậm, tạo recording/alert rule và kiểm thử kết quả.

## 1. Histogram ghi nhận độ trễ như thế nào

Histogram chia miền giá trị quan sát thành các bucket. Với độ trễ request, mỗi bucket đại diện cho một giới hạn thời gian. Khi một request kết thúc, histogram cập nhật các bucket tương ứng, số lượng quan sát và tổng thời gian.

Với Prometheus classic histogram, các chuỗi metric thường có dạng:

| Metric | Ý nghĩa |
|---|---|
| http_request_duration_seconds_bucket | Bộ đếm tích lũy số request có duration nhỏ hơn hoặc bằng giới hạn bucket trong nhãn le |
| http_request_duration_seconds_count | Tổng số request được quan sát |
| http_request_duration_seconds_sum | Tổng thời gian của các request được quan sát |

Ví dụ, histogram có các bucket 0,1; 0,2; 0,3; 0,5; 1,0 và +Inf giây. Giá trị bucket là tích lũy, vì vậy bucket 0,3 bao gồm tất cả request có độ trễ không quá 0,3 giây, kể cả các request đã nằm trong bucket 0,1 và 0,2.

Giả sử một khoảng thời gian có dữ liệu như sau:

| Giới hạn bucket | Số lượng tích lũy |
|---:|---:|
| 0,1 giây | 200 |
| 0,2 giây | 650 |
| 0,3 giây | 900 |
| 0,5 giây | 970 |
| 1,0 giây | 995 |
| +Inf | 1.000 |

Tổng số request là 1.000. Có 900 request hoàn tất trong không quá 0,3 giây, tức 90%. Có 100 request vượt 0,3 giây, tức 10%. Số request nằm trong khoảng lớn hơn 0,3 giây đến 0,5 giây là 970 trừ 900, bằng 70 request.

Bucket tích lũy giúp tính tỷ lệ vượt một ranh giới có sẵn trực tiếp. Chênh lệch giữa hai bucket giúp ước lượng số request trong một khoảng. Không được cộng các bucket tích lũy với nhau để tính tổng, vì một request được tính trong nhiều bucket.

### Histogram và đơn vị đo

Tên metric ví dụ có hậu tố seconds, vì vậy các giới hạn bucket cũng phải dùng giây. Nếu ứng dụng ghi duration bằng milliseconds nhưng truy vấn lại so sánh với 0,3, kết quả sẽ sai nhiều bậc độ lớn. Cần xác nhận đơn vị ngay từ instrumentation và giữ thống nhất trong dashboard, SLI và alert.

Histogram phải có bucket +Inf hoặc metric count tương ứng để biểu thị tổng số quan sát. Với classic histogram Prometheus, bucket +Inf thường có cùng số đếm với _count. Dù dùng cách nào, tử số và mẫu số phải đại diện cho cùng tập request.

## 2. Phân vị p50, p95 và p99

Phân vị thứ q là giá trị mà khoảng q phần trăm quan sát có giá trị nhỏ hơn hoặc bằng nó. Ví dụ:

- p50 là trung vị: một nửa request có độ trễ không vượt quá giá trị này.
- p95: khoảng 95% request có độ trễ không vượt quá giá trị này.
- p99: khoảng 99% request có độ trễ không vượt quá giá trị này.

p50 phản ánh trải nghiệm điển hình. p95 và p99 giúp quan sát phần đuôi phân phối, nơi một nhóm request nhỏ có thể chậm đáng kể dù median vẫn tốt. Không có một percentile duy nhất phù hợp cho mọi dịch vụ; chọn percentile theo mục tiêu trải nghiệm và lượng request.

### Truy vấn p95 từ classic histogram

Với classic histogram, dùng histogram_quantile cùng bucket đã được tổng hợp theo nhãn bucket và các chiều cần phân tích. Ví dụ p95 theo dịch vụ trong 5 phút:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Tương tự, p99:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Nếu cần phân tích theo route hoặc region, giữ các nhãn đó trong phép tổng hợp:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, route, region) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Giữ quá nhiều nhãn có thể tạo nhiều chuỗi và làm dashboard khó đọc. Chỉ giữ những chiều giúp phân biệt hành động hoặc chủ sở hữu, chẳng hạn service, route quan trọng, region hoặc workload. Không đưa user ID, request ID hay URL động vào nhãn.

### Cách Prometheus ước lượng quantile

Với classic histogram, histogram_quantile không biết chính xác thời gian của từng request. Hàm ước lượng quantile dựa trên số quan sát tích lũy trong bucket và nội suy trong bucket chứa quantile. Độ chính xác phụ thuộc vào cách đặt bucket. Nếu p95 nằm trong bucket rất rộng, kết quả có thể kém chính xác.

Bucket +Inf giúp xác định tổng quan sát nhưng không cung cấp giới hạn trên hữu hạn để nội suy. Nếu quantile rơi vào bucket +Inf, Prometheus xử lý theo quy tắc riêng của hàm; trong thực tế, cần có các bucket hữu hạn bao phủ vùng độ trễ quan trọng và không để phần lớn tail chỉ rơi vào +Inf.

Đối với SLO có ngưỡng cố định, ví dụ 300 ms, bucket chính xác tại 0,3 giây giúp tính tỷ lệ request đạt mục tiêu rõ ràng hơn là suy ra tỷ lệ từ một percentile được nội suy.

## 3. Tổng hợp histogram giữa nhiều instance

Khi dịch vụ chạy nhiều replica, mỗi replica có histogram riêng. Muốn tính percentile hoặc tỷ lệ toàn dịch vụ, cần tổng hợp số lượng quan sát trước khi tính kết quả.

Đúng cách cho classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Sai lầm thường gặp là tính p95 riêng từng instance rồi lấy trung bình các p95. Trung bình percentile của các instance không bằng percentile của toàn bộ request, đặc biệt khi các instance xử lý lượng traffic khác nhau.

Ví dụ, instance A xử lý 9.000 request với p95 200 ms; instance B xử lý 1.000 request với p95 1 giây. Trung bình số học hai p95 là 600 ms, nhưng không phải p95 của toàn dịch vụ. Cần cộng bucket của cả hai instance rồi mới gọi histogram_quantile.

### Vì sao dùng rate trước sum

Các bucket classic histogram là counter tích lũy. Counter có thể reset khi process restart. Dùng rate trên từng chuỗi trước khi sum giúp Prometheus xử lý counter reset cho từng instance trước khi tổng hợp:

~~~promql
sum by (le, service) (
  rate(http_request_duration_seconds_bucket[5m])
)
~~~

Không nên sum counter giữa các instance trước rồi mới rate nếu các instance có thể khởi động lại độc lập. Quy tắc thực hành là rate/increase từng chuỗi counter trước, sau đó mới tổng hợp.

## 4. Tính tỷ lệ request vượt ngưỡng từ bucket

Giả sử SLO yêu cầu 99% request hoàn tất trong không quá 300 ms. Nếu histogram có bucket tại 0,3 giây, tỷ lệ request đạt mục tiêu được tính bằng:

\[
\text{Good ratio} = \frac{\text{request trong bucket } le=0.3}{\text{tổng request}}
\]

Tỷ lệ request vượt ngưỡng là:

\[
\text{Slow ratio} = 1 - \text{Good ratio}
\]

PromQL cho tỷ lệ vượt 300 ms theo dịch vụ trong 5 phút:

~~~promql
1 - (
  sum by (service) (
    rate(http_request_duration_seconds_bucket{
      le="0.3", environment="production"
    }[5m])
  )
  /
  sum by (service) (
    rate(http_request_duration_seconds_count{
      environment="production"
    }[5m])
  )
)
~~~

Có thể dùng bucket +Inf làm mẫu số thay cho _count:

~~~promql
1 - (
  sum by (service) (
    rate(http_request_duration_seconds_bucket{
      le="0.3", environment="production"
    }[5m])
  )
  /
  sum by (service) (
    rate(http_request_duration_seconds_bucket{
      le="+Inf", environment="production"
    }[5m])
  )
)
~~~

Hai cách phải cho kết quả tương đương khi metric được instrument đúng. Chọn một cách nhất quán trong recording rule và dashboard.

### Tính số request vượt ngưỡng

Nếu cần số request chậm thay vì tỷ lệ, lấy tổng rate của tất cả request trừ rate của bucket đạt ngưỡng:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_count{
    environment="production"
  }[5m])
)
-
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    le="0.3", environment="production"
  }[5m])
)
~~~

Kết quả có đơn vị request mỗi giây. Dùng increase trên cửa sổ cố định nếu cần số lượng request chậm trong cả cửa sổ:

~~~promql
sum by (service) (
  increase(http_request_duration_seconds_count{
    environment="production"
  }[5m])
)
-
sum by (service) (
  increase(http_request_duration_seconds_bucket{
    le="0.3", environment="production"
  }[5m])
)
~~~

Tỷ lệ cho biết mức độ vi phạm tương đối; số lượng request chậm cho biết quy mô ảnh hưởng tuyệt đối. Hai số liệu nên được xem cùng nhau khi quyết định severity.

## 5. Khi không có bucket đúng tại ngưỡng

Nếu SLO đặt ngưỡng 300 ms nhưng histogram chỉ có bucket 0,25 và 0,5 giây, không thể tính chính xác số request vượt 300 ms chỉ bằng phép lấy một bucket. Bucket 0,25 bỏ sót các request trong khoảng 250–300 ms; bucket 0,5 lại tính các request từ 300–500 ms vào phía đạt mục tiêu nếu dùng nhầm.

Các lựa chọn:

1. Bổ sung bucket tại đúng ngưỡng SLO, ví dụ 0,3 giây, rồi triển khai instrumentation.
2. Nếu không thể thay đổi histogram ngay, dùng hàm ước lượng fraction phù hợp với loại histogram và phiên bản Prometheus đã triển khai, đồng thời ghi rõ sai số nội suy.
3. Tạm thời dùng percentile để quan sát xu hướng, nhưng không tuyên bố tỷ lệ đạt SLO là chính xác khi chưa có dữ liệu đủ độ phân giải.

Với classic histogram, Prometheus có hàm histogram_fraction để ước lượng phần quan sát trong một khoảng. Cách dùng và độ chính xác phụ thuộc ranh giới bucket; nếu ranh giới không khớp bucket, hàm nội suy và kết quả chỉ là ước lượng:

~~~promql
histogram_fraction(
  0.3,
  +Inf,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Cú pháp này minh họa cho native histogram. Với classic histogram dạng chuỗi _bucket, cần truyền các bucket theo dạng mà phiên bản Prometheus hỗ trợ; không sao chép truy vấn giữa classic và native histogram khi chưa kiểm tra tài liệu và kiểu dữ liệu thực tế. Khi cần SLI chính xác tại một ranh giới, bucket tại đúng ngưỡng vẫn là cách rõ ràng nhất.

## 6. Native histogram và classic histogram

Prometheus hỗ trợ classic histogram dưới dạng nhiều time series và native histogram dưới dạng một sample histogram. Cách tổng hợp và truy vấn có khác biệt.

| Đặc điểm | Classic histogram | Native histogram |
|---|---|---|
| Lưu trữ | Nhiều chuỗi _bucket, _count, _sum | Một sample histogram |
| Bucket | Ranh giới bucket tĩnh, thường cấu hình trước | Có cấu trúc bucket linh hoạt theo schema |
| Tổng hợp | Giữ nhãn le khi sum bucket | Có thể sum histogram theo nhãn cần giữ |
| Quantile | histogram_quantile trên bucket đã tổng hợp | histogram_quantile trên native histogram đã tổng hợp |
| Chi phí chuỗi | Có thể tăng theo số bucket và nhãn | Có thể giảm số chuỗi, nhưng cần hỗ trợ tương thích trong pipeline |

Ví dụ p95 với native histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds{
      environment="production"
    }[5m])
  )
)
~~~

Ở đây metric không có hậu tố _bucket vì sample là native histogram. Truy vấn này chỉ phù hợp khi metric nguồn thực sự là native histogram và toàn bộ đường thu thập, lưu trữ, recording rule, dashboard hỗ trợ kiểu dữ liệu đó.

Không trộn mẫu classic và native một cách vô tình trong cùng phép tổng hợp. Trước khi chuyển đổi, kiểm tra phiên bản Prometheus, remote write/read, hệ thống lưu trữ dài hạn và công cụ dashboard có giữ nguyên histogram sample hay không.

## 7. Recording rule cho percentile và slow ratio

Recording rule giúp chuẩn hóa cách tính, tránh lặp biểu thức và giảm tải cho dashboard hoặc alert đánh giá thường xuyên. Ví dụ dưới đây tạo p95 và tỷ lệ request vượt 300 ms theo service.

~~~yaml
groups:
  - name: http-latency-recording
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (le, service) (
              rate(http_request_duration_seconds_bucket{
                environment="production"
              }[5m])
            )
          )
      - record: service:http_request_duration_seconds:p99_5m
        expr: |
          histogram_quantile(
            0.99,
            sum by (le, service) (
              rate(http_request_duration_seconds_bucket{
                environment="production"
              }[5m])
            )
          )
      - record: service:http_request_slow_ratio:rate5m
        expr: |
          1 - (
            sum by (service) (
              rate(http_request_duration_seconds_bucket{
                le="0.3", environment="production"
              }[5m])
            )
            /
            sum by (service) (
              rate(http_request_duration_seconds_count{
                environment="production"
              }[5m])
            )
          )
~~~

Tên metric, label, bucket và cửa sổ trong ví dụ phải được thay bằng cấu hình thật. Nếu các dịch vụ có latency objective khác nhau, không dùng chung bucket 0,3 giây cho tất cả. Có thể ghi recording rule theo service/route hoặc tách nhóm SLO có cùng ranh giới thời gian.

Recording rule nên được kiểm tra với các truy vấn gốc để bảo đảm kết quả tương đương. Khi đổi bucket hoặc định nghĩa request, cần cập nhật dashboard, alert và kiểm thử cùng lúc.

## 8. Tạo alert từ percentile và tỷ lệ vượt ngưỡng

Percentile alert hữu ích khi đội vận hành muốn phát hiện tail latency tăng cao. Tỷ lệ vượt ngưỡng phù hợp khi cần gắn trực tiếp với SLO. Ví dụ rule cảnh báo p95 vượt 300 ms liên tục:

~~~yaml
groups:
  - name: http-latency-alerts
    rules:
      - alert: HttpRequestP95High
        expr: service:http_request_duration_seconds:p95_5m > 0.3
        for: 5m
        labels:
          severity: ticket
          team: platform
        annotations:
          summary: "p95 latency cao trên {{ $labels.service }}"
          description: "p95 vượt 300 ms liên tục trong thời gian xác nhận."
          runbook_url: "https://runbooks.example/http/latency"
~~~

Ví dụ cảnh báo khi tỷ lệ request vượt 300 ms lớn hơn 1%:

~~~yaml
groups:
  - name: http-slo-alerts
    rules:
      - alert: HttpRequestSlowRatioHigh
        expr: service:http_request_slow_ratio:rate5m > 0.01
        for: 5m
        labels:
          severity: page
          team: platform
        annotations:
          summary: "Tỷ lệ request chậm vượt mục tiêu trên {{ $labels.service }}"
          description: "Hơn 1% request vượt 300 ms trong cửa sổ 5 phút."
          runbook_url: "https://runbooks.example/http/latency"
~~~

Các ngưỡng 300 ms, 1% và thời gian for chỉ là ví dụ. Nếu SLO là 99% request dưới 300 ms trong cửa sổ 30 ngày, một cửa sổ 5 phút vượt 1% chỉ cho biết tốc độ vi phạm ngắn hạn; chưa tự động có nghĩa error budget dài hạn đã cạn. Có thể bổ sung burn-rate alert nhiều cửa sổ để quyết định page theo tốc độ tiêu thụ budget.

Không nên dùng cả p95 và slow ratio như hai page độc lập nếu chúng phản ánh cùng một tác động. Có thể dùng percentile trên dashboard hoặc ticket để chẩn đoán, và dùng slow ratio/burn rate làm alert chính gắn với SLO.

## 9. Xử lý traffic thấp và dữ liệu không đủ

Histogram cần đủ quan sát để percentile và tỷ lệ có ý nghĩa. Với một dịch vụ chỉ nhận hai request trong 5 phút, một request chậm có thể khiến slow ratio thành 50%; p99 cũng không ổn định. Ngược lại, không có request không đồng nghĩa latency bằng 0 hoặc mọi request đều đạt mục tiêu.

Các biện pháp:

- Hiển thị request volume cùng percentile và slow ratio.
- Dùng điều kiện số lượng request tối thiểu cho cửa sổ ngắn.
- Dùng cửa sổ dài hơn cho dịch vụ ít traffic.
- Tách SLO theo route hoặc workload có đặc tính khác nhau.
- Dùng synthetic check cho hành trình quan trọng khi traffic thực tế không đều.
- Có alert riêng cho no traffic, scrape failure, histogram missing và dữ liệu stale.

Ví dụ điều kiện volume tối thiểu trong PromQL:

~~~promql
(
  service:http_request_slow_ratio:rate5m > 0.01
)
and on (service)
(
  sum by (service) (
    increase(http_request_duration_seconds_count{
      environment="production"
    }[5m])
  ) > 100
)
~~~

Ngưỡng 100 request trong 5 phút là minh họa, phải dựa vào traffic nền và mức ảnh hưởng. Không được diễn giải phép chia không có mẫu số thành tỷ lệ 0% bad. Nếu không có quan sát, cần biểu thị trạng thái no data và kiểm tra liệu dịch vụ có đáng lẽ phải có traffic hay không.

## 10. Phân đoạn truy vấn để tìm nơi gây chậm

Percentile toàn dịch vụ cho biết vấn đề tổng thể nhưng chưa chắc chỉ ra route hoặc region nào gây ra. Khi điều tra, có thể giữ thêm các nhãn phân đoạn:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, route, region) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Có thể so sánh slow ratio theo route:

~~~promql
1 - (
  sum by (service, route) (
    rate(http_request_duration_seconds_bucket{
      le="0.3", environment="production"
    }[5m])
  )
  /
  sum by (service, route) (
    rate(http_request_duration_seconds_count{
      environment="production"
    }[5m])
  )
)
~~~

Khi thêm chiều phân đoạn, cần giữ nguyên nhãn đó ở cả tử số và mẫu số. Nếu một phía tổng hợp theo route còn phía kia chỉ theo service, phép chia có thể ghép sai hoặc tạo kết quả không mong muốn.

Không nên giữ mọi nhãn chỉ vì có sẵn. Ưu tiên service, route đã chuẩn hóa, region, version hoặc workload khi chúng giúp định vị nguyên nhân và owner. Tránh nhãn không giới hạn như path có ID động, user ID, session ID hoặc request ID.

## 11. Các lỗi truy vấn thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Cộng các bucket tích lũy với nhau | Đếm trùng request | Dùng đúng bucket ranh giới hoặc hiệu hai bucket |
| Tính quantile từng instance rồi lấy trung bình | Percentile toàn dịch vụ sai | Sum bucket theo le và nhãn cần giữ rồi mới gọi histogram_quantile |
| Sum counter trước rate | Có thể che counter reset giữa các instance | Rate từng chuỗi trước khi sum |
| Thiếu bucket tại ngưỡng SLO | Không tính được tỷ lệ chính xác | Thêm bucket đúng ranh giới hoặc dùng ước lượng có ghi rõ sai số |
| Dùng sai đơn vị | Ngưỡng và kết quả lệch nhiều bậc độ lớn | Chuẩn hóa seconds/milliseconds |
| Tử số và mẫu số khác bộ lọc | Tỷ lệ không còn ý nghĩa | Dùng cùng tập request và cùng nhãn |
| Dùng p99 cho dịch vụ ít request | Kết quả không ổn định | Xem volume, cửa sổ dài và synthetic check |
| Coi no data là 0% slow | Bỏ sót mất telemetry hoặc không có traffic | Alert no data riêng và xác định kỳ vọng traffic |
| Giữ nhãn cardinality cao | Tăng chi phí và khó vận hành | Chuẩn hóa nhãn và giới hạn chiều phân đoạn |

## 12. Kiểm thử truy vấn histogram

Trước khi đưa query vào alert, cần kiểm tra bằng dữ liệu có kết quả biết trước và đối chiếu với dashboard hoặc log mẫu.

| Bộ dữ liệu | Bucket ≤ 300 ms | Tổng request | Good ratio | Slow ratio |
|---|---:|---:|---:|---:|
| A | 990 | 1.000 | 99% | 1% |
| B | 950 | 1.000 | 95% | 5% |
| C | 1.000 | 1.000 | 100% | 0% |
| D | 0 | 0 | Không xác định | Không xác định |

Bộ dữ liệu D không được trả về slow ratio bằng 0. Đây là trường hợp không có quan sát, cần xử lý theo chính sách no data.

Các kịch bản kiểm thử nên gồm:

1. Một instance có counter reset sau restart; rate và tổng hợp vẫn đúng.
2. Nhiều instance có lượng traffic khác nhau; kết quả tổng hợp được tính theo số request, không theo trung bình percentile.
3. Bucket tại ngưỡng SLO tồn tại và có giá trị tích lũy đúng.
4. Bucket tại ngưỡng bị thiếu; kiểm tra hệ thống không âm thầm coi kết quả là chính xác.
5. Traffic thấp hoặc không có traffic; alert không diễn giải NaN/no data thành trạng thái khỏe.
6. Một route chậm trong khi route khác bình thường; phân đoạn truy vấn nhận diện đúng route.
7. Slow ratio tăng rồi phục hồi; trạng thái alert chuyển firing/resolved đúng theo cửa sổ và for.
8. Histogram scrape bị gián đoạn; cảnh báo chất lượng telemetry phát hiện được.

Nên kiểm tra query trực tiếp trong Prometheus hoặc công cụ truy vấn đang dùng trước khi đưa vào rule. Ghi lại metric nguồn, nhãn, đơn vị, bucket, cửa sổ và kết quả mong đợi để người review có thể tái hiện.

## 13. Checklist trước khi đưa query vào vận hành

- [ ] Metric là classic histogram hay native histogram đã được xác định.
- [ ] Đơn vị độ trễ được thống nhất và khớp với ngưỡng truy vấn.
- [ ] Bucket bao phủ vùng latency quan trọng và có bucket đúng tại ngưỡng SLO nếu cần tỷ lệ chính xác.
- [ ] Query p50/p95/p99 giữ nhãn le khi tổng hợp classic histogram.
- [ ] Rate được áp dụng trước sum trên từng chuỗi counter.
- [ ] Không lấy trung bình percentile giữa các instance.
- [ ] Tử số và mẫu số dùng cùng tập request, bộ lọc và nhãn.
- [ ] Slow ratio được tính từ bucket đạt mục tiêu và tổng count.
- [ ] Traffic thấp, no data, scrape failure và histogram missing có cách xử lý riêng.
- [ ] Phân đoạn theo route/region chỉ giữ các nhãn cần cho điều tra và routing.
- [ ] Recording rule và alert rule đã được kiểm tra bằng dữ liệu mẫu.
- [ ] Runbook và owner của alert đã được xác định.

Histogram cho phép nhìn thấy cả tail latency lẫn tỷ lệ request vượt ngưỡng. Khi hiểu bucket tích lũy, tổng hợp đúng giữa instance và phân biệt percentile với tỷ lệ good/bad, đội vận hành có thể xây truy vấn phản ánh đúng trải nghiệm người dùng, đặt alert gắn với SLO và cung cấp dữ liệu đủ rõ để người trực tìm ra nơi cần xử lý.
