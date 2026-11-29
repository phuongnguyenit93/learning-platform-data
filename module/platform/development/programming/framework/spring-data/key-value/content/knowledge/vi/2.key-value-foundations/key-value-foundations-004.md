# Mô hình đối tượng lưu trữ và ranh giới đối tượng gốc

Spring Data KeyValue cung cấp một mô hình truy cập dữ liệu dựa trên cặp khóa–giá trị. Khi thiết kế ứng dụng, ta cần xác định rõ đối tượng nào được lưu, khóa nào định danh đối tượng đó, và những đối tượng liên quan nào thuộc cùng một ranh giới nghiệp vụ. Các quyết định này ảnh hưởng trực tiếp đến cách tổ chức keyspace, cách dùng `KeyValueTemplate` hoặc repository, cũng như chi phí đọc và cập nhật dữ liệu.

Trong bài này, **đối tượng gốc** được hiểu theo khái niệm *aggregate root* của Domain-Driven Design (DDD): đối tượng có danh tính và chịu trách nhiệm bảo vệ các quy tắc nhất quán bên trong một aggregate. Đây là ranh giới thiết kế miền nghiệp vụ. Spring Data KeyValue hỗ trợ ánh xạ và lưu trữ đối tượng, còn việc xác định aggregate nào là một đơn vị nghiệp vụ vẫn thuộc về mô hình miền của ứng dụng.

## 1. Từ đối tượng miền đến cặp khóa–giá trị

Một kho key-value có thể được hình dung bằng ba thành phần:

- **Keyspace** là vùng logic chứa các mục dữ liệu cùng loại hoặc cùng mục đích.
- **Key** là định danh dùng để tìm một mục trong keyspace.
- **Value** là dữ liệu được lưu dưới key đó. Tùy adapter, value có thể được giữ dưới dạng đối tượng, được chuyển đổi hoặc được tuần tự hóa sang một biểu diễn khác.

Ví dụ, một đơn hàng có thể được định địa chỉ bằng cặp `(orders, ord-104)`:

```text
Keyspace: orders
Key:      ord-104
Value:    Order {
            id: "ord-104",
            customerId: "cus-17",
            status: "PAID",
            lines: [...]
          }
```

Cặp keyspace và key là cách mô tả logic. Định dạng vật lý của khóa, cách mã hóa value và cách tổ chức chỉ mục phụ thuộc vào adapter và cấu hình lưu trữ; không nên mặc định mọi backend đều ghép chúng thành một chuỗi như `orders:ord-104`.

Trong mô hình Spring Data KeyValue, mapping context đọc metadata của lớp miền để nhận biết persistent entity và các persistent property. Adapter thực hiện thao tác với kho dữ liệu. `KeyValueTemplate` cung cấp API thao tác ở mức template, còn repository cung cấp API hướng miền hơn cho từng loại đối tượng.

## 2. Ánh xạ keyspace và định danh

Hai thông tin quan trọng khi ánh xạ một đối tượng là keyspace và ID:

| Thành phần | Vai trò | Cách thể hiện thường dùng |
|---|---|---|
| Keyspace | Nhóm logic chứa các đối tượng | `@KeySpace` trên lớp |
| ID | Xác định một đối tượng trong keyspace | `@Id` trên thuộc tính định danh |
| Các thuộc tính còn lại | Nội dung của value | Thuộc tính của persistent entity |

Ví dụ dưới đây mô tả một đơn hàng là đối tượng được lưu độc lập:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

import java.util.List;

@KeySpace("orders")
public class Order {

    @Id
    private String id;

    private String customerId;
    private OrderStatus status;
    private List<OrderLine> lines;

    // Constructor, getter và các hành vi miền được lược bỏ.
}
```

`@KeySpace("orders")` đặt lớp `Order` vào keyspace logic `orders`. `@Id` đánh dấu thuộc tính định danh của đơn hàng. Khi ứng dụng tìm đơn hàng theo ID, loại đối tượng cùng metadata mapping giúp Spring Data xác định đúng vùng dữ liệu cần truy cập.

ID cần ổn định trong suốt vòng đời của đối tượng. Nếu ID chỉ duy nhất trong một keyspace, danh tính đầy đủ của mục dữ liệu là cặp `(keyspace, id)`. Ví dụ `ord-104` trong `orders` không nhất thiết là cùng một mục với `ord-104` trong keyspace khác. Cách sinh ID — UUID, mã nghiệp vụ hay bộ cấp phát riêng — nên được quyết định ở tầng ứng dụng theo yêu cầu miền và khả năng của backend.

Không nên dùng một thuộc tính có thể thay đổi như tên hiển thị hoặc trạng thái làm ID. Thay đổi những thuộc tính đó phải cập nhật nội dung value, không làm thay đổi danh tính của đối tượng.

## 3. Aggregate và đối tượng gốc

Một aggregate là nhóm đối tượng được thay đổi dưới sự kiểm soát của một đối tượng gốc. Đối tượng gốc có danh tính riêng và là điểm vào để các thành phần bên ngoài yêu cầu thay đổi trạng thái của aggregate. Các đối tượng con có thể là entity nội bộ hoặc value object; chúng không nhất thiết có keyspace hay repository riêng.

Xét mô hình đơn hàng:

```mermaid
flowchart TB
    subgraph ORD["Aggregate đơn hàng — keyspace orders"]
        O["Order — đối tượng gốc"]
        L1["OrderLine — dòng hàng"]
        L2["OrderLine — dòng hàng"]
        O -->|"chứa và quản lý"| L1
        O -->|"chứa và quản lý"| L2
    end
    C["Customer — aggregate riêng"]
    O -->|"tham chiếu bằng customerId"| C
```

Trong ví dụ này:

- `Order` là aggregate root. Nó kiểm soát trạng thái đơn hàng và các quy tắc liên quan đến dòng hàng.
- `OrderLine` thuộc vòng đời của `Order`. Một dòng hàng chỉ có ý nghĩa trong đơn hàng chứa nó, nên ứng dụng thay đổi dòng hàng thông qua hành vi của `Order`.
- `Customer` là aggregate riêng vì khách hàng có vòng đời và quy tắc nghiệp vụ độc lập. `Order` lưu `customerId` để tham chiếu đến khách hàng thay vì phải nhúng toàn bộ đối tượng `Customer` vào value của đơn hàng.

Ranh giới aggregate không được suy ra chỉ từ quan hệ lồng nhau trong Java. Hai lớp có quan hệ tham chiếu không có nghĩa chúng phải được lưu cùng nhau. Ngược lại, một lớp con không có repository riêng vẫn có thể có cấu trúc và hành vi nội bộ phong phú.

### Quy tắc chọn ranh giới

Khi quyết định một đối tượng có thuộc aggregate hay không, hãy xem xét các câu hỏi sau:

1. Những quy tắc nào phải luôn đúng sau một thao tác nghiệp vụ? Các đối tượng cần được thay đổi cùng nhau để giữ những quy tắc đó thường thuộc cùng aggregate.
2. Đối tượng con có thể tồn tại độc lập hoặc được quản lý bởi một quy trình riêng không? Nếu có, nó có thể cần trở thành aggregate root riêng.
3. Các thành phần có thường xuyên được đọc và cập nhật cùng nhau không? Nếu có, lưu chúng trong cùng value có thể làm đơn giản hóa luồng truy cập.
4. Aggregate có nguy cơ tăng không giới hạn không? Danh sách lịch sử, log hoặc tập dữ liệu lớn thường không nên được nhúng mãi vào một đối tượng gốc.

Aggregate nên đủ nhỏ để cập nhật có thể dự đoán được, nhưng đủ lớn để bảo vệ các bất biến nghiệp vụ cần được giữ cùng nhau. Không có một kích thước cố định phù hợp cho mọi ứng dụng.

## 4. Tổ chức lớp miền và repository

Một mô hình đơn giản có thể biểu diễn dòng hàng như value object nằm bên trong `Order`:

```java
public class OrderLine {

    private String productId;
    private int quantity;

    // Constructor, getter và hành vi cần thiết.
}
```

`OrderLine` không cần `@KeySpace` hoặc repository riêng nếu nó chỉ được quản lý trong aggregate đơn hàng. Đối tượng gốc có thể cung cấp hành vi để bảo vệ bất biến:

```java
public void addLine(String productId, int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity phải lớn hơn 0");
    }

    if (status != OrderStatus.DRAFT) {
        throw new IllegalStateException("Chỉ được sửa đơn hàng ở trạng thái DRAFT");
    }

    lines.add(new OrderLine(productId, quantity));
}
```

Repository nên được khai báo cho aggregate root:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface OrderRepository extends KeyValueRepository<Order, String> {
}
```

Tầng ứng dụng tải aggregate, gọi hành vi trên root rồi lưu lại root:

```java
public void addLine(String orderId, String productId, int quantity) {
    Order order = orderRepository.findById(orderId)
        .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy đơn hàng"));

    order.addLine(productId, quantity);
    orderRepository.save(order);
}
```

Luồng này làm rõ nơi bảo vệ quy tắc nghiệp vụ: service điều phối thao tác, còn `Order` quyết định liệu thay đổi có hợp lệ hay không. Repository chịu trách nhiệm lưu và lấy aggregate. Nếu tạo `OrderLineRepository` chỉ để sửa một dòng hàng thuộc đơn hàng, ứng dụng sẽ có thêm một đường ghi có thể bỏ qua các quy tắc của `Order`.

Với trường hợp cần thao tác trực tiếp ở mức template, `KeyValueTemplate` cung cấp các thao tác như chèn, tìm và cập nhật đối tượng:

```java
keyValueTemplate.insert(order);

Order loaded = keyValueTemplate.findById(orderId, Order.class);
// Thực hiện thay đổi hợp lệ trên loaded.
keyValueTemplate.update(loaded);
```

Đoạn mã giả định `KeyValueTemplate` đã được cấu hình với adapter và mapping context phù hợp. Dùng template hay repository không làm thay đổi ranh giới aggregate đã chọn trong mô hình miền.

## 5. Tham chiếu giữa các aggregate

Các aggregate độc lập thường tham chiếu nhau bằng ID. Ví dụ, `Order` giữ `customerId`, còn `CustomerRepository` chịu trách nhiệm tải `Customer` khi một use case cần thông tin khách hàng.

Cách tham chiếu này có một số lợi ích:

- Tránh nhúng một đồ thị đối tượng lớn vào value của aggregate khác.
- Cho phép mỗi aggregate có vòng đời và cách cập nhật riêng.
- Làm rõ dữ liệu nào thuộc quyền kiểm soát của từng đối tượng gốc.
- Giảm nguy cơ một thao tác lưu vô tình ghi đè trạng thái của một đối tượng độc lập.

Đổi lại, khi cần dữ liệu của nhiều aggregate, ứng dụng phải thực hiện các lần đọc phù hợp. Key-value store không mặc nhiên cung cấp phép join như cơ sở dữ liệu quan hệ. Nếu một màn hình cần nhiều thông tin, tầng ứng dụng có thể tải từng aggregate, xây dựng DTO hoặc duy trì một mô hình đọc riêng theo nhu cầu.

Tham chiếu bằng ID cũng không tự bảo đảm tính nhất quán giữa hai aggregate. Ví dụ, việc xóa khách hàng có thể khiến `customerId` trong đơn hàng trở thành tham chiếu không còn hợp lệ. Quy tắc xử lý tình huống đó phải được thiết kế ở cấp nghiệp vụ: cấm xóa, đánh dấu ngừng hoạt động, lưu snapshot thông tin cần thiết, hoặc dùng một quy trình cập nhật nhiều bước.

## 6. Hệ quả khi lưu một aggregate thành value

Lưu aggregate root cùng các đối tượng con trong một value giúp đọc toàn bộ dữ liệu cần thiết bằng một lần truy cập theo key. Cách này phù hợp khi các thành phần thường được dùng và thay đổi cùng nhau.

Tuy nhiên, mỗi lần cập nhật có thể phải xử lý toàn bộ value của aggregate, tùy adapter. Aggregate quá lớn làm tăng chi phí đọc, ghi, chuyển đổi hoặc tuần tự hóa. Hai luồng cùng cập nhật một aggregate cũng có thể ghi đè thay đổi của nhau nếu adapter không cung cấp cơ chế kiểm soát đồng thời thích hợp.

Vì vậy, cần đánh giá các đặc tính sau của adapter đang dùng:

| Đặc tính | Câu hỏi cần kiểm tra |
|---|---|
| Biểu diễn value | Adapter giữ object, chuyển đổi hay tuần tự hóa dữ liệu? |
| Tính nguyên tử | Một lần ghi value có nguyên tử theo key hay không? |
| Đồng thời | Hai cập nhật cùng một key được xử lý như thế nào? |
| Truy vấn | Có thể tìm theo thuộc tính ngoài ID không, và cần index nào? |
| Giao dịch | Có hỗ trợ giao dịch hoặc rollback không? Phạm vi đến đâu? |
| Độ bền | Dữ liệu tồn tại qua lần khởi động lại hoặc qua nhiều instance không? |

Các khả năng này không giống nhau giữa mọi key-value adapter. Không nên suy ra hỗ trợ giao dịch, khóa đồng thời, truy vấn theo thuộc tính hay độ bền chỉ từ việc ứng dụng đang dùng `KeyValueTemplate` hoặc `KeyValueRepository`.

## 7. Lưu ý với adapter dùng Map trong bộ nhớ

Một adapter dựa trên `Map` rất hữu ích để học mô hình KeyValue, thử nghiệm mapping hoặc tạo kho dữ liệu đơn giản trong tiến trình. Tuy nhiên, nếu dữ liệu chỉ nằm trong bộ nhớ của JVM:

- Dữ liệu thường mất khi tiến trình dừng hoặc khởi động lại.
- Các instance ứng dụng riêng biệt có vùng nhớ riêng, trừ khi có cơ chế chia sẻ khác được cấu hình.
- Không thể mặc định có sao lưu, nhân bản, khôi phục sau sự cố hoặc lưu trữ bền vững.
- Hành vi đồng thời và tính nguyên tử phụ thuộc cấu trúc Map cùng adapter cụ thể.

Do đó, Map-backed storage phù hợp cho ví dụ, kiểm thử hoặc dữ liệu tạm thời theo vòng đời tiến trình. Nếu dữ liệu là nguồn sự thật cần tồn tại lâu dài, cần chọn backend có độ bền và các bảo đảm vận hành đáp ứng yêu cầu ứng dụng.

## 8. Những lỗi thiết kế thường gặp

**Tạo repository cho mọi lớp.** Việc có một lớp Java không đồng nghĩa lớp đó cần một kho lưu trữ độc lập. Repository cho từng đối tượng con có thể mở ra đường cập nhật bỏ qua đối tượng gốc.

**Nhúng toàn bộ đối tượng liên quan.** Nhúng `Customer`, lịch sử giao dịch và các dữ liệu lớn vào `Order` khiến value tăng nhanh và làm cho một cập nhật đơn giản trở nên tốn kém. Hãy phân biệt dữ liệu thuộc aggregate với dữ liệu chỉ được tham chiếu.

**Dùng thuộc tính nghiệp vụ làm khóa.** Tên hoặc trạng thái có thể thay đổi và không phù hợp làm định danh lâu dài. Hãy chọn ID ổn định.

**Cho rằng repository tự bảo vệ bất biến.** Repository cung cấp thao tác lưu trữ. Quy tắc như số lượng phải dương hoặc đơn đã giao không được sửa cần được thực thi trong hành vi miền của aggregate root.

**Giả định mọi adapter có cùng bảo đảm.** API chung không làm cho các backend có cùng khả năng về truy vấn, giao dịch, đồng thời hoặc độ bền. Hãy kiểm tra đặc tính adapter trước khi dựa vào chúng trong thiết kế.

## 9. Kiểm tra lại mô hình trước khi triển khai

Với mỗi loại dữ liệu cần lưu, hãy có thể trả lời rõ:

1. Lớp nào là aggregate root và vì sao?
2. Keyspace của root là gì? ID được tạo và giữ ổn định như thế nào?
3. Đối tượng nào thuộc value của root, đối tượng nào là aggregate độc lập?
4. Các aggregate tham chiếu nhau bằng ID nào?
5. Hành vi nào bảo vệ bất biến khi thêm, sửa hoặc xóa đối tượng con?
6. Adapter hiện tại bảo đảm điều gì về truy vấn, ghi đồng thời, giao dịch và độ bền?

Khi các câu trả lời này nhất quán, mô hình lưu trữ sẽ phản ánh được ranh giới nghiệp vụ. Spring Data KeyValue khi đó đóng vai trò ánh xạ và thực thi các thao tác key-value trên mô hình đã được thiết kế rõ ràng.
