# Thay phụ thuộc trong web slice test

Trong chương **Kết hợp Spring** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta thực hành dùng test double và Mockito để cô lập phụ thuộc trong unit test Java: stubbing, argument matcher, `verify`, `ArgumentCaptor` và cách tránh kiểm tra quá nhiều chi tiết triển khai. Khi ứng dụng sử dụng **Spring MVC**, một câu hỏi mới xuất hiện: muốn kiểm tra việc nhận HTTP request, chuyển JSON thành đối tượng Java, validation và chuyển kết quả thành HTTP response, nhưng **không muốn khởi động toàn bộ ứng dụng hoặc gọi service, database, cổng thanh toán thật**, ta phải thay phụ thuộc ở đâu?

Công cụ phù hợp là **web slice test** với `@WebMvcTest` và `MockMvc`. Một web slice test khởi tạo **Spring ApplicationContext được giới hạn cho tầng web**, nên controller được Spring tạo và tiêm phụ thuộc như trong runtime. Đối với các service không thuộc slice nhưng controller cần dùng, ta đăng ký **mock bean trong Spring context**, không chỉ tạo một Mockito mock bằng `@Mock`.

Bài này dùng Java 17, JUnit Jupiter, Mockito và Spring MVC. Ví dụ chính trình bày cú pháp `@MockitoBean` của **Spring Framework 6.2+**, thường dùng trong **Spring Boot 3.4+**. Ở dự án Spring Boot cũ hơn, có thể gặp `@MockBean` của Spring Boot; cần chọn annotation đúng với bộ thư viện đang dùng. Phần hướng dẫn phiên bản nằm ở mục 10.

> **Ý chính:** `@WebMvcTest` kiểm tra hợp đồng **HTTP → controller → HTTP**, còn `@MockitoBean` thay collaborator của controller **trong Spring context**. Logic thật của service được kiểm tra riêng bằng unit test hoặc integration test, thay vì biến mock service thành bằng chứng rằng toàn bộ nghiệp vụ đã đúng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt unit test controller viết thuần với Mockito, `@WebMvcTest` và `@SpringBootTest`.
2. Hiểu thành phần nào có mặt trong Spring MVC slice và vì sao service/repository thông thường không được tự nạp vào slice.
3. Thay phụ thuộc của controller bằng `@MockitoBean` và thực hiện HTTP request giả lập với `MockMvc`.
4. Kiểm tra status, nội dung JSON, validation, exception handler và tương tác service đúng mức.
5. Phân biệt `@Mock`, `@MockitoBean` và `@MockBean`; biết các vấn đề do phiên bản, qualifier, context cache và Spring Security.
6. Tránh các test dễ vỡ khi assert toàn bộ implementation nội bộ hoặc biến web slice test thành kiểm thử toàn hệ thống.

## 2. Web slice test nằm ở đâu trong chiến lược kiểm thử?

Ba cách phổ biến có phạm vi khác nhau:

| Cách kiểm thử | Tạo Spring context? | Tầng được kiểm tra | Mock phụ thuộc ra sao? |
| --- | --- | --- | --- |
| **Unit test thuần** `@ExtendWith(MockitoExtension.class)` | Không | Controller hoặc service như một Java object | `@Mock`, `mock(...)`, tiêm thủ công hoặc `@InjectMocks` khi thích hợp. |
| **Web slice test** `@WebMvcTest` | Có, nhưng chỉ phần web | HTTP mapping, JSON, validation, MVC advice/filter phù hợp và controller | `@MockitoBean` đăng ký hoặc thay bean trong context; `MockMvc` gửi request giả lập. |
| **Integration test** `@SpringBootTest` | Có, thường rộng hơn nhiều | Wiring và sự phối hợp nhiều tầng | Bean thật, hoặc mock có chủ đích nếu yêu cầu test. |

**`@WebMvcTest` không phải một unit test thuần**, vì Spring TestContext thực sự dựng một tập bean của MVC và chạy qua chuỗi xử lý web. Nó cũng **không phải kiểm thử end-to-end**, vì thông thường không mở cổng HTTP thật, không tự kết nối database và không chạy toàn bộ workflow.

```mermaid
flowchart LR
    A["JUnit 5 test"] --> B["MockMvc<br/>HTTP request giả lập"]
    B --> C["Spring MVC slice<br/>routing / JSON / validation"]
    C --> D["CheckoutController<br/>bean thật"]
    D --> E["CheckoutService<br/>@MockitoBean"]
    E -. "không chạy" .-> F["Service thật / DB / cổng ngoài"]
    D --> G["Spring MVC<br/>response / exception advice"]
    G --> H["MockHttpServletResponse"]
```

Một slice test tốt giúp phát hiện lỗi như: controller map sai đường dẫn, nhận sai tên thuộc tính JSON, thiếu `@Valid`, trả sai HTTP status, hoặc truyền nhầm số lượng sang service. Nó **không chứng minh** thuật toán giá, transaction hay repository thật hoạt động đúng.

### Những gì thường được nạp vào MVC slice

