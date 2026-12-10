# Vai trò của entity trong việc bảo vệ quy tắc nghiệp vụ cốt lõi

## 1. Vì sao entity quan trọng trong Clean Architecture?

Giả sử một hệ thống bán hàng có quy định:

> Mỗi đơn hàng được giảm tối đa 20% tổng tiền hàng. Không được xác nhận đơn rỗng. Đơn đã xác nhận không được sửa danh sách hàng hoặc mức giảm giá.

Ban đầu hệ thống chỉ có một REST API. Lập trình viên kiểm tra các điều kiện này trực tiếp trong controller rồi ghi vào database. Sau đó doanh nghiệp thêm ứng dụng bán hàng tại quầy và một job nhập đơn từ đối tác. Nếu hai đường vào mới không lặp lại chính xác mọi kiểm tra, hệ thống có thể lưu đơn hàng vi phạm chính sách: giảm giá 35%, xác nhận đơn rỗng hoặc sửa đơn đã chốt.

Đây là vấn đề mà **entity của Clean Architecture** cần giúp giải quyết: **bảo vệ các quy tắc nghiệp vụ cốt lõi ở nơi mọi luồng sử dụng nghiệp vụ phải tuân theo**, không phụ thuộc vào việc dữ liệu đến từ HTTP, CLI, batch job, ORM hay một hệ thống bên ngoài.

Trong module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`, Clean Architecture được dùng để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**. Entity là một thành phần trọng tâm của cách tách này: use case điều phối công việc, adapter giao tiếp với bên ngoài, còn entity giữ mô hình và các quyết định thuộc bản chất nghiệp vụ.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích entity bảo vệ **bất biến nghiệp vụ** (*business invariant*) và vì sao nó nằm trong vòng chính sách sâu nhất của Clean Architecture.
2. Phân biệt entity/domain model với database row, ORM entity, DTO và use case.
3. Thiết kế entity có hành vi, không cho mã gọi tự ý tạo hoặc sửa trạng thái sai.
4. Dùng entity từ nhiều use case nhưng không làm domain phụ thuộc framework, database hoặc controller.
5. Kiểm thử các trường hợp hợp lệ, trường hợp biên và chuyển trạng thái; biết giới hạn của kiểm thử entity trước vấn đề đồng thời/giao dịch.

## 2. Entity là gì trong Clean Architecture?

Ở cấp kiến trúc, **Entities** chứa những **quy tắc nghiệp vụ có phạm vi và ý nghĩa rộng nhất trong hệ thống**, thường còn gọi là *enterprise business rules*. Chúng cần tiếp tục có giá trị ngay cả khi thay một ứng dụng, giao diện, công nghệ lưu trữ hay framework.

Một entity có thể kết hợp **dữ liệu** và **hành vi thực thi chính sách**, chẳng hạn:

- `Order` biết trạng thái hiện tại, các dòng hàng và quy tắc nào cho phép xác nhận.
- `Account` bảo vệ điều kiện không chi vượt số dư khả dụng theo mô hình tài khoản đang áp dụng.
- `Reservation` bảo vệ các chuyển trạng thái của chính việc giữ chỗ.
- `Invoice` bảo vệ cách tính những khoản tiền và điều kiện phát hành thuộc nghiệp vụ hóa đơn.

Điểm cốt lõi không phải tên class hay vị trí thư mục `entities`. Một cấu trúc dữ liệu chỉ có các trường công khai và để controller tự tính mọi chính sách chưa bảo vệ được gì. **Entity có vai trò bảo vệ khi các thao tác tạo, thay đổi và sử dụng trạng thái được ràng buộc bởi quy tắc nghiệp vụ.**

### 2.1. Entity của Clean Architecture và Entity của DDD

Hai cách sử dụng từ “entity” có điểm giao nhau nhưng không nên đồng nhất máy móc:

| Góc nhìn | Ý nghĩa chính |
| --- | --- |
| **Clean Architecture – Entities** | Vòng chứa các chính sách nghiệp vụ ở cấp độ cốt lõi; có thể được hiện thực bằng đối tượng có phương thức, cấu trúc dữ liệu cùng hàm xử lý, hoặc domain model phù hợp. |
| **Domain-Driven Design – Entity** | Đối tượng nghiệp vụ có **danh tính ổn định** qua thời gian, ngay cả khi thuộc tính thay đổi. `Order` có mã đơn duy nhất là một ví dụ. |
| **DDD – Value Object** | Được nhận diện bởi **giá trị**, không cần danh tính riêng; ví dụ `Money`, `Address`, `DateRange`. Có thể chứa quy tắc hợp lệ của giá trị đó. |
| **DDD – Aggregate Root** | Đầu mối bảo vệ các bất biến cần nhất quán trong một aggregate; các đối tượng bên trong được thay đổi theo quy tắc do root kiểm soát. |

Trong bài này, `Order` vừa là DDD entity có định danh, vừa là nơi đặt nhiều quy tắc cốt lõi của Clean Architecture. Nhưng **không phải mọi chính sách đều bắt buộc nằm trong một entity class**. Với quy tắc liên quan đến nhiều đối tượng hoặc không thuộc trách nhiệm tự nhiên của đối tượng nào, một **domain service** hoặc **domain policy** độc lập có thể thích hợp hơn.

### 2.2. Entity không đồng nghĩa với ORM entity

Một lớp gắn `@Entity` của JPA là *persistence entity* theo ngữ nghĩa của ORM; nó mô tả cách framework ánh xạ dữ liệu. Điều đó **chưa chứng minh** lớp ấy đang bảo vệ các quy tắc nghiệp vụ.

```java
// Có annotation ORM nhưng nghiệp vụ vẫn có thể không được bảo vệ.
@Entity
public class OrderJpaEntity {
    @Id
    private String id;
    private long discountVnd;
    private String status;

