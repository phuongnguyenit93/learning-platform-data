# Tối ưu context, fixture và thời gian khởi động theo bằng chứng

## Mục tiêu học tập

Một dự án Spring Boot có 420 integration tests. Khi chạy từng class riêng, phần lớn hoàn thành trong vài giây; nhưng chạy toàn suite mất hơn 12 phút. Nhóm thêm `@DirtiesContext` sau mỗi class vì sợ test nhiễm state, tạo PostgreSQL Testcontainers riêng cho từng method, và seed lại cùng một tập dữ liệu lớn ở mọi test. Pipeline tăng lên 25 phút. Sau đó có người bỏ migrations thật, dùng H2 và chia sẻ một database global để “tăng tốc”; suite chạy nhanh nhưng không còn xác minh đúng môi trường production.

Bài **Tối ưu context, fixture và thời gian khởi động theo bằng chứng** thuộc chương **Chẩn đoán và bảo trì** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Mục tiêu không phải tối ưu bằng cách xóa các dependency cần kiểm, mà là xác định **thời gian đang mất ở đâu**, chia sẻ những resource có lifecycle an toàn, tạo fixture nhỏ và deterministic, rồi đo lại để chứng minh cải thiện.

Sau bài này, bạn có thể:

1. Tách thời gian build, fork JVM, container startup, Spring context refresh, migration, fixture setup, test body và teardown.
2. Hiểu Spring TestContext cache, context key và các nguyên nhân làm cache miss.
3. Chọn `@SpringBootTest`, test slices và context configuration nhỏ đúng boundary.
4. Quản lý quan hệ lifecycle giữa Spring ApplicationContext và PostgreSQL/Kafka Testcontainers.
5. Dùng `@DirtiesContext` đúng trường hợp, không biến nó thành cleanup mặc định.
6. Thiết kế fixture gọn, dễ đọc, committed khi cần và có cleanup chính xác.
7. Chọn builder/factory/SQL fixture phù hợp, tránh fixture framework quá phức tạp.
8. Phân biệt test transaction rollback với transaction thật của HTTP/async workers.
9. Cô lập mutable singleton, scheduler, clock, executor, database rows và broker topics.
10. Đo cold start/warm start, context cache hit/miss và startup phases.
11. Dùng Spring `ApplicationStartup`, JFR, logs và build reports để tìm bottleneck.
12. Tối ưu Gradle test forks, context reuse và container lifecycle mà vẫn giữ tính xác thực.
13. Xây CI baseline để phát hiện suite chậm dần, flaky và rò rỉ resource.
14. Đề xuất thay đổi dựa trên số liệu, xác minh bằng cùng một workload trước/sau.

## 1. Thời gian khởi động không phải một con số duy nhất

Khi một integration test chạy, “startup time” có thể gồm nhiều giai đoạn:

~~~mermaid
flowchart TD
    A["CI checkout + dependency resolution"] --> B["Gradle configuration and compilation"]
    B --> C["Fork test JVM"]
    C --> D["Start Testcontainers"]
    D --> E["Wait for dependency readiness"]
    E --> F["Create Spring ApplicationContext"]
    F --> G["Run migrations and initialize pools"]
    G --> H["Create fixture"]
    H --> I["Execute test"]
    I --> J["Await async work and cleanup"]
    J --> K["Generate reports and stop resources"]
~~~

| Phase | Chi phí điển hình | Câu hỏi chẩn đoán |
| --- | --- | --- |
| Dependency resolution | Download, metadata, transforms | Cache hit hay tải lại? |
| Gradle configuration/compile | Plugins, compilation, annotation processing | Task nào chiếm thời gian? |
| Test JVM fork | JVM startup, class loading | Có quá nhiều forks không? |
| Container startup | Image pull, create/start, readiness | Image cold hay service chưa ready? |
| Spring context refresh | Bean creation, scanning, proxies | Context nào nặng? |
| Migration/schema setup | Flyway/Liquibase, indexes, seed | Có migration/fixture lặp lại không? |
| Connection/client initialization | Hikari, HTTP clients, Kafka producers | Cold connection hay timeout? |
| Fixture setup | Insert graph, files, messages | Fixture có quá rộng không? |
| Test body | Business operation/assertions | Phần nghiệp vụ thật mất bao lâu? |
| Teardown | Drain workers, reset fixtures, close | Có worker/connection chưa kết thúc? |
| Reporting | XML, HTML, coverage, artifact compression | Report task có overhead lớn? |

**Không cộng mọi số đo theo cách máy móc:** container và Gradle tasks có thể chạy song song; context refresh có thể đồng thời khởi tạo clients; một connection được tạo lazy ở test đầu tiên. Cần đo timeline thật và phân biệt elapsed time của job với tổng CPU time của các processes.

### Cold start và warm start

- **Cold start:** JVM/context/container/image/cache chưa được khởi tạo hoặc chưa có cache phù hợp.
- **Warm start:** dependency artifacts, Docker images, JVM classes hoặc Spring contexts đã được reuse.
- **Steady-state test:** phần test body sau khi startup và fixture đã hoàn thành.

Đừng so một lần cold run với một lần warm run rồi kết luận tối ưu. Báo cáo nên ghi rõ run type, runner, JDK, Docker, image versions, fork count và cache state.

## 2. Đo baseline trước khi sửa

Chọn một workload đại diện và chạy nhiều lần trong điều kiện tương đương. Thu các số liệu tối thiểu:

| Metric | Định nghĩa | Mục đích |
| --- | --- | --- |
| Build duration | Checkout/configuration/compile/tasks | Tổng chi phí pipeline |
| Test JVM startup | Từ process start đến test engine ready | Chi phí fork/class loading |
| Container startup | Từ start call đến readiness | Docker/image/service cost |
| Context refresh duration | Spring context creation đến refresh complete | Context cost |
| Context cache hit/miss | Context reuse trong cùng JVM | Hiệu quả configuration reuse |
| Migration duration | Schema creation/update | DB initialization cost |
| Fixture duration | Seed/cleanup mỗi test hoặc class | Data setup cost |
| Test body duration | Test execution không gồm setup/teardown nếu đo được | Business/test cost |
| Teardown duration | Drain workers, cleanup, context/container close | Cleanup cost |
| Failure/flaky rate | Fail đầu tiên và retry outcomes | Đổi tốc độ lấy độ tin cậy? |

### Baseline cần có metadata

Ghi:

- Git revision và test suite selection.
- JDK/Gradle/Spring Boot/Testcontainers versions.
- Runner CPU/RAM, Docker version và image cache status.
- Parallel forks, Gradle workers và CI job concurrency.
- Số Spring contexts tạo mới, số cache hits/misses.
- Số containers start, image pull/start duration.
- Test count, skipped count, failure và retry count.
- Các environment variables ảnh hưởng profile/feature flags, nhưng **không ghi giá trị secrets**.

### Đo cùng một thứ trước và sau

Ví dụ, nếu mục tiêu là giảm Spring context refresh, hãy so context refresh duration và số context tạo mới. Nếu chỉ nhìn tổng pipeline time, một Docker image pull chậm có thể che mất cải thiện context thật.

**Không lấy một run duy nhất làm baseline.** Dùng nhiều runs và xem median/percentiles hoặc khoảng biến thiên; nếu CI runner shared, lưu đủ metadata để nhận ra environmental noise.

## 3. Spring TestContext cache hoạt động như thế nào?

Spring TestContext Framework có thể reuse `ApplicationContext` giữa các test classes nếu cấu hình tạo context tương đương. Context cache nằm trong JVM test process; khi test class tiếp theo yêu cầu cùng cache key và context vẫn còn hợp lệ, Spring có thể trả context đã tạo.

Một context key chịu ảnh hưởng bởi nhiều yếu tố cấu hình, thường gồm:

- `@ContextConfiguration` locations/classes và context loader.
- `@SpringBootTest` properties, web environment và application configuration.
- Active profiles.
- `@TestPropertySource` locations/properties.
- Context initializers và parent context.
- Context customizers, gồm các test-specific bean overrides/mocks và dynamic property customizers.
- Các thành phần cấu hình khác được TestContext framework đưa vào cache key.

**Hệ quả:** Hai class có cùng `@SpringBootTest` cơ bản nhưng khác profile/property/mock configuration có thể tạo hai contexts. Việc thay đổi một property chỉ để test riêng cũng có thể làm cache reuse giảm.

### Cache chỉ chia sẻ trong phạm vi process

- Hai classes chạy trong **cùng JVM test process** có thể reuse context nếu key tương thích.
- Hai Gradle forks khác nhau không chia sẻ static TestContext cache.
- Hai CI jobs hoặc shards khác nhau không chia sẻ cache in-memory.
- Khi context bị đánh dấu dirty/đóng hoặc evicted khỏi cache, lần dùng sau có thể phải tạo mới.
- Cache là một tối ưu runtime; không phải nơi lưu database fixtures hoặc business state.