Tùy cấu hình Spring Boot, `@WebMvcTest` thường tập trung vào `@Controller`/`@RestController`, các thành phần hỗ trợ MVC như `@ControllerAdvice`, JSON conversion, validation, filter và những cấu hình web phù hợp. Nó **không tự quét mọi `@Service`, `@Repository` hoặc toàn bộ cấu hình ứng dụng**.

Nếu controller có constructor nhận một `CheckoutService`, Spring cần một bean có thể tiêm. Khi service thật không có trong slice, phải **cung cấp một bean thay thế**. Đó là lý do chính để dùng `@MockitoBean` trong ví dụ.

## 3. Chọn đúng vị trí thay phụ thuộc

Giả sử luồng nghiệp vụ là “khách gửi yêu cầu báo giá, controller nhận và kiểm tra dữ liệu, gọi service, trả mã báo giá cùng tổng tiền”.

**Ranh giới cần cô lập:**

- **Giữ thật:** `CheckoutController`, Spring MVC handler mapping, JSON serialization/deserialization và Bean Validation.
- **Thay bằng mock:** `CheckoutService` mà controller gọi. Trong web slice, đó là **bean do Spring quản lý**.
- **Không nạp:** lớp service triển khai thật, repository, HTTP client thanh toán hoặc broker. Chúng thuộc các test tầng dưới hoặc integration test.

Không nên mock chính controller trong `@WebMvcTest`: nếu controller không chạy thật, test khó chứng minh request mapping và cách chuyển request sang service đúng.

Trong ví dụ bên dưới, mock service vừa đóng vai **stub** khi `when(...).thenReturn(...)`, vừa đóng vai **mock/test spy** khi `verify(...)` xác minh controller đã chuyển các tham số có ý nghĩa. Vai trò này không đòi hỏi sử dụng `Mockito.spy`.

## 4. Mã sản xuất: controller và hợp đồng service

Ví dụ dùng Java 17 (record) và Spring Boot hỗ trợ Jakarta Bean Validation. Các kiểu có thể nằm trong các file riêng cùng package.

### Hợp đồng dữ liệu và service

```java
// CheckoutService.java
interface CheckoutService {
    CheckoutQuote quote(String customerId, int quantity, long unitPriceVnd);
}

// CheckoutQuote.java
record CheckoutQuote(String quoteId, long totalVnd) {}

// QuoteUnavailableException.java
final class QuoteUnavailableException extends RuntimeException {
    QuoteUnavailableException(String message) {
        super(message);
    }
}
```

Controller chỉ phụ thuộc vào **interface** `CheckoutService`, không tự tạo implementation bằng `new`. Điều này cho phép Spring tiêm bean thật khi production chạy và tiêm mock bean trong web slice test.

### DTO request, response và validation

```java
// QuoteRequest.java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;

record QuoteRequest(
        @NotBlank String customerId,
        @NotNull @Min(1) Integer quantity,
        @NotNull @Positive Long unitPriceVnd) {}

// QuoteResponse.java
record QuoteResponse(String quoteId, long totalVnd) {}

// ApiError.java
record ApiError(String code) {}
```

Dùng `Integer` và `Long` cho request giúp annotation `@NotNull` bắt trường hợp thiếu giá trị trong JSON. Nếu khai báo trực tiếp `int`/`long`, không thể dùng `@NotNull` để phân biệt đầy đủ những trường hợp giá trị vắng mặt với số mặc định.

`@NotBlank` bắt chuỗi `null`, rỗng hoặc chỉ có khoảng trắng; `@Min(1)` yêu cầu ít nhất một sản phẩm; `@Positive` yêu cầu đơn giá lớn hơn 0. Bean Validation chỉ được kích hoạt khi có cấu hình validation phù hợp, ví dụ `spring-boot-starter-validation`, và controller đánh dấu body bằng `@Valid`.

### Controller thật

```java
// CheckoutController.java
import jakarta.validation.Valid;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/quotes")
final class CheckoutController {
    private final CheckoutService checkoutService;

    CheckoutController(CheckoutService checkoutService) {
        this.checkoutService = checkoutService;
    }

    @PostMapping
    ResponseEntity<QuoteResponse> create(
            @Valid @RequestBody QuoteRequest request) {
        CheckoutQuote quote = checkoutService.quote(
                request.customerId(),
                request.quantity(),
                request.unitPriceVnd());

        return ResponseEntity.ok(
                new QuoteResponse(quote.quoteId(), quote.totalVnd()));
    }
}
```

Các hành vi cần kiểm tra ở tầng web là: route `POST /api/quotes`, JSON đầu vào đúng, Bean Validation chặn dữ liệu sai trước khi gọi service, và chuyển `CheckoutQuote` thành JSON đầu ra.

### Exception handler cho lỗi service

```java
// QuoteErrorAdvice.java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
final class QuoteErrorAdvice {
    @ExceptionHandler(QuoteUnavailableException.class)
    ResponseEntity<ApiError> handle(QuoteUnavailableException error) {
        return ResponseEntity
                .status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(new ApiError("QUOTE_UNAVAILABLE"));
    }
}
```

