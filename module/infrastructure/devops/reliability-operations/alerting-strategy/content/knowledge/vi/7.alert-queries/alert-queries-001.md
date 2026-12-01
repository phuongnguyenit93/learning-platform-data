# Phân biệt counter, gauge và histogram khi xây dựng điều kiện

Trong Prometheus, kiểu metric quyết định cách diễn giải dữ liệu và phép toán phù hợp khi viết truy vấn cảnh báo. Counter biểu diễn một tổng tích lũy chỉ tăng; gauge biểu diễn một giá trị có thể tăng hoặc giảm; histogram phân phối các quan sát vào những bucket để mô tả độ trễ, kích thước hoặc một đại lượng liên tục khác. Dùng sai phép toán có thể tạo cảnh báo sai, bỏ sót sự cố hoặc làm mất ý nghĩa thống kê của dữ liệu.

Khi xây dựng alert rule, hãy bắt đầu bằng câu hỏi metric đang đo điều gì và thay đổi của nó có ý nghĩa ra sao. Sau đó mới chọn hàm PromQL, cửa sổ đánh giá, cách tổng hợp và ngưỡng. Một truy vấn đúng cú pháp vẫn có thể sai về mặt vận hành nếu coi counter như gauge, cộng các phân vị histogram hoặc tổng hợp mất nhãn cần định tuyến.

Sau bài học này, bạn có thể:

- Nhận diện counter, gauge và histogram từ tên metric, HELP/TYPE và cách giá trị thay đổi.
- Chọn rate(), increase(), các hàm over_time() và histogram_quantile() đúng với loại metric.
- Viết điều kiện cảnh báo cho tốc độ lỗi, mức sử dụng tài nguyên, độ trễ và tỷ lệ request đáp ứng ngưỡng.
- Tổng hợp dữ liệu mà vẫn giữ các nhãn cần thiết cho service, cluster, region và routing.
- Tránh các lỗi phổ biến như rate sau khi sum, cộng p95 giữa instance hoặc nhầm bucket histogram với giá trị gauge.
- Kiểm tra truy vấn bằng dữ liệu thực tế và tình huống biên trước khi đưa vào production.

## 1. Xác định loại metric trước khi viết truy vấn

Prometheus lưu time series gồm tên metric, tập labels và các mẫu theo thời gian. Kiểu metric mô tả cách diễn giải chuỗi giá trị; nó không chỉ là nhãn trang trí.

| Loại | Ý nghĩa | Hình dạng giá trị thường thấy | Câu hỏi vận hành |
|---|---|---|---|
| Counter | Tổng tích lũy, chỉ tăng hoặc reset về 0 khi process khởi động lại. | 120, 145, 190, 0, 8, 17. | Có bao nhiêu sự kiện xảy ra trong một khoảng, hoặc tốc độ sự kiện là bao nhiêu? |
| Gauge | Giá trị hiện tại, có thể tăng hoặc giảm. | 12, 15, 9, 21, 7. | Hiện tại đang có bao nhiêu tài nguyên, công việc hoặc mức sử dụng? |
| Histogram | Phân phối các quan sát theo bucket; đồng thời có tổng và số lượng quan sát. | Bucket tích lũy, sum và count. | Độ trễ hoặc kích thước phân phối ra sao; bao nhiêu quan sát nằm dưới một giới hạn? |

Với Prometheus client libraries, endpoint metrics thường công bố metadata TYPE. Có thể kiểm tra qua trang metrics hoặc lệnh query metadata của Prometheus. Tên metric cũng gợi ý nhưng không thay thế việc xác minh định nghĩa.

Ví dụ:

- http_requests_total thường là counter vì mỗi request mới làm tổng số request tăng.
- process_resident_memory_bytes thường là gauge vì lượng RAM hiện tại có thể tăng hoặc giảm.
- http_request_duration_seconds thường là histogram vì mỗi request tạo một quan sát thời gian phản hồi.

Tên metric có hậu tố total thường gợi ý counter, nhưng cần đọc HELP/TYPE và tài liệu instrumentation. Đừng suy ra kiểu chỉ từ tên.

## 2. Counter: truy vấn tốc độ và số lượng sự kiện

Counter tích lũy số lần một sự kiện xảy ra kể từ khi process hoặc exporter khởi động. Giá trị counter không phải là tốc độ. Nếu http_requests_total bằng 50.000, điều đó chỉ cho biết tổng request được ghi nhận kể từ lần reset gần nhất theo phạm vi của series đó.

