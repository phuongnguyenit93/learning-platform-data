# Phân biệt JSON từ endpoint metrics với định dạng thu thập của Prometheus

Spring Boot Actuator có thể cung cấp cả `/actuator/metrics` và `/actuator/prometheus`. Hai endpoint cùng phản ánh các phép đo do Micrometer quản lý, nhưng phục vụ hai cách sử dụng khác nhau: tra cứu meter trong ứng dụng và thu thập dữ liệu định kỳ vào Prometheus.

Nhìn thấy số liệu đúng trong một phản hồi JSON chưa đủ để kết luận Prometheus có thể scrape URL đó. Muốn tích hợp đúng, cần phân biệt đường dẫn, cấu trúc phản hồi, tên metric, tags và ý nghĩa của giá trị được trả về.

## 1. Hai endpoint, hai mục đích

| Đặc điểm | `/actuator/metrics` | `/actuator/prometheus` |
|---|---|---|
| Mục đích chính | Khám phá và chẩn đoán meter trong ứng dụng | Công bố dữ liệu để Prometheus scrape |
| Dạng phản hồi thường gặp | JSON của Actuator | Định dạng exposition Prometheus hoặc OpenMetrics được hỗ trợ |
| Cách xem một meter | Đi tới `/actuator/metrics/{meterName}` | Tìm họ metric và series trong phản hồi export |
| Tên được sử dụng | Tên Micrometer, thường có dấu chấm | Tên được registry chuẩn hóa cho Prometheus |
| Tags | Liệt kê tags khả dụng, lọc qua query parameter | Nhãn trên từng sample được xuất |
| Dữ liệu lịch sử | Không cung cấp kho lịch sử của Prometheus | Là nguồn dữ liệu tại thời điểm scrape; lịch sử nằm ở Prometheus |
| Có thể đặt làm `metrics_path` cho scrape thông thường? | Không dùng JSON này làm exposition | Có, khi đường truy cập và bảo mật phù hợp |

Endpoint metrics là giao diện chẩn đoán hữu ích, không phải một phiên bản JSON thay thế trực tiếp cho exposition. Ngược lại, endpoint Prometheus được thiết kế để một hệ thống thu thập đọc nhiều series trong một lần scrape, không phải để ứng dụng gọi từng meter qua API JSON.

## 2. Chuẩn bị một ví dụ có thể đối chiếu

Giả sử ứng dụng ghi số đơn hàng được tạo theo kênh `web` và `mobile`.

Dự án cần Actuator và registry Prometheus, chẳng hạn với Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-actuator'
runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
```

Để bộ dependency của Spring Boot quản lý các phiên bản tương thích trong dự án.

Công bố những endpoint cần dùng trong môi trường thử nghiệm:

```yaml
spring:
  application:
    name: order-service

management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
```

Exposure chỉ làm endpoint được công bố qua web. Nếu ứng dụng có Spring Security, management port riêng, context path hoặc giới hạn mạng, URL và quyền truy cập thực tế phải phù hợp với các cấu hình đó.

Ví dụ instrumentation:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {
    private final Counter webOrders;
    private final Counter mobileOrders;

    public OrderMetrics(MeterRegistry registry) {
        this.webOrders = Counter.builder("orders.created")
                .description("Number of created orders")
                .tag("channel", "web")
                .register(registry);

        this.mobileOrders = Counter.builder("orders.created")
                .description("Number of created orders")
                .tag("channel", "mobile")
                .register(registry);
    }

    public void recordWebOrder() {
        webOrders.increment();
    }

    public void recordMobileOrder() {
        mobileOrders.increment();
    }
}
```

Các phương thức phải được gọi tại điểm nghiệp vụ thực sự xác nhận một đơn hàng được tạo. Việc chỉ khai báo bean không có nghĩa đã phát sinh đơn hàng.

