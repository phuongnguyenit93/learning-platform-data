# Điều tra test chỉ thất bại trên CI hoặc khi chạy toàn suite

> **Chương:** Chẩn đoán và bảo trì  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Phạm vi:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt bốn biểu hiện: test **đỏ cả khi chạy riêng**, **chỉ đỏ khi chạy toàn suite**, **chỉ đỏ trên CI**, hoặc **đỏ ngẫu nhiên**; không gọi mọi vấn đề là flaky.
2. Lập kế hoạch **tái hiện có kiểm soát** theo thứ tự test, mức song song, Spring ApplicationContext, database/container lifecycle, JDK/OS/image, seed, timezone và tài nguyên.
3. Thu thập bằng chứng tại đúng ranh giới: **JUnit result và root cause, HTTP response, transaction đã commit, PostgreSQL queries/locks, Testcontainers logs, Docker daemon, Kafka consumer checkpoint, Hikari connection metrics, executor state**.
4. Điều tra test-order dependency, dữ liệu fixture rò rỉ, static singleton, ThreadLocal, mock/stub chưa reset, transaction khác thread và Spring TestContext cache.
5. Phát hiện khác biệt giữa **Docker API reachable**, **container start**, **dependency ready**, **migration đúng** và **business assertions đúng**.
6. Chẩn đoán failure liên quan **parallel tests, resource saturation, race condition, eventual consistency, timeout, network, randomness và clock** mà không bỏ qua unexpected errors.
7. Viết **JUnit Jupiter + Spring Boot + PostgreSQL Testcontainers** kiểm thử có namespace độc lập, state readback, timeout hữu hạn, cleanup an toàn và diagnostics có thể tái hiện trên CI.
8. Phân loại **FAIL_TEST / FAIL_INFRA / FAIL_SETUP / INCONCLUSIVE / NOT_RUN** và đưa ra sửa chữa, phòng ngừa, regression test, báo cáo sự cố thay vì chỉ retry.

## 1. Vì sao test chạy riêng PASS nhưng full suite FAIL?

Giả sử một test kiểm tra API tạo đơn giữ hàng:

~~~text
ReservationApiIT.reserveTwoItems()
    POST /v1/reservations
    → Spring MVC
    → ReservationService @Transactional
    → JDBC/PostgreSQL Testcontainers
    → Assert HTTP 201 + một reservation + stock giảm 2
~~~

Khi chạy riêng:

~~~text
ReservationApiIT.reserveTwoItems()   PASS
~~~

Nhưng chạy cùng các bài khác:

~~~text
InventoryConcurrencyIT.oversellGuard()    PASS
ReservationApiIT.reserveTwoItems()        FAIL
Expected stock=3, actual=1
~~~

Hoặc trên máy local:

~~~text
./gradlew integrationTest  → PASS
~~~

Trên CI:

~~~text
./gradlew integrationTest  → FAIL
org.postgresql.util.PSQLException:
  Connection refused
~~~

**Hai hiện tượng này không có cùng nguyên nhân mặc định.**

Một test chỉ fail khi chạy cùng bài khác có thể phụ thuộc vào **dữ liệu, context, cache, mocks, global properties, ports, scheduler, test order hoặc một background worker**. Một test chỉ fail trên CI có thể do **Docker daemon, mapped port, container image, architecture, credential, CPU/RAM, timezone, JDK, Gradle task, database migration** hoặc do một race chỉ bộc lộ khi CI chậm.

Điều tra tốt bắt đầu bằng **bằng chứng phân loại**, không bắt đầu bằng sửa assertion hoặc tăng Thread.sleep.

### 1.1. Bốn nhóm triệu chứng cần tách

| Triệu chứng | Ví dụ | Giả thuyết ưu tiên, chưa phải kết luận |
|---|---|---|
| **FAIL khi chạy riêng** | Cùng input luôn trả HTTP 500 | Bug logic/fixture/config của test hoặc app |
| **PASS riêng, FAIL cùng suite** | Duplicate rows sau một test trước | Shared state, test order, context/DB/cache leakage |
| **PASS local, FAIL CI** | No Docker environment, timeout | Runtime/network/images/credentials/resources hoặc race |
| **Lúc PASS lúc FAIL** | Một lần 3 rows, lần khác 2 | Nondeterminism, concurrency, async readiness, random/time |

Một lỗi có thể thuộc **nhiều nhóm**: full suite cùng chạy song song trên CI làm cạn Hikari pool, nên local chạy riêng PASS và CI full suite FAIL. Không cố áp một nhãn duy nhất trước khi thu thập dữ kiện.

### 1.2. Trọng tâm không phải sửa test xanh mà là xác định lớp hỏng

~~~mermaid
flowchart TD
    A[CI/full suite failure] --> B{Test có thực sự được chạy?}
    B -->|Không| X[NOT_RUN / build discovery]
    B -->|Có| C{Docker/dependency khởi động?}
    C -->|Không| D[INFRA / setup / image / network]
    C -->|Có| E{App/context/migration sẵn sàng?}
    E -->|Không| F[Spring wiring / migration / configuration]
    E -->|Có| G{Business invariant sai?}
    G -->|Có| H[Application bug hoặc test isolation]
    G -->|Không rõ| I[Async / timeout / incomplete evidence]
    H --> J[Controlled reproduction + smallest failing set]
    I --> J
    J --> K[Root cause + regression evidence]
~~~

Một pipeline đỏ vì **PostgreSQL không pull được image** chưa cho biết code reserve đúng hay sai; một pipeline đỏ vì **hai reservations trùng requestId đã commit** là bằng chứng mạnh về lỗi dữ liệu nếu container/migration và fixture được xác minh.

### 1.3. Từ điển thuật ngữ để tránh chẩn đoán sai

- **Flaky test:** cùng code/input/thực chất môi trường nhưng kết quả thay đổi ngoài mong đợi; có thể do race, async, external dependency hoặc môi trường không ổn định.
- **Order-dependent test:** kết quả của B phụ thuộc A có chạy trước hay không; đó là lỗi isolation hoặc dependency chưa được mô tả.
- **Environment-dependent test:** yêu cầu cấu hình hạ tầng mà local và CI khác nhau, hoặc setup không được kiểm soát.
- **Shared-state leak:** test để lại DB rows, Redis keys, Kafka offsets, static state, Spring beans, mocks hoặc background tasks tác động sang test khác.
- **Timeout/unknown outcome:** người gọi hết thời gian chờ, không đủ cơ sở biết operation ngoài process đã commit hay chưa.
- **Regression:** contract/business invariant bị phá; không được gắn nhãn flaky chỉ vì rerun đôi khi PASS.

## 2. Quy tắc vàng: giữ nguyên lỗi trước khi thay đổi môi trường

### 2.1. Thứ cần ghi ngay khi nhìn thấy failure

~~~text
run_id / CI job URL / commit SHA
test suite, class, method, parameterized case
test execution status: failed / skipped / not discovered
full exception class and root cause
first failure timestamp and duration
runner OS + architecture
Java/Gradle/Spring/Testcontainers versions
Docker daemon version; image references/digests
Spring active profiles and migration version
JUnit parallel execution and Gradle forks
tenant/testRunId/requestId and random seed (test-safe)
observed HTTP status/body-code and DB invariant values
~~~

**Không** lưu token, Authorization header, database password, Docker TLS private key, raw user PII hoặc toàn bộ environment dump. Thông tin cần để tái hiện phải là **test-safe evidence**.

### 2.2. Giữ first failure, không chỉ báo cáo rerun xanh

Một lần:

~~~text
Run 1: FAIL (reservation count 2, expected 1)
Run 2: PASS
Run 3: PASS
~~~

không chứng minh lỗi đã biến mất. Nó có thể là race xảy ra 1/100 lần. Lưu **run ID, fixture IDs, seed, runtime, selected tests, root exception, DB readback** của lần fail. Không update assertion expected thành 2 chỉ vì thấy trong log.

### 2.3. Không thay nhiều biến cùng lúc

Nếu cùng lúc tắt JUnit parallelism, nâng Java, đổi PostgreSQL image, tăng timeout và thêm @DirtiesContext rồi test PASS, ta không biết điều gì đã sửa. Một quy trình tốt dùng **controlled experiments**: mỗi lần thay một trục có lý do, so sánh số lần FAIL/PASS và giữ nguyên evidence.

### 2.4. Định nghĩa outcome của một phép tái hiện

| Outcome | Ý nghĩa | Việc tiếp theo |
|---|---|---|
| REPRODUCED | Cùng fingerprint lỗi xuất hiện | Thu nhỏ tập tests/interleaving |
| NOT_REPRODUCED | Chưa xuất hiện trong số lượt thử | Không kết luận hết lỗi; thay trục/quan sát |
| DIFFERENT_FAILURE | Xuất hiện lỗi khác | Phân loại độc lập, không trộn fingerprints |
| BLOCKED_INFRA | Không chạy được test do Docker/registry | Xử lý runtime trước khi suy nghiệp vụ |
| INCONCLUSIVE | Async operation còn UNKNOWN hoặc runner bị kill | Reconcile/thu thêm bằng chứng |

**Fingerprint của lỗi** nên gồm boundary + exception/error code + invariant sai, không phải exact stack trace line numbers vì line numbers thay sau refactor.

## 3. Ma trận tái hiện: thay đúng một chiều mỗi lần

### 3.1. Một bảng thực nghiệm điển hình

| Chế độ | Chạy riêng | Cùng class | Full suite | Parallel | Runner |
|---|---|---|---|---|---|
| R1 | PASS | — | — | OFF | Local |
| R2 | — | FAIL | — | OFF | Local |
| R3 | — | — | FAIL | OFF | Local |
| R4 | — | — | FAIL ngẫu nhiên | ON | Local |
| R5 | PASS | — | — | OFF | CI |
| R6 | — | — | FAIL | ON | CI |

Từ ma trận:

- Nếu R1 PASS, R2 FAIL, nghi state giữa methods trong class.
- Nếu R2 PASS, R3 FAIL, nghi chia sẻ context/fixtures với class khác.
- Nếu parallel OFF PASS, ON FAIL, nghi shared mutable state, pool/locks/port hoặc race.
- Nếu CI chạy riêng cũng FAIL, tập trung runtime/config/image/network hoặc behavior phụ thuộc OS/clock.
- Nếu full suite FAIL cả sequential, test order và shared state có thể quan trọng hơn saturation.

Đừng dùng ma trận như chứng minh nhân quả tự động; nó **giúp thu hẹp giả thuyết**.

### 3.2. Những biến nên cố định trước khi rerun

- **Commit SHA, test sources, migration SQL**.
- **Image/digest** PostgreSQL/Kafka/Redis, Java/Gradle dependency lock.
- **Test input/seed**, fixture initial rows.
- **JVM timezone/locale, feature flags**, active Spring profile.
- **JUnit order/parallel settings**, Gradle maxParallelForks.
- **Container topology**, Docker endpoint, network/ports.
- **CPU/RAM quotas** hoặc ít nhất ghi resource metrics để giải thích sai lệch.

Nếu không cố định được một biến (ví dụ CI runner image bị cập nhật), **ghi lại biến đó** và báo giới hạn reproducibility.

### 3.3. Chạy một method, cả class và toàn suite

Ví dụ Gradle nếu tests nằm trong task **integrationTest** đã được cấu hình:

~~~bash
./gradlew integrationTest \
    --tests "example.integration.ReservationApiIT.reserveTwoItems"

./gradlew integrationTest \
    --tests "example.integration.ReservationApiIT"

./gradlew integrationTest
~~~

Tên package/test chỉ là ví dụ; **integrationTest không có sẵn trong mọi project**, và cách filter parameterized tests có thể phụ thuộc JUnit/Gradle version. Khi thực hành, dùng đúng task mà project đã cấu hình, xác nhận test discovery lớn hơn 0.

### 3.4. Giảm parallelism theo từng tầng

Tối thiểu có ba tầng cần đo:

~~~text
Gradle test tasks / forks
  → JUnit classes/methods parallelism
    → ExecutorService / async workers bên trong từng test
~~~

Ví dụ Gradle Kotlin DSL khi task đã có:

~~~kotlin
tasks.named<Test>("integrationTest") {
    useJUnitPlatform()
    maxParallelForks = 1
}
~~~

Và JUnit platform properties dành riêng cho một phép kiểm tra:

~~~properties
junit.jupiter.execution.parallel.enabled=false
~~~

**maxParallelForks=1 không tắt ExecutorService tự tạo trong test.** Ngược lại, JUnit parallel OFF không bảo đảm mọi async consumer/Kafka worker đã dừng trước test kế tiếp. Cần xác định nơi thực sự phát sinh concurrency.

### 3.5. Random order dùng để phát hiện coupling, không phải fix

JUnit Jupiter:

~~~java
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.TestMethodOrder;

@TestMethodOrder(MethodOrderer.Random.class)
class OrderSensitivityIT {
    // Các test methods phải độc lập với thứ tự thực thi.
}
~~~

Nếu cần tái hiện chính xác, ghi lại random seed và thứ tự test thực tế bằng JUnit extension/test execution report theo phiên bản JUnit đang sử dụng. Một test chỉ PASS khi A trước B có thể bị che bằng **@Order**, nhưng đó không phải lời giải của lỗi fixture/leakage.

### 3.6. Khi một phép thử không tái hiện

Giữ nguyên fingerprint và mở rộng quan sát:

~~~text
Current evidence:
  CI full suite parallel: 3 FAIL / 10 runs
  local one test sequential: 0 FAIL / 50 runs

Hypothesis:
  parallel collision or resource pressure

Next experiment:
  same CI runner, same image, full suite sequential
  measure total active DB connections
~~~

**Không** kết luận “test đã ổn” từ 50 lần xanh nếu điều kiện để bug xảy ra (song song, shared context, connection limit) đã bị loại khỏi phép thử.

## 4. Thu nhỏ tập lỗi: từ full suite về cặp A → B

### 4.1. Tìm test gây ảnh hưởng (polluter) và test bị ảnh hưởng (victim)

Giả sử:

~~~text
Full suite:
  A = CacheInvalidationIT
  B = ReservationApiIT
  C = BillingIT
  D = InventoryIT

B chạy riêng: PASS
A rồi B: FAIL
C rồi B: PASS
D rồi B: PASS
~~~

Điều này gợi ý A **để lại một trạng thái** mà B không tự tạo/clean:

- A thay đổi static Clock/Locale/System property.
- A ghi Redis key dùng chung.
- A tạo reservation row với tenant/SKU chung.
- A thay behavior của fake HTTP server rồi không reset.
- A làm dirty một Spring bean có mutable state; context được cache qua B.

**Không tự động đổ lỗi cho A:** B cũng sai khi giả định shared state sạch mà không khai báo/thiết lập fixture cần thiết.

### 4.2. Thu nhỏ tập bằng chia đôi, nhưng giữ thứ tự

Với full suite nhiều trăm classes:

1. Xác định victim B và cách reproduce FAIL.
2. Chạy **một nhóm tests trước B**, giữ B sau cùng.
3. Chia nhóm polluters làm hai, chạy mỗi nhóm + B theo cùng ordering.
4. Tiếp tục cho tới khi còn vài classes.
5. Nếu một class không đủ, thử **tương tác của nhiều tests** hoặc race giữa chúng.
6. Ghi lại minimal reproduction, không chỉ ghi “full suite fails”.

Chia đôi giả định một polluter gây lỗi khá độc lập. Nếu bug chỉ xuất hiện khi **hai tests cùng chạy song song** hoặc khi tài nguyên đạt ngưỡng, việc thu nhỏ sequential có thể làm lỗi biến mất. Khi đó phải giữ **điều kiện đồng thời/tải** cùng với tập tests.

### 4.3. Chạy nhiều lần với seed cố định

Một test randomized:

~~~java
long seed = 734291L;
java.util.Random random = new java.util.Random(seed);
int quantity = 1 + random.nextInt(4);
~~~

Nếu chạy CI sinh seed từ clock mà không ghi, rerun khó tái hiện. Khi fail, lưu **seed, test inputs, iteration index, outcomes**. Khi đã có một interleaving gây lỗi, cố gắng biến nó thành **test có latch/barrier/hook xác định**.

### 4.4. Lưu đồ điều tra sau khi tìm cặp A → B

~~~mermaid
flowchart TD
    A[Test B fails after A] --> S{B uses external/shared state?}
    S -->|DB/Redis/Kafka/S3| D[Compare fixture IDs + cleanup]
    S -->|Static/system props| P[Inspect global mutation/restore]
    S -->|Spring beans/context| C[Context cache, mocks, @DirtiesContext]
    S -->|Background tasks| T[Termination/checkpoint]
    D --> V[Reproduce B in fresh namespace]
    P --> V
    C --> V
    T --> V
    V --> F[Fix root cause + regression test]
~~~

