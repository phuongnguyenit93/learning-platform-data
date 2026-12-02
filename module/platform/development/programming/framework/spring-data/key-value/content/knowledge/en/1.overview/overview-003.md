# Mối liên hệ giữa khóa, giá trị, keyspace, entity và repository

Spring Data KeyValue cung cấp một lớp trừu tượng để ứng dụng làm việc với dữ liệu theo mô hình khóa–giá trị. Thay vì mô tả dữ liệu bằng bảng, hàng và quan hệ như trong cơ sở dữ liệu quan hệ, mô hình này tổ chức dữ liệu thành các nhóm có tên, mỗi nhóm chứa những cặp khóa và giá trị.

Trong ứng dụng Spring, các khái niệm này được nối với nhau qua entity mapping, `KeyValueTemplate`, `KeyValueAdapter` và repository. Entity mô tả đối tượng nghiệp vụ; metadata xác định keyspace và thuộc tính định danh; template điều phối thao tác; adapter chuyển thao tác đó thành cách lưu trữ cụ thể. Repository cung cấp giao diện làm việc ở mức domain để mã ứng dụng không phải tự quản lý từng cặp khóa–giá trị.

## Mô hình khóa–giá trị

Có thể hình dung cấu trúc logic của một kho key-value như sau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Keyspace | Không gian tên gom các giá trị cùng nhóm | `products` |
| Key | Định danh một giá trị bên trong keyspace | `p-100` |
| Value | Nội dung được lưu dưới key đó | Một đối tượng `Product` |

Với ví dụ trên, địa chỉ logic của sản phẩm là cặp `(products, p-100)`. Keyspace giúp phân tách các nhóm dữ liệu; key xác định một phần tử trong nhóm; value chứa dữ liệu của phần tử đó.

Key thường được lấy từ thuộc tính định danh của entity. Vì vậy, cùng một key có thể xuất hiện ở hai keyspace khác nhau mà vẫn đại diện cho hai phần tử riêng biệt. Chẳng hạn, `(products, 100)` và `(customers, 100)` thuộc hai không gian tên khác nhau. Ngược lại, nếu hai entity cùng dùng một keyspace và tạo ra cùng key, chúng có thể tranh chấp cùng một vị trí lưu trữ. Việc chọn keyspace và quy tắc tạo ID cần được thiết kế nhất quán.

Keyspace là khái niệm logic của Spring Data KeyValue. Tùy adapter, nó có thể được ánh xạ thành một map, một collection, một tiền tố trong key vật lý hoặc một cấu trúc lưu trữ khác. Không nên mặc định keyspace luôn tương ứng với một bảng hay một cấu trúc vật lý cụ thể.

## Entity kết nối với keyspace và key như thế nào?

Entity là lớp Java biểu diễn dữ liệu nghiệp vụ mà ứng dụng muốn lưu. Spring Data đọc metadata của entity để biết thuộc tính nào là ID và entity thuộc keyspace nào.

- `@Id` đánh dấu thuộc tính định danh. Giá trị thuộc tính này được dùng làm key khi lưu entity.
- `@KeySpace` có thể khai báo tường minh keyspace ở cấp lớp.
- Nếu không khai báo keyspace tường minh, keyspace được xác định theo cơ chế phân giải metadata/resolver đang được cấu hình.
- Các thuộc tính nghiệp vụ còn lại tạo thành nội dung value. Cách chuyển đổi đối tượng thành dạng lưu trữ cụ thể phụ thuộc mapping và adapter.

Ví dụ một entity sản phẩm:

```java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;

    // Constructor, getter và setter được lược bỏ.
}
```

Với metadata này, một đối tượng `Product` có ID là `p-100` được định vị trong keyspace `products`, dưới key `p-100`. Các trường `name` và `price` là dữ liệu của value. Annotation `@KeySpace` không tạo ra một kho lưu trữ riêng; nó cung cấp thông tin để Spring Data xác định namespace cho entity.

Khi thay đổi tên keyspace, ứng dụng có thể bắt đầu tìm dữ liệu ở một namespace khác. Dữ liệu cũ có thể vẫn nằm trong namespace trước đó. Vì vậy, thay đổi keyspace trong hệ thống đã có dữ liệu cần được xem như một thay đổi về cách định vị dữ liệu và cần có kế hoạch chuyển đổi phù hợp.

