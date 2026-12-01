# Kiểm tra chi phí truy vấn và tính đúng đắn khi dữ liệu lớn

Một truy vấn PromQL dùng được trên vài máy chưa chắc vận hành tốt khi dịch vụ có hàng trăm cluster, hàng nghìn instance và nhiều nhãn biến động. Khi dữ liệu tăng, truy vấn có thể đọc quá nhiều chuỗi thời gian, tạo vector trung gian lớn, chạy lặp lại ở từng bước đánh giá hoặc ghép các tập dữ liệu với cardinality cao. Kết quả là dashboard chậm, rule evaluation trễ, Prometheus tiêu thụ nhiều CPU và bộ nhớ, thậm chí cảnh báo quan trọng không được đánh giá đúng hạn.

Chi phí truy vấn và tính đúng đắn luôn phải được xem cùng nhau. Một truy vấn nhanh nhưng gộp mất region cần cảnh báo là truy vấn sai. Một truy vấn đúng về ý nghĩa nhưng quét toàn bộ lịch sử mỗi lần đánh giá có thể làm hệ thống giám sát quá tải. Mục tiêu là truy vấn đủ hẹp, tính đúng trên đúng phạm vi, giữ các nhãn cần thiết và có chi phí phù hợp với tần suất chạy.

Sau bài học này, bạn có thể:

- Ước lượng những yếu tố làm tăng chi phí của truy vấn PromQL.
- Giảm số chuỗi và số mẫu cần đọc bằng selector, aggregation và cửa sổ hợp lý.
- Nhận diện cardinality cao, label churn và phép ghép vector gây bùng nổ dữ liệu trung gian.
- Giữ đúng ngữ nghĩa counter, gauge, histogram và phạm vi numerator/denominator.
- Dùng recording rules khi một biểu thức tốn kém được tái sử dụng thường xuyên.
- Đo, kiểm thử và theo dõi chi phí truy vấn trước khi đưa alert rule vào production.

## 1. Chi phí của một truy vấn đến từ đâu?

Prometheus lưu dữ liệu dưới dạng time series. Mỗi tổ hợp tên metric và labels tạo ra một chuỗi riêng. Khi truy vấn, Prometheus cần tìm các chuỗi khớp selector, đọc mẫu trong khoảng thời gian, thực hiện phép biến đổi và tạo kết quả.

Một cách hình dung đơn giản về chi phí:

~~~text
Chi phí truy vấn tăng theo:
  số time series được chọn
  × số mẫu cần đọc trên mỗi series
  × số lần biểu thức được đánh giá
  + chi phí tính toán và vector trung gian
~~~

Đây là mô hình tư duy, không phải công thức đo chính xác CPU hay RAM. Thực tế còn phụ thuộc index, cache, cấu trúc TSDB, hàm PromQL, số lượng nhãn, kiểu dữ liệu và mức độ đồng thời.

Các yếu tố quan trọng:

- **Series cardinality:** selector khớp càng nhiều time series thì hệ thống càng phải xử lý nhiều chuỗi.
- **Time range:** cửa sổ càng dài thường cần đọc càng nhiều mẫu trên mỗi series.
- **Evaluation step:** range query hoặc rule group đánh giá biểu thức nhiều lần; step càng nhỏ thì số lần đánh giá càng lớn.
- **Intermediate vectors:** phép aggregation, join và hàm tạo nhiều kết quả trung gian có thể cần thêm bộ nhớ và CPU.
- **Concurrency:** nhiều dashboard, người dùng và rule cùng chạy truy vấn tốn kém có thể làm tăng tải tổng thể.
- **Query shape:** regex rộng, subquery lồng nhau, histogram nhiều bucket và vector matching phức tạp có thể tăng công việc.

Một truy vấn instant được đánh giá tại một thời điểm. Một range query đánh giá biểu thức lặp lại theo các bước trong khoảng thời gian. Một alert rule cũng được đánh giá lặp theo evaluation interval của rule group. Vì vậy, cùng một biểu thức có thể có chi phí rất khác tùy cách gọi và tần suất chạy.

