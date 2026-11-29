# Kích hoạt Map repository bằng `@EnableMapRepositories`

Spring Data KeyValue cung cấp repository dựa trên cấu trúc dữ liệu dạng key-value. Với Map repository, ứng dụng có thể lưu và truy vấn entity trong một `Map` ngay trong tiến trình Java. Annotation `@EnableMapRepositories` kích hoạt hạ tầng repository này, tìm các repository interface trong package được chỉ định và kết nối chúng với `KeyValueTemplate`.

Cấu hình Map repository phù hợp cho ví dụ học tập, kiểm thử, cache đơn giản hoặc dữ liệu tạm thời theo vòng đời ứng dụng. Backend mặc định là `ConcurrentHashMap`, vì vậy dữ liệu nằm trong bộ nhớ của tiến trình. Nó không tự trở thành dữ liệu bền vững khi ứng dụng khởi động lại và cũng không tự chia sẻ giữa nhiều instance.

## 1. Vai trò của `@EnableMapRepositories`

`@EnableMapRepositories` nằm trong package `org.springframework.data.map.repository.config`. Đặt annotation trên một lớp cấu hình Spring để kích hoạt việc phát hiện và đăng ký các Map repository.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
public class KeyValueConfiguration {
}
```

Khi không khai báo package, Spring Data quét package chứa lớp được gắn `@EnableMapRepositories` và các package con theo quy tắc quét repository. Vì vậy, nếu `KeyValueConfiguration` nằm trong `com.example.config` còn repository nằm ở `com.example.people.repository`, cấu hình mặc định có thể không tìm thấy repository. Hãy đặt lớp cấu hình ở package cha phù hợp hoặc khai báo rõ package cần quét.

Annotation này đăng ký hạ tầng Map repository và sử dụng `KeyValueTemplate` làm lớp truy cập dữ liệu. Trong cấu hình mặc định, template được tham chiếu bằng bean name `mapKeyValueTemplate` và Map backing store dùng `ConcurrentHashMap`.

## 2. Chỉ định package chứa repository

Có ba cách thường dùng để xác định package cần quét:

| Thuộc tính | Cách dùng | Khi phù hợp |
|---|---|---|
| `value` | `@EnableMapRepositories("com.example.repository")` | Cú pháp ngắn cho một hoặc nhiều package |
| `basePackages` | `@EnableMapRepositories(basePackages = "com.example.repository")` | Muốn chỉ rõ package bằng chuỗi |
| `basePackageClasses` | `@EnableMapRepositories(basePackageClasses = PersonRepository.class)` | Muốn dùng kiểu Java để tránh sai tên package |

Ví dụ dùng `basePackageClasses`:

```java
@Configuration
@EnableMapRepositories(basePackageClasses = PersonRepository.class)
public class KeyValueConfiguration {
}
```

Package chứa `PersonRepository` sẽ được dùng làm điểm bắt đầu quét. Trong ứng dụng lớn, có thể dùng một interface hoặc lớp đánh dấu chuyên dụng trong package repository để giữ cấu hình độc lập với một repository cụ thể.

Nếu chỉ muốn quét một nhóm repository, hãy giới hạn package rõ ràng. Việc đặt phạm vi quét quá rộng có thể làm Spring phát hiện nhầm repository thuộc module hoặc loại persistence khác, dẫn đến cấu hình khó kiểm soát.

## 3. Khai báo entity được lưu trong Map

Một entity cần có thuộc tính định danh được đánh dấu bằng `@Id`. `@KeySpace` chỉ định keyspace mà entity thuộc về. Nếu không khai báo keyspace riêng, Spring Data KeyValue mặc định suy ra keyspace từ kiểu entity.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String firstName;
    private String lastName;

    public Person() {
    }

    public Person(String id, String firstName, String lastName) {
        this.id = id;
        this.firstName = firstName;
        this.lastName = lastName;
    }

    public String getId() {
        return id;
    }

    public String getFirstName() {
        return firstName;
    }

    public String getLastName() {
        return lastName;
    }

    public void setId(String id) {
        this.id = id;
    }

    public void setFirstName(String firstName) {
        this.firstName = firstName;
    }

    public void setLastName(String lastName) {
        this.lastName = lastName;
    }
}
```

