# Đánh giá lợi ích của port so với chi phí interface và lớp trung gian

Port là hợp đồng mà một lớp bên trong định nghĩa để yêu cầu một capability từ bên ngoài hoặc để công bố một hành vi cho adapter gọi vào. Adapter hiện thực hợp đồng đó bằng database, HTTP client, message broker hoặc SDK cụ thể. Port thường được biểu diễn bằng interface trong Java, nhưng **không phải cứ tạo interface là đã có một port hữu ích**: giá trị của nó nằm ở boundary mà nó bảo vệ.

Mỗi port đều có chi phí: thêm kiểu dữ liệu, mapping, implementation, cấu hình Composition Root, test contract và một bước indirection khi đọc code. Tạo port cho mọi class sẽ làm hệ thống nhiều lớp hơn mà không tăng khả năng thay đổi. Ngược lại, không có port ở một boundary biến động có thể khiến chính sách nghiệp vụ phụ thuộc trực tiếp vào framework hoặc nhà cung cấp.

Bài thuộc chương **Đánh đổi thiết kế** của module SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE, hướng tới tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule. Trọng tâm là **“Đánh giá lợi ích của port so với chi phí interface và lớp trung gian”**.

## 1. Port khác interface thông thường ở mục đích kiến trúc

Port là hợp đồng được sở hữu bởi phía trong của boundary:

- Input port mô tả cách một actor hoặc adapter yêu cầu Application thực hiện Use Case.
- Output port mô tả capability mà Application cần từ hệ thống bên ngoài, ví dụ lưu đơn hàng, gửi thanh toán hoặc phát message.
- Adapter ở vòng ngoài chuyển hợp đồng đó sang API, schema và giao thức cụ thể.

~~~mermaid
flowchart LR
    WEB["HTTP adapter"] --> IN["Input port"]
    IN --> UC["Use Case"]
    UC --> OUT["Output port"]
    OUT --> DB["Persistence adapter"]
    OUT --> PAY["Payment adapter"]
    DB --> STORE["Database"]
    PAY --> PROVIDER["Payment provider"]
~~~

Hướng phụ thuộc mã nguồn đi vào trong: Application định nghĩa output port; adapter phụ thuộc port để hiện thực nó. Lúc chạy, Composition Root nối các implementation cụ thể.

Interface chỉ là cơ chế ngôn ngữ. Nếu interface được tạo chỉ để đổi tên một class, không tạo boundary, không cô lập dependency và không có lý do thay implementation, nó có thể chỉ là indirection dư thừa.

## 2. Đánh giá lợi ích và chi phí trước khi tạo port

Một port đáng giá khi nó giảm rủi ro thay đổi hoặc làm rõ một boundary quan trọng. Có thể cân nhắc theo các câu hỏi:

| Tiêu chí | Lợi ích port cao khi... | Lợi ích thấp khi... |
| --- | --- | --- |
| Khả năng thay thế | Có nhiều provider hoặc khả năng đổi công nghệ là thực tế | Implementation ổn định, do cùng module sở hữu |
| Rủi ro phụ thuộc | API ngoài thay đổi, framework có lifecycle riêng | Class chỉ dùng kiểu dữ liệu nội bộ đơn giản |
| Kiểm thử | Cần fake một side effect hoặc dependency chậm/không ổn định | Fake chỉ lặp lại logic của class thật |
| Quyền sở hữu | Hợp đồng diễn đạt capability nghiệp vụ mà Application cần | Interface chỉ phản chiếu API của vendor |
| Vòng đời | Boundary có retry, timeout, transaction hoặc failure semantics riêng | Lời gọi thuần túy, đồng bộ và không có ranh giới đáng kể |
| Độ phức tạp | Mapping tạo cách ly rõ ràng và có ý nghĩa | Mapping chỉ đổi tên field, không bảo vệ contract |

Một mô hình suy nghĩ hữu ích là so sánh **chi phí tạo và duy trì abstraction** với **chi phí thay đổi nếu phụ thuộc trực tiếp**. Không cần tính thành điểm số giả chính xác; hãy nêu rủi ro cụ thể: đổi provider có buộc sửa Use Case không, test có phải khởi động database thật không, lỗi timeout được phân loại ở đâu, hay transaction có bị rò qua boundary không?

## 3. Trường hợp port mang lại giá trị: tích hợp thanh toán

Một Use Case thanh toán phụ thuộc API của provider cụ thể sẽ bị khóa vào SDK:

~~~java
// PHẢN VÍ DỤ: Application phụ thuộc SDK và kiểu response của vendor.
public final class CheckoutInteractor {
    private final AcmePayClient client;

    public CheckoutInteractor(AcmePayClient client) {
        this.client = client;
    }

    public AcmePayResponse checkout(AcmePayRequest request) {
        return client.charge(request);
    }
}
~~~

Nếu đổi provider, Application phải thay request/response, exception, retry semantics và cách xử lý trạng thái. Test cũng phải hiểu client cụ thể.

Thay bằng port theo capability nghiệp vụ:

~~~java
// application/port/out/PaymentAuthorizationPort.java
package com.acme.learning.application.port.out;

import com.acme.learning.application.model.PaymentRequest;
import com.acme.learning.application.model.PaymentResult;

public interface PaymentAuthorizationPort {
    PaymentResult authorize(PaymentRequest request);
}
~~~

Model của Application không chứa SDK type:

~~~java
// application/model/PaymentRequest.java
package com.acme.learning.application.model;

public record PaymentRequest(
        String orderId,
        long amountMinor,
        String currency,
        String idempotencyKey) {}
~~~

~~~java
// application/model/PaymentResult.java
package com.acme.learning.application.model;

public sealed interface PaymentResult
        permits PaymentResult.Authorized,
                PaymentResult.Declined,
                PaymentResult.OutcomeUnknown {
    record Authorized(String authorizationId) implements PaymentResult {}
    record Declined(String reasonCode) implements PaymentResult {}
    record OutcomeUnknown() implements PaymentResult {}
}
~~~

Port không phản chiếu endpoint như createChargeV2 hoặc reserveFundsForCard. Nó nói Application cần authorize khoản tiền và phân biệt được kết quả đã chấp thuận, từ chối hoặc chưa xác định.

## 4. Use Case sử dụng port để thực thi chính sách

Ví dụ đơn giản: chỉ đơn chưa thanh toán mới được authorize; nếu thanh toán thành công thì đánh dấu đơn đã thanh toán; nếu provider từ chối thì giữ nguyên trạng thái chưa thanh toán.

~~~java
// domain/order/Order.java
package com.acme.learning.domain.order;

public final class Order {
    private final String id;
    private final long totalMinor;
    private final String currency;
    private String authorizationId;

    public Order(String id, long totalMinor, String currency) {
        if (totalMinor <= 0) throw new IllegalArgumentException("INVALID_TOTAL");
        this.id = id;
        this.totalMinor = totalMinor;
        this.currency = currency;
    }

    public boolean isPaid() {
        return authorizationId != null;
    }

    public void markPaid(String authorizationId) {
        if (isPaid()) throw new IllegalStateException("ORDER_ALREADY_PAID");
        if (authorizationId == null || authorizationId.isBlank()) {
            throw new IllegalArgumentException("AUTHORIZATION_REQUIRED");
        }
        this.authorizationId = authorizationId;
    }

    public String id() { return id; }
    public long totalMinor() { return totalMinor; }
    public String currency() { return currency; }
}
~~~

~~~java
// application/port/out/OrderRepository.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.order.Order;
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(String orderId);
    void save(Order order);
}
~~~

~~~java
// application/model/CheckoutCommand.java
package com.acme.learning.application.model;

public record CheckoutCommand(String orderId, String idempotencyKey) {}
~~~

~~~java
// application/model/CheckoutResult.java
package com.acme.learning.application.model;

public sealed interface CheckoutResult
        permits CheckoutResult.OrderNotFound,
                CheckoutResult.AlreadyPaid,
                CheckoutResult.Paid,
                CheckoutResult.PaymentDeclined,
                CheckoutResult.PendingConfirmation {
    record OrderNotFound() implements CheckoutResult {}
    record AlreadyPaid() implements CheckoutResult {}
    record Paid(String authorizationId) implements CheckoutResult {}
    record PaymentDeclined(String reasonCode) implements CheckoutResult {}
    record PendingConfirmation() implements CheckoutResult {}
}
~~~

~~~java
// application/usecase/CheckoutInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.out.*;
import com.acme.learning.domain.order.Order;

public final class CheckoutInteractor {
    private final OrderRepository orders;
    private final PaymentAuthorizationPort payments;

    public CheckoutInteractor(
            OrderRepository orders,
            PaymentAuthorizationPort payments) {
        this.orders = orders;
        this.payments = payments;
    }

    public CheckoutResult execute(CheckoutCommand command) {
        Order order = orders.findById(command.orderId()).orElse(null);
        if (order == null) return new CheckoutResult.OrderNotFound();
        if (order.isPaid()) return new CheckoutResult.AlreadyPaid();

        var request = new PaymentRequest(
                order.id(), order.totalMinor(), order.currency(),
                command.idempotencyKey());

        PaymentResult payment = payments.authorize(request);
        if (payment instanceof PaymentResult.Declined declined) {
            return new CheckoutResult.PaymentDeclined(declined.reasonCode());
        }
        if (payment instanceof PaymentResult.OutcomeUnknown) {
            return new CheckoutResult.PendingConfirmation();
        }

        var authorized = (PaymentResult.Authorized) payment;
        order.markPaid(authorized.authorizationId());
        orders.save(order);
        return new CheckoutResult.Paid(authorized.authorizationId());
    }
}
~~~

Use Case phụ thuộc vào capability và contract của Application, không biết provider dùng REST, SDK hay giao thức nào. Việc phân biệt OutcomeUnknown cũng ngăn Use Case xem timeout như decline rồi tạo một giao dịch mới bằng idempotency key khác.

Ví dụ rút gọn chưa xử lý transaction phân tán giữa provider và order store. Hệ thống thật cần idempotency ổn định, lưu trạng thái thanh toán đang chờ và reconciliation khi kết quả bên ngoài chưa xác định.

## 5. Adapter và Composition Root chịu trách nhiệm phần biến động

Adapter chuyển model phía trong sang API provider:

~~~java
// adapter/out/payment/AcmePayAdapter.java
package com.acme.learning.adapter.out.payment;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.out.PaymentAuthorizationPort;

public final class AcmePayAdapter implements PaymentAuthorizationPort {
    private final AcmePayClient client;

    public AcmePayAdapter(AcmePayClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(PaymentRequest request) {
        try {
            var response = client.authorize(
                    request.amountMinor(),
                    request.currency(),
                    request.orderId(),
                    request.idempotencyKey());

            return switch (response.status()) {
                case APPROVED ->
                        new PaymentResult.Authorized(response.reference());
                case DECLINED ->
                        new PaymentResult.Declined(mapReason(response.code()));
                default -> new PaymentResult.OutcomeUnknown();
            };
        } catch (AcmePayTimeoutException ex) {
            return new PaymentResult.OutcomeUnknown();
        }
    }

    private String mapReason(String providerCode) {
        return switch (providerCode) {
            case "FUNDS_LOW" -> "INSUFFICIENT_FUNDS";
            case "CARD_INVALID" -> "PAYMENT_METHOD_INVALID";
            default -> "OTHER";
        };
    }
}
~~~

Tên class và response của AcmePay là ví dụ minh họa cho SDK bên ngoài. Adapter giữ mapping, provider exception và protocol ở vòng ngoài. Trong hệ thống thật, lỗi kết nối trước khi gửi request có thể được phân loại khác với timeout sau khi provider đã nhận request.

Composition Root chọn implementation:

~~~java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentAuthorizationPort paymentAuthorizationPort(AcmePayClient client) {
        return new AcmePayAdapter(client);
    }
}
~~~

Khi đổi provider, có thể thêm adapter mới và thay wiring tại Composition Root. Nếu Application phải sửa theo provider mới, port đang để lộ chi tiết vendor hoặc contract chưa mô tả đúng capability cần thiết.

## 6. Test Use Case qua fake port, không cần mock SDK

Port tạo một seam để kiểm tra chính sách mà không gọi mạng hoặc khởi động SDK. Fake nên mô phỏng contract, không mô phỏng toàn bộ implementation của provider.

~~~java
final class FakePaymentAuthorization implements PaymentAuthorizationPort {
    PaymentResult nextResult = new PaymentResult.Authorized("auth-1");
    PaymentRequest lastRequest;
    int calls;

    @Override
    public PaymentResult authorize(PaymentRequest request) {
        calls++;
        lastRequest = request;
        return nextResult;
    }
}
~~~

~~~java
import com.acme.learning.application.port.out.OrderRepository;
import com.acme.learning.domain.order.Order;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    InMemoryOrderRepository(Order... initialOrders) {
        for (Order order : initialOrders) orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(String orderId) {
        return Optional.ofNullable(orders.get(orderId));
    }

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }
}
~~~

~~~java
import com.acme.learning.application.model.CheckoutCommand;
import com.acme.learning.application.model.CheckoutResult;
import com.acme.learning.application.model.PaymentResult;
import com.acme.learning.application.port.out.OrderRepository;
import com.acme.learning.application.port.out.PaymentAuthorizationPort;
import com.acme.learning.application.usecase.CheckoutInteractor;
import com.acme.learning.domain.order.Order;
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CheckoutInteractorTest {
    @Test
    void successfulAuthorizationMarksOrderPaid() {
        var order = new Order("order-1", 2500, "VND");
        var orders = new InMemoryOrderRepository(order);
        var payments = new FakePaymentAuthorization();
        var useCase = new CheckoutInteractor(orders, payments);

        var result = useCase.execute(
                new CheckoutCommand("order-1", "checkout-order-1"));

        assertEquals(new CheckoutResult.Paid("auth-1"), result);
        assertTrue(order.isPaid());
        assertEquals(1, payments.calls);
        assertEquals(2500, payments.lastRequest.amountMinor());
        assertEquals("checkout-order-1", payments.lastRequest.idempotencyKey());
    }

    @Test
    void declinedPaymentDoesNotMarkOrderPaid() {
        var order = new Order("order-2", 2500, "VND");
        var orders = new InMemoryOrderRepository(order);
        var payments = new FakePaymentAuthorization();
        payments.nextResult =
                new PaymentResult.Declined("INSUFFICIENT_FUNDS");

        var result = new CheckoutInteractor(orders, payments).execute(
                new CheckoutCommand("order-2", "checkout-order-2"));

        assertEquals(
                new CheckoutResult.PaymentDeclined("INSUFFICIENT_FUNDS"), result);
        assertFalse(order.isPaid());
    }

    @Test
    void alreadyPaidOrderDoesNotCallPaymentPortAgain() {
        var order = new Order("order-3", 2500, "VND");
        order.markPaid("auth-existing");
        var payments = new FakePaymentAuthorization();

        var result = new CheckoutInteractor(
                new InMemoryOrderRepository(order), payments).execute(
                new CheckoutCommand("order-3", "checkout-order-3"));

        assertInstanceOf(CheckoutResult.AlreadyPaid.class, result);
        assertEquals(0, payments.calls);
    }
}
~~~

InMemoryOrderRepository là fake repository giữ Order theo ID; trong test thật có thể dùng map và trả cùng aggregate reference. Các test tập trung vào kết quả, trạng thái đơn và việc không gọi cổng thanh toán khi đơn đã trả tiền. Không cần kiểm tra Use Case gọi một helper private nào.

## 7. Port cũng có chi phí: kiểm tra adapter riêng

Fake port giúp test Use Case, nhưng không chứng minh adapter map API provider đúng. Mỗi adapter cần test riêng cho:

- Mapping amount, currency và idempotency key.
- Mapping trạng thái provider sang result trung lập.
- Mapping decline code theo contract.
- Timeout sau khi gửi không bị hiểu nhầm là decline.
- Không để response hoặc exception SDK thoát ra ngoài adapter.

Có thể dùng contract test chung cho các adapter:

~~~java
import com.acme.learning.application.model.PaymentRequest;
import com.acme.learning.application.model.PaymentResult;
import com.acme.learning.application.port.out.PaymentAuthorizationPort;
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

abstract class PaymentAuthorizationContractTest {
    protected abstract PaymentAuthorizationPort gateway();
    protected abstract int successfulAuthorizationsFor(String idempotencyKey);

    @Test
    void mapsApprovedPaymentToAuthorized() {
        var result = gateway().authorize(
                new PaymentRequest("order-1", 2500, "VND", "key-1"));

        assertInstanceOf(PaymentResult.Authorized.class, result);
    }

    @Test
    void repeatedRequestUsesSameIdempotencyIdentity() {
        var request = new PaymentRequest(
                "order-1", 2500, "VND", "stable-key-1");

        var first = gateway().authorize(request);
        var second = gateway().authorize(request);

        assertEquals(first, second);
        assertEquals(1, successfulAuthorizationsFor("stable-key-1"));
    }
}
~~~

Mỗi adapter cung cấp fixture/provider sandbox riêng. Test contract chạy với fake SDK để xác minh mapping và có thể bổ sung sandbox integration test để kiểm tra semantics thật. Fake không chứng minh provider thật hoạt động như mô phỏng.

Đây là một phần chi phí của port: khi có nhiều implementation, phải giữ contract test và mapping tương thích. Lợi ích là mọi adapter được đánh giá trên cùng hành vi mà Application cần.

## 8. Trường hợp không cần thêm port

Không phải mọi class đều cần interface. Ví dụ một policy thuần, ổn định, chỉ được dùng trong Domain và không đại diện boundary bên ngoài:

~~~java
// domain/pricing/StandardTaxCalculator.java
package com.acme.learning.domain.pricing;

import java.math.BigDecimal;

public final class StandardTaxCalculator {
    public BigDecimal calculate(BigDecimal net, BigDecimal rate) {
        return net.multiply(rate);
    }
}
~~~

Nếu chỉ có một quy tắc tính thuế ổn định, không cần thay thế implementation, không có dependency hạ tầng và có thể test trực tiếp, thêm TaxCalculator interface cùng DefaultTaxCalculator có thể chỉ tạo thêm một lớp indirection.

Khi chính sách thuế thay đổi theo quốc gia, tenant hoặc hợp đồng, abstraction có thể trở nên hữu ích. Khi đó hãy đặt contract theo capability nghiệp vụ, ví dụ TaxPolicy, và chọn implementation bằng cấu hình hoặc Domain composition phù hợp. Đừng tạo abstraction chỉ vì “sau này có thể cần”.

## 9. Những dấu hiệu port đang quá nhỏ, quá lớn hoặc sai quyền sở hữu

| Thiết kế | Dấu hiệu | Điều chỉnh |
| --- | --- | --- |
| Interface cho từng class nội bộ | Một implementation ổn định, không có boundary | Dùng class trực tiếp |
| Port phản chiếu SDK | Method/DTO/exception mang tên vendor | Thiết kế lại theo capability nghiệp vụ |
| Generic port quá rộng | Repository<T> có hàng chục method cho mọi aggregate | Tạo port cụ thể theo nhu cầu Use Case |
| Port quá nhỏ | Mỗi field thành một method gọi riêng, nhiều round trip | Gom thành operation có ý nghĩa |
| Port quá lớn | Một interface gom payment, refund, report, customer | Tách theo interface segregation/capability |
| Adapter không có mapping | Interface chỉ chuyển tiếp nguyên xi API ngoài | Xem lại có thật sự cần boundary không |
| Port nằm ở package hạ tầng | Application phải import adapter để dùng contract | Đưa port về phía trong sở hữu |

Port không cần bao phủ mọi tính năng provider. Chỉ đưa vào contract capability mà Use Case hiện tại cần. Khi nhu cầu mới xuất hiện, mở rộng có chủ đích hoặc thêm port riêng; tránh biến một interface thành facade của toàn bộ hệ thống ngoài.

## 10. Đánh giá chi phí vòng đời

Chi phí không dừng ở việc viết một interface. Hãy tính cả:

- **Thiết kế contract:** đặt tên capability, model, error semantics và compatibility.
- **Mapping:** chuyển request/response, enum, money, pagination hoặc identity.
- **Wiring:** cấu hình implementation trong Composition Root.
- **Kiểm thử:** fake cho Use Case, contract tests cho adapter và integration tests cho provider.
- **Debugging:** lần theo call qua thêm một lớp indirection.
- **Bảo trì:** cập nhật contract khi Use Case thật sự cần capability mới.

Lợi ích tương ứng gồm cô lập vendor/framework, test chính sách nhanh, thay implementation ở một boundary, kiểm soát timeout/retry/error mapping và giữ Domain/Application ổn định. Nếu lợi ích không rõ hoặc chỉ là giả định mơ hồ, bắt đầu bằng class trực tiếp có thể hợp lý hơn. Có thể trích port khi xuất hiện một lý do thay đổi thực tế.

## 11. Quy trình quyết định có tạo port hay không

1. Xác định Use Case cần capability nào, không bắt đầu từ API của framework.
2. Xác định dependency nằm ngoài boundary nào: database, provider, broker, filesystem hay actor interface.
3. Ước lượng tác động nếu thay dependency: bao nhiêu class lõi phải sửa, test nào cần hạ tầng thật, failure semantics nào bị lặp lại.
4. Xác định hợp đồng nhỏ nhất đủ cho Use Case hiện tại.
5. Đặt port ở layer phía trong sở hữu nhu cầu đó.
6. Đặt mapping và implementation ở adapter; wiring ở Composition Root.
7. Viết test Use Case bằng fake và test adapter bằng contract/integration tests.
8. Đánh giá lại nếu interface chỉ chuyển tiếp, không còn tạo boundary hữu ích.

Một port nên có lý do tồn tại có thể nói thành câu: “Application cần authorize payment nhưng không nên phụ thuộc provider cụ thể”; hoặc “Use Case cần lưu Order nhưng không nên biết ORM”. Nếu chỉ nói “để code clean hơn”, lý do chưa đủ cụ thể.

## 12. Checklist review

- [ ] Port diễn đạt capability mà phía trong thực sự cần.
- [ ] Port được định nghĩa ở layer phía trong sở hữu contract.
- [ ] Không lộ SDK, HTTP, ORM, broker hoặc vendor exception.
- [ ] Model và error semantics đủ nhỏ, rõ ràng.
- [ ] Adapter thực hiện mapping và xử lý failure mode.
- [ ] Composition Root chịu trách nhiệm chọn implementation.
- [ ] Use Case có thể test bằng fake mà không khởi động hạ tầng.
- [ ] Adapter có contract/integration tests tương ứng.
- [ ] Không tạo interface chỉ để bọc một class ổn định.
- [ ] Không tạo generic port hoặc abstraction quá rộng khi chưa có nhu cầu.
- [ ] Chi phí mapping, wiring, test và debugging được cân nhắc cùng lợi ích thay thế.

## 13. Tổng kết

Port đáng tạo khi nó bảo vệ một boundary có ý nghĩa: dependency biến động, side effect cần cô lập, contract cần ổn định hoặc test cần thay thế hạ tầng. Nó không tự động làm thiết kế tốt hơn chỉ vì code có thêm interface.

- Đặt port ở phía trong sở hữu nhu cầu; adapter ở ngoài hiện thực.
- Thiết kế theo capability nghiệp vụ, không sao chép API vendor.
- Dùng fake để kiểm tra chính sách Use Case và contract tests để kiểm tra adapter.
- Tính cả chi phí mapping, wiring, bảo trì và indirection.
- Với class nội bộ ổn định, không có boundary, dùng class trực tiếp thường đơn giản hơn.
- Tạo abstraction khi có lý do cụ thể; mở rộng khi nhu cầu thực tế xuất hiện.

Câu hỏi review cuối cùng: **“Nếu bỏ interface này, một thay đổi provider/framework có làm rò dependency vào Domain/Application hoặc khiến test phải khởi động hạ tầng thật không?”** Nếu không, port có thể chưa mang lại đủ giá trị so với chi phí mà nó tạo ra.
