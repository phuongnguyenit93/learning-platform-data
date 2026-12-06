# Projection động với tham số Class<T>

Một truy vấn khách hàng có thể phục vụ nhiều nhu cầu đọc: danh sách chọn chỉ cần họ tên, màn hình tóm tắt cần thêm ID, còn một use case nghiệp vụ cần entity đầy đủ. Nếu điều kiện lọc giống nhau, Spring Data JPA cho phép chọn kiểu kết quả ở thời điểm gọi thông qua một tham số `Class<T>`.

Cơ chế này được gọi là dynamic projection. Nó tái sử dụng khai báo truy vấn cùng hợp đồng điều kiện, nhưng không biến repository thành công cụ ánh xạ mọi class tùy ý. Kiểu được chọn vẫn phải phù hợp với entity model, query và cơ chế projection mà Spring Data JPA hỗ trợ.

Bài này sử dụng Spring Data JPA 3.5 làm mốc. Các ví dụ tập trung vào derived query để thấy cơ chế rõ nhất, sau đó phân biệt những giới hạn khi có `@Query`, native SQL hoặc graph quan hệ.

## 1. Cú pháp cốt lõi

Một method cơ bản:

```java
<T> List<T> findByLastName(String lastName, Class<T> projectionType);
```

Các thành phần:

| Thành phần | Vai trò |
|---|---|
| `<T>` trước kiểu trả về | Khai báo type parameter cho method. |
| `List<T>` | Danh sách phần tử theo kiểu được caller chọn. |
| `lastName` | Tham số tham gia điều kiện lọc. |
| `Class<T>` | Token kiểu để framework xác định projection cần tạo. |

Caller cung cấp cả ý định ở runtime và thông tin kiểu cho compiler:

```java
List<CustomerNameView> names = repository.findByLastName(
        "Nguyễn", CustomerNameView.class);

List<CustomerSummary> summaries = repository.findByLastName(
        "Nguyễn", CustomerSummary.class);
```

Spring Data mô tả `Class<T>` như tham số chọn kiểu khi gọi query method; có thể chọn aggregate gốc hoặc projection được hỗ trợ. [Spring Data JPA 3.5: Dynamic Projections](https://docs.spring.io/spring-data/data-jpa/reference/3.5/repositories/projections.html#projections.dynamic).

“Động” ở đây là chọn kiểu kết quả khi gọi, không phải tự động thêm/bỏ những điều kiện lọc khác nhau từ một request bất kỳ.

## 2. Mô hình entity cho ví dụ

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "first_name", nullable = false)
    private String firstName;

    @Column(name = "last_name", nullable = false)
    private String lastName;

    @Column(name = "email_address")
    private String email;

    protected Customer() {
    }

    public Customer(
            Long tenantId,
            String firstName,
            String lastName,
            String email) {
        this.tenantId = tenantId;
        this.firstName = firstName;
        this.lastName = lastName;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public String getFirstName() {
        return firstName;
    }

    public String getLastName() {
        return lastName;
    }

    public String getEmail() {
        return email;
    }
}
```

Entity rút gọn validation để tập trung vào projection. Tên projection sử dụng property Java như `firstName`, không dùng tên cột vật lý `first_name`.

Trong ví dụ, các view nằm ngoài hệ phân cấp kiểu của entity. Không yêu cầu `Customer` implement `CustomerNameView`; nếu trả một supertype hoặc interface vốn là kiểu của entity, có thể đang trả entity đầy đủ thay vì một projection tối ưu như mong muốn.

## 3. Hai kiểu projection có thể lựa chọn

### Interface projection

```java
public interface CustomerNameView {

    String getFirstName();

    String getLastName();

