# Thêm counter, gauge và timer theo nhu cầu nghiệp vụ có phạm vi rõ ràng

Một ứng dụng Spring Boot đã xuất sẵn số liệu JVM, HTTP và connection pool tại <code>/actuator/prometheus</code>. Tuy nhiên, khi người vận hành hỏi “mỗi phút có bao nhiêu đơn hàng thực sự được tạo?”, “bao nhiêu tác vụ hoàn tất đơn hàng đang chạy?” hoặc “bước xác thực thanh toán mất bao lâu?”, dashboard không trả lời được. Các metric hạ tầng cho biết ứng dụng **đang hoạt động thế nào**, nhưng không tự biểu diễn các **sự kiện nghiệp vụ có ranh giới rõ ràng**.

Trong chương **Java và Spring Boot** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bài này hướng dẫn thêm ba loại meter của **Micrometer** — Counter, Gauge và Timer — vào đúng chỗ của luồng nghiệp vụ; cấu hình Spring Boot Actuator để Prometheus scrape; thiết kế nhãn có giới hạn; và chuyển dữ liệu thành PromQL, recording/alerting rules, Grafana. Đích đến không phải “càng nhiều metrics càng tốt” mà là **một hợp đồng đo lường nhỏ, đúng nghĩa, có thể kiểm chứng và vận hành ổn định trong TSDB**.

Các ví dụ minh họa API phổ biến của **Spring Boot 3.x/4.x cùng Micrometer**, dùng dependency management của Spring Boot thay vì gắn một phiên bản Micrometer tùy ý. Tên metric sau xuất sang Prometheus có thể chịu ảnh hưởng của registry, naming convention và phiên bản; luôn **đọc thực tế <code>/actuator/prometheus</code>** để xác nhận trước khi đưa tên vào rule. Ví dụ Java được trình bày để học tập và tích hợp vào một dự án phù hợp; việc chạy ứng dụng, kiểm thử tự động và QA chuyên sâu được thực hiện riêng.

## 1. Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

- Phân biệt sự kiện **đã xảy ra và được đếm**, trạng thái **đang tồn tại tại thời điểm scrape**, và **thời lượng hoàn tất một công việc**.
- Chọn Counter, Gauge hay Timer dựa trên mục tiêu theo dõi, tránh thêm một Counter khi Timer đã có <code>count</code> cho cùng sự kiện.
- Inject <code>MeterRegistry</code> từ Spring Boot, đăng ký meter **một lần** với nhãn hữu hạn, sau đó cập nhật đúng thời điểm nghiệp vụ.
- Tránh Gauge biến mất do garbage collection, sai số khi dùng Counter trước khi transaction commit, và Timer bỏ sót đường exception.
- Bật và bảo vệ endpoint <code>/actuator/prometheus</code>, thiết lập job scrape, kiểm tra <code>up</code> và các sample thật.
- Dùng <code>rate()</code>, <code>increase()</code>, <code>histogram_quantile()</code> để đo lưu lượng, xu hướng và độ trễ với ngữ nghĩa phù hợp.
- Đặt giới hạn cardinality, xây runbook, đánh giá giá trị vận hành và kiểm thử contract metrics qua một bài lab.

## 2. Bắt đầu bằng câu hỏi nghiệp vụ, không bắt đầu bằng API

Trước khi viết Java, hãy diễn đạt một câu hỏi mà người trực vận hành hoặc chủ sản phẩm thật sự cần trả lời. Ví dụ một dịch vụ <code>checkout</code>:

| Câu hỏi | Sự kiện/trạng thái cần đo | Loại metric | Điểm ghi nhận |
|---|---|---|---|
| Bao nhiêu đơn đã được tạo thành công trong 5 phút? | **Đơn được commit** vào trạng thái nghiệp vụ đã chấp nhận | Counter | Sau khi xác nhận commit thành công |
| Có bao nhiêu tác vụ hoàn tất đơn đang thực thi tại thời điểm này? | **Số tác vụ đang chạy** trong tiến trình | Gauge | Tăng khi bắt đầu; giảm trong <code>finally</code> |
| Xác thực thanh toán mất bao lâu? | **Thời lượng** từ bắt đầu gọi đến khi nhận kết quả/lỗi | Timer | Bắt đầu trước thao tác; dừng trên mọi đường thoát |
| Tỷ lệ thanh toán bị từ chối? | Số lần xác thực có outcome <code>declined</code> / tất cả lần xác thực | **Timer count**, chia theo outcome | Không cần Counter trùng với Timer |
| Độ trễ p95 xác thực thanh toán trong 5 phút? | Phân phối thời gian thực thi | Timer **có histogram** | Tính từ các bucket sau scrape |

Ba quyết định phải được xác định **trước khi code**:

1. **Biên bắt đầu/kết thúc**: “tạo đơn” là lúc người dùng bấm nút, API trả 202, DB commit, hay sự kiện được publish thành công? Những mốc này không tương đương.
2. **Một lần đo nghĩa là gì**: một request, một attempt, một đơn hàng duy nhất, hay một event được xử lý lặp? Nếu retry tạo thêm sự kiện, counter có thể đo *số attempt* thay vì *số đơn duy nhất*.
3. **Phạm vi quan sát**: theo một JVM, một pod, một service hay cả cluster? Counter/Gauge trong tiến trình không phải nguồn sự thật toàn doanh nghiệp.

Ví dụ bài này chọn một contract có chủ đích:

~~~text
checkout.orders.created
  = số lần service xác nhận một order-commit event thành công
  = Counter, không tính request thất bại và không tính trước commit

checkout.fulfillment.active
  = số công việc fulfillment đang chạy trong chính tiến trình hiện tại
  = Gauge, không phải độ dài hàng đợi bền vững trong database

checkout.payment.authorization
  = thời gian thực hiện một lần gọi xác thực thanh toán đến khi kết thúc
  = Timer, nhãn outcome thuộc {approved, declined, error}
~~~

## 3. Counter, Gauge và Timer khác nhau thế nào?

| Khía cạnh | Counter | Gauge | Timer |
|---|---|---|---|
| Đo cái gì? | Tổng số lần/số lượng sự kiện tích lũy | Giá trị **hiện tại** tại thời điểm đọc | Số lần hoàn tất và tổng thời gian của thao tác |
| Hướng giá trị | Chỉ tăng trong vòng đời tiến trình; reset khi restart | Có thể tăng và giảm | Count và sum tích lũy; histogram nếu bật |
| Java API tiêu biểu | <code>counter.increment()</code> | <code>Gauge.builder(..., state, getter)</code> | <code>Timer.Sample.start/stop</code>, <code>timer.record(...)</code> |
| PromQL tiêu biểu | <code>rate(counter_total[5m])</code> | Đọc trực tiếp, có thể <code>sum</code> theo service | <code>rate(timer_seconds_sum[5m]) / rate(timer_seconds_count[5m])</code> |
| Nhầm lẫn phổ biến | Tính sự kiện trước khi thành công, không tính retry | Dùng Gauge đếm request tích lũy, bị GC trạng thái | Đo cả tác vụ đang chạy, nhầm client percentile với histogram tổng hợp |

