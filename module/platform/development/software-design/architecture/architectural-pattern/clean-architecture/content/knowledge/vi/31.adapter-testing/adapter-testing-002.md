# Kiểm thử mapping giữa dữ liệu bên ngoài và model ứng dụng

## 1. Vì sao mapping cần được kiểm thử riêng?

Trong Clean Architecture, adapter chuyển dữ liệu từ giao thức hoặc nhà cung cấp bên ngoài sang model mà application sở hữu. Chiều ngược lại, adapter chuyển command nội bộ thành request mà hệ thống ngoài hiểu. Mapping sai có thể khiến use case nhận sai trạng thái, số tiền, thời điểm hoặc định danh dù HTTP call vẫn thành công.

Ví dụ, cổng thanh toán trả:

```json
{
  "charge_id": "ch-42",
  "state": "captured",
  "amount_minor": 1234,
  "currency_code": "USD",
  "updated_at": "2026-11-20T17:30:00+07:00"
}
```

Ứng dụng cần hiểu đây là khoản tiền đã được capture, số tiền 12.34 USD và thời điểm UTC tương ứng. Capture không nhất thiết đồng nghĩa settlement (quyết toán cuối cùng); nếu hai mốc có ý nghĩa với sản phẩm, model nội bộ phải phân biệt chúng. Nếu adapter map nhầm captured thành PENDING, bỏ mất timezone hoặc coi 1234 là 1,234 USD, use case sẽ ra quyết định sai.

Kiểm thử mapping tập trung vào các câu hỏi:

- Field ngoài có được gán đúng vào field nội bộ không?
- Enum/chuỗi trạng thái ngoài có được dịch đúng semantics không?
- Đơn vị, precision, timezone và null có được xử lý đúng không?
- Giá trị ngoài chưa biết có bị từ chối rõ ràng hay âm thầm gán mặc định?
- Request nội bộ có được chuyển đúng sang schema/đơn vị của vendor không?

Mapper nên là thành phần thuần, dễ test bằng object trong bộ nhớ. Test mapper không cần Spring context, HTTP server hay database.

## 2. Mapping thuộc adapter, model nội bộ thuộc application/domain

Application định nghĩa contract bằng ngôn ngữ của sản phẩm. Adapter được phép biết schema, SDK và enum của nhà cung cấp.

```mermaid
flowchart LR
    EXT["Payment provider response"] --> DTO["External DTO"]
    DTO --> MAP["Adapter mapper"]
    MAP --> APP["Application result model"]
    APP --> UC["Use case"]
    UC --> PORT["Application output port"]
    PORT --> AD["Payment adapter"]
    AD --> REQMAP["Request mapper"]
    REQMAP --> REQ["Provider request"]
    REQ --> EXT2["Payment provider"]
```

Dependency Rule vẫn hướng vào trong:

- Application sở hữu output port và model kết quả.
- Adapter hiện thực port và chuyển đổi dữ liệu.
- DTO, enum và exception của vendor không đi vào application hoặc domain.
- Presenter/API adapter chuyển kết quả use case thành HTTP response nội bộ.

Không dùng trực tiếp vendor response làm application result, kể cả khi hai cấu trúc đang giống nhau. Sự giống nhau hiện tại không có nghĩa hai mô hình có cùng chủ sở hữu hoặc cùng vòng đời.

## 3. Xác định contract mapping trước khi viết mapper

Giả sử ứng dụng hỗ trợ ba trạng thái thanh toán:

| Provider state | Application status | Ý nghĩa |
| --- | --- | --- |
| captured | CAPTURED | Nhà cung cấp xác nhận đã capture khoản tiền |
| declined | DECLINED | Giao dịch bị từ chối |
| processing | PENDING | Giao dịch đang được xử lý |
| Giá trị khác | Mapping error | Chưa có semantics được phê duyệt |

Đừng map mọi trạng thái lạ thành PENDING. Một trạng thái mới có thể là refunded, reversed hoặc partially_captured; gán mặc định sẽ che giấu thay đổi contract và có thể làm sai số dư.

