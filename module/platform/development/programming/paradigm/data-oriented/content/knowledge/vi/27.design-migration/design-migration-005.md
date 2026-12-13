# Chuyển đồ thị đối tượng sang tập bản ghi có định danh

Một ứng dụng quản lý khóa học bắt đầu bằng các object Java liên kết trực tiếp với nhau:

```text
Course("DOP")
  ├── lessons[0] -> Lesson("Biểu diễn dữ liệu")
  ├── lessons[1] -> Lesson("Chuẩn hóa")
  └── lessons[2] -> Lesson("Xử lý theo lô")
                        |
                        └── prerequisites -> Lesson("Chuẩn hóa")

Lesson("Chuẩn hóa").course --------> Course("DOP")
Learner("An").enrollments[0].course -> Course("DOP")
Enrollment.learner ----------------> Learner("An")
```

Đây là **đồ thị đối tượng** (*object graph*): một object có thể giữ tham chiếu đến object khác, có thể có đường đi vòng về chính nó, và nhiều nơi có thể trỏ đến **cùng một instance**. Cách biểu diễn này rất thuận tiện khi lập trình hướng đối tượng, nhưng dần xuất hiện các vấn đề:

- Ranh giới dữ liệu không rõ: truyền một `Course` có vô tình mang theo toàn bộ `Learner` hay không?
- Serialize object graph ra JSON có thể gặp vòng tham chiếu hoặc lặp dữ liệu.
- Thay đổi một object có thể tác động nhiều nơi qua alias mà người đọc không thấy.
- Khó tách phần dữ liệu thường đọc khỏi phần ít dùng.
- Khó quét hàng triệu entity theo cách truy cập tuần tự, tận dụng locality, batch hoặc SIMD.
- Khó kiểm tra một snapshot bất biến khi các object đang bị mutate.
- Dữ liệu bị trói vào class layout, identity trong JVM và vòng đời của process.

Trong **Data Oriented Programming (DOP)**, một lựa chọn là chuyển sang các **tập bản ghi có định danh** (*ID-keyed record sets*). Mỗi entity được biểu diễn bằng một bản ghi dữ liệu, quan hệ được biểu diễn bằng **ID** hoặc một bảng cạnh; thuật toán truy cập dữ liệu theo khóa thay vì đi qua các reference mutable.

```text
courses:
  10 -> CourseRow(10, "DOP")

lessons:
  100 -> LessonRow(100, courseId=10, position=0, ...)
  101 -> LessonRow(101, courseId=10, position=1, ...)
  102 -> LessonRow(102, courseId=10, position=2, ...)

prerequisite edges:
  102 -> 101

learners:
  20 -> LearnerRow(20, "An")

enrollments:
  900 -> EnrollmentRow(900, learnerId=20, courseId=10, ...)
```

Bài thuộc chương **Chuyển đổi thiết kế** của module **DATA_ORIENTED_PROGRAMMING**. Chúng ta sẽ xây quy trình chuyển đổi an toàn, phân biệt **identity** với **giá trị**, xử lý alias/cycle, dữ liệu thiếu, thứ tự, constraint, version và rollout; sau đó viết chương trình **Java 17 có thể chạy độc lập** minh họa một phép chuyển đổi dữ liệu không mutate nguồn.

Mục tiêu không phải xóa mọi object khỏi Java hay tự động thay database bằng `Map`. Mục tiêu là **làm rõ quan hệ và quyền sở hữu**, để chọn representation phù hợp với truy vấn, cập nhật và hiệu năng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **object identity**, **logical entity identity** và **value equality**.
2. Nhận diện alias, vòng tham chiếu, cạnh có hướng, nhiều-nhiều và cây con trong object graph.
3. Chọn **ID ổn định có miền định danh rõ ràng** cho các entity và quan hệ.
4. Thiết kế record bất biến, bảng chính theo ID và foreign-key references thay vì pointer trực tiếp.
5. Chuyển mối quan hệ một-nhiều, nhiều-nhiều, có thứ tự và tự tham chiếu sang dữ liệu tường minh.
6. Không đánh mất thông tin về **thứ tự**, **sự thiếu vắng**, **kiểu biến thể**, **phiên bản** hoặc **chia sẻ tham chiếu**.
7. Thực hiện migration **hai lượt hoặc nhiều pha**: thu thập entity trước, liên kết/validate sau.
8. Chặn duplicate ID, dangling reference, sai ownership, duplicate edge và cycle bất hợp lệ.
9. Viết Java 17 dùng `IdentityHashMap`, `record`, `Map.copyOf`, `List.copyOf` và validation xuyên bảng.
10. Phân biệt **record set trong RAM** với durable database transaction, read model và event log.
11. Chọn cách cập nhật snapshot, index dẫn xuất và boundary mutation sau migration.
12. Lập kế hoạch strangler migration, backfill, dual-read/shadow-compare, cutover và rollback.
13. Đo chi phí truy vấn/commit, tính cục bộ, memory pressure và tác động tới SoA/ECS/batch/SIMD.
14. Kiểm thử tính toàn vẹn và tương đương ngữ nghĩa, không chỉ đếm số object.

## 2. Vì sao đồ thị object khó chuyển trực tiếp sang dữ liệu phẳng?

Trong Java, một tham chiếu là cách truy cập đến **một object trong JVM**. Nó không phải foreign key bền vững, không phải URI toàn cục và không tự có ý nghĩa sau khi process restart.

Ví dụ:

```java
final class LegacyLesson {
    long id;
    String title;
    LegacyCourse course;
    List<LegacyLesson> prerequisites;
}
```

Nếu hai biến tham chiếu cùng một `LegacyLesson`, chúng có thể cập nhật **cùng instance**:

```java
LegacyLesson a = someLesson;
LegacyLesson b = someLesson;

System.out.println(a == b); // true
```

Khi tạo hai record độc lập từ `a` và `b` mà không có ID mapping, chương trình có thể vô tình nhân đôi một entity logic.

### 2.1. Các hiện tượng phải phân loại

| Hiện tượng | Ví dụ | Nguy cơ nếu chuyển sai |
| --- | --- | --- |
| Shared reference / alias | Hai enrollment trỏ cùng `Course` | Sinh hai course records |
| Back-reference | `Lesson.course -> Course` | Serialize vòng lặp vô hạn |
| Graph cycle | A prerequisite B, B prerequisite A | Thuật toán topo bị kẹt |
| Many-to-one | Nhiều lesson thuộc một course | Nhân bản course cho mỗi lesson |
| Many-to-many | Learners tham gia nhiều courses | Mất thuộc tính của enrollment |
| Ordered edges | `course.lessons[0..N]` | Thứ tự bài học bị mất |
| Optional reference | `mentor == null` | Biến null thành ID giả |
| Polymorphism | `QuizLesson`/`VideoLesson` | Mất discriminator/field |
| Identity collision | Hai object khác nhau cùng legacy ID | Gộp nhầm entity |
| Hidden mutation | Cập nhật `Course.title` qua alias | Record snapshot cũ thay đổi |

**Phải hiểu ý nghĩa của từng cạnh**. Không phải mọi cycle trong object graph đều là lỗi: `Course -> Lesson -> Course` có thể chỉ là back-reference. Nhưng `Lesson A -> prerequisite B -> prerequisite A` có thể vi phạm luật học theo thứ tự.

## 3. Identity không đồng nghĩa equality

Ba khái niệm:

**Object identity:** trong một JVM, `a == b` kiểm tra hai reference có trỏ đến cùng instance hay không.

**Value equality:** `a.equals(b)` kiểm tra sự bằng nhau theo implementation của kiểu dữ liệu. Hai record cùng fields thường bằng nhau theo giá trị.

**Logical entity identity:** một ID do miền nghiệp vụ định nghĩa, ví dụ course ID 10. Hai object snapshot khác nhau có thể đại diện **cùng một course qua hai phiên bản**.

Ví dụ:

```java
record CourseRow(long id, String title) {}

CourseRow a = new CourseRow(10, "DOP");
CourseRow b = new CourseRow(10, "DOP");
CourseRow c = new CourseRow(10, "DOP - new");

System.out.println(a == b);      // false
System.out.println(a.equals(b)); // true
System.out.println(a.id() == c.id()); // true
```

`a` và `c` khác nội dung nhưng cùng logical identity `10`. **Không được dùng `equals` của toàn row để định nghĩa “cùng entity”**, đặc biệt trong các phép upsert/versioning.

### 3.1. Vì sao không dùng `System.identityHashCode` làm ID?

`System.identityHashCode(obj)` là một mã băm identity trong phạm vi runtime, **không bảo đảm duy nhất và không bền qua restart**. Nó không thích hợp làm khóa chính cho database hoặc event stream.

Tương tự, `obj.hashCode()`, memory address, vị trí trong array, hoặc index traversal DFS không tự là định danh bền vững.

Nếu legacy object chưa có ID ổn định, cần chiến lược cấp ID rõ ràng và **lưu ánh xạ legacy identity → persistent ID** trước khi cutover.

### 3.2. ID trong các miền khác nhau

Có thể có:

```text
CourseId=10
LessonId=10
LearnerId=10
```

Đây là ba ID hợp lệ nếu dùng **namespace theo loại**:

```text
courses[10]
lessons[10]
learners[10]
```

Đừng ghép chúng trong một `Map<Long,Object>` chung mà không có discriminator hoặc typed ID. Nếu dùng toàn cục, phải thiết kế namespace và uniqueness trên miền chung.

### 3.3. ID và version là hai trục

Một entity có thể có:

```text
Course(id=10, version=1, title="DOP")
Course(id=10, version=2, title="DOP nâng cao")
```

`id` giữ identity logic; `version` xác định snapshot/thời điểm cập nhật. Không tạo ID mới cho mọi lần chỉnh tiêu đề nếu nghiệp vụ coi đây vẫn là cùng course.

## 4. Khởi đầu bằng hợp đồng dữ liệu, không phải thao tác copy

Trước khi viết converter, liệt kê:

- Entity nào có đời sống riêng?
- Dữ liệu nào chỉ là **value** nằm trong một entity?
- Quan hệ nào thuộc quyền sở hữu của ai?
- Cạnh nào có thứ tự?
- Cạnh nào optional?
- Một entity có được dùng chung ở nhiều nơi không?
- Có cho phép cycle không? Nếu có, cycle nào?
- ID nào đã bền và ID nào phải tạo mới?
- Những ràng buộc xuyên entity nào bắt buộc?
- Trường nào thay đổi thường xuyên, trường nào hiếm?
- Cần query nào sau migration?
- Có cần đọc dữ liệu cũ trong quá trình chuyển đổi không?

### 4.1. Phân biệt entity và value object

Ví dụ:

```text
Course:    entity có ID
Lesson:    entity có ID
Learner:   entity có ID
Enrollment: entity/edge có identity hoặc composite key

Title:     value
Duration:  value
Money:     value gồm currency+amount
Coordinates: value
```

Không bắt buộc mỗi value object đều có ID. Một `Duration(minutes=30)` không cần bảng riêng nếu không có shared lifecycle hoặc query/normalization bắt buộc.

**Tối ưu sang record set không có nghĩa atomize mọi primitive thành một row.**

### 4.2. Phân biệt composition và reference

`Course.lessons` có thể mang ý nghĩa:

- Course **sở hữu** lesson và quyết định vòng đời của lesson.
- Lesson tồn tại độc lập rồi được course **tham chiếu**.
- Course và lesson liên kết qua bảng membership có version/order.

Mỗi lựa chọn dẫn tới cascade deletion, referential integrity và query khác nhau. Không copy pointer thành ID rồi mặc định biết lifecycle.

## 5. Chọn representation cho ba loại quan hệ

### 5.1. Một-nhiều

Đồ thị:

```text
Course 10
  -> Lesson 100
  -> Lesson 101
```

Một lựa chọn chuẩn hóa:

```text
courses:
  10 -> {title: "DOP"}

lessons:
  100 -> {courseId:10, position:0, title:"Dữ liệu"}
  101 -> {courseId:10, position:1, title:"Chuẩn hóa"}
```

Trong cách này, `courseId` trên lesson là **nguồn quan hệ sở hữu**. Danh sách lesson của course có thể được tạo bằng index/truy vấn. Không cần lưu thêm `course.lessonIds` nếu nó chỉ trùng thông tin và tạo hai nơi phải cập nhật.

### 5.2. Nhiều-nhiều có thuộc tính

Đồ thị:

```text
Learner 20 -> Course 10
Learner 21 -> Course 10
Learner 20 -> Course 30
```

Enrollment có `completedUnits`, `createdAt`, `status`:

```text
enrollments:
  900 -> {learnerId:20, courseId:10, completedUnits:1}
  901 -> {learnerId:21, courseId:10, completedUnits:0}
  902 -> {learnerId:20, courseId:30, completedUnits:4}
```

Vì quan hệ mang **dữ liệu riêng**, nó là một bản ghi tường minh thay vì một `Set<Long>` đơn giản.

Nếu chính sách “mỗi learner chỉ ghi danh một lần cho mỗi course”, có thể dùng unique `(learnerId, courseId)` hoặc composite key. Một `enrollmentId` riêng hữu ích nếu bản ghi có lifecycle, event history hoặc các hệ khác cần tham chiếu.

### 5.3. Tự tham chiếu và nhiều cạnh

Điều kiện tiên quyết:

```text
Lesson 102 requires Lesson 101
Lesson 102 requires Lesson 100
```

Có thể biểu diễn bằng:

```text
LessonRow(102, ..., prerequisiteIds=[101,100])
```

hoặc bảng cạnh:

```text
prerequisite_edges:
  (lessonId=102, prerequisiteId=101)
  (lessonId=102, prerequisiteId=100)
```

Với lượng cạnh lớn, truy vấn theo chiều ngược hoặc cập nhật cạnh độc lập, một **edge table** thường rõ hơn. Với vài ID cố định trong một immutable row, `List<Long>` có thể đơn giản và đủ tốt.

**Đừng chọn layout trước khi biết query và mutation pattern.**

## 6. Thứ tự không tự nằm trong ID

Một `List<Lesson>` có thứ tự hiển thị:

```text
0: Khái niệm
1: Chuẩn hóa
2: Batch
```

Khi chuyển thành:

```text
Map<Long, LessonRow>
```

thứ tự iteration của `HashMap` hoặc `Map.copyOf` **không được hứa** tương đương thứ tự lesson cũ.

Lưu dữ liệu thứ tự:

```text
LessonRow(id=100, courseId=10, position=0)
LessonRow(id=101, courseId=10, position=1)
LessonRow(id=102, courseId=10, position=2)
```

Rồi query:

```text
SELECT lessons WHERE courseId=10
ORDER BY position, id
```

### 6.1. Những bất biến về position

Tùy miền:

- Mỗi course có position từ `0` đến `N-1`, liên tục.
- Một course không có hai lesson ở cùng position.
- Khi reorder, các position phải được cập nhật như một đơn vị logic.
- Position không phải stable entity ID; reorder không được tạo entity mới.

