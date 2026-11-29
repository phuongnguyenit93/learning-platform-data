# Xử lý kiểu dữ liệu sai, trường thiếu, giá trị null và enum không hợp lệ

Structured output giúp chuyển câu trả lời của model thành Java object, nhưng không bảo đảm dữ liệu luôn hợp lệ. Model có thể trả sai kiểu, bỏ quên trường bắt buộc, gán `null` cho dữ liệu cần có, dùng giá trị enum ngoài danh sách hoặc thêm lời giải thích vào trước JSON. Ứng dụng cần xử lý các tình huống này trước khi dùng dữ liệu để lưu, tính toán hoặc thực hiện nghiệp vụ.

Spring AI cung cấp `.entity(...)`, `BeanOutputConverter`, `StructuredOutputConverter`, schema validation và provider-native structured output. Các cơ chế này giúp tăng độ tin cậy của cấu trúc, nhưng không thay thế validation Java và quy tắc nghiệp vụ.

Các ví dụ trong bài dựa trên Spring AI 2.1.0, Jackson và Jakarta Bean Validation.

## 1. Luồng xử lý structured output và các điểm có thể lỗi

Khi gọi `.entity(Target.class)`, Spring AI tạo schema từ kiểu Java, đưa hướng dẫn định dạng vào request, nhận text từ model rồi chuyển text thành object. Lỗi có thể xuất hiện ở nhiều giai đoạn:

```mermaid
flowchart TD
    A[ChatClient.call] --> B[Model sinh nội dung]
    B --> C{JSON có cú pháp hợp lệ?}
    C -- Không --> E[Parse / conversion error]
    C -- Có --> D{Đúng JSON Schema?}
    D -- Không --> F[Schema validation error]
    D -- Có --> G[Deserialize thành Java object]
    G --> H{Bean Validation hợp lệ?}
    H -- Không --> I[Constraint violations]
    H -- Có --> J{Quy tắc nghiệp vụ hợp lệ?}
    J -- Không --> K[Business validation error]
    J -- Có --> L[Chấp nhận kết quả đã kiểm tra]
```

Cần phân biệt bốn nhóm lỗi:

| Nhóm lỗi | Ví dụ | Nơi xử lý phù hợp |
|---|---|---|
| Cú pháp/parse | JSON thiếu dấu phẩy, model trả prose hoặc Markdown fence | `StructuredOutputConverter` / JSON parser |
| Cấu trúc và kiểu | Thiếu trường bắt buộc, `priority` là chuỗi thay vì số, enum không thuộc tập cho phép | JSON Schema và deserialization |
| Ràng buộc dữ liệu | Chuỗi rỗng, số âm, ngày không hợp lệ theo nghiệp vụ | Jakarta Bean Validation |
| Quy tắc nghiệp vụ | Trạng thái `RESOLVED` nhưng thiếu thời điểm hoàn tất, người dùng không có quyền với đối tượng | Service/domain layer |

Một object được parse thành công chỉ chứng minh dữ liệu có thể chuyển thành kiểu Java. Nó chưa chứng minh dữ liệu đúng hoặc an toàn để sử dụng.

## 2. Dùng schema để giảm lỗi cấu trúc

Ví dụ DTO dùng cho phân loại yêu cầu hỗ trợ:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

enum TicketStatus {
    NEW, IN_PROGRESS, RESOLVED
}

record TicketClassification(
    @NotBlank String summary,
    @NotNull TicketStatus status,
    @NotNull @Min(1) @Max(5) Integer priority,
    @JsonProperty(required = false) String customerReference
) { }
```

`BeanOutputConverter` dùng kiểu Java để tạo JSON Schema rồi dùng `JsonMapper` để deserialize output. Với enum, schema có thể thể hiện tập giá trị hợp lệ. Trường được xem là bắt buộc theo schema generator mặc định, trừ khi được đánh dấu là optional bằng annotation được hỗ trợ, chẳng hạn `@JsonProperty(required = false)` hoặc `@Nullable`.

API `.entity(...)` cần response hoàn chỉnh nên chỉ dùng với `.call()`. Nếu đang dùng `.stream()`, ứng dụng nhận các chunk text và phải tự tổng hợp, parse, validate sau khi luồng kết thúc.

Có thể yêu cầu model trả kiểu dữ liệu này qua `ChatClient`:

```java
TicketClassification result = chatClient.prompt()
    .user("Phân loại yêu cầu hỗ trợ sau: Tôi không thể đăng nhập tài khoản.")
    .call()
    .entity(TicketClassification.class, spec -> spec
        .useProviderStructuredOutput()
        .validateSchema());