    public void setDiscountVnd(long amount) {
        this.discountVnd = amount; // Cho phép bất kỳ giá trị nào.
    }
}
```

Vì các lệnh như `setDiscountVnd(999_999_999)` không kiểm tra hạn mức hay trạng thái, class này chưa bảo vệ chính sách giảm giá. Tùy dự án, một domain model có thể dùng chung với persistence model nếu ranh giới và phụ thuộc vẫn được kiểm soát, nhưng **một thiết kế Clean Architecture thường tách các kiểu ORM/driver ở adapter** để entity có thể biên dịch và kiểm thử mà không cần framework.

## 3. Bất biến nghiệp vụ: điều entity phải giữ đúng

**Bất biến nghiệp vụ** là điều kiện phải luôn đúng đối với trạng thái hợp lệ của mô hình trong những điểm quan sát và chuyển trạng thái đã được thiết kế. Với đơn hàng ví dụ:

| Bất biến | Ví dụ hợp lệ | Ví dụ phải từ chối |
| --- | --- | --- |
| Mã đơn không trống | `"ORD-101"` | `""`, `null` |
| Số lượng mỗi dòng lớn hơn 0 | 2 sản phẩm | 0 hoặc -1 |
| Đơn giá không âm | 0 VNĐ cho hàng khuyến mại | -10.000 VNĐ |
| Mức giảm giá không âm và tối đa 20% tổng tiền hàng | Tổng hàng 200.000 VNĐ, giảm 40.000 VNĐ | Tổng hàng 200.000 VNĐ, giảm 40.001 VNĐ |
| Chỉ được xác nhận khi đơn có ít nhất một dòng hàng | Đơn có hàng chuyển sang `CONFIRMED` | Xác nhận đơn trống |
| Không được sửa dòng hàng/mức giảm khi đã xác nhận | Thao tác xem đơn đã xác nhận | Thêm hàng vào đơn `CONFIRMED` |

Hãy phân biệt bất biến với **quy tắc của một hành động ứng dụng**:

- “Đơn đã xác nhận không được thay đổi dòng hàng” là ràng buộc của mô hình đơn hàng, nên được bảo vệ tại domain.
- “Trên trang web, người dùng phải đi qua bước xác nhận địa chỉ trước khi gửi lệnh xác nhận đơn” là điều phối của use case/UI; domain chỉ cần nhận những điều kiện nghiệp vụ thực sự liên quan đến tính hợp lệ của đơn.
- “Một API trả HTTP 409 khi yêu cầu sửa đơn đã chốt” là **cách biểu diễn lỗi ở HTTP adapter**, không phải bản thân chính sách.
- “Đọc dữ liệu bằng `SELECT ... FROM orders`” là cơ chế ở persistence adapter, không phải hành vi domain.

### 3.1. Bất biến cần đúng ở mọi đường cập nhật

Nếu controller web kiểm tra mức giảm giá nhưng job nhập đơn không kiểm tra, đó **không phải bất biến được bảo vệ toàn diện**. Entity nên cung cấp thao tác có nghĩa như `applyDiscount`, `addLine`, `confirm` và từ chối chuyển trạng thái không hợp lệ.

Ngược lại, không nên buộc mọi loại dữ liệu vào một entity “toàn năng”. Các bounded context như bán hàng, kho vận và kế toán có thể có mô hình đơn hàng và chính sách khác nhau. Phạm vi của bất biến phải được diễn đạt rõ trong **ngữ cảnh nghiệp vụ mà nó chi phối**.

## 4. Entity ở đâu trong hướng phụ thuộc?

Theo **Dependency Rule**, mã nguồn ở vòng ngoài có thể phụ thuộc vào chính sách ở vòng trong, nhưng entity **không phụ thuộc ngược** vào use case, database, HTTP controller, ORM hoặc DI container.

```mermaid
flowchart TB
    subgraph Outer["Frameworks & Drivers / Interface Adapters"]
        Web["HTTP Controller"]
        SQL["OrderRepository SQL Adapter"]
        Bootstrap["Composition Root"]
    end
    subgraph App["Application / Use Cases"]
        Confirm["ConfirmOrder"]
        Port["OrderRepository (output port)"]
    end
    subgraph Domain["Entities / Domain"]
        Order["Order (invariants, transitions)"]
        Line["OrderLine (value object)"]
    end
    Web --> Confirm
    Confirm --> Port
    Confirm --> Order
    Order --> Line
    SQL -.->|"implements"| Port
    SQL -->|"khôi phục"| Order
    Bootstrap -->|"lắp ghép"| Confirm
    Bootstrap -->|"lắp ghép"| SQL
```

Về **phụ thuộc mã nguồn**:

```text
domain.Order                   -> Java core/domain types
application.ConfirmOrder      -> domain.Order + application.OrderRepository
adapter.jdbc.SqlOrderStore    -> application.OrderRepository + domain.Order + JDBC
adapter.web.ConfirmController -> application.ConfirmOrder + HTTP framework
bootstrap                     -> các adapter + use case + cấu hình framework
```

Về **luồng chạy**, use case có thể yêu cầu repository lấy một đơn, gọi `order.confirm()` rồi yêu cầu repository lưu. Lời gọi đến SQL adapter đi “ra ngoài” khi thực thi, nhưng **kiểu dependency mà use case import vẫn là port** do phía application sở hữu; entity hoàn toàn không biết database.

Đây là mối quan hệ giữa **Entity**, **Use Case**, **Boundary**, **Adapter** và **Composition Root**: mỗi bên có trách nhiệm riêng. Có thể thay HTTP bằng CLI hoặc SQL bằng nguồn lưu trữ khác mà không cần thay quy tắc xác nhận đơn, nếu hợp đồng và ngữ nghĩa vẫn được giữ.

## 5. Phản ví dụ: entity chỉ là cấu trúc dữ liệu mở

Một mô hình chứa các trường công khai hoặc setter tự do thường tạo điều kiện để logic bị phân tán:

```java
// Chống ví dụ: bất kỳ caller nào cũng tạo/sửa trạng thái tùy ý.
public class Order {
    public String id;
    public long subtotalVnd;
    public long discountVnd;
    public String status;
}

