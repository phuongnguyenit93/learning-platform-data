# Giao dịch mặc định của CRUD và phương thức truy vấn tự khai báo

Trong Spring Data JPA, việc một phương thức nằm trong repository không có nghĩa mọi phương thức đều có cùng cấu hình giao dịch. `save`, `findById`, một derived query mới và một method có `@Query` đi qua những đường thực thi khác nhau.

Điểm cần nhớ là: **các thao tác CRUD có sẵn nhận metadata transaction từ phần triển khai nền; phương thức truy vấn do bạn khai báo không tự nhận cấu hình transaction chỉ vì tên của nó bắt đầu bằng find, count hay delete.** Một transaction ở service cũng có thể bao trùm tất cả những lời gọi này.

Hiểu sự khác biệt giúp bạn thiết kế tầng persistence đúng nhu cầu: đọc và sửa entity trong một đơn vị công việc, tránh ghi dữ liệu từng phần và kiểm thử hành vi commit/rollback thay vì chỉ quan sát object Java.

Bài học dùng Java 17, Spring Boot 3, Spring Data JPA 3.5 và `jakarta.persistence`. Các ví dụ giả định cấu hình repository thông thường, transaction management đã được bật và cùng sử dụng một JPA transaction manager.

## 1. Hai câu hỏi phải tách riêng

Với một repository method, hãy hỏi:

1. Method có metadata transaction nào?
2. Khi được gọi, bên ngoài đã có transaction phù hợp hay chưa?

Ví dụ `findById` có cấu hình đọc mặc định. Nhưng nếu được gọi từ một service đang chạy transaction ghi, nó thường tham gia transaction ghi đó, không tự đổi toàn bộ quá trình thành read-only.

Ngược lại, một derived query không có annotation transaction riêng vẫn có thể chạy bên trong transaction của service. Vì thế, “method không tự mở transaction” không đồng nghĩa với “method luôn chạy ngoài transaction”.

```text
Lời gọi từ ứng dụng
    |
    +-- Chưa có transaction
    |       -> metadata của method quyết định có mở hay không
    |
    +-- Đã có transaction phù hợp
            -> method có thể sử dụng context của transaction ngoài
```

Bài này xét propagation `REQUIRED` thông thường. Những cấu hình như `REQUIRES_NEW` hoặc nhiều transaction manager cần được phân tích riêng.

## 2. Ma trận mặc định của repository

| Nhóm phương thức | Ví dụ | Cấu hình transaction mặc định |
| --- | --- | --- |
| CRUD đọc có sẵn | `findById`, `findAll`, `existsById`, `count` | Transaction với `readOnly = true` |
| CRUD ghi có sẵn | `save`, `saveAll`, `deleteById`, `deleteAll` | Transaction ghi với `@Transactional` thông thường |
| Method tiện ích ghi của JpaRepository | `flush`, `saveAndFlush` | Transaction ghi theo phần triển khai |
| Derived query tự khai báo | `findByCategory`, `countByPublishedTrue` | Không tự được gán metadata transaction |
| Method tự khai báo có `@Query` | JPQL select hoặc native select | Không tự được gán metadata transaction |
| Query có `@Modifying` | JPQL update/delete qua `@Query` | `@Modifying` không tự mở transaction |
| Default method tự viết | Kết hợp nhiều lời gọi repository | Không tự có transaction bao trùm |
| Method do fragment thực hiện | Tùy implementation | Theo metadata transaction của fragment và lời gọi ngoài |

Đây là cấu hình mặc định, không phải một quy tắc không thể thay đổi. Annotation do bạn khai báo, base repository tùy biến hoặc cấu hình tắt default transactions có thể thay đổi hành vi.

Spring Data JPA mô tả sự khác biệt giữa CRUD kế thừa, query method tự khai báo và default method trong phần Transactionality. [Tài liệu Transactionality](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/transactions.html).

## 3. Vì sao CRUD có sẵn có transaction?

Với cấu hình JPA thông thường, các method nền được thực hiện bởi `SimpleJpaRepository`. Lớp này có metadata read-only, còn các method ghi có annotation phù hợp để thực hiện cập nhật.

