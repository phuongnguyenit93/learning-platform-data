# Dùng quy tắc ghi sẵn để tái sử dụng phép tính có kiểm soát

Một hệ thống giám sát thường cần cùng một phép tính ở nhiều nơi: dashboard hiển thị tốc độ request, cảnh báo theo tỷ lệ lỗi, báo cáo SLO và phân tích xu hướng. Nếu mỗi nơi tự viết một truy vấn hơi khác nhau, các nhóm có thể nhận được kết quả không nhất quán, tốn tài nguyên truy vấn và khó bảo trì khi định nghĩa metric thay đổi. Prometheus recording rule giải quyết vấn đề này bằng cách tính trước một biểu thức PromQL theo lịch và lưu kết quả thành một time series mới để tái sử dụng.

Trong chiến lược cảnh báo vận hành DEVOPS_ALERTING_STRATEGY, recording rule giúp chuẩn hóa phép tính về sức khỏe dịch vụ, SLI, SLO và mức độ ảnh hưởng người dùng. Tuy nhiên, việc ghi sẵn không tự động làm truy vấn đúng hơn. Một rule sai có thể lan truyền sai số đến mọi dashboard và alert dùng nó. Cần thiết kế rõ ngữ nghĩa, nhãn, đơn vị, cửa sổ thời gian, thứ tự phụ thuộc và cách kiểm thử trước khi sử dụng rộng rãi.

Sau bài học này, bạn có thể:

- Giải thích recording rule khác alerting rule như thế nào.
- Viết rule group để lưu trước tốc độ counter, tỷ lệ lỗi và các phép tổng hợp.
- Đặt tên recording metric nhất quán theo cấp tổng hợp và phép biến đổi.
- Thiết kế label đầu ra để các truy vấn downstream ghép đúng series.
- Sắp xếp các rule phụ thuộc và chọn evaluation interval phù hợp.
- Nhận biết rủi ro về cardinality, dữ liệu thiếu, thay đổi ngữ nghĩa và chi phí lưu trữ.
- Kiểm tra rule bằng promtool và so sánh kết quả với truy vấn gốc trước khi chuyển dashboard hoặc alert sang dùng metric đã ghi sẵn.

## 1. Recording rule giải quyết vấn đề gì?

Một biểu thức PromQL có thể phải thực hiện nhiều bước: chọn time series, tính rate của counter, nhóm theo service, chia tỷ lệ lỗi và áp dụng điều kiện. Nếu nhiều dashboard và alert cùng chạy biểu thức phức tạp đó, Prometheus phải lặp lại việc tính toán cho từng truy vấn.

Recording rule cho phép đánh giá biểu thức theo một chu kỳ định trước và lưu kết quả dưới tên metric mới. Các dashboard và alert có thể truy vấn metric đã ghi sẵn thay vì lặp lại toàn bộ phép tính.

Ví dụ, nhiều nơi cần tốc độ request theo service:

    sum by (service) (
      rate(http_requests_total{job="checkout"}[5m])
    )

Có thể ghi kết quả bằng rule:

    groups:
      - name: checkout-recording
        interval: 30s
        rules:
          - record: service:http_requests:rate5m
            expr: |
              sum by (service) (
                rate(http_requests_total{job="checkout"}[5m])
              )

Sau khi rule được đánh giá, Prometheus lưu các sample mới dưới metric service:http_requests:rate5m. Dashboard có thể dùng truy vấn ngắn:

    service:http_requests:rate5m

Alert cũng có thể sử dụng cùng metric đó để so sánh với mức lưu lượng tối thiểu hoặc kết hợp với tỷ lệ lỗi.

Recording rule có ba lợi ích chính:

- **Tái sử dụng:** một định nghĩa được nhiều dashboard, alert và báo cáo sử dụng.
- **Hiệu năng:** phép tính tốn kém được thực hiện trước theo chu kỳ, thay vì lặp lại mỗi lần người dùng mở dashboard hoặc hệ thống đánh giá alert.
- **Nhất quán:** các consumer dùng cùng định nghĩa, cửa sổ và cách tổng hợp.

Lợi ích chỉ đạt được khi rule được thiết kế và quản lý như một hợp đồng dữ liệu. Tên metric, label, đơn vị và ý nghĩa phải đủ rõ để người dùng sau hiểu họ đang đọc điều gì.

