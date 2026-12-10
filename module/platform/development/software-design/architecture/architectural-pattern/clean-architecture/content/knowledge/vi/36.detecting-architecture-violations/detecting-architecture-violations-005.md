# Mapper chứa quyết định nghiệp vụ và adapter gọi chéo bỏ qua use case

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận ra mapper đã vượt khỏi nhiệm vụ chuyển đổi dữ liệu và đang quyết định nghiệp vụ.
- Phân biệt kiểm tra cấu trúc dữ liệu ở adapter với invariant và policy thuộc domain/application.
- Phát hiện inbound hoặc outbound adapter gọi trực tiếp adapter khác, khiến luồng đi vòng qua use case.
- Tái cấu trúc bằng input port, output port và domain policy để giữ đúng chiều phụ thuộc.
- Viết unit test cho policy/use case và architecture test để ngăn vi phạm quay lại.

Trong Clean Architecture, mapper và adapter là chi tiết ở rìa. Mapper chuyển biểu diễn dữ liệu giữa hai mô hình; adapter chuyển giao thức hoặc công nghệ thành port mà application hiểu. Quyết định như có được giảm giá, có đủ hạn mức hay đơn hàng được xác nhận hay chưa thuộc domain/application. Khi mapper tự quyết định trạng thái hoặc adapter gọi chéo adapter khác, chính sách bị phân tán và use case mất vai trò điều phối.

## 1. Mapper nên làm gì?

Mapper chuyển dữ liệu từ một representation sang representation khác. Ví dụ:

- Request DTO thành command của use case.
- Entity persistence thành domain object và ngược lại.
- Response của provider thành kiểu dữ liệu application.
- Enum, ngày giờ, tiền tệ hoặc ID từ định dạng ngoài sang kiểu nội bộ.

Mapper có thể thực hiện chuyển đổi cơ học, chuẩn hóa định dạng và từ chối dữ liệu không thể biểu diễn theo hợp đồng. Mapper không nên quyết định kết quả nghiệp vụ dựa trên vai trò người dùng, hạn mức, trạng thái đơn, tồn kho, chính sách giá hoặc điều kiện khuyến mãi.

Phân biệt hai nhóm kiểm tra:

| Loại kiểm tra | Ví dụ | Nơi phù hợp |
|---|---|---|
| Cấu trúc/giao thức | Thiếu trường bắt buộc, ngày sai định dạng, enum provider không nhận diện | Inbound/outbound adapter và mapper |
| Invariant của giá trị | Số lượng phải dương, tiền không âm, ID không rỗng | Domain value object/entity |
| Chính sách nghiệp vụ | Khách hàng có được giảm giá, đơn có đủ điều kiện xác nhận, hạn mức có đủ | Domain policy hoặc use case |
| Điều phối | Chỉ giữ hàng sau khi kiểm tra đơn; chỉ thu tiền khi reservation thành công | Use case |

Mapper có thể gọi constructor của value object để tạo kiểu hợp lệ. Điều đó không biến mapper thành nơi sở hữu policy. Invariant vẫn được định nghĩa và bảo vệ bởi domain type.

## 2. Dấu hiệu mapper đang chứa business logic

Ví dụ mapper sai: khi đổi request thành entity, mapper tự quyết định giảm giá và trạng thái đơn:

~~~java
package com.acme.shop.order.adapter.in.web;

import com.acme.shop.order.domain.Order;
import com.acme.shop.order.domain.Money;
import java.util.Set;

final class OrderMapper {
    Order toDomain(CreateOrderRequest request, Set<String> roles) {
        var order = Order.create(request.customerId(), request.lines());

        if (roles.contains("VIP")) {
            order.applyDiscount(Money.vnd(100_000));
        }

        if (order.subtotal().isGreaterThan(Money.vnd(1_000_000))) {
            order.markApproved();
        }

        return order;
    }
}
~~~

Mapper này đang quyết định:

- Vai trò VIP có được hưởng giảm giá hay không.
- Ngưỡng tiền nào khiến đơn được duyệt.
- Trạng thái nào được gán cho aggregate.

Nếu chính sách VIP đổi theo phân khúc, thời gian hoặc chiến dịch, nhóm phải tìm mapper để sửa. Nếu đơn được tạo từ message, batch import hoặc CLI, các adapter khác có thể bỏ qua mapper này và áp dụng chính sách khác. Unit test mapper cũng vô tình trở thành nơi kiểm thử chính sách nghiệp vụ.

Mapper đúng chỉ chuyển request thành command:

~~~java
package com.acme.shop.order.adapter.in.web;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.PlaceOrderLine;
import com.acme.shop.order.domain.CustomerId;
import com.acme.shop.order.domain.ProductId;

final class PlaceOrderRequestMapper {
    PlaceOrderCommand toCommand(CreateOrderRequest request) {
        return new PlaceOrderCommand(
            new CustomerId(request.customerId()),
            request.lines().stream()
                .map(line -> new PlaceOrderLine(
                    new ProductId(line.productId()),
                    line.quantity()
                ))
                .toList()
        );
    }
}
~~~

Ở đây mapper chỉ đổi cấu trúc và kiểu dữ liệu. CustomerId, ProductId và PlaceOrderLine tự bảo vệ invariant của chúng, chẳng hạn ID không rỗng và quantity phải dương. Nếu request thiếu field hoặc sai cú pháp, inbound adapter có thể trả HTTP 400 trước khi gọi use case.

Use case nhận command và áp dụng policy:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.order.application.port.out.DiscountPolicy;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.Order;
import com.acme.shop.shared.application.context.ActorContext;

public final class PlaceOrderService implements PlaceOrderUseCase {
    private final DiscountPolicy discounts;
    private final OrderRepository orders;

    public PlaceOrderService(
        DiscountPolicy discounts,
        OrderRepository orders
    ) {
        this.discounts = discounts;
        this.orders = orders;
    }

    @Override
    public OrderId execute(PlaceOrderCommand command, ActorContext actor) {
        Order order = Order.create(command.customerId(), command.lines());

        var discount = discounts.discountFor(
            actor.actorId(), actor.tenantId(), order.subtotal()
        );
        order.applyDiscount(discount);

        orders.save(order);
        return order.id();
    }
}
~~~

Trong ví dụ, DiscountPolicy là output port nếu chính sách cần tra cứu dữ liệu hoặc được cấu hình bên ngoài; nếu quy tắc hoàn toàn thuần domain, có thể là domain service không cần port. Dù được triển khai theo cách nào, quyết định áp dụng giảm giá phải được use case/domain gọi một cách tường minh, không bị giấu trong mapper.

Các hợp đồng application tối thiểu được dùng trong ví dụ:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.Money;
import com.acme.shop.shared.domain.ActorId;
import com.acme.shop.shared.domain.TenantId;

public interface DiscountPolicy {
    Money discountFor(ActorId actorId, TenantId tenantId, Money subtotal);
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.Order;
import com.acme.shop.order.domain.OrderId;
import java.util.Optional;

public interface OrderRepository {
    void save(Order order);
    Optional<Order> findPending(OrderId orderId);
}
~~~

~~~java
package com.acme.shop.order.application.port.in;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.shared.application.context.ActorContext;

public interface PlaceOrderUseCase {
    OrderId execute(PlaceOrderCommand command, ActorContext actor);
}
~~~

Command và từng dòng lệnh là kiểu application, không phải request DTO của HTTP:

~~~java
package com.acme.shop.order.application;

import com.acme.shop.order.domain.CustomerId;
import java.util.List;

public record PlaceOrderCommand(
    CustomerId customerId,
    List<PlaceOrderLine> lines
) {}
~~~

~~~java
package com.acme.shop.order.application;

import com.acme.shop.order.domain.ProductId;

public record PlaceOrderLine(ProductId productId, int quantity) {
    public PlaceOrderLine {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
~~~

~~~java
package com.acme.shop.order.application.port.in;

import com.acme.shop.order.application.ChargeOrderCommand;

public interface ChargeOrderUseCase {
    void execute(ChargeOrderCommand command);
}
~~~

~~~java
package com.acme.shop.order.application;

import com.acme.shop.order.domain.OrderId;

public record ChargeOrderCommand(OrderId orderId) {}
~~~

## 3. Mapper persistence cũng không được quyết định trạng thái

Vi phạm không chỉ xảy ra ở request mapper. Persistence mapper cũng có thể biến dữ liệu thành quyết định:

~~~java
// Không nên: trạng thái được suy ra bằng quy tắc nghiệp vụ trong mapper.
Order toDomain(OrderRow row) {
    Order order = Order.restore(row.id(), row.lines());

    if (row.paymentStatus().equals("CAPTURED")
            && row.stockReserved()) {
        order.confirm();
    }

    return order;
}
~~~

Mapper đang quyết định rằng payment captured cộng với stock reserved đủ điều kiện xác nhận đơn. Đây là chính sách chuyển trạng thái; nó có thể bỏ qua các điều kiện khác như fraud review, cancellation hoặc version của aggregate.

Mapper chỉ nên ánh xạ trạng thái đã lưu sang kiểu domain:

~~~java
OrderStatus toDomainStatus(String storedStatus) {
    try {
        return OrderStatus.valueOf(storedStatus);
    } catch (IllegalArgumentException exception) {
        throw new PersistenceMappingException(
            "Unknown persisted order status", exception
        );
    }
}
~~~

Sau đó repository khôi phục aggregate bằng trạng thái đã được lưu. Quy tắc chuyển từ PENDING_PAYMENT sang CONFIRMED thuộc method/domain transition hoặc use case tương ứng. Nếu trạng thái persisted không hợp lệ, adapter báo lỗi mapping thay vì tự chọn một trạng thái nghiệp vụ khác.

## 4. Adapter gọi chéo là gì và vì sao nguy hiểm?

Adapter là cầu nối giữa một boundary và công nghệ bên ngoài:

- Inbound adapter nhận HTTP, message, CLI hoặc UI input rồi gọi input port.
- Outbound adapter triển khai output port bằng database, HTTP client, filesystem hoặc message broker.

Adapter không nên điều phối nghiệp vụ bằng cách gọi trực tiếp adapter khác. Ví dụ sai:

~~~java
package com.acme.shop.order.adapter.out.payment;

import com.acme.shop.order.adapter.out.customer.CustomerJpaAdapter;
import com.acme.shop.order.application.CreditLimitExceeded;
import com.acme.shop.order.application.port.out.PaymentPort;
import com.acme.shop.order.domain.CustomerId;
import com.acme.shop.order.domain.Money;
import com.acme.shop.order.domain.OrderId;
import com.vendor.payment.VendorPaymentClient;

final class HttpPaymentAdapter implements PaymentPort {
    private final CustomerJpaAdapter customers;
    private final VendorPaymentClient paymentClient;

    HttpPaymentAdapter(
        CustomerJpaAdapter customers,
        VendorPaymentClient paymentClient
    ) {
        this.customers = customers;
        this.paymentClient = paymentClient;
    }

    @Override
    public void charge(OrderId orderId, CustomerId customerId, Money amount) {
        Money available = customers.availableCredit(customerId);
        if (amount.isGreaterThan(available)) {
            throw new CreditLimitExceeded();
        }

        paymentClient.charge(
            orderId.value(), customerId.value(), amount.amount()
        );
    }
}
~~~

HttpPaymentAdapter đang gọi CustomerJpaAdapter trực tiếp. Điều này tạo ra các vấn đề:

- Payment adapter biết cách lấy customer bằng JPA và phụ thuộc vào một adapter cụ thể.
- Quy tắc hạn mức bị đặt trong adapter thanh toán, khó tái sử dụng cho luồng khác.
- Use case không thể hiện rõ các bước đọc hạn mức và thu tiền.
- Test payment adapter phải dựng cả persistence adapter, làm test chậm và dễ vỡ.
- Thay database hoặc thay luồng kiểm tra hạn mức có thể buộc sửa payment adapter.

Một biến thể khác là controller gọi trực tiếp OrderJpaAdapter.save() và HttpPaymentAdapter.charge() thay vì gọi PlaceOrderUseCase. Khi đó controller tự điều phối nghiệp vụ và có thể bỏ qua validation, transaction boundary hoặc policy của use case.

## 5. Đưa điều phối trở lại use case

Use case nên phụ thuộc vào các output port cần thiết và điều phối thứ tự gọi:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.CustomerId;
import com.acme.shop.order.domain.Money;

public interface CustomerCreditPort {
    Money availableCredit(CustomerId customerId);
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.CustomerId;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.Money;

public interface PaymentPort {
    void charge(OrderId orderId, CustomerId customerId, Money amount);
}
~~~

Use case kiểm tra policy rồi gọi payment port:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.ChargeOrderCommand;
import com.acme.shop.order.application.CreditLimitExceeded;
import com.acme.shop.order.application.OrderNotFound;
import com.acme.shop.order.application.port.out.CustomerCreditPort;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.application.port.out.PaymentPort;
import com.acme.shop.order.application.port.in.ChargeOrderUseCase;
import com.acme.shop.order.domain.Money;
import com.acme.shop.order.domain.Order;

public final class ChargeOrderService implements ChargeOrderUseCase {
    private final CustomerCreditPort credit;
    private final PaymentPort payments;
    private final OrderRepository orders;

    public ChargeOrderService(
        CustomerCreditPort credit,
        PaymentPort payments,
        OrderRepository orders
    ) {
        this.credit = credit;
        this.payments = payments;
        this.orders = orders;
    }

    @Override
    public void execute(ChargeOrderCommand command) {
        Order order = orders.findPending(command.orderId())
            .orElseThrow(OrderNotFound::new);

        Money available = credit.availableCredit(order.customerId());
        if (order.total().isGreaterThan(available)) {
            throw new CreditLimitExceeded();
        }

        payments.charge(order.id(), order.customerId(), order.total());
        order.markPaid();
        orders.save(order);
    }
}
~~~

Mỗi adapter chỉ triển khai port của nó:

~~~java
package com.acme.shop.order.adapter.out.customer;

import com.acme.shop.order.application.port.out.CustomerCreditPort;
import com.acme.shop.order.domain.CustomerId;
import com.acme.shop.order.domain.Money;
import java.util.Currency;

public final class CustomerJpaAdapter implements CustomerCreditPort {
    private final CustomerJpaRepository repository;

    public CustomerJpaAdapter(CustomerJpaRepository repository) {
        this.repository = repository;
    }

    @Override
    public Money availableCredit(CustomerId customerId) {
        CustomerRow row = repository.findById(customerId.value())
            .orElseThrow(CustomerRecordNotFound::new);
        return new Money(
            row.availableCredit(), Currency.getInstance("VND")
        );
    }
}
~~~

~~~java
package com.acme.shop.order.adapter.out.payment;

import com.acme.shop.order.application.port.out.PaymentPort;
import com.acme.shop.order.domain.CustomerId;
import com.acme.shop.order.domain.Money;
import com.acme.shop.order.domain.OrderId;
import com.vendor.payment.VendorPaymentClient;

final class HttpPaymentAdapter implements PaymentPort {
    private final VendorPaymentClient client;

    HttpPaymentAdapter(VendorPaymentClient client) {
        this.client = client;
    }

    @Override
    public void charge(OrderId orderId, CustomerId customerId, Money amount) {
        client.charge(orderId.value(), customerId.value(), amount.amount());
    }
}
~~~

Inbound controller chỉ gọi input port:

~~~java
package com.acme.shop.order.adapter.in.web;

import com.acme.shop.order.application.ChargeOrderCommand;
import com.acme.shop.order.application.port.in.ChargeOrderUseCase;
import com.acme.shop.order.domain.OrderId;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
final class ChargeOrderController {
    private final ChargeOrderUseCase chargeOrder;

    ChargeOrderController(ChargeOrderUseCase chargeOrder) {
        this.chargeOrder = chargeOrder;
    }

@PostMapping("/orders/{id}/charge")
void charge(@PathVariable String id) {
    chargeOrder.execute(new ChargeOrderCommand(new OrderId(id)));
}
}
~~~

Dependency đi từ adapter vào application port. Use case điều phối các port; adapter không cần biết adapter nào khác tồn tại. Nếu luồng có nhiều side effect hoặc cần bù trừ, use case/saga điều phối chúng và xác định trạng thái phục hồi.

Ví dụ use case trên tập trung vào dependency và thứ tự điều phối. Trong luồng thu tiền thực tế, việc charge thành công rồi lưu database thất bại cần idempotency, compensation hoặc durable workflow; transaction cục bộ không tự rollback được side effect của payment provider.

## 6. Khi nào được chia sẻ code giữa các adapter?

Không phải mọi dependency dùng chung đều là adapter gọi chéo. Có thể chia sẻ:

- HTTP client được cấu hình chung, serializer hoặc clock.
- DTO/primitive helper thuần kỹ thuật trong package infrastructure dùng chung.
- Logging, telemetry, retry policy hoặc credential provider có boundary rõ.
- Thư viện SDK dùng chung do composition root cấu hình.

Điểm phân biệt là shared technical component không được tự gọi use case khác hoặc sở hữu quyết định nghiệp vụ. Tránh đặt một adapter trong package adapter khác rồi dùng nó như service nội bộ. Nếu hai adapter cần cùng một khả năng nghiệp vụ, hãy để use case gọi một output port phù hợp hoặc trích domain/application service dùng chung.

## 7. Kiểm thử mapper và policy riêng biệt

Mapper test kiểm tra phép chuyển đổi, không kiểm tra discount policy:

~~~java
@Test
void mapsRequestFieldsToCommandWithoutApplyingDiscount() {
    var request = new CreateOrderRequest(
        "customer-7",
        List.of(new CreateOrderLineRequest("product-3", 2))
    );

    var command = mapper.toCommand(request);

    assertEquals(new CustomerId("customer-7"), command.customerId());
    assertEquals(new ProductId("product-3"),
        command.lines().get(0).productId());
    assertEquals(2, command.lines().get(0).quantity());
}
~~~

Policy test kiểm tra quy tắc giảm giá ở domain/application:

~~~java
@Test
void vipDiscountIsCalculatedByPolicy() {
    var actorId = new ActorId("user-42");
    var subtotal = Money.vnd(1_000_000);

    var discount = policy.discountFor(
        actorId, new TenantId("tenant-7"), subtotal
    );

    assertEquals(Money.vnd(100_000), discount);
}
~~~

Use case test xác minh payment không được gọi khi hạn mức không đủ:

~~~java
@Test
void rejectsChargeBeforeCallingPaymentWhenCreditIsInsufficient() {
    when(orders.findPending(ORDER_ID)).thenReturn(Optional.of(order));
    when(credit.availableCredit(order.customerId()))
        .thenReturn(Money.vnd(50_000));

    assertThrows(
        CreditLimitExceeded.class,
        () -> service.execute(new ChargeOrderCommand(ORDER_ID))
    );

    verifyNoInteractions(payments);
    verify(orders, never()).save(any());
}
~~~

Các method test dưới đây là phần trích từ test class. Fixture tạo request/order hợp lệ; mapper, policy và service được khởi tạo trong test setup; các test use case dùng mock cho repository và port.

Test adapter kiểm tra từng adapter chỉ ánh xạ đúng hợp đồng của port; không cần kéo adapter khác vào test. Nếu adapter có shared HTTP client, fake hoặc mock client đó ở ranh giới kỹ thuật.

## 8. Dùng architecture test để ngăn dependency sai

Unit test chứng minh hành vi; architecture test kiểm tra quy tắc phụ thuộc của package trên toàn codebase. Với ArchUnit, có thể cấm inbound adapter phụ thuộc outbound adapter và cấm các outbound adapter phụ thuộc trực tiếp lẫn nhau:

~~~java
package com.acme.shop.architecture;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

class AdapterBoundaryTest {
    private final JavaClasses classes = new ClassFileImporter()
        .importPackages("com.acme.shop");

    @Test
    void inboundAdaptersMustNotCallOutboundAdapters() {
        ArchRule rule = noClasses()
            .that().resideInAPackage("..adapter.in..")
            .should().dependOnClassesThat()
            .resideInAPackage("..adapter.out..");

        rule.check(classes);
    }

    @Test
    void outboundAdaptersMustNotDependOnOtherOutboundAdapters() {
        slices()
            .matching("com.acme.shop.order.adapter.out.(*)..")
            .should().notDependOnEachOther()
            .check(classes);
    }

    @Test
    void applicationMustNotDependOnAdapters() {
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAPackage("..adapter..")
            .check(classes);
    }
}
~~~

Quy tắc slice giả định mỗi adapter có package con riêng ngay dưới adapter.out. Một adapter không được phụ thuộc adapter khác; helper kỹ thuật dùng chung nên đặt ở package infrastructure riêng ngoài adapter.out hoặc được loại trừ có chủ đích khỏi rule.

Với mapper, không thể chỉ dựa vào tên class để xác định có business logic hay không. Dùng review và unit test để kiểm tra mapper không gọi repository, gateway, clock hoặc policy. Nếu cần enforce, đặt mapper ở package adapter.mapping và dùng ArchUnit cấm mapper phụ thuộc service/port implementation; mapper chỉ được tham chiếu DTO và model cần chuyển đổi.

## 9. Dấu hiệu cần điều tra trong code review

| Dấu hiệu | Nguy cơ | Hướng xử lý |
|---|---|---|
| Mapper gọi repository hoặc gateway | Mapping đang truy cập trạng thái và quyết định nghiệp vụ | Đưa truy vấn vào output port, quyết định vào use case/domain |
| Mapper tự gán trạng thái APPROVED/CONFIRMED | Quy tắc chuyển trạng thái bị ẩn | Gọi domain method/policy từ use case |
| Mapper kiểm tra role để áp dụng discount | Policy phân tán theo từng adapter | Đưa actor và policy vào application/domain |
| Controller gọi JPA/HTTP adapter trực tiếp | Bỏ qua input port và use case | Controller chỉ gọi input port |
| Outbound adapter gọi adapter database khác | Coupling giữa công nghệ và điều phối ẩn | Use case gọi hai output port |
| Test một adapter phải mock adapter khác | Boundary bị xuyên thủng | Mock SDK/client hoặc port tại đúng ranh giới |
| Cùng policy được lặp trong nhiều mapper | Mỗi luồng có thể cho kết quả khác nhau | Tạo một policy có chủ sở hữu rõ |

## 10. Checklist review

- [ ] Mapper chỉ chuyển đổi cấu trúc, kiểu dữ liệu và biểu diễn.
- [ ] Mapper không truy vấn database/gateway hoặc gọi policy.
- [ ] Invariant nằm trong domain value object/entity.
- [ ] Quyết định nghiệp vụ nằm trong domain policy hoặc use case.
- [ ] Inbound adapter gọi input port, không gọi outbound adapter trực tiếp.
- [ ] Outbound adapter chỉ triển khai port và chuyển đổi giao thức.
- [ ] Adapter không phụ thuộc adapter cụ thể khác để điều phối nghiệp vụ.
- [ ] Use case điều phối nhiều output port theo thứ tự rõ ràng.
- [ ] Mapper, policy và use case có test riêng đúng trách nhiệm.
- [ ] Architecture test bảo vệ dependency rule ở cấp package.

## 11. Bài tập vận dụng

Một hệ thống tạo đơn hàng có OrderMapper tự áp dụng discount cho khách VIP và tự đánh dấu đơn APPROVED khi tổng tiền vượt ngưỡng. PaymentHttpAdapter gọi CustomerJpaAdapter để đọc hạn mức trước khi charge. REST controller gọi trực tiếp PaymentHttpAdapter và OrderJpaAdapter.

Hãy tái cấu trúc theo Clean Architecture.

Trong bài làm:

1. Liệt kê quyết định nghiệp vụ đang bị đặt sai trong mapper và adapter.
2. Viết lại mapper chỉ chuyển request DTO thành command.
3. Chuyển VIP discount và điều kiện duyệt đơn vào domain policy/use case.
4. Thiết kế CustomerCreditPort, PaymentPort và use case điều phối chúng.
5. Viết mapper test, policy test và use case test cho trường hợp hạn mức không đủ.
6. Viết ArchUnit rule cấm inbound adapter gọi outbound adapter và cấm outbound adapter phụ thuộc trực tiếp adapter khác.

Thiết kế tốt phải bảo đảm cùng một chính sách được áp dụng dù yêu cầu đến từ REST, message hay batch; adapter chỉ chuyển đổi giao thức và use case giữ vai trò điều phối nghiệp vụ.
