# Đọc log, chẩn đoán startup failure và giữ bằng chứng

## 1. Mục tiêu: biến một lần Testcontainers khởi động lỗi thành bằng chứng có thể điều tra

Trong chương **Testcontainers** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta sử dụng JUnit, Spring TestContext và Testcontainers để kiểm thử tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. Một test tích hợp cần PostgreSQL, Kafka hoặc Redis thật thường phải chờ các container sẵn sàng rồi mới chạy assertion. Khi bước chuẩn bị lỗi, báo cáo CI có thể chỉ hiển thị “container could not be started” hoặc “timed out waiting for container port to open”.

Những thông báo đó cho biết **không hoàn tất việc khởi động**, nhưng chưa xác định được nguyên nhân. Docker daemon có thể không truy cập được; image có thể tải thất bại; tiến trình trong container có thể thoát ngay; cổng có thể mở nhưng dịch vụ chưa sẵn sàng; hoặc container đã khỏe nhưng Spring application không kết nối được.

Bài học này tập trung vào ba kỹ năng:

1. **Đọc đúng tín hiệu:** xác định failure thuộc Docker, tiến trình container, cơ chế chờ readiness, Spring context hay hành vi kiểm thử.
2. **Thu thập log và thông tin môi trường kịp thời:** lấy stdout/stderr, exception chain, image, container ID, mốc thời gian và cấu hình liên quan.
3. **Giữ bằng chứng có thể tái hiện:** lưu artifact chẩn đoán trong CI sau khi test thất bại mà không tiết lộ mật khẩu, token hoặc dữ liệu nhạy cảm.

Một test đỏ do container không khởi động **không chứng minh** logic nghiệp vụ sai. Ngược lại, cho tăng timeout thật lớn để test xanh cũng **không chứng minh** nguyên nhân gốc đã được xử lý.

## 2. Hiểu đúng chuỗi giai đoạn của một lần chạy

Testcontainers vận hành qua nhiều bước. Đặt tên đúng bước bị lỗi sẽ thu hẹp vùng điều tra:

```mermaid
flowchart TD
    A["JUnit bắt đầu bài test"] --> B["Tìm môi trường Docker khả dụng"]
    B --> C["Resolve/pull image"]
    C --> D["Create và start container"]
    D --> E["Tiến trình container đang chạy"]
    E --> F["Wait strategy xác nhận readiness"]
    F --> G["Spring TestContext tạo datasource/client"]
    G --> H["Fixture/migration và thực thi test"]
    H --> I["Assertion và cleanup"]
    B -. lỗi .-> X["Log host/Docker"]
    C -. lỗi .-> X
    D -. lỗi .-> Y["Docker state + startup exception"]
    E -. lỗi .-> Y
    F -. lỗi .-> Z["Container logs + wait strategy"]
    G -. lỗi .-> Q["Spring/application logs + dependency logs"]
    H -. lỗi .-> Q
```

| Giai đoạn | Dấu hiệu có thể quan sát | Nguồn bằng chứng cần ưu tiên |
| --- | --- | --- |
| Docker discovery | “Could not find a valid Docker environment”, lỗi socket/daemon | Exception chain trên JVM, Docker daemon/host status, quyền truy cập. |
| Pull/resolve image | Tag không tồn tại, registry timeout/401, TLS hoặc rate limit | Lỗi image pull, tên image/tag/digest, network và registry. |
| Create/start container | Docker trả lỗi về port, mount, permission, architecture, lệnh khởi động | Container inspect/state nếu có ID, Docker error, stderr nếu tiến trình đã chạy. |
| Process startup | Container thoát sớm, liên tục restart, exit code khác 0 | Container stdout/stderr, exit code, entrypoint/env/volume. |
| Readiness | Process vẫn chạy nhưng wait strategy timeout | Log theo thời gian, wait condition, cổng/endpoint/healthcheck, tài nguyên host. |
| Spring context | Container đã ready, nhưng bean/datasource/client tạo không thành công | Stack trace của Spring, resolved property, migration và log container. |
| Test execution | Test chạy nhưng assertion sai hoặc xử lý async timeout | Request/response, correlation ID, DB/event state và application logs. |

Trong thực tế, một lần test có thể có nhiều tầng lỗi. Ví dụ Kafka đã chạy nhưng advertised listeners trả về địa chỉ không thể truy cập: lỗi có thể xuất hiện ở **client của Spring** dù container và bootstrap port đã sẵn sàng. Vì vậy phải lần theo chuỗi nguyên nhân thay vì suy luận chỉ từ dòng lỗi cuối cùng.

## 3. Log nào trả lời câu hỏi nào?

“Xem log” là chưa đủ cụ thể. Một điều tra tốt kết hợp đúng loại log với đúng câu hỏi.