## 2. Recording rule và alerting rule

Cả hai đều nằm trong rule file và được tổ chức theo group, nhưng mục đích khác nhau:

| Thuộc tính | Recording rule | Alerting rule |
|---|---|---|
| Khai báo chính | record và expr | alert và expr |
| Kết quả | Một time series mới được lưu | Một trạng thái alert khi biểu thức khớp |
| Mục tiêu | Tính trước và tái sử dụng dữ liệu | Phát hiện điều kiện cần hành động |
| Thời gian duy trì | Theo chu kỳ đánh giá của group | Có thể dùng for để chờ điều kiện duy trì |
| Thông tin bổ sung | Label của series đầu ra | Labels và annotations cho alert |
| Consumer | Dashboard, alert, báo cáo, truy vấn khác | Alertmanager hoặc hệ thống định tuyến |

Ví dụ recording rule:

    - record: service:http_requests:rate5m
      expr: |
        sum by (service) (
          rate(http_requests_total[5m])
        )

Ví dụ alerting rule:

    - alert: CheckoutHighRequestErrorRatio
      expr: service:http_error_ratio:rate5m > 0.03
      for: 5m
      labels:
        severity: page
      annotations:
        summary: Checkout error ratio is high

Recording rule lưu một phép đo. Alerting rule đánh giá phép đo đó để quyết định khi nào cần thông báo. Không nên đặt tên recording rule giống alert name hoặc dùng recording rule như thể nó đã thực hiện định tuyến và gửi thông báo.

## 3. Cấu trúc rule group

Một rule file gồm một hoặc nhiều groups. Mỗi group có tên, có thể có evaluation interval riêng và chứa danh sách recording rule hoặc alerting rule.

Cấu trúc cơ bản:

    groups:
      - name: example-recording
        interval: 30s
        rules:
          - record: service:requests:rate5m
            expr: |
              sum by (service) (
                rate(http_requests_total[5m])
              )

Các thành phần:

- **name:** tên group, nên phản ánh phạm vi hoặc mục đích như checkout-recording, api-slo-recording.
- **interval:** chu kỳ đánh giá rule trong group. Nếu không khai báo, Prometheus dùng global evaluation interval.
- **record:** tên metric mới sẽ lưu kết quả.
- **expr:** biểu thức PromQL được đánh giá tại mỗi lần chạy.
- **labels:** nhãn bổ sung hoặc ghi đè trên series đầu ra nếu cần; phải sử dụng thận trọng để không làm thay đổi ý nghĩa nhãn gốc.

Một group có thể chứa nhiều rule. Các rule trong cùng group được đánh giá tuần tự theo thứ tự khai báo tại cùng evaluation timestamp. Vì vậy, một recording rule đứng sau có thể sử dụng kết quả của rule đứng trước trong cùng group. Với các group khác nhau, không nên dựa vào thứ tự đánh giá giữa chúng để tạo phụ thuộc tức thời; các group có thể được đánh giá độc lập.

Nếu rule B cần dùng kết quả của rule A tại cùng chu kỳ, cách dễ kiểm soát là đặt chúng trong cùng group và khai báo A trước B. Nếu tách thành nhiều group, hãy chấp nhận và kiểm tra độ trễ giữa các lần cập nhật hoặc thiết kế để các rule không phụ thuộc vào thứ tự không được bảo đảm.

## 4. Quy ước đặt tên recording metric

Tên recording metric cần thể hiện cấp tổng hợp, metric cơ sở và phép biến đổi. Một quy ước thường dùng là:

    level:metric:operations

Ví dụ:

- service:http_requests:rate5m
- service:http_request_errors:rate5m
- service:http_error_ratio:rate5m
- instance:cpu_usage:ratio5m
- cluster:memory_working_set_bytes:sum

Trong đó:

- **level:** cấp tổng hợp hoặc phạm vi như instance, service, cluster, region.
- **metric:** đại lượng đang đo, nên giữ tên gốc đủ nhận biết.
- **operations:** phép biến đổi như rate5m, sum, ratio hoặc quantile.

