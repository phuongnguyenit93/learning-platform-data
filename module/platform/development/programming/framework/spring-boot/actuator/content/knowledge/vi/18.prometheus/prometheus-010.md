# Kết nối dashboard Grafana và kiểm tra dữ liệu trước khi tạo cảnh báo

Một dashboard có biểu đồ không đồng nghĩa dữ liệu đã đủ tin cậy để phát cảnh báo. Sai data source, sai đơn vị, thiếu series hoặc truy vấn tổng hợp nhầm instance có thể tạo ra biểu đồ trông hợp lý nhưng dẫn tới cảnh báo giả hoặc bỏ sót sự cố.

Với Spring Boot Actuator, luồng quan sát thường là: ứng dụng xuất metrics, Prometheus scrape và lưu dữ liệu, Grafana truy vấn Prometheus để hiển thị. Bài học này hướng dẫn kết nối các thành phần, tạo một dashboard HTTP nhỏ và xác minh dữ liệu trước khi chuyển truy vấn thành điều kiện cảnh báo.

## 1. Hiểu đúng luồng kết nối

```mermaid
flowchart LR
    A[Spring Boot Actuator\n/actuator/prometheus] -->|Prometheus chủ động scrape| B[Prometheus\nLưu series theo thời gian]
    B -->|Grafana truy vấn API| C[Grafana\nExplore và dashboard]
    B -->|Query phục vụ đánh giá| D[Hệ thống đánh giá alert]
    D --> E[Thông báo theo chính sách]
```

Mũi tên mô tả luồng dữ liệu; trong mô hình pull, Prometheus là bên gửi request scrape tới ứng dụng, còn Grafana gửi request truy vấn tới Prometheus.

Grafana data source kiểu Prometheus phải trỏ tới **máy chủ Prometheus**, không trỏ tới `/actuator/prometheus`. Endpoint Actuator xuất exposition cho scrape; nó không cung cấp API truy vấn lịch sử mà Grafana cần.

| Thành phần | Ví dụ địa chỉ local | Vai trò |
|---|---|---|
| Ứng dụng Spring Boot | `http://localhost:8080` | Chạy nghiệp vụ và cung cấp Actuator |
| Endpoint scrape | `http://localhost:8080/actuator/prometheus` | Nguồn samples cho Prometheus |
| Prometheus | `http://localhost:9090` | Scrape, lưu và thực thi PromQL |
| Grafana | `http://localhost:3000` | Hiển thị và quản lý các chức năng quan sát tương ứng |

Các địa chỉ trên giả định mọi tiến trình chạy trực tiếp trên cùng máy. Khi dùng container hoặc máy khác, phải xét địa chỉ từ vị trí của từng tiến trình, không chỉ từ trình duyệt.

## 2. Chuẩn bị nguồn dữ liệu từ Spring Boot

Dự án cần Actuator và registry Prometheus, chẳng hạn với Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-actuator'
runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
```

Ví dụ cấu hình ứng dụng thử nghiệm:

```yaml
spring:
  application:
    name: checkout-service

management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
  metrics:
    tags:
      application: ${spring.application.name}
    distribution:
      percentiles-histogram:
        http.server.requests: true
      minimum-expected-value:
        http.server.requests: 5ms
      maximum-expected-value:
        http.server.requests: 10s
      slo:
        http.server.requests: 300ms,1s
```

Histogram được bật để dashboard có thể tính percentile cho HTTP timer. Nếu chỉ cần count và thời gian trung bình, không nhất thiết phải bật histogram cho mọi meter. Các ranh giới và miền trong ví dụ cần được điều chỉnh theo đặc điểm dịch vụ.

Sau khi khởi động, tạo một ít request nghiệp vụ rồi xác nhận endpoint export có metric HTTP. Một số meter hoặc tổ hợp tags chỉ xuất hiện khi hoạt động tương ứng đã xảy ra.

Exposure chỉ quyết định endpoint nào được công bố qua web. Quyền truy cập, authentication, cổng quản trị và giới hạn mạng phải phù hợp với cấu hình bảo mật của môi trường. Grafana không cần truy cập trực tiếp mọi endpoint quản trị để vẽ dashboard metrics.

## 3. Xác nhận Prometheus scrape thành công trước

Ví dụ `prometheus.yml` cho các tiến trình local:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: checkout-service
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ['localhost:8080']
```