## 2. Cardinality: số chuỗi thời gian quyết định quy mô dữ liệu

Cardinality là số lượng chuỗi thời gian riêng biệt được tạo ra bởi metric và các tổ hợp labels. Ví dụ, metric requests_total có labels service, region, status và instance. Số chuỗi có thể tăng theo tích số giá trị của các nhãn:

\[
\text{Series} \approx
|\text{service}| \times
|\text{region}| \times
|\text{status}| \times
|\text{instance}|
\]

Đây là ước lượng tối đa nếu mọi tổ hợp đều tồn tại. Trong thực tế chỉ các tổ hợp xuất hiện mới tạo series, nhưng tích số giúp nhận ra nhãn nào có thể làm cardinality tăng mạnh.

Ví dụ, nếu có 20 service, 5 region, 6 status và 100 instance, số tổ hợp lý thuyết có thể lên tới 600.000 series cho một metric. Thêm nhãn request_id có hàng triệu giá trị sẽ làm số chuỗi tăng không kiểm soát.

### Nhãn nào nên tránh?

Tránh đưa các giá trị gần như duy nhất cho từng request hoặc người dùng vào labels:

- user_id, account_id, order_id, request_id.
- URL đầy đủ chứa path parameter hoặc query string.
- Nội dung exception, message lỗi hoặc SQL statement.
- Timestamp, UUID hoặc giá trị ngẫu nhiên.

Các thông tin này phù hợp hơn với logs hoặc traces, nơi có thể tìm theo ID khi điều tra. Metrics nên dùng nhãn có tập giá trị hữu hạn, ổn định và hữu ích cho quyết định vận hành.

### Label churn

Label churn xảy ra khi nhãn hoặc giá trị nhãn thay đổi liên tục, khiến nhiều series mới được tạo theo thời gian. Ví dụ, một nhãn pod có giá trị khác mỗi lần workload được tạo lại có thể làm số series tăng dù số replica đồng thời không đổi. Churn làm tăng index, dữ liệu cần lưu và công việc truy vấn lịch sử.

Hãy kiểm tra cả cardinality hiện tại và tốc độ tạo series mới. Một hệ thống có số series đang hoạt động vừa phải vẫn có thể tạo lượng churn lớn do deploy thường xuyên, job ngắn hạn hoặc labels không ổn định.

### Dùng aggregation để giới hạn kết quả

Nếu mục tiêu là tốc độ request theo service và region, hãy giữ đúng hai chiều đó:

~~~promql
sum by (service, region) (
  rate(http_requests_total[5m])
)
~~~

Aggregation giảm số series kết quả và loại bỏ các nhãn không cần thiết. Tuy nhiên, Prometheus vẫn cần đọc những series đầu vào phù hợp với selector. Vì vậy, aggregation giúp giảm vector đầu ra và công việc phía sau, nhưng không thể thay thế selector đủ hẹp.

Không gộp nhãn trước khi xác định phạm vi cần điều tra. Nếu sự cố chỉ ảnh hưởng một region, truy vấn tổng toàn cầu có thể che khuất tác động. Hãy giữ service, cluster hoặc region nếu các chiều đó quyết định owner, mức ảnh hưởng hoặc route.

## 3. Viết selector đủ hẹp

Selector xác định những series được truy vấn. Một selector cụ thể thường giúp Prometheus tìm đúng phạm vi dữ liệu nhanh và dễ kiểm soát hơn selector rộng.

Ví dụ:

~~~promql
rate(http_requests_total{service="checkout", env="production"}[5m])
~~~

Truy vấn này giới hạn vào service checkout và môi trường production. Nếu chỉ dùng:

~~~promql
rate(http_requests_total[5m])
~~~

truy vấn có thể đọc mọi service, môi trường và component đang xuất metric cùng tên.

### Ưu tiên equality matcher khi có thể

Matcher bằng chính xác thường dễ hiểu và giới hạn rõ:

~~~promql
http_requests_total{service="checkout", region="ap-southeast-1"}
~~~

