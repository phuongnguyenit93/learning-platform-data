# Biểu diễn quan hệ bằng định danh hoặc dữ liệu lồng nhau

## Bối cảnh

Trong ứng dụng Spring Data KeyValue, một entity thường được lưu trong một keyspace và được tìm bằng một key định danh. Khi mô hình nghiệp vụ có nhiều đối tượng liên quan, chẳng hạn khách hàng và đơn hàng, ta cần quyết định cách thể hiện mối quan hệ giữa chúng trong các value được lưu.

Spring Data KeyValue cung cấp hạ tầng ánh xạ entity, keyspace, `KeyValueTemplate` và repository để ứng dụng làm việc với dữ liệu khóa–giá trị. Bản thân mô hình key–value không cung cấp quan hệ khóa ngoại và phép nối dữ liệu như cơ sở dữ liệu quan hệ. Vì vậy, ứng dụng cần thiết kế cách lưu quan hệ phù hợp với cách đọc, cách cập nhật và vòng đời của dữ liệu.

Hai cách biểu diễn phổ biến là lưu định danh của đối tượng liên quan hoặc nhúng dữ liệu của đối tượng đó vào value hiện tại. Có thể kết hợp cả hai khi cần tham chiếu tới dữ liệu mới nhất nhưng vẫn phải giữ lại một bản chụp tại thời điểm nghiệp vụ xảy ra.

## Quan hệ trong mô hình key–value

Giả sử ứng dụng bán hàng có hai loại dữ liệu:

- `Customer` mô tả khách hàng và được lưu trong keyspace `customers`.
- `PurchaseOrder` mô tả đơn hàng và được lưu trong keyspace `orders`.

Một đơn hàng thuộc về một khách hàng, có nhiều dòng hàng và có địa chỉ giao hàng. Mô hình nghiệp vụ có thể diễn đạt bằng sơ đồ:

```mermaid
flowchart TD
    C[Customer<br/>customers / customer-42]
    O[PurchaseOrder<br/>orders / order-9001]
    A[AddressSnapshot<br/>địa chỉ giao hàng]
    L1[OrderLine<br/>dòng hàng 1]
    L2[OrderLine<br/>dòng hàng 2]
    O -. customerId = customer-42 .-> C
    O --> A
    O --> L1
    O --> L2
```

Sơ đồ thể hiện hai kiểu liên kết khác nhau. Đường nét đứt là tham chiếu bằng ID giữa hai entity được lưu độc lập. Các đường liền là dữ liệu được nhúng bên trong value của đơn hàng.

Một keyspace giúp nhóm các value theo loại hoặc mục đích. Nó không tự tạo ràng buộc tham chiếu giữa hai keyspace. Nếu `PurchaseOrder` lưu `customerId = "customer-42"`, ứng dụng phải tự tìm khách hàng tương ứng và quyết định xử lý thế nào khi key đó không tồn tại.

## Cách 1: Lưu định danh của đối tượng liên quan

Với cách này, mỗi entity được lưu độc lập. Entity giữ ID của entity liên quan thay vì nhúng toàn bộ đối tượng đó vào value.

Ví dụ, `Customer` có keyspace riêng:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String fullName;
    private String email;

    // Constructor, getter và setter được lược bớt.
}
```

Đơn hàng chỉ lưu ID khách hàng:

```java
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("orders")
public class PurchaseOrder {

    @Id
    private String id;

    private String customerId;
    private List<String> productIds;
    private String status;

    // Constructor, getter và setter được lược bớt.
}
```

Ví dụ trên dùng `customerId` và `productIds` như dữ liệu tham chiếu. `Customer` và `PurchaseOrder` là hai entity độc lập; thuộc tính ID cho biết ứng dụng cần tìm value ở keyspace tương ứng.

### Đọc dữ liệu qua tham chiếu

Khi cần hiển thị đơn hàng cùng thông tin khách hàng, ứng dụng thực hiện hai lần tra cứu. Một `KeyValueOperations` có thể thao tác với các kiểu entity khác nhau thông qua metadata của từng kiểu:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;

public class OrderReader {

    private final KeyValueOperations operations;

    public OrderReader(KeyValueOperations operations) {
        this.operations = operations;
    }

    public OrderView getOrder(String orderId) {
        PurchaseOrder order = operations
                .findById(orderId, PurchaseOrder.class)
                .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        Customer customer = operations
                .findById(order.getCustomerId(), Customer.class)
                .orElseThrow(() -> new IllegalStateException("Customer reference is invalid"));

        return new OrderView(order, customer);
    }
}
```

