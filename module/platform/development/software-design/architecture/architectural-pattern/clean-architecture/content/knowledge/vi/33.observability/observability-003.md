# Truyền correlation ID và ngữ cảnh tác nhân mà không phụ thuộc kiểu của framework

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt correlation ID, trace ID, actor ID và idempotency key.
- Tạo ngữ cảnh request từ principal đã xác thực tại inbound adapter.
- Truyền correlation ID và actor context qua use case bằng kiểu dữ liệu độc lập framework.
- Đưa correlation ID sang HTTP gateway, message và log mà không đưa kiểu Spring, servlet hoặc SDK vào application.
- Kiểm thử việc giữ nguyên ngữ cảnh qua các boundary và tránh rò rỉ dữ liệu nhạy cảm.

Trong Clean Architecture, observability giúp lần theo một thao tác qua controller, use case, database, gateway và message consumer. Actor context cho biết hành động được thực hiện bởi danh tính nào; correlation ID liên kết các log và sự kiện thuộc cùng một nghiệp vụ. Hai thông tin này cần đi qua các boundary có chủ đích, nhưng application không cần biết framework nào đang vận chuyển chúng.

## 1. Phân biệt các loại định danh

Các ID sau có mục đích khác nhau và không nên dùng thay thế cho nhau:

| Giá trị | Trả lời câu hỏi | Phạm vi và vòng đời |
|---|---|---|
| Correlation ID | Những log/sự kiện nào thuộc cùng một thao tác nghiệp vụ? | Có thể giữ nguyên qua nhiều service và bước xử lý của một workflow |
| Trace ID | Những span nào thuộc cùng một distributed trace? | Do tracing system quản lý; trace mới có thể được tạo khi xử lý bất đồng bộ |
| Span ID | Đang quan sát bước cụ thể nào? | Một span trong trace |
| Actor ID | Ai khởi tạo hoặc thực hiện hành động? | Danh tính người dùng, service hoặc system actor đã được xác minh |
| Idempotency key | Những lần gửi nào là cùng một ý định ghi? | Ổn định qua retry của một thao tác có side effect |

Correlation ID không phải bằng chứng xác thực và không được dùng để phân quyền. Actor ID cũng không phải idempotency key. Ví dụ, cùng một người dùng có thể tạo nhiều đơn hàng; mỗi thao tác cần correlation ID và operation key riêng.

W3C Trace Context định nghĩa các header như traceparent để truyền tracing context. OpenTelemetry có thể tự động inject/extract context này tại HTTP client, server và message instrumentation. Correlation ID là metadata nghiệp vụ riêng, thường được lưu cùng log và message envelope. Không tự gán correlation ID vào trace ID nếu hệ thống cần phân biệt hai vòng đời.

## 2. Định nghĩa kiểu context độc lập framework

Đặt các kiểu context trong application layer. Chúng chỉ chứa dữ liệu cần thiết cho use case, không chứa HttpServletRequest, SecurityContext, Jwt, ServerWebExchange, request SDK hoặc token.

Ví dụ value object cho correlation ID:

~~~java
package com.acme.shop.shared.application.context;

public record CorrelationId(String value) {
    public CorrelationId {
        if (value == null || !value.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid correlation ID");
        }
    }
}
~~~

Actor context giữ danh tính đã xác minh và phạm vi tenant cần cho use case:

~~~java
package com.acme.shop.shared.application.context;

import com.acme.shop.shared.domain.ActorId;
import com.acme.shop.shared.domain.TenantId;
import java.util.Objects;

public record ActorContext(
    ActorId actorId,
    TenantId tenantId,
    ActorType type
) {
    public ActorContext {
        Objects.requireNonNull(actorId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(type);
    }

    public enum ActorType {
        USER, SERVICE, SYSTEM
    }
}
~~~

Request context kết hợp hai thông tin:

~~~java
package com.acme.shop.shared.application.context;

import java.util.Objects;

public record RequestContext(
    CorrelationId correlationId,
    ActorContext actor
) {
    public RequestContext {
        Objects.requireNonNull(correlationId);
        Objects.requireNonNull(actor);
    }
}
~~~

ActorId và TenantId là các kiểu định danh nội bộ thuộc domain; ví dụ này giả định chúng đã được định nghĩa trong shared domain. Với use case công khai cho phép anonymous, hãy dùng một kiểu context riêng hoặc actor tùy chọn theo hợp đồng rõ ràng. Không tạo một user giả để lấp chỗ trống.

Actor context là dữ liệu provenance và ngữ cảnh đầu vào. Nó không tự chứng minh người gọi có quyền trên tài nguyên. Use case vẫn phải gọi authorization policy phù hợp khi quyết định cho phép hành động.

## 3. Tạo context ở inbound adapter

Inbound adapter là nơi biết framework xác thực và giao thức HTTP. Adapter lấy actor từ principal đã được xác minh, lấy hoặc tạo correlation ID, rồi ánh xạ sang RequestContext.

Ví dụ factory cho REST API dùng Spring Security Resource Server:

~~~java
package com.acme.shop.order.adapter.in.web;

import com.acme.shop.shared.application.context.*;
import com.acme.shop.shared.domain.ActorId;
import com.acme.shop.shared.domain.TenantId;
import java.util.UUID;
import org.springframework.security.oauth2.jwt.Jwt;

final class WebRequestContextFactory {
    RequestContext create(Jwt verifiedPrincipal, String correlationHeader) {
        String subject = verifiedPrincipal.getSubject();
        String tenant = verifiedPrincipal.getClaimAsString("tenant_id");

        if (subject == null || subject.isBlank()
                || tenant == null || tenant.isBlank()) {
            throw new InvalidPrincipalException();
        }

        CorrelationId correlationId =
            correlationHeader == null || correlationHeader.isBlank()
                ? new CorrelationId(UUID.randomUUID().toString())
                : new CorrelationId(correlationHeader);

        ActorContext actor = new ActorContext(
            new ActorId(subject),
            new TenantId(tenant),
            ActorContext.ActorType.USER
        );

        return new RequestContext(correlationId, actor);
    }
}
~~~

Adapter ánh xạ principal thiếu claim thành lỗi riêng của giao thức, không đưa exception của Spring vào application:

~~~java
package com.acme.shop.order.adapter.in.web;

final class InvalidPrincipalException extends RuntimeException {
    InvalidPrincipalException() {
        super("Verified principal is missing required claims");
    }
}
~~~

verifiedPrincipal phải là principal do resource server đã xác minh chữ ký, issuer, audience và thời hạn token. Factory chỉ ánh xạ claim đã được xác minh; nó không tự giải mã payload rồi tin dữ liệu. Header correlation do client gửi là dữ liệu không đáng tin: constructor giới hạn độ dài và ký tự cho phép. Header sai định dạng có thể được adapter ánh xạ thành HTTP 400. Nếu header vắng mặt, adapter tạo ID mới.

Nếu người dùng có thể chọn tenant hoạt động, claim tenant chưa đủ để chứng minh họ còn là thành viên của tenant đó. Adapter hoặc use case phải kiểm tra membership theo chính sách hiện hành trước khi thực hiện hành động. Không nhận tenant ID từ body rồi ghi trực tiếp vào ActorContext.

Controller chỉ chuyển kiểu application qua input port:

~~~java
@PostMapping("/orders/{id}/confirm")
void confirm(
    @PathVariable String id,
    @AuthenticationPrincipal Jwt verifiedPrincipal,
    @RequestHeader(name = "X-Correlation-ID", required = false)
        String correlationHeader
) {
    RequestContext context =
        contextFactory.create(verifiedPrincipal, correlationHeader);

    confirmOrder.execute(
        new ConfirmOrderCommand(new OrderId(id)),
        context
    );
}
~~~

Jwt chỉ tồn tại ở adapter. Input port nhận RequestContext, vì vậy use case có thể được gọi từ REST, GraphQL, CLI hoặc message consumer mà không đổi chữ ký theo framework.

Hợp đồng input port chỉ dùng kiểu application:

~~~java
package com.acme.shop.order.application.port.in;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.shared.application.context.RequestContext;

public interface PlaceOrderUseCase {
    void execute(PlaceOrderCommand command, RequestContext context);
}
~~~

## 4. Truyền context qua use case và output port

Truyền context một cách tường minh ở ranh giới use case. Không giấu actor hoặc correlation ID trong static mutable field hay ThreadLocal tự viết.

Ví dụ, use case cần correlation ID cho gateway và actor metadata cho audit:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.Money;
import com.acme.shop.shared.application.context.CorrelationId;

public interface PaymentPort {
    void authorize(
        OrderId orderId,
        Money amount,
        CorrelationId correlationId
    );
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.OrderId;
import com.acme.shop.shared.domain.ActorId;
import com.acme.shop.shared.domain.TenantId;
import com.acme.shop.shared.application.context.CorrelationId;

public interface OrderAuditPort {
    void recordPlaced(
        OrderId orderId,
        ActorId actorId,
        TenantId tenantId,
        CorrelationId correlationId
    );
}
~~~

Use case điều phối các port bằng kiểu nội bộ:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.order.application.port.out.OrderAuditPort;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.application.port.out.PaymentPort;
import com.acme.shop.order.domain.Order;
import com.acme.shop.shared.application.context.RequestContext;

public final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;
    private final PaymentPort payments;
    private final OrderAuditPort audit;

    public PlaceOrderService(
        OrderRepository orders,
        PaymentPort payments,
        OrderAuditPort audit
    ) {
        this.orders = orders;
        this.payments = payments;
        this.audit = audit;
    }

    @Override
    public void execute(PlaceOrderCommand command, RequestContext context) {
        Order order = Order.create(command.customerId(), command.lines());

        payments.authorize(
            order.id(),
            order.total(),
            context.correlationId()
        );

        orders.save(order);

        audit.recordPlaced(
            order.id(),
            context.actor().actorId(),
            context.actor().tenantId(),
            context.correlationId()
        );
    }
}
~~~

Chỉ truyền phần context mà mỗi port thực sự cần. Payment gateway thường cần correlation ID để đối chiếu request; audit port cần actor và tenant để ghi nhận ai đã thực hiện hành động. Không gửi toàn bộ RequestContext cho mọi dependency nếu dependency đó không cần actor.

Nếu actor ảnh hưởng quyết định nghiệp vụ, use case dùng actor để gọi policy hoặc kiểm tra quyền. Nếu actor chỉ phục vụ audit, giữ nó ở application boundary và audit port. Không đưa correlation ID vào entity hoặc value object domain chỉ để phục vụ log; đó không phải dữ liệu nghiệp vụ của aggregate.

## 5. Chuyển correlation ID qua outbound adapter

Adapter HTTP chuyển correlation ID nội bộ thành header theo hợp đồng của hệ thống đích:

~~~java
package com.acme.shop.order.adapter.out.payment;

import com.acme.shop.order.application.port.out.PaymentPort;
import com.acme.shop.order.domain.Money;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.shared.application.context.CorrelationId;
import org.springframework.web.client.RestClient;

final class HttpPaymentAdapter implements PaymentPort {
    private final RestClient client;

    HttpPaymentAdapter(RestClient client) {
        this.client = client;
    }

    @Override
    public void authorize(
        OrderId orderId,
        Money amount,
        CorrelationId correlationId
    ) {
        client.post()
            .uri("/v1/authorizations")
            .header("X-Correlation-ID", correlationId.value())
            .body(new AuthorizeRequest(orderId.value(), amount.amount()))
            .retrieve()
            .toBodilessEntity();
    }
}
~~~

DTO gửi tới provider thuộc cùng package adapter:

~~~java
package com.acme.shop.order.adapter.out.payment;

import java.math.BigDecimal;

record AuthorizeRequest(String orderId, BigDecimal amount) {}
~~~

Tên header phải theo hợp đồng nội bộ giữa các service; không giả định mọi provider đều hỗ trợ X-Correlation-ID. Nếu provider không hỗ trợ, vẫn ghi correlation ID trong log/span phía adapter và lưu provider request ID khi có response.

Adapter test với WireMock nên xác minh header thật sự được gửi. Giả sử provider là WireMockServer đã khởi động và adapter đã được cấu hình base URL của server:

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import org.junit.jupiter.api.Test;

@Test
void forwardsCorrelationIdToPaymentProvider() {
    provider.stubFor(post(urlEqualTo("/v1/authorizations"))
        .willReturn(aResponse().withStatus(204)));
    var correlationId = new CorrelationId("corr-8f21");

    adapter.authorize(ORDER_ID, AMOUNT, correlationId);

    provider.verify(postRequestedFor(urlEqualTo("/v1/authorizations"))
        .withHeader("X-Correlation-ID", equalTo("corr-8f21")));
}
~~~

Không chuyển Jwt hoặc access token người dùng sang provider chỉ để giữ actor context. Nếu hệ thống đích cần danh tính người dùng, thiết kế cơ chế delegation/token exchange riêng và giới hạn audience, scope. Correlation ID không cấp quyền truy cập.

Với OpenTelemetry, để HTTP instrumentation inject traceparent và baggage đã được cho phép. Không tự sao chép chuỗi traceparent từ request vào mọi outbound call; instrumentation phải tạo quan hệ parent-child phù hợp và xử lý span lifecycle.

## 6. Giữ context qua message và tác vụ bất đồng bộ

Khi use case phát message, đưa correlation ID vào envelope hoặc metadata đã thống nhất:

~~~java
public record OrderPlacedEnvelope(
    OrderPlaced payload,
    String correlationId,
    String initiatedByActorId,
    String tenantId
) {}
~~~

Consumer đọc correlation ID từ envelope đã được kiểm tra nguồn phát, sau đó tạo context phù hợp cho use case của nó. Correlation ID được giữ nguyên để liên kết log xuyên workflow. Trace context có thể được inject/extract riêng qua message headers theo W3C Trace Context; consumer có thể bắt đầu span mới liên kết với trace trước.

initiatedByActorId là provenance để audit, không tự động trở thành danh tính đã xác thực của consumer. Consumer xác thực service identity của chính nó và áp dụng quyền của service đó. Chỉ dùng actor gốc để quyết định nghiệp vụ khi message contract, nguồn phát và tính toàn vẹn của metadata đã được tin cậy rõ ràng.

Với retry hoặc dead-letter queue:

- Giữ correlation ID của nghiệp vụ gốc để truy vết xuyên các lần thử.
- Tạo span mới cho mỗi lần xử lý hoặc retry; không tái sử dụng span ID cũ.
- Ghi attempt number và message ID như metadata riêng.
- Dùng idempotency key để ngăn side effect lặp; không dùng correlation ID thay cho key này.
- Không đặt actor ID hoặc tenant ID vào message nếu consumer không cần chúng.

Không phụ thuộc ThreadLocal để mang context qua executor, coroutine hoặc message listener. Context phải được truyền tường minh trong application contract; tracing context có thể được thư viện instrumentation truyền qua cơ chế context propagation được hỗ trợ.

## 7. Log, trace và metrics mà không lộ dữ liệu nhạy cảm

Một log sự kiện nghiệp vụ có cấu trúc có thể gồm:

~~~json
{
  "event": "order.placed",
  "correlation_id": "corr-8f21",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "actor_id": "user-42",
  "tenant_id": "tenant-7",
  "operation": "PlaceOrder",
  "outcome": "success"
}
~~~

Các giá trị trên chỉ là ví dụ. Ưu tiên logger structured logging để tránh nối chuỗi tùy tiện. Ghi correlation ID, actor ID đã được pseudonymize nếu cần, operation, kết quả và provider request ID. Không ghi access token, cookie, mật khẩu, dữ liệu thẻ, nội dung request nhạy cảm hoặc toàn bộ JWT.

Không dùng correlation ID, actor ID hoặc tenant ID làm label của metric vì chúng có cardinality rất cao. Dùng các chiều có giới hạn như operation, adapter, provider, outcome và status class. Correlation ID thuộc log/trace để điều tra một request cụ thể; metrics dùng để xem xu hướng và tỷ lệ.

## 8. Kiểm thử context propagation

### Unit test use case

Test xác minh context được truyền đúng tới port cần nó. Không cần Spring, servlet hoặc OpenTelemetry SDK trong unit test application:

~~~java
import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.domain.Money;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.shared.application.context.*;
import com.acme.shop.shared.domain.ActorId;
import com.acme.shop.shared.domain.TenantId;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;

@Test
void forwardsCorrelationAndActorToTheRequiredPorts() {
    var actor = new ActorContext(
        new ActorId("user-42"),
        new TenantId("tenant-7"),
        ActorContext.ActorType.USER
    );
    var correlationId = new CorrelationId("corr-8f21");
    var context = new RequestContext(correlationId, actor);
    var command = PlaceOrderFixtures.validCommand();

    service.execute(command, context);

    var orderId = ArgumentCaptor.forClass(OrderId.class);
    verify(payments).authorize(
        orderId.capture(),
        any(Money.class),
        eq(correlationId)
    );
    verify(audit).recordPlaced(
        eq(orderId.getValue()),
        eq(actor.actorId()),
        eq(actor.tenantId()),
        eq(correlationId)
    );
}
~~~

Test này bảo vệ contract giữa application và output port: correlation ID đi tới gateway; actor và tenant đi tới audit. Nếu use case vô tình tạo correlation ID mới hoặc bỏ actor metadata, test sẽ phát hiện.

### Test factory của inbound adapter

Kiểm tra ba trường hợp quan trọng:

- Principal đã xác minh được ánh xạ đúng subject và tenant.
- Không có header thì adapter tạo correlation ID mới hợp lệ.
- Header sai định dạng hoặc principal thiếu claim bắt buộc bị từ chối; không tạo actor mặc định.

Ví dụ kiểm tra định dạng:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsMalformedCorrelationHeader() {
    assertThrows(
        IllegalArgumentException.class,
        () -> new CorrelationId("bad value with spaces")
    );
}
~~~

Test factory có thể kiểm tra ánh xạ claim và việc tạo ID khi header vắng mặt. Đây chỉ là test ánh xạ dữ liệu; xác minh chữ ký/issuer/audience vẫn thuộc security filter integration test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

@Test
void mapsVerifiedPrincipalAndCreatesCorrelationIdWhenHeaderIsMissing() {
    var jwt = Jwt.withTokenValue("test-token")
        .header("alg", "RS256")
        .claim("sub", "user-42")
        .claim("tenant_id", "tenant-7")
        .build();

    var context = factory.create(jwt, null);

    assertEquals("user-42", context.actor().actorId().value());
    assertEquals("tenant-7", context.actor().tenantId().value());
    assertNotNull(context.correlationId().value());
}
~~~

Một adapter integration test có thể gửi request qua security filter và xác minh controller nhận principal đã xác minh, rồi truyền correlation ID đến use case. Test này kiểm tra wiring framework; nó bổ sung cho unit test chứ không thay thế unit test.

### Test message propagation

Dùng fake publisher và consumer để xác minh correlation ID trong envelope được giữ nguyên sau khi nhận message. Kiểm tra actor provenance không bị dùng làm service identity, và retry giữ cùng business correlation ID nhưng tạo attempt/span mới theo instrumentation.

## 9. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Truyền HttpServletRequest hoặc Jwt vào use case | Application phụ thuộc framework và giao thức | Map sang RequestContext ở inbound adapter |
| Lấy actor ID từ request body | Client có thể giả mạo người thực hiện | Lấy từ principal đã xác minh |
| Dùng correlation ID làm quyền truy cập | Metadata bị hiểu nhầm thành credential | Authorization dựa trên actor đã xác minh và policy |
| Dùng một ID cho correlation, trace và idempotency | Mất ranh giới vòng đời và semantics | Dùng từng loại ID đúng mục đích |
| Dùng ThreadLocal tự viết | Context dễ mất khi chạy async hoặc tái sử dụng thread | Truyền tường minh; dùng instrumentation cho trace context |
| Forward access token sang mọi gateway | Rò credential và vượt phạm vi audience | Dùng service credential hoặc delegation riêng |
| Log toàn bộ principal/token | Rò dữ liệu nhạy cảm | Chỉ log metadata tối thiểu, đã lọc |
| Đưa correlation ID vào metric label | Cardinality tăng không kiểm soát | Dùng correlation ID trong log/trace, metric dùng chiều có giới hạn |

## 10. Checklist review

- [ ] Correlation ID được validate hoặc tạo tại inbound adapter.
- [ ] Actor context được tạo từ principal/service identity đã xác minh.
- [ ] Application chỉ nhận kiểu context nội bộ, không nhận kiểu framework.
- [ ] Use case truyền correlation ID và actor tới đúng output port cần chúng.
- [ ] Outbound adapter chuyển correlation ID theo hợp đồng của provider.
- [ ] Message giữ correlation ID và tracing context theo hai cơ chế riêng.
- [ ] Actor provenance không bị coi là credential của consumer.
- [ ] Idempotency key không bị thay bằng correlation ID.
- [ ] Log không chứa token hoặc dữ liệu nhạy cảm; metric không có label cardinality cao.
- [ ] Unit test, adapter test và message test xác minh context propagation.

## 11. Bài tập vận dụng

Một REST API nhận lệnh xác nhận đơn hàng. Request đi qua use case, gọi Payment service, lưu audit record rồi phát message cho hệ thống vận chuyển. Hiện tại controller đưa HttpServletRequest vào use case; mỗi adapter tự tạo request ID riêng nên không thể tìm toàn bộ log của một lần xác nhận.

Hãy tái cấu trúc theo Clean Architecture.

Trong bài làm:

1. Thiết kế CorrelationId, ActorContext và RequestContext bằng kiểu nội bộ.
2. Chỉ ra cách inbound adapter lấy actor từ principal đã xác minh và tạo correlation ID khi header vắng mặt.
3. Sửa chữ ký input port/use case để nhận context mà không nhận kiểu Spring.
4. Chỉ ra output port nào cần correlation ID và port nào cần actor/tenant để audit.
5. Mô tả cách HTTP adapter và message publisher truyền correlation ID; giải thích vai trò riêng của traceparent.
6. Đề xuất unit test, adapter test và message test để chứng minh context được giữ nguyên.
7. Nêu dữ liệu không được ghi log và lý do không dùng correlation ID làm metric label hoặc idempotency key.

Thiết kế tốt phải lần theo được một nghiệp vụ xuyên nhiều adapter, giữ actor provenance đáng tin cậy và để application có thể kiểm thử độc lập với framework đang vận chuyển request.