Có hệ dùng `sortKey` phân số để chèn giữa hai item; lúc đó không nhất thiết cần contiguous integers, nhưng cần quy tắc unique/ordering/rebalance rõ.

### 6.2. Quan hệ không có thứ tự thì đừng bịa thứ tự

Một `Set<Prerequisite>` có thể không hứa thứ tự. Nếu cần output deterministic, sort các prerequisite IDs theo quy tắc hiển thị/canonicalization. Không tuyên bố đó là thứ tự nghiệp vụ vốn tồn tại trong legacy graph.

## 7. Null, missing, unknown và default

Trong object graph:

```java
lesson.mentor == null
```

có thể nghĩa:

1. Không có mentor.
2. Chưa load mentor (lazy).
3. Mentor đã bị xóa nhưng reference chưa làm sạch.
4. Dữ liệu hỏng.

Bốn trường hợp cần **hợp đồng khác nhau**.

Một representation có thể dùng:

```text
mentorId: Optional<Long>
```

hoặc một sum type:

```text
MentorRef =
    Unassigned
  | Assigned(mentorId)
  | NotLoaded
  | InvalidLegacyReference(reason)
```

Không tự chuyển mọi null sang `0` nếu ID `0` có thể mang nghĩa khác hoặc không có quy tắc.

### 7.1. Không tự biến dữ liệu hỏng thành default hợp lệ

Ví dụ lesson có `course == null` nhưng thuộc một course bắt buộc. Nếu converter tự gán `courseId=1` để không bị lỗi, nó đã thay đổi dữ liệu nghiệp vụ.

Chọn policy rõ:

- Reject toàn batch.
- Quarantine item và ghi lý do.
- Repair theo quy tắc migration đã phê duyệt, có audit.
- Preserve raw legacy state để điều tra.

**Một converter tốt không âm thầm bịa quan hệ.**

## 8. Vòng tham chiếu: phải tách graph shape và business rule

Graph:

```text
Course -> Lesson -> Course
```

là một cycle của các pointer, nhưng có thể là biểu diễn hai chiều của quan hệ sở hữu **hoàn toàn hợp lệ**.

Graph:

```text
Lesson A -> prerequisite B
Lesson B -> prerequisite A
```

có thể là một **chu trình điều kiện tiên quyết bất hợp lệ** vì không lesson nào được bắt đầu trước.

### 8.1. Hai loại validation

**Structural validation:**

- Mọi foreign key trỏ tới record tồn tại.
- Không duplicate ID cho hai legacy object khác nhau.
- Parent/child ownership phù hợp.
- Không duplicate relation nếu hợp đồng là set.

**Semantic validation:**

- Không có prerequisite cycle.
- Prerequisite thuộc cùng course nếu là policy.
- Enrollment progress không vượt số lesson.
- Course capacity không âm.
- Quy tắc access/authorization phù hợp.

Đừng gộp hai khái niệm. Một self-reference có thể hợp lệ trong social graph nhưng sai trong DAG prerequisite.

### 8.2. Khử cycle bằng identity mapping, không recursion mù

Converter kiểu:

```java
CourseRow convert(Course course) {
    return new CourseRow(
        convertAll(course.lessons)
    );
}

LessonRow convert(Lesson lesson) {
    return new LessonRow(
        convert(lesson.course)
    );
}
```

có thể gọi qua lại vô hạn. Cách an toàn hơn là **tạo ID cho các node trước**, rồi tạo record chứa các ID đó, không cần expand object lồng nhau.

## 9. Migration hai lượt và nhiều pha

Một thuật toán đồ thị phổ biến:

**Lượt 1 — Discover/register nodes**

```text
Legacy object --identity registry--> stable ID
```

- Đi qua entry points đã định nghĩa.
- Ghi nhận object đã thấy bằng `IdentityHashMap` hoặc cấu trúc theo identity.
- Kiểm tra ID không trùng giữa hai object khác nhau trong cùng namespace.
- Ghi rõ mapping nếu phải cấp ID mới.
- Không mở rộng vô hạn qua back-reference không thuộc root boundary.

**Lượt 2 — Materialize records/edges**

```text
Course object -> CourseRow
Lesson object -> LessonRow(courseId, position)
Enrollment object -> EnrollmentRow(learnerId, courseId)
```

- Chuyển các reference thành ID.
- Không nhét object gốc vào row.
- Sao chép dữ liệu mutable cần bảo toàn.
- Ghi đúng thứ tự quan hệ.

**Lượt 3 — Validate graph**

- Tất cả ID được tham chiếu tồn tại.
- Ownership/positions/uniqueness đúng.
- Quan hệ nghiệp vụ phù hợp.
- Không có cycle nếu yêu cầu DAG.
- Có dữ liệu đầu vào nào bị rơi khỏi snapshot không?

**Lượt 4 — Publish**

Chỉ công bố một **snapshot hoàn chỉnh** hoặc commit một transaction thích hợp. Nếu validation thất bại, không để một nửa record set thành phiên bản chính thức.

### 9.1. Vì sao cần giải quyết tham chiếu sau khi collect?

Một lesson có thể trỏ đến prerequisite **xuất hiện phía sau trong list**. Nếu converter yêu cầu prerequisite đã có row tại thời điểm xử lý lesson đầu tiên, nó sẽ tạo lỗi giả.

Thu thập identity/IDs trước, rồi xác minh các cạnh sau giúp hỗ trợ **forward references** mà không cần dựa vào thứ tự input.

### 9.2. Closed-world và open-world

Converter phải định nghĩa **tập nguồn hợp lệ**.

**Closed-world snapshot:**

```text
Đầu vào = danh sách courses và learners,
         toàn bộ lessons nằm trong courses,
         toàn bộ enrollments nằm trong learners.
```

Nếu prerequisite trỏ đến lesson ngoài tập đầu vào, báo dangling reference.

**Open-world references:** một prerequisite có thể trỏ đến lesson nằm ở database khác. Khi đó record có thể giữ external key, nhưng phải có hợp đồng resolution, availability, tenant boundary và consistency. Không tự coi external key là một node thiếu cần tạo mới.

## 10. Tính bất biến của bản ghi và các collections

`record` Java 17 giúp mô tả dữ liệu nhưng **không tự làm bất biến sâu** mọi thành phần.

```java
record WrongRow(long id, List<Long> links) {}
```

Nếu giữ trực tiếp mutable `ArrayList`, caller có thể sửa list sau khi publish.

Đúng hơn:

```java
record LessonRow(
        long id,
        long courseId,
        int position,
        String title,
        List<Long> prerequisiteIds
) {
    LessonRow {
        prerequisiteIds = List.copyOf(
                prerequisiteIds
        );
    }
}
```

Trong ví dụ, `Long` và `String` là immutable; danh sách được copy để không phụ thuộc alias mutable từ đầu vào.

### 10.1. `Map.copyOf` cũng là shallow copy

Nếu:

```java
Map<Long, double[]> columns;
```

thì `Map.copyOf(columns)` không clone các `double[]`. Để giữ snapshot:

- Dùng value records bất biến và immutable subcollections.
- Hoặc defensive copy arrays.
- Hoặc một ownership/borrow protocol có lifetime rõ ràng.

**Data-oriented không có nghĩa chia sẻ mutable arrays không hợp đồng.**

### 10.2. Record không đồng nghĩa database row

Một `record LessonRow` trong Java là một **value data carrier**. Nó không tự có persistence, transaction, index hoặc foreign-key constraint trong database.

Khi triển khai lên SQL/document store, cần định nghĩa schema, uniqueness, isolation và migration tương ứng.

## 11. Chuẩn hóa dữ liệu: tránh hai nguồn sự thật cho cùng quan hệ

Thiết kế dễ drift:

```text
CourseRow:
  lessonIds=[100,101,102]

LessonRow 100:
  courseId=10

LessonRow 101:
  courseId=10

LessonRow 102:
  courseId=10
```

Cả `CourseRow.lessonIds` và `LessonRow.courseId` lưu membership. Nếu một update quên sửa một bên, hai biểu diễn mâu thuẫn.

Một mô hình chuẩn hóa:

```text
CourseRow(id,title)
LessonRow(id,courseId,position,title,...)
```

`lessonsByCourse` được xây như **index dẫn xuất**, không là nguồn dữ liệu độc lập:

```text
lessonsByCourse[10] = [100,101,102]
```

### 11.1. Khi nào denormalization hợp lý?

Nếu dashboard đọc `course.lessonIds` hàng triệu lần, lưu một read projection có thể giảm joins. Nhưng khi ấy cần:

- Owner duy trì.
- Cơ chế rebuild.
- Version/checkpoint.
- Invariant được kiểm tra.
- Chính sách stale/fresh.

Denormalization là **đánh đổi được quản lý**, không phải lý do bỏ validation.

## 12. Định danh bền vững và việc sinh ID mới

Một legacy object có thể chỉ có:

```text
Course("DOP")
```

không có `id`.

Có một số cách cấp ID:

**Lấy từ business key bất biến thật sự:** ví dụ mã khóa học chuẩn duy nhất. Nhưng tiêu đề khóa học thường có thể đổi và không chắc unique.

**Sinh UUID/ULID/surrogate sequence:** cần lưu mapping với object nguồn, external legacy key hoặc một source fingerprint có contract.

**Composite key:** ví dụ `(tenantId, courseExternalCode)` khi tổ hợp này thực sự unique và bền.

### 12.1. Không cấp ID dựa trên thứ tự duyệt nếu cần tái chạy

Nếu lần đầu:

```text
DFS gặp A trước -> id 1
DFS gặp B sau   -> id 2
```

và lần sau thứ tự root khác, kết quả:

```text
B -> id 1
A -> id 2
```

Hệ có thể gộp sai dữ liệu sau retry/replay.

Nếu phải cấp mới, lưu:

```text
legacySourceKey -> stableNewId
```

trong một mapping store có uniqueness/idempotency và transaction. Không chỉ giữ `IdentityHashMap` trong JVM rồi coi migration qua restart đã an toàn.

### 12.2. Tenant scope và external IDs

Một `CourseId=10` của tenant A không được va chạm với `CourseId=10` của tenant B nếu schema lưu chung.

Có thể dùng composite key:

```text
CourseKey(tenantId,courseId)
```

hoặc một ID toàn cục có uniqueness/authorization contract.

**Không bỏ tenantId khi chuyển graph sang rows** chỉ vì các object trước đây đã được giữ tách theo tenant trong memory.

## 13. Chọn index theo truy vấn cần phục vụ

Với:

```text
courses:      Map<CourseId, CourseRow>
lessons:      Map<LessonId, LessonRow>
learners:     Map<LearnerId, LearnerRow>
enrollments:  Map<EnrollmentId, EnrollmentRow>
```

Truy vấn point lookup theo ID thường thuận lợi:

```java
LessonRow lesson = snapshot.lessons().get(id);
```

Nhưng để lấy mọi lessons của course, nếu quét toàn bộ map:

```text
scan all lessons -> filter courseId=10 -> sort position
```

chi phí có thể là \(O(N)\) cho scan cộng với sort các kết quả.

Một index dẫn xuất:

```text
lessonsByCourse:
  10 -> [100,101,102]
  30 -> [200,201]
```

giúp truy cập nhóm nhanh hơn. Nhưng index cần xây từ **cùng snapshot** và công bố cùng version với rows, nếu không sẽ gây dangling/stale references.

### 13.1. Bảng chỉ mục đề xuất

| Truy vấn | Khóa/index hữu ích | Đánh đổi |
| --- | --- | --- |
| Lesson theo ID | `lessonsById` | Memory hashmap |
| Lessons theo course/order | `(courseId,position)` | Update/reorder có chi phí |
| Enrollment theo learner | `(learnerId,courseId)` | Duplicate/composite key policy |
| Enrollment theo course | `(courseId,learnerId)` | Index thứ hai |
| Dependents của prerequisite | `(prerequisiteId,lessonId)` | Inverse edge index |
| Truy vấn full text title | Search index | Eventual consistency/version |
| Quét hot field hàng loạt | SoA columns | ID/slot mapping và data copy |

Không tạo mọi index từ đầu chỉ vì có thể; đo query workload và chi phí update/retention.

## 14. Khi chuyển đổi, tách dữ liệu và hành vi

Trong object graph, object có thể chứa behavior:

```java
course.enroll(learner);
learner.complete(lesson);
lesson.unlock();
```

Một record set chỉ chứa dữ liệu:

```text
CourseRow
LessonRow
LearnerRow
EnrollmentRow
```

Các thuật toán/command handlers trở thành chức năng riêng:

```text
validateEnrollment(command, snapshot)
applyEnrollment(command, snapshot) -> newSnapshot
calculateProgress(enrollment, lessons) -> result
selectAvailableLessons(learnerId, snapshot) -> IDs
```

### 14.1. Không mất invariant khi tách method

Nếu `course.enroll` trước đây giữ invariant sức chứa bằng lock nội bộ, việc chuyển thành:

```java
Map<Id,EnrollmentRow> rows;
rows.put(id, new EnrollmentRow(...));
```

không tự bảo vệ concurrency. Invariant phải được đưa vào **owner của mutation** và transaction/CAS boundary phù hợp.

### 14.2. Pure transformation không thay persistence

Một hàm:

```text
Snapshot S -> Command C -> Snapshot S'
```

có thể dễ test. Nhưng nếu cần lưu durable qua restart, còn cần:

- Transaction.
- Version/conflict detection.
- Serialization/schema migration.
- Commit acknowledgment/idempotency.
- Outbox cho side effects.

Tách behavior khỏi dữ liệu làm boundary rõ hơn, không thay mọi cơ chế lưu trữ.

## 15. Kiến trúc ví dụ Java 17

Ta chọn một graph legacy tối giản nhưng đủ các tình huống quan trọng:

```text
LegacyCourse 10
  lessons: LegacyLesson 100, LegacyLesson 101
      each lesson.course -> Course 10
      lesson 101.prerequisites -> Lesson 100

LegacyLearner 20
  enrollments: LegacyEnrollment 900
      enrollment.learner -> Learner 20
      enrollment.course -> Course 10
```

Sau chuyển đổi:

```text
CourseRow(10,"DOP")
LessonRow(100,10,position=0,"Dữ liệu",[])
LessonRow(101,10,position=1,"Chuẩn hóa",[100])
LearnerRow(20,"An")
EnrollmentRow(900,20,10,completedUnits=1)
```

**Bất biến của ví dụ:**

1. ID dương và duy nhất **trong từng tập record**.
2. Cùng ID nhưng hai legacy objects khác identity là conflict.
3. `Lesson.course` phải đúng identity của course sở hữu trong danh sách nguồn.
4. Position của lessons trong mỗi course phải liên tục `0..N-1`.
5. Mọi prerequisite phải tồn tại, khác chính nó và thuộc cùng course.
6. Prerequisite graph phải là DAG (không cycle).
7. Enrollment phải trỏ tới learner/course tồn tại; không duplicate `(learnerId,courseId)`.
8. `completedUnits` nằm trong `0..numberOfLessons` của course.
9. Snapshot chỉ chứa immutable records/collections; không giữ reference tới legacy graph.
10. Danh sách lesson được query theo position, không theo iteration order của `Map`.