`OrderView` trong ví dụ là kiểu kết quả do ứng dụng định nghĩa. Mã minh họa giả định entity có getter tương ứng và ID của đơn hàng đã được cung cấp. Khi không tìm thấy khách hàng, ứng dụng phải chọn chính sách phù hợp: báo lỗi dữ liệu, hiển thị trạng thái thiếu liên kết hoặc dùng một quy trình khôi phục khác.

### Ưu điểm và chi phí

Tham chiếu bằng ID phù hợp khi đối tượng liên quan có vòng đời độc lập, được nhiều entity sử dụng hoặc có thể thay đổi thường xuyên. Thông tin khách hàng chỉ được lưu một lần; khi khách hàng đổi email, các đơn hàng vẫn trỏ tới cùng ID và có thể đọc thông tin mới nhất.

Đổi lại, để dựng một màn hình cần nhiều dữ liệu, ứng dụng phải thực hiện thêm thao tác đọc. Nếu một danh sách có nhiều đơn hàng và mỗi đơn lại được đọc riêng khách hàng, số lượt truy cập có thể tăng nhanh. Cần thiết kế cách đọc theo lô nếu adapter cung cấp API phù hợp, hoặc tạo mô hình đọc đã tổng hợp cho các màn hình có tải cao.

Các tham chiếu cũng có thể bị hỏng. Một khách hàng bị xóa trong khi đơn hàng còn giữ `customerId` sẽ tạo ra tham chiếu mồ côi. Spring Data KeyValue không tự bảo đảm khóa ngoại hay tự động xóa dây chuyền cho mọi adapter; ứng dụng phải định nghĩa quy tắc xóa và kiểm tra tính hợp lệ.

## Cách 2: Nhúng dữ liệu liên quan vào value

Với cách nhúng, dữ liệu con được lưu như một thuộc tính của entity cha. Khi đọc entity cha, ứng dụng nhận được cả phần dữ liệu lồng nhau mà không phải tra cứu một key khác.

Đơn hàng có thể lưu địa chỉ giao hàng và các dòng hàng ngay bên trong:

```java
import java.math.BigDecimal;
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("orders")
public class PurchaseOrder {

    @Id
    private String id;

    private String customerId;
    private AddressSnapshot shippingAddress;
    private List<OrderLine> lines;

    // Constructor, getter và setter được lược bớt.
}

public class AddressSnapshot {

    private String recipient;
    private String street;
    private String city;
    private String postalCode;

    // Constructor, getter và setter được lược bớt.
}

public class OrderLine {

    private String productId;
    private String productName;
    private int quantity;
    private BigDecimal unitPrice;

    // Constructor, getter và setter được lược bớt.
}
```

Trong ví dụ, `AddressSnapshot` và `OrderLine` là các đối tượng giá trị thuộc về đơn hàng. Chúng không cần keyspace và ID riêng nếu ứng dụng luôn đọc, cập nhật và xóa chúng cùng với đơn hàng. `customerId` vẫn là tham chiếu tới entity khách hàng độc lập.

### Khi nào nên nhúng?

Nhúng dữ liệu phù hợp khi dữ liệu con có kích thước giới hạn, thường được đọc cùng entity cha và có vòng đời gắn với entity cha. Địa chỉ giao hàng tại thời điểm đặt hàng là ví dụ điển hình: khách hàng có thể đổi địa chỉ mặc định sau này, nhưng đơn hàng cũ vẫn cần giữ địa chỉ đã dùng khi giao hàng.

Nhúng cũng giúp giảm số lần tra cứu cho các màn hình thường xuyên hiển thị cùng dữ liệu. Tuy nhiên, mỗi lần cập nhật phần dữ liệu lồng nhau thường kéo theo việc ghi lại entity cha theo cách mà adapter hỗ trợ. Value lớn dần có thể làm tăng chi phí đọc, ghi và truyền dữ liệu.

Không nên nhúng một danh sách không giới hạn hoặc dữ liệu được chia sẻ và cập nhật độc lập vào nhiều entity cha. Ví dụ, sao chép toàn bộ hồ sơ khách hàng vào mọi đơn hàng làm tăng trùng lặp và khiến việc sửa thông tin hiện tại trở nên khó kiểm soát. Nếu dữ liệu cần có lịch sử tại thời điểm giao dịch, hãy nhúng một bản chụp có chủ đích và đặt tên thể hiện rõ ý nghĩa như `shippingAddressSnapshot`.

## Cách 3: Kết hợp tham chiếu và dữ liệu lồng nhau

Nhiều mô hình thực tế cần cả hai cách. Đơn hàng giữ `customerId` để liên kết với hồ sơ khách hàng hiện tại, đồng thời nhúng tên người nhận và địa chỉ giao hàng tại thời điểm đặt hàng.

Ví dụ:

```java
@KeySpace("orders")
public class PurchaseOrder {

    @Id
    private String id;

    // Tham chiếu tới hồ sơ khách hàng hiện tại.
    private String customerId;

    // Bản chụp phục vụ nghiệp vụ của đơn hàng tại thời điểm đặt.
    private String customerNameAtPurchase;
    private AddressSnapshot shippingAddressSnapshot;

    private List<OrderLine> lines;

    // Constructor, getter và setter được lược bớt.
}
```

Khi hiển thị hồ sơ khách hàng, ứng dụng có thể đọc theo `customerId`. Khi xem lại chứng từ hoặc lịch sử giao dịch, ứng dụng dùng `customerNameAtPurchase` và `shippingAddressSnapshot` để giữ nguyên dữ liệu tại thời điểm đặt hàng.

Mô hình lai cần quy định rõ nguồn dữ liệu có thẩm quyền cho từng mục đích. Ví dụ, email liên hệ hiện tại lấy từ `Customer`; tên người nhận và địa chỉ trên đơn hàng lấy từ bản chụp. Nếu không quy định, hai bản dữ liệu có thể lệch nhau và gây nhầm lẫn khi cập nhật.

## Chọn cách biểu diễn theo kiểu quan hệ

Không có một cách biểu diễn phù hợp cho mọi quan hệ. Cần xét số lượng phần tử, cách truy cập và vòng đời của dữ liệu.

| Kiểu quan hệ | Dùng định danh khi | Nhúng dữ liệu khi |
| --- | --- | --- |
| Một-một (1:1) | Hai đối tượng có vòng đời hoặc quyền cập nhật độc lập | Đối tượng phụ luôn thuộc về đối tượng chính và luôn được đọc cùng nhau |
| Một-nhiều (1:N) | Danh sách lớn, tăng không giới hạn hoặc từng phần tử cần được truy cập riêng | Danh sách nhỏ, có giới hạn và luôn được xử lý cùng entity cha |
| Nhiều-nhiều (N:N) | Hai phía tồn tại độc lập và quan hệ có thể thay đổi thường xuyên | Chỉ nhúng một phần dữ liệu hiển thị nhỏ, ổn định hoặc bản chụp cần thiết |

### Quan hệ một-một

Một hồ sơ người dùng có thể tham chiếu tới một cấu hình riêng bằng `settingsId`. Nếu cấu hình chỉ là vài giá trị luôn được tải cùng hồ sơ và không có vòng đời riêng, có thể nhúng một đối tượng `Settings` vào `UserProfile`.

Nếu cần bảo đảm mỗi hồ sơ chỉ có một cấu hình tương ứng, ứng dụng phải kiểm tra quy tắc này khi tạo và cập nhật. Keyspace và key không tự tạo ràng buộc duy nhất xuyên qua các entity.

### Quan hệ một-nhiều

Với một đơn hàng có một số dòng hàng hữu hạn, nhúng `List<OrderLine>` thường tự nhiên vì các dòng hàng thuộc về đơn hàng và được xử lý cùng nhau.

Với một khách hàng có hàng triệu sự kiện hoạt động, không nên nhúng toàn bộ lịch sử vào một value khách hàng. Có thể lưu từng sự kiện bằng ID riêng trong keyspace `customer-events`, mỗi sự kiện giữ `customerId`. Cách này cho phép phân trang, giới hạn vòng đời và xử lý từng sự kiện độc lập, tùy năng lực truy vấn của adapter.

### Quan hệ nhiều-nhiều

Ví dụ một sản phẩm có thể thuộc nhiều danh mục và một danh mục có nhiều sản phẩm. Có thể lưu danh sách `categoryIds` ở sản phẩm hoặc `productIds` ở danh mục, nhưng phải xác định phía nào là nguồn dữ liệu chính. Nếu lưu cả hai phía, mỗi lần thêm hoặc xóa liên kết phải cập nhật cả hai nơi; thao tác nhiều bước có thể thất bại giữa chừng.

Khi quan hệ có thuộc tính riêng như thời điểm tham gia, vai trò hoặc trạng thái, hãy cân nhắc tạo entity liên kết, chẳng hạn `CategoryMembership`, có ID và keyspace riêng. Khi đó, quan hệ cũng có vòng đời và dữ liệu nghiệp vụ độc lập.

## Truy vấn và tìm kiếm theo quan hệ

Tìm một entity theo ID là thao tác tự nhiên của mô hình key–value. Tìm tất cả đơn hàng theo `customerId` là truy vấn theo thuộc tính của value, do query engine và adapter đảm nhận nếu có hỗ trợ.

Ví dụ repository có thể biểu diễn ý định truy vấn:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface PurchaseOrderRepository
        extends CrudRepository<PurchaseOrder, String> {

    List<PurchaseOrder> findByCustomerId(String customerId);
}
```

Khả năng thực thi và hiệu năng của truy vấn phụ thuộc query creator, query engine và adapter đang dùng. Với một Map trong bộ nhớ, việc lọc theo `customerId` có thể cần duyệt các value. Một phương thức repository không đồng nghĩa với việc hệ thống tự có chỉ mục hoặc khả năng join giữa keyspace `orders` và `customers`.

Nếu một truy vấn quan hệ xuất hiện thường xuyên, có thể cân nhắc các hướng sau:

- Thiết kế key hoặc keyspace để hỗ trợ mẫu truy cập chính, nếu adapter cho phép.
- Duy trì một cấu trúc tra cứu phụ ánh xạ `customerId` tới các `orderId` cần thiết.
- Lưu một số trường đã tổng hợp để phục vụ màn hình đọc nhiều.
- Tạo adapter hoặc query engine phù hợp khi cần khả năng truy vấn chuyên biệt.

Mỗi cấu trúc tra cứu phụ hoặc dữ liệu tổng hợp đều tạo thêm trách nhiệm cập nhật. Ứng dụng cần quy định cách đồng bộ khi tạo, đổi hoặc xóa entity gốc, cũng như cách sửa dữ liệu phụ khi một thao tác chỉ hoàn thành một phần.

## Vòng đời, tính nhất quán và xóa dữ liệu

Khi dùng tham chiếu bằng ID, cần xác định ai sở hữu dữ liệu và điều gì xảy ra khi một entity bị xóa. Một số chính sách thường gặp:

- **Restrict:** từ chối xóa entity đang được tham chiếu.
- **Cascade ở tầng ứng dụng:** tìm và xóa các dữ liệu phụ thuộc theo quy trình được định nghĩa.
- **Soft delete:** đánh dấu entity đã ngừng hoạt động, giữ lại để các tham chiếu lịch sử vẫn có thể được giải quyết.
- **Giữ tham chiếu lịch sử:** không xóa dữ liệu cần thiết cho chứng từ hoặc kiểm toán; có thể lưu thêm bản chụp tại thời điểm phát sinh.

Với dữ liệu nhúng, vòng đời thường đi theo entity cha. Xóa đơn hàng sẽ xóa cả địa chỉ chụp và các dòng hàng khi toàn bộ value đơn hàng bị xóa. Nếu một đối tượng lồng nhau cũng được dùng ở nơi khác, cần xem xét lại việc nhúng vì cập nhật một bản sao không cập nhật những bản sao còn lại.

Các thao tác cập nhật nhiều entity là một điểm cần chú ý. Ví dụ tạo đơn hàng và cập nhật chỉ mục đơn hàng theo khách hàng là hai lần ghi riêng. Nếu lần ghi thứ hai thất bại, hệ thống có thể còn đơn hàng nhưng thiếu mục trong chỉ mục. Map adapter trong bộ nhớ không tự cung cấp giao dịch nhiều entity hay cơ chế phục hồi cho quy trình này. Với adapter khác, cần kiểm tra rõ hỗ trợ giao dịch, tính nguyên tử và nhất quán mà adapter thực sự cung cấp.

Một quy trình ghi nhiều bước nên xác định thứ tự thao tác, cách xử lý lỗi, cách thử lại an toàn và cách phát hiện dữ liệu lệch. Có thể dùng tác vụ đối soát để tìm tham chiếu mồ côi hoặc tái tạo chỉ mục phụ từ dữ liệu gốc nếu quy mô và khả năng lưu trữ cho phép.

## Hiệu năng và khả năng mở rộng

Lựa chọn tham chiếu hay nhúng tác động trực tiếp tới chi phí đọc và ghi:

| Tiêu chí | Tham chiếu bằng ID | Dữ liệu lồng nhau |
| --- | --- | --- |
| Đọc một entity độc lập | Một lần đọc theo key | Cần đọc entity cha chứa nó |
| Đọc cả nhóm dữ liệu liên quan | Có thể cần nhiều lần tra cứu | Thường đọc cùng một value |
| Cập nhật đối tượng dùng chung | Cập nhật một entity gốc | Có thể phải cập nhật nhiều bản sao |
| Kích thước value | Nhỏ hơn, tách theo entity | Tăng theo dữ liệu được nhúng |
| Truy vấn độc lập theo phần tử con | Thuận tiện hơn nếu có key riêng | Phụ thuộc khả năng truy vấn value lồng nhau |
| Nguy cơ tham chiếu mồ côi | Có | Ít hơn với dữ liệu thực sự thuộc vòng đời cha |

Với Map adapter, cần nhớ dữ liệu nằm trong bộ nhớ của tiến trình. Một value lớn hoặc nhiều bản ghi không chỉ làm tăng chi phí xử lý mà còn tiêu thụ bộ nhớ của ứng dụng. Khả năng lọc theo thuộc tính cũng có thể cần duyệt nhiều value thay vì sử dụng chỉ mục chuyên dụng.

Không nên tối ưu bằng cách nhúng hoặc sao chép mọi thứ ngay từ đầu. Hãy bắt đầu từ các thao tác đọc/ghi chủ đạo, ước lượng số lượng phần tử và tốc độ thay đổi, sau đó đo chi phí trên adapter thực tế. Nếu backend thay đổi, cần đánh giá lại các giả định về truy vấn, kích thước value, tính nhất quán và độ bền.

## Quy trình thiết kế một quan hệ

Khi mô hình hóa quan hệ trong ứng dụng Spring Data KeyValue, có thể đi theo các bước sau:

1. Xác định các entity độc lập và định danh ổn định của chúng.
2. Xác định dữ liệu con có vòng đời riêng hay luôn đi cùng entity cha.
3. Liệt kê các thao tác đọc thường gặp: đọc theo ID, đọc kèm dữ liệu liên quan, lọc theo thuộc tính hay phân trang.
4. Chọn lưu ID, nhúng value hoặc kết hợp cả hai cho từng quan hệ.
5. Quy định nguồn dữ liệu có thẩm quyền nếu cùng một thông tin xuất hiện ở nhiều nơi.
6. Thiết kế hành vi khi tạo, cập nhật, xóa và khi tham chiếu không còn hợp lệ.
7. Kiểm tra khả năng truy vấn, tính nguyên tử, hiệu năng và độ bền của adapter đang sử dụng.

Ví dụ với đơn hàng: `Customer` là entity độc lập nên đơn hàng giữ `customerId`; `OrderLine` có vòng đời gắn với đơn hàng nên được nhúng; địa chỉ giao hàng là bản chụp lịch sử nên cũng được nhúng; danh sách sự kiện lớn của khách hàng nên được lưu thành các entity riêng có `customerId`.

## Những lỗi thiết kế thường gặp

- **Nhúng danh sách không giới hạn:** value tăng liên tục, khó phân trang và cập nhật một phần tử nhỏ.
- **Sao chép dữ liệu dùng chung mà không xác định mục đích:** các bản sao nhanh chóng lệch nhau. Nếu cần lịch sử, hãy biểu diễn rõ đó là snapshot.
- **Lưu ID nhưng không kiểm tra tham chiếu:** ứng dụng có thể tạo ra dữ liệu mồ côi mà không phát hiện.
- **Giả định có join hoặc khóa ngoại:** query method không tự tạo ra những bảo đảm của cơ sở dữ liệu quan hệ.
- **Cập nhật nhiều nơi mà không có quy trình phục hồi:** lỗi giữa các lần ghi có thể làm dữ liệu gốc và dữ liệu phụ không đồng bộ.
- **Để nhiều bản dữ liệu cùng làm nguồn chính:** khi cập nhật, không rõ nơi nào là giá trị đúng. Mỗi thuộc tính cần một nguồn có thẩm quyền theo mục đích sử dụng.

## Kết luận

Biểu diễn quan hệ trong Spring Data KeyValue là quyết định thiết kế về cách tổ chức value và cách ứng dụng điều phối việc đọc, cập nhật, xóa các đối tượng liên quan. Lưu định danh phù hợp với entity có vòng đời độc lập và được chia sẻ; nhúng dữ liệu phù hợp với value nhỏ, có giới hạn và luôn được sử dụng cùng entity cha; mô hình lai hữu ích khi cần cả liên kết tới dữ liệu hiện tại lẫn bản chụp lịch sử.

Keyspace, ID, `KeyValueTemplate` và repository cung cấp cách tổ chức và truy cập thống nhất. Tính toàn vẹn tham chiếu, chính sách cascade, giao dịch, chỉ mục và khả năng join vẫn phụ thuộc vào adapter cùng logic ứng dụng. Thiết kế tốt bắt đầu từ mẫu truy cập và vòng đời dữ liệu, sau đó mới chọn cấu trúc tham chiếu hay nhúng.
