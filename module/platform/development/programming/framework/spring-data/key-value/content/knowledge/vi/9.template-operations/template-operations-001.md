# Vai trò hợp đồng KeyValueOperations và lớp KeyValueTemplate

Spring Data KeyValue tách **hợp đồng thao tác** khỏi **lớp thực thi thao tác**. `KeyValueOperations` mô tả các thao tác đọc, ghi, đếm và xóa dữ liệu theo keyspace; `KeyValueTemplate` là lớp triển khai hợp đồng đó và điều phối công việc với metadata entity cùng `KeyValueAdapter`. Nhờ ranh giới này, mã ứng dụng có thể phụ thuộc vào API thao tác mà không cần tự làm việc trực tiếp với cấu trúc lưu trữ của adapter.

Trong module `SPRING_DATA_KEY_VALUE`, Repository thường là API thuận tiện cho nghiệp vụ. Khi cần truy cập keyspace động hoặc thao tác tổng quát ở tầng hạ tầng, ứng dụng có thể dùng trực tiếp `KeyValueOperations`. Dù sử dụng Repository hay Template, khả năng truy vấn, độ bền và tính nhất quán cuối cùng vẫn phụ thuộc vào adapter và backend được cấu hình.

## 1. `KeyValueOperations` là hợp đồng truy cập

`KeyValueOperations` là interface mô tả những thao tác mà một thành phần truy cập kho key–value có thể yêu cầu. Những nhóm thao tác thường gặp gồm:

| Nhóm thao tác | Mục đích | Ví dụ nhu cầu |
|---|---|---|
| Thêm mới | Đưa entity mới vào keyspace | Thêm một khách hàng mới |
| Cập nhật | Ghi thay đổi cho entity đã định danh | Cập nhật tên khách hàng |
| Đọc theo ID | Lấy một entity bằng key | Tìm khách hàng `C-100` |
| Đọc danh sách/truy vấn | Lấy các entity theo kiểu và điều kiện truy vấn | Tìm đơn hàng theo trạng thái |
| Đếm | Đếm số value trong keyspace | Đếm số khách hàng |
| Xóa | Xóa theo ID, object hoặc phạm vi entity mà API hỗ trợ | Xóa khách hàng theo ID |

Các thao tác nhận thông tin keyspace và kiểu entity khi cần để xác định nơi đọc/ghi và cách tạo kết quả. Chẳng hạn, một lời gọi tìm theo ID cần biết ID, kiểu domain mong muốn và keyspace tương ứng.

Hợp đồng này giúp mã gọi diễn đạt ý định lưu trữ ở mức Spring Data KeyValue. Nó không cam kết mọi adapter có cùng chỉ mục, cùng hiệu năng hoặc cùng khả năng truy vấn nâng cao.

## 2. `KeyValueTemplate` triển khai hợp đồng

`KeyValueTemplate` là một implementation của `KeyValueOperations`. Template điều phối thao tác và chuyển yêu cầu xuống `KeyValueAdapter`, thành phần thực hiện truy cập backend.

```mermaid
flowchart TD
    A[Application service] --> B[KeyValueOperations interface]
    B -. implementation .-> C[KeyValueTemplate]
    C --> D[Entity metadata and keyspace resolution]
    D --> E[KeyValueAdapter]
    E --> F[Backend: Map hoặc kho khác]
```

Ở mức khái niệm, một thao tác đọc hoặc ghi đi qua các bước sau:

1. Thành phần gọi yêu cầu một thao tác thông qua `KeyValueOperations`.
2. `KeyValueTemplate` nhận thông tin entity, ID, keyspace hoặc query cần thiết.
3. Template phối hợp metadata và quy tắc keyspace để xác định vị trí dữ liệu.
4. Template gọi thao tác tương ứng trên `KeyValueAdapter`.
5. Adapter thực hiện công việc trên backend và trả kết quả.
6. Template hoàn tất việc ánh xạ kết quả về kiểu mà caller yêu cầu.

Template không phải chính kho dữ liệu. Nó là lớp điều phối, trong khi adapter kết nối tới nơi lưu trữ cụ thể.

## 3. Vì sao cần cả interface và implementation?

Việc tách `KeyValueOperations` khỏi `KeyValueTemplate` tạo ra một ranh giới phụ thuộc rõ ràng:

- **Mã gọi phụ thuộc vào hợp đồng:** service chỉ cần biết các thao tác mà nó sử dụng.
- **Implementation có thể được thay thế:** một implementation khác có thể thực hiện cùng hợp đồng với adapter hoặc chiến lược phù hợp.
- **Kiểm thử dễ cô lập hơn:** service có thể được kiểm thử với mock/fake của `KeyValueOperations`, không cần khởi tạo backend thật cho mọi unit test.
- **Giảm phụ thuộc vào chi tiết framework:** mã nghiệp vụ không phải gọi trực tiếp adapter hoặc thao tác trên Map.