Trong các ví dụ tiếp theo, giả sử sau khi ứng dụng khởi động đã ghi `3` đơn từ web và `2` đơn từ mobile. Số liệu, thứ tự fields và cách trình bày được giản lược để tập trung vào khác biệt giữa hai endpoint.

## 3. Đọc JSON từ endpoint metrics

### 3.1. Endpoint gốc liệt kê tên meter

Yêu cầu:

```text
GET /actuator/metrics
```

Phản hồi có thể chứa:

```json
{
  "names": [
    "http.server.requests",
    "jvm.memory.used",
    "orders.created"
  ]
}
```

Đây là danh sách tên meter, không phải danh sách đầy đủ các sample Prometheus. Chỉ gọi URL này rồi thấy tên `orders.created` chưa cho biết số đơn, tags hoặc trạng thái scrape của Prometheus.

### 3.2. Endpoint theo tên trả các measurement

Yêu cầu:

```text
GET /actuator/metrics/orders.created
```

Phản hồi minh họa:

```json
{
  "name": "orders.created",
  "description": "Number of created orders",
  "baseUnit": null,
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 5.0
    }
  ],
  "availableTags": [
    {
      "tag": "channel",
      "values": ["mobile", "web"]
    }
  ]
}
```

Giá trị `5.0` ở đây là count được tổng hợp trên các meter cùng tên còn phù hợp với bộ lọc. Nó không phải một series riêng có nhãn `channel="all"` đã được đăng ký trong ứng dụng.

`availableTags` cho biết các lựa chọn để thu hẹp truy vấn. Nó không chứa toàn bộ giá trị của từng tổ hợp tags và không bảo đảm mọi phép kết hợp giữa các danh sách đều tồn tại.

### 3.3. Lọc bằng tag để xem một phần số liệu

Yêu cầu:

```text
GET /actuator/metrics/orders.created?tag=channel:web
```

Phản hồi có measurement tương ứng với kênh web:

```json
{
  "name": "orders.created",
  "description": "Number of created orders",
  "baseUnit": null,
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 3.0
    }
  ],
  "availableTags": []
}
```

Phần tags khả dụng phụ thuộc các tags còn lại trong meter thực tế. Nếu ứng dụng có common tags như `application` hoặc `region`, phản hồi có thể tiếp tục liệt kê chúng.

Có thể truyền nhiều bộ lọc bằng cách lặp lại tham số `tag`, chẳng hạn:

```text
GET /actuator/metrics/orders.created?tag=channel:web&tag=region:ap-southeast-1
```

Đó là cú pháp truy vấn của endpoint Actuator. Nó khác cú pháp selector `{channel="web"}` của PromQL.

## 4. Đọc định dạng exposition của Prometheus

Với registry và exposure phù hợp, yêu cầu:

```text
GET /actuator/prometheus
```

Một phần phản hồi theo định dạng text Prometheus có thể là:

```text
# HELP orders_created_total Number of created orders
# TYPE orders_created_total counter
orders_created_total{channel="mobile"} 2.0
orders_created_total{channel="web"} 3.0
```

Mỗi dòng sample chứa tên metric, bộ nhãn nếu có và giá trị. Các dòng bắt đầu bằng `#` có thể mô tả metadata của họ metric.

| Thành phần | Ý nghĩa trong ví dụ |
|---|---|
| `orders_created_total` | Tên metric sau khi chuẩn hóa cho Prometheus |
| `channel="web"` | Một nhãn xác định series |
| `3.0` | Giá trị counter tại thời điểm đọc |
| `# HELP` | Mô tả metric |
| `# TYPE ... counter` | Metadata cho biết kiểu metric |

Prometheus sẽ lưu hai series cho hai giá trị `channel`. Nó không cần gọi `/actuator/metrics/orders.created` rồi tiếp tục gọi URL lọc từng tag.

Nếu có common tags, chúng cũng có thể xuất hiện trên các sample:

```text
orders_created_total{application="order-service",channel="web",environment="production"} 3.0
```