    default String getFullName() {
        return getFirstName() + " " + getLastName();
    }
}
```

Các accessor khớp với property của `Customer`. Default method chỉ kết hợp những giá trị đã có, giúp caller dùng một tên hiển thị mà không cần yêu cầu truy cập thêm graph.

Interface projection được framework cung cấp implementation dạng proxy. Caller sử dụng interface, không phụ thuộc tên lớp proxy sinh ở runtime.

### Record DTO

```java
public record CustomerSummary(
        Long id,
        String firstName,
        String lastName) {
}
```

Record cung cấp constructor theo các component và các accessor như `id()`, `firstName()`. Nó không cần `@Entity` hoặc ID mapping để làm DTO projection.

Interface và DTO class/record sử dụng cơ chế tạo kết quả khác nhau. Spring Data JPA có thể dùng tuple để dựng interface projection, còn projection kiểu class gắn với cơ chế constructor của JPA trong những đường query tương ứng. [Spring Data JPA: Using Projections with JPA](https://docs.spring.io/spring-data/data-jpa/reference/3.5/repositories/projections.html#projections.jpa).

## 4. Một repository, cùng điều kiện, nhiều kiểu trả về

```java
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository extends JpaRepository<Customer, Long> {

    <T> List<T> findByTenantIdAndLastNameOrderByIdAsc(
            Long tenantId,
            String lastName,
            Class<T> projectionType);
}
```

Các cách gọi:

```java
List<CustomerNameView> names =
        repository.findByTenantIdAndLastNameOrderByIdAsc(
                10L, "Nguyễn", CustomerNameView.class);

List<CustomerSummary> summaries =
        repository.findByTenantIdAndLastNameOrderByIdAsc(
                10L, "Nguyễn", CustomerSummary.class);

List<Customer> entities =
        repository.findByTenantIdAndLastNameOrderByIdAsc(
                10L, "Nguyễn", Customer.class);
```

Cả ba giữ điều kiện tenant và họ cùng thứ tự theo ID. Điều thay đổi là kiểu representation yêu cầu và cách framework xây kết quả theo projection.

Không cần khai báo ba method có tên gần giống nhau chỉ để đổi kiểu trả về. Java cũng không cho overload chỉ dựa trên return type với cùng danh sách tham số.

Tuy nhiên, mỗi lần gọi vẫn là một lần thực thi query theo cơ chế tương ứng. Dynamic projection không có nghĩa gọi một lần rồi framework tự giữ tất cả phiên bản DTO để những lần gọi sau không truy vấn.

## 5. Kiểu T đem lại an toàn tới mức nào?

Khi truyền `CustomerSummary.class`, compiler suy luận kiểu phần tử là `CustomerSummary`:

```java
List<CustomerSummary> rows =
        repository.findByTenantIdAndLastNameOrderByIdAsc(
                tenantId, lastName, CustomerSummary.class);
```

Nhưng compiler không tự kiểm tra mọi quy tắc mapping của Spring Data. Một DTO có tên property sai, constructor không phù hợp hoặc kiểu không chuyển đổi được vẫn có thể gây lỗi lúc framework phân tích hoặc thực thi query.

Phân biệt hai lớp:

```text
Java generic type safety
    -> liên hệ Class<T> với T ở chữ ký gọi

Projection mapping contract
    -> tên property, constructor, query và kiểu dữ liệu có tương thích không
