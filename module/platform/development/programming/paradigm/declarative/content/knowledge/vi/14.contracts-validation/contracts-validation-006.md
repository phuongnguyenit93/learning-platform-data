# Bean Validation trong Java và trách nhiệm của bộ thực thi

Bean Validation cho phép khai báo các điều kiện hợp lệ ngay trên kiểu dữ liệu, thuộc tính, tham số hoặc giá trị trả về. Thay vì viết một chuỗi `if` lặp lại ở mọi nơi nhận dữ liệu, lập trình viên mô tả các constraint như “không được null”, “chuỗi không được trống”, “số phải dương” hoặc “ngày kết thúc không được trước ngày bắt đầu”. Bộ thực thi (validation provider) đọc metadata đó, đánh giá các điều kiện trên đối tượng cụ thể và trả về tập vi phạm.

Đây là một ví dụ của lập trình khai báo: annotation mô tả hợp đồng dữ liệu, còn provider đảm nhận việc tìm constraint, gọi validator, đi qua các đối tượng liên quan và tạo kết quả. Annotation tự nó không chạy kiểm tra. Ứng dụng cần một provider và một điểm thực thi validation, chẳng hạn gọi `Validator.validate(...)` trực tiếp hoặc tích hợp với framework web, CDI hay cơ chế persistence phù hợp.

Bài này dùng Jakarta Bean Validation 3.x với package `jakarta.validation`. Các ứng dụng cũ dùng Bean Validation 2.0 trở xuống thường có package `javax.validation`; không được trộn hai họ package trong cùng một ứng dụng. Cần chọn phiên bản API, provider và framework tương thích với nhau.

## 1. Hợp đồng dữ liệu được khai báo như thế nào?

Giả sử API nhận yêu cầu tạo tài khoản. Hợp đồng đầu vào yêu cầu tên người dùng không trống, email đúng định dạng cơ bản và tuổi không âm:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.PositiveOrZero;
import jakarta.validation.constraints.Size;

public record CreateAccountRequest(
    @NotBlank
    @Size(max = 60)
    String username,

    @NotBlank
    @Email
    String email,

    @PositiveOrZero
    Integer age
) {}
```

Các annotation khai báo điều kiện gắn với thành phần dữ liệu. Chúng không chứa quy trình đọc request, hiển thị lỗi hay ghi dữ liệu vào database. Một lớp nhận request có thể được dùng ở nhiều nơi; hợp đồng validation đi cùng kiểu dữ liệu giúp các điểm tiếp nhận có thể dùng chung metadata.

Ví dụ dùng Java record, yêu cầu Java 16 trở lên. Với Java cũ hơn, có thể dùng class thông thường với field hoặc getter được gắn constraint; nguyên tắc khai báo và thực thi validation vẫn giống nhau.

Tuy nhiên, `@Email` chỉ kiểm tra hình thức địa chỉ theo định nghĩa của provider, không chứng minh hộp thư tồn tại hoặc người dùng sở hữu nó. Muốn xác minh quyền sở hữu email, ứng dụng cần quy trình gửi mã hoặc liên kết xác nhận. Mỗi constraint chỉ bảo đảm đúng phạm vi điều kiện mà nó được định nghĩa để kiểm tra.

## 2. API và validation provider có trách nhiệm khác nhau

Jakarta Bean Validation là một đặc tả API. Nó định nghĩa annotation, hợp đồng `Validator`, `ValidatorFactory`, `ConstraintValidator`, metadata và cấu trúc `ConstraintViolation`. Một provider triển khai đặc tả đó và thực sự thực hiện việc kiểm tra.

| Thành phần | Trách nhiệm |
|---|---|
| Constraint annotation | Khai báo loại điều kiện, thông điệp, group và payload |
| `Validator` API | Cung cấp thao tác kiểm tra object, property, value hoặc executable |
| `ConstraintValidator` | Thực hiện logic kiểm tra cho một constraint cụ thể |
| Validation provider | Đọc metadata, chọn validator, điều phối cascade/groups, thu thập violations |
| Framework integration | Quyết định thời điểm gọi validation trong request, method invocation hoặc lifecycle |
| Ứng dụng | Quyết định xử lý kết quả, ánh xạ lỗi và bảo vệ các invariant nghiệp vụ |

Một provider phổ biến là Hibernate Validator. Đây là implementation của Jakarta Bean Validation; Hibernate ORM và Hibernate Validator có quan hệ trong hệ sinh thái nhưng là hai thành phần có trách nhiệm khác nhau. Không nên cho rằng chỉ thêm annotation là mọi object tự động được kiểm tra ở mọi nơi.

Provider thường được phát hiện thông qua cơ chế bootstrap của API và dependency có mặt trong ứng dụng. Ứng dụng có thể cấu hình provider, message interpolator, traversable resolver, constraint validator factory, parameter name provider hoặc clock provider tùy nhu cầu. Cấu hình cụ thể phụ thuộc phiên bản API và provider.

## 3. Khởi tạo Validator và điểm thực thi

Trong Java thuần, ứng dụng có thể khởi tạo validator trực tiếp:

```java
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import jakarta.validation.ConstraintViolation;