| Nguồn | Chứa thông tin gì? | Khi nào hữu ích? |
| --- | --- | --- |
| **Build/JUnit console** | Tên bài test, stack trace, exception chain, phiên bản thư viện, kết quả test | Bắt đầu mọi chẩn đoán để xác định giai đoạn và thời điểm lỗi. |
| **Testcontainers logs** | Quá trình phát hiện Docker, pull image, create/start, wait/timeout, retry | Khi lỗi xảy ra trước khi test body chạy hoặc trong setup. |
| **Container stdout/stderr** | Log ứng dụng trong container: PostgreSQL, Kafka, Redis, dịch vụ HTTP | Khi container đã tạo hoặc tiến trình đã bắt đầu. |
| **Docker inspect/state** | Container ID, image ID, exit code, trạng thái, health status, network, port mapping | Phân biệt container exited với running nhưng chưa ready. |
| **Spring application logs** | Datasource URL, context initialization, migration failure, bean creation, client connection | Khi container ready nhưng Spring hoặc use case thất bại. |
| **Network/CI host diagnostics** | Docker daemon khả dụng, memory/disk, DNS, registry access, platform architecture | Khi nhiều container cùng lỗi hoặc chỉ CI bị ảnh hưởng. |
| **Dữ liệu thực tế** | Schema migration, hàng trong DB, event, key cache, HTTP response | Khi đã qua startup và cần kiểm tra hợp đồng nghiệp vụ. |

**Container log không đồng nhất với Docker daemon log.** Nếu image chưa được pull hoặc Docker chưa tạo container, gọi `getLogs()` có thể không có gì để trả về. Lúc đó stack trace của Testcontainers và thông báo Docker/registry mới là nguồn chính.

### 3.1. Đọc exception chain từ gốc

Ví dụ log đã rút gọn:

```text
org.testcontainers.containers.ContainerLaunchException:
  Container startup failed for image example/service:1.0
Caused by: org.rnorth.ducttape.RetryCountExceededException:
  Retry limit hit with exception
Caused by: org.testcontainers.containers.ContainerLaunchException:
  Timed out waiting for container port to open
```

Dòng trên cùng mô tả **hậu quả** (“startup failed”). Dòng sâu hơn cho biết nhóm nguyên nhân: **wait condition chưa được thỏa trước timeout**. Ta vẫn cần kiểm tra container có chạy không, có log “ready” không, mapped port có đúng không và host có đang quá tải không.

Nếu exception cuối là “image not found” thì chỉnh Wait strategy sẽ không giải quyết được. Nếu stack trace là `BeanCreationException` do Flyway migration, hãy tập trung datasource/schema; không mặc định gọi đó là lỗi Docker.

### 3.2. Tạo timeline, đừng chỉ nhìn 10 dòng cuối

Ví dụ:

```text
10:15:02.101  JUnit bắt đầu CreateOrderIT
10:15:03.020  Testcontainers tạo postgres:16-alpine
10:15:03.870  PostgreSQL start process
10:15:05.140  PostgreSQL log: ready to accept connections
10:15:05.410  Spring tạo datasource tới mapped port
10:15:05.680  Flyway: migration V12 failed (constraint)
10:15:05.730  Spring context startup aborted
```

Trong trường hợp này, container **đã khởi động thành công**. Failure xảy ra ở schema migration, không phải startup của PostgreSQL. Nếu chỉ cắt log tại dòng “Spring context failed”, ta sẽ mất nguyên nhân có ích nhất.

Khi nhiều hệ thống ghi log, hãy chuẩn hóa thời gian, timezone và correlation ID; xác định thứ tự sự kiện bằng timestamp thực tế thay vì đoán từ cách log được xen kẽ trên console.

## 4. Bắt log ngay từ lúc tạo container

Trong Testcontainers Java, có hai cơ chế phổ biến:

- **`withLogConsumer(...)`:** đăng ký consumer **trước khi container start** để chuyển frame stdout/stderr vào logger hoặc bộ thu riêng. Phù hợp khi cần xem log trong suốt startup.
- **`getLogs()`:** lấy snapshot log của container khi thông tin container khả dụng. Phù hợp để chụp bằng chứng lúc exception/test failure; phải xử lý trường hợp Docker chưa tạo được container hoặc log không truy xuất được.

Không nên chỉ gọi `followOutput(...)` sau khi container đã start nếu bài toán là điều tra **lỗi trong startup**: lúc đó có thể đã mất tín hiệu đầu. Trong nhiều thư viện/version, `withLogConsumer(...)` là cách thuận tiện để gắn logger trước khi khởi động.

### 4.1. Ví dụ JUnit 5: log theo luồng và snapshot khi lỗi

Ví dụ dùng `nginx:1.27-alpine` để tập trung vào cơ chế start/log/readiness; đó là **image minh họa**, cần xác minh tag và pin theo quy định dự án trước khi dùng thật. Đoạn code không phụ thuộc một ứng dụng nghiệp vụ cụ thể. Ta cố ý **quản lý vòng đời container bằng tay** để bắt exception tại `start()`, thay vì dùng `@Container` (vốn thường start trong JUnit extension trước test method).

