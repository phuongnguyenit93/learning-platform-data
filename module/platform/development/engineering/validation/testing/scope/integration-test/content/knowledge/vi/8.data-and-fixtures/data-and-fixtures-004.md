# Sinh giá trị duy nhất cho nhiều test hoặc nhiều worker

Trong kiểm thử tích hợp, việc sử dụng cùng một giá trị như `customerId = "test-user"`, `orderId = 1` hoặc `idempotencyKey = "request-1"` có vẻ đơn giản khi chạy một bài test. Nhưng khi nhiều test, nhiều tiến trình JUnit hoặc nhiều CI worker cùng kết nối đến PostgreSQL, Redis, message broker hoặc hệ thống bên ngoài, các giá trị cố định dễ làm dữ liệu chồng lấn. Kết quả là test có thể xanh khi chạy một mình nhưng thất bại ngẫu nhiên khi chạy song song, hoặc tệ hơn: **test xanh nhờ vô tình đọc dữ liệu do một test khác tạo ra**.

Giải pháp không chỉ là gọi `UUID.randomUUID()` ở mọi chỗ. Cần thiết kế **phạm vi sở hữu dữ liệu**, tạo các khóa đủ duy nhất trong phạm vi đó, giữ những giá trị phải ổn định trong cùng kịch bản, kiểm tra ràng buộc ở database và có cách dọn tài nguyên đúng sau khi test kết thúc.

Bài thuộc chương **Dữ liệu và fixture** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Chúng ta sẽ thực hành thiết kế fixture để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers; đồng thời xem xét transaction, cleanup và cô lập dữ liệu để bộ test ổn định khi nhiều worker thực thi trong CI.

## 1. Vì sao dữ liệu trùng gây lỗi tích hợp?

Xét hai bài test cùng chạy trên một database kiểm thử:

- **Test A** tạo order với `externalReference = "IT-ORDER-1"` rồi xác minh order ở trạng thái `CREATED`.
- **Test B** tạo order cũng với `externalReference = "IT-ORDER-1"`, sau đó cập nhật nó sang `CANCELLED`.

Khi chạy tuần tự trên môi trường đã reset, cả hai có thể xanh. Khi chạy song song, nhiều kết quả xấu có thể xuất hiện: ràng buộc `UNIQUE` gây lỗi, một test đọc trạng thái của test khác hoặc lệnh cleanup của B xóa mất order của A.

```mermaid
sequenceDiagram
    participant A as Test A / Worker 1
    participant DB as Shared PostgreSQL
    participant B as Test B / Worker 2
    A->>DB: INSERT external_ref = IT-ORDER-1
    B->>DB: INSERT external_ref = IT-ORDER-1
    DB-->>B: Unique constraint violation
    A->>DB: SELECT external_ref = IT-ORDER-1
    DB-->>A: CREATED
    B->>DB: DELETE external_ref = IT-ORDER-1
    A->>DB: SELECT external_ref = IT-ORDER-1
    DB-->>A: Không tìm thấy
```

Sự cố có thể tồn tại cả khi từng test sử dụng một object Java riêng vì **tài nguyên dùng chung nằm ngoài bộ nhớ của test JVM**. Database, cache, topic/consumer group, thư mục hoặc tài khoản sandbox đều có thể trở thành điểm xung đột.

| Dạng trùng | Hậu quả có thể xảy ra | Dấu hiệu thường thấy |
|---|---|---|
| Business key/unique column trùng | `INSERT` lỗi, `UPSERT` cập nhật nhầm dữ liệu | Chỉ đỏ khi test chạy cùng nhau |
| Test dùng cùng ID truy vấn | Đọc bản ghi do test khác tạo | Test xanh nhưng assertion không phản ánh đúng request |
| Idempotency key trùng giữa các test | Request khác bị xem là retry của request cũ | API trả kết quả trước đó hoặc `409` bất ngờ |
| Redis/cache key trùng | TTL và giá trị bị ghi đè | Test fail không ổn định theo thời điểm |
| Topic/consumer group dùng chung | Message bị phân phối ngoài dự kiến hoặc offset thay đổi | Consumer không nhận event kỳ vọng |
| Tên file/object storage trùng | Ghi đè hoặc xóa dữ liệu của nhau | Artefact/file thiếu, checksum sai |
| Username/email giả trùng | Unique constraint, đăng nhập nhầm tài khoản | Môi trường staging chỉ lỗi khi có nhiều run |
| Cleanup theo tên cố định | Xóa dữ liệu thuộc worker khác | Test sau fail dù test hiện tại đã hoàn tất |

Để giải quyết, trước tiên phải phân biệt **duy nhất của giá trị** và **cô lập của tài nguyên**. Sinh một UUID cho order không ngăn hai test cùng xóa một topic Kafka, reset một bảng chung hoặc dùng cùng consumer group.

## 2. Ba khái niệm phải tách bạch

### 2.1. Unique identifier: giá trị đủ khó trùng

Một ID duy nhất được dùng để phân biệt dữ liệu giữa các test, worker hoặc lần chạy. Các lựa chọn thường gặp:

- **UUID ngẫu nhiên:** phù hợp cho entity ID, event ID, correlation ID, external reference.
- **ULID/UUID phiên bản có tính thời gian:** có thể hữu ích nếu hệ thống cần tính sắp xếp; vẫn phải dùng bộ sinh đúng chuẩn và kiểm tra kiểu lưu.
- **Bộ đếm kết hợp namespace:** dùng được nếu namespace mang tính duy nhất toàn phạm vi dùng chung và việc tăng bộ đếm được điều phối đúng.
- **ID do database sinh:** phù hợp cho khóa chính trong một database cụ thể; không tự trở thành ID toàn cục giữa các database hoặc job.
- **Mã có tiền tố test run/worker và hậu tố ngẫu nhiên:** hữu ích khi cần vừa tra log dễ dàng vừa giảm xác suất trùng.

**Không nên coi** tên test, tên worker, PID, timestamp millisecond hoặc một bộ đếm `AtomicLong` riêng trong một process là đủ duy nhất giữa nhiều máy/worker. Hai worker có thể chạy cùng test, cùng thời điểm hoặc cùng seed.

### 2.2. Isolation: giới hạn nơi test được phép tác động

Dữ liệu có ID khác nhau nhưng vẫn có thể xung đột nếu các test:

- Xóa toàn bộ bảng thay vì xóa bản ghi mình sở hữu.
- Dùng chung tên schema, tenant, cache namespace hay topic có cấu hình mutable.
- Dùng cùng user sandbox với quota, trạng thái hoặc lịch sử giao dịch chung.
- Làm thay đổi thời gian giả lập hoặc biến cấu hình toàn cục.
- Cùng sử dụng một subscriber đã giữ offset từ run trước.

Vì vậy, ngoài ID, cần chọn mức **cô lập tài nguyên** phù hợp: theo record, theo namespace, schema/database, topic/consumer group, container hoặc CI job.

### 2.3. Stable identity trong cùng một kịch bản

Không phải giá trị nào cũng phải sinh mới cho **mỗi request**. Trong bài test idempotency, hai request retry phải dùng **cùng một idempotency key**; trong bài test consumer xử lý duplicate, hai lần publish phải dùng **cùng một event ID**.

| Giá trị | Giữa các test/worker | Trong cùng kịch bản |
|---|---|---|
| `customerId` dùng để tạo fixture độc lập | Nên khác nhau | Giữ ổn định khi các bước cùng nói về một customer |
| `orderId` của order test | Nên khác nhau | Giữ nguyên khi đọc, cập nhật hoặc hủy cùng order |
| `correlationId` | Nên khác nhau cho những luồng độc lập | Dùng lại xuyên API, outbox, message và log của một luồng |
| `idempotencyKey` | Phải khác giữa các yêu cầu logic không liên quan | **Dùng lại** khi cố ý retry cùng yêu cầu |
| `eventId` | Khác giữa các sự kiện logic độc lập | **Dùng lại** khi mô phỏng delivery trùng |
| `consumerGroup` | Có thể cần tách giữa các worker test | Giữ ổn định trong vòng đời consumer thuộc test |

**Nguyên tắc:** tạo giá trị duy nhất ở thời điểm khai sinh **đối tượng hoặc luồng logic**, rồi truyền nguyên giá trị ấy tới các bước cần kiểm tra. Sinh UUID mới ngay trước mỗi lần gửi lại request sẽ biến bài test retry thành hai yêu cầu khác nhau, làm mất mục tiêu của bài kiểm thử.

## 3. Chọn phạm vi sinh giá trị duy nhất

Trong CI, một mô hình hữu ích có bốn tầng:

```mermaid
flowchart TD
    R["Test run / CI execution"] --> W1["Worker / shard 1"]
    R --> W2["Worker / shard 2"]
    W1 --> T1["Test invocation A"]
    W1 --> T2["Test invocation B"]
    W2 --> T3["Test invocation A ở worker khác"]
    T1 --> D1["Order / event / cache keys của A"]
    T2 --> D2["Order / event / cache keys của B"]
    T3 --> D3["Order / event / cache keys của A ở worker khác"]
```

Từng tầng có vai trò riêng:

| Phạm vi | Dùng để làm gì? | Nguồn giá trị |
|---|---|---|
| **Run** | Liên kết tài nguyên và log của một lần CI chạy | ID run do CI cấp, hoặc token sinh cho local run |
| **Worker/shard** | Phân biệt tiến trình/agent cùng chạy suite | ID worker/shard do orchestration cấp |
| **Test invocation** | Phân biệt từng lần gọi test, kể cả parameterized/repeated tests | UUID mới cho mỗi invocation |
| **Entity/operation** | Phân biệt dữ liệu bên trong test | UUID/sequence trong scope, hoặc ID do DB sinh |

Ví dụ cấu trúc tên dễ đọc:

```text
it_<run-prefix>_<worker-prefix>_<random-uuid>

Ví dụ:
it_285419_03_15f83413c30f4caaad6c3f54ef4c21c2
```

Trong đó `random-uuid` là một UUID tạo mới cho mỗi test invocation; `run-prefix` và `worker-prefix` giúp debug, **không phải nguồn bảo đảm duy nhất duy nhất**. Nếu ID worker bị cấu hình giống nhau ở hai CI job, phần ngẫu nhiên vẫn ngăn đa số va chạm. Nếu một hệ thống yêu cầu bảo đảm duy nhất tuyệt đối ở mức ứng dụng, vẫn phải có ràng buộc/điều phối ở nơi dữ liệu được lưu.

### 3.1. Mức duy nhất cần thiết tùy tài nguyên

Không phải mọi trường đều cần UUID:

- Primary key `UUID` có thể sinh một lần cho mỗi entity.
- Email giả có thể dạng `<scope>@example.test` để qua validation email.
- Redis key có thể dạng `it:<scope>:cart:<id>`.
- Tên database/schema có giới hạn ký tự và phải chỉ gồm ký tự hợp lệ.
- Kafka topic/consumer group có quy tắc đặt tên riêng, không mặc định dùng được mọi ký tự.
- File path phải chống trùng và không lấy input chưa kiểm soát làm đường dẫn.
- Correlation ID có thể giữ một UUID cho toàn bộ luồng dù nhiều event được phát, còn mỗi event có `eventId` riêng.

Cần xét giới hạn độ dài, encoding, chữ hoa/thường và cách chuẩn hóa. Ví dụ PostgreSQL giới hạn tên identifier thông thường ở 63 byte; một chuỗi UUID dài có thể hợp lệ khi là **giá trị cột** nhưng tên schema/table sinh ra quá dài sẽ bị cắt, tạo xung đột bất ngờ.

### 3.2. UUID có bảo đảm không bao giờ trùng?

UUID phiên bản 4 dùng phần lớn bit ngẫu nhiên nên xác suất hai giá trị trùng trong số lượng test thông thường cực nhỏ, nhưng **không phải chứng minh toán học rằng không thể trùng**. Với `n` UUID v4 được sinh độc lập, xác suất va chạm xấp xỉ theo bài toán sinh nhật:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2 \cdot 2^{122}}
\]

Công thức gần đúng hữu ích để hiểu tại sao UUID phù hợp trong nhiều tình huống; nó giả định bộ sinh ngẫu nhiên đủ tốt và các giá trị độc lập. Trong hệ thống thật, constraint của database, khóa tài nguyên hoặc retry có kiểm soát vẫn là hàng bảo vệ cuối cùng.

**Đừng dùng `Math.random()` hoặc số ngẫu nhiên quá ngắn cho ID cần độ tin cậy cao** chỉ vì test hiện tại chạy ít. Đặc biệt, rút UUID xuống 6–8 ký tự làm giảm đáng kể không gian giá trị khi nhiều worker chạy lâu dài.

## 4. Thiết kế FixtureScope tái sử dụng trong JUnit

Thay vì tạo string độc lập ở nhiều vị trí, có thể dùng một đối tượng `FixtureScope` đóng vai trò **ngữ cảnh định danh của một test invocation**. Nó cung cấp các giá trị ổn định trong test và giúp người đọc biết dữ liệu thuộc scope nào.

Ví dụ Java sử dụng API có sẵn từ JDK:

```java
import java.util.Locale;
import java.util.UUID;

public final class FixtureScope {

    private final String namespace;
    private final UUID eventId;

    private FixtureScope(String namespace, UUID eventId) {
        this.namespace = namespace;
        this.eventId = eventId;
    }

    public static FixtureScope create() {
        String run = safePrefix(System.getenv("TEST_RUN_ID"), "local");
        String worker = safePrefix(System.getenv("TEST_WORKER_ID"), "dev");
        String nonce = UUID.randomUUID()
                .toString()
                .replace("-", "");

        // "it_" + 8 + "_" + 8 + "_" + 32 => tối đa 53 ký tự ASCII.
        String namespace = "it_" + run + "_" + worker + "_" + nonce;

        return new FixtureScope(namespace, UUID.randomUUID());
    }

    private static String safePrefix(String value, String fallback) {
        if (value == null || value.isBlank()) {
            return fallback;
        }

        String clean = value.toLowerCase(Locale.ROOT)
                .replaceAll("[^a-z0-9]", "");

        if (clean.isEmpty()) {
            return fallback;
        }

        return clean.substring(0, Math.min(clean.length(), 8));
    }

    public String namespace() {
        return namespace;
    }

    public String customerId() {
        return namespace + "_cust";
    }

    public String idempotencyKey() {
        return namespace + "_idem";
    }

    public UUID eventId() {
        return eventId;
    }

    public String redisKey(String logicalName) {
        // logicalName là hằng số của test, không phải đầu vào tùy ý.
        return "it:" + namespace + ":" + logicalName;
    }

    public String testEmail() {
        return namespace + "@example.test";
    }
}
```

**Đặc tính cần chú ý:**

- `create()` được gọi **mỗi test invocation**, nên có nonce mới ngay cả khi cùng tên test chạy trên hai worker.
- `TEST_RUN_ID` và `TEST_WORKER_ID` là biến môi trường minh họa; tên thực tế phải được pipeline cấp tương ứng. Nếu không có, fallback vẫn an toàn ở mức xác suất va chạm nhờ UUID mới.
- `namespace` đã chuẩn hóa thành ký tự ASCII chữ thường, số và gạch dưới, giúp dùng làm prefix/giá trị định danh thuận tiện.
- `customerId()`, `idempotencyKey()` và `eventId()` trả **cùng giá trị mỗi khi gọi trên cùng object**.
- `redisKey()` bổ sung tên mục đích để một test có thể sở hữu nhiều key mà vẫn biết phạm vi.
- `@example.test` là domain dành cho ví dụ/test, tránh dùng email cá nhân thật.

Scope này là mẫu tổ chức code, không phải quy ước áp đặt cho mọi hệ thống. Nếu ID bị giới hạn ngắn hơn, hãy tách **mã hiển thị để debug** khỏi **giá trị ngẫu nhiên dài lưu ở cột riêng**, hoặc dùng dạng UUID native thay vì ghép chuỗi quá dài.

### 4.1. Khởi tạo scope tại đúng vòng đời

Với JUnit Jupiter:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class FixtureScopeExampleTest {

    private FixtureScope scope;

    @BeforeEach
    void createIndependentFixtureScope() {
        scope = FixtureScope.create();
    }

    @Test
    void firstScenario() {
        String key = scope.idempotencyKey();
        // Toàn bộ các bước của scenario dùng cùng key.
    }

    @Test
    void secondScenario() {
        String key = scope.idempotencyKey();
        // Key của test này khác firstScenario.
    }
}
```

Ở vòng đời JUnit Jupiter mặc định (test instance được tạo cho từng method), field `scope` là instance field. Nếu dùng `@TestInstance(PER_CLASS)` hoặc cấu hình chạy song song trên cùng instance, **không nên dùng một field mutable chia sẻ** mà thiếu cơ chế cô lập. Có thể tạo `FixtureScope` thành biến cục bộ trong mỗi method hoặc quản lý qua extension/parameter resolver có vòng đời phù hợp.

Với parameterized/repeated tests, `@BeforeEach` cũng chạy cho từng invocation nên không dựa vào tên method làm ID duy nhất. Khi test có nhiều lần lặp, nên ghi `scope.namespace()` vào thông tin chẩn đoán để biết lần nào thất bại.

### 4.2. Khi cần giá trị ngẫu nhiên nhưng kết quả phải tái lập

Dữ liệu thử nghiệm có thể gồm hai phần:

1. **Định danh duy nhất của invocation:** UUID/namespace riêng để tránh collision giữa worker.
2. **Dữ liệu nghiệp vụ sinh theo seed cố định:** số lượng, danh sách mặt hàng, thứ tự thao tác được sinh từ `Random(seed)` để tái lập bug.

Ví dụ:

```java
long seed = 20261212L;
var generator = new java.util.Random(seed);
int quantity = 1 + generator.nextInt(5);

FixtureScope scope = FixtureScope.create();
String customerId = scope.customerId();

// Log cả seed và scope khi test lỗi:
// seed giúp tái lập dữ liệu, scope giúp tìm state/log của invocation.
```

Dùng seed cố định **không bảo đảm ID duy nhất giữa worker** nếu chính ID cũng được sinh từ bộ PRNG có cùng seed. Tách định danh độc lập và dữ liệu có thể tái lập sẽ giúp vừa tránh va chạm vừa dễ điều tra lỗi.

## 5. Ví dụ tích hợp thật: JUnit, Spring TestContext và PostgreSQL Testcontainers

Giả sử ứng dụng Spring Boot cung cấp `POST /api/orders`, nhận `customerId` và danh sách mặt hàng, đồng thời hỗ trợ header `Idempotency-Key`. Hệ thống lưu PostgreSQL và có `OrderRepository.countByIdempotencyKey(String)` để test xác minh số order được tạo.

Một bài integration test cần chứng minh hai request có **cùng idempotency key trong một test** không tạo hai đơn; cùng lúc, mọi test/worker khác dùng key riêng.

Dependency Gradle điển hình với bộ phiên bản Spring Boot/Testcontainers tương thích:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    // Cần PostgreSQL JDBC driver ở test runtime,
    // ứng dụng có JPA/JDBC repository và migration tương ứng.
}
```