Nếu Prometheus chạy trong container, `localhost:8080` là địa chỉ bên trong container Prometheus. Thay bằng hostname hoặc địa chỉ mà Prometheus truy cập được. Ví dụ hai container trong cùng mạng có thể dùng tên service như `checkout-app:8080` khi môi trường đã khai báo tên đó.

Kiểm tra trang trạng thái target của Prometheus và chạy:

```promql
up{job="checkout-service"}
```

Cần thấy các target dự kiến và giá trị phù hợp với kết quả scrape. `up = 1` cho biết scrape thành công; nó không tự xác nhận mọi chức năng nghiệp vụ đang khỏe mạnh.

Tiếp theo, xác nhận metric HTTP thật sự tồn tại:

```promql
http_server_requests_seconds_count{job="checkout-service"}
```

Nếu `up` đúng nhưng metric này không có, xem tên metric, bộ lọc meter và lưu lượng instrumentation trước khi chuyển sang Grafana. Chờ đủ các lần scrape để các truy vấn `rate` có đủ mẫu.

## 4. Thêm data source Prometheus trong Grafana

Trong phần quản lý data source của Grafana:

1. Thêm data source kiểu Prometheus.
2. Đặt tên dễ nhận diện, chẳng hạn `prometheus-local` hoặc tên môi trường.
3. Nhập URL gốc của máy chủ Prometheus, ví dụ `http://localhost:9090` khi Grafana backend chạy trực tiếp trên cùng máy.
4. Cấu hình authentication và TLS nếu máy chủ yêu cầu.
5. Thiết lập thông tin scrape interval phù hợp để các tính năng tạo cửa sổ truy vấn biết chu kỳ thu thập thực tế.
6. Lưu và chạy chức năng kiểm tra kết nối của data source.

Với Grafana chạy trong container, URL có thể là `http://prometheus:9090` khi hai service cùng một mạng và `prometheus` là tên đã cấu hình. Việc trình duyệt của người dùng mở được `localhost:9090` không chứng minh backend Grafana cũng truy cập được cùng địa chỉ.

| URL được cấu hình | Đánh giá |
|---|---|
| `http://localhost:9090` | Đúng nếu nhìn từ Grafana backend đây là máy chủ Prometheus |
| `http://prometheus:9090` | Đúng nếu hostname này phân giải và truy cập được trong mạng của Grafana |
| `http://localhost:8080/actuator/prometheus` | Không phải URL data source Prometheus |
| `http://localhost:3000` | Là Grafana trong ví dụ, không phải Prometheus |

Kiểm tra kết nối thành công mới chứng minh Grafana truy cập được API phù hợp. Nó chưa chứng minh target Spring Boot đã có dữ liệu, dashboard chọn đúng job hay các truy vấn nghiệp vụ trả đúng kết quả.

## 5. Dùng Explore để kiểm tra từng lớp dữ liệu

Trước khi dựng nhiều panel, dùng chế độ khám phá truy vấn của Grafana với đúng data source.

### 5.1. Bắt đầu từ truy vấn đơn giản

Chạy:

```promql
up
```

Sau đó thu hẹp:

```promql
up{job="checkout-service"}
```

Đọc các nhãn `job`, `instance` và nhãn môi trường nếu có. Xác nhận chúng đúng với deployment cần quan sát.

Nếu Prometheus có nhiều nguồn dữ liệu hoặc nhiều môi trường, một tên job giống nhau có thể chưa đủ để giới hạn phạm vi. Thêm các nhãn như cluster hoặc environment theo thiết kế thực tế, rồi dùng nhất quán trong các panel.

### 5.2. Kiểm tra dữ liệu thô trước phép biến đổi

Xem count HTTP thô:

```promql
http_server_requests_seconds_count{job="checkout-service"}
```

Sau đó xem tốc độ:

```promql
sum(
  rate(http_server_requests_seconds_count{job="checkout-service"}[5m])
)
```

Nếu count có nhưng rate chưa có, kiểm tra số mẫu trong cửa sổ, thời điểm ứng dụng mới khởi động và tình trạng scrape. Không tự thay thiếu dữ liệu bằng zero để biểu đồ có đường.

### 5.3. Chọn khoảng thời gian phù hợp

Bắt đầu với khoảng gần đây như `15m` hoặc `1h`, sau khi đã có đủ dữ liệu. Xác nhận đồng hồ của máy chủ và cách Grafana hiển thị múi giờ.

