# Bean Validation cho constraint cú pháp

Bean Validation là chuẩn Java để khai báo các ràng buộc trên dữ liệu bằng annotation và kiểm tra chúng thông qua một validation provider. Thay vì rải các câu lệnh if trong controller, ứng dụng có thể mô tả rõ một field phải có giá trị, không được để trống, nằm trong khoảng, có độ dài phù hợp hoặc khớp một mẫu cú pháp. Provider đọc metadata của constraint, chạy validator và trả về tập vi phạm có cấu trúc để ứng dụng xử lý.

Trong hệ sinh thái Jakarta, API hiện dùng package jakarta.validation; Hibernate Validator là một implementation phổ biến. Với ứng dụng Spring Boot, cần có dependency validation tương ứng và kích hoạt validation tại điểm nhận dữ liệu, thường bằng @Valid trên request DTO. Chỉ khai báo annotation mà không gọi validation thì dữ liệu vẫn có thể đi tiếp.

Bài học tập trung vào constraint cú pháp: kiểu dữ liệu, giá trị bắt buộc, độ dài, pattern, định dạng và giới hạn số. Các constraint này giúp từ chối dữ liệu sai hợp đồng sớm, nhưng không chứng minh dữ liệu được phép theo nghiệp vụ, không thay parameterized query, output encoding hay authorization. Cần phân biệt rõ validation cú pháp với validation ngữ nghĩa.

## 1. Bean Validation nằm ở đâu trong luồng xử lý?

Một request thường đi qua các bước:

~~~text
HTTP request
    |
    v
Framework đọc body
    |
    v
Deserialize JSON -> request DTO
    |
    v
Bean Validation constraints
    |
    +-- violations --> lỗi request có cấu trúc
    |
    v
Application/service logic
    |
    v
Semantic checks + authorization
    |
    v
Persistence / external systems
~~~

Bean Validation thường chạy sau khi request body đã được deserialize thành object. Vì vậy, parser và HTTP body vẫn cần giới hạn size, depth và thời gian parse. Annotation @Size không thể ngăn parser nhận một body khổng lồ nếu toàn bộ body đã được đọc và chuyển thành object trước khi validation chạy.

Nên đặt các kiểm soát theo đúng lớp:

- HTTP/server: giới hạn byte, timeout và framing.
- Deserializer: giới hạn cấu trúc, type và parser resource.
- Bean Validation: kiểm tra constraint cú pháp trên object đã tạo.
- Service/domain: kiểm tra quy tắc nghiệp vụ và trạng thái hiện tại.
- Authorization: xác nhận caller có quyền thực hiện thao tác.
- Output layer: serialize và encode dữ liệu theo context đích.

Bean Validation không phải bộ lọc duy nhất cho dữ liệu không tin cậy. Nó là một lớp có cấu trúc, đặt gần ranh giới nhận dữ liệu của ứng dụng.

## 2. Chuẩn Jakarta Bean Validation và provider

Jakarta Bean Validation định nghĩa API, metadata và hành vi constraint. Một validation provider thực thi các constraint. Hibernate Validator là provider thường gặp trong ứng dụng Java; một số framework tích hợp provider và tự gọi validation tại các điểm phù hợp.

Các thành phần chính:

| Thành phần | Vai trò |
|---|---|
| Constraint annotation | Khai báo điều kiện, ví dụ @NotBlank hoặc @Size |
| Validator | Thực thi logic của constraint |
| Validation provider | Tìm metadata và chạy validator |
| ValidatorFactory | Tạo và quản lý Validator |
| Validator | Kiểm tra object hoặc value |
| ConstraintViolation | Mô tả một vi phạm, property path và message |
| MessageInterpolator | Tạo thông báo phù hợp locale/template |
| Groups | Chọn nhóm constraint cần chạy trong một lần validate |

Trong Jakarta EE, API thường được cung cấp qua dependency Jakarta Validation và provider do runtime cấu hình. Với Spring Boot, dependency starter validation thường kéo provider vào ứng dụng. Tên dependency và phiên bản cần khớp với Spring Boot/Jakarta namespace đang dùng.

Không trộn javax.validation với jakarta.validation trong cùng một ứng dụng Jakarta mới. Các annotation ở hai namespace khác nhau và không tự thay thế cho nhau. Kiểm tra version của framework, API và provider trước khi copy ví dụ từ tài liệu cũ.

## 3. Đặt constraint trên request DTO

Request DTO mô tả dữ liệu client được phép gửi. Constraint nên đặt trên DTO chuyên biệt cho request, thay vì gắn trực tiếp lên entity persistence có nhiều field nội bộ.

Ví dụ:

~~~java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public class CreateAccountRequest {

    @NotBlank
    @Size(min = 3, max = 32)
    @Pattern(regexp = "^[A-Za-z0-9._-]+$")
    private String username;

    @NotBlank
    @Email
    @Size(max = 254)
    private String email;

    @NotBlank
    @Size(min = 8, max = 128)
    private String displayName;

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
~~~

Các annotation trên khai báo hợp đồng cú pháp cho từng field. Username không được null/rỗng/toàn khoảng trắng, phải có độ dài từ 3 tới 32 và chỉ chứa ký tự trong allowlist. Email phải có dạng được validator chấp nhận và không vượt độ dài đã chọn. Display name được giới hạn độ dài.

Đây chỉ là ví dụ request contract. Ứng dụng thực tế cần quyết định Unicode policy, độ dài tính theo code unit hay code point, và các ký tự được phép theo sản phẩm. Không sao chép pattern nếu quy tắc username của hệ thống khác.

### Vì sao dùng DTO thay vì entity?

Entity thường chứa field không được client sửa trực tiếp, trạng thái nội bộ, quan hệ lazy hoặc thông tin audit. Nếu bind request trực tiếp vào entity, client có thể gửi field ngoài ý muốn và validation có thể bị gắn sai với luồng persistence.

DTO giúp:

- Chỉ nhận các field được endpoint cho phép.
- Đặt constraint theo hợp đồng của endpoint.
- Tách validation request khỏi invariant của domain.
- Tránh mass assignment vào field nội bộ.
- Trả lỗi theo field API thay vì cấu trúc database.

Sau validation, service vẫn cần map DTO sang domain object và áp dụng business rules.

## 4. Các constraint chuẩn thường dùng

| Constraint | Ý nghĩa | Lưu ý |
|---|---|---|
| @NotNull | Giá trị không được null | Không cấm chuỗi rỗng hoặc collection rỗng |
| @NotEmpty | Không null và không rỗng | Hỗ trợ CharSequence, Collection, Map hoặc array theo API |
| @NotBlank | Không null và phải có ít nhất một ký tự không phải whitespace | Dành cho CharSequence |
| @Size | Giới hạn size/length | Hỗ trợ CharSequence, Collection, Map và array; null thường hợp lệ |
| @Pattern | Giá trị chuỗi phải khớp regex | null thường hợp lệ; ghép @NotNull/@NotBlank nếu bắt buộc |
| @Email | Kiểm tra hình dạng địa chỉ email | Không chứng minh mailbox tồn tại hoặc nhận thư được |
| @Min / @Max | Giới hạn số nguyên theo ngưỡng | Chọn kiểu số và range phù hợp |
| @DecimalMin / @DecimalMax | Giới hạn số theo giá trị thập phân | Có tùy chọn inclusive |
| @Positive / @PositiveOrZero | Số phải dương hoặc không âm | null thường hợp lệ |
| @Negative / @NegativeOrZero | Số phải âm hoặc không dương | null thường hợp lệ |
| @Digits | Giới hạn số chữ số nguyên và thập phân | Không thay kiểm tra range nghiệp vụ |
| @Past / @PastOrPresent | Thời điểm phải ở quá khứ hoặc không vượt hiện tại | Cần cân nhắc clock và timezone |
| @Future / @FutureOrPresent | Thời điểm phải ở tương lai hoặc không trước hiện tại | Cần cân nhắc clock và timezone |

Một số constraint có thể chấp nhận null để cho phép kết hợp với constraint khác. Ví dụ @Size không có nghĩa là field bắt buộc. Nếu field phải có giá trị, kết hợp @NotNull, @NotEmpty hoặc @NotBlank theo kiểu dữ liệu.

### Phân biệt NotNull, NotEmpty và NotBlank

- @NotNull chỉ cấm null.
- @NotEmpty cấm null và giá trị có độ dài/kích thước bằng 0.
- @NotBlank dành cho chuỗi, cấm null và chuỗi chỉ chứa whitespace.

Ví dụ:

~~~java
import java.util.List;

@NotNull
private List<String> roles;

@NotEmpty
private List<String> tags;

@NotBlank
private String displayName;
~~~

roles có thể là list rỗng nhưng không được null. tags phải có ít nhất một phần tử. displayName phải chứa ít nhất một ký tự không phải whitespace.

Nếu muốn giới hạn số phần tử, thêm @Size. Ví dụ @NotEmpty kết hợp @Size(max = 20) vừa yêu cầu có ít nhất một phần tử vừa giới hạn tối đa.

## 5. Kết hợp nhiều constraint cho một field

Một field thường cần nhiều điều kiện độc lập. Constraint được kiểm tra riêng và có thể tạo nhiều violation cùng lúc.

Ví dụ:

~~~java
@NotBlank
@Size(min = 3, max = 32)
@Pattern(regexp = "^[A-Za-z0-9._-]+$")
private String accountCode;
~~~

Mỗi constraint kiểm tra một khía cạnh:

- @NotBlank kiểm tra giá trị bắt buộc.
- @Size kiểm tra độ dài.
- @Pattern kiểm tra tập ký tự và hình dạng.

Đừng viết một regex khổng lồ để thay tất cả constraint nếu các điều kiện có thể được diễn đạt rõ bằng annotation riêng. Các constraint tách biệt dễ đọc, dễ kiểm thử và tạo lỗi theo từng nguyên nhân.

Cũng cần cân nhắc thông báo lỗi: một giá trị có thể vi phạm nhiều điều kiện. API có thể trả tất cả lỗi hoặc chỉ lỗi đầu tiên theo một quy tắc xác định. Không dựa vào thứ tự thực thi constraint nếu ứng dụng không có contract bảo đảm thứ tự đó.

## 6. Pattern và giới hạn regex

@Pattern dùng regex để kiểm tra hình dạng chuỗi. Regex nên mô tả cú pháp rõ, có giới hạn độ dài đầu vào và tránh cấu trúc có thể gây catastrophic backtracking.

Ví dụ allowlist đơn giản:

~~~java
@Pattern(regexp = "^[A-Z]{2}[0-9]{6}$")
private String referenceCode;
~~~

Pattern này mô tả hai chữ cái in hoa theo sau sáu chữ số. Nó phù hợp khi contract thực sự chỉ cho phép ASCII theo dạng đó.

Một số lưu ý:

- Regex cần khớp toàn bộ giá trị; dùng anchor rõ ràng khi cần.
- Giới hạn length trước hoặc cùng validation để giảm chi phí regex.
- Tránh nested quantifier hoặc backtracking không cần thiết.
- Không dùng regex để parse HTML, JSON, URL hoặc ngôn ngữ có grammar lồng nhau.
- Kiểm thử chuỗi dài, Unicode, newline và ký tự biên.
- Nếu pattern phức tạp, cân nhắc parser chuyên dụng hoặc custom validator tuyến tính.

Không coi regex allowlist là output encoding. Một chuỗi hợp lệ theo pattern vẫn phải được encode đúng khi render HTML, JavaScript, URL hoặc SQL.

## 7. Email, URL và định dạng có quy tắc riêng

Một số annotation có tên nghe như kiểm tra toàn bộ tính hợp lệ nhưng thực tế chỉ xác nhận hình dạng ở mức phù hợp với constraint.

### Email

@Email kiểm tra một dạng cú pháp email theo provider. Nó không chứng minh:

- Domain có tồn tại.
- Mail server có nhận thư.
- Mailbox thuộc về người gửi.
- Địa chỉ có thể dùng cho mục đích nghiệp vụ.
- Địa chỉ chưa được đăng ký bởi người khác.

Nếu cần xác minh email, gửi challenge hoặc link xác nhận và kiểm tra ownership. Đừng dùng một regex tự viết quá chặt rồi từ chối địa chỉ hợp lệ theo chuẩn email.

### URL

Jakarta Bean Validation không định nghĩa một built-in @URL portable trong nhóm constraint chuẩn. Một số provider có extension riêng, nhưng ứng dụng cần kiểm tra rõ dependency và semantics nếu dùng. Với URL không tin cậy, thường cần parse bằng URL parser phù hợp rồi kiểm tra scheme, host, port và origin theo mục đích.

Nếu chỉ chấp nhận website HTTPS, constraint cú pháp có thể kiểm tra field không rỗng và một custom validator kiểm tra cấu trúc URL; service vẫn phải kiểm tra allowlist host hoặc chính sách SSRF nếu server sẽ fetch URL đó.

### UUID và mã định danh

Nếu nhận UUID dạng string, có thể dùng custom validator hoặc parse bằng UUID parser trong một bước chuyển đổi có kiểm soát. Đừng chỉ kiểm tra pattern rồi giả định mọi tầng sẽ diễn giải cùng cách. Cần thống nhất casing, hyphen format và canonical representation.

## 8. Constraint trên collection và container element

Bean Validation hỗ trợ constraint trên phần tử bên trong collection, map hoặc optional-like container khi provider và type-use annotation được cấu hình phù hợp.

Ví dụ:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Size;
import java.util.List;

public class BulkInviteRequest {

    @NotEmpty
    @Size(max = 50)
    private List<@NotBlank @Size(max = 254) String> emails;

    @Valid
    @Size(max = 100)
    private List<InviteeRequest> invitees;
}
~~~

emails phải có ít nhất một phần tử, tối đa 50 phần tử; mỗi chuỗi không được blank và tối đa 254 ký tự. invitees được cascade validation vào từng object nếu phần tử có constraint; collection cũng bị giới hạn size.

Container element constraints rất hữu ích vì kiểm tra từng giá trị ngay tại khai báo kiểu. Chúng giúp tránh viết vòng lặp thủ công ở service chỉ để kiểm tra null hoặc length.

Tuy nhiên, một collection rất lớn có thể đã được deserialize trước khi validation chạy. Hãy giới hạn body size và parser token count ở lớp trước. @Size trên collection là contract object, không phải biện pháp chống parser resource exhaustion.

## 9. Cascade validation cho object lồng nhau

@Valid yêu cầu provider tiếp tục validate object được tham chiếu. Không có @Valid, constraint trên nested DTO có thể không được chạy khi chỉ validate object cha.

Ví dụ:

~~~java
public class CreateOrderRequest {

    @NotBlank
    private String reference;

    @NotNull
    @Valid
    private ShippingAddress shippingAddress;
}

public class ShippingAddress {

    @NotBlank
    @Size(max = 120)
    private String street;

    @NotBlank
    @Size(max = 80)
    private String city;

    @Pattern(regexp = "^[0-9A-Z -]{3,12}$")
    private String postalCode;
}
~~~

Khi validate CreateOrderRequest, provider kiểm tra reference và shippingAddress; @Valid khiến nó tiếp tục kiểm tra các field của ShippingAddress.

@NotNull trên shippingAddress bảo đảm object lồng nhau tồn tại. @Valid chỉ cascade khi object có giá trị; nó không tự cấm null. Hai annotation có mục đích khác nhau và thường được dùng cùng nhau.

Với graph có vòng tham chiếu, provider có cơ chế tránh lặp vô hạn trong cascade validation, nhưng ứng dụng vẫn nên thiết kế DTO dạng cây, không nhận object graph tùy ý. Không dùng DTO request để deserialize một graph domain phức tạp.

## 10. Kích hoạt validation trong Spring MVC

Với Spring MVC, request body thường được deserialize trước, sau đó @Valid kích hoạt Bean Validation trên DTO. Ví dụ:

~~~java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/accounts")
public class AccountController {

    @PostMapping
    public ResponseEntity<Void> create(
            @Valid @RequestBody CreateAccountRequest request) {
        accountService.create(request);
        return ResponseEntity.accepted().build();
    }
}
~~~

Cần có validation provider trên classpath, ví dụ dependency starter validation phù hợp với Spring Boot version. Nếu thiếu provider hoặc @Valid không được đặt đúng vị trí, annotation có thể không được thực thi theo mong đợi.

Khi validation thất bại, Spring MVC thường chuyển thành MethodArgumentNotValidException đối với request body DTO được validate. Ứng dụng nên xử lý lỗi qua exception handler và trả response theo API contract.

Đừng bắt mọi exception rồi trả 200 hoặc 500 cho lỗi dữ liệu client. Phân biệt malformed JSON, Bean Validation violation, business rule violation và lỗi server.

### Method parameter validation

Đối với constraint trực tiếp trên method parameter hoặc return value, cơ chế method validation có thể khác với validation trên request DTO. Trong Spring, thường cần @Validated ở bean/class phù hợp và method validation infrastructure được cấu hình theo version. Hãy kiểm tra behavior của framework đang dùng thay vì giả định @Valid trên mọi parameter đều có cùng tác dụng.

## 11. Kích hoạt validation thủ công

Trong service hoặc test, có thể dùng Validator để kiểm tra object:

~~~java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import java.util.Set;

Validator validator = Validation
    .buildDefaultValidatorFactory()
    .getValidator();

Set<ConstraintViolation<CreateAccountRequest>> violations =
    validator.validate(request);

if (!violations.isEmpty()) {
    // Map violations to a controlled application error.
}
~~~

Trong ứng dụng quản lý dependency, nên inject Validator do framework quản lý thay vì tạo ValidatorFactory mới cho mỗi request. ValidatorFactory là đối tượng có chi phí khởi tạo và có lifecycle; đóng factory khi không còn sử dụng nếu tự quản lý.

Không gọi validate lại ở mọi tầng một cách tùy tiện. Xác định boundary nào chịu trách nhiệm validate input, và domain object nào cần bảo vệ invariant riêng.

## 12. Custom constraint cho cú pháp của sản phẩm

Constraint chuẩn có thể chưa diễn tả được format nội bộ, ví dụ mã kho, mã giao dịch hoặc identifier có checksum. Có thể tạo custom constraint bằng annotation và ConstraintValidator.

Ví dụ annotation:

~~~java
import jakarta.validation.Constraint;
import jakarta.validation.Payload;
import java.lang.annotation.*;

@Documented
@Constraint(validatedBy = WarehouseCodeValidator.class)
@Target({
    ElementType.FIELD,
    ElementType.PARAMETER,
    ElementType.ANNOTATION_TYPE,
    ElementType.TYPE_USE
})
@Retention(RetentionPolicy.RUNTIME)
public @interface WarehouseCode {

    String message() default "Mã kho không đúng định dạng";

    Class<?>[] groups() default {};

    Class<? extends Payload>[] payload() default {};
}
~~~

Validator:

~~~java
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

public class WarehouseCodeValidator
        implements ConstraintValidator<WarehouseCode, String> {

    @Override
    public boolean isValid(
            String value,
            ConstraintValidatorContext context) {

        if (value == null) {
            return true;
        }

        if (value.length() != 8) {
            return false;
        }

        return value.matches("^[A-Z]{3}-[0-9]{4}$");
    }
}
~~~

Nếu field bắt buộc, kết hợp @NotBlank hoặc @NotNull. Validator trên chỉ kiểm tra cú pháp và cho null đi qua để constraint required quyết định riêng. Cách này giúp constraint có một trách nhiệm rõ.

Custom validator nên:

- Deterministic và không có side effect.
- Không gọi network hoặc database.
- Không đọc file hay truy cập dịch vụ ngoài.
- Có giới hạn chi phí xử lý.
- Xử lý null theo contract đã định.
- Có message template phù hợp, không chứa raw input.
- Có unit test cho boundary và Unicode.
- Được đăng ký bằng provider/framework theo lifecycle phù hợp.

Không đưa business rule phụ thuộc trạng thái hiện tại vào validator nếu việc đó cần database hoặc service call. Ví dụ kiểm tra mã kho đã tồn tại là kiểm tra ngữ nghĩa/trạng thái, nên nằm trong service với transaction và xử lý race condition phù hợp.

## 13. Composed constraint để tái sử dụng hợp đồng

Có thể kết hợp nhiều constraint thành annotation riêng để dùng lại một quy tắc cú pháp.

Ví dụ khái niệm:

~~~java
@NotBlank
@Size(min = 3, max = 32)
@Pattern(regexp = "^[A-Za-z0-9._-]+$")
@Constraint(validatedBy = {})
@Documented
@Target({
    ElementType.FIELD,
    ElementType.PARAMETER,
    ElementType.ANNOTATION_TYPE,
    ElementType.TYPE_USE
})
@Retention(RetentionPolicy.RUNTIME)
public @interface AccountName {
    String message() default "Tên tài khoản không hợp lệ";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
~~~

Đây là composed constraint không cần validator riêng nếu các constraint thành phần đã diễn tả đủ điều kiện. Nếu muốn trả một violation tổng hợp thay vì nhiều lỗi thành phần, có thể dùng @ReportAsSingleViolation.

Cần bảo đảm target của annotation tổng hợp tương thích với target của các constraint thành phần và vị trí sử dụng. Tạo một annotation tái sử dụng có ích khi nhiều DTO cần cùng hợp đồng. Không tạo abstraction chỉ để bọc một constraint duy nhất mà không tăng khả năng đọc hoặc nhất quán.

## 14. Validation groups và các luồng khác nhau

Một số model có thể được dùng trong nhiều thao tác, với constraint khác nhau cho create và update. Validation groups cho phép chọn tập constraint cần chạy.

Ví dụ:

~~~java
public interface Create {}
public interface Update {}

public class ProfileRequest {

    @NotBlank(groups = Create.class)
    @Size(max = 80, groups = {Create.class, Update.class})
    private String displayName;

    @NotNull(groups = Update.class)
    private Long version;
}
~~~

Khi gọi validate với group tương ứng, chỉ các constraint thuộc group đó (và group được kế thừa theo quy tắc) được áp dụng. Nếu không chỉ định group, provider dùng Default group.

Groups có thể hữu ích, nhưng lạm dụng một DTO cho nhiều endpoint dễ tạo ma trận constraint khó hiểu. Nếu create và update có hợp đồng khác đáng kể, request DTO riêng thường rõ hơn. Kiểm tra group sequence và inheritance cẩn thận vì thứ tự/điều kiện chạy constraint có thể ảnh hưởng lỗi trả về.

## 15. Phân biệt constraint cú pháp và validation ngữ nghĩa

Bean Validation rất phù hợp với những điều kiện có thể đánh giá trên giá trị và cấu trúc của request object. Nó không thay thế các quyết định cần trạng thái hệ thống hoặc ngữ cảnh nghiệp vụ.

| Điều kiện | Loại kiểm tra | Nơi phù hợp |
|---|---|---|
| Username chỉ gồm ký tự cho phép | Cú pháp | @Pattern |
| Tên không blank | Cú pháp | @NotBlank |
| Chuỗi không quá 80 ký tự | Cú pháp | @Size |
| Quantity là số dương | Cú pháp/range | @Positive |
| Email có hình dạng hợp lệ | Cú pháp | @Email |
| Mã kho có format cố định | Cú pháp | Custom constraint |
| Email chưa được tài khoản khác sử dụng | Ngữ nghĩa/trạng thái | Service + repository |
| Người dùng có quyền chọn warehouse | Authorization/ngữ nghĩa | Security/service |
| Ngày giao hàng phù hợp lịch vận hành | Ngữ nghĩa | Domain/service |
| Coupon còn hiệu lực và chưa hết quota | Ngữ nghĩa/trạng thái | Domain/service trong transaction |
| Tên file không ghi đè file hiện có | Ngữ nghĩa và file security | File service |
| URL đích không truy cập mạng nội bộ | Security policy/SSRF | URL parser + network policy |

Không gọi database từ constraint để kiểm tra uniqueness rồi coi kết quả là chắc chắn. Hai request đồng thời có thể cùng vượt qua validator trước khi một request ghi dữ liệu. Ràng buộc duy nhất cuối cùng cần được enforce ở database và xử lý conflict trong service.

## 16. Null semantics và thứ tự xử lý

Nhiều constraint chuẩn được thiết kế để bỏ qua null, vì requiredness là một điều kiện riêng. Điều này cho phép kết hợp các constraint theo cách rõ ràng.

Ví dụ:

~~~java
@Email
private String contactEmail;
~~~

Field có thể null; nếu có giá trị thì kiểm tra hình dạng email. Nếu bắt buộc:

~~~java
@NotBlank
@Email
@Size(max = 254)
private String contactEmail;
~~~

Không giả định provider luôn chạy constraint theo thứ tự khai báo. Nếu validator nhận null, các constraint khác có thể trả kết quả theo semantics của chúng. Với custom validator, định nghĩa null behavior rõ ràng và dùng required constraint riêng.

Với nhiều điều kiện phụ thuộc nhau, có thể dùng group sequence để chạy nhóm trước rồi nhóm sau, nhưng không nên dựa vào thứ tự tình cờ của annotation. Hãy mô hình hóa dependency rõ ràng.

## 17. Chuẩn hóa dữ liệu và Bean Validation

Bean Validation kiểm tra giá trị mà object đang giữ. Nó không tự canonicalize Unicode, trim mọi chuỗi hoặc đổi chữ hoa/thường. Nếu ứng dụng normalize trước validation, phải quyết định quy tắc thống nhất và tránh normalize theo cách làm thay đổi ý nghĩa dữ liệu.

Ví dụ:

- Username có thể được trim hoặc chuẩn hóa Unicode theo contract.
- Email có thể cần giữ local-part và chuẩn hóa domain theo quy tắc riêng.
- Identifier có thể được chuyển sang uppercase nếu hệ thống định nghĩa không phân biệt case.
- Password thường không nên trim hoặc normalize tùy tiện vì có thể thay đổi credential mà người dùng đã chọn.

Thứ tự canonicalization và validation phụ thuộc mục đích. Nếu pattern được áp dụng trước normalize, một giá trị có thể bị từ chối dù dạng canonical hợp lệ; nếu normalize sau validation, các tầng có thể hiểu khác nhau. Xác định một representation chuẩn và áp dụng cùng chính sách ở mọi điểm nhận dữ liệu.

Không dùng Bean Validation để encode HTML, JavaScript hoặc URL. Validation quyết định giá trị có thuộc hợp đồng hay không; output encoding quyết định cách biểu diễn giá trị ở sink.

## 18. Thông báo lỗi và API response an toàn

Constraint message nên giúp client sửa request mà không tiết lộ implementation nội bộ. Tránh trả stack trace, class name, regex nội bộ dài hoặc raw input không tin cậy.

Ví dụ response lỗi có cấu trúc:

~~~json
{
  "type": "https://api.example.test/problems/validation",
  "title": "Request không hợp lệ",
  "status": 400,
  "errors": [
    {
      "field": "username",
      "code": "Pattern",
      "message": "Tên tài khoản chỉ được chứa chữ, số, dấu chấm, gạch dưới và gạch ngang."
    },
    {
      "field": "email",
      "code": "Email",
      "message": "Địa chỉ email không đúng định dạng."
    }
  ]
}
~~~

Đây là ví dụ response; API có thể dùng Problem Details hoặc schema lỗi riêng. Cần thống nhất field path, error code, locale và status code.

Lưu ý:

- Không đưa rejected value nguyên văn vào response nếu có thể chứa secret hoặc control characters.
- Không trả message có tên package/class hoặc chi tiết provider.
- Giới hạn số violation trả về để tránh response quá lớn.
- Escape field/message khi render trên UI.
- Không log nguyên request body chỉ để debug validation.
- Dùng correlation ID để liên kết lỗi với log đã redacted.

Một số framework có thể trả binding error mặc định với rejected value. Kiểm tra và tùy chỉnh error handler để không lộ password, token hoặc dữ liệu nhạy cảm.

## 19. Kiểm thử Bean Validation

Mỗi constraint nên có test cho giá trị hợp lệ, không hợp lệ, null, rỗng, biên dưới, biên trên và trường hợp Unicode nếu liên quan.

Ví dụ unit test:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import org.junit.jupiter.api.*;

class CreateAccountRequestTest {

    private ValidatorFactory factory;
    private Validator validator;

    @BeforeEach
    void setUp() {
        factory = Validation.buildDefaultValidatorFactory();
        validator = factory.getValidator();
    }

    @AfterEach
    void tearDown() {
        factory.close();
    }

    @Test
    void acceptsValidAccount() {
        CreateAccountRequest request = validRequest();

        assertTrue(validator.validate(request).isEmpty());
    }

    @Test
    void rejectsBlankUsername() {
        CreateAccountRequest request = validRequest();
        request.setUsername("   ");

        assertTrue(validator.validate(request).stream()
            .anyMatch(v -> v.getPropertyPath().toString().equals("username")));
    }

    private CreateAccountRequest validRequest() {
        CreateAccountRequest request = new CreateAccountRequest();
        request.setUsername("alice_01");
        request.setEmail("alice@example.test");
        request.setDisplayName("Alice Doe");
        return request;
    }
}
~~~

Đây là ví dụ tối giản; test thực tế nên đóng ValidatorFactory nếu tự tạo factory, và thiết lập các field khác để tránh violation không liên quan tới assertion. Trong test suite, có thể dùng factory dùng chung hoặc framework test context.

### Ma trận test nên có

| Trường hợp | Ví dụ | Kết quả mong đợi |
|---|---|---|
| Null | username = null | Required constraint từ chối |
| Empty | username = "" | Required/size constraint từ chối theo contract |
| Whitespace | username chỉ có space/tab | @NotBlank từ chối |
| Min length | đúng min và min-1 | Biên được xử lý chính xác |
| Max length | đúng max và max+1 | Vượt max bị từ chối |
| Pattern | ký tự trong/ngoài allowlist | Chỉ format được phép được chấp nhận |
| Unicode | chữ có dấu, combining marks | Kết quả theo Unicode policy |
| Long regex input | Chuỗi gần giới hạn tối đa | Validation hoàn tất trong budget |
| Nested DTO | field con không hợp lệ | @Valid cascade phát hiện violation |
| Collection | list đúng max và max+1 | @Size áp dụng đúng |
| Container element | một phần tử null/blank | Type-use constraint phát hiện |
| Groups | create/update | Chỉ constraint thuộc group dự kiến chạy |
| Controller integration | Request JSON không hợp lệ | API trả lỗi theo contract |
| Error response | Field nhạy cảm sai format | Không lộ rejected value/secret |

Test controller cần xác minh validation thực sự được kích hoạt qua @Valid và provider có trong runtime. Unit test gọi Validator trực tiếp không chứng minh endpoint đã gắn validation đúng.

## 20. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ khai báo annotation, không gọi validation | Dữ liệu sai vẫn vào service | Kích hoạt @Valid hoặc Validator tại boundary |
| Dùng @Size để bắt buộc có giá trị | Null vẫn có thể hợp lệ | Kết hợp @NotNull/@NotBlank/@NotEmpty |
| Nhầm @Email là xác minh mailbox | Chấp nhận địa chỉ không nhận được thư | Dùng verification flow |
| Dùng DTO trực tiếp làm entity | Mass assignment và rò rỉ field nội bộ | Tách request DTO và domain/entity |
| Gọi database trong custom validator | Side effect, latency và race condition | Đưa semantic check vào service/database |
| Regex phức tạp không giới hạn | ReDoS hoặc CPU tăng cao | Regex đơn giản, input length cap và test |
| Dùng @Valid nhưng nested field null | Không có cascade object để kiểm tra | Kết hợp @NotNull nếu bắt buộc |
| Tin validation là security boundary duy nhất | Bỏ sót authorization, injection và parser DoS | Giữ các lớp bảo vệ riêng |
| Trả rejected value trong lỗi | Rò rỉ secret hoặc log/UI injection | Chỉ trả field, code và message an toàn |
| Trộn javax và jakarta namespace | Provider không nhận annotation như dự kiến | Đồng bộ version và namespace |

## 21. Checklist áp dụng

- [ ] Có Jakarta Validation API và provider tương thích với framework.
- [ ] Request được deserialize vào DTO riêng theo endpoint.
- [ ] @Valid hoặc cơ chế method validation được kích hoạt đúng nơi.
- [ ] Requiredness dùng @NotNull, @NotEmpty hoặc @NotBlank phù hợp kiểu dữ liệu.
- [ ] @Size, @Pattern và numeric constraints phản ánh đúng contract.
- [ ] Null semantics của từng constraint được hiểu và test.
- [ ] Regex đơn giản, có length cap và tránh catastrophic backtracking.
- [ ] @Email không bị nhầm với email ownership/deliverability; URL được parse và kiểm tra theo policy riêng.
- [ ] Collection, container element và nested DTO có giới hạn; @Valid được đặt ở đúng vị trí.
- [ ] Custom validator deterministic, không gọi database/network và có test.
- [ ] Composed constraints/groups chỉ được dùng khi giúp hợp đồng rõ ràng.
- [ ] Validation cú pháp được tách khỏi semantic/business checks và authorization.
- [ ] Canonicalization có quy tắc nhất quán trước/sau validation.
- [ ] Parser/body size/depth/time limits được áp dụng trước Bean Validation.
- [ ] Error response không lộ raw rejected value, secret hoặc chi tiết nội bộ.
- [ ] Có unit test, controller integration test và boundary test.

Bean Validation giúp đưa constraint cú pháp vào một hợp đồng có thể đọc, tái sử dụng và kiểm thử. Hãy đặt constraint trên request DTO, kích hoạt validation ở boundary, hiểu null semantics và dùng cascade/container validation cho cấu trúc lồng nhau. Custom validator chỉ nên kiểm tra điều kiện cú pháp có chi phí xác định. Những câu hỏi về trạng thái, quyền hoặc nghiệp vụ thuộc service/domain; parser limits, output encoding và các biện pháp chống injection vẫn phải được áp dụng độc lập.
