# Xử lý thứ tự không được bảo đảm của query, message và collection

## 1. Bài toán: test xanh vì dữ liệu tình cờ có đúng thứ tự

Một nền tảng học tập có trang danh sách ghi danh gần đây. Test tạo ba enrollment theo thứ tự A, B, C, gọi repository rồi assert kết quả là A, B, C. Trên máy developer, PostgreSQL trả rows theo thứ tự đó vì query đang dùng một index và dữ liệu fixture vừa được insert. Trong CI, sau khi thêm index hoặc đổi execution plan, kết quả thành B, A, C. Test đỏ dù nghiệp vụ không thay đổi.

Một luồng khác phát ba sự kiện `EnrollmentCreated`. Producer gửi theo thứ tự A, B, C, nhưng consumer xử lý bất đồng bộ bằng nhiều threads nên log hoàn tất thành B, A, C. Test lại assert A, B, C vì nghĩ broker bảo đảm toàn bộ luồng có một thứ tự duy nhất.

Trong Java, code lấy keys từ `HashMap` rồi serialize thành JSON array. Một lần chạy có thứ tự A, B, C; lần khác thành C, A, B. Test snapshot so sánh chuỗi JSON và thất bại.

Các lỗi này có chung nguyên nhân: **test đã biến một thứ tự tình cờ thành hợp đồng mà hệ thống không hề cam kết**.

Thứ tự có thể được bảo đảm ở một ranh giới nhưng không được bảo đảm ở ranh giới tiếp theo. SQL chỉ có thứ tự khi query yêu cầu rõ; Kafka có ordering theo partition chứ không phải global topic; RabbitMQ queue delivery order không đồng nghĩa consumer completion order; Java Map/Set có những implementation không bảo đảm iteration order.

Bài học thuộc chương **Thời gian và tính xác định** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Module hướng dẫn thiết kế kiểm thử tích hợp tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo test ổn định trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt thứ tự được bảo đảm bởi contract với thứ tự quan sát tình cờ.
2. Giải thích vì sao SQL không có `ORDER BY` không bảo đảm thứ tự rows.
3. Viết thứ tự tổng thể xác định bằng sort key có tie-breaker duy nhất.
4. Thiết kế pagination ổn định với composite sort key và keyset pagination.
5. Hiểu ordering của Kafka theo partition/key và những giới hạn của RabbitMQ delivery order.
6. Phân biệt message publish order, delivery order, handler start order và completion order.
7. Nhận diện collection Java có/không bảo đảm iteration order.
8. Viết assertions đúng khi order không thuộc contract, đồng thời giữ kiểm tra chặt khi order là yêu cầu nghiệp vụ.
9. Tạo integration tests trên PostgreSQL/broker thật mà không phụ thuộc execution plan, thread scheduling hoặc thứ tự fixture.
10. Kiểm tra thứ tự trong API, event stream, outbox và các collection được serialize.

## 2. Determinism và thứ tự: một khái niệm, nhiều ranh giới

**Deterministic test** là test có kết quả lặp lại khi các điều kiện được kiểm soát, và chỉ thất bại khi invariant cần kiểm tra bị vi phạm. Điều đó không có nghĩa mọi dữ liệu phải được sắp xếp theo một thứ tự duy nhất. Nếu contract không quy định thứ tự, test nên xác minh tập giá trị hoặc quan hệ cần thiết thay vì tự đặt ra thứ tự.

| Ranh giới | Điều có thể được bảo đảm | Điều không nên tự suy ra |
| --- | --- | --- |
| SQL query | Thứ tự được nêu rõ trong `ORDER BY` | Thứ tự vật lý của table/index |
| SQL với nhiều sort keys | Thứ tự theo các keys đã nêu | Thứ tự giữa các rows bằng nhau trên mọi keys |
| Kafka | Ordering trong một partition theo offset | Global ordering giữa partitions |
| RabbitMQ | Queue delivery semantics theo cấu hình | Consumer completion order với nhiều consumers |
| Java `List` | Iteration theo list order | List order phản ánh database order nếu query không sort |
| Java `HashMap`/`HashSet` | Không có iteration order contract | Thứ tự insert hoặc thứ tự giống lần chạy trước |
| Java `LinkedHashMap` | Insertion/access order theo mode đã chọn | Order nghiệp vụ nếu dữ liệu đến từ nguồn không có order |
| Java `TreeMap`/`TreeSet` | Comparator/natural ordering | Thứ tự giống source nếu comparator khác |
| Parallel stream | Terminal result theo semantics từng operation | Side effects của `forEach` theo encounter order |
| JSON object | Object member semantics không nên dựa trên textual key order | Byte-for-byte key order nếu serializer thay đổi |
| JSON array | Element order có ý nghĩa | Tự động sort elements nếu API không cam kết |

### Bốn câu hỏi trước khi viết assertion

1. **Ai sở hữu contract?** Database query, API endpoint, event schema, consumer hay collection?
2. **Thứ tự nào được bảo đảm?** FIFO, sort theo business field, per-key sequence, hay không có order?
3. **Tie được xử lý thế nào?** Nếu hai records có cùng timestamp/priority, thứ tự giữa chúng có deterministic không?
4. **Assertion cần bảo vệ điều gì?** Tập phần tử, số lượng/duplicate, quan hệ trước-sau hay toàn bộ thứ tự?

Nếu không trả lời được bốn câu hỏi này, assertion dạng `containsExactly(A, B, C)` thường quá mạnh.

## 3. SQL: table không phải danh sách có thứ tự

Một quan hệ trong relational database là tập rows. SQL không cam kết thứ tự kết quả nếu query không có `ORDER BY`. PostgreSQL có thể trả rows theo heap scan, index scan, bitmap scan, parallel plan hoặc plan khác tùy thống kê, index, vacuum, dữ liệu và phiên bản.

```sql
SELECT enrollment_id, user_id, registered_at
FROM enrollments
WHERE course_id = :courseId;
```

Query trên không yêu cầu thứ tự. Kết quả có thể trông như được insert order, primary key order hoặc index order trên một môi trường; đó không phải contract.

### Vì sao thứ tự tình cờ thay đổi?

- Thêm/bỏ index khiến optimizer chọn execution plan khác.
- PostgreSQL đổi từ sequential scan sang index/bitmap scan.
- Parallel query kết hợp kết quả từ nhiều workers.
- VACUUM, UPDATE, DELETE và page layout thay đổi vị trí vật lý.
- Dữ liệu fixture khác làm thống kê/plan khác.
- Nâng phiên bản database hoặc thay cấu hình planner.
- Query được mở rộng thêm JOIN, GROUP BY hoặc filter làm optimizer chọn plan mới.

**Không viết test để ép database luôn trả insertion order.** Nếu API cần newest-first, yêu cầu đó phải nằm trong query/repository contract.

## 4. ORDER BY phải đủ để xác định thứ tự

Một sort key không duy nhất có thể vẫn để lại ties:

```sql
SELECT enrollment_id, user_id, registered_at
FROM enrollments
WHERE course_id = :courseId
ORDER BY registered_at DESC;
```

Nếu nhiều rows cùng `registered_at`, database có quyền trả chúng theo thứ tự bất kỳ. Muốn deterministic order, thêm tie-breaker ổn định và duy nhất:

```sql
SELECT enrollment_id, user_id, registered_at
FROM enrollments
WHERE course_id = :courseId
ORDER BY registered_at DESC, enrollment_id ASC;
```

Ở đây `enrollment_id` là primary key giả định. Với cùng timestamp, row có ID nhỏ hơn đứng trước. Cần chọn hướng sort phù hợp nghiệp vụ; quan trọng là sort tuple xác định duy nhất mỗi row trong tập kết quả.

### Không nhất thiết tie-breaker phải là ID

Có thể dùng `(created_at, sequence_no)`, `(priority, tenant_id, work_id)` hoặc `(occurred_at, aggregate_version)`. Chọn key:

- Có semantics rõ ràng.
- Ổn định giữa các lần query/retry.
- Không null ngoài policy đã xác định.
- Phân biệt được mọi rows trong scope khi cần total order.

Một UUID random có thể dùng làm tie-breaker ổn định sau khi đã lưu, nhưng không mang ý nghĩa “đến trước” nếu nghiệp vụ cần chronological order. Không dùng `now()` làm tie-breaker duy nhất khi precision/time source có thể trùng.

### Total order và partial order

Nếu nghiệp vụ chỉ yêu cầu “ưu tiên các job có priority cao”, thứ tự giữa hai job cùng priority có thể không quan trọng. Khi đó contract chỉ định partial order theo priority. Nếu API cần pagination ổn định hoặc test exact list, phải mở rộng thành total order với tie-breaker. Đừng thêm nhiều sort keys không cần thiết vào mọi query nếu contract không yêu cầu.

## 5. NULL, collation và kiểu dữ liệu cũng ảnh hưởng order

Thứ tự không chỉ là ASC/DESC. PostgreSQL có semantics riêng cho NULL và collation.

### NULLS FIRST/LAST

```sql
SELECT course_id, published_at
FROM courses
ORDER BY published_at DESC NULLS LAST, course_id ASC;
```

Khai báo `NULLS LAST` khiến course chưa publish đứng sau course có thời điểm publish. Không dựa vào default NULL ordering nếu yêu cầu API phải nhất quán giữa các database dialect.

### Collation và chữ hoa/thường

Sort chuỗi phụ thuộc collation/locale. `Apple`, `apple`, `Ánh` và `banana` có thể được sắp xếp khác nhau tùy collation. Nếu API cần thứ tự không phân biệt hoa thường, có thể sort theo `lower(name)` cộng tie-breaker:

```sql
SELECT course_id, course_name
FROM courses
ORDER BY lower(course_name), course_id;
```

Nhưng `lower()` không tự định nghĩa mọi quy tắc Unicode normalization/accent folding. Nếu product cần locale-aware ordering, phải xác định locale/collation cụ thể và test trên database môi trường mục tiêu.

### Timestamp precision

