# Kiểm thử meter bằng SimpleMeterRegistry và kiểm soát trạng thái giữa các lần chạy

Metrics là trạng thái tích lũy. Một test có thể pass khi chạy riêng nhưng fail trong cả suite nếu counter, timer hoặc gauge bị dùng chung với test trước. Để kiểm tra instrumentation đáng tin cậy, cần kiểm soát cả hành vi ghi meter lẫn vòng đời của registry và đối tượng được đo.

Trong chương **Kiểm thử Actuator**, bài học này dùng SimpleMeterRegistry để kiểm tra tên, tag, count, thời gian và giá trị gauge mà không khởi động Spring hoặc gửi dữ liệu ra backend. Ví dụ dùng API Micrometer do Spring Boot 3.5 quản lý và JUnit Jupiter.

## 1. SimpleMeterRegistry phù hợp với điều gì?

SimpleMeterRegistry giữ dữ liệu meter trong bộ nhớ và không xuất nó sang hệ thống giám sát. Nó giúp kiểm tra mã ứng dụng có ghi phép đo đúng không. Xem [Micrometer: Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html).

| Câu hỏi | SimpleMeterRegistry phù hợp? |
|---|---|
| Counter có tăng sau sự kiện không? | Có |
| Timer có count và total time đúng không? | Có |
| Tag có đúng giá trị hữu hạn không? | Có |
| Gauge có đọc đúng trạng thái hiện tại không? | Có |
| Meter có bị filter của registry loại không? | Có, nếu test cài đúng filter |
| Endpoint Prometheus xuất đúng tên/bucket không? | Cần registry và endpoint tương ứng |
| OTLP gửi đúng header/temporality không? | Cần kiểm tra exporter tương ứng |
| Dashboard/alert tính đúng không? | Cần test truy vấn hoặc hệ thống giám sát |
| Auto-configuration của Boot đăng ký binder đúng không? | Cần context/integration test |

Không dùng việc counter trong SimpleMeterRegistry đúng để kết luận Prometheus đã scrape được hoặc Collector đã nhận OTLP.

## 2. Bắt đầu từ hợp đồng instrumentation

Ví dụ một bộ xử lý đơn hàng có hai phép đo:

| Meter | Ý nghĩa |
|---|---|
| orders.processing, Timer | Đếm và đo thời gian mọi lần xử lý, kể cả thất bại |
| orders.accepted, Counter | Đếm riêng những lần xử lý thành công |
| channel=web | Nhóm nguồn đã được chuẩn hóa |

Timer đã có count, nên không cần thêm một counter attempts chỉ để lặp lại đúng số lượt mà timer đã đếm. Counter accepted trong ví dụ có ý nghĩa khác: nó chỉ tăng khi nghiệp vụ thành công.

Các yêu cầu cần test:

1. Thành công tăng accepted đúng một.
2. Thất bại không tăng accepted.
3. Cả thành công và thất bại đều được timer ghi.
4. Exception nghiệp vụ không bị instrumentation nuốt mất.
5. Tên và tag đúng hợp đồng.
6. Test mới không kế thừa tổng đếm từ test trước.

Đây là các yêu cầu của ứng dụng, không phải bài kiểm tra lại mọi chức năng có sẵn của Micrometer.

## 3. Dependency

Trong dự án đã dùng dependency management của Spring Boot:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Micrometer core được đưa vào qua hệ thống dependency của Actuator. Trong một thư viện chỉ dùng Micrometer, có thể khai báo core theo BOM tương ứng thay vì thêm cả starter Actuator.

Không ghim một phiên bản test của Micrometer khác phiên bản runtime rồi suy ra kết quả hai bên tương đương.

## 4. Inject registry để có thể cô lập

Tệp OrderProcessor.java:

