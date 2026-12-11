# Kiểm tra dữ liệu sau giải mã trước khi dùng trong nghiệp vụ

> **Chương:** Hợp đồng và dữ liệu  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry và quản lý kết nối. Thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Bối cảnh:** Client Java/Spring gọi REST API của nhà cung cấp để lấy đơn hàng, tồn kho, giá và trạng thái giao dịch. Những ví dụ hướng tới Java 17+, Spring Framework 6.1+, Jackson 2.x, Jakarta Bean Validation và Reactor. Cần kiểm tra version thực tế, cấu hình và **hợp đồng cụ thể của API** trước khi dùng production.

## 1. Vì sao HTTP 200 và giải mã JSON thành công vẫn chưa đáng tin?

Giả sử `OrderService` lấy chi tiết đơn hàng từ API đối tác:

```http
GET /v1/orders/ord-104 HTTP/1.1
Host: orders.partner.example
Accept: application/json
Authorization: Bearer <scoped-token>

HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "ord-104",
  "tenantId": "tenant-B",
  "currency": "USD",
  "subtotal": 19.90,
  "discount": 0,
  "tax": 1.99,
  "total": -999999.00,
  "status": "PAID",
  "lines": [
    {"sku": "P-42", "quantity": 2, "unitPrice": 9.95}
  ]
}
```

JSON này **hợp lệ về cú pháp**. Nếu Java DTO dùng `String`, `BigDecimal` và `List` tương ứng, Jackson hoàn toàn có thể tạo object. Tuy nhiên:

- `tenantId` không khớp tenant mà caller được phép đọc.
- `total` âm dù đây là đơn hàng thanh toán thông thường.
- `subtotal - discount + tax` không bằng `total`.
- Trạng thái `PAID` có thể mâu thuẫn với sự kiện thanh toán chưa được xác nhận.
- Nhà cung cấp có thể đổi ý nghĩa trường `status` mà client chưa cập nhật.

Nếu application lập tức lưu database, phát shipment event hoặc hoàn tiền dựa trên DTO vừa giải mã, **dữ liệu bên ngoài đã vượt qua ranh giới tin cậy khi chưa được xác minh**.

### 1.1. Bốn kết quả khác nhau

| Bước | Bảo đảm thực sự | Chưa bảo đảm |
| --- | --- | --- |
| TLS/HTTPS thành công | Có kết nối được bảo vệ và peer được xác thực theo trust configuration | Server trả dữ liệu đúng, caller có quyền dùng dữ liệu |
| HTTP status `200` | Origin/proxy trả response thuộc nhóm thành công | Body đúng schema/hợp đồng và nhất quán |
| JSON deserialization thành công | Body parse được và map sang kiểu Java đã khai báo | Giá trị nằm trong khoảng, đúng tenant, tiền tính đúng |
| Domain validation + trusted mapping | Các invariants đã chọn được kiểm tra | Không tự chứng minh provider nói thật hay sự kiện có hiệu lực ở hệ thống khác |

HTTP client cần đủ cả transport correctness, parsing safety, contract validation và business authorization/consistency.

### 1.2. Mục tiêu học tập

Sau bài, bạn có thể:

1. Xác định ranh giới tin cậy giữa **HTTP response → decoded DTO → validated external representation → domain model → nghiệp vụ**.
2. Phân biệt lỗi parse, lỗi cấu trúc schema, lỗi constraint, mâu thuẫn cross-field và vi phạm quy tắc nghiệp vụ.
3. Kiểm tra field bắt buộc, `null`, kiểu dữ liệu, độ dài, ranges, cardinality, precision, enum, timestamp và identity.
4. Dùng Jakarta Bean Validation **thực sự gọi `Validator.validate`** cho DTO của HTTP client; không nhầm `@Valid` với tự động xác thực response.
5. Kiểm tra invariant nhiều trường và chuyển đổi an toàn sang domain object không hợp lệ thì không thể khởi tạo.
6. Thiết kế JDK HttpClient/Jackson, Spring RestClient và WebClient không dùng dữ liệu trước khi validation PASS.
7. Xử lý `200` nhưng dữ liệu hỏng như một **upstream contract/data failure**, không retry mù hoặc tự sửa thành giá trị mặc định.
8. Giới hạn kích thước/độ sâu response, tránh parser leniency, bảo vệ PII và data provenance.
9. Kiểm thử boundary values, unknown fields, duplicate JSON keys, enum mới, response bị cắt, dữ liệu sai tenant và số tiền sai.
10. Thiết kế metrics, dead-letter/quarantine, cảnh báo, compatibility và rollout cho thay đổi hợp đồng API.

## 2. Ranh giới dữ liệu: deserialize không phải validate

```mermaid
flowchart LR
    A["Untrusted HTTP response<br/>status + headers + body bytes"] --> B{"Transport, size,<br/>media type"}
    B -- "Fail" --> X["Reject + classified error"]
    B -- "Pass" --> C["JSON parser / DTO deserializer"]
    C -- "Fail" --> X
    C -- "Pass" --> D["Schema/Bean Validation"]
    D -- "Fail" --> Y["Invalid upstream data"]
    D -- "Pass" --> E["Cross-field / semantic invariants"]
    E -- "Fail" --> Y
    E -- "Pass" --> F{"Expected identity,<br/>authorization context"}
    F -- "Fail" --> Z["Security / isolation failure"]
    F -- "Pass" --> G["Map to trusted domain value"]
    G --> H["Persist, publish, calculate, decide"]
```

**Điểm chặn chính:** chỉ các domain values đã qua kiểm tra mới được phép đưa vào xử lý nghiệp vụ. Không truyền DTO của provider qua nhiều layers như một domain entity đáng tin.

### 2.1. Những thuật ngữ cần phân biệt

| Thuật ngữ | Ví dụ | Loại lỗi nếu thất bại |
| --- | --- | --- |
| Syntax validation | JSON thiếu dấu ngoặc | Malformed payload |
| Deserialization/type validation | `"quantity": {"x":1}` nhưng DTO cần integer | Parse/mapping failure |
| Structural schema | Thiếu `orderId`, `lines` không phải array | Contract/shape violation |
| Field constraints | `quantity=-1`, `currency=""` | Constraint violation |
| Cross-field invariants | Tổng tiền không bằng tổng lines | Semantic inconsistency |
| Contextual identity | `tenantId` không bằng tenant đã được xác thực | Isolation/security violation |
| Referential integrity | SKU không còn nằm trong catalog tin cậy | Business consistency failure |
| Business authorization | Operation không được phép ở trạng thái hiện tại | Domain rejection |
| Trust in provenance | Response không đến từ upstream đã duyệt | Security/transport boundary failure |

Các loại trên có thể cùng xuất hiện. Một client nên chọn cách **phân loại có thể quan sát**, nhưng trả lỗi an toàn cho caller thay vì lộ nội dung body hoặc credential.

### 2.2. DTO, validated representation và domain object

```text
Provider JSON
    ↓ decode
ExternalOrderDto (chưa đáng tin)
    ↓ Bean Validation
StructurallyValidExternalOrder
    ↓ cross-field, tenant, money, time rules
ValidatedOrderSnapshot
    ↓ mapping/anti-corruption layer
InternalOrder (trusted value; business logic can use)
```

`ValidatedOrderSnapshot` có thể là một wrapper/value type riêng hoặc đơn giản là **kết quả của hàm validation chỉ trả domain value khi hợp lệ**. Mục đích: không để method nghiệp vụ vô tình nhận object chưa kiểm tra.

### 2.3. Validation không thể biến server không đáng tin thành nguồn chân lý

Một payload có `subtotal=19.90`, `total=21.89` và tenant đúng vẫn có thể là số liệu sai so với payment processor. Validation đảm bảo **invariants và điều kiện có thể kiểm tra**, không đảm bảo mọi sự kiện bên ngoài là thật. Với quyết định quan trọng, ứng dụng có thể cần kiểm tra trạng thái authoritative, signature hoặc reconciliation tùy contract.

### 2.4. Fail closed đúng chỗ

Nếu API trả dữ liệu account từ tenant khác hoặc tổng tiền bất hợp lý, không âm thầm dùng bản ghi đó. Tùy use case:

- Chặn toàn bộ operation và báo upstream contract error.
- Quarantine một bản ghi không hợp lệ **nếu** hợp đồng cho phép partial processing.
- Ghi status sync PARTIAL và yêu cầu reconciliation.
- Chuyển sang dữ liệu cũ chỉ khi cache/fallback policy cho phép và caller biết nó stale.

**Không có một fallback mặc định an toàn cho mọi trường hợp.** Đặc biệt, dùng `0`, empty list hoặc `UNKNOWN` để thay dữ liệu hợp đồng hỏng có thể gây quyết định sai nghiêm trọng.

## 3. Hợp đồng response gồm nhiều hơn JSON schema

Ví dụ contract của một endpoint đọc đơn hàng:

| Thành phần | Contract có thể áp dụng |
| --- | --- |
| HTTP | GET, `200` với body, `404` nếu không tìm thấy, `429` khi hết quota |
| Content-Type | `application/json` hoặc media type versioned được duyệt |
| Body envelope | Có `orderId`, `tenantId`, `currency`, `total`, `lines` |
| Money | Decimal exact, không âm, phù hợp ISO currency minor units |
| Collection | Ít nhất 1 line, không vượt giới hạn business |
| Identity | `orderId` khớp path, tenant khớp authenticated context |
| Enum | Chỉ status được hỗ trợ hoặc explicit compatibility mapping |
| Time | ISO-8601 time có offset/time zone xác định |
| Correlation | Trace/provider request ID theo contract, không dùng làm authorization |
| Caching | Private/no-store hoặc policy rõ theo độ nhạy |
| Pagination | `nextCursor` phù hợp trạng thái hasMore nếu endpoint là page |
| Version | Schema/representation version và change compatibility policy |

### 3.1. Status thành công không có nghĩa body hợp lệ

Một provider có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"error":"temporary backend unavailable"}
```

JSON parse được nhưng không phù hợp response schema `Order`. Không coi vì HTTP 200 mà error payload là một order rỗng; cần phân loại **provider contract violation** hoặc vendor-specific error envelope nếu hợp đồng công bố dạng này.

### 3.2. Content-Type cũng phải kiểm tra

```http
HTTP/1.1 200 OK
Content-Type: text/html

<html>login page</html>
```

Client có thể bị redirect tới HTML login page hoặc proxy error page. Đừng “cố parse JSON” bất chấp Content-Type rồi gắn lỗi thành “provider gửi invalid JSON” mà bỏ qua nguyên nhân route/auth. Kiểm tra status, redirect, media type, charset và giới hạn body trước decode.

### 3.3. `Content-Length` không phải biện pháp hạn chế body đủ mạnh

Response có thể không gửi Content-Length, dùng chunked framing, bị nén hoặc khai báo length không đáng tin. Cần **giới hạn số bytes thực sự nhận** và giới hạn decoder/structured document complexity (depth, string length, array length, properties count), kể cả khi Content-Length nhỏ.

### 3.4. Tập hợp constraints gồm hard và soft

| Loại | Ví dụ | Xử lý |
| --- | --- | --- |
| Hard invariant | Tenant khác hoặc tổng tiền âm | Reject/quarantine, alert |
| Protocol requirement | Thiếu required orderId | Reject |
| Compatibility rule | Unknown optional JSON property | Có thể bỏ qua có kiểm soát |
| Business soft limit | Tên quá dài cho UI | Có thể sanitize presentation, **không đổi raw business identity** |
| Suspicious signal | Provider trả 100k lines bất thường | Reject vì resource policy/size, xem incident |

Đừng biến tất cả thành “log warning và tiếp tục” hoặc ngược lại dùng strict rule quá mức khiến một optional field mới làm ngừng toàn bộ tích hợp.

## 4. Mô hình dữ liệu ví dụ: Order DTO từ nhà cung cấp

Một response mẫu **hợp lệ** cho bài:

```json
{
  "orderId": "ord-104",
  "tenantId": "tenant-A",
  "currency": "USD",
  "subtotal": 19.90,
  "discount": 0.00,
  "tax": 1.99,
  "total": 21.89,
  "status": "PAID",
  "createdAt": "2026-12-11T02:59:00Z",
  "lines": [
    {"sku": "P-42", "quantity": 2, "unitPrice": 9.95}
  ]
}
```

Phân lớp:

- **Shape:** các trường đúng JSON types, list chứa objects.
- **Field:** ID không trống; quantity từ 1 đến giới hạn; currency theo định dạng.
- **Arithmetic:** 2 × 9.95 = 19.90; 19.90 − 0 + 1.99 = 21.89.
- **Context:** request đọc `ord-104` của `tenant-A`; response phải cùng identity.
- **Domain state:** `PAID` chỉ có nghĩa theo API contract; có thể cần xác minh với payment ledger trước khi cấp hàng.

### 4.1. Vì sao chọn BigDecimal thay double?

Trong Java, số nhị phân dấu phẩy động không biểu diễn chính xác mọi decimal:

```java
double a = 0.1 + 0.2; // Không chính xác bằng 0.3 theo binary float.
```

Với tiền, nên parse JSON numeric thành `BigDecimal`, giữ quy tắc rounding/currency scale rõ, không biến tổng tiền thành `double` rồi đối chiếu `==`.

### 4.2. Null, thiếu field và giá trị rỗng khác nhau

```json
{"orderId": null}
```

```json
{}
```

```json
{"orderId": ""}
```

Chúng có thể mang ý nghĩa khác nhau theo hợp đồng. Khi dùng Java record, Jackson có thể map missing và explicit null vào `null` nếu không cấu hình strictness; Bean Validation `@NotBlank` sẽ bắt cả null/blank, nhưng **không phân biệt missing vs explicit null**. Nếu contract yêu cầu sự khác biệt, phải kiểm tra JSON tree/parser hoặc custom deserializer trước khi map.

### 4.3. Boolean và primitive defaults

```java
record BadExternalFlag(boolean paid) {}
```

Nếu `paid` vắng mặt, kiểu primitive `boolean` có thể thành `false` theo đường deserialization/configuration. Điều này **che mất trường bắt buộc thiếu**, dễ làm sai logic. Ở external DTO, cân nhắc `Boolean` với `@NotNull` hoặc cấu hình Jackson yêu cầu creator properties; chỉ map sang primitive trong domain object **sau validation**.

### 4.4. Optional khác với “không cần kiểm tra”

Một trường `discountCode` không bắt buộc có thể:

- Vắng mặt → không áp discount.
- `null` → theo contract, có thể tương đương absent hoặc bị cấm.
- Chuỗi không rỗng → kiểm tra length/charset/pattern.

Không suy `@Nullable` đồng nghĩa mọi giá trị đều chấp nhận; cần constraints cho giá trị **nếu có** và tác động tới các trường khác.

## 5. Java records + Jakarta Bean Validation cho các constraints cơ bản

Với Spring Boot/Framework hỗ trợ Jakarta Validation, sử dụng `jakarta.validation` và provider như Hibernate Validator. Các annotations **chỉ mô tả constraint** cho tới khi một `Validator` hoặc integration tương ứng thực thi chúng.

### 5.1. External DTO có constraints

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record ExternalOrderDto(
        @NotBlank @Size(max = 80) String orderId,
        @NotBlank @Size(max = 80) String tenantId,
        @NotBlank @Pattern(regexp = "[A-Z]{3}") String currency,
        @NotNull @DecimalMin("0.00")
        @Digits(integer = 12, fraction = 3) BigDecimal subtotal,
        @NotNull @DecimalMin("0.00")
        @Digits(integer = 12, fraction = 3) BigDecimal discount,
        @NotNull @DecimalMin("0.00")
        @Digits(integer = 12, fraction = 3) BigDecimal tax,
        @NotNull @DecimalMin("0.00")
        @Digits(integer = 12, fraction = 3) BigDecimal total,
        @NotBlank String status,
        @NotNull Instant createdAt,
        @NotEmpty @Size(max = 500)
        List<@NotNull @Valid ExternalLineDto> lines
) {}

public record ExternalLineDto(
        @NotBlank @Size(max = 100) String sku,
        @NotNull @Min(1) @Max(1_000_000) Integer quantity,
        @NotNull @DecimalMin("0.00")
        @Digits(integer = 12, fraction = 3) BigDecimal unitPrice
) {}
```