Hai timestamps có thể bằng nhau sau khi chuyển đổi precision (ví dụ milliseconds từ API vào cột timestamp có microseconds). Nếu sort chỉ theo timestamp, ties vẫn có thể xuất hiện. Thêm key ổn định:

```sql
ORDER BY created_at DESC, enrollment_id DESC;
```

Không dùng timestamp làm bằng chứng thứ tự chính xác của hai events nếu clock nguồn không monotonic hoặc precision không đủ.

## 6. Spring Data và repository phải thể hiện order trong contract

### Derived query có Sort

```java
public interface EnrollmentRepository
        extends JpaRepository<Enrollment, UUID> {

    List<Enrollment> findByCourseId(
        UUID courseId,
        Sort sort
    );
}

Sort sort = Sort.by(
    Sort.Order.desc("registeredAt"),
    Sort.Order.asc("id")
);

List<Enrollment> rows =
    repository.findByCourseId(courseId, sort);
```

Đoạn code minh họa Spring Data JPA. `id` phải là property entity map tới unique key; tên property trong `Sort` là entity property, không nhất thiết tên cột SQL.

### JPQL có ORDER BY rõ

```java
@Query("""
    select e
    from Enrollment e
    where e.course.id = :courseId
    order by e.registeredAt desc, e.id asc
    """)
List<Enrollment> findRecentByCourseId(
    @Param("courseId") UUID courseId
);
```

Khi ordering là invariant cố định của method, đặt `ORDER BY` trong query giúp người gọi không quên truyền Sort. Nếu endpoint cho phép sort động, whitelist field và thêm tie-breaker mặc định trong service/repository.

### Native SQL

```java
@Query(value = """
    SELECT e.*
    FROM enrollments e
    WHERE e.course_id = :courseId
    ORDER BY e.registered_at DESC, e.enrollment_id ASC
    """, nativeQuery = true)
List<EnrollmentEntity> findRecent(
    @Param("courseId") UUID courseId
);
```

Native SQL cần đảm bảo tên cột, type mapping và dialect phù hợp PostgreSQL đang chạy. Testcontainers hữu ích vì H2 có thể khác semantics SQL/order/locking.

## 7. Pagination: ORDER BY ổn định là điều kiện tiên quyết

Offset pagination thường viết:

```sql
SELECT enrollment_id, registered_at
FROM enrollments
WHERE course_id = :courseId
ORDER BY registered_at DESC, enrollment_id ASC
LIMIT :pageSize OFFSET :offset;
```

Sort tuple cần deterministic, nếu không hai pages có thể lặp hoặc bỏ sót rows ngay cả khi dữ liệu không đổi.

### Vấn đề khi dữ liệu thay đổi giữa các pages

Giả sử page size 2:

```text
Ban đầu:
  A(10:00), B(09:00), C(08:00), D(07:00)

Page 1, OFFSET 0:
  A, B

Một row X(11:00) được insert.

Page 2, OFFSET 2:
  B, C

B bị lặp vì insertion mới đẩy offset.
```

Ngay cả khi có `ORDER BY` total order, offset pagination vẫn có thể lặp/bỏ sót khi dataset thay đổi giữa queries. Nếu API cần snapshot xuyên pages, cần snapshot/version/as-of semantics hoặc transaction phù hợp. Nếu chỉ cần feed liên tục, keyset pagination thường ổn định hơn với inserts ở đầu danh sách.

### Keyset/seek pagination

Với thứ tự `registered_at DESC, enrollment_id ASC`, cursor của row cuối page chứa cả hai values. Query page tiếp:

```sql
SELECT enrollment_id, registered_at
FROM enrollments
WHERE course_id = :courseId
  AND (
      registered_at < :lastRegisteredAt
      OR (
          registered_at = :lastRegisteredAt
          AND enrollment_id > :lastEnrollmentId
      )
  )
ORDER BY registered_at DESC, enrollment_id ASC
LIMIT :pageSize;
```

Predicate phải khớp chính xác hướng sort của từng key. Nếu có NULL, comparator phải mô phỏng `NULLS FIRST/LAST` rõ ràng; không dùng predicate đơn giản `column < cursor` nếu cột có thể NULL.

### Cursor phải encode toàn bộ sort tuple

Nếu cursor chỉ lưu timestamp mà không lưu ID tie-breaker, rows có timestamp trùng có thể bị bỏ sót hoặc lặp ở ranh giới pages. Cursor nên chứa version/filter context nếu cần, được ký/mã hóa theo API policy và không tin dữ liệu client gửi.

### Stable ordering không đồng nghĩa snapshot

Keyset pagination tránh dịch chuyển offset do insert ở đầu, nhưng không tự cung cấp một snapshot bất biến khi rows được update/delete hoặc sort key thay đổi. Nếu yêu cầu “đọc đúng trạng thái tại thời điểm T”, cần snapshot isolation/export snapshot/versioned data hoặc thiết kế immutable feed.

## 8. ORDER BY trong aggregate và JSON

`GROUP BY` xác định nhóm, không tự sắp xếp các nhóm. Nếu trả về một list các nhóm, thêm outer `ORDER BY`.

```sql
SELECT course_id, count(*) AS enrollment_count
FROM enrollments
GROUP BY course_id
ORDER BY course_id;
```

Trong PostgreSQL, thứ tự phần tử trong aggregate như `array_agg`, `json_agg` hoặc `string_agg` cần được chỉ định bên trong aggregate khi thứ tự có ý nghĩa:

```sql
SELECT course_id,
       json_agg(
           json_build_object(
               'id', enrollment_id,
               'registeredAt', registered_at
           )
           ORDER BY registered_at DESC, enrollment_id ASC
       ) AS recent_enrollments
FROM enrollments
GROUP BY course_id
ORDER BY course_id;
```

Outer `ORDER BY course_id` sắp xếp các groups; `ORDER BY` bên trong `json_agg` sắp xếp phần tử của từng JSON array. Đây là hai contract khác nhau.

**JSON object không nên được kiểm thử dựa vào thứ tự key text.** JSON object về semantics không phải danh sách có thứ tự; JSON array có thứ tự phần tử. Nếu serializer thay thứ tự keys mà payload vẫn tương đương JSON, test nên parse JSON và so sánh cấu trúc thay vì so sánh nguyên chuỗi.

## 9. PostgreSQL Testcontainers: chứng minh query ordering thực

Để test `ORDER BY`, cần database thực và fixture có **tie**. Nếu mỗi timestamp khác nhau, query thiếu tie-breaker vẫn có thể pass tình cờ.

### Fixture có timestamp trùng

```sql
INSERT INTO enrollments (
    enrollment_id, course_id, user_id, registered_at
) VALUES
('00000000-0000-4000-8000-000000000003',
 '22222222-2222-4222-8222-222222222222',
 '11111111-1111-4111-8111-111111111111',
 '2027-03-01T10:00:00Z'),
('00000000-0000-4000-8000-000000000001',
 '22222222-2222-4222-8222-222222222222',
 '33333333-3333-4333-8333-333333333333',
 '2027-03-01T10:00:00Z'),
('00000000-0000-4000-8000-000000000002',
 '22222222-2222-4222-8222-222222222222',
 '44444444-4444-4444-8444-444444444444',
 '2027-03-01T09:00:00Z');
```

Insert cố ý theo thứ tự ID 3, 1, 2; expected query order theo `registered_at DESC, enrollment_id ASC` là ID 1, 3, 2. Không dùng identity sequence/insertion order để tạo expected.

### Integration test với JdbcTemplate

```java
@Test
void returnsRowsInExplicitTotalOrder() {
    List<UUID> ids = jdbcTemplate.query(
        """
        SELECT enrollment_id
        FROM enrollments
        WHERE course_id = ?
        ORDER BY registered_at DESC, enrollment_id ASC
        """,
        (rs, rowNum) -> rs.getObject("enrollment_id", UUID.class),
        COURSE_ID
    );

    assertThat(ids).containsExactly(
        UUID.fromString("00000000-0000-4000-8000-000000000001"),
        UUID.fromString("00000000-0000-4000-8000-000000000003"),
        UUID.fromString("00000000-0000-4000-8000-000000000002")
    );
}
```

Test này bảo vệ cả sort order lẫn tie-breaker. Nếu query bỏ `enrollment_id ASC`, fixture có hai timestamp trùng làm test có thể lộ lỗi, nhưng không nên phụ thuộc việc database chắc chắn đảo thứ tự hai rows để chứng minh thiếu tie-breaker; cần review SQL contract và có test query đúng. Không thể ép optimizer phải trả một thứ tự cụ thể khi query không yêu cầu nó.

## 10. Spring Data integration test: kiểm tra contract của repository

Một bài test repository nên chạy với database engine mà production dùng. `@DataJpaTest` có thể tạo slice context; nếu mục tiêu là PostgreSQL-specific sorting, collation, null handling hoặc native query, dùng PostgreSQL Testcontainers thay vì H2.

### Cấu hình PostgreSQL container

```java
import org.junit.jupiter.api.Tag;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Tag("integration")
@DataJpaTest
@Testcontainers
class EnrollmentRepositoryOrderIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Autowired EnrollmentRepository repository;
    @Autowired TestEntityManager entityManager;

    // Test methods ở phần tiếp theo.
}
```

Ví dụ giả định entity/repository đã được ứng dụng định nghĩa. Nếu Spring Boot version hỗ trợ `@ServiceConnection` và dependency tương ứng có mặt, có thể dùng cách đó thay cho dynamic properties; không cấu hình hai cơ chế với URL khác nhau. Cần đảm bảo migration/schema của dự án được khởi tạo đúng. Với class-scoped container và Spring context cache, kiểm tra lifecycle để context không dùng datasource tới container đã dừng.

### Seed fixture cố ý không theo thứ tự cần assert

