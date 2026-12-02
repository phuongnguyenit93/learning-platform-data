# Phân biệt Map bao ngoài và Map chứa dữ liệu từng keyspace

Map adapter của Spring Data KeyValue tổ chức dữ liệu theo mô hình Map lồng nhau. Map bao ngoài dùng để tìm vùng dữ liệu theo tên keyspace; mỗi giá trị của Map bao ngoài là một Map bên trong, nơi lưu các cặp ID và đối tượng tương ứng. Phân biệt hai lớp Map này giúp hiểu cách entity được định vị, vì sao hai keyspace có thể dùng cùng một ID, và giới hạn của kho dữ liệu trong bộ nhớ.

Trong Spring Data KeyValue, entity được ánh xạ tới một keyspace và một ID. `@KeySpace` xác định tên keyspace, còn `@Id` xác định khóa của entity bên trong keyspace đó. `MapKeyValueAdapter` dùng cấu trúc Map để thực hiện các thao tác lưu trữ. `KeyValueTemplate` và repository làm việc ở mức entity, còn adapter xử lý cấu trúc Map phía dưới.

## 1. Hai lớp Map có hai vai trò khác nhau

Có thể hình dung cấu trúc dữ liệu của Map adapter bằng kiểu tổng quát sau:

```java
Map<Object, Map<Object, Object>> store;
```

Đây là mô hình khái niệm để giải thích cách phân vùng dữ liệu. Nó gồm hai cấp:

- **Map bao ngoài (`store`)**: ánh xạ tên keyspace tới Map chứa dữ liệu của keyspace đó.
- **Map bên trong**: ánh xạ ID của entity tới value tương ứng.

Ví dụ, một ứng dụng có hai keyspace `customers` và `orders`:

```text
Map bao ngoài: store
│
├── "customers" ──> Map bên trong của customers
│                   ├── "cus-101" -> Customer(...)
│                   └── "cus-102" -> Customer(...)
│
└── "orders" ─────> Map bên trong của orders
                    ├── "ord-201" -> Order(...)
                    └── "ord-202" -> Order(...)
```

Map bao ngoài không trực tiếp lưu từng `Customer` hoặc `Order`. Nó đóng vai trò chỉ mục để tìm đúng Map con. Map bên trong mới là nơi chứa các mục dữ liệu của keyspace: key của Map con là ID, value là đối tượng hoặc biểu diễn dữ liệu mà adapter nhận được.

## 2. Map bao ngoài: phân vùng theo keyspace

Mỗi key trong Map bao ngoài đại diện cho một keyspace. Ví dụ:

```java
Map<Object, Map<Object, Object>> store = new ConcurrentHashMap<>();

store.put("customers", new ConcurrentHashMap<>());
store.put("orders", new ConcurrentHashMap<>());
```

Khi cần thao tác với entity `Customer`, adapter xác định keyspace `customers` từ metadata mapping, sau đó tìm Map con tương ứng trong Map bao ngoài. Với `Order`, adapter tìm Map con `orders`.

Tên keyspace thường đến từ metadata của entity, ví dụ `@KeySpace("customers")`, hoặc từ cơ chế phân giải keyspace mặc định nếu entity không chỉ định tên tường minh. Bởi vậy, tên keyspace là một phần quan trọng của địa chỉ lưu trữ.

Map bao ngoài giúp các vùng dữ liệu độc lập cùng tồn tại trong một adapter. Hai keyspace khác nhau có thể chứa cùng một ID mà không trùng địa chỉ:

```text
store["customers"]["101"] -> Customer(id="101")
store["orders"]["101"]    -> Order(id="101")
```

Hai mục trên nằm trong hai Map con khác nhau. Địa chỉ đầy đủ là `(keyspace, id)`, không phải chỉ riêng ID.

## 3. Map bên trong: lưu mục theo ID

Mỗi Map con chịu trách nhiệm lưu dữ liệu của một keyspace. Key của Map con là ID được lấy từ thuộc tính đánh dấu `@Id`; value là nội dung của entity.