Để cảnh báo, thường cần biết counter tăng nhanh đến đâu hoặc tăng bao nhiêu trong một khoảng thời gian.

### rate(): tốc độ trung bình mỗi giây

rate() tính tốc độ tăng trung bình mỗi giây của counter trong range vector. Ví dụ:

~~~promql
rate(http_requests_total[5m])
~~~

Kết quả là tốc độ request mỗi giây trong cửa sổ 5 phút, cho từng series. Hàm rate() xử lý counter reset bằng cách nhận diện giá trị giảm giữa các mẫu. Nó cũng ngoại suy theo ranh giới cửa sổ, vì vậy kết quả là ước lượng tốc độ dựa trên các mẫu quan sát.

Để tính tỷ lệ request lỗi 5xx:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
~~~

Tử số là tốc độ request 5xx; mẫu số là tốc độ tất cả request trong cùng phạm vi. Kết quả là error ratio trong cửa sổ, không phải phần trăm nếu chưa nhân 100. Khi so với ngưỡng 2%, có thể so trực tiếp với 0.02.

### increase(): số sự kiện tăng trong cửa sổ

increase() ước lượng counter đã tăng bao nhiêu trong khoảng:

~~~promql
increase(http_requests_total[1h])
~~~

Kết quả gần với số request được ghi nhận trong một giờ. Do cơ chế ngoại suy của Prometheus, kết quả có thể là số thập phân dù counter gốc chỉ tăng theo số nguyên. Dùng increase() khi câu hỏi là “bao nhiêu sự kiện trong khoảng này”; dùng rate() khi câu hỏi là “tốc độ mỗi giây”.

### Luôn áp dụng rate trước khi tổng hợp

Khi có nhiều instance, nên tính rate trên từng series trước rồi mới sum:

~~~promql
sum by (service, cluster) (
  rate(http_requests_total[5m])
)
~~~

Thứ tự này giúp Prometheus nhận diện reset của từng counter riêng lẻ trước khi cộng. Nếu cộng counter trước rồi mới rate:

~~~promql
rate(
  (sum by (service, cluster) (http_requests_total))[5m:]
)
~~~

việc reset của một instance có thể bị che bởi mức tăng ở instance khác, làm tốc độ tính ra sai. Đây là lý do quan trọng để dùng rate() hoặc increase() trên từng series trước phép aggregation.

### Chọn cửa sổ rate

- Cửa sổ ngắn phản ứng nhanh nhưng nhạy với traffic thấp, scrape interval và dao động ngắn.
- Cửa sổ dài ổn định hơn nhưng có thể làm chậm phát hiện hoặc giữ dấu vết của một đợt lỗi đã kết thúc.
- Range thường cần đủ nhiều mẫu scrape để tính độ dốc đáng tin cậy. Cửa sổ quá ngắn so với scrape interval có thể không có đủ dữ liệu.

Đối với cảnh báo, rate() thường phù hợp hơn irate(). irate() dùng hai mẫu gần nhất và phản ứng rất nhanh với biến động tức thời, hữu ích cho một số biểu đồ nhưng dễ tạo nhiễu nếu dùng làm điều kiện page. Hãy chọn cửa sổ theo traffic, chu kỳ scrape và thời gian phản ứng.

### Ví dụ: cảnh báo tốc độ lỗi

~~~promql
(
  sum by (service, cluster) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  /
  sum by (service, cluster) (
    rate(http_requests_total[5m])
  )
) > 0.02
~~~

Điều kiện này phát hiện tỷ lệ lỗi vượt 2% theo service và cluster. Trong rule thật, cần cân nhắc traffic tối thiểu, thời gian duy trì, nhãn owner và trường hợp mẫu số bằng 0. Nếu không có request, phép chia có thể không tạo kết quả; điều đó không đồng nghĩa error ratio bằng 0.

## 3. Gauge: truy vấn giá trị hiện tại và xu hướng

Gauge biểu diễn một giá trị có thể tăng hoặc giảm. Các ví dụ phổ biến:

- Số request đang xử lý.
- Độ sâu queue hiện tại.
- Dung lượng bộ nhớ đang dùng.
- Số connection đang mở.
- Nhiệt độ hoặc mức sử dụng CPU tại thời điểm đo.

Với gauge, thường truy vấn trực tiếp giá trị hiện tại:

~~~promql
process_resident_memory_bytes
~~~

