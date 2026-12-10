# Biểu diễn nhiều lỗi đầu vào và quyết định dừng sớm theo trải nghiệm sử dụng

## 1. Chọn cách phản hồi lỗi theo ngữ cảnh

Một học viên tạo kế hoạch học tập với mục tiêu mỗi tuần, ngày bắt đầu, ngày kết thúc và ghi chú. Nếu mục tiêu không phải số, hai ngày sai định dạng và ghi chú quá dài, API có thể dừng ở lỗi đầu tiên. Người dùng sửa rồi gửi lại mới thấy lỗi tiếp theo. Với form nhiều trường độc lập, cách này tạo nhiều vòng lặp không cần thiết.

Ngược lại, cố thu thập mọi lỗi trong mọi tình huống cũng không đúng. JSON sai cấu trúc, người gọi chưa được xác thực, thiếu quyền truy cập, hoặc một bước phụ thuộc thất bại có thể khiến kiểm tra tiếp theo vô nghĩa, tốn tài nguyên hay tiết lộ dữ liệu.

Ba chiến lược thường dùng:

- **Fail fast:** dừng ở lỗi đầu tiên có ý nghĩa khi không thể hoặc không nên tiếp tục.
- **Collect errors:** thu thập nhiều lỗi độc lập để người dùng sửa trong một lần.
- **Hybrid:** chia luồng thành giai đoạn; gom lỗi trong một giai đoạn an toàn, nhưng dừng trước giai đoạn phụ thuộc nếu điều kiện chưa đạt.

**Nguyên tắc:** Gom lỗi khi các kiểm tra độc lập, rẻ và an toàn. Dừng khi bước sau cần kết quả hợp lệ từ bước trước, khi tiếp tục không an toàn, hoặc khi không còn giá trị cho người dùng.

## 2. Ma trận quyết định

| Ngữ cảnh | Chiến lược | Lý do |
| --- | --- | --- |
| Form có nhiều trường độc lập | Collect errors | Người dùng sửa nhiều trường cùng lúc |
| Import nhiều dòng | Collect có giới hạn | Báo lỗi theo dòng mà không tạo response vô hạn |
| JSON không parse được | Fail fast | Không có cấu trúc đáng tin để kiểm tra tiếp |
| Thiếu danh tính hoặc quyền | Fail fast | Không chạy use case hoặc tiết lộ lỗi của tài nguyên |
| Kiểm tra ngày kết thúc dựa vào ngày bắt đầu | Chỉ chạy khi cả hai ngày parse thành công | Tránh lỗi dây chuyền |
| Dịch vụ bắt buộc timeout | Fail fast ở bước phụ thuộc | Không thể suy luận các điều kiện cần kết quả đó |
| Nhiều quy tắc nghiệp vụ độc lập | Collect errors | Có thể đưa danh sách điều kiện chưa đạt |
| Ghi database hoặc phát side effect | Dừng nếu validation thất bại | Tránh trạng thái một phần |

Trước khi chọn chiến lược, hãy hỏi:

1. Các kiểm tra có độc lập không?
2. Chạy tiếp có an toàn và được phép không?
3. Danh sách lỗi có giúp caller hành động không?
4. Chi phí và số lỗi có giới hạn không?

## 3. Đặt validation theo boundary

```mermaid
flowchart TD
    A["HTTP request / UI input"] --> B["Parse giao thức"]
    B --> C{"Cấu trúc hợp lệ?"}
    C -- "Không" --> E["400: lỗi cú pháp"]
    C -- "Có" --> F["Authentication / authorization"]
    F --> G{"Được phép?"}
    G -- "Không" --> H["401 / 403"]
    G -- "Có" --> I["Application validation"]
    I --> J{"Các điều kiện đạt?"}
    J -- "Không" --> K["Validation result: nhiều issue"]
    J -- "Có" --> L["Domain operation / persistence"]
    L --> M{"Commit thành công?"}
    M -- "Không" --> N["Conflict / infrastructure error"]
    M -- "Có" --> O["Presenter / response"]
```

