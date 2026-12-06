# Phân biệt default method, fragment và dịch vụ nghiệp vụ

Spring Data JPA cho phép bổ sung hành vi ở nhiều vị trí: viết `default method` ngay trong repository interface, ghép một repository fragment có lớp triển khai, hoặc tạo một Spring service gọi repository. Cả ba đều có thể chứa code Java, nhưng chúng giải quyết những trách nhiệm khác nhau.

Một helper “lấy entity hoặc báo không tồn tại”, một truy vấn catalog có điều kiện động và use case “xuất bản khóa học rồi ghi lịch sử” không nên được gom vào cùng một chỗ chỉ vì đều cần dữ liệu.

Bài học sử dụng Spring Boot 3, Java 17 và `jakarta.persistence` để minh họa cách đặt hành vi trong tầng persistence. Trọng tâm là phân biệt **tiện ích của hợp đồng repository**, **cơ chế truy cập dữ liệu tùy biến** và **điều phối nghiệp vụ**.

## 1. Phân biệt bằng trách nhiệm

| Lựa chọn | Câu hỏi chính | Ví dụ phù hợp |
| --- | --- | --- |
| Default method | Có thể diễn đạt một tiện ích ngắn bằng các method repository đã có không? | `getRequiredById` gọi `findById` rồi chuyển Optional thành exception |
| Repository fragment | Có cần tự triển khai cách truy cập dữ liệu không? | Ghép điều kiện JPQL, dùng Criteria API, đọc DTO, thao tác bằng EntityManager |
| Service nghiệp vụ | Use case cần phối hợp những bước nào và trong transaction nào? | Kiểm tra trạng thái, xuất bản khóa học, ghi audit trong cùng giao dịch |

Đây là hướng dẫn kiến trúc, không phải giới hạn cú pháp. Một fragment có thể inject nhiều bean; một service có thể inject EntityManager; default method có thể có nhiều dòng. Nhưng khả năng kỹ thuật không tự chứng minh vị trí đó dễ hiểu và dễ bảo trì.

Một câu hỏi hữu ích khi đặt tên method:

- `getRequiredById` nói về cách sử dụng repository.
- `findPublishedCatalog` nói về tập dữ liệu cần đọc.
- `publishCourse` nói về một hành động của ứng dụng.

Các tên này giúp làm rõ loại trách nhiệm trước khi chọn nơi triển khai.

## 2. Luồng gọi trong một thiết kế có cả ba

```mermaid
flowchart TD
    A[Controller hoặc job] --> B[CourseService]
    B --> C[CourseRepository proxy]
    B --> D[PublicationAuditRepository proxy]
    C --> E[CRUD có sẵn]
    C --> F[Default method getRequiredById]
    C --> G[Fragment CourseCatalogImpl]
    F --> E
    G --> H[EntityManager]
    E --> H
    D --> H
    H --> I[(Cơ sở dữ liệu)]
```

Service sử dụng API repository. Người gọi service không cần biết một method đang được thực hiện bởi default method, derived query hay fragment.

Repository fragment cũng không phải một repository hoàn toàn độc lập thay thế mọi method của `JpaRepository`. Nó đóng góp một nhóm hành vi vào repository được Spring Data ghép lại.

## 3. Mô hình xuyên suốt: khóa học và thao tác xuất bản

Ví dụ dùng entity `Course`:

```java
package com.example.learning;

import java.time.Instant;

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

    @Column(nullable = false)
    private String title;

    @Column(length = 10000)
    private String description;

    @Column(nullable = false)
    private String category;

    @Column(nullable = false)
    private Instant createdAt;

    @Column(nullable = false)
    private boolean published;

    protected Course() {
    }

    public Course(
            String title,
            String description,
            String category,
            Instant createdAt) {
        this.title = title;
        this.description = description;
        this.category = category;
        this.createdAt = createdAt;
        this.published = false;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public String getCategory() {
        return category;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public boolean isPublished() {
        return published;
    }

    public void publish() {
        if (title == null || title.isBlank()) {
            throw new IllegalStateException(
                "Khóa học phải có tiêu đề trước khi xuất bản"
            );
        }

        if (description == null || description.isBlank()) {
            throw new IllegalStateException(
                "Khóa học phải có mô tả trước khi xuất bản"
            );
        }

        published = true;
    }
}
```