### Bật cache statistics

Có thể tăng log level cho cache:

~~~properties
logging.level.org.springframework.test.context.cache=DEBUG
~~~

Log thường cho thấy cache hit/miss, số contexts và eviction statistics. Cấu hình log phù hợp với Spring TestContext version; đọc số liệu trong **cùng test JVM**. Nếu chạy nhiều forks, tổng số logs từ từng process cần được phân biệt.

Spring TestContext cache có giới hạn kích thước mặc định (thường 32 contexts ở các phiên bản hiện đại) và có thể cấu hình bằng `spring.test.context.cache.maxSize`. Chỉ tăng giới hạn khi evidence cho thấy eviction đang xảy ra và RAM còn đủ; cache quá lớn có thể giữ nhiều contexts/containers/connections lâu hơn.

## 4. Context cache miss: tìm nguyên nhân thay vì đoán

Những khác biệt nhỏ có thể tạo context key khác:

~~~java
@SpringBootTest
@ActiveProfiles("integration")
class OrderRepositoryIT { }

@SpringBootTest
@ActiveProfiles({"integration", "wiremock"})
class OrderApiIT { }
~~~

Hai classes này có profile khác nhau nên không nên kỳ vọng cùng cache entry.

Các nguyên nhân thường gặp:

| Nguyên nhân | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Mỗi class khai báo properties khác | Cache key phân mảnh | Chuẩn hóa shared test properties |
| Active profiles khác nhau | Nhiều contexts | Dùng profile riêng khi có khác biệt thực |
| Nhiều `@MockBean`/bean overrides | Context customizers khác | Giảm context-level overrides không cần thiết |
| Test config classes không thống nhất | Context keys khác | Dùng shared `@TestConfiguration` |
| `@DirtiesContext` thường xuyên | Context bị loại khỏi cache | Xác định state nào thực sự bẩn |
| `@DynamicPropertySource` khác method/config | Có thể tạo customizer/key khác | Tập trung cấu hình container properties |
| Context parent/initializer khác | Cache miss | Chuẩn hóa cấu hình |
| Fork JVM quá nhiều | Cache chỉ sống trong từng fork | Giảm forks khi context startup là bottleneck |

### Không gộp contexts bằng cách bỏ cấu hình cần thiết

Hai test dùng profile khác nhau vì một test cần scheduler bật và test kia cần scheduler tắt. Gộp chúng chỉ để tăng cache hit có thể làm scheduler chạy nền trong test không mong muốn. Hãy cân nhắc context riêng cho behavior khác nhau và giữ state isolation đúng.

### Cách điều tra

1. Bật log cache ở mức DEBUG.
2. Chạy một nhóm classes đại diện trong cùng process.
3. Đếm context creations/cache hits/misses.
4. So configuration annotations/properties giữa classes.
5. Xác định context nào có chi phí lớn và tại sao key khác.
6. Chỉ chuẩn hóa config nếu behavior và lifecycle thực sự giống nhau.
7. Chạy lại cùng selection và so số context, refresh time, memory.

## 5. Đừng dùng @DirtiesContext làm cleanup mặc định

`@DirtiesContext` đánh dấu Spring ApplicationContext bị thay đổi/không còn phù hợp để reuse; Spring sẽ đóng/loại context theo lifecycle tương ứng và tạo context mới khi cần.

Dùng nó khi:

- Test thay đổi singleton bean state không thể reset an toàn.
- Một bean/context đã bị đóng hoặc mutate theo cách không thể phục hồi.
- Test cố ý thay đổi cấu hình runtime của context.
- Một integration scenario kiểm lifecycle/shutdown và làm context không còn dùng được.

Không dùng chỉ vì:

- Test tạo vài rows trong PostgreSQL.
- Test thêm một WireMock stub có thể reset sau quiescence.
- Test đổi một property trong object test-owned.
- Test dùng một clock/fault gate có thể reset.
- Muốn chắc chắn “mọi test sạch” nhưng chưa chứng minh state leak.

### Chi phí của @DirtiesContext

Mỗi context bị loại có thể kéo theo bean destruction, connection pool shutdown, embedded server stop, container/client lifecycle, rồi một context khác phải refresh lại. Nếu context refresh 8–20 giây và class dùng `@DirtiesContext` ở cuối, suite có thể lặp lại chi phí lớn.

### Thay thế bằng cleanup theo owner

- Xóa đúng fixture rows theo unique IDs.
- Reset mock server sau khi request/worker đã hoàn tất.
- Release barrier và await worker quiescence.
- Reset mutable clock hoặc test probe.
- Dọn topic/bucket namespace riêng.
- Để Spring quản lý lifecycle của singleton beans và connection pools.
- Chỉ dirty context khi chính context không thể được phục hồi.

`@DirtiesContext` không rollback database ngoài transaction, không dừng worker bên ngoài process và không xóa message/object storage tự động.

## 6. Chọn test slice thay vì full @SpringBootTest khi boundary nhỏ

`@SpringBootTest` thường tạo ApplicationContext rộng, scan/load nhiều auto-configurations và beans. Nếu test chỉ cần kiểm MVC binding hoặc JPA repository, một slice có thể giảm startup và tăng failure localization.

| Annotation/pattern | Phạm vi | Dùng khi |
| --- | --- | --- |
| Plain JUnit | Không Spring | Pure logic/policy |
| `@WebMvcTest` | MVC slice | Controller, validation, converter, filters được import |
| `@JsonTest` | JSON mapping slice | Serialization/deserialization |
| `@DataJpaTest` | JPA/repository slice | Entity mapping, query, persistence |
| `@JdbcTest` | JDBC slice | SQL/JdbcTemplate |
| `@RestClientTest` | HTTP client slice | Client request/response mapping |
| `@SpringBootTest` | Application context rộng/full | Wiring nhiều tầng, real HTTP server, async integration |

### Ví dụ MVC slice

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerTest {
    @Autowired MockMvc mvc;

    @MockitoBean
    OrderApplicationService service;

    // Kiểm HTTP mapping/validation/error response.
}
~~~

`@MockitoBean` phụ thuộc Spring Framework version; các dự án cũ có thể dùng `@MockBean` từ Spring Boot test. Test slice không tự kiểm SQL hoặc Kafka; dependencies ngoài boundary thường được mock/configure theo slice.

### Ví dụ JPA slice với PostgreSQL

~~~java
@DataJpaTest
@Testcontainers
class OrderRepositoryIT {
    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired OrderRepository repository;

    // Kiểm query/mapping trên PostgreSQL thật.
}
~~~

`@DataJpaTest` thường có transaction test-managed và rollback sau method. Điều này phù hợp với query/repository synchronous, nhưng không phù hợp nếu test cần worker ở thread khác đọc fixture chưa commit. Khi cần migrations thật, kiểm tra cấu hình test để Flyway/Liquibase chạy đúng và không bị auto-config slice thay thế.

### Slice không phải shortcut để bỏ behavior quan trọng

Nếu lỗi nằm ở filter order, security chain, custom Jackson module hoặc bean wiring, phải import/cấu hình phần đó trong slice hoặc thêm một test `RANDOM_PORT`/`@SpringBootTest` nhỏ. Chọn slice theo **đúng contract**, không chỉ theo mong muốn giảm startup.

## 7. Chuẩn hóa test configuration để cache có ích

Có thể tạo một annotation composition cho nhóm tests có cùng baseline:

~~~java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@SpringBootTest
@ActiveProfiles("integration")
@TestPropertySource(properties = {
    "app.jobs.scheduler.enabled=false",
    "spring.task.scheduling.enabled=false"
})
public @interface IntegrationTestContext {
}
~~~

Đây là ví dụ; các import, profile và property phải phù hợp ứng dụng. Không nên đưa vào annotation chung những cấu hình chỉ một số test cần.

### Tổ chức cấu hình

- Một shared integration profile cho các bean/config dùng chung.
- Các test properties ổn định; tránh mỗi class tự khai báo một giá trị ngẫu nhiên.
- Dùng `@TestConfiguration` cho beans test-specific được chia sẻ hợp lý.
- Tách context riêng cho scheduler/async/real HTTP khi lifecycle khác.
- Tránh tạo mock bean khác nhau ở từng class nếu test không cần mock boundary đó.
- Không nhét mọi Testcontainers service vào context mặc định nếu phần lớn tests chỉ cần PostgreSQL.

### Properties động và cache

`@DynamicPropertySource` thường đăng ký values từ containers/ports. Nếu container instance khác nhau theo class, context có thể phải tách; nếu dùng một container owner chung, đảm bảo lifecycle tương thích với context cache. Đừng ép reuse context khi dynamic endpoint đã đổi hoặc service đã stop.