try (ValidatorFactory factory =
         Validation.buildDefaultValidatorFactory()) {
    Validator validator = factory.getValidator();

    CreateAccountRequest request =
        new CreateAccountRequest("", "not-an-email", -2);

    var violations = validator.validate(request);

    for (ConstraintViolation<CreateAccountRequest> violation : violations) {
        System.out.println(
            violation.getPropertyPath() + ": " + violation.getMessage()
        );
    }
}
```

`Validation.buildDefaultValidatorFactory()` tạo factory theo cấu hình mặc định và provider được phát hiện. Factory tạo ra `Validator`. Ứng dụng gọi `validate` để yêu cầu kiểm tra một object cụ thể. Kết quả là tập `ConstraintViolation`, có thể rỗng nếu không có vi phạm.

Trong ứng dụng lâu dài, thường tạo `ValidatorFactory` một lần khi khởi động và tái sử dụng `Validator` thay vì tạo factory cho mỗi request. Factory là tài nguyên cần được đóng khi ứng dụng kết thúc. `Validator` được thiết kế để dùng an toàn trong môi trường nhiều luồng theo hợp đồng API; cần tuân theo hướng dẫn của provider đối với các extension và validator tùy chỉnh.

Với framework web, validation có thể được gọi tự động tại boundary của request khi tham số được đánh dấu phù hợp, ví dụ `@Valid` hoặc `@Validated` tùy framework. Cơ chế này là tích hợp của framework với Bean Validation, không phải hành vi tự phát sinh chỉ từ việc khai báo annotation.

## 4. Provider thực hiện validation như thế nào?

Quá trình tổng quát có thể hình dung như sau:

```text
Object / property / method arguments
                 |
                 v
       Validator API được gọi
                 |
                 v
       Đọc metadata constraints
                 |
                 v
       Chọn group cần kiểm tra
                 |
                 v
       Đánh giá từng constraint
                 |
                 v
       Cascade sang object liên quan
                 |
                 v
       Thu thập ConstraintViolation
                 |
                 v
       Trả kết quả cho ứng dụng
```

Ở mức khái quát, provider cần:

1. Xác định metadata của bean, property, executable và container element.
2. Xác định validation group được yêu cầu.
3. Tạo hoặc lấy `ConstraintValidator` phù hợp với constraint và kiểu giá trị.
4. Gọi logic kiểm tra với giá trị hiện tại và context tương ứng.
5. Đi theo các quan hệ có `@Valid` và kiểm tra container element nếu được khai báo.
6. Ghi nhận vi phạm với property path, thông điệp và metadata của constraint.
7. Trả tập kết quả cho caller.

Đây là mô hình trách nhiệm, không phải cam kết rằng mọi provider phải dùng đúng thứ tự nội bộ hoặc một thuật toán cụ thể. Ứng dụng không nên dựa vào thứ tự thực thi constraint nếu đặc tả không bảo đảm điều đó. Nếu cần thứ tự giữa các nhóm kiểm tra, hãy dùng group sequence.

## 5. Constraint có sẵn và ý nghĩa của null

Jakarta Bean Validation cung cấp các constraint thường dùng như:

| Constraint | Ý nghĩa khái quát |
|---|---|
| `@NotNull` | Giá trị không được là `null` |
| `@NotBlank` | Chuỗi phải khác null và có ít nhất một ký tự không phải whitespace |
| `@NotEmpty` | Chuỗi, collection, map hoặc array phải khác null và không rỗng theo kiểu hỗ trợ |
| `@Size(min, max)` | Kích thước nằm trong khoảng được khai báo |
| `@Min`, `@Max` | Giá trị số không thấp hơn/cao hơn giới hạn |
| `@Positive`, `@PositiveOrZero` | Giá trị số dương hoặc không âm |
| `@Email` | Giá trị chuỗi có hình thức email theo kiểm tra của provider |
| `@Pattern` | Chuỗi khớp regular expression |
| `@Past`, `@Future` | Ngày/giờ nằm trước hoặc sau thời điểm hiện tại theo kiểu hỗ trợ |

Một điểm quan trọng: nhiều constraint không xem `null` là vi phạm. Ví dụ `@Email`, `@Size` và `@Positive` thường cho phép null để có thể kết hợp với `@NotNull` khi thuộc tính bắt buộc phải có giá trị.

```java
public record UpdateProfileRequest(
    @NotNull
    @Email
    String email,

    @NotNull
    @Positive
    Integer age
) {}
```

Nếu chỉ dùng `@Email`, một giá trị null có thể không tạo violation. Nếu trường bắt buộc, cần thêm `@NotNull`. `@NotBlank` và `@NotEmpty` đã bao gồm yêu cầu không null theo ngữ nghĩa riêng của chúng.

Không nên giả định hai constraint có tên gần nhau là tương đương. `@NotBlank` kiểm tra chuỗi chỉ chứa whitespace; `@NotEmpty` kiểm tra độ dài hoặc số phần tử; `@NotNull` chỉ kiểm tra null. Hãy chọn constraint đúng với hợp đồng.

## 6. Field access và property access

Constraint có thể được đặt trên field hoặc getter. Ví dụ field access:

```java
public class CustomerForm {
    @NotBlank
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }
}
```

Hoặc property access:

```java
public class CustomerForm {
    private String displayName;

