# Thu thập Micrometer metrics bằng DogStatsD hoặc Datadog registry

Micrometer cho phép ứng dụng Java ghi số liệu qua một giao diện chung, rồi dùng registry phù hợp để xuất dữ liệu. Với Datadog, hai lựa chọn phổ biến là gửi tới DogStatsD của Agent bằng StatsD registry hoặc gửi trực tiếp tới Datadog API bằng Datadog registry. Chọn tuyến thu thập phải đi cùng kiểm tra loại số liệu, tag, thời gian xuất và cách truy vấn.

Bài này dùng một dịch vụ checkout làm ví dụ. Mục tiêu là đo số thao tác được chấp nhận, thời gian xử lý và độ dài hàng đợi; sau đó chứng minh số liệu vào đúng Datadog organization, có tag ổn định và không bị thu thập hai lần.

## 1. Phân biệt Micrometer, registry và Agent

Một `MeterRegistry` quản lý các meter của Micrometer. `Counter`, `Timer` và `Gauge` mô tả cách đo; registry quyết định cách chuyển những phép đo đó sang hệ thống đích.

```mermaid
flowchart LR
    A["Ứng dụng Java: Counter, Timer, Gauge"] --> B["MeterRegistry"]
    B --> C["StatsdMeterRegistry"]
    B --> D["DatadogMeterRegistry"]
    C -->|"DogStatsD protocol"| E["DogStatsD trong Agent"]
    E --> F["Datadog"]
    D -->|"HTTPS API theo chu kỳ"| F
```

Sơ đồ thể hiện hai lựa chọn. Trong triển khai thông thường của một tập metric, chọn một tuyến chủ đích. Không cần bật cả hai chỉ để “chắc chắn có dữ liệu”.

| Thành phần | Trách nhiệm | Bằng chứng cần kiểm tra |
|---|---|---|
| Mã instrumentation | Ghi đúng sự kiện và trạng thái | Đúng vị trí gọi, đúng đơn vị, đúng tag |
| Micrometer registry | Chuyển phép đo sang dạng xuất | Registry nào đang hoạt động, meter nào được đăng ký |
| DogStatsD của Agent | Nhận và xử lý bản tin từ tuyến StatsD | Đúng endpoint, Agent có nhận dữ liệu |
| Datadog registry | Gửi số liệu qua API từ JVM | Đúng API endpoint, key và kết quả xuất |
| Nền tảng Datadog | Lưu, truy vấn, hiển thị và cảnh báo | Đúng tên metric, loại dữ liệu, khoảng thời gian và tag |

