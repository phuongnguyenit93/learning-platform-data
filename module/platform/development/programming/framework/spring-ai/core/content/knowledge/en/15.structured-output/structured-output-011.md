# Kiểm tra schema và ràng buộc nghiệp vụ sau chuyển đổi

Trong module **SPRING_AI_CORE**, Spring AI cho phép ứng dụng Spring Boot yêu cầu mô hình trả kết quả theo cấu trúc và chuyển kết quả đó thành kiểu Java thông qua `ChatClient`, `ChatModel` và các output converter. Ví dụ, một trợ lý phân loại yêu cầu hỗ trợ có thể trả về `TicketClassification` thay vì một đoạn văn bản tự do.

Tuy nhiên, chuyển đổi thành công chỉ cho biết nội dung có thể được ánh xạ sang kiểu dữ liệu mong muốn. Nó không chứng minh giá trị là hợp lệ theo nghiệp vụ, nguồn tham chiếu có thật, dữ liệu còn hiệu lực hay người dùng có quyền thực hiện hành động tiếp theo. Ứng dụng phải kiểm tra schema, ràng buộc trường, quan hệ giữa các trường và quy tắc nghiệp vụ sau khi nhận kết quả.

Sau bài học, người học có thể:

- Phân biệt chuyển đổi structured output với xác thực dữ liệu.
- Kiểm tra trường bắt buộc, kiểu dữ liệu, miền giá trị và giới hạn độ dài.
- Sử dụng Jakarta Bean Validation để kiểm tra DTO sau chuyển đổi.
- Bổ sung kiểm tra nghiệp vụ, tham chiếu nguồn và trạng thái dữ liệu hiện hành.
- Xử lý đầu ra không hợp lệ mà không tự động thực thi hành động nguy hiểm.
- Kiểm thử validator và quan sát lỗi structured output trong ứng dụng Spring Boot.

## 1. Chuyển đổi thành công không có nghĩa dữ liệu hợp lệ

Giả sử ứng dụng yêu cầu mô hình phân loại một yêu cầu hỗ trợ thành đối tượng Java:

```java
public record TicketClassification(
    String category,
    String priority,
    String summary,
    List<String> evidenceIds,
    boolean requiresHumanReview
) {}
```

Mô hình có thể trả về JSON đúng cú pháp và converter có thể tạo được đối tượng `TicketClassification`. Nhưng các giá trị vẫn có thể sai:

- `category` là một nhãn không được ứng dụng hỗ trợ.
- `priority` nằm ngoài tập mức ưu tiên cho phép.
- `summary` rỗng hoặc dài vượt giới hạn giao diện.
- `evidenceIds` chứa mã tài liệu không tồn tại hoặc không được truy xuất trong request.
- `requiresHumanReview` là `false` dù loại yêu cầu bắt buộc phải có nhân viên xem xét.

Vì vậy, cần tách ít nhất ba giai đoạn:

1. **Chuyển đổi:** đọc nội dung đầu ra và ánh xạ sang kiểu Java.
2. **Xác thực dữ liệu:** kiểm tra kiểu, trường bắt buộc, định dạng, kích thước và miền giá trị.
3. **Kiểm tra nghiệp vụ:** kiểm tra quan hệ giữa các trường, quyền truy cập, tham chiếu, trạng thái hiện tại và điều kiện được phép thực hiện hành động.

```mermaid
flowchart TD
    A[ChatResponse / structured output] --> B[Convert to Java DTO]
    B --> C{Conversion succeeded?}
    C -->|No| X[Reject / handle conversion error]
    C -->|Yes| D[Bean Validation]
    D --> E{Fields and schema valid?}
    E -->|No| Y[Reject invalid DTO]
    E -->|Yes| F[Business validation]
    F --> G{Business rules pass?}
    G -->|No| Z[Reject / ask for review]
    G -->|Yes| H[Backend authorization and fresh-state check]
    H --> I[Use result within approved workflow]
```

Mỗi giai đoạn có mục đích riêng. Không bỏ qua xác thực chỉ vì provider hỗ trợ JSON Schema hoặc chế độ structured output nghiêm ngặt.

## 2. Schema kiểm soát hình dạng dữ liệu

Schema mô tả cấu trúc mà đầu ra cần tuân theo, chẳng hạn:

- Tên trường và kiểu dữ liệu.
- Trường bắt buộc hoặc có thể vắng mặt.
- Enum hoặc tập giá trị được phép.
- Kiểu phần tử của mảng và cấu trúc lồng nhau.
- Một số giới hạn định dạng hoặc kích thước nếu schema/provider hỗ trợ.

Structured output của provider có thể dùng JSON Schema hoặc cơ chế tương tự để ràng buộc định dạng sinh. Spring AI cũng có thể dùng converter để hướng dẫn mô hình và chuyển kết quả thành kiểu Java. Khả năng hỗ trợ schema, các từ khóa được chấp nhận và mức độ cưỡng chế khác nhau theo model/provider.

Schema giúp giảm lỗi hình dạng, nhưng không thể tự xác minh mọi quy tắc nghiệp vụ. Ví dụ, schema có thể yêu cầu `evidenceIds` là mảng chuỗi, nhưng không biết một ID có thuộc tập tài liệu mà backend vừa truy xuất cho người dùng này hay không. Điều đó cần được kiểm tra bằng dữ liệu của ứng dụng.

## 3. Thiết kế DTO với Jakarta Bean Validation

Hãy biểu diễn những ràng buộc thuộc về bản thân dữ liệu ngay trong DTO. Spring Boot hỗ trợ Jakarta Bean Validation khi dự án thêm dependency validation tương ứng.

Ví dụ với các enum và record:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import java.util.List;

enum TicketCategory {
    GENERAL,
    TECHNICAL,
    BILLING_DISPUTE,
    SECURITY_INCIDENT
}

enum TicketPriority {
    LOW,
    NORMAL,
    HIGH,
    URGENT
}

record TicketClassification(
    @NotNull TicketCategory category,
    @NotNull TicketPriority priority,
    @NotBlank @Size(max = 500) String summary,
    @NotNull @Size(max = 5) List<@NotBlank String> evidenceIds,
    @NotNull Boolean requiresHumanReview
) {}
```

Các annotation có ý nghĩa:

| Ràng buộc | Ý nghĩa |
|---|---|
| `@NotNull` | Giá trị phải tồn tại. |
| `@NotBlank` | Chuỗi phải có ít nhất một ký tự không phải khoảng trắng. |
| `@Size(max = 500)` | Chuỗi không được dài hơn 500 ký tự. |
| `@Size(max = 5)` | Danh sách có tối đa năm phần tử. |
| `List<@NotBlank String>` | Mỗi phần tử trong danh sách phải là chuỗi không rỗng/không chỉ có khoảng trắng. |

Ở đây `requiresHumanReview` dùng `Boolean` thay vì `boolean`. Nếu mô hình bỏ sót trường, converter có thể để giá trị tham chiếu là `null`; `@NotNull` giúp phát hiện thiếu dữ liệu. Với kiểu nguyên thủy `boolean`, giá trị mặc định `false` có thể làm ứng dụng không phân biệt được trường bị thiếu với lựa chọn `false` có chủ đích.

Enum giới hạn `category` và `priority` vào tập giá trị đã khai báo. Nếu đầu ra chứa một giá trị enum không nhận diện được, quá trình chuyển đổi có thể thất bại trước khi Bean Validation chạy. Ứng dụng cần xử lý cả lỗi chuyển đổi lẫn lỗi validation.

Dependency Maven cho Bean Validation trong Spring Boot:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

Với Gradle, dùng dependency `implementation("org.springframework.boot:spring-boot-starter-validation")` theo cách quản lý dependency của dự án. Khi starter đã được thêm, Spring Boot có thể cung cấp bean `jakarta.validation.Validator` để inject vào service.

## 4. Chuyển structured output thành DTO

Với `ChatClient`, có thể yêu cầu chuyển kết quả sang kiểu Java bằng `.entity(...)`:

```java
import org.springframework.ai.chat.client.ChatClient;

TicketClassification candidate = chatClient.prompt()
    .user(user -> user.text("""
        Phân loại yêu cầu hỗ trợ dưới đây.
        Chọn category và priority trong các enum đã định nghĩa.
        Chỉ dùng evidence ID nằm trong danh sách được cung cấp.
        Không tự đặt requiresHumanReview thành false nếu chưa đủ căn cứ.

        Danh sách evidence ID hợp lệ: {allowedEvidenceIds}
        Nội dung yêu cầu: {ticketText}
        """)
        .param("allowedEvidenceIds", allowedEvidenceIds)
        .param("ticketText", ticketText))
    .call()
    .entity(TicketClassification.class);
