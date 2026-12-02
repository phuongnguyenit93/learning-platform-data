# Phân biệt Spring Data KeyValue, Java Map và cơ sở dữ liệu khóa–giá trị

Khi làm việc với Spring Data KeyValue, ta thường gặp các tên như `MapKeyValueAdapter`, `KeyValueTemplate`, `KeyValueRepository` và `@KeySpace`. Vì có chữ “KeyValue” và có adapter lưu dữ liệu bằng `Map`, các khái niệm này rất dễ bị hiểu thành một. Thực tế, chúng nằm ở những tầng khác nhau:

- **Java `Map`** là cấu trúc dữ liệu trong bộ nhớ của một tiến trình Java.
- **Spring Data KeyValue** là lớp hạ tầng của Spring Data, cung cấp mô hình ánh xạ và API thao tác dữ liệu theo keyspace, ID và repository.
- **Cơ sở dữ liệu khóa–giá trị** là một hệ thống lưu trữ dữ liệu, thường chạy độc lập với ứng dụng và có thể cung cấp độ bền, chia sẻ dữ liệu, sao chép hoặc các tính năng vận hành khác.

Phân biệt đúng ba khái niệm giúp chọn đúng công cụ, hiểu dữ liệu đang nằm ở đâu và tránh nhầm lẫn giữa API truy cập với khả năng lưu trữ thực tế.

## 1. Ba khái niệm nằm ở ba tầng

Có thể hình dung mối quan hệ như sau:

```mermaid
flowchart TB
    A["Mã nghiệp vụ của ứng dụng"]
    B["Spring Data Repository hoặc KeyValueTemplate"]
    C["KeyValueOperations"]
    D["KeyValueAdapter"]
    E["MapKeyValueAdapter"]
    F["Adapter kết nối một hệ thống lưu trữ khác"]
    G["Java Map trong JVM"]
    H["Hệ thống lưu trữ bên ngoài"]

    A --> B --> C --> D
    D --> E --> G
    D --> F --> H
```

Sơ đồ thể hiện vai trò của từng tầng, không khẳng định mọi cơ sở dữ liệu khóa–giá trị đều có sẵn một adapter tương thích với Spring Data KeyValue. Adapter cụ thể phải được cung cấp và hỗ trợ các thao tác mà ứng dụng cần.

| Khái niệm | Vai trò | Dữ liệu nằm ở đâu? | Tự bảo đảm độ bền? |
|---|---|---|---|
| Java `Map` | Lưu cặp key–value trong một cấu trúc dữ liệu Java | Thường ở heap của JVM | Không |
| Spring Data KeyValue | Cung cấp API, ánh xạ entity, keyspace, repository và điểm nối adapter | Phụ thuộc adapter | Không |
| Cơ sở dữ liệu khóa–giá trị | Lưu trữ và quản lý dữ liệu theo key–value | Trong hệ thống lưu trữ của sản phẩm cụ thể | Tùy sản phẩm và cấu hình |

Điểm quan trọng là Spring Data KeyValue không phải một database. Nó định nghĩa cách ứng dụng làm việc với dữ liệu và giao tiếp qua adapter. Adapter quyết định dữ liệu được lưu bằng cấu trúc nào hoặc được chuyển đến hệ thống nào.

## 2. Java Map: cấu trúc dữ liệu trong bộ nhớ

`Map<K, V>` thuộc Java Collections Framework. Nó ánh xạ một khóa sang một giá trị; mỗi khóa chỉ có một giá trị tương ứng tại một thời điểm. Các triển khai quen thuộc gồm:

- `HashMap`: tra cứu theo khóa, không bảo đảm an toàn khi nhiều luồng cùng sửa đổi nếu không có đồng bộ phù hợp.
- `LinkedHashMap`: duy trì thứ tự duyệt theo thứ tự thêm vào hoặc thứ tự truy cập, tùy cách khởi tạo.
- `TreeMap`: duy trì khóa theo thứ tự sắp xếp.
- `ConcurrentHashMap`: hỗ trợ truy cập đồng thời tốt hơn cho nhiều thao tác thông thường, nhưng không biến dữ liệu thành dữ liệu bền vững.

