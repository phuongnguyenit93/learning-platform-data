# Lựa chọn kiểu trả về theo mục đích sử dụng và chi phí truy vấn

Kiểu trả về của một phương thức Spring Data JPA là một phần của hợp đồng truy cập dữ liệu. Nó cho biết có thể có bao nhiêu kết quả, người gọi cần metadata gì, mỗi kết quả chứa dữ liệu nào và tài nguyên tồn tại đến lúc nào.

Một màn hình tìm kiếm cần tổng số trang có nhu cầu khác với nút “xem thêm”. Một bước kiểm tra mã khóa học tồn tại không cần tải cả entity. Một tác vụ xuất dữ liệu lớn cũng không nên nhận toàn bộ bảng vào một `List` chỉ vì cách gọi thuận tiện.

Bài học đặt các lựa chọn này trong tầng persistence của một ứng dụng học tập: chọn kiểu đủ phục vụ nghiệp vụ, rồi kiểm tra SQL và lượng dữ liệu thực sự được tải. Các ví dụ dùng Java 17, `jakarta.persistence` và Spring Data JPA 3.5 trong ứng dụng Spring Boot 3.

## 1. Trả lời bốn câu hỏi trước khi chọn kiểu

### Có thể có bao nhiêu kết quả?

- Không hoặc một: cân nhắc `Optional<T>`.
- Chính xác một theo quy tắc nghiệp vụ: vẫn cần định nghĩa hành vi khi dữ liệu thiếu hoặc bị trùng.
- Nhiều nhưng có giới hạn: dùng danh sách giới hạn hoặc một phần kết quả.
- Rất nhiều, cần duyệt lần lượt: xem xét scrolling hoặc streaming.

### Người gọi cần metadata nào?

Danh sách các phần tử, tín hiệu “còn nữa”, tổng số kết quả và vị trí tiếp tục là các thông tin khác nhau. Đừng yêu cầu tổng số chỉ vì một kiểu wrapper có sẵn.

### Mỗi phần tử cần chứa gì?

Có thể cần entity để thực hiện nghiệp vụ trong transaction, nhưng một thẻ khóa học thường chỉ cần ID, mã, tiêu đề và thời điểm tạo. Đây là quyết định giữa entity và projection/DTO, độc lập với việc dùng `Page` hay `Slice`.

### Ai chịu trách nhiệm về vòng đời tài nguyên?

`List` hoặc DTO đã được dựng xong không có cùng hợp đồng tài nguyên với `Stream` đang gắn với truy vấn. Người gọi phải biết mình được phép giữ kết quả bao lâu và có phải đóng tài nguyên hay không.

Có thể viết lựa chọn dưới dạng:

```text
Số lượng + Metadata + Hình dạng phần tử + Vòng đời tài nguyên
                           |
                           v
                Hợp đồng repository
```

Ví dụ, `Slice<CourseSummary>` diễn đạt “một phần kết quả đọc, không cần tổng số, mỗi phần tử là dữ liệu tóm tắt”. `Optional<Course>` diễn đạt “có thể không có một entity phù hợp”.

## 2. Chi phí truy vấn không chỉ là số câu SQL

Một cách phân tích thực tế:

| Thành phần chi phí | Ví dụ nguyên nhân |
| --- | --- |
| Công việc tại database | Lọc, join, sort, aggregate, xử lý offset |
| Số lần trao đổi với database | Query dữ liệu, query count, truy vấn quan hệ phát sinh |
| Dữ liệu truyền qua JDBC | Số hàng và độ rộng các cột |
| Dựng đối tượng Java | Entity, proxy, DTO, collection |
| Persistence context | Theo dõi entity và giữ tham chiếu |
| Thời gian giữ tài nguyên | Connection, cursor, transaction |
| Xử lý sau truy vấn | Mapping, serialize, gom toàn bộ dữ liệu vào bộ nhớ |

Có thể dùng biểu thức định hướng:

```text
Thời gian đọc ≈ công việc database
              + truyền dữ liệu
              + dựng đối tượng
              + xử lý ở ứng dụng
```

Đây không phải công thức benchmark. Nó nhắc rằng “một query” chưa chắc rẻ hơn “hai query”: một câu join trả hàng trăm nghìn hàng có thể đắt hơn hai câu nhỏ và có index phù hợp.

Tương tự, đổi `Page` thành `Slice` chỉ xử lý phần metadata tổng số. Nó không tự sửa một phép join lớn, cột nội dung quá rộng hoặc N+1 khi truy cập quan hệ.

## 3. Bảng chọn nhanh theo nhu cầu

| Nhu cầu | Kiểu thường phù hợp | Chi phí hoặc điều kiện cần nhớ |
| --- | --- | --- |
| Tìm theo mã duy nhất | `Optional<Course>` | Không tự tạo uniqueness và không tự thêm limit 1 |
| Kiểm tra có tồn tại | `boolean` từ `existsBy...` | Không cần tải entity chỉ để kiểm tra |
| Đếm số khóa học phù hợp | `long` từ `countBy...` | Database vẫn phải tính tổng theo điều kiện |
| Hiện mười khóa học mới nhất | `List<CourseSummary>` có `Top10` | Cần thứ tự rõ ràng |
| Hiện một trang kèm tổng số trang | `Page<CourseSummary>` | Có thể cần thêm query count |
| “Xem thêm”, không cần tổng số | `Slice<CourseSummary>` | Thường đọc thêm một phần tử để biết còn dữ liệu |
| Chỉ cần danh sách tại một range | `List<CourseSummary>` với `Pageable` | Không có tổng số hay `hasNext` tự động |
| Duyệt tuần tự dữ liệu lớn | `Window<CourseSummary>` với keyset | Cần khóa sắp xếp và index thích hợp |
| Xử lý dòng trong transaction | `Stream<CourseSummary>` | Phải đóng stream; kiểm tra provider và driver |

Không có một kiểu tốt nhất cho mọi repository. Các lựa chọn phía trên là kết quả của nhu cầu sử dụng cụ thể, không phải thứ hạng từ nhanh đến chậm.

## 4. Mô hình và repository minh họa

Một entity đủ cho các ví dụ:

```java
package com.example.learning;

import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "courses")
public class Course {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String code;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private boolean published;

    @Column(nullable = false)
    private Instant createdAt;

    @Column(length = 10000)
    private String description;

    protected Course() {
    }

    public Course(
            String code,
            String title,
            boolean published,
            Instant createdAt,
            String description) {
        this.code = code;
        this.title = title;
        this.published = published;
        this.createdAt = createdAt;
        this.description = description;
    }

    public Long getId() {
        return id;
    }

    public String getCode() {
        return code;
    }

    public String getTitle() {
        return title;
    }

    public boolean isPublished() {
        return published;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public String getDescription() {
        return description;
    }

    public void rename(String title) {
        this.title = title;
    }
}
```

DTO đọc không cần nội dung mô tả:

```java
package com.example.learning;

import java.time.Instant;

public record CourseSummary(
    Long id,
    String code,
    String title,
    Instant createdAt
) {
}
```

Đặt mỗi kiểu public vào tệp Java tương ứng trong dự án minh họa. Repository dùng các tên khác nhau trước `By` để thể hiện mục đích; không khai báo những method chỉ khác kiểu trả về nhưng trùng tên và tham số.

```java
package com.example.learning;

import java.util.List;
import java.util.Optional;
import java.util.stream.Stream;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Window;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

public interface CourseRepository
        extends JpaRepository<Course, Long> {

    Optional<Course> findByCode(String code);

    boolean existsByCode(String code);

    long countByPublishedTrue();

    Optional<CourseSummary>
        findFirstByPublishedTrueOrderByCreatedAtDescIdDesc();

    List<CourseSummary>
        findTop10ByPublishedTrueOrderByCreatedAtDescIdDesc();

    List<CourseSummary> findListByPublishedTrue(
        Pageable pageable
    );

    Page<CourseSummary> findPageByPublishedTrue(
        Pageable pageable
    );

    Slice<CourseSummary> findSliceByPublishedTrue(
        Pageable pageable
    );

    Window<CourseSummary>
        findFirst100ByPublishedTrueOrderByCreatedAtAscIdAsc(
            ScrollPosition position
        );

    @Query("""
        select new com.example.learning.CourseSummary(
            c.id, c.code, c.title, c.createdAt
        )
        from Course c
        where c.published = true
        order by c.createdAt asc, c.id asc
        """)
    Stream<CourseSummary> streamPublishedSummaries();
}
```

Record có constructor phù hợp với các thuộc tính được chọn nên có thể dùng làm class-based projection. Các method derived query sẽ dựa vào kiểu kết quả để xây dựng projection. Với `@Query` của stream, ví dụ ghi rõ constructor expression để làm rõ các cột cần đọc.

Repository minh họa dùng lookup strategy mặc định, cho phép kết hợp derived query và `@Query`. Những method scrolling và projection cần được kiểm chứng với phiên bản Spring Data JPA thực tế của dự án.

## 5. Optional<T>: diễn đạt sự vắng mặt, không phải giới hạn kết quả

```java
Optional<Course> findByCode(String code);
```

Hợp đồng là không hoặc một kết quả:

| Dữ liệu phù hợp | Kết quả mong đợi |
| --- | --- |
| Không có | `Optional.empty()` |
| Có một | `Optional` chứa phần tử |
| Có nhiều hơn một | Lỗi kích thước kết quả, thường được Spring dịch thành `IncorrectResultSizeDataAccessException` |

`Optional` không có nghĩa “lấy một dòng bất kỳ”. Với quy tắc mã khóa học duy nhất, cần constraint unique ở cơ sở dữ liệu. Khai báo `@Column(unique = true)` thể hiện metadata mapping; trong môi trường quản lý schema bằng migration, migration phải tạo constraint thực tế.

Tài liệu Spring Data phân biệt rõ kết quả đơn, collection và wrapper `Optional`; kết quả đơn không hợp lệ khi có nhiều hàng phù hợp. [Repository Query Return Types](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/query-return-types-reference.html).

Nếu nghiệp vụ là “lấy khóa học xuất bản mới nhất”, nhiều hàng phù hợp là điều bình thường. Khi đó dùng:

```java
Optional<CourseSummary>
    findFirstByPublishedTrueOrderByCreatedAtDescIdDesc();
```

`First` tạo giới hạn có chủ đích; `OrderBy` định nghĩa hàng nào được chọn. `id` là khóa phân định khi nhiều khóa học có cùng `createdAt`. Không dùng `First` để che lỗi dữ liệu đáng lẽ phải duy nhất.

Nếu trả thẳng `Course`, sự vắng mặt có thể được biểu diễn bằng `null` hoặc bị ràng buộc nullability của package/method làm phát sinh exception. `Optional` giúp hợp đồng dễ thấy hơn. Các phương thức repository trả collection có biểu diễn rỗng thay vì `null`; không cần bọc `List` trong `Optional` chỉ để diễn đạt “không có hàng”. [Null Handling of Repository Methods](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/null-handling.html).

## 6. boolean và số đếm: chỉ lấy câu trả lời cần dùng

Để trả lời “mã này đã có chưa”:

```java
boolean exists = repository.existsByCode("SPRING-101");
```

Không cần làm:

```java
boolean exists = repository.findByCode("SPRING-101").isPresent();
```

Cách thứ hai có thể tải các cột của entity mặc dù người gọi chỉ cần yes/no. Method `existsBy...` thể hiện đúng mục đích và cho hạ tầng cơ hội dùng cách kiểm tra tồn tại phù hợp. SQL cụ thể phụ thuộc cách khai báo truy vấn, phiên bản provider và database; hãy quan sát SQL thay vì mặc định mọi phép exists đều dùng cùng một mẫu.

Nếu cần tổng số:

```java
long publishedCount = repository.countByPublishedTrue();
```

Không nên tải danh sách rồi gọi `size()` chỉ để đếm. Aggregate tránh truyền toàn bộ hàng về ứng dụng, nhưng bản thân phép đếm vẫn có thể tốn công việc tại database nếu tập dữ liệu lớn hoặc điều kiện lọc phức tạp.

Cũng không thay phép kiểm tra tồn tại bằng `countBy... > 0` theo thói quen: đếm chính xác mọi hàng là thông tin nhiều hơn điều kiện “có ít nhất một”.

Hai lưu ý về tính đúng:

- Kiểm tra tồn tại rồi insert không bảo vệ khỏi hai transaction cạnh tranh; constraint unique mới chặn trùng ở database.
- Kiểu primitive chỉ phù hợp khi kết quả luôn có giá trị. Các aggregate như `sum` hoặc `avg` trên tập rỗng có thể trả `null`; khi dùng chúng, chọn wrapper/`Optional` hoặc `coalesce` với ý nghĩa mặc định đã xác định.

## 7. List<T>: đơn giản khi số lượng được kiểm soát

`List` phù hợp với tập dữ liệu nhỏ hoặc đã có giới hạn rõ ràng.

```java
List<CourseSummary> latest =
    repository
        .findTop10ByPublishedTrueOrderByCreatedAtDescIdDesc();
```

Giới hạn đến từ `Top10` trong query method, không đến từ bản thân `List`.

Một method như `List<Course> findByPublishedTrue()` có thể tải toàn bộ khóa học đã xuất bản. Nếu số lượng tăng từ vài chục lên hàng triệu, hợp đồng trả về vẫn như cũ nhưng thời gian truy vấn, bộ nhớ và kích thước response thay đổi rất lớn.

Có thể nhận một danh sách tại một range:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

PageRequest request = PageRequest.of(
    0,
    50,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);

List<CourseSummary> items =
    repository.findListByPublishedTrue(request);
```

Danh sách này không cung cấp `getTotalElements()` hay `hasNext()`. Không thể suy ra chắc chắn “còn trang tiếp” chỉ vì nhận đủ 50 phần tử: tổng dữ liệu có thể đúng bằng 50.

Các thao tác sau không giảm dữ liệu đã tải:

```java
repository.findAll().stream().limit(50).toList();
```

`findAll()` đã tạo danh sách trước khi Java `Stream` áp dụng limit. Muốn database giới hạn kết quả, đưa limit/phân trang vào query method.

Tương tự, đổi `List` thành `Set` không tự thêm SQL `DISTINCT` hoặc giảm số hàng đọc. Việc loại trùng trong Java và định nghĩa duy nhất trong SQL là hai việc khác nhau.

## 8. Page<T>: trả tiền cho metadata tổng số khi người dùng cần nó

Một giao diện quản trị có thể cần hiển thị “trang 3 trên 87” và cho phép nhảy trang. Khi đó `Page` có thông tin phù hợp:

```java
Page<CourseSummary> page =
    repository.findPageByPublishedTrue(request);

List<CourseSummary> items = page.getContent();
long total = page.getTotalElements();
int pages = page.getTotalPages();
boolean hasNext = page.hasNext();
```

Để có tổng số, Spring Data có thể thực hiện thêm truy vấn count ngoài truy vấn dữ liệu. Query count với nhiều join, distinct hoặc điều kiện phức tạp có thể đáng kể.

Không nên viết quy tắc “`Page` luôn chạy đúng hai query”. Hạ tầng có tối ưu để bỏ count trong những trường hợp suy ra được tổng từ kích thước kết quả và `Pageable`. [API PageableExecutionUtils](https://docs.spring.io/spring-data/relational/reference/data-commons/api/java/org/springframework/data/support/PageableExecutionUtils.html).

Nếu dùng `@Query` phức tạp, có thể cần một `countQuery` riêng. Điều kiện của count phải tương đương với tập phần tử của query dữ liệu. Một count nhanh nhưng đếm khác đối tượng sẽ làm metadata sai.

`Page` cũng không đảm bảo hai query dữ liệu và tổng số nhìn thấy cùng một snapshot trong mọi cấu hình isolation. Với dữ liệu đang thay đổi, cần xác định yêu cầu nhất quán của màn hình trước khi diễn giải tổng số như một sự thật cố định.

Dùng `Page` khi tổng số có giá trị đối với người gọi. Nếu giao diện chỉ có nút “tải thêm”, đây thường là metadata không cần thiết.

## 9. Slice<T>: biết còn nữa mà không cần biết tổng số

```java
Slice<CourseSummary> slice =
    repository.findSliceByPublishedTrue(request);

List<CourseSummary> items = slice.getContent();

if (slice.hasNext()) {
    Pageable next = slice.nextPageable();
}
```

Với query dạng Slice có phân trang thông thường, Spring Data đọc tối đa kích thước yêu cầu cộng thêm một phần tử để xác định còn dữ liệu. Phần tử thừa không nằm trong content trả về.

Ví dụ page size là 50:

```text
Database có thể trả tối đa 51 phần tử cho bước đọc
Ứng dụng trả tối đa 50 phần tử trong Slice
Phần tử thứ 51 cho biết hasNext = true
```

Slice không cần tính tổng số chỉ để cung cấp metadata của nó. `List` với `Pageable` còn đơn giản hơn nếu không cần cả `hasNext`. Những khác biệt này được mô tả trong tài liệu về phân trang và tiêu thụ tập kết quả. [Defining Query Methods](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/query-methods-details.html#repositories.special-parameters).

Đổi `Page` sang `Slice` không loại bỏ offset. Trang thứ 10.000 vẫn có thể yêu cầu database xử lý nhiều dữ liệu trước vị trí cần trả. Cải thiện chi phí count và cải thiện cách tìm vị trí tiếp theo là hai quyết định riêng.

Ngoài ra, một Slice không sửa được query có collection fetch join đang bị phân trang trong bộ nhớ. Hãy xem SQL thực tế khi kết hợp giới hạn với fetch plan.

## 10. Entity và projection: một quyết định khác với Page hay Slice

So sánh:

```java
Page<Course>
```

và:

```java
Page<CourseSummary>
```

Cả hai đều yêu cầu metadata của Page. Nhưng hình dạng mỗi phần tử khác nhau.

### Khi cần entity

Entity phù hợp khi service cần thực hiện hành vi nghiệp vụ và thay đổi trạng thái trong persistence context:

```java
@Transactional
public void renameCourse(String code, String title) {
    Course course = repository.findByCode(code)
        .orElseThrow(() ->
            new IllegalArgumentException("Không tìm thấy khóa học")
        );

    course.rename(title);
}
```

Đoạn này giả định method nằm trong một Spring service được gọi qua transaction proxy. Entity đang managed nên thay đổi có thể được đồng bộ tại flush/commit theo cơ chế dirty checking.

### Khi cần dữ liệu đọc

`CourseSummary` không chứa `description` nên phù hợp với danh sách thẻ khóa học. Với query projection được xây dựng đúng, ứng dụng có thể giảm các cột được chọn và số đối tượng cần quản lý.

DTO là dữ liệu đọc, không phải entity managed. Sửa một DTO không làm JPA tự cập nhật hàng dữ liệu.

Nếu muốn dùng interface, một closed projection tương đương có thể là:

```java
public interface CourseCard {
    Long getId();
    String getCode();
    String getTitle();
}
```

Cần kiểm tra query được tạo, đặc biệt khi dùng open projection hoặc thuộc tính quan hệ lồng nhau. Projection qua nested property có thể tạo join và làm vật hóa dữ liệu liên quan; tên “projection” không đảm bảo mọi trường hợp chỉ đọc vài cột. [Tài liệu Projections của Spring Data JPA](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/projections.html).

### Mapping sau khi tải entity không giảm cột đã đọc

```java
Page<CourseSummary> summaries =
    entityPage.map(course ->
        new CourseSummary(
            course.getId(),
            course.getCode(),
            course.getTitle(),
            course.getCreatedAt()
        )
    );
```

Mapping này có thể phù hợp với API, nhưng `entityPage` đã được tải. Nó không quay ngược thời gian để làm query ban đầu chỉ select các cột DTO.

Tách rõ hai mục tiêu: DTO hóa response và giảm dữ liệu truy vấn. Đôi khi cùng một projection đạt được cả hai, nhưng việc map Java đơn thuần chỉ trực tiếp giải quyết mục tiêu đầu.

## 11. Window<T> và keyset: duyệt tiếp từ khóa thay vì bỏ qua nhiều hàng

Khi phải duyệt tuần tự một tập dữ liệu lớn, keyset scrolling là một lựa chọn cần xem xét.

Repository minh họa đã khai báo:

```java
Window<CourseSummary>
    findFirst100ByPublishedTrueOrderByCreatedAtAscIdAsc(
        ScrollPosition position
    );