**Cơ sở kết luận:** khi A không còn làm rò state hoặc B đã seed/cleanup đúng scope, **A → B** PASS mà không phải dựa vào ngủ chờ hoặc thay thứ tự execution.

## 5. Bảng nguyên nhân và loại bằng chứng nên thu

| Lớp lỗi | Dấu hiệu điển hình | Bằng chứng quyết định | Cách xử lý đúng |
|---|---|---|---|
| **Fixture leakage** | Row count phụ thuộc class chạy trước | Query theo tenant/testRunId, teardown trace | Seed riêng và cleanup đúng owner |
| **Spring context cache** | Bean config/mock từ class trước ảnh hưởng class sau | Context identity, test configuration differences | Cô lập context/config, reset state hoặc evict có chủ đích |
| **Container lifecycle** | Class sau connection refused vào port cũ | Container start/stop và JDBC URL | Đồng bộ lifecycle với context |
| **Shared static/ThreadLocal** | Full suite thất bại theo thứ tự | State trước/sau test; clear/remove | Không chia sẻ mutable global, restore trong finally |
| **JUnit/Gradle parallelism** | Sequential PASS, parallel FAIL | Thread dump, pool/locks, per-task outcomes | Fix shared state/correctness hoặc capacity |
| **Docker/registry** | No valid Docker, unauthorized pull | Docker API vs registry error | Sửa đúng runtime/credential |
| **DNS/mapped port** | Docker daemon OK, JDBC refused | Host/port từ JVM và Docker | Dynamic endpoint, correct topology |
| **Async race** | Consumer chưa apply khi assert | Event IDs, offset/checkpoint, terminal state | Bounded polling/await progress |
| **Clock/locale/randomness** | Fail ở CI timezone/seed khác | Input/locale/timezone/seed | Inject Clock, normalize business input |
| **Resource starvation** | Hikari timeout/OOM ở full suite | Pool metrics, memory, connection counts | Tăng capacity hoặc giảm concurrency |
| **Genuine regression** | Invariant sai ngay cả trong environment sạch | Response ↔ persisted rows, conservation | Sửa production code, giữ regression test |
| **Test not run** | Build xanh nhưng không có XML/cases | Test discovery/task/report counters | Sửa task/gate, báo NOT_RUN |

Nên đi từ **nguyên nhân gần nhất có thể chứng minh** (root exception, operation boundary) đến **nguyên nhân hệ thống** (vì sao sai config, vì sao leak/overlap), tránh sửa lỗi bề mặt và bỏ qua lỗi nguồn.

## 6. Spring TestContext cache: ApplicationContext không phải fixture sạch

### 6.1. Spring có thể tái sử dụng context giữa các test classes

Spring TestContext cache ApplicationContext theo các thành phần cấu hình (ví dụ class cấu hình, profiles, test property sources, context customizers). Hai classes có cấu hình tương đương có thể dùng **cùng một context sống qua nhiều test methods/classes**:

~~~text
InventoryApiIT
  → ApplicationContext #42
     → DataSource/Hikari pool
     → CacheManager
     → Stateful test bean?

ReservationApiIT
  → ApplicationContext #42 (cache hit)
     → Reuses same DataSource and singleton beans
~~~

Việc cache context **không có nghĩa Spring reset toàn bộ dữ liệu bên trong singleton hoặc database** giữa các test. Một bean mutable được thay đổi trong A có thể ảnh hưởng B.

### 6.2. Minh họa singleton mutable state gây order dependence

~~~java
@Component
class PricingOverrides {
    private final java.util.concurrent.ConcurrentHashMap<String, Integer>
        overrides = new java.util.concurrent.ConcurrentHashMap<>();

    void override(String sku, int cents) {
        overrides.put(sku, cents);
    }

    int price(String sku) {
        return overrides.getOrDefault(sku, 500);
    }

    void clear() {
        overrides.clear();
    }
}
~~~

Hai tests dùng context chung:

~~~java
@SpringBootTest
class PricingOverrideIT {
    @Autowired PricingOverrides prices;

    @Test
    void addsPromotion() {
        prices.override("SKU-SHARED", 100);
        assertEquals(100, prices.price("SKU-SHARED"));
        // Quên restore.
    }
}

@SpringBootTest
class CheckoutPriceIT {
    @Autowired PricingOverrides prices;

    @Test
    void usesStandardPrice() {
        assertEquals(500, prices.price("SKU-SHARED"));
        // PASS chạy riêng; FAIL khi chạy sau addsPromotion.
    }
}
~~~

Giải pháp tốt hơn: **test phải seed trạng thái mong đợi** và cleanup các overrides thuộc mình, hoặc thiết kế pricing service stateless. Nếu dùng singleton mutable của hệ thống thật, xác định chính sách reset có phạm vi rõ; không trông chờ context cache vô tình được evict.

### 6.3. @DirtiesContext: công cụ có giá, không phải thuốc chữa mọi lỗi

~~~java
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class PricingOverrideIT {
    // ...
}
~~~

Annotation này báo Spring **evict/đóng context** sau class tương ứng (theo lifecycle/test configuration). Nó có thể hữu ích khi test **cố ý thay đổi ApplicationContext** mà không thể restore an toàn.

Nhưng:

- Nó **không rollback committed PostgreSQL rows**.
- Nó **không xóa Redis keys, Kafka messages hoặc S3 objects**.
- Nó **không dừng mọi external worker** nếu worker nằm ngoài context hoặc chưa được quản lý đúng.
- Nó khiến full suite tốn thời gian khởi động lại context.
- Lạm dụng che nguyên nhân fixture không độc lập.

**Không thêm @DirtiesContext lên mọi class** chỉ vì một test full suite đang đỏ. Hãy chứng minh bean/context state nào bị ảnh hưởng.

### 6.4. Static fields và Spring ContextCache không cùng phạm vi

Static Java state tồn tại theo **classloader/JVM**, không tự reset bởi Spring context eviction. Ví dụ:

~~~java
class FeatureSwitch {
    static volatile boolean simplifiedPricing;
}

@Test
void enableForScenario() {
    FeatureSwitch.simplifiedPricing = true;
}
~~~

Thêm @DirtiesContext không bảo đảm static flag trở về false. Nên tránh mutable static test state hoặc restore trong finally và không cho tests parallel dùng cùng global flag.

### 6.5. Spring test mocks/stubs và reset lifecycle

Một test có thể thay behavior của mock:

~~~java
when(externalClient.quote(any()))
    .thenReturn(new Quote(100));
~~~

Nếu mock là bean trong cached context, cần biết cơ chế **mock reset** do framework hoặc test infrastructure cấu hình. Các phiên bản Spring Boot/Spring Framework có cơ chế test mock annotations khác nhau; không tự suy rằng mọi mock được reset hoặc không reset trong mọi phiên bản.

Khi fail:

1. Xác nhận mock nằm ở đúng context/test class.
2. Kiểm tra reset mode/extension đang thực thi.
3. Xác nhận mock server state có được dọn không.
4. Không dùng verifyNoMoreInteractions như cách “reset state”.
5. Nếu cần, tách scenario riêng hoặc reset đúng stub/interaction boundary.

### 6.6. Test property sources và feature flags

Spring **@ActiveProfiles**, **@TestPropertySource**, **@DynamicPropertySource** và context customizers ảnh hưởng context cache key. Nhưng thay **System.setProperty** toàn JVM giữa tests có thể khiến code ngoài context đọc giá trị khác, bất kể Spring cache.

Nếu test cần một feature flag khác biệt, ưu tiên:

- Cấu hình test property cố định cho context riêng.
- Bean/test configuration riêng có scope rõ.
- Parameter injection vào domain service.
- Restore global setting trong finally nếu không thể tránh, và không chạy song song cùng global state.

Không thay một property dùng chung sau context initialization rồi mặc định Spring tự refresh mọi bean đã đọc property trước đó.

## 7. Testcontainers lifecycle và Spring context: URL cũ sau khi container dừng

### 7.1. Lỗi rất đặc trưng khi chạy full suite

~~~text
Class A:
  @Container static PostgreSQLContainer A starts
  @DynamicPropertySource registers JDBC URL A
  Spring ApplicationContext C starts with DataSource to A

Class A finishes:
  JUnit Testcontainers extension stops A
  Spring TestContext may keep C cached

Class B:
  reuses C (when cache configuration permits)
  JDBC DataSource still points to A's stopped port
  → Connection refused
~~~

Việc có xảy ra reuse hay không phụ thuộc context cache keys và dynamic-property source; sơ đồ này là một **failure mode phải kiểm chứng bằng logs/context identity**, không phải khẳng định mọi class với container riêng luôn dùng chung context.

### 7.2. Cách đọc đúng lifecycle từ logs

Ghi:

~~~text
testClass
Spring context identity (test-safe)
Docker container ID (short)
container start timestamp
container stop timestamp
JDBC host + mapped port (không password)
first failed connection timestamp
~~~

Một lỗi:

~~~text
05:00:00 Postgres container A started on mapped port 32791
05:02:00 Postgres container A stopped
05:02:02 Class B DataSource connects to port 32791
05:02:02 Connection refused
~~~

là bằng chứng mạnh cho lifecycle mismatch. Không thử tăng Hikari timeout trước khi sửa container ownership.

### 7.3. Các chiến lược hợp lệ

| Chiến lược | Khi phù hợp | Rủi ro cần quản lý |
|---|---|---|
| Container per class + context per class | Isolation mạnh, suite nhỏ | Startup cost |
| Shared container theo lifecycle test suite | Nhiều classes cùng DB/container | Fixture namespace/cleanup |
| Spring Boot Testcontainers integration | Đưa connection details qua cơ chế Spring tương thích | Cần lifecycle cùng context và version hợp lệ |
| @DirtiesContext có chủ đích | Context gắn với resource đã thay/stopped | Tăng runtime và không cleanup DB |
| Database/schema per test run | Shared daemon/container nhưng data riêng | Migrations/quotas/cleanup |

Không có một chiến lược duy nhất cho mọi dự án. Quan trọng là **DataSource không trỏ vào container đã dừng**, và tests không chia sẻ dữ liệu ngoài ý muốn.

### 7.4. Dynamic port không được cache thành literal bất biến

Sai:

~~~properties
spring.datasource.url=jdbc:postgresql://localhost:5432/testdb
~~~

Đúng theo lifecycle Testcontainers trong một test context:

~~~java
@DynamicPropertySource
static void datasource(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url",
        postgres::getJdbcUrl);
    registry.add("spring.datasource.username",
        postgres::getUsername);
    registry.add("spring.datasource.password",
        postgres::getPassword);
}
~~~

Code này giả định biến static **postgres** được tạo/khởi động đúng lifecycle. Nó giúp tránh hardcode port nhưng **không tự giải quyết** chuyện một cached context sống lâu hơn container của nó.

### 7.5. Docker CLI hoạt động nhưng Testcontainers vẫn không khởi động

Các kiểm tra có thứ tự:

1. Job JVM đang chạy ở host hay trong job container?
2. Docker daemon endpoint/Unix socket/TLS từ JVM có truy cập được?
3. Registry image pull có quyền và platform tương thích?
4. Resource reaper/helper containers có được phép khởi động/kết nối?
5. Mapped host/port do daemon publish có routable từ JVM?
6. PostgreSQL có sẵn sàng xử lý queries và migrations chưa?

**docker --version** chứng minh CLI tồn tại; không chứng minh Docker daemon, Testcontainers hoặc PostgreSQL JDBC hoạt động.

## 8. Database fixture leakage: lỗi phổ biến nhất trong integration suite

### 8.1. Test A và B cùng dùng tenant/SKU tĩnh

~~~text
Initial shared table:
  inventory_stock(tenant=TEST, sku=SKU-1, available=5)

Test A:
  reserve 2 → available=3
  INSERT reservation A
  no teardown

Test B (expects stock=5):
  reserve 2 → available=1
  assert available=3 → FAIL
~~~

Nếu chỉ chạy B trong database trống, B PASS. Khi chạy full suite A → B, B FAIL. Lỗi có thể nằm ở A **không cleanup**, ở B **không tự seed dữ liệu cần thiết**, hoặc cả hai.

### 8.2. Một fixture tốt phải có ownership và phạm vi riêng

~~~java
record ReservationFixture(
    String tenantId,
    String sku,
    int initialStock
) {}

ReservationFixture newFixture() {
    return new ReservationFixture(
        "tenant-it-" + UUID.randomUUID(),
        "sku-it-" + UUID.randomUUID(),
        5
    );
}
~~~

**Tenant + SKU + requestId** cần được dùng nhất quán trong request, SQL setup và assertions. Không tạo UUID mới trong lúc query readback rồi vô tình đọc scope khác.

### 8.3. Schema thật với constraint để lộ lỗi

Trong PostgreSQL migration của project minh họa:

~~~sql
CREATE TABLE inventory_stock (
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    request_id UUID NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(30) NOT NULL,
    CONSTRAINT uq_reservations_tenant_request
        UNIQUE (tenant_id, request_id),
    FOREIGN KEY (tenant_id, sku)
        REFERENCES inventory_stock(tenant_id, sku)
);
~~~

Test phải chạy trên **PostgreSQL thật** nếu muốn xác minh unique constraints, isolation và locking; thay bằng H2 khi CI không có Docker không chứng minh tương đương behavior.

### 8.4. Setup và cleanup có chủ đích

~~~java
private String tenant;
private String sku;

@BeforeEach
void seedOwnInventory() {
    tenant = "tenant-it-" + UUID.randomUUID();
    sku = "sku-it-" + UUID.randomUUID();

    jdbc.update(
        """
        INSERT INTO inventory_stock(
            tenant_id, sku, available, version
        ) VALUES (?, ?, 5, 0)
        """, tenant, sku
    );
}

@AfterEach
void deleteOnlyOwnedData() {
    if (tenant == null) return;

    jdbc.update(
        "DELETE FROM reservations WHERE tenant_id = ?", tenant
    );
    jdbc.update(
        "DELETE FROM inventory_stock WHERE tenant_id = ?", tenant
    );
}
~~~

**Giả định:** test không có writer còn chạy khi @AfterEach bắt đầu, PostgreSQL connection đã sẵn sàng và các JDBC writes được commit ngoài test-managed transaction. Nếu có async writer chưa dừng hoặc foreign key từ outbox/inbox, cần dọn đúng thứ tự và sở hữu tương ứng, không xóa row mà background worker còn sử dụng.

### 8.5. Readback query phải cùng tenant/SKU/request ID

Sai:

~~~sql
SELECT COUNT(*) FROM reservations;
~~~

Khi chạy nhiều tests, count bị nhiễu bởi test khác. Tốt hơn:

~~~sql
SELECT COUNT(*)
FROM reservations
WHERE tenant_id = :tenant
  AND request_id = :requestId;
~~~

Và để kiểm tra business invariant:

~~~sql
SELECT COALESCE(SUM(quantity), 0)
FROM reservations
WHERE tenant_id = :tenant AND sku = :sku
  AND status = 'RESERVED';
~~~

**Lưu ý:** Đó là một ví dụ conservation khi không có restock/cancel. Nếu có nghiệp vụ trả hàng, version ledger hoặc status khác, phải đưa các yếu tố đó vào phương trình; không cố gắng ép DB về một kết quả tùy ý.

### 8.6. Lệnh TRUNCATE là dấu hiệu nguy hiểm trong parallel CI

~~~sql
TRUNCATE TABLE reservations CASCADE;
~~~

Khi A và B dùng cùng database/container, A teardown có thể xóa dữ liệu B trong lúc B đang assert. Kết quả phụ thuộc scheduling và flaky. Nên dùng **DELETE theo test-owned IDs/tenant** hoặc **database/schema riêng** cho test phù hợp.

Nếu cần TRUNCATE để reset một schema dedicated của đúng một test context, chứng minh **không có test khác cùng sở hữu schema đó** trước khi dùng.

### 8.7. Khi transaction rollback vẫn rò dữ liệu

Giả sử một service dùng:

~~~java
@Transactional
public ReservationReceipt reserve(...) {
    // Write inventory + reservations.
}
~~~

Nếu test method không có transaction và gọi service qua Spring proxy, service commit khi hoàn tất. Test **@AfterEach** mới phải dọn rows đó. Đừng tưởng mỗi test JUnit tự rollback khi không có @Transactional.

Ngay cả khi JUnit test method có **@Transactional**, HTTP requests trên **RANDOM_PORT** chạy ở server thread riêng, hoặc tasks của ExecutorService chạy ở worker threads, không tự tham gia test-managed transaction.

### 8.8. Sử dụng @Sql có cân nhắc transaction semantics

~~~java
@Sql(scripts = "/sql/fixture.sql")
@Test
void operation() { ... }
~~~

**@Sql** là tiện ích setup, không bảo đảm mọi SQL luôn được commit độc lập với test transaction. Transaction mode của SqlConfig và TransactionManager/test context ảnh hưởng semantics. Khi test cần server thread hoặc background consumer nhìn thấy fixture, xác minh **seed đã commit** trước khi bên kia đọc.