## Từ entity đến nơi lưu trữ

Các thành phần tham gia vào luồng lưu trữ có trách nhiệm riêng:

| Thành phần | Trách nhiệm |
|---|---|
| Entity | Mô tả dữ liệu nghiệp vụ và cung cấp thuộc tính ID |
| Mapping context và persistent metadata | Đọc metadata, xác định ID, kiểu entity và keyspace |
| `KeyValueRepository` | Cung cấp thao tác ở mức domain như lưu, tìm và xóa entity |
| `KeyValueTemplate` | Điều phối các thao tác key-value qua API `KeyValueOperations` |
| `KeyValueAdapter` | Chuyển thao tác logic thành thao tác trên kho lưu trữ cụ thể |
| Kho lưu trữ | Giữ keyspace, key và value theo cách triển khai của adapter |

Khi ứng dụng lưu một sản phẩm qua repository, luồng xử lý khái quát diễn ra như sau:

1. Repository nhận đối tượng `Product`.
2. Mapping metadata xác định entity type, thuộc tính ID và keyspace `products`.
3. `KeyValueTemplate` điều phối thao tác lưu với key và value tương ứng.
4. `KeyValueAdapter` ghi value vào vị trí được xác định bởi keyspace và key.

Khi đọc dữ liệu, quy trình đi theo chiều ngược lại: adapter lấy value theo keyspace và key; lớp template cùng mapping chuyển kết quả thành entity mà ứng dụng yêu cầu.

```mermaid
flowchart TD
    A["Product entity"] --> B["Mapping context"]
    B --> C["Xác định keyspace và ID"]
    D["ProductRepository"] --> E["KeyValueTemplate"]
    C --> E
    E --> F["KeyValueAdapter"]
    F --> G["Kho lưu trữ"]
    G --> H["keyspace: products"]
    H --> I["key: p-100"]
    I --> J["value: dữ liệu Product"]
```

Sơ đồ thể hiện quan hệ logic. Adapter cụ thể quyết định dữ liệu được biểu diễn và lưu trên backend như thế nào.

## Repository và KeyValueTemplate

Repository và template cùng làm việc trên mô hình key-value nhưng phục vụ hai mức sử dụng khác nhau.

Repository cho phép ứng dụng thao tác với entity bằng một giao diện gắn với domain. Ví dụ:

```java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    List<Product> findByName(String name);
}
```

Tham số kiểu `Product` cho biết repository quản lý entity nào; `String` cho biết kiểu ID. Spring Data sử dụng metadata của `Product` để suy ra keyspace và ánh xạ ID thành key. Phương thức `findByName` minh họa cách khai báo truy vấn theo thuộc tính domain bằng quy ước tên phương thức, khi cơ chế truy vấn của cấu hình đang dùng hỗ trợ điều kiện đó.

`KeyValueTemplate` cung cấp API thao tác trực tiếp thông qua `KeyValueOperations`. Thành phần này phù hợp khi cần điều khiển rõ hơn các thao tác key-value hoặc xây dựng một luồng xử lý mà giao diện repository chưa diễn đạt thuận tiện. Repository thường dựa trên các abstraction key-value bên dưới, nên hai cách sử dụng có thể chia sẻ cùng mapping context và adapter.

| Tiêu chí | Repository | `KeyValueTemplate` |
|---|---|---|
| Mức trừu tượng | Entity và domain | Thao tác key-value |
| Cách gọi | Qua interface repository | Qua API operations/template |
| Phù hợp khi | Cần CRUD và truy vấn gắn với entity | Cần thao tác trực tiếp hoặc tùy biến luồng truy cập |
| Phụ thuộc lưu trữ | Metadata, query mechanism và adapter | Mapping, operations và adapter |

Template không phải là một kho dữ liệu độc lập. Nó là lớp điều phối. Adapter mới là thành phần nối abstraction với cách lưu trữ thực tế. Nếu repository và template cần nhìn thấy cùng dữ liệu, chúng phải được cấu hình để dùng chung adapter và cấu hình mapping tương ứng.

## Adapter quyết định cách lưu trữ