Với entity trên, `people` là keyspace và giá trị của `id` là khóa định danh một bản ghi trong keyspace đó. Có thể hình dung cấu trúc logic như sau:

```text
people
  ├── p-101 -> Person(id=p-101, firstName=An, lastName=Nguyen)
  └── p-102 -> Person(id=p-102, firstName=Mai, lastName=Tran)
```

Keyspace phân tách nhóm dữ liệu. ID cần ổn định và duy nhất trong phạm vi keyspace tương ứng. Không nên dùng thuộc tính thường xuyên thay đổi như tên hoặc trạng thái làm ID.

## 4. Tạo repository interface

Map repository được xây dựng trên `KeyValueTemplate` và có thể sử dụng các abstraction repository quen thuộc của Spring Data. Ví dụ:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface PersonRepository extends CrudRepository<Person, String> {

    List<Person> findByLastName(String lastName);
}
```

Hai tham số generic của `CrudRepository` lần lượt là kiểu entity và kiểu ID. Trong ví dụ này, entity là `Person` và ID là `String`, khớp với thuộc tính `id`.

Phương thức `findByLastName` là derived query: Spring Data phân tích tên phương thức và tạo truy vấn theo thuộc tính `lastName`. Map repository sử dụng query creator và query engine mặc định để xử lý các biểu thức truy vấn, lọc và sắp xếp mà cấu hình đó hỗ trợ. Đây là cơ chế truy vấn của Spring Data KeyValue, không phải câu lệnh SQL.

Không cần gắn `@Repository` lên từng interface chỉ để kích hoạt repository. `@EnableMapRepositories` phát hiện interface phù hợp trong package đã cấu hình và đăng ký bean repository cho Spring quản lý.

## 5. Sử dụng repository trong ứng dụng

Sau khi repository được đăng ký, có thể inject nó vào service hoặc một Spring bean khác:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class PersonService {

    private final PersonRepository personRepository;

    public PersonService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    public Person create(String id, String firstName, String lastName) {
        return personRepository.save(new Person(id, firstName, lastName));
    }

    public Optional<Person> find(String id) {
        return personRepository.findById(id);
    }

    public List<Person> findByLastName(String lastName) {
        return personRepository.findByLastName(lastName);
    }

    public void delete(String id) {
        personRepository.deleteById(id);
    }
}
```

Các thao tác thường dùng gồm:

| Thao tác | API repository | Ý nghĩa |
|---|---|---|
| Lưu mới hoặc cập nhật | `save(entity)` | Lưu entity theo ID |
| Tìm theo ID | `findById(id)` | Trả về `Optional` chứa entity nếu tìm thấy |
| Liệt kê | `findAll()` | Lấy các entity của repository |
| Đếm | `count()` | Đếm số entity |
| Xóa theo ID | `deleteById(id)` | Xóa entity có ID tương ứng |
| Truy vấn theo thuộc tính | `findByLastName(value)` | Dùng derived query đã khai báo trên interface |

Với ví dụ trên, ID được truyền rõ khi tạo entity. Điều này giúp minh họa chính xác cách key được dùng để định vị dữ liệu. Nếu muốn ID được sinh tự động, cần kiểm tra cơ chế sinh ID và kiểu ID phù hợp với phiên bản Spring Data KeyValue đang sử dụng.

## 6. Tùy chỉnh Map backing store

`@EnableMapRepositories` mặc định sử dụng `ConcurrentHashMap` làm cấu trúc Map lưu trữ. Có thể chỉ định kiểu Map khác bằng thuộc tính `mapType`:

```java
import java.util.concurrent.ConcurrentHashMap;

@Configuration
@EnableMapRepositories(
    basePackageClasses = PersonRepository.class,
    mapType = ConcurrentHashMap.class
)
public class KeyValueConfiguration {
}
```