```

Vị trí khởi đầu:

```java
ScrollPosition position = ScrollPosition.keyset();
```

Sau mỗi window, lấy vị trí của phần tử cuối để đọc tiếp. Job có thể sử dụng một service đọc từng window:

```java
package com.example.learning;

import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseWindowReader {

    private final CourseRepository repository;

    public CourseWindowReader(CourseRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public Window<CourseSummary> read(ScrollPosition position) {
        return repository
            .findFirst100ByPublishedTrueOrderByCreatedAtAscIdAsc(
                position
            );
    }
}
```

Phần điều phối job, đặt ngoài một transaction bao trùm toàn bộ quá trình:

```java
ScrollPosition position = ScrollPosition.keyset();

while (true) {
    Window<CourseSummary> window = reader.read(position);

    for (CourseSummary item : window) {
        process(item);
    }

    if (!window.hasNext()) {
        break;
    }

    position = window.positionAt(window.size() - 1);
}
```

`reader` ở đây là Spring bean `CourseWindowReader`; `process` là bước xử lý của job. Vị trí được cập nhật khi window còn dữ liệu tiếp theo.

Điều kiện để thiết kế này hữu ích:

- Thứ tự ổn định và có khóa phân định; ví dụ `createdAt, id`.
- Các khóa sắp xếp có giá trị không null.
- Projection chứa các thuộc tính cần cho việc trích xuất keyset; `CourseSummary` có cả `createdAt` và `id`.
- Index phù hợp với điều kiện lọc và sắp xếp, được xác minh bằng execution plan.

Spring Data JPA hỗ trợ scrolling theo offset và keyset. Bản thân `Window` không cho biết đã chọn cách nào; ví dụ dùng `ScrollPosition.keyset()` để thể hiện lựa chọn. Scrolling cho string-based query cũng có giới hạn hỗ trợ theo phiên bản, nên ví dụ dùng derived query. [Tài liệu Scrolling và Keyset-Filtering](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.query-methods.scroll).

Keyset phù hợp với “đọc tiếp sau vị trí này”, không tự cung cấp chức năng nhảy tới trang số 500. Nó cũng không tạo snapshot cố định: nếu khóa học được xuất bản, ẩn hoặc thay đổi khóa sắp xếp giữa các lượt đọc, tập kết quả có thể thay đổi. Tác vụ cần xuất dữ liệu nhất quán phải xác định thêm chính sách snapshot, mốc thời gian hoặc điều kiện chốt dữ liệu.

## 12. Stream<T>: hợp đồng tài nguyên cần được thể hiện rõ

Một service tiêu thụ stream ngay trong transaction:

```java
package com.example.learning;

import java.util.function.Consumer;
import java.util.stream.Stream;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseExportService {

    private final CourseRepository repository;

    public CourseExportService(CourseRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public void processPublished(
            Consumer<CourseSummary> consumer) {

        try (Stream<CourseSummary> stream =
                repository.streamPublishedSummaries()) {

            stream.forEach(consumer);
        }
    }
}
```

Transaction phải bao trùm cả lúc tiêu thụ stream. Ví dụ này giả định service được gọi qua Spring proxy và `consumer` xử lý đồng bộ trong lời gọi đó.

Không trả stream còn mở khỏi service rồi để controller tiêu thụ sau khi transaction kết thúc. Cũng không gọi `parallel()` để chia sẻ hoạt động đọc gắn với một persistence context qua nhiều thread.

Hai giới hạn cần đánh giá:

1. `Stream` phải được đóng để trả tài nguyên. `try-with-resources` làm rõ trách nhiệm này.
2. Kiểu Java `Stream` không bảo đảm JDBC driver lấy dữ liệu theo từng phần đúng như bạn mong muốn. Fetch size, provider, driver và cấu hình database ảnh hưởng đến hành vi thực tế.

Nếu stream chứa entity, các entity đã đọc còn có thể tích lũy trong persistence context. DTO trong ví dụ giảm phần theo dõi entity gốc, nhưng không phải bằng chứng rằng driver không buffer toàn bộ kết quả. Tài liệu return types hiện hành giải thích cả yêu cầu transaction, đóng stream và giới hạn của streaming thực tế. [Java Stream trong Repository Query Return Types](https://docs.spring.io/spring-data/jpa/reference/repositories/query-return-types-reference.html#repositories.query-streaming).

Không dùng `stream.toList()` cho toàn bộ dữ liệu nếu mục tiêu là tránh giữ tất cả kết quả trong bộ nhớ.

Ngoài bộ nhớ, hãy tính thời gian giữ connection: một consumer gọi dịch vụ mạng chậm có thể làm transaction đọc kéo dài. Nếu công việc mỗi phần tử chậm hoặc cần retry, đọc từng window/DTO trong transaction ngắn rồi xử lý ngoài transaction có thể phù hợp hơn.

## 13. Các kiểu trông nhẹ nhưng không tự giảm chi phí

### Streamable không đồng nghĩa với cursor

`Streamable` là tiện ích thao tác trên tập kết quả. Không xem nó như bằng chứng rằng database đang stream dữ liệu và không cần vật hóa collection.

### Iterable không có nghĩa tải lười từ database

Một kiểu interface tổng quát như `Iterable` không tự thiết lập kích thước batch hay lifecycle của cursor. Cần biết cách Spring Data JPA thực thi method cụ thể.

### CompletableFuture không làm JPA trở thành nonblocking

Async có thể chuyển lời gọi sang executor khác khi được cấu hình đúng. Nó không làm JDBC bớt blocking hoặc bỏ chi phí database. Số thread, connection và transaction của tác vụ vẫn cần được thiết kế.

### Flux không phải một thay thế trực tiếp cho List trong JPA

Spring Data JPA dùng hạ tầng JPA/JDBC. Đổi chữ ký sang kiểu reactive không tự đem lại một repository reactive được hỗ trợ như các module dành cho truy cập dữ liệu reactive.

Đây là lý do nên bắt đầu từ hành vi thực thi của module cụ thể, thay vì chỉ dựa vào tên kiểu Java.

## 14. Những giới hạn còn lại sau khi đã chọn đúng wrapper

### Phân trang cần thứ tự ổn định

Không có `ORDER BY` phù hợp, cùng một yêu cầu trang có thể trả các phần tử theo thứ tự không được đảm bảo. Khi sắp xếp theo thời điểm, thêm khóa phân định như `id` giúp giải quyết các giá trị bằng nhau.

### N+1 vẫn có thể phát sinh

`Page<Course>` chỉ giới hạn số entity gốc. Nếu serialize từng phần tử rồi truy cập quan hệ lazy, có thể phát sinh nhiều query bổ sung. Chọn DTO, projection hoặc fetch plan cần thiết theo use case và kiểm tra SQL tại nơi dữ liệu thực sự được sử dụng.

### Collection fetch join có thể phá hiệu quả giới hạn

Trong Hibernate 6.6, phân trang kết hợp fetch join collection có thể phải giới hạn trong bộ nhớ thay vì tại database. Việc content cuối cùng chỉ có 50 phần tử không chứng minh chỉ 50 hàng được tải. [Hibernate QuerySettings: pagination over collection fetch](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/cfg/QuerySettings.html).

Một hướng thiết kế thường cần đánh giá là phân trang ID hoặc dữ liệu tóm tắt trước, rồi đọc chi tiết cho tập ID đã giới hạn; phải giữ đúng thứ tự và tránh làm count sai.

### Pageable.unpaged không giữ giới hạn an toàn

Nếu hợp đồng API chỉ cho phép 50 phần tử, đừng để một nhánh truyền `Pageable.unpaged()` vô tình bỏ giới hạn. Page size, giới hạn tối đa và tham số sort cần được kiểm soát tại biên ứng dụng.

### Count không rẻ chỉ vì chỉ trả một số

Một giá trị `long` có payload nhỏ, nhưng database có thể phải xử lý nhiều hàng để tính ra nó. Cần phân biệt kích thước kết quả với công việc tạo ra kết quả.

## 15. Kiểm chứng lựa chọn bằng dữ liệu và SQL

Không thể đo chi phí truy vấn bằng unit test mock repository: mock không chạy SQL, không có driver và không giữ persistence context.

Một kế hoạch kiểm chứng hữu ích:

| Điều cần xác minh | Dữ liệu hoặc phép quan sát |
| --- | --- |
| Hành vi khi không có kết quả đơn | Mã không tồn tại, kiểm tra Optional rỗng |
| Hành vi duy nhất | Constraint thực tế và tình huống trùng |
| Thứ tự khi có giá trị bằng nhau | Nhiều hàng cùng createdAt |
| Slice còn dữ liệu | Số hàng lớn hơn page size, rồi thử đúng bằng page size |
| Page có tổng đúng | Điều kiện lọc, join và count có cùng tập đối tượng |
| Projection chọn đúng cột | SQL select và các query phát sinh |
| Offset sâu | Execution plan và độ trễ ở nhiều vị trí |
| Keyset | Khóa tiếp tục, index và tập dữ liệu có thứ tự |
| Stream | Fetch behavior, bộ nhớ và connection trong suốt quá trình |

Dữ liệu nên có nhiều hơn một trang và có phần tử bị loại bởi điều kiện lọc. Với dữ liệu chỉ có ba hàng, một thiết kế tải toàn bộ thường trông vẫn nhanh.

Khi kiểm tra số SQL, phân biệt query phục vụ bước chuẩn bị dữ liệu, query đọc, count và query lazy phát sinh khi mapping/serialize. Không áp đặt một con số cố định cho Page mà bỏ qua tối ưu count hoặc những truy cập quan hệ bổ sung.

Các phép đo hiệu năng cần được thực hiện trên database và khối lượng dữ liệu gần với nhu cầu vận hành. H2 hữu ích cho kiểm thử hành vi cơ bản nhưng không đại diện đầy đủ cho kế hoạch thực thi của một hệ quản trị khác.

## 16. Áp dụng cho các use case của nền tảng học tập

| Use case | Thiết kế đầu ra có lý do |
| --- | --- |
| Kiểm tra mã trước khi hiển thị phản hồi nhập liệu | `boolean existsByCode`; vẫn giữ constraint unique khi ghi |
| Nạp khóa học để đổi tiêu đề | `Optional<Course>` trong service transaction |
| Hiện mười khóa học mới | `List<CourseSummary>` với giới hạn và sort |
| Bảng quản trị cần tổng số trang | `Page<CourseSummary>` |
| Danh mục cuộn xuống để tải thêm | `Slice<CourseSummary>` hoặc keyset Window tùy cách điều hướng |
| Job duyệt hàng triệu khóa học | Keyset Window và xử lý từng phần, hoặc Stream đã kiểm chứng lifecycle |
| Hiện số khóa học đang xuất bản | `long countByPublishedTrue` nếu cần số chính xác |

Để chọn cho một method mới, hãy viết câu trả lời của người gọi bằng ngôn ngữ nghiệp vụ trước: “cần biết có không”, “cần một bản ghi duy nhất”, “cần 20 phần tử và còn nữa”, hay “cần tổng số để nhảy trang”.

Sau đó chọn hình dạng phần tử, giới hạn dữ liệu, metadata và vòng đời transaction tương ứng. Kiểm tra SQL là bước xác nhận rằng hợp đồng đã được thực hiện với chi phí phù hợp.

## 17. Bài thực hành

1. Tạo ít nhất 125 khóa học xuất bản và một nhóm chưa xuất bản; cho nhiều hàng có cùng `createdAt`.
2. So sánh `Page`, `Slice` và `List` với cùng page size 50, cùng filter và sort.
3. Ghi lại metadata mỗi kiểu cung cấp và SQL thực tế của từng lần đọc.
4. Đổi kết quả từ entity sang `CourseSummary`; kiểm tra danh sách cột thay vì chỉ so JSON đầu ra.
5. Đọc bằng keyset Window cho đến hết và kiểm tra mỗi ID xuất hiện đúng một lần khi dữ liệu không thay đổi.
6. Thử tác vụ stream có consumer chậm, quan sát thời gian giữ connection rồi so với xử lý theo window.
7. Giải thích kiểu nào phù hợp cho màn hình quản trị, danh mục tải thêm và job xuất dữ liệu.

Kết quả cần đạt là khả năng giải thích cả **thông tin kiểu trả về cung cấp** và **công việc truy vấn phải làm để cung cấp thông tin đó**.