Đơn vị tiền cũng phải được ghi rõ. Provider dùng minor units (cent, xu...) trong số nguyên; application dùng decimal amount cùng currency. Số chữ số thập phân phụ thuộc currency, ví dụ USD có hai chữ số còn JPY không có phần thập phân theo quy tắc tiền tệ thông thường.

Thời gian có offset phải được chuyển thành thời điểm tuyệt đối (Instant). Không bỏ offset hoặc diễn giải timestamp theo timezone của máy chủ.

## 4. Model nội bộ do application sở hữu

Các kiểu dưới đây là contract nội bộ, không mang tên hay field của provider.

```java
// application/payment/PaymentStatus.java
package vn.edu.learning.application.payment;

public enum PaymentStatus {
    PENDING,
    CAPTURED,
    DECLINED
}
```

```java
// application/payment/PaymentReference.java
package vn.edu.learning.application.payment;

public record PaymentReference(String value) {
    public PaymentReference {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Payment reference is required");
        }
    }
}
```

```java
// application/payment/Money.java
package vn.edu.learning.application.payment;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
        int scale = currency.getDefaultFractionDigits();
        if (scale < 0 || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid monetary amount");
        }
        try {
            amount = amount.setScale(scale, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException(
                    "Amount has more precision than currency allows", ex);
        }
    }

}
```

Money chuẩn hóa scale theo currency và từ chối làm tròn ngầm. Ví dụ 12.340 USD được chuẩn hóa thành 12.34; 12.345 USD bị từ chối thay vì tự làm tròn. Quy tắc làm tròn, nếu nghiệp vụ cần, phải được quyết định rõ ở một policy phù hợp.

Ví dụ này giả định provider dùng cùng số chữ số minor unit với ISO currency metadata của Java. Một số nhà cung cấp có ngoại lệ hoặc quy tắc riêng cho từng currency; khi đó adapter phải dùng bảng exponent theo contract provider đã xác nhận và test bảng mapping đó. Không mặc định mọi API đều dùng cùng một quy ước.

```java
// application/payment/PaymentResult.java
package vn.edu.learning.application.payment;

import java.time.Instant;
import java.util.Objects;
import java.util.Optional;

public record PaymentResult(
        PaymentReference reference,
        PaymentStatus status,
        Money amount,
        Optional<Instant> updatedAt) {
    public PaymentResult {
        Objects.requireNonNull(reference);
        Objects.requireNonNull(status);
        Objects.requireNonNull(amount);
        updatedAt = updatedAt == null ? Optional.empty() : updatedAt;
    }
}
```

```java
// application/payment/PaymentCommand.java
package vn.edu.learning.application.payment;

import java.util.Objects;

public record PaymentCommand(String orderReference, Money amount) {
    public PaymentCommand {
        if (orderReference == null || orderReference.isBlank()) {
            throw new IllegalArgumentException("Order reference is required");
        }
        Objects.requireNonNull(amount);
    }
}
```

```java
// application/payment/PaymentGateway.java
package vn.edu.learning.application.payment;

public interface PaymentGateway {
    PaymentResult charge(PaymentCommand command);
}
```

Output port dùng Money, PaymentStatus và PaymentResult. Không có HTTP status, JSON node, SDK response hay provider enum trong contract.

## 5. DTO bên ngoài và lỗi mapping của adapter

Ví dụ DTO giữ cấu trúc mà adapter deserialize từ provider:

```java
// adapters/payment/acme/AcmeChargeResponse.java
package vn.edu.learning.adapters.payment.acme;

public record AcmeChargeResponse(
        String chargeId,
        String state,
        long amountMinor,
        String currencyCode,
        String updatedAt) {}
```

Tên field Java có thể khác tên wire JSON (charge_id, amount_minor); Jackson annotation hoặc naming strategy, nếu sử dụng, chỉ nằm trong adapter. DTO không được tái sử dụng làm model application.