Annotations trên record components được Bean Validation áp dụng với **supported provider**; `@Valid` cascade kiểm tra từng item trong `lines`. Khi dùng JSON numeric cho `BigDecimal`, Jackson có thể map chính xác decimal lexical representation (khác `double` trung gian nếu cấu hình đúng); cần tránh một pipeline parse sang double rồi convert lại.

### 5.2. Những constraint này chưa đủ

DTO trên vẫn chấp nhận:

- `currency="ZZZ"` nếu regex chỉ biết ba chữ in hoa nhưng code này không phải ISO currency hợp lệ.
- `status="TELEPORTED"` nếu chuỗi không trống.
- `subtotal=10` nhưng tổng đơn giá các lines là 30.
- `discount>subtotal` và `tax` âm? `tax` âm bị @DecimalMin chặn, nhưng cross-field logic vẫn cần.
- `tenantId` và `orderId` khác request context.
- `createdAt` ở tương lai xa hoặc ngoài business time window.
- `lines` chứa cùng SKU hai lần khi hợp đồng cấm.

Đó là công việc của **semantic/domain validation**, không phải lỗi của Bean Validation.

### 5.3. Kích hoạt Validator thật sự

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import java.util.Set;

public final class ExternalDtoValidator {
    private final Validator validator;

    public ExternalDtoValidator(Validator validator) {
        this.validator = validator;
    }

    public void requireValid(ExternalOrderDto dto) {
        if (dto == null) {
            throw new InvalidUpstreamDataException(
                    "External order is null");
        }

        Set<ConstraintViolation<ExternalOrderDto>> errors =
                validator.validate(dto);
        if (!errors.isEmpty()) {
            // Không log raw rejected values: có thể chứa PII.
            throw new InvalidUpstreamDataException(
                    "External order violates "
                    + errors.size() + " structural constraints");
        }
    }
}

