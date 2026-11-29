# QuerydslKeyValueRepository: điều kiện tích hợp và khả năng hỗ trợ theo phiên bản

## Bối cảnh

Spring Data KeyValue có thể tích hợp Querydsl để xây dựng điều kiện truy vấn bằng API Java có kiểu tĩnh. Thay vì nối chuỗi điều kiện hoặc viết nhiều query method cho mọi tổ hợp bộ lọc, ứng dụng tạo một `Predicate` từ các thuộc tính của entity rồi truyền predicate đó vào repository.

Tên `QuerydslKeyValueRepository` vẫn xuất hiện trong tài liệu và API, nhưng lớp này đã deprecated từ Spring Data KeyValue 2.6. Lựa chọn thay thế là `QuerydslKeyValuePredicateExecutor`, một repository fragment triển khai `QuerydslPredicateExecutor` bằng `CollQuery`. Vì vậy, khi tích hợp cần phân biệt tên lớp lịch sử với extension được khuyến nghị ở các phiên bản hiện hành.

Module `SPRING_DATA_KEY_VALUE` tập trung vào entity, keyspace, `KeyValueTemplate`, repository và adapter lưu trữ dạng khóa–giá trị. Bài này trình bày điều kiện cần để bật Querydsl, cách repository factory gắn executor, cách tạo Q-type và Predicate, giới hạn thực thi trong bộ nhớ, cùng những thay đổi cần lưu ý giữa các phiên bản.

## 1. Querydsl cung cấp điều gì?

Querydsl là thư viện cho phép mô tả điều kiện truy vấn bằng API Java có kiểu tĩnh. Annotation processor tạo các lớp Q-type từ mô hình domain. Ví dụ, entity `Customer` có thể tạo ra `QCustomer`, trong đó các thuộc tính như `email`, `age` và `active` được biểu diễn bằng những kiểu path tương ứng.

Predicate được tạo từ các path đó:

```java
QCustomer customer = QCustomer.customer;

Predicate predicate = customer.active.isTrue()
        .and(customer.age.goe(18));
```

Biểu thức này mô tả điều kiện khách hàng đang hoạt động và có tuổi từ 18 trở lên. Compiler có thể kiểm tra tên property và kiểu giá trị khi biên dịch. Khi đổi tên property trong entity, Q-type được tạo lại và những chỗ dùng path cũ có thể bị phát hiện ngay trong quá trình build.

Querydsl tạo đối tượng biểu diễn điều kiện; nó không tự quyết định backend sẽ thực thi điều kiện bằng SQL, native query hay duyệt collection. Việc thực thi phụ thuộc vào module Spring Data và query executor cụ thể.

## 2. Hai lớp API cần phân biệt

Trong Spring Data KeyValue, cần phân biệt interface dùng ở repository với implementation hỗ trợ riêng cho KeyValue:

| Thành phần | Vai trò |
| --- | --- |
| `QuerydslPredicateExecutor<T>` | Interface Spring Data mà repository kế thừa để nhận Querydsl `Predicate` |
| `QuerydslKeyValuePredicateExecutor<T>` | Repository fragment của KeyValue, thực thi predicate bằng `CollQuery` |
| `QuerydslKeyValueRepository<T, ID>` | Implementation cũ, deprecated từ phiên bản 2.6 |
| `KeyValueRepositoryFactory` | Factory tạo repository và bổ sung Querydsl fragment khi repository interface sử dụng Querydsl |

Ứng dụng thông thường chỉ cần khai báo repository interface kế thừa `QuerydslPredicateExecutor<T>`. Repository factory của KeyValue nhận diện interface này và thêm fragment `QuerydslKeyValuePredicateExecutor` phù hợp. Không cần tự tạo subclass của `QuerydslKeyValueRepository`.

## 3. Điều kiện tích hợp

Để dùng Querydsl với Spring Data KeyValue, cần chuẩn bị các thành phần sau:

1. **Spring Data KeyValue repository infrastructure:** kích hoạt repository tương ứng, ví dụ `@EnableMapRepositories` nếu dùng Map adapter.
2. **Querydsl API:** dependency chứa các kiểu `Predicate`, `Path`, `BooleanBuilder` và Q-type.
3. **Querydsl Collections:** module cung cấp `CollQuery`, được executor KeyValue sử dụng để đánh giá predicate trên collection.
4. **Q-type generation:** cấu hình annotation processor `querydsl-apt` phù hợp với phiên bản và mô hình annotation của project.
5. **Entity path:** entity phải có Q-type hợp lệ, được tạo trong package có thể import từ code repository/service.
6. **Phiên bản tương thích:** Spring Data KeyValue, Spring Data Commons và các artifact Querydsl phải nằm trong bộ phiên bản tương thích.

Ví dụ entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;
import com.querydsl.core.annotations.QueryEntity;

@QueryEntity
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private int age;
    private boolean active;

    protected Customer() {
    }

    public Customer(String id, String email, int age, boolean active) {
        this.id = id;
        this.email = email;
        this.age = age;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public int getAge() {
        return age;
    }

    public boolean isActive() {
        return active;
    }
}
```

`@QueryEntity` đánh dấu kiểu domain để Querydsl annotation processor tạo Q-type. Cấu hình processor thực tế tùy Maven/Gradle, phiên bản Querydsl và kiểu annotation mà project sử dụng. Sau khi chạy compile/annotation processing, kiểm tra Q-type được sinh ở generated sources và được IDE/build tool đưa vào source set.

## 4. Khai báo repository

Repository kế thừa cả CRUD repository và Querydsl executor:

```java
import org.springframework.data.querydsl.QuerydslPredicateExecutor;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String>,
                QuerydslPredicateExecutor<Customer> {
}
```

Với Map repositories, kích hoạt cấu hình:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.customer.repository")
class KeyValueRepositoryConfiguration {
}
```

`basePackages` cần trỏ tới package chứa repository interface. Khi repository factory xử lý `CustomerRepository`, factory phát hiện `QuerydslPredicateExecutor<Customer>` và bổ sung fragment KeyValue tương ứng nếu các dependency Querydsl cần thiết có mặt.

Đây là tích hợp ở tầng repository factory. Không cần khai báo `QuerydslKeyValuePredicateExecutor` trực tiếp trong `extends` của repository interface và cũng không nên tự tạo bean executor song song nếu không có yêu cầu mở rộng đặc biệt.

## 5. Sử dụng Predicate với Q-type

Sau khi Q-type được sinh, có thể tạo điều kiện rồi truyền vào repository:

```java
import java.util.List;
import com.querydsl.core.types.Predicate;

public Iterable<Customer> findActiveAdults(CustomerRepository repository) {
    QCustomer customer = QCustomer.customer;

    Predicate predicate = customer.active.isTrue()
            .and(customer.age.goe(18));

    return repository.findAll(predicate);
}
```

`QuerydslPredicateExecutor.findAll(Predicate)` khai báo kiểu trả về `Iterable<T>`, vì vậy ví dụ giữ kiểu đó để tương thích với interface mà repository kế thừa. Executor KeyValue ở các API mới còn triển khai `ListQuerydslPredicateExecutor`; nếu muốn gọi các overload list cụ thể, cần expose interface list tương ứng trong kiểu repository và xác minh nó có trong phiên bản đang dùng.

Có thể dùng các phương thức khác của `QuerydslPredicateExecutor`:

| Phương thức | Mục đích |
| --- | --- |
| `findOne(predicate)` | Tìm một entity phù hợp, trả `Optional<T>` |
| `findAll(predicate)` | Lấy các entity thỏa predicate |
| `findAll(predicate, sort)` | Lấy kết quả và sắp xếp bằng `Sort` |
| `findAll(predicate, orderSpecifiers...)` | Sắp xếp bằng Querydsl `OrderSpecifier` khi repository expose `ListQuerydslPredicateExecutor` |
| `findAll(predicate, pageable)` | Lấy một trang kết quả |
| `count(predicate)` | Đếm entity thỏa predicate |
| `exists(predicate)` | Kiểm tra có entity phù hợp hay không |