**Counter** là lựa chọn cho những sự kiện đã xảy ra và có thể tăng theo thời gian. Đồ thị raw Counter không phù hợp để so sánh các instance có uptime khác nhau; cần dùng <code>rate</code> hoặc <code>increase</code> để tính tốc độ/số thay đổi trong cửa sổ.

**Gauge** là một ảnh chụp trạng thái. Nếu 20 task khởi động và kết thúc giữa hai lần scrape, Gauge chỉ hiển thị giá trị tại thời điểm Prometheus đọc, **không tái tạo được mọi biến động giữa hai lần scrape**.

**Timer** đo độ dài của các thao tác đã **kết thúc**, cung cấp tối thiểu số lần đo và tổng thời gian. Nếu chỉ cần biết “bao nhiêu lần gọi xác thực thanh toán”, dùng series <code>_seconds_count</code> của Timer; thêm Counter chỉ để đếm chính các lần gọi ấy sẽ tạo dữ liệu dư thừa và nguy cơ sai lệch.

### Một công việc kéo dài hàng giờ thì sao?

Timer thông thường ghi sample **khi công việc kết thúc**. Nếu bạn cần thấy thời gian của các tác vụ **đang chạy**, cân nhắc <code>LongTaskTimer</code> hoặc Gauge số tác vụ in-flight, tùy câu hỏi. Đừng kỳ vọng một Timer chỉ đo các thao tác đã hoàn tất tự trả lời “job đang chạy hơn 2 giờ”.

## 4. Chuẩn bị Spring Boot Actuator và Prometheus registry

Ứng dụng Spring Boot cần các thành phần:

- <code>spring-boot-starter-actuator</code>: cung cấp nền tảng endpoint và auto-configuration metrics.
- <code>micrometer-registry-prometheus</code>: registry xuất metrics theo định dạng Prometheus.
- Starter HTTP (ví dụ Spring Web) nếu bài lab cần tạo API; đây không phải điều kiện bắt buộc để đăng ký meter trong một ứng dụng không có HTTP business endpoint.

Ví dụ Maven **trong một dự án đã dùng Spring Boot parent hoặc BOM**:

~~~xml
<dependencies>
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

Ví dụ Gradle khi Spring Boot plugin và dependency management đã được thiết lập:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

Không khai báo cả Maven và Gradle trong cùng một project; chọn build tool của ứng dụng. Tận dụng BOM tương thích để tránh tự phối các phiên bản <code>micrometer-core</code>, registry và Spring Boot không được kiểm thử cùng nhau.

Trong <code>application.yml</code>:

~~~yaml
spring:
  application:
    name: checkout

management:
  endpoints:
    web:
      exposure:
        include: "health,info,prometheus"
  metrics:
    tags:
      service: checkout
~~~

Khi Actuator endpoint được bật và truy cập cho phép, thông thường Prometheus exposition nằm tại:

~~~text
GET http://localhost:8080/actuator/prometheus
~~~

Đường dẫn và port có thể khác nếu ứng dụng cấu hình <code>management.server.port</code>, <code>management.endpoints.web.base-path</code> hoặc reverse proxy. **Không mặc định publish tất cả Actuator endpoints** bằng <code>include: "*"</code> trên môi trường thật; nhiều endpoint chứa thông tin nội bộ nhạy cảm. Nếu có Spring Security/custom filter chain, phải xác minh authorization của endpoint metrics từ phía Prometheus.

### Vì sao dùng <code>MeterRegistry</code> được inject?

Spring Boot tự cấu hình registry và các meter JVM, HTTP, process/system tùy classpath. Khi tự thêm custom metrics, hãy dùng <code>MeterRegistry</code> do Spring quản lý:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class MetricsExample {
    private final MeterRegistry registry;

    public MetricsExample(MeterRegistry registry) {
        this.registry = registry;
    }
}
~~~

Không tự khởi tạo một registry mới cho mỗi request; những meter ấy có thể **không thuộc registry** mà Actuator đang xuất, dẫn đến việc “counter đã tăng nhưng không thấy trong <code>/actuator/prometheus</code>”.

## 5. Ví dụ hợp nhất: một component quản lý ba tín hiệu

Ví dụ sau định nghĩa ba nhóm đo **khác sự kiện**, chủ ý không đếm trùng: Counter cho order-commit, Gauge cho fulfillment đang chạy, Timer cho thời gian xác thực thanh toán. Các nhãn outcome là một enum đóng, không lấy trực tiếp từ user input. Đoạn code giả định **Java 17+** và các dependency Micrometer/Spring Boot nói trên.

~~~java
package example.checkout.metrics;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.EnumMap;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

@Component
public final class CheckoutBusinessMeters {
    public enum PaymentOutcome {
        APPROVED, DECLINED, ERROR
    }

    private final MeterRegistry registry;
    private final Counter ordersCreated;
    private final AtomicInteger activeFulfillments = new AtomicInteger();
    private final Map<PaymentOutcome, Timer> paymentTimers =
            new EnumMap<>(PaymentOutcome.class);

    public CheckoutBusinessMeters(MeterRegistry registry) {
        this.registry = registry;

        ordersCreated = Counter.builder("checkout.orders.created")
                .description("Committed orders observed by this service instance.")
                .register(registry);

        // Micrometer theo dõi object bằng weak reference:
        // giữ AtomicInteger ở field để nó không bị garbage collected.
        Gauge.builder("checkout.fulfillment.active",
                        activeFulfillments, AtomicInteger::get)
                .description("Fulfillment operations in progress on this instance.")
                .register(registry);

        // Chỉ có 3 outcome cố định, nên số tổ hợp label là hữu hạn.
        for (PaymentOutcome outcome : PaymentOutcome.values()) {
            Timer timer = Timer.builder("checkout.payment.authorization")
                    .description("Time spent on a payment authorization attempt.")
                    .tag("outcome", outcome.name().toLowerCase(Locale.ROOT))
                    .publishPercentileHistogram()
                    .minimumExpectedValue(Duration.ofMillis(1))
                    .maximumExpectedValue(Duration.ofSeconds(5))
                    .serviceLevelObjectives(
                            Duration.ofMillis(100),
                            Duration.ofMillis(300),
                            Duration.ofSeconds(1))
                    .register(registry);
            paymentTimers.put(outcome, timer);
        }
    }