```java
@Test
void sortsByTimestampThenUniqueId() {
    Enrollment lateHighId = enrollment(
        id("00000000-0000-4000-8000-000000000003"),
        COURSE_ID, instant("2027-03-01T10:00:00Z"));
    Enrollment lateLowId = enrollment(
        id("00000000-0000-4000-8000-000000000001"),
        COURSE_ID, instant("2027-03-01T10:00:00Z"));
    Enrollment early = enrollment(
        id("00000000-0000-4000-8000-000000000002"),
        COURSE_ID, instant("2027-03-01T09:00:00Z"));

    entityManager.persist(lateHighId);
    entityManager.persist(early);
    entityManager.persist(lateLowId);
    entityManager.flush();
    entityManager.clear();

    List<Enrollment> result =
        repository.findRecentByCourseId(COURSE_ID);

    assertThat(result)
        .extracting(Enrollment::getId)
        .containsExactly(
            lateLowId.getId(),
            lateHighId.getId(),
            early.getId()
        );
}
```

`enrollment(...)`, `id(...)` và `instant(...)` là fixture helpers giả định. `flush()` đẩy SQL xuống database; `clear()` xóa first-level persistence context để kết quả đến từ query thật, tránh lấy lại các entity đã được cache trong EntityManager.

### Khi order không thuộc contract

```java
List<UUID> actual = repository.findAllByCourseId(COURSE_ID)
    .stream()
    .map(Enrollment::getId)
    .toList();

assertThat(actual).containsExactlyInAnyOrder(
    expectedId1, expectedId2, expectedId3
);
```

Assertion này vẫn kiểm tra số lần xuất hiện của từng phần tử; nếu duplicate xuất hiện hoặc một phần tử thiếu, test thất bại. Không dùng `containsOnly` nếu cần phát hiện duplicate, vì một số assertion “contains only” chỉ xác minh membership mà không bảo toàn multiplicity.

### Không sort actual để che query thiếu ORDER BY

Nếu API/repository cam kết newest-first, không làm:

```java
actual.sort(Comparator.comparing(Enrollment::getRegisteredAt));
assertThat(actual).containsExactlyElementsOf(expected);
```

Việc sort trong test đã tự sửa kết quả trước khi assert; query production có thể thiếu `ORDER BY` mà test vẫn xanh. Sort expected/actual chỉ hợp lý khi contract **không** có order và mục tiêu là so sánh tập values; khi ấy dùng assertion set/multiset trực tiếp thường dễ hiểu hơn.

## 11. Pagination và Spring Data Pageable

Spring Data `Pageable` có thể mang sort từ client hoặc server. Nếu client gửi sort động, API phải whitelist property và thêm unique tie-breaker để page boundaries ổn định.

### Server-side sort mặc định

```java
Pageable normalize(Pageable requested) {
    Sort sort = requested.getSort();

    if (sort.isUnsorted()) {
        sort = Sort.by(
            Sort.Order.desc("registeredAt"),
            Sort.Order.asc("id")
        );
    } else if (sort.getOrderFor("id") == null) {
        sort = sort.and(Sort.by(Sort.Order.asc("id")));
    }

    return PageRequest.of(
        requested.getPageNumber(),
        Math.min(requested.getPageSize(), 100),
        sort
    );
}
```

Đây là pseudo-implementation gần với Spring Data API; production cần whitelist allowed sort properties, xử lý direction của tie-breaker và không nhận tên field tùy ý từ client. Nếu `id` không phải unique trong scope thì chọn key khác.

### Integration test qua hai pages

Fixture nên có ít nhất:

- Nhiều rows có cùng primary sort value.
- Page size nhỏ hơn số rows.
- IDs được insert theo thứ tự ngược expected order.
- Một test riêng chèn row mới giữa hai requests để thể hiện offset pagination behavior.

Nếu API contract yêu cầu snapshot, test phải dùng cơ chế snapshot/version thật. Nếu contract là live feed, test xác minh cursor không lặp row do insert ở đầu nhưng không đòi kết quả bất biến khi rows bị xóa/update.

### Cursor có sort tuple

Ví dụ cursor JSON nội bộ:

```json
{
  "version": 1,
  "registeredAt": "2027-03-01T10:00:00Z",
  "enrollmentId": "00000000-0000-4000-8000-000000000003"
}
```

Cursor công khai thường cần encode/base64 và integrity protection (chữ ký) để client không sửa filter/sort context. Base64 **không phải encryption**; không đưa secrets hoặc PII vào cursor nếu không có bảo vệ phù hợp.

## 12. Kafka: thứ tự được bảo đảm trong phạm vi partition

Kafka topic có một hoặc nhiều partitions. Mỗi partition là một log có offset tăng theo partition. Consumer đọc record theo offset trong partition; **không có một offset toàn cục duy nhất cho mọi partitions**.

```mermaid
flowchart TD
    P["Producer"] --> T["Topic: enrollment-events"]
    T --> P0["Partition 0<br/>offset 0, 1, 2"]
    T --> P1["Partition 1<br/>offset 0, 1, 2"]
    P0 --> C0["Consumer member A"]
    P1 --> C1["Consumer member B"]
```

Nếu record A vào partition 0 và B vào partition 1, broker không cam kết một thứ tự global A trước B hay B trước A. Consumer group có thể xử lý hai partitions song song.

### Key giữ các events của một aggregate cùng partition

Producer thường gửi business key:

```java
kafkaTemplate.send(
    "enrollment-events",
    enrollmentId.toString(),
    event
);
```

Với partitioner mặc định và key ổn định, các records cùng key thường được route tới cùng partition trong cùng topic partition topology. Nếu tăng partition count, mapping key → partition có thể thay đổi; không giả định mọi key giữ partition index cũ sau khi mở rộng topic.

Nếu cần ordering theo một enrollment, dùng enrollment ID/aggregate ID làm key và giữ consumer xử lý tuần tự theo partition hoặc có sequencing logic phù hợp. Key không tự bảo đảm side effects completion order nếu listener lại dispatch tasks sang executor song song.

### Publish order, offset order, completion order

| Mốc | Ý nghĩa | Điều có thể kiểm tra |
| --- | --- | --- |
| Producer invocation order | Thứ tự app gọi send | Thread/interleaving phía producer |
| Append order | Thứ tự records được append trong partition | Offset tăng |
| Consumer delivery/read order | Thứ tự poll records trong partition | Offset/record metadata |
| Handler start order | Khi listener bắt đầu xử lý | Có thể khác nếu dispatch async |
| Handler completion order | Khi side effect hoàn tất | Có thể đảo khi xử lý song song |

**Không assert completion order A, B, C chỉ vì producer gọi send A, B, C.** Nếu consumer dùng một listener tuần tự cho partition, thứ tự handler invocation có thể theo record order; nếu listener dispatch tasks sang executor, completion order không còn được bảo đảm.

### Retry và DLT có thể làm thay đổi observed order

Một record ở offset thấp thất bại và được retry trong khi các records sau tiếp tục xử lý (tùy error handler/retry mode). Retry topics, non-blocking retries hoặc dead-letter routing có thể cho phép records sau hoàn tất trước record đang retry. Nếu nghiệp vụ yêu cầu strict per-aggregate ordering, phải chọn retry strategy giữ ordering hoặc kiểm tra aggregate version/sequence tại consumer.

## 13. Kafka integration test: assert offset và key, không tự tạo global order

Khi test broker thật bằng Testcontainers, nên ghi nhận metadata của records thay vì chỉ so sánh payload list.

### Probe consumer

```java
record ObservedRecord(
    String key,
    String eventId,
    int partition,
    long offset
) {}

class KafkaRecordProbe {
    private final BlockingQueue<ObservedRecord> received =
        new LinkedBlockingQueue<>();

    @KafkaListener(
        topics = "${test.topic}",
        groupId = "${test.group}"
    )
    void onRecord(ConsumerRecord<String, EnrollmentEvent> record) {
        received.add(new ObservedRecord(
            record.key(),
            record.value().eventId(),
            record.partition(),
            record.offset()
        ));
    }

    ObservedRecord await(Duration timeout)
            throws InterruptedException {
        return received.poll(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }
}
```

Đây là probe test-only. Cần cung cấp topic/group riêng qua `@DynamicPropertySource`, cấu hình deserializer và chờ listener assignment trước publish. Queue probe nên bounded khi test có lượng records lớn.

### Test per-key order

1. Tạo topic có nhiều partitions.
2. Gửi một chuỗi event của cùng aggregate key, có sequence/version 1, 2, 3.
3. Chờ probe nhận đủ ba records.
4. Assert chúng có cùng partition và offset tăng theo sequence.
5. Nếu test listener side effects, giữ xử lý tuần tự cho key/partition và assert aggregate version cuối.

Không assert record của key khác phải đến trước/sau key này. Khi nhiều keys nằm ở nhiều partitions, thứ tự global không thuộc contract.

### Không test ordering bằng list thu thập từ nhiều threads

Nếu probe dùng nhiều listener threads rồi thêm vào một `ConcurrentLinkedQueue`, thứ tự append phản ánh race giữa callback threads, không nhất thiết broker append order. Ghi `(partition, offset)` và so sánh theo partition. Nếu muốn kiểm tra consumer business completion, lưu sequence/version vào DB.

## 14. RabbitMQ: delivery order không đồng nghĩa completion order

RabbitMQ queue thường giao messages theo queue order trong các điều kiện đơn giản, nhưng các tính năng và topology có thể thay đổi observed order:

- Nhiều consumers cùng queue cạnh tranh deliveries.
- Prefetch cho phép consumer có nhiều messages unacked.
- Một consumer xử lý message lâu hơn consumer khác; completion có thể đảo.
- Requeue/redelivery đưa message trở lại queue theo semantics broker, có thể ảnh hưởng vị trí.
- Priority queues có thể ưu tiên message có priority cao.
- Multiple queues/exchanges không có một thứ tự toàn cục giữa queues.
- Retry queues/TTL/DLX tạo luồng xử lý riêng.

### Một ví dụ

```text
Queue delivery:
  Consumer A receives E1 (slow, 2 seconds)
  Consumer B receives E2 (fast, 100 ms)

Business completion:
  E2 completes first
  E1 completes later
```

Nếu nghiệp vụ yêu cầu sequence theo aggregate, chỉ dựa vào một queue FIFO không đủ khi có nhiều consumers và prefetch lớn. Có thể partition queue theo key, giới hạn một consumer/aggregate hoặc lưu sequence/version và từ chối out-of-order updates.