**Phạm vi:** ví dụ single-JVM in-memory; không có transaction database hoặc quản lý ID xuyên restart. Một số ràng buộc là **chính sách minh họa**, không phải DOP bắt buộc mọi ứng dụng áp dụng.

## 16. Java 17: chuyển object graph thành record sets có ID

Chương trình **`ObjectGraphToRecordsDemo.java`** dùng một tập legacy objects có các **back-reference tạo cycle ở mức pointer**. Nó xuất:

```text
Snapshot {
  courses:     Map<Long, CourseRow>
  lessons:     Map<Long, LessonRow>
  learners:    Map<Long, LearnerRow>
  enrollments: Map<Long, EnrollmentRow>
}
```

Dữ liệu đầu vào phải là **một graph ổn định trong suốt quá trình conversion**. Nếu thread khác còn sửa `lessons` hoặc `enrollments`, cần khóa, snapshot nguồn hoặc một protocol version/retry. Chương trình không tự cung cấp consistent cut của object graph đang được cập nhật đồng thời.

Nó dùng:

- `IdentityHashMap` để theo dõi **cùng Java instance** và gắn ID đã có.
- `Map<Long,T>` để phát hiện **hai instance khác nhau cùng ID**.
- Foreign keys `courseId`, `learnerId`, `prerequisiteIds`.
- `LessonRow.position` để giữ thứ tự bài trong course.
- `record`, `Map.copyOf`, `List.copyOf` để kết quả không phụ thuộc mutable legacy lists.
- Một bước validation toàn snapshot sau khi materialize.
- Kahn topological traversal để phát hiện **prerequisite cycles** mà không cần recursion.
- Các ca lỗi nhằm chứng minh converter **từ chối input hỏng** thay vì tự sửa ngầm.

### 16.1. Chương trình đầy đủ

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ObjectGraphToRecordsDemo {
    private ObjectGraphToRecordsDemo() {}

    // Legacy object graph: mutable references.
    static final class LegacyCourse {
        final long id;
        String title;
        final List<LegacyLesson> lessons =
                new ArrayList<>();

        LegacyCourse(long id, String title) {
            this.id = id;
            this.title = title;
        }
    }

    static final class LegacyLesson {
        final long id;
        String title;
        LegacyCourse course;
        final List<LegacyLesson> prerequisites =
                new ArrayList<>();

        LegacyLesson(
                long id, String title, LegacyCourse course
        ) {
            this.id = id;
            this.title = title;
            this.course = course;
        }
    }

    static final class LegacyLearner {
        final long id;
        String name;
        final List<LegacyEnrollment> enrollments =
                new ArrayList<>();

        LegacyLearner(long id, String name) {
            this.id = id;
            this.name = name;
        }
    }

    static final class LegacyEnrollment {
        final long id;
        LegacyLearner learner;
        LegacyCourse course;
        int completedUnits;

        LegacyEnrollment(
                long id,
                LegacyLearner learner,
                LegacyCourse course,
                int completedUnits
        ) {
            this.id = id;
            this.learner = learner;
            this.course = course;
            this.completedUnits = completedUnits;
        }
    }

    private static void require(
            boolean condition, String message
    ) {
        if (!condition) {
            throw new IllegalArgumentException(message);
        }
    }

    private static String validName(
            String value, String field
    ) {
        require(
                value != null && !value.isBlank(),
                field + " không được rỗng"
        );
        return value;
    }

    // New representation: immutable values and IDs.
    public record CourseRow(long id, String title) {
        public CourseRow {
            require(id > 0, "Course ID phải dương");
            title = validName(title, "title");
        }
    }

    public record LessonRow(
            long id,
            long courseId,
            int position,
            String title,
            List<Long> prerequisiteIds
    ) {
        public LessonRow {
            require(
                    id > 0 && courseId > 0 && position >= 0,
                    "Lesson ID/position không hợp lệ"
            );
            title = validName(title, "lesson title");
            prerequisiteIds = List.copyOf(
                    Objects.requireNonNull(
                            prerequisiteIds
                    )
            );
        }
    }

    public record LearnerRow(long id, String name) {
        public LearnerRow {
            require(id > 0, "Learner ID phải dương");
            name = validName(name, "learner name");
        }
    }

    public record EnrollmentRow(
            long id,
            long learnerId,
            long courseId,
            int completedUnits
    ) {
        public EnrollmentRow {
            require(
                    id > 0 && learnerId > 0
                            && courseId > 0
                            && completedUnits >= 0,
                    "Enrollment không hợp lệ"
            );
        }
    }

    private record EnrollmentPair(
            long learnerId, long courseId
    ) {}

    public record Snapshot(
            Map<Long, CourseRow> courses,
            Map<Long, LessonRow> lessons,
            Map<Long, LearnerRow> learners,
            Map<Long, EnrollmentRow> enrollments
    ) {
        public Snapshot {
            courses = Map.copyOf(
                    Objects.requireNonNull(courses)
            );
            lessons = Map.copyOf(
                    Objects.requireNonNull(lessons)
            );
            learners = Map.copyOf(
                    Objects.requireNonNull(learners)
            );
            enrollments = Map.copyOf(
                    Objects.requireNonNull(enrollments)
            );

            // Chỉ công bố snapshot đã qua validation.
            validateAll(
                    courses, lessons, learners, enrollments
            );
        }
    }

    // Identity registry cho một loại entity.
    // IdentityHashMap: a == b, không dùng equals().
    private static final class IdentityRegistry<T> {
        private final IdentityHashMap<T, Long> byObject =
                new IdentityHashMap<>();

        private final Map<Long, T> byId = new HashMap<>();

        long bind(T object, long id, String kind) {
            require(object != null, kind + " null");
            require(id > 0, kind + " ID không dương");

            Long previousId = byObject.get(object);
            if (previousId != null) {
                require(
                        previousId.longValue() == id,
                        kind + " object đổi ID"
                );
            }

            T previousObject = byId.get(id);
            if (previousObject != null) {
                require(
                        previousObject == object,
                        kind + " ID trùng giữa 2 objects: "
                                + id
                );
            }

            byObject.put(object, id);
            byId.put(id, object);
            return id;
        }
    }

    public static Snapshot convert(
            List<LegacyCourse> courseRoots,
            List<LegacyLearner> learnerRoots
    ) {
        Objects.requireNonNull(courseRoots);
        Objects.requireNonNull(learnerRoots);

        IdentityRegistry<LegacyCourse> courseIds =
                new IdentityRegistry<>();
        IdentityRegistry<LegacyLesson> lessonIds =
                new IdentityRegistry<>();
        IdentityRegistry<LegacyLearner> learnerIds =
                new IdentityRegistry<>();
        IdentityRegistry<LegacyEnrollment> enrollmentIds =
                new IdentityRegistry<>();

        Map<Long, CourseRow> courses =
                new HashMap<>();
        Map<Long, LessonRow> lessons =
                new HashMap<>();
        Map<Long, LearnerRow> learners =
                new HashMap<>();
        Map<Long, EnrollmentRow> enrollments =
                new HashMap<>();

        // Phase A: register root identities trước.
        for (LegacyCourse course : courseRoots) {
            require(course != null, "Course root null");
            courseIds.bind(
                    course, course.id, "Course"
            );
        }

        for (LegacyLearner learner : learnerRoots) {
            require(learner != null, "Learner root null");
            learnerIds.bind(
                    learner, learner.id, "Learner"
            );
        }

        // Phase B: materialize courses và lessons.
        for (LegacyCourse course : courseRoots) {
            CourseRow row = new CourseRow(
                    course.id, course.title
            );

            CourseRow old = courses.putIfAbsent(
                    course.id, row
            );

            if (old != null) {
                // Cùng instance xuất hiện lặp trong roots
                // được xử lý một lần.
                continue;
            }

            for (int position = 0;
                    position < course.lessons.size();
                    position++) {
                LegacyLesson lesson =
                        course.lessons.get(position);

                require(
                        lesson != null,
                        "Lesson null trong course"
                );
                require(
                        lesson.course == course,
                        "Lesson owner không trùng identity"
                );

                lessonIds.bind(
                        lesson, lesson.id, "Lesson"
                );

                List<Long> prerequisiteIds =
                        new ArrayList<>();

                for (LegacyLesson prerequisite
                        : lesson.prerequisites) {
                    require(
                            prerequisite != null,
                            "Prerequisite null"
                    );

                    // Có thể trỏ đến lesson được gặp
                    // SAU trong courseRoots.
                    lessonIds.bind(
                            prerequisite,
                            prerequisite.id,
                            "Prerequisite lesson"
                    );

                    prerequisiteIds.add(
                            prerequisite.id
                    );
                }

                LessonRow lessonRow = new LessonRow(
                        lesson.id,
                        course.id,
                        position,
                        lesson.title,
                        prerequisiteIds
                );

                require(
                        lessons.putIfAbsent(
                                lesson.id, lessonRow
                        ) == null,
                        "Lesson xuất hiện nhiều lần: "
                                + lesson.id
                );
            }
        }

        // Phase C: materialize learners/enrollments.
        for (LegacyLearner learner : learnerRoots) {
            LearnerRow row = new LearnerRow(
                    learner.id, learner.name
            );

            if (learners.putIfAbsent(
                    learner.id, row
            ) != null) {
                continue;
            }

            for (LegacyEnrollment enrollment
                    : learner.enrollments) {
                require(
                        enrollment != null,
                        "Enrollment null"
                );

                require(
                        enrollment.learner == learner,
                        "Enrollment learner owner sai"
                );

                enrollmentIds.bind(
                        enrollment, enrollment.id,
                        "Enrollment"
                );

                require(
                        enrollment.course != null,
                        "Enrollment course null"
                );

                courseIds.bind(
                        enrollment.course,
                        enrollment.course.id,
                        "Referenced course"
                );

                EnrollmentRow enrollmentRow =
                        new EnrollmentRow(
                                enrollment.id,
                                learner.id,
                                enrollment.course.id,
                                enrollment.completedUnits
                        );

                require(
                        enrollments.putIfAbsent(
                                enrollment.id,
                                enrollmentRow
                        ) == null,
                        "Enrollment ID lặp"
                );
            }
        }

        // Phase D: resolve tất cả edges và kiểm tra
        // constraint sau khi đã thu thập records.
        return new Snapshot(
                courses, lessons,
                learners, enrollments
        );
    }

    private static void validateAll(
            Map<Long, CourseRow> courses,
            Map<Long, LessonRow> lessons,
            Map<Long, LearnerRow> learners,
            Map<Long, EnrollmentRow> enrollments
    ) {
        for (Map.Entry<Long, CourseRow> e
                : courses.entrySet()) {
            require(
                    e.getKey() == e.getValue().id(),
                    "Course map key không khớp ID"
            );
        }

        for (Map.Entry<Long, LearnerRow> e
                : learners.entrySet()) {
            require(
                    e.getKey() == e.getValue().id(),
                    "Learner map key không khớp ID"
            );
        }

        // Mỗi course có positions liên tục 0..N-1.
        Map<Long, Set<Integer>> positions =
                new HashMap<>();

        for (Map.Entry<Long, LessonRow> entry
                : lessons.entrySet()) {
            LessonRow row = entry.getValue();

            require(
                    entry.getKey() == row.id(),
                    "Lesson map key không khớp ID"
            );
            require(
                    courses.containsKey(row.courseId()),
                    "Lesson trỏ tới course không tồn tại"
            );

            boolean uniquePosition =
                    positions.computeIfAbsent(
                            row.courseId(),
                            ignored -> new HashSet<>()
                    ).add(row.position());

            require(
                    uniquePosition,
                    "Trùng position trong course"
            );

            Set<Long> uniquePrerequisites =
                    new HashSet<>();

            for (long prerequisiteId
                    : row.prerequisiteIds()) {
                require(
                        uniquePrerequisites.add(
                                prerequisiteId
                        ),
                        "Duplicate prerequisite"
                );
                require(
                        prerequisiteId != row.id(),
                        "Lesson tự prerequisite"
                );

                LessonRow prerequisite =
                        lessons.get(prerequisiteId);

                require(
                        prerequisite != null,
                        "Dangling prerequisite ID"
                );
                require(
                        prerequisite.courseId()
                                == row.courseId(),
                        "Cross-course prerequisite "
                                + "không được phép"
                );
            }
        }

        for (Map.Entry<Long, Set<Integer>> entry
                : positions.entrySet()) {
            Set<Integer> values = entry.getValue();

            for (int i = 0; i < values.size(); i++) {
                require(
                        values.contains(i),
                        "Position không liên tục"
                );
            }
        }

        // Detect DAG violation bằng Kahn, O(V+E).
        Map<Long, Integer> remainingPrerequisites =
                new HashMap<>();
        Map<Long, List<Long>> dependents =
                new HashMap<>();

        for (LessonRow row : lessons.values()) {
            remainingPrerequisites.put(
                    row.id(),
                    row.prerequisiteIds().size()
            );

            for (long prerequisiteId
                    : row.prerequisiteIds()) {
                dependents.computeIfAbsent(
                        prerequisiteId,
                        ignored -> new ArrayList<>()
                ).add(row.id());
            }
        }

        Deque<Long> ready = new ArrayDeque<>();

        for (Map.Entry<Long, Integer> entry
                : remainingPrerequisites.entrySet()) {
            if (entry.getValue() == 0) {
                ready.addLast(entry.getKey());
            }
        }

        int visited = 0;

        while (!ready.isEmpty()) {
            long completed = ready.removeFirst();
            visited++;

            for (long dependent
                    : dependents.getOrDefault(
                            completed, List.of()
                    )) {
                int next =
                        remainingPrerequisites.get(dependent)
                                - 1;

                remainingPrerequisites.put(
                        dependent, next
                );

                if (next == 0) {
                    ready.addLast(dependent);
                }
            }
        }

        require(
                visited == lessons.size(),
                "Prerequisite graph chứa chu trình"
        );

        Map<Long, Integer> courseLessonCounts =
                new HashMap<>();

        for (LessonRow lesson : lessons.values()) {
            courseLessonCounts.merge(
                    lesson.courseId(),
                    1,
                    Math::addExact
            );
        }

        Set<EnrollmentPair> enrollmentPairs =
                new HashSet<>();

        for (Map.Entry<Long, EnrollmentRow> entry
                : enrollments.entrySet()) {
            EnrollmentRow row = entry.getValue();

            require(
                    entry.getKey() == row.id(),
                    "Enrollment map key không khớp ID"
            );
            require(
                    learners.containsKey(
                            row.learnerId()
                    ),
                    "Enrollment learner không tồn tại"
            );
            require(
                    courses.containsKey(
                            row.courseId()
                    ),
                    "Enrollment course không tồn tại"
            );
            require(
                    enrollmentPairs.add(
                            new EnrollmentPair(
                                    row.learnerId(),
                                    row.courseId()
                            )
                    ),
                    "Trùng learner-course enrollment"
            );
            require(
                    row.completedUnits()
                            <= courseLessonCounts
                                    .getOrDefault(
                                            row.courseId(), 0
                                    ),
                    "Progress vượt số lessons"
            );
        }
    }

    public static List<LessonRow> orderedLessons(
            Snapshot snapshot, long courseId
    ) {
        Objects.requireNonNull(snapshot);
        require(
                snapshot.courses().containsKey(courseId),
                "Không tồn tại course"
        );

        List<LessonRow> result = new ArrayList<>();

        for (LessonRow row
                : snapshot.lessons().values()) {
            if (row.courseId() == courseId) {
                result.add(row);
            }
        }

        result.sort(
                Comparator.comparingInt(
                        LessonRow::position
                ).thenComparingLong(LessonRow::id)
        );

        return List.copyOf(result);
    }

    public static List<EnrollmentRow> enrollmentsFor(
            Snapshot snapshot, long learnerId
    ) {
        Objects.requireNonNull(snapshot);
        require(
                snapshot.learners().containsKey(
                        learnerId
                ),
                "Learner không tồn tại"
        );

        List<EnrollmentRow> result =
                new ArrayList<>();

        for (EnrollmentRow row
                : snapshot.enrollments().values()) {
            if (row.learnerId() == learnerId) {
                result.add(row);
            }
        }

        result.sort(
                Comparator.comparingLong(
                        EnrollmentRow::id
                )
        );

        return List.copyOf(result);
    }

    private static void expectInvalid(
            Runnable operation
    ) {
        boolean rejected = false;

        try {
            operation.run();
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }

        if (!rejected) {
            throw new AssertionError(
                    "Dữ liệu không hợp lệ phải bị từ chối"
            );
        }
    }

    public static void main(String[] args) {
        LegacyCourse course =
                new LegacyCourse(10, "DOP");

        LegacyLesson first =
                new LegacyLesson(
                        100, "Biểu diễn dữ liệu", course
                );
        LegacyLesson second =
                new LegacyLesson(
                        101, "Chuẩn hóa", course
                );

        second.prerequisites.add(first);
        course.lessons.add(first);
        course.lessons.add(second);

        LegacyLearner learner =
                new LegacyLearner(20, "An");

        LegacyEnrollment enrollment =
                new LegacyEnrollment(
                        900, learner, course, 1
                );
        learner.enrollments.add(enrollment);

        // Object graph chứa cycle do back-reference:
        // course -> lesson -> course.
        require(
                course.lessons.get(0).course
                        == course,
                "Legacy back-reference sai"
        );
        require(
                learner.enrollments.get(0).learner
                        == learner,
                "Legacy enrollment back-ref sai"
        );

        Snapshot result = convert(
                List.of(course),
                List.of(learner)
        );

        require(
                result.courses().size() == 1,
                "Course bị nhân đôi"
        );
        require(
                result.lessons().size() == 2
                        && result.enrollments().size() == 1,
                "Số record sai"
        );

        List<LessonRow> ordered =
                orderedLessons(result, 10L);

        require(
                ordered.size() == 2
                        && ordered.get(0).id() == 100L
                        && ordered.get(1).id() == 101L,
                "Thứ tự lesson bị mất"
        );

        require(
                result.lessons().get(101L)
                        .prerequisiteIds()
                        .equals(List.of(100L)),
                "Prererequisite relation bị mất"
        );

        require(
                enrollmentsFor(result, 20L)
                        .get(0).courseId() == 10L,
                "Reference course bị sai"
        );

        // Same logical ID nhưng hai object khác:
        // không được gộp nhầm.
        LegacyCourse duplicate =
                new LegacyCourse(10, "Course khác");

        expectInvalid(() -> convert(
                List.of(course, duplicate),
                List.of(learner)
        ));

        // Ref tới một lesson ngoài mọi course roots.
        LegacyLesson ghost =
                new LegacyLesson(
                        999, "Lesson ma", course
                );
        second.prerequisites.add(ghost);

        expectInvalid(() -> convert(
                List.of(course),
                List.of(learner)
        ));

        second.prerequisites.remove(ghost);

        // Chu trình semantic: first -> second -> first.
        first.prerequisites.add(second);

        expectInvalid(() -> convert(
                List.of(course),
                List.of(learner)
        ));

        first.prerequisites.remove(second);

        // Hai enrollments khác ID nhưng cùng
        // learner-course là vi phạm domain rule.
        LegacyEnrollment duplicatePair =
                new LegacyEnrollment(
                        901, learner, course, 0
                );
        learner.enrollments.add(duplicatePair);

        expectInvalid(() -> convert(
                List.of(course),
                List.of(learner)
        ));

        learner.enrollments.remove(duplicatePair);

        // Chỉnh legacy graph sau conversion không
        // được thay các immutable records đã xuất.
        course.title = "Đã chỉnh sau migration";
        first.title = "Đã chỉnh legacy";

        require(
                result.courses().get(10L).title()
                        .equals("DOP"),
                "Snapshot bị mutate qua legacy alias"
        );

        require(
                result.lessons().get(100L).title()
                        .equals("Biểu diễn dữ liệu"),
                "Lesson row bị mutate qua alias"
        );

        System.out.println(
                "Courses=" + result.courses().size()
                + ", lessons=" + result.lessons().size()
                + ", enrollments="
                + result.enrollments().size()
        );
        System.out.println(
                "Ordered lessons=" + ordered
        );
        System.out.println(
                "Enrollment query="
                        + enrollmentsFor(result, 20L)
        );
        System.out.println(
                "Dangling, duplicate and cycle: rejected"
        );
        System.out.println(
                "Immutable ID-keyed snapshot: passed"
        );
    }
}
```

### 16.2. Cách chạy

```bash
javac ObjectGraphToRecordsDemo.java
java ObjectGraphToRecordsDemo
```

Kết quả dự kiến có dạng:

```text
Courses=1, lessons=2, enrollments=1
Ordered lessons=[LessonRow[...], LessonRow[...]]
Enrollment query=[EnrollmentRow[...]]
Dangling, duplicate and cycle: rejected
Immutable ID-keyed snapshot: passed
```

Các dấu `...` đại diện giá trị được Java `record.toString()` hiển thị; đây là **đầu ra minh họa**, không phải một bản chụp chạy thực tế.

### 16.3. Vì sao dùng `IdentityHashMap`?

Một `HashMap<LegacyCourse,Long>` dùng `equals/hashCode` theo kiểu legacy. Trong một hệ ORM hoặc domain model, `equals` có thể dựa trên ID hoặc fields; hai object khác instance vẫn có thể được xem là bằng nhau.

Migration phải phân biệt:

```text
object X == object Y?
```

với:

```text
object X.id == object Y.id?
```

Do đó:

```text
IdentityHashMap<object, ID>
Map<ID, object>
```

giúp ghi nhận cả hai bất biến:

- **Một object** không được đổi ID trong quá trình migration.
- **Một ID** không được trỏ tới hai object khác nhau khi chính sách snapshot là canonical instance.

Lưu ý: nếu legacy ORM cho phép **hai detached instances biểu diễn cùng entity ID**, quy tắc “hai object cùng ID là conflict” có thể quá chặt. Lúc đó cần canonicalization/merge theo version và provenance, không được tùy tiện chọn bản xuất hiện sau.

### 16.4. Vì sao không xuất `Course` lồng bên trong `LessonRow`?

Đồ thị cũ:

```text
Lesson.course -> Course
```

chuyển thành:

```text
LessonRow.courseId -> CourseRow.id
```

Record không còn liên kết trực tiếp tới mutable `LegacyCourse`. Việc query course của lesson trở thành:

```java
LessonRow lesson = snapshot.lessons().get(101L);

