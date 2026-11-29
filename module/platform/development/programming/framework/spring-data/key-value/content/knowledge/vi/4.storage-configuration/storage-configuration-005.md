# Vai trò tên bean mapKeyValueTemplate và keyValueTemplateRef

Trong Spring Data KeyValue, `KeyValueTemplate` là thành phần cung cấp các thao tác truy cập kho khóa–giá trị, còn `KeyValueAdapter` thực hiện việc đọc và ghi trên backend. Khi bật Map repositories, Spring Data cần biết repository phải sử dụng bean template nào. Hai tên thường gặp trong cấu hình là `mapKeyValueTemplate` và thuộc tính `keyValueTemplateRef` của `@EnableMapRepositories`.

`mapKeyValueTemplate` thường là tên bean do ứng dụng đặt cho một `KeyValueTemplate` dùng `MapKeyValueAdapter`. `keyValueTemplateRef` là thuộc tính khai báo tên bean mà cấu hình repository sẽ tham chiếu. Hai giá trị này phải trỏ tới cùng một bean. Tên `mapKeyValueTemplate` không phải một tên đặc biệt mà framework tự động tìm trong mọi trường hợp; nó chỉ có ý nghĩa khi bean được đăng ký với tên đó và repository tham chiếu đúng tên.

## 1. Bean template nằm ở đâu trong luồng truy cập?

Repository cung cấp API cho tầng nghiệp vụ. Repository implementation sử dụng `KeyValueOperations`, còn `KeyValueTemplate` là một triển khai của hợp đồng này. Template nhận `KeyValueAdapter` để thực hiện thao tác lưu trữ.

Với Map adapter, quan hệ các thành phần có thể hình dung như sau:

```mermaid
flowchart TD
    A[Application service] --> B[Repository proxy]
    B --> C[KeyValueOperations]
    C --> D[mapKeyValueTemplate bean]
    D --> E[MapKeyValueAdapter]
    E --> F[Map trong bộ nhớ]
```

Trong cấu hình Spring, bean template đóng vai trò điểm kết nối giữa repository và adapter. `@EnableMapRepositories` đăng ký hạ tầng repository; `keyValueTemplateRef` cho hạ tầng biết bean template nào cần sử dụng. Repository sau đó chuyển các thao tác như `save`, `findById` hoặc `deleteById` qua template được chỉ định.

## 2. Tên bean `mapKeyValueTemplate` được tạo như thế nào?

Spring đăng ký các phương thức có `@Bean` thành bean trong ApplicationContext. Nếu không chỉ định tên tường minh, tên phương thức `@Bean` trở thành tên bean mặc định.

Ví dụ:

```java
@Configuration
public class MapKeyValueConfiguration {

    @Bean
    public KeyValueTemplate mapKeyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Trong ví dụ này, tên bean là `mapKeyValueTemplate`, vì đó là tên phương thức factory. Có thể khai báo tên tường minh để tên bean không phụ thuộc vào tên phương thức:

```java
@Bean("mapKeyValueTemplate")
public KeyValueTemplate createMapTemplate() {
    return new KeyValueTemplate(new MapKeyValueAdapter());
}
```

Hai cách trên tạo bean có cùng tên. Việc đặt tên giúp cấu hình repository lựa chọn đúng template, đặc biệt khi ApplicationContext có nhiều bean cùng triển khai `KeyValueOperations` hoặc `KeyValueTemplate`.

## 3. `keyValueTemplateRef` liên kết repository với bean

`@EnableMapRepositories` có thuộc tính `keyValueTemplateRef` để chỉ định tên bean template mà Map repositories sẽ sử dụng. Khi bean được đặt tên `mapKeyValueTemplate`, cấu hình cần tham chiếu đúng tên đó:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.customer.repository",
        keyValueTemplateRef = "mapKeyValueTemplate"
)
public class MapKeyValueConfiguration {

    @Bean
    public KeyValueTemplate mapKeyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Có thể đọc cấu hình theo hai phần:

1. Phương thức `mapKeyValueTemplate()` tạo bean `KeyValueTemplate`, sử dụng `MapKeyValueAdapter` làm adapter.
2. `keyValueTemplateRef = "mapKeyValueTemplate"` yêu cầu hạ tầng Map repository lấy bean có đúng tên đó để thực hiện các thao tác lưu trữ.

Chuỗi trong `keyValueTemplateRef` là tên bean trong Spring container. Nó không phải tên class, tên package, tên phương thức repository hay tên keyspace. Khi đổi tên bean, cần cập nhật tham chiếu tương ứng.

## 4. Tên mặc định `keyValueTemplate` và tên tùy chỉnh khác nhau thế nào?

Nếu không chỉ định `keyValueTemplateRef`, `@EnableMapRepositories` sử dụng tên tham chiếu mặc định `keyValueTemplate`. Vì vậy, cấu hình sau dùng tên bean mặc định:

```java
@Configuration
@EnableMapRepositories(
        basePackages = "com.example.customer.repository"
)
public class DefaultMapConfiguration {

