# Tùy chỉnh repositoryBaseClass và repositoryFactoryBeanClass

Spring Data KeyValue tạo repository proxy từ interface mà ứng dụng khai báo. Proxy kết hợp phần triển khai CRUD mặc định, query methods và các repository fragments. Khi cần thay đổi hành vi chung của nhiều repository hoặc can thiệp sâu hơn vào quá trình tạo repository, Spring Data cho phép tùy chỉnh hai điểm cấu hình: `repositoryBaseClass` và `repositoryFactoryBeanClass`.

Hai thuộc tính này nằm trong cấu hình repository, ví dụ `@EnableMapRepositories`. Chúng tham gia vào hai giai đoạn khác nhau:

- `repositoryBaseClass` chọn lớp triển khai nền làm target cho repository proxy.
- `repositoryFactoryBeanClass` chọn `FactoryBean` chịu trách nhiệm tạo repository factory và repository proxy.

Hiểu rõ sự khác nhau giúp chọn đúng mức mở rộng. Nếu chỉ cần thêm một phương thức chung cho các repository, thường chỉ cần custom base class. Nếu cần thay đổi cách Spring Data tạo repository factory, chọn query infrastructure hoặc quyết định base class theo metadata từng repository, mới cần custom FactoryBean.

## 1. Repository được tạo qua những lớp nào?

Với Map repositories, cấu hình thường bắt đầu như sau:

```java
@Configuration
@EnableMapRepositories(basePackages = "com.example.product.repository")
public class KeyValueConfiguration {
}
```

`@EnableMapRepositories` kích hoạt việc quét repository interface trong package đã chỉ định. Ở mức khái niệm, quá trình tạo repository diễn ra như sau:

```text
@EnableMapRepositories
        |
        v
MapRepositoriesRegistrar
        |
        v
Repository FactoryBean cho từng repository interface
        |
        v
KeyValueRepositoryFactory
        |
        +--> chọn repository base class
        |
        +--> tạo query lookup strategy
        |
        +--> kết hợp repository fragments
        |
        v
Repository proxy
        |
        v
Service gọi interface repository
```

Các lớp chính có vai trò riêng:

| Thành phần | Trách nhiệm |
|---|---|
| Repository interface | Khai báo CRUD, query methods và các extension interface |
| FactoryBean | Tạo repository factory cho một repository interface |
| Repository factory | Tạo target implementation, query methods và composition của proxy |
| Repository base class | Cung cấp triển khai mặc định cho các phương thức repository |
| Repository fragments | Bổ sung các nhóm chức năng tùy chỉnh vào proxy |
| Repository proxy | Đối tượng mà service inject và gọi qua interface |

Với Spring Data KeyValue, FactoryBean mặc định là `KeyValueRepositoryFactoryBean`; repository factory mặc định là `KeyValueRepositoryFactory`. Factory sử dụng `KeyValueOperations` để tạo repository target. Implementation CRUD cơ bản của KeyValue là `SimpleKeyValueRepository`.

## 2. Phân biệt hai thuộc tính cấu hình

`repositoryBaseClass` và `repositoryFactoryBeanClass` đều nhận một class nhưng chúng không thay thế nhau:

| Thuộc tính | Chọn class nào? | Khi nào cần tùy chỉnh? |
|---|---|---|
| `repositoryBaseClass` | Lớp triển khai nền của repository proxy | Muốn bổ sung hoặc thay đổi hành vi chung như `findRequiredById`, chuẩn hóa `save`, hoặc thêm quy tắc CRUD dùng lại |
| `repositoryFactoryBeanClass` | FactoryBean tạo repository factory cho từng repository interface | Muốn thay đổi cách tạo factory, query infrastructure, repository composition hoặc chọn base class theo metadata |

Trong API Spring Data KeyValue hiện hành, `repositoryFactoryBeanClass` mặc định là `KeyValueRepositoryFactoryBean`. `repositoryBaseClass` mặc định dùng `DefaultRepositoryBaseClass` làm giá trị chỉ định để repository factory chọn base class mặc định của store. Với KeyValue factory, base implementation mặc định là `SimpleKeyValueRepository`.

Không cần tự khai báo FactoryBean chỉ để thêm một phương thức CRUD chung. Việc chọn custom base class đã đủ cho trường hợp đó.

## 3. Tùy chỉnh repositoryBaseClass

Giả sử mọi repository trong module cần có phương thức `findRequiredById`. Phương thức này trả về entity nếu ID tồn tại và ném exception nghiệp vụ nếu không tìm thấy.

Trước tiên, khai báo một repository interface dùng chung. `@NoRepositoryBean` yêu cầu Spring Data không tạo repository instance trực tiếp cho interface tổng quát này:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseKeyValueRepository<T, ID>
        extends KeyValueRepository<T, ID> {

    T findRequiredById(ID id);
}
```

Tiếp theo, tạo implementation kế thừa `SimpleKeyValueRepository`:

```java
import java.util.NoSuchElementException;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.repository.support.SimpleKeyValueRepository;
import org.springframework.data.repository.core.EntityInformation;

public class BaseKeyValueRepositoryImpl<T, ID>
        extends SimpleKeyValueRepository<T, ID>
        implements BaseKeyValueRepository<T, ID> {

    public BaseKeyValueRepositoryImpl(
            EntityInformation<T, ID> entityInformation,
            KeyValueOperations operations
    ) {
        super(entityInformation, operations);
    }

    @Override
    public T findRequiredById(ID id) {
        return findById(id).orElseThrow(() ->
                new NoSuchElementException("Không tìm thấy entity với ID: " + id)
        );
    }
}
```

Constructor cần nhận đúng các thành phần mà KeyValue repository factory dùng để tạo base repository:

- `EntityInformation<T, ID>` cung cấp metadata về entity và ID.
- `KeyValueOperations` cung cấp các thao tác lưu trữ mà `SimpleKeyValueRepository` sử dụng.

Vì vậy, custom base class cần gọi constructor của lớp cha với đúng hai đối số này. Nếu constructor không tương thích, repository factory không thể tạo target implementation.

Một repository cụ thể kế thừa interface chung:

```java
public interface ProductRepository
        extends BaseKeyValueRepository<Product, String> {

    List<Product> findByCategory(String category);
}
```

Cuối cùng, cấu hình Map repositories để sử dụng base class mới:

```java
@Configuration
@EnableMapRepositories(
        basePackages = "com.example.product.repository",
        repositoryBaseClass = BaseKeyValueRepositoryImpl.class
)
public class KeyValueConfiguration {
}
```

Tất cả repository được tạo trong phạm vi cấu hình này sẽ dùng `BaseKeyValueRepositoryImpl` làm base class. Các phương thức CRUD được kế thừa từ `SimpleKeyValueRepository`; `findRequiredById` được thêm vào hợp đồng chung và có thể gọi qua `ProductRepository`.

## 4. Khi nào nên dùng repository fragments?

Custom base class ảnh hưởng tới toàn bộ repository nằm trong phạm vi cấu hình. Nếu một chức năng chỉ cần cho một số repository, repository fragment thường phù hợp hơn.

Ví dụ khai báo extension interface:

```java
public interface ProductSearchExtension {

    List<Product> searchByKeyword(String keyword);
}
```

Implementation fragment:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

import org.springframework.data.keyvalue.core.KeyValueOperations;

public class ProductSearchExtensionImpl
        implements ProductSearchExtension {

    private final KeyValueOperations operations;

    public ProductSearchExtensionImpl(KeyValueOperations operations) {
        this.operations = operations;
    }

    @Override
    public List<Product> searchByKeyword(String keyword) {
        Objects.requireNonNull(keyword, "keyword must not be null");

        String normalizedKeyword = keyword.toLowerCase(Locale.ROOT);
        List<Product> matches = new ArrayList<>();

        for (Product product : operations.findAllOf(Product.class)) {
            String name = product.getName();
            if (name != null && name.toLowerCase(Locale.ROOT)
                    .contains(normalizedKeyword)) {
                matches.add(product);
            }
        }

        return matches;
    }
}
```

Repository chỉ cần extension này sẽ kế thừa fragment interface:

```java
public interface ProductRepository
        extends BaseKeyValueRepository<Product, String>, ProductSearchExtension {
}
```

Spring Data kết hợp fragment implementation với base repository trong proxy. Fragment được phát hiện theo quy ước tên và package, hoặc có thể được đăng ký qua cơ chế đóng góp fragment phù hợp. Cách này giúp giữ base class gọn và chỉ thêm chức năng vào repository cần dùng.

Ví dụ tìm kiếm trên duyệt các Product trong keyspace rồi so khớp tên trong bộ nhớ. Cách này phù hợp để minh họa fragment với Map store và tập dữ liệu nhỏ; với dữ liệu lớn, nên dùng query phù hợp với adapter hoặc một chỉ mục tìm kiếm chuyên biệt thay vì quét toàn bộ keyspace.

## 5. Tùy chỉnh repositoryFactoryBeanClass

`repositoryFactoryBeanClass` được dùng khi cần thay đổi quá trình tạo repository factory. FactoryBean mặc định của KeyValue là `KeyValueRepositoryFactoryBean`, một lớp kế thừa `RepositoryFactoryBeanSupport`.

`KeyValueRepositoryFactoryBean` nhận repository interface qua constructor và được cấu hình với `KeyValueOperations`, query creator và loại `RepositoryQuery`. Nó tạo `KeyValueRepositoryFactory`, sau đó factory xây dựng repository proxy.

Ta có thể kế thừa FactoryBean này và cung cấp một repository factory chuyên biệt:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.repository.support.KeyValueRepositoryFactory;
import org.springframework.data.keyvalue.repository.support.KeyValueRepositoryFactoryBean;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.RepositoryQuery;
import org.springframework.data.repository.query.parser.AbstractQueryCreator;

public class CustomKeyValueRepositoryFactoryBean<
        T extends Repository<S, ID>, S, ID>
        extends KeyValueRepositoryFactoryBean<T, S, ID> {

    public CustomKeyValueRepositoryFactoryBean(
            Class<? extends T> repositoryInterface
    ) {
        super(repositoryInterface);
    }

    @Override
    protected KeyValueRepositoryFactory createRepositoryFactory(
            KeyValueOperations operations,
            Class<? extends AbstractQueryCreator<?, ?>> queryCreator,
            Class<? extends RepositoryQuery> repositoryQueryType
    ) {
        return new CustomKeyValueRepositoryFactory(
                operations,
                queryCreator,
                repositoryQueryType
        );
    }
}
```

FactoryBean tùy chỉnh tạo một factory riêng:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.repository.support.KeyValueRepositoryFactory;
import org.springframework.data.repository.core.RepositoryMetadata;
import org.springframework.data.repository.query.RepositoryQuery;
import org.springframework.data.repository.query.parser.AbstractQueryCreator;

public class CustomKeyValueRepositoryFactory extends KeyValueRepositoryFactory {

    public CustomKeyValueRepositoryFactory(
            KeyValueOperations operations,
            Class<? extends AbstractQueryCreator<?, ?>> queryCreator,
            Class<? extends RepositoryQuery> repositoryQueryType
    ) {
        super(operations, queryCreator, repositoryQueryType);
    }

    @Override
    protected Class<?> getRepositoryBaseClass(RepositoryMetadata metadata) {
        if (BaseKeyValueRepository.class.isAssignableFrom(
                metadata.getRepositoryInterface())) {
            return BaseKeyValueRepositoryImpl.class;
        }

        return super.getRepositoryBaseClass(metadata);
    }
}
```

Ví dụ này minh họa việc factory chọn base class dựa trên metadata của repository interface. Repository nào kế thừa `BaseKeyValueRepository` sẽ dùng `BaseKeyValueRepositoryImpl`; các repository khác tiếp tục dùng base class mặc định của KeyValue factory.

Đăng ký FactoryBean tùy chỉnh:

```java
@Configuration
@EnableMapRepositories(
        basePackages = "com.example.product.repository",
        repositoryFactoryBeanClass = CustomKeyValueRepositoryFactoryBean.class
)
public class KeyValueConfiguration {
}
```

Trong cấu hình này không cần đặt thêm `repositoryBaseClass` toàn cục, vì custom factory đang quyết định base class theo metadata. Nếu đặt một base class toàn cục, chính sách chọn theo từng repository có thể không còn là nguồn quyết định duy nhất.

## 6. FactoryBean tùy chỉnh có thể can thiệp những gì?

Một custom FactoryBean có thể cung cấp một factory chuyên biệt để thay đổi những phần sâu hơn của repository creation. Tùy nhu cầu và API của phiên bản Spring Data đang dùng, factory có thể tùy chỉnh:

- Cách chọn base class theo `RepositoryMetadata`.
- Query lookup strategy và cách phân giải query methods.
- Query creator hoặc `RepositoryQuery` type được sử dụng.
- Repository fragments được đóng góp cho proxy.
- Các thành phần hỗ trợ tạo repository và xử lý invocation.

Với KeyValue, `KeyValueRepositoryFactoryBean` có các hook như `createRepositoryFactory(KeyValueOperations, queryCreator, repositoryQueryType)`, cùng các setter cấu hình `KeyValueOperations`, query creator và query type. `KeyValueRepositoryFactory` cung cấp các điểm mở rộng như `getRepositoryBaseClass(...)` và `getRepositoryFragments(...)`.

Khi thay query creator, cần bảo đảm query engine có thể xử lý criteria mà creator tạo ra. Khi thêm repository fragment, interface của repository cũng phải công khai các method tương ứng để caller có thể gọi qua proxy.

## 7. Chọn mức mở rộng phù hợp

| Yêu cầu | Cơ chế phù hợp |
|---|---|
| Thêm một phương thức chung cho tất cả repository | `repositoryBaseClass` |
| Thay đổi cách triển khai `save`, `delete` hoặc `findById` dùng chung | Custom base class, override phương thức cần thiết |
| Thêm chức năng cho một số repository | Repository fragments |
| Chọn base class khác nhau theo repository metadata | Custom factory và `repositoryFactoryBeanClass` |
| Thay query factory, query type hoặc cách tạo proxy | Custom factory bean/factory |
| Chỉ thay query creator hoặc query engine trong Map repositories | Dùng thuộc tính chuyên biệt của `@EnableMapRepositories` nếu đủ |

Không nên tùy chỉnh FactoryBean chỉ để thêm một phương thức nghiệp vụ. Mức mở rộng càng sâu thì càng phải duy trì nhiều chi tiết nội bộ của Spring Data và kiểm tra tương thích khi nâng phiên bản.

## 8. Những lỗi thường gặp

**Nhầm `repositoryBaseClass` với repository interface.** Thuộc tính này nhận class triển khai target, không nhận interface như `ProductRepository`.

**Thiếu constructor mà factory cần.** Với KeyValue, base class kế thừa `SimpleKeyValueRepository` cần constructor tương thích với `EntityInformation<T, ID>` và `KeyValueOperations`.

**Quên `@NoRepositoryBean` trên interface tổng quát.** Spring có thể cố tạo repository trực tiếp cho interface trung gian chưa được gắn entity type cụ thể.

**Chọn base class không tương thích với repository contract.** Base class phải cung cấp implementation cho những method của repository interface hoặc để các fragment/aspect tương ứng xử lý.

**Dùng custom base class cho một chức năng chỉ thuộc một repository.** Cách này làm tất cả repository trong phạm vi cấu hình mang thêm hành vi không cần thiết. Dùng fragment cho chức năng cục bộ.

**Kế thừa nhầm FactoryBean của store khác.** Với Map repositories, dùng `KeyValueRepositoryFactoryBean` hoặc subclass tương thích với KeyValue, không dùng FactoryBean của JPA hay MongoDB.

**Override factory method sai chữ ký.** Chữ ký constructor và `createRepositoryFactory(...)` phải khớp phiên bản Spring Data KeyValue đang dùng. Kiểm tra Javadoc và compile với dependency thực tế.

**Tùy chỉnh query creator mà không đổi query engine tương ứng.** Query engine cần hiểu kiểu criteria được tạo ra; nếu không, repository có thể tạo thành công nhưng query thất bại khi chạy.

**Cấu hình nhiều nơi cùng chọn base class.** Khi vừa đặt `repositoryBaseClass` toàn cục vừa có factory tự chọn base class, cần xác định rõ chính sách nào có hiệu lực. Tránh cấu hình chồng chéo gây khó chẩn đoán.

## 9. Quy trình triển khai và kiểm tra

Khi mở rộng repository, có thể thực hiện theo thứ tự:

1. Xác định hành vi mới áp dụng cho mọi repository hay chỉ một số interface.
2. Nếu là hành vi chung, tạo interface tổng quát có `@NoRepositoryBean` và custom base class kế thừa `SimpleKeyValueRepository`.
3. Giữ constructor nhận `EntityInformation` và `KeyValueOperations`, sau đó gọi constructor lớp cha.
4. Đặt `repositoryBaseClass` trong `@EnableMapRepositories`.
5. Nếu cần thay cách tạo factory hoặc chọn implementation theo metadata, tạo subclass của `KeyValueRepositoryFactoryBean` và `KeyValueRepositoryFactory`.
6. Đăng ký FactoryBean bằng `repositoryFactoryBeanClass`.
7. Kiểm tra repository interface thực sự kế thừa extension interface cần thiết.
8. Khởi động ApplicationContext để xác minh repository proxy được tạo.
9. Gọi cả CRUD method mặc định, query method và method tùy chỉnh để xác minh composition hoạt động.
10. Kiểm tra hành vi khi entity không tồn tại, dữ liệu rỗng và khi adapter phát sinh lỗi.

## 10. Tài liệu tham chiếu

- [Javadoc: EnableMapRepositories](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [Javadoc: KeyValueRepositoryFactoryBean](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/support/KeyValueRepositoryFactoryBean.html)
- [Javadoc: KeyValueRepositoryFactory](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/support/KeyValueRepositoryFactory.html)
- [Javadoc: SimpleKeyValueRepository](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/support/SimpleKeyValueRepository.html)
- [Spring Data Commons: Custom Repository Implementations](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/repositories/custom-implementations.html)