Không dùng @Sql hoặc @Transactional như lời giải tự động cho rò Redis, Kafka, S3 hoặc static Java state.

## 9. Transaction, threads và Spring proxies: hai kiểu PASS giả

### 9.1. Test-managed transaction gắn với thread

~~~mermaid
sequenceDiagram
    participant J as JUnit thread
    participant S as HTTP server thread
    participant D as PostgreSQL
    J->>D: BEGIN test transaction
    J->>D: INSERT fixture (uncommitted)
    J->>S: HTTP request on RANDOM_PORT
    S->>D: SELECT fixture
    D-->>S: Fixture may be invisible
    S-->>J: Unexpected 404/409
    J->>D: ROLLBACK test transaction
~~~

Ở PostgreSQL READ COMMITTED, transaction khác chưa thấy insert chưa commit của JUnit thread. Test local gọi MockMvc trong cùng thread có thể PASS vì chia sẻ transaction context; chuyển sang RANDOM_PORT/real HTTP CI fail do transaction boundary khác.

**Giải pháp:** setup fixture và commit trước khi gửi HTTP request; service thực thi transaction của mình; readback sau service commit. Không dựa vào mặc định rollback test để chứng minh production behavior.

### 9.2. MockMvc không giống socket HTTP

| Kiểu test | Đường đi | Những gì đã kiểm tra |
|---|---|---|
| @WebMvcTest + mock service | MVC mapping/filter theo cấu hình slice | Web contract; không DB commit |
| @SpringBootTest + @AutoConfigureMockMvc | Spring MVC trong process; service/JDBC thật nếu không mock | Controller + Spring bean + DB transaction |
| @SpringBootTest(webEnvironment=RANDOM_PORT) | HTTP client qua TCP, server thread riêng | HTTP socket boundary + app/DB |

MockMvc rất có giá trị, nhưng không chứng minh **network timeouts, TCP reset, reverse proxy, TLS** hoặc cross-thread transaction behavior theo cách RANDOM_PORT có thể kiểm tra.

### 9.3. @Transactional self-invocation làm mất transaction

~~~java
@Service
class ReservationOrchestrator {
    public void run() {
        writeReservation(); // Gọi chính method cùng instance.
    }

    @Transactional
    public void writeReservation() {
        // ...
    }
}
~~~

Trong proxy-based Spring transaction management, self-invocation thường **không đi qua transactional proxy**. Service có thể chạy ngoài transaction mong đợi. Một test chỉ gọi trực tiếp writeReservation thông qua proxy thì PASS, nhưng API gọi run() có thể FAIL khi partial write xảy ra.

Thiết kế:

- Đưa boundary @Transactional lên public entry method được gọi qua proxy, hoặc
- Tách transactional operation sang một Spring bean khác, hoặc
- Cấu hình transaction management phù hợp với kiến trúc thực.

Test cần kiểm tra **kết quả commit/rollback thực** tại API/service boundary, không chỉ kiểm tra annotation tồn tại bằng reflection.

### 9.4. CompletableFuture/ExecutorService không tự nhận transaction

~~~java
@Transactional
void testOperation() {
    jdbc.update("INSERT INTO ...");
    executor.submit(() -> {
        // Thread khác: connection/transaction context khác.
        service.consume(...);
    });
}
~~~

Không coi transaction của thread gọi bao bọc worker. Nếu async operation cần dữ liệu fixture, commit trước. Worker Future phải được đợi và exception phải được collect; JUnit assertion chạy trong worker nhưng Future không được get có thể bị **nuốt trong Future**.

### 9.5. Cross-check một lỗi service với rollback thật

Giả sử initial stock=5, reserve 9 units phải từ chối:

~~~text
HTTP 409 STOCK_NOT_AVAILABLE
reservation rows for requestId = 0
available stock after operation = 5
outbox events for requestId = 0 (nếu module dùng outbox)
~~~

Nếu HTTP 409 đúng nhưng reservation row còn lại, transaction đã hỏng. Nếu stock 5 nhưng outbox đã publish, consistency ở external boundary hỏng. **Đếm lời gọi repository.save() không chứng minh rollback.**

### 9.6. Transaction timeout và lock timeout không phải hết hàng

Một SQL UPDATE 0 rows có thể có nghĩa business insufficient stock **chỉ khi SQL thực sự thực thi thành công**. Nếu driver ném lock timeout/serialization error/connection error, phải phân loại **concurrency/infrastructure failure**, không catch Exception rồi trả STOCK_NOT_AVAILABLE.

Khi test local sequential PASS nhưng CI full suite tăng contention, chính việc trộn lỗi hạ tầng với business rejection có thể khiến assertion đếm results PASS giả. Giữ exception class/root cause của mỗi task.

## 10. Shared state không nằm trong PostgreSQL

### 10.1. Phân loại nguồn state ngoài database

| Nguồn | Một test có thể làm rò gì? | Cách cô lập |
|---|---|---|
| **Redis** | Cache key, TTL, rate-limit counter, distributed lock | Key prefix theo testRunId/tenant, cleanup có owner |
| **Kafka** | Topic records, consumer group offsets, pending events | EventId/aggregateId namespace, group riêng, progress tracking |
| **S3-compatible storage** | Object key, multipart parts, metadata | Bucket/prefix riêng, cleanup theo version/key |
| **HTTP fake server** | Queued responses, recorded requests, fault mode | Server per test hoặc reset có đồng bộ |
| **System properties** | Feature flags, timezone, log configuration | Restore trong finally, tránh parallel |
| **Static mutable fields** | Singleton config, counters, mock state | Không dùng global mutable state; reset có kiểm soát |
| **ThreadLocal** | RequestContext/tenant/security context | Remove trong finally; thread pool reuse |
| **In-memory cache** | Caffeine/Guava/Map trong bean Spring | Test key riêng hoặc reset scoped state |
| **Scheduled jobs** | Async DB writes sau test kết thúc | Disable có chủ đích hoặc chờ terminal state |

Nếu cleanup chỉ xóa PostgreSQL rows, một test full suite có thể vẫn FAIL vì **Redis cache trả dữ liệu cũ** hoặc Kafka consumer chưa xử lý record của lần trước.

### 10.2. Redis key shared làm test B đọc nhầm stock

~~~text
Test A:
  GET stock tenant=TEST sku=S
  Redis key stock:TEST:S = 3, TTL 60s

Test B:
  Seed DB stock=5 for tenant=TEST sku=S
  GET stock
  Redis still returns 3
  assert 5 → FAIL
~~~

Không dùng **FLUSHALL** trên Redis dùng chung với các tests khác. Sửa:

- Tenant/testRunId riêng.
- Cache key chứa đầy đủ tenant/SKU/version nếu contract yêu cầu.
- Invalidate đúng key khi fixture đổi authoritative state.
- Test riêng cho cache invalidation/TTL/consistency.
- Cleanup chỉ key prefix thuộc test; không giả xóa DB đồng nghĩa xóa Redis.

### 10.3. Kafka consumer group offsets gây khác biệt giữa runs

Một test tạo event E rồi dùng **consumer group cũ** đã có offset. Test local chạy riêng có thể đọc E; full suite dùng lại group khác hoặc đã commit offset, consumer không thấy event mới theo cách test mong muốn.

Để kiểm tra Kafka integration:

- Dùng **eventId/aggregateId mới** cho mỗi test.
- Chọn consumer group identity phù hợp với scenario (group mới khi cần đo toàn bộ event; group ổn định khi test resume semantics).
- Ghi rõ **auto.offset.reset** không sửa offset đã commit của một group tồn tại.
- Chờ consumer **processing checkpoint** hoặc inbox event ID, không chỉ đếm poll().
- Đối chiếu event ID với projection, không chỉ assert topic không rỗng.

Nếu consumer có thể nhận redelivery, test nên kiểm tra **idempotent business effect**, không bắt mọi broker luôn giao đúng một record.

### 10.4. HTTP stub queue và test chạy parallel

Giả sử hai tests dùng cùng MockWebServer:

~~~text
Test A enqueues HTTP 429
Test B enqueues HTTP 200
Both send requests concurrently

Possible:
  B receives 429
  A receives 200
~~~

Đây là lỗi **shared scripted response queue**, không phải application bug nếu server cố ý chỉ có FIFO responses và tests không đồng bộ. Cách khắc phục:

1. Server riêng per test hoặc dispatcher route theo **request path/requestId**.
2. Không share mutable stub configuration giữa JUnit parallel methods.
3. Đặt assertions theo request identity, không giả định arrival order.
4. Nếu test logic thực sự phụ thuộc FIFO, chứng minh FIFO là contract và đồng bộ appropriately.

### 10.5. ThreadLocal và tenant context trong pooled threads

~~~java
final class TenantContext {
    static final ThreadLocal<String> CURRENT =
        new ThreadLocal<>();

    static void set(String id) {
        CURRENT.set(id);
    }

    static String get() {
        return CURRENT.get();
    }

    static void clear() {
        CURRENT.remove();
    }
}
~~~

Sai:

~~~java
executor.submit(() -> {
    TenantContext.set("tenant-A");
    service.doWork();  // Nếu ném exception, clear bị bỏ qua.
});
~~~

Đúng trong phạm vi worker:

~~~java
executor.submit(() -> {
    TenantContext.set("tenant-A");
    try {
        service.doWork();
    } finally {
        TenantContext.clear();
    }
});
~~~

Đừng mặc định ThreadLocal được truyền sang async executor. Nếu business auth/tenant được xác định từ Spring Security principal, hãy dùng propagation đúng policy hoặc truyền tenant identity như input explicit sau khi xác thực; không dựa vào ThreadLocal rò từ test trước.

### 10.6. S3 object storage và cleanup đến muộn

Test A upload object cùng key, test B ghi object khác vào key đó, rồi A teardown xóa key của B. Nếu storage có versioning hoặc multipart lifecycle, DeleteObject acknowledgment không nhất thiết chứng minh mọi late PUT/parts đã biến mất.

Giải pháp:

- Object key có testRunId/tenant/uploadId.
- Test kiểm tra hash/ETag/metadata phù hợp với API contract.
- Cleanup thuộc test, biết rõ multipart session/versions.
- Chờ outstanding uploads kết thúc hoặc có reconciliation policy.
- Không xóa bucket chung để dọn một object của test.

## 11. Parallel CI: resource contention hay race nghiệp vụ?

### 11.1. Ba loại concurrency cần phân biệt

~~~text
Gradle forks / concurrent CI jobs
      ↓
JUnit classes/methods parallel
      ↓
ExecutorService + Kafka consumers + scheduled workers
      ↓
Hikari connection pool / PostgreSQL locks
~~~

Chỉ cần một tầng tăng concurrency là outcome có thể khác. Một test tranh 3 units stock bằng 8 threads có thể vẫn đúng, nhưng nếu full suite mở 16 test classes với 16 Hikari pools, PostgreSQL max_connections hoặc CPU/RAM có thể bị bão hòa.

### 11.2. Một ví dụ capacity kế toán

~~~text
Gradle forks = 4
Spring contexts active/fork = 3
Hikari max pool/context = 10
Potential JDBC connections = 4 × 3 × 10 = 120
~~~

Nếu tất cả contexts kết nối chung PostgreSQL container với giới hạn connection thấp, CI có thể báo **too many clients**. Nhưng nếu mỗi context có DB container riêng, vấn đề có thể là **RAM/Docker startup pressure**. Đo topology thực tế trước khi quy nguyên nhân.

### 11.3. Kiểm tra Hikari pool saturation

Tín hiệu:

- **active** gần maxPoolSize.
- **pending** tăng liên tục.
- **idle** bằng 0.
- Connection acquisition timeout.
- Transaction/SQL lock waits kéo dài.

Đừng sửa bằng cách tăng maxPoolSize vô hạn: điều đó có thể dồn contention sang PostgreSQL và làm runner tệ hơn. Cần biết có **connection leak** (không đóng ResultSet/connection), slow query/lock, hay chỉ peak parallelism lớn hơn capacity.

### 11.4. Deadlock, serialization failure và business rejection khác nhau

| Outcome | Có nghĩa | Assertion đúng |
|---|---|---|
| COMMITTED | Business transaction thành công | Receipt + row + stock |
| BUSINESS_REJECTED | Rule nghiệp vụ từ chối (ví dụ thiếu stock) | Stable error code, không partial commit |
| LOCK_TIMEOUT | Transaction không lấy lock kịp | Infrastructure/concurrency failure; không gọi hết stock |
| DEADLOCK_DETECTED | DB chọn transaction làm victim | Retry theo policy hoặc fail có root cause |
| SERIALIZATION_FAILURE | Transaction bị abort ở isolation phù hợp | Retry whole transaction nếu an toàn |
| CONNECTION_TIMEOUT | Pool/DB/network không khả dụng | Không được gán business rejection |
| UNKNOWN_OUTCOME | Client timeout sau request | Reconcile theo idempotency key/authoritative DB |

Nếu test mong **3 commits + 5 out-of-stock rejects** nhưng thực tế 3 commits + 5 connection timeouts, phải **FAIL**, dù final available=0.

### 11.5. Không sửa race bằng cách dựa vào timing của scheduler

Sai:

~~~java
startEightThreads();
Thread.sleep(500);
assertEquals(0, availableStock());
~~~

Sleep không chứng minh threads đã chạy, kết thúc hay commit. Dùng:

- Start barrier/CountDownLatch có deadline.
- Future.get hoặc CompletionStage error collection.
- ExecutorService.shutdown/awaitTermination.
- Readback DB sau khi mọi writers liên quan quiescent.
- Bất biến stock và tập requestIds đã commit.

Nếu một worker không dừng, test phải FAIL hoặc INCONCLUSIVE, **không cleanup fixture rồi kết luận database cuối chính xác**.

### 11.6. Concurrency correctness khác stress/load

| Suite | Mục tiêu | Thiết kế |
|---|---|---|
| Correctness race | Không oversell, idempotency | 2–16 tasks có barrier và assertions cụ thể |
| Connection pool saturation | Capacity/rejection behavior | Pool cấu hình nhỏ, faults có kiểm soát |
| Load/performance | Throughput, latency P95/P99 | Runner riêng, traffic profile đại diện |
| Long-running soak | Leak, stability lâu dài | Monitoring, cleanup, resource policy |

Đừng chạy hàng nghìn threads trong mọi PR chỉ để “tăng độ tin cậy” nếu CI đang kiểm tra scheduler starvation hơn là logic transaction.

### 11.7. CPU throttling và GC có thể biến một timeout thành flaky

Khi runner CPU quota nhỏ hoặc GC pause lớn, một request trước đây xong 100 ms có thể vượt deadline 300 ms dù business logic vẫn đúng. Nhưng kéo deadline lên vô hạn cũng sai.

Phân tách:

- **Business SLA deadline**: có yêu cầu rõ, test trên môi trường phù hợp.
- **Test safety timeout**: đủ dài để phát hiện deadlock/hang, không pin 100 ms vô căn cứ.
- **Dependency startup timeout**: image pull/cold DB init.
- **Async eventual consistency timeout**: đợi consumer checkpoint.

Ghi duration từng giai đoạn để biết chậm ở Docker pull, Spring context, JDBC lock hay HTTP call.

## 12. Async và messaging: không biến eventually consistent thành timing assertion

### 12.1. Lỗi quen thuộc: HTTP 201 nhưng projection chưa tồn tại

~~~text
Client POST /reservations
  → PostgreSQL transaction COMMIT reservation + outbox
  → HTTP 201

Outbox publisher:
  reads event asynchronously
  → sends Kafka record

Consumer:
  receives event
  → updates read model

Test:
  after HTTP 201 immediately query projection
  expected 1, actual 0 on slower CI
~~~

Nếu contract là **eventual consistency**, projection **không bắt buộc** cập nhật ngay khi source transaction commit. Một assertion tức thì có thể flaky. Nhưng không được bỏ assertion hoàn toàn, vì consumer có thể bị hỏng thật.

### 12.2. Chia checkpoint theo từng ranh giới

| Checkpoint | Bằng chứng cần thu | Thời điểm có thể assert |
|---|---|---|
| HTTP completed | Status/receiptId/requestId | Sau request |
| Source DB committed | Reservation + stock + outbox intent | Sau transaction commit |
| Publisher progressed | Event ID đã publish hoặc trạng thái outbox theo policy | Sau publisher progress |
| Broker record observable | EventId/key/payload semantic | Sau broker receive |
| Consumer checkpoint | Inbox/offset/terminal marker | Sau consumer xử lý |
| Projection terminal | Row/aggregate state đúng IDs | Sau checkpoint theo contract |

**Không** suy ra consumer đã xử lý chỉ vì Kafka broker container ready hoặc outbox row đã chuyển SENT. Mỗi checkpoint chứng minh một tầng khác nhau.