Regex hữu ích khi cần chọn một nhóm có quy ước tên:

~~~promql
http_requests_total{service=~"checkout|payment"}
~~~

Tránh regex quá rộng nếu có thể lọc theo metric hoặc nhãn cụ thể. Trong Prometheus, regex matcher được neo vào toàn bộ giá trị nhãn. Matcher =~".*" cũng khớp với nhãn không tồn tại hoặc giá trị rỗng; hãy hiểu rõ hành vi này khi dùng regex.

### Lọc sớm theo phạm vi nghiệp vụ

Một truy vấn cảnh báo thường chỉ cần một service, một environment hoặc một nhóm workload. Nếu alert dành cho checkout production, hãy thể hiện điều đó ngay trong selector thay vì đọc toàn bộ metric rồi mới lọc bằng phép toán phía sau.

Ví dụ truy vấn rộng:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
and on (service)
service_metadata{tier="critical"}
~~~

Nếu chỉ cần checkout, selector trực tiếp thường đơn giản và rẻ hơn:

~~~promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Join metadata vẫn có thể cần thiết khi phạm vi lựa chọn thực sự động. Khi đó, hãy kiểm tra cardinality và tính duy nhất của phía metadata trước khi ghép.

## 4. Chọn time range và evaluation step phù hợp

Range selector như [5m] xác định các mẫu lịch sử được dùng để tính toán. Evaluation step của range query xác định khoảng cách giữa các lần đánh giá biểu thức. Hai tham số này khác nhau.

Ví dụ, truy vấn dashboard 6 giờ với step 15 giây có khoảng 1.440 lần đánh giá. Nếu đổi step thành 1 phút, số lần đánh giá còn khoảng 360. Với một biểu thức nặng, chênh lệch này có thể rất lớn.

### Chọn range theo loại phép đo

- Counter dùng rate() hoặc increase() với range đủ mẫu để xử lý scrape interval và counter reset.
- Gauge dùng giá trị hiện tại hoặc các hàm over_time() theo thời gian cần xác nhận.
- Histogram dùng rate() trên bucket, sum và count trước khi tổng hợp hoặc tính quantile.
- SLI/burn rate dùng cửa sổ gắn với chính sách SLO và yêu cầu phản ứng.

Range quá ngắn có thể không có đủ mẫu. Một quy tắc kinh nghiệm phổ biến là chọn range ít nhất khoảng bốn lần scrape interval, sau đó kiểm tra theo tần suất scrape thực tế và độ ổn định của metric. Đây là điểm khởi đầu, không phải bảo đảm cho mọi hệ thống.

Range quá dài làm tăng số mẫu cần đọc và có thể làm mờ sự cố mới. Chọn khoảng thời gian dựa trên câu hỏi: cần phát hiện đợt lỗi hiện tại, xác nhận tình trạng kéo dài hay đánh giá mức tiêu hao trong kỳ SLO?

### Chọn step theo độ phân giải cần thiết

Step nhỏ giúp hiển thị thay đổi ngắn nhưng làm tăng số lần đánh giá. Step lớn giảm công việc nhưng có thể bỏ qua spike ngắn hoặc làm biểu đồ trông mượt hơn thực tế.

Đối với dashboard, step nên tương xứng với khoảng thời gian hiển thị và độ phân giải mà người xem cần. Đối với alert rule, evaluation interval cần đủ nhanh để đáp ứng thời gian phản ứng, nhưng không cần đánh giá dày hơn khả năng cập nhật của dữ liệu.

Đừng nhầm step của truy vấn range với scrape interval. Scrape interval là tần suất Prometheus lấy mẫu từ target; evaluation interval là tần suất rule được đánh giá; step là khoảng cách các điểm kết quả của range query.

## 5. Giữ đúng ngữ nghĩa khi tối ưu truy vấn

Tối ưu không được làm thay đổi ý nghĩa của tín hiệu. Các phép biến đổi phải theo loại metric và định nghĩa SLI.

### Counter: rate trước aggregation