Phân biệt:

- Khoảng thời gian của dashboard: phạm vi trục thời gian đang xem.
- Cửa sổ `[5m]`: dữ liệu đầu vào của mỗi phép tính rate.
- Bước truy vấn: khoảng cách giữa các điểm Grafana yêu cầu.
- Chu kỳ refresh: tần suất Grafana gửi truy vấn mới.

Refresh mỗi `5 s` không tạo thêm samples nếu Prometheus chỉ scrape mỗi `15 s`. Tăng refresh quá nhanh có thể tăng truy vấn mà không bổ sung thông tin.

## 6. Tạo dashboard HTTP nhỏ với đơn vị rõ ràng

Một dashboard đầu tiên có thể gồm sáu góc nhìn. Dùng tên panel nêu rõ đại lượng, phạm vi và đơn vị thay vì chỉ ghi “Performance”.

### 6.1. Số target scrape thành công

```promql
sum(up{job="checkout-service"})
```

Panel có thể dùng kiểu số trạng thái để xem số target đang scrape thành công. Đối chiếu với số target kỳ vọng từ hệ thống triển khai; chỉ có một con số `2` chưa cho biết hai trên hai hay hai trên mười target.

Để xem từng target:

```promql
up{job="checkout-service"}
```

Giữ nhãn instance trong legend hoặc hiển thị dạng bảng. Tránh dùng phép giảm hoặc giá trị cũ còn lại khiến target đã mất dữ liệu vẫn trông như đang hoạt động.

### 6.2. Tốc độ request

```promql
sum(
  rate(http_server_requests_seconds_count{job="checkout-service"}[5m])
)
```

Đặt đơn vị request/giây. Đây là tốc độ hoàn tất các request được HTTP timer ghi nhận trong cửa sổ, không phải tổng request từ lúc khởi động.