```

`useProviderStructuredOutput()` gửi schema tới provider như một ràng buộc ở tầng API. Tính năng này chỉ hoạt động khi provider và model hỗ trợ structured output gốc. `validateSchema()` kiểm tra response sau khi model trả lời; nếu sai schema, Spring AI bổ sung lỗi cụ thể vào prompt và gọi lại model, tối đa ba lần theo mặc định.

Hai cơ chế giải quyết hai thời điểm khác nhau và có thể kết hợp. Provider-native output giảm khả năng sinh sai cấu trúc; validation phía Spring AI phát hiện lỗi còn sót lại.

## 3. Xử lý kiểu dữ liệu sai

Lỗi kiểu xảy ra khi JSON có cú pháp đúng nhưng giá trị không tương thích với Java type hoặc JSON Schema.

| Kiểu mong đợi | Model có thể trả | Vấn đề |
|---|---|---|
| `Integer` | `"5"` | Chuỗi thay vì số nguyên |
| `Boolean` | `"yes"` | Chuỗi không phải boolean JSON |
| `List<String>` | `"urgent"` | Chuỗi thay vì mảng |
| `LocalDate` | `"next Monday"` | Giá trị không theo định dạng ngày đã quy định |
| `TicketStatus` | `"WAITING_FOR_AGENT"` | Enum không tồn tại |

Không nên tự động ép mọi giá trị về kiểu mong muốn. Ví dụ, chuyển chuỗi `"5"` thành số có thể tiện, nhưng việc ép kiểu rộng có thể che giấu lỗi dữ liệu và làm các giá trị mơ hồ được chấp nhận.

Nên làm theo thứ tự:

1. Mô tả kiểu và định dạng rõ trong schema.
2. Bật `validateSchema()` khi cần kiểm tra cấu trúc và thử tự sửa.
3. Dùng kiểu Java cụ thể, tránh `Object` nếu đã biết dữ liệu mong đợi.
4. Kiểm tra lại giá trị sau deserialize bằng Bean Validation.
5. Chỉ chuẩn hóa dữ liệu có quy tắc rõ ràng, ví dụ trim khoảng trắng hoặc chuẩn hóa mã theo định dạng đã thống nhất.

Với ngày giờ, nên yêu cầu ISO-8601 thay vì mô tả tự do như “ngày mai”. Với số, yêu cầu JSON number thay vì số được viết dưới dạng chuỗi.

## 4. Trường thiếu và trường optional

Trường thiếu và trường có giá trị `null` là hai tình huống khác nhau:

- **Thiếu trường:** JSON không chứa key đó.
- **Giá trị null:** JSON có key nhưng giá trị là `null`.
- **Giá trị rỗng:** key có chuỗi `""`, mảng `[]` hoặc đối tượng `{}`.

JSON Schema dùng `required` để quy định key có bắt buộc xuất hiện hay không. Quy định một trường optional không tự động có nghĩa mọi giá trị đều được chấp nhận; cho phép `null` là một yêu cầu riêng về kiểu dữ liệu.

### 4.1. Đánh dấu trường optional

Ví dụ `customerReference` có thể không xuất hiện trong kết quả:

```java
record TicketClassification(
    String summary,
    TicketStatus status,
    Integer priority,
    @JsonProperty(required = false) String customerReference
) { }
```

Spring AI JSON Schema generator hỗ trợ `@JsonProperty(required = false)` và `@Nullable` để mô tả trường optional. Kiểm tra schema được sinh ra trong test để chắc chắn trường đó không nằm trong danh sách `required`.

### 4.2. Cho phép hoặc từ chối null

Với kiểu tham chiếu như `String`, `Integer` hoặc enum, Java có thể giữ giá trị `null`. Kiểu primitive như `int` và `boolean` không biểu diễn được `null`; nếu cần phân biệt không có dữ liệu với giá trị `0` hoặc `false`, hãy dùng kiểu wrapper `Integer` và `Boolean`.

Ví dụ:

```java
record CustomerSignal(
    String customerName,
    Integer age,
    Boolean verified
) { }
```

Nếu `age` bị thiếu hoặc là `null`, ứng dụng có thể phân biệt với `age = 0`. Tuy nhiên, schema vẫn cần quy định rõ trường nào bắt buộc và kiểu nào chấp nhận null. Hãy kiểm tra schema thực tế và test cả JSON thiếu key lẫn JSON có key `null`.

Nếu trường bắt buộc không được null, dùng `@NotNull` trong Bean Validation. Nếu chuỗi phải có nội dung, dùng `@NotBlank`; `@NotNull` chỉ từ chối null và vẫn chấp nhận chuỗi rỗng.

### 4.3. Không tự gán giá trị mặc định thiếu căn cứ

Không nên thay mọi trường thiếu bằng `0`, `false`, `NEW` hoặc một ngày mặc định. Giá trị mặc định có thể biến dữ liệu chưa biết thành dữ liệu có vẻ hợp lệ.

Chỉ gán default khi nghiệp vụ định nghĩa rõ ý nghĩa của nó. Ví dụ, nếu `customerReference` là thông tin bổ sung, có thể để null. Nếu `priority` quyết định thứ tự xử lý, thiếu priority nên tạo lỗi validation hoặc đưa yêu cầu vào hàng đợi kiểm tra thủ công.

## 5. Xử lý giá trị null

Null có thể xuất hiện ở object gốc, trường lồng nhau, phần tử trong danh sách hoặc giá trị enum. Cần kiểm tra ở đúng cấp dữ liệu.

Ví dụ một response có cấu trúc lồng nhau:

```java
record Address(String city, String postalCode) { }