Nhãn `job` và `instance` thường được Prometheus bổ sung từ cấu hình target khi scrape. Vì vậy một truy vấn trong Prometheus có thể thấy nhiều nhãn hơn dòng mà người vận hành đọc trực tiếp từ endpoint ứng dụng.

Không dùng thứ tự nhãn hoặc cách biểu diễn `3` so với `3.0` làm dấu hiệu đúng/sai. Cần kiểm tra tên, nhãn và giá trị theo ngữ nghĩa của định dạng.

## 5. Vì sao không thể đưa JSON metrics vào scrape thông thường?

Giả sử cấu hình sai như sau:

```yaml
scrape_configs:
  - job_name: order-service
    metrics_path: /actuator/metrics
    static_configs:
      - targets: ['localhost:8080']
```

Prometheus gửi request tới endpoint gốc và nhận một JSON chứa danh sách tên. Bộ phân tích exposition không nhận được các sample metric theo giao thức đã hỗ trợ, nên không thể xem danh sách đó là dữ liệu scrape hợp lệ.

Đổi thành `/actuator/metrics/orders.created` cũng không giải quyết vấn đề. JSON measurement vẫn không phải một họ metric được export kèm từng tổ hợp labels, metadata và các thành phần cần thiết.

Không nên sửa bằng cách chỉ đổi `Content-Type` của JSON thành `text/plain`. Header và nội dung phải cùng mô tả một định dạng được hỗ trợ; đổi nhãn trên một phản hồi không chuyển đổi cấu trúc dữ liệu.

Về lý thuyết có thể viết một exporter chuyển dữ liệu khác sang exposition, nhưng với Spring Boot đã có registry Prometheus thì nên dùng đường export được cung cấp. Chuyển đổi thủ công từ JSON tổng hợp có thể làm mất tags, hiểu sai đơn vị, hoặc không tái tạo được bucket histogram.

Cũng không nên kết luận rằng “Prometheus không sử dụng JSON”. API truy vấn của chính máy chủ Prometheus, chẳng hạn `/api/v1/query`, thường trả JSON. Đó là API để truy vấn dữ liệu đã được thu thập, thuộc một luồng khác với giao thức scrape từ ứng dụng.

```mermaid
flowchart LR
    A[Spring Boot: /actuator/metrics] -->|JSON chẩn đoán| B[Người vận hành hoặc công cụ tra cứu]
    C[Spring Boot: /actuator/prometheus] -->|Exposition khi scrape| D[Prometheus]
    D -->|JSON từ query API| E[Dashboard hoặc API client]
```

## 6. Tên metric và đơn vị có thể thay đổi khi export

Micrometer sử dụng một mô hình đặt tên chung rồi để registry chuyển sang quy ước của backend. Vì vậy cùng một phép đo có thể có hai cách viết tên.

| Tên Micrometer dùng để tra cứu/cấu hình | Tên Prometheus thường gặp |
|---|---|
| `orders.created` với kiểu counter | `orders_created_total` |
| `jvm.memory.used` với đơn vị byte | `jvm_memory_used_bytes` |
| `http.server.requests` với kiểu timer | Các thành phần bắt đầu bằng `http_server_requests_seconds` |

Tên cụ thể phụ thuộc meter, đơn vị và registry đang dùng. Luôn lấy output thật làm căn cứ khi viết PromQL.

Một timer có thể xuất:

```text
http_server_requests_seconds_count{method="GET",status="200",uri="/orders"} 100.0
http_server_requests_seconds_sum{method="GET",status="200",uri="/orders"} 12.5
```

Tổng `12.5` ở đây là giây, không phải mili giây. Với `100` request, thời gian trung bình theo các giá trị minh họa là `0.125 s`, tương đương `125 ms`.

Ở endpoint JSON, timer thường có các statistic như `COUNT`, `TOTAL_TIME` và `MAX`. Cần xem `baseUnit` và đặc điểm registry thay vì giả định mọi giá trị thời gian đều là mili giây. Statistic `MAX` có thể là cực đại theo cửa sổ thời gian của meter; không mặc nhiên là request chậm nhất từ lúc ứng dụng được tạo.