```java
// adapters/payment/acme/ProviderMappingException.java
package vn.edu.learning.adapters.payment.acme;

public final class ProviderMappingException extends RuntimeException {
    public ProviderMappingException(String message) {
        super(message);
    }

    public ProviderMappingException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Mapping exception biểu thị response ngoài không thể chuyển thành contract nội bộ. Adapter hoặc integration orchestration quyết định quarantine, retry, alert hay trả lỗi tích hợp. Không để exception vendor chạy vào domain.

## 6. Mapper hai chiều

Mapper nên có các hàm rõ ràng cho từng chiều:

- toApplicationResult: provider response → application result.
- toProviderRequest: application command → provider request.

```java
// adapters/payment/acme/AcmeChargeRequest.java
package vn.edu.learning.adapters.payment.acme;

public record AcmeChargeRequest(
        String merchantOrderReference,
        long amountMinor,
        String currencyCode) {}
```

```java
// adapters/payment/acme/AcmePaymentMapper.java
package vn.edu.learning.adapters.payment.acme;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.Currency;
import java.util.Optional;
import vn.edu.learning.application.payment.*;

public final class AcmePaymentMapper {
    public AcmeChargeRequest toProviderRequest(PaymentCommand command) {
        Currency currency = command.amount().currency();
        int scale = providerFractionDigits(currency);
        long amountMinor;
        try {
            amountMinor = command.amount().amount()
                    .movePointRight(scale).longValueExact();
        } catch (ArithmeticException ex) {
            throw new ProviderMappingException(
                    "Amount cannot be represented in provider minor units", ex);
        }
        return new AcmeChargeRequest(
                command.orderReference(),
                amountMinor,
                currency.getCurrencyCode());
    }

    public PaymentResult toApplicationResult(AcmeChargeResponse response) {
        if (response == null) {
            throw new ProviderMappingException("Provider response is missing");
        }

        PaymentReference reference = new PaymentReference(
                required(response.chargeId(), "chargeId"));
        PaymentStatus status = mapStatus(response.state());
        Currency currency = mapCurrency(response.currencyCode());
        int scale = providerFractionDigits(currency);
        if (response.amountMinor() <= 0 || scale < 0) {
            throw new ProviderMappingException("Invalid provider amount");
        }

        Money amount;
        try {
            amount = new Money(
                    BigDecimal.valueOf(response.amountMinor(), scale),
                    currency);
        } catch (IllegalArgumentException ex) {
            throw new ProviderMappingException(
                    "Provider amount cannot be represented", ex);
        }

        Optional<Instant> updatedAt = parseTimestamp(response.updatedAt());
        return new PaymentResult(reference, status, amount, updatedAt);
    }

    private static PaymentStatus mapStatus(String state) {
        if (state == null) {
            throw new ProviderMappingException("Provider state is missing");
        }
        return switch (state) {
            case "captured" -> PaymentStatus.CAPTURED;
            case "declined" -> PaymentStatus.DECLINED;
            case "processing" -> PaymentStatus.PENDING;
            default -> throw new ProviderMappingException(
                    "Unsupported provider state");
        };
    }

    private static Currency mapCurrency(String code) {
        try {
            if (code == null || code.isBlank()) {
                throw new IllegalArgumentException("Missing currency");
            }
            return Currency.getInstance(code);
        } catch (IllegalArgumentException ex) {
            throw new ProviderMappingException(
                    "Unsupported provider currency", ex);
        }
    }

    private static int providerFractionDigits(Currency currency) {
        // Replace with the provider's documented currency-exponent table
        // when its minor-unit rules differ from ISO currency metadata.
        int scale = currency.getDefaultFractionDigits();
        if (scale < 0) {
            throw new ProviderMappingException(
                    "Provider currency exponent is not defined");
        }
        return scale;
    }

    private static Optional<Instant> parseTimestamp(String value) {
        if (value == null || value.isBlank()) {
            return Optional.empty();
        }
        try {
            return Optional.of(OffsetDateTime.parse(value).toInstant());
        } catch (DateTimeParseException ex) {
            throw new ProviderMappingException(
                    "Invalid provider timestamp", ex);
        }
    }