Ví dụ test:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class OrderIdempotencyIT {

    @Container
    static final PostgreSQLContainer<?> db =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository orders;

    @Test
    void retryWithSameKey_createsOnlyOneOrder() throws Exception {
        FixtureScope scope = FixtureScope.create();

        String json = """
            {
              "customerId": "%s",
              "items": [{"sku":"book-01","quantity":2}]
            }
            """.formatted(scope.customerId());

        mvc.perform(post("/api/orders")
                    .header("Idempotency-Key", scope.idempotencyKey())
                    .header("X-Correlation-ID", scope.namespace())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json))
                .andExpect(status().isCreated());

        // Giữ nguyên key và body: đây là retry của CÙNG yêu cầu.
        mvc.perform(post("/api/orders")
                    .header("Idempotency-Key", scope.idempotencyKey())
                    .header("X-Correlation-ID", scope.namespace())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json))
                .andExpect(status().is2xxSuccessful());

        assertThat(
            orders.countByIdempotencyKey(scope.idempotencyKey())
        ).isEqualTo(1L);
    }
}
```

Ví dụ giả định contract quy định retry cùng key sau yêu cầu thành công trả mã 2xx và không tạo order mới. Một API khác có thể trả mã khác theo contract; assertion phải điều chỉnh theo đặc tả thực tế. Các class `OrderRepository`, DTO/controller và migration phải có trong ứng dụng. Test còn phải cấu hình security/adapters khác nếu ứng dụng yêu cầu.

Điều được xác minh là **hành vi API → service → PostgreSQL thật**, không chỉ việc method `save()` được gọi. `MockMvc` kiểm stack MVC trong cùng JVM; nó không chứng minh TLS/reverse proxy hay network HTTP ngoài JVM.

### 5.1. PostgreSQL riêng không thay thế ràng buộc duy nhất

Nếu nhiều request đồng thời cùng một idempotency key, việc kiểm tra “chưa tồn tại” rồi `INSERT` không có khóa có thể bị race condition:

```text
Request A: SELECT key K -> chưa có
Request B: SELECT key K -> chưa có
Request A: INSERT K
Request B: INSERT K
```

Do đó database nên có ràng buộc phù hợp với invariant, ví dụ uniqueness theo tenant và idempotency key:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    customer_id VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(120) NOT NULL,
    status VARCHAR(30) NOT NULL,
    CONSTRAINT uq_order_idempotency
        UNIQUE (tenant_id, idempotency_key)
);
```

Đây là schema minh họa. App thực tế cần quyết định miền hợp lệ, thời hạn và semantics của idempotency key, kể cả xử lý **cùng key nhưng request body khác**. Ràng buộc `UNIQUE` giúp chặn hai row cùng khóa, nhưng **tự nó không hoàn tất logic trả cùng response hoặc xử lý concurrency**. Service cần quản lý transaction và phản hồi theo contract.

Để kiểm concurrency thật, thêm bài test hai request đi qua hai transaction độc lập, được điều phối để chạy chồng nhau và khẳng định chỉ một order được tạo. Không dựa vào `@Transactional` trên test method để mô phỏng hai transaction riêng nếu framework đang cho cả hai chạy cùng một transaction trong cùng thread.

## 6. Fixture duy nhất khác với dữ liệu hoàn toàn độc lập

Mỗi test dùng `customerId` riêng là bước tốt, nhưng còn nhiều dạng state có thể tác động qua lại:

| State | Một ID unique có đủ không? | Giải pháp khi chạy song song |
|---|---|---|
| Order row ở database | Thường đủ nếu các query/cleanup chỉ dùng đúng scope | Unique key + query theo scope + constraint |
| Bảng chứa sequence/aggregate toàn cục | Chưa đủ nếu assertion dựa `COUNT(*)` hoặc thứ tự ID | Query có điều kiện, tách schema nếu kiểm aggregate toàn cục |
| Redis key/value | Đủ nếu mọi key có prefix riêng và không có `FLUSHDB` | `it:<scope>:...`, TTL và delete theo key |
| Kafka topic | Chưa đủ khi test đổi retention/ACL hoặc subscription shared | Topic riêng theo suite/worker khi cần, event ID để lọc |
| Kafka consumer group | Không đủ nếu nhiều consumer test giành partition/offset | Group ID riêng hoặc điều phối một consumer có scope |
| RabbitMQ queue | Message có event ID khác vẫn chung routing/ack | Queue/binding riêng hoặc topology được điều phối |
| S3/object storage | Object key riêng thường đủ cho GET/PUT | Prefix theo run, tránh xóa cả bucket |
| Payment sandbox | Key unique chưa ngăn đụng quota hoặc account state | Account/merchant test riêng, stub cho regression |
| Global config/feature flag | ID entity không cô lập config | Namespace cấu hình hoặc tách environment/job |

**Nguyên tắc chọn mức cô lập:** nếu chỉ cần phân biệt record và truy vấn, ID duy nhất thường đủ. Nếu bài test thay đổi cấu hình hoặc xóa trạng thái dùng chung, cần resource riêng hoặc cơ chế đồng bộ phù hợp.

### 6.1. Không suy ra cô lập từ `@Transactional`

Spring TestContext cho phép `@Transactional` trên test method để rollback một số thay đổi sau test. Nhưng rollback chỉ áp dụng trong phạm vi transaction mà test điều khiển:

- HTTP server thật với `webEnvironment = RANDOM_PORT` xử lý request ở thread/transaction khác.
- Consumer Kafka/RabbitMQ xử lý bất đồng bộ và commit riêng.
- Service có transaction `REQUIRES_NEW`.
- Redis, HTTP dependency hoặc broker đã nhận side effect không bị DB rollback thu hồi.

Nếu mục tiêu là kiểm hành vi **sau commit**, hãy để transaction nghiệp vụ commit thật rồi đọc ở transaction phù hợp. Phải dọn state bằng cách khác hoặc cấp phát database/schema riêng. Không được cho rằng UUID riêng giải quyết tất cả vấn đề transaction.

### 6.2. Query theo scope thay vì đếm cả bảng

Ví dụ có hai worker ghi vào một bảng `orders`:

```sql
-- Dễ nhiễu khi database chung còn dữ liệu test khác.
SELECT COUNT(*) FROM orders;

-- Kiểm đúng bản ghi do test hiện tại sở hữu.
SELECT COUNT(*)
FROM orders
WHERE tenant_id = :test_tenant
  AND idempotency_key = :test_request_key;
```

Cách truy vấn theo scope giúp assertion phản ánh request mình kiểm. Tuy nhiên, nếu mục tiêu nghiệp vụ là “không tạo order nào ngoài phạm vi”, cần thiết kế môi trường cô lập đủ mạnh để có thể đo chính xác trạng thái trước/sau mà không bị noise của worker khác.

## 7. Sinh giá trị duy nhất cho messaging

Messaging có ít nhất bốn định danh có ý nghĩa khác nhau:

1. **`eventId`:** nhận diện một sự kiện logic, dùng để khử trùng lặp.
2. **`correlationId`:** liên kết các message/request cùng một luồng nghiệp vụ.
3. **`message key / routing key`:** ảnh hưởng phân vùng hoặc tuyến nhận; không nhất thiết luôn unique.
4. **`consumer group / queue name`:** quyết định thành phần tiêu thụ và offset, có thể cần cô lập ở cấp suite.

Ví dụ event fixture:

```json
{
  "eventId": "3d0ff9b5-25bd-4a37-b03c-518fecc133e8",
  "correlationId": "it_run12_worker2_83dc4ec2a30c4e2fa6f85c2a73e2d2fa",
  "orderId": "99b9d8a4-5bdd-4f80-862c-b76f02c7b94e",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "quantity": 2
}
```

Đây là dữ liệu minh họa; trong test thực tế, `eventId` và `correlationId` phải được sinh cho invocation tương ứng, không cố định theo ví dụ.

### 7.1. Cố ý giữ cùng event ID khi kiểm duplicate

```java
FixtureScope scope = FixtureScope.create();

UUID eventId = scope.eventId();
String correlationId = scope.namespace();

OrderCreated event = new OrderCreated(
        eventId, correlationId, orderId, 2
);

publisher.publish(event);
publisher.publish(event); // Cố ý phát lại CÙNG logical event.

// Chờ consumer xử lý rồi assert chỉ có một reservation.
// Không tạo eventId mới trước publish lần thứ hai.
```

Khi thử một **sự kiện mới** cho cùng order (ví dụ `OrderCancelled` sau `OrderCreated`), cần tạo `eventId` mới và giữ `correlationId` liên kết luồng nếu contract yêu cầu. Nếu dùng cùng event ID cho hai sự kiện khác nhau, cơ chế dedup có thể loại nhầm một sự kiện hợp lệ.

### 7.2. Quan sát dữ liệu bất đồng bộ phải có giới hạn

Test không nên `Thread.sleep(5000)` rồi giả định message đã tới. Sử dụng Awaitility hoặc cơ chế polling theo trạng thái nghiệp vụ:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() ->
        assertThat(
            reservationRepository.countByEventId(eventId)
        ).isEqualTo(1L)
    );
```

Ví dụ cần dependency Awaitility và repository có method tương ứng. Timeout phải được điều chỉnh bằng đo đạc CI, không mặc định 15 giây là chuẩn.

**Một điểm tinh tế:** assertion “không xuất hiện event nào” khó chứng minh trong hệ thống async bằng một lần đọc. Với negative test, cần quy ước khoảng quan sát hữu hạn, hoàn thành xử lý/flush phù hợp, scope theo event ID và tránh kết luận chỉ từ một thời điểm ngay sau khi gửi.

### 7.3. Consumer group riêng chưa đủ trong mọi topology

Với Kafka, mỗi consumer group thường nhận luồng record của topic riêng theo group. Nếu hai test dùng **hai group khác nhau trên cùng topic**, mỗi group có thể đọc **cả record của test kia**. Group ID riêng tránh tranh chấp offset giữa các group nhưng **không tự lọc dữ liệu theo test**.

Các lựa chọn đúng tùy mục tiêu:

- Topic riêng theo run/worker/test suite nếu thay đổi topology hoặc cần cách ly mạnh.
- Topic chung nhưng consumer/filter/assertion theo `correlationId`/`eventId` và quản lý offset rõ.
- Không tạo topic mới cho từng method một cách vô điều kiện nếu broker có quota, chi phí admin hoặc cleanup khó.
- Nếu test thiết kế routing/partition, key phải phản ánh logic routing đang kiểm; không ép mọi message key thành UUID chỉ để “độc nhất”.

Với RabbitMQ, queue và binding có semantics khác consumer group Kafka; cần kiểm topology phù hợp, không dùng chung một chiến lược đặt tên cho mọi broker.

## 8. Giá trị duy nhất cho Redis, file, S3 và dịch vụ ngoài

### 8.1. Redis/cache

Ví dụ một cache key được scope hóa:

```java
FixtureScope scope = FixtureScope.create();
String cartKey = scope.redisKey("cart");
String sessionKey = scope.redisKey("session");

// Mỗi test sở hữu key riêng; cleanup chỉ xóa key của test:
redisTemplate.delete(cartKey);
redisTemplate.delete(sessionKey);
```

Nếu TTL là điều cần kiểm thử, **không** dọn key trước khi assertion TTL hoàn tất. Sau đó mới cleanup. Không dùng `FLUSHALL` hay `FLUSHDB` trên Redis dùng chung với worker khác.

### 8.2. File và object storage

Một key có thể bao gồm run, worker, invocation và tên file:

```text
integration-tests/<run>/<worker>/<test-nonce>/invoice.json
integration-tests/<run>/<worker>/<test-nonce>/receipt.pdf
```

Khi cấp phát key, ưu tiên mã do test tạo, kiểm độ dài và ký tự phù hợp với storage API; không dùng trực tiếp filename do input ngoài điều khiển để tạo đường dẫn không kiểm soát. Cleanup chỉ xóa prefix/objects của invocation hoặc run đang sở hữu.

### 8.3. External sandbox

Cùng `idempotencyKey` khác nhau vẫn không giải quyết hết rủi ro khi nhiều worker dùng chung merchant account, quota hoặc trạng thái sandbox. Với các bài regression về response `429`/`503`, timeout, invalid JSON, ưu tiên HTTP stub có kiểm soát. Với bài compatibility thực sự cần sandbox, dùng test account/namespace riêng theo chính sách provider và tránh gửi giao dịch hoặc email thật.

**Không giả lập uniqueness của hệ thống ngoài:** nếu nhà cung cấp giới hạn request ID tối đa 32 ký tự, một namespace dài 60 ký tự là dữ liệu không hợp lệ. Hãy sinh ID theo contract của provider (ví dụ UUID rút gọn trong miền cho phép nếu xác suất va chạm chấp nhận được), đồng thời lưu mapping giữa mã ngắn và scope đầy đủ để debug.

## 9. Cleanup an toàn khi nhiều worker cùng dùng tài nguyên

Sinh ID riêng mới là một nửa giải pháp. Nửa còn lại là **xác định tài nguyên nào thuộc worker/test để dọn đúng**.

### 9.1. Gắn ownership vào fixture

Có thể lưu thêm `test_run_id`, `test_owner` hoặc `correlation_id` vào dữ liệu kiểm thử nếu schema/contract hỗ trợ. Khi không muốn thay schema production, dùng business key/external reference độc nhất, database/schema riêng hoặc một bảng metadata test trong môi trường dành riêng cho kiểm thử.

Ví dụ cleanup SQL theo khóa sở hữu:

```sql
-- Chỉ xóa đúng order và các dữ liệu phụ thuộc thuộc scope X.
DELETE FROM order_items
WHERE order_id IN (
    SELECT id FROM orders WHERE idempotency_key = :key
);