Tên cần giúp người đọc hiểu metric đại diện cho dữ liệu gì mà không phải mở rule file ngay lập tức. Nếu cửa sổ là một phần của ý nghĩa, hãy thể hiện nó trong tên, ví dụ rate5m hoặc rate1h. Nếu phép tính là tỷ lệ, hãy đặt tên phản ánh ratio thay vì dùng hậu tố rate gây hiểu nhầm rằng kết quả là tốc độ mỗi giây.

Đơn vị cần nhất quán. Một metric kết thúc bằng _bytes nên biểu diễn byte; một metric kết thúc bằng _seconds nên biểu diễn giây. Tốc độ byte mỗi giây nên được đặt tên rõ là bytes_per_second hoặc theo quy ước metric nội bộ đã thống nhất. Không đổi đơn vị mà vẫn giữ tên khiến consumer hiểu sai.

Không dùng một tên recording metric cho hai biểu thức có ý nghĩa khác nhau. Nếu định nghĩa thay đổi đáng kể, ví dụ từ request rate tại gateway sang request rate hoàn tất ở ứng dụng, hãy cân nhắc tên mới. Time series lịch sử của tên cũ vẫn tồn tại; nếu ghi dữ liệu mới với ngữ nghĩa khác dưới cùng tên, dashboard có thể nối hai giai đoạn không tương đương.

## 5. Ví dụ hoàn chỉnh: chuẩn hóa request rate và error ratio

Giả sử ứng dụng checkout xuất counter http_requests_total với các label service, job, instance và code. Đội vận hành cần ba phép tính dùng chung:

1. Tổng tốc độ request theo service.
2. Tổng tốc độ phản hồi 5xx theo service.
3. Tỷ lệ lỗi 5xx trên tổng request.

Có thể định nghĩa:

    groups:
      - name: checkout-service-metrics
        interval: 30s
        rules:
          - record: service:http_requests:rate5m
            expr: |
              sum by (service) (
                rate(http_requests_total{job="checkout"}[5m])
              )

          - record: service:http_request_errors:rate5m
            expr: |
              sum by (service) (
                rate(http_requests_total{
                  job="checkout",
                  code=~"5.."
                }[5m])
              )

          - record: service:http_error_ratio:rate5m
            expr: |
              service:http_request_errors:rate5m
              /
              service:http_requests:rate5m

Ba rule nằm trong cùng group. Hai rule rate được khai báo trước; rule tỷ lệ đứng sau sử dụng kết quả của chúng. Các series đầu ra đều được tổng hợp theo service nên phép chia ghép đúng label service.

Dashboard có thể dùng service:http_requests:rate5m để hiển thị RPS và service:http_error_ratio:rate5m để hiển thị error ratio. Alert có thể dùng cùng recording metric:

    groups:
      - name: checkout-service-alerts
        rules:
          - alert: CheckoutHighErrorRatio
            expr: |
              service:http_error_ratio:rate5m > 0.03
              and on (service)
              service:http_requests:rate5m > 5
            for: 5m
            labels:
              severity: page
              team: checkout-oncall
            annotations:
              summary: Checkout error ratio is high
              description: Verify request volume, affected routes and dependencies.

Trong ví dụ này, alert chỉ khớp khi error ratio vượt 3% và request rate lớn hơn 5 request mỗi giây. Các giá trị chỉ minh họa; cần hiệu chỉnh theo SLO, lưu lượng và mức ảnh hưởng thực tế.

Cần hiểu rằng phép chia có thể không tạo series nếu mẫu số không tồn tại. Nếu mẫu số bằng 0, kết quả có thể là NaN hoặc không hữu ích cho alert. Không nên tự động biến trường hợp này thành 0% lỗi vì như vậy sẽ đánh đồng không có request với mọi request đều thành công. Hãy có chính sách riêng cho no traffic, ít lưu lượng và telemetry failure.

## 6. Thiết kế label đầu ra có kiểm soát

Label quyết định danh tính của một time series. Recording rule có thể tổng hợp, giữ lại hoặc thêm label. Đây là một phần quan trọng của hợp đồng dữ liệu.

Ví dụ:

    sum by (service, region) (
      rate(http_requests_total[5m])
    )

Kết quả giữ lại hai label service và region. Nếu dashboard cần xem theo service trên toàn bộ region, có thể tạo một recording rule khác tổng hợp chỉ theo service. Không nên dùng một metric có nhãn quá chi tiết rồi bắt mọi consumer tự tổng hợp lại nếu có thể chuẩn hóa ở tầng recording rule.

