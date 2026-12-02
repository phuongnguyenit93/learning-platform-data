# Keyspace mặc định suy ra từ tên lớp

## Bối cảnh

Trong Spring Data KeyValue, dữ liệu được tổ chức thành các nhóm logic gọi là keyspace. Mỗi entity được lưu trong một keyspace và được định vị bằng key, thường là giá trị của thuộc tính được đánh dấu `@Id`. Khi một entity không khai báo keyspace tường minh, Spring Data KeyValue cần một quy tắc để xác định nhóm dữ liệu mà entity đó thuộc về.

Với cấu hình mặc định, keyspace được suy ra từ tên lớp entity thông qua cơ chế phân giải keyspace. Vì vậy, tên lớp không chỉ ảnh hưởng cách mã nguồn được tổ chức; nó còn có thể trở thành một phần của namespace dữ liệu. Hiểu quy tắc này giúp tránh nhầm lẫn khi đọc dữ liệu, đổi tên lớp hoặc tổ chức nhiều loại entity trong cùng một ứng dụng.

Module `SPRING_DATA_KEY_VALUE` sử dụng entity, keyspace, `KeyValueTemplate` và repository để làm việc với dữ liệu dạng khóa–giá trị. Bài này tập trung vào keyspace mặc định, cách nó được sử dụng khi thao tác dữ liệu và cách cố định tên keyspace khi muốn namespace ổn định qua các lần refactor.

## 1. Keyspace và key khác nhau như thế nào?

Keyspace là tên không gian logic chứa các phần tử cùng loại hoặc cùng mục đích. Key là định danh của một phần tử bên trong keyspace đó. Value là đối tượng được lưu tại vị trí tương ứng.

Có thể hình dung cấu trúc như sau:

```text
Keyspace: Customer
    Key: customer-42  -> Value: Customer(id=customer-42, ...)
    Key: customer-43  -> Value: Customer(id=customer-43, ...)

Keyspace: PurchaseOrder
    Key: order-9001   -> Value: PurchaseOrder(id=order-9001, ...)
```

Keyspace tách các nhóm dữ liệu. Vì vậy, cùng một chuỗi key có thể xuất hiện trong hai keyspace khác nhau mà vẫn đại diện cho hai phần tử khác nhau. Ví dụ, `customer-42` trong `Customer` và `customer-42` trong `PurchaseOrder` không phải cùng một vị trí dữ liệu.

| Thành phần | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Keyspace | Dữ liệu thuộc nhóm nào? | `Customer` |
| Key | Phần tử nào trong nhóm? | `customer-42` |
| Value | Nội dung được lưu là gì? | Đối tượng `Customer` |

Keyspace không phải là thuộc tính `id`, cũng không phải tên package Java. Nó là namespace do tầng mapping và adapter sử dụng để nhóm dữ liệu.

## 2. Quy tắc keyspace mặc định

Khi entity không khai báo `@KeySpace`, Spring Data KeyValue sử dụng resolver mặc định dựa trên tên lớp. Trong cách phân giải theo tên lớp mặc định, keyspace thường là tên đơn giản của lớp entity (`Class.getSimpleName()`), giữ nguyên cách viết hoa/thường của tên đó.

Ví dụ:

```java
import org.springframework.data.annotation.Id;

public class Customer {

    @Id
    private String id;

    private String fullName;

    // Constructor, getter và setter được lược bớt.
}
```

Với entity `Customer` không có `@KeySpace`, keyspace mặc định được suy ra là `Customer`. Một entity khác tên `PurchaseOrder` sẽ có keyspace mặc định là `PurchaseOrder`.

```java
import org.springframework.data.annotation.Id;

public class PurchaseOrder {

    @Id
    private String id;

    private String status;

    // Constructor, getter và setter được lược bớt.
}
```

Tên keyspace được xác định từ kiểu entity, không phải từ giá trị ID. Thay đổi `customer-42` thành `customer-99` chỉ thay đổi key của bản ghi; đổi tên lớp `Customer` thành `Client` có thể làm thay đổi keyspace mặc định.

Quy tắc cụ thể thuộc về `KeySpaceResolver` được mapping context sử dụng. Nếu ứng dụng thay resolver mặc định bằng một resolver tùy chỉnh, kết quả phân giải có thể khác. Khi cần hiểu chính xác namespace trong một cấu hình cụ thể, hãy kiểm tra resolver được cấu hình cùng adapter và phiên bản Spring Data đang dùng.

