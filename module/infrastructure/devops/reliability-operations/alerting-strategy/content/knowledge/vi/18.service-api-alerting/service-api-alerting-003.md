# Cảnh báo độ trễ đuôi và yêu cầu vượt mục tiêu

Trong vận hành độ tin cậy dịch vụ, độ trễ trung bình thường không phản ánh trải nghiệm của những người dùng phải chờ lâu nhất. Một API có thời gian phản hồi trung bình 80 ms vẫn có thể khiến một phần yêu cầu mất vài giây do hàng đợi, tranh chấp tài nguyên hoặc phụ thuộc chậm. Bài học này thuộc chương **Dịch vụ và API** của module **DEVOPS_ALERTING_STRATEGY** — thiết kế cảnh báo vận hành có thể hành động dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng.

Mục tiêu là xây dựng cảnh báo phát hiện phần đuôi của phân phối độ trễ và tỷ lệ yêu cầu vượt mục tiêu, sau đó biến tín hiệu đó thành thông báo đúng đội trực, có ngữ cảnh và có cách xử lý rõ ràng.

Sau bài học, người vận hành có thể:

- Giải thích vì sao p95/p99 và tỷ lệ yêu cầu chậm hữu ích hơn độ trễ trung bình khi đánh giá phần đuôi.
- Định nghĩa SLI/SLO độ trễ theo số yêu cầu đáp ứng một ngưỡng thời gian.
- Viết truy vấn histogram để theo dõi percentile, số lượng và tỷ lệ yêu cầu vượt ngưỡng.
- Thiết kế cảnh báo theo mức tiêu thụ error budget, có cửa sổ ngắn và dài để giảm nhiễu.
- Gom nhóm, inhibition và định tuyến cảnh báo tới đội chịu trách nhiệm.
- Viết runbook và kiểm thử toàn bộ đường truyền cảnh báo.

## 1. Hiểu độ trễ đuôi

Độ trễ là thời gian từ khi dịch vụ nhận một yêu cầu đến khi hoàn tất phản hồi theo điểm đo đã thống nhất. Phân phối độ trễ thường không đối xứng: phần lớn yêu cầu hoàn tất nhanh, trong khi một nhóm nhỏ chậm hơn nhiều. Nhóm chậm ở cuối phân phối được gọi là **đuôi độ trễ** (*tail latency*).

Các thống kê thường gặp:

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Trung bình (mean) | Tổng thời gian chia cho số yêu cầu | Theo dõi xu hướng tổng quát; dễ bị che khuất bởi phân phối lệch |
| p50 | 50% yêu cầu có độ trễ không vượt quá giá trị này | Đại diện trải nghiệm điển hình |
| p95 | 95% yêu cầu không vượt quá giá trị này | Phát hiện nhóm người dùng chậm hơn đáng kể |
| p99 | 99% yêu cầu không vượt quá giá trị này | Theo dõi phần đuôi sâu và các tình huống hiếm nhưng nghiêm trọng |
| Tỷ lệ vượt ngưỡng | Số yêu cầu chậm hơn ngưỡng chia cho tổng yêu cầu hợp lệ | Đo trực tiếp mức độ vi phạm mục tiêu độ trễ |

Ví dụ: p50 là 90 ms, p95 là 240 ms nhưng p99 là 1.8 s. Trung bình hoặc p50 có thể trông ổn, trong khi một phần người dùng vẫn phải chờ gần hai giây. Nếu một yêu cầu phải gọi nhiều dịch vụ phía sau, độ trễ của một nhánh chậm có thể kéo dài toàn bộ giao dịch. Với 10 nhánh độc lập, mỗi nhánh có 1% khả năng vượt p99 riêng, xác suất có ít nhất một nhánh vượt ngưỡng xấp xỉ 1 - 0.99^10 = 9.6%. Đây là ví dụ minh họa; trong thực tế các nhánh có thể phụ thuộc và tương quan với nhau.

Các nguyên nhân phổ biến của đuôi độ trễ gồm:

- Hàng đợi tăng khi lưu lượng đến gần hoặc vượt năng lực xử lý.
- Một số truy vấn cơ sở dữ liệu cần quét nhiều dữ liệu hoặc chờ khóa.
- Tranh chấp CPU, bộ nhớ, garbage collection, thread pool hoặc connection pool.
- Một dịch vụ phụ thuộc phản hồi chậm, timeout hoặc retry nhiều lần.
- Cache miss, khởi động lạnh, DNS, TLS hoặc biến động mạng.
- Một nhóm tenant, endpoint hoặc loại thao tác có đặc tính tải khác biệt.

Percentile cho biết **điều gì đang xảy ra**, nhưng thường không cho biết **bao nhiêu yêu cầu bị ảnh hưởng**. Vì vậy, cảnh báo vận hành nên kết hợp percentile với tỷ lệ yêu cầu vượt ngưỡng và SLO.

## 2. Chuyển mục tiêu độ trễ thành SLI/SLO

Một SLO độ trễ cần xác định rõ ba yếu tố:

1. **Tập yêu cầu được tính:** ví dụ yêu cầu HTTP hợp lệ tới API công khai, loại trừ health check và traffic kiểm thử.
2. **Ngưỡng thời gian:** ví dụ một yêu cầu được xem là tốt nếu hoàn tất trong tối đa 300 ms.
3. **Mục tiêu và cửa sổ đánh giá:** ví dụ ít nhất 99% yêu cầu hợp lệ đạt ngưỡng trong cửa sổ 30 ngày.

Với ví dụ trên:

- SLI tốt = số yêu cầu hoàn tất trong 300 ms hoặc nhanh hơn / tổng số yêu cầu hợp lệ.
- SLO = SLI tốt đạt ít nhất 99% trong 30 ngày.
- Error budget = 1% yêu cầu được phép vượt ngưỡng trong cửa sổ đó.
- Tỷ lệ yêu cầu chậm = 1 - SLI tốt.
- Burn rate = tỷ lệ yêu cầu chậm / tỷ lệ vi phạm tối đa được phép.

Nếu tỷ lệ yêu cầu chậm trong một cửa sổ là 5%, burn rate bằng 5% / 1% = 5. Điều này có nghĩa dịch vụ đang tiêu thụ error budget nhanh gấp 5 lần tốc độ cho phép của SLO.

Định nghĩa SLI phải nhất quán với cách sản phẩm đo trải nghiệm người dùng. Nếu yêu cầu lỗi nhanh được tính là tốt trong SLI độ trễ, hãy theo dõi SLI độ sẵn sàng hoặc tỷ lệ lỗi riêng. Nếu SLO sản phẩm yêu cầu một yêu cầu vừa thành công vừa đúng hạn, tử số phải chỉ gồm yêu cầu thành công và hoàn tất trong ngưỡng. Tránh thay đổi mẫu số giữa dashboard, rule và báo cáo SLO.

Nên đặt SLO theo nhóm endpoint hoặc loại thao tác có ý nghĩa với người dùng. Không gộp một API tra cứu ít quan trọng với thao tác thanh toán có yêu cầu độ trễ khác biệt nếu việc gộp làm che mất tác động. Dùng route đã chuẩn hóa như /orders/{id} thay vì URL chứa ID thực tế.

## 3. Thu thập histogram và đo phần đuôi

Histogram ghi nhận số lượng quan sát trong các bucket độ trễ. Với histogram kiểu Prometheus cổ điển, metric thường có dạng:

- **http_server_request_duration_seconds_bucket**: bộ đếm tích lũy theo ranh giới bucket le.
- **http_server_request_duration_seconds_count**: tổng số yêu cầu được quan sát.
- **http_server_request_duration_seconds_sum**: tổng thời gian của các yêu cầu, hữu ích để tính trung bình.

Cần cấu hình bucket đủ chi tiết quanh các ngưỡng quan trọng của SLO. Nếu mục tiêu là 300 ms, histogram phải có bucket le="0.3"; nếu thiếu bucket đúng ranh giới, tỷ lệ yêu cầu đạt mục tiêu không thể được tính chính xác từ histogram cổ điển. Ví dụ bucket có thể là 0.05, 0.1, 0.2, 0.3, 0.5, 1 và 2 giây, tùy phân phối thực tế.

Nên gắn các nhãn có cardinality thấp và giúp khoanh vùng như service, route, method hoặc region khi thực sự cần. Route phải là mẫu đường dẫn đã chuẩn hóa. Không gắn user_id, request_id, trace_id, URL tùy biến hay thông điệp lỗi làm nhãn metric; các giá trị đó tạo cardinality lớn và làm hệ thống giám sát tốn tài nguyên. Dùng trace hoặc log để điều tra một yêu cầu cụ thể.