### 3.1. Transport validation

HTTP adapter kiểm tra JSON có parse được không, trường có mặt và có kiểu dữ liệu đúng không, query parameter có chuyển được sang số/ngày/enum không, body hoặc file upload có vượt giới hạn không.

JSON sai cú pháp thường không thể trả lỗi theo từng field vì parser không tạo được object có cấu trúc. Adapter trả lỗi giao thức và dừng.

Spring Bean Validation có thể dùng trên DTO HTTP. Giữ annotation và kiểu lỗi framework trong adapter; không để use case phụ thuộc BindingResult, ConstraintViolation hoặc exception của Spring.

### 3.2. Application validation

Application kiểm tra điều kiện cần để thực hiện use case: người gọi có quyền tạo kế hoạch cho học viên, mục tiêu tuần trong phạm vi sản phẩm, khoảng ngày hợp lệ và trạng thái hiện tại có cho phép thao tác không.

Các quy tắc độc lập có thể trả nhiều issue. Tuy nhiên, phải xác thực và kiểm tra quyền trước khi trả lỗi có thể tiết lộ thông tin của một đối tượng mà caller không được phép truy cập.

### 3.3. Domain invariants

Domain không nên giả định mọi caller đã chạy qua HTTP validator. Entity/value object phải bảo vệ invariant cốt lõi khi tạo hoặc thay đổi. Adapter validation cải thiện phản hồi; application điều phối use case; domain bảo vệ trạng thái hợp lệ. Một lớp không thay thế được trách nhiệm của hai lớp còn lại.

## 4. Biểu diễn lỗi bằng dữ liệu ổn định

Một validation issue nên có:

- code: mã ổn định để máy/client xử lý.
- fieldPath: vị trí như startDate hoặc items[2].email.
- messageKey: khóa để presenter/UI chọn ngôn ngữ.
- parameters: tham số an toàn để hiển thị, ví dụ giới hạn tối đa.

Không đưa giá trị nhạy cảm bị từ chối vào response hoặc log. Không phản hồi lại mật khẩu, token hay dữ liệu cá nhân đầy đủ chỉ để chỉ ra lỗi.

### 4.1. ValidationIssue

```java
// application/validation/ValidationIssue.java
package vn.edu.learning.validation;

import java.util.Map;

public record ValidationIssue(
        String code,
        String fieldPath,
        String messageKey,
        Map<String, String> parameters) {
    public ValidationIssue {
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("code is required");
        }
        fieldPath = fieldPath == null ? "" : fieldPath;
        if (messageKey == null || messageKey.isBlank()) {
            throw new IllegalArgumentException("messageKey is required");
        }
        parameters = parameters == null ? Map.of() : Map.copyOf(parameters);
    }
}
```

Field path rỗng có thể dùng cho lỗi cấp biểu mẫu. Message key giữ thông điệp độc lập ngôn ngữ; presenter chuyển thành tiếng Việt hoặc ngôn ngữ phù hợp.

### 4.2. ValidationResult

```java
// application/validation/ValidationResult.java
package vn.edu.learning.validation;

import java.util.List;
import java.util.Optional;

public record ValidationResult<T>(
        Optional<T> value,
        List<ValidationIssue> issues) {
    public ValidationResult {
        value = value == null ? Optional.empty() : value;
        issues = issues == null ? List.of() : List.copyOf(issues);
        if (value.isPresent() && !issues.isEmpty()) {
            throw new IllegalArgumentException(
                    "A valid result cannot contain issues");
        }
        if (value.isEmpty() && issues.isEmpty()) {
            throw new IllegalArgumentException(
                    "An invalid result must contain an issue");
        }
    }

    public static <T> ValidationResult<T> valid(T value) {
        return new ValidationResult<>(Optional.of(value), List.of());
    }

    public static <T> ValidationResult<T> invalid(
            List<ValidationIssue> issues) {
        return new ValidationResult<>(Optional.empty(), issues);
    }
}
```