Ví dụ lưu khách hàng bằng một `Map` thuần Java:

```java
Map<String, Customer> customers = new HashMap<>();

Customer customer = new Customer("cus-001", "An", "an@example.com");
customers.put(customer.getId(), customer);

Customer loaded = customers.get("cus-001");
customers.remove("cus-001");
```

Đoạn mã này chỉ dùng API của Java. Ứng dụng tự quyết định cách tạo khóa, cách tổ chức dữ liệu và cách tìm kiếm. Nếu cần tìm khách hàng theo email, chương trình thường phải duyệt các giá trị hoặc tự xây dựng thêm một cấu trúc chỉ mục.

Một `Map` trong ứng dụng có các đặc điểm sau:

1. Dữ liệu thuộc về tiến trình đang chạy. Khi tiến trình kết thúc, dữ liệu trong heap không tự được ghi xuống đĩa.
2. Các tiến trình JVM khác không tự nhìn thấy cùng một `Map`. Hai instance của ứng dụng thường có hai vùng dữ liệu độc lập.
3. Khả năng truy cập đồng thời phụ thuộc triển khai và cách sử dụng. `HashMap` không an toàn cho việc nhiều luồng đồng thời sửa đổi.
4. `Map` không tự cung cấp các tính năng của database như sao lưu, phục hồi, sao chép, phân quyền, giao dịch bền vững hay quản lý vòng đời dữ liệu.

Vì vậy, `Map` phù hợp với dữ liệu tạm thời, cấu trúc nội bộ, cache cục bộ đơn giản, dữ liệu mẫu hoặc những tình huống mà vòng đời dữ liệu gắn với vòng đời tiến trình.

## 3. Spring Data KeyValue: lớp trừu tượng truy cập dữ liệu

Spring Data KeyValue thuộc hệ sinh thái Spring Data. Nó cung cấp mô hình chung để ánh xạ đối tượng Java thành dữ liệu được tổ chức theo **keyspace** và **ID**, đồng thời cung cấp API thao tác ở mức template và repository.

Các thành phần chính có vai trò khác nhau:

- **Entity và mapping metadata** mô tả kiểu dữ liệu, trường định danh và keyspace của entity.
- **Keyspace** là không gian tên logic dùng để nhóm các bản ghi cùng loại hoặc cùng mục đích. Có thể hình dung nó gần với tên nhóm dữ liệu; nó không mặc nhiên là một bảng vật lý hay một database riêng.
- **ID** định danh một entity bên trong keyspace tương ứng.
- **KeyValueOperations** định nghĩa các thao tác truy cập ở mức thấp hơn repository.
- **KeyValueTemplate** là triển khai template để thực hiện các thao tác như thêm, cập nhật, xóa, tìm theo ID và truy vấn.
- **KeyValueRepository** đưa các thao tác repository quen thuộc của Spring Data vào mô hình key–value.
- **KeyValueAdapter** là điểm kết nối giữa hạ tầng Spring Data KeyValue và cách lưu trữ cụ thể.
- **MapKeyValueAdapter** là adapter sử dụng cấu trúc Map trong bộ nhớ.

### 3.1. Entity, keyspace và ID

Ví dụ một entity khách hàng:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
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

Trong ví dụ này:

- `customers` là keyspace được khai báo cho loại entity `Customer`.
- `id` là định danh của từng khách hàng.
- Các trường `name` và `email` là dữ liệu của entity.

Có thể xem cặp **keyspace + ID** là định danh logic của một bản ghi trong mô hình này. Cách cặp giá trị đó được chuyển thành khóa vật lý phụ thuộc adapter. Không nên tự giả định định dạng khóa vật lý nếu chưa biết adapter đang dùng.

### 3.2. Làm việc qua repository

Một repository có thể được khai báo như sau:

```java
import java.util.List;
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    List<Customer> findByEmail(String email);
}
```

