# Nhận diện khoảng đua giữa bước kiểm tra và bước ghi dữ liệu

Một yêu cầu có thể **hợp lệ lúc kiểm tra nhưng không còn hợp lệ lúc ghi**. Hai request cùng đọc thấy còn một chỗ học, cùng vượt qua validation, rồi cùng ghi danh khiến lớp vượt sức chứa. Đây là lỗi **Time-of-Check to Time-of-Use (TOCTOU)**: trạng thái bị thay đổi trong khoảng giữa lần kiểm tra và lần sử dụng.

Trong Clean Architecture, việc đặt validation đúng tầng vẫn chưa đủ. Domain và Application quyết định **điều kiện nghiệp vụ**, nhưng persistence adapter và database phải bảo đảm điều kiện đó vẫn đúng khi nhiều tiến trình cùng thao tác. Cần phối hợp invariant, transaction, constraint, atomic update hoặc locking theo loại quy tắc.

Bài thuộc chương **Validation** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Module hướng tới tách chính sách nghiệp vụ khỏi giao diện, database và framework theo **Dependency Rule**, đồng thời thiết kế Entity, Use Case, boundary, adapter và kiểm thử phụ thuộc. Trọng tâm bài là **“Nhận diện khoảng đua giữa bước kiểm tra và bước ghi dữ liệu”**.

## 1. TOCTOU là gì?

TOCTOU xuất hiện khi một quyết định dựa trên trạng thái được đọc trước đó, nhưng trạng thái có thể đổi trước khi hành động ghi hoàn tất.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Database
    A->>DB: Đọc seats_available = 1
    B->>DB: Đọc seats_available = 1
    DB-->>A: Còn chỗ
    DB-->>B: Còn chỗ
    A->>A: Validation: hợp lệ
    B->>B: Validation: hợp lệ
    A->>DB: Ghi danh
    B->>DB: Ghi danh
    Note over DB: Nếu không có bảo vệ nguyên tử,<br/>cả hai có thể thành công
~~~

Vấn đề không phải validation sai. Tại thời điểm mỗi request đọc, dữ liệu đều có thể đúng. Sai lầm là **coi kết quả kiểm tra trước đó như một bảo đảm cho lần ghi sau**.

Biểu hiện thường gặp:

- Hai học viên cùng chiếm chỗ cuối cùng của khóa học.
- Hai request cùng dùng một username/email còn trống.
- Hai lần rút tiền cùng đọc số dư cũ và đều vượt qua kiểm tra.
- Hai worker cùng xử lý một đơn hàng đang ở trạng thái PENDING.
- Tài khoản bị khóa sau khi request kiểm tra quyền nhưng trước khi thao tác nhạy cảm được ghi.
- Giá hoặc quota thay đổi sau khi báo giá được xác nhận nhưng trước khi đặt hàng.

**Nguyên tắc:** validation trả lời “dữ liệu có hợp lệ theo trạng thái đã quan sát không?”; cơ chế đồng thời trả lời “làm sao giữ invariant khi trạng thái thay đổi đồng thời?”.

## 2. Ví dụ: ghi danh khi còn một chỗ

Giả sử bảng khóa học có `capacity = 30` và `enrolled_count = 29`. Hai request A và B đến gần như đồng thời.

Mã ngây thơ:

~~~java
public EnrollmentResult enroll(CourseId courseId, LearnerId learnerId) {
    Course course = courseRepository.findById(courseId)
            .orElseThrow(CourseNotFoundException::new);

    if (course.enrolledCount() >= course.capacity()) {
        return EnrollmentResult.full();
    }

    enrollmentRepository.save(new Enrollment(courseId, learnerId));
    courseRepository.incrementEnrolledCount(courseId);

    return EnrollmentResult.enrolled();
}
~~~

Cả A và B có thể cùng đọc `enrolledCount = 29`. Cả hai kiểm tra `29 < 30`, cả hai tạo Enrollment và tăng bộ đếm. Kết quả là 31 người cho 30 chỗ.

Thêm `@Transactional` không tự động giải quyết vấn đề nếu isolation mặc định vẫn cho phép cả hai transaction đọc cùng snapshot rồi ghi các dòng khác nhau. Transaction giúp nhóm thao tác commit/rollback; **không tự biến mọi read-check-write thành một thao tác nguyên tử**.

## 3. Phân biệt validation, invariant và concurrency control

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Input validation | Input có đúng định dạng và miền giá trị? | courseId không rỗng, số lượng dương |
| Business validation | Theo quy tắc hiện tại, actor có được phép làm việc này? | Khóa học đang mở ghi danh |
| Domain invariant | Trạng thái hợp lệ phải luôn thỏa điều gì? | Số ghi danh không vượt capacity |
| Concurrency control | Nhiều thao tác đồng thời được phối hợp ra sao? | Conditional update, lock, unique constraint |
| Database constraint | Database từ chối trạng thái nào bất kể caller? | UNIQUE, CHECK, FOREIGN KEY |

Các lớp này bổ trợ nhau:

- Controller kiểm tra định dạng giao thức và chuyển dữ liệu vào.
- Application điều phối quy trình và gọi Domain.
- Domain diễn đạt invariant, không phụ thuộc SQL hay lock API.
- Output port cung cấp khả năng lưu/đọc hoặc thực hiện thao tác nguyên tử.
- Persistence adapter thực hiện port bằng transaction/SQL/locking.
- Database constraint là hàng rào cuối cùng bảo vệ dữ liệu dùng chung.

Không nên chỉ kiểm tra ở Controller rồi tin rằng mọi caller khác (CLI, worker, message consumer) đều tuân thủ. **Mọi đường ghi phải được bảo vệ**.

## 4. Giữ nghiệp vụ trong Domain, giữ cơ chế đồng thời ở adapter

Domain có thể diễn đạt điều kiện ghi danh:

~~~java
// domain/enrollment/Capacity.java
package com.acme.learning.domain.enrollment;

public record Capacity(int value) {
    public Capacity {
        if (value < 0) {
            throw new IllegalArgumentException("INVALID_CAPACITY");
        }
    }

    public boolean canAccept(int enrolledCount) {
        return enrolledCount < value;
    }
}
~~~

Use Case có thể yêu cầu một port với ý nghĩa rõ:

~~~java
// application/port/out/EnrollmentWriter.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.CourseId;
import com.acme.learning.domain.learner.LearnerId;

public interface EnrollmentWriter {
    EnrollmentWriteResult enrollIfCapacityAvailable(
            CourseId courseId, LearnerId learnerId);
}
~~~

Kết quả nên phân biệt các trường hợp:

~~~java
public sealed interface EnrollmentWriteResult {
    record Enrolled(String enrollmentId) implements EnrollmentWriteResult {}
    record CourseFull() implements EnrollmentWriteResult {}
    record AlreadyEnrolled() implements EnrollmentWriteResult {}
    record CourseNotFound() implements EnrollmentWriteResult {}
}
~~~

Port diễn đạt **kết quả nghiệp vụ cần được bảo vệ**, không lộ SELECT FOR UPDATE, SQL hoặc isolation level.

Use Case không cần tự đọc số lượng rồi gọi save riêng nếu adapter có thể cung cấp một thao tác nguyên tử. Nếu cần nhiều bước nghiệp vụ, Application vẫn điều phối, nhưng **bảo đảm ghi đồng thời phải được thể hiện trong contract và implementation**.

## 5. Cách 1: conditional atomic update

Với một bộ đếm, có thể đưa điều kiện vào chính câu UPDATE. Database kiểm tra và thay đổi giá trị như một thao tác nguyên tử.

~~~sql
UPDATE courses
SET enrolled_count = enrolled_count + 1
WHERE course_id = :course_id
  AND status = 'OPEN'
  AND enrolled_count < capacity;
~~~

Sau câu lệnh, adapter kiểm tra số dòng bị ảnh hưởng:

- `1`: đã chiếm được một chỗ.
- `0`: không thỏa điều kiện hoặc khóa học không tồn tại/đã đóng/đã đầy; cần truy vấn phù hợp nếu API phải trả lý do cụ thể.

Điều kiện capacity được kiểm tra **ngay trong thao tác ghi**, thay vì dựa vào một lần đọc cũ.

~~~java
public boolean tryTakeSeat(CourseId courseId) {
    int changed = jdbc.update("""
        UPDATE courses
           SET enrolled_count = enrolled_count + 1
         WHERE course_id = ?
           AND status = 'OPEN'
           AND enrolled_count < capacity
        """, courseId.value());

    return changed == 1;
}
~~~

Đoạn code minh họa `JdbcTemplate`; nó thuộc adapter. Domain/Application không cần biết SQL hoặc kiểu API của Spring JDBC.

**Chú ý:** nếu tạo Enrollment và tăng bộ đếm là hai thao tác, chúng phải nằm trong cùng transaction. Nếu insert Enrollment thất bại sau khi đã chiếm chỗ, transaction phải rollback cả hai. Cần thêm unique constraint cho cặp (course_id, learner_id) để ngăn ghi danh trùng khi request được retry hoặc gửi song song.
## 6. Optimistic locking với version

Optimistic locking phù hợp khi xung đột không quá thường xuyên và hệ thống chấp nhận một request phải tải lại dữ liệu khi có người khác ghi trước.

~~~java
@Entity
@Table(name = "courses")
public class CourseJpaEntity {
    @Id
    private String id;
    private int enrolledCount;
    private int capacity;

    @Version
    private long version;
}
~~~

ORM tạo câu UPDATE có điều kiện tương đương:

~~~sql
UPDATE courses
SET enrolled_count = :new_count,
    version = version + 1
WHERE course_id = :course_id
  AND version = :expected_version;
~~~

Nếu không có dòng nào được cập nhật, dữ liệu đã thay đổi sau khi đọc. Adapter nhận optimistic-lock conflict và chuyển thành kết quả có nghĩa, ví dụ `ConcurrentModification`, hoặc ném lỗi kỹ thuật đã được error boundary phân loại.

**Version không tự giải quyết mọi invariant.** Nếu hai transaction cùng đọc version 7 và mỗi transaction sửa một dòng khác nhau, một cột version trên một aggregate không bảo vệ các invariant trải trên nhiều aggregate/bảng. Phải chọn đúng phạm vi version hoặc dùng constraint/transaction strategy khác.

Không đưa `OptimisticLockException` hoặc `ObjectOptimisticLockingFailureException` vào Application. Adapter dịch lỗi framework/database thành outcome thuộc contract phía trong.

## 7. Pessimistic locking khi cần tuần tự hóa

Pessimistic locking khóa dòng dữ liệu để transaction khác phải chờ hoặc thất bại khi muốn sửa cùng tài nguyên.

~~~sql
BEGIN;

SELECT course_id, capacity, enrolled_count, status
FROM courses
WHERE course_id = :course_id
FOR UPDATE;

-- Kiểm tra status/capacity sau khi đã giữ row lock.
-- Nếu còn chỗ: INSERT enrollment và tăng enrolled_count.

COMMIT;
~~~

Adapter có thể triển khai port `enrollIfCapacityAvailable` bằng transaction và `SELECT ... FOR UPDATE`. Transaction phải ngắn; chỉ giữ lock trong lúc đọc/kiểm tra/ghi database.

**Tránh:** gọi email/payment/HTTP service khi đang giữ row lock; chờ người dùng xác nhận trong transaction; khóa nhiều dòng theo thứ tự khác nhau ở các Use Case, gây deadlock; giữ transaction trong lúc tải file hoặc xử lý tác vụ lâu.

Pessimistic lock hữu ích khi xung đột thường xuyên và cần serialize trên một tài nguyên. Nó làm giảm concurrency, có thể tạo lock wait/deadlock và phụ thuộc hành vi database. Phải có timeout, quan sát lock contention và retry policy phù hợp.

## 8. Database constraint là hàng rào cuối cùng

~~~sql
ALTER TABLE enrollments
ADD CONSTRAINT uq_course_learner
UNIQUE (course_id, learner_id);

ALTER TABLE courses
ADD CONSTRAINT chk_enrollment_count
CHECK (
    enrolled_count >= 0
    AND enrolled_count <= capacity
);
~~~

- `UNIQUE(course_id, learner_id)` ngăn một học viên ghi danh trùng cùng khóa học.
- `CHECK` ngăn bộ đếm vượt capacity hoặc âm.
- `FOREIGN KEY` bảo vệ quan hệ đến Course/Learner còn tồn tại.
- `NOT NULL` bảo vệ trường bắt buộc.

Constraint bảo vệ mọi đường ghi, kể cả script quản trị hoặc worker bỏ qua Application. Tuy nhiên, constraint không thay thế mọi quy tắc: “chỉ học viên đã thanh toán mới được ghi danh” có thể cần dữ liệu ở nhiều bảng hoặc dịch vụ.

Hai request cùng SELECT thấy username chưa tồn tại vẫn có thể cùng INSERT. Hãy dùng unique index/constraint và xử lý conflict có chủ đích.

Khi unique constraint bị vi phạm, adapter có thể dịch đúng constraint đã biết thành `AlreadyEnrolled`. Không nên bắt mọi `DataIntegrityViolationException` rồi trả `AlreadyEnrolled`, vì lỗi NOT NULL, FK hoặc constraint khác có ý nghĩa khác.

## 9. Transaction và isolation level

Transaction nhóm nhiều thao tác thành một đơn vị commit/rollback, nhưng mức bảo đảm đồng thời phụ thuộc isolation level và database.

| Mức isolation | Điều cần hiểu | Không nên giả định |
| --- | --- | --- |
| READ COMMITTED | Mỗi statement đọc dữ liệu đã commit theo quy tắc DB | Hai statement liên tiếp thấy cùng snapshot |
| REPEATABLE READ | Hạn chế thay đổi kết quả đọc trong transaction; semantics khác nhau giữa DB | Mọi write skew đều bị chặn ở mọi engine |
| SERIALIZABLE | Database cố bảo đảm kết quả tương đương một thứ tự tuần tự | Không có conflict hoặc không cần retry |

Một transaction SERIALIZABLE có thể bị database hủy với serialization failure. Caller cần **retry toàn bộ transaction** theo policy có giới hạn, không chỉ lặp riêng statement cuối cùng.

Không chọn isolation level bằng cách đoán. Kiểm tra tài liệu engine, schema, index và workload thực tế; viết integration test với database tương ứng. In-memory database hoặc mock repository không chứng minh hành vi lock/isolation production.

## 10. Nhiều bước ghi phải cùng transaction

Nếu thao tác ghi danh gồm chiếm chỗ, tạo Enrollment và ghi audit/outbox event, ba thay đổi trong cùng database cần cùng transaction:

~~~mermaid
sequenceDiagram
    participant U as EnrollLearner Use Case
    participant A as Persistence Adapter
    participant DB as Database
    U->>A: enrollIfCapacityAvailable(course, learner)
    A->>DB: BEGIN
    A->>DB: Conditional update / lock course
    A->>DB: INSERT enrollment
    A->>DB: INSERT audit/outbox
    A->>DB: COMMIT
    DB-->>A: committed
    A-->>U: Enrolled
~~~

Nếu INSERT Enrollment thất bại sau khi tăng bộ đếm, rollback phải hoàn tác cả việc chiếm chỗ. Nếu commit thành công nhưng response mất, client có thể gửi lại; khi đó cần idempotency, không chỉ transaction.

**Không gọi dịch vụ ngoài trong transaction đang giữ lock.** Email, payment provider hoặc message broker không tham gia rollback của database. Dùng outbox/workflow phù hợp khi cần phát sự kiện sau commit; điều đó không tạo exactly-once tự động.

## 11. Idempotency bảo vệ retry, không thay concurrency control

Client hoặc worker có thể gửi lại cùng ý định vì timeout, mạng đứt hoặc không nhận được response. Dùng một idempotency key ổn định giúp nhận diện retry của cùng một lệnh.

~~~sql
CREATE TABLE idempotency_records (
    idempotency_key VARCHAR(120) PRIMARY KEY,
    request_hash VARCHAR(128) NOT NULL,
    outcome_json JSONB,
    created_at TIMESTAMP NOT NULL
);
~~~

Luồng xử lý: nhận key từ nguồn đáng tin cậy và gắn với actor/operation; tạo record key trong transaction với unique constraint; nếu key đã tồn tại thì kiểm tra request hash; nếu đã hoàn tất thì trả lại kết quả; nếu cùng key nhưng payload khác thì từ chối.

Idempotency **không** ngăn hai key khác nhau cùng chiếm chỗ cuối cùng. Nó xử lý lặp lại của cùng command; conditional update/lock/constraint xử lý cạnh tranh giữa các command khác nhau.

## 12. Những kiểm tra cần bảo đảm tại thời điểm ghi

- **Ổn định, không phụ thuộc trạng thái chia sẻ:** cú pháp email, chuỗi không rỗng, định dạng ID. Kiểm tra ở boundary/Domain.
- **Phụ thuộc trạng thái có thể đổi:** còn chỗ, tài khoản đang hoạt động, quyền sở hữu, quota còn lại, version hiện hành. Bảo đảm điều kiện ngay tại thao tác ghi hoặc trong transaction/lock phù hợp.
- **Dựa trên nguồn ngoài:** tỷ giá, trạng thái thanh toán, tồn kho nhà cung cấp. Cần reservation/confirmation contract, version hoặc workflow phân tán; DB transaction cục bộ không thể khóa trạng thái ở hệ thống ngoài.

Nếu ownership có thể đổi đồng thời, thao tác cập nhật cần điều kiện owner/version trong câu ghi, hoặc transaction bao phủ cả dữ liệu ownership và Course. Nếu quyền đến từ identity provider bên ngoài, cần xác định thời điểm xác thực và thời hạn hiệu lực của quyết định.

**Không coi kết quả validation cũ là giấy phép ghi vô thời hạn.**

## 13. Kiểm thử race condition có chủ đích

Unit test kiểm tra Domain rule, nhưng không thể chứng minh database xử lý đồng thời đúng. Cần integration test với database engine mà ứng dụng thực sự dùng.

Kịch bản: tạo Course còn đúng một chỗ; khởi chạy hai transaction trên hai connection độc lập; dùng barrier/latch để cả hai bắt đầu gần như đồng thời; gọi port `enrollIfCapacityAvailable`; xác minh chỉ một kết quả `Enrolled`, kết quả còn lại `CourseFull` hoặc conflict theo contract; cuối cùng kiểm tra chỉ có một Enrollment và bộ đếm đúng capacity.

~~~java
@Test
void onlyOneLearnerCanTakeTheLastSeat() throws Exception {
    seedCourse(capacity = 30, enrolledCount = 29);

    var start = new CountDownLatch(1);
    var pool = Executors.newFixedThreadPool(2);

    var first = pool.submit(() -> {
        start.await();
        return enrollmentWriter.enrollIfCapacityAvailable(
                courseId, learnerA);
    });

    var second = pool.submit(() -> {
        start.await();
        return enrollmentWriter.enrollIfCapacityAvailable(
                courseId, learnerB);
    });

    start.countDown();

    var results = List.of(first.get(), second.get());

    assertEquals(1, countEnrolled(results));
    assertEquals(30, readEnrolledCount(courseId));
    assertEquals(30, countEnrollmentRows(courseId));
}
~~~

Đây là pseudo-test: các hàm seed/read/count là fixture của dự án. Dùng hai connection thật và cùng engine/constraint như production. Mock repository không tạo ra cạnh tranh thực.

## 14. Chọn chiến lược theo loại invariant

| Trường hợp | Cơ chế thường phù hợp |
| --- | --- |
| Username/email phải duy nhất | UNIQUE constraint; map conflict thành kết quả |
| Bộ đếm capacity/quota | Conditional atomic update hoặc row lock |
| Cập nhật một aggregate có version | Optimistic locking |
| Cạnh tranh cao trên một tài nguyên | Pessimistic locking, transaction ngắn |
| Nhiều bảng cần cùng commit | Transaction + constraints |
| Retry cùng command sau timeout | Idempotency key và lưu kết quả |
| Side effect sau DB commit | Outbox và consumer idempotent |
| Tồn kho/payment ở hệ thống ngoài | Reservation/workflow/Saga |
| Nhiều invariant liên quan nhiều dòng | Phân tích isolation/locking/serializable theo DB thực |

Có thể kết hợp nhiều cơ chế: conditional update để chiếm chỗ, unique constraint chống duplicate và idempotency record để xử lý retry.

## 15. Anti-pattern cần nhận diện

