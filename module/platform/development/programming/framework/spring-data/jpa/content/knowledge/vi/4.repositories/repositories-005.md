# Cơ chế tạo proxy và vai trò của SimpleJpaRepository

Khi khai báo một interface kế thừa `JpaRepository`, bạn có thể inject và gọi repository dù không viết một lớp triển khai riêng. Điều này không có nghĩa mọi phương thức đều được Spring Data JPA chuyển thành một thân hàm Java mới. Hạ tầng repository tạo một proxy, kết hợp implementation cơ sở, các query method và những fragment tùy chỉnh theo metadata của interface.

`SimpleJpaRepository` là implementation cơ sở mặc định quan trọng trong cơ chế đó. Nó cung cấp nhiều hành vi CRUD và thao tác JPA dùng chung, rồi làm việc với `EntityManager`. Các phương thức như `findByStatus(...)` do bạn khai báo không cần tồn tại trực tiếp trong lớp này; chúng được xử lý qua hạ tầng truy vấn của repository.

Bài này lấy Spring Data JPA 3.5 làm mốc cho các tên lớp và ví dụ. Tên interceptor, chi tiết lắp ghép và thời điểm khởi tạo có thể thay đổi theo phiên bản hoặc cấu hình. Mục tiêu là hiểu vai trò và đường thực thi để thiết kế tầng persistence, không phụ thuộc vào tên lớp proxy ngẫu nhiên ở runtime.

## 1. Một repository có nhiều loại phương thức

Giả sử ứng dụng quản lý đơn mua hàng với entity sau:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String status;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String status) {
        this.status = status;
    }

    public Long getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public void changeStatus(String status) {
        this.status = status;
    }
}
```

Repository minh họa:

```java
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    List<PurchaseOrder> findByStatus(String status);

    boolean existsByStatus(String status);

    @Query("""
            select o
            from PurchaseOrder o
            where o.status = :status
            order by o.id
            """)
    List<PurchaseOrder> findOrderedByStatus(@Param("status") String status);

    default boolean hasPendingOrders() {
        return existsByStatus("PENDING");
    }
}
```

Trong cùng một interface, có các đường thực thi khác nhau:

| Phương thức | Nguồn hành vi chính |
|---|---|
| `save`, `findById`, `findAll`, `delete` kế thừa | Implementation cơ sở JPA, mặc định thường là `SimpleJpaRepository`. |
| `findByStatus`, `existsByStatus` | Hạ tầng query method suy ra truy vấn từ tên. |
| `findOrderedByStatus` | Hạ tầng query method xử lý khai báo `@Query`. |
| `hasPendingOrders` | Thân default method đã viết trong interface. |
| Method từ fragment tùy chỉnh | Implementation fragment do ứng dụng cung cấp. |

Đây là cách phân loại theo cấu hình thông thường. Một fragment hoặc base class tùy chỉnh có thể thay đổi đường xử lý một số chữ ký, nên cần xem composition thực tế khi dự án đã mở rộng repository.

## 2. Proxy repository nằm ở đâu trong ứng dụng?

Luồng tổng quát:

```text
Service nghiệp vụ
       |
       v
Bean repository được inject: proxy
       |
       +--> Hạ tầng advice: transaction, metadata, exception translation...
       |
       +--> Chọn đường thực thi phương thức
                |
                +--> Base implementation: SimpleJpaRepository
                |
                +--> RepositoryQuery cho query method
                |
                +--> Custom fragment
                |
                +--> Default method của interface
                         |
                         v
              EntityManager / persistence provider
                         |
                         v
                       JDBC
                         |
                         v
                    Database
```

Sơ đồ diễn tả vai trò, không quy định một thứ tự interceptor cố định cho mọi cấu hình. Các đường không nhất thiết đi qua tất cả các nhánh.

Proxy triển khai interface repository mà service yêu cầu. Với repository dạng interface, cơ chế thường sử dụng proxy dựa trên interface; ứng dụng có thể còn có các lớp proxy bổ sung do cấu hình AOP hoặc khởi tạo lazy.

Hợp đồng mà service nên sử dụng vẫn là `PurchaseOrderRepository`. Không cast bean đó sang `SimpleJpaRepository`, không phụ thuộc một tên như `$Proxy123`, và không coi proxy là một entity được JPA quản lý.

## 3. Từ interface đến bean repository

### Bước 1: phát hiện các interface thuộc phạm vi cấu hình

Hạ tầng repository tìm những interface thích hợp trong package đã cấu hình. Ứng dụng Spring Boot có thể tự cấu hình phạm vi repository theo điều kiện của nó; cấu hình tường minh sử dụng `@EnableJpaRepositories` khi cần.

Ví dụ:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(basePackages = "com.example.orders.persistence")
class RepositoryConfiguration {
}
```

Ví dụ giả định `DataSource`, `EntityManagerFactory`, transaction manager và entity scanning đã được chuẩn bị. Annotation này không thay thế toàn bộ cấu hình persistence. Với nhiều persistence unit, còn phải chọn đúng factory và transaction manager cho nhóm repository. [Spring Data JPA: Repository Configuration](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/create-instances.html).

Không cần thêm `@Repository` trên mọi interface chỉ để Spring Data tạo implementation nếu interface đã được cơ chế repository scanning nhận diện. Annotation stereotype thông thường và repository scanning không phải hai tên gọi của cùng một thao tác.

### Bước 2: đăng ký hạ tầng factory cho từng repository

Đối với JPA, `JpaRepositoryFactoryBean` là adapter tham gia cơ chế `FactoryBean` của Spring để tạo repository. Nó nhận interface và những thành phần JPA cần thiết, rồi phối hợp với repository factory.

Phân biệt hai tên gần nhau:

| Thành phần | Vai trò |
|---|---|
| `JpaRepositoryFactoryBean` | Tích hợp việc tạo repository vào vòng đời và cấu hình bean của Spring. |
| `JpaRepositoryFactory` | Factory chuyên biệt JPA, tạo metadata/target/composition cho repository. |
| `RepositoryFactorySupport` | Hạ tầng chung của Spring Data cho việc tạo repository proxy. |