Hai URL không phải hai hệ thống đo độc lập. Sự khác nhau về tên hoặc đơn vị biểu diễn có thể đến từ bước chuẩn hóa của registry chứ không có nghĩa một endpoint bị sai.

## 7. Histogram là khác biệt quan trọng ngoài hình thức JSON và text

Giả sử bật histogram cho một timer:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 100ms,300ms,1s
```

Với classic histogram, phản hồi Prometheus có thể có các series bucket:

```text
http_server_requests_seconds_bucket{method="GET",status="200",uri="/orders",le="0.1"} 65.0
http_server_requests_seconds_bucket{method="GET",status="200",uri="/orders",le="0.3"} 92.0
http_server_requests_seconds_bucket{method="GET",status="200",uri="/orders",le="1.0"} 99.0
http_server_requests_seconds_bucket{method="GET",status="200",uri="/orders",le="+Inf"} 100.0
```

Đoạn trên chỉ minh họa một số ranh giới; histogram được sinh tự động có thể có thêm nhiều bucket.

Các bucket tích lũy đếm số quan sát nhỏ hơn hoặc bằng ranh giới `le`. Backend dùng dữ liệu đó để tính tỷ lệ dưới ngưỡng hoặc ước lượng percentile theo cửa sổ thời gian.

JSON của endpoint metrics không phải bản dump đầy đủ mọi bucket export. Thấy `COUNT`, `TOTAL_TIME` và `MAX` trong JSON không đồng nghĩa đã có histogram; ngược lại, không thấy một field JSON tên `_bucket` cũng không chứng minh histogram bị thiếu trong Prometheus.

Khi điều tra histogram, hãy kiểm tra:

1. Cấu hình áp đúng tên meter Micrometer chưa.
2. Meter và tổ hợp tags cần xem đã phát sinh chưa.
3. Output export thực tế có các bucket mong đợi chưa.
4. Prometheus có scrape đúng target và đúng đường dẫn chưa.

Các minh họa bucket trong bài là classic histogram. Nếu hệ thống sử dụng native histogram hoặc định dạng khác được hỗ trợ, cấu trúc xuất và cách đánh giá chi phí cần dựa trên cấu hình thực tế.

## 8. Content-Type, Accept và OpenMetrics

Một phản hồi text Prometheus truyền thống có thể mang header:

```http
Content-Type: text/plain; version=0.0.4; charset=utf-8
```

Nếu client và registry hỗ trợ OpenMetrics, quá trình thương lượng nội dung qua header `Accept` có thể chọn dạng OpenMetrics với media type tương ứng, ví dụ:

```http
Content-Type: application/openmetrics-text; version=1.0.0; charset=utf-8
```

OpenMetrics vẫn là định dạng có quy tắc rõ ràng; nó không phải JSON của Actuator. Với OpenMetrics text, có thể thấy dòng kết thúc:

```text
# EOF
```

Header, phiên bản và các thành phần thực tế phụ thuộc những định dạng mà client, registry và phiên bản ứng dụng hỗ trợ. Không yêu cầu mọi phản hồi `/actuator/prometheus` phải có `# EOF`, vì phản hồi text Prometheus truyền thống không dùng cùng quy tắc kết thúc đó.

Khi debug, đọc cả status code, headers và phần đầu nội dung. Các tình huống thường gây nhầm:

- Trình duyệt nhận trang đăng nhập HTML sau redirect.
- Reverse proxy trả JSON thông báo lỗi trong khi URL vẫn có chữ `prometheus`.
- Proxy thay đổi hoặc loại bỏ media type.
- Client yêu cầu một định dạng mà exporter không hỗ trợ.

HTTP `200` không đủ để chứng minh scrape thành công. Một trang HTML với status `200` vẫn không phải dữ liệu metrics hợp lệ.

## 9. Cấu hình scrape đúng và kiểm chứng từ Prometheus

Ví dụ Prometheus và ứng dụng cùng chạy trực tiếp trên một máy trong môi trường local:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: order-service
    metrics_path: /actuator/prometheus
    scheme: http
    static_configs:
      - targets: ['localhost:8080']
```

Nếu Prometheus chạy trong container, `localhost` là chính container đó. Khi ứng dụng nằm ở container hoặc máy khác, thay target bằng tên DNS/IP và cổng mà tiến trình Prometheus thực sự truy cập được.

Nếu management server dùng cổng hoặc base path khác, `targets` và `metrics_path` phải khớp. Nếu endpoint được bảo vệ, cấu hình authentication và TLS tương ứng; sử dụng cơ chế quản lý bí mật của môi trường, không đưa credentials vào nhãn metric.

Sau khi áp dụng cấu hình:

1. Kiểm tra target xuất hiện trong trang trạng thái của Prometheus.
2. Xem lỗi scrape gần nhất nếu target không thành công.
3. Truy vấn trạng thái kết quả scrape:

```promql
up{job="order-service"}
```

`up = 1` cho biết lần scrape tương ứng thành công. Nó không chứng minh mọi chức năng nghiệp vụ khỏe mạnh; một ứng dụng vẫn có thể xuất metrics bình thường trong khi một downstream đang lỗi.

4. Truy vấn counter theo đúng tên export:

```promql
orders_created_total{job="order-service",channel="web"}
```

5. Sau khi có đủ các mẫu trong cửa sổ, xem tốc độ tạo đơn:

```promql
sum by (channel) (
  rate(orders_created_total{job="order-service"}[5m])
)
```

Counter là số tích lũy và có thể reset khi instance khởi động lại. Tính `rate` trên từng series trước khi cộng giúp Prometheus xử lý reset theo từng instance. Giá trị counter từ JSON hoặc từ một lần đọc exposition riêng lẻ không tự cho biết tốc độ theo thời gian.

## 10. Vì sao số trong JSON và Prometheus đôi khi không bằng nhau?

Chênh lệch chưa chắc là lỗi export. Cần đối chiếu cùng phạm vi và cùng thời điểm.

| Nguyên nhân | Ví dụ | Cách kiểm tra |
|---|---|---|
| Khác thời điểm đọc | JSON vừa đọc sau khi có thêm đơn, Prometheus giữ mẫu scrape trước đó | Xem timestamp của mẫu và thời điểm thao tác |
| Khác tags được gộp | JSON chưa lọc cộng web và mobile, PromQL chỉ chọn web | Đối chiếu bộ lọc tags/labels |
| Khác instance | Gọi trực tiếp một instance nhưng truy vấn tổng cả cụm | Lọc `instance` hoặc target tương ứng |
| Khác đơn vị | Nhầm giây thành mili giây | Xem tên export, `baseUnit` và metadata |
| Khác phép tính | So sánh count với `rate` | Xác định đang xem tích lũy hay tốc độ |
| Meter có cửa sổ thống kê | Giá trị max đã thay đổi sau một khoảng thời gian | Hiểu cách timer theo dõi max và thời điểm đọc |
| Đã restart | Endpoint mới có counter nhỏ, dữ liệu cũ còn trong Prometheus | Xem lifecycle instance và các đoạn reset |
| Không có lưu lượng mới | Một meter chưa được tạo hoặc một tổ hợp tags chưa phát sinh | Tạo hoạt động đại diện rồi kiểm tra lại |

Ví dụ JSON trả `COUNT = 5` cho cả hai kênh, còn Prometheus trả series web bằng `3`: hai kết quả hoàn toàn có thể cùng đúng.

Tương tự, JSON trực tiếp chỉ phản ánh ứng dụng đang được gọi. Khi URL đi qua load balancer, hai lần gọi có thể vào hai instance khác nhau. Không dùng sự khác biệt đó để kết luận counter bị giảm trên cùng một tiến trình.

## 11. Chẩn đoán theo loại phản hồi

| Kết quả quan sát | Hướng điều tra |
|---|---|
| `/actuator/metrics` hoạt động, `/actuator/prometheus` trả `404` | Kiểm tra dependency registry Prometheus, exposure, base path và cổng quản trị |
| Endpoint Prometheus trả `401` hoặc `403` | Kiểm tra quyền của tài khoản scrape và cấu hình bảo mật |
| Endpoint trả `302` tới trang login | Sửa cơ chế truy cập cho máy thu thập; không xem trang login là metrics |
| Endpoint trả `200` nhưng nội dung bắt đầu bằng `{` | Xác minh có gọi nhầm endpoint JSON hoặc nhận JSON lỗi từ proxy không |
| Có số liệu ở endpoint nhưng target Prometheus lỗi | Kiểm tra từ vị trí mạng của Prometheus, bao gồm DNS, cổng, TLS và authentication |
| Target scrape thành công nhưng không có metric nghiệp vụ | Kiểm tra meter đã đăng ký, tags, filter, tên export và lưu lượng tạo meter |
| Query theo tên có dấu chấm không có kết quả | Dùng tên export thật từ endpoint Prometheus |
| JSON đúng nhưng không có bucket | Kiểm tra cấu hình histogram trên export; JSON không thể hiện mọi thành phần histogram |

Khi endpoint chưa xuất hiện, đừng tự mở toàn bộ Actuator bằng wildcard. Chỉ công bố endpoint cần thiết và kiểm tra từng lớp dependency, cấu hình, truy cập và định dạng.

## 12. Bài thực hành đối chiếu

Với ví dụ `orders.created`:

1. Chạy một instance mới và xác nhận cả hai endpoint đã được công bố theo quyền phù hợp.
2. Ghi ba đơn web và hai đơn mobile qua mã nghiệp vụ hoặc một trình kích hoạt thử nghiệm có kiểm soát.
3. Đọc `/actuator/metrics` và tìm tên `orders.created`.
4. Đọc meter không lọc, ghi lại count tổng và danh sách tags.
5. Đọc meter với `tag=channel:web`, xác nhận count của web.
6. Đọc `/actuator/prometheus`, tìm tên export và hai series theo kênh.
7. Cấu hình Prometheus scrape `/actuator/prometheus`, xác nhận `up = 1`.
8. Tạo thêm đơn, chờ các lần scrape và so sánh giá trị tích lũy với truy vấn `rate`.
9. Trong môi trường thử nghiệm, đổi nhầm `metrics_path` sang `/actuator/metrics`, quan sát lỗi rồi khôi phục cấu hình đúng.

Bản ghi thực hành cần có URL, status code, media type, tên meter Micrometer, tên Prometheus, bộ tags/labels và đơn vị. Không đưa toàn bộ dữ liệu endpoint có thông tin nội bộ vào tài liệu công khai.

## 13. Tiêu chí hoàn thành

Sau bài học, cần giải thích và thực hiện được:

- Dùng JSON Actuator để khám phá meter và thu hẹp phép đo theo tags.
- Dùng endpoint Prometheus để công bố exposition cho scrape.
- Phân biệt tên Micrometer với tên metric đã chuẩn hóa cho Prometheus.
- Đọc được tên, labels, giá trị, metadata và các thành phần histogram cơ bản.
- Phân biệt snapshot tại ứng dụng với lịch sử, tốc độ và phép tổng hợp trong Prometheus.
- Kiểm tra cả đường truy cập, headers, nội dung và trạng thái target khi tích hợp.

Hai endpoint bổ sung cho nhau: JSON giúp hiểu phép đo bên trong ứng dụng, còn exposition chuyển các series sang hệ thống thu thập. Chọn đúng endpoint và đối chiếu cùng phạm vi dữ liệu là nền tảng để chẩn đoán số liệu vận hành chính xác.