```java
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtensionContext;
import org.junit.jupiter.api.extension.RegisterExtension;
import org.junit.jupiter.api.extension.TestWatcher;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.output.Slf4jLogConsumer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Arrays;

import static org.assertj.core.api.Assertions.assertThat;

class DependencyStartupIT {

    private static final Logger LOG =
            LoggerFactory.getLogger(DependencyStartupIT.class);

    private static final GenericContainer<?> WEB =
            new GenericContainer<>(DockerImageName.parse("nginx:1.27-alpine"))
                    .withExposedPorts(80)
                    .waitingFor(
                            Wait.forHttp("/")
                                    .forPort(80)
                                    .forStatusCode(200)
                    )
                    .withStartupTimeout(Duration.ofSeconds(90))
                    .withLogConsumer(
                            new Slf4jLogConsumer(LOG).withPrefix("nginx")
                    );

    @RegisterExtension
    static final TestWatcher ON_TEST_FAILURE = new TestWatcher() {
        @Override
        public void testFailed(ExtensionContext context, Throwable cause) {
            LOG.error("Test failed: {}", context.getDisplayName(), cause);
            snapshotLogs("test assertion failed");
        }
    };

    @BeforeAll
    static void startDependency() {
        try {
            WEB.start();
        } catch (RuntimeException startupFailure) {
            LOG.error("Dependency startup failed", startupFailure);
            snapshotLogs("container startup failed");
            try {
                WEB.stop();
            } catch (RuntimeException cleanupFailure) {
                startupFailure.addSuppressed(cleanupFailure);
            }
            // Giữ nguyên nguyên nhân gốc để CI báo đúng lỗi.
            throw startupFailure;
        }
    }

    @AfterAll
    static void stopDependency() {
        if (WEB.isRunning()) {
            WEB.stop();
        }
    }

    @Test
    void respondsToReadinessEndpoint() throws Exception {
        String url = "http://" + WEB.getHost() + ":"
                + WEB.getMappedPort(80) + "/";

        HttpRequest request = HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
        HttpResponse<Void> response = HttpClient.newHttpClient()
                .send(request, HttpResponse.BodyHandlers.discarding());

        assertThat(response.statusCode()).isEqualTo(200);
    }

    private static void snapshotLogs(String reason) {
        try {
            // Có thể thất bại nếu Docker chưa tạo container.
            String snapshot = WEB.getLogs();
            LOG.error("Container evidence [{}], last 100 lines:\n{}",
                    reason, lastLines(snapshot, 100));
        } catch (RuntimeException unavailable) {
            LOG.warn("Container logs unavailable: {}", reason, unavailable);
        }
    }

    private static String lastLines(String value, int limit) {
        String[] lines = value.split("\\R");
        return String.join("\n", Arrays.copyOfRange(
                lines,
                Math.max(0, lines.length - limit),
                lines.length
        ));
    }
}
```

**Điều kiện sử dụng:** cần JDK hỗ trợ `java.net.http` (Java 11+), JUnit Jupiter, AssertJ, SLF4J, Testcontainers và Docker hoạt động. Mẫu này dùng các API Testcontainers Java phổ biến; cần đồng bộ imports và phiên bản thư viện thực tế của dự án. Test chỉ chứng minh có thể start container, chờ HTTP readiness và gọi endpoint; nó không kiểm chứng logic ứng dụng của hệ thống đang học.

Điểm quan trọng của mẫu:

1. `withLogConsumer` được thiết lập **trước** `start()`, để log khi dịch vụ vừa chạy cũng được đưa vào SLF4J.
2. `snapshotLogs` chỉ là cách **cố gắng thu log bổ sung**; lỗi khi lấy log được ghi riêng, không thay thế exception khởi động.
3. Khi `start()` ném exception, test **ném lại chính failure gốc**. Bắt lỗi để in thông tin rồi trả thành công sẽ làm CI xanh giả.
4. `TestWatcher` thu snapshot khi **test method** thất bại; failure trong `@BeforeAll` được bắt bởi khối `try/catch` riêng vì watcher của từng test không bao phủ mọi lỗi lifecycle.
5. Container được quản lý thủ công trong ví dụ này: **không gắn thêm `@Container`/`@Testcontainers`** cho cùng instance để tránh hai cơ chế cùng quản lý lifecycle.

**Lưu ý bảo mật:** đoạn mẫu log trực tiếp snapshot để dạy cơ chế chẩn đoán. Trong môi trường thực, log có thể chứa mật khẩu, token, URL có thông tin xác thực, payload cá nhân hoặc secret cấu hình. Phải giới hạn nguồn log tin cậy, che giá trị nhạy cảm trước khi in/lưu/chia sẻ và đặt quyền truy cập artifact phù hợp. Chỉ cắt 100 dòng **không** phải là cơ chế redaction.

### 4.2. Khi sử dụng `@Container` tự động thì sao?

Với JUnit extension:

```java
@Testcontainers
class OrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withLogConsumer(
                            new Slf4jLogConsumer(
                                    LoggerFactory.getLogger("it.postgres")
                            )
                    );
}
```

Testcontainers extension điều khiển start/stop, trong khi `withLogConsumer` đã được đăng ký từ lúc khởi tạo object. **Ưu điểm:** ngắn, phù hợp hầu hết integration test. **Giới hạn:** nếu startup thất bại trước test body, `@Test` hoặc `@AfterEach` không nhất thiết là nơi đáng tin để lấy snapshot. Khi cần bảo đảm thu bằng chứng sau lỗi setup, hãy cấu hình log consumer trước start và dùng cơ chế bắt lifecycle lỗi ở lớp/harness phù hợp, hoặc quản lý start thủ công như ví dụ trước.

Không nên vừa dùng `@Container` vừa tự gọi `start()`/`stop()` trên cùng instance mà chưa hiểu rõ lifecycle; kiểu kết hợp đó làm khó xác định container nào được start khi nào.

