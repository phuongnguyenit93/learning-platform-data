# Kiểm soát số lượng giá trị nhãn và nguy cơ bùng nổ cảnh báo

Nhãn giúp phân loại metric và định danh từng chuỗi thời gian. Nhờ nhãn, đội vận hành có thể xem request theo service, route, region hoặc instance, rồi khoanh vùng nơi đang có vấn đề. Nhưng mỗi tổ hợp nhãn khác nhau tạo ra một time series riêng. Nếu đưa vào nhãn những giá trị thay đổi liên tục như user ID, request ID hoặc URL chứa mã định danh, số chuỗi thời gian có thể tăng rất nhanh. Khi các nhãn đó được giữ trong biểu thức cảnh báo, một rule có thể tạo ra hàng nghìn hoặc hàng triệu alert instance.

Trong chiến lược cảnh báo vận hành DEVOPS_ALERTING_STRATEGY, kiểm soát số lượng giá trị nhãn là điều kiện để telemetry, Prometheus và hệ thống trực vận hành ổn định. Mục tiêu là giữ đủ chi tiết để xác định phạm vi ảnh hưởng và hành động, đồng thời giới hạn số series và số alert identity ở mức có thể quản lý. Grouping trong Alertmanager giúp gộp thông báo, nhưng không thay thế việc kiểm soát cardinality ở metric và alert expression.

Sau bài học này, bạn có thể:

- Phân biệt label cardinality, time-series cardinality, series churn và alert cardinality.
- Giải thích vì sao mỗi tổ hợp nhãn tạo ra một series hoặc alert instance riêng.
- Nhận diện nhãn có miền giá trị không giới hạn hoặc thay đổi liên tục.
- Chuẩn hóa route, status, exception và các chiều phân loại trước khi xuất metric.
- Tổng hợp dữ liệu trước khi tạo alert để giới hạn số alert instance.
- Thiết kế label và annotation cho alert identity ổn định.
- Dùng grouping, inhibition và các truy vấn giám sát để kiểm soát số lượng thông báo.
- Kiểm thử cardinality và alert fan-out trước khi đưa rule vào trực ca.

## 1. Nhãn định danh time series như thế nào?

Trong Prometheus, một time series được xác định bởi tên metric cùng toàn bộ tập label và giá trị của chúng. Ví dụ:

    http_requests_total{
      service="checkout",
      method="POST",
      route="/orders",
      code="500",
      region="ap-southeast-1"
    }

Một series đại diện cho bộ đếm request POST tới route /orders, có mã phản hồi 500 tại region đã nêu. Khi bất kỳ giá trị label nào thay đổi, Prometheus xem đó là một time series khác.

Giả sử metric có các chiều sau:

- 4 service.
- 3 environment.
- 5 region.
- 20 route.
- 4 method.
- 6 nhóm status code.

Số tổ hợp lý thuyết tối đa là:

\[
4 \times 3 \times 5 \times 20 \times 4 \times 6 = 28.800
\]

Không phải mọi tổ hợp đều nhất thiết xuất hiện, nhưng phép nhân cho thấy các chiều nhãn có thể làm số series tăng nhanh. Nếu thêm user_id có 100.000 giá trị, số tổ hợp tiềm năng sẽ tăng thêm nhiều bậc độ lớn.

### Ba khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Label cardinality | Số giá trị khác nhau mà một label có thể nhận | route có 20 giá trị; user_id có hàng trăm nghìn giá trị |
| Time-series cardinality | Số series duy nhất được tạo bởi metric và các tổ hợp label | Mỗi service, route, method, code tạo một series |
| Series churn | Tốc độ series mới xuất hiện và series cũ biến mất theo thời gian | Pod mới liên tục được tạo với tên khác |
| Alert cardinality | Số alert instance được tạo từ các tổ hợp label đầu ra của alert expression | Một alert theo từng pod và route có thể tạo hàng nghìn instance |

Cardinality cao và churn cao có liên quan nhưng không giống nhau. Một metric có hàng triệu series tồn tại ổn định có cardinality cao. Một metric có số series đồng thời vừa phải nhưng pod hoặc container liên tục đổi tên có thể tạo churn cao. Cả hai đều có thể gây áp lực lên Prometheus, nhưng cách điều tra và biện pháp giảm tải có thể khác nhau.

