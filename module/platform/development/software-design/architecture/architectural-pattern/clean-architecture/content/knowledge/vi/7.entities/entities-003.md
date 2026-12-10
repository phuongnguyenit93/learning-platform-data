# Thiết kế hành vi nghiệp vụ thay cho tập hợp getter và setter công khai

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao entity trong Clean Architecture cần bảo vệ **danh tính, trạng thái và bất biến nghiệp vụ**, thay vì chỉ chứa dữ liệu cùng các getter/setter.
2. Phát hiện **anemic domain model** và chỉ ra cách các setter công khai cho phép mã bên ngoài tạo ra trạng thái không hợp lệ.
3. Thiết kế phương thức theo **hành vi có ý nghĩa nghiệp vụ**, có tiền điều kiện, hậu điều kiện, thông báo lỗi và chuyển trạng thái rõ ràng.
4. Phân biệt trách nhiệm của entity với use case, domain service, DTO, ORM entity, adapter và composition root theo **Dependency Rule**.
5. Kiểm thử hành vi và bất biến bằng unit test độc lập HTTP, cơ sở dữ liệu và framework; đánh giá giới hạn của encapsulation trước tính đồng thời và tích hợp ngoài.

## 1. Entity là đối tượng có danh tính và hành vi

Trong Clean Architecture, **entity** biểu diễn các quy tắc và khái niệm nghiệp vụ có tính ổn định cao. Theo cách tiếp cận domain modeling, entity được nhận diện bởi **identity** duy trì qua các thay đổi trạng thái; hai đơn hàng có thông tin giống hệt nhau vẫn là hai đơn hàng khác nhau nếu chúng có mã đơn riêng.

Ví dụ, một đơn hàng có:

- **Danh tính:** mã đơn hàng.
- **Trạng thái vòng đời:** đang soạn, đã đặt, đã giao hoặc đã hủy.
- **Dữ liệu nghiệp vụ:** các dòng hàng, đơn giá đã chốt, số lượng.
- **Hành vi:** thêm mặt hàng, đổi số lượng khi còn soạn, đặt hàng, đánh dấu đã giao, hủy đơn hợp lệ.
- **Bất biến:** không thể đặt đơn rỗng; không thể sửa số lượng sau khi đặt; không thể giao một đơn đã hủy; tổng tiền không vượt miền biểu diễn cho phép.

Một entity không nhất thiết phải có giao diện người dùng, bảng dữ liệu hay một API riêng. Nó thể hiện **điều hệ thống cho phép xảy ra với một đối tượng nghiệp vụ**. Việc dùng ORM, HTTP hay framework nào là lựa chọn triển khai ở vòng ngoài.

So sánh với các khái niệm gần nhau:

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Entity** | Đây có phải cùng một đối tượng nghiệp vụ qua thời gian? | Đơn hàng O-102 vẫn là O-102 sau khi chuyển sang đã giao |
| **Value object** | Hai giá trị có tương đương về nội dung không? | Hai giá tiền 100.000 VND với cùng đơn vị |
| **Use case** | Ứng dụng phải phối hợp các bước nào để đạt mục tiêu? | Lấy đơn, áp dụng lệnh đặt hàng, lưu kết quả |
| **Domain service / policy** | Quy tắc không thuộc tự nhiên về một entity riêng lẻ nằm ở đâu? | Quy tắc phân bổ hạn mức giữa nhiều tài khoản |
| **Transport DTO** | Dữ liệu truyền qua giao thức có hình dạng gì? | JSON request đặt hàng, JSON response |
| **Persistence entity / row** | Dữ liệu được ánh xạ để lưu bằng cơ chế nào? | Bản ghi bảng orders hoặc JPA entity |

**Entity và aggregate root không phải từ đồng nghĩa.** Trong ví dụ này, Order có thể là aggregate root kiểm soát những dòng hàng bên trong; một entity như OrderShipment có thể thuộc aggregate khác tùy ranh giới nhất quán. Quyết định aggregate cần dựa trên bất biến và vòng đời nghiệp vụ, không dựa vào việc một class có khóa chính hay không.

## 2. Vì sao getter và setter công khai dễ gây lỗi?

Hãy xem thiết kế mà entity chỉ là túi dữ liệu:

~~~java
// Ví dụ có chủ ý minh họa thiết kế yếu
class Order {
    private String id;
    private String status;
    private long totalVnd;
    private java.util.List<OrderLine> items;

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public long getTotalVnd() { return totalVnd; }
    public void setTotalVnd(long totalVnd) { this.totalVnd = totalVnd; }

    public java.util.List<OrderLine> getItems() { return items; }
    public void setItems(java.util.List<OrderLine> items) {
        this.items = items;
    }
}
~~~

Nếu một service bên ngoài gọi:

~~~java
order.setStatus("SHIPPED"); // không xác nhận đơn đã được đặt
order.setTotalVnd(-50_000); // tổng tiền âm
order.getItems().clear();   // xóa tất cả dòng hàng
~~~

thì entity không tự bảo vệ được các quy tắc quan trọng. Mã kiểm tra có thể bị phân tán vào controller HTTP, use case, batch job, message consumer hoặc repository. Một luồng có kiểm tra còn luồng khác có thể quên, dẫn đến dữ liệu sai.

Mô hình chỉ có trường dữ liệu và accessor, trong khi nghiệp vụ nằm gần như hoàn toàn ở các service bên ngoài, thường được gọi là **anemic domain model**. Vấn đề của nó không nằm ở việc tồn tại getter; vấn đề là **quyền quyết định cách trạng thái được thay đổi nằm ở quá nhiều nơi**.

### Getter không phải là điều cấm

Một getter chỉ đọc có thể hoàn toàn hợp lý, chẳng hạn lấy mã đơn hàng, trạng thái hiện tại, tổng tiền hoặc một danh sách bất biến để hiển thị. Điều cần tránh là **trả về tham chiếu có thể sửa đổi** vào cấu trúc nội bộ, hoặc công bố setter cho những trạng thái mà chỉ một hành vi nghiệp vụ mới được quyền thay đổi.

Ví dụ:

- Có thể cung cấp **order.status()** để use case hiển thị trạng thái.
- Nên cung cấp **order.place()** thay vì **order.setStatus(PLACED)**.
- Nên cung cấp **order.changeQuantity(sku, quantity)** thay vì cho mã ngoài sửa trực tiếp dòng hàng.
- Có thể cung cấp **order.items()** nếu kết quả là snapshot hoặc read-only view an toàn.

Đây là tinh thần **“Tell, Don't Ask”**: yêu cầu đối tượng thực hiện một hành vi mà nó chịu trách nhiệm, thay vì đọc nhiều thuộc tính rồi thao tác trạng thái từ bên ngoài.

## 3. Bắt đầu từ bất biến và vòng đời, không bắt đầu từ danh sách field

Trước khi viết code, người thiết kế nên hỏi:

1. Entity nào có danh tính độc lập? Cái gì chỉ là giá trị đi kèm?
2. Trạng thái hợp lệ là gì? Chuyển trạng thái nào được phép?
3. Điều kiện nào phải đúng **trước** khi thực hiện hành vi?
4. Điều gì phải đúng **sau** khi hành vi thành công?
5. Nếu điều kiện không thỏa, hệ thống phải giữ trạng thái cũ thế nào?
6. Quy tắc nào entity tự quyết định được và quy tắc nào cần use case phối hợp với bên ngoài?

Xét một đơn hàng thương mại điện tử với **chính sách giả định**:

- Đơn mới ở trạng thái **DRAFT**; chỉ DRAFT được thêm, xóa hoặc đổi số lượng dòng hàng.
- Một dòng hàng có mã sản phẩm không rỗng, đơn giá VND nguyên dương và số lượng nguyên dương.
- Trong ví dụ, một sản phẩm chỉ xuất hiện **một dòng**; người dùng đổi số lượng bằng hành vi riêng.
- Đơn chỉ được chuyển **DRAFT → PLACED** khi có ít nhất một dòng hợp lệ và tổng tiền biểu diễn được.
- Đơn **PLACED** có thể chuyển sang **SHIPPED** hoặc **CANCELLED**.
- Đơn **SHIPPED** hoặc **CANCELLED** là trạng thái kết thúc trong phạm vi ví dụ; không thay đổi nội dung hoặc trạng thái bằng những phương thức trên.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT: create
    DRAFT --> DRAFT: addItem / changeQuantity / removeItem
    DRAFT --> PLACED: place (ít nhất 1 dòng)
    PLACED --> SHIPPED: markShipped
    PLACED --> CANCELLED: cancel
    SHIPPED --> [*]
    CANCELLED --> [*]
~~~

Mỗi mũi tên là một **hành vi có tên nghiệp vụ**. Không có mũi tên từ SHIPPED về DRAFT; việc thêm một setter cho status sẽ khiến mọi chuyển trạng thái đều có thể xảy ra mà không qua kiểm tra.

### Ma trận tiền điều kiện và hậu điều kiện

| Hành vi | Tiền điều kiện | Hậu điều kiện khi thành công | Khi bị từ chối |
| --- | --- | --- | --- |
| **addItem** | DRAFT, SKU mới, giá và số lượng hợp lệ | Thêm đúng một dòng; tổng tiền vẫn hợp lệ | Giữ nguyên danh sách |
| **changeQuantity** | DRAFT, SKU tồn tại, số lượng mới hợp lệ | Cập nhật đúng một dòng | Không đổi dòng hàng |
| **removeItem** | DRAFT, SKU tồn tại | Loại bỏ dòng hàng | Không đổi danh sách |
| **place** | DRAFT, có ít nhất một dòng, tổng tiền hợp lệ | Trạng thái trở thành PLACED | Trạng thái giữ DRAFT |
| **markShipped** | PLACED | Trạng thái thành SHIPPED | Giữ nguyên trạng thái |
| **cancel** | PLACED | Trạng thái thành CANCELLED | Giữ nguyên trạng thái |

Lưu ý: chính sách giao hàng thực tế còn phải kiểm tra thanh toán, tồn kho, chứng từ, vận chuyển và quyền tác nhân. Những quy tắc đó cần được phân tích trước khi bổ sung vào use case/entity; ví dụ chỉ cố ý giới hạn một vòng đời nhỏ, dễ kiểm chứng.

## 4. Thiết kế rich entity bằng Java

Ví dụ dưới đây sử dụng Java 17+ và chỉ dùng kiểu chuẩn của JDK. Mỗi đoạn có chú thích tên file; khi đưa vào dự án thực tế, đặt các class trong package **domain** phù hợp. Không có HTTP request, JPA annotation, SQL hoặc kiểu riêng của framework trong lớp miền.

### 4.1. Value object giữ những giá trị hợp lệ

~~~java
// domain/OrderId.java
public record OrderId(String value) {
    public OrderId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("OrderId không hợp lệ");
        }
    }
}
~~~

~~~java
// domain/OrderLine.java
public record OrderLine(String sku, long unitPriceVnd, int quantity) {
    public OrderLine {
        if (sku == null || sku.isBlank()
                || unitPriceVnd <= 0 || quantity <= 0) {
            throw new DomainRuleViolation("INVALID_LINE");
        }
    }

    public OrderLine withQuantity(int newQuantity) {
        return new OrderLine(sku, unitPriceVnd, newQuantity);
    }

    public long lineTotalVnd() {
        try {
            return Math.multiplyExact(unitPriceVnd, quantity);
        } catch (ArithmeticException ex) {
            throw new DomainRuleViolation("AMOUNT_OVERFLOW");
        }
    }
}
~~~

OrderId và OrderLine là **value object bất biến** trong ví dụ: tạo xong thì không sửa trực tiếp. Thay số lượng là tạo OrderLine mới qua **withQuantity**, và entity chịu trách nhiệm quyết định khi nào được thay thế dòng cũ.

### 4.2. Lỗi nghiệp vụ có mã lý do ổn định

~~~java
// domain/DomainRuleViolation.java
public final class DomainRuleViolation extends RuntimeException {
    private final String code;

    public DomainRuleViolation(String code) {
        super(code);
        this.code = code;
    }

    public String code() {
        return code;
    }
}
~~~

Lớp lỗi này thuộc domain; HTTP adapter sẽ ánh xạ nó sang response thích hợp, còn CLI có thể hiển thị thông báo chữ. Domain không cần biết HTTP 400, 409 hay thư viện xử lý exception cụ thể. Trong sản phẩm thực, có thể dùng kiểu lỗi có cấu trúc hoặc result type để thể hiện expected failures.

### 4.3. Order giữ trạng thái và công bố hành vi có kiểm soát

~~~java
// domain/OrderStatus.java
public enum OrderStatus {
    DRAFT, PLACED, SHIPPED, CANCELLED
}
~~~

~~~java
// domain/Order.java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class Order {
    private final OrderId id;
    private OrderStatus status = OrderStatus.DRAFT;
    private final Map<String, OrderLine> lines = new LinkedHashMap<>();

    private Order(OrderId id) {
        this.id = Objects.requireNonNull(id);
    }

    public static Order start(OrderId id) {
        return new Order(id);
    }

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }

    // Snapshot: caller không thể xóa/sửa các dòng đang lưu trong entity.
    public List<OrderLine> items() {
        return List.copyOf(lines.values());
    }

    public long totalVnd() {
        long total = 0;
        for (OrderLine line : lines.values()) {
            total = checkedAdd(total, line.lineTotalVnd());
        }
        return total;
    }

    public void addItem(String sku, long priceVnd, int quantity) {
        requireDraft();
        OrderLine candidate = new OrderLine(sku, priceVnd, quantity);
        if (lines.containsKey(sku)) {
            throw new DomainRuleViolation("ITEM_ALREADY_EXISTS");
        }

        // Kiểm tra overflow trước khi sửa trạng thái nội bộ.
        checkedAdd(totalVnd(), candidate.lineTotalVnd());
        lines.put(sku, candidate);
    }

    public void changeQuantity(String sku, int quantity) {
        requireDraft();
        OrderLine original = lines.get(sku);
        if (original == null) {
            throw new DomainRuleViolation("ITEM_NOT_FOUND");
        }

        OrderLine replacement = original.withQuantity(quantity);
        long otherItems = Math.subtractExact(
            totalVnd(), original.lineTotalVnd()
        );
        checkedAdd(otherItems, replacement.lineTotalVnd());
        lines.put(sku, replacement);
    }

    public void removeItem(String sku) {
        requireDraft();
        if (!lines.containsKey(sku)) {
            throw new DomainRuleViolation("ITEM_NOT_FOUND");
        }
        lines.remove(sku);
    }

    public void place() {
        requireDraft();
        if (lines.isEmpty()) {
            throw new DomainRuleViolation("EMPTY_ORDER");
        }
        totalVnd(); // Kiểm tra khả năng biểu diễn tổng tiền.
        status = OrderStatus.PLACED;
    }

    public void markShipped() {
        requirePlaced();
        status = OrderStatus.SHIPPED;
    }

    public void cancel() {
        requirePlaced();
        status = OrderStatus.CANCELLED;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new DomainRuleViolation("ORDER_NOT_EDITABLE");
        }
    }

    private void requirePlaced() {
        if (status != OrderStatus.PLACED) {
            throw new DomainRuleViolation("INVALID_TRANSITION");
        }
    }

    private static long checkedAdd(long a, long b) {
        try {
            return Math.addExact(a, b);
        } catch (ArithmeticException ex) {
            throw new DomainRuleViolation("AMOUNT_OVERFLOW");
        }
    }
}
~~~

Những điểm chủ chốt:

1. **Không có setStatus, setItems hay setTotalVnd.** Trạng thái chỉ đổi qua các hành vi đã định nghĩa.
2. **Mã định danh bất biến.** Không có thao tác bên ngoài sửa identity của đơn.
3. **Bất biến được bảo vệ trước khi mutation.** Ví dụ addItem và changeQuantity xác thực số lượng, SKU và tổng tiền trước khi thay dữ liệu trong map.
4. **Không để lộ collection mutable.** items() trả một danh sách snapshot; OrderLine là record bất biến. Người gọi có thể đọc nhưng không thể thay đổi Order qua collection đó.
5. **Tổng tiền là dữ liệu suy ra.** Không có trường totalVnd có thể bị đặt tùy ý và sai lệch với các dòng hàng.
6. **Chuyển trạng thái có tên nghiệp vụ.** place, markShipped và cancel có tiền điều kiện rõ ràng.
7. **Không chứa phụ thuộc kỹ thuật.** Thay framework hoặc database không làm thay đổi chữ ký phương thức domain trong ví dụ.

Số tiền sử dụng **VND nguyên dạng long** để minh họa việc tránh sai số của số thực dấu phẩy động. Với hệ thống có nhiều loại tiền, chính sách làm tròn, giới hạn thuế/phí hoặc ngoại tệ, nên dùng Money value object và mô hình giá/phí thích hợp. Trong ví dụ này, Math.addExact và Math.multiplyExact bảo vệ khỏi tràn số nguyên.

### Vì sao tạo phương thức place thay cho setStatus?

Với một setter tổng quát, caller có thể chuyển DRAFT thẳng sang SHIPPED. Với **place()**, entity tự kiểm tra trạng thái và tính hợp lệ của đơn. Nếu sau này quy tắc “phải có thông tin giao hàng” được xác nhận là bất biến thuộc đơn, nhóm có thể cập nhật đúng hành vi **place** và unit test tương ứng, thay vì đi tìm mọi nơi từng gọi setStatus.

Các hành vi không nên chỉ đặt tên lại từ setter. Phương thức **setPlaced()** mà không bảo vệ điều kiện cũng không tạo ra encapsulation nghiệp vụ. Hãy thiết kế theo **ý nghĩa của quyết định** và **bảo đảm sau quyết định**.

## 5. “Tell, Don't Ask” và phân chia trách nhiệm

So sánh hai cách thực hiện việc đặt đơn:

~~~java
// Cách yếu: use case tự diễn giải rồi sửa dữ liệu.
if (order.getStatus().equals("DRAFT")
        && !order.getItems().isEmpty()) {
    order.setStatus("PLACED");
}
~~~

~~~java
// Cách tốt hơn: use case yêu cầu entity thực hiện hành vi.
order.place();
~~~

Ở cách thứ hai, use case không cần biết chi tiết “đơn rỗng thì bị từ chối” hoặc cách trạng thái được lưu. Khi quy tắc nghiệp vụ thay đổi, entity là nơi thể hiện chính sách và unit test sẽ kiểm tra trực tiếp.

Tuy nhiên, **không đẩy mọi thứ vào entity**. Những trách nhiệm thường thuộc use case hoặc adapter:

| Công việc | Nơi đặt hợp lý | Vì sao |
| --- | --- | --- |
| Kiểm tra đơn còn DRAFT trước khi thêm hàng | Entity | Bất biến trạng thái nội tại |
| Kiểm tra số lượng dương và tổng tiền không tràn | Value object và entity | Bất biến của giá trị và đơn |
| Lấy đơn giá được phép từ catalog đáng tin cậy | Use case gọi output port | Entity không nên truy vấn API hoặc database |
| Xác thực người đang thao tác và quyền đặt đơn | Inbound adapter xác thực; use case/domain policy đánh giá quyền | Cần ngữ cảnh ngoài bản thân đơn |
| Điều phối kiểm tra tồn kho, lưu đơn, gửi sự kiện | Use case và các output port | Phối hợp nguồn lực, thứ tự bước |
| Biến domain error thành HTTP status/JSON | Interface adapter/presenter | Phụ thuộc giao thức HTTP |
| Tạo JPA entity, SQL, transaction manager | Persistence adapter/composition root | Chi tiết framework/database |

Ví dụ use case **PlaceOrder** có thể được biểu diễn bằng các kiểu do application sở hữu:

~~~java
// application/OrderRepository.java
public interface OrderRepository {
    Order load(OrderId id);
    void save(Order order);
}

// application/PlaceOrder.java
public final class PlaceOrder {
    private final OrderRepository orders;

    public PlaceOrder(OrderRepository orders) {
        this.orders = orders;
    }

    public PlaceOrderResult execute(OrderId id) {
        Order order = orders.load(id);
        order.place();                // Quy tắc nằm ở entity.
        orders.save(order);           // Cơ chế lưu nằm sau port.
        return new PlaceOrderResult(
            order.id(), order.totalVnd(), order.status()
        );
    }
}

public record PlaceOrderResult(
    OrderId orderId,
    long totalVnd,
    OrderStatus status
) {}
~~~

Đây là các mảnh mã minh họa theo từng file: đặt mỗi public class/interface/record trong file Java phù hợp và thêm import/package tương ứng khi tích hợp. Port **OrderRepository** thuộc về application; persistence adapter triển khai nó bằng SQL, ORM hoặc storage khác. Điều này tuân thủ **Dependency Rule**: mã phía trong không import kiểu của adapter phía ngoài.

**Nguồn đơn giá:** use case thêm mặt hàng phải lấy đơn giá từ nguồn được tin cậy, ví dụ ProductCatalog port, rồi truyền giá đã xác thực vào hành vi addItem. Nếu lấy trực tiếp priceVnd do browser tự gửi mà không kiểm tra, entity chỉ bảo đảm giá dương, **không thể tự biết giá đó có đúng chính sách bán hàng hay không**. Bất biến nội tại và chính sách về nguồn dữ liệu đầu vào là hai trách nhiệm khác nhau.

### Trách nhiệm của domain service

Không phải quy tắc nào cũng tự nhiên thuộc một entity. Ví dụ, chuyển tiền giữa hai tài khoản liên quan hạn mức và số dư của cả hai; tính giá bảo hiểm có thể cần một chính sách độc lập với từng hợp đồng. Khi quy tắc không thuộc tự nhiên về một entity cụ thể, cân nhắc **domain service** hoặc policy thuần, rồi để use case điều phối dữ liệu và lưu trữ.

Điều cần tránh là chuyển toàn bộ nghiệp vụ sang một **OrderService** đa năng, còn Order chỉ làm nhiệm vụ giữ field. Domain service nên giải quyết một vấn đề nghiệp vụ rõ ràng, không trở thành nơi đặt mọi setter thay mặt entity.

## 6. Encapsulation không chỉ là từ khóa private

Một class có tất cả field private vẫn có thể bị thao túng nếu công bố setter cho mọi field. Ngược lại, một getter trả immutable value object thường không làm mất bất biến. Chất lượng encapsulation được đánh giá bằng **những trạng thái mà mã ngoài có thể tạo ra**, không chỉ bằng modifier.

Các lỗi tinh vi cần chú ý:

### 6.1. Trả tham chiếu collection nội bộ

~~~java
public List<OrderLine> items() {
    return internalItems; // Dễ làm rò rỉ mutable collection
}
~~~

Nếu internalItems là ArrayList, caller có thể gọi clear(), add() hoặc remove() mà không qua hành vi Order. Trong ví dụ chính, **List.copyOf(lines.values())** trả snapshot không thể chỉnh sửa. Cũng phải bảo đảm phần tử chứa trong snapshot bất biến; một List không cho add/remove vẫn không an toàn nếu phần tử là object mutable công khai.

### 6.2. Sửa từng field rồi mới validate

Nếu changeQuantity sửa số lượng trước rồi mới kiểm tra tổng tiền, một exception có thể để entity ở trạng thái dở dang. Để tránh điều này:

- Tạo và validate giá trị mới trước.
- Tính ảnh hưởng của thay đổi bằng dữ liệu tạm.
- Chỉ cập nhật state sau khi toàn bộ kiểm tra nội tại thành công.

Nguyên tắc này giúp bảo đảm **một phương thức domain không để lại trạng thái hỏng khi thất bại**. Nó khác với atomicity giữa nhiều entity hoặc nhiều database, vốn cần chính sách transaction ở use case/hạ tầng.

### 6.3. Dùng kiểu nguyên thủy vô nghĩa

Nếu phương thức nhận hai tham số kiểu String, caller dễ đảo nhầm orderId và readerId. Các kiểu như OrderId, ReaderId, Money và Quantity có thể biểu đạt ý nghĩa, thêm kiểm tra hợp lệ và giảm nhầm lẫn. Không cần value object cho mọi giá trị; ưu tiên nơi có bất biến hoặc thuật ngữ miền quan trọng.

### 6.4. Cho phép tạo entity không hợp lệ