    @Bean
    public KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Ở đây, tên phương thức `keyValueTemplate()` tạo bean tên `keyValueTemplate`, khớp với tham chiếu mặc định. Nếu đổi phương thức thành `mapKeyValueTemplate()` mà không khai báo `keyValueTemplateRef`, repository vẫn tìm tên mặc định `keyValueTemplate`; bean có tên `mapKeyValueTemplate` sẽ không tự được chọn chỉ vì kiểu của nó phù hợp.

| Tên bean được đăng ký | Cấu hình repository | Kết quả liên kết |
|---|---|---|
| `keyValueTemplate` | Không khai báo `keyValueTemplateRef` | Khớp tên mặc định |
| `mapKeyValueTemplate` | `keyValueTemplateRef = "mapKeyValueTemplate"` | Khớp tên tường minh |
| `mapKeyValueTemplate` | Không khai báo `keyValueTemplateRef` | Không khớp tên mặc định |
| `keyValueTemplate` | `keyValueTemplateRef = "mapKeyValueTemplate"` | Không tìm thấy bean theo tên được yêu cầu |

Tên bean được so khớp theo đúng chuỗi đã đăng ký. Vì vậy cần giữ nhất quán chữ hoa, chữ thường và cách viết trong cả khai báo bean lẫn thuộc tính tham chiếu.

## 5. Điều gì xảy ra khi tên tham chiếu không khớp?

Khi repository configuration tham chiếu một bean không tồn tại, Spring không thể hoàn tất việc tạo hạ tầng repository. Lỗi thường xuất hiện trong giai đoạn khởi tạo ApplicationContext, trước khi ứng dụng xử lý request nghiệp vụ.

Ví dụ, cấu hình có:

```java
@EnableMapRepositories(
        keyValueTemplateRef = "mapKeyValueTemplate"
)
```

nhưng chỉ đăng ký bean:

```java
@Bean
public KeyValueTemplate keyValueTemplate() {
    return new KeyValueTemplate(new MapKeyValueAdapter());
}
```

Khi đó, Spring có bean tên `keyValueTemplate`, nhưng cấu hình repository yêu cầu bean tên `mapKeyValueTemplate`. Hai tên không tự động thay thế cho nhau. Cách khắc phục là đổi tên bean hoặc sửa `keyValueTemplateRef` để hai bên thống nhất.

Nếu bean tồn tại nhưng không có kiểu tương thích với hợp đồng template mà repository yêu cầu, việc khởi tạo cũng có thể thất bại. Vì thế cần kiểm tra cả tên và kiểu bean. Chỉ đổi tên để vượt qua lỗi tra cứu không đủ nếu bean không thực hiện đúng vai trò của `KeyValueOperations`/`KeyValueTemplate`.

## 6. Dùng nhiều template trong cùng ApplicationContext

Một ứng dụng có thể cần nhiều nhóm repository, mỗi nhóm gắn với một template và adapter riêng. Khi đó, tên bean tường minh và `keyValueTemplateRef` giúp thể hiện mối liên hệ rõ ràng.

Ví dụ về cách phân chia cấu hình:

```java
@Configuration
@EnableMapRepositories(
        basePackages = "com.example.customer.repository",
        keyValueTemplateRef = "customerMapTemplate"
)
class CustomerMapRepositoryConfiguration {

    @Bean
    KeyValueTemplate customerMapTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

```java
@Configuration
@EnableMapRepositories(
        basePackages = "com.example.session.repository",
        keyValueTemplateRef = "sessionMapTemplate"
)
class SessionMapRepositoryConfiguration {