`JpaRepositoryFactoryBean` không phải repository nghiệp vụ mà service thông thường cần inject. Service nhận sản phẩm repository của factory. [JpaRepositoryFactoryBean API](https://docs.spring.io/spring-data/jpa/docs/3.5.0/api/org/springframework/data/jpa/repository/support/JpaRepositoryFactoryBean.html).

### Bước 3: phân tích metadata

Từ `JpaRepository<PurchaseOrder, Long>`, hạ tầng xác định domain type `PurchaseOrder` và kiểu ID `Long`. Nó còn cần biết:

- Những phương thức thuộc implementation cơ sở.
- Những phương thức cần cơ chế query lookup.
- Những fragment được bổ sung.
- Thông tin entity và identifier trong JPA metamodel.
- Metadata liên quan lock, hint, transaction hoặc những cấu hình khác.

Factory JPA làm việc với `EntityManager`, cung cấp entity information, chọn base class và tạo các fragment đặc thù JPA. [JpaRepositoryFactory API](https://docs.spring.io/spring-data/jpa/docs/3.5.0/api/org/springframework/data/jpa/repository/support/JpaRepositoryFactory.html).

### Bước 4: tạo target, composition và proxy

Trong cấu hình mặc định phù hợp, base target là một `SimpleJpaRepository` được cấp entity information cùng `EntityManager`. Hạ tầng kết hợp target đó với các fragment và bộ xử lý query, rồi tạo proxy cho interface repository.

Kết quả là một bean có thể được service sử dụng như interface. Không nhất thiết có một file `PurchaseOrderRepositoryImpl.java` được sinh ra trong dự án cho toàn bộ các method.

## 4. SimpleJpaRepository làm những việc gì?

`SimpleJpaRepository<T, ID>` là implementation cơ sở dùng lại cho nhiều domain type. Nó biết entity đang quản lý qua metadata được truyền vào, thay vì có mã riêng cố định cho `PurchaseOrder`.

Những nhóm hành vi tiêu biểu:

- Lưu, tìm, xóa và đếm theo repository contract.
- Phân trang, sắp xếp cho các thao tác được hỗ trợ.
- Flush và các biến thể thao tác JPA.
- Làm việc với các khả năng như Specification hoặc Example khi interface repository công khai chúng theo cấu hình.
- Áp dụng metadata thích hợp vào thao tác JPA.

API của lớp thể hiện implementation JPA dùng chung và các constructor nhận domain class hoặc `JpaEntityInformation` cùng `EntityManager`. [SimpleJpaRepository API](https://docs.spring.io/spring-data/jpa/docs/3.5.0/api/org/springframework/data/jpa/repository/support/SimpleJpaRepository.html).

Có một khả năng trong implementation không có nghĩa mọi repository interface tự công khai toàn bộ API đó. Ví dụ, muốn service dùng các method của `JpaSpecificationExecutor`, interface cần khai báo phần hợp đồng tương ứng.

Lớp này cũng không phải persistence provider. Hibernate hoặc provider khác vẫn chịu trách nhiệm những phần như persistence context, SQL phù hợp dialect, dirty checking và thực thi ORM theo cấu hình. `SimpleJpaRepository` sử dụng JPA, không thay thế JPA.

## 5. Theo dấu lời gọi save

Giả sử service gọi:

```java
PurchaseOrder saved = repository.save(new PurchaseOrder("PENDING"));
```

Luồng khái quát của base implementation:

```text
repository proxy
       |
       v
metadata và transaction theo cấu hình
       |
       v
SimpleJpaRepository.save
       |
       v
EntityInformation xác định entity có mới hay không
       |
       +--> mới: EntityManager.persist
       |
       +--> không được coi là mới: EntityManager.merge
```

Mã giả sau chỉ minh họa quyết định chính, không sao chép đầy đủ implementation:

```text
nếu entityInformation xác định entity là mới:
    persist entity
    trả entity
ngược lại:
    trả kết quả merge entity
```

Spring Data JPA mặc định kiểm tra version không primitive khi có, sau đó mới tới ID theo chiến lược thích hợp. Entity triển khai `Persistable` có thể cung cấp quyết định `isNew()` riêng. Vì vậy, không thu gọn mọi tình huống thành “ID khác null chắc chắn là bản ghi đã tồn tại”. [Spring Data JPA: Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html).

### save không đồng nghĩa SQL đã commit

`persist` và `merge` tác động tới trạng thái persistence context theo JPA. SQL có thể được phát tại những thời điểm phụ thuộc chiến lược ID, flush, query và provider. Commit transaction là một mốc khác.

Vì vậy:

- Không xem `save` là câu lệnh UPSERT độc lập với provider và database.
- Không mặc định mỗi lần gọi `save` luôn phát đúng một UPDATE ngay lập tức.
- Không xem `saveAndFlush` là commit transaction.
- Dùng kết quả trả về của `save`, đặc biệt khi đường merge có thể trả một instance managed khác đối tượng đầu vào.

Nếu entity đã managed trong một transaction, thay đổi trạng thái có thể được dirty checking phát hiện mà không cần gọi save để “báo” mọi thay đổi cho JPA. Tuy nhiên, thiết kế API và repository abstraction của dự án cần nhất quán, không rải những giả định khác nhau ở mỗi service.

## 6. Theo dấu findById và một query method

### findById kế thừa

`findById(id)` là thao tác cơ sở được implementation JPA cung cấp. Luồng này sử dụng khả năng tìm entity theo identifier của `EntityManager`, cùng metadata thích hợp.

Nó không phải một derived query chỉ vì tên bắt đầu bằng `findBy`. Trong các interface repository, có những method dành sẵn với ý nghĩa contract riêng.

Cũng không khẳng định mỗi lần gọi `findById` nhất thiết phát SELECT mới. Persistence context, cache và provider có thể ảnh hưởng việc truy cập database thực tế.

### findByStatus do interface khai báo

`SimpleJpaRepository` không cần có method Java tên `findByStatus`. Hạ tầng query lookup phân tích method và tạo một biểu diễn truy vấn tương ứng với domain model. Khi proxy nhận lời gọi, bộ xử lý query method thực thi truy vấn đã được phân giải.

```text
findByStatus("PENDING")
       |
       v
Query method metadata
       |
       v
Truy vấn dựa trên thuộc tính status của PurchaseOrder
       |
       v
JPA query / provider / database
```

Tên thuộc tính ở derived query là thuộc tính của entity model, không phải tùy ý tên cột SQL. Nếu viết sai property, lỗi có thể xuất hiện khi repository được khởi tạo hoặc khi nó thật sự được kiểm tra theo bootstrap mode.

### Method có @Query

Với `findOrderedByStatus`, framework xử lý query khai báo thay vì cố yêu cầu base class có một method cùng tên. JPQL tham chiếu entity và thuộc tính của entity; việc chuyển tới SQL cuối cùng còn qua provider.

Một proxy repository có thể cung cấp cả CRUD cơ sở và query method, nhưng không có nghĩa mọi đường đều đi qua một thân hàm trong `SimpleJpaRepository` trước khi xuống database.

## 7. Default method của interface có vai trò riêng

Trong ví dụ:

```java
default boolean hasPendingOrders() {
    return existsByStatus("PENDING");
}
```

Thân `hasPendingOrders` đã được lập trình viên viết trong interface. Framework cần hỗ trợ gọi default method trên proxy; nó không suy JPQL từ tên `hasPendingOrders` nếu method đang được xử lý theo thân default đó.

Lời gọi bên trong tiếp tục dùng hợp đồng repository để kiểm tra `existsByStatus`. Đây là cách phối hợp đơn giản, nhưng không phải vị trí mặc định cho một use case dài gồm nhiều repository, dịch vụ ngoài và ranh giới giao dịch phức tạp.

Đừng suy rằng default method tự có transaction chỉ vì cùng nằm trong interface kế thừa `JpaRepository`. Cấu hình giao dịch của các method khai báo cần được xác định rõ theo hợp đồng thực tế.

## 8. Custom fragment được ghép vào repository ra sao?

Fragment interface:

```java
public interface OrderStatistics {
    long countPendingOrders();
}
```

Implementation theo quy ước fragment:

```java
import jakarta.persistence.EntityManager;
import org.springframework.transaction.annotation.Transactional;

public class OrderStatisticsImpl implements OrderStatistics {

    private final EntityManager entityManager;

    public OrderStatisticsImpl(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Override
    @Transactional(readOnly = true)
    public long countPendingOrders() {
        return entityManager.createQuery("""
                select count(o)
                from PurchaseOrder o
                where o.status = :status
                """, Long.class)
                .setParameter("status", "PENDING")
                .getSingleResult();
    }
}
```

Repository mở rộng fragment:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long>, OrderStatistics {

    List<PurchaseOrder> findByStatus(String status);
}
```

Ví dụ giả định interface và implementation được đặt trong phạm vi discovery phù hợp; những import của kiểu repository và `List` dùng như phần trước. Truy vấn count đơn giản có thể biểu diễn bằng derived method, nhưng ở đây nó giúp nhìn rõ nhánh custom implementation.

Khi gọi `countPendingOrders()`, proxy có thể chuyển tới fragment đã ghép. Nó không cần suy `countPendingOrders` thành một property path của entity.

Spring Data sử dụng repository composition, với custom fragment có thể ưu tiên hơn base implementation và aspect tương ứng. Khi có chữ ký chồng nhau, thứ tự composition và cấu hình có ý nghĩa. [Spring Data JPA: Custom Implementations](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/custom-implementations.html).

Một lỗi discovery fragment có thể khiến method bị nhận diện như query method, rồi xuất hiện lỗi property khó hiểu. Vì vậy, trước khi đổi tên entity property, hãy kiểm tra fragment interface, tên implementation, package và convention đang dùng.

## 9. Transaction là hành vi hạ tầng, không phải do tên method

Các thao tác CRUD kế thừa lấy cấu hình transaction từ implementation cơ sở theo quy tắc Spring Data. Thao tác đọc thường có read-only; thao tác ghi dùng cấu hình transaction ghi thích hợp. Method query được tự khai báo và default method không mặc định có cùng cấu hình transaction chỉ vì nằm trong repository interface. [Spring Data JPA: Transactionality](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/transactions.html).

Một service thường là nơi đặt ranh giới use case:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final PurchaseOrderRepository repository;

    public OrderService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void approve(Long id) {
        PurchaseOrder order = repository.findById(id)
                .orElseThrow(() ->
                        new IllegalArgumentException("Order not found"));

        order.changeStatus("APPROVED");
    }
}
```

Trong ví dụ, lời gọi service cần đi qua cơ chế transaction của Spring để annotation có hiệu lực. Entity được lấy trong cùng unit of work và được cập nhật theo cơ chế managed entity; không có yêu cầu mỗi setter đều gọi repository.

Khi repository tham gia transaction ngoài, cấu hình và propagation thực tế quyết định transaction đang dùng. Không suy `findById` tạo một transaction read-only độc lập bên trong mọi service transaction.

`readOnly=true` cũng không phải cơ chế phân quyền cấm mọi thao tác ghi ở Java. Nó là thuộc tính giao dịch với các tác động và tối ưu phụ thuộc tầng bên dưới. Quy tắc nghiệp vụ vẫn cần thiết kế riêng.

## 10. Repository singleton không có nghĩa một persistence context dùng chung

Repository thường là bean singleton. Điều đó không có nghĩa mọi request đồng thời chia sẻ một session JPA mutable duy nhất.

Trong tích hợp Spring thông thường, `EntityManager` được cung cấp qua hạ tầng có thể phân giải tới entity manager gắn với transaction hoặc context hiện tại. Điều này khác với tự tạo một raw `EntityManager` rồi giữ nó làm trạng thái dùng chung cho nhiều thread.

Do đó:

- Có thể inject repository vào service singleton theo thiết kế của Spring.
- Không giữ entity đang managed trong field dùng chung giữa các request.
- Không dùng repository proxy như bằng chứng raw `EntityManager` là thread-safe.
- Với fragment tùy chỉnh, nhận đúng `EntityManager` do hạ tầng quản lý, đặc biệt khi có nhiều persistence unit.

Proxy repository giải quyết routing và tích hợp, không tự làm mọi trạng thái mutable bên trong custom implementation trở nên an toàn khi dùng đồng thời.

## 11. Tùy biến base class khác với thêm fragment

Nếu chỉ một nhóm chức năng cần mã riêng, fragment thường diễn đạt phạm vi rõ ràng. Nếu muốn thay một hành vi cơ sở dùng chung cho nhiều repository, có thể cấu hình một base class kế thừa `SimpleJpaRepository`.

Khung constructor minh họa:

```java
import jakarta.persistence.EntityManager;
import org.springframework.data.jpa.repository.support.JpaEntityInformation;
import org.springframework.data.jpa.repository.support.SimpleJpaRepository;

public class ApplicationJpaRepository<T, ID>
        extends SimpleJpaRepository<T, ID> {

    public ApplicationJpaRepository(
            JpaEntityInformation<T, ?> entityInformation,
            EntityManager entityManager) {
        super(entityInformation, entityManager);
    }
}
```

Khai báo lựa chọn base class:

```java
@EnableJpaRepositories(
        basePackages = "com.example.orders.persistence",
        repositoryBaseClass = ApplicationJpaRepository.class)
class RepositoryConfiguration {
}
```

Khung trên chỉ cho thấy điểm mở rộng; nó chưa thay đổi hành vi CRUD. Khi override method thật, phải giữ contract, annotation transaction và ngữ nghĩa JPA cần thiết.

Chỉ đặt một lớp `ApplicationJpaRepository` trong package không khiến mọi proxy tự dùng nó. Factory phải được cấu hình chọn base class. Constructor cũng cần phù hợp cách factory tạo target. [Spring Data JPA: Customize Base Repository](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/custom-implementations.html#repositories.customize-base-repository).

Không override `save` trên toàn hệ thống chỉ để thực hiện một rule chỉ thuộc một use case. Việc thay base class có phạm vi ảnh hưởng rộng, gồm cả những repository hiện chưa dùng tới tính năng mới.

## 12. Những điều proxy không tự giải quyết

Repository proxy không tự:

- Bảo đảm câu truy vấn dùng index tốt.
- Ngăn N+1 khi duyệt quan hệ lazy.
- Chọn projection tối ưu cho mọi màn hình.
- Làm `findAll()` an toàn với mọi kích thước dữ liệu.
- Tạo ranh giới transaction đúng cho chuỗi nhiều thao tác nghiệp vụ.
- Thay thế khóa hoặc kiểm soát concurrency khi cần.
- Bảo đảm bulk update đồng bộ mọi entity đã nằm trong persistence context.
- Giải quyết toàn bộ mapping và constraint của database.

Vì vậy, hiểu cơ chế proxy là nền tảng để biết điểm đặt hành vi, không phải lý do bỏ qua SQL, fetch strategy, lock hoặc kiểm thử persistence.

Ví dụ, `findByStatus` chạy được chỉ chứng minh framework hiểu method và domain model ở mức cần thiết. Khi dữ liệu lớn, vẫn cần đánh giá phân trang, thứ tự ổn định, projection, index và số lượng query thực tế.

## 13. Quan sát proxy khi cần chẩn đoán

Có thể kiểm tra qua tiện ích AOP trong môi trường phát triển:

```java
import org.springframework.aop.support.AopUtils;

System.out.println(AopUtils.isAopProxy(repository));
System.out.println(AopUtils.getTargetClass(repository).getName());
```

Thông tin này giúp định hướng, nhưng không nên biến tên lớp runtime thành contract nghiệp vụ. Một lớp proxy ngoài có thể bọc proxy repository, và custom base class có thể làm target khác mặc định.

Không lấy target rồi gọi trực tiếp nó để “tăng tốc” hoặc bỏ qua proxy. Cách đó có thể bỏ qua transaction, metadata và các advice mà ứng dụng đang cần.

Nếu tự `new SimpleJpaRepository(...)`, bạn có thể tạo một đối tượng triển khai cơ sở với `EntityManager`, nhưng annotation của lớp không tự làm một đối tượng Java ngoài hạ tầng Spring có đầy đủ proxy transaction. Những derived query và fragment của interface nghiệp vụ cũng không tự xuất hiện chỉ vì đối tượng base đã tồn tại.

## 14. Chẩn đoán lỗi theo giai đoạn

| Biểu hiện | Lớp cần kiểm tra trước |
|---|---|
| Không tìm được bean repository | Phạm vi scan, repository interface, điều kiện auto-configuration và persistence unit. |
| Entity không được quản lý | Entity scanning, annotation JPA, đúng EntityManagerFactory. |
| Lỗi property khi khai báo query method | Tên thuộc tính entity, chữ ký method, query lookup hoặc fragment chưa được tìm thấy. |
| Method custom không chạy implementation | Fragment composition, convention, package và chữ ký chồng nhau. |
| Save đi merge ngoài mong đợi | Entity information, version/ID, Persistable và trạng thái đối tượng. |
| Có thay đổi nhưng chưa thấy SQL | Persistence context, flush, transaction và chiến lược ID. |
| Có SQL nhưng dữ liệu không tồn tại sau đó | Commit/rollback, transaction ngoài và lỗi xảy ra lúc kết thúc. |
| Annotation transaction không tác dụng | Đường gọi qua proxy, bean có được quản lý và transaction manager được chọn không. |
| Cast sang SimpleJpaRepository lỗi | Đối tượng được inject là repository proxy, không phải API concrete class. |
| Lỗi xuất hiện muộn sau lúc khởi động | Bootstrap mode hoặc lazy initialization đã dời thời điểm tạo/kiểm tra repository. |

Spring Data JPA có các bootstrap mode như DEFAULT, LAZY và DEFERRED. Chúng ảnh hưởng thời điểm khởi tạo và xác minh repository, không biến một method sai thành đúng. [Spring Data JPA: Bootstrap Mode](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/create-instances.html#jpa.bootstrap-mode).

Khi phân tích stack trace, tìm nguyên nhân sâu nhất và loại method đang được gọi. Một lỗi phát ra từ query parser, một lỗi constraint database và một lỗi cast proxy là ba nhóm cần cách sửa khác nhau.

## 15. Tự kiểm tra cách hiểu

**Vì sao không viết PurchaseOrderRepositoryImpl mà vẫn inject được interface?**

Hạ tầng repository tạo bean proxy và ghép những nguồn implementation phù hợp. CRUD cơ sở, query method và custom fragment không cần cùng nằm trong một lớp do bạn viết.

**SimpleJpaRepository có method findByStatus cho mọi entity không?**

Không. Query method được xử lý qua metadata và cơ chế query lookup; lớp cơ sở cung cấp các thao tác JPA dùng chung.

**Proxy repository có phải Hibernate proxy của một entity không?**

Không. Repository proxy là điểm gọi chức năng truy cập dữ liệu. Proxy hoặc reference của entity liên quan việc biểu diễn và tải một đối tượng domain theo provider.

**Save có luôn phát INSERT hoặc UPDATE và commit ngay không?**

Không. Nó sử dụng persist hoặc merge theo trạng thái mới được xác định, rồi chịu cơ chế flush và transaction. Thời điểm SQL và commit không đồng nhất với lời gọi save.

**Có thể thêm fragment ghi đè một method cơ sở không?**

Có khả năng theo repository composition, nhưng phải xác định chữ ký, thứ tự, transaction và contract. Không giả định method cơ sở luôn thắng mọi customization.

**Tự tạo SimpleJpaRepository bằng new có giống bean được inject không?**

Không đầy đủ. Nó chưa tự có toàn bộ factory, query method, fragment và advice của repository bean trong ứng dụng.

**Vì sao nên đặt unit of work ở service khi gọi nhiều repository?**

Để chuỗi thao tác có ranh giới transaction phù hợp nghiệp vụ thay vì mỗi lời gọi riêng có một vòng đời không thể hiện toàn bộ tính nhất quán cần thiết.

Một repository Spring Data JPA là hợp đồng được hạ tầng thực thi qua proxy và composition. `SimpleJpaRepository` giữ vai trò implementation cơ sở; query infrastructure và fragment hoàn thiện các phần còn lại. Hiểu cách chúng phối hợp giúp bạn đặt customization, transaction và việc chẩn đoán lỗi ở đúng tầng.