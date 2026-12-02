# Đặt tên keyspace tường minh bằng `@KeySpace`

Trong Spring Data KeyValue, keyspace là vùng logic nhóm các mục dữ liệu có cùng mục đích lưu trữ. Một mục được định vị bằng cặp `(keyspace, key)`: keyspace xác định vùng dữ liệu, còn key thường được lấy từ thuộc tính ID của entity. Đặt tên keyspace tường minh giúp mô hình lưu trữ ổn định, dễ đọc và ít phụ thuộc vào tên lớp Java.

Annotation `@KeySpace` cho phép khai báo tên keyspace ngay trên persistent entity. Khi dùng `KeyValueRepository` hoặc `KeyValueTemplate`, Spring Data lấy metadata của entity để xác định keyspace tương ứng. Adapter sau đó ánh xạ thao tác tới cấu trúc lưu trữ cụ thể, chẳng hạn Map trong bộ nhớ hoặc một backend khác.

## 1. Keyspace giải quyết vấn đề gì?

Một kho key-value cần phân biệt các nhóm dữ liệu. Ví dụ, ứng dụng có thể lưu khách hàng, đơn hàng và sản phẩm:

```text
customers
  cus-101 -> Customer(...)
  cus-102 -> Customer(...)

orders
  ord-201 -> Order(...)
  ord-202 -> Order(...)

products
  prd-301 -> Product(...)
  prd-302 -> Product(...)
```

Trong ví dụ này, `customers`, `orders` và `products` là các keyspace. `cus-101`, `ord-201` và `prd-301` là key trong từng vùng. Hai đối tượng có thể dùng cùng một chuỗi ID nếu chúng nằm ở hai keyspace khác nhau, vì địa chỉ đầy đủ của mục dữ liệu bao gồm cả keyspace lẫn key.

Keyspace mang lại một ranh giới logic:

- Nhóm các entity cùng loại hoặc cùng mục đích truy cập.
- Tránh xung đột ID giữa các nhóm dữ liệu độc lập.
- Giúp repository và template biết vùng dữ liệu cần thao tác.
- Tạo quy ước rõ ràng khi kiểm thử, quan sát và bảo trì adapter.

Keyspace là khái niệm logic của Spring Data KeyValue. Không nên mặc định nó tương đương với table trong cơ sở dữ liệu quan hệ, collection trong một sản phẩm cụ thể, hay một file vật lý. Cách biểu diễn keyspace phụ thuộc adapter.

## 2. Khai báo tên tường minh bằng `@KeySpace`

Đặt `@KeySpace` trên lớp entity và truyền tên keyspace muốn sử dụng:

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

`@KeySpace("customers")` chỉ định tên keyspace là `customers`. `@Id` đánh dấu thuộc tính `id` dùng để định danh mỗi customer trong vùng đó. Hai thông tin có vai trò khác nhau: `@KeySpace` chọn vùng lưu trữ, còn `@Id` chọn mục dữ liệu trong vùng.

Một entity khác có thể khai báo keyspace riêng:

```java
@KeySpace("orders")
public class Order {

    @Id
    private String id;

    private String customerId;
    private OrderStatus status;

    // Constructor, getter và hành vi miền.
}
```

Khi đó, `Customer("101", ...)` và `Order("101", ...)` không nhất thiết trùng địa chỉ vì chúng nằm ở hai keyspace khác nhau: `(customers, 101)` và `(orders, 101)`.

## 3. Vì sao nên đặt tên tường minh?

Nếu không khai báo tên keyspace, Spring Data KeyValue sử dụng cơ chế phân giải keyspace dựa trên metadata và `KeySpaceResolver` được cấu hình. Cách phân giải mặc định thường gắn keyspace với kiểu entity. Điều này thuận tiện khi bắt đầu, nhưng có thể khiến tên vùng dữ liệu phụ thuộc vào tên lớp hoặc cấu hình mapping.

Khai báo tường minh bằng `@KeySpace` có một số lợi ích:

**Ổn định khi đổi tên lớp.** Nếu đổi `Customer` thành `AccountHolder` nhưng vẫn giữ `@KeySpace("customers")`, tên keyspace logic không cần đổi theo tên lớp.

**Dễ đọc khi xem mô hình.** Người đọc có thể nhận ra vùng lưu trữ ngay tại khai báo entity mà không phải lần theo resolver.

**Thống nhất quy ước giữa các module.** Các module có thể dùng chung quy ước tên keyspace theo miền nghiệp vụ, giảm nguy cơ tạo các tên không nhất quán.

**Giảm nhầm lẫn khi cấu hình adapter.** Khi kiểm thử hoặc quan sát store, tên keyspace phản ánh mục đích dữ liệu thay vì chi tiết tên package hay tên lớp.