Một số nguyên tắc:

- Giữ label cần thiết cho câu hỏi vận hành: service, region, environment hoặc instance tùy cấp tổng hợp.
- Loại bỏ label không cần thiết khi tổng hợp để giảm cardinality.
- Không đưa request_id, user_id, session_id, trace_id hoặc URL động vào recording series.
- Dùng cùng tập label giữa tử số và mẫu số trước khi chia tỷ lệ.
- Tránh thêm label cố định trùng tên với label đã có nếu không có chủ đích rõ.
- Không gộp environment production và staging vào cùng series nếu dashboard hoặc alert cần tách biệt.
- Chỉ giữ instance nếu cần điều tra hoặc định tuyến ở cấp instance; nếu mục tiêu là SLO toàn service, có thể tổng hợp ở cấp service.

Nếu recording rule có labels bổ sung, cần biết rằng chúng được áp dụng lên kết quả và có thể ghi đè label cùng tên. Ví dụ thêm label team=checkout-oncall có thể hữu ích cho routing, nhưng thêm label service khác với service do biểu thức tạo ra có thể khiến kết quả mất tính chính xác. Không dùng label để sửa lỗi logic của phép tổng hợp.

### Cardinality và chi phí lưu trữ

Recording rule lưu sample mới theo từng chu kỳ đánh giá. Nếu biểu thức trả về hàng chục nghìn series, số lượng sample mới được ghi mỗi phút cũng tăng theo. Một rule có thể làm truy vấn dashboard nhanh hơn nhưng đồng thời tăng dung lượng TSDB và chi phí ingest.

Trước khi ghi sẵn, hãy hỏi:

- Kết quả có bao nhiêu series?
- Có thực sự cần mọi label đầu vào không?
- Có thể tổng hợp ở service, region hoặc cluster thay vì instance/endpoint/user không?
- Rule có được nhiều consumer dùng đủ thường xuyên để bù chi phí lưu trữ không?
- Có rule tương tự đã tồn tại trong hệ thống không?

Recording rule không tự giảm cardinality. Chỉ biểu thức aggregation hoặc lựa chọn label phù hợp mới giảm số series đầu ra.

## 7. Thứ tự phụ thuộc và chu kỳ đánh giá

Khi nhiều recording rule phụ thuộc nhau, cần thiết kế thứ tự rõ ràng.

Ví dụ:

- Rule A tính tốc độ request.
- Rule B tính tốc độ lỗi.
- Rule C chia B cho A để tạo error ratio.
- Rule D dùng error ratio và request rate để tính điều kiện SLO.

Nếu các rule phụ thuộc được đặt trong cùng group, khai báo A và B trước C, rồi C trước D. Các rule trong group được chạy theo thứ tự tại cùng evaluation timestamp.

Không nên chia A, B và C sang nhiều group rồi giả định tất cả hoàn thành cùng lúc. Group có lịch và quá trình đánh giá riêng. Nếu một group chậm hoặc lỗi, consumer có thể đọc sample cũ hơn dự kiến.

Evaluation interval cũng cần phù hợp với range window. Ví dụ rate5m được ghi mỗi 30 giây sẽ tạo một điểm mỗi 30 giây, nhưng mỗi điểm vẫn phản ánh trung bình của 5 phút gần nhất. Cửa sổ 5 phút không có nghĩa rule chỉ chạy mỗi 5 phút.

Một số yếu tố cần cân nhắc:

- **Scrape interval:** tần suất dữ liệu nguồn được thu thập.
- **Rule evaluation interval:** tần suất recording rule được tính.
- **Range window:** khoảng dữ liệu đầu vào mà rate hoặc hàm tổng hợp sử dụng.
- **Query freshness:** sample recording gần nhất có đủ mới cho alert và dashboard không?
- **Rule evaluation duration:** group có hoàn thành trước chu kỳ tiếp theo không?

Nếu rule evaluation duration thường xuyên vượt interval, hệ thống có thể bị trễ đánh giá. Cần xem log và metric của Prometheus để xác định group nào quá tốn tài nguyên. Tăng interval có thể giảm tải nhưng cũng làm sample ghi sẵn cập nhật chậm hơn.

## 8. Chọn biểu thức đúng cho từng loại metric

