# Spring Data KeyValue là gì và giải quyết vấn đề nào

## Bối cảnh

`SPRING_DATA_KEY_VALUE` giới thiệu cách Spring Data hỗ trợ ứng dụng làm việc với dữ liệu dạng khóa–giá trị. Module tập trung vào entity, keyspace, `KeyValueTemplate` và repository, đồng thời giúp người học hiểu cách lưu trữ trong `Map`, truy vấn, mở rộng adapter, quản lý vòng đời và giới hạn độ bền của dữ liệu trong bộ nhớ.

Khi ứng dụng cần lưu một đối tượng theo mã định danh, cách làm trực tiếp thường là tự quản lý một cấu trúc `Map`, tự viết các thao tác thêm, tìm, cập nhật, xóa và tự quyết định cách nhóm dữ liệu. Cách này có thể phù hợp với một đoạn mã nhỏ, nhưng nhanh chóng trở nên khó duy trì khi nhiều thành phần cùng truy cập dữ liệu, khi cần ánh xạ đối tượng miền hoặc khi muốn thay đổi cách lưu trữ.

Spring Data KeyValue cung cấp một lớp trừu tượng để tổ chức những thao tác đó theo mô hình quen thuộc của Spring Data. Ứng dụng làm việc với entity và các API truy cập thống nhất; adapter chịu trách nhiệm kết nối với cấu trúc key–value cụ thể ở bên dưới.

## Spring Data KeyValue là gì?

Spring Data KeyValue là hạ tầng truy cập dữ liệu của Spring Data dành cho các cấu trúc lưu trữ ánh xạ khóa với giá trị. Nó cung cấp các API mức thấp và mức cao để lưu, đọc, cập nhật, xóa và truy vấn đối tượng mà không buộc phần nghiệp vụ phải phụ thuộc trực tiếp vào cách một cấu trúc lưu trữ được cài đặt.

Có thể hiểu mô hình này qua ba thành phần dữ liệu:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Keyspace | Không gian logic dùng để nhóm các phần tử cùng loại hoặc cùng mục đích | `customers` |
| Key | Định danh duy nhất của một phần tử trong keyspace | `customer-42` |
| Value | Đối tượng hoặc giá trị được lưu dưới key đó | Một đối tượng `Customer` |

Một bản ghi vì thế có thể được hình dung như `customers` → `customer-42` → đối tượng khách hàng. Keyspace có vai trò phân vùng logic tương tự collection trong một số hệ quản trị tài liệu hoặc bảng trong cơ sở dữ liệu quan hệ, nhưng không nên đồng nhất các mô hình này: keyspace của Spring Data KeyValue là khái niệm do tầng ánh xạ và adapter quản lý.

Nếu entity không khai báo keyspace riêng, Spring Data KeyValue mặc định suy ra keyspace từ kiểu entity. Có thể chỉ định tên tường minh bằng `@KeySpace`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private String displayName;

    // Constructor, getter và setter được lược bớt.
}
```

`@Id` đánh dấu thuộc tính định danh của entity. `@KeySpace` xác định nơi các entity thuộc kiểu này được nhóm lại. Tên keyspace là một phần của mô hình lưu trữ, vì vậy cần chọn tên ổn định và có ý nghĩa với miền nghiệp vụ.

## Vấn đề mà Spring Data KeyValue giải quyết

### Giảm mã truy cập dữ liệu lặp lại

Nếu không có lớp truy cập chung, mỗi thành phần có thể tự viết `map.put`, `map.get`, kiểm tra sự tồn tại, duyệt phần tử và xử lý xóa. Khi cách lưu trữ thay đổi, các đoạn mã đó cũng phải thay đổi theo.

Spring Data KeyValue gom những thao tác phổ biến vào `KeyValueOperations` và triển khai cơ bản qua `KeyValueTemplate`. Ứng dụng có thể gọi các thao tác như `insert`, `update`, `findById`, `findAll`, `find` và `delete` thay vì tự thao tác với cấu trúc dữ liệu bên dưới.

### Tách mô hình nghiệp vụ khỏi cấu trúc lưu trữ

Entity mô tả dữ liệu của ứng dụng; adapter chuyển các yêu cầu truy cập thành thao tác trên cấu trúc key–value cụ thể. Nhờ ranh giới này, phần nghiệp vụ không cần biết dữ liệu được giữ trong `ConcurrentHashMap`, một `Map` khác hay một cấu trúc lưu trữ được tích hợp qua adapter riêng.

Ranh giới này cũng tạo điểm mở rộng. Khi một kiểu lưu trữ có cách tổ chức key, value hoặc truy vấn riêng, adapter và query engine có thể cung cấp phần tích hợp tương ứng. Khả năng thay thế thực tế vẫn phụ thuộc vào những chức năng mà adapter mới hỗ trợ; không nên giả định mọi backend có cùng hiệu năng hoặc ngữ nghĩa.

### Cung cấp cách truy cập thống nhất bằng template và repository

Spring Data KeyValue hỗ trợ hai phong cách chính:

- **Template** phù hợp khi mã ứng dụng cần điều khiển trực tiếp từng thao tác. `KeyValueTemplate` triển khai `KeyValueOperations` và làm việc thông qua một `KeyValueAdapter`.
- **Repository** phù hợp khi muốn mô tả thao tác dữ liệu bằng interface. Spring Data tạo phần triển khai repository và có thể phân tích tên phương thức để tạo truy vấn theo thuộc tính.

Hai phong cách cùng dựa trên hạ tầng ánh xạ và adapter. Chọn template hay repository chủ yếu là quyết định về cách tổ chức mã truy cập dữ liệu.

## Các thành phần chính và cách chúng phối hợp

```mermaid
flowchart TD
    A[Ứng dụng / dịch vụ nghiệp vụ] --> B[Repository hoặc KeyValueOperations]
    B --> C[KeyValueTemplate]
    C --> D[Mapping Context]
    C --> E[KeyValueAdapter]
    E --> F[Cấu trúc Map trong bộ nhớ]
    E --> G[Adapter cho cấu trúc key-value khác]
