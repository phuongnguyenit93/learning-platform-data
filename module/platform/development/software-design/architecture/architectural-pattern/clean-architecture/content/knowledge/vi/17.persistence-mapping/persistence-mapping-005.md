# Kiểm soát cascade, dirty checking và thời điểm phát sinh thao tác ghi

## 1. Vì sao chỉ sửa object mà database đã đổi?

Một giảng viên mở trang biên tập khóa học, đổi tiêu đề bài học rồi nhấn “Lưu”. Nhìn vào mã, người mới có thể thấy chỉ có một phép gán:

~~~java
CourseRow course = entityManager.find(CourseRow.class, courseId);
course.renameLesson(lessonId, "Nhập môn Clean Architecture");
// Không thấy entityManager.persist(course) hay UPDATE ở đây.
~~~

Nhưng khi transaction được flush, ORM như Hibernate có thể tự sinh `UPDATE lesson_rows ...` vì `course` và `lesson` đang nằm trong **persistence context** và thay đổi thuộc trạng thái mà ORM theo dõi. Nếu ở một method khác có câu lệnh `course.getLessons().remove(0)`, Hibernate có thể phát `DELETE` mà người viết method tưởng là “chỉ bỏ khỏi danh sách hiển thị”, đặc biệt khi quan hệ bật `orphanRemoval = true`.

Một số câu hỏi thiết kế xuất hiện ngay:

- Việc gọi getter hoặc chỉnh một object có sinh SQL không?
- Tại sao gọi `save()` chưa chắc đã ghi ngay?
- Khi nào `flush()` khác `commit()`?
- `CascadeType.REMOVE` khác `orphanRemoval` và `ON DELETE CASCADE` như thế nào?
- Làm sao không để ORM quyết định vòng đời domain entity?
- Khi tách domain khỏi JPA entity, làm sao vẫn kiểm soát được các lệnh INSERT/UPDATE/DELETE?
- Làm sao chứng minh không có thao tác ghi ngoài ý muốn bằng test?

Bài học thuộc chương **Ánh xạ lưu trữ** trong module **Clean Architecture**. Mục tiêu là kiểm soát **cascade, dirty checking và thời điểm phát sinh thao tác ghi** để chính sách nghiệp vụ không bị hạ tầng âm thầm thay đổi, đồng thời bảo vệ **Dependency Rule**: domain/use case không phụ thuộc JPA, Hibernate, Prisma, SQL hay framework UI.

**Lưu ý phạm vi:** ví dụ kỹ thuật chính dùng **JPA/Hibernate và transaction kiểu Spring** vì Hibernate minh họa rõ persistence context, dirty checking và flush. Không phải mọi ORM đều có cùng cơ chế. Các nhận định về API/hành vi của Hibernate không được tự động áp dụng nguyên xi cho Prisma, Dapper hoặc JDBC.

Sau bài, người học có thể:

1. Phân biệt object **new/transient**, **managed**, **detached**, **removed** và database row.
2. Phân biệt thao tác **đánh dấu/định lịch thay đổi**, **phát SQL**, **flush** và **commit**.
3. Giải thích cơ chế dirty checking và các tình huống không cần gọi `save()` vẫn có SQL.
4. Chọn cascade theo **quyền sở hữu vòng đời của aggregate**, không theo sự tiện lợi của ORM.
5. Phân biệt `cascade REMOVE`, `orphanRemoval` và foreign key `ON DELETE CASCADE`.
6. Thiết kế persistence adapter kiểm soát mapping và collection diff, thay vì `merge` toàn bộ request graph.
7. Kiểm tra version, transaction, outbox và lỗi ràng buộc ở đúng thời điểm.
8. Viết test cho **SQL thực tế, số lần ghi, rollback và concurrency**.

## 2. Bốn lớp trạng thái đừng gộp làm một

Nói “entity đã được lưu” có thể chỉ nhiều trạng thái khác nhau. Cần tách rõ:

| Trạng thái | Nó có nghĩa gì? | Có đồng nghĩa DB đã commit? |
| --- | --- | --- |
| **Domain đã thay đổi** | Aggregate đã chấp nhận một chuyển đổi hợp lệ | Không |
| **ORM persistence context đã thay đổi** | Entity được quản lý có trạng thái mới / một action được xếp lịch | Không |
| **SQL đã được gửi (flush / immediate DML)** | Driver đã thực thi câu INSERT/UPDATE/DELETE trong transaction | Không |
| **Transaction commit thành công** | Các thay đổi giao dịch đã được xác nhận theo DB | Có, đối với phạm vi transaction đó |

Ví dụ `entityManager.persist(newRow)` thường khiến entity trở thành managed và **lên lịch INSERT**. Nhưng INSERT có thể phát ở flush, hoặc sớm hơn do chiến lược tạo ID (chẳng hạn `IDENTITY`) và các điều kiện provider. Không thể khẳng định “persist luôn ghi ngay” hoặc “persist không bao giờ phát SQL trước flush”.

Tương tự, `repository.save(...)` trong một framework có thể gọi `persist`, `merge` hay một cơ chế khác. **Tên method `save` không phải cam kết rằng database đã commit**.

### Một timeline đơn giản

~~~mermaid
sequenceDiagram
    participant App as Application / Use Case
    participant PC as ORM Persistence Context
    participant DB as Database
    App->>PC: load managed CourseRow
    PC->>DB: SELECT
    DB-->>PC: Row data
    App->>PC: rename lesson on managed row
    Note over PC: State marked/recognized as dirty
    App->>PC: flush (explicit or automatic)
    PC->>DB: UPDATE lesson_rows ...
    Note over DB: SQL executed within transaction
    App->>DB: COMMIT transaction
    DB-->>App: Commit success
~~~

Tùy ORM, transaction và ID strategy, thứ tự/timing chính xác có thể khác. Sơ đồ diễn giải **các mốc khái niệm**, không phải lời hứa rằng mọi phiên chạy đúng các lời gọi này.

## 3. Dirty checking là gì và ai sở hữu nó?

**Dirty checking** là khả năng ORM phát hiện thay đổi của entity **được quản lý** rồi đồng bộ thay đổi vào database khi flush. Với Hibernate, các cơ chế có thể bao gồm so sánh snapshot trạng thái ban đầu với hiện tại hoặc theo dõi thay đổi được tối ưu hóa bằng bytecode enhancement; collections cũng có cơ chế theo dõi riêng.

Ví dụ:

~~~java
@Transactional
public void rename(UUID courseId, UUID lessonId, String title) {
    CourseRow row = entityManager.find(CourseRow.class, courseId);
    row.renameLesson(lessonId, title);

    // Không cần gọi entityManager.persist(row) cho row đã managed.
    // Hibernate có thể phát UPDATE khi flush/commit.
}
~~~

**Điều kiện quan trọng:** `row` phải là một **managed JPA entity** nằm trong persistence context đang hoạt động. Nếu `row` là domain object thuần không được ORM quản lý, hoặc là detached entity sau khi context đã đóng, sửa object không tự tạo SQL.

Dirty checking không phải khả năng của “mọi object Java”. Nó cũng không phải cam kết rằng mọi phép đụng chạm object đều phát UPDATE; nếu giá trị cuối cùng bằng giá trị được snapshot và ORM xác định không dirty, thường không cần update.

### Những chi tiết thường bị hiểu nhầm

- `@Transactional` không khiến **mọi class** trở thành managed; entity phải được load/persist/merge đúng cách.
- Thay đổi một **detached** entity không tự flush; cần một operation rõ ràng để áp dụng lại thay đổi.
- `entityManager.merge(detached)` trả về **managed instance**; bản detached truyền vào vẫn detached.
- Một `@Entity` chứa mutable object/custom type có thể cần cấu hình equality/dirty tracking thích hợp. Không mặc định mọi phép thay đổi sâu trong một value object đều được phát hiện giống nhau ở tất cả mapping.
- Collections ORM thường có wrapper/lifecycle riêng; thay hẳn collection reference có thể khác với thay phần tử trong collection.
- JPQL bulk UPDATE/DELETE và native SQL có thể **bỏ qua đường dirty checking thông thường** và làm trạng thái managed trong context trở nên cũ.

## 4. Domain state khác persistence state

Trong Clean Architecture, không nên đánh đồng một JPA entity với aggregate miền chỉ vì cả hai đều gọi là `Course`.

~~~mermaid
flowchart LR
    UI["HTTP/CLI Controller"] --> UC["EditCourse Use Case"]
    UC --> DOMAIN["CourseDraft Aggregate<br/>Domain"]
    UC --> PORT["CourseDraftRepository<br/>Application Port"]
    JPA["JpaCourseDraftRepository<br/>Persistence Adapter"] -.->|"implements"| PORT
    JPA --> MAP["Mapper / Diff"]
    MAP --> ORM["CourseRow + LessonRow<br/>JPA Managed Entities"]
    ORM --> DB[("Database")]
~~~

Ở đây có **hai loại object khác nhau**:

1. **Domain aggregate (`CourseDraft`):** bảo vệ quy tắc nghiệp vụ, không mang `@Entity`, `@OneToMany`, `EntityManager`.
2. **Persistence entity (`CourseRow`):** ánh xạ database, do Hibernate quản lý, có cascade/dirty checking/lazy loading.

Adapter chuyển giữa hai mô hình và điều khiển **khi nào** trạng thái domain được áp dụng vào persistence context. Điều này giúp code nghiệp vụ không tạo SQL vô tình do một method domain trông có vẻ vô hại.

### Hai cách tổ chức cần đánh đổi

| Thiết kế | Ưu điểm | Rủi ro |
| --- | --- | --- |
| **Dùng chung domain entity và JPA entity** | Ít mapper, tiện với CRUD đơn giản | Annotation/proxy/dirty checking/collection semantics có thể lan vào domain |
| **Tách domain model và JPA model** | Ranh giới rõ; domain thuần, dễ unit test; kiểm soát mapping | Thêm code ánh xạ và đồng bộ trạng thái |
| **Hybrid dùng mapping annotation nhưng ẩn framework khỏi use case** | Có thể phù hợp hệ thống vừa | Phải quản lý kỹ dependency và behavioral coupling |

Không có quy định rằng ứng dụng nhỏ bắt buộc dùng hai model. Nhưng khi mục tiêu là **Clean Architecture với domain độc lập hạ tầng**, việc tách persistence model giúp hạn chế việc domain method vô tình thay đổi database.

## 5. Trạng thái entity theo JPA và ảnh hưởng lên thao tác ghi

| Entity state | Cách xuất hiện | Hành vi phổ biến |
| --- | --- | --- |
| **New / transient** | `new CourseRow()`, chưa persist | Không tự được ORM ghi |
| **Managed** | `find()`, query, `persist()`, managed result của `merge()` | Thay đổi được ORM theo dõi; có thể ghi khi flush |
| **Detached** | Context đóng, `detach()`, `clear()` | Thay đổi không tự đồng bộ |
| **Removed** | `remove(managedEntity)` | DELETE được lên lịch/thực hiện theo lifecycle |
| **Deleted row ở DB** | Transaction đã xóa dữ liệu | Khác với trạng thái object trong memory |