Constructor/factory phải thiết lập bất biến ban đầu. Nếu một entity mới có thể ở DRAFT rỗng theo nghiệp vụ, đó là **trạng thái khởi đầu hợp lệ**, không phải ngoại lệ. Khi entity được chuyển sang PLACED, chính sách mới yêu cầu ít nhất một dòng.

Tách rõ bất biến **luôn đúng ở mọi trạng thái** (ID không rỗng, dòng hàng hợp lệ, tổng tiền biểu diễn được) với điều kiện **chỉ đúng khi thực hiện hành vi** (đơn đã đặt phải có hàng). Không nên ép trạng thái DRAFT phải thỏa mọi ràng buộc dành cho PLACED.

## 7. Persistence, ORM và khôi phục entity

Với Clean Architecture, domain entity cần độc lập khỏi schema và framework. JPA entity có thể cần constructor không tham số, proxy và annotation @Entity; đó là yêu cầu của persistence, không nhất thiết là yêu cầu nghiệp vụ.

Một hướng triển khai:

~~~mermaid
flowchart LR
    UI["HTTP controller"] --> UC["PlaceOrder use case"]
    UC --> D["Order entity"]
    UC --> P["OrderRepository port"]
    A["JpaOrderRepository adapter"] -->|implements| P
    A --> M["OrderRow / JPA entity"]
    M --> DB[("Database")]
~~~

Adapter chịu trách nhiệm ánh xạ:

1. Đọc bản ghi từ database hoặc ORM.
2. Chuyển giá trị lưu trữ thành các value object và trạng thái miền hợp lệ.
3. Khôi phục Order bằng cơ chế **rehydration** được thiết kế riêng, có xác thực dữ liệu lịch sử và ràng buộc trạng thái.
4. Sau khi use case gọi hành vi, chuyển trạng thái miền sang dữ liệu lưu trữ và commit.

**Không mở setStatus/setItems công khai chỉ để ORM dễ gán giá trị.** Có thể tạo persistence model riêng và factory khôi phục có kiểm soát. Factory này nên kiểm tra những trạng thái không thể xảy ra, như đơn SHIPPED không có dòng hàng, và giữ nguyên identity. Cơ chế khôi phục không nên kích hoạt lại side effect nghiệp vụ như gửi email hoặc phát sự kiện đã xảy ra trong quá khứ.

Nếu cần dùng chung domain entity và JPA entity vì ràng buộc dự án, hãy coi đó là một **đánh đổi kiến trúc có ý thức** và kiểm tra xem annotation, proxy hoặc lazy loading có làm méo hợp đồng lõi không. Đừng giả định cứ dùng ORM là không thể có rich domain model; sự khác biệt nằm ở mức độ cách ly và kiểm soát phụ thuộc.

## 8. Giới hạn của entity: quyền truy cập, đồng thời và tính nhất quán

Entity có thể giữ bất biến **trong một phiên bản trạng thái đang có trong bộ nhớ**. Nhưng riêng một object không bảo đảm đúng toàn hệ thống.

### Tranh chấp cập nhật

Hai request có thể cùng đọc đơn DRAFT. Request A gọi place(); request B gọi addItem() trên bản sao cũ. Nếu repository lưu đè không kiểm tra phiên bản, kết quả cuối có thể vi phạm quyết định nghiệp vụ đã thành công.

Use case và persistence adapter cần cơ chế nhất quán thích hợp, ví dụ **optimistic concurrency** với version, transaction/locking hoặc cập nhật có điều kiện. Khi lưu có xung đột, use case phải xử lý theo yêu cầu: báo lỗi, tải lại rồi áp dụng lại hành vi, hoặc retry có giới hạn. Không thể giải quyết vấn đề này chỉ bằng việc thay setter thành phương thức.

### Quyền thao tác

Order.place() có thể bảo vệ trạng thái, nhưng bản thân nó không biết người đang gọi có quyền đặt đơn hay không trừ khi mô hình nghiệp vụ yêu cầu truyền thông tin quyền phù hợp. Use case thường kiểm tra danh tính/ủy quyền trước khi gọi entity. Các quy tắc ủy quyền mang ý nghĩa miền có thể được diễn đạt bằng domain policy; việc giải mã token hoặc đọc HTTP session phải ở adapter.

### Side effect và quy tắc liên hệ với bên ngoài

Entity không nên tự gọi SMTP, payment SDK hoặc trực tiếp ghi SQL. Nó có thể quyết định **điều kiện nào cho phép hành vi**, trả kết quả hoặc ghi nhận domain event. Use case/adapter điều phối side effect và chính sách giao dịch. Nếu yêu cầu tính chính xác giữa lưu đơn và phát sự kiện, có thể cần outbox, retry và idempotency.

## 9. Kiểm thử hành vi thay vì kiểm thử getter/setter

Những kiểm thử có giá trị của entity tập trung vào **trạng thái trước hành vi → kết quả hoặc lỗi → bất biến sau hành vi**. Không nhất thiết viết test chỉ để xác nhận getter trả đúng field vừa gán.