## 2. Vì sao cardinality cao gây rủi ro?

Mỗi series cần metadata, label set, index và dữ liệu sample. Khi số series tăng, Prometheus phải dùng thêm bộ nhớ và dung lượng lưu trữ, xử lý thêm sample khi scrape, thực hiện thêm công việc khi compact dữ liệu và đánh giá truy vấn.

Các tác động thường gặp:

- **Tăng bộ nhớ:** nhiều series đang hoạt động làm tăng chi phí head block và index.
- **Tăng ingest:** nhiều series được scrape đồng nghĩa nhiều sample cần tiếp nhận và ghi.
- **Truy vấn chậm:** biểu thức phải quét và tổng hợp nhiều series hơn.
- **Rule evaluation kéo dài:** recording rule và alerting rule có thể không hoàn thành trong evaluation interval.
- **Series churn:** nhiều series ngắn hạn làm tăng công việc tạo và loại bỏ series.
- **Mất khả năng quan sát:** Prometheus có thể chạm giới hạn tài nguyên, bỏ lỡ scrape hoặc làm dashboard và alert chậm.
- **Tăng chi phí:** lưu trữ và xử lý telemetry có thể tăng đáng kể theo số series và thời gian retention.

Cardinality không chỉ là vấn đề hiệu năng. Khi một nhãn động đi vào alert expression, nó có thể tạo ra quá nhiều alert instance, làm người trực nhận hàng loạt thông báo cho cùng một nguyên nhân.

## 3. Nhận diện nhãn có cardinality cao

Một nhãn rủi ro thường có miền giá trị lớn, khó dự đoán hoặc thay đổi theo từng request. Các ví dụ cần tránh trong metric thường gồm:

- user_id, account_id hoặc customer_id.
- request_id, trace_id hoặc session_id.
- Email, số điện thoại hoặc định danh cá nhân.
- URL đầy đủ có chứa ID tài nguyên.
- Query string hoặc giá trị tìm kiếm của người dùng.
- Nội dung exception, error message hoặc SQL động.
- Địa chỉ IP của client nếu tập client lớn và không được giới hạn.
- Tên file, object key hoặc tên resource do người dùng tự đặt.

Ví dụ không nên xuất metric theo đường dẫn thực tế:

    http_requests_total{
      route="/orders/948231",
      status="500"
    }

Request khác có thể tạo route="/orders/948232", route="/orders/948233" và tiếp tục tăng vô hạn. Thay vào đó, chuẩn hóa route theo template:

    http_requests_total{
      route="/orders/{order_id}",
      status="500"
    }

Khi đó, mọi request tới endpoint chi tiết đơn hàng được nhóm vào cùng một giá trị route. Nếu cần tìm order ID cụ thể gây lỗi, hãy dùng log hoặc trace có kiểm soát quyền truy cập và retention phù hợp; metric không phải nơi lưu mọi định danh request.

### Nhãn có miền giá trị hữu hạn

Một số nhãn thường phù hợp vì miền giá trị được giới hạn:

- method: GET, POST, PUT, DELETE và các method được hỗ trợ.
- status class: 2xx, 3xx, 4xx, 5xx.
- environment: production, staging, development.
- region: tập region đã triển khai.
- service: danh sách dịch vụ đã đăng ký.
- result: success, failure, timeout hoặc nhóm outcome đã chuẩn hóa.

Hữu hạn không có nghĩa là luôn an toàn. Label region có thể tăng nếu mỗi tenant tự khai báo một region riêng. Label service có thể trở nên không giới hạn nếu tên service được lấy trực tiếp từ input người dùng. Cần xác định nguồn tạo giá trị và giới hạn thực tế của miền giá trị.

## 4. Thiết kế nhãn có ích cho vận hành

Một nhãn nên giúp trả lời câu hỏi vận hành cụ thể. Trước khi thêm nhãn, hãy xác định ai sẽ dùng nó và hành động nào cần phân biệt.

Ví dụ, các câu hỏi sau có thể cần những chiều khác nhau:

| Câu hỏi | Nhãn có thể hữu ích | Có nên giữ trong metric? |
|---|---|---|
| Service nào đang lỗi? | service | Có, nếu danh sách service được quản lý |
| Region nào bị ảnh hưởng? | region | Có, nếu tập region hữu hạn |
| Endpoint nào chậm? | route đã chuẩn hóa | Có, nếu số route được kiểm soát |
| Method nào có tỷ lệ lỗi cao? | method | Có, miền giá trị nhỏ |
| Request cụ thể nào lỗi? | request_id | Không; dùng log hoặc trace |
| Người dùng nào gặp lỗi? | user_id | Không; dùng hệ thống sự kiện hoặc log có kiểm soát |
| Exception nào xuất hiện? | exception_class đã chuẩn hóa | Có thể, nếu danh sách lớp được giới hạn |
| Nội dung lỗi cụ thể là gì? | error_message | Không; nội dung thay đổi liên tục nên để trong log |

Nhãn nên được đặt ở ranh giới instrumentation nơi hệ thống hiểu ngữ nghĩa của chúng. Ví dụ, web framework thường có route template sau khi định tuyến; middleware có thể phân loại status code; service registry có thể cung cấp service và environment đã chuẩn hóa.

### Chuẩn hóa trước khi xuất metric

Nếu ứng dụng chỉ biết URL thực tế, hãy dùng router hoặc bộ chuẩn hóa để ánh xạ về route template. Không nên cố sửa cardinality sau khi metric đã được xuất nếu có thể ngăn ngay từ instrumentation.

Ví dụ:

- /orders/12345 → /orders/{order_id}
- /users/abc-xyz/profile → /users/{user_id}/profile
- /search?q=some-term → /search
- /products/987/reviews?sort=recent → /products/{product_id}/reviews

Query string thường không nên trở thành label. Nếu cần phân tích một tham số có miền giá trị nhỏ và có ý nghĩa, hãy chuyển nó thành một label phân loại riêng đã được allowlist.

### Phân loại exception và error

Thay vì gắn toàn bộ error message vào label, hãy phân loại lỗi theo nhóm ổn định:

- timeout.
- connection_refused.
- validation_error.
- dependency_unavailable.
- internal_error.

Nếu cần phân biệt exception class, chỉ sử dụng lớp đã chuẩn hóa và theo dõi số lượng giá trị thực tế. Không dùng stack trace hoặc thông điệp exception đầy đủ làm label.

## 5. Giới hạn cardinality bằng aggregation

Một cách quan trọng để giảm số series là tổng hợp theo đúng chiều cần dùng. Nếu dashboard cần RPS theo service và route, không cần giữ instance, pod, request ID hoặc user ID trong kết quả.

Ví dụ tổng tốc độ request theo service và route:

    sum by (service, route) (
      rate(http_requests_total[5m])
    )

Biểu thức này tính rate trên từng series nguồn trước, sau đó cộng các series có cùng service và route. Các label khác như instance hoặc pod không còn trong đầu ra.

Nếu chỉ cần toàn service:

    sum by (service) (
      rate(http_requests_total[5m])
    )

Cấp tổng hợp càng rộng, số series đầu ra thường càng nhỏ, nhưng khả năng khoanh vùng cũng giảm. Chọn mức tổng hợp theo mục đích:

- Dashboard tổng quan: service, region hoặc environment.
- Điều tra sự cố: có thể cần instance hoặc route.
- SLO toàn dịch vụ: thường tổng hợp theo service và cửa sổ SLO.
- Cảnh báo hạ tầng: có thể giữ instance hoặc device nếu đội trực cần hành động đúng tài nguyên.

Không nên bỏ mọi label để giảm cardinality. Nếu alert cần xác định region hoặc service bị ảnh hưởng, hãy giữ những chiều đó. Mục tiêu là loại bỏ chiều không cần thiết hoặc không kiểm soát được.

### Tính tỷ lệ sau khi tổng hợp tử số và mẫu số

Khi tính error ratio, cần tổng hợp tốc độ lỗi và tốc độ request với cùng tập label trước khi chia:

    (
      sum by (service, route) (
        rate(http_requests_total{code=~"5.."}[5m])
      )
      /
      sum by (service, route) (
        rate(http_requests_total[5m])
      )
    )

