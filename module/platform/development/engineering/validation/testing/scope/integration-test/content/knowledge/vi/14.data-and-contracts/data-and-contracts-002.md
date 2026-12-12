# Null, trường vắng mặt, giá trị mặc định và trường không được nhận diện

## Mục tiêu học tập

Khi kiểm thử tích hợp API, cùng một trường dữ liệu có thể **không xuất hiện**, **xuất hiện với `null`**, **xuất hiện với giá trị cụ thể** hoặc **bị client gửi thêm dù server không định nghĩa**. Các trạng thái này dễ bị nhập nhằng khi JSON được deserialize thành Java DTO, đi qua service, ghi xuống database rồi serialize trở lại HTTP response hay phát sự kiện.

Trong phạm vi **Dữ liệu và hợp đồng** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, bài này giúp bạn kiểm chứng tương tác thực giữa API, service, database và hệ thống phụ thuộc, sử dụng JUnit 5, Spring TestContext, Testcontainers, fixture và cô lập dữ liệu để test ổn định trên CI.

Học xong, bạn có thể:

- Phân biệt **JSON null**, **trường vắng mặt**, **giá trị mặc định**, **giá trị rỗng** và **trường không được nhận diện**.
- Định nghĩa hợp đồng nhất quán cho create, replace, partial update, response và message.
- Nhận ra khi Jackson, Bean Validation, mapper, Java primitive hoặc JPA đã làm mất thông tin “có gửi trường hay không”.
- Viết integration test kiểm tra cả HTTP response, trạng thái database và sự kiện phát ra.
- Thiết kế ma trận ca kiểm thử cho thay đổi schema và tương thích phiên bản.

## 1. Năm trạng thái cần phân biệt

Xét thuộc tính `displayName` trong một JSON object:

~~~json
{}
~~~

~~~json
{"displayName": null}
~~~

~~~json
{"displayName": "Hà"}
~~~

~~~json
{"displayName": ""}
~~~

~~~json
{"displayName": 0}
~~~

| Trạng thái | Biểu diễn | Ý nghĩa có thể có theo hợp đồng |
| --- | --- | --- |
| Vắng mặt (*missing/absent*) | `{}` | Client không cung cấp thuộc tính; với PATCH thường là **giữ nguyên** |
| Có mặt, giá trị `null` | `{"displayName":null}` | Client gửi rõ một giá trị null; với PATCH có thể là **xóa giá trị** |
| Có mặt, giá trị hợp lệ | `{"displayName":"Hà"}` | Client yêu cầu đặt hoặc thay đổi giá trị |
| Có mặt, giá trị rỗng | `{"displayName":""}` | Chuỗi rỗng; không đồng nghĩa với `null` hoặc vắng mặt |
| Có mặt, sai kiểu | `{"displayName":0}` | Không phù hợp hợp đồng string; nên bị xác thực hoặc deserialize từ chối |

Với cờ boolean, `false` là **giá trị cụ thể**, không phải trạng thái vắng mặt. Với số, `0` cũng là **giá trị cụ thể**. Mảng rỗng `[]` và object rỗng `{}` có thể mang ý nghĩa “xóa hết các phần tử” nếu client chủ động gửi chúng.

Một “giá trị mặc định” (*default*) là **quy tắc của từng lớp hoặc từng API**, không phải loại giá trị thứ sáu của JSON. JSON không có cơ chế tự động áp dụng default:

- **Client default:** form hoặc SDK tự thêm giá trị trước khi gửi request.
- **API/service default:** server chọn giá trị khi trường không được cung cấp.
- **DTO/mapper default:** constructor, field initializer, deserializer hoặc mapper gán giá trị.
- **Database default:** DB gán giá trị khi câu lệnh INSERT bỏ qua cột theo điều kiện của DB.
- **Response default:** server có thể quyết định luôn trả một trường có giá trị đã chuẩn hóa.

Không được tự coi các default ở các lớp này là tương đương. Phải xác định **lớp nào sở hữu quy tắc**, giá trị nào là nguồn sự thật và test trên ranh giới đó.

## 2. Một hợp đồng API nhất quán để thực hành

Giả sử hệ thống quản lý hồ sơ có hai endpoint ghi dữ liệu và một endpoint đọc:

- `POST /api/profiles` tạo hồ sơ.
- `PATCH /api/profiles/{id}` cập nhật một phần.
- `GET /api/profiles/{id}` lấy trạng thái hiện tại.

Hồ sơ có bốn trường: `id`, `name`, `displayName` và `notificationsEnabled`. Thiết kế mẫu cho bài học quy định:

### 2.1. Hợp đồng tạo mới

| Trường gửi trong POST | Không xuất hiện | Gửi `null` | Gửi giá trị đúng kiểu | Giá trị sai kiểu / không hợp lệ |
| --- | --- | --- | --- | --- |
| `name` | `400`, bắt buộc | `400` | Chuỗi không rỗng sau trim được chấp nhận | `400` |
| `displayName` | Lưu `null` | Lưu `null` | Lưu chuỗi không rỗng | `400` |
| `notificationsEnabled` | **Mặc định `true`** | **`400`** | `true` hoặc `false` giữ nguyên như đã gửi | `400` |
| Bất kỳ trường không khai báo | Không áp dụng | Không áp dụng | **`400`** | **`400`** |

Ví dụ:

~~~http
POST /api/profiles HTTP/1.1
Content-Type: application/json

{"name":"An"}
~~~

Response minh họa:

~~~http
HTTP/1.1 201 Created
Location: /api/profiles/2b14f640-42f2-462a-9444-971b0088ab7f
Content-Type: application/json

{
  "id": "2b14f640-42f2-462a-9444-971b0088ab7f",
  "name": "An",
  "displayName": null,
  "notificationsEnabled": true
}
~~~

Ví dụ trên **quy định chính sách**: gửi `{"notificationsEnabled":null}` là lỗi, còn không gửi thì nhận mặc định `true`. Một API khác có thể chọn khác; integration test phải xác minh hợp đồng được công bố, không tự áp đặt cách hiểu.

### 2.2. Hợp đồng cập nhật một phần

Ví dụ dùng `PATCH` với `Content-Type: application/json` và **ngữ nghĩa partial update do ứng dụng định nghĩa**. Không tự coi đây là JSON Merge Patch tiêu chuẩn.

| Trường trong PATCH | Không xuất hiện | Gửi `null` | Gửi giá trị đúng kiểu |
| --- | --- | --- | --- |
| `displayName` | Giữ giá trị cũ | Xóa, lưu `null` | Thay bằng chuỗi mới |
| `notificationsEnabled` | Giữ giá trị cũ | `400` vì cờ không nullable | Thay bằng `true` hoặc `false` |
| `name` | Giữ nguyên | `400` | `400`: trường này không được sửa qua endpoint |
| Trường khác, ví dụ `notifyEnabled` | Không có ảnh hưởng | `400` | `400`, bao gồm lỗi đánh máy |

Một PATCH rỗng `{}` được quy ước là thao tác không đổi dữ liệu, trả `200 OK` cùng trạng thái hiện tại.

~~~mermaid
flowchart TD
    A["PATCH /profiles/{id}"] --> B{"Thuộc tính có trong JSON?"}
    B -->|Không| C["Giữ nguyên trong DB"]
    B -->|Có| D{"Giá trị là null?"}
    D -->|Có| E{"Trường cho phép xóa?"}
    E -->|Có| F["Ghi NULL theo hợp đồng"]
    E -->|Không| G["Trả 400, không ghi"]
    D -->|Không| H{"Đúng kiểu và hợp lệ?"}
    H -->|Có| I["Cập nhật giá trị cụ thể"]
    H -->|Không| G
~~~

**Lưu ý về HTTP:** `PUT` thường diễn đạt thay thế toàn bộ biểu diễn tài nguyên theo hợp đồng, còn `PATCH` áp dụng thay đổi từng phần. Việc gửi field thiếu trong `PUT` có thể được hiểu khác hoàn toàn với field thiếu trong `PATCH`. Không tái sử dụng test PATCH để suy ra đúng hành vi PUT.

### 2.3. JSON Merge Patch và JSON Patch có hợp đồng khác

Nếu endpoint dùng `application/merge-patch+json` theo **RFC 7396**, `null` trong patch object thường yêu cầu **xóa member** khỏi tài liệu đích:

~~~json
{"displayName": null}
~~~

Do đó, không thể dùng riêng JSON Merge Patch để phân biệt “đặt thuộc tính thành JSON null” và “xóa thuộc tính” theo cách tùy ý. Với **JSON Patch (RFC 6902)**, thao tác được biểu diễn tường minh, ví dụ:

~~~json
[
  {"op": "replace", "path": "/displayName", "value": null},
  {"op": "remove", "path": "/displayName"}
]
~~~

Đây là hai thao tác khác nhau. Hãy khai báo media type, semantics và validation cụ thể trong API contract trước khi viết test.

## 3. Thông tin có thể mất khi qua Jackson và DTO

### 3.1. Tại sao field `String` thường không đủ?

Ví dụ:

~~~java
public record ProfilePatchDto(
        String displayName,
        Boolean notificationsEnabled
) {}
~~~

Với ánh xạ thông thường, cả `{}` và `{"displayName":null}` đều có thể trở thành `displayName == null` trong DTO này. Controller/service **không thể biết** client đã không gửi field hay chủ động gửi null.

Tương tự, dùng `boolean notificationsEnabled` thay vì `Boolean` khiến giá trị Java mặc định là `false` khi thuộc tính không được gán. Tùy cấu hình Jackson, explicit JSON null có thể bị từ chối hoặc bị ánh xạ về giá trị primitive mặc định; không dựa vào hành vi ngầm đó để làm hợp đồng.

| Kiểu nhận dữ liệu | Vấn đề cần kiểm |
| --- | --- |
| `String` / `Boolean` / `Integer` | Nullable nhưng không tự lưu dấu “field có mặt” |
| Primitive `boolean` / `int` | Có thể làm lẫn absent với `false` / `0` |
| `Optional<T>` | Không mặc nhiên diễn đạt đủ cả ba trạng thái absent, explicit null và value qua mọi mapper |
| `Map<String,Object>` | `map.get("x") == null` xảy ra cho cả key vắng và key có value null; phải dùng `containsKey` |
| `JsonNode` | Có thể phân biệt rõ missing với explicit null nếu dùng đúng API |
| Wrapper ba trạng thái / thư viện hỗ trợ nullable field | Có thể giữ *undefined*, null và value; cần cấu hình serializer/deserializer và test thực tế |

### 3.2. Phân biệt bằng `JsonNode`

~~~java
JsonNode body = objectMapper.readTree(
        "{\"displayName\":null}");

boolean hasField = body.has("displayName");      // true
boolean hasValue = body.hasNonNull("displayName"); // false
boolean isNull = body.get("displayName").isNull(); // true

JsonNode other = objectMapper.readTree("{}");
boolean missing = !other.has("displayName");      // true
boolean missingNode =
        other.path("displayName").isMissingNode(); // true
~~~

- `has("x")` phân biệt member có mặt ngay cả khi value là JSON null.
- `hasNonNull("x")` trả false cho **cả missing lẫn explicit null**.
- `get("x")` trả Java `null` nếu không có member; không gọi `.isNull()` trên kết quả khi chưa kiểm tra.
- `path("x")` trả một `MissingNode` khi không tồn tại; JSON null thật được biểu diễn bởi `NullNode`.

Trong integration test, cũng phải phân biệt **response thiếu hẳn field** với **response có field mang null**. Kiểm tra cây JSON:

~~~java
JsonNode response = objectMapper.readTree(
        mvcResult.getResponse().getContentAsByteArray());

assertThat(response.has("displayName")).isTrue();
assertThat(response.get("displayName").isNull()).isTrue();
~~~

Không chỉ dùng matcher trả về null khi JSONPath thiếu thuộc tính; tùy matcher, trường absent có thể bị lẫn với trường hiện diện và có giá trị null.

### 3.3. Annotation không thay thế hợp đồng

Với Spring MVC và Jackson:

- `@NotNull` hoặc `@NotBlank` kết hợp `@Valid` kiểm dữ liệu đã được bind. Với DTO chỉ có field nullable, `@NotNull` thường báo lỗi cho cả absent và explicit null; nó không lưu được dấu hiện diện.
- `@JsonProperty(required = true)` có hành vi tùy kiểu binding (đặc biệt creator property), phiên bản Jackson và cấu hình. Không mặc định annotation này sẽ cưỡng chế mọi thuộc tính ở mọi DTO.
- `@JsonSetter(nulls = Nulls.SKIP)` có thể bỏ qua phép gán khi gặp explicit null. Nếu business yêu cầu “null nghĩa là xóa”, cấu hình này làm sai hợp đồng.
- `@JsonInclude(JsonInclude.Include.NON_NULL)` có thể loại bỏ trường null khỏi **response hoặc event**, thay đổi biểu diễn công khai. Nếu GET bắt buộc chứa `"displayName":null` thì cần test serialization tương ứng.
- `@JsonIgnoreProperties(ignoreUnknown = true)` cho phép bỏ qua unknown field ở nơi khai báo; cấu hình ObjectMapper toàn cục cũng có thể thay đổi chế độ này.

Vì vậy, test cần đi qua HTTP deserialize/serialize thật của Spring, không chỉ gọi trực tiếp method service với DTO tự khởi tạo.

## 4. Mẫu parse PATCH để giữ ba trạng thái

Có thể dùng một type trung gian biểu diễn **có được cung cấp hay không**. Ví dụ dưới đây cố ý dùng `JsonNode` tại ranh giới HTTP và service type rõ ràng; các trường của domain entity vẫn được xử lý trong service.

~~~java
import java.util.Iterator;
import java.util.Set;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

record FieldChange<T>(boolean supplied, T value) {
    static <T> FieldChange<T> absent() {
        return new FieldChange<>(false, null);
    }
}

record ProfilePatch(
        FieldChange<String> displayName,
        FieldChange<Boolean> notificationsEnabled
) {}

final class ProfilePatchParser {
    private static final Set<String> ALLOWED =
            Set.of("displayName", "notificationsEnabled");

    static ProfilePatch parse(JsonNode json) {
        if (!json.isObject()) {
            throw badRequest("PATCH body must be an object");
        }

        Iterator<String> names = json.fieldNames();
        while (names.hasNext()) {
            String field = names.next();
            if (!ALLOWED.contains(field)) {
                throw badRequest("Unknown field: " + field);
            }
        }

        FieldChange<String> name = FieldChange.absent();
        if (json.has("displayName")) {
            JsonNode node = json.get("displayName");
            if (node.isNull()) {
                name = new FieldChange<>(true, null);
            } else if (node.isTextual()
                    && !node.textValue().isBlank()) {
                name = new FieldChange<>(true, node.textValue());
            } else {
                throw badRequest("Invalid displayName");
            }
        }

        FieldChange<Boolean> notifications = FieldChange.absent();
        if (json.has("notificationsEnabled")) {
            JsonNode node = json.get("notificationsEnabled");
            if (!node.isBoolean()) {
                throw badRequest(
                        "notificationsEnabled must be boolean");
            }
            notifications =
                    new FieldChange<>(true, node.booleanValue());
        }

        return new ProfilePatch(name, notifications);
    }

    private static ResponseStatusException badRequest(String detail) {
        return new ResponseStatusException(
                HttpStatus.BAD_REQUEST, detail);
    }
}
~~~

Controller chỉ làm việc với transport contract:

~~~java
@RestController
@RequestMapping("/api/profiles")
class ProfileController {
    private final ProfileService service;

    ProfileController(ProfileService service) {
        this.service = service;
    }

    @PatchMapping(path = "/{id}",
            consumes = MediaType.APPLICATION_JSON_VALUE)
    ProfileResponse patch(
            @PathVariable UUID id,
            @RequestBody JsonNode request) {
        return service.patch(
                id, ProfilePatchParser.parse(request));
    }
}
~~~

Dịch vụ áp dụng thay đổi khi và chỉ khi `supplied() == true`:

~~~java
@Service
class ProfileService {
    private final ProfileRepository repository;

    ProfileService(ProfileRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public ProfileResponse patch(UUID id, ProfilePatch patch) {
        ProfileEntity entity = repository.findById(id)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND));

        if (patch.displayName().supplied()) {
            // Java null ở đây nghĩa là client đã gửi JSON null.
            entity.setDisplayName(patch.displayName().value());
        }

        if (patch.notificationsEnabled().supplied()) {
            // Parser đã từ chối null cho field boolean.
            entity.setNotificationsEnabled(
                    patch.notificationsEnabled().value());
        }

        // Entity được JPA quản lý trong transaction.
        // ProfileResponse.from chuẩn hóa shape của response.
        return ProfileResponse.from(entity);
    }
}
~~~

Các đoạn controller/service là **mẫu tích hợp vào ứng dụng**, giả định project đã định nghĩa `ProfileEntity`, `ProfileRepository` và `ProfileResponse`, cùng các import Spring/JPA thông dụng. Đối với entity có auditing, outbox hoặc event, những thao tác đó cũng phải theo transaction/service tương ứng.

Điểm quan trọng của mẫu này là `FieldChange(false, null)` và `FieldChange(true, null)` **khác nhau**, dù cùng mang value null. Parser kiểm tra unknown field **trước** khi thay đổi entity, nhờ đó lỗi đánh máy không bị bỏ qua và không gây side effect.

### 4.1. Áp dụng default ở create

Khi tạo mới, service/parser nên đặt default rõ ràng chỉ khi key **vắng mặt**:

~~~java
static boolean parseCreateNotifications(JsonNode json) {
    if (!json.has("notificationsEnabled")) {
        return true; // default do API quy định
    }

    JsonNode node = json.get("notificationsEnabled");
    if (!node.isBoolean()) {
        // Bao gồm explicit null, chuỗi "false", số 0.
        throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "notificationsEnabled must be boolean");
    }
    return node.booleanValue();
}
~~~

Hãy luôn khai báo default ở hợp đồng tạo mới, rồi kiểm tra HTTP response **và** database. Tránh dùng cách như `node.asBoolean(true)` nếu mục tiêu là từ chối sai kiểu, vì các hàm chuyển đổi thuận tiện có thể làm mờ sai khác giữa “không gửi”, “null” và “giá trị sai”.

### 4.2. Cô lập validation giữa cú pháp và nghiệp vụ

Phân chia trách nhiệm giúp test dễ xác định nguyên nhân:

| Tầng | Trách nhiệm |
| --- | --- |
| HTTP message conversion | JSON parse được, media type được hỗ trợ |
| Contract/parser | Field nào cho phép, field có mặt hay không, kiểu dữ liệu, null policy |
| Bean Validation | Ràng buộc định dạng/độ dài sau khi bind |
| Service/domain | Quy tắc nghiệp vụ, phân quyền, idempotency, trạng thái cần tồn tại |
| Repository/database | Constraint, nullability, default DB, transaction và concurrency |
| Event serializer | Payload/schemas nhất quán với trạng thái đã commit |

Một phản hồi `400` có thể đến từ nhiều lớp khác nhau. Test tốt cần khẳng định cả **không có mutation** cho yêu cầu lỗi, không chỉ khẳng định status.

## 5. Kiểm thử tích hợp với JUnit 5, Spring TestContext và MockMvc

Chọn `@SpringBootTest + @AutoConfigureMockMvc` khi muốn chạy controller, binding, service và repository thật trong một ApplicationContext, đồng thời không cần mở socket HTTP. Nếu chỉ dùng `@WebMvcTest` với mock service thì chỉ chứng minh được MVC contract, chưa chứng minh giá trị đã được lưu vào database.

Giả sử project đã có `POST /api/profiles`, `GET /api/profiles/{id}` và `PATCH /api/profiles/{id}` theo hợp đồng mục 2. Test sau truy cập `ProfileRepository` thật để xác minh trạng thái persistence. `ProfileEntity` có các getter `getDisplayName()`, `isNotificationsEnabled()`; điều chỉnh getter theo entity của dự án.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class ProfileContractIT {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper objectMapper;
    @Autowired ProfileRepository repository;

    private final List<UUID> createdIds = new ArrayList<>();

    @AfterEach
    void cleanup() {
        for (UUID id : createdIds) {
            repository.deleteById(id);
        }
    }

    private UUID create(String json) throws Exception {
        MvcResult result = mvc.perform(post("/api/profiles")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json))
                .andExpect(status().isCreated())
                .andExpect(header().exists("Location"))
                .andReturn();

        JsonNode body = objectMapper.readTree(
                result.getResponse().getContentAsByteArray());
        UUID id = UUID.fromString(body.path("id").asText());
        createdIds.add(id);
        return id;
    }

    @Test
    void create_missingUsesDefault_falseIsNotMissing() throws Exception {
        UUID a = create("""
                {"name":"An"}
                """);
        UUID b = create("""
                {"name":"Bình","notificationsEnabled":false}
                """);

        assertThat(repository.findById(a).orElseThrow()
                .isNotificationsEnabled()).isTrue();
        assertThat(repository.findById(b).orElseThrow()
                .isNotificationsEnabled()).isFalse();

        mvc.perform(post("/api/profiles")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"name":"Lỗi","notificationsEnabled":null}
                                """))
                .andExpect(status().isBadRequest());
    }

    @Test
    void patch_distinguishesMissingNullAndConcreteValue()
            throws Exception {
        UUID id = create("""
                {
                  "name": "Hà",
                  "displayName": "Tên ban đầu",
                  "notificationsEnabled": true
                }
                """);

        // Không gửi displayName => giữ nguyên.
        mvc.perform(patch("/api/profiles/{id}", id)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{}"))
                .andExpect(status().isOk());
        assertThat(repository.findById(id).orElseThrow()
                .getDisplayName()).isEqualTo("Tên ban đầu");

        // Gửi JSON null => xóa giá trị.
        mvc.perform(patch("/api/profiles/{id}", id)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"displayName":null}
                                """))
                .andExpect(status().isOk());
        assertThat(repository.findById(id).orElseThrow()
                .getDisplayName()).isNull();

        // Gửi giá trị cụ thể => cập nhật.
        mvc.perform(patch("/api/profiles/{id}", id)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "displayName":"Hà Nguyễn",
                                  "notificationsEnabled":false
                                }
                                """))
                .andExpect(status().isOk());
        ProfileEntity current = repository.findById(id).orElseThrow();
        assertThat(current.getDisplayName()).isEqualTo("Hà Nguyễn");
        assertThat(current.isNotificationsEnabled()).isFalse();
    }

    @Test
    void unknownField_returns400AndDoesNotMutateDb() throws Exception {
        UUID id = create("""
                {"name":"Mai","displayName":"Giữ nguyên"}
                """);

        mvc.perform(patch("/api/profiles/{id}", id)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "displayName":"Giá trị mới",
                                  "notificationEnabled":false
                                }
                                """))
                .andExpect(status().isBadRequest());

        ProfileEntity unchanged =
                repository.findById(id).orElseThrow();
        assertThat(unchanged.getDisplayName())
                .isEqualTo("Giữ nguyên");
        assertThat(unchanged.isNotificationsEnabled()).isTrue();
    }

    @Test
    void get_responseContainsExplicitNullField() throws Exception {
        UUID id = create("""
                {"name":"Linh"}
                """);

        MvcResult response = mvc.perform(
                        get("/api/profiles/{id}", id))
                .andExpect(status().isOk())
                .andReturn();

        JsonNode body = objectMapper.readTree(
                response.getResponse().getContentAsByteArray());

        assertThat(body.has("displayName")).isTrue();
        assertThat(body.get("displayName").isNull()).isTrue();
        assertThat(body.path("notificationsEnabled")
                .booleanValue()).isTrue();
    }
}
~~~

**Giả định để ghép vào project:** Entity, repository, create API, response DTO và service tương thích với contract ở mục 2. Nếu API cần xác thực hoặc CSRF, thêm security fixture theo cấu hình dự án; đừng tắt filter chỉ để test dễ pass.

### Vì sao phải kiểm cả database?

Nếu chỉ assert `200`/`400`, test có thể bỏ sót những lỗi sau:

- Controller trả response đúng nhưng mapper quên cập nhật entity.
- Parser coi absent là null, vô tình xóa dữ liệu trong DB.
- Parser nhận `false` nhưng mapper gán giá trị default `true`.
- Request có unknown field bị trả `400` **sau khi** đã ghi một phần thay đổi hoặc gửi message.
- Response có field null nhưng serializer dùng `NON_NULL` khiến field đó biến mất.
- DB constraint bị vi phạm khi transaction flush/commit sau đường xử lý không như mong đợi.

Khi có transaction, test cần quan sát dữ liệu **sau khi request hoàn tất** với transaction phù hợp; tránh một persistence context cache che giấu trạng thái đã commit.

## 6. Trường không được nhận diện: bỏ qua hay từ chối?

“Unknown field” là property có mặt trong payload nhưng schema/contract **không khai báo** tại vị trí đó. Ví dụ API nhận `notificationsEnabled` nhưng client gửi `notificationEnabled`: lỗi thiếu chữ `s` dễ bị bỏ qua nếu mapper đang cấu hình tolerant.

Có hai chính sách phổ biến, mỗi chính sách phù hợp một ngữ cảnh:

| Chính sách | Lợi ích | Rủi ro và cách test |
| --- | --- | --- |
| **Strict**: từ chối unknown field | Phát hiện lỗi đánh máy, giảm mass assignment, giữ command contract chặt | Khi server thêm field mới, client cũ/server cũ phải có chiến lược version phù hợp; test assert `400` trước mutation |
| **Tolerant**: bỏ qua unknown field | Hỗ trợ consumer cũ đọc event/response được bổ sung field mới | Có thể che lỗi client; test assert giá trị hiện có không đổi và unknown không bị lưu hoặc phát lại sai |

Không mặc định Spring Boot/Jackson đang strict hay tolerant: hành vi phụ thuộc phiên bản, cấu hình `ObjectMapper`, annotation và cách bind. Kiểm tra hợp đồng thực tế bằng HTTP test. Trong ví dụ bài này, **command API dùng strict policy** được thực thi bởi `ProfilePatchParser`, bất kể cấu hình Jackson toàn cục.

Một số điểm quan trọng khi xử lý unknown field:

1. Không bind thẳng request vào JPA entity có nhiều field nhạy cảm như `role`, `isAdmin` hoặc `ownerId`.
2. Đừng chỉ kiểm unknown field ở root; nếu nhận nested object, định nghĩa policy cho từng tầng nested và array item.
3. Nếu endpoint hỗ trợ forward compatibility, có thể cho phép unknown ở **response/event consumer**, đồng thời vẫn strict với request dùng để thực thi lệnh.
4. Nếu cần giữ unknown fields để round-trip, hãy quy định rõ cách lưu/serialize `extensions` hoặc `additionalProperties`; việc bỏ qua và việc giữ lại là hai hành vi khác nhau.
5. Kiểm mã lỗi, payload thông báo lỗi theo contract và trạng thái DB/message sau lỗi.

## 7. Default ở service và database không tự đồng bộ

Giả sử database có cột:

~~~sql
CREATE TABLE profiles (
    id UUID PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    display_name VARCHAR(200),
    notifications_enabled BOOLEAN NOT NULL DEFAULT TRUE
);
~~~

`DEFAULT TRUE` của DB **không có nghĩa** là mọi request thiếu `notificationsEnabled` sẽ lưu true. Nếu JPA tạo câu INSERT với tham số `notifications_enabled = NULL`, database có thể báo vi phạm `NOT NULL` thay vì áp dụng default. Nếu Java primitive `boolean` đang có giá trị false, mapper có thể ghi false, vượt qua DB default hoàn toàn.

Vì vậy:

- Chọn một điểm sở hữu quy tắc default, thường là tầng ứng dụng tại lúc tạo mới.
- Nếu dùng DB default cho các luồng ghi trực tiếp/legacy, giữ nó thống nhất với business default.
- Kiểm cả đường ghi qua JPA và đường ghi SQL trực tiếp khi có nhiều producer cùng ghi dữ liệu.
- Thử migration dữ liệu cũ khi thêm column có default; đừng giả định việc đọc lại sẽ cho cùng dữ liệu qua mọi phiên bản ứng dụng.
- Với PATCH, **absence phải giữ nguyên giá trị hiện tại**, không áp lại default của create.

### Nullability ở nhiều lớp

Có thể xuất hiện mâu thuẫn:

| Lớp | Ví dụ | Hậu quả |
| --- | --- | --- |
| Request JSON | `{"notificationsEnabled":null}` | Contract quy định từ chối ngay |
| DTO Java | `Boolean notificationsEnabled` | Cho phép Java null, chưa chứng minh dữ liệu hợp lệ |
| Service | Default `true` khi nhận null | Có thể âm thầm thay explicit null bằng default, trái contract |
| JPA entity | `@Column(nullable = false)` | Gợi ý constraint mapping, không thay thế validation hợp đồng |
| Database | `BOOLEAN NOT NULL DEFAULT TRUE` | Chặn NULL ở DB, nhưng exception có thể thành HTTP 500 nếu xử lý không đúng |
| Response JSON | `@JsonInclude(NON_NULL)` | Có thể làm mất field null mà client cần thấy |

Hãy viết test ở **biên HTTP** để xác minh mã lỗi phù hợp, và ở **biên DB** để xác minh constraint/giá trị thật. Đừng dựa vào database exception như cơ chế validation chính của public API.

## 8. Mở rộng integration test sang message và contract giữa service

Khi việc tạo/cập nhật hồ sơ phát event, contract JSON của event có thể khác request và response. Ví dụ một event:

~~~json
{
  "eventType": "ProfileUpdated",
  "profileId": "2b14f640-42f2-462a-9444-971b0088ab7f",
  "changes": {
    "displayName": null
  }
}
~~~

Theo quy ước giả định của hệ thống này:

- `changes` **không chứa** `displayName`: không thay đổi tên hiển thị.
- `changes.displayName == null`: tên hiển thị đã bị xóa.
- `changes.displayName == "Hà"`: tên hiển thị đã được đặt thành “Hà”.

Nếu serializer loại field null khỏi event thì ý nghĩa “đã xóa” bị mất; consumer có thể giữ tên cũ mãi. Vì vậy cần test qua **producer serializer → broker test → consumer deserializer → state/side effect**, chứ không chỉ gọi trực tiếp service.

Với Kafka, RabbitMQ hoặc phụ thuộc khác, hãy dùng Testcontainers hoặc dịch vụ test cô lập. Dùng fixture có correlation id/event id và kiểm event được phát sau commit khi kiến trúc yêu cầu; nếu dùng transactional outbox thì kiểm bản ghi outbox và bước publish. Những thao tác bất đồng bộ cần chờ bằng polling có deadline rõ ràng, không `Thread.sleep` cố định.

### Tương thích hợp đồng khi thay đổi phiên bản

| Thay đổi schema | Tác động tiềm ẩn | Kiểm thử cần có |
| --- | --- | --- |
| Producer thêm field optional | Consumer cũ strict có thể lỗi khi đọc | Test consumer cũ với payload mới, quyết định policy unknown |
| Biến optional thành required | Client/producer cũ có thể không gửi | Test payload phiên bản cũ và lộ trình migration |
| Đổi default từ `true` sang `false` | Request cũ không đổi nhưng hành vi mới đổi | Test thiếu trường theo từng phiên bản API |
| Đổi nullable sang non-nullable | Dữ liệu cũ và event cũ có thể chứa null | Test migration, consumer replay và API response |
| Bỏ field hoặc đổi tên | Client cũ không hiểu schema mới | Contract test producer/consumer, alias hoặc versioning |
| Đổi null thành omission ở event | Consumer có thể không còn nhận lệnh xóa | Test serialization và trạng thái consumer sau event |

Contract test nên có cả payload hiện tại lẫn fixture lịch sử. Nếu dùng Schema Registry/Avro/Protobuf, các kiểu biểu diễn absence/default khác JSON; phải áp quy tắc tương thích của đúng serialization format, không suy ra trực tiếp từ JSON.

## 9. Đặc tả hợp đồng bằng OpenAPI và JSON Schema

Ví dụ schema request tạo mới theo **OpenAPI 3.0**, chỉ minh họa chính sách trong mục 2:

~~~yaml
type: object
required:
  - name
additionalProperties: false
properties:
  name:
    type: string
    minLength: 1
  displayName:
    type: string
    nullable: true
  notificationsEnabled:
    type: boolean
    default: true
~~~

Đọc đúng ý nghĩa:

- `required` là **thuộc tính phải có mặt**, không có nghĩa chỉ cần có giá trị khác null trong mọi schema. Tương tác với `nullable` quyết định null có hợp lệ hay không.
- `nullable: true` trong OpenAPI 3.0 cho phép explicit null với kiểu đã khai báo.
- `default: true` mô tả default dự kiến, nhưng **không bảo đảm validator, Jackson hay database tự gán default**. Server vẫn cần hiện thực và test.
- `additionalProperties: false` quy định không có property tùy ý ở mức object được mô tả. Với object lồng nhau, phải mô tả chính sách tại tầng tương ứng.

Trong **OpenAPI 3.1/JSON Schema**, nullable thường được biểu diễn bằng union type, ví dụ `type: [string, "null"]`. Khi thiết kế contract, đừng trộn cú pháp 3.0 và 3.1 rồi cho rằng tooling sẽ hiểu giống nhau.

Schema cho PATCH cần tách khỏi schema create: `name` có thể không được sửa, `displayName` có thể clear, `notificationsEnabled` không cho null. Tránh tái sử dụng một DTO/schema với mọi operation khi ngữ nghĩa required/nullable/default khác nhau.

## 10. Ma trận kiểm thử theo mức độ và tác dụng phụ

| Tình huống | HTTP/API | Service/DB | Messaging/consumer |
| --- | --- | --- | --- |
| POST thiếu `notificationsEnabled` | `201`; response true | DB lưu true | Event ghi giá trị theo contract |
| POST gửi `notificationsEnabled:false` | `201`; response false | DB lưu false | Event không tự đổi thành true |
| POST gửi `notificationsEnabled:null` | `400` | Không tạo hồ sơ | Không phát event thành công |
| PATCH không chứa `displayName` | `200`, không đổi | Giữ nguyên DB | Không phát “đã xóa” |
| PATCH chứa `displayName:null` | `200`, phản hồi null | DB lưu NULL | Event thể hiện xóa chính xác |
| PATCH chứa `displayName:"Hà"` | `200` | DB lưu “Hà” | Consumer cập nhật “Hà” |
| PATCH sai kiểu `displayName:0` | `400` | Không thay đổi | Không phát event thành công |
| PATCH có typo `notificationEnabled` | `400` (strict contract) | Không thay đổi bất kỳ trường nào | Không phát event thành công |
| Response chứa null theo contract | Body có key và JSON null | Không nhất thiết thay đổi | Kiểm serializer ở ranh giới |
| Consumer nhận field mới từ producer | Theo policy tolerant/strict | State giữ đúng | Không mất dữ liệu quan trọng |

Trong bài thực hành thật, nên chạy những kiểm thử này ở hai lớp:

1. **Spring Boot + MockMvc + repository thật:** xác minh deserialize, validation, service, transaction, SQL, serialize và phản hồi HTTP dạng mô phỏng.
2. **RANDOM_PORT + HTTP client thật:** bổ sung khi cần xác minh hành vi servlet container, filter/proxy, status/header trên socket và SDK HTTP. Test qua cổng thật có ích nhưng không tự động làm cho database hay broker “thật”; các dependency vẫn phải cấu hình riêng.

## 11. Fixture, Testcontainers và cô lập dữ liệu trong CI

Một fixture tốt phải giữ được trạng thái ban đầu để phân biệt **unchanged** với **cleared**:

~~~json
{
  "id": "6a730c32-6b7a-4580-b7d4-bacc66a584fa",
  "name": "Hà",
  "displayName": "Tên trước cập nhật",
  "notificationsEnabled": true
}
~~~

Đừng seed `displayName = null` rồi kiểm PATCH vắng mặt, vì cả nhánh “giữ nguyên” và nhánh “xóa nhầm” đều cho kết quả null. Để bắt lỗi mapper gán default, hãy seed `notificationsEnabled = false` rồi PATCH không có thuộc tính này; sau request nó **vẫn phải false**.

Với PostgreSQL, có thể dùng Testcontainers để chạy constraint thật, ví dụ cấu hình trên lớp test riêng:

~~~java
@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class ProfilePostgresIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // Các test tích hợp với ProfileRepository và MockMvc.
}
~~~

Ví dụ sử dụng Spring Boot có hỗ trợ `@ServiceConnection` và các dependency `spring-boot-testcontainers`, Testcontainers JUnit Jupiter, PostgreSQL. Các import, migration và cấu hình repository cần khớp project đang học. Nếu dùng JDBC/JPA, bảo đảm schema/migration chạy trên database container và ghi/đọc qua repository thực.

**Cô lập giữa test:**

- Tạo dữ liệu bằng UUID/email duy nhất cho từng test; cleanup chính những bản ghi đã tạo, kể cả bản ghi outbox/event liên quan nếu cần.
- Không giả định `@Transactional` trên test sẽ rollback request xử lý trên một thread/transaction khác, đặc biệt với `RANDOM_PORT` hoặc async.
- Với consumer bất đồng bộ, sử dụng topic/queue namespace, group id hoặc correlation id riêng; đợi sự kiện theo deadline, không dựa vào thứ tự message từ test khác.
- Tách fixture “field absent” với fixture “field null” thành **hai payload khác nhau**; đừng serialize từ cùng DTO Java đã mất thông tin hiện diện.
- Nếu cùng một ApplicationContext được cache giữa nhiều test class, tránh cấu hình default hoặc ObjectMapper toàn cục bị mutate theo test.
- Với conflict hoặc transaction rollback, kiểm cả trạng thái DB và message/outbox sau khi xử lý lỗi.

Khi error handling phụ thuộc DB constraint, HTTP có thể trả lỗi quá muộn (sau flush). Dùng integration test để phát hiện điều đó, nhưng ưu tiên validate đúng từ biên API cho lỗi client, rồi dùng constraint DB như tuyến phòng vệ cuối.

## 12. Bài thực hành có tiêu chí kiểm chứng

**Bài toán:** Bổ sung hợp đồng strict cho profile API ở mục 2, tạo bảng `profiles` với `notifications_enabled BOOLEAN NOT NULL`, rồi viết integration test xác minh:

1. POST thiếu `notificationsEnabled` ghi true và trả true; gửi false ghi false; gửi null hoặc chuỗi `"false"` trả `400`.
2. PATCH thiếu `displayName` giữ nguyên tên; gửi null xóa tên; gửi chuỗi hợp lệ đặt tên; gửi chuỗi rỗng hoặc số trả `400`.
3. PATCH thiếu `notificationsEnabled` giữ nguyên false đã seed; gửi false đặt false; gửi null trả `400`.
4. Request chứa unknown field trả `400` **trước khi** có thay đổi database hoặc event; không chỉ kiểm status.
5. GET trả key `displayName` với JSON null đúng contract; viết assert phân biệt null với key thiếu.
6. Nếu có event `ProfileUpdated`, producer phát được ý nghĩa xóa field, consumer xử lý đúng sau commit.
7. Chạy test với PostgreSQL Testcontainers và fixture riêng; xác minh lặp lại trong CI không phụ thuộc test order.

**Tiêu chí hoàn thành:** Với mỗi trường, test chứng minh rõ sự khác nhau giữa **absent**, **explicit null**, **giá trị cụ thể**, **default** và **unknown field** tại cả ranh giới HTTP lẫn trạng thái thật. Mọi request bị từ chối không tạo mutation hoặc event thành công ngoài dự kiến.

## 13. Checklist trước khi review

| Câu hỏi cần trả lời | Bằng chứng mong đợi |
| --- | --- |
| Contract đã nêu rõ null/absent/default cho mỗi operation? | Bảng POST, PATCH, GET hoặc schema riêng cho từng API |
| Mã có bảo toàn dấu “field supplied”? | `JsonNode.has`, wrapper ba trạng thái hoặc cơ chế tương đương |
| Có kiểm primitive false/0 và giá trị rỗng? | Test false/0/empty riêng với missing/null |
| Default thực sự do lớp nào áp dụng? | Test response + DB, nhất quán với schema/migration |
| Unknown field được xử lý có chủ đích? | Strict 400 hoặc tolerant theo contract; test typo và nested field |
| Có kiểm response null khác absent? | Assertion JSON tree về sự hiện diện của member |
| Có chứng minh request lỗi không làm thay đổi trạng thái? | Repository/storage/outbox/event assertion sau request |
| Test có chạy qua serialization/transaction thật? | Spring TestContext + repository/Testcontainers thật |
| Event consumer có xử lý null và schema evolution đúng? | Contract fixture cũ/mới và broker/consumer integration |
| CI có fixture và cleanup ổn định? | ID riêng, không phụ thuộc thứ tự, bounded wait cho async |

**Ghi nhớ:** Trong kiểm thử hợp đồng dữ liệu, **“không gửi”**, **“gửi null”**, **“gửi false/0/rỗng”** và **“gửi trường lạ”** đều là những hành động khác nhau của client. Nếu một tầng chuyển đổi làm mất sự khác biệt ấy, integration test phải phát hiện bằng cách quan sát **HTTP, dữ liệu đã lưu và hiệu ứng qua các service**.