Khi cấu hình hạ tầng Map repositories, ứng dụng có thể bật repository bằng `@EnableMapRepositories`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.customer")
public class MapKeyValueConfiguration {
}
```

Sau khi hạ tầng repository được cấu hình, mã nghiệp vụ làm việc qua interface:

```java
Customer customer =
        new Customer("cus-001", "An", "an@example.com");

customerRepository.save(customer);

var result = customerRepository.findById("cus-001");

List<Customer> matches =
        customerRepository.findByEmail("an@example.com");

customerRepository.deleteById("cus-001");
```

Ứng dụng không cần trực tiếp gọi `Map.put()` hay `Map.get()` trong mã nghiệp vụ. Spring Data quản lý việc ánh xạ entity và chuyển các thao tác repository xuống adapter. Các phương thức truy vấn dẫn xuất như `findByEmail` còn phụ thuộc khả năng truy vấn mà hạ tầng và adapter đang sử dụng hỗ trợ.

### 3.3. Làm việc trực tiếp qua KeyValueTemplate

Khi cần thao tác ở mức template thay vì repository, có thể dùng `KeyValueOperations` và `KeyValueTemplate`. Ví dụ dưới đây minh họa việc tạo template với Map adapter:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.adapter.MapKeyValueAdapter;

KeyValueOperations operations =
        new KeyValueTemplate(new MapKeyValueAdapter());

Customer customer =
        new Customer("cus-001", "An", "an@example.com");

operations.insert(customer);

Customer loaded =
        operations.findById("cus-001", Customer.class);

operations.delete("cus-001", Customer.class);
```

Đây là cách khởi tạo trực tiếp để minh họa quan hệ giữa template và adapter. Trong ứng dụng Spring thực tế, nên đăng ký và quản lý các thành phần này trong cấu hình Spring phù hợp với cách ứng dụng bật repository và vòng đời bean.

Repository thường phù hợp với mã nghiệp vụ cần thao tác theo aggregate hoặc entity. Template hữu ích khi cần kiểm soát trực tiếp các thao tác key–value, thực hiện truy vấn ở mức thấp hơn hoặc xây dựng lớp truy cập dữ liệu riêng.

## 4. Cơ sở dữ liệu khóa–giá trị: hệ thống lưu trữ thực tế

Cơ sở dữ liệu khóa–giá trị là một hệ thống quản lý dữ liệu mà thao tác cơ bản xoay quanh việc lưu một giá trị dưới một khóa và đọc lại giá trị bằng khóa đó. Khóa thường phải duy nhất trong phạm vi mà hệ thống quy định. Giá trị có thể là chuỗi, byte, cấu trúc dữ liệu hoặc đối tượng được tuần tự hóa, tùy sản phẩm.

Một hệ thống key–value chuyên dụng có thể cung cấp các khả năng như:

- Lưu dữ liệu ngoài vòng đời của tiến trình ứng dụng.
- Cho nhiều instance ứng dụng truy cập cùng một vùng dữ liệu.
- Ghi dữ liệu xuống đĩa, tạo snapshot hoặc phục hồi sau sự cố.
- Sao chép dữ liệu, phân vùng hoặc triển khai theo cụm.
- Thiết lập thời gian hết hạn (TTL), thao tác nguyên tử hoặc chính sách loại bỏ dữ liệu.
- Kiểm soát truy cập, giám sát và giới hạn tài nguyên.

Đây là các khả năng có thể có, không phải cam kết chung cho mọi sản phẩm. Độ bền và tính sẵn sàng thực tế phụ thuộc sản phẩm, phiên bản, cấu hình triển khai và cách ứng dụng sử dụng nó.

Ví dụ, Redis là một hệ thống lưu trữ dữ liệu có mô hình key–value cùng nhiều kiểu cấu trúc và thao tác riêng. Trong hệ sinh thái Spring, Spring Data Redis cung cấp tích hợp Redis chuyên biệt với API và cấu hình của nó. Việc một hệ thống có mô hình key–value không có nghĩa nó tự động tương thích với `MapKeyValueAdapter` hoặc mọi thành phần của Spring Data KeyValue. Cần dùng module tích hợp hoặc adapter được thiết kế cho hệ thống đó.