### RabbitMQ Testcontainers

Một integration test nên:

1. Khởi tạo RabbitMQ container và topology exchange/queue/binding riêng.
2. Publish các messages có event IDs và sequence rõ.
3. Dùng một consumer tuần tự để kiểm tra delivery order trong topology đã chọn.
4. Dùng nhiều consumers/latch để chứng minh completion order có thể đảo khi concurrent.
5. Nếu bật redelivery/requeue, xác minh business idempotency và sequence checks.

Không gọi `RabbitTemplate.receiveAndConvert()` trên cùng queue trong khi `@RabbitListener` production đang consume và kỳ vọng một consumer cụ thể sẽ nhận message; chúng cạnh tranh cùng queue. Dùng probe queue riêng hoặc assert DB state theo event ID.

### Contract nên cụ thể

| Yêu cầu | Thiết kế thường gặp | Test oracle |
| --- | --- | --- |
| FIFO delivery với một consumer | Một queue, một active consumer, policy đơn giản | Delivery IDs theo thứ tự publish |
| Mỗi message chỉ xử lý một lần về mặt business | Idempotent handler/unique event ID | Một committed side effect |
| Ordering theo aggregate | Partition/routing theo key hoặc sequence guard | Aggregate version tăng liên tục |
| Nhiều aggregates chạy song song | Queue/consumer concurrency có partitioning | Mỗi aggregate giữ sequence; không đòi global order |
| Retry không làm hỏng sequence | Retry strategy giữ hoặc kiểm tra version | Event sau không ghi đè version trước |

## 15. Outbox: database commit order và publish order có thể khác

Transactional outbox thường lưu event trong PostgreSQL cùng transaction với aggregate update. Publisher lấy các rows chưa publish rồi gửi broker. Nếu có nhiều publisher workers, việc query theo `created_at` không tự bảo đảm publish order toàn cục.

### Ví dụ hai dispatchers

```text
Outbox:
  E1 created_at=10:00:00.000
  E2 created_at=10:00:00.000

Dispatcher A claims E1, then pauses.
Dispatcher B claims E2, publishes E2.
Dispatcher A resumes, publishes E1.

Observed broker append order: E2, E1
```

Ngay cả `ORDER BY created_at, event_id` cũng chỉ xác định thứ tự rows được chọn **trong query đó**; nó không đảm bảo nhiều dispatchers không publish chéo nhau sau khi claim. `FOR UPDATE SKIP LOCKED` tăng parallelism nhưng cho phép worker khác lấy row kế tiếp khi row trước bị lock.

### Nếu order per aggregate quan trọng

Thêm sequence/version tăng đơn điệu trong aggregate transaction:

```sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    published_at TIMESTAMPTZ,
    UNIQUE (aggregate_id, aggregate_version)
);
```

Publisher/consumer có thể dùng `aggregate_id` làm Kafka key và kiểm tra `aggregate_version` khi áp dụng. Nhưng nếu nhiều dispatchers gửi cùng aggregate, cần đảm bảo event version n+1 không được publish/commit trước version n theo contract (per-aggregate lock/claim, ordered dispatch, hoặc consumer buffering/retry on gap).

### Consumer sequence guard

Một projection có thể lưu `last_applied_version` theo aggregate:

```text
event.version == lastVersion + 1:
  apply and advance version

event.version <= lastVersion:
  duplicate/already applied; ignore idempotently

event.version > lastVersion + 1:
  gap detected; defer/retry/reconcile
```

Đây là policy khái niệm; cần transaction atomic giữa projection update và version advance. Không ack/commit một event bị gap nếu hệ thống không có cách replay/reconcile sau đó.

## 16. Java collections: iteration order là thuộc tính của implementation

Java collection interfaces không đồng nghĩa mọi implementation có cùng order semantics.

| Type | Iteration order | Khi nào chọn |
| --- | --- | --- |
| `ArrayList` | Theo index/insertion vào list | Ordered sequence |
| `LinkedList` | Theo liên kết list | Sequence, nhưng không tự sort |
| `HashSet` | Không có iteration order contract | Membership, uniqueness |
| `LinkedHashSet` | Insertion order | Unique values, giữ thứ tự thêm |
| `TreeSet` | Comparator/natural order | Sorted unique values |
| `HashMap` | Không có iteration order contract | Key/value lookup |
| `LinkedHashMap` | Insertion order hoặc access order | Predictable iteration theo mode |
| `TreeMap` | Sorted theo key comparator | Ordered key map |
| `EnumSet` | Theo natural order enum | Tập enum |
| `ConcurrentHashMap` | Không bảo đảm encounter order | Concurrent lookup/update |

### HashMap không phải insertion-ordered map

```java
Map<String, Integer> scores = new HashMap<>();
scores.put("alice", 90);
scores.put("bob", 85);
scores.put("carol", 92);

List<String> names = new ArrayList<>(scores.keySet());
```

Không assert `names` là `alice, bob, carol`. Nếu API cần thứ tự thêm, dùng `LinkedHashMap`; nếu cần alphabetic, sort theo comparator; nếu order không thuộc contract, assert membership không thứ tự.

### LinkedHashMap và access-order

```java
Map<String, Integer> insertionOrdered =
    new LinkedHashMap<>();

Map<String, Integer> accessOrdered =
    new LinkedHashMap<>(16, 0.75f, true);
```

Constructor cuối của `LinkedHashMap` bật access-order, thường dùng trong LRU cache. Một lần `get(key)` có thể thay đổi iteration order. Test cache không nên giả định LinkedHashMap luôn insertion-order nếu map được cấu hình access-order.

### TreeMap cần comparator total và consistent

Nếu comparator trả 0 cho hai keys khác nhau, TreeMap xem chúng là cùng một sort key và có thể chỉ giữ một mapping. Comparator phải phù hợp semantics equality của key và xác định rõ ties nếu cần giữ tất cả entries.

## 17. Java Streams: encounter order và parallel execution

Một stream có thể có encounter order hoặc không, tùy source và operation.

| Operation/source | Ordering behavior |
| --- | --- |
| `list.stream()` | Có encounter order từ List |
| `set.stream()` với HashSet | Không có thứ tự encounter được bảo đảm |
| `map.entrySet().stream()` với HashMap | Không có iteration order contract |
| `sorted(comparator)` | Tạo stream được sắp theo comparator |
| `forEach()` trên parallel stream | Không bảo đảm action chạy theo encounter order |
| `forEachOrdered()` | Tôn trọng encounter order khi source có order, có thể giảm parallelism |
| `unordered()` | Bỏ ràng buộc encounter order để tối ưu một số operations |
| `Collectors.toSet()` | Không cam kết loại Set/iteration order cụ thể |
| `Collectors.toList()` | Giữ encounter order nếu stream có encounter order |

### Ví dụ side effect không deterministic

```java
List<String> completed = new CopyOnWriteArrayList<>();

items.parallelStream()
    .forEach(item -> completed.add(process(item)));
```

`completed` phản ánh thứ tự tasks hoàn tất/append, không nhất thiết input order. Nếu cần output theo input order, có thể dùng `map` rồi collect vào List trên ordered stream hoặc `forEachOrdered` khi phù hợp. Không dùng shared mutable list/side effects làm oracle nếu chỉ cần giá trị transform.

### Collectors.toSet làm mất order contract

```java
Set<UUID> ids = enrollments.stream()
    .map(Enrollment::getId)
    .collect(Collectors.toSet());
```

Đây là lựa chọn đúng khi chỉ cần unique membership. Nếu cần giữ insertion order, dùng `Collectors.toCollection(LinkedHashSet::new)`; nếu cần sort, dùng `Collectors.toCollection(TreeSet::new)` với comparator rõ.

### Stable sort và ties

Java sorting trên ordered collections thường là stable với comparator: phần tử bằng nhau giữ encounter order ban đầu. Nhưng nếu source là HashSet/HashMap không có encounter order, stable sort không tạo ra một tie order deterministic từ đầu. Thêm tie-breaker vào comparator nếu thứ tự cuối cùng phải xác định.

## 18. API JSON: array order và object key order là hai hợp đồng khác nhau

Giả sử endpoint trả danh sách courses:

```json
{
  "items": [
    {"id": "course-a", "name": "Java"},
    {"id": "course-b", "name": "Testing"}
  ],
  "total": 2
}
```

`items` là JSON array, nên vị trí phần tử có ý nghĩa. Nếu API cam kết sort theo name, client có quyền dựa vào thứ tự đó và integration test phải assert exact sequence. Ngược lại, thứ tự keys trong object như `id` và `name` không nên là contract trừ khi giao thức đặc biệt yêu cầu textual canonicalization/signature.

### So sánh JSON theo cấu trúc

Với Spring MockMvc/JSONPath, có thể kiểm tra:

```java
mockMvc.perform(get("/api/courses"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.items[*].id")
        .value(contains("course-a", "course-b")));
```

Assertion trên phụ thuộc JSONPath matcher và thứ tự values. Nếu thứ tự là contract, dùng matcher exact order (ví dụ Hamcrest `contains` với expected sequence) hoặc deserialize vào `List<CourseDto>` rồi assert `containsExactly`. Nếu order không thuộc contract, deserialize IDs rồi dùng `containsExactlyInAnyOrder`.

Không so sánh raw JSON string chỉ để kiểm tra key order. Nếu payload được ký bằng byte-level canonical JSON, đó là contract khác: phải dùng canonicalization specification rõ ràng và test canonical bytes riêng.

### DTO không nên lộ HashMap làm array

Một lỗi thường gặp là:

```java
List<CourseDto> items = new ArrayList<>(
    courseMap.values()
);
return new CourseListResponse(items);
```

Nếu `courseMap` là HashMap, array order không được bảo đảm. Có thể sort trước khi tạo DTO:

```java
List<CourseDto> items = courseMap.values().stream()
    .sorted(Comparator.comparing(CourseDto::name)
        .thenComparing(CourseDto::id))
    .toList();
```

