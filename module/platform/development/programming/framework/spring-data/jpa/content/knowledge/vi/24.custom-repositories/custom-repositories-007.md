# Tùy chỉnh lớp Repository cơ sở và repositoryBaseClass

Khi nhiều repository cần cùng một thao tác hạ tầng JPA, việc sao chép một fragment giống nhau vào từng nơi có thể làm API và hành vi khó duy trì. Spring Data JPA cho phép thay lớp implementation cơ sở dùng để tạo repository bằng thuộc tính `repositoryBaseClass`.

Cơ chế này phù hợp với một khả năng chung có ngữ nghĩa rõ ràng cho nhiều entity. Nó không thay thế service nghiệp vụ và cũng không có nghĩa mọi thao tác repository tự đi qua một đoạn mã override duy nhất.

Bài học xây dựng một base repository thêm phương thức `persistNew`, giữ hành vi `save` chuẩn, rồi giải thích phạm vi áp dụng, transaction, kiểm thử và những giới hạn khi tùy biến quá rộng. Ví dụ dùng Spring Data JPA 3.x cùng Jakarta Persistence.

## 1. Repository có nhiều phần tham gia implementation

Một repository interface thường được tạo thành proxy. Phía sau proxy có thể có:

- Implementation cơ sở cho các thao tác chuẩn như `save`, `findById`, `delete`.
- Query methods được Spring Data tạo hoặc chạy từ `@Query`.
- Những fragment tùy biến được ghép vào repository.
- Các interceptor cho transaction và các chức năng hạ tầng khác.

Có thể hình dung:

```mermaid
flowchart LR
    A[CourseRepository interface] --> B[Spring Data repository proxy]
    B --> C[Base implementation]
    B --> D[Query method execution]
    B --> E[Custom fragments]
    F[Repository configuration] --> B
```

Mặc định, Spring Data JPA dùng `SimpleJpaRepository` làm implementation nền tảng. Một custom base class có thể kế thừa lớp đó để tái sử dụng CRUD chuẩn và bổ sung hành vi dùng chung.