```

Các thành phần có trách nhiệm riêng:

| Thành phần | Trách nhiệm |
| --- | --- |
| Entity | Biểu diễn dữ liệu miền nghiệp vụ; có thuộc tính định danh và có thể khai báo keyspace. |
| Mapping context | Cung cấp metadata về entity và thuộc tính để tầng truy cập hiểu cách ánh xạ dữ liệu. |
| `KeyValueAdapter` | Che giấu API lưu trữ cụ thể và thực hiện các thao tác trên keyspace, key và value. |
| `KeyValueTemplate` | Cung cấp API thao tác dữ liệu mức cao thông qua `KeyValueOperations`. |
| Repository | Cung cấp API theo kiểu miền nghiệp vụ, chẳng hạn `save`, `findById`, `delete` và các phương thức truy vấn. |
| Query engine | Diễn giải điều kiện truy vấn và sắp xếp theo khả năng của adapter được cấu hình. |

Luồng đọc một entity theo ID thường diễn ra như sau: ứng dụng gọi repository hoặc template; tầng truy cập xác định kiểu entity và keyspace; mapping context cung cấp metadata; adapter tìm key trong cấu trúc lưu trữ và trả về value; Spring Data chuyển kết quả thành entity để ứng dụng sử dụng.

Luồng ghi diễn ra theo chiều ngược lại: Spring Data nhận entity, xác định định danh và keyspace, sau đó yêu cầu adapter lưu value vào vị trí tương ứng. Chi tiết cấp phát ID, cập nhật và xử lý truy vấn có thể phụ thuộc vào mapping, cấu hình và adapter.

## Làm việc với KeyValueTemplate

`KeyValueTemplate` là lựa chọn trực tiếp khi muốn thao tác với dữ liệu mà không cần khai báo repository interface. Ví dụ sau minh họa việc cấu hình một template dùng adapter dựa trên `Map`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
class KeyValueConfiguration {

    @Bean
    KeyValueOperations mapKeyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Sau khi được inject, template có thể được dùng để thao tác với entity:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
class CustomerStore {

    private final KeyValueOperations keyValues;

    CustomerStore(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    Customer save(Customer customer) {
        return keyValues.insert(customer.getId(), customer);
    }

    Customer find(String id) {
        return keyValues.findById(id, Customer.class).orElse(null);
    }

    void delete(String id) {
        keyValues.delete(id, Customer.class);
    }
}
```

Ví dụ giả định `Customer` có getter `getId()` và ID đã được cấp trước khi lưu. `findById` trả về `Optional`, nên trong ứng dụng thực tế nên giữ kiểu trả về đó hoặc chuyển trường hợp không tìm thấy thành kết quả nghiệp vụ phù hợp thay vì luôn trả `null`.