## 5. So sánh theo nhu cầu sử dụng

| Tiêu chí | Java Map | Spring Data KeyValue với Map adapter | Cơ sở dữ liệu khóa–giá trị |
|---|---|---|---|
| Mục đích | Cấu trúc dữ liệu Java | API truy cập dữ liệu theo mô hình Spring Data | Lưu trữ và phục vụ dữ liệu |
| Nơi lưu | Heap của JVM | Map trong JVM khi dùng Map adapter | Theo kiến trúc của hệ thống lưu trữ |
| Mapping entity | Tự viết | Có mapping metadata của Spring Data | Phụ thuộc sản phẩm và module tích hợp |
| Repository | Không có sẵn | Có thể dùng KeyValueRepository | Phụ thuộc tích hợp cụ thể |
| Truy vấn theo thuộc tính | Tự duyệt hoặc tự tạo chỉ mục | Qua cơ chế truy vấn mà adapter hỗ trợ | Tùy tính năng truy vấn và chỉ mục |
| Chia sẻ giữa nhiều JVM | Không tự có | Không khi dùng Map adapter | Có thể, nếu hệ thống được triển khai và cấu hình để chia sẻ |
| Độ bền khi khởi động lại ứng dụng | Không | Không khi dùng Map adapter | Tùy sản phẩm và cấu hình |
| Vận hành độc lập | Không | Không khi dùng Map adapter | Thường có hệ thống vận hành riêng |

Bảng này cũng cho thấy hai cách dùng Spring Data KeyValue có thể mang đặc tính lưu trữ rất khác nhau. Dùng `MapKeyValueAdapter` vẫn là lưu dữ liệu trong bộ nhớ của ứng dụng; dùng một adapter khác có thể thay đổi nơi lưu và khả năng vận hành. Không thể suy ra độ bền chỉ từ việc mã nguồn sử dụng `KeyValueTemplate` hoặc `KeyValueRepository`.

## 6. Truy vấn và hiệu năng: API giống nhau không có nghĩa chi phí giống nhau

Với Java `Map`, tra cứu theo khóa thường là thao tác trực tiếp:

```java
Customer customer = customers.get("cus-001");
```

Nếu cần tìm theo email, một cách đơn giản là duyệt toàn bộ giá trị:

```java
List<Customer> matches = customers.values().stream()
        .filter(customer -> "an@example.com".equals(customer.getEmail()))
        .toList();
```

Với Spring Data KeyValue, ứng dụng có thể diễn đạt truy vấn ở mức repository hoặc template. Tuy nhiên, khả năng biểu diễn truy vấn và cách thực thi truy vấn phụ thuộc query engine cùng adapter. Một phương thức repository dễ đọc không đồng nghĩa adapter luôn có chỉ mục tương ứng hoặc luôn thực hiện truy vấn với chi phí thấp.

Với database key–value, truy vấn theo khóa thường là thao tác cốt lõi. Truy vấn theo một thuộc tính bên trong giá trị có thể cần chỉ mục phụ, kiểu dữ liệu chuyên biệt hoặc cơ chế tìm kiếm khác. Cần xem tài liệu của sản phẩm và đo hiệu năng trên dữ liệu gần với thực tế.

Khi thiết kế, nên xác định trước:

- Khóa truy cập chính là gì và có duy nhất trong phạm vi nào?
- Ứng dụng có cần tìm theo thuộc tính khác ngoài khóa không?
- Dữ liệu có cần TTL, cập nhật nguyên tử hoặc giao dịch không?
- Có bao nhiêu instance cần đọc và ghi cùng dữ liệu?
- Kích thước dữ liệu và tần suất truy cập dự kiến là bao nhiêu?

Những câu hỏi này quyết định liệu một Map cục bộ đã đủ hay cần một hệ thống lưu trữ chuyên dụng.

## 7. Vòng đời và độ bền của dữ liệu

Khi sử dụng `MapKeyValueAdapter`, dữ liệu nằm trong bộ nhớ của tiến trình. Điều này có hệ quả trực tiếp:

- Khởi động lại JVM làm mất dữ liệu trong Map.
- Triển khai lại ứng dụng hoặc tạo instance mới tạo ra vùng dữ liệu mới.
- Các instance chạy song song không tự đồng bộ dữ liệu với nhau.
- Dữ liệu có thể biến mất khi tiến trình bị dừng đột ngột hoặc máy chủ gặp sự cố.

Vì vậy, Map adapter phù hợp cho ví dụ học tập, thử nghiệm mapping và repository, hoặc dữ liệu tạm thời có thể tạo lại. Nó không thay thế database bền vững cho đơn hàng, thanh toán, hồ sơ người dùng hay dữ liệu mà hệ thống phải khôi phục sau sự cố.

Khi chuyển sang database key–value, cần kiểm tra rõ chế độ persistence, chính sách snapshot hoặc log, replication, backup, khôi phục, TTL và hành vi khi mất kết nối. Tên gọi “database” tự nó chưa đủ để kết luận dữ liệu luôn được ghi bền vững; cấu hình và chính sách vận hành mới quyết định điều đó.

## 8. Chọn công cụ nào?

**Dùng Java Map** khi dữ liệu chỉ phục vụ một đoạn xử lý trong ứng dụng, có vòng đời ngắn, cấu trúc đơn giản và không cần API repository hay mapping của Spring Data.

**Dùng Spring Data KeyValue với Map adapter** khi muốn thực hành mô hình entity, keyspace, ID, repository và template của Spring Data; hoặc cần một kho dữ liệu trong bộ nhớ cho tình huống phù hợp. Hãy xem dữ liệu là tạm thời và gắn với vòng đời JVM.

**Dùng một cơ sở dữ liệu khóa–giá trị** khi dữ liệu cần được chia sẻ giữa nhiều instance, tồn tại sau khi ứng dụng khởi động lại, hoặc cần các tính năng lưu trữ và vận hành mà Map trong JVM không cung cấp. Chọn module Spring tương ứng hoặc adapter có hỗ trợ rõ ràng cho hệ thống lưu trữ đó.

Trước khi đưa vào môi trường thực tế, hãy đánh giá ít nhất bốn yếu tố: độ bền dữ liệu, khả năng truy vấn, tính nhất quán khi nhiều nơi cùng cập nhật và yêu cầu vận hành. Nếu hệ thống cần giao dịch nhiều bản ghi, quan hệ phức tạp hoặc truy vấn phân tích, một database quan hệ hoặc loại lưu trữ khác có thể phù hợp hơn.

## 9. Những nhầm lẫn thường gặp

1. **“Spring Data KeyValue chính là Java Map.”** Không đúng. Map chỉ là một cấu trúc lưu trữ; Spring Data KeyValue bổ sung mapping, template, repository và adapter.
2. **“Dùng KeyValueTemplate thì dữ liệu tự được lưu bền vững.”** Không đúng. Template chỉ cung cấp API. Độ bền phụ thuộc adapter và hệ thống lưu trữ phía sau.
3. **“MapKeyValueAdapter có thể thay thế Redis.”** Không đúng. Map adapter lưu trong bộ nhớ của JVM; Redis là một hệ thống lưu trữ riêng với cơ chế vận hành và tích hợp chuyên biệt.
4. **“Keyspace là một database hoặc bảng vật lý.”** Không nhất thiết. Đây trước hết là không gian tên logic trong mapping; adapter quyết định cách biểu diễn khi lưu.
5. **“Repository có phương thức truy vấn thì mọi adapter đều truy vấn giống nhau.”** Không đúng. Khả năng truy vấn và chi phí thực thi phụ thuộc adapter, query engine và tính năng của backend.

Khi đọc hoặc thiết kế một ứng dụng Spring Data KeyValue, hãy lần theo luồng từ repository/template đến adapter rồi đến nơi lưu trữ. Chỉ khi xác định được adapter cụ thể và vòng đời của nơi lưu dữ liệu, ta mới kết luận được dữ liệu có được chia sẻ, truy vấn và bảo toàn sau khi ứng dụng dừng hay không.