Tie-breaker `id` khiến names trùng có thứ tự ổn định. Nếu không cần thứ tự, API nên ghi rõ semantics và client không nên dựa vào array order tình cờ.

## 19. Chọn assertion theo đúng semantics của dữ liệu

Một test tốt phân biệt sequence, set, multiset và partial order.

| Cấu trúc cần xác minh | Ví dụ | Assertion phù hợp |
| --- | --- | --- |
| Sequence có thứ tự | API newest-first | `containsExactly(A, B, C)` |
| Tập không thứ tự, không duplicate | Set course IDs | `containsExactlyInAnyOrder(A, B, C)` |
| Multiset, duplicate có ý nghĩa | Số lần event type xuất hiện | So sánh frequency map/counts |
| Quan hệ trước-sau | Version 1 phải trước version 2 | Assert version/offset/causal relation |
| Partial order | Priority 1 trước priority 2; ties tự do | Assert nhóm/priority, không exact tie order |
| Map key/value | Payload object | So sánh entries/JSON structure |
| Per-partition sequence | Kafka records cùng partition | Sort/compare theo partition + offset |
| Per-aggregate version | Event stream của một aggregate | Assert version liên tục và không duplicate |

### Multiset assertion

Nếu duplicates có ý nghĩa, so sánh frequency:

```java
Map<String, Long> actualCounts = actualEvents.stream()
    .collect(Collectors.groupingBy(
        Event::type,
        Collectors.counting()
    ));

assertThat(actualCounts).containsExactlyInAnyOrderEntriesOf(
    Map.of(
        "EnrollmentCreated", 2L,
        "AccessGranted", 1L
    )
);
```

Trong AssertJ, API chính xác cho map entries có thể tùy version; có thể so sánh trực tiếp `Map` expected/actual bằng equality khi thứ tự map không phải contract. Điều quan trọng là giữ count để không che duplicate.

### Đừng normalize quá mức

Nếu test luôn sort actual trước khi assert, nó có thể che bug ordering trong SQL/API. Nếu test luôn convert list sang set, nó có thể che duplicate. Nếu test chỉ đếm tổng, nó có thể che mất một event và thừa một event khác. Normalization phải khớp với semantics mà test muốn bảo vệ.

## 20. Deterministic fixtures: không dùng insertion order làm oracle

Fixture nên được tạo để **phơi bày ties và thứ tự không xác định**, thay vì vô tình tránh chúng.

### Nguyên tắc fixture

- Dùng IDs cụ thể/ổn định khi expected order dựa vào IDs.
- Insert theo thứ tự khác expected để tránh test vô tình dựa vào insertion order.
- Tạo nhiều rows có cùng primary sort value để kiểm tra tie-breaker.
- Có NULL nếu query contract quy định NULLS FIRST/LAST.
- Có strings khác hoa/thường/diacritics nếu collation thuộc contract.
- Tạo nhiều records cho nhiều Kafka partitions/aggregate keys.
- Dùng event IDs riêng cho mỗi test, không dùng global queue có message tồn từ test khác.
- Không phụ thuộc generated identity values được cấp theo một sequence toàn cục giữa tests.

### Seed bằng SQL rõ ràng

Một test repository có thể dùng `@Sql` hoặc JdbcTemplate để insert fixtures với IDs cụ thể. Nếu dùng JPA, gọi `flush()` và `clear()` trước query để tránh persistence context che kết quả. Nếu test transaction được rollback sau mỗi method, nhớ rằng HTTP server/worker thread khác có thể không thấy uncommitted fixture; cần commit fixture hoặc dùng test setup độc lập.

### Tách fixture creation khỏi assertion

Đừng tạo expected list bằng chính query đang kiểm thử rồi assert lại chính nó. Expected phải đến từ contract độc lập (business rule, fixed fixture IDs, known comparator), nếu không test chỉ chứng minh code nhất quán với chính nó.

## 21. Test thứ tự trong concurrent systems mà không dựa vào timing ngẫu nhiên

Khi có nhiều threads, việc thu thập một list theo thời gian callback hoàn tất không chứng minh ordering của source. Hãy ghi nhận metadata của từng event và đồng bộ đúng điểm cần kiểm tra.

### Ví dụ: kiểm tra cùng aggregate có sequence liên tục

```java
record AppliedEvent(UUID aggregateId, long version, long offset) {}

List<AppliedEvent> applied =
    projectionRepository.findAppliedEvents(aggregateId);

assertThat(applied)
    .extracting(AppliedEvent::version)
    .containsExactly(1L, 2L, 3L);
```

Query `findAppliedEvents` cũng phải có `ORDER BY version ASC`. Không dựa vào thứ tự rows vật lý của bảng audit. Nếu test chỉ cần kiểm tra tất cả versions tồn tại, không có requirement order của repository, so sánh set/multiset phù hợp hơn.

### Latch ở ranh giới start/completion

Để chứng minh completion có thể đảo:

1. Consumer A nhận event E1 và block trước khi commit.
2. Consumer B xử lý event E2 rồi commit.
3. Test chờ DB thấy E2.
4. Thả A và chờ E1 commit.
5. Assert completion order khác delivery order, nếu implementation thực sự chạy concurrent.

Đây là test cho **một cấu hình concurrent cụ thể**, không phải bằng chứng broker đảm bảo E2 luôn hoàn tất trước E1. Đừng assert timing như “E2 phải nhanh hơn 100 ms”; assert latch/state transitions.

### Causal ordering

Nếu E2 chỉ hợp lệ sau E1, consumer cần kiểm tra aggregate version/parent event hoặc dependency. Đừng dùng timestamp đến millisecond để suy causal order. Hai clocks có thể lệch; event creation time không phải distributed sequence number.

## 22. Stable ordering trong database dưới concurrent writes

`ORDER BY created_at DESC, id ASC` cho thứ tự xác định tại **mỗi query snapshot**, nhưng không tự làm nhiều pages hoặc nhiều transactions nhìn cùng một snapshot.

### Read Committed và các lần đọc khác nhau

PostgreSQL mặc định thường dùng READ COMMITTED. Mỗi statement nhìn một snapshot tại thời điểm statement bắt đầu; hai queries trong cùng transaction có thể thấy dữ liệu commit giữa chúng. Nếu test lấy page 1 rồi page 2 bằng hai statements, một insert/delete ở giữa có thể thay đổi page boundary.

### Snapshot cần có contract rõ

Nếu API export phải trả toàn bộ records tại một thời điểm:

- Có thể dùng transaction isolation phù hợp để giữ snapshot trong transaction dài (đánh đổi connection/transaction duration).
- Có thể materialize export snapshot/IDs trước khi phân trang.
- Có thể dùng version/as-of timestamp nếu dữ liệu được version hóa.

Không mở transaction snapshot kéo dài qua HTTP requests tùy tiện; nó giữ connection và có thể ảnh hưởng vacuum/retention. Với API pagination thông thường, keyset cursor và live-feed semantics có thể hợp lý hơn.

### Test concurrent insert

1. Seed A, B, C, D với timestamps và IDs rõ.
2. Đọc page 1 (A, B).
3. Commit X có sort key đứng trước A.
4. Đọc page 2.
5. Với offset pagination, xác minh behavior đã được contract chấp nhận (có thể lặp/skip).
6. Với keyset pagination, xác minh B không lặp row do insert ở đầu nhưng cursor và sort tuple đúng.

Test không nên kỳ vọng offset pagination tự tránh duplicate khi dataset thay đổi. Nếu product không chấp nhận lặp/skip, đổi API/implementation sang snapshot/cursor semantics thay vì làm test lỏng đi.

## 23. Collection order và concurrency: thread-safe không có nghĩa ordered

Một collection concurrent có thể bảo vệ cấu trúc trước data races nhưng không cung cấp thứ tự business.

| Collection | Thread-safety/concurrency | Ordering |
| --- | --- | --- |
| `ConcurrentHashMap` | Concurrent access theo API | Không bảo đảm iteration order |
| `ConcurrentSkipListMap` | Concurrent sorted map | Theo comparator |
| `CopyOnWriteArrayList` | Read-friendly snapshots | Theo insertion order |
| `ConcurrentLinkedQueue` | Concurrent FIFO queue semantics | Queue order theo linearized operations; completion của consumers vẫn khác |
| `LinkedBlockingQueue` | Blocking FIFO queue | Queue order, nhưng multiple consumers completion có thể đảo |
| `PriorityBlockingQueue` | Thread-safe priority queue | Head theo comparator, không FIFO cho ties nếu comparator không tie-break |

### ConcurrentLinkedQueue không biến nhiều producers thành business sequence

Nếu hai threads cùng gọi `offer(A)` và `offer(B)`, thứ tự queue phản ánh thứ tự thao tác được linearize; không nhất thiết tương ứng timestamp của request hoặc thứ tự client gửi qua network. Nếu nghiệp vụ cần thứ tự theo server acceptance, hãy cấp sequence trong một critical section/DB transaction/atomic sequence và lưu nó làm metadata.

### Priority queue cần tie-breaker

Nếu comparator chỉ so sánh priority, hai jobs cùng priority có thể xuất hiện theo thứ tự không được bảo đảm. Nếu FIFO trong cùng priority là yêu cầu, comparator nên sort `(priority DESC, enqueuedSequence ASC)` hoặc dùng queue structure có semantics tương ứng.

## 24. Ordering trong API collections và MapStruct/service transformations

Một service thường biến kết quả repository thành DTO/map:

```java
Map<UUID, CourseSummary> byId = courses.stream()
    .collect(Collectors.toMap(
        CourseSummary::id,
        Function.identity()
    ));

return new CourseResponse(
    new ArrayList<>(byId.values())
);
```

`Collectors.toMap` không mặc định cam kết một implementation Map có iteration order phù hợp API. Nếu response array cần order:

```java
Map<UUID, CourseSummary> byId = courses.stream()
    .collect(Collectors.toMap(
        CourseSummary::id,
        Function.identity(),
        (left, right) -> left,
        LinkedHashMap::new
    ));

return byId.values().stream()
    .sorted(Comparator.comparing(CourseSummary::name)
        .thenComparing(CourseSummary::id))
    .toList();
```

Ở đây comparator cuối mới là contract sort. LinkedHashMap chỉ giữ insertion order từ stream đầu vào; nếu đầu vào là HashSet/HashMap thì nó giữ một thứ tự vốn không được bảo đảm. **Chọn collection ordered không tự sửa source unordered.**

### MapStruct

MapStruct mapping từ `List` thường giữ list traversal order; mapping từ `Set` sang `List` không tự tạo thứ tự nghiệp vụ. Nếu DTO có List và source là Set, sort trước hoặc custom mapping method có comparator. Test mapping nên dùng source collection có implementation không bảo đảm order để bắt giả định vô tình.

### API contract nên ghi rõ

- `items` sort theo field nào và ASC/DESC?
- Ties có tie-breaker nào?
- Nulls đứng đầu/cuối?
- Pagination là offset, keyset hay snapshot?
- Client có được gửi sort field không?
- Nếu order không thuộc contract, client có phải tự sort không?

Không để frontend phải phụ thuộc thứ tự mà backend chưa cam kết.

## 25. Timestamp trong fixture: thời gian giống nhau là một test case cần thiết

Nhiều test dùng `Instant.now()` cho mọi fixture. Điều đó tạo timestamps khác nhau và vô tình tránh tie; test sort chỉ theo timestamp vẫn xanh. Khi cần kiểm tra tie-breaker, **cố ý dùng cùng một Instant**.

### Clock cố định cho business code

Nếu service tự gọi system clock:

```java
Instant createdAt = Instant.now();
```

thì test khó tạo thời điểm lặp lại một cách có chủ đích. Có thể inject `Clock`:

```java
@Configuration
class TimeConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}

@Service
class EnrollmentFactory {
    private final Clock clock;

    EnrollmentFactory(Clock clock) {
        this.clock = clock;
    }

    Enrollment create(...) {
        return new Enrollment(..., Instant.now(clock));
    }
}
```

Trong test, override clock thành fixed:

```java
@TestConfiguration
class FixedClockConfiguration {
    @Bean
    @Primary
    Clock fixedClock() {
        return Clock.fixed(
            Instant.parse("2027-03-01T10:00:00Z"),
            ZoneOffset.UTC
        );
    }
}
```

Đoạn code rút gọn; constructor/entity fields phải phù hợp ứng dụng. Khi nhiều records được tạo cùng một fixed instant, test sẽ chứng minh comparator có tie-breaker thực sự.

### Không dùng timestamp làm sequence

Clock wall-time có thể:

- Trùng nhau vì độ phân giải timestamp.
- Lùi khi NTP chỉnh đồng hồ.
- Lệch giữa application instances.
- Được truncate khi lưu DB/serialize.

Nếu nghiệp vụ cần sequence tuyệt đối theo aggregate, dùng aggregate version, database sequence, monotonic sequence service hoặc ordering key được cấp trong transaction. Timestamp vẫn hữu ích cho thời gian xảy ra, nhưng không thay thế causal sequence.

### Time zone

Chuẩn hóa instant về UTC cho storage/transport khi phù hợp. Nếu query sort trên `timestamptz`, PostgreSQL lưu instant; cách hiển thị phụ thuộc session timezone. Test so sánh `Instant`/UTC semantics, không so sánh chuỗi local time chưa chỉ rõ offset. Time zone có thể ảnh hưởng grouping theo ngày hoặc business date, nhưng không tự thay đổi thứ tự instant.

## 26. Kafka Testcontainers: kiểm tra ordering theo partition thật

Một test broker thật cần pin topic topology và group ID riêng để không nhận offsets/message từ test khác.

### Cấu hình container

```java
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class KafkaPartitionOrderIT {
    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0")
        );

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }
}
```

Đây là ví dụ cho API Testcontainers Kafka thế hệ mới; một số dự án dùng package/image/API khác tùy phiên bản. Pin một cặp version tương thích trong dependency management của dự án, không copy version minh họa như mặc định production. Tạo topic có partition count xác định bằng `NewTopic`/`AdminClient`; không dựa vào auto-create defaults.

### Test theo một key

```java
@Test
void sameAggregateRecordsStayInOnePartition() throws Exception {
    String aggregateId = UUID.randomUUID().toString();

    kafkaTemplate.send(TOPIC, aggregateId, event(1)).get();
    kafkaTemplate.send(TOPIC, aggregateId, event(2)).get();
    kafkaTemplate.send(TOPIC, aggregateId, event(3)).get();

    List<ObservedRecord> records =
        probe.awaitEvents(aggregateId, 3, Duration.ofSeconds(10));

    assertThat(records).hasSize(3);
    assertThat(records)
        .extracting(ObservedRecord::partition)
        .containsOnly(records.get(0).partition());
    assertThat(records)
        .extracting(ObservedRecord::offset)
        .isSorted();
    assertThat(records)
        .extracting(ObservedRecord::eventId)
        .containsExactly("event-1", "event-2", "event-3");
}
```

Đây là pseudo-test cần có `probe` lưu event IDs và metadata; listener probe nên giữ record order theo partition, hoặc sort records theo offset **chỉ trong phần oracle kiểm tra broker log order**. Nếu probe thu thập từ nhiều callback threads, không assert list append order trước khi nhóm/sort theo `(partition, offset)`. Cũng cần kiểm tra key/partition count đúng và consumer assignment đã sẵn sàng trước publish.

### Test nhiều keys không có global order

Publish các keys A và B, xác minh từng key có records cùng partition/offset order. Không assert chuỗi interleaving A1, B1, A2, B2 vì Kafka không cam kết interleaving global giữa partitions.

### Partition count là một phần của topology

Khi tăng partition count, default hash partitioner có thể map một key sang partition mới. Nếu cần giữ ordering lâu dài, cân nhắc partitioning strategy/versioning phù hợp; không giả định mở rộng topic không thay đổi key placement.

## 27. RabbitMQ Testcontainers: phân biệt delivery và completion

```java
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class RabbitMessageOrderIT {
    @Container
    static final RabbitMQContainer rabbit =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:3.13-management-alpine")
        );

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username",
            rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password",
            rabbit::getAdminPassword);
    }
}
```

Đây là test fixture dùng broker thật. Pin image theo policy dự án; management image hữu ích cho diagnostics nhưng không bắt buộc nếu test chỉ dùng AMQP. Tạo queue/exchange/binding riêng theo class/test, không dùng queue production/shared.

### Test một consumer tuần tự

Với một listener consumer và một queue không có priority/requeue side effects, publish E1, E2, E3 rồi ghi nhận delivery order; assert theo contract topology đã pin. Để chứng minh **business completion** tuần tự, consumer phải xử lý đồng bộ/tuần tự và commit từng effect trước khi nhận/hoàn tất message tiếp theo theo cấu hình.

### Test nhiều consumers

Giữ consumer A xử lý E1 bằng latch; consumer B xử lý E2. Quan sát delivery/ack/completion riêng. E2 có thể hoàn tất trước E1. Khi test, không assert mọi lần chạy phải có đúng thứ tự đảo; thiết kế đồng bộ để **tạo ra** thứ tự hoàn tất đó trong một scenario cụ thể.

### Requeue và redelivery

Nếu E1 bị nack/requeue trong khi E2 đã được giao cho consumer khác, observed completion order có thể đổi. Assert `redelivered`/delivery metadata nếu API test exposes it, nhưng business oracle vẫn phải là idempotent state/sequence version.

## 28. API/repository contract: một ví dụ end-to-end

Giả sử API trả courses mới nhất:

```text
GET /api/courses?sort=createdAt,desc&page=0&size=20

Contract:
  createdAt DESC
  courseId ASC as unique tie-breaker
  null createdAt last
  page cursor contains createdAt + courseId
```

Một integration test end-to-end nên:

1. Seed PostgreSQL với courses có createdAt trùng và IDs cố ý đảo.
2. Gọi HTTP thật qua `RANDOM_PORT` nếu cần kiểm tra server/controller/repository integration; `MockMvc` phù hợp nếu không cần TCP/server thread boundary.
3. Parse JSON response thành object/list.
4. Assert `items` theo đúng sort tuple, không so raw JSON string.
5. Kiểm tra cursor page 2 chứa đủ cả hai sort keys.
6. Thêm một course mới có sort key đứng trước page 1 rồi kiểm tra keyset pagination không lặp cursor row.
7. Nếu contract là snapshot, kiểm tra version/snapshot token thay vì giả định keyset tự snapshot.

### Test order không thuộc contract

Nếu API chỉ trả “một tập courses phù hợp filter”, không nêu sort, test có thể assert IDs bằng `containsExactlyInAnyOrder` và không yêu cầu exact order. Tuy nhiên, documentation/API schema nên tránh ngụ ý sort nếu server không bảo đảm.

### Đừng để sort injection

Client sort parameter không nên được ghép trực tiếp vào raw SQL. Map property/direction từ whitelist, validate unknown fields và luôn thêm tie-breaker server-controlled. Integration test gửi sort field không hợp lệ để xác minh lỗi 400/validation theo contract.

## 29. Query plan không phải ordering contract