Với counter từ nhiều instance, hãy tính rate từng series rồi mới sum:

~~~promql
sum by (service, cluster) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Không sum counter thô trước khi rate. Reset của một instance có thể bị che bởi mức tăng của instance khác, khiến tốc độ tính ra sai.

### Gauge: không dùng phép biến đổi dành cho counter

Nếu queue_depth là gauge, giá trị hiện tại có thể được so sánh trực tiếp:

~~~promql
max by (queue, cluster) (queue_depth) > 1000
~~~

Nếu cần xác nhận queue luôn cao trong 10 phút:

~~~promql
min_over_time(queue_depth[10m]) > 1000
~~~

Không dùng rate() chỉ vì muốn truy vấn “nhanh hơn”. Rate của gauge biểu diễn tốc độ thay đổi, không phải số công việc đang chờ.

### Histogram: tổng hợp bucket trước khi tính quantile

Với classic histogram, giữ nhãn le khi tổng hợp bucket:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, cluster, le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

Không tính p95 từng instance rồi lấy trung bình để ra p95 toàn service. Quantile không phải đại lượng có thể cộng hoặc trung bình theo cách đó. Hãy gộp bucket counts rồi mới tính quantile.

### Tử số và mẫu số phải cùng phạm vi

Tỷ lệ lỗi phải dùng cùng service, region, cluster và cửa sổ ở cả tử số lẫn mẫu số. Nếu tử số lọc production nhưng mẫu số bao gồm cả staging, kết quả không còn là error ratio của production.

Ví dụ:

~~~promql
sum by (service, region) (
  rate(http_requests_total{env="production", status=~"5.."}[5m])
)
/
sum by (service, region) (
  rate(http_requests_total{env="production"}[5m])
)
~~~

Trước khi tối ưu, hãy xác định numerator và denominator đang đếm cùng một tập eligible events. Không đánh đổi tính đúng của SLI để giảm vài phép toán.

## 6. Cẩn thận với vector matching và join

PromQL có thể ghép hai vector theo labels bằng các toán tử như and, or, unless và các phép toán số học. Các tùy chọn on(), ignoring(), group_left và group_right xác định cách ghép series.

Một phép ghép không đúng có thể:

- Ghép nhầm hai series có cùng một nhãn nhưng khác phạm vi.
- Tạo nhiều kết quả do một-nhiều hoặc nhiều-nhiều ngoài dự kiến.
- Làm mất nhãn cần cho routing.
- Tạo vector trung gian lớn, tăng chi phí CPU và RAM.

### Kiểm tra tính duy nhất trước khi dùng group_left

Giả sử metric request có nhiều series theo instance, còn metadata service có một series cho mỗi service:

~~~promql
sum by (service, instance) (
  rate(http_requests_total[5m])
)
* on (service) group_left(team)
service_team_info
~~~

Phép ghép này chỉ hợp lệ khi phía service_team_info có tối đa một series cho mỗi service theo khóa service. Nếu metadata có nhiều series cùng service do thêm region hoặc version mà khóa join không phản ánh các chiều đó, kết quả có thể lỗi many-to-many hoặc ghép sai.

Trước khi thêm group_left, kiểm tra số series theo khóa:

~~~promql
count by (service) (service_team_info) > 1
~~~

Nếu kết quả có series, khóa service chưa đủ duy nhất. Hãy bổ sung nhãn vào on() hoặc sửa dữ liệu metadata để phản ánh đúng quan hệ.

Không dùng join metadata chỉ để thêm nhãn nếu có thể gắn team hoặc owner ngay trong instrumentation hay recording rule với quy ước ổn định. Mọi join cần có lý do và được kiểm tra cardinality.

## 7. Subquery, nested function và biểu thức lặp

Subquery cho phép đánh giá một biểu thức theo range và step riêng. Nó hữu ích cho các phép tính phức tạp, nhưng có thể đắt nếu lồng nhiều lớp hoặc chọn cửa sổ dài với step nhỏ.

Ví dụ:

~~~promql
max_over_time(
  (
    sum by (service) (rate(http_requests_total[5m]))
  )[6h:30s]
)
~~~

Biểu thức tính tốc độ request mỗi 30 giây trong 6 giờ rồi lấy giá trị lớn nhất. Với nhiều service và một khoảng dài, số lần đánh giá bên trong subquery tăng đáng kể.

Hãy cân nhắc:

- Có thực sự cần độ phân giải 30 giây cho toàn bộ 6 giờ không?
- Có thể dùng một recording rule đã tính rate theo interval ổn định không?
- Có thể dùng max_over_time() trực tiếp trên recording series thay vì lặp lại biểu thức nặng không?
- Kết quả có cần giữ từng service hay chỉ một nhóm service?

Tránh lồng subquery nhiều tầng nếu không có lý do rõ. Hãy chạy từng phần, xem số series và thời gian thực thi trước khi kết hợp.

## 8. Recording rules: tính trước biểu thức được dùng thường xuyên

Recording rule lưu kết quả của một biểu thức PromQL dưới một tên metric mới theo lịch đánh giá. Chúng hữu ích khi nhiều dashboard hoặc alert cùng dùng một phép tính tốn kém, ví dụ request rate theo service hoặc SLO burn rate.

Ví dụ:

~~~yaml
groups:
  - name: service-recording-rules
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, cluster) (
            rate(http_requests_total[5m])
          )
~~~

Sau đó dashboard hoặc alert có thể dùng:

~~~promql
service:http_requests:rate5m
~~~

Recording rule giúp tránh tính lại cùng biểu thức trong nhiều truy vấn. Tuy nhiên, chúng cũng tiêu thụ tài nguyên và tạo series mới. Cần:

- Chỉ ghi trước các phép tính được dùng lặp lại hoặc có chi phí đáng kể.
- Chọn labels đầu ra có cardinality hợp lý.
- Đặt interval phù hợp với độ mới dữ liệu cần thiết.
- Đặt tên nhất quán, mô tả đơn vị và cửa sổ.
- Kiểm tra rule không phụ thuộc vào một metric có thể mất dữ liệu mà không có chính sách no-data.
- Tránh tạo recording rule cho mọi tổ hợp nhãn nếu không có người dùng.

Recording rule không tự sửa được truy vấn sai. Nếu biểu thức gốc gộp nhầm region hoặc xử lý counter sai, recording rule chỉ lưu kết quả sai nhanh hơn.

## 9. Đo và chẩn đoán chi phí truy vấn

Không nên tối ưu chỉ dựa trên cảm giác. Hãy quan sát truy vấn thực tế và đo trước/sau thay đổi.

Các dấu hiệu cần theo dõi:

- Thời gian thực thi query.
- Số series và số samples được xử lý nếu phiên bản/công cụ hiển thị thống kê.
- CPU và bộ nhớ của Prometheus.
- Thời gian rule evaluation và số lần evaluation bị trễ hoặc bỏ lỡ.
- Số query timeout hoặc bị giới hạn bởi max samples.
- Tải query đồng thời từ dashboard, API và rule groups.

Prometheus có query log để ghi lại truy vấn được thực thi; cấu hình và vị trí file log tùy phiên bản và cách triển khai. Query log giúp tìm biểu thức chạy thường xuyên, chạy lâu hoặc có phạm vi quá rộng. Có thể dùng giao diện Prometheus expression browser để thử truy vấn và xem thống kê thực thi nếu phiên bản đang chạy hỗ trợ.

Một số giới hạn vận hành có thể được cấu hình như thời gian query tối đa, số samples tối đa hoặc mức đồng thời. Các giới hạn này bảo vệ hệ thống khỏi truy vấn vượt khả năng. Không tăng giới hạn chỉ để làm một truy vấn kém hiệu quả chạy được; trước tiên hãy thu hẹp selector, range, step, cardinality và phép ghép.

### Quy trình đo trước và sau