```java
package com.example.orders;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;

public final class OrderProcessor {

    private final MeterRegistry registry;
    private final Runnable reserveInventory;
    private final Counter accepted;
    private final Timer processing;

    public OrderProcessor(
            MeterRegistry registry, Runnable reserveInventory) {
        this.registry = Objects.requireNonNull(registry);
        this.reserveInventory =
                Objects.requireNonNull(reserveInventory);
        this.accepted = Counter.builder("orders.accepted")
                .tag("channel", "web")
                .description("Number of successfully accepted orders")
                .register(registry);
        this.processing = Timer.builder("orders.processing")
                .tag("channel", "web")
                .description("Time spent processing an order")
                .register(registry);
    }

    public void process() {
        Timer.Sample sample = Timer.start(registry);
        try {
            reserveInventory.run();
            accepted.increment();
        }
        finally {
            sample.stop(processing);
        }
    }
}
```

Runnable là ranh giới đơn giản cho ví dụ. Trong dự án thật, nó có thể là interface nghiệp vụ trả kết quả. Không dùng callback này để che lỗi hoặc tạo thread nền ngoài ý muốn.

Điểm quan trọng:

- Registry là dependency tường minh.
- Mỗi sample thuộc một lần gọi.
- Timer dừng trong finally.
- Accepted tăng sau thao tác thành công.
- Timer.start(registry) dùng clock của đúng registry.

Nếu dùng Timer.start() không truyền registry, sample có thể dựa vào clock hệ thống. Khi test dùng MockClock, trộn clock sẽ làm phép đo không còn được điều khiển đúng.

Timer báo count và total time; các API thời gian yêu cầu đơn vị rõ ràng. Xem [Micrometer: Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).

## 5. Mỗi test một registry và một clock

Tạo registry trong BeforeEach, đóng nó trong AfterEach:

```java
@BeforeEach
void setUp() {
    clock = new MockClock();
    registry = new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
}

@AfterEach
void tearDown() {
    registry.close();
}
```

Không dùng static registry cho toàn suite nếu muốn tổng count ban đầu độc lập.

Registry mới nhưng service cũ vẫn chưa đủ. Nếu service giữ Counter/Timer của registry cũ trong field, gán field registry ở test sang đối tượng mới không thay những meter service đã giữ. Cần tạo lại cả registry **và đối tượng được kiểm thử**.