```

Ví dụ minh họa điểm chuyển đổi sang DTO. `allowedEvidenceIds` phải được tạo ở backend từ những tài liệu đã truy xuất và kiểm tra quyền; không lấy danh sách ID do người dùng tự khai báo làm nguồn đáng tin cậy. Trong một số phiên bản hoặc provider, cách khai báo schema/structured output có thể cần cấu hình converter hay response format riêng.

Sau `.entity(TicketClassification.class)`, hãy xem `candidate` là dữ liệu chưa được xác thực. Không lưu trực tiếp vào cơ sở dữ liệu, không cập nhật trạng thái ticket và không kích hoạt quy trình hoàn tiền chỉ vì converter trả về một đối tượng.

## 5. Chạy Bean Validation sau chuyển đổi

Việc đặt annotation trên DTO chưa tự động có nghĩa mọi lời gọi `.entity(...)` đều chạy validation. Hãy gọi `Validator.validate(...)` một cách tường minh ở ranh giới nhận dữ liệu từ mô hình:

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;

import java.util.Set;
import java.util.stream.Collectors;

public TicketClassification validateFields(
        TicketClassification candidate,
        Validator validator) {

    if (candidate == null) {
        throw new InvalidAiOutputException("Model không trả về dữ liệu phân loại");
    }

    Set<ConstraintViolation<TicketClassification>> violations =
        validator.validate(candidate);

    if (!violations.isEmpty()) {
        String details = violations.stream()
            .map(v -> v.getPropertyPath() + ": " + v.getMessage())
            .collect(Collectors.joining("; "));
        throw new InvalidAiOutputException(
            "Structured output không đạt kiểm tra trường: " + details
        );
    }

    return candidate;
}
```

`InvalidAiOutputException` là exception do ứng dụng định nghĩa. Khi ghi log, nên lưu tên trường và mã lỗi validation cần thiết; tránh ghi toàn bộ nội dung ticket hoặc dữ liệu cá nhân vào thông báo lỗi. Có thể chuyển lỗi validation thành mã lỗi nội bộ để dashboard thống kê mà không lộ dữ liệu đầu vào.

Nếu DTO có object lồng nhau, đặt `@Valid` trên trường chứa object để Bean Validation tiếp tục kiểm tra các ràng buộc bên trong. Ví dụ, `record CustomerContact(@NotBlank String email) {}` và `record TicketResult(@Valid @NotNull CustomerContact contact) {}`. Với dữ liệu lồng nhau, cần kiểm tra cả trường hợp object hoặc danh sách bị thiếu.

## 6. Kiểm tra ràng buộc nghiệp vụ

Bean Validation phù hợp với các ràng buộc cục bộ như bắt buộc, độ dài và định dạng. Quy tắc phụ thuộc nhiều trường hoặc dữ liệu bên ngoài nên được kiểm tra trong service/domain layer.

Với ví dụ phân loại ticket, giả sử nghiệp vụ quy định:

- `BILLING_DISPUTE` và `SECURITY_INCIDENT` luôn cần nhân viên xem xét.
- Mọi `evidenceId` phải thuộc tập tài liệu backend đã truy xuất cho request.
- Không được dùng nhãn phân loại để tự thay đổi trạng thái hoặc quyền của ticket.

Có thể triển khai:

```java
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;
import java.util.Set;

void validateBusinessRules(
        TicketClassification candidate,
        Set<String> allowedEvidenceIds) {

    List<String> errors = new ArrayList<>();

    boolean highRiskCategory = EnumSet.of(
        TicketCategory.BILLING_DISPUTE,
        TicketCategory.SECURITY_INCIDENT
    ).contains(candidate.category());

    if (highRiskCategory && !Boolean.TRUE.equals(candidate.requiresHumanReview())) {
        errors.add("Loại ticket này bắt buộc cần nhân viên xem xét");
    }

    if (!allowedEvidenceIds.containsAll(candidate.evidenceIds())) {
        errors.add("Có evidence ID không thuộc tập nguồn được phép");
    }

    if (!errors.isEmpty()) {
        throw new InvalidAiOutputException(String.join("; ", errors));
    }
}
```

