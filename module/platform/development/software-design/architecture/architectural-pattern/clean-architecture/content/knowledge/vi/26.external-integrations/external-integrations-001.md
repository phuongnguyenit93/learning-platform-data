# Thiết kế gateway theo nhu cầu thanh toán, email hoặc tra cứu của ứng dụng

Ứng dụng thường cần gọi hệ thống thanh toán, gửi email hoặc tra cứu dữ liệu từ nhà cung cấp bên ngoài. Trong Clean Architecture, **gateway là cổng mà application dùng để yêu cầu một khả năng bên ngoài theo ngôn ngữ của chính ứng dụng**. Adapter ở vòng ngoài hiện thực cổng đó bằng SDK, HTTP API, message broker hoặc giao thức cụ thể.

Thiết kế tốt bắt đầu từ câu hỏi: *use case cần quyết định hoặc hoàn thành điều gì?* Ví dụ:

- Checkout cần biết khoản thanh toán được chấp thuận, bị từ chối hay đang chờ xử lý.
- Use case xác nhận đăng ký cần yêu cầu gửi email theo mẫu đã chọn.
- Use case tạo hóa đơn cần tra cứu mã số thuế hoặc địa chỉ chuẩn hóa.

Application không cần biết nhà cung cấp dùng endpoint nào, SDK có class gì, JSON có field nào hay exception nào được ném ra. Nó cần một contract nhỏ, ổn định và đủ diễn đạt outcome của nghiệp vụ. Adapter chuyển đổi contract đó sang giao thức bên ngoài và dịch kết quả trở lại.

Bài thuộc chương **Tích hợp bên ngoài** của module Clean Architecture. Mục tiêu là thiết kế gateway theo nhu cầu thanh toán, email hoặc tra cứu của ứng dụng; xác định interface thuộc application; giữ hướng phụ thuộc đi vào trong; xử lý outcome, timeout, retry và idempotency; và kiểm thử adapter mà không làm rò mô hình của nhà cung cấp vào use case.

## 1. Gateway giải quyết vấn đề gì?

Giả sử use case checkout gọi trực tiếp SDK của một cổng thanh toán:

```java
// Không nên đặt trong application use case
var request = ProviderChargeRequest.builder()
        .amount(125_00)
        .currency("USD")
        .source(cardToken)
        .build();

var response = ProviderClient.charges().create(request);
```

Use case lúc này phải biết cách tạo request và khởi tạo client, đơn vị tiền provider yêu cầu, tên field và mã từ chối, cách SDK biểu diễn timeout/rate limit, cũng như chính sách retry. Khi đổi provider hoặc SDK, application có thể phải sửa theo. Test use case cũng bị kéo theo dependency mạng hoặc phải mock nhiều class của nhà cung cấp.

Thay vào đó, application định nghĩa gateway theo ngôn ngữ của use case:

```java
public interface PaymentGateway {
    AuthorizationOutcome authorize(AuthorizationRequest request);
}
```

Adapter bên ngoài hiện thực `PaymentGateway`, gọi SDK và chuyển đổi dữ liệu. Use case chỉ làm việc với `AuthorizationRequest` và `AuthorizationOutcome`.

```mermaid
flowchart LR
    UC["Application use case"]
    PORT["PaymentGateway port"]
    ADAPTER["Payment provider adapter"]
    SDK["Provider SDK / HTTP API"]
    PROVIDER["Payment provider"]
    UC --> PORT
    ADAPTER -. "implements" .-> PORT
    ADAPTER --> SDK
    SDK --> PROVIDER
```

Mũi tên phụ thuộc mã nguồn hướng từ adapter vào port. Lời gọi runtime đi từ use case qua interface tới implementation đã được composition root inject. Hai góc nhìn này khác nhau nhưng không mâu thuẫn với Dependency Rule.

### 1.1. Gateway là contract của ứng dụng, không phải bản sao API provider

Không nên định nghĩa interface dùng nguyên SDK request/response:

```java
// Quá giống API của nhà cung cấp
interface PaymentGateway {
    ProviderChargeResponse createCharge(ProviderChargeRequest request);
}
```

Nếu request/response đều là kiểu của SDK, abstraction không bảo vệ được application. Nó chỉ chuyển vị trí của coupling. Contract nên phản ánh ý nghĩa ứng dụng cần: authorize payment, submit notification, lookup tax identity, get shipping quote. Chỉ đưa vào request/response những dữ liệu use case cần dùng để quyết định.

### 1.2. Không phải mọi lời gọi ra ngoài đều cần một gateway tổng quát

Không tạo một interface khổng lồ như `ExternalServiceGateway` với hàng chục method cho thanh toán, email, tra cứu, lưu trữ và phân tích. Các khả năng này có semantics, độ tin cậy và chính sách lỗi khác nhau.

Tạo gateway khi có ranh giới cần bảo vệ: use case phụ thuộc vào khả năng bên ngoài, cần thay implementation, cần kiểm thử độc lập hoặc cần chuẩn hóa contract. Một API tĩnh, ổn định và không có logic chuyển đổi có thể chỉ cần adapter mỏng. **Abstraction có ích khi nó diễn đạt một nhu cầu thật của application**, không phải chỉ vì một class nằm ngoài hệ thống.

## 2. Đặt gateway ở đâu trong Clean Architecture?

Gateway được sử dụng bởi application nên **port/interface thường thuộc application**. Adapter phụ thuộc vào port và nằm ở vòng ngoài.

```text
domain/
  Money.java
  Order.java
  PaymentStatus.java

application/
  checkout/
    AuthorizeOrderPayment.java
    PaymentGateway.java
    AuthorizationRequest.java
    AuthorizationOutcome.java
  notification/
    EmailGateway.java
    ConfirmationEmail.java
  lookup/
    TaxIdentityLookup.java
    TaxIdentity.java

adapters/
  payment-provider/
    ProviderPaymentAdapter.java
    ProviderPaymentMapper.java
  email-provider/
    ProviderEmailAdapter.java
  tax-registry/
    RegistryTaxLookupAdapter.java

bootstrap/
  ExternalGatewayConfiguration.java
```

Domain chứa khái niệm và quy tắc thuộc nghiệp vụ. Application sở hữu input/output ports cần cho use case. Adapter biết SDK, HTTP client, authentication, serialization và mã lỗi nhà cung cấp. Bootstrap chọn implementation và cấu hình dependency.

Có thể tổ chức interface trong package `application.port.out` nếu dự án dùng quy ước đó; điều quan trọng là **ownership và hướng phụ thuộc**, không phải tên package.

### 2.1. Luồng phụ thuộc

```mermaid
flowchart BT
    D["Domain model"]
    A["Application use cases + gateway ports"]
    P["Payment / email / lookup adapters"]
    B["Composition root"]
    A --> D
    P --> A
    P --> D
    B --> A
    B --> P
```

Application không import adapter. Adapter import port do application sở hữu. Bootstrap biết cả hai để wiring.

### 2.2. Khi nào interface thuộc domain?

Một interface chỉ nên thuộc domain nếu nó là abstraction mà **quy tắc domain thực sự sở hữu**, không chỉ vì nó gọi một hệ thống ngoài. Ví dụ policy domain cần hỏi một khái niệm có ý nghĩa miền như `DeliveryEligibilityPolicy`; application có thể điều phối lời gọi tới adapter hiện thực policy đó.

Các tác vụ như gọi cổng thanh toán, gửi email hay tra cứu registry thường là output port của application vì chúng phục vụ một use case cụ thể. Đừng đặt interface vào domain chỉ để tạo cảm giác mọi thứ “nằm trong lõi”.

## 3. Thiết kế gateway theo nhu cầu của use case

Trước khi viết interface, hãy xác định:

1. **Mục đích:** use case muốn thực hiện hành động hay lấy thông tin gì?
2. **Input tối thiểu:** những dữ liệu nào provider cần để thực hiện hành động?
3. **Outcome:** những kết quả nào là nghiệp vụ dự kiến, kết quả nào là lỗi kỹ thuật?
4. **Độ trễ:** có cần kết quả ngay trong request hay có thể xử lý bất đồng bộ?
5. **Tính lặp:** gọi lại cùng yêu cầu có tạo tác dụng phụ trùng không?
6. **Quyền sở hữu:** use case nào sở hữu policy về timeout, retry, fallback và dữ liệu cũ?
7. **Bảo mật:** dữ liệu nào được phép rời hệ thống, và secret được quản lý ở đâu?

Một interface tốt không cần phản ánh toàn bộ khả năng của provider. Nó chỉ cần đủ cho use case hiện tại và những biến thể có lý do rõ ràng.

| Nhu cầu | Gateway có thể cung cấp | Outcome quan trọng |
| --- | --- | --- |
| Thanh toán | Authorize, capture, refund | Authorized, declined, pending; technical failure |
| Email | Submit message theo template | Accepted by provider; rejected/failed to submit |
| Tra cứu | Lookup định danh hoặc địa chỉ | Found, not found; stale/unavailable |
| Tính cước | Get shipping quote | Quote, unsupported route; unavailable |

## 4. Gateway thanh toán: mô hình hóa quyết định nghiệp vụ

Thanh toán có tác động tài chính và trạng thái bất đồng bộ. Một lời gọi `charge()` đơn giản dễ che mất sự khác nhau giữa **ủy quyền**, **capture**, **từ chối**, **đang xử lý** và **kết quả chưa xác định**.

Trước hết, dùng kiểu tiền và request thuộc application/domain:

```java
// Domain
import java.util.Currency;
import java.util.Objects;

public record Money(long minorUnits, Currency currency) {
    public Money {
        if (minorUnits < 0) {
            throw new IllegalArgumentException("NEGATIVE_AMOUNT");
        }
        Objects.requireNonNull(currency);
    }
}
```

`minorUnits` là đơn vị nhỏ nhất của currency; cách quy đổi phụ thuộc currency và phải được chuẩn hóa trong domain. Ví dụ này không giả định mọi currency đều có hai chữ số thập phân.

Application định nghĩa request và outcome:

```java
import java.util.UUID;

public record AuthorizationRequest(
        UUID orderId,
        Money amount,
        String paymentMethodReference,
        String idempotencyKey) {}

public sealed interface AuthorizationOutcome {
    record Authorized(String authorizationId)
            implements AuthorizationOutcome {}

    record Declined(String reasonCode)
            implements AuthorizationOutcome {}

    record Pending(String providerOperationId)
            implements AuthorizationOutcome {}
}

public interface PaymentGateway {
    AuthorizationOutcome authorize(AuthorizationRequest request);
}
```

`paymentMethodReference` nên là token/reference an toàn do luồng thu thập thanh toán tạo ra, không phải số thẻ thô. `idempotencyKey` gắn với một ý định thanh toán ổn định; không sinh key mới mỗi lần retry cùng một operation.

Key nên được giữ ổn định cho cùng một payment attempt và gắn với order/attempt cùng fingerprint của request. Không tái sử dụng một key cho amount hoặc payment method khác; nếu người dùng chủ động thử thanh toán lại sau một lần decline, đó là attempt mới với key mới.

### 4.1. Use case quyết định bước tiếp theo

```java
public final class AuthorizeOrderPayment {
    private final PaymentGateway payments;
    private final OrderRepository orders;

    public AuthorizeOrderPayment(
            PaymentGateway payments,
            OrderRepository orders) {
        this.payments = payments;
        this.orders = orders;
    }

    public PaymentAuthorizationResult execute(
            AuthorizeOrderPaymentCommand command) {

        Order order = orders.findById(command.orderId())
                .orElse(null);

        if (order == null) {
            return new PaymentAuthorizationResult.OrderNotFound();
        }
        if (!order.canAuthorizePayment()) {
            return new PaymentAuthorizationResult.InvalidOrderState();
        }

        var request = new AuthorizationRequest(
                order.id(),
                order.total(),
                command.paymentMethodReference(),
                command.idempotencyKey());

        var outcome = payments.authorize(request);

        if (outcome instanceof AuthorizationOutcome.Authorized a) {
            order.recordAuthorization(a.authorizationId());
            orders.save(order);
            return new PaymentAuthorizationResult.Authorized(
                    a.authorizationId());
        }
        if (outcome instanceof AuthorizationOutcome.Declined d) {
            return new PaymentAuthorizationResult.Declined(d.reasonCode());
        }
        var pending = (AuthorizationOutcome.Pending) outcome;
        return new PaymentAuthorizationResult.Pending(
                pending.providerOperationId());
    }
}
```

Đây là minh họa Java 17 sử dụng `instanceof` pattern matching. Các result `OrderNotFound`, `InvalidOrderState`, `Authorized`, `Declined` và `Pending` thuộc contract application, không phải HTTP status.

Use case kiểm tra trạng thái đơn trước khi gọi gateway. Nó chỉ ghi nhận authorization khi provider xác nhận đã authorize. Nếu provider trả `Pending`, use case lưu trạng thái chờ và hoàn tất sau qua callback/webhook hoặc truy vấn trạng thái theo operation ID.

**Ranh giới transaction:** không giữ database transaction mở trong lúc chờ network call lâu nếu không có lý do mạnh. Thường cần lưu trạng thái `PAYMENT_PENDING`/operation intent, gọi provider theo idempotency key, rồi cập nhật kết quả trong transaction riêng. Thiết kế chính xác tùy yêu cầu nhất quán và quy trình thanh toán.

Đoạn code trên rút gọn orchestration để làm rõ contract. Trong production, hãy lưu payment attempt và idempotency key trước khi gọi provider; sau khi có outcome, cập nhật trạng thái bằng transaction riêng. Nếu provider đã authorize nhưng bước ghi kết quả nội bộ thất bại, webhook hoặc reconciliation job phải có thể tìm lại operation và hoàn tất đồng bộ. Rollback database không tự hủy authorization ở provider.

### 4.2. Phân biệt decline với lỗi kỹ thuật

- `Declined`: provider đã xử lý yêu cầu và trả lời từ chối theo lý do nghiệp vụ/thanh toán. Đây là outcome có thể dự kiến.
- `Pending`: provider nhận yêu cầu nhưng chưa có kết quả cuối cùng.
- `PaymentGatewayUnavailable`: không thể thực hiện hoặc xác minh yêu cầu do dependency lỗi.
- `PaymentOutcomeUnknown`: timeout/mất kết nối tại thời điểm có thể provider đã xử lý nhưng ứng dụng chưa nhận được kết quả.

Không map timeout thành `Declined`. Nếu client thấy timeout và retry bằng key mới, hệ thống có thể tạo hai authorization. Với `PaymentOutcomeUnknown`, tra cứu theo idempotency key/provider operation ID hoặc chờ webhook trước khi quyết định.

Các exception như `PaymentGatewayUnavailable` và `PaymentOutcomeUnknown` thuộc contract application, giữ cause gốc và không mang type của SDK:

```java
public final class PaymentGatewayUnavailable extends RuntimeException {
    public PaymentGatewayUnavailable(Throwable cause) {
        super("PAYMENT_GATEWAY_UNAVAILABLE", cause);
    }
}

public final class PaymentOutcomeUnknown extends RuntimeException {
    private final String idempotencyKey;

    public PaymentOutcomeUnknown(String idempotencyKey, Throwable cause) {
        super("PAYMENT_OUTCOME_UNKNOWN", cause);
        this.idempotencyKey = idempotencyKey;
    }

    public String idempotencyKey() {
        return idempotencyKey;
    }
}
```

### 4.3. Adapter chuyển đổi provider API

Ví dụ dưới đây dùng tên SDK giả định để thể hiện ranh giới mapping:

```java
public final class ProviderPaymentAdapter implements PaymentGateway {
    private final ProviderClient client;
    private final ProviderPaymentMapper mapper;

    public ProviderPaymentAdapter(
            ProviderClient client,
            ProviderPaymentMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    @Override
    public AuthorizationOutcome authorize(AuthorizationRequest request) {
        try {
            var providerRequest = mapper.toProviderRequest(request);
            var response = client.authorize(
                    providerRequest,
                    request.idempotencyKey());

            return mapper.toApplicationOutcome(response);
        } catch (ProviderTimeoutException ex) {
            throw new PaymentOutcomeUnknown(
                    request.idempotencyKey(), ex);
        } catch (ProviderUnavailableException ex) {
            throw new PaymentGatewayUnavailable(ex);
        }
    }
}
```

`ProviderClient`, `ProviderTimeoutException` và provider response chỉ xuất hiện trong adapter. Adapter không tự biến mọi exception thành decline. Mapper phải xử lý rõ các trạng thái provider đã biết; trạng thái mới hoặc không hiểu được nên được coi là lỗi tích hợp/compatibility cần quan sát, không tự map thành `Authorized`.

### 4.4. Authorization, capture và refund là các hành động khác nhau

Một số quy trình chỉ authorize trước, capture sau khi giao hàng; quy trình khác capture ngay. Refund lại là một hành động riêng, có thể hoàn toàn hoặc một phần. Không gộp tất cả thành một method `pay()` nếu use case cần kiểm soát từng bước.

```text
Order created
    |
    v
Payment authorization requested
    |
    +---- declined ------> Payment rejected
    |
    +---- pending -------> Await provider result
    |
    +---- authorized ---> Order ready for fulfillment
                              |
                              v
                         Capture payment
                              |
                              +---- captured
                              |
                              +---- capture pending/failed
```

State machine và các trạng thái cụ thể phụ thuộc mô hình thanh toán của provider và nghiệp vụ. Lưu external reference, operation ID và trạng thái nội bộ đủ để đối soát. Không lấy provider status làm domain status trực tiếp.

### 4.5. Webhook là một input adapter riêng

Provider có thể gửi webhook khi payment pending chuyển thành authorized, declined, captured hoặc refunded. Webhook đi vào hệ thống như một input adapter:

1. Xác minh chữ ký và nguồn gửi trước khi tin payload.
2. Kiểm tra event ID đã xử lý chưa để chống duplicate delivery.
3. Map payload provider thành application command/event trung lập.
4. Cập nhật trạng thái theo transition hợp lệ.
5. Lưu event ID cùng thay đổi trạng thái trong transaction nếu cần bảo đảm idempotency.
6. Trả acknowledgement nhanh; xử lý nặng có thể đưa vào queue.

Không để controller webhook trực tiếp cập nhật domain entity bằng provider DTO. Webhook có thể đến trễ, lặp lại hoặc không theo thứ tự; application phải kiểm tra transition và version/state hiện tại.

## 5. Gateway email: tách yêu cầu gửi khỏi nhà cung cấp

Use case xác nhận đăng ký cần yêu cầu gửi email. Nó thường không cần biết SMTP host, API key, template engine hoặc response object của dịch vụ email.

Một port có thể là:

```java
import java.util.Map;

public record ConfirmationEmail(
        String recipient,
        String templateId,
        Map<String, String> variables,
        String messageId) {}

public interface EmailGateway {
    EmailSubmission submit(ConfirmationEmail email);
}

public sealed interface EmailSubmission {
    record Accepted(String providerMessageId)
            implements EmailSubmission {}

    record Rejected(String reasonCode)
            implements EmailSubmission {}
}
```

Contract chỉ nên chứa thông tin cần thiết. Nếu nội dung email được render bởi provider template, `templateId` và các biến là đủ. Nếu ứng dụng render nội dung, gateway có thể nhận subject/body. Đừng truyền object `MimeMessage` hoặc provider SDK request vào application.

### 5.1. Accepted không có nghĩa là delivered

Khi API email trả thành công, điều đó thường chỉ có nghĩa provider đã **nhận yêu cầu**. Nó chưa chứng minh email đã tới inbox; message có thể bị bounce, bị lọc spam hoặc bị từ chối sau đó.

Vì vậy outcome nên dùng từ `Accepted`/`Submitted`, không dùng `Delivered` nếu provider chưa xác nhận delivery. Trạng thái delivery/bounce có thể đến qua webhook hoặc event riêng và được xử lý bởi input adapter.

### 5.2. Không gửi email trong transaction database dài

Một cách dễ gặp:

```java
@Transactional
public void confirmEnrollment(UUID id) {
    var enrollment = repository.get(id);
    enrollment.confirm();
    repository.save(enrollment);
    emailGateway.submit(buildEmail(enrollment)); // network call trong TX
}
```

Nếu email provider chậm, database transaction bị giữ mở. Nếu email đã gửi nhưng database rollback, người nhận có thể nhận email xác nhận cho một đăng ký chưa commit. Nếu database commit nhưng email call timeout, ứng dụng không biết email đã được nhận hay chưa.

Với email mang tính thông báo sau khi nghiệp vụ commit, thường dùng **transactional outbox**:

```mermaid
flowchart TD
    UC["Confirm enrollment use case"]
    TX["One database transaction"]
    EN["Save enrollment as confirmed"]
    OB["Insert EmailRequested into outbox"]
    W["Outbox worker"]
    G["EmailGateway adapter"]
    E["Email provider"]
    UC --> TX
    TX --> EN
    TX --> OB
    OB --> W
    W --> G
    G --> E
```

Enrollment và outbox record được ghi trong cùng transaction. Worker đọc outbox, gửi qua `EmailGateway`, rồi đánh dấu kết quả. Worker cần retry có giới hạn và idempotency/deduplication phù hợp. Nếu provider không hỗ trợ idempotency, lưu message ID/dispatch key và chấp nhận rằng exactly-once delivery giữa hai hệ thống thường không thể đảm bảo chỉ bằng một lần gọi API.

### 5.3. Ví dụ email adapter

```java
public final class ProviderEmailAdapter implements EmailGateway {
    private final EmailProviderClient client;

    public ProviderEmailAdapter(EmailProviderClient client) {
        this.client = client;
    }

    @Override
    public EmailSubmission submit(ConfirmationEmail email) {
        try {
            var response = client.send(
                    email.recipient(),
                    email.templateId(),
                    email.variables(),
                    email.messageId());

            if (response.accepted()) {
                return new EmailSubmission.Accepted(
                        response.messageId());
            }

            return new EmailSubmission.Rejected(
                    mapRejectionCode(response.code()));
        } catch (EmailProviderUnavailableException ex) {
            throw new EmailGatewayUnavailable(ex);
        } catch (EmailProviderTimeoutException ex) {
            // Không khẳng định provider chưa nhận message.
            throw new EmailSubmissionOutcomeUnknown(
                    email.messageId(), ex);
        }
    }
}
```

Với timeout, không thể suy ra provider chưa nhận email. Dùng message ID/deduplication key ổn định để đối soát hoặc retry an toàn theo khả năng provider. `Rejected` chỉ dùng khi provider đã trả một từ chối có ý nghĩa xác định; lỗi mạng không phải rejection nghiệp vụ.

`EmailGatewayUnavailable` và `EmailSubmissionOutcomeUnknown` cũng nên là exception thuộc contract application, giữ nguyên `cause` và `messageId` để worker có thể retry hoặc đối soát đúng operation.

## 6. Gateway tra cứu: trả dữ liệu cần thiết, không trả mô hình provider

Một use case có thể cần tra cứu mã số thuế, địa chỉ chuẩn hóa, trạng thái vận chuyển hoặc thông tin doanh nghiệp. Application cần một câu trả lời phù hợp với quy trình của mình, không cần toàn bộ payload API.

Ví dụ:

```java
public record TaxIdentity(
        String taxCode,
        String legalName,
        boolean active) {}

public sealed interface TaxLookupResult {
    record Found(TaxIdentity identity) implements TaxLookupResult {}
    record NotFound() implements TaxLookupResult {}
}

public interface TaxIdentityLookup {
    TaxLookupResult findByTaxCode(String taxCode);
}
```

`Found` và `NotFound` là outcome dự kiến. Timeout hoặc provider unavailable là lỗi kỹ thuật. Không trả `ProviderTaxpayerDto` vào application; adapter chuyển payload sang `TaxIdentity`.

```java
public final class RegistryTaxLookupAdapter implements TaxIdentityLookup {
    private final TaxRegistryClient client;
    private final TaxRegistryMapper mapper;

    public RegistryTaxLookupAdapter(
            TaxRegistryClient client,
            TaxRegistryMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    @Override
    public TaxLookupResult findByTaxCode(String taxCode) {
        try {
            var response = client.lookup(taxCode);
            if (!response.found()) {
                return new TaxLookupResult.NotFound();
            }
            return new TaxLookupResult.Found(
                    mapper.toTaxIdentity(response));
        } catch (RegistryUnavailableException ex) {
            throw new TaxLookupUnavailable(ex);
        }
    }
}
```

Không phải mọi HTTP 404 từ provider đều có nghĩa `NotFound`: 404 có thể là sai endpoint/version. Mapper phải xét contract provider. Chỉ chuyển thành `NotFound` khi response thể hiện rõ “không có bản ghi phù hợp”.

### 6.1. Dữ liệu tra cứu cần freshness policy

Một số dữ liệu có thể cache: tên doanh nghiệp, địa chỉ hoặc mã vùng. Nhưng dữ liệu có thể thay đổi và có yêu cầu freshness khác nhau. Application nên xác định:

- Có thể dùng dữ liệu cache tối đa bao lâu?
- Khi provider unavailable, có cho phép dùng dữ liệu cũ không?
- Caller có cần biết dữ liệu stale không?
- Có cần lưu `retrievedAt` hoặc `sourceVersion`?
- Dữ liệu nào phải tra cứu trực tiếp vì ảnh hưởng quyết định quan trọng?

Nếu dùng cache, có thể thêm `retrievedAt` hoặc `freshness` vào kiểu application. Không để use case vô tình coi dữ liệu cache cũ như dữ liệu xác nhận mới.

## 7. Thiết kế contract vừa đủ và tránh abstraction giả

Một gateway nên thể hiện một khả năng có ngữ nghĩa rõ, với input/output đủ cho use case. Tránh hai cực:

- **Quá sát provider:** interface dùng nguyên SDK request, response và exception.
- **Quá tổng quát:** interface kiểu `call(String operation, Map<String,Object> payload)` hoặc `ExternalGateway.execute(...)`, caller phải biết protocol và tự parse.

Ví dụ contract phù hợp:

```java
public interface ShippingQuoteGateway {
    ShippingQuote quote(ShippingRequest request);
}
```

Contract quá tổng quát đẩy việc diễn giải API và xử lý lỗi sang use case, làm application trở thành một client SDK tự viết.

### 7.1. Không lộ kiểu dữ liệu provider

Application không nên nhận các kiểu như `ProviderPaymentIntent`, `SmtpSendResponse`, `RegistryTaxpayerDto`, `HttpResponse<JsonNode>`, `SdkException` hoặc `WebClientResponseException`.

Adapter mapping các kiểu đó sang command/result/exception thuộc application. Đây cũng là một anti-corruption layer: thay đổi tên field, status hoặc schema provider không lan vào model nội bộ.

### 7.2. Không đưa mọi dữ liệu vào request

Chỉ đưa dữ liệu thực sự cần cho khả năng đó. Payment gateway không cần toàn bộ `Order` aggregate; email gateway không cần cả `Enrollment`; lookup gateway không cần cả `Customer` entity. Truyền object lớn khiến adapter phụ thuộc vào cấu trúc nội bộ và có thể làm lộ dữ liệu không cần thiết.

Ưu tiên request record nhỏ, bất biến, có tên thể hiện ý nghĩa. Dùng ID/reference khi có thể thay vì sao chép dữ liệu nhạy cảm.

## 8. Timeout, retry, rate limit và circuit breaker

Mỗi gateway cần policy vận hành theo semantics của nó. Không dùng một retry policy chung cho payment, email và lookup.

| Tích hợp | Timeout/retry cần chú ý | Rủi ro đặc biệt |
| --- | --- | --- |
| Payment authorize/capture | Timeout hữu hạn; retry cùng idempotency key; tra cứu trạng thái khi unknown | Tạo giao dịch trùng hoặc hiểu nhầm decline |
| Email submit | Timeout hữu hạn; message ID ổn định; retry/deduplicate | Gửi email trùng; accepted không phải delivered |
| Lookup | Timeout ngắn theo SLA; retry có giới hạn; cache khi policy cho phép | Dữ liệu cũ bị coi là mới; rate limit |
| Shipping quote | Timeout theo thời gian checkout; cache theo tuyến/thời điểm nếu phù hợp | Báo giá hết hạn hoặc phí sai |

### 8.1. Đặt timeout ở client và ở use case boundary

HTTP client cần connect timeout và response/read timeout. Use case hoặc orchestration layer cũng cần deadline tổng để workflow không kéo dài vô hạn. Deadline tổng phải lớn hơn các bước nội bộ cần thiết nhưng không vượt thời gian caller chấp nhận.

Không dùng timeout vô hạn. Một dependency chậm có thể chiếm thread, connection pool và làm cạn tài nguyên toàn hệ thống.

### 8.2. Retry chỉ cho lỗi có thể retry

- Retry connection failure trước khi request được gửi có thể an toàn hơn retry sau khi server đã xử lý.
- Retry payment cần idempotency key ổn định và tra cứu trạng thái nếu outcome chưa rõ.
- Retry email có thể gửi trùng nếu provider không hỗ trợ deduplication.
- Lookup thường ít side effect hơn nhưng vẫn cần tôn trọng rate limit và chi phí provider.
- Validation error, credentials sai hoặc request không hợp lệ không nên retry liên tục.

Dùng backoff có jitter và số lần retry hữu hạn. Circuit breaker giúp tạm ngừng gọi dependency đang lỗi; bulkhead giới hạn tài nguyên dành cho từng dependency. Những cơ chế này bảo vệ hệ thống nhưng không thay thế việc phân loại outcome.

### 8.3. Ai sở hữu policy?

Adapter sở hữu chi tiết protocol như timeout mặc định của client, cách đọc `Retry-After` và mapping provider status. Application/use case sở hữu quyết định nghiệp vụ như có thể chờ kết quả hay không, fallback có chấp nhận được không, và operation có thể retry hay cần đối soát. Infrastructure có thể cung cấp decorator để thực thi timeout/circuit breaker, nhưng policy không được làm sai contract của use case.

## 9. Bảo mật khi tích hợp nhà cung cấp

Gateway là ranh giới dữ liệu đi ra khỏi ứng dụng. Cần kiểm soát rõ:

- **Secrets:** API key, client secret và credential lấy từ secret manager/environment được bảo vệ; không hardcode trong source hoặc log.
- **Payment data:** ưu tiên token/reference do provider hoặc luồng thanh toán an toàn tạo ra; không đưa số thẻ/CVV vào domain, log hoặc message queue.
- **Personal data:** chỉ gửi trường cần thiết; xác định retention và quyền truy cập.
- **TLS và webhook:** xác minh certificate/HTTPS; webhook cần xác minh chữ ký, timestamp/replay protection theo provider.
- **Logging:** không log authorization header, token, full payload hoặc thông tin tài khoản.
- **Provider response:** xem dữ liệu trả về là input không đáng tin cậy; validate schema, length, enum và encoding trước khi đưa vào domain.

Adapter chịu trách nhiệm chuyển đổi và xác thực dữ liệu ở biên. Domain vẫn phải bảo vệ invariant; không giả định mọi dữ liệu đã qua adapter đều luôn hợp lệ nếu có thể được tạo từ nguồn khác.

## 10. Composition root ghép các gateway cụ thể

Application chỉ phụ thuộc interface. Composition root tạo implementation cụ thể:

```java
@Configuration
public class ExternalGatewayConfiguration {
    @Bean
    PaymentGateway paymentGateway(
            ProviderClient client,
            ProviderPaymentMapper mapper) {
        return new ProviderPaymentAdapter(client, mapper);
    }

    @Bean
    EmailGateway emailGateway(EmailProviderClient client) {
        return new ProviderEmailAdapter(client);
    }

    @Bean
    TaxIdentityLookup taxIdentityLookup(
            TaxRegistryClient client,
            TaxRegistryMapper mapper) {
        return new RegistryTaxLookupAdapter(client, mapper);
    }
}
```

Configuration nằm trong bootstrap/adapter configuration, không nằm trong domain hoặc use case. Nếu có nhiều provider, bootstrap chọn implementation theo deployment/configuration. Không để application đọc tên provider từ environment rồi tự tạo SDK client.

Nếu cần chuyển provider theo tenant hoặc region, thiết kế một resolver/factory ở vòng ngoài hoặc một port có contract rõ. Không nhồi `if (providerName)` vào mọi use case.

## 11. Kiểm thử gateway và adapter

Tách kiểm thử theo trách nhiệm:

| Loại test | Điều cần xác minh |
| --- | --- |
| Use case unit test | Application gọi gateway đúng input và xử lý từng outcome đúng |
| Adapter mapping test | Provider request/response được map đúng sang contract application |
| Adapter contract test | Adapter tuân thủ semantics của port, kể cả not found, timeout và malformed response |
| Integration test | Authentication, TLS, serialization và API thực tế hoạt động với sandbox/stub |
| Resilience test | Timeout, retry, circuit breaker và idempotency hoạt động theo policy |
| Webhook test | Signature validation, duplicate event và event đến sai thứ tự |
| End-to-end test | Composition root wiring đúng và workflow hoàn chỉnh |

### 11.1. Unit test use case bằng fake gateway

```java
@Test
void declinedPaymentDoesNotMarkOrderAsPaid() {
    PaymentGateway gateway = request ->
            new AuthorizationOutcome.Declined("INSUFFICIENT_FUNDS");

    var repository = new InMemoryOrderRepository(unpaidOrder());
    var useCase = new AuthorizeOrderPayment(gateway, repository);

    var result = useCase.execute(validCommand());

    assertInstanceOf(
            PaymentAuthorizationResult.Declined.class, result);
    assertFalse(repository.findById(ORDER_ID).orElseThrow().isPaid());
}
```

Test không cần SDK, network hoặc provider sandbox. Nó xác minh application decision theo contract.

### 11.2. Test mapper và adapter failure

Kiểm tra tối thiểu:

- Provider approved map thành `Authorized`;
- Provider declined map thành `Declined` với reason code đã chuẩn hóa;
- Provider pending map thành `Pending`;
- Timeout map thành `PaymentOutcomeUnknown`, không phải `Declined`;
- Provider unavailable map thành lỗi kỹ thuật trung lập;
- Trạng thái provider không được hỗ trợ không bị map thành success;
- Request sử dụng đúng amount/currency/idempotency key.

Không chỉ test happy path. Adapter là nơi schema/API thay đổi dễ làm sai semantics nhất.

### 11.3. Contract test cho nhiều implementation

Nếu một port có hai implementation (ví dụ provider chính và sandbox/fake), có thể dùng chung contract test để xác minh semantics như not-found, declined, duplicate idempotency key và timeout. Điều này giúp thay adapter mà không vô tình thay hành vi use case.

## 12. Anti-pattern và cách sửa

| Anti-pattern | Vì sao có hại | Hướng sửa |
| --- | --- | --- |
| Application import SDK provider | Coupling framework/vendor vào policy | Định nghĩa port và kiểu application-owned |
| Gateway trả nguyên provider DTO | Contract không bảo vệ domain/application | Adapter map sang request/result nội bộ |
| Một `ExternalGateway` cho mọi việc | API mơ hồ, semantics trộn lẫn | Gateway theo capability/use case |
| Port mirror từng endpoint provider | Application phụ thuộc cấu trúc API ngoài | Thiết kế theo hành động/ngôn ngữ ứng dụng |
| Gateway nhận toàn bộ aggregate | Adapter phụ thuộc model nội bộ và nhận quá nhiều dữ liệu | Request nhỏ, chỉ có dữ liệu cần |
| Timeout bị coi là decline/not found | Caller đưa ra quyết định sai | Dùng outcome unknown/unavailable riêng |
| Retry với key mới | Tạo side effect trùng | Key ổn định theo operation và đối soát |
| Gửi email trong DB transaction | Giữ transaction mở, gây lệch trạng thái | Outbox và worker |
| Provider accepted bị gọi là delivered | Khẳng định quá mức về trạng thái gửi | Phân biệt accepted, delivered, bounced |
| Dùng cache không có freshness | Dùng dữ liệu cũ như dữ liệu xác nhận | TTL/metadata và policy stale rõ |
| Webhook không deduplicate | Event lặp làm cập nhật nghiệp vụ nhiều lần | Verify signature, lưu event ID và xử lý idempotent |
| Gateway tự chứa business policy | Khó biết policy thuộc ai, khó test | Application quyết định; adapter dịch protocol |

## 13. Quy trình thiết kế một gateway mới

1. **Bắt đầu từ use case:** ghi rõ hành động hoặc thông tin bên ngoài mà use case cần.
2. **Chọn owner:** đặt port trong application sử dụng nó; chỉ đặt trong domain khi domain thực sự sở hữu abstraction.
3. **Định nghĩa contract:** request nhỏ, outcome có kiểu, exception trung lập và semantics được mô tả.
4. **Xác định side effect:** có tạo giao dịch, gửi message hoặc cập nhật dữ liệu ngoài không? Có idempotency không?
5. **Chọn execution model:** synchronous, asynchronous, callback/webhook hoặc outbox.
6. **Viết adapter:** chuyển request, xác thực response, map outcome và dịch lỗi provider.
7. **Đặt resilience policy:** timeout, retry, circuit breaker, rate limit và cache theo khả năng cụ thể.
8. **Wiring tại composition root:** inject implementation; giữ lựa chọn provider ở vòng ngoài.
9. **Viết test:** use case với fake, adapter mapping, contract và integration/resilience.
10. **Quan sát production:** đo latency, error category, retry, pending/unknown và provider usage; không log secret/PII.

## 14. Bài tập thực hành

**Bài tập A — Payment gateway:** Thiết kế `PaymentGateway` cho authorize, capture và refund. Nêu outcome nào là business result, outcome nào là technical exception. Xử lý ra sao khi authorize timeout nhưng provider có thể đã tạo giao dịch?

**Bài tập B — Email gateway:** Thiết kế `EmailGateway` để gửi email xác nhận đăng ký. Giải thích vì sao `Accepted` không đồng nghĩa `Delivered`, và vẽ luồng transactional outbox.

**Bài tập C — Lookup gateway:** Thiết kế gateway tra cứu mã số thuế. Chọn dữ liệu nào cần trả về application, phân biệt `NotFound` với provider 404 do endpoint sai, và đề xuất freshness policy cho cache.

**Bài tập D — Chống vendor coupling:** Một use case đang import `ProviderPaymentIntent` và `ProviderException`. Hãy chuyển thành port và kiểu nội bộ; chỉ ra phần mapping nằm trong adapter nào.

**Bài tập E — Retry/idempotency:** Với payment timeout sau khi gửi request, thiết kế idempotency key và operation status lookup. Giải thích vì sao retry bằng key mới có thể gây thu tiền hai lần.

**Bài tập F — Webhook:** Thiết kế input adapter nhận payment webhook. Nêu các bước xác minh chữ ký, deduplicate event, kiểm tra state transition và cập nhật order.

**Bài tập G — Test:** Viết unit test chứng minh declined payment không đánh dấu order paid; viết adapter test chứng minh timeout không bị map thành declined.

### Câu hỏi tự kiểm tra

1. Gateway khác SDK wrapper ở điểm nào?
2. Vì sao port thường thuộc application thay vì adapter?
3. Những dữ liệu nào nên có trong request/response của gateway?
4. Khi nào nên có một gateway riêng và khi nào abstraction không cần thiết?
5. Vì sao payment `Pending` khác `Declined`?
6. Timeout sau khi gửi authorize khác provider decline như thế nào?
7. Vì sao idempotency key phải ổn định qua các lần retry của cùng operation?
8. Email provider accepted có chứng minh email đã tới inbox không?
9. Vì sao transactional outbox hữu ích khi gửi email sau khi commit?
10. Khi nào dữ liệu tra cứu có thể dùng cache?
11. Adapter cần làm gì với provider DTO và provider exception?
12. Ai sở hữu retry/fallback policy và ai sở hữu protocol detail?
13. Webhook cần chống giả mạo và duplicate như thế nào?
14. Vì sao composition root là nơi chọn implementation?
15. Những test nào giúp thay provider mà không thay semantics của use case?

## 15. Kết luận

**Thiết kế gateway theo nhu cầu của ứng dụng** nghĩa là bắt đầu từ hành động và quyết định mà use case cần, rồi định nghĩa một port nhỏ bằng ngôn ngữ nội bộ. Payment gateway biểu diễn authorize/capture/refund và các outcome như authorized, declined, pending hoặc unknown. Email gateway phân biệt provider accepted với delivery thực tế và thường phù hợp với transactional outbox. Lookup gateway trả dữ liệu đã chuẩn hóa cùng chính sách freshness rõ ràng.

Application sở hữu contract và policy của use case; adapter sở hữu SDK, protocol, mapping và chi tiết lỗi provider; composition root chọn implementation. Timeout không phải decline, accepted không phải delivered và dữ liệu provider không tự động là domain model. Khi giữ đúng ranh giới đó, ứng dụng có thể thay nhà cung cấp, kiểm thử use case độc lập và kiểm soát retry, side effect, bảo mật cùng độ tin cậy của từng tích hợp.