// Web controller:
if (order.discountVnd <= order.subtotalVnd / 5) {
    order.status = "CONFIRMED";
}

// Batch job khác:
order.status = "CONFIRMED"; // Bỏ qua điều kiện.
```

Nếu thay mức giảm tối đa, nhóm phải tìm tất cả nơi đang tự tính. Nếu một luồng quên kiểm tra đơn trống, dữ liệu có thể sai. Một lớp có tên `Order` nhưng chỉ có property không tự động là entity giàu hành vi (*rich domain model*).

Tách dữ liệu và hàm thuần vẫn có thể là thiết kế domain hợp lệ theo Clean Architecture; khi đó **mọi đường cập nhật** phải đi qua những hàm chính sách chung, thay vì thao tác tùy tiện. Với ví dụ có vòng đời và định danh rõ ràng, một entity encapsulate trạng thái sẽ dễ minh họa cách bảo vệ bất biến hơn.

## 6. Ví dụ Java 17: thiết kế entity bảo vệ trạng thái đơn hàng

Giả định:

1. Đơn tạo ở trạng thái `DRAFT` và có mã định danh ổn định.
2. Dòng hàng có mã sản phẩm, số lượng dương và đơn giá VNĐ không âm.
3. Tổng giảm giá không quá 20% tổng tiền hàng, làm tròn xuống tới đơn vị VNĐ.
4. Chỉ xác nhận đơn có ít nhất một dòng hàng.
5. Sau `CONFIRMED` không được thêm hàng hay đổi giảm giá.

Các đoạn code được trình bày như **những tệp riêng**, với domain không dùng Spring hoặc JDBC. Đây là ví dụ dạy thiết kế: quy tắc sản phẩm có thể khác trong một hệ thống thực tế.

### 6.1. Value object cho dòng hàng

```java
// example/domain/OrderLine.java
package example.domain;

public record OrderLine(String sku, int quantity, long unitPriceVnd) {
    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU không hợp lệ");
        }
        if (quantity <= 0 || unitPriceVnd < 0) {
            throw new IllegalArgumentException("Số lượng/đơn giá không hợp lệ");
        }
        // Phát hiện tràn số sớm, trước khi OrderLine hợp lệ được tạo.
        Math.multiplyExact(unitPriceVnd, quantity);
    }

    public long lineTotalVnd() {
        return Math.multiplyExact(unitPriceVnd, quantity);
    }
}
```

`OrderLine` ở đây là **value object** bất biến: không có định danh riêng, không có setter và tự từ chối số lượng/đơn giá không hợp lệ. Entity `Order` sẽ sử dụng các `OrderLine` đã hợp lệ.

### 6.2. Entity kiểm soát các thao tác thay đổi

```java
// example/domain/Order.java
package example.domain;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class Order {
    public enum Status { DRAFT, CONFIRMED }

    private final String id;
    private final List<OrderLine> lines = new ArrayList<>();
    private long discountVnd = 0;
    private Status status = Status.DRAFT;

    private Order(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Mã đơn hàng không hợp lệ");
        }
        this.id = id;
    }

    public static Order draft(String id) {
        return new Order(id);
    }

    public String id() {
        return id;
    }

    public Status status() {
        return status;
    }

    public List<OrderLine> lines() {
        // Không tiết lộ List có thể sửa bên trong entity.
        return List.copyOf(lines);
    }

    public long discountVnd() {
        return discountVnd;
    }

    public long subtotalVnd() {
        long total = 0;
        for (OrderLine line : lines) {
            total = Math.addExact(total, line.lineTotalVnd());
        }
        return total;
    }

    public long amountDueVnd() {
        return Math.subtractExact(subtotalVnd(), discountVnd);
    }

    public void addLine(String sku, int quantity, long unitPriceVnd) {
        requireDraft();
        OrderLine candidate = new OrderLine(sku, quantity, unitPriceVnd);
        // Kiểm tra tổng mới trước khi thay đổi trạng thái.
        Math.addExact(subtotalVnd(), candidate.lineTotalVnd());
        lines.add(candidate);
    }

    public void applyDiscount(long amountVnd) {
        requireDraft();
        if (amountVnd < 0 || amountVnd > maxDiscountVnd()) {
            throw new IllegalArgumentException("Giảm giá vượt chính sách");
        }
        this.discountVnd = amountVnd;
    }

    public void confirm() {
        requireDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException("Không thể xác nhận đơn rỗng");
        }
        if (discountVnd > maxDiscountVnd()) {
            throw new IllegalStateException("Giảm giá không hợp lệ");
        }
        status = Status.CONFIRMED;
    }

    private long maxDiscountVnd() {
        return subtotalVnd() / 5; // Tối đa 20%, làm tròn xuống.
    }

    private void requireDraft() {
        if (status != Status.DRAFT) {
            throw new IllegalStateException("Đơn đã xác nhận, không thể sửa");
        }
    }

    // Dành cho persistence adapter: khôi phục state nhưng vẫn qua validation.
    public static Order restore(String id,
                                List<OrderLine> savedLines,
                                long savedDiscountVnd,
                                Status savedStatus) {
        Objects.requireNonNull(savedLines, "savedLines");
        Objects.requireNonNull(savedStatus, "savedStatus");

        Order order = draft(id);
        for (OrderLine line : savedLines) {
            Objects.requireNonNull(line, "line");
            order.addLine(line.sku(), line.quantity(), line.unitPriceVnd());
        }
        order.applyDiscount(savedDiscountVnd);
        if (savedStatus == Status.CONFIRMED) {
            order.confirm();
        }
        return order;
    }
}
```

Những quyết định trong thiết kế này đều nhằm bảo vệ bất biến:

- **Constructor private và factory `draft`:** caller không thể truyền tùy tiện trạng thái `CONFIRMED`, số tiền âm hay danh sách có thể sửa ngoài ý muốn.
- **Không có `setStatus`, `setLines`, `setDiscountVnd` công khai:** caller phải biểu đạt ý định nghiệp vụ qua `addLine`, `applyDiscount` và `confirm`.
- **Guard `requireDraft()`:** thao tác cập nhật sau khi xác nhận bị từ chối ngay tại entity, dù caller là HTTP controller hay batch job.
- **Kiểm tra trước khi thay đổi:** `addLine` tính thử tổng để phát hiện tràn `long` trước khi thêm phần tử; `applyDiscount` kiểm tra giới hạn trước khi gán; `confirm` kiểm tra xong mới chuyển trạng thái.
- **`List.copyOf` bảo vệ tính đóng gói:** code ngoài không thể gọi `order.lines().clear()` để xóa dữ liệu bên trong; bản thân `OrderLine` cũng bất biến.
- **`restore` đi qua các quy tắc domain:** dữ liệu từ persistence không được tự động trở thành “đúng” chỉ vì đến từ database.

Ví dụ không định nghĩa quy tắc gộp hai dòng cùng SKU; nếu doanh nghiệp yêu cầu một SKU chỉ xuất hiện một lần, entity phải kiểm tra thêm và test bất biến đó. Tương tự, chính sách “mức giảm tối đa 20%” đang cố định để minh họa; khi mức tối đa khác theo hợp đồng khách hàng hoặc thời kỳ, nên mô hình hóa chính sách đó thay vì rải hằng số vào nhiều class.

### 6.3. Các chuyển trạng thái nhìn từ domain

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Order.draft(id)
    DRAFT --> DRAFT: addLine / applyDiscount hợp lệ
    DRAFT --> CONFIRMED: confirm() [có hàng, giảm giá hợp lệ]
    CONFIRMED --> [*]: kết thúc vòng đời ví dụ
    note right of DRAFT
      Được sửa có kiểm tra
      Không xác nhận đơn rỗng
    end note
    note right of CONFIRMED
      Không sửa dòng hàng
      hoặc mức giảm giá
    end note
```