## 8. Đo startup Spring thay vì chỉ đo tổng test

Spring có abstraction `ApplicationStartup` để ghi nhận startup steps của ApplicationContext. Với Spring Boot, có thể cấu hình `BufferingApplicationStartup` để lưu startup timeline.

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;

@SpringBootApplication
public class Application {
    public static void main(String[] args) {
        SpringApplication app =
            new SpringApplication(Application.class);

        app.setApplicationStartup(
            new BufferingApplicationStartup(2048));

        app.run(args);
    }
}
~~~

Ví dụ trên gắn startup recorder vào **application entry point**. Với test tạo context trực tiếp, cấu hình `SpringApplication`/context customizer phù hợp thay vì giả định `main()` luôn được gọi. Buffer có giới hạn; số step vượt capacity có thể không được giữ đầy đủ.

### Startup endpoint

Spring Boot Actuator có endpoint `startup` để xem buffered startup steps khi endpoint được enable/expose và `ApplicationStartup` phù hợp được cấu hình. Chỉ expose endpoint này trong test/diagnostic profile có kiểm soát; không bật endpoint nhạy cảm công khai ở production nếu không có security policy.

### Đọc timeline

Tìm các bước tốn thời gian như:

- Component scanning/bean creation.
- Auto-configuration condition evaluation.
- Hibernate/JPA metadata/entity manager initialization.
- Flyway/Liquibase migration.
- Kafka producer/consumer factories.
- HTTP client/TLS/connection initialization.
- Embedded web server startup.
- Custom bean initialization có network/file I/O đồng bộ.

Startup step dài là **đầu mối**, chưa chắc là root cause; đo lại với logs/JFR và xác định code/bean thực hiện việc đó.


## 9. Dùng JFR để tìm chi phí JVM và bean initialization

Java Flight Recorder (JFR) ghi lại events của JVM như class loading, allocation, GC, thread scheduling, locks và runtime events khác. Nó hữu ích khi context startup chậm nhưng log Spring chỉ cho biết bean nào được tạo, không cho biết JVM đang tốn thời gian ở đâu.

Có thể bật recording cho test JVM bằng JVM argument:

~~~text
-XX:StartFlightRecording=filename=build/diagnostics/test-startup.jfr,settings=profile,dumponexit=true
~~~

Với Gradle, có thể cấu hình tạm thời cho integration test task:

~~~kotlin
tasks.named<Test>("integrationTest") {
    jvmArgs(
        "-XX:StartFlightRecording=" +
        "filename=build/diagnostics/integration-test.jfr," +
        "settings=profile,dumponexit=true"
    )
}
~~~

Đây là ví dụ cho một test JVM. Nếu task chạy nhiều forks, mỗi process có thể ghi file riêng hoặc ghi đè cùng file; tạo đường dẫn duy nhất theo worker/process và dọn sau khi phân tích. Không bật recording nặng trên mọi PR nếu chưa đo overhead.

| Event/nhóm | Dấu hiệu | Hướng điều tra |
| --- | --- | --- |
| Class loading | Nhiều classes load lúc context refresh | Giảm auto-config/component scan không cần thiết |
| Allocation | Object allocation lớn khi seed fixture | Thu nhỏ fixture, tránh tạo graph lặp |
| GC pause | Pause xuất hiện trong startup/test | Kiểm heap/retained objects và test parallelism |
| Thread park/block | Thread chờ lock/network/queue | Kiểm bean init và external I/O |
| Socket I/O | Startup gọi network | Tránh gọi dependency ngoài trong bean constructor |
| File I/O | Đọc nhiều resources/config | Kiểm schema/fixture/resource scanning |
| Monitor/lock | Thread contention | Kiểm static singleton/initialization locks |

JFR là **bằng chứng runtime**, không tự chỉ ra “bean X sai”. Kết hợp với Spring startup steps, thread dumps và logs để tìm code path.

### Tránh network I/O trong constructor bean

Một bean gọi remote HTTP health endpoint ngay trong constructor có thể làm mọi context startup phụ thuộc network và timeout. Ưu tiên lazy/explicit initialization hoặc health check ở lifecycle phù hợp, với timeout hữu hạn và fallback theo contract. Trong integration test, dùng WireMock/local dependency nếu behavior đó là đối tượng cần kiểm.

## 10. Testcontainers lifecycle phải khớp Spring context lifecycle

Một lỗi thường gặp:

1. Test class A dùng static `@Container` PostgreSQL.
2. Spring ApplicationContext được tạo và datasource trỏ vào container A.
3. Testcontainers JUnit extension dừng container sau class A.
4. Spring TestContext cache vẫn giữ ApplicationContext.
5. Test class B có context key giống A và Spring reuse context cũ, nhưng datasource trỏ tới container đã dừng.

Kết quả là class B fail với connection refused dù test method đúng.

~~~java
@Testcontainers
class OrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
~~~

Static container field thường được quản lý theo class lifecycle; instance field thường theo method lifecycle. Nhưng **Spring context cache có lifecycle riêng**. Không mặc định rằng container dừng đúng lúc Spring context bị evict.

Các lựa chọn an toàn:

- Container và context cùng scope class, không reuse context sau khi container dừng.
- Dùng một container suite-scoped có owner rõ ràng, sống lâu hơn mọi contexts sử dụng nó.
- Để Spring context quản lý container bean khi Spring Boot/Testcontainers integration hỗ trợ.
- Dùng `@DirtiesContext` có chủ đích nếu class kết thúc container mà context cached cần bị loại.
- Không tự gọi `stop()` trên container shared trong `@AfterEach`.

**Không tối ưu bằng cách stop sớm:** một container sống lâu hơn có thể tiết kiệm startup, nhưng phải kiểm soát dữ liệu/schema/namespace giữa tests. Reuse process/container không đồng nghĩa reuse fixture.

## 11. Spring-managed Testcontainers: đồng bộ owner với context

Spring Boot hỗ trợ service connection với Testcontainers. Ở các phiên bản hỗ trợ, có thể khai báo container như bean trong test configuration để container lifecycle gắn với ApplicationContext:

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class DatabaseContainerConfiguration {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>(
            "postgres:16-alpine");
    }
}
~~~

Test class import config:

~~~java
@SpringBootTest
@Import(DatabaseContainerConfiguration.class)
class OrderWorkflowIT {
    // Inject repositories/services.
}
~~~

Khi container bean thuộc context, Spring quản lý lifecycle bean cùng context. Cách này giúp context không bị reuse sau khi container đã bị JUnit class extension dừng ngoài lifecycle của Spring. Xác minh version Spring Boot/Testcontainers đang dùng và đúng package/API; không trộn nhiều owner cho cùng container.

Ưu điểm và giới hạn:

- Lifecycle gắn với context, thuận tiện khi context cache reuse.
- Connection details có thể được cung cấp qua `@ServiceConnection`.
- Context shutdown có thể đóng container cùng bean lifecycle.
- Mỗi context khác key có thể tạo container khác, làm tăng số containers.
- Nếu context cache eviction xảy ra, container tương ứng cũng có thể stop.
- Cần kiểm tài nguyên runner khi nhiều contexts tạo container riêng.

Không phải mọi suite cần một container cho từng context. Chọn scope theo data isolation và startup evidence.

## 12. @ServiceConnection hay @DynamicPropertySource?

Hai cách đều có thể cung cấp connection details, nhưng phù hợp các tình huống khác nhau.

### @ServiceConnection

Dùng khi Spring Boot có `ConnectionDetailsFactory` hỗ trợ loại container/service tương ứng. Ví dụ PostgreSQL:

~~~java
@Container
@ServiceConnection
static final PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");
~~~

Ưu điểm là ít boilerplate, Spring Boot hiểu service type và cung cấp connection details cho auto-configuration.

### @DynamicPropertySource

Dùng khi cần đăng ký properties tùy chỉnh hoặc version/framework chưa hỗ trợ service connection:

~~~java
@Testcontainers
@SpringBootTest
class OrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add(
            "spring.datasource.username",
            postgres::getUsername);
        registry.add(
            "spring.datasource.password",
            postgres::getPassword);
    }
}
~~~

### Chọn theo khả năng đọc và lifecycle

- Dùng `@ServiceConnection` khi loại service được hỗ trợ và convention rõ.
- Dùng `@DynamicPropertySource` cho custom property mapping, nhiều endpoints hoặc config đặc thù.
- Giữ method/properties nhất quán để context cache reuse khi đúng cùng container.
- Không đăng ký endpoint của container đã stop vào cached context.
- Không hardcode mapped port; Testcontainers cấp port động.

## 13. Migration và schema startup: đo riêng, không bỏ migrations thật

Migration có thể là phần lớn chi phí khởi động DB test. Nhưng nếu test dùng PostgreSQL production và schema được quản lý bằng Flyway/Liquibase, bỏ migrations trong integration tests sẽ làm giảm giá trị xác minh.