    @NotBlank
    public String getDisplayName() {
        return displayName;
    }
}
```

Provider xác định cách truy cập thuộc tính theo vị trí khai báo và metadata của bean. Với JavaBeans, getter theo quy ước có thể được dùng làm property. Tránh đặt cùng constraint trên cả field lẫn getter nếu không có chủ đích, vì provider có thể đánh giá cả hai vị trí và tạo kết quả trùng hoặc khó hiểu.

Trong một hierarchy, metadata có thể đến từ lớp cha, interface hoặc lớp con theo quy tắc kế thừa của đặc tả. Khi override method, cần chú ý các quy tắc hợp nhất constraint trên executable; không nên tùy tiện làm mạnh thêm precondition của method ở lớp con.

## 7. Cascade validation với `@Valid`

Một object thường chứa các object con. Nếu chỉ gọi `validate` trên object gốc, provider không mặc nhiên kiểm tra toàn bộ object graph. Muốn đi tiếp sang một quan hệ, cần khai báo cascade bằng `@Valid`.

```java
public class Address {
    @NotBlank
    private String street;

    @NotBlank
    private String city;
}

public class RegistrationRequest {
    @NotBlank
    private String name;

    @Valid
    @NotNull
    private Address address;
}
```

Khi `validator.validate(registrationRequest)` được gọi, provider kiểm tra các constraint của `RegistrationRequest`. Nếu `address` có `@Valid`, provider tiếp tục kiểm tra các constraint của object `Address`. `@NotNull` trên `address` vẫn cần thiết nếu object con bắt buộc phải tồn tại; `@Valid` tự nó không có nghĩa là không null.

Cascade giúp mô tả hợp đồng theo cấu trúc object. Nó không có nghĩa mọi quan hệ trong domain model đều nên cascade. Chỉ đánh dấu những quan hệ mà hợp đồng của object gốc thực sự yêu cầu kiểm tra.

## 8. Container element constraints

Với collection, map, Optional hoặc container có generic, có thể đặt constraint trực tiếp lên kiểu phần tử bằng type-use annotation.

```java
public record CreateOrderRequest(
    @NotEmpty
    List<@NotNull @Valid OrderLineRequest> lines,

    Map<@NotBlank String, @NotNull @Positive Integer> quantities
) {}
```

Trong ví dụ:

- `@NotEmpty` yêu cầu danh sách `lines` có phần tử.
- `@NotNull` trên phần tử không cho phép một phần tử null.
- `@Valid` tiếp tục cascade vào từng `OrderLineRequest`.
- Key của map phải là chuỗi không trống.
- Value của map phải khác null và dương.

Container element validation cần value extractor phù hợp để provider đọc các giá trị bên trong container. Jakarta Bean Validation định nghĩa các extractor cho nhiều kiểu phổ biến; với container tùy chỉnh, ứng dụng có thể cần đăng ký `ValueExtractor`.

Type-use constraints giúp mô tả hợp đồng sát với kiểu generic hơn, thay vì phải tạo một validator thủ công chỉ để lặp qua từng phần tử. Cần bảo đảm phiên bản Java, API và provider hỗ trợ đúng loại container được dùng.

## 9. Custom constraint: khai báo quy tắc riêng của miền

Khi constraint có sẵn không diễn đạt đủ yêu cầu, ứng dụng có thể tạo annotation riêng. Ví dụ, mã khuyến mại cần khớp mẫu quy định:

```java
import jakarta.validation.Constraint;
import jakarta.validation.Payload;
import java.lang.annotation.Documented;
import java.lang.annotation.Retention;
import java.lang.annotation.Target;