    // Chỉ gọi sau khi đơn thực sự được commit thành công,
    // ví dụ từ một callback "after commit" có chính sách xử lý rõ.
    public void orderCommitted() {
        ordersCreated.increment();
    }

    // Đo số công việc đang chạy trong JVM này;
    // finally giúp không bị "kẹt gauge" khi task throw exception.
    public <T> T trackFulfillment(Callable<T> operation) throws Exception {
        activeFulfillments.incrementAndGet();
        try {
            return operation.call();
        } finally {
            activeFulfillments.decrementAndGet();
        }
    }

    // Supplier trả true khi cổng thanh toán chấp nhận, false khi từ chối;
    // exception sẽ được tính vào outcome ERROR và được throw lại.
    public boolean authorizePayment(Supplier<Boolean> paymentCall) {
        Timer.Sample sample = Timer.start(registry);
        PaymentOutcome outcome = PaymentOutcome.ERROR;
        try {
            boolean approved = paymentCall.get();
            outcome = approved
                    ? PaymentOutcome.APPROVED : PaymentOutcome.DECLINED;
            return approved;
        } finally {
            sample.stop(paymentTimers.get(outcome));
        }
    }
}
~~~

Ví dụ tập trung vào **vòng đời của meter**, chưa xây dựng một hệ thống thanh toán/DB đầy đủ. Business service thực có nhiệm vụ quyết định khi nào đơn hàng được commit, khi nào fulfillment bắt đầu/kết thúc và gọi payment client nào. Không đưa thông tin thanh toán nhạy cảm vào metrics.

### Luồng dữ liệu

~~~mermaid
flowchart LR
    O["Commit đơn hàng thành công"] --> C["Counter.increment()<br/>orders.created"]
    F["Fulfillment đang chạy"] --> G["AtomicInteger + Gauge<br/>fulfillment.active"]
    P["Payment authorization"] --> T["Timer.Sample start/stop<br/>outcome hữu hạn"]
    C --> R["Spring-managed MeterRegistry"]
    G --> R
    T --> R
    R --> A["Actuator<br/>/actuator/prometheus"]
    S["Prometheus Server"] -->|"GET mỗi scrape_interval"| A
    S --> DB["TSDB → PromQL → Alerting/Grafana"]
~~~

**Quan hệ giữa outcome và business error:** <code>DECLINED</code> là kết quả hợp lệ từ cổng thanh toán (từ chối) và <code>ERROR</code> nghĩa là thao tác bị lỗi/throw. Hai nhóm có SLI khác nhau; tránh gộp mọi payment declined thành lỗi HTTP 5xx. Nếu payment client trả <code>null</code> thay vì boolean, đoạn ví dụ sẽ phát sinh lỗi unboxing và được đếm là <code>ERROR</code>; nên định nghĩa contract return không null trong ứng dụng thực.

## 6. Counter: đếm một sự kiện hoàn tất, không đo trạng thái

<code>Counter</code> được tăng bằng giá trị **dương**; không được dùng để giảm theo số đơn bị hủy. Đối với đơn đã commit:

~~~java
// Khi đã có xác nhận giao dịch thành công:
businessMeters.orderCommitted();
~~~

Những trường hợp **không** nên gọi <code>orderCommitted()</code>:

- Khi người dùng mới gửi request nhưng validation thất bại.
- Ngay trước <code>repository.save(...)</code> khi transaction có thể rollback.
- Khi nhận thông báo retry của cùng một event mà hệ thống chưa xử lý idempotency.
- Khi chỉ muốn đo số order đang ở trạng thái chờ: đó là một **Gauge** đọc trạng thái hệ thống, không phải Counter.

**Ranh giới transaction:** nếu gọi counter trước khi DB commit và transaction bị rollback, counter đã tăng trong khi không có order mới. Một cách là ghi nhận sau commit bằng cơ chế sự kiện/callback phù hợp; khi có message broker/outbox cần định nghĩa metric đang đếm **commit event**, **sự kiện được xử lý**, hay **đơn duy nhất**, không coi chúng tự động giống nhau.

**Restart:** Counter trong JVM reset khi tiến trình khởi động lại. Prometheus được thiết kế để phân tích các Counter reset bằng <code>rate()</code>/<code>increase()</code>. Không cộng raw counter của một instance trước và sau restart như một số đơn hàng bền vững tuyệt đối; nếu cần báo cáo tài chính/đơn duy nhất, dùng database hoặc hệ thống sự kiện có semantics phù hợp làm nguồn sự thật.

### Chọn tên metric

Micrometer tạo meter có tên logic:

~~~text
checkout.orders.created
~~~

Khi xuất qua Prometheus registry, tên có thể được chuẩn hóa thành:

~~~text
checkout_orders_created_total
~~~

Hậu tố <code>_total</code> diễn tả Counter. Không tự đặt luôn hậu tố <code>_total</code> trong tên Micrometer nếu naming convention của registry sẽ thêm hậu tố ấy; kiểm tra tên thật thay vì đoán hai lần.

PromQL:

~~~promql
# Số đơn đã commit trung bình mỗi giây trong 5 phút.
sum by (service) (
  rate(checkout_orders_created_total{environment="prod"}[5m])
)

# Số đơn ước lượng trong 1 giờ dựa trên thay đổi counter.
sum by (service) (
  increase(checkout_orders_created_total{environment="prod"}[1h])
)
~~~

<code>increase()</code> có thể cho kết quả **không nguyên** vì Prometheus ngoại suy tốc độ ở biên cửa sổ và xử lý reset. Đó là ước lượng trên time series, **không phải phép đếm transaction chính xác từng đơn** như truy vấn dữ liệu nghiệp vụ.

## 7. Gauge: đọc trạng thái hiện tại, giữ tham chiếu sống

Với <code>Gauge</code>, Micrometer gọi function để lấy **giá trị tại thời điểm scrape**. Ví dụ trên giữ <code>AtomicInteger activeFulfillments</code> như field của Spring singleton. Khi một công việc bắt đầu, số đó tăng; khi kết thúc hoặc có exception, <code>finally</code> giảm.

~~~java
// Ví dụ gọi ở nơi tổ chức workflow fulfillment.
String result = businessMeters.trackFulfillment(() -> {
    // Thay bằng công việc thực: xác nhận kho, chuẩn bị giao hàng...
    return "completed";
});
~~~

Điểm cần lưu ý:

1. Gauge từ Micrometer thường giữ **weak reference** tới object được theo dõi. Nếu bạn tạo <code>new AtomicInteger(...)</code> rồi không giữ reference ở field nào, object có thể bị garbage collected; kết quả Gauge có thể biến mất hoặc thành <code>NaN</code>.
2. Không tạo Gauge mới mỗi request. Đăng ký **một lần** rồi cập nhật trạng thái thread-safe.
3. Gauge không lưu lịch sử mọi thay đổi nội bộ. Nếu công việc chạy xong giữa hai lần scrape, Prometheus có thể không bao giờ thấy giá trị tăng.
4. <code>activeFulfillments</code> là số **trong một JVM**. Trong một cụm nhiều replica, thường cộng các Gauge để có số việc đang chạy trên cả service, nhưng phải hiểu replica đang đo cùng loại việc và không double count.
5. Nếu quy trình bất đồng bộ hoàn tất ở thread/consumer khác, không được giảm Gauge ngay khi method submit trả về; phải giảm tại sự kiện hoàn tất thực tế.
6. Nếu muốn đo **backlog tồn tại trong queue/DB**, đọc trực tiếp số lượng chờ từ nguồn có thẩm quyền. Đếm thread đang chạy không tương đương số job chưa xử lý.

Tên logic <code>checkout.fulfillment.active</code> thông thường xuất:

~~~text
checkout_fulfillment_active
~~~

PromQL:

~~~promql
# Số fulfillment đang chạy trên mỗi instance.
checkout_fulfillment_active{environment="prod"}

# Tổng số fulfillment đang chạy trên cả service.
sum by (service, environment) (
  checkout_fulfillment_active{environment="prod"}
)

# Đỉnh trạng thái được quan sát trong 30 phút, không bao gồm
# những đỉnh ngắn giữa hai lần scrape.
max_over_time(checkout_fulfillment_active{environment="prod"}[30m])
~~~

**Không dùng <code>rate(checkout_fulfillment_active[5m])</code> như thể Gauge là Counter request.** Nếu cần quan sát xu hướng tăng/giảm có thể dùng hàm phù hợp cho Gauge, nhưng câu hỏi nghiệp vụ phải xác định trước.

## 8. Timer: đo thời gian hoàn tất trên cả success và failure

Trong ví dụ, <code>Timer.Sample</code> bắt đầu **trước** khi gọi payment client. <code>finally</code> bảo đảm dừng Timer dù kết quả approved, declined hoặc có exception.

~~~java
boolean approved = businessMeters.authorizePayment(
        () -> paymentGateway.authorize(/* input đã kiểm soát */)
);
~~~

<code>paymentGateway</code> ở đây biểu thị một dependency nghiệp vụ đã có trong ứng dụng, **không phải class được định nghĩa trong bài**. Cần kết nối nó với API thật của dự án trước khi sử dụng. Không đo request body, card number, token hoặc user identity qua label.

### Timer tự có bộ đếm

Timer phổ biến trên Prometheus xuất:

~~~text
checkout_payment_authorization_seconds_count{outcome="approved"} ...
checkout_payment_authorization_seconds_sum{outcome="approved"} ...
checkout_payment_authorization_seconds_bucket{outcome="approved",le="0.3"} ...
~~~

Trong đó:

- <code>_seconds_count</code>: số lần Timer hoàn tất và được record.
- <code>_seconds_sum</code>: tổng số giây của những lần được record.
- <code>_seconds_bucket</code>: các bucket thời gian khi histogram được bật; bao gồm bucket <code>+Inf</code>.
- Các metric khác như <code>_seconds_max</code> có thể được registry xuất theo phiên bản/cấu hình.

Vì bộ đếm đã có trong Timer, **không tạo thêm <code>checkout.payment.attempts</code> Counter chỉ để đếm y hệt các lần gọi Timer**. Nếu thêm một Counter khác, phải chứng minh nó đo **một sự kiện khác**, chẳng hạn payment settlement đã được ghi nhận bền vững ở tầng riêng.

### Phân biệt thời gian đang đo

<code>Timer.Sample</code> trong ví dụ đo từ đầu method wrapper đến khi supplier trả về hoặc throw. Nếu supplier chỉ **submit một Future** và trả về ngay, Timer đo thời gian submit, **không đo thời gian chờ Future hoàn tất**. Với <code>CompletableFuture</code>/Reactor, phải đo khi luồng bất đồng bộ thật sự kết thúc và gắn outcome đúng; không gọi <code>stop()</code> ngay sau khi nhận publisher/future.

Timer không chấp nhận duration âm. Với các tác vụ kéo dài bất thường, hãy cân nhắc timeout của payment client và hành vi cancellation; nếu task bị treo mãi không kết thúc, Timer thường chưa có mẫu của lần đó, trong khi Gauge in-flight hoặc LongTaskTimer có thể thể hiện tác vụ đang chạy.

## 9. Đọc Timer bằng PromQL: throughput, mean, p95 và SLO

### 9.1. Số lần xác thực/giây

~~~promql
sum by (service, outcome) (
  rate(checkout_payment_authorization_seconds_count{
    environment="prod"
  }[5m])
)
~~~

Query cho biết **tần suất các thao tác đã kết thúc** và outcome, không phải số HTTP request đến toàn ứng dụng. Nếu mỗi đơn gọi cổng thanh toán hai lần vì retry, Timer đo **hai attempts**.

### 9.2. Độ trễ trung bình có trọng số theo số lần gọi

~~~promql
sum by (service) (
  rate(checkout_payment_authorization_seconds_sum{
    environment="prod"
  }[5m])
)
/
sum by (service) (
  rate(checkout_payment_authorization_seconds_count{
    environment="prod"
  }[5m])
)
~~~

Kết quả là **giây mỗi lần xác thực**. Mẫu có thể rỗng hoặc không xác định nếu không có lần gọi nào trong cửa sổ, hoặc mẫu chưa đủ; không diễn giải <code>NaN</code> là độ trễ bằng 0. Việc chia tổng sum-rate cho count-rate tạo mean đúng trọng số; **không lấy trung bình giản đơn của độ trễ trung bình các instance** khi lưu lượng giữa chúng chênh lệch.

### 9.3. p95 từ histogram có thể cộng gộp