| Test | Schema setup | Mục tiêu |
| --- | --- | --- |
| Repository mapping test | Schema đúng version, migrations thật hoặc schema fixture tương đương có kiểm soát | Query/entity mapping |
| Migration integration test | Chạy chuỗi migrations từ trạng thái hỗ trợ | Upgrade path, constraints, indexes |
| Fresh database smoke | Database trống + migrations từ đầu | Deployment bootstrap |
| Data migration test | Snapshot dữ liệu cũ + migration | Giữ dữ liệu và compatibility |
| Performance migration test | Dataset đại diện, environment đo | Startup/deployment duration |

### Không thay migration bằng schema tạo tay mà không có kiểm chứng

Một file schema.sql đơn giản có thể không chứa index, constraints, triggers, extension hoặc default values giống production. Nếu dùng schema snapshot để tăng tốc một số tests, vẫn phải có một **migration verification suite** chạy migrations thật và so schema contract theo policy.

### Đo Flyway/Liquibase

- Ghi thời lượng migrate theo database/container.
- Phân biệt cold database với database đã có schema.
- Xem migration nào tạo index lớn hoặc backfill data.
- Tránh seed một dataset khổng lồ trong mỗi test method.
- Dùng schema/database riêng khi cần isolation mạnh.
- Không tắt validation/checksum chỉ để suite pass nhanh.

Nếu migrations chạy một lần khi container/context khởi tạo, việc tạo container mới cho từng method có thể khiến migration lặp hàng trăm lần. Đo số lần migration và lifecycle trước khi chọn scope container.


## 14. Fixture tốt: nhỏ, deterministic và biểu đạt ý định

Fixture là dữ liệu/objects cần để tạo trạng thái ban đầu cho một test. Fixture tốt:

- Chỉ chứa dữ liệu cần cho behavior đang kiểm.
- Có IDs và timestamps deterministic hoặc được tạo riêng theo test.
- Thể hiện ý nghĩa qua tên biến/helper.
- Không phụ thuộc thứ tự test.
- Không chứa state global hoặc giá trị ngẫu nhiên khó tái hiện.
- Có thể commit khi worker/HTTP server khác cần đọc.
- Có cleanup đúng owner sau khi mọi async work kết thúc.

### Fixture quá lớn làm test chậm và khó hiểu

~~~java
// Khó hiểu: helper tạo 5 customers, 20 orders,
// 50 line items và 8 payment methods cho mọi test.
var scenario = hugeDefaultScenario();
~~~

~~~java
// Rõ hơn: chỉ tạo dữ liệu mà behavior cần.
var customer = customerFixture.activeCustomer();
var order = orderFixture.awaitingPayment(customer.id());
~~~

Factory có thể tạo defaults hợp lệ, nhưng mỗi test nên override các thuộc tính **liên quan tới assertion**. Đừng tạo dữ liệu “cho chắc” mà test không sử dụng.

### Fixture phải phù hợp với database constraints thật

Nếu production có foreign keys, unique indexes, check constraints hoặc enum constraints, fixture nên đi qua cùng schema/migrations. Dữ liệu test không hợp lệ có thể khiến một test pass trong H2 nhưng fail trên PostgreSQL.

## 15. Builder, factory và Object Mother: chọn mức trừu tượng vừa đủ

Ba pattern thường gặp:

| Pattern | Phù hợp | Rủi ro |
| --- | --- | --- |
| Test Data Builder | Object có nhiều field, test chỉ set vài field | Builder dài và lặp logic domain |
| Factory | Tạo entity/aggregate hợp lệ từ tham số rõ | Hidden defaults có thể che state |
| Object Mother | Một số named scenarios tái dùng rộng | Quá nhiều “magic scenario” khó tùy chỉnh |
| SQL fixture script | Seed relational graph phức tạp | Raw SQL khó refactor nếu không quản lý tốt |
| Fixture repository | Test cần tạo committed DB data | Có thể biến thành mini-framework |

### Builder ví dụ

~~~java
final class OrderBuilder {
    private UUID id = UUID.randomUUID();
    private String status = "PENDING";
    private String currency = "VND";
    private BigDecimal total = new BigDecimal("100000");

    static OrderBuilder anOrder() {
        return new OrderBuilder();
    }

    OrderBuilder withId(UUID id) {
        this.id = id;
        return this;
    }

    OrderBuilder withStatus(String status) {
        this.status = status;
        return this;
    }

    OrderBuilder withTotal(BigDecimal total) {
        this.total = total;
        return this;
    }

    Order build() {
        return new Order(id, status, currency, total);
    }
}
~~~

Dùng:

~~~java
Order order = OrderBuilder.anOrder()
    .withId(operationId)
    .withStatus("PENDING")
    .withTotal(new BigDecimal("250000"))
    .build();
~~~

Ví dụ minh họa; entity constructor/field types phụ thuộc domain. Builder nên có defaults hợp lệ và named methods theo business semantics, không tạo một setter cho mọi cột chỉ để thay constructor.

### Không để factory che mất điều kiện test

Nếu test kiểm `creditLimit` vượt ngưỡng, hãy set giá trị đó ngay trong test thay vì để một Object Mother ngầm tạo giá trị đó. Fixture helper giảm boilerplate nhưng không được giấu premise quan trọng của assertion.

## 16. SQL fixture và @Sql

Với relational graph, SQL fixture có thể dễ đọc hơn nhiều dòng repository save:

~~~sql
INSERT INTO customers (
    id, status, created_at
) VALUES (
    '00000000-0000-0000-0000-000000000101',
    'ACTIVE',
    TIMESTAMPTZ '2026-01-01 00:00:00+00'
);

INSERT INTO orders (
    id, customer_id, status, total_amount, created_at
) VALUES (
    '00000000-0000-0000-0000-000000000201',
    '00000000-0000-0000-0000-000000000101',
    'PENDING',
    250000,
    TIMESTAMPTZ '2026-01-01 00:00:00+00'
);
~~~

Spring TestContext hỗ trợ `@Sql` để chạy scripts trước/sau test:

~~~java
@SpringBootTest
@Sql(
    scripts = "/fixtures/order-pending.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD)
class OrderWorkflowIT {
    // Assertions for the seeded order.
}
~~~

Đường dẫn script phải tồn tại trong test resources. `@Sql` execution có transaction semantics phụ thuộc test transaction manager/config; kiểm rõ fixture có được commit để worker thread khác nhìn thấy hay không.

### Khi dùng SQL fixture

- Giữ script nhỏ theo scenario hoặc feature.
- Dùng deterministic timestamps nếu test kiểm time.
- Dùng IDs riêng; không reuse ID global giữa parallel classes.
- Insert theo foreign-key order; cleanup theo reverse dependency order.
- Không hardcode sequence values nếu ứng dụng phụ thuộc generated identity mà không reset đúng.
- Dùng migrations thật trước fixture.
- Tránh một `data.sql` khổng lồ được nạp cho mọi test context.

## 17. Transactional fixture và committed setup

`@DataJpaTest`/Spring test-managed transaction thường rollback sau test. Điều đó tiện cho repository test đồng bộ, nhưng không mô phỏng commit boundary nếu application worker chạy trên thread/connection khác.

### Trường hợp fixture rollback phù hợp

- Test gọi repository trực tiếp trên cùng transaction/thread.
- Không có background worker/consumer cần đọc fixture.
- Test tập trung vào query/validation và không cần kiểm commit thật.
- Transaction test không che behavior của transaction manager đang kiểm.

### Trường hợp cần committed fixture

- Test gọi API qua `RANDOM_PORT`.
- `@Async` worker, scheduler hoặc Kafka listener đọc dữ liệu.
- Kiểm outbox publish sau commit.
- Kiểm lock/visibility giữa hai transactions.
- Kiểm rollback và retry toàn transaction.
- Kiểm pool/connection release sau request.

### Ví dụ seed committed row bằng JdbcTemplate

~~~java
UUID jobId = UUID.randomUUID();

jdbcTemplate.update(
    """
    INSERT INTO jobs(job_id, status, next_run_at)
    VALUES (?, 'READY', ?)
    """,
    jobId,
    Timestamp.from(clock.instant())
);

// Nếu không có outer test-managed transaction,
// lệnh JDBC kết thúc transaction theo datasource config.
// Worker có thể query row từ transaction riêng.
~~~

Đừng giả định `JdbcTemplate.update` luôn commit độc lập nếu method đang tham gia một transaction Spring hiện tại. Nếu test có `@Transactional`, lệnh có thể tham gia transaction đó. Hãy seed ngoài outer transaction, dùng transaction template/fixture helper riêng, hoặc cấu hình `@Sql`/transaction mode phù hợp.

### @Sql transaction mode

`@SqlConfig(transactionMode = SqlConfig.TransactionMode.ISOLATED)` có thể dùng để chạy SQL script trong transaction riêng khi test transaction manager hỗ trợ. Điều này giúp fixture commit độc lập trong một số test setups. Xác minh chính xác transaction manager và lifecycle của framework version; không dùng annotation như lời đảm bảo rằng mọi worker đã thấy dữ liệu nếu outer transaction/connection vẫn giữ lock.

## 18. Cleanup fixture: xóa đúng phạm vi sau quiescence

Cleanup không nên là một `TRUNCATE` toàn database được gọi sau mỗi method khi tests có thể chạy song song.

Quy tắc:

1. Gán mỗi test một unique `testRunId`/`operationId`.
2. Mọi rows liên quan có thể truy vấn/xóa theo fixture ID hoặc namespace.
3. Chờ worker/future/consumer attempts hoàn tất trước khi xóa.
4. Dọn theo foreign key dependency order hoặc cascade đã được thiết kế.
5. Xóa external objects/messages theo exact key/ID.
6. Đóng resource test-owned; không đóng Spring singleton pool.
7. Nếu cleanup thất bại, fail test và lưu diagnostics; không nuốt exception.
8. Đảm bảo cleanup idempotent để retry/teardown chạy lại không phá dữ liệu khác.

### Fixture scope

| Scope | Ví dụ | Cleanup |
| --- | --- | --- |
| Method | Một order/job riêng | Sau method, sau quiescence |
| Class | Topic/bucket riêng cho class | Sau class, sau consumer drain |
| Suite | Shared PostgreSQL container/schema | Suite owner dọn schema hoặc database |
| CI job | Container network/test namespace | Job teardown |
| Process | Spring context cache | Spring context lifecycle |

`TRUNCATE ... CASCADE` có thể hợp lý trong database riêng cho một test class/suite chạy tuần tự, nhưng nguy hiểm trong shared DB/parallel tests. Không xóa data global chỉ vì test hiện tại cần sạch.


## 19. Mutable singleton beans là nguồn nhiễm test phổ biến

Spring ApplicationContext thường chứa singleton beans được nhiều test methods/classes dùng chung khi context được cache. Điều đó tiết kiệm startup nhưng biến mutable state thành nguồn contamination.

Ví dụ:

~~~java
@Component
class TestAwareCounter {
    private int count;

    void increment() {
        count++;
    }

    int value() {
        return count;
    }
}
~~~

Nếu bean này là production singleton, nó cần thread-safety theo yêu cầu ứng dụng. Nếu chỉ được tạo trong test để đếm calls, reset state theo fixture/test scope. Không để giá trị từ test A ảnh hưởng assertion của test B.

State thường bị quên gồm mutable Clock đã advance, stub WireMock, static test probe, singleton fake cache, scheduler còn tick, executor còn tasks, metrics registry, Kafka offsets, ThreadLocal tenant/security context và environment/property mutation toàn JVM.

### Cách xử lý

1. Ưu tiên object test-owned thay vì mutable singleton.
2. Nếu bean phải singleton, cung cấp reset method rõ và gọi trong lifecycle an toàn.
3. Chờ background tasks quiescent trước khi reset.
4. Không reset global collector khi test khác còn chạy.
5. Dùng namespace theo test ID cho records/metrics.
6. Khi state không thể reset an toàn, tách context hoặc serialize test; chỉ dùng `@DirtiesContext` khi thực sự cần.

Reset một bean khi worker đang sử dụng có thể gây race khó tái hiện. Teardown phải chặn work mới, await work đang chạy, rồi reset state.

## 20. Chạy song song: context reuse không đồng nghĩa test isolation

Parallel execution có thể làm suite nhanh hơn, nhưng tests có thể cùng sử dụng ApplicationContext/singleton beans, Hikari pool, PostgreSQL schema, Kafka topic/consumer group, WireMock server hoặc static container và mutable probes.

### Phân biệt các mức song song

| Mức | Ví dụ | Rủi ro |
| --- | --- | --- |
| Methods trong một class | JUnit parallel method execution | Cùng test instance/resource |
| Classes trong một JVM | JUnit parallel classes | Shared Spring context/cache |
| JVM forks trong một Gradle task | `maxParallelForks` | Context cache riêng từng fork, Docker contention |
| CI jobs/shards | Nhiều runners | Shared external services/namespace |
| Nhiều repositories/modules | Monorepo pipeline | Docker/DB/registry capacity |

### Chỉ bật parallel khi isolation có bằng chứng

Một test có unique orderId vẫn có thể đụng vào singleton Clock hoặc reset WireMock server dùng chung. Unique database IDs giải quyết một loại collision, không giải quyết mọi shared state.

Dùng JUnit resource locks cho resource global nếu cần serialize:

~~~java
@ResourceLock(
    value = "shared-wiremock",
    mode = ResourceAccessMode.READ_WRITE)
class SharedWireMockIntegrationIT {
    // Mutates one shared server and its request journal.
}
~~~

`@ResourceLock` là cơ chế phối hợp của JUnit Jupiter; mọi tests truy cập resource đó phải tuân theo cùng tên lock. Một test không khai báo lock vẫn có thể làm race. Nếu có thể, tạo server/container riêng hoặc namespace per test để giảm serialization.

### Đo parallelism

Chạy cùng một test selection với 1, 2 và 4 workers; ghi wall-clock duration, CPU saturation, peak memory/GC, số contexts/containers, DB active/waiting connections, failure/flaky rate, Docker image pulls/restarts và resource pressure.

Nếu 4 workers làm suite chậm hơn 2 workers hoặc tăng flaky rate, concurrency cao hơn không phải tối ưu.

## 21. Fixture setup phải tránh N+1 writes và repeated graph creation

Fixture có thể chiếm nhiều thời gian hơn test body khi mỗi test tạo cùng một relational graph lớn qua hàng chục repository calls.

### Đo trước khi thay cách seed

- Đếm SQL statements và thời gian setup.
- Phân biệt thời gian ORM flush với database execution.
- Xem mỗi test có thật sự cần toàn bộ graph không.
- Kiểm transaction/batch behavior; không suy rằng một `saveAll` luôn tạo một SQL statement.
- Xác định fixture có bị tạo lặp lại trong `@BeforeEach` dù test không dùng hay không.

### Các cách giảm chi phí

- Tạo fixture tối thiểu theo scenario.
- Dùng batch inserts hoặc SQL script khi thích hợp.
- Reuse immutable reference data trong schema riêng nếu isolation rõ.
- Seed class-level data một lần khi tất cả methods chỉ đọc và không mutate.
- Dùng per-test rows cho dữ liệu bị thay đổi.
- Tách expensive reference dataset khỏi transactional entities.
- Không dùng shared mutable row để tiết kiệm insert.

Một bảng reference như country/currency codes có thể được nạp một lần vào database test-owned và dùng read-only. Tuy nhiên, test phải không update/delete các rows đó. Nếu có test kiểm migration/reference-data loading, giữ suite riêng khởi tạo database trống và kiểm nội dung thật.

## 22. First request có thể chậm dù context đã refresh xong

Spring context refresh không phải lúc nào cũng khởi tạo mọi dependency. Một số components kết nối lazy hoặc chỉ hoạt động khi request đầu tiên đến:

- Hikari pool mở physical connections khi cần.
- HTTP client DNS/TLS/connection pool cold.
- Hibernate query plan/metadata/cache warm-up.
- Jackson serializers/deserializers được tạo lazy.
- Kafka producer khởi tạo network connection ở lần send đầu.
- Class loading/JIT còn tiếp diễn sau context refresh.

Vì vậy đo riêng container readiness, Spring context refresh, first request/first repository query và warm request/steady-state behavior.

Không gọi first request là “context startup” nếu refresh đã hoàn tất. Một bài test latency cold-start cần chủ động kiểm cold path; functional tests thường chỉ cần xác minh outcome và không assert millisecond duration.

### Warm-up có thể che lỗi

Warm-up request có thể làm connection pool, caches, serializer sẵn sàng trước assertion. Nếu mục tiêu là kiểm first-request behavior hoặc cold-start SLO, warm-up sẽ làm test không còn kiểm đúng scenario. Chỉ warm-up trong benchmark khi contract đo steady state; ghi rõ đã warm-up gì.


## 23. Lazy initialization: giảm startup nhưng đổi thời điểm failure

`spring.main.lazy-initialization=true` có thể trì hoãn tạo nhiều beans cho đến khi chúng được dùng. Điều này đôi khi giảm context refresh, nhưng có trade-off:

- Bean configuration error chỉ xuất hiện khi request đầu tiên dùng bean.
- Một test không chạm bean sẽ không xác minh wiring của nó.
- Startup readiness có thể báo healthy trong khi dependency chưa thực sự sẵn sàng.
- First request có thể chậm hơn vì phải tạo bean/client.
- Bean có side effects khởi tạo có thể chạy ở thread/request đầu tiên thay vì startup.

### Khi nào cân nhắc?

- Ứng dụng lớn có nhiều beans hiếm khi dùng trong test slice.
- Startup profile được đo là bottleneck và lazy semantics phù hợp deployment.
- Có smoke tests khởi tạo/đụng đến critical beans để bắt wiring errors.
- Health/readiness contract không tuyên bố sẵn sàng trước khi critical dependencies ready.

Không bật lazy initialization toàn cục chỉ để giảm thời gian `@SpringBootTest` nếu nó làm tests bỏ qua wiring/initialization failures mà production sẽ gặp.

## 24. Giảm số context mà không làm sai scope

Một suite có thể tạo nhiều contexts vì mỗi class dùng annotation/property riêng. Trước khi gộp:

1. Nhóm classes theo cùng application configuration.
2. So profiles, properties, imports, mocks, dynamic property sources.
3. Xác định context nào có scheduler, embedded server hoặc external client lifecycle khác.
4. Chuẩn hóa config chung khi behavior tương đương.
5. Giữ context riêng cho test có lifecycle/behavior thật sự khác.
6. Đo cache hit/miss và refresh time sau thay đổi.

### Shared test configuration

Một `@TestConfiguration` chung có thể gom beans dùng chung như test clock factory, fixture helpers, mock server configuration. Tránh import một config khổng lồ vào mọi context nếu chỉ một nhóm tests cần nó.

### Context cache size không phải thuốc chữa mọi cache miss

Tăng `spring.test.context.cache.maxSize` chỉ giúp khi nhiều context hợp lệ cần giữ đồng thời và bị LRU eviction. Nó không giúp nếu mỗi class có cache key khác hoặc mỗi Gradle fork có cache riêng. Tăng cache size cũng tăng memory và giữ pools/containers lâu hơn.

## 25. Gradle forks và context cache: tìm điểm cân bằng

`maxParallelForks` tạo nhiều test worker JVM. Mỗi JVM có Spring TestContext cache riêng, nên tăng forks có thể tạo lại cùng ApplicationContext nhiều lần.

Ví dụ:

- 1 fork: một context dùng lại cho 80 classes tương thích.
- 4 forks: mỗi process có thể phải tạo context tương tự một lần, hoặc nhiều lần nếu test distribution không đều.
- 8 forks: có thể giảm queue time nhưng tăng Docker/DB/heap pressure và context startup duplication.

### Cấu hình cần quan sát

~~~kotlin
tasks.named<Test>("integrationTest") {
    maxParallelForks = 1
    forkEvery = 0
}
~~~

Đây là baseline minh họa; `forkEvery = 0` giữ worker process lâu dài theo default semantics của Gradle. Không cố định 1 fork cho mọi project. Thử 1–2 forks trước, đo tổng thời gian, memory và flaky rate rồi quyết định.

### ForkEvery

Một giá trị `forkEvery` nhỏ làm Gradle restart JVM sau một số lượng test classes nhất định. Nó có thể giảm memory leak của test code không kiểm soát được, nhưng phá context cache và làm startup lặp. Dùng như biện pháp cô lập tạm thời khi đã chứng minh process state leak; giải quyết leak gốc khi có thể.

### Không nhầm Gradle parallel tasks với test worker forks

`org.gradle.parallel` cho phép Gradle chạy các project tasks song song; `maxParallelForks` điều khiển test worker processes của một Test task. Hai cấu hình cộng dồn tải lên runner. Đặt concurrency budget ở cấp workflow để tránh mỗi module tự tăng workers vượt năng lực Docker/DB.

## 26. Tối ưu theo thứ tự chi phí lớn nhất có bằng chứng

Một trình tự hợp lý:

1. **Đo phase:** build, fork, container, context, migrations, fixtures, body, teardown.
2. **Giảm context cache misses:** chuẩn hóa cấu hình tương đương, kiểm profiles/properties/mocks.
3. **Chọn slice đúng:** thay full context bằng MVC/JPA/JSON slice khi boundary cho phép.
4. **Sửa container lifecycle:** không tạo/dừng container lặp lại ngoài ý muốn; đồng bộ owner với context.
5. **Thu nhỏ fixtures:** chỉ seed graph cần thiết; dùng committed setup đúng nơi.
6. **Giảm fixture SQL round trips:** batch/script khi có lợi và vẫn giữ constraints thật.
7. **Giảm fork duplication:** điều chỉnh `maxParallelForks`/`forkEvery` theo cache và resource.
8. **Tối ưu migrations:** đo từng migration, không bỏ migration verification.
9. **Giảm lazy/network initialization không cần thiết:** chỉ sau khi xác định bean startup cost.
10. **Tối ưu reporting/artifacts:** giữ evidence đủ dùng nhưng giới hạn output/size.

### So sánh trước/sau

| Metric | Trước | Sau | Điều kiện giữ thay đổi |
| --- | --- | --- | --- |
| Context creations | Đo được | Đo lại | Giảm khi cấu hình thực sự tương đương |
| Context cache hit ratio | Đo được | Đo lại | Tăng mà không làm state leak |
| Container starts | Đo được | Đo lại | Giảm nhưng vẫn giữ isolation |
| Fixture setup p95 | Đo được | Đo lại | Giảm, DB state vẫn hợp lệ |
| Suite wall-clock | Nhiều runs | Nhiều runs | Cải thiện ổn định |
| Flaky/failure rate | Baseline | Theo dõi | Không tăng |
| Peak memory/DB connections | Baseline | Theo dõi | Không vượt runner capacity |

Không nhận một tối ưu nếu nó làm giảm test coverage quan trọng, tăng flaky rate, giữ shared mutable state hoặc khiến test pass trên schema khác production.


## 27. Đo từng phase bằng test harness thay vì stopwatch tổng

Một test harness có thể ghi các phase bằng monotonic clock:

~~~java
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.function.Supplier;

final class PhaseTimer {
    private final Map<String, Duration> durations =
        new LinkedHashMap<>();

    <T> T measure(String phase, Supplier<T> action) {
        long started = System.nanoTime();
        try {
            return action.get();
        } finally {
            durations.put(
                phase,
                Duration.ofNanos(
                    System.nanoTime() - started));
        }
    }

    void measure(String phase, Runnable action) {
        measure(phase, () -> {
            action.run();
            return null;
        });
    }

    Map<String, Duration> snapshot() {
        return Map.copyOf(durations);
    }
}
~~~

Dùng:

~~~java
PhaseTimer timer = new PhaseTimer();

var fixture = timer.measure(
    "fixture-seed",
    () -> fixtureFactory.createOrder());

var result = timer.measure(
    "application-operation",
    () -> orderService.place(fixture.orderId()));

timer.measure(
    "assertion",
    () -> assertOrderCommitted(fixture.orderId()));

log.info("test.phase.duration {}", timer.snapshot());
~~~

Đây là **test utility minh họa**. Nếu phase async, thời gian gọi method chỉ đo thời gian submit chứ không đo thời gian worker hoàn tất. Để đo async duration, đặt mốc start trong worker và completion sau committed state; dùng cùng monotonic source/process khi lấy hiệu. Không dùng `Instant.now()` để đo elapsed.

### Đặt mốc đúng ranh giới

- Container: trước start → readiness success.
- Context: context creation requested → refresh complete.
- Migration: migration callback start → finish.
- Fixture: seed start → commit complete.
- Async: task accepted → terminal state committed.
- Teardown: prevent new work → all workers quiescent/resources released.

Một `@BeforeAll` timer không tự phân biệt được container startup với context creation nếu extension/framework đã thực hiện cả hai trước hook. Khi cần chi tiết, instrument lifecycle owner hoặc đọc logs/StartupStep của framework.

## 28. Quy trình chẩn đoán một integration suite chậm

Dùng quy trình có thể lặp lại:

1. **Chọn suite đại diện:** cùng test selection, runner, JDK, image tags, fork count.
2. **Lấy baseline nhiều lần:** tổng wall-clock, p50/p95, failure/flaky rate và resource usage.
3. **Bật cache statistics:** đếm context creations, hits, misses, evictions trong từng test JVM.
4. **Phân tách container cost:** image pull, start và readiness cho từng dependency.
5. **Đo context refresh:** dùng Spring startup steps/JFR; xác định beans/auto-config tốn thời gian.
6. **Đo migration:** ghi duration và số lần chạy, xác minh migration không lặp ngoài ý muốn.
7. **Đo fixture:** setup/commit/cleanup theo test class và method.
8. **Đo first request:** tách lazy connection/client initialization khỏi context refresh.
9. **Đo teardown:** workers, consumers, connection pools và container stop.
10. **Đề xuất một thay đổi nhỏ:** ví dụ chuẩn hóa shared properties hoặc bỏ fixture graph thừa.
11. **Chạy lại cùng selection:** so đúng metric đã đặt mục tiêu.
12. **Chạy regression suite:** đảm bảo migrations, transaction, async behavior và isolation còn được kiểm.

### Mỗi lần chỉ đổi một nhóm nguyên nhân

Nếu đồng thời chuyển sang H2, tắt migrations, tăng cache size, bật lazy initialization và tăng forks, tổng runtime có thể giảm nhưng không biết thay đổi nào giúp và test fidelity đã mất ở đâu. Thay đổi từng nhóm, đo lại và giữ kết quả có thể giải thích.

## 29. Dùng CI trend để phát hiện suite chậm dần

Một pipeline có thể lưu metrics theo commit/run:

| Metric | Trend nên theo dõi | Trigger điều tra |
| --- | --- | --- |
| Total integration duration | p50/p95 theo branch | Tăng ổn định qua nhiều runs |
| Context refresh count/time | Số contexts và duration | Context count tăng bất thường |
| Cache hit/miss/eviction | Hit ratio theo JVM | Miss/eviction tăng |
| Container startup/readiness | Theo image/service | Pull/start tăng đột biến |
| Migration duration | Theo schema version | Migration mới làm startup tăng |
| Fixture setup p95 | Theo suite/scenario | Dataset/round trips phình to |
| Teardown duration | Theo worker/container | Task/connection chưa kết thúc |
| Peak memory/CPU | Theo runner | OOM/GC/CPU saturation |
| Flaky/retry rate | Theo test ID | Test hay fail lần đầu |
| Test count/selection | Theo task/shard | Suite vô tình chạy trùng hoặc thiếu |

### Không đặt threshold dựa vào một run

Shared runners có noise. Có thể đặt alert khi p95 tăng đáng kể qua một cửa sổ runs, hoặc vượt budget đã thống nhất; sau đó xem commit/test selection/runner changes. Threshold phải đủ nhạy để phát hiện regression nhưng không tạo cảnh báo cho từng dao động nhỏ.

### Lưu baseline có thể so sánh

Ghi metadata cùng metrics: commit, JDK, Gradle, Spring/Testcontainers versions, Docker image tags, runner class, fork/worker counts, cache state. Không so run dùng PostgreSQL image khác hoặc số tests khác như thể workload tương đương.

## 30. Cấu hình shared Testcontainers lifecycle: chọn theo owner

Có hai pattern thường gặp, không có một pattern tốt cho mọi suite.

### Per-class container

~~~java
@Testcontainers
@SpringBootTest
class OrderRepositoryIT {
    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
~~~

Ưu điểm: isolation lifecycle rõ theo class, test độc lập và dễ chạy riêng. Hạn chế: nhiều classes có thể start/stop nhiều containers, tạo context cache/lifecycle mismatch nếu context được reuse.

### Spring-managed container bean

~~~java
@TestConfiguration(proxyBeanMethods = false)
class SharedPostgresTestConfiguration {
    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>(
            "postgres:16-alpine");
    }
}
~~~

Khi được import vào một context dùng chung, container bean có lifecycle theo context. Điều này có thể giảm startup lặp, nhưng contexts khác nhau vẫn có thể tạo container khác; dữ liệu phải được cô lập giữa classes.

### Suite-level singleton container

Một số dự án dùng static singleton container do test suite owner khởi động một lần. Pattern này có thể nhanh nhưng cần:

- Một owner duy nhất chịu trách nhiệm start/stop.
- Container sống lâu hơn tất cả Spring contexts đang dùng nó.
- Không stop ở `@AfterAll` của từng class nếu class khác reuse context.
- Unique schema/IDs và cleanup theo test.
- Shutdown đúng khi test JVM kết thúc.
- Không dùng container state như kết quả cache.

Không kết hợp nhiều lifecycle owners cho cùng một container. Chọn pattern dựa trên context cache, isolation và measured startup cost.

## 31. Ví dụ fixture helper có committed setup và cleanup chính xác

Một helper nhỏ có thể quản lý fixture IDs và cleanup theo namespace:

~~~java
import java.time.Clock;
import java.sql.Timestamp;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderFixtureFactory {
    private final JdbcTemplate jdbc;
    private final Clock clock;

    OrderFixtureFactory(JdbcTemplate jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    UUID createPendingOrder(UUID customerId) {
        UUID orderId = UUID.randomUUID();

        jdbc.update(
            """
            INSERT INTO orders(
                id, customer_id, status, created_at)
            VALUES (?, ?, 'PENDING', ?)
            """,
            orderId,
            customerId,
            Timestamp.from(clock.instant()));

        return orderId;
    }

    void deleteOrder(UUID orderId) {
        jdbc.update(
            "DELETE FROM orders WHERE id = ?",
            orderId);
    }
}
~~~

Đây là fixture helper minh họa. Nếu `orders` có child rows, outbox hoặc audit records, helper cần xóa đúng dependency order hoặc gọi một cleanup operation theo schema. Nó phải chạy trong transaction semantics đã hiểu rõ; nếu gọi từ test method có outer transaction, row có thể chưa commit cho worker.

### Sử dụng trong test async

~~~java
UUID orderId = fixtureFactory.createPendingOrder(customerId);

try {
    Future<?> task = dispatcher.submit(orderId);

    task.get(10, TimeUnit.SECONDS);

    await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
            assertThat(orderRepository.status(orderId))
                .isEqualTo("PROCESSED"));

} finally {
    dispatcher.preventFurtherAttempts(orderId);
    dispatcher.awaitQuiescence(orderId, Duration.ofSeconds(5));
    fixtureFactory.deleteOrder(orderId);
}
~~~

Các method `preventFurtherAttempts` và `awaitQuiescence` là **test/application harness APIs cần triển khai**, không có sẵn trong JDK. Trong thực tế, teardown phải kiểm task đã terminal và không còn retry/consumer attempt có thể ghi row. Nếu quiescence không đạt, fail test và giữ diagnostics; không xóa row trong lúc worker vẫn chạy.


## 32. Ma trận triệu chứng và hướng điều tra

| Triệu chứng | Bằng chứng cần xem | Hướng xử lý |
| --- | --- | --- |
| Mỗi class khởi động Spring context | Cache misses/creation count | So profiles, properties, imports, mocks |
| Cache hit cao nhưng suite vẫn chậm | Fixture, migration, test body, teardown | Đo phase ngoài context refresh |
| Context nhanh nhưng first request chậm | Hikari/HTTP/Kafka lazy initialization | Đo cold request riêng, kiểm connection setup |
| PostgreSQL start lặp lại theo method | Container lifecycle/extension scope | Dùng class/suite/context owner phù hợp |
| Class B connection refused sau class A | Context cache reuse sau container stop | Đồng bộ container/context lifecycle |
| Nhiều context eviction | Cache size, heap, số keys | Giảm key fragmentation; chỉ tăng cache khi đủ memory |
| Dùng `@DirtiesContext` nhiều | Logs/annotations và refresh count | Thay bằng fixture/reset nếu context còn phục hồi |
| Fixture setup p95 cao | SQL count, batch, row graph | Thu nhỏ fixture, batch/script khi hợp lý |
| Worker không thấy fixture | Transaction visibility/commit | Seed committed row ngoài outer test transaction |
| Test chạy song song fail ngẫu nhiên | Shared IDs, singleton state, topics, mock reset | Namespace, locks hoặc serialize resource |
| `@Async` test chậm/treo | Executor queue, Future, pool wait | Chờ terminal, kiểm thread/connection budget |
| Migrations chạy nhiều lần | Flyway/Liquibase logs, DB count | Giảm container/schema recreation không cần |
| Docker CPU/RAM cao | Container count, GC, OOM/exit codes | Giới hạn parallelism và shard |
| Suite nhanh hơn nhưng SQL bugs lọt | DB fake/schema bypass | Khôi phục PostgreSQL migration integration |
| Teardown dài | Worker/consumer/connection in-flight | Sửa lifecycle và bounded drain |
| CI khác local | Runner class, Docker/cache, fork count | Chuẩn hóa environment metadata, so workload tương đương |

### Chẩn đoán bằng một câu hỏi mỗi lần

- **Context creation nhiều?** Xem cache key và forks.
- **Context creation ít nhưng lâu?** Xem ApplicationStartup/JFR.
- **Container start nhiều?** Xem lifecycle owner và scope.
- **Setup lâu?** Xem fixture/migration SQL.
- **Body lâu?** Xem dependency wait, pool, query, retries.
- **Teardown lâu?** Xem outstanding work và resource owner.

Không bắt đầu bằng cách tăng timeout hoặc cache size trước khi biết bottleneck nằm ở phase nào.

## 33. Những tối ưu tưởng đúng nhưng làm test kém tin cậy

| Tối ưu | Vấn đề | Cách dùng an toàn |
| --- | --- | --- |
| Đổi PostgreSQL sang H2 | Khác SQL, locking, JSONB, indexes, sequences | Chỉ dùng H2 cho logic không phụ thuộc DB semantics; giữ PostgreSQL integration |
| Tắt Flyway/Liquibase | Không kiểm migration thật | Giữ migration suite riêng, đo và tối ưu setup |
| Một database global cho mọi tests | Data/transaction contamination | Shared container có namespace/schema/IDs riêng |
| Dùng `@DirtiesContext` mọi class | Context refresh lặp | Cleanup fixture/bean state theo owner |
| Tăng cache size vô hạn | Memory/context retention | Dựa cache eviction và heap evidence |
| Tăng `maxParallelForks` tối đa | Nhiều JVM/context/container/DB connections | Benchmark theo runner capacity |
| Bật lazy init toàn cục | Wiring error bị trì hoãn | Có smoke tests critical beans/readiness |
| Warm-up trước mọi test | Che cold-start behavior | Chỉ warm khi đo steady state |
| Tắt scheduler ở mọi nơi | Không kiểm scheduler wiring | Có scheduler-specific integration test |
| Dùng rollback transaction cho async test | Worker không thấy uncommitted fixture | Seed committed data |
| Reuse fixture mutable | Tests phụ thuộc thứ tự | Immutable reference data + per-test mutable rows |
| Truncate toàn schema mỗi method | Phá parallel tests | Exact ID cleanup hoặc isolated schema |
| `forkEvery = 1` | JVM/context restart liên tục | Chỉ dùng nếu có process leak đã chứng minh |
| Cache test results | Không chạy test với runtime dependencies hiện tại | Cache dependencies/compile artifacts |
| Bỏ container startup wait | Race khi service chưa ready | Dùng health/wait strategy |
| Nuốt cleanup exception | Che worker/resource leak | Fail test và giữ diagnostics |

**Tối ưu tốt phải giữ test fidelity.** Giảm thời gian nhưng bỏ kiểm tra migration, transaction, commit visibility, broker delivery hoặc external adapter là thay đổi phạm vi test, không phải tối ưu thuần túy.

## 34. Bài thực hành: rút ngắn Spring integration suite mà không bỏ boundary

**Bối cảnh:** Order & Notification Service có 300 integration tests. PR mất 14 phút. Mỗi class tạo `@SpringBootTest`, PostgreSQL container, migrations và một fixture graph gồm customer, order, payments, invoices, notifications. Nhiều tests chỉ kiểm repository query nhưng vẫn load Kafka listener, scheduler và HTTP clients.

Thực hiện:

1. Chạy suite với selection cố định 3–5 lần; ghi wall-clock, runner/JDK/Docker/image versions và fork count.
2. Bật `org.springframework.test.context.cache=DEBUG`; đếm contexts created, cache hits/misses và eviction.
3. Nhóm classes theo profile, properties, imports, mock overrides và dynamic properties; tìm cache key fragmentation.
4. Xác định tests chỉ cần MVC/JPA/JSON/HTTP adapter; chuyển một nhóm nhỏ sang slices phù hợp.
5. Giữ PostgreSQL Testcontainers cho SQL/migration/transaction tests; không thay bằng H2 để lấy thời gian.
6. Đo container start/readiness và migrations; kiểm có một container mới bị tạo cho mỗi method/class ngoài chủ ý.
7. Đồng bộ container owner với Spring context cache; thử per-class hoặc Spring-managed container pattern trên một suite đại diện.
8. Đo fixture setup; xóa fields/rows không liên quan, tránh tạo graph lớn trong `@BeforeEach`.
9. Tạo Test Data Builder/SQL fixture cho scenario có quan hệ phức tạp; giữ premise của assertion nhìn thấy trong test.
10. Chuyển test async cần committed fixture ra khỏi outer `@Transactional`; kiểm worker đọc được row từ transaction riêng.
11. Đổi cleanup toàn bảng thành exact IDs/namespaces; chờ workers quiescent trước delete.
12. Bật JFR/StartupStep cho context nặng nhất; tìm bean init, class loading, GC hoặc network I/O có chi phí cao.
13. Thử `maxParallelForks` ở mức 1, 2 và 4; so tổng duration, peak memory, contexts/containers và flaky rate.
14. Tách một context scheduler-enabled nếu cần, tắt scheduler ở test classes không kiểm behavior này.
15. Chạy lại cùng selection và so context refresh, fixture p95, container starts và tổng wall-clock.
16. Chạy full migration, transaction, outbox/Kafka, HTTP adapter và async regression suites.
17. Chạy repeated/parallel CI để xác minh không có stale fixture, container stop sớm hoặc mutable singleton contamination.
18. Ghi báo cáo trước/sau với trade-offs: startup time, memory, test count, boundary coverage và flaky rate.

**Tiêu chí hoàn thành:** Suite nhanh hơn trên workload tương đương, context/container lifecycle đúng owner, fixtures deterministic và nhỏ, async workers đọc dữ liệu đã commit, migrations/DB semantics vẫn được kiểm, và không tăng flaky rate hoặc bỏ critical integration boundaries.

## 35. Checklist trước khi review thay đổi tối ưu

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Đã đo baseline nhiều lần trên workload tương đương? | Run metadata + p50/p95 |
| Đã tách build/fork/container/context/migration/fixture/body/teardown? | Phase timings |
| Đã biết số context creations/cache hits/misses? | TestContext cache logs |
| Cache key khác nhau vì lý do nào? | Profiles/properties/imports/mocks comparison |
| Không dùng `@DirtiesContext` như cleanup mặc định? | Context lifecycle review |
| Slices được chọn theo boundary thật? | MVC/JPA/JSON/HTTP test map |
| Critical wiring vẫn có full context test? | Focused/full integration coverage |
| Container lifecycle tương thích context cache? | Owner/start/stop tests |
| Không có cached context trỏ tới container đã stop? | Cross-class run |
| Migrations thật vẫn được kiểm? | PostgreSQL migration suite |
| Fixture nhỏ và chỉ chứa premise cần thiết? | Fixture review |
| Test Data Builder không giấu điều kiện assertion? | Readable test setup |
| Worker cần dữ liệu đã commit? | Cross-transaction visibility test |
| Outer `@Transactional` không che commit boundary? | Transaction design |
| Cleanup theo exact IDs/namespace? | Fixture cleanup code |
| Teardown chờ quiescence trước delete? | Worker/consumer probe |
| Mutable singleton state được reset/cô lập? | Repeated test order |
| Parallel tests có unique resources/locks? | Parallel CI run |
| Context cache size có evidence eviction? | Hit/miss/heap metrics |
| Lazy initialization có smoke coverage? | Critical bean readiness |
| First request tách khỏi context refresh? | Cold/warm measurements |
| JFR/StartupStep được dùng cho bottleneck phù hợp? | Profile snapshot |
| Gradle forks không nhân đôi context vô ích? | 1/2/4 worker comparison |
| Docker/DB/CPU không quá tải? | Runner metrics |
| Tối ưu không bỏ migrations/SQL semantics? | Boundary regression tests |
| CI trend so sánh cùng environment? | Version/runner metadata |
| Flaky rate không tăng? | First-run failure trend |
| Test report/diagnostics còn đầy đủ? | JUnit XML and failure evidence |
| Không có secret trong diagnostics? | Sanitized artifacts |
| Có thể tái hiện local bằng task/selector giống CI? | Developer run instructions |

## 36. Tổng kết

Tối ưu Spring integration tests bắt đầu bằng **đo đúng phase**: build, fork JVM, container readiness, context refresh, migrations, fixture setup, test body và teardown. Spring TestContext cache chỉ reuse contexts có cấu hình tương thích trong cùng process; cache miss, context eviction, nhiều forks và `@DirtiesContext` có thể làm startup lặp lại. Testcontainers cũng cần lifecycle khớp với context để không reuse datasource trỏ tới container đã dừng.

Fixture nên nhỏ, deterministic và thể hiện premise của test. Dùng builder/factory/SQL script khi giảm boilerplate thực sự; seed dữ liệu đã commit cho HTTP/async/consumer workers; cleanup theo IDs sau khi worker quiescent. Tách slices khi boundary nhỏ, nhưng vẫn giữ PostgreSQL migrations, transaction, messaging và critical full workflows trong integration suite.

**Ghi nhớ:** Thời gian ngắn hơn chỉ là cải thiện khi **test vẫn chứng minh cùng hành vi**, isolation vẫn đúng và flaky rate không tăng. Đo baseline, thay đổi từng nguyên nhân, chạy lại workload tương đương và giữ lại tối ưu có bằng chứng.