Quy tắc nội tại “khóa học cần tiêu đề và mô tả để xuất bản” nằm trong `Course.publish()`. Service sẽ điều phối việc gọi hành vi đó và ghi lịch sử; fragment chỉ phụ trách cách đọc catalog.

`@Version` phục vụ kiểm tra cập nhật cạnh tranh theo optimistic locking của JPA. Nó không tự tạo một chính sách retry hay biến mọi yêu cầu xuất bản lặp lại thành cùng một giao dịch.

Các kiểu public trong ví dụ được đặt ở các tệp Java tương ứng, dưới cùng package `com.example.learning` để minh họa rõ việc phát hiện fragment.

## 4. Default method: tiện ích ngắn dựa trên API sẵn có

Repository có thể khai báo:

```java
package com.example.learning;

import java.util.NoSuchElementException;

import org.springframework.data.jpa.repository.JpaRepository;

public interface CourseRepository
        extends JpaRepository<Course, Long>, CourseCatalog {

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

`getRequiredById`:

- Không cần tự viết JPQL.
- Không cần một lớp triển khai riêng.
- Tận dụng `findById` đã có.
- Chuyển một kết quả Optional thành hợp đồng “phải tìm thấy”.

Vì method có thân Java, đây không phải một tên method để parser suy diễn truy vấn. Phần truy cập dữ liệu thực tế trong helper vẫn là lời gọi `findById`.

Trong ví dụ này, chọn `NoSuchElementException` để giữ code ngắn. Ứng dụng thực tế có thể dùng exception riêng rồi ánh xạ ở biên HTTP. Không đưa `ResponseEntity`, HTTP status hoặc thông báo giao diện vào repository chỉ để phục vụ controller.

### Default method không phải nơi inject các cộng tác viên tùy ý

Interface không có constructor và trạng thái instance như một Spring service. Nếu helper bắt đầu cần EntityManager, Clock, dịch vụ quyền truy cập, mail client hoặc nhiều repository khác, đó là dấu hiệu phải xem lại trách nhiệm.

Không giải quyết bằng biến static giữ ApplicationContext rồi lấy bean theo tên. Cách đó che giấu dependency và làm kiểm thử khó hơn.

### Ngắn không đồng nghĩa với miễn phí

Một default method lặp qua 500 ID rồi gọi `findById` từng lần vẫn có thể gây nhiều lượt truy cập database. Việc triển khai nằm trong interface không làm Spring Data hợp nhất các lời gọi thành một query.

Nếu cần đọc một tập dữ liệu hiệu quả, cân nhắc query phù hợp hoặc fragment; đừng dùng default method như một vòng lặp thay thế thiết kế truy vấn.

## 5. Fragment: thêm cách truy cập dữ liệu do mình triển khai

Giả sử catalog cần:

- Chỉ lấy khóa học đã xuất bản.
- Có thể lọc theo category.
- Có thể lọc theo mốc thời gian tạo.
- Chỉ lấy tối đa một số phần tử.
- Trả DTO không chứa mô tả dài.

Đầu tiên định nghĩa DTO:

```java
package com.example.learning;

import java.time.Instant;

public record CatalogItem(
    Long id,
    String title,
    String category,
    Instant createdAt
) {
}
```

Sau đó là fragment interface:

```java
package com.example.learning;

import java.time.Instant;
import java.util.List;

public interface CourseCatalog {

    List<CatalogItem> findPublishedCatalog(
        String category,
        Instant createdAfter,
        int limit
    );
}
```

Fragment interface không cần kế thừa `JpaRepository` hay `Repository`. Nó chỉ khai báo phần chức năng bổ sung. `CourseRepository` ở phần trước đã kế thừa `CourseCatalog` để kết hợp API này với CRUD.

### Lớp triển khai theo tên fragment

```java
package com.example.learning;

import java.time.Instant;
import java.util.List;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.TypedQuery;

import org.springframework.transaction.annotation.Transactional;

public class CourseCatalogImpl implements CourseCatalog {

    @PersistenceContext
    private EntityManager entityManager;

    @Override
    @Transactional(readOnly = true)
    public List<CatalogItem> findPublishedCatalog(
            String category,
            Instant createdAfter,
            int limit) {

        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException(
                "limit phải nằm trong khoảng 1..100"
            );
        }