Recording rule không thay đổi ngữ nghĩa của metric nguồn. Hãy chọn hàm đúng với loại dữ liệu:

- Counter tổng request: dùng rate() cho tốc độ hoặc increase() cho tổng lượng tăng trong cửa sổ.
- Counter tổng lỗi: tính rate riêng cho từng time series trước khi sum.
- Gauge queue depth: dùng giá trị hiện tại, avg_over_time(), max_over_time() hoặc deriv() tùy câu hỏi.
- Histogram latency: tổng hợp bucket theo le trước khi dùng histogram_quantile().
- Tỷ lệ: tính tử số và mẫu số với cùng phạm vi label, cửa sổ và đơn vị.

Ví dụ recording p95 latency:

    - record: service:http_request_duration_seconds:p95
      expr: |
        histogram_quantile(
          0.95,
          sum by (le, service) (
            rate(http_request_duration_seconds_bucket[5m])
          )
        )

Giữ label le trong aggregation là bắt buộc để histogram_quantile() có bucket. Nếu bỏ le, truy vấn không còn phân phối bucket đúng để ước lượng phân vị.

Ví dụ recording queue depth cao nhất trong 5 phút:

    - record: service:queue_depth:max5m
      expr: |
        max by (service) (
          max_over_time(queue_depth[5m])
        )

Đây là giá trị queue depth lớn nhất quan sát được trong cửa sổ 5 phút, không phải tốc độ queue tăng. Tên metric nên thể hiện rõ phép tính để tránh consumer diễn giải nhầm.

## 9. Sử dụng recording rule trong alert và dashboard

Recording rule nên được xem như lớp dữ liệu đã chuẩn hóa. Dashboard và alert nên dùng chung metric nếu chúng cần cùng một định nghĩa.

Ví dụ dashboard:

- Panel RPS dùng service:http_requests:rate5m.
- Panel error ratio dùng service:http_error_ratio:rate5m.
- Panel p95 dùng service:http_request_duration_seconds:p95.

Ví dụ alert:

    - alert: CheckoutHighErrorRatio
      expr: |
        service:http_error_ratio:rate5m > 0.03
        and on (service)
        service:http_requests:rate5m > 5
      for: 5m
      labels:
        severity: page
        team: checkout-oncall
      annotations:
        summary: Checkout error ratio is high
        description: Check the checkout SLI and affected dependencies.

Điều này giúp dashboard và alert không tự định nghĩa lại công thức theo các cách khác nhau. Nếu thay đổi cửa sổ hoặc định nghĩa lỗi, có thể cập nhật recording rule và kiểm tra consumer dùng chung.

Tuy nhiên, không nên tạo recording rule cho mọi biểu thức nhỏ. Một truy vấn chỉ dùng một lần, nhẹ và dễ hiểu có thể để trực tiếp trong dashboard hoặc alert. Hãy ưu tiên ghi sẵn những phép tính phức tạp, được dùng lặp lại hoặc cần thống nhất ngữ nghĩa giữa nhiều consumer.

## 10. Quản lý thay đổi ngữ nghĩa và tương thích

Recording metric là giao diện dữ liệu cho dashboard, alert và báo cáo. Khi đổi biểu thức, cần xem ảnh hưởng tới tất cả consumer.

Một số thay đổi có thể tương thích:

- Tối ưu PromQL nhưng giữ nguyên định nghĩa, đơn vị và label.
- Điều chỉnh cách viết biểu thức nhưng kết quả có cùng ngữ nghĩa.
- Sửa lỗi cú pháp mà không thay đổi ý nghĩa mong đợi.

Một số thay đổi có thể phá vỡ tương thích:

- Đổi từ request nhận ở gateway sang request hoàn tất ở ứng dụng.
- Đổi cửa sổ từ rate5m sang rate1h nhưng giữ nguyên tên metric.
- Thay đổi cách phân loại lỗi 4xx/5xx.
- Đổi cấp tổng hợp từ service sang region hoặc instance.
- Thay đổi đơn vị từ milliseconds sang seconds.
- Bỏ hoặc thêm label làm thay đổi cách ghép series.

Khi ý nghĩa thay đổi, nên tạo recording metric mới với tên phản ánh định nghĩa mới. Chạy song song trong thời gian xác minh, cập nhật dashboard và alert, rồi mới ngừng metric cũ theo quy trình quản lý thay đổi. Không ghi hai ngữ nghĩa khác nhau vào cùng tên chỉ để tránh sửa consumer.