record CustomerProfile(
    String name,
    Address address
) { }
```

Ngay cả khi `CustomerProfile` được tạo thành công, `address` hoặc `address.city()` vẫn có thể null nếu schema cho phép. Trước khi sử dụng:

```java
if (profile.address() == null || profile.address().city() == null) {
    throw new InvalidStructuredOutputException(
        "Thiếu thông tin thành phố trong địa chỉ");
}
```

Với danh sách, cần xác định liệu danh sách null, danh sách rỗng và phần tử null có ý nghĩa khác nhau hay không. Nếu ứng dụng không chấp nhận phần tử null, kiểm tra từng phần tử trước khi xử lý.

Một nguyên tắc hữu ích là giữ nguyên sự khác biệt giữa:

- Không có dữ liệu: `null` hoặc trường bị lược bỏ.
- Có dữ liệu nhưng rỗng: `""`, `[]`.
- Có dữ liệu với giá trị hợp lệ: ví dụ `"Hà Nội"`, `["billing", "login"]`.

Chỉ chuẩn hóa các trạng thái này sau khi đã xác định ý nghĩa nghiệp vụ.

## 6. Enum không hợp lệ

Enum giới hạn dữ liệu vào một tập giá trị cố định. Ví dụ:

```java
enum TicketStatus {
    NEW,
    IN_PROGRESS,
    RESOLVED
}
```

Model có thể trả `"IN_PROGRESS"`, nhưng cũng có thể trả `"in progress"`, `"WAITING"`, `"DONE"` hoặc một nhãn tự tạo. Với field kiểu enum, giá trị không được Jackson nhận diện có thể làm quá trình deserialize thất bại.

### 6.1. Chế độ strict: từ chối enum không hợp lệ

Nếu enum ảnh hưởng tới trạng thái nghiệp vụ hoặc quyền thực hiện hành động, nên giữ kiểu enum trong DTO và từ chối giá trị không nằm trong tập hợp:

```java
enum TicketStatus { NEW, IN_PROGRESS, RESOLVED }