        String normalizedCategory =
            category == null || category.isBlank()
                ? null
                : category.trim();

        StringBuilder jpql = new StringBuilder("""
            select new com.example.learning.CatalogItem(
                c.id, c.title, c.category, c.createdAt
            )
            from Course c
            where c.published = true
            """);

        if (normalizedCategory != null) {
            jpql.append(" and c.category = :category");
        }

        if (createdAfter != null) {
            jpql.append(" and c.createdAt > :createdAfter");
        }

        jpql.append(" order by c.createdAt desc, c.id desc");

        TypedQuery<CatalogItem> query =
            entityManager.createQuery(
                jpql.toString(),
                CatalogItem.class
            );

        if (normalizedCategory != null) {
            query.setParameter(
                "category",
                normalizedCategory
            );
        }

        if (createdAfter != null) {
            query.setParameter(
                "createdAfter",
                createdAfter
            );
        }

        return query
            .setMaxResults(limit)
            .getResultList();
    }
}
```

Đây là một triển khai truy cập dữ liệu:

- Chọn cột bằng constructor expression.
- Ghép các nhánh query có cấu trúc do chương trình kiểm soát.
- Bind giá trị bằng tham số.
- Giới hạn kết quả tại query.
- Dùng thứ tự ổn định.

Không nối trực tiếp category do người dùng gửi vào chuỗi JPQL. Nếu sau này hỗ trợ sort động, tên thuộc tính cũng cần được ánh xạ từ danh sách được cho phép, thay vì ghép tùy ý.

Những query builder, query và danh sách kết quả là biến cục bộ. Không giữ chúng trong field của một fragment bean có thể được nhiều request sử dụng.

`@PersistenceContext` biểu diễn dependency vào EntityManager do hạ tầng quản lý. Không tự gọi `close()` trên EntityManager được inject như trong ví dụ. Khi có nhiều persistence unit, phải cấu hình rõ EntityManager tương ứng. [API PersistenceContext](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/persistencecontext).

### Phát hiện và ghép fragment

Theo quy ước mặc định, fragment `CourseCatalog` đi với lớp `CourseCatalogImpl`. Repository kế thừa interface fragment để đưa method vào API. Lớp triển khai phải nằm trong phạm vi mà cấu hình repository có thể phát hiện.

Quy ước cần nhớ là **tên fragment + hậu tố Impl**, không phải luôn đặt tên `CourseRepositoryImpl`. Tài liệu hiện hành khuyến nghị mô hình fragment và coi mô hình một custom implementation theo tên repository là cách cũ cần tránh cho thiết kế mới. [Custom Repository Implementations](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/custom-implementations.html).

Ví dụ không cần tự `new CourseCatalogImpl()` trong service. Hãy gọi:

```java
List<CatalogItem> items =
    courseRepository.findPublishedCatalog(
        "spring",
        null,
        20
    );
```

Spring Data chuyển lời gọi tới phần triển khai được ghép. Nếu cấu hình đã đổi `repositoryImplementationPostfix` thì tên lớp phải theo cấu hình đó.

## 6. Fragment không mặc nhiên là nơi chứa use case

Một fragment có dependency injection nên về mặt kỹ thuật có thể nhận audit repository, mail client hoặc payment client. Nhưng điều đó không làm chúng trở thành trách nhiệm truy cập dữ liệu.

Đặt câu hỏi: “Nếu đổi JPA sang một cách lưu trữ khác, phần code này là cơ chế phải viết lại, hay là thứ tự nghiệp vụ cần giữ?”

- Cách dựng JPQL, áp dụng lock/hint, ánh xạ kết quả: cơ chế persistence.
- Khi nào khóa học được phép xuất bản, cần ghi lịch sử gì và hành động nào phải cùng thành công: use case và mô hình nghiệp vụ.

Một truy vấn chỉ lấy `published = true` vẫn có thể nằm trong repository: đó là định nghĩa tập dữ liệu. Nhưng quyết định người gọi có quyền xuất bản khóa học hay được xem catalog nội bộ không cần được tổ chức ở ranh giới quyền và use case thích hợp.

Không suy từ một điều kiện SQL thành kết luận “repository đã xử lý toàn bộ quyền truy cập”.

## 7. Service: điều phối một hành động có ý nghĩa nghiệp vụ

Use case xuất bản cần thay đổi khóa học và tạo một dòng lịch sử.

Entity lịch sử tối giản:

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
@Table(name = "publication_audits")
public class PublicationAudit {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private Long courseId;

    @Column(nullable = false)
    private Instant recordedAt;

    protected PublicationAudit() {
    }

    public PublicationAudit(
            Long courseId,
            Instant recordedAt) {
        this.courseId = courseId;
        this.recordedAt = recordedAt;
    }

    public Long getId() {
        return id;
    }

    public Long getCourseId() {
        return courseId;
    }

    public Instant getRecordedAt() {
        return recordedAt;
    }
}
```

