# Thay thế nhà cung cấp bằng adapter khác và đánh giá giới hạn tương đương hành vi

Một hệ thống có thể đổi nhà cung cấp thanh toán, gửi email hoặc lưu trữ tệp mà không viết lại chính sách nghiệp vụ, nếu Application phụ thuộc vào một **port do phía trong sở hữu** và mỗi nhà cung cấp được bọc bởi một adapter riêng. Tuy nhiên, thay class được inject không đủ để chứng minh hai nhà cung cấp thay thế được cho nhau. Họ có thể khác nhau về idempotency, trạng thái thanh toán, timeout, hoàn tiền, xác minh webhook, giới hạn tốc độ hoặc cách làm tròn tiền.

Trong Clean Architecture, Domain và Application định nghĩa hành vi mà hệ thống cần; adapter dịch hợp đồng đó sang API của từng provider; Composition Root chọn adapter cụ thể. Bài thuộc chương **Tích hợp bên ngoài** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`, có mục tiêu tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule. Trọng tâm là **“Thay thế nhà cung cấp bằng adapter khác và đánh giá giới hạn tương đương hành vi”**.

Ví dụ dùng Java 17 và tích hợp cổng thanh toán. Cùng cách tiếp cận áp dụng cho email, lưu trữ, tìm kiếm, bản đồ hoặc dịch vụ xác minh danh tính.

## 1. Thay provider là thay adapter, giữ nguyên hợp đồng phía trong

~~~mermaid
flowchart TB
    UC["AuthorizeOrderPaymentInteractor"] --> PORT["PaymentAuthorizationPort"]
    PORT --> A["ProviderAlphaPaymentAdapter"]
    PORT --> B["ProviderBetaPaymentAdapter"]
    ROOT["Composition Root"] --> A
    ROOT --> B
    A --> SDK1["Provider Alpha SDK / API"]
    B --> SDK2["Provider Beta SDK / API"]
~~~

Mũi tên thể hiện phụ thuộc mã nguồn: Use Case chỉ biết `PaymentAuthorizationPort`; các adapter phụ thuộc API/SDK bên ngoài. Lúc chạy, Composition Root chỉ bind một adapter được cấu hình cho luồng đó.

~~~java
// PHẢN VÍ DỤ: Application gắn với SDK cụ thể.
public final class CheckoutService {
    private final AlphaPaymentsClient client;

    public CheckoutService(AlphaPaymentsClient client) {
        this.client = client;
    }
}
~~~

Khi đổi provider, Application phải học API mới, exception mới, enum trạng thái mới và có thể cả mô hình dữ liệu mới. Adapter tạo ra một **anti-corruption boundary**: bên ngoài được phép có ngôn ngữ riêng, nhưng lõi chỉ thấy hợp đồng mà nó cần.

## 2. Định nghĩa hành vi cần thiết trước khi chọn provider

Không bắt đầu từ danh sách endpoint của provider. Hãy viết contract theo nghiệp vụ:

- Authorize một khoản tiền cho một đơn hàng.
- Kết quả có thể là đã được chấp thuận, bị từ chối hoặc cần khách hàng xác thực thêm.
- Cùng một lệnh retry phải không tạo thêm authorization.
- Một timeout không rõ kết quả phải được nhận diện là trạng thái chưa xác định, không được giả thành decline.
- Số tiền và tiền tệ phải giữ nguyên theo quy tắc của hệ thống.
- Có thể truy vết authorization để capture, void hoặc đối soát sau đó.

Hợp đồng còn phải xác định các điều kiện biên: đơn vị tiền tệ dùng minor unit, key idempotency có phạm vi nào, timeout nào được retry, mã từ chối nào được công bố cho Use Case và dữ liệu nào được phép lưu.

**Tương đương hành vi** nghĩa là các adapter đáp ứng cùng những bảo đảm mà Application dựa vào. Nó không có nghĩa hai provider có cùng endpoint, response JSON, SLA, tính năng hoặc mã lỗi.

## 3. Port và model trung lập với provider

Ví dụ model tiền dùng đơn vị nhỏ nhất của tiền tệ để tránh sai số floating point:

~~~java
// domain/payment/Money.java
package com.acme.learning.domain.payment;

import java.util.Currency;
import java.util.Objects;

public record Money(long minorUnits, Currency currency) {
    public Money {
        if (minorUnits <= 0) {
            throw new IllegalArgumentException("AMOUNT_MUST_BE_POSITIVE");
        }
        Objects.requireNonNull(currency);
    }
}
~~~

Application định nghĩa command và idempotency key:

~~~java
// application/model/AuthorizePaymentCommand.java
package com.acme.learning.application.model;

import com.acme.learning.domain.payment.Money;

public record AuthorizePaymentCommand(
        String orderId,
        Money amount,
        PaymentMethodReference paymentMethodReference,
        String idempotencyKey) {}
~~~

~~~java
// application/model/PaymentMethodReference.java
package com.acme.learning.application.model;

// Internal handle; never a raw token issued by one specific provider.
public record PaymentMethodReference(String value) {}
~~~

Kết quả biểu diễn các nhánh nghiệp vụ mà mọi adapter phải dịch được:

~~~java
// application/port/out/PaymentAuthorizationResult.java
package com.acme.learning.application.port.out;

public sealed interface PaymentAuthorizationResult
        permits PaymentAuthorizationResult.Authorized,
                PaymentAuthorizationResult.Declined,
                PaymentAuthorizationResult.RequiresAction,
                PaymentAuthorizationResult.IdempotencyConflict {

    record Authorized(String authorizationId)
            implements PaymentAuthorizationResult {}

    record Declined(DeclineReason reason)
            implements PaymentAuthorizationResult {}

    record RequiresAction(String actionUrl)
            implements PaymentAuthorizationResult {}

    record IdempotencyConflict()
            implements PaymentAuthorizationResult {}
}
~~~

~~~java
// application/port/out/DeclineReason.java
package com.acme.learning.application.port.out;

public enum DeclineReason {
    INSUFFICIENT_FUNDS,
    PAYMENT_METHOD_INVALID,
    DO_NOT_HONOR,
    OTHER
}
~~~

~~~java
// application/port/out/PaymentAuthorizationPort.java
package com.acme.learning.application.port.out;

import com.acme.learning.application.model.AuthorizePaymentCommand;

public interface PaymentAuthorizationPort {
    PaymentAuthorizationResult authorize(AuthorizePaymentCommand command);
}
~~~

Tên port diễn đạt capability nghiệp vụ, không chứa Alpha, Beta, REST, SDK hoặc tên database. Contract cần nói rõ:

1. `authorizationId` là định danh ổn định do adapter trả về; Application không giả định nó có cùng định dạng giữa các provider.
2. `DeclineReason` là nhóm lý do mà chính sách cần phân biệt; mã provider cụ thể được giữ trong adapter/log an toàn.
3. `RequiresAction` trả thông tin trung lập đủ để inbound adapter tiếp tục luồng xác thực; không trả SDK response object.
4. `IdempotencyConflict` nghĩa là key đã được dùng với payload khác, cần xử lý như lỗi request chứ không tạo giao dịch mới.

## 4. Phân biệt kết quả nghiệp vụ với lỗi kỹ thuật

Decline là kết quả nghiệp vụ từ provider. Timeout, DNS failure hoặc provider unavailable là lỗi tích hợp. Một timeout xảy ra sau khi provider nhận request có thể có nghĩa authorization đã được tạo nhưng response bị mất.

~~~java
// application/error/PaymentOutcomeUnknownException.java
package com.acme.learning.application.error;

public final class PaymentOutcomeUnknownException extends RuntimeException {
    public PaymentOutcomeUnknownException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

~~~java
// application/error/PaymentProviderUnavailableException.java
package com.acme.learning.application.error;

public final class PaymentProviderUnavailableException extends RuntimeException {
    public PaymentProviderUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

| Tình huống | Kết quả phía trong |
| --- | --- |
| Provider xác nhận authorization thành công | Authorized |
| Provider từ chối thanh toán | Declined |
| Cần xác thực 3-D Secure hoặc hành động khách hàng | RequiresAction |
| Cùng idempotency key nhưng payload khác | IdempotencyConflict |
| Biết request chưa được gửi do lỗi kết nối | PaymentProviderUnavailableException |
| Request có thể đã được xử lý nhưng response bị mất | PaymentOutcomeUnknownException |

Không chuyển mọi exception thành Declined. Không retry một lệnh thanh toán không rõ kết quả bằng key mới: điều đó có thể tạo authorization trùng. Dùng lại key ổn định để truy vấn/retry theo contract provider hoặc đưa lệnh vào quy trình reconciliation.

## 5. Adapter Alpha dịch API của provider sang port

Giả sử SDK Alpha trả các trạng thái APPROVED, REFUSED, ACTION_REQUIRED; các exception của SDK chỉ tồn tại ở adapter.

~~~java
// adapter/out/payment/alpha/ProviderAlphaPaymentAdapter.java
package com.acme.learning.adapter.out.payment.alpha;

import com.acme.learning.application.model.AuthorizePaymentCommand;
import com.acme.learning.application.model.PaymentMethodReference;
import com.acme.learning.application.port.out.*;
import com.acme.learning.application.error.*;

public final class ProviderAlphaPaymentAdapter
        implements PaymentAuthorizationPort {
    private final AlphaPaymentsClient client;
    private final AlphaPaymentMethodResolver paymentMethods;

    public ProviderAlphaPaymentAdapter(
            AlphaPaymentsClient client,
            AlphaPaymentMethodResolver paymentMethods) {
        this.client = client;
        this.paymentMethods = paymentMethods;
    }

    @Override
    public PaymentAuthorizationResult authorize(
            AuthorizePaymentCommand command) {
        try {
            var response = client.authorize(
                    command.amount().minorUnits(),
                    command.amount().currency().getCurrencyCode(),
                    paymentMethods.resolve(command.paymentMethodReference()),
                    command.idempotencyKey(),
                    command.orderId());

            return switch (response.status()) {
                case APPROVED ->
                        new PaymentAuthorizationResult.Authorized(
                                response.authorizationReference());
                case REFUSED ->
                        new PaymentAuthorizationResult.Declined(
                                mapDecline(response.declineCode()));
                case ACTION_REQUIRED ->
                        new PaymentAuthorizationResult.RequiresAction(
                                response.actionUrl());
            };
        } catch (AlphaTimeoutException ex) {
            throw new PaymentOutcomeUnknownException(
                    "Alpha authorization outcome is unknown", ex);
        } catch (AlphaConnectionException ex) {
            throw new PaymentProviderUnavailableException(
                    "Alpha payment service is unavailable", ex);
        }
    }

    private DeclineReason mapDecline(String providerCode) {
        return switch (providerCode) {
            case "FUNDS_LOW" -> DeclineReason.INSUFFICIENT_FUNDS;
            case "CARD_INVALID" -> DeclineReason.PAYMENT_METHOD_INVALID;
            case "DO_NOT_HONOR" -> DeclineReason.DO_NOT_HONOR;
            default -> DeclineReason.OTHER;
        };
    }
}
~~~

Adapter-specific resolver example:

~~~java
package com.acme.learning.adapter.out.payment.alpha;

import com.acme.learning.application.model.PaymentMethodReference;

interface AlphaPaymentMethodResolver {
    String resolve(PaymentMethodReference reference);
}
~~~

Adapter phải biết chắc AlphaConnectionException xảy ra trước khi request được gửi mới map thành PaymentProviderUnavailableException. Nếu request có thể đã đến provider, lỗi đó phải được phân loại là outcome chưa xác định.

`AlphaPaymentsClient`, `AlphaTimeoutException` và response type là các type minh họa thuộc SDK/provider. Chúng không được import vào Application hoặc Domain. Adapter dịch enum, amount, idempotency và exception theo contract đã thống nhất.

Không trả nguyên response cho Use Case. Provider có thể thêm field, đổi tên field hoặc chứa dữ liệu nhạy cảm; adapter chỉ lấy phần lõi cần dùng.

## 6. Adapter Beta có thể khác API nhưng phải giữ cùng ngữ nghĩa

Provider Beta có thể dùng CAPTURE_READY, REJECTED và CHALLENGE, tên field khác và amount tính theo decimal. Adapter phải đổi cách biểu diễn nhưng giữ chính xác đơn vị và ý nghĩa:

~~~java
// adapter/out/payment/beta/ProviderBetaPaymentAdapter.java
package com.acme.learning.adapter.out.payment.beta;

import com.acme.learning.application.model.AuthorizePaymentCommand;
import com.acme.learning.application.model.PaymentMethodReference;
import com.acme.learning.application.port.out.*;
import java.math.BigDecimal;
import java.util.Currency;

public final class ProviderBetaPaymentAdapter
        implements PaymentAuthorizationPort {
    private final BetaPaymentsClient client;
    private final BetaPaymentMethodResolver paymentMethods;

    public ProviderBetaPaymentAdapter(
            BetaPaymentsClient client,
            BetaPaymentMethodResolver paymentMethods) {
        this.client = client;
        this.paymentMethods = paymentMethods;
    }

    @Override
    public PaymentAuthorizationResult authorize(
            AuthorizePaymentCommand command) {
        Currency currency = command.amount().currency();
        int fractionDigits = currency.getDefaultFractionDigits();
        if (fractionDigits < 0) {
            throw new IllegalArgumentException("UNSUPPORTED_CURRENCY");
        }
        BigDecimal providerAmount = BigDecimal.valueOf(
                command.amount().minorUnits(), fractionDigits);

        var response = client.reserve(
                providerAmount,
                currency.getCurrencyCode(),
                paymentMethods.resolve(command.paymentMethodReference()),
                command.idempotencyKey());

        return switch (response.outcome()) {
            case CAPTURE_READY ->
                    new PaymentAuthorizationResult.Authorized(
                            response.reserveId());
            case REJECTED ->
                    new PaymentAuthorizationResult.Declined(
                            mapReason(response.reason()));
            case CHALLENGE ->
                    new PaymentAuthorizationResult.RequiresAction(
                            response.redirectUri());
        };
    }

    private DeclineReason mapReason(String reason) {
        return switch (reason) {
            case "BALANCE_TOO_LOW" -> DeclineReason.INSUFFICIENT_FUNDS;
            case "INVALID_INSTRUMENT" -> DeclineReason.PAYMENT_METHOD_INVALID;
            default -> DeclineReason.OTHER;
        };
    }
}
~~~

~~~java
package com.acme.learning.adapter.out.payment.beta;

import com.acme.learning.application.model.PaymentMethodReference;

interface BetaPaymentMethodResolver {
    String resolve(PaymentMethodReference reference);
}
~~~

Đoạn code rút gọn phần xử lý exception và chuyển decimal; adapter thực tế phải áp dụng cùng quy tắc timeout/unknown outcome như Alpha. Không xem CAPTURE_READY là đã capture nếu port chỉ hứa authorization. **Tên trạng thái bên provider không quyết định ngữ nghĩa của hệ thống.**

Alpha minh họa API nhận minor units; Beta minh họa API nhận decimal. Việc đổi đơn vị phải dựa trên exponent của currency được hỗ trợ, không dùng phép chia cố định cho 100. Với currency không có minor unit hoặc provider không hỗ trợ, adapter phải từ chối rõ ràng.

## 7. Đánh giá giới hạn tương đương hành vi

Lập bảng so sánh theo từng bảo đảm mà Use Case cần:

| Hành vi | Alpha | Beta | Cách đánh giá |
| --- | --- | --- | --- |
| Authorize số tiền và currency | Có | Có | Cùng minor-unit semantics |
| Decline | Có | Có | Map về nhóm reason ổn định |
| Customer action/3DS | Có | Có | Kiểm tra URL, expiry và callback |
| Idempotency | Theo key | Theo key | Xác minh phạm vi, thời hạn và payload conflict |
| Unknown outcome sau timeout | Có thể | Có thể | Có query/reconciliation theo key |
| Partial capture | Có | Có giới hạn | Chỉ expose khi contract có thể bảo đảm |
| Partial refund | Có | Không | Capability gap, không giả lập thành công |
| Webhook | Event A | Event B | Verify signature, dedupe và map event |

Có ba mức:

- **Tương đương:** adapter thực hiện cùng hành vi và bảo đảm mà Application dựa vào.
- **Tương đương có điều kiện:** hành vi chỉ đúng với một cấu hình, currency, loại thẻ hoặc quy trình cụ thể; điều kiện phải được kiểm tra và công bố.
- **Không tương đương:** provider không hỗ trợ hoặc không thể bảo đảm semantics cần thiết. Không được âm thầm giả lập một kết quả khác.

Đừng so sánh chỉ theo HTTP status hoặc tên endpoint. Hãy so sánh **side effect, tính lặp an toàn, thời điểm hoàn tất, khả năng đối soát, dữ liệu trả về và failure mode**.

## 8. Xử lý capability không có ở provider thay thế

Nếu Use Case chỉ cần authorization, hãy giữ port ở phạm vi đó. Nếu nghiệp vụ cần partial capture hoặc refund, định nghĩa capability rõ ràng:

~~~java
public interface PartialRefundPort {
    RefundResult refundPartially(
            String internalPaymentId, long amountMinorUnits, String currency);
}
~~~

Composition Root phải xác nhận provider được chọn có capability mà Use Case đang bật. Có thể từ chối cấu hình khi khởi động nếu capability bắt buộc không có, không bật workflow phụ thuộc capability đó, hoặc dùng một quy trình thay thế đã được nghiệp vụ chấp nhận và kiểm thử riêng.

Không trả Refunded nếu adapter chỉ tạo yêu cầu refund nhưng provider chưa xác nhận; dùng trạng thái RefundPending nếu contract thực sự bất đồng bộ. Không biến “không hỗ trợ” thành một giá trị mặc định trông giống thành công.

## 9. Composition Root chọn adapter

Cấu hình chọn provider thuộc vòng ngoài:

~~~java
@Configuration
public class PaymentConfiguration {
    @Bean
    @ConditionalOnProperty(name = "payments.provider", havingValue = "alpha")
    PaymentAuthorizationPort alphaPaymentPort(
            AlphaPaymentsClient client, AlphaPaymentMethodResolver resolver) {
        return new ProviderAlphaPaymentAdapter(client, resolver);
    }

    @Bean
    @ConditionalOnProperty(name = "payments.provider", havingValue = "beta")
    PaymentAuthorizationPort betaPaymentPort(
            BetaPaymentsClient client, BetaPaymentMethodResolver resolver) {
        return new ProviderBetaPaymentAdapter(client, resolver);
    }
}
~~~

Application chỉ inject PaymentAuthorizationPort; không đọc property, environment variable hoặc ApplicationContext để tự chọn provider. Cấu hình cần fail fast nếu provider không hợp lệ hoặc thiếu credential/capability bắt buộc. Chỉ bean của provider được chọn mới được tạo, tránh yêu cầu credential của provider không hoạt động.

Khi cần nhiều provider cùng tồn tại, Composition Root có thể tạo registry/router theo tenant hoặc payment method. Quy tắc chọn phải nằm ngoài Domain và được kiểm thử như cấu hình bảo mật/hoạt động, tránh để caller tùy ý truyền tên provider vào command.

## 10. Contract test dùng chung cho mọi adapter

Một contract suite xác minh hành vi mà mọi implementation phải tuân thủ. Mỗi adapter chạy cùng bộ test với fixture riêng.

~~~java
abstract class PaymentAuthorizationContractTest {
    protected abstract PaymentAuthorizationPort gateway();
    protected abstract PaymentContractFixture fixture();

    @Test
    void returnsAuthorizedForApprovedPayment() {
        var result = gateway().authorize(fixture().approvedCommand());

        assertInstanceOf(
                PaymentAuthorizationResult.Authorized.class, result);
    }

    @Test
    void repeatedCommandWithSameKeyDoesNotCreateSecondAuthorization() {
        var command = fixture().approvedCommand();

        var first = gateway().authorize(command);
        var second = gateway().authorize(command);

        assertEquals(first, second);
        assertEquals(1, fixture().authorizationCount(command.idempotencyKey()));
    }

    @Test
    void sameKeyWithDifferentPayloadIsRejected() {
        var original = fixture().approvedCommand();
        gateway().authorize(original);

        var changed = fixture().sameKeyWithDifferentAmount(original);
        var result = gateway().authorize(changed);

        assertInstanceOf(
                PaymentAuthorizationResult.IdempotencyConflict.class, result);
    }

    @Test
    void declinedPaymentIsNotReportedAsAuthorized() {
        var result = gateway().authorize(fixture().declinedCommand());

        assertInstanceOf(
                PaymentAuthorizationResult.Declined.class, result);
    }
}
~~~

Provider Alpha và Beta có test class kế thừa contract suite, cung cấp adapter và fixture riêng. Chạy suite ở hai mức:

1. **Adapter unit/contract test:** dùng fake SDK client để kiểm tra mapping, idempotency forwarding, exception translation và amount conversion.
2. **Provider sandbox contract test:** gọi sandbox thật để xác minh hành vi provider, webhook, retry, action flow và các giới hạn thực tế.

Fake không chứng minh provider thật tuân thủ contract. Sandbox cũng không chứng minh mọi tình huống production; cần ghi lại các giả định và kiểm tra định kỳ.

## 11. Test riêng các khác biệt và failure mode

Ngoài contract suite chung, mỗi adapter cần test các chi tiết đặc thù:

~~~java
@Test
void alphaTimeoutAfterSubmissionIsOutcomeUnknown() {
    when(client.authorize(anyLong(), anyString(), anyString(),
            anyString(), anyString()))
            .thenThrow(new AlphaTimeoutException("response timed out"));

    var adapter = new ProviderAlphaPaymentAdapter(
            client, reference -> "provider-token");

    assertThrows(
            PaymentOutcomeUnknownException.class,
            () -> adapter.authorize(command));
}
~~~

~~~java
@Test
void betaMapsProviderDeclineToStableReason() {
    when(client.reserve(any(BigDecimal.class), anyString(), anyString(), anyString()))
            .thenReturn(BetaResponse.rejected("BALANCE_TOO_LOW"));

    var result = new ProviderBetaPaymentAdapter(
            client, reference -> "provider-token").authorize(command);

    var declined = assertInstanceOf(
            PaymentAuthorizationResult.Declined.class, result);
    assertEquals(DeclineReason.INSUFFICIENT_FUNDS, declined.reason());
}
~~~

Cần thêm test cho currency không được hỗ trợ; rounding/precision và giới hạn amount; key idempotency hết hạn hoặc khác scope; duplicate webhook và webhook sai chữ ký; provider trả trạng thái chưa cuối cùng; rate limit, timeout trước gửi và timeout sau gửi; capability không được hỗ trợ phải fail rõ ràng.

## 12. Webhook và định danh ngoài không được rò vào Domain

Webhook là inbound adapter khác. Nó phải xác minh chữ ký, timestamp/replay policy, parse event của provider rồi chuyển thành command/event trung lập. Không để Domain nhận AlphaPaymentSucceededEvent.

Dùng internal payment ID trong nghiệp vụ; lưu mapping tới provider account/reference ở integration persistence. Khi đổi provider, reference cũ vẫn cần để đối soát giao dịch lịch sử. Không giả định ID của provider mới thay thế được ID cũ.

Webhook có thể được gửi lặp hoặc sai thứ tự. Cần dedupe theo event ID/provider scope, kiểm tra trạng thái hợp lệ trước khi chuyển đổi và bảo vệ transition bằng version/transaction. Không nhận một webhook chỉ vì body nói payment_succeeded; phải xác minh nguồn và đối chiếu payment/order/amount/currency.

## 13. Quy trình thay provider có kiểm soát

1. **Inventory contract:** liệt kê hành vi Application thật sự dùng, failure mode, idempotency và capabilities.
2. **Capability assessment:** lập bảng provider cũ/mới; đánh dấu tương đương, có điều kiện hoặc không hỗ trợ.
3. **Implement adapter:** dịch API, status, money, exception và webhook sang port hiện tại.
4. **Run shared contract tests:** cùng bộ test chạy trên cả adapter cũ và mới.
5. **Run sandbox tests:** xác minh hành vi bên ngoài, callback, timeout và đối soát.
6. **Prepare data mapping:** giữ internal ID, map external references, xử lý payment đang pending và lịch sử.
7. **Configure Composition Root:** chọn adapter bằng cấu hình có kiểm tra capability.
8. **Canary có kiểm soát:** chuyển một nhóm giao dịch phù hợp; theo dõi decline, timeout, duplicate, latency và reconciliation.
9. **Switch và reconcile:** không gửi cùng một lệnh charge sang cả hai provider chỉ để so sánh; đối soát giao dịch đang bay trước khi chuyển tiếp.
10. **Rollback có điều kiện:** xác định giao dịch nào tiếp tục được quản lý bởi provider cũ; không đổi adapter giữa chừng cho một authorization đang pending nếu chưa có quy trình tương ứng.

Thay provider là thay đổi tích hợp có thể ảnh hưởng dữ liệu và giao dịch đang tồn tại. Việc chọn adapter lúc khởi động đơn giản; **di trú external reference, webhook và trạng thái đang xử lý mới là phần cần kế hoạch rõ**.

## 14. Anti-pattern cần tránh

| Anti-pattern | Rủi ro | Cách sửa |
| --- | --- | --- |
| Application gọi SDK trực tiếp | Provider lock-in | Output port + adapter |
| Port phản chiếu nguyên API provider | Hợp đồng phía trong bị vendor chi phối | Định nghĩa capability theo nhu cầu nghiệp vụ |
| Map mọi lỗi thành Declined | Che timeout/outage | Phân biệt business outcome và technical failure |
| Timeout tạo idempotency key mới | Charge trùng | Giữ key ổn định, query/reconcile |
| Adapter trả raw provider response | Rò schema và dữ liệu nhạy cảm | Map sang model trung lập |
| Giả lập capability không hỗ trợ | Báo thành công sai | Fail fast hoặc expose capability riêng |
| Chỉ test bằng mock | Không thấy khác biệt provider thật | Sandbox contract/integration tests |
| So sánh status code để kết luận tương đương | Khác semantics | Test side effect và invariant |
| Gửi một charge tới hai provider | Double charge | Canary theo cohort, không dual-submit |
| Xóa external ID cũ khi migrate | Mất khả năng đối soát | Giữ mapping và lịch sử |

## 15. Checklist review

- [ ] Port do Application sở hữu và mô tả capability nghiệp vụ.
- [ ] Domain/Application không import SDK, DTO hoặc exception của provider.
- [ ] Mỗi adapter map amount, currency, status, decline và action theo cùng contract.
- [ ] Phân biệt decline, unavailable và outcome chưa xác định.
- [ ] Idempotency key ổn định; payload khác với cùng key bị từ chối.
- [ ] Capability gap được công bố và xử lý fail fast.
- [ ] Provider-specific reference được lưu ở integration boundary.
- [ ] Webhook được xác minh chữ ký, chống replay/duplicate và map sang event trung lập.
- [ ] Shared contract tests chạy với từng adapter.
- [ ] Có sandbox/integration tests cho timeout, retry, webhook và reconciliation.
- [ ] Composition Root chọn adapter; Use Case không tự đọc config.
- [ ] Có kế hoạch cho giao dịch pending, external ID, canary, rollback và đối soát.

## 16. Tổng kết

Thay nhà cung cấp thành công khi adapter mới đáp ứng **cùng hợp đồng hành vi mà Application dựa vào**, không chỉ khi nó implement cùng interface.

- Port mô tả capability và bảo đảm nghiệp vụ.
- Adapter dịch model, trạng thái, exception và API riêng của provider.
- Contract tests xác minh hành vi chung; sandbox tests xác minh tích hợp thật.
- Capability gap phải được công bố, không giả lập thành thành công.
- Idempotency, webhook, timeout và unknown outcome cần semantics rõ ràng.
- Composition Root chọn adapter; migration plan bảo vệ giao dịch đang xử lý và dữ liệu tham chiếu lịch sử.

Câu hỏi review cuối cùng: **“Nếu đổi adapter ngay hôm nay, Use Case có nhận cùng kết quả và bảo đảm trong các trường hợp thành công, từ chối, retry, timeout và webhook lặp hay không; và nếu provider mới thiếu một capability, hệ thống có phát hiện trước khi bật luồng phụ thuộc capability đó không?”** Contract test và capability assessment phải trả lời được cả hai phần.
