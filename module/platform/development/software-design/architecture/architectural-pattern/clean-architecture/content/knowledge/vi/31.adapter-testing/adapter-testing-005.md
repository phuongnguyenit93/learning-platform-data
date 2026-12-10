# Kiểm thử HTTP adapter, mã trạng thái, validation và chuyển đổi lỗi

HTTP adapter là ranh giới chuyển đổi giữa giao thức HTTP và Use Case. Nó nhận path, query, header và JSON; kiểm tra cấu trúc input; chuyển request thành command của Application; sau đó chuyển kết quả hoặc lỗi phía trong thành status code và response body theo API contract.

Trong Clean Architecture, controller không nên trở thành nơi chứa chính sách nghiệp vụ. Nó biết HTTP và DTO; Application biết command, result và port; Domain bảo vệ invariant. Kiểm thử HTTP adapter cần chứng minh việc chuyển đổi qua boundary là đúng: route và method, validation, status, header, JSON và error mapping. Bài thuộc chương **Kiểm thử adapter** của module SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE, có mục tiêu tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule.

Trọng tâm là **“Kiểm thử HTTP adapter, mã trạng thái, validation và chuyển đổi lỗi”**. Ví dụ dùng Java 17, Spring MVC, Bean Validation, JUnit 5 và MockMvc.

## 1. HTTP adapter chịu trách nhiệm điều gì?

Một HTTP adapter thường thực hiện bốn việc:

1. **Nhận và phân tích request:** route, HTTP method, path variable, query, header và body.
2. **Kiểm tra input ở boundary:** JSON có đọc được không, field bắt buộc có mặt không, định dạng và giới hạn có hợp lệ không.
3. **Gọi Application:** chuyển DTO thành command và truyền dữ liệu xác thực đã được adapter tin cậy.
4. **Tạo HTTP response:** ánh xạ Application result hoặc lỗi sang status, header và response body.

~~~mermaid
flowchart LR
    HTTP["HTTP request"] --> CTRL["Controller / Inbound adapter"]
    CTRL --> VALID["Parse + input validation"]
    VALID --> CMD["Application command"]
    CMD --> UC["Use Case"]
    UC --> RESULT["Application result"]
    RESULT --> MAP["HTTP response mapping"]
    MAP --> RESPONSE["Status + headers + JSON"]
~~~

Adapter không nên quyết định quy tắc như “khóa học đã đủ chỗ” bằng cách tự truy vấn database. Đó là quyết định của Domain/Application. Adapter chỉ chuyển kết quả COURSE_FULL thành cách biểu diễn HTTP đã thống nhất, ví dụ 409 Conflict.

## 2. Phân biệt validation ở HTTP boundary và quy tắc nghiệp vụ

| Kiểm tra | Ví dụ | Nơi phù hợp |
| --- | --- | --- |
| Cấu trúc/giao thức | JSON sai cú pháp, thiếu body, content type không hỗ trợ | HTTP framework/adapter |
| Định dạng input | title rỗng, capacity không phải số dương | DTO validation ở inbound adapter |
| Quy tắc nghiệp vụ | Tên khóa học đã tồn tại, actor không có quyền, khóa học đã đầy | Application/Domain |
| Ràng buộc dữ liệu cuối cùng | Unique constraint, foreign key | Database adapter/database |

DTO validation giúp từ chối request sai trước khi gọi Use Case. Nhưng không được chuyển toàn bộ business validation vào annotation trên request DTO. Quy tắc nghiệp vụ phải tiếp tục được bảo vệ khi Use Case được gọi từ CLI, message consumer hoặc adapter khác.

Ví dụ request tạo khóa học:

~~~java
// adapter/in/web/CreateCourseHttpRequest.java
package com.acme.learning.adapter.in.web;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateCourseHttpRequest(
        @NotBlank(message = "TITLE_REQUIRED")
        @Size(max = 120, message = "TITLE_TOO_LONG")
        String title,

        @NotNull(message = "CAPACITY_REQUIRED")
        @Min(value = 1, message = "CAPACITY_TOO_SMALL")
        @Max(value = 5000, message = "CAPACITY_TOO_LARGE")
        Integer capacity) {}
~~~

Dùng Integer thay vì int để phân biệt field bị thiếu (null) với giá trị 0. Annotation chỉ kiểm tra input shape và giới hạn được công bố ở HTTP contract; Domain vẫn phải bảo vệ invariant khi được gọi trực tiếp.

## 3. Application contract không chứa HTTP type

Use Case nhận command và trả kết quả trung lập:

~~~java
// application/model/CreateCourseCommand.java
package com.acme.learning.application.model;

public record CreateCourseCommand(String title, int capacity) {}
~~~

~~~java
// application/model/CreateCourseResult.java
package com.acme.learning.application.model;

public sealed interface CreateCourseResult
        permits CreateCourseResult.Created,
                CreateCourseResult.DuplicateName {
    record Created(String courseId) implements CreateCourseResult {}
    record DuplicateName() implements CreateCourseResult {}
}
~~~

~~~java
// application/port/in/CreateCourseUseCase.java
package com.acme.learning.application.port.in;

import com.acme.learning.application.model.*;

public interface CreateCourseUseCase {
    CreateCourseResult execute(CreateCourseCommand command);
}
~~~

Application không trả ResponseEntity, HttpStatus, ProblemDetail hoặc MethodArgumentNotValidException. Những type đó thuộc HTTP adapter. Nhờ vậy cùng Use Case có thể được gọi từ HTTP, CLI hoặc message consumer mà không cần giả lập request web.

## 4. Controller chuyển đổi request và result

Response DTO cũng thuộc adapter:

~~~java
// adapter/in/web/CourseCreatedHttpResponse.java
package com.acme.learning.adapter.in.web;

public record CourseCreatedHttpResponse(String id, String title) {}
~~~

Error response có mã ổn định, không dùng exception message nội bộ:

~~~java
// adapter/in/web/ApiErrorResponse.java
package com.acme.learning.adapter.in.web;

public record ApiErrorResponse(String code, String message) {}
~~~

Controller chỉ map input/output:

~~~java
// adapter/in/web/CourseHttpController.java
package com.acme.learning.adapter.in.web;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.CreateCourseUseCase;
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/courses")
public final class CourseHttpController {
    private final CreateCourseUseCase useCase;

    public CourseHttpController(CreateCourseUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping
    public ResponseEntity<?> create(
            @Valid @RequestBody CreateCourseHttpRequest request) {
        var command = new CreateCourseCommand(
                request.title().trim(), request.capacity());

        var result = useCase.execute(command);

        if (result instanceof CreateCourseResult.Created created) {
            var body = new CourseCreatedHttpResponse(
                    created.courseId(), command.title());
            return ResponseEntity
                    .created(URI.create("/api/courses/" + created.courseId()))
                    .body(body);
        }

        return ResponseEntity.status(409).body(
                new ApiErrorResponse(
                        "COURSE_NAME_EXISTS",
                        "A course with this name already exists"));
    }
}
~~~

Ở đây:

- 201 Created biểu thị resource đã được tạo; header Location trỏ tới resource mới.
- 409 Conflict biểu thị request hợp lệ về cú pháp nhưng xung đột với trạng thái nghiệp vụ.
- Controller không truy vấn repository hoặc tự quyết định tên đã tồn tại.
- Response không trả object Domain hoặc entity JPA.

Trong dự án lớn, có thể tách mapper riêng để controller ngắn hơn. Mapper vẫn thuộc adapter vì nó chuyển DTO HTTP và Application model.

## 5. Chuẩn hóa lỗi validation và lỗi request

Spring MVC có thể ném MethodArgumentNotValidException khi DTO không thỏa Bean Validation và HttpMessageNotReadableException khi JSON sai hoặc không thể deserialize. HTTP adapter cần chuyển chúng thành response ổn định.

~~~java
// adapter/in/web/CourseHttpExceptionHandler.java
package com.acme.learning.adapter.in.web;

import java.util.Comparator;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public final class CourseHttpExceptionHandler {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ApiErrorResponse> invalidFields(
            MethodArgumentNotValidException ex) {
        String code = ex.getBindingResult().getFieldErrors().stream()
                .sorted(Comparator.comparing(error -> error.getField()))
                .map(error -> error.getDefaultMessage())
                .findFirst()
                .orElse("INVALID_REQUEST");

        return ResponseEntity.badRequest().body(
                new ApiErrorResponse(code, "Request validation failed"));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ApiErrorResponse> malformedJson(
            HttpMessageNotReadableException ex) {
        return ResponseEntity.badRequest().body(
                new ApiErrorResponse(
                        "MALFORMED_REQUEST",
                        "Request body is missing or malformed"));
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ApiErrorResponse> unexpected(Exception ex) {
        // Log exception tại error boundary; không đưa ex.getMessage() ra client.
        return ResponseEntity.internalServerError().body(
                new ApiErrorResponse(
                        "INTERNAL_ERROR",
                        "An unexpected error occurred"));
    }
}
~~~

Trong production, error boundary cần ghi log có correlation ID và giữ cause để chẩn đoán. Không log stack trace lặp ở controller, Use Case và advice. Response client không được chứa SQL, hostname, stack trace, credential hoặc message từ provider.

Nếu API cần trả danh sách nhiều field error, tạo response có errors gồm field và code, sắp xếp ổn định. Đừng để client phụ thuộc vào message mặc định có thể thay đổi theo phiên bản framework hoặc locale.

## 6. Chọn status code theo contract, không theo tên exception tùy tiện

| Trường hợp | HTTP status thường dùng | Ý nghĩa |
| --- | --- | --- |
| Tạo resource thành công | 201 Created | Resource mới đã được tạo |
| Đọc/cập nhật thành công | 200 OK hoặc 204 No Content | Có response body hoặc không |
| Request sai cú pháp/validation | 400 Bad Request | Client cần sửa request |
| Chưa xác thực | 401 Unauthorized | Cần credential hợp lệ |
| Đã xác thực nhưng thiếu quyền | 403 Forbidden | Actor không được phép |
| Không tìm thấy hoặc bị ẩn theo policy | 404 Not Found | Resource không khả dụng trong phạm vi API |
| Xung đột trạng thái nghiệp vụ | 409 Conflict | Ví dụ tên trùng hoặc version conflict |
| Content-Type không hỗ trợ | 415 Unsupported Media Type | Client gửi định dạng không được chấp nhận |
| Quá tải hoặc dependency tạm thời lỗi | 503 Service Unavailable | Có thể retry theo contract |
| Lỗi không dự kiến | 500 Internal Server Error | Không tiết lộ chi tiết nội bộ |

Status code phải phản ánh contract của API. Không map mọi exception thành 400; lỗi database hoặc bug không phải lỗi do client. Không trả 404 cho mọi lỗi để che outage.

401 và 403 thường được tạo bởi security filter chain trước khi controller chạy. Vì vậy, kiểm thử chúng cần cấu hình authentication/authorization thật trong test slice hoặc integration test phù hợp, không chỉ mock Use Case.

## 7. Test HTTP adapter bằng MockMvc

@WebMvcTest khởi tạo lát cắt Spring MVC và MockMvc gửi request qua mapping, binding, validation, serialization và controller advice mà không mở socket HTTP thật. Mock Use Case để tập trung kiểm tra inbound adapter.

~~~java
@WebMvcTest(CourseHttpController.class)
@AutoConfigureMockMvc(addFilters = false) // Security filter chain được test riêng ở mục 12.
@Import(CourseHttpExceptionHandler.class)
class CourseHttpControllerTest {
    @Autowired
    MockMvc mvc;

    @MockBean
    CreateCourseUseCase useCase;

    @Test
    void createsCourseAndReturnsLocation() throws Exception {
        when(useCase.execute(any()))
                .thenReturn(new CreateCourseResult.Created("course-42"));

        mvc.perform(post("/api/courses")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("""
                    {"title":"Clean Architecture","capacity":30}
                    """))
            .andExpect(status().isCreated())
            .andExpect(header().string(
                    "Location", "/api/courses/course-42"))
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.id").value("course-42"))
            .andExpect(jsonPath("$.title").value("Clean Architecture"));

        var captor = ArgumentCaptor.forClass(CreateCourseCommand.class);
        verify(useCase).execute(captor.capture());
        assertEquals("Clean Architecture", captor.getValue().title());
        assertEquals(30, captor.getValue().capacity());
    }
}
~~~

Test chứng minh cả HTTP contract lẫn mapping từ request sang command. Nó không kiểm tra logic tạo Course bên trong Use Case; phần đó cần Application/Domain tests riêng.

## 8. Test validation phải chứng minh Use Case chưa được gọi

~~~java
@Test
void rejectsBlankTitleAndInvalidCapacityBeforeCallingUseCase()
        throws Exception {
    mvc.perform(post("/api/courses")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"title":"   ","capacity":0}
                """))
        .andExpect(status().isBadRequest())
        .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
        .andExpect(jsonPath("$.code").exists());

    verifyNoInteractions(useCase);
}
~~~

Assertion verifyNoInteractions quan trọng: nó chứng minh request sai bị chặn ở HTTP boundary trước khi Use Case chạy. Nếu chỉ kiểm tra 400, một controller có thể gọi Use Case rồi mới trả lỗi mà test vẫn pass.

~~~java
@Test
void rejectsMissingCapacity() throws Exception {
    mvc.perform(post("/api/courses")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"title":"Clean Architecture"}
                """))
        .andExpect(status().isBadRequest());

    verifyNoInteractions(useCase);
}
~~~

## 9. Test chuyển đổi business result thành status và body

~~~java
@Test
void mapsDuplicateCourseNameToConflict() throws Exception {
    when(useCase.execute(any()))
            .thenReturn(new CreateCourseResult.DuplicateName());

    mvc.perform(post("/api/courses")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"title":"Clean Architecture","capacity":30}
                """))
        .andExpect(status().isConflict())
        .andExpect(jsonPath("$.code").value("COURSE_NAME_EXISTS"));

    verify(useCase).execute(any());
}
~~~

Một result khác phải có test tương ứng: CourseNotFound thường thành 404; CourseFull có thể thành 409; Forbidden thành 403 nếu actor đã xác thực. Bảng mapping này là API contract nên cần được review như một phần của thay đổi nghiệp vụ.

Không kiểm tra controller gọi đúng private mapper method. Hãy kiểm tra response cuối cùng mà client quan sát được.

## 10. Test JSON sai, content type sai và method không được hỗ trợ

JSON sai cú pháp:

~~~java
@Test
void mapsMalformedJsonToBadRequest() throws Exception {
    mvc.perform(post("/api/courses")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code").value("MALFORMED_REQUEST"));

    verifyNoInteractions(useCase);
}
~~~

Content-Type không được hỗ trợ:

~~~java
@Test
void rejectsUnsupportedContentType() throws Exception {
    mvc.perform(post("/api/courses")
            .contentType(MediaType.TEXT_PLAIN)
            .content("title=Clean Architecture"))
        .andExpect(status().isUnsupportedMediaType());

    verifyNoInteractions(useCase);
}
~~~

Method không được route hỗ trợ:

~~~java
@Test
void rejectsUnsupportedHttpMethod() throws Exception {
    mvc.perform(get("/api/courses"))
        .andExpect(status().isMethodNotAllowed());
}
~~~

Các status 415 và 405 có thể do Spring MVC xử lý trước controller advice. Test cần xác nhận hành vi của API, không ép mọi lỗi framework đi qua cùng một handler.

## 11. Test lỗi không dự kiến mà không lộ thông tin nội bộ

~~~java
@Test
void mapsUnexpectedFailureToSafeInternalError() throws Exception {
    when(useCase.execute(any()))
            .thenThrow(new IllegalStateException("database host is private"));

    mvc.perform(post("/api/courses")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"title":"Clean Architecture","capacity":30}
                """))
        .andExpect(status().isInternalServerError())
        .andExpect(jsonPath("$.code").value("INTERNAL_ERROR"))
        .andExpect(jsonPath("$.message")
                .value("An unexpected error occurred"))
        .andExpect(content().string(not(containsString("database host"))));
}
~~~

Test này kiểm tra response contract, không kiểm tra logger nội bộ. Logging cần được kiểm tra riêng bằng appender nếu có yêu cầu vận hành cụ thể. Một lỗi cho cùng request nên có một nơi ghi stack trace cuối cùng; không log rồi ném lại ở mọi tầng.

## 12. Test security status ở đúng boundary

Nếu API có Spring Security:

- Request không credential hợp lệ thường phải nhận 401.
- Principal hợp lệ nhưng thiếu authority nhận 403.
- Principal có quyền nhưng resource không nằm trong phạm vi nhìn thấy có thể nhận 404 theo policy.

Dùng WithMockUser chỉ khi ứng dụng thực sự dùng principal tương thích. Nếu ứng dụng dùng custom principal, tạo Authentication đúng kiểu. Với POST/PUT/PATCH/DELETE, cấu hình CSRF trong test theo policy của ứng dụng; test cần chứng minh lỗi đến từ authentication/authorization, không phải CSRF filter.

Không mock controller để kiểm tra security filter chain. Dùng @WebMvcTest với security configuration hoặc @SpringBootTest khi cần xác minh toàn bộ chain.

## 13. Phân biệt adapter test và end-to-end integration test

| Test | Chứng minh được | Không chứng minh được |
| --- | --- | --- |
| Controller unit test | Mapping thuần của method nếu gọi trực tiếp | Routing, JSON binding, validation, filter chain |
| @WebMvcTest + MockMvc | Route, binding, validation, status, headers, serialization, advice | Database/broker/provider thật |
| @SpringBootTest + MockMvc | MVC và cấu hình application context rộng hơn | Socket/network thật |
| Random-port integration test | HTTP server, filter chain và wiring thực | Mọi hành vi production bên ngoài môi trường test |

Dùng test slice để bao phủ nhanh contract HTTP. Chỉ thêm integration test toàn ứng dụng cho các rủi ro cần xác minh như security filter chain, CORS, serialization configuration hoặc wiring của exception handler.

## 14. Anti-pattern cần tránh

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Controller chứa business rule | Chính sách bị gắn với HTTP | Đưa vào Use Case/Domain |
| Application trả ResponseEntity | Dependency Rule bị đảo | Application result trung lập |
| Mọi exception thành 400 | Che lỗi server và outage | Map theo nguyên nhân và contract |
| Trả exception message cho client | Rò thông tin nội bộ | Error code/message an toàn |
| Chỉ assert status, bỏ qua body/header | Contract sai vẫn pass | Kiểm tra status, header, JSON quan trọng |
| Test validation nhưng không verify Use Case | Request sai có thể đã chạy nghiệp vụ | verifyNoInteractions |
| Mock Use Case rồi kết luận Domain đúng | Không test business rule | Domain/Application tests riêng |
| Assert thứ tự gọi private helper | Test dễ vỡ khi refactor | Assert response và side effect contract |
| Dùng @WebMvcTest để kết luận DB transaction đúng | Test sai boundary | Persistence integration test |

## 15. Checklist review

- [ ] Route và HTTP method đúng contract.
- [ ] DTO chỉ chứa field client được phép gửi.
- [ ] Bean Validation kiểm tra input shape và giới hạn ở boundary.
- [ ] Request invalid không gọi Use Case.
- [ ] Controller chuyển DTO thành Application command, không chứa business policy.
- [ ] Application result được map sang status code nhất quán.
- [ ] Response có content type, header và JSON schema phù hợp.
- [ ] JSON sai, content type sai và method sai được xử lý rõ.
- [ ] Error response không lộ stack trace, SQL, hostname hoặc secret.
- [ ] 401 và 403 được test với principal phù hợp ở security boundary.
- [ ] HTTP adapter tests tách biệt với Domain, Application và persistence tests.
- [ ] Test tập trung vào hành vi client quan sát, không khóa chi tiết triển khai.

## 16. Tổng kết

Kiểm thử HTTP adapter nhằm bảo vệ **hợp đồng giữa giao thức HTTP và Use Case**:

- Request được parse và validate đúng ở inbound boundary.
- Application nhận command trung lập, không nhận HTTP type.
- Business result được ánh xạ sang status và response body rõ ràng.
- Lỗi validation, malformed JSON và lỗi không dự kiến có response an toàn.
- Test xác minh status, header, body và việc Use Case có hoặc không được gọi.
- MockMvc kiểm tra MVC boundary; integration test kiểm tra filter chain và wiring cần thiết.

Câu hỏi review cuối cùng: **“Với request hợp lệ, request sai định dạng, xung đột nghiệp vụ và lỗi server, client có nhận đúng status/body đã công bố, còn Use Case chỉ chạy khi request vượt qua validation ở HTTP boundary hay không?”** Nếu test trả lời được cả hai phần, adapter đang bảo vệ đúng ranh giới HTTP.