## 5. Chọn wait strategy: “container running” khác “dịch vụ ready”

Một container có thể ở trạng thái **running** khi tiến trình vừa được tạo, nhưng database chưa nhận connection, broker chưa sẵn sàng nhận request hoặc HTTP service chưa hoàn tất migration. **Startup check** kiểm tra tiến trình đã chạy; **wait strategy** xác định điều kiện sẵn sàng để test sử dụng.

| Cơ chế | Điều kiện đạt | Khi phù hợp | Điểm cần thận trọng |
| --- | --- | --- | --- |
| `Wait.forListeningPort()` | Cổng container được expose có thể kết nối | Dịch vụ đơn giản có giao thức dựa trên port | Socket mở không chứng minh DB/schema/API đã sẵn sàng. |
| `Wait.forHttp("/health/ready")` | HTTP endpoint trả status được yêu cầu | HTTP dependency có readiness endpoint đáng tin | Chọn đúng container port, path, status, giao thức HTTP/HTTPS. |
| `Wait.forLogMessage(regex, count)` | Log khớp regex đủ số lần | Dịch vụ có tín hiệu ready trong log ổn định | Log text đổi theo version; regex sai dễ timeout giả. |
| `Wait.forHealthcheck()` | Docker healthcheck báo healthy | Image có HEALTHCHECK phản ánh sẵn sàng | Phụ thuộc định nghĩa healthcheck trong image. |
| Wait strategy của module chuyên dụng | Theo cơ chế được container class đó hỗ trợ | PostgreSQL, Kafka hoặc service có container chuyên biệt | Tránh override cơ chế chuyên dụng nếu chưa hiểu hệ quả. |

Ví dụ với một HTTP dependency tự xây:

```java
GenericContainer<?> dependency = new GenericContainer<>(
        DockerImageName.parse("my-registry/order-simulator:1.4.2"))
        .withExposedPorts(8080)
        .waitingFor(
                Wait.forHttp("/actuator/health/readiness")
                        .forPort(8080)
                        .forStatusCode(200)
        )
        .withStartupTimeout(Duration.ofSeconds(90));
```

`my-registry/order-simulator:1.4.2` chỉ là **tên image minh họa**, không phải một image bảo đảm tồn tại. Với dịch vụ thực, path readiness và port phải theo contract của image đó.

Nếu dùng `Wait.forLogMessage`:

```java
.waitingFor(
        Wait.forLogMessage(".*Service ready to accept requests.*\\n", 1)
)
```

Regex cần khớp **định dạng log mà container thực sự phát ra**. Nếu dịch vụ đổi message ở phiên bản mới, test có thể timeout dù service hoạt động. Không mặc định kết luận ứng dụng lỗi trước khi kiểm tra readiness bằng một kênh độc lập.

### 5.1. Timeout là một phép đo, không phải một cách chữa mọi failure

Khi timeout, hỏi:

1. **Có tín hiệu tiến triển không?** Log cho thấy khởi tạo schema đang diễn ra hay tiến trình đã kẹt?
2. **Điều kiện chờ có đúng không?** HTTP path đúng, port đúng, DNS/localhost đúng, log pattern có còn tồn tại?
3. **Môi trường CI có chậm hơn local không?** CPU, RAM, I/O, image pull và quy mô fixture có làm thời gian start tăng?
4. **Có lỗi cấu hình làm readiness vĩnh viễn không đạt?** Thiếu biến môi trường, không kết nối DB, lỗi permission?
5. **Khi tăng timeout có mang lại tín hiệu tốt hơn không?** Nếu không có tiến triển, tăng timeout chỉ kéo dài thời gian thất bại.

Chỉ tăng `withStartupTimeout(...)` sau khi đã hiểu dịch vụ **đang khởi tạo bình thường nhưng chậm hơn ngân sách hiện tại**. Dùng một giá trị timeout hợp lý với thời gian khởi động đo được và giới hạn của CI, không thêm `Thread.sleep(30000)` để “chờ cho chắc”.

## 6. Các failure điển hình với PostgreSQL, Kafka, Redis và HTTP

### 6.1. PostgreSQL: container chạy nhưng Spring không truy cập được

Triệu chứng:

```text
org.springframework.jdbc.CannotGetJdbcConnectionException
Caused by: java.net.ConnectException: Connection refused
```

Cần đối chiếu:

- `POSTGRES` container đã start, đã qua readiness chưa?
- `spring.datasource.url` có lấy từ `postgres.getJdbcUrl()` hay còn trỏ tới `localhost:5432` cố định?
- Docker đang map cổng nào ra host? Dùng `getMappedPort` hoặc URL của `PostgreSQLContainer`.
- Spring TestContext có profile hoặc property source khác ghi đè datasource không?
- Nếu kết nối thành công rồi lỗi SQL, migration/schema/constraint có đúng không?

Lỗi `Connection refused` không tự chứng minh database process crash; nhiều trường hợp chỉ là **trỏ nhầm host/port**. Với Spring TestContext, một mẫu cấu hình thông dụng là:

```java
@DynamicPropertySource
static void databaseProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Mẫu giả định biến `postgres` là `PostgreSQLContainer<?>` đã khai báo trong test. Không in password vào log chẩn đoán, kể cả khi tài khoản chỉ dùng trong test.

Nếu PostgreSQL đã ghi `ready to accept connections` nhưng Spring báo Flyway migration failed, **chuyển hướng điều tra sang schema/migration**. Tăng startup timeout của container sẽ không sửa được SQL không hợp lệ.

### 6.2. Kafka: bootstrap kết nối thành công nhưng metadata trỏ sai địa chỉ

Kafka đặc biệt nhạy với **advertised listeners**. Có thể thấy:

```text
Connection to node -1 (...) could not be established
Bootstrap broker ... disconnected
TimeoutException: Topic ... not present in metadata
```

Những dấu hiệu trên không khẳng định cùng một nguyên nhân; kiểm tra lần lượt broker startup, listener/advertised address, mạng Docker–host, ACL, topic creation và client config. Khi dùng Kafka container chuyên dụng, nên lấy bootstrap URL từ `getBootstrapServers()` và cấu hình Spring qua `spring.kafka.bootstrap-servers`:

```java
registry.add(
        "spring.kafka.bootstrap-servers",
        kafka::getBootstrapServers
);
```

Đoạn trích giả định `kafka` là container Kafka tương thích với module Testcontainers đang dùng. Không hard-code `localhost:9092` hoặc suy bootstrap server từ container port nếu Testcontainers đã cung cấp phương thức chuẩn; mapped port và advertised listeners có thể khác mỗi lần chạy.

Nếu Kafka ready nhưng test đợi consumer mãi không nhận event, kiểm tra **topic, group ID, serializer/schema, offset, key và trạng thái consumer**. Đây thường là lỗi ở execution/integration contract, không phải startup container.

### 6.3. Redis: port mở nhưng client hoặc data path sai

Với Redis:

```text
RedisConnectionFailureException
NOAUTH Authentication required.
ERR unknown command ...
```

`NOAUTH` gợi ý cấu hình xác thực; `unknown command` có thể liên quan version server hoặc lệnh không hỗ trợ; connection failure có thể là DNS, mapped port hoặc Redis process không chạy.

Kiểm tra `spring.data.redis.host`, `spring.data.redis.port` (hoặc key tương ứng với phiên bản Spring đang dùng), image/version Redis và client Lettuce/Jedis. Nếu dùng cache namespace dùng chung, lỗi đọc dữ liệu cũ có thể đến từ fixture, **không liên quan container readiness**.

### 6.4. Dịch vụ HTTP: readiness 200 nhưng API nghiệp vụ lỗi

Một service có thể trả HTTP `200` tại `/health/ready` trong khi endpoint `/v1/payments` trả `401`, `404` hoặc `500`. Cơ chế chờ chỉ bảo đảm **điều kiện readiness được định nghĩa**, không bảo đảm mọi contract nghiệp vụ.

Nếu test HTTP lỗi sau khi readiness đã thành công, lưu request method/path, headers đã che secrets, response status/body, thời gian phản hồi và log ứng dụng. Không dùng một dòng “container healthy” để kết luận dịch vụ phụ trợ hoạt động đúng.

## 7. Quy trình chẩn đoán có thứ tự khi CI đỏ

Một quy trình có thể áp dụng chung:

### Bước 1 — Xác định lần chạy và giai đoạn thất bại

Ghi test class/method, commit, job ID, thời gian, image và profile. Đọc exception chain từ JUnit/build output. Hỏi “test body đã bắt đầu chưa?” và “container đã có ID chưa?”. Điều này tách lỗi setup khỏi assertion của kịch bản nghiệp vụ.

### Bước 2 — Thu log trước khi tài nguyên bị xóa

Thu Testcontainers/JVM console và container stdout/stderr. Nếu đã có container ID và môi trường vẫn còn, có thể kiểm tra bằng Docker CLI:

```powershell
# Lấy log có timestamp; thay ID bằng ID container của lần chạy.
docker logs --timestamps <container-id>

# Thông tin trạng thái/exit code.
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' <container-id>