### State transitions minh họa

~~~mermaid
stateDiagram-v2
    [*] --> Transient: new entity
    Transient --> Managed: persist
    Managed --> Detached: detach / clear / context closed
    Detached --> Managed: merge returns managed copy
    Managed --> Removed: remove
    Removed --> [*]: delete flush + commit
    Managed --> [*]: transaction/context ends
~~~

Sơ đồ đơn giản hóa trạng thái lifecycle; `merge` **không chuyển chính object detached sang managed** mà tạo/tìm managed copy rồi trả về. `remove` trên entity chỉ đang quản lý; cascade REMOVE và database constraints có thể khiến việc xóa không thành công khi flush/commit.

### Một anti-pattern

~~~java
CourseRow detached = loadInOneTransaction(id);
detached.setTitle("Tên mới");
// Transaction đã đóng; không có dirty checking của context cũ.
return detached;
~~~

Không thể dựa vào một object detached trong controller rồi giả định Hibernate tự cập nhật vào database. Ngược lại, nếu controller còn giữ managed JPA entity qua **Open Session in View**, thao tác ngoài ý muốn có thể trở thành rủi ro coupling lifecycle. Domain và controller nên sử dụng command/result DTO thay vì JPA entity.

## 6. Persistence context, Unit of Work và transaction

Một persistence context JPA theo dõi identity map của các managed entities và những thay đổi dự kiến. Khi dùng Spring với transaction, một persistence context thường được gắn vào transaction và flush trước khi commit theo cấu hình điển hình.

~~~text
Command -> Use case -> Repository adapter -> persistence context
                                          |-- Managed CourseRow
                                          |-- Managed LessonRow
                                          |-- Dirty tracking / action queue
                                          |-- flush -> SQL trong transaction
                                          |-- commit -> transaction xác nhận
~~~

**Persistence context không tự bằng transaction.** Persistence context có thể kéo dài theo cấu hình; transaction quyết định ranh giới atomicity. Cũng không nên hiểu `EntityManager` là một “global repository” có thể gọi tự do từ domain.

### Địa điểm transaction boundary

Các lựa chọn hợp lý:

- Một **transactional application decorator/interceptor** bao quanh use case tại composition root.
- Một **Unit of Work port** do application sở hữu, được adapter triển khai với JPA transaction.
- Một **purpose-built transactional gateway** thực hiện thao tác cần commit nguyên tử.

Không đặt `@Transactional` của Spring vào domain entity nếu mục tiêu là giữ domain độc lập framework.

**Lưu ý Spring proxy:** annotation `@Transactional` thông thường được áp dụng qua proxy; self-invocation trong cùng class có thể không đi qua proxy. Cần test transaction boundaries trong cấu hình runtime thật, không chỉ nhìn annotation rồi kết luận method đã được bao giao dịch.

## 7. Dirty checking xảy ra khi nào?

Một sơ đồ thời gian đơn giản khi dùng JPA/Hibernate:

~~~text
T0: BEGIN transaction.
T1: SELECT course + lesson (các row cần thiết).
T2: Hibernate tạo managed entities và snapshot.
T3: Java code gọi renameLesson -> field title mới.
T4: Một query khác, explicit flush, hoặc transaction commit
    khiến ORM kiểm tra/truyền các thay đổi thích hợp.
T5: UPDATE lesson_rows SET title=... WHERE ... .
T6: COMMIT -> thay đổi có hiệu lực bền theo transaction.
~~~

Ở T3, code chỉ thay đổi object. Tại T4–T5, SQL có thể được sinh; ở T6 database mới xác nhận commit. Nếu transaction rollback sau T5, update không được commit (dù SQL đã được DB thực thi trong transaction).

### Snapshot diff và enhancement

Hibernate có thể đối chiếu trạng thái hiện tại với snapshot lúc load/flush; bytecode enhancement có thể hỗ trợ tối ưu dirty tracking. Không nên viết logic nghiệp vụ phụ thuộc **cách Hibernate nội bộ nhận biết dirty**. Hợp đồng của application là cập nhật hợp lệ được commit đúng, không phải “luôn gọi một setter cụ thể để được coi là dirty”.

### Một phép gán bằng chính giá trị cũ

~~~java
CourseRow row = entityManager.find(CourseRow.class, id);
row.setTitle(row.getTitle());
~~~

Không nên giả định chỉ cần gọi setter là chắc chắn sinh UPDATE. ORM/provider, mapping, enhancer và các listener có thể ảnh hưởng quyết định update. **Nếu cần ghi audit cho một hành động dù giá trị không đổi**, hãy mô hình hóa event/audit operation rõ ràng; đừng dựa vào một no-op setter để “ép” dirty checking.

## 8. Flush là gì và khi nào có thể xảy ra?

**Flush** là quá trình đồng bộ các thay đổi được persistence context quản lý bằng các câu lệnh SQL tương ứng với database. Nó **không phải commit**.

Flush có thể xảy ra:

1. Khi gọi `entityManager.flush()` tường minh.
2. Trước khi transaction commit theo flush mode và môi trường provider.
3. Trước một số query cần thấy thay đổi trong persistence context theo flush mode `AUTO`.
4. Khi provider/ID generation/các API đặc thù buộc SQL được gửi sớm hơn.

Trong JPA, `FlushModeType.AUTO` cho phép provider thực hiện điều cần thiết để kết quả query phản ánh thay đổi trong persistence context; Hibernate có các tối ưu và khác biệt theo JPQL/native SQL/query space. Không tuyên bố **mọi SELECT đều flush**, cũng không tuyên bố **SELECT không bao giờ flush**.

### Flush mode không phải quyền ghi

| Cấu hình | Ý nghĩa gần đúng | Điều cần nhớ |
| --- | --- | --- |
| `AUTO` | Provider flush khi cần trước query/commit theo semantics | SELECT có thể kéo theo UPDATE |
| `COMMIT` | Việc flush thường gắn với commit; query visibility có khác biệt | Không phải lời hứa không có SQL trước commit |
| Hibernate-specific `MANUAL` / `ALWAYS` | Chế độ đặc thù, không phải JPA portable API | Hiểu rõ provider và integration tests |

`@Transactional(readOnly = true)` ở Spring thường là **hint** hoặc cách tối ưu flush/connection tùy cấu hình, **không phải hàng rào bảo mật tuyệt đối chống ghi**. Tính bất biến của query cần được bảo vệ ở thiết kế command/query, quyền DB và test.

## 9. Flush khác commit như thế nào?

~~~mermaid
sequenceDiagram
    participant UC as Use Case
    participant EM as EntityManager
    participant DB as Database
    UC->>EM: mutate managed entity
    UC->>EM: flush()
    EM->>DB: UPDATE rows
    DB-->>EM: SQL accepted
    Note over UC,DB: Transaction chưa commit
    UC->>EM: commit transaction
    EM->>DB: COMMIT
    DB-->>UC: Commit success
~~~

- **Flush thành công:** câu SQL đã được database thực thi/kiểm tra trong phạm vi transaction hiện tại; chưa đồng nghĩa được commit.
- **Commit thành công:** transaction xác nhận trạng thái theo ràng buộc/độ bền của hệ DB.
- **Rollback sau flush:** các thay đổi transactional sẽ bị hoàn tác. Tuy vậy, side effect bên ngoài transaction (email gửi đi, HTTP call, file write) **không được rollback**.
- **Commit có thể thất bại:** deferred constraints, serialization failure hoặc sự cố kết nối vẫn có thể xuất hiện sau một lần flush thành công.
- **SQL có thể phát trước flush tường minh:** chẳng hạn persist với một số ID strategies hoặc thao tác DML trực tiếp.

Không đặt event `CoursePublished` vào broker chỉ vì `flush()` trả về thành công. Nếu transaction rollback sau đó, event đã công bố một sự thật chưa xảy ra.

## 10. Truy vết SQL thay vì đoán từ mã Java

Giả sử có flow:

~~~java
@Transactional
public void editCourse(UUID courseId, UUID lessonId) {
    CourseRow course = entityManager.find(CourseRow.class, courseId);
    course.renameLesson(lessonId, "Giới thiệu thiết kế sạch");

    long count = entityManager.createQuery(
        "select count(c) from CourseRow c", Long.class
    ).getSingleResult();

    // SQL UPDATE có thể đã được flush trước query,
    // tùy flush mode và vùng dữ liệu query ảnh hưởng.
}
~~~

Với Hibernate `AUTO`, một JPQL query có chồng lắp query space liên quan thay đổi có thể kéo theo flush; query không chồng lắp có thể không cần flush sớm. Thay vì khẳng định chính xác chuỗi SQL từ code, **ghi nhận SQL thực tế** và kiểm tra trong integration test.

Một log minh họa:

~~~text
BEGIN
SELECT course_id, ... FROM course_rows WHERE course_id = ?
SELECT lesson_id, title, ... FROM lesson_rows WHERE course_id = ?
-- Java code đổi title, chưa có UPDATE tại dòng setter.
UPDATE lesson_rows SET title = ? WHERE lesson_id = ? AND version = ?
SELECT COUNT(*) FROM course_rows
COMMIT
~~~

Đây là **một kịch bản khả dĩ**, không phải thứ tự áp dụng cho mọi cấu hình. Batching, ID generation, flush mode, lazy loading, trigger và provider optimization có thể thay đổi thứ tự.

### Điều nên đo

- Số câu `INSERT`, `UPDATE`, `DELETE` thực tế.
- Thời điểm chúng xuất hiện tương đối với flush/commit.
- Bảng và row nào bị thay đổi, field nào được gửi.
- Phiên bản và số row affected khi dùng optimistic concurrency.
- SQL xuất hiện do cascade hoặc collection diff.
- Side effect như audit/outbox được tạo đúng **một lần** hay không.
- Query N+1 và các `SELECT` ngoài ý muốn khi mapper đi qua association.

**Kiểm thử “save trả thành công” không chứng minh được rằng không có DELETE phụ ngoài ý muốn.**

## 11. Cascade là lan truyền operation, không phải “đồng bộ mọi thứ”

Trong JPA, cascade mô tả những **lifecycle operations** được lan truyền từ parent đến entity liên quan. Nó không chỉ là “tự động lưu tất cả object trong list” theo nghĩa chung chung.

| CascadeType | Khi parent nhận operation | Ý nghĩa chính |
| --- | --- | --- |
| `PERSIST` | `persist(parent)` | Lan truyền persist tới child liên quan |
| `MERGE` | `merge(parent)` | Lan truyền merge tới child liên quan |
| `REMOVE` | `remove(parent)` | Lan truyền remove tới child liên quan |
| `REFRESH` | `refresh(parent)` | Làm mới child theo mapping |
| `DETACH` | `detach(parent)` | Tách child khỏi persistence context |
| `ALL` | Các operation trên | Bao gồm tất cả, **không chỉ persist** |

**Cascade không đồng nhất với dirty checking:** một **managed child** có field đã thay đổi có thể được dirty checking phát hiện dù quan hệ không khai báo `cascade = MERGE`. Ngược lại, `cascade = MERGE` ảnh hưởng operation `merge(parent)` trên graph detached; không phải công tắc chung để bật dirty checking.

**Cascade cũng không đồng nhất với `FetchType.EAGER`:** cascade quyết định lan truyền lifecycle operation, còn fetch quyết định cách/timing truy xuất dữ liệu. Bật cascade không có nghĩa lúc nào cũng load tất cả children.

### Câu hỏi trước khi bật cascade

1. Parent có thực sự **sở hữu vòng đời** của child không?
2. Xóa parent có đồng nghĩa **xóa child về mặt nghiệp vụ**?
3. Child có thể được tham chiếu hoặc quản lý độc lập ở aggregate khác không?
4. Có cần persist child khi persist parent hay chỉ cần liên kết một entity đã tồn tại?
5. Nếu người dùng gửi một danh sách thiếu phần tử, omission có nghĩa **xóa**, **giữ nguyên** hay **không cung cấp dữ liệu**?

Nếu chưa biết câu trả lời, **không bật `CascadeType.ALL` để “cho chắc”**.

## 12. Chọn cascade theo quyền sở hữu vòng đời của aggregate

Giả sử một **CourseDraft** có danh sách **LessonDraft**. Các bài học nháp chỉ tồn tại như phần nội dung của bản nháp khóa học, không có vòng đời độc lập. Nếu bản nháp bị xóa theo chính sách, các LessonDraft bên trong cũng phải bị xóa.

Trong trường hợp này, cấu hình `PERSIST` cho những LessonRows mới và `orphanRemoval` cho những lesson bị loại khỏi aggregate có thể phù hợp. Tuy nhiên, `REMOVE` hoặc `ALL` vẫn cần xem xét kỹ nếu domain có quy tắc không cho xóa khóa học đã xuất bản, hoặc nếu có dữ liệu lưu trữ ngoài bảng phải giữ lại.

Ngược lại, với quan hệ `Enrollment → Student`:

- Enrollment tham chiếu một Student **đã tồn tại và có vòng đời độc lập**.
- Xóa Enrollment không có nghĩa xóa Student.
- `CascadeType.REMOVE` từ Enrollment sang Student có thể xóa hồ sơ của người học, thậm chí ảnh hưởng các Enrollment khác.
- Việc tạo Enrollment không mặc nhiên tạo một Student mới.

### Bảng quyết định

| Quan hệ | Parent có sở hữu vòng đời child? | Gợi ý cascade | Cảnh báo |
| --- | --- | --- | --- |
| CourseDraft → DraftLesson (thành phần nội dung) | Thường có | `PERSIST`; `orphanRemoval` nếu xóa khỏi root đồng nghĩa xóa child | Chỉ áp dụng nếu domain cho phép xóa bài học |
| Enrollment → Student | Không | Tránh `REMOVE`; thường không cascade | Student tồn tại độc lập |
| Enrollment → CourseOffering | Không | Tránh `REMOVE` | Không xóa Offering khi hủy Enrollment |
| Order → OrderLine (trong mô hình sở hữu hoàn toàn) | Thường có | Có thể `PERSIST` và orphanRemoval | Kiểm tra nghĩa vụ lưu lịch sử kế toán |
| Course ↔ Tag (many-to-many shared) | Không | Không cascade `REMOVE` | Tag có thể được nhiều khóa dùng chung |
| Document → Revision (cần audit) | Có quan hệ nhưng vòng đời lịch sử đặc biệt | Chọn theo retention policy | Orphan deletion có thể vi phạm audit |

**Cascade không thay thế domain invariant.** Một model có `orphanRemoval = true` vẫn phải kiểm tra liệu người dùng có quyền xóa bài học, bài học đã xuất bản có được xóa hay chỉ được archive.

## 13. Ví dụ JPA mapping: parent–child đúng ranh giới

Đây là **persistence model của adapter**, không phải entity domain. Ví dụ JPA/Hibernate dùng assigned UUID, field access và collection được điều khiển qua method. Các import JPA tiêu chuẩn được rút gọn trong snippet.

~~~java
// adapters/persistence/jpa/CourseRow.java
import jakarta.persistence.*;
import java.util.*;

@Entity
@Table(name = "course_drafts")
public class CourseRow {
    @Id
    @Column(name = "course_id", nullable = false)
    private UUID id;

    @Version
    private long version;

    @Column(name = "title", nullable = false)
    private String title;

    @Column(name = "published", nullable = false)
    private boolean published;

    @OneToMany(
        mappedBy = "course",
        cascade = CascadeType.PERSIST,
        orphanRemoval = true
    )
    private List<LessonRow> lessons = new ArrayList<>();

    protected CourseRow() {
        // JPA constructor.
    }

    public CourseRow(UUID id, String title) {
        this.id = Objects.requireNonNull(id);
        this.title = Objects.requireNonNull(title);
    }

    public UUID id() { return id; }
    public long version() { return version; }
    public String title() { return title; }
    public boolean published() { return published; }

    public List<LessonRow> lessons() {
        return Collections.unmodifiableList(lessons);
    }

    public void renameCourse(String nextTitle) {
        this.title = Objects.requireNonNull(nextTitle);
    }

    public void renameLesson(UUID lessonId, String nextTitle) {
        for (LessonRow lesson : lessons) {
            if (lesson.id().equals(lessonId)) {
                lesson.rename(nextTitle);
                return;
            }
        }
        throw new NoSuchElementException("LESSON_NOT_FOUND");
    }

    public void addLesson(LessonRow lesson) {
        Objects.requireNonNull(lesson);
        if (lesson.course() != null) {
            throw new IllegalStateException(
                "Lesson already belongs to a course"
            );
        }
        lessons.add(lesson);
        lesson.attachTo(this);
    }

    public void removeLesson(LessonRow lesson) {
        if (lessons.remove(lesson)) {
            lesson.detachFromCourse();
        }
    }
}
~~~

~~~java
// adapters/persistence/jpa/LessonRow.java
import jakarta.persistence.*;
import java.util.*;

@Entity
@Table(name = "lesson_rows")
public class LessonRow {
    @Id
    @Column(name = "lesson_id", nullable = false)
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "course_id", nullable = false)
    private CourseRow course;

    @Column(name = "title", nullable = false)
    private String title;

    protected LessonRow() {}

    public LessonRow(UUID id, String title) {
        this.id = Objects.requireNonNull(id);
        this.title = Objects.requireNonNull(title);
    }

    public UUID id() { return id; }
    public CourseRow course() { return course; }
    public String title() { return title; }

    void attachTo(CourseRow owner) {
        course = Objects.requireNonNull(owner);
    }

    void detachFromCourse() {
        course = null;
    }

    public void rename(String nextTitle) {
        title = Objects.requireNonNull(nextTitle);
    }
}
~~~

**Điểm cần chú ý:**

- `CourseRow` sở hữu **quyền điều khiển collection** ở mã Java, trong khi `LessonRow.course` là **owning side của foreign key** theo JPA vì `@ManyToOne` đặt `@JoinColumn`.
- `mappedBy = "course"` chỉ ra collection phía parent là inverse side; nó không có nghĩa Hibernate tự đồng bộ cả hai đầu của quan hệ Java bất kể code viết gì.
- `addLesson` và `removeLesson` cố ý cập nhật **cả collection và quan hệ ở child**.
- `orphanRemoval = true` thể hiện rằng Lesson được bỏ khỏi association là orphan cần xóa trong lifecycle tương ứng.
- `cascade = PERSIST` giúp persist newly associated Lesson khi persist Course mới.
- Không bật `CascadeType.ALL` theo thói quen. Ở đây việc sửa child managed được dirty checking phát hiện; ta không cần `MERGE` cho chiến lược update managed-row đang dùng.

### Không chuyển Lesson từ Course này sang Course khác bằng thao tác tùy ý

Khi `orphanRemoval` áp dụng, xóa khỏi parent cũ có thể lên lịch DELETE. Gắn lại vào parent khác trong cùng transaction **không phải một phép chuyển owner an toàn và portable**. Nếu nghiệp vụ cho chuyển lesson, cần một workflow/domain operation và mapping cụ thể, được integration test cho provider, thay vì coi `remove + add` luôn tương đương `UPDATE foreign key`.

## 14. Cascade REMOVE, orphanRemoval và ON DELETE CASCADE là ba cơ chế khác nhau

### 14.1. CascadeType.REMOVE

~~~java
@OneToMany(
    mappedBy = "course",
    cascade = CascadeType.REMOVE
)
private List<LessonRow> lessons;
~~~

Khi gọi `entityManager.remove(course)` trên managed Course, JPA sẽ lan truyền remove đến children theo mapping. **Không** có nghĩa một Lesson bị bỏ khỏi list sẽ tự bị xóa, vì thao tác bỏ khỏi list khác với `remove(parent)`.

### 14.2. orphanRemoval = true

~~~java
@OneToMany(
    mappedBy = "course",
    orphanRemoval = true
)
private List<LessonRow> lessons;
~~~

Khi association đến child bị cắt theo semantics JPA, ORM có thể xếp lịch **DELETE child orphan** khi flush. JPA cũng quy định orphan removal không phải cơ chế để chuyển/reassign một entity orphan sang parent khác.

### 14.3. FOREIGN KEY ON DELETE CASCADE

~~~sql
ALTER TABLE lesson_rows
ADD CONSTRAINT fk_lesson_course
FOREIGN KEY (course_id)
REFERENCES course_drafts(course_id)
ON DELETE CASCADE;
~~~

Khi database xóa row parent, database tự xóa rows con theo foreign key action. Đây là **cơ chế database**, không phải JPA lifecycle cascade:

- Có thể xảy ra cả khi xóa parent bằng raw SQL ngoài ORM.
- Hibernate/JPA có thể không phát từng lệnh DELETE child hoặc các lifecycle callbacks tương ứng.
- Persistence context đang giữ children có thể bị stale nếu DB xóa trực tiếp mà ORM không biết.
- Audit/callback/event behavior có thể khác với `CascadeType.REMOVE`.

### So sánh chính xác

| Hành động | Cascade REMOVE | orphanRemoval | DB ON DELETE CASCADE |
| --- | --- | --- | --- |
| `entityManager.remove(parent)` | Lan truyền JPA remove | Có thể xóa children do phụ thuộc lifecycle | Xóa rows con khi FK có action |
| Bỏ child khỏi collection | Không phải trigger xóa chỉ nhờ REMOVE | Có thể tạo DELETE orphan | Không tự tác động nếu parent row không bị xóa |
| Raw SQL DELETE parent | Không được JPA gọi | Không được JPA gọi | Có nếu FK cấu hình |
| JPA callbacks trên child | Có thể chạy theo remove path phù hợp | Có thể chạy theo orphan remove path | Không đảm bảo JPA callback |
| Khả năng thay thế lẫn nhau | Không | Không | Không |

**Không bật cả ba chỉ để “chắc chắn xóa được” mà không kiểm tra SQL, callback, retention policy và constraint**. Nhiều lớp xóa có thể tương tác không như dự đoán.

## 15. Orphan removal: yêu cầu xóa phải có nghĩa nghiệp vụ

Giả sử một `CourseDraft` có ba Lesson: A, B, C. HTTP PATCH chỉ gửi thông tin đổi tiêu đề của A:

~~~json
{
  "lessons": [
    { "id": "A", "title": "Tiêu đề mới" }
  ]
}
~~~

Nếu mapper hiểu payload là **toàn bộ collection thay thế**, nó có thể xóa B và C do `orphanRemoval = true`. Nhưng nếu contract PATCH nói “chỉ cập nhật các field được gửi”, B và C phải được giữ nguyên.

Đây là lỗi **mất semantics input** dẫn tới tác dụng ghi nguy hiểm.

### Phân biệt PUT replacement và PATCH modification

| Hợp đồng | Body chỉ có A | Điều đúng |
| --- | --- | --- |
| PUT full replacement của lesson list | Có thể muốn xóa B, C | Chỉ sau khi xác nhận quyền và rule xóa |
| PATCH chỉnh lesson A | B, C không được đụng tới | Chỉ update A |
| Command `RemoveLesson` | Xóa đúng lesson được chỉ định | Domain guard + persistence delete |
| Read/list DTO chỉ chứa A vì pagination | Không có ý định ghi | Tuyệt đối không merge như full aggregate |

Một cách an toàn là **đặt tên hành động**: `RenameLessonCommand`, `RemoveDraftLessonCommand`, `ReorderLessonsCommand` thay vì “`updateCourse(dto)` rồi merge mọi field”.

### Một phép biến đổi nguy hiểm

~~~java
// SAI: partial DTO bị coi là toàn bộ đồ thị.
CourseRow detached = mapper.fromRequest(request);
entityManager.merge(detached);
~~~

Nếu detached graph thiếu children, cascade MERGE và orphanRemoval có thể gây cập nhật/xóa ngoài ý muốn, tùy mapping và provider. Hãy **load managed aggregate**, áp dụng **một domain operation có guard** và map **chính thay đổi được phép**, thay vì merge một đồ thị do client tạo.

## 16. Collection ownership và kiểm soát dirty checking

Với một association hai chiều:

~~~java
course.getLessons().add(lesson);
~~~

chưa chắc đủ nếu owning side `lesson.course` không được set. Hibernate có thể bỏ qua mối liên kết cần ghi, tạo foreign key null hoặc hành vi không như mong đợi.

**Method điều khiển association** nên bảo vệ hai đầu:

~~~java
public void addLesson(LessonRow child) {
    if (child.course() != null) {
        throw new IllegalStateException("Already attached");
    }
    lessons.add(child);
    child.attachTo(this);
}
~~~

Không trả `List<LessonRow>` có thể mutate trực tiếp cho mọi caller khi muốn kiểm soát lifecycle.

### Không thay nguyên collection wrapper khi đang managed

~~~java
// Dễ gây lỗi / ghi ngoài ý muốn tùy mapping và Hibernate:
managedCourse.setLessons(new ArrayList<>(incomingLessons));
~~~

Với Hibernate và `orphanRemoval = true`, việc thay reference của persistent collection có thể khiến ORM cho rằng collection cũ không còn được owner tham chiếu, hoặc đánh dấu children là orphan. Thực hành an toàn hơn cho mapping kiểu này là **giữ collection managed và áp dụng diff** qua các method add/remove/rename có ý nghĩa, đồng thời kiểm tra SQL phát sinh.

**Không nhầm collection “danh sách trong UI” với collection thực sự thuộc aggregate.** Reorder, pagination, filter và hidden items của UI không được tự chuyển thành xóa rows.

## 17. Domain aggregate thuần để tách chính sách xóa và đổi tên

Ta định nghĩa domain model độc lập JPA cho một CourseDraft nhỏ. Các bài học nháp là value-like data với ID ổn định; trong một domain phức tạp chúng có thể là child entities của aggregate.

~~~java
// domain/LessonDraft.java
import java.util.*;

public record LessonDraft(UUID id, String title) {
    public LessonDraft {
        Objects.requireNonNull(id);
        Objects.requireNonNull(title);
        if (title.isBlank() || title.length() > 120) {
            throw new IllegalArgumentException("INVALID_LESSON_TITLE");
        }
    }
}
~~~

~~~java
// domain/CourseDraft.java
import java.util.*;

public final class CourseDraft {
    private final UUID id;
    private final boolean published;
    private final List<LessonDraft> lessons;

    private CourseDraft(
        UUID id,
        boolean published,
        List<LessonDraft> lessons
    ) {
        this.id = Objects.requireNonNull(id);
        this.published = published;
        this.lessons = List.copyOf(lessons);

        if (this.lessons.size() > 50) {
            throw new IllegalArgumentException("TOO_MANY_LESSONS");
        }

        Set<UUID> ids = new HashSet<>();
        for (LessonDraft l : this.lessons) {
            if (!ids.add(l.id())) {
                throw new IllegalArgumentException(
                    "DUPLICATE_LESSON_ID"
                );
            }
        }
    }

    public static CourseDraft restore(
        UUID id,
        boolean published,
        List<LessonDraft> lessons
    ) {
        return new CourseDraft(id, published, lessons);
    }

    public UUID id() { return id; }
    public boolean published() { return published; }
    public List<LessonDraft> lessons() { return lessons; }

    public CourseDraft renameLesson(UUID lessonId, String title) {
        List<LessonDraft> next = new ArrayList<>();
        boolean found = false;

        for (LessonDraft lesson : lessons) {
            if (lesson.id().equals(lessonId)) {
                next.add(new LessonDraft(lesson.id(), title));
                found = true;
            } else {
                next.add(lesson);
            }
        }

        if (!found) throw new IllegalArgumentException("LESSON_NOT_FOUND");
        return new CourseDraft(id, published, next);
    }

    public CourseDraft removeDraftLesson(UUID lessonId) {
        if (published) {
            throw new IllegalStateException(
                "PUBLISHED_LESSON_CANNOT_BE_REMOVED"
            );
        }

        List<LessonDraft> next = lessons.stream()
            .filter(l -> !l.id().equals(lessonId))
            .toList();

        if (next.size() == lessons.size()) {
            throw new IllegalArgumentException("LESSON_NOT_FOUND");
        }

        return new CourseDraft(id, published, next);
    }
}
~~~

Các invariant của ví dụ:

- CourseDraft có tối đa 50 bài học.
- ID bài học không bị trùng trong một aggregate.
- Lesson title không rỗng, tối đa 120 ký tự.
- Bài học trong Course đã xuất bản không được **xóa** bằng command này.
- Rename chỉ đổi một lesson có ID tồn tại.

Không có `@Entity`, `CascadeType` hay `EntityManager` trong domain. Vì vậy `CourseDraft.removeDraftLesson` chỉ là **chuyển đổi nghiệp vụ trong memory**; nó không tự phát DELETE.

### Quyền xóa và quyền sửa không đồng nghĩa

Trong hệ thống thật, domain/application còn cần kiểm tra actor và phiên bản aggregate. Domain method kiểm tra invariant trạng thái, còn use case kiểm tra actor có quyền sửa course. Adapter không được quyết định “giảng viên này có quyền” dựa trên một thuộc tính SQL rời rạc nếu application đã có policy.

## 18. Mapper có chủ đích: managed row ↔ domain aggregate

**Đọc:** persistence adapter tải CourseRow + lessons theo phạm vi cần, chuyển thành CourseDraft sau khi validate. **Ghi:** use case tạo CourseDraft mới bằng domain operation, adapter tải managed row và áp dụng một diff có kiểm soát.

~~~mermaid
flowchart LR
    DB[("course_drafts + lesson_rows")] --> JPA["Managed CourseRow / LessonRow"]
    JPA -->|"map to domain"| DOMAIN["CourseDraft Aggregate"]
    DOMAIN -->|"rename/remove via domain method"| NEXT["Updated CourseDraft"]
    NEXT -->|"controlled diff in adapter"| JPA
    JPA -->|"dirty checking / orphan removal at flush"| DB
~~~

Ví dụ mapper đọc:

~~~java
// adapters/persistence/jpa/CourseRowMapper.java
import java.util.*;

public final class CourseRowMapper {
    public CourseDraft toDomain(CourseRow row) {
        List<LessonDraft> lessonDrafts = row.lessons().stream()
            .map(r -> new LessonDraft(r.id(), r.title()))
            .toList();

        return CourseDraft.restore(
            row.id(),
            row.published(),
            lessonDrafts
        );
    }
}
~~~

**Chú ý:** `published` được lấy trực tiếp từ `CourseRow.published()` đã được persistence adapter tải từ cột tương ứng. Không lấy cờ từ request hoặc “đoán” `published=false` để vượt chính sách xóa lesson. Phần code minh họa hình dạng mapper; implementation production còn cần xác minh toàn bộ schema và trạng thái liên quan.

### Mapper áp dụng diff, không merge graph từ request

~~~java
// adapters/persistence/jpa/CourseRowMapper.java (tiếp theo)
public void applyDraft(
    CourseDraft desired,
    CourseRow managed
) {
    if (!managed.id().equals(desired.id())) {
        throw new IllegalArgumentException("WRONG_AGGREGATE");
    }

    Map<UUID, LessonRow> missingFromDesired =
        new HashMap<>();

    for (LessonRow row : managed.lessons()) {
        missingFromDesired.put(row.id(), row);
    }

    for (LessonDraft lesson : desired.lessons()) {
        LessonRow existing =
            missingFromDesired.remove(lesson.id());

        if (existing != null) {
            if (!existing.title().equals(lesson.title())) {
                existing.rename(lesson.title());
            }
        } else {
            managed.addLesson(
                new LessonRow(lesson.id(), lesson.title())
            );
        }
    }

    for (LessonRow orphan : missingFromDesired.values()) {
        managed.removeLesson(orphan);
    }
}
~~~

Đoạn code trên nằm **ở persistence adapter**, không phải domain. Nó đảm bảo:

- Lesson giữ nguyên ID và title không bị sửa vô ích.
- Lesson đổi title được cập nhật trên managed entity, dirty checking sẽ áp dụng khi cần.
- Lesson mới được gắn vào parent qua method cập nhật owning side; `cascade PERSIST` xử lý row mới theo mapping/lifecycle thích hợp.
- Lesson bị xóa khỏi aggregate một cách có chủ đích mới bị remove khỏi managed collection, để `orphanRemoval` phát DELETE.

**Quan trọng:** `applyDraft` coi `desired.lessons()` là **snapshot đầy đủ của aggregate đã được domain cho phép chỉnh sửa**. Không truyền thẳng một request PATCH thiếu children làm `desired`. Nếu domain có nhiều loại child khác nhau, thứ tự và duplicate rules phức tạp hơn, phải mở rộng mapper và test phù hợp.

### Cascade PERSIST cho child mới trong managed parent

Khi parent đã managed, việc thêm một transient child vào association có `cascade = PERSIST` có thể được Hibernate/JPA xử lý trong đợt flush theo cascade persist semantics, nhưng những chi tiết về thời điểm thực thi có phụ thuộc provider/mapping. Nếu hệ thống cần tính portable rất cao hoặc lifecycle đặc biệt, adapter có thể gọi `entityManager.persist(child)` tường minh sau khi thiết lập association; **không đưa lời gọi đó vào domain**.

## 19. Vì sao không mặc định merge một graph detached?

`EntityManager.merge(detached)` không phải “cập nhật đúng những field người dùng đã chọn”. Nó sao chép trạng thái từ detached entity graph theo mapping/cascade sang managed representation; một số trường hợp khiến child mới được insert, children cũ bị bỏ, collections bị đồng bộ hoặc toàn bộ hàng bị cập nhật nhiều hơn dự kiến.

### Ví dụ dễ sai

~~~java
// Request chỉ muốn đổi tên khóa học, không cung cấp lessons.
CourseRow detached = requestMapper.toRow(requestBody);
CourseRow managed = entityManager.merge(detached);
~~~

Nếu `detached.lessons` là empty list vì request không chứa lessons, code không thể phân biệt:

- “Người dùng muốn xóa toàn bộ lessons”.
- “Người dùng không gửi lessons; giữ nguyên”.
- “Mapper không tải lessons vì lazy / projection”.

Tùy `cascade MERGE`, `orphanRemoval` và state của collection, việc merge có thể gây ghi/xóa bất ngờ.

### Chiến lược thay thế

1. Controller parse request thành **command cụ thể** như `RenameLesson`.
2. Use case tải domain aggregate qua repository.
3. Domain thực thi hành vi có guard.
4. Persistence adapter tải managed row và áp dụng **diff cho aggregate/operation hợp lệ**.
5. Version check phát hiện thay đổi đồng thời.
6. Flush/commit xảy ra trong transaction boundary rõ ràng.

**Merge không phải API cấm dùng.** Nó phù hợp khi thực sự có detached graph đầy đủ và đã xác nhận semantics cascade, ownership, version, orphan handling. Nhưng không nên dùng như một “máy làm CRUD” từ input chưa xác minh.

## 20. Một lần save không nhất thiết chỉ có một câu SQL

Giả sử CourseDraft có năm lessons. Người dùng đổi tên một lesson, thêm một lesson và xóa một lesson (được phép vì course chưa published).

Adapter áp dụng diff vào managed graph; Hibernate có thể phát:

~~~sql
UPDATE lesson_rows
SET title = ?
WHERE lesson_id = ?;

INSERT INTO lesson_rows (lesson_id, course_id, title)
VALUES (?, ?, ?);

DELETE FROM lesson_rows
WHERE lesson_id = ?;
~~~

Đây là **kịch bản minh họa**, không phải output SQL cố định cho mọi Hibernate configuration. Class `LessonRow` ở phần trước chưa có `@Version`, nên ví dụ chỉ dùng WHERE ID. Nếu bổ sung version cho child thì UPDATE có thể có version predicate; nếu aggregate root version phải thay đổi khi child đổi, cần cơ chế bảo đảm version của root.

### Vấn đề version trên collection

**Một điểm quan trọng:** sửa `LessonRow.title` có thể không tự tăng `CourseRow.version` nếu CourseRow không được Hibernate coi là dirty cho thay đổi child đó. Nếu use case dựa vào **root version** để chặn hai command sửa đồng thời toàn aggregate, cần:

- Một cơ chế yêu cầu **tăng version root** khi chỉnh child (`OPTIMISTIC_FORCE_INCREMENT` hoặc cập nhật root có chủ đích theo provider).
- Hoặc version riêng trên child cộng với contract concurrency khác.
- Hoặc transaction locking/coordinator cho tập thay đổi liên quan.

Không tự kết luận `@Version` trên root bảo vệ mọi thay đổi sâu trong graph. Phải có **integration test hai transaction sửa child đồng thời**.

### Đếm SQL cần gắn với thao tác

Một command “RenameLesson” đáng ra không nên xóa/insert lại cả danh sách lessons. Nếu mapper rebuild collection và Hibernate DELETE/INSERT tất cả rows, dữ liệu có thể mất ID ổn định, phá tham chiếu và gây auditing sai. Đếm SQL là phép kiểm tra thực tế cho **tác dụng ngoài ý định** chứ không chỉ là tối ưu hiệu năng.

## 21. Dirty checking, bulk update và trạng thái stale

Các thao tác JPQL bulk UPDATE/DELETE và native SQL có thể cập nhật database **mà không đồng bộ các managed entities hiện có**.

~~~java
CourseRow row = entityManager.find(CourseRow.class, id);

// Native SQL hoặc bulk JPQL sửa row tương ứng trong DB.
entityManager.createQuery(
    "update CourseRow c set c.title = :title where c.id = :id"
)
.setParameter("title", "Tên mới")
.setParameter("id", id)
.executeUpdate();

// Object row đang managed có thể vẫn giữ title cũ.
String possiblyStale = row.title();
~~~

**Bulk JPQL DML** không dùng cơ chế dirty checking và lifecycle callbacks của từng managed entity như thao tác entity thông thường; cũng cần đặc biệt chú ý optimistic version. Việc kết hợp bulk update với managed graph cùng transaction có thể tạo lost update hoặc dữ liệu đọc sai.

Các cách xử lý tùy trường hợp:

- `flush()` các thay đổi đang pending trước bulk operation nếu cần thứ tự nhất quán.
- `clear()`/`refresh()` các entities liên quan theo đúng provider semantics để tránh dùng state cũ.
- Không thực hiện bulk DML trong transaction đang giữ nhiều managed entities liên quan nếu không có kế hoạch rõ.
- Dùng version predicate/version increment tường minh khi bulk update phải tôn trọng optimistic concurrency.

**Không dùng một câu SQL bulk để lách domain invariant**. Nếu business rule phụ thuộc vòng đời của từng aggregate, cần một workflow/algorithm có thể bảo vệ invariant, không chỉ vì một UPDATE SQL ngắn hơn.

## 22. Read-only query và lazy loading không phải vùng an toàn tuyệt đối

Một method đặt tên `getCourseDetails` đôi khi khiến SQL ghi xuất hiện nếu:

- Có managed entity đã dirty trước đó trong cùng transaction.
- Query mới làm provider flush pending changes trong `AUTO` mode.
- Một mapper gọi getter trên lazy association gây thêm SELECT và kích hoạt code có side effect trong callback/helper.
- Một service khác trong cùng transaction đã gọi setter lên managed graph.
- Một bulk/native operation đã làm trạng thái context stale.

### Transaction read-only không phải cơ chế phân quyền

`@Transactional(readOnly = true)` có thể ảnh hưởng flush mode và JDBC connection hints trong Spring/Hibernate tùy cấu hình, nhưng nó **không thay thế**:

- DB account chỉ có quyền SELECT cho các hệ thống đọc thuần khi cần.
- Ranh giới command/query tách biệt.
- Test xác nhận không có INSERT/UPDATE/DELETE.
- Loại bỏ domain mutation trong đường query.

### Lazy loading và N+1

Một mapper đi qua `course.lessons()` của 100 CourseRows có thể gây 100 SELECT thêm nếu không fetch phù hợp. Tối ưu ở adapter bằng fetch join/entity graph/batch size/projection; **không đổi domain aggregate thành JPA proxy** chỉ để tiện lazy loading.

**Không nên bật `FetchType.EAGER` toàn hệ thống** để “chắc có dữ liệu”; nó có thể tạo graph lớn và SQL khó kiểm soát. Tối ưu fetch là vấn đề của persistence adapter/query design.

## 23. Transaction boundary: trả kết quả khi nào là an toàn?

Một use case gọi repository để sửa CourseDraft. Nếu persistence adapter chỉ thay các managed fields rồi trả về `saved`, caller có thể hiểu lầm rằng transaction đã commit. Nhưng framework có thể **flush/commit sau khi method được bao transaction trả về**, và lỗi constraint hoặc concurrency vẫn có thể phát sinh.

### Ba mức kết quả cần phân biệt

| Kết quả tại thời điểm gọi | Có thể nói gì? | Chưa thể nói gì? |
| --- | --- | --- |
| Domain method thành công | Invariant của aggregate đã cho phép thay đổi | DB đã ghi |
| Mapper áp dụng vào managed row | Persistence context đã nhận trạng thái dự kiến | SQL đã thực thi / commit |
| `flush()` không ném lỗi | Những SQL phát tại flush đã được DB chấp nhận trong transaction | Commit chắc chắn thành công |
| Transaction manager trả thành công sau commit | Trạng thái transaction đã được xác nhận | Message/email hậu commit chắc chắn đã gửi |

### Transaction ở đâu trong Clean Architecture?

Một mô hình dễ quản lý:

~~~mermaid
flowchart TD
    CTRL["Controller / Message Handler"] --> DEC["Transactional Use Case Decorator"]
    DEC --> UC["EditCourseDraft Use Case"]
    UC --> PORT["CourseDraftRepository Port"]
    JPA["JPA Repository Adapter"] -.-> PORT
    JPA --> EM["EntityManager / Persistence Context"]
    EM --> DB[("Database Transaction")]
    DEC --> RES["Return result only after<br/>transaction boundary succeeds"]
~~~

**Ứng dụng không cần import `@Transactional`** nếu transaction được mở bởi một decorator ở composition root hoặc một port `TransactionRunner` được hiện thực trong infrastructure. Với một số hệ thống, việc đặt annotation trên application service là đánh đổi thực dụng, nhưng để giữ Dependency Rule chặt, annotation framework nên nằm ở vùng adapter/bootstrap.

### Pseudocode decorator thực thi transaction

~~~typescript
// application/ports/transaction-runner.ts
export interface TransactionRunner {
  run<T>(work: () => Promise<T>): Promise<T>;
}

// infrastructure/transactions/example.ts (conceptual)
export class TransactionalCourseEditor {
  constructor(
    private readonly transaction: TransactionRunner,
    private readonly useCase: EditCourseDraft
  ) {}

  execute(command: EditCourseDraftCommand) {
    return this.transaction.run(
      () => this.useCase.execute(command)
    );
  }
}
~~~

Đoạn code trên minh họa **ranh giới**, không phải transaction implementation có sẵn. Implementation phải bảo đảm mọi repository gọi trong callback sử dụng **cùng transaction/persistence context**, rollback khi lỗi, commit trước khi Promise trả thành công.

Nếu use case gọi hai repository qua hai connection tự commit riêng, một lớp `transaction.run` hình thức **không tạo ra** atomicity chung.

## 24. Cập nhật aggregate root version khi sửa child

Một rủi ro hay bị bỏ qua: khóa học có `@Version` trên CourseRow, nhưng người dùng sửa chỉ `LessonRow.title`. Hibernate có thể cập nhật row của child mà **không tăng version của CourseRow** tùy loại association, loại dirty change và mapping.

Nếu hợp đồng repository là “mọi edit của CourseDraft aggregate đều phải kiểm tra root version”, cần bảo vệ rõ:

1. Tải root bằng `EntityManager.find` hoặc query thích hợp.
2. Kiểm tra expected version trên root.
3. Áp dụng domain operation và controlled diff.
4. Yêu cầu optimistic lock/version increment trên root khi cần.
5. Flush và đảm bảo optimistic lock exception được chuyển thành conflict.
6. Commit transaction trước khi công bố hoàn tất.

### Minh họa cho JPA/Hibernate

~~~java
// adapters/persistence/jpa/CourseDraftEditGateway.java
import jakarta.persistence.*;

public final class CourseDraftEditGateway {
    private final EntityManager em;
    private final CourseRowMapper mapper;

    public CourseDraftEditGateway(
        EntityManager em,
        CourseRowMapper mapper
    ) {
        this.em = em;
        this.mapper = mapper;
    }

    // Caller/decorator phải cung cấp transaction đang hoạt động.
    public void stageRename(
        java.util.UUID courseId,
        java.util.UUID lessonId,
        String nextTitle,
        long expectedVersion
    ) {
        CourseRow row = em.find(CourseRow.class, courseId);
        if (row == null) throw new CourseNotFound();

        if (row.version() != expectedVersion) {
            throw new CourseVersionConflict();
        }

        CourseDraft current = mapper.toDomain(row);
        CourseDraft changed =
            current.renameLesson(lessonId, nextTitle);

        mapper.applyDraft(changed, row);

        // Buộc root version tiến lên khi thao tác được coi là
        // sửa aggregate root, kể cả chỉ child field dirty.
        em.lock(row, LockModeType.OPTIMISTIC_FORCE_INCREMENT);

        // Có thể kích hoạt SQL/exception ngay trong transaction.
        em.flush();
    }
}
~~~

`CourseNotFound`/`CourseVersionConflict` là các exception ứng dụng minh họa, phải được định nghĩa hoặc thay bằng result union trong dự án thật. Trạng thái `published` được mapper lấy từ CourseRow đã tải, không cho caller tự khai. Một gateway production phải kiểm tra chính sách sửa khóa đã xuất bản theo từng hành động, không chỉ trông đợi annotation ORM.

**Vì sao kiểm tra version trước khi map chưa đủ?** Hai transaction có thể cùng thấy version 4; nếu không có optimistic locking SQL ở lúc flush/commit, cả hai có thể ghi thành công. `OPTIMISTIC_FORCE_INCREMENT` buộc Hibernate/JPA thực hiện cơ chế version check/update tại flush/commit, tạo conflict khi snapshot cũ không hợp lệ.

### Tránh phát version update vô ích

Nếu command là no-op (đổi title thành đúng title cũ), nghiệp vụ cần định nghĩa có coi đó là một edit và tăng version hay không. Không mặc định force increment trên mọi read/query hoặc command không thay đổi. Có thể so sánh domain state trước và sau rồi chỉ tăng version khi có thay đổi có nghĩa.

## 25. Lỗi constraint có thể xuất hiện ở flush hoặc commit

Một số lỗi SQL không xuất hiện tại dòng sửa object:

~~~java
@Transactional
public void rename(CourseRow course, String title) {
    course.renameCourse(title);
    // Tại đây title có thể vi phạm UNIQUE constraint ở DB.
    // Setter không nhất thiết phát sinh lỗi SQL.

    entityManager.flush();
    // Unique violation có thể xuất hiện tại đây.
    // Một số deferred constraints có thể lỗi tại commit sau đó.
}
~~~

Bảng phân loại:

| Lỗi | Có thể xuất hiện khi nào? | Cách xử lý ở boundary |
| --- | --- | --- |
| Domain title rỗng | Khi domain factory/method kiểm tra | Invalid command / domain rejection |
| Unique constraint | Flush/commit theo DB/constraint | Map đúng business conflict nếu đã xác nhận nghĩa constraint |
| Foreign key | Flush/commit | Có thể là integrity failure, không mặc định “not found” |
| Version stale | Flush/commit, optimistic lock failure | Conflict theo hợp đồng repository |
| Deadlock / serialization | Thực thi SQL/commit | Retry toàn transaction có kiểm soát |
| Connection timeout | Trong query/flush/commit | Lỗi hạ tầng; có thể chưa biết commit |
| Event publication lỗi | Sau commit nếu publish tách rời | Workflow/outbox, không sửa outcome business tùy tiện |

**Không nên bắt mọi `PersistenceException` rồi trả `COURSE_ALREADY_EXISTS`.** Ngay cả hai constraint UNIQUE trong cùng table cũng có thể biểu diễn các business rules khác nhau; phải phân loại constraint cụ thể và tránh lộ thông tin chi tiết DB ra ngoài API.

### Bắt exception không đồng nghĩa transaction còn dùng được

Sau một số lỗi JPA/Hibernate, persistence context/transaction có thể bị đánh dấu rollback-only hoặc không còn đáng tin cậy để tiếp tục. Thông thường phải **rollback và bắt đầu một transaction mới** để xử lý tiếp thay vì nuốt lỗi trong cùng transaction rồi gọi thêm repository.

### “Unknown commit result”

Nếu DB commit nhưng kết nối mất trước khi ứng dụng nhận ACK, ứng dụng không thể luôn biết chắc đã commit hay chưa. Retry phải dùng business key/operation ID và idempotency thích hợp; không tự báo “lưu thất bại nên chắc không có row”.

## 26. Lifecycle callbacks và domain events không cùng thời điểm

JPA cung cấp callback như `@PrePersist`, `@PostPersist`, `@PreUpdate`, `@PostUpdate`, `@PreRemove`. Chúng liên quan vòng đời persistence, có thể xảy ra trong khi flush/SQL đang được xử lý **trước khi transaction commit thành công**.

### Sai lầm: gửi email ngay trong callback

~~~java
@Entity
public class CourseRow {
    // ...
    @PostUpdate
    void afterUpdate() {
        // KHÔNG nên gửi email hay HTTP request ở đây.
        // Transaction hiện tại vẫn có thể rollback.
    }
}
~~~

Một event `CoursePublished` có ý nghĩa nghiệp vụ phải chỉ được công bố như một sự thật **sau commit**. Để không mất event khi process crash giữa DB commit và broker publish, có thể dùng **transactional outbox**.

### Outbox minh họa

~~~mermaid
sequenceDiagram
    participant UC as PublishCourse Use Case
    participant AD as Persistence Adapter
    participant DB as Database Transaction
    participant R as Outbox Relay
    participant B as Broker
    participant C as Consumer

    UC->>AD: request publish
    AD->>DB: Update course + INSERT outbox event
    DB-->>AD: Commit success
    AD-->>UC: Published
    R->>DB: Poll unpublished outbox
    R->>B: Publish CoursePublished
    B-->>C: Delivery may repeat
    C->>C: Deduplicate eventId
~~~

- Domain phát sinh **ý định sự kiện** theo chính sách, không gọi broker.
- Persistence adapter ghi aggregate và outbox trong **cùng transaction**.
- Relay gửi sau commit và retry khi broker lỗi.
- Consumer chịu trách nhiệm xử lý delivery lặp, không tin “exactly once” xuyên database/broker/email tự nhiên tồn tại.

**`flush()` không phải thời điểm an toàn để gửi domain event ra ngoài** vì SQL đã chạy nhưng transaction chưa xác nhận thành công.

## 27. Audit, triggers và side effects ẩn ở database

Không chỉ Hibernate mới có side effects:

- Database trigger có thể cập nhật cột audit hoặc bảng liên quan khi một UPDATE chạy.
- `ON DELETE CASCADE` có thể xóa thêm rows mà SQL log ở ORM chỉ thấy câu DELETE parent.
- Generated columns/defaults có thể thay đổi giá trị thực tế được lưu.
- Sequence ID có thể tiêu thụ giá trị dù transaction sau đó rollback; không nhất thiết bảo đảm ID liên tiếp.
- Event listener của ORM có thể tạo audit records hoặc gọi service ngoài; nên tránh side effects không transactional ở callback.

### Vì sao SQL log đơn thuần có thể chưa đủ?

Một statement:

~~~sql
DELETE FROM course_drafts WHERE course_id = ?;
~~~

có thể kéo theo các deletes do foreign key cascade và trigger nằm **bên trong database**. Để kiểm chứng ảnh hưởng thật, test cần **đếm rows trước/sau transaction commit** ở các bảng liên quan, không chỉ tìm các câu DELETE được ORM log.

### Audit phải là một yêu cầu nghiệp vụ/hạ tầng rõ ràng

Nếu cần giữ lịch sử xóa bài học vì lý do pháp lý hoặc đối soát, `orphanRemoval = true` có thể **không phù hợp**, dù Lesson thuộc CourseDraft. Có thể mô hình hóa `ARCHIVED`/soft delete và một hành vi domain cho phép archive thay vì hard delete.

Không thêm soft delete chỉ vì sợ cascade; nó tạo nghĩa vụ mới về unique constraints, query filters, retention và khôi phục dữ liệu. Chọn theo chính sách thật.

## 28. Kiểm thử ba mốc: thay object, flush và commit

Test cần chứng minh **đúng thời điểm và đúng lượng dữ liệu được ghi**.

### 28.1. Domain unit test không cần ORM

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.*;
import org.junit.jupiter.api.Test;

class CourseDraftDomainTest {
    @Test
    void publishedCourseCannotRemoveLesson() {
        UUID courseId = UUID.randomUUID();
        UUID lessonId = UUID.randomUUID();

        CourseDraft published = CourseDraft.restore(
            courseId,
            true,
            List.of(new LessonDraft(lessonId, "Lớp domain"))
        );

        assertThrows(
            IllegalStateException.class,
            () -> published.removeDraftLesson(lessonId)
        );
    }

    @Test
    void renameDoesNotDeleteOtherLessons() {
        UUID a = UUID.randomUUID();
        UUID b = UUID.randomUUID();

        CourseDraft draft = CourseDraft.restore(
            UUID.randomUUID(),
            false,
            List.of(
                new LessonDraft(a, "A"),
                new LessonDraft(b, "B")
            )
        );

        CourseDraft renamed = draft.renameLesson(a, "A mới");

        assertEquals(2, renamed.lessons().size());
        assertEquals("B", renamed.lessons().get(1).title());
        assertEquals("A", draft.lessons().get(0).title());
    }
}
~~~

Domain test chứng minh policy của `CourseDraft`, **không chứng minh** Hibernate phát đúng SQL.

### 28.2. Integration test flush rồi rollback

Test nên dùng một transaction được quản lý tường minh, không dựa vào việc Spring Test tự rollback rồi coi như đã kiểm chứng commit.

~~~java
// Pseudocode với EntityManager + TransactionTemplate.
// Một fixture thật cần thiết lập schema, seed và cleanup.

transactionTemplate.executeWithoutResult(status -> {
    CourseRow managed = entityManager.find(
        CourseRow.class,
        existingCourseId
    );

    managed.renameCourse("Tiêu đề mới");
    entityManager.flush();

    // Ở đây SQL UPDATE có thể đã được DB thực thi.
    // Kiểm tra row bằng chính transaction này nếu cần.

    status.setRollbackOnly();
});

// Mở transaction mới, xác minh row vẫn là title cũ.
// Không chỉ kiểm tra object managed còn giữ title mới.
~~~

`setRollbackOnly` khiến transaction không commit những thay đổi transactional. Nếu code có callback gửi email trong flush, email đó **không được rollback**; đây là một test/fault injection hữu ích để phát hiện side effect ngoài DB.

### 28.3. Commit thật và đọc từ context mới

~~~java
transactionTemplate.executeWithoutResult(status -> {
    CourseRow managed =
        entityManager.find(CourseRow.class, existingCourseId);

    managed.renameCourse("Tiêu đề đã commit");
    // Không gọi save trên managed entity.
});

// Sau transaction commit, đọc bằng EntityManager/context mới.
String storedTitle = transactionTemplate.execute(status -> {
    entityManager.clear();
    return entityManager.find(
        CourseRow.class, existingCourseId
    ).title();
});

assertEquals("Tiêu đề đã commit", storedTitle);
~~~

Đây là sketch test dùng `TransactionTemplate`; giả định `entityManager` được transaction-scoped và các test fixture đã chuẩn bị đúng. Với integration tests có isolation thực, ưu tiên đọc bằng một persistence context mới hoặc query DB độc lập để tránh cache cấp một che giấu kết quả.

### Cẩn thận với `@DataJpaTest`

Spring Data JPA tests thường được bọc transaction và rollback theo mặc định. Một test xanh vì đã gọi `flush()` chưa chứng minh code production **commit** thành công, nhất là khi có deferred constraints hoặc sự kiện sau commit. Cần test riêng những điểm phải xác nhận qua **commit transaction thật**.

## 29. Test cascade và orphanRemoval bằng tình huống cụ thể

Không chỉ kiểm tra size của Java List, hãy kiểm tra rows:

| Hành động | Kỳ vọng đối với DB |
| --- | --- |
| Persist Course mới cùng 2 Lesson | 1 Course INSERT, 2 Lesson INSERT theo mapping |
| Rename 1 Lesson managed | Lesson UPDATE phù hợp, không DELETE/INSERT toàn bộ |
| Remove 1 Lesson khi Course chưa xuất bản | Xóa đúng 1 Lesson nếu policy cho phép |
| PATCH chỉ rename A | B và C vẫn tồn tại |
| Xóa Course khi delete bị cấm theo domain | Không có DELETE Course/children |
| Xóa Course theo policy retention được phép | Cơ chế cascade/delete đúng, kiểm audit liên quan |
| Association đến Student hoặc Tag dùng chung | Không xóa Student/Tag khi Course/Enrollment bị xóa |
| Rollback sau orphan removal flush | Child vẫn tồn tại sau rollback |
| Raw SQL delete Course với FK ON DELETE CASCADE | Kiểm tra children thực bị xóa, không dựa vào ORM callbacks |

### Một test độc lập cho “PATCH không có nghĩa xóa”

~~~java
// Pseudocode integration test.
CourseDraft before = repository.load(courseId).aggregate();

CourseDraft after = before.renameLesson(
    lessonAId, "Tên A mới"
);
repository.store(after, expectedVersion);
commitTransaction();

List<UUID> allLessonIds = queryLessonIds(courseId);

assertEquals(
    Set.of(lessonAId, lessonBId, lessonCId),
    new HashSet<>(allLessonIds)
);
~~~

Test này nên chạy với **database thật** nếu system có FK cascade, triggers hoặc JPA provider-specific orphan semantics. Một mock repository không bắt được lỗi xóa B/C do mapper làm sai.

### Đừng kỳ vọng cứng số câu SQL của mọi provider

Hibernate có batching/dynamic update/query optimizations. Test có thể đặt upper bound hợp lý hoặc khẳng định **không có DELETE/INSERT vô cớ**, rồi xác minh trạng thái sau commit. Nếu cần kiểm SQL exact cho một regression, ghim version/config provider rõ ràng để tránh test giòn.

## 30. Concurrency test: dirty checking không tự tránh lost update

Hai transaction cùng load một Lesson (hoặc Course aggregate) ở version 7 và rename thành hai title khác nhau:

~~~text
T1: load Course version 7, Lesson A = "Tên cũ".
T2: load Course version 7, Lesson A = "Tên cũ".
T1: rename A = "Tên từ giảng viên 1".
T2: rename A = "Tên từ giảng viên 2".
T1: flush + commit -> thành công, root version 8.
T2: flush + commit -> phải conflict nếu contract yêu cầu.
~~~

**Dirty checking chỉ phát hiện thay đổi để ghi; nó không tự giải quyết lost update.** Nếu child row không có version và root version không đổi, câu UPDATE đơn thuần có thể cho T2 ghi đè T1.

### Bảo đảm tại ranh giới repository

- Có `@Version` và cơ chế buộc root version increment khi mọi command sửa aggregate.
- Hoặc dùng lock/conditional update thích hợp theo database.
- Khi stale, adapter trả conflict theo contract; không tự retry bằng cách ghi đè bản mới.
- Test dùng hai transaction/connections thực sự tách biệt; không chỉ hai method call tuần tự trên cùng EntityManager.
- Nếu provider chặn T2 qua optimistic lock exception lúc flush/commit, cần dịch lỗi ở adapter/application boundary.

### Version không bảo vệ mọi quy tắc xuyên aggregate

Course version check chỉ bảo vệ các thay đổi thuộc contract của Course. Nó **không** tự bảo vệ aggregate Enrollment và Booking ở database/dịch vụ khác. Những invariant như số chỗ còn lại hoặc uniqueness cần transaction/constraint/gateway riêng.

### Trường hợp bulk DML

Nếu hệ thống có `UPDATE lesson_rows SET title = ...` chạy ngoài ORM và không tăng version root, một transaction đang giữ Course version 7 vẫn có thể ghi đè update đó. Mọi write path phải theo cùng policy version/locking hoặc dùng một cơ chế đồng bộ phù hợp.

## 31. Test “query không ghi”: thiết kế kiểm soát tác dụng phụ

Một chức năng `GetCourseDetails` nên chỉ đọc. Nhưng cùng persistence context có thể chứa managed entity bị dirty trước đó, và query có thể flush thay đổi.

Các bước kiểm thử:

1. Mở transaction test chứa một managed entity.
2. Cố ý thay đổi entity trước khi chạy một query, quan sát SQL dưới flush mode phù hợp.
3. Xác nhận đường query bình thường không tự tạo dirty changes.
4. Chạy test qua đường controller/use case thật để phát hiện listener/helper gây ghi.
5. Tách transaction của command và query khi phù hợp; không dựa hoàn toàn vào `readOnly`.
6. Kiểm tra DB role/permissions nếu cần bảo đảm một service chỉ có quyền SELECT.

### Chỉ đếm `UPDATE` là chưa đủ

Một `SELECT` có thể gây side effects ở function stored procedure hoặc materialized view refresh tùy database; một DB trigger có thể phát thêm thao tác khi ORM chỉ ghi một câu UPDATE. Cần kiểm soát cả **quyền, transaction semantics và dữ liệu cuối cùng**.

### Domain event trong getter là mùi thiết kế

Một getter `getLessons()` không nên âm thầm phát event, thay status hoặc gửi notification. Domain hành vi nên có tên cụ thể như `publishCourse`, `removeDraftLesson`. Điều đó giúp adapter/tracing dự đoán hiệu ứng của command mà không phụ thuộc vào getter được ORM gọi khi dirty checking.

## 32. Những anti-pattern thường gặp

| Anti-pattern | Vì sao nguy hiểm | Cách cải thiện |
| --- | --- | --- |
| `@OneToMany(cascade = ALL)` trên mọi quan hệ | Có thể xóa/merge entity chia sẻ | Chọn cascade theo ownership và lifecycle |
| Bật `orphanRemoval` chỉ để “đỡ gọi delete” | Partial payload có thể xóa hàng loạt | Domain remove command + controlled diff |
| Truyền HTTP DTO thẳng vào `entityManager.merge` | Dữ liệu thiếu bị hiểu thành full graph | Parse command, load managed, map có mục đích |
| Controller trả JPA entity trực tiếp | Proxy/lazy data/cascade state rò ra UI | Response DTO/view model |
| Domain import `@Entity`/`EntityManager` | Coupling hạ tầng và dirty side effect | Domain model thuần + persistence adapter |
| Coi `save()` là DB commit | Lỗi ở flush/commit sau đó bị bỏ sót | Transaction boundary và return semantics rõ |
| Coi `flush()` là commit | Event ngoài DB có thể công bố sai | Outbox/after commit có xử lý crash |
| Bắt mọi DB exception thành `ALREADY_EXISTS` | Sai business result | Phân loại constraint/driver errors |
| Sửa detached object rồi mong auto-update | Không có dirty checking của context cũ | Load managed/apply diff hoặc operation rõ |
| `merge` xong tiếp tục dùng detached instance cũ | State/version không phản ánh managed copy | Dùng returned managed instance hoặc tránh merge |
| Thay hẳn managed collection wrapper | Orphan/cascade không mong đợi | Giữ wrapper và áp dụng diff |
| Chỉ sửa inverse side của association | FK không được cập nhật đúng | Đồng bộ owning side và collection |
| Xóa parent mà không xét retention | Mất audit/child data | Domain policy + FK/cascade theo vòng đời |
| Ngầm trông cậy DB ON DELETE CASCADE sẽ gọi JPA callbacks | Callback/audit không như mong đợi | Phân biệt DB cascade và ORM lifecycle |
| Đổi child nhưng chỉ đặt `@Version` ở parent | Root version có thể không tăng | Force increment hoặc concurrency design khác |
| Bulk JPQL UPDATE trộn managed graph | Entity state stale, bypass callbacks/version | Flush/clear/refresh và test policy |
| Bật `FetchType.EAGER` để tránh lỗi lazy | N+1/graph lớn và truy vấn quá mức | Query-specific fetch/projection |
| Gửi email trong `@PostUpdate` | Rollback không undo được email | Outbox sau commit |
| Chỉ test setter và không test SQL/rollback | Không thấy UPDATE/DELETE ngoài ý muốn | Integration tests với DB thật |
| Chỉ test `@DataJpaTest` rollback | Không chứng minh commit production | Commit/transaction-boundary tests |
| `@Transactional(readOnly=true)` được xem là khóa chống ghi | Hint không phải permission | Query design, DB privileges, audit |
| Adapter cập nhật direct SQL mà không theo root version | Lost update, lệch concurrency contract | Một write policy được áp dụng cho mọi đường |

**Không cần loại bỏ toàn bộ ORM magic.** Dirty checking và cascade có thể rất hữu ích khi được dùng **có chủ ý**, gói trong adapter, có contract, SQL observation và integration tests. Vấn đề là để chúng ngầm định chính sách nghiệp vụ.

## 33. Cách refactor một persistence mapping đang có tác dụng ghi bất ngờ

Một hệ thống cũ có code:

~~~java
@Transactional
public CourseRow updateCourse(UUID id, CourseRequest request) {
    CourseRow course = em.find(CourseRow.class, id);
    mapper.copyEveryField(request, course);
    course.setLessons(mapper.toLessons(request.getLessons()));
    return course;
}
~~~

Rủi ro:

- Controller/mapper có thể nhận partial request và **xóa** những lessons không được gửi.
- Collection wrapper bị thay thế, Hibernate có thể áp dụng orphan semantics ngoài ý muốn.
- Không có domain guard cho `published`.
- Phương thức trả JPA entity và gắn output với DB model.
- Version ở root có thể không tăng khi chỉ child thay đổi.
- Test không biết SQL nào thực sự xuất hiện.

### Quy trình refactor có kiểm soát

1. **Đo hành vi hiện tại:** ghi lại SQL, các bảng bị sửa, số row và thời điểm flush/commit.
2. **Chốt nghĩa nghiệp vụ:** PATCH, PUT, remove, rename và reorder có semantics khác nhau.
3. **Mô hình hóa domain operations:** tạo `RenameLesson`, `RemoveDraftLesson`, `PublishCourse`.
4. **Tách command/result DTO khỏi JPA entity:** parse runtime ở HTTP/CLI adapter.
5. **Định nghĩa repository port:** load domain aggregate, lưu với expected version; không lộ `EntityManager`.
6. **Tạo persistence model riêng nếu cần:** `CourseRow` và `LessonRow` ở adapter; khóa mutation qua methods.
7. **Chọn cascade theo vòng đời:** không mặc định `ALL`; chỉ orphan removal khi thật sự muốn xóa.
8. **Thay graph merge bằng controlled diff:** giữ stable IDs; chỉ add/rename/remove khi domain cho phép.
9. **Chốt transaction boundary:** biết method nào commit, cách phân loại lỗi flush/commit.
10. **Bảo vệ root version:** kiểm tra/force increment khi child edits thuộc aggregate version contract.
11. **Dùng outbox cho event hậu commit:** bỏ gửi email khỏi entity callbacks.
12. **Viết tests domain → mapper → integration:** SQL count, rollback, version conflict, partial PATCH.
13. **Kiểm tra bulk write paths:** không để job cập nhật trực tiếp làm lệch version/invariant.
14. **Giữ tương thích API:** presenter chuyển domain result thành response, không trả row ORM.
15. **Loại bỏ đường cập nhật cũ:** chỉ còn những đường ghi có bảo đảm và được test.

Refactor thành công không đo bằng số mapper ít đi mà bằng khả năng **dự đoán và kiểm chứng mọi INSERT/UPDATE/DELETE** xuất phát từ một hành động nghiệp vụ.

## 34. Bài tập thực hành

### Bài 1 — Dirty checking ở đâu?

Một method tải CourseRow managed, đổi title, không gọi `save`; transaction commit thành công. Database có thể được cập nhật không?

**Gợi ý:** Có. Dirty checking có thể phát UPDATE tại flush/commit. Điều kiện là entity được quản lý và transaction/provider phù hợp; không khẳng định mọi no-op setter luôn tạo UPDATE.

### Bài 2 — Detached entity

Một JPA entity được tải trong transaction A, sau đó object bị sửa khi A đã đóng; không có transaction B áp dụng lại thay đổi. Database có tự đổi không?

**Gợi ý:** Không. Object detached không được persistence context A theo dõi nữa. Nếu muốn lưu, load managed rồi áp dụng domain command hoặc sử dụng merge đúng semantics.

### Bài 3 — Cascade REMOVE nguy hiểm

Enrollment có `@ManyToOne(cascade = REMOVE)` trỏ tới Student. Xóa Enrollment có thể gây gì?

**Gợi ý:** JPA có thể lan remove tới Student — một aggregate có vòng đời độc lập. Xóa cascade này; không cho deletion của Enrollment kéo theo Student.

### Bài 4 — Orphan do PATCH

PATCH chỉ gửi lesson A, mapper replace toàn bộ collection và bật orphanRemoval. B/C bị DELETE. Sai ở đâu?

**Gợi ý:** Không phân biệt partial update với full replacement. Parse action cụ thể, load domain aggregate, chỉ rename A rồi áp dụng controlled diff.

### Bài 5 — Flush trước query

Trong transaction, thay CourseRow rồi thực hiện JPQL query có liên quan trước commit. Có chắc query không phát SQL UPDATE không?

**Gợi ý:** Không. Flush AUTO có thể sinh UPDATE trước query để bảo đảm query nhìn thấy trạng thái phù hợp.

### Bài 6 — Flush rồi crash

Ứng dụng gọi `flush`, gửi message `CoursePublished`, sau đó transaction rollback. Có gì sai?

**Gợi ý:** Message đã công bố một sự kiện chưa commit. Dùng outbox ghi cùng transaction và relay sau commit; consumer idempotent.

### Bài 7 — Root version không đổi

CourseRow có `@Version`, LessonRow không có version. Hai quản trị viên đồng thời sửa title của cùng Lesson; cả hai commit thành công. Vì sao?

**Gợi ý:** Dirty checking của child không tự bảo đảm root version tăng. Dùng optimistic force increment/child version/locking phù hợp và test hai transaction.

### Bài 8 — Bulk update làm stale context

JPA đang quản lý CourseRow title = “A”. Bulk JPQL đổi title thành “B”. Gọi getter trên CourseRow vẫn trả “A”.

**Gợi ý:** Bulk DML có thể bypass persistence context; refresh/clear theo chiến lược và tránh trộn write paths không có version policy.

### Bài 9 — Xóa parent bằng raw SQL

Database có FK `ON DELETE CASCADE`, xóa Course bằng SQL trực tiếp. `@PreRemove` của Lesson có chắc chạy không?

**Gợi ý:** Không. DB cascade và JPA callbacks là hai cơ chế khác nhau; nếu audit cần thiết, phải thiết kế độc lập với giả định callback JPA.

### Bài 10 — Read-only vẫn ghi

Một query method được đánh dấu `readOnly=true` nhưng trong cùng context trước đó có entity dirty. Người viết tin rằng không có SQL ghi nào có thể xảy ra.

**Gợi ý:** Read-only hint không phải permission tuyệt đối. Phải hiểu flush mode/provider, phân tách command/query và kiểm thử/giới hạn quyền database.

### Bài 11 — Mapper tự xóa collection

Mapper so sánh danh sách của UI được phân trang với toàn bộ persisted collection rồi xóa mọi child không nằm trong page.

**Gợi ý:** Page chỉ là read projection, không phải snapshot đầy đủ của aggregate. Không được dùng nó làm mục tiêu synchronization.

### Bài 12 — Constraint lỗi ở commit

Trong method có `try/catch` quanh `entityManager.flush()`. Flush không lỗi, nhưng commit thất bại vì deferred constraint. Method đã gửi email.

**Gợi ý:** Flush không đồng nghĩa commit. Đặt transaction boundary rõ và dùng outbox nếu email phụ thuộc sự kiện đã commit.

## 35. Checklist kiểm soát persistence mapping

Trước khi merge một thay đổi ánh xạ lưu trữ, hãy kiểm tra:

- **Ranh giới miền:** entity/domain aggregate có phụ thuộc ORM annotation/EntityManager không?
- **Lifecycle:** object new, managed, detached, removed đang ở trạng thái nào?
- **Transaction:** ai mở, ai commit, ai rollback; có self-invocation làm annotation mất hiệu lực?
- **Dirty checking:** field/collection nào sẽ được theo dõi, có mutation vô ý ở getter/mapper?
- **Flush timing:** query nào có thể kích hoạt flush; ID strategy có thể tạo SQL sớm không?
- **Commit semantics:** result `saved` có chỉ được công bố sau commit thành công không?
- **Cascade:** từng `PERSIST/MERGE/REMOVE` có thật sự phù hợp ownership?
- **Orphan:** việc bỏ child khỏi collection có được domain cho phép xóa không?
- **Association:** owning side FK và inverse collection được đồng bộ?
- **Database cascade:** có `ON DELETE CASCADE` không; audit/callback có phụ thuộc vào ORM path?
- **Collection diff:** có giữ IDs ổn định, không xóa/recreate vô ích?
- **PATCH:** absent, null, empty list, partial page có semantics rõ không?
- **Restore validation:** row/enum/timestamp sai có bị chặn khi tạo domain aggregate?
- **Version:** child edit có làm tăng root version khi contract yêu cầu?
- **Bulk SQL:** có bypass lifecycle callback/dirty checking/optimistic locking?
- **Unique/FK:** lỗi constraint được phân loại đúng, không che bằng business result giả?
- **Unknown commit:** retry có thể xác minh bằng business/operation key và an toàn không?
- **Outbox:** event có ghi cùng transaction, consumer có dedupe?
- **Observability:** có log/counters SQL và kiểm tra rows thực bị xóa/ghi không?
- **Integration tests:** có flush, rollback, commit thật, optimistic conflict và orphan case?
- **Compatibility:** thay Hibernate/provider/schema có contract tests cho mapping không?
- **Query:** read-only path có thể tạo dirty changes hoặc N+1 ngoài ý muốn không?

Một phương án thiết kế tốt thường làm **side effects trở nên dễ nhận biết**, không nhất thiết bắt ORM ngừng mọi tự động hóa. Tự động hóa chỉ an toàn khi mọi hành vi có thể được giải thích bằng hợp đồng đã xác nhận.

## 36. Tổng kết

**Dirty checking** cho phép Hibernate/JPA phát hiện thay đổi của managed entities và tạo SQL khi thích hợp. **Cascade** lan truyền lifecycle operations giữa các persistence entities. **Orphan removal** quyết định vòng đời child khi bị bỏ khỏi association. **Flush** chuyển các thay đổi đang pending thành SQL trong transaction nhưng **không phải commit**. **Commit** xác nhận kết quả transactional; lỗi hoặc rollback vẫn có thể xảy ra sau flush.

Trong **Clean Architecture**, domain aggregate quyết định **điều gì được phép thay đổi**, còn persistence adapter quyết định **làm sao ánh xạ và ghi thay đổi ấy** bằng ORM/SQL. Repository port biểu diễn hợp đồng dữ liệu, application use case điều phối, composition root cấp transaction/implementation, và presenter độc lập với JPA entity.

Ba nguyên tắc đáng nhớ:

1. **Chọn cascade theo quyền sở hữu vòng đời, không theo sự tiện lợi của ORM.** Child shared như Student/Tag không được bị xóa vì parent khác bị xóa.
2. **Ánh xạ một hành động nghiệp vụ cụ thể, không merge mù một graph từ request.** Dùng factory/domain guard và controlled diff để tránh DELETE/UPDATE ngoài ý muốn.
3. **Kiểm chứng thời điểm ghi bằng integration tests.** Xác nhận dirty checking, flush, commit, rollback, version check, database cascade và outbox với hạ tầng thật thay vì suy đoán từ tên method `save`.

Khi những giới hạn đó rõ ràng, framework và database có thể thay đổi mà không kéo chính sách nghiệp vụ đi theo, đồng thời đội ngũ phát triển có thể **dự đoán chính xác thao tác ghi nào sẽ phát sinh từ từng command**.
