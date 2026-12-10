# Phân biệt quy tắc nghiệp vụ cấp doanh nghiệp với quy tắc riêng của ứng dụng

## 1. Vấn đề cần giải quyết: không phải quy tắc nào cũng thuộc cùng một tầng

Một hệ thống bán hàng có thể đồng thời phải tuân theo hai yêu cầu:

1. **Quy tắc A:** Tổng giảm giá của một đơn hàng không được vượt quá 20% giá trị hàng hóa, bất kể đơn được tạo trên website, ứng dụng di động hay tại cửa hàng.
2. **Quy tắc B:** Trong luồng lấy báo giá thanh toán của **website**, khách hàng phải có địa chỉ giao hàng đã được xác nhận trước khi hệ thống hiển thị tổng tiền cuối cùng.

Cả hai đều liên quan nghiệp vụ, nhưng chúng khác nhau về **phạm vi hiệu lực** và **lý do thay đổi**. Nếu quy tắc A chỉ được kiểm tra ở web controller, một job nhập đơn hàng từ đối tác có thể tạo dữ liệu không hợp lệ. Ngược lại, nếu quy tắc B bị cố định trong thực thể `Order`, những luồng khác như bán tại quầy có thể bị ép phải cung cấp “địa chỉ giao hàng web” dù không phù hợp.

Trong **Clean Architecture**, sự phân biệt này thường được diễn tả bằng hai cấp chính sách:

- **Enterprise Business Rules** — quy tắc nghiệp vụ cấp doanh nghiệp, thường được bảo vệ trong **Entities / Domain**.
- **Application Business Rules** — quy tắc nghiệp vụ của một ứng dụng hoặc một tình huống sử dụng, thường được tổ chức trong **Use Cases / Application**.

Đây là nội dung thuộc phần **Chính sách và tầng** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Mục đích là đặt chính sách nghiệp vụ ở nơi có thể độc lập với giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; từ đó thiết kế entity, use case, boundary, adapter, composition root và kiểm thử đúng cấp độ.

**Kết quả mong đợi:** Sau bài học, bạn có thể xác định một quy tắc nên thuộc domain hay application, giải thích lựa chọn dựa trên phạm vi hiệu lực, viết ví dụ code tách hai tầng, nhận diện quy tắc bị đặt sai chỗ và kiểm tra lại khi yêu cầu thay đổi.

## 2. Enterprise Business Rules là gì?

**Quy tắc nghiệp vụ cấp doanh nghiệp** mô tả những chính sách, ràng buộc hoặc phép tính có ý nghĩa đối với **bản chất nghiệp vụ**, tương đối độc lập với một ứng dụng, màn hình, công nghệ lưu trữ hoặc quy trình điều khiển cụ thể.

Ví dụ:

- Đơn hàng không được có tổng tiền âm.
- Giảm giá không được vượt mức tối đa được chính sách bán hàng cho phép.
- Một khoản hoàn tiền không thể lớn hơn phần tiền đủ điều kiện hoàn theo quy định nghiệp vụ.
- Hạn mức tín dụng còn lại phải đủ để chấp nhận một khoản cấp tín dụng mới.

**Điểm quan trọng không phải là “quy tắc có được nhiều ứng dụng gọi ở thời điểm hiện tại hay không”.** Một sản phẩm mới chỉ có một giao diện vẫn có thể mang chính sách cốt lõi, chẳng hạn “không thể hoàn quá số tiền đã thu”. Chúng ta bảo vệ chính sách đó vì **nó cần đúng trong mọi ngữ cảnh nghiệp vụ áp dụng**, kể cả khi sản phẩm có thêm kênh truy cập.

### 2.1. Chính sách cấp doanh nghiệp sống ở đâu?

Trong mô hình Clean Architecture, lớp **Entities** mang các quy tắc này ở cấp độ khái niệm. Khi hiện thực bằng code, chúng có thể được phân bố hợp lý vào:

- **Entity:** đối tượng có định danh và vòng đời nghiệp vụ, tự bảo vệ bất biến của chính nó; ví dụ `Order` không chấp nhận số tiền âm.
- **Value Object:** giá trị có cấu trúc và quy tắc hợp lệ riêng, ví dụ `Money`, `DiscountRate`.
- **Domain Service hoặc Domain Policy:** một chính sách thuần liên quan đến nhiều thực thể hoặc không thuộc trách nhiệm tự nhiên của một entity đơn lẻ, ví dụ tính mức giảm tối đa dựa trên loại sản phẩm và cấp thành viên.

Vì vậy, “enterprise rule nằm trong Entity” là một **cách diễn đạt về cấp chính sách**, không phải mệnh lệnh phải nhét toàn bộ quy tắc vào một class entity khổng lồ.

### 2.2. Đặc tính mong muốn

Một chính sách domain tốt thường:

1. Phát biểu bằng thuật ngữ nghiệp vụ: “hạn mức”, “đơn hàng”, “giá trị hoàn tiền” thay vì “HTTP 400”, “bảng `orders`” hay “JPA entity”.
2. Có thể kiểm thử bằng dữ liệu và hành vi nghiệp vụ, không cần khởi động web server hoặc database.
3. Được áp dụng nhất quán ở mọi luồng mà chính sách đó có hiệu lực.
4. Bị sửa khi **chính sách kinh doanh thay đổi thật sự**, không chỉ vì đổi giao diện hoặc ORM.

Không nên đánh đồng “không phụ thuộc database” với “không cần dữ liệu”. Domain vẫn có thể nhận dữ liệu đã được use case lấy từ bên ngoài qua port. Điều cần tránh là **domain tự import driver SQL hoặc gọi trực tiếp framework để lấy dữ liệu**.

## 3. Application Business Rules là gì?

**Quy tắc nghiệp vụ riêng của ứng dụng** điều phối cách một mục đích của người dùng được thực hiện trong hệ thống: bước nào diễn ra trước, cần dữ liệu gì, gọi chính sách domain nào, chọn nhánh xử lý nào, khi nào yêu cầu lưu hoặc gửi kết quả.

Ví dụ:

- Trong luồng checkout trên website, phải xác nhận địa chỉ giao hàng trước khi hiển thị báo giá cuối cùng.
- Khi nhân viên thực hiện tác vụ “duyệt hoàn tiền”, ứng dụng phải tìm yêu cầu, kiểm tra quyền thao tác, chạy chính sách hoàn tiền và lưu kết quả.
- Trong use case nhập đơn từ tệp CSV, ứng dụng thu thập các dòng hợp lệ, ghi nhận lỗi từng dòng và yêu cầu tạo đơn qua domain.
- Trong chức năng gửi báo giá, ứng dụng lấy dữ liệu cần thiết, tính giá theo chính sách domain, rồi chuyển kết quả tới output boundary.

**Application business rule vẫn là quy tắc có ý nghĩa nghiệp vụ**, không phải toàn bộ mã hạ tầng. Nó mô tả mục tiêu và quy trình của use case, trong khi câu lệnh SQL, serialization JSON hay callback của UI thuộc về **adapter/framework**.

### 3.1. Một use case thường đảm nhận gì?

- Nhận request model độc lập với HTTP, gắn với một hành động: `QuoteCheckoutRequest`, `ApproveRefundCommand`.
- Kiểm tra các điều kiện đầu vào và tiền điều kiện của **tình huống sử dụng**.
- Gọi input/output port để truy xuất thông tin hoặc phát sinh tác động bên ngoài.
- Sử dụng entity, value object và domain service để áp dụng **quy tắc cốt lõi**.
- Điều phối kết quả, lỗi, thứ tự thực thi và biên giao dịch ở cấp ứng dụng khi thích hợp.
- Trả response model hoặc gọi output boundary mà không phụ thuộc trực tiếp `HttpServletResponse`, `Express.Response` hay kiểu dữ liệu ORM.

Use case không nên trở thành nơi lặp lại mọi phép tính domain. Nếu cùng một phép tính được sao chép trong năm use case, cần hỏi liệu nó thực chất là một chính sách domain chung.

### 3.2. “Riêng của ứng dụng” không đồng nghĩa với “chỉ dành cho một UI”

Một use case `PlaceOrder` có thể phục vụ cả REST API, CLI và ứng dụng di động. “Application-specific” ở đây nhấn mạnh **mục tiêu và luồng hoạt động**, không có nghĩa use case bị ràng buộc với một màn hình. Trong ví dụ của bài, yêu cầu xác nhận địa chỉ chỉ là quy tắc của **luồng báo giá checkout web** theo giả định đã nêu; một use case thanh toán tại quầy có thể có quy trình khác.

## 4. So sánh hai cấp quy tắc

| Câu hỏi | Quy tắc cấp doanh nghiệp (Domain / Entities) | Quy tắc riêng của ứng dụng (Application / Use Cases) |
| --- | --- | --- |
| Trả lời điều gì? | “Điều gì phải đúng về nghiệp vụ?” | “Hệ thống thực hiện mục đích này theo quy trình nào?” |
| Phạm vi hiệu lực | Qua các kênh và use case nơi chính sách có hiệu lực | Theo hành động, luồng nghiệp vụ hoặc ứng dụng cụ thể |
| Thay đổi khi nào? | Chính sách hoặc mô hình nghiệp vụ thay đổi | Quy trình, thứ tự bước, điều kiện thao tác của use case thay đổi |
| Đối tượng điển hình | `Order`, `Money`, `CreditLimitPolicy` | `QuoteWebCheckout`, `ApproveRefund`, `ImportOrders` |
| Phụ thuộc được phép | Domain types và hợp đồng thuần phù hợp | Domain, application ports và request/response model của use case |
| Không nên phụ thuộc | Controller, UI, ORM, database driver, container | Controller, SQL schema, HTTP request/response, SDK vendor cụ thể |
| Kiểm thử trọng tâm | Bất biến, phép tính và các trường hợp biên | Nhánh điều phối, hợp đồng port, thứ tự và kết quả |
| Ví dụ | Giảm giá một đơn không vượt quá 20% thành tiền | Báo giá web yêu cầu đã xác nhận địa chỉ giao hàng |

Một quy tắc có thể **chuyển cấp** khi phạm vi nghiệp vụ thay đổi. Nếu doanh nghiệp quyết định *mọi* kênh đều phải xác nhận địa chỉ giao trước khi đặt hàng, điều kiện này không nên tiếp tục bị khóa trong một use case web; cần xem xét đưa chính sách tương ứng vào domain hoặc một domain policy chung, còn từng use case chịu trách nhiệm lấy thông tin và gọi chính sách đó. Quyết định chính xác phụ thuộc vào ngữ nghĩa và bounded context, không chỉ vào tên lớp.

## 5. Mối quan hệ giữa các tầng và Dependency Rule

Clean Architecture tổ chức code theo **hướng phụ thuộc**: phần chứa chính sách ổn định hơn không biết chi tiết ở phía ngoài.

```mermaid
flowchart TB
    subgraph Outside["Interface Adapters / Frameworks & Drivers"]
      HTTP["Web Controller"]
      JDBC["SQL Order Adapter"]
      ADDRESS["Address Adapter"]
    end
    subgraph App["Application / Use Cases"]
      QUOTE["QuoteWebCheckout"]
      ORDERS["OrderReader (port)"]
      STATUS["AddressStatus (port)"]
    end
    subgraph Core["Entities / Domain"]
      ORDER["Order: giới hạn giảm giá ≤ 20%"]
    end

    HTTP -->|"gọi"| QUOTE
    QUOTE -->|"dùng"| ORDER
    QUOTE -->|"tham chiếu"| ORDERS
    QUOTE -->|"tham chiếu"| STATUS
    JDBC -.->|"implements"| ORDERS
    ADDRESS -.->|"implements"| STATUS
```

**Chiều import ở cấp mã nguồn**:

```text
web adapter ---------> application/use case ---------> domain/entity
SQL adapter ---------> application/port -------------> domain types
address adapter -----> application/port
composition root ----> application + adapters (để nối object)
```

Khi chạy chương trình, use case có thể gọi `OrderReader` và đối tượng được tiêm vào thực sự là `SqlOrderReader`. Điều đó không vi phạm Dependency Rule vì **use case chỉ biết hợp đồng thuộc phía trong**, còn adapter phụ thuộc hợp đồng đó.

Điều này giúp mỗi lớp có lý do sửa đổi riêng:

- Đổi ngưỡng giảm giá chung: sửa chính sách domain và test tương ứng.
- Đổi thứ tự xác nhận địa chỉ khi báo giá web: sửa use case web và test luồng đó.
- Đổi bảng dữ liệu hoặc PostgreSQL thành một nguồn khác: sửa adapter dữ liệu cùng integration test, khi hợp đồng port vẫn đáp ứng.
- Chuyển REST thành GraphQL: sửa input adapter và wiring; domain thường không đổi.

Không có ranh giới nào bảo đảm mọi lần đổi database đều chỉ sửa một adapter. Nếu nguồn dữ liệu mới không thể đáp ứng tính nhất quán hoặc độ trễ mà use case cần, phải đánh giá lại hợp đồng và quy trình một cách có chủ đích.

## 6. Ví dụ xuyên suốt: chính sách giảm giá và luồng báo giá checkout

Giả định nghiệp vụ:

> Với mọi đơn hàng, số tiền giảm giá phải không âm và không vượt **20% thành tiền trước giảm**. Chính sách này áp dụng cho mọi kênh. Riêng màn hình báo giá thanh toán trên website cần xác nhận địa chỉ giao hàng của khách trước khi hiển thị số tiền cần trả.

Ta tách:

- **Domain:** `Order` bảo vệ bất biến giảm giá và tính số tiền cần trả.
- **Application:** `QuoteWebCheckout` kiểm tra tiền điều kiện của luồng web, lấy đơn của khách rồi hỏi entity tính số tiền.
- **Ports:** `OrderReader` và `AddressStatus` chỉ diễn tả nhu cầu đọc dữ liệu của use case.
- **Adapters:** SQL hoặc API bên ngoài hiện thực ports; HTTP controller chuyển request sang input model và chuyển kết quả thành JSON.
- **Composition root:** tạo adapter, truyền vào use case; framework có thể tự nối bằng DI container nhưng không bắt buộc.

### 6.1. Domain: bất biến luôn đúng

Các đoạn Java sau dùng cú pháp Java 17 trở lên. Mỗi code block có chú thích tệp tương ứng để người học thấy ranh giới package; đây là ví dụ thiết kế, phần kết nối cơ sở dữ liệu thật sẽ được triển khai riêng.

```java
// example/domain/Order.java
package example.domain;

public final class Order {
    private final String id;
    private final long subtotalVnd;
    private final long discountVnd;

    public Order(String id, long subtotalVnd, long discountVnd) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Mã đơn hàng không hợp lệ");
        }
        if (subtotalVnd < 0 || discountVnd < 0) {
            throw new IllegalArgumentException("Tiền hàng/giảm giá phải không âm");
        }
        // 20% chính xác của số nguyên VNĐ; chia nguyên làm tròn xuống.
        if (discountVnd > subtotalVnd / 5) {
            throw new IllegalArgumentException("Giảm giá vượt 20%");
        }
        this.id = id;
        this.subtotalVnd = subtotalVnd;
        this.discountVnd = discountVnd;
    }

    public String id() {
        return id;
    }

    public long amountDueVnd() {
        return subtotalVnd - discountVnd;
    }
}
```

**Vì sao đây là quy tắc cấp doanh nghiệp?** Dù một đơn được đọc từ database, tạo ở quầy hay nhận từ API đối tác, model `Order` luôn từ chối trạng thái “giảm giá vượt 20%”. `Order` không biết màn hình checkout, khái niệm HTTP hoặc `DataSource`; những chi tiết ấy không liên quan đến điều kiện hợp lệ của đơn hàng.

Đây là một ví dụ đơn giản dùng đơn vị **VNĐ nguyên**. Khi hệ thống xử lý nhiều đồng tiền, thuế, hoàn tiền một phần hoặc chính sách làm tròn phức tạp, nên dùng `Money`/`Percentage` và các domain service chuyên biệt. Không nên ngầm coi kiểu `long` là mô hình tiền đúng cho mọi nghiệp vụ. Bất biến cũng phải được bảo vệ khi cập nhật entity, không chỉ trong đường khởi tạo ví dụ.

### 6.2. Application: định nghĩa nhu cầu dữ liệu bằng port

```java
// example/application/OrderReader.java
package example.application;

import example.domain.Order;
import java.util.Optional;

@FunctionalInterface
public interface OrderReader {
    Optional<Order> findForCustomer(String orderId, String customerId);
}
```

```java
// example/application/AddressStatus.java
package example.application;

@FunctionalInterface
public interface AddressStatus {
    boolean hasConfirmedShippingAddress(String customerId);
}
```

Hai interface thể hiện nhu cầu của use case, **không** là API cụ thể của JDBC, JPA, REST hay dịch vụ địa chỉ. `OrderReader.findForCustomer` trả về đơn thuộc khách hàng được yêu cầu; adapter có trách nhiệm bảo đảm tiêu chí đó khi đọc dữ liệu. Trong hệ thống thực cần xác thực chủ thể và kiểm soát truy cập ở boundary tin cậy, không chỉ tin một `customerId` do client tự khai.

### 6.3. Application: một use case với quy tắc riêng

```java
// example/application/QuoteWebCheckout.java
package example.application;

import example.domain.Order;
import java.util.Objects;

public final class QuoteWebCheckout {
    private final OrderReader orders;
    private final AddressStatus addresses;

    public record Request(String orderId, String customerId) {}
    public record Quote(String orderId, long amountDueVnd) {}

    public QuoteWebCheckout(OrderReader orders, AddressStatus addresses) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.addresses = Objects.requireNonNull(addresses, "addresses");
    }

    public Quote execute(Request request) {
        Objects.requireNonNull(request, "request");
        if (request.orderId() == null || request.orderId().isBlank()
                || request.customerId() == null || request.customerId().isBlank()) {
            throw new IllegalArgumentException("Thiếu mã đơn/khách hàng");
        }

        // Application rule riêng cho luồng báo giá checkout web.
        if (!addresses.hasConfirmedShippingAddress(request.customerId())) {
            throw new IllegalStateException("Cần xác nhận địa chỉ giao hàng");
        }

        Order order = orders.findForCustomer(
                request.orderId(), request.customerId())
                .orElseThrow(() -> new IllegalArgumentException(
                        "Không tìm thấy đơn hàng của khách"));

        // Không tính lại quy tắc giảm giá trong use case.
        return new Quote(order.id(), order.amountDueVnd());
    }
}
```

Những quyết định được tách rõ:

1. **Điều kiện “đơn hợp lệ”** sống trong `Order`, áp dụng cho mọi kênh.
2. **Điều kiện “phải xác nhận địa chỉ trước khi báo giá web”** sống trong `QuoteWebCheckout`, điều phối tiến trình riêng của tình huống sử dụng.
3. **Cách kiểm tra địa chỉ và cách tìm đơn** được ủy quyền qua ports; adapter quyết định truy vấn SQL, gọi API hoặc lấy cache.
4. **Dạng HTTP response** do controller/presenter quyết định; `Quote` không phải JSON hay đối tượng của web framework.

Một ứng dụng bán tại quầy có thể có `QuoteCounterSale` không dùng `AddressStatus` nhưng vẫn sử dụng `Order` và **không thể tạo đơn vi phạm mức giảm giá**. Hai use case không cần chia sẻ toàn bộ từng bước chỉ vì cùng dùng domain.

### 6.4. Adapter và composition root: chi tiết ở phía ngoài

Ở tầng ngoài, ta có thể hiện thực ports:

```java
// Minh họa trách nhiệm, chưa bao gồm SQL/HTTP implementation.
final class SqlOrderReader implements OrderReader {
    // Phụ thuộc DataSource/ORM; trả Order của domain.
    // findForCustomer(...) truy vấn đúng đơn thuộc khách đã xác thực.
}

final class AddressApiAdapter implements AddressStatus {
    // Gọi dịch vụ địa chỉ hoặc nguồn dữ liệu tin cậy;
    // chuyển kết quả thành boolean của hợp đồng application.
}
```

Đoạn minh họa này **không nhằm biên dịch độc lập**: các phương thức interface và chi tiết truy cập dữ liệu cần được triển khai thực tế. Vai trò của nó là chỉ ra **adapter phụ thuộc port**, còn port không biết cách triển khai của adapter.

Composition root ghép các thành phần bằng Dependency Injection:

```java
// Bootstrap/composition root ở tầng ngoài; các adapter đã được khởi tạo.
OrderReader orderReader = /* SQL adapter */;
AddressStatus addressStatus = /* API hoặc database adapter */;
QuoteWebCheckout quote = new QuoteWebCheckout(orderReader, addressStatus);
```

Nếu dùng Spring hoặc một IoC container khác, container có thể làm việc lắp ghép thay cho các câu lệnh khởi tạo trực tiếp. Dù dùng DI thủ công hay container, **dependency của use case vẫn chỉ là `OrderReader` và `AddressStatus`**. Framework không nên quyết định chính sách giảm giá.

### 6.5. Đối chiếu luồng hoạt động với các tầng

```mermaid
sequenceDiagram
    participant Web as Web controller
    participant UC as QuoteWebCheckout
    participant A as AddressStatus port
    participant R as OrderReader port
    participant E as Order entity
    Web->>UC: execute(orderId, customerId đã xác thực)
    UC->>A: hasConfirmedShippingAddress(customerId)
    A-->>UC: true
    UC->>R: findForCustomer(orderId, customerId)
    R-->>UC: Order
    UC->>E: amountDueVnd()
    E-->>UC: Số tiền sau giảm
    UC-->>Web: Quote
```

Đây là **sơ đồ gọi lúc chạy**. Khi thực thi, calls qua port được chuyển tới adapter cụ thể. Điều đó không có nghĩa application import adapter: **luồng điều khiển và chiều phụ thuộc mã nguồn là hai khái niệm khác nhau**.

## 7. Kiểm thử ở hai cấp chính sách

Tách đúng tầng giúp kiểm tra từng loại quy tắc mà không cần toàn bộ hệ thống khởi động.

### 7.1. Unit test bất biến domain

```java
// example/domain/OrderTest.java — JUnit 5
package example.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderTest {
    @Test
    void acceptsMaximumAllowedDiscount() {
        var order = new Order("O-1", 100_000L, 20_000L);
        assertEquals(80_000L, order.amountDueVnd());
    }

    @Test
    void rejectsDiscountAboveEnterpriseLimit() {
        assertThrows(IllegalArgumentException.class,
                () -> new Order("O-2", 100_000L, 20_001L));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> new Order("O-3", -1L, 0L));
    }
}
```

Những test này kiểm tra **chính sách giảm giá của doanh nghiệp**. Chúng không biết website, địa chỉ giao hàng hoặc SQL.

### 7.2. Unit test quy tắc điều phối của use case

```java
// example/application/QuoteWebCheckoutTest.java — JUnit 5
package example.application;

import example.domain.Order;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class QuoteWebCheckoutTest {
    @Test
    void returnsQuoteWhenAddressIsConfirmed() {
        OrderReader fakeOrders = (orderId, customerId) ->
                Optional.of(new Order("O-1", 100_000L, 10_000L));
        AddressStatus confirmed = customerId -> true;
        var useCase = new QuoteWebCheckout(fakeOrders, confirmed);

        var result = useCase.execute(
                new QuoteWebCheckout.Request("O-1", "C-1"));

        assertEquals("O-1", result.orderId());
        assertEquals(90_000L, result.amountDueVnd());
    }

    @Test
    void rejectsUnconfirmedAddressBeforeReadingOrder() {
        OrderReader failIfCalled = (orderId, customerId) -> {
            throw new AssertionError("Không được đọc đơn lúc này");
        };
        AddressStatus unconfirmed = customerId -> false;
        var useCase = new QuoteWebCheckout(failIfCalled, unconfirmed);

        assertThrows(IllegalStateException.class,
                () -> useCase.execute(
                        new QuoteWebCheckout.Request("O-1", "C-1")));
    }
}
```

Test đầu xác minh use case dùng đúng dữ liệu domain. Test thứ hai kiểm tra **thứ tự điều phối**: chưa xác nhận địa chỉ thì không cần đọc đơn. Cả hai dùng fake của ports, không yêu cầu database, HTTP server hay IoC container.

Tuy nhiên, vẫn cần **integration test** cho adapter thật: câu SQL có lọc đúng khách hàng không, adapter địa chỉ xử lý timeout ra sao, dữ liệu lấy từ database có tạo ra `Order` hợp lệ không, và composition root có nối đúng hiện thực port hay không. Unit test của application **không thay thế** những kiểm tra này.

## 8. Cách quyết định một quy tắc thuộc domain hay use case

Trước khi đặt một quy tắc vào class, hãy hỏi theo thứ tự:

1. **Quy tắc nói về sự thật nghiệp vụ hay về trình tự thực hiện một tác vụ?** “Giảm giá tối đa 20%” là ràng buộc của đơn hàng; “xác nhận địa chỉ trước khi lấy báo giá web” là điều kiện của một luồng.
2. **Nó có cần đúng ở mọi kênh và mọi use case liên quan không?** Nếu bỏ qua quy tắc sẽ tạo **trạng thái nghiệp vụ sai** ở bất kỳ đường vào nào, hãy ưu tiên bảo vệ nó ở domain.
3. **Nó có phụ thuộc vào thông tin hoặc thao tác bên ngoài không?** Để lấy hồ sơ khách hoặc lưu đơn, use case cần ports. Nếu chính sách domain cần nhiều dữ liệu, hãy truyền dữ liệu nghiệp vụ vào entity/domain service thay vì để domain tự biết repository/HTTP.
4. **Lý do sửa đổi là gì?** Nếu đổi chính sách kinh doanh khiến rule thay đổi, đó thường là domain. Nếu đổi quy trình của một tính năng khiến thứ tự và nhánh xử lý thay đổi, đó thường là application.
5. **Ai chịu trách nhiệm với tính nhất quán?** Một invariant phải được bảo vệ ở tất cả các điểm có thể tạo/sửa dữ liệu; một bước điều phối phải có test cho các nhánh và thứ tự thực hiện.

### Phân loại một số quy tắc thực tế

| Quy tắc / điều kiện | Vị trí gợi ý | Lý do, điều kiện cần xác minh |
| --- | --- | --- |
| Tổng số tiền hoàn không vượt số tiền đủ điều kiện hoàn | Domain | Bất biến hoàn tiền, dùng chung ở mọi kênh áp dụng |
| Luồng nhân viên duyệt hoàn tiền phải tìm yêu cầu, kiểm tra quyền rồi lưu kết quả | Application | Điều phối use case; chính sách phân quyền nghiệp vụ chung có thể là domain policy riêng |
| Giá trị `quantity` của dòng hàng phải lớn hơn 0 | Domain/value object | Dòng hàng không hợp lệ nếu vi phạm, bất kể nguồn nhập |
| Web form yêu cầu điền số điện thoại trước khi chuyển sang trang tiếp theo | UI/application, tùy nghiệp vụ | Điều kiện trình bày/luồng; nếu số điện thoại là bắt buộc cho mọi đơn giao hàng thì quy tắc có thể thuộc domain |
| API trả HTTP 404 khi không tìm thấy đơn | HTTP adapter | Đây là ánh xạ kết quả use case sang giao thức, không phải quy tắc domain |
| Lấy dữ liệu bằng `SELECT ... FROM orders` | Persistence adapter | Chi tiết công nghệ; không phải quy tắc nghiệp vụ |
| Đơn trên 50 triệu phải có phê duyệt quản lý | Domain **nếu** áp dụng toàn doanh nghiệp; application nếu chỉ là bước của một luồng xác định | Cần hỏi phạm vi hiệu lực trước khi quyết định |
| Use case nhập CSV xử lý tối đa 100 dòng mỗi lượt và tổng hợp lỗi theo dòng | Application hoặc cơ chế xử lý, tùy hợp đồng | Quy tắc của tác vụ nhập; giới hạn có thể xuất phát từ vận hành thay vì chính sách doanh nghiệp |

### Ba câu hỏi khó nhưng cần đặt đúng

**Quy tắc được dùng ở hai use case, vậy chắc chắn là domain?** Không. Hai luồng có thể cùng gọi một application service hỗ trợ thao tác. Chia sẻ code không tự biến một quy trình thành bất biến của domain.

**Quy tắc cần truy vấn database, vậy phải nằm trong use case?** Không nhất thiết. Một chính sách domain về hạn mức tín dụng có thể cần số dư tổng hợp. Use case/adapter thu thập dữ liệu rồi truyền một value object hoặc snapshot phù hợp vào domain service để quyết định. Domain không cần tự mở database.

**Ứng dụng chỉ có một web API, vậy mọi quy tắc đều là application-specific?** Không. Số lượng kênh ở hiện tại không định nghĩa cấp chính sách. Hãy phân loại theo ý nghĩa nghiệp vụ và khả năng giữ đúng khi hệ thống phát triển.

## 9. Sai lầm phổ biến và hệ quả

### 9.1. Đặt quy tắc domain ở controller

```java
// Chống ví dụ: chỉ endpoint web kiểm tra giảm giá.
if (request.discountVnd() > request.subtotalVnd() / 5) {
    return badRequest("Giảm giá quá mức");
}
repository.save(request.toEntity());
```

Một job hoặc adapter khác có thể bỏ qua kiểm tra, ghi dữ liệu sai. Giải pháp là **domain bảo vệ bất biến**, còn controller chỉ chuyển đổi request/response và lỗi.

### 9.2. Đẩy toàn bộ workflow vào entity

```java
// Chống ví dụ: Order phụ thuộc hạ tầng và trình tự của web.
order.checkWebSession(session);
order.loadAddressFromHttp(addressClient);
order.sendConfirmationByEmail(emailSdk);
```

Entity giờ phải biết session, HTTP client và email SDK. Những hành vi này thuộc về use case, adapter và port thích hợp. Domain chỉ nên bảo vệ các điều kiện và tính toán thực sự của nghiệp vụ, với dữ liệu đầu vào đã được cung cấp.

### 9.3. Xem “use case chỉ là một service gọi repository”

```java
// Chống ví dụ: cùng chính sách giảm giá được viết lại ở nhiều use case.
long due = order.subtotalVnd() - Math.min(discount, order.subtotalVnd() / 5);
```

Đoạn trên tính một số tiền nhưng còn ngầm **cắt giảm mức chiết khấu sai** thay vì thể hiện rõ nghiệp vụ từ chối hay chấp nhận. Nếu nhiều use case tự tính theo cách khác nhau, hệ thống có thể không nhất quán. Hãy đặt chính sách ở domain và để use case gọi hành vi được định nghĩa rõ.

### 9.4. Chia sẻ một domain model cho mọi bounded context

“Enterprise” không đồng nghĩa một **God Entity** áp dụng đồng nhất cho bán hàng, kế toán, kho và chăm sóc khách hàng. Các bounded context có thể hiểu từ “đơn hàng” theo nghĩa khác nhau hoặc có bất biến riêng. Mục tiêu là chính sách nhất quán **trong phạm vi nghiệp vụ mà nó chi phối**, với hợp đồng tích hợp rõ ràng giữa các context. Tránh tạo một mô hình “tất cả trong một” chỉ để tái sử dụng code.

### 9.5. Chỉ kiểm tra bất biến ở một nơi nhưng không kiểm soát đường ghi khác

Constructor có kiểm tra giảm giá không đủ nếu có ORM/batch update bỏ qua domain, update SQL trực tiếp, hoặc một service khác ghi cùng dữ liệu. Cần thiết kế đường cập nhật, transaction, kiểm soát đồng thời và đôi khi thêm ràng buộc database hỗ trợ invariant. **Ràng buộc database có thể là tuyến bảo vệ bổ sung**, không phải lý do để đưa SQL vào entity.

## 10. Khi quy tắc biến đổi: refactor ra sao?

Xét ba yêu cầu mới trong hệ thống ví dụ:

| Thay đổi | Hành động phù hợp | Điều nên tránh |
| --- | --- | --- |
| Giảm giá tối đa được nâng từ 20% lên 25% trên tất cả kênh | Sửa domain policy, kiểm thử bất biến, xem xét data migration nếu cần | Sửa ngưỡng ở mỗi controller và mỗi use case |
| Website cho phép xem báo giá trước khi xác nhận địa chỉ | Sửa `QuoteWebCheckout` và test điều phối, giữ `Order` | Thay bất biến tiền của `Order` chỉ vì UX đổi |
| Mọi kênh phải xác nhận địa chỉ trước khi **đặt** đơn giao hàng | Xác lập chính sách dùng chung với domain, để use case cung cấp trạng thái địa chỉ và áp dụng trước khi đặt; phối hợp transaction nếu cần | Sao chép kiểm tra ở từng controller, hoặc bắt entity tự gọi HTTP để xác nhận |

Với trường hợp thứ ba, không nhất thiết nhét câu “gọi API xác nhận địa chỉ” vào entity. Domain có thể giữ điều kiện: *chỉ được chốt đơn giao hàng khi có bằng chứng địa chỉ hợp lệ*. Use case chịu trách nhiệm lấy bằng chứng qua port đáng tin cậy và điều phối việc chốt đơn. Nếu địa chỉ có thể đổi trong lúc xử lý, nhóm phải cân nhắc consistency và giao dịch; việc chỉ tách lớp không giải quyết được race condition.

Một quy trình refactor an toàn gồm:

1. **Ghi lại hành vi hiện có:** thêm test cho các trường hợp hợp lệ, biên và bị từ chối.
2. **Xác định phạm vi rule:** viết thành một câu bằng ngôn ngữ nghiệp vụ, ghi rõ áp dụng cho kênh/use case nào.
3. **Chuyển chính sách cốt lõi vào domain:** dùng entity/value object/domain service và giữ tầng này độc lập framework.
4. **Để use case điều phối:** dịch điều kiện của luồng thành nhánh rõ ràng, gọi domain thay vì chép công thức.
5. **Đặt tương tác ngoài sau port:** adapter thực hiện SQL/HTTP, composition root nối dependency.
6. **Kiểm thử phạm vi ảnh hưởng:** đổi một rule domain thì use case không cần sửa công thức; đổi workflow thì domain giữ nguyên; chạy integration test cho những adapter liên quan.

## 11. Bài luyện tập tự đánh giá

### Bài 1. Phân loại và giải thích

Với một nền tảng đặt phòng:

- (A) Không thể đặt cùng một phòng cho hai khách trong cùng khoảng thời gian đã được chốt.
- (B) Trong luồng đặt phòng web, hệ thống hiển thị bước xác nhận chính sách hủy trước khi chuyển sang thanh toán.
- (C) Controller chuyển lỗi “phòng không còn trống” thành HTTP 409.
- (D) Use case gọi kho dữ liệu lịch phòng, áp dụng chính sách trùng lịch và lưu đặt phòng.

**Gợi ý:** (A) là bất biến nghiệp vụ cần bảo vệ ở domain, nhưng để bảo đảm đồng thời còn cần transaction/locking phù hợp; (B) thuộc quy trình use case/UI nếu chỉ có hiệu lực với web; (C) thuộc HTTP adapter; (D) là điều phối application và cần output port cho persistence.

### Bài 2. Tìm lỗi phụ thuộc

Một class `Order` trong domain nhận `HttpServletRequest` để lấy người dùng, gọi `JpaRepository` để kiểm tra hạn mức, sau đó gửi `EmailClient`. Hãy tách nó thành trách nhiệm domain, use case và adapter.

**Gợi ý:** controller/auth adapter cung cấp định danh đáng tin cậy; use case lấy dữ liệu hạn mức qua port, gọi domain policy để ra quyết định, lưu qua port và phát thông báo qua port; adapter hiện thực JPA/email. Entity hoặc domain service không cần biết HTTP, JPA hay SDK.

### Bài 3. Phân tích yêu cầu thay đổi

Lúc đầu chỉ ứng dụng web yêu cầu đơn hoàn tiền phải được quản lý phê duyệt. Sau sáu tháng, doanh nghiệp áp dụng điều kiện đó cho cả cửa hàng và đối tác. Hãy đề xuất cách kiểm tra phạm vi, tách chính sách phê duyệt ra một nơi dùng chung, và thiết kế test để không luồng nào bỏ qua điều kiện.

**Gợi ý:** cần xác nhận quy tắc áp dụng cho mọi ngữ cảnh và loại hoàn tiền nào. Nếu đúng là invariant chung, đưa trạng thái/điều kiện phê duyệt vào domain policy hoặc mô hình hoàn tiền, bảo vệ đường chuyển trạng thái; từng use case vẫn điều phối lấy dữ liệu và ghi nhận quyết định, có test domain và integration test cho các lối ghi.

## 12. Ghi nhớ

**Enterprise Business Rules** mô tả những điều phải đúng với nghiệp vụ, độc lập với một giao diện hay cách triển khai cụ thể. **Application Business Rules** mô tả cách một use case thực hiện mục tiêu của nó bằng việc điều phối dữ liệu, kiểm tra tiền điều kiện và gọi các chính sách domain.

Trong Clean Architecture, **domain bảo vệ bất biến**, **use case điều phối hành động**, **ports diễn tả nhu cầu**, **adapters xử lý chi tiết kỹ thuật**, và **composition root lắp ghép các hiện thực**. Đặt một quy tắc đúng tầng giúp tránh lặp logic, dễ kiểm thử và khoanh vùng tác động khi thay chính sách doanh nghiệp, quy trình ứng dụng hoặc công nghệ hạ tầng.