| Dấu hiệu | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| SELECT kiểm tra còn chỗ rồi INSERT riêng | TOCTOU | Conditional update/lock/constraint |
| Cho rằng `@Transactional` tự chặn mọi race | Hiểu sai isolation | Chọn concurrency control cụ thể |
| Chỉ kiểm tra unique ở Application | Hai request cùng vượt qua | Unique constraint ở DB |
| Bắt mọi constraint exception thành AlreadyEnrolled | Che lỗi dữ liệu khác | Map theo constraint cụ thể |
| Retry vô hạn sau deadlock | Tăng tải, starvation | Retry toàn transaction có giới hạn/backoff |
| Gọi HTTP khi đang giữ row lock | Lock kéo dài, timeout | Tách side effect sau commit |
| Idempotency key mới ở mỗi retry | Không nhận ra duplicate | Key ổn định cho cùng command |
| Dùng idempotency thay capacity lock | Hai command khác nhau vẫn cạnh tranh | Bảo vệ invariant ở DB |
| Dựa trên quyền đã đọc từ lâu | Quyền có thể đã đổi | Kiểm tra/điều kiện ghi cùng transaction |
| Unit test mock được coi là race test | Không có concurrency thật | Integration test nhiều connection |
| SERIALIZABLE nhưng không retry abort | Request thất bại không xử lý | Retry toàn transaction có giới hạn |
| Giữ transaction trong lúc chờ người dùng | Lock/resource bị chiếm lâu | Tách quy trình nhiều bước |

## 16. Checklist review

- [ ] Xác định dữ liệu nào có thể đổi giữa check và write.
- [ ] Nêu rõ invariant phải luôn đúng.
- [ ] Validation định dạng được tách khỏi kiểm tra trạng thái chia sẻ.
- [ ] Không coi lần SELECT trước đó là bảo đảm cho lần INSERT/UPDATE sau.
- [ ] Output port diễn đạt thao tác nguyên tử theo nhu cầu nghiệp vụ.
- [ ] Chọn conditional update, optimistic/pessimistic lock hoặc isolation phù hợp.
- [ ] Dùng UNIQUE/CHECK/FK/NOT NULL để bảo vệ invariant có thể diễn đạt ở DB.
- [ ] Các bước ghi rollback cùng transaction khi cần atomicity.
- [ ] Map conflict/constraint cụ thể thành outcome đúng; không che lỗi kỹ thuật.
- [ ] Retry toàn transaction có giới hạn khi gặp serialization/deadlock.
- [ ] Không gọi network hoặc chờ người dùng trong khi giữ DB lock.
- [ ] Idempotency key ổn định cho cùng command và có kiểm tra request hash.
- [ ] External side effects có workflow/reservation/outbox phù hợp.
- [ ] Có integration test với nhiều connection và database engine thật.
- [ ] Kiểm tra invariant sau cạnh tranh, không chỉ đếm response thành công.

## 17. Tổng kết

TOCTOU xảy ra khi trạng thái được kiểm tra có thể đổi trước lúc ghi. Trong Clean Architecture, **Domain diễn đạt invariant, Application điều phối Use Case, adapter/database bảo vệ thao tác đồng thời**.

- Conditional update đưa điều kiện vào chính câu ghi.
- Optimistic locking phát hiện dữ liệu đã đổi bằng version.
- Pessimistic locking tuần tự hóa thao tác trên tài nguyên được khóa.
- Database constraints bảo vệ dữ liệu bất kể caller nào ghi.
- Transaction nhóm các thay đổi cần commit/rollback cùng nhau, nhưng không tự bảo vệ mọi read-check-write.
- Idempotency xử lý retry của cùng command; không thay thế concurrency control giữa các command khác nhau.
- Integration tests phải tái tạo cạnh tranh trên database thật.

Câu hỏi review quan trọng: **“Nếu hai request cùng đọc được trạng thái hợp lệ và cùng ghi gần như đồng thời, cơ chế nào bảo đảm invariant chỉ được phép thành công theo đúng giới hạn?”** Nếu câu trả lời chỉ là “đã validate trước khi save” hoặc “method có transaction”, thiết kế vẫn còn khoảng đua cần xử lý.