```java
Map<Object, Object> customers = new ConcurrentHashMap<>();

customers.put("cus-101", new Customer(
    "cus-101", "Nguyen An", "an@example.test"
));

customers.put("cus-102", new Customer(
    "cus-102", "Tran Mai", "mai@example.test"
));
```

Ở đây, `customers` là Map bên trong. Nó không cần biết về các keyspace khác; nó chỉ quản lý các ID trong vùng `customers`.

Nếu ghi một value khác bằng cùng ID trong cùng Map con, mục có ID đó sẽ được thay thế theo ngữ nghĩa `Map.put`. Vì vậy, ID phải duy nhất trong một keyspace. Nếu hai loại entity cùng dùng chung keyspace, quy tắc ID phải được bảo đảm trên toàn bộ keyspace, không chỉ riêng từng lớp.

## 4. Ánh xạ entity vào hai lớp Map

Ví dụ entity `Customer`:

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
}
```

Hai annotation tham gia vào hai bước định vị khác nhau:

1. `@KeySpace("customers")` cho biết cần truy cập Map con nào trong Map bao ngoài.
2. `@Id` trên `id` cho biết cần đọc, ghi hoặc xóa key nào trong Map con đó.

Với entity `Order`:

```java
@KeySpace("orders")
public class Order {

    @Id
    private String id;

    private String customerId;
    private OrderStatus status;
}
```

Địa chỉ của một entity có thể được mô tả như sau:

| Entity | Keyspace (Map ngoài) | ID (Map trong) | Địa chỉ logic |
|---|---|---|---|
| Customer | `customers` | `cus-101` | `(customers, cus-101)` |
| Order | `orders` | `ord-201` | `(orders, ord-201)` |
| Product | `products` | `prd-301` | `(products, prd-301)` |

## 5. Luồng lưu một entity

Khi ứng dụng lưu một `Customer`, các bước logic diễn ra như sau:

1. Repository hoặc `KeyValueTemplate` nhận entity.
2. Mapping metadata xác định keyspace của entity và đọc giá trị ID.
3. Adapter tìm Map con của keyspace trong Map bao ngoài.
4. Nếu Map con chưa tồn tại, adapter tạo hoặc khởi tạo Map cho keyspace theo cơ chế của implementation.
5. Adapter ghi value vào Map con tại key bằng ID.

Có thể mô phỏng phần cốt lõi bằng Java thuần:

```java
Map<Object, Map<Object, Object>> store = new ConcurrentHashMap<>();

void put(String keyspace, Object id, Object value) {
    Map<Object, Object> entries = store.computeIfAbsent(
        keyspace,
        ignored -> new ConcurrentHashMap<>()
    );

    entries.put(id, value);
}
```

Đoạn mã chỉ minh họa cấu trúc Map lồng nhau. Trong ứng dụng Spring Data, `MapKeyValueAdapter` thực hiện công việc này và nhận thông tin keyspace, ID từ tầng template/mapping; thông thường ta không tự viết phương thức `put` như trên.

Ví dụ dùng repository:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

```java
Customer customer = new Customer(
    "cus-101", "Nguyen An", "an@example.test"
);

customerRepository.save(customer);
```

Repository làm việc với `Customer`; adapter chịu trách nhiệm chọn Map ngoài `customers` và Map trong có key `cus-101`.

## 6. Luồng đọc, cập nhật và xóa

Các thao tác đều đi qua hai cấp Map:

| Thao tác | Map bao ngoài | Map bên trong |
|---|---|---|
| Tìm theo ID | Tìm Map của keyspace | Lấy value theo ID |
| Lưu mới | Tìm hoặc tạo Map của keyspace | Thêm cặp ID–value |
| Cập nhật | Tìm Map của keyspace | Thay value tại ID tương ứng |
| Xóa | Tìm Map của keyspace | Xóa entry có ID tương ứng |
| Đếm mục trong keyspace | Tìm Map của keyspace | Lấy số entry của Map con |
| Liệt kê mục | Tìm Map của keyspace | Duyệt các value trong Map con |

Ví dụ tìm một customer:

```java
Customer customer = customerRepository.findById("cus-101")
    .orElseThrow();