Phương thức này giả định Bean Validation đã chạy thành công, vì vậy `category` và `evidenceIds` không còn `null`. Trong service hoàn chỉnh, gọi kiểm tra trường trước rồi mới gọi `validateBusinessRules(...)`.

Quy tắc nghiệp vụ nên dựa trên chính sách và trạng thái hiện tại của ứng dụng. Nếu yêu cầu thuộc nhóm bảo mật, backend vẫn phải xác định quyền truy cập và chuyển nhân viên xử lý; không giao quyền quyết định cho cờ do mô hình sinh. Tương tự, nếu đầu ra có mã nguồn, cần kiểm tra ID có tồn tại, có hiệu lực và người dùng hiện tại được phép tham chiếu hay không.

## 7. Kiểm tra trạng thái hiện hành và quyền trước hành động

Một DTO có thể vượt qua schema và quy tắc nghiệp vụ nhưng vẫn không đủ điều kiện để thực hiện hành động. Ví dụ, mô hình phân loại ticket thành `GENERAL`, nhưng ticket đã đóng; hoặc kết quả chứa `evidenceId` hợp lệ trong hệ thống nhưng người dùng không có quyền xem tài liệu đó.

Trước khi ghi dữ liệu hoặc thực hiện hành động, backend cần kiểm tra:

- Người dùng hiện tại có quyền trên ticket và tài nguyên liên quan không?
- Ticket/đơn hàng còn ở trạng thái cho phép thao tác không?
- Dữ liệu nguồn có còn hiệu lực tại thời điểm xử lý không?
- Hành động có cần nhân viên hoặc cấp quản lý phê duyệt không?
- Request có bị xử lý lặp do retry hoặc gửi lại hay không?

Các kiểm tra này phải dùng dữ liệu hệ thống hiện hành và quy tắc xác định. Không dùng nội dung do mô hình sinh làm căn cứ duy nhất cho quyền truy cập, trạng thái hoặc phê duyệt.

## 8. Tổ chức luồng validation trong service

Có thể gom các bước vào một service chuyên xử lý kết quả AI:

```java
import jakarta.validation.Validator;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

import java.util.Set;

@Service
public class TicketClassificationService {

    private final ChatClient chatClient;
    private final Validator validator;

    public TicketClassificationService(
            ChatClient chatClient,
            Validator validator) {
        this.chatClient = chatClient;
        this.validator = validator;
    }

    public TicketClassification classify(
            String ticketText,
            Set<String> allowedEvidenceIds) {

        TicketClassification candidate = chatClient.prompt()
            .user(user -> user.text("""
                Phân loại yêu cầu hỗ trợ thành TicketClassification.
                Chỉ dùng evidence ID trong danh sách sau: {ids}
                Yêu cầu: {ticket}
                """)
                .param("ids", String.join(", ", allowedEvidenceIds))
                .param("ticket", ticketText))
            .call()
            .entity(TicketClassification.class);

        validateFields(candidate, validator);
        validateBusinessRules(candidate, allowedEvidenceIds);
        return candidate;
    }
}
```

Đây là ví dụ tổ chức luồng; các enum, record, hàm validation và exception được khai báo như những phần trước. Trong ứng dụng thực tế, `allowedEvidenceIds` phải được tạo ở backend sau khi xác thực quyền và truy xuất tài liệu. Service chỉ trả DTO sau khi hai lớp validation đã thành công; tầng nghiệp vụ tiếp theo vẫn phải kiểm tra trạng thái và quyền trước khi thực hiện side effect.

Nếu ứng dụng dùng nhiều `ChatClient`, hãy inject client theo chức năng bằng `@Qualifier`. Không để controller tự chọn client hoặc tự bỏ qua validator.

## 9. Phân biệt lỗi chuyển đổi, lỗi validation và lỗi nghiệp vụ