Kiểu này chỉ cho phép hai trạng thái: có value và không có issue, hoặc không có value và có ít nhất một issue. Có thể dùng sealed result types thay thế; mục tiêu là không cho phép kết quả vừa hợp lệ vừa chứa lỗi.

## 5. Ví dụ: gom lỗi parse độc lập của biểu mẫu

Giả sử form tạo kế hoạch gửi mục tiêu tuần và hai ngày dưới dạng chuỗi. Parse từng trường độc lập để một lỗi không che mất lỗi ở trường khác.

### 5.1. Raw request và command

```java
// adapters/http/RawCreateStudyPlanRequest.java
package vn.edu.learning.plans.adapters.http;

public record RawCreateStudyPlanRequest(
        String weeklyTarget,
        String startDate,
        String endDate,
        String note) {}
```

```java
// application/plans/CreateStudyPlanCommand.java
package vn.edu.learning.plans.application;

import java.time.LocalDate;
import java.util.Objects;

public record CreateStudyPlanCommand(
        int weeklyTarget,
        LocalDate startDate,
        LocalDate endDate,
        String note) {
    public CreateStudyPlanCommand {
        Objects.requireNonNull(startDate);
        Objects.requireNonNull(endDate);
        note = note == null ? "" : note.strip();
    }
}
```

Raw request thuộc adapter; command thuộc application. Use case không nhận ngày chưa parse hoặc request object của framework.

### 5.2. Parser thu thập lỗi

```java
// adapters/http/CreateStudyPlanRequestParser.java
package vn.edu.learning.plans.adapters.http;

import vn.edu.learning.validation.ValidationIssue;
import vn.edu.learning.validation.ValidationResult;
import vn.edu.learning.plans.application.CreateStudyPlanCommand;

import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

final class CreateStudyPlanRequestParser {
    ValidationResult<CreateStudyPlanCommand> parse(
            RawCreateStudyPlanRequest raw) {
        List<ValidationIssue> issues = new ArrayList<>();
        Integer target = parseInteger(
                raw.weeklyTarget(), "weeklyTarget", issues);
        LocalDate start = parseDate(
                raw.startDate(), "startDate", issues);
        LocalDate end = parseDate(
                raw.endDate(), "endDate", issues);
        String note = raw.note() == null ? "" : raw.note().strip();

        if (!issues.isEmpty()) {
            return ValidationResult.invalid(issues);
        }
        return ValidationResult.valid(
                new CreateStudyPlanCommand(target, start, end, note));
    }

    private static Integer parseInteger(
            String raw, String field, List<ValidationIssue> issues) {
        if (raw == null || raw.isBlank()) {
            issues.add(issue("REQUIRED", field, "validation.required"));
            return null;
        }
        try {
            return Integer.valueOf(raw);
        } catch (NumberFormatException ex) {
            issues.add(issue("INVALID_INTEGER", field, "validation.integer"));
            return null;
        }
    }

    private static LocalDate parseDate(
            String raw, String field, List<ValidationIssue> issues) {
        if (raw == null || raw.isBlank()) {
            issues.add(issue("REQUIRED", field, "validation.required"));
            return null;
        }
        try {
            return LocalDate.parse(raw);
        } catch (DateTimeParseException ex) {
            issues.add(issue("INVALID_DATE", field, "validation.isoDate"));
            return null;
        }
    }

    private static ValidationIssue issue(
            String code, String field, String messageKey) {
        return new ValidationIssue(code, field, messageKey, Map.of());
    }
}
```

Parser chỉ tạo command khi mọi trường cần thiết đã parse được. Nếu mục tiêu tuần sai định dạng nhưng hai ngày hợp lệ, người dùng vẫn nhận lỗi số và các lỗi cú pháp ngày (nếu có). Không kiểm tra quan hệ giữa hai ngày khi một ngày chưa parse được.

Ví dụ này dành cho form nhỏ. Với file lớn, cần giới hạn số issue, số dòng và thời gian kiểm tra.

## 6. Gom lỗi nghiệp vụ độc lập