Khi Timer xuất classic histogram buckets:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(checkout_payment_authorization_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

<code>le</code> là nhãn ranh giới bucket; cần **giữ <code>le</code>** khi tổng hợp classic buckets. Công thức cộng bucket rates của nhiều instance và outcomes rồi ước lượng p95. Đây là giá trị **xấp xỉ dựa trên bucket**, không phải phân vị chính xác từ mọi thời gian request ban đầu.

**Cần biết trước khi dùng:** nếu không cấu hình histogram/SLO buckets thì <code>_seconds_bucket</code> có thể **không tồn tại**, dù Timer vẫn xuất count và sum. Với Micrometer, <code>publishPercentileHistogram()</code> bật histogram hỗ trợ tính phân vị phía Prometheus. <code>serviceLevelObjectives(...)</code> thêm các ranh giới bucket quan trọng. Việc xuất client-side percentiles thông qua <code>publishPercentiles(...)</code> tạo giá trị **không thể cộng gộp chính xác** giữa instances; không lấy trung bình các p95 client-side để gọi là p95 toàn service.

### 9.4. Tỷ lệ lần xác thực hoàn tất trong 300 ms

Ví dụ Timer đã khai báo SLO bucket 300 ms:

~~~promql
sum by (service) (
  rate(checkout_payment_authorization_seconds_bucket{
    environment="prod", le="0.3"
  }[5m])
)
/
sum by (service) (
  rate(checkout_payment_authorization_seconds_count{
    environment="prod"
  }[5m])
)
~~~

Query trả về tỷ lệ **attempts có thời gian không vượt 300 ms**, bao gồm cả declined/error nếu chúng đã được record. Đây là **latency SLI**; nếu SLO còn yêu cầu payment thành công, phải định nghĩa success và tính tỷ lệ riêng hoặc kết hợp cả hai điều kiện nghiệp vụ. Kiểm tra nhãn ranh giới thực tế có đúng <code>le="0.3"</code> hay không: cách biểu diễn bucket phụ thuộc output registry/phiên bản.

### 9.5. Tỷ lệ thanh toán bị từ chối

~~~promql
sum by (service) (
  rate(checkout_payment_authorization_seconds_count{
    environment="prod", outcome="declined"
  }[5m])
)
/
sum by (service) (
  rate(checkout_payment_authorization_seconds_count{
    environment="prod"
  }[5m])
)
~~~

Đây là tỷ lệ **attempts từ chối**, không đồng nghĩa lỗi vận hành cổng thanh toán. Một số nghiệp vụ xem declined là trạng thái hợp lệ, còn <code>error</code> cần alert kỹ thuật. SLI và cảnh báo phải dựa trên hợp đồng sản phẩm.

## 10. Cardinality: phạm vi đo phải hữu hạn

Prometheus lưu một chuỗi thời gian riêng cho **mỗi tổ hợp tên metric và tập nhãn**. Vì vậy, đặt một nhãn có hàng triệu giá trị có thể gây tăng memory, disk, remote write, thời gian scrape và chi phí truy vấn.

Ví dụ:

~~~text
checkout_payment_authorization_seconds_count{
  outcome="approved", service="checkout", instance="pod-a"
}
~~~

Khi thiết kế nhãn cần phân loại:

| Nhãn | Nên dùng? | Lý do |
|---|---|---|
| <code>outcome=approved/declined/error</code> | Nên | Tập giá trị có định nghĩa, hữu hạn |
| <code>service=checkout</code> | Nên | Phục vụ aggregate theo service; có nguồn sự thật |
| <code>environment=prod/staging/dev</code> | Nên | Tránh gộp các môi trường |
| <code>region</code> từ catalog | Có thể | Giá trị hữu hạn, giúp định vị lỗi vùng |
| <code>payment_provider</code> từ allowlist vài nhà cung cấp | Có thể | Chỉ nếu phục vụ một hành động vận hành cụ thể |
| <code>order_id</code>, <code>user_id</code>, <code>session_id</code> | **Không** | Cardinality không giới hạn, rủi ro riêng tư |
| <code>http_path</code> nguyên bản chứa ID | **Không** | Mỗi request có thể tạo một series mới |
| <code>exception_message</code> | **Không** | Giá trị tự do và có thể chứa dữ liệu nhạy cảm |
| <code>sku</code> toàn catalog | Thường tránh | SKU có thể rất nhiều/biến động, cần phân tích giá trị trước |

Trong code ví dụ, Timer được **đăng ký sẵn ba lần** (mỗi outcome một meter). Không tạo mới Timer cho mỗi order hoặc mỗi request với nhãn động.

### Ước lượng số series

Giả sử có 20 instance, 3 outcomes và mỗi Timer histogram tạo khoảng 50 bucket cùng count/sum/max. Số series xấp xỉ:

~~~text
20 instance × 3 outcome × (50 bucket + count + sum + max)
= 3.180 series
~~~

Đây là **ước lượng minh họa**: số bucket thực tế thay đổi theo Micrometer/Prometheus registry, dải duration và thiết lập histogram; nếu có nhiều region/provider/environment sẽ nhân thêm các chiều. Metric histogram là lựa chọn có chi phí, nên bật khi percentile/SLO có giá trị vận hành rõ ràng.

Với Micrometer, có thể dùng <code>minimumExpectedValue</code> và <code>maximumExpectedValue</code> để giới hạn dải bucket cần xuất. Tuy nhiên, không chọn dải quá hẹp che giấu đuôi độ trễ quan trọng; cần kiểm tra các giá trị thực và hành vi bucket vượt dải. Cân bằng độ chính xác phân vị, mức tài nguyên và SLO.

## 11. Đặt nhãn môi trường ở đâu? Tránh tranh chấp với relabeling

Một phần nhãn thuộc **ngữ nghĩa nghiệp vụ** (ví dụ <code>outcome</code>) và một phần thuộc **hạ tầng triển khai** (ví dụ <code>environment</code>, <code>region</code>, <code>instance</code>).

Trong bài, Micrometer thêm common tag <code>service=checkout</code>; Prometheus có thể thêm <code>environment</code> và <code>region</code> ở job/discovery:

~~~yaml
scrape_configs:
  - job_name: spring-checkout
    scrape_interval: 15s
    scrape_timeout: 5s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["checkout-app:8080"]
        labels:
          environment: staging
          region: ap-southeast-1
~~~

<code>checkout-app</code> là tên DNS minh họa khi Prometheus và ứng dụng dùng chung mạng thích hợp (ví dụ Docker Compose). Khi chạy trên host, container hay Kubernetes, địa chỉ target phải được lựa chọn từ **nơi Prometheus thực sự chạy**, không phải địa chỉ nhìn thấy trong browser trên máy người học.

### Cần một nguồn sự thật cho mỗi nhãn

Nếu ứng dụng đã xuất <code>service=checkout</code> mà Prometheus target relabeling lại gán <code>service=payment</code>, các label có thể bị xung đột. Theo cơ chế scrape mặc định của Prometheus, nhãn ở target thường được ưu tiên khi <code>honor_labels</code> không bật, còn nhãn trùng từ sample có thể được đổi tên thành <code>exported_service</code>. Vì vậy:

- Quy định chủ sở hữu của <code>service</code>, <code>environment</code>, <code>region</code>, <code>owner_team</code>.
- Giữ contract nhãn nhất quán giữa code, scrape/discovery, recording rules, alerts và Grafana.
- Không bật <code>honor_labels: true</code> chỉ để che một lỗi thiết kế metadata; cân nhắc tác động đến tính tin cậy nhãn.
- Không dùng tag dữ liệu nhạy cảm như token/session/customer ID vì nhãn được lưu trong TSDB và có thể gửi remote write.

## 12. Kiểm tra endpoint và target theo từng lớp

Sau khi Spring Boot chạy và có ít nhất một lần gọi vào code được instrument:

~~~bash
# Từ môi trường có thể kết nối tới app Actuator:
curl -i http://localhost:8080/actuator/prometheus

# Lọc nhanh những metric do bài học định nghĩa.
curl -fsS http://localhost:8080/actuator/prometheus |
  grep 'checkout_'
~~~

Nếu Windows PowerShell ánh xạ <code>curl</code> thành lệnh khác, hãy dùng <code>curl.exe</code> tương ứng. Các lệnh chạy **từ host** chỉ xác minh host có truy cập được endpoint, chưa chứng minh container Prometheus kết nối được.

Nếu cần chẩn đoán meter theo tên logic trong Spring Boot, endpoint <code>/actuator/metrics</code> có thể hữu ích **khi được bật riêng và được bảo vệ**:

~~~text
GET /actuator/metrics/checkout.orders.created
GET /actuator/metrics/checkout.payment.authorization
~~~

Tên ở endpoint metrics của Actuator thường là **tên Micrometer trước chuẩn hóa** (dùng dấu chấm), khác tên Prometheus dùng dấu gạch dưới/hậu tố. Không mở <code>/actuator/metrics</code> công khai chỉ để tiện debug.

### Từ Prometheus

Mở **Status → Targets** và kiểm tra <code>spring-checkout</code>:

- Target có nằm trong danh sách active không?
- Scrape URL đúng <code>http://checkout-app:8080/actuator/prometheus</code> chưa?
- <code>up{job="spring-checkout"}</code> có bằng 1 sau các scrape gần đây không?
- <code>Last Error</code> có báo DNS, connection refused, HTTP 401/403/404, timeout hoặc lỗi format không?
- Có thực sự xuất các metric custom vào <code>/actuator/prometheus</code> hay không?

Một target <code>up=1</code> **không đảm bảo** code đã chạy qua sự kiện <code>orderCommitted()</code>; Counter có thể hiện với giá trị 0 nếu được đăng ký sẵn, Timer có thể chưa có bucket hoặc samples như mong đợi nếu chưa record. Luôn tạo traffic/lab với kết quả biết trước khi đánh giá.

## 13. Cảnh báo từ tín hiệu nghiệp vụ

Một alert nên phản ánh **một hành động vận hành** rõ ràng, có chủ sở hữu, có đủ thời gian quan sát và không bị nhiễu vì một vài sample.

### Ví dụ 1 — Tỷ lệ lỗi kỹ thuật khi xác thực thanh toán

~~~yaml
groups:
  - name: checkout-business
    rules:
      - alert: CheckoutPaymentAuthorizationErrors
        expr: |
          (
            sum by (service, environment) (
              rate(checkout_payment_authorization_seconds_count{
                environment="prod", outcome="error"
              }[10m])
            )
            /
            clamp_min(
              sum by (service, environment) (
                rate(checkout_payment_authorization_seconds_count{
                  environment="prod"
                }[10m])
              ),
              0.000001
            )
          ) > 0.05
          and on (service, environment)
          (
            sum by (service, environment) (
              increase(checkout_payment_authorization_seconds_count{
                environment="prod"
              }[10m])
            ) > 30
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Tỷ lệ lỗi xác thực thanh toán cao ở {{ $labels.service }}"
          description: "Xem payment provider, dependency timeout và deploy mới."
~~~

Ngưỡng 5% và số attempts hơn 30 trong 10 phút là **con số bài tập**, phải căn theo SLO/traffic thật của từng service. <code>clamp_min</code> tránh chia cho mẫu gần 0, nhưng **không biến thiếu dữ liệu thành success**. Cần giám sát scrape availability/missing series riêng.

### Ví dụ 2 — Số fulfillment đang chạy vượt ngưỡng

~~~yaml
- alert: CheckoutFulfillmentInFlightHigh
  expr: |
    sum by (service, environment) (
      checkout_fulfillment_active{environment="prod"}
    ) > 100
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "Nhiều tác vụ fulfillment đồng thời ở {{ $labels.service }}"
~~~

Ví dụ này là **một rule riêng** cần đặt trong <code>groups[].rules</code> của file alerting rules khi triển khai thật; không phải tệp cấu hình Prometheus hoàn chỉnh. Ngưỡng phải tương ứng công suất hệ thống. Nếu một pod chết và biến mất khỏi discovery, tổng Gauge có thể **giảm**, không có nghĩa backlog hoặc rủi ro đã hết.

### Tránh alert nhầm vì mất dữ liệu

- <code>up=0</code>: scrape target thất bại; điều tra mạng/Actuator/registry.
- Không có series <code>up</code>: target có thể không được discover, bị relabel drop hoặc stale.
- Không có custom metric nhưng <code>up=1</code>: code chưa ghi nhận, meter filter loại metric, tên Prometheus khác tên Micrometer, hoặc lifecycle instrument sai.
- Một truy vấn tỷ lệ trả rỗng: chưa chắc tỷ lệ bằng 0; cần định nghĩa xử lý zero traffic và absent series theo SLO.

Không chỉ dựa vào metric nghiệp vụ của chính một service để kiểm tra service đó có chết hay không. Kết hợp monitoring hạ tầng, HTTP SLI, Prometheus scrape health và các tín hiệu bên ngoài.

## 14. Kiểm thử contract của meter bằng SimpleMeterRegistry

Unit test không cần chạy Prometheus server. Micrometer cung cấp <code>SimpleMeterRegistry</code> để kiểm tra tên meter, tags và count/gauge trong code Java. Ví dụ dùng JUnit 5 và các API trong component ở phần 5:

~~~java
package example.checkout.metrics;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CheckoutBusinessMetersTest {

    @Test
    void countsOrdersOnlyWhenExplicitlyCommitted() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            CheckoutBusinessMeters meters = new CheckoutBusinessMeters(registry);

            assertEquals(0.0, registry.get("checkout.orders.created")
                    .counter().count());
            meters.orderCommitted();
            assertEquals(1.0, registry.get("checkout.orders.created")
                    .counter().count());
        }
    }

    @Test
    void tracksLiveFulfillmentAndReleasesItOnException() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            CheckoutBusinessMeters meters = new CheckoutBusinessMeters(registry);
            assertEquals(0.0, registry.get("checkout.fulfillment.active")
                    .gauge().value());

            assertThrows(IllegalStateException.class, () ->
                    meters.trackFulfillment(() -> {
                        assertEquals(1.0,
                                registry.get("checkout.fulfillment.active")
                                        .gauge().value());
                        throw new IllegalStateException("simulated failure");
                    })
            );
            assertEquals(0.0, registry.get("checkout.fulfillment.active")
                    .gauge().value());
        }
    }

    @Test
    void timesBothApprovedAndFailedPayments() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            CheckoutBusinessMeters meters = new CheckoutBusinessMeters(registry);

            assertTrue(meters.authorizePayment(() -> true));
            assertThrows(IllegalArgumentException.class,
                    () -> meters.authorizePayment(
                            () -> { throw new IllegalArgumentException("test"); }));

            assertEquals(1L,
                    registry.get("checkout.payment.authorization")
                            .tag("outcome", "approved").timer().count());
            assertEquals(1L,
                    registry.get("checkout.payment.authorization")
                            .tag("outcome", "error").timer().count());
        }
    }
}
~~~