1. Ghi lại biểu thức hiện tại, thời gian thực thi, phạm vi thời gian và kết quả mong đợi.
2. Chạy truy vấn với cùng thời gian, step và điều kiện tải để có phép so sánh công bằng.
3. Thay đổi một yếu tố mỗi lần: selector, aggregation, range, step hoặc recording rule.
4. So sánh cả kết quả dữ liệu và chi phí thực thi.
5. Kiểm tra các trường hợp biên như target mới, target mất, counter reset và traffic thấp.
6. Đưa truy vấn vào alert rule ở staging hoặc môi trường thử nghiệm và theo dõi evaluation duration.

Không chỉ đo một lần trên cache nóng. Hãy quan sát nhiều lần và trong điều kiện tải tương tự môi trường vận hành.

## 10. Ví dụ tối ưu một truy vấn cảnh báo

Giả sử dashboard đang hiển thị error ratio cho mọi service, mọi environment, mọi region và mỗi instance. Truy vấn ban đầu:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[1h]))
/
sum(rate(http_requests_total[1h]))
~~~

Truy vấn có một số hạn chế:

- Không giới hạn service hoặc environment nên có thể quét phạm vi rất lớn.
- Gộp mọi region và service thành một tỷ lệ duy nhất, làm mất phạm vi sự cố.
- Cửa sổ một giờ có thể quá dài nếu mục tiêu là phát hiện nhanh.
- Không thể định tuyến riêng theo owner khi nhãn đã bị loại.

Nếu mục tiêu là cảnh báo checkout production theo cluster và region, truy vấn có thể viết:

~~~promql
sum by (service, cluster, region) (
  rate(http_requests_total{
    service="checkout",
    env="production",
    status=~"5.."
  }[5m])
)
/
sum by (service, cluster, region) (
  rate(http_requests_total{
    service="checkout",
    env="production"
  }[5m])
)
~~~

Truy vấn mới có phạm vi rõ, giữ lại nhãn cần định tuyến và dùng cửa sổ ngắn hơn. Tuy nhiên, nó chỉ đúng nếu metric có các nhãn như giả định, status 5xx là bad event theo SLI và cả hai vế dùng cùng tập request đủ điều kiện. Cần bổ sung điều kiện traffic/no-data và đánh giá cửa sổ theo scrape interval trước khi triển khai.

Tối ưu không chỉ là giảm thời gian. Kết quả sau tối ưu còn phải trả lời đúng câu hỏi ban đầu và bảo toàn các chiều vận hành quan trọng.

## 11. Những lỗi thường gặp khi truy vấn dữ liệu lớn

- **Selector quá rộng:** đọc mọi service và environment dù alert chỉ áp dụng một dịch vụ.
- **Nhãn cardinality cao:** user ID, request ID hoặc URL động làm số series tăng mạnh.
- **Label churn:** tên pod, job ngắn hạn hoặc giá trị nhãn biến đổi liên tục làm tăng series mới.
- **Aggregation quá sớm:** gộp mất region, cluster hoặc service cần dùng cho phân tích và routing.
- **Rate sau sum:** che counter reset giữa các instance.
- **Join không có khóa duy nhất:** gây many-to-many hoặc nhân số kết quả.
- **Subquery quá dày:** step nhỏ và range dài tạo nhiều lần đánh giá.
- **Histogram quá nhiều bucket hoặc nhãn:** tăng số series và chi phí tính quantile.
- **Recording rule tràn lan:** tạo thêm dữ liệu và công việc đánh giá mà không có truy vấn nào tái sử dụng.
- **Range query step quá nhỏ:** tạo nhiều điểm đánh giá hơn mức cần thiết cho dashboard.
- **Tăng query limit để che vấn đề:** có thể làm Prometheus tiêu thụ nhiều tài nguyên hơn và ảnh hưởng query khác.
- **Tối ưu mà không so sánh kết quả:** truy vấn nhanh hơn nhưng làm sai tỷ lệ hoặc mất phạm vi sự cố.

## 12. Kiểm thử tính đúng đắn khi dữ liệu lớn