public final class InvalidUpstreamDataException
        extends RuntimeException {
    public InvalidUpstreamDataException(String message) {
        super(message);
    }
    public InvalidUpstreamDataException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
```

Trong Spring Boot, nếu có Bean Validation provider được cấu hình, có thể inject `jakarta.validation.Validator` vào bean/service. Ở môi trường standalone, cần tạo `ValidatorFactory` từ `Validation.buildDefaultValidatorFactory()`, quản lý vòng đời factory và provider phù hợp.

**Điểm cốt lõi:** `RestClient.retrieve().body(ExternalOrderDto.class)` và `WebClient.bodyToMono(ExternalOrderDto.class)` **không mặc nhiên thực hiện toàn bộ Bean Validation annotations** cho một response DTO. Cần gọi validator trong data boundary rõ ràng.

### 5.4. Nhận diện “field sai” mà không lộ dữ liệu

Ứng dụng có thể ghi vi phạm theo **property path và constraint type**:

```text
external_contract_violation:
  provider = orders-partner
  schema_version = v1
  field = lines[2].quantity
  rule = Min
  response_id = sanitized-trace-id
```

Không ghi raw `invalidValue` khi trường có thể chứa email, địa chỉ, token, order ID nhạy cảm hoặc số tài khoản. Đặt giới hạn metric cardinality: path có index động nên chuẩn hóa thành `lines[*].quantity` hoặc nhóm field cố định.

## 6. Kiểm tra số, tiền tệ và invariant liên trường

### 6.1. Tiền là giá trị có đơn vị, không chỉ BigDecimal

Các đồng tiền có số chữ số thập phân khác nhau theo quy tắc ISO/currency provider:

| Currency | Ví dụ minor units thông thường |
| --- | --- |
| USD | 2 |
| JPY | 0 |
| KWD | 3 |

Không hardcode mọi tiền có hai chữ số thập phân. Nếu provider dùng minor units (integer cents), áp dụng converter theo contract; không tự đoán một số `1999` là `19.99`.

### 6.2. Dùng so sánh số chính xác

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;

public final class MoneyRules {
    private MoneyRules() {}

    public static BigDecimal moneyInCurrencyScale(
        BigDecimal amount, Currency currency) {
    if (amount == null) {
        throw new InvalidUpstreamDataException(
                "Missing monetary amount");
    }
    int digits = currency.getDefaultFractionDigits();
    if (digits < 0) {
        throw new InvalidUpstreamDataException(
                "Unsupported currency fraction digits");
    }
    try {
        return amount.setScale(
                digits, RoundingMode.UNNECESSARY);
    } catch (ArithmeticException ex) {
        throw new InvalidUpstreamDataException(
                "Amount has excess non-zero fractions", ex);
    }
}
}
```

`RoundingMode.UNNECESSARY` từ chối âm thầm làm tròn số không biểu diễn được ở scale mong muốn. Nó **không tự kiểm soát** precision tổng thể, cực trị hay chính sách tính thuế/discount của provider; cần constraints về độ lớn và business contract riêng.

### 6.3. Cross-field validation: tổng đơn hàng

Đặt:

\[
subtotal = \sum_{line \in lines}(quantity_{line}\times unitPrice_{line})
\]

\[
total = subtotal-discount+tax
\]

Các phương trình này **chỉ đúng nếu hợp đồng API quy định như vậy**, ví dụ không có shipping fee, tip, rounding adjustment, handling fee, tax included pricing hoặc promotions phân bổ đặc biệt. Nếu provider có các thành phần khác, phải dùng đúng hợp đồng, không tự suy “mọi order đều có công thức đơn giản”.

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.HashSet;
import java.util.Set;

public final class OrderSemantics {
    private OrderSemantics() {}

    public static Currency requireCurrency(String code) {
        try {
            Currency value = Currency.getInstance(code);
            if (value == null) {
                throw new IllegalArgumentException(
                        "Currency unavailable");
            }
            return value;
        } catch (IllegalArgumentException ex) {
            throw new InvalidUpstreamDataException(
                    "Unsupported ISO currency code", ex);
        }
    }

    public static void requireTotals(
            ExternalOrderDto dto, Currency currency) {
        BigDecimal sumOfLines = BigDecimal.ZERO;
        Set<String> seenSku = new HashSet<>();

        for (ExternalLineDto line : dto.lines()) {
            // Precondition: DTO and nested records passed Bean Validation.
            if (!seenSku.add(line.sku())) {
                throw new InvalidUpstreamDataException(
                        "Duplicate SKU in order");
            }
            BigDecimal extended =
                    line.unitPrice().multiply(
                            BigDecimal.valueOf(line.quantity()));
            sumOfLines = sumOfLines.add(extended);
        }

        BigDecimal subtotal =
                MoneyRules.moneyInCurrencyScale(dto.subtotal(), currency);
        BigDecimal discount =
                MoneyRules.moneyInCurrencyScale(dto.discount(), currency);
        BigDecimal tax =
                MoneyRules.moneyInCurrencyScale(dto.tax(), currency);
        BigDecimal total =
                MoneyRules.moneyInCurrencyScale(dto.total(), currency);

        if (subtotal.compareTo(sumOfLines) != 0) {
            throw new InvalidUpstreamDataException(
                    "Subtotal differs from line items");
        }
        if (discount.compareTo(subtotal) > 0) {
            throw new InvalidUpstreamDataException(
                    "Discount exceeds subtotal");
        }
        if (subtotal.subtract(discount).add(tax)
                .compareTo(total) != 0) {
            throw new InvalidUpstreamDataException(
                    "Order total is inconsistent");
        }
    }
}
```

Với ví dụ này, line price 9.95 × quantity 2 = 19.90, total 19.90 − 0 + 1.99 = 21.89. Dùng `compareTo` vì `BigDecimal.equals` còn xét scale (`19.9` khác `19.90` theo `equals` dù giá trị toán học bằng nhau). Bảo vệ quantity/array size bằng validator trước khi tính để tránh công việc khổng lồ/denial of service.

### 6.4. Nguy cơ làm tròn âm thầm

```java
// Phản mẫu nếu hợp đồng không cho phép tự sửa dữ liệu.
BigDecimal repaired = externalTotal.setScale(
        2, RoundingMode.HALF_UP);
```

Nếu provider gửi `total=12.345` USD và contract không định nghĩa cách làm tròn, tự ép thành 12.35 rồi chuyển tiền là hành động **thay đổi dữ liệu nghiệp vụ**. Nên từ chối và yêu cầu provider sửa, hoặc dùng rounding algorithm đã được công bố rõ trong hợp đồng.

### 6.5. Giá trị số cực lớn

`BigDecimal` có thể chứa số rất lớn. Trước khi dùng cho tiền, số lượng, phân bổ hay pagination offset, áp dụng `@Digits`, min/max, limits tổng và giới hạn complexity của parser. Không gọi `toBigIntegerExact` hoặc ép sang `long` mà không kiểm tra overflow.

## 7. Kiểm tra identity, tenant và quyền truy cập

Một API trả đúng JSON structure **không có nghĩa dữ liệu thuộc người yêu cầu**.

### 7.1. So khớp với request context, không tin response tự khai

Caller yêu cầu:

```text
authenticated tenant: tenant-A
requested orderId:    ord-104
downstream token aud: orders-api
expected provider:    orders-partner
```

Response chứa:

```json
{
  "orderId": "ord-104",
  "tenantId": "tenant-B"
}
```

Không được lấy `tenantId` từ response rồi coi tenant-B là người có quyền. So với **expected context được xác thực tại ứng dụng**, không lấy context từ cùng JSON chưa đáng tin.

### 7.2. Immutable request context

```java
public record OrderRequestContext(
        String expectedTenantId,
        String expectedOrderId,
        String providerAlias) {
    public OrderRequestContext {
        if (expectedTenantId == null
                || expectedTenantId.isBlank()
                || expectedOrderId == null
                || expectedOrderId.isBlank()) {
            throw new IllegalArgumentException(
                    "Expected identity is required");
        }
    }
}
```

Context này phải đến từ authorization layer, tenant resolution được xác minh và route configuration tin cậy. Không dùng raw `X-Tenant-ID` do client ngoài gửi vào mà chưa kiểm tra.

### 7.3. So identity trước khi chuyển sang domain

```java
static void requireIdentity(
        ExternalOrderDto dto, OrderRequestContext ctx) {
    if (!ctx.expectedTenantId().equals(dto.tenantId())) {
        throw new InvalidUpstreamDataException(
                "Cross-tenant order response");
    }
    if (!ctx.expectedOrderId().equals(dto.orderId())) {
        throw new InvalidUpstreamDataException(
                "Order ID mismatch");
    }
}
```

Với cross-tenant mismatch, coi đây là **sự cố isolation/security có mức ưu tiên cao hơn lỗi dữ liệu bình thường**, không tự cache payload và tuyệt đối không log body. Có thể đưa provider request ID và correlation ID đã redaction vào incident record.

### 7.4. Content keys, ETag và tenant

`ETag`, cursor, cache key hoặc object ID từ provider không phải bằng chứng authorization. Một validator trùng nhau giữa tenants không làm cho body của tenant-A an toàn với tenant-B. Nếu có caching, partition theo security context và honor `Vary`/`Cache-Control` đúng contract.

### 7.5. Tránh security downgrade khi fallback

Nếu tenant mismatch, **không** fallback sang một cached response toàn cục chỉ theo `orderId`. Đây có thể tạo lỗ hổng dữ liệu xuyên tenant ngay cả khi request mới đã được validation ngăn đúng.

## 8. Enum, trạng thái và phiên bản hợp đồng

### 8.1. Tránh biến giá trị lạ thành trạng thái có quyền rộng

Provider có thể gửi các trạng thái:

```text
NEW
PAID
CANCELLED
```

Sau một lần nâng phiên bản, provider bổ sung `PENDING_REVIEW`. Nếu client tự map mọi unknown value thành `PAID` hoặc `APPROVED`, lỗi compatibility có thể trở thành lỗi nghiệp vụ nghiêm trọng.

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}

public final class OrderStatusRules {
    private OrderStatusRules() {}

    public static OrderStatus parse(String external) {
        return switch (external) {
            case "NEW" -> OrderStatus.NEW;
            case "PAID" -> OrderStatus.PAID;
            case "CANCELLED" -> OrderStatus.CANCELLED;
            default -> throw new InvalidUpstreamDataException(
                    "Unsupported order status");
        };
    }
}
```

**Khi nào được dùng `UNKNOWN`?** Nếu hợp đồng nghiệp vụ cho phép hiển thị trạng thái chưa hỗ trợ nhưng **cấm thực thi nghiệp vụ nhạy cảm**, có thể tạo một state `UNKNOWN` với hành vi fail-safe. Ví dụ UI hiển thị “đang chờ cập nhật” nhưng không tự giao hàng, thanh toán, hoàn tiền hoặc hủy. Đừng áp dụng fallback UNKNOWN như một giải pháp chung để bỏ qua schema drift.

### 8.2. Strict và lenient phải phân theo tính chất field

| Thay đổi provider | Cách xử lý thường phù hợp |
| --- | --- |
| Thêm optional field không ảnh hưởng contract cũ | Có thể ignore có kiểm soát và quan sát schema drift |
| Bỏ field bắt buộc | Reject hoặc activate version-specific adapter |
| Đổi type `total` từ number sang array | Reject |
| Thêm enum status mới ảnh hưởng workflow | Quarantine/fail-safe + upgrade mapping |
| Thêm enum chỉ dùng để hiển thị | Có thể unknown display-state nếu contract cho phép |
| Đổi semantics của `currency`/`amount` | Breaking, cần versioned contract |
| Đổi đơn vị số tiền từ dollars sang cents | Breaking, tuyệt đối không tự đoán |
| Thêm một optional metadata dictionary | Có thể preserve/ignore tùy storage/rules |

Không bật strict parsing cho mọi unknown field một cách máy móc nếu API cam kết có thể thêm fields; cũng không bỏ mọi field lạ nếu chúng thay đổi ý nghĩa dữ liệu.

### 8.3. Versioned adapters

```text
provider media type / schemaVersion
    ├─ v1 -> ExternalOrderV1Dto -> V1Validator -> TrustedOrder
    └─ v2 -> ExternalOrderV2Dto -> V2Validator -> TrustedOrder
```

Mỗi adapter giữ semantics của một contract version. Không trộn biến thể JSON trong cùng DTO với hàng loạt `null`/`if` có thể tạo lỗ hổng validation. Không lấy `schemaVersion` từ body chưa xác thực để đổi endpoint hay bỏ authorization; version chỉ chọn parser/validator được phép trong danh sách hỗ trợ.

### 8.4. Backward, forward và semantic compatibility

- **Backward compatible:** consumer mới vẫn xử lý dữ liệu cũ theo contract.
- **Forward compatible:** consumer cũ có thể xử lý một số extensions không phá semantics.
- **Semantic compatibility:** cùng tên/type fields vẫn có cùng ý nghĩa nghiệp vụ.

Một field `total` vẫn là JSON number nhưng thay từ “giá trước thuế” thành “giá sau thuế” là breaking **về semantics**, dù OpenAPI schema không đổi. Bởi vậy schema diff và integration contract tests phải đi cùng rule tests.

## 9. Ngày giờ, timezone và thứ tự sự kiện

### 9.1. Nên đòi timestamp có offset rõ ràng

```json
{
  "createdAt": "2026-12-11T02:59:00Z",
  "paidAt": "2026-12-11T03:02:00+00:00"
}
```

`Instant` phù hợp cho mốc thời gian tuyệt đối, trong khi `LocalDateTime` **không mang offset/timezone**. Không tự diễn giải một local datetime chưa có zone thành UTC nếu hợp đồng không nói vậy.

### 9.2. Kiểm tra tính hợp lệ nghiệp vụ của thời gian

Ví dụ invariants tùy contract:

- `createdAt` không trước ngày provider bắt đầu hoạt động (nếu có policy).
- `paidAt` không trước `createdAt` nếu nghiệp vụ đòi.
- `cancelledAt` và `paidAt` không cùng tồn tại nếu trạng thái mutual exclusive.
- Timestamp không vượt tương lai xa so với clock một cách bất thường.
- API cung cấp milliseconds vs seconds epoch phải được cấu hình đúng, không suy theo số chữ số.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class OrderTimeRules {
    private OrderTimeRules() {}

    public static void requireReasonableCreationTime(
            Instant createdAt, Clock clock) {
        Instant now = clock.instant();
        Instant latest = now.plus(Duration.ofMinutes(5));
        if (createdAt.isAfter(latest)) {
            throw new InvalidUpstreamDataException(
                    "Creation timestamp is too far in the future");
        }
    }
}
```

Đoạn này chấp nhận lệch giờ tới 5 phút **chỉ để minh họa**. Trong production, chọn giới hạn theo provider clock skew/SLA, không chặn các lịch sử hợp lệ khi đồng bộ dữ liệu cũ. Inject `Clock` để test deterministic.

### 9.3. Cẩn thận với DST và local dates

Một đơn hàng có `billingDate` theo địa phương cần `LocalDate` và timezone của business context; chuyển mọi timestamp sang UTC rồi suy billing date ở UTC có thể sai ngày tại ranh giới múi giờ hoặc DST. Field type phải phản ánh semantics: instant, local date, local time hay zoned event.

### 9.4. Order và dữ liệu đến trễ

Trong hệ thống eventual consistency, dữ liệu có `updatedAt` nhỏ hơn snapshot đã lưu có thể là event cũ đến trễ; không mặc định ghi đè domain state mới. Cần provider version/sequence, ETag, event IDs, ordering và reconciliation policy. Validation riêng từng response không giải quyết concurrency/update-ordering nếu không có versioning strategy.

## 10. Dữ liệu không chỉ JSON: nested objects, arrays và pagination

### 10.1. Empty vs absent collections

```json
{"items":[],"hasMore":false}
```

Không đồng nghĩa:

```json
{"hasMore":true}
```

Trong trường hợp thứ hai, `items` thiếu; parser có thể gán `null`. Ở API pagination, điều kiện kết thúc phải theo contract (ví dụ `hasMore=false` hoặc `nextCursor=null`), **không tự đổi lỗi page decoding thành empty list và coi job thành công**.

### 10.2. Cross-field pagination invariant

Giả sử response:

```json
{
  "items": [{"id":"A"}],
  "hasMore": true,
  "nextCursor": null
}
```

Nếu hợp đồng nói `hasMore=true` bắt buộc có next cursor:

```java
record ExternalPage<T>(
        java.util.List<T> items,
        Boolean hasMore,
        String nextCursor) {}

static void requirePageConsistent(ExternalPage<?> page) {
    if (page == null
            || page.items() == null
            || page.hasMore() == null) {
        throw new InvalidUpstreamDataException(
                "Page missing required fields");
    }
    if (page.hasMore()
            && (page.nextCursor() == null
                || page.nextCursor().isBlank())) {
        throw new InvalidUpstreamDataException(
                "nextCursor required when hasMore");
    }
}
```

Với API trả trang rỗng nhưng vẫn có next cursor, **không** kết thúc chỉ vì `items.isEmpty()`; với API dùng `total` thay vì hasMore, kiểm tra logic tương ứng.

### 10.3. Liên kết tự sinh từ response là dữ liệu chưa đáng tin

```json
{"next":"https://unapproved.example.test/collect"}
```

Nếu client lập tức GET `next` và forward Bearer token, response data đã chuyển thành **outbound destination** không được kiểm tra → SSRF/credential leak. Dùng fixed approved base URI + opaque cursor nếu API cho phép; nếu phải follow `Link` URL, kiểm tra scheme/host/port/origin, redirect policy và egress network boundary.

### 10.4. Giới hạn nested depth và số lượng records

Một JSON có 20.000 levels lồng nhau, string hàng trăm MB hoặc array với hàng triệu phần tử có thể gây memory/CPU/stack exhaustion. Không chỉ dùng `@Size(max=500)` vì validation xảy ra **sau** khi toàn bộ JSON đã được parse thành objects. Cần parser constraints và response byte limit **trước khi decode**.

## 11. Xử lý chuỗi: format, canonicalization và dữ liệu nguy hiểm

### 11.1. Trim và normalize không phải lúc nào cũng được phép

Với tên người hiển thị, trimming whitespace có thể hợp lý. Với order ID, API key, SKU hoặc signed identifier, tự `trim()`, lowercase hoặc Unicode-normalize có thể đổi danh tính:

```text
"SKU-01" != "sku-01" khi provider IDs case-sensitive
" A-001" có thể là giá trị invalid, không phải "A-001"
```

Trước khi normalize, xác định contract. Nếu provider yêu cầu uppercase ASCII SKU, tốt hơn **validate và reject** giá trị không hợp lệ thay vì âm thầm sửa rồi dùng để lookup nhầm resource.

### 11.2. Regex phải có giới hạn độ dài và complexity

`@Pattern` phù hợp mã đơn giản như `[A-Z0-9-]{1,64}`, nhưng regex quá phức tạp trên string cực dài có thể gây ReDoS. Giới hạn kích thước ở parser, `@Size` trước khi chạy regex phức tạp, và dùng pattern có thời gian chạy dễ dự đoán.

### 11.3. Unicode, confusables và identity

Hai chuỗi nhìn giống nhau có thể gồm Unicode code points khác nhau. Với identifiers security-sensitive, dùng canonical format được provider quy định, ví dụ ASCII UUID/ULID/token; không tự áp dụng Unicode normalization cho opaque IDs nếu server không cam kết.

### 11.4. Không “sanitize” dữ liệu để thay validation

Một string từ upstream có thể được dùng ở:

- HTML/UI: encode theo **HTML context**.
- SQL: bind parameters, không nối chuỗi.
- URLs: encode query/path đúng và allowlist destinations.
- Logs: structured logging và redaction.
- Shell/filesystem: tránh đưa raw strings làm command/path.

Input validation và **output encoding theo context** là hai biện pháp bổ sung, không thay nhau. Dữ liệu đã qua `@NotBlank` vẫn có thể chứa ký tự nguy hiểm khi đưa vào HTML hay SQL.

## 12. Cấu hình Jackson an toàn cho upstream không đáng tin

### 12.1. Chọn profile mapper theo contract

Jackson có nhiều tùy chọn permissive/strict, ví dụ:

- Unknown fields: bỏ qua hoặc fail theo compatibility policy.
- Number-to-integer coercion: có được map `1.7` thành `1` không?
- String-to-number coercion: có được parse `"19.90"` thành BigDecimal không?
- Missing creator properties: có reject ngay hay để Bean Validation xử lý?
- Duplicate JSON keys: có reject hay chấp nhận “giá trị cuối thắng”?
- Date/time module và timezone defaults.
- Maximum nesting depth, string length, number length, document bytes.

**Không dùng một global ObjectMapper permissive** rồi tin mọi API có cùng hợp đồng. Có thể tạo mapper/config riêng tại external adapter hoặc use explicit DTO deserializers.

### 12.2. Giới hạn parser complexity (Jackson 2.15+)

Ví dụ minh họa cấu hình parser với `StreamReadConstraints` (API có thể khác theo Jackson release):

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

JsonFactory jsonFactory = JsonFactory.builder()
        .streamReadConstraints(
                StreamReadConstraints.builder()
                        .maxNestingDepth(40)
                        .maxStringLength(100_000)
                        .maxNumberLength(100)
                        .build())
        .build();

ObjectMapper mapper = new ObjectMapper(jsonFactory);
mapper.registerModule(new JavaTimeModule());
mapper.enable(JsonParser.Feature.STRICT_DUPLICATE_DETECTION);
mapper.enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
mapper.disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT);
```

Đây là một phần hardening, **không phải toàn bộ chính sách JSON schema**. Nếu đang dùng Jackson version trước 2.15, `StreamReadConstraints` có thể chưa tồn tại hoặc API khác; chọn version được patch và kiểm tra release docs. Spring Boot thường quản lý Jackson version/module qua BOM; một custom mapper phải giữ cấu hình Java time, naming, naming strategies và serialization/deserialization contract tương thích.

### 12.3. Duplicate keys nên có quy tắc rõ

```json
{
  "tenantId": "tenant-A",
  "tenantId": "tenant-B"
}
```

JSON trùng property name có thể được parser/consumer xử lý khác nhau (first-wins/last-wins/error). Nếu tầng bảo mật kiểm tra một giá trị còn tầng khác dùng giá trị khác, đây là parser differential nguy hiểm. Với fields định danh và tiền tệ nhạy cảm, **reject duplicate keys** ở parser thay vì đoán thứ tự ưu tiên.

### 12.4. Tắt một số coercions để tránh giá trị bị biến đổi

```json
{"quantity": 1.9}
```

Nếu DTO có `Integer quantity`, không cho phép 1.9 bị cắt thành 1. `FAIL_ON_UNKNOWN_PROPERTIES` hoặc `FAIL_ON_MISSING_CREATOR_PROPERTIES` có thể phù hợp theo contract riêng, nhưng cần phân biệt optional fields và khả năng forward compatibility trước khi bật rộng.

### 12.5. Không bật polymorphic default typing cho JSON không đáng tin

Tránh cấu hình Jackson default typing bất an toàn hoặc deserialization kiểu Java tùy ý từ trường như `@class` do provider/attacker điều khiển. Nếu polymorphism là hợp đồng có thật, dùng explicit subtypes, type discriminator allowlist và validator cho từng subtype; không để payload chọn lớp Java tùy ý.

### 12.6. Chặn trailing content và ambiguity

```text
{"orderId":"ord-104"} {"orderId":"different"}
```

Một decoder chỉ parse JSON object đầu rồi bỏ trailing tokens có thể tạo khác biệt với gateway/audit log. `FAIL_ON_TRAILING_TOKENS` giúp nhận biết dữ liệu ngoài expected single JSON document. Tương tự, cần parse media type/charset theo hợp đồng thay vì silently accept arbitrary content.

### 12.7. Chặn response bytes ở transport trước parse

Parser constraints chống các cấu trúc quá phức tạp **sau khi bytes đã tới parser**, nhưng HTTP layer vẫn có thể tải response lớn/nén mạnh vào heap nếu dùng body handler buffer toàn bộ. Cần giới hạn tổng bytes nhận **kể cả khi không có Content-Length**; với compressed responses, xem giới hạn *giải nén* riêng để chống decompression bombs.

### 12.8. Luôn giữ error payload ở ranh giới khác success payload

`application/problem+json` hoặc vendor-specific error envelope nên được parse bằng **error DTO** và mapping status rõ ràng, không map vào `ExternalOrderDto`. Nếu HTTP 200 chứa error envelope trái contract, đừng âm thầm coi như order có all-null fields; phát contract failure riêng.

## 13. Dòng dữ liệu lý tưởng: decode → validate → map

### 13.1. Không gọi nghiệp vụ trực tiếp trên DTO ngoài

Phản mẫu:

```java
ExternalOrderDto dto = httpClient.fetchOrder(orderId);
paymentService.capture(dto.total()); // Sai: chưa kiểm tra!
shipmentService.enqueue(dto.orderId(), dto.lines());
```

Đúng hơn:

```text
HTTP response
  -> ExternalOrderDto
  -> Bean Validation
  -> Money/time/status/context invariants
  -> TrustedOrder
  -> business handler
```

### 13.2. Trusted domain model không expose raw external DTO

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;
import java.util.List;

public record TrustedOrder(
        String id,
        String tenantId,
        Currency currency,
        BigDecimal total,
        OrderStatus status,
        Instant createdAt,
        List<TrustedLine> lines
) {
    public TrustedOrder {
        if (id == null || id.isBlank()
                || tenantId == null || tenantId.isBlank()
                || currency == null || total == null
                || status == null || createdAt == null
                || lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException(
                    "TrustedOrder invariant violated");
        }
        lines = List.copyOf(lines);
    }
}

public record TrustedLine(
        String sku, int quantity, BigDecimal unitPrice) {}
```

Khi một `TrustedOrder` được tạo sau pipeline, business services nhận giá trị có invariants đã được kiểm tra; vẫn phải thực hiện **business permission checks** và decisions riêng cho operation.

### 13.3. Boundary service duy nhất tạo trusted value

```java
import jakarta.validation.Validator;
import java.time.Clock;
import java.util.Currency;
import java.util.List;

public final class OrderBoundary {
    private final ExternalDtoValidator structure;
    private final Clock clock;

    public OrderBoundary(Validator validator, Clock clock) {
        this.structure = new ExternalDtoValidator(validator);
        this.clock = clock;
    }

    public TrustedOrder accept(
            ExternalOrderDto dto, OrderRequestContext context) {
        structure.requireValid(dto);
        requireIdentity(dto, context);

        Currency currency =
                OrderSemantics.requireCurrency(dto.currency());
        OrderStatus status = OrderStatusRules.parse(dto.status());
        OrderSemantics.requireTotals(dto, currency);
        OrderTimeRules.requireReasonableCreationTime(
                dto.createdAt(), clock);

        List<TrustedLine> lines = dto.lines().stream()
                .map(line -> new TrustedLine(
                        line.sku(),
                        line.quantity(),
                        MoneyRules.moneyInCurrencyScale(
                                line.unitPrice(), currency)))
                .toList();

        return new TrustedOrder(
                dto.orderId(),
                dto.tenantId(),
                currency,
                MoneyRules.moneyInCurrencyScale(
                        dto.total(), currency),
                status,
                dto.createdAt(),
                lines);
    }

    private static void requireIdentity(
            ExternalOrderDto dto, OrderRequestContext context) {
        if (!context.expectedTenantId().equals(dto.tenantId())
                || !context.expectedOrderId().equals(dto.orderId())) {
            throw new InvalidUpstreamDataException(
                    "Order identity mismatch");
        }
    }
}
```

`requireIdentity` trong `OrderBoundary` hiện thực kiểm tra ở mục 7; dự án thật có thể tách thành `OrderIdentityRules` để dùng chung. Mỗi class public thuộc file Java riêng theo cấu trúc dự án.

**Precondition:** `structure.requireValid(dto)` phải chạy **trước** code dereference nested lines, quantity, currency và BigDecimal; nếu không, null có thể gây NPE thay vì classified upstream contract error.

### 13.4. Một điểm thay đổi khi provider đổi contract

Khi provider bổ sung fee hoặc thay quantity semantics, sửa `ExternalOrderDto`, `OrderSemantics` và `OrderBoundary`/versioned adapter theo contract. Business domain có thể giữ ổn định. Đây là **anti-corruption layer**: không để tên fields và quirks của vendor lan khắp ứng dụng.

## 14. JDK HttpClient: chỉ return domain value sau khi kiểm tra

JDK `java.net.http.HttpClient` thực hiện HTTP exchange, nhưng không tự biết hợp đồng đơn hàng. Code gọi phải phân tách:

1. Status/headers/transport.
2. Bytes thực nhận và resource bounds.
3. JSON deserialization.
4. Bean Validation + semantic/context validation.
5. Trusted domain result.

### 14.1. Tránh để `BodyHandlers.ofString()` buffer vô hạn

```java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

`ofString()` thuận tiện cho payload nhỏ nhưng giữ body trong memory; chỉ kiểm tra `Content-Length` trước khi đọc **không đủ** nếu header thiếu, nén mạnh hoặc body bị stream vô hạn. Với response không đáng tin, nên có transport-level/gateway byte cap và decoder size/complexity cap phù hợp.

### 14.2. Đọc stream có giới hạn bytes

Ví dụ utility đọc body từ JDK `InputStream` tối đa 2 MiB (đơn vị và giới hạn là minh họa):

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

public final class BoundedResponseBody {
    private BoundedResponseBody() {}

    public static byte[] readAtMost(
            InputStream input, int maxBytes) throws IOException {
        if (maxBytes <= 0) {
            throw new IllegalArgumentException("maxBytes");
        }
        ByteArrayOutputStream out =
                new ByteArrayOutputStream(
                        Math.min(maxBytes, 8192));
        byte[] buffer = new byte[8192];
        int count;

        while ((count = input.read(buffer)) != -1) {
            if (count > maxBytes - out.size()) {
                throw new IOException(
                        "Upstream response exceeds byte limit");
            }
            out.write(buffer, 0, count);
        }
        return out.toByteArray();
    }
}
```

Gọi utility trong `try-with-resources` để đóng body stream trên success/error; khi vượt ngưỡng, ngừng đọc và đóng. `InputStream` là body do JDK HTTP handler cung cấp, không tự giả định nó đã được giải phóng khi chỉ nhận headers.

### 14.3. Xác minh media type trước khi parse

```java
import java.util.Locale;

public final class ProviderMediaTypes {
    private ProviderMediaTypes() {}

    public static void requireOrderJson(String contentType) {
        if (contentType == null) {
            throw new InvalidUpstreamDataException(
                    "Missing response Content-Type");
        }

        String type = contentType.split(";", 2)[0]
                .trim()
                .toLowerCase(Locale.ROOT);
        if (!type.equals("application/json")
                && !type.equals(
                        "application/vnd.partner.order+json")) {
            throw new InvalidUpstreamDataException(
                    "Unexpected media type from order provider");
        }
    }
}
```

Tránh `contentType.startsWith("application/json")` vì có thể nhận nhầm `application/jsonp`. Với media type có parameters/quoted content, production nên dùng parser media type chuẩn và supported vendor media types theo contract.

### 14.4. Client một lần gọi

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class JdkPartnerOrderGateway {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final OrderBoundary boundary;
    private final URI approvedBaseUri;

    public JdkPartnerOrderGateway(
            HttpClient http,
            ObjectMapper mapper,
            OrderBoundary boundary,
            URI approvedBaseUri) {
        this.http = http;
        this.mapper = mapper;
        this.boundary = boundary;
        this.approvedBaseUri = approvedBaseUri;
    }

    public TrustedOrder read(OrderRequestContext ctx)
            throws IOException, InterruptedException {
        // Domain ID đã qua validation/canonicalization theo contract.
        URI uri = approvedBaseUri.resolve(
                "/v1/orders/" + encodeOrderId(ctx.expectedOrderId()));
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<InputStream> response = http.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new UpstreamHttpStatusException(
                        response.statusCode());
            }

            ProviderMediaTypes.requireOrderJson(
                    response.headers()
                            .firstValue("Content-Type")
                            .orElse(null));
            byte[] bytes = BoundedResponseBody.readAtMost(
                    body, 2 * 1024 * 1024);
            ExternalOrderDto external;
            try {
                external = mapper.readValue(
                        bytes, ExternalOrderDto.class);
            } catch (com.fasterxml.jackson.core.JsonProcessingException ex) {
                throw new InvalidUpstreamDataException(
                        "Malformed order representation", ex);
            }
            return boundary.accept(external, ctx);
        }
    }

    private static String encodeOrderId(String id) {
        if (!id.matches("[A-Za-z0-9-]{1,80}")) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        return id; // Already safe in a single URI path segment.
    }
}

public final class UpstreamHttpStatusException
        extends RuntimeException {
    private final int status;
    public UpstreamHttpStatusException(int status) {
        super("Upstream HTTP status " + status);
        this.status = status;
    }
    public int status() { return status; }
}
```

**Điểm quan trọng:**

- `approvedBaseUri` đến từ cấu hình đã được duyệt, bắt buộc đúng scheme/host/port và TLS/egress security profile; `resolve` với path bắt đầu bằng `/` giữ origin từ URI tin cậy theo quy tắc URI. Thực thi whitelist/redirect policy ở transport/network, không coi URI.resolve là SSRF guard.
- `encodeOrderId` ví dụ giới hạn ASCII alphanumeric và dấu gạch ngang; không dùng nó cho opaque identifiers không có contract như vậy. Nếu ID có ký tự khác, dùng URI path segment builder/percent encoding chuẩn.
- `BodyHandlers.ofInputStream()` trả stream để caller tiêu thụ; phải đóng. Request timeout của JDK không nhất thiết là **overall deadline cho mọi byte được đọc từ stream sau khi nhận headers**; cần deadline/cancellation và transport timeouts tương ứng.
- Nếu response khác 200, body vẫn được đóng; parse error envelope riêng (có giới hạn) khi cần status details.
- `mapper.readValue` chỉ chạy sau khi hạn chế size và kiểm tra media type; `boundary.accept` quyết định domain trusted.
- Auth bearer token, proxy, TLS, retries, trace context và circuit breaker được cấu hình tại client/transport layer; không hardcode secret.

### 14.5. Tránh một phản mẫu về trả response

```java
// Sai: DTO được đưa tới nghiệp vụ ngay khi decode.
ExternalOrderDto dto = mapper.readValue(bytes, ExternalOrderDto.class);
businessService.process(dto);
```

Gateway nên trả `TrustedOrder`, không trả `ExternalOrderDto` để business code dễ vô tình bỏ qua validation.

## 15. Spring RestClient: validate sau decode, trước khi return

`RestClient` đồng bộ có thể dùng `.retrieve().body(...)` cho use case nhỏ, nhưng với upstream không đáng tin cần xử lý status và response metadata rõ:

### 15.1. Trường hợp đơn giản: object đã decode

```java
public TrustedOrder getOrder(
        RestClient rest,
        OrderBoundary boundary,
        OrderRequestContext ctx) {
    ExternalOrderDto dto = rest.get()
            .uri("/v1/orders/{id}", ctx.expectedOrderId())
            .retrieve()
            .body(ExternalOrderDto.class);

    // Call explicitly: Spring response decoding != Bean Validation.
    return boundary.accept(dto, ctx);
}
```

`boundary.accept(null, ...)` phải reject khi response rỗng hoặc no content được trả trái contract. `retrieve` mặc định ném exception cho đa số 4xx/5xx, cần mapping riêng theo provider (401, 403, 404, 429, 5xx). Mẫu này **không tự kiểm tra body byte cap hoặc Content-Type contract**, chỉ thích hợp khi request factory/gateway/codec đã có giới hạn tương ứng.

### 15.2. `exchange` khi cần kiểm tra status, Content-Type và byte limit

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class RestPartnerOrderGateway {
    private final RestClient rest;
    private final ObjectMapper mapper;
    private final OrderBoundary boundary;

    public RestPartnerOrderGateway(
            RestClient rest,
            ObjectMapper mapper,
            OrderBoundary boundary) {
        this.rest = rest;
        this.mapper = mapper;
        this.boundary = boundary;
    }

    public TrustedOrder read(OrderRequestContext ctx) {
        return rest.get()
                .uri("/v1/orders/{id}", ctx.expectedOrderId())
                .accept(MediaType.APPLICATION_JSON)
                .exchange((request, response) -> {
                    if (response.getStatusCode().value() != 200) {
                        throw new UpstreamHttpStatusException(
                                response.getStatusCode().value());
                    }
                    MediaType media =
                            response.getHeaders().getContentType();
                    ProviderMediaTypes.requireOrderJson(
                            media == null ? null : media.toString());

                    byte[] bytes;
                    try {
                        bytes = BoundedResponseBody.readAtMost(
                                response.getBody(), 2 * 1024 * 1024);
                        ExternalOrderDto external = mapper.readValue(
                                bytes, ExternalOrderDto.class);
                        return boundary.accept(external, ctx);
                    } catch (IOException ex) {
                        throw new InvalidUpstreamDataException(
                                "Unreadable upstream response", ex);
                    }
                });
    }
}
```

`exchange` cho phép xử lý response ở tầng client callback. Theo Spring RestClient API, **default status handlers của `retrieve` không được áp dụng tự động khi dùng `exchange`**; code phải tự phân loại status đúng. `ProviderMediaTypes` dùng danh sách media types được duyệt; khi cần hỗ trợ cú pháp media type phức tạp hơn, thay phép tách đơn giản bằng parser chuẩn nhưng vẫn phải match exact allowed types.

### 15.3. Một bẫy với annotation `@Validated`

`@Validated` trên class/service có thể kích hoạt method validation khi điều kiện Spring/AOP phù hợp, nhưng **response JSON được deserialize trong bodyToMono/body(...), không phải tự được validate bởi annotation controller request**. Cho upstream DTO, gọi `Validator.validate` tại adapter để không phụ thuộc chuyện method interceptors có chạy hay không.

### 15.4. Custom error handler không được “sửa” invalid data

Một `ResponseErrorHandler` hoặc RestClient status handler có thể map 404/429/503 thành typed errors. Nhưng:

- `200` body không hợp lệ **không thuộc lỗi status**, nên phải được kiểm tra sau decode.
- Nếu 404 là “không tìm thấy”, phân biệt với API trả `200 {"items":[]}` theo contract.
- Không trả một DTO có tất cả fields `null` để làm giá trị mặc định sau parsing failure.
- Không retry 200 invalid JSON bằng network loop không giới hạn.

## 16. Spring WebClient: validate trong reactive chain

Reactive flow không thay trust boundary. `bodyToMono(ExternalOrderDto.class)` decode, còn structural/domain validation cần được gọi rõ.

### 16.1. Basic pipeline có empty-body guard

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactivePartnerOrderGateway {
    private final WebClient webClient;
    private final OrderBoundary boundary;

    public ReactivePartnerOrderGateway(
            WebClient webClient, OrderBoundary boundary) {
        this.webClient = webClient;
        this.boundary = boundary;
    }

    public Mono<TrustedOrder> read(OrderRequestContext ctx) {
        return webClient.get()
                .uri("/v1/orders/{id}", ctx.expectedOrderId())
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .bodyToMono(ExternalOrderDto.class)
                .switchIfEmpty(Mono.error(
                        new InvalidUpstreamDataException(
                                "Successful response has no order body")))
                .map(dto -> boundary.accept(dto, ctx));
    }
}
```

Đường đi:

```text
subscribe -> HTTP exchange -> decode body
  -> if empty: contract error
  -> if decoded: structural + semantic + identity validation
  -> emit TrustedOrder
  -> downstream business processing
```

`.switchIfEmpty(...)` quan trọng: nếu HTTP `200` không có body mà Mono kết thúc rỗng, downstream có thể hiểu “không có order” thay vì một **contract failure**. `map` chạy validation trước khi signal `TrustedOrder` được emit.

### 16.2. Phân nhánh theo status và media type

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public Mono<TrustedOrder> readStrict(
        WebClient client,
        OrderBoundary boundary,
        OrderRequestContext ctx) {
    return client.get()
            .uri("/v1/orders/{id}", ctx.expectedOrderId())
            .exchangeToMono(response -> {
                int status = response.statusCode().value();
                if (status != 200) {
                    return response.createException()
                            .flatMap(Mono::error);
                }

                boolean validMedia =
                        response.headers().contentType()
                                .map(type -> type.isCompatibleWith(
                                        MediaType.APPLICATION_JSON))
                                .orElse(false);
                if (!validMedia) {
                    return Mono.error(
                            new InvalidUpstreamDataException(
                                    "Unapproved response media type"));
                }

                return response.bodyToMono(ExternalOrderDto.class)
                        .switchIfEmpty(Mono.error(
                                new InvalidUpstreamDataException(
                                        "Empty successful response")))
                        .map(dto -> boundary.accept(dto, ctx));
            });
}
```

Với `exchangeToMono`, code xử lý explicit status; response body không được consume ở nhánh error cần được cleanup theo semantics của WebClient sau khi returned Mono completes. Nếu cần vendor JSON media type (`application/vnd.partner.order+json`), mở rộng **exact allowlist** và codec phù hợp, không bỏ kiểm tra.

### 16.3. Giới hạn response buffering với WebClient

Ví dụ Spring WebClient builder:

```java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.ExchangeStrategies;

ExchangeStrategies strategies = ExchangeStrategies.builder()
        .codecs(configurer ->
                configurer.defaultCodecs()
                        .maxInMemorySize(1024 * 1024))
        .build();

WebClient client = WebClient.builder()
        .baseUrl("https://orders.partner.example")
        .exchangeStrategies(strategies)
        .build();
```

`maxInMemorySize` giới hạn các đường decode/buffer mà codecs sử dụng (thường gặp `DataBufferLimitException` nếu vượt). Nó **không phải** tổng byte limit tuyệt đối cho mọi streaming consumption hoặc bảo vệ mọi parser complexity; kết hợp response/gateway limits, JSON constraints và transport timeouts. Dùng baseUrl cố định và URI allowlist; một absolute URI có thể override baseUrl.

### 16.4. Validation đồng bộ nặng có thể làm nghẽn event-loop

`map(dto -> boundary.accept(dto, ctx))` chạy trên thread mang signal upstream, có thể là Reactor Netty event-loop. Với vài lines nhỏ, validation nhẹ có thể phù hợp; với hàng chục nghìn records, regex nặng, tính tổng hoặc gọi database, không block event-loop.

Để offload một bước CPU/blocking có kiểm soát:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<TrustedOrder> result = decodeOrderMono
        .flatMap(dto -> Mono.fromCallable(
                        () -> boundary.accept(dto, ctx))
                .subscribeOn(Schedulers.boundedElastic()));
```

`decodeOrderMono` là nguồn `Mono<ExternalOrderDto>` đã decode. BoundedElastic dùng threads để chạy blocking work; không làm dữ liệu tự an toàn hay bảo đảm tài nguyên vô hạn. Với tính toán CPU nặng có thể dùng scheduler chuyên biệt, bounded concurrency và chia batch; với dữ liệu quá lớn, tốt hơn giới hạn kích thước và stream validation. **Không gọi `block()` trong WebFlux event-loop.**

### 16.5. Error channel không phải một dạng dữ liệu rỗng

Nếu validation ném `InvalidUpstreamDataException` trong `map`/`fromCallable`, Reactor đưa nó thành **error signal**. Điều này ngăn downstream `flatMap(order -> ...)` chạy với dữ liệu sai. Đừng thêm:

```java
// Phản mẫu cho dữ liệu cần toàn vẹn.
onErrorResume(ex -> Mono.just(emptyTrustedOrder));
```

...chỉ để “có kết quả”. Nếu fallback business cho phép, nó phải là một domain decision có provenance/quality marker rõ, không phải tạo giả TrustedOrder hợp lệ.

## 17. Validation với dữ liệu phân trang/tổng hợp

Một sync job có thể lấy 200 pages, mỗi page 100 records. Nếu một bản ghi hỏng:

- **All-or-nothing job:** dừng trước commit, báo failed; phù hợp nếu toàn bộ snapshot cần nhất quán.
- **Per-page atomic commit:** validate toàn page trước khi ghi, page lỗi quarantined, sync PARTIAL; không advance cursor như completed.
- **Per-record quarantine:** chỉ lưu records hợp lệ, ghi rõ invalid record count và reconciliation, khi contract cho phép partial ingest.

### 17.1. Không để parser lỗi thành terminal pagination

Phản mẫu:

```java
try {
    PageDto page = decode(json);
    return page.items();
} catch (Exception ex) {
    return java.util.List.of(); // Sai: coi trang lỗi thành trang rỗng.
}
```

Nếu trang lỗi thuộc page 18, trả empty list và kết thúc sẽ làm mất toàn bộ pages phía sau. Lỗi payload phải được phân loại và job ở trạng thái PARTIAL/FAILED/THROTTLED tùy nguyên nhân, không đánh dấu completed.

### 17.2. Validation trước persist và checkpoint

```mermaid
flowchart LR
    A["GET page"] --> B["Decode with limits"]
    B --> C{"Validate page envelope"}
    C -- "Fail" --> X["Stop / quarantine"]
    C -- "Pass" --> D["Validate each record"]
    D -- "Fail" --> X
    D -- "Pass" --> E["Map all to trusted records"]
    E --> F["Atomic/idempotent persist"]
    F --> G["Durable nextCursor checkpoint"]
    G --> H["Fetch next page"]
```

Không checkpoint cursor trước khi records đã commit. Nếu crash sau commit trước checkpoint, đọc lại page phải idempotent (upsert theo stable ID/version) để không tạo duplicates. Validation chỉ đảm bảo record riêng; cần thêm snapshot/window consistency và high-water mark cho pagination đang thay đổi.

### 17.3. Nhận duplicate IDs trên các trang

Nếu provider trả ID A ở page 1 và page 2, đây có thể là pagination drift. Không tự xóa duplicate rồi báo “mọi thứ bình thường” khi hợp đồng cam kết snapshot unique. Theo dõi `duplicateIdCount` và quyết định dedupe/reconciliation hoặc fail tùy contract.

### 17.4. Byte/record budgets

Với mỗi page, đặt:

```text
maxResponseBytes     = 2 MiB
maxRecordsPerPage    = 500
maxRecordStringSize  = theo schema từng field
maxPagesPerJob       = theo provider quota/SLA
maxOverallJobBytes   = theo storage/backpressure capacity
```

Các số chỉ minh họa. Kích thước JSON có thể tăng vì metadata; không dùng một số “luôn đúng” cho mọi API. Khi vượt giới hạn, báo explicit contract/resource violation, không silently truncate và coi dữ liệu đã đủ.

## 18. Lỗi contract có được retry không?

Một `200 OK` với dữ liệu không hợp lệ không phải tự động tương đương `503 Service Unavailable`.

| Lỗi | Có retry HTTP tự động không? | Lý do |
| --- | --- | --- |
| DNS temporary failure | Có điều kiện | Có thể chưa gửi request, lỗi transit |
| Connect timeout | Có điều kiện | Có thể transient, cần deadline/budget |
| TLS hostname mismatch | Không | Sửa trust/config, không bypass |
| HTTP 429 | Có điều kiện sau Retry-After | Đòi hỏi quota admission mới |
| HTTP 503 | Có điều kiện | Backoff/jitter và giới hạn attempts |
| HTTP 200 nhưng JSON malformed | Thường không | Provider/transport trả payload sai; có thể cần đánh giá transient truncation |
| HTTP 200 nhưng `tenantId` sai | **Không** | Security/isolation failure |
| HTTP 200 nhưng số tiền âm | Thường không | Contract violation; retry có thể lặp dữ liệu sai |
| HTTP 200 với enum status mới | Không mù | Cần mapping/contract review |
| HTTP 200 với timestamp ngoài giới hạn | Không mù | Cần xác minh provider clock/semantics |
| HTTP 200 nhưng thiếu required field | Không mù | Breaking/invalid schema |
| HTTP 200 với body quá lớn | Không tự retry | Lặp request làm tăng chi phí/rủi ro |
| HTTP 404 theo expected contract | Không | Not found là domain outcome, không phải payload invalid |

### 18.1. Phân loại exceptions rõ

```java
sealed interface UpstreamFailure
        permits TransportFailure,
                HttpStatusFailure,
                ContractFailure,
                IsolationFailure {}

record TransportFailure(String className)
        implements UpstreamFailure {}

record HttpStatusFailure(int status)
        implements UpstreamFailure {}

record ContractFailure(String safeReasonCode)
        implements UpstreamFailure {}

record IsolationFailure(String safeReasonCode)
        implements UpstreamFailure {}
```

Đây là data model phân loại sự cố, không bắt buộc dùng sealed interface như exception. Trong Java implementation, có thể dùng typed exception hierarchy và ánh xạ thành audit/metrics phù hợp. Quan trọng: không retry `ContractFailure` bằng cùng policy retry `TransportFailure`.

### 18.2. Khi có thể retry một response dữ liệu hỏng?

Có thể có tình huống provider edge node tạo một response cắt dở, lần sau trả JSON hợp lệ. Nếu contract/platform cho phép retry **idempotent GET** cho một nhóm parse failures đã được điều tra:

- Giới hạn attempts rất nhỏ.
- Bảo đảm deadline/quota còn.
- Ghi metric `invalid_response_retry` riêng.
- Không retry isolation/tenant mismatch, sai currency, status mới hoặc lỗi chuẩn mực nghiệp vụ nghiêm trọng.
- Không dùng retry để che lỗi provider kéo dài; alert và open incident.
- Không coi parse failure là signal mặc định để tự làm request tới origin khác/redirect không được phép.

**Mặc định nên coi dữ liệu không hợp lệ là upstream contract failure**, trừ khi có chính sách hẹp được chứng minh an toàn.

### 18.3. Mapping lỗi cho caller

Ở API gateway/service của bạn, lỗi provider trả invalid JSON không nên trở thành `400 Bad Request` của user nếu request user hợp lệ. Tùy API contract, có thể map tới:

- 502 Bad Gateway: nhận phản hồi upstream không hợp lệ.
- 503 Service Unavailable: upstream không dùng được và chính sách cho phép.
- Domain-specific integration error nếu ứng dụng chạy job nền (không có HTTP response trực tiếp).

Không đưa raw provider response, validation rejected values, tenant khác, secret hoặc stack traces cho caller.

## 19. OpenAPI và JSON Schema: hợp đồng máy đọc được nhưng không thay nghiệp vụ

### 19.1. Schema giúp gì?

Nếu nhà cung cấp công bố OpenAPI 3.x hoặc JSON Schema, schema có thể mô tả:

- `type`, `required`, `nullable`/`null` theo version OpenAPI/JSON Schema.
- `minLength`/`maxLength`, `minimum`/`maximum`, `pattern`.
- `minItems`/`maxItems`, `uniqueItems`.
- Object properties, nested structures, `oneOf`/`anyOf` và discriminators.
- Enum values và serialization format (`date-time`, URI, UUID).
- Status codes/media types và ví dụ payload.

Một số schema validators có thể kiểm tra cấu trúc JSON **trước Java DTO mapping**. Tuy nhiên:

- `format` trong JSON Schema có thể là annotation hoặc assertion tùy dialect/configuration; không tự xem mọi `date-time` đã được parser xác minh đầy đủ.
- Các tools OpenAPI có thể generate DTO nhưng không tự chạy validation cho **outbound response**.
- Cross-field arithmetic, tenant authorization, status transitions và source-of-truth checks thường cần custom semantic rules.
- Schema của provider chỉ là **tài liệu/hợp đồng**, implementation thực có thể vẫn trả lỗi.

### 19.2. Ví dụ schema nhỏ cho external line

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["sku", "quantity", "unitPrice"],
  "properties": {
    "sku": {
      "type": "string",
      "minLength": 1,
      "maxLength": 100
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 1000000
    },
    "unitPrice": {
      "type": "number",
      "minimum": 0
    }
  },
  "additionalProperties": false
}
```

Schema này chỉ áp dụng **một line** và minh họa strict `additionalProperties=false`. Trong API có forward-compatible optional fields, cấm field bổ sung có thể tạo breaking change không cần thiết. Chọn schema policy theo version/contract, không copy một setting cho toàn bộ nhà cung cấp.

### 19.3. JSON Schema không biểu đạt đầy đủ tiền tệ

`unitPrice.minimum=0` không biết currency hiện tại là USD, JPY hay KWD, chưa xét quantity, tax, discount, product category và resource ownership. Vì vậy vẫn cần:

```text
JSON Schema validation
   -> External DTO Bean Validation
   -> Semantic MoneyRules + Currency policy
   -> Identity/tenant authorization context
   -> TrustedOrder