Ví dụ cảnh báo mức sử dụng bộ nhớ trên 90% giới hạn container, giả sử hai metric đều có nhãn container và pod tương ứng:

~~~promql
container_memory_working_set_bytes
/
container_spec_memory_limit_bytes
> 0.9
~~~

Trong môi trường thật, cần lọc container không có memory limit hoặc có denominator bằng 0, loại series không đại diện cho workload cần theo dõi và giữ nhãn cần định tuyến. Nếu metric limit không có trong phiên bản kubelet/cAdvisor đang dùng, hãy chọn nguồn capacity tương đương và xác minh đơn vị.

### Hàm theo thời gian cho gauge

Các hàm over_time() tóm tắt giá trị gauge trong một cửa sổ:

| Hàm | Ý nghĩa | Ví dụ sử dụng |
|---|---|---|
| avg_over_time() | Trung bình các mẫu trong cửa sổ. | Mức sử dụng CPU trung bình 10 phút. |
| max_over_time() | Giá trị lớn nhất trong cửa sổ. | Phát hiện memory spike hoặc queue depth đỉnh. |
| min_over_time() | Giá trị nhỏ nhất trong cửa sổ. | Phát hiện số worker khả dụng tụt thấp. |
| last_over_time() | Mẫu gần nhất trong cửa sổ. | Lấy giá trị cuối còn hiện diện trong range. |
| deriv() | Độ dốc tuyến tính mỗi giây từ các mẫu gauge. | Ước lượng memory đang tăng nhanh hay giảm. |
| predict_linear() | Ngoại suy tuyến tính từ xu hướng gauge. | Ước lượng dung lượng đĩa có thể cạn trong tương lai gần. |

Ví dụ phát hiện queue depth liên tục ở mức cao:

~~~promql
min_over_time(checkout_queue_depth[10m]) > 1000
~~~

Điều kiện này chỉ đúng nếu mọi mẫu trong cửa sổ 10 phút đều lớn hơn 1000. Nó mạnh hơn việc chỉ kiểm tra giá trị hiện tại, nhưng có thể bỏ lỡ một đợt tăng ngắn có tác động lớn. Nếu mục tiêu là phát hiện đỉnh, dùng max_over_time(); nếu cần xác nhận tình trạng vẫn đang kéo dài, min_over_time() có thể phù hợp.

Ví dụ dự báo dung lượng filesystem:

~~~promql
predict_linear(node_filesystem_avail_bytes[6h], 4 * 3600) < 0
~~~

Biểu thức dự báo dung lượng khả dụng sẽ xuống dưới 0 trong 4 giờ tới nếu xu hướng tuyến tính 6 giờ gần nhất tiếp tục. Đây là ước lượng, không phải cam kết dự báo. Cần loại filesystem ảo, tmpfs hoặc mount không liên quan; xem tốc độ ghi theo chu kỳ; và kết hợp với ngưỡng dung lượng còn lại để tránh cảnh báo sai khi xu hướng vừa thay đổi.

### Không dùng rate() cho gauge

rate() và increase() được thiết kế cho counter. Áp dụng chúng lên gauge có thể tạo kết quả khó diễn giải, đặc biệt khi gauge giảm. Với gauge, dùng giá trị trực tiếp, over_time(), deriv() hoặc predict_linear() tùy câu hỏi.

Ví dụ, số connection đang mở là gauge. Alert hợp lý có thể là:

~~~promql
max by (service, instance) (db_connections_active)
/
max by (service, instance) (db_connections_limit)
> 0.85
~~~

Nếu muốn cảnh báo tình trạng kéo dài, có thể dùng avg_over_time() hoặc min_over_time() tùy ý nghĩa cần kiểm tra. Tránh tổng hợp numerator và denominator bằng max một cách máy móc nếu các series không có cùng phạm vi hoặc nhãn.

## 4. Histogram: hiểu phân phối thay vì một giá trị đơn

Histogram ghi nhận nhiều quan sát, chẳng hạn request duration, payload size hoặc thời gian xử lý job. Với classic histogram trong Prometheus, client thường xuất ra ba họ series:

- metric_bucket: số quan sát có giá trị nhỏ hơn hoặc bằng giới hạn bucket.
- metric_sum: tổng tất cả giá trị quan sát.
- metric_count: tổng số quan sát.

Ví dụ với http_request_duration_seconds:

- http_request_duration_seconds_bucket{le="0.1"} là số request có thời gian không quá 0,1 giây.
- http_request_duration_seconds_bucket{le="0.5"} là số request có thời gian không quá 0,5 giây.
- http_request_duration_seconds_bucket{le="+Inf"} là tổng số quan sát.
- http_request_duration_seconds_sum là tổng thời gian của các request.
- http_request_duration_seconds_count là số request đã quan sát.

Các bucket classic là bucket tích lũy. Bucket le="0.5" đã bao gồm các quan sát nằm trong bucket le="0.1". Không cộng các bucket với nhau để tính tổng request.

### Tính trung bình từ sum và count

Trung bình thời gian phản hồi trong cửa sổ 5 phút:

~~~promql
sum by (service, cluster) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service, cluster) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Đây là giá trị trung bình của các quan sát trong cửa sổ. Trung bình có thể che khuất đuôi phân phối: phần lớn request rất nhanh có thể làm average thấp dù một nhóm nhỏ request cực chậm.

### Tính phân vị bằng histogram_quantile()

Với classic histogram, histogram_quantile() cần các bucket đã được tính tốc độ và giữ lại nhãn le:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, cluster, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Truy vấn ước lượng p95 request duration theo service và cluster. Không loại nhãn le trước khi gọi histogram_quantile(), vì hàm cần giới hạn bucket để nội suy phân vị. Các bucket cần được cấu hình đủ phù hợp với vùng latency mà tổ chức quan tâm; nếu bucket quá thưa, độ chính xác của ước lượng phân vị giảm.

Không tính p95 riêng từng instance rồi lấy trung bình để ra p95 toàn service. Phân vị không phải đại lượng cộng được; hãy tổng hợp bucket counts trước rồi mới tính phân vị trên phân phối tổng hợp. Tương tự, không cộng trực tiếp các p95 của từng pod.

### Dùng histogram để kiểm tra ngưỡng SLO

Nếu SLI yêu cầu 99% request hoàn tất trong 300 ms, có thể tính tỷ lệ request nằm trong bucket không quá 0,3 giây:

~~~promql
sum by (service, cluster) (
  rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service, cluster) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Kết quả là tỷ lệ request có duration <= 0,3 giây, với điều kiện histogram có bucket le="0.3" và cùng định nghĩa sự kiện. Nếu mục tiêu là ít nhất 99% request dưới 300 ms, điều kiện suy giảm có thể là tỷ lệ này nhỏ hơn 0.99. Đây là cách đánh giá trực tiếp một ngưỡng latency; nó thường gắn với SLO rõ hơn một p95 đơn lẻ.

Tỷ lệ request vượt 300 ms có thể được tính bằng 1 trừ tỷ lệ trong bucket, miễn là numerator và denominator cùng phạm vi và dữ liệu đầy đủ.

### Native histogram

Prometheus cũng hỗ trợ native histogram trong các phiên bản và cấu hình phù hợp. Native histogram lưu cấu trúc phân phối trong một sample thay vì xuất nhiều series bucket classic. Với native histogram được hỗ trợ, PromQL có thể dùng histogram_quantile() trên rate của metric histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, cluster) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Cú pháp và khả năng hỗ trợ phụ thuộc phiên bản Prometheus, kiểu sample và cấu hình ingest. Không dùng cú pháp native histogram cho metric classic chỉ có các series _bucket, _sum và _count. Hãy xác minh loại histogram thực tế trước khi đưa rule vào production.

## 5. Chọn phép toán theo câu hỏi vận hành

| Câu hỏi | Loại metric thường gặp | Phép toán khởi đầu |
|---|---|---|
| Có bao nhiêu request lỗi mỗi giây? | Counter | rate() rồi sum theo nhãn cần giữ. |
| Có bao nhiêu job thất bại trong 1 giờ? | Counter | increase() rồi sum. |
| Hiện có bao nhiêu job đang chờ? | Gauge | Truy vấn trực tiếp hoặc max/avg theo phạm vi. |
| Queue có liên tục ở mức cao không? | Gauge | min_over_time() trong cửa sổ cần xác nhận. |
| Bộ nhớ đang tăng nhanh không? | Gauge | deriv() hoặc predict_linear() với cửa sổ phù hợp. |
| p95 latency hiện tại là bao nhiêu? | Histogram | rate() trên bucket rồi histogram_quantile(). |
| Bao nhiêu request hoàn tất dưới 300 ms? | Histogram | Rate của bucket le="0.3" chia rate của count. |
| Average latency là bao nhiêu? | Histogram | rate(_sum) chia rate(_count). |