# Port được ánh xạ trên host.
docker port <container-id>
```

Các lệnh trên là **hướng dẫn điều tra**, chỉ chạy khi có quyền truy cập Docker host liên quan. Nếu Testcontainers đã xóa container sau failure, `docker inspect` có thể không còn dữ liệu; vì vậy việc gắn log consumer trước start và lưu artifact sớm rất quan trọng.

### Bước 3 — Đọc log theo thứ tự thời gian

Tìm thông điệp lỗi **đầu tiên có quan hệ nhân quả**: permission denied, missing environment variable, database recovery failed, bind port error, invalid configuration hay timeout kết nối. Những dòng “retrying”, “startup failed” ở cuối thường chỉ là hậu quả.

### Bước 4 — Đối chiếu với readiness

Nếu tiến trình đã chạy, kiểm tra đúng điều kiện `Wait.forHttp`, `Wait.forLogMessage`, listening port hoặc healthcheck. Phân biệt “chưa ready” với “ready nhưng Spring dùng URL sai”. Với container chuyên dụng, xem liệu đã override wait strategy mặc định khiến mức kiểm chứng bị thay đổi không.

### Bước 5 — Kiểm tra cấu hình được resolve

So sánh:

| Giá trị | Nguồn dự kiến | Lỗi dễ thấy |
| --- | --- | --- |
| Image name/tag/digest | Cấu hình test đã pin | CI pull image khác local hoặc tag không tồn tại. |
| Database JDBC URL | `postgres.getJdbcUrl()` | Dùng cổng cố định hoặc datasource profile khác. |
| Kafka bootstrap | `kafka.getBootstrapServers()` | Advertised listeners hoặc network không thể truy cập. |
| Redis host/port | `redis.getHost()` và `getMappedPort(6379)` | Nhầm host Docker với host JVM. |
| HTTP base URL | `container.getHost()` + mapped port | Đường dẫn health đúng nhưng client gọi port khác. |
| Migration/schema | Phiên bản migration theo commit | Schema khác production hoặc migration chưa chạy. |

Không in token, password hoặc full connection URL chứa credentials. Khi log giá trị kết nối, chỉ giữ host/port và thông tin đã được che.

### Bước 6 — Thử tái hiện trong điều kiện tương đương

Chạy lại **cùng commit, cùng image digest/version, cùng profile, cùng migration/fixture**. Nếu chỉ xuất hiện trên CI, so CPU/memory/architecture/network/permission và tình trạng Docker daemon. Một lần rerun xanh là dữ liệu giúp nhận diện flakiness, **không đủ** để đóng lỗi mà chưa xác định điều kiện gây failure.

### Bước 7 — Sửa nguyên nhân, rồi thu hẹp lại tín hiệu

Ví dụ khi phát hiện Spring dùng URL sai, sửa property binding và giữ assertion kết nối thực. Khi wait strategy dựa vào chuỗi log đổi giữa các bản image, chọn readiness endpoint hoặc signal ổn định hơn. Khi CI thiếu CPU, cấp tài nguyên hợp lý và giữ startup budget đo được. Không mặc định thêm retry/timeout cho mọi failure.

## 8. Giữ bằng chứng sau khi job CI kết thúc

Log hữu ích nhất sẽ mất giá trị nếu chỉ nằm trong console đã bị rút gọn hoặc container bị dọn ngay khi test kết thúc. Một bộ bằng chứng tối thiểu nên chứa:

| Artifact | Nội dung cần giữ | Mục đích |
| --- | --- | --- |
| `test-results.xml` hoặc JUnit report | Test name, status, stack trace, thời gian | Tìm test lỗi và xác định giai đoạn. |
| `build-console.log` | Testcontainers, Docker/registry errors, Spring context exception | Có cả các lỗi trước khi container tạo thành công. |
| `containers/<name>.log` | Stdout/stderr với timestamp nếu có; giới hạn kích thước hợp lý | Đọc lỗi tiến trình container và readiness. |
| `environment.txt` | App commit, CI job ID, OS/architecture, Docker/Testcontainers version, image tag/digest, profile | Tái hiện điều kiện gây lỗi. |
| `timeline.txt` | Mốc start/pull/ready/Spring context/failure, correlation ID | Nối các nguồn log với nhau. |
| `diagnostics.txt` | Container state/exit code, port mapping, wait condition, resource snapshot nếu có | Phân biệt process exit với chờ sai hoặc thiếu tài nguyên. |

Tùy môi trường, có thể dùng pipeline artifact để lưu thư mục `build/test-evidence/`. Ví dụ **minh họa** với GitHub Actions:

```yaml
- name: Upload integration-test evidence
  if: failure()
  uses: actions/upload-artifact@v4
  with:
    name: integration-test-evidence
    path: build/test-evidence/
    if-no-files-found: warn
    retention-days: 7
