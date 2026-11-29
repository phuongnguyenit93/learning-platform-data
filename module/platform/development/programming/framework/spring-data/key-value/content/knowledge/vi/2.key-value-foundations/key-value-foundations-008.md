# Giới hạn của mô hình khi cần phép nối, ràng buộc và truy vấn phức tạp

Mô hình khóa–giá trị phù hợp khi ứng dụng biết key cần đọc hoặc ghi và phần lớn thao tác tập trung quanh một bản ghi hoặc một nhóm dữ liệu có cấu trúc đơn giản. Khi nghiệp vụ cần nối nhiều loại dữ liệu, áp đặt nhiều ràng buộc liên bản ghi hoặc truy vấn theo nhiều điều kiện kết hợp, mô hình này đòi hỏi ứng dụng và adapter đảm nhiệm thêm công việc.

Trong `SPRING_DATA_KEY_VALUE`, Repository và `KeyValueTemplate` cung cấp cách truy cập dữ liệu thống nhất thông qua keyspace, key và value. Chúng không tự biến một kho khóa–giá trị thành cơ sở dữ liệu quan hệ. Khả năng truy vấn, chỉ mục, tính nguyên tử, giao dịch và độ bền phụ thuộc vào `KeyValueAdapter` cùng backend thực tế. Đặc biệt, `MapKeyValueAdapter` lưu dữ liệu trong bộ nhớ và không nên được xem là bằng chứng rằng một backend khác có cùng khả năng.

## 1. Vì sao phép nối không phải thao tác tự nhiên của key–value?

Trong cơ sở dữ liệu quan hệ, dữ liệu được chia thành bảng và có thể kết hợp bằng khóa ngoại cùng phép `JOIN`. Ví dụ, một đơn hàng có thể tham chiếu khách hàng bằng `customer_id`; truy vấn có thể kết hợp đơn hàng với khách hàng để trả về tên khách, địa chỉ và tổng tiền.

Trong mô hình key–value, thao tác cơ bản thường có dạng:

```text
get(keyspace, key) -> value
put(keyspace, key, value)
delete(keyspace, key)
```

Backend được yêu cầu tìm value theo key. Một keyspace không mặc nhiên có quan hệ khóa ngoại với keyspace khác, và adapter không mặc nhiên có khả năng kết hợp hai tập value theo điều kiện tùy ý. Nếu cần thông tin ở nhiều keyspace, ứng dụng thường phải đọc từng phần, giữ các key liên kết hoặc duy trì một cấu trúc dữ liệu đã được chuẩn bị trước.

Ví dụ dữ liệu có thể được lưu theo hai keyspace:

```text
customers
  C-100 -> { id: "C-100", name: "Linh" }

orders
  O-900 -> { id: "O-900", customerId: "C-100", total: 1250000 }
```

Muốn hiển thị đơn hàng cùng tên khách, ứng dụng phải lấy đơn hàng, đọc `customerId`, rồi lấy khách hàng tương ứng. Đó là nhiều lần tra cứu theo key, không phải một phép nối quan hệ do kho tự thực hiện.

## 2. Ràng buộc dữ liệu thường chuyển lên tầng ứng dụng

Một hệ quản trị quan hệ có thể thực thi các ràng buộc như `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL` và `CHECK`. Các ràng buộc này giúp dữ liệu được bảo vệ tại nơi lưu trữ, kể cả khi có nhiều thành phần cùng ghi.

Với một kho key–value, một số bảo đảm có thể tồn tại ở backend hoặc adapter cụ thể, nhưng không nên giả định rằng Spring Data KeyValue tự cung cấp toàn bộ ngữ nghĩa ràng buộc của cơ sở dữ liệu quan hệ.

| Yêu cầu | Vấn đề trong mô hình key–value | Cách ứng dụng thường xử lý |
|---|---|---|
| ID duy nhất | Key định danh bản ghi trong một keyspace, nhưng quy tắc duy nhất trên một thuộc tính khác ID không tự xuất hiện | Tạo key tra cứu phụ, kiểm tra trước khi ghi và dùng thao tác nguyên tử nếu backend hỗ trợ |
| Tham chiếu hợp lệ | `customerId` trong đơn hàng có thể trỏ tới khách hàng không tồn tại | Kiểm tra bản ghi được tham chiếu trước khi ghi và xác định quy tắc khi xóa |
| Trường bắt buộc | Value có thể thiếu trường nếu ứng dụng không kiểm tra | Validate ở tầng domain/service và kiểm tra dữ liệu khi đọc nếu cần |
| Điều kiện giữa nhiều trường | Quy tắc như `quantity > 0` hoặc `startDate <= endDate` không tự được áp dụng bởi key–value abstraction | Đặt quy tắc trong domain model/service; kiểm thử mọi đường ghi |
| Toàn vẹn giữa nhiều bản ghi | Cập nhật một key và key liên quan có thể không nằm trong cùng một giao dịch | Thiết kế thứ tự cập nhật, cơ chế bù, hoặc dùng backend có giao dịch phù hợp |

Ví dụ, `@Id` giúp Spring Data nhận diện thuộc tính định danh entity. Nó không đồng nghĩa với việc mọi thuộc tính khác đều có unique constraint, hay `customerId` tự trở thành foreign key được backend kiểm tra.

### Kiểm tra tham chiếu trước khi lưu

Một dịch vụ có thể kiểm tra khách hàng tồn tại trước khi tạo đơn hàng:

```java
import java.math.BigDecimal;
import java.util.UUID;

public Order createOrder(String customerId, BigDecimal total) {
    Customer customer = customerRepository.findById(customerId)
            .orElseThrow(() -> new IllegalArgumentException(
                    "Customer does not exist: " + customerId));

    Order order = new Order(UUID.randomUUID().toString(),
            customer.getId(), total);

    return orderRepository.save(order);
}
```

Kiểm tra này làm rõ quy tắc nghiệp vụ, nhưng nếu một tiến trình khác xóa khách hàng ngay sau bước kiểm tra, tham chiếu vẫn có thể trở nên không hợp lệ. Muốn loại bỏ khoảng đua đó cần bảo đảm nguyên tử phù hợp từ backend, một quy trình đồng bộ được thiết kế rõ ràng hoặc một mô hình dữ liệu khác.

## 3. Truy vấn phức tạp cần được đánh giá theo năng lực adapter

Repository có thể khai báo phương thức truy vấn dẫn xuất như `findByStatus` hoặc `findByCustomerId`. Tuy nhiên, việc Spring Data phân tích được tên phương thức không có nghĩa backend có chỉ mục hoặc có thể thực hiện truy vấn đó hiệu quả.

Khi đánh giá một truy vấn, cần tách ba câu hỏi:

1. **API có biểu diễn được điều kiện không?** Repository/query abstraction có thể tạo ra yêu cầu truy vấn tương ứng hay không?
2. **Adapter có thực thi được điều kiện không?** Adapter có hỗ trợ loại predicate, phép so sánh, sắp xếp hoặc phân trang đang cần không?
3. **Backend thực thi với chi phí nào?** Có chỉ mục phù hợp, có phải duyệt toàn bộ keyspace, có tải nhiều value về ứng dụng hay không?

Ví dụ, một phương thức tìm đơn hàng theo khách hàng và trạng thái có thể được viết:

```java
List<Order> findByCustomerIdAndStatus(
        String customerId,
        OrderStatus status
);
```

Đây là cách diễn đạt yêu cầu ở tầng Repository. Khả năng hỗ trợ và hiệu năng thực tế vẫn tùy query engine và adapter. Nếu backend không có chỉ mục cho `customerId` hoặc `status`, việc tìm có thể phải duyệt nhiều value. Nếu adapter không hỗ trợ tổ hợp điều kiện đó, cần thay đổi cách truy vấn hoặc cấu trúc dữ liệu.

Các nhu cầu sau thường cần được kiểm tra kỹ:

- Nhiều điều kiện kết hợp bằng `AND`/`OR`, phủ định và điều kiện trên trường lồng nhau.
- So sánh khoảng, tìm kiếm chuỗi, tìm kiếm gần đúng hoặc tìm kiếm toàn văn.
- Sắp xếp theo nhiều trường và phân trang trên tập kết quả lớn.
- Gom nhóm, đếm theo nhóm, tổng hợp, thống kê và truy vấn phân tích.
- Kết hợp dữ liệu từ nhiều keyspace hoặc nhiều nguồn lưu trữ.

Không nên thiết kế API Repository trước rồi mặc định backend sẽ thực hiện mọi truy vấn như SQL. Hãy kiểm tra khả năng truy vấn mà adapter cung cấp và đo chi phí trên dữ liệu gần với quy mô thực tế.

## 4. Các cách mô hình hóa khi cần dữ liệu liên quan

Không có một cách duy nhất để xử lý quan hệ trong key–value. Lựa chọn phụ thuộc vào tần suất đọc/ghi, kích thước dữ liệu, yêu cầu nhất quán và kiểu truy vấn chính.

### Lưu tham chiếu giữa các entity

Đơn hàng lưu `customerId`, còn khách hàng được lưu ở keyspace riêng. Khi cần thông tin khách hàng, ứng dụng đọc đơn hàng rồi đọc khách hàng.

```java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;

public class Order {

    @Id
    private String id;

    private String customerId;
    private BigDecimal total;
    private OrderStatus status;
}
```

Ưu điểm là tránh sao chép toàn bộ thông tin khách hàng vào mọi đơn hàng. Thông tin khách được cập nhật tại một nơi. Đổi lại, màn hình cần nhiều dữ liệu phải thực hiện nhiều lần đọc và phải xử lý trường hợp tham chiếu không còn hợp lệ.

### Nhúng bản chụp dữ liệu cần thiết

Nếu màn hình lịch sử đơn hàng luôn cần tên và địa chỉ khách tại thời điểm mua, đơn hàng có thể lưu một bản chụp các trường đó:

```java
public class OrderCustomerSnapshot {
    private String customerId;
    private String displayName;
    private String shippingAddress;
}
```

Đơn hàng có thể chứa `OrderCustomerSnapshot` cùng với các trường của nó. Cách này giảm số lần đọc và giữ được thông tin tại thời điểm phát sinh giao dịch. Tuy nhiên, khi thông tin khách hàng thay đổi, bản chụp không tự cập nhật. Đây là chủ ý của mô hình nếu nghiệp vụ cần lịch sử; nếu cần dữ liệu hiện tại, phải có quy trình đồng bộ.

### Duy trì key tra cứu phụ hoặc danh sách ID

Nếu thường xuyên cần tìm đơn hàng theo khách hàng, có thể duy trì một cấu trúc phụ:

```text
orders
  O-900 -> { id: "O-900", customerId: "C-100", ... }

orders-by-customer
  C-100 -> ["O-900", "O-901", "O-915"]
```

Khi tạo hoặc xóa đơn hàng, ứng dụng cập nhật cả key đơn hàng và danh sách ID. Việc đọc danh sách theo khách hàng nhanh và trực tiếp hơn nếu adapter/backend hỗ trợ thao tác cần thiết. Nhưng cấu trúc phụ là dữ liệu được duy trì thêm: nếu một lần ghi thành công còn lần kia thất bại, danh sách có thể lệch so với keyspace `orders`.

### Tạo bản chiếu phục vụ truy vấn

Nếu một màn hình thường xuyên cần kết hợp nhiều dữ liệu, có thể tạo một value đã tổng hợp trước, ví dụ `customer-order-summary`. Luồng cập nhật nghiệp vụ sẽ duy trì bản chiếu đó khi đơn hàng hoặc khách hàng thay đổi.

Cách này chuyển chi phí từ lúc đọc sang lúc ghi. Truy vấn đọc đơn giản hơn, nhưng bản chiếu có thể trễ hoặc cần tái tạo khi quy tắc tính toán thay đổi. Cần định nghĩa rõ nguồn dữ liệu chuẩn, cách xử lý sự kiện đến lặp, thứ tự cập nhật và quy trình sửa dữ liệu sai lệch.

## 5. Đánh đổi giữa tham chiếu, nhúng và dữ liệu phụ

| Chiến lược | Phù hợp khi | Chi phí và rủi ro |
|---|---|---|
| Tham chiếu bằng ID | Dữ liệu liên quan được cập nhật độc lập; cần tránh sao chép | Nhiều lần đọc; tham chiếu có thể mồ côi |
| Nhúng bản chụp | Mẫu đọc thường xuyên cần dữ liệu liên quan; chấp nhận snapshot | Dữ liệu lặp; có thể cũ so với nguồn |
| Key tra cứu phụ | Cần tìm nhanh theo thuộc tính không phải ID | Phải cập nhật đồng bộ nhiều key; có thể lệch dữ liệu |
| Bản chiếu/materialized view | Một mẫu truy vấn phức tạp được dùng thường xuyên | Tốn công duy trì, có độ trễ và cần cơ chế tái tạo |
| Đọc rồi kết hợp ở ứng dụng | Số bản ghi liên quan ít và quy mô nhỏ | Nhiều lượt truy cập; dễ phát sinh N+1 và tăng độ trễ |

Một quy tắc hữu ích là thiết kế value và keyspace theo các mẫu truy cập quan trọng đã biết. Nếu mọi yêu cầu đều cần quét nhiều keyspace, kết hợp nhiều điều kiện và tổng hợp dữ liệu tùy ý, mô hình có thể đang bị ép làm công việc phù hợp hơn với một hệ quản trị truy vấn chuyên dụng.

## 6. Chi phí của việc kết hợp dữ liệu ở tầng ứng dụng

Giả sử một trang hiển thị 50 đơn hàng và tên khách hàng của từng đơn. Cách đơn giản là đọc 50 đơn hàng, sau đó gọi `findById` cho từng khách. Nếu có nhiều đơn thuộc cùng khách, ứng dụng có thể tránh đọc lặp bằng cách gom các ID duy nhất trước.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

List<Order> orders = orderRepository.findRecentOrders();

Set<String> customerIds = orders.stream()
        .map(Order::getCustomerId)
        .collect(Collectors.toSet());

Map<String, Customer> customersById = new HashMap<>();
for (String customerId : customerIds) {
    customerRepository.findById(customerId)
            .ifPresent(customer -> customersById.put(
                    customerId, customer));
}
```

Ví dụ trên minh họa cách gom ID để không tải lại cùng một khách hàng nhiều lần. Nó vẫn thực hiện một lượt đọc cho mỗi ID duy nhất. Với số lượng lớn, độ trễ mạng, số lần gọi backend và bộ nhớ dùng để giữ kết quả có thể trở thành vấn đề. Một API đọc theo tập ID hoặc một bản chiếu phù hợp có thể giảm chi phí nếu adapter hỗ trợ.

Khi kết hợp ở ứng dụng, cần quan tâm:

- Giới hạn số bản ghi đọc mỗi lần và kích thước value.
- Số lượt gọi backend, độ trễ tổng và giới hạn kết nối.
- Bản ghi liên quan bị xóa hoặc thay đổi trong lúc đang đọc.
- Phân trang có ổn định khi dữ liệu thay đổi hay không.
- Cách xử lý lỗi một phần khi một số lượt đọc thành công còn lượt khác thất bại.

## 7. Tính nhất quán khi phải cập nhật nhiều key

Một thao tác nghiệp vụ có thể phải cập nhật nhiều value. Ví dụ, tạo đơn hàng đồng thời cần:

1. Ghi đơn hàng vào keyspace `orders`.
2. Thêm ID đơn hàng vào `orders-by-customer`.
3. Cập nhật tổng số đơn của khách trong một bản chiếu.

Nếu backend hỗ trợ giao dịch nguyên tử bao trùm các thao tác này và adapter phơi bày khả năng đó, có thể dùng cơ chế giao dịch phù hợp. Nếu không, ứng dụng phải chấp nhận và quản lý trạng thái trung gian.

Một quy trình có thể ghi nguồn dữ liệu chuẩn trước, sau đó cập nhật dữ liệu phụ bằng sự kiện hoặc tác vụ nền. Khi cập nhật phụ thất bại, hệ thống cần retry an toàn, tránh xử lý trùng và có cách đối soát để xây dựng lại dữ liệu phụ. Đây là trách nhiệm thiết kế của ứng dụng và backend; `KeyValueTemplate` không tự bảo đảm tính nguyên tử xuyên nhiều keyspace cho mọi adapter.

Các câu hỏi cần trả lời trước khi chọn mô hình:

- Những key nào phải thay đổi cùng nhau để nghiệp vụ được xem là thành công?
- Backend có hỗ trợ transaction hoặc compare-and-set/conditional write cần thiết không?
- Nếu tiến trình dừng giữa hai lần ghi, trạng thái còn lại được phát hiện và phục hồi thế nào?
- Có thể chạy lại thao tác mà không tạo dữ liệu trùng hoặc làm sai tổng số không?
- Có nguồn dữ liệu chuẩn để tái tạo index phụ và bản chiếu không?

## 8. Khi nào nên chọn mô hình khác?

Key–value là lựa chọn hợp lý nếu truy cập chủ yếu theo key, cấu trúc value tương đối ổn định và các mẫu đọc chính có thể dự đoán. Cần cân nhắc một công nghệ khác hoặc kết hợp nhiều hệ lưu trữ khi nghiệp vụ phụ thuộc mạnh vào:

- Nhiều phép nối động giữa các tập dữ liệu.
- Ràng buộc tham chiếu và tính duy nhất cần được bảo vệ ở tầng lưu trữ.
- Truy vấn ad hoc với nhiều bộ lọc, sắp xếp và phân trang.
- Báo cáo cần `GROUP BY`, aggregate hoặc phân tích trên nhiều chiều.
- Giao dịch nhiều bản ghi với yêu cầu nguyên tử và cô lập rõ ràng.
- Tìm kiếm toàn văn, tìm kiếm địa lý hoặc truy vấn đồ thị chuyên biệt.

Ví dụ, cơ sở dữ liệu quan hệ phù hợp khi nghiệp vụ cần join và ràng buộc liên bảng; công cụ tìm kiếm phù hợp với tìm kiếm văn bản và xếp hạng; hệ phân tích phù hợp với truy vấn tổng hợp trên lượng dữ liệu lớn. Có thể dùng key–value cho đường đọc theo ID có lưu lượng cao và dùng một hệ khác cho báo cáo, miễn là xác định được nguồn dữ liệu chuẩn và cách đồng bộ.

Không phải mọi yêu cầu phức tạp đều buộc phải thay kho dữ liệu. Nếu truy vấn chỉ có một vài mẫu ổn định, key tra cứu phụ hoặc bản chiếu có thể giải quyết tốt. Quyết định nên dựa trên số lượng mẫu truy cập, quy mô dữ liệu, yêu cầu nhất quán, độ trễ chấp nhận được và chi phí vận hành.

## 9. Checklist đánh giá trước khi thiết kế

| Câu hỏi | Nếu câu trả lời là “có” |
|---|---|
| Có cần kết hợp nhiều keyspace trong một truy vấn tùy ý không? | Xem xét join ở ứng dụng, bản chiếu hoặc hệ quản trị truy vấn khác |
| Có unique/foreign key constraint phải được bảo vệ khi nhiều tiến trình ghi đồng thời không? | Xác minh backend có constraint/transaction tương ứng; kiểm tra ở service đơn thuần có thể chưa đủ |
| Có truy vấn nhiều điều kiện trên tập dữ liệu lớn không? | Kiểm tra index, query support và chi phí scan của adapter/backend |
| Có cần sắp xếp, phân trang ổn định hoặc tổng hợp phức tạp không? | Xác minh API và backend hỗ trợ; cân nhắc cấu trúc dữ liệu phục vụ truy vấn |
| Một nghiệp vụ cập nhật nhiều key không được phép dở dang không? | Cần transaction phù hợp hoặc thiết kế phục hồi nhất quán |
| Dữ liệu phụ có thể tái tạo từ nguồn chuẩn không? | Xây dựng quy trình rebuild và đối soát trước khi dựa vào index/bản chiếu |

## 10. Ghi nhớ

- Key–value tối ưu cho truy cập theo key và các mẫu đọc/ghi đã xác định; phép join và truy vấn ad hoc không phải khả năng mặc định.
- `@Id` xác định key của entity. Các ràng buộc unique, foreign key, check và tính nguyên tử giữa nhiều key cần được đánh giá theo backend cụ thể.
- Repository có thể biểu diễn truy vấn, nhưng adapter/backend quyết định truy vấn nào được hỗ trợ và chi phí thực thi.
- Tham chiếu, nhúng snapshot, key tra cứu phụ và bản chiếu là các cách tổ chức dữ liệu để phục vụ mẫu truy cập; mỗi cách có chi phí nhất quán riêng.
- Khi dùng `MapKeyValueAdapter`, dữ liệu nằm trong bộ nhớ của tiến trình. Không suy ra khả năng transaction, index, độ bền hay khả năng mở rộng của backend khác từ adapter này.
- Nếu nghiệp vụ thường xuyên cần join động, ràng buộc mạnh và phân tích phức tạp, hãy cân nhắc hệ lưu trữ phù hợp hơn hoặc kiến trúc kết hợp nhiều hệ.