Có thể xem `EXPLAIN` để chẩn đoán performance:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT enrollment_id, registered_at
FROM enrollments
WHERE course_id = :courseId
ORDER BY registered_at DESC, enrollment_id ASC;
```

Index có thể hỗ trợ query sort, nhưng optimizer vẫn được quyền chọn plan khác. **Không assert chính xác chuỗi EXPLAIN plan** trong integration contract test thông thường; plan có thể thay đổi theo PostgreSQL version, statistics, fixture size và configuration.

### Index phù hợp sort

Một index minh họa:

```sql
CREATE INDEX idx_enrollment_course_recent
ON enrollments (
    course_id,
    registered_at DESC,
    enrollment_id ASC
);
```

Index có thể giảm chi phí sort/filter, nhưng không thay thế `ORDER BY`. Query thiếu `ORDER BY` vẫn không có thứ tự được bảo đảm dù hiện tại index scan trả rows theo index order.

### Tách performance test khỏi correctness test

- Correctness test: kết quả đúng sort contract trên database thật.
- Performance test: latency/rows scanned/buffers dưới dữ liệu và hardware được kiểm soát.
- Plan regression test: chỉ khi có lý do vận hành cụ thể, với baseline/allowlist phù hợp.

Không làm correctness test phụ thuộc việc planner phải chọn một index scan cụ thể.

## 30. Deterministic test strategy: assert điều gì, ở tầng nào?

Một bài test nên đặt assertion ở tầng có quyền sở hữu invariant:

| Invariant | Tầng kiểm tra tốt | Lý do |
| --- | --- | --- |
| SQL rows newest-first | Repository/PostgreSQL integration | Query sở hữu sort |
| API array giữ sort contract | HTTP integration | Kiểm tra serialization và endpoint |
| Kafka per-key records cùng partition | Producer + Kafka broker | Key/partition routing là broker contract |
| Consumer không áp dụng version đảo | Consumer + DB | Business projection sở hữu sequence |
| HashSet không hứa iteration order | Unit/component collection test | Thuộc Java implementation contract |
| Rabbit redelivery không duplicate effect | Broker + consumer + DB | Cần kiểm tra protocol và idempotency |
| Offset pagination có snapshot | API + DB transaction/version | Cần chứng minh snapshot semantics xuyên requests |

Không nhất thiết một test end-to-end phải kiểm tra mọi thứ. Có thể có repository integration test kiểm tra exact SQL order, API integration test kiểm tra response array, Kafka integration test kiểm tra offset/key, và consumer integration test kiểm tra aggregate version. Các test nhỏ hơn giúp xác định lỗi ở đúng boundary.

### Một test không nên có nhiều oracle mơ hồ

Ví dụ test gọi API, publish Kafka, chạy consumer, query DB và assert cả log order lẫn HTTP latency trong cùng method có thể khó chẩn đoán. Chia test theo invariant, rồi giữ một số end-to-end smoke tests cho đường đi quan trọng.

### Assertion không thứ tự vẫn cần phát hiện duplicate

Khi order không thuộc contract:

```java
assertThat(actualIds)
    .containsExactlyInAnyOrderElementsOf(expectedIds);
```

Đây là kiểu assertion giữ multiplicity. Nếu dùng `Set.copyOf(actualIds)` trước assert, duplicates sẽ biến mất và bug bị che. Nếu contract là unique membership, assert thêm unique count/DB constraint.

## 31. Deterministic fixture và transaction boundaries trong Spring TestContext

Thứ tự fixture có thể bị ảnh hưởng bởi test execution order, generated IDs, transaction rollback và shared database state.

### Không phụ thuộc thứ tự test methods

JUnit không cam kết thứ tự methods nếu không cấu hình rõ; ngay cả khi pin order, test vẫn nên độc lập. Không viết:

```text
testA inserts rows
testB expects rows inserted by testA
testC sorts data created by testB
```

Mỗi test phải tạo fixture của mình bằng IDs riêng hoặc setup có ownership. Test order annotation không thay thế isolation.

### Transaction rollback có thể làm fixture không visible

```java
@Test
@Transactional
void createsFixtureAndCallsAsyncWorker() {
    repository.save(enrollment);
    asyncService.process(enrollment.getId());
}
```

Worker async chạy trên thread khác thường không tham gia transaction test. Nó có thể không nhìn thấy enrollment chưa commit. Nếu worker query empty rồi test chỉ assert không exception, test tạo pass giả. Hãy commit fixture trước khi dispatch hoặc gọi service qua transaction riêng đã commit.

### JPA persistence context

Sau khi persist nhiều entities, `EntityManager` có thể trả cùng objects từ first-level cache mà không query database. Khi kiểm tra sort query, dùng `flush()` rồi `clear()`; nếu kiểm tra committed state qua thread khác, query qua connection/transaction độc lập.

### Testcontainers lifecycle

Class-scoped PostgreSQL/Kafka/RabbitMQ containers có thể dừng khi class kết thúc trong khi Spring TestContext cache giữ context. Nếu class sau dùng lại context đó, datasource/listener có thể trỏ vào endpoint đã dừng. Đồng bộ container lifetime với context cache; dùng context riêng hoặc container suite-scoped khi cần.

## 32. Stable sorting trong Java: comparator phải xử lý ties và nulls

Một comparator chỉ so sánh tên:

```java
Comparator<CourseSummary> byName =
    Comparator.comparing(CourseSummary::name);
```

Nếu hai courses cùng name, comparator trả 0. Nếu muốn total order:

```java
Comparator<CourseSummary> stableOrder =
    Comparator.comparing(
        CourseSummary::name,
        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
    ).thenComparing(CourseSummary::id);

List<CourseSummary> sorted = courses.stream()
    .sorted(stableOrder)
    .toList();
