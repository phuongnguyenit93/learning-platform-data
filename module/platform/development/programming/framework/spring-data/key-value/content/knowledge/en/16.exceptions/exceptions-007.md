# Kiểm tra hợp lệ, thông báo lỗi và ranh giới xử lý ở tầng dịch vụ

Trong module **SPRING_DATA_KEY_VALUE**, ứng dụng làm việc với entity thông qua keyspace, ID, `KeyValueTemplate` và repository. Dù Map adapter giúp lưu và đọc dữ liệu đơn giản trong bộ nhớ, ứng dụng vẫn phải xác thực dữ liệu đầu vào, bảo vệ các quy tắc nghiệp vụ và xử lý lỗi phát sinh khi truy cập kho lưu trữ.

Một thiết kế dễ kiểm soát đặt mỗi loại trách nhiệm ở đúng ranh giới: API kiểm tra cấu trúc dữ liệu nhận vào, tầng domain/service bảo vệ quy tắc nghiệp vụ, repository thực hiện thao tác lưu trữ, còn tầng API chuyển lỗi thành thông báo phù hợp với người gọi. Nhờ đó, lỗi có ý nghĩa rõ ràng, không làm lộ chi tiết nội bộ và không khiến service phụ thuộc vào cách một adapter cụ thể triển khai Map.

## 1. Phân tầng kiểm tra hợp lệ và xử lý lỗi

Một request đi qua nhiều lớp trước khi dữ liệu được lưu. Mỗi lớp nên chịu trách nhiệm cho một nhóm kiểm tra:

```mermaid
flowchart TD
    A[HTTP request / input] --> B[Controller: cấu trúc và định dạng]
    B -->|Hợp lệ| C[Service: quy tắc nghiệp vụ]
    B -->|Sai đầu vào| X[400 Bad Request]
    C -->|Hợp lệ| D[Repository / KeyValueTemplate]
    C -->|Sai quy tắc| Y[Domain exception]
    D -->|Thành công| E[Response]
    D -->|Lỗi lưu trữ| Z[Infrastructure exception]
    Y --> H[Exception handler]
    Z --> H
    H --> I[Thông báo lỗi phù hợp]
```

| Ranh giới | Trách nhiệm | Ví dụ |
|---|---|---|
| Controller/API | Kiểm tra định dạng, trường bắt buộc, giới hạn request | ID không rỗng, email đúng định dạng |
| Domain/Service | Bảo vệ quy tắc nghiệp vụ và trạng thái hợp lệ | Không cho sửa một khách hàng không tồn tại |
| Repository/Adapter | Thực hiện thao tác lưu, đọc, xóa và báo lỗi truy cập | Lỗi khi adapter/backend không thể hoàn tất thao tác |
| API exception handler | Ánh xạ exception thành mã HTTP và payload an toàn | 404 cho tài nguyên không tồn tại |

Không nên đặt toàn bộ kiểm tra vào controller. Service cũng có thể được gọi từ scheduler, message consumer hoặc test mà không đi qua HTTP; vì vậy các quy tắc nghiệp vụ quan trọng phải được bảo vệ ở service/domain.

## 2. Phân biệt validation đầu vào với quy tắc nghiệp vụ

Validation đầu vào kiểm tra request có đúng hình dạng và định dạng mà API chấp nhận hay không. Ví dụ:

- ID không được để trống.
- Tên không được vượt quá độ dài cho phép.
- Email phải có định dạng hợp lệ.
- Số lượng phải nằm trong miền giá trị được chấp nhận.

Quy tắc nghiệp vụ kiểm tra một hành động có hợp lệ trong trạng thái hiện tại của hệ thống hay không. Ví dụ:

- Không cho cập nhật một khách hàng không tồn tại.
- Không cho đổi ID của entity sau khi đã tạo.
- Chỉ cho phép chuyển trạng thái theo các bước nghiệp vụ đã định nghĩa.
- Một thao tác không được làm mất dữ liệu đang được tham chiếu bởi quy tắc nghiệp vụ.

Một request có thể đúng định dạng nhưng vẫn vi phạm quy tắc nghiệp vụ. Ngược lại, một quy tắc nghiệp vụ không nên phụ thuộc hoàn toàn vào annotation của DTO vì service có thể được gọi từ nhiều nguồn khác nhau.

## 3. Kiểm tra request bằng Bean Validation

Với API Spring MVC, có thể dùng Jakarta Bean Validation để khai báo các ràng buộc trên DTO. Controller cần kích hoạt validation bằng `@Valid` (hoặc cơ chế tương ứng với loại tham số và phiên bản Spring đang dùng).

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateCustomerRequest(
        @NotBlank String id,
        @NotBlank @Size(max = 100) String name,
        @NotBlank @Email String email
) {
}
```

Controller nhận DTO đã được kiểm tra:

```java
@RestController
@RequestMapping("/customers")
public class CustomerController {

    private final CustomerService customerService;

    public CustomerController(CustomerService customerService) {
        this.customerService = customerService;
    }

    @PostMapping
    public CustomerResponse create(
            @Valid @RequestBody CreateCustomerRequest request) {
        Customer customer = customerService.create(
                new CreateCustomerCommand(
                        request.id(), request.name(), request.email()
                )
        );

        return CustomerResponse.from(customer);
    }
}
```

Khi request vi phạm constraint, Spring MVC có thể từ chối trước khi gọi service và ném lỗi validation như `MethodArgumentNotValidException`. Cần có implementation Bean Validation trên classpath để các annotation được thực thi. Chỉ viết `@NotBlank` trên DTO mà không kích hoạt validation thì chưa đủ.

## 4. Bảo vệ invariant trong domain và service

Entity hoặc domain factory nên bảo vệ các điều kiện luôn phải đúng, kể cả khi đối tượng được tạo từ một luồng không đi qua HTTP.

```java
public record CreateCustomerCommand(
        String id,
        String name,
        String email
) {
}

public class InvalidCustomerException extends RuntimeException {

    public InvalidCustomerException(String message) {
        super(message);
    }
}
```

Service kiểm tra dữ liệu trước khi lưu:

```java
@Service
public class CustomerService {

    private final CustomerRepository customerRepository;

    public CustomerService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    public Customer create(CreateCustomerCommand command) {
        if (command == null) {
            throw new InvalidCustomerException("Thông tin khách hàng không hợp lệ");
        }
        if (command.id() == null || command.id().isBlank()) {
            throw new InvalidCustomerException("ID khách hàng không được để trống");
        }
        if (command.name() == null || command.name().isBlank()) {
            throw new InvalidCustomerException("Tên khách hàng không được để trống");
        }

        Customer customer = new Customer(
                command.id().trim(),
                command.name().trim(),
                command.email()
        );

        return customerRepository.save(customer);
    }

    public Customer getRequired(String id) {
        return customerRepository.findById(id)
                .orElseThrow(() -> new CustomerNotFoundException(id));
    }
}
```

Ví dụ minh họa vị trí kiểm tra ở service; trong ứng dụng thực tế, có thể gom các điều kiện vào domain factory hoặc validator để tránh lặp. Quy tắc cần được đặt tại nơi có đủ thông tin để đánh giá và không nên bị bỏ qua khi có đường gọi khác controller.

## 5. Định nghĩa exception theo ý nghĩa nghiệp vụ

Không nên dùng một exception chung cho mọi trường hợp. Exception có tên rõ ràng giúp tầng gọi phân biệt lỗi và quyết định cách phản hồi.

```java
public class CustomerNotFoundException extends RuntimeException {

    public CustomerNotFoundException(String id) {
        super("Không tìm thấy khách hàng với ID: " + id);
    }
}

public class CustomerConflictException extends RuntimeException {

    public CustomerConflictException(String message) {
        super(message);
    }
}

public class CustomerStoreException extends RuntimeException {

    public CustomerStoreException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Các nhóm lỗi thường gặp:

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| Validation | ID rỗng, email sai định dạng | Trả lỗi đầu vào có thể sửa |
| Domain | Chuyển trạng thái không hợp lệ | Từ chối hành động và giải thích quy tắc |
| Not found | Không có entity theo ID | Trả 404 ở API hoặc kết quả tương ứng ở giao thức khác |
| Conflict | Trạng thái hiện tại xung đột với yêu cầu | Trả 409 nếu dùng HTTP |
| Storage/infrastructure | Adapter hoặc backend phát sinh lỗi truy cập | Ghi log nội bộ, trả lỗi máy chủ phù hợp |
| Unexpected | Lỗi không dự kiến | Xử lý ở handler cuối cùng, không lộ chi tiết nội bộ |

Tên exception nên phản ánh điều kiện thực tế. Không dùng `CustomerConflictException` chỉ vì `save` nhận một ID đã tồn tại nếu adapter có ngữ nghĩa upsert/ghi đè; phải xác định rõ quy tắc của ứng dụng và kiểm soát nó ở đúng tầng.

## 6. Xử lý trường hợp không tìm thấy entity

Các phương thức như `findById` trả về `Optional<T>`. Service nên quyết định rõ trường hợp không có dữ liệu là kết quả rỗng bình thường hay lỗi nghiệp vụ.

```java
public Customer getRequired(String id) {
    return customerRepository.findById(id)
            .orElseThrow(() -> new CustomerNotFoundException(id));
}
```

Với API chi tiết một khách hàng, không tìm thấy thường được ánh xạ thành HTTP 404. Với một truy vấn tìm kiếm danh sách, kết quả rỗng thường là hợp lệ và không cần ném exception.

Không nên dùng exception cho mọi kết quả rỗng. Chọn cách biểu diễn dựa trên ý nghĩa nghiệp vụ: “không có kết quả tìm kiếm” khác với “yêu cầu cập nhật một tài nguyên không tồn tại”.

## 7. Lưu ý đặc biệt với ID và ngữ nghĩa save của KeyValue

Trong kho key-value, cặp keyspace và ID xác định vị trí của entity. Với Map-backed storage, lưu một entity mới có cùng keyspace và ID với entry đang có thường có ngữ nghĩa thay thế giá trị tại khóa đó. Không nên mặc định adapter cung cấp ràng buộc unique hoặc từ chối bản ghi trùng như một cơ sở dữ liệu quan hệ.

Nếu nghiệp vụ yêu cầu ID chưa được sử dụng, có thể kiểm tra trước khi lưu:

```java
if (customerRepository.existsById(command.id())) {
    throw new CustomerConflictException("ID khách hàng đã được sử dụng");
}

return customerRepository.save(customer);
```

Kiểm tra trên giúp phản hồi rõ trong luồng đơn giản, nhưng không bảo đảm duy nhất khi nhiều thread hoặc nhiều instance cùng tạo dữ liệu. Hai request có thể cùng kiểm tra “chưa tồn tại” rồi cùng ghi. Với Map adapter, `existsById` và `save` là hai thao tác riêng, không tạo thành một thao tác nguyên tử.

Nếu tính duy nhất là yêu cầu quan trọng, cần một cơ chế cấp ID hoặc kiểm soát ghi nguyên tử phù hợp với backend. Không dựa vào cặp lệnh kiểm tra rồi lưu để thay thế unique constraint hay transaction của một kho dữ liệu có hỗ trợ.

## 8. Ranh giới giữa Service và Repository

Repository nên tập trung vào thao tác dữ liệu: tìm theo ID, lưu, xóa và các truy vấn được hỗ trợ. Service điều phối nghiệp vụ và quyết định khi nào thao tác repository được thực hiện.

Ví dụ cập nhật khách hàng:

```java
public Customer rename(String id, String newName) {
    if (newName == null || newName.isBlank()) {
        throw new InvalidCustomerException("Tên mới không được để trống");
    }

    Customer current = customerRepository.findById(id)
            .orElseThrow(() -> new CustomerNotFoundException(id));

    current.rename(newName.trim());
    return customerRepository.save(current);
}
```

Service đảm bảo entity tồn tại và tên mới hợp lệ trước khi gọi `save`. Repository không nên tự quyết định thông báo API hoặc chuyển lỗi thành HTTP response.

Nếu một quy trình nghiệp vụ gồm nhiều thao tác repository, service là nơi điều phối. Tuy nhiên, không giả định việc đặt nhiều lệnh trong một method tự tạo transaction có rollback trên Map adapter. Transaction chỉ có ý nghĩa khi backend và transaction manager thực sự hỗ trợ bảo đảm tương ứng.

## 9. Xử lý lỗi lưu trữ tại ranh giới service

Lỗi truy cập adapter/backend khác với lỗi validation và lỗi nghiệp vụ. Ví dụ, backend ngoài tiến trình có thể mất kết nối hoặc từ chối thao tác. Service có thể chuyển một exception hạ tầng đã biết thành exception của ứng dụng để tầng API không phụ thuộc vào loại backend.

Spring có hệ exception `DataAccessException` cho lỗi truy cập dữ liệu. Chỉ bắt loại này khi adapter hoặc lớp truy cập thực tế có chuyển lỗi sang hệ exception đó:

```java
public Customer save(Customer customer) {
    try {
        return customerRepository.save(customer);
    } catch (DataAccessException ex) {
        throw new CustomerStoreException(
                "Không thể lưu thông tin khách hàng", ex
        );
    }
}
```

Không phải mọi lỗi của mọi KeyValueAdapter đều chắc chắn được chuyển thành cùng một subtype `DataAccessException`. Một adapter tùy chỉnh có thể phát exception riêng. Hãy kiểm tra hợp đồng adapter và chỉ chuyển đổi các lỗi đã hiểu rõ.

Tránh viết `catch (RuntimeException)` quanh toàn bộ service rồi biến mọi lỗi thành `CustomerStoreException`. Cách đó có thể che giấu `InvalidCustomerException`, `CustomerNotFoundException`, lỗi lập trình hoặc lỗi cấu hình. Nếu cần xử lý lỗi backend riêng, bắt loại cụ thể và giữ nguyên nguyên nhân (`cause`) để log/chẩn đoán.

## 10. Ánh xạ exception thành thông báo HTTP

Với ứng dụng REST, `@RestControllerAdvice` là nơi tập trung ánh xạ exception sang status và payload. Ví dụ:

```java
public record ApiError(String code, String message) {
}

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(CustomerNotFoundException.class)
    public ResponseEntity<ApiError> handleNotFound(
            CustomerNotFoundException ex) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ApiError("CUSTOMER_NOT_FOUND", ex.getMessage()));
    }

    @ExceptionHandler(InvalidCustomerException.class)
    public ResponseEntity<ApiError> handleInvalid(
            InvalidCustomerException ex) {
        return ResponseEntity.badRequest()
                .body(new ApiError("INVALID_CUSTOMER", ex.getMessage()));
    }

    @ExceptionHandler(CustomerConflictException.class)
    public ResponseEntity<ApiError> handleConflict(
            CustomerConflictException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(new ApiError("CUSTOMER_CONFLICT", ex.getMessage()));
    }

    @ExceptionHandler(CustomerStoreException.class)
    public ResponseEntity<ApiError> handleStoreFailure(
            CustomerStoreException ex) {
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body(new ApiError(
                        "CUSTOMER_STORE_ERROR",
                        "Không thể hoàn tất thao tác lúc này"
                ));
    }
}
```

Đây là ví dụ ánh xạ các exception nghiệp vụ đã định nghĩa. Trong ứng dụng thực tế, cần bổ sung handler cho lỗi Bean Validation, lỗi không tìm thấy chung và lỗi bất ngờ; đồng thời thống nhất cấu trúc response với API contract.

Không trả stack trace, tên class nội bộ, nội dung exception từ driver hoặc thông tin cấu hình adapter cho client. Thông tin kỹ thuật chi tiết nên được ghi vào log có kiểm soát ở phía server.

## 11. Thông báo lỗi nên hữu ích và an toàn

Thông báo lỗi tốt cần nói cho người gọi biết điều gì đã xảy ra và có thể sửa gì, trong khi tránh tiết lộ dữ liệu nhạy cảm.

Ví dụ:

| Tình huống | Thông báo phù hợp | Tránh |
|---|---|---|
| ID rỗng | `ID khách hàng không được để trống` | Trả stack trace validation |
| Tên quá dài | `Tên khách hàng không được vượt quá 100 ký tự` | Trả toàn bộ object request |
| Không tìm thấy | `Không tìm thấy khách hàng` | Lộ đường dẫn file hoặc cấu trúc Map nội bộ |
| Xung đột nghiệp vụ | `ID khách hàng đã được sử dụng` | Khẳng định có unique constraint nếu backend không bảo đảm |
| Lỗi adapter | `Không thể hoàn tất thao tác lúc này` | Trả thông tin host, credential hoặc exception driver |

Với lỗi validation nhiều field, có thể trả danh sách lỗi theo field như `field`, `code` và `message`. Không đưa giá trị nhạy cảm của field vào response hoặc log nếu không cần thiết.

## 12. Không nuốt lỗi và không dùng giá trị mặc định để che lỗi

Các mẫu xử lý sau dễ gây lỗi khó phát hiện:

```java
try {
    return customerRepository.save(customer);
} catch (Exception ex) {
    return customer;
}
```

Đoạn mã trên trả về entity như thể đã lưu thành công dù thao tác thất bại. Tầng gọi không thể biết dữ liệu chưa được ghi.

Một cách xử lý rõ ràng hơn là log ở đúng ranh giới, chuyển đổi exception đã biết hoặc để exception truyền lên handler phù hợp:

```java
try {
    return customerRepository.save(customer);
} catch (DataAccessException ex) {
    log.error("Failed to save customer with id {}", customer.getId(), ex);
    throw new CustomerStoreException(
            "Không thể lưu thông tin khách hàng", ex
    );
}
```

Không ghi log cùng một exception ở mọi lớp. Hãy chọn một ranh giới chịu trách nhiệm ghi log đầy đủ, tránh tạo nhiều bản log trùng lặp cho cùng lỗi.

## 13. Kiểm thử validation và ranh giới lỗi

Nên chia kiểm thử theo lớp:

| Loại test | Nội dung cần xác minh |
|---|---|
| Unit test DTO/validator | Dữ liệu sai định dạng bị từ chối |
| Unit test service | Quy tắc nghiệp vụ được áp dụng; repository không bị gọi khi input sai |
| Unit test service lỗi dữ liệu | Không tìm thấy và lỗi lưu trữ được biểu diễn đúng |
| Web/API test | Exception được ánh xạ thành status và payload đúng |
| Adapter integration test | Hành vi thật của Map adapter với ID, keyspace và thao tác lưu/xóa |

Ví dụ kiểm thử service không gọi repository khi ID rỗng:

```java
@Test
void rejectsBlankIdBeforeSaving() {
    CustomerRepository repository = mock(CustomerRepository.class);
    CustomerService service = new CustomerService(repository);

    CreateCustomerCommand command =
            new CreateCustomerCommand(" ", "Lan", "lan@example.com");

    assertThrows(InvalidCustomerException.class,
            () -> service.create(command));

    verifyNoInteractions(repository);
}
```

Ví dụ kiểm thử trường hợp không tìm thấy:

```java
@Test
void throwsNotFoundWhenCustomerDoesNotExist() {
    when(repository.findById("cus-404")).thenReturn(Optional.empty());

    assertThrows(CustomerNotFoundException.class,
            () -> service.getRequired("cus-404"));
}
```

Với Map adapter, nên kiểm thử riêng ngữ nghĩa lưu hai entity có cùng ID trong cùng keyspace, lưu cùng ID ở hai keyspace khác nhau và việc dữ liệu tồn tại theo vòng đời adapter. Những kiểm thử này giúp xác định chính xác điều gì do adapter bảo đảm và điều gì phải do service kiểm soát.

## 14. Giới hạn của Map adapter cần phản ánh trong xử lý lỗi

Map-backed storage phù hợp với dữ liệu nhỏ, tạm thời và có thể tạo lại. Nó không mặc nhiên cung cấp các ràng buộc hoặc bảo đảm thường gặp ở cơ sở dữ liệu:

- Không tự tạo unique constraint cho thuộc tính nghiệp vụ như email.
- Không tự tạo transaction nhiều bản ghi với rollback và isolation.
- Không tự đồng bộ dữ liệu giữa nhiều instance ứng dụng.
- Không tự lưu dữ liệu qua restart hoặc tạo backup.
- Không tự giới hạn dung lượng hay loại bỏ dữ liệu hết hạn.

Do đó, service không nên giả định backend sẽ phát hiện mọi vi phạm nghiệp vụ. Các invariant quan trọng phải được kiểm tra ở tầng domain/service và nếu cần bảo đảm nguyên tử, hãy chọn backend hỗ trợ cơ chế tương ứng. Với Map adapter, một số kiểm tra trước khi lưu chỉ mang tính phát hiện sớm, không thay thế khóa đồng bộ hoặc cơ chế uniqueness nguyên tử.

## 15. Checklist thiết kế validation và exception boundary

| Câu hỏi | Điều cần xác định |
|---|---|
| Input có đúng định dạng không? | Constraint DTO và validation được kích hoạt |
| Quy tắc nghiệp vụ nằm ở đâu? | Domain/service, không phụ thuộc riêng HTTP controller |
| Entity có tồn tại không? | Chọn trả kết quả rỗng hay ném domain exception theo use case |
| ID có thể bị ghi đè không? | Hiểu ngữ nghĩa keyspace + ID và quy tắc save của adapter |
| Lỗi storage thuộc loại nào? | Xác minh exception thực tế do adapter phát ra hoặc được translate |
| Service có nuốt lỗi không? | Chuyển đổi có chọn lọc và giữ nguyên cause |
| API trả thông báo gì? | Mã lỗi, HTTP status và nội dung an toàn |
| Có lộ chi tiết nội bộ không? | Không trả stack trace, credential hoặc cấu trúc backend |
| Có cần transaction/uniqueness nguyên tử không? | Chọn backend và cơ chế phù hợp, không dựa vào Map mặc định |
| Đã kiểm thử ranh giới chưa? | Test validation, domain, repository, adapter và API handler |

Validation, xử lý exception và ranh giới service giúp ứng dụng Spring Data KeyValue kiểm soát dữ liệu trước khi lưu, phản hồi rõ ràng khi quy tắc nghiệp vụ bị vi phạm và cô lập chi tiết lỗi của adapter. Hãy để controller chịu trách nhiệm giao tiếp, service/domain chịu trách nhiệm nghiệp vụ, repository chịu trách nhiệm truy cập dữ liệu và exception handler chịu trách nhiệm tạo phản hồi. Với Map adapter, cần hiểu rõ giới hạn về uniqueness, transaction, đồng bộ và độ bền để không dựa vào những bảo đảm mà backend không cung cấp.