import static java.lang.annotation.ElementType.FIELD;
import static java.lang.annotation.ElementType.PARAMETER;
import static java.lang.annotation.RetentionPolicy.RUNTIME;

@Documented
@Constraint(validatedBy = PromoCodeValidator.class)
@Target({ FIELD, PARAMETER })
@Retention(RUNTIME)
public @interface ValidPromoCode {
    String message() default "Mã khuyến mại không hợp lệ";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
```

Validator thực hiện điều kiện:

```java
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

public class PromoCodeValidator
        implements ConstraintValidator<ValidPromoCode, String> {

    @Override
    public boolean isValid(
            String value,
            ConstraintValidatorContext context) {
        if (value == null) {
            return true;
        }
        return value.matches("[A-Z]{3}-[0-9]{4}");
    }
}
```

`@Constraint` liên kết annotation với một hoặc nhiều validator. `message`, `groups` và `payload` là các thành phần bắt buộc theo hợp đồng constraint annotation. `isValid` nhận giá trị và context, trả `true` nếu hợp lệ.

Ví dụ cho phép null để tách trách nhiệm với `@NotNull`. Nếu mã khuyến mại bắt buộc, dùng `@NotNull` hoặc `@NotBlank` cùng `@ValidPromoCode`. Không nên để custom validator tự xử lý mọi điều kiện bắt buộc nếu có thể tái sử dụng constraint chuẩn.

Custom validator nên kiểm tra dữ liệu một cách xác định và không tạo tác dụng phụ. Tránh gọi dịch vụ bên ngoài, ghi database hoặc gửi thông báo trong `isValid`: provider có thể gọi validator nhiều lần, trong nhiều luồng hoặc trong những giai đoạn mà transaction chưa sẵn sàng. Nếu quy tắc cần dữ liệu động hoặc quyền truy cập, hãy cân nhắc tách thành application/domain service với hợp đồng rõ ràng.

## 10. Kiểm tra nhiều thuộc tính cùng lúc

Một số điều kiện phụ thuộc nhiều field, ví dụ ngày kết thúc phải sau ngày bắt đầu. Không thể diễn đạt chính xác điều kiện này bằng constraint chỉ trên một giá trị đơn lẻ. Có thể dùng class-level constraint:

```java
@ValidDateRange
public record BookingRequest(
    @NotNull LocalDate startDate,
    @NotNull LocalDate endDate
) {}
```

Validator nhận toàn bộ object:

```java
public class DateRangeValidator
        implements ConstraintValidator<ValidDateRange, BookingRequest> {

    @Override
    public boolean isValid(
            BookingRequest value,
            ConstraintValidatorContext context) {
        if (value == null
                || value.startDate() == null
                || value.endDate() == null) {
            return true;
        }

        return !value.endDate().isBefore(value.startDate());
    }
}
```

Đây là ví dụ rút gọn; annotation `@ValidDateRange` cần được định nghĩa tương tự custom constraint ở phần trước với target `TYPE`. Vì `startDate` và `endDate` đã có constraint riêng, validator class-level có thể bỏ qua khi một trong hai null để tránh báo lỗi trùng.

Nếu cần gắn violation vào một property cụ thể, `ConstraintValidatorContext` cho phép tắt default violation và tạo violation với property node tương ứng. Khi đó API có thể trả đường dẫn như `endDate` thay vì chỉ báo lỗi chung trên object.

Với quy tắc phụ thuộc nhiều đối tượng hoặc cần truy vấn dữ liệu, class-level constraint có thể trở nên khó bảo trì. Hãy cân nhắc domain service hoặc nghiệp vụ chuyên biệt thay vì biến Bean Validation thành nơi chứa toàn bộ logic miền.

## 11. Validation groups: cùng object, nhiều hợp đồng

Một object có thể được dùng trong nhiều tình huống. Khi tạo mới, email có thể bắt buộc; khi cập nhật một phần, một số trường có thể không cần xuất hiện. Validation groups cho phép chọn tập constraint cần đánh giá theo ngữ cảnh.

```java
public interface CreateChecks {}
public interface UpdateChecks {}

public class AccountCommand {
    @NotNull(groups = UpdateChecks.class)
    private Long id;

    @NotBlank(groups = CreateChecks.class)
    private String username;

    @Email(groups = { CreateChecks.class, UpdateChecks.class })
    private String email;
}
```

Gọi validation với group cụ thể:

```java
Set<ConstraintViolation<AccountCommand>> createErrors =
    validator.validate(command, CreateChecks.class);

Set<ConstraintViolation<AccountCommand>> updateErrors =
    validator.validate(command, UpdateChecks.class);
```

Constraint không khai báo group cụ thể thuộc `Default`. Khi chỉ gọi `validate(command)` thì provider kiểm tra group `Default`; không tự động chạy tất cả group do ứng dụng định nghĩa. Nếu một constraint cần áp dụng cho nhiều trường hợp, phải khai báo các group phù hợp hoặc dùng group sequence theo thiết kế.

Groups nên phản ánh các use case hoặc giai đoạn validation có ý nghĩa. Dùng quá nhiều group để mô phỏng mọi tổ hợp endpoint có thể làm hợp đồng khó đọc; đôi khi tách request DTO theo use case sẽ rõ hơn.

## 12. Group sequence: quy định thứ tự giữa các nhóm

Nếu muốn kiểm tra nhóm cơ bản trước, chỉ kiểm tra nhóm sâu hơn khi nhóm cơ bản không có lỗi, có thể định nghĩa group sequence:

```java
public interface BasicChecks {}
public interface BusinessShapeChecks {}

@GroupSequence({BasicChecks.class, BusinessShapeChecks.class})
public interface OrderedChecks {}
```

Khi gọi:

```java
validator.validate(command, OrderedChecks.class);
```

provider đánh giá các nhóm theo thứ tự sequence. Nếu nhóm trước có vi phạm, các nhóm sau trong sequence không được tiếp tục đánh giá. Đây là cơ chế điều khiển thứ tự validation được đặc tả; không nên dựa vào thứ tự annotation hoặc thứ tự field để đạt hiệu ứng tương tự.

Group sequence không thay thế việc thiết kế lỗi tốt. Nếu nhóm cơ bản và nhóm nghiệp vụ không thực sự cần tách giai đoạn, dùng một group đơn giản sẽ dễ hiểu hơn.

`@ConvertGroup` có thể chuyển group khi cascade sang object con, giúp object con dùng hợp đồng phù hợp với ngữ cảnh của object cha. Cần thiết kế chuyển đổi có chủ đích để tránh cascade chạy nhầm nhóm hoặc bỏ sót constraint.

## 13. Kiểm tra tham số và giá trị trả về của method

Bean Validation hỗ trợ khai báo constraint trên tham số và giá trị trả về của constructor hoặc method. Tuy nhiên, trong Java thuần, annotation không tự động chặn mọi lời gọi method. Cần gọi API executable validation hoặc dùng framework/interceptor tích hợp.

```java
public class TransferService {
    @NotNull
    public Receipt transfer(
            @NotNull @Positive Long sourceAccountId,
            @NotNull @Positive Long targetAccountId,
            @NotNull @Positive BigDecimal amount) {
        // Thực hiện nghiệp vụ chuyển tiền
        return new Receipt("TX-1001");
    }
}
```

Có thể kiểm tra tham số thủ công bằng `ExecutableValidator`:

```java
import jakarta.validation.executable.ExecutableValidator;
import java.lang.reflect.Method;

ExecutableValidator executable = validator.forExecutables();
Method method = TransferService.class.getMethod(
    "transfer", Long.class, Long.class, BigDecimal.class);

Object[] arguments = { 10L, 20L, new BigDecimal("-50") };

var parameterViolations = executable.validateParameters(
    transferService, method, arguments);
```

Sau khi method thực thi, ứng dụng có thể gọi `validateReturnValue(...)` để kiểm tra kết quả trả về nếu method có khai báo constraint tương ứng. API cũng có thao tác kiểm tra tham số constructor và giá trị trả về constructor.

Trong ứng dụng dùng CDI hoặc framework web/service, interceptor có thể tự gọi executable validation khi method được gọi qua proxy hoặc cơ chế tích hợp. Gọi trực tiếp method trên object thuần không bảo đảm interceptor chạy. Cần hiểu cách framework proxy, self-invocation và ranh giới method invocation ảnh hưởng đến validation.

## 14. Precondition, postcondition và giới hạn của Bean Validation

Constraint trên tham số có thể diễn đạt một phần precondition: method chỉ nhận giá trị thỏa điều kiện. Constraint trên return value diễn đạt một phần postcondition: kết quả trả về phải thỏa hợp đồng.

Tuy nhiên, Bean Validation không phải một hệ thống Design by Contract đầy đủ. Nó không tự diễn đạt mọi quan hệ giữa trạng thái trước và sau, không tự bảo đảm transaction rollback khi postcondition thất bại và không tự chứng minh method giữ invariant của domain.

Ví dụ, `@Positive amount` kiểm tra số tiền dương. Nó không chứng minh tài khoản nguồn có đủ số dư, tài khoản đích được phép nhận tiền hoặc hai thao tác ghi nợ/ghi có là nguyên tử. Những điều kiện đó cần domain logic, authorization, transaction và cơ chế đồng thời phù hợp.

Một contract đầy đủ có thể kết hợp:

- Bean Validation cho cấu trúc và điều kiện đầu vào/đầu ra có thể kiểm tra tại boundary.
- Domain model cho invariant phải luôn đúng trong suốt vòng đời đối tượng.
- Database constraint cho tính toàn vẹn cần được bảo vệ ngay tại nơi lưu trữ.
- Transaction và concurrency control cho các thay đổi cần tính nguyên tử và nhất quán.

## 15. ConstraintViolation cung cấp thông tin gì?

Khi validation thất bại, provider trả về các đối tượng `ConstraintViolation`. Mỗi violation có thể cung cấp:

- `getMessage()`: thông điệp đã được nội suy cho người đọc.
- `getMessageTemplate()`: template thông điệp trước khi nội suy.
- `getPropertyPath()`: đường dẫn đến property hoặc node gây lỗi.
- `getInvalidValue()`: giá trị không hợp lệ.
- `getRootBean()` và `getLeafBean()`: object gốc và object tại vị trí vi phạm.
- `getConstraintDescriptor()`: metadata của constraint gây lỗi.
- Với executable validation, có thể truy cập tham số hoặc giá trị trả về liên quan theo API tương ứng.

Ứng dụng thường chuyển violations thành response có cấu trúc:

```json
{
  "type": "validation_error",
  "errors": [
    {
      "field": "email",
      "code": "Email",
      "message": "Email không đúng định dạng"
    },
    {
      "field": "age",
      "code": "PositiveOrZero",
      "message": "Tuổi phải lớn hơn hoặc bằng 0"
    }
  ]
}
```

Đây là response minh họa của ứng dụng, không phải định dạng bắt buộc của Bean Validation. API không quy định HTTP status hay JSON schema cụ thể. Lớp web chịu trách nhiệm ánh xạ violation sang giao thức phù hợp.

Không nên trả `invalidValue` một cách máy móc. Giá trị đó có thể là mật khẩu, token, dữ liệu cá nhân hoặc nội dung nhạy cảm. Nên chỉ trả field, mã lỗi và thông điệp an toàn; log nội bộ cũng cần che dữ liệu nhạy cảm.

## 16. Message interpolation và thông điệp đa ngôn ngữ

Constraint annotation có thể cung cấp message template:

```java
@Size(min = 8, max = 30,
      message = "{account.password.size}")
String password;
```

Thông điệp có thể được đặt trong `ValidationMessages.properties`:

```properties
account.password.size=Password must contain between {min} and {max} characters.
```

Provider dùng message interpolator để thay placeholder như `{min}`, `{max}` và nội suy message theo bundle/locale được cấu hình. Ứng dụng có thể cung cấp bundle theo ngôn ngữ để trả thông điệp phù hợp với người dùng.

Message nên giúp người dùng sửa dữ liệu, không nên tiết lộ chi tiết nội bộ như tên bảng, câu SQL, secret hoặc cấu trúc hệ thống. Với API công khai, mã lỗi ổn định thường hữu ích hơn việc buộc client phân tích chuỗi thông điệp.

## 17. Tùy chỉnh ConstraintValidator và phụ thuộc ngoài

`ConstraintValidatorFactory` chịu trách nhiệm tạo validator instance. Trong môi trường tích hợp, provider/framework có thể hỗ trợ dependency injection để validator nhận dịch vụ cần thiết. Nhưng việc có thể inject một service không có nghĩa mọi quy tắc nên gọi database hoặc network trong `isValid`.

Một validator gọi database để kiểm tra email đã tồn tại có một vấn đề: kết quả có thể lỗi thời ngay sau khi validation kết thúc. Hai request đồng thời đều có thể thấy email chưa tồn tại và cùng vượt qua validation. Nếu database không có unique constraint, cả hai có thể ghi trùng.

Vì vậy:

- Kiểm tra hình thức và miền giá trị thuần túy phù hợp với Bean Validation.
- Kiểm tra phụ thuộc dữ liệu hiện tại có thể dùng application/domain service.
- Điều kiện duy nhất hoặc toàn vẹn cần được bảo vệ ở database bằng unique/check/foreign key phù hợp.
- Nếu validator phụ thuộc clock, dùng cơ chế `ClockProvider` thay vì gọi trực tiếp system clock để có thể kiểm thử và cấu hình thời gian nhất quán.

Validator nên tránh trạng thái mutable dùng chung và tác dụng phụ. Provider quản lý vòng đời validator; đừng giả định một validator được tạo mới cho mỗi lần gọi hoặc chỉ được gọi một lần.

## 18. Tích hợp với persistence và lifecycle

Một số persistence provider có thể tích hợp Bean Validation vào lifecycle của entity, ví dụ kiểm tra trước khi persist hoặc update theo cấu hình và nhóm tương ứng. Tuy nhiên, hành vi phụ thuộc JPA/provider, cấu hình và loại thao tác. Không nên giả định mọi lần gán field hoặc mọi câu SQL đều tự chạy validation.

Bulk update bằng JPQL hoặc SQL trực tiếp thường không đi qua lifecycle của từng entity như thao tác persist/update entity thông thường. Vì vậy, validation ở entity lifecycle không thay thế database constraints. Nếu dữ liệu có thể được ghi từ nhiều ứng dụng hoặc nhiều đường truy cập, database vẫn cần bảo vệ các invariant quan trọng.

Cần tránh hai kiểu thiết kế:

- Chỉ kiểm tra DTO đầu vào nhưng để domain object có thể rơi vào trạng thái bất hợp lệ qua đường gọi nội bộ khác.
- Chỉ dựa vào annotation trên entity nhưng quên rằng batch, bulk SQL hoặc dịch vụ khác có thể bỏ qua đường thực thi đó.

Hợp đồng phải được đặt tại đúng boundary và được bảo vệ ở tầng có thẩm quyền đối với dữ liệu.

## 19. Bean Validation và các lớp kiểm tra khác

Không phải mọi điều kiện đều nên viết thành Bean Validation constraint.

| Lớp kiểm tra | Ví dụ | Nơi phù hợp |
|---|---|---|
| Structural validation | Trường bắt buộc, độ dài, định dạng, số dương | DTO/API boundary và Bean Validation |
| Cross-field validation | Ngày kết thúc sau ngày bắt đầu | Class-level constraint hoặc domain validator |
| Domain invariant | Đơn đã thanh toán không được sửa dòng hàng | Domain model/service |
| Authorization | Người dùng có quyền sửa tài khoản này không? | Security/application service |
| State-dependent business rule | Hạn mức còn đủ tại thời điểm giao dịch không? | Domain/application service và transaction |
| Referential integrity | Khóa ngoại phải trỏ tới bản ghi tồn tại | Database foreign key |
| Uniqueness under concurrency | Email không trùng giữa hai request đồng thời | Database unique constraint, kết hợp kiểm tra sớm nếu cần |

Bean Validation phù hợp với các điều kiện có thể mô tả và đánh giá trên giá trị hoặc object graph hiện có. Nó không tự giải quyết race condition, quyền truy cập hoặc tính nguyên tử của transaction.

## 20. Kiểm thử validation theo từng cấp

Một bộ kiểm thử tốt xác nhận cả constraint riêng lẻ, cascade, groups và điểm tích hợp:

1. **Constraint unit tests:** giá trị biên, null, chuỗi rỗng, whitespace, min/max và định dạng sai.
2. **Custom validator tests:** trường hợp hợp lệ, không hợp lệ và null theo hợp đồng.
3. **Object graph tests:** cascade qua `@Valid`, collection, map và container element.
4. **Group tests:** constraint chỉ chạy trong group tương ứng; group sequence dừng đúng khi nhóm trước có lỗi.
5. **Executable tests:** tham số và return value được kiểm tra qua `ExecutableValidator`.
6. **Integration tests:** framework thực sự gọi validation tại HTTP/controller/service boundary như cấu hình.
7. **Error mapping tests:** property path, mã lỗi, message locale và response không lộ dữ liệu nhạy cảm.
8. **Concurrency tests:** quy tắc uniqueness hoặc giới hạn phụ thuộc database được bảo vệ dù nhiều request cùng chạy.

Ví dụ kiểm tra một object:

```java
Set<ConstraintViolation<CreateAccountRequest>> violations =
    validator.validate(new CreateAccountRequest(
        " ", "wrong-format", -1));

assertThat(violations)
    .extracting(v -> v.getPropertyPath().toString())
    .contains("username", "email", "age");
```

Không nên chỉ assert số lượng violation nếu thứ tự hoặc tập constraint có thể thay đổi theo cấu hình. Nên kiểm tra property path và loại điều kiện quan trọng. Nếu message được nội suy theo locale, kiểm thử locale một cách tường minh.

## 21. Hiệu năng và trách nhiệm của provider

Validation thường chạy ở boundary của request hoặc trong một số lifecycle. Chi phí phụ thuộc số lượng constraint, kích thước object graph, cascade depth, container elements và custom validator.

Provider có thể cache metadata đã phân tích để tránh quét annotation lặp lại. Vì vậy, tạo factory một lần và tái sử dụng validator thường hiệu quả hơn tạo mới cho mỗi object. Ứng dụng cũng nên:

- Tránh cascade vào object graph lớn không cần thiết.
- Không thực hiện I/O hoặc truy vấn database trong constraint validator thuần túy.
- Giới hạn độ sâu và kích thước dữ liệu đầu vào ở boundary.
- Tránh lặp lại cùng một validation ở nhiều lớp nếu không có lý do về bảo vệ invariant.
- Đo chi phí bằng profiling trên request và object graph thực tế.

Một số provider có tùy chọn fail-fast để dừng ngay khi gặp vi phạm đầu tiên. Đây thường là tính năng mở rộng riêng của provider, không phải hành vi portable mà mọi ứng dụng có thể giả định. Nếu client cần tất cả lỗi để sửa form, không nên bật chế độ này mà chưa hiểu ảnh hưởng.

## 22. Những lỗi thiết kế thường gặp

- **Cho rằng annotation tự chạy:** annotation chỉ cung cấp metadata; cần điểm gọi validation hoặc integration thực sự.
- **Dùng `@Valid` như `@NotNull`:** cascade không bắt buộc object con phải tồn tại.
- **Dùng `@Email` để xác minh email tồn tại:** constraint chỉ kiểm tra hình thức.
- **Nhét truy vấn database vào validator:** kết quả có thể lỗi thời và tạo race condition.
- **Dùng groups thay cho nhiều DTO trong mọi tình huống:** hợp đồng trở nên khó hiểu nếu có quá nhiều tổ hợp.
- **Dựa vào thứ tự constraint:** thứ tự đánh giá thông thường không phải hợp đồng; dùng group sequence khi cần thứ tự.
- **Chỉ validate ở web layer:** các đường gọi nội bộ có thể bỏ qua boundary đó.
- **Chỉ validate ở ứng dụng:** dữ liệu ghi từ batch hoặc dịch vụ khác vẫn có thể vi phạm; cần database constraints cho invariant quan trọng.
- **Trả invalid value ra API:** có thể làm lộ mật khẩu, token hoặc dữ liệu cá nhân.
- **Dùng lẫn `javax.validation` và `jakarta.validation`:** API/provider không tương thích có thể không nhận metadata như mong muốn.

## 23. Cách đọc một hợp đồng Bean Validation

Khi xem một bean hoặc request DTO, hãy lần lượt xác định:

1. Constraint nào được khai báo trên class, field, getter, tham số hoặc return value?
2. Mỗi constraint có cho phép null không? Có cần kết hợp `@NotNull` không?
3. Provider nào đang triển khai API và phiên bản package là `javax` hay `jakarta`?
4. Ai gọi `Validator.validate` hoặc executable validation? Framework integration nào tham gia?
5. Object graph nào được cascade qua `@Valid`?
6. Container element và value extractor nào được kiểm tra?
7. Group nào được chạy và có group sequence hay group conversion không?
8. Custom validator có thuần, xác định và không tạo side effect không?
9. Violation được ánh xạ thành lỗi ứng dụng/API như thế nào?
10. Những invariant nào còn cần domain logic, authorization, transaction hoặc database constraint?

Bean Validation tạo một hợp đồng có thể đọc và tái sử dụng bằng cách đặt điều kiện cạnh kiểu dữ liệu. API định nghĩa cách khai báo và yêu cầu validation; provider chịu trách nhiệm diễn giải metadata, gọi validator, cascade và tạo violations; framework quyết định khi nào validation được kích hoạt; ứng dụng quyết định cách xử lý kết quả. Phân biệt đúng các trách nhiệm này giúp tránh kỳ vọng rằng annotation tự bảo vệ mọi đường đi dữ liệu, đồng thời đặt từng loại kiểm tra vào đúng tầng có thể bảo đảm nó.