MockClock cho phép tiến thời gian do test điều khiển, không yêu cầu ngủ thật. Các phương thức add(Duration) và clock của Micrometer được thể hiện tại [MockClock](https://raw.githubusercontent.com/micrometer-metrics/micrometer/1.15.x/micrometer-core/src/main/java/io/micrometer/core/instrument/MockClock.java).

## 6. Unit test counter và timer không dùng sleep

Tệp OrderProcessorMetricsTest.java:

```java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class OrderProcessorMetricsTest {

    private MockClock clock;
    private SimpleMeterRegistry registry;

    @BeforeEach
    void setUp() {
        clock = new MockClock();
        registry = new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
    }

    @AfterEach
    void tearDown() {
        registry.close();
    }

    @Test
    void recordsSuccessfulOrderAndItsDuration() {
        OrderProcessor processor = new OrderProcessor(
                registry,
                () -> clock.add(Duration.ofMillis(120)));

        processor.process();

        Counter accepted = registry.get("orders.accepted")
                .tag("channel", "web")
                .counter();
        Timer processing = registry.get("orders.processing")
                .tag("channel", "web")
                .timer();

        assertAll(
                () -> assertEquals(1.0, accepted.count(), 0.0),
                () -> assertEquals(1L, processing.count()),
                () -> assertEquals(
                        120.0,
                        processing.totalTime(TimeUnit.MILLISECONDS),
                        0.000001)
        );
    }

    @Test
    void recordsFailedAttemptWithoutAcceptingOrder() {
        IllegalStateException failure =
                new IllegalStateException("inventory unavailable");
        OrderProcessor processor = new OrderProcessor(
                registry,
                () -> {
                    clock.add(Duration.ofMillis(35));
                    throw failure;
                });

        IllegalStateException thrown = assertThrows(
                IllegalStateException.class,
                processor::process);

        Counter accepted = registry.get("orders.accepted")
                .tag("channel", "web")
                .counter();
        Timer processing = registry.get("orders.processing")
                .tag("channel", "web")
                .timer();

        assertAll(
                () -> assertSame(failure, thrown),
                () -> assertEquals(0.0, accepted.count(), 0.0),
                () -> assertEquals(1L, processing.count()),
                () -> assertEquals(
                        35.0,
                        processing.totalTime(TimeUnit.MILLISECONDS),
                        0.000001)
        );
    }

    @Test
    void recordsEachSuccessfulOrderOnce() {
        OrderProcessor processor = new OrderProcessor(
                registry,
                () -> clock.add(Duration.ofMillis(25)));

        processor.process();
        processor.process();
        processor.process();

        Counter accepted = registry.get("orders.accepted")
                .tag("channel", "web")
                .counter();
        Timer processing = registry.get("orders.processing")
                .tag("channel", "web")
                .timer();

        assertAll(
                () -> assertEquals(3.0, accepted.count(), 0.0),
                () -> assertEquals(3L, processing.count()),
                () -> assertEquals(
                        75.0,
                        processing.totalTime(TimeUnit.MILLISECONDS),
                        0.000001)
        );
    }
}
```

Bộ test này phát hiện những lỗi thực tế:

- Tăng counter trước khi dependency thành công.
- Bỏ finally nên không ghi thời gian thất bại.
- Ghi sample hai lần.
- Nuốt exception nghiệp vụ.
- Đổi sai tên hoặc tag.
- Dùng clock không thuộc registry đang test.

Nó không đo hiệu năng thực tế của reserveInventory. Tiến MockClock 120 ms chỉ mô phỏng một khoảng thời gian đã biết để kiểm tra instrumentation.

## 7. Truy vấn meter mà không vô tình tạo nó

Có khác biệt giữa đăng ký và tìm kiếm:

```java
registry.counter("orders.accepted", "channel", "web");
```

Lệnh trên có thể tạo meter nếu chưa có. Nếu dùng nó trong assertion, test có thể tự tạo counter thiếu rồi vẫn thấy một đối tượng không null.

Khi cần chứng minh instrumentation đã đăng ký:

```java
Counter counter = registry.get("orders.accepted")
        .tag("channel", "web")
        .counter();
```

Required search thất bại nếu không tìm được meter phù hợp. Khi absence là trạng thái mong đợi:

```java
Counter absent = registry.find("orders.unexpected").counter();
assertNull(absent);
```

Đoạn cuối cần static import assertNull từ JUnit.

Khi có nhiều bộ tag, đừng chỉ tìm theo tên rồi vô tình đọc một meter khác. Chỉ rõ các chiều quan trọng và, nếu cần, kiểm tra số meter phù hợp.

Không so sánh tổng số meter của một registry Spring lớn với một hằng số để kiểm tra riêng instrumentation nghiệp vụ: binder JVM, HTTP và các dependency khác có thể thêm meter hợp lệ. Lọc theo tên/tag hoặc dùng registry nhỏ như unit test.

## 8. Meter ID và đăng ký lặp

Meter được quản lý theo định danh. Đăng ký lại cùng tên và bộ tag thường trả meter đã có; nó không tạo một counter sạch bắt đầu từ 0.

Ví dụ khái niệm:

```java
Counter first = registry.counter("demo.events", "outcome", "ok");
first.increment(5);

Counter second = registry.counter("demo.events", "outcome", "ok");
```

Không kỳ vọng second.count() bằng 0. Tạo lại service với cùng registry không tự reset các meter.

Tên Micrometer nên được tra bằng tên gốc, chẳng hạn orders.processing. Tên xuất của Prometheus có thể được chuyển dấu, thêm đơn vị hoặc hậu tố; SimpleMeterRegistry không phải nơi kiểm tra toàn bộ quy tắc xuất đó. Xem [Micrometer: Naming Meters](https://docs.micrometer.io/micrometer/reference/concepts/naming.html).

Description không nên được dùng như một dimension để “làm mới” meter. Việc đăng ký cùng ID nhiều lần cũng không phải cơ chế thay toàn bộ cấu hình cũ.

## 9. Test gauge cần giữ đúng đối tượng trạng thái

Gauge đo giá trị hiện tại, không tích lũy mọi giá trị trung gian. Nó thường giữ weak reference tới đối tượng được quan sát; ứng dụng phải giữ strong reference phù hợp. Xem [Micrometer: Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html).

Ví dụ test độc lập:

```java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class QueueDepthMetricsTest {

    private SimpleMeterRegistry registry;
    private AtomicInteger depth;

    @BeforeEach
    void setUp() {
        registry = new SimpleMeterRegistry();
        depth = new AtomicInteger(0);
        Gauge.builder("orders.queue.depth", depth, AtomicInteger::get)
                .tag("queue", "incoming")
                .register(registry);
    }

    @AfterEach
    void tearDown() {
        registry.close();
    }

    @Test
    void readsCurrentQueueDepth() {
        Gauge gauge = registry.get("orders.queue.depth")
                .tag("queue", "incoming")
                .gauge();

        depth.set(7);
        assertEquals(7.0, gauge.value(), 0.0);

        depth.set(2);
        assertEquals(2.0, gauge.value(), 0.0);
    }
}
```

Depth là field của test nên đối tượng còn được giữ trong suốt phép đo. Không dùng System.gc rồi chờ một thời gian tùy ý để làm unit test “ổn định”.

Đừng đăng ký gauge với Integer bất biến rồi gán biến sang một Integer khác; gauge có thể vẫn quan sát đối tượng ban đầu. Cũng đừng đăng ký lại cùng ID và kỳ vọng nó chuyển sang theo dõi object mới.

## 10. clear, remove và close không phải cùng một việc

| Thao tác | Mục đích | Điều không nên giả định |
|---|---|---|
| remove(meter) | Loại một meter khỏi registry | Mọi field đang giữ meter cũ được thay thế |
| clear() | Loại các meter đang đăng ký | Nó tự tạo lại binder hoặc reset mọi object bên ngoài |
| close() | Kết thúc vòng đời registry | Registry trở thành một registry mới sạch để dùng tiếp |
| new registry | Tạo không gian meter mới | Service cũ tự chuyển sang registry mới |

Nếu clear() rồi tái sử dụng một service đang giữ counter cũ, service có thể tiếp tục tương tác với một tham chiếu không còn được tìm thấy trong registry. Vì vậy “clear trước mỗi test” không luôn tương đương “registry và service mới trước mỗi test”.

Chi tiết API removal, clear và close có thể đối chiếu tại [MeterRegistry](https://raw.githubusercontent.com/micrometer-metrics/micrometer/1.15.x/micrometer-core/src/main/java/io/micrometer/core/instrument/MeterRegistry.java).

Cách dễ kiểm soát cho unit test là tạo mới cả hai. Chỉ dùng clear/remove khi bài test thật sự kiểm tra vòng đời hoặc có thiết kế tái đăng ký rõ ràng.

Không dùng counter.increment(-oldValue) để reset. Counter không phải gauge và giảm counter phá ý nghĩa của metric.

## 11. Kiểm soát trạng thái ngoài registry

Một registry mới không reset:

- AtomicInteger được giữ static.
- Queue dùng chung.
- Đồng hồ giả dùng chung.
- Scheduled task còn chạy từ test trước.
- Counter/Timer trong singleton cũ.
- Metrics.globalRegistry.
- Một thread ghi metrics muộn sau khi test đã kết thúc.

Vòng đời đúng:

```text
Tạo clock mới
  → tạo registry mới
  → tạo state và đối tượng nghiệp vụ mới
  → thực hiện hành vi
  → chờ công việc cần đo thật sự hoàn tất
  → assertion
  → dừng worker/tác vụ do test tạo
  → đóng registry
```

Đóng registry không tự dừng mọi executor của ứng dụng. Test tạo tài nguyên nào phải quản lý tài nguyên đó.

Với async, không assert ngay sau khi submit rồi hy vọng worker đã chạy. Dùng completion signal, future hoặc cơ chế đồng bộ có timeout phù hợp. Đợi sự kiện hoàn tất khác với ngủ một khoảng thời gian cố định.

## 12. Tránh global static registry trong unit test thông thường

Mã gọi Metrics.counter(...) dùng global registry, không phải tự động dùng biến registry vừa tạo trong test.

Nếu đối tượng cần kiểm thử đã inject MeterRegistry, không gọi static Metrics trong một nhánh khác. Nếu không, test có thể chỉ thấy một phần instrumentation.

Đối với legacy code buộc dùng global:

1. Cân nhắc chuyển dần sang dependency injection.
2. Giới hạn test dùng state global.
3. Không chạy những test này song song khi chúng can thiệp cùng registry.
4. Chỉ tháo registry do chính test gắn thêm.
5. Không xóa toàn bộ global registry trong một suite có nhiều chủ sở hữu.

Ví dụ vòng đời của child registry:

```java
SimpleMeterRegistry owned = new SimpleMeterRegistry();
Metrics.addRegistry(owned);
try {
    // Gọi legacy code và kiểm tra trên owned.
}
finally {
    Metrics.removeRegistry(owned);
    owned.close();
}
```

Đoạn trên cần imports tương ứng và không phải giải pháp cô lập hoàn chỉnh cho mọi static meter. Meter definition hoặc static reference trong legacy code vẫn có thể tồn tại qua các test. Không dùng Metrics.globalRegistry.clear() như cleanup mặc định của cả suite.

Trong Spring Boot, management.metrics.use-global-registry=false kiểm soát việc Boot thêm auto-configured registries vào global composite. Nó không viết lại các lời gọi static của mã ứng dụng để chuyển chúng sang registry khác. Xem [Spring Boot: metrics registries](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html).

## 13. Khi test dùng Spring context được cache

Integration test có thể tái sử dụng cùng MeterRegistry qua nhiều method. Khi đó count lifetime không nhất thiết bắt đầu từ 0.

Nếu chỉ kiểm tra một lần tăng và có quyền sở hữu tập meter được kiểm soát:

```java
double before = counter.count();

performOneControlledOperation();

assertEquals(before + 1.0, counter.count(), 0.0);
```

Cách so delta hữu ích nhưng có giới hạn: nếu request khác hoặc background task cùng ghi vào đúng meter, expected vẫn có thể thiếu ổn định.

Chọn một trong các hướng:

- Cô lập nguồn ghi và trạng thái của fixture.
- Dùng registry riêng cho unit test instrumentation.
- Dùng context riêng khi mục tiêu cần vòng đời độc lập.
- Kiểm tra điều kiện tổng quát hơn chỉ khi nó thật sự là hợp đồng, không đổi sang >= để che nhiễu không hiểu được.

Không thêm một tag UUID ngẫu nhiên vào sản phẩm chỉ để test có counter sạch. Điều đó có thể làm schema metrics và cardinality bị thay đổi vì nhu cầu kiểm thử.

Cũng không clear registry Spring trước mọi method nếu các binder hoặc singleton đã giữ tham chiếu vào meter cũ.

## 14. Filter và common tag phải được cài trước khi đăng ký

SimpleMeterRegistry tạo trực tiếp không tự đọc application.yml của Spring Boot.

Nếu cần kiểm tra một MeterFilter hoặc registry customizer:

1. Tạo registry.
2. Cài filter/common tag.
3. Tạo service để đăng ký meter.
4. Ghi hành vi.
5. Kiểm tra meter hiệu lực.

Filter deny có thể trả về NOOP meter để mã ứng dụng vẫn gọi bình thường nhưng dữ liệu không được giữ. Vì vậy “method không ném exception” chưa chứng minh meter được chấp nhận.

Filter đổi tên hoặc tag cũng ảnh hưởng tìm kiếm và có thể làm các định danh va chạm. Chọn assertion theo hợp đồng sau filter. Xem [Micrometer: Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html).

Nếu mục tiêu là Boot bind thuộc tính distribution hoặc enable đúng, cần context test. Cài filter thủ công giống dự kiến chỉ kiểm tra filter đó, không kiểm tra binding YAML thật.

## 15. Thống kê cửa sổ và histogram có giới hạn riêng

Count và total time dễ kiểm tra trực tiếp. Max và percentile có thể phụ thuộc cửa sổ hết hạn, cấu hình buffer và implementation registry.

Khi test các giá trị đó:

- Chỉ định cấu hình có liên quan.
- Dùng clock được điều khiển.
- Kiểm tra trước/sau đúng mốc thời gian.
- Không mặc định max là lớn nhất từ lúc tiến trình bắt đầu.
- Không coi percentile là giá trị chính xác tuyệt đối trên mọi algorithm.
- Phân biệt cấu trúc trong bộ nhớ với định dạng xuất của backend.

SimpleMeterRegistry có thể giữ một số dữ liệu phân bố, nhưng không chứng minh chuỗi Prometheus _bucket hoặc payload OTLP cuối cùng. Với hợp đồng exporter, dùng registry/exporter thực tương ứng trong một test riêng.

Constructor hỗ trợ Clock và các implementation cumulative/step của SimpleMeterRegistry có thể đối chiếu tại [SimpleMeterRegistry](https://raw.githubusercontent.com/micrometer-metrics/micrometer/1.15.x/micrometer-core/src/main/java/io/micrometer/core/instrument/simple/SimpleMeterRegistry.java).

## 16. Những lỗi kiểm thử thường gặp

| Lỗi | Hậu quả |
|---|---|
| Registry static cho mọi test | Count rò từ test trước |
| Service static giữ meter cũ | Registry mới không nhận dữ liệu |
| Assertion gọi registry.counter để tìm | Tự tạo meter bị thiếu |
| Chỉ assert meter khác null | Không phát hiện ghi sai số lượt |
| Tìm theo tên mà bỏ tag | Có thể đọc sai meter |
| Dùng sleep để đo timer | Chậm và phụ thuộc lịch CPU |
| MockClock khác clock của sample | Duration không theo điều khiển |
| Gauge mất strong reference | NaN hoặc mất dữ liệu |
| Clear registry rồi giữ service cũ | Tham chiếu meter không còn phù hợp |
| Counter tăng âm để reset | Sai loại dữ liệu |
| Chỉ test thành công | Bỏ sót timer không dừng khi lỗi |
| Simple registry pass rồi kết luận exporter pass | Vượt phạm vi bằng chứng |
| Close registry nhưng worker còn chạy | Ghi muộn, rò tài nguyên giữa test |

Khi một test fail chỉ trong suite, điều tra vòng đời và nguồn ghi trước khi thêm sleep hoặc làm assertion lỏng hơn.

## 17. Chạy ví dụ và bài thực hành

Với dự án đã thêm các lớp ví dụ, Maven wrapper trên Windows:

```powershell
.\mvnw.cmd "-Dtest=OrderProcessorMetricsTest,QueueDepthMetricsTest" test
```

Đây là hướng dẫn chạy ví dụ, không phải tuyên bố mã đã được thực thi trong môi trường của bài học.

Thực hành:

1. Chạy các test với registry mới mỗi method.
2. Cố ý dùng static registry, quan sát sự phụ thuộc thứ tự hoặc tổng đếm.
3. Khôi phục vòng đời độc lập.
4. Chuyển accepted.increment lên trước dependency, xác định test phát hiện lỗi.
5. Bỏ finally của timer và quan sát case thất bại.
6. Đổi sai channel hoặc meter name, xem required search.
7. Đăng ký gauge đúng đối tượng mutable và cập nhật giá trị.
8. Thêm một filter deny trong test riêng để phân biệt NOOP và meter được lưu.
9. Liệt kê các phần cần test exporter hoặc Actuator endpoint riêng.

Cần giải thích được:

- Vì sao tạo service mới với registry cũ chưa có counter sạch?
- Vì sao registry.counter không phải lúc nào cũng là cách tìm kiếm an toàn trong assertion?
- Vì sao Timer.Sample phải dùng cùng clock?
- Vì sao gauge cần giữ đối tượng nguồn?
- Vì sao clear không tự thay các meter field của service?
- Vì sao đóng registry không tự kết thúc mọi task nền?
- Vì sao so delta vẫn có thể lỗi khi nhiều nguồn ghi cùng meter?
- Những gì SimpleMeterRegistry không thể chứng minh về Prometheus hoặc OTLP?

Kiểm thử meter hiệu quả cần kiểm soát nguồn ghi, clock, danh tính meter và vòng đời trạng thái. Registry nhỏ, độc lập giúp phát hiện lỗi instrumentation nhanh; các kiểm tra endpoint và exporter bổ sung bằng chứng cho đường metrics đi ra hệ thống vận hành.