Sơ đồ chỉ mô tả **hai trạng thái theo giả định của bài**. Hệ thống thật có thể cần `CANCELLED`, `PAID`, `FULFILLED` hoặc `RETURNED`; mỗi chuyển trạng thái phải có điều kiện và tác động rõ ràng. Không nên thêm các trạng thái chỉ để “đủ quy trình” khi nghiệp vụ chưa cần.

### 6.4. Vì sao dùng số nguyên VNĐ và kiểm tra tràn?

Tiền thường không nên tính bằng `double` nếu nghiệp vụ cần kết quả chính xác theo từng đơn vị nhỏ. Ví dụ dùng `long` nguyên VNĐ để dễ theo dõi giới hạn giảm giá. `Math.addExact`/`multiplyExact` phát hiện tràn số thay vì trả kết quả sai âm thầm.

Đây **không phải mô hình tiền tệ tổng quát**. Với đa tiền tệ, phần thập phân, thuế hay quy tắc làm tròn phức tạp, nên có value object `Money` và chính sách tính toán tương ứng. Entity không nên tự đoán tỷ giá hoặc đơn vị tiền chỉ từ số mà một API gửi đến.

## 7. Domain quyết định “có được phép”, use case điều phối “làm thế nào”

Entity không nên tự mở kết nối database, gọi email hoặc HTTP. Một use case xác nhận đơn cần làm ba việc:

1. Lấy đơn từ repository qua một **port** do application sở hữu.
2. Gọi `order.confirm()` để domain thực thi bất biến.
3. Yêu cầu lưu kết quả, quản lý kết quả hoặc lỗi của tình huống sử dụng.

### 7.1. Application port không mang ORM type

```java
// example/application/OrderRepository.java
package example.application;

import example.domain.Order;
import java.util.Objects;
import java.util.Optional;

public interface OrderRepository {
    Optional<LoadedOrder> load(String id);

    // expectedVersion phục vụ optimistic concurrency ở adapter.
    void save(Order order, long expectedVersion);

    record LoadedOrder(Order order, long version) {
        public LoadedOrder {
            Objects.requireNonNull(order, "order");
            if (version < 0) {
                throw new IllegalArgumentException("Version không hợp lệ");
            }
        }
    }
}
```

`LoadedOrder` là **kiểu hợp đồng của application**, không phải `JpaEntity` hay `ResultSet`. `version` chỉ là token phiên bản cho cơ chế kiểm soát cập nhật đồng thời; nó không khiến domain phải import annotation ORM. Đặt nó tại port khi use case cần một điều kiện nhất quán là một lựa chọn thiết kế, không phải khuôn mẫu bắt buộc cho mọi repository.

### 7.2. Use case gọi hành vi domain

```java
// example/application/ConfirmOrder.java
package example.application;

import example.application.OrderRepository.LoadedOrder;
import example.domain.Order;
import java.util.Objects;

public final class ConfirmOrder {
    private final OrderRepository orders;

    public ConfirmOrder(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    public void execute(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã đơn hàng");
        }
        LoadedOrder loaded = orders.load(id)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Không tìm thấy đơn hàng"));
        Order order = loaded.order();

        order.confirm(); // Chính sách nằm tại entity.
        orders.save(order, loaded.version()); // Tác động ngoài qua port.
    }
}
```