```

Không dùng raw `Class`, raw `List` hoặc ép kiểu unchecked để che lỗi suy luận generic. Những cách đó có thể làm một lỗi ánh xạ chỉ xuất hiện muộn khi caller lấy phần tử hoặc đọc field.

`Object.class`, một DTO ngẫu nhiên hoặc một collection class không tự trở thành projection hợp lệ. Với `Page<T>`, selector vẫn là kiểu phần tử như `CustomerSummary.class`, không phải `Page.class`.

## 6. Class<T> nào là selector, Class nào là query argument?

Spring Data kiểm tra các tham số kiểu `Class` để nhận diện dynamic projection. Khi kiểu generic của tham số phù hợp với kiểu kết quả projection, tham số đó được dùng cho lựa chọn projection và không còn là một query argument thông thường hoặc biến SpEL như bạn có thể đang kỳ vọng.

Ví dụ:

```java
<T> List<T> findByLastName(String lastName, Class<T> projectionType);
```

`projectionType` không phải một điều kiện tương đương:

```text
where một thuộc tính class = projectionType
```

Tài liệu chỉ rõ nếu thực sự cần một tham số `Class` làm query argument, phải khai báo kiểu generic khác phù hợp, ví dụ `Class<?>`, thay vì để framework nhận nó là projection selector. [Spring Data JPA: Dynamic Projection Parameters](https://docs.spring.io/spring-data/data-jpa/reference/3.5/repositories/projections.html#projections.dynamic).

Điều này không có nghĩa chỉ thay thành `Class<?>` là một query bất kỳ sẽ biết so sánh class. Query vẫn phải có một biểu thức hợp lệ và kiểu tham số đúng với mục đích đó.

Nếu một method cần cả selector và một giá trị class để lọc, đặt tên rõ ràng và kiểm tra cơ chế bind từng tham số. Tránh hai tham số generic quá giống nhau khiến người đọc không biết cái nào tham gia truy vấn.

## 7. Yêu cầu với DTO class và constructor

Đối với derived projection kiểu class, framework cần biết những property nào để đưa vào constructor. Một constructor phù hợp, tên tham số có thể nhận diện và kiểu dữ liệu tương thích là những điều cần xác nhận.

Record đơn giản thường giảm mơ hồ vì các component biểu đạt rõ hợp đồng:

```java
public record CustomerSummary(Long id, String firstName, String lastName) {
}
```

Với class có nhiều constructor, có thể cần chỉ rõ constructor bằng `@PersistenceCreator`:

```java
import org.springframework.data.annotation.PersistenceCreator;

public class CustomerSummaryDto {

    private final Long id;
    private final String firstName;
    private final String lastName;

    public CustomerSummaryDto(Long id) {
        this(id, null, null);
    }

    @PersistenceCreator
    public CustomerSummaryDto(Long id, String firstName, String lastName) {
        this.id = id;
        this.firstName = firstName;
        this.lastName = lastName;
    }

    public Long getId() {
        return id;
    }

    public String getFirstName() {
        return firstName;
    }

    public String getLastName() {
        return lastName;
    }
}
```

Đây là một lựa chọn thay thế record trong ví dụ, không yêu cầu phải cung cấp nhiều constructor. Nếu không có nhu cầu thật, một constructor rõ ràng thường đơn giản hơn.

Không đặt tên tham số constructor như `x`, `y`, `z` rồi kỳ vọng framework tự đoán ý nghĩa `id`, `firstName`, `lastName` trong mọi đường projection. Với class thường, cấu hình biên dịch giữ metadata tên tham số cũng cần được kiểm tra theo cơ chế dự án đang dùng.

DTO có getter không tự đủ nếu framework đang tạo nó bằng constructor và constructor không khớp kết quả.

## 8. Interface closed, open và nested có giới hạn khác nhau

### Closed projection

Khi accessor khớp các property cần đọc, framework có thông tin để tối ưu lựa chọn dữ liệu theo khả năng query. `CustomerNameView` là một ví dụ đơn giản.

### Open projection

Một interface dùng SpEL có thể truy cập các thuộc tính khác của target, chẳng hạn tính toán một giá trị từ aggregate. Vì framework không luôn biết trước toàn bộ dữ liệu expression có thể dùng, không được mặc định nó chỉ chọn đúng hai cột như closed projection.

Nếu chỉ cần ghép hai accessor đã có, default method như ví dụ họ tên có thể diễn đạt rõ hơn một expression phức tạp.

### Nested projection

Interface có thể biểu diễn view lồng của một association, nhưng điều đó không bảo đảm provider chỉ chọn một cột nhỏ ở mỗi mức. Tài liệu JPA nêu việc truy cập nested property có join có thể làm phần association tương ứng được materialize đầy đủ hơn dự đoán. [Spring Data JPA: Projection Limits](https://docs.spring.io/spring-data/data-jpa/reference/3.5/repositories/projections.html).

Đừng coi một selector `SomeNestedView.class` là lời hứa không có join, không có N+1 và không cần persistence context. Quan sát SQL và ranh giới truy cập thực tế nếu view đi qua quan hệ.

Class DTO cũng không tự hỗ trợ mọi cách dựng nested object giống interface projection. Một report có graph DTO riêng thường cần query/mapping được thiết kế tường minh.

## 9. Projection động kết hợp phân trang

Có thể khai báo kiểu phần tử động trong một Page:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

<T> Page<T> findByTenantIdAndLastName(
        Long tenantId,
        String lastName,
        Pageable pageable,
        Class<T> projectionType);
```