Ba nhóm lỗi cần được phân loại riêng để xử lý và quan sát đúng:

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Lỗi chuyển đổi/schema | JSON sai cú pháp, enum không nhận diện, thiếu cấu trúc mà converter yêu cầu. | Ghi nhận lỗi parse/conversion; có thể yêu cầu tạo lại một lần nếu tác vụ cho phép. |
| Lỗi Bean Validation | Summary rỗng, danh sách quá dài, trường bắt buộc bị thiếu. | Từ chối DTO; ghi mã trường vi phạm và không chuyển sang nghiệp vụ. |
| Lỗi nghiệp vụ | Ticket bảo mật không yêu cầu review, evidence ID ngoài tập được phép. | Từ chối hoặc chuyển xem xét; không tự sửa giá trị để ép qua quy tắc. |
| Lỗi quyền/trạng thái | Người dùng không có quyền, ticket đã đóng, nguồn đã hết hiệu lực. | Backend chặn hành động và trả trạng thái nghiệp vụ phù hợp. |

Không nên bắt mọi exception rồi trả một object rỗng hoặc một DTO mặc định. Làm như vậy có thể biến lỗi thành dữ liệu có vẻ hợp lệ và khiến các bước sau xử lý sai. Hãy giữ nguyên nhóm lỗi trong nội bộ, trả thông báo an toàn và dễ hiểu ở API bên ngoài.

## 10. Có nên yêu cầu mô hình sửa đầu ra không hợp lệ?

Với lỗi định dạng hoặc thiếu trường, ứng dụng có thể cân nhắc một lần gọi sửa có giới hạn, cung cấp thông báo lỗi cấu trúc đã loại bỏ dữ liệu nhạy cảm. Ví dụ: yêu cầu mô hình trả lại JSON với `priority` thuộc enum được cho phép. Nhưng cần lưu ý:

- Một lần sinh lại có thể tạo ra kết quả khác và vẫn có thể sai.
- Không dùng retry để thay thế quy tắc nghiệp vụ hoặc quyền backend.
- Không yêu cầu mô hình “sửa” bằng cách thay đổi dữ kiện thực tế hoặc tự bịa evidence.
- Giới hạn số lần retry để tránh vòng lặp và chi phí không kiểm soát.
- Chạy lại toàn bộ validation sau mỗi lần chuyển đổi.

Với lỗi nghiệp vụ như evidence ID không thuộc tập nguồn hoặc yêu cầu nhạy cảm cần review, thường nên từ chối hoặc chuyển người có thẩm quyền xử lý thay vì yêu cầu mô hình thử giá trị khác. Không bao giờ tự động thực hiện hành động có tác động chỉ vì lần sinh lại vượt qua schema.

## 11. Kiểm thử schema và ràng buộc nghiệp vụ

Nên kiểm thử độc lập từng lớp để biết chính xác lỗi nằm ở đâu:

| Loại kiểm thử | Trường hợp cần bao phủ |
|---|---|
| Kiểm thử chuyển đổi | JSON hợp lệ, JSON sai cú pháp, enum không nhận diện, trường thiếu hoặc kiểu không tương thích. |
| Kiểm thử Bean Validation | Chuỗi rỗng, quá dài, trường `null`, danh sách quá nhiều phần tử hoặc có phần tử trắng. |
| Kiểm thử nghiệp vụ | Nhóm rủi ro cao thiếu cờ review, evidence ID không được phép, các trường có quan hệ mâu thuẫn. |
| Kiểm thử quyền và trạng thái | Tài nguyên thuộc người dùng khác, ticket đã đóng, nguồn hết hiệu lực. |
| Kiểm thử tích hợp model | Provider có trả đúng kiểu, converter có ánh xạ được và lỗi được phân loại đúng. |

Unit test cho validation nên dùng DTO dựng sẵn, không cần gọi model thật. Ví dụ:

```java
import static org.assertj.core.api.Assertions.assertThat;

import jakarta.validation.Validation;
import jakarta.validation.Validator;
import org.junit.jupiter.api.Test;

import java.util.List;

class TicketClassificationValidationTest {

    private final Validator validator = Validation
        .buildDefaultValidatorFactory()
        .getValidator();

    @Test
    void rejectsBlankSummary() {
        TicketClassification candidate = new TicketClassification(
            TicketCategory.GENERAL,
            TicketPriority.NORMAL,
            "   ",
            List.of("DOC-1"),
            false
        );

        assertThat(validator.validate(candidate)).isNotEmpty();
    }
}
```

Trong test suite đầy đủ, nên đóng `ValidatorFactory` sau khi hoàn tất hoặc inject `Validator` do Spring quản lý. Bổ sung test cho trường thiếu, danh sách có ID lạ, category bắt buộc review và lỗi chuyển đổi enum. Với model thật, dùng bộ đánh giá riêng và không kiểm thử bằng cách đòi hỏi một chuỗi đầu ra duy nhất.