```

Đoạn cấu hình chỉ có tác dụng khi **test harness đã tạo thư mục bằng chứng trước đó**; bản thân bước upload không thu thập log từ Docker. Với Maven, thư mục có thể nằm dưới `target/`; với Gradle thường dưới `build/`; đường dẫn thực tế do dự án chọn. Hệ CI khác có cơ chế artifact tương đương.

### 8.1. Bảo vệ secrets và thông tin cá nhân

Container logs có thể vô tình ghi:

- Database password/connection string.
- HTTP `Authorization`, cookie, API token hoặc ký tự nhạy cảm trong header.
- Payload người dùng, email, ID cá nhân, message chứa dữ liệu nghiệp vụ.
- Environment variables, file config hoặc private key.

**Không upload toàn bộ `docker inspect`, environment dump hoặc log thô lên nơi công khai.** Chỉ giữ các field cần chẩn đoán, áp dụng redaction có kiểm chứng, hạn chế quyền đọc và đặt thời hạn lưu. Kiểm tra cả log của `withLogConsumer` vì nó có thể ghi trực tiếp vào CI console **trước khi** bước tạo artifact lọc dữ liệu.

Nếu cần giữ stack trace đầy đủ nhưng log quá dài, lưu bản đầy đủ trong kho artifact được kiểm soát và đưa phần tóm tắt đã che secrets vào báo cáo. Việc cắt ngắn log phải được ghi nhận để người điều tra biết bằng chứng đã được giới hạn.

### 8.2. Một “hồ sơ thất bại” mẫu

```text
Run ID:           ci-2026-12-12-142
Test:             CreateOrderIT.shouldPersistNewOrder
Application:      commit 8a2c... (ví dụ)
Java/Testcontainers: versions from resolved dependencies
Docker image:     postgres:16-alpine; digest from runtime image metadata
Spring profile:   integration-test
Failure stage:    Spring context / Flyway migration
Container state:  running; PostgreSQL readiness OK
Root cause:       migration V12 failed at SQL constraint creation
Evidence:         junit.xml, build-console.log, postgres.log, migration.log
Next action:      review migration V12 against supported schema
```

Các giá trị trên **chỉ là dữ liệu giả định**, không phải báo cáo một lần CI thực tế. Mẫu này đủ thông tin để người khác bắt đầu điều tra mà không cần hỏi lại “chạy trên image nào?” hoặc “container có thực sự chết không?”.

## 9. Phân biệt startup failure với flaky integration test

Không phải mọi lỗi xảy ra “trước assertion” đều có cùng nguyên nhân.

| Dạng failure | Đặc điểm | Cách xử lý ưu tiên |
| --- | --- | --- |
| **Deterministic startup error** | Luôn lỗi với cùng image/config: thiếu env, file, schema, permission | Sửa image/command/config/migration; đừng che bằng retry. |
| **Readiness mismatch** | Process chạy khỏe nhưng Wait condition không thể đạt | Sửa readiness path/port/log regex và ngân sách timeout. |
| **Resource pressure** | Chỉ thất bại trên runner thiếu RAM/CPU/I/O, log khởi động chậm | Đo tài nguyên, điều chỉnh runner hoặc chia tải và timeout có cơ sở. |
| **Network/registry transient** | Pull image thỉnh thoảng timeout, DNS lỗi, rate limit | Kiểm tra registry/network, cache image, retry có giới hạn ở tầng thích hợp. |
| **Fixture/order dependence** | Chạy một mình xanh, chạy suite thì đỏ | Cô lập DB/cache/topic/key, cleanup và cấu hình parallelism. |
| **Asynchronous assertion timeout** | Broker ready nhưng dữ liệu consumer chưa xuất hiện | Chờ theo điều kiện với timeout, kiểm tra event ID, consumer group và logs. |

Việc thêm `withStartupAttempts(3)` hoặc rerun test có thể hữu ích cho một số lỗi hạ tầng thoáng qua nhưng **không phải thay thế chẩn đoán**. Retry quá nhiều có thể che lỗi deterministic, kéo dài pipeline và làm khó tính toán độ ổn định của suite. Khi có retry, lưu cả **lần thất bại đầu tiên**, thông báo số lần thử và nguyên nhân trước khi cho phép pass.

### 9.1. Khi nào nên dùng wait đến điều kiện thay vì ngủ cố định?

Với consumer bất đồng bộ sau khi container ready:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        Integer count = jdbc.queryForObject(
                "select count(*) from processed_events where event_id = ?",
                Integer.class,
                eventId
        );
        assertThat(count).isEqualTo(1);
    });
```

Đây là đoạn minh họa giả định đã cấu hình Awaitility, `JdbcTemplate`, bảng `processed_events` và `eventId`. Nó đợi **bằng chứng nghiệp vụ** thay vì `Thread.sleep(...)`. Khi hết timeout, cần lưu event ID, message metadata và consumer logs. Không nên điều chỉnh wait strategy của Kafka container nếu thật ra lỗi xảy ra sau startup, trong consumer.

## 10. Anti-patterns khiến startup khó chẩn đoán

1. **Bắt exception rồi bỏ qua.** Test báo xanh dù container không khởi động; không bao giờ nuốt `ContainerLaunchException` hoặc lỗi setup.
2. **Chỉ tăng timeout.** Nếu image sai hoặc readiness URL sai, chờ thêm chỉ làm CI chậm.
3. **Chỉ in dòng cuối của stack trace.** Mất `Caused by` chỉ ra Docker, SQL migration, network hoặc application.
4. **Gắn log consumer quá muộn.** Đăng ký sau khi `start()` thành công có thể bỏ lỡ log phát sinh ngay trước lúc tiến trình thoát.
5. **Giả định `container.isRunning()` là ready.** Running không bảo đảm port, API, schema hoặc broker metadata sẵn sàng.
6. **Hard-code host/port.** `localhost:5432`/`localhost:9092` có thể trỏ sai khi Testcontainers map cổng động hoặc chạy Docker host từ xa.
7. **Override wait strategy của container chuyên biệt mà không kiểm tra.** Làm mất điều kiện readiness hữu ích từ lớp container mặc định.
8. **Đổ log chứa secrets lên artifact công khai.** Thu thập bằng chứng phải đi cùng lọc dữ liệu và quyền truy cập phù hợp.
9. **Dựa vào container reuse hoặc fixture còn sót.** Một lần local xanh có thể chỉ nhờ state từ lần trước, không chứng minh khả năng start từ môi trường sạch.
10. **Gắn nhãn mọi lỗi “Testcontainers flaky”.** Phải có bằng chứng cụ thể về image, Docker host, process, readiness hay application trước khi phân loại.

## 11. Bài tập chẩn đoán theo từng tình huống

### Tình huống A — Container thoát trước khi sẵn sàng

CI hiển thị:

```text
Container startup failed
docker inspect: Status=exited, ExitCode=1
service.log: FATAL: missing mandatory configuration file
```