Gọi:

```java
Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.asc("lastName"), Sort.Order.asc("id")));

Page<CustomerSummary> page = repository.findByTenantIdAndLastName(
        tenantId, "Nguyễn", pageable, CustomerSummary.class);
```

Cần các import `PageRequest`, `Sort` phù hợp. Chọn sort với tie-breaker ổn định giúp phân trang có thứ tự rõ khi nhiều khách hàng cùng họ.

Dynamic projection không bỏ chi phí đếm tổng của Page theo cơ chế truy vấn. Nếu cần tối ưu không đếm, chọn kiểu kết quả hoặc cách đọc phù hợp thay vì chỉ đổi selector.

Khi query join, distinct hoặc có count query riêng, cần kiểm tra số phần tử cùng total. Kiểu DTO đúng không chứng minh metadata phân trang đã đúng.

Không chọn sort theo tên field DTO một cách tùy tiện nếu field đó không phải property path hoặc alias được query hỗ trợ. Nếu UI gửi lựa chọn sort, map nó tới một tập giá trị được ứng dụng cho phép.

## 10. Khi dùng @Query, selector không viết lại mọi query tùy ý

Một query string có thể tương tác với projection theo những quy tắc riêng. Với JPQL, class-based projection dựa vào constructor expression hoặc khả năng query rewriting mà Spring Data hỗ trợ cho dạng query đó.

Nếu query đã cố định:

```jpql
select new com.example.customer.CustomerSummary(c.id, c.firstName, c.lastName)
from Customer c
```

thì kiểu DTO đã được viết trực tiếp trong biểu thức. Không nên đưa `Class<T>` rồi mặc định mọi class khác được chọn sẽ tự làm tên constructor bên trong đổi tương ứng.