### 12.3. Awaitility thay Thread.sleep có deadline

Một test với **Awaitility** khi projection repository là thành phần thật:

~~~java
import static org.awaitility.Awaitility.await;
import java.time.Duration;

await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        ProjectionView actual = projectionRepository
            .findByReservationId(reservationId)
            .orElseThrow();

        assertEquals("RESERVED", actual.status());
        assertEquals(tenant, actual.tenantId());
        assertEquals(2, actual.quantity());
    });
~~~

Đây là ví dụ cho suite đã có consumer/projection repository, không phải code standalone tự tạo ra Kafka dependency. **atMost** là test budget minh họa, phải dựa vào CI resources và contract; polling không nên spam service có rate limits.

### 12.4. Khi absence cần terminal checkpoint

Ví dụ test xác minh **không gửi email** sau request bị từ chối. Kiểm tra mailbox rỗng ngay sau 409 có thể PASS trong khi mail worker chưa chạy, rồi email xuất hiện muộn.

Muốn chứng minh một negative async effect:

- Xác định event/operation IDs.
- Chờ producer/publisher/worker đạt **terminal checkpoint** cho operation đó, hoặc controlled flush/drain theo test hook.
- Sau checkpoint, assert không có email/event side effect thuộc operation ID.
- Nếu workflow không cung cấp checkpoint, kết luận test chỉ là **bounded observation**, không tuyên bố không bao giờ có email.

Một khoảng im lặng 200 ms không phải proof of absence ở hệ phân tán.

### 12.5. Kafka at-least-once và consumer group reuse

Ở at-least-once delivery, một event có thể được giao lại sau crash/rebalance. Điều đáng test:

~~~text
eventId=E appears one or more times at transport layer
consumer inbox dedup by (consumerName,eventId)
business projection effect for E occurs once
~~~

Không assert chính xác một Kafka record nếu architecture cho phép publisher retry; cần assert **unique business effect**. Nếu test B reuse consumer group của test A, offsets và assignments có thể làm B quan sát những records khác mong đợi; dùng **group/keys/test namespace** thích hợp theo scenario.

### 12.6. Read-your-writes là contract khác eventual consistency

Nếu API đã hứa **sau POST 201, GET cùng client phải thấy reservation lập tức**, test phải kiểm tra ngay, không dùng Awaitility 20 giây để làm một vi phạm read-your-writes trở thành PASS. Phải chọn thời điểm assert theo hợp đồng thực tế:

- **Strong read-your-writes:** assert ngay.
- **Eventual projection:** bounded await cho expected version/eventId.
- **Asynchronous accepted (HTTP 202):** assert operation status/polling protocol.

Độ ổn định của CI không cho phép nới contract tùy ý.

### 12.7. Background workers cần quiescence trước cleanup

Nếu JUnit timeout nhưng một worker vẫn có thể INSERT sau khi test method kết thúc:

~~~text
T0  test starts worker A
T1  test times out
T2  @AfterEach deletes reservation rows
T3  worker A commits late INSERT
T4  next test finds unexpected row
~~~

Giải pháp: quản lý ExecutorService/consumer lifecycle, đợi terminal status hoặc **ngắt suite trên resource cô lập** nếu writer không dừng. **Future.cancel(true)** chỉ là yêu cầu interrupt, không phải bảo đảm transaction rollback.

## 13. Clock, timezone, locale, randomness và thứ tự

### 13.1. Chênh lệch timezone

Một test:

~~~java
assertEquals(
    "2026-12-12 00:00:00",
    formattedTimestamp
);
~~~

có thể PASS ở timezone local nhưng FAIL trên UTC runner. Nếu business contract là timestamp UTC ISO-8601, hãy dùng:

~~~java
Instant observed =
    Instant.parse("2026-12-12T00:00:00Z");
assertEquals(
    Instant.parse("2026-12-12T00:00:00Z"),
    observed
);
~~~

Đoạn này minh họa parse chuẩn; trong test thực, lấy value từ API. Nếu cần cố định thời gian cho business expiry, **inject Clock.fixed** vào domain service; không pin thời điểm thật của CI.

### 13.2. Test clock và database clock là hai nguồn khác nhau

Nếu Java service dùng Clock.fixed nhưng PostgreSQL schema dùng **DEFAULT clock_timestamp()**, createdAt ở database không bằng thời gian đóng băng trong JVM. Test đòi exact equality sẽ FAIL vì thiết kế có **hai time sources**.

Chọn chiến lược:

- Một **authoritative clock** được truyền vào persistence khi contract yêu cầu.
- Hoặc kiểm tra timestamp là Instant hợp lệ và đối chiếu với thời điểm DB đã ghi trong tolerance được chỉ định.
- Hoặc định nghĩa rõ expiresAt relation bằng cùng một time source.

Không tăng tolerance lên nhiều giờ chỉ để che lỗi timezone; phân biệt offset formatting với duration/precision.

### 13.3. Locale ảnh hưởng định dạng

~~~text
en_US: 1,234.50
de_DE: 1.234,50
vi_VN: 1.234,50 (tùy formatting policy)
~~~

Nếu API contract yêu cầu JSON numeric **1234.50**, đừng dựa vào default Locale để tạo string format. Với CSV/report localized, locale là **explicit input** của test và assertions phải theo specification.

### 13.4. Thứ tự SQL không có ORDER BY

~~~sql
SELECT reservation_id
FROM reservations
WHERE tenant_id = :tenant;
~~~

Không có ORDER BY, PostgreSQL không cam kết thứ tự rows. Test:

~~~java
assertEquals(List.of(id1, id2), actualIds);
~~~

có thể fail khi index/execution plan khác trên CI. Nếu contract là tập IDs, dùng **set/multiset comparison** đầy đủ; nếu contract là sorted list, thêm **ORDER BY và tie-breaker** rồi assert đúng sort.

### 13.5. UUID/sequence identity không phải order của operation

Nếu id do **UUID.randomUUID()** sinh, không hardcode literal ID mà phải assert parseable + uniqueness + response ↔ DB. Nếu PostgreSQL sequence có gaps do rollback, không assert IDs liên tục trừ khi đó là yêu cầu nghiệp vụ chính thức.

Trong concurrency test, thứ tự futures hoàn tất không bắt buộc bằng thứ tự request submit hay commit. Đừng assert “task 0 luôn thắng” trừ khi architecture thật sự cam kết FIFO.

### 13.6. Random test seed cần xuất hiện trong failure report

~~~java
long seed = 734291L;
Random random = new Random(seed);

for (int i = 0; i < 100; i++) {
    int qty = 1 + random.nextInt(5);
    // Run scenario and record iteration/inputs on failure.
}
~~~

Nếu tạo seed mới mỗi rerun mà không log, lỗi race/invalid input có thể mất dấu. Property-based frameworks cần cung cấp **seed + minimal counterexample** để đưa thành regression test xác định.

### 13.7. File paths, OS separators và charset

Một test dùng:

~~~text
C:\\temp\\fixture.csv
~~~

không thể mặc định chạy trên Linux CI. Dùng temporary directory do JUnit cấp (**@TempDir**) và APIs kiểu Path.resolve thay vì nối path separator thủ công.

Charset: khi content contract là UTF-8, dùng **StandardCharsets.UTF_8** và kiểm tra bytes/encoding theo contract. Không dựa vào default charset của platform để parse fixture.

### 13.8. Environment variables thiếu hoặc khác

CI có thể không có biến được IDE local truyền ngầm (API_BASE_URL, TZ, feature flag), hoặc có biến production-like làm override application-test config.

Preflight nên log **tên các cấu hình bắt buộc và trạng thái present/missing**, **không log secret values**. Dùng Spring profile test riêng, typed configuration validation, default values chỉ khi an toàn. Không tự động fallback từ thiếu TEST_DB_URL sang production DB.

## 14. CI Docker/Testcontainers: điều tra lớp hạ tầng trước business test

### 14.1. Năm ranh giới có thể thất bại độc lập

~~~mermaid
flowchart LR
    A[CI job JVM] -->|Docker API| B[Docker daemon]
    B -->|Pull image| C[OCI registry]
    B -->|Create and start| D[PostgreSQL container]
    A -->|Mapped host:port| D
    D --> E[Ready SQL + migrations]
    E --> F[Business assertions]
~~~

| Bước | Nếu fail | Không thể kết luận |
|---|---|---|
| Docker API | No valid Docker environment | Business SQL sai |
| Registry pull | Unauthorized, rate limit, manifest | Migration sai |
| Container startup | Exit early, OOMKilled, resource reaper fail | Transaction code sai |
| Mapped port/TLS/auth | Connection refused, auth failed | API trả receipt sai |
| Migration/SQL | Relation missing, Flyway validation fail | HTTP contract đã chạy đúng |
| Business assertion | Actual state khác expected | Hạ tầng chắc chắn lỗi |

Một test full suite FAIL vì **container đã dừng nhưng cached context còn URL cũ** có vẻ là network error, nhưng nguyên nhân nằm ở **lifecycle do test design**. Không chỉ nhìn exception cuối cùng.

### 14.2. Docker CLI không chứng minh JVM thấy Docker API

Một phép kiểm tra trên runner:

~~~bash
set -eu
java -version
./gradlew --version
docker version
docker info --format 'Server={{.ServerVersion}} OS={{.OSType}} Arch={{.Architecture}}'
~~~

Nếu lệnh Docker chạy bằng user khác với Gradle/JVM, kết quả có thể không tương đương. Kiểm tra process user, **DOCKER_HOST**, Docker socket permission/TLS và env thực tế của test job. Đừng in toàn bộ environment để debug secrets.

### 14.3. Host-native, socket mount và Docker-in-Docker khác nhau

~~~text
Host-native:
  JVM on runner host → Unix Docker socket
  JVM → Testcontainers mapped host port

Job container + host socket:
  JVM inside job container → mounted Docker socket
  JVM localhost != runner host localhost

Docker-in-Docker:
  JVM inside job container → docker:2376 TLS daemon
  JVM → docker:<mappedPort> when topology routes that way
~~~

Trong DinD phù hợp, **DOCKER_HOST** quyết định endpoint điều khiển daemon còn **TESTCONTAINERS_HOST_OVERRIDE** có thể quyết định host để JVM truy cập các mapped ports. Không đặt override tùy tiện trên host-native runner.

### 14.4. Những lỗi image dễ bị hiểu nhầm là flaky test

~~~text
no matching manifest for linux/arm64
manifest unknown
unauthorized: authentication required
toomanyrequests: pull rate limit
TLS certificate verify failed
~~~

Đây là lỗi **image/registry/architecture/security**, chưa chạy tới business assertion. Dùng approved image major/tag/digest, xác minh platform, registry pull token read-only, CA trust và Docker daemon connectivity.

Một image tag trôi theo thời gian có thể thay nội dung dù code không đổi. Để reproduce, ghi **image digest** (không phải chỉ latest), JDK/Testcontainers version và architecture.

### 14.5. Readiness và initialization là hai trạng thái khác nhau

Container **running** không đồng nghĩa PostgreSQL sẵn sàng. PostgreSQL có thể chưa init dữ liệu, Flyway có thể chưa migrate, Kafka broker có thể chưa đủ advertised-listener metadata.

Thứ tự kiểm tra:

~~~text
Image pulled
  → Container process started
  → Service protocol ready (e.g., SQL SELECT 1)
  → Application migration completed
  → Test fixture committed
  → HTTP/service operation executed
  → Business assertions checked
~~~

Không thay readiness bằng **Thread.sleep(5000)**. Dùng Testcontainers module/wait strategy, finite startup timeout và migration/fixture assertions.

### 14.6. Resource reaper/Ryuk và cleanup

Một số Testcontainers configurations sử dụng resource reaper (thường gọi Ryuk). Nếu helper không pull/start/kết nối được vì network/permissions, suite có thể fail hoặc để lại containers/networks.

Không tắt helper bằng flag như **TESTCONTAINERS_RYUK_DISABLED=true** như một fix chung. Nếu môi trường được phê duyệt buộc tắt, cần **job-scoped cleanup có giám sát** và runner isolation. Trên host Docker dùng chung, không chạy prune toàn bộ volumes/images để sửa disk full.

### 14.7. Cấu hình registry credentials theo đúng boundary

Registry pull token không phải PostgreSQL password hoặc Docker daemon TLS client cert. Với private image, cả Docker CLI và JVM Testcontainers cần auth context phù hợp (DOCKER_CONFIG hoặc credential helper theo runtime) để pull đúng.

**Không** dùng production registry admin token trong job nhận code PR không tin cậy. Với fork PR, chạy suite chỉ dùng public/approved images trên isolated runner; secrets/cloud OIDC roles chỉ cấp cho trusted workflows theo policy.

## 15. Thu thập chứng cứ: logs phải trả lời một câu hỏi

### 15.1. Tổ chức dữ liệu theo timeline

Một báo cáo điều tra hữu ích:

~~~text
05:00:00  CI run started (commit=<sha>)
05:00:03  Docker API reachable
05:00:15  PostgreSQL container started (image=<digest>)
05:00:17  PostgreSQL ready; Flyway V7 applied
05:00:18  Fixture tenant=T sku=S stock=5 committed
05:00:18  RequestId=K POST reservation qty=2
05:00:19  HTTP=201 receiptId=R
05:00:19  DB readback: reservation count=1, stock=1
05:00:19  FAIL expected stock=3
~~~

Nó giúp thấy Docker/HTTP đã hoạt động, lỗi thuộc stock update/conservation. Nếu báo cáo chỉ có **AssertionError expected=3 actual=1** nhưng không có tenant/requestId/DB state, việc truy nguyên có thể mất nhiều lượt.

### 15.2. Giữ correlation ID qua các ranh giới

Các ID nên được tạo như test-safe inputs:

~~~text
testRunId
tenantId
requestId / idempotencyKey
reservationId / business resource ID
eventId / aggregateId (messaging)
traceId / spanId (khi có distributed tracing)
~~~

Không nhất thiết tất cả cùng một UUID. Điều quan trọng là có thể nối:

~~~text
HTTP request K
   ↔ transaction/DB row R
   ↔ outbox event E
   ↔ consumer projection R
~~~

Khi assertion fail, in **expected/actual tập IDs** sẽ hữu ích hơn chỉ in số row. Nếu test chạy trên dữ liệu thật (không khuyến khích), IDs có thể là dữ liệu nhạy cảm; dùng masking/retention policy phù hợp.

### 15.3. Error classification trước khi đọc stack trace dài

Ưu tiên giữ:

- **Exception class** và root cause.
- SQLSTATE khi có từ PostgreSQL.
- Public HTTP status/error code.
- Container exit code/startup logs nếu fail setup.
- Thread/pool/lock snapshot khi timeout.
- Test phase: setup, context, execute, await, assert hay teardown.

Một exception trong @AfterEach cũng có thể làm test đỏ dù business assertion PASS. Phải phân biệt:

~~~text
setup failure → operation never executed
execution failure → business/infrastructure call failed
assertion failure → observed state violated contract
teardown failure → cleanup not completed, may pollute next test
~~~

### 15.4. JUnit XML và Gradle HTML report

Một kết quả JUnit XML thông thường:

~~~xml
<testsuite name="ReservationApiIT"
           tests="2" failures="1" errors="0" skipped="0">
  <testcase name="reserveTwoItems">
    <failure message="stock expected 3, actual 1">
      Relevant assertion failure and stack trace
    </failure>
  </testcase>
</testsuite>
~~~

Report cần cho biết test **có chạy hay không**, bao nhiêu methods/classes/skipped, và failure thuộc phase nào. Nếu chỉ có **BUILD SUCCESSFUL** và không có integration test cases executed, đó là **NOT_RUN**, không được gọi PASS.

### 15.5. Không in secret để debug

Tránh:

~~~bash
# Anti-pattern khi runner có token/cert:
printenv
~~~

Và tránh:

~~~text
Authorization: Bearer <real-token>
spring.datasource.password=<real-password>
DOCKER_TLS_CERT_PATH + contents
Registry authentication JSON
~~~

Chỉ log allowlist của cấu hình không nhạy cảm (OS, Java version, Docker daemon version, image digest, test case, timestamp, test-safe IDs). Bảo vệ JUnit XML/HTML/artifact bằng retention và access controls.

### 15.6. Diagnostic collection không nên phá test

Một diagnostic hook có thể thực hiện **query PostgreSQL** khi test fail. Nếu PostgreSQL đang unavailable, hook cũng sẽ fail. Đừng để error trong hook **thay thế root cause chính** hoặc phá @AfterEach.

Thiết kế:

1. Giữ original failure.
2. Collect bounded diagnostics theo best effort.
3. Nếu diagnostic collector lỗi, thêm **suppressed error/log riêng**.
4. Không retry vô hạn.
5. Cleanup vẫn phải tuân theo resource ownership và worker quiescence.

### 15.7. Observability giúp phân biệt bug và starvation

| Signal | Ý nghĩa thường gặp |
|---|---|
| Hikari active/pending/idle | Pool connection saturation |
| PostgreSQL lock waits | Contention/deadlocks |
| JVM thread dump | Worker blocked/waiting/deadlocked |
| GC pauses/CPU throttling | Timeout do scheduling/capacity |
| Docker container OOMKilled | Runtime resource exhaustion |
| Kafka consumer lag/offset | Projection chưa bắt kịp |
| Executor active/queue | Test tasks chưa bắt đầu/kết thúc |
| HTTP requests by requestId | Retry, duplicate command, response mapping |
| DB row count + unique IDs | Business state đã commit |

**Metrics hỗ trợ tìm nguyên nhân**, không thay thế assertions. Hikari active=max không tự chứng minh test sai; phải xem có connection leak, tải hợp lệ, pool size hay transaction lock kéo dài.

## 16. Ví dụ JUnit + Spring TestContext + PostgreSQLContainer để giữ evidence

### 16.1. Một API contract có thể kiểm chứng

Xét ứng dụng Spring Boot minh họa:

~~~http
POST /v1/reservations
Idempotency-Key: <UUID>
Authorization: Bearer <test-principal>
Content-Type: application/json

{"sku":"SKU-42","quantity":2}
~~~

Contract:

- 201 Created cho reservation mới, receipt có reservationId, SKU, quantity.
- 200 OK khi replay cùng tenant/requestId/payload, giữ receipt ID cũ.
- 409 STOCK_NOT_AVAILABLE khi stock không đủ; transaction rollback business write.
- Cùng tenant/requestId có tối đa một reservation row.
- Stock không âm; với only-reserve workflow, available + total reserved = initial.

Đây là **giả định cho ví dụ**. API thật có thể chọn status/error code khác theo contract. Bài nhằm minh họa diagnostics và fixture isolation, không khẳng định mọi ứng dụng bắt buộc có endpoint này.

### 16.2. Migration PostgreSQL để test có constraints thật

~~~sql
CREATE TABLE inventory_stock (
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    request_id UUID NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(30) NOT NULL,
    UNIQUE (tenant_id, request_id),
    FOREIGN KEY (tenant_id, sku)
        REFERENCES inventory_stock(tenant_id, sku)
);
~~~

Migration nằm trong project application (ví dụ Flyway/Liquibase) và phải được chạy trước tests. Không tạo bảng thủ công bằng cách copy SQL vào every test class nếu mục tiêu là chứng minh migrations production-compatible.

### 16.3. Full integration test với fixture namespace mới mỗi method

~~~java
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class ReservationDiagnosticsIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("integration_db")
            .withUsername("integration_user")
            .withPassword("test-only-password");

    @DynamicPropertySource
    static void testDb(DynamicPropertyRegistry properties) {
        properties.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        properties.add(
            "spring.datasource.username", postgres::getUsername
        );
        properties.add(
            "spring.datasource.password", postgres::getPassword
        );
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    String tenant;
    String sku;
    volatile boolean workersQuiescent = true;

    @BeforeEach
    void seed() {
        workersQuiescent = true;
        tenant = "tenant-it-" + UUID.randomUUID();
        sku = "sku-it-" + UUID.randomUUID();
        jdbc.update(
            """
            INSERT INTO inventory_stock(
                tenant_id, sku, available
            ) VALUES (?, ?, 5)
            """,
            tenant, sku
        );
    }

    @AfterEach
    void cleanup() {
        if (tenant == null) return;
        if (!workersQuiescent) {
            // CI phải đánh dấu thất bại và cô lập resource;
            // không xóa fixture khi worker còn có thể commit.
            throw new AssertionError(
                "Workers still running: final state/cleanup unsafe"
            );
        }
        jdbc.update(
            "DELETE FROM reservations WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM inventory_stock WHERE tenant_id = ?",
            tenant
        );
    }

    MvcResult reserve(UUID requestId, int quantity)
            throws Exception {
        String payload = json.writeValueAsString(
            new ReserveRequest(sku, quantity)
        );
        return mvc.perform(
            post("/v1/reservations")
                .with(jwt()
                    .jwt(j -> j.claim("tenant_id", tenant))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_reservations.write"
                        )
                    ))
                .header(
                    "Idempotency-Key", requestId.toString()
                )
                .contentType(MediaType.APPLICATION_JSON)
                .content(payload)
        ).andReturn();
    }

    record ReserveRequest(String sku, int quantity) {}

    JsonNode response(MvcResult result) throws Exception {
        return json.readTree(
            result.getResponse().getContentAsString()
        );
    }

    int available() {
        return jdbc.queryForObject(
            """
            SELECT available FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, tenant, sku
        );
    }

    int rowCount(UUID requestId) {
        return jdbc.queryForObject(
            """
            SELECT count(*) FROM reservations
            WHERE tenant_id = ? AND request_id = ?
            """,
            Integer.class, tenant, requestId
        );
    }

    @Test
    void reserveTwoItemsCommitsOneRowAndCorrectStock()
            throws Exception {
        UUID requestId = UUID.randomUUID();

        MvcResult result = reserve(requestId, 2);
        assertEquals(201, result.getResponse().getStatus());

        JsonNode body = response(result);
        assertEquals(sku, body.path("sku").asText());
        assertEquals(2, body.path("quantity").asInt());
        UUID receiptId = UUID.fromString(
            body.path("reservationId").asText()
        );

        UUID persistedId = jdbc.queryForObject(
            """
            SELECT reservation_id FROM reservations
            WHERE tenant_id = ? AND request_id = ?
            """,
            UUID.class, tenant, requestId
        );

        assertAll(
            "reservation evidence for request " + requestId,
            () -> assertEquals(receiptId, persistedId),
            () -> assertEquals(1, rowCount(requestId)),
            () -> assertEquals(3, available())
        );
    }

    @Test
    void rejectionRollsBackAllBusinessWrites()
            throws Exception {
        UUID requestId = UUID.randomUUID();
        MvcResult result = reserve(requestId, 9);

        assertEquals(409, result.getResponse().getStatus());
        assertEquals(
            "STOCK_NOT_AVAILABLE",
            response(result).path("code").asText()
        );
        assertEquals(0, rowCount(requestId));
        assertEquals(5, available());
    }

    @Test
    void replayDoesNotDecrementAgain() throws Exception {
        UUID requestId = UUID.randomUUID();
        MvcResult first = reserve(requestId, 2);
        MvcResult replay = reserve(requestId, 2);

        assertEquals(201, first.getResponse().getStatus());
        assertEquals(200, replay.getResponse().getStatus());
        assertEquals(
            response(first).path("reservationId").asText(),
            response(replay).path("reservationId").asText()
        );
        assertEquals(1, rowCount(requestId));
        assertEquals(3, available());
    }
}
~~~

**Điều kiện để chạy:** dự án có Spring Boot application, controller/service, transaction manager, security filters, JDBC driver, migration tương ứng và dependencies Spring Security Test/JUnit/Testcontainers. Helper **jwt()** tạo test principal, **không kiểm chứng chữ ký/issuer/audience JWT thật**; nếu ứng dụng bật Resource Server, test context còn cần cấu hình JwtDecoder tương ứng để khởi tạo. Đây là mẫu bài học, không phải bằng chứng đã biên dịch/chạy trong dự án thực.

### 16.4. Vì sao mẫu này giúp điều tra full-suite failures?

- Mỗi test tạo **tenant/SKU mới**, giảm rò state sang class khác.
- Không dùng test-level @Transactional để che committed rows.
- **PostgreSQLContainer** giữ SQL transaction/unique constraints thật.
- **@DynamicPropertySource** cung cấp endpoint động thay vì localhost cố định.
- Assertions so **receipt ID ↔ DB row ↔ stock**, không chỉ status HTTP.
- Cleanup theo tenant chỉ khi không còn worker liên quan.
- Failure message mang **requestId**, giúp tìm row/logs có scope.

**Mẫu này chưa chứng minh**: cùng JVM/context qua mọi test classes, TCP/TLS HTTP, Kafka, Redis, mọi concurrency interleavings hoặc lifecycle khi context bị reuse giữa classes. Muốn chứng minh các ranh giới đó phải viết suite bổ sung.

### 16.5. Khi test FAIL: in gì và không in gì?

Được:

~~~text
Test=reserveTwoItemsCommitsOneRowAndCorrectStock
tenant=tenant-it-...
sku=sku-it-...
requestId=...
HTTP status=201
DB reservation count=1
DB stock expected=3 actual=1
~~~

Không được:

~~~text
Authorization: Bearer <real JWT>
Database password=<secret>
Docker config auth=<registry secret>
Customer PII...
~~~

Sử dụng fake data, hạn chế JUnit artifacts retention và quyền đọc.

## 17. Controlled concurrency reproduction: thu đủ kết quả từng worker

### 17.1. Scenario: tám requests tranh ba đơn vị stock

~~~text
Initial stock = 3
Eight distinct requestIds
Quantity = 1 per request
No restock or cancellation during test

Expected final:
  3 newly committed reservations
  5 business rejections (out of stock)
  0 unexpected failures/timeouts
  stock available = 0
  persisted requestIds == successful requestIds
~~~

Một test chỉ assert stock=0 có thể PASS ngay cả khi client bị trả 4 successes nhưng DB ghi 3 rows. Phải kiểm tra **per-task outcomes và final invariant** cùng lúc.

### 17.2. Test harness thu Future results, không dùng sleep

Ví dụ thêm vào một integration class có **@Autowired ReservationService service**, fixture tenant/SKU/PostgreSQL từ mục 16, cùng các imports java.util và java.util.concurrent:

~~~java
record Attempt(
    UUID requestId,
    String outcome,
    UUID reservationId,
    Throwable cause
) {}

@Test
void concurrentRequestsKeepStockInvariant()
        throws Exception {
    jdbc.update(
        """
        UPDATE inventory_stock SET available = 3
        WHERE tenant_id = ? AND sku = ?
        """, tenant, sku
    );

    List<UUID> ids = java.util.stream.IntStream
        .range(0, 8)
        .mapToObj(i -> UUID.randomUUID())
        .toList();

    ExecutorService executor = Executors.newFixedThreadPool(8);
    CountDownLatch ready = new CountDownLatch(8);
    CountDownLatch go = new CountDownLatch(1);
    List<Future<Attempt>> futures = new ArrayList<>();
    List<Attempt> outcomes = new ArrayList<>();

    try {
        for (UUID id : ids) {
            futures.add(executor.submit(() -> {
                ready.countDown();
                try {
                    if (!go.await(5, TimeUnit.SECONDS)) {
                        return new Attempt(
                            id, "TIMEOUT", null,
                            new TimeoutException("start barrier")
                        );
                    }

                    ReservationReceipt receipt = service.reserve(
                        tenant, id, sku, 1
                    );
                    return new Attempt(
                        id, "COMMITTED",
                        receipt.reservationId(), null
                    );
                } catch (StockUnavailableException e) {
                    return new Attempt(
                        id, "BUSINESS_REJECTED", null, e
                    );
                } catch (Exception e) {
                    return new Attempt(
                        id, "UNEXPECTED_FAILURE", null, e
                    );
                }
            }));
        }

        assertTrue(
            ready.await(5, TimeUnit.SECONDS),
            "All workers must reach start barrier"
        );
        go.countDown();

        long deadline = System.nanoTime()
            + TimeUnit.SECONDS.toNanos(15);

        for (int i = 0; i < futures.size(); i++) {
            Future<Attempt> future = futures.get(i);
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0 && !future.isDone()) {
                future.cancel(true);
                outcomes.add(new Attempt(
                    ids.get(i), "TIMEOUT", null, null
                ));
                continue;
            }

            try {
                outcomes.add(future.get(
                    Math.max(1L, remaining),
                    TimeUnit.NANOSECONDS
                ));
            } catch (TimeoutException e) {
                future.cancel(true);
                outcomes.add(new Attempt(
                    ids.get(i), "TIMEOUT", null, e
                ));
            } catch (ExecutionException
                     | CancellationException e) {
                outcomes.add(new Attempt(
                    ids.get(i), "UNEXPECTED_FAILURE", null, e
                ));
            }
        }
    } finally {
        go.countDown();
        executor.shutdownNow();
        boolean terminated = false;
        try {
            terminated = executor.awaitTermination(
                5, TimeUnit.SECONDS
            );
        } finally {
            workersQuiescent = terminated;
        }
    }

    assertTrue(
        workersQuiescent,
        "Workers may still commit; do not trust final DB readback"
    );
    assertEquals(8, outcomes.size());
    assertEquals(3, outcomes.stream()
        .filter(x -> x.outcome().equals("COMMITTED"))
        .count(), outcomes.toString());
    assertEquals(5, outcomes.stream()
        .filter(x -> x.outcome().equals("BUSINESS_REJECTED"))
        .count(), outcomes.toString());
    assertFalse(outcomes.stream().anyMatch(x ->
        x.outcome().equals("UNEXPECTED_FAILURE")
            || x.outcome().equals("TIMEOUT")
    ), outcomes.toString());

    Set<UUID> successIds = outcomes.stream()
        .filter(x -> x.outcome().equals("COMMITTED"))
        .map(Attempt::requestId)
        .collect(java.util.stream.Collectors.toSet());

    Set<UUID> persistedIds = new HashSet<>(jdbc.query(
        """
        SELECT request_id FROM reservations
        WHERE tenant_id = ? AND sku = ?
        """,
        (rs, rowNum) -> rs.getObject(
            "request_id", UUID.class
        ),
        tenant, sku
    ));

    assertEquals(successIds, persistedIds);
    assertEquals(3, persistedIds.size());
    assertEquals(0, available());
}
~~~

**Các dependency application trong ví dụ** — ReservationService.reserve và StockUnavailableException — là một contract minh họa phải được triển khai bởi project; code không phải file Java standalone, cần import và điều chỉnh service signatures theo dự án. Bắt các exceptions thuộc business **riêng** với infrastructure errors để không gán connection timeout thành hết stock.

### 17.3. Giới hạn của test harness và các lưu ý quan trọng

1. Tám threads đạt start barrier **không chứng minh mọi interleaving**, chỉ giúp tạo contention có kiểm soát.
2. Test gọi service Spring bean, không kiểm chứng HTTP socket hoặc JWT.
3. **Future.get** phải được gọi cho mọi task, không chỉ Future.isDone.
4. **Future.cancel(true)** không đảm bảo transaction DB đã rollback; phải đợi workers kết thúc, rồi query authoritative state.
5. Nếu awaitTermination bị interrupt/thất bại, **workersQuiescent=false**; @AfterEach không xóa fixture khi writer còn chạy.
6. Với test-owned PostgreSQLContainer, teardown container cần được điều phối để không ảnh hưởng test khác. Không dùng một container chung với test khác khi workers có thể thoát khỏi lifecycle.
7. Không assert request nào thắng nếu business không cam kết FIFO.
8. Nếu Hikari pool exhausted hoặc DB lock timeout, test phải **FAIL** đúng nguyên nhân, không tính vào BUSINESS_REJECTED.

### 17.4. Phép thử đủ mạnh hơn một phép đếm tổng

Một bản nâng cao nên đối chiếu:

~~~text
For each COMMITTED attempt:
  requestId ↔ reservations.request_id
  reservationId ↔ reservations.reservation_id
  tenant/SKU/quantity ↔ row fields

For each BUSINESS_REJECTED attempt:
  no reservation row with its requestId

At final checkpoint:
  available stock >= 0
  sum(reserved quantity) + available = initial stock
~~~

Điều này phát hiện lỗi **trả nhầm receipt**, double-decrement và row ghi nhầm tenant ngay cả khi count tổng đúng.

### 17.5. Phân biệt concurrency invariant với capacity suite

Nếu test correctness với N=8 đang gặp Hikari pool timeout do full suite tải cao, giảm concurrency của **các tests khác** hoặc chạy correctness suite trên runner có capacity phù hợp để xác định race riêng. Sau đó thiết kế **saturation suite** riêng với pool size 2 và check infrastructure outcomes.

Không “sửa test” bằng cách nới expected **5 BUSINESS_REJECTED** thành **5 bất kỳ failures**; như vậy test không còn chứng minh business contract.

## 18. Controlled fault injection: biến một bug ngẫu nhiên thành test rõ nguyên nhân

### 18.1. Bắt đúng thời điểm lỗi thay vì sleep

Giả sử lost update xảy ra khi hai transactions:

~~~text
T1 SELECT available=1
T2 SELECT available=1
T1 UPDATE available=0
T2 UPDATE available=0
T1 + T2 đều trả success → oversell
~~~

Một test ngẫu nhiên chạy 10.000 requests có thể bắt được, nhưng tái hiện khó. Một controlled test dùng **latches hoặc database hooks** để buộc cả hai readers đi qua điểm SELECT trước khi writer bắt đầu; sau đó kiểm tra **hai successes nhưng chỉ một unit stock** là bất biến bị phá.

Sửa production code bằng guarded UPDATE:

~~~sql
UPDATE inventory_stock
SET available = available - :qty
WHERE tenant_id = :tenant
  AND sku = :sku
  AND available >= :qty;
~~~

Chỉ một transaction đổi row khi stock=1 và qty=1. **Unique request key + local transaction** cần thiết nếu API hỗ trợ idempotent retries. Test nên assert **một success, một business rejection và một reservation row**.

### 18.2. Database lock timeout với hai transactions độc lập

Một test điều khiển:

1. Transaction A bắt đầu, UPDATE row và giữ lock.
2. Barrier thông báo A đã giữ lock.
3. Transaction B thử UPDATE cùng row với lock_timeout cấu hình test-only.
4. Assert B nhận timeout/lock error đúng loại, không bị map thành STOCK_NOT_AVAILABLE.
5. Commit/rollback A trong finally.
6. Sau khi cả hai transactions kết thúc, readback DB state.

Không đặt barrier tại điểm B chỉ có thể đến sau khi lấy lock; cấu trúc đó tạo **deadlock của chính test**.

### 18.3. Network timeout sau server commit

Một HTTP request có thể:

~~~text
Client sends POST requestId=K
Server COMMIT reservation K
Proxy drops response
Client observes TIMEOUT
~~~

**Client timeout không chứng minh server rollback.** Test phục hồi:

- Query operation status bằng idempotency key K hoặc gửi lại đúng key/payload.
- Assert chỉ một committed reservation và một stock decrement.
- Xác minh receipt ID ổn định qua retry.
- Không tạo requestId mới khi retry nếu mục tiêu là cùng operation.

Test HTTP socket reset cần **RANDOM_PORT/server thật + fault proxy/transport hook**, không thể tuyên bố đã kiểm tra TCP reset chỉ bằng MockMvc.

### 18.4. Kafka consumer redelivery

Chủ đích gửi lại eventId E:

~~~text
E delivery #1 → consumer apply state
E delivery #2 → consumer sees inbox E, no second effect
~~~

Assert projection/ledger effect đúng một lần và progress đến checkpoint. Không dùng Kafka topic physical record count làm bằng chứng exactly-once trong workflow at-least-once.

### 18.5. Mức độ fault injection phải an toàn

Chỉ thực hiện trên **test-owned PostgreSQLContainer, KafkaContainer, HTTP stub hoặc sandbox**. Không kill production database, xoá shared queues, ngắt network trên runner đang phục vụ jobs khác hoặc dùng credentials production.

Mục tiêu là **controlled reproduction** ở một ranh giới xác định, có cleanup và diagnostics, không phải tạo sự cố thật để xem test có fail không.

## 19. Runbook phân loại lỗi theo triệu chứng

### 19.1. Ma trận chẩn đoán nhanh

| Log/triệu chứng đầu tiên | Phạm vi điều tra | Bằng chứng cần tìm |
|---|---|---|
| **No tests found** | Gradle task/JUnit engine/tags | Executed cases = 0, source set, filters |
| **No valid Docker environment** | Job → Docker API | Docker info cùng user/JVM, socket/TLS/DOCKER_HOST |
| **Image unauthorized/rate limit** | Registry auth/availability | Pull scope, image ref/digest, HTTP status |
| **No matching manifest** | Image ↔ CPU architecture | amd64/arm64 manifest, runner arch |
| **Container startup timeout** | Docker/process/readiness | Exit code, logs, health, resource limit |
| **Connection refused** | JVM → mapped port | JDBC URL host/port, container lifecycle, firewall |
| **Password authentication failed** | DB credentials/auth config | Active profile, test credentials, database name |
| **Relation does not exist** | Schema/migrations | Flyway history, wrong schema/DataSource |
| **Expected N rows, actual N+1** | Fixture/duplicate business operation | Tenant/requestId, cleanup, outbox, idempotency |
| **Stock unexpectedly changed** | Parallel tests/DB transaction | Stock ledger, requestIds, locks, service outcomes |
| **Context startup failed after class A** | Spring TestContext/cache | Context key, singleton state, stopped container URL |
| **Mockito verification failed in full suite** | Mock shared state/reset | Stub lifecycle/context reuse, intended contract |
| **Cache stale value** | Redis/cache lifecycle | Key/tenant/version/TTL/invalidations |
| **Kafka projection missing** | Publisher/consumer progress | EventId, group offsets, checkpoint, lag |
| **Timeout only on CI** | CPU/RAM/network/locks/GC | Timelines, pool pending, OOM, thread dump |
| **Test B fails only after A** | Polluter state | A→B reproduction, before/after state |
| **Wrong timestamp/string formatting** | Timezone/locale/charset | Clock source, ZoneId, Locale, UTF-8 |
| **Intermittent external HTTP 503** | Stub/service/retry | Stub route, request correlation, HTTP status |
| **Cleanup SQL FK exception** | Fixture ownership/order | Foreign keys, background writes, teardown phase |

Không dùng bảng này để kết luận chỉ từ một dòng log; nó giúp quyết định **đọc bằng chứng nào trước**.

### 19.2. Runbook A — Full suite đỏ nhưng class riêng xanh

~~~text
Input:
  - failing class B
  - CI commit, runner and full suite configuration

Experiment:
  1. B alone, same task/profile
  2. B full class
  3. full suite sequential
  4. full suite parallel
  5. minimal A then B

Observe:
  - state before/after A and B
  - Spring context identity
  - active containers and JDBC endpoints
  - DB rows/cache keys/events by testRunId
  - background workers still alive

Decision:
  - fix polluter cleanup, victim seed or shared state
  - preserve regression test for A then B
~~~

Nếu **không** thu nhỏ được theo thứ tự sequential, hãy thử giữ parallel overlap hoặc peak load; không kết luận lỗi không tồn tại.

### 19.3. Runbook B — Chỉ CI mới báo Connection refused

1. Xác nhận Docker daemon có thể gọi từ **JVM user**.
2. Xác nhận PostgreSQL container **đã start và ready**, chưa bị stop bởi extension.
3. In **host + mapped port không chứa secret** từ Testcontainers.
4. Xác định JVM chạy host, job container hay DinD service.
5. Kiểm tra DOCKER_HOST và TESTCONTAINERS_HOST_OVERRIDE có đúng topology.
6. Kiểm tra AppContext có tái sử dụng DataSource trỏ container đã stop.
7. Kiểm tra firewall/DNS/proxy/TLS.
8. Chỉ sau khi JDBC protocol kết nối được mới đánh giá SQL/migrations.

Không dùng JDBC URL hardcoded localhost:5432 hoặc xóa toàn bộ Spring context cache như fix đầu tiên khi chưa biết endpoint nào sai.

### 19.4. Runbook C — Test thất bại ở @AfterEach

Phân biệt:

~~~text
Business assertion PASS
@AfterEach DELETE fails because FK outbox row remains
~~~

với:

~~~text
Business assertion FAIL
@AfterEach cleanup also fails due closed datasource
~~~

Cần giữ **cả original test failure và teardown failure**. Với FK, cleanup child tables trước parent theo đúng ownership. Với closed datasource, điều tra container/context lifecycle. Với async writer, chờ quiescence trước cleanup. Đừng bỏ @AfterEach hoặc catch exception rồi bỏ qua, vì suite sau sẽ chịu dữ liệu còn sót.

### 19.5. Runbook D — Local PASS, CI timeout

Hỏi tuần tự:

- CI có phải đang **pull image lạnh** còn local có cache?
- Startup/ready/migration mất bao lâu?
- Runner CPU throttling, memory OOM, disk full hay GC pause?
- Có Hikari pending/active growth hoặc PostgreSQL lock waits?
- Consumer Kafka có eventId và progress checkpoint chưa?
- Có Thread.sleep hoặc assert data ngay sau async publish?
- Có Gradle forks + JUnit parallelism + executor riêng cùng tăng tải?

Chỉ tăng timeout khi đã xác định **budget quá nhỏ so với contract/environment được phép** và có diagnostics chứng minh không có hang/deadlock. Không dùng timeout vô hạn.

### 19.6. Runbook E — Một số kết quả Future không xuất hiện

Không dùng:

~~~java
for (int i = 0; i < 8; i++) {
    executor.submit(() -> {
        doReservation();
    });
}
assertEquals(0, available());
~~~

Vì có thể chưa task nào xong; exception bị giữ trong Future không được đọc. Thay bằng Future.get với deadline, giữ cause, đợi termination và chỉ readback khi quiescent. Khi một task timeout, trạng thái DB có thể vẫn UNKNOWN; cần reconcile theo requestId.

### 19.7. Runbook F — 409 lúc đủ hàng

Đừng coi mọi 409 là thiếu stock:

~~~text
409 STOCK_NOT_AVAILABLE
409 IDEMPOTENCY_CONFLICT
409 business version conflict
~~~

Xem **stable error code**, input requestId/quantity và DB state. Nếu database connection timeout, API phải phân loại infrastructure error theo contract thay vì catch mọi exception rồi trả 409. Nếu cùng requestId được dùng cho payload khác do fixture tái sử dụng, đây có thể là **test contamination**.

### 19.8. Runbook G — Concurrency test fail chỉ khi full suite parallel

Ghi:

~~~text
number of test JVM forks
JUnit parallel classes/methods
worker threads per test
Hikari active/idle/pending/max
PostgreSQL active connections / lock waits
runner memory/CPU pressure
per-request outcomes including unexpected causes
~~~

Giảm parallelism có thể giúp phân lập saturation, nhưng regression test phải tiếp tục kiểm tra invariants khi chạy concurrent tasks **trong chính test đó**. Nếu fix production race, nên có controlled interleaving để không phụ thuộc may rủi của CI.

## 20. CI pipeline chẩn đoán: báo cáo FAIL thay vì xóa dấu vết

### 20.1. Một GitHub Actions workflow minh họa

Giả định project có task **integrationTest** và runner Linux có Docker daemon; nếu dự án dùng task khác, điều chỉnh theo build thật.

~~~yaml
name: integration-diagnostics

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  integration:
    runs-on: ubuntu-24.04
    timeout-minutes: 35
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Safe environment summary
        run: |
          set -eu
          java -version
          docker version
          docker info --format 'Server={{.ServerVersion}} Arch={{.Architecture}}'

      - name: Execute integration tests
        run: |
          set -eu
          chmod +x ./gradlew
          ./gradlew --no-daemon --console=plain integrationTest

      - name: Check report existence
        if: always()
        run: |
          set -eu
          test -d build/test-results/integrationTest
          find build/test-results/integrationTest \
            -name 'TEST-*.xml' -print | grep -q .

      - name: Save reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: integration-diagnostics
          path: |
            build/test-results/integrationTest/
            build/reports/tests/integrationTest/
          if-no-files-found: warn
          retention-days: 7
~~~

Đây là **mẫu minh họa**, không phải workflow đã chạy trong project. Runner image/action versions thay đổi; tổ chức có thể pin actions theo **approved commit SHA** và áp dụng policy secrets riêng.

### 20.2. XML file tồn tại không có nghĩa đã chạy tests

Một Gradle task có thể **UP-TO-DATE**, có file report cũ, hoặc discover 0 tests. CI release gate nên kiểm tra:

- Task integration thực sự được **executed** trong run hiện tại khi bắt buộc.
- Tổng tests executed **lớn hơn 0**.
- Required classes/cases hiện diện và không bị skip ngoài policy.
- Failure/error counters và exit code đúng.
- Artifacts gắn commit/run ID hiện tại.

Trong một phiên điều tra, có thể chạy **--rerun-tasks** với task test để loại bỏ nghi ngờ Gradle up-to-date/cache, nhưng không biến việc chạy mọi task không dùng cache thành mặc định vô điều kiện cho tất cả CI.

### 20.3. Upload artifacts dù test fail, giữ pipeline đỏ

**if: always()** giúp lưu báo cáo khi test step fail. Nhưng nó không được làm mất failure status: không dùng **continue-on-error** cho release gate mà không có aggregator/gate giữ nguyên lỗi.

Một artifact đúng cần có test IDs, status, root cause và context thích hợp. Đừng upload full Docker inspect/env dump vì có thể chứa registry credentials, database password hoặc TLS key material.

### 20.4. Bảo mật runner khi tái hiện

CI diagnostic code là code thực thi với quyền runner. Không:

- Chạy untrusted PR code trên self-hosted runner có Docker socket quyền cao, cloud admin token hoặc production secrets.
- Dùng private registry push token để chỉ pull image.
- Tắt TLS verification khi thấy handshake lỗi.
- Xóa Docker resources toàn host trong job diagnostic.

Ưu tiên ephemeral isolated runners, approved image digests, short-lived scoped credentials/OIDC cho trusted jobs, và artifact retention ngắn.

### 20.5. Một báo cáo vận hành không nên gộp mọi lỗi vào flaky

| Kết quả | Điều cần hiển thị |
|---|---|
| PASS | Số integration cases executed, versions, run ID |
| FAIL_TEST | Assertion/invariant/side effect sai, test-safe correlation |
| FAIL_INFRA | Docker/registry/network/runner tài nguyên |
| FAIL_SETUP | Spring context/migration/configuration |
| NOT_RUN | Task không chạy/no test discovered |
| INCONCLUSIVE | Timeout hoặc operation status chưa reconcile |

CI provider có thể có ít trạng thái UI hơn, nhưng report phải giữ nguyên nguyên nhân cho người điều tra.

## 21. Quy trình điều tra có thể giao lại cho người khác

### 21.1. Bước 1 — Xác định chính xác failure

Ghi test class/method, commit SHA, runner, JUnit XML, root exception, phase, environment versions. Không chỉnh source/test setup trước khi giữ được một failure fingerprint.

### 21.2. Bước 2 — Chứng minh suite đã chạy

Kiểm tra Gradle task/Test engine, required suite discovery, executed case count, skipped. Nếu không có test, báo NOT_RUN, không tiếp tục chẩn đoán business invariant.

### 21.3. Bước 3 — Kiểm tra hạ tầng tối thiểu

Docker daemon reachable, images pull, mapped service ports routable từ JVM, PostgreSQL ready, migrations applied, Spring context started. Nếu fail ở bước nào, ghi **FAIL_INFRA/FAIL_SETUP** và xử lý đúng boundary.

### 21.4. Bước 4 — Lập ma trận reproduction

Chạy riêng method, cả class, full sequential, full parallel, CI single test và CI full suite nếu cần. Giữ commit/images/input/seed cố định, thu logs của mỗi cấu hình, không đổi mọi thứ cùng lúc.

### 21.5. Bước 5 — Thu nhỏ failing set

Nếu phụ thuộc thứ tự, dùng minimal A→B. Nếu phụ thuộc concurrency, giữ concurrency profile. Nếu phụ thuộc resource, đo pool/CPU/RAM/disk/network thay vì chỉ giảm load cho tới khi xanh.

### 21.6. Bước 6 — Kiểm chứng data và transaction boundaries

Đối chiếu HTTP response ↔ requestId ↔ persisted rows ↔ stock invariant. Kiểm tra fixture ownership, teardown, test-managed vs service transaction, active background workers, cache keys, outbox/consumer progress.

### 21.7. Bước 7 — Sửa nguyên nhân, không che triệu chứng

Ví dụ:

- Rò fixture → tenant/testRunId riêng và cleanup owned rows.
- Spring bean mutable → reset có chủ đích hoặc stateless design.
- Context URL cũ → đồng bộ container/context lifecycle.
- Async projection → chờ checkpoint bounded.
- JDBC pool exhausted → sửa leak/sizing/parallelism.
- Lost update → guarded SQL/transaction/unique key.
- CI Docker mapping sai → sửa endpoint/host override hợp lệ.

### 21.8. Bước 8 — Chứng minh fix qua regression test

Không chỉ chạy victim B một lần. Chạy lại **minimal reproduction**, full suite theo chế độ từng fail, và cùng CI topology. Ghi số runs/attempts có kiểm soát, giữ failure history để phân biệt fix thật với may mắn.

### 21.9. Bước 9 — Công bố bằng chứng và giới hạn

~~~text
Root cause: stale Redis key shared by tests A and B
Minimal reproduction: A→B, 10/10 FAIL before fix
Fix: per-test tenant/key namespace + owned cleanup
After fix: A→B 20/20 PASS; full suite CI 3 runs PASS
Coverage: PostgreSQL + Redis integration verified
Not covered: production Redis failover, Kafka pipeline
Artifacts: sanitized JUnit XML and test-safe state readback
~~~

Một báo cáo như vậy chính xác hơn “đã tăng timeout và CI xanh”.

## 22. Case study: một test PASS riêng, FAIL full suite trên CI

### 22.1. Bối cảnh và dữ liệu ban đầu

Hệ thống Spring Boot có:

- PostgreSQL Testcontainers dùng cho inventory/reservations.
- Redis cache-aside cho read stock API.
- Kafka outbox/consumer cập nhật projection.
- JUnit test classes gồm InventoryApiIT, CacheInvalidationIT, ReservationReplayIT và ReservationProjectionIT.

Một pipeline:

~~~text
CI full suite:
  CacheInvalidationIT.invalidateOnReserve  PASS
  ReservationReplayIT.sameIdempotencyKey   FAIL

Failure:
  Expected available=3
  Actual available=1
  HTTP first=201, replay=200
~~~

Chạy riêng **ReservationReplayIT.sameIdempotencyKey**: PASS.

### 22.2. Không kết luận vội “CI chạy chậm”

Thêm 3 giây sleep trước assertion vẫn FAIL vì **available thực là 1**. Nếu đó là dữ liệu PostgreSQL đã commit, sleep không làm stock quay trở lại 3. Cần kiểm tra có bao nhiêu rows/requests đã thực sự ghi:

~~~sql
SELECT request_id, reservation_id, sku, quantity
FROM reservations
WHERE tenant_id = :tenant
ORDER BY request_id;
~~~

Giả sử thấy:

~~~text
Row A: requestId=K1, qty=2
Row B: requestId=K2, qty=2
available=1
~~~

Điều này chứng minh **hai business operations khác nhau** đã chạy, chứ không phải chỉ một request replay bị trừ đôi. Bước kế tiếp: ai tạo K1?

### 22.3. Thu nhỏ về test polluter

Thử:

~~~text
ReservationReplayIT alone       20/20 PASS
CacheInvalidationIT alone       20/20 PASS
CacheInvalidationIT → Replay   20/20 FAIL
InventoryApiIT → Replay        20/20 PASS
~~~

Quan sát fixture:

~~~text
CacheInvalidationIT:
  tenant=IT
  sku=SKU-1
  requestId=K1
  writes reservation row, no teardown

ReservationReplayIT:
  tenant=IT
  sku=SKU-1
  requestId=K2
  assumes initial stock=5 in shared row
~~~

**Root cause:** Hai tests dùng **tenant/SKU cố định**, test A không cleanup, B không seed state riêng. Cache invalidation có thể đúng, nhưng fixture isolation sai. Một ứng dụng hoàn toàn có thể trả stock=1 đúng với các operations đã commit.

### 22.4. Sửa đúng lớp

Thay:

~~~java
String tenant = "IT";
String sku = "SKU-1";
~~~

bằng:

~~~java
String tenant = "tenant-it-" + UUID.randomUUID();
String sku = "sku-it-" + UUID.randomUUID();
~~~

Và:

- Setup insert inventory row thuộc tenant/SKU mới trước mỗi method.
- Cleanup reservations/outbox/stock **chỉ theo tenant** của test, sau khi workers đã dừng.
- Redis keys chứa tenant/SKU và được invalidated/cleaned theo đúng namespace.
- Kafka eventId/requestId/consumer progress được tách theo test.
- Không dùng TRUNCATE toàn shared database để reset.

### 22.5. Kiểm tra fix

~~~text
Before:
  A→B: 20/20 FAIL

After:
  B alone: 20/20 PASS
  A→B: 20/20 PASS
  Full suite sequential: 10/10 PASS
  Full suite parallel on CI: 5/5 PASS
~~~

Số lượt là minh họa cho report sau khi **thực sự chạy**; không nên tự bịa số trong báo cáo dự án thật. Một lần xanh không đủ nếu lỗi từng xảy ra với xác suất nhỏ; cần căn cứ vào frequency và mức độ rủi ro để chọn số lượt phù hợp.

### 22.6. Nếu sau fix vẫn có CI-only Connection refused

Đó có thể là **một lỗi độc lập**:

~~~text
PostgreSQLContainer stopped at end of class A
Spring context cached DataSource URL for A
Class B reuses context and connects to stopped port
~~~

Không quay lại tăng sleep hay bỏ fixture isolation. Thu container start/stop, Spring context identity và URL host/port; điều chỉnh container/context lifecycle. **Một pipeline có thể có hai root causes nối tiếp nhau**.

### 22.7. Nếu Kafka projection vẫn đến muộn

Sau HTTP 201 và source DB commit, read model có thể chưa bắt kịp. Nếu contract eventual:

~~~text
POST 201 + DB commit
  → outbox event E
  → publisher
  → Kafka
  → consumer inbox/checkpoint
  → projection row
~~~

Thay Thread.sleep bằng bounded polling theo eventId/projection ID, chờ checkpoint, không ép Kafka đúng một physical record nếu at-least-once delivery. Nhưng nếu API hứa synchronous read-your-writes, test phải giữ assertion tức thì, không nới để che contract violation.

### 22.8. Mẫu báo cáo kết luận

~~~text
Incident: CI full-suite ReservationReplayIT failure
First observed: CI run <run-id>, commit <commit>
Fingerprint: HTTP replay OK but stock expected 3, actual 1
Minimal reproduction: CacheInvalidationIT then ReservationReplayIT
Root cause: shared static tenant/SKU fixture + missing cleanup
Evidence: DB contained two distinct requestIds, matching two operations
Fix: per-test tenant/SKU/UUID; owned cleanup; cache namespace
Validation: minimal repro and full suite, sequential and parallel
Secondary issue: container/context lifecycle investigated separately
No production secrets or customer data in artifacts
Scope not proven: Kafka regional failover, real payment sandbox
~~~

**Bài học:** Test chỉ đỏ trên CI hoặc trong full suite không nhất thiết là một test nhạy timing. Có thể nó đang lộ ra **một sự thật về trạng thái hệ thống không được cô lập**. Sửa **state ownership và boundary evidence** thay vì nới assertion.

## 23. Bảo trì lâu dài: phòng ngừa sự cố tái diễn

### 23.1. Định nghĩa test isolation contract

Mỗi integration test có trách nhiệm:

- Xác định dữ liệu mình **sở hữu**: tenant/SKU/requestId, Redis key prefix, Kafka eventId, storage object prefix.
- Seed fixture được commit trước khi thread/HTTP consumer khác đọc.
- Không thay đổi global state nếu không restore.
- Chờ tasks/async work đạt terminal state hoặc checkpoint trước cleanup.
- Dọn **chỉ tài nguyên thuộc mình** hoặc dùng resource container disposable.
- Assert kết quả theo scope, không query count toàn DB.

Việc một test **PASS nếu chạy đầu tiên** không đủ để chấp nhận merge.

### 23.2. Giảm dùng shared mutable singletons

Các cấu hình có thể được inject thành immutable dependencies; clock/ID generator được kiểm soát qua test configuration riêng; service nên tránh giữ request-specific mutable state trong singleton beans. Nếu cache/feature switch mutable là một phần architecture, thiết kế reset API hoặc namespace có ownership rõ.

### 23.3. Giữ cấu hình CI có thể tái tạo

Lưu/ghi:

~~~text
Java toolchain + Gradle wrapper version
Spring Boot/Testcontainers/JUnit versions
Docker daemon type/version
PostgreSQL/Kafka/Redis image refs and digests
OS/CPU architecture
Spring test profiles
JUnit/Gradle parallelism configuration
Required integration test suites and minimum executed count
~~~

Không hardcode latest tags khắp runner rồi giả định môi trường không thay đổi. Một nâng cấp có chủ đích cần chạy smoke Testcontainers, migration và regression suite trước khi đổi runner chính.

### 23.4. Chia suite theo failure domain

| Suite | Mục tiêu | Runner |
|---|---|---|
| Unit/domain | Business rules và validation | Nhẹ, không cần Docker |
| HTTP/web slice | Routing/security/error mapping | Spring MVC slice |
| PostgreSQL integration | Transaction, constraints, idempotency | Docker/Testcontainers |
| Messaging integration | Outbox/consumer/projection | PostgreSQL + Kafka |
| Storage integration | Object consistency/cleanup | S3-compatible test dependency |
| Concurrency correctness | Race/invariants với N nhỏ | Container + controlled barriers |
| Resource saturation | Pool, timeouts, bulkheads | Runner/config riêng |
| Performance/soak | SLO, leak, sustained load | Hạ tầng đo tách biệt |

Không gọi tất cả các nhóm là cùng một integration test rồi chạy không kiểm soát. Khi suite fail, có thể phân loại nhanh **phần nào của hệ thống được kiểm tra và giới hạn bằng chứng**.

### 23.5. Các anti-pattern cần phát hiện trong review

| Anti-pattern | Vì sao nguy hiểm | Thay bằng |
|---|---|---|
| Chỉ thêm Thread.sleep | Scheduler/cold start thay đổi | Barrier, readiness, Awaitility + deadline |
| Ignore Future exceptions | Test PASS giả | Future.get/collect cause |
| @Order để ép test xanh | Che state dependency | Isolated fixture, independent tests |
| @DirtiesContext mọi nơi | Chậm và không cleanup external state | Reset scoped state, proper lifecycle |
| TRUNCATE shared tables | Xóa dữ liệu test khác | Tenant-owned cleanup/schema riêng |
| Hardcode localhost:5432 | Sai network/port trên CI | Testcontainers dynamic URL |
| Disable Docker helper/skip tests | NOT_RUN bị báo PASS | Fix daemon/permissions/cleanup |
| Tắt TLS verification | Lộ credentials/rủi ro MITM | CA/trust configuration |
| Bỏ assertion stock khi flaky | Che oversell | Verify invariants, fix race |
| Thay error SQL thành business 409 | Che infrastructure failure | Typed error classification |
| Rerun đến khi xanh | Mất failure evidence | Track failure rate/fingerprint |
| Dùng cùng Kafka group cho mọi test | Offset contamination | Namespace/group policy rõ |
| Tin container running là DB ready | Startup timing khác nhau | Protocol readiness + migrations |
| Snapshot exact UUID/time | Nondeterminism | Validate format/relation |
| Tăng Hikari max vô hạn | Dồn pressure sang DB | Resource sizing/leak diagnosis |

### 23.6. Có owner cho từng failure domain

Một quy trình xử lý hiệu quả phân quyền:

- **Feature team:** business invariant/API contract, idempotency, service transactions.
- **Test infrastructure owner:** fixture utilities, context/container lifecycle, JUnit configuration.
- **Platform/CI team:** runner, Docker daemon, registry, network, resource budgets.
- **Messaging/storage owners:** consumer checkpoints, object store lifecycle, retry semantics.
- **Security team:** secrets/runner trust boundary/TLS policy.

Owner hỗ trợ phối hợp, không được biến thành đổ lỗi: một bug có thể đi qua nhiều ranh giới; evidence/correlation ID giúp các nhóm nối dữ liệu.

### 23.7. Quarantine test và release gate

Nếu một test rất flaky nhưng kiểm tra invariant quan trọng (ví dụ **không double charge, không oversell**), xóa/skip vĩnh viễn để pipeline xanh tạo blind spot.

Quarantine (nếu chính sách cho phép) nên:

- Có issue, owner, failure fingerprint, deadline sửa.
- Có test/report riêng vẫn chạy và giữ failure history.
- Không tuyên bố suite coverage đầy đủ khi test bị skip.
- Không che rủi ro release nếu test bảo vệ critical financial/data safety invariant.
- Có regression test xác định trước khi unquarantine.

**Quarantine là trạng thái điều phối minh bạch, không phải giải pháp kỹ thuật cho bug.**

### 23.8. Khi sửa test, kiểm chứng không làm mất độ mạnh

Ví dụ test cũ:

~~~java
assertEquals(3, availableStock());
~~~

Sau vài lần flaky, một developer sửa thành:

~~~java
assertTrue(availableStock() >= 0);
~~~

Test mới có thể PASS kể cả stock=1, dù request chỉ trừ 2 từ 5. **Đây là regression về chất lượng assertion.** Thay bằng fixture isolation/transaction synchronization, và giữ exact expected value cùng conservation equation.

### 23.9. Một chính sách sửa test có trách nhiệm

1. Giữ failure report trước khi sửa.
2. Viết root-cause hypothesis có thể kiểm nghiệm.
3. Tạo minimal reproduction hoặc deterministic failure injection.
4. Chỉ sửa đúng state/lifecycle/scheduling/config.
5. Giữ business invariant assertions ít nhất mạnh như cũ.
6. Chạy lại các modes từng fail (full suite/parallel/CI).
7. Đưa seed, run IDs và phạm vi đã verify vào PR.
8. Review ảnh hưởng tới security/runner quyền và cleanup.

## 24. Bài tập thực hành chẩn đoán lỗi

### Bài tập A — Xây ma trận khi test B FAIL sau A

Given:

~~~text
B riêng: 20/20 PASS
Full suite: 10/10 FAIL
A→B: 10/10 FAIL
C→B: 10/10 PASS
~~~

Hãy:

1. Xác định victim/polluter candidate.
2. Lập checklist state trước/sau A: PostgreSQL rows, Redis keys, static fields, Spring context identity, background workers.
3. Giải thích vì sao không kết luận A là bug duy nhất nếu B phụ thuộc vào fixture có sẵn.
4. Thiết kế minimal A→B reproduction độc lập với toàn suite.
5. Nêu một fix đúng và một fix sai (ví dụ thêm @Order).
6. Viết báo cáo root cause có evidence, không chỉ nói flaky.

**Tiêu chí đạt:** Có reproduction kiểm tra order dependency, không giải quyết bằng sleep hoặc thay expected.

### Bài tập B — Spring TestContext và singleton mutable

Cho:

~~~java
@Component
class Flags {
    private boolean enabled;
    void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }
    boolean isEnabled() {
        return enabled;
    }
}
~~~

Test A bật enabled=true nhưng không restore; test B mặc định phải false. Hai tests dùng Spring context được cache.

Hãy:

- Giải thích vì sao chạy riêng PASS nhưng full suite FAIL.
- So sánh reset bean state, test configuration riêng, immutable config và @DirtiesContext.
- Nêu tại sao @DirtiesContext không reset Java static mutable state hay Redis.
- Đề xuất cách làm các test độc lập khi chạy parallel.
- Viết một failure assertion chứng minh B nhìn thấy state leak trước fix.

**Tiêu chí đạt:** Không sử dụng context reset toàn cục như giải pháp mặc định cho mọi test.

### Bài tập C — DataSource trỏ tới PostgreSQLContainer đã dừng

Tình huống:

~~~text
Class A starts Postgres container port 32791
Spring context C creates DataSource for port 32791
Class A ends; container A stops
Class B starts and reuses context C
JDBC connection refused on 32791
~~~

Hãy:

1. Phân biệt Docker daemon failure với Spring context/container lifecycle mismatch.
2. Xác định logs/IDs cần thu: container start/stop, context key, JDBC host/port, timestamps.
3. Thiết kế shared container lifecycle hoặc context per class phù hợp.
4. Nêu vì sao @DynamicPropertySource vẫn chưa đủ nếu cached context sống lâu hơn container.
5. Thiết kế test regression chạy cả A→B.

**Tiêu chí đạt:** Không sửa bằng hardcode localhost:5432 hoặc tăng JDBC timeout vô hạn.

### Bài tập D — @Transactional fixture vô hình với HTTP server

Test method:

~~~java
@Transactional
@Test
void testApi() {
    jdbc.update("INSERT INTO inventory_stock ...");
    // HTTP client calls server at RANDOM_PORT
    // Server queries in another thread/transaction.
}
~~~

Hãy:

- Giải thích vì sao PostgreSQL READ COMMITTED có thể không thấy insert chưa commit.
- Phân biệt MockMvc same-thread với real HTTP server thread.
- Thiết kế committed fixture setup trước HTTP call.
- Kiểm tra service @Transactional qua Spring proxy.
- Sau API completion, assert row/stock authoritative state.
- Cleanup rows thuộc tenant riêng, không dựa vào test rollback cho Kafka/S3.

**Tiêu chí đạt:** Test đúng cả khi JVM/test thread và server thread khác nhau.

### Bài tập E — Fixture pollution trong parallel tests

Hai classes cùng dùng:

~~~text
tenant=TEST
sku=SKU-1
initial stock=5
~~~

Class A giữ 2 hàng rồi teardown TRUNCATE toàn bảng; class B vừa INSERT/SELECT và bị mất row.

Hãy:

1. Xây hai fixtures có tenant/SKU/testRunId riêng.
2. Thiết kế cleanup theo ownership và FK order.
3. Giải thích vì sao TRUNCATE CASCADE gây hỏng test khác.
4. Assert count theo tenant/requestId thay vì toàn database.
5. Đề xuất strategy nếu shared schema không thể bảo đảm isolation.

**Tiêu chí đạt:** A và B PASS khi chạy đồng thời mà không phải khóa toàn bộ suite.

### Bài tập F — Kafka projection chưa cập nhật sau HTTP 201

Given:

~~~text
HTTP 201
Source reservation committed
Outbox event E exists
Kafka consumer has not processed E
Projection row count=0
~~~

Hãy:

- Xác định liệu contract là eventual consistency hay read-your-writes.
- Nếu eventual, dùng bounded polling Awaitility theo eventId/expected projection IDs.
- Chờ consumer checkpoint/offset hoặc terminal marker phù hợp.
- Gửi lại E, kiểm tra consumer dedup.
- Nêu vì sao Thread.sleep(200) không chứng minh projection đã xong.
- Nếu contract là synchronous read-your-writes, giải thích vì sao không được tự nới assertion.

**Tiêu chí đạt:** Assertion đúng semantics và không bỏ qua consumer side effect failure.

### Bài tập G — Future exceptions bị che trong test song song

Tám worker trả:

~~~text
T1-T3 COMMITTED
T4-T6 BUSINESS_REJECTED
T7 SQLException: connection pool timeout
T8 Future cancelled
~~~

Một developer đếm tổng stock=0 và kết luận PASS.

Hãy:

1. Thu đủ tám Future.get results với deadline.
2. Phân biệt business rejection, exception, cancellation, timeout.
3. Giữ root cause và requestId của T7/T8.
4. Đợi executor shutdown/awaitTermination.
5. Không cleanup fixture khi writer còn sống.
6. Assert stock và persistedRequestIds **chỉ sau quiescence**.
7. Giải thích vì sao kết quả phải FAIL dù stock cuối bằng 0.

**Tiêu chí đạt:** Không map SQLException thành out-of-stock, không coi Future.isDone là success.

### Bài tập H — CI có Docker CLI nhưng thiếu daemon hoặc sai network

Hai logs:

~~~text
Run 1: docker --version succeeds
       docker info cannot connect to daemon

Run 2: docker info succeeds
       Testcontainers starts PostgreSQL
       JDBC connection refused at localhost:32791
~~~

Hãy:

- Phân loại hai boundary khác nhau.
- Viết preflight Docker API không log credentials.
- Với DinD, giải thích DOCKER_HOST vs TESTCONTAINERS_HOST_OVERRIDE.
- Xác định JVM chạy ở host/job container nào, mapped port ở đâu.
- Không disable TLS verification hoặc dùng localhost:5432 tùy tiện.
- Nêu bằng chứng phải có trước khi điều tra business SQL.

**Tiêu chí đạt:** Chẩn đoán Docker API và JDBC network độc lập, không nhầm là lỗi application cùng loại.

### Bài tập I — Timezone, Clock và random seed

Test hết hạn reservation đúng 30 phút chỉ fail trên Linux CI:

~~~text
Local timezone: Asia/Ho_Chi_Minh
CI timezone: UTC
Java Clock: system default
PostgreSQL created_at: clock_timestamp()
Expected local formatted: 2026-12-12 12:30
~~~

Hãy:

1. Xác định khác biệt giữa Instant, LocalDateTime và ZoneId.
2. Ghi rõ business expiry relation theo một authoritative clock.
3. Dùng Clock.fixed trong domain test để kiểm tra +30 phút.
4. Với PostgreSQL time source, kiểm tra timestamp persisted theo đúng contract/tolerance.
5. Không tăng tolerance lên nhiều giờ để “fix” timezone.
6. Ghi random seed cho các input được sinh ngẫu nhiên.

**Tiêu chí đạt:** Tests deterministic theo contract và không dựa vào default timezone của runner.

### Bài tập J — Report có file XML nhưng 0 test đã chạy

CI:

~~~text
Gradle BUILD SUCCESSFUL
build/test-results/integrationTest/TEST-Old.xml exists
Executed integration tests in current run: 0
CI dashboard green
~~~

Hãy:

- Kiểm tra task, JUnit engine, test filters, tags và source sets.
- Bật gate phân biệt current-run report và stale artifact.
- Kiểm tra required suites/cases và executed count lớn hơn 0.
- Trong một phép điều tra, dùng --rerun-tasks có chủ đích để loại nghi ngờ up-to-date.
- Dùng artifact upload even-on-failure nhưng giữ test step nonzero status.

**Tiêu chí đạt:** Kết luận **NOT_RUN**, không gọi PASS.

### Bài tập K — CI resource saturation và lock waits

Một runner có:

~~~text
Gradle test forks: 3
JUnit classes parallel per fork: 4
Hikari maxPoolSize per context: 10
Shared PostgreSQL max_connections: lower than peak demand
~~~

Hãy:

1. Tính peak potential connections theo context.
2. Ghi active/pending/idle của Hikari và PostgreSQL active connections.
3. Phân biệt pool acquisition timeout với PostgreSQL lock timeout.
4. Kiểm tra có connection leak, pending requests hoặc GC/CPU throttling không.
5. Tách correctness race suite khỏi capacity/stress suite.
6. Không nới expected business rejections để tính connection timeout thành PASS.

**Tiêu chí đạt:** Có chẩn đoán capacity có số liệu thay vì tăng JDBC timeout vô hạn.

### Bài tập L — Viết postmortem và regression test

Một full-suite CI test fail ngẫu nhiên 4/50 runs, lỗi thực là read model chưa bắt kịp consumer và đôi khi dùng lại eventId từ fixture trước.

Hãy:

1. Định nghĩa failure fingerprint + evidence IDs.
2. Chứng minh source DB commit và consumer checkpoint khác thời điểm.
3. Đề xuất eventId/testRunId riêng cho mỗi fixture.
4. Thêm Awaitility deadline cho eventual projection theo business contract.
5. Test duplicate redelivery bằng same eventId để chứng minh dedup.
6. Chạy lại minimal reproduction và full-suite CI nhiều lượt, báo tỷ lệ thật.
7. Tạo incident report với root cause, fix, validation, coverage và hạn chế.
8. Không tự động skip test vĩnh viễn hay chỉ cập nhật baseline để pipeline xanh.

**Tiêu chí đạt:** Có một regression test đúng boundary, báo cáo được vì sao test trước đó flaky, và giữ assertion đủ mạnh để bắt lỗi consumer thật.

## 25. Checklist điều tra test chỉ FAIL trên CI hoặc full suite

### 25.1. Ngay khi lỗi xuất hiện

- [ ] Có **commit SHA, CI run ID, test class/method và test phase**.
- [ ] Đã lưu first failing JUnit XML/logs trước khi rerun.
- [ ] Có exception class/root cause và error fingerprint, không chỉ tên AssertionError.
- [ ] Có expected/actual values và HTTP/DB/correlation IDs test-safe.
- [ ] Có runner OS/architecture, JDK/Gradle/Spring/Testcontainers versions.
- [ ] Có Docker daemon version và image references/digests khi cần.
- [ ] Không log JWT, registry token, database password, Docker cert private key hay PII.
- [ ] Phân biệt **failure of test execution** với **no test executed**.
- [ ] Không sửa assertion hoặc tăng timeout trước khi giữ evidence.

### 25.2. Tái hiện có kiểm soát

- [ ] Đã chạy method riêng, class riêng, full sequential, full parallel và CI mode thích hợp.
- [ ] Mỗi phép thử ghi pass/fail count và failure fingerprint.
- [ ] Chỉ đổi một biến có lý do mỗi lần hoặc ghi lại rõ mọi thay đổi.
- [ ] Random seed, fixture IDs, timezone, locale và profiles được ghi lại.
- [ ] Chỉ sử dụng **Gradle --tests** khi task source set/test discovery đã được xác minh.
- [ ] Đã kiểm tra Gradle test forks riêng với JUnit method/class parallelism.
- [ ] Đã xét executor/Kafka/scheduled workers ngay cả khi JUnit parallel OFF.
- [ ] Nếu B FAIL sau A, đã thử minimal A→B reproduction.
- [ ] Nếu lỗi chỉ xảy ra đồng thời, reproduction giữ load/overlap cần thiết.
- [ ] Chưa kết luận “đã hết” chỉ từ một hoặc vài lần rerun PASS.

### 25.3. Spring TestContext và state trong JVM

- [ ] Hiểu khi nào ApplicationContext được cache/reuse giữa classes.
- [ ] Đã kiểm tra mutable singleton beans, static variables và ThreadLocal.
- [ ] Mock/stub reset lifecycle phù hợp framework version được dùng.
- [ ] Không dùng @DirtiesContext để thay cleanup DB/Redis/Kafka/S3.
- [ ] Nếu @DirtiesContext được dùng, có lý do cụ thể về context mutation.
- [ ] Đã kiểm tra System properties/feature flags có được restore trong finally không.
- [ ] Test không giả rằng refresh context sẽ reset Java static state.
- [ ] Nếu dùng @DynamicPropertySource, container lifecycle không ngắn hơn cached DataSource.
- [ ] Không có context trỏ tới Docker port/container đã dừng.
- [ ] Không gọi @Transactional service bằng self-invocation bỏ qua Spring proxy.

### 25.4. PostgreSQL, fixture, transactions

- [ ] Test dùng PostgreSQL thật nếu cần chứng minh transaction/locking/constraints.
- [ ] Migrations chạy đúng database/schema/version và đã hoàn tất.
- [ ] Fixture có tenant/SKU/requestId/testRunId riêng, không cố định toàn suite.
- [ ] Seed data đã commit trước khi HTTP server/background threads cần đọc.
- [ ] Không mặc định test-managed rollback bao trùm HTTP/ExecutorService/Kafka threads.
- [ ] Queries dùng tenant/testRunId/requestId scope, không count toàn DB.
- [ ] Không dùng TRUNCATE shared schema khi tests chạy parallel.
- [ ] Teardown dọn đúng FK/child-parent order cho rows thuộc test.
- [ ] Không xóa fixture khi background worker vẫn có thể commit.
- [ ] Unique/idempotency constraints được xác minh khi chúng là business invariant.
- [ ] Business rejection rollback không để lại orphan reservation/outbox.
- [ ] Per-task success IDs khớp persisted IDs; stock conservation được kiểm tra đúng giả định.
- [ ] SQL/connection/lock timeouts không bị map thành business rejection.

### 25.5. Kafka, Redis, HTTP stub, object storage

- [ ] Redis keys được namespace theo tenant/test run; không FLUSHALL vào shared Redis.
- [ ] Cache invalidation/TTL được kiểm tra khi fixture DB thay đổi.
- [ ] Kafka eventId/aggregateId và consumer group policy phù hợp scenario.
- [ ] Auto.offset.reset không bị hiểu nhầm là reset committed consumer offsets.
- [ ] Consumer progress/checkpoint được quan sát trước final eventual assertions.
- [ ] Duplicate/redelivery được xử lý idempotent theo eventId nếu contract at-least-once.
- [ ] Không dùng Thread.sleep làm bằng chứng consumer hoàn tất.
- [ ] Không assert no async side effect chỉ dựa vào một khoảng im lặng rất ngắn.
- [ ] Fake HTTP server không share queue responses giữa parallel tests ngoài ý muốn.
- [ ] HTTP requests được correlate theo requestId/path chứ không dựa vào arrival order vô điều kiện.
- [ ] S3 object keys/multipart state được tách theo test và cleanup theo ownership.
- [ ] Network timeout sau commit được coi là **UNKNOWN** cho tới khi reconcile.

### 25.6. Docker, image, network, runner resources

- [ ] Docker daemon thật sự reachable từ JVM user, không chỉ CLI tồn tại.
- [ ] Docker socket/TLS/DOCKER_HOST phù hợp topology và trust policy.
- [ ] Image pull auth, manifest/platform, registry DNS/TLS/rate limit được kiểm chứng.
- [ ] Docker runner OS/arch và image digests được ghi để reproduce.
- [ ] Container STARTED không bị coi là DB/Kafka READY.
- [ ] Application/JDBC dùng getJdbcUrl/getHost/getMappedPort đúng từ JVM location.
- [ ] TESTCONTAINERS_HOST_OVERRIDE chỉ đặt khi thực sự cần.
- [ ] Container lifecycle được điều phối với Spring context caching.
- [ ] Resource reaper/Ryuk không bị tắt mà thiếu cleanup thay thế.
- [ ] Đã đo CPU/RAM/disk/inode/GC/GC pauses khi timeout phụ thuộc CI.
- [ ] Hikari pool active/pending/idle và DB connection/lock waits được xem xét.
- [ ] Gradle forks/JUnit parallelism và number of containers tương thích quota runner.
- [ ] Không dùng docker prune toàn host hoặc disable TLS verification để sửa nhanh.
- [ ] Không cấp Docker host socket/cloud admin secrets cho untrusted PR jobs.

### 25.7. Assertions, logs và báo cáo

- [ ] JUnit task thực sự chạy **executed tests > 0**, không phải NOT_RUN.
- [ ] HTTP response code/body và authoritative DB state được cross-check.
- [ ] Không chỉ assert status 2xx/4xx khi business error codes có ý nghĩa.
- [ ] Không dùng mock repository invocation thay chứng cứ transaction commit.
- [ ] Mọi Future đều được get/handled; exception cause không bị bỏ qua.
- [ ] Timeout/cancel không mặc định nghĩa là transaction rollback.
- [ ] Worker termination/quiescence được xác minh trước final DB readback.
- [ ] Async assertions dựa vào contract strong vs eventual consistency.
- [ ] Không pin UUID/timestamp ngẫu nhiên hoặc unordered list order vô căn cứ.
- [ ] JUnit XML/HTML logs được giữ kể cả khi test fail, không làm pipeline xanh giả.
- [ ] Report phân biệt FAIL_TEST, FAIL_INFRA, FAIL_SETUP, NOT_RUN, INCONCLUSIVE.
- [ ] Artifacts không chứa secrets, được cấp quyền đọc/retention hợp lý.
- [ ] Có minimal reproduction/failure injection kiểm chứng fix.
- [ ] Sửa lỗi không làm yếu conservation/idempotency/authorization assertions.
- [ ] Ghi rõ scope đã kiểm tra và những ranh giới chưa được chứng minh.

### 25.8. Khi chốt một sự cố

- [ ] Root cause được giải thích bằng bằng chứng, không chỉ giả thuyết.
- [ ] Biết test nào pollute hoặc dependency nào chưa ready, không chỉ nói flaky.
- [ ] Có fix cụ thể cho state/transaction/lifecycle/network/resources.
- [ ] Đã chạy lại minimal reproduction và CI mode từng fail.
- [ ] Có regression test hoặc contract assertion chống tái diễn.
- [ ] Không ẩn lịch sử fail bằng rerun-until-green.
- [ ] Không quarantine/skip vô thời hạn một test bảo vệ invariant quan trọng.
- [ ] Có owner, action items và review khi đổi image/CI runner/parallelism.

## 26. Tổng kết: một phương pháp điều tra có thể lặp lại

Hãy nhớ chuỗi suy luận:

~~~mermaid
flowchart TD
    A[Phát hiện lỗi CI/full suite] --> B[Thu first failure evidence]
    B --> C[Chứng minh test đã chạy]
    C --> D[Kiểm tra Docker/DB/context readiness]
    D --> E[Ma trận single vs full, sequential vs parallel]
    E --> F[Minimal reproduction / controlled interleaving]
    F --> G[Đối chiếu response với authoritative state]
    G --> H[Phân loại state leak, lifecycle, race, infra, regression]
    H --> I[Fix đúng boundary và giữ assertions mạnh]
    I --> J[Regression: minimal case và full CI suite]
    J --> K[Sanitized report + owners + follow-up]
~~~

Một test **PASS khi chạy riêng nhưng FAIL khi full suite** là tín hiệu về shared state, context/container lifecycle, fixture, scheduling hoặc capacity — không phải lý do tự động thêm @Order hay @DirtiesContext mọi nơi. Một test **PASS local nhưng FAIL trên CI** cần so sánh đúng JDK, Docker API, image, network, mapped ports, migrations, timezone, credentials và resource budgets trước khi quy lỗi cho business code. Một test **lúc đỏ lúc xanh** phải giữ run ID/seed/exception fingerprint, chứ không rerun cho đến khi có một lần xanh.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, bằng chứng đáng tin đến từ **JUnit results đã thực thi, Spring TestContext được quản lý đúng, PostgreSQL Testcontainers thật, fixtures đã commit và cô lập, transaction/rollback readback, HTTP/service contract, Kafka/consumer checkpoints và đầy đủ per-task outcomes**. Với những operations có timeout sau network request, hãy phân biệt **client-observed failure** với **server-committed outcome** và reconcile theo idempotency key trước khi tuyên bố kết quả cuối.

**Nguyên tắc cuối cùng:** Đừng sửa một test đỏ bằng cách làm assertion yếu đi, che exception, tăng sleep vô điều kiện hoặc bỏ qua suite trên CI. Hãy tìm **bằng chứng đầu tiên sai ở ranh giới nào**, tái hiện được điều kiện tạo lỗi, sửa đúng nguyên nhân và kiểm tra lại trong chính môi trường từng thất bại. Đó là cách biến kiểm thử tích hợp từ một pipeline dễ flaky thành **bộ bằng chứng ổn định, có thể chẩn đoán và đáng tin khi bảo trì lâu dài**.