    private static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new ProviderMappingException(
                    "Required provider field is missing: " + field);
        }
        return value;
    }
}
```

Mapper chỉ dịch dữ liệu và xác thực khả năng biểu diễn. Nó không quyết định có hoàn tiền, ghi nhận doanh thu hay cho phép đặt hàng tiếp; đó là chính sách application/domain. Với trạng thái mới, mapper từ chối rõ thay vì đoán.

## 7. Adapter hiện thực output port

Adapter gọi client ngoài, sau đó dịch response trước khi trả về application:

```java
// adapters/payment/acme/AcmeClient.java
package vn.edu.learning.adapters.payment.acme;

public interface AcmeClient {
    AcmeChargeResponse charge(AcmeChargeRequest request);
}
```

```java
// adapters/payment/acme/AcmePaymentAdapter.java
package vn.edu.learning.adapters.payment.acme;

import java.util.Objects;
import vn.edu.learning.application.payment.*;

public final class AcmePaymentAdapter implements PaymentGateway {
    private final AcmeClient client;
    private final AcmePaymentMapper mapper;

    public AcmePaymentAdapter(AcmeClient client, AcmePaymentMapper mapper) {
        this.client = Objects.requireNonNull(client);
        this.mapper = Objects.requireNonNull(mapper);
    }

    @Override
    public PaymentResult charge(PaymentCommand command) {
        AcmeChargeRequest request = mapper.toProviderRequest(command);
        AcmeChargeResponse response = client.charge(request);
        return mapper.toApplicationResult(response);
    }
}
```

AcmeClient là wrapper/client thuộc adapter, có thể bọc SDK hoặc HTTP client. Composition root nối AcmePaymentAdapter vào PaymentGateway. Use case chỉ biết PaymentGateway và PaymentResult.

## 8. Kiểm thử mapper bằng JUnit

Mapper là logic chuyển đổi thuần nên test trực tiếp, không cần mock HTTP client hay khởi động framework.

### 8.1. Kiểm tra status, amount và timezone

```java
// test/adapters/payment/acme/AcmePaymentMapperTest.java
package vn.edu.learning.adapters.payment.acme;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;
import org.junit.jupiter.api.Test;
import vn.edu.learning.application.payment.*;

class AcmePaymentMapperTest {
    private final AcmePaymentMapper mapper = new AcmePaymentMapper();

    @Test
    void mapsCapturedPaymentAndConvertsOffsetToInstant() {
        var response = new AcmeChargeResponse(
                "ch-42",
                "captured",
                1234,
                "USD",
                "2026-11-20T17:30:00+07:00");

        PaymentResult result = mapper.toApplicationResult(response);

        assertEquals(new PaymentReference("ch-42"), result.reference());
        assertEquals(PaymentStatus.CAPTURED, result.status());
        assertEquals(
                new Money(new BigDecimal("12.34"), Currency.getInstance("USD")),
                result.amount());
        assertEquals(
                Instant.parse("2026-11-20T10:30:00Z"),
                result.updatedAt().orElseThrow());
    }

    @Test
    void mapsDeclinedWithoutAssumingItIsPending() {
        var response = new AcmeChargeResponse(
                "ch-43", "declined", 500, "USD", null);

        PaymentResult result = mapper.toApplicationResult(response);

        assertEquals(PaymentStatus.DECLINED, result.status());
        assertTrue(result.updatedAt().isEmpty());
    }

    @Test
    void mapsCurrencyWithoutFractionDigits() {
        var response = new AcmeChargeResponse(
                "ch-jpy", "captured", 500, "JPY", null);

        PaymentResult result = mapper.toApplicationResult(response);

        assertEquals(
                new Money(new BigDecimal("500"), Currency.getInstance("JPY")),
                result.amount());
    }
}
```

### 8.2. Kiểm tra unknown value và dữ liệu sai

```java
// test/adapters/payment/acme/AcmePaymentMapperRejectsInvalidDataTest.java
package vn.edu.learning.adapters.payment.acme;