**Giới hạn của bài test:** SimpleMeterRegistry kiểm tra Micrometer meter tại chỗ, **không kiểm tra exposition Prometheus, mạng scrape, registry-specific naming, histogram bucket hoặc TLS/Actuator security**. Cần test tích hợp hoặc staging để xác nhận metric sau xuất và PromQL. Các ví dụ test chưa được thực thi trong bước biên soạn tài liệu này.

### Kiểm thử bằng traffic có chủ đích

Trên môi trường staging:

1. Khởi động service và ghi lại trạng thái đầu của Counter.
2. Mô phỏng **một event commit thành công**, xác nhận Counter tăng đúng 1.
3. Chạy fulfillment đồng thời, xác nhận Gauge tăng khi task đang sống và về 0 khi task kết thúc.
4. Thực hiện payment approved, declined và exception; xác minh mỗi Timer outcome tăng count đúng một lần.
5. Đợi ít nhất vài chu kỳ scrape, xác nhận samples trong Prometheus phản ánh những thay đổi đã tạo.
6. Kiểm tra Timer histogram buckets tồn tại **trước** khi dùng histogram_quantile hoặc alert SLO latency.

## 15. Những sai lầm phổ biến và hướng khắc phục

| Hiện tượng | Nguyên nhân thường gặp | Cách sửa |
|---|---|---|
| Counter cao hơn số đơn DB | Đếm trước commit, retry trùng, xử lý event nhiều lần | Định nghĩa lại business boundary, bảo đảm idempotency và nơi ghi nhận |
| Counter giảm sau deploy | JVM restart làm reset state | Dùng <code>rate/increase</code>, không lấy raw value làm số giao dịch bền vững |
| Gauge ra <code>NaN</code> hoặc biến mất | Object theo dõi bị GC vì chỉ giữ weak reference | Giữ state object trong field sống cùng component |
| Gauge không về 0 | Thiếu <code>finally</code>, hoặc task bất đồng bộ kết thúc sau method | Đo đúng vòng đời, cleanup ở completion handler |
| Gauge luôn 0 dù có nhiều request | Công việc bắt đầu/kết thúc giữa hai lần scrape | Chọn Counter/Timer cho số lần hoàn tất, Gauge chỉ đo trạng thái |
| Timer thiếu error samples | Chỉ stop khi success, bỏ đường exception | Dùng <code>try/finally</code> hoặc completion hook |
| p95 query không có dữ liệu | Chưa bật bucket histogram hoặc sai tên meter | Kiểm tra <code>_seconds_bucket</code>, registry/config |
| p95 mọi instance sai | Lấy mean của p95 riêng lẻ | Cộng <code>rate(..._bucket)</code> theo <code>le</code> rồi tính |
| Số series tăng đột biến | Tag orderId/userId/URL raw, hoặc histogram nhiều chiều | Dùng enum/allowlist, cắt nhãn động, giới hạn bucket |
| <code>/actuator/prometheus</code> trả 404 | Thiếu registry hoặc endpoint chưa exposure/đổi base path | Kiểm tra dependencies, property và path |
| HTTP 401/403 ở scrape | Spring Security/proxy yêu cầu auth | Cấu hình quyền truy cập chỉ cho Prometheus, không tắt bảo vệ bừa bãi |
| <code>up=1</code> nhưng metric không có | Code chưa chạy, meter bị filter, tên Prometheus khác | So Micrometer name, raw exposition, metrics filter |
| <code>checkout_orders_created_total</code> không thấy | Registry naming khác dự kiến hoặc đã thêm hậu tố sai | Đọc raw <code>/actuator/prometheus</code>, tránh đoán |
| Alert không firing dù service chết | Tỷ lệ có mẫu rỗng hoặc chính Prometheus không đánh giá được | Thêm giám sát <code>up</code>/absent và lớp ngoài |
| Đếm trùng HTTP requests | Spring Boot đã tự tạo <code>http.server.requests</code> | Chỉ thêm metric cho sự kiện nghiệp vụ khác tầng HTTP |

