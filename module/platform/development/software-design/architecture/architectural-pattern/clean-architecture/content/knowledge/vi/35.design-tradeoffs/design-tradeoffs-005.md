# Chọn abstraction ổn định mà không thiết kế trước mọi khả năng thay nhà cung cấp

## 1. Trừu tượng hóa điểm biến động, không dự đoán mọi tương lai

Khi ứng dụng gọi cổng thanh toán, email, lưu trữ tệp hoặc dịch vụ vận chuyển, nhà cung cấp có thể thay đổi. Nếu use case gọi trực tiếp SDK của nhà cung cấp, chính sách nghiệp vụ sẽ phụ thuộc vào API, kiểu dữ liệu và exception bên ngoài. Khi đổi nhà cung cấp, thay đổi có thể lan vào nhiều use case.

Một abstraction tốt đặt ranh giới quanh **khả năng nghiệp vụ mà ứng dụng cần**. Ví dụ, use case cần “ủy quyền thanh toán” (authorize payment), không cần biết nhà cung cấp gọi thao tác đó là createCharge, authorizeTransaction hay reserveFunds.

Mục tiêu không phải xây dựng một interface tổng quát cho mọi nhà cung cấp có thể xuất hiện. Mục tiêu là giữ cho chính sách bên trong ổn định trong khi adapter bên ngoài chịu trách nhiệm chuyển đổi giao thức cụ thể.

```mermaid
flowchart LR
    UC["AuthorizePayment use case"]
    PORT["PaymentAuthorizer<br/>business capability"]
    ADAPTER["ProviderPaymentAdapter"]
    SDK["Provider SDK / HTTP API"]
    UC --> PORT
    ADAPTER -. implements .-> PORT
    ADAPTER --> SDK
```

Bài thuộc chương **Đánh đổi thiết kế** của module SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE. Module tập trung tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule; người học thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

Sau bài này, bạn có thể xác định abstraction theo nhu cầu hiện tại của use case, thiết kế port trung lập với nhà cung cấp, ánh xạ khác biệt trong adapter và đánh giá khi nào nên mở rộng interface hay trì hoãn thiết kế.

## 2. Chọn ranh giới dựa trên điều ổn định

Trước khi tạo interface, trả lời ba câu hỏi:

1. **Ứng dụng đang cần khả năng nào?** Viết bằng ngôn ngữ nghiệp vụ: authorize payment, gửi thông báo, lưu tài liệu.
2. **Điều gì có khả năng thay đổi bên ngoài?** SDK, endpoint, authentication, schema, mã lỗi, timeout và giới hạn của provider.
3. **Quy tắc nào phải giữ nguyên khi provider đổi?** Ví dụ, một khoản thanh toán được coi là AUTHORIZED hay DECLINED; chính sách retry và idempotency thuộc về ai.

Đặt port tại application boundary nếu use case cần khả năng đó. Đặt chi tiết chuyển đổi tại adapter. Interface nên phản ánh ngôn ngữ của ứng dụng và chỉ chứa thao tác mà use case thực sự cần.

| Quyết định | Dấu hiệu phù hợp |
| --- | --- |
| Tạo port ngay | Use case phụ thuộc một hệ thống ngoài có giao thức/SDK dễ thay đổi; cần cô lập lỗi, kiểm thử hoặc chính sách retry |
| Dùng implementation trực tiếp tạm thời | Thao tác nội bộ nhỏ, ổn định, chưa có ranh giới thay đổi đáng kể và abstraction chỉ chuyển tiếp một method vô nghĩa |
| Mở rộng port hiện có | Có yêu cầu nghiệp vụ mới cùng thuộc một capability và có contract rõ |
| Tạo port riêng | Capability mới có vòng đời, lỗi, quyền hạn hoặc ngữ nghĩa khác; ép chung sẽ làm interface khó hiểu |
| Trì hoãn interface tổng quát | Chưa có yêu cầu cụ thể cho các operation hoặc provider giả định |

Không cần chờ có hai nhà cung cấp mới tạo port. Một boundary rõ ràng với hệ thống ngoài đã có thể đáng giá. Nhưng cũng không nên tạo interface cho mọi class chỉ để tăng số lượng abstraction.

## 3. Ví dụ: port ủy quyền thanh toán

Use case chỉ cần gửi yêu cầu thanh toán và nhận kết quả nghiệp vụ. Contract không chứa kiểu request/response của SDK, HTTP status, tên class provider hay exception của thư viện.

### 3.1. Application contract

```java
// example/application/AuthorizationRequest.java
package example.application;

public record AuthorizationRequest(
        String orderId,
        long amountMinor,
        String currency,
        String paymentMethodReference) {

    public AuthorizationRequest {
        if (orderId == null || orderId.isBlank()
                || amountMinor <= 0
                || currency == null || !currency.matches("[A-Z]{3}")
                || paymentMethodReference == null
                || paymentMethodReference.isBlank()) {
            throw new IllegalArgumentException(
                    "Yêu cầu ủy quyền thanh toán không hợp lệ");
        }
    }
}
```

```java
// example/application/AuthorizationOutcome.java
package example.application;

public enum AuthorizationOutcome {
    AUTHORIZED,
    DECLINED
}
```

```java
// example/application/AuthorizationResult.java
package example.application;

public record AuthorizationResult(
        AuthorizationOutcome outcome,
        String authorizationReference) {}
```

```java
// example/application/PaymentAuthorizer.java
package example.application;

/** Output port diễn tả capability mà use case cần. */
public interface PaymentAuthorizer {
    AuthorizationResult authorize(AuthorizationRequest request);
}
```

```java
// example/application/AuthorizePaymentInputPort.java
package example.application;

public interface AuthorizePaymentInputPort {
    AuthorizationResult execute(AuthorizationRequest request);
}
```

```java
// example/application/PaymentProviderUnavailable.java
package example.application;

public final class PaymentProviderUnavailable extends RuntimeException {
    public PaymentProviderUnavailable(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Authorization reference là giá trị opaque để lưu/tra cứu khi cần; application không phân tích cấu trúc của nó. Nếu use case cần capture, refund hoặc void, hãy xác định contract nghiệp vụ cho từng capability khi có yêu cầu thực tế.

### 3.2. Use case chỉ phụ thuộc port

```java
// example/application/AuthorizePaymentInteractor.java
package example.application;

import java.util.Objects;

public final class AuthorizePaymentInteractor
        implements AuthorizePaymentInputPort {
    private final PaymentAuthorizer authorizer;

    public AuthorizePaymentInteractor(PaymentAuthorizer authorizer) {
        this.authorizer = Objects.requireNonNull(authorizer);
    }

    @Override
    public AuthorizationResult execute(AuthorizationRequest request) {
        Objects.requireNonNull(request, "request");
        return authorizer.authorize(request);
    }
}
```

Trong ứng dụng thực, interactor có thể còn kiểm tra trạng thái order, giới hạn thanh toán, ghi kết quả hoặc phát event qua các port khác. Ví dụ giữ trọng tâm ở một boundary: use case yêu cầu capability thanh toán và nhận kết quả theo contract của ứng dụng.

### 3.3. Adapter ánh xạ giao thức provider

Adapter có thể dùng một client nội bộ để bọc SDK/HTTP. Các kiểu ProviderAuthorizationResponse và ProviderCommunicationException chỉ tồn tại ở package adapter:

```java
// example/adapter/payment/ProviderAuthorizationResponse.java
package example.adapter.payment;

public record ProviderAuthorizationResponse(
        String transactionReference,
        String resultCode) {}
```

```java
// example/adapter/payment/ProviderClient.java
package example.adapter.payment;

public interface ProviderClient {
    ProviderAuthorizationResponse authorize(
            String paymentMethodReference,
            long amountMinor,
            String currency,
            String merchantReference);
}
```

```java
// example/adapter/payment/ProviderCommunicationException.java
package example.adapter.payment;

public final class ProviderCommunicationException extends RuntimeException {
    public ProviderCommunicationException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
// example/adapter/payment/ProviderPaymentAdapter.java
package example.adapter.payment;

import example.application.AuthorizationOutcome;
import example.application.AuthorizationRequest;
import example.application.AuthorizationResult;
import example.application.PaymentAuthorizer;
import example.application.PaymentProviderUnavailable;
import java.util.Objects;

public final class ProviderPaymentAdapter implements PaymentAuthorizer {
    private final ProviderClient client;

    public ProviderPaymentAdapter(ProviderClient client) {
        this.client = Objects.requireNonNull(client);
    }

    @Override
    public AuthorizationResult authorize(AuthorizationRequest request) {
        final ProviderAuthorizationResponse response;
        try {
            response = client.authorize(
                    request.paymentMethodReference(),
                    request.amountMinor(),
                    request.currency(),
                    request.orderId());
        } catch (ProviderCommunicationException ex) {
            throw new PaymentProviderUnavailable(
                    "Không thể liên hệ dịch vụ thanh toán", ex);
        }

        if (response == null || response.resultCode() == null) {
            throw new PaymentProviderUnavailable(
                    "Dịch vụ thanh toán trả phản hồi không hợp lệ", null);
        }

        return switch (response.resultCode()) {
            case "APPROVED" -> {
                if (response.transactionReference() == null
                        || response.transactionReference().isBlank()) {
                    throw new PaymentProviderUnavailable(
                            "Phản hồi chấp thuận thiếu mã giao dịch", null);
                }
                yield new AuthorizationResult(
                        AuthorizationOutcome.AUTHORIZED,
                        response.transactionReference());
            }
            case "DECLINED" -> new AuthorizationResult(
                    AuthorizationOutcome.DECLINED, null);
            default -> throw new PaymentProviderUnavailable(
                    "Dịch vụ thanh toán trả mã kết quả chưa hỗ trợ", null);
        };
    }
}
```

Các mã APPROVED/DECLINED chỉ là giao thức minh họa. Adapter production phải ánh xạ theo tài liệu thật của provider, bao gồm timeout, authentication, idempotency key và cách phân biệt decline với lỗi kỹ thuật. Không biến mọi response lạ thành DECLINED: lỗi protocol không đồng nghĩa khách hàng bị từ chối thanh toán.

ProviderClient là contract nội bộ của adapter trong ví dụ để cô lập lời gọi SDK/HTTP và làm test mapping đơn giản. Implementation thật của nó phải chuyển exception riêng của SDK thành ProviderCommunicationException. Nếu lớp này không tạo thêm giá trị (chẳng hạn chỉ bọc một method không có logic), có thể dùng client cụ thể trực tiếp trong ProviderPaymentAdapter; không cần tạo thêm abstraction chỉ để có thêm interface.

Điểm quan trọng là use case chỉ thấy AUTHORIZED, DECLINED hoặc lỗi application ổn định. Khi provider đổi mã response hoặc SDK, phần chuyển đổi nằm trong adapter.

## 4. Kiểm thử contract thay vì kiểm thử tên provider

Abstraction có giá trị khi contract của nó được bảo vệ bằng test. Có hai lớp test khác nhau:

- **Use case test:** xác nhận ứng dụng gửi đúng yêu cầu và xử lý kết quả theo business contract.
- **Adapter test:** xác nhận adapter chuyển đổi request/response và lỗi provider đúng contract đó.

### 4.1. Test use case bằng fake port

```java
// test/example/application/AuthorizePaymentInteractorTest.java
package example.application;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AuthorizePaymentInteractorTest {
    private static final AuthorizationRequest REQUEST =
            new AuthorizationRequest("ORDER-42", 125_000,
                    "VND", "pm-ref-7");

    @Test
    void passesBusinessRequestToAuthorizerAndReturnsOutcome() {
        class FakeAuthorizer implements PaymentAuthorizer {
            AuthorizationRequest received;

            @Override
            public AuthorizationResult authorize(AuthorizationRequest request) {
                received = request;
                return new AuthorizationResult(
                        AuthorizationOutcome.AUTHORIZED, "auth-123");
            }
        }
        var fake = new FakeAuthorizer();
        var useCase = new AuthorizePaymentInteractor(fake);

        AuthorizationResult result = useCase.execute(REQUEST);

        assertEquals(REQUEST, fake.received);
        assertEquals(AuthorizationOutcome.AUTHORIZED, result.outcome());
        assertEquals("auth-123", result.authorizationReference());
    }

    @Test
    void preservesDeclinedBusinessOutcome() {
        PaymentAuthorizer fake = request ->
                new AuthorizationResult(AuthorizationOutcome.DECLINED, null);
        var useCase = new AuthorizePaymentInteractor(fake);

        AuthorizationResult result = useCase.execute(REQUEST);

        assertEquals(AuthorizationOutcome.DECLINED, result.outcome());
        assertNull(result.authorizationReference());
    }
}
```

Test không biết provider nào được sử dụng. Nhờ vậy, có thể thay fake bằng adapter khác mà không phải viết lại test chính sách application.

### 4.2. Test adapter mapping

```java
// test/example/adapter/payment/ProviderPaymentAdapterTest.java
package example.adapter.payment;

import example.application.AuthorizationOutcome;
import example.application.AuthorizationRequest;
import example.application.PaymentProviderUnavailable;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ProviderPaymentAdapterTest {
    private final AuthorizationRequest request =
            new AuthorizationRequest("ORDER-42", 125_000,
                    "VND", "pm-ref-7");

    @Test
    void mapsProviderApprovalToApplicationOutcome() {
        ProviderClient client = (method, amount, currency, reference) -> {
            assertEquals("pm-ref-7", method);
            assertEquals(125_000L, amount);
            assertEquals("VND", currency);
            assertEquals("ORDER-42", reference);
            return new ProviderAuthorizationResponse("provider-tx-9", "APPROVED");
        };
        var adapter = new ProviderPaymentAdapter(client);

        var result = adapter.authorize(request);

        assertEquals(AuthorizationOutcome.AUTHORIZED, result.outcome());
        assertEquals("provider-tx-9", result.authorizationReference());
    }

    @Test
    void mapsProviderDeclineWithoutLeakingProviderCode() {
        ProviderClient client = (method, amount, currency, reference) ->
                new ProviderAuthorizationResponse(null, "DECLINED");
        var adapter = new ProviderPaymentAdapter(client);

        var result = adapter.authorize(request);

        assertEquals(AuthorizationOutcome.DECLINED, result.outcome());
        assertNull(result.authorizationReference());
    }

    @Test
    void translatesTransportFailureToStableApplicationException() {
        ProviderClient client = (method, amount, currency, reference) -> {
            throw new ProviderCommunicationException("timeout", null);
        };
        var adapter = new ProviderPaymentAdapter(client);

        assertThrows(
                PaymentProviderUnavailable.class,
                () -> adapter.authorize(request));
    }

    @Test
    void rejectsUnknownProviderResultAsIntegrationFailure() {
        ProviderClient client = (method, amount, currency, reference) ->
                new ProviderAuthorizationResponse(null, "WAITING_FOR_REVIEW");
        var adapter = new ProviderPaymentAdapter(client);

        assertThrows(
                PaymentProviderUnavailable.class,
                () -> adapter.authorize(request));
    }

    @Test
    void rejectsApprovedResponseWithoutTransactionReference() {
        ProviderClient client = (method, amount, currency, reference) ->
                new ProviderAuthorizationResponse(" ", "APPROVED");
        var adapter = new ProviderPaymentAdapter(client);

        assertThrows(
                PaymentProviderUnavailable.class,
                () -> adapter.authorize(request));
    }
}
```

Những test này kiểm tra mapping ở adapter. Khi kết nối provider thật, bổ sung contract/integration test với sandbox hoặc mock HTTP server để kiểm tra serialization, authentication, timeout, status code, retry và idempotency. Unit test không chứng minh API bên ngoài vẫn giữ nguyên hợp đồng.

## 5. Khi nào abstraction trở nên quá rộng?

Một interface như UniversalPaymentProvider có thể nhanh chóng chứa authorize, capture, void, refund, partial refund, dispute, settlement, payout, tokenization, webhook verification và reconciliation; kèm hàng chục tham số tùy chọn hoặc Map để chứa mọi khác biệt.

Nếu use case hiện tại chỉ cần authorize, interface đó buộc mọi implementation giả định về các capability chưa được dùng. Adapter có thể phải ném UnsupportedOperationException, trả dữ liệu rỗng hoặc giả lập semantics không tồn tại ở provider. Khi ấy abstraction che giấu khác biệt thay vì cô lập chúng.

Ưu tiên interface nhỏ theo capability:

| Nhu cầu thực tế | Port có thể định nghĩa |
| --- | --- |
| Ủy quyền tiền trên phương thức thanh toán | PaymentAuthorizer |
| Thu tiền đã được ủy quyền | PaymentCapturer |
| Hoàn tiền một giao dịch | PaymentRefunder |
| Xác minh webhook đến | PaymentWebhookVerifier |

Chỉ thêm port khi có use case cần capability đó. Nếu một provider không hỗ trợ một capability, biểu diễn điều đó bằng contract rõ ràng hoặc chọn adapter phù hợp; đừng ép mọi provider giả vờ có cùng hành vi.

## 6. Đánh giá chi phí và lợi ích

Abstraction có chi phí: thêm interface, adapter, mapping, cấu hình, test và đôi khi mất khả năng tận dụng tính năng riêng của provider. Nó có lợi khi cô lập một điểm biến động có tác động đáng kể.

| Tiêu chí | Abstraction có ích khi… | Có thể trì hoãn khi… |
| --- | --- | --- |
| Volatility | SDK/API thường đổi hoặc provider có thể được thay | Chi tiết ổn định, thay đổi hiếm và ít tác động |
| Business semantics | Có capability nghiệp vụ rõ ràng, độc lập giao thức | Interface chỉ chuyển tiếp method của SDK |
| Testability | Cần thay dependency ngoài bằng fake để test use case | Dependency là helper thuần, không có boundary thực |
| Provider differences | Adapter có thể ánh xạ khác biệt về cùng contract | Khác biệt làm thay đổi chính sách nghiệp vụ và chưa có quyết định domain |
| Cost | Chi phí đổi provider/kiểm thử lỗi hiện tại đáng kể | Chi phí duy trì abstraction lớn hơn rủi ro thay đổi |

Một phép thử thực tế: nếu thay provider, liệu chỉ adapter và composition root cần đổi, còn use case/domain giữ nguyên? Nếu câu trả lời là có và contract phản ánh đúng nghiệp vụ, abstraction đang nằm ở vị trí hợp lý.

Nếu hai provider có semantics khác nhau đến mức use case phải xử lý hai luồng nghiệp vụ riêng, đừng che chúng dưới một interface giả vờ giống nhau. Đưa khác biệt có ý nghĩa nghiệp vụ vào policy/use case, hoặc định nghĩa capability riêng cho từng luồng.

## 7. Dùng composition root để chọn implementation

Việc chọn provider là cấu hình ở vòng ngoài. Ví dụ, ứng dụng dùng một adapter được chọn theo cấu hình triển khai:

```java
// example/bootstrap/PaymentConfiguration.java
package example.bootstrap;

import example.adapter.payment.ProviderClient;
import example.adapter.payment.ProviderPaymentAdapter;
import example.application.PaymentAuthorizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PaymentConfiguration {
    @Bean
    PaymentAuthorizer paymentAuthorizer(ProviderClient providerClient) {
        return new ProviderPaymentAdapter(providerClient);
    }
}
```

Khi thay adapter, giữ cùng port và đăng ký implementation mới trong composition root. Không để use case đọc biến môi trường như PAYMENT_PROVIDER rồi tự khởi tạo SDK. Secret, endpoint và credential được cung cấp qua cấu hình an toàn cho adapter; không hard-code trong source code hoặc log.

Bean ProviderClient trong ví dụ được cung cấp bởi cấu hình adapter riêng, nơi tạo SDK/HTTP client và nạp credential từ secret/configuration manager. PaymentConfiguration chỉ minh họa binding application port sang adapter; không phải toàn bộ cấu hình kết nối provider.

Nếu cần định tuyến giữa nhiều provider theo currency, tenant hoặc phương thức thanh toán, đó là một yêu cầu riêng. Thiết kế một policy/router rõ ràng với tiêu chí chọn provider và fallback có kiểm soát; không thêm nhánh if/else theo tên provider vào mọi use case.

## 8. Dấu hiệu abstraction tốt và abstraction gây hại

| Abstraction tốt | Abstraction gây hại |
| --- | --- |
| Tên diễn tả capability nghiệp vụ | Tên phản chiếu tên SDK hoặc endpoint |
| Contract nhỏ, tham số có ý nghĩa | Một interface khổng lồ với nhiều tham số tùy chọn |
| Adapter sở hữu mapping và lỗi provider | Provider-specific DTO/exception rò vào application |
| Test use case không cần SDK | Test phải khởi tạo SDK để kiểm tra chính sách |
| Chỉ thêm capability khi có yêu cầu | Thiết kế trước mọi operation có thể tưởng tượng |
| Khác biệt nghiệp vụ được biểu diễn rõ | Khác biệt bị ép vào Map, cờ boolean hoặc null |

## 9. Checklist ra quyết định

1. Port có mô tả một capability mà use case thực sự cần?
2. Tên và kiểu dữ liệu có thuộc ngôn ngữ application/domain?
3. Có loại bỏ kiểu dữ liệu, exception và thuật ngữ riêng của provider khỏi application?
4. Adapter có chịu trách nhiệm mapping request, response và lỗi?
5. Có test use case bằng fake port mà không tải SDK?
6. Có test adapter cho các kết quả provider quan trọng và lỗi giao tiếp?
7. Interface chỉ chứa capability đã có yêu cầu, không dự đoán mọi operation?
8. Khác biệt có ý nghĩa nghiệp vụ có được thể hiện rõ thay vì che giấu?
9. Composition root chọn implementation, không để use case tự tạo provider client?
10. Lợi ích cô lập thay đổi/testability có lớn hơn chi phí mapping và bảo trì?

## 10. Bài tập tự đánh giá

**Bài tập A — Chọn tên port.** Use case cần gửi SMS thông báo mã xác nhận. Nên phụ thuộc TwilioClient hay một port tên VerificationCodeSender? Vì sao?

*Gợi ý:* Port nên diễn tả capability mà application cần; adapter ánh xạ sang API nhà cung cấp.

**Bài tập B — Interface tổng quát.** Use case hiện tại chỉ authorize nhưng interface dự kiến có thêm refund, dispute, payout và settlement. Những method nào nên xuất hiện ngay?

*Gợi ý:* Chỉ capability có contract và yêu cầu thực tế. Các operation khác có thể trở thành port riêng khi use case cần.

**Bài tập C — Khác biệt semantics.** Provider A trả DECLINED, Provider B trả PENDING_REVIEW. Có nên map cả hai thành DECLINED?

*Gợi ý:* Không nếu PENDING_REVIEW có ý nghĩa nghiệp vụ khác. Cần xác định contract domain phù hợp hoặc biểu diễn outcome riêng.

**Bài tập D — Thay provider.** Một implementation mới được đăng ký ở composition root nhưng use case phải sửa vì nó import SDK cũ. Ranh giới đang sai ở đâu?

*Gợi ý:* Provider-specific dependency đã rò vào application; chuyển mapping/SDK interaction vào adapter và giữ use case phụ thuộc port.

## 11. Ghi nhớ

**Chọn abstraction theo capability nghiệp vụ ổn định mà ứng dụng cần, không theo danh sách tính năng của nhà cung cấp.** Application định nghĩa port và kiểu dữ liệu của mình; adapter chuyển đổi giao thức, response và lỗi provider; composition root quyết định implementation.

Một port nhỏ có thể giúp thay provider, cô lập lỗi và kiểm thử use case mà không cần xây dựng trước một framework tích hợp tổng quát. Chỉ mở rộng khi có yêu cầu thực tế, giữ khác biệt nghiệp vụ minh bạch và đánh giá chi phí mapping/bảo trì so với lợi ích cô lập thay đổi. Đó là cách áp dụng Dependency Rule mà không rơi vào premature abstraction.