Use case biết **mục đích xác nhận đơn và thứ tự các bước**, còn entity biết **đơn có được xác nhận trong trạng thái hiện tại hay không**. Một use case khác như `ConfirmImportedOrder` có thể có thêm bước xử lý dữ liệu đầu vào nhưng vẫn phải gọi hành vi xác nhận của cùng domain.

Trong hệ thống thật, use case thường còn phải kiểm tra **quyền của người thao tác**, chuẩn bị giao dịch và có thể phát sự kiện nghiệp vụ sau khi lưu thành công. Những thao tác bên ngoài domain này nên đi qua các boundary/port thích hợp. Ví dụ trên tách chúng ra để làm rõ trách nhiệm của entity.

### 7.3. Adapter và composition root đứng ngoài chính sách

```text
HTTP Controller:
  nhận POST /orders/{id}/confirm
  xác thực/ánh xạ input
  gọi ConfirmOrder.execute(id)
  ánh xạ kết quả hoặc lỗi sang HTTP

SQL OrderRepository Adapter:
  tìm bản ghi và các dòng hàng
  ánh xạ dữ liệu sang Order/OrderLine qua factory kiểm tra bất biến
  UPDATE ... WHERE id = ? AND version = ?
  báo xung đột nếu version không còn khớp

Composition Root:
  tạo SQL adapter và các cấu hình cần thiết
  new ConfirmOrder(repository)
  truyền use case vào controller hoặc entry point khác
```

Khi thay SQL bằng một nguồn lưu trữ khác, adapter có thể thay đổi trong khi `Order.confirm()` và `ConfirmOrder.execute()` vẫn giữ nguyên nếu hợp đồng còn phù hợp. Không cần IoC container để có Dependency Injection đúng: `new ConfirmOrder(repository)` là ví dụ DI thủ công.

## 8. Khôi phục entity từ database cũng phải bảo vệ quy tắc

Một lỗi phổ biến là validation chỉ chạy khi tạo đơn bằng web, còn persistence adapter dùng ORM hoặc reflection gán thẳng vào các field khi đọc dữ liệu. Nếu dữ liệu cũ hoặc dữ liệu bị ghi trực tiếp chứa giảm giá 50%, một đối tượng domain không hợp lệ có thể được đưa vào hệ thống.

Để giảm rủi ro, adapter có thể ánh xạ bản ghi sang kiểu nghiệp vụ rồi dùng factory `Order.restore` đã định nghĩa. Ví dụ:

```java
// example/adapter/jdbc/OrderMapper.java
package example.adapter.jdbc;

import example.domain.Order;
import example.domain.OrderLine;
import java.util.List;

// Các record trong adapter là dạng lưu trữ, không phải domain model.
record OrderRow(String id, long discountVnd, String status) {}
record OrderLineRow(String sku, int quantity, long unitPriceVnd) {}

final class OrderMapper {
    Order toDomain(OrderRow row, List<OrderLineRow> rows) {
        List<OrderLine> lines = rows.stream()
                .map(line -> new OrderLine(
                        line.sku(), line.quantity(), line.unitPriceVnd()))
                .toList();

        Order.Status status = Order.Status.valueOf(row.status());
        return Order.restore(
                row.id(), lines, row.discountVnd(), status);
    }
}
```

Tại biên persistence, mapping phải xác nhận các giá trị như `status`, dữ liệu thiếu, số lượng và đơn giá trước khi lưu vào domain. Nếu có trạng thái chưa hỗ trợ, không nên âm thầm ép thành `DRAFT`. Cách phản ứng có thể là báo dữ liệu hỏng, thực hiện migration có kiểm soát hoặc đọc theo phiên bản chính sách phù hợp.

**Giới hạn quan trọng:** Factory `restore` hiện tại dùng **quy tắc nghiệp vụ hiện hành**. Nếu sau này doanh nghiệp giảm mức chiết khấu tối đa từ 20% xuống 10%, các đơn đã chốt hợp lệ theo quy tắc cũ có thể không còn khôi phục được. Hệ thống thật cần xác định **hiệu lực theo thời gian, phiên bản chính sách hoặc cách lưu snapshot** để không viết lại lịch sử nghiệp vụ một cách sai lệch. Không mặc định mọi dữ liệu lịch sử phải tuân thủ quy tắc tại thời điểm đọc.

Việc đọc qua `Order.restore` không thay thế kiểm tra ở đường ghi: nếu còn các batch job hoặc admin scripts có thể cập nhật database trực tiếp, đội ngũ cần kiểm soát các đường này và cân nhắc thêm ràng buộc ở database cho các bất biến mà database có thể bảo vệ.

## 9. Kiểm thử entity: chứng minh chính sách được bảo vệ

Unit test của entity chạy với code domain thuần. Không cần Spring context, HTTP server, SQL schema hoặc database thật.

### 9.1. Kiểm thử mức giảm giá và trạng thái

```java
// example/domain/OrderTest.java — JUnit 5
package example.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderTest {
    @Test
    void acceptsDiscountAtExactLimit() {
        Order order = Order.draft("O-100");
        order.addLine("SKU-1", 2, 100_000L);
        order.applyDiscount(40_000L);
        order.confirm();

        assertEquals(Order.Status.CONFIRMED, order.status());
        assertEquals(160_000L, order.amountDueVnd());
    }

    @Test
    void rejectsDiscountAboveLimit() {
        Order order = Order.draft("O-101");
        order.addLine("SKU-1", 2, 100_000L);

        assertThrows(IllegalArgumentException.class,
                () -> order.applyDiscount(40_001L));
        assertEquals(0L, order.discountVnd());
    }

    @Test
    void rejectsEmptyOrderConfirmation() {
        Order order = Order.draft("O-102");

        assertThrows(IllegalStateException.class, order::confirm);
        assertEquals(Order.Status.DRAFT, order.status());
    }

    @Test
    void refusesChangesAfterConfirmation() {
        Order order = Order.draft("O-103");
        order.addLine("SKU-1", 1, 120_000L);
        order.confirm();

        assertThrows(IllegalStateException.class,
                () -> order.addLine("SKU-2", 1, 20_000L));
        assertThrows(IllegalStateException.class,
                () -> order.applyDiscount(10_000L));
        assertEquals(1, order.lines().size());
    }

    @Test
    void doesNotExposeModifiableInternalLines() {
        Order order = Order.draft("O-104");
        order.addLine("SKU-1", 1, 10_000L);

        assertThrows(UnsupportedOperationException.class,
                () -> order.lines().clear());
        assertEquals(1, order.lines().size());
    }
}
```