## 16. Runbook triển khai có kiểm soát

Một metric mới là **hợp đồng dữ liệu lâu dài**, có thể tồn tại trong TSDB, dashboard và alert rules lâu hơn vòng đời một release code.

1. **Ghi metric contract**: câu hỏi, loại, tên logic, đơn vị, business boundary, nhãn cho phép và nơi chịu trách nhiệm.
2. **Kiểm tra instrumentation sẵn có**: Spring Boot HTTP/JVM, Micrometer Observation và SDK khác; tránh đo trùng chính sự kiện.
3. **Đăng ký meter có kiểm soát**: inject Spring-managed registry, tạo counter/timer trước với nhãn enum; Gauge giữ state mạnh.
4. **Kiểm thử các đường thành công/lỗi/retry**: count/timer không bỏ sót exception, Gauge không kẹt, transaction không tính sai.
5. **Kiểm tra endpoint và bảo mật**: chỉ exposure <code>prometheus</code> khi cần, quản lý network/auth/TLS, tránh public dữ liệu.
6. **Kiểm tra target trong Prometheus**: đúng DNS/path/port, <code>up=1</code>, tên metric và nhãn đúng.
7. **Theo dõi cardinality**: số sample, series churn, bucket count, số nhãn/histogram dimension; xem chi phí trước khi mở rộng.
8. **Viết dashboard và rule từ output thật**: không hardcode giả định rằng mọi Micrometer version sẽ xuất cùng suffix/buckets.
9. **Triển khai theo replica/region**: kiểm tra scrape success, SLI, TSDB và app latency/CPU sau release.
10. **Có rollback/migration**: nếu đổi metric name hoặc tag, cập nhật recording rules, alerts, dashboards và các consumer; dữ liệu cũ không tự đổi tên.

