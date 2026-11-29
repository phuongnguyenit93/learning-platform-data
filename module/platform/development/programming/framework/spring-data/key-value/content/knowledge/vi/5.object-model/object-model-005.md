# Đối tượng có thể thay đổi và ảnh hưởng của việc chia sẻ tham chiếu

Trong Java, biến kiểu tham chiếu giữ địa chỉ tới một đối tượng. Khi gán một biến tham chiếu cho biến khác, hai biến có thể cùng trỏ tới một đối tượng. Nếu đối tượng đó có thể thay đổi, mọi nơi đang giữ tham chiếu tới nó đều có thể quan sát các thay đổi.

Điều này đặc biệt đáng chú ý khi dùng Spring Data KeyValue với **MapKeyValueAdapter**. Adapter Map lưu value trong bộ nhớ của tiến trình và giữ đối tượng Java làm value. Khi cùng một đối tượng được chia sẻ giữa service, template và mã gọi, việc thay đổi thuộc tính có thể làm dữ liệu đang nằm trong Map thay đổi ngay cả khi không có một thao tác ghi riêng tiếp theo. Cách ứng xử này khác với adapter có ranh giới chuyển đổi hoặc sao chép dữ liệu.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt đối tượng và biến tham chiếu trong Java.
- Giải thích aliasing và vì sao nhiều tham chiếu có thể cùng quan sát một đối tượng mutable.
- Nhận biết ảnh hưởng của tham chiếu dùng chung khi lưu và đọc entity qua MapKeyValueAdapter.
- Phân biệt việc sửa object trong bộ nhớ với việc ghi cập nhật qua adapter có cơ chế lưu trữ riêng.
- Giảm lỗi ngoài ý muốn bằng immutable object, defensive copy và quy tắc cập nhật rõ ràng.
- Nhận biết rủi ro khi nhiều luồng cùng thay đổi một entity.

## 1. Đối tượng và biến tham chiếu trong Java

Một đối tượng được tạo trong bộ nhớ. Biến tham chiếu giữ thông tin để truy cập đối tượng đó. Ví dụ:

~~~java
Product first = new Product("SKU-01", "Bàn phím");
Product second = first;
~~~

Lệnh gán **second = first** không tạo một Product mới. Cả hai biến cùng trỏ tới một đối tượng:

~~~mermaid
flowchart TD
    A["Biến first"] --> C["Một đối tượng Product"]
    B["Biến second"] --> C
~~~

Nếu lớp Product có thể thay đổi:

~~~java
second.setName("Bàn phím cơ");

System.out.println(first.getName()); // Bàn phím cơ
~~~

thì đọc qua **first** cũng thấy tên mới vì **first** và **second** là hai tham chiếu tới cùng một object.

Hiện tượng nhiều biến hoặc thành phần cùng truy cập một object được gọi là **chia sẻ tham chiếu**. Khi object có thể thay đổi trạng thái sau khi tạo, object đó là **mutable object**.

### Mutable và immutable

- **Mutable object:** trạng thái có thể thay đổi sau khi khởi tạo. Ví dụ một Product có setter cho name hoặc price.
- **Immutable object:** trạng thái không thể thay đổi sau khi khởi tạo. Ví dụ một lớp chỉ có field final, không cung cấp setter và không để lộ cấu trúc mutable bên trong.

Một lớp có field final chưa chắc đã immutable. Nếu field final trỏ tới một List có thể thay đổi, nội dung List vẫn có thể bị sửa. Tính bất biến cần xét cả trạng thái bên trong đối tượng và những tham chiếu mà lớp công khai ra ngoài.

## 2. Aliasing và tác động của việc chia sẻ tham chiếu

**Aliasing** xảy ra khi nhiều biến hoặc thành phần cùng giữ tham chiếu tới một object. Đây là hành vi bình thường của Java, nhưng có thể tạo ra tác động khó thấy nếu quyền thay đổi object không được kiểm soát.

Ví dụ:

~~~java
Product product = new Product("SKU-01", "Bàn phím");
Product selected = product;
Product cached = product;

selected.setName("Bàn phím cơ");

System.out.println(product.getName()); // Bàn phím cơ
System.out.println(cached.getName());  // Bàn phím cơ
~~~

Một thay đổi thông qua **selected** ảnh hưởng đến kết quả đọc qua cả **product** và **cached**. Không có thao tác đồng bộ dữ liệu giữa ba biến; chúng vốn đã trỏ tới cùng object.

### Địa chỉ tham chiếu khác với bản sao đối tượng

| Thao tác | Kết quả |
|---|---|
| `Product b = a;` | Sao chép giá trị tham chiếu; hai biến trỏ cùng object. |
| `new Product(a.getId(), a.getName())` | Tạo object Product mới với các giá trị được truyền vào. |
| `b.setName("Mới")` khi `b == a` | Thay đổi trạng thái object mà cả hai biến truy cập. |
| So sánh `a == b` | Kiểm tra hai biến có trỏ cùng object hay không. |
| So sánh `a.equals(b)` | Kiểm tra tính bằng nhau theo cách lớp định nghĩa. |

Không nên dùng `==` để so sánh nội dung nghiệp vụ của hai entity. `==` trả lời câu hỏi về identity của object; `equals` trả lời câu hỏi về equality theo hợp đồng của lớp.

## 3. Chia sẻ tham chiếu khi dùng MapKeyValueAdapter

MapKeyValueAdapter là adapter lưu trữ bằng Map trong bộ nhớ. Value được giữ dưới dạng object Java; adapter Map không tự serialize object thành dữ liệu bền vững hoặc tạo deep copy cho mỗi lần đọc và ghi. Do đó, với cách sử dụng Map adapter thông thường, cần xem entity mutable là object có thể được chia sẻ qua nhiều tham chiếu.

Ví dụ entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private final String id;

    private String name;

    public Product(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
~~~

Sử dụng template:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

KeyValueOperations operations =
    new KeyValueTemplate(new MapKeyValueAdapter());

Product product = new Product("SKU-01", "Bàn phím");
operations.insert(product);

product.setName("Bàn phím cơ");

Product loaded = operations.findById("SKU-01", Product.class);
System.out.println(loaded.getName());
~~~

Với Map adapter lưu object trực tiếp, thay đổi trên object đã lưu có thể được quan sát khi đọc lại vì Map đang giữ chính object đó. Nếu template và adapter không có lớp chuyển đổi hoặc sao chép bổ sung, tham chiếu trả về cũng có thể là cùng object. Không nên suy rộng hành vi này cho mọi KeyValueAdapter: adapter khác có thể serialize, ánh xạ hoặc sao chép value theo cách riêng.

### Vì sao điều này quan trọng?

Với Map adapter, ranh giới giữa object mà service đang sử dụng và object được lưu trong Map có thể không tách biệt. Ví dụ, một service nhận Product rồi thay đổi tên để phục vụ một màn hình xem trước có thể vô tình thay đổi luôn trạng thái đang được giữ trong Map.

Điều này có thể làm cho kết quả đọc phụ thuộc vào thứ tự các đoạn mã chạy. Một thành phần sửa object trước sẽ ảnh hưởng tới thành phần đọc sau.

## 4. Thay đổi object trong bộ nhớ và thao tác cập nhật dữ liệu

Cần phân biệt hai việc:

1. **Thay đổi trạng thái object:** gọi setter hoặc sửa một collection bên trong object.
2. **Ghi cập nhật qua abstraction lưu trữ:** gọi thao tác update/save mà adapter cung cấp hoặc yêu cầu.

Với MapKeyValueAdapter lưu trực tiếp object, thay đổi trạng thái trên cùng tham chiếu có thể lập tức nhìn thấy trong Map. Điều này có thể khiến ứng dụng tưởng rằng mọi adapter đều hoạt động như vậy.

Với adapter có serialization hoặc tạo bản sao, thay đổi object ở phía ứng dụng không nhất thiết làm thay đổi dữ liệu đã lưu. Ứng dụng cần gọi thao tác cập nhật theo hợp đồng của adapter hoặc repository. Khi chuyển từ Map adapter sang adapter khác, hãy xác minh rõ thời điểm dữ liệu được ghi.

Một quy tắc dễ bảo trì là coi entity đã đọc ra như một giá trị cần được cập nhật có chủ đích:

~~~java
Product product = operations.findById("SKU-01", Product.class);

if (product != null) {
    product.setName("Bàn phím cơ");
    operations.update(product);
}
~~~

Ví dụ này làm rõ ý định cập nhật. Cách adapter cụ thể xử lý object tham chiếu có thể khiến lệnh update không cần thiết để quan sát thay đổi trong Map, nhưng thao tác tường minh giúp mã nghiệp vụ dễ hiểu hơn và phù hợp hơn khi thay adapter. Hãy kiểm tra hợp đồng thao tác của adapter đang dùng; không giả định update có cùng tác dụng phụ ở mọi implementation.

## 5. Rủi ro khi chia sẻ object mutable

### Thay đổi ngoài dự kiến

Một service có thể thay đổi entity vì mục đích hiển thị, chuẩn hóa hoặc tính toán tạm thời. Nếu service đó đang giữ tham chiếu dùng chung với kho Map, dữ liệu được nhìn thấy ở nơi khác cũng có thể đổi theo.

### Khó xác định nguồn gốc thay đổi

Khi nhiều thành phần có quyền sửa cùng một object, rất khó xác định đoạn mã nào đã làm thay đổi trạng thái. Lỗi thường xuất hiện ở một thao tác đọc sau đó, trong khi nguyên nhân nằm ở một thao tác sửa trước đó.

### Trạng thái không nhất quán

Một object có nhiều thuộc tính liên quan có thể bị quan sát giữa chừng khi một đoạn mã đang cập nhật từng field. Ví dụ, cập nhật price và discount riêng rẽ có thể làm một luồng khác đọc được tổ hợp giá trị chưa hoàn chỉnh.

### Race condition giữa các luồng

Map adapter có thể dùng cấu trúc Map an toàn cho thao tác truy cập Map, nhưng điều đó không làm cho object mutable nằm trong Map tự động thread-safe. Hai luồng cùng gọi setter trên một Product vẫn có thể ghi đè thay đổi của nhau hoặc đọc trạng thái không nhất quán.

Không nên đánh đồng thread-safety của container với thread-safety của value. Nếu entity được chia sẻ giữa nhiều luồng, cần dùng immutable object, đồng bộ hóa phù hợp hoặc cơ chế cập nhật nguyên tử theo thiết kế.

## 6. Cách giảm rủi ro

### Ưu tiên immutable object khi phù hợp

Nếu entity không cần thay đổi sau khi tạo, hãy thiết kế lớp không cung cấp setter và dùng field final:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public final class ProductSnapshot {

    @Id
    private final String id;

    private final String name;

    public ProductSnapshot(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

Đây là ví dụ minh họa thiết kế immutable. Cần bảo đảm cơ chế mapping và entity instantiation của phiên bản Spring Data đang dùng hỗ trợ constructor tương ứng. Với object chứa List, Map hoặc object mutable khác, cần bảo vệ cả cấu trúc lồng bên trong.

### Tạo defensive copy ở ranh giới

Nếu service cần chỉnh sửa dữ liệu tạm thời, tạo một object riêng thay vì sửa trực tiếp object đang được chia sẻ:

~~~java
Product stored = operations.findById("SKU-01", Product.class);

if (stored != null) {
    Product draft = new Product(stored.getId(), stored.getName());
    draft.setName("Tên dùng để xem trước");

    // Chỉ dùng draft cho xử lý tạm thời.
    System.out.println(draft.getName());
}
~~~

**Defensive copy** là bản sao được tạo để bảo vệ object gốc khỏi thay đổi từ phía bên ngoài. Ví dụ trên sao chép các field đơn giản; nếu object có collection hoặc object lồng nhau, cần sao chép sâu các thành phần mutable mà service có thể sửa.

### Giới hạn quyền thay đổi

Không trả entity mutable cho mọi tầng của ứng dụng nếu tầng nhận chỉ cần đọc dữ liệu. Có thể trả về DTO hoặc interface chỉ đọc để giảm số nơi có thể thay đổi trạng thái.

~~~java
public record ProductView(String id, String name) {
}

Product product = operations.findById("SKU-01", Product.class);

ProductView view = product == null
    ? null
    : new ProductView(product.getId(), product.getName());
~~~

DTO là một bản biểu diễn dữ liệu phục vụ mục đích cụ thể. Việc tạo DTO tách phần đọc dữ liệu khỏi quyền thay đổi entity.

### Định nghĩa quy tắc cập nhật

Chọn một nơi chịu trách nhiệm thay đổi entity. Ví dụ, service nghiệp vụ nhận yêu cầu đổi tên, kiểm tra điều kiện rồi thực hiện thao tác cập nhật. Tránh để controller, mapper, cache và nhiều service cùng sửa một object mà không có quy tắc.

### Kiểm soát truy cập đồng thời

Nếu nhiều luồng cùng thao tác một entity, hãy thiết kế chính sách đồng bộ hóa. Có thể dùng immutable snapshot, lock ở phạm vi phù hợp hoặc cập nhật bằng cách tạo object mới. Chọn giải pháp theo yêu cầu nhất quán và mức độ truy cập đồng thời của ứng dụng.

## 7. Phân biệt identity, equality và bản sao

Ba khái niệm này thường bị nhầm lẫn:

| Khái niệm | Câu hỏi | Cách kiểm tra hoặc biểu hiện |
|---|---|---|
| Identity | Hai biến có trỏ cùng object? | Toán tử `==` |
| Equality | Hai object có được xem là bằng nhau theo nghiệp vụ? | `equals()` và `hashCode()` |
| Copy | Có một object mới với trạng thái được sao chép? | Constructor, factory hoặc mapper tạo object mới |

Hai object khác identity vẫn có thể bằng nhau theo equality nếu cùng ID và lớp định nghĩa `equals` như vậy. Ngược lại, hai biến có cùng identity luôn truy cập cùng một trạng thái object.

Không nên viết `equals` và `hashCode` dựa trên field mutable nếu object được dùng làm key trong HashMap hoặc HashSet. Khi field tham gia hash thay đổi sau khi thêm object vào collection, collection có thể không tìm thấy phần tử theo cách mong đợi.

Đối với MapKeyValueAdapter, key lưu entity thường được xác định từ metadata ID. Vì vậy, không nên thay đổi ID sau khi lưu. Việc thay đổi một thuộc tính nghiệp vụ như name khác với việc đổi key dùng để định vị bản ghi.

## 8. Tự kiểm tra

1. Khi thực hiện `Product second = first;`, có bao nhiêu object Product được tạo?
2. Vì sao thay đổi `second.setName(...)` có thể làm kết quả đọc qua `first` thay đổi?
3. MapKeyValueAdapter lưu object mutable trong Map có thể gây bất ngờ gì cho service khác đang dùng cùng tham chiếu?
4. Vì sao container thread-safe không đồng nghĩa với entity bên trong nó thread-safe?
5. Khi chuyển sang adapter có serialization, vì sao không nên dựa vào việc sửa object trong bộ nhớ để cập nhật dữ liệu đã lưu?
6. Defensive copy cần làm gì thêm khi entity có List hoặc object mutable lồng bên trong?

**Gợi ý trả lời:** phép gán tham chiếu không tạo object mới; hai biến cùng trỏ một object; thay đổi có thể được nhìn thấy qua các alias; an toàn của Map không bảo vệ trạng thái mutable của value; adapter có serialization cần thao tác ghi theo hợp đồng; defensive copy cần sao chép cả các thành phần mutable lồng nhau nếu chúng có thể bị sửa.

## Kết luận

Đối tượng mutable có thể được nhiều thành phần cùng tham chiếu. Với MapKeyValueAdapter, value được giữ trong bộ nhớ dưới dạng object Java, vì vậy việc chia sẻ tham chiếu có thể làm thay đổi trạng thái mà các thành phần khác đang quan sát. Hành vi này phụ thuộc implementation adapter và ranh giới chuyển đổi dữ liệu; không nên áp dụng giả định của Map cho mọi kho KeyValue. Thiết kế immutable, defensive copy, DTO chỉ đọc và quy tắc cập nhật tập trung giúp giảm thay đổi ngoài ý muốn, đồng thời làm cho ứng dụng dễ chuyển đổi adapter và an toàn hơn khi truy cập đồng thời.