### 6.3. Tỷ lệ HTTP 5xx

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="checkout-service", status=~"5[0-9][0-9]"
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    job="checkout-service"
  }[5m])
)
```

Truy vấn trả tỷ lệ `0–1`. Chọn cách hiển thị phần trăm tương ứng với miền `0–1`, hoặc nhân `100` rồi dùng cách hiển thị phần trăm `0–100`. Không áp cả hai lần chuyển đổi.

Ví dụ giá trị truy vấn `0.02` phải được đọc là `2%`, không phải `0.02%` hoặc `200%`.

### 6.4. Thời gian xử lý trung bình

```promql
sum(
  rate(http_server_requests_seconds_sum{job="checkout-service"}[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{job="checkout-service"}[5m])
)
```

Đơn vị là giây. Đặt đơn vị thời gian phù hợp để Grafana có thể hiển thị mili giây khi cần. Nếu tự nhân `1000`, phải đổi đơn vị panel sang mili giây tương ứng.

Tổng sum chia tổng count giữ trọng số lưu lượng của các instance; không lấy trung bình đơn giản các thời gian trung bình của từng instance.

### 6.5. p95 của thời gian HTTP

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-service"
    }[5m])
  )
)
```

Truy vấn này dành cho classic histogram và trả thời lượng theo đơn vị của bucket, ở đây là giây. Giữ `le` khi tổng hợp để không mất ranh giới bucket.

Nếu không có `_bucket`, kiểm tra histogram đã bật và meter đã phát sinh. Không thay bằng trung bình các p95 tính sẵn ở từng instance.

### 6.6. Lưu lượng theo route

```promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count{job="checkout-service"}[5m])
)
```

Hiển thị legend chứa route và phương thức. Kiểm tra `uri` là route chuẩn hóa như `/orders/{id}` nếu instrumentation hỗ trợ; đường dẫn động chứa mã đơn có thể làm số series tăng mạnh.

Tùy mục tiêu dashboard, loại trừ health check hoặc endpoint quản trị bằng cùng một chính sách ở các panel liên quan. Khi tính tỷ lệ lỗi, tử số và mẫu số phải cùng tập request đủ điều kiện.

## 7. Kiểm tra dữ liệu trước khi tin vào hình dạng biểu đồ

### 7.1. Kiểm tra đơn vị bằng một ví dụ có thể tính tay

Trong môi trường thử nghiệm, tạo một luồng có tổng `600` request trong khoảng một phút, tương ứng khoảng `10 request/s` khi lưu lượng đều. Tạo một phần nhỏ lỗi có chủ đích và so sánh tỷ lệ dự kiến.

Prometheus tính rate theo samples và ngoại suy tại biên cửa sổ, nên không yêu cầu từng điểm trùng một số nguyên tuyệt đối. Cần kiểm tra độ lớn, xu hướng và định nghĩa đại lượng.

### 7.2. Kiểm tra bộ lọc và chiều tổng hợp

Đối chiếu một instance hoặc route cụ thể trên Grafana với cùng truy vấn ở Prometheus. Nếu một bên tổng toàn cụm còn bên kia chỉ chọn một instance, hai số khác nhau có thể cùng đúng.

Kiểm tra cả các nhãn do scraper thêm vào. Một panel thiếu bộ lọc môi trường có thể gộp staging với production nếu chúng nằm trong cùng nguồn dữ liệu.

### 7.3. Kiểm tra raw data và query inspector

Khi hình vẽ khó hiểu, dùng chế độ bảng, dữ liệu kết quả hoặc công cụ kiểm tra truy vấn để xem:

- Truy vấn thực tế sau khi biến thay thế.
- Khoảng thời gian và bước truy vấn gửi tới backend.
- Các series và labels được trả về.
- Lỗi hoặc cảnh báo từ backend.
- Các phép chuyển đổi dữ liệu đang chạy trong panel.

Một phép biến đổi hoặc phép giảm phía panel có thể làm giá trị hiển thị khác kết quả PromQL trực tiếp. Cần hiểu phần đó trước khi dùng một con số làm ngưỡng.

## 8. Phân biệt zero, no data và scrape failure

Một đường không xuất hiện không tự mang nghĩa `0`.

| Trạng thái | Ví dụ | Cách đánh giá |
|---|---|---|
| Zero hợp lệ | Có samples counter ổn định, rate bằng zero | Không có sự kiện mới được ghi trong cửa sổ tương ứng |
| Series lỗi chưa có | Chưa từng tạo một tổ hợp `status=500` | Tử số lỗi có thể thiếu thay vì bằng zero |
| Không có lưu lượng | Mẫu số tỷ lệ lỗi bằng zero | Tỷ lệ không xác định, cần chính sách riêng |
| Thiếu samples | Ứng dụng mới chạy, cửa sổ quá ngắn | Chờ đủ scrape hoặc sửa cửa sổ |
| Scrape failure | Target còn được theo dõi nhưng `up=0` | Điều tra đường thu thập |
| Target biến mất | Không còn trong discovery | Đối chiếu số target kỳ vọng và lifecycle triển khai |
| Truy vấn sai | Sai job, nhãn, tên hoặc data source | Sửa phạm vi truy vấn |

Nếu dashboard cần hiển thị zero khi chưa có series lỗi nhưng dữ liệu tổng vẫn tồn tại, tạo zero theo các nhóm của chính mẫu số. Không dùng một zero chung để che mọi tình huống thiếu dữ liệu.

Không tăng mẫu số bằng một hằng số tùy ý chỉ để tránh chia cho zero, vì làm vậy thay đổi tỷ lệ, đặc biệt ở dịch vụ tải thấp.

Thiết kế panel nên để người vận hành nhận ra khoảng mất dữ liệu. Nối đường qua khoảng trống hoặc giữ giá trị cũ vô thời hạn có thể làm dashboard trông ổn định trong lúc hệ thống quan sát đã mất tín hiệu.

## 9. Biến dashboard giúp lọc, nhưng cần kiểm chứng cách thay thế

Sau khi dashboard cố định hoạt động đúng, có thể thêm biến cho job, application hoặc instance theo labels đang tồn tại.

Khi biến cho phép nhiều giá trị, truy vấn thường cần selector regex phù hợp thay vì phép bằng một giá trị duy nhất. Kiểm tra chuỗi query thực tế sau khi chọn nhiều mục hoặc chọn tất cả, tránh vô tình chọn quá rộng.

Một quy trình dễ kiểm soát:

1. Viết truy vấn với selector cố định và xác nhận đúng.
2. Chuyển một selector sang biến.
3. Thử một giá trị, nhiều giá trị và lựa chọn tất cả nếu có.
4. Đối chiếu số series và nhãn trả về.
5. Giữ mô tả rõ phạm vi đang chọn trên dashboard.

Không tạo biến dựa trên nhãn có cardinality không giới hạn như request ID. Một bộ lọc tiện thao tác không giải quyết được chi phí dữ liệu đã được thu thập.

## 10. Điều kiện đủ trước khi chuyển sang alert

Trước khi tạo cảnh báo từ một panel, cần xác minh các điểm sau.

### 10.1. Truy vấn có ngữ nghĩa ổn định

- Tên metric và labels đúng với nguồn thực tế.
- Counter được xử lý bằng rate trước khi tổng hợp.
- Tỷ lệ có tử số/mẫu số cùng cửa sổ và phạm vi.
- Đơn vị ngưỡng khớp đơn vị query.
- Percentile có bucket và độ phân giải đủ ở vùng cần đánh giá.

### 10.2. Query có thể chạy ngoài dashboard

Dashboard có thể dùng biến, transformations và phép tính hiển thị mà công cụ đánh giá alert không thực thi theo cùng cách. Grafana-managed alert rules không nên dựa vào các biến chọn của dashboard để xác định phạm vi đánh giá.

Khi tạo rule, dùng selector rõ ràng hoặc cơ chế tạo nhiều alert instance được hỗ trợ. Đưa phép tính quan trọng vào query hoặc các biểu thức đánh giá mà backend alert thực sự hỗ trợ, rồi kiểm tra kết quả độc lập.

Màu đỏ của một panel không đồng nghĩa đã tồn tại rule cảnh báo. Ngược lại, một rule có thể chạy trong khi không có ai mở dashboard.

### 10.3. Có chính sách cho dữ liệu ít hoặc mất tín hiệu

Với tỷ lệ lỗi, xác định tổng lưu lượng tối thiểu hoặc số quan sát cần thiết. Với trường hợp no data hoặc query error, chọn hành vi có chủ đích theo mức độ quan trọng của dịch vụ; tránh để mặc định mà không hiểu tác động.

Theo dõi mất scrape riêng với lỗi nghiệp vụ. Nếu ứng dụng không còn xuất metrics, tỷ lệ lỗi HTTP có thể không có dữ liệu dù người dùng đang bị ảnh hưởng.

### 10.4. Có thời gian chờ và khả năng hành động

Ngưỡng cần gắn với SLO hoặc triệu chứng có thể xử lý. Chọn khoảng đánh giá và thời gian điều kiện phải tồn tại để cân bằng phản ứng nhanh với nhiễu.

Một cảnh báo cần có chủ sở hữu, nội dung giải thích, liên kết tới dashboard hoặc hướng điều tra. Tạo nhiều ngưỡng chỉ vì panel có sẵn dễ làm tăng nhiễu mà không giúp phản ứng sự cố.

## 11. Ví dụ chuyển tỷ lệ lỗi thành một điều kiện

Giả sử đã kiểm chứng được query tỷ lệ `5xx`. Một điều kiện minh họa có thể là: tỷ lệ vượt `2%`, đồng thời lưu lượng ít nhất `1 request/s`, và điều kiện duy trì trong `10m`.

Phần điều kiện PromQL:

```promql
(
  sum by (job) (
    rate(http_server_requests_seconds_count{
      job="checkout-service", status=~"5[0-9][0-9]"
    }[5m])
  )
  /
  sum by (job) (
    rate(http_server_requests_seconds_count{
      job="checkout-service"
    }[5m])
  )
  > 0.02
)
and on (job)
(
  sum by (job) (
    rate(http_server_requests_seconds_count{
      job="checkout-service"
    }[5m])
  ) >= 1
)
```

Sau đó cấu hình lịch đánh giá và thời gian chờ trong công cụ alert đã chọn. Cửa sổ `[5m]` và thời gian chờ `10m` là hai khái niệm khác nhau: một phía quyết định dữ liệu đầu vào, phía kia quyết định điều kiện cần kéo dài qua các lần đánh giá bao lâu.

Các con số trên chỉ minh họa. Dịch vụ ít request hoặc SLO khác có thể cần cách đánh giá khác. Trước khi bật thông báo vận hành, xem lại các khoảng lịch sử có tải bình thường, tải thấp, triển khai và sự cố đã biết.

## 12. Thử các trạng thái thay vì chỉ xem một biểu đồ bình thường

Trong môi trường thử nghiệm có kiểm soát:

| Kịch bản | Điều cần xác nhận |
|---|---|
| Chỉ có request thành công | RPS tăng, error ratio không báo lỗi giả |
| Một phần request trả 5xx | Lỗi/s và tỷ lệ lỗi thay đổi đúng hướng |
| Tăng độ trễ | Trung bình và p95 phản ứng theo phân phối |
| Không có request | Dashboard thể hiện trạng thái tải thấp/no traffic đúng chủ đích |
| Khởi động lại instance | Counter reset không gây RPS âm hoặc spike giả do truy vấn sai |
| Ngừng ứng dụng thử nghiệm | Trạng thái scrape và dữ liệu nghiệp vụ được phân biệt |
| Prometheus không truy cập được | Grafana thể hiện lỗi nguồn dữ liệu thay vì zero khỏe mạnh |
| Một instance biến mất khỏi discovery | Số target được đối chiếu với số kỳ vọng |

Không cần gây lỗi lên production chỉ để xác nhận cách hiển thị. Có thể dùng dữ liệu thử nghiệm, một môi trường riêng hoặc khoảng sự cố lịch sử đã có.

## 13. Chẩn đoán nhanh khi dashboard không có dữ liệu

| Triệu chứng | Hướng kiểm tra |
|---|---|
| Data source kiểm tra thất bại | URL nhìn từ Grafana backend, DNS, cổng, TLS và authentication |
| Data source thành công nhưng `up` rỗng | Đúng Prometheus chưa, có target chưa, khoảng thời gian và bộ lọc có đúng không |
| `up=1` nhưng HTTP metric không có | Instrumentation, lưu lượng, tên metric, filter meter |
| Count có nhưng rate rỗng | Số samples, scrape interval, cửa sổ và thời điểm khởi động |
| p95 rỗng | Có `_bucket` chưa, giữ `le` khi tổng hợp chưa |
| Độ trễ cao hơn hoặc thấp hơn 1.000 lần | Nhầm giây và mili giây giữa query với unit panel |
| Tỷ lệ lỗi lệch 100 lần | Nhầm miền `0–1` và `0–100` |
| Giá trị Grafana khác Prometheus | Query sau thay biến, thời điểm, step, transformations và phạm vi labels |
| Panel đẹp nhưng alert không chạy giống | Rule không dùng được các biến hoặc xử lý chỉ tồn tại ở panel |

Đi từ data source tới target, metric, query rồi mới tới panel. Cách kiểm tra theo lớp giúp tránh sửa giao diện trong khi dữ liệu đầu vào chưa đúng.

## 14. Bài thực hành

Dựng một dashboard cho một ứng dụng Spring Boot đã được Prometheus scrape:

1. Kết nối data source và xác minh `up` trong chế độ khám phá.
2. Tạo các panel target, RPS, error ratio, thời gian trung bình và p95.
3. Ghi rõ đơn vị và cửa sổ tính toán trong tên hoặc mô tả panel.
4. Thêm một panel theo route để kiểm tra chiều tổng hợp.
5. Đối chiếu ít nhất một kết quả với phép tính tay trên dữ liệu thử nghiệm.
6. Thử các trạng thái không có lỗi, lỗi `5xx`, không lưu lượng và mất scrape.
7. Kiểm tra một query alert độc lập với biến dashboard.
8. Viết ra chính sách ngưỡng, thời gian chờ, tải tối thiểu và no data trước khi cấu hình thông báo.

Kết quả thực hành cần có bằng chứng rằng dữ liệu và phạm vi đúng, không chỉ ảnh chụp các đường biểu đồ.

## 15. Tiêu chí hoàn thành

Dashboard sẵn sàng làm cơ sở cho cảnh báo khi:

- Grafana truy vấn đúng Prometheus, còn Prometheus scrape đúng endpoint Actuator.
- Có thể đối chiếu target, tên metric, labels và phạm vi môi trường.
- Các query có đơn vị, cửa sổ và phép tổng hợp rõ ràng.
- Phân biệt được zero, no traffic, thiếu series và mất thu thập.
- Histogram và percentile được kiểm tra bằng dữ liệu thật.
- Rule có thể đánh giá độc lập với các lựa chọn hiển thị của dashboard.
- Ngưỡng và hành vi no data đã được thử qua các trạng thái đại diện.

Kết nối thành công là bước đầu; kiểm chứng dữ liệu mới tạo nền tảng cho cảnh báo đáng tin cậy. Một dashboard nhỏ với các query đã được hiểu rõ thường giúp điều tra và phản ứng sự cố tốt hơn một màn hình nhiều panel chưa được đối chiếu.