Không lấy trung bình đơn giản các tỷ lệ của từng instance nếu lưu lượng giữa các instance khác nhau. Cách đó cho mỗi instance trọng số ngang nhau, có thể làm sai tỷ lệ tổng. Tỷ lệ ở cấp service cần tổng lỗi chia cho tổng request ở cùng phạm vi.

## 6. Cardinality của alert và danh tính alert

Alerting rule không chỉ trả về true hoặc false cho toàn bộ hệ thống. Mỗi time series trong kết quả biểu thức có thể tạo một alert instance riêng. Tập label của instance xác định danh tính alert.

Ví dụ:

    - alert: HighErrorRatio
      expr: |
        sum by (service, route, pod) (
          rate(http_requests_total{code=~"5.."}[5m])
        )
        /
        sum by (service, route, pod) (
          rate(http_requests_total[5m])
        ) > 0.05
      for: 5m
      labels:
        severity: page

Nếu service có 30 pod và 20 route, rule có thể tạo tới 600 alert instance chỉ cho một dịch vụ, tùy tổ hợp có dữ liệu. Nếu thêm user_id hoặc request_id, số instance có thể tăng vượt khả năng tiếp nhận của hệ thống trực.

Khi alert không cần xử lý riêng từng pod hoặc route, hãy tổng hợp trước:

    - alert: HighServiceErrorRatio
      expr: |
        (
          sum by (service) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
          /
          sum by (service) (
            rate(http_requests_total[5m])
          )
        ) > 0.05
      for: 5m
      labels:
        severity: page
        team: checkout-oncall
      annotations:
        summary: Service error ratio is high
        description: Check service-level error ratio and affected routes.

Rule này tạo tối đa một alert instance cho mỗi service có series đầu ra phù hợp. Đội trực có thể mở dashboard để phân rã route và instance trong quá trình điều tra.

### Khi nào nên giữ instance hoặc route trong alert?

Giữ nhãn chi tiết nếu mỗi đối tượng thực sự cần hành động riêng. Ví dụ:

- Một node lưu trữ cụ thể bị lỗi đĩa cần định tuyến tới đội hạ tầng.
- Một region bị mất kết nối cần đội mạng hoặc đội region xử lý.
- Một queue riêng có backlog vượt giới hạn và có owner khác.
- Một route thanh toán có SLO hoặc quy trình khắc phục riêng.

Nếu nhiều alert instance đều yêu cầu cùng một hành động, hãy cân nhắc tổng hợp ở cấp service hoặc resource pool và đưa thông tin chi tiết vào dashboard, annotation hoặc liên kết điều tra.

## 7. Label của alert: identity và context

Trong alerting rule, labels xác định alert identity và thường được dùng để định tuyến, nhóm hoặc ức chế. Annotations cung cấp nội dung mô tả và ngữ cảnh cho người nhận.

Ví dụ label ổn định:

    labels:
      severity: page
      service: checkout
      team: checkout-oncall
      environment: production

Ví dụ annotation:

    annotations:
      summary: Checkout error ratio is high
      description: Error ratio is above the service threshold.
      runbook_url: https://runbooks.example.invalid/checkout/high-error-ratio

Các label nên ổn định trong suốt vòng đời alert. Nếu một label thay đổi liên tục theo request hoặc theo giá trị metric, alert engine có thể xem mỗi tập label là một alert instance khác. Khi đó, trạng thái pending, thời điểm bắt đầu, grouping và thông báo có thể thay đổi liên tục.

Đưa nội dung biến động vào annotation nếu người trực cần xem nó nhưng không cần nó định danh alert. Ví dụ, mô tả có thể hiển thị giá trị hiện tại, route đã chuẩn hóa hoặc một liên kết dashboard. Tuy nhiên, annotation cũng không nên chứa dữ liệu nhạy cảm hoặc một lượng nội dung khổng lồ.

Không nên đưa giá trị đo hiện tại vào label chỉ để hiển thị. Ví dụ label value="97.3" sẽ thay đổi theo mỗi lần đánh giá, tạo ra danh tính alert mới. Hãy để giá trị trong annotation hoặc trong biểu đồ liên kết.

### Ổn định label để tránh flapping

Nếu alert được tạo theo pod và pod name thay đổi sau mỗi deployment, alert instance cũ có thể kết thúc và instance mới bắt đầu. Điều này có thể là hành vi mong muốn nếu cần theo dõi từng pod, nhưng không phù hợp với cảnh báo cấp service.

Nếu mục tiêu là cảnh báo dịch vụ, hãy giữ label service ổn định và loại pod khỏi output aggregation. Nếu mục tiêu là cảnh báo node, hãy giữ instance hoặc node vì đó là đối tượng hành động.

## 8. Grouping trong Alertmanager giảm số thông báo

Grouping gom các alert instance có chung một số label thành một nhóm notification. Ví dụ, nhiều route cùng gặp lỗi có thể được gửi trong một thông báo theo service và cluster.

Ví dụ cấu hình minh họa:

    route:
      receiver: platform-oncall
      group_by:
        - alertname
        - service
        - cluster
      group_wait: 30s
      group_interval: 5m
      repeat_interval: 4h

    receivers:
      - name: platform-oncall
        webhook_configs:
          - url: https://alerts.example.invalid/webhook

Grouping giúp giảm số thông báo riêng lẻ mà người trực nhận được. Một notification có thể chứa nhiều alert instance cùng nhóm và cho phép người trực mở rộng để xem từng instance.

**Grouping không làm giảm số time series hoặc số alert instance.** Prometheus vẫn đánh giá biểu thức và tạo alert cho từng label set. Grouping chỉ điều khiển cách Alertmanager gom và gửi thông báo. Nếu cardinality quá cao, cần sửa instrumentation hoặc aggregation trong PromQL; chỉ tăng group_by không giải quyết tải series hoặc alert state.

Chọn group_by theo phạm vi một người nhận có thể xử lý cùng nhau. Các nhãn thường hữu ích gồm alertname, service, cluster, region hoặc team. Không nhóm theo nhãn có cardinality cao nếu mục tiêu là giảm số notification.

## 9. Inhibition và deduplication

Inhibition ngăn gửi thông báo cho một alert cấp thấp khi alert cấp cao hơn đang firing và hai alert có cùng phạm vi theo các nhãn được chỉ định. Ví dụ, khi một cluster đã được xác nhận mất kết nối, có thể ức chế cảnh báo warning của các service trong cluster đó nếu chúng chỉ là hậu quả của cùng nguyên nhân.

Inhibition giúp giảm nhiễu notification, nhưng không xóa alert instance. Các alert bị ức chế vẫn có thể tồn tại và tiếp tục được đánh giá.

Deduplication giúp hệ thống định tuyến không gửi lặp cùng một notification trong các lần đánh giá hoặc cập nhật trạng thái tương đương. Nó không phải cơ chế giảm cardinality của metric. Cần phân biệt:

- Aggregation trong PromQL: giảm số series đầu ra bằng cách tổng hợp.
- Grouping: gom nhiều alert instance thành một notification.
- Inhibition: tạm ngăn thông báo của alert cấp thấp khi có alert cấp cao phù hợp.
- Deduplication: tránh gửi lặp notification giống nhau.
- Relabeling hoặc metric relabeling: loại bỏ hoặc chuẩn hóa label trước khi lưu series, cần dùng có chủ đích.

Mỗi kỹ thuật giải quyết một tầng khác nhau. Không dùng grouping hoặc inhibition để che giấu một thiết kế metric có cardinality không kiểm soát.

## 10. Đo và giám sát cardinality

Nên theo dõi xu hướng số series, tốc độ tạo series mới và số alert instance đang firing.

Một số metric Prometheus nội bộ thường hữu ích:

- prometheus_tsdb_head_series: số series hiện có trong head block.
- prometheus_tsdb_head_series_created_total: tổng số series được tạo trong head theo vòng đời metric.
- scrape_samples_post_metric_relabeling: số sample sau metric relabeling cho mỗi scrape target.
- prometheus_rule_evaluations_total: số lần đánh giá rule.
- prometheus_rule_evaluation_failures_total: số lần đánh giá rule thất bại.
- prometheus_rule_group_last_duration_seconds: thời gian đánh giá group gần nhất.

Tên metric và mức độ sẵn có có thể phụ thuộc phiên bản Prometheus. Hãy kiểm tra endpoint metrics của chính Prometheus đang chạy trước khi xây dashboard hoặc alert.

Có thể xem số alert instance firing theo alertname và service:

    count by (alertname, service) (
      ALERTS{alertstate="firing"}
    )

Truy vấn này đếm các series alert đang firing theo alertname và service, nếu alert có label service. Dùng nó để phát hiện một rule bất ngờ tạo ra nhiều instance. Có thể đặt ngưỡng theo baseline, ví dụ cảnh báo khi số instance firing của một alert tăng đột biến.

Để ước lượng số series theo metric name cho một job:

    count by (__name__) (
      {job="checkout"}
    )

Truy vấn này có thể tốn tài nguyên khi phạm vi chọn lớn. Hãy giới hạn job hoặc metric và dùng công cụ cardinality analysis phù hợp của Prometheus khi cần điều tra sâu.

Để đếm số giá trị route khác nhau của một metric:

    count(
      count by (route) (
        http_requests_total{job="checkout"}
      )
    )

Đây là phép đếm các giá trị route đang xuất hiện trong tập series đã chọn. Không chạy các truy vấn đếm label cardinality trên toàn bộ hệ thống thường xuyên nếu chúng gây tải lớn; dùng chúng trong điều tra có phạm vi và theo dõi chi phí truy vấn.

## 11. Quy trình kiểm soát nhãn và alert identity

Một quy trình quản lý nhãn có thể gồm:

1. **Xác định câu hỏi vận hành.** Nhãn cần giúp phân loại, định tuyến hoặc thực hiện hành động nào?
2. **Xác định nguồn giá trị.** Giá trị đến từ cấu hình được quản lý, router, service registry hay input người dùng?
3. **Ước lượng cardinality.** Đếm số giá trị hiện có và dự đoán mức tăng theo service, region, route, instance.
4. **Đặt allowlist hoặc chuẩn hóa.** Dùng enum và route template; loại query string, ID động và nội dung tự do.
5. **Chọn cấp tổng hợp cho alert.** Chỉ giữ các chiều mà mỗi alert instance cần xử lý riêng.
6. **Phân biệt labels và annotations.** Label dùng cho identity và routing; annotation dùng cho nội dung giải thích.
7. **Thiết kế grouping và inhibition.** Gom notification theo phạm vi người trực có thể xử lý.
8. **Đo sau triển khai.** Theo dõi số series, churn, rule evaluation duration và alert instance count.
9. **Đặt ngưỡng kiểm soát.** Cảnh báo khi cardinality hoặc alert fan-out vượt baseline và giới hạn đã thống nhất.
10. **Rà soát định kỳ.** Xóa nhãn không còn được dùng và cập nhật quy ước khi service, route hoặc ownership thay đổi.

Một label mới nên được xem như thay đổi schema telemetry. Cần review trước khi phát hành, đặc biệt khi nó được thêm vào metric phổ biến như request, latency hoặc resource usage.

## 12. Kiểm thử nguy cơ bùng nổ series và alert

Trước khi đưa metric hoặc rule mới vào production, hãy kiểm tra:

| Tình huống | Cách kiểm thử | Kết quả mong đợi |
|---|---|---|
| Route động | Gửi request với nhiều ID khác nhau | Tất cả được ánh xạ về route template |
| User/request ID | Tạo nhiều request có ID khác nhau | ID không xuất hiện trong label metric |
| Label status | Tạo các mã phản hồi khác nhau | Giá trị được phân loại theo nhóm đã định nghĩa |
| Pod churn | Thay thế pod trong môi trường thử | Series cũ và mới được quản lý; tổng hợp service không nhân alert không cần thiết |
| Nhiều route cùng lỗi | Kích hoạt nhiều route trong cùng service | Alert được tổng hợp đúng cấp và notification được group phù hợp |
| Alert label thay đổi | Thay đổi label động trong dữ liệu thử | Phát hiện alert identity thay đổi ngoài dự kiến |
| Cardinality tăng đột biến | Tăng số giá trị label trong môi trường thử | Dashboard cardinality và cảnh báo kiểm soát phát hiện được xu hướng |
| Grouping | Kích hoạt nhiều alert cùng group labels | Một notification nhóm chứa đúng các alert instance |
| Inhibition | Kích hoạt alert cha và alert con | Alert con được ức chế theo đúng scope; alert gốc vẫn tồn tại |
| Rule fan-out | Kiểm tra số series đầu ra của expression | Số alert instance nằm trong giới hạn vận hành |
| Rule performance | Theo dõi thời gian đánh giá group | Rule hoàn thành trong evaluation interval dự kiến |

