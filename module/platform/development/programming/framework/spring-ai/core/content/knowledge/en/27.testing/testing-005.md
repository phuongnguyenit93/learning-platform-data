# Kiểm thử ánh xạ đối tượng và dữ liệu có cấu trúc không hợp lệ

Spring AI có thể yêu cầu model trả về dữ liệu có cấu trúc để ứng dụng ánh xạ thành Java object, chẳng hạn DTO, record hoặc danh sách kết quả. Cách làm này giúp code nghiệp vụ xử lý dữ liệu theo kiểu rõ ràng thay vì phân tích một đoạn văn bản tự do. Tuy nhiên, model vẫn có thể trả JSON sai cú pháp, thiếu trường, sai kiểu, giá trị ngoài miền hoặc một object đúng cấu trúc nhưng sai quy tắc nghiệp vụ.

Vì vậy, không nên coi việc gọi `entity(MyType.class)` thành công là bằng chứng dữ liệu đã đáng tin cậy. Ứng dụng cần kiểm thử từng ranh giới: chuyển text thành object, ánh xạ JSON sang kiểu Java, kiểm tra constraint và xác minh quy tắc miền trước khi dùng dữ liệu để trả lời, lưu trữ hoặc thực hiện hành động.

Bài học này tập trung vào cách kiểm thử structured output và object mapping trong ứng dụng Spring AI. Bạn sẽ xây dựng fixture đầu vào, kiểm tra dữ liệu hợp lệ/không hợp lệ, phân biệt lỗi parse với lỗi validation, kiểm tra hành vi của converter và xác nhận lỗi được xử lý an toàn ở tầng ứng dụng.

Sau bài học, bạn có thể:

- Phân biệt JSON syntax, object mapping, Bean Validation và business validation.
- Dùng `BeanOutputConverter` hoặc `ChatClient.entity(...)` để chuyển output thành Java type.
- Thiết kế DTO/record có kiểu dữ liệu và constraint rõ ràng.
- Kiểm thử thiếu trường, null, sai kiểu, enum lạ, ngày sai định dạng, số ngoài miền và field không mong đợi.
- Kiểm thử collection, object lồng nhau và dữ liệu có quan hệ giữa nhiều trường.
- Xử lý lỗi chuyển đổi bằng exception của ứng dụng.
- Kiểm thử mà không cần gọi model thật trong mọi trường hợp.
- Viết integration/contract test để theo dõi khác biệt giữa provider và model.
- Ngăn dữ liệu chưa được xác thực gây side effect.

## 1. Bốn bước cần kiểm thử riêng

Một response dạng JSON có thể đi qua bốn bước:

1. **Parse:** chuỗi đầu ra có phải JSON hợp lệ không?
2. **Mapping:** JSON có ánh xạ được sang kiểu Java mong đợi không?
3. **Validation:** object đã tạo có thỏa các constraint về trường và giá trị không?
4. **Business validation:** object có phù hợp với trạng thái và quy tắc nghiệp vụ hiện tại không?

Ví dụ, model trả:

~~~json
{
  "summary": "Đơn hàng đang được vận chuyển.",
  "estimatedDays": -4,
  "priority": "URGENT"
}
~~~

JSON trên có thể parse được. Nếu DTO có trường `Integer estimatedDays` và `String priority`, mapping cũng có thể thành công. Nhưng `estimatedDays = -4` không hợp lệ, và `URGENT` có thể không thuộc enum priority được nghiệp vụ cho phép.

~~~mermaid
flowchart TD
    A["Raw model output"] --> B{"JSON parse được?"}
    B -->|Không| X["Parse error"]
    B -->|Có| C{"Map sang Java type?"}
    C -->|Không| Y["Mapping error"]
    C -->|Có| D["Bean Validation"]
    D --> E{"Constraint đạt?"}
    E -->|Không| Z["Validation error"]
    E -->|Có| F["Business validation"]
    F --> G{"Quy tắc nghiệp vụ đạt?"}
    G -->|Không| H["Domain error"]
    G -->|Có| I["Dữ liệu được phép sử dụng"]
~~~

Mỗi bước cần loại test và cách xử lý khác nhau. Một chuỗi JSON hợp lệ không bảo đảm object hợp lệ; object hợp lệ về kiểu cũng không bảo đảm nghiệp vụ đúng.

## 2. Structured output trong Spring AI

Spring AI cung cấp abstraction `StructuredOutputConverter<T>` để chuyển nội dung văn bản từ model thành kiểu dữ liệu Java. `BeanOutputConverter<T>` là một implementation phổ biến, dùng thông tin kiểu Java để hướng dẫn định dạng đầu ra và chuyển JSON thành object.