### Checklist chấp nhận

| Câu hỏi | Bằng chứng |
|---|---|
| Counter đo sự kiện **sau commit**? | Unit test và logic ở after-commit/business event |
| Gauge đo trạng thái thật và cleanup cả exception? | Test <code>finally</code>, số không âm |
| Timer bao phủ các outcomes và có SLO buckets? | Test, raw exposition và PromQL |
| Nhãn chỉ chứa giá trị hữu hạn? | Enum/allowlist và đánh giá cardinality |
| Endpoint đã bảo vệ theo topology? | Network policy, Spring Security, TLS/auth |
| Prometheus scrape thành công? | Targets, <code>up=1</code> |
| Tên/đơn vị metric đúng? | Raw <code>/actuator/prometheus</code> |
| Alert có xử lý thiếu dữ liệu, zero traffic? | Rule tests và runbook giám sát |
| Rollback có làm hỏng consumer cũ? | Review recording/alerting rules và dashboards |

## 17. Bài tập tự đánh giá có đáp án

**Bài 1 — Số đơn commit.** Một HTTP POST trả 202 rồi xử lý đơn bất đồng bộ và có thể thất bại. Counter nên tăng ở request handler hay sau khi đơn thực sự được commit? **Đáp án:** sau commit/event xác nhận thành công nếu metric định nghĩa là <code>orders.created</code>. Nếu muốn đếm HTTP attempts, dùng instrumentation HTTP hoặc một metric được định nghĩa riêng, không nhập nhằng hai khái niệm.

**Bài 2 — Gauge hay Counter cho backlog?** Hàng đợi có 500 việc chờ, giảm còn 200 sau khi xử lý. **Đáp án:** Gauge lấy kích thước queue có thẩm quyền. Counter chỉ phù hợp để đếm số việc enqueue/dequeue tích lũy, không trực tiếp biểu diễn backlog hiện tại nếu thiếu đối chiếu.

**Bài 3 — Bị GC làm mất Gauge.** Một method chỉ tạo <code>new AtomicInteger(0)</code> để đăng ký Gauge rồi không lưu reference. **Đáp án:** Micrometer giữ weak reference tới state, nên Gauge có thể biến mất/NaN. Lưu object trong field sống cùng component.

**Bài 4 — Payment bị throw.** Code Timer chỉ <code>stop()</code> sau câu lệnh <code>return true</code>. **Đáp án:** các lần throw không được record, làm lệch throughput/latency. Dùng <code>try/finally</code> và outcome error.

**Bài 5 — Mean latency.** Vì sao <code>rate(sum[5m]) / rate(count[5m])</code> đúng hơn mean của từng instance? **Đáp án:** ratio của tổng sum/count được trọng số theo số attempts; mean của các instance không điều chỉnh cho lưu lượng khác nhau.

**Bài 6 — p95 của service.** Có ba instance, mỗi instance có bucket histogram và p95 riêng. **Đáp án:** cộng bucket rates theo nhãn <code>le</code> rồi dùng <code>histogram_quantile()</code>, không lấy trung bình các giá trị p95.

**Bài 7 — Nhãn <code>orderId</code>.** Muốn filter metrics theo một order cụ thể. **Đáp án:** không đưa ID vào label; dùng logs/traces để truy dấu đơn, giữ metrics cho những chiều hữu hạn như outcome/service/region.

**Bài 8 — Timer đã có Counter?** Cần throughput thanh toán. **Đáp án:** dùng <code>rate(checkout_payment_authorization_seconds_count[5m])</code>; không tạo Counter thứ hai chỉ để đếm y hệt attempts.

**Bài 9 — App trả HTTP 200 cho Actuator nhưng PromQL rỗng.** **Đáp án:** có thể job chưa scrape, filter nhãn sai, chưa tạo sự kiện, metric chưa đăng ký hoặc tên chuẩn hóa khác. Kiểm tra lần lượt Targets, raw exposition, tên và label.

**Bài 10 — Không có traffic mà error rate trả rỗng.** Có nên biến thành 0 và gọi là success? **Đáp án:** không mặc định. Cần phân biệt không có giao dịch hợp lệ với mất metrics, và quy định chính sách zero traffic theo SLO.

## 18. Tài liệu tham khảo chính thức

- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator, Micrometer, Spring-managed <code>MeterRegistry</code>, custom metrics và common tags.
- [Spring Boot — Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): <code>prometheus</code> endpoint, exposure, security, management port/base path.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): ngữ nghĩa Counter, increment và lưu ý không đếm trùng Timer.
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html): trạng thái tại thời điểm đọc, weak reference và Gauge builder.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): Timer count/sum, unit, record và <code>Timer.Sample</code>.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): SLO buckets, aggregable histogram, giới hạn tính percentile.
- [Micrometer — Prometheus](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): các series <code>_seconds_count</code>, <code>_seconds_sum</code>, <code>_seconds_bucket</code> và cách query.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): job scrape, metrics path, labels và timeout.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate()</code>, <code>increase()</code>, <code>histogram_quantile()</code>, <code>clamp_min()</code>.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): đặt tên nhất quán, đơn vị cơ sở và kiểm soát cardinality.

**Kết luận:** khi thêm metrics nghiệp vụ cho Spring Boot, hãy xác định **điều gì cần biết và lúc nào sự kiện thật sự xảy ra** trước khi gọi Micrometer. Dùng Counter cho đơn hàng đã commit, Gauge cho công việc đang thực hiện, Timer cho thời lượng hoàn tất; giữ nhãn hữu hạn, bảo vệ Actuator, và kiểm tra tên/series trên exporter trước khi viết PromQL. Một bộ ba metric nhỏ nhưng đúng ngữ nghĩa sẽ giúp Prometheus, TSDB, recording/alerting rules và Grafana tạo ra tín hiệu đáng tin hơn nhiều so với hàng nghìn series không có hợp đồng rõ ràng.
