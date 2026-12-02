# Thiết kế DTO và kiểm tra hợp lệ trước khi truy cập dữ liệu

## Bối cảnh

Trong ứng dụng Spring Boot dùng Spring Data KeyValue, dữ liệu thường đi từ HTTP request qua controller và service rồi mới tới `KeyValueTemplate`, repository và adapter. Nếu nhận trực tiếp entity từ request, client có thể gửi những field mà API không định cho phép thay đổi, bỏ qua quy tắc nghiệp vụ hoặc đưa dữ liệu sai định dạng vào store.

DTO (Data Transfer Object) tạo một hợp đồng rõ ràng giữa API và tầng ứng dụng. Bean Validation giúp kiểm tra hợp đồng đó trước khi service thực hiện thao tác đọc/ghi. Với Map adapter, store trong bộ nhớ không tự áp đặt schema hay ràng buộc dữ liệu như một số database; vì vậy, validation ở ranh giới ứng dụng đặc biệt quan trọng.

Module `SPRING_DATA_KEY_VALUE` tập trung vào entity, keyspace, `KeyValueTemplate`, repository, lưu trữ Map, truy vấn và tích hợp ứng dụng. Bài này hướng dẫn thiết kế request/command/response DTO, kiểm tra dữ liệu ở controller và service, xử lý validation lồng nhau và liên trường, giới hạn truy vấn đầu vào, ánh xạ lỗi và kiểm thử để bảo đảm request không hợp lệ bị chặn trước khi truy cập dữ liệu.

## 1. Vì sao không nhận entity trực tiếp từ request?

Entity là mô hình lưu trữ và mapping của Spring Data. DTO là mô hình trao đổi dữ liệu qua API. Hai mô hình có thể chứa một số field giống nhau nhưng phục vụ mục đích khác nhau.

Giả sử entity có các thuộc tính:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String fullName;
    private String email;
    private int age;
    private boolean active;
    private String internalNote;

    // Constructor, getter và setter được lược bớt.
}
```

Nếu controller nhận thẳng `Customer`:

```java
@PostMapping("/customers")
public Customer create(@RequestBody Customer customer) {
    return repository.save(customer);
}
```

client có thể gửi `id`, `active` hoặc `internalNote` dù API tạo khách hàng không nên cho phép client tự quyết định các field đó. Đây là rủi ro mass assignment: dữ liệu đầu vào có thể ghi đè trạng thái nội bộ nếu object được bind trực tiếp.

DTO giúp khai báo đúng các field được phép nhận, ví dụ chỉ nhận tên, email và tuổi. Service tự tạo ID, trạng thái mặc định và các field nội bộ. Entity vì thế vẫn thuộc quyền kiểm soát của ứng dụng.

## 2. Phân biệt request DTO, command và response DTO

Các DTO có thể được tổ chức theo mục đích:

| Loại | Hướng dữ liệu | Mục đích |
| --- | --- | --- |
| Request DTO | Client → Controller | Mô tả payload và validation của HTTP API |
| Command | Controller → Service | Thể hiện ý định nghiệp vụ cần thực hiện |
| Response DTO | Service → Client | Chỉ trả các field API cho phép công khai |

Trong ứng dụng nhỏ, request DTO và command có thể dùng chung một kiểu. Khi quy tắc API khác với quy tắc nghiệp vụ hoặc có nhiều adapter/API, tách hai kiểu giúp tránh để annotation HTTP chi phối tầng service.

Response DTO cũng không nên trả entity trực tiếp. Việc ánh xạ riêng giúp ứng dụng kiểm soát field nào được công khai, tránh lộ internal note, version nội bộ hoặc metadata của store.

## 3. Khai báo DTO với Bean Validation

Với Spring Boot 3 và Jakarta Validation, có thể dùng record để định nghĩa request bất biến:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateCustomerRequest(
        @NotBlank(message = "Tên khách hàng không được để trống")
        @Size(max = 120, message = "Tên khách hàng tối đa 120 ký tự")
        String fullName,

        @NotBlank(message = "Email là bắt buộc")
        @Email(message = "Email không đúng định dạng")
        @Size(max = 254, message = "Email quá dài")
        String email,

        @Min(value = 18, message = "Khách hàng phải từ 18 tuổi")
        @Max(value = 120, message = "Tuổi vượt giới hạn")
        int age) {
}
```

Các annotation mô tả quy tắc ngay cạnh field:

- `@NotNull`: giá trị không được là null.
- `@NotBlank`: chuỗi không được null, rỗng hoặc chỉ chứa khoảng trắng.
- `@NotEmpty`: chuỗi, collection hoặc map không được null/rỗng.
- `@Size`: giới hạn độ dài chuỗi hoặc kích thước collection.
- `@Email`: kiểm tra hình dạng địa chỉ email theo validator.
- `@Min`, `@Max`: giới hạn giá trị số.
- `@Positive`, `@PositiveOrZero`: ràng buộc dấu của số.
- `@Pattern`: giới hạn chuỗi theo regular expression.

`@Email` kiểm tra hình dạng chuỗi theo validator; nó không xác nhận mailbox có thật, có thể nhận thư hoặc thuộc về người dùng. Nếu email là định danh nghiệp vụ, cần thêm quy trình xác minh riêng.

Với field bắt buộc kiểu số hoặc boolean, cân nhắc dùng wrapper như `Integer` hoặc `Boolean` nếu cần phân biệt “client không gửi field” với giá trị `0` hoặc `false`. Primitive không thể biểu diễn null; khi deserialize, field bị thiếu thường nhận giá trị mặc định của primitive.

Spring Boot 2 thường dùng namespace `javax.validation.*`; Spring Boot 3 trở lên dùng `jakarta.validation.*`. Chọn import đúng với major version của ứng dụng và không trộn hai namespace trong cùng một DTO.

## 4. Kích hoạt validation tại controller

Đặt `@Valid` trên request body để Spring MVC chạy Bean Validation trước khi gọi method controller:

```java
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CustomerController {

    private final CustomerService customerService;

    CustomerController(CustomerService customerService) {
        this.customerService = customerService;
    }

    @PostMapping("/customers")
    @ResponseStatus(HttpStatus.CREATED)
    CustomerResponse create(
            @Valid @RequestBody CreateCustomerRequest request) {
        return customerService.create(request);
    }
}
```

Nếu request không thỏa ràng buộc, Spring MVC tạo lỗi validation và không gọi phần thân method controller theo luồng binding/validation thông thường. Do đó, service không được gọi và repository/KeyValueTemplate chưa bị truy cập.

Để Bean Validation hoạt động, project cần có implementation provider, thường được đưa vào bằng starter validation của Spring Boot:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

Nếu thiếu provider, annotation vẫn biên dịch khi API có mặt nhưng validation runtime có thể không được kích hoạt như mong đợi. Kiểm tra dependency graph và integration test của endpoint.

## 5. Tách mapping DTO khỏi entity

Service nhận dữ liệu đã được kiểm tra, sau đó ánh xạ sang entity. Ví dụ:

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@Service
public class CustomerService {

    private final KeyValueOperations operations;

    public CustomerService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public CustomerResponse create(CreateCustomerRequest request) {
        String id = UUID.randomUUID().toString();

        Customer customer = new Customer(
                id,
                request.fullName().trim(),
                request.email().trim().toLowerCase(java.util.Locale.ROOT),
                request.age(),
                true);

        Customer saved = operations.insert(id, customer);

        return new CustomerResponse(
                saved.getId(),
                saved.getFullName(),
                saved.getEmail(),
                saved.getAge(),
                saved.isActive());
    }
}
```

`operations.insert(id, customer)` thể hiện ý định tạo mới và tránh phụ thuộc vào việc `save` phân loại entity mới theo ID hay version. Với Map adapter, `insert` báo duplicate nếu key đã tồn tại. Trong trường hợp ID là UUID mới, xung đột rất hiếm nhưng vẫn nên để adapter xử lý đúng contract.

Response DTO:

```java
public record CustomerResponse(
        String id,
        String fullName,
        String email,
        int age,
        boolean active) {
}
```

Ví dụ giả định entity có constructor và getter tương ứng. Mapping được thực hiện rõ ràng để service quyết định ID, trạng thái mặc định và chuẩn hóa email trước khi ghi.

## 6. Validation phải phù hợp với chuẩn hóa dữ liệu

Nhiều ứng dụng chuẩn hóa dữ liệu trước khi lưu, chẳng hạn trim khoảng trắng hoặc chuyển email về chữ thường. Quy tắc validation phải nhất quán với chính sách chuẩn hóa.

Một pipeline có thể gồm:

1. Kiểm tra payload có đúng cấu trúc và kiểu dữ liệu không.
2. Kiểm tra các ràng buộc cơ bản như required, length và format.
3. Chuẩn hóa theo quy tắc đã công bố.
4. Kiểm tra các ràng buộc nghiệp vụ trên giá trị chuẩn hóa.
5. Chuyển thành entity và thực hiện thao tác dữ liệu.

Ví dụ, nếu email được chuẩn hóa bằng trim và lowercase, uniqueness check phải dùng giá trị đã chuẩn hóa. Nếu validation `@Email` chạy trước khi trim, email có khoảng trắng ở hai đầu có thể bị từ chối; đây có thể là chính sách đúng hoặc cần một bước canonicalization rõ ràng trước validation. Không nên âm thầm thay đổi input theo cách client không dự đoán được.

Một cách an toàn là quy định API yêu cầu email không có khoảng trắng đầu/cuối, validate trực tiếp rồi canonicalize trước khi lưu. Nếu muốn tự động trim trước khi validation, hãy triển khai bước binding/normalization có kiểm thử và bảo đảm thông báo lỗi phản ánh đúng giá trị được xử lý.

## 7. Validation cho DTO lồng nhau và collection

Nếu request chứa địa chỉ hoặc danh sách tag, dùng `@Valid` để kích hoạt validation lồng nhau:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Size;
import java.util.List;

public record AddressRequest(
        @NotBlank
        @Size(max = 80)
        String city,

        @NotBlank
        @Size(max = 20)
        String postalCode) {
}

public record CreateCustomerWithAddressRequest(
        @NotBlank @Size(max = 120) String fullName,
        @NotBlank @jakarta.validation.constraints.Email String email,
        @Valid AddressRequest address,
        @NotEmpty @Size(max = 20)
        List<@NotBlank @Size(max = 40) String> tags) {
}
```

`@Valid` trên `address` yêu cầu validator đi sâu vào object con. Type-use constraints trên phần tử list kiểm tra từng tag, trong khi `@Size(max = 20)` giới hạn số lượng phần tử.

Nếu địa chỉ là bắt buộc, thêm `@NotNull` bên cạnh `@Valid`. `@Valid` tự nó không có nghĩa object phải tồn tại; nó chỉ yêu cầu cascade validation khi object khác null.

Không nên nhận collection không giới hạn từ client. Một payload chứa hàng trăm nghìn phần tử có thể tiêu tốn bộ nhớ trước khi service truy cập store. Giới hạn số phần tử, kích thước chuỗi và tổng request body ở cả DTO lẫn cấu hình HTTP phù hợp.

## 8. Validation liên trường

Một số quy tắc phụ thuộc nhiều field, ví dụ `startDate` phải trước `endDate`, hoặc ít nhất một trong `email` và `phone` phải được cung cấp. Có thể dùng class-level constraint với validator riêng.

Annotation:

```java
import jakarta.validation.Constraint;
import jakarta.validation.Payload;
import java.lang.annotation.Documented;
import java.lang.annotation.Retention;
import java.lang.annotation.Target;

import static java.lang.annotation.ElementType.TYPE;
import static java.lang.annotation.RetentionPolicy.RUNTIME;

@Documented
@Target(TYPE)
@Retention(RUNTIME)
@Constraint(validatedBy = DateRangeValidator.class)
public @interface ValidDateRange {
    String message() default "Ngày bắt đầu phải trước ngày kết thúc";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
```

Validator:

```java
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

public class DateRangeValidator
        implements ConstraintValidator<ValidDateRange, DateRangeRequest> {

    @Override
    public boolean isValid(
            DateRangeRequest value,
            ConstraintValidatorContext context) {

        if (value == null || value.startDate() == null || value.endDate() == null) {
            return true;
        }

        return value.startDate().isBefore(value.endDate());
    }
}
```

DTO:

```java
import jakarta.validation.constraints.NotNull;
import java.time.LocalDate;

@ValidDateRange
public record DateRangeRequest(
        @NotNull LocalDate startDate,
        @NotNull LocalDate endDate) {
}
```

Validator trả `true` khi một trong hai field null để các constraint `@NotNull` báo lỗi riêng. Nhờ vậy, lỗi “thiếu ngày” không bị che bởi lỗi so sánh ngày. Với quy tắc phức tạp hơn, có thể gắn violation vào một property cụ thể bằng `ConstraintValidatorContext`.

## 9. Validation ở service boundary

Controller validation bảo vệ HTTP endpoint, nhưng service có thể được gọi từ message consumer, scheduled job, command line hoặc service khác. Nếu quy tắc phải đúng với mọi caller, hãy bảo vệ thêm tại service boundary.

Spring method validation có thể được bật bằng `@Validated` trên bean và Bean Validation provider:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.stereotype.Service;
import org.springframework.validation.annotation.Validated;

@Service
@Validated
public class CustomerApplicationService {

    public void updateEmail(
            @NotBlank String customerId,
            @Valid UpdateCustomerEmailCommand command) {
        // Chỉ truy cập repository sau khi method validation thành công.
    }
}
```

Ví dụ command:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

public record UpdateCustomerEmailCommand(
        @NotBlank @Email String email) {
}
```

Method validation dựa trên proxy của Spring; lời gọi nội bộ từ method này sang method khác trong cùng object (self-invocation) có thể không đi qua proxy và không kích hoạt validation. Nếu validation là invariant bắt buộc, có thể gọi validator rõ ràng trong service hoặc tổ chức bean boundary để tránh phụ thuộc vào self-invocation.

Không phải mọi validation đều có thể hoàn tất trước mọi truy cập dữ liệu. Kiểm tra cú pháp, định dạng, miền giá trị và quan hệ giữa field có thể làm trước khi đọc store. Nhưng kiểm tra phụ thuộc trạng thái hiện tại, như “email đã được dùng chưa?” hoặc “khách hàng có tồn tại không?”, cần đọc store. Hãy phân biệt validation đầu vào với kiểm tra nghiệp vụ phụ thuộc dữ liệu.

## 10. Kiểm tra ID trước khi truy cập KeyValue store

ID từ path variable hoặc request cần được kiểm tra trước khi gọi repository/template:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

public record CustomerIdRequest(
        @NotBlank
        @Pattern(regexp = "[A-Za-z0-9-]{1,64}")
        String id) {
}
```

Với endpoint dùng path variable, có thể dùng constraint trên tham số controller khi method validation được bật:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@Validated
@RestController
public class CustomerLookupController {

    private final CustomerService customerService;

    CustomerLookupController(CustomerService customerService) {
        this.customerService = customerService;
    }

    @GetMapping("/customers/{id}")
    CustomerResponse get(
            @PathVariable @NotBlank @Size(max = 64) String id) {
        return customerService.getById(id);
    }
}
```

Quy tắc pattern phải phản ánh định dạng ID thật. Nếu ID là UUID, dùng parser UUID và trả lỗi rõ ràng thay vì dùng regex quá rộng. Không dùng ID null/rỗng để biểu diễn “không tìm thấy”; ID hợp lệ nhưng không có value là một trường hợp khác, thường được ánh xạ thành 404.

Snippet dùng class-level `@Validated` để minh họa proxy-based method validation. Với Spring Framework 6.1 trở lên, nếu muốn dùng built-in MVC method validation và nhận `HandlerMethodValidationException`, bỏ `@Validated` ở controller; các constraint trên tham số handler sẽ được MVC xử lý. Nếu giữ `@Validated`, proxy method validation có thể xử lý trước và exception sẽ theo cơ chế method validation của proxy.

## 11. Giới hạn filter, sort và paging

Request tìm kiếm cũng cần DTO và validation. Ví dụ:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Size;

public record CustomerSearchRequest(
        @Size(max = 254) String email,
        Boolean active,
        @Min(18) @Max(120) Integer minimumAge,
        @Min(0) Integer page,
        @Min(1) @Max(100) Integer size,
        CustomerSortField sortBy,
        SortDirection direction) {
}

enum CustomerSortField {
    EMAIL, AGE, FULL_NAME
}

enum SortDirection {
    ASC, DESC
}
```

Enum giới hạn các giá trị sort field và direction mà API chấp nhận. Khi tạo `Sort` hoặc Querydsl `OrderSpecifier`, service ánh xạ enum sang property/path cố định. Không truyền trực tiếp tên property do client cung cấp vào query expression.

Giới hạn page size giúp tránh request vô tình đọc toàn bộ keyspace. Với Map adapter, filter/sort/page có thể được xử lý trong bộ nhớ; page size nhỏ không nhất thiết có nghĩa adapter chỉ duyệt đúng số phần tử tương ứng. Nếu cần hiệu năng ổn định ở tập dữ liệu lớn, hãy đánh giá backend có index và paging phía server.

## 12. Kiểm tra nghiệp vụ cần truy cập store

Một số quy tắc chỉ có thể xác nhận bằng cách đọc dữ liệu hiện tại:

- Email đã tồn tại trong keyspace `customers` chưa?
- Entity có ID đó có tồn tại để cập nhật không?
- Trạng thái hiện tại có cho phép chuyển sang trạng thái mới không?
- Số lượng bản ghi đã đạt quota chưa?

Hãy thực hiện validation thuần dữ liệu trước, rồi mới đọc store để kiểm tra các quy tắc phụ thuộc trạng thái. Ví dụ:

```java
public CustomerResponse updateEmail(String id, UpdateCustomerEmailCommand command) {
    validateId(id);
    validateEmail(command.email());

    Customer customer = operations.findById(id, Customer.class)
            .orElseThrow(() -> new CustomerNotFoundException(id));

    String normalizedEmail = command.email()
            .trim()
            .toLowerCase(java.util.Locale.ROOT);

    customer.setEmail(normalizedEmail);
    Customer saved = operations.update(customer);

    return mapper.toResponse(saved);
}
```

`validateId` và `validateEmail` cần chạy trước `findById`, nên request sai định dạng không tạo truy cập store. Việc xác nhận customer tồn tại cần đọc store. Nếu kiểm tra uniqueness rồi ghi, vẫn có race condition khi nhiều request cùng tạo/cập nhật một email; cần cơ chế unique/atomic của backend hoặc đồng bộ phù hợp nếu nghiệp vụ yêu cầu bảo đảm tuyệt đối.

## 13. Ánh xạ lỗi validation thành HTTP response

Không nên trả stack trace hoặc exception nội bộ cho client. Dùng `@RestControllerAdvice` để chuẩn hóa lỗi:

```java
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<Map<String, Object>> handleValidation(
            MethodArgumentNotValidException exception) {

        Map<String, String> errors = exception.getBindingResult()
                .getFieldErrors()
                .stream()
                .collect(Collectors.toMap(
                        error -> error.getField(),
                        error -> error.getDefaultMessage(),
                        (first, second) -> first));

        return ResponseEntity.badRequest().body(Map.of(
                "status", 400,
                "error", "VALIDATION_FAILED",
                "fieldErrors", errors));
    }
}
```

Đây là ví dụ cho lỗi binding/validation request body. Với Spring Framework 6.1 trở lên, method validation ở controller có thể được biểu diễn bằng `HandlerMethodValidationException`; service method validation có thể phát `ConstraintViolationException`. Hãy xử lý các loại exception phù hợp với phiên bản và cơ chế validation thực tế của ứng dụng.

Quy ước HTTP thường dùng:

| Tình huống | HTTP status gợi ý | Mã lỗi ứng dụng |
| --- | --- | --- |
| Payload sai định dạng hoặc thiếu field bắt buộc | 400 Bad Request | `VALIDATION_FAILED` |
| ID hợp lệ nhưng entity không tồn tại | 404 Not Found | `CUSTOMER_NOT_FOUND` |
| Tạo entity với key đã tồn tại | 409 Conflict | `DUPLICATE_CUSTOMER` |
| Caller không có quyền thao tác | 403 Forbidden | `ACCESS_DENIED` |
| Store tạm thời không khả dụng | 503 Service Unavailable | `STORE_UNAVAILABLE` |

Không dùng HTTP 400 cho mọi lỗi backend. Validation đầu vào, duplicate key, not found và lỗi hạ tầng có nguyên nhân khác nhau nên cần phản hồi khác nhau.

## 14. Validation group khi có nhiều use case

Một entity hoặc DTO có thể được dùng trong nhiều luồng, nhưng không nên gom tất cả quy tắc vào một nhóm annotation nếu create và update có yêu cầu khác nhau. Bean Validation hỗ trợ groups để áp dụng các constraint theo use case.

Ví dụ khai báo marker interface:

```java
import jakarta.validation.groups.Default;

public interface CreateOperation extends Default {
}

public interface UpdateOperation extends Default {
}
```

DTO:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Null;
import jakarta.validation.constraints.Size;

public record CustomerMutationRequest(
        @Null(groups = CreateOperation.class)
        @NotBlank(groups = UpdateOperation.class)
        String id,

        @NotBlank
        @Size(max = 120)
        String fullName) {
}
```

Khi dùng groups, cần chọn group khi gọi validation bằng `@Validated(CreateOperation.class)` hoặc `@Validated(UpdateOperation.class)`. Các constraint không khai báo group tường minh thuộc `Default`; nếu chỉ kích hoạt một group tùy chỉnh, các constraint `Default` không tự động được áp dụng trừ khi group sequence/kế thừa được thiết kế tương ứng. Với API rõ ràng, hai DTO riêng cho create và update thường dễ hiểu hơn một DTO có nhiều group.

## 15. Kiểm thử để bảo đảm validation xảy ra trước truy cập dữ liệu

Không chỉ kiểm tra response 400; cần xác nhận repository hoặc `KeyValueOperations` không bị gọi khi input không hợp lệ.

Ví dụ unit test controller/service với mock:

```java
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(CustomerController.class)
class CustomerControllerValidationTest {

    @Autowired
    private MockMvc mvc;

    @MockBean
    private CustomerService customerService;

    @Test
    void rejectsInvalidEmailBeforeCallingService() throws Exception {
        mvc.perform(post("/customers")
                .contentType("application/json")
                .content("""
                        {
                          "fullName": "An Nguyen",
                          "email": "not-an-email",
                          "age": 25
                        }
                        """))
                .andExpect(status().isBadRequest());

        verify(customerService, never()).create(
                org.mockito.ArgumentMatchers.any());
    }
}
```

Ví dụ dùng text block nên cần Java 15 trở lên. Với Spring Boot 3.4 trở lên, `@MockBean` đã bị deprecated để chuyển sang cơ chế bean override mới; dùng annotation phù hợp với phiên bản project. Test slice cũng cần import cấu hình MVC/validation cần thiết.

Nên có thêm test cho:

- Field bắt buộc null, rỗng và chỉ chứa khoảng trắng.
- Chuỗi vượt `@Size`.
- Giá trị số ngoài miền cho phép.
- Nested DTO và từng phần tử collection.
- Quy tắc liên trường.
- ID sai định dạng bị chặn trước `findById`.
- Page size vượt giới hạn bị từ chối trước truy vấn.
- Email chuẩn hóa nhất quán khi kiểm tra uniqueness và lưu.
- Lỗi duplicate/not found được ánh xạ khác lỗi validation.

## 16. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Nhận entity trực tiếp từ request | Client có thể ghi field nội bộ hoặc ID | Dùng request DTO với allowlist field |
| Có annotation nhưng thiếu `@Valid` | Constraint trên request body không được chạy tại boundary | Đặt `@Valid` và kiểm thử endpoint |
| Chỉ validate ở controller | Caller khác có thể bỏ qua validation | Bảo vệ invariant ở service boundary khi cần |
| Nghĩ `@Valid` đồng nghĩa bắt buộc | Object null có thể không cascade validation | Kết hợp `@NotNull` và `@Valid` |
| Dùng primitive cho field tùy chọn | Không phân biệt thiếu field với 0/false | Dùng wrapper type và constraint phù hợp |
| Cho phép filter/sort/paging không giới hạn | Tốn heap và CPU, đặc biệt với Map adapter | Allowlist và giới hạn page/filter size |
| Tự ghép property vào query từ request | Có thể tạo query expression ngoài dự kiến | Ánh xạ enum sang property/path cố định |
| Chỉ kiểm tra email đã tồn tại trước khi ghi | Race condition giữa check và write | Dùng unique/atomic primitive nếu backend hỗ trợ |
| Trả entity trực tiếp | Lộ field nội bộ và coupling với mapping | Dùng response DTO |
| Cho rằng Map adapter tự validate schema | Dữ liệu sai có thể đi thẳng vào store | Validate ở application boundary và service |

## 17. Quy trình tích hợp đề xuất

```mermaid
flowchart TD
    A[HTTP request] --> B[Deserialize request DTO]
    B --> C[Bean Validation]
    C -->|Không hợp lệ| D[400 Validation response]
    C -->|Hợp lệ| E[Map DTO thành command]
    E --> F[Service validation và authorization]
    F -->|Sai quy tắc thuần dữ liệu| G[Business validation error]
    F -->|Cần kiểm tra trạng thái| H[Đọc KeyValue repository/store]
    H --> I[Áp dụng quy tắc nghiệp vụ]
    I --> J[Map command thành entity]
    J --> K[KeyValueTemplate / Repository]
    K --> L[Map entity thành response DTO]
    L --> M[HTTP response]
```

Luồng này giúp phân biệt validation có thể thực hiện trước khi truy cập store với kiểm tra nghiệp vụ cần trạng thái hiện tại. Các constraint thuần dữ liệu nên chạy càng sớm càng tốt; việc đọc store chỉ diễn ra sau khi request vượt qua validation cơ bản.

## Kết luận

DTO xác định chính xác dữ liệu API được phép nhận và trả về. Bean Validation giúp kiểm tra cấu trúc, định dạng, miền giá trị, object lồng nhau và quan hệ giữa các field trước khi service truy cập repository hoặc `KeyValueTemplate`. Service tiếp tục bảo vệ các invariant nghiệp vụ cho những caller không đi qua HTTP controller.

Với Spring Data KeyValue và Map adapter, không nên trông chờ store tự áp đặt schema. Hãy tách request/command/response khỏi entity, giới hạn filter/sort/page, chuẩn hóa dữ liệu theo chính sách rõ ràng và kiểm tra ID trước khi đọc/ghi. Các quy tắc phụ thuộc trạng thái hiện tại như uniqueness vẫn cần truy cập store và phải tính đến race condition. Kiểm thử cần chứng minh input không hợp lệ bị chặn trước repository, đồng thời phân biệt lỗi validation với not found, duplicate và lỗi hạ tầng.

## Tài liệu tham khảo

- [Spring Framework — Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html)
- [Spring Boot — Validation](https://docs.spring.io/spring-boot/reference/io/validation.html)
- [Jakarta Bean Validation — Specification](https://jakarta.ee/specifications/bean-validation/)
- [Spring Data KeyValue — Repository support](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repositories.html)
