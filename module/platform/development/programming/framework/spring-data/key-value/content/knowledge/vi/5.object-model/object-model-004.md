# Thuộc tính lồng nhau, collection và giới hạn truy cập đường dẫn

Entity trong Spring Data KeyValue có thể mô tả một object graph gồm các thuộc tính đơn, đối tượng lồng nhau và collection. Khi thiết kế truy vấn, cần phân biệt ba việc: mô hình Java biểu diễn dữ liệu ra sao, Spring Data phân tích tên thuộc tính như thế nào và query engine của adapter có thể thực thi kiểu truy cập đó đến đâu. Một đường dẫn hợp lệ trong mô hình đối tượng chưa chắc đã có cùng ngữ nghĩa truy vấn trên mọi adapter.

Ví dụ, một khách hàng có địa chỉ và danh sách nhãn:

```java
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private Address address;
    private List<String> tags;
    private List<OrderLine> lines;

    // Constructor, getter và setter được lược bỏ.
}

public class Address {
    private String city;
    private String postalCode;

    // Constructor, getter và setter được lược bỏ.
}

public class OrderLine {
    private String sku;
    private int quantity;

    // Constructor, getter và setter được lược bỏ.
}
```

Trong mô hình này, `Customer` là entity có ID và keyspace. `Address` và `OrderLine` là các đối tượng được tham chiếu từ entity; chúng không tự trở thành entity độc lập chỉ vì được khai báo thành lớp Java. `tags` và `lines` là collection thuộc object graph của khách hàng.

## Thuộc tính đơn và thuộc tính lồng nhau

Thuộc tính đơn như `name` có thể được truy cập trực tiếp qua tên thuộc tính. Với thuộc tính lồng nhau, mỗi phần của đường dẫn biểu diễn một bước đi từ đối tượng cha đến đối tượng con:

| Đường dẫn | Ý nghĩa |
|---|---|
| `name` | Tên khách hàng |
| `address` | Đối tượng địa chỉ |
| `address.city` | Thành phố trong địa chỉ |
| `address.postalCode` | Mã bưu chính trong địa chỉ |
| `lines` | Collection các dòng hàng |
| `lines.sku` | Thuộc tính SKU của phần tử dòng hàng, nếu query engine hỗ trợ duyệt collection theo cách này |

Đường dẫn `address.city` mô tả việc đọc thuộc tính `city` trên đối tượng `Address` được tham chiếu bởi `Customer.address`. Nó không có nghĩa Spring Data tự tạo một keyspace riêng cho địa chỉ. Trong một aggregate, đối tượng lồng nhau thường được quản lý cùng entity gốc; vòng đời và cách lưu trữ cụ thể tùy adapter.

Nếu `address` có giá trị `null`, không thể đọc tiếp `city` như khi đối tượng tồn tại. Khi viết truy vấn hoặc xử lý kết quả, cần xác định rõ dữ liệu thiếu được xem là không khớp, giá trị mặc định hay trạng thái cần xử lý riêng. Không nên giả định mọi query engine đều xử lý đường dẫn qua giá trị null giống nhau.

## Property path trong derived query

Spring Data phân tích tên phương thức repository thành các phần truy vấn. Khi tên thuộc tính có nhiều từ hoặc có thể gây nhập nhằng, dấu gạch dưới có thể dùng để chỉ rõ ranh giới giữa các phần của property path.

Ví dụ repository cho khách hàng:

```java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    List<Customer> findByName(String name);

    List<Customer> findByAddress_City(String city);
}
```

`findByName` tham chiếu thuộc tính trực tiếp. `findByAddress_City` thể hiện đường dẫn từ `Customer.address` đến `Address.city`. Dấu gạch dưới giúp parser nhận ra ranh giới mong muốn, nhất là khi tên thuộc tính có thể được phân tích theo nhiều cách.

Tên phương thức được phân tích dựa trên metadata và quy tắc đặt tên của Spring Data. Việc parser xác định được property path không tự bảo đảm adapter có thể thực thi mọi kiểu truy vấn trên đường dẫn đó. Khả năng truy vấn còn phụ thuộc query creator, query engine và backend đang dùng. Vì vậy, hãy kiểm tra khả năng thực thi bằng kiểm thử tích hợp với adapter thực tế.

## Collection và ngữ nghĩa truy vấn

Collection có thể biểu diễn nhiều giá trị cùng loại hoặc nhiều đối tượng con. Với `Customer.tags`, ứng dụng có thể cần tìm khách hàng có một nhãn cụ thể. Với `Customer.lines`, ứng dụng có thể cần tìm khách hàng có ít nhất một dòng hàng mang SKU nhất định.

Những câu hỏi đó có ngữ nghĩa khác nhau:

- Collection có chứa một phần tử cụ thể hay không?
- Có phần tử nào thỏa điều kiện hay tất cả phần tử đều phải thỏa?
- Collection có đúng bằng một tập giá trị cho trước không?
- Thứ tự phần tử có quan trọng không?
- Phần tử trùng lặp có được phép không?

Một tên thuộc tính như `tags` hoặc `lines` chỉ xác định collection cần truy cập. Nó không tự định nghĩa phép so sánh. Các keyword như `Containing`, `In` hoặc phép so sánh khác có thể được hỗ trợ với một số kiểu thuộc tính và query engine, nhưng không nên suy ra rằng mọi adapter có cùng hành vi với collection lồng nhau.

Ví dụ dưới đây minh họa ý định nghiệp vụ:

```text
Tìm Customer có tags chứa "priority"
Tìm Customer có ít nhất một OrderLine có sku = "SKU-42"
```

Với collection các giá trị đơn, một query engine có thể cung cấp phép kiểm tra membership. Với collection đối tượng, truy vấn còn phải xác định cách duyệt phần tử và áp dụng điều kiện lên từng phần tử. Một đường dẫn như `lines.sku` có thể được parser nhận diện nhưng chưa chắc backend có hỗ trợ phép “tồn tại phần tử thỏa điều kiện” tương ứng.

Khi yêu cầu truy vấn collection vượt quá khả năng của adapter, có thể cân nhắc các hướng sau:

1. Đọc entity theo ID rồi lọc collection trong ứng dụng, nếu số lượng dữ liệu nhỏ và chi phí đọc toàn bộ chấp nhận được.
2. Lưu đối tượng con thành entity riêng nếu chúng có vòng đời, định danh hoặc nhu cầu truy vấn độc lập.
3. Dùng backend hoặc query mechanism có hỗ trợ rõ ràng cho truy vấn collection lồng nhau.
4. Duy trì một thuộc tính dẫn xuất phục vụ truy vấn nếu nghiệp vụ cho phép và ứng dụng có thể cập nhật thuộc tính đó nhất quán.

Không nên chọn cách đọc toàn bộ rồi lọc trong ứng dụng khi collection có thể tăng không giới hạn. Cách này làm tăng lượng dữ liệu truyền, bộ nhớ sử dụng và thời gian xử lý; nó cũng có thể tạo kết quả không nhất quán nếu dữ liệu thay đổi giữa lúc đọc và lúc xử lý.

## Mô hình aggregate hay tách entity?

Một đối tượng lồng nhau thường phù hợp khi nó thuộc về vòng đời của entity gốc. Ví dụ, địa chỉ giao hàng hiện tại có thể là một phần của hồ sơ khách hàng. Khi đó, cập nhật khách hàng có thể đồng thời cập nhật địa chỉ trong cùng object graph.

Ngược lại, một đối tượng con nên được cân nhắc tách thành entity riêng khi nó:

- Có định danh ổn định và được tham chiếu từ nhiều entity khác.
- Có vòng đời độc lập, được tạo hoặc xóa riêng.
- Có lượng dữ liệu lớn hoặc được cập nhật thường xuyên hơn entity gốc.
- Cần được truy vấn trực tiếp theo thuộc tính riêng.
- Cần phân trang hoặc giới hạn kết quả độc lập với entity gốc.

Ví dụ, nếu một khách hàng có hàng nghìn lịch sử đơn hàng và ứng dụng thường xuyên tìm đơn hàng theo trạng thái, giữ toàn bộ đơn hàng trong một collection lồng nhau có thể khiến việc đọc và cập nhật hồ sơ khách hàng tốn kém. Tách `Order` thành entity có keyspace và ID riêng giúp truy vấn đơn hàng độc lập, nhưng ứng dụng phải quản lý liên kết và vòng đời giữa khách hàng với đơn hàng.

Việc tách entity cũng làm thay đổi ranh giới thao tác. Cập nhật khách hàng và đơn hàng có thể trở thành hai thao tác lưu riêng. Nếu nghiệp vụ yêu cầu cả hai thay đổi phải nguyên tử, cần backend và cơ chế transaction phù hợp; abstraction key–value không tự cung cấp bảo đảm đó.

## Map adapter lưu object graph như thế nào?

Với `MapKeyValueAdapter`, dữ liệu được giữ trong map của tiến trình. Có thể hình dung mỗi keyspace chứa các cặp key–value, trong đó value là đối tượng được lưu. Các thuộc tính lồng nhau và collection thuộc object graph của value; chúng không tự động trở thành các key độc lập hoặc chỉ mục riêng chỉ vì có đường dẫn thuộc tính.

Điều này có một số hệ quả:

- Đọc entity theo ID có thể trả về đối tượng chứa các thuộc tính lồng nhau và collection.
- Khả năng tìm entity theo thuộc tính lồng nhau phụ thuộc query engine của cấu hình, không chỉ phụ thuộc việc Java object có getter tương ứng.
- Map adapter không tự tạo chỉ mục bền vững cho từng phần tử collection.
- Dữ liệu trong map gắn với vòng đời tiến trình; object graph không được phục hồi tự động sau khi tiến trình kết thúc.

Không nên xem cấu trúc object graph trong Java là mô hình vật lý chung cho mọi adapter. Backend dạng document có thể lưu object lồng nhau theo cấu trúc document; backend key–value đơn giản có thể lưu một blob hoặc một đối tượng; backend khác có thể yêu cầu serialization hay ánh xạ riêng. Cùng một entity không đồng nghĩa với cùng cách lưu trữ hoặc cùng khả năng truy vấn.

## Giới hạn của truy cập đường dẫn

Property path là một cách biểu diễn đường đi trong mô hình đối tượng. Nó không phải một ngôn ngữ truy vấn phổ quát bảo đảm hoạt động giống nhau ở mọi backend. Khi làm việc với đường dẫn lồng nhau, cần kiểm tra các giới hạn sau:

| Trường hợp | Câu hỏi cần xác minh |
|---|---|
| Đường dẫn qua object lồng nhau | Query engine có hỗ trợ đọc thuộc tính qua từng cấp không? |
| Giá trị trung gian là `null` | Điều kiện có được xem là không khớp hay phát sinh lỗi? |
| Collection giá trị đơn | Có hỗ trợ kiểm tra membership, tập hợp hoặc kích thước không? |
| Collection object | Có hỗ trợ duyệt phần tử và điều kiện tồn tại trên phần tử không? |
| Collection lồng collection | Có hỗ trợ nhiều cấp duyệt hay cần xử lý riêng? |
| Tên thuộc tính nhập nhằng | Parser có thể phân giải đúng property path không? |
| Trường dẫn không tồn tại | Lỗi được phát hiện lúc khởi tạo repository hay khi thực thi truy vấn? |
| Giá trị có kiểu khác nhau | Backend so sánh theo kiểu Java, kiểu đã serialize hay quy tắc riêng? |

Các API query của Spring Data KeyValue tạo abstraction cho thao tác tìm kiếm, nhưng không biến mọi adapter thành một hệ thống hỗ trợ đầy đủ join, projection, nested array query, aggregation hay index. Nếu ứng dụng cần những khả năng đó, hãy xác minh tài liệu của backend và chạy truy vấn trên đúng phiên bản adapter.

Một số nguyên tắc giúp tránh lỗi:

1. Dùng tên thuộc tính Java chính xác và ưu tiên property path rõ ràng khi có nhập nhằng.
2. Giữ object lồng nhau có cấu trúc ổn định; tránh thay đổi kiểu thuộc tính mà không đánh giá ảnh hưởng đến truy vấn.
3. Xác định rõ ý nghĩa của collection: membership, any, all, equality hay thứ tự.
4. Kiểm thử trường hợp null, collection rỗng, phần tử trùng lặp và dữ liệu thiếu.
5. Với truy vấn quan trọng về hiệu năng, đo trên quy mô dữ liệu gần với thực tế.

## Ví dụ kiểm thử hành vi truy vấn

Một bộ dữ liệu thử nghiệm nên có nhiều trạng thái khác nhau để phát hiện giới hạn của đường dẫn:

| Customer | address.city | tags | lines |
|---|---|---|---|
| C-01 | Hà Nội | priority, retail | SKU-42, SKU-77 |
| C-02 | Đà Nẵng | retail | SKU-10 |
| C-03 | null | priority | Collection rỗng |
| C-04 | Hà Nội | Collection rỗng | SKU-42 |

Với bộ dữ liệu này, có thể kiểm tra lần lượt:

- Tìm theo `address.city` có trả về C-01 và C-04 không?
- Trường hợp `address` là null được xử lý như thế nào?
- Tìm theo nhãn `priority` có trả về C-01 và C-03 không?
- Tìm theo SKU có hoạt động khi SKU nằm trong một phần tử của `lines` không?
- Collection rỗng có khác collection không tồn tại hoặc giá trị null không?

Ví dụ bảng trên mô tả dữ liệu đầu vào và kỳ vọng nghiệp vụ; cú pháp truy vấn cụ thể cần điều chỉnh theo khả năng của adapter. Không dùng kết quả từ một adapter để kết luận mọi adapter Spring Data KeyValue có cùng hành vi.

## Kết luận

Thuộc tính lồng nhau và collection giúp entity mô tả dữ liệu nghiệp vụ gần với cấu trúc đối tượng của ứng dụng. Property path cho phép diễn đạt đường đi như `address.city`, còn collection yêu cầu xác định rõ ngữ nghĩa membership hoặc duyệt phần tử. Khả năng phân tích tên đường dẫn của Spring Data và khả năng thực thi truy vấn của adapter là hai lớp khác nhau. Khi thiết kế, hãy chọn ranh giới aggregate phù hợp, xác minh query engine thực tế và kiểm thử các trường hợp null, collection rỗng, nhiều cấp lồng nhau cùng giới hạn hiệu năng.