Các test này xác nhận cả **kết quả** lẫn **tính nguyên vẹn của trạng thái khi bị từ chối**. Một trường hợp bị lỗi không nên để entity ở trạng thái thay đổi nửa chừng.

Nên bổ sung test cho giảm giá âm, số lượng 0, đơn giá âm, mã trống, trường hợp tràn số và khôi phục dữ liệu không hợp lệ. Với value object `OrderLine`, test trực tiếp điều kiện constructor và phép nhân tổng dòng hàng.

### 9.2. Kiểm thử use case bằng fake repository

```java
// example/application/ConfirmOrderTest.java — JUnit 5
package example.application;

import example.domain.Order;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ConfirmOrderTest {
    @Test
    void confirmsAndSavesValidOrder() {
        Order draft = Order.draft("O-200");
        draft.addLine("SKU-1", 1, 100_000L);

        class FakeRepository implements OrderRepository {
            boolean saved;
            long savedExpectedVersion = -1L;

            public Optional<LoadedOrder> load(String id) {
                return Optional.of(new LoadedOrder(draft, 7L));
            }

            public void save(Order order, long expectedVersion) {
                saved = true;
                savedExpectedVersion = expectedVersion;
            }
        }

        FakeRepository fake = new FakeRepository();
        new ConfirmOrder(fake).execute("O-200");

        assertTrue(fake.saved);
        assertEquals(7L, fake.savedExpectedVersion);
        assertEquals(Order.Status.CONFIRMED, draft.status());
    }

    @Test
    void doesNotSaveOrderWhenDomainRejectsConfirmation() {
        Order emptyDraft = Order.draft("O-201");

        class FakeRepository implements OrderRepository {
            boolean saved;

            public Optional<LoadedOrder> load(String id) {
                return Optional.of(new LoadedOrder(emptyDraft, 1L));
            }

            public void save(Order order, long version) {
                saved = true;
            }
        }

        FakeRepository fake = new FakeRepository();
        assertThrows(IllegalStateException.class,
                () -> new ConfirmOrder(fake).execute("O-201"));
        assertFalse(fake.saved);
    }
}
```

Test ở tầng application xác nhận **luồng điều phối**: domain chấp nhận thì yêu cầu lưu, domain từ chối thì không yêu cầu lưu. Nó không cần giả lập SQL hay HTTP. Integration test của repository và composition root vẫn phải kiểm tra việc đọc dữ liệu, lưu trạng thái, xử lý xung đột phiên bản và cấu hình dependency thực tế.

## 10. Entity không tự giải quyết đồng thời và giao dịch

Giả sử hai request cùng đọc một đơn ở trạng thái `DRAFT` tại thời điểm T1:

```text
T1: Request A đọc Order(version=7, DRAFT)
T1: Request B đọc Order(version=7, DRAFT)
T2: A thêm hàng, lưu version=8
T3: B xác nhận bản version=7 rồi ghi đè bản mới
```

Entity của B có thể hoàn toàn hợp lệ *trong bộ nhớ của B*, nhưng việc ghi đè bản mới gây **lost update**. Vì vậy:

- **Entity** bảo vệ bất biến trong phạm vi trạng thái mà nó đang kiểm soát.
- **Use case** thiết lập ranh giới nghiệp vụ cho thao tác, phối hợp lỗi và kết quả.
- **Persistence adapter/database** bảo đảm yêu cầu nhất quán khi đọc/ghi bằng transaction, optimistic locking, unique/check constraint hoặc cơ chế phù hợp.

Với port `save(order, expectedVersion)`, một adapter SQL có thể thực hiện cập nhật có điều kiện:

```sql
UPDATE orders
SET status = :status,
    discount_vnd = :discount,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
```

Nếu số dòng cập nhật bằng 0, adapter cần báo xung đột để use case quyết định retry hay trả lỗi. Khi lưu đơn hàng và các dòng hàng trong nhiều bảng, các thao tác phải được đặt trong giao dịch nhất quán, không chỉ cập nhật một dòng như mẫu SQL rút gọn trên.

Một bất biến như “không có hai đặt chỗ trùng phòng trong cùng khoảng thời gian” phụ thuộc **nhiều đối tượng và các thao tác đồng thời**. Chỉ tạo method `Reservation.confirm()` trên một object không thể ngăn hai transaction độc lập cùng chốt phòng. Cần thiết kế aggregate/bounded context, chính sách domain, khóa hoặc ràng buộc dữ liệu phù hợp và xử lý xung đột.

Tương tự, việc gửi email, gọi cổng thanh toán hoặc phát sự kiện có thể thất bại sau khi đơn đã lưu. Domain entity không thể tự biến các tác động phân tán thành một transaction; use case và cơ chế như outbox, idempotency hoặc saga sẽ được xem xét khi bài toán thực sự cần.

## 11. Khi nào dùng entity, value object hay domain service?

Không phải cứ gặp “business rule” là tạo thêm method trên một entity.