## 12. Quan sát lỗi mà không làm lộ dữ liệu

Để theo dõi chất lượng structured output, có thể ghi nhận:

- Provider/model và phiên bản prompt.
- Correlation ID hoặc request ID.
- Trạng thái chuyển đổi: success/failure.
- Số lượng lỗi Bean Validation theo loại trường.
- Số lượng lỗi nghiệp vụ theo mã quy tắc.
- Trạng thái được chuyển sang review hoặc từ chối.
- Thời gian gọi model và thời gian validation.

Không ghi toàn bộ prompt, ticket text, dữ liệu khách hàng hoặc JSON thô vào log phổ thông. Dùng mã lỗi ổn định và metadata tối thiểu; nếu cần lưu mẫu để đánh giá, phải che dữ liệu nhạy cảm, giới hạn quyền truy cập và thời hạn lưu trữ. Metric tag nên có số lượng giá trị hữu hạn; không dùng ID người dùng hoặc nội dung văn bản làm tag.

## 13. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `.entity(...)` trả DTO nhưng dữ liệu sai | Chuyển đổi không chạy Bean Validation hoặc không có kiểm tra nghiệp vụ. | Gọi `Validator.validate(...)` rồi chạy domain validation. |
| Trường thiếu trở thành `false` | DTO dùng primitive boolean và giá trị mặc định che mất trường bị thiếu. | Dùng `Boolean` cùng `@NotNull` khi cần phân biệt thiếu với false. |
| Enum không ánh xạ được | Model trả nhãn ngoài tập enum. | Bắt lỗi conversion, kiểm soát enum trong schema và không tự chọn giá trị thay thế. |
| ID nguồn không tồn tại | Chỉ kiểm tra kiểu chuỗi mà không kiểm tra tập ID backend truy xuất. | Kiểm tra membership và quyền truy cập bằng dữ liệu phía server. |
| Validation annotation không chạy | Chỉ khai báo annotation nhưng không gọi validator tại luồng xử lý. | Inject `Validator` và gọi tường minh sau chuyển đổi. |
| Kết quả hợp lệ nhưng thao tác bị từ chối | Trạng thái nghiệp vụ hoặc quyền đã thay đổi. | Kiểm tra lại trạng thái và quyền ngay trước side effect. |
| Retry tạo vòng lặp | Không giới hạn lần sinh lại hoặc không phân loại lỗi. | Giới hạn retry và chỉ cân nhắc với lỗi chuyển đổi có thể khắc phục. |

## 14. Checklist trước khi sử dụng structured output

- [ ] DTO phản ánh rõ kiểu dữ liệu và các trường bắt buộc.
- [ ] Enum và giới hạn kích thước được định nghĩa theo nghiệp vụ.
- [ ] Trường có thể bị thiếu dùng kiểu cho phép phát hiện `null` khi cần.
- [ ] Ứng dụng phân biệt lỗi chuyển đổi với lỗi validation.
- [ ] Bean Validation được chạy tường minh sau khi chuyển đổi.
- [ ] Quy tắc nhiều trường và quy tắc phụ thuộc dữ liệu bên ngoài được kiểm tra ở domain/service layer.
- [ ] ID tham chiếu được kiểm tra tồn tại, hiệu lực và quyền truy cập.
- [ ] Backend kiểm tra trạng thái hiện hành và quyền trước mọi side effect.
- [ ] Retry có giới hạn và mọi kết quả sinh lại đều được xác thực từ đầu.
- [ ] Log/metric không làm lộ prompt, dữ liệu cá nhân hoặc JSON nhạy cảm.
- [ ] Unit test bao phủ dữ liệu hợp lệ, thiếu trường, sai enum và vi phạm nghiệp vụ.

Structured output giúp ứng dụng Spring AI nhận dữ liệu có hình dạng rõ ràng để xử lý tiếp. Để sử dụng an toàn, hãy xem đối tượng sau chuyển đổi là dữ liệu ứng viên: kiểm tra schema và trường bằng Bean Validation, kiểm tra quy tắc nghiệp vụ bằng logic của ứng dụng, rồi xác thực quyền và trạng thái hiện hành trước khi lưu hoặc thực hiện hành động.