Ví dụ trên nêu rõ giá trị mặc định để làm cấu hình dễ đọc. Khi chọn một kiểu Map khác, cần cân nhắc khả năng truy cập đồng thời, cách so sánh key, hiệu năng và các yêu cầu của adapter. Kiểu Map được chọn phải đáp ứng hợp đồng mà adapter cần sử dụng.

Thuộc tính `mapType` được bỏ qua khi application context đã có một `KeyValueTemplate` phù hợp hoặc khi cấu hình `keySpaceStoreRef` để sử dụng `KeySpaceStore` riêng. Trong các trường hợp đó, backend được quyết định bởi template hoặc store đã cung cấp.

### Cung cấp `KeyValueTemplate` tường minh

Khi cần tự tạo adapter, khởi tạo store với dữ liệu có sẵn hoặc điều chỉnh cấu hình template, có thể khai báo các bean hạ tầng:

```java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
    basePackageClasses = PersonRepository.class,
    keyValueTemplateRef = "mapKeyValueTemplate"
)
public class KeyValueConfiguration {

    @Bean
    KeyValueOperations mapKeyValueTemplate() {
        return new KeyValueTemplate(mapKeyValueAdapter());
    }

    @Bean
    KeyValueAdapter mapKeyValueAdapter() {
        return new MapKeyValueAdapter(ConcurrentHashMap.class);
    }
}
```

`KeyValueAdapter` che giấu cách thao tác trên cấu trúc lưu trữ cụ thể. `KeyValueTemplate` sử dụng adapter để thực hiện các thao tác đọc, ghi và truy vấn. Repository tham chiếu đến bean `KeyValueOperations` thông qua `keyValueTemplateRef`; giá trị ở đây trùng với tên bean `mapKeyValueTemplate`.

Khi dùng cấu hình tường minh, cần bảo đảm tên bean trong `keyValueTemplateRef` khớp chính xác với bean được đăng ký. Nếu cấu hình nhiều nhóm repository dùng template khác nhau, hãy chỉ định template tương ứng cho từng nhóm để tránh kết nối nhầm backend.

### Mở rộng nơi lưu keyspace

Trong các phiên bản Spring Data KeyValue có hỗ trợ `KeySpaceStore`, `@EnableMapRepositories` có thuộc tính `keySpaceStoreRef` để tham chiếu một bean lưu trữ keyspace tùy chỉnh. `KeySpaceStore` cung cấp Map cho từng keyspace, cho phép thay đổi nơi giữ dữ liệu mà vẫn dùng cơ chế Map repository.

Đây là điểm mở rộng cho adapter hoặc cấu trúc lưu trữ riêng. Cần kiểm tra API của phiên bản đang dùng trước khi áp dụng vì thuộc tính `keySpaceStoreRef` được bổ sung ở các phiên bản mới hơn. Khi đã chỉ định store riêng, cấu hình `mapType` mặc định không còn quyết định backend.

## 7. Truy vấn và giới hạn của Map repository

Map repository hỗ trợ các truy vấn dẫn xuất từ tên phương thức. Ví dụ `findByLastName` mô tả điều kiện dựa trên thuộc tính của entity. Query engine thực hiện truy vấn trên dữ liệu của keyspace theo cơ chế của Map adapter.

Khi cần truy vấn phức tạp hơn, Spring Data KeyValue cho phép tùy chỉnh `QueryEngineFactory` và `QueryCreator` qua các thuộc tính tương ứng của `@EnableMapRepositories`. Hai thành phần phải tương thích: query engine phải xử lý được biểu thức do query creator tạo ra. Việc thay thế một thành phần riêng lẻ mà không kiểm tra hợp đồng giữa chúng có thể làm truy vấn không hoạt động.

Map repository không cung cấp đầy đủ đặc tính của một hệ quản trị cơ sở dữ liệu. Không nên giả định rằng mọi kiểu truy vấn đều có index, join, giao dịch nhiều bản ghi hoặc khả năng tối ưu hóa như cơ sở dữ liệu chuyên dụng. Khi số lượng dữ liệu tăng, truy vấn theo thuộc tính có thể phải duyệt nhiều phần tử và chi phí phụ thuộc vào query engine cùng cấu trúc Map.