record TicketClassification(
    String summary,
    TicketStatus status
) { }
```

Schema có thể liệt kê các giá trị enum hợp lệ. Khi provider hỗ trợ structured output, gửi schema lên provider; sau đó bật `validateSchema()` để kiểm tra response. Nếu giá trị không hợp lệ vẫn lọt qua, converter sẽ báo lỗi deserialize thay vì tạo ra enum giả.

Nếu muốn model dùng alias khác tên hằng Java, hãy kiểm tra schema được sinh ra thay vì giả định annotation Jackson trên enum luôn được schema generator diễn giải giống hệt lúc deserialize. Với mapping phức tạp, DTO trung gian dùng `String` rồi chuẩn hóa tường minh thường dễ kiểm soát hơn.

Đây là lựa chọn phù hợp khi trạng thái phải chính xác, ví dụ quyết định workflow, quyền truy cập, thanh toán hoặc thay đổi dữ liệu.

### 6.2. Chế độ tolerant: nhận chuỗi rồi chuẩn hóa tường minh

Với nhãn phân loại không có tác động trực tiếp, ứng dụng có thể nhận chuỗi thô rồi ánh xạ sang enum domain. Cách này cho phép xử lý biến thể chữ hoa/thường hoặc alias đã định nghĩa:

```java
import java.util.Locale;

record RawTicketClassification(
    String summary,
    String status
) { }

enum TicketStatus { NEW, IN_PROGRESS, RESOLVED, UNKNOWN }

static TicketStatus normalizeStatus(String raw) {
    if (raw == null || raw.isBlank()) {
        return TicketStatus.UNKNOWN;
    }

    return switch (raw.trim().toUpperCase(Locale.ROOT)) {
        case "NEW", "OPEN" -> TicketStatus.NEW;
        case "IN_PROGRESS", "PROCESSING" -> TicketStatus.IN_PROGRESS;
        case "RESOLVED", "CLOSED" -> TicketStatus.RESOLVED;
        default -> TicketStatus.UNKNOWN;
    };
}
```

Các alias như `OPEN`, `PROCESSING` hoặc `CLOSED` chỉ được chấp nhận vì ứng dụng chủ động khai báo. Giá trị khác được ánh xạ thành `UNKNOWN` để có thể báo cáo hoặc chuyển kiểm tra thủ công.

Không nên âm thầm đổi một enum lạ thành trạng thái mặc định như `NEW`. `UNKNOWN` cũng không phải trạng thái có thể dùng để thực hiện mọi hành động; service cần xử lý rõ trường hợp này.

### 6.3. Khi nào dùng enum fallback của Jackson?

Jackson có cơ chế ánh xạ giá trị enum chưa biết về một hằng mặc định thông qua `@JsonEnumDefaultValue` cùng cấu hình `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE`. Cách này phù hợp với dữ liệu tolerant, nhưng cần kiểm soát `JsonMapper` mà converter thực sự sử dụng.

Nếu không chắc cấu hình mapper của Spring AI, cách dễ kiểm soát hơn là dùng một DTO trung gian với trường `String`, sau đó chuẩn hóa bằng hàm ứng dụng như ví dụ trên. Như vậy, giá trị lạ không bị biến mất trong bước deserialize.

## 7. Kết hợp JSON Schema với Jakarta Bean Validation

Schema kiểm tra cấu trúc JSON, kiểu dữ liệu, trường bắt buộc và các ràng buộc được biểu diễn trong schema. Bean Validation kiểm tra các ràng buộc trên Java object sau khi deserialize. Hai lớp này bổ sung cho nhau.

Ví dụ:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

record TicketClassification(
    @NotBlank @Size(max = 300) String summary,
    @NotNull TicketStatus status,
    @NotNull @Min(1) @Max(5) Integer priority,
    @JsonProperty(required = false) String customerReference
) { }
```

Thêm dependency `spring-boot-starter-validation` nếu dự án chưa có Jakarta Bean Validation implementation.

Sau khi Spring AI chuyển response thành object, chạy validator:

```java
import org.springframework.stereotype.Component;
import jakarta.validation.Validator;
import jakarta.validation.ConstraintViolation;
import java.util.Set;
import java.util.stream.Collectors;

@Component
public class TicketOutputValidator {

    private final Validator validator;

    public TicketOutputValidator(Validator validator) {
        this.validator = validator;
    }

    public void validate(TicketClassification value) {
        Set<ConstraintViolation<TicketClassification>> violations =
            validator.validate(value);

        if (!violations.isEmpty()) {
            String details = violations.stream()
                .map(v -> v.getPropertyPath() + ": " + v.getMessage())
                .collect(Collectors.joining("; "));

            throw new InvalidStructuredOutputException(details);
        }
    }
}
```

`InvalidStructuredOutputException` là exception nghiệp vụ của ứng dụng, ví dụ:

```java
public class InvalidStructuredOutputException extends RuntimeException {
    public InvalidStructuredOutputException(String message) {
        super(message);
    }
}
```

Các annotation `@NotBlank`, `@Min`, `@Max` và `@Size` là kiểm tra ở tầng Java sau khi object được tạo. Không nên mặc định rằng mọi annotation Bean Validation đều được chuyển thành JSON Schema constraint. Nếu cần một điều kiện phải được kiểm tra trước deserialize, hãy biểu diễn nó trong schema hoặc kiểm tra bổ sung sau đó.

## 8. Phân biệt schema validation và business validation

Một response có thể hoàn toàn hợp lệ về JSON Schema nhưng vẫn sai nghiệp vụ.

Ví dụ:

- `priority = 3` đúng kiểu integer và nằm trong khoảng 1–5, nhưng yêu cầu đó là sự cố nghiêm trọng cần priority 5 theo quy tắc nghiệp vụ đã biết.
- `status = RESOLVED` là enum hợp lệ, nhưng `resolvedAt` không có dữ liệu.
- `customerReference` là chuỗi hợp lệ nhưng thuộc khách hàng khác.
- `amount = 100` là số dương nhưng vượt hạn mức được phép.

Schema không thể tự xác minh quyền truy cập hoặc dữ liệu thật trong cơ sở dữ liệu. Service phải kiểm tra những điều kiện đó bằng nguồn dữ liệu đáng tin cậy.

Không dùng dữ liệu do model tự sinh để xác định danh tính, quyền hạn, chủ sở hữu hoặc trạng thái tài chính. Những dữ liệu này phải được lấy hoặc đối chiếu từ hệ thống có thẩm quyền.

## 9. Tự sửa lỗi với validateSchema()

Trong Spring AI 2.1.0, `validateSchema()` bật `StructuredOutputValidationAdvisor`. Khi response không khớp JSON Schema, Spring AI thêm thông báo lỗi validation vào prompt rồi gọi lại model. Mặc định có tối đa ba lần thử.

```java
TicketClassification result = chatClient.prompt()
    .user("Phân loại yêu cầu hỗ trợ sau: " + requestText)
    .call()
    .entity(TicketClassification.class, spec -> spec.validateSchema());
```

Có thể kết hợp với provider-native structured output:

```java
TicketClassification result = chatClient.prompt()
    .user("Phân loại yêu cầu hỗ trợ sau: " + requestText)
    .call()
    .entity(TicketClassification.class, spec -> spec
        .useProviderStructuredOutput()
        .validateSchema());
```

Lưu ý khi dùng cơ chế tự sửa:

- Retry mặc định tối đa ba lần, không phải retry vô hạn.
- Mỗi lần gọi lại tiêu thụ thêm thời gian và token; usage trả về tích lũy qua các lần validation.
- `validateSchema()` cần response hoàn chỉnh nên không dùng được với `.stream()`.
- Tool call và refusal/response bị safety filter không được xem là lỗi schema thông thường để retry.
- Schema validation không thay thế Bean Validation và business validation.

Nếu cần tùy chỉnh số lần thử hoặc schema, có thể đăng ký `StructuredOutputValidationAdvisor` riêng. Hãy giữ số lần thử nhỏ và có giới hạn thời gian/chi phí.

## 10. Xử lý JSON có prose hoặc Markdown fence

`BeanOutputConverter` mong đợi JSON có thể parse được. Nếu model trả lời kiểu:

````text
Đây là kết quả phân loại:
```json
{"summary":"Không đăng nhập được","status":"NEW","priority":2}
```
````

phần prose bên ngoài JSON có thể khiến converter mặc định thất bại. Spring AI cho phép dùng custom `StructuredOutputConverter<T>` để làm sạch phần bao quanh rồi ủy quyền parse cho `BeanOutputConverter`.

Một converter tùy chỉnh nên:

1. Chỉ loại bỏ một Markdown fence đúng định dạng nếu có.
2. Từ chối nội dung mơ hồ hoặc nhiều JSON object ngoài dự kiến.
3. Gọi converter chuẩn để parse và giữ quy tắc type mapping.
4. Delegate cả `getFormat()` và `getJsonSchema()` để vẫn dùng được provider-native output và schema validation.

Không nên dùng regex quá rộng để trích bất kỳ đoạn `{...}` nào trong prose. Cách đó có thể lấy nhầm JSON ví dụ hoặc dữ liệu không liên quan.

## 11. Xử lý lỗi tại service boundary

Tầng service nên phân biệt lỗi từ provider, lỗi parse và lỗi validation nghiệp vụ. Mỗi nhóm có cách phản hồi khác nhau:

| Lỗi | Hướng xử lý |
|---|---|
| Provider timeout/5xx/rate limit | Retry có giới hạn theo chính sách provider, hoặc trả lỗi dịch vụ tạm thời |
| JSON không parse được | Dùng schema validation/custom converter nếu phù hợp; nếu vẫn lỗi thì trả trạng thái không thể xử lý output |
| Sai kiểu/trường bắt buộc/enum | Yêu cầu model sửa qua `validateSchema()` hoặc từ chối kết quả |
| Bean Validation thất bại | Ghi nhận trường vi phạm, có thể yêu cầu sửa một lần có kiểm soát hoặc chuyển review |
| Business validation thất bại | Không thực hiện hành động; lấy dữ liệu chuẩn từ hệ thống và xử lý theo nghiệp vụ |
| Guardrail/refusal/safety filter | Áp dụng chính sách an toàn; không retry như lỗi parse thông thường |

Không nên bắt mọi exception rồi trả một object rỗng với các trường mặc định. Cách đó khiến client không thể phân biệt model trả dữ liệu hợp lệ với hệ thống đã che giấu lỗi.

Nếu cần retry bổ sung cho lỗi nghiệp vụ, hãy giới hạn số lần, chỉ gửi thông tin lỗi cần thiết, tránh đưa stack trace hoặc dữ liệu nhạy cảm vào prompt. Không retry các thao tác có side effect như thanh toán hoặc cập nhật hồ sơ nếu chưa bảo đảm tính idempotent.

## 12. Kiểm thử các trường hợp dữ liệu lỗi

Nên kiểm thử converter, schema, Bean Validation và domain mapper tách biệt. Một ma trận test tối thiểu:

| Dữ liệu đầu vào | Kết quả mong đợi |
|---|---|
| JSON hợp lệ, đủ trường | Deserialize và validate thành công |
| JSON sai cú pháp | Converter báo lỗi parse |
| `priority` là chuỗi thay vì số | Schema hoặc deserializer từ chối |
| Thiếu `status` bắt buộc | Schema validation thất bại |
| `customerReference` bị lược bỏ | Chấp nhận nếu trường được định nghĩa optional |
| `summary` là `null` | Bean Validation từ chối nếu có `@NotBlank` |
| `summary` là chuỗi rỗng | Bean Validation từ chối |
| `priority` ngoài khoảng 1–5 | Bean Validation từ chối |
| `status` là enum lạ | Schema/deserializer từ chối hoặc mapper tolerant chuyển thành `UNKNOWN` |
| Trạng thái hợp lệ nhưng mâu thuẫn dữ liệu DB | Business validation từ chối |

Ví dụ unit test cho Bean Validation:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import org.junit.jupiter.api.Test;

class TicketClassificationValidationTest {

    private final Validator validator =
        Validation.buildDefaultValidatorFactory().getValidator();

