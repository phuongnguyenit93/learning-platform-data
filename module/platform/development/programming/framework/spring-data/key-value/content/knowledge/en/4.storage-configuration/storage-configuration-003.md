# Khai báo bean KeyValueAdapter và KeyValueOperations

Để sử dụng Spring Data KeyValue trong ứng dụng Spring, cần có một adapter thực hiện thao tác lưu trữ và một đối tượng cung cấp API thao tác key–value cho phần còn lại của ứng dụng. `KeyValueAdapter` đảm nhiệm kết nối với kho lưu trữ cụ thể; `KeyValueTemplate` triển khai `KeyValueOperations` và điều phối các thao tác thông qua adapter đó.

Với kho Map trong bộ nhớ, có thể khai báo `MapKeyValueAdapter` làm bean `KeyValueAdapter`, sau đó tạo `KeyValueTemplate` và công bố nó dưới kiểu `KeyValueOperations`. Cấu hình này cho phép service tiêm interface operations, còn hạ tầng repository có thể dùng cùng template để thao tác với entity.

## Vai trò của từng bean

| Bean hoặc abstraction | Vai trò |
|---|---|
| `KeyValueAdapter` | Giao tiếp với cơ chế lưu trữ cụ thể, nhận các thao tác theo keyspace và key |
| `MapKeyValueAdapter` | Adapter mẫu lưu dữ liệu trong bộ nhớ của tiến trình |
| `KeyValueOperations` | Interface mô tả các thao tác key–value mà ứng dụng có thể sử dụng |
| `KeyValueTemplate` | Triển khai `KeyValueOperations`, kết nối thao tác với adapter và mapping metadata |
| Repository | Cung cấp API ở mức entity/domain, thường sử dụng hạ tầng KeyValue bên dưới |

Hai interface quan trọng cần phân biệt là `KeyValueAdapter` và `KeyValueOperations`. Adapter là điểm nối với backend; operations là API mà ứng dụng sử dụng. `KeyValueTemplate` nằm giữa hai phần đó và hiện thực các thao tác theo mô hình Spring Data.

## Cấu hình MapKeyValueAdapter bằng Java configuration