`KeyValueAdapter` là ranh giới giữa API Spring Data KeyValue và backend. Adapter nhận các thao tác như ghi, đọc, kiểm tra hoặc xóa theo keyspace và key, rồi thực hiện chúng bằng cơ chế mà backend cung cấp.

Với `MapKeyValueAdapter`, dữ liệu được giữ trong bộ nhớ của tiến trình. Có thể hình dung cấu trúc logic của nó là một map các keyspace, trong đó mỗi keyspace chứa các cặp key–value. Đây là cách hình dung để hiểu mô hình; cấu trúc nội bộ cụ thể thuộc về implementation của adapter.

Adapter cho backend khác có thể ánh xạ cùng một entity và keyspace sang cấu trúc vật lý khác. Nhờ abstraction này, repository và phần lớn mã domain có thể giữ nguyên khi thay đổi adapter, nhưng khả năng truy vấn, hiệu năng, tính nhất quán và độ bền vẫn phụ thuộc backend mới.

## Vòng đời dữ liệu với Map adapter

Map adapter hữu ích cho ví dụ học tập, thử nghiệm và các tình huống dữ liệu chỉ cần tồn tại trong thời gian tiến trình chạy. Tuy nhiên, dữ liệu trong map không tự trở thành dữ liệu bền vững:

- Dữ liệu nằm trong bộ nhớ của tiến trình; khi tiến trình dừng hoặc khởi động lại, map được tạo lại thì dữ liệu trước đó không còn.
- Mỗi instance ứng dụng có vùng nhớ riêng. Nhiều replica không tự chia sẻ cùng một map.
- Dữ liệu tăng liên tục sẽ chiếm thêm bộ nhớ. Ứng dụng cần có cách giới hạn, xóa hoặc tái tạo dữ liệu phù hợp.
- Không nên mặc định có transaction, khóa phân tán, TTL, chỉ mục hay bảo đảm truy vấn như ở một hệ quản trị cơ sở dữ liệu. Các đặc tính này phải được xác nhận từ adapter và backend đang sử dụng.

Thao tác xóa một entity nhắm đến cặp key–value tương ứng theo metadata của entity. Việc xóa toàn bộ một keyspace, dọn dữ liệu hết hạn hoặc phục hồi sau sự cố phụ thuộc API và khả năng của adapter cụ thể. Với Map adapter, vòng đời của dữ liệu gắn với vòng đời của map trong bộ nhớ.

## Cách suy nghĩ khi thiết kế

Khi mô hình hóa một entity cho Spring Data KeyValue, hãy lần lượt trả lời các câu hỏi sau:

1. Entity thuộc nhóm dữ liệu nào? Chọn keyspace phản ánh nhóm đó và giữ tên ổn định trong suốt vòng đời dữ liệu.
2. Thuộc tính nào định danh duy nhất một entity trong keyspace? Đánh dấu thuộc tính đó bằng `@Id` và bảo đảm quy tắc tạo ID không gây trùng.
3. Các trường nào tạo thành value? Chọn kiểu dữ liệu và quy tắc mapping phù hợp với adapter.
4. Ứng dụng cần thao tác ở mức nào? Dùng repository cho thao tác gắn với entity; dùng `KeyValueTemplate` khi cần API key-value trực tiếp.
5. Dữ liệu cần tồn tại bao lâu và được chia sẻ giữa bao nhiêu instance? Chọn adapter có độ bền và phạm vi chia sẻ đáp ứng yêu cầu đó.

Một lỗi thiết kế thường gặp là xem key như một định danh toàn cục mà bỏ qua keyspace. Hãy luôn xét cặp `(keyspace, key)` khi phân tích vị trí của dữ liệu. Một lỗi khác là cho rằng repository quyết định độ bền dữ liệu; trên thực tế, repository chỉ cung cấp giao diện truy cập, còn adapter và backend quyết định dữ liệu được lưu ở đâu và tồn tại trong bao lâu.

Khi hiểu rõ quan hệ giữa entity, keyspace, key, value, repository, template và adapter, ta có thể đọc được luồng dữ liệu từ lớp domain đến backend. Đây cũng là nền tảng để thực hành lưu dữ liệu trong Map, viết truy vấn, thay adapter và đánh giá giới hạn của lưu trữ trong bộ nhớ ở các bài tiếp theo.