## 3. Keyspace mặc định được dùng khi nào?

Khi repository thao tác với entity, Spring Data biết kiểu miền dữ liệu từ khai báo repository. Từ metadata của entity, framework xác định keyspace rồi sử dụng ID để đọc hoặc ghi value.

Ví dụ repository:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {
}
```

Khi gọi:

```java
customerRepository.save(customer);
customerRepository.findById("customer-42");
```

repository sử dụng metadata của `Customer` để xác định keyspace mặc định `Customer`, sau đó sử dụng ID của entity làm key. Mã gọi repository không cần truyền tên keyspace trong từng thao tác CRUD.

Với `KeyValueTemplate` hoặc `KeyValueOperations`, kiểu entity cũng được truyền vào các thao tác cần xác định loại dữ liệu:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;

public class CustomerStore {

    private final KeyValueOperations operations;

    public CustomerStore(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Customer find(String id) {
        return operations.findById(id, Customer.class).orElse(null);
    }

    public Customer insert(Customer customer) {
        return operations.insert(customer.getId(), customer);
    }
}
```

Trong các lời gọi này, `Customer.class` cung cấp kiểu entity để Spring Data xác định metadata và keyspace. ID là key của value. Nếu gọi cùng API với `PurchaseOrder.class`, framework sẽ sử dụng keyspace tương ứng với `PurchaseOrder`.

## 4. Sơ đồ phân giải keyspace

Luồng khái quát khi lưu một entity không khai báo keyspace tường minh:

```mermaid
flowchart TD
    A[Repository hoặc KeyValueTemplate] --> B[Nhận kiểu entity]
    B --> C[Đọc metadata entity]
    C --> D{Có @KeySpace?}
    D -->|Có| E[Lấy tên keyspace từ annotation]
    D -->|Không| F[KeySpaceResolver mặc định]
    F --> G[Suy ra từ tên lớp entity]
    E --> H[Xác định keyspace]
    G --> H
    H --> I[Lấy ID làm key]
    I --> J[Adapter đọc hoặc ghi value]
```

Đây là luồng khái niệm. Adapter thực tế chịu trách nhiệm lưu trữ và truy xuất dữ liệu; keyspace chỉ là namespace được truyền qua tầng truy cập dữ liệu.

## 5. Lợi ích của keyspace mặc định

Keyspace suy ra từ tên lớp giúp bắt đầu nhanh vì entity không cần khai báo thêm một tên namespace. Với ứng dụng nhỏ hoặc ví dụ học tập, quy tắc này giúp giảm cấu hình và làm rõ mối liên hệ giữa kiểu entity với nhóm dữ liệu.

Một số lợi ích cụ thể:

- **Ít cấu hình ban đầu:** tạo entity và đánh dấu `@Id` là đã có thể sử dụng quy tắc keyspace mặc định.
- **Dễ nhận diện:** tên keyspace gắn với loại entity, thuận tiện khi đọc log hoặc quan sát cấu trúc dữ liệu của adapter.
- **Nhất quán theo kiểu:** các thao tác repository cùng kiểu entity sử dụng cùng metadata keyspace.
- **Phù hợp cho thử nghiệm:** không cần quyết định namespace riêng cho từng entity trong ví dụ nhỏ.

Tuy nhiên, sự tiện lợi này đi kèm phụ thuộc vào tên lớp. Khi tên lớp thay đổi vì refactor, namespace có thể thay đổi theo.

## 6. Ảnh hưởng khi đổi tên lớp

Giả sử ban đầu ứng dụng có entity:

```java
public class Customer {
    @Id
    private String id;
}
```

Với resolver mặc định, dữ liệu được lưu trong keyspace `Customer`. Sau đó nhóm phát triển đổi tên lớp thành `Client`:

```java
public class Client {
    @Id
    private String id;
}
```

Nếu không có cấu hình keyspace tường minh, resolver mặc định có thể tạo namespace mới là `Client`. Dữ liệu cũ vẫn có thể nằm trong keyspace `Customer`, trong khi các thao tác mới tìm kiếm ở `Client`. Kết quả là ứng dụng không tìm thấy các bản ghi đã lưu trước đó dù ID không thay đổi.