import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class AcmePaymentMapperRejectsInvalidDataTest {
    private final AcmePaymentMapper mapper = new AcmePaymentMapper();

    @Test
    void rejectsUnknownProviderState() {
        var response = new AcmeChargeResponse(
                "ch-44", "reversed", 500, "USD", null);

        assertThrows(
                ProviderMappingException.class,
                () -> mapper.toApplicationResult(response));
    }

    @Test
    void rejectsUnsupportedCurrency() {
        var response = new AcmeChargeResponse(
                "ch-45", "captured", 500, "ZZZ", null);

        assertThrows(
                ProviderMappingException.class,
                () -> mapper.toApplicationResult(response));
    }

    @Test
    void rejectsMalformedTimestamp() {
        var response = new AcmeChargeResponse(
                "ch-46", "captured", 500, "USD", "yesterday");

        assertThrows(
                ProviderMappingException.class,
                () -> mapper.toApplicationResult(response));
    }

    @Test
    void rejectsMissingProviderReference() {
        var response = new AcmeChargeResponse(
                " ", "captured", 500, "USD", null);

        assertThrows(
                ProviderMappingException.class,
                () -> mapper.toApplicationResult(response));
    }

    @Test
    void rejectsNonPositiveProviderAmount() {
        var response = new AcmeChargeResponse(
                "ch-47", "captured", 0, "USD", null);

        assertThrows(
                ProviderMappingException.class,
                () -> mapper.toApplicationResult(response));
    }
}
```

Unknown state, currency, timestamp hoặc reference phải làm mapping thất bại; không âm thầm gán trạng thái hay thời điểm mặc định.

### 8.3. Kiểm tra chiều request và precision

```java
// test/adapters/payment/acme/AcmePaymentRequestMapperTest.java
package vn.edu.learning.adapters.payment.acme;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.util.Currency;
import org.junit.jupiter.api.Test;
import vn.edu.learning.application.payment.*;

class AcmePaymentRequestMapperTest {
    private final AcmePaymentMapper mapper = new AcmePaymentMapper();

    @Test
    void mapsApplicationAmountToProviderMinorUnits() {
        var command = new PaymentCommand(
                "order-100",
                new Money(new BigDecimal("12.34"), Currency.getInstance("USD")));

        AcmeChargeRequest request = mapper.toProviderRequest(command);

        assertEquals("order-100", request.merchantOrderReference());
        assertEquals(1234L, request.amountMinor());
        assertEquals("USD", request.currencyCode());
    }

    @Test
    void supportsCurrencyWithoutFractionDigits() {
        var command = new PaymentCommand(
                "order-jpy",
                new Money(new BigDecimal("500"), Currency.getInstance("JPY")));

        assertEquals(500L, mapper.toProviderRequest(command).amountMinor());
    }