```

Về mặt cấu trúc, adapter tìm `store.get("customers")`, sau đó tìm `entries.get("cus-101")`. Tầng repository trả kết quả theo kiểu entity mà ứng dụng yêu cầu.

Khi xóa:

```java
customerRepository.deleteById("cus-101");
```

Adapter xác định Map con `customers` và xóa entry có key `cus-101`. Việc Map con rỗng có được giữ lại hay loại khỏi Map bao ngoài phụ thuộc implementation; không nên dựa vào việc một keyspace tự biến mất sau khi xóa entry cuối cùng nếu chưa kiểm tra hành vi cụ thể.

## 7. Vì sao không gộp tất cả entity vào một Map duy nhất?

Nếu chỉ có một Map chứa tất cả entity, ứng dụng cần một quy tắc key toàn cục để tránh trùng ID giữa các loại dữ liệu. Ví dụ customer có ID `101` và order cũng có ID `101` sẽ cạnh tranh cùng một key.

Map lồng nhau giải quyết việc phân vùng đó bằng keyspace:

```text
Một Map phẳng:
  "101" -> Customer(...)
  "101" -> Order(...)       // cùng key, xung đột

Map lồng nhau:
  "customers" -> { "101" -> Customer(...) }
  "orders"    -> { "101" -> Order(...) }
```

Hai Map con tách biệt nên có thể sử dụng cùng chuỗi ID. Cách tổ chức này cũng giúp adapter thực hiện các thao tác như đếm hoặc liệt kê trong phạm vi một keyspace mà không cần trộn toàn bộ loại entity.

Tuy nhiên, nếu nhiều entity cố ý dùng chung keyspace, chúng cũng dùng chung Map con. Khi đó, ID phải duy nhất giữa các entity đó và ứng dụng cần xem xét cách truy vấn, lọc kiểu dữ liệu cũng như khôi phục đúng loại value.

## 8. Kiểu Map được sử dụng cho store

Map adapter có thể được cấu hình với kiểu Map phù hợp. Trong cấu hình mặc định, Map implementation thường dùng là `ConcurrentHashMap`. Khi kích hoạt Map repository, có thể chỉ định `mapType`:

```java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
    basePackages = "com.example.catalog.repository",
    mapType = ConcurrentHashMap.class
)
public class MapRepositoryConfiguration {
}
```

`mapType` cho phép chọn implementation Map mà adapter sử dụng. Cần chọn một kiểu tương thích với cách adapter thao tác trên store. Ví dụ, `ConcurrentHashMap` hỗ trợ truy cập đồng thời ở cấp cấu trúc Map; một `HashMap` thông thường không cung cấp bảo đảm thread-safe khi nhiều luồng cùng đọc và ghi.

Không nên chỉ nhìn vào tên `ConcurrentHashMap` rồi kết luận toàn bộ thao tác nghiệp vụ đã an toàn khi chạy đồng thời. Một thao tác như đọc entity, thay đổi nhiều thuộc tính rồi ghi lại là chuỗi nhiều bước; Map thread-safe không tự làm chuỗi này trở thành một giao dịch nguyên tử.

## 9. Map bao ngoài và Map bên trong có cùng kiểu không?

Về mặt khái niệm, hai lớp Map có nhiệm vụ khác nhau, nhưng implementation có thể dùng cùng một loại Map cho cả hai cấp. Ví dụ, cả Map bao ngoài lẫn các Map con đều có thể là `ConcurrentHashMap`.

```text
ConcurrentHashMap (bao ngoài)
  ├── "customers" -> ConcurrentHashMap (bên trong)
  ├── "orders"    -> ConcurrentHashMap (bên trong)
  └── "products"  -> ConcurrentHashMap (bên trong)