CourseRow course = snapshot.courses().get(
        lesson.courseId()
);
```

Mỗi reference được resolve tại **snapshot** đã chọn. Nếu dùng nhiều snapshots khác version, vẫn có thể tạo báo cáo trộn; API phải giữ một snapshot handle hoặc transaction có scope phù hợp.

### 16.5. Vì sao validate sau khi materialize?

`Lesson 101` có thể tham chiếu `Lesson 100` trước khi `Lesson 100` được duyệt xong. Nếu converter yêu cầu dependency đã tồn tại tại mỗi bước, nó có thể sai với input order hợp lệ.

Sau khi thu thập mọi row, validator mới kiểm tra:

```text
prerequisiteId -> lessons.containsKey(id)
```

Như vậy xử lý được forward reference mà không cần giữ graph pointer trong output.

### 16.6. Vì sao prerequisite cycle bị từ chối nhưng back-reference thì không?

`Course -> Lesson -> Course` là cách legacy mô tả quan hệ sở hữu hai chiều. Khi chuyển thành `LessonRow.courseId`, nó không cần một object cycle trong output.

`Lesson A requires B` và `Lesson B requires A` là **vi phạm business semantics** của ví dụ. Kahn traversal kiểm tra toàn đồ thị prerequisite, không lẫn với back-reference hợp lệ.

### 16.7. Vì sao `List.copyOf` và `Map.copyOf` đủ trong ví dụ này?

Mọi key là `Long`; row values dùng primitive, `String` và `List<Long>` được copy. Không có mutable array hoặc mutable legacy object nằm trong snapshot.

Nếu thêm `byte[]`, `Map<String,Object>` chứa mutable values, `ByteBuffer` hoặc list chứa object có setter, phải xem lại deep immutability và ownership.

### 16.8. Hiệu năng của ví dụ không phải benchmark production

Converter này dùng `HashMap`, `IdentityHashMap`, `ArrayList`, validation toàn snapshot và sort khi query. Độ phức tạp kiểm tra quan hệ/prerequisite là khoảng \(O(V+E)\) nếu bỏ qua các chi tiết hash/map capacity, còn query tất cả lessons của course đang quét toàn map.

Trên dataset lớn cần cân nhắc index và cấp phát trước theo size, hoặc dùng database/query engine/SoA. **Đúng dữ liệu trước; tối ưu traversal sau khi có số đo.**

## 17. Một dạng SQL schema tương ứng

Nếu chuyển record set thành bảng quan hệ, có thể dùng PostgreSQL:

```sql
CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    title TEXT NOT NULL
        CHECK (length(trim(title)) > 0)
);

CREATE TABLE lessons (
    lesson_id BIGINT PRIMARY KEY,
    course_id BIGINT NOT NULL
        REFERENCES courses(course_id),
    position INTEGER NOT NULL
        CHECK (position >= 0),
    title TEXT NOT NULL
        CHECK (length(trim(title)) > 0),
    UNIQUE (course_id, position)
);

CREATE TABLE lesson_prerequisites (
    lesson_id BIGINT NOT NULL
        REFERENCES lessons(lesson_id),
    prerequisite_id BIGINT NOT NULL
        REFERENCES lessons(lesson_id),
    PRIMARY KEY (lesson_id, prerequisite_id),
    CHECK (lesson_id <> prerequisite_id)
);

CREATE TABLE learners (
    learner_id BIGINT PRIMARY KEY,
    name TEXT NOT NULL
        CHECK (length(trim(name)) > 0)
);

CREATE TABLE enrollments (
    enrollment_id BIGINT PRIMARY KEY,
    learner_id BIGINT NOT NULL
        REFERENCES learners(learner_id),
    course_id BIGINT NOT NULL
        REFERENCES courses(course_id),
    completed_units INTEGER NOT NULL
        CHECK (completed_units >= 0),
    UNIQUE (learner_id, course_id)
);

CREATE INDEX lessons_by_course_position
    ON lessons(course_id, position);

CREATE INDEX enrollments_by_course
    ON enrollments(course_id, learner_id);

CREATE INDEX prerequisites_by_target
    ON lesson_prerequisites(
        prerequisite_id, lesson_id
    );
```

**Đây là schema minh họa.** Nó bảo vệ phần lớn referential integrity và uniqueness, nhưng **chưa bảo vệ**:

- Các cạnh prerequisite phải thuộc **cùng course**.
- Prerequisite graph không có cycle.
- `completed_units <= COUNT(lessons của course)`.
- Reorder positions giữ liên tục sau mọi commit.
- Tenant isolation nếu dùng chung database.
- Quy tắc xóa cascade/restrict phù hợp.

Các bất biến này cần transaction, trigger, stored procedure, khóa/quyền sở hữu hoặc một mô hình schema khác, tùy yêu cầu.

### 17.1. `CHECK` không thay toàn bộ graph validation

Một constraint kiểu:

```sql
CHECK (lesson_id <> prerequisite_id)
```

chỉ ngăn **self-edge**, không ngăn cycle dài:

```text
100 -> 101
101 -> 102
102 -> 100
```

Muốn bảo vệ DAG khi concurrent updates, phải đảm bảo việc kiểm tra đường đi và commit cạnh mới được **serialize/transactionally coordinated**; một query trước insert ở isolation yếu có thể mắc race.

### 17.2. Không insert tất cả theo đúng object traversal order

Nếu các bảng có foreign keys, staging/import thường phải theo dependency:

```text
courses + learners
        |
        v
lessons + enrollments
        |
        v
lesson_prerequisites
```

Hoặc dùng cơ chế constraints/transactions phù hợp của database. Không thể insert prerequisite edge tới lesson chưa tồn tại rồi kỳ vọng foreign key tự bỏ qua.

### 17.3. Bảng ánh xạ ID khi legacy chưa có khóa bền

Một cấu trúc có thể là:

```sql
CREATE TABLE migration_id_map (
    source_system TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    legacy_key TEXT NOT NULL,
    new_id BIGINT NOT NULL,
    PRIMARY KEY (
        source_system, entity_type, legacy_key
    ),
    UNIQUE (entity_type, new_id)
);
```

Chỉ dùng schema kiểu này nếu `legacy_key` thật sự ổn định và unique theo phạm vi đã nêu. Nếu không, phải xây cách xác định nguồn khác, có thể dựa trên database primary key hoặc migration provenance.

**Tồn tại bảng mapping không tự làm identity đúng** nếu `legacy_key` được tạo bằng một phép hash không duy nhất.

## 18. Đối chiếu dữ liệu cũ và mới

Một migration không thể kết luận thành công chỉ vì số row bằng số object.

Cần so:

```text
courses:
  số ID distinct
  tiêu đề theo mỗi ID
  số lessons mỗi course

lessons:
  courseId owner
  position/order
  title
  prerequisite ID sets
  DAG/cross-course rules

learners:
  identity và profile cần bảo toàn

enrollments:
  ID
  learnerId/courseId pair
  progress
  không mất/trùng record