Sau khi có command có kiểu, application có thể kiểm tra các quy tắc: mục tiêu học mỗi tuần từ 1 đến 7; ngày bắt đầu không ở quá khứ; ngày kết thúc không trước ngày bắt đầu; ghi chú không quá 200 ký tự.

Các quy tắc này không cần gọi database nên có thể chạy cùng nhau. Mốc hôm nay nên được truyền qua Clock/context để test xác định.

```java
// application/plans/CreateStudyPlanRules.java
package vn.edu.learning.plans.application;

import vn.edu.learning.validation.ValidationIssue;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class CreateStudyPlanRules {
    public List<ValidationIssue> validate(
            CreateStudyPlanCommand command, LocalDate today) {
        List<ValidationIssue> issues = new ArrayList<>();

        if (command.weeklyTarget() < 1 || command.weeklyTarget() > 7) {
            issues.add(new ValidationIssue(
                    "WEEKLY_TARGET_OUT_OF_RANGE", "weeklyTarget",
                    "studyPlan.weeklyTarget.range",
                    Map.of("min", "1", "max", "7")));
        }
        if (command.startDate().isBefore(today)) {
            issues.add(new ValidationIssue(
                    "START_DATE_IN_PAST", "startDate",
                    "studyPlan.startDate.notPast", Map.of()));
        }
        if (command.endDate().isBefore(command.startDate())) {
            issues.add(new ValidationIssue(
                    "END_BEFORE_START", "endDate",
                    "studyPlan.endDate.afterStart", Map.of()));
        }
        if (command.note().length() > 200) {
            issues.add(new ValidationIssue(
                    "NOTE_TOO_LONG", "note",
                    "studyPlan.note.maxLength", Map.of("max", "200")));
        }
        return List.copyOf(issues);
    }
}
```

Validator trả tất cả lỗi có thể xác định từ command. Nó không truy cập HTTP, JPA, Bean Validation hay database. Invariant quan trọng vẫn nên được bảo vệ trong entity/value object để caller khác không tạo trạng thái sai.

### 6.1. Dừng trước side effect

Use case nên kiểm tra quyền và validation trước khi ghi:

```java
// Pseudocode: các port/result được rút gọn để tập trung thứ tự.
CreateStudyPlanResult execute(
        AuthenticatedActor actor,
        CreateStudyPlanCommand command) {

    if (!authorization.canCreateFor(actor, actor.learnerId())) {
        return CreateStudyPlanResult.forbidden();
    }

    List<ValidationIssue> issues =
            rules.validate(command, LocalDate.now(clock));
    if (!issues.isEmpty()) {
        return CreateStudyPlanResult.rejected(issues);
    }

    StudyPlan plan = StudyPlan.create(actor.learnerId(), command);
    StudyPlan saved = repository.save(plan);
    return CreateStudyPlanResult.created(saved.id());
}
```

Đây là pseudocode điều phối; các result và port phải được định nghĩa trong ứng dụng thực. Authorization được kiểm trước khi trả lỗi nghiệp vụ chi tiết để tránh biến validation response thành kênh dò thông tin. Không ghi một phần dữ liệu trong lúc vẫn đang thu thập lỗi.

## 7. Khi nào phải fail fast?

Fail fast là dừng tại lỗi đầu tiên có ý nghĩa trong một chuỗi phụ thuộc, không phải ném exception ngay khi bất kỳ field nào sai.

### 7.1. Cấu trúc không thể tiếp tục

- JSON/XML không parse được.
- Thiếu envelope hoặc version bắt buộc của message.
- Một ID không thể chuyển thành kiểu hợp lệ nên không thể truy vấn đúng đối tượng.
- Một phép kiểm tra phụ thuộc vào kết quả parse chưa thành công.

Có thể gom lỗi cú pháp độc lập nếu parser khôi phục an toàn; khi cấu trúc tổng thể không còn đáng tin, dừng.

### 7.2. Bảo mật và quyền