Không phải mọi phiên bản đều có cùng kiểu trả về hoặc cùng tập overload. Hãy đối chiếu Javadoc của `QuerydslPredicateExecutor`, `ListQuerydslPredicateExecutor` và `QuerydslKeyValuePredicateExecutor` theo dependency đang dùng.

## 6. Kết hợp bộ lọc động bằng BooleanBuilder

Một tình huống thường gặp là màn hình tìm kiếm cho phép người dùng chọn một số bộ lọc tùy chọn. `BooleanBuilder` giúp kết hợp predicate theo điều kiện:

```java
import com.querydsl.core.BooleanBuilder;

public Iterable<Customer> search(
        CustomerRepository repository,
        String email,
        Integer minimumAge,
        Boolean active) {

    QCustomer customer = QCustomer.customer;
    BooleanBuilder predicate = new BooleanBuilder();

    if (email != null && !email.isBlank()) {
        predicate.and(customer.email.equalsIgnoreCase(email));
    }

    if (minimumAge != null) {
        predicate.and(customer.age.goe(minimumAge));
    }

    if (active != null) {
        predicate.and(customer.active.eq(active));
    }

    return repository.findAll(predicate);
}
```

Ví dụ chỉ thêm điều kiện khi tham số được cung cấp. Nếu không có điều kiện nào, `BooleanBuilder` chưa chứa predicate; hãy xác định rõ chính sách của ứng dụng khi đó. Có thể từ chối truy vấn trống, giới hạn số kết quả hoặc cho phép tìm tất cả tùy use case. Không để một request thiếu filter vô tình quét toàn bộ keyspace lớn.

## 7. QuerydslKeyValuePredicateExecutor thực thi bằng CollQuery

Điểm khác biệt quan trọng của KeyValue nằm ở cách predicate được thực thi. `QuerydslKeyValuePredicateExecutor` được mô tả là executor áp dụng `Predicate` bằng `CollQuery`.

`CollQuery` là query engine của Querydsl Collections, làm việc trên collection Java. Vì vậy, Querydsl KeyValue không biến predicate thành câu SQL để database thực hiện. Với Map adapter, executor đánh giá predicate trên các entity được lấy từ vùng dữ liệu KeyValue trong bộ nhớ.

Hệ quả:

- Predicate có API type-safe, nhưng không tự tạo index cho Map.
- Chi phí lọc tăng theo số lượng value cần xét trong keyspace.
- Sắp xếp và phân trang có thể cần xử lý tập kết quả trong bộ nhớ.
- `count` và `exists` vẫn là thao tác đánh giá predicate trên tập dữ liệu, không phải cam kết có index lookup.
- Không nên kỳ vọng query pushdown hoặc tối ưu native như khi dùng Querydsl JPA/SQL với backend tương ứng.

Querydsl KeyValue phù hợp khi tập dữ liệu vừa phải, cần điều kiện động có kiểu tĩnh hoặc cần mô phỏng query trên collection. Với dữ liệu lớn, truy vấn cần index, join phức tạp hoặc latency nghiêm ngặt, nên cân nhắc backend có query engine và index phù hợp.

## 8. Phân biệt KeyValue Querydsl với Querydsl JPA/SQL

API xây predicate có thể trông giống nhau, nhưng executor và nơi chạy khác nhau:

| Tiêu chí | Querydsl KeyValue | Querydsl JPA/SQL |
| --- | --- | --- |
| Executor | `QuerydslKeyValuePredicateExecutor` | Executor do module JPA/SQL cung cấp |
| Cách đánh giá | `CollQuery` trên collection Java | Chuyển predicate thành truy vấn cho persistence provider/database |
| Index database | Không tự dùng index database | Có thể tận dụng index nếu query và schema phù hợp |
| Paging/sorting | Xử lý trên tập dữ liệu mà executor quản lý | Có thể được đẩy xuống database |
| Phạm vi join | Không tự tạo join giữa các keyspace độc lập | Có khả năng join theo mô hình và backend hỗ trợ |
| Use case | Map/in-memory store hoặc KeyValue operations với tập dữ liệu nhỏ | Dữ liệu quan hệ hoặc backend có query integration tương ứng |

Không thể chuyển một repository từ JPA sang KeyValue rồi giả định hiệu năng và semantics Querydsl vẫn giữ nguyên. Cần đánh giá lại kích thước dữ liệu, sort, paging, quan hệ entity và khả năng truy vấn của adapter.

## 9. Điều kiện về dependency và Q-type generation

Một cấu hình build cần có các thành phần phù hợp:

| Thành phần | Mục đích | Ghi chú |
| --- | --- | --- |
| `querydsl-core` | API `Predicate`, path và biểu thức | Thường được kéo theo bởi module Querydsl khác |
| `querydsl-collections` | `CollQuery` dùng để chạy predicate trên collection | Cần cho KeyValue executor dựa trên CollQuery |
| `querydsl-apt` | Annotation processor tạo Q-type | Cấu hình ở compile-time/annotation processor path |
| Spring Data KeyValue | Repository factory và KeyValue executor | Dùng phiên bản tương thích với Spring Data Commons |

Ví dụ dependency runtime cho Querydsl Collections khi dùng OpenFeign fork:

```xml
<dependency>
    <groupId>io.github.openfeign.querydsl</groupId>
    <artifactId>querydsl-collections</artifactId>
    <version>${querydsl.version}</version>
</dependency>
```

Annotation processor `querydsl-apt` cần được cấu hình trong Maven Compiler Plugin hoặc Gradle `annotationProcessor` configuration. Classifier của processor phụ thuộc loại annotation và phiên bản Querydsl; chọn cấu hình tương ứng với entity model của project. Không đặt annotation processor như một dependency runtime thông thường.

Spring Data Commons hiện ghi nhận Querydsl upstream đã chậm bảo trì và cộng đồng duy trì fork OpenFeign với group ID `io.github.openfeign.querydsl`; Spring Data hỗ trợ fork này theo best-effort basis. Fork giữ nguyên package Java `com.querydsl.*` và artifact IDs, nhưng thay group ID. Không trộn artifact upstream `com.querydsl` và fork `io.github.openfeign.querydsl` trong cùng dependency graph nếu không có chủ đích và kiểm tra tương thích.

## 10. Khả năng hỗ trợ theo phiên bản

Tên `QuerydslKeyValueRepository` có thể gây nhầm lẫn khi đọc tutorial cũ. Mốc API cần nhớ:

| Phiên bản Spring Data KeyValue | Tình trạng |
| --- | --- |
| Trước 2.6 | `QuerydslKeyValueRepository` là implementation lịch sử được dùng cho tích hợp Querydsl KeyValue; kiểm tra Javadoc đúng phiên bản để biết API sẵn có |
| Từ 2.6 | `QuerydslKeyValuePredicateExecutor` được giới thiệu; `QuerydslKeyValueRepository` deprecated và được khuyến nghị thay bằng executor mới |
| 3.x và 4.x hiện hành | Executor mới tiếp tục có trong API; lớp repository cũ vẫn có thể xuất hiện trong Javadoc nhưng mang trạng thái deprecated |

Javadoc hiện hành ghi rõ `QuerydslKeyValuePredicateExecutor` có từ 2.6 và `QuerydslKeyValueRepository` deprecated từ 2.6 để chuyển sang executor này. Vì vậy, code mới nên dựa trên `QuerydslPredicateExecutor<T>` và để `KeyValueRepositoryFactory` bổ sung fragment phù hợp.

Ngoài mốc Spring Data, cần kiểm tra phiên bản Querydsl. Việc fork OpenFeign thay group ID và duy trì API package không có nghĩa mọi phiên bản Querydsl đều tương thích với mọi release train Spring Data. Dùng dependency management của Spring Boot/Spring Data khi có, kiểm tra release notes và chạy compile/test với đúng JDK của project.

## 11. Điều kiện để repository factory bổ sung executor

`KeyValueRepositoryFactory` có cơ chế tạo repository fragments dựa trên metadata repository. Javadoc mô tả factory bổ sung `QuerydslKeyValuePredicateExecutor` khi repository interface sử dụng Querydsl.

Để việc này diễn ra, cần bảo đảm:

- Repository được tạo bởi KeyValue repository infrastructure, không phải một factory khác.
- Interface repository kế thừa `QuerydslPredicateExecutor<DomainType>`.
- Các kiểu Querydsl cần thiết có trên classpath.
- Entity path resolver có thể xác định Q-type cho domain type.
- Q-type đã được annotation processor tạo và nằm trong source/classpath.
- Phiên bản Spring Data KeyValue và Querydsl tương thích.

Nếu repository chỉ kế thừa `CrudRepository`, factory không có lý do để thêm Querydsl fragment. Nếu thiếu dependency hoặc Q-type, lỗi có thể xuất hiện ở compile time hoặc khi khởi tạo repository, tùy phần cấu hình bị thiếu.

## 12. Sort và Pageable

Querydsl executor hỗ trợ `OrderSpecifier` và `Pageable` ở các phiên bản có các overload tương ứng:

```java
QCustomer customer = QCustomer.customer;

Iterable<Customer> newestAdults = repository.findAll(
        customer.age.goe(18),
        customer.email.asc());
```

Ví dụ này giả định repository expose `ListQuerydslPredicateExecutor` để có overload nhận `OrderSpecifier`. Nếu repository chỉ khai báo `QuerydslPredicateExecutor`, dùng overload `Sort` hoặc khai báo interface list phù hợp với phiên bản.

Với `Pageable`:

```java
Page<Customer> page = repository.findAll(
        customer.active.isTrue(),
        PageRequest.of(0, 20));
```

Với KeyValue executor, sort/page được áp dụng trên collection mà `CollQuery` xử lý. Không nên hiểu `PageRequest` là database server chỉ trả về 20 record hoặc query có thể tận dụng index. Tập dữ liệu có thể cần được đọc và xử lý trong bộ nhớ trước khi tạo page.

Nếu client được phép chọn sort field, hãy ánh xạ field request sang một tập `OrderSpecifier` đã định nghĩa trong code. Không tạo Q path từ chuỗi property tùy ý do client gửi. Giới hạn page size và validate page number để tránh một request yêu cầu lượng dữ liệu quá lớn.

## 13. Kiểm thử tích hợp

Test nên xác nhận cả repository fragment lẫn kết quả predicate. Ví dụ:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import com.querydsl.core.types.Predicate;

@SpringBootTest
class CustomerQuerydslRepositoryTest {

    @Autowired
    private CustomerRepository customers;

    @Test
    void findsActiveAdultsWithPredicate() {
        customers.saveAll(List.of(
                new Customer("customer-1", "an@example.com", 25, true),
                new Customer("customer-2", "binh@example.com", 17, true),
                new Customer("customer-3", "chi@example.com", 30, false)
        ));

        QCustomer customer = QCustomer.customer;
        Predicate predicate = customer.active.isTrue()
                .and(customer.age.goe(18));

        List<Customer> result = new java.util.ArrayList<>();
        customers.findAll(predicate).forEach(result::add);

        assertThat(result)
                .extracting(Customer::getId)
                .containsExactly("customer-1");
    }
}
```

Ví dụ giả định annotation processor đã sinh `QCustomer`, test context bật Map repositories và repository factory nhận diện Querydsl fragment. Dùng ID riêng cho từng test hoặc dọn store sau test để kết quả không phụ thuộc thứ tự thực thi.

Nên bổ sung kiểm thử cho:

- Predicate chỉ có một điều kiện và predicate kết hợp `and`/`or`.
- Giá trị null, chuỗi rỗng và kiểu dữ liệu biên.
- `findOne`, `count` và `exists`.
- Sort và pageable với tập dữ liệu đủ lớn để xác nhận semantics.
- Repository không có Q-type hoặc dependency Querydsl để nhận diện lỗi cấu hình.
- Hành vi sau khi nâng Spring Data hoặc đổi Querydsl distribution.

## 14. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không import được `QCustomer` | Annotation processor chưa chạy hoặc generated sources chưa được thêm vào source set | Kiểm tra `querydsl-apt`, build output và package của Q-type |
| Repository không có `findAll(Predicate)` | Chưa kế thừa `QuerydslPredicateExecutor<T>` hoặc factory không phải KeyValue factory | Kiểm tra repository interface và `@EnableMapRepositories`/repository configuration |
| `NoClassDefFoundError` liên quan `CollQuery` | Thiếu `querydsl-collections` ở runtime hoặc version conflict | Kiểm tra dependency tree và runtime classpath |
| Lỗi khi tạo fragment | Thiếu Querydsl API, Q-type hoặc phiên bản không tương thích | Kiểm tra classpath, annotation processor và release train |
| Cảnh báo deprecated | Code đang dùng `QuerydslKeyValueRepository` | Chuyển sang `QuerydslPredicateExecutor<T>` và fragment mới |
| Query chậm khi dữ liệu tăng | `CollQuery` xử lý collection trong bộ nhớ, không có index pushdown | Giới hạn dataset hoặc chọn backend/query engine có index |
| Sort/page tốn bộ nhớ | Kết quả được sắp xếp/phân trang trong quá trình xử lý collection | Giới hạn page size, đo heap và đánh giá backend khác |
| API import không tương thích | Trộn Querydsl upstream và OpenFeign fork hoặc dùng sai release | Chọn một distribution, thống nhất group/version và kiểm tra BOM |

## 15. Checklist trước khi chọn Querydsl KeyValue

- [ ] Repository được kích hoạt bằng KeyValue repository infrastructure phù hợp.
- [ ] Interface kế thừa `QuerydslPredicateExecutor<DomainType>`.
- [ ] Không sử dụng `QuerydslKeyValueRepository` deprecated trong code mới.
- [ ] `querydsl-core` và `querydsl-collections` có trên classpath.
- [ ] `querydsl-apt` được cấu hình đúng ở compile time.
- [ ] Q-type của entity được sinh thành công.
- [ ] Spring Data KeyValue, Spring Data Commons và Querydsl được căn chỉnh phiên bản.
- [ ] Không trộn artifact upstream và OpenFeign fork ngoài chủ đích.
- [ ] Đã hiểu `CollQuery` thực thi predicate trên collection trong bộ nhớ.
- [ ] Đã đánh giá kích thước dữ liệu, sort, paging và chi phí heap.
- [ ] Đã kiểm thử fragment, predicate và các API count/exists/page.

## Kết luận

`QuerydslKeyValueRepository` là implementation lịch sử và đã deprecated từ Spring Data KeyValue 2.6. Với code mới, hãy dùng `QuerydslPredicateExecutor<T>` trên repository interface; `KeyValueRepositoryFactory` sẽ bổ sung `QuerydslKeyValuePredicateExecutor` phù hợp khi nhận diện Querydsl. Executor này dùng `CollQuery` để đánh giá predicate trên collection Java.

Tích hợp cần Querydsl API, `querydsl-collections`, annotation processor tạo Q-type, repository infrastructure và các phiên bản tương thích. Querydsl KeyValue mang lại cách xây dựng predicate có kiểu tĩnh, nhưng không biến Map adapter thành database có index hay query pushdown. Khi dữ liệu lớn hoặc cần truy vấn native, hãy chọn backend và executor có khả năng thực thi phù hợp.

## Tài liệu tham khảo

- [QuerydslKeyValuePredicateExecutor API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/support/QuerydslKeyValuePredicateExecutor.html)
- [QuerydslKeyValueRepository API — trạng thái deprecated](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/support/QuerydslKeyValueRepository.html)
- [KeyValueRepositoryFactory API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/support/KeyValueRepositoryFactory.html)
- [Spring Data Extensions — Querydsl](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/repositories/core-extensions.html)
- [OpenFeign Querydsl — Migration Guide](https://github.com/OpenFeign/querydsl/blob/master/docs/migration.md)