Có thể hình dung cơ chế, không phải mã cần sao chép:

```java
@Transactional(readOnly = true)
class SimpleJpaRepositoryLike {

    // Các thao tác đọc sử dụng cấu hình đọc.

    @Transactional
    public Object save(Object entity) {
        // persist hoặc merge
        return entity;
    }
}
```

`@Transactional` ở method ghi thay cấu hình đọc ở lớp cho method đó. Vì vậy, mặc định của `save` không phải read-only chỉ vì phần lớn các method của repository dùng để đọc. [Mã nguồn SimpleJpaRepository](https://github.com/spring-projects/spring-data-jpa/blob/3.5.x/spring-data-jpa/src/main/java/org/springframework/data/jpa/repository/support/SimpleJpaRepository.java).

Khi gọi `repository.save(entity)` mà chưa có transaction ngoài, repository proxy có thể mở transaction cho thao tác lưu và hoàn tất nó khi lời gọi kết thúc. Khi đã có transaction service phù hợp, thao tác lưu tham gia transaction đang tồn tại.

Đó là lý do “save đã trả về” và “use case đã commit” chỉ tương đương trong một số ngữ cảnh. Trong transaction service, commit vẫn còn ở cuối đơn vị công việc ngoài.

## 4. Entity và repository minh họa

Entity đơn giản cho các ví dụ:

```java
package com.example.learning;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "courses")
public class Course {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false, unique = true)
    private String code;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private String category;

    @Column(nullable = false)
    private boolean published;

    protected Course() {
    }

    public Course(
            String code,
            String title,
            String category,
            boolean published) {
        this.code = code;
        this.title = title;
        this.category = category;
        this.published = published;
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

    public String getCategory() {
        return category;
    }

    public boolean isPublished() {
        return published;
    }

    public void rename(String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException(
                "Tiêu đề không được rỗng"
            );
        }
        this.title = title;
    }
}
```

Repository đầu tiên được viết để quan sát sự khác nhau về mặc định:

```java
package com.example.learning;

import java.util.List;
import java.util.NoSuchElementException;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface CourseRepository
        extends JpaRepository<Course, Long> {

    List<Course> findByPublishedTrue();

    Optional<Course> findByCode(String code);

    @Query("""
        select c
        from Course c
        where c.category = :category
        order by c.id
        """)
    List<Course> loadCategory(
        @Param("category") String category
    );

    default Course getRequiredById(Long id) {
        return findById(id)
            .orElseThrow(() ->
                new NoSuchElementException(
                    "Không tìm thấy khóa học: " + id
                )
            );
    }
}
```

`findById` là method nền có metadata đọc. `findByCode` và `findByPublishedTrue` là derived query mới nên không tự có cùng metadata đó. `loadCategory` cũng không tự được mở transaction chỉ vì có `@Query`.

Không nhầm “derived query” với “CRUD kế thừa”: cùng có chữ `find` nhưng nguồn triển khai và metadata khác nhau.

## 5. SELECT chạy được không chứng minh có Spring transaction

Trong nhiều cấu hình JPA, một truy vấn select thông thường có thể thực hiện ngoài transaction ứng dụng. Vì thế, chạy thử `findByPublishedTrue` thấy trả dữ liệu không chứng minh Spring đã tự mở transaction cho method.

Cần phân biệt:

- Transaction do Spring quản lý.
- Persistence context đang được sử dụng.
- Cách JDBC/database thực hiện câu lệnh.
- Phạm vi mà entity còn managed.

Chúng liên quan nhưng không phải cùng một khái niệm.

Một truy vấn đọc thường chạy được không có nghĩa mọi thao tác đọc đều không cần transaction. Ví dụ, truy vấn có lock hoặc luồng `Stream` cần vòng đời tài nguyên phù hợp. Sửa trạng thái entity và chờ dirty checking cũng cần một transaction ghi được thiết kế rõ ràng.

Đối với các bước đọc rồi quyết định rồi ghi, việc từng select “chạy được” không thay thế một đơn vị công việc bao trùm.

## 6. Khai báo transaction cho query method

Nếu muốn một query method độc lập có transaction đọc, có thể khai báo trực tiếp:

```java
@Transactional(readOnly = true)
List<Course> findByPublishedTrue();
```

Hoặc:

```java
@Transactional(readOnly = true)
@Query("""
    select c
    from Course c
    where c.category = :category
    order by c.id
    """)
List<Course> loadCategory(
    @Param("category") String category
);
```

Import ở đây là:

```java
import org.springframework.transaction.annotation.Transactional;
```

Hai annotation giải quyết hai việc khác nhau:

| Annotation | Trách nhiệm |
| --- | --- |
| `@Query` | Cung cấp định nghĩa JPQL/SQL |
| `@Transactional` | Cung cấp metadata giao dịch |
| `@Param` | Liên kết tham số Java với tên tham số trong query |

Nếu tất cả query method được service bao trong transaction phù hợp, không nhất thiết phải lặp cùng annotation trên từng method. Điều cần có là chính sách rõ ràng: người đọc code biết đơn vị công việc bắt đầu ở đâu.

Không thêm annotation rải rác để làm biến mất lỗi mà chưa xác định phạm vi cần commit/rollback.

## 7. Thay cấu hình của CRUD kế thừa

Có thể khai báo lại method nền để điều chỉnh transaction:

```java
@Override
@Transactional(readOnly = true, timeout = 5)
Optional<Course> findById(Long id);
```

Đoạn này được đặt trong interface repository, thay vì viết lại phần triển khai `findById`.

Nếu chỉ ghi:

```java
@Override
@Transactional(timeout = 5)
List<Course> findAll();
```

thì annotation mới dùng `readOnly = false` theo giá trị mặc định của nó. Đừng giả định thuộc tính read-only cũ được tự động trộn vào annotation mới. Nếu muốn giữ ý nghĩa đọc, hãy khai báo rõ.

Timeout cũng không phải đồng hồ ngắt mọi dòng Java. Cách áp dụng phụ thuộc transaction manager, tài nguyên và việc gọi có đang tạo transaction mới hay tham gia transaction ngoài.

## 8. @Modifying chưa đủ để chạy UPDATE hoặc DELETE

Một bulk update có thể được khai báo như sau:

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Transactional
@Query("""
    update Course c
    set c.published = false
    where c.category = :category
    """)
int withdrawCategory(
    @Param("category") String category
);
```

Các import bổ sung:

```java
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.transaction.annotation.Transactional;
```

Ý nghĩa từng phần:

- `@Query` chứa câu JPQL.
- `@Modifying` cho Spring Data biết đây là query thay đổi dữ liệu thay vì query đọc.
- `@Transactional` bảo đảm có phạm vi giao dịch ghi khi method được gọi độc lập qua proxy.

Nếu bỏ `@Transactional` và không có transaction ngoài, `@Modifying` không tự tạo transaction. Việc thực thi update/delete có thể báo lỗi transaction required. [Tài liệu Modifying Queries](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.modifying-queries).

`flushAutomatically` đẩy các thay đổi đang chờ trước query; `clearAutomatically` xóa persistence context sau query để tránh tiếp tục đọc trạng thái entity cũ. Cả hai ảnh hưởng toàn context liên quan, không chỉ một object đang quan tâm.

Ví dụ dùng các tùy chọn này có chủ đích. Không tự thêm clear vào mọi query ghi: người gọi phải biết các entity trước đó có thể không còn managed.

### Derived delete là một trường hợp khác

```java
@Transactional
long deleteByPublishedFalse();
```

Đây là delete suy diễn từ tên, không phải JPQL delete trong `@Query`. Nó không cần `@Modifying` theo cùng cơ chế của bulk query.

Nhưng vẫn là method tự khai báo và cần transaction khi thực hiện remove. Nếu dữ liệu thử không có hàng phù hợp, một phép delete chưa thực sự xóa gì có thể che giấu việc cấu hình transaction còn thiếu.

Không đánh đồng delete suy diễn với bulk delete: callback, cách tải entity và tác động lên persistence context có thể khác.

## 9. Transaction ở service bao trùm một đơn vị công việc

Một service sửa tiêu đề khóa học:

```java
package com.example.learning;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseService {

    private final CourseRepository repository;

    public CourseService(CourseRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void renameCourse(Long id, String newTitle) {
        Course course = repository.getRequiredById(id);

        course.rename(newTitle);

        repository.save(course);
    }
}
```

Luồng thực thi:

```text
Gọi service qua Spring proxy
    |
Bắt đầu hoặc tham gia transaction ghi
    |
getRequiredById -> findById
    |
Entity được tải trong đơn vị công việc
    |
course.rename(...)
    |
save tham gia transaction hiện có
    |
Flush/commit khi đơn vị công việc hoàn tất
```

Trong ví dụ, entity được tải trong transaction nên đang managed. Dirty checking đã có thể theo dõi thay đổi; lời gọi `save` được giữ để thể hiện thao tác qua abstraction repository.

`save` sử dụng persist hoặc merge tùy trạng thái entity. Nó không có nghĩa “luôn INSERT”, cũng không phải “luôn commit ngay tại dòng này”. [Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/entity-persistence.html).

Nếu use case phối hợp nhiều repository, ranh giới service có thể bao trùm chúng với điều kiện cùng tham gia transaction manager/tài nguyên phù hợp. Hai datasource độc lập không tự trở thành một giao dịch nguyên tử chỉ vì cùng có tên `@Transactional`.

## 10. Transaction ngoài quyết định các thuộc tính thực tế khi tham gia

Xét service:

```java
@Transactional
public void updateSomething(Long id) {
    Course course = repository.findById(id)
        .orElseThrow();

    course.rename("Tiêu đề mới");
}
```

Dù `findById` có read-only mặc định, nó thường tham gia transaction ghi của service. Transaction ngoài không bị biến thành read-only.

Trường hợp ngược lại:

```java
@Transactional(readOnly = true)
public void wrongWriteFlow(Long id) {
    Course course = repository.findById(id)
        .orElseThrow();

    course.rename("Tiêu đề mới");

    repository.save(course);
}
```

Không kỳ vọng metadata ghi của `save` tự nâng transaction read-only ngoài thành read-write. Với propagation mặc định, method tham gia transaction ngoài. Tùy cấu hình, việc ghi có thể không được flush như mong muốn hoặc bị database từ chối.

Spring Framework mô tả `REQUIRED` là tạo transaction nếu chưa có hoặc tham gia transaction ngoài. Các thuộc tính cục bộ như read-only, timeout và isolation thường không thay thế đặc điểm của transaction đang được tham gia. Transaction manager cũng có thể được cấu hình để kiểm tra sự không tương thích thay vì chấp nhận im lặng. [Transaction Propagation](https://docs.spring.io/spring/reference/7.0/data-access/transaction/declarative/tx-propagation.html).

Cách sửa là đặt đúng ý nghĩa transaction tại ranh giới use case. Không đổi mọi method repository sang `REQUIRES_NEW` như một cách khắc phục chung, vì như vậy các bước có thể commit độc lập.

## 11. readOnly không phải cơ chế khóa dữ liệu

`readOnly = true` cho hạ tầng biết ý định đọc và có thể cho phép tối ưu. Khi kết hợp Hibernate, nó có thể ảnh hưởng flush mode và việc theo dõi thay đổi.

Nhưng không nên hiểu nó là:

- Một bộ kiểm tra cấm tất cả setter trong Java.
- Một snapshot bất biến trong mọi isolation level.
- Một cơ chế phân quyền database.
- Một cam kết mọi câu query đều nhanh hơn.
- Một transaction không sử dụng connection.

Nếu cần một snapshot nhất quán qua nhiều query, xem isolation và hợp đồng của database. Nếu cần ngăn người dùng ghi, phải có chính sách quyền truy cập và tài khoản database phù hợp.

Đối với service ghi, dùng transaction ghi. Đối với service chỉ đọc và cần một context nhất quán cho việc tải dữ liệu, khai báo transaction đọc theo nhu cầu thay vì dựa vào hiệu ứng tình cờ của OSIV.

## 12. Default method không tự biến nhiều lời gọi thành một giao dịch

Một helper như:

```java
default Course getRequiredById(Long id) {
    return findById(id).orElseThrow();
}
```

dựa trên method đọc có sẵn. Tuy nhiên, nếu default method có nhiều thao tác ghi, không thể suy rằng tất cả tự nằm trong một transaction chung chỉ vì từng thao tác có metadata transaction.

Ví dụ về thiết kế cần xem lại:

```java
default void renameTwoCourses(
        Long firstId,
        Long secondId,
        String title) {

    Course first = findById(firstId).orElseThrow();
    first.rename(title);
    save(first);

    Course second = findById(secondId).orElseThrow();
    second.rename(title);
    save(second);
}
```

Nếu không có transaction bao trùm và bước thứ hai thất bại, thay đổi của bước trước có thể đã hoàn tất. Default method không tự thêm ranh giới nguyên tử.

Có thể khai báo transaction tường minh trên repository method. Tuy vậy, “đổi tên hai khóa học như một hành động” thường nên được thể hiện bằng một service có `@Transactional` bao cả quá trình.

Đừng kết luận default method không hỗ trợ transaction; điều cần phân biệt là transaction có được khai báo và thực sự áp dụng hay chưa.

## 13. save, flush và commit là ba việc khác nhau

| Thao tác | Điều nó thể hiện | Điều không được suy ra |
| --- | --- | --- |
| `save` | Đưa entity qua cơ chế persist/merge của repository | Chưa chắc SQL đã gửi ngay; chưa chắc transaction ngoài đã commit |
| `flush` | Đồng bộ thay đổi đang chờ với database trong transaction | Dữ liệu chưa chắc đã commit |
| Commit | Hoàn tất transaction thành công theo cơ chế database | Không làm mọi tác động bên ngoài database trở nên nguyên tử |

Thời điểm gửi SQL phụ thuộc chiến lược ID, flush mode và các thao tác tiếp theo. Với IDENTITY, một số INSERT có thể được thực hiện sớm để lấy ID. Một query cũng có thể khiến persistence context cần flush trước khi chạy.

Điểm kiểm tra quan trọng là transaction còn có thể rollback sau flush. Thấy câu UPDATE trong log không phải bằng chứng dữ liệu đã bền vững sau khi use case kết thúc.

Nếu cần xác minh sau rollback, đọc lại bằng transaction/persistence context mới, tránh chỉ xem object đã bị sửa trong bộ nhớ.

## 14. Rollback còn phụ thuộc exception và đường gọi

Với cấu hình Spring thông thường chưa tùy chỉnh quy tắc rollback:

- RuntimeException và Error dẫn đến rollback.
- Checked exception không mặc nhiên có cùng quy tắc.
- Có thể khai báo `rollbackFor` hoặc cấu hình chính sách khác theo yêu cầu.

Ví dụ:

```java
@Transactional(rollbackFor = ImportFailure.class)
public void importCourses(...) throws ImportFailure {
    // Thực hiện một đơn vị công việc.
}
```

`ImportFailure` ở đây đại diện cho checked exception riêng của ứng dụng. Việc chọn quy tắc rollback phải theo hợp đồng lỗi, không chỉ theo tên exception.

Nếu bắt và nuốt một exception bên trong service, transaction interceptor có thể không thấy exception đi ra. Nhưng cũng không thể suy rằng transaction chắc chắn commit: tài nguyên hoặc một scope bên trong có thể đã đánh dấu rollback-only.

Ngoài ra, annotation cần được hạ tầng áp dụng. Trong proxy mode thông thường:

- Service được tạo bằng `new` không nhận transaction advice của Spring.
- Lời gọi từ một method sang method khác trong cùng service không tự kích hoạt metadata transaction của method được gọi.
- Transaction gắn với thread thông thường không tự đi theo công việc được chuyển sang thread khác.

Những hành vi này thuộc cơ chế Spring transaction, không thay đổi chỉ vì repository bên dưới là JPA. [Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

## 15. Stream cần transaction bao cả thời gian tiêu thụ

Nếu repository có:

```java
@Query("""
    select c
    from Course c
    where c.published = true
    """)
Stream<Course> streamPublished();
```

thì service tiêu thụ nên giữ transaction trong suốt quá trình:

```java
@Transactional(readOnly = true)
public void processPublished() {
    try (Stream<Course> stream =
            repository.streamPublished()) {

        stream.forEach(this::processOne);
    }
}
```

`processOne` là công việc xử lý đồng bộ của service. Không trả stream còn mở cho controller rồi để transaction service kết thúc trước lúc đọc dữ liệu.

Chỉ thêm `@Transactional` vào method repository trả stream chưa chắc giải quyết vòng đời: transaction mở riêng cho lời gọi đó có thể đã kết thúc khi stream được trả ra ngoài. Ranh giới phải bao cả giai đoạn sử dụng tài nguyên. [Streaming Query Results](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/query-methods-details.html#repositories.query-streaming).

Cũng không giữ một transaction đọc rất dài chỉ để chờ tác vụ mạng chậm. Với dữ liệu lớn, có thể cần thiết kế xử lý theo từng phần.

## 16. Kiểm chứng transaction mà không bị test che khuất

`@DataJpaTest` thường tạo transaction cho test. Khi repository hoặc service tham gia transaction đó, một method thiếu annotation vẫn có thể “chạy tốt” trong test.

Vì vậy, kiểm thử hành vi mặc định cần tách:

1. Transaction do test framework tạo.
2. Transaction do method ứng dụng tạo.
3. Transaction dùng để kiểm tra dữ liệu sau khi method hoàn tất.

Ví dụ sau tắt transaction ngoài của test và gọi một bean thật để kiểm tra rollback. Dự án cần entity/repository ở trên, Spring Boot test, cơ sở dữ liệu test và cấu hình ứng dụng mà `@DataJpaTest` có thể tìm được.

```java
package com.example.learning;

import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@DataJpaTest
@Import(RepositoryTransactionTest.RenameProbe.class)
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class RepositoryTransactionTest {

    @Autowired
    CourseRepository repository;

    @Autowired
    RenameProbe probe;

    Long courseId;

    @BeforeEach
    void insertCourse() {
        Course saved = repository.save(
            new Course(
                "TX-" + UUID.randomUUID(),
                "Tiêu đề cũ",
                "spring",
                true
            )
        );

        courseId = saved.getId();
    }

    @AfterEach
    void cleanUp() {
        if (courseId != null) {
            repository.deleteById(courseId);
        }
    }

    @Test
    void inheritedSaveWorksWithoutTestTransaction() {
        Course reloaded = repository.findById(courseId)
            .orElseThrow();

        assertThat(reloaded.getTitle())
            .isEqualTo("Tiêu đề cũ");
    }

    @Test
    void outerServiceTransactionRollsBackFlushedUpdate() {
        assertThatThrownBy(() ->
            probe.renameAndFail(courseId)
        ).isInstanceOf(IllegalStateException.class);

        Course reloaded = repository.findById(courseId)
            .orElseThrow();

        assertThat(reloaded.getTitle())
            .isEqualTo("Tiêu đề cũ");
    }

    static class RenameProbe {

        private final CourseRepository repository;

        RenameProbe(CourseRepository repository) {
            this.repository = repository;
        }

        @Transactional
        public void renameAndFail(Long id) {
            Course course =
                repository.getRequiredById(id);

            course.rename("Tiêu đề chưa được commit");

            repository.flush();

            throw new IllegalStateException(
                "Mô phỏng lỗi sau flush"
            );
        }
    }
}
```

`RenameProbe` là bean dành cho phép thử, không phải method lỗi cần đưa vào service sản phẩm. `@Import` đăng ký nó trong context nên lời gọi có thể đi qua transaction proxy.

Phép thử cố ý flush trước khi ném lỗi: UPDATE có cơ hội được gửi tới database nhưng vẫn phải rollback. Sau lời gọi, `findById` đọc trong phạm vi giao dịch của chính thao tác CRUD, không dùng lại entity đã sửa ở trong service.

Dữ liệu được tạo và xóa qua repository trong cơ sở dữ liệu test. Vì test không có transaction bao trùm để tự rollback fixture, bước cleanup là cần thiết.

Đối với ORM, việc chỉ kiểm tra object mà chưa flush có thể tạo kết quả kiểm thử sai lệch. Tài liệu Spring Test giải thích cả transaction do test quản lý và việc flush để tránh false positive. [Transaction Management trong Spring Test](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html).

## 17. Chẩn đoán các hiểu nhầm phổ biến

| Triệu chứng | Điều cần kiểm tra |
| --- | --- |
| `findById` chạy nhưng method update có `@Query` lỗi transaction required | CRUD và query tự khai báo có metadata khác nhau; `@Modifying` không thay `@Transactional` |
| Method repository ghi có annotation nhưng thay đổi không được lưu | Có transaction read-only ở ngoài, lời gọi không qua proxy, hoặc entity không nằm trong context mong đợi |
| Service lỗi sau bước hai nhưng bước một đã lưu | Thiếu transaction bao trùm hoặc có propagation/tài nguyên độc lập |
| Thấy UPDATE trong log nhưng database không đổi sau exception | Flush đã xảy ra nhưng transaction rollback |
| Test luôn thành công dù service thiếu annotation | Transaction của test đang bao lời gọi |
| Gọi setter sau `findById` ngoài service mà không thấy cập nhật | Không có đơn vị công việc ghi bao trùm; không được dựa vào entity còn managed tình cờ |
| Đổi `readOnly` trên repository mà không thấy ảnh hưởng | Method đang tham gia transaction ngoài |
| Stream lỗi khi controller đọc | Transaction đã kết thúc trước lúc tiêu thụ hoặc stream chưa được quản lý đúng |

Nếu dự án chủ động đặt `enableDefaultTransactions = false` trong `@EnableJpaRepositories`, bảng CRUD mặc định không còn được áp dụng theo cách thông thường. Chỉ tắt tính năng này khi ứng dụng có chính sách transaction ngoài rõ ràng và đã kiểm chứng; không dùng như một cách sửa ngẫu nhiên.

## 18. Quy trình áp dụng cho một use case

1. Xác định toàn bộ các bước cần cùng thành công hoặc cùng rollback.
2. Đặt transaction ở ranh giới đủ bao các bước đó.
3. Phân loại repository method là CRUD kế thừa, query tự khai báo, default method hay fragment.
4. Với query được gọi độc lập, khai báo metadata transaction theo nhu cầu.
5. Với query ghi, phân biệt annotation thực thi query và annotation giao dịch.
6. Kiểm tra transaction ngoài, propagation và transaction manager thực tế.
7. Xác minh kết quả sau commit/rollback từ context mới.
8. Kiểm tra lỗi tại thời điểm flush, không chỉ thời điểm gọi setter hoặc save.

## 19. Bài thực hành

1. Gọi `save` và `findById` trong một test không có transaction ngoài, kiểm tra dữ liệu sau khi lời gọi trả về.
2. Thêm một derived query đọc và giải thích vì sao đọc thành công không chứng minh method tự mở transaction.
3. Tạo một JPQL update có `@Modifying`, thử gọi ngoài transaction khi chưa khai báo `@Transactional`, rồi bổ sung cấu hình phù hợp.
4. So sánh method update độc lập với cùng method khi được gọi từ service read-only.
5. Chạy phép thử flush rồi ném RuntimeException, đọc lại để xác nhận rollback.
6. Bỏ annotation của bean thử nghiệm và xác định vì sao transaction test có thể che lỗi nếu không tắt transaction bao ngoài.
7. Giải thích khác nhau giữa “query đã chạy”, “entity đã bị sửa”, “đã flush” và “đã commit”.

Kết quả cần đạt là khả năng chỉ ra **metadata transaction đến từ đâu** và **transaction nào thực sự bao lời gọi**, thay vì suy đoán dựa trên tên repository method.