- Chưa xác thực: không chạy use case.
- Không đủ quyền: không trả lỗi tiết lộ trạng thái hoặc dữ liệu của resource.
- Không cho caller chọn tenant/learner khác chỉ bằng cách đổi một field.
- Không gọi validator truy vấn dữ liệu nhạy cảm trước khi xác định scope quyền.

Middleware có thể parse body trước khi xác thực, nhưng application không nên trả lỗi chi tiết về tài nguyên trước authorization. Tùy API, 401/403 hoặc 404 để che giấu sự tồn tại có thể là contract phù hợp.

### 7.3. Bước sau cần kết quả bước trước

Không kiểm tra endDate >= startDate nếu một ngày chưa parse được; không tính thuế nếu chưa xác định được loại giao dịch; không kiểm tra quyền trên resource khi chưa xác định được ID; không tiếp tục workflow khi dịch vụ bắt buộc trả lỗi.

Có thể gom lỗi độc lập ở bước hiện tại, rồi fail fast trước bước phụ thuộc tiếp theo.

### 7.4. Chi phí và tác dụng phụ

Không chạy hàng trăm truy vấn/remote calls chỉ để tạo danh sách lỗi đầy đủ nếu một điều kiện đầu tiên đã chứng minh yêu cầu không thể thực hiện. Không phát email, trừ tiền, tạo file hay ghi một phần dữ liệu trong lúc validation chưa hoàn tất.

Nếu nhiều kiểm tra cần dữ liệu ngoài, giới hạn concurrency, timeout và số lần gọi. Lỗi dịch vụ ngoài là lỗi hạ tầng, không phải lỗi field.

## 8. Chiến lược hybrid theo giai đoạn

| Giai đoạn | Chiến lược | Khi thất bại |
| --- | --- | --- |
| Parse envelope/body | Fail fast hoặc gom field parse độc lập | Lỗi giao thức, không gọi use case |
| Authentication/authorization | Fail fast | Dừng, không tiết lộ validation của resource |
| Field/cross-field độc lập | Collect errors | Trả issue an toàn của giai đoạn |
| Domain/application rules | Collect các rule độc lập | Trả validation result, chưa side effect |
| Đọc trạng thái cần thiết | Theo dependency; có thể gom read | Dừng nếu dependency không sẵn sàng |
| Commit transaction | Rollback khi invariant không còn đúng | Conflict hoặc lỗi hạ tầng |
| Side effect sau commit | Outbox/workflow có retry | Reconcile, không giả thành validation |

### 8.1. Phân biệt validation với lỗi cạnh tranh

Hai request có thể cùng vượt qua kiểm tra “kế hoạch chưa tồn tại”, rồi cùng ghi. Kiểm tra trước không thay thế unique constraint hoặc transaction. Nếu database phát hiện xung đột, đó là **conflict do trạng thái thay đổi**, không phải lỗi cú pháp đầu vào.

Không chuyển timeout database thành FIELD_INVALID hoặc NOT_FOUND. Validation result biểu diễn điều kiện đã được xác định; lỗi hạ tầng cần loại lỗi riêng để caller biết có thể retry/đối soát hay không.

## 9. Presenter và trải nghiệm người dùng

Application không nên tự quyết định HTTP status hoặc viết câu tiếng Việt trực tiếp vào exception. Presenter/controller chuyển result trung lập thành response contract.

Ví dụ:

```json
{
  "type": "VALIDATION_FAILED",
  "errors": [
    {
      "code": "WEEKLY_TARGET_OUT_OF_RANGE",
      "field": "weeklyTarget",
      "messageKey": "studyPlan.weeklyTarget.range",
      "parameters": { "min": "1", "max": "7" }
    },
    {
      "code": "END_BEFORE_START",
      "field": "endDate",
      "messageKey": "studyPlan.endDate.afterStart",
      "parameters": {}
    }
  ]
}
```

HTTP mapping phụ thuộc contract:

| Trường hợp | Mapping ví dụ | Ý nghĩa |
| --- | --- | --- |
| JSON/body/query không parse được | 400 | Request sai cú pháp/shape |
| Input parse được nhưng vi phạm validation | 400 hoặc 422 | Không thể xử lý input hiện tại |
| Chưa xác thực | 401 | Cần danh tính hợp lệ |
| Không đủ quyền | 403 hoặc 404 theo chính sách | Không được thực hiện/không tiết lộ resource |
| Trạng thái hiện tại xung đột | 409 | Cần tải lại hoặc giải quyết trạng thái |
| Dịch vụ phụ thuộc không khả dụng | 5xx phù hợp | Lỗi vận hành, không phải validation |

422 thường dùng cho nội dung hợp lệ về cú pháp nhưng không xử lý được theo semantics; 400 cũng là lựa chọn phổ biến. Chọn nhất quán và ghi rõ contract.

UI dùng field, code và messageKey để đặt thông báo cạnh trường, đánh dấu field, hiển thị summary hỗ trợ bàn phím/trình đọc màn hình, giữ lại dữ liệu hợp lệ và dịch message key theo ngôn ngữ.

Thứ tự lỗi nên ổn định, ví dụ theo thứ tự field trong form. Nếu một field không parse được, bỏ qua các quy tắc phụ thuộc field đó để tránh lỗi dây chuyền.

## 10. Batch validation có giới hạn

Với file import 50.000 dòng, giữ mọi lỗi trong bộ nhớ có thể tạo response quá lớn. Chính sách cần quy định:

- Validate theo batch/stream.
- Giới hạn số lỗi trả về, ví dụ tối đa 100 lỗi đầu tiên theo thứ tự dòng.
- Báo rõ còn lỗi chưa liệt kê bằng cờ truncated.
- Định danh vị trí bằng số dòng và field path.
- Không log dữ liệu nhạy cảm nguyên văn.
- Chỉ commit các dòng hợp lệ nếu nghiệp vụ cho phép partial import; nếu yêu cầu all-or-nothing, staging và commit phải được thiết kế riêng.

```json
{
  "type": "IMPORT_VALIDATION_FAILED",
  "errorsReturned": 100,
  "truncated": true,
  "errors": [
    {
      "row": 12,
      "field": "email",
      "code": "INVALID_EMAIL"
    }
  ]
}
```

Không mặc định mọi batch phải all-or-nothing hoặc partial. Đó là quyết định nghiệp vụ cần được nói rõ với người dùng.

## 11. Kiểm thử chính sách collect-errors và fail-fast

Test cần xác minh cả **lỗi được trả về** và **những bước không được chạy**.

| Scenario | Kết quả cần kiểm tra |
| --- | --- |
| Nhiều field sai định dạng độc lập | Trả đủ issue cho các field |
| Một ngày không parse được | Không tạo lỗi quan hệ ngày giả; vẫn kiểm tra field khác |
| Nhiều business rules độc lập không đạt | Trả nhiều issue có code/path ổn định |
| Caller không có quyền | Dừng trước validation có thể tiết lộ dữ liệu; repository không bị gọi |
| Validation có lỗi | Repository save và side effect không được gọi |
| Dependency timeout | Lỗi hạ tầng, không giả thành validation issue |
| Database unique conflict | Conflict, không giả thành lỗi field |
| Batch vượt error limit | Dừng gom theo ngưỡng và đánh dấu truncated |
| Error list | Thứ tự ổn định, không lộ raw secret |

Ví dụ unit test cho validator:

```java
@Test
void reportsIndependentBusinessIssuesTogether() {
    var command = new CreateStudyPlanCommand(
            9,
            LocalDate.of(2026, 1, 1),
            LocalDate.of(2025, 12, 1),
            "x".repeat(201));

    var issues = new CreateStudyPlanRules().validate(
            command, LocalDate.of(2026, 6, 1));

    assertThat(issues)
            .extracting(ValidationIssue::code)
            .containsExactly(
                    "WEEKLY_TARGET_OUT_OF_RANGE",
                    "START_DATE_IN_PAST",
                    "END_BEFORE_START",
                    "NOTE_TOO_LONG");
}
```

