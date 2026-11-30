# Kết hợp Micrometer, JMX và tracing mà tránh ghi trùng dữ liệu

Một ứng dụng Spring Boot có thể đồng thời có Micrometer, JMX, Datadog Java tracer và nhiều exporter. Mỗi thành phần đều hữu ích, nhưng nếu không xác định ai chịu trách nhiệm cho từng tín hiệu, cùng một đại lượng có thể được gửi qua nhiều đường hoặc cùng một request được instrument nhiều lần.

Bài học thuộc chương **Java và Spring Boot** của module Datadog. Mục tiêu là phối hợp ba nguồn quan sát: Micrometer cho metrics ứng dụng, JMX cho các MBean cần theo dõi và tracing cho đường đi request. Bạn sẽ lập bản đồ dữ liệu, chọn nguồn chính, kiểm chứng các trường hợp trùng và thay đổi cấu hình mà vẫn giữ đủ khả năng điều tra.

Các ví dụ cấu hình Spring Boot bên dưới dùng nhánh **3.5**. Với phiên bản khác, cần đối chiếu property và dependency tương ứng; không ghép property của nhiều thế hệ Boot vào cùng một file.

## 1. Tách công cụ đo, đường xuất và dữ liệu nhận được

Một đường metrics có ít nhất ba phần:

```text
Giá trị trong ứng dụng
       |
       v
Meter hoặc MBean
       |
       v
Registry / collector / exporter
       |
       v
Datadog metric series
```

Ví dụ một độ sâu hàng đợi có thể được biểu diễn bằng Micrometer Gauge, bằng JMX attribute hoặc bằng cả hai. Việc có hai cách đọc giá trị không bắt buộc phải tạo hai đường gửi cùng một tín hiệu tới Datadog.