```

Điều này không có nghĩa chúng là một Map duy nhất. Mỗi Map có tập key và value riêng:

- Map ngoài có key là tên keyspace, value là một Map khác.
- Map trong có key là ID, value là dữ liệu entity.

Khi thay kiểu Map, cần xem tài liệu và implementation của phiên bản Spring Data KeyValue đang dùng để biết adapter áp dụng kiểu đó cho store và các Map con như thế nào. Không nên tự giả định một `mapType` bất kỳ sẽ có cùng hiệu năng hoặc đặc tính đồng thời ở mọi cấp.

## 10. Vòng đời dữ liệu trong Map adapter

Map adapter lưu dữ liệu trong bộ nhớ của tiến trình. Cấu trúc Map bao ngoài và các Map con thường tồn tại theo vòng đời của adapter hoặc application context đã tạo chúng.

Các hệ quả quan trọng:

- **Khởi động ứng dụng:** store mới thường bắt đầu rỗng, trừ khi ứng dụng chủ động nạp dữ liệu ban đầu.
- **Trong thời gian chạy:** các lần lưu và cập nhật thay đổi Map trong bộ nhớ.
- **Dừng tiến trình:** dữ liệu trong các Map không tự được ghi ra đĩa.
- **Khởi động lại:** store mới không tự khôi phục các entry của tiến trình trước.
- **Nhiều instance:** mỗi JVM thường có Map bao ngoài và các Map con riêng; dữ liệu không tự đồng bộ giữa các instance.

Do đó, Map adapter phù hợp với demo, kiểm thử, cache hoặc dữ liệu tạm thời có thể tạo lại. Nếu dữ liệu cần tồn tại lâu dài, được chia sẻ giữa nhiều instance hoặc cần phục hồi sau sự cố, hãy chọn backend bền vững phù hợp.

## 11. Giới hạn về đồng thời và tính nhất quán

Sử dụng `ConcurrentHashMap` giúp các thao tác trên cấu trúc Map được hỗ trợ đồng thời theo hợp đồng của lớp đó. Tuy nhiên, cần phân biệt ba cấp độ:

1. **An toàn cấu trúc:** Map có thể được truy cập từ nhiều luồng theo bảo đảm của implementation.
2. **Nguyên tử một thao tác:** một lời gọi Map như `put`, `get` hoặc `remove` có đặc tính đồng thời do implementation quy định.
3. **Nguyên tử nghiệp vụ:** nhiều bước đọc–kiểm tra–thay đổi–ghi cùng tạo thành một đơn vị nhất quán. Điều này không tự có chỉ vì Map là concurrent.

Ví dụ, hai request cùng đọc một đơn hàng, cùng giảm số lượng rồi cùng ghi lại có thể dẫn đến mất cập nhật nếu không có cơ chế đồng bộ hoặc kiểm soát phiên bản ở tầng ứng dụng/adapter. Map adapter không nên được xem là hệ quản trị giao dịch chỉ vì dùng `ConcurrentHashMap`.

Ngoài ra, hai Map con khác nhau có thể được thao tác độc lập về mặt cấu trúc, nhưng một nghiệp vụ cập nhật cả customer lẫn order vẫn là thao tác nhiều keyspace. Không nên giả định adapter cung cấp giao dịch xuyên keyspace.

## 12. Truy vấn và chi phí khi số lượng dữ liệu tăng

Map bên trong lưu các entry theo ID. Tìm trực tiếp theo ID có thể sử dụng thao tác tra cứu của Map. Truy vấn theo thuộc tính khác, ví dụ `findByEmail`, phụ thuộc query engine và adapter; nếu không có chỉ mục bổ sung, việc tìm kiếm có thể cần duyệt qua nhiều value.

Map lồng nhau giúp phân vùng dữ liệu theo keyspace, nhưng không tự tạo index cho mọi thuộc tính. Khi một keyspace chứa rất nhiều entity, cần đánh giá:

- Số lượng entry trong Map con.
- Tần suất truy vấn theo ID so với truy vấn theo thuộc tính.
- Chi phí duyệt và lọc value.
- Dung lượng heap cần thiết để giữ Map ngoài, Map con và entity.
- Tần suất cập nhật, xóa và tạo mới keyspace.

Map adapter thường phù hợp với tập dữ liệu vừa và nhỏ, dữ liệu tạm thời hoặc bài tập cần quan sát cơ chế key-value. Với dữ liệu lớn hoặc yêu cầu truy vấn đa dạng, nên đánh giá backend có chỉ mục và khả năng lưu trữ phù hợp hơn.

## 13. Kiểm thử cấu trúc keyspace

Kiểm thử nên xác nhận rằng cùng ID ở hai keyspace không ghi đè nhau và cùng ID trong một keyspace được xử lý theo đúng quy tắc.

Ví dụ về tình huống cần kiểm tra:

```java
@Test
void sameIdCanExistInDifferentKeyspaces() {
    customerRepository.save(new Customer(
        "101", "Nguyen An", "an@example.test"
    ));

    orderRepository.save(new Order(
        "101", "101", OrderStatus.NEW
    ));

    assertThat(customerRepository.findById("101")).isPresent();
    assertThat(orderRepository.findById("101")).isPresent();
}
```

Đây là ví dụ minh họa với hai entity có keyspace riêng và hai repository đã được cấu hình. Test thực tế cần tạo application context cùng Map adapter tương ứng.

Nên kiểm tra thêm:

1. Ghi nhiều entity trong cùng keyspace và xác nhận từng ID đọc lại đúng value.
2. Ghi cùng ID ở hai keyspace và xác nhận hai entity độc lập.
3. Ghi cùng ID hai lần trong cùng keyspace để xác định rõ hành vi thay thế; ứng dụng cần quyết định có cho phép cập nhật hay phải từ chối trùng ID.
4. Xóa một entry và xác nhận các entry khác trong cùng Map con vẫn còn.
5. Xóa entry trong một keyspace và xác nhận Map con của keyspace khác không bị ảnh hưởng.
6. Khởi tạo context mới để xác nhận dữ liệu trong bộ nhớ không được coi là dữ liệu bền vững.

## 14. Những nhầm lẫn thường gặp

**Cho rằng Map bao ngoài chứa trực tiếp tất cả entity.** Map ngoài chỉ ánh xạ keyspace tới Map con. Entry entity nằm trong Map tương ứng với keyspace.

**Cho rằng mỗi repository luôn có một Map riêng.** Map con được xác định theo keyspace. Hai repository dùng chung keyspace có thể cùng thao tác trên một vùng dữ liệu.

**Cho rằng ID là duy nhất trên toàn adapter.** ID chỉ cần duy nhất trong phạm vi keyspace nếu địa chỉ dữ liệu được xác định bằng cặp `(keyspace, ID)`. Hai keyspace khác nhau có thể có cùng ID.

**Cho rằng Map con là một bảng vật lý.** Map con là cấu trúc trong bộ nhớ của adapter. Nó không tương đương với table hoặc collection bền vững trong backend khác.

**Cho rằng `ConcurrentHashMap` cung cấp giao dịch.** Nó hỗ trợ truy cập đồng thời ở cấp Map, không tự bảo vệ bất biến nghiệp vụ qua nhiều thao tác.

**Cho rằng dữ liệu Map tồn tại sau restart.** Nếu không có cơ chế snapshot hoặc nạp dữ liệu riêng, Map trong JVM mất khi tiến trình kết thúc.

## 15. Checklist khi đọc cấu trúc Map adapter

- Map bao ngoài được hiểu là ánh xạ `keyspace -> Map con`.
- Mỗi Map con được hiểu là ánh xạ `ID -> value`.
- `@KeySpace` hoặc resolver xác định key dùng để truy cập Map ngoài.
- `@Id` xác định key trong Map con.
- ID trùng ở hai keyspace khác nhau không trùng địa chỉ logic.
- ID trùng trong cùng keyspace cần có quy tắc xử lý rõ ràng.
- Kiểu Map được cấu hình phù hợp với yêu cầu truy cập đồng thời.
- Không giả định Map thread-safe đồng nghĩa với giao dịch nghiệp vụ nguyên tử.
- Không xem Map trong JVM là kho lưu trữ bền vững hoặc dùng chung giữa các instance.

Khi phân biệt đúng Map bao ngoài và Map chứa dữ liệu từng keyspace, ta có thể lần theo một thao tác từ entity tới đúng vùng dữ liệu: metadata xác định keyspace, ID xác định entry trong Map con, còn Map adapter thực hiện thao tác trên cấu trúc lưu trữ tương ứng.