Một truy vấn cần được kiểm thử cả trên quy mô đại diện và các trường hợp biên.

| Tình huống | Điều cần xác minh |
|---|---|
| Tăng số instance gấp 10 lần | Kết quả tổng hợp vẫn đúng; thời gian query và rule evaluation vẫn trong giới hạn. |
| Một instance counter reset | Rate toàn service không giảm sai hoặc tạo spike giả. |
| Một region mất telemetry | Truy vấn không âm thầm coi vùng thiếu dữ liệu là không có lỗi. |
| Traffic thấp hoặc mẫu số bằng 0 | Không tạo tỷ lệ sai; no-data được xử lý riêng. |
| Thêm một nhãn có nhiều giá trị | Cardinality và số alert instance không tăng ngoài dự kiến. |
| Metadata có nhiều dòng cho cùng service | Join phát hiện khóa không duy nhất hoặc không tạo kết quả nhân bản. |
| Histogram có bucket thưa | Quantile và tỷ lệ dưới ngưỡng được hiểu đúng giới hạn chính xác. |
| Thay đổi scrape interval | Range selector vẫn có đủ mẫu cho rate. |
| Dashboard dùng step khác nhau | Biểu đồ không làm mất spike quan trọng hoặc tạo tải không cần thiết. |
| Rule evaluation chạy đồng thời | Không có nhóm rule thường xuyên trễ hoặc bỏ lỡ chu kỳ. |

Với alert rules, dùng promtool check rules để kiểm tra cấu trúc và promtool test rules để xác minh trạng thái theo dữ liệu mẫu. Bộ test nên bao gồm counter reset, series biến mất, traffic thấp, nhiều instance và nhãn phân vùng. Kiểm tra cú pháp không chứng minh truy vấn có chi phí chấp nhận được trên dữ liệu production; cần đo riêng trong môi trường có quy mô đại diện.

## 13. Checklist trước khi triển khai truy vấn

- [ ] Mục tiêu và phạm vi truy vấn được mô tả rõ.
- [ ] Selector giới hạn đúng service, environment và phạm vi cần bảo vệ.
- [ ] Cardinality của metric và nhãn đã được xem xét.
- [ ] Không dùng nhãn có giá trị gần như duy nhất cho từng request hoặc người dùng.
- [ ] Range selector có đủ mẫu và phù hợp với scrape interval.
- [ ] Evaluation step tương xứng với độ phân giải cần thiết.
- [ ] Counter được rate/increase trước aggregation.
- [ ] Gauge và histogram dùng phép toán đúng ngữ nghĩa.
- [ ] Tử số và mẫu số cùng phạm vi và định nghĩa sự kiện.
- [ ] Histogram giữ nhãn le và tổng hợp bucket trước quantile.
- [ ] Join có khóa duy nhất và vector matching được kiểm chứng.
- [ ] Subquery và nested expression có lý do, range và step hợp lý.
- [ ] Recording rule chỉ được tạo khi có lợi ích tái sử dụng rõ.
- [ ] Đã đo query duration, samples và evaluation lag nếu có thể.
- [ ] Đã kiểm tra no-data, counter reset, target mất và dữ liệu thiếu.
- [ ] Alert giữ các nhãn owner, service, cluster hoặc region cần cho routing.
- [ ] Kết quả trước và sau tối ưu đã được so sánh về cả độ đúng và chi phí.

## Kết luận

Truy vấn PromQL trên dữ liệu lớn cần kiểm soát số series, số mẫu, số lần đánh giá và kích thước vector trung gian. Hãy giới hạn selector, tránh labels cardinality cao, chọn range và step phù hợp, giữ đúng ngữ nghĩa metric, kiểm tra vector matching và dùng recording rules cho phép tính tốn kém được tái sử dụng. Mỗi lần tối ưu phải xác minh cả chi phí lẫn kết quả nghiệp vụ. Một truy vấn tốt chạy ổn định ở quy mô thật và vẫn chỉ ra đúng dịch vụ, vùng ảnh hưởng cùng hành động mà đội trực cần thực hiện.