### Ví dụ JUnit 5

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderTest {
    @Test
    void cannotPlaceEmptyOrder() {
        Order order = Order.start(new OrderId("O-1"));

        DomainRuleViolation error = assertThrows(
            DomainRuleViolation.class, order::place
        );

        assertEquals("EMPTY_ORDER", error.code());
        assertEquals(OrderStatus.DRAFT, order.status());
    }

    @Test
    void cannotEditAfterPlaced() {
        Order order = Order.start(new OrderId("O-2"));
        order.addItem("BOOK-1", 120_000, 2);
        order.place();

        DomainRuleViolation error = assertThrows(
            DomainRuleViolation.class,
            () -> order.changeQuantity("BOOK-1", 5)
        );

        assertEquals("ORDER_NOT_EDITABLE", error.code());
        assertEquals(240_000, order.totalVnd());
        assertEquals(2, order.items().get(0).quantity());
    }

    @Test
    void cannotShipCancelledOrder() {
        Order order = Order.start(new OrderId("O-3"));
        order.addItem("BOOK-1", 100_000, 1);
        order.place();
        order.cancel();

        assertThrows(DomainRuleViolation.class, order::markShipped);
        assertEquals(OrderStatus.CANCELLED, order.status());
    }

    @Test
    void returnedItemsCannotMutateOrder() {
        Order order = Order.start(new OrderId("O-4"));
        order.addItem("BOOK-1", 50_000, 1);

        assertThrows(UnsupportedOperationException.class,
            () -> order.items().clear());
        assertEquals(1, order.items().size());
    }
}
~~~

Nên bổ sung kiểm thử ranh giới: số lượng bằng 0, SKU trống, dòng trùng SKU, thay mặt hàng không tồn tại, tràn tổng tiền, đặt đơn sau khi hủy, hủy đơn sau khi giao và cộng nhiều dòng hàng. Nếu domain có chính sách thời gian, nên truyền thời điểm hoặc business clock từ ngoài để kiểm thử xác định.

**Kiểm thử phân tầng:**

- **Unit test entity/value object:** chỉ dựng object và gọi hành vi; không cần Spring context hay database.
- **Use case test:** thay repository/catalog/payment gateway bằng fake port; xác minh phối hợp và xử lý lỗi.
- **Integration test adapter:** kiểm tra mapping, giao dịch và xung đột phiên bản với storage thật hoặc môi trường thử nghiệm phù hợp.
- **Architecture test:** kiểm tra package domain không phụ thuộc HTTP, JPA, SQL driver hay adapter.

Nếu unit test của Order phải gọi HTTP hoặc bật ORM để kiểm tra “đơn rỗng không thể đặt”, đó là dấu hiệu cần xem lại ranh giới phụ thuộc.

## 10. Khi nào rich entity có thể không cần thiết?

Không phải mọi dữ liệu trong hệ thống đều phải trở thành entity có nhiều phương thức nghiệp vụ.

- **Read model/CQRS projection** phục vụ hiển thị báo cáo có thể là DTO chỉ đọc.
- **Tác vụ CRUD đơn giản** không có bất biến đáng kể có thể dùng mô hình đơn giản và application service nhỏ, miễn là quy tắc và ranh giới phụ thuộc vẫn rõ ràng.
- **Value object** như Money hoặc Address thường bất biến và có hành vi tính toán/validate riêng, nhưng không có danh tính vòng đời kiểu entity.
- **Hành vi liên quan nhiều aggregate hoặc dịch vụ ngoài** có thể thuộc domain service và use case; cố đưa tất cả vào một entity sẽ tạo “god object”.

Mục tiêu là **đặt các quy tắc ở nơi sở hữu thông tin và quyết định**, giảm số điểm có thể phá vỡ bất biến. Đánh giá chi phí của abstraction trước khi tạo nhiều lớp hoặc phương thức.

### Dấu hiệu nên tái cấu trúc

| Dấu hiệu | Câu hỏi cần đặt | Hướng xử lý gợi ý |
| --- | --- | --- |
| setStatus gọi tại nhiều controller | Ai quyết định chuyển trạng thái hợp lệ? | Đưa hành vi vào entity |
| Cùng một điều kiện được kiểm tra ở nhiều service | Đây có phải bất biến của entity? | Gom kiểm tra vào phương thức nghiệp vụ |
| getItems trả danh sách mutable | Caller có thể bỏ qua điều kiện thêm/xóa? | Snapshot hoặc read-only view an toàn |
| Cần khởi tạo ORM để thử tính tổng tiền | Domain có đang phụ thuộc infrastructure? | Tách domain model khỏi persistence mapping |
| Một entity gửi email và gọi API ngoài | Quy tắc và side effect có bị trộn? | Đưa orchestration vào use case, cơ chế vào adapter |
| Mỗi hành vi chỉ gọi một setter rồi return | Có thực sự có quy tắc được bảo vệ? | Tên hành vi và tiền/hậu điều kiện phải có ý nghĩa |

## 11. Quy trình chuyển từ anemic model sang entity có hành vi

Với một tính năng đã tồn tại, có thể làm theo thứ tự:

1. **Liệt kê các nơi thay đổi entity:** tìm setStatus, setTotal, setItems, các lệnh sửa collection và truy vấn state trước khi sửa.
2. **Viết ra bất biến và trạng thái hợp lệ:** nêu chính xác điều kiện trước/sau, trường hợp từ chối, lỗi và độ ưu tiên nếu nhiều điều kiện cùng sai.
3. **Đặt tên hành vi bằng ngôn ngữ miền:** place, cancel, changeQuantity thay cho update, setField hoặc saveData.
4. **Đưa validation phù hợp vào entity/value object:** thiết kế phương thức thực hiện kiểm tra trước khi mutation và giữ state nhất quán nếu thất bại.
5. **Thu hẹp API công khai:** bỏ setter nguy hiểm, không lộ mutable collection, giữ getter chỉ đọc cần thiết; định nghĩa cơ chế khôi phục dữ liệu lịch sử.
6. **Giữ các phụ thuộc kỹ thuật ở ngoài:** use case phối hợp port, adapter ánh xạ ORM/HTTP, composition root ghép implementation.
7. **Khóa hành vi bằng test:** unit test bất biến và chuyển trạng thái, test use case với fake, integration test concurrency/persistence và kiểm tra Dependency Rule.
8. **Tái cấu trúc dần theo luồng:** xác minh các caller trước khi đổi API; thay từng đường gọi và xóa các setter cũ sau khi mọi caller đã chuyển sang hành vi mới.

Các bước này là hướng dẫn thực hành, không phải yêu cầu viết lại toàn bộ ứng dụng trong một lần. Nếu đặc tả nghiệp vụ còn chưa rõ, trước tiên cần hỏi người chịu trách nhiệm về những trường hợp biên thay vì tự đoán điều kiện trong entity.

## 12. Bài tập tự đánh giá: Ví điện tử

Hệ thống có Wallet với id, balanceVnd và status. Một phiên bản cũ cho phép gọi:

~~~java
wallet.setBalanceVnd(wallet.getBalanceVnd() - amount);
wallet.setStatus("FROZEN");
~~~

Chính sách giả định của bài tập:

- Ví mới ở trạng thái ACTIVE và số dư 0 VND.
- Chỉ ví ACTIVE mới được nạp hoặc rút tiền.
- Số tiền nạp/rút phải là số nguyên dương.
- Rút tiền không được làm số dư âm.
- Đóng băng và mở khóa ví là hai hành vi riêng; ví FROZEN không thể rút.
- Các thao tác với nhiều ví hoặc hệ thống thanh toán phải được phối hợp an toàn trước tranh chấp cập nhật.

Hãy thực hiện:

1. Nêu những bất biến mà getter/setter công khai có thể làm hỏng.
2. Thiết kế tối thiểu bốn phương thức có tên nghiệp vụ cho Wallet.
3. Xác định phương thức nào thuộc Wallet và phần nào cần use case/port.
4. Viết ba kiểm thử đơn vị cho trạng thái và số dư, trong đó có một kiểm thử thất bại nhưng state không đổi.
5. Giải thích vì sao hai request rút tiền đồng thời vẫn cần optimistic locking hoặc transaction dù Wallet có phương thức withdraw() đúng quy tắc.

### Hướng trả lời tham khảo

Một mô hình phù hợp giữ balanceVnd và status private, chỉ đọc qua snapshot/getter an toàn. Các hành vi có thể là **deposit(amount)**, **withdraw(amount)**, **freeze(reason)**, **unfreeze()**; mỗi hành vi kiểm tra trạng thái và tham số trước khi thay đổi. Nếu chính sách yêu cầu đóng vĩnh viễn, bổ sung **close()** với chuyển trạng thái phù hợp, thay vì cho phép setter bất kỳ.

Wallet.withdraw(amount) kiểm tra amount dương, status ACTIVE, số dư đủ; nếu không hợp lệ thì trả lỗi và giữ nguyên số dư. Use case xử lý xác thực quyền sở hữu, tải ví từ repository, gọi withdraw, lưu với kiểm soát version và phối hợp cổng thanh toán khi cần. Database adapter thực hiện giao dịch và kiểm tra concurrency. Các bài test có thể kiểm tra rút hợp lệ, rút quá số dư bị từ chối, rút khi FROZEN bị từ chối và balance không thay đổi.

## Ghi nhớ

**Entity tốt là nơi bảo vệ hành vi và bất biến nghiệp vụ của chính nó.** Getter chỉ đọc có thể hữu ích, nhưng setter công khai cho mọi field khiến các quy tắc bị phân tán và có thể bị bỏ qua. Hãy thiết kế phương thức theo ngôn ngữ miền, kiểm tra tiền/hậu điều kiện và giữ trạng thái hợp lệ ngay cả khi thao tác thất bại. Để tuân thủ Clean Architecture, entity độc lập HTTP, ORM, database và framework; use case điều phối, port diễn đạt nhu cầu, adapter triển khai cơ chế, còn composition root lắp ghép phụ thuộc theo **Dependency Rule**.