Trong cấu hình đơn giản, Spring có thể đăng ký một `KeyValueTemplate` bean và inject chính bean đó qua interface `KeyValueOperations`. Interface và template không phải hai object bắt buộc chạy nối tiếp; template là object thực thi hợp đồng. Nếu ứng dụng có nhiều template, cần dùng qualifier hoặc cấu hình bean phù hợp để chọn đúng implementation.

Ví dụ cấu hình Map:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    public KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Service có thể nhận interface:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerLookupService {

    private final KeyValueOperations operations;

    public CustomerLookupService(KeyValueOperations operations) {
        this.operations = operations;
    }
}
```

Ở đây, bean thực tế là `KeyValueTemplate`, nhưng kiểu phụ thuộc của service là `KeyValueOperations`. Nếu có nhiều bean cùng triển khai interface, hãy chỉ rõ bean cần inject bằng `@Qualifier` hoặc cấu hình ưu tiên thích hợp.

## 4. Dùng `KeyValueOperations` trực tiếp

Khi dùng trực tiếp, caller cần truyền đúng keyspace và kiểu entity. Ví dụ dưới đây minh họa các thao tác cơ bản với `Customer`:

```java
import java.util.Optional;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerStore {

    private static final String KEYSPACE = "customers";

    private final KeyValueOperations operations;

    public CustomerStore(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Customer create(Customer customer) {
        return operations.insert(customer, KEYSPACE);
    }

    public Customer update(Customer customer) {
        return operations.update(customer, KEYSPACE);
    }

    public Optional<Customer> find(String id) {
        return Optional.ofNullable(
                operations.findById(id, Customer.class, KEYSPACE));
    }

    public long count() {
        return operations.count(KEYSPACE);
    }

    public void delete(String id) {
        operations.delete(id, KEYSPACE);
    }
}
```

Ví dụ giả định entity `Customer` có ID hợp lệ và keyspace `customers` đúng với mapping của ứng dụng. Các import và constructor/getter/setter của entity cần được bổ sung theo dự án. Khi dùng API trực tiếp, caller chịu trách nhiệm chọn đúng keyspace và kiểu domain cho từng thao tác.

### Phân biệt thêm mới và cập nhật

`insert` thể hiện ý định thêm một entity mới. Nếu key đã tồn tại, thao tác insert theo hợp đồng KeyValue có thể báo `DuplicateKeyException`. `update` thể hiện ý định ghi thay đổi cho entity đã có định danh. Hai thao tác có ngữ nghĩa rõ hơn khi caller biết trạng thái của entity.

Repository `save` thường tự chọn nhánh insert hoặc update dựa trên cơ chế xác định entity mới/cũ. Khi gọi `KeyValueOperations` trực tiếp, caller chọn thao tác phù hợp thay vì trông đợi Template tự suy luận theo cùng cách với Repository.

## 5. Dùng Repository hay `KeyValueOperations`?

Repository và `KeyValueOperations` giải quyết những nhu cầu ở hai mức khác nhau:

| Tiêu chí | Repository | `KeyValueOperations` |
|---|---|---|
| Mục tiêu | API hướng domain/entity | API thao tác key–value tổng quát |
| Cách gọi | `save`, `findById`, phương thức truy vấn dẫn xuất | Truyền entity type, keyspace, ID hoặc query |
| Keyspace | Thường lấy từ metadata/configuration repository | Caller thường chỉ định rõ trong lời gọi |
| Truy vấn | Có thể khai báo phương thức repository và query tùy chỉnh | Gửi query cùng kiểu entity và keyspace theo API hỗ trợ |
| Phù hợp | Service nghiệp vụ thao tác trên một aggregate/entity cụ thể | Thành phần hạ tầng cần truy cập keyspace linh hoạt hoặc thao tác tổng quát |

Ví dụ, một service quản lý khách hàng thường nên phụ thuộc `CustomerRepository` để diễn đạt nghiệp vụ bằng kiểu miền. Một thành phần quản trị cần đếm value trong keyspace động hoặc xây dựng tiện ích thao tác chung có thể phù hợp hơn với `KeyValueOperations`.

Không nên chuyển mọi service sang dùng Template chỉ vì Template có nhiều thao tác hơn. Hãy chọn API phản ánh đúng trách nhiệm của thành phần gọi.

## 6. Truy vấn qua hợp đồng thao tác

`KeyValueOperations` hỗ trợ các thao tác tìm kiếm theo kiểu entity và keyspace, trong đó có thể nhận query abstraction khi adapter hỗ trợ. Ví dụ, caller có thể cần tìm các `Order` thỏa điều kiện trạng thái:

```java
// Minh họa ý định truy vấn; kiểu Query và Criteria cụ thể
// cần chọn theo API của phiên bản Spring Data đang sử dụng.
Iterable<Order> orders = operations.find(
        query,
        Order.class,
        "orders"
);
```

Việc API có thể nhận query không có nghĩa mọi backend thực hiện mọi predicate hiệu quả. Adapter có thể chuyển query xuống query engine của backend, hoặc phải duyệt dữ liệu theo khả năng triển khai. Các điều kiện như lọc nhiều trường, sắp xếp, phân trang hay tìm kiếm nâng cao cần được xác minh với adapter thực tế.

Khi thiết kế truy vấn, hãy đánh giá ba yếu tố: query abstraction biểu diễn được điều kiện nào, adapter hỗ trợ điều kiện nào, và backend thực hiện với chi phí nào. Hợp đồng chung giúp thống nhất cách gọi nhưng không xóa bỏ khác biệt về năng lực giữa các backend.

## 7. Vai trò của `KeyValueAdapter`

`KeyValueTemplate` dựa vào `KeyValueAdapter` để thực hiện công việc lưu trữ. Adapter là ranh giới giữa thao tác của Spring Data KeyValue và backend cụ thể.

Với `MapKeyValueAdapter`, dữ liệu được giữ trong Map trong bộ nhớ. Với adapter khác, thao tác có thể được chuyển thành lời gọi tới kho dữ liệu riêng. Template vẫn cung cấp API `KeyValueOperations`, nhưng đặc tính của backend sẽ ảnh hưởng đến:

- Khả năng truy vấn và cách thực thi predicate.
- Độ bền dữ liệu sau khi ứng dụng dừng.
- Hành vi khi key trùng hoặc không tồn tại.
- Hỗ trợ giao dịch, thao tác nguyên tử và đồng thời.
- Hiệu năng, khả năng mở rộng và cách xử lý lỗi.

Không nên gọi `KeyValueOperations` là một bảo đảm về transaction hoặc durability. Những bảo đảm đó phải đến từ adapter/backend và cách ứng dụng cấu hình, sử dụng chúng.

## 8. Xử lý lỗi ở đúng tầng

Lỗi có thể phát sinh khi caller truyền keyspace/ID sai, khi Template không thể ánh xạ entity, hoặc khi adapter/backend từ chối thao tác. Cần phân biệt các nhóm lỗi để xử lý đúng:

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Tham số/mapping | Sai keyspace, thiếu ID hoặc kiểu entity không phù hợp | Kiểm tra metadata, ID và keyspace caller truyền vào |
| Trùng key | Insert vào địa chỉ đã tồn tại | Xác định nghiệp vụ cần insert hay update; xử lý duplicate rõ ràng |
| Không tìm thấy | ID không có trong keyspace | Quyết định trả kết quả rỗng hay báo lỗi domain |
| Query không hỗ trợ | Adapter không thực thi được điều kiện yêu cầu | Điều chỉnh query, cấu trúc dữ liệu hoặc chọn adapter phù hợp |
| Backend failure | Kết nối, timeout hoặc lỗi lưu trữ | Xử lý retry có giới hạn khi an toàn, ghi log và chuyển lỗi phù hợp |

Không nên bắt mọi exception rồi trả về `null`, vì cách đó làm mất thông tin về nguyên nhân. Nếu retry thao tác ghi, cần biết thao tác có idempotent hay không để tránh ghi lặp hoặc cập nhật ngoài ý muốn.

## 9. Kiểm thử thành phần sử dụng hợp đồng

Vì service phụ thuộc `KeyValueOperations`, có thể kiểm thử logic của service bằng mock interface. Unit test tập trung xác nhận service truyền đúng keyspace, ID và entity, đồng thời xử lý kết quả/exception theo quy tắc nghiệp vụ.

Kiểm thử tích hợp cần dùng `KeyValueTemplate` cùng adapter thực tế để xác nhận luồng mapping và lưu trữ. Với Map adapter, có thể kiểm tra insert, tìm theo ID, update, count và delete trong cùng vòng đời adapter. Các test này không chứng minh dữ liệu bền vững sau khi tiến trình kết thúc hoặc backend khác có cùng ngữ nghĩa.

Các điểm nên xác minh:

1. Service gọi đúng thao tác insert hoặc update.
2. Mỗi thao tác dùng đúng keyspace và kiểu entity.
3. Tìm theo ID trả đúng entity hoặc không có kết quả khi key không tồn tại.
4. Insert trùng được xử lý theo hợp đồng duplicate.
5. Query chỉ dùng các khả năng mà adapter thực sự hỗ trợ.
6. Lỗi backend được chuyển lên tầng gọi theo cách không che giấu nguyên nhân.

## 10. Ghi nhớ

- `KeyValueOperations` là hợp đồng thao tác ở mức Spring Data KeyValue; `KeyValueTemplate` là implementation phổ biến của hợp đồng đó.
- Template điều phối thao tác, sử dụng metadata và keyspace rồi ủy quyền cho `KeyValueAdapter`.
- Repository phù hợp với API hướng domain; `KeyValueOperations` phù hợp với thao tác tổng quát hoặc keyspace động ở tầng hạ tầng.
- Khi gọi operations trực tiếp, caller cần chọn đúng keyspace, kiểu entity, ID và ngữ nghĩa insert/update.
- Hợp đồng chung không bảo đảm mọi adapter có cùng khả năng truy vấn, giao dịch, tính nguyên tử hoặc độ bền dữ liệu.
- `MapKeyValueAdapter` lưu dữ liệu trong bộ nhớ; kiểm thử với adapter này xác minh luồng trong bộ nhớ, không chứng minh durability của backend khác.