```

Không cần bắt buộc chạy cả JSON Schema và Bean Validation nếu chức năng trùng lặp và chi phí cao; có thể chọn mô hình tối ưu, **miễn tất cả invariants quan trọng đều được kiểm tra**.

### 19.4. Hợp đồng là nguồn thay đổi có kiểm soát

Khi provider cập nhật OpenAPI:

1. Diff schema endpoints, methods, statuses, media types, fields và constraints.
2. Đánh giá breaking changes về type/nullability/required/enum.
3. Đánh giá **semantic changes** dù schema không đổi.
4. Cập nhật external DTO/versioned adapter.
5. Chạy producer/consumer contract tests bằng fixtures và staging.
6. Xem xét dữ liệu lịch sử, cache, persisted payloads và replay jobs.
7. Canary rollout, quan sát violation rates và rollback/feature flag nếu cần.

`openapi-generator` hoặc code generation giúp tiết kiệm typing, **không đồng nghĩa code sinh ra đã thực thi tất cả checks trên HTTP response**.

## 20. Kiểm thử Bean Validation và cross-field không cần HTTP

Unit test ở tầng boundary nên dùng các dữ liệu mà contract công bố, và **thay đúng một yếu tố** mỗi test để biết constraint nào hoạt động.

### 20.1. Fixture JSON hợp lệ

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

// Trong test setup:
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());

ValidatorFactory factory =
        Validation.buildDefaultValidatorFactory();
Validator validator = factory.getValidator();
Clock fixed = Clock.fixed(
        Instant.parse("2026-12-11T03:10:00Z"),
        ZoneOffset.UTC);
OrderBoundary boundary = new OrderBoundary(validator, fixed);

String validJson = """
    {
      "orderId":"ord-104",
      "tenantId":"tenant-A",
      "currency":"USD",
      "subtotal":19.90,
      "discount":0.00,
      "tax":1.99,
      "total":21.89,
      "status":"PAID",
      "createdAt":"2026-12-11T02:59:00Z",
      "lines":[
        {"sku":"P-42","quantity":2,"unitPrice":9.95}
      ]
    }
    """;
```

Đây là các đoạn test setup; production tests nên dùng `@BeforeEach` hoặc helper để tạo fixtures, đóng `ValidatorFactory` khi kết thúc test lifecycle và dùng dependencies đúng Java/Jakarta/Spring/Jackson version.

### 20.2. JUnit kiểm tra chấp nhận/trừ chối

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import jakarta.validation.Validation;
import jakarta.validation.ValidatorFactory;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderBoundaryTest {
    private static final Clock FIXED = Clock.fixed(
            Instant.parse("2026-12-11T03:10:00Z"),
            ZoneOffset.UTC);

    private final ValidatorFactory factory =
            Validation.buildDefaultValidatorFactory();
    private final OrderBoundary boundary =
            new OrderBoundary(factory.getValidator(), FIXED);

    private ExternalOrderDto validOrder() {
        return new ExternalOrderDto(
                "ord-104", "tenant-A", "USD",
                new BigDecimal("19.90"),
                new BigDecimal("0.00"),
                new BigDecimal("1.99"),
                new BigDecimal("21.89"),
                "PAID",
                Instant.parse("2026-12-11T02:59:00Z"),
                List.of(new ExternalLineDto(
                        "P-42", 2, new BigDecimal("9.95"))));
    }

    private OrderRequestContext context() {
        return new OrderRequestContext(
                "tenant-A", "ord-104", "orders-partner");
    }

    @Test
    void validPayloadProducesTrustedOrder() {
        TrustedOrder trusted =
                boundary.accept(validOrder(), context());
        assertEquals("ord-104", trusted.id());
        assertEquals("tenant-A", trusted.tenantId());
        assertEquals(0, trusted.total()
                .compareTo(new BigDecimal("21.89")));
    }

    @Test
    void rejectsNegativeQuantityBeforeBusinessUse() {
        ExternalOrderDto original = validOrder();
        ExternalOrderDto bad = new ExternalOrderDto(
                original.orderId(), original.tenantId(),
                original.currency(), original.subtotal(),
                original.discount(), original.tax(), original.total(),
                original.status(), original.createdAt(),
                List.of(new ExternalLineDto(
                        "P-42", -1, new BigDecimal("9.95"))));
        assertThrows(InvalidUpstreamDataException.class,
                () -> boundary.accept(bad, context()));
    }

    @Test
    void rejectsBadTotalEvenIfAllFieldsHaveValidTypes() {
        ExternalOrderDto original = validOrder();
        ExternalOrderDto bad = new ExternalOrderDto(
                original.orderId(), original.tenantId(),
                original.currency(), original.subtotal(),
                original.discount(), original.tax(),
                new BigDecimal("99.99"),
                original.status(), original.createdAt(),
                original.lines());
        assertThrows(InvalidUpstreamDataException.class,
                () -> boundary.accept(bad, context()));
    }

    @Test
    void rejectsCrossTenantResponse() {
        ExternalOrderDto original = validOrder();
        ExternalOrderDto bad = new ExternalOrderDto(
                original.orderId(), "tenant-B",
                original.currency(), original.subtotal(),
                original.discount(), original.tax(), original.total(),
                original.status(), original.createdAt(),
                original.lines());
        assertThrows(InvalidUpstreamDataException.class,
                () -> boundary.accept(bad, context()));
    }

    @Test
    void rejectsUnsupportedStatus() {
        ExternalOrderDto original = validOrder();
        ExternalOrderDto bad = new ExternalOrderDto(
                original.orderId(), original.tenantId(),
                original.currency(), original.subtotal(),
                original.discount(), original.tax(), original.total(),
                "PENDING_REVIEW", original.createdAt(),
                original.lines());
        assertThrows(InvalidUpstreamDataException.class,
                () -> boundary.accept(bad, context()));
    }
}
```

Đoạn minh họa giữ `ValidatorFactory` ở field test; nếu triển khai thật, dùng `@AfterEach`/`@AfterAll` để `close()` factory hoặc dùng JUnit extension/test context quản lý lifecycle. Cần có Hibernate Validator/Jakarta Validation provider trong test runtime, không chỉ annotation API dependency.

### 20.3. Kiểm thử giới hạn BigDecimal và currency

Các cases quan trọng:

| Input | Expectation |
| --- | --- |
| USD `19.90` | Accept |
| USD `19.900` | Có thể canonicalize thành 19.90 vì zero extra fraction; policy phải nói rõ |
| USD `19.901` | Reject nếu không cho rounding |
| JPY `100` | Accept |
| JPY `100.5` | Reject |
| KWD `10.125` | Accept |
| `currency="ZZZ"` | Reject nếu code không được hỗ trợ theo currency registry |
| `quantity=0` | Reject |
| `quantity=-1` | Reject |
| `total=-0.01` | Reject |
| `total=1e100000` | Chặn bằng parser constraints/size/precision budget |

`BigDecimal.stripTrailingZeros()` có thể giúp chuẩn hóa biểu diễn số, nhưng **đừng mất thông tin về units/currency**; kiểm tra digit/scale/magnitude theo contract trước khi lưu.

### 20.4. Test dữ liệu thiếu và null

| Payload biến thể | Kỳ vọng |
| --- | --- |
| Thiếu `orderId` | Structural failure |
| `orderId: null` | Structural failure |
| `orderId: ""` | Structural failure |
| Thiếu `lines` | Structural failure |
| `lines: []` | Structural failure nếu ≥1 line |
| `lines: [null]` | Structural failure |
| `quantity: null` | Structural failure |
| `quantity: 1.5` | Mapping failure nếu tắt float-to-int coercion |
| `createdAt: "bad-date"` | Parse failure |
| `status: "UNKNOWN_NEW_VALUE"` | Contract/enum failure |
| `tenantId` khác expected tenant | Isolation failure |

### 20.5. Property-based/mutation testing

Từ fixture hợp lệ, sinh biến thể:

- Một field bị xóa.
- Một field nhận null.
- Một số thành âm/0/max+1.
- Một list thêm duplicate SKU hoặc quá số phần tử cho phép.
- Một String dài bất thường, Unicode edge case hoặc control chars.
- Một field JSON đổi type.
- Tổng tiền bị lệch ±0.01.
- Currency đổi từ USD sang JPY/KWD.
- Timestamp ngoài allowed window.
- Tenant/order identity đổi.

Tất cả biến thể không hợp lệ phải **không thể tạo `TrustedOrder`**. Nếu gateway có sink side effect, test phải xác minh sink chưa được gọi.

## 21. Mock HTTP server: 200 nhưng payload sai không được vào nghiệp vụ

Để kiểm tra **từ HTTP bytes tới domain boundary**, dùng một server cục bộ. Mẫu dưới dùng JDK `HttpServer`, không gọi Internet:

### 21.1. JUnit + JDK HttpServer test

```java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import com.sun.net.httpserver.HttpServer;
import jakarta.validation.Validation;
import jakarta.validation.ValidatorFactory;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class JdkOrderValidationHttpTest {

    @Test
    void http200CannotBypassTenantValidation() throws Exception {
        String badTenantJson = """
            {
              "orderId":"ord-104",
              "tenantId":"tenant-B",
              "currency":"USD",
              "subtotal":19.90,"discount":0.00,
              "tax":1.99,"total":21.89,
              "status":"PAID",
              "createdAt":"2026-12-11T02:59:00Z",
              "lines":[
                {"sku":"P-42","quantity":2,"unitPrice":9.95}
              ]
            }
            """;

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        AtomicInteger requests = new AtomicInteger();

        server.createContext("/v1/orders/ord-104", exchange -> {
            try {
                requests.incrementAndGet();
                byte[] bytes = badTenantJson
                        .getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders().set(
                        "Content-Type", "application/json");
                exchange.sendResponseHeaders(200, bytes.length);
                exchange.getResponseBody().write(bytes);
            } finally {
                exchange.close();
            }
        });
        server.start();

        try (ValidatorFactory factory =
                     Validation.buildDefaultValidatorFactory()) {
            ObjectMapper mapper = new ObjectMapper()
                    .registerModule(new JavaTimeModule());
            Clock fixed = Clock.fixed(
                    Instant.parse("2026-12-11T03:10:00Z"),
                    ZoneOffset.UTC);
            OrderBoundary boundary = new OrderBoundary(
                    factory.getValidator(), fixed);

            URI base = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort());
            JdkPartnerOrderGateway gateway =
                    new JdkPartnerOrderGateway(
                            HttpClient.newHttpClient(),
                            mapper, boundary, base);

            OrderRequestContext ctx = new OrderRequestContext(
                    "tenant-A", "ord-104", "orders-partner");
            assertThrows(InvalidUpstreamDataException.class,
                    () -> gateway.read(ctx));
            assertEquals(1, requests.get());
        } finally {
            server.stop(0);
        }
    }
}
```

Test cố ý dùng **loopback HTTP** và test-only URL thay HTTPS để có mock server đơn giản. Không dùng cấu hình `http://127.0.0.1` làm production destination hoặc nới egress allowlist. In production, `JdkPartnerOrderGateway` phải dùng HTTPS + TLS verification, approved proxy/network routes, scoped token và fail-closed redirects.