Đây là rủi ro quan trọng khi dùng keyspace mặc định cho dữ liệu cần tồn tại lâu dài. Refactor tên lớp cần được xem như một thay đổi có thể ảnh hưởng tới định danh namespace, không chỉ là thay đổi cú pháp trong mã nguồn.

Trước khi đổi tên entity, hãy xác định:

1. Keyspace hiện tại được resolver phân giải thành tên gì.
2. Dữ liệu hiện hữu còn được lưu dưới namespace cũ hay không.
3. Các ứng dụng hoặc phiên bản code khác có đang đọc namespace đó không.
4. Cần giữ namespace cũ, chuyển dữ liệu sang namespace mới hay hỗ trợ đọc cả hai trong giai đoạn chuyển đổi.

Không nên đổi tên lớp rồi kỳ vọng dữ liệu tự động được di chuyển. Việc di chuyển cần một quy trình riêng, có kiểm tra số lượng bản ghi và khả năng đọc lại sau khi ghi.

## 7. Cố định keyspace bằng `@KeySpace`

Nếu muốn namespace ổn định khi đổi tên lớp, có thể khai báo tên keyspace tường minh bằng `@KeySpace`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String fullName;

    // Constructor, getter và setter được lược bớt.
}
```

Trong ví dụ này, keyspace là `customers`. Nếu lớp được đổi tên thành `Client` và annotation vẫn giữ `@KeySpace("customers")`, namespace vẫn là `customers` theo metadata được khai báo.

Tên tường minh phù hợp khi:

- Dữ liệu có vòng đời dài và tên namespace cần ổn định qua refactor.
- Nhiều entity cần tuân theo quy ước đặt tên namespace của miền nghiệp vụ.
- Cần tránh va chạm giữa các entity có cùng tên đơn giản.
- Muốn namespace trong code dễ đọc và gần với khái niệm nghiệp vụ hơn tên lớp Java.

Annotation tường minh cũng tạo ra trách nhiệm quản lý tên. Tránh thay đổi giá trị `@KeySpace` tùy tiện sau khi đã có dữ liệu. Nếu cần đổi, hãy lên kế hoạch migration như khi thay đổi keyspace mặc định.

## 8. Rủi ro trùng tên lớp

Giả sử một ứng dụng có hai entity ở hai package khác nhau:

```java
package com.example.crm.model;

public class Customer {
    @Id
    private String id;
}
```

```java
package com.example.billing.model;