Micrometer hỗ trợ gửi tới Datadog trực tiếp qua HTTP API hoặc qua StatsD registry sử dụng DogStatsD. Đây là hai đường export có thể lựa chọn cho cùng hệ thống meters. [Nguồn: Micrometer Datadog](https://docs.micrometer.io/micrometer/reference/implementations/datadog.html).

Trong tracing, đường đi khác:

```text
Một request / thao tác nghiệp vụ
       |
       v
Instrumentation tạo spans và truyền context
       |
       v
Tracing pipeline gửi dữ liệu APM
       |
       v
Trace để điều tra từng lần thực thi
```

Counter tổng số đơn hàng và trace của một đơn hàng không phải dữ liệu trùng chỉ vì đều nói về checkout. Chúng trả lời những câu hỏi khác nhau. Vấn đề cần xử lý là hai nguồn cùng đo một nghĩa, cùng xuất tới một đích mà chưa có mục đích hoặc cách sử dụng rõ ràng.

## 2. Nhận diện các thành phần thường bị gọi chung là JMX

Trong một ứng dụng Java, từ “JMX” có thể chỉ nhiều thành phần:

| Thành phần | Vai trò |
| --- | --- |
| MBean Server trong JVM | Nơi expose các attributes và operations |
| Micrometer JMX registry | Biểu diễn các Micrometer meters thành MBeans |
| JMXFetch do Datadog Agent chạy | Đọc MBeans của JVM được cấu hình |
| JMX collection trong Datadog Java tracer | Đường thu JMX nằm cùng tracer trong ứng dụng |
| JMX exposure của ứng dụng/Actuator | Expose các đối tượng quản trị theo cấu hình framework |

Micrometer JMX registry không phải collector gửi trực tiếp tới Datadog. Nhưng nếu Agent đọc MBeans do registry đó tạo, dữ liệu có thể đi thêm một vòng:

```text
Micrometer Meter
   |
   +--> Datadog/StatsD registry --> Datadog
   |
   +--> JMX registry --> MBean --> JMXFetch --> Datadog
```

Đây là một nguồn trùng thường bị bỏ sót khi người vận hành chỉ kiểm tra các HTTP exporters.

Datadog Java integration dùng JMXFetch để kết nối MBean Server và thu metrics; việc thu qua Agent cần kết nối JMX phù hợp. [Nguồn: Datadog Java integration](https://docs.datadoghq.com/integrations/java/).

Đừng coi việc tắt Micrometer JMX registry là đã tắt mọi MBean của JVM. Cũng đừng tắt toàn bộ JMX của ứng dụng khi mục tiêu chỉ là ngừng xuất một nhóm meters qua JMX registry.

## 3. Ba kiểu trùng cần được xử lý khác nhau

### Trùng đường xuất

Một Micrometer counter được gửi qua cả Datadog HTTP registry và DogStatsD, cùng đến một Datadog organization. Tùy tên metric, tags và cách tổng hợp, dữ liệu có thể bị cộng thêm, nằm ở những series khác nhau hoặc khó phân biệt ở giao diện.

### Trùng phép đo

JVM memory được thu bởi Micrometer JVM binder, tracer runtime metrics và một JMX check bên ngoài. Chúng có thể có tên hoặc tags khác nhau, dù cùng phục vụ câu hỏi về bộ nhớ JVM.

### Trùng instrumentation

Một HTTP request được một Java agent và một tracing pipeline khác cùng instrument/export. Kết quả có thể là spans mô tả lặp cùng một ranh giới, các trace tách rời hoặc hai bộ dữ liệu APM cho cùng traffic.

Không có một thao tác “deduplicate” chung giải quyết cả ba. Cần xác định nguồn tạo dữ liệu và đường truyền trước, rồi ngừng đúng phần đang lặp.

Một số dạng nhìn giống trùng nhưng là hợp lệ: server span và client span ở hai phía lời gọi HTTP; metrics request tổng hợp và trace cụ thể; hai node ứng dụng cùng phát một gauge theo instance. Việc xóa một nguồn chỉ vì đường biểu đồ giống nhau có thể làm mất dữ liệu cần thiết.

## 4. Lập bảng trách nhiệm cho từng nhóm tín hiệu

Một kiến trúc minh họa cho service `orders-api`:

| Nhóm tín hiệu | Nguồn chính đã chọn | Đường tới Datadog | Phần cần tránh xuất lặp |
| --- | --- | --- | --- |
| Request traces | Datadog Java tracer | APM Agent | Pipeline tracing thứ hai cùng tạo/export request spans |
| JVM runtime | Datadog Java tracer runtime metrics | Đường runtime đã cấu hình | Micrometer JVM meters hoặc external JMX defaults tương đương |
| Metrics nghiệp vụ | Micrometer | Một StatsD registry → DogStatsD | Datadog HTTP registry/JMX registry xuất lại cùng meters |
| MBean pool legacy riêng | External JMXFetch có include hẹp | Datadog Agent | Micrometer gauge đo lại cùng nghĩa của pool đó |
| Host/container | Agent integration tương ứng | Datadog Agent | Gán nhầm một JVM metric thành host-wide metric |

Đây là quyết định của ví dụ, không phải quy tắc rằng runtime metrics luôn phải thuộc tracer. Một đội có thể chọn JMX bên ngoài làm nguồn chính, miễn là ghi rõ phạm vi và tắt đường tương đương sau khi kiểm chứng.

Datadog hỗ trợ Java runtime metrics để quan sát bộ nhớ, garbage collection và hoạt động runtime cùng dữ liệu APM. Chúng có cấu hình thu và vận chuyển riêng cần được kiểm tra. [Nguồn: Runtime Metrics](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/).

Mỗi dòng trong bảng nên có người chịu trách nhiệm, mục đích sử dụng, metric names, tags, đơn vị và dashboard/monitor đang phụ thuộc. “Nguồn chính” phải gắn với một đại lượng có nghĩa cụ thể, không chỉ một tên sản phẩm.

## 5. Chọn một đường export Micrometer cho Datadog

Trong ví dụ này, ứng dụng có Actuator và dependency `io.micrometer:micrometer-registry-statsd` tương thích với BOM của Spring Boot. Dùng registry được framework quản lý và inject `MeterRegistry` vào code.

Cấu hình lab dự kiến:

```yaml
management:
  statsd:
    metrics:
      export:
        enabled: true
        flavor: datadog
        host: 127.0.0.1
        port: 8125
        protocol: udp

  datadog:
    metrics:
      export:
        enabled: false

  jmx:
    metrics:
      export:
        enabled: false

  metrics:
    tags:
      service: orders-api
      env: lab
```

Spring Boot 3.5 có cấu hình riêng cho từng registry; StatsD cho phép đặt host, port, protocol và flavor. Micrometer JMX registry là một cơ chế export khác với domain JMX riêng. [Nguồn: Spring Boot 3.5 Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html).

Địa chỉ `127.0.0.1` chỉ phù hợp khi Agent/DogStatsD thực sự ở loopback của ứng dụng. Trong container, cần dùng địa chỉ hoặc socket tương ứng với deployment.

Các registry khác đang tồn tại trong dự án vẫn phải được kiểm kê. Ví dụ YAML không tự tìm và vô hiệu một registry được tạo thủ công trong Java code.

Một composite registry gửi tới nhiều backend có thể có chủ đích. Điều cần tránh trong kiến trúc này là nhiều nhánh cùng gửi lại một bộ meters tới cùng đích Datadog mà không có mục tiêu riêng.

Nếu chọn HTTP API thay cho DogStatsD, đảo lại quyết định export: giữ registry Datadog, tắt đường StatsD tương đương và cấu hình site/credentials theo môi trường. Không cần bật cả hai để “chắc dữ liệu tới”.

## 6. Dùng MeterRegistry được quản lý và ghi một sự kiện một lần

Đoạn controller lab dưới đây tạo một counter và một gauge. Đây là dữ liệu thử nghiệm, không phải endpoint quản trị dùng cho production:

```java
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class MetricsOwnershipLabController {

    private final Counter accepted;
    private final AtomicInteger queueDepth = new AtomicInteger();

    public MetricsOwnershipLabController(MeterRegistry registry) {
        accepted = Counter.builder("lab.orders.accepted")
                .description("Successful lab acceptance operations")
                .register(registry);

        Gauge.builder("lab.orders.queue.depth",
                        queueDepth, AtomicInteger::get)
                .description("Current lab queue depth")
                .register(registry);
    }

    @PostMapping("/lab/accepted")
    public Map<String, String> accept() {
        accepted.increment();
        return Map.of("state", "accepted");
    }

    @PostMapping("/lab/queue")
    public Map<String, Integer> queue(
            @RequestParam("depth") int depth) {
        if (depth < 0) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "depth must be non-negative");
        }
        queueDepth.set(depth);
        return Map.of("depth", depth);
    }
}
```

Gauge đọc giá trị hiện tại; counter ghi các sự kiện tăng. Gauge không bảo toàn mọi giá trị trung gian giữa các lần đọc, nên không dùng nó thay counter cho tổng request. [Nguồn: Micrometer Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html).

Field `queueDepth` giữ đối tượng đo sống cùng controller. Không tạo một đối tượng gauge mới theo từng request.

Các quy tắc thiết kế của ví dụ:

- Không tự tạo thêm `DatadogMeterRegistry` bên cạnh registry đã được Boot quản lý.
- Không vừa tăng counter thủ công vừa dùng một cơ chế khác đếm lại cùng sự kiện nghiệp vụ.
- Không dùng Trace ID, order ID hoặc timestamp làm metric tag.
- Định nghĩa rõ “accepted” được ghi ở ranh giới nào.

Việc thêm một meter cùng tên không đồng nghĩa tạo được một phép đo độc lập. Ngược lại, gọi `increment()` hai lần trên cùng counter chắc chắn thay đổi nghĩa của dữ liệu, dù chỉ có một exporter.

## 7. Loại nhóm JVM meters đã có nguồn chính

Nếu bảng trách nhiệm chọn tracer runtime metrics cho JVM, có thể không export lại Micrometer meters thuộc nhóm JVM. Ví dụ bổ sung cấu hình theo phạm vi đã quyết định:

```yaml
management:
  metrics:
    enable:
      jvm: false
```

Đây là phần cấu hình cần ghép vào cây `management` hiện có, không tạo hai key `management` độc lập trong cùng YAML.

Một cách tương đương ở cấp registry là MeterFilter:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MeterOwnershipConfiguration {

    @Bean
    MeterFilter omitJvmMetersOwnedByTracer() {
        return MeterFilter.denyNameStartsWith("jvm.");
    }
}
```

Chọn một cách rõ ràng cho ví dụ. MeterFilter có thể từ chối meter, biến đổi meter ID hoặc cấu hình thống kê; bộ lọc cần được áp dụng trước khi các meters liên quan được sử dụng. [Nguồn: Micrometer Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html).

Không mở rộng bộ lọc sang mọi `process.*`, `system.*` hoặc pool metrics chỉ vì tên trông gần nhau. Trước hết xác nhận nguồn thay thế có cùng phạm vi, đơn vị và ý nghĩa cần dùng.

Cũng không cần tắt Actuator hoặc toàn bộ Micrometer để bỏ một nhóm JVM meters. Cách đó có thể làm mất metrics nghiệp vụ và HTTP observations đang hữu ích.

Sau thay đổi, kiểm tra cả hai phía: meter không mong muốn ngừng được export, và metric JVM được chọn làm nguồn chính vẫn có dữ liệu mới.

## 8. Giữ JMXFetch bên ngoài ở phạm vi MBean riêng

Giả sử một thư viện legacy expose MBean:

```text
ObjectName: lab.orders:type=LegacyPool
Attribute: WaitingThreads
Meaning: số thread hiện đang chờ tài nguyên của pool này
Type: gauge, đơn vị thread
```

Đây là contract giả định cho cấu hình minh họa. Chỉ áp dụng khi ứng dụng thực tế có MBean và attribute tương ứng; không coi tên này là MBean mặc định của Spring Boot.

Cấu hình JMX check dự kiến:

```yaml
init_config:
  is_jmx: true
  collect_default_metrics: false
  conf:
    - include:
        bean: "lab.orders:type=LegacyPool"
        attribute:
          WaitingThreads:
            alias: lab.orders.legacy_pool.waiting_threads
            metric_type: gauge

instances:
  - host: 127.0.0.1
    port: 9999
    name: orders-legacy-pool
    user: "<JMX_USER>"
    password: "<JMX_PASSWORD>"
    tags:
      - service:orders-api
      - env:lab
```

Ví dụ giả định JMX endpoint đã được cấu hình để Agent kết nối bằng thông tin phù hợp. Nó không thiết lập RMI endpoint hoặc tạo MBean.

Datadog JMX integration hỗ trợ lọc theo bean/attribute, đặt alias và metric type. `collect_default_metrics: false` ở ví dụ nhằm giữ check này cho MBean riêng đã chọn thay vì bật thêm bộ JVM mặc định. [Nguồn: JMX collection configuration](https://docs.datadoghq.com/integrations/java/#configuration).

Tránh include mọi bean thuộc domain `metrics` khi Micrometer đang export trực tiếp cùng các meters đó. Nếu cần thu một MBean khác trong domain này, chọn đúng bean và attribute có mục đích.

Với nhiều instance JMX check, kiểm tra chúng có vô tình cùng đọc một JVM hoặc cùng bean hay không. Một file cấu hình thứ hai không tự tạo một nguồn dữ liệu khác.

## 9. Kiểm tra cả JMX collection nằm trong Java tracer

Một nguồn quan trọng là JMX collection của `dd-java-agent`. Cấu hình Java tracer có `DD_JMXFETCH_ENABLED` và các tùy chọn JMXFetch liên quan; vì vậy, một external JMX check không phải nơi duy nhất cần kiểm kê. [Nguồn: Java SDK JMX configuration](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

Có hai lựa chọn kiến trúc:

| Lựa chọn | Tracer/JVM metrics | External JMX |
| --- | --- | --- |
| A: ví dụ của bài | Giữ runtime/JVM metrics đã chọn | Chỉ thu MBean legacy, không thu JVM defaults |
| B: JMX ngoài là nguồn chính | Vô hiệu phần thu tương đương trong tracer theo cấu hình phù hợp | Thu đúng bộ JVM/MBean đã chọn |

Đừng dùng một cờ có tên “runtime” như bằng chứng rằng mọi đường JMX trong phiên bản đang chạy đã ngừng. Cần đọc cấu hình hiệu lực, kiểm tra các tùy chọn JMXFetch và quan sát dữ liệu mới.

Khi chuyển nguồn, lập danh sách metric cũ và mới. Các dashboard có thể phụ thuộc vào tên metric, tags hoặc loại metric của nguồn cũ; tắt nguồn trước khi chuyển truy vấn có thể tạo khoảng trống giám sát.

Tắt phần metrics tương đương không đồng nghĩa phải tắt tracing của Java agent. Hãy tác động đúng chức năng đã xác định, rồi kiểm tra trace request vẫn nối được tới downstream.

## 10. Micrometer Metrics khác với Micrometer Tracing

Micrometer Metrics dùng `MeterRegistry` cho counters, gauges, timers và các phép đo tổng hợp. Micrometer Tracing cung cấp facade cho tracing libraries. Spring Boot có thể auto-configure tracing bridges và exporters khi dependency phù hợp có mặt. [Nguồn: Spring Boot Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).

Vì vậy, việc giữ Micrometer metrics nghiệp vụ không bắt buộc ứng dụng phải chạy thêm một tracing pipeline độc lập bên cạnh Datadog Java tracer.

Trong kiến trúc A của bài:

```text
Micrometer Metrics --> StatsD registry --> DogStatsD
Datadog Java tracer --> APM Agent
JMXFetch riêng --> MBean legacy được chọn
```

Kiểm kê tracing theo các câu hỏi:

- Có bao nhiêu Java agents đang gắn vào JVM?
- Có tracing bridge/provider nào được tạo trong ứng dụng?
- Span nào được tạo tự động, span nào do code tùy chỉnh?
- Có bao nhiêu exporters gửi các spans đó?
- Các bên có dùng chung context hay tạo hai trace song song?

Hai spans lồng nhau không tự là lỗi. Nhưng nếu cùng một ranh giới HTTP được tạo/export lặp bởi hai pipeline, cần chọn pipeline chịu trách nhiệm hoặc cấu hình interoperability được hỗ trợ cho tổ hợp phiên bản đó.

Một trường hợp khác là dùng OpenTelemetry API để tạo span ứng dụng nhưng để Datadog SDK xử lý dữ liệu theo cơ chế hỗ trợ. Điều này khác với việc chạy thêm một SDK/exporter độc lập; phải đối chiếu hướng dẫn tích hợp cụ thể trước khi áp dụng. [Nguồn: Server-Side Custom Instrumentation](https://docs.datadoghq.com/tracing/trace_collection/custom_instrumentation/server-side/).

Không giải quyết span trùng bằng cách xóa mọi Micrometer dependency. Các dependency chỉ phục vụ metrics có thể hoàn toàn không phải nguồn tạo span.

## 11. Kiểm tra nghĩa trước khi cộng hoặc thay thế metrics

Một request HTTP có thể đồng thời đóng góp vào:

- Micrometer HTTP server timer.
- APM request metrics.
- Counter nghiệp vụ `lab.orders.accepted`.
- Client HTTP metrics của một lời gọi dependency.

Các tín hiệu này có thể khác mẫu số, vị trí đo và tập dữ liệu. Không cộng chúng thành “tổng requests” chỉ vì đều tăng khi có traffic.

Tương tự, một tên giống nhau chưa bảo đảm cùng unit hoặc type. Cần ghi:

| Thuộc tính | Ví dụ câu hỏi |
| --- | --- |
| Ý nghĩa | Đếm attempt hay giao dịch hoàn tất? |
| Unit | Giây, mili giây, byte hay phần tử? |
| Type | Gauge, count, rate hay distribution? |
| Phạm vi | Một process, pool hay toàn service? |
| Tags | Có host/instance/pool khác nhau không? |
| Khoảng tổng hợp | Delta theo step hay giá trị tích lũy? |

Datadog có các metric submission types và cách ánh xạ sang kiểu hiển thị; cách tổng hợp phải phù hợp với type thực tế. [Nguồn: Metrics Types](https://docs.datadoghq.com/metrics/types/).

Không lấy một giá trị tích lũy từ JMX rồi đặt tên giống counter đã được registry biến đổi thành rate. Hai đường có thể cho biểu đồ rất khác mà chưa phải lỗi collector.

Cũng không dùng trung bình hai nguồn để che việc số đếm tăng gấp đôi. Việc đó không sửa nguồn dữ liệu và có thể tiếp tục làm sai khi một trong hai exporter ngừng.

## 12. Dữ liệu trùng không phải lúc nào cũng hiện thành hai đường

Trong Datadog, custom metric được nhận diện theo tổ hợp metric name và các tag values, bao gồm host. Thay đổi tags có thể tạo thêm series; nhiều tổ hợp tags làm tăng lượng custom metrics cần quản lý. [Nguồn: Custom Metrics](https://docs.datadoghq.com/metrics/custom_metrics/).

Hai trường hợp cần phân biệt:

### Hai đường cùng identity

Nếu hai nguồn gửi cùng tên và cùng tags, giao diện có thể chỉ hiện một identity. Với số đếm hoặc delta, dữ liệu có thể bị cộng thêm; với gauge, bạn có thể thấy nhiều lần cập nhật hoặc giá trị cạnh tranh thay vì một con số đúng bằng hai lần.

### Hai đường khác identity

Một đường có `host:app-1`, đường kia không có host hoặc gắn instance khác; hoặc hai exporters đổi tên theo naming convention khác nhau. Khi đó xuất hiện nhiều series hoặc nhiều metric names cho cùng một nghĩa.

Vì vậy, không có hai đường biểu đồ chưa chứng minh không trùng. Ngược lại, có hai series theo hai process không tự chứng minh lỗi.

Khi chẩn đoán, có thể dùng một nhãn nguồn tạm thời trong lab để tách đường gửi. Sau đó đưa về bộ tags đã thiết kế; nhãn chẩn đoán không phải phương án duy trì hai publishers vô thời hạn.

Tránh tạo tag `trace_id`, `order_id` hay mã lần gửi ngẫu nhiên trên metrics. Chúng làm phân mảnh series và không thay thế việc liên kết với trace.

## 13. Bài thực hành: xác nhận trách nhiệm từng tín hiệu

Chuẩn bị một ứng dụng Spring Boot lab đã có APM, Actuator, StatsD registry và controller ở mục 6. JMX MBean legacy là phần tùy chọn, chỉ chạy khi có MBean đúng contract.

### Bước 1 — Lập inventory trước thay đổi

Ghi các registries/exporters đang active, Java agents, tracing bridges, external JMX checks và phần JMX/runtime metrics trong tracer.

Với mỗi đường, ghi đích Datadog organization/site, tên metrics, tags và người phụ trách. Việc chỉ tìm trong một file YAML có thể bỏ sót registry được tạo bằng Java code hoặc cấu hình từ môi trường.

### Bước 2 — Thử một giá trị gauge ổn định

Gửi:

```powershell
curl.exe -X POST "http://127.0.0.1:8080/lab/queue?depth=7"
```

Giữ giá trị đủ lâu qua các chu kỳ đọc/export, rồi tìm metric thực tế trong Datadog. Kiểm tra tên sau naming convention, tags, unit và instance.

Đổi depth thành 11 và quan sát chuyển mức. Không yêu cầu mọi giá trị trung gian của gauge phải xuất hiện.

### Bước 3 — Thử counter với số thao tác đã biết

Ví dụ gửi 20 thao tác lab, không có cơ chế retry tự động ở phía gọi:

```powershell
1..20 | ForEach-Object { curl.exe -s -X POST "http://127.0.0.1:8080/lab/accepted" }
```

Ghi thời gian bắt đầu/kết thúc và số response thành công. Đọc metric type cùng cửa sổ tổng hợp phù hợp trước khi so sánh với 20.

Với UDP, sampling/transport, biên cửa sổ và độ trễ export, cần giải thích sai lệch bằng bằng chứng; không coi một lần hiển thị khác 20 là đủ kết luận trùng. Đồng thời kiểm tra code có increment đúng một lần cho mỗi thao tác hay không.

### Bước 4 — Xác nhận runtime và tracing vẫn hoạt động

Sau khi bỏ Micrometer JVM meters đã chọn, kiểm tra metric JVM từ nguồn chính vẫn có dữ liệu mới. Gửi một request qua dependency và xác nhận trace còn quan hệ mong muốn.

Nếu mất cả JVM metrics, đó là thiếu nguồn thay thế hoặc cấu hình vận chuyển cần xử lý; không đánh dấu thành công chỉ vì số series giảm.

### Bước 5 — Kiểm tra JMX riêng nếu có

Xác nhận Agent đọc đúng MBean legacy và chỉ export attributes được include. Kiểm tra external JMX check không bật lại JVM defaults trái với bảng trách nhiệm.

Nếu MBean không tồn tại, ghi phần này chưa thực hiện. Không tạo alias và coi metric vắng mặt là một kết quả deduplication thành công.

### Bước 6 — Thay một đường gửi trong mỗi đợt

Khi nghi ngờ hai publishers trùng, tạm dừng một đường trong phạm vi lab, phát dữ liệu mới và so sánh. Không cùng lúc đổi tên metric, tags, export interval và dashboard query vì kết quả sẽ khó giải thích.

Chờ đủ qua độ trễ export và cửa sổ hiển thị. Dữ liệu lịch sử của đường cũ vẫn có thể xuất hiện; hãy phân biệt điểm dữ liệu mới với lịch sử.

## 14. Chuyển nguồn mà không tạo khoảng trống giám sát

Trong môi trường thật, trước khi tắt một nguồn metric:

1. Xác định dashboard và monitor đang dùng nguồn đó.
2. Đối chiếu nguồn thay thế về nghĩa, type, unit và tags.
3. Tạo truy vấn thay thế có thể kiểm tra.
4. So sánh trên một giai đoạn có giới hạn và ghi rõ không cộng hai nguồn.
5. Chuyển consumer sang nguồn chính đã chọn.
6. Ngừng export đường cũ và xác nhận dữ liệu mới không còn đến.

Nếu phải chạy song song trong giai đoạn chuyển đổi, dùng tên hoặc phạm vi phân biệt để so sánh có chủ đích. Giai đoạn này cần có điểm kết thúc; chạy hai nguồn mãi chỉ vì một dashboard cũ chưa được cập nhật là một khoản nợ vận hành.

Đối với tracing, lưu trace ví dụ trước và sau thay đổi. Kiểm tra số HTTP attempts thực tế, quan hệ parent–child, context propagation và nguồn tạo spans. Một trace ngắn hơn chưa tự chứng minh tracing sạch hơn.

Một bản ghi kết quả có thể dùng bảng:

| Tín hiệu | Nguồn giữ lại | Nguồn ngừng | Consumer đã chuyển | Dữ liệu mới xác nhận | Người phụ trách |
| --- | --- | --- | --- | --- | --- |
| JVM memory | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế |
| Business counter | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế |
| Legacy pool | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế |
| HTTP traces | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế |

## 15. Chẩn đoán nhanh và tự đánh giá

| Triệu chứng | Giả thuyết cần kiểm tra |
| --- | --- |
| Counter cao gần gấp đôi thao tác đã biết | Hai exporters hoặc hai lần increment |
| Gauge có hai bộ tags | Hai nguồn gửi khác identity hoặc hai instance hợp lệ |
| Hai nhóm tên JVM cùng mô tả memory | Micrometer binder, tracer runtime và external JMX chồng phạm vi |
| Tắt registry JMX nhưng metric vẫn tới | Còn registry trực tiếp hoặc JMX collector khác |
| Tắt external JMX nhưng JVM metric vẫn tới | Tracer JMX/runtime metrics hoặc Micrometer vẫn gửi |
| Spans lặp sau khi thêm tracing starter | Provider/instrumentation/exporter thứ hai |
| HTTP timer và APM hits không khớp | Khác định nghĩa, thời gian, nguồn hoặc phép tổng hợp |
| Series giảm nhưng monitor mất dữ liệu | Consumer chưa chuyển hoặc nguồn thay thế thiếu |
| Config đã tắt nhưng đồ thị còn | Lịch sử, cửa sổ tổng hợp hoặc config chưa hiệu lực |

Hãy tự trả lời ba câu hỏi:

- Với mỗi tín hiệu quan trọng, có chỉ ra được nguồn đo và một đường export chính không?
- Có phân biệt được hai nguồn cùng nghĩa với hai metric bổ sung cho nhau không?
- Sau khi ngừng phần trùng, có bằng chứng dashboard, monitor và trace vẫn đáp ứng nhu cầu điều tra không?

Kết quả cần đạt là một kiến trúc có trách nhiệm rõ: Micrometer đo phần ứng dụng đã chọn, JMX thu đúng MBeans cần thiết, tracing nối các bước thực thi. Mỗi phần đóng góp thông tin có mục đích và có thể kiểm chứng, giúp kiểm soát dữ liệu thu thập mà vẫn giữ khả năng vận hành dựa trên dữ liệu.