```

### 18.1. Canonical comparison

Legacy object graph có thể duyệt theo thứ tự khác record map. Trước khi so:

1. Chuyển mỗi entity thành canonical tuple gồm ID và fields có nghĩa.
2. Sort theo ID.
3. Với quan hệ có thứ tự, so đúng thứ tự/position.
4. Với quan hệ dạng set, sort IDs để so hoặc so theo set semantics.
5. Chuẩn hóa null/optional theo schema đã phê duyệt.
6. Nếu có số thực, định nghĩa bitwise/tolerance.
7. So trực tiếp hoặc hash canonical bytes **kèm chiến lược diff**.

### 18.2. Đừng so cả memory address hoặc `toString()`

`Object.toString()` mặc định có thể chứa identity hash; `HashMap.toString()` không có contract thứ tự để làm canonical bytes. Đây không phải nguồn so sánh nghiệp vụ ổn định.

### 18.3. Phân biệt mất dữ liệu và thay đổi có chủ đích

Ví dụ migration bỏ một field `legacyDebugFlag` vốn chỉ là cache nội bộ. Nếu contract cho phép bỏ, diff không nhất thiết là bug.

Nhưng một quan hệ prerequisite bị mất vì converter lọc null sai là **lỗi migration**. Phải phân loại trường nào được preserve, transform, deprecate hoặc quarantine.

## 19. Mutation sau khi chuyển sang record sets

Với immutable row, cập nhật tiêu đề không sửa tại chỗ:

```java
CourseRow old = snapshot.courses().get(courseId);
CourseRow changed = new CourseRow(
        old.id(), "DOP nâng cao"
);
```

Sau đó tạo/publish snapshot hoặc commit transaction chứa row mới.

### 19.1. Có phải copy toàn bộ map mỗi update không?

Không bắt buộc. Tùy quy mô:

- **Nhỏ/đọc nhiều:** copy-on-write immutable map/snapshot đơn giản.
- **Nhiều entity/ghi nhiều:** persistent collections/chunk copy-on-write.
- **Database:** update một row trong transaction, giữ MVCC/read snapshot.
- **ECS:** update chunk theo phase/ownership rồi publish.
- **Log/event sourcing:** append event, projector cập nhật representation.

DOP không buộc sao chép mọi record của hệ mỗi lần thay một title.

### 19.2. Atomic update khi đổi membership và order

Khi chuyển lesson sang course khác, có thể cần:

```text
Lesson.courseId
Lesson.position
vị trí các lesson khác của course cũ/mới
chỉ mục dẫn xuất
```

được cập nhật theo **một transaction/snapshot boundary**. Nếu cập nhật `courseId` trước rồi position sau, reader có thể thấy duplicate position hoặc thiếu position.

### 19.3. Optimistic concurrency và version

Một row trong database có thể dùng version:

```sql
UPDATE courses
SET title = :new_title,
    version = version + 1
WHERE course_id = :course_id
  AND version = :expected_version;
```

Cần thêm column `version` và schema tương ứng nếu dùng SQL này; đây là **mẫu mở rộng**, không phải câu chạy trực tiếp trên schema minh họa phía trên. Nếu số row cập nhật bằng 0, caller phải xem đó là conflict/missing và retry hoặc trả lỗi theo contract.

Nếu bất biến phụ thuộc nhiều tables, một version của CourseRow **chỉ đủ** khi mọi mutation liên quan đều phối hợp qua cùng version/owner.

## 20. Giới hạn transactional khi dữ liệu được trải rộng

Object graph cũ có thể tồn tại trong một JVM với một lock chung. Sau migration, các record có thể nằm ở:

```text
courses -> SQL
lessons -> SQL
enrollments -> SQL
analytics -> Redis/search index
```

Không còn một lock trong object graph bảo vệ mọi thứ. Cần phân định:

- Nguồn sự thật là gì?
- Transaction chứa những thay đổi nào?
- Projection/cache có freshness policy nào?
- Replay dùng event ID/idempotency nào?
- Reader có cần một consistent snapshot nhiều tập dữ liệu không?

### 20.1. Dual write là một failure window

Ví dụ:

```text
1. Update courses SQL
2. Update search index
```

Crash giữa hai bước làm search index cũ. Đảo thứ tự không tạo atomicity.

Nếu mục tiêu là projection bất đồng bộ, có thể ghi thay đổi nguồn + outbox event **trong cùng SQL transaction**, rồi relay event sau commit. Consumer cần dedup vì publish có thể lặp.

### 20.2. Không nhầm mapping thành exactly-once migration

Một ID mapping table có thể giúp retry không sinh ID khác. Nhưng nếu retry cũng gửi email, cộng counter hoặc tạo index ngoài transaction, còn cần idempotency theo logical operation.

Migration đúng về ID **không đồng nghĩa mọi side effect chỉ xảy ra một lần**.

## 21. Khôi phục object graph có cần thiết không?

Có những thành phần cũ chỉ nhận `LegacyCourse` với pointer đến lessons. Có thể cần **adapter**:

```text
Record snapshot
      |
      v
Rehydrate legacy graph for compatibility
      |
      v
Old API
```

Không nên xây lại mỗi nested object một cách ngây thơ:

```text
mỗi Lesson lại tạo một Course mới
```

vì sẽ mất shared identity.

### 21.1. Rehydrate hai lượt

**Lượt 1:** tạo mỗi object **đúng một instance** theo ID:

```text
courseObjects[id]
lessonObjects[id]
learnerObjects[id]
enrollmentObjects[id]
```

**Lượt 2:** nối reference:

```text
lesson.course = courseObjects[courseId]
lesson.prerequisites = lessonObjects[ids]
enrollment.learner = learnerObjects[learnerId]
enrollment.course = courseObjects[courseId]
```

Giờ mọi reference cùng ID trỏ tới **một canonical instance trong adapter graph**.

### 21.2. Adapter không được làm nguồn mutation không kiểm soát

Nếu old API thay `LegacyCourse.title` trong object đã rehydrate, sự thay đổi này **không tự cập nhật** canonical `CourseRow` trong database/snapshot.

Thiết kế nên:

- Rehydrate read-only DTO nếu có thể.
- Chuyển lệnh mutate của API cũ thành command qua owner mới.
- Hoặc định nghĩa rõ adapter transaction và conflict handling.
- Ghi log/metrics các điểm còn sử dụng graph API để loại bỏ dần.

**Rehydrate phục vụ tương thích**, không phải dựng lại hai nguồn sự thật cùng được sửa tùy ý.

## 22. Chiến lược chuyển đổi thiết kế khi hệ vẫn đang hoạt động

Trong một dự án thật, không nên đổi toàn bộ object graph sang record set trong một commit lớn nếu nhiều API, jobs và downstream consumers còn dựa vào kiểu cũ.

Một lộ trình **mở rộng rồi thu hẹp** (*expand-and-contract*, hay một dạng *strangler migration*):

```text
Giai đoạn 0: Khảo sát graph/invariants
                  |
                  v
Giai đoạn 1: Bổ sung stable IDs + canonical schemas
                  |
                  v
Giai đoạn 2: Backfill records từ snapshot cũ
                  |
                  v
Giai đoạn 3: Shadow read + đối chiếu
                  |
                  v
Giai đoạn 4: Switch một nhóm đọc/ghi theo feature flag
                  |
                  v
Giai đoạn 5: Quan sát + rollback nếu sai
                  |
                  v
Giai đoạn 6: Loại bỏ đường mutate cũ
```

Điều quan trọng là **mỗi giai đoạn có điểm xác nhận và cơ chế quay lại**, không chỉ ghi “đã deploy code mới”.

### 22.1. Giai đoạn 0 — Khảo sát

Thu thập những thứ có thể bị ẩn trong graph API:

- Những loại object/entity và namespace.
- Nơi cấp ID, nơi tự tạo key từ `hashCode` hoặc `toString`.
- Quan hệ một-nhiều, nhiều-nhiều, self-reference.
- Cạnh có thứ tự hay không.
- Lazy loading và ORM proxies.
- Trạng thái nullable/optional.
- Mutation và side effect trong setters/methods.
- Những query nóng, batch workloads và serialization paths.
- Tốc độ thay đổi và kích thước dữ liệu.
- Quy định riêng tư/tenant boundary.

Không có bản đồ này thì một “mapper” chỉ copy những gì nhìn thấy trong test, dễ bỏ qua trường thực sự quan trọng.

### 22.2. Giai đoạn 1 — Định nghĩa canonical ID/schema

Thiết kế:

```text
CourseKey
LessonKey
LearnerKey
EnrollmentKey
```

và rules:

- Unique scope rõ.
- Không tái sử dụng ID đã xóa nếu external reference vẫn có hiệu lực.
- ID mapping bền qua retry/restart.
- `schemaVersion` hoặc migration version ở cấp phù hợp.
- Những field deprecate/migrate phải được mô tả.
- Foreign-key/edge contracts được kiểm tra.

Lúc này hệ vẫn có thể dùng graph cũ để phục vụ ứng dụng, nhưng đã có **hợp đồng record chuẩn** để chuyển đổi.

### 22.3. Giai đoạn 2 — Backfill có checkpoint

Backfill quy mô lớn nên có các batch nhỏ:

```text
chunk 1: courses 1..1000
chunk 2: courses 1001..2000
...
```

Trong mỗi chunk:

1. Đọc source snapshot/consistent version phù hợp.
2. Tìm hoặc cấp ID qua mapping bền.
3. Tạo các records/edges cần thiết.
4. Validate ranh giới nội bộ và đối chiếu.
5. Commit vào staging storage.
6. Ghi checkpoint sau khi commit theo protocol.
7. Retry an toàn nếu crash.

**Điểm cần chú ý:** prerequisite có thể tham chiếu lesson nằm ở chunk khác. Không kết luận dangling ngay khi chunk chưa backfill xong; cần staging + pass resolution toàn bộ, hoặc một chính sách cross-chunk references rõ.

### 22.4. Giai đoạn 3 — Shadow read

Khi endpoint `GET /courses/10` được gọi:

```text
                  +--> old graph query --> old result
Request ----------|
                  +--> new record query -> new result
                                      |
                                      v
                                  canonical diff
```

Ban đầu chỉ trả **old result** cho client; new result được dùng để đối chiếu. Shadow path phải:

- Không gây side effect nghiệp vụ.
- Không dùng chung mutable object với old read làm thay đổi state.
- Có rate limits/backpressure để không nhân đôi tải vô hạn.
- Giữ correlation ID, source version và checkpoint.
- Không log raw PII trong diff.
- Phân loại mismatch thật và mismatch do hai bên đọc khác snapshot.

### 22.5. Giai đoạn 4 — Switch theo phạm vi

Có thể chuyển:

- Một loại truy vấn trước.
- Một tenant hoặc một cohort.
- Một bounded context.
- Một phần traffic có điều kiện.
- Một aggregate ID range đủ ổn định.

Nhưng nếu invariant ghi liên quan nhiều dataset, **không chia ownership theo một cách làm nửa giao dịch ở đường cũ, nửa ở đường mới**. Phải định nghĩa một **authoritative writer** cho từng đơn vị commit.

### 22.6. Giai đoạn 5 — Rollback có ý nghĩa

Rollback không đơn thuần tắt feature flag. Hãy hỏi:

- Old schema có biểu diễn được các giá trị mới không?
- New writer đã tạo type/field cũ không hiểu chưa?
- Có event đã được phát mà old consumer không xử lý được không?
- Mapping ID có ổn định khi quay lại không?
- Có biến đổi dữ liệu không đảo ngược?
- Có cần khóa ghi khi rollback không?

Một hệ có thể **rollback code** nhưng không thể tự rollback **ý nghĩa dữ liệu** sau khi đã nhận operation của phiên bản mới.

### 22.7. Giai đoạn 6 — Contract và dọn bỏ

Chỉ xóa đường cũ khi:

- Mọi consumer liên quan đã được nâng cấp hoặc có adapter.
- Mismatch/lag trong giới hạn đã chốt.
- Backfill và replay hoàn chỉnh.
- Không còn đường write legacy lén lút.
- Rollback window đã đóng theo kế hoạch.
- Có backup và restore test phù hợp.
- Sở hữu dữ liệu và schema registry được giao rõ.

**Một migration thành công phải làm giảm số nguồn sự thật và đường mutate, không để cả graph lẫn record sets sống mãi như hai state độc lập.**

## 23. Backfill khi dữ liệu gốc còn bị cập nhật

Một snapshot backfill lúc 10:00 có thể mất những thay đổi diễn ra lúc 10:01 nếu chỉ copy một lần.

Một giao thức:

```text
T0: chốt mốc nguồn S0
T1: backfill records as-of S0
T2: apply changes sau S0 theo commit order
T3: validate projection đã bắt kịp checkpoint C
T4: switch đọc/ghi theo policy
```

Các kỹ thuật có thể dùng:

- DB snapshot + Change Data Capture (CDC).
- Transactional outbox/event log.
- Tạm dừng write trong cutover window.
- Versioned reads + compare-and-retry.
- Controlled change capture tại owner cũ.

**Không dùng timestamp vật lý mơ hồ** để chứng minh dữ liệu đã bắt kịp nếu source có commit order/event sequence chính xác hơn.

### 23.1. Phân biệt phiên bản snapshot với thời gian nghiệp vụ

Một cập nhật tiến độ có:

```text
eventTime: khi học viên thực sự hoàn thành
commitTime: khi DB lưu
processedAt: khi projector cập nhật
```

Backfill thường cần **commit/checkpoint scope** để đảm bảo không bỏ sót hoặc xử lý trùng. `eventTime` có thể đến muộn, không tự tạo total order của các commits.

### 23.2. Initial snapshot + log tail

Cách triển khai CDC thường phải nối **snapshot ban đầu** với **dòng thay đổi tiếp theo** mà không có khoảng trống hoặc duplicate chưa được xử lý.

Đừng tự cộng những row đã copy và event insert được capture cùng một thay đổi mà không có dedup/version. Đầu ra phải có idempotent processing và checkpoint contiguous progress.

### 23.3. Một bản ghi đã xóa trong lúc backfill

Nếu source row bị xóa sau S0:

```text
backfill thấy row cũ
CDC nhận delete/tombstone
```

Projection phải áp delete đúng thứ tự và xóa hoặc đánh dấu tombstone theo policy. Nếu bỏ delete event, record mới có thể chứa entity đã không còn hợp lệ.

Với soft-delete, cần phân biệt `deletedAt`, retention và reference behavior.

## 24. Dual-read khác dual-write

**Dual-read/shadow-read** chủ yếu để đối chiếu hai representation, ít nguy hiểm hơn nếu cả hai path read-only thật sự.

**Dual-write** có thể tạo race:

```text
write legacy graph
write new rows
```

Nếu bước một thành công, bước hai thất bại, hai nguồn drift.

### 24.1. Hướng ưu tiên khi có thể

Một nguồn ghi có thẩm quyền:

```text
Command
   |
   v
Authoritative commit
   |
   +--> outbox/CDC
           |
           v
      Secondary projection
```

Như vậy projection có thể chậm nhưng có đường rebuild/replay. Không tuyên bố có atomic commit xuyên DB và queue nếu hạ tầng không thật sự cung cấp nó.

### 24.2. Khi buộc dual-write

Có thể có giai đoạn cần ghi cả old/new. Khi đó phải có:

- Failure log/repair queue.
- Idempotent updates.
- Consistent operation IDs.
- Versioning/collision detection.
- Reconciliation jobs.
- Cutover gate và rollback protocol.
- Giới hạn thời gian tồn tại của dual-write.

Không giấu tình huống drift sau nhánh `catch (Exception ignored)`.

## 25. Schema evolution trong migration

Record set mới dễ serialize hơn object graph nhưng vẫn cần tiến hóa schema:

```text
CourseRow v1:
  id, title

CourseRow v2:
  id, title, locale

CourseRow v3:
  id, titlesByLocale
```

Một decoder/adapter cần policy:

- Field mới có default hay không?
- Field đổi tên có alias/migration?
- Field bỏ có cần giữ để rollback?
- Enum/variant mới có thể xuất hiện ở consumer cũ?
- Có thể chuyển `null` thành optional mà không đổi nghĩa?
- Có migration v1→v2→v3 với hợp đồng rõ?

### 25.1. Không tái sử dụng ID/type code với nghĩa khác

`CourseId=10` phải tiếp tục đại diện cùng course logic. `LessonKind=3` không nên đổi từ `VIDEO` sang `ASSESSMENT` trong cùng compatibility domain mà không có version/discriminator.

### 25.2. Unknown fields và unknown variants

Một reader cũ có thể cần:

```text
KnownRow | UnknownVariant(typeCode, opaquePayload)
```

ở ranh giới serialization nếu hệ yêu cầu forward compatibility. Nhưng **không để unknown trực tiếp đi vào business mutation**. Raw payload cần quota, authentication, retention và schema ID.

### 25.3. Migrate có thể là lossy transformation

Nếu legacy dữ liệu chứa metadata không có trong schema mới, converter phải:

- Chứng minh metadata không cần giữ.
- Lưu extension/opaque fields nếu có requirement.
- Hoặc ghi audit “intentional drop” với lý do.

Không thể tự tuyên bố dữ liệu tương đương chỉ vì các fields trong record mới khớp.

## 26. Query API sau migration

Một API không nên trả về `Map<Long,Row>` mutable cho mọi consumer rồi buộc họ tự join tùy ý.

Có thể cung cấp các **query functions**:

```text
courseById(snapshot, courseId)
lessonsForCourse(snapshot, courseId)
enrollmentsForLearner(snapshot, learnerId)
prerequisitesForLesson(snapshot, lessonId)
availableLessons(snapshot, learnerId, courseId)
```

Mỗi function nhận **một snapshot handle** hoặc một transactional read context.

### 26.1. Một snapshot cho toàn truy vấn

Sai:

```java
CourseRow course =
        repository.snapshot().courses().get(id);

List<LessonRow> lessons =
        queryLessons(repository.snapshot(), id);
```

Nếu writer publish giữa hai lần gọi, course và lessons có thể thuộc hai phiên bản khác nhau.

Đúng hơn:

```java
Snapshot same = repository.snapshot();

CourseRow course = same.courses().get(id);
List<LessonRow> lessons =
        queryLessons(same, id);
```

Ở database, cần isolation/query phù hợp cho nhiều bảng. Một `SELECT` và một call Redis cache riêng không tự có consistent cut.

### 26.2. Không lộ toàn graph trong mỗi response

Trước migration, serializer có thể trả cả `Course -> Lessons -> Instructor -> Courses ...`. Sau migration, API nên định nghĩa DTO rõ:

```json
{
  "courseId": 10,
  "title": "DOP",
  "lessonIds": [100, 101],
  "snapshotVersion": 42
}
```

Client nào cần lesson detail có thể query theo ID hoặc một expansion contract có giới hạn depth/bytes. Không phải lúc nào API cũng nên N+1 fetch; có thể dùng batch join/prefetch theo query plan rõ.

### 26.3. N+1 queries

Nếu UI hiển thị 100 enrollment và gọi một query course cho mỗi enrollment, có thể gây 101 round-trips.

Record IDs giúp batch fetch:

```text
1. Đọc 100 enrollments.
2. Thu distinct courseIds.
3. Fetch courses bằng một query theo ID set.
4. Join trong một snapshot/transaction phù hợp.
```

Không để “không còn pointer” biến thành “mỗi reference cần một network call”.

## 27. Tối ưu locality: ID lookup không luôn nhanh hơn pointer

Object graph:

```java
lesson.course.title
```

có thể đi qua một số object pointers, gây cache misses nếu các object phân tán.

Record set:

```java
LessonRow lesson = lessonsById.get(id);
CourseRow course = coursesById.get(
        lesson.courseId()
);
```

có thể cũng phải qua **nhiều hash map nodes/boxing/heap indirections**. Vì vậy chuyển sang `Map<Long,Row>` **không tự động cải thiện cache locality**.

### 27.1. Phân biệt kiến trúc dữ liệu và physical layout

**Logical model:**

```text
entityId -> row
foreignId -> relation
```

**Physical representation:**

```text
HashMap<Long,Row>
sorted arrays + binary search
dense ID->slot map
columnar primitive arrays
chunked archetypes
database indexed pages
```

Hai tầng có thể được tối ưu độc lập ở một mức phù hợp.

### 27.2. Chọn access path theo workload

| Access pattern | Representation/index có thể phù hợp | Đánh đổi |
| --- | --- | --- |
| Point lookup ngẫu nhiên | Hash index theo ID | Hashing/boxing/object overhead |
| Quét toàn bộ một field | SoA primitive array | ID-to-slot sync |
| Lấy lessons theo course | Index `(courseId,position)` | Update membership/order |
| Graph reachability | Adjacency lists/CSR | Index build/edge mutation |
| Truy vấn nhiều điều kiện | Database secondary indexes | Index write amplification |
| Batch join hai sets | Sort-merge/hash join | Memory và cardinality |
| Entity/component hot loop | ECS archetype/chunk | Move/reallocation khi đổi archetype |

**Benchmark theo truy vấn thật**, không lấy một thao tác lookup nhỏ làm đại diện cho toàn hệ.

## 28. Từ ID-keyed records sang SoA

Sau khi đã có stable IDs, một hot dataset có thể được bố trí:

```text
lessonIds[]    long
courseIds[]    long
positions[]    int
durations[]    int
kinds[]        byte
```

Cùng `i` phải là **cùng row**:

```text
lessonIds[i] = 101
courseIds[i] = 10
positions[i] = 1
durations[i] = 45
kinds[i] = VIDEO
```

### 28.1. Stable ID và slot index là hai thứ khác

```text
lessonId=101
currentSlot=37
```

Nếu sort arrays, compact hoặc swap-remove, `currentSlot` có thể đổi. Nhưng `lessonId=101` phải giữ nguyên.

Một `idToSlot` mapping cần cập nhật cùng việc thay đổi layout, và reader không được dùng cached slot cũ sau layout version thay đổi nếu không có ownership/version contract.

### 28.2. Bất biến khi sort/permutation

Nếu sort `lessonIds` nhưng quên permute `durations`, row 101 có thể nhận nhầm thời lượng của row khác.

Test nên xây oracle:

```text
lessonId -> tuple(courseId,position,duration,kind)
```

rồi đối chiếu sau sort/swap-remove, không chỉ kiểm tra tổng duration.

### 28.3. ID namespace và packed integer indices

Trong một ECS có hàng triệu entities, có thể dùng packed ID gồm index + generation. Đây là một **thiết kế runtime identity**, không mặc định có cùng semantics với ID durable trong database.

Khi generation/index được tái dùng sau delete, các external references/serialized events cần một stable logical ID khác hoặc một mapping có hợp đồng.

## 29. ECS migration: object graph thành entities và components

Một legacy object:

```text
LegacyActor {
  id
  position
  velocity
  health
  inventory
  questState
}
```

có thể tách:

```text
Entities:
  EntityId

Components:
  Position(entityId, x, y)
  Velocity(entityId, vx, vy)
  Health(entityId, hp)
  Inventory(entityId, itemIds)
  QuestState(entityId, questIds)
```

Đây là một loại migration sang **record sets theo component**.

### 29.1. Không copy mọi field sang mọi component

Tách hot/cold:

```text
Hot:
  Position, Velocity

Cold:
  Profile, InventoryMetadata, AuditHistory
```

Chỉ có ích khi workload thực quét hot components thường xuyên và không cần cả object. Nếu mỗi operation luôn đọc mọi component, chia quá vụn có thể tăng joins và cache misses.

### 29.2. Hệ ràng buộc entity

Cần biết:

- Có entity không có `Velocity` không?
- `Position` và `Velocity` có cùng tick/version không?
- Xóa entity có xóa components khi nào?
- ID được recycle ra sao?
- Systems nào được đọc/ghi mỗi component?
- Component migration giữa archetypes có làm invalid cached slots không?

DOP/ECS giúp ranh giới ownership rõ; không tự thay transaction khi hai systems ghi cùng state.

### 29.3. Snapshot phase

Một lịch:

```text
read state tick T
      |
      v
parallel calculate next components
      |
      v
barrier and validate
      |
      v
publish tick T+1
```

Có thể cho phép parallel work trên các chunks độc lập, rồi publish một version được định nghĩa. Nếu reader nhìn `Position(T+1)` và `Velocity(T)`, kết quả có thể không còn đại diện một state hợp lệ.

## 30. Batch migration và giới hạn tài nguyên

Một object graph lớn có thể chứa:

```text
2 triệu courses
30 triệu lessons
8 triệu learners
60 triệu enrollments
```

Không nên `loadAll()` toàn bộ rồi dựng thêm 4 maps nếu vượt RAM. Con số chỉ là ví dụ về quy mô.

### 30.1. Phân chia batch theo boundary đúng

Nếu mỗi course sở hữu lessons và prerequisite chỉ nằm trong cùng course theo contract, có thể backfill theo course aggregate.

Nhưng enrollment tham chiếu course và learner; cần bảo đảm ID map/foreign keys tồn tại hoặc staging references chờ resolution.

### 30.2. Không bỏ qua cross-chunk edges

Một prerequisite ID nằm trong chunk kế tiếp có thể **tạm thời chưa tồn tại trong staging**.

Giải pháp:

- Thu trước toàn bộ ID registry.
- Lưu các unresolved edges có quota.
- Chạy validation sau khi các chunks liên quan đã nhập.
- Hoặc dùng transaction/deferrable constraints khi database hỗ trợ và phù hợp.

Không auto-create “placeholder” course/lesson như entity thật trừ khi protocol quy định placeholder lifecycle rõ.

### 30.3. Retry batch và idempotency

Một batch đã commit nhưng client mất ACK:

```text
batch 42 committed
response lost
retry batch 42
```

Nếu converter cấp ID mới trên retry, một graph sẽ thành hai tập record.

Cần stable ID/mapping, idempotent upserts, conflict check khi cùng ID nhưng payload khác, và batch/item outcomes như:

```text
APPLIED
ALREADY_APPLIED
RETRYABLE_FAILURE
PERMANENT_REJECTION
UNKNOWN_COMMIT
```

**Không xem `ON CONFLICT DO NOTHING` là đủ** nếu không kiểm tra rằng record trùng khóa có payload/identity tương đương theo contract.

### 30.4. Backpressure

Giới hạn:

- Max entities per batch.
- Max bytes read và bytes retained.
- Max unresolved edges.
- Max concurrent transactions.
- Max queue depth/in-flight bytes.
- Max retries và retry age.

Một converter graph dùng recursion sâu hoặc input-controlled lists không giới hạn có thể gây stack overflow/OOM; traversal iterative/streaming và quotas cần được xem xét nếu input chưa đáng tin.

## 31. Bảo mật và tenant boundary

Một pointer trong object graph từng chỉ được đưa vào bộ nhớ từ một tenant-scoped repository. Sau migration, một long ID dễ bị dùng nhầm:

```text
GET /courses/10
```

Nếu API không mang tenant/authorization context, ID lookup thành lỗ hổng **insecure direct object reference**.

### 31.1. Cần query có scope

Một mô hình:

```text
CourseKey(tenantId, courseId)
```

Và mọi truy vấn:

```text
lookup(authContext.tenantId, courseId)
```

sau khi đã xác thực/ủy quyền theo policy. Không chỉ tin `tenantId` do client tự gửi nếu nó chưa được xác minh.

### 31.2. Foreign keys không tự chứng minh quyền

Một EnrollmentRow trỏ tới CourseRow tồn tại nhưng thuộc tenant khác vẫn có thể là lỗi cross-tenant, ngay cả khi SQL foreign key hợp lệ.

Cần composite foreign keys/row-level security/authorization validation hoặc tương đương theo kiến trúc.

### 31.3. Không log toàn graph khi migration lỗi

Object graph có thể chứa token, PII và quan hệ riêng tư. Thay vì dump `toString()` của toàn graph, ghi:

```text
entityType
canonicalId / legacySourceKey
tenant scope
violation kind
source revision/checkpoint
correlationId
```

và lưu raw payload phục vụ điều tra trong vùng được kiểm soát, có retention.

### 31.4. Quyền xóa và retention

Sau khi một learner bị xóa, bản ghi của họ có thể còn trong:

- Staging migration tables.
- ID mapping table.
- Old object snapshot/cache.
- Outbox/queue.
- Search index.
- Backups/audit archive.

Mọi nơi cần retention/deletion policy có thẩm quyền. Chuyển graph sang records không làm nghĩa vụ dữ liệu tự biến mất.

## 32. Tính đúng và độ bền của một snapshot record

Khi dữ liệu đã chuyển thành immutable rows:

```text
Snapshot v42:
  courses / lessons / learners / enrollments
```

Một writer muốn đổi enrollment progress cần tạo `v43` và công bố theo một boundary.

Nếu process dùng:

```java
AtomicReference<Snapshot> current;
```

reader giữ:

```java
Snapshot one = current.get();
```

và chỉ truy vấn `one` trong request, có thể tránh ghép nhiều version của **cùng snapshot object graph**.

### 32.1. Không dùng nhiều references độc lập nếu cần atomic aggregate

```java
coursesRef.set(newCourses);
lessonsRef.set(newLessons);
enrollmentsRef.set(newEnrollments);
```

Một reader có thể nhìn `courses` phiên bản mới nhưng `lessons` phiên bản cũ. Atomic update từng reference không đồng nghĩa aggregate transaction.

### 32.2. In-memory snapshot không tự bền

`AtomicReference` không ghi WAL, fsync, transaction database hay đồng bộ giữa nhiều JVM.

Nếu cần durable state:

- Commit vào authoritative storage.
- Có version/optimistic concurrency.
- Xác định cách reconstruct snapshot từ storage.
- Dùng outbox/CDC nếu cập nhật projection ngoài transaction.
- Có backup/recovery test.

### 32.3. Structural sharing và lifetime

Thay vì copy mọi map mỗi commit, có thể dùng immutable persistent collections hoặc copy-on-write theo chunk/page. Nhưng khi share các arrays/chunks, phải bảo đảm không có writer sửa memory đang được reader cũ giữ.

**Tái sử dụng bộ nhớ không được làm snapshot trước đó thay đổi.**

## 33. Đo trước và sau chuyển đổi

Một migration có thể tăng clarity nhưng chậm ở một số truy vấn. Đừng đánh giá bằng một con số duy nhất.

| Metric | Object graph cũ | Record set mới | Cần đo |
| --- | --- | --- | --- |
| Point lookup | Qua reference / repository | `Map.get(ID)` hoặc DB index | Latency/P99 |
| Quét hot field | Pointer chasing | SoA/columnar scan | Records/s, cache misses |
| Join multi-entity | Reference traversal | ID lookup/hash/sort join | CPU/allocations |
| Export/serialization | Graph traversal có cycles | Rows + IDs | Bytes/time |
| Update one entity | In-place mutation | Copy row/transaction | Write latency |
| Reorder lessons | List mutation | Position updates | Transaction cost |
| Snapshot read | Lock/mutable graph | Immutable version | P95/P99, memory |
| Delete cascade | Object cleanup | Foreign keys/edges | Correctness/latency |
| Batch migrate | Không áp dụng | Snapshot/backfill | Rows/s, retry, lag |

### 33.1. Working set và locality

Một `HashMap<Long,LessonRow>` có object overhead và lookup cost; với quét tuần tự, một columnar SoA có thể thắng. Nhưng nếu workload chủ yếu lookup 1 ID rồi dùng tất cả fields, một row-oriented layout có thể tốt hơn.

**Không đo một hash lookup rồi tuyên bố đã tối ưu toàn DOP pipeline.**

### 33.2. Include/exclude cost phải rõ

Nếu operation trước migration nhận trực tiếp object references, còn sau migration phải decode IDs từ network, fetch rows và dựng DTO, cần đo cả đường path đó để đánh giá end-to-end.

Nếu mục tiêu là một compute kernel độc lập, có thể loại data loading/conversion **nhưng phải ghi rõ scope**.

### 33.3. Memory footprint

Theo dõi:

```text
heap allocations/op
live heap size
peak heap
direct/native buffers
index sizes
staging/dual representation cost
GC pauses
RSS
```

Trong giai đoạn dual-run, có thể giữ cả graph cũ và record sets mới, gây **peak memory gần gấp đôi hoặc hơn**. Không đánh giá chỉ steady-state sau cutover.

### 33.4. Tối ưu và semantic equivalence

Nếu mới chỉ xử lý 90% lessons thay vì 100%, throughput cao hơn không phải tối ưu. Phải có cùng entity IDs, same output và invariant đúng trước benchmark.

Với floating-point reductions trên SoA/SIMD, có thể có khác biệt do order; xác định tolerance/bitwise contract trước khi chấp nhận kết quả.

## 34. Kế hoạch kiểm thử migration từ object graph

Một bộ test đáng tin cần bao phủ **cấu trúc, ngữ nghĩa, concurrency và khả năng phục hồi**, không chỉ `new Snapshot()` không ném exception.

### 34.1. Golden graph

Tạo một đồ thị nhỏ, kết quả kỳ vọng viết tay:

```text
Courses:
  Course 10, lessons 100/101 (theo thứ tự)
  Course 30, lessons 200/201/202

Learners:
  Learner 20, enrollments 900/901
  Learner 21, enrollment 902

Edges:
  Lesson 101 prerequisite Lesson 100
  Lesson 202 prerequisite Lesson 201

Expected:
  2 courses
  5 lessons
  2 learners
  3 enrollments
```

Kiểm tra **từng ID, field, edge, position**. Nếu converter vô tình gộp hai lessons thành một, không được để test pass chỉ vì tổng `completedUnits` vẫn giống.

### 34.2. Shared-reference / alias test

Tạo:

```java
LegacyCourse shared = new LegacyCourse(...);
LegacyLesson a = new LegacyLesson(..., shared);
LegacyLesson b = new LegacyLesson(..., shared);
```

Sau migration:

```text
a.courseId == shared.id
b.courseId == shared.id
courses contains exactly one row for shared.id
```

Nếu back-reference làm recursion vô hạn thì converter chưa đạt yêu cầu cơ bản.

### 34.3. Identity collision test

Hai instance khác nhau có cùng ID:

```text
Course instance A: id=10, title="DOP"
Course instance B: id=10, title="Other"
```

Theo policy của ví dụ Java, phải reject. Với ORM có detached copies hợp lệ, hãy xây test riêng cho **phiên bản canon/merge** thay vì lén để `put` overwrite bản cũ.

### 34.4. Dangling reference test

Cho:

```text
Lesson 101 prerequisite lesson 999
Lesson 999 không thuộc snapshot roots
```

Nếu closed-world conversion, reject hoặc đưa vào quarantine theo contract. Không dựng một `LessonRow(999,"Unknown")` tự động nếu policy không cho phép placeholder.

### 34.5. Cycle test

Tách hai trường hợp:

```text
Course -> Lesson -> Course
```

hợp lệ theo owner back-reference.

```text
Lesson 100 -> requires Lesson 101
Lesson 101 -> requires Lesson 100
```

bị reject nếu prerequisite phải là DAG.

Cũng thử chu trình dài 10.000 nodes nếu input có thể lớn, để kiểm tra algorithm iterative không gây stack overflow.

### 34.6. Thứ tự và duplicate test

- Lesson positions đúng `0..N-1`.
- Duplicate lesson trong cùng course bị reject hoặc dedup theo policy đã định.
- Duplicate prerequisite ID bị reject khi quan hệ là set.
- Duplicate learner-course enrollment bị reject.
- Input roots đổi thứ tự nhưng **canonical semantic output** không đổi khi nguồn không định nghĩa thứ tự roots.
- Đổi thứ tự lesson list **phải làm thay đổi** position đúng như nghiệp vụ.

### 34.7. Snapshot immutability test

1. Tạo snapshot.
2. Sửa `LegacyCourse.title`.
3. Xóa/đảo thứ tự lessons trong legacy list.
4. Thay prerequisite references.
5. Kiểm tra snapshot không đổi.
6. Thử sửa list của `LessonRow.prerequisiteIds()`: phải bị từ chối bởi immutable list.
7. Thử sửa map của `Snapshot.lessons()`: phải bị từ chối bởi immutable map.
8. Khi thêm array/buffer, thử sửa qua alias và kiểm tra defensive copy/ownership.

## 35. Property-based, metamorphic và differential tests

Một converter có thể đúng với graph nhỏ nhưng sai khi có nhiều shared references hoặc các edge xuất hiện ở thứ tự khác nhau.

### 35.1. Property-based graph generation

Sinh graph có kiểm soát:

```text
courses: 1..C
lessons/course: 0..L
learners: 1..U
enrollments/learner: 0..E
prerequisite graph: DAG
source root permutation: random
```

Giữ stable IDs và chỉ thay thứ tự roots khi roots không có order semantics.

Properties:

- Số entity unique sau conversion bằng số entity logic nguồn.
- Mỗi LessonRow có courseId thuộc tập courses.
- Every prerequisite target exists.
- Positions liên tục theo course.
- Every EnrollmentRow có learnerId/courseId hợp lệ.
- Progress nằm trong miền.
- Hai kết quả canonicalized từ cùng graph/khác root order bằng nhau.
- Mutate legacy input sau conversion không đổi snapshot cũ.

### 35.2. Sinh negative cases có chủ đích

Thay một cạnh:

```text
valid prerequisite -> dangling ID
```

Thêm một back-edge tạo cycle:

```text
Lesson A -> ... -> Lesson Z -> Lesson A
```

Tạo hai legacy instances chung ID nhưng khác fields. Thêm enrollment thứ hai cho cùng learner/course. Xóa course root nhưng giữ enrollment trỏ tới nó.

Test phải chỉ ra **vi phạm nào được kỳ vọng**, thay vì chỉ kiểm tra có một exception bất kỳ.

### 35.3. Differential testing trên read APIs

Cho cùng nguồn:

```text
oldGraphQuery(courseId)
newRecordQuery(courseId)
```

Chuẩn hóa thành DTO logic rồi so:

- Course title.
- Ordered lesson IDs.
- Enrollment count.
- Progress by learner.
- Unlockable lesson IDs theo prerequisite.
- Access-control outcome.
- Pagination/order contract.

Phải dùng **cùng source version/checkpoint** khi so; nếu path mới trễ event thì mismatch có thể là projection lag chứ chưa chắc converter sai.

### 35.4. Metamorphic test: đổi cách bố trí, không đổi nghĩa

Nếu cùng dữ liệu được giữ trong:

```text
Map<ID,Row>
SortedRows[]
SoA columns[]
SQL rows
```

thì các truy vấn được định nghĩa trên cùng snapshot logic phải trả kết quả tương đương theo contract.

Đây là một cách kiểm thử quan trọng khi tối ưu data locality: **thay layout không được thay semantic value**.

### 35.5. Tránh một “oracle” cũng dùng converter cần test

Một test yếu:

```text
expected = convert(legacy)
actual = convert(legacy)
```

luôn dễ pass kể cả converter sai ổn định.

Có thể dùng:

- Golden expected tuples viết tay.
- SQL/reference model độc lập.
- Differential comparison với API cũ.
- Invariants logic có thể kiểm chứng ngoài converter.
- Property-based transformations với những quan hệ expected được mô tả trước.

## 36. Fault injection và rollback exercises

Một migration khi production đang ghi cần test những điểm lỗi:

```text
F0: đọc source snapshot
F1: cấp/lấy stable new ID
F2: ghi staging course rows
F3: ghi staging lesson rows
F4: ghi prerequisite edges
F5: commit batch
F6: ghi checkpoint
F7: nhận/apply CDC event
F8: validate shadow reads
F9: cutover reader
F10: cutover writer
F11: rollback flag
```

### 36.1. Crash giữa ghi data và checkpoint

Ví dụ batch đã commit nhưng checkpoint chưa được lưu:

```text
staging has rows
checkpoint still old
worker restarts
replays same batch
```

Expected:

- Không cấp ID mới cho cùng logical entity.
- Không tạo duplicate rows/edges.
- Không overwrite record khác version âm thầm.
- Có thể so checksum/fields để phát hiện conflict.
- Sau replay thành công checkpoint tiến lên.

### 36.2. Crash trước commit

Nếu transaction bao gồm đủ rows/edges của một batch, rollback không được để lộ một nửa batch. Nếu dùng staging nhiều commits, record tạm cần `migrationRunId`/phase và reader production **không được xem staging như authoritative** trước cutover.

### 36.3. CDC reorder và duplicate

Nếu event đến:

```text
CourseUpdated v11
CourseUpdated v10
CourseUpdated v11 duplicate
```

Projector phải có version/idempotency policy. Nếu semantics yêu cầu xử lý liên tục theo version, gap buffer hoặc rebuild theo policy; không tự coi “v11 đã nhìn thấy” là “mọi v<=11 đều đã áp dụng”.

### 36.4. Schema rollback

New schema có `LessonKind=INTERACTIVE` mà old schema không hiểu. Tắt feature flag để quay về old consumer **không tự chuyển kind này thành known variant**.

Khi xây rollback policy, cần đánh giá schema compatibility và dữ liệu đã commit sau cutover.

### 36.5. Xóa dữ liệu

Một Learner bị xóa ở source trong lúc backfill. Test xem delete/tombstone có được áp vào staging, secondary indexes và read models không.

Không được “hồi sinh” learner bị xóa khi replay một batch snapshot cũ.

## 37. Bảng quyết định: nên dùng graph, records hay hybrid?

| Điều kiện | Object graph có thể hợp | ID-keyed records có thể hợp | Cần kiểm tra |
| --- | --- | --- | --- |
| Tập dữ liệu nhỏ, logic OO cục bộ | Có | Có | Clarity/mutation |
| Rất nhiều shared mutable references | Có nếu ownership rõ | Thường giúp tách alias | ID consistency |
| Export/serialization qua process | Dễ cycle/dup | IDs/edges rõ | Schema/version |
| Truy vấn ngẫu nhiên theo ID | Cần repository/index | Tự nhiên theo key | Lookup P99 |
| Quét hàng triệu hot fields | Object layout có thể tốn | Có đường sang SoA | Cache/memory |
| Quan hệ thay đổi liên tục | Pointer update dễ hơn cục bộ | Edge/index maintenance | Write amplification |
| Cần snapshot bất biến | Deep copy graph khó hơn | Immutable rows thuận lợi | Copy cost |
| Cần transaction nhiều bảng | Không giải quyết bằng graph đơn thuần | SQL rows rõ | Isolation |
| ECS hot loop/physics | Rich objects có overhead | ID/slot/component phù hợp | ECS invariants |
| Nhiều consumers/version | Object type coupling | Data contracts rõ | Compatibility |
| Thời gian phát triển ngắn | Graph có thể đơn giản | Converter/index tăng công | Đo business value |
| Hệ nhiều tenant | Graph có thể cách ly bằng repository | Composite keys/authorization | Scope/security |

### 37.1. Hybrid là lựa chọn hợp lệ

Có thể giữ:

```text
Authoritative storage: ID-keyed records
Read model:            SoA hot columns
UI boundary:           DTO objects
Local algorithm:       Immutable value objects
Legacy adapter:        Rehydrated graph read-only
```

Đây không phải “DOP không thuần khiết”. DOP ưu tiên **hợp đồng, representation phù hợp và ranh giới mutation**, không cấm dùng object để biểu diễn giá trị trong những chỗ thích hợp.

### 37.2. Không migrate chỉ vì tên mô hình

Nếu application có 500 entity và workload gần như chỉ là CRUD chậm vì network, việc xây SoA/ECS có thể tăng complexity mà không có lợi ích.

Một migration đáng làm khi giải quyết được ít nhất một vấn đề cụ thể:

- Mutation alias khó kiểm soát.
- Serialization/cycles làm lỗi hệ.
- Schema coupling khiến nâng cấp khó.
- Cross-service identity không rõ.
- Query/index thiếu.
- Snapshot correctness.
- Measured locality/throughput bottleneck.

## 38. Những sai lầm thường gặp

**1 — Dùng `hashCode`/memory address làm khóa bền.** Không đủ uniqueness/stability qua process.

**2 — Dùng title làm ID khi title có thể đổi.** Entity identity thay theo data value.

**3 — Dùng DFS traversal position làm ID.** Retry/reorder đổi identity.

**4 — Gộp hai detached instances cùng ID mà không xét version.** Có thể mất thay đổi.

**5 — Tạo bản ghi cho mỗi lần thấy reference.** Shared node bị nhân đôi.

**6 — Truy đuổi back-reference bằng recursion không có visited registry.** Có thể stack overflow.

**7 — Coi mọi graph cycle là invalid.** Owner back-reference có thể hợp lệ.

**8 — Bỏ qua prerequisite cycle vì pointer traversal không crash.** Phá business DAG invariant.

**9 — Chuyển list có thứ tự thành `HashMap` rồi tin iteration order.** Mất lesson order.

**10 — Lưu cả `Course.lessonIds` và `Lesson.courseId` như hai nguồn sự thật không sync.** Drift.

**11 — Tự gán `null` relation thành ID mặc định.** Bịa dữ liệu.

**12 — Auto-create row cho dangling foreign key.** Có thể che lỗi/source corruption.

**13 — Dùng một namespace `long` chung không phân biệt entity type.** Có thể join nhầm.

**14 — Bỏ tenant ID khi chuyển keys.** Nguy cơ cross-tenant data leak.

**15 — Chỉ validate row riêng, không validate graph.** Dangling/cycle/membership vẫn sai.

**16 — Dùng Java `record` chứa mutable array rồi coi immutable sâu.** Alias vẫn mutate được.

**17 — `Map.copyOf` nhưng values còn mutable.** Snapshot không ổn định.

**18 — Đọc nhiều snapshots trong một response.** Fractured read.

**19 — Coi `AtomicReference` là transaction bền.** Không sống qua process crash.

**20 — Cho nhiều nơi ghi old/new state mà không có một owner.** Dual-write drift.

**21 — Cấp lại ID khi retry backfill.** Duplicate logical entities.

**22 — Dùng `ON CONFLICT DO NOTHING` mà không kiểm payload conflicts.** Có thể nuốt data corruption.

**23 — Chỉ đối chiếu số rows.** Không phát hiện sai ownership/order.

**24 — So `toString()` của HashMap/legacy objects như canonical data.** Thứ tự/identity không ổn định.

**25 — Shadow-read hai snapshots khác thời điểm rồi báo bug.** Projection lag có thể hợp lệ.

**26 — Shadow-read có side effect.** Có thể double-apply nghiệp vụ.

**27 — Bỏ delete/tombstone trong CDC.** Dữ liệu đã xóa bị hồi sinh.

**28 — Cho phép duplicate event áp vào projection.** Counts/index drift.

**29 — Rehydrate mỗi reference thành một object mới.** Mất alias/canonical identity.

**30 — Để adapter cũ mutate object mà không tạo command mới.** Hai nguồn sự thật.

**31 — Coi ID lookup qua `HashMap` luôn nhanh hơn pointer.** Có thể tốn boxing/cache misses.

**32 — Đổi layout và thuật toán cùng lúc rồi quy lợi ích cho SoA.** Confounded benchmark.

**33 — Lấy slot ECS làm durable entity ID.** Slot có thể bị tái sử dụng.

**34 — Sort một mảng SoA mà không sort các mảng tương ứng.** Alignment sai.

**35 — Delete entity nhưng index liên quan không được cập nhật.** Dangling/inconsistent joins.

**36 — Backfill graph khổng lồ vào heap không quota.** OOM và GC pressure.

**37 — Tự rollback code sau khi schema đã có variant mới mà old reader không hiểu.** Có thể lỗi tương thích.

**38 — Ghi raw legacy graph vào log khi converter lỗi.** PII/secrets leak.

**39 — Không đo peak memory trong dual-run.** Đường chuyển đổi có thể tốn RAM hơn nhiều.

**40 — Chỉ benchmark hot loop, quên conversion, joins và serialization.** Kết luận end-to-end sai.

**41 — Coi DOP chỉ là thay class bằng map.** Giá trị nằm ở data contract, ownership, invariants và query access patterns.

**42 — Không xóa đường ghi cũ sau cutover.** Migration không thực sự hoàn thành.

## 39. Bài tập thực hành

### 39.1. Bài 1 — Vẽ đồ thị nguồn

Một hệ có:

```text
Author -> Books -> Chapters
Book -> Tags
Reader -> Bookmarks -> Chapters
```

Hãy vẽ node/edges và chỉ ra:

1. Entity nào có ID?
2. Value nào không cần ID?
3. Cạnh nào many-to-many?
4. Cạnh nào cần giữ order?
5. Có back-reference/cycle nào hợp lệ?

### 39.2. Bài 2 — Phân biệt identity và equality

Hai Java objects:

```text
Course A: id=10, title="DOP"
Course B: id=10, title="DOP v2"
```

1. `A == B` cho kết quả gì nếu khác instance?
2. Logical identity có giống không?
3. Có nên tạo hai `CourseRow` không?
4. Nếu A/B là detached instances, cần thông tin version/provenance gì?
5. Vì sao `System.identityHashCode` không phải stable ID?

### 39.3. Bài 3 — Chuyển quan hệ sang records

Một graph:

```text
Course 10:
  Lessons [100,101,102]