Cần so sánh số series và số alert instance trước và sau khi thay đổi. Kiểm tra cả lúc tải bình thường và lúc nhiều route hoặc instance cùng lỗi, vì fan-out thường chỉ bộc lộ khi xảy ra sự cố diện rộng.

## 13. Những lỗi thường gặp

- **Dùng request_id hoặc user_id làm label.** Miền giá trị gần như không giới hạn và tạo series mới liên tục.
- **Dùng URL đầy đủ thay cho route template.** ID tài nguyên và query string làm tăng cardinality.
- **Đưa error message vào label.** Nội dung thay đổi theo request; hãy phân loại lỗi thành nhóm ổn định và để chi tiết trong log.
- **Giữ quá nhiều chiều trong aggregation.** Một alert cấp service không cần label instance, pod và request.
- **Lấy trung bình các error ratio của instance.** Có thể làm sai trọng số; hãy chia tổng rate lỗi cho tổng rate request.
- **Đưa giá trị metric vào alert label.** Mỗi thay đổi giá trị có thể tạo identity mới.
- **Nhầm grouping với giảm cardinality.** Grouping chỉ giảm số notification, không giảm số series hoặc alert instance.
- **Dùng inhibition để che lỗi thiết kế.** Alert bị ức chế vẫn tồn tại và vẫn tiêu tốn tài nguyên đánh giá.
- **Không theo dõi series churn.** Số series đồng thời có thể ổn định trong khi lượng series mới tạo ra rất lớn.
- **Thêm label không qua review.** Một nhãn mới trên metric phổ biến có thể làm cardinality tăng theo cấp số nhân.
- **Không kiểm thử alert fan-out.** Một sự cố có thể tạo hàng nghìn alert instance và làm quá tải đội trực.

## 14. Tự kiểm tra

1. Label cardinality khác time-series cardinality như thế nào?
2. Vì sao thêm một label có 100.000 giá trị có thể làm số series tăng mạnh?
3. Phân biệt cardinality cao với series churn cao.
4. Vì sao route template an toàn hơn URL đầy đủ?
5. Khi nào nên giữ label instance trong alert?
6. Vì sao thay đổi một alert label có thể tạo alert identity mới?
7. Grouping và inhibition giảm nhiễu ở tầng nào? Chúng có giảm số series không?
8. Làm thế nào đếm số alert instance đang firing theo service?
9. Khi nào nên đưa dữ liệu vào annotation thay vì label?
10. Cần kiểm thử gì để phát hiện alert fan-out trước khi trực ca?

**Gợi ý trả lời:** Label cardinality là số giá trị của một nhãn; time-series cardinality là số chuỗi được tạo bởi metric và tổ hợp label. Một label có miền giá trị lớn nhân số tổ hợp tiềm năng lên đáng kể. Cardinality cao là nhiều series cùng tồn tại, còn churn cao là series liên tục được tạo và biến mất. Route template gom URL có ID về một giá trị ổn định. Giữ instance khi hành động phải nhắm tới đúng instance; nếu alert cấp service thì nên tổng hợp trước. Label là một phần của alert identity nên thay đổi label có thể tạo instance mới. Grouping và inhibition điều khiển notification, không giảm series. Có thể dùng count by (alertname, service) trên ALERTS đang firing. Annotation phù hợp với giá trị mô tả thay đổi không cần định danh alert. Cần kiểm thử nhiều route, pod churn, label động, số series đầu ra, grouping, inhibition và rule evaluation duration.

Nhãn tốt giúp người trực nhìn thấy đúng phạm vi của vấn đề. Nhãn không kiểm soát có thể làm phình telemetry và tạo hàng loạt alert instance khó xử lý. Khi chuẩn hóa giá trị, giới hạn chiều tổng hợp, giữ alert identity ổn định và dùng grouping hoặc inhibition đúng tầng, hệ thống cảnh báo có thể mở rộng mà vẫn giữ được tín hiệu rõ ràng, hữu ích và có thể hành động.
