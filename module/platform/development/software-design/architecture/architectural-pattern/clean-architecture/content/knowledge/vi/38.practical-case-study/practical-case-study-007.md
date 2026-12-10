# Thêm CLI hoặc thay nhà cung cấp thanh toán rồi kiểm tra phạm vi mã cần đổi

## 1. Tình huống

Một ứng dụng đăng ký khóa học đang thu tiền qua AcmePay. Nhóm có hai yêu cầu độc lập:

- Bổ sung CLI để vận hành có thể chạy lệnh thu tiền hoặc kiểm tra kết quả mà không cần gọi HTTP endpoint.
- Thay AcmePay bằng NorthPay vì hợp đồng và chi phí thay đổi.

Câu hỏi của case study: **mỗi yêu cầu cần thay đổi những phần nào của codebase?** Với Clean Architecture, thêm một cách vào hệ thống là thay đổi inbound adapter; thay một dịch vụ bên ngoài là thay đổi outbound adapter. Cả hai nên dùng cùng contract application nếu policy nghiệp vụ không đổi.

Bài thuộc chương **Thực hành tình huống** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Module áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, đồng thời thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc.

## 2. Bắt đầu từ contract của application

Application cần một khả năng thanh toán theo ngôn ngữ của hệ thống, không theo API của nhà cung cấp. Domain biểu diễn tiền bằng đơn vị nhỏ nhất để tránh sai số floating point:

```java
// domain/Money.java
package com.acme.learning.payment.domain;

import java.util.Objects;

public record Money(long minorUnits, String currency) {
    public Money {
        if (minorUnits <= 0) {
            throw new IllegalArgumentException("AMOUNT_MUST_BE_POSITIVE");
        }
        Objects.requireNonNull(currency);
        if (!currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("INVALID_CURRENCY");
        }
    }
}
```

`minorUnits` phải theo exponent của từng currency, không mặc định mọi tiền tệ có hai chữ số thập phân. Ví dụ 1250 minor units là 12,50 USD nhưng 1250 JPY là 1250 yen. Trong hệ thống thực tế, currency metadata/domain policy xác định scale; adapter chỉ chuyển đúng biểu diễn đó sang provider.

Application sở hữu trạng thái nội bộ và output port:

```java
// application/model/PaymentStatus.java
package com.acme.learning.payment.application.model;

public enum PaymentStatus {
    APPROVED, DECLINED, UNKNOWN
}
```

```java
// application/port/out/PaymentRequest.java
package com.acme.learning.payment.application.port.out;

import com.acme.learning.payment.domain.Money;

public record PaymentRequest(
    String orderId,
    Money amount,
    String idempotencyKey
) {}
```

```java
// application/port/out/PaymentOutcome.java
package com.acme.learning.payment.application.port.out;

import com.acme.learning.payment.application.model.PaymentStatus;

public record PaymentOutcome(
    PaymentStatus status,
    String providerReference
) {}
```

```java
// application/port/out/PaymentGateway.java
package com.acme.learning.payment.application.port.out;

public interface PaymentGateway {
    PaymentOutcome capture(PaymentRequest request);
}
```

`UNKNOWN` có nghĩa kết quả từ phía provider chưa thể xác định, ví dụ request timeout sau khi provider có thể đã xử lý. Không coi `UNKNOWN` là `DECLINED` và không tạo idempotency key mới để thử lại. Giữ key của nghiệp vụ và đối soát trạng thái trước khi quyết định hành động tiếp theo.

Input port của use case:

```java
// application/port/in/CapturePaymentCommand.java
package com.acme.learning.payment.application.port.in;

import com.acme.learning.payment.domain.Money;

public record CapturePaymentCommand(
    String orderId,
    Money amount,
    String idempotencyKey
) {}
```

```java
// application/port/in/CapturePaymentResult.java
package com.acme.learning.payment.application.port.in;

import com.acme.learning.payment.application.model.PaymentStatus;

public record CapturePaymentResult(
    PaymentStatus status,
    String providerReference
) {}
```

```java
// application/port/in/CapturePaymentUseCase.java
package com.acme.learning.payment.application.port.in;

public interface CapturePaymentUseCase {
    CapturePaymentResult execute(CapturePaymentCommand command);
}
```

Use case điều phối hai contract:

```java
// application/CapturePaymentService.java
package com.acme.learning.payment.application;

import com.acme.learning.payment.application.port.in.*;
import com.acme.learning.payment.application.port.out.*;
import java.util.Objects;

public final class CapturePaymentService implements CapturePaymentUseCase {
    private final PaymentGateway gateway;

    public CapturePaymentService(PaymentGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    @Override
    public CapturePaymentResult execute(CapturePaymentCommand command) {
        var request = new PaymentRequest(
            command.orderId(),
            command.amount(),
            command.idempotencyKey()
        );
        var outcome = gateway.capture(request);
        return new CapturePaymentResult(
            outcome.status(),
            outcome.providerReference()
        );
    }
}
```

Use case không import AcmePay SDK, NorthPay SDK, HTTP controller hay CLI framework. Nó chỉ biết input/output contract của application.

## 3. Thay nhà cung cấp bằng outbound adapter

Adapter hiện tại chuyển contract nội bộ sang API AcmePay:

```java
// adapter/out/acme/AcmePayAdapter.java
package com.acme.learning.payment.adapter.out.acme;

import com.acme.learning.payment.application.model.PaymentStatus;
import com.acme.learning.payment.application.port.out.*;
import com.acme.pay.acme.AcmeClient;
import com.acme.pay.acme.AcmeCaptureRequest;

public final class AcmePayAdapter implements PaymentGateway {
    private final AcmeClient client;

    public AcmePayAdapter(AcmeClient client) {
        this.client = client;
    }

    @Override
    public PaymentOutcome capture(PaymentRequest request) {
        var response = client.capture(new AcmeCaptureRequest(
            request.orderId(),
            request.amount().minorUnits(),
            request.amount().currency(),
            request.idempotencyKey()
        ));

        var status = switch (response.status()) {
            case "succeeded" -> PaymentStatus.APPROVED;
            case "card_declined" -> PaymentStatus.DECLINED;
            case "processing" -> PaymentStatus.UNKNOWN;
            default -> throw new IllegalStateException(
                "Unsupported AcmePay status: " + response.status()
            );
        };
        return new PaymentOutcome(status, response.chargeId());
    }
}
```

Khi chuyển sang NorthPay, thêm adapter mới để dịch contract nội bộ sang API mới:

```java
// adapter/out/northpay/NorthPayAdapter.java
package com.acme.learning.payment.adapter.out.northpay;

import com.acme.learning.payment.application.model.PaymentStatus;
import com.acme.learning.payment.application.port.out.*;
import com.acme.pay.north.NorthPayClient;
import com.acme.pay.north.DebitRequest;

public final class NorthPayAdapter implements PaymentGateway {
    private final NorthPayClient client;

    public NorthPayAdapter(NorthPayClient client) {
        this.client = client;
    }

    @Override
    public PaymentOutcome capture(PaymentRequest request) {
        var response = client.debit(new DebitRequest(
            request.orderId(),
            request.amount().minorUnits(),
            request.amount().currency(),
            request.idempotencyKey()
        ));

        var status = switch (response.statusCode()) {
            case "ACCEPTED" -> PaymentStatus.APPROVED;
            case "REJECTED" -> PaymentStatus.DECLINED;
            case "PENDING" -> PaymentStatus.UNKNOWN;
            default -> throw new IllegalStateException(
                "Unsupported NorthPay status: " + response.statusCode()
            );
        };
        return new PaymentOutcome(status, response.transactionReference());
    }
}
```

Hai SDK có thể khác tên field, trạng thái, lỗi và retry semantics. Adapter chuyển đổi các khác biệt đó. Không đổi PaymentStatus để khớp enum của NorthPay; nếu provider có trạng thái mới, hãy xác định ý nghĩa nghiệp vụ trước khi map.

Khi thay provider, kiểm tra:

- **Amount:** đơn vị tiền và exponent của currency phải khớp. Ví dụ 1250 minor units là 12,50 USD; không chuyển qua `double`.
- **Idempotency:** cùng thao tác nghiệp vụ giữ cùng key qua retry và chuyển tiếp.
- **Status mapping:** phân biệt approved, declined và outcome chưa xác định.
- **Timeout:** timeout không chứng minh provider chưa thu tiền; cần query/reconciliation theo key hoặc provider reference.
- **Error mapping:** exception và error code của SDK không được lọt vào application.
- **Webhook:** nếu có callback, xác minh chữ ký và chống xử lý trùng trong inbound adapter.
- **Configuration/secrets:** endpoint, credential và provider switch không nằm trong domain.

## 4. Thêm CLI bằng inbound adapter

CLI là cách khác để gọi cùng input port. Không cần use case riêng nếu nghiệp vụ vẫn là thu tiền như HTTP flow.

Lệnh ví dụ:

```text
capture-payment order-42 1250 USD order-42-capture-v1
```

Adapter phân tích tham số rồi gọi input port:

```java
// adapter/in/cli/CapturePaymentCli.java
package com.acme.learning.payment.adapter.in.cli;

import com.acme.learning.payment.application.port.in.*;
import com.acme.learning.payment.domain.Money;
import java.util.Objects;

public final class CapturePaymentCli {
    private final CapturePaymentUseCase useCase;

    public CapturePaymentCli(CapturePaymentUseCase useCase) {
        this.useCase = Objects.requireNonNull(useCase);
    }

    public CapturePaymentResult run(String[] args) {
        if (args.length != 5 || !"capture-payment".equals(args[0])) {
            throw new IllegalArgumentException(
                "Usage: capture-payment <order-id> <minor-units> <currency> <idempotency-key>"
            );
        }

        var command = new CapturePaymentCommand(
            args[1],
            new Money(Long.parseLong(args[2]), args[3]),
            args[4]
        );
        return useCase.execute(command);
    }
}
```

CLI chỉ làm parsing và trình bày kết quả. Nó không gọi NorthPayClient, không tự tính tiền và không chứa quy tắc thanh toán. HTTP controller, nếu đã có, tiếp tục gọi cùng CapturePaymentUseCase.

## 5. Ghép nối tại Composition Root

Composition Root là nơi biết cả use case lẫn implementation. Khi thay provider, thay binding tại đây:

```java
// bootstrap/PaymentConfiguration.java — chọn NorthPay
PaymentGateway gateway = new NorthPayAdapter(northPayClient);
CapturePaymentUseCase useCase = new CapturePaymentService(gateway);
CapturePaymentCli cli = new CapturePaymentCli(useCase);
```

Trước khi chuyển, binding có thể là:

```java
PaymentGateway gateway = new AcmePayAdapter(acmeClient);
```

Provider có thể được chọn bằng deployment configuration hoặc feature flag được đọc ở Composition Root. Không để use case tự kiểm tra providerName rồi khởi tạo SDK. Không gọi cả hai provider cho cùng một lần capture để “so sánh kết quả”; đó là hai side effect thu tiền.

Nếu chuyển provider khi còn giao dịch đang xử lý, cần quy định cách tra cứu giao dịch cũ, giữ nguyên idempotency key, đối soát outcome UNKNOWN và thời điểm chuyển traffic. Không tự động gửi giao dịch chưa rõ kết quả sang provider mới vì có thể thu tiền hai lần.

## 6. Kiểm tra phạm vi mã cần đổi

| Yêu cầu | Cần thêm hoặc sửa | Giữ nguyên nếu contract không đổi |
| --- | --- | --- |
| Thêm CLI | Inbound CLI adapter, CLI entry point/Composition Root, parser và CLI tests | Domain, input/output ports, use case, AcmePay adapter, HTTP adapter |
| Thay AcmePay bằng NorthPay | NorthPay adapter, client/configuration, Composition Root binding, adapter tests, secrets/deployment config | Money, input port, PaymentGateway, use case, CLI, HTTP contract |
| Đổi policy thanh toán | Domain/application policy và test nghiệp vụ; có thể cần đổi port nếu capability thực sự khác | Adapter không bị ảnh hưởng bởi contract mới |

Đây là phạm vi dự kiến khi yêu cầu chỉ là thêm transport hoặc thay provider. Nếu provider mới buộc thay đổi quy tắc nghiệp vụ, chẳng hạn hỗ trợ partial capture hoặc authorization riêng, đó là thay đổi contract/policy có chủ đích và cần ADR cùng test riêng.

```mermaid
flowchart TB
    subgraph Inbound["Inbound adapters"]
      HTTP["HTTP controller"]
      CLI["CLI adapter (new)"]
    end
    subgraph Core["Application and domain"]
      INPUT["CapturePaymentUseCase"]
      SERVICE["CapturePaymentService"]
      PORT["PaymentGateway port"]
    end
    subgraph Outbound["Outbound adapters"]
      ACME["AcmePayAdapter"]
      NORTH["NorthPayAdapter (new)"]
    end
    ROOT["Composition Root"]
    HTTP --> INPUT
    CLI --> INPUT
    INPUT --> SERVICE
    SERVICE --> PORT
    PORT -. implemented by .-> ACME
    PORT -. implemented by .-> NORTH
    ROOT -. selects one .-> ACME
    ROOT -. selects one .-> NORTH
```

Thêm CLI mở rộng inbound adapters; thay provider mở rộng/thay outbound adapter. Cả hai gặp nhau ở contract của application.

## 7. Kiểm thử chứng minh phạm vi thay đổi

### 7.1. Use case test không phụ thuộc provider

Dùng fake gateway để kiểm tra request qua port và kết quả trả về:

```java
package com.acme.learning.payment.application;

import com.acme.learning.payment.application.model.PaymentStatus;
import com.acme.learning.payment.application.port.in.*;
import com.acme.learning.payment.application.port.out.*;
import com.acme.learning.payment.domain.Money;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CapturePaymentServiceTest {
    @Test
    void forwardsApplicationRequestAndReturnsOutcome() {
        var captured = new AtomicReference<PaymentRequest>();
        PaymentGateway gateway = request -> {
            captured.set(request);
            return new PaymentOutcome(PaymentStatus.APPROVED, "provider-ref-9");
        };
        var service = new CapturePaymentService(gateway);

        var result = service.execute(new CapturePaymentCommand(
            "order-42",
            new Money(1250, "USD"),
            "order-42-capture-v1"
        ));

        assertEquals(PaymentStatus.APPROVED, result.status());
        assertEquals("provider-ref-9", result.providerReference());
        assertEquals("order-42", captured.get().orderId());
        assertEquals(1250, captured.get().amount().minorUnits());
        assertEquals("USD", captured.get().amount().currency());
        assertEquals("order-42-capture-v1", captured.get().idempotencyKey());
    }
}
```

Test này không thay đổi khi chuyển AcmePay sang NorthPay. Đó là bằng chứng use case phụ thuộc contract nội bộ thay vì SDK.

### 7.2. CLI test chỉ kiểm tra parsing và input port

```java
package com.acme.learning.payment.adapter.in.cli;

import com.acme.learning.payment.application.model.PaymentStatus;
import com.acme.learning.payment.application.port.in.*;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CapturePaymentCliTest {
    @Test
    void parsesArgumentsAndCallsUseCase() {
        var captured = new AtomicReference<CapturePaymentCommand>();
        CapturePaymentUseCase useCase = command -> {
            captured.set(command);
            return new CapturePaymentResult(PaymentStatus.APPROVED, "ref-1");
        };
        var cli = new CapturePaymentCli(useCase);

        var result = cli.run(new String[] {
            "capture-payment", "order-42", "1250", "USD", "key-42"
        });

        assertEquals(PaymentStatus.APPROVED, result.status());
        assertEquals("order-42", captured.get().orderId());
        assertEquals(1250, captured.get().amount().minorUnits());
        assertEquals("key-42", captured.get().idempotencyKey());
    }

    @Test
    void rejectsInvalidCommandShape() {
        var cli = new CapturePaymentCli(command ->
            new CapturePaymentResult(PaymentStatus.APPROVED, "ref-1")
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> cli.run(new String[] {"capture-payment", "order-42"})
        );
    }
}
```

### 7.3. Adapter test kiểm tra mapping NorthPay

Fake client xác minh request và mapping trạng thái của provider mới:

```java
package com.acme.learning.payment.adapter.out.northpay;

import com.acme.learning.payment.application.model.PaymentStatus;
import com.acme.learning.payment.application.port.out.PaymentRequest;
import com.acme.learning.payment.domain.Money;
import com.acme.pay.north.DebitRequest;
import com.acme.pay.north.DebitResponse;
import com.acme.pay.north.NorthPayClient;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class NorthPayAdapterTest {
    @Test
    void mapsInternalRequestAndPendingResponse() {
        var sent = new AtomicReference<DebitRequest>();
        NorthPayClient client = request -> {
            sent.set(request);
            return new DebitResponse("PENDING", "north-77");
        };
        var adapter = new NorthPayAdapter(client);

        var outcome = adapter.capture(new PaymentRequest(
            "order-42",
            new Money(1250, "USD"),
            "order-42-capture-v1"
        ));

        assertEquals(PaymentStatus.UNKNOWN, outcome.status());
        assertEquals("north-77", outcome.providerReference());
        assertEquals(1250, sent.get().amountMinor());
        assertEquals("USD", sent.get().currencyCode());
        assertEquals("order-42-capture-v1", sent.get().requestToken());
    }
}
```

NorthPayClient, DebitRequest và DebitResponse là các type SDK tương ứng trong adapter. Thêm test cho ACCEPTED và REJECTED, cùng timeout/unknown outcome theo semantics thật của SDK.

### 7.4. Architecture test ngăn SDK rò vào core

```java
package com.acme.learning.payment.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
    packages = "com.acme.learning.payment",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class PaymentDependencyRulesTest {
    @ArchTest
    static final ArchRule core_does_not_depend_on_provider_adapters_or_sdks =
        noClasses()
            .that().resideInAnyPackage("..domain..", "..application..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "..adapter..",
                "com.acme.pay.acme..",
                "com.acme.pay.north.."
            );
}
```

Nếu thêm CLI mà test này thất bại, CLI có thể bị đặt nhầm vào application hoặc core đã import framework. Nếu thay provider mà test thất bại, SDK mới có thể đã lọt qua port.

## 8. Đánh giá kết quả sau hai thay đổi

Sau khi thêm CLI và chuyển sang NorthPay, kiểm tra phạm vi diff:

- Có thêm inbound CLI adapter và test CLI.
- Có thêm outbound NorthPay adapter và test mapping.
- Composition Root đổi binding từ AcmePayAdapter sang NorthPayAdapter.
- Cấu hình endpoint/secret và kế hoạch chuyển giao dịch được cập nhật.
- Domain, input port, PaymentGateway và CapturePaymentService không đổi nếu semantics thanh toán giữ nguyên.

Ngoài test tự động, chạy sandbox/provider contract test và kiểm tra reconciliation trước khi chuyển traffic thật. Với giao dịch có outcome chưa xác định, đối soát bằng idempotency key/reference trước khi retry. Unit test không chứng minh provider bên ngoài hoạt động đúng trong production.

## 9. Lỗi thiết kế cần tránh

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| CLI gọi SDK trực tiếp | Hai transport chứa logic thanh toán riêng | CLI gọi input port |
| Use case import provider SDK | Đổi provider kéo theo sửa core | Dịch SDK trong outbound adapter |
| Đổi tên trạng thái nội bộ theo provider | Contract application bị vendor chi phối | Map về status nội bộ |
| Dùng `double` cho tiền | Sai số và làm tròn ngoài ý muốn | Dùng minor units hoặc decimal chính xác |
| Retry `UNKNOWN` bằng key mới | Có thể thu tiền hai lần | Giữ idempotency key và đối soát |
| Gọi đồng thời cả provider cũ và mới | Duplicate charge | Chọn một provider có thẩm quyền cho mỗi giao dịch |
| Chỉ test use case | Mapping SDK và webhook có thể sai | Test adapter và contract/integration |
| Composition Root không rõ ràng | Provider selection rải rác trong core | Tập trung wiring và configuration |

## 10. Quy trình thực hành

1. Vẽ dependency hiện tại và tìm nơi use case gọi trực tiếp CLI framework hoặc payment SDK.
2. Định nghĩa input port và output port bằng kiểu nội bộ, ổn định.
3. Giữ hoặc viết adapter AcmePay để chứng minh contract hiện tại.
4. Thêm NorthPay adapter và test mapping mà không sửa use case.
5. Thêm CLI inbound adapter gọi cùng input port; kiểm tra parsing và lỗi đầu vào.
6. Chuyển binding tại Composition Root, cấu hình secret và kế hoạch cutover.
7. Chạy unit, adapter, architecture và provider contract tests.
8. Kiểm tra diff: thay đổi core chỉ xuất hiện nếu policy/contract nghiệp vụ thật sự đổi.

**Kết luận:** Thêm CLI là thay đổi ở inbound adapter; thay nhà cung cấp thanh toán là thay đổi ở outbound adapter và Composition Root. Khi port mô tả đúng nhu cầu application, hai thay đổi này có phạm vi độc lập và use case có thể giữ nguyên. Kiểm thử từng boundary và xem diff thực tế để xác nhận Dependency Rule đang giới hạn tác động thay đổi như thiết kế.
