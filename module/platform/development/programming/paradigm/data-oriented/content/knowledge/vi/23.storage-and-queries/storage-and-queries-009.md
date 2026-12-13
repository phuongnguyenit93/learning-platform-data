# Ảnh chụp, giao dịch và tính nhất quán của nhiều tập dữ liệu

Một dashboard hiển thị tên khóa học, số học viên đã ghi danh, số học viên hoàn thành và số chỗ còn lại. Dữ liệu có thể nằm trong ba tập khác nhau:

```text
courses                  enrollments                 course_totals
+------------+           +----------------+           +----------------+
| id         |           | course_id      |           | course_id      |
| title      |           | learner_id     |           | enrolled_count |
| capacity   |           | completed_units|           | finished_count |
| unit_count |           +----------------+           +----------------+
+------------+
```

Nếu dashboard đọc `courses` lúc 10:00:00, đọc `enrollments` lúc 10:00:01 và đọc `course_totals` lúc 10:00:02, một giao dịch ghi danh diễn ra giữa các lần đọc có thể khiến ba kết quả **không thuộc cùng một trạng thái logic**. Mỗi câu truy vấn riêng lẻ đều có thể chạy thành công, nhưng báo cáo tổng hợp lại chứa mâu thuẫn.

Vấn đề càng khó nhận ra khi mỗi tập dữ liệu nằm ở một nơi khác nhau: PostgreSQL là nguồn sự thật, Redis lưu cache, một kho phân tích có projection bất đồng bộ, còn một service khác giữ số liệu tổng hợp. Một transaction trong database **không tự tạo transaction xuyên tất cả hệ thống**.

Bài thuộc chương **Lưu trữ và truy vấn**, module **DATA_ORIENTED_PROGRAMMING**. Theo tư duy **Data Oriented Programming (DOP)**, chúng ta sẽ xác định hợp đồng của dữ liệu, các bất biến xuyên tập dữ liệu, quyền sở hữu mutation và mức nhất quán mong muốn trước khi tối ưu layout, locality, ECS, batch hoặc SIMD. Trọng tâm là phân biệt rõ **ảnh chụp nhất quán**, **giao dịch cập nhật nguyên tử** và **projection có độ trễ chấp nhận được**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **snapshot**, **transaction**, **commit**, **MVCC**, **isolation** và **projection** trong một mô hình nhiều tập dữ liệu.
2. Nhận diện lỗi **fractured read**: mỗi dataset được đọc từ một phiên bản khác nhau.
3. Phát biểu bất biến xuyên bảng hoặc xuyên collection, ví dụ `enrolled_count` bằng số enrollment thực.
4. Thiết kế một **aggregate snapshot bất biến**, công bố bằng **một tham chiếu duy nhất** thay vì công bố nhiều map/mảng riêng lẻ.
5. Viết Java 17 với `AtomicReference<Snapshot>` và **compare-and-set (CAS)**, giữ dữ liệu đã đọc nhất quán trong phạm vi một process.
6. Phân biệt read consistency và write atomicity; hiểu vì sao transaction phải bao phủ toàn bộ write set liên quan.
7. So sánh `READ COMMITTED`, snapshot-style reads/`REPEATABLE READ` và `SERIALIZABLE`, cùng hiện tượng **write skew**.
8. Nhận diện giới hạn của **dual write** giữa database, queue, cache và external service.
9. Dùng **transactional outbox**, event ID, version và idempotency để duy trì projection bất đồng bộ mà không tuyên bố có atomic commit xuyên hệ.
10. Thiết kế truy vấn, test và benchmark gắn với mức nhất quán, latency và chi phí đã cam kết.

## 2. Câu chuyện xuyên suốt: ba tập dữ liệu của một khóa học

Hệ thống cần quản lý:

**`courses`:** mô tả khóa học, sức chứa và số đơn vị học.

**`enrollments`:** một hàng cho mỗi cặp `(courseId, learnerId)`, ghi số đơn vị đã hoàn thành.

**`course_totals`:** projection/tổng hợp cho truy vấn nhanh, gồm số học viên ghi danh và số học viên hoàn thành.

Một số bất biến:

```text
Với mỗi courseId:
  course tồn tại

  enrolled_count
      = số enrollment của course đó

  finished_count
      = số enrollment có
        completed_units == course.unit_count

  0 <= finished_count <= enrolled_count <= capacity

Với mỗi enrollment:
  khóa học tương ứng tồn tại
  0 <= completed_units <= course.unit_count
```

Một thao tác ghi danh có thể phải cập nhật **hai tập dữ liệu**:

```text
INSERT enrollments(courseId, learnerId, 0)
UPDATE course_totals.enrolled_count += 1
```

Nếu chỉ insert enrollment mà không cập nhật tổng hợp, bất biến bị phá. Nếu chỉ cập nhật tổng hợp mà insert thất bại, số liệu cũng sai.

### 2.1. Không phải mọi dataset đều là nguồn sự thật

Có hai phương án hợp lệ, nhưng không được trộn mà không định nghĩa:

**Phương án A — Cùng một database transaction:**

```text
courses, enrollments, course_totals
        cùng transaction boundary
```

`course_totals` là dữ liệu tổng hợp được duy trì **đồng bộ** cùng giao dịch.

**Phương án B — Projection bất đồng bộ:**

```text
courses + enrollments: nguồn sự thật
          |
          v
 outbox/CDC events
          |
          v
 course_totals: read projection
```

Ở phương án B, `course_totals` có thể tạm thời chậm một vài event. Không được tuyên bố `enrolled_count == COUNT(enrollments)` tại **mọi thời điểm quan sát** nếu projection được cập nhật trễ. Thay vào đó cần **freshness contract**.

## 3. Bốn câu hỏi khác nhau về nhất quán

**1. Một cập nhật có nguyên tử không?** Nếu đăng ký học viên cần insert enrollment và tăng tổng hợp, hai thay đổi có cùng commit hoặc cùng rollback?

**2. Một truy vấn có đọc cùng một thời điểm logic không?** Các tập dữ liệu được lấy từ một snapshot có phiên bản tương thích?

**3. Một projection có bắt kịp nguồn không?** Dữ liệu cache/read model đã áp dụng đến event hoặc checkpoint nào?

**4. Dữ liệu đã được lưu bền và có thể khôi phục chưa?** Một thay đổi trong RAM có sống sót sau crash/restart không?

Đây là các tính chất khác nhau:

| Tính chất | Bảo vệ điều gì? | Không tự bảo vệ điều gì? |
| --- | --- | --- |
| Atomic write | Không commit nửa một đơn vị thay đổi | Reader ngoài transaction nhất thiết nhìn cùng phiên bản |
| Consistent read snapshot | Các read thuộc một góc nhìn dữ liệu được định nghĩa | Không tự ngăn mọi anomaly khi có nhiều writer |
| Referential/invariant constraints | Trạng thái được phép theo business contract | Không tự cấp transaction xuyên service |
| Durable commit | Dữ liệu vẫn còn sau lỗi theo cơ chế lưu trữ | Projection khác đã bắt kịp |
| Eventual consistency | Các replica/projection hội tụ nếu điều kiện thỏa | Mọi read ở thời điểm hiện tại đều mới nhất |
| Idempotency | Retry cùng logical operation không áp dụng trùng | Thứ tự các operation khác nhau tự đúng |

**Từ “consistent” phải đi kèm một định nghĩa quan sát được.** Chỉ nói “hệ thống nhất quán” là chưa đủ để viết test.

## 4. Fractured read: ảnh chụp bị ghép từ nhiều thời điểm

Xét các trạng thái hợp lệ:

```text
Snapshot S0:
  courses[10].capacity = 2
  enrollments of course 10 = []
  course_totals[10] = (enrolled=0, finished=0)

Snapshot S1:
  courses[10].capacity = 2
  enrollments of course 10 = [(learner=101, done=0)]
  course_totals[10] = (enrolled=1, finished=0)
```

Một reader đọc:

```text
T0: enrollments từ S0 -> 0 hàng
T1: transaction ghi danh commit S1
T2: course_totals từ S1 -> enrolled=1
```

Báo cáo ghép:

```text
enrollmentCountFromRows = 0
enrollmentCountFromTotals = 1
```

Hai giá trị thuộc **hai snapshot khác nhau**. Hệ chưa chắc có lỗi ghi; lỗi nằm ở **cách tổ hợp các lần đọc**.

### 4.1. Fractured read không phải dirty read

**Dirty read:** đọc dữ liệu chưa commit của transaction khác, khi isolation cho phép.

**Fractured read:** các phần của báo cáo được lấy từ **những phiên bản đã commit khác nhau** hoặc từ các projection ở checkpoint khác nhau.

Trong một số DB, từng câu lệnh ở `READ COMMITTED` chỉ đọc dữ liệu đã commit nhưng **hai câu lệnh liên tiếp vẫn có thể thấy hai snapshot khác nhau**. Vì vậy “không dirty read” chưa đủ để tạo báo cáo nhiều câu lệnh nhất quán.

### 4.2. Tại sao test thường bỏ sót?

Một unit test tạo đủ ba map rồi truy vấn một lần sẽ không có giao dịch xen giữa. Production có:

- Nhiều writer/reader đồng thời.
- Query qua các service khác nhau.
- Projection delay và cache TTL.
- Batch dài hoặc truy vấn nhiều bước.
- Pagination và dữ liệu thay đổi trong lúc chuyển trang.

Để bắt lỗi phải **chèn cập nhật đúng giữa các lần đọc** hoặc dùng test concurrency có ranh giới rõ.

## 5. Snapshot là giá trị, không chỉ là một thời điểm đồng hồ

Trong một hệ đơn, một snapshot có thể được mô hình hóa là:

```text
Snapshot {
    version
    courses
    enrollments
    totals
}
```

Toàn bộ ba tập dữ liệu phải tương ứng với **cùng version logic**.

Một reader nên làm:

```java
Snapshot snapshot = store.currentSnapshot();
Course course = snapshot.courses().get(courseId);
Totals totals = snapshot.totals().get(courseId);
```

thay vì:

```java
Course course =
        store.currentSnapshot().courses().get(courseId);

// Writer có thể commit ở đây.

Totals totals =
        store.currentSnapshot().totals().get(courseId);
```

Ở mẫu sau, mỗi lần đọc `currentSnapshot()` có thể trả một version khác.

### 5.1. Một tham chiếu snapshot cho toàn aggregate

Mô hình:

```text
                  AtomicReference
                        |
                        v
             Snapshot(version=42)
                 /     |      \
                /      |       \
           courses enrollments totals
```

Writer xây một **Snapshot 43 hoàn chỉnh** rồi thay **một tham chiếu**:

```text
AtomicReference: S42 -> S43
```

Reader đã lấy S42 có thể tiếp tục đọc S42; reader mới có thể lấy S43. Không có thời điểm nó buộc phải thấy `courses` của S43 nhưng `totals` của S42 **nếu nó chỉ dùng một snapshot handle** và mọi dữ liệu lồng bên trong thực sự bất biến.

### 5.2. Không cập nhật ba tham chiếu riêng rẽ

Một cách rủi ro:

```java
coursesRef.set(newCourses);
enrollmentsRef.set(newEnrollments);
totalsRef.set(newTotals);
```

Ngay cả nếu cả ba `AtomicReference` đều atomic riêng lẻ, reader có thể quan sát:

```text
courses       -> version 43
enrollments   -> version 43
totals        -> version 42
```

**Atomicity của từng field không bằng atomicity của toàn aggregate.**

## 6. Bất biến sâu và quyền sở hữu của snapshot

Một `Map` không cho sửa qua reference có thể vẫn chứa **value mutable**:

```java
Map<Long, int[]> counts;
```

Nếu snapshot chỉ dùng `Map.copyOf(counts)`, một caller vẫn có thể:

```java
snapshot.counts().get(courseId)[0]++;
```

`Map.copyOf` là **bản sao cấu trúc nông**, không clone những `int[]` bên trong.

Đối với snapshot bền về mặt ngữ nghĩa, cần:

- Keys và values bất biến, ví dụ `record` chỉ có primitive/String đã kiểm soát.
- Không giữ reference tới collection mutable mà caller còn sửa.
- Nếu dùng `byte[]`, `double[]` hoặc buffer, phải clone/transfer ownership.
- Version và tập dữ liệu được công bố dưới cùng một handle.
- Khi update, không mutate dữ liệu của snapshot cũ.

### 6.1. Snapshot nông và snapshot sâu

```text
Snapshot A:
  map copy nhưng value = mutable array
      -> không thực sự bất biến

Snapshot B:
  map copy và value = immutable record
      -> có thể giữ ổn định nếu không có alias mutable

Snapshot C:
  SoA arrays có owner riêng, không sửa sau publish
      -> có thể ổn định theo ownership protocol
```

**Bất biến là một hợp đồng của toàn đồ thị dữ liệu**, không phải nhãn trên container bên ngoài.

### 6.2. Version không tự biến mutable state thành snapshot

Ghi:

```java
long version = 43;
List<Enrollment> rows = sharedMutableList;
```

không tạo snapshot nếu writer có thể thay danh sách sau khi reader nhận version. Version chỉ có ích khi nó mô tả **đúng một trạng thái cụ thể** có thể đọc an toàn.

## 7. Transaction là một ranh giới của thay đổi

Một transaction phối hợp nhiều thao tác lưu trữ sao cho kết quả commit/rollback theo hợp đồng của hệ quản trị.

Ví dụ ở một database quan hệ:

```text
BEGIN
  INSERT enrollments
  UPDATE course_totals
COMMIT
```

Nếu insert thất bại vì trùng khóa, transaction phải rollback những thay đổi cùng đơn vị nghiệp vụ. Nếu update tổng hợp thất bại, không được để enrollment đã commit như thể giao dịch thành công.

### 7.1. ACID thường được nhắc đến thế nào?

- **Atomicity:** giao dịch commit hoặc rollback như một đơn vị.
- **Consistency:** các invariant/ràng buộc được giữ nếu transaction và schema thiết kế đúng.
- **Isolation:** cách các giao dịch đồng thời ảnh hưởng điều một giao dịch khác quan sát.
- **Durability:** trạng thái đã commit tồn tại theo hợp đồng lưu trữ và cấu hình.

ACID **không có nghĩa database tự biết mọi bất biến nghiệp vụ**. Nếu code quên cập nhật tổng hợp và không có constraint/trigger/thiết kế khác bảo vệ, database có thể commit một trạng thái mà ứng dụng xem là sai.

### 7.2. Cùng transaction hay transaction ở hai nơi?

Một transaction thông thường của PostgreSQL có thể chứa cập nhật nhiều bảng **trong cùng database phù hợp**. Nó không tự bao phủ:

```text
PostgreSQL + Redis + HTTP call + Kafka
```

Gọi thành công từng API theo thứ tự không tạo atomic commit phân tán.

## 8. MVCC: database giữ nhiều góc nhìn về bản ghi

**Multi-Version Concurrency Control (MVCC)** cho phép database duy trì và dùng những phiên bản bản ghi để đáp ứng đọc/ghi theo isolation contract.

Mô hình khái niệm:

```text
Row course_totals[10]
  committed version V40 -> enrolled=0
  committed version V41 -> enrolled=1
  committed version V42 -> enrolled=2
```

Một reader ở snapshot V41 có thể thấy `enrolled=1`, dù writer khác đã commit V42.

**V40/V41/V42 ở đây là nhãn minh họa**, không phải API số phiên bản do mọi database cung cấp. MVCC thực tế còn dùng transaction IDs, timestamps hoặc các metadata nội bộ, và cách một phiên bản được giữ lại/phục vụ phụ thuộc DB.

### 8.1. Snapshot nhiều câu truy vấn

Ở những DB/level hỗ trợ transaction-level snapshot, reader có thể:

```text
BEGIN
  SELECT courses
  SELECT enrollments
  SELECT course_totals
COMMIT
```

với **cùng góc nhìn dữ liệu đã commit** cho các truy vấn, thay vì mỗi câu tự chọn góc nhìn mới.

Nhưng isolation semantics **khác nhau giữa PostgreSQL, MySQL/InnoDB, SQL Server và hệ khác**. Không suy từ tên cấp isolation ra mọi hành vi chi tiết mà không kiểm tra tài liệu của DB/version đang dùng.

### 8.2. Một SQL statement thường đơn giản hơn nhiều query

Nếu có thể biểu diễn báo cáo bằng một câu:

```sql
SELECT ...
FROM courses c
LEFT JOIN enrollments e ON ...
WHERE c.course_id = ...
GROUP BY ...
```

database thường có thể áp dụng semantics snapshot của **một statement** rõ hơn là ba câu SELECT chạy độc lập ở nhiều thời điểm.

Điều này không tự bảo đảm performance tốt nhất; một join lớn có thể tốn tài nguyên và cần index. Nhưng nó giảm số ranh giới đọc có thể trộn version.

## 9. Cấp isolation: đọc rõ hợp đồng, không đoán tên

Bảng sau tập trung vào **PostgreSQL** để tránh suy diễn rộng cho mọi engine:

| Isolation trong PostgreSQL | Góc nhìn dữ liệu | Điều cần lưu ý |
| --- | --- | --- |
| `READ COMMITTED` | Mỗi statement có snapshot phù hợp tại thời điểm bắt đầu statement | Hai SELECT trong một transaction có thể thấy dữ liệu đã commit khác nhau |
| `REPEATABLE READ` | Transaction dùng snapshot ổn định của những thay đổi đã commit khác | Tránh nhiều anomaly đọc; vẫn có thể gặp write skew |
| `SERIALIZABLE` | Hệ tìm cách bảo đảm kết quả tương đương lịch chạy tuần tự | Có thể abort một transaction với serialization failure và cần retry toàn transaction |

Bảng chỉ phác họa; những thao tác khóa, DDL, predicate và update có quy tắc cụ thể riêng. **PostgreSQL `REPEATABLE READ` không nên bị đồng nhất hoàn toàn với mọi hiện thực `REPEATABLE READ` ở database khác.**

### 9.1. `READ COMMITTED` và fractured reports

Ở PostgreSQL `READ COMMITTED`, có thể:

```text
SELECT #1 bắt đầu -> thấy S10
Writer commit S11
SELECT #2 bắt đầu -> thấy S11
```

Cả hai kết quả đều đã commit. Chỉ có báo cáo tổng hợp là bị ghép từ hai snapshot.

Nếu cần một báo cáo nhiều statement tại một thời điểm logic, cân nhắc transaction isolation phù hợp, hoặc viết lại thành một query/aggregate snapshot đã được công bố rõ.

### 9.2. `REPEATABLE READ` không bảo đảm mọi quyết định concurrent

Một transaction-level snapshot giúp các câu đọc thống nhất, nhưng hai writer có thể đồng thời đưa ra quyết định dựa trên cùng state cũ và ghi vào **những hàng khác nhau**. Nếu business invariant chỉ được kiểm tra bằng đọc, có thể gặp **write skew**.

### 9.3. `SERIALIZABLE` cần logic retry

Khi database phát hiện không thể giữ serializable outcome, một transaction có thể thất bại và phải **retry toàn đơn vị công việc**.

Không retry bằng cách chỉ chạy lại câu UPDATE cuối. Retry cần:

- Lấy lại dữ liệu mới trong transaction mới.
- Tính lại quyết định từ snapshot mới.
- Tránh side effect bên ngoài transaction lặp lại.
- Dùng idempotency cho command.
- Có bounded retries/backoff và xử lý khi vẫn conflict.

## 10. Write skew: snapshot ổn định vẫn có thể sai invariant

Một lịch trực bác sĩ có hai bác sĩ A và B, invariant:

```text
Luôn có ít nhất một bác sĩ đang trực.
```

Ban đầu cả A và B đều trực. Hai transaction chạy đồng thời:

```text
T1: SELECT COUNT(on_call=true) -> 2
T2: SELECT COUNT(on_call=true) -> 2

T1: UPDATE doctor A SET on_call=false
T2: UPDATE doctor B SET on_call=false

T1: COMMIT
T2: COMMIT
```

Vì ghi vào **hai hàng khác nhau**, một chế độ snapshot isolation có thể cho cả hai commit tùy DB/isolation. Kết quả: không còn ai trực.

Đây không phải fractured read trong từng transaction; từng transaction có thể có snapshot **rất ổn định**. Vấn đề nằm ở **quyết định cạnh tranh dựa trên invariant xuyên nhiều hàng**.

### 10.1. Các cách xử lý

- Dùng `SERIALIZABLE` phù hợp và retry khi conflict.
- Lock một **hàng đại diện chung** cho aggregate/invariant.
- Thiết kế lại schema/constraint để database có thể bảo vệ invariant.
- Chỉ cho phép một owner cập nhật nhóm dữ liệu liên quan.
- Dùng một transaction cập nhật đủ hàng theo thứ tự khóa nhất quán.

Không có một `SELECT COUNT(*)` đơn thuần nào tự khóa mọi khả năng thay đổi của những hàng tương lai.

### 10.2. Lock không thay business validation

Nếu hai transaction cùng lock một row nhưng code không kiểm tra invariant sau khi đã lấy lock, kết quả vẫn có thể sai. Cần cả **serialization của quyết định liên quan** lẫn **điều kiện kiểm tra rõ**.

## 11. SQL minh họa: enrollment và totals trong một transaction

Ví dụ schema PostgreSQL giản lược:

```sql
CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    title TEXT NOT NULL,
    capacity INTEGER NOT NULL
        CHECK (capacity >= 0),
    unit_count INTEGER NOT NULL
        CHECK (unit_count > 0)
);

CREATE TABLE enrollments (
    course_id BIGINT NOT NULL
        REFERENCES courses(course_id),
    learner_id BIGINT NOT NULL,
    completed_units INTEGER NOT NULL DEFAULT 0
        CHECK (completed_units >= 0),
    PRIMARY KEY (course_id, learner_id)
);

CREATE TABLE course_totals (
    course_id BIGINT PRIMARY KEY
        REFERENCES courses(course_id),
    enrolled_count INTEGER NOT NULL DEFAULT 0
        CHECK (enrolled_count >= 0),
    finished_count INTEGER NOT NULL DEFAULT 0
        CHECK (finished_count >= 0),
    CHECK (finished_count <= enrolled_count)
);
```

Các constraints trên **chưa tự bảo đảm**:

```text
enrolled_count = COUNT(enrollments)
```

vì đó là ràng buộc **xuyên bảng**. Nó phải được duy trì bằng một con đường ghi có thẩm quyền, trigger/giao thức phù hợp hoặc kiến trúc khác.

### 11.1. Một thao tác ghi danh

Pseudocode SQL/application cho một course:

```sql
BEGIN;

-- Khóa hàng course nếu capacity có thể thay đổi;
-- mọi code path có ảnh hưởng capacity phải tuân thủ
-- cùng giao thức khóa.
SELECT capacity
FROM courses
WHERE course_id = :course_id
FOR UPDATE;

-- Một hàng tổng hợp được khóa để serialize
-- các quyết định nhận thêm học viên.
SELECT enrolled_count
FROM course_totals
WHERE course_id = :course_id
FOR UPDATE;

-- Application:
-- 1. Nếu thiếu course/totals: báo lỗi và ROLLBACK.
-- 2. Nếu enrolled_count >= capacity: từ chối.
-- 3. Nếu đã tồn tại enrollment: xử lý idempotency theo contract.
-- 4. Chỉ khi được phép thì tiếp tục.

INSERT INTO enrollments(
    course_id, learner_id, completed_units
)
VALUES (:course_id, :learner_id, 0);

UPDATE course_totals
SET enrolled_count = enrolled_count + 1
WHERE course_id = :course_id;

COMMIT;
```

Đây là **mẫu luồng giao dịch**, không phải một SQL script copy-paste chạy được không cần phần kiểm tra application. Trong sản phẩm cần xử lý đầy đủ lỗi, unique violation, rollback, retry và xác thực quyền.

### 11.2. Vì sao phải khóa và giữ thứ tự khóa?

Nếu hai learner đăng ký chỗ cuối cùng, cả hai không được độc lập đọc `enrolled=capacity-1` rồi cùng commit.

`FOR UPDATE` trên một hàng có thẩm quyền làm các quyết định cạnh tranh đi qua **một ranh giới khóa**. Cũng cần mọi code path liên quan capacity và counters tuân thủ **cùng trình tự khóa**, nếu không có thể sinh deadlock hoặc bypass invariant.

Một database có thể phát hiện deadlock và abort transaction; caller vẫn phải có xử lý lỗi/retry phù hợp.

### 11.3. Unique constraint là thành phần của idempotency

`PRIMARY KEY (course_id, learner_id)` chặn hai enrollment giống nhau ở cấp bảng. Nhưng nếu API cho phép gửi lại request với `requestId`, vẫn cần định nghĩa:

- Cùng request ID và cùng payload: trả trạng thái đã áp dụng?
- Cùng request ID nhưng payload khác: conflict?
- Một learner có thể đăng ký lại sau hủy không?
- Những tác động bên ngoài (email/thông báo) có bị gửi trùng không?

**Không suy rằng một unique key bất kỳ đã giải quyết toàn bộ exactly-once business behavior.**

## 12. Đọc báo cáo nhất quán trong PostgreSQL

Nếu phải chạy nhiều câu SELECT:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ
READ ONLY;

SELECT *
FROM courses
WHERE course_id = :course_id;

SELECT COUNT(*)
FROM enrollments
WHERE course_id = :course_id;

SELECT *
FROM course_totals
WHERE course_id = :course_id;

COMMIT;
```

Trong PostgreSQL, transaction `REPEATABLE READ` mang một snapshot giao dịch ổn định đối với những lần đọc thuộc giao thức ấy. Cả ba câu có thể đối chiếu trên một góc nhìn logic, **miễn là `course_totals` thực sự được duy trì trong cùng database transaction**.

Nếu `course_totals` nằm ở Redis và được cập nhật bởi worker sau commit, một transaction PostgreSQL **không thể tự đưa Redis về cùng snapshot**. Khi đó cần version/checkpoint và hợp đồng eventual consistency riêng.

### 12.1. Một câu truy vấn thay vì tin số tổng hợp

Nếu nghiệp vụ cần số enrollment mới nhất có thể thấy trong snapshot SQL, có thể tính trực tiếp:

```sql
SELECT
    c.course_id,
    c.title,
    c.capacity,
    COUNT(e.learner_id) AS enrolled_count,
    COUNT(e.learner_id) FILTER (
        WHERE e.completed_units = c.unit_count
    ) AS finished_count
FROM courses c
LEFT JOIN enrollments e
    ON e.course_id = c.course_id
WHERE c.course_id = :course_id
GROUP BY
    c.course_id,
    c.title,
    c.capacity,
    c.unit_count;
```

Ví dụ này dùng cú pháp `FILTER` của PostgreSQL. Nó giảm phụ thuộc vào projection `course_totals`, nhưng với bảng rất lớn cần cân nhắc index và chi phí aggregation.

### 12.2. “Read-only” không đồng nghĩa “miễn phí”

Một transaction snapshot giữ lâu có thể làm MVCC phải giữ nhiều phiên bản cũ và ảnh hưởng dọn dẹp/retention. Truy vấn phân tích dài cần timeout, hạn chế tài nguyên và lựa chọn nơi chạy phù hợp.

## 13. Java 17: một snapshot bao trùm ba dataset

Ta sẽ xây một store **trong một JVM process** dùng:

```text
courses:       Map<CourseId, Course>
enrollments:   Map<EnrollmentKey, Enrollment>
courseTotals:  Map<CourseId, Totals>
```

Mỗi lần cập nhật:

1. Đọc một `Snapshot` hiện tại.
2. Kiểm tra điều kiện trên snapshot ấy.
3. Tạo các map mới cần thay đổi.
4. Dựng một `Snapshot` **tự kiểm tra invariant**.
5. Dùng CAS để công bố **một tham chiếu snapshot mới**.
6. Nếu CAS thất bại, đọc snapshot mới và tính lại quyết định.

Reader chỉ đọc **một snapshot handle** rồi truy vấn cả ba dataset.

### 13.1. Giới hạn thiết kế quan trọng

Đây là ví dụ minh họa **atomic in-memory publication**, không phải database transaction:

- Không bền sau process crash.
- Không có ghi xuống disk, WAL, replication hay transaction xuyên service.
- Copy map có thể có chi phí `O(N)` cho một update.
- Kiểm tra invariant toàn map mỗi lần update cũng tốn `O(N)`.
- CAS có thể retry dưới contention.
- Không thích hợp mặc định cho hàng triệu cập nhật mỗi giây hoặc dataset cực lớn.

**Giá trị học tập:** code làm rõ tại sao phải công bố một aggregate snapshot, giữ nested values immutable và không có side effect trong nhánh CAS có thể retry.

## 14. Chương trình Java 17 hoàn chỉnh

Lưu thành **`ConsistentSnapshotDemo.java`**, dùng `javac` và `java` của JDK 17 trở lên. Không yêu cầu thư viện ngoài.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicReference;

public final class ConsistentSnapshotDemo {
    private ConsistentSnapshotDemo() {}

    public record Course(
            long id, String title, int capacity, int units
    ) {
        public Course {
            if (id <= 0 || title == null || title.isBlank()
                    || capacity < 0 || units <= 0) {
                throw new IllegalArgumentException(
                        "Course không hợp lệ"
                );
            }
        }
    }

    public record EnrollmentKey(
            long courseId, long learnerId
    ) {
        public EnrollmentKey {
            if (courseId <= 0 || learnerId <= 0) {
                throw new IllegalArgumentException(
                        "Enrollment key không hợp lệ"
                );
            }
        }
    }

    public record Enrollment(int completedUnits) {
        public Enrollment {
            if (completedUnits < 0) {
                throw new IllegalArgumentException(
                        "completedUnits âm"
                );
            }
        }
    }

    public record Totals(int enrolled, int finished) {
        public Totals {
            if (enrolled < 0 || finished < 0
                    || finished > enrolled) {
                throw new IllegalArgumentException(
                        "Totals không hợp lệ"
                );
            }
        }
    }

    public record Snapshot(
            long version,
            Map<Long, Course> courses,
            Map<EnrollmentKey, Enrollment> enrollments,
            Map<Long, Totals> totals
    ) {
        public Snapshot {
            if (version < 0) {
                throw new IllegalArgumentException(
                        "Version âm"
                );
            }

            courses = Map.copyOf(
                    Objects.requireNonNull(courses)
            );
            enrollments = Map.copyOf(
                    Objects.requireNonNull(enrollments)
            );
            totals = Map.copyOf(
                    Objects.requireNonNull(totals)
            );

            validateAll(courses, enrollments, totals);
        }
    }

    public record Report(
            long version,
            long courseId,
            String title,
            int enrolled,
            int finished,
            int availableSlots
    ) {}

    // Kiểm tra invariant xuyên cả ba datasets.
    private static void validateAll(
            Map<Long, Course> courses,
            Map<EnrollmentKey, Enrollment> enrollments,
            Map<Long, Totals> totals
    ) {
        if (!courses.keySet().equals(totals.keySet())) {
            throw new IllegalArgumentException(
                    "Mỗi Course phải có đúng một Totals"
            );
        }

        Map<Long, Integer> actualEnrolled = new HashMap<>();
        Map<Long, Integer> actualFinished = new HashMap<>();

        for (Map.Entry<EnrollmentKey, Enrollment> entry
                : enrollments.entrySet()) {
            EnrollmentKey key = entry.getKey();
            Enrollment enrollment = entry.getValue();
            Course course = courses.get(key.courseId());

            if (course == null
                    || enrollment.completedUnits()
                            > course.units()) {
                throw new IllegalArgumentException(
                        "Enrollment không tương thích Course"
                );
            }

            actualEnrolled.put(
                    key.courseId(),
                    Math.addExact(
                            actualEnrolled.getOrDefault(
                                    key.courseId(), 0
                            ),
                            1
                    )
            );

            if (enrollment.completedUnits()
                    == course.units()) {
                actualFinished.put(
                        key.courseId(),
                        Math.addExact(
                                actualFinished.getOrDefault(
                                        key.courseId(), 0
                                ),
                                1
                        )
                );
            }
        }

        for (Course course : courses.values()) {
            Totals counted = totals.get(course.id());

            int enrolled = actualEnrolled.getOrDefault(
                    course.id(), 0
            );
            int finished = actualFinished.getOrDefault(
                    course.id(), 0
            );

            if (counted.enrolled() != enrolled
                    || counted.finished() != finished
                    || enrolled > course.capacity()) {
                throw new IllegalArgumentException(
                        "Invariant vi phạm cho course "
                                + course.id()
                );
            }
        }
    }

    public static Report report(
            Snapshot snapshot, long courseId
    ) {
        Course course = snapshot.courses().get(courseId);
        if (course == null) {
            throw new IllegalArgumentException(
                    "Không có course " + courseId
            );
        }

        Totals totals = snapshot.totals().get(courseId);

        return new Report(
                snapshot.version(),
                courseId,
                course.title(),
                totals.enrolled(),
                totals.finished(),
                course.capacity() - totals.enrolled()
        );
    }

    public static final class CourseStore {
        private final AtomicReference<Snapshot> current =
                new AtomicReference<>(
                        new Snapshot(
                                0L,
                                Map.of(),
                                Map.of(),
                                Map.of()
                        )
                );

        public Snapshot snapshot() {
            return current.get();
        }

        public long register(Course course) {
            Objects.requireNonNull(course);

            for (;;) {
                Snapshot old = current.get();

                if (old.courses().containsKey(course.id())) {
                    throw new IllegalStateException(
                            "Course đã tồn tại"
                    );
                }

                Map<Long, Course> newCourses =
                        new HashMap<>(old.courses());
                newCourses.put(course.id(), course);

                Map<Long, Totals> newTotals =
                        new HashMap<>(old.totals());
                newTotals.put(
                        course.id(), new Totals(0, 0)
                );

                Snapshot next = new Snapshot(
                        Math.addExact(old.version(), 1L),
                        newCourses,
                        old.enrollments(),
                        newTotals
                );

                if (current.compareAndSet(old, next)) {
                    return next.version();
                }
                // State đã đổi: đọc và validate lại.
            }
        }

        public long enroll(
                long courseId, long learnerId
        ) {
            EnrollmentKey key = new EnrollmentKey(
                    courseId, learnerId
            );

            for (;;) {
                Snapshot old = current.get();

                Course course =
                        old.courses().get(courseId);
                if (course == null) {
                    throw new IllegalStateException(
                            "Course không tồn tại"
                    );
                }

                if (old.enrollments().containsKey(key)) {
                    throw new IllegalStateException(
                            "Enrollment đã tồn tại"
                    );
                }

                Totals counted = old.totals().get(courseId);
                if (counted.enrolled() >= course.capacity()) {
                    throw new IllegalStateException(
                            "Course đã hết chỗ"
                    );
                }

                Map<EnrollmentKey, Enrollment> newRows =
                        new HashMap<>(old.enrollments());
                newRows.put(key, new Enrollment(0));

                Map<Long, Totals> newTotals =
                        new HashMap<>(old.totals());

                newTotals.put(
                        courseId,
                        new Totals(
                                Math.addExact(
                                        counted.enrolled(), 1
                                ),
                                counted.finished()
                        )
                );

                Snapshot next = new Snapshot(
                        Math.addExact(old.version(), 1L),
                        old.courses(),
                        newRows,
                        newTotals
                );

                if (current.compareAndSet(old, next)) {
                    return next.version();
                }
            }
        }

        public long advance(
                long courseId,
                long learnerId,
                int completedUnits
        ) {
            EnrollmentKey key = new EnrollmentKey(
                    courseId, learnerId
            );

            for (;;) {
                Snapshot old = current.get();

                Course course = old.courses().get(courseId);
                Enrollment before =
                        old.enrollments().get(key);

                if (course == null || before == null) {
                    throw new IllegalStateException(
                            "Enrollment không tồn tại"
                    );
                }

                if (completedUnits < before.completedUnits()
                        || completedUnits > course.units()) {
                    throw new IllegalArgumentException(
                            "Progress ngoài miền hoặc đi lùi"
                    );
                }

                if (completedUnits == before.completedUnits()) {
                    return old.version();
                }

                boolean finishedBefore =
                        before.completedUnits() == course.units();
                boolean finishedAfter =
                        completedUnits == course.units();

                Totals counted = old.totals().get(courseId);
                int newFinished = counted.finished();

                if (!finishedBefore && finishedAfter) {
                    newFinished = Math.addExact(
                            newFinished, 1
                    );
                }

                Map<EnrollmentKey, Enrollment> newRows =
                        new HashMap<>(old.enrollments());
                newRows.put(
                        key, new Enrollment(completedUnits)
                );

                Map<Long, Totals> newTotals =
                        new HashMap<>(old.totals());
                newTotals.put(
                        courseId,
                        new Totals(
                                counted.enrolled(),
                                newFinished
                        )
                );

                Snapshot next = new Snapshot(
                        Math.addExact(old.version(), 1L),
                        old.courses(),
                        newRows,
                        newTotals
                );

                if (current.compareAndSet(old, next)) {
                    return next.version();
                }
            }
        }

        public Report currentReport(long courseId) {
            // Quan trọng: đọc duy nhất MỘT snapshot.
            Snapshot one = snapshot();
            return report(one, courseId);
        }
    }

    public static void main(String[] args)
            throws Exception {
        CourseStore store = new CourseStore();

        store.register(
                new Course(10L, "DOP", 2, 3)
        );

        Snapshot before = store.snapshot();
        Report beforeReport = report(before, 10L);

        store.enroll(10L, 101L);
        store.advance(10L, 101L, 3);
        store.enroll(10L, 102L);

        Snapshot after = store.snapshot();
        Report afterReport = report(after, 10L);

        // Snapshot cũ vẫn đại diện trạng thái cũ.
        if (beforeReport.enrolled() != 0
                || report(before, 10L).enrolled() != 0
                || afterReport.enrolled() != 2
                || afterReport.finished() != 1
                || afterReport.availableSlots() != 0
                || before.version() >= after.version()) {
            throw new AssertionError(
                    "Snapshot không nhất quán"
            );
        }

        boolean fullWasRejected = false;
        try {
            store.enroll(10L, 103L);
        } catch (IllegalStateException expected) {
            fullWasRejected = true;
        }

        if (!fullWasRejected) {
            throw new AssertionError(
                    "Vượt capacity mà không bị từ chối"
            );
        }

        // Course khác có nhiều concurrent writers.
        store.register(
                new Course(20L, "Concurrency", 24, 5)
        );

        ExecutorService pool =
                Executors.newFixedThreadPool(4);

        try {
            List<Future<?>> writes = new ArrayList<>();

            for (long learner = 1; learner <= 24; learner++) {
                final long learnerId = learner;
                writes.add(pool.submit(
                        () -> store.enroll(20L, learnerId)
                ));
            }

            for (Future<?> future : writes) {
                // get() làm lộ exception từ task;
                // không coi submit là commit thành công.
                future.get();
            }
        } finally {
            pool.shutdownNow();
        }

        Snapshot finalSnapshot = store.snapshot();
        Report finalReport = report(
                finalSnapshot, 20L
        );

        if (finalReport.enrolled() != 24
                || finalReport.availableSlots() != 0
                || finalReport.finished() != 0) {
            throw new AssertionError(
                    "Concurrent CAS đã làm mất cập nhật"
            );
        }

        // Snapshot constructor đã kiểm tra cả ba
        // dataset ở mỗi lần công bố.
        System.out.println(
                "Old report: " + beforeReport
        );
        System.out.println(
                "New report: " + afterReport
        );
        System.out.println(
                "Concurrent report: " + finalReport
        );
        System.out.println(
                "Consistent snapshots: passed"
        );
    }
}
```

### 14.1. Chạy chương trình

```bash
javac ConsistentSnapshotDemo.java
java ConsistentSnapshotDemo
```

Chương trình in ba `Report` có version và kết thúc bằng:

```text
Consistent snapshots: passed
```

Các version trong ví dụ tăng mỗi lần một snapshot được công bố. Hãy chú ý: đây là **counter nội bộ của `CourseStore`**, không phải mã version toàn cầu cho PostgreSQL, Redis hay service khác.

### 14.2. Những điều mã bảo đảm trong phạm vi ví dụ

- Mọi `Snapshot` kiểm tra quan hệ giữa `courses`, `enrollments` và `totals` trước khi được chấp nhận.
- `Map.copyOf` và các value records không mutable làm snapshot cũ vẫn đọc được.
- `AtomicReference.compareAndSet(old,next)` chỉ thay **một aggregate**.
- `enroll` và `advance` không thể ghi một nửa vào snapshot đang công bố.
- Nhiều writer cùng đăng ký các learner khác nhau không làm mất enrollment nếu CAS thành công hoặc retry đúng.
- Reader đọc qua **một snapshot** sẽ không ghép ba map khác version.

### 14.3. Những điều mã **không** bảo đảm

- Không có **durable transaction** hoặc log commit trên disk.
- Không có distributed transaction giữa JVM instance khác nhau.
- Không có authentication/authorization.
- Không tự kiểm soát idempotency request khi caller không biết commit đã thành công chưa.
- Không thực hiện invariant xuyên các service ngoài process.
- Không có garbage-collection pressure benchmark; mỗi update copy map và validate toàn dataset.
- Không tuyên bố linearizability cho một chuỗi operation của hệ thống lớn bên ngoài API in-memory này.

**Không đem ví dụ in-memory thay database transaction nếu dữ liệu phải sống sót qua crash.**

## 15. CAS: “thử lại” không phải “chạy tác dụng phụ nhiều lần”

Mẫu:

```java
for (;;) {
    Snapshot old = current.get();
    Snapshot next = buildNewSnapshot(old);

    if (current.compareAndSet(old, next)) {
        return next.version();
    }
}
```

Nếu worker khác publish trước, `compareAndSet` trả `false`. Phải tính lại từ **snapshot mới**, không ép `next` cũ vào tham chiếu.

### 15.1. Không gửi email trong CAS loop

**Sai:**

```java
for (;;) {
    Snapshot old = current.get();

    sendWelcomeEmail(); // Có thể gọi nhiều lần!

    Snapshot next = buildNewSnapshot(old);
    if (current.compareAndSet(old, next)) {
        break;
    }
}
```

Một CAS thất bại có thể làm email đã gửi nhưng snapshot chưa commit. Retry lại gửi thêm email. Việc đọc một snapshot bất biến **không tự bảo đảm side effect ngoài process nguyên tử**.

**Hướng đúng:** transaction/outbox hoặc queue side-effect có event ID và policy xử lý sau commit.

### 15.2. CAS under contention

Nếu nhiều writer cập nhật một aggregate snapshot lớn:

- Nhiều lần tạo `HashMap`/snapshot có thể bị bỏ vì CAS thất bại.
- Validator toàn dataset tốn thêm CPU.
- Một hot key gây contention.
- Allocation/GC có thể tăng.
- Không có bảo đảm mỗi writer hoàn thành trong số lần thử cố định.

Cân nhắc single-writer, partition theo khóa, database transaction, persistent data structures hoặc batching thay vì copy toàn bộ aggregate ở mỗi lệnh.

## 16. Đọc nhiều lần `AtomicReference.get()` vẫn có thể sai

`AtomicReference.get()` cung cấp thao tác đọc reference có semantics đồng bộ cần thiết, nhưng nếu reader gọi ba lần:

```java
var course = ref.get().courses().get(courseId);
var rows = ref.get().enrollments();
var totals = ref.get().totals().get(courseId);
```

writer có thể publish giữa các lần đọc. Mỗi reference riêng lẻ hợp lệ; **báo cáo vẫn có thể dùng hỗn hợp snapshot**.

Phương án:

```java
Snapshot s = ref.get();

var course = s.courses().get(courseId);
var rows = s.enrollments();
var totals = s.totals().get(courseId);
```

Một handle, một version, một ranh giới đọc.

### 16.1. Sao không chỉ kiểm tra version trước và sau?

Một phương án kiểu optimistic read:

```text
read versionBefore
read datasets
read versionAfter
if equal -> accept
else retry
```

có thể hợp lệ khi **cơ chế versioning và memory visibility được thiết kế đúng**. Nhưng nếu writer sửa data mutable trong lúc reader quét, việc so version không tự loại bỏ data race hay bảo đảm reader không quan sát trạng thái dở.

Với object snapshot immutable và một `AtomicReference`, **giữ một handle duy nhất** đơn giản và dễ chứng minh hơn.

## 17. Optimistic concurrency control và version nghiệp vụ

Trong database, một record có thể có `version`:

```text
courseId=10
version=7
capacity=30
```

Client đọc version 7, đề xuất cập nhật, rồi thực hiện:

```sql
UPDATE courses
SET capacity = :new_capacity,
    version = version + 1
WHERE course_id = :course_id
  AND version = :expected_version;
```

Nếu số hàng cập nhật là 0, có thể record đã thay đổi hoặc không tồn tại. Caller phải lấy lại state và quyết định retry/conflict.

### 17.1. Một version trên một row không bảo vệ mọi invariant

Nếu quyết định “còn chỗ” phụ thuộc cả bảng `enrollments` và bảng `courses`, chỉ kiểm tra version ở `courses` có thể **không đủ**, trừ khi mọi thao tác liên quan capacity và enrollments cũng thay đổi version đó hoặc lock chung theo contract.

**Version phải bảo vệ đúng phạm vi dữ liệu mà quyết định phụ thuộc.**

### 17.2. ABA và version

Trong các cấu trúc concurrent, một trạng thái có thể đổi A → B → A. Nếu chỉ so **giá trị** A, reader có thể không biết đã có update ở giữa.

Trong Java ví dụ, CAS so **reference identity** của snapshot mới; mỗi commit tạo một object snapshot mới. Version đơn điệu hỗ trợ kiểm tra đã có thay đổi, nhưng vẫn cần chống overflow và định nghĩa reset/restart nếu dùng lâu dài hoặc phân tán.

Không được dùng một số version nhỏ có thể wrap rồi tuyên bố luôn phân biệt mọi lịch sử.

## 18. Ảnh chụp và read model: nguồn sự thật có thể khác

Giả sử:

```text
PostgreSQL: courses + enrollments
       |
       v
Events/outbox
       |
       v
Analytics store: course_totals
```

Báo cáo từ PostgreSQL và analytics store cùng lúc có thể:

```text
PostgreSQL: đã có event #110
Analytics: chỉ áp dụng đến event #108
```

Đây là **projection lag**. Nếu API hứa báo cáo chính xác đến thời điểm request, nó cần đọc trực tiếp nguồn/transaction phù hợp, hoặc **chờ projection** đạt checkpoint cần thiết trong giới hạn SLA.

Nếu API chấp nhận eventual consistency, nên ghi nhận freshness/version và không sử dụng số liệu trễ cho quyết định cần bất biến cứng (ví dụ nhận vượt capacity).

### 18.1. CQRS và read model

**Command Query Responsibility Segregation (CQRS)** tách đường ghi có thẩm quyền khỏi đường đọc tối ưu. Một read model có thể dùng:

- Bảng tổng hợp.
- Cache Redis.
- Search index.
- SoA analytical columns.
- Warehouse/materialized view.

Đọc nhanh hơn không đồng nghĩa là nguồn sự thật. Cần giải thích cách rebuild, checkpoint và phát hiện drift.

### 18.2. Một dữ liệu hiển thị có thể là snapshot đúng nhưng cũ

Nếu report hiển thị:

```text
asOfEventSequence=108
enrolled=80
```

nó có thể là **một snapshot nội bộ nhất quán tại checkpoint 108**, dù nguồn đã commit đến 110.

Cần phân biệt:

- **Consistent but stale:** cùng một trạng thái logic cũ.
- **Fresh but fractured:** mỗi dataset có thể mới hơn một chút nhưng không thuộc cùng một trạng thái.
- **Fresh and consistent:** cùng trạng thái mới nhất theo một contract cụ thể.

Một product có thể ưu tiên consistent-but-stale để tránh báo cáo tự mâu thuẫn.

## 19. Dual write: hai nơi ghi không có atomicity chung

Anti-pattern:

```java
database.insertEnrollment(command);
cache.incrementEnrollmentCount(courseId);
```

Các kịch bản lỗi:

| Kịch bản | Kết quả |
| --- | --- |
| DB commit, cache update thành công | Tạm thời nhất quán |
| DB commit, process crash trước cache | Cache trễ |
| Cache update trước, DB thất bại | Cache có dữ liệu chưa commit |
| Cache update thành công nhưng timeout phản hồi | Retry có thể cộng trùng |
| DB transaction rollback sau khi đã gửi message | Consumer thấy sự kiện của thay đổi không tồn tại |

Không thể vá hoàn toàn vấn đề bằng `try/catch` nếu hai hệ **không chia sẻ một commit protocol**.

### 19.1. Đảo thứ tự dual write không giải quyết atomicity

Đổi:

```text
DB trước -> cache sau
```

thành:

```text
cache trước -> DB sau
```

chỉ đổi kiểu lỗi có thể xảy ra. Crash giữa hai bước vẫn tạo trạng thái nửa vời.

### 19.2. Cache invalidation cũng có race

Một writer có thể commit DB mới và xóa cache, nhưng một reader đang dùng DB snapshot cũ điền lại cache bằng dữ liệu cũ đúng sau đó.

Cần versioned cache keys, check-and-set theo version, short TTL hoặc một cơ chế invalidation/rebuild phù hợp; **xóa key sau commit** không phải giải pháp duy nhất cho mọi race.

## 20. Transactional outbox: commit state và sự kiện cùng database

Một mẫu thông dụng:

```text
                 CÙNG DB TRANSACTION
                +----------------------+
Command ------> | update enrollments   |
                | update course_totals |
                | insert outbox event  |
                +----------------------+
                          |
                          v
                        COMMIT
                          |
                          v
                   Outbox relay
                          |
                          v
                        Queue
                          |
                          v
                    Projection
```

Nếu transaction rollback, **không có event outbox đã commit**. Nếu commit, event outbox vẫn ở database để relay gửi sau khi process khởi động lại.

### 20.1. Schema outbox minh họa

```sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id BIGINT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
```

Trong cùng transaction ghi enrollment, ghi một row outbox với event ID ổn định.

### 20.2. Outbox không tự tạo exactly-once delivery

Relay có thể:

```text
1. Publish event lên queue.
2. Crash trước khi đánh dấu published_at.
3. Khởi động lại.
4. Publish cùng event lần nữa.
```

Consumer có thể nhận duplicate. Cần **idempotent consumer**, receipt table/unique event ID hoặc công cụ có transaction/dedup semantics phù hợp.

Một số broker có cơ chế idempotent/transactional producer riêng, nhưng **không tự tạo giao dịch chung với mọi business database**.

### 20.3. Ordering và version

Nếu event của aggregate 10 có version:

```text
v5 -> EnrollmentAdded
v6 -> ProgressAdvanced
```

consumer phải xử lý theo contract. Nếu nhận v6 trước v5, cần buffer/gap policy, rebuild hoặc một phép cập nhật giao hoán hợp lệ.

Outbox bảo đảm **sự kiện được ghi trong giao dịch**, không tự bảo đảm **consumer xử lý mọi event đúng business order**.

## 21. CDC: lấy thay đổi từ log lưu trữ

**Change Data Capture (CDC)** là một họ kỹ thuật lấy thay đổi từ database hoặc transaction log để đưa tới downstream.

Ưu điểm có thể gồm:

- Giảm việc viết thêm một call ngoài database transaction.
- Bám theo trạng thái đã commit tại nguồn.
- Hỗ trợ cập nhật projection, search index, analytics.

Nhưng cần xem xét:

- Capture connector đang ở checkpoint nào?
- Một transaction có nhiều table change được emit/nhận theo thứ tự nào?
- Event có thể duplicate hoặc reorder sau khi qua broker/partition không?
- Snapshot ban đầu + log tail được kết hợp thế nào?
- Schema change trong database ảnh hưởng consumer ra sao?
- Lỗi connector được retry hoặc reset từ checkpoint nào?

**CDC không tự cung cấp snapshot nhất quán xuyên mọi dataset downstream**; nó là một cơ chế truyền thay đổi cần contract checkpoint và replay.

## 22. Checkpoint/offset: độ mới phải có đơn vị

Một projection có thể công bố:

```text
projectionVersion = 85
```

Nhưng version 85 có nghĩa gì?

- Transaction thứ 85 của một aggregate?
- Offset 85 trong một partition?
- Toàn bộ event log đến sequence 85?
- Một snapshot đã áp dụng đến timestamp 10:02?
- Một checkpoint vector gồm nhiều partition?

Nếu các dataset dùng **những nguồn sequence khác nhau**, không thể chỉ so:

```text
coursesVersion == enrollmentsVersion
```

rồi kết luận cùng snapshot, trừ khi version được cấp từ **một coordinator có contract chung**.

### 22.1. Một partition

Khi một projection xử lý event từ **một log có thứ tự được xác định**:

```text
checkpoint = 120
```

có thể hiểu là **mọi event đến 120 đã được áp dụng** nếu hệ thật sự bảo đảm contiguous progress, không chỉ “đã nhìn thấy event 120”.

Nếu event 119 còn thiếu mà worker đã xử lý 120, báo checkpoint 120 là sai nếu client hiểu đó là prefix đã hoàn tất.

### 22.2. Nhiều partition

Ví dụ:

```text
courseProjection checkpoint:
  partition 0 -> offset 500
  partition 1 -> offset 920
  partition 2 -> offset 311
```

Đây là **vector checkpoint**, không phải một số toàn cục có nghĩa chung.

Một query hợp nhiều projection phải biết dữ liệu liên quan đến khóa nào và điều kiện causal/version nào cần đã hoàn tất. Không thể tự so sánh các offsets của hai partitions như thể chúng chung một thước đo thời gian.

### 22.3. Event time không phải commit order

`eventTime` là thời gian nghiệp vụ xảy ra; `commitTime` là thời điểm lưu trữ; `processedAt` là lúc projection xử lý. Các đồng hồ khác nhau có skew và không tự cấp một total order.

Nếu cần báo cáo “as of” theo business time, có thể cần cửa sổ/watermark, sửa dữ liệu late event và một hợp đồng rõ về cách lịch sử được cập nhật.

## 23. Đọc cùng checkpoint từ hai projections

Giả sử:

```text
Source event log:
  ... E100, E101, E102, E103

Projection A (courses) đã áp dụng đến E103
Projection B (totals) đã áp dụng đến E101
```

Một báo cáo ghép A và B cần chọn:

**Chấp nhận độ trễ:** hiển thị A/B với hai mốc freshness riêng, không tuyên bố một snapshot chung.

**Đọc đến mốc chung:** nếu cả hai projection hỗ trợ **truy vấn lịch sử**, có thể đọc A và B tại checkpoint E101.

**Chờ projection B:** chờ B bắt kịp E103 trong deadline rồi đọc cùng mốc được hỗ trợ.

**Đọc nguồn sự thật:** chuyển sang transaction/query trực tiếp để lấy dữ liệu cần nhất quán tức thời.

### 23.1. “Đã bắt kịp mốc” chưa đủ nếu dữ liệu tiếp tục thay

Nếu A chỉ lưu **giá trị mới nhất**, khi B bắt kịp E103 thì A có thể đã ở E105. Đọc A lúc ấy và B ở E103 vẫn ghép hai version.

Để đọc **cùng mốc chính xác**, cần:

- Snapshot/history as-of version, hoặc
- Một cơ chế pause/barrier/cut đồng bộ, hoặc
- Một aggregate read model được xây và publish như một đơn vị.

**Checkpoint lag và khả năng time-travel query là hai năng lực khác nhau.**

## 24. Không có đồng hồ snapshot toàn cục miễn phí

Một hệ có:

```text
Service A -> PostgreSQL A
Service B -> PostgreSQL B
Service C -> Analytics store
```

Một timestamp `2026-01-01T10:00:00Z` không tự chứng minh ba snapshot tương thích. Đồng hồ vật lý có thể lệch; commit có thể xảy ra qua transaction mạng và replication; một message có thể được tạo trước nhưng đến sau.

Muốn tạo **consistent cut** phân tán, phải định nghĩa quan hệ nhân quả, snapshot coordination, vector clocks/offsets hoặc transaction protocol phù hợp. Một số hệ quản trị phân tán cung cấp snapshot timestamp toàn cục dưới một contract riêng, nhưng **không được giả định mọi database/service đều có nó**.

### 24.1. Consistent cut là gì về mặt trực giác?

Nếu một snapshot phân tán đã bao gồm **hậu quả của một message**, nó không thể bỏ qua mọi điều kiện cần thiết đã dẫn tới message ấy mà vẫn tuyên bố một trạng thái nhân quả nhất quán.

Ví dụ:

```text
A ghi EnrollmentCreated
A phát event E
B nhận E và tăng total
```

Snapshot ghi nhận `B.total` đã tăng vì E nhưng hoàn toàn không phản ánh enrollment tương ứng ở A có thể là một cut không phù hợp với causal history.

Không thể chỉ ghép “row mới nhất” từ hai hệ rồi gán một `asOf=now()`.

## 25. Transaction xuyên database: lựa chọn và giới hạn

Khi một thao tác thực sự cần atomicity giữa nhiều resource managers, các hướng thiết kế có thể gồm:

**Một nguồn lưu trữ có transaction chung:** đơn giản hóa invariant cứng bằng cách đặt dữ liệu liên quan trong cùng database hoặc cùng partition có transaction phù hợp.

**Distributed transaction/2PC:** các participant phối hợp prepare/commit khi hạ tầng hỗ trợ. Đánh đổi là latency, blocking/failure handling, vận hành và compatibility.

**Saga:** chia thao tác thành bước có transaction cục bộ, với compensating actions khi thất bại. Chấp nhận trạng thái trung gian và cần idempotency.

**Eventual projection:** commit nguồn trước, cập nhật read model về sau, với freshness contract. Phù hợp nếu quyết định nghiệp vụ không dựa vào projection trễ.

### 25.1. Không đồng nhất saga với transaction nguyên tử

Ví dụ cấp quyền truy cập và thu phí:

```text
A. Ghi payment
B. Cấp entitlement
```

Nếu B thất bại, một saga có thể hoàn tiền. Nhưng giữa lúc thu phí và hoàn tiền, người dùng/đối tác có thể quan sát trạng thái trung gian.

Compensation không nhất thiết **khôi phục thế giới** đúng như trước: email đã gửi, API ngoài đã gọi, biến động tỷ giá hoặc thông báo đã xuất hiện.

Nếu không thể chấp nhận trạng thái trung gian, cần thiết kế transaction hoặc một business protocol mạnh hơn.

## 26. Cache và materialized view: đúng mốc hay đúng tốc độ?

Cache có thể lưu:

```text
key = course:10:overview
value = {
  version: 42,
  enrolled: 18,
  finished: 9
}
```

Một projection này hữu ích cho dashboard. Nhưng writer cập nhật enrollment ở version 43, cache còn version 42.

Cần chọn contract:

- **Stale-while-revalidate:** cho phép đọc cũ trong giới hạn.
- **Read-through với invalidation:** cập nhật/xóa cache theo event và TTL.
- **Versioned cache key:** `course:10:overview:v43`.
- **Read-your-writes:** sau khi client commit v43, route truy vấn tới nguồn hoặc chờ projection ít nhất v43.
- **Strong read:** bỏ qua cache nếu quyết định cần trạng thái tức thời.

### 26.1. Không dùng cache cũ để quyết định capacity

Nếu sức chứa là 20, cache báo enrolled=19 nhưng DB đã có 20, việc duyệt ghi danh chỉ dựa vào cache sẽ nhận quá chỗ.

Quyết định admission phải dựa vào state/transaction có thẩm quyền. Cache được dùng để **hiển thị** hoặc hỗ trợ quyết định sơ bộ, nhưng điều kiện cuối phải được kiểm tra tại commit.

### 26.2. Version phải gắn với dữ liệu được cache

Một cache entry có `version=43` mà payload vẫn được tính từ state version 42 là metadata sai. Khi publish, phải bảo đảm **payload và version được tạo cùng một ranh giới**.

## 27. Pagination và báo cáo nhiều trang

Một API trả 100 enrollment mỗi trang:

```text
GET /enrollments?page=1
GET /enrollments?page=2
GET /enrollments?page=3
```

Trong lúc client lấy các trang, học viên mới ghi danh hoặc bị xóa:

- Offset pagination có thể lặp hoặc bỏ sót row khi dataset thay đổi.
- Keyset pagination có thể ổn định thứ tự hơn, nhưng không tự tạo snapshot toàn bộ dataset.
- Tổng `count` có thể đến từ version khác với rows.

Nếu client cần **một export nhất quán**, có thể:

1. Bắt đầu một transaction/snapshot ở server và stream trong giới hạn thời gian.
2. Tạo một export artifact/snapshot có ID và TTL.
3. Dùng một nguồn có time-travel query theo version.
4. Khóa hoặc đóng băng tập dữ liệu theo protocol nếu thực sự phù hợp.

### 27.1. Keyset và snapshot là hai bài toán khác nhau

Cursor:

```text
WHERE enrollment_id > lastSeenId
ORDER BY enrollment_id
LIMIT 100
```

giúp tránh một số vấn đề offset trên dữ liệu biến đổi, nhưng row mới có key lớn vẫn có thể xuất hiện ở các trang sau. Muốn “danh sách đúng tại T0” cần thêm **snapshot boundary** hoặc watermark phù hợp.

### 27.2. Snapshot giữ lâu có chi phí

Một report chạy hàng chục phút có thể giữ phiên bản MVCC cũ, giữ tài nguyên và ảnh hưởng cleanup. Cân nhắc tạo dữ liệu export riêng với một version rồi đọc nó, thay vì giữ database transaction mở lâu không kiểm soát.

## 28. Snapshot theo commit time và thời gian nghiệp vụ

Một bản ghi tiến độ có thể:

```text
eventTime = 2026-01-01T10:00:00Z
committedAt = 2026-01-03T09:00:00Z
```

Nếu event đến muộn hai ngày, báo cáo:

```text
“Những gì hệ đã biết vào ngày 1/1”
```

khác:

```text
“Những gì thực tế đã xảy ra trước ngày 1/1,
 kể cả thông tin được nhập bổ sung sau đó”
```

Đây là hai loại truy vấn thời gian khác nhau. Một số hệ dùng mô hình **bitemporal** với valid time và transaction/recorded time.

**Không gán một trường `asOf` mơ hồ** khi người dùng cần biết báo cáo là ảnh chụp theo thời điểm commit hay được chỉnh theo thời gian nghiệp vụ.

### 28.1. Late event và recalculation

Nếu analytics cho phép late events, có thể phải tính lại tổng của những ngày trước, tạo snapshot mới của lịch sử đã hiệu chỉnh. Nên lưu provenance và version của phép tính để giải thích vì sao “báo cáo ngày cũ” thay đổi.

Một snapshot commit hôm nay có thể chứa bản sửa cho dữ liệu nghiệp vụ của tuần trước. Không có mâu thuẫn nếu contract về thời gian được nói rõ.

## 29. Giao dịch và immutable projection trong DOP

Một thiết kế phân lớp:

```text
Untrusted request
       |
       v
Validate/normalize -> Command bất biến
       |
       v
Transactional owner / authoritative store
       |
       +--> Commit source-of-truth
       |
       +--> Outbox/Change log
                    |
                    v
          Projection builder
                    |
                    v
          Immutable read snapshot
                    |
                    v
               Query/API
```

Ở mỗi lớp, cần rõ:

- Ai có quyền ghi?
- Khi nào một version được xem là commit?
- Reader được thấy một version hay nhiều?
- Dataset nào là dẫn xuất?
- Projection có thể replay/rebuild không?
- Thứ tự và idempotency của event thế nào?
- Các giá trị có immutable không?
- Có hợp đồng stale/fresh và audit không?

### 29.1. Dữ liệu giá trị và ranh giới mutation

DOP khuyến khích biểu diễn input/output bằng những **giá trị rõ hợp đồng** (`record`, immutable collections, versioned snapshot). Điều đó giúp lý luận tính đúng đắn của một transaction hoặc projection.

Nhưng một value object bất biến **không tự tạo giao dịch** khi nhiều writer cùng cập nhật database; vẫn cần transaction/isolation.

### 29.2. Không buộc mọi dataset vào một snapshot khổng lồ

Nếu dữ liệu thuộc các bounded contexts độc lập, cố đưa tất cả vào một `Snapshot` toàn hệ có thể:

- Làm mỗi write phải copy/quét quá nhiều dữ liệu.
- Tăng contention.
- Phải phối hợp nhiều nhóm phát triển.
- Buộc hệ có một bottleneck toàn cục.
- Làm thời gian đọc/commit khó đáp ứng SLA.

Đặt snapshot boundary tại **phạm vi bất biến thực sự cần đồng thời**. Các dataset độc lập có thể dùng version/transaction riêng; báo cáo liên miền cần contract về cách kết hợp.

## 30. SoA, ECS và quyền sở hữu snapshot

Một store **Structure of Arrays (SoA)**:

```text
ids[]             long
enrolledCounts[]  int
finishedCounts[]  int
capacities[]      int
```

giúp quét cột liên tiếp và có thể thuận lợi cho batch/SIMD. Nhưng snapshot nhất quán vẫn cần:

```text
row i:
  ids[i], enrolledCounts[i],
  finishedCounts[i], capacities[i]
  phải thuộc cùng entity và version.
```

### 30.1. Copy một cột rồi publish sớm có thể sai

Writer tạo capacities mới, sau đó totals mới:

```text
Publish capacities v5
Publish totals v5
```

Nếu reader lấy capacities v5 nhưng totals v4, có thể tính `availableSlots` sai.

Có thể:

- Dùng một immutable aggregate chứa nhiều cột.
- Dùng double-buffering với phase barrier và ownership.
- Dùng MVCC/versioned rows ở storage layer.
- Chỉ publish một handle sau khi mọi cột sẵn sàng.

### 30.2. `double[]` không tự immutable

Một snapshot chứa `double[]` có thể bị sửa qua alias. Reader có thể thấy row cập nhật nửa chừng, dù reference tới snapshot chưa hề đổi.

Nếu cần tránh copy toàn bộ mảng:

- Phân chia chunk theo owner và chỉ publish chunk mới.
- Structural sharing/persistent data structures.
- Copy-on-write theo page/chunk.
- Epoch/RCU-like protocol khi reader pin phiên bản cũ.
- Memory mapped/time-travel backend với contract rõ.

Không được tái sử dụng chunk còn reader đang giữ mà không có lifetime protocol.

### 30.3. ECS và entity ID

Một ECS có `Position[]`, `Velocity[]`, `Health[]` ở các archetype/chunk khác nhau. Khi entity chuyển archetype hoặc swap-remove:

- Slot cũ có thể trỏ sang entity khác.
- `idToSlot` phải được cập nhật.
- System đang đọc cần snapshot/phase boundary.
- Tổng hợp component giữa nhiều stores cần cùng entity ID/version logic.

Lỗi đọc nhầm slot **không phải eventual consistency được phép**; nó là vi phạm ánh xạ dữ liệu.

## 31. Batch updates, SIMD và bất biến tổng hợp

Một batch gồm 1.000 lệnh có thể được áp dụng:

**Từng lệnh có transaction riêng:** dễ có partial success; snapshot ở giữa batch có thể thấy một phần các lệnh đã commit.

**Một transaction cho toàn batch:** có all-or-nothing nếu source đủ hỗ trợ, nhưng transaction lớn tăng lock time, log, latency và memory.

**Chunks với checkpoint:** trade-off giữa throughput, retry và partial success; phải ghi rõ item-level outcomes.

### 31.1. Khi tổng hợp dùng floating-point

Nếu `course_totals` chứa một tổng điểm `double`, chia batch hoặc thay thứ tự gộp worker có thể làm kết quả bitwise khác vì cộng số thực không có tính kết hợp như toán học thực.

Snapshot nhất quán có thể bảo đảm **mọi field thuộc cùng một commit**, nhưng không tự làm phép tổng `double` có kết quả giống nhau khi đổi reduction tree.

Cần thêm contract:

- Sai số tuyệt đối/tương đối cho phép?
- Cây reduction cố định hay không?
- Có dùng pairwise/compensated summation?
- Có cần kết quả bitwise tái lập khi replay?
- Có xử lý NaN/Infinity và dữ liệu không hợp lệ không?

### 31.2. SIMD không thay transaction

Một kernel SIMD có thể tính 8 phần tử mỗi lần, nhưng không bảo đảm:

```text
UPDATE enrollments
UPDATE course_totals
COMMIT
```

được thực thi nguyên tử. SIMD giải bài toán **tính toán trên nhiều dữ liệu**, còn transaction giải bài toán **đơn vị thay đổi và quan sát**.

## 32. Materialized views và rebuild

Một projection có thể bị trôi so với nguồn do:

- Missed event.
- Event duplicate/reorder.
- Bug ở projector.
- Schema migration thiếu.
- Late event.
- Counter update sai.
- Reprocessing một số batch.

Cần có cơ chế đối soát:

```text
authoritative COUNT(enrollments)
          |
          v
compare with course_totals
          |
          +--> match
          |
          +--> mismatch -> alert/rebuild/correction
```

### 32.1. Rebuild không được chèn trạng thái nửa vời cho reader

Một hướng:

1. Chốt checkpoint nguồn có thể truy xuất.
2. Xây projection mới trong vùng staging.
3. Apply tail changes nếu cần, theo version/sequence rõ.
4. Validate counts và các invariant.
5. Công bố **một snapshot/projection version mới**.
6. Chuyển reader sang version mới.
7. Giải phóng phiên bản cũ khi không còn reader.

Nếu vừa rebuild vào các bảng đang được đọc mà không có cutover, dashboard có thể thấy một phần dữ liệu mới và một phần dữ liệu cũ.

### 32.2. Thời điểm đối soát

Đối với projection eventual, so `COUNT(enrollments)` ở nguồn hiện tại với totals đang ở checkpoint cũ có thể báo mismatch **hợp lệ vì lag**.

Muốn kiểm tra sai thật, cần so **hai nguồn tại mốc tương thích**, hoặc chờ projection bắt kịp một checkpoint xác định trước khi đối soát.

## 33. Quan sát và vận hành consistency

Một hệ nhiều dataset nên theo dõi:

| Chỉ số | Mục đích |
| --- | --- |
| Commit success/rollback rate | Tính ổn định của transaction |
| Serialization failures | Conflict ở isolation cao |
| Lock wait/deadlock rate | Contention và thứ tự khóa |
| Snapshot age | Reader có đang xem dữ liệu cũ? |
| Projection lag theo event/seconds | Read model chậm bao lâu |
| Checkpoint continuity | Có lỗ hổng offset/event không |
| Outbox backlog | Event chưa publish |
| Duplicate/dedup rate | Retry và idempotency |
| Invariant mismatch count | Projection drift |
| Rebuild duration/failed cutover | Khả năng hồi phục read model |
| P95/P99 query latency | SLA truy vấn |
| Heap/native memory | Chi phí snapshot copy/GC |
| Transaction duration | Long-running snapshot/lock |
| Retry attempts | Chi phí contention/serialization |

### 33.1. `asOf` phải có nghĩa rõ

Một response có thể trả:

```json
{
  "courseId": 10,
  "enrolled": 20,
  "finished": 11,
  "snapshotVersion": 43,
  "consistency": "SINGLE_AGGREGATE_SNAPSHOT"
}
```

Đây là **schema minh họa**, không phải tiêu chuẩn chung. `snapshotVersion=43` chỉ có ý nghĩa trong miền cấp version tương ứng. Nếu API ghép hai nguồn độc lập, cần metadata freshness riêng hoặc một cơ chế checkpoint chung đã được chứng minh.

### 33.2. Không dùng version tùy ý làm security boundary

Version giúp biết trạng thái được tính từ đâu; nó không thay authentication, authorization, tenant isolation hoặc kiểm tra dữ liệu đầu vào.

Một bản snapshot nhất quán nhưng chứa dữ liệu của tenant khác vẫn là lỗi nghiêm trọng.

## 34. Kiểm thử một cách có hệ thống

### 34.1. Đơn luồng: invariant và snapshot cũ

- Tạo khóa học capacity=2.
- Snapshot S0 có enrolled=0.
- Ghi danh learner 101, snapshot S1 có enrolled=1.
- Đánh dấu hoàn thành, snapshot S2 có finished=1.
- Ghi danh learner 102, snapshot S3 có enrolled=2.
- Đăng ký learner 103 phải thất bại.
- S0/S1/S2 không được thay đổi sau khi S3 được công bố.

### 34.2. Concurrent writers

Sinh 100 unique enrollments cùng course capacity=100 rồi chạy song song:

```text
Expected:
  COUNT(enrollments) = 100
  totals.enrolled = 100
  capacity remains 100
```

Nếu worker dùng một mutable map shared không đồng bộ hoặc update totals riêng rẽ, test có thể phát hiện mất update hoặc mismatch. Với CAS demo, mỗi snapshot được kiểm tra trước publish.

### 34.3. Concurrent readers

Chạy một reader liên tục:

```text
snapshot = store.snapshot()
verify:
  totals == counts computed from snapshot.enrollments
  finished <= enrolled <= capacity
```

Song song với writer cập nhật. **Không đọc lại `store.snapshot()` giữa các phép kiểm tra**; nếu không, test tự tạo fractured read.

### 34.4. Fault injection ở transaction boundaries

Thử crash/failure tại:

1. Trước ghi enrollment.
2. Sau insert enrollment nhưng trước update totals.
3. Sau update totals nhưng trước commit.
4. Sau commit nhưng trước trả response.
5. Sau outbox commit nhưng trước relay publish.
6. Sau relay publish nhưng trước đánh dấu đã publish.
7. Sau projector update nhưng trước lưu checkpoint.
8. Trong quá trình rebuild projection và trước cutover.

Với mỗi điểm, xác định:

- Trạng thái nào được phép nhìn thấy?
- Có cần rollback/retry không?
- Có duplicate side effect không?
- Có cần receipt/idempotency key không?
- Có thể khôi phục từ source of truth không?

### 34.5. Isolation anomaly tests

- T1 đọc row A, T2 commit thay đổi, T1 đọc lại A: tùy isolation.
- T1 đọc courses, T2 enroll, T1 đọc totals: kiểm thử fractured read.
- Hai writer cùng chấp nhận chỗ cuối: kiểm thử capacity.
- Hai transaction thay hai hàng khác nhau dựa trên một invariant chung: kiểm thử write skew.
- Nhiều pagination pages có insert/delete giữa chừng: kiểm thử consistent export.

**Đừng khẳng định một isolation level ngăn được anomaly nếu chưa test theo database/version thực.**

## 35. Benchmark: latency và consistency cùng nằm trong kết quả

Một thiết kế có thể giảm query latency nhờ cache, nhưng nếu các giá trị luôn lệch nhau, nó không đạt hợp đồng.

Nên đo:

| Phương án | Read P95/P99 | Write P95/P99 | Snapshot freshness | Invariant violations | Memory |
| --- | --- | --- | --- | --- | --- |
| Query trực tiếp một statement SQL | Đo | Không áp dụng | Theo statement snapshot | Test | Đo |
| Nhiều SELECT trong read transaction | Đo | Không áp dụng | Theo isolation | Test | Đo |
| Synchronous totals trong transaction | Đo | Đo | Theo DB commit | Test | Đo |
| Async projection + outbox | Đo | Đo | Checkpoint/lag | Test | Đo |
| Atomic immutable in-memory snapshot | Đo | Đo | Theo process snapshot | Test | Đo |
| Redis cache theo version | Đo | Đo | Theo cache policy | Test | Đo |

### 35.1. Đo toàn workload

Chú ý:

- Phân bố read/write ratio.
- Hot courses với hàng nghìn enrollments.
- Số worker và contention.
- Số datasets/joins.
- Kích thước snapshot và chi phí copy.
- Long-running transactions.
- Frequency của rebuild.
- Tỷ lệ retry và duplicate message.
- Chi phí index/serialization.
- GC pressure và native memory nếu có off-heap.
- Latency của nguồn và projection.

Một benchmark chỉ đọc một hash map không thể thay thế bài đo read-after-write giữa database, outbox, queue và projection.

### 35.2. Đặt điều kiện chấp nhận

Ví dụ:

```text
Admission operation:
  enrolled <= capacity sau mọi commit
  không xử lý trùng requestId
  P99 write latency trong SLA

Dashboard:
  dữ liệu không trộn version trong một response
  projection lag <= 5 giây theo phần lớn thời gian
  có nhãn asOf/checkpoint
  P95 read latency trong SLA
```

Những ngưỡng là **đầu vào thiết kế** từ miền ứng dụng; không có một mức phổ quát cho mọi dịch vụ.

## 36. Sai lầm thường gặp

**1. Coi mỗi map/table đọc được nghĩa là báo cáo nhất quán.** Có thể ghép nhiều phiên bản đã commit khác nhau.

**2. Công bố ba `AtomicReference` riêng rồi gọi là một snapshot.** Reader có thể thấy version trộn.

**3. Chỉ dùng `Map.copyOf` mà value chứa array mutable.** Snapshot không bất biến sâu.

**4. Gọi `ref.get()` nhiều lần trong một báo cáo.** Writer có thể publish giữa các lần đọc.

**5. Tin transaction một DB tự bao phủ Redis/Kafka.** Không có atomic commit xuyên hệ khi không dùng protocol phù hợp.

**6. Nhầm `READ COMMITTED` với transaction-level snapshot trên mọi DB.** Phải xem semantics đúng engine.

**7. Tin `REPEATABLE READ` luôn loại bỏ mọi write skew.** Không đúng trong những hệ có snapshot isolation phù hợp.

**8. Dùng `SERIALIZABLE` nhưng không xử lý retry.** Serialization failure là một outcome bình thường cần quản lý.

**9. Kiểm tra capacity trong cache trễ rồi commit không kiểm tra lại.** Có thể nhận vượt sức chứa.

**10. Cập nhật counter nhưng không update enrollment trong cùng ranh giới.** Cross-dataset invariant sai.

**11. Coi unique constraint là toàn bộ cơ chế idempotency.** External side effects/retry status còn cần contract.

**12. Gửi email trong CAS loop hoặc trước commit.** Retry/rollback có thể gửi trùng hoặc gửi cho giao dịch thất bại.

**13. Dual write DB và queue bằng hai API calls rồi mong atomic.** Crash giữa hai bước là lỗ hổng cố hữu.

**14. Cho rằng outbox bảo đảm exactly-once consumption.** Relay/consumer vẫn có thể xử lý duplicate.

**15. Đồng nhất projection lag với dữ liệu hỏng.** Projection trễ có thể hợp lệ theo eventual contract.

**16. Cho rằng đã xử lý offset lớn nhất là đã xử lý mọi offset nhỏ hơn.** Cần checkpoint contiguous.

**17. So offsets từ hai partitions như cùng một timestamp.** Không có total order tự nhiên.

**18. Gắn `asOf=now` cho dữ liệu ghép từ nhiều nguồn.** Không chứng minh consistent cut.

**19. Dùng timestamp vật lý thay coordinator snapshot.** Clock skew và causal dependencies không biến mất.

**20. Tin saga có cùng atomicity với transaction.** Compensation có trạng thái trung gian.

**21. Giữ transaction snapshot rất lâu mà không đo chi phí MVCC.** Có thể làm DB giữ nhiều phiên bản cũ.

**22. Xem keyset pagination là snapshot export.** Cursor không tự đóng băng tập dữ liệu.

**23. Rebuild projection trực tiếp vào tập đang phục vụ mà không cutover.** Reader thấy dữ liệu nửa mới nửa cũ.

**24. So projection cũ với nguồn hiện tại rồi báo drift ngay.** Có thể chỉ là lag hợp lệ.

**25. Thay AoS bằng SoA rồi cập nhật các cột độc lập không đồng bộ.** Layout tốt nhưng version bị trộn.

**26. Dùng cached slot ECS qua swap-remove không có version/ownership.** Có thể đọc nhầm entity.

**27. Coi snapshot atomic là bảo đảm tái lập `double` bitwise.** Reduction order vẫn có thể khác.

**28. Tối ưu tốc độ trước khi phát biểu invariant.** Không biết kết quả nào đủ đúng để chấp nhận.

## 37. Bài tập thực hành

### 37.1. Bài 1 — Phân biệt các loại lỗi

Cho:

```text
T0: course capacity=10, enrolled=9
T1: dashboard đọc courses
T2: writer commit enrollment thứ 10
T3: dashboard đọc totals
```

1. Dashboard có thể ghép những giá trị nào?
2. Đây có phải dirty read không?
3. Một read-only transaction có snapshot phù hợp giúp gì?
4. Nếu totals ở Redis được cập nhật trễ, transaction PostgreSQL có giúp ngay không?
5. API nên trả metadata freshness nào?

### 37.2. Bài 2 — Một tham chiếu snapshot

Tạo `AtomicReference<Snapshot>` chứa ba map.

1. Vì sao phải thay **một reference**?
2. Nếu một map giữ `int[]`, snapshot cũ có thể bị sửa cách nào?
3. Nếu writer thất bại giữa khi dựng map mới, reader thấy gì?
4. Nếu CAS thất bại, worker nên dùng snapshot nào để retry?
5. Nếu cần publish sang process khác, còn thiếu thành phần gì?

### 37.3. Bài 3 — Chạy Java 17

Biên dịch `ConsistentSnapshotDemo.java`.

1. Kiểm tra số enrolled và finished trước/sau.
2. Thay capacity của course 20 từ 24 thành 23; test cạnh tranh có outcome nào?
3. Cho 100 writer đăng ký các learner khác nhau và capacity=100.
4. Tạo reader kiểm tra `validateAll` trên mỗi snapshot.
5. Đo số lần CAS retry bằng counter **chỉ để quan sát**, không gửi side effect nghiệp vụ.
6. Giải thích vì sao copy map và validate toàn dataset là bottleneck tiềm năng.

### 37.4. Bài 4 — Write skew

Hai bác sĩ A/B cùng trực:

```text
A.onCall=true
B.onCall=true
```

Cả hai transaction đọc số người đang trực=2 rồi tắt trạng thái của người riêng mình.

1. Invariant nào bị phá?
2. Vì sao không cần dirty read để xảy ra lỗi?
3. `REPEATABLE READ` của PostgreSQL có phải luôn đủ không?
4. Đề xuất dùng `SERIALIZABLE` và retry.
5. Đề xuất một lock chung/aggregate owner thay thế.

### 37.5. Bài 5 — Transaction ghi danh

Thiết kế transaction thêm enrollment và tăng totals:

1. Đặt `PRIMARY KEY` nào?
2. Khóa gì để hai request không cùng lấy chỗ cuối?
3. Nếu insert duplicate, totals có được tăng không?
4. Nếu rollback, outbox event có tồn tại không?
5. Nếu commit thành công nhưng mất response, retry dùng request ID ra sao?

### 37.6. Bài 6 — Dual write và outbox

Giả sử code:

```text
saveEnrollment(DB)
publishEvent(Queue)
```

Hãy tạo bảng failure windows:

- Trước DB commit.
- Sau DB commit, trước publish.
- Sau publish, trước acknowledgment.
- Khi projector commit nhưng checkpoint chưa update.

Đề xuất outbox và idempotent consumer. Nêu rõ vì sao vẫn có duplicate delivery.

### 37.7. Bài 7 — Checkpoint nhiều partition

Một projection có:

```text
p0 = 120
p1 = 97
p2 = 150
```

1. Có thể gọi “global checkpoint=150” không?
2. Nếu p1 thiếu offset 96 nhưng đã thấy 97, công bố p1=97 được không?
3. Cần vector metadata nào cho một snapshot?
4. Muốn đọc hai projections ở cùng mốc, cần thêm năng lực gì?
5. Vì sao timestamp vật lý chưa đủ?

### 37.8. Bài 8 — Read-your-writes

Client đăng ký thành công và nhận:

```json
{"courseId":10,"committedVersion":43}
```

Ngay sau đó dashboard cache còn version 41.

1. Nếu API hứa read-your-writes, có được trả version 41 không?
2. Có thể chờ projection đến version 43 trong timeout không?
3. Nếu hết thời gian, nên fallback, báo chưa cập nhật hay trả stale theo contract nào?
4. Nếu version 43 chỉ thuộc aggregate course 10, có so được với version kho analytics toàn hệ không?
5. Xây response chứa freshness metadata rõ ràng.

### 37.9. Bài 9 — Export qua pagination

Một báo cáo xuất tất cả enrollments bằng 1.000 rows/trang trong khi writer vẫn cập nhật.

1. Offset pagination có thể lặp/bỏ sót thế nào?
2. Keyset pagination đã đủ đảm bảo snapshot chưa?
3. Đề xuất export snapshot ID hoặc transaction/time-travel query.
4. Tính rủi ro giữ transaction lâu.
5. Nếu có late data correction, “as of” có nghĩa gì?

### 37.10. Bài 10 — SoA và ECS

Một physics read model gồm:

```text
ids[]      long
positionsX[] double
velocitiesX[] double
health[]  int
```

1. Giữ bất biến ID-to-index khi sort/swap-remove.
2. Vì sao publish từng cột riêng có thể tạo snapshot bị trộn?
3. Thiết kế double buffer hoặc immutable chunk.
4. Nếu một worker vẫn giữ pointer/view tới chunk cũ, khi nào có thể reuse?
5. Nếu tính tổng `double` song song, cần thêm contract nào ngoài snapshot atomic?

### 37.11. Bài 11 — Rebuild một read projection

Source event log có đến checkpoint 10.000; projection thiếu vài event và cần rebuild.

1. Chọn snapshot nguồn tại checkpoint nào?
2. Xây staging projection và apply tail ra sao?
3. Kiểm tra đủ contiguous events thế nào?
4. Khi nào publish/cutover?
5. Làm sao tránh đọc một nửa từ projection cũ, một nửa từ mới?
6. Nếu không có historical snapshots, những dữ liệu nào cần replay?

### 37.12. Bài 12 — Đặt consistency SLA

Một hệ có:

```text
50.000 reads/min
2.000 enrollments/min
P95 read mục tiêu < 100 ms
Projection lag mục tiêu < 3 s
Capacity không bao giờ được vượt
```

1. Phần nào cần transaction mạnh?
2. Dashboard có thể dùng eventual projection không?
3. Read-your-writes có cần cho client vừa đăng ký?
4. Metric nào đo snapshot drift?
5. Khi projector dừng 30 giây, API nên thể hiện thế nào?
6. Đề xuất bảng đo throughput, latency, consistency và memory.

## 38. Câu hỏi tự kiểm tra

1. Snapshot nhiều dataset khác đọc riêng từng dataset thế nào?
2. Fractured read có cần dirty read mới xảy ra không?
3. Vì sao một `AtomicReference` cho ba map tốt hơn ba reference riêng?
4. `Map.copyOf` có làm value chứa `int[]` thành immutable không?
5. Snapshot version có tự đảm bảo quyền truy cập dữ liệu không?
6. Write atomicity khác consistent read ở đâu?
7. Database transaction có bao phủ Redis theo mặc định không?
8. MVCC giúp reader có những góc nhìn nào về dữ liệu?
9. PostgreSQL `READ COMMITTED` có một snapshot cố định cho mọi SELECT trong transaction không?
10. PostgreSQL `REPEATABLE READ` có luôn loại bỏ write skew không?
11. `SERIALIZABLE` có thể làm transaction thất bại ra sao?
12. Retry serialization failure phải chạy lại phần nào?
13. Unique constraint có thay toàn bộ idempotency contract không?
14. Vì sao kiểm tra capacity phải diễn ra ở commit boundary có thẩm quyền?
15. Tại sao gửi email bên trong CAS loop là nguy hiểm?
16. CAS thất bại có nên cố commit snapshot cũ không?
17. Projection nhất quán nhưng cũ khác projection mới nhưng bị trộn ra sao?
18. Outbox giải quyết cửa sổ lỗi của dual write thế nào?
19. Outbox có bảo đảm exactly-once delivery không?
20. CDC có tự cấp snapshot nhất quán giữa mọi consumer không?
21. Checkpoint contiguous prefix khác offset cao nhất đã nhìn thấy thế nào?
22. Vì sao các partitions không có một thứ tự toàn cục miễn phí?
23. Snapshot timestamp vật lý có chứng minh causal consistency không?
24. Tại sao `asOf` cần ghi rõ commit time hay valid time?
25. Read-your-writes yêu cầu gì khi dashboard cache chậm?
26. Keyset pagination có tự đóng băng danh sách không?
27. Saga có cùng atomicity với database transaction không?
28. Rebuild projection cần cutover như thế nào?
29. SoA có làm bất biến các cột tự động không?
30. ECS cached slot có hợp lệ sau swap-remove không?
31. Floating-point reduction có thể khác bitwise trên hai snapshot đều hợp lệ không?
32. Một bài benchmark consistency phải đo những gì ngoài CPU throughput?
33. Một báo cáo ghép nhiều nguồn có cần biết provenance/checkpoint không?
34. Khi nào nên bỏ read model để query source of truth?
35. Vì sao consistency contract phải dẫn dắt quyết định layout/batch/SIMD?

## 39. Tổng kết

**Ảnh chụp, giao dịch và tính nhất quán của nhiều tập dữ liệu** là một bài toán về **ranh giới dữ liệu**, không chỉ về tốc độ query. Ba dataset đều đúng riêng lẻ có thể tạo một báo cáo sai khi reader ghép chúng từ những thời điểm khác nhau. Một giao dịch ghi nguyên tử bảo vệ write set, trong khi **snapshot đọc nhất quán** bảo vệ góc nhìn của reader; hai yêu cầu cần được thiết kế cùng nhau.

Trong một JVM, có thể công bố **một aggregate snapshot bất biến** qua `AtomicReference` và đọc nó bằng một handle duy nhất. Trong database, dùng transaction/isolation/constraints phù hợp; nhận diện write skew và xử lý serialization failure. Khi các tập dữ liệu thuộc nhiều service hoặc projection, cần **outbox/CDC, idempotency, ordering, checkpoint, replay, freshness và cutover** thay vì giả định có một transaction toàn hệ miễn phí.

Theo tư duy **Data Oriented Programming**, hãy phát biểu invariant, nguồn sự thật, phiên bản, quyền sở hữu mutation và mức nhất quán trước khi tối ưu. SoA, ECS, batching và SIMD có thể giảm chi phí truy cập/tính toán, nhưng chúng **không thay thế atomicity, snapshot boundaries hay quyền truy cập hợp lệ**. Một hệ tốt không chỉ trả lời nhanh: nó phải nói rõ **các con số thuộc cùng trạng thái nào, đã được commit ở đâu, mới đến mức nào và khi gặp lỗi sẽ phục hồi ra sao**.