DELETE FROM orders
WHERE idempotency_key = :key;
```

Ví dụ này giả định bảng và khóa ngoại tương ứng, chỉ minh họa thứ tự xóa. Trong schema thực tế, cần xác định đầy đủ foreign key, outbox, payment state và transaction của cleanup. Nếu dùng multi-tenant, điều kiện phải gồm `tenant_id` để tránh tác động tenant khác.

**Không chạy `DELETE FROM orders` không có `WHERE` hoặc `TRUNCATE` trên database dùng chung** vì có thể xóa dữ liệu worker khác. Reset toàn bảng chỉ phù hợp khi tài nguyên đã được cấp riêng và không có người khác sử dụng.

### 9.2. Cleanup sau khi tác vụ bất đồng bộ kết thúc

Nếu test phát event rồi lập tức xóa order, consumer có thể xử lý sau cleanup và báo “không tìm thấy order”. Đó là lỗi do vòng đời fixture, không nhất thiết là bug của hệ thống.

Trình tự nên là:

1. Tạo fixture với scope và ID riêng.
2. Thực thi request/event.
3. Chờ trạng thái cuối hoặc điều kiện lỗi đã được ghi nhận.
4. Assert kết quả bằng ID/correlation ID của test.
5. Dọn các resource test sở hữu theo đúng thứ tự phụ thuộc.
6. Kiểm có lỗi cleanup nào cần báo và lưu log đủ để chẩn đoán.

Đừng để cleanup exception che mất assertion failure ban đầu. Với tài nguyên tạm thời theo CI job, có thể hủy container/database cả job sau khi đã thu đủ log, miễn không có test khác còn đang dùng.

### 9.3. Test bị hủy giữa chừng thì sao?

`@AfterEach` hoặc `finally` không chắc chạy nếu process bị kill, runner mất kết nối hoặc pipeline bị hủy cứng. Với shared sandbox/cluster, cần cơ chế ngoài test để dọn tài nguyên mồ côi:

- Tạo prefix chứa run ID và timestamp/expiry metadata nếu hệ thống hỗ trợ.
- Có job/TTL/janitor dọn các namespace/record đã quá hạn và không còn được sở hữu.
- Bảo đảm chỉ dọn tài nguyên gắn nhãn test, không dọn dữ liệu production.
- Thu report/log trước khi hủy resource nếu còn khả năng.
- Hạn chế quota tài nguyên mà test được phép tạo để tránh tích lũy không kiểm soát.

Không coi kết thúc test thành công là bằng chứng mọi side effect ngoài DB đã được xóa.

## 10. Khi nào cần schema hoặc container riêng thay vì ID riêng?

| Tình huống | Cấp cô lập nên cân nhắc | Lý do |
|---|---|---|
| Chỉ kiểm CRUD với record độc lập | ID riêng trong cùng DB test | Nhanh, assertion theo scope |
| Kiểm unique constraint trên một bộ dữ liệu nhỏ | ID riêng + constraint thật | Bắt race/constraint trong DB engine |
| Test thay đổi migration hoặc schema | Database/schema riêng theo job/suite | Tránh thay DDL khi worker khác đang chạy |
| Test dùng `TRUNCATE` hoặc reset global sequence | Database/container riêng | Tránh xóa state của worker khác |
| Test tạo/xóa topic, DLQ, ACL | Broker namespace/topic/queue riêng | Tách cấu hình và state messaging |
| Test nhiều consumer độc lập trên cùng topic | Consumer group/offset policy riêng, có thể topic riêng | Kiểm soát ai nhận event của ai |
| Test nâng phiên bản DB/broker hoặc fault injection | Container/service riêng | Không làm gián đoạn test khác |
| Test triển khai nhiều service và network | Environment/namespace tạm thời | Kiểm deployment với state và version rõ ràng |

Một Testcontainers `PostgreSQLContainer` riêng theo lớp có thể tạo isolation đủ tốt cho lớp đó. Tuy nhiên, nếu nhiều method trong lớp dùng cùng `@Container static`, dữ liệu vẫn được chia sẻ giữa các method. Chọn fixture và cleanup phù hợp trước khi bật JUnit parallel execution.

### 10.1. Vòng đời Spring TestContext và container

Spring TestContext có thể cache application context giữa các lớp có cấu hình tương thích. Container `@Container static` do JUnit Jupiter quản lý thường dừng sau vòng đời class. Nếu một context được cache vẫn tham chiếu đến datasource của container đã dừng, class tiếp theo có thể lỗi kết nối.

Vì vậy phải đảm bảo vòng đời container **phù hợp** vòng đời context, hoặc quản lý việc tạo lại context khi cần. Dùng container cấp suite/singleton đòi hỏi reset dữ liệu và shutdown rõ ràng; không tăng tốc CI bằng cách reuse container mà bỏ qua ownership của fixture.

## 11. Tổ chức song song JUnit và nhiều CI worker

Một bài test có thể chạy song song ở nhiều tầng:

- **Trong một JVM:** JUnit chạy nhiều method/class song song.
- **Nhiều JVM/fork:** build tool chạy nhiều tiến trình.
- **Nhiều shard/CI worker:** pipeline chia suite để chạy trên nhiều runner.
- **Nhiều pipeline đồng thời:** hai PR hoặc hai lượt CI dùng chung staging/broker/sandbox.

Một `static AtomicLong` giúp tạo số khác nhau **trong một JVM**, nhưng bộ đếm khởi đầu lại ở mỗi fork/runner. Một ID run do CI cấp có thể giống nhau giữa các shard cùng workflow. Vì vậy nên kết hợp **scope theo run/worker** để dễ chẩn đoán với **nonce đủ mạnh theo invocation** để tránh trùng.

### 11.1. Cấp biến môi trường cho worker

Một pipeline có thể truyền các biến minh họa:

```text
TEST_RUN_ID = <ID của lần pipeline>
TEST_WORKER_ID = <ID shard hoặc worker>
```

Các giá trị phải được tạo hoặc map từ hệ thống CI đang dùng; không gõ cố định `TEST_WORKER_ID=1` cho mọi worker. Khi không được cấp, helper `FixtureScope` vẫn có UUID ngẫu nhiên để phân biệt invocation.

Nếu cần xác định tài nguyên **cấp run** (ví dụ database hoặc topic được tạo một lần rồi chia cho mọi method), có thể tạo một resource name dựa vào run ID, nhưng phải tránh việc hai pipeline độc lập trùng run ID từ những hệ thống CI khác nhau. Có thể thêm namespace của dự án/repository và một token cấp phát riêng cho run.

### 11.2. Không thay điều phối đồng thời bằng random ID

Hai bài test dùng order khác nhau nhưng cùng tác động vào một bảng thống kê tồn kho cho **cùng SKU** vẫn có thể tranh khóa hoặc làm thay đổi tổng tồn. Lúc này cần:

- Tạo SKU/stock item riêng cho từng test nếu nghiệp vụ cho phép.
- Hoặc chạy bài kiểm concurrency có điều phối, chấp nhận tranh chấp như điều kiện thử nghiệm.
- Hoặc cô lập database/schema/tenant.
- Hoặc giới hạn song song cho nhóm test thật sự phải dùng shared global state.

Không tự tăng retry/timeouts khi lỗi phát sinh do test cùng sửa tài nguyên chung. Random ID không sửa được mọi race condition.

## 12. Thiết kế một ma trận test kiểm tính độc lập của fixture

| ID | Tình huống | Assertion cần chứng minh |
|---|---|---|
| F01 | Hai invocation tạo `FixtureScope` | Namespace và business key khác nhau |
| F02 | Cùng scope gọi `idempotencyKey()` hai lần | Giá trị giống nhau |
| F03 | Hai worker chạy cùng một test | Không trùng record/key; query theo scope riêng |
| F04 | Request bị retry với cùng key | Chỉ có một kết quả nghiệp vụ theo contract |
| F05 | Hai event khác nhau cùng correlation ID | Event ID khác nhau, trace cùng luồng |
| F06 | Cùng event được publish hai lần | Consumer chỉ tạo một side effect nếu có cam kết idempotency |
| F07 | Hai test cùng Redis instance | Key/TTL/cleanup của test A không ảnh hưởng B |
| F08 | Hai test dùng cùng Kafka topic | Consumer chỉ assert event thuộc scope của mình; group/offset có chiến lược rõ |
| F09 | Worker A cleanup khi worker B vẫn chạy | Chỉ dữ liệu A bị xóa |
| F10 | Test bị fail trước cleanup | Có cơ chế dọn cuối job/TTL cho resource mồ côi |
| F11 | Chạy lặp hoặc parameterized test | Mỗi invocation có nonce mới, có thông tin trace |
| F12 | Nâng tính song song từ 1 lên nhiều worker | Kết quả nghiệp vụ tương đương, không tăng flaky do collision |

Các test F01–F02 có thể là unit test cho helper; F03–F12 là **điều kiện thiết kế và kiểm chứng tích hợp**. Không cần biến tất cả thành một bài E2E nặng. Kiểm trực tiếp ranh giới gây rủi ro sẽ cho tín hiệu chính xác và dễ chẩn đoán hơn.

### 12.1. Test song song có chủ đích

Khi muốn chứng minh hệ thống chịu hai request đồng thời cùng key, test phải **cố ý dùng chung** idempotency key, tạo hai tác vụ thật và điều phối điểm bắt đầu. Đó là trường hợp ngoại lệ được xác định rõ, không phải lỗi fixture.

Trong trường hợp muốn kiểm hai người dùng độc lập đặt hàng, phải tạo hai customer ID và hai request key riêng. Nếu cả hai cùng kiểm stock của một SKU, cần quyết định đang kiểm tính đúng khi cạnh tranh tồn kho hay muốn tránh tương tác giữa test. Việc này phải thể hiện trong tên và Given–When–Then của test.

## 13. Các lỗi thiết kế fixture thường gặp

| Sai lầm | Điều gì xảy ra | Cách khắc phục |
|---|---|---|
| `System.currentTimeMillis()` làm ID duy nhất | Hai worker có thể tạo cùng millisecond | UUID/nonce mạnh và scope phù hợp |
| Sử dụng cùng `Random(seed)` để tạo ID trên mọi worker | Sinh ra cùng dãy dữ liệu | Seed cho dữ liệu tái lập, nonce độc lập cho ID |
| Chỉ dùng method name | Cùng test chạy ở nhiều runner trùng tên | Kèm run/worker + invocation UUID |
| Rút UUID quá ngắn | Xác suất va chạm tăng khi nhiều invocation | Giữ đủ entropy hoặc dùng UUID đầy đủ |
| Tạo key mới cho mỗi lần retry trong bài idempotency | Không còn kiểm đúng hành vi retry | Giữ cùng key cho cùng yêu cầu logic |
| Dùng chung event ID cho hai sự kiện khác nhau | Consumer bỏ nhầm sự kiện | Mỗi logical event có ID riêng; duplicate giữ ID |
| `SELECT COUNT(*)` trên bảng shared | Assertion phụ thuộc dữ liệu ngoài test | Query theo key/tenant/correlation scope |
| `DELETE`/`TRUNCATE` không giới hạn trên DB chung | Xóa dữ liệu worker khác | Cleanup theo ownership hoặc resource riêng |
| Coi Kafka group riêng là lọc được dữ liệu test | Vẫn đọc record của test khác trong topic | Correlation filter/offset hoặc topic riêng |
| Tạo namespace mới nhưng vẫn dùng cache key cố định | Cache tiếp tục va chạm | Scope trên toàn bộ resource stateful |
| Đợi async bằng sleep cố định rồi cleanup | Consumer xử lý sau khi fixture bị xóa | Await trạng thái cuối, cleanup sau |
| Chỉ tạo ID mà không log phạm vi | Khó biết dữ liệu lỗi thuộc worker/run nào | Ghi ID/correlation an toàn vào test report |
| Không dọn khi job bị hủy | Resource test mồ côi tích lũy | TTL/janitor theo owner và run |
| Dùng tài khoản sandbox chung cho mọi case | Quota/state bên ngoài gây nhiễu | Stub cho regression, sandbox account có kiểm soát |

## 14. Bài tập thực hành: fixture cho nhiều worker

**Bối cảnh:** ứng dụng Spring Boot có API tạo đơn và lưu vào PostgreSQL. Sau commit, hệ thống gửi `OrderCreated` đến Kafka; consumer kho tạo bản ghi reservation. CI có bốn worker, mỗi worker chạy cùng một nhóm integration test trên tài nguyên database/broker dùng chung.

### Yêu cầu

1. Thiết kế `FixtureScope` cho mỗi invocation sao cho hai worker gọi cùng một tên test vẫn có dữ liệu khác nhau.
2. Tạo `customerId`, `idempotencyKey`, `orderId`, `eventId` và `correlationId` với vòng đời hợp lý.
3. Viết một case retry API hai lần dùng cùng idempotency key và khẳng định chỉ một order.
4. Viết một case duplicate event dùng cùng event ID hai lần và khẳng định một reservation.
5. Cấu hình consumer group/topic hoặc event filter để tránh nhận kết quả của worker khác.
6. Thiết kế cleanup theo ownership sao cho một worker không xóa dữ liệu worker khác.

### Lời giải gợi ý: bảng định danh

| Định danh | Sinh lúc nào? | Khi nào tái sử dụng? |
|---|---|---|
| `runId` | Đầu CI run | Mọi worker thuộc cùng run |
| `workerId` | Khi cấp CI worker/shard | Các invocation trong worker |
| `scopeId` | Đầu từng test invocation | Mọi bước của test đó |
| `customerId` | Khi dựng customer fixture | Các request nói về cùng customer |
| `idempotencyKey` | Khi tạo logical request | Mọi lần retry cùng request |
| `orderId` | Khi DB tạo order hoặc khi fixture chuẩn bị | Đọc, cập nhật, publish cho cùng order |
| `eventId` | Khi tạo một logical event | Các delivery trùng của event đó |
| `correlationId` | Khi bắt đầu một luồng nghiệp vụ | API → service → outbox → broker → consumer |

**Câu hỏi phản biện:** Nếu mỗi test đã dùng UUID khác nhau nhưng vẫn có lỗi khi chạy song song, tài nguyên nào khác đang được chia sẻ? Hãy kiểm database cleanup, Kafka group, topic, cache, stock SKU, global sequence và sandbox account trước khi kết luận bộ sinh UUID có vấn đề.

### 14.1. Một tiêu chí hoàn thành đo được

Chạy một suite nhỏ gồm case tạo đơn, retry và duplicate event ở cấu hình một worker, rồi tăng lên nhiều worker và chạy lặp đủ để phát hiện nhiễu. Ghi lại:

- Tỷ lệ thất bại không tái lập được.
- Có hay không unique constraint collision ngoài các ca chủ đích.
- Có bài test nào đọc/xóa dữ liệu worker khác không.
- Có event/consumer nhận nhầm dữ liệu hoặc trượt timeout không.
- Thời gian chạy và thời gian cleanup tài nguyên.

Số lần chạy lặp cần do nhóm chọn theo chi phí và độ quan trọng; việc chạy lại nhiều lần **không chứng minh hệ thống hoàn toàn không có race condition**. Một lỗi concurrency chỉ xuất hiện ở tải hoặc timing khác vẫn cần kiểm thử có điều phối riêng.

## 15. Checklist trước khi đưa fixture vào CI song song

- [ ] Đã xác định resource nào được chia sẻ giữa method, class, process, worker và CI run.
- [ ] Có scope ID mới cho mỗi test invocation, đủ khó trùng trong toàn phạm vi chia sẻ.
- [ ] Các business key, email, cache key, file key và event ID có chính sách riêng.
- [ ] Giá trị cần giữ ổn định khi retry/duplicate được tạo một lần và dùng lại đúng chỗ.
- [ ] Có constraint thực tại database cho uniqueness/idempotency quan trọng.
- [ ] Assertion query theo ownership thay vì phụ thuộc trạng thái toàn cục.
- [ ] Consumer group/topic/routing/offset được cấu hình phù hợp với mô hình chia sẻ broker.
- [ ] Test không xóa/reset tài nguyên worker khác; cleanup có thứ tự và phạm vi rõ ràng.
- [ ] Các side effect async kết thúc hoặc được đồng bộ trước khi cleanup.
- [ ] Test biết giới hạn rollback của `@Transactional` và xác minh committed state khi cần.
- [ ] Tên resource tuân thủ ký tự/độ dài của database, broker, file store hoặc provider.
- [ ] Test report có scope/correlation ID đủ để tìm dữ liệu và log, không lộ secret.
- [ ] CI có cách dọn dữ liệu/tài nguyên mồ côi khi test bị cancel.
- [ ] Đã thử chạy song song nhiều worker, không chỉ chạy từng bài riêng lẻ.

## Kết luận

**Sinh giá trị duy nhất** là nền tảng để nhiều integration test hoặc nhiều CI worker cùng chạy mà không đọc, ghi hoặc dọn nhầm dữ liệu của nhau. Một giải pháp tốt kết hợp định danh theo **run → worker → invocation → entity**, UUID/nonce đủ mạnh, và các khóa nghiệp vụ được giữ ổn định trong những tình huống cố ý retry hoặc duplicate. Tuy nhiên, **uniqueness không thay thế isolation**: vẫn cần chọn đúng phạm vi database, schema, topic, consumer group, cache và cleanup, kiểm transaction/side effect thực và để constraint của hệ thống bảo vệ các invariant quan trọng. Khi những quy tắc này được đưa vào fixture helper, JUnit/Spring TestContext và Testcontainers, bộ test sẽ đáng tin hơn ngay cả khi tăng số worker và chạy thường xuyên trong CI.