Tên tường minh không tự tạo thêm độ bền, index, giao dịch hoặc phân vùng vật lý. Nó chỉ xác định namespace logic được dùng khi Spring Data thao tác với entity.

## 4. Quy ước đặt tên keyspace

Tên keyspace nên ngắn, ổn định và thể hiện được ý nghĩa dữ liệu. Một quy ước thực tế có thể dùng chữ thường, số và dấu gạch ngang:

| Tên đề xuất | Ý nghĩa |
|---|---|
| `customers` | Hồ sơ khách hàng |
| `orders` | Đơn hàng |
| `catalog-products` | Sản phẩm trong danh mục |
| `shopping-carts` | Giỏ hàng |
| `payment-attempts` | Lần thử thanh toán |

Khi chọn tên, nên lưu ý:

1. **Dùng danh từ theo miền nghiệp vụ.** `orders` dễ hiểu hơn một tên chung chung như `data` hoặc `objects`.
2. **Giữ quy ước nhất quán.** Nếu dùng số nhiều cho một nhóm, hãy dùng cùng quy tắc cho các nhóm khác.
3. **Tránh tên phụ thuộc môi trường.** Không nên đặt tên như `orders-dev` hoặc `orders-prod` trong entity nếu môi trường được quản lý bởi cấu hình backend.
4. **Tránh nhúng phiên bản vào tên khi không cần thiết.** Phiên bản schema thường được quản lý bằng metadata hoặc quy trình migration; tạo keyspace mới chỉ khi cần một vùng dữ liệu tách biệt.
5. **Kiểm tra giới hạn của adapter.** Một backend có thể giới hạn ký tự, độ dài hoặc cách chuẩn hóa tên. Chọn tập ký tự bảo thủ giúp dễ chuyển đổi giữa các adapter.

Ví dụ:

```java
@KeySpace("catalog-products")
public class Product {
    @Id
    private String id;

    private String sku;
    private String displayName;
}
```

`catalog-products` thể hiện nhóm dữ liệu sản phẩm của danh mục. Tên này có thể giữ ổn định ngay cả khi lớp Java được đổi tên hoặc chuyển package.

## 5. Dùng keyspace với repository

Repository sử dụng metadata entity để xác định loại dữ liệu cần thao tác:

```java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    List<Customer> findByName(String name);
}
```

Khi gọi repository, ứng dụng làm việc với entity `Customer`; Spring Data dùng mapping metadata của entity để xác định keyspace `customers` và ID kiểu `String`:

```java
Customer customer = new Customer(
    "cus-101",
    "Nguyen An",
    "an@example.test"
);

customerRepository.save(customer);

Customer loaded = customerRepository.findById("cus-101")
    .orElseThrow();

List<Customer> matches = customerRepository.findByName("Nguyen An");
```

Repository không cần nhận tên keyspace ở mỗi lời gọi. Keyspace được suy ra từ metadata của kiểu entity mà repository quản lý. Phương thức `findByName` là derived query; khả năng và hiệu năng truy vấn phụ thuộc query engine cùng adapter đang sử dụng.

## 6. Dùng keyspace với `KeyValueTemplate`

`KeyValueTemplate` phù hợp khi ứng dụng cần thao tác trực tiếp với entity mà không muốn khai báo repository cho từng kiểu:

```java
import org.springframework.data.keyvalue.core.KeyValueTemplate;

public class CustomerStore {

    private final KeyValueTemplate template;

    public CustomerStore(KeyValueTemplate template) {
        this.template = template;
    }

    public void save(Customer customer) {
        template.insert(customer);
    }

    public Customer find(String id) {
        return template.findById(id, Customer.class);
    }

    public void update(Customer customer) {
        template.update(customer);
    }

    public void delete(String id) {
        template.delete(id, Customer.class);
    }
}
```

Các thao tác nhận entity hoặc kiểu entity làm đầu vào. Nhờ metadata, template có thể xác định keyspace và ID tương ứng. Vì vậy, khi đổi `@KeySpace`, những thao tác template dựa trên entity đó cũng chuyển sang namespace mới.

Các ví dụ trên giả định `KeyValueTemplate` đã được cấu hình với adapter và mapping context phù hợp. Tên bean, cách khởi tạo template và adapter phụ thuộc cấu hình ứng dụng.

## 7. Nhiều entity dùng chung một keyspace

Có thể gán cùng một tên keyspace cho nhiều entity nếu chúng được thiết kế để dùng chung namespace:

```java
@KeySpace("catalog-items")
public class Book {
    @Id
    private String id;
    private String title;
}
```