Template hữu ích khi cần kết hợp nhiều thao tác trong một service, dùng truy vấn động hoặc tận dụng API truy cập cụ thể. Đổi lại, service phải chủ động định nghĩa các phương thức nghiệp vụ và xử lý kết quả.

## Làm việc với repository

Repository giảm phần mã truy cập lặp lại bằng cách khai báo interface. Với Map Repositories, có thể bật cấu hình bằng `@EnableMapRepositories` và định nghĩa repository cho entity:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    List<Customer> findByEmail(String email);
}
```

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
class RepositoryConfiguration {
}
```

Spring Data tạo implementation cho các thao tác CRUD được kế thừa. Phương thức `findByEmail` là ví dụ về truy vấn suy ra từ tên phương thức: phần `findBy` cho biết thao tác tìm kiếm, còn `Email` chỉ thuộc tính cần so khớp.

Repository giúp API của tầng nghiệp vụ thể hiện ý định rõ ràng, chẳng hạn `customerRepository.findByEmail(email)`. Tuy vậy, khả năng truy vấn và sắp xếp phụ thuộc query creator, query engine và adapter. Một phương thức có thể được phân tích thành truy vấn không có nghĩa mọi backend đều thực hiện nó với cùng chi phí hoặc cùng khả năng tối ưu.

## Truy vấn và sắp xếp

Tra cứu theo key thường là thao tác tự nhiên của mô hình key–value. Truy vấn theo thuộc tính của value cần cơ chế bổ sung. Spring Data KeyValue sử dụng query engine để xử lý điều kiện; Map adapter mặc định có thể dùng Spring Expression Language (SpEL) để đánh giá truy vấn và sắp xếp.

Ví dụ truy vấn trực tiếp bằng template:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
        new KeyValueQuery<>("email == 'linh@example.com'");

Iterable<Customer> customers = keyValues.find(query, Customer.class);

Iterable<Customer> ordered =
        keyValues.findAll(Sort.by("displayName"), Customer.class);