Spring Data có thể hỗ trợ rewriting cho một số select entity hoặc select item phù hợp, nhưng không áp dụng như một bộ chuyển đổi truy vấn tổng quát. Query đã có constructor expression là một trường hợp cần được xem theo chính quy tắc của nó. [Spring Data JPA: DTO Query Rewriting](https://docs.spring.io/spring-data/data-jpa/reference/3.5/repositories/projections.html#projections.dto-rewriting).

Khi một use case có hai hình dạng select khác nhau về aggregate, join hoặc alias, hai method query tường minh có thể dễ hiểu hơn một generic method cố phục vụ cả hai.

Dynamic projection phù hợp nhất khi các lựa chọn chỉ khác view của một tập dữ liệu có cùng ý nghĩa, không phải khi mỗi selector ngầm kích hoạt một báo cáo nghiệp vụ khác.

## 11. Native SQL cần hợp đồng cột và mapping rõ

Native query sử dụng tên bảng/cột database, không phải một mô hình property Java được derived parser tự chuyển toàn bộ. Interface projection cần alias và kiểu dữ liệu phù hợp; DTO class cần sự tương thích của kết quả với constructor hoặc một result mapping được hỗ trợ.

Với native DTO, thứ tự cột, kiểu số, alias, null và cách mapping của phiên bản/provider đều cần được xác nhận. Những trường hợp không khớp trực tiếp có thể cần `@SqlResultSetMapping` hoặc một cơ chế mapping tường minh theo công nghệ đang dùng.

Không tuyên bố native query luôn không hỗ trợ DTO ở mọi phiên bản, cũng không tuyên bố `Class<T>` làm mọi native query hỗ trợ mọi DTO. Tài liệu của đúng dòng Spring Data JPA và provider là căn cứ, cùng integration test thực thi query.

Nếu một native query trả năm cột cố định, việc caller chọn một DTO có hai field không tự chứng minh database chỉ gửi hai cột. Hình dạng SQL vẫn phải được xem trực tiếp.

## 12. Entity, scalar DTO và projection không cùng lifecycle

Khi chọn `Customer.class`, kết quả là entity thuộc mô hình persistence. Trong một transaction/persistence context phù hợp, nó có thể được managed, có dirty checking và association theo mapping.

Khi chọn record chỉ chứa các scalar như `CustomerSummary`, bản DTO không phải một entity managed. Đổi một giá trị trong một DTO mutable cũng không tự tạo UPDATE qua dirty checking như sửa entity managed.

Interface projection là view được tạo theo cơ chế projection, không phải API ghi entity. Không dùng việc nó có getter giống entity để suy rằng mọi thao tác sau đó có cùng lifecycle với entity.

Nếu một DTO hoặc view lại chứa reference tới entity, chính reference đó có thể mang ngữ nghĩa persistence riêng. Muốn một read model không phụ thuộc graph managed, hãy thiết kế các field scalar hoặc cấu trúc DTO tường minh theo nhu cầu.

Không gọi `repository.save(dto)` với kỳ vọng Spring Data tự tìm entity và cập nhật những field đã chọn. Projection đọc và command cập nhật là hai hợp đồng khác nhau.

## 13. Chọn kiểu ở service boundary có chủ đích

Một service có thể cung cấp các method cụ thể:

```java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Transactional(readOnly = true)
public class CustomerReadService {

    private final CustomerRepository repository;

    public CustomerReadService(CustomerRepository repository) {
        this.repository = repository;
    }

    public List<CustomerNameView> names(Long tenantId, String lastName) {
        return repository.findByTenantIdAndLastNameOrderByIdAsc(
                tenantId, lastName, CustomerNameView.class);
    }

    public List<CustomerSummary> summaries(Long tenantId, String lastName) {
        return repository.findByTenantIdAndLastNameOrderByIdAsc(
                tenantId, lastName, CustomerSummary.class);
    }
}
```

Ví dụ giả định tenantId đã được xác định và kiểm tra quyền ở ranh giới phù hợp. Việc truyền tenantId vẫn cần validation; dynamic projection không tự bổ sung authorization.

Giữ method repository generic nhưng service có kiểu trả về rõ có những lợi ích:

- Biết use case nào được đọc field nào.
- Không đưa lựa chọn entity đầy đủ ra mọi caller.
- Response contract không phụ thuộc một chuỗi tên class do người dùng gửi.
- Dễ thay DTO của một use case mà không đổi API khác.

Nếu API cho chọn chế độ hiển thị, map những chế độ hữu hạn như “compact” hoặc “summary” tới các type đã được ứng dụng cho phép. Không resolve một class name tùy ý từ request rồi chuyển thẳng vào repository.

Projection giới hạn dữ liệu được chọn theo hợp đồng, nhưng không thay thế kiểm tra quyền truy cập hàng hoặc field. Một generic method có thể trả entity nếu caller nội bộ chọn entity; khả năng đó phải được sử dụng có chủ đích.

## 14. Kiểm tra projection bằng query thật

Một integration test cần xác nhận cùng điều kiện vẫn lọc đúng và mỗi kiểu được materialize đúng. Ví dụ với entity, projection và repository đã khai báo:

```java
import java.util.List;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class CustomerDynamicProjectionTest {

    @Autowired
    CustomerRepository repository;

    @PersistenceContext
    EntityManager entityManager;

    @Test
    void selectsRepresentationWithoutChangingTenantFilter() {
        Customer expected = new Customer(
                10L, "An", "Nguyễn", "an@example.test");
        Customer otherTenant = new Customer(
                20L, "Bình", "Nguyễn", "binh@example.test");

        repository.saveAllAndFlush(List.of(expected, otherTenant));
        Long expectedId = expected.getId();
        entityManager.clear();

        List<CustomerNameView> names =
                repository.findByTenantIdAndLastNameOrderByIdAsc(
                        10L, "Nguyễn", CustomerNameView.class);

        assertThat(names).hasSize(1);
        assertThat(names.get(0).getFullName()).isEqualTo("An Nguyễn");

        List<CustomerSummary> summaries =
                repository.findByTenantIdAndLastNameOrderByIdAsc(
                        10L, "Nguyễn", CustomerSummary.class);

        assertThat(summaries).containsExactly(
                new CustomerSummary(expectedId, "An", "Nguyễn"));

        List<Customer> entities =
                repository.findByTenantIdAndLastNameOrderByIdAsc(
                        10L, "Nguyễn", Customer.class);

        assertThat(entities).hasSize(1);
        assertThat(entities.get(0).getId()).isEqualTo(expectedId);
        assertThat(entityManager.contains(entities.get(0))).isTrue();
    }
}
```

Test giả định ứng dụng có cấu hình Spring Boot và database kiểm thử thích hợp. Nó cố ý có một khách hàng tenant khác cùng họ để kiểm tra selector không làm mất filter.

Cần kiểm tra thêm theo hợp đồng thật:

- Field nullable và kiểu wrapper của interface/constructor.
- Kết quả rỗng hoặc nhiều phần tử.
- Sort, paging và tổng số phần tử.
- DTO có nhiều constructor nếu dự án dùng kiểu đó.
- Query string hoặc native mapping khi không dùng derived query.
- Nested projection và số SQL nếu mục tiêu có quan hệ.

Mock repository trả sẵn DTO không kiểm tra được cơ chế dynamic projection. Nó chỉ có thể giúp kiểm tra service chọn đúng class khi đó là mục tiêu unit test riêng.

## 15. Đánh giá lợi ích hiệu năng bằng dữ liệu thực

Dynamic projection có thể giúp tái sử dụng một truy vấn lọc trong khi chọn representation nhỏ hơn. Nó không tự bảo đảm:

- Mọi selector phát SQL giống nhau về số cột hoặc join.
- Mọi interface chỉ tải đúng những field nhìn thấy trong Java.
- Không phát query phụ khi đọc nested data.
- Page không cần count.
- DTO luôn nhanh hơn entity ở mọi truy vấn và kích thước dữ liệu.

Đánh giá theo những yếu tố có thể quan sát:

```text
SQL thực được sinh
+ cột và join được chọn
+ số query
+ số hàng trả về
+ chi phí materialization
+ lượng dữ liệu caller thực sự dùng
```

Một view hai field trên bảng rộng có thể có ích rõ ràng. Nhưng nếu query đã cần một join lớn hoặc aggregate đặc biệt, chọn projection động có thể không giải quyết phần chi phí chính.

Không tối ưu bằng cách chỉ kiểm tra độ ngắn JSON cuối. Entity đầy đủ có thể đã được tải trước khi serializer bỏ field; dữ liệu ít ở response chưa chứng minh query ít ở database.

## 16. Các lỗi thường gặp

| Hiện tượng | Hướng kiểm tra |
|---|---|
| Generic compile không suy ra kiểu mong muốn | T có được liên hệ đúng giữa return type và Class<T>, có raw type hoặc ép kiểu không? |
| DTO không được tạo | Constructor, tên tham số/component, kiểu dữ liệu và query shape. |
| Interface getter không có giá trị mong muốn | Getter có khớp property hoặc alias theo đường query đang dùng không? |
| Selector class không bind được vào query | Tham số đã được nhận diện là dynamic selector, không phải query argument thông thường. |
| Chọn DTO khác nhưng query vẫn tạo DTO cũ | Có constructor expression cố định trong JPQL không? |
| Trả entity đầy đủ dù chọn một interface | Interface có thuộc type hierarchy của entity hoặc query không dùng projection như dự định không? |
| Nested view phát query hoặc tải nhiều dữ liệu | Fetch/join/materialization và context của association. |
| Base method không hoạt động như projection query | Đang override method cơ sở thay vì khai báo query method phù hợp. |
| Native projection lỗi theo môi trường | Alias, kiểu cột, dialect, constructor/result mapping và phiên bản. |
| Test DTO đậu nhưng rò scope dữ liệu | Có kiểm tra filter bắt buộc, tenant khác và quyền thật không? |

Không sửa bằng cách đổi tất cả thành `Object` rồi cast ở caller. Điều đó bỏ mất lợi ích type safety và làm hợp đồng repository khó kiểm tra hơn.

## 17. Khi nên và không nên dùng

Nên cân nhắc dynamic projection khi:

- Cùng tập điều kiện phục vụ vài representation đọc tương thích.
- Các kiểu projection hữu hạn, rõ ràng và được kiểm tra.
- Việc gom method giảm lặp mà không che khác biệt nghiệp vụ.
- Caller nội bộ có thể chọn type một cách an toàn và có chủ đích.

Nên giữ query hoặc method riêng khi:

- Các representation cần join, aggregate hoặc điều kiện khác nhau đáng kể.
- Mỗi use case có quyền và hợp đồng kết quả riêng cần thể hiện rõ.
- Query đã cố định mapping DTO đặc thù.
- Generic method làm người đọc không biết những selector nào thực sự được hỗ trợ.

Không cần biến mọi method repository thành generic. Sự linh hoạt chỉ hữu ích khi cùng một abstraction thật sự có nhiều kiểu kết quả phù hợp.

## 18. Tự kiểm tra cách hiểu

**Class<T> có đổi entity gốc mà repository quản lý không?**

Không. Nó chọn kiểu kết quả theo cơ chế projection; domain type của repository vẫn do khai báo repository xác định.

**Một Class<T> được nhận làm selector có còn là query parameter bình thường không?**

Không theo cơ chế nhận diện tương ứng. Nếu cần class làm dữ liệu query, phải khai báo hợp đồng generic khác phù hợp và một query có thể sử dụng nó.

**Record DTO có cần @Entity không?**

Không. Trong ví dụ nó là read model được tạo từ kết quả query, không phải entity persistence.

**Truyền Customer.class có nghĩa chỉ lấy field của projection nhỏ nhất không?**

Không. Caller đang yêu cầu representation entity. Không suy rằng mọi lựa chọn đều có cùng select list như view hai field.

**Có thể truyền một DTO bất kỳ vì method là generic không?**

Không. Generic bảo đảm một phần quan hệ kiểu ở Java, không chứng minh constructor và mapping của DTO phù hợp.

**Một query đã viết select new DTOA có tự chuyển sang DTOB khi đổi Class<T> không?**

Không nên mặc định như vậy. Constructor expression đã cố định kiểu và query rewriting có phạm vi hỗ trợ riêng.

**Vì sao nên kiểm thử dynamic projection bằng integration test?**

Để xác nhận framework phân tích kiểu, chọn dữ liệu, bind filter và tạo object thật. Một danh sách DTO được mock sẵn không đi qua những lớp đó.

Projection động giúp chọn một read model phù hợp tại thời điểm gọi mà vẫn tái sử dụng điều kiện truy vấn. Giá trị của nó nằm ở hợp đồng kiểu rõ ràng và các lựa chọn tương thích, cùng việc kiểm tra query thật để biết framework đã lấy và materialize những dữ liệu nào.