Ví dụ:

~~~java
public record DeliveryAdvice(
    String summary,
    Integer estimatedDays,
    List<String> nextSteps
) {}

BeanOutputConverter<DeliveryAdvice> converter =
    new BeanOutputConverter<>(DeliveryAdvice.class);

String rawJson = """
    {
      "summary": "Đơn hàng đang được vận chuyển.",
      "estimatedDays": 2,
      "nextSteps": ["Theo dõi mã vận đơn", "Chờ cập nhật từ đơn vị giao hàng"]
    }
    """;

DeliveryAdvice advice = converter.convert(rawJson);
~~~

Khi dùng `ChatClient`, có thể yêu cầu kết quả được chuyển thành kiểu mong muốn:

~~~java
DeliveryAdvice advice = chatClient.prompt()
    .user("Tạo hướng dẫn ngắn cho trạng thái đơn hàng đang vận chuyển.")
    .call()
    .entity(DeliveryAdvice.class);
~~~

`entity(...)` giúp code gọi model ngắn gọn. Nó không thay thế validation nghiệp vụ. Nếu ứng dụng cần kiểm soát rõ raw output, exception mapping, converter hoặc bước kiểm tra trung gian, hãy giữ các bước đó trong một service/adapter riêng.

### 2.1. Converter giúp gì?

Converter có thể:

- Cung cấp format hoặc hướng dẫn cấu trúc để model tạo output.
- Chuyển JSON text thành Java bean/record.
- Chuyển đổi kiểu dữ liệu theo cấu hình mapping.
- Báo lỗi khi nội dung không thể chuyển đổi.

Converter không bảo đảm:

- Model luôn tuân thủ format.
- Mọi trường bắt buộc đều có giá trị hợp lệ.
- Giá trị đúng với hệ thống nghiệp vụ.
- Dữ liệu không chứa nội dung nhạy cảm hoặc prompt injection.
- Provider hỗ trợ cùng một chế độ structured output.

Structured output là một hợp đồng cần được kiểm tra ở phía ứng dụng. Nếu provider có chế độ JSON schema hoặc constrained output, hãy dùng khi phù hợp, nhưng vẫn xác thực dữ liệu sau khi nhận.

### 2.2. Chọn kiểu dữ liệu cụ thể

Nên dùng DTO/record có trường rõ ràng khi ứng dụng cần một schema ổn định. `Map<String, Object>` linh hoạt nhưng làm tăng số nhánh kiểm tra và lỗi ép kiểu ở code downstream.

Ví dụ:

~~~java
public enum TicketCategory {
    BILLING,
    DELIVERY,
    PRODUCT,
    OTHER
}

public enum TicketPriority {
    LOW, NORMAL, HIGH
}

public record TicketClassification(
    @NotNull TicketCategory category,
    @NotNull TicketPriority priority,
    @NotBlank @Size(max = 500) String rationale
) {}
~~~

Khi model trả một giá trị enum không tồn tại, mapping có thể thất bại. Đây là lỗi dữ liệu cần xử lý, không nên tự động đổi thành một giá trị hợp lệ mà không có policy rõ ràng.

## 3. Thiết kế DTO có thể xác thực

DTO nên mô tả đúng dữ liệu ứng dụng chấp nhận. Dùng kiểu cụ thể thay cho chuỗi tự do khi có thể, và khai báo constraint ở các trường có miền giá trị rõ ràng.

Định nghĩa `DeliveryAdvice` ở phần này là phiên bản đầy đủ có constraint của DTO minh họa ở phần trước. Trong dự án, chỉ khai báo một record và bổ sung constraint trực tiếp vào định nghĩa đó.

~~~java
public record DeliveryStep(
    @NotBlank String action,
    @NotNull @PositiveOrZero Integer dayOffset
) {}

public record DeliveryAdvice(
    @NotBlank @Size(max = 300) String summary,
    @NotNull @Min(0) @Max(30) Integer estimatedDays,
    @NotEmpty List<@Valid DeliveryStep> nextSteps
) {}
~~~

Các constraint trong ví dụ:

| Constraint | Ý nghĩa |
|---|---|
| `@NotNull` | Giá trị phải tồn tại. |
| `@NotBlank` | Chuỗi phải có nội dung khác khoảng trắng. |
| `@NotEmpty` | Collection phải có ít nhất một phần tử. |
| `@Size` | Giới hạn độ dài chuỗi hoặc số phần tử. |
| `@Min`, `@Max` | Giới hạn số nguyên. |
| `@Positive`, `@PositiveOrZero` | Giới hạn dấu của số. |
| `@Valid` | Kiểm tra tiếp các object lồng nhau hoặc phần tử trong collection. |

Không phải mọi trường đều cần constraint. Hãy đặt constraint theo hợp đồng nghiệp vụ, tránh giới hạn tùy tiện khiến một output hợp lệ bị từ chối.

### 3.1. Dùng kiểu số phù hợp

Nếu trường biểu diễn số ngày, số lượng hoặc điểm nguyên, chọn `Integer`/`Long` và giới hạn rõ ràng. Nếu trường biểu diễn tiền, dùng `BigDecimal` thay cho `double` để tránh sai số nhị phân.

~~~java
public record PriceEstimate(
    @NotNull @DecimalMin("0.00") BigDecimal amount,
    @NotBlank String currency
) {}
~~~

Sau mapping, kiểm tra currency thuộc danh sách được hỗ trợ và scale/precision phù hợp. `@DecimalMin` chỉ kiểm tra cận số; nó không kiểm tra quy tắc tiền tệ hoặc phép tính có đúng không.

### 3.2. Kiểm tra trường lồng nhau

Với object lồng nhau, đặt `@Valid` ở field hoặc phần tử collection:

~~~java
public record ContactDraft(
    @NotBlank String displayName,
    @NotBlank @Email String email
) {}

public record SupportSummary(
    @NotBlank String summary,
    @NotNull @Valid ContactDraft contact
) {}
~~~

Nếu không cascade validation, object con có thể tồn tại nhưng các constraint bên trong không được kiểm tra. Test cần có fixture chứng minh constraint lồng nhau thực sự được áp dụng.

## 4. Kiểm thử converter độc lập với model

Phần lớn lỗi mapping có thể được kiểm thử bằng chuỗi JSON fixture. Không cần gọi provider để xác nhận một trường số không thể map thành enum hoặc một JSON bị thiếu dấu ngoặc.

Ví dụ JUnit:

~~~java
class DeliveryAdviceConverterTest {

    private final BeanOutputConverter<DeliveryAdvice> converter =
        new BeanOutputConverter<>(DeliveryAdvice.class);

    @Test
    void mapsValidJsonToDeliveryAdvice() {
        String json = """
            {
              "summary": "Đơn hàng đang vận chuyển.",
              "estimatedDays": 2,
              "nextSteps": [
                {"action": "Theo dõi vận đơn", "dayOffset": 0},
                {"action": "Liên hệ hỗ trợ nếu chậm", "dayOffset": 3}
              ]
            }
            """;

        DeliveryAdvice result = converter.convert(json);

        assertThat(result.summary())
            .isEqualTo("Đơn hàng đang vận chuyển.");
        assertThat(result.estimatedDays()).isEqualTo(2);
        assertThat(result.nextSteps()).hasSize(2);
        assertThat(result.nextSteps().get(0).action())
            .isEqualTo("Theo dõi vận đơn");
    }
}
~~~

Test này xác nhận converter có thể map fixture thành đúng cấu trúc object. Nó không xác nhận model thật sẽ luôn trả JSON giống fixture.

### 4.1. Kiểm tra round-trip khi phù hợp

Nếu ứng dụng tự serialize DTO thành JSON ở một bước khác, có thể kiểm tra serialize rồi deserialize:

~~~java
String json = objectMapper.writeValueAsString(expected);
DeliveryAdvice actual =
    objectMapper.readValue(json, DeliveryAdvice.class);

assertThat(actual).isEqualTo(expected);
~~~

Round-trip hữu ích để kiểm tra Jackson mapping và annotation. Tuy nhiên, nó không thay thế fixture lấy từ raw output thực tế, vì serializer của ứng dụng có thể tạo JSON sạch hơn những gì model trả về.

## 5. Bộ fixture cho dữ liệu không hợp lệ

Hãy lập fixture theo từng kiểu lỗi thay vì chỉ có một trường hợp JSON sai. Bảng dưới đây là ma trận đầu vào nên có:

| Nhóm | Ví dụ | Bước phát hiện |
|---|---|---|
| JSON malformed | Thiếu dấu ngoặc, dấu phẩy thừa, string chưa đóng | Parse |
| Root type sai | Trả array khi cần object hoặc ngược lại | Mapping |
| Thiếu field | Không có `summary` | Mapping hoặc validation tùy kiểu/constraint |
| Field null | `estimatedDays: null` | Mapping hoặc validation |
| Sai kiểu | `estimatedDays: "hai ngày"` | Mapping |
| Numeric overflow | Số lớn hơn miền của `Integer` | Mapping |
| Enum không tồn tại | `priority: "CRITICAL_NOW"` | Mapping |
| Date sai định dạng | `2026-15-40` | Mapping |
| Collection sai kiểu | `nextSteps` là object thay vì array | Mapping |
| Nested object thiếu field | `action` bị thiếu | Mapping hoặc validation |
| Unknown property | Có thêm `internalSecret` | Tùy cấu hình mapper/schema |
| Giá trị ngoài miền | `estimatedDays: -5` | Validation |
| Chuỗi rỗng | `summary: "   "` | Validation |
| Quan hệ trường sai | `endDate` trước `startDate` | Business validation |
| Dữ liệu mâu thuẫn | Trạng thái `DELIVERED` nhưng ETA còn ở tương lai | Business validation |

Điểm quan trọng: không giả định mọi trường hợp thiếu field đều làm Jackson ném exception. Với record/bean có wrapper type, field thiếu có thể trở thành `null`; Bean Validation mới là bước phát hiện.

## 6. Kiểm thử JSON malformed và lỗi mapping

Tạo các fixture ngắn để kiểm tra parser:

~~~java
@ParameterizedTest
@ValueSource(strings = {
    "{\"summary\":\"missing brace\"",
    "{\"summary\": \"unclosed string}",
    "{\"summary\": \"ok\",}",
    "not-json"
})
void rejectsMalformedJson(String raw) {
    assertThatThrownBy(() -> converter.convert(raw))
        .isInstanceOf(RuntimeException.class);
}
~~~

Exception cụ thể có thể thay đổi theo phiên bản Spring AI/Jackson và cách converter được cấu hình. Ở test của adapter ứng dụng, nên kiểm tra exception miền mà adapter cam kết phát ra thay vì khóa toàn bộ test vào implementation detail của thư viện.

Ví dụ adapter:

~~~java
public class StructuredResponseMapper {

    private final BeanOutputConverter<DeliveryAdvice> converter =
        new BeanOutputConverter<>(DeliveryAdvice.class);

    public DeliveryAdvice parse(String rawOutput) {
        try {
            return converter.convert(rawOutput);
        }
        catch (RuntimeException ex) {
            throw new InvalidStructuredOutputException(
                "Model output cannot be mapped to DeliveryAdvice",
                ex
            );
        }
    }
}
~~~

Test adapter:

~~~java
@Test
void wrapsMalformedJsonAsApplicationException() {
    assertThatThrownBy(() -> mapper.parse("{broken"))
        .isInstanceOf(InvalidStructuredOutputException.class)
        .hasMessageContaining("cannot be mapped");
}
~~~

Không đưa raw output vào exception message trả cho client. Có thể giữ cause để chẩn đoán trong log nội bộ đã được kiểm soát.

## 7. Kiểm thử dữ liệu map được nhưng không hợp lệ

Đây là nhóm test quan trọng vì parse thành công thường tạo cảm giác dữ liệu đã an toàn.

~~~java
class DeliveryAdviceValidationTest {

    private final Validator validator =
        Validation.buildDefaultValidatorFactory().getValidator();

    @Test
    void acceptsValidAdvice() {
        DeliveryAdvice advice = new DeliveryAdvice(
            "Đơn hàng đang vận chuyển.",
            2,
            List.of(new DeliveryStep("Theo dõi vận đơn", 0))
        );

        assertThat(validator.validate(advice)).isEmpty();
    }

    @Test
    void rejectsNegativeEstimatedDays() {
        DeliveryAdvice advice = new DeliveryAdvice(
            "Đơn hàng đang vận chuyển.",
            -3,
            List.of(new DeliveryStep("Theo dõi vận đơn", 0))
        );

        Set<ConstraintViolation<DeliveryAdvice>> violations =
            validator.validate(advice);

        assertThat(violations)
            .extracting(v -> v.getPropertyPath().toString())
            .contains("estimatedDays");
    }

    @Test
    void validatesNestedSteps() {
        DeliveryAdvice advice = new DeliveryAdvice(
            "Đơn hàng đang vận chuyển.",
            2,
            List.of(new DeliveryStep(" ", -1))
        );

        Set<ConstraintViolation<DeliveryAdvice>> violations =
            validator.validate(advice);

        assertThat(violations)
            .extracting(v -> v.getPropertyPath().toString())
            .contains("nextSteps[0].action", "nextSteps[0].dayOffset");
    }
}
~~~

`Validator` cần được cung cấp bởi Jakarta Bean Validation implementation trong test runtime. Trong Spring Boot, có thể inject `jakarta.validation.Validator` vào service; unit test thuần có thể tạo validator từ `Validation.buildDefaultValidatorFactory()`.

### 7.1. Kiểm tra thiếu field và null

Với DTO:

~~~java
public record Advice(
    @NotBlank String summary,
    @NotNull @Min(0) Integer estimatedDays
) {}
~~~

Các fixture cần phân biệt:

~~~json
{"summary": "Đang giao"}
~~~

~~~json
{"summary": "Đang giao", "estimatedDays": null}
~~~

~~~json
{"summary": "   ", "estimatedDays": 2}
~~~

Tùy converter và Jackson configuration, hai fixture đầu có thể map thành object với `estimatedDays == null`; validation mới phát hiện constraint. Fixture cuối map thành công nhưng vi phạm `@NotBlank`.

### 7.2. Kiểm tra enum và giá trị lạ

Nếu DTO dùng enum:

~~~java
public enum Priority {
    LOW, NORMAL, HIGH
}

public record Classification(Priority priority) {}
~~~

Fixture `"priority": "URGENT"` có thể gây mapping error. Không nên cấu hình enum unknown tự động thành `null` hoặc giá trị mặc định trừ khi đó là policy có chủ đích và có test chứng minh hành vi.

Nếu muốn chấp nhận giá trị chưa biết để tương thích schema, có thể dùng enum `UNKNOWN` hoặc trường string rồi kiểm tra allowlist ở tầng ứng dụng. Hãy chọn một cách nhất quán và ghi rõ trong contract.

### 7.3. Kiểm tra unknown fields

Model có thể thêm field ngoài schema:

~~~json
{
  "summary": "Đang giao",
  "estimatedDays": 2,
  "internalSecret": "unexpected-value"
}
~~~

Ứng dụng cần quyết định rõ:

- Strict: từ chối unknown property để phát hiện schema drift.
- Tolerant: bỏ qua field lạ khi có lý do tương thích, nhưng không đưa nó vào DTO hoặc persistence.

Hành vi phụ thuộc `ObjectMapper`/converter configuration. Không giả định `FAIL_ON_UNKNOWN_PROPERTIES` luôn bật hoặc luôn tắt. Test bằng đúng cấu hình mapper được ứng dụng sử dụng.

## 8. Kiểm thử định dạng ngày, số và coercion

Jackson có thể chuyển đổi một số kiểu dữ liệu theo cấu hình. Ví dụ, chuỗi `"2"` đôi khi được coercion thành số nguyên; một chuỗi ngày có thể map nếu format phù hợp. Hành vi này nên được xác định bằng test.

### 8.1. Ngày tháng

Với `LocalDate`, xác định định dạng API muốn chấp nhận, ví dụ ISO `yyyy-MM-dd`. Test:

- Ngày hợp lệ.
- Ngày không tồn tại.
- Chuỗi có timezone khi DTO không mong đợi timezone.
- Null hoặc thiếu field.
- Giá trị ngày nằm ngoài khoảng nghiệp vụ.

Nếu cần timestamp có timezone, dùng `Instant` hoặc `OffsetDateTime` theo semantics của nghiệp vụ. Không chuyển đổi ngầm ngày địa phương thành thời điểm UTC nếu chưa xác định timezone.

### 8.2. Numeric coercion và overflow

Test các trường hợp:

- Số nguyên đúng kiểu.
- Số thập phân cho trường integer.
- Chuỗi số thay cho number.
- Chuỗi không phải số.
- Số vượt giới hạn kiểu.
- Giá trị âm hoặc vượt ngưỡng nghiệp vụ.

Nếu contract yêu cầu JSON number, cân nhắc cấu hình mapper nghiêm ngặt để không chấp nhận string coercion. Dùng đúng `ObjectMapper` được cấu hình trong ứng dụng; test mapper tự tạo với mặc định khác có thể không phản ánh production.

### 8.3. BigDecimal và tiền tệ

Với tiền, kiểm tra:

- Giá trị không âm.
- Precision/scale phù hợp.
- Currency nằm trong allowlist.
- Tổng tiền khớp với các dòng chi tiết nếu có.
- Không chấp nhận NaN/Infinity nếu input có thể biểu diễn qua kiểu số khác.

Không tin tổng tiền do model tự tính nếu backend có dữ liệu gốc để tính lại. Model có thể giải thích kết quả; backend nên thực hiện phép tính chính xác.

## 9. Business validation sau khi map

Một object có thể thỏa mọi annotation nhưng vẫn mâu thuẫn với nghiệp vụ.

Ví dụ:

- Ngày kết thúc sớm hơn ngày bắt đầu.
- Tổng tiền không bằng tổng các dòng.
- Trạng thái `DELIVERED` nhưng lại có ngày giao dự kiến trong tương lai.
- Model đề xuất hoàn tiền lớn hơn số tiền đã thanh toán.
- Ticket có priority `HIGH` nhưng category không nằm trong workflow hỗ trợ.

Đặt quy tắc liên trường trong domain service hoặc validator riêng:

~~~java
public void validateEstimate(
        DeliveryAdvice advice,
        OrderSnapshot order) {

    if ("DELIVERED".equals(order.status())
            && advice.estimatedDays() != 0) {
        throw new InvalidAdviceException(
            "Delivered orders cannot have a future delivery estimate"
        );
    }

    if (advice.estimatedDays() > 30) {
        throw new InvalidAdviceException(
            "Delivery estimate exceeds the supported range"
        );
    }
}
~~~

Trong ứng dụng thực tế, dùng enum cho order status. Nếu quy tắc phụ thuộc ngày hiện tại, truyền `Clock` vào validator để kiểm thử thời gian một cách xác định. Ví dụ trên minh họa business rule; quy tắc thật cần theo domain của sản phẩm.

Test business validation cần kiểm tra cả biên hợp lệ và không hợp lệ. Không chỉ test case thất bại.

## 10. Kiểm thử với ChatClient.entity(...)

Khi service dùng `ChatClient` để nhận DTO, có thể tách hai loại test:

1. Test converter/mapper bằng raw JSON fixture.
2. Test service orchestration bằng mock `ChatClient` hoặc abstraction riêng của ứng dụng.

Ví dụ service giữ ranh giới parse và validation:

~~~java
public class AdviceService {

    private final ChatClient chatClient;
    private final Validator validator;

    public AdviceService(ChatClient chatClient, Validator validator) {
        this.chatClient = chatClient;
        this.validator = validator;
    }

    public DeliveryAdvice createAdvice(String question) {
        DeliveryAdvice advice = chatClient.prompt()
            .user(question)
            .call()
            .entity(DeliveryAdvice.class);

        Set<ConstraintViolation<DeliveryAdvice>> violations =
            validator.validate(advice);

        if (!violations.isEmpty()) {
            throw new InvalidStructuredOutputException(
                "Generated advice violates the response contract"
            );
        }

        return advice;
    }
}
~~~

Test service cần xác nhận:

- Output hợp lệ được trả về.
- Output null hoặc lỗi mapping được chuyển thành exception ứng dụng phù hợp.
- Object map được nhưng vi phạm constraint bị từ chối.
- Business validator được gọi trước persistence/action.
- Khi output không hợp lệ, không có side effect.

Nếu mock fluent API của `ChatClient` quá phức tạp, tạo interface nhỏ của ứng dụng như `AdviceGenerator` để bọc lời gọi Spring AI. Khi đó service test mock interface này; converter và adapter được kiểm thử riêng.

## 11. Test không được để output AI gây side effect

Đây là điều kiện quan trọng trong các ứng dụng có tool hoặc thao tác nghiệp vụ.

~~~java
@Test
void invalidStructuredOutputDoesNotCreateRefund() {
    when(adviceGenerator.generate(anyString()))
        .thenReturn(new RefundAdvice(
            "Approve refund",
            new BigDecimal("-500.00"),
            "Vì khách hàng yêu cầu"
        ));

    assertThatThrownBy(() -> refundService.proposeRefund("order-1"))
        .isInstanceOf(InvalidStructuredOutputException.class);

    verifyNoInteractions(refundGateway);
}
~~~

Test này xác nhận output sai không kích hoạt gateway. Trong hệ thống thật, backend vẫn phải kiểm tra quyền, trạng thái đơn hàng, số tiền và yêu cầu xác nhận độc lập với nội dung model.

Với thao tác có side effect, kiểm tra thứ tự:

1. Parse.
2. Validate DTO.
3. Validate business rule.
4. Authorize người dùng.
5. Kiểm tra trạng thái hiện tại.
6. Yêu cầu xác nhận nếu cần.
7. Thực hiện thao tác.
8. Lưu audit record.

## 12. Kiểm thử prompt/schema contract

Structured output converter có thể tạo format hướng dẫn dựa trên Java type. Có thể kiểm tra format được tạo chứa các trường quan trọng, nhưng tránh snapshot toàn bộ chuỗi format nếu thứ tự hoặc mô tả có thể thay đổi giữa phiên bản.

Nên kiểm tra:

- Tên trường bắt buộc xuất hiện.
- Kiểu dữ liệu dự kiến được mô tả.
- Enum values được giới hạn nếu contract cần.
- Prompt không chứa field nội bộ hoặc secret.
- System instruction và user data được phân tách đúng.

Nếu provider hỗ trợ JSON schema hoặc constrained decoding, kiểm tra cấu hình request thực sự gửi schema/format mà bạn mong đợi. Đừng chỉ kiểm tra prompt text rồi suy luận provider đã bật chế độ constrained output.

Khi schema DTO thay đổi:

- Cập nhật fixture hợp lệ.
- Thêm fixture không hợp lệ cho field mới.
- Kiểm tra compatibility với output đã lưu hoặc consumer cũ.
- Xem xét versioning nếu nhiều service cùng dùng contract.

## 13. Property-based testing và fuzzing

Fixture thủ công phù hợp với các case đã biết. Với miền số, chuỗi và collection, property-based test giúp kiểm tra nhiều giá trị biên hơn.

Các property có thể kiểm tra:

- `estimatedDays` âm luôn bị từ chối.
- `summary` chỉ có whitespace luôn bị từ chối.
- `nextSteps` rỗng luôn bị từ chối.
- Mỗi `DeliveryStep` đều được validate.
- Tổng tiền âm không được chấp nhận.
- Unknown enum không trở thành một enum hợp lệ ngoài ý muốn.
- Raw output vượt giới hạn kích thước bị chặn trước parse.

Fuzzing nên dùng payload giả, có giới hạn thời gian và kích thước. Kiểm tra parser không treo, không tiêu thụ bộ nhớ bất thường và không làm lộ exception detail cho client.

Không cần fuzz provider thật. Fuzz tầng parser, mapper và validator bằng dữ liệu local để test ổn định, rẻ và có thể lặp lại.

## 14. Integration test với provider thật

Unit test không thể chứng minh provider luôn tuân thủ schema. Nên có một tập integration test nhỏ để kiểm tra:

- Provider/model có hỗ trợ structured output mode đã chọn không.
- Converter/schema có được truyền đúng trong request không.
- Model trả đúng kiểu root object/array.
- Enum, date, nested collection và optional field được xử lý ra sao.
- Lỗi provider hoặc refusal được biểu diễn như thế nào.
- Latency, token usage và tỷ lệ output không parse được.

Do model có tính không tất định, integration test không nên yêu cầu text hoặc giá trị sinh ra giống tuyệt đối một fixture. Thay vào đó, xác nhận:

- Output parse được.
- DTO đạt constraint.
- Business invariants không bị vi phạm.
- Các field bắt buộc có mặt.
- Không có dữ liệu nhạy cảm không mong đợi.

Dùng dữ liệu test tổng hợp và tránh gửi PII thật đến provider trong test tự động.

## 15. Streaming và structured output

Nếu ứng dụng nhận JSON qua streaming, các chunk riêng lẻ thường chưa phải JSON hoàn chỉnh. Không parse từng chunk như một object hoàn chỉnh trừ khi ứng dụng sử dụng giao thức incremental JSON parser được thiết kế cho việc đó.

Các lựa chọn:

- Buffer toàn bộ nội dung rồi parse/validate khi stream kết thúc.
- Dùng định dạng event có schema rõ ràng nếu ứng dụng cần cập nhật từng phần.
- Chỉ hiển thị trạng thái tiến trình trong lúc chờ object hoàn chỉnh.
- Không thực hiện side effect khi mới nhận một phần JSON.

Test cần bao gồm stream kết thúc bình thường, stream bị ngắt giữa JSON, chunk rỗng, lỗi provider giữa chừng và output cuối không hợp lệ.

## 16. Error mapping cho structured output

Ứng dụng nên phân biệt lỗi parse, mapping, constraint và business:

| Lỗi | Mã nội bộ gợi ý | Xử lý |
|---|---|---|
| JSON malformed | `AI_OUTPUT_PARSE_FAILED` | Không dùng output; có thể thử một lần sửa có kiểm soát |
| JSON không map được | `AI_OUTPUT_MAPPING_FAILED` | Ghi nhận schema mismatch; không thực hiện side effect |
| Constraint violation | `AI_OUTPUT_VALIDATION_FAILED` | Từ chối object; cân nhắc regenerate theo policy |
| Business rule violation | `AI_OUTPUT_BUSINESS_INVALID` | Đọc lại dữ liệu có thẩm quyền hoặc yêu cầu xử lý khác |
| Output bị từ chối | `AI_OUTPUT_REFUSED` | Trả trạng thái phù hợp với contract |
| Provider error | `AI_PROVIDER_FAILED` | Phân loại timeout/rate limit/unavailable riêng |

Không nhất thiết trả tất cả lỗi này thành HTTP `400`. Đây thường là lỗi của upstream/model hoặc output boundary; client có thể nhận `502`, `503` hoặc mã nghiệp vụ theo contract của API. Giữ chi tiết kỹ thuật trong log nội bộ, trả thông điệp an toàn cùng request ID.

Nếu thử yêu cầu model sửa JSON, giới hạn số lần và chi phí. Không gửi lại dữ liệu nhạy cảm không cần thiết chỉ để sửa dấu phẩy hoặc tên field.

## 17. Những lỗi kiểm thử thường gặp

| Cách làm | Vấn đề | Cách cải thiện |
|---|---|---|
| Chỉ test một JSON hợp lệ | Không phát hiện malformed/invalid cases | Dùng ma trận fixture theo parse, mapping, validation, business |
| Coi `entity()` thành công là đủ | Bỏ qua constraint và business rules | Validate DTO sau mapping |
| Test bằng model thật cho mọi case | Chậm, tốn chi phí và không ổn định | Test converter/mapper bằng fixture và fake |
| So sánh nguyên văn câu trả lời | Thất bại vì model sinh nội dung khác | Kiểm tra schema, invariant và tiêu chí nghiệp vụ |
| Không test unknown fields | Không biết hành vi khi schema drift | Cấu hình strict/tolerant rõ ràng và test |
| Chỉ test root object | Bỏ sót nested object/list | Dùng `@Valid` và fixture lồng nhau |
| Chấp nhận enum lạ thành default | Che giấu dữ liệu model sai | Dùng enum policy rõ ràng hoặc reject |
| Gọi gateway trước khi validate | Output lỗi có thể gây side effect | Validate và authorize trước action |
| Parse từng chunk streaming | Chunk chưa phải JSON hoàn chỉnh | Buffer hoặc dùng incremental protocol |
| Trả raw exception cho client | Lộ nội dung model/provider | Chuẩn hóa error code và request ID |

## 18. Bài tập thực hành

Xây dựng chức năng phân loại ticket bằng structured output:

1. Định nghĩa `TicketCategory`, `TicketPriority` và `TicketClassification`.
2. Khai báo constraint cho category, priority và rationale.
3. Tạo `BeanOutputConverter<TicketClassification>`.
4. Viết fixture JSON hợp lệ và xác nhận object mapping.
5. Viết fixture malformed JSON, root type sai, thiếu field, null, enum lạ và unknown property.
6. Viết test Bean Validation cho rationale rỗng và field bắt buộc thiếu.
7. Viết business validator kiểm tra category có phù hợp workflow hỗ trợ không.
8. Bọc converter bằng adapter chuyển exception thư viện thành exception ứng dụng.
9. Test service không lưu ticket hoặc gọi tool khi output không hợp lệ.
10. Tạo một integration test với model thật để kiểm tra schema contract.
11. Nếu có streaming, test stream bị ngắt trước khi JSON hoàn chỉnh.
12. Ghi nhận parse failure rate, mapping failure rate và validation failure rate mà không log raw output.

Hoàn thành khi mọi fixture có kết quả xác định, output không hợp lệ bị chặn trước side effect và integration test chỉ kiểm tra hợp đồng cấu trúc thay vì nội dung văn bản cố định.

## 19. Những điểm cần nhớ

- Structured output chuyển văn bản model thành Java object; nó không tự bảo đảm dữ liệu đúng.
- Kiểm thử riêng parse, mapping, Bean Validation và business validation.
- Dùng DTO/record và kiểu dữ liệu cụ thể để mô tả hợp đồng.
- Thiếu field có thể tạo `null` thay vì lỗi mapping; constraint mới phát hiện được trường hợp này.
- Test sai kiểu, enum lạ, date sai, numeric overflow, unknown field và nested object.
- Dùng raw JSON fixture để test converter mà không cần gọi model thật.
- Kiểm thử với đúng `ObjectMapper`/converter configuration của ứng dụng.
- Không thực hiện side effect trước khi parse, validate, authorize và kiểm tra trạng thái nghiệp vụ.
- Integration test với model thật nên kiểm tra schema/invariant, không so sánh câu trả lời nguyên văn.
- Với streaming, chỉ parse khi có object hoàn chỉnh hoặc dùng incremental protocol có thiết kế rõ ràng.
- Chuẩn hóa exception và không trả raw model output hoặc stack trace cho client.

## Tài liệu tham khảo

- [Spring AI — Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output-converter.html)
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring Framework — Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html)
- [Jackson Databind — Deserialization Features](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/DeserializationFeature.html)