```

Với SpEL, các thuộc tính được truy vấn hoặc sắp xếp cần có accessor phù hợp, thường là getter và setter theo yêu cầu của cơ chế ánh xạ.

Khi dữ liệu tăng lên, cần kiểm tra cách query engine thực thi điều kiện. Một phép lọc trên các value trong `Map` có thể phải duyệt nhiều phần tử; nó không tự động trở thành truy vấn chỉ mục như trong một hệ quản trị cơ sở dữ liệu chuyên dụng. Nếu ứng dụng cần truy vấn phức tạp hoặc khối lượng lớn, hãy đánh giá khả năng truy vấn gốc của backend và adapter.

## Map adapter và giới hạn của dữ liệu trong bộ nhớ

`MapKeyValueAdapter` là adapter cho cấu trúc `Map`. Cấu hình cơ bản dùng `ConcurrentHashMap` làm nơi lưu trữ; cũng có thể chỉ định kiểu `Map` khác hoặc cung cấp một store phù hợp. Đây là cách thuận tiện để học mô hình, thử nghiệm logic repository và chạy các trường hợp không cần một dịch vụ lưu trữ riêng.

Tuy nhiên, dữ liệu trong một `Map` nằm trong bộ nhớ của tiến trình. Khi ứng dụng dừng hoặc khởi động lại, dữ liệu thường không còn, trừ khi ứng dụng chủ động nạp và ghi dữ liệu ra một nơi lưu trữ bền vững khác. Việc dùng `ConcurrentHashMap` giúp các thao tác trên cấu trúc map có đặc tính đồng thời nhất định; nó không tự cung cấp khả năng lưu bền, giao dịch nhiều thao tác, sao lưu hay đồng bộ giữa nhiều instance ứng dụng.

| Nhu cầu | Map adapter trong bộ nhớ | Điều cần cân nhắc |
| --- | --- | --- |
| Demo và học API | Phù hợp | Dễ cấu hình, ít phụ thuộc hạ tầng. |
| Kiểm thử logic truy cập dữ liệu | Có thể phù hợp | Cần làm rõ dữ liệu kiểm thử được khởi tạo và dọn dẹp thế nào. |
| Cache hoặc dữ liệu tạm trong một tiến trình | Có thể phù hợp | Cần tự thiết kế giới hạn dung lượng, thời hạn sống và hành vi khi khởi động lại. |
| Dữ liệu nghiệp vụ cần tồn tại sau restart | Không đủ nếu chỉ dùng Map trong bộ nhớ | Cần backend có lưu trữ bền vững và adapter tương ứng. |
| Nhiều instance cần chia sẻ dữ liệu | Không đáp ứng khi mỗi instance giữ Map riêng | Cần một kho lưu trữ dùng chung cùng cơ chế nhất quán phù hợp. |

Không nên chọn Map adapter cho dữ liệu quan trọng chỉ vì API repository trông giống một kho dữ liệu thật. Repository chuẩn hóa cách gọi; nó không tự thay đổi đặc tính lưu trữ của adapter.

## Khi nào nên dùng Spring Data KeyValue?

Spring Data KeyValue phù hợp khi bài toán có thể mô hình hóa tự nhiên thành các nhóm keyspace và những value được truy cập bằng định danh. Nó hữu ích khi muốn dùng programming model của Spring Data cho cấu trúc key–value, muốn giảm mã CRUD lặp lại hoặc cần một adapter riêng để tích hợp cấu trúc lưu trữ.

Một số tình huống có thể cân nhắc:

- Dữ liệu tra cứu nhỏ, có cấu trúc đơn giản và thường được lấy theo ID.
- Trạng thái tạm hoặc dữ liệu hỗ trợ một luồng xử lý trong phạm vi một tiến trình.
- Prototype cần thử nghiệm entity, keyspace, template và repository trước khi tích hợp backend thực tế.
- Hệ thống có một cấu trúc key–value riêng và muốn bọc nó bằng adapter để dùng chung mô hình Spring Data.

Nên xem xét giải pháp khác hoặc đánh giá backend kỹ hơn khi nghiệp vụ cần join nhiều thực thể, truy vấn quan hệ phong phú, giao dịch phức tạp, khả năng phục hồi dữ liệu, sao chép hoặc tính nhất quán phân tán. Spring Data KeyValue không biến một cấu trúc `Map` thành cơ sở dữ liệu quan hệ hay một hệ thống lưu trữ phân tán.

## Phân biệt các khái niệm dễ nhầm

| Khái niệm | Vai trò | Điều không nên nhầm lẫn |
| --- | --- | --- |
| Spring Data KeyValue | Hạ tầng và abstraction cho truy cập dữ liệu key–value | Không phải một máy chủ cơ sở dữ liệu độc lập. |
| `KeyValueTemplate` | API thao tác dữ liệu ở mức template | Không phải nơi tự quyết định dữ liệu được lưu bền hay lưu ở đâu. |
| `KeyValueAdapter` | Cầu nối tới cấu trúc lưu trữ cụ thể | Không bảo đảm mọi adapter có cùng tính năng. |
| `MapKeyValueAdapter` | Adapter dùng cấu trúc `Map` | Không phải kho lưu trữ bền vững mặc định. |
| KeyValue Repository | Abstraction repository trên hạ tầng key–value | Không đồng nghĩa với repository JPA hoặc khả năng join của SQL. |

Đặc biệt, cần phân biệt abstraction với backend. `KeyValueTemplate` và repository giúp ứng dụng làm việc qua API có cấu trúc; adapter quyết định dữ liệu thực sự được lưu ở đâu và những thao tác nào được hỗ trợ. Vì vậy, khi thay adapter, cần đánh giá lại truy vấn, hiệu năng, tính đồng thời, vòng đời và độ bền dữ liệu.

## Kết luận

Spring Data KeyValue giải quyết nhu cầu chuẩn hóa cách ánh xạ và truy cập dữ liệu dạng khóa–giá trị trong ứng dụng Spring. Entity mô tả value, keyspace nhóm dữ liệu, ID xác định từng phần tử, template cung cấp thao tác trực tiếp, repository cung cấp API theo miền nghiệp vụ và adapter kết nối tới cấu trúc lưu trữ thực tế.

Giá trị của abstraction nằm ở cách tổ chức mã và điểm mở rộng cho adapter. Đặc tính về độ bền, truy vấn, hiệu năng và tính đồng thời vẫn do backend quyết định. Khi bắt đầu với Map adapter, hãy xem nó như một công cụ hữu ích cho học tập, thử nghiệm và dữ liệu tạm trong bộ nhớ; trước khi dùng cho nghiệp vụ thật, cần xác định rõ dữ liệu có phải tồn tại qua lần khởi động lại và có cần chia sẻ giữa nhiều instance hay không.

## Tài liệu tham khảo

- [Spring Data KeyValue Reference — KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue.html)
- [Spring Data KeyValue Reference — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue Reference — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