    @Bean
    KeyValueTemplate sessionMapTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Đây là ví dụ minh họa cách liên kết từng vùng repository với một bean được đặt tên riêng. Khi áp dụng, cần bảo đảm các cấu hình quét đúng package repository tương ứng, không để hai cấu hình cùng đăng ký một repository interface, và cung cấp adapter/metadata phù hợp cho từng nhóm entity.

Mỗi lần tạo `new MapKeyValueAdapter()` sẽ tạo một adapter riêng. Với Map adapter thông thường, mỗi adapter giữ trạng thái Map của chính nó. Vì vậy, hai template sử dụng hai adapter riêng sẽ không tự chia sẻ dữ liệu. Nếu cần chia sẻ cùng một kho dữ liệu, phải cấu hình chúng dùng chung adapter phù hợp hoặc chọn backend có cơ chế chia sẻ tương ứng. Việc chỉ đặt tên bean khác nhau không làm hai template dùng chung dữ liệu.

## 7. Phân biệt `keyValueTemplateRef`, `@Qualifier` và `@Primary`

Ba cơ chế này giải quyết các vấn đề liên quan nhưng không thay thế hoàn toàn cho nhau:

| Cơ chế | Mục đích | Nơi thường sử dụng |
|---|---|---|
| `keyValueTemplateRef` | Chỉ định bean template bằng tên cho hạ tầng repository Map | `@EnableMapRepositories` |
| `@Qualifier` | Chọn bean phù hợp theo qualifier khi inject qua dependency injection | Tham số constructor, field hoặc phương thức `@Bean` |
| `@Primary` | Đánh dấu bean ưu tiên khi có nhiều ứng viên cùng kiểu và điểm inject không chỉ rõ qualifier | Khai báo bean trong ApplicationContext |

Ví dụ `@Qualifier` có thể giúp một service chọn template khi inject trực tiếp:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerStorageInspector {

    private final KeyValueOperations operations;

    public CustomerStorageInspector(
            @Qualifier("mapKeyValueTemplate") KeyValueOperations operations) {
        this.operations = operations;
    }
}
```

Trong khi đó, `keyValueTemplateRef` là cấu hình riêng của repository registrar. Đặt `@Primary` cho `mapKeyValueTemplate` không tự thay đổi chuỗi tên mà `keyValueTemplateRef` đang yêu cầu. Nếu thuộc tính này trỏ tới tên không tồn tại, cần sửa chính tên tham chiếu hoặc tên bean.

## 8. Checklist kiểm tra cấu hình

Khi repository không khởi tạo hoặc sử dụng sai template, kiểm tra theo thứ tự:

1. Bean template đã được đăng ký trong ApplicationContext chưa?
2. Tên bean thực tế là gì? Nếu dùng tên phương thức `@Bean`, tên đó có khớp với tên đang tham chiếu không?
3. `keyValueTemplateRef` có trỏ chính xác tới bean mong muốn không? Nếu bỏ thuộc tính này, bean có tên mặc định `keyValueTemplate` đã tồn tại chưa?
4. Bean được tham chiếu có kiểu `KeyValueTemplate` hoặc triển khai hợp đồng `KeyValueOperations` mà repository cần không?
5. Template có nhận đúng `KeyValueAdapter` và cấu hình metadata cần thiết không?
6. `basePackages` có quét đúng repository interface và có bị một cấu hình khác quét trùng không?
7. Nếu có nhiều template, repository của từng nhóm có trỏ đúng template và adapter dự kiến không?

Một kiểm tra thực tế hữu ích là khởi động ApplicationContext trong test cấu hình. Việc khởi động thành công xác nhận Spring có thể tạo các bean và hạ tầng repository; sau đó nên kiểm tra một thao tác lưu và đọc để xác nhận repository đang dùng đúng adapter. Với Map adapter, test cần lưu ý dữ liệu thuộc bộ nhớ của adapter và không đại diện cho độ bền sau khi tiến trình kết thúc.

## 9. Ghi nhớ

- `mapKeyValueTemplate` thường là tên bean tùy chỉnh của một `KeyValueTemplate` được tạo với `MapKeyValueAdapter`; tên này không có ý nghĩa đặc biệt nếu không được đăng ký và tham chiếu.
- `keyValueTemplateRef` của `@EnableMapRepositories` chỉ định tên bean template mà nhóm repository sẽ sử dụng.
- Khi bỏ `keyValueTemplateRef`, tên mặc định được dùng là `keyValueTemplate`; tên bean phải khớp với giá trị này.
- `@Qualifier` hỗ trợ chọn bean khi inject trực tiếp, còn `@Primary` quyết định ứng viên mặc định theo kiểu. Cả hai không sửa một `keyValueTemplateRef` sai tên.
- Mỗi template gắn với adapter cụ thể. Tạo hai `MapKeyValueAdapter` riêng thường tạo hai vùng dữ liệu trong bộ nhớ độc lập.
- Khi có nhiều nhóm repository, hãy đặt tên template rõ ràng, cấu hình `keyValueTemplateRef` tương ứng và tách package scan để tránh đăng ký repository trùng lặp.

