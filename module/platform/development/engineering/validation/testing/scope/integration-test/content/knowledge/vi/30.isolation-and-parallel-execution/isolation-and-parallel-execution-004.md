# Khóa tài nguyên không thể chia sẻ an toàn

## 1. Vấn đề: test đúng khi chạy riêng, sai khi chạy cùng nhau

Một nhóm phát triển nền tảng học tập có ba integration test:

- `EnrollmentApiIT` tạo ghi danh và kiểm tra row mới trong PostgreSQL.
- `NotificationListenerIT` publish `EnrollmentCreated` lên Kafka, đợi consumer cập nhật bảng thông báo.
- `ReconciliationJobIT` dọn dữ liệu thử nghiệm, chạy tác vụ đối soát và xác minh trạng thái cuối.

Khi mỗi test chạy riêng, chúng đều xanh. Sau khi bật chạy song song trong JUnit và CI, kết quả bắt đầu không ổn định:

1. Test đối soát xóa rows hoặc reset sequence đúng lúc test API đang đọc.
2. Test Kafka dùng chung consumer group và topic, nên một test nhận message của test khác.
3. Hai test cùng `WireMockServer`; test A reset stub ngay khi test B đang gọi.
4. Một test đổi `TimeZone.setDefault(...)` hoặc system property, làm test khác parse thời gian khác mong đợi.
5. Một test khởi động/dừng resource dùng chung khi test khác vẫn đang sử dụng.

Điểm chung không nằm ở một assertion sai: **các test đang sửa trạng thái hoặc vòng đời của một tài nguyên mà chúng không được phép sử dụng đồng thời**.

Bài này hướng dẫn xác định những tài nguyên đó, chọn mức cô lập phù hợp và khóa đúng phạm vi bằng JUnit Jupiter, Spring TestContext, Testcontainers và các cơ chế khác khi cần. Nó thuộc chương **Cô lập và thực thi song song** trong module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, nơi chúng ta học thiết kế kiểm thử tích hợp API, service, database, messaging và phụ thuộc ngoài sao cho bộ test đáng tin cậy trong CI.

**Nguyên tắc trọng tâm:** ưu tiên làm cho các test *không cần chia sẻ mutable state*. Chỉ khóa những tài nguyên thực sự không thể cô lập hoặc chia sẻ an toàn, và chỉ trong thời gian cần thiết.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện tài nguyên chia sẻ theo danh tính, dữ liệu, cấu hình và vòng đời.
2. Phân biệt test data isolation, serialization bằng khóa, production locking và giới hạn đồng thời.
3. Dùng `@ResourceLock` với `READ`/`READ_WRITE` của JUnit Jupiter để điều phối test trong cùng phạm vi engine.
4. Giải thích khi nào dùng `@Isolated`, khi nào lock theo key, khi nào tách tài nguyên.
5. Áp dụng đúng cách cho PostgreSQL, Kafka, RabbitMQ, Redis, WireMock, filesystem, system properties và static state.
6. Hiểu vì sao JUnit lock **không** bảo vệ nhiều JVM, Maven/Gradle forks hoặc CI jobs khác nhau.
7. Thiết kế fixture và cleanup để tránh database/broker state bị nhiễm chéo.
8. Kiểm tra lifecycle Spring ApplicationContext, Testcontainers và tác vụ background.
9. Dùng deadline, latch, metrics và readback trạng thái thay vì `Thread.sleep` để giảm flaky tests.
10. Chọn cơ chế khóa/cô lập có phạm vi hẹp nhất vẫn bảo vệ đúng bất biến.

## 2. “Tài nguyên không thể chia sẻ an toàn” là gì?

Một tài nguyên không thể chia sẻ an toàn khi hai test có thể cùng sử dụng nó, nhưng ít nhất một test thay đổi trạng thái/vòng đời và thay đổi ấy làm kết quả test kia phụ thuộc thời điểm thực thi.

Tài nguyên không nhất thiết là một đối tượng Java. Nó có thể là **một tên**, **một bản ghi**, **một cổng**, **một topic** hoặc **một cấu hình toàn process**.

| Loại | Ví dụ thực tế | Tranh chấp |
| --- | --- | --- |
| Dữ liệu nghiệp vụ | Row có email `learner@example.test` cố định | Cùng INSERT/DELETE hoặc assert count |
| Database cấu trúc | `TRUNCATE enrollments`, migration DDL | Test khác đọc/ghi bảng |
| Broker namespace | Kafka topic `enrollment-events-test` | Reset offsets, consume nhầm |
| Messaging topology | Rabbit queue `grading.jobs.it` | Purge/xóa queue khi listener khác chạy |
| Shared server | Một WireMock server và stub registry | `resetAll()` xóa stub test khác |
| Cache | Redis key `course:123`, `FLUSHDB` | Xóa hoặc ghi đè trạng thái dùng chung |
| Global JVM setting | `Locale.setDefault`, `TimeZone.setDefault` | Test khác chạy với setting sai |
| Static/shared bean | Static counter, singleton mutable map | Assertion phụ thuộc interleaving |
| Filesystem | `target/integration/output.csv` | Ghi đè, xóa, đọc file đang dở |
| Network | Port cố định, shared mock TCP server | Bind conflict, stop server |
| External account | Sandbox tenant/token/quota chung | Kết quả và rate limit ảnh hưởng nhau |
| Resource lifecycle | Shared Testcontainer/context | Container bị stop giữa test |

### Tự hỏi trước khi đặt khóa

- **Identity:** Hai test có thực sự truy cập cùng tài nguyên không?
- **Mutability:** Một test có ghi/xóa/reset hoặc đổi cấu hình/vòng đời không?
- **Isolation:** Có thể cấp tenant ID, schema, topic, queue, keyspace, port hay file path riêng không?
- **Scope:** Tài nguyên nằm trong một JVM, một process khác, một shared container hay toàn CI cluster?
- **Contract:** Test cần bảo vệ hành vi production khi concurrent hay chỉ cần tránh fixture đạp nhau?

Hai test cùng dùng một PostgreSQL server **không nhất thiết** tranh chấp nếu dữ liệu và schema được cô lập đúng. Ngược lại, hai test dùng hai Java beans khác nhau nhưng cùng Redis database và cùng một key vẫn có thể tranh chấp.

## 3. Cô lập, khóa, giới hạn đồng thời và thứ tự thực thi không giống nhau

| Cơ chế | Mục tiêu | Khi phù hợp | Không giải quyết |
| --- | --- | --- | --- |
| **Cô lập** tài nguyên | Tách state/namespace giữa tests | Mỗi test có unique IDs, schema, topic | Lỗi production khi hai requests cập nhật cùng row |
| **Khóa** test resource | Không cho các test xung đột cùng chạy | Global JVM property, shared admin operation | Cross-process nếu khóa chỉ trong JUnit |
| **Giới hạn đồng thời** | Giới hạn số tác vụ vào dependency | Semaphore, bounded executor | Không tự ngăn hai test sửa cùng key |
| **Quy định thứ tự test** | Chạy A rồi B theo schedule | Một chuỗi kịch bản cố ý có phụ thuộc | Cô lập state hoặc xử lý race trong app |
| **Khóa DB nghiệp vụ** | Đồng bộ transactions/rows | `SELECT FOR UPDATE`, optimistic lock | Java test fixture/HTTP stub registry |
| **Idempotency** | Ngăn side effect trùng khi replay | Retry/event consumers | Không giữ filesystem sạch giữa tests |

Một biện pháp ưu tiên:

```text
1. Tạo namespace/fixture riêng cho mỗi test?
   Có  → Không khóa, chạy song song.
   Không
    ↓
2. Có thể tách resource theo class/worker/CI shard?
   Có  → Giới hạn thời gian giữ và chủ sở hữu.
   Không
    ↓
3. Các contenders có ở cùng một JUnit Jupiter execution scope?
   Có  → @ResourceLock theo key chính xác.
   Không
    ↓
4. Cần cross-process lock/coordinator hoặc tách CI jobs.
    ↓
5. Nếu không chứng minh được an toàn: chạy nhóm test độc quyền.
```

**Khóa là biện pháp cô lập lịch thực thi**, không phải một cách “sửa” production data race. Nếu endpoint phải xử lý hai requests ghi danh cùng lúc, integration test vẫn phải tạo concurrency thật và xác minh unique constraint/idempotency. Không khóa hai requests đó để khiến test xanh.

## 4. Bản đồ ranh giới: khóa nằm ở đâu?

```mermaid
flowchart LR
    CI["CI job / shard A"] --> JVM1["JVM test fork 1"]
    CI --> JVM2["JVM test fork 2"]
    JVM1 --> JUNIT1["JUnit Jupiter engine"]
    JVM2 --> JUNIT2["JUnit Jupiter engine"]
    JUNIT1 --> T1["EnrollmentIT"]
    JUNIT1 --> T2["ReconciliationIT"]
    JUNIT2 --> T3["OtherFixtureIT"]
    T1 --> DB[("Shared PostgreSQL")]
    T2 --> DB
    T3 --> DB
    T1 --> BROKER[("Shared Kafka / RabbitMQ")]
    T3 --> BROKER
    LOCK["JUnit @ResourceLock('db-admin')"] -. "Điều phối trong engine tương ứng" .-> JUNIT1
```

`@ResourceLock` của JUnit điều phối những test nodes tham gia **cùng hệ thống scheduler/lock của JUnit Jupiter trong phiên thực thi đó**. Nó không phát một distributed lock vào PostgreSQL, Redis hay Kafka.

Hệ quả:

1. Hai methods trong cùng test engine có cùng resource key có thể được điều phối để không tranh nhau.
2. Hai JVM forks có hai bộ locks độc lập, kể cả cùng literal key.
3. Hai CI jobs trên hai máy hoàn toàn không nhìn thấy JUnit lock của nhau.
4. Một background worker do Spring tạo không tự bị chặn chỉ vì JUnit test đang giữ `@ResourceLock`.
5. Một tiến trình ngoài như migration tool không tuân theo JUnit lock.

Đây là lý do **phải biết phạm vi sở hữu tài nguyên trước khi chọn khóa**.

## 5. Parallel execution của JUnit Jupiter

JUnit Jupiter có khả năng thực thi test song song khi được cấu hình. Khi tính năng này không bật, suite có thể chạy nối tiếp và che các vấn đề cô lập.

### Cấu hình tham khảo

```properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
junit.jupiter.execution.parallel.config.strategy = fixed
junit.jupiter.execution.parallel.config.fixed.parallelism = 4
```

Đây là nội dung minh họa của `junit-platform.properties`, **không phải yêu cầu tạo file cấu hình ngoài hai file được giao**. Engine/version và test runner phải thật sự sử dụng các properties này; kiểm tra báo cáo JUnit/Gradle/Maven để xác nhận suite có chạy concurrent. Parallelism là số worker target của engine, không phải lời hứa mọi test đều chạy đúng cùng lúc.

### Gắn policy ở test

```java
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

@Execution(ExecutionMode.CONCURRENT)
class EnrollmentApiIT {
    // ...
}
```

Annotation `@Execution(CONCURRENT)` diễn đạt mong muốn được chạy đồng thời khi engine/config cho phép; nó không cấp quyền bỏ qua `@ResourceLock`. Những trường hợp như `@TestInstance(PER_CLASS)` hoặc `@TestMethodOrder` có thể ảnh hưởng default concurrency của test methods tùy JUnit version/configuration; nên khai báo rõ policy và xác minh bằng một test có latches khi cần.

### Không nhầm hai loại parallelism

- **JUnit parallelism:** nhiều test nodes trong một engine.
- **Build parallelism:** Gradle workers, Maven forks, nhiều modules, nhiều CI shards.

Thử nghiệm một engine với một lock không chứng minh an toàn khi build chạy nhiều JVM forks cùng truy cập một database/broker.

## 6. @ResourceLock: cơ chế khóa tài nguyên của JUnit

JUnit Jupiter cung cấp `@ResourceLock` và `ResourceAccessMode` để khai báo key tài nguyên một test cần sử dụng.

### Khóa ghi độc quyền

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@Execution(ExecutionMode.CONCURRENT)
class SharedCatalogIT {

    @Test
    @ResourceLock(
        value = "learning-platform:shared-catalog",
        mode = ResourceAccessMode.READ_WRITE
    )
    void rebuildsSharedCatalogIndex() {
        // Reset/rebuild chỉ mục dùng chung giữa các test.
    }
}
```

Các test khác truy cập cùng catalog phải **khai báo đúng cùng key** với mode tương thích; annotation ở một test đơn lẻ không khóa được những code không đăng ký resource key.

### READ và READ_WRITE

| Mode | Ý nghĩa | Cùng key khi chạy song song |
| --- | --- | --- |
| `READ` | Test chỉ đọc state mà contract cho phép nhiều readers | Có thể cùng chạy với `READ` |
| `READ_WRITE` | Test có thể sửa/reset hoặc cần view độc quyền | Không overlap với `READ`/`READ_WRITE` khác |

Ví dụ:

```java
class CatalogIntegrationIT {

    @Test
    @ResourceLock(
        value = "learning-platform:shared-catalog",
        mode = ResourceAccessMode.READ
    )
    void queriesCatalogWithoutMutation() {
        // Read-only query; không đổi shared catalog.
    }

    @Test
    @ResourceLock(
        value = "learning-platform:shared-catalog",
        mode = ResourceAccessMode.READ_WRITE
    )
    void resetsCatalogData() {
        // Truncate/seed lại data chung.
    }
}
```

**READ không có nghĩa là HTTP GET chắc chắn an toàn.** GET có thể cập nhật cache, access count, last-seen timestamp hoặc dùng resource khác mà test khác reset. Chọn mode theo side effects thật, không chỉ theo tên method hoặc HTTP verb.

### Một quy tắc key nhất quán

```java
final class IntegrationResourceNames {
    static final String SHARED_CATALOG =
        "learning-platform:shared-catalog";
    static final String SYSTEM_DEFAULTS =
        "learning-platform:jvm-defaults";
    static final String FIXED_RABBIT_QUEUE =
        "learning-platform:rabbit:grading-it";

    private IntegrationResourceNames() {}
}
```

Đây là constant holder minh họa trong bài. Trong repository thực, có thể dùng một class tên resource duy nhất để tránh gõ lệch key. Nếu test A khai báo `"rabbit-grading"` còn B khai báo `"grading-rabbit"` thì scheduler coi đó là **hai tài nguyên khác nhau**, không có mutual exclusion.

## 7. Phạm vi lock: method, class và vòng đời test

Khi dùng `@ResourceLock` ở test method, nó áp dụng cho execution của method node theo lịch JUnit, bao gồm các lifecycle callbacks liên quan trong phạm vi node. Không nên hiểu khóa chỉ bao quanh từng dòng trong test body.

### Method-level: khóa hẹp

```java
@Execution(ExecutionMode.CONCURRENT)
class GradeReportIT {

    @Test
    void computesLocalStatistics() {
        // Không cần khóa.
    }

    @Test
    @ResourceLock(
        value = "shared-grade-report-file",
        mode = ResourceAccessMode.READ_WRITE
    )
    void rewritesFixedPathReport() {
        // Ghi cùng một path mà test khác có thể sử dụng.
    }
}
```

Đặt khóa trực tiếp ở method tránh chặn vô ích các test khác không chạm tài nguyên.

### Class-level

```java
@ResourceLock(
    value = "shared-grade-report-file",
    mode = ResourceAccessMode.READ_WRITE
)
class GradeReportLegacyIT {
    // Nhiều test methods cùng dùng một fixed report path.
}
```

Ở mức class, engine áp dụng declaration cho các test nodes phù hợp theo semantics của phiên bản JUnit, giúp không cần lặp annotation ở mỗi method. Tuy nhiên, **không coi một class-level annotation là cơ chế distributed lock xuyên build forks**; và không mặc nhiên cho rằng mọi state được sửa trong `@BeforeAll`/`@AfterAll` có cùng phạm vi nếu test engine/lifecycle tùy biến. Khi setup/teardown sửa tài nguyên toàn cục, phải kiểm tra scheduling behavior thực tế hoặc dùng cấu hình cô lập lớp phù hợp.

### Background work có thể sống lâu hơn test

```text
JUnit starts test A (holds @ResourceLock)
    ↓
test A submits async job and returns immediately
    ↓
JUnit releases lock for test A
    ↓
test B acquires lock and truncates shared table
    ↓
async job from A still writes to the same table
```

Khóa JUnit **không tự đợi mọi Future/Kafka listener/scheduled task hoàn thành**. Trước khi method return, test phải đợi terminal state với deadline, cancel/stop workers còn sống hoặc bảo đảm resource ownership không vượt vòng đời khóa. Đây là nguyên nhân phổ biến khiến đã thêm `@ResourceLock` mà CI vẫn flaky.

## 8. Khi nào dùng @Isolated thay cho @ResourceLock?

`@Isolated` của JUnit Jupiter chỉ ra rằng một test class cần được thực thi **cô lập với các test classes khác** trong phạm vi engine/scheduler hỗ trợ. Đây là cơ chế mạnh hơn khóa một resource key cụ thể và thường làm giảm khả năng chạy song song nhiều hơn.

```java
import org.junit.jupiter.api.parallel.Isolated;

@Isolated("Changes global JVM locale and timezone")
class LegacyLocaleIT {
    // Các test trong class dựa trên nhiều global settings.
}
```

### Chọn công cụ theo mức độ rủi ro

| Tình huống | Lựa chọn nên cân nhắc | Tại sao |
| --- | --- | --- |
| Một method reset một queue tên cố định | `@ResourceLock("rabbit:queue-name")` | Chỉ chặn tests cùng queue |
| Nhiều methods cùng sửa một singleton | Khóa class-level theo key singleton | Giảm khai báo lặp |
| Một class thay đổi nhiều global JVM defaults | `@Isolated` hoặc tách test suite riêng | Khó liệt kê đầy đủ tài nguyên |
| Các classes dùng nhiều PostgreSQL schemas độc lập | Không cần khóa theo DB server | Chúng không sửa cùng state |
| External API có một sandbox account duy nhất | Exclusive job/cross-process coordinator | JUnit lock không chặn CI jobs khác |
| Test kiểm tra production race condition | **Không** khóa hai actions cần cạnh tranh | Nếu khóa sẽ che bug sản phẩm |

`@Isolated` không thay thế dọn dẹp state. Một class chạy một mình vẫn có thể để lại global timezone khác mặc định, Redis key cũ hoặc container đang bị dừng. Class sau, dù chạy nối tiếp, vẫn chịu hậu quả.

### Đừng dùng @Isolated như một “thuốc chữa flaky”

Nếu một test chỉ fail khi chạy cùng test khác, cần xác định tài nguyên gây nhiễm. Khi thiếu dữ liệu, có thể tạm thời cô lập class để ổn định CI và điều tra tiếp; nhưng ghi rõ lý do, owner và điều kiện loại bỏ sự cô lập quá rộng. Không đánh đổi toàn bộ throughput của suite vì một JSON file hay queue có thể cấp namespace riêng.

## 9. Xây dựng một bảng kê tài nguyên và key chuẩn hóa

Thực hành tốt là xác định **lock key từ danh tính tài nguyên**, không phải tên test class.

| Resource identity | Khóa gợi ý khi không cô lập được | Quy tắc |
| --- | --- | --- |
| JVM default `Locale`/`TimeZone` | `jvm:defaults` | Mọi test đọc/ghi global defaults dùng cùng key |
| PostgreSQL bảng `enrollments` được truncate toàn bộ | `pg:shared-schema:enrollments` | Truncate/write toàn bảng là READ_WRITE |
| Kafka topic cố định bị recreate | `kafka:topic:integration-shared` | Admin mutate topology là READ_WRITE |
| Rabbit queue cố định bị purge | `rabbit:queue:grading-it` | Purge/rebind/consume cùng queue cần kiểm tra |
| Redis `FLUSHDB` trên một DB dùng chung | `redis:db:test-shared` | Khóa cả namespace, không chỉ một key |
| WireMock server dùng chung, resetAll | `wiremock:server:shared` | Reset ảnh hưởng mọi stubs trên server |
| File output có path cố định | `file:reports:daily-csv` | Khóa cả writers/readers đúng path |
| Singleton test registry | `jvm:bean:shared-registry` | Khóa theo bean identity thực |

### Hai trường hợp dễ chọn key sai

**Khóa quá hẹp:** Test A `TRUNCATE enrollments` nhưng chỉ khóa `"enrollments:user-123"`. Test B đọc user 456 không dùng key ấy và bị mất row. Đối với thao tác rộng, key phải đại diện **toàn vùng ảnh hưởng**.

**Khóa quá rộng:** Tất cả tests truy cập cùng PostgreSQL Testcontainer đều dùng `"postgres"` READ_WRITE. Dù mỗi test có schema riêng, toàn suite bị tuần tự hóa không cần thiết.

### Khóa theo resource root

Một phép xóa rộng như `FLUSHDB` ảnh hưởng mọi keys trong Redis database đó. Nếu các tests khác chỉ khóa `"redis:key:course:123"`, chúng sẽ không thấy lock `"redis:db:shared"` trừ khi cùng khai báo lock cha. JUnit locks không tự hiểu quan hệ phân cấp của chuỗi keys. Muốn bảo vệ kiểu parent/child, phải khai báo **cùng key chung hoặc nhiều locks phù hợp** trên những tests liên quan.

### Quy ước khi một test cần nhiều tài nguyên

Một method có thể dùng nhiều `@ResourceLock` (khi annotation dạng repeatable được hỗ trợ trong JUnit version) hoặc sử dụng container annotation/phương thức tương ứng theo API của phiên bản đó. Đặt tất cả keys mà nó sửa: `pg:catalog`, `redis:cache`, `wiremock:shared`. Đừng chỉ khóa database nếu test đồng thời reset stubs ngoài DB.

## 10. Database: chia sẻ server không đồng nghĩa chia sẻ trạng thái

Một PostgreSQL container có thể được nhiều tests dùng an toàn nếu:

- Mỗi test có business IDs riêng.
- Các unique constraints không bị đụng bởi fixture cố định.
- Không `TRUNCATE`/`DELETE FROM` toàn bảng khi test khác đang chạy.
- Migrations/DDL chỉ chạy tại startup hoặc trên schema riêng.
- Assertions lọc đúng correlation ID, tenant ID hoặc course ID thuộc test đó.
- Không đổi global database settings/roles/sequence/schema mà test khác trông đợi.

### Hai test độc lập trên cùng bảng

```text
EnrollmentApiIT:
  tenant_id = T_A
  user_id   = U_A
  course_id = C_A

EnrollmentCancelIT:
  tenant_id = T_B
  user_id   = U_B
  course_id = C_B

Assertions:
  WHERE tenant_id = ownTenantId
  AND correlation_id = ownCorrelationId
```

Nếu ứng dụng có tenant isolation đúng, hai tests không cần khóa toàn PostgreSQL. Dù vậy, sequence, count hoặc global quotas có thể vẫn là shared state; kiểm tra yêu cầu nghiệp vụ thực sự trước khi kết luận an toàn.

### Trường hợp cần khóa hoặc tách DB

| Thao tác test | Rủi ro | Biện pháp ưu tiên |
| --- | --- | --- |
| INSERT với test-owned UUID | Thấp | Unique fixture IDs |
| DELETE `WHERE request_id = ownId` | Thấp | Cleanup có owner |
| `DELETE FROM enrollments` không WHERE | Cao | Đổi sang cleanup theo owner hoặc khóa cả bảng |
| `TRUNCATE ... RESTART IDENTITY CASCADE` | Rất cao | Schema/database riêng hoặc độc quyền toàn vùng ảnh hưởng |
| Drop/recreate schema | Rất cao | DB/schema riêng, lifecycle isolation |
| Reset global sequence | Cao | Tránh phụ thuộc sequence ID, schema riêng |
| Migration integration test | Cao | Container/schema riêng hoặc suite độc quyền |
| Update global feature flag row | Cao | Flag namespace riêng hoặc resource lock theo row |

### SQL transaction lock không thay thế test lock

PostgreSQL `SELECT ... FOR UPDATE` khóa rows trong transaction để bảo vệ bất biến nghiệp vụ. JUnit `@ResourceLock` điều phối *các test nodes* trước khi chúng thực thi. Một test có thể cần cả hai cho hai mục tiêu khác nhau:

- Test isolation: không để test khác truncate bảng.
- Product concurrency: hai transactions cùng tranh một enrollment và chỉ một commit hợp lệ.

Nếu test cố tình chứng minh optimistic locking, hãy cho hai transactions cạnh tranh thật; không dùng `@ResourceLock` để serialize chúng và biến race thành chuỗi tuần tự.

## 11. Ví dụ: khóa test phá dữ liệu toàn bảng

Giả sử một legacy integration test cần reset toàn bộ enrollment table để đo một batch migration. Nếu không thể cấp schema riêng, mọi tests truy cập cùng bảng phải phối hợp chung resource key.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class EnrollmentMigrationIT {

    @Autowired JdbcTemplate jdbc;

    @Test
    @ResourceLock(
        value = "pg:shared-schema:enrollments",
        mode = ResourceAccessMode.READ_WRITE
    )
    void rebuildsEnrollmentProjectionFromScratch() {
        jdbc.update("TRUNCATE TABLE enrollment_projection");
        // Chạy migration service thực, kiểm tra committed rows.
    }
}
```

**Điều kiện để lock có hiệu quả:** các tests đọc `enrollment_projection` trong cùng engine phải khai báo `READ` với *chính* key này; tests khác ghi vào projection phải dùng `READ_WRITE`. Không chỉ annotation ở một method rồi nghĩ mọi repository query đều tự bị khóa.

Ví dụ này cố tình cho thấy legacy operation; **không khuyến nghị `TRUNCATE` trên schema được nhiều JVM/CI shards chia sẻ**. Nếu chạy nhiều forks, key không thể điều phối chúng; phương án an toàn hơn là schema/container riêng cho class test.

### Test read-only

```java
@Test
@ResourceLock(
    value = "pg:shared-schema:enrollments",
    mode = ResourceAccessMode.READ
)
void listsProjectionItems() {
    List<EnrollmentProjection> rows =
        projectionRepository.findAll();
    assertThat(rows).isNotNull();
}
```

Nếu test này cần thấy một dataset fixture cố định, việc writer test kết thúc trước **không bảo đảm** dataset phù hợp: lock chỉ chống overlap, không áp đặt thứ tự A-before-B. Tốt nhất seed expected rows trong setup riêng có owner hoặc chạy theo suite lifecycle xác định, không phụ thuộc test trước.

### Test-managed transaction không tự cô lập worker khác

Test method có `@Transactional` thường rollback transaction trên test thread. Nhưng `@SpringBootTest(RANDOM_PORT)` xử lý HTTP ở thread khác và `@Async` worker có transaction riêng. Chúng không tự rollback theo test-managed transaction. Nếu test legacy truncate có transaction đang mở, còn có thể chặn các transactions khác bằng database lock. Cần hiểu commit/rollback boundary và thực hiện cleanup có owner.

## 12. DDL, migrations và thông tin schema toàn cục

Migration tests thường sửa cấu trúc bảng, index, constraints hoặc version metadata như `flyway_schema_history`. Đây là resource khác với một vài business rows.

### Vì sao khóa một table chưa đủ?

Một migration có thể:

- `ALTER TABLE enrollments`, ảnh hưởng schema mà mọi repository dùng.
- `CREATE INDEX`, thay execution plan và lock behavior.
- Ghi migration history dùng chung.
- Thêm/xóa column mà một Spring context đang map JPA entity cũ.
- Đổi database role, search path hoặc extension.

Khóa bằng JUnit có thể ngăn **hai test nodes** overlap trong engine, nhưng không thể bảo đảm Spring bean/connection pool khác tự reload mapping sau DDL. Với migration integration, dùng **database/schema/Testcontainer riêng**, khởi động context theo schema version phù hợp và không dùng chung với test API đang chạy.

### Test DDL đúng bản chất

Một test tiến trình nâng cấp schema nên dựng nguồn dữ liệu ở version cũ, chạy migration thật và kiểm tra version mới; không phụ thuộc thứ tự test methods để tạo version cũ. Sau khi test, hủy database/schema được test sở hữu thay vì cố rollback DDL từ nhiều test threads.

### CI isolation

Nếu hai CI pipelines cùng dùng một remote PostgreSQL test database, `@ResourceLock("schema-migration")` **không** giúp gì. Cần cấp database/schema theo build ID hoặc scheduler lock ở phạm vi CI/external coordinator. Nếu không thể cô lập, chạy job migration test độc quyền.

## 13. Kafka: topic, partitions, consumer group và offsets là tài nguyên riêng

Hai test cùng dùng Kafka broker có thể vẫn độc lập nếu topic/group/event IDs khác nhau. Nhưng một số thao tác ảnh hưởng cả topic hoặc group:

- Xóa/recreate topic.
- Tăng partitions.
- Reset consumer group offsets.
- Đổi retention/config.
- Dùng group ID cố định và cùng subscribe một topic.
- Consume bằng chung test probe queue.

### Quy tắc cấu hình

```text
Test A:
  topic = it.enrollment.a.<testRunId>
  group = it.enrollment.probe.a.<testRunId>
  eventId = <testAEventUuid>

Test B:
  topic = it.enrollment.b.<testRunId>
  group = it.enrollment.probe.b.<testRunId>
  eventId = <testBEventUuid>
```

Tên phải hợp lệ theo Kafka topic naming rules, đủ ngắn và không chứa ký tự bất hợp lệ. Không phải production code nào cũng cho override topic động theo method; có thể cấp topic theo class/context và dùng event IDs riêng theo method, hoặc chia context/test container nếu cần topology khác.

### Khi buộc dùng topic cố định

```java
@Test
@ResourceLock(
    value = "kafka:topic:enrollment-events-it",
    mode = ResourceAccessMode.READ_WRITE
)
void recreatesSharedTopicForPartitionTest() {
    // AdminClient delete/create topic rồi chờ metadata sẵn sàng.
    // Publish và kiểm tra trên topic cố định.
}
```

Mọi tests khác cùng engine tác động topic này phải khai báo key tương ứng. Nhưng broker consumers ở **process khác** vẫn đọc/ghi như thường, và khóa JUnit không tự chờ metadata propagation hay consumer assignment. Cần chờ topic readiness/partition assignment bằng sự kiện và deadline, không ngủ cố định vài giây.

### Consumer group IDs

Một group ID được chia sẻ khiến consumers trong group **chia partitions**, không broadcast mỗi record tới mọi test. Nếu hai test chờ thấy cùng event nhưng dùng cùng group, có thể một test không nhận message. Đổi group IDs khác nhau hoặc dùng listener probes độc lập theo topology là giải pháp; khóa chỉ giúp nếu buộc chạy tuần tự, nhưng vẫn có nguy cơ offsets cũ.

### Đối chiếu side effects

Với test Kafka → service → PostgreSQL, đừng chỉ assert số records trong test probe. Assert committed DB state bằng `eventId`/`aggregateId` và kiểm tra consumer ack/offset theo contract. Một record đã append vào broker không có nghĩa worker đã commit projection.

## 14. RabbitMQ: queue purge, binding và consumer cạnh tranh

RabbitMQ có exchange, queue, binding và consumers. Hai test cùng queue:

- Có thể tranh deliveries thay vì mỗi test nhận một bản.
- Có thể purge mất messages mà test kia chưa nhận.
- Có thể redeclare queue cùng tên với arguments khác, gây channel error.
- Có thể dừng listener/container khi test kia còn in-flight unacked deliveries.

### Namespace theo test/class

```text
exchange = integration.enrollment
queue    = it.enrollment.<runId>.<classId>
routing  = enrollment.created

Tạo binding của queue test-owned đến exchange test.
Sau test: ngừng consumer riêng, rồi xóa queue thuộc sở hữu.
```

Một queue riêng có thể nhận bản sao event qua cùng exchange khi routing/binding tương ứng, tránh tranh deliveries với listener production/test khác. Nếu mục tiêu là test một production queue cố định, hãy chạy class test trên broker/virtual host riêng hoặc serialize đúng phạm vi.

### Khóa nếu không thể đổi queue

```java
@Test
@ResourceLock(
    value = "rabbit:queue:grading-jobs-it",
    mode = ResourceAccessMode.READ_WRITE
)
void purgesThenTestsDeadLetterBehavior() {
    rabbitAdmin.purgeQueue("grading-jobs-it", true);
    // Publish và assert broker/DB state theo eventId.
}
```

Method `purgeQueue` là thao tác nguy hiểm với queue shared; snippet chỉ minh họa legacy case trong một test JVM được kiểm soát. Không dùng nó khi broker/queue đang được CI job khác sử dụng. Các flags/signature có thể khác theo Spring AMQP version; cần khớp dependency dự án. Không tự kết luận purge xong là mọi unacked deliveries đã biến mất.

### Prefetch/ack cũng ảnh hưởng isolation

Một consumer đã prefetch message có thể giữ unacked delivery kể cả khi queue depth “ready” bằng 0. Test khác purge queue không nhất thiết đuổi message đã phát cho consumer. Khi teardown, cần stop listener/container đúng order, xử lý in-flight messages và kiểm tra idempotency.

## 15. Redis: khóa key khác với khóa cả database

Redis có thể được các integration tests dùng làm cache, idempotency store, rate limit, session hoặc distributed lock provider. Nếu nhiều tests dùng chung Redis logical database, mỗi test có thể ảnh hưởng test khác bằng các thao tác rộng như `FLUSHDB`, `FLUSHALL` hoặc xoá keys theo wildcard.

### Khóa hẹp bằng namespace

```text
Test EnrollmentCacheIT:
  prefix = it:<testRunId>:enrollment-cache:
  key    = it:<testRunId>:enrollment-cache:<enrollmentId>

Test CatalogCacheIT:
  prefix = it:<testRunId>:catalog-cache:
  key    = it:<testRunId>:catalog-cache:<courseId>
```

Khi prefix độc lập, hai tests có thể cùng dùng Redis server an toàn. Trong teardown, xóa đúng prefix hoặc keys có owner, lưu ý `KEYS pattern` có thể tốn tài nguyên trên server lớn; với test Redis riêng, có thể dùng SCAN theo owner/DB per test.

### Khi dùng FLUSHDB

```java
@Test
@ResourceLock(
    value = "redis:db:integration-shared",
    mode = ResourceAccessMode.READ_WRITE
)
void verifiesCacheWarmupAfterDatabaseFlush() {
    redisConnection.flushDb();
    // Warmup và assert cache theo contract.
}
```

Đây là ví dụ cho tài nguyên chia sẻ khó cô lập, không phải khuyến nghị thao tác rộng trong mọi test. **Tất cả các test dùng cùng logical DB trong JUnit engine phải phối hợp với key `redis:db:integration-shared`**, kể cả test chỉ đọc cache. Nếu Redis server còn phục vụ JVM/CI job khác, JUnit lock không đủ.

### Redis Testcontainers

Ưu tiên Redis instance/container per test class hoặc logical database/namespace riêng nếu cấu hình cho phép. Không giả định số DB luôn như Redis non-cluster; Redis Cluster có hạn chế khác. Nếu ứng dụng dùng cùng Redis cho cache và distributed locks, một `FLUSHDB` test còn có thể xóa luôn lock keys đang được worker khác giữ — rủi ro nghiêm trọng hơn một cache miss.

## 16. WireMock và HTTP stubs: resetAll() là shared mutation

Một WireMock server dùng chung có registry mappings, request journal và scenario state. Những thao tác sau có thể phá test khác:

- `resetAll()` hoặc `resetToDefault()` xóa mappings/states.
- Đăng ký hai stubs trùng URL/predicate nhưng response khác nhau.
- Kiểm tra request journal bằng tổng số requests của **mọi** test.
- Thay scenario state trong lúc test khác đang chạy.
- Stop/restart server hoặc thay base URL dùng chung.

### Cấp server riêng khi có thể

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration
    .wireMockConfig;

class PaymentClientIT {
    private WireMockServer paymentServer;

    @BeforeEach
    void startServer() {
        paymentServer = new WireMockServer(
            wireMockConfig().dynamicPort()
        );
        paymentServer.start();
    }

    @AfterEach
    void stopServer() {
        if (paymentServer != null) {
            paymentServer.stop();
        }
    }
}
```

Đây là lifecycle skeleton. Test thực phải cung cấp `paymentServer.baseUrl()` cho HTTP client đang kiểm tra **trước** khi client được tạo/bind. Nếu Spring ApplicationContext chứa một singleton client đã được cấu hình từ lúc startup, thay base URL ở `@BeforeEach` có thể quá muộn; có thể khởi tạo server ở class/context boundary hoặc dùng `@DynamicPropertySource` tương ứng.

### Nếu server không thể tách

```java
@Test
@ResourceLock(
    value = "wiremock:payment-shared",
    mode = ResourceAccessMode.READ_WRITE
)
void resetsMappingsBeforeTestingRetry() {
    wireMockServer.resetAll();
    // Đăng ký stubs, gọi client, kiểm tra request journal theo test.
}
```

Không chỉ khóa method reset: **test khác dùng cùng server cũng cần cùng key**, ngay cả khi chỉ thực hiện HTTP calls nhưng phụ thuộc stub registry. Với một shared server, gọi `resetAll()` ở `@AfterEach` cũng phải nằm trong vòng đời khóa đã được scheduler điều phối.

### Cô lập theo request metadata

Nếu server dùng chung nhưng không reset global state, stubs có thể match `X-Test-Run-Id` hoặc một request correlation ID riêng; mỗi test verify chỉ requests của ID đó. Cần bảo đảm application client truyền ID và scenario state không dùng tên cố định. Cách này thường cho phép chạy song song tốt hơn khóa toàn server.

## 17. Filesystem, port cố định và tài nguyên hệ điều hành

### Dùng @TempDir

JUnit Jupiter có `@TempDir` để tạo thư mục thử nghiệm do engine quản lý. Mỗi test có thể nhận thư mục riêng, tránh ghi đè file.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ExportReportIT {

    @Test
    void exportsReportIntoOwnDirectory(@TempDir Path workDir)
            throws Exception {
        Path output = workDir.resolve("enrollments.csv");
        exportService.exportTo(output);

        assertThat(Files.readString(output))
            .contains("enrollment_id");
    }
}
```

Không so sánh một path tuyệt đối cố định nếu hệ điều hành/CI runner có root khác nhau. Một test không nên tự xóa `/tmp` hoặc `target` toàn bộ để “cleanup”.

### Khi bắt buộc dùng path cố định

Một legacy CLI chỉ viết được `build/export/latest.csv`. Nếu không đổi được output path:

```java
@Test
@ResourceLock(
    value = "file:export:latest-csv",
    mode = ResourceAccessMode.READ_WRITE
)
void runsLegacyExporter() {
    // Ghi, đọc, kiểm tra và dọn đúng latest.csv.
}
```

Nếu test launcher chạy nhiều JVM trên cùng workspace, khóa JUnit vẫn không chặn process khác. Sử dụng workspace per CI shard, file lock cấp OS/cross-process *khi thực sự cần*, hoặc đổi ứng dụng cho phép output path riêng.

### Port cố định

Hai tests cùng bind `localhost:8089` có thể bị `BindException: Address already in use`. Lựa chọn tốt hơn là `port=0`/dynamic port và truyền địa chỉ đã bind cho client. Nếu client buộc dùng fixed port, cần độc quyền **ở cấp toàn hệ điều hành/CI host**, không chỉ một class JUnit.

Một JUnit lock cùng key có thể giảm đụng port giữa tests trong một engine, nhưng không ngăn process ngoài hoặc test ở fork khác. Không khởi động hai HTTP servers song song với cùng port rồi mong retry bind sẽ sửa nguyên nhân.

## 18. System properties, Locale, TimeZone và global JVM defaults

Các cấu hình toàn JVM như `System.setProperty`, `Locale.setDefault`, `TimeZone.setDefault` ảnh hưởng nhiều code path ngoài test hiện tại, kể cả những tests chỉ đọc chúng.

### Restore trong finally

```java
import java.util.Locale;
import java.util.TimeZone;

@Test
@ResourceLock(
    value = "jvm:defaults",
    mode = ResourceAccessMode.READ_WRITE
)
void formatsInvoiceUnderVietnameseLocale() {
    Locale oldLocale = Locale.getDefault();
    TimeZone oldZone = TimeZone.getDefault();

    try {
        Locale.setDefault(Locale.forLanguageTag("vi-VN"));
        TimeZone.setDefault(TimeZone.getTimeZone("Asia/Ho_Chi_Minh"));
        // Kiểm tra formatter/serialization dùng global defaults.
    } finally {
        TimeZone.setDefault(oldZone);
        Locale.setDefault(oldLocale);
    }
}
```

Test khác đọc default locale/timezone trong engine nên khai báo `READ` trên cùng `jvm:defaults`; tất cả tests đổi defaults dùng `READ_WRITE`. Nếu chỉ một test khai báo lock, tests chưa khai báo vẫn có thể chạy đồng thời. JUnit có các resource constants dành cho một số global JVM resources tùy phiên bản; chọn một quy ước nhất quán thay vì trộn constants và chuỗi tự đặt không tương đương.

### Khi có lựa chọn, inject dependency

Thay vì đổi `TimeZone.setDefault` toàn process, hãy inject `Clock`/`ZoneId`/`Locale` vào service. Test có thể truyền `Clock.fixed`, `ZoneId.of(...)` và `Locale.forLanguageTag(...)` riêng cho từng bean/test case. Khi dependency được cô lập, không cần khóa global JVM defaults.

### System properties

```java
String oldValue = System.getProperty("app.test.mode");
try {
    System.setProperty("app.test.mode", "strict");
    // Chạy logic thật cần property này.
} finally {
    if (oldValue == null) {
        System.clearProperty("app.test.mode");
    } else {
        System.setProperty("app.test.mode", oldValue);
    }
}
```

Đoạn trên phải đặt dưới `@ResourceLock` phù hợp nếu test chạy concurrent. Đặt lại property là cần thiết **ngay cả khi test fail**. Không coi thay đổi JVM system property tương đương thay đổi Spring `Environment`/bean config đã được bind lúc context startup; singleton có thể không đọc lại property.

### Environment variables

`System.getenv` thường phản ánh môi trường process và không có API Java chuẩn để sửa một env var tùy ý một cách đáng tin cậy sau startup. Không dùng reflection/hack để mutate environment shared trong suite. Nếu cần test các môi trường khác nhau, truyền config qua Spring test properties/bean overrides hoặc fork process với environment riêng.

## 19. ThreadLocal, MDC, SecurityContext và static state

Một test không đổi global system property vẫn có thể ảnh hưởng test khác qua static cache, singleton bean hoặc thread-local context được giữ lại trong thread pool.

### Thread reuse có thể rò state

```java
static final ThreadLocal<String> CURRENT_TENANT =
    new ThreadLocal<>();

void process(String tenantId) {
    CURRENT_TENANT.set(tenantId);
    try {
        handleRequest();
    } finally {
        CURRENT_TENANT.remove();
    }
}
```

Điều này thuộc **application cleanup**, không nên chỉ dùng JUnit `@ResourceLock` để che bug. Test có thể cấu hình executor `core=max=1`, chạy task tenant A rồi tenant B trên cùng thread và assert B không thấy context A. Nếu code thực thiếu `remove()`, test phải đỏ.

### Static mutable state

Nếu một static map được reset trong `@BeforeEach` rồi test khác đang dùng, cần cấp registry riêng hoặc khóa đúng static resource. Với singleton Spring bean có mutable fields, context cache có thể khiến nhiều classes cùng giữ một instance. Mock/spy bean reset tự động của framework cũng là một dạng mutation cần xem xét khi tests chạy concurrent.

### Shared mocks

Hai integration tests có thể cùng `@MockBean`/`@MockitoBean` trong cached context hoặc cùng một shared mock server. Một test gọi `Mockito.reset(mock)` đúng lúc test khác verify invocations sẽ làm kết quả phụ thuộc interleaving. Ưu tiên context/bean mocks độc lập theo test class, hoặc inject test-owned fakes; nếu cùng một mock được chia sẻ thật, khóa các test liên quan.

API/annotation của Spring Boot và Spring Framework test mocking thay đổi theo version, vì vậy code examples phải được điều chỉnh theo dependency dự án. Bất biến không đổi: reset một mock mà test khác còn đang sử dụng là shared mutation.

### @DirtiesContext không phải khóa

`@DirtiesContext` yêu cầu Spring TestContext đánh dấu context dirty/đóng hoặc tạo mới theo mode. Nó không tạo JUnit mutual-exclusion lock cho mọi test đang dùng context ấy, cũng không dọn broker/Redis data tồn tại ngoài JVM. Khi một test mutate bean/context theo cách không thể reset an toàn, cần phối hợp scheduling hoặc tách cấu hình/context để tránh một class dùng context đúng lúc class khác đóng.

## 20. Testcontainers lifecycle: shared container và test ownership

Testcontainers tạo tài nguyên thật trong Docker. Có những chiến lược sử dụng khác nhau:

| Lifecycle | Ưu điểm | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Per test/method container | State sạch, tách tốt | Startup cost, Docker pressure |
| Static `@Container` per class | Startup ít hơn, class-local resource | Spring context cache có thể dùng endpoint đã dừng |
| Suite-scoped singleton container | Reuse tốt | Shared state và teardown giữa classes |
| External shared test infrastructure | Gần môi trường staging | Khó cô lập jobs/forks và quyền ownership |

### Class-scoped container

```java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class EnrollmentRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // @DynamicPropertySource gắn datasource vào container này.
}
```

Khi test class kết thúc, extension có thể stop container. Nếu Spring TestContext cache vẫn giữ `ApplicationContext` với datasource URL tới container đã dừng, class kế tiếp có thể lỗi `Connection refused`. Khóa JUnit không làm container tồn tại lâu hơn. Chọn container lifetime tương thích context lifetime, sử dụng `@DirtiesContext` có chủ đích, hoặc tổ chức singleton container quản lý ở suite scope.

### Không stop resource không thuộc sở hữu test

Một test dùng chung Testcontainer singleton không được gọi `container.stop()` trong `@AfterEach`. Một test dùng singleton broker cũng không được xóa toàn bộ topics/queues mà classes khác đang dùng. Resource ownership phải thể hiện rõ trong fixture API: ai tạo, ai có quyền reset, ai dừng và dừng lúc nào.

### @DynamicPropertySource và context cache

`@DynamicPropertySource` đăng ký values động khi tạo context. Nếu nhiều test classes có cấu hình context được cache nhưng thực tế dùng các container endpoints khác nhau, phải kiểm tra cache key/lifecycle; không giả định field static khác nhau sẽ tự làm mọi ApplicationContext cache tách biệt đúng ý. Khi cần, dùng context configuration khác/`@DirtiesContext` hoặc container dùng chung có lifetime phù hợp.

### Container shared không nhất thiết cần JUnit lock

Một PostgreSQL container có thể phục vụ nhiều tests đồng thời khi mỗi test có tenant/schema/ID riêng. Không khóa toàn Testcontainer chỉ vì họ cùng JDBC URL. Khóa cần thiết cho **shared mutable state** như migration DDL, truncate toàn bảng, port/lifecycle hoặc admin reset.

## 21. Spring TestContext cache và quyền sở hữu bean

Spring TestContext tái sử dụng `ApplicationContext` cho những test configurations có cache key phù hợp. Điều này giảm thời gian khởi động, nhưng có thể chia sẻ:

- Singleton caches và counters.
- Scheduled jobs hoặc background listeners.
- Connection pools.
- Test-specific mutable beans.
- Mock beans và reset lifecycle.
- External service clients trỏ tới một stub server.

### Câu hỏi phân biệt

**Dùng cùng context có nguy hiểm?** Không nhất thiết. Nếu services stateless và database fixtures độc lập, có thể chạy song song an toàn.

**Dùng khác context có đủ an toàn?** Không. Hai contexts vẫn có thể trỏ cùng database schema/topic/Redis keys và tranh chấp ngoài JVM.

### Một pattern tránh nhiễm

Tạo configuration/test bean chỉ sống trong một context riêng, cấp namespace fixture theo class, đảm bảo listeners/schedulers được disable khi không thuộc scope, và không gọi `Mockito.reset` hay `cache.clear` lên singleton shared giữa tests chạy concurrent.

### Test Spring Boot RANDOM_PORT

Hai `@SpringBootTest(webEnvironment = RANDOM_PORT)` contexts có thể dùng các ports HTTP khác nhau, nhưng vẫn trỏ tới cùng PostgreSQL Testcontainer. Random port chỉ cô lập **network listener**, không cô lập database state. Test cần kiểm tra cả service wiring lẫn external resource identity.

## 22. Nhiều JVM, Maven/Gradle forks và CI shards

Đây là ranh giới quan trọng nhất khi học `@ResourceLock`: **khóa không xuyên qua những bộ thực thi test độc lập**.

### Một ví dụ

```text
CI pipeline
  ├── Gradle Test worker JVM #1
  │     └── JUnit lock "redis:shared"
  │
  ├── Gradle Test worker JVM #2
  │     └── JUnit lock "redis:shared" (bộ lock riêng)
  │
  └── CI integration-test job khác
        └── Không biết về hai khóa trên

             ↓ cùng Redis server
        FLUSHDB vẫn có thể xảy ra đồng thời.
```

### Gradle

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    // Ví dụ: có thể chạy hai JVM test workers độc lập.
    maxParallelForks = 2
}
```

Đây chỉ là cấu hình minh họa. Mỗi fork/worker có JUnit engine và khóa riêng, nên resource key giống nhau **không** đồng bộ xuyên hai forks. `maxParallelForks = 1` hạn chế concurrency ở một tác vụ Test, nhưng không tự đồng bộ với Gradle tasks khác, modules khác hoặc CI jobs khác.

### Maven Surefire/Failsafe

Các tùy chọn như `forkCount`, `reuseForks` và thiết lập parallel execution ảnh hưởng số JVM/forks và lịch test. Không coi Surefire và Failsafe là cùng một scheduler/lock nếu chúng chạy ở các phases hoặc JVMs khác nhau. Kiểm tra cấu hình thực tế của dự án và CI runner.

### CI sharding

Một suite chia làm bốn shards thường có bốn quá trình test độc lập, có thể trên bốn máy. Nếu tất cả dùng cùng một PostgreSQL database:

- Cấp schema/database theo shard ID.
- Cấp tenant/correlation ID theo build + shard + test.
- Cấp Kafka topic/group và RabbitMQ queue namespace theo shard.
- Cấp Redis key prefix/DB riêng theo shard.
- Dùng workspace/file path riêng theo job.

Chỉ khi việc cô lập bất khả thi, mới cần coordinator hoặc lịch chạy độc quyền ở cấp CI.

### Một nguyên tắc về cấu hình chạy song song

**JUnit parallelism và build parallelism được cấu hình độc lập.** Tắt concurrency ở engine không làm các JVM forks/người khác ngừng chạm shared infrastructure. Việc “chạy xanh khi thêm `@Isolated`” chưa chứng minh an toàn nếu CI vẫn chạy nhiều jobs cùng database.

## 23. Khi thật sự cần khóa xuyên process

Tài nguyên nằm ngoài JVM và không thể cấp namespace riêng có thể cần cơ chế mutual exclusion chung:

- Exclusive CI stage/job constraint.
- Distributed lock/lease có ownership rõ ràng.
- PostgreSQL advisory lock khi toàn bộ tác nhân cùng dùng PostgreSQL.
- OS file lock nếu mọi tiến trình ở **cùng filesystem và lock semantics phù hợp**.
- Một “test environment allocator” cấp độc quyền sandbox account hay database.

### PostgreSQL transaction advisory lock

```sql
BEGIN;

SELECT pg_advisory_xact_lock(246813579);

-- Thực hiện thay đổi tài nguyên cần bảo vệ trong transaction.
-- Các tác nhân khác cũng phải xin cùng advisory lock.

COMMIT;
```

Đây là minh họa PostgreSQL, không phải solution chung cho mọi loại tài nguyên. `pg_advisory_xact_lock` được giải phóng khi transaction kết thúc; nếu admin operation dài hơn transaction (chẳng hạn stop/start external server), khóa đã hết hiệu lực. Advisory lock chỉ bảo vệ các tác nhân **có hợp tác dùng cùng lock key**; nó không chặn SQL bình thường hay process khác không gọi advisory lock.

### Session-level vs transaction-level

PostgreSQL có session advisory locks và transaction advisory locks với lifecycle khác nhau. Với connection pool, session-level lock nếu không release đúng trước khi trả connection về pool có thể làm test sau thừa hưởng lock/session state. Thường dễ kiểm soát hơn khi dùng transaction-scoped lock trong phạm vi DB transaction, nhưng vẫn phải biết tài nguyên cần bảo vệ có tồn tại suốt transaction ấy không.

### Lease không phải khóa vĩnh viễn

Redis/DB-based distributed lease có thể hết hạn nếu worker tạm ngừng; tác nhân mới lấy lock trong khi tác nhân cũ tỉnh lại. Với shared state nguy hiểm, cân nhắc fencing token/version và kiểm tra ownership trước khi commit side effect. Đừng chỉ `SETNX` rồi tin rằng mọi resource đã được bảo vệ mãi mãi.

### Khi nào không nên tự làm distributed lock?

Nếu có thể cấp một database/schema/topic/queue/tenant sandbox riêng cho mỗi CI job, đó thường là lựa chọn đơn giản và ít lỗi hơn cơ chế lease phức tạp. Khóa cross-process còn làm suite chậm và dễ biến test thành wait bottleneck.

## 24. READ/READ_WRITE có thể làm test nhanh hơn khóa mọi thứ

Giả sử có:

- 30 repository read-only tests.
- 2 tests chạy migration/reset catalog.
- 10 tests dùng fixture riêng hoàn toàn.

Nếu khóa tất cả 42 tests ở một key `"database"` với `READ_WRITE`, gần như mọi test bị tuần tự hóa.

Thiết kế tốt hơn:

```text
30 readers same shared catalog:
  @ResourceLock("catalog:shared", READ)

2 tests rebuilding shared catalog:
  @ResourceLock("catalog:shared", READ_WRITE)

10 tests on own schemas/IDs:
  No lock required
```

READ locks có thể chạy cùng nhau nếu không có writer; writer cần độc quyền với readers/writers trên cùng key. Điều này phù hợp *nếu readers thực sự không làm thay đổi state*.

### Ẩn tác động ghi

Một query có thể gián tiếp gây:

- Cache population/eviction.
- Bảng `last_accessed` hoặc metrics persisted.
- Update denormalized view.
- Trigger hay stored procedure có side effect.

Nếu tác động này thuộc tài nguyên shared mà các test khác reset, hoặc chọn `READ_WRITE` hoặc tách data/khóa thêm resource thích hợp. “Method có tên read” không đủ để khai báo `READ`.

### Khóa không cam kết fairness hay test order

`@ResourceLock` điều phối mutual exclusion, không bảo đảm test A chạy trước B và không nên dùng nó để làm test B phụ thuộc dữ liệu do A tạo. Nếu cần kịch bản A → B → C, gói trong **một test scenario** hoặc setup state rõ trước mỗi case, với các assertions từng bước.

## 25. Coi khóa là một hợp đồng của toàn suite

Khóa chỉ đáng tin khi **mọi test truy cập shared resource đều khai báo**.

### Một thay đổi thường bị bỏ sót

Ban đầu:

```text
CatalogResetIT:       @ResourceLock("catalog", READ_WRITE)
CatalogQueryIT:       @ResourceLock("catalog", READ)
```

Sáu tháng sau, một class mới được thêm:

```java
class CatalogSearchIT {
    @Test
    void searchesCatalog() {
        // Đọc shared catalog nhưng quên @ResourceLock.
    }
}
```

JUnit không biết class mới truy cập catalog; nó có thể chạy ngay khi reset đang diễn ra. Vì vậy resource locking cần được hướng dẫn trong test architecture conventions, code review và test fixtures.

### Tối ưu cách thể hiện

- Đặt các resource key trong constants được dùng chung.
- Dùng base class/annotation tổng hợp khi thích hợp và được kiểm tra inheritance semantics.
- Đặt documentation ngắn gần fixture API: “mọi caller phải giữ khóa X”.
- Tách helper có quyền reset state khỏi helper chỉ đọc.
- Ưu tiên API fixture cấp namespace riêng để người viết test không phải nhớ khóa thủ công.

### Một anti-pattern: khóa trong helper mà không rõ scope

Một helper gọi `synchronized` trên một Java object có thể khóa nội bộ của helper, nhưng không ngăn test B đọc trạng thái ngoài helper ngay khi test A tiếp tục xử lý. Nếu cần bảo vệ **toàn bộ scenario từ setup → call → verify → cleanup**, lock phải bao quanh vùng đó, không chỉ một dòng reset.

## 26. Tài nguyên có nhiều khóa: tránh nhầm granularity và deadlock

Một integration scenario có thể đụng nhiều shared resources:

```text
Test A: shared DB catalog + shared WireMock payment server
Test B: shared WireMock payment server + shared Redis cache
Test C: shared DB catalog + shared Redis cache
```

Nếu chỉ khai báo một khóa mỗi test, chúng có thể tranh chấp trên tài nguyên thứ hai. Ghi đủ resource keys vào declaration. Khi dùng nhiều cơ chế khóa khác nhau (JUnit lock, SQL row/advisory lock, Java `ReentrantLock`, distributed lease), cần tránh chờ vòng tròn.

### Vòng chờ nguy hiểm

```text
Thread A:
  holds Java lock X
  waits for PostgreSQL row Y

Thread B:
  holds PostgreSQL row Y
  waits for Java lock X

→ deadlock hoặc timeout kéo dài.
```

JUnit scheduler có cơ chế quản lý resource locks của nó, nhưng **không thể tự phát hiện hoặc giải quyết mọi deadlock trong code ứng dụng và hệ thống ngoài**. Cần lock ordering thống nhất, giới hạn timeout và teardown dứt điểm.

### Không giữ JUnit lock lâu vì chờ vô hạn

Nếu một test giữ `@ResourceLock` và chờ Kafka consumer không bao giờ ready, toàn bộ các tests cùng key có thể bị chặn trong suite. Dùng readiness/progress observation, `Awaitility` hoặc bounded `Future.get`/`CountDownLatch.await`, kèm diagnostic output để biết chính xác bước nào quá hạn.

### SQL deadlock là bài test nghiệp vụ khác

Nếu mục tiêu là chứng minh retry trên PostgreSQL deadlock hoặc lock timeout, **phải tạo hai transactions thật** ở đúng vùng tranh chấp. Không khóa cả hai tests/scenarios bằng JUnit để tránh deadlock: như vậy không còn kiểm thử failure mode cần thiết.

## 27. Đừng dùng Thread.sleep làm bộ đồng bộ hóa

`Thread.sleep(1000)` không chứng minh consumer đã subscribe, transaction đã commit hay queue đã rỗng. Runner CI chậm hoặc nhanh có thể tạo kết quả khác.

### Chờ một điều kiện đo được

```java
import static org.awaitility.Awaitility.await;

await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        Integer count = jdbcTemplate.queryForObject(
            """
            SELECT count(*)
            FROM enrollment_notifications
            WHERE event_id = ?
            """,
            Integer.class,
            eventId
        );
        assertThat(count).isEqualTo(1);
    });
```

Code cần Awaitility và bảng/schema fixture tương ứng. Đây là oracle committed DB state của consumer; không phải phép đo broker arrival order.

### Khi cần giữ worker đúng vị trí

```java
CountDownLatch workerStarted = new CountDownLatch(1);
CountDownLatch releaseWorker = new CountDownLatch(1);

executor.execute(() -> {
    workerStarted.countDown();
    try {
        if (!releaseWorker.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Test worker was never released");
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    }
});

try {
    assertThat(workerStarted.await(
        5, TimeUnit.SECONDS)).isTrue();
    // Kiểm tra trạng thái khi worker chắc chắn đang giữ chỗ.
} finally {
    releaseWorker.countDown();
}
```

Trong test thực, cần đợi `Future`/terminal state sau khi thả latch và shutdown executor nếu test sở hữu nó. `CountDownLatch` cho phép điều khiển thời điểm một thao tác được chạy; nó không thay thế resource lock giữa các test methods khi cả hai cùng sử dụng shared state.

### Chọn deadline hợp lý

Timeout quá ngắn gây flaky trên CI; timeout quá dài làm suite bị treo khó chẩn đoán. Dùng deadline vừa đủ theo môi trường, in context về resource key, current state, pool metrics, group assignment hoặc transaction ID khi timeout. Đừng tăng mọi timeout lên vô hạn chỉ để che race.

## 28. Quy trình teardown: khóa chỉ có tác dụng nếu work đã dừng

Một failure mode thường gặp: method JUnit kết thúc, lock được thả, nhưng worker/thread/consumer của test vẫn chạy.

### Teardown có thứ tự

```text
1. Ngừng nhận công việc mới thuộc test (stop producer / scheduler).
2. Thả các latches test đang giữ.
3. Đợi/cancel jobs đang chạy theo contract và deadline.
4. Đợi effects terminal hoặc xử lý redelivery còn tồn.
5. Dừng test-owned consumer/listener.
6. Query committed state lần cuối để làm oracle.
7. Dọn chỉ dữ liệu và topology test sở hữu.
8. Stop/close only resources do test tạo.
9. Method kết thúc, JUnit lock mới được thả.
```

Không thể lúc nào cũng thực hiện thứ tự hoàn toàn giống nhau: có systems cần stop listener trước khi cancel producer. Nhưng bất biến phải giữ: **không có actor của test tiếp tục chạm shared resource sau khi test thả quyền sử dụng độc quyền**.

### Finally là cần thiết

Nếu một assertion ném exception giữa test, teardown trong dòng cuối test body sẽ không chạy. Dùng `try/finally`, `@AfterEach` hoặc extension lifecycle; khi dùng lock, cleanup phải diễn ra khi resource vẫn được bảo vệ.

### Không xóa dữ liệu thuộc về test khác

Ngay cả khi đang giữ JUnit lock, một lệnh `TRUNCATE` trên shared database có thể xóa dữ liệu của **test ở JVM khác**. Resource lock chỉ giảm tranh chấp trong engine, không cấp quyền ownership đối với dữ liệu ngoài engine. Chỉ dọn theo namespace/ID được cấp hoặc dùng môi trường độc quyền thực sự.

## 29. Ví dụ end-to-end: test HTTP API dùng một external sandbox account

Giả sử payment provider sandbox chỉ cấp một tài khoản thử nghiệm và cho phép một active session tại một thời điểm. Mỗi integration test gọi API của ứng dụng, ứng dụng gọi payment provider và update `payment_attempt` trong PostgreSQL. Nếu cả hai test chạy đồng thời với cùng sandbox credentials, provider có thể từ chối một request hoặc làm session state của request kia bị thay đổi.

### Quyết định cô lập

1. Nếu có thể tạo nhiều sandbox accounts, cấp account theo class/test hoặc CI shard.
2. Nếu provider có idempotency key và session namespace riêng, dùng test-specific keys theo contract.
3. Nếu **thực sự chỉ có một account**, cần khóa ở **phạm vi mọi tác nhân** có thể dùng account đó. `@ResourceLock` chỉ đủ khi tất cả contenders nằm trong cùng JUnit Jupiter execution scope.
4. Nếu CI chạy forks/jobs song song, chạy riêng một exclusive pipeline stage hoặc cấp coordinator cross-process.

### Một test skeleton có khóa theo resource

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;
import org.springframework.boot.test.context.SpringBootTest;

@Tag("integration")
@Tag("external-sandbox")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PaymentSandboxIT {

    @Test
    @ResourceLock(
        value = "external:payment:sandbox-single-account",
        mode = ResourceAccessMode.READ_WRITE
    )
    void authorizesPaymentUsingSharedSandboxAccount() {
        UUID requestId = UUID.randomUUID();

        // 1. Gửi HTTP request đến Spring Boot server thật.
        // 2. Dùng external sandbox account đã được cấp.
        // 3. Assert response theo hợp đồng API.
        // 4. Query payment_attempt theo requestId.
        // 5. Đợi terminal state, cleanup chỉ dữ liệu của requestId.
    }
}
```

Đoạn code là skeleton, không phải test tự chạy được khi chưa có HTTP client/provider config/fixture. Tuyệt đối không ghi credentials trong source hoặc Markdown. Cần chắc chắn không có scheduler/background retry còn gọi account sau khi JUnit method return, nếu không khóa đã được thả quá sớm.

### Oracle phải độc lập

| Lớp | Oracle |
| --- | --- |
| HTTP | Status/body/correlation ID |
| External provider | Request ID/transaction reference theo API sandbox |
| PostgreSQL | Chỉ một committed payment attempt với requestId |
| Background worker | Retry/compensation hoàn tất trước teardown |
| Tài nguyên | Account session đã release hoặc reset theo provider contract |

Khóa chỉ giúp tránh nhiễm test; **không** chứng minh payment flow tự an toàn trước hai user transactions trong production. Đây là hai yêu cầu kiểm thử khác nhau.

## 30. Test matrix: cái gì cần khóa, cái gì nên cô lập?

| Tài nguyên và hoạt động | Giải pháp ưu tiên | Khi không thể cô lập | Phạm vi cần kiểm chứng |
| --- | --- | --- | --- |
| PostgreSQL rows theo request ID | Unique IDs + cleanup theo owner | Shared fixed row key | DB transaction + JUnit key phù hợp |
| Truncate/recreate toàn bảng | Schema/database riêng | `@ResourceLock` theo bảng | Không có fork/CI job khác dùng schema |
| Flyway/Liquibase migration test | Container/database riêng | Exclusive CI stage | Schema version/lifecycle |
| Redis cache per course | Test key prefix | Same key/DB reset | Redis namespace |
| Redis `FLUSHDB` | Redis instance/DB riêng | Lock toàn DB | Cross-process writes không diễn ra |
| Kafka publish events | Unique event IDs/topic/group | Fixed topic/group | Consumer assignment/offset |
| Kafka delete/recreate topic | Topic/container riêng | Topic admin lock | Broker metadata và external actors |
| Rabbit consume one queue | Test queue riêng | Fixed queue lock | Ack/prefetch/in-flight consumers |
| Rabbit purge queue | Dedicated queue/virtual host | Exclusive resource lock | Không có unacked work ngoài scope |
| WireMock mappings | Server/namespace riêng | Shared server reset lock | Stubs/journal/scenario state |
| Fixed network port | Dynamic port | Host-level coordination | Process/CI host, không chỉ JVM |
| CSV/file path | `@TempDir` | File path lock | OS filesystem/workspace |
| Static singleton map | Bean/test instance riêng | JVM resource key | Cached contexts/background tasks |
| `Locale.setDefault`/`TimeZone.setDefault` | Inject Locale/Clock/ZoneId | Global JVM lock + restore | Readers cũng tham gia |
| System property | Spring test properties/bean config | JVM property lock + restore | Singleton init behavior |
| Shared container stop/reset | Container riêng hoặc lifecycle chung | Owner-only teardown | Spring context cache |
| External sandbox account | Account/tenant theo shard | Exclusive CI job/distributed lease | Toàn hệ thống, không chỉ JUnit |
| Production concurrent update | Database invariant/optimistic lock | Không serialize requests | Two independent transactions |

### Những quyết định cần ghi trong test plan

Với mỗi shared resource, ghi:

1. Tên và danh tính tài nguyên.
2. Test nào đọc, test nào sửa, test nào stop/delete.
3. Namespace/isolation được cấp thế nào.
4. Nếu dùng khóa: resource key, access mode, execution scope.
5. Cross-process strategy cho build forks và CI shards.
6. Lifecycle owner và teardown sequence.
7. Oracle chứng minh tài nguyên không còn bị giữ sau test.

Chỉ ghi “dùng shared Testcontainer” là chưa đủ thông tin để quyết định chạy song song an toàn.

## 31. Những cách sửa sai phổ biến

| Anti-pattern | Vì sao không an toàn? | Thay bằng |
| --- | --- | --- |
| Thêm `@ResourceLock` ở một test duy nhất | Test khác không đăng ký key vẫn chạy song song | Quy ước chung toàn suite |
| Dùng hai khóa khác chuỗi tên cho cùng queue | JUnit thấy hai tài nguyên độc lập | Constants/key namespace chuẩn |
| Dùng key `"postgres"` cho mọi test | Tuần tự hóa cả tests dùng schema độc lập | Key đúng phạm vi mutation |
| Khóa từng dòng cleanup, không bao cả scenario | Reader có thể chạy trong lúc fixture chưa sẵn | Khóa setup → verify → cleanup |
| Dùng `READ` cho test tự ghi cache | Writers có thể overlap với readers | `READ_WRITE` hoặc tách state |
| Dùng `@Isolated` cho mọi class | CI chậm; che thiết kế fixture yếu | Namespace/test-owned resource |
| Tin JUnit lock xuyên JVM forks | Mỗi engine có lock manager riêng | Isolation theo shard/CI coordinator |
| Tin khóa chặn Spring background workers | Worker không tuân theo JUnit scheduler | Chờ terminal/stop jobs |
| `Thread.sleep` để “đợi không còn tranh chấp” | Không kiểm chứng state thực | Latch/Awaitility/deadline |
| `TRUNCATE` shared schema để cleanup nhanh | Xóa rows test khác | Cleanup theo ID hoặc schema riêng |
| `FLUSHDB` chung mỗi `@BeforeEach` | Xóa cache/lock keys của test khác | Prefix hoặc Redis riêng |
| Reset WireMock server toàn cục trong `@AfterEach` | Test khác đang gọi mất stub | Server riêng/lock shared |
| Purge Rabbit queue production/test chung | Làm mất ready messages của consumer khác | Queue per test |
| Recreate Kafka topic đang có consumers | Metadata/offset/assignment biến động | Topic riêng per class |
| Reuse Kafka group cố định cho test probes | Consumers chia partition; mất record ở probe | Group ID per test/class |
| `@DirtiesContext` coi là transaction cleanup | Không xóa broker/DB data ngoài JVM | Cleanup theo owner |
| Stop Testcontainer dùng chung trong test method | Test khác vẫn giữ connection | Owner quản lý lifecycle |
| Thay global JVM setting không restore | Test sau nhiễm trạng thái | `try/finally` hoặc dependency injection |
| Dùng mutex Java để bảo vệ remote sandbox | JVM khác không thấy mutex | Coordinator / account allocation |
| Dùng resource lock để test race nghiệp vụ | Đã loại bỏ race cần kiểm tra | Giữ concurrent operations thật |
| Chỉ verify HTTP status | Shared side effect/duplicate có thể còn | DB/broker/external oracle |
| Chạy test song song mà dùng IDs cố định | Data collision | UUID/correlation ID/namespace riêng |

## 32. Chẩn đoán khi test chỉ fail trong parallel mode

### Bước 1: xác định test nào tranh cùng tài nguyên

Ghi lại:

- Test class/method đang chạy.
- Resource key nếu có.
- PostgreSQL DB/schema/table/tenant/request IDs.
- Kafka topic/partition/group/offset.
- Rabbit queue/consumer tag/delivery state.
- Redis key prefix hoặc logical DB.
- WireMock server port và scenario state.
- External sandbox account ID đã được **mask phù hợp**.

Không log secrets/tokens hay toàn bộ payload chứa dữ liệu học viên thật.

### Bước 2: phân biệt xung đột test với lỗi production

Nếu test A và B chỉ tranh vì cả hai dùng fixture ID `"fixed-user-1"`, đổi fixture ID thường giải quyết; không cần khóa. Nếu hai requests cùng user trong **cùng một test** nhằm kiểm tra unique constraint, phải giữ concurrency đó và assert đúng database state.

### Bước 3: thử tối thiểu để xác định phạm vi

| Thử nghiệm | Nếu hết lỗi | Diễn giải |
| --- | --- | --- |
| Chạy class đơn lẻ | Có | Có thể shared state với class khác |
| Tắt JUnit parallel trong một fork | Có | Có thể intra-engine race |
| Giữ JUnit parallel nhưng tắt nhiều forks | Có | Có thể cross-fork resource collision |
| Chạy shards riêng database/schema | Có | Có thể cross-job fixture collision |
| Unique IDs/topics/queues | Có | Xung đột namespace nhiều khả năng là nguyên nhân |
| Dùng external lock/CI exclusive job | Có | Shared external resource không tách được |

Đây là **gợi ý chẩn đoán**, không phải bằng chứng nhân quả tuyệt đối. Một lỗi timing có thể biến mất khi chạy chậm đi dù root cause nằm trong production code. Cần dùng logs, metrics và test fixture để chứng minh tài nguyên nào bị tranh chấp.

### Bước 4: kiểm tra sau khi sửa

Chạy lặp lại với JUnit parallel + build forks phù hợp CI, ghi counts và diagnostics. Không tự nhận “không flaky nữa” sau hai lượt chạy. Test cần có invariant rõ, teardown đúng và isolation có thể giải thích, chứ không chỉ tăng sleep.

## 33. Một quy trình refactor từ shared state sang test-owned resources

### Trước

```java
@BeforeEach
void reset() {
    jdbcTemplate.update("DELETE FROM enrollments");
    redisConnection.flushDb();
    wireMockServer.resetAll();
}
```

Ba thao tác này xóa state của mọi test dùng chung resources. Khóa toàn suite có thể giảm lỗi nhưng không scale cho CI forks.

### Sau: có ownership

```java
record TestScope(
    UUID tenantId,
    UUID courseId,
    String correlationId,
    String redisPrefix
) {
    static TestScope newScope() {
        String runId = UUID.randomUUID().toString();
        return new TestScope(
            UUID.randomUUID(),
            UUID.randomUUID(),
            runId,
            "it:" + runId + ":"
        );
    }
}
```

Fixture helper nhận `TestScope`, seed rows với tenant/course IDs riêng, cache dùng prefix riêng, HTTP clients gắn correlation ID riêng. Teardown:

```java
void cleanup(TestScope scope) {
    jdbcTemplate.update(
        "DELETE FROM enrollments WHERE tenant_id = ?",
        scope.tenantId()
    );

    // Xóa đúng Redis keys thuộc scope.redisPrefix().
    // Dừng đúng listener/probe của scope trước khi cleanup.
}
```

Đây là pattern minh họa: nếu schema có foreign keys/outbox rows, cleanup phải theo thứ tự constraint phù hợp và không xóa dữ liệu còn được background worker sử dụng. Không áp dụng trực tiếp `DELETE WHERE tenant_id` nếu tenant ID được chia sẻ với tests khác hoặc dữ liệu thật.

### Khi test cần toàn bộ server “sạch”

Một test migration hoặc cache-reset policy có thể thực sự cần database/Redis trống. Khi đó cấp **Testcontainer/schema/DB riêng cho test** thay vì bắt tất cả test khác ngừng chạy. Shared infrastructure chỉ phù hợp khi test có khả năng khoanh vùng state.

## 34. Bài thực hành: làm cho ba integration test chạy song song an toàn

### Bối cảnh

Một service ghi danh học viên có:

```text
HTTP POST /api/enrollments
    ↓
EnrollmentService
    ↓
PostgreSQL enrollments + outbox
    ↓
Kafka enrollment-events
    ↓
EnrollmentProjectionListener
    ↓
PostgreSQL enrollment_projection
    ↓
Redis cache course-enrollment-count
```

Ba nhóm test ban đầu:

1. `EnrollmentApiIT`: gọi HTTP thật, tạo ghi danh, kiểm tra DB/outbox.
2. `EnrollmentProjectionIT`: publish Kafka event, đợi projection và cache.
3. `EnrollmentMigrationIT`: truncate projection, chạy migration, kiểm tra kết quả.

Hiện tại cả ba cùng dùng một PostgreSQL schema, một Kafka topic, một Redis DB và đôi khi reset tất cả resources trong `@BeforeEach`. Khi CI bật parallel execution, các test hỏng ngẫu nhiên.

### Mục tiêu

Refactor sao cho:

- Hai test đầu có thể chạy song song **không cần khóa** nếu fixture data độc lập.
- Migration test dùng schema/container riêng hoặc có lịch độc quyền được chứng minh.
- Không có consumer nhận event ngoài test scope.
- Không có `FLUSHDB` làm xóa cache test khác.
- Mọi resource được dọn theo ownership.
- Một test mới được thêm không cần đoán các lock keys ẩn.

### Bài 1 — Bảng kê tài nguyên

Lập bảng với các cột: resource ID, shared? mutable?, owner, isolation strategy, lock key nếu bắt buộc, lifecycle/cleanup. Ghi rõ cả **JUnit engine scope** và **build/CI scope**.

### Bài 2 — Cô lập fixture

Cấp `tenantId`, `enrollmentId`, `correlationId` duy nhất. Cấu hình query assertions theo IDs của test. Thay `DELETE FROM enrollments` bằng cleanup có WHERE theo scope hoặc chạy trên schema riêng.

### Bài 3 — Kafka và Redis

Đưa event ID vào payload/headers, dùng group ID riêng cho probe. Nếu topic không đổi được, kiểm tra không có test nào reset topic/offset trong khi test khác chạy; tách topic theo class khi có thể. Redis dùng key prefix từ test scope, tránh `FLUSHDB` chung.

### Bài 4 — Chỗ thật sự cần khóa

Giả sử migration test vẫn phải truncate một bảng fixed schema và không thể cấp schema riêng ngay. Đặt:

```java
@ResourceLock(
    value = "pg:shared-schema:enrollment-projection",
    mode = ResourceAccessMode.READ_WRITE
)
```

trên migration test; đặt `READ`/`READ_WRITE` cùng key trên mọi test còn lại đọc/ghi bảng trong cùng engine. Nếu nhiều forks/CI shards cùng schema, phải thay bằng độc quyền ở cấp build hoặc schema riêng. Đây là **giải pháp tạm** nếu shared schema chưa được loại bỏ.

### Bài 5 — Test teardown

Dùng latch giữ consumer đến giữa xử lý. Trong `finally`:

1. Dừng publish mới của test.
2. Thả latch.
3. Chờ projection commit hoặc fail theo deadline.
4. Dừng listener/probe test-owned.
5. Xóa rows/Redis keys của scope.

Chạy lại cả ba test song song nhiều lần theo đúng cấu hình CI. Nếu xảy ra timeout, in correlation IDs, topic/group và trạng thái consumer/DB để chẩn đoán thay vì tăng sleep.

### Bài 6 — Cross-fork

Bật hai Gradle test forks hoặc chia suite thành hai CI shards có cơ sở hạ tầng thử nghiệm chung. Quan sát rằng literal `@ResourceLock` không bảo vệ cross-fork. Đổi tên schema/topic/queue/Redis prefix theo shard, rồi xác minh suite không còn đạp nhau. Không chạy thí nghiệm này trên staging/production data.

## 35. Given–When–Then: ma trận test khóa và cô lập

| Test | Given | When | Then |
| --- | --- | --- | --- |
| `writersDoNotOverlapInOneEngine` | Hai tests cùng key `READ_WRITE` | JUnit chạy concurrent | Critical test scenarios không overlap |
| `readersCanRunTogether` | Hai tests chỉ đọc cùng immutable catalog, `READ` | Cùng chạy | Không chặn không cần thiết |
| `writerWaitsForReaders` | Reader `READ` đang trong scenario | Writer `READ_WRITE` bắt đầu | Không sửa shared state khi reader còn giữ lock |
| `usesDistinctTenantFixtures` | Hai tests chung PostgreSQL | Cùng INSERT | IDs/data không va chạm |
| `migrationDoesNotTruncateOtherData` | Test migration có schema riêng | Chạy với API test | API data không bị xóa |
| `kafkaProbeHasIndependentGroup` | Hai tests publish events | Subscribe cùng topic | Mỗi probe nhận events phù hợp group/filter |
| `rabbitQueueIsNotPurgedByPeer` | Hai queue namespaces riêng | Một test teardown | Messages test kia còn |
| `wireMockResetIsNotGlobal` | Hai server/stub namespaces | Một test reset | Test kia vẫn nhận response đúng |
| `redisKeysAreScoped` | Hai prefixes | Cleanup một test | Prefix còn lại không bị xóa |
| `restoresJvmDefaultsOnFailure` | Test đổi Locale/TimeZone rồi fail | `finally` chạy | Defaults trở về baseline |
| `backgroundWorkStopsBeforeRelease` | Worker test còn processing | Test teardown | Không chạm shared state sau test |
| `sharedContainerOutlivesConsumers` | Spring context dùng Testcontainer | Class khác khởi động | Không trỏ vào container đã stop |
| `crossForkIsolationWorks` | Hai JVM cùng infrastructure | Chạy đồng thời | Schema/topic/IDs phân tách |
| `realBusinessRaceStillDetected` | Hai HTTP calls cùng enrollment key | Gửi đồng thời | Unique/idempotency invariant đúng |

### Lưu ý khi kiểm tra “writer waits for readers”

Đừng dùng `Thread.sleep` rồi assert thời gian chính xác. Nếu cần kiểm tra scheduling JUnit, có thể dùng fixture với latches và metrics ghi rõ lúc reader vào/ra critical region, lúc writer vào region; test phải tránh tự tạo dependency khiến engine không bao giờ cấp slot. Đây là **test cơ chế/kiến trúc**, không phải bài test business logic cần chạy cho mọi commit.

Khi kiểm tra resource lock trên một suite thực, không thể mặc định JUnit sẽ bắt đầu hai methods đúng lúc để quan sát overlap. Tốt hơn là thiết kế fixture độc lập, dùng test-specific correlation IDs và theo dõi không có contamination.

## 36. Câu hỏi tự đánh giá

1. Khi nào hai test dùng cùng database server vẫn có thể chạy song song an toàn?
2. Tại sao `TRUNCATE` nguy hiểm hơn `DELETE WHERE id = ownId` trong parallel CI?
3. `@ResourceLock` điều phối cái gì và trong phạm vi nào?
4. Vì sao chỉ một test khai báo `@ResourceLock` không đủ?
5. `ResourceAccessMode.READ` khác `READ_WRITE` ra sao?
6. Nếu HTTP GET ghi access-count, nên coi test đó là read-only không?
7. `@Isolated` khác resource key lock ở điểm nào?
8. Vì sao `@Isolated` không tự cleanup singleton/Redis state?
9. Vì sao test method order không thay thế test fixture isolation?
10. Vì sao khóa quá rộng làm suite chậm nhưng không tăng độ đúng?
11. Khi một method cần thay đổi cả Redis và WireMock, phải khóa thế nào?
12. Vì sao những resource keys có tên khác nhau không được JUnit coi là cùng tài nguyên?
13. Vì sao khóa theo một row không đủ khi test khác `TRUNCATE` cả bảng?
14. `@ResourceLock` có ngăn Gradle fork hoặc CI shard khác dùng cùng database không?
15. Khi nào chọn schema/database theo build ID thay vì distributed lock?
16. PostgreSQL advisory lock có bảo vệ các transactions không xin advisory lock không?
17. Vì sao session advisory lock nguy hiểm nếu trả JDBC connection về pool mà chưa release?
18. JUnit lock có tự đợi worker `@Async` chạy xong không?
19. Vì sao cùng Kafka group ID có thể khiến hai test tranh partitions?
20. Unique event ID và topic/group riêng hỗ trợ isolation thế nào?
21. RabbitMQ `purgeQueue` có xóa được message đang unacked ở consumer không?
22. Vì sao WireMock `resetAll` có thể gây false failures khi parallel?
23. `@TempDir` giúp loại bỏ nhu cầu khóa filesystem như thế nào?
24. Vì sao dynamic HTTP port thường tốt hơn khóa port cố định?
25. Thay `Locale.setDefault` bằng inject `Locale`/`Clock` có lợi ích gì?
26. `@DirtiesContext` có phải là JUnit lock không? Nó có dọn được topic Kafka không?
27. Vì sao Testcontainers lifecycle phải tương thích Spring context cache?
28. Khóa test resource khác `SELECT FOR UPDATE`/optimistic locking nghiệp vụ thế nào?
29. Vì sao không dùng resource lock để loại bỏ concurrency của test race condition?
30. Một test chạy xanh khi chạy riêng nhưng fail khi parallel nên được chẩn đoán theo trình tự nào?
31. Vì sao timeout và cleanup trong `finally` quan trọng khi test đang giữ resource key?
32. Có những trường hợp nào phải chạy độc quyền ở cấp CI thay vì JUnit?

## 37. Checklist review trước khi bật parallel integration tests

- [ ] Xác định danh tính/owner cho mọi shared mutable resource.
- [ ] Phân biệt shared server và shared data; không khóa vì trùng JDBC URL đơn thuần.
- [ ] Ưu tiên IDs, tenant, schema, topic, queue, prefix và file path riêng.
- [ ] Tránh reset toàn DB/Redis/broker/stub server trong `@BeforeEach` chung.
- [ ] Cleanup chỉ xóa dữ liệu và topology do test sở hữu.
- [ ] Không dùng generated IDs/sequence được chia sẻ làm fixture oracle duy nhất.
- [ ] JUnit parallel execution được bật và kiểm tra đúng trong build/test reports.
- [ ] Đã xem xét JUnit mode, class-level/method-level annotation và lifecycle.
- [ ] `@ResourceLock` key phản ánh tài nguyên thật, không phải tên test class.
- [ ] Mọi test đọc/ghi cùng tài nguyên trong engine dùng cùng key.
- [ ] `READ` chỉ dùng cho tác vụ thật sự không sửa state liên quan.
- [ ] `READ_WRITE` dùng cho reset/mutation cần độc quyền.
- [ ] Khóa chỉ áp dụng ở vùng tối thiểu, không serialize toàn suite vô ích.
- [ ] Nếu cần `@Isolated`, có lý do tài nguyên và kế hoạch giảm scope khi khả thi.
- [ ] Không dùng JUnit khóa để che race condition production cần kiểm thử.
- [ ] Không phụ thuộc vào thứ tự test methods để seed fixtures.
- [ ] Đã tính đến Maven/Gradle forks và CI shards không chia sẻ JUnit lock.
- [ ] Shared external account có allocator/coordinator/exclusive job khi cần.
- [ ] PostgreSQL migration/DDL tests có database/schema riêng hoặc lịch độc quyền.
- [ ] Không gọi `TRUNCATE` vào schema nhiều test processes đang dùng.
- [ ] Kafka test probes dùng đúng topic, group ID và event IDs riêng.
- [ ] Không reset Kafka offsets/topic khi consumer khác đang chạy.
- [ ] RabbitMQ queues/consumers/delivery states được cách ly theo topology.
- [ ] Không purge RabbitMQ queue được chia sẻ với test khác hoặc process khác.
- [ ] Redis key prefix/DB strategy rõ ràng; tránh `FLUSHDB` không kiểm soát.
- [ ] WireMock stubs/scenarios/journal không bị reset giữa calls của test khác.
- [ ] Filesystem dùng `@TempDir` hoặc workspace riêng khi có thể.
- [ ] Network listeners dùng dynamic ports; fixed ports có phạm vi phối hợp phù hợp.
- [ ] Global JVM defaults/system properties được restore trong `finally`.
- [ ] ThreadLocal/MDC/SecurityContext được dọn sau mỗi task; không che leak bằng khóa.
- [ ] Mock bean/reset lifecycle không phá tests dùng cached ApplicationContext.
- [ ] Spring context cache và Testcontainers lifetime được quản lý đồng bộ.
- [ ] Không stop container/broker/client mà test khác còn sở hữu hoặc sử dụng.
- [ ] Async jobs/listeners có terminal-state oracle trước khi test method return.
- [ ] Teardown release latch, cancel/await workers và cleanup trong deadline hữu hạn.
- [ ] Không dùng `Thread.sleep` để thay readiness/commit/ack signals.
- [ ] Test assertions lọc đúng requestId/eventId/tenantId riêng.
- [ ] Không chỉ assert HTTP success; đã đối chiếu committed DB/broker side effects.
- [ ] Test race nghiệp vụ vẫn tạo cạnh tranh thật bằng threads/transactions độc lập.
- [ ] Cross-fork/parallel CI thử nghiệm dùng infrastructure tách namespace.
- [ ] CI thu logs/metrics hữu ích nhưng mask secrets và thông tin nhạy cảm.
- [ ] Các khóa legacy có owner, phạm vi, lý do và điều kiện refactor được ghi rõ.

## 38. Tổng kết

**Khóa tài nguyên không thể chia sẻ an toàn** là một biện pháp quản lý phạm vi test, không phải cách thay thế cô lập fixture hoặc sửa lỗi concurrency của sản phẩm. Trước khi dùng `@ResourceLock`, phải nhận diện tài nguyên bị tranh chấp, tác nhân nào có thể sửa nó, scope của các tác nhân và liệu có thể tách state theo ID/schema/topic/queue/port/path hay không.

Trong JUnit Jupiter, `READ` cho phép những readers phù hợp cùng chạy, còn `READ_WRITE` yêu cầu độc quyền với những test nodes khai báo cùng key. `@Isolated` hữu ích khi cả class tác động state global khó chia nhỏ. Nhưng khóa JUnit không tự vượt qua JVM forks, CI shards, tiến trình ngoài hoặc những background tasks còn sống sau khi method kết thúc. Với tài nguyên dùng chung thật sự xuyên process, nên cấp namespace riêng hoặc thực hiện điều phối độc quyền ở tầng cơ sở hạ tầng/CI phù hợp.

Một bộ integration test ổn định phải kết hợp **fixture có owner, khóa đúng phạm vi, transaction và broker semantics thật, teardown có deadline, cùng oracle độc lập ở API/DB/messaging**. Khi chọn đúng ranh giới, các test không còn đạp nhau, vẫn chạy song song được với hiệu suất tốt và không che những lỗi race condition mà hệ thống cần phát hiện.