Tài liệu rule nên ghi rõ chủ sở hữu, nguồn metric, định nghĩa, đơn vị, label đầu ra, cửa sổ và consumer quan trọng. Nếu rule phục vụ SLO, cần liên kết tới định nghĩa SLI/SLO mà nó hiện thực hóa.

## 11. Xử lý no data và lỗi của rule

Recording rule có thể không tạo sample trong một lần đánh giá nếu biểu thức không trả về series. Nguyên nhân có thể là:

- Target không được scrape.
- Series biến mất do label hoặc service discovery thay đổi.
- Mẫu số không có dữ liệu.
- Range vector không đủ sample cho rate().
- Metric nguồn đổi tên hoặc exporter ngừng xuất.
- Biểu thức bị lỗi hoặc group không hoàn tất.

Không nên tự động thay mọi kết quả rỗng bằng 0. Zero là một giá trị đo được; no data là không có bằng chứng. Hai trạng thái có ý nghĩa khác nhau.

Cần theo dõi:

- Sức khỏe target qua up.
- Sự tồn tại của metric nguồn quan trọng.
- Độ mới của recording sample.
- Lỗi và thời gian đánh giá rule group.
- Tỷ lệ series đầu ra so với kỳ vọng.
- Trường hợp mẫu số bằng 0 và ít lưu lượng.

Nếu một recording rule ngừng cập nhật, dashboard có thể hiển thị dữ liệu cũ như thể nó còn mới nếu người dùng không nhìn timestamp. Cần thiết kế dashboard và alert để nhận biết dữ liệu stale.

## 12. Kiểm thử và triển khai recording rule

Trước khi sử dụng rộng rãi, hãy xác minh cả cú pháp, kết quả số và hành vi khi dữ liệu bất thường.

### Kiểm tra cú pháp

Dùng promtool với cùng phiên bản hoặc phiên bản tương thích với Prometheus đang chạy:

    promtool check rules checkout-rules.yml

Lệnh này kiểm tra cấu trúc và cú pháp rule file. Nó không chứng minh biểu thức có ngữ nghĩa đúng hoặc dữ liệu đầu vào có tồn tại.

### Kiểm thử chuỗi mẫu

Có thể dùng promtool test rules để xác nhận biểu thức và alert với chuỗi dữ liệu mô phỏng:

    promtool test rules checkout-rules_test.yml

Bộ test nên bao gồm:

| Trường hợp | Dữ liệu cần kiểm tra | Kết quả mong đợi |
|---|---|---|
| Counter tăng bình thường | Nhiều mẫu tăng đều | Rate và increase đúng đơn vị |
| Counter reset | Một series giảm giữa cửa sổ | Rate không âm và reset được xử lý |
| Nhiều instance | Một instance reset, instance khác vẫn tăng | Rate từng series được tính trước khi tổng hợp |
| Error ratio | Có request thành công và 5xx | Tỷ lệ khớp phép tính độc lập |
| Mẫu số bằng 0 | Không có request trong cửa sổ | Không giả định 0% lỗi |
| Series mất | Target hoặc label biến mất | No data được nhận diện |
| Histogram | Nhiều bucket và nhiều instance | p95 được tổng hợp theo le và service |
| Label mismatch | Tử số và mẫu số có label không khớp | Phép chia không tạo kết quả sai hoặc mất series ngoài dự kiến |
| Rule dependency | Rule downstream dùng rule upstream | Thứ tự và evaluation timestamp cho kết quả mong đợi |

### So sánh trước khi chuyển consumer

Một cách triển khai an toàn:

1. Tạo recording rule và kiểm tra cú pháp.
2. Chạy song song truy vấn gốc và recording metric trên cùng khoảng thời gian.
3. So sánh giá trị, label, đơn vị, độ mới và số lượng series.
4. Kiểm tra các trường hợp reset, ít lưu lượng và no data.
5. Chuyển một dashboard hoặc alert thử nghiệm sang dùng recording metric.
6. Theo dõi query performance, rule evaluation duration và dung lượng series mới.
7. Chuyển các consumer còn lại sau khi kết quả ổn định.
8. Loại bỏ biểu thức cũ khi không còn consumer sử dụng và đã có kế hoạch rollback.