Ví dụ quy định khi service báo không thể tạo báo giá, API trả HTTP **503** và mã lỗi ổn định. Mô tả exception không nhất thiết cần xuất hiện nguyên văn trong response, tránh vô tình rò thông tin nội bộ cho client.

## 5. Test hoàn chỉnh với @WebMvcTest, @MockitoBean và MockMvc

Ví dụ dưới đây dùng **Spring Framework 6.2+/Spring Boot 3.4+**, JUnit Jupiter, Mockito và Spring Test. Đặt `CheckoutControllerWebMvcTest.java` cùng package có khả năng tìm thấy cấu hình Spring Boot application khi test chạy.

```java
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(CheckoutController.class)
@Import(QuoteErrorAdvice.class)
class CheckoutControllerWebMvcTest {
    @Autowired MockMvc mvc;

    // Bean trong Spring context, không chỉ một Mockito field thông thường.
    @MockitoBean CheckoutService checkoutService;

    @Test
    void createsQuoteFromValidJson() throws Exception {
        // Arrange: service chỉ trả dữ liệu do test kiểm soát.
        when(checkoutService.quote("C-01", 2, 150_000L))
                .thenReturn(new CheckoutQuote("QT-101", 300_000L));

        // Act + Assert: gửi HTTP request qua Spring MVC.
        mvc.perform(post("/api/quotes")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {
                          "customerId": "C-01",
                          "quantity": 2,
                          "unitPriceVnd": 150000
                        }
                        """))
           .andExpect(status().isOk())
           .andExpect(content().contentTypeCompatibleWith(
                   MediaType.APPLICATION_JSON))
           .andExpect(jsonPath("$.quoteId").value("QT-101"))
           .andExpect(jsonPath("$.totalVnd").value(300_000));

        // Tương tác quan trọng: controller truyền đúng giá trị cho service.
        verify(checkoutService).quote("C-01", 2, 150_000L);
    }

    @Test
    void rejectsInvalidQuantityBeforeCallingService() throws Exception {
        // Không stub: validation phải ngăn không cho gọi service.
        mvc.perform(post("/api/quotes")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {
                          "customerId": "C-01",
                          "quantity": 0,
                          "unitPriceVnd": 150000
                        }
                        """))
           .andExpect(status().isBadRequest());

        verifyNoInteractions(checkoutService);
    }

    @Test
    void rejectsMissingCustomerIdBeforeCallingService() throws Exception {
        mvc.perform(post("/api/quotes")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {
                          "quantity": 2,
                          "unitPriceVnd": 150000
                        }
                        """))
           .andExpect(status().isBadRequest());

        verifyNoInteractions(checkoutService);
    }

    @Test
    void mapsBusinessErrorToServiceUnavailable() throws Exception {
        when(checkoutService.quote("C-01", 2, 150_000L))
                .thenThrow(new QuoteUnavailableException(
                        "Rate provider unavailable"));

        mvc.perform(post("/api/quotes")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {
                          "customerId": "C-01",
                          "quantity": 2,
                          "unitPriceVnd": 150000
                        }
                        """))
           .andExpect(status().isServiceUnavailable())
           .andExpect(jsonPath("$.code").value("QUOTE_UNAVAILABLE"));

        verify(checkoutService).quote("C-01", 2, 150_000L);
    }

    @Test
    void rejectsMalformedJsonBeforeCallingService() throws Exception {
        mvc.perform(post("/api/quotes")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"customerId\":"))
           .andExpect(status().isBadRequest());

        verifyNoInteractions(checkoutService);
    }
}
```

**Giả định của ví dụ chạy nguyên vẹn:** ứng dụng có Spring MVC, Jackson JSON, Jakarta Bean Validation, và route `/api/quotes` **không bị chặn bởi cấu hình xác thực/CSRF của dự án**. Nếu dự án có Spring Security, cần cấu hình yêu cầu test đúng quyền/CSRF hoặc cố ý loại filter khỏi scope test như mục 9; không nên hiểu HTTP 401/403 là lỗi Mockito. Lớp `@Import(QuoteErrorAdvice.class)` làm rõ advice cần có trong slice, tránh lệ thuộc việc nó vô tình được tìm thấy qua quét component.

### Phân tích từng nhóm hành vi

| Test | Dữ liệu giả lập | Điều được kiểm tra | Không được kết luận quá mức |
| --- | --- | --- | --- |
| `createsQuoteFromValidJson` | Service trả `CheckoutQuote` thật | Mapping `POST`, binding JSON, trả 200/JSON đúng, truyền đúng đối số | Chưa chứng minh tổng tiền thật được service tính đúng. |
| `rejectsInvalidQuantityBeforeCallingService` | Không stub | Validation trả 400, không gọi service | Chưa chứng minh mọi quy tắc nghiệp vụ về số lượng. |
| `rejectsMissingCustomerIdBeforeCallingService` | Không stub | `@NotBlank`/`@Valid` phát hiện thiếu khách hàng | Không kiểm tra bảo mật hoặc quyền tài khoản. |
| `mapsBusinessErrorToServiceUnavailable` | Service ném exception | `@RestControllerAdvice` ánh xạ lỗi thành 503/JSON | Chưa chứng minh service thật xử lý lỗi gateway đúng. |
| `rejectsMalformedJsonBeforeCallingService` | Không stub | JSON converter chặn request sai định dạng | Không thay thế security/penetration test. |

