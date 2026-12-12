# Kiểm tra serialization, deserialization và ánh xạ DTO

## 1. Vì sao hợp đồng dữ liệu là một ranh giới tích hợp quan trọng?

Một yêu cầu ghi danh gửi từ ứng dụng web tới Spring Boot có thể có JSON hoàn toàn hợp lệ về cú pháp nhưng vẫn sai hợp đồng: trường `courseId` bị đổi thành `course_id`, ngày bắt đầu được hiểu nhầm theo múi giờ, giá trị `null` bị coi như “không gửi”, hoặc mapper vô tình gán `learnerId` vào `courseId`. Phía service có thể hoạt động đúng khi nhận Java object do unit test tự dựng, nhưng ứng dụng thực vẫn thất bại khi đi qua HTTP, database hoặc message broker.

Trong kiểm thử tích hợp, **dữ liệu phải đi qua đúng các bước chuyển đổi mà production thực hiện**:

1. **Serialization**: chuyển object/sự kiện thành biểu diễn truyền tải hoặc lưu trữ, ví dụ Java object → JSON.
2. **Deserialization**: đọc biểu diễn ấy trở lại object, ví dụ JSON body → Java request DTO.
3. **Ánh xạ DTO** (*DTO mapping*): chuyển giữa mô hình ở các ranh giới, ví dụ `CreateEnrollmentRequest` → `EnrollmentCommand` → domain entity → `EnrollmentResponse`.
4. **Validation và contract enforcement**: kiểm tra các ràng buộc về trường bắt buộc, kiểu dữ liệu, giá trị hợp lệ, phiên bản schema và bất biến nghiệp vụ.

Một bài test chỉ gọi trực tiếp `service.enroll(new EnrollmentCommand(...))` có thể chứng minh nghiệp vụ, nhưng **bỏ qua JSON decoder, controller binding và DTO mapper**. Ngược lại, một test dùng `ObjectMapper` riêng biệt có thể chứng minh JSON conversion nhưng **không chứng minh mapping tới service và PostgreSQL đúng**. Chúng là các bằng chứng bổ sung cho nhau, không thay thế cho nhau.

Đây là bài thuộc chương **Dữ liệu và hợp đồng** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Mục tiêu của module là thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa **API, service, database, messaging và phụ thuộc bên ngoài**, thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để bộ test ổn định trên CI.

### Kết quả học tập

Sau bài này, bạn có thể:

- Xây dựng ma trận kiểm thử cho JSON serialization, deserialization, validation và ánh xạ DTO.
- Phân biệt lỗi `400 Bad Request` do đọc JSON, lỗi validation và lỗi nghiệp vụ sau khi mapping.
- Viết `@JsonTest`, `@WebMvcTest` và `@SpringBootTest` theo đúng phạm vi của chúng.
- Kiểm tra DTO–command–domain–response mapping bằng dữ liệu có khả năng phát hiện đảo trường, mất trường và sai enum.
- Dùng PostgreSQL Testcontainers xác minh giá trị từ JSON thực sự được lưu đúng qua API và service.
- Kiểm tra hợp đồng sự kiện Kafka/outbox cùng các quy tắc tương thích phiên bản, thời gian và số thập phân.
- Thiết kế fixture, transaction, oracle và CI test độc lập, không “xanh giả” vì round-trip hoặc mock.

## 2. Bốn mô hình dữ liệu thường xuất hiện trong một yêu cầu

Xem luồng ghi danh học viên:

```mermaid
flowchart LR
    A["HTTP JSON<br/>wire format"] -->|Deserialization| B["CreateEnrollmentRequest<br/>transport DTO"]
    B -->|Validation| C["DTO hợp lệ"]
    C -->|DTO mapping| D["EnrollmentCommand<br/>application input"]
    D -->|Business rules| E["Enrollment / Entity<br/>domain + persistence"]
    E -->|Database mapping| F[("PostgreSQL")]
    E -->|Response mapping| G["EnrollmentResponse<br/>transport DTO"]
    G -->|Serialization| H["HTTP JSON response"]
    E -->|Event mapping| I["EnrollmentCreatedEvent"]
    I -->|Serialization| J["Outbox JSON / Kafka record"]
```

| Loại mô hình | Ai sở hữu? | Ví dụ dữ liệu | Điều cần bảo vệ |
| --- | --- | --- | --- |
| **Wire format** | Hợp đồng với API consumer/producer | JSON key `learnerId`, `startsOn` | Tên trường, kiểu, cách ghi ngày, nullability |
| **Request/response DTO** | HTTP adapter | `CreateEnrollmentRequest`, `EnrollmentResponse` | Không lộ field nội bộ, không bỏ sót field công khai |
| **Command/domain model** | Application và domain | `EnrollmentCommand`, `EnrollmentStatus` | Business invariant, ID được phép nhận, ownership |
| **Persistence model** | Repository và schema DB | Entity `EnrollmentEntity`, cột `course_id` | Foreign key, constraint, precision, mapping DB |
| **Event contract** | Producer/consumer message | `EnrollmentCreatedEvent` | Event name, version, key, payload, backward compatibility |

**Không gộp các kiểu này chỉ vì tất cả đều có `learnerId`.** Một entity có thể chứa `internalAuditState` hoặc `version` mà response công khai không được xuất ra. Một request không nên cho client tự đặt `id`, `createdAt` hoặc `status=APPROVED` khi nghiệp vụ chỉ cho service quyết định những giá trị đó.

### Vị trí phát hiện lỗi

| Bước lỗi | Triệu chứng | Bài test phù hợp |
| --- | --- | --- |
| JSON key/format không đúng | Client không đọc được body; field bị bỏ qua | `@JsonTest` và HTTP contract test |
| Request JSON không bind vào DTO | `400`; missing/null/type mismatch | `MockMvc` với JSON thật |
| DTO map sang command sai | Service nhận nhầm learner/course | Mapper test + API-to-DB test |
| Entity lưu sai cột | DB có course ID của người khác | PostgreSQL Testcontainers + query độc lập |
| Entity map response sai | `201` nhưng body trả ID/status khác DB | HTTP response + JDBC oracle |
| Event JSON không tương thích | Consumer không deserialize hoặc hiểu sai payload | Event contract test + Kafka integration |

## 3. Định nghĩa một hợp đồng JSON có thể kiểm thử

Giả sử API `POST /api/enrollments` nhận:

```json
{
  "learnerId": "11111111-1111-4111-8111-111111111111",
  "courseId": "22222222-2222-4222-8222-222222222222",
  "startsOn": "2027-03-01"
}
```

Khi tạo thành công, API trả `201 Created` với body minh họa:

```json
{
  "enrollmentId": "33333333-3333-4333-8333-333333333333",
  "status": "ACTIVE",
  "createdAt": "2027-02-28T09:15:30Z"
}
```

Giải thích contract:

- `learnerId` và `courseId`: UUID, bắt buộc; giá trị phải tham chiếu thực thể có thật.
- `startsOn`: **ngày lịch** ở dạng ISO `yyyy-MM-dd`, không phải timestamp; quy tắc ngày hợp lệ so với hiện tại thuộc business validation.
- `enrollmentId`: ID do server tạo, không nhận từ request.
- `status`: một giá trị thuộc tập enum công khai, ví dụ `ACTIVE`; không trực tiếp lộ mọi trạng thái nội bộ.
- `createdAt`: một thời điểm có offset xác định, ví dụ UTC `Z`; không phải chuỗi giờ địa phương thiếu timezone.

Thông tin ví dụ được gắn với một ngày trong tương lai chỉ nhằm minh họa định dạng; test production nên dùng `Clock` điều khiển được thay vì giả định “hôm nay” cố định.

### 3.1. DTO Java dùng record và Bean Validation

```java
import java.time.LocalDate;
import java.util.UUID;
import jakarta.validation.constraints.NotNull;

public record CreateEnrollmentRequest(
    @NotNull UUID learnerId,
    @NotNull UUID courseId,
    @NotNull LocalDate startsOn
) {}

public record EnrollmentResponse(
    UUID enrollmentId,
    EnrollmentStatus status,
    java.time.Instant createdAt
) {}
```

Ví dụ giả định Java và Spring Boot phiên bản hỗ trợ record, Bean Validation cùng Jackson/JSON configuration phù hợp. `@NotNull` kiểm tra **giá trị sau khi binding**, không tự kiểm tra learner thực sự tồn tại hoặc đã ghi danh hay chưa.

Trong controller, phải kích hoạt Bean Validation, chẳng hạn:

```java
@RestController
@RequestMapping("/api/enrollments")
class EnrollmentController {
    private final EnrollmentUseCase useCase;
    private final EnrollmentDtoMapper mapper;

    EnrollmentController(EnrollmentUseCase useCase,
                         EnrollmentDtoMapper mapper) {
        this.useCase = useCase;
        this.mapper = mapper;
    }

    @PostMapping
    ResponseEntity<EnrollmentResponse> create(
            @Valid @RequestBody CreateEnrollmentRequest request) {
        EnrollmentCommand command = mapper.toCommand(request);
        EnrollmentEntity saved = useCase.enroll(command);
        return ResponseEntity
            .status(HttpStatus.CREATED)
            .body(mapper.toResponse(saved));
    }
}
```

Các kiểu `EnrollmentUseCase`, `EnrollmentDtoMapper`, `EnrollmentEntity` và exception mapping là thành phần của ứng dụng giả định. Cần cấu hình security và controller advice đúng hợp đồng. Đoạn code làm rõ chuỗi `JSON → DTO → command → entity → response DTO → JSON`.

## 4. Serialization: object Java thành JSON đúng hợp đồng

**Serialization** không chỉ là “Jackson viết ra một chuỗi”. Nó quyết định dữ liệu consumer sẽ nhìn thấy: tên trường, dấu ngoặc, enum, precision, timezone, cách biểu diễn `null`, định dạng ngày và field bị lộ.

Ví dụ với response DTO:

```java
EnrollmentResponse response = new EnrollmentResponse(
    UUID.fromString("33333333-3333-4333-8333-333333333333"),
    EnrollmentStatus.ACTIVE,
    Instant.parse("2027-02-28T09:15:30Z")
);

String body = objectMapper.writeValueAsString(response);
```

**Lưu ý quan trọng về ObjectMapper:** dùng bean `ObjectMapper` được Spring Boot cấu hình trong ứng dụng nếu mục tiêu là hợp đồng thực tế. `new ObjectMapper()` có thể thiếu hỗ trợ `java.time` hoặc có chính sách enum/null/property naming khác; test dùng mapper riêng dễ xanh trong khi HTTP response thật sai.

### Các thuộc tính cần assert

| Thuộc tính | Ví dụ mong đợi | Lỗi điển hình |
| --- | --- | --- |
| Tên trường | `enrollmentId` | Code đổi thành `id` mà không thay contract |
| UUID | Chuỗi UUID đúng giá trị | Mapper tạo ID mới hoặc lấy nhầm ID |
| Enum | `"ACTIVE"` | Serialize ordinal `1` hoặc đổi tên enum vô tình |
| Instant | `"2027-02-28T09:15:30Z"` | Timestamp số, timezone local không nhất quán |
| Numeric precision | `"price": 120000.50` theo JSON number contract | Dùng `double` khiến mất độ chính xác |
| Null/absence | Theo chính sách contract | Trường bắt buộc bị bỏ vì `NON_NULL` |
| Field privacy | Không có `internalNote`, `passwordHash` | Trả nguyên entity làm lộ nội bộ |
| Field compatibility | Version mới giữ tên/kiểu trường cũ hoặc có migration | Consumer cũ không đọc được |

### Test bằng cấu hình JSON của Spring Boot

Một slice test tập trung cho JSON:

```java
import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.json.JsonTest;
import org.springframework.boot.test.json.JacksonTester;

import static org.assertj.core.api.Assertions.assertThat;

@JsonTest
class EnrollmentResponseJsonTest {
    @Autowired
    private JacksonTester<EnrollmentResponse> json;

    @Test
    void writesPublicFieldsWithIsoInstant() throws Exception {
        EnrollmentResponse response = new EnrollmentResponse(
            UUID.fromString("33333333-3333-4333-8333-333333333333"),
            EnrollmentStatus.ACTIVE,
            Instant.parse("2027-02-28T09:15:30Z")
        );

        assertThat(json.write(response))
            .extractingJsonPathStringValue("$.enrollmentId")
            .isEqualTo("33333333-3333-4333-8333-333333333333");

        assertThat(json.write(response))
            .extractingJsonPathStringValue("$.status")
            .isEqualTo("ACTIVE");

        assertThat(json.write(response))
            .extractingJsonPathStringValue("$.createdAt")
            .isEqualTo("2027-02-28T09:15:30Z");
    }
}
```

Đây là mẫu cho hệ sinh thái Spring Boot sử dụng Jackson tester API tương ứng; Spring Boot major version khác nhau có thể thay đổi các lớp/JSON mapper được hỗ trợ. Quan trọng là sử dụng **JSON configuration do test slice thực sự nạp**, và có một bài HTTP integration chạy controller thật để bảo đảm cấu hình full context không khác ngoài ý muốn.

`@JsonTest` kiểm chứng **JSON layer trong context của nó**. Nó không chứng minh controller trả status đúng, mapper tới domain đúng hay dữ liệu được commit.

## 5. Deserialization: JSON hợp lệ không đồng nghĩa DTO hợp lệ

**Deserialization** chuyển bytes/JSON thành `CreateEnrollmentRequest`. Có nhiều loại lỗi:

- JSON không đúng cú pháp, ví dụ dấu ngoặc thiếu.
- Tên trường sai hoặc thiếu.
- Kiểu sai: `learnerId` là object thay vì UUID string, `startsOn` là number.
- Chuỗi không parse được: `"not-a-uuid"`.
- Ngày không đúng chuẩn hoặc không có thật: `"2027-02-30"`.
- Giá trị `null` ở field bắt buộc.
- Trường dư mà contract hoặc cấu hình hiện tại không cho phép.

### Ma trận trường hợp điển hình

| JSON đầu vào | Kỳ vọng trong API minh họa | Lỗi/lớp kiểm tra |
| --- | --- | --- |
| UUID và ngày đúng | Bind được DTO, qua `@Valid` rồi đến service | Hợp lệ về dạng |
| `"learnerId":"abc"` | `400` | JSON UUID deserialization |
| Không có `courseId` | `400` nếu `@NotNull` được kích hoạt | Bean Validation |
| `"courseId":null` | `400` với `@NotNull` | Bean Validation |
| `"startsOn":"2027-02-30"` | `400` | Date parsing |
| `"startsOn":"2027-03-01T00:00:00Z"` | `400` nếu DTO đòi `LocalDate` ISO date | Không đúng kiểu/ngữ nghĩa |
| `"unknownField":"x"` | Phụ thuộc chính sách unknown fields | Jackson config |
| UUID hợp lệ nhưng learner không tồn tại | Lỗi nghiệp vụ theo contract, ví dụ `404` hoặc `422` | Service/repository |
| Hai trường UUID hợp lệ nhưng bị đảo | Có thể vượt qua deserializer; mapping/hợp đồng bị sai | Mapper + integration oracle |

**Phân biệt quan trọng:** lỗi deserialization thường xảy ra **trước khi** controller nhận DTO, còn Bean Validation chạy khi binding thành công và `@Valid` được kích hoạt. Lỗi business validation xuất hiện sau khi DTO đã vào application use case. Test có thể chỉ yêu cầu `400`, nhưng khi cần phân biệt hành vi, nên kiểm tra thông báo lỗi và bảo đảm không có side effect.

### Unknown fields và duplicate JSON keys

Không mặc định Spring Boot/Jackson sẽ từ chối hoặc bỏ qua field lạ trong mọi phiên bản/cấu hình. Ví dụ `FAIL_ON_UNKNOWN_PROPERTIES` có thể bị thay đổi bởi auto-configuration hoặc customization. Nếu contract yêu cầu **strict** schema, hãy cấu hình cụ thể và viết test.

Tương tự, JSON với hai key giống nhau có thể được parser xử lý theo quy tắc của nó; nếu hợp đồng yêu cầu từ chối duplicate key để tránh nhập nhằng (đặc biệt dữ liệu nhạy cảm), phải bật kiểm tra duplicate tương ứng và xác minh bằng bài test. **Không tự suy ra parser mặc định là strict**.

## 6. DTO mapping: chuyển nghĩa dữ liệu, không chỉ sao chép tên field

Một DTO được deserialize đúng vẫn có thể bị map sai:

```java
// Anti-pattern cố ý sai:
EnrollmentCommand command = new EnrollmentCommand(
    request.courseId(),     // Sai vị trí learnerId
    request.learnerId(),    // Sai vị trí courseId
    request.startsOn()
);
```

Nếu unit test luôn dùng cùng một UUID cho cả learner và course, lỗi sẽ không bị phát hiện. **Fixture phải có giá trị phân biệt rõ ràng** giữa các field dễ bị hoán đổi.

### 6.1. Command model và mapper thủ công

```java
public record EnrollmentCommand(
    UUID learnerId,
    UUID courseId,
    LocalDate startsOn
) {}

@Component
class EnrollmentDtoMapper {
    EnrollmentCommand toCommand(CreateEnrollmentRequest request) {
        return new EnrollmentCommand(
            request.learnerId(),
            request.courseId(),
            request.startsOn()
        );
    }

    EnrollmentResponse toResponse(EnrollmentEntity saved) {
        return new EnrollmentResponse(
            saved.getId(),
            saved.getStatus(),
            saved.getCreatedAt()
        );
    }
}
```

Mẫu minh họa bean mapper là một thành phần thật của application context. Entity có getters theo hợp đồng giả định. Khi business model thay đổi, mapper là nơi cần review để giữ API contract ổn định.

**Không** map field nội bộ `isAdmin`, `approvedBy` hoặc `status` từ request nếu chúng phải do service quyết định. Một vấn đề mass assignment có thể biến input không tin cậy thành state đặc quyền nếu request được map thẳng vào entity.

### 6.2. Mapper được sinh mã bằng MapStruct

Với MapStruct, có thể khai báo:

```java
import org.mapstruct.Mapper;
import org.mapstruct.Mapping;
import org.mapstruct.ReportingPolicy;

@Mapper(
    componentModel = "spring",
    unmappedTargetPolicy = ReportingPolicy.ERROR
)
interface EnrollmentDtoMapper {
    EnrollmentCommand toCommand(CreateEnrollmentRequest request);

    @Mapping(target = "enrollmentId", source = "id")
    EnrollmentResponse toResponse(EnrollmentEntity saved);
}
```

Ví dụ này là **một phương án thay thế mapper thủ công**, không nên đưa cả hai implementation trùng tên vào cùng codebase. Với mapping `id → enrollmentId`, phải chỉ định rõ tên không khớp. `ReportingPolicy.ERROR` giúp fail compilation khi **target property** không được map, nhưng không tự phát hiện mọi lỗi ngữ nghĩa, mất dữ liệu từ source hoặc vi phạm quyền gán field.

MapStruct cần dependency annotation processor, kiểu entity có accessor hợp lệ và phiên bản phù hợp với compiler/build tool. Đừng dựa vào auto-mapping nếu hai field cùng kiểu nhưng khác ý nghĩa.

### 6.3. Mapper unit test vẫn cần thiết

```java
@Test
void mapsDistinctIdentifiersAndDateWithoutSwapping() {
    UUID learnerId = UUID.fromString(
        "11111111-1111-4111-8111-111111111111");
    UUID courseId = UUID.fromString(
        "22222222-2222-4222-8222-222222222222");
    LocalDate startsOn = LocalDate.of(2027, 3, 1);

    CreateEnrollmentRequest request =
        new CreateEnrollmentRequest(learnerId, courseId, startsOn);

    EnrollmentCommand command = mapper.toCommand(request);

    assertThat(command.learnerId()).isEqualTo(learnerId);
    assertThat(command.courseId()).isEqualTo(courseId);
    assertThat(command.startsOn()).isEqualTo(startsOn);
}
```

Đoạn test giả định `mapper` là implementation đang được kiểm tra. Nó kiểm chứng mapping logic, nhưng chưa chứng minh MVC deserialization gọi mapper đó hay PostgreSQL lưu đúng giá trị. Cần thêm một bài integration bao cả đường đi.

## 7. Ràng buộc dữ liệu: validation ở đâu và vì sao?

Phân biệt ít nhất ba lớp quy tắc:

| Lớp quy tắc | Ví dụ | Nên được kiểm tra ở |
| --- | --- | --- |
| **Cú pháp/kiểu** | JSON parse được, UUID string, ISO date | Jackson/deserializer |
| **Input shape** | Không null, kích thước chuỗi, pattern, giới hạn số | Bean Validation với `@Valid` |
| **Nghiệp vụ** | Khóa học đang mở, learner tồn tại, chưa ghi danh, đủ quyền | Service/domain, repository/constraint khi cần |

Đặt toàn bộ business rule vào DTO annotation làm controller phình to và khó dùng lại từ Kafka/CLI. Ngược lại, bỏ qua validation ở API khiến service phải tự xử lý những giá trị sai kiểu không thể map.

### Missing và null không luôn giống nhau

Với DTO record có trường `@NotNull`, cả JSON thiếu field và field có `null` có thể dẫn tới property null rồi bị `@Valid` từ chối. Nhưng với API cập nhật một phần (`PATCH`), **vắng mặt** có thể nghĩa “giữ nguyên”, còn `null` nghĩa “xóa giá trị”. Nếu contract cần phân biệt hai trường hợp đó, thiết kế DTO/JSON node hoặc wrapper thể hiện presence rõ ràng; không dùng một nullable field bình thường rồi giả định có thể phân biệt.

### Giá trị mặc định không được che input thiếu

Một mapper tự gán `startsOn = LocalDate.now()` khi request không có trường bắt buộc có thể khiến test pass dù client đã vi phạm schema. Chỉ đặt default khi contract cho phép và bảo đảm thời gian lấy từ `Clock` kiểm soát được, đặc biệt trong test chạy qua múi giờ hoặc qua nửa đêm.

## 8. Viết test deserialization tại HTTP boundary bằng MockMvc

Một test `@JsonTest` kiểm tra Jackson configuration trong JSON slice, nhưng để xác minh **Spring MVC đọc request thật và áp dụng validation**, dùng `MockMvc`.

Ví dụ:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(EnrollmentController.class)
class CreateEnrollmentRequestWebTest {
    @Autowired MockMvc mvc;

    @MockitoBean EnrollmentUseCase useCase;
    @MockitoBean EnrollmentDtoMapper mapper;

    @Test
    void invalidUuidNeverReachesUseCase() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "learnerId": "not-a-uuid",
                      "courseId": "22222222-2222-4222-8222-222222222222",
                      "startsOn": "2027-03-01"
                    }
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(useCase, mapper);
    }

    @Test
    void missingCourseIdFailsBeanValidation() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "learnerId": "11111111-1111-4111-8111-111111111111",
                      "startsOn": "2027-03-01"
                    }
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(useCase, mapper);
    }
}
```

Giả định Spring Framework 6.2+ có `@MockitoBean`; trong dự án Spring Boot cũ có thể dùng `@MockBean` theo phiên bản. Nếu ứng dụng bật Spring Security/CSRF, cần thiết lập authentication/CSRF phù hợp, nếu không request có thể bị chặn trước khi deserializer chạy. Với một API có controller validation khác hoặc exception handler riêng, status/error body phải bám contract thực.

Trong web slice, mapper và service có thể mock **vì mục tiêu chỉ là deserialize và validation**. Nhưng **không** kết luận mapping DTO tới command được kiểm chứng từ test này. Để chứng minh điều đó, cần mapper test hoặc full-context integration.

### Test content type

Đừng chỉ test body. Một endpoint nhận JSON nên có test với:

- `Content-Type: application/json` và body hợp lệ.
- Missing/unsupported media type theo contract (`415` có thể xảy ra với unsupported content type).
- `Accept` và response media type nếu API consumer phụ thuộc.
- Character encoding Unicode, ví dụ tên khóa học tiếng Việt, không bị lỗi dấu.

Status thực tế tùy request mapping và converter. Không hardcode một mã rồi mặc định mọi Spring application phải xử lý giống nhau.

## 9. “Round-trip test” hữu ích nhưng có bẫy tự xác nhận

Một kiểu test quen thuộc:

```java
String json = objectMapper.writeValueAsString(dto);
CreateEnrollmentRequest decoded =
    objectMapper.readValue(json, CreateEnrollmentRequest.class);

assertThat(decoded).isEqualTo(dto);
```

Điều này chứng minh **encoder và decoder tương thích với nhau trong cùng cấu hình test**. Nhưng nếu cả hai cùng dùng nhầm key `course_id` trong khi contract ngoài hệ thống yêu cầu `courseId`, phép round-trip vẫn pass.

### Ba lớp oracle bổ sung

1. **Golden JSON độc lập**: JSON literal/fixture được viết theo tài liệu hợp đồng, không tạo từ chính mapper được kiểm tra.
2. **Field-by-field assertions**: kiểm tra từng trường quan trọng bằng giá trị khác nhau, không chỉ object equality.
3. **Boundary integration**: gửi JSON qua MVC rồi assert dữ liệu được lưu/response trả ra; với Kafka, produce/consume qua broker thật.

Ví dụ:

```java
String consumerContractJson = """
    {
      "learnerId": "11111111-1111-4111-8111-111111111111",
      "courseId": "22222222-2222-4222-8222-222222222222",
      "startsOn": "2027-03-01"
    }
    """;

CreateEnrollmentRequest decoded = objectMapper.readValue(
    consumerContractJson,
    CreateEnrollmentRequest.class
);

assertThat(decoded.learnerId()).isNotEqualTo(decoded.courseId());
assertThat(decoded.startsOn()).isEqualTo(LocalDate.of(2027, 3, 1));
```

Golden JSON vẫn cần version control/ownership như một artifact hợp đồng; nếu developer thay đổi JSON literal theo code bị lỗi mà không review contract, test cũng mất khả năng phát hiện regression.

## 10. Tương thích schema khi đổi tên hoặc thêm trường

Một hệ thống tích hợp thường có nhiều consumer không được triển khai cùng lúc. Ví dụ phiên bản đầu dùng:

```json
{
  "schemaVersion": 1,
  "eventId": "event-001",
  "enrollmentId": "33333333-3333-4333-8333-333333333333"
}
```

Phiên bản mới muốn thêm `courseId`:

```json
{
  "schemaVersion": 2,
  "eventId": "event-001",
  "enrollmentId": "33333333-3333-4333-8333-333333333333",
  "courseId": "22222222-2222-4222-8222-222222222222"
}
```

**Thêm một trường** không mặc nhiên tương thích: consumer cũ có thể từ chối unknown field, hoặc việc thêm trường bắt buộc vào consumer mới có thể khiến event cũ không deserialize. Cần xác định chính sách:

- Producer mới có còn phát payload mà consumer cũ đọc được không?
- Consumer mới có đọc được event lưu từ phiên bản cũ trong broker/outbox không?
- Trường mới có optional/default hợp lý hay cần schema migration?
- Đổi tên, đổi kiểu, đổi ý nghĩa field có yêu cầu version mới hoặc adapter chuyển đổi không?
- Có schema registry/contract test giữa producer–consumer nếu dùng Avro, Protobuf hoặc JSON Schema không?

### Ma trận tương thích

| Thay đổi | Rủi ro | Bài test cần có |
| --- | --- | --- |
| Thêm optional field | Consumer strict có thể từ chối | Consumer cũ đọc payload mới |
| Thêm required field | Event/JSON cũ thiếu giá trị | Consumer mới đọc payload cũ theo policy |
| Đổi `courseId` → `course_id` | Mapping không đồng bộ | Golden JSON cũ và mới, migration/alias nếu cần |
| Enum thêm `WAITLISTED` | Consumer cũ không biết giá trị | Test unknown enum/compatibility |
| `LocalDate` → `Instant` | Đổi nghĩa ngày lịch thành thời điểm | Test timezone, round-trip và contract |
| `int` → `String` | Thay đổi kiểu khiến parser fail | Cross-version deserialization |
| Xóa field | Consumer cũ có thể phụ thuộc | Consumer-driven contract test |
| Đổi ý nghĩa một field nhưng giữ tên | Test kiểu dữ liệu vẫn xanh | Kịch bản nghiệp vụ/semantic assertion |

Nếu dùng JSON Jackson, có thể cấu hình alias/unknown property policy, nhưng **không tự bật ignore unknown cho mọi DTO** chỉ để tất cả test xanh; chiến lược nới lỏng phải dựa trên contract và yêu cầu an toàn dữ liệu.

## 11. Những loại dữ liệu dễ biến đổi sai

### 11.1. UUID và các identifier cùng kiểu

`learnerId` và `courseId` đều là UUID; compiler không phát hiện hai trường bị đảo. Test nên dùng **ID khác nhau**, assert từng trường ở command, database và event.

Nếu domain cần phân biệt mạnh, có thể dùng value object riêng (`LearnerId`, `CourseId`) ở tầng domain. DTO vẫn có thể nhận UUID string rồi mapping rõ ràng sang value object.

### 11.2. Decimal và tiền tệ

Với học phí, dùng `BigDecimal` thay cho `double` nếu cần độ chính xác số thập phân. Quy định rõ:

- Có chấp nhận JSON number hoặc string?
- Có cho phép số âm, precision/scale nào?
- Dùng `BigDecimal.compareTo()` hay kiểm tra scale chính xác?
- PostgreSQL column có đủ precision/scale không?

Ví dụ assertion:

```java
BigDecimal expected = new BigDecimal("120000.50");
BigDecimal decoded = new BigDecimal("120000.50");
assertThat(decoded.compareTo(expected)).isZero();
```

Điều này chỉ minh họa phép so sánh giá trị; integration test thực cần JSON input, DTO/mapper, PostgreSQL `NUMERIC` và response để phát hiện bị cắt lẻ hoặc mất chữ số khi đi qua hệ thống.

### 11.3. Ngày lịch, thời điểm và timezone

| Kiểu | Ý nghĩa | Ví dụ JSON |
| --- | --- | --- |
| `LocalDate` | Một ngày lịch, không có timezone | `"2027-03-01"` |
| `Instant` | Một thời điểm trên UTC timeline | `"2027-02-28T09:15:30Z"` |
| `OffsetDateTime` | Date-time gắn offset | `"2027-02-28T16:15:30+07:00"` |
| `LocalDateTime` | Date-time không có offset | Dễ nhập nhằng khi đi qua hệ thống nhiều múi giờ |

Không nên biến `LocalDate` thành `Instant` bằng cách tự lấy midnight theo timezone ngầm của máy CI. Nếu nghiệp vụ thực sự yêu cầu một “ngày bắt đầu khóa học”, lưu dạng ngày lịch hoặc chỉ rõ múi giờ chuyển đổi. Nếu là “thời điểm event xảy ra”, dùng `Instant` và kiểm tra serialization UTC/offset.

### 11.4. Enum

Enum domain có thể có trạng thái nội bộ không được expose qua API. Nếu API chỉ hỗ trợ `ACTIVE` và `CANCELLED`, một mapper trả thẳng `EnrollmentStatus.INTERNAL_RETRY` có thể phá consumer. Cần map rõ từ enum nội bộ sang representation công khai và test giá trị không được phép.

Tránh serialize enum bằng ordinal trừ khi contract thực sự định nghĩa stable numeric codes; chèn thêm enum member có thể làm thay đổi ordinal.

### 11.5. Text Unicode và null

Tên khóa học như `"Kiểm thử tích hợp – nâng cao"` cần giữ nguyên Unicode qua JSON, DTO, database và response. Một phép assert ASCII đơn giản không phát hiện lỗi encoding. Đặt ít nhất một fixture có dấu tiếng Việt hoặc ký tự đặc biệt phù hợp nghiệp vụ.

Với `null`, cần phân biệt: field được phép null, field optional vắng mặt và field cấm null. JSON serializer có thể được cấu hình omit null; test cần assert theo đúng consumer contract, không áp mặc định của máy.

## 12. API-to-PostgreSQL integration test: chứng minh mapper không làm mất dữ liệu

Một bài `@JsonTest` hoặc mapper unit test có giá trị, nhưng để chứng minh toàn bộ đường **HTTP JSON → DTO → command → domain → database → response JSON**, ta dùng:

- JUnit Jupiter.
- `@SpringBootTest` và `@AutoConfigureMockMvc` để chạy Spring MVC và bean thật.
- PostgreSQL Testcontainers, kết nối bằng `@DynamicPropertySource`.
- Migration thật của ứng dụng (ví dụ Flyway/Liquibase).
- Fixture learner/course với ID phân biệt.
- JDBC query sau request để so sánh giá trị được lưu **độc lập với mapper response**.

### 12.1. Hợp đồng giả định

Ứng dụng có:

1. Endpoint `POST /api/enrollments` nhận DTO của mục 3.
2. Service kiểm tra learner/course tồn tại, course đang `OPEN`.
3. Tạo `EnrollmentEntity` với `starts_on` và `status=ACTIVE`.
4. Ghi một outbox event `EnrollmentCreated` trong cùng transaction, payload chứa đúng learner/course IDs.
5. Trả HTTP `201`, JSON có `enrollmentId`, `status` và `createdAt`.

PostgreSQL migration đã tạo các bảng minh họa:

```sql
-- Hình dạng schema giả định do migration thật sở hữu.
CREATE TABLE learners (
    id UUID PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE courses (
    id UUID PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
);

CREATE TABLE enrollments (
    id UUID PRIMARY KEY,
    learner_id UUID NOT NULL REFERENCES learners(id),
    course_id UUID NOT NULL REFERENCES courses(id),
    starts_on DATE NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uq_enrollment_pair
        UNIQUE (learner_id, course_id)
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL
);
```

**Không copy DDL này vào một `withInitScript` của test nếu production đã dùng migration quản lý schema.** Test nên để cùng Flyway/Liquibase migrations chạy khi Spring context khởi tạo và chỉ seed dữ liệu tiền điều kiện sau đó.

### 12.2. Mẫu code JUnit + Spring TestContext + Testcontainers

```java
import java.time.LocalDate;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@Tag("integration")
@Tag("database")
@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class EnrollmentDataContractIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dataSourceProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper objectMapper;

    private UUID learnerId;
    private UUID courseId;

    @BeforeEach
    void seedDistinctFixture() {
        learnerId = UUID.randomUUID();
        courseId = UUID.randomUUID();

        jdbc.update(
            "INSERT INTO learners(id, email) VALUES (?, ?)",
            learnerId,
            "student-" + learnerId + "@example.test"
        );

        jdbc.update(
            "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
            courseId,
            "COURSE-" + courseId,
            "OPEN"
        );
    }

    @Test
    void httpJsonMapsToCorrectStoredValuesAndPublicResponse()
            throws Exception {
        LocalDate startsOn = LocalDate.of(2027, 3, 1);

        // Golden JSON do consumer contract quy định, KHÔNG
        // dùng ObjectMapper của production tạo request test.
        String requestJson = """
            {
              "learnerId": "%s",
              "courseId": "%s",
              "startsOn": "2027-03-01"
            }
            """.formatted(learnerId, courseId);

        MvcResult result = mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content(requestJson))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.enrollmentId").exists())
            .andExpect(jsonPath("$.status").value("ACTIVE"))
            .andReturn();

        JsonNode response = objectMapper.readTree(
            result.getResponse().getContentAsString()
        );

        UUID enrollmentId = UUID.fromString(
            response.path("enrollmentId").asText()
        );

        // Tách oracle HTTP khỏi SQL. Không đọc kết quả
        // chỉ qua chính mapper vừa tạo response.
        var stored = jdbc.queryForMap(
            """
            SELECT learner_id, course_id, starts_on, status
            FROM enrollments
            WHERE id = ?
            """,
            enrollmentId
        );

        assertThat(stored.get("learner_id")).isEqualTo(learnerId);
        assertThat(stored.get("course_id")).isEqualTo(courseId);
        assertThat(((java.sql.Date) stored.get("starts_on"))
                .toLocalDate())
            .isEqualTo(startsOn);
        assertThat(stored.get("status")).isEqualTo("ACTIVE");

        // Kiểm tra payload event lưu trong PostgreSQL JSONB.
        String eventJson = jdbc.queryForObject(
            """
            SELECT payload::text
            FROM outbox_events
            WHERE aggregate_id = ?
              AND event_type = 'EnrollmentCreated'
            """,
            String.class, enrollmentId
        );

        JsonNode event = objectMapper.readTree(eventJson);
        assertThat(event.path("learnerId").asText())
            .isEqualTo(learnerId.toString());
        assertThat(event.path("courseId").asText())
            .isEqualTo(courseId.toString());
        assertThat(event.path("enrollmentId").asText())
            .isEqualTo(enrollmentId.toString());
    }
}
```

### 12.3. Điều kiện áp dụng của mẫu

- Test giả định Spring MVC, Jackson, JUnit, Testcontainers, JDBC driver và PostgreSQL migrations đã được cấu hình phù hợp. Endpoint/controller/service/mapper là **code của ứng dụng cần có**, không được sinh bởi snippet này.
- Nếu ứng dụng bảo vệ endpoint, thêm authentication/CSRF/test principal hợp lệ để request đến controller. Nếu mục tiêu kiểm tra JWT thật, không thay nó bằng mock security rồi tuyên bố JWT path đã được kiểm chứng.
- Với PostgreSQL JDBC driver và kiểu `DATE`, `JdbcTemplate.queryForMap` thường trả `java.sql.Date`; nhưng kiểu được driver/mapping trả về có thể khác nếu cấu hình custom. Khi cần tính di động, dùng `ResultSet.getObject("starts_on", LocalDate.class)` hoặc `getDate().toLocalDate()` theo driver đang dùng.
- Code giả định **một** event cho mỗi enrollment. Nếu outbox publisher chạy nền và xóa/di chuyển event trước assertion, phải kiểm soát publisher ở phạm vi test hoặc đổi oracle sang event history/broker phù hợp.
- Nếu dùng Spring TestContext cache giữa nhiều class với container theo class, cần bảo đảm container lifecycle và context cache nhất quán để tránh datasource trỏ tới container đã dừng.
- Không gắn `@Transactional` lên class test này khi mục tiêu là quan sát **commit của transaction nghiệp vụ**. Với `MockMvc` xử lý cùng thread, test transaction có thể khiến assertion đọc thay đổi chưa commit.

### 12.4. Những lỗi bài test có thể bắt

| Bug giả định | Assertion làm bài test đỏ |
| --- | --- |
| DTO mapper đảo `learnerId` và `courseId` | SQL so sánh từng UUID |
| Mapper bỏ `startsOn` hoặc tự thay ngày hiện tại | SQL so sánh `starts_on` |
| Response map `enrollmentId` sai | Query SQL không tìm được đúng bản ghi/khác ID |
| Event mapper dùng nhầm `courseId` | JSONB payload field assertion |
| JSON serializer đổi `status` thành ordinal | JSON path `ACTIVE` thất bại |
| Database không commit enrollment | Query SQL từ kết nối quan sát không thấy row |
| Application context thiếu mapper bean | Context startup thất bại |

**Giới hạn:** đoạn test chứng minh dữ liệu outbox đã được lưu đúng payload; nó **chưa chứng minh Kafka đã nhận event**. Kiểm tra broker, serializer và consumer cần một integration test bổ sung đi qua Kafka thật.

## 13. Test lỗi đầu vào: bảo đảm không có side effect

Khi deserialization thất bại, API nên từ chối request trước khi service ghi dữ liệu. Một bài test tốt cần có **assertion tiêu cực**, không chỉ `400`.

```java
@Test
void invalidLearnerIdDoesNotCreateEnrollmentOrOutbox() throws Exception {
    String malformed = """
        {
          "learnerId": "invalid-uuid",
          "courseId": "%s",
          "startsOn": "2027-03-01"
        }
        """.formatted(courseId);

    mvc.perform(post("/api/enrollments")
            .contentType(MediaType.APPLICATION_JSON)
            .content(malformed))
        .andExpect(status().isBadRequest());

    Integer rows = jdbc.queryForObject(
        "SELECT COUNT(*) FROM enrollments WHERE course_id = ?",
        Integer.class,
        courseId
    );
    assertThat(rows).isZero();
}
```

Đoạn ví dụ là test method nằm trong class có `mvc`, `jdbc` và fixture `courseId` như mục 12. Nếu cần chứng minh **không có outbox event**, có thể thêm `requestId`/`correlationId` trên request, lưu vào event rồi query theo ID đó. Chỉ query outbox join qua enrollment hiện hữu có thể bỏ sót một event mồ côi do bug gán sai aggregate ID.

Một negative assertion đọc `COUNT(*)=0` chỉ có ý nghĩa khi điều kiện đó phản ánh **toàn bộ tác dụng phụ đang kiểm tra**. Nếu endpoint trả `202 Accepted` và xử lý ở thread sau, đọc 0 ngay lập tức có thể xanh vì worker chưa chạy; phải đợi tín hiệu xử lý cuối rồi mới kết luận.

## 14. Hợp đồng lỗi: status, body và đường đi của exception

Khi Jackson không parse được UUID, Spring MVC có thể phát sinh lỗi đọc request body trước controller, thường được ánh xạ thành `400`. Khi Bean Validation từ chối `@NotNull`, error handler có thể chọn format khác. Khi business rule không cho phép ghi danh, service có thể trả lỗi được map thành `409` hoặc `422` theo contract.

Không gộp mọi lỗi thành một response không có cấu trúc. Ví dụ một error body công khai:

```json
{
  "type": "https://example.test/problems/invalid-request",
  "title": "Invalid request",
  "status": 400,
  "detail": "courseId must be a valid UUID"
}
```

Nếu API dùng định dạng Problem Details theo RFC 9457 hoặc biến thể nội bộ, nên test những field bảo đảm consumer xử lý được. `detail` có thể được localize hoặc thay đổi; nếu text không phải phần hợp đồng ổn định, không assert toàn bộ câu chữ giòn. Không để stack trace, SQL error, credential hay dữ liệu nhạy cảm xuất hiện trong public error body.

### Ma trận exception/side effect

| Lỗi | Xảy ra ở đâu? | HTTP kỳ vọng theo contract ví dụ | Tác dụng phụ |
| --- | --- | --- | --- |
| JSON sai cú pháp | HTTP converter | `400` | Không gọi service |
| UUID không parse được | Deserializer | `400` | Không có enrollment/event mới |
| Field null vi phạm `@NotNull` | Bean Validation | `400` | Không có thay đổi |
| Course chưa tồn tại | Service/repository | `404` hoặc `422` | Không ghi enrollment |
| Course đã đóng | Domain rule | `409` hoặc `422` | Không ghi enrollment |
| Unique conflict từ PostgreSQL | Constraint/transaction | `409` nếu handler có contract đó | Không sinh duplicate/event trái contract |
| Serialization response thất bại | HTTP converter sau logic | Thường lỗi server | Cần xét DB có thể **đã commit** trước lỗi serialization |

Điểm cuối rất quan trọng: **response serialization là bước sau business operation**, nên lỗi khi serialize response có thể xảy ra **sau khi transaction đã commit**. Không mặc định HTTP `500` có nghĩa database chắc chắn rollback. Đây là lý do test lỗi cần kiểm tra **trạng thái thực** và chính sách idempotency/retry.

## 15. Dữ liệu trong outbox và Kafka: không chỉ “JSON parse được”

Một sự kiện `EnrollmentCreated` có thể được lưu dưới dạng JSONB rồi đưa lên Kafka. Từ góc nhìn consumer, hợp đồng bao gồm cả:

- Topic đích và partition key (ví dụ `enrollmentId` hoặc `learnerId` tùy quy tắc ordering).
- Event name/type và schema version.
- Tên trường JSON, các identifier, format `occurredAt`.
- Serialization strategy, encoding, type headers hoặc schema ID nếu có.
- Tính tương thích của event cũ/mới, nullability và quy tắc duplicate delivery.

### 15.1. Event DTO minh họa

```java
public record EnrollmentCreatedEvent(
    String eventId,
    int schemaVersion,
    UUID enrollmentId,
    UUID learnerId,
    UUID courseId,
    Instant occurredAt
) {}
```

Ví dụ contract JSON:

```json
{
  "eventId": "evt-7c8d",
  "schemaVersion": 2,
  "enrollmentId": "33333333-3333-4333-8333-333333333333",
  "learnerId": "11111111-1111-4111-8111-111111111111",
  "courseId": "22222222-2222-4222-8222-222222222222",
  "occurredAt": "2027-02-28T09:15:30Z"
}
```

### 15.2. Hai cấp kiểm chứng

**Cấp hợp đồng JSON thuần:** dùng mapper ứng dụng và golden payload để assert từng field, kiểu và version. Cấp này nhanh, lỗi dễ chẩn đoán nhưng chưa chạy Kafka.

**Cấp Kafka integration:** chạy Kafka Testcontainers; publisher thật đọc outbox và publish record; test consumer probe đọc broker, kiểm tra key, value, topic và deserialization bằng consumer config tương ứng. Nếu kiểm tra consumer ingress, gửi payload phiên bản cũ qua broker và quan sát listener thật xử lý vào PostgreSQL.

```text
Given:
  PostgreSQL và Kafka containers sẵn sàng;
  topic được tạo; outbox có event E với ID/correlation riêng.

When:
  Publisher thật gửi Kafka record cho E.

Then:
  Consumer probe đọc đúng record từ broker;
  record key và JSON field đúng hợp đồng;
  deserializer consumer đọc thành EnrollmentCreatedEvent;
  eventId và version không bị biến đổi.
```

**Không** dùng `verify(mockKafkaTemplate).send(...)` để kết luận message đã được publish thành công. Nó chỉ chứng minh lời gọi tới mock. Tương tự, chỉ query outbox payload không chứng minh serializer, partition key hay topic Kafka.

### 15.3. Idempotency và replay

Kafka có thể phân phối lại một record tùy cấu hình/điều kiện. Consumer phải có chiến lược idempotency khi nghiệp vụ yêu cầu. Test nên gửi **cùng `eventId` hai lần có chủ đích** và assert DB không sinh tác động kép; ở các test độc lập khác, dùng `eventId` riêng để tránh chia sẻ state không mong muốn.

Nếu cùng một consumer group hoặc topic bị dùng lại giữa các test chạy song song, message của test A có thể lọt vào test B. Cần topic/group namespace hoặc correlation ID riêng, cùng cơ chế chờ xử lý có timeout.

## 16. Hợp đồng outbound HTTP: DTO của đối tác là một ranh giới khác

Khi service gọi API cấp quyền tài liệu học tập, JSON do mình gửi ra phải theo contract của đối tác. Mapper `EnrollmentCreatedEvent` không nên được tái sử dụng tùy tiện làm request DTO cho partner vì vòng đời/field của hai hợp đồng khác nhau.

Ví dụ request đối tác:

```json
{
  "user_id": "11111111-1111-4111-8111-111111111111",
  "course_id": "22222222-2222-4222-8222-222222222222",
  "access_mode": "FULL"
}
```

Đây là một hợp đồng **snake_case** khác với inbound camelCase. Nếu dùng Jackson, có thể gắn `@JsonProperty("user_id")` trên component của partner DTO hoặc cấu hình naming strategy cho đúng client:

```java
public record GrantCourseAccessRequest(
    @JsonProperty("user_id") UUID userId,
    @JsonProperty("course_id") UUID courseId,
    @JsonProperty("access_mode") String accessMode
) {}
```

Trong HTTP client integration test, giữ adapter và JSON serializer thật, trỏ base URL tới WireMock/MockWebServer. Assert HTTP stub nhận **đúng method, path, headers, body JSON và giá trị**, không chỉ `partnerClient.grantAccess(...)` được gọi.

Nếu đối tác trả `429` hoặc `503`, cần kiểm tra deserialization/error mapping và retry policy của adapter. Không gọi production trong CI để kiểm tra những nhánh lỗi đó. Hãy dùng stub có request journal và response giả lập đúng hợp đồng; nhớ reset scenario state giữa test.

## 17. Phân biệt hợp đồng dữ liệu với schema database

Một JSON field có tên `courseId` thường được lưu ở cột `course_id`, nhưng **tên khác nhau không phải lỗi** nếu mapper được định nghĩa rõ. Ngược lại, JSON đúng vẫn có thể lưu sai cột do entity mapping:

```java
@Column(name = "course_id", nullable = false)
private UUID courseId;
```

Tùy dự án dùng JPA, Spring Data JDBC hay raw JDBC, lớp mapping database có thể khác. Kiểm tra:

- Đúng cột, kiểu, nullability và foreign key.
- Giá trị `LocalDate` lưu vào `DATE` thay vì đổi ngầm thành timestamp.
- Giá trị `BigDecimal` không bị truncate trong `NUMERIC`.
- Unique constraint thực sự tồn tại và phát hiện duplicate.
- Transaction commit/rollback khi mapper hoặc DB constraint lỗi.

Khi schema được Flyway/Liquibase quản lý, PostgreSQL Testcontainers cho phép chạy migration thật và phát hiện divergence so với H2 hoặc schema do Hibernate tự dựng. Test nên dùng migration của ứng dụng thay vì copy DDL riêng chỉ phục vụ test rồi kết luận deployment schema đúng.

## 18. Những kiểu test và mức bằng chứng tương ứng

| Loại test | Dữ liệu đi qua đâu? | Kiểm chứng chính | Không đủ để kết luận |
| --- | --- | --- | --- |
| Unit test mapper | DTO → command/response | Đúng field, default, enum/value object | JSON/HTTP/DB thật |
| `@JsonTest` | Object ↔ JSON trong JSON test context | Field names, format, null, dates, golden JSON | Service và persistence |
| `@WebMvcTest` | JSON → MVC → controller (+ mock service) | Deserialization, validation, status/error | DTO→domain thật nếu mapper mock; commit DB |
| `@DataJpaTest` + PostgreSQL | Entity → repository → DB | SQL/JPA mapping, constraint | HTTP/JSON |
| `@SpringBootTest` + `MockMvc` + PostgreSQL | JSON → MVC → mapper → service → DB | Hợp đồng ghép nối, dữ liệu sau commit | TCP/TLS/gateway, Kafka delivery nếu chưa chạy |
| Kafka Testcontainers | Event object → serializer → broker → deserializer | Topic/key/payload/schema compatibility | HTTP partner đã cấp quyền |
| HTTP stub integration | Partner DTO → HTTP client → stub server | Wire protocol, mapping lỗi, retry | Đối tác production thật |

Một suite mạnh dùng **nhiều test nhỏ có trách nhiệm rõ** cộng với một số integration test đi xuyên đường quan trọng. Không cần nạp PostgreSQL/Kafka trong mọi bài JSON test, nhưng cũng không nên vì slice test nhanh mà bỏ toàn bộ kiểm chứng ghép nối.

## 19. Anti-pattern khiến hợp đồng dữ liệu “xanh giả”

| Anti-pattern | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Unit test tự `new CreateEnrollmentRequest` rồi gọi service | Bỏ qua HTTP deserialization | Thêm golden JSON + `MockMvc` |
| ObjectMapper test tự `new ObjectMapper()` | Khác configuration ứng dụng | Dùng mapper/JSON tester do Spring cấu hình |
| Chỉ test serialize rồi deserialize bằng cùng mapper | Hai phía có thể cùng sai contract | Golden JSON và consumer contract độc lập |
| Dùng chung UUID cho learner/course | Không phát hiện field bị đảo | Fixture giá trị khác nhau |
| Map trực tiếp request vào entity với mọi field | Mass assignment, leak property | Command DTO chỉ có field client được phép |
| Mapper luôn dùng `LocalDate.now()` | Phụ thuộc timezone/ngày của CI | Contract rõ và `Clock` test-controlled |
| Test JSON chỉ assert “không exception” | Không kiểm tra giá trị hay format | Assert field-by-field và schema |
| Test `400` không kiểm tra side effect | Controller/service có thể vẫn ghi dữ liệu | JDBC/outbox oracle theo ID |
| Map status thành string mà không test enum mới | Consumer nhận giá trị ngoài tập | Kiểm tra mapping enum/schema version |
| Dùng `double` cho học phí | Mất precision khi chuyển đổi | `BigDecimal` và DB `NUMERIC` |
| Query repository trong cùng test transaction | Có thể đọc dữ liệu chưa commit | Query sau transaction nghiệp vụ |
| Coi outbox row là Kafka delivered | Chưa đi qua serializer/broker | Kafka Testcontainers + probe |
| Bỏ qua trường dư không có chính sách | Có thể che lỗi client hoặc mass assignment | Test unknown/duplicate field theo contract |
| Dùng H2 thay PostgreSQL khi test JSONB/date | DB khác semantics production | PostgreSQL Testcontainers + migration |
| So khớp toàn bộ error text giòn | Dễ fail vì thay đổi wording không thuộc contract | Assert code/type/field contract |

## 20. Bài thực hành: phát hiện ba lỗi mapping trong luồng ghi danh

Giả sử một API có ba lỗi được chủ động cài vào bản thử:

**Lỗi A – hoán đổi identifier**

```java
return new EnrollmentCommand(
    request.courseId(),  // Nhầm learner
    request.learnerId(), // Nhầm course
    request.startsOn()
);
```

**Lỗi B – serialization timestamp**

Response DTO có `Instant createdAt`, nhưng ObjectMapper được cấu hình xuất timestamp dạng number thay vì ISO string mà consumer yêu cầu.

**Lỗi C – event mapper thiếu course ID**

Outbox event được lưu với đúng enrollment ID và learner ID nhưng không có `courseId`, khiến consumer không biết quyền truy cập cần gắn cho khóa học nào.

### Yêu cầu

Thiết kế bộ test tối thiểu để phát hiện cả ba lỗi, không chỉ một vòng encode/decode.

| Lỗi | Bài test nhanh | Bài integration xác nhận | Assertion quan trọng |
| --- | --- | --- | --- |
| A | Mapper unit test với hai UUID khác nhau | HTTP JSON → PostgreSQL | Cột `learner_id` và `course_id` đúng từng ID |
| B | `@JsonTest` với golden response | `MockMvc` response của full context | `createdAt` là ISO string với offset đúng, không phải epoch number |
| C | Event DTO serialization contract test | API → outbox JSONB; Kafka publisher test nếu trong scope | `courseId` có mặt, bằng UUID của course; schemaVersion đúng |

### Cách mở rộng bài thực hành

1. Cho JSON request thiếu `courseId`; assert `400` và không có enrollment/outbox mới.
2. Cho `startsOn` bằng `"2027-02-30"`; assert lỗi binding đúng contract.
3. Cho `learnerId` và `courseId` hợp lệ nhưng không tồn tại trong DB; phân biệt lỗi nghiệp vụ với lỗi parser.
4. Thử serializer xuất `LocalDate` sang chuỗi ISO theo golden JSON.
5. Thêm một optional field mới vào event; kiểm tra consumer cũ và consumer mới với payload hai phiên bản.
6. Gửi hai lần cùng `eventId` qua Kafka thật; xác minh consumer idempotency.
7. Kiểm tra không có property nội bộ nào bị xuất ra response JSON.
8. Chạy lại toàn bộ test với một fixture Unicode và các UUID ngẫu nhiên độc lập.

### Câu hỏi tự đánh giá

1. Serialization, deserialization và mapping DTO khác nhau thế nào?
2. Một bài `@JsonTest` thành công có chứng minh HTTP controller nhận đúng request không?
3. Vì sao hai UUID khác nhau tốt hơn hai UUID giống nhau trong mapper test?
4. `@NotNull` và business validation cần được kiểm tra ở những ranh giới nào?
5. Khi nào JSON field không có mặt khác với JSON field có giá trị `null`?
6. Round-trip dùng một `ObjectMapper` duy nhất có thể bỏ sót loại bug gì?
7. Một bài HTTP integration cần kiểm tra gì để chứng minh `startsOn` không bị đổi ngày khi lưu PostgreSQL?
8. Vì sao outbox JSON hợp lệ chưa chứng minh event đã đi qua Kafka broker?
9. Nếu thêm enum `WAITLISTED`, consumer cũ có thể gặp vấn đề gì?
10. Tại sao HTTP `500` khi serialize response không luôn đồng nghĩa transaction đã rollback?
11. Nên kiểm tra payload partner HTTP ở đâu để không phải gọi API production?
12. Những loại state nào cần cô lập để các test hợp đồng chạy ổn định trong CI?

## 21. Checklist review một bài kiểm thử hợp đồng dữ liệu

- [ ] Có golden JSON độc lập với code serialize đang được kiểm tra.
- [ ] Tên trường, kiểu dữ liệu, format ngày/giờ, enum, precision và nullability được nêu rõ trong contract.
- [ ] Input có field bắt buộc được kiểm tra bằng deserialize + Bean Validation theo chính sách API.
- [ ] Đã kiểm tra giá trị sai kiểu, thiếu field, null, field dư và JSON lỗi theo contract.
- [ ] DTO không cho client gán những property domain/server-only.
- [ ] Mapper dùng ID phân biệt, assert từng trường có nguy cơ hoán đổi.
- [ ] Nếu dùng MapStruct, annotation processing và mapping trường khác tên được cấu hình rõ.
- [ ] `@JsonTest` dùng configuration mà Spring thực sự áp dụng; có integration test ghép nối quan trọng.
- [ ] Test HTTP đi qua controller, mapper, service và repository thật nếu mục tiêu là API-to-DB.
- [ ] PostgreSQL Testcontainers dùng migration giống môi trường triển khai, không tự thay bằng DB nhúng không tương đương.
- [ ] Oracle sau HTTP đọc database theo ID riêng, không phụ thuộc shared cache/test transaction.
- [ ] Event/outbox kiểm tra payload, event type/version và correlation ID phù hợp.
- [ ] Kafka contract test thật sự chạy serializer/producer/consumer qua broker khi muốn chứng minh delivery.
- [ ] HTTP partner DTO được kiểm tra bằng client thật và HTTP stub ở đầu kia.
- [ ] Có test tương thích payload cũ/mới, unknown enum, field thêm/xóa theo chính sách version.
- [ ] Dùng `Instant`/`LocalDate` đúng ngữ nghĩa; thời gian test không phụ thuộc timezone mặc định.
- [ ] Numeric data quan trọng dùng precision phù hợp, không chuyển qua `double` tùy tiện.
- [ ] Test thất bại ở JSON/validation không gây side effect trái contract.
- [ ] Fixture và Kafka topic/group, HTTP stub state, Spring context/container lifecycle được cô lập.
- [ ] CI discover và chạy các nhóm test đã định; lưu test count, report, logs khi lỗi.

## 22. Tổng kết

**Serialization, deserialization và ánh xạ DTO là các điểm giao nhau giữa hợp đồng dữ liệu và hành vi nghiệp vụ.** Một JSON body đọc được chưa có nghĩa DTO được map đúng; một mapper unit test xanh chưa có nghĩa HTTP, PostgreSQL hoặc Kafka nhận đúng dữ liệu; và một vòng serialize–deserialize thành công không thay thế được golden contract độc lập. Hãy kiểm tra từng chuyển đổi bằng giá trị dễ phân biệt, xây dựng test HTTP → DTO → command → service → database/outbox với PostgreSQL thật khi cần, rồi bổ sung Kafka hoặc HTTP stub ở những ranh giới tương ứng. Kết hợp JUnit, Spring TestContext, Testcontainers, validation, fixture độc lập và oracle sau commit sẽ giúp phát hiện lỗi dữ liệu trước khi chúng trở thành lỗi tích hợp trên CI hoặc khi triển khai.