Không chỉ kiểm tra một thời điểm. Hãy so sánh qua các khoảng tải bình thường, tải cao, restart và deployment để phát hiện khác biệt chỉ xuất hiện ở điều kiện đặc biệt.

## 13. Những lỗi thường gặp

- **Ghi sẵn một biểu thức sai.** Sai số được tái sử dụng rộng hơn và khó phát hiện hơn nếu không kiểm thử consumer.
- **Đặt tên metric không thể hiện ngữ nghĩa.** Người dùng nhầm rate, ratio, sum hoặc đơn vị.
- **Tổng hợp trước khi xử lý counter reset.** Mức tăng của series khác có thể che giấu reset.
- **Label đầu ra không khớp.** Phép chia hoặc join downstream mất series hoặc ghép sai đối tượng.
- **Phụ thuộc giữa nhiều group.** Không có bảo đảm về thứ tự đánh giá giữa các group độc lập.
- **Cardinality quá cao.** Recording rule tạo thêm nhiều series và tăng chi phí lưu trữ.
- **Dùng cùng tên cho định nghĩa mới.** Dữ liệu lịch sử và dữ liệu hiện tại có ngữ nghĩa khác nhau.
- **Đặt evaluation interval quá ngắn.** Rule group có thể tốn tài nguyên và không hoàn thành đúng chu kỳ.
- **Đặt interval quá dài.** Dashboard và alert đọc dữ liệu ghi sẵn chậm hơn yêu cầu vận hành.
- **Biến no data thành zero.** Che giấu lỗi telemetry hoặc mất target.
- **Không kiểm tra recording sample bị stale.** Consumer có thể dựa vào dữ liệu cũ.
- **Tạo rule cho mọi truy vấn.** Tăng độ phức tạp và storage mà không có lợi ích tái sử dụng rõ ràng.

## 14. Tự kiểm tra

1. Recording rule khác alerting rule ở mục đích và kết quả như thế nào?
2. Vì sao cần tính rate cho từng counter series trước khi sum theo service?
3. Tên service:http_requests:rate5m thể hiện những thông tin gì?
4. Vì sao các rule phụ thuộc tức thời nên được đặt trong cùng group và theo đúng thứ tự?
5. Điều gì có thể xảy ra nếu label của tử số và mẫu số không khớp?
6. Vì sao recording rule không tự động làm giảm cardinality?
7. Khi nào cần tạo tên recording metric mới thay vì sửa biểu thức dưới tên cũ?
8. Những trường hợp nào cần có trong promtool test rules?
9. Vì sao không nên thay no data bằng 0?
10. Cần so sánh những yếu tố nào trước khi chuyển dashboard và alert sang dùng recording metric?

**Gợi ý trả lời:** Recording rule lưu kết quả PromQL thành time series mới; alerting rule tạo trạng thái cảnh báo khi điều kiện khớp. Tính rate từng series giúp xử lý reset độc lập trước khi tổng hợp. Tên metric thể hiện cấp service, metric request và phép tính rate trên cửa sổ 5 phút. Các rule cùng group được đánh giá tuần tự theo thứ tự khai báo; giữa các group không nên giả định có thứ tự đồng bộ. Label không khớp có thể làm phép chia không tạo series hoặc ghép sai. Cardinality chỉ giảm khi biểu thức tổng hợp và loại bỏ label phù hợp. Khi thay đổi ngữ nghĩa, đơn vị, cửa sổ hoặc cấp tổng hợp, nên dùng tên mới. Test cần bao gồm counter reset, nhiều instance, mẫu số bằng không, series mất, histogram và dependency. No data không chứng minh giá trị bằng 0. Trước khi chuyển consumer, so sánh giá trị, label, đơn vị, độ mới, số series và hành vi ở các điều kiện tải khác nhau.

Recording rule là lớp dữ liệu dùng chung giữa telemetry, dashboard và cảnh báo. Khi định nghĩa rõ ngữ nghĩa, đặt tên và label có kiểm soát, sắp xếp dependency, theo dõi chi phí và kiểm thử trước khi chuyển consumer, đội vận hành có thể tái sử dụng phép tính một cách nhất quán mà vẫn giữ được độ tin cậy của tín hiệu cảnh báo.