Hãy viết câu hỏi trước khi viết PromQL. Cùng một metric có thể hỗ trợ nhiều truy vấn, nhưng mỗi truy vấn phải phục vụ một quyết định cụ thể.

## 6. Giữ đúng nhãn khi aggregation

Aggregation giảm số series nhưng có thể xóa thông tin cần cho routing, phân tích phạm vi hoặc inhibition.

Ví dụ:

~~~promql
sum by (service, cluster, region) (
  rate(http_requests_total[5m])
)
~~~

Giữ các nhãn service, cluster và region để alert có thể được định tuyến và nhóm theo phạm vi phù hợp. Nếu bỏ hết nhãn:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

chỉ còn một giá trị tổng thể. Sự cố của một region nhỏ có thể bị che bởi traffic bình thường ở các region khác.

Không giữ mọi nhãn một cách máy móc. Các nhãn có cardinality cao như user_id, request_id hoặc URL đầy đủ có thể tạo rất nhiều alert instance và làm tăng chi phí lưu trữ. Hãy giữ các chiều có ý nghĩa vận hành và đưa chi tiết truy vết vào logs hoặc traces.

Với histogram classic, nhãn le phải được giữ trong bước aggregation trước histogram_quantile(). Sau khi tính quantile, có thể giữ service, cluster, region theo nhu cầu.

## 7. Ví dụ alert rule theo từng loại metric

### Counter: tốc độ lỗi cao

~~~yaml
groups:
  - name: checkout-counter-alerts
    rules:
      - alert: CheckoutHigh5xxRate
        expr: |
          (
            sum by (service, cluster) (
              rate(http_requests_total{service="checkout", status=~"5.."}[5m])
            )
            /
            sum by (service, cluster) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.02
        for: 5m
        labels:
          team: checkout
          severity: page
        annotations:
          summary: "Tỷ lệ lỗi 5xx của checkout vượt 2%"
          description: "Kiểm tra tỷ lệ lỗi, traffic, dependency và phạm vi cluster."
~~~

Đây là rule minh họa. Cần kiểm tra metric có labels service và status như giả định, thêm chính sách traffic thấp/no data và bảo đảm owner labels được chuẩn hóa.

### Gauge: queue tồn đọng kéo dài

~~~yaml
groups:
  - name: checkout-gauge-alerts
    rules:
      - alert: CheckoutQueueBacklogHigh
        expr: min_over_time(checkout_queue_depth[10m]) > 1000
        for: 2m
        labels:
          team: checkout
          severity: ticket
        annotations:
          summary: "Queue checkout duy trì backlog cao"
          description: "Queue depth lớn hơn 1000 trong toàn bộ cửa sổ 10 phút."
~~~

Rule này chỉ phù hợp nếu metric queue depth là gauge được cập nhật liên tục và ngưỡng 1000 có ý nghĩa với throughput, queue age và thời hạn nghiệp vụ. Nếu queue depth tăng nhanh nhưng chưa duy trì đủ 10 phút, rule có thể phát hiện chậm; hãy cân nhắc một rule dựa trên tốc độ tăng hoặc tuổi thông điệp.

### Histogram: p95 latency cao

~~~yaml
groups:
  - name: checkout-histogram-alerts
    rules:
      - alert: CheckoutP95LatencyHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, cluster, le) (
              rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
            )
          ) > 0.5
        for: 10m
        labels:
          team: checkout
          severity: page
        annotations:
          summary: "p95 latency checkout vượt 500 ms"
          description: "Kiểm tra phân phối latency, lưu lượng và dependency theo cluster."
~~~

Rule này giả định classic histogram có bucket le và metric duration dùng đơn vị giây. Nếu cần cảnh báo theo SLO “99% dưới 300 ms”, tỷ lệ bucket dưới ngưỡng có thể phù hợp hơn p95 vì nó đo trực tiếp tỷ lệ good events đã định nghĩa.

## 8. Những lỗi PromQL thường gặp

- **Dùng counter thô làm ngưỡng:** tổng tích lũy thường tăng theo tuổi process và không thể hiện tốc độ sự kiện.
- **rate sau aggregation:** có thể che counter reset của từng instance. Hãy rate từng series rồi mới sum.
- **Dùng rate cho gauge:** kết quả không trả lời đúng câu hỏi về giá trị hiện tại.
- **Cộng các bucket histogram:** bucket classic là tích lũy, nên phép cộng sẽ đếm trùng quan sát.
- **Bỏ nhãn le quá sớm:** histogram_quantile() không còn dữ liệu bucket để tính phân vị.
- **Trung bình các quantile:** p95 của các instance không thể được cộng hoặc lấy trung bình để ra p95 tổng.
- **Quên đơn vị:** so sánh metric giây với ngưỡng mili giây tạo sai lệch 1.000 lần.
- **Mẫu số bằng 0 hoặc series biến mất:** phép chia có thể không trả kết quả; cần quy tắc no data riêng.
- **Giữ nhãn cardinality cao:** tạo nhiều series và alert instance không cần thiết.
- **Cửa sổ không phù hợp:** range quá ngắn có ít mẫu; range quá dài làm chậm phát hiện.

## 9. Quy trình kiểm tra truy vấn trước khi phát cảnh báo

1. **Xác minh metric:** kiểm tra TYPE, HELP, labels, đơn vị và cách instrumentation cập nhật.
2. **Chạy truy vấn từng phần:** xem numerator, denominator, rate hoặc bucket riêng trước khi kết hợp.
3. **Kiểm tra nhãn:** xác nhận aggregation giữ service, cluster, region và team cần thiết.
4. **Kiểm tra dữ liệu bình thường:** quan sát giá trị ở giờ thấp điểm, giờ cao điểm và các chu kỳ đã biết.
5. **Kiểm tra tình huống lỗi:** dùng dữ liệu lịch sử hoặc staging để xác nhận truy vấn vượt ngưỡng khi có vấn đề.
6. **Kiểm tra reset và thiếu mẫu:** thử counter reset, target biến mất, denominator bằng 0 và telemetry đến trễ.
7. **Kiểm tra độ trễ phát hiện:** xác định cửa sổ, for và scrape interval làm alert firing sau bao lâu.
8. **Kiểm tra trạng thái phục hồi:** xác nhận rule resolved khi điều kiện hết và không dao động liên tục quanh ngưỡng.
9. **Kiểm tra notification:** xác nhận labels và annotations đến đúng receiver, có summary và runbook.
10. **Rà soát sau vận hành:** điều chỉnh ngưỡng và cửa sổ dựa trên false positive, missed detection và hành động thực tế.

Prometheus có thể dùng PromQL expression browser để khám phá series và kết quả từng bước. Trong CI, promtool check rules kiểm tra cấu trúc rule; promtool test rules cho phép kiểm thử biểu thức và trạng thái alert với dữ liệu mẫu. Kiểm tra cú pháp không thay thế việc xác minh metric có đúng ý nghĩa và đủ dữ liệu.

## 10. Checklist trước khi đưa query alert vào production

- [ ] Đã xác nhận metric type và định nghĩa nghiệp vụ.
- [ ] Counter được chuyển thành rate hoặc increase trước aggregation.
- [ ] Gauge dùng giá trị hiện tại hoặc hàm theo thời gian phù hợp.
- [ ] Histogram được xử lý theo bucket, sum/count hoặc native histogram đúng loại.
- [ ] Không cộng bucket tích lũy hoặc trung bình quantile giữa instance.
- [ ] Đơn vị metric và ngưỡng thống nhất.
- [ ] Cửa sổ query có đủ mẫu và phù hợp thời gian phản ứng.
- [ ] Aggregation giữ các nhãn cần cho routing và phạm vi tác động.
- [ ] Không giữ nhãn cardinality cao không cần thiết.
- [ ] Có hành vi riêng cho no data, denominator bằng 0 và target mất khỏi discovery.
- [ ] Đã thử counter reset, traffic thấp và dữ liệu thiếu.
- [ ] Rule có severity, owner, summary và runbook phù hợp.
- [ ] Đã kiểm thử trạng thái firing, resolved và đường notification.

## Kết luận

Counter trả lời câu hỏi về số lượng và tốc độ sự kiện; gauge cho biết giá trị hiện tại hoặc xu hướng của một trạng thái; histogram mô tả phân phối các quan sát. Hãy dùng rate() hoặc increase() cho counter, phép so sánh và hàm over_time() cho gauge, còn histogram cần được tổng hợp đúng bucket trước khi tính quantile hoặc tỷ lệ dưới ngưỡng. Khi giữ đúng semantics, đơn vị, nhãn và cửa sổ đánh giá, truy vấn PromQL sẽ phản ánh chính xác tín hiệu mà cảnh báo cần bảo vệ.