Ví dụ dùng JUnit/AssertJ với ngày cố định để test xác định. Test này kiểm tra validator thuần; test use case riêng phải xác minh authorization chạy trước và repository không save khi có issue.

## 12. Anti-pattern

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Fail fast cho mọi field | Người dùng phải submit nhiều lần | Gom lỗi độc lập trong form |
| Collect mọi thứ bằng mọi giá | Tốn tài nguyên, lỗi dây chuyền, có thể lộ dữ liệu | Chia giai đoạn và đặt điều kiện dừng |
| Chạy cross-field rule khi field chưa parse | Sinh lỗi giả | Chỉ chạy khi prerequisite hợp lệ |
| Trả một chuỗi lỗi chung | UI không biết field nào cần sửa | Error code + field path + message key |
| Application trả HTTP status | Core phụ thuộc giao thức | Presenter/controller mapping |
| Đưa Bean Validation type vào use case | Core phụ thuộc framework | Model validation trung lập |
| Ghi database rồi mới validate hết | Partial side effects | Validate trước commit; transaction bảo vệ invariant |
| Dùng validation thay unique constraint | Race condition vẫn tạo duplicate | Constraint/transaction ở nguồn dữ liệu |
| Trả raw rejected value | Có thể lộ secret/PII | Chỉ trả code và tham số an toàn |
| Gom lỗi không giới hạn | Response/bộ nhớ tăng vô hạn | Cap, streaming và truncated |
| Gộp timeout thành validation error | Client xử lý retry sai | Tách business validation và infrastructure error |

## 13. Quy trình triển khai

1. Xác định người dùng cần sửa một trường hay nhiều trường trong một lần.
2. Liệt kê validation: parse, field-level, cross-field, business rule, authorization và trạng thái lưu trữ.
3. Đánh dấu dependency giữa các kiểm tra; chỉ chạy bước sau khi prerequisite hợp lệ.
4. Chọn collect hay fail fast cho từng giai đoạn.
5. Định nghĩa error code, field path, message key và giới hạn số lỗi.
6. Đặt validation ở adapter/application/domain theo đúng trách nhiệm.
7. Bảo đảm validation thất bại không tạo side effect.
8. Dùng transaction/constraint bảo vệ invariant trước cạnh tranh.
9. Ánh xạ result sang HTTP/UI; giữ thứ tự lỗi ổn định và không lộ dữ liệu nhạy cảm.
10. Test cả lỗi được trả về lẫn dependency không được gọi khi phải dừng.

## 14. Kết luận

Collect errors và fail fast bổ sung cho nhau. **Collect errors** phù hợp khi nhiều kiểm tra độc lập có thể chạy an toàn và danh sách lỗi giúp người dùng sửa ngay. **Fail fast** phù hợp khi cấu trúc không thể tiếp tục, quyền không hợp lệ, một kết quả là prerequisite cho bước sau, hoặc tiếp tục sẽ tốn kém và không an toàn. Một luồng tốt thường kết hợp cả hai theo từng giai đoạn.

Trong Clean Architecture, adapter xử lý cú pháp và giao thức; application điều phối validation và trả kết quả có nghĩa; domain bảo vệ invariant; presenter chuyển lỗi thành trải nghiệm phù hợp. Error model nên ổn định, có code và field path, không chứa framework type hoặc dữ liệu nhạy cảm. Validation diễn ra trước side effect; transaction và constraint vẫn cần thiết để bảo vệ trạng thái trước cạnh tranh.

**Câu hỏi tự đánh giá:** Với mỗi lỗi, tôi có giải thích được vì sao nên gom cùng các lỗi khác hoặc phải dừng ngay, người dùng có biết cách sửa, và hệ thống có chắc rằng không thực hiện side effect khi input chưa hợp lệ không? Nếu có, chính sách validation đang phục vụ cả tính đúng đắn lẫn trải nghiệm sử dụng.