**Câu hỏi:** nên tăng timeout không? Bằng chứng cần lưu là gì?

**Gợi ý:** không. Đây là tiến trình lỗi cấu hình; kiểm tra image entrypoint, env/mount/path và quyền. Lưu image/version, exit code, dòng FATAL, config **đã che secrets** và exception chain. Sau khi sửa cấu hình, chạy lại từ container sạch.

### Tình huống B — Nginx phản hồi 200 nhưng Wait.forLogMessage timeout

Container vẫn running, `curl` tới mapped port trả `200`. Test chờ chuỗi `"Started application"` không hề có trong log image.

**Gợi ý:** đây là lỗi **wait strategy không phù hợp**. Chuyển sang HTTP readiness thực sự phản ánh tình trạng dịch vụ, hoặc sửa regex theo log ổn định. Đừng tăng timeout để đợi một chuỗi không tồn tại.

### Tình huống C — PostgreSQL ready nhưng migration thất bại

Log PostgreSQL ghi “ready to accept connections”; sau đó Spring báo `FlywayException: migration V13 failed`.

**Gợi ý:** container startup đã thành công. Giữ log Spring/Flyway, migration ID, DB image, schema snapshot phù hợp; kiểm tra SQL và trạng thái migration. Không quy lỗi cho Docker.

### Tình huống D — Kafka hoạt động local nhưng CI timeout

Kafka đã start trong container, producer mất kết nối sau khi bootstrap. CI dùng cấu hình bootstrap `localhost:9092` cố định.

**Gợi ý:** so sánh advertised listeners, host và mapped port, dùng `getBootstrapServers()`. Lưu broker logs, client exception chain, port mapping và profile CI; chỉ chạy lại sau khi sửa property để kiểm chứng.

### Tình huống E — Không còn container để chạy `docker logs`

Testcontainers dọn container ngay sau failure; runner CI kết thúc trước khi người khác truy cập.

**Gợi ý:** gắn log consumer trước `start()`; bắt lỗi setup bằng hook/lifecycle phù hợp; chụp `getLogs()` khi còn truy xuất được (best effort), đồng thời lưu JUnit/build output. Xuất các file đã qua redaction thành CI artifact với thời gian lưu rõ ràng. Không cần giữ container chạy vô hạn chỉ để có thể điều tra.

### Bài thực hành tổng hợp

Thiết kế một integration test có PostgreSQL Testcontainers và một service HTTP phụ trợ. Giả sử test khởi động lỗi ngẫu nhiên 1/20 lần trong CI. Viết một kế hoạch thu thập bằng chứng gồm: (1) log JUnit và exception chain; (2) tag/digest của hai image; (3) Docker container state và mapped port; (4) log PostgreSQL/HTTP theo timestamp; (5) thời gian từ start đến readiness; (6) Spring datasource/base URL đã che secrets; (7) CPU/memory/runner metadata. Sau đó phân loại failure thành **Docker/image**, **process**, **readiness**, **Spring wiring** hoặc **test assertion** trước khi đề xuất bất kỳ retry hay timeout nào.

## 12. Checklist khi nhận một báo cáo startup failure

- [ ] Đã xác định test class/method, CI job, commit và thời điểm lỗi.
- [ ] Đã đọc toàn bộ exception chain, biết lỗi xảy ra trước hay sau test body.
- [ ] Đã tách Docker discovery/image pull/create/start, readiness, Spring context và assertion.
- [ ] Đã có stdout/stderr container nếu container được tạo và log còn khả dụng.
- [ ] Đã ghi image version/digest, container exit code/trạng thái và port mapping khi có thể.
- [ ] Đã kiểm tra wait strategy phù hợp với phiên bản dịch vụ và đúng mapped port/endpoint.
- [ ] Đã kiểm tra resolved datasource/bootstrap/base URL thay vì giả định từ cấu hình mặc định.
- [ ] Đã giữ log ứng dụng, migration và correlation ID của lần chạy liên quan.
- [ ] Đã che secrets/dữ liệu nhạy cảm, thiết lập quyền đọc và retention của artifact.
- [ ] Đã thử tái hiện với cùng điều kiện và nêu được giả thuyết nguyên nhân cần kiểm chứng.
- [ ] Nếu thêm retry/timeout, đã có bằng chứng về startup chậm hoặc lỗi transient và vẫn lưu failure ban đầu.

## Kết luận

Chẩn đoán Testcontainers hiệu quả bắt đầu bằng việc **xác định đúng giai đoạn lỗi**, sau đó thu đúng nguồn log và thông tin môi trường. Container **running**, dịch vụ **ready**, Spring context **khởi tạo thành công** và nghiệp vụ **đúng theo assertion** là bốn mức bằng chứng khác nhau. Dùng `withLogConsumer` để quan sát sớm, `getLogs()` để chụp snapshot khi còn khả dụng, wait strategy tương ứng với tín hiệu readiness thật và bộ artifact CI có timestamp/correlation ID sẽ giúp một failure có thể tái hiện và sửa có căn cứ. Mọi bằng chứng cần được lưu an toàn, giới hạn secrets và đi kèm image/config/commit để không biến một lỗi kỹ thuật thành một lần thử lại vô nghĩa.