`courseId` được giữ dạng scalar để ví dụ tập trung vào phân chia trách nhiệm. Nếu schema yêu cầu khóa ngoại hoặc mapping quan hệ, cần thể hiện điều đó bằng migration/mapping tương ứng.

Repository lịch sử:

```java
package com.example.learning;

import org.springframework.data.jpa.repository.JpaRepository;

public interface PublicationAuditRepository
        extends JpaRepository<PublicationAudit, Long> {
}
```

Service điều phối:

```java
package com.example.learning;

import java.time.Clock;
import java.time.Instant;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseService {

    private final CourseRepository courseRepository;
    private final PublicationAuditRepository auditRepository;
    private final Clock clock;

    public CourseService(
            CourseRepository courseRepository,
            PublicationAuditRepository auditRepository,
            Clock clock) {
        this.courseRepository = courseRepository;
        this.auditRepository = auditRepository;
        this.clock = clock;
    }

    @Transactional
    public void publishCourse(Long courseId) {
        Course course =
            courseRepository.getRequiredById(courseId);

        if (course.isPublished()) {
            return;
        }

        course.publish();

        courseRepository.save(course);

        auditRepository.save(
            new PublicationAudit(
                course.getId(),
                Instant.now(clock)
            )
        );
    }
}
```

Bean Clock:

```java
package com.example.learning;

import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class TimeConfig {

    @Bean
    public Clock clock() {
        return Clock.systemUTC();
    }
}
```

Clock được inject để kiểm soát thời gian trong kiểm thử. Tương tự, những dependency nghiệp vụ khác được khai báo rõ ở constructor thay vì tìm ngầm trong một repository interface.

### Ba trách nhiệm trong cùng ví dụ

| Code | Trách nhiệm |
| --- | --- |
| `getRequiredById` | Chuyển cách dùng kết quả truy vấn đơn thành helper dễ gọi |
| `Course.publish` | Kiểm tra quy tắc nội tại và đổi trạng thái của entity |
| `CourseService.publishCourse` | Điều phối tải dữ liệu, thay đổi và audit trong một đơn vị công việc |
| `CourseCatalogImpl` | Triển khai cách đọc catalog có điều kiện động |

Service không cần sao chép điều kiện “title và description phải có” ra khỏi entity. Ngược lại, entity không cần biết JpaRepository, EntityManager hay audit repository.

## 8. Vì sao transaction thường bắt đầu ở service use case?

Hai lần gọi repository liên tiếp không tự trở thành một transaction chung.

Xét tình huống không có transaction bao trùm:

```text
save thay đổi khóa học
    -> transaction riêng có thể hoàn tất

save audit
    -> có thể thất bại

Kết quả có thể là khóa học đã đổi nhưng không có lịch sử
```

Trong ví dụ `CourseService`, `@Transactional` bao trùm cả hai thao tác, với giả định hai repository dùng cùng transaction manager và cùng cơ sở dữ liệu phục vụ use case:

```text
Bắt đầu transaction
    |
    +-- Tải khóa học
    +-- Chạy Course.publish()
    +-- Lưu trạng thái
    +-- Lưu audit
    |
Commit toàn bộ, hoặc rollback theo quy tắc đã cấu hình
```

Mặc định thông thường của Spring là tham gia transaction hiện có hoặc tạo transaction mới với propagation `REQUIRED`. Không phải mỗi lời gọi repository lại tạo một giao dịch độc lập khi đã có transaction ngoài phù hợp.

Spring Data mô tả service/facade như nơi xác định ranh giới transaction cho các thao tác phối hợp nhiều repository. Các method CRUD nền và fragment có metadata transaction riêng, nhưng chúng không thay thế việc thiết kế đơn vị công việc bao trùm. [Transactionality của Spring Data JPA](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/transactions.html).