    @Test
    void moneyRejectsImplicitRounding() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Money(
                        new BigDecimal("12.345"),
                        Currency.getInstance("USD")));
    }
}
```

Test chiều request xác minh application amount được chuyển sang minor units chính xác. Test JPY bảo đảm không giả định mọi currency đều có hai chữ số thập phân.

## 9. Ma trận kiểm thử mapping

| Nhóm | Trường hợp cần test | Kỳ vọng |
| --- | --- | --- |
| Field mapping | Provider ID → PaymentReference | Đúng giá trị, không nhầm external ID với order ID |
| Enum | captured/declined/processing | Đúng trạng thái nội bộ |
| Unknown enum | reversed/refunded chưa hỗ trợ | Mapping error, không default |
| Money | USD minor units, JPY zero fraction | Decimal và currency chính xác |
| Precision | Số tiền vượt fraction digits | Từ chối, không làm tròn ngầm |
| Time | Timestamp có offset | Instant đúng |
| Optional | Timestamp thiếu | Optional.empty theo contract |
| Malformed | Timestamp/currency/ID sai | Mapping error có phân loại |
| Outbound | Application command → provider request | Field, currency code và minor units đúng |
| Versioning | Payload schema cũ/mới | Mapping tương thích hoặc từ chối rõ |

Không chỉ test happy path. Những lỗi mapping nguy hiểm nhất thường xuất hiện ở giá trị biên, enum mới, null, precision, timezone và field bị đổi nghĩa.

## 10. Contract và integration tests ở mức adapter

Unit test mapper không chứng minh provider thật đang gửi đúng schema. Bổ sung:

- **Contract test:** fixture từ tài liệu/provider sandbox xác nhận decoder đọc đúng field, enum và version.
- **Adapter integration test:** fake HTTP server hoặc sandbox kiểm tra request path, header, serialization, response parsing và status handling.
- **Port contract test:** xác minh adapter trả semantics nhất quán với PaymentGateway.
- **Fault test:** timeout, 429, 5xx, malformed response và retry behavior.

Nếu provider thay captured bằng trạng thái mới, contract test phải phát hiện trước khi dữ liệu đến use case. Không nên biến mọi lỗi HTTP thành mapping error: timeout/429/5xx là lỗi giao tiếp hoặc vận hành, còn response parse được nhưng chứa trạng thái không hỗ trợ là lỗi contract mapping.

## 11. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng vendor DTO trong application | Core phụ thuộc schema ngoài | Map sang application model |
| Map enum lạ về default | Che giấu thay đổi semantics | Allowlist và fail rõ |
| Bỏ timezone khi parse | Sai thời điểm nghiệp vụ | Chuyển offset timestamp sang Instant |
| Coi minor unit luôn có hai chữ số | Sai currency như JPY | Dựa trên currency fraction digits |
| Dùng double cho tiền | Sai số dấu phẩy động | BigDecimal và quy tắc scale |
| Làm tròn ngầm trong mapper | Thay đổi số tiền không được phép | Reject precision sai hoặc gọi rounding policy rõ ràng |
| Trộn mapping với business policy | Adapter quyết định nghiệp vụ | Mapper dịch; use case/domain quyết định |
| Chỉ test mapper bằng mock | Không kiểm tra logic chuyển đổi thật | Tạo DTO và model thật |
| Chỉ test happy path | Bỏ sót unknown/null/boundary | Thêm negative và edge cases |
| Test mapper thay cho contract test | Không phát hiện provider drift | Fixture/contract/integration tests |

## 12. Quy trình triển khai

1. Đọc contract bên ngoài và xác định semantics, đơn vị, timezone, nullability và version.
2. Xác định application model độc lập với vendor.
3. Lập bảng mapping cho field, enum và giá trị không hỗ trợ.
4. Viết mapper thuần cho inbound và outbound.
5. Xử lý rõ unknown values, precision, timestamp và lỗi dữ liệu.
6. Viết unit tests cho happy path, boundary và malformed input.
7. Viết contract/integration tests cho serialization và provider behavior.
8. Nối adapter vào output port qua composition root.
9. Theo dõi mapping failures và schema drift trong production.

## 13. Kết luận

Kiểm thử mapping bảo đảm dữ liệu bên ngoài được dịch đúng sang model application và request nội bộ được chuyển đúng sang contract của nhà cung cấp. Application sở hữu model trung lập; adapter sở hữu DTO, mapper và lỗi của vendor. Test mapper nên kiểm tra field, enum, tiền tệ, precision, timezone, optional/null và giá trị chưa hỗ trợ bằng object thật.

Unit tests xác minh logic chuyển đổi; contract/integration tests xác minh schema và giao tiếp thực tế. Không map unknown value về default, không làm tròn tiền hoặc bỏ timezone một cách ngầm định. Giữ các quyết định nghiệp vụ ở use case/domain để thay đổi provider không làm thay đổi ngôn ngữ nội bộ.

**Câu hỏi tự đánh giá:** Khi provider đổi tên field, thêm trạng thái hoặc thay cách biểu diễn số tiền/thời gian, test có chỉ ra chính xác mapping nào cần cập nhật mà không buộc application/domain phụ thuộc schema mới không? Nếu có, adapter đang bảo vệ đúng boundary.