```java
@KeySpace("catalog-items")
public class Device {
    @Id
    private String id;
    private String manufacturer;
}
```

Khi dùng chung keyspace, ID cần duy nhất trên toàn bộ vùng `catalog-items`. Ví dụ, `Book` có ID `item-101` và `Device` cũng có ID `item-101` sẽ cùng địa chỉ logic `(catalog-items, item-101)`. Một thao tác ghi có thể ghi đè mục trước đó hoặc tạo ra hành vi không mong muốn tùy adapter.

Nếu các kiểu dữ liệu không cần dùng chung namespace, hãy chọn tên keyspace riêng như `books` và `devices`. Việc mỗi kiểu có repository riêng không tự tạo keyspace riêng; tên `@KeySpace` mới xác định namespace logic.

Khi chia sẻ keyspace giữa nhiều kiểu, cần kiểm tra thêm cách adapter giữ runtime type, cách query engine lọc kết quả và cách repository chuyển đổi value khi đọc. Không nên giả định repository cho `Book` tự động loại bỏ mọi value thuộc `Device` trên tất cả adapter.

## 8. Đổi tên keyspace và tương thích dữ liệu

Tên keyspace là một phần của địa chỉ dữ liệu. Giả sử entity ban đầu dùng:

```java
@KeySpace("customers")
public class Customer {
    @Id
    private String id;
}
```

Sau đó đổi thành:

```java
@KeySpace("client-profiles")
public class Customer {
    @Id
    private String id;
}
```

Các thao tác đọc và ghi qua metadata mới sẽ dùng keyspace `client-profiles`. Dữ liệu cũ đang nằm trong `customers` không tự động chuyển sang tên mới. Với adapter lưu trữ bền vững, ứng dụng có thể không tìm thấy dữ liệu cũ dù ID vẫn giữ nguyên.

Trước khi đổi tên keyspace trong môi trường có dữ liệu, cần lập kế hoạch chuyển đổi:

1. Xác định adapter đang dùng và cách liệt kê hoặc đọc toàn bộ dữ liệu trong keyspace cũ.
2. Sao lưu dữ liệu nếu backend hỗ trợ và xác định thời gian chuyển đổi.
3. Đọc từng mục ở namespace cũ và ghi sang namespace mới, bảo toàn ID cùng các thuộc tính cần thiết.
4. Kiểm tra số lượng, nội dung và khả năng đọc dữ liệu bằng phiên bản ứng dụng mới.
5. Chuyển luồng đọc/ghi sang keyspace mới; chỉ dọn vùng cũ khi đã xác nhận không còn consumer cần dùng.

Với Map adapter chỉ giữ dữ liệu trong bộ nhớ, khởi động lại tiến trình thường làm mất dữ liệu nên migration có thể không cần thiết cho dữ liệu tạm. Tuy nhiên, nếu ứng dụng nạp dữ liệu ban đầu hoặc có cơ chế snapshot riêng, vẫn cần cập nhật nguồn nạp và các bước khôi phục tương ứng.

## 9. Keyspace không phải ranh giới bảo mật

Tên keyspace giúp tổ chức dữ liệu, nhưng không tự cung cấp kiểm soát truy cập. Việc đặt dữ liệu nhạy cảm vào keyspace riêng không có nghĩa người dùng khác không thể truy cập dữ liệu đó. Quyền truy cập phải được thực thi ở tầng ứng dụng, adapter hoặc backend có hỗ trợ bảo mật.

Tương tự, không nên dùng `@KeySpace` tĩnh để tạo namespace động theo từng người dùng hoặc tenant. Annotation mô tả metadata của entity và thường có giá trị cố định trong mã nguồn. Với ứng dụng đa tenant, cần thiết kế cơ chế phân vùng tenant rõ ràng, chẳng hạn đưa tenant ID vào key theo quy tắc thống nhất hoặc dùng store/adapter có hỗ trợ namespace tenant. Phải bảo đảm kiểm tra quyền ở mọi thao tác để tránh truy cập chéo tenant.

## 10. Quan hệ giữa keyspace và adapter Map

Với Map adapter, keyspace thường được biểu diễn bằng một Map chứa các cặp key–value. Có thể hình dung:

```text
MapKeyValueAdapter
  ├── customers -> Map<String, Customer>
  ├── orders    -> Map<String, Order>
  └── products  -> Map<String, Product>
```

Đây là hình dung logic về cách phân vùng dữ liệu; cấu trúc nội bộ cụ thể phụ thuộc implementation của adapter. Trong cấu hình Map lưu trong JVM:

- Các mục trong Map tồn tại theo vòng đời của store và tiến trình.
- Dữ liệu thường mất khi tiến trình dừng hoặc khởi động lại.
- Mỗi instance ứng dụng có Map riêng nếu không có cơ chế chia sẻ khác.
- `ConcurrentHashMap` hỗ trợ truy cập đồng thời ở cấp cấu trúc Map, nhưng không tự bảo đảm giao dịch nguyên tử cho chuỗi thao tác nghiệp vụ trên nhiều key.

Đặt tên keyspace rõ ràng giúp hiểu và kiểm thử cấu trúc dữ liệu, nhưng không thay đổi giới hạn độ bền của adapter Map. Nếu dữ liệu cần tồn tại lâu dài hoặc được chia sẻ giữa nhiều instance, hãy chọn backend có các bảo đảm phù hợp.

## 11. Kiểm thử ánh xạ keyspace

Một kiểm thử tích hợp nên xác minh rằng entity được lưu và đọc lại qua đúng keyspace đã khai báo. Ví dụ với repository:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CustomerRepositoryTest {

    @Autowired
    CustomerRepository repository;

    @Test
    void savesAndLoadsCustomerById() {
        Customer customer = new Customer(
            "cus-test-1", "Test User", "test@example.test"
        );

        repository.save(customer);

        assertThat(repository.findById("cus-test-1"))
            .contains(customer);
    }
}
```

Đây là ví dụ minh họa; test cần có cấu hình Spring và Map repository phù hợp. Nếu store được chia sẻ giữa các test, hãy dọn dữ liệu hoặc dùng ID riêng để tránh phụ thuộc thứ tự chạy.

Nên bổ sung các trường hợp:

1. Lưu hai entity ở hai keyspace khác nhau nhưng có cùng ID và xác nhận chúng không ghi đè nhau.
2. Lưu hai entity cùng keyspace và cùng ID để xác nhận quy tắc xung đột của adapter; ứng dụng nên ngăn trường hợp vi phạm.
3. Kiểm tra thao tác `findById`, `update` và `delete` dùng đúng entity type cùng keyspace.
4. Nếu đổi tên keyspace, kiểm tra quy trình migration hoặc xác nhận rõ dữ liệu cũ được xử lý như thế nào.
5. Chạy kiểm thử với adapter thật sẽ dùng ở môi trường triển khai, vì Map adapter không đại diện cho mọi đặc tính của backend khác.

## 12. Những lỗi thường gặp

**Nhầm `@KeySpace` với `@Id`.** `@KeySpace` chọn vùng dữ liệu; `@Id` xác định mục dữ liệu trong vùng. Một entity thường cần cả hai khái niệm để địa chỉ lưu trữ rõ ràng.

**Đổi tên lớp và vô tình đổi namespace.** Nếu dựa vào resolver mặc định, tên lớp có thể ảnh hưởng keyspace. Dùng `@KeySpace` tường minh khi muốn giữ namespace ổn định qua refactor.

**Dùng chung keyspace nhưng ID chỉ duy nhất theo lớp.** Khi hai entity cùng keyspace, ID phải duy nhất trong toàn vùng để tránh va chạm.

**Cho rằng keyspace là table hoặc collection vật lý.** Đây là namespace logic; adapter quyết định cách biểu diễn thực tế.

**Đổi giá trị annotation mà không chuyển dữ liệu.** Keyspace mới tạo ra địa chỉ logic khác. Dữ liệu cũ không tự di chuyển.

**Coi keyspace là cơ chế phân quyền.** Tên namespace không thay thế xác thực, phân quyền hoặc cách ly tenant.

## 13. Checklist trước khi chốt tên keyspace

- Tên keyspace mô tả đúng nhóm dữ liệu và tuân theo quy ước chung.
- Entity được gắn `@KeySpace` tường minh khi cần namespace ổn định.
- Thuộc tính `@Id` có kiểu phù hợp với repository và giá trị ID ổn định.
- Nếu nhiều entity dùng chung keyspace, quy tắc ID duy nhất được áp dụng trên toàn vùng.
- Adapter hỗ trợ tên keyspace đã chọn và hành vi truy vấn mong muốn.
- Các thay đổi tên keyspace có kế hoạch migration nếu dữ liệu cần được giữ lại.
- Quyền truy cập và phân vùng tenant được kiểm soát độc lập với tên keyspace.
- Kiểm thử xác nhận thao tác repository/template đi tới đúng vùng dữ liệu.

Đặt tên keyspace tường minh bằng `@KeySpace` giúp Spring Data KeyValue ánh xạ entity tới một namespace có ý nghĩa và ổn định. Khi kết hợp tên keyspace rõ ràng với ID phù hợp, repository dễ hiểu và các thay đổi mô hình lưu trữ dễ được đánh giá hơn.