| Tình huống | Cách tổ chức thường hợp lý | Vì sao |
| --- | --- | --- |
| Bảo vệ vòng đời một đơn có định danh | `Order` entity/aggregate root | Quy tắc gắn với trạng thái và danh tính đơn |
| Kiểm tra số tiền âm hoặc đơn vị tiền | `Money` value object | Ràng buộc gắn với một giá trị, không cần danh tính |
| Kiểm tra ngày bắt đầu trước ngày kết thúc | `DateRange` value object | Bất biến của khoảng thời gian |
| Áp dụng chính sách giảm giá trên nhiều loại hàng | `DiscountPolicy` domain service hoặc policy object | Quy tắc có thể liên quan nhiều đối tượng và cần được cấu hình |
| Lấy đơn, xác nhận quyền người dùng, gọi `order.confirm()`, lưu | `ConfirmOrder` use case | Đây là trình tự thực hiện một mục đích ứng dụng |
| Gọi PostgreSQL/JPA/HTTP để lấy dữ liệu | Persistence/network adapter | Đây là cơ chế bên ngoài domain |

### 11.1. Chính sách cần dữ liệu bên ngoài thì làm sao?

Ví dụ “khách chỉ được dùng ưu đãi nếu tổng chi tiêu 12 tháng qua đạt ngưỡng” cần dữ liệu lịch sử. Domain không nên tự truy vấn SQL hoặc gọi API phân tích. Một thiết kế phù hợp:

1. Use case thu thập thông tin qua port như `CustomerSpendReader`.
2. Adapter chuyển dữ liệu từ storage/API sang snapshot nghiệp vụ, ví dụ `CustomerSpend12Months`.
3. Use case đưa snapshot và đơn hàng vào `DiscountPolicy`.
4. Domain policy ra quyết định theo quy tắc cốt lõi.

Điều đó bảo vệ chính sách mà không biến domain thành nơi quản lý I/O. Nếu dữ liệu có độ trễ hoặc không nhất quán, use case và hợp đồng dữ liệu phải xác định độ mới phù hợp; không thể coi một snapshot bất kỳ là sự thật tức thời.

### 11.2. Entity nhiều hành vi có phải luôn tốt?

Không. Một `Order` có hàng trăm method xử lý cả thanh toán, tồn kho, gửi email, tính thuế cho nhiều quốc gia, xuất hóa đơn và điều phối vận chuyển có thể trở thành **God Object**. Hãy đặt hành vi vào nơi có trách nhiệm nghiệp vụ rõ ràng: entity bảo vệ trạng thái của nó, value object bảo vệ giá trị, domain service thực thi chính sách liên quan, use case điều phối các thành phần và tác động ngoài.

Mục tiêu là **tính nhất quán, dễ hiểu và thay đổi có giới hạn**, không phải tối đa hóa số dòng code trong entity.

## 12. Những sai lầm phổ biến và cách nhận diện

### 12.1. “Mỗi bảng có một entity, vậy domain đã xong”

ORM entity ánh xạ một bảng không tự chứa quy tắc. Trong thiết kế domain, một aggregate có thể chứa nhiều loại dữ liệu, không nhất thiết trùng một bảng. Ngược lại, một read model phục vụ báo cáo có thể chỉ là DTO, không cần entity có vòng đời.

**Câu hỏi review:** Điều kiện nào ngăn caller đưa entity vào trạng thái sai? Nó nằm trong domain hay chỉ trong controller?

### 12.2. “Chỉ cần validate đầu vào ở HTTP”

Controller chỉ bảo vệ một đường vào. CLI, job, message consumer hoặc adapter mới có thể bypass. Validation tại adapter giúp thông báo tốt, nhưng **bất biến cốt lõi vẫn cần được bảo vệ tại domain** khi tạo/sửa mô hình.

### 12.3. “Entity phải tự gọi repository để lấy đủ dữ liệu”

Nếu `Order.confirm()` import `JpaRepository` hoặc HTTP client, domain đã phụ thuộc vào chi tiết ngoài. Dùng use case lấy dữ liệu trước, truyền dữ liệu nghiệp vụ hoặc domain policy thích hợp, và để domain quyết định dựa trên dữ liệu đã được cung cấp.

### 12.4. “Có nhiều setter không sao vì dev sẽ nhớ gọi đúng thứ tự”

Một API có thể gọi `setStatus(CONFIRMED)` trước `setLines` hoặc gọi `setDiscount` sau khi xác nhận. Nếu tính đúng đắn phụ thuộc vào trí nhớ của tất cả caller, thiết kế dễ hỏng. Hãy cung cấp **phương thức diễn đạt ý định nghiệp vụ** và ngăn thao tác bất hợp lệ từ bên ngoài.

### 12.5. “Bất biến đã được test nên database chắc chắn nhất quán”

Unit test chứng minh hành vi của **một entity instance**. Nó không chứng minh việc cập nhật đồng thời, mất kết nối, rollback hay transaction đã đúng. Cần integration test, kiểm soát locking/constraints và thử trường hợp xung đột nếu nghiệp vụ đòi hỏi.

### 12.6. “Rule thay đổi thì entity phải luôn dùng rule mới cho dữ liệu cũ”

Nhiều chính sách có **ngày hiệu lực** hoặc **phiên bản hợp đồng**. Dữ liệu lịch sử hợp lệ tại thời điểm tạo không nhất thiết tuân thủ ngưỡng mới. Mô hình cần thể hiện rõ yêu cầu hiệu lực theo thời gian thay vì tự áp quy tắc hiện tại lên mọi bản ghi lịch sử.

## 13. Cách refactor từ anemic model sang entity bảo vệ chính sách

Với một ứng dụng có `Order` chỉ gồm getter/setter và logic rải rác:

1. **Liệt kê bất biến bằng ngôn ngữ nghiệp vụ.** Ví dụ “không xác nhận đơn rỗng”, “giảm giá tối đa 20%”, “không sửa đơn đã chốt”.
2. **Kiểm kê đường vào và đường cập nhật.** REST API, job, import, admin tool, message handler, SQL script; tìm nơi có khả năng bỏ qua kiểm tra.
3. **Viết test cho hành vi hiện tại và trường hợp biên.** Xác định các hành vi phải giữ khi thay cấu trúc và các trạng thái sai cần từ chối.
4. **Đóng gói dữ liệu.** Thay setter tùy ý bằng method như `addLine`, `applyDiscount`, `confirm`; dùng value object cho dữ liệu có bất biến riêng.
5. **Đưa quyết định về domain.** Use case gọi hành vi chung, không sao chép phép tính; controller chỉ ánh xạ transport.
6. **Thiết kế cách khôi phục an toàn.** Persistence adapter chuyển dữ liệu thành entity hợp lệ, xử lý dữ liệu cũ và phiên bản chính sách.
7. **Bảo vệ ghi đồng thời.** Phân tích transaction, version check hoặc constraint cần thiết cho những bất biến liên quan nhiều request.
8. **Kiểm tra hướng import và phạm vi thay đổi.** Domain không import web/ORM; thay adapter không làm entity phải sửa nếu quy tắc vẫn giữ nguyên.

Đừng refactor đồng thời toàn bộ hệ thống nếu không cần. Có thể chọn một hành vi có rủi ro cao, chẳng hạn xác nhận đơn hoặc hoàn tiền, bảo vệ bất biến của nó trước rồi mở rộng dần.

## 14. Bài tập tự đánh giá

### Bài tập A: Xác định quy tắc nào thuộc entity

Trong hệ thống hoàn tiền, có các yêu cầu:

1. Tổng số tiền hoàn của một giao dịch không được vượt số tiền đủ điều kiện hoàn.
2. Khi khách nhấn “Yêu cầu hoàn tiền”, UI hiển thị hộp thoại xác nhận.
3. Hệ thống lưu yêu cầu vào PostgreSQL.
4. Một yêu cầu hoàn tiền đã duyệt không thể quay về trạng thái “chờ xét” nếu quy trình không định nghĩa chuyển trạng thái đó.
5. Khi lỗi xảy ra, REST API trả `409 Conflict`.

**Gợi ý:** (1) và (4) là ứng viên cho bất biến/domain policy; (2) là UI/application flow; (3) là adapter; (5) là HTTP mapping. Với (1), nếu tiền hoàn tích lũy trải trên nhiều transaction, cần kiểm soát đồng thời và dữ liệu cập nhật chính xác.

### Bài tập B: Phát hiện lỗ hổng trong entity

Một lớp `Account` có:

```java
public void withdraw(long amount) {
    balance -= amount;
}
```

**Yêu cầu:** Nêu tối thiểu ba câu hỏi cần trả lời trước khi xác nhận method này bảo vệ nghiệp vụ. Sau đó đề xuất đầu vào và điều kiện từ chối hợp lý.

*Gợi ý:* Số tiền có được âm/0 không? Tài khoản có cho phép thấu chi không? Số dư có phải giá trị khả dụng hay còn khoản phong tỏa? Có tràn số không? Nhiều lệnh rút cùng lúc được ghi nhất quán thế nào? Không suy diễn “mọi tài khoản phải có số dư không âm” nếu sản phẩm cho phép hạn mức thấu chi.

### Bài tập C: Tìm chỗ cần sửa khi yêu cầu thay đổi

Doanh nghiệp đổi ngưỡng giảm giá từ 20% lên 15% cho **đơn mới kể từ tháng sau**, nhưng đơn đã xác nhận trước ngày hiệu lực vẫn giữ chính sách cũ. Hãy mô tả:

- Chính sách cần có thông tin thời gian/phiên bản nào?
- Entity hoặc domain policy áp dụng ngưỡng thế nào khi tạo và khi khôi phục đơn cũ?
- Use case và adapter cung cấp dữ liệu hiệu lực bằng cách nào mà không để domain import framework?
- Những test nào cần chứng minh đơn cũ không bị từ chối sai, đơn mới không vượt 15%, và các luồng nhập liệu không bỏ qua điều kiện?

*Gợi ý:* Đừng chỉ thay hằng số `/5` thành một phép tính mới. Cần thiết kế **policy version/effective date** và bảo toàn bằng chứng chính sách đã áp dụng cho đơn lịch sử.

### Bài tập D: Vẽ sơ đồ phụ thuộc

Cho ba thành phần `Order.confirm()`, `ConfirmOrder.execute()` và `JdbcOrderRepository.save()`. Hãy vẽ:

1. **Chiều import mã nguồn** theo Dependency Rule.
2. **Trình tự gọi lúc chạy** từ controller tới use case, domain và repository adapter.

*Gợi ý:* Use case import entity và port; JDBC adapter hiện thực port; composition root tạo và nối đối tượng. Chiều lời gọi qua port tới adapter lúc chạy không đồng nghĩa entity hoặc use case import JDBC.

## 15. Ghi nhớ

**Entity bảo vệ những điều phải luôn đúng về nghiệp vụ trong phạm vi mô hình mà nó đại diện.** Nó kết hợp danh tính/trạng thái với hành vi hoặc các chính sách được thực thi nhất quán, ngăn caller tự ý tạo và sửa trạng thái sai. Domain không cần biết HTTP, SQL, ORM hay framework để áp dụng các quy tắc này.

Trong Clean Architecture, **entity quyết định trạng thái nào hợp lệ**, **use case điều phối mục tiêu của ứng dụng**, **port định nghĩa nhu cầu giao tiếp**, **adapter thực hiện I/O**, còn **composition root lắp ghép các thành phần**. Kiểm thử bất biến ở domain, kiểm thử điều phối ở application và kiểm soát giao dịch/đồng thời ở adapter giúp bảo vệ chính sách cốt lõi khi hệ thống thay đổi kênh giao diện, cơ sở dữ liệu hoặc framework.