**Điều test chứng minh:** HTTP 200 và JSON parse thành công không vượt được tenant check. **Điều chưa chứng minh:** TLS/mTLS, token auth, size limit với compressed body, toàn bộ production circuit breaker, hoặc correctness của bản thân nhà cung cấp.

### 21.2. Test malformed JSON hoặc wrong media type

Các fixture khác:

```http
HTTP/1.1 200 OK
Content-Type: text/html

<html>proxy error page</html>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"orderId":
```

Expect:

- Wrong media type → `InvalidUpstreamDataException` hoặc typed contract exception.
- Malformed JSON → parse failure được mapping an toàn.
- Không tạo domain value.
- Không persist, publish event hoặc gọi downstream nghiệp vụ.
- Không log raw HTML/body chứa credential hoặc PII.

### 21.3. Test body vượt giới hạn kể cả thiếu Content-Length

HTTP mock server nên gửi stream/chunked lớn hơn 2 MiB mà **không công bố length**. `BoundedResponseBody` phải dừng sau khi phát hiện vượt limit và đóng stream. Nếu dùng compressed response, test kích thước **giải nén** theo codec/gateway và đo memory behavior tương ứng.

### 21.4. Test duplicate key

```json
{"orderId":"ord-104","tenantId":"tenant-A","tenantId":"tenant-B"}
```

Với `JsonParser.Feature.STRICT_DUPLICATE_DETECTION`, expect parser reject. Không viết test chấp nhận “tenant A thắng” vì kết quả có thể phụ thuộc implementation và phân lớp bảo mật khác.

### 21.5. Tách integration assertions khỏi HTTP status assertions

Một test “client nhận 200” chỉ xác minh response status. Một test “client decode DTO được” vẫn chưa đủ. Trong các test quan trọng, assert:

```text
HTTP status = 200
JSON decoder = success
Bean validation = pass/fail expected
Semantic validation = pass/fail expected
Tenant identity check = pass/fail expected
Domain object emitted = yes only if all pass
Business side effect count = 0 if any validation fails
```

## 22. WebClient và StepVerifier: lỗi thành error signal

Khi provider gửi JSON body hợp lệ về syntax nhưng `tenantId` sai, validation trong `map` phải phát error signal:

### 22.1. Unit test pipeline không cần server

```java
import static org.junit.jupiter.api.Assertions.*;

import jakarta.validation.Validation;
import jakarta.validation.ValidatorFactory;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveBoundaryTest {
    @Test
    void invalidTenantCannotTriggerBusinessEffect() {
        try (ValidatorFactory factory =
                     Validation.buildDefaultValidatorFactory()) {
            OrderBoundary boundary = new OrderBoundary(
                    factory.getValidator(),
                    Clock.fixed(
                            Instant.parse("2026-12-11T03:10:00Z"),
                            ZoneOffset.UTC));

            ExternalOrderDto external = new ExternalOrderDto(
                    "ord-104", "tenant-B", "USD",
                    new BigDecimal("19.90"),
                    new BigDecimal("0"),
                    new BigDecimal("1.99"),
                    new BigDecimal("21.89"),
                    "PAID",
                    Instant.parse("2026-12-11T02:59:00Z"),
                    List.of(new ExternalLineDto(
                            "P-42", 2, new BigDecimal("9.95"))));

            OrderRequestContext context =
                    new OrderRequestContext(
                            "tenant-A", "ord-104", "orders-partner");
            AtomicInteger sideEffects = new AtomicInteger();

            Mono<Void> pipeline = Mono.just(external)
                    .map(dto -> boundary.accept(dto, context))
                    .flatMap(trusted -> {
                        sideEffects.incrementAndGet();
                        return Mono.<Void>empty();
                    });

            StepVerifier.create(pipeline)
                    .expectError(InvalidUpstreamDataException.class)
                    .verify();
            assertEquals(0, sideEffects.get());
        }
    }
}
```

Đây là **unit test signal chain**, không chứng minh WebClient connector hoạt động đúng với HTTP. Thêm integration test với MockWebServer/WireMock và WebClient thực để kiểm tra status/media/codec/headers/timeouts và đảm bảo chỉ một HTTP exchange xảy ra.

### 22.2. Test 200 empty response

```text
Origin: HTTP 200, Content-Type: application/json, no bytes
Expected:  InvalidUpstreamDataException
Not:       Mono.empty() rồi caller tưởng đơn hàng không tồn tại
```

Với API trả `204 No Content` là success hợp lệ, dùng contract cho operation đó và typed result riêng; không ép mọi endpoint thành Order DTO.

### 22.3. Test JSON như một array trong khi contract yêu cầu object

```json
[
  {"orderId":"ord-104"}
]
```

JSON hợp lệ nhưng root type sai. Expect deserialization/shape error, không lấy item đầu tiên để “cứ chạy được” nếu contract yêu cầu một object.

### 22.4. Không trộn client cancellation với data failure

Khi caller cancel `Mono` trước khi response hoàn tất, đó là cancellation/timeout, không phải schema violation. Theo dõi:

```text
UPSTREAM_TRANSPORT_FAILURE
UPSTREAM_HTTP_STATUS_FAILURE
UPSTREAM_DECODING_FAILURE
UPSTREAM_CONTRACT_FAILURE
UPSTREAM_ISOLATION_FAILURE
CALLER_CANCELLED
```

Metrics và retry/circuit breaker cần phân biệt, tránh làm provider bị đánh giá hỏng vì caller tự cancel hoặc vì dữ liệu không phù hợp domain.

## 23. Contract tests và consumer-driven compatibility

### 23.1. Provider contract tests

Kiểm thử rằng provider trả response phù hợp schema và examples:

- Status codes đúng documented behavior.
- Header Content-Type và version đúng.
- Required fields không thiếu, constraints không bị vi phạm.
- Cross-field values nhất quán.
- Error envelope và `application/problem+json` đúng hình.
- Unknown optional fields/new enum được xử lý theo compatibility policy.
- Pagination next cursor, duplicate IDs, total count nhất quán.

**Khi có thể**, phối hợp với provider chạy một bộ contract tests trên staging/sandbox có dữ liệu test; không dùng credential production thật trong test artifacts.

### 23.2. Consumer-driven contract tests

Ứng dụng có thể định nghĩa expectations mà nó **thực sự dùng**:

```text
Consumer OrderService expects:
 - GET /v1/orders/{id}
 - 200 application/json contains orderId, tenantId, currency,
   subtotal/discount/tax/total, status, createdAt, lines.
 - Numeric amounts are exact decimal values.
 - paid status may only occur for internally consistent totals.
 - 404 has defined not-found semantics.
 - 429 supplies quota/retry behavior according to provider contract.
```

Pact hoặc contract test tooling là một lựa chọn, nhưng không tự giải quyết **semantic invariants** nếu test chỉ match JSON shapes. Các sample data phải kiểm tra quality rules.

### 23.3. Breaking changes và blast radius