Learner 20:
  Enrollments -> Course 10
```

Hãy tạo `CourseRow`, `LessonRow`, `LearnerRow`, `EnrollmentRow` sao cho không mất membership/order, không tạo hai bản sao Course 10, và không chứa pointer tới legacy object.

### 39.4. Bài 4 — Cycles khác loại

Cho:

```text
Course 10 -> Lesson 100 -> Course 10
Lesson 101 -> prerequisite 102
Lesson 102 -> prerequisite 101
```

1. Cycle nào được giữ như một quan hệ hợp lệ?
2. Cycle nào cần từ chối trong domain?
3. Kahn algorithm phát hiện chu trình nào?
4. Vì sao không dùng `visited` đơn thuần để kết luận business cycle?
5. Nếu domain cho phép prerequisite cycle, schema/algorithm cần thay gì?

### 39.5. Bài 5 — Chạy ví dụ Java 17

Dùng `ObjectGraphToRecordsDemo.java`:

1. Chạy với JDK 17 trở lên.
2. Kiểm tra outputs.
3. Thêm `LegacyLesson 102` prerequisite 101.
4. Đảo thứ tự `course.lessons`, xem position đổi đúng.
5. Thêm prerequisite ghost rồi kiểm tra reject.
6. Thêm hai courses khác object nhưng cùng ID.
7. Tự sửa `LegacyCourse.title` sau conversion và kiểm tra snapshot cũ không đổi.

### 39.6. Bài 6 — Missing/cross references

Một enrollment trỏ tới `CourseId=999` không nằm trong roots.

1. Closed-world converter nên làm gì?
2. Open-world reference có thể giữ raw external key không?
3. Metadata nào cần để resolve an toàn?
4. Nếu cross-tenant, những kiểm tra nào thêm vào?
5. Vì sao không auto-create course giả?

### 39.7. Bài 7 — Thiết kế SQL schema

Tạo các bảng:

```text
courses
lessons
lesson_prerequisites
learners
enrollments
```

Thêm primary keys, foreign keys, unique `(courseId,position)` và unique `(learnerId,courseId)`. Nêu các invariant DAG/cross-course/progress mà DB `CHECK` đơn giản chưa thể bảo vệ.

### 39.8. Bài 8 — Stable ID allocation

Nguồn có objects chưa có ID nhưng có một `legacyExternalCode` ổn định.

1. Thiết kế bảng mapping nguồn→ID.
2. Retry khi đã commit mapping nhưng mất ACK.
3. Detect cùng code nhưng payload conflict.
4. Nêu vì sao traversal order không được dùng làm ID.
5. Khi hai tenants cùng dùng externalCode, schema xử lý thế nào?

### 39.9. Bài 9 — Index theo truy vấn

Hệ có 10 triệu lessons, thường lấy tất cả lesson của một course theo position.

1. Quét toàn map tốn chi phí gì?
2. Chọn index `(courseId,position)`.
3. Khi reorder, cần update index như thế nào?
4. Nếu index là read projection eventual, API có cần freshness metadata không?
5. Benchmark point lookup và ordered group query khác nhau ra sao?

### 39.10. Bài 10 — Batch migration

Một graph lớn gồm 1 triệu courses và 20 triệu lessons.

1. Chọn aggregate/chunk boundary.
2. Thu stable IDs thế nào?
3. Xử lý cross-chunk prerequisite ra sao?
4. Limit in-flight memory/edges như thế nào?
5. Dùng checkpoint/retry thế nào để không tạo duplicate?
6. Khi nào được publish staging thành authoritative?

### 39.11. Bài 11 — Shadow read và canonical diff

Hai API:

```text
LegacyCourseView(courseId=10)
RecordCourseView(courseId=10)
```

1. Canonicalize fields/relations theo ID.
2. Giữ ordered lesson list.
3. Phân biệt set relation và ordered relation.
4. Dùng cùng snapshot/checkpoint khi so.
5. Giải thích vì sao raw object `toString()` không phù hợp.

### 39.12. Bài 12 — Cutover và rollback

Trong quá trình migration, phiên bản mới đã tạo `LessonKind=INTERACTIVE`.

1. Old reader có hiểu field/type mới không?
2. Feature flag có đủ rollback không?
3. Một owner của mutation nên nằm ở đâu?
4. Có cần tạm dừng write khi rollback không?
5. Những bước nào xác nhận không còn legacy writer?

### 39.13. Bài 13 — Chuyển sang SoA

Từ `LessonRow` có:

```text
id, courseId, position, duration
```

tạo bốn arrays, `idToSlot` và phương thức `lookup(id)`.

1. Giữ index alignment.
2. Sort theo `(courseId,position)`.
3. Kiểm tra query oracle trước/sau sort.
4. Thử swap-remove.
5. Giải thích sự khác nhau giữa stable ID và slot index.
6. Đo throughput quét duration so với row-map lookup.

### 39.14. Bài 14 — Chuyển đồ thị ECS

Một `Actor` có `Position`, `Velocity`, `Inventory` và `Health`.

1. Thiết kế entity/component tables.
2. Tách hot/cold fields.
3. Phân quyền systems đọc/ghi.
4. Xác định phase/barrier.
5. Test cùng entity ID qua archetype move.
6. Đo memory, locality và iteration throughput.

### 39.15. Bài 15 — Fault injection

Đặt lỗi tại:

```text
write staging -> commit -> checkpoint -> CDC -> cutover
```

Với mỗi điểm:

1. Những dữ liệu nào đã bền?
2. Có thể retry không?
3. Có cần dedup receipt không?
4. Có nguy cơ hồi sinh row đã xóa không?
5. Có thể quay lại representation cũ không?

### 39.16. Bài 16 — Đánh giá liệu migration có đáng làm

Một service có:

```text
90% request là tìm course theo ID
9% request là export lessons
1% request là batch compute
```

Migration giúp batch compute nhanh 2 lần nhưng query ID chậm 20% và memory tăng 40%.

1. Tính tác động theo workload thật.
2. Đề xuất hybrid read model nếu cần.
3. Đo end-to-end latency và resource budget.
4. Những correctness invariants phải giữ?
5. Đưa ra quyết định dựa trên dữ liệu, không chỉ “SoA nhanh”.

## 40. Câu hỏi tự kiểm tra

1. Object graph và tập bản ghi theo ID khác nhau ở ranh giới nào?
2. `==`, `equals()` và logical entity ID khác nhau ra sao?
3. Vì sao `System.identityHashCode()` không phải khóa bền?
4. Khi nào hai object instances có thể đại diện cùng entity?
5. `IdentityHashMap` giúp converter kiểm tra điều gì?
6. Vì sao cần thêm một `Map<ID,Object>` khi đã có `IdentityHashMap`?
7. Shared references có thể bị chuyển sai thành duplicate rows thế nào?
8. Vòng `Course→Lesson→Course` có nhất thiết là lỗi?
9. Vòng prerequisite có thể vi phạm invariant nào?
10. Tại sao converter cần thu thập ID trước khi resolve mọi cạnh?
11. Closed-world snapshot khác external references ra sao?
12. Null relation có thể mang những nghĩa gì?
13. Vì sao không nên tạo default ID cho reference thiếu?
14. Tại sao một lesson list cần giữ position?
15. `Map.copyOf` có tự đảm bảo thứ tự iteration không?
16. Vì sao không nên lưu redundant membership ở hai bảng nếu không có consistency protocol?
17. Enrollment khi nào nên là entity riêng?
18. Bảng cạnh nhiều-nhiều có lợi gì?
19. Self-edge CHECK có ngăn cycle dài không?
20. Một record có `List<Long>` tự immutable sâu chưa?
21. `Map.copyOf` có clone value arrays không?
22. Tại sao `AtomicReference<Snapshot>` chưa là durable transaction?
23. Vì sao dùng nhiều snapshots trong một response có thể fractured read?
24. Cần giữ invariant nào khi đổi `courseId` và `position`?
25. Stable ID khác slot index của SoA/ECS thế nào?
26. Swap-remove có thể làm cached slot sai thế nào?
27. Vì sao `HashMap<Long,Row>` không mặc nhiên cache-friendly?
28. Khi nào cần secondary index `(courseId,position)`?
29. N+1 queries phát sinh sau migration ra sao?
30. Một adapter rehydrate cần mấy lượt để giữ alias?
31. Vì sao mutable legacy adapter nguy hiểm sau cutover?
32. Backfill khi source còn cập nhật cần checkpoint/log tail thế nào?
33. Duplicate CDC event được xử lý ra sao?
34. Vì sao delete/tombstone phải được replay?
35. Dual-read khác dual-write ở rủi ro nào?
36. Transactional outbox giúp giải quyết phần nào của dual-write?
37. Vì sao rollback code có thể không rollback semantics dữ liệu?
38. Canonical diff có cần so đúng order và ID không?
39. Shadow read cần cùng snapshot version vì sao?
40. Tenant scope nên xuất hiện ở khóa và query như thế nào?
41. Input graph rất lớn cần giới hạn tài nguyên gì?
42. `ON CONFLICT DO NOTHING` có phát hiện payload conflicts không?
43. Có thể kiểm thử migration chỉ bằng số lượng rows không?
44. Property-based generator nên tạo những loại graph nào?
45. Benchmark cần tính conversion cost khi nào?
46. Một optimization thay đổi kết quả nghiệp vụ có hợp lệ không?
47. Khi nào nên giữ object graph/hybrid thay vì record set thuần?
48. DOP khuyến khích thiết kế dữ liệu theo hợp đồng ở điểm nào?

## 41. Tổng kết

**Chuyển đồ thị đối tượng sang tập bản ghi có định danh** không phải chỉ là thay `Course.lessons` bằng một `Map` hay thay con trỏ bằng số nguyên. Đây là một phép **chuyển đổi mô hình dữ liệu**: tách **object identity** khỏi **logical ID**, giữ đúng các quan hệ có thứ tự và shared references, xác định nơi sở hữu mutation, đồng thời đưa các bất biến của graph vào schema và bước validation rõ ràng.

Một quy trình an toàn thường gồm: **khảo sát graph → định nghĩa stable IDs và record contracts → thu thập identity → materialize rows/edges → validate dangling/duplicate/cycle/order → publish một snapshot hoặc transaction → đối chiếu với đường cũ → cutover có rollback**. Java 17 với `IdentityHashMap`, `record`, immutable maps/lists và validation hậu chuyển đổi giúp minh họa các ranh giới; ở production vẫn cần **persistence, tenant authorization, versioning, idempotency, CDC/outbox và kiểm thử fault recovery** nếu hệ phân tán hoặc đang được cập nhật liên tục.

Sau khi đã có **record sets theo ID**, hệ có thể chọn các layout/query access paths phù hợp: hash index cho point lookup, sorted index cho truy vấn thứ tự, edge tables cho graph traversal, SoA cho hot-field scans và ECS chunks cho xử lý theo phase. Mỗi lựa chọn đều có chi phí và giới hạn. **Tư duy Data Oriented Programming hướng đến dữ liệu rõ nghĩa, quan hệ kiểm chứng được và truy cập đo lường được**, chứ không phải áp một layout duy nhất cho mọi vấn đề. Một migration thành công phải giúp hệ **dễ hiểu, dễ kiểm thử, dễ tiến hóa và đủ hiệu năng**, trong khi vẫn giữ nguyên những gì người dùng và nghiệp vụ cần được bảo toàn.