Ví dụ sau khai báo riêng adapter và template. Cách tách bean giúp Spring quản lý vòng đời của từng thành phần và cho phép các thành phần khác tiêm đúng abstraction mà chúng cần.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    KeyValueOperations keyValueTemplate(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

Phương thức `keyValueAdapter()` tạo adapter Map. Phương thức `keyValueTemplate(...)` nhận adapter từ Spring container qua tham số phương thức `@Bean`, rồi tạo template sử dụng adapter đó. Bean được công bố dưới kiểu `KeyValueOperations`, vì vậy các service có thể phụ thuộc vào interface thay vì phụ thuộc trực tiếp vào lớp triển khai `KeyValueTemplate`.

Tên bean `keyValueTemplate` cũng là tên mặc định thường được hạ tầng repository Map tìm kiếm. Khi sử dụng repository Map, cần giữ tên bean theo quy ước mà cấu hình repository đang sử dụng hoặc cấu hình tham chiếu template tương ứng nếu phiên bản hạ tầng cung cấp thuộc tính đó.

Trong Spring, bean có scope mặc định là singleton. Vì vậy, các thành phần trong cùng application context thường dùng chung adapter và template này. Điều đó có nghĩa các repository và service được cấu hình với cùng template sẽ truy cập cùng vùng dữ liệu Map trong tiến trình.

## Bật Map repositories

Nếu ứng dụng muốn khai báo repository cho entity, hãy bật cơ chế quét repository Map và giới hạn phạm vi package được quét:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
public class MapRepositoryConfiguration {
}
```

Trong package được quét, một repository có thể kế thừa `KeyValueRepository`:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

Entity cần cung cấp thuộc tính định danh và metadata keyspace phù hợp:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    // Constructor, getter và setter được lược bỏ.
}
```

Khi repository được khởi tạo, Spring Data sử dụng metadata của entity để xác định kiểu entity, ID và keyspace. Repository gọi vào hạ tầng KeyValue đã được cấu hình, sau đó template chuyển thao tác đến adapter. Cần bảo đảm cấu hình repository và bean template nằm trong cùng application context hoặc được kết nối đúng context.

## Tiêm KeyValueOperations vào service

Service nên phụ thuộc vào interface `KeyValueOperations` khi cần thao tác ở mức key–value trực tiếp. Constructor injection giúp thể hiện rõ dependency và thuận tiện cho kiểm thử:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class KeyValueInspector {

    private final KeyValueOperations operations;

    public KeyValueInspector(KeyValueOperations operations) {
        this.operations = operations;
    }

    // Các thao tác key-value được thực hiện qua operations.
}
```

Nếu service chỉ cần thao tác CRUD theo nghiệp vụ, repository thường là dependency phù hợp hơn. Dùng `KeyValueOperations` khi cần API trực tiếp hoặc khi xây dựng thành phần dùng chung không gắn với một repository cụ thể.

Việc tiêm theo interface giảm phụ thuộc vào implementation. Khi thay đổi adapter, service vẫn có thể giữ nguyên nếu backend mới được cấu hình thành công và hỗ trợ ngữ nghĩa thao tác mà service đang sử dụng. Điều này không có nghĩa mọi adapter có cùng khả năng hoặc cùng hành vi khi lỗi.

## Luồng hoạt động khi ứng dụng khởi động và ghi dữ liệu

Khi application context khởi tạo, Spring tạo adapter bean, sau đó tạo template bean với adapter làm dependency. Hạ tầng repository được bật sẽ dùng template để tạo các repository tương ứng với entity trong package đã khai báo.

```mermaid
flowchart TD
    A["Spring ApplicationContext"] --> B["KeyValueAdapter bean"]
    B --> C["MapKeyValueAdapter"]
    B --> D["KeyValueTemplate bean"]
    D --> E["KeyValueOperations"]
    E --> F["Service"]
    D --> G["Map repository infrastructure"]
    G --> H["ProductRepository"]
    F --> I["Thao tác trực tiếp"]
    H --> J["Thao tác theo entity"]
    I --> D
    J --> D
    D --> K["KeyValueAdapter"]
    K --> L["Map trong bộ nhớ"]
```

Với một lần lưu qua repository, luồng khái quát là:

1. Service gọi phương thức repository với entity.
2. Repository sử dụng metadata để xác định entity type, ID và keyspace.
3. Template điều phối thao tác lưu.
4. Adapter thực hiện thao tác với kho Map.

Nếu service sử dụng `KeyValueOperations` trực tiếp, service gọi API operations thay vì gọi repository; template vẫn là thành phần điều phối thao tác xuống adapter.

## Tách cấu hình theo môi trường

Map adapter thuận tiện cho ví dụ, kiểm thử hoặc dữ liệu cục bộ có thể tái tạo. Vì nó giữ dữ liệu trong bộ nhớ của tiến trình, cấu hình này không đáp ứng yêu cầu dữ liệu phải tồn tại sau khi ứng dụng khởi động lại hoặc phải được chia sẻ tự động giữa nhiều instance.

Khi ứng dụng cần backend khác, hãy đăng ký adapter tương ứng với backend đó và tạo template sử dụng adapter. Các chi tiết như kết nối, xác thực, timeout, serialization, chính sách nhân bản và xác nhận ghi thuộc về adapter/backend cụ thể. Spring Data KeyValue không cung cấp một bộ thuộc tính cấu hình chung có thể thay thế cấu hình riêng của mọi backend.

Có thể dùng profile để chọn cấu hình bean theo môi trường, nhưng mỗi application context cần có một cấu hình nhất quán giữa adapter, template và repository. Ví dụ, cấu hình local có thể tạo Map adapter; cấu hình triển khai có thể tạo adapter của backend đã chọn. Không nên vô tình nạp đồng thời hai bean `KeyValueOperations` cùng loại mà không xác định rõ thành phần nào được service và repository sử dụng.

## Những lỗi cấu hình thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không tạo được repository | Chưa bật repository scanning hoặc package cấu hình sai | Kiểm tra `@EnableMapRepositories` và `basePackages` |
| Không tìm thấy template | Thiếu bean operations hoặc tên bean không theo quy ước của repository infrastructure | Kiểm tra bean `keyValueTemplate` trong application context |
| Không inject được `KeyValueOperations` | Không có bean phù hợp hoặc có nhiều bean gây mơ hồ | Kiểm tra kiểu và số lượng bean, dùng cấu hình rõ ràng |
| Repository lưu vào vùng dữ liệu khác service | Repository và service đang dùng template/adapter khác nhau | Kiểm tra dependency graph và cấu hình context |
| Dữ liệu biến mất sau khi restart | Đang dùng Map adapter trong bộ nhớ | Chọn backend có lưu trữ bền vững nếu nghiệp vụ yêu cầu |
| Các instance không nhìn thấy dữ liệu của nhau | Mỗi tiến trình có map riêng | Dùng backend chia sẻ được giữa các instance |

Khi có nhiều adapter hoặc template, cần xem xét rõ bean nào được dùng bởi từng repository. Một ứng dụng có thể có nhiều kho key–value cho các nhóm dữ liệu khác nhau, nhưng phải cấu hình định tuyến repository và dependency một cách tường minh để tránh đọc ghi nhầm kho.

## Kiểm tra cấu hình

Sau khi cấu hình, nên xác minh các điểm sau trong môi trường chạy:

1. Application context khởi động thành công và có bean `KeyValueAdapter`.
2. Có đúng bean `KeyValueOperations` mà service dự kiến sử dụng.
3. Repository được tạo cho package đã bật và có thể được tiêm vào service.
4. Lưu một entity rồi tìm lại bằng ID để xác nhận repository và template truy cập cùng kho.
5. Nếu dùng Map adapter, khởi động lại ứng dụng để quan sát dữ liệu trong bộ nhớ được tạo lại; không dùng kết quả của lần chạy trước làm bằng chứng về tính bền vững.

Trong kiểm thử đơn vị, có thể tiêm một implementation `KeyValueOperations` phù hợp hoặc tạo template với adapter kiểm thử. Trong kiểm thử tích hợp, nên khởi tạo application context thực tế để xác nhận quá trình tạo bean, quét repository và kết nối giữa template với adapter.

Khai báo bean đúng giúp Spring Data KeyValue có đủ thành phần để thực hiện thao tác lưu trữ. Việc lựa chọn adapter vẫn phải dựa trên vòng đời dữ liệu, phạm vi chia sẻ, khả năng truy vấn và mức độ bền vững mà ứng dụng yêu cầu.