    @Test
    void acceptsValidClassification() {
        var value = new TicketClassification(
            "Không thể đăng nhập", TicketStatus.NEW, 3, null);

        assertTrue(validator.validate(value).isEmpty());
    }

    @Test
    void rejectsBlankSummaryAndOutOfRangePriority() {
        var value = new TicketClassification(
            " ", TicketStatus.NEW, 8, null);

        assertFalse(validator.validate(value).isEmpty());
    }
}
```

Test tích hợp với model nên kiểm tra khả năng chuyển đổi và hành vi retry, nhưng không nên yêu cầu model luôn trả một chuỗi cố định. Đầu ra có tính không tất định; hãy kiểm tra cấu trúc, giá trị hợp lệ và chính sách xử lý lỗi.

## 13. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `.entity()` ném lỗi parse | JSON sai cú pháp hoặc có prose/fence | Dùng prompt rõ hơn hoặc custom converter có quy tắc làm sạch hẹp |
| Field Java nhận null | Model bỏ trường hoặc trả JSON null | Kiểm tra required/nullable, dùng wrapper type và Bean Validation |
| Số bị trả thành chuỗi | Schema hoặc prompt chưa rõ, provider không ép kiểu | Yêu cầu JSON number và bật schema validation |
| Enum deserialize thất bại | Giá trị không nằm trong enum | Dùng enum strict hoặc raw String với normalization tường minh |
| Schema hợp lệ nhưng dữ liệu sai | Schema không biểu diễn quy tắc nghiệp vụ | Chạy Bean Validation và kiểm tra domain/DB |
| Retry không sửa được response | Model/provider không hỗ trợ hoặc lỗi không thuộc schema | Giới hạn retry, giữ lỗi gốc và chuyển sang nhánh fallback |
| Response bị từ chối bị coi là parse error | Refusal hoặc safety filter là trạng thái riêng | Kiểm tra finish reason/guardrail exception và áp dụng chính sách từ chối |
| Streaming không hoạt động cùng validateSchema | Validation cần toàn bộ response | Dùng `.call().entity(...)` cho typed output có schema validation |

## 14. Tự kiểm tra kiến thức

1. Phân biệt JSON parse error, schema validation error, Bean Validation error và business validation error.
2. Vì sao trường optional không đồng nghĩa trường đó chấp nhận `null`?
3. Khi nào nên dùng `Integer` thay cho `int` trong DTO nhận từ model?
4. `validateSchema()` hoạt động như thế nào và giới hạn retry mặc định là bao nhiêu?
5. `useProviderStructuredOutput()` khác gì với validation sau khi nhận response?
6. Vì sao enum strict phù hợp với workflow, còn raw String có thể phù hợp với nhãn phân loại ít rủi ro?
7. Vì sao Bean Validation vẫn cần thiết dù đã dùng JSON Schema?
8. Những trường hợp nào không nên retry như lỗi schema?

## Kết luận

Để xử lý structured output đáng tin cậy, hãy tách việc parse JSON, kiểm tra JSON Schema, kiểm tra ràng buộc Java và xác minh quy tắc nghiệp vụ thành các bước rõ ràng. Dùng provider-native structured output và `validateSchema()` để giảm lỗi cấu trúc; dùng kiểu wrapper, annotation optional và Bean Validation để kiểm soát trường thiếu/null; dùng enum strict hoặc normalization tường minh cho giá trị enum; cuối cùng chỉ sử dụng dữ liệu sau khi service xác minh các điều kiện nghiệp vụ. Khi vẫn thất bại, trả trạng thái lỗi có kiểm soát thay vì âm thầm tạo dữ liệu mặc định.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output.html)
- [Spring AI 2.1.0 – Schema Validation & Self-Correction](https://docs.spring.io/spring-ai/reference/api/structured-output/validation.html)
- [Spring AI 2.1.0 – Output Converters](https://docs.spring.io/spring-ai/reference/api/structured-output/converters.html)
- [Spring AI – Provider-Native Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output/native.html)
- [Spring AI – JSON Schema Generator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/util/json/schema/JsonSchemaGenerator.html)
- [Jakarta Bean Validation](https://beanvalidation.org/)