### Truy vấn p99

Ví dụ sau tính p99 cho từng service và route, gộp dữ liệu histogram của các instance trước khi tính percentile:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service, route) (
    rate(http_server_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

Giữ lại nhãn le trong phép sum by vì hàm histogram_quantile cần ranh giới bucket. Không tính p99 riêng cho từng pod rồi lấy trung bình các p99; trung bình percentile không đại diện cho percentile của toàn bộ lưu lượng. Hãy tổng hợp bucket trước, sau đó mới tính quantile.

### Truy vấn tỷ lệ yêu cầu vượt 300 ms

Với bucket le="0.3" đã được cấu hình, tỷ lệ yêu cầu chậm trong 5 phút có thể tính như sau:

~~~promql
1 -
(
  sum by (service, route) (
    rate(http_server_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (service, route) (
    rate(http_server_request_duration_seconds_count[5m])
  )
)
~~~

Bucket là bộ đếm tích lũy nên le="0.3" biểu thị số yêu cầu có độ trễ không quá 300 ms. Lấy tổng yêu cầu trừ đi nhóm này sẽ cho số yêu cầu vượt ngưỡng; chia cho tổng yêu cầu sẽ ra tỷ lệ vi phạm. Phép tính dùng cùng nhãn service và route ở tử số và mẫu số để tránh ghép nhầm chuỗi thời gian.

Có thể tính tốc độ yêu cầu chậm mỗi giây bằng hiệu giữa tổng tốc độ yêu cầu và tốc độ yêu cầu đạt bucket. Tỷ lệ cho biết mức vi phạm tương đối; tốc độ tuyệt đối cho biết khối lượng người dùng đang chịu ảnh hưởng. Hai chỉ số bổ sung cho nhau, nhất là với endpoint có lưu lượng thấp.

Các truy vấn trên minh họa histogram cổ điển của Prometheus. Nếu hệ thống dùng native histogram hoặc tên metric theo quy ước OpenTelemetry, cần điều chỉnh cú pháp theo kiểu dữ liệu và pipeline thực tế; không sao chép nguyên truy vấn mà chưa kiểm tra metric có tồn tại và đơn vị có đúng là giây hay không.

## 4. Thiết kế điều kiện cảnh báo

Không nên gửi cảnh báo mức gọi trực chỉ vì một mẫu p99 tăng đột biến. Cần xác định tín hiệu nào cho thấy người dùng đang bị ảnh hưởng hoặc error budget đang cạn nhanh.

Một thiết kế thực tế thường có hai lớp:

- **Cảnh báo SLO/burn rate:** phát hiện tỷ lệ yêu cầu vượt mục tiêu đang tiêu thụ error budget nhanh. Đây là tín hiệu chính để quyết định mức độ khẩn cấp.
- **Cảnh báo percentile:** phát hiện p95/p99 tăng kéo dài, giúp đội vận hành nhận biết bất thường và điều tra nguyên nhân. Có thể đặt mức warning nếu chưa có bằng chứng vi phạm SLO đáng kể.

### Cảnh báo p99 kéo dài

Ví dụ: cảnh báo warning khi p99 vượt 800 ms liên tục 10 phút và lưu lượng tối thiểu vượt 1 yêu cầu/giây trên route đó.

~~~yaml
groups:
  - name: service-tail-latency
    rules:
      - alert: ServiceTailLatencyHigh
        expr: |
          histogram_quantile(
            0.99,
            sum by (le, service, route) (
              rate(http_server_request_duration_seconds_bucket[5m])
            )
          ) > 0.8
          and on (service, route)
          (
            sum by (service, route) (
              rate(http_server_request_duration_seconds_count[5m])
            ) > 1
          )
        for: 10m
        labels:
          severity: warning
          alert_family: latency
          team: service-owner
        annotations:
          summary: "p99 latency cao trên {{ $labels.service }} / {{ $labels.route }}"
          description: "p99 vượt 800 ms trong ít nhất 10 phút; kiểm tra dashboard độ trễ và runbook."
          runbook_url: "REPLACE_WITH_RUNBOOK_URL"
~~~

Ngưỡng 800 ms ở đây là ngưỡng chẩn đoán minh họa, cao hơn mục tiêu 300 ms trong ví dụ SLO. Đội dịch vụ cần hiệu chỉnh theo baseline, loại endpoint, mức ảnh hưởng và số mẫu. Điều kiện lưu lượng tối thiểu hạn chế cảnh báo percentile thiếu ổn định khi chỉ có vài yêu cầu. Nếu route ít lưu lượng nhưng mỗi yêu cầu đều quan trọng, hãy thiết kế tín hiệu riêng dựa trên số lần vi phạm hoặc sự kiện nghiệp vụ thay vì áp dụng máy móc ngưỡng 1 yêu cầu/giây.

### Cảnh báo burn rate nhiều cửa sổ

Cảnh báo burn rate dùng tỷ lệ yêu cầu chậm so với ngân sách vi phạm. Với SLO 99%, tỷ lệ vi phạm cho phép là 1%, tức 0.01. Có thể tạo recording rule cho tỷ lệ yêu cầu chậm ở các cửa sổ 5 phút và 1 giờ:

~~~yaml
groups:
  - name: latency-slo-recording
    rules:
      - record: service:latency_slow_ratio:rate5m
        expr: |
          1 -
          (
            sum by (service, route) (
              rate(http_server_request_duration_seconds_bucket{le="0.3"}[5m])
            )
            /
            sum by (service, route) (
              rate(http_server_request_duration_seconds_count[5m])
            )
          )

      - record: service:latency_slow_ratio:rate1h
        expr: |
          1 -
          (
            sum by (service, route) (
              rate(http_server_request_duration_seconds_bucket{le="0.3"}[1h])
            )
            /
            sum by (service, route) (
              rate(http_server_request_duration_seconds_count[1h])
            )
          )
~~~

Sau đó dùng cả cửa sổ ngắn và dài để tránh paging do một đợt tăng rất ngắn hoặc do dữ liệu nhiễu:

~~~yaml
groups:
  - name: latency-slo-alerts
    rules:
      - alert: ServiceLatencyBudgetBurnFast
        expr: |
          (
            service:latency_slow_ratio:rate5m / 0.01 > 14.4
          )
          and on (service, route)
          (
            service:latency_slow_ratio:rate1h / 0.01 > 14.4
          )
        for: 2m
        labels:
          severity: critical
          alert_family: latency
          team: service-owner
        annotations:
          summary: "SLO độ trễ đang tiêu thụ ngân sách quá nhanh"
          description: "{{ $labels.service }} / {{ $labels.route }} có burn rate trên 14.4 ở cả cửa sổ 5 phút và 1 giờ."
          runbook_url: "REPLACE_WITH_RUNBOOK_URL"
~~~

Với SLO 30 ngày, burn rate 14.4 kéo dài một giờ tương đương tiêu thụ khoảng 2% error budget của cả cửa sổ. Cặp 5 phút và 1 giờ giúp xác nhận tín hiệu ngắn hạn vẫn hiện diện trong cửa sổ dài hơn. Có thể bổ sung cặp 30 phút và 6 giờ với ngưỡng burn rate thấp hơn, chẳng hạn 6, để phát hiện sự suy giảm chậm hơn. Các ngưỡng cần được điều chỉnh theo thời gian phát hiện mong muốn, lưu lượng và mức chấp nhận rủi ro của dịch vụ.

Recording rule trên giả định metric histogram có bucket 300 ms và có đủ lưu lượng. Khi không có yêu cầu, phép chia không tạo ra một tỷ lệ hợp lệ; cần có cảnh báo riêng cho mất metric, mất scrape hoặc lưu lượng bất thường. Đừng xem “không có cảnh báo độ trễ” là bằng chứng dịch vụ khỏe nếu dữ liệu đầu vào đã ngừng cập nhật.

### Chọn mức độ nghiêm trọng

| Mức | Điều kiện gợi ý | Hành động |
|---|---|---|
| Info | Biến động ngắn, chưa vượt ngưỡng SLO | Ghi nhận trên dashboard hoặc sự kiện |
| Warning | p95/p99 cao kéo dài, hoặc burn rate tăng nhưng chưa đến ngưỡng gọi trực | Tạo cảnh báo cho đội sở hữu xử lý trong giờ làm việc |
| Critical | Burn rate cao ở nhiều cửa sổ và có tác động đáng kể tới người dùng | Gọi đội trực, mở runbook và cập nhật tình hình |

Không dùng severity để biểu thị mức độ khó chịu của dashboard. Severity phải thể hiện hành động và thời gian phản hồi mà tổ chức mong đợi. Nếu một cảnh báo critical không có người nhận, không có runbook hoặc không dẫn đến quyết định cụ thể, cần sửa thiết kế cảnh báo.

## 5. Giảm nhiễu bằng grouping và inhibition

Khi nhiều route hoặc nhiều instance cùng gặp một nguyên nhân, hệ thống có thể tạo ra hàng chục alert riêng. **Grouping** gom các alert có cùng ngữ cảnh thành một notification. **Inhibition** tạm chặn một cảnh báo ít nghiêm trọng hơn khi một cảnh báo nghiêm trọng hơn đã phản ánh cùng sự cố.

### Grouping

Các nhãn thường phù hợp để gom nhóm gồm alertname, service, route và team. Ví dụ, lỗi p99 trên cùng một route của cùng service nên được gửi thành một nhóm thay vì một notification cho từng pod.

Không group theo request_id, trace_id, pod_uid hoặc nhãn thay đổi liên tục. Những nhãn này làm mỗi alert trở thành một nhóm riêng, khiến grouping mất tác dụng. Vẫn có thể giữ thông tin instance trong nhãn hoặc annotation phục vụ điều tra, tùy cấu hình và nhu cầu.

Các tham số thường dùng:

- **group_wait:** chờ một khoảng ngắn để các alert cùng nhóm xuất hiện trước notification đầu tiên.
- **group_interval:** khoảng chờ trước khi gửi cập nhật cho một nhóm đang tồn tại.
- **repeat_interval:** khoảng cách giữa các lần nhắc lại khi nhóm vẫn firing.

Giá trị phải phù hợp với tốc độ phát hiện và chính sách trực. group_wait quá dài làm chậm thông báo đầu tiên; repeat_interval quá ngắn tạo nhiều thông báo lặp mà không thêm thông tin.

### Inhibition

Ví dụ, khi cảnh báo critical về độ trễ đã firing trên một service và route, có thể inhibition cảnh báo warning cùng họ tín hiệu. Cấu hình cần có nhãn khớp ở cả alert nguồn và alert đích:

~~~yaml
inhibit_rules:
  - source_matchers:
      - severity="critical"
      - alert_family="latency"
    target_matchers:
      - severity="warning"
      - alert_family="latency"
    equal:
      - service
      - route
~~~

Quy tắc này chỉ phù hợp khi critical và warning thực sự mô tả cùng phạm vi sự cố. Nếu hai alert có phạm vi khác nhau, inhibition có thể che mất một vấn đề độc lập. Kiểm tra kỹ nhãn trong equal; thiếu hoặc khác giá trị ở một nhãn có thể khiến inhibition không hoạt động như dự kiến. Inhibition chỉ giảm notification, không thay thế việc sửa rule hoặc giữ lại dữ liệu quan sát.

### Định tuyến tới đội trực

Alert cần có nhãn sở hữu như team và nhãn mức độ như severity. Ví dụ cấu hình Alertmanager:

~~~yaml
route:
  receiver: default
  group_by: ["alertname", "service", "route", "team"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="service-owner"
        - severity="critical"
      receiver: service-owner-oncall
    - matchers:
        - team="service-owner"
        - severity="warning"
      receiver: service-owner-notifications

receivers:
  - name: default
  - name: service-owner-oncall
    # Khai báo integration nhận cảnh báo của đội trực tại đây.
  - name: service-owner-notifications
    # Khai báo kênh thông báo warning tại đây.
~~~

Tên receiver trong ví dụ là placeholder, cần thay bằng integration thực tế. Cấu hình thực tế phải có receiver được khai báo đầy đủ và thông tin xác thực được quản lý an toàn. Kiểm tra thứ tự route và hành vi match theo phiên bản Alertmanager đang chạy; một alert không được định tuyến đúng nếu nhãn team bị thiếu hoặc không khớp.

## 6. Viết runbook có thể hành động

Runbook nên giúp người trực trả lời nhanh: điều gì đang hỏng, ai bị ảnh hưởng, kiểm tra ở đâu và bước tiếp theo là gì. Với cảnh báo độ trễ đuôi, một runbook hữu ích thường có:

1. **Ý nghĩa cảnh báo:** SLO nào đang bị vi phạm, ngưỡng độ trễ là bao nhiêu, cửa sổ đánh giá và điều kiện firing.
2. **Tác động người dùng:** service, route, khu vực hoặc nhóm thao tác bị ảnh hưởng; dashboard thể hiện tỷ lệ yêu cầu chậm và lưu lượng.
3. **Kiểm tra ban đầu:** xác nhận metric còn cập nhật, kiểm tra p50/p95/p99, tỷ lệ yêu cầu vượt ngưỡng, tốc độ lỗi và lưu lượng.
4. **Khoanh vùng:** so sánh theo route, region và phiên bản triển khai; kiểm tra CPU, bộ nhớ, queue, thread/connection pool, database và dịch vụ phụ thuộc.
5. **Hành động giảm tác động:** cân nhắc rollback thay đổi gần nhất, giảm tải, tắt tính năng gây sự cố hoặc điều chỉnh concurrency theo quy trình đã được phê duyệt. Ghi rõ điều kiện và người có quyền thực hiện.
6. **Xác nhận phục hồi:** p99 và tỷ lệ yêu cầu chậm trở về mức chấp nhận được, burn rate giảm, alert chuyển resolved và không còn dấu hiệu lỗi lan rộng.
7. **Theo dõi sau sự cố:** ghi lại mốc thời gian, quyết định, nguyên nhân đã xác nhận và việc cần làm để ngăn tái diễn.

Mỗi alert nên có summary ngắn, description nêu điều kiện đã kích hoạt và runbook_url trỏ tới tài liệu đang được duy trì. Tránh annotation chỉ ghi “latency high” mà không có service, route, ngưỡng, cửa sổ và dashboard liên quan. Không đưa secret, token hoặc dữ liệu người dùng vào nhãn hay nội dung notification.

## 7. Kiểm thử toàn bộ đường truyền cảnh báo

Một rule hợp lệ về cú pháp vẫn có thể thất bại trong vận hành: metric không được scrape, rule không được nạp, Alertmanager không nhận alert, route không khớp hoặc receiver không gửi được notification. Hãy kiểm tra từ đầu đến cuối:

~~~mermaid
flowchart LR
  A["Request và histogram"] --> B["Prometheus scrape"]
  B --> C["Recording / alert rules"]
  C --> D["Alertmanager"]
  D --> E["Grouping và inhibition"]
  E --> F["Receiver của đội sở hữu"]
  F --> G["On-call xác nhận và dùng runbook"]
~~~

Quy trình kiểm thử:

1. **Kiểm tra metric:** tạo traffic kiểm thử có độ trễ nằm dưới và trên ngưỡng; xác nhận bucket, count, đơn vị và nhãn được ghi nhận.
2. **Kiểm tra truy vấn:** chạy truy vấn p99 và slow ratio; đối chiếu kết quả với số yêu cầu kiểm thử đã biết. Xác nhận bucket ranh giới của SLO tồn tại.
3. **Kiểm tra rule:** dùng lệnh promtool check rules <file-rules.yml> để kiểm tra cú pháp. Dùng lệnh promtool test rules <file-test.yml> với dữ liệu mẫu để xác minh điều kiện firing và trạng thái pending/resolved.
4. **Kiểm tra Alertmanager:** dùng lệnh amtool check-config <file-alertmanager.yml> để kiểm tra cấu hình. Xác nhận team, severity, service, route và alert_family được gắn đúng.
5. **Kiểm tra định tuyến:** kích hoạt alert thử nghiệm trong môi trường staging hoặc receiver kiểm thử; xác nhận notification đến đúng đội và có đủ liên kết dashboard/runbook.
6. **Kiểm tra grouping/inhibition:** tạo nhiều alert cùng nhóm để xác nhận chúng được gom; tạo cặp warning/critical cùng phạm vi để xác nhận warning bị inhibition. Sau đó thay đổi service hoặc route để xác nhận alert độc lập vẫn được gửi.
7. **Kiểm tra vòng đời:** xác nhận alert chuyển firing, notification được nhận, alert chuyển resolved khi tín hiệu hồi phục và không tiếp tục nhắc lại ngoài chính sách.

Ngoài tình huống bình thường, hãy thử các trường hợp không có traffic, traffic quá thấp, metric mất, scrape lỗi, một route có cardinality bất thường và một dependency chậm. Những trường hợp này giúp phát hiện cảnh báo giả, cảnh báo bị bỏ sót và tình trạng “im lặng vì mất dữ liệu”. Không tạo tải gây ảnh hưởng production để thử ngưỡng; dùng staging, dữ liệu mô phỏng hoặc cơ chế kiểm thử đã được tổ chức cho phép.

## 8. Những lỗi thiết kế thường gặp

- **Chỉ cảnh báo theo trung bình:** che khuất nhóm yêu cầu chậm; bổ sung histogram, percentile và tỷ lệ vượt ngưỡng.
- **Dùng p99 làm SLO duy nhất:** percentile có thể dao động mạnh khi lưu lượng thấp và không trực tiếp cho biết số yêu cầu vi phạm; dùng event-based SLI làm thước đo ngân sách.
- **Tính percentile sai cách:** lấy trung bình p99 của từng pod; hãy tổng hợp bucket của toàn bộ phạm vi trước khi tính quantile.
- **Không có bucket đúng ngưỡng:** tỷ lệ yêu cầu đạt SLO bị ước lượng sai hoặc không thể tính; cấu hình bucket quanh ngưỡng mục tiêu.
- **Gộp tất cả endpoint:** một route lưu lượng lớn có thể che khuất route quan trọng bị chậm; phân nhóm theo route chuẩn hóa và ý nghĩa nghiệp vụ.
- **Alert theo mọi mẫu chậm:** tạo paging quá mức; đánh giá tỷ lệ, số lượng, thời gian kéo dài và tác động trước khi chọn severity.
- **Không kiểm tra lưu lượng và dữ liệu:** p99 trên vài mẫu hoặc khi scrape mất có thể gây hiểu nhầm; bổ sung điều kiện lưu lượng và cảnh báo chất lượng telemetry.
- **Grouping quá chi tiết:** nhãn thay đổi liên tục tạo notification riêng lẻ; group theo service, route và đội sở hữu.
- **Inhibition quá rộng:** che mất sự cố độc lập; giới hạn bằng alert_family, service và route phù hợp.
- **Không có người nhận hoặc runbook:** alert trở thành thông báo không hành động; xác định owner, receiver, thời gian phản hồi và quy trình xử lý.

## 9. Checklist trước khi đưa cảnh báo vào vận hành

- [ ] SLI nêu rõ tập yêu cầu, ngưỡng độ trễ, mẫu số và cửa sổ đánh giá.
- [ ] SLO có error budget và burn rate được giải thích rõ.
- [ ] Histogram có bucket đúng tại ngưỡng SLO và đơn vị được xác minh.
- [ ] Truy vấn percentile tổng hợp bucket trước khi tính quantile.
- [ ] Cảnh báo SLO dùng cửa sổ ngắn và dài; cảnh báo percentile có điều kiện lưu lượng phù hợp.
- [ ] Nhãn service, route, team, severity và alert_family nhất quán.
- [ ] Grouping giảm notification trùng lặp; inhibition chỉ chặn cảnh báo cùng phạm vi.
- [ ] Route dẫn tới receiver đang hoạt động và đội trực chịu trách nhiệm.
- [ ] Annotation có ngữ cảnh, dashboard và runbook cập nhật.
- [ ] Đã kiểm thử firing, notification, grouping, inhibition và resolved end-to-end.
- [ ] Có tín hiệu riêng để phát hiện mất metric, mất scrape hoặc không có traffic bất thường.

Một cảnh báo độ trễ đuôi tốt giúp đội vận hành nhận ra đúng nhóm yêu cầu đang bị ảnh hưởng, hiểu tốc độ tiêu thụ error budget và bắt đầu hành động từ một runbook cụ thể. Khi percentile, tỷ lệ vượt mục tiêu, SLO, định tuyến và kiểm thử cùng dùng một định nghĩa nhất quán, cảnh báo trở thành công cụ bảo vệ trải nghiệm người dùng thay vì nguồn gây nhiễu cho đội trực.