Cấu hình `repositoryBaseClass` thông báo cho repository factory chọn lớp mới. Chỉ viết một class có tên giống repository hoặc thêm `@Repository` không tự thay implementation cơ sở của tất cả proxy. [Customize the base repository](https://docs.spring.io/spring-data/jpa/reference/repositories/custom-implementations.html)

## 2. Chọn đúng mức tùy biến

| Nhu cầu | Cách nên đánh giá trước |
|---|---|
| Một helper chỉ dùng các method đã có, không cần EntityManager | Default method trên interface nếu ngữ nghĩa phù hợp |
| Một nhóm query đặc thù của một aggregate | Repository fragment |
| Thao tác JPA dùng chung cho nhiều entity | Custom base repository |
| Một use case phối hợp nhiều repository và rule nghiệp vụ | Service/facade có transaction |
| Thay cơ chế tạo repository/metadata sâu | Custom repository factory/factory bean |

Không chọn base class chỉ vì nhiều service có một đoạn mã giống nhau. Ví dụ “duyệt đơn hàng”, “cấp quyền khóa học” hoặc “gửi thông báo” có ranh giới nghiệp vụ không nên trở thành method generic cho mọi entity.

Một khả năng chung cần có hợp đồng ổn định: đầu vào nào hợp lệ, tham gia transaction thế nào, có flush không và tác động tới persistence context ra sao.

## 3. Phân biệt interface cơ sở và class implementation

Hai thành phần có trách nhiệm khác nhau:

```text
BaseRepository<T, ID>
  → API mà repository cụ thể muốn công bố

JpaBaseRepository<T, ID>
  → Mã thực hiện API bằng JPA

repositoryBaseClass = JpaBaseRepository.class
  → Cấu hình factory chọn implementation
```

Nếu chỉ tạo interface mở rộng mà không đăng ký implementation, framework có thể coi method chưa được thực hiện là query method rồi cố phân tích tên không phù hợp.

Nếu chỉ đăng ký implementation có thêm method nhưng repository interface không công bố method đó, client dùng interface vẫn không gọi được nó một cách tự nhiên.

Đừng dùng cast sang class implementation để vượt qua thiếu sót ở API interface. Repository được inject là proxy; thiết kế interface đúng giúp giữ abstraction và kiểm thử rõ ràng.

## 4. Định nghĩa hợp đồng persistNew

Trong ví dụ:

```text
persistNew(entity):
  - Caller có ý định lưu một entity mới.
  - Gọi EntityManager.persist trực tiếp.
  - Trả lại instance đầu vào.
  - Không tự flush hoặc commit.
  - Tham gia transaction theo cấu hình Spring.
```

Method giúp diễn tả một luồng insert mới rõ ràng, đặc biệt khi entity dùng ID gán trước và caller không muốn repository tự chọn nhánh merge.

Nó không có nghĩa:

- Một UPSERT nguyên tử của database.
- Tự kiểm tra ID tồn tại bằng SELECT trước khi ghi.
- Luôn phát một INSERT ngay tại dòng gọi.
- Chấp nhận một detached entity có hàng cũ như một thao tác update.
- Ép một entity managed đã tồn tại thành một hàng mới khác.

JPA `persist` có ngữ nghĩa lifecycle riêng. Caller và constraint database vẫn chịu trách nhiệm về state, tính duy nhất và rule tạo mới.

## 5. Interface dùng chung với NoRepositoryBean

```java
package com.example.catalog.persistence;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseRepository<T, ID> extends JpaRepository<T, ID> {
    <S extends T> S persistNew(S entity);
}
```

`@NoRepositoryBean` cho biết đây là interface trung gian, không phải một repository cụ thể cần tạo bean với domain type chưa được xác định.

Không dùng annotation này trên repository nghiệp vụ mà ứng dụng thực sự cần inject. Repository cụ thể sẽ cung cấp `T` và `ID` rồi trở thành candidate được scan.

Chữ ký generic `<S extends T> S` giữ subtype của đầu vào và tương thích cách thiết kế các method save trong repository chuẩn. Không thay mọi kiểu bằng `Object` rồi cast ở service.

## 6. Implementation kế thừa SimpleJpaRepository

```java
package com.example.catalog.persistence;

import jakarta.persistence.EntityManager;
import org.springframework.data.jpa.repository.support.JpaEntityInformation;
import org.springframework.data.jpa.repository.support.SimpleJpaRepository;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.Assert;

@Transactional(readOnly = true)
public class JpaBaseRepository<T, ID>
        extends SimpleJpaRepository<T, ID>
        implements BaseRepository<T, ID> {

    private final EntityManager entityManager;

    public JpaBaseRepository(
            JpaEntityInformation<T, ?> entityInformation,
            EntityManager entityManager) {
        super(entityInformation, entityManager);
        this.entityManager = entityManager;
    }

    @Override
    @Transactional
    public <S extends T> S persistNew(S entity) {
        Assert.notNull(entity, "entity must not be null");
        entityManager.persist(entity);
        return entity;
    }
}
```

Constructor nhận `JpaEntityInformation` và `EntityManager`, rồi chuyển chúng cho superclass. Đây là dạng constructor mà hạ tầng JPA repository factory sử dụng khi tạo target cho từng domain type. [Constructor của custom base repository](https://docs.spring.io/spring-data/jpa/reference/data-commons/3.5/repositories/custom-implementations.html)

Không cần tạo một bean singleton `JpaBaseRepository` bằng `@Component` để dùng chung cho mọi entity. Factory tạo instance target phù hợp với metadata của từng repository.

Không tự đóng EntityManager được truyền vào. Đây là tài nguyên được hạ tầng quản lý; shared proxy của nó phối hợp với persistence context/transaction hiện tại.

Class-level transaction read-only làm ý định đọc mặc định rõ ràng, còn `persistNew` khai báo transaction ghi. Không coi `readOnly=true` là một cơ chế phân quyền hoặc một lời bảo đảm mọi database sẽ chủ động từ chối ghi.

## 7. Entity và repository cụ thể

Ví dụ entity khóa sinh tự động:

```java
package com.example.catalog.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "course_catalog")
public class Course {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    protected Course() {
    }

    public Course(String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("title must not be blank");
        }
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

Repository:

```java
package com.example.catalog.repository;

import java.util.List;
import com.example.catalog.domain.Course;
import com.example.catalog.persistence.BaseRepository;

public interface CourseRepository extends BaseRepository<Course, Long> {
    List<Course> findByTitleContaining(String title);
}
```

Client có cả CRUD chuẩn, derived query và `persistNew`:

```java
Course created = courseRepository.persistNew(new Course("JPA nâng cao"));
```

Không cần viết `CourseRepositoryImpl` chỉ để lặp lại đoạn `entityManager.persist` của mọi repository.

## 8. Đăng ký repositoryBaseClass và giới hạn package scan

Tạo một marker trong package repository:

```java
package com.example.catalog.repository;

public interface CatalogRepositoryMarker {
}
```

Marker không extends `Repository`; nó chỉ giúp cấu hình package theo cách có kiểm tra tên type khi refactor.

Cấu hình:

```java
package com.example.catalog.config;

import com.example.catalog.persistence.JpaBaseRepository;
import com.example.catalog.repository.CatalogRepositoryMarker;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(
        basePackageClasses = CatalogRepositoryMarker.class,
        repositoryBaseClass = JpaBaseRepository.class)
public class JpaRepositoryConfiguration {
}
```

Các repository trong package marker và phạm vi con được cấu hình sẽ dùng base class được chọn. `basePackageClasses` là cách thay thế type-safe cho chuỗi `basePackages`. [API EnableJpaRepositories](https://docs.spring.io/spring-data/data-jpa/reference/3.5/api/java/org/springframework/data/jpa/repository/config/EnableJpaRepositories.html)

Cấu hình này phải được ứng dụng nạp, ví dụ qua component scan từ application package cha hoặc import tường minh. Entity cũng phải nằm trong entity scan của persistence unit tương ứng; repository scan không tự thay thế mọi cấu hình entity scan.

Trong Spring Boot, khi thêm cấu hình repository tường minh, cần kiểm tra phạm vi repository được kích hoạt. Nếu trước đó ứng dụng dựa vào auto-configuration để scan nhiều package, không vô tình chỉ đăng ký một package rồi bỏ sót các repository còn lại.

## 9. Phạm vi áp dụng không chỉ phụ thuộc interface kế thừa

Có hai phạm vi cần tách biệt:

- `repositoryBaseClass` chọn implementation nền cho những repository được tạo bởi cấu hình đó.
- `extends BaseRepository<...>` công bố API mở rộng trên interface cụ thể.

Một repository trong cùng scan chỉ extends `JpaRepository` vẫn có thể được tạo với base target mới, nhưng không công bố method `persistNew` qua interface của nó.

Nếu base class override một method CRUD chuẩn, thay đổi có thể ảnh hưởng tới mọi repository thuộc cấu hình scan, kể cả những repository không dùng interface `BaseRepository` riêng.

Đây là lý do cần xác định phạm vi scan hẹp và kiểm thử nhiều domain type. Một thay đổi ở lớp nền có thể tác động hàng chục repository với giả định khác nhau về ID, version, cascade và transaction.

## 10. Transaction của method mới và transaction service

`persistNew` có `@Transactional` để khi được gọi qua repository proxy, nó có cấu hình giao dịch ghi phù hợp. Nhưng nếu caller đã có transaction, method thông thường sẽ tham gia transaction đó.

Ví dụ use case:

```java
import com.example.catalog.domain.Course;
import com.example.catalog.repository.CourseRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseCreationService {
    private final CourseRepository repository;

    public CourseCreationService(CourseRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Long createCourse(String title) {
        Course course = repository.persistNew(new Course(title));
        return course.getId();
    }
}
```

Ranh giới service giúp các thao tác trong cùng use case tham gia một đơn vị công việc. ID được cấp không đồng nghĩa transaction đã commit; commit còn có thể thất bại sau khi method nghiệp vụ thực hiện các bước của nó.

Không gọi method ghi từ một outer transaction read-only rồi kỳ vọng annotation mặc định phía trong tự đổi transaction hiện hữu thành writable. Thiết kế ranh giới transaction theo use case và kiểm tra cấu hình propagation khi cần.

Spring Data JPA cũng khuyến nghị đặt transaction ở điểm bắt đầu một unit of work để kiểm soát tính nhất quán và sự tham gia giao dịch. [Transactionality](https://docs.spring.io/spring-data/jpa/reference/jpa/transactions.html)

## 11. Giữ ngữ nghĩa save khi override

Base class có thể override các method CRUD. Khi làm vậy, cần giữ rõ hợp đồng mà các repository/service đang dựa vào.

Những thay đổi dễ gây lỗi:

- Thay toàn bộ `save` bằng `persist`, làm detached update đi vào đường không phù hợp.
- Gọi `flush` sau mọi save, làm thay đổi thời điểm SQL/lỗi và giảm cơ hội JDBC batch.
- Đổi `delete` thành soft delete nhưng các đường batch/native/query khác vẫn xóa hoặc đọc dữ liệu theo rule cũ.
- Bắt exception rồi trả entity như thể thao tác thành công.
- Tự clear persistence context sau ghi, làm các entity khác trong cùng transaction bị detach.

Nếu chỉ muốn thêm một thao tác có ngữ nghĩa mới, method riêng như `persistNew` giúp client chọn ý định tường minh và giữ `save` chuẩn.

Nếu thật sự override `save`, giữ chữ ký generic chính xác, cấu hình transaction phù hợp và kiểm thử cả new/managed/detached cùng các loại ID/version đang dùng. Không chỉ kiểm tra một entity generated-ID mới.

Cũng không giả định mọi đường ghi đều đi qua `save`: dirty checking, bulk update, native SQL, cascade hoặc code dùng EntityManager trực tiếp có đường thực thi riêng.

## 12. Phân biệt base class với fragment và postfix

| Cơ chế | Cách được dùng | Phạm vi điển hình |
|---|---|---|
| Base class | Khai báo `repositoryBaseClass` | Implementation nền cho repository trong cấu hình scan |
| Fragment | Interface khả năng + implementation được ghép vào repository | Một hoặc một nhóm repository chọn dùng |
| Implementation postfix | Quy tắc tìm implementation tương ứng của cơ chế discovery | Không tự chọn base class |
| Factory bean tùy biến | Thay cách factory tạo/compose repository | Hạ tầng sâu hơn, cần lý do cụ thể |

Tên `JpaBaseRepository` trong ví dụ không cần có hậu tố `Impl` vì nó được cấu hình trực tiếp bằng class reference. Đổi `repositoryImplementationPostfix` không phải cách thay thế khai báo `repositoryBaseClass`.

Nếu fragment và base class cùng thực hiện một signature, cơ chế composition/ưu tiên có thể quyết định nơi nhận lời gọi. Tránh tạo nhiều implementation cạnh tranh chỉ để thử xem nơi nào chạy; đặt hợp đồng và kiểm thử hành vi cuối qua proxy.

Đối với query đặc thù như tìm kiếm khóa học theo một bộ tiêu chí phức tạp, fragment thường giữ API rõ hơn việc thêm mọi nhu cầu vào một generic base cho toàn hệ thống.

## 13. Constructor của base class không phải DI tùy ý

Repository factory biết cách cung cấp metadata entity và tài nguyên JPA mà nó quản lý. Nó không mặc định dùng mọi constructor giống một bean service thông thường có các dependency bất kỳ.

Nếu thêm constructor yêu cầu `PricingService`, `MailSender` hoặc một collaborator khác mà factory không cung cấp, ứng dụng có thể không tạo được repository target.

Đánh giá lại thiết kế trước khi mở rộng factory:

1. Dependency có phải nghiệp vụ thuộc service không?
2. Chỉ một nhóm repository cần dependency đó, có phù hợp fragment không?
3. Có thật sự là một chính sách hạ tầng xuyên suốt các repository không?
4. Việc tùy biến factory có chi phí bảo trì đáng chấp nhận không?

Không dùng lookup toàn cục vào application context chỉ để che một dependency sai tầng. Base class generic nên giữ ít phụ thuộc và có hợp đồng dễ kiểm tra.

## 14. Nhiều persistence unit

Một ứng dụng có thể có nhiều nhóm repository, EntityManagerFactory và transaction manager. Khi đó mỗi cấu hình scan phải chỉ rõ nhóm tài nguyên của nó.

Ví dụ cấu hình rút gọn:

```java
@EnableJpaRepositories(
        basePackages = "com.example.catalog.repository",
        repositoryBaseClass = JpaBaseRepository.class,
        entityManagerFactoryRef = "catalogEntityManagerFactory",
        transactionManagerRef = "catalogTransactionManager")
```

Các bean được đặt tên phải tồn tại và domain entity phải được quản lý trong đúng persistence unit. Đoạn trích không tự tạo datasource hoặc transaction manager.

Dùng EntityManager được factory truyền vào constructor giúp base target gắn với đúng nhóm repository. Nếu tự inject một EntityManager mặc định khác vào implementation, có thể làm method mở rộng thao tác sai persistence unit dù CRUD kế thừa đang dùng đúng nơi.

Giữ các package scan không chồng lấn ngoài ý định để tránh đăng ký trùng repository bean. Một transaction của persistence unit A cũng không tự tạo tính atomic cho thao tác ở persistence unit B.

## 15. Kiểm thử wiring và hành vi qua repository proxy

Test cần gọi method từ repository được Spring tạo, không chỉ `new JpaBaseRepository(...)` trong unit test. Cách đó mới chứng minh `repositoryBaseClass`, interface và transaction interceptor được ghép đúng.

Ví dụ:

```java
import com.example.catalog.config.JpaRepositoryConfiguration;
import com.example.catalog.domain.Course;
import com.example.catalog.repository.CourseRepository;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
@Import(JpaRepositoryConfiguration.class)
class BaseRepositoryIntegrationTest {
    @Autowired
    CourseRepository repository;

    @Autowired
    EntityManager entityManager;

    @Test
    void customMethodAndInheritedQueriesWorkTogether() {
        Course input = new Course("JPA nền tảng");
        Course saved = repository.persistNew(input);

        assertThat(saved).isSameAs(input);
        entityManager.flush();
        Long id = saved.getId();
        entityManager.clear();

        assertThat(repository.findById(id).orElseThrow().getTitle())
                .isEqualTo("JPA nền tảng");
        assertThat(repository.findByTitleContaining("nền tảng"))
                .extracting(Course::getId)
                .contains(id);
    }
}
```

Test slice phải nạp đúng repository configuration. Nếu test dùng auto-configuration mặc định khác với production, nó có thể tạo `SimpleJpaRepository` và chưa bảo vệ cấu hình tùy biến cần kiểm tra.

Ở repository test này có transaction bao quanh, nên nó chứng minh logic/wiring nhưng chưa chứng minh method tự mở transaction khi caller không có transaction. Nếu đó là yêu cầu cần bảo vệ, thêm test riêng ngoài transaction bao quanh và cleanup dữ liệu theo quy trình suite.

`flush` và `clear` giúp đọc lại DB thay vì chỉ thấy đối tượng còn trong first-level cache. Chúng không chứng minh commit thành công ở một transaction độc lập.

## 16. Ma trận kiểm thử nên có khi áp dụng rộng

| Trường hợp | Điều cần xác nhận |
|---|---|
| Entity generated-ID mới | persistNew quản lý/lưu đúng và generator hoạt động |
| Entity assigned-ID mới | Không bị nhánh merge của save áp ngoài ý định |
| Hai domain type/ID type khác nhau | Generic metadata không bị hard-code cho một entity |
| Entity có ID trùng hàng cũ | Không vô tình thực hiện update như một upsert |
| Thao tác inherited save/find/delete | Hợp đồng chuẩn vẫn đúng theo thay đổi đã chọn |
| Derived query và @Query | Không bị base class làm sai cơ chế query |
| Có outer transaction | Method tham gia và rollback đúng unit of work |
| Không có outer transaction | Method mới có transaction phù hợp nếu cần |
| Nhiều persistence unit | Target dùng đúng EntityManager và transaction manager |
| Fragment trùng signature nếu có | Hành vi cuối đúng theo composition dự kiến |

Khi kiểm tra duplicate với persist, lỗi có thể xuất hiện khi gọi, flush hoặc commit tùy trạng thái/provider. Không bắt quá hẹp một vị trí rồi kết luận DB không bảo vệ dữ liệu.

Sau lỗi persistence làm transaction thất bại, không tiếp tục dùng cùng context như thể mọi thao tác còn bình thường. Thiết kế test lỗi với ranh giới rollback phù hợp.

## 17. Chẩn đoán lỗi cấu hình

| Triệu chứng | Nguyên nhân có thể gặp | Hướng xử lý |
|---|---|---|
| Không tạo được bean cho BaseRepository generic | Thiếu @NoRepositoryBean | Đánh dấu interface trung gian đúng |
| Framework cố phân tích persistNew thành query | Base class chưa được chọn hoặc signature không khớp | Kiểm tra configuration được nạp và interface/implementation |
| Không có constructor phù hợp | Constructor không theo dạng factory sử dụng | Cung cấp JpaEntityInformation + EntityManager |
| Service không gọi được method mới | Interface cụ thể không extends BaseRepository | Công bố API đúng thay vì cast target |
| Một số repository biến mất sau thêm cấu hình | Scan tường minh bỏ sót package | Đối chiếu toàn bộ phạm vi đăng ký |
| Trùng repository bean | Nhiều cấu hình scan chồng lấn | Chia package/phạm vi rõ ràng |
| Method mới ghi lỗi transaction | Thiếu metadata transaction hoặc outer read-only | Kiểm tra method và unit of work ở service |
| CRUD đúng nhưng method mở rộng sai database | Implementation dùng EntityManager khác | Dùng tài nguyên factory truyền đúng persistence unit |
| Override save không bắt mọi thay đổi dữ liệu | Có các đường dirty checking/bulk/native/cascade | Không dùng override làm policy xuyên suốt khi chưa bao phủ |
| Test pass nhưng production không dùng base mới | Test import cấu hình riêng khác production | Nạp và kiểm tra configuration thật ở integration test |

## 18. Giữ base repository nhỏ và có trách nhiệm rõ

Một base repository quá lớn dễ trở thành nơi chứa mọi tiện ích persistence lẫn nghiệp vụ. Mỗi method thêm vào mở rộng hợp đồng cho nhiều entity, nên chi phí thay đổi và kiểm thử tăng theo phạm vi dùng.

Các câu hỏi trước khi thêm method:

- Nó có ý nghĩa nhất quán với mọi domain type được áp dụng không?
- Nó có làm thay đổi persistence context của những entity khác không?
- Nó có tự flush/clear hoặc commit ngoài kỳ vọng của caller không?
- Nó có phụ thuộc trạng thái nghiệp vụ mà generic type không diễn tả được không?
- Nó có phải một fragment hoặc service rõ ràng hơn không?

Đối với soft delete, tenant isolation hoặc auditing, cần xem xét mọi đường đọc/ghi và cơ chế chuyên biệt phù hợp. Một override `findAll` hoặc `deleteById` đơn lẻ không tự bảo vệ toàn bộ hệ thống khỏi những đường query khác.

## 19. Bài thực hành

Tạo base repository theo ví dụ:

1. Khai báo interface generic có @NoRepositoryBean và method persistNew.
2. Implement bằng class extends SimpleJpaRepository với constructor đúng.
3. Đăng ký repositoryBaseClass trong một package scan có marker rõ ràng.
4. Tạo một repository generated-ID và một repository assigned-ID cùng dùng API.
5. Kiểm tra method mới, CRUD kế thừa và một derived query qua proxy.
6. Kiểm tra rollback khi use case service có nhiều thao tác.
7. Đánh giá kết quả nếu bỏ annotation transaction hoặc không nạp configuration trong test lab.
8. Viết phạm vi ảnh hưởng trước khi đề xuất override bất kỳ method chuẩn nào.

Không cần tùy biến factory chỉ để hoàn thành ví dụ cơ sở. Trước hết chứng minh wiring và hợp đồng method đã đúng trên cấu hình repository hiện tại.

## 20. Tiêu chí hoàn thành

Sau bài học, cần thực hiện được:

- Phân biệt interface API, base implementation, query execution và fragments.
- Dùng @NoRepositoryBean đúng cho interface generic trung gian.
- Kế thừa SimpleJpaRepository với constructor mà repository factory hỗ trợ.
- Đăng ký repositoryBaseClass và hiểu phạm vi package scan.
- Giữ transaction rõ cho method mới và unit of work ở service.
- Biết giới hạn khi override CRUD, không thay đổi ngầm persist/merge/flush cho toàn hệ thống.
- Kiểm thử qua proxy với cấu hình và persistence unit thực sự cần bảo vệ.
- Chọn fragment/default method/service khi base class không phải phạm vi phù hợp.

repositoryBaseClass cung cấp một điểm mở rộng cho hạ tầng JPA dùng chung. Giá trị của nó nằm ở một hợp đồng nhỏ, nhất quán và được kiểm thử trên toàn phạm vi repository áp dụng, thay vì một lớp nền chứa nhiều hành vi khó dự đoán.