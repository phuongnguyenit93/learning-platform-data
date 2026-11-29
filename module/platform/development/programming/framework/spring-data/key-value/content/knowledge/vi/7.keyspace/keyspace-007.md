# Tạo annotation kết hợp với @KeySpace, @Persistent và @AliasFor

Trong Spring Data KeyValue, keyspace xác định nhóm logic chứa các entity cùng loại hoặc cùng mục đích. Thông thường, một lớp entity khai báo keyspace bằng annotation `@KeySpace`:

```java
@KeySpace("customers")
public class Customer {
    // ...
}
```

Khi nhiều entity cần tuân theo cùng một quy ước, việc lặp lại tên keyspace trên từng lớp có thể gây sai khác và khó bảo trì. Spring hỗ trợ tạo **composed annotation** (annotation tổng hợp) để đóng gói metadata dùng chung. Ta có thể tạo annotation miền nghiệp vụ như `@CustomerKeyspace` hoặc `@DomainKeyspace` bằng cách kết hợp `@KeySpace`, `@Persistent` và `@AliasFor`.

Cần hiểu vai trò của từng annotation:

- `@Persistent` là metadata của Spring Data Commons cho biết một kiểu được xem là persistent entity.
- `@KeySpace` là annotation của Spring Data KeyValue để khai báo tên keyspace cho entity. Annotation này được xây dựng trên metadata persistent của Spring Data.
- `@AliasFor` của Spring Framework liên kết một thuộc tính trong annotation tùy chỉnh với thuộc tính của annotation meta (annotation được đặt trên annotation tùy chỉnh), giúp người dùng đặt giá trị từ annotation ngoài.

Một composed annotation đúng cách giúp mã entity ngắn gọn, thống nhất và vẫn để Spring Data đọc được metadata keyspace.

## 1. Phân biệt @Persistent, @KeySpace và @AliasFor

### 1.1. @Persistent: metadata nhận diện entity

`@Persistent` thuộc package `org.springframework.data.annotation`. Đây là metadata chung trong Spring Data, dùng để đánh dấu kiểu dữ liệu được xem là persistent entity và tham gia vào hệ thống mapping.

`@Persistent` không tự chọn database, không tạo bảng và cũng không lưu dữ liệu. Nó cung cấp metadata cho mapping infrastructure. Cách metadata đó được diễn giải tiếp phụ thuộc module Spring Data và store đang sử dụng.

### 1.2. @KeySpace: metadata nhóm dữ liệu của KeyValue

`@KeySpace` thuộc package `org.springframework.data.keyvalue.annotation`. Annotation này gắn một tên keyspace với entity. Ví dụ:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
}
```

Ở ví dụ trên, `customers` là keyspace và `id` là định danh của từng entity. Có thể xem cặp keyspace và ID là định danh logic của bản ghi:

```text
("customers", "cus-001")
("customers", "cus-002")
("orders",    "cus-001")
```

Hai entity ở hai keyspace khác nhau có thể dùng cùng giá trị ID mà vẫn thuộc hai nhóm logic khác nhau. Keyspace không phải ID và không phải cơ chế sinh ID.

`@KeySpace` được meta-annotate bằng `@Persistent`. Do đó, khi Spring Data đọc metadata của entity có `@KeySpace`, nó cũng nhận được thông tin persistent tương ứng. Giá trị keyspace được nối với metadata persistent thông qua cơ chế alias của annotation.

### 1.3. @AliasFor: nối thuộc tính của annotation tổng hợp

`@AliasFor` thuộc package `org.springframework.core.annotation`. Nó khai báo rằng một thuộc tính của annotation có quan hệ alias với thuộc tính khác.

Khi tạo composed annotation, ta thường cần một thuộc tính công khai để người dùng chỉ định tên keyspace. Thuộc tính đó phải được ánh xạ tới `KeySpace.value`:

```java
@AliasFor(annotation = KeySpace.class, attribute = "value")
String value() default "";
```

Khi người dùng viết `@DomainKeyspace("customers")`, Spring có thể hợp nhất metadata và diễn giải giá trị `customers` như giá trị của thuộc tính `value` trên `@KeySpace`. Từ đó metadata persistent/keyspace được đọc nhất quán.

## 2. Tạo composed annotation có thể cấu hình keyspace

Ví dụ dưới đây tạo annotation `@DomainKeyspace` để các entity khai báo keyspace bằng tên thuộc tính miền nghiệp vụ:

```java
package com.example.keyvalue.annotation;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.core.annotation.AliasFor;
import org.springframework.data.keyvalue.annotation.KeySpace;

@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@KeySpace
public @interface DomainKeyspace {

    @AliasFor(annotation = KeySpace.class, attribute = "value")
    String value() default "";
}
```

Các thành phần quan trọng:

| Thành phần | Ý nghĩa |
|---|---|
| `@Target(ElementType.TYPE)` | Chỉ cho phép đặt annotation trên kiểu entity (class, interface hoặc kiểu phù hợp với target của Java) |
| `@Retention(RetentionPolicy.RUNTIME)` | Giữ annotation khi chạy để Spring có thể đọc metadata bằng reflection |
| `@Documented` | Đưa annotation vào tài liệu Javadoc của kiểu được đánh dấu |
| `@KeySpace` | Kế thừa metadata keyspace và persistent của Spring Data |
| `@AliasFor(...)` | Nối thuộc tính `DomainKeyspace.value` với `KeySpace.value` |

Có thể dùng annotation mới trên entity:

```java
package com.example.keyvalue.customer;

import org.springframework.data.annotation.Id;
import com.example.keyvalue.annotation.DomainKeyspace;

@DomainKeyspace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String email;

    protected Customer() {
    }

    public Customer(String id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

Lớp `Customer` không cần lặp lại `@KeySpace("customers")`. `@DomainKeyspace` cung cấp metadata đó thông qua `@KeySpace` và alias đã khai báo.

Nếu một entity khác dùng keyspace `orders`, cùng annotation vẫn có thể tái sử dụng:

```java
@DomainKeyspace("orders")
public class Order {
    // ID và các thuộc tính của đơn hàng
}
```

Cách này phù hợp khi các entity thuộc cùng một quy ước annotation nhưng mỗi loại vẫn cần một keyspace riêng.

## 3. Đặt tên thuộc tính rõ nghĩa thay vì dùng value()

Annotation tùy chỉnh không bắt buộc phải dùng thuộc tính `value`. Ta có thể đặt tên `keyspace` để mã nguồn dễ đọc hơn:

```java
package com.example.keyvalue.annotation;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.core.annotation.AliasFor;
import org.springframework.data.keyvalue.annotation.KeySpace;

@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@KeySpace
public @interface StoreInKeyspace {

    @AliasFor(annotation = KeySpace.class, attribute = "value")
    String keyspace() default "";
}
```

Sử dụng:

```java
@StoreInKeyspace(keyspace = "customers")
public class Customer {
    // ...
}
```

Lúc này người đọc thấy rõ giá trị đang cấu hình là tên keyspace. Thuộc tính `keyspace` vẫn phải có kiểu và giá trị mặc định tương thích với thuộc tính meta mà nó alias.

Chỉ nên chọn một cách đặt tên nhất quán trong dự án. Nếu annotation chủ yếu dùng cho entity, `@DomainKeyspace("customers")` ngắn gọn; nếu có nhiều thuộc tính cấu hình, `keyspace = "customers"` thường dễ đọc hơn.

## 4. Mối quan hệ alias giữa ba annotation

Có thể mô tả chuỗi metadata như sau:

```mermaid
flowchart TD
    A["@DomainKeyspace(value = 'customers')"]
    B["@KeySpace(value = 'customers')"]
    C["@Persistent(value = 'customers')"]
    D["Spring Data mapping metadata"]
    E["Entity thuộc keyspace customers"]

    A -->|"@AliasFor"| B
    B -->|"alias metadata"| C
    C --> D
    D --> E
```

Đây là cách nhìn ở mức metadata đã hợp nhất. Annotation tùy chỉnh alias tới `KeySpace.value`; `@KeySpace` tiếp tục cung cấp quan hệ metadata persistent. Ứng dụng không cần tự đọc annotation bằng reflection để gán tên keyspace nếu đang dùng mapping infrastructure tương ứng của Spring Data.

Điểm cần nhớ là `@AliasFor` không tự tạo quan hệ giữa mọi annotation có tên thuộc tính giống nhau. Phải khai báo rõ annotation meta đích và thuộc tính đích. Nếu chỉ viết `String value()` trong annotation tùy chỉnh mà không có alias, giá trị đó chỉ thuộc annotation tùy chỉnh; Spring không tự suy ra nó là `KeySpace.value`.

## 5. Có cần đặt @Persistent trực tiếp trên annotation tùy chỉnh không?

Trong trường hợp annotation tùy chỉnh được meta-annotate bằng `@KeySpace`, thông thường không cần đặt thêm `@Persistent` trực tiếp. `@KeySpace` đã mang metadata persistent của Spring Data.

Ví dụ nên dùng:

```java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@KeySpace
public @interface DomainKeyspace {
    @AliasFor(annotation = KeySpace.class, attribute = "value")
    String value() default "";
}
```

Việc thêm đồng thời cả `@Persistent` và `@KeySpace` vào cùng annotation có thể tạo nhiều đường metadata tới cùng một loại annotation. Nó không cần thiết cho mục tiêu khai báo keyspace và có thể làm người đọc khó xác định nguồn giá trị được sử dụng.

Nếu mục tiêu chỉ là đánh dấu một kiểu persistent theo metadata chung mà không khai báo keyspace, có thể tạo annotation tổng hợp trên `@Persistent` riêng. Tuy nhiên, annotation đó không thay thế `@KeySpace` khi ứng dụng cần tên keyspace của Spring Data KeyValue.

## 6. Dùng composed annotation cố định một keyspace

Một số miền nghiệp vụ có keyspace cố định. Khi đó, không cần công khai thuộc tính alias. Có thể tạo annotation chuyên biệt:

```java
package com.example.keyvalue.annotation;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.data.keyvalue.annotation.KeySpace;

@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@KeySpace("customers")
public @interface CustomerEntity {
}
```

Entity sử dụng annotation:

```java
@CustomerEntity
public class Customer {
    // ...
}
```

Với cách này, keyspace luôn là `customers`. Không cần `@AliasFor` vì người dùng không được thay đổi giá trị đó. Đây là lựa chọn tốt khi muốn tạo stereotype annotation cố định cho một loại entity.

So sánh hai cách:

| Cách tạo | Có thuộc tính alias? | Khi nào phù hợp? |
|---|---:|---|
| `@DomainKeyspace("customers")` | Có | Nhiều entity dùng cùng một annotation nhưng có keyspace khác nhau |
| `@CustomerEntity` | Không | Keyspace được cố định theo loại entity |

Không nên tạo một annotation cố định cho từng entity nếu tên keyspace có thể thay đổi thường xuyên hoặc có nhiều kiểu entity. Khi đó một annotation tổng quát có alias sẽ dễ mở rộng hơn.

## 7. Sử dụng entity với KeyValueRepository

Composed annotation chỉ khai báo metadata cho entity. Để thao tác dữ liệu bằng repository, vẫn cần bật hạ tầng repository phù hợp. Với Map repositories, cấu hình có thể như sau:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.keyvalue")
public class KeyValueConfiguration {
}
```

Repository:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Service sử dụng repository:

```java
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer create(String name, String email) {
        Customer customer = new Customer(
                UUID.randomUUID().toString(),
                name,
                email
        );

        return repository.save(customer);
    }
}
```

Luồng xử lý:

1. Spring quét repository trong package được cấu hình.
2. Mapping infrastructure đọc metadata của `Customer`.
3. `@DomainKeyspace` được hợp nhất với `@KeySpace` và `@Persistent`.
4. Tên keyspace `customers` được dùng khi adapter tổ chức entity.
5. ID của entity xác định bản ghi bên trong keyspace đó.

Tên keyspace là metadata logic. Với Map adapter, dữ liệu được giữ trong cấu trúc Map trong bộ nhớ của JVM. Composed annotation không tạo database, không tạo bảng vật lý, không tự sinh ID và không làm dữ liệu bền vững sau khi tiến trình dừng.

## 8. Đọc metadata đã hợp nhất trong kiểm thử

Khi phát triển annotation tổng hợp, nên kiểm tra Spring có nhìn thấy giá trị keyspace mong muốn hay không. Có thể dùng API merged annotation của Spring Framework để kiểm tra metadata:

```java
import org.junit.jupiter.api.Test;
import org.springframework.core.annotation.MergedAnnotation;
import org.springframework.core.annotation.MergedAnnotations;
import org.springframework.data.keyvalue.annotation.KeySpace;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DomainKeyspaceAnnotationTest {

    @Test
    void exposesKeySpaceMetadata() {
        MergedAnnotation<KeySpace> annotation =
                MergedAnnotations.from(Customer.class)
                        .get(KeySpace.class);

        assertEquals("customers", annotation.getString("value"));
    }
}
```

Kiểm thử này xác nhận `Customer` có metadata `KeySpace` với giá trị `customers` thông qua composed annotation. Nó kiểm tra đúng điều cần thiết ở tầng annotation, độc lập với việc lưu dữ liệu.

Nếu dùng một phiên bản Spring Framework cũ hơn hoặc API merged annotation có khác biệt, hãy dùng API kiểm tra metadata được hỗ trợ ở phiên bản đó. Dự án nên quản lý phiên bản Spring Framework và Spring Data theo cùng ma trận tương thích.

Ngoài kiểm tra metadata, nên có kiểm thử repository lưu rồi đọc lại entity để xác nhận toàn bộ mapping và adapter hoạt động cùng nhau. Kiểm thử annotation không thay thế kiểm thử lưu trữ.

## 9. Quy tắc và giới hạn của @AliasFor

Khi khai báo alias giữa annotation tùy chỉnh và meta-annotation, cần tuân thủ các điều kiện sau:

- Thuộc tính alias phải có kiểu trả về tương thích với thuộc tính đích. Ví dụ `String` alias với `String`.
- Giá trị mặc định của hai thuộc tính cần tương thích theo quy tắc của Spring `@AliasFor`.
- Tên annotation đích phải đúng với annotation meta mà composed annotation đang sử dụng.
- Tên thuộc tính đích phải tồn tại trên annotation meta.
- Annotation tùy chỉnh cần được giữ ở runtime để Spring đọc metadata.
- Nên giữ cấu trúc meta-annotation đơn giản, tránh nhiều lớp alias không cần thiết.

Ví dụ lỗi: alias nhầm annotation đích:

```java
@AliasFor(annotation = Persistent.class, attribute = "keyspace")
String value() default "";
```

Nếu `Persistent` không có thuộc tính `keyspace`, cấu hình alias sẽ không hợp lệ. Trong ví dụ `@DomainKeyspace`, thuộc tính đích đúng là `KeySpace.value`.

Một lỗi khác là dùng thuộc tính `String keyspace()` nhưng lại ghi `@AliasFor(annotation = KeySpace.class, attribute = "name")` trong khi `KeySpace` không khai báo `name`. Spring có thể phát hiện lỗi khi phân tích annotation metadata; cần đọc đầy đủ nguyên nhân gốc thay vì chỉ đổi tên thuộc tính tùy ý.

Nếu một composed annotation có nhiều thuộc tính alias tới cùng một meta-annotation, hãy thiết kế quan hệ alias theo quy tắc Spring và tránh để nhiều thuộc tính cùng điều khiển một giá trị nếu không có lý do rõ ràng.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `@Persistent` tự tạo keyspace | `@Persistent` đánh dấu metadata persistent; `@KeySpace` cung cấp metadata keyspace |
| Chỉ đặt thuộc tính `value` là Spring tự hiểu keyspace | Phải dùng `@AliasFor` để nối thuộc tính của composed annotation với meta-annotation |
| `@AliasFor` tạo ra database hoặc bảng | Nó chỉ mô tả quan hệ alias giữa các thuộc tính annotation |
| Composed annotation tự bật repository | Vẫn cần cấu hình repository hoặc template tương ứng |
| `@KeySpace` sinh ID | ID cần được cấp theo cơ chế phù hợp; `@Id` chỉ đánh dấu trường định danh |
| Keyspace là tên bảng vật lý | Keyspace là nhóm logic; adapter/backend quyết định cách biểu diễn |
| Dùng Map adapter thì dữ liệu tự bền vững | Map adapter lưu trong bộ nhớ JVM và dữ liệu mất khi tiến trình kết thúc |

## 11. Khi nào nên tạo composed annotation?

Nên tạo composed annotation khi:

- Nhiều entity cần tuân theo cùng quy ước metadata.
- Tên keyspace cần được cấu hình ở một vị trí rõ ràng.
- Dự án muốn dùng thuật ngữ miền nghiệp vụ thay cho annotation hạ tầng ở mọi entity.
- Cần chuẩn hóa cách đánh dấu entity trong nhiều package hoặc module.
- Muốn thay đổi cách biểu diễn metadata ở một nơi mà không sửa từng entity.

Không cần tạo composed annotation nếu dự án chỉ có một hoặc hai entity và `@KeySpace` trực tiếp đã đủ rõ. Annotation tổng hợp cũng không nên che giấu các quy tắc quan trọng khiến người đọc khó hiểu entity được lưu ở đâu.

Một quy ước dễ duy trì là dùng `@DomainKeyspace` cho keyspace có thể cấu hình, dùng annotation chuyên biệt như `@CustomerEntity` khi keyspace cố định, và chỉ dùng `@AliasFor` ở những thuộc tính thật sự cần ánh xạ tới metadata meta.

## 12. Checklist triển khai

Trước khi đưa annotation tùy chỉnh vào dự án, hãy xác nhận:

1. Annotation được đặt trong package dùng chung và có tên phản ánh đúng ý nghĩa.
2. `@Retention(RetentionPolicy.RUNTIME)` được khai báo.
3. `@Target(ElementType.TYPE)` phù hợp với nơi entity sẽ sử dụng.
4. Annotation tùy chỉnh được meta-annotate bằng `@KeySpace`.
5. Thuộc tính cấu hình được alias chính xác tới `KeySpace.value`.
6. Không thêm `@Persistent` lặp lại nếu `@KeySpace` đã cung cấp metadata persistent.
7. Kiểm thử merged annotation xác nhận đúng giá trị keyspace.
8. Kiểm thử repository xác nhận mapping và adapter lưu/đọc entity đúng.
9. Đã xác định adapter thực tế và hiểu nơi dữ liệu được lưu.
10. Đã kiểm tra tương thích phiên bản Spring Framework và Spring Data.

Composed annotation giúp chuẩn hóa metadata của entity và giảm lặp lại trong mã nguồn. Khi kết hợp `@KeySpace`, `@Persistent` và `@AliasFor` đúng cách, ứng dụng có thể đặt tên keyspace theo ngôn ngữ miền nghiệp vụ mà vẫn giữ được khả năng nhận diện entity của Spring Data. Hãy kiểm tra metadata đã hợp nhất và hành vi repository để bảo đảm annotation mới thực sự được mapping infrastructure sử dụng.