## 8. Vòng đời và độ bền dữ liệu

Với cấu hình mặc định, dữ liệu được giữ trong Map nằm trong bộ nhớ của JVM. Điều này dẫn đến các đặc tính vận hành quan trọng:

- Dữ liệu thường mất khi tiến trình dừng hoặc khởi động lại.
- Mỗi instance ứng dụng có vùng Map riêng; các instance không tự đồng bộ dữ liệu với nhau.
- `ConcurrentHashMap` hỗ trợ truy cập đồng thời ở mức cấu trúc Map, nhưng điều đó không tự biến chuỗi thao tác đọc–sửa–ghi một entity thành giao dịch nguyên tử.
- Dữ liệu không tự có sao lưu, phục hồi sau sự cố hoặc lưu trữ bền vững.
- Việc xóa dữ liệu hoặc khởi tạo lại context cần được xem xét theo vòng đời của ứng dụng và các bean store.

Vì vậy, Map repository hữu ích cho kiểm thử, demo, cache tạm thời hoặc dữ liệu có thể tạo lại. Không nên dùng cấu hình mặc định này làm nguồn dữ liệu duy nhất cho thông tin nghiệp vụ cần tồn tại lâu dài. Khi cần độ bền, chia sẻ giữa nhiều instance, giao dịch hoặc khả năng phục hồi, hãy chọn backend đáp ứng các yêu cầu đó và dùng adapter tương ứng.

## 9. Lỗi cấu hình thường gặp

**Repository không được phát hiện.** Kiểm tra package của interface và phạm vi quét trong `@EnableMapRepositories`. Nếu lớp cấu hình nằm ngoài package repository, khai báo `basePackages` hoặc `basePackageClasses`.

**Không tìm thấy `KeyValueOperations` hoặc template.** Nếu tự cấu hình template, kiểm tra bean có được đăng ký và tên bean có khớp với `keyValueTemplateRef` hay không. Khi dùng mặc định, tránh khai báo tham chiếu đến một bean name không tồn tại.

**Sai kiểu ID.** Kiểu thứ hai của `CrudRepository<Person, String>` phải khớp với kiểu thuộc tính được đánh dấu `@Id`. Kiểm tra cả giá trị ID khi gọi `findById`, `save` và `deleteById`.

**Derived query không khớp thuộc tính.** Tên thuộc tính trong phương thức truy vấn phải khớp với mô hình entity, ví dụ `findByLastName` tương ứng với `lastName`. Tên phương thức hợp lệ về cú pháp Java chưa chắc đã chỉ đúng property của entity.

**Dữ liệu biến mất sau khi khởi động lại.** Đây là đặc tính của Map lưu trong bộ nhớ. Hãy xác định liệu dữ liệu có thể được tạo lại hay cần chuyển sang backend bền vững.

**Nhiều instance thấy dữ liệu khác nhau.** Mỗi tiến trình có Map riêng. Muốn chia sẻ trạng thái, cần dùng kho lưu trữ dùng chung thay vì Map cục bộ mặc định.

## 10. Checklist cấu hình

Trước khi dùng Map repository, hãy xác nhận:

1. Module có dependency Spring Data KeyValue tương thích với phiên bản Spring Data của ứng dụng.
2. Lớp cấu hình có `@EnableMapRepositories`.
3. Package chứa repository nằm trong phạm vi quét.
4. Entity có `@Id` với kiểu dữ liệu phù hợp; keyspace được khai báo rõ nếu cần tên riêng.
5. Repository interface kế thừa abstraction phù hợp và khai báo đúng kiểu ID.
6. Tên template được tham chiếu đúng nếu có cấu hình `KeyValueTemplate` riêng.
7. Các query method tham chiếu đúng property của entity.
8. Đội phát triển hiểu dữ liệu Map mặc định chỉ tồn tại trong bộ nhớ của tiến trình.

## Tài liệu tham khảo

- [Map Repositories — Spring Data KeyValue Reference](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
- [Template API — Spring Data KeyValue Reference](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [EnableMapRepositories — Spring Data KeyValue API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/repository/config/EnableMapRepositories.html)
