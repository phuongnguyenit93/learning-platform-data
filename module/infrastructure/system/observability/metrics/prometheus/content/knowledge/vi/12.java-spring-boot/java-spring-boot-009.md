# Chuẩn hóa nhãn URI và tránh số chuỗi tăng theo dữ liệu yêu cầu

## 1. Vấn đề: một đường dẫn nghiệp vụ có thể sinh vô số time series

Xét một API quản lý đơn hàng viết bằng Spring Boot. Về mặt nghiệp vụ, các yêu cầu sau đều đi vào **cùng một route**:

~~~http
GET /orders/10001
GET /orders/10002
GET /orders/10003
GET /orders/10004?expand=items
~~~

Nếu một HTTP metric sử dụng **đường dẫn thực tế** của từng request làm nhãn `uri`, hệ thống có thể lưu:

~~~text
http_server_requests_seconds_count{uri="/orders/10001",method="GET",status="200"} 1
http_server_requests_seconds_count{uri="/orders/10002",method="GET",status="200"} 1
http_server_requests_seconds_count{uri="/orders/10003",method="GET",status="200"} 1
http_server_requests_seconds_count{uri="/orders/10004",method="GET",status="200"} 1
~~~

Mỗi giá trị `uri` khác nhau tạo **một bộ nhãn khác nhau**, tức một chuỗi thời gian khác nhau trong Prometheus. Nếu hệ thống có hàng triệu mã đơn hàng, chỉ một metric HTTP đã có khả năng tạo số lượng series rất lớn, ngay cả khi các request đều do cùng một đoạn code xử lý.

Cách instrument đúng hơn là biểu diễn route bằng **mẫu đường dẫn ổn định**:

~~~text
http_server_requests_seconds_count{uri="/orders/{orderId}",method="GET",status="200"} 4
~~~

Những request có ID khác nhau được tổng hợp vào cùng một nhãn `uri="/orders/{orderId}"`. Micrometer vẫn ghi nhận số lần và thời gian xử lý; dữ liệu chi tiết theo từng order ID nên nằm trong logs, traces hoặc cơ sở dữ liệu nghiệp vụ.

Bài học thuộc chương **Java và Spring Boot** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Chủ đề này liên hệ trực tiếp với mô hình chuỗi thời gian, scrape, discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana và bài toán hiệu năng/cardinality.

**Mục tiêu học tập:** Sau bài này, bạn có thể nhận biết nhãn URI nguy hiểm, giải thích cách Spring MVC tạo URI template cho Micrometer, kiểm soát nhãn trong instrumentation tùy chỉnh, dự toán chi phí series, thiết lập giới hạn phòng vệ, xác minh với PromQL và xử lý một sự cố cardinality tăng đột biến.

## 2. Cơ chế đằng sau vấn đề cardinality

### 2.1. Time series được định danh bằng tên metric và tập nhãn

Trong Prometheus, các dòng có cùng tên metric nhưng khác **bất kỳ giá trị nhãn nào** là các chuỗi thời gian khác nhau:

~~~text
# Hai chuỗi riêng biệt vì uri khác nhau.
http_server_requests_seconds_count{method="GET",uri="/orders/1"} 12
http_server_requests_seconds_count{method="GET",uri="/orders/2"} 17
~~~

Các nhãn HTTP thường gặp gồm `method`, `uri`, `status`, `outcome`, `exception` và các nhãn ứng dụng/triển khai được cấu hình thêm. Tập nhãn chính xác phụ thuộc phiên bản Spring Boot, Micrometer, Observation convention và instrumentation của dự án.

**Cardinality** là số lượng chuỗi hoặc số giá trị nhãn riêng biệt mà hệ thống phải quản lý. Với HTTP metrics, nguồn bùng nổ thường nằm ở nhãn có giá trị phụ thuộc trực tiếp vào dữ liệu request.

| Giá trị nhãn | Mức độ ổn định | Cách sử dụng |
| --- | --- | --- |
| `method="GET"` | Hữu hạn, ít giá trị | Thích hợp làm nhãn |
| `status="500"` | Hữu hạn, ít giá trị | Thích hợp làm nhãn |
| `uri="/orders/{orderId}"` | Hữu hạn nếu danh sách route có kiểm soát | Thích hợp làm nhãn |
| `service="checkout"` | Ít giá trị, quản lý theo dịch vụ | Thích hợp làm nhãn |
| `environment="prod"` | Ít giá trị | Thích hợp làm nhãn |
| `uri="/orders/100021"` | Có thể tăng theo từng đơn hàng | Không nên làm nhãn |
| `request_id="f43a..."` | Thường duy nhất mỗi request | Không nên làm nhãn |
| `user_id="58492"` | Tăng theo người dùng | Không nên làm nhãn |
| `path="/search?q=abc"` | Giá trị truy vấn gần như không giới hạn | Không nên làm nhãn |
| `exception_message="..."` | Nội dung lỗi thay đổi tùy dữ liệu | Không nên làm nhãn |

Tên nhãn thay đổi từ `uri` sang `route` hoặc `path` **không tự giải quyết vấn đề**: điều quan trọng là **số giá trị khác nhau** mà nhãn có thể nhận.

### 2.2. Ví dụ dự toán số chuỗi

Giả sử dịch vụ có 10 replica, 40 route chuẩn hóa, 4 HTTP method, 6 status và 3 loại outcome thực sự xuất hiện. Số tổ hợp lý thuyết cho một metric float là:

~~~text
10 instance × 40 URI template × 4 method × 6 status × 3 outcome
= 28.800 time series
~~~

Đây là **giới hạn tổ hợp minh họa**, không có nghĩa mọi tổ hợp luôn xuất hiện. `status` và `outcome` thường tương quan, nên số series thật có thể thấp hơn.

Nếu thay 40 URI template bằng 200.000 đường dẫn có ID cụ thể, phép nhân trở thành:

~~~text
10 × 200.000 × 4 × 6 × 3 = 144.000.000 tổ hợp lý thuyết
~~~

Vấn đề còn nghiêm trọng hơn với **classic histogram**, vì một timer được bật histogram có thể xuất nhiều chuỗi `_bucket{le="..."}` cho mỗi tổ hợp nhãn, ngoài `_sum` và `_count`. Chỉ một label sai cũng có thể đẩy chi phí CPU, RAM, TSDB, remote write, truy vấn và dashboard tăng mạnh.

**Ghi nhớ:** khi nói chi phí cardinality, cần tính cả **các nhãn do Prometheus thêm** như `job`, `instance`, `namespace` hoặc `pod`. URI template ổn định là điều kiện rất quan trọng nhưng chưa đủ nếu các nhãn khác vẫn chứa ID động.

## 3. Spring Boot, Micrometer và nhãn URI chuẩn hóa

### 3.1. Luồng tạo HTTP metrics

Một ứng dụng Spring Boot dùng Spring MVC và Actuator/Micrometer có luồng quan sát HTTP đại ý:

~~~mermaid
flowchart LR
    A["HTTP request<br/>GET /orders/10482"] --> B["Spring MVC<br/>khớp @GetMapping"]
    B --> C["Route template<br/>/orders/{orderId}"]
    C --> D["Micrometer Observation<br/>low-cardinality tags"]
    D --> E["MeterRegistry<br/>http.server.requests"]
    E --> F["Actuator<br/>/actuator/prometheus"]
    F --> G["Prometheus scrape<br/>TSDB"]
    G --> H["PromQL / Grafana / alerting"]
~~~

Ở Spring MVC, thông tin **mẫu route đã khớp** được framework sử dụng để gắn nhãn `uri` ở mức có số giá trị giới hạn. Trong Spring Boot 3.x, mô hình instrumentation HTTP được tích hợp với Micrometer Observation; ở các phiên bản cũ hơn, các hook và loại tùy biến có thể khác.

**Không nên lấy tên lớp extension của một phiên bản Spring Boot cũ rồi áp dụng nguyên xi cho phiên bản mới.** Hãy xác minh phiên bản Spring Boot, Spring Framework và Micrometer đang dùng trước khi viết Observation convention tùy chỉnh.

### 3.2. Định nghĩa route bằng mẫu URI rõ ràng

Ví dụ Spring MVC:

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {

    @GetMapping("/{orderId}")
    public OrderResponse findOne(@PathVariable String orderId) {
        return service.findById(orderId);
    }

    @GetMapping("/{orderId}/items/{itemId}")
    public ItemResponse findItem(
            @PathVariable String orderId,
            @PathVariable String itemId) {
        return service.findItem(orderId, itemId);
    }

    @GetMapping
    public List<OrderResponse> list(@RequestParam(required = false) String state) {
        return service.list(state);
    }

    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }
}
~~~

Các request sau có thể được thống kê theo URI templates:

| Request thật | `uri` dự kiến từ Spring MVC |
| --- | --- |
| `GET /orders/10001` | `/orders/{orderId}` |
| `GET /orders/10002` | `/orders/{orderId}` |
| `GET /orders/10002/items/7` | `/orders/{orderId}/items/{itemId}` |
| `GET /orders?state=PAID` | `/orders` |
| `GET /orders?state=FAILED` | `/orders` |

Ở dòng cuối, tham số `state` có thể có nhiều giá trị nhưng **không trở thành URI label** nếu ứng dụng dùng instrumentation mặc định và không tự thêm label từ query string.

Các giá trị fallback cho đường dẫn không khớp route, lỗi 404, request chưa có handler hoặc lỗi sớm **phụ thuộc framework và phiên bản**. Bạn có thể thấy một số giá trị như `NOT_FOUND`, `UNKNOWN` hoặc một nhãn fallback khác. Không tự xây lại raw path để “sửa” nhãn fallback; trước hết cần biết giai đoạn nào đã được xử lý và metric này đại diện cho điều gì.

### 3.3. Phiên bản và tên metric được xuất

Trong Micrometer, meter cho thời gian xử lý HTTP thường có tên logic:

~~~text
http.server.requests
~~~

Khi xuất qua định dạng Prometheus, timer thường xuất các chuỗi dạng:

~~~text
http_server_requests_seconds_count{method="GET",uri="/orders/{orderId}",status="200",...} 2580
http_server_requests_seconds_sum{method="GET",uri="/orders/{orderId}",status="200",...} 46.8
~~~

Nếu bật classic histogram có bucket, có thể có thêm:

~~~text
http_server_requests_seconds_bucket{method="GET",uri="/orders/{orderId}",status="200",le="0.3",...} 2490
http_server_requests_seconds_bucket{method="GET",uri="/orders/{orderId}",status="200",le="+Inf",...} 2580
~~~

Trong các ví dụ trên, dấu `...` là ký hiệu rút gọn cho những label còn lại, **không phải cú pháp exposition hợp lệ để dán nguyên vào `/metrics`**. Tên và cấu trúc thực tế cần kiểm tra trực tiếp ở ứng dụng do phiên bản Micrometer, client registry, histogram configuration và nhãn triển khai có thể khác.

**Phân biệt các số liệu:**

- `_count` là số request quan sát được từ lúc meter khởi tạo hoặc reset.
- `_sum` là tổng duration tính bằng giây.
- `_bucket` là counter tích lũy số quan sát đến mỗi ngưỡng `le` của classic histogram.
- Số `_count` đang tăng không tự nói request/giây; dùng `rate()` hoặc `increase()` trong PromQL.

## 4. Bật và kiểm tra HTTP metrics trong ứng dụng Spring Boot

### 4.1. Những thành phần cần có

Trong dự án Spring Boot 3.x dùng Maven, các dependency liên quan thường gồm:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

Spring Boot dependency management hoặc BOM thường quản lý các phiên bản tương thích, nên không nên tự phối phiên bản Micrometer ngẫu nhiên với Spring Framework.

Trong `application.yml`:

~~~yaml
spring:
  application:
    name: checkout

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    tags:
      application: checkout
    distribution:
      percentiles-histogram:
        http.server.requests: true
~~~

Cấu hình trên chủ yếu phục vụ **môi trường thử nghiệm**. Ở production, chỉ công bố các endpoint Actuator cần thiết và bảo vệ chúng bằng mạng nội bộ, authentication/TLS hoặc cơ chế bảo mật phù hợp; endpoint `/actuator/prometheus` có thể chứa thông tin về hệ thống.

Khi bật `percentiles-histogram.http.server.requests`, số bucket/series và chi phí có thể tăng đáng kể. Chỉ bật khi cần tính phân vị ở phía Prometheus; hãy đánh giá cả chi phí theo `uri`, `instance` và các nhãn khác.

### 4.2. Kiểm tra từ Actuator

Chạy ứng dụng, gọi vài route:

~~~bash
curl --fail http://localhost:8080/orders/10001
curl --fail http://localhost:8080/orders/10002
curl --fail http://localhost:8080/orders/10003/items/17
~~~

Dữ liệu HTTP status phụ thuộc implementation của `OrderService`; nếu request trả 4xx/5xx vẫn có thể được ghi nhận trong HTTP metrics. Kiểm tra raw metrics:

~~~bash
curl --fail --silent --show-error \
  http://localhost:8080/actuator/prometheus
~~~

Tìm những dòng mang tên `http_server_requests_seconds_count`, chú ý **giá trị label `uri`** có phải route template không.

Có thể dùng Actuator metrics endpoint để xem tags đã được ghi nhận:

~~~bash
curl --get \
  http://localhost:8080/actuator/metrics/http.server.requests
~~~

Ở JSON response, xem các mục `availableTags` và `measurements`. Tùy traffic và lifecycle meter, tag cho route có thể chỉ xuất hiện sau request tương ứng. Đây là một cách phát hiện vấn đề **ngay tại ứng dụng**, trước khi scrape vào Prometheus.

### 4.3. Cấu hình Prometheus scrape

Ví dụ Prometheus Server chạy trong cùng mạng có thể truy cập hai instance:

~~~yaml
scrape_configs:
  - job_name: checkout
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    static_configs:
      - targets:
          - checkout-1.internal:8080
          - checkout-2.internal:8080
~~~

Khi dùng Kubernetes, địa chỉ target được lấy qua service discovery thay vì static config. Cần scrape **mỗi instance** khi muốn quan sát và tổng hợp phân phối latency/traffic của mọi replica; tránh scrape qua Service load balancing làm Prometheus mỗi lần nhìn một instance khác nhau.

## 5. Những đoạn code tạo nhãn URI sai

### 5.1. Dùng raw request URI trong metric tùy chỉnh

Ví dụ **không nên làm**:

~~~java
@GetMapping("/orders/{orderId}")
public OrderResponse find(@PathVariable String orderId,
                          HttpServletRequest request) {
    Timer.Sample sample = Timer.start(registry);
    try {
        return service.findById(orderId);
    } finally {
        sample.stop(Timer.builder("checkout.order.lookup.duration")
                // Sai: mỗi order ID làm xuất hiện một giá trị tag.
                .tag("uri", request.getRequestURI())
                .register(registry));
    }
}
~~~

Ở đây, `request.getRequestURI()` chứa đường dẫn thật như `/orders/10001`. Dù HTTP metric tích hợp sẵn của Spring Boot có thể đã dùng URI template đúng cách, **custom timer này vẫn gây cardinality cao** vì tự gắn tag theo request ID.

Trong thực tế nên có một interceptor/service timing phù hợp thay vì đặt thủ công trong từng controller; ví dụ này chỉ nhằm chỉ ra lỗi trong cách **đặt tag**.

### 5.2. Sửa bằng route template ổn định

Nếu metric tùy chỉnh chỉ cần phân biệt thao tác nghiệp vụ, chọn **tên hành động hữu hạn**:

~~~java
@GetMapping("/orders/{orderId}")
public OrderResponse find(@PathVariable String orderId) {
    Timer.Sample sample = Timer.start(registry);
    try {
        return service.findById(orderId);
    } finally {
        sample.stop(Timer.builder("checkout.order.lookup.duration")
                .tag("operation", "find-by-id")
                .register(registry));
    }
}
~~~

Ở đây `operation="find-by-id"` có số giá trị nhỏ. Nếu thực sự cần phân nhóm metric tùy chỉnh theo route, dùng hằng template được định nghĩa có chủ đích:

~~~java
Timer.builder("checkout.order.lookup.duration")
    .tag("uri", "/orders/{orderId}")
    .register(registry);
~~~

**Không phải mọi metric tùy chỉnh đều cần nhãn `uri`.** Nếu metric chỉ đại diện cho một thao tác, nhãn `operation` rõ nghĩa có thể tốt hơn việc lặp lại dữ liệu vốn đã được HTTP server timer đo sẵn.

### 5.3. Các sai lầm tương tự

Cần tránh những mẫu sau:

~~~java
// Mỗi người dùng tạo một series mới.
Counter.builder("checkout.request.total")
    .tag("user_id", userId)
    .register(registry)
    .increment();

// Mỗi request tạo một series mới.
Counter.builder("checkout.request.total")
    .tag("request_id", requestId)
    .register(registry)
    .increment();

// Query có thể chứa dữ liệu tùy ý hoặc nhạy cảm.
Timer.builder("checkout.search.duration")
    .tag("query", request.getQueryString())
    .register(registry);
~~~

Ngay cả khi tên metric không có nhãn `uri`, ba trường hợp này vẫn nguy hiểm như nhau. Không thể giải quyết cardinality chỉ bằng cách đổi nhãn thành `customer`, `identifier` hoặc `search_term`.

**Phân biệt dữ liệu quan sát:**

- Metrics phục vụ thống kê tổng hợp, SLI/SLO và xu hướng.
- Logs hoặc traces lưu request ID, order ID và các thông tin cần cho việc điều tra một giao dịch cụ thể (có kiểm soát bảo mật và dữ liệu nhạy cảm).
- Micrometer Observation có khái niệm **low-cardinality key values** và **high-cardinality key values**. Khi tích hợp metrics và tracing, chỉ đưa những giá trị có số lượng hữu hạn vào **low-cardinality** tags phục vụ metrics; chi tiết riêng của request nên được xử lý ở các tín hiệu phù hợp, không phát triển thành hàng triệu series trong TSDB.

## 6. Điều chỉnh route mapping, filter và observation convention

### 6.1. Giữ các request đi qua route mapping có template

Đối với Spring MVC, ưu tiên khai báo:

~~~java
@GetMapping("/customers/{customerId}/orders/{orderId}")
public OrderResponse detail(
        @PathVariable String customerId,
        @PathVariable String orderId) {
    return service.detail(customerId, orderId);
}
~~~

Chứ không nên cố “đặt” hàng nghìn route tĩnh theo từng ID. URI label mong muốn là `/customers/{customerId}/orders/{orderId}`, kể cả khi cả customer ID lẫn order ID thay đổi.

Không nên xây một custom `ObservationConvention` hoặc filter thay thế URI template đã được Spring framework cung cấp bằng `request.getRequestURI()`. Nếu dự án có convention riêng để thêm `tenant`, `region` hoặc `error_code`, cần kiểm tra các nhãn này có hữu hạn và có thật sự cần cho dashboard/alert không.

### 6.2. Route không khớp handler hoặc lỗi sớm

Request `GET /orders/not-a-real-id` vẫn có thể khớp `/orders/{orderId}` rồi bị service trả 404. Trong trường hợp đó template có thể giữ nguyên. Nhưng request `GET /completely/unknown/path` không khớp controller nào; framework có thể dùng nhãn fallback thay vì template.

Không viết interceptor “sửa” `uri` bằng raw URL cho request không khớp: như vậy mỗi lần bot quét một path khác nhau lại tạo series mới. Dùng nhãn giới hạn như `NOT_FOUND`/`UNKNOWN` nếu đó là convention của phiên bản đang chạy, hoặc định nghĩa một fallback có số giá trị hữu hạn đã kiểm chứng.

### 6.3. API có URL động nhưng không khai báo handler template

Một số ứng dụng có router động, gateway, servlet tự viết hoặc filter thực hiện rewrite mà không cung cấp thông tin template cho framework quan sát. Khi đó instrument cần một **route naming convention** riêng với danh mục hữu hạn, chẳng hạn:

| Đường dẫn thật | Nhãn quan sát đề xuất |
| --- | --- |
| `/v1/products/18` | `/v1/products/{productId}` |
| `/v1/products/19/reviews/3` | `/v1/products/{productId}/reviews/{reviewId}` |
| `/v1/files/a1b2c3/download` | `/v1/files/{fileId}/download` |
| `/static/abc1234.js` | `/static/{asset}` hoặc metric tổng `static-assets` |
| `/api/random-invalid-path-84728` | Một nhãn fallback chung |

Nếu framework không cung cấp matched route, một bộ map route đáng tin cậy hoặc nhãn chức năng cấp cao thường an toàn hơn tự dùng regex thay các chuỗi số. Regex mù có thể đánh đồng hai route khác nhau hoặc bỏ sót UUID, mã alphanumeric và dữ liệu được mã hóa.

## 7. Giới hạn phòng vệ bằng MeterFilter

Chuẩn hóa từ **nguồn instrumentation** là giải pháp chính. Ngoài ra có thể giới hạn số giá trị tag cho một meter để giảm tác động nếu ai đó thêm nhãn động.

Với ứng dụng Spring Boot dùng Micrometer, ví dụ:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsCardinalityConfiguration {

    @Bean
    MeterFilter httpServerUriLimit() {
        return MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                100,
                MeterFilter.deny()
        );
    }
}
~~~

Ý nghĩa:

- Theo dõi các meters có tên bắt đầu bằng `http.server.requests`.
- Chỉ chấp nhận tối đa **100 giá trị `uri` khác nhau** theo bộ lọc/registry đang quản lý.
- Khi phát hiện một giá trị `uri` mới vượt giới hạn, `MeterFilter.deny()` từ chối đăng ký meter mới tương ứng.

**Đây là phanh an toàn, không phải cách chuẩn hóa URI.** Nếu giá trị hợp lệ vượt 100 vì ứng dụng có hơn 100 route, các route mới có thể **mất metrics**; SLI/SLO, dashboard và alert cũng sẽ thiếu dữ liệu. Các meters đã được đăng ký trước đó không nhất thiết biến mất khi giới hạn phát hiện trường hợp mới. Ngưỡng phải được tính bằng số route thực tế, môi trường, thời gian rollout và hành vi của version Micrometer đang dùng.

Ngoài ra:

- `maximumAllowableTags` không đảm bảo hạn mức series toàn cluster: mỗi process/registry có vòng đời riêng.
- Giới hạn chỉ theo `uri` không chặn nổ series do `user_id` hoặc nhãn khác.
- Không nên trông chờ `DENY` để “giải quyết” lỗi instrumentation; phải sửa nguồn tạo nhãn động.
- Đo và cảnh báo về việc vượt giới hạn bằng log/metrics thích hợp của ứng dụng nếu có, thay vì lặng lẽ chấp nhận mất dữ liệu.

### 7.1. Tránh dùng regex relabeling như biện pháp duy nhất

Ở phía Prometheus, `metric_relabel_configs` có thể xóa một số sample trước khi chúng vào TSDB. Tuy nhiên khi exporter đã tạo hàng chục nghìn time series khác nhau, CPU/RAM của **ứng dụng và registry** vẫn phải chịu chi phí đăng ký metrics trước khi Prometheus kịp lọc.

Ngoài ra, thao tác `labeldrop: uri` có thể làm các chuỗi khác nhau biến thành **cùng một tên metric và tập nhãn**, gây trùng sample hoặc làm mất tính phân biệt của route. Còn `action: drop` đối với các URI có vẻ bất thường có thể khiến tỷ lệ lỗi hoặc độ trễ quan sát được **bị thiếu mẫu**, dẫn đến SLO sai.

Do đó quy trình ưu tiên là:

1. Sửa instrumentation để chỉ phát URI template hoặc operation ổn định.
2. Dùng MeterFilter để giới hạn thiệt hại nếu có hồi quy.
3. Dùng scrape/metric relabeling ở Prometheus khi có mục tiêu lọc cụ thể, hiểu rõ phạm vi số liệu bị mất.
4. Kiểm tra số series, dữ liệu latency/error và dashboard sau thay đổi.

## 8. Xác minh từ Actuator đến Prometheus

### 8.1. Đo trực tiếp số route label ở ứng dụng

Sau khi tạo một số request có ID khác nhau, xem:

~~~bash
curl --fail --silent --show-error \
  http://localhost:8080/actuator/metrics/http.server.requests
~~~

Trong JSON, tìm `availableTags` với tên `uri`. Nếu thấy hàng trăm mục dạng `/orders/10001`, `/orders/10002` thì instrumentation hoặc convention có vấn đề. Nếu chủ yếu là `/orders/{orderId}` và vài route hữu hạn khác, bước chuẩn hóa này có khả năng đang đúng.

Có thể lọc văn bản Prometheus ở môi trường hỗ trợ `grep`:

~~~bash
curl --fail --silent --show-error \
  http://localhost:8080/actuator/prometheus \
  | grep '^http_server_requests_seconds_count'
~~~

Đây chỉ kiểm tra **dữ liệu exporter phát ra**, trước khi Prometheus ingest và áp dụng nhãn target/relabeling. Nếu ứng dụng vẫn lộ đường dẫn thô nhưng Prometheus không thấy, có thể `metric_relabel_configs` đang che bớt dữ liệu; cần sửa nguồn.

### 8.2. Đếm số chuỗi HTTP đang lưu trong Prometheus

~~~promql
count(http_server_requests_seconds_count{job="checkout"})
~~~

Giá trị biểu diễn **số time series phù hợp tại thời điểm truy vấn**, không phải số request.

Xem có bao nhiêu chuỗi thuộc mỗi URI:

~~~promql
topk(
  20,
  count by (uri) (
    http_server_requests_seconds_count{job="checkout"}
  )
)
~~~

Kiểm tra số giá trị URI được nhìn thấy trong các series hiện tại:

~~~promql
count(
  count by (uri) (
    http_server_requests_seconds_count{job="checkout"}
  )
)
~~~

Để phát hiện nhãn thô sau khi cấu hình mới đã áp dụng, có thể xem trực tiếp các giá trị URI trong **Table** của Prometheus hoặc Grafana Explore. Regex chỉ hỗ trợ tìm dấu hiệu, không chứng minh mọi URI template hợp lệ:

~~~promql
count by (uri) (
  http_server_requests_seconds_count{
    job="checkout",
    uri=~"/orders/[0-9]+"
  }
)
~~~

Biểu thức trên cố tình tìm nhãn chứa **ID số thật**. Nó sẽ không phát hiện UUID, mã chữ-số hoặc các route khác; cần kiểm tra toàn bộ label values hoặc biết cấu trúc API để xây rule phát hiện chính xác.

### 8.3. Quan sát cardinality của toàn TSDB

~~~promql
prometheus_tsdb_head_series
~~~

Đây là **số active series trong head TSDB của Prometheus**, không chỉ số series HTTP của job checkout. Khi chỉ số này tăng, phải đối chiếu thêm thay đổi số target, số series theo metric và deployment gần đây.

Có thể xem tốc độ tăng số chuỗi mới nếu phiên bản Prometheus có metric:

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Chỉ số tăng do scale-out, rollout hoặc chuyển đổi nhãn có thể hợp lý trong một thời gian ngắn; vấn đề là tăng liên tục vì URI/ID mới không giới hạn. Khi dùng remote storage, hãy kiểm tra thêm áp lực WAL, remote write queue, số series và ingestion của backend tương ứng.

### 8.4. Giảm ngộ nhận khi sử dụng PromQL

Để tính request rate theo route:

~~~promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job="checkout"
  }[5m])
)
~~~

Công thức chỉ hữu ích khi `uri` đại diện **route ổn định**. Nếu mỗi ID là một URI riêng, bảng sẽ chứa hàng nghìn mục có rate nhỏ và khó xem request rate theo endpoint.

Tính tỷ lệ lỗi 5xx chung của dịch vụ:

~~~promql
sum(
  rate(http_server_requests_seconds_count{
    job="checkout",
    status=~"5.."
  }[5m])
)
/
clamp_min(
  sum(
    rate(http_server_requests_seconds_count{
      job="checkout"
    }[5m])
  ),
  1e-9
)
~~~

`clamp_min` giúp tránh chia 0, nhưng khi lưu lượng bằng 0 phải diễn giải **không đủ request để suy luận tỷ lệ lỗi**. Điều này cũng không khắc phục việc bộ lọc cardinality đã làm mất một phần samples; mẫu số/tử số chỉ đáng tin nếu telemetry được ghi nhận đầy đủ.

### 8.5. P95 latency theo template URI

Nếu xuất **classic histogram** với các bucket `_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (uri, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout"
    }[5m])
  )
)
~~~

Vì classic histogram dùng nhãn `le` để xác định ranh giới bucket, phải giữ `le` khi tổng hợp; lấy trung bình các p95 riêng theo Pod không tạo ra p95 toàn dịch vụ.

Nếu hệ thống dùng **native histograms** hoặc không bật histogram, tên sample và truy vấn sẽ khác. Hãy kiểm tra kiểu dữ liệu đang xuất, phiên bản Prometheus/Micrometer và cấu hình histogram; không giả định mọi dự án đều có `_bucket`.

## 9. Recording và alerting rules để theo dõi route và chi phí

Khi nhiều dashboard cần chung số request/giây theo route, có thể tạo recording rule:

~~~yaml
groups:
  - name: checkout-http
    interval: 30s
    rules:
      - record: checkout:http_requests:rate5m
        expr: |
          sum by (uri, method, status) (
            rate(http_server_requests_seconds_count{
              job="checkout"
            }[5m])
          )
~~~

Khi đọc biểu thức, cần hiểu `sum by (uri, method, status)` cố ý loại `instance` để tổng hợp trên toàn service. Nếu cần phân biệt cluster/region, đưa thêm các nhãn ổn định phù hợp vào `by(...)`.

**Recording rule không tự sửa cardinality ở nguồn.** Nó tạo series tổng hợp mới, có thể giảm chi phí truy vấn lặp lại nhưng làm tăng thêm số series được lưu. Nếu `uri` vẫn chứa order ID, recording rule này tiếp tục tạo số lượng lớn series.

### 9.1. Phát hiện số URI distinct tăng vượt ngân sách

Ví dụ cảnh báo số giá trị URI trong HTTP count vượt 150, duy trì 10 phút:

~~~yaml
groups:
  - name: checkout-cardinality
    interval: 1m
    rules:
      - alert: CheckoutUriCardinalityTooHigh
        expr: |
          count(
            count by (uri) (
              http_server_requests_seconds_count{job="checkout"}
            )
          ) > 150
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Số giá trị nhãn URI của checkout vượt ngân sách"
          description: "Kiểm tra URI templates, custom Observation conventions và các nhãn request động."
~~~

Ngưỡng **150 chỉ là ví dụ**; phải đặt theo số route dự kiến và thay đổi thật của API. Cũng cần giám sát số series tổng thể vì 100 URI ổn định vẫn có thể kết hợp với 100.000 giá trị nhãn tùy chỉnh khác.

### 9.2. Cảnh báo khi dữ liệu HTTP mất đi

Nếu MeterFilter bắt đầu từ chối meter mới, một số URI có thể không xuất hiện trong Prometheus. Vì vậy cần có kiểm tra bổ sung: request tổng từ ingress/load balancer, logs, hoặc số request nghiệp vụ, đồng thời giám sát chất lượng scrape.

~~~promql
up{job="checkout"} == 0
~~~

Biểu thức `up=0` chỉ bắt được target đã được Prometheus biết nhưng scrape lỗi. Khi job bị mất khỏi discovery hay label `job` bị đổi, cần dùng kiểm tra thiếu target kỳ vọng và `absent()` có điều kiện phù hợp.

## 10. Tình huống thực tế: URI tăng mạnh sau khi thêm interceptor

### 10.1. Triệu chứng

Dịch vụ checkout có khoảng 60 route và 8 replicas. Sau một bản deploy, dashboard báo:

- `prometheus_tsdb_head_series` tăng nhanh.
- Remote write queue bị tồn đọng.
- PromQL group theo `uri` trả hàng chục nghìn đường dẫn như `/orders/10482`.
- Bộ nhớ của ứng dụng tăng do nhiều meters được đăng ký, dù request/giây không tăng đáng kể.

Một thay đổi gần đây đã thêm `Timer.builder("checkout.http.duration").tag("uri", request.getRequestURI())` vào interceptor. **Đây là giả thuyết sự cố** để thực hành chẩn đoán; phải kiểm tra trực tiếp trước khi kết luận.

### 10.2. Quy trình điều tra theo thứ tự

1. **Xác nhận nguồn:** mở `/actuator/prometheus` của một replica có traffic; xem `uri` thuộc metric built-in `http.server.requests` hay metric tùy chỉnh.
2. **Phân biệt lỗi ở ứng dụng và Prometheus:** nếu exporter phát raw path, vấn đề nằm ở instrumentation/Observation convention. Nếu exporter ổn nhưng series ở TSDB tăng, kiểm tra target labels và metric relabeling.
3. **So sánh với thời điểm deploy:** đối chiếu hash image/phiên bản ứng dụng và biểu đồ series; không kết luận nhân quả chỉ vì xảy ra gần nhau.
4. **Tìm nơi tạo nhãn:** kiểm tra custom filters/interceptors, `Timer.builder`, `Counter.builder`, custom Observation conventions, tag providers của phiên bản cũ và metric HTTP từ gateway.
5. **Đổi nhãn về template:** dùng matched handler pattern hoặc operation hữu hạn; với custom timer ở ví dụ, thay raw URI bằng `operation="find-by-id"`.
6. **Bảo vệ hồi quy:** cân nhắc `MeterFilter.maximumAllowableTags` với ngân sách và tín hiệu vận hành khi giới hạn bị chạm.
7. **Kiểm chứng sau deploy:** gọi nhiều ID khác nhau và xác nhận chúng tạo cùng nhãn route; theo dõi số series, HTTP count, p95 và alert.
8. **Giám sát trong giai đoạn chuyển tiếp:** dữ liệu thuộc các chuỗi raw URI cũ có thể còn trong TSDB trong thời gian retention. Các instant query sẽ dần không thấy mẫu cũ sau khi ngừng phát; range query lịch sử vẫn có thể hiển thị chúng.

**Không nên xóa dữ liệu TSDB thủ công như phản ứng đầu tiên.** Việc sửa instrumentation mới ngăn các series động tiếp tục được tạo. Đánh giá retention và chính sách dữ liệu sau đó trong quy trình riêng nếu cần.

### 10.3. Đối chiếu trước/sau bằng ví dụ cụ thể

| Tiêu chí | Trước khi sửa | Sau khi sửa |
| --- | --- | --- |
| Nguồn nhãn | `request.getRequestURI()` | Route template hoặc operation hữu hạn |
| 1.000 ID đơn hàng | Có thể tạo 1.000 URI khác nhau | Một nhãn `/orders/{orderId}` |
| PromQL theo route | Kết quả phân mảnh theo ID | Tính được thông lượng/latency đúng route |
| Cardinality | Tăng theo tổng ID đã gặp | Bị chặn bởi số route hợp lệ |
| Dữ liệu điều tra từng giao dịch | Có thể lộ ID trong TSDB | Lưu ID có kiểm soát trong logs/traces |
| Xác nhận khắc phục | URI thô vẫn xuất hiện ở exporter | Không còn URI thô mới; dữ liệu theo template |

## 11. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh và khắc phục |
| --- | --- | --- |
| `uri="/orders/12345"` liên tục xuất hiện | Custom tag dùng raw request URI | Dùng matched route template, operation ổn định; tìm `getRequestURI()` trong instrumentation |
| `uri` chứa query string | Dùng `getQueryString()` hoặc raw URL làm tag | Loại query string khỏi metrics, không mang input người dùng vào nhãn |
| URI chuẩn hóa đúng nhưng số series vẫn tăng mạnh | Có `user_id`, `request_id`, `tenant_id`, `error_message` hoặc nhãn động khác | Kiểm tra toàn bộ tag set, không chỉ `uri` |
| 404 tạo nhiều đường dẫn khác nhau | Custom fallback ghi raw path khi handler không khớp | Chuyển sang một fallback hữu hạn; kiểm tra framework convention |
| Không thấy `http_server_requests_seconds_bucket` | Chưa bật classic histogram hoặc đang dùng kiểu histogram khác | Kiểm tra `/actuator/prometheus`, cấu hình distribution và registry |
| `MeterFilter` giới hạn 100 URI nhưng API có 130 route | Giới hạn đặt thấp hơn nhu cầu | Dự toán lại route hợp lệ, điều chỉnh ngưỡng và sửa instrumentation |
| `http.server.requests` có ít URI hơn kỳ vọng | Route chưa phát sinh traffic, endpoint bị loại/thiếu instrumentation hoặc MeterFilter deny | Gọi request thử, xem Actuator metrics/Prometheus và logs |
| `prometheus_tsdb_head_series` tăng khi rollout | Replica/Pod mới, nhãn `instance`/`pod` thay đổi; hoặc URI động | So sánh số target, series theo metric, label values và thời điểm rollout |
| P95 theo route không có dữ liệu | Không có histogram, thiếu traffic hoặc query sai nhãn `le` | Xác minh bucket sample, `rate()` window và selector |
| Query rate lệch khi chuyển nhãn | Series cũ/nghĩa nhãn cũ và mới cùng tồn tại trong lịch sử | Chọn cửa sổ truy vấn phù hợp và điều chỉnh dashboards/rules |
| Prometheus scrape thành công nhưng thiếu request count | MeterFilter deny, metric relabel drop hoặc custom filter chặn meter | Kiểm tra dữ liệu gốc trên Actuator trước, rồi scrape configuration |
| Nhiều app instance bị gom thành cùng một series | Nhãn `instance` bị xóa hoặc relabel sai | Khôi phục target identity hoặc nhãn ổn định duy nhất phù hợp |
| Nhãn `uri` hiển thị `UNKNOWN`/`NOT_FOUND` | Request không có handler match hoặc lỗi trước giai đoạn routing | Xem status, exception và Spring version; không thay bằng raw URL |
| Spring Boot đổi version làm convention khác | Cơ chế Observation/metrics extension đã thay đổi | Đối chiếu tài liệu đúng phiên bản, kiểm thử label schema trước rollout |
| Dashboard Grafana có hàng trăm nghìn giá trị route | Nhãn còn chứa biến request hoặc dashboard lặp theo user ID | Sửa nguồn, lọc/nhóm theo route template và thiết kế lại panel |

## 12. Thực hành có kiểm chứng

### Bài 1 — Nhận diện URI label tốt và xấu

Cho bốn chuỗi:

~~~text
A: uri="/customers/{customerId}/orders"
B: uri="/customers/21001/orders"
C: uri="/api/search?q=coffee"
D: uri="/api/search"
~~~

Hãy giải thích vì sao A và D có số giá trị hữu hạn, còn B và C có thể tạo nhiều series theo số customer hoặc query.

### Bài 2 — Sửa một counter có nhãn động

Code đang dùng:

~~~java
Counter.builder("checkout.payment.attempts")
    .tag("orderId", orderId)
    .tag("result", result)
    .register(registry)
    .increment();
~~~

Thay thành:

~~~java
Counter.builder("checkout.payment.attempts")
    .tag("operation", "payment")
    .tag("result", result)
    .register(registry)
    .increment();
~~~

Điều kiện: `result` phải được chuẩn hóa thành danh mục hữu hạn như `success`, `declined`, `error`. Nếu `result` là mã lỗi ngoài có hàng nghìn giá trị thì vẫn còn nguy cơ cardinality.

### Bài 3 — Tính tác động theo số replica

Giả sử 6 replica, 30 URI templates, 3 methods, 5 status và 8 bucket hữu hạn cộng với `+Inf`. Với classic histogram, số series `_bucket` tối đa theo phép nhân minh họa (giả sử mọi tổ hợp xuất hiện và mỗi nhãn `le` là một bucket riêng) là:

~~~text
6 × 30 × 3 × 5 × 9 = 24.300 bucket series
~~~

Còn `_count` và `_sum` có thể thêm tối đa `6 × 30 × 3 × 5 × 2 = 5.400` series, chưa kể các nhãn khác. Hãy thử thay 30 URI templates bằng 50.000 raw paths để thấy chênh lệch.

### Bài 4 — Dựng dashboard

Sử dụng dữ liệu có URI template để thiết kế ba panel:

1. **Request rate theo URI**: `sum by (uri) (rate(http_server_requests_seconds_count[5m]))`.
2. **5xx rate của toàn dịch vụ**: tử số lọc `status=~"5.."`, mẫu số tổng mọi status, với điều kiện có traffic.
3. **P95 latency theo URI**: `histogram_quantile(0.95, sum by (uri,le) (rate(http_server_requests_seconds_bucket[5m])))` nếu có classic histogram.

Đặt câu hỏi: nếu nhãn `uri` là order ID thật, panel nào sẽ phân mảnh và gây khó xử lý nhất? Vì sao?

### Bài 5 — Phát hiện hồi quy trong đợt rollout

Ở staging, tạo 100 request với 100 order ID khác nhau nhưng cùng route. Trước và sau request, xem `/actuator/metrics/http.server.requests` và `http_server_requests_seconds_count`. **Mục tiêu:** số **giá trị `uri`** cho route đó giữ nguyên, còn counter của route tăng tương ứng. Nếu có thêm tags về status/exception, tổng qua những nhãn đó trước khi so sánh count.

### Bài 6 — Phân biệt guardrail và sửa nguồn

Bạn triển khai MeterFilter giới hạn 100 URI và sau đó thấy tổng request đếm trong Prometheus thấp hơn access log. Bạn nên:

- Kiểm tra các URI vượt giới hạn, cả nhãn từ custom metric và framework.
- Sửa nguồn tạo nhãn, tránh nhận nhãn raw URI.
- Đánh giá lại ngưỡng đủ cho số route thực tế.
- Kiểm tra telemetry và SLO sau thay đổi.

Không kết luận rằng ứng dụng chỉ xử lý ít request hơn vì `MeterFilter` có thể **ngăn đăng ký meters mới**.

## 13. Checklist chuẩn hóa nhãn URI trong sản xuất

- [ ] HTTP metric dùng route template ổn định, ví dụ `/orders/{orderId}`.
- [ ] Không có raw URI, query string, request ID, user ID, order ID hoặc token trong các labels.
- [ ] Custom timers/counters không lặp lại đường dẫn thật từ `HttpServletRequest`.
- [ ] Các Observation conventions chỉ bổ sung low-cardinality tags đã được kiểm soát.
- [ ] Route 404/không khớp dùng fallback hữu hạn thay vì đường dẫn thật.
- [ ] Tất cả replica được scrape đúng; nhãn `instance`/`pod` không bị vô tình xóa.
- [ ] Kiểm tra tag `uri` trên Actuator **trước** khi dữ liệu vào Prometheus.
- [ ] Đã đo số URI distinct và số time series hiện hành trong Prometheus.
- [ ] Có ngân sách URI hợp lệ theo số route, phù hợp với việc thêm API mới.
- [ ] MeterFilter bảo vệ khi cần nhưng không âm thầm làm thiếu số liệu SLO.
- [ ] Quyết định bật histogram cùng bucket/SLO dựa trên chi phí cardinality thực tế.
- [ ] Recording/alerting rules và dashboard nhóm theo URI templates, không theo ID.
- [ ] Theo dõi số active series, tốc độ tạo series mới, scrape health và remote write.
- [ ] Có quy trình quan sát trước/sau deploy và cách quay lại schema nhãn ổn định.
- [ ] Chỉ giữ thông tin từng request trong logs/traces khi phù hợp với chính sách bảo mật.
- [ ] Đã xác nhận cách instrumentation hoạt động trên đúng phiên bản Spring Boot/Micrometer đang dùng.

**Điểm cần nhớ:** Chuẩn hóa nhãn URI là một phần của **thiết kế dữ liệu quan sát**, không phải thao tác đổi tên mang tính hình thức. Một request tới `/orders/10001` và một request tới `/orders/10002` đều cần đóng góp vào metric của route `/orders/{orderId}`. Giữ bộ nhãn hữu hạn ở **nguồn Spring Boot/Micrometer** giúp Prometheus tính được request rate, tỷ lệ lỗi và phân phối latency đáng tin cậy, đồng thời tránh tăng số time series theo dữ liệu request. MeterFilter, metric relabeling và cảnh báo cardinality là các lớp kiểm soát hỗ trợ; chất lượng instrumentation vẫn là nền tảng.

## Tài liệu tham khảo

- [Spring Boot — Actuator metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Micrometer — Meter filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html)
- [Micrometer — Observation API](https://docs.micrometer.io/micrometer/reference/observation/introduction.html)
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