`save` cũng không đồng nghĩa với commit ngay. Spring Data JPA chọn persist hoặc merge dựa vào trạng thái entity. Trong transaction của ví dụ, `Course` vừa được tải đang managed nên dirty checking đã có thể ghi nhận thay đổi; lời gọi save được giữ để thể hiện việc lưu qua abstraction repository. [Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/entity-persistence.html).

Nếu ghi audit phát sinh lỗi và transaction rollback, trạng thái bền vững trong database phải được kiểm tra từ một persistence context mới. Không dùng việc object Java vẫn mang `published = true` sau rollback để kết luận database đã commit.

## 9. Default method và fragment có transaction như thế nào?

### Default method không tự có transaction chỉ vì thuộc repository

Spring Data JPA không tự gán cấu hình transaction cho mọi query method và default method do người dùng khai báo. Một helper default gọi `findById` có thể sử dụng cấu hình transaction của thao tác CRUD đó, nhưng không vì thế mà toàn bộ một quy trình dài trong helper có transaction bao trùm.

Nếu cần transaction ở repository, có thể khai báo `@Transactional` tường minh trên hợp đồng thích hợp. Tuy nhiên, khi nội dung là một use case phối hợp nhiều bước, service thường diễn đạt ranh giới rõ hơn.

Đừng hiểu nhận định này thành “default method không hỗ trợ transaction”. Vấn đề là metadata và phạm vi giao dịch phải được xác định, không được suy ra từ từ khóa `default`.

### Fragment có thể có metadata transaction trên implementation

Trong ví dụ, method `CourseCatalogImpl.findPublishedCatalog` có `@Transactional(readOnly = true)`. Metadata này thuộc phần triển khai fragment.

Nếu method được gọi bên trong một transaction service với propagation mặc định, nó tham gia transaction ngoài phù hợp. `readOnly = true` ở một lời gọi tham gia không tự tách ra một transaction đọc mới.

`readOnly` cũng không phải bộ kiểm tra cấm mọi thay đổi dữ liệu ở cấp Java. Nó là metadata/hint được hạ tầng sử dụng; cách bảo vệ dữ liệu phải dựa trên hợp đồng và cấu hình phù hợp.

### Proxy phải thực sự tham gia

Với transaction kiểu proxy phổ biến, service phải là Spring bean và lời gọi phải đi qua proxy. Tự tạo `new CourseService(...)` không nhận được transaction advice.