Nếu provider đổi `"quantity": 2` sang `"quantity": "2"` và Jackson mặc định permissive vẫn parse được, production có thể không nhận ra breaking contract. Muốn phát hiện thì:

- Strict coercion phù hợp, hoặc schema validation phân biệt number/string.
- Canary metrics về decode/contract violations.
- Contract tests dùng sample payload từ provider.
- Mỗi adapter chỉ chấp nhận versions được công bố.

Không cho serializer defaults quyết định compatibility policy một cách ngẫu nhiên.

### 23.4. Test semantically wrong but schema-valid

Hai cases có cùng OpenAPI shape:

```json
{"subtotal":19.90,"discount":0,"tax":1.99,"total":21.89}
```

```json
{"subtotal":19.90,"discount":0,"tax":1.99,"total":1000.00}
```

Schema có thể chấp nhận cả hai nếu chỉ yêu cầu nonnegative decimal; `OrderSemantics` phải chặn case hai. Đây là lý do **schema tests và domain invariants tests là hai loại khác nhau**.

## 24. Quan sát và xử lý dữ liệu vi phạm hợp đồng trong production

### 24.1. Không để exception bị nuốt mất

Một upstream trả invalid data chỉ được biết nếu application ghi nhận đúng:

```text
GET /v1/orders/ord-104
  -> HTTP 200
  -> JSON decode PASS
  -> Bean Validation PASS
  -> Cross-field validation FAIL (TOTAL_MISMATCH)
  -> No business side effect
  -> Contract violation metric + alert
```

Nếu service catch tất cả exceptions rồi trả empty object, dashboard HTTP chỉ thấy 200 và QA không biết hợp đồng đã hỏng.

### 24.2. Định nghĩa nhóm lý do lỗi có cardinality thấp

| Reason code | Ý nghĩa | Hành động |
| --- | --- | --- |
| `WRONG_MEDIA_TYPE` | Response không phải representation theo hợp đồng | Kiểm tra redirect/auth/proxy/provider |
| `BODY_TOO_LARGE` | Response vượt byte/codec limit | Kiểm tra provider/page size/resource controls |
| `MALFORMED_JSON` | JSON không parse được | Kiểm tra truncation/parser/provider |
| `DUPLICATE_JSON_PROPERTY` | Property trùng trong document | Reject, báo provider |
| `MISSING_REQUIRED_FIELD` | Thiếu trường bắt buộc | Contract change/bug |
| `FIELD_RANGE_VIOLATION` | Quantity/amount/size ngoài bounds | Reject/quarantine |
| `UNKNOWN_ENUM` | Status chưa được hỗ trợ | Adapter version review |
| `TOTAL_MISMATCH` | Các trường tiền không nhất quán | Không ghi sổ/phát lệnh thanh toán |
| `INVALID_CURRENCY` | Currency code/scale không hợp lệ | Contract review |
| `TIMESTAMP_INCONSISTENT` | Thời gian không thỏa invariant | Clock/schema/sequence review |
| `IDENTITY_MISMATCH` | Order ID khác request | Security/data quality alert |
| `TENANT_ISOLATION_FAILURE` | Dữ liệu thuộc tenant khác | High-severity incident |
| `PAGE_ENVELOPE_INVALID` | Cursor/hasMore/list không nhất quán | Pause sync, không skip pages |

Các reason codes là **mẫu thiết kế**, không phải mã lỗi chuẩn của Spring/Jackson. Thực tế nên map exceptions thành codes ổn định và chỉ lưu thông tin cần thiết cho điều tra.

### 24.3. Metrics cần theo endpoint, không theo raw IDs

Ví dụ:

```text
upstream_contract_validation_total{
  provider="orders-partner",
  endpoint="GET /v1/orders/{id}",
  rule="TOTAL_MISMATCH",
  outcome="rejected"
}

upstream_decoding_failure_total{
  provider="orders-partner",
  endpoint="GET /v1/orders/{id}",
  reason="MALFORMED_JSON"
}

upstream_isolation_failure_total{
  provider="orders-partner",
  endpoint="GET /v1/orders/{id}"
}
```

Đừng dùng `orderId`, `tenantId`, raw `sku`, access token, JSON body hoặc exception text chứa user data làm metric labels. Chúng vừa gây high cardinality vừa tạo nguy cơ lộ PII.

### 24.4. Quarantine dữ liệu hỏng

Nếu nghiệp vụ ingestion chấp nhận partial processing, có thể lưu một record quarantine:

```json
{
  "providerAlias": "orders-partner",
  "operation": "order.read",
  "schemaVersion": "v1",
  "validationRule": "TOTAL_MISMATCH",
  "receivedAt": "2026-12-11T03:10:00Z",
  "correlationRef": "safe-correlation-token",
  "payloadDigest": "sha256:example-redacted-digest",
  "status": "AWAITING_RECONCILIATION"
}
```

Payload raw **không mặc nhiên phải được lưu**. Nếu cần giữ để điều tra:

- Mã hóa, áp role-based access và retention TTL.
- Redact/minimize PII và secrets theo yêu cầu pháp lý/chính sách.
- Không cho ứng dụng nghiệp vụ khác đọc quarantine rồi xử lý như dữ liệu hợp lệ.
- Có quy trình replay sau khi schema/validator được cập nhật, với version và audit.
- Đảm bảo không chạy side effects hai lần khi dữ liệu được chấp nhận sau review.

### 24.5. Quarantine và dead-letter queues không thay validation

Một message ở dead-letter queue vẫn có thể độc hại, sai tenant hoặc quá lớn. Replay phải đi qua **cùng hoặc phiên bản được cập nhật của validation boundary**, không phát thẳng vào business handler rồi coi là dữ liệu đã tin cậy.

### 24.6. Canary khi provider đổi version

Với adapter v2:

1. Parse/validate sample traffic từ staging được phép.
2. Shadow-validate v1/v2 trên dữ liệu đã kiểm soát privacy (không double side effects).
3. So sánh violation rates theo fields/versions.
4. Bật v2 cho tỷ lệ requests nhỏ hoặc một tenant test.
5. Theo dõi mismatches, HTTP errors, latency, memory, retry counts.
6. Rollback adapter khi regression; nếu dữ liệu đã sai được persist, cần data remediation, không chỉ revert code.

### 24.7. Khi số liệu upstream thay đổi bất thường nhưng vẫn hợp lệ

Schema valid và totals consistent chưa đủ phát hiện:

```text
Typical order total: 20–200 USD
Sudden valid-looking total: 2,000,000 USD
```

Đây có thể là gian lận, đơn hàng đặc biệt hoặc provider bug. Một **anomaly detector**/business threshold có thể flag để review, nhưng không nên tự thay thế rule hard-coded nếu business cho phép ngoại lệ. Phân biệt hard invalid invariant với statistical suspicion.

## 25. Checklist xử lý đúng dữ liệu sau decode

### Giao thức và transport

- [ ] Kiểm tra status code theo endpoint contract trước khi deserialize success DTO.
- [ ] Xác nhận Content-Type/media type và version thuộc tập được duyệt.
- [ ] Giới hạn bytes thực nhận, không chỉ tin Content-Length.
- [ ] Có parser limits cho nesting depth, string length, number length, array size hoặc resource budgets phù hợp.
- [ ] Kiểm tra compressed response và decompression/resource limits.
- [ ] Không follow redirect cross-origin kèm credential hoặc untrusted URL.
- [ ] Dùng HTTPS/TLS verification và service-specific token audience/scope.
- [ ] Đóng response stream/body, giải phóng connection và DataBuffer trên success/error/cancel.
- [ ] Có connect/response/body/overall deadline và error mapping riêng.

### Cấu trúc dữ liệu

- [ ] JSON parse với trusted, patched library/config; không bật unsafe polymorphic default typing.
- [ ] Missing required, null, blank, wrong type đều có tests.
- [ ] Không che missing boolean/int bằng primitive defaults nếu field là required.
- [ ] Coercion numeric/strings phù hợp contract, không silently truncate decimals.
- [ ] Duplicate JSON keys có quy tắc rõ, ưu tiên reject cho fields nhạy cảm.
- [ ] Extra unknown fields được xử lý theo compatibility policy, không ignore vô điều kiện.
- [ ] List/map cardinality và nested object constraints được kiểm tra.
- [ ] Error payload không bị decode thành success DTO và dùng trong nghiệp vụ.
- [ ] Kiểm tra contract version, media type hoặc field discriminator được hỗ trợ.

### Bean Validation và domain semantics

- [ ] Jakarta `Validator.validate` được gọi trên external response DTO tại trust boundary.
- [ ] Nested DTO/list elements được validate cascade bằng `@Valid` phù hợp.
- [ ] Field ranges, lengths, precision/scale và regex được định nghĩa theo provider contract.
- [ ] Currency code hợp lệ, minor units và rounding được kiểm tra rõ.
- [ ] Cross-field totals/subtotals/discounts/taxes đúng contract, dùng BigDecimal.
- [ ] Timestamps có offset/zone đúng semantics, không tự suy UTC cho local time.
- [ ] Enum unknown status được xử lý fail-safe, không map sang trạng thái có quyền rộng.
- [ ] Order ID, tenant ID, expected resource được đối chiếu với authenticated request context.
- [ ] Duplicate records/SKUs và pagination invariants được xử lý theo hợp đồng.
- [ ] Validated DTO được chuyển thành domain value có invariants, không truyền raw external DTO xuống business layer.

### Lỗi và retry

- [ ] Invalid 200 body được phân loại riêng với HTTP 429/503, transport failure và caller cancellation.
- [ ] Không retry tenant mismatch, sai currency, total mismatch hoặc unknown status một cách mù.
- [ ] Nếu retry parse failure của GET do transient corruption, có chính sách hẹp, attempts/deadline/quota limits.
- [ ] Không đổi invalid data thành `null`/0/empty list rồi báo thành công.
- [ ] Không mở fallback cache chia sẻ sai principal/tenant khi validation thất bại.
- [ ] Có safe error response cho caller (không lộ raw provider payload/PII).
- [ ] Nếu partial ingestion, job status phản ánh PARTIAL/QUARANTINED chứ không COMPLETED.

### Kiểm thử và vận hành

- [ ] Unit tests cho valid, null/missing, negative, oversize, duplicate và enum mới.
- [ ] Tests cross-field arithmetic, currency minor units và timestamp edge cases.
- [ ] Tests cross-tenant order response không kích hoạt side effect.
- [ ] HTTP integration tests: 200 valid, 200 malformed, wrong content type, 204/4xx/429/5xx.
- [ ] JDK HttpClient/RestClient/WebClient đều có validation boundary tương ứng.
- [ ] Reactive tests bảo đảm invalid DTO thành error signal, không phát TrustedOrder.
- [ ] Contract/consumer-driven tests phát hiện breaking schema và semantic changes.
- [ ] Metrics low-cardinality cho decode/constraint/semantic/isolation failure.
- [ ] Quarantine/replay có encryption, retention, authorization và audit.
- [ ] Versioned adapters có canary/rollback/data remediation plan.

## 26. Phản mẫu thường gặp và cách sửa

### 26.1. Gọi `body(MyDto.class)` rồi coi là dữ liệu hợp lệ

**Sai:** Deserialize thành công nghĩa tất cả fields đúng business contract.  
**Sửa:** Explicit `Validator.validate`, cross-field checks và map sang trusted domain value.

### 26.2. DTO dùng primitive cho required nullable fields

**Sai:** `boolean paid` vắng mặt trở thành false và được coi là thông tin từ provider.  
**Sửa:** Dùng `Boolean` + `@NotNull`/strict creator properties; kiểm tra missing vs null nếu contract cần.

### 26.3. Tin JSON hợp lệ là dữ liệu đúng

**Sai:** Body `{"total": -1000}` vẫn parse được; coi HTTP 200 là nghiệp vụ thành công.  
**Sửa:** Validate ranges, money, currency và totals trước xử lý.

### 26.4. Dùng `double` để kiểm tra số tiền

**Sai:** Tính tiền với binary floating point và so sánh `==`.  
**Sửa:** Dùng `BigDecimal`, currency scale, rounding policy và `compareTo`.

### 26.5. Silent rounding để “sửa” provider data

**Sai:** Tự ép `USD 19.999` thành `20.00` dù contract không cho phép.  
**Sửa:** Reject data có excess non-zero fractions hoặc áp thuật toán rounding đã thỏa thuận rõ.

### 26.6. Bỏ field sai bằng default

**Sai:** `lines=null` được thay bằng empty list rồi order total tính 0.  
**Sửa:** Phân biệt missing/empty theo contract; fail hoặc quarantine nếu field bắt buộc.

### 26.7. Unknown enum thành success state

**Sai:** Mọi status lạ mặc định thành PAID/APPROVED.  
**Sửa:** Fail-safe hoặc typed UNKNOWN không cho side effects nguy hiểm.

### 26.8. Validation theo tenantId trong response, không theo request context

**Sai:** Tin tenant-B do provider tự trả trong response thuộc request của tenant-A.  
**Sửa:** Đối chiếu với identity đã xác thực và báo isolation failure.

### 26.9. Không giới hạn body khi dùng `ofString()`

**Sai:** Trả `200` là cho phép tải JSON hàng trăm MB vào heap.  
**Sửa:** Byte cap, codec maxInMemorySize, parser constraints và bounded streaming.

### 26.10. Catch tất cả exceptions rồi trả danh sách rỗng

**Sai:** Một trang invalid trở thành terminal pagination condition.  
**Sửa:** Propagate typed error; checkpoint dữ liệu hợp lệ và đánh dấu PARTIAL/FAILED.

### 26.11. Ignore mọi unknown fields vì “forward compatibility”

**Sai:** Provider thêm trường `taxIncluded` làm đổi cách tính total nhưng client bỏ qua, tiếp tục xử lý tiền sai.  
**Sửa:** Compatibility policy theo field/version, contract diff và semantic tests.

### 26.12. Fail mọi unknown optional field không cần thiết

**Sai:** Provider thêm metadata hoàn toàn optional, consumer cũ dừng vì global strict unknown-property policy.  
**Sửa:** Chỉ strict những chỗ schema yêu cầu; có versioned adapters và cảnh báo drift.

### 26.13. `@Valid` tự kích hoạt trên outbound DTO

**Sai:** Có annotations trong record nên `RestClient.body(...)` và `WebClient.bodyToMono(...)` tự validate.  
**Sửa:** Gọi `Validator.validate` tại boundary hoặc test rằng method-validation integration cụ thể thực sự chạy.

### 26.14. Truyền raw External DTO khắp ứng dụng

**Sai:** Business handlers có thể gọi trực tiếp `dto.total()` hoặc `dto.status()` mà không qua validator.  
**Sửa:** Adapter chỉ expose `TrustedOrder`/validated value; giữ external types trong integration package.

### 26.15. Validate sau khi đã persist hoặc publish

**Sai:** Ghi database/gửi event rồi mới chạy validation.  
**Sửa:** Decode → validate → trusted mapping → side effects; dùng transactional outbox/idempotent sink theo nhu cầu.

### 26.16. Dùng một cache key không phân tenant

**Sai:** Tenant-A response đã validate nhưng được cache cho tenant-B vì key chỉ `orderId`.  
**Sửa:** Không shared cache dữ liệu nhạy cảm; partition theo identity/tenant/scope và đúng HTTP caching semantics.

### 26.17. Retry vô hạn response 200 invalid

**Sai:** Validation fail → retry HTTP ngay, không có attempts/deadline.  
**Sửa:** Contract failure mặc định không retry; phân tích nguyên nhân, nếu retry transient GET thì policy hữu hạn.

### 26.18. Log raw rejected value

**Sai:** Log `ConstraintViolation.getInvalidValue()` với email, tenant ID, token hoặc body.  
**Sửa:** Safe property path/rule code, correlation ID đã redaction và incident storage có kiểm soát.

### 26.19. Dùng ETag/cursor làm bằng chứng ủy quyền

**Sai:** Body có ETag hợp lệ nên user được phép đọc; nextCursor là URL có thể follow tự do.  
**Sửa:** Authorization độc lập, URI allowlist và validated context; validators chỉ xác thực representation, không xác thực người dùng.

### 26.20. Trộn status mismatch với lỗi transport

**Sai:** Currency/tenant data sai bị tính chung với connect timeout, làm retry/circuit breaker bùng nổ.  
**Sửa:** Phân loại `TRANSPORT`, `HTTP_STATUS`, `DECODING`, `CONTRACT`, `ISOLATION`, `CANCELLED` riêng.

## 27. Bài tập tình huống và đáp án định hướng

### A — HTTP 200, JSON parse thành công nhưng amount âm

Provider trả `{"total": -100}`. Mapper decode được `BigDecimal` nhưng hệ thống không cho đơn hàng tổng âm.

**Định hướng:** `@DecimalMin("0")` và semantic validator phải reject trước persist/payment. Không coi HTTP 200 hoặc parse success là bảo đảm domain correctness. Không tự sửa thành 0.

### B — Response thuộc tenant khác

Request từ authenticated tenant-A, provider trả orderId đúng nhưng `tenantId=tenant-B`.

**Định hướng:** Cross-tenant isolation failure, reject, không cache, không log body; alert/security investigation. So với context đã xác thực, không lấy tenant từ JSON trả về làm quyền.

### C — Jackson bỏ qua trường quantity bị thiếu

DTO dùng `int quantity`. Provider bỏ trường này, decoder tạo `quantity=0` và một lớp ứng dụng coi 0 là “hết hàng”.

**Định hướng:** Dùng `Integer` + `@NotNull`/`@Min(1)` hoặc strict creator-property config; kiểm thử missing/null để không che vi phạm contract.

### D — Currency đổi từ USD sang JPY

Provider gửi `currency=JPY` nhưng `total=20.50`; regex 3 chữ cái pass.

**Định hướng:** Kiểm tra ISO currency code, số minor units theo currency và policy rounding. JPY thông thường không có phần thập phân; reject nếu hợp đồng không cho fractional JPY.

### E — Tổng tiền sai dù các số đều hợp lệ

`subtotal=19.90, discount=0, tax=1.99, total=50`. Mọi field đều không âm.

**Định hướng:** Bean Validation field constraints không đủ; áp cross-field `subtotal - discount + tax == total` khi contract công bố, sử dụng BigDecimal.

### F — Enum trạng thái mới xuất hiện

API v2 bổ sung `ON_HOLD` nhưng consumer v1 chỉ biết NEW/PAID/CANCELLED.

**Định hướng:** Không map ON_HOLD thành PAID. Fail-safe, cảnh báo breaking semantic change, triển khai versioned adapter và rule chuyển trạng thái; có thể dùng UNKNOWN chỉ cho flow không có side effects nguy hiểm.

### G — 200 trả HTML thay JSON

Một SSO proxy trả trang login HTML với HTTP 200; body decoder báo parse lỗi.

**Định hướng:** Kiểm tra status, Content-Type, redirect history, auth/proxy route trước parse; phân loại wrong media type/unauthorized routing. Không tắt TLS hoặc redirect guard để “đọc được dữ liệu”.

### H — Provider thêm optional field metadata

API thêm `"displayColor":"blue"` vào response catalog nhưng consumer chỉ dùng SKU/name.

**Định hướng:** Nếu hợp đồng cho phép unknown optional fields, ignore có kiểm soát và quan sát schema drift. Không bắt mọi changes thành outage; vẫn strict trên required/security-critical fields.

### I — Provider đổi semantics mà schema không đổi

`total` vẫn là number nhưng từ giá “sau thuế” trở thành “trước thuế”.

**Định hướng:** OpenAPI diff có thể không phát hiện. Cần consumer-driven semantic contract tests, versioned adapter/explicit policy và business reconciliation; không chỉ kiểm JSON types.

### J — Hai `tenantId` trong cùng JSON

Payload có `tenantId=tenant-A` rồi `tenantId=tenant-B`; một parser lấy first, một parser lấy last.

**Định hướng:** Bật duplicate-property detection cho JSON dữ liệu nhạy cảm, reject ambiguous input. Không phụ thuộc implementation “last wins”.

### K — Response 200 với body rỗng trong WebClient

`bodyToMono(ExternalOrderDto.class)` trả `Mono.empty()`. Business caller dùng `switchIfEmpty` để trả “order không tồn tại”.

**Định hướng:** Nếu contract `200` yêu cầu order body, đây là contract failure. `switchIfEmpty(Mono.error(...))` tại boundary; `404` mới là not-found nếu API quy định.

### L — 304 nhưng không có dữ liệu cache phù hợp

HTTP client gửi validator `If-None-Match`, origin trả `304`, trong khi local cache body đã bị evict.

**Định hướng:** 304 không chứa representation mới; không tạo DTO rỗng. Dùng HTTP cache đúng semantics, unconditional GET khi cần và đảm bảo authorization/tenant partition.

### M — Trường `createdAt` không có múi giờ

Provider trả `"2026-12-11T03:05:00"`, không có `Z` hoặc offset. Client mặc định coi UTC, nhưng provider tính theo local business timezone.

**Định hướng:** Không tự suy timezone; làm rõ contract và chọn `Instant`/`OffsetDateTime`/`LocalDateTime` phù hợp. Test ranh giới timezone/DST và không chuyển đổi mất nghĩa nghiệp vụ.

### N — Trang thứ 18 bị JSON lỗi

Job đã commit 17 pages. Page 18 trả JSON thiếu `nextCursor` dù `hasMore=true`.

**Định hướng:** Phát typed page contract failure, job PARTIAL, giữ checkpoint trước page lỗi; không đánh dấu COMPLETED hay coi trang 18 là empty. Resume/reconcile theo provider policy.

### O — WebClient validation chạy trên event loop, CPU tăng

Một response có 500.000 records; `map(boundary::accept)` tính tổng/regex nặng trên Reactor Netty event-loop.

**Định hướng:** Đặt giới hạn records/body bytes, chuyển sang streaming/batch processing; nếu validation blocking hoặc CPU-heavy cần scheduler/worker có giới hạn và backpressure. Không chỉ offload vô hạn hoặc gọi `block()` trên event-loop.

### P — SDK quét lỗi nhưng bỏ raw rejected values vào log

Hibernate Validator violation có field `customer.email`, logger ghi `getInvalidValue()` và toàn raw body.

**Định hướng:** Log safe rule code, sanitized property path và provider alias; redaction, audit/retention cho encrypted incident evidence. Không dùng raw field value làm metric tag.

### Q — Dữ liệu có chuỗi trông giống SQL injection

Response bên ngoài chứa `"customerName": "O'Reilly"`. Developer muốn xóa mọi dấu nháy đơn để chống injection.

**Định hướng:** Validation theo domain contract (độ dài, type, business rules), còn SQL sử dụng bind parameters và HTML dùng context-appropriate output encoding. Xóa ký tự tùy tiện có thể phá dữ liệu hợp lệ; không thay parameterized queries bằng “sanitize toàn chuỗi”.

### R — Amount 0.1 + 0.2 không chính xác

Service dùng `double` tính giảm giá/tổng tiền, test equality cho 0.3 thất bại.

**Định hướng:** Dùng BigDecimal từ decimal text/JSON number, currency scale và compareTo, rounding quy định theo hợp đồng. Không new BigDecimal trực tiếp từ kết quả tính binary float nếu cần số thập phân chính xác.

### S — API trả URL next page trỏ metadata service

Một response có `next` chứa absolute URL tới mạng riêng. Client dùng WebClient gọi nguyên URI và forward token.

**Định hướng:** SSRF và credential forwarding. Chỉ dùng opaque cursor với fixed base URI hoặc validate each destination/hop, TLS, proxy và network egress. Đừng tin URL trong JSON chỉ vì body đã qua field validation.

### T — Sai dữ liệu phát sinh sự cố đã được persist

Một release bỏ qua tenant check trong 10 phút; nhiều orders đã được lưu rồi được dùng cho invoice.

**Định hướng:** Rollback code không đủ. Ngăn downstream side effects, tìm affected records bằng audit/correlation, quarantine/reconcile và data remediation, đánh giá security incident, cập nhật tests và kiểm soát rollout.

## 28. Lưu đồ xử lý một response bất kỳ

```mermaid
flowchart TD
    A["Nhận HTTP response"] --> B{"Transport/status hợp đồng?"}
    B -- "Không" --> X["Map HTTP/transport failure"]
    B -- "Có" --> C{"Media type & body size hợp lệ?"}
    C -- "Không" --> Y["Reject: resource/media violation"]
    C -- "Có" --> D{"Parse/deserialize thành công?"}
    D -- "Không" --> Z["Reject: decoding failure"]
    D -- "Có" --> E{"Required fields, types, ranges?"}
    E -- "Không" --> F["Reject: structural violation"]
    E -- "Có" --> G{"Cross-field semantic invariants?"}
    G -- "Không" --> H["Reject: contract inconsistency"]
    G -- "Có" --> I{"Expected tenant, order ID, identity?"}
    I -- "Không" --> J["Reject + isolation incident"]
    I -- "Có" --> K["Map to TrustedDomainValue"]
    K --> L{"Business authorization/state valid?"}
    L -- "Không" --> M["Domain rejection"]
    L -- "Có" --> N["Safe persist/publish/compute"]
```

**Quan trọng:** Mỗi mũi tên qua `Reject` phải **không** phát side effects, trả typed errors và ghi observation an toàn. Nếu ứng dụng cho phép partial records, cần đường riêng với quarantine/partial status, không đi tắt từ invalid record sang `TrustedDomainValue`.

## 29. Bài thực hành tổng hợp: xây “Order Response Boundary”

### Yêu cầu

Một service Java/Spring đang:

```text
GET /v1/orders/{orderId}
   -> .body(ExternalOrderDto.class)
   -> database.save(dto)
   -> eventBus.publish("ORDER_READY", dto)
```

Hãy cải tiến theo các bước:

1. **Định nghĩa response contract:** status/media type, required fields, number formats, currency units, enum values, timestamps, size limits.
2. **Tạo external DTO:** khai báo Bean Validation; dùng nullable wrapper types cho required fields chưa decode; nested validation với `@Valid`.
3. **Tạo strict decoder profile:** giới hạn JSON size/depth, duplicate key detection, numeric coercion và JavaTimeModule.
4. **Viết semantic validator:** subtotal/discount/tax/total, status, currency, line duplicates, timestamps.
5. **So khớp identity:** expected order ID và authenticated tenant ID độc lập với response fields.
6. **Tạo domain model:** `TrustedOrder` immutable, không expose external DTO.
7. **Viết adapters:** một implementation JDK HttpClient hoặc RestClient, một implementation WebClient nếu ứng dụng reactive.
8. **Quy định errors:** transport/status/decoding/contract/isolation/cancellation; chính sách retry riêng từng nhóm.
9. **Viết tests:** 200 valid, 200 malformed, wrong media, missing/null, negative quantity, money mismatch, wrong tenant, new enum, oversize.
10. **Bảo vệ side effects:** chỉ persist/publish sau khi pipeline validation PASS, có idempotency/transaction phù hợp.
11. **Quan sát:** metric safe rule codes, alerts, quarantine với TTL và correlation.
12. **Rollout:** contract tests, canary v1/v2 và data remediation plan.

### Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng |
| --- | --- |
| HTTP success không bypass validation | Mock server trả 200 invalid, gateway ném typed exception |
| DTO không được dùng trực tiếp | Business API nhận `TrustedOrder`, không `ExternalOrderDto` |
| Bean Validation thực thi | Tests cho missing, blank, null, quantity≤0 |
| Semantic checks hoạt động | Tests total mismatch, discount>subtotal, invalid scale |
| Tenant isolation | Tenant-B response không phát domain value/side effect cho tenant-A |
| Parser hardening | Duplicate keys, wrong types, oversized body bị chặn |
| WebClient reactive đúng | Invalid DTO phát error signal; không block event-loop |
| Retry có điều kiện | Invalid 200 không auto retry vô hạn; 429/503 theo policy |
| Observability an toàn | Log rule code/property path, không raw credentials/PII |
| Contract evolution | Unknown optional field và breaking status được kiểm thử khác nhau |

## 30. Kết luận

**HTTP response không đáng tin chỉ vì đã qua TLS, status 200 hoặc JSON deserializer.** Deserialization xác lập một **đối tượng Java có kiểu**, không xác lập một **sự thật nghiệp vụ đã được kiểm chứng**. Để HTTP client Java/Spring an toàn và dễ bảo trì, phải dựng một trust boundary rõ:

```text
HTTP status/headers/bytes
    -> Bounded parser
    -> External DTO
    -> Structural validation
    -> Semantic & cross-field validation
    -> Expected tenant/resource identity
    -> Trusted domain value
    -> Authorized business operation
```

Các field tiền phải dùng decimal/currency chính xác; timestamp phải có semantics thời gian rõ; enum mới phải fail-safe; response sai tenant phải bị chặn như security violation; trang pagination hỏng không được biến thành trang rỗng. Jakarta Bean Validation giúp kiểm tra constraints trên DTO nhưng **không tự chạy chỉ vì HTTP client gọi `body(...)`**; domain validator và mapping layer phải được gọi chủ động.

Cuối cùng, **không sửa dữ liệu hỏng bằng giá trị mặc định, không retry mù và không cho side effect xảy ra trước validation**. Kiểm chứng bằng JUnit/StepVerifier, mock HTTP responses, contract compatibility tests và metrics về contract violations; tách rõ lỗi transport, HTTP status, decoding, semantic validation và authorization. Bản chất của việc “kiểm tra dữ liệu sau giải mã trước khi dùng trong nghiệp vụ” là bảo đảm dữ liệu từ hệ thống bên ngoài **không thể điều khiển quyết định bên trong khi chưa đáp ứng các điều kiện đã xác minh**.