Micrometer có triển khai riêng cho StatsD; dùng tuyến DogStatsD không đòi hỏi thêm `java-dogstatsd-client` chỉ để registry hoạt động. Tài liệu Micrometer mô tả cả tuyến HTTP API và tuyến DogStatsD. [Micrometer Datadog](https://docs.micrometer.io/micrometer/reference/implementations/datadog.html).

Việc cài một Datadog Java tracer để có APM traces không tự chứng minh các meter nghiệp vụ của Micrometer đã được xuất. Ngược lại, thấy custom metric không chứng minh distributed tracing đã được cấu hình. Hai kết quả cần được xác minh riêng rồi mới kết nối bằng các tag thống nhất.

## 2. Chọn tuyến thu thập theo nhu cầu vận hành

| Tiêu chí | StatsD registry → DogStatsD | Datadog registry → HTTP API |
|---|---|---|
| Dependency xuất metric | `micrometer-registry-statsd` | `micrometer-registry-datadog` |
| Đích trực tiếp của JVM | Endpoint DogStatsD | API endpoint của Datadog site |
| API key trong ứng dụng cho tuyến này | Không cần key chỉ để gửi tới Agent cục bộ | Cần API key qua cấu hình secret |
| Thành phần gửi đến Datadog | Agent | Registry trong JVM |
| Bổ sung metadata container từ Agent | Có thể sử dụng khi được hỗ trợ và cấu hình đúng | Không đi qua DogStatsD để được bổ sung theo cơ chế đó |
| Điểm điều tra ban đầu | Registry, endpoint và Agent | Registry, HTTPS, xác thực và chu kỳ xuất |
| Mối quan tâm về lưu lượng | Tốc độ bản tin và năng lực Agent | Số lượt xuất, batch và phản hồi API |

Nếu tổ chức đã quản lý Agent trên mỗi node, DogStatsD tạo một điểm thu thập gần ứng dụng. Nếu ứng dụng cần xuất trực tiếp và có thể quản lý kết nối HTTPS cùng secret tương ứng, Datadog registry là lựa chọn rõ ràng. Chọn theo topology và trách nhiệm vận hành, sau đó đo tài nguyên và độ tin cậy trên tải đại diện.

Tài liệu Micrometer nhận xét tuyến API có hiệu quả cao khi có thể chọn giữa hai tuyến, đồng thời đề cập khả năng gặp giới hạn API. Không chuyển nhận xét đó thành bảo đảm rằng API luôn nhanh hơn trong mọi ứng dụng. Một quyết định triển khai cần xem cả số instance, số meter, yêu cầu mạng và khả năng quản lý Agent.

## 3. Quản lý dependency và phiên bản

Dùng BOM của Micrometer hoặc cơ chế quản lý dependency của framework. Các ví dụ Maven dưới đây giả định phiên bản đã được quản lý; nếu dự án không có BOM thì phải khai báo một phiên bản tương thích.

Với Spring Boot, ứng dụng cần Actuator để sử dụng các khả năng tự cấu hình được trình bày trong bài:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Chọn dependency cho tuyến DogStatsD:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-statsd</artifactId>
</dependency>
```

Hoặc chọn dependency cho tuyến HTTP API:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-datadog</artifactId>
</dependency>
```

Khi làm bài thử chuyển tuyến, có thể giữ cả hai dependency nhưng phải tắt rõ tuyến không dùng. Trong sản phẩm, kiểm tra cả dependency gián tiếp để tránh một thư viện dùng chung đưa thêm registry vào classpath ngoài dự kiến.

Spring Boot có thể tự cấu hình registry theo implementation xuất hiện trên classpath và kết hợp chúng trong composite registry. Vì vậy, “ứng dụng khởi động được” chưa cho biết chỉ có một exporter đang chạy. [Metrics trong Spring Boot](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).

Các cấu hình Spring Boot trong bài dùng tên thuộc tính hiện hành dạng `management.statsd.metrics.export.*` và `management.datadog.metrics.export.*`. Với dự án cũ, đối chiếu tài liệu đúng phiên bản; không trộn cấu hình từ các thế hệ framework khác nhau.

## 4. Đặt tên và tag chung trước khi tạo meter

Chọn tên có ý nghĩa nghiệp vụ, dạng chữ thường phân cách bằng dấu chấm. Ví dụ:

| Meter | Ý nghĩa |
|---|---|
| `learning.checkout.accepted` | Số thao tác được chấp nhận thành công |
| `learning.checkout.duration` | Thời gian xử lý các lần gọi checkout |
| `learning.checkout.queue.depth` | Số phần tử hiện có trong hàng đợi |

Dùng các tag có tập giá trị kiểm soát được: `env`, `service`, `version`, `channel`, `operation`. Không ghép request ID, order ID hoặc URL chứa ID vào tên meter.

Cấu hình chung cho ví dụ Spring Boot:

```yaml
management:
  metrics:
    tags:
      env: "${APP_ENV:lab}"
      service: checkout-api
      version: "${APP_VERSION:local}"
```

Đây là cấu hình tag cho Micrometer. Không mặc định rằng chỉ đặt `DD_SERVICE` cho tracer thì mọi registry Micrometer tự đọc được tag tương ứng. Nếu muốn dùng cùng biến môi trường, ánh xạ nó một cách tường minh trong cấu hình ứng dụng.

Trong Java không có framework, thiết lập trước khi đăng ký meter:

```java
registry.config().commonTags(
    "env", "lab",
    "service", "checkout-api",
    "version", "local"
);
```

Common tags cần có trước khi các meter được đăng ký. Việc thêm tag sau đó không phải cách đáng tin cậy để sửa mọi meter đã tồn tại. Micrometer cũng chuyển đổi tên theo naming convention của backend, nên tên trong mã và tên ngoài nền tảng cần được đối chiếu. [Đặt tên meter và common tags](https://docs.micrometer.io/micrometer/reference/concepts/naming.html).

Trong tuyến API trực tiếp, thiết kế cả danh tính instance nếu cần điều tra theo JVM. Không gắn tùy tiện `host` bằng một tên dùng chung cho nhiều máy. Nếu sử dụng `hostTag` để ánh xạ tag thành trường host của Datadog, giá trị phải tương ứng với danh tính host đã được đội vận hành thống nhất.

## 5. Viết instrumentation dùng được với cả hai tuyến

Lớp minh họa sau chỉ phụ thuộc Micrometer core. Nó nhận registry từ bên ngoài, phù hợp để được tạo và giữ trong vòng đời dịch vụ.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.atomic.AtomicInteger;

public final class CheckoutTelemetry {
    private final MeterRegistry registry;
    private final Counter accepted;
    private final Timer duration;
    private final AtomicInteger queueDepth = new AtomicInteger();

    public CheckoutTelemetry(MeterRegistry registry) {
        this.registry = registry;

        this.accepted = Counter.builder("learning.checkout.accepted")
            .description("Checkout operations accepted successfully")
            .tag("channel", "web")
            .register(registry);

        this.duration = Timer.builder("learning.checkout.duration")
            .description("Time spent handling a checkout call")
            .tag("operation", "submit")
            .register(registry);

        Gauge.builder(
                "learning.checkout.queue.depth",
                queueDepth,
                AtomicInteger::get
            )
            .description("Items currently waiting in the checkout queue")
            .register(registry);
    }

    public void handle(Runnable operation) {
        Timer.Sample sample = Timer.start(registry);
        try {
            operation.run();
            accepted.increment();
        } finally {
            sample.stop(duration);
        }
    }

    public void setQueueDepth(int value) {
        queueDepth.set(value);
    }
}
```

Ví dụ có hai ngữ nghĩa khác nhau: counter tăng khi thao tác hoàn tất thành công, còn timer ghi thời gian cả khi thao tác ném exception. Không suy ra tỷ lệ lỗi bằng cách ghép hai phép đo này nếu chưa xét rõ phạm vi nghiệp vụ.

`Timer` đã có số lần quan sát cùng tổng thời gian. Nếu chỉ muốn đếm số lần thực thi của chính thao tác đã được timer đo, không cần thêm một counter trùng nghĩa. Counter riêng ở đây có mục đích đếm kết quả được chấp nhận. [Timer của Micrometer](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).

Đối tượng `queueDepth` được giữ bằng field để tránh mất đối tượng được gauge theo dõi. Gauge lấy giá trị tại các thời điểm quan sát; nếu hàng đợi tăng rồi giảm giữa hai lần lấy mẫu, đỉnh đó có thể không xuất hiện trên biểu đồ. Không dùng gauge làm bộ đếm mọi sự kiện. [Gauge của Micrometer](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html).

Trong ứng dụng Spring, hãy đăng ký lớp này thành bean hoặc tạo nó tại một nơi được quản lý rõ vòng đời, truyền `MeterRegistry` mà framework cung cấp. Chỉ thêm dependency không tự tạo lớp đo nghiệp vụ hay tự gọi `handle`.

## 6. Tuyến A: gửi qua DogStatsD

### 6.1. Cấu hình Spring Boot cho UDP

Phần cấu hình riêng của tuyến DogStatsD:

```yaml
management:
  statsd:
    metrics:
      export:
        enabled: true
        flavor: datadog
        protocol: udp
        host: "${DD_AGENT_HOST:127.0.0.1}"
        port: 8125
        polling-frequency: 10s
  datadog:
    metrics:
      export:
        enabled: false
```

Gộp cấu hình này với common tags của mục trước bằng cơ chế profile hoặc cấu hình ứng dụng phù hợp. Giá trị `127.0.0.1` chỉ đúng khi endpoint nằm trong cùng không gian mạng mà ứng dụng truy cập được. Trong container, localhost là chính container hoặc Pod tùy mô hình; kiểm tra topology thực tế.

Phải dùng `flavor: datadog` để gửi theo định dạng có tag phù hợp với DogStatsD. Không chọn Etsy rồi mong các chiều dữ liệu được mã hóa giống nhau.

Agent cần lắng nghe đúng port và nhận được lưu lượng từ ứng dụng. Nếu luồng đi từ container khác, kiểm tra bind address, cấu hình cho phép non-local traffic và mapping UDP cần thiết. Mở một TCP port cùng số không thay thế được kết nối UDP. [Thiết lập DogStatsD](https://docs.datadoghq.com/extend/dogstatsd/).

### 6.2. Java thuần có thể khởi tạo registry trực tiếp

Nếu không dùng Spring Boot, có thể tạo cấu hình tường minh:

```java
import io.micrometer.core.instrument.Clock;
import io.micrometer.statsd.StatsdConfig;
import io.micrometer.statsd.StatsdFlavor;
import io.micrometer.statsd.StatsdMeterRegistry;

StatsdConfig statsdConfig = new StatsdConfig() {
    @Override
    public String get(String key) {
        return null;
    }

    @Override
    public StatsdFlavor flavor() {
        return StatsdFlavor.DATADOG;
    }

    @Override
    public String host() {
        return "127.0.0.1";
    }

    @Override
    public int port() {
        return 8125;
    }
};

StatsdMeterRegistry registry =
    new StatsdMeterRegistry(statsdConfig, Clock.SYSTEM);
```

Đây là đoạn khởi tạo đặt trong bootstrap của ứng dụng. Đăng ký tag chung rồi tạo meter, giữ registry suốt vòng đời dịch vụ và đóng nó khi dừng theo cơ chế quản lý tài nguyên của ứng dụng.

`StatsdMeterRegistry` không chặn khởi động để chờ kết nối sẵn sàng; phép đo ở giai đoạn đầu có thể bị mất. Không tạo registry, ghi một mẫu rồi thoát ngay và dùng kết quả đó để đánh giá toàn bộ tuyến. [Micrometer StatsD](https://docs.micrometer.io/micrometer/reference/implementations/statsD.html).

### 6.3. UDS là lựa chọn theo khả năng hỗ trợ

Với phiên bản hỗ trợ UDS datagram, Micrometer dùng `protocol: uds_datagram` và `host` là đường dẫn tuyệt đối như `/var/run/datadog/dsd.socket`, không thêm `unix://` vào giá trị host. Xác minh socket, mount, quyền và runtime phù hợp trước khi đổi transport. Đây là quy tắc riêng của Micrometer, có thể khác cú pháp endpoint của client DogStatsD khác.

## 7. Tuyến B: Datadog registry gửi trực tiếp qua API

Phần cấu hình Spring Boot riêng cho tuyến API:

```yaml
management:
  statsd:
    metrics:
      export:
        enabled: false
  datadog:
    metrics:
      export:
        enabled: true
        api-key: "${DD_API_KEY}"
        uri: "${DATADOG_METRICS_URI}"
        step: 30s
```

Cấp `DD_API_KEY` bằng cơ chế quản lý secret của môi trường. `DATADOG_METRICS_URI` là URI gốc đầy đủ của API site tương ứng; ví dụ site EU dùng `https://api.datadoghq.eu`. Không dùng URL đăng nhập giao diện Datadog và không thêm sẵn `/api/v1/series` vào URI gốc.

Đặt URI tường minh giúp tránh gửi tới site mặc định ngoài dự kiến. Một biến `DD_SITE` mà Agent biết đọc không có nghĩa Datadog registry của Micrometer tự chuyển sang endpoint tương ứng.

Registry thực hiện xuất theo chu kỳ. Với `step: 30s`, tạo tải thử đủ lâu để có các khoảng xuất hoàn chỉnh; không mong một lần tăng counter được thấy tức thì. API key dùng cho xuất số liệu, còn application key là tùy chọn bổ sung để xuất metadata như mô tả và đơn vị theo tích hợp Spring Boot. Chỉ cấu hình application key khi cần và đã có quyền thích hợp. [Cấu hình Datadog registry trong Spring Boot](https://docs.spring.io/spring-boot/reference/actuator/metrics.html#actuator.metrics.export.datadog).

Với Java thuần, một cấu hình tương đương có thể là:

```java
import io.micrometer.core.instrument.Clock;
import io.micrometer.datadog.DatadogConfig;
import io.micrometer.datadog.DatadogMeterRegistry;

import java.time.Duration;
import java.util.Objects;

String apiKey = Objects.requireNonNull(
    System.getenv("DD_API_KEY"), "Missing DD_API_KEY"
);
String apiUri = Objects.requireNonNull(
    System.getenv("DATADOG_METRICS_URI"), "Missing DATADOG_METRICS_URI"
);

DatadogConfig config = new DatadogConfig() {
    @Override
    public String get(String key) {
        return null;
    }

    @Override
    public String apiKey() {
        return apiKey;
    }

    @Override
    public String uri() {
        return apiUri;
    }

    @Override
    public Duration step() {
        return Duration.ofSeconds(30);
    }
};

DatadogMeterRegistry registry =
    new DatadogMeterRegistry(config, Clock.SYSTEM);
```

Đoạn Java là lựa chọn thay cho cơ chế tự cấu hình, không phải một registry bổ sung cần tạo bên cạnh registry mà Spring Boot đang quản lý.

Trong tuyến này, Agent vẫn có thể tồn tại để thu thập host metrics, logs hoặc traces. Tuy nhiên, metric xuất trực tiếp từ JVM không đi qua DogStatsD để nhận metadata container theo đường đó. Các tag cần để tìm đúng dịch vụ phải được ứng dụng hoặc registry cung cấp rõ ràng.

## 8. Hiểu Counter, Timer và chu kỳ xuất

Đừng đồng nhất số hiển thị cục bộ trong một meter với số thô sẽ thấy trên backend. Micrometer có thể tổng hợp theo chu kỳ và chuyển đổi dạng dữ liệu theo yêu cầu của registry. [Rate aggregation trong Micrometer](https://docs.micrometer.io/micrometer/reference/concepts/rate-aggregation.html).

Ví dụ giả định ứng dụng xử lý ổn định 60 thao tác thành công trong 30 giây. Các câu hỏi hợp lý là:

- Throughput có gần 2 thao tác mỗi giây trong giai đoạn tải ổn định không?
- Tổng theo cửa sổ thử có gần 60 sau khi xét ranh giới thời gian và dữ liệu đến chậm không?
- Tag nào đang tách một dịch vụ thành nhiều chuỗi?

Không mặc định metric sẽ là một counter tích lũy từ lúc JVM khởi động, rồi áp dụng thêm đạo hàm bất kể loại số liệu. Với DogStatsD, bản tin count được Agent chuẩn hóa khi lưu như rate; cần dùng cách truy vấn phù hợp khi muốn tốc độ hoặc tổng theo khoảng. [Gửi metric qua DogStatsD](https://docs.datadoghq.com/metrics/custom_metrics/dogstatsd_metrics_submission/).

Các khoảng thời gian dưới đây có vai trò khác nhau:

| Khoảng thời gian | Vai trò |
|---|---|
| Độ dài thao tác nghiệp vụ | Thời gian timer đang đo |
| Polling của gauge | Khi registry đọc giá trị đối tượng đang theo dõi |
| Buffer của tuyến StatsD | Khi bản tin đang chờ được đẩy đi |
| Cửa sổ thống kê của registry | Tính các thống kê theo thời gian tương ứng |
| Step xuất của Datadog registry | Chu kỳ xuất dữ liệu qua API |
| Rollup của truy vấn Datadog | Gộp điểm để hiển thị hoặc tính toán |

Đổi `step` ở một tuyến không phải cách đặt mọi khoảng thời gian thành cùng giá trị. Trong StatsD registry, `pollingFrequency`, buffering và `step` có trách nhiệm khác nhau; `step` còn liên quan các thống kê có cửa sổ như max. [StatsdConfig](https://github.com/micrometer-metrics/micrometer/blob/main/implementations/micrometer-registry-statsd/src/main/java/io/micrometer/statsd/StatsdConfig.java).

Khi so sánh hai tuyến, giữ cùng tải trong nhiều chu kỳ, chọn cửa sổ bao phủ đầy đủ và kiểm tra đơn vị. Chênh lệch ở vài điểm đầu hoặc cuối cửa sổ chưa đủ chứng minh một tuyến “đếm sai”.

## 9. Timer histogram và percentile không tự tương đương giữa hai tuyến

Một `Timer` có thể tạo nhiều metric hoặc nhiều phép thống kê. Không nhìn tên meter trong Java rồi mặc định có đúng một chuỗi cùng tên với cùng loại ở mọi registry.

Với tuyến DogStatsD, Micrometer mặc định phát timer dưới dạng timing, được xử lý như histogram. Khi bật `publishPercentileHistogram()` cho meter trong triển khai hỗ trợ, Micrometer có thể gửi timer hoặc distribution summary dưới dạng Datadog distribution. Đây là hành vi được mô tả riêng trong tích hợp Datadog; không suy ra mọi backend đều xử lý tùy chọn giống nhau. [Hành vi Timer của Micrometer Datadog](https://docs.micrometer.io/micrometer/reference/implementations/datadog.html#_through_dogstatsd_approach).

Ví dụ bật có chủ đích cho một timer:

```java
Timer timer = Timer.builder("learning.checkout.duration.distribution")
    .tag("operation", "submit")
    .publishPercentileHistogram()
    .register(registry);
```

Đặt tên khác trong bài thử để quan sát loại dữ liệu mới, thay vì đổi hành vi của một metric đang phục vụ monitor mà chưa đánh giá tác động.

Với Datadog registry gửi API, các phép thống kê của timer được registry xuất qua các series theo implementation, chẳng hạn count, average, sum và max. Không coi việc thêm cùng tùy chọn histogram là bằng chứng rằng đã có cùng một Datadog distribution với tuyến DogStatsD. [Triển khai DatadogMeterRegistry](https://github.com/micrometer-metrics/micrometer/blob/main/implementations/micrometer-registry-datadog/src/main/java/io/micrometer/datadog/DatadogMeterRegistry.java).

Phân biệt hai câu hỏi: “p95 của từng instance đã được client tính” và “p95 của toàn bộ request qua nhiều instance”. Trung bình hoặc lấy max các p95 riêng lẻ không tạo ra p95 toàn hệ thống. Client-side percentiles không thể được tổng hợp tùy ý qua các bộ tag. [Histogram và percentile trong Micrometer](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html).

Trước khi viết monitor p95, xác nhận kiểu dữ liệu trên Datadog, cách tổng hợp giữa instance và đơn vị thời gian. Không sao chép nguyên truy vấn của một tuyến sang tuyến còn lại chỉ vì dashboard trông tương tự.

## 10. Kiểm chứng từ meter trong JVM đến Datadog

### Bước 1: Xác nhận instrumentation được gọi

Phát một lượng tải lab có thể đếm độc lập. Ví dụ, gọi 120 thao tác trong một giai đoạn thử, chủ động tạo một số thao tác thất bại và giữ hàng đợi ở giá trị dễ quan sát. Ghi lại thời gian bắt đầu, kết thúc và số thao tác thành công.

Nếu dùng Spring Boot, endpoint metrics có thể giúp xem meter cục bộ khi được bật và bảo vệ phù hợp. Tìm theo tên trong mã như `learning.checkout.accepted`; endpoint này không chứng minh exporter đã chuyển số liệu thành công. Không mở thêm endpoint ra Internet chỉ để làm bài thử.

### Bước 2: Xác nhận đúng registry đang hoạt động

Đối chiếu cấu hình hiệu lực, profile được bật và registry bean thực tế. Kiểm tra rằng không có cả StatsD lẫn Datadog exporter đang xuất cùng tập dữ liệu ngoài dự kiến. Nếu ứng dụng tạo registry riêng nhưng meter được ghi vào registry khác, phía đích có thể không nhận được gì.

### Bước 3: Xác nhận chặng xuất

Với DogStatsD, xem status và log Agent cùng endpoint UDP hoặc UDS. Với API, xem log xuất dữ liệu, kết quả HTTP và kết nối HTTPS đến đúng site. Không ghi secret vào log để kiểm tra cấu hình.

### Bước 4: Tìm metric và tag trên Datadog

Chọn đúng organization, tìm theo tiền tố `learning.checkout`, sau đó xem tên và loại thực tế đã xuất. Với gauge của ví dụ, có thể bắt đầu bằng:

```text
avg:learning.checkout.queue.depth{env:lab,service:checkout-api}
```

Đối chiếu giá trị với trạng thái hàng đợi trong giai đoạn thử. Sau đó kiểm tra counter và các thống kê timer theo tên thực tế, loại dữ liệu và đơn vị đã nhận.

### Bước 5: Đối chiếu hai nguồn bằng cửa sổ đủ dài

So sánh tổng nghiệp vụ hoặc throughput ở cùng bộ tag và cùng thời gian. Nếu truy vấn gộp nhiều version, host hoặc instance, ghi rõ phạm vi đó. Một gauge của nhiều instance được lấy trung bình không bằng tổng số phần tử của tất cả hàng đợi.

## 11. Kiểm soát trùng lặp và cardinality

Ba kiểu trùng lặp thường gặp:

1. Cùng meter được composite registry xuất qua cả DogStatsD và API.
2. Cùng nghiệp vụ vừa được đo thủ công vừa được framework tự động đo với ý nghĩa chồng lấn.
3. Các tên khác nhau đo cùng một đại lượng rồi được cộng chung trong dashboard.

Đặt một tag thử nghiệm ổn định như `collection_path:dogstatsd` hoặc `collection_path:api` khi so sánh riêng hai tuyến trong lab. Khi chủ động chạy song song, lọc rõ từng tuyến; không cộng chúng thành throughput sản phẩm. Tag phân biệt là công cụ kiểm chứng, không phải lý do giữ hai luồng trùng nghĩa mãi mãi.

Giới hạn giá trị tag tại nơi tạo dữ liệu. Ví dụ `route:/orders/{id}` có tập giá trị kiểm soát được tốt hơn đường dẫn chứa từng order ID. Không dùng exception message làm giá trị tag; thông tin chi tiết phù hợp hơn trong log hoặc trace đã có ngữ cảnh.

Có thể thêm giới hạn phòng ngừa trước khi đăng ký meter:

```java
import io.micrometer.core.instrument.config.MeterFilter;

registry.config().meterFilter(
    MeterFilter.maximumAllowableTags(
        "learning.checkout",
        "channel",
        8,
        MeterFilter.deny()
    )
);
```

Ví dụ đặt giới hạn số giá trị tag `channel` cho meter có tiền tố tương ứng. Khi chạm giới hạn, meter mới phù hợp điều kiện có thể bị từ chối; đây không phải cơ chế tự gộp các giá trị dư thành `other`. Vẫn cần chuẩn hóa dữ liệu ngay trong ứng dụng. [Meter filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html).

Chi phí không chỉ phụ thuộc số tên meter trong mã. Tag, số instance và số thống kê tạo từ timer có thể làm tăng số chuỗi. Bật percentile cho mọi meter hoặc xuất toàn bộ metric mặc định mà không xem nhu cầu có thể tạo nhiều dữ liệu ít được sử dụng.

## 12. Khoanh vùng lỗi theo triệu chứng

| Triệu chứng | Kiểm tra đầu tiên |
|---|---|
| Không có meter ngay trong JVM | Lớp đo có được tạo, luồng nghiệp vụ có gọi, MeterFilter có từ chối không |
| Có meter cục bộ nhưng không có registry xuất | Dependency, tự cấu hình và registry thực sự được truyền vào mã |
| DogStatsD không nhận dữ liệu | Host/port, UDP khác TCP, topology container và cấu hình nhận Agent |
| Gửi UDP không báo lỗi nhưng không có metric | Endpoint, gói bị mất, Agent nhận và gửi; không lấy “không exception” làm xác nhận |
| API báo lỗi xác thực | Secret, organization/site phù hợp và cấu hình hiệu lực |
| API báo giới hạn hoặc liên tục lỗi mạng | Chu kỳ, số instance, số batch, egress và chính sách retry của phiên bản đang dùng |
| Gauge biến mất hoặc không đổi | Vòng đời đối tượng được theo dõi, polling và cách cập nhật giá trị |
| Thấy giá trị khoảng gấp đôi | Hai exporter, hai lần instrumentation hoặc truy vấn gộp trùng nguồn |
| Timer khác giữa hai tuyến | Loại metric, thống kê được xuất, đơn vị, step và rollup |
| Thiếu tag env/service | Common tags được áp dụng trước meter, cấu hình Micrometer khác cấu hình tracer |
| Metric có trong site khác dự kiến | URI của Datadog registry hoặc site của Agent, tùy tuyến |

Khi chuyển tuyến, không sửa đồng thời tên metric, tag, chu kỳ và instrumentation nếu không cần thiết. Một thay đổi có phạm vi rõ ràng giúp xác định khác biệt do đường thu thập hay do ngữ nghĩa số liệu.

## 13. Bài thực hành và tiêu chí hoàn thành

Trong lab, chọn một tuyến ban đầu, cấu hình dependency và tạo ba meter ở ví dụ. Chạy ứng dụng đủ lâu để vượt các chu kỳ xuất và lấy mẫu. Giữ một báo cáo gồm tên metric trên Datadog, tag, đơn vị, thời gian thử và lượng nghiệp vụ đã phát.

Sau khi tuyến đầu hoạt động, chuyển sang tuyến còn lại bằng profile riêng. Chứng minh tuyến cũ đã tắt, giữ nguyên logic đo và thực hiện lại cùng bài thử. Với timer, ghi rõ thống kê nào so sánh được và thống kê nào khác mô hình.

| Tiêu chí | Bằng chứng hoàn thành |
|---|---|
| Đúng tuyến | Registry thực tế khớp profile đã chọn |
| Đúng dữ liệu | Counter, timer và gauge phản ánh ý nghĩa đã mô tả |
| Đúng phạm vi | Metric vào đúng organization/site và có tag lab |
| Không trùng | Một nguồn thu thập chủ đích cho cùng tập metric |
| Có khả năng điều tra | Biết xem meter, log exporter hoặc status Agent |
| Có kiểm soát chi phí | Tag hữu hạn, thống kê timer được bật có lý do |

Tự kiểm tra:

- Vì sao thêm Datadog registry không cần Agent cho chính tuyến xuất metric đó?
- Vì sao thêm StatsD registry không cần thêm Java DogStatsD client để hoạt động?
- Một meter có trong Actuator đã chứng minh số liệu đến Datadog chưa?
- Vì sao `DD_SERVICE` của tracer và tag service của Micrometer cần được đối chiếu?
- Vì sao không nên áp dụng đạo hàm thêm một lần cho mọi counter nhìn thấy trên Datadog?
- Khi gauge không giữ được một đỉnh ngắn, đó có chắc là lỗi exporter không?
- Điều gì cần được xác minh trước khi dùng cùng một monitor p95 cho hai tuyến?
- Tại sao một bộ lọc giới hạn tag không thay thế việc chuẩn hóa giá trị tag trong mã?

Kết quả cần đạt là một luồng metric có thể giải thích: mã đo đại lượng nào, registry xuất theo cách nào, tag do đâu cung cấp và truy vấn nào phản ánh đúng ý nghĩa nghiệp vụ.