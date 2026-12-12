# Giữ trạng thái singleton không làm nhiễm các test dùng chung context

## 1. Vì sao một test chạy riêng thì xanh nhưng chạy cả suite lại đỏ?

Giả sử bộ kiểm thử của một nền tảng học tập có hai kịch bản:

- Kịch bản A: khóa học còn mở, học viên ghi danh thành công.
- Kịch bản B: khóa học đã đóng, yêu cầu ghi danh phải bị từ chối.

Hai test đều tạo fixture PostgreSQL riêng. Khi chạy từng lớp, chúng đều xanh. Tuy nhiên, chạy cả suite khiến B đôi khi nhận kết quả “khóa học vẫn mở” từ một cache hoặc một trường mutable trong singleton mà A đã thay đổi. Database có thể đã được rollback hoặc làm sạch, nhưng **trạng thái trong bộ nhớ của Spring bean vẫn còn**.

Đây là hiện tượng **ô nhiễm trạng thái giữa các bài test** (*cross-test state contamination*). Nó làm mất tính độc lập của test, gây lỗi phụ thuộc thứ tự, đôi khi chỉ xuất hiện khi CI chạy song song hoặc khi Spring tái sử dụng `ApplicationContext`.

Trong chương **Spring TestContext** thuộc module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta học cách bảo vệ tính độc lập của các bài kiểm thử tích hợp giữa API, service, database, messaging và phụ thuộc ngoài. Bài này tập trung vào **singleton bean có trạng thái mutable**, cách Spring TestContext cache và tái sử dụng context, cùng chiến lược fixture, transaction và Testcontainers giúp test ổn định trong CI.

> Nguyên tắc chính: **Không dùng việc tạo lại test instance hoặc rollback database để thay thế việc kiểm soát trạng thái của singleton dùng chung.** Trước tiên thiết kế singleton càng ít trạng thái mutable càng tốt; nếu trạng thái cần tồn tại, xác định rõ chủ sở hữu, vòng đời, cách cô lập và cách kiểm chứng việc khởi tạo lại.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vòng đời của **JUnit test instance**, **Spring singleton bean**, **ApplicationContext cache**, **database container** và **dữ liệu nghiệp vụ**.
2. Nhận biết rò rỉ trạng thái qua field mutable, Spring Cache, in-memory idempotency, bean giả lập, static variable, scheduler và callback bất đồng bộ.
3. Chọn giữa thiết kế **stateless**, fixture mang ID riêng, reset có chủ đích và `@DirtiesContext` dựa theo loại trạng thái.
4. Viết JUnit/Spring TestContext integration test dùng PostgreSQL Testcontainers để kiểm chứng cache invalidation và DB state mà không dựa vào thứ tự test.
5. Cô lập tác động từ Kafka, HTTP stub, transaction và parallel execution.
6. Chẩn đoán test xanh khi chạy riêng nhưng đỏ khi chạy thành bộ trên CI.

## 2. Singleton là singleton của context, không phải của cả ứng dụng mãi mãi

Theo scope mặc định của Spring, một bean singleton thường có **một instance cho mỗi bean definition trong một `ApplicationContext`**. Nó không nhất thiết là singleton trên toàn JVM: hai application context riêng có thể chứa hai instance của cùng một bean class.

Ngược lại, Spring TestContext có thể **tái sử dụng cùng một application context giữa nhiều test method và test class** có cấu hình tương đương. Khi đó các bean singleton bên trong cũng được tái sử dụng; field của chúng không được tự reset sau mỗi method.

```mermaid
flowchart TD
    A["JUnit test class A<br/>test instance A1 / A2"] --> C["Spring TestContext cache"]
    B["JUnit test class B<br/>test instance B1"] --> C
    C --> D["ApplicationContext được tái sử dụng"]
    D --> S["Singleton EnrollmentService"]
    D --> K["Singleton CacheManager"]
    D --> R["Singleton Repository / DataSource"]
    R --> PG[("PostgreSQL Testcontainer")]
    S --> K
    E["JUnit test class C<br/>cấu hình khác"] --> F["ApplicationContext khác"]
    F --> S2["Singleton instance khác"]
```

Sơ đồ mang tính khái niệm: hai class chỉ dùng cùng context khi **cache key của Spring TestContext thực sự tương thích**, bao gồm những phần cấu hình ảnh hưởng cache key. Việc trùng annotation `@SpringBootTest` chưa bảo đảm luôn trùng context.

### Năm vòng đời phải phân biệt

| Đối tượng | Vòng đời điển hình | Điều được giữ lại giữa test? |
| --- | --- | --- |
| **JUnit Jupiter test instance** | Mặc định mới cho mỗi test method (`PER_METHOD`) | Field của **test instance** thường không giữ giữa method |
| **Spring `ApplicationContext`** | Tải khi cần, có thể cache và tái sử dụng giữa class | Bean definitions, singleton instances, các thành phần quản lý bởi context |
| **Singleton bean** | Một bean instance trong context, cho tới khi context bị hủy | Mọi field mutable, cache nội bộ, counter, queue, reference |
| **Testcontainers PostgreSQL/Kafka** | Theo class, theo nhóm hoặc theo JVM tùy cấu hình | Dữ liệu DB/topic có thể vẫn còn nếu dùng chung container |
| **Dữ liệu bài test** | Do setup/cleanup/transaction quyết định | Có thể còn trong DB, cache, broker hoặc hệ thống ngoài |

Một điểm dễ nhầm: `@TestInstance(PER_CLASS)` của Jupiter chỉ thay đổi vòng đời **test instance**. Nó không phải công tắc bật/tắt Spring singleton và không giải quyết trạng thái đã nằm trong `ApplicationContext`.

## 3. Cơ chế ô nhiễm trạng thái: một đường truyền rất dễ bị bỏ qua

Giả sử `CourseOpenService` dùng cache để giảm số lần truy vấn khóa học:

1. Test A chuẩn bị khóa học `course-123` có trạng thái `OPEN`.
2. Gọi `isOpen(course-123)` làm singleton cache ghi nhớ `true`.
3. Test A kết thúc và rollback hoặc xóa bản ghi database.
4. Test B tạo khóa học có **cùng ID** nhưng `CLOSED`.
5. Test B gọi `isOpen(course-123)`, nhận `true` từ cache thay vì truy vấn database.

```mermaid
sequenceDiagram
    participant A as Test A
    participant Cache as Singleton cache
    participant DB as PostgreSQL
    participant B as Test B
    A->>DB: Seed course-123 = OPEN
    A->>Cache: isOpen(course-123)
    Cache->>DB: SELECT status
    DB-->>Cache: OPEN
    Cache-->>A: true (được cache)
    A->>DB: Cleanup / rollback
    B->>DB: Seed course-123 = CLOSED
    B->>Cache: isOpen(course-123)
    Cache-->>B: true (giá trị cũ)
    Note over B,DB: Không có SELECT mới; test B bị nhiễm
```

Điều đáng chú ý: **rollback database không rollback heap Java hoặc cache**. Một transaction có thể hoàn tác `INSERT`/`UPDATE`, nhưng không tự hoàn tác:

- `HashMap` hoặc `ConcurrentHashMap` nằm trong singleton;
- Spring Cache/Redis nếu không có cơ chế rollback phù hợp;
- static field hoặc biến môi trường đã sửa;
- message đã gửi ra Kafka;
- request HTTP đã gửi tới đối tác hoặc stub;
- tác vụ bất đồng bộ đã được xếp lịch.

Vì vậy, chiến lược cô lập không thể chỉ gồm một annotation `@Transactional` trên mọi test.

## 4. Phân loại trạng thái trước khi chọn cách sửa

Không phải mọi trạng thái giữ lại đều là bug. Một số singleton **cần** cache, pool hoặc metrics; vấn đề là xác định chúng có được phép giữ thông tin của test trước hay không.

| Nguồn trạng thái | Ví dụ | Phạm vi sống | Tác hại điển hình | Cách xử lý ưu tiên |
| --- | --- | --- | --- | --- |
| Field mutable của service | `lastCourseId`, `currentLearner`, `lastError` | Một singleton trong context | Request/test này ghi đè trạng thái request khác | Bỏ field, dùng local variable hoặc immutable command |
| In-memory counter | `Map<learnerId, attempts>` | Context hoặc JVM | Test sau bị giới hạn sai; race khi chạy song song | Tách thành store có vòng đời rõ và key/namespace test |
| Spring Cache | Cache trạng thái khóa học | Context; tùy provider có thể ngoài process | Trả dữ liệu cũ; test order dependent | Fixture ID riêng, evict theo nghiệp vụ, clear có kiểm soát ở setup |
| Static mutable field | `static Set<String> seenIds` | Classloader/JVM | Không hết khi context bị đóng | Tránh global mutable state; cleanup riêng nếu không thể thay |
| In-memory idempotency | `ConcurrentHashMap<eventId, Boolean>` | Singleton consumer | Message test sau bị coi là đã xử lý | Lưu idempotency bền vững hoặc namespace rõ; kiểm thử replay |
| Clock/test override | Bean `MutableClock` hoặc static time holder | Context/JVM | Test sau dùng “ngày hôm qua” | Dùng Clock cố định/immutable theo scenario hoặc reset |
| HTTP stub mapping | WireMock mappings, request journal | Stub instance/container | Test này nhận response của test khác | Reset stub state theo test, tách mapping/ID |
| Kafka consumer/probe | Record queue, consumer offset, group ID | Broker/listener/consumer | Nhận nhầm event, mất message | eventId/group/topic riêng; chờ xử lý xong |
| Async task/scheduler | Task còn chạy khi test kết thúc | Executor do context quản lý | Viết DB/cache sau cleanup | Đồng bộ điểm hoàn tất, tắt scheduler ngoài scope có chủ đích |
| DB/Testcontainers | Enrollment/outbox còn trong database | Container/data volume | Query bắt nhầm dữ liệu cũ | UUID riêng, transaction đúng, cleanup hoặc schema riêng |

Hãy dùng bảng này làm **bản kiểm kê trạng thái** (*state inventory*) khi một test phụ thuộc thứ tự. Nó ngăn việc chọn sai công cụ: ví dụ, xóa PostgreSQL không xóa được static map; `@DirtiesContext` không xóa được Kafka topic nằm ngoài Spring.

## 5. Anti-pattern: singleton giữ dữ liệu request trong field

Một thiết kế không an toàn:

```java
@Service
class EnrollmentDecisionService {
    private UUID lastLearnerId;       // Mutable, dùng chung
    private boolean lastWasEligible;  // Mutable, dùng chung

    boolean canEnroll(UUID learnerId, UUID courseId) {
        lastLearnerId = learnerId;
        lastWasEligible = validateBusinessRules(learnerId, courseId);
        return lastWasEligible;
    }

    // Minh họa anti-pattern; phụ thuộc nghiệp vụ được lược bớt.
    private boolean validateBusinessRules(UUID learnerId, UUID courseId) {
        return true;
    }
}
```

Hai request đồng thời có thể ghi đè `lastLearnerId` và `lastWasEligible`. Ngay cả khi dùng `volatile` hoặc `AtomicReference`, field vẫn là **trạng thái chia sẻ có semantics sai**: tính nguyên tử của một thao tác không tự biến “người dùng cuối cùng” thành dữ liệu đúng cho từng request.

Thiết kế ưu tiên:

```java
@Service
class EnrollmentDecisionService {
    private final CourseRepository courseRepository;

    EnrollmentDecisionService(CourseRepository courseRepository) {
        this.courseRepository = courseRepository;
    }

    boolean canEnroll(UUID learnerId, UUID courseId) {
        // Mọi trạng thái của lời gọi nằm trong biến cục bộ.
        Course course = courseRepository.findRequired(courseId);
        boolean eligible = course.isOpenForEnrollment();
        return eligible;
    }
}
```

Các kiểu `CourseRepository` và `Course` chỉ là thành phần minh họa của ứng dụng. Điểm quan trọng là **service singleton có dependency bất biến (final) nhưng không lưu trạng thái tạm của từng request vào field**. Một bean singleton stateless thường dễ tái sử dụng, dễ chạy song song và dễ kiểm thử hơn.

### Nếu nghiệp vụ thực sự cần lưu trạng thái?

Hãy phân biệt:

- **Trạng thái của một yêu cầu:** đặt trong tham số, local variables hoặc immutable command/result.
- **Trạng thái nghiệp vụ dài hạn:** lưu vào repository/database và bảo vệ bằng transaction, constraint.
- **Trạng thái cache có thể dựng lại:** dùng cache có key đúng, chính sách invalidation và TTL rõ ràng.
- **Trạng thái phiên/luồng xử lý:** dùng cấu trúc riêng có ownership và lifecycle phù hợp; không mặc định nhét vào service singleton.

Không tự động đổi bean thành scope `prototype` hoặc `request` chỉ để che bug. Thay đổi scope có thể làm logic vòng đời phức tạp hơn, trong khi nguyên nhân là dữ liệu mutable đặt nhầm chỗ.

## 6. Nhận diện một test bị rò rỉ trạng thái

Đây là ví dụ **cố ý thất bại** để minh họa lỗi; không nên đưa kiểu test phụ thuộc thứ tự này thành bộ regression chính thức.

```java
@Component
class LastEnrollmentTracker {
    private UUID lastCourseId;

    void record(UUID courseId) {
        lastCourseId = courseId;
    }

    UUID lastCourseId() {
        return lastCourseId;
    }
}

@SpringBootTest
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class SingletonLeakDemonstrationTest {
    @Autowired LastEnrollmentTracker tracker;

    @Test
    @Order(1)
    void firstScenarioRecordsCourse() {
        tracker.record(UUID.randomUUID());
        assertThat(tracker.lastCourseId()).isNotNull();
    }

    @Test
    @Order(2)
    void secondScenarioAssumesCleanBean() {
        // Cố ý fail: cùng context giữ singleton của test trước.
        assertThat(tracker.lastCourseId()).isNull();
    }
}
```

Tại sao `@TestInstance(PER_METHOD)` không cứu được? Vì JUnit có thể tạo hai object `SingletonLeakDemonstrationTest` khác nhau, nhưng cả hai đều inject **cùng `LastEnrollmentTracker` bean**. Nếu test class khác cũng dùng được cache key tương ứng, tình trạng có thể lan sang class khác.

**Đừng sửa demo bằng `@Order` để ép một test “dọn rác” chạy trước test khác.** Trong production test suite, mỗi kịch bản phải tự thiết lập tiền điều kiện và tự chịu trách nhiệm về state nó sử dụng.

## 7. Chiến lược phòng ngừa theo thứ tự ưu tiên

Thay vì dùng ngay `@DirtiesContext`, hãy đi từ thay đổi ít tốn kém nhất và đúng nguyên nhân nhất:

1. **Thiết kế stateless:** loại bỏ field mutable thuộc request hoặc nghiệp vụ khỏi singleton.
2. **Phân vùng theo key:** dùng UUID, correlation ID, tenant/test namespace riêng, tránh dùng chung khóa cố định.
3. **Đảm bảo invalidation là hành vi production:** khi sửa khóa học, cache phải được evict/updated theo contract, không chỉ khi test chạy.
4. **Reset tại điểm setup/teardown được kiểm soát:** chỉ với tài nguyên có lifecycle và API reset rõ ràng, chẳng hạn Spring Cache hoặc HTTP stub của test.
5. **Cô lập tài nguyên thật:** database/schema/container, Kafka topic/group, HTTP stub instance khi side effect không thể rollback đơn giản.
6. **Dùng `@DirtiesContext` khi chính context không còn tái sử dụng an toàn:** cấu hình/bean graph hoặc trạng thái singleton không thể reset hợp lý.

| Giải pháp | Ưu điểm | Nhược điểm | Dùng khi |
| --- | --- | --- | --- |
| Stateless singleton | Ít rủi ro nhất, an toàn khi concurrent | Có thể cần thiết kế lại service | State request đang nằm trong field |
| Fixture key riêng | Đơn giản, cô lập song song | Không chữa cache global key sai hoặc static state | State được phân vùng theo ID |
| Cache eviction/reset tường minh | Nhanh, giữ context cache | Có nguy cơ che bug invalidation nếu dùng sai bài test | Setup độc lập cho cache có API quản lý |
| Tách bean/adapter có lifecycle rõ | Dễ test, cô lập nghiệp vụ và hạ tầng | Cần thêm interface/cấu hình | Bộ nhớ đệm, idempotency hay fake store |
| Container/schema riêng | Cô lập DB/broker mạnh | Startup nặng, dùng nhiều tài nguyên | State ngoài context không thể chia sẻ |
| `@DirtiesContext` | Tạo context mới khi thực sự cần | Chậm và không tự dọn state ngoài context | Test làm hỏng singleton/bean wiring và không có reset an toàn |

Một bài test không nên “được sửa cho xanh” bằng cách xóa các dấu vết cần kiểm chứng. Ví dụ, nếu đang test việc cập nhật khóa học làm cache hết stale, **không được tự clear cache giữa thao tác cập nhật và assertion**, vì đó chính là bug cần phát hiện.

## 8. Spring Cache: giữ fixture sạch nhưng vẫn kiểm tra invalidation thật

Spring Cache là nguồn ô nhiễm quen thuộc vì `CacheManager` thường là bean dùng chung trong context. Cache có thể tồn tại trong bộ nhớ (ví dụ ConcurrentMapCache), trong Redis hoặc một provider ngoài process. **Loại cache quyết định reset phải tác động vào đâu**.

### 8.1. Cơ chế cache nghiệp vụ minh họa

Giả sử có bảng `courses(id, code, status)` trên PostgreSQL và ứng dụng bật Spring caching. Hai service:

```java
@Service
class CourseAvailabilityService {
    private final JdbcTemplate jdbc;

    CourseAvailabilityService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Cacheable(cacheNames = "course-open", key = "#courseId")
    public boolean isOpen(UUID courseId) {
        String status = jdbc.queryForObject(
            "SELECT status FROM courses WHERE id = ?",
            String.class,
            courseId
        );
        return "OPEN".equals(status);
    }
}

@Service
class CourseAdministrationService {
    private final JdbcTemplate jdbc;

    CourseAdministrationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    @CacheEvict(cacheNames = "course-open", key = "#courseId")
    public void closeCourse(UUID courseId) {
        jdbc.update(
            "UPDATE courses SET status = 'CLOSED' WHERE id = ?",
            courseId
        );
    }
}
```

Mẫu giả định `@EnableCaching` đã được cấu hình và phương thức được gọi qua Spring-managed proxy. Spring AOP dùng proxy thông thường sẽ không áp dụng `@Cacheable` cho self-invocation. Với hệ thống yêu cầu eviction **chỉ sau khi transaction commit**, cần cấu hình/điểm invalidation theo commit (ví dụ event AFTER_COMMIT hoặc transaction-aware cache), không mặc định rằng thứ tự advice cache và transaction luôn thỏa điều đó.

### 8.2. Hai mục tiêu test khác nhau

**Test A — isolation của fixture:** muốn test nào cũng bắt đầu từ cache sạch; dùng `CacheManager.getCache("course-open").clear()` ở `@BeforeEach`. Đây là việc chuẩn bị môi trường.

**Test B — business invalidation:** gọi `availability.isOpen(...)` để làm nóng cache; gọi `administration.closeCourse(...)` qua Spring bean; **không clear cache** giữa hai hành động; assert lần đọc tiếp theo phản ánh `CLOSED`. Đây là kiểm tra logic vô hiệu hóa cache của production.

Phân biệt rõ hai kiểu test giúp chúng ta không vô tình chữa bug bằng test helper.

## 9. Integration test minh họa: JUnit + Spring TestContext + PostgreSQL Testcontainers

Ví dụ sau kiểm tra một singleton cache được chia sẻ nhưng **không làm nhiễm fixture giữa test**, đồng thời giữ một test riêng để xác minh eviction.

Giả định dự án có:

- Spring Boot, `JdbcTemplate`, Spring caching với `@EnableCaching` và hai service ở mục 8.
- PostgreSQL migrations tạo bảng `courses(id UUID PRIMARY KEY, code TEXT UNIQUE, status TEXT)`.
- Spring Boot Test, PostgreSQL JDBC driver, Testcontainers JUnit Jupiter/PostgreSQL.
- Profile `test` kết nối Testcontainers và không chạy background job có thể sửa dữ liệu ngoài scope.

Đây là mã minh họa theo hợp đồng giả định; cần dùng import và dependency tương ứng trong dự án thực tế.

```java
import java.util.Objects;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Tag("integration")
@Tag("database")
@Testcontainers
@SpringBootTest
@ActiveProfiles("test")
class CourseCacheIsolationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void registerDatasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired CacheManager cacheManager;
    @Autowired CourseAvailabilityService availability;
    @Autowired CourseAdministrationService administration;

    private UUID courseId;

    @BeforeEach
    void prepareIndependentFixture() {
        // Setup isolation: không phụ thuộc test trước hoặc cached value.
        Cache cache = Objects.requireNonNull(
            cacheManager.getCache("course-open"),
            "Expected application cache: course-open"
        );
        cache.clear();

        courseId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
            courseId,
            "COURSE-" + courseId,
            "OPEN"
        );
    }

    @Test
    void cacheReadsOpenCourseFromRealDatabase() {
        assertThat(availability.isOpen(courseId)).isTrue();
        assertThat(availability.isOpen(courseId)).isTrue();
        // Hai lần gọi chứng minh kết quả; muốn chứng minh cache hit
        // cần đo số query/metric riêng, không suy ra từ hai assertion này.
    }

    @Test
    void closingCourseEvictsCachedValueThroughBusinessOperation() {
        // Làm nóng cache bằng chính service bean.
        assertThat(availability.isOpen(courseId)).isTrue();

        // Act: sản phẩm phải tự invalidation; KHÔNG cache.clear() ở đây.
        administration.closeCourse(courseId);

        String storedStatus = jdbc.queryForObject(
            "SELECT status FROM courses WHERE id = ?",
            String.class,
            courseId
        );
        assertThat(storedStatus).isEqualTo("CLOSED");
        assertThat(availability.isOpen(courseId)).isFalse();
    }
}
```

### Những gì bài test thực sự chứng minh

1. `ApplicationContext` tạo service, cache manager, repository adapter/JDBC và transaction infrastructure theo cấu hình Spring.
2. `PostgreSQLContainer` cung cấp database thật. `@DynamicPropertySource` đưa URL động vào datasource, không hardcode `localhost:5432`.
3. `@BeforeEach` bảo vệ trạng thái bắt đầu: cache được reset trước kịch bản; course fixture mang UUID riêng.
4. Trong test `closingCourse...`, hành động thay đổi trạng thái đi qua Spring bean và production invalidation; test không tự clear cache sau lời gọi ấy.
5. JDBC query xác minh database đã lưu `CLOSED`; phép gọi tiếp theo lên service xác minh giá trị cache quan sát được.

**Giới hạn:** bài test không kiểm tra HTTP endpoint, Kafka hoặc Redis nếu cache provider thực tế không phải Redis. Nó cũng chưa chứng minh eviction có thứ tự **sau commit** trong mọi tình huống lỗi; đó cần test transaction thất bại riêng. `@SpringBootTest` chỉ giúp chạy đồ thị bean; phần kiểm chứng cụ thể do lời gọi và assertion quyết định.

### Rủi ro khi chạy test song song

`cache.clear()` là thao tác trên **cache chung**, không an toàn nếu một test khác đang dùng cùng cache trong thời gian chạy song song. Dù hai test có UUID khác nhau, clear toàn cache vẫn có thể làm thay đổi kết quả đo cache hit của test khác.

Với suite chạy đồng thời, ưu tiên cache/key/test context riêng hoặc phối hợp thông qua cơ chế resource isolation. Nếu bắt buộc dùng cache chung, có thể serialization test truy cập resource ấy; nhưng **JUnit `@ResourceLock` chỉ điều phối trong một phạm vi thực thi phù hợp của Jupiter**, không bảo vệ giữa các JVM hoặc CI runner khác nhau.

## 10. Tại sao rollback DB không giải quyết được singleton state?

Hai transaction độc lập không quản lý cùng một loại trạng thái:

```text
Spring JDBC transaction:
  INSERT learner
  INSERT enrollment
  INSERT outbox event
  COMMIT hoặc ROLLBACK

Singleton / cache / external state:
  tracker.put(learnerId, ...)
  cache.put(courseId, open)
  producer.send(Kafka record)
  httpClient.post(...)
  KHÔNG tự rollback cùng JDBC transaction
```

Trong `@DataJpaTest`, một transaction của test thường được rollback sau mỗi method, rất hữu ích để cô lập dữ liệu persistence **trong đúng phạm vi**. Nhưng nó không xóa `ConcurrentHashMap` của singleton hoặc message đã rời process.

Với `MockMvc` chạy đồng bộ cùng thread, `@Transactional` trên test có thể bao cả request xử lý cùng thread; khi assert database, test có thể đang đọc dữ liệu **chưa commit**. Nếu mục tiêu là chứng minh application service commit enrollment/outbox, hãy tách transaction test khỏi luồng nghiệp vụ và quan sát sau request. Với HTTP thật chạy thread khác, test transaction không tự rollback được dữ liệu đã commit trong server thread.

### Một sai lầm phổ biến

```java
@SpringBootTest
@Transactional  // Rollback DB cuối test, nhưng singleton vẫn giữ map.
class EnrollmentIT {
    @Autowired EnrollmentAttemptTracker tracker;
    // ...
}
```

Đừng kết luận “mọi thứ đã được reset” chỉ vì `@Transactional`. Cần liệt kê những loại state có thể tiếp tục sống ngoài transaction, đặc biệt cache, broker và các thread nền.

## 11. Khi nào nên reset state ở setup/teardown?

Đặt điểm reset ở **chủ thể thực sự sở hữu state** thay vì quét toàn hệ thống:

| State | Reset/cô lập đúng nơi | Ghi chú |
| --- | --- | --- |
| Test fixture JDBC | Tạo ID riêng, cleanup hàng của chính test hoặc DB/schema riêng | Không phụ thuộc dữ liệu lớp khác |
| Spring Cache | Clear cache cụ thể hoặc evict key; không làm giữa Act và Assert invalidation | Cần xét provider local/distributed |
| HTTP stub mappings và requests | Reset stub hoặc dùng instance/mapping riêng | Tránh response từ test trước |
| Mockito test bean | Framework/test lifecycle reset mock và khai báo stubbing theo test | Reset mock không reset singleton sản phẩm khác |
| In-memory test double có state | Expose reset có chủ đích trong test fixture hoặc tạo context/bean mới | Không lạm dụng test-only API trong production bean |
| Scheduled/async worker | Chờ tác vụ kết thúc; cấu hình disable có chủ đích khi ngoài scope | Không cleanup DB khi worker còn đang ghi |
| Kafka | Topic, group, eventId riêng; quản lý consumer offset theo scope | Đóng context không xóa topic/record |
| Static/global variable | Tránh dùng; nếu bất khả kháng, cleanup theo ownership JVM | `@DirtiesContext` thường không xóa static state |

### Reset bằng `@BeforeEach` hay `@AfterEach`?

- **`@BeforeEach`** thiết lập tiền điều kiện độc lập ngay trước Act; giúp test không phụ thuộc kết quả test trước. Phù hợp để clear một cache/test double nhỏ mà test **không cần kiểm chứng lịch sử**.
- **`@AfterEach`** giải phóng tài nguyên do chính test tạo, ví dụ đóng consumer probe hoặc reset stub requests; nên hoạt động được kể cả khi assertion thất bại.
- **Cả hai** có thể cần khi một resource được chia sẻ, nhưng tránh reset toàn cục tác động tới test đồng thời.

Mọi reset phải được mô tả như **fixture isolation**, không phải thao tác ứng dụng. Nếu mục tiêu test là “chuyển khóa học OPEN → CLOSED làm evict cache”, việc gọi reset ngay trước assertion làm test mất khả năng phát hiện bug.

## 12. @DirtiesContext: công cụ mạnh nhưng không phải câu trả lời mặc định

`@DirtiesContext` báo cho Spring TestContext rằng context bị “bẩn” và không nên tái sử dụng tiếp theo theo mode cấu hình. Framework có thể đóng/loại context khỏi cache và tải lại khi cần.

```java
@SpringBootTest
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class ApplicationContextMutationIT {
    // Chỉ dùng khi test thật sự khiến context/bean state
    // không thể tái sử dụng an toàn sau class.
}
```

### Nên dùng khi

- Test cố ý thay đổi trạng thái bean/context mang tính toàn cục và **không có API reset an toàn**.
- Một kịch bản kiểm tra initialization/shutdown hoặc cấu hình mà context hiện tại không thể dùng lại đúng nghĩa.
- Một test setup thay thế thành phần hoặc phá điều kiện dùng chung của context theo cách không thể khôi phục.

### Không nên dùng chỉ vì

- Một enrollment row còn trong PostgreSQL và có thể cleanup theo ID.
- Cache có API `evict`/`clear` rõ ràng nhưng test chưa thiết kế fixture.
- Muốn “sửa nhanh” hiện tượng flakiness mà chưa xác định nguồn state.
- Một static variable hoặc Kafka topic nằm ngoài context vẫn còn nguyên sau khi context bị đóng.

| Điều `@DirtiesContext` có thể làm | Điều nó **không** bảo đảm |
| --- | --- |
| Loại và đóng Spring context khỏi cache theo mode | Xóa database, Kafka topic hoặc HTTP stub ở process khác |
| Dựng lại singleton Spring khi context mới được tạo | Reset `static` field cùng classloader |
| Chạy lại một số bean lifecycle/startup logic | Đảm bảo producer event cũ không còn trong broker |
| Tránh tái sử dụng bean đã bị test làm bẩn | Giải quyết nguyên nhân nghiệp vụ dùng shared mutable state |

Khởi động lại context có thể tái chạy migration, kết nối broker và tạo background jobs, làm CI chậm và gây những lỗi mới. Chỉ đặt `@DirtiesContext` ở phạm vi hẹp nhất phù hợp, và đo chi phí trước khi áp dụng hàng loạt.

## 13. Spring bean override và Mockito không giống việc reset mọi singleton

Với test controller, thay service bằng Mockito bean có thể là cách cô lập đúng:

```java
@WebMvcTest(EnrollmentController.class)
class EnrollmentWebTest {
    @Autowired MockMvc mvc;

    @MockitoBean EnrollmentUseCase useCase;

    @Test
    void invalidInputDoesNotReachUseCase() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"learnerId\":\"bad-uuid\"}"))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(useCase);
    }
}
```

Ví dụ dùng `@MockitoBean` của Spring Framework 6.2+ (thường ở Spring Boot 3.4+); trên các phiên bản cũ có thể gặp `@MockBean`. Cần import Spring MVC/Mockito/JUnit phù hợp, DTO có UUID và cấu hình security cho phép request tới MVC. Nếu security chặn `401/403`, chưa chứng minh được validation.

Spring test tooling có cơ chế reset **Mockito mocks/spies** theo vòng đời được cấu hình, nhưng điều đó **không reset các bean sản phẩm** khác như `CacheManager` hoặc một singleton tracker. Một mock có thể trở về trạng thái chưa stub mà cache production vẫn chứa dữ liệu của test trước.

Đồng thời, tổ hợp bean overrides là một thành phần ảnh hưởng cấu hình/cache key của Spring TestContext. Hai lớp có tập mock khác nhau có thể dùng hai context khác nhau. Điều này giúp cô lập một số state **tình cờ** nhưng không thể là chiến lược đáng tin; khi refactor test và cache key thay đổi, bug có thể quay lại.

## 14. Kafka, consumer và HTTP stub: state không dừng ở heap

Nhiều bug do singleton dễ xuất hiện khi bài integration test có message bất đồng bộ:

1. Test A phát `EnrollmentCreated(eventId=E1)`.
2. Listener singleton nhận message và ghi `E1` vào `seenEventIds` (một in-memory set).
3. Test A kết thúc, nhưng listener và `seenEventIds` vẫn còn khi context được dùng lại.
4. Test B vô tình gửi cùng `E1`; consumer bỏ qua message vì coi là trùng.

Nếu B đang kiểm tra idempotency thì hành vi có thể đúng, nhưng nếu B cần một tình huống xử lý mới, test đã bị nhiễm. Với production đa instance hoặc consumer restart, in-memory set còn có rủi ro lớn hơn vì không bảo vệ idempotency xuyên process.

### Thiết kế tốt hơn

- Dùng `eventId` và `correlationId` mới cho từng kịch bản, trừ test **cố ý replay cùng event**.
- Lưu idempotency bền vững trong database hoặc hệ thống thích hợp khi yêu cầu cần tồn tại qua restart; kiểm tra unique constraint/atomicity.
- Giữ Kafka listener/serializer/broker thật trong test cần kiểm chứng messaging; không chỉ gọi `consumer.handle(event)` trực tiếp.
- Chờ tín hiệu xử lý hoàn tất (DB effect, ack/offset, DLQ hoặc trạng thái) bằng điều kiện có timeout trước khi cleanup.
- Dùng consumer group/topic hoặc namespace phù hợp để các test song song không đọc nhầm record.

### HTTP stub cũng có state

WireMock/MockWebServer có thể giữ mappings, scenario state, request journal và response sequence. Nếu test A cấu hình lần gọi đầu trả `503`, lần sau `200`, test B dùng chung stub mà không reset có thể thấy response thứ hai ngay lập tức.

Các test cần chuẩn bị mapping riêng, reset server state ở ranh giới method nếu dùng chung instance, và xác minh request theo correlation/header hoặc path phù hợp. Không mock chính HTTP client đang kiểm chứng; giữ adapter thật và stub ở **đầu kia của giao thức**.

## 15. Concurrency: singleton dùng chung có thể bị nhiễm ngay trong một test

Ô nhiễm không chỉ xảy ra **giữa các test**; nó còn xảy ra giữa các request chạy song song **trong cùng một test**. Một mutable singleton field có thể bị race condition giữa hai thread:

```java
@Service
class UnsafeEnrollmentCounter {
    private int attempts;

    int recordAttempt() {
        return ++attempts; // Không atomic.
    }
}
```

Với business counter thực sự cần chia sẻ, `AtomicInteger` có thể giải quyết phép tăng nguyên tử trong **một process**, nhưng không cung cấp tính nhất quán xuyên nhiều application instances hoặc giữa restart. Nếu counter là quota nghiệp vụ, cần xác định lưu trữ, transaction, TTL và invariant phù hợp thay vì chỉ thêm `synchronized`.

### JUnit parallel execution

JUnit Jupiter hỗ trợ chạy song song nếu được cấu hình. Một điểm khởi đầu an toàn cho những test dùng cùng context/cache/container là tắt parallel execution cho nhóm chưa được cô lập:

```properties
junit.jupiter.execution.parallel.enabled=false
```

Khi cần chạy song song, có thể dùng resource lock để phối hợp các test của Jupiter có chung tài nguyên:

```java
@ResourceLock(
    value = "course-open-cache",
    mode = ResourceAccessMode.READ_WRITE
)
class CourseCacheIsolationIT {
    // Test truy cập một cache dùng chung trong JVM này.
}
```

Giới hạn quan trọng: resource lock áp dụng cho các test tương thích trong phạm vi scheduler/JVM của JUnit, **không** phải khóa phân tán giữa các Gradle/Maven forks hoặc nhiều CI runner. Với database, Redis và Kafka dùng chung giữa các job, dùng namespace/schema/topic riêng hoặc cơ chế cô lập thích hợp.

Việc tắt chạy song song có thể **làm giảm xác suất xuất hiện lỗi** nhưng không thay thế việc sửa shared mutable state trong code sản phẩm.

## 16. Kiểm thử phát hiện order dependency thay vì che nó

Một test thực sự độc lập phải chạy đúng trong ba điều kiện:

1. Chạy một mình trên môi trường sạch.
2. Chạy sau các test khác dùng cùng context.
3. Chạy lại và, nếu scope cho phép, chạy với các test độc lập theo thứ tự khác.

Quy trình chẩn đoán:

```mermaid
flowchart TD
    A["Test đỏ khi chạy suite,<br/>xanh khi chạy riêng"] --> B{"Nguồn state nằm ở đâu?"}
    B -->|Field / Spring cache| C["Kiểm tra singleton bean + context cache"]
    B -->|Static / system prop| D["Kiểm tra mutable global state"]
    B -->|PostgreSQL| E["Kiểm tra fixture, transaction, cleanup"]
    B -->|Kafka / HTTP stub| F["Kiểm tra eventId, topic/group, stub mappings"]
    C --> G["Tạo fixture độc lập hoặc reset đúng resource"]
    D --> G
    E --> G
    F --> G
    G --> H["Chạy riêng → chạy suite → lặp lại"]
    H --> I{"Ổn định?"}
    I -->|Không| B
    I -->|Có| J["Giữ regression test và giới hạn phạm vi"]
```

### Nên thu thập bằng chứng gì?

| Quan sát | Giúp phân biệt |
| --- | --- |
| `System.identityHashCode(bean)` cùng với thông tin context trong log test | Có tái sử dụng cùng singleton hay không (chỉ là log chẩn đoán) |
| Key và số phần tử cache trước `@BeforeEach` | Có giá trị tồn từ test trước không |
| UUID/correlation ID của fixture | Test đang đọc đúng bản ghi của mình không |
| Datasource metadata và container endpoint | Có trỏ nhầm PostgreSQL/container đã dừng không |
| DB row counts theo ID sau commit | Thay đổi có thực sự được lưu hay bị rollback |
| Kafka topic/key/eventId và consumer group | Có nhận nhầm record hoặc replay không |
| WireMock scenario/request log | Stub có kế thừa trạng thái test trước không |
| Thread/task completion | Có background job còn chạy sau khi test trả về không |

Không cần log bí mật hoặc payload cá nhân để chẩn đoán. UUID test, tên cache và số lượng bản ghi thường đủ; log password/token/secret là điều phải tránh.

### Phân biệt context reuse với config drift

Nếu hai class cùng bean nhưng test A chạy PostgreSQL container A, class B chạy container B, Spring TestContext cache có thể trở thành vấn đề nếu context giữ datasource của A sau khi A dừng. Vậy lỗi có thể xuất hiện như `connection refused`, không phải cache stale.

Biện pháp không chỉ là “dọn map”: hãy thiết kế **lifecycle container tương thích context cache**. Có thể dùng container sống đủ lâu cho những class chia sẻ context, hoặc tạo context riêng khi các nguồn kết nối động thực sự khác nhau. `@DirtiesContext` có vai trò khi cần ngăn tái sử dụng context trỏ tới phụ thuộc đã thay đổi, nhưng vẫn phải quản lý dữ liệu DB riêng.

## 17. Bộ chiến lược theo ranh giới tích hợp

| Mục tiêu kiểm thử | Singleton dễ gây nhiễm | Chiến lược isolation | Bằng chứng cần assert |
| --- | --- | --- | --- |
| API validation với `@WebMvcTest` | Mock use case, MVC config, security context | Reset mock theo lifecycle, request/principal độc lập | HTTP status/JSON và không gọi use case khi input sai |
| Service → PostgreSQL | Service cache, rule tracker | Stateless service, UUID riêng; cache evict khi scope cần | Trạng thái sau transaction và constraint |
| API → service → outbox | Service singleton, publisher/scheduler | Chặn background jobs ngoài scope có chủ đích; fixture riêng | HTTP result, enrollment và outbox đã commit |
| Cache invalidation | Spring Cache, cache provider | Clear ở Given, **không** clear sau Act | DB thay đổi và service đọc dữ liệu mới |
| Kafka consumer | Listener, dedup set, group offset | eventId/group riêng, persistent idempotency | Record xử lý đúng, không có side effect kép |
| HTTP client → stub | WireMock scenario, request journal | Reset stub/mapping riêng, correlation ID | Request và lỗi/retry đúng contract |
| Chạy song song | Cache chung, static state, DB/topic chung | Resource locks trong JVM; isolation riêng giữa runner | Test chạy ổn định khi lặp lại |

**Đừng chỉ kiểm tra “test pass”.** Hãy xác nhận ranh giới cần kiểm chứng thực sự chạy, và assertion đọc một quan sát không bị fixture trước đó ảnh hưởng.

## 18. Bài thực hành: tìm và sửa rò rỉ trạng thái

Một nhóm có ba bài integration test, đều chạy với `@SpringBootTest` và profile `test`:

```text
Test A:
  - Dùng courseId cố định = C1.
  - Seed C1 = OPEN.
  - Gọi availability.isOpen(C1), nhận true.
  - Rollback DB.

Test B:
  - Dùng lại courseId = C1.
  - Seed C1 = CLOSED.
  - Gọi availability.isOpen(C1), vẫn nhận true.

Test C:
  - Gửi Kafka eventId = E1.
  - Consumer singleton lưu E1 vào in-memory seenEventIds.
  - Bài test khác gửi lại E1 và bị coi là duplicate.
```

### Yêu cầu

Với A/B/C, xác định:

1. State nào còn tồn tại sau test?
2. Tại sao rollback hoặc JUnit test instance mới không xóa được state đó?
3. Cách sửa nào là giải pháp production, cách nào chỉ là fixture isolation?
4. Test nào cần được bổ sung để tránh dùng reset làm che bug?

### Gợi ý đáp án

| Trường hợp | Nguồn nhiễm | Sửa ưu tiên | Bài test phải giữ |
| --- | --- | --- | --- |
| A → B | `course-open` cache trong context | UUID riêng; invalidation khi course đổi trạng thái; clear ở setup nếu cần | Test riêng làm nóng cache, đổi trạng thái qua business service, assert dữ liệu mới mà **không** clear sau Act |
| C | `seenEventIds` trong singleton consumer | Event ID riêng; nếu cần idempotency qua restart, lưu trạng thái bền vững | Test phát **cùng eventId** hai lần có chủ đích và assert chỉ một tác động |

Nếu chỉ đặt `@DirtiesContext` lên A và B, bộ test có thể tạm xanh nhưng **cache invalidation thiếu trong production vẫn chưa được sửa**. Nếu chỉ thay mọi event ID bằng UUID ngẫu nhiên, test mới không bị nhiễm nhưng **chưa kiểm tra idempotency khi replay**. Một chiến lược đầy đủ có cả isolation giữa test lẫn test hành vi nghiệp vụ có state.

### Câu hỏi tự đánh giá

1. Spring singleton được chia sẻ trong phạm vi nào? Nó có mặc định là một object cho toàn JVM không?
2. Tại sao `@TestInstance(PER_METHOD)` không đồng nghĩa mỗi test có một singleton mới?
3. `@Transactional` rollback DB có xóa được field trong singleton hoặc Kafka message không?
4. Khi nào nên dùng `@BeforeEach` để clear cache, và khi nào không được clear?
5. `@DirtiesContext` có làm sạch static field, Redis cache và PostgreSQL container không?
6. Vì sao dùng UUID riêng giúp cô lập test nhưng không thay thế invalidation thật?
7. Điều gì có thể sai khi cùng `ApplicationContext` được cache nhưng container theo class đã dừng?
8. `@MockitoBean` được reset có khiến mọi Spring singleton khác được reset theo không?
9. `@ResourceLock` bảo vệ được hai CI runner dùng chung Kafka topic không?
10. Một bài test consumer cần làm gì để phân biệt event mới với replay intentional?

## 19. Checklist review trước khi chạy CI

- [ ] Singleton nghiệp vụ không giữ field mutable đại diện cho request/current user/current course.
- [ ] State cần lưu dài hạn có store/lifecycle/invariant rõ ràng, không dựa vào memory process nếu phải bền vững xuyên restart.
- [ ] Fixture dùng UUID/correlation ID riêng; không đọc bản ghi bất kỳ còn sót từ test trước.
- [ ] Đã phân loại state: context bean, static, cache, DB, Kafka, HTTP stub và async worker.
- [ ] Cache cleanup ở setup chỉ dùng cho isolation, không che bài test cần kiểm chứng invalidation.
- [ ] `@Transactional` của test không được dùng để suy luận sai về commit của service.
- [ ] Test có Spring context cache dùng cùng container lifecycle nhất quán.
- [ ] `@DirtiesContext` chỉ dùng khi context thật sự không thể tái sử dụng an toàn.
- [ ] Test doubles/mocks có vòng đời reset rõ ràng nhưng không được coi là reset bean sản phẩm.
- [ ] Kafka eventId, consumer group và HTTP stub scenario được tách hoặc reset theo scope.
- [ ] Background task/listener đã hoàn tất trước cleanup và trước khi kết luận “không có side effect”.
- [ ] Parallel execution chỉ bật khi state/cache/container dùng chung có chiến lược cô lập phù hợp.
- [ ] Bài test chạy độc lập, chạy suite và chạy lặp lại với kết quả nhất quán.
- [ ] CI lưu số test thực thi, nguyên nhân lỗi, log có correlation ID và không lộ secret.

## 20. Tổng kết

**Spring TestContext cache giúp kiểm thử tích hợp chạy nhanh hơn bằng cách tái sử dụng `ApplicationContext`, nhưng cũng có nghĩa các singleton bean có thể mang trạng thái mutable từ test này sang test khác.** JUnit tạo test instance mới không reset được Spring singleton; transaction rollback của database không reset cache, static state, message hay HTTP stub. Chiến lược bền vững là thiết kế service stateless, cô lập fixture theo key, định nghĩa vòng đời/invalidation cho state thực sự cần chia sẻ, và chỉ dùng `@DirtiesContext` khi context không còn tái sử dụng an toàn. Kết hợp JUnit, Spring TestContext, PostgreSQL/Kafka Testcontainers, transaction và oracle độc lập để vừa kiểm tra đúng hành vi của API–service–database–messaging, vừa duy trì bộ test ổn định, không phụ thuộc thứ tự trong CI.