Trong test thành công, `verify(checkoutService).quote("C-01", 2, 150_000L)` đáng có vì controller cần truyền đúng thông tin request sang boundary service. Không cần `verifyNoMoreInteractions(...)` chỉ để xác minh mọi chi tiết của quá trình Spring tạo bean hoặc gọi getter.

## 6. @MockitoBean khác @Mock như thế nào?

Đây là lỗi thiết lập web slice test rất phổ biến:

```java
// SAI mục đích khi controller do Spring tạo trong @WebMvcTest:
@Mock CheckoutService checkoutService;
```

`@Mock` chỉ tạo một **Mockito object trong test**, cần MockitoExtension hoặc quá trình khởi tạo tương đương. Nó **không tự đăng ký bean vào ApplicationContext**. Vì vậy, nếu controller cần `CheckoutService` mà slice không có bean đó, Spring có thể thất bại khi tạo controller với lỗi kiểu `NoSuchBeanDefinitionException` hoặc `UnsatisfiedDependencyException`.

Khi dùng `@WebMvcTest`:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@WebMvcTest(CheckoutController.class)
class CheckoutControllerWebMvcTest {
    @Autowired MockMvc mvc;
    @MockitoBean CheckoutService checkoutService;
}
```

`@MockitoBean` yêu cầu Spring TestContext **thay một bean phù hợp bằng Mockito mock hoặc cung cấp mock bean cho context** theo chiến lược annotation hỗ trợ. Controller thật nhận bean đó qua constructor. Đây là lý do test vẫn đi qua HTTP mapping thật nhưng không chạy service thật.

Nếu nhiều bean cùng kiểu được ứng dụng định nghĩa, cần phân biệt bằng `@Qualifier`, tên bean hoặc các thuộc tính phù hợp của `@MockitoBean`. Đừng giả định Spring tự chọn đúng một trong nhiều triển khai; test nên xác định rõ collaborator nào cần thay.

### Cần phân biệt với @InjectMocks

`@InjectMocks` là tiện ích Mockito để tạo/tiêm mock vào đối tượng Java trong một **unit test không cần Spring context**. Nó không có trách nhiệm thay bean trong `@WebMvcTest`.

```java
@ExtendWith(MockitoExtension.class)
class PureControllerUnitTest {
    @Mock CheckoutService service;
    @InjectMocks CheckoutController controller;

    // Có thể gọi controller.create(request) trực tiếp,
    // nhưng không kiểm tra HTTP routing hoặc JSON binding.
}
```

Mẫu này vẫn có giá trị khi mục tiêu là kiểm tra logic Java thuần của controller. Nó không thực thi Jackson/Bean Validation/HTTP exception resolver, nên **không phải thay thế tương đương** cho `@WebMvcTest`.

### @MockitoBean không đồng nghĩa chạy logic service thật

Việc dùng bean mock trong context chỉ cho phép controller khởi tạo và nhận phản hồi giả lập. Nếu web test cấu hình:

```java
when(checkoutService.quote("C-01", 2, 150_000L))
        .thenReturn(new CheckoutQuote("QT-101", 300_000L));
```

thì **300.000 VND là dữ liệu do test cung cấp**, không phải kết quả thuật toán service thật. Một lỗi làm service thật tính 200.000 VND vẫn có thể không bị web slice test phát hiện. Cần test riêng logic service ở tầng phù hợp.

## 7. Viết unit test riêng cho logic service

Để thấy rõ sự phân công, giả sử production có một triển khai service thuần:

```java
// QuoteIdSource.java
interface QuoteIdSource {
    String nextId();
}

// DefaultCheckoutService.java
final class DefaultCheckoutService implements CheckoutService {
    private final QuoteIdSource ids;

    DefaultCheckoutService(QuoteIdSource ids) {
        this.ids = ids;
    }

    @Override
    public CheckoutQuote quote(
            String customerId, int quantity, long unitPriceVnd) {
        if (customerId == null || customerId.isBlank()
                || quantity <= 0 || unitPriceVnd <= 0) {
            throw new IllegalArgumentException("Invalid quote");
        }

        long total = Math.multiplyExact(
                (long) quantity, unitPriceVnd);
        return new CheckoutQuote(ids.nextId(), total);
    }
}
```

Kiểm tra logic này **không cần Spring**:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class DefaultCheckoutServiceTest {
    @Mock QuoteIdSource ids;

    @Test
    void calculatesTotalWithRealServiceLogic() {
        when(ids.nextId()).thenReturn("QT-101");
        DefaultCheckoutService sut = new DefaultCheckoutService(ids);

        CheckoutQuote actual = sut.quote("C-01", 2, 150_000L);

        assertEquals(new CheckoutQuote("QT-101", 300_000L), actual);
        verify(ids).nextId();
    }

    @Test
    void rejectsZeroQuantityBeforeGeneratingId() {
        DefaultCheckoutService sut = new DefaultCheckoutService(ids);

        assertThrows(IllegalArgumentException.class,
                () -> sut.quote("C-01", 0, 150_000L));
        verifyNoInteractions(ids);
    }
}
```

Phân chia nhiệm vụ:

- **Web slice test:** JSON, status, validation, advice, truyền tham số đúng vào service.
- **Service unit test:** tính tiền thật, nhánh lỗi và tương tác với collaborator của service.
- **Integration test:** wiring thật, truy cập DB/gateway qua adapter và các quy tắc giao tiếp hệ thống cần xác minh.

Không cần dùng web slice test để kiểm tra từng helper của service; làm vậy sẽ vừa chậm hơn vừa khiến test phụ thuộc quá nhiều vào wiring.

## 8. Khi nào nên dùng ArgumentCaptor trong web slice test?

Ví dụ hiện tại gọi `checkoutService.quote(String, int, long)`, nên `verify` với giá trị cụ thể rõ nghĩa nhất. Nhưng nếu controller tạo một command record rồi truyền cho service:

```java
record CreateQuoteCommand(
        String customerId, int quantity, long unitPriceVnd) {}

interface QuoteCommandService {
    CheckoutQuote create(CreateQuoteCommand command);
}
```

thì test có thể dùng `ArgumentCaptor<CreateQuoteCommand>` để xem dữ liệu:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<CreateQuoteCommand> captor =
        ArgumentCaptor.forClass(CreateQuoteCommand.class);

// Sau khi MockMvc đã gửi HTTP request và controller gọi mock service:
verify(commandService).create(captor.capture());

CreateQuoteCommand command = captor.getValue();
assertEquals("C-01", command.customerId());
assertEquals(2, command.quantity());
assertEquals(150_000L, command.unitPriceVnd());
```

Đây là **trích đoạn cho biến thể controller có `QuoteCommandService`**, không phải phần bổ sung có thể chạy ngay cùng `CheckoutController` chính của bài. Cần có mock bean `commandService` tương ứng và controller gọi `create(...)` thật từ HTTP request.

Vì `CreateQuoteCommand` là record có `equals` theo giá trị, nếu đã biết toàn bộ command, cách gọn hơn là:

```java
verify(commandService).create(
        new CreateQuoteCommand("C-01", 2, 150_000L));
```

**Không sử dụng captor chỉ vì có thể:** khi giá trị trực tiếp đủ bảo vệ hợp đồng, thêm captor làm test dài hơn mà không thêm thông tin. Cũng không nên verify nội bộ của Spring MVC như số lần Jackson gọi accessor hoặc số lần binder chuyển kiểu.

## 9. Spring Security và filter: vì sao web test nhận 401/403?

`@WebMvcTest` có thể tích hợp các thành phần security/filter được cấu hình cho ứng dụng. Nếu dự án dùng Spring Security, một request `POST` có thể bị từ chối vì:

- Chưa xác thực → thường **401** (tùy chính sách entry point).
- Đã xác thực nhưng thiếu quyền → thường **403**.
- Thiếu CSRF token trên request thay đổi dữ liệu như POST → thường **403** khi CSRF được bật.

Đây không phải dấu hiệu `@MockitoBean` không hoạt động. Bộ lọc có thể chặn request **trước khi** controller chạy, nên `verifyNoInteractions(checkoutService)` có thể pass vì lý do hoàn toàn khác với validation.

### Cách 1 — Giữ bảo mật thật trong slice test

Nếu yêu cầu là kiểm tra cả hợp đồng bảo mật, hãy dùng công cụ Spring Security Test phù hợp. Một ví dụ minh họa, khi dự án có `spring-security-test` và cấu hình bảo mật tương ứng:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;

// Sau khi thiết lập mock service như ca thành công:
mvc.perform(post("/api/quotes")
        .with(user("customer").roles("CUSTOMER"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
                {
                  "customerId": "C-01",
                  "quantity": 2,
                  "unitPriceVnd": 150000
                }
                """))
   .andExpect(status().isOk());
```

Đây là **trích đoạn** đặt trong web test có đầy đủ fixture. Chính sách quyền thực tế có thể khác `CUSTOMER`; đừng mặc định cấp quyền đó luôn đủ. Nếu ứng dụng xác thực qua JWT/OAuth2, sử dụng đúng test support và cấu hình phù hợp thay vì tự giả định mọi request có thể dùng `user(...)`.

### Cách 2 — Chỉ kiểm tra MVC contract, cố ý bỏ filter

Khi yêu cầu **chỉ** là request mapping/serialization/validation, có thể dùng:

```java
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;

@WebMvcTest(CheckoutController.class)
@AutoConfigureMockMvc(addFilters = false)
class CheckoutControllerMvcOnlyTest {
    // ...
}
```

**Cảnh báo:** `addFilters = false` bỏ qua **các Servlet filter trong MockMvc**, không chỉ security filter. Test như vậy **không xác minh security, filter logging, correlation ID hay những hành vi có filter liên quan**. Chỉ chọn cách này khi chủ ý thu hẹp mục tiêu và có test riêng cho các ràng buộc bảo mật. Không dùng nó chỉ để làm xanh một test 403 mà chưa hiểu nguyên nhân.

## 10. Tương thích phiên bản: @MockitoBean và @MockBean

Đây là điểm thường gây lỗi import giữa các dự án:

| Môi trường | Annotation hay gặp | Ghi chú |
| --- | --- | --- |
| Spring Framework 6.2+ và Spring Boot phù hợp, ví dụ Boot 3.4+ | `org.springframework.test.context.bean.override.mockito.MockitoBean` | Cơ chế bean override do Spring TestContext cung cấp; ví dụ chính dùng cách này. |
| Spring Boot các phiên bản trước khi chuyển sang `@MockitoBean` | `org.springframework.boot.test.mock.mockito.MockBean` | Annotation cũ thuộc Spring Boot Test, hiện đã được đánh dấu deprecated ở Boot 3.4 hướng đến thay thế. |
| Unit test Mockito không dựng Spring context | `org.mockito.Mock` | Chỉ tạo mock cho Java test, **không đăng ký Spring bean**. |

Với dự án dùng phiên bản cũ, đoạn sau là **biến thể thay thế**, không dùng đồng thời với `@MockitoBean` cho cùng dependency:

```java
// Dành cho dự án Spring Boot cũ còn sử dụng @MockBean.
import org.springframework.boot.test.mock.mockito.MockBean;

@WebMvcTest(CheckoutController.class)
class CheckoutControllerLegacyWebMvcTest {
    @Autowired MockMvc mvc;
    @MockBean CheckoutService checkoutService;
}
```

Hãy kiểm tra version Spring Boot/Spring Framework thực tế trước khi sao chép import. Không nên thêm hai cơ chế override cho cùng một bean chỉ vì ví dụ trên mạng dùng annotation khác.

**Một sắc thái quan trọng:** tùy cách khai báo và bean có sẵn, `@MockitoBean` có thể **thay bean hiện hữu hoặc đăng ký bean mock mới** trong test context. Trong một web slice, service thật thường không được nạp; mock bean ở đây chủ yếu giúp constructor của controller nhận đủ dependency. Với một integration test muốn **bắt buộc** bean thật phải tồn tại để được thay, Spring Framework mới có tùy chọn như `enforceOverride = true`, nhưng tùy chọn đó **không thích hợp một cách máy móc** cho service vốn bị loại khỏi `@WebMvcTest`.

## 11. Khi controller có nhiều dependency hoặc nhiều bean cùng kiểu

Ví dụ controller có thêm hai service:

```java
@RestController
final class ShippingController {
    ShippingController(
            RateService rates,
            AuditService audit) {
        // ...
    }
}
```

Nếu dùng `@WebMvcTest(ShippingController.class)` mà các service không thuộc slice, cần **cung cấp bean** phù hợp cho cả hai dependency, hoặc import cấu hình/adapter được chủ đích kiểm tra. Một controller có 5–6 dependency có thể khiến web slice cần nhiều mock bean; đây cũng có thể là tín hiệu controller đang quá nhiều trách nhiệm.

Khi có hai bean cùng interface, việc override theo **type** có thể mơ hồ. Sử dụng qualifier hoặc bean name đúng theo context production. Ví dụ ý tưởng:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean
@Qualifier("domesticRateService")
RateService domesticRates;
```

Đây là đoạn minh họa khi context có bean `domesticRateService` phù hợp; không phải cấu hình độc lập. Tên bean, field name và qualifier có thể ảnh hưởng việc chọn bean để override và khả năng tái sử dụng context cache. Đặt tên nhất quán, chỉ override cái cần thiết.

### Cảnh giác với cấu hình làm mất tính “slice”

Một `@Import` đưa vào cấu hình quá rộng, `@ComponentScan` đặc biệt, hoặc một cấu hình application tự khởi tạo rất nhiều bean có thể khiến `@WebMvcTest` vô tình cần database, remote client, job scheduler. Khi context không khởi động, hãy đọc **root cause**: thiếu service bean trong slice, security config, property bắt buộc, hay cấu hình mở rộng ngoài ý muốn. Đừng lập tức đổi sang `@SpringBootTest` chỉ để “chạy được”, vì như vậy thay đổi mục tiêu kiểm thử và chi phí chạy.

## 12. Web slice test không thay thế contract/integration test

Một HTTP test xanh mới chứng minh những gì diễn ra **trong phạm vi được tải**, với service mock. Nó chưa chứng minh:

- Service thật tính đúng tiền khi giá vận chuyển hoặc chiết khấu thay đổi.
- Transaction và repository thật ghi dữ liệu đúng.
- JSON contract của một API bên ngoài mà service gọi còn tương thích.
- Message broker thật nhận sự kiện hoặc consumer xử lý chính xác.
- Security chain production đã được kiểm tra nếu test tắt filter.
- Cấu hình Spring production không có lỗi wiring ở những bean không thuộc slice.

Khi cần những cam kết đó, bổ sung **service unit test**, **repository/data slice test**, **contract test** hoặc **integration test** phù hợp. Không nên phóng đại phạm vi `@WebMvcTest` thành “kiểm thử toàn ứng dụng”.

### Web slice test có thể vẫn đáng giá hơn unit test controller thuần

Ngược lại, không nên bỏ `@WebMvcTest` chỉ vì đã có unit test gọi controller trực tiếp. Những lỗi như sai `@PostMapping`, thiếu `@Valid`, chuyển sai trường JSON, sai `Content-Type` hoặc thiếu `@ExceptionHandler` thường **không xuất hiện** khi chỉ gọi một Java method qua Mockito.

Phối hợp nhiều tầng test theo trách nhiệm sẽ cho phản hồi nhanh và rõ nguyên nhân hơn cố dùng một kiểu test duy nhất cho tất cả vấn đề.

## 13. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Context không dựng được, thiếu `CheckoutService` | Dùng `@Mock` thay vì mock bean trong Spring context; service thật bị loại khỏi slice. | Dùng `@MockitoBean` hoặc `@MockBean` theo phiên bản. |
| Test compile lỗi không tìm thấy `@MockitoBean` | Spring Framework cũ hơn hoặc import sai. | Kiểm tra phiên bản và annotation phù hợp; không trộn import. |
| Test trả 401/403 dù đã stub service | Security/CSRF/filter chặn request trước controller. | Kiểm tra chính sách security; dùng Spring Security Test hoặc scope MVC-only có chủ đích. |
| Test invalid JSON không trả 400 | Thiếu `@Valid` hoặc thiếu Bean Validation implementation. | Kiểm tra annotation request và starter validation. |
| Test 503 trả 500 hoặc không map lỗi | Exception handler không nằm trong slice hoặc bắt sai loại exception. | Kiểm tra `@RestControllerAdvice`/`@Import` và exception type. |
| `verify(service)` báo không có lời gọi | Request chưa đến controller, sai mapping, validation thất bại hoặc security chặn. | Xem HTTP status/response trước, rồi verify. |
| Mockito strictness báo unused stubbing | Cấu hình stub nhưng request bị chặn trước khi tới service. | Sửa điều kiện request hoặc bỏ stub dư; không đặt `lenient` bừa bãi. |
| Test chậm, đòi DB hoặc secrets | Import cấu hình rộng hoặc dùng full context ngoài dự định. | Thu hẹp `@WebMvcTest`, chỉ import MVC components cần thiết. |
| Có nhiều bean cùng interface | Mock bean override không xác định duy nhất đích. | Dùng qualifier/tên bean phù hợp. |
| Các test dùng chung context và ảnh hưởng nhau | Mutable singleton thực, tài nguyên ngoài hoặc cấu hình cache không cô lập. | Tránh stateful test fixture; kiểm tra lifecycle và context customization. |

### Điều không nên làm để test xanh

**Không** dùng `@MockBean` hoặc `@MockitoBean` để giả lập chính controller, rồi chỉ verify controller được gọi: như vậy HTTP mapping thật có thể không được kiểm tra. **Không** vô hiệu hóa mọi filter nếu yêu cầu bảo mật thuộc hợp đồng. **Không** mock mọi helper/service/repository trong full application context nếu mục tiêu chỉ là một controller. **Không** thêm `verifyNoMoreInteractions` lên tất cả mock chỉ để kiểm tra chi tiết triển khai của ứng dụng.

## 14. Quy trình thực hành cho một endpoint mới

1. **Viết hợp đồng HTTP:** ví dụ `POST /api/quotes` nhận JSON với `customerId`, `quantity`, `unitPriceVnd`; trả 200 với `quoteId` và `totalVnd` khi thành công.
2. **Xác định SUT của web test:** controller thật và MVC pipeline; service chỉ là collaborator cần thay.
3. **Chọn `@WebMvcTest(CheckoutController.class)`:** chỉ kiểm tra slice mong muốn. `@Import` advice hoặc configuration nhỏ khi thật sự cần.
4. **Đăng ký mock trong context:** `@MockitoBean CheckoutService checkoutService`, không nhầm với `@Mock`.
5. **Stub đúng kịch bản:** `when(checkoutService.quote(...)).thenReturn(...)` hoặc `thenThrow(...)`. Không stub trong ca validation phải dừng trước service.
6. **Gửi request bằng `MockMvc`:** khai báo method/path, `Content-Type`, JSON body; kiểm tra HTTP status và JSON path trước.
7. **Verify ranh giới có ý nghĩa:** service nhận đúng đối số, không được gọi khi request sai; tránh đếm mọi lời gọi nội bộ.
8. **Kiểm tra security/filter rõ ràng:** nếu request bị chặn, xác định đó là hành vi mong muốn hay ngoài mục tiêu test. Đừng tắt filter mặc định.
9. **Viết test riêng cho service:** giữ thuật toán nghiệp vụ chạy thật với mock/fake ở tầng phụ thuộc thích hợp.
10. **Đánh giá độ bền khi refactor:** nếu service được đổi implementation nhưng HTTP contract không đổi, web slice test nên tiếp tục xanh.

## 15. Bài tập tự kiểm tra

**Bài 1.** Một `@WebMvcTest` không khởi động được vì controller cần `CheckoutService`. Test đã khai báo `@Mock CheckoutService service`. Vì sao không đủ?

**Đáp án:** `@Mock` chỉ tạo Mockito object bên ngoài cơ chế đăng ký bean của Spring context. Dùng `@MockitoBean` (hoặc `@MockBean` trong dự án Spring Boot cũ) để cung cấp một bean mà Spring có thể inject vào controller.

**Bài 2.** Test đã stub service trả `300_000L` và response cũng trả `300_000L`. Điều này có chứng minh service thật tính tiền đúng không?

**Đáp án:** Không. Web slice test chỉ xác minh controller biến phản hồi giả của service thành HTTP response đúng. Dùng unit test của service với logic thật để kiểm tra phép tính.

**Bài 3.** Request có `quantity = 0`, controller dùng `@Valid @RequestBody`, DTO có `@Min(1)`. Kết quả kỳ vọng là gì?

**Đáp án:** Với Bean Validation được cấu hình đầy đủ và request tới controller, Spring MVC nên trả 400; service mock không được gọi. Kiểm tra `status().isBadRequest()` và `verifyNoInteractions(service)`.

**Bài 4.** POST trong `@WebMvcTest` trả 403 trước khi service mock nhận lời gọi. Nguyên nhân có thể là gì?

**Đáp án:** Spring Security/CSRF/filter có thể chặn request. Đọc security configuration, thêm user/token/CSRF test support phù hợp; chỉ dùng `@AutoConfigureMockMvc(addFilters = false)` nếu chủ ý kiểm tra MVC mà không kiểm tra filter.

**Bài 5.** Khi service ném `QuoteUnavailableException`, nên kiểm tra ở web slice điều gì?

**Đáp án:** Exception handler của web slice biến exception thành status/JSON được công bố trong API contract, ví dụ 503 và mã `QUOTE_UNAVAILABLE`, không nhất thiết trả nguyên văn thông điệp kỹ thuật.

**Bài 6.** Khi nào nên dùng `ArgumentCaptor` để kiểm tra command do controller tạo?

**Đáp án:** Khi cần xem riêng vài trường hoặc mối quan hệ dữ liệu trong command. Với record và toàn bộ giá trị đã biết, `verify(service).create(new CreateQuoteCommand(...))` có thể ngắn hơn.

**Bài 7.** Có hai bean `RateService` cùng kiểu. `@MockitoBean RateService rates` tự biết bean nào phải thay không?

**Đáp án:** Không nên dựa vào suy đoán. Sử dụng qualifier hoặc tên bean phù hợp và cấu hình rõ ràng để chọn đích override.

**Bài 8.** `@WebMvcTest` và `@SpringBootTest` khác nhau chủ yếu ở đâu?

**Đáp án:** `@WebMvcTest` tạo context tập trung vào tầng web, nhanh và cô lập tầng dưới; `@SpringBootTest` dựng context rộng hơn để kiểm tra wiring/hành vi tích hợp, đòi hỏi nhiều bean và cấu hình hơn.

**Bài 9.** Vì sao không nên dùng `verifyNoMoreInteractions(service)` trong mọi web test?

**Đáp án:** Vì đó thường là kiểm chứng quá chặt chi tiết triển khai; chỉ verify những lời gọi, số lần hoặc đối số thực sự thuộc hợp đồng nghiệp vụ.

**Bài 10.** Viết một test API trả 400 với trường `customerId` bị thiếu có cần cấu hình `when(service.quote(...))` không?

**Đáp án:** Không, vì validation phải chặn trước service. Stub không dùng có thể gây vấn đề với strict stubbing; chỉ cần gửi JSON thiếu trường, assert 400 và `verifyNoInteractions(service)`.

## Ghi nhớ

**Web slice test thay phụ thuộc ngay trong Spring ApplicationContext, không chỉ ở lớp test Mockito.** Dùng `@WebMvcTest` để kiểm tra controller và MVC pipeline thật, `@MockitoBean` (hoặc `@MockBean` theo phiên bản) để cung cấp mock bean của service, và `MockMvc` để gửi request rồi assert status/JSON. Giữ logic service thật cho những unit test khác, kiểm tra security/filter theo đúng mục tiêu và chỉ `verify` các tương tác nghiệp vụ quan trọng. Cách phân tách này giúp kiểm thử Spring vừa nhanh, vừa chính xác về phạm vi, vừa đủ bền khi refactor.