public class Customer {
    @Id
    private String id;
}
```

Nếu resolver mặc định chỉ dùng tên lớp đơn giản, cả hai kiểu có thể được phân giải thành cùng keyspace `Customer`. Khi đó, các key giống nhau có nguy cơ xung đột hoặc dữ liệu của hai miền bị trộn trong cùng namespace, tùy adapter.

Để tránh vấn đề, hãy đặt tên keyspace khác nhau:

```java
@KeySpace("crm-customers")
public class Customer {
    // ...
}
```

```java
@KeySpace("billing-customers")
public class Customer {
    // ...
}
```

Tên namespace nên phản ánh miền sở hữu dữ liệu. Package Java không nhất thiết được dùng làm namespace mặc định, vì vậy không nên dựa vào việc hai lớp nằm ở package khác nhau để giả định keyspace sẽ khác nhau.

## 9. Chọn tên keyspace ổn định

Khi dùng `@KeySpace`, nên áp dụng quy tắc đặt tên nhất quán. Một số gợi ý:

- Dùng danh từ số nhiều hoặc danh từ miền nghiệp vụ có quy ước rõ ràng, ví dụ `customers`, `orders`, `inventory-items`.
- Dùng cùng một kiểu chữ và dấu phân cách trong toàn module.
- Tránh tên chung chung như `data`, `items` nếu có thể gây nhầm lẫn với namespace khác.
- Không đưa thông tin môi trường như `dev` hoặc `prod` vào tên keyspace nếu adapter và cấu hình môi trường đã quản lý phần phân tách đó.
- Không dùng tên lớp Java làm hợp đồng namespace lâu dài nếu lớp có khả năng được đổi tên thường xuyên.

Ví dụ một mô hình có tên namespace tường minh:

| Entity | Keyspace | Key ví dụ |
| --- | --- | --- |
| `Customer` | `customers` | `customer-42` |
| `PurchaseOrder` | `orders` | `order-9001` |
| `InventoryItem` | `inventory-items` | `sku-1007` |

Quy tắc đặt tên chỉ giúp tổ chức namespace. Nó không tự tạo ràng buộc duy nhất cho ID ngoài phạm vi mà adapter cung cấp và cũng không thay thế việc xác thực dữ liệu ở tầng nghiệp vụ.

## 10. Keyspace và vòng đời dữ liệu

Keyspace có thể được xem như một ranh giới logic để quản lý các value của một kiểu entity. Khi xóa một entity theo ID, adapter xóa value trong keyspace tương ứng. Khi xóa hoặc đổi tên một keyspace, ứng dụng cần biết chính xác adapter hỗ trợ thao tác nào và dữ liệu được quản lý ra sao.

Với Map adapter, các keyspace được biểu diễn qua cấu trúc Map trong bộ nhớ. Dữ liệu không tự tồn tại sau khi tiến trình dừng. Tên keyspace ổn định không làm cho dữ liệu trở nên bền vững; độ bền vẫn phụ thuộc backend.

Nếu ứng dụng cần thay đổi namespace, có thể triển khai migration theo hướng:

1. Xác định keyspace nguồn và keyspace đích.
2. Đọc các value từ namespace nguồn bằng cơ chế mà adapter hỗ trợ.
3. Ghi value sang namespace đích, giữ nguyên hoặc chuyển đổi key theo quy tắc đã định.
4. Đọc lại dữ liệu đích và so sánh số lượng, ID cùng các trường quan trọng.
5. Chuyển luồng đọc/ghi sang namespace mới sau khi xác minh.
6. Chỉ dọn namespace cũ khi đã có kế hoạch rollback và xác nhận không còn consumer sử dụng.

Các bước trên là quy trình thiết kế tổng quát. API di chuyển cụ thể phụ thuộc adapter; không phải adapter nào cũng cung cấp thao tác liệt kê hoặc đổi tên keyspace giống nhau.

## 11. Kiểm tra keyspace trong ứng dụng

Khi điều tra dữ liệu không được tìm thấy, nên kiểm tra keyspace trước khi kết luận ID bị mất:

- Xác nhận kiểu entity truyền vào `findById` hoặc được khai báo trong repository.
- Kiểm tra entity có `@KeySpace` hay không.
- Nếu không có annotation, xác định resolver nào đang được dùng và tên lớp được phân giải thành namespace nào.
- Nếu có annotation, kiểm tra giá trị annotation có khớp với namespace lúc ghi hay không.
- Kiểm tra ID có đúng kiểu và giá trị đã được lưu hay không.
- Xác nhận repository và `KeyValueTemplate` đang dùng cùng adapter/store nếu ứng dụng dùng cả hai.

Một tình huống thường gặp là repository đọc dữ liệu được ghi bởi template nhưng hai thành phần đã được cấu hình với hai Map store riêng. Khi đó, keyspace và ID có thể đều đúng nhưng dữ liệu vẫn không xuất hiện vì hai API không chia sẻ cùng vùng lưu trữ.

## 12. Tổng kết

Khi entity không khai báo `@KeySpace`, Spring Data KeyValue sử dụng cơ chế phân giải mặc định dựa trên tên lớp entity; với resolver mặc định dựa trên class name, namespace thường là tên đơn giản của lớp. Repository và `KeyValueTemplate` dựa vào metadata của kiểu entity để xác định keyspace, còn `@Id` xác định key của từng value.

Quy tắc mặc định thuận tiện cho thử nghiệm và mô hình nhỏ, nhưng tạo phụ thuộc giữa tên lớp và namespace dữ liệu. Đổi tên lớp có thể khiến ứng dụng chuyển sang keyspace mới và không đọc được dữ liệu cũ. Với dữ liệu dài hạn, namespace nghiệp vụ hoặc nhiều entity có thể trùng tên đơn giản, nên khai báo `@KeySpace` tường minh và giữ tên ổn định. Luôn kiểm tra resolver, adapter và store thực tế trước khi thay đổi namespace.