Một method trong cùng service gọi trực tiếp một method khác có `@Transactional` cũng không tự mở thêm transaction theo annotation của method được gọi. Đây là self-invocation của class trong proxy mode. [Using @Transactional của Spring Framework](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

Không lấy quy tắc self-invocation của class này để kết luận tùy tiện rằng mọi lời gọi giữa các method trên repository proxy đều bị bỏ qua. Khi chẩn đoán, cần biết đối tượng và interceptor nào thực sự tham gia.

## 10. Những cách đặt code dễ gây nhầm

### Đưa toàn bộ publishCourse vào default method

Ban đầu có thể chỉ có vài dòng. Khi phải ghi audit, kiểm tra quyền và phát sự kiện, interface repository bắt đầu biết quá nhiều về ứng dụng.

Hệ quả là dependency khó biểu đạt, transaction khó nhìn thấy và API persistence chứa hành động vượt ra khỏi việc truy cập dữ liệu.

Hãy giữ helper như `getRequiredById` và để service gọi nó trong use case.

### Inject chính CourseRepository vào CourseCatalogImpl

Một fragment inject repository đang chứa chính nó dễ tạo dependency vòng hoặc một đường gọi quay lại method đang thực thi.

Nếu fragment cần thao tác JPA, sử dụng EntityManager hoặc dependency persistence phù hợp. Nếu cần phối hợp các repository để hoàn tất một use case, xem xét chuyển việc điều phối ra service.

### Để fragment gửi email sau khi update

Đây có thể là code hợp lệ về cú pháp nhưng trộn việc ghi dữ liệu với tác động bên ngoài. Transaction database không tự thu hồi email đã gửi khi có lỗi.

Nếu use case cần thông báo, service nên thể hiện chính sách phát thông báo, còn cơ chế sau commit/outbox được thiết kế theo mức bảo đảm cần có. Không giữ một lời gọi mạng trong fragment chỉ vì nó diễn ra “ngay sau khi lưu”.

### Cho service tự ghép nhiều chuỗi JPQL dài

Service có thể dùng EntityManager, nhưng nếu một phần đáng kể là query construction, binding và mapping, hãy tách phần đó thành fragment hoặc một thành phần query chuyên dụng. Service giữ lại câu chuyện nghiệp vụ và gọi hợp đồng truy vấn.

### Tạo service chỉ chuyển tiếp mọi method CRUD

Không phải mọi lời gọi repository đều cần một lớp chuyển tiếp giống hệt chữ ký. Một service có giá trị khi nó thể hiện use case, policy, transaction, phối hợp hoặc hợp đồng đầu ra của ứng dụng.

Đừng thêm nhiều lớp rỗng chỉ để đạt một số tầng cố định.

## 11. Fragment không được phát hiện: cách phân biệt lỗi wiring với lỗi nghiệp vụ

Nếu `findPublishedCatalog` không được ghép đúng, Spring Data có thể cố xử lý nó như một query method và báo không tìm thấy thuộc tính tương ứng.

Kiểm tra theo thứ tự:

1. `CourseRepository` có kế thừa `CourseCatalog` không?
2. Implementation có thực sự implements `CourseCatalog` không?
3. Tên lớp có theo `CourseCatalogImpl` hoặc postfix đã cấu hình không?
4. Lớp có nằm trong phạm vi discovery không?
5. Có nhiều implementation trùng tên hoặc cấu hình bean gây mơ hồ không?
6. Repository dùng đúng EntityManagerFactory và transaction manager không?

Đừng sửa method thành tên dài `findBy...` chỉ để tránh một lỗi wiring khi mục tiêu ban đầu là gọi fragment.

Custom fragments có thể ghi đè method nền và thứ tự ghép có ảnh hưởng khi trùng chữ ký. Với bài này, giữ chữ ký riêng biệt để làm rõ trách nhiệm. Nếu có chủ đích override `save` hoặc ghép nhiều fragment cùng method, cần thiết kế và kiểm thử riêng thay vì dựa vào thứ tự một cách ngầm định.

## 12. Kiểm thử từng trách nhiệm bằng loại bằng chứng phù hợp

| Phần cần kiểm tra | Cách kiểm tra có ý nghĩa | Điều chưa chứng minh được |
| --- | --- | --- |
| Default helper | Tìm thấy trả entity; không thấy phát exception đúng | Chưa chứng minh fragment được Spring ghép |
| Entity publish | Thiếu nội dung bị từ chối; hợp lệ đổi trạng thái | Chưa chứng minh SQL hoặc commit |
| Fragment | JPA integration test với dữ liệu lọc được và bị loại | Chưa chứng minh service rollback toàn bộ |
| Service policy | Unit test với repository mock và Clock cố định | Chưa chứng minh transaction advice |
| Service transaction | Gọi Spring bean thật và kiểm tra database sau lỗi | Chưa thay thế kiểm thử cạnh tranh |

### Kiểm tra fragment

Chuẩn bị ít nhất các nhóm:

- Khóa học chưa xuất bản.
- Khóa học xuất bản thuộc category cần tìm.
- Khóa học xuất bản thuộc category khác.
- Khóa học nằm hai phía của mốc createdAfter.
- Nhiều hàng có cùng createdAt để xác minh khóa phân định id.
- Số lượng vượt limit.

Gọi method qua `CourseRepository` trong một JPA integration test để đồng thời kiểm tra discovery và composition. Chỉ tự tạo `CourseCatalogImpl` rồi mock EntityManager chưa xác minh được Spring Data đã ghép fragment vào repository.

Kiểm tra cả nội dung DTO và giới hạn, không chỉ kiểm tra danh sách khác null.

### Kiểm tra transaction service

Cần có trường hợp thất bại sau khi đã thay đổi khóa học nhưng trước khi use case hoàn tất. Sau đó đọc lại database trong một transaction/persistence context mới để kiểm tra cả trạng thái khóa học và audit.

Không bao toàn bộ test bằng một transaction ngoài rồi kết luận đó là bằng chứng service tự mở giao dịch đúng. Transaction của test có thể che đi việc service thiếu `@Transactional`.

Cũng không dùng service được `new` thủ công với repository mock để assert rollback. Mock không commit và không rollback database.

### Kiểm tra cuộc gọi cạnh tranh nếu nghiệp vụ yêu cầu

Điều kiện `if (course.isPublished()) return` giúp một lời gọi sau khi dữ liệu đã cập nhật không tạo thêm audit. Nó không tự chứng minh hành vi của hai transaction đồng thời.

Ví dụ có `@Version` nên có thể phát hiện cập nhật cạnh tranh. Chính sách xử lý exception, retry và yêu cầu “mỗi lần chuyển trạng thái chỉ có một audit” phải được kiểm chứng theo hợp đồng của hệ thống.

## 13. Khi một yêu cầu chạm nhiều vùng trách nhiệm

Giả sử bổ sung yêu cầu:

> Người quản trị chỉ được xuất bản khóa học trong đơn vị của mình; danh mục công khai cần lọc theo category; sau xuất bản phải ghi lịch sử.

Có thể phân chia:

| Chi tiết yêu cầu | Vị trí hợp lý |
| --- | --- |
| Lấy entity theo ID hoặc báo không tồn tại | Default helper của repository |
| Kiểm tra quyền của người thực hiện đối với đơn vị | Thành phần quyền/policy và service use case |
| Nội dung khóa học đủ để xuất bản | Entity hoặc domain policy |
| Tải catalog với điều kiện và projection | Query method hoặc fragment |
| Cùng lưu trạng thái và audit | Service transaction |
| SQL, index, fetch plan phục vụ truy vấn | Tầng persistence và schema |

Fragment không nhất thiết được chọn cho mọi truy vấn. Nếu `@Query` hoặc derived query đã biểu đạt rõ và dễ kiểm soát, có thể dùng trực tiếp. Chỉ thêm custom implementation khi việc tự triển khai đem lại giá trị về khả năng diễn đạt, tái sử dụng hoặc kiểm soát persistence.

Ngược lại, một service có thể phối hợp nhiều repository dù mỗi query đều đơn giản. Độ phức tạp câu SQL và độ phức tạp use case là hai trục độc lập.

## 14. Quy trình quyết định khi thêm một method

1. Viết rõ mục đích của method bằng một câu.
2. Nếu chỉ là một phép kết hợp ngắn của API repository hiện có, cân nhắc default method.
3. Nếu cần tự triển khai query hoặc thao tác persistence, định nghĩa fragment interface và implementation có phạm vi rõ.
4. Nếu mô tả là một hành động nghiệp vụ gồm nhiều bước, đặt use case trong service và xác định transaction.
5. Đưa invariant thuộc bản thân đối tượng vào entity/domain model khi thích hợp.
6. Kiểm tra dependency có đi theo hướng dễ hiểu không: service sử dụng persistence, fragment không quay lại điều phối service chứa nó.
7. Chọn kiểm thử theo điều cần chứng minh: logic, wiring, SQL hay transaction.
8. Nếu method bắt đầu làm thêm trách nhiệm mới, tách theo trách nhiệm thay vì chỉ đổi tên lớp.

Một thiết kế tốt có thể dùng cả ba trong cùng use case. Điều quan trọng là người đọc biết helper đang làm gì, fragment cung cấp cơ chế nào và service bảo đảm điều gì cho toàn bộ hành động.

## 15. Bài thực hành

1. Tạo các entity, DTO, fragment và repository trong ví dụ.
2. Gọi `getRequiredById` với ID tồn tại và không tồn tại, ghi rõ hợp đồng exception.
3. Gọi `findPublishedCatalog` với từng tổ hợp category và createdAfter, xác minh limit và sort.
4. Gọi `publishCourse` thông qua Spring service, kiểm tra trạng thái cùng audit sau commit.
5. Tạo một tình huống lỗi ở bước ghi audit rồi kiểm tra rollback từ persistence context mới.
6. Chuyển việc query construction vào service trong một bản thử, sau đó giải thích phần nào nên trả về fragment.
7. Giải thích vì sao gửi email trong fragment hoặc gọi hai repository từ default method không tự giải quyết tính nguyên tử của use case.

Sau bài thực hành, bạn cần chỉ ra được một đoạn code đang thể hiện tiện ích repository, cơ chế persistence hay một hành động nghiệp vụ, và chọn đúng ranh giới transaction cho hành động đó.