```

Đoạn này đặt null names cuối, so sánh tên không phân biệt hoa thường và dùng ID tie-breaker. Nếu `id` có thể null, phải quy định null policy cho tie-breaker nữa. `CASE_INSENSITIVE_ORDER` không phải locale-aware Unicode collation đầy đủ; nếu product cần locale-specific sort, dùng `Collator` với locale được xác định và test version/runtime phù hợp.

### Stable sort không cứu comparator sai

Comparator phải thỏa contract transitivity, antisymmetry/sign consistency và consistency khi dùng trong sort. Comparator không nhất quán có thể gây `IllegalArgumentException: Comparison method violates its general contract!` hoặc thứ tự không dự đoán. Không viết comparator phụ thuộc thời gian hiện tại, random hoặc mutable state thay đổi giữa comparisons.

### Nulls và Optional

Đừng dùng `Optional.get()` bên trong comparator nếu field có thể vắng mặt. Dùng `Comparator.nullsFirst/nullsLast` hoặc map sang sort key explicit. Test phải có rows null để xác minh policy.

## 33. Ordering và API evolution: thay đổi thứ tự cũng có thể là breaking change

Một API ban đầu không công bố sort có thể tình cờ trả theo ID. Frontend bắt đầu dựa vào đó; khi backend thêm index, UI đổi thứ tự. Đây là coupling không được tài liệu hóa.

Nếu cần công bố thứ tự:

- Nêu rõ field sort, direction và tie-breaker trong API contract.
- Nêu rõ null ordering và collation nếu client nhìn thấy chúng.
- Định nghĩa cursor/pagination semantics.
- Version/announce khi thay đổi sort behavior có ảnh hưởng client.

Nếu không muốn cam kết:

- Nói rõ thứ tự items không được bảo đảm.
- Client tự sort nếu cần presentation order.
- Test backend dùng assertion không thứ tự.

### Event schema cũng cần semantics ordering

Schema có thể chứa `aggregateId`, `aggregateVersion`, `occurredAt` và `eventId`. `occurredAt` phục vụ thời gian; `aggregateVersion` biểu diễn thứ tự business trong aggregate; `eventId` phục vụ idempotency. Đừng yêu cầu consumer suy version từ timestamp hoặc broker arrival time nếu contract cần causal order.

## 34. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Test query thỉnh thoảng đổi thứ tự | Thiếu `ORDER BY` hoặc tie-breaker | Đọc SQL thực, fixture có ties |
| Test pass trên H2 nhưng fail PostgreSQL | Dialect/collation/null ordering khác | Chạy Testcontainers engine production |
| Hai pages lặp một row | Offset pagination và concurrent insert | Kiểm tra sort tuple/cursor |
| Một row biến mất giữa pages | Cursor thiếu tie-breaker hoặc sort key thay đổi | Decode cursor và query predicate |
| JSON snapshot đổi dù data không đổi | Object key order/serializer thay đổi | Parse JSON, so sánh cấu trúc |
| API array đổi thứ tự | Source là HashMap/HashSet hoặc query không sort | Trace repository → DTO |
| Kafka records cùng aggregate đổi partition | Key/partitioner/topic topology đổi | Key, partition count, metadata |
| Kafka log order đúng nhưng DB completion đảo | Listener dispatch async hoặc retry | Compare partition/offset với DB commit |
| Rabbit queue giao message đúng nhưng completion đảo | Nhiều consumers/prefetch | Delivery tag, consumer ID, commit times |
| Outbox events publish đảo | Nhiều dispatchers/`SKIP LOCKED` | Claim time, aggregate version |
| Test broker nhận event cũ | Shared group ID/offset/topic | Dùng namespace riêng |
| HashMap serialization đổi giữa JDK runs | Iteration order không contract | Chọn collection/comparator đúng |
| `TreeMap` mất key | Comparator trả 0 cho keys khác nhau | Kiểm tra comparator |
| Parallel stream output đổi thứ tự | `forEach` side effects | Dùng ordered collect/forEachOrdered nếu cần |
| Test concurrency flaky | Assert callback arrival order thay vì metadata | Latch và offset/version |
| Expected fixture cũng thay đổi theo actual | Expected lấy từ chính query | Dùng fixture IDs/rule độc lập |

### Quy trình triage

1. Xác định assertion đang đòi exact order hay chỉ membership.
2. Tìm nguồn dữ liệu cuối cùng và contract order của nó.
3. Với SQL, kiểm tra `ORDER BY` và unique tie-breaker.
4. Với pagination, kiểm tra toàn bộ cursor sort tuple và concurrent changes.
5. Với broker, ghi partition/offset/key hoặc delivery metadata.
6. Với Java collection, xác định implementation và encounter-order contract.
7. Kiểm tra test fixture có ties, duplicate và insertion order ngược expected không.
8. Loại bỏ sleeps và collection snapshots không đồng bộ.
9. Đọc logs/correlation IDs và so sánh broker/database metadata.

Không “fix flaky test” bằng cách sort actual ở cuối nếu order là contract; không ép exact order nếu contract không hứa điều đó.

## 35. Bài thực hành: danh sách ghi danh và luồng EnrollmentUpdated

### Bối cảnh

Một service cung cấp:

- API `GET /api/courses/{courseId}/enrollments` trả danh sách newest-first.
- Repository đọc PostgreSQL với `registered_at`.
- API pagination bằng cursor.
- Service phát `EnrollmentUpdated` lên Kafka.
- Consumer cập nhật projection.
- Projection trả collection các enrollment statuses.

Hợp đồng được chọn:

1. Repository sort `registered_at DESC, enrollment_id ASC`.
2. NULL `registered_at` đứng cuối.
3. Cursor mang cả timestamp và enrollment ID.
4. Kafka key là `enrollmentId`; ordering chỉ cần giữ trong một enrollment.
5. Consumer kiểm tra `aggregateVersion`; version gap không được ghi đè state mới.
6. API JSON array theo sort order; JSON object key order không thuộc contract.
7. Projection status set không có order nếu API không công bố sort.

### Các bài test

1. **SQL sort:** seed rows theo thứ tự insert ngược, có timestamps trùng, assert exact IDs.
2. **NULL handling:** seed một row NULL timestamp, assert nằm cuối.
3. **Pagination:** page 1 kết thúc ở một timestamp trùng; cursor giữ cả timestamp + ID; page 2 không lặp row.
4. **Concurrent insert:** thêm row mới đứng trước page 1; keyset cursor tiếp tục đúng contract.
5. **Kafka partition:** gửi ba events cùng enrollment key; assert cùng partition và offset tăng.
6. **Multiple keys:** gửi events cho hai enrollment; không assert global interleaving.
7. **Concurrent consumer:** giữ E1, cho E2 hoàn tất; assert aggregate version guard không cho state sai.
8. **Outbox dispatch:** hai publishers cạnh tranh; assert per-aggregate sequence không bị đảo nếu contract yêu cầu.
9. **Java collection:** map result thành DTO array; assert order theo comparator hoặc membership theo contract.
10. **JSON:** parse payload và assert array order; không so raw object key order.
11. **Duplicate:** replay cùng event ID; projection chỉ áp dụng một lần.
12. **Test isolation:** mỗi test có topic/group/aggregate IDs riêng; không nhận records cũ.

### Given–When–Then

| Test | Given | When | Then |
| --- | --- | --- | --- |
| `ordersRowsByTimestampAndId` | Hai rows cùng timestamp, IDs cụ thể | Repository query | IDs theo DESC timestamp, ASC ID |
| `placesNullTimestampLast` | Một row NULL timestamp | API list | NULL row ở cuối |
| `doesNotRepeatAcrossKeysetPages` | Cursor có timestamp + ID | Request page tiếp | Không lặp row ở boundary |
| `preservesSameKeyPartitionOrder` | Ba events cùng aggregate key | Publish Kafka | Cùng partition, offset tăng |
| `doesNotAssumeGlobalKafkaOrder` | Events ở nhiều keys | Consume | Assert per-partition/per-key only |
| `guardsAggregateVersionGap` | Version 3 đến trước version 2 | Consumer apply | Defer/retry, không ghi state version 3 sai contract |
| `comparesUnorderedStatusesAsSet` | Statuses không có order contract | API response | Membership/multiplicity đúng |
| `serializesOrderedCourseArray` | DTO list đã sort | HTTP response | JSON array đúng thứ tự |

### Mutation testing thủ công

Thử thay đổi từng điểm:

- Xóa `ORDER BY` khỏi repository.
- Xóa tie-breaker `enrollment_id`.
- Đổi `NULLS LAST` thành default.
- Cursor chỉ giữ timestamp.
- Thay Kafka key bằng random request ID.
- Dispatch listener records vào executor song song mà bỏ version guard.
- Dùng HashMap để tạo response array.
- Dùng `Collectors.toSet()` rồi biến thành List.
- Sort actual trong test trước khi assert exact order.
- Dùng raw JSON string equality để kiểm tra object key order.

Suite tốt phải đỏ ở đúng invariant bị phá. Khôi phục implementation sau thí nghiệm.

## 36. Câu hỏi tự đánh giá

1. Vì sao SQL query không có `ORDER BY` không bảo đảm insertion order?
2. Vì sao `ORDER BY registered_at DESC` vẫn chưa deterministic nếu timestamp trùng?
3. Tie-breaker cần có đặc tính gì?
4. `NULLS FIRST/LAST` có ý nghĩa gì trong PostgreSQL?
5. Collation có thể làm thay đổi thứ tự chuỗi như thế nào?
6. Vì sao sort tuple phải được lưu đầy đủ trong keyset cursor?
7. Keyset pagination khác offset pagination khi có concurrent inserts ra sao?
8. `GROUP BY` có tự sắp xếp groups không?
9. Vì sao `json_agg` cần order bên trong aggregate khi array order quan trọng?
10. JSON object key order khác JSON array element order như thế nào?
11. Kafka ordering được bảo đảm trong phạm vi nào?
12. Vì sao cùng key thường giúp records vào cùng partition?
13. Tăng partition count có thể ảnh hưởng key mapping thế nào?
14. Publish order khác consumer completion order ở điểm nào?
15. Retry topic/DLT có thể làm thay đổi observed order ra sao?
16. RabbitMQ prefetch và nhiều consumers ảnh hưởng completion order thế nào?
17. `FOR UPDATE SKIP LOCKED` có bảo đảm global publish order cho nhiều outbox dispatchers không?
18. Vì sao aggregate version đáng tin hơn timestamp để kiểm tra causal order?
19. HashMap, LinkedHashMap và TreeMap khác iteration order ra sao?
20. Thread-safe collection có mặc nhiên ordered không?
21. Parallel stream `forEach` khác `forEachOrdered` thế nào?
22. Stable sort có tạo tie order deterministic từ HashSet không?
23. Vì sao sort actual trong test có thể che lỗi repository?
24. Khi order không thuộc contract, assertion nào vẫn phát hiện duplicate?
25. Vì sao `flush()`/`clear()` hữu ích trong JPA repository order test?
26. Test-managed transaction có thể làm worker thread không thấy fixture ra sao?
27. Vì sao không nên so sánh raw JSON text nếu object key order không thuộc contract?
28. Khi nào cần PostgreSQL Testcontainers thay vì H2?
29. Một test Kafka probe nên lưu partition/offset để tránh kết luận sai nào?
30. Làm thế nào kiểm tra deterministic order khi hai events có cùng timestamp?

## 37. Checklist review integration test về thứ tự và tính xác định

- [ ] Mỗi assertion order đều truy ra được contract sở hữu thứ tự đó.
- [ ] Query SQL cần order có `ORDER BY` tường minh.
- [ ] Sort tuple có tie-breaker ổn định/duy nhất trong scope.
- [ ] NULL ordering và collation được xác định nếu ảnh hưởng API.
- [ ] Timestamp không bị dùng làm causal sequence khi clock/precision không đủ.
- [ ] Fixture có ties và insertion order cố ý khác expected order.
- [ ] Repository integration test chạy trên database engine production khi semantics đặc thù.
- [ ] JPA test dùng flush/clear khi cần đọc SQL result thực.
- [ ] Pagination cursor mang đủ mọi sort keys.
- [ ] Test concurrent inserts phản ánh đúng offset/keyset/snapshot contract.
- [ ] Aggregate/JSON arrays có ordering được định nghĩa.
- [ ] JSON object comparisons không dựa vào key text order nếu không thuộc contract.
- [ ] Kafka tests ghi key, partition, offset và group ID.
- [ ] Không assert global order giữa Kafka partitions.
- [ ] Listener async/concurrent được phân biệt delivery/start/completion order.
- [ ] Retry/DLT behavior và aggregate version được kiểm tra khi order quan trọng.
- [ ] RabbitMQ tests phân biệt queue delivery, unacked/redelivery và business completion.
- [ ] Outbox multi-dispatcher có sequence/claim policy nếu cần per-aggregate order.
- [ ] Java Map/Set implementation được chọn đúng với order requirement.
- [ ] Parallel stream không dùng side effects làm oracle encounter order.
- [ ] Comparator xử lý ties, nulls và tuân thủ comparator contract.
- [ ] Assertion không thứ tự vẫn giữ duplicate count nếu multiplicity quan trọng.
- [ ] Test không sort actual để che bug khi order là contract.
- [ ] Expected data độc lập với query/implementation đang kiểm thử.
- [ ] Fixed Clock hoặc timestamps fixture rõ ràng khi cần tạo ties.
- [ ] Topic/group/queue/event IDs và database fixture được cô lập.
- [ ] Không dùng Thread.sleep để đoán broker/worker completion.
- [ ] Spring TestContext cache tương thích Testcontainers lifecycle.
- [ ] CI chạy suite trên engine/version được pin và lưu diagnostics có correlation IDs.

## 38. Tổng kết

**Thứ tự chỉ đáng tin khi được một contract cụ thể bảo đảm.** SQL cần `ORDER BY` với tie-breaker; pagination cần cursor chứa đầy đủ sort tuple và phải phân biệt stable order với snapshot; Kafka bảo đảm order theo partition chứ không có global topic order; RabbitMQ delivery order không đồng nghĩa consumer completion order; Java Map/Set/parallel streams có semantics encounter order khác nhau.

Khi viết integration test, hãy cố ý tạo fixture có ties, NULLs, duplicate keys và insertion order ngược expected. Dùng PostgreSQL Testcontainers để xác minh query thật, broker Testcontainers để quan sát partition/offset hoặc queue behavior, Spring TestContext để kiểm tra repository/API wiring và JUnit assertions phù hợp với sequence/set/multiset/partial order. Ghi nhận metadata của events thay vì suy từ thời điểm callback hoàn tất; dùng aggregate version khi cần causal ordering.

Một test ổn định không ép mọi thành phần phải trả dữ liệu theo thứ tự tình cờ mà developer từng quan sát. Nó **kiểm tra chặt điều hệ thống đã hứa và không giả định điều hệ thống chưa hứa**. Đó là nền tảng để tránh flaky tests, pagination bugs, duplicate/misordered events và các thay đổi execution plan làm CI đỏ không có lý do nghiệp vụ.

