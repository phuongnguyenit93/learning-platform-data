# Phân biệt trường vắng mặt với trường mang giá trị null

Trong kiểm thử hợp đồng (contract testing), hai JSON dưới đây **không có cùng ý nghĩa về mặt cấu trúc**:

```json
{"userId":"U-17"}
```

```json
{"userId":"U-17","displayName":null}
```

Ở JSON thứ nhất, khóa `displayName` **không tồn tại** (*absent/missing*). Ở JSON thứ hai, khóa đó **có tồn tại** nhưng giá trị của nó là JSON `null` (*explicit null*). Một trường hợp thứ ba cũng khác biệt: `"displayName": ""` là chuỗi rỗng, không phải thiếu trường hay `null`.

Sự khác biệt này có thể quyết định cách một consumer Java/Spring xử lý dữ liệu: giữ nguyên giá trị cũ, xóa giá trị, hiển thị nhãn “chưa xác định”, hay coi response là vi phạm hợp đồng. Nếu service producer hoặc provider thay đổi cách serialize mà các test chỉ so sánh giá trị đã ánh xạ sang Java, lỗi tích hợp có thể đi qua pipeline dù cả hai dịch vụ đều có test xanh.

Trong module kiểm thử hợp đồng với Pact, Pact Broker và Spring Cloud Contract, bài này tập trung vào **quy tắc khớp Pact cho absent và explicit null**, cách quan sát chúng ở tầng JSON/HTTP, giới hạn của việc đối sánh response, và cách kết hợp kiểm thử ở provider/consumer để phát hiện thay đổi không tương thích.

## 1. Hiểu ba trạng thái của một trường JSON

Hãy xét property `displayName` trong response `GET /api/users/U-17`:

| Trạng thái | JSON ví dụ | Cách hiểu về mặt JSON |
|---|---|---|
| **Vắng mặt (absent)** | `{"userId":"U-17"}` | Object không có khóa `displayName` |
| **Có mặt và null (explicit null)** | `{"userId":"U-17","displayName":null}` | Object có khóa `displayName`; giá trị của nó là JSON `null` |
| **Có mặt và có giá trị** | `{"userId":"U-17","displayName":"An"}` | Object có khóa; giá trị là chuỗi `"An"` |

Chuỗi rỗng `""` là một **giá trị chuỗi hợp lệ**, tương tự `0` là số, `false` là boolean, `[]` là mảng rỗng và `{}` là object rỗng. Những giá trị này không nên bị đồng nhất với `null` hoặc absent.

Một số hệ thống quy ước:

- Absent: không có thông tin hoặc field không được cung cấp.
- Null: đã cung cấp field nhưng giá trị chưa xác định hoặc bị xóa.
- Giá trị thực: có thông tin xác định.

**Đây chỉ là một ví dụ quy ước nghiệp vụ, không phải quy tắc mặc định của JSON.** Bản thân JSON chỉ biểu diễn cấu trúc và giá trị. API contract phải giải thích ý nghĩa cụ thể của absent và null trong từng trường hợp.

### Vì sao hai trạng thái dễ bị gộp lại?

Trong Java, cả field JSON bị thiếu lẫn field JSON mang `null` đều thường có thể trở thành `null` sau khi deserialize sang một POJO có thuộc tính kiểu tham chiếu. Ví dụ:

```java
public record UserResponse(String userId, String displayName) {}
```

Tùy cấu hình Jackson, cả hai JSON sau đều có thể tạo ra `UserResponse` với `displayName() == null`:

```json
{"userId":"U-17"}
```

```json
{"userId":"U-17","displayName":null}
```

Nếu consumer chỉ test record sau deserialize, nó không quan sát được sự khác biệt trên wire. **Contract testing cần đặt các kỳ vọng quan trọng ở định dạng trao đổi thực tế**, trước khi serializer/deserializer làm mất thông tin.

## 2. Bốn kiểu yêu cầu về presence và nullability

Hai câu hỏi cần được trả lời **độc lập**:

1. Field **có bắt buộc xuất hiện trong object không**? (*required/presence*)
2. Khi field xuất hiện, nó **có được phép mang null không**? (*nullable*)

Kết hợp hai trục tạo ra bốn cách thiết kế:

| Presence | Nullability | Hợp lệ | Không hợp lệ |
|---|---|---|---|
| Bắt buộc | Không null | `{"name":"An"}` | `{}` hoặc `{"name":null}` |
| Bắt buộc | Cho phép null | `{"name":"An"}` hoặc `{"name":null}` | `{}` |
| Tùy chọn | Không null nếu xuất hiện | `{}` hoặc `{"name":"An"}` | `{"name":null}` |
| Tùy chọn | Cho phép null | `{}`, `{"name":null}` hoặc `{"name":"An"}` | Không vi phạm chỉ vì presence/nullability |

Hai thuật ngữ **optional** và **nullable** không đồng nghĩa: *optional* nói về quyền được thiếu khóa; *nullable* nói về quyền được gán giá trị null khi khóa hiện diện.

Ví dụ một JSON Schema diễn đạt trường `name` **bắt buộc và nullable**:

```json
{
  "type": "object",
  "properties": {
    "name": {
      "type": ["string", "null"]
    }
  },
  "required": ["name"]
}
```

Nếu bỏ `name` khỏi mảng `required`, field trở thành tùy chọn; nếu giữ `required` nhưng chỉ cho `"type": "string"`, nó bắt buộc và không nullable. Đây là minh họa để hiểu **hai trục độc lập**; Pact có cơ chế matching riêng và không tự suy ra toàn bộ quy tắc JSON Schema từ ví dụ này.

## 3. Một trường hợp phá vỡ tích hợp rất thực tế

`profile-service` cung cấp:

```http
GET /api/users/U-17 HTTP/1.1
Accept: application/json
```

Ban đầu nó luôn trả khóa `displayName`. Nếu chưa có tên hiển thị, response là:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "userId": "U-17",
  "displayName": null
}
```

`portal-service` (consumer) dựa vào sự có mặt của khóa để biết provider đã trả kết quả kiểm tra tên hiển thị; khi giá trị là `null`, nó hiện “Chưa đặt tên hiển thị”.

Một lập trình viên ở profile-service thêm cấu hình Jackson bỏ qua các thuộc tính `null` khi serialize. Sau thay đổi, response trở thành:

```json
{"userId":"U-17"}
```

Cả hai response đều có thể deserialize thành cùng một `UserResponse` trong một số cấu hình Java. Tuy vậy, **contract của portal-service có thể bị phá vỡ** vì consumer phân biệt “không có trường” và “có trường nhưng chưa có giá trị”.

Chiều ngược lại cũng nguy hiểm. Nếu consumer yêu cầu **field phải vắng mặt** (chẳng hạn để biểu thị không có quyền xem một thuộc tính), provider vô tình thêm `"internalNote": null` vẫn có thể vi phạm quy tắc giao tiếp, ngay cả khi giá trị không chứa dữ liệu bí mật.

Điều cốt lõi là xác định **consumer cần trạng thái nào** và chọn test có thể quan sát đúng trạng thái đó.

## 4. Cách Pact khớp một giá trị null tường minh

Pact dành cho HTTP mô tả một tương tác giữa consumer và provider, bao gồm request và response. Với response JSON, việc **đưa một trường mang giá trị null vào ví dụ Pact** là một yêu cầu khác với việc không đưa trường đó vào.

Giả sử portal-service thực sự cần response có `displayName: null` khi người dùng chưa đặt tên. Với Pact JVM DSL, ta có thể mô tả tương tác (ví dụ rút gọn):

```java
@Pact(consumer = "portal-service", provider = "profile-service")
public RequestResponsePact unknownDisplayName(
        PactDslWithProvider builder) {

    return builder
        .given("user U-17 exists without a display name")
        .uponReceiving("read profile for U-17")
        .path("/api/users/U-17")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("userId", "U-17")
            .nullValue("displayName"))
        .toPact();
}
```

Đoạn mã minh họa **khai báo một interaction**; test consumer đầy đủ cần Pact JUnit extension, mock server và gọi client HTTP thực của ứng dụng vào mock server. Các chi tiết API/annotation thay đổi theo phiên bản Pact JVM đang dùng.

Ý nghĩa của `nullValue("displayName")` là ví dụ body có **property `displayName` với JSON null**. Đây không phải matcher “bất cứ giá trị nào cũng được” hay cách viết “trường tùy chọn”. Trong kiểm tra response JSON thông thường, nó đặt ra một kỳ vọng tường minh: trường hiện diện với giá trị `null`.

Hệ quả:

| Response thật từ provider | Kỳ vọng Pact có `"displayName": null` | Kết luận về trường đó |
|---|---|---|
| `{"userId":"U-17","displayName":null}` | Có khóa, giá trị null | Khớp điều kiện null |
| `{"userId":"U-17"}` | Thiếu khóa | Không khớp |
| `{"userId":"U-17","displayName":"An"}` | Có chuỗi | Không khớp |
| `{"userId":"U-17","displayName":""}` | Có chuỗi rỗng | Không khớp |

Kết luận trên xét riêng điều kiện `displayName`; một tương tác đầy đủ còn phải thỏa request, status, header, các field khác và matching rules tương ứng.

### Khi muốn yêu cầu chuỗi thay vì null

Nếu business case yêu cầu tên hiển thị có giá trị chuỗi, có thể dùng matcher kiểu chuỗi như:

```java
new PactDslJsonBody()
    .stringValue("userId", "U-17")
    .stringType("displayName", "An");
```

`stringType` kiểm tra trường phù hợp với kiểu chuỗi; nó **không** đồng nghĩa với việc chấp nhận JSON `null`. Nếu consumer chỉ hỗ trợ một tập giá trị hoặc yêu cầu chuỗi không rỗng, matcher kiểu đơn thuần có thể chưa đủ; cần quy tắc cụ thể hoặc test nghiệp vụ.

### Nếu muốn chấp nhận cả chuỗi lẫn null?

Đừng mặc định rằng mọi Pact DSL đều có một tùy chọn “optional field” áp dụng giống nhau cho mọi phiên bản và mọi loại interaction. **Các khả năng kết hợp matcher và biểu diễn optional/null phụ thuộc Pact specification và thư viện đang sử dụng.**

Một thiết kế rõ ràng là mô tả **những trạng thái provider được phép trả** trong hợp đồng API và các test tương ứng, kiểm chứng từng nhánh consumer thực sự xử lý. Nếu dùng matcher hỗ trợ nhiều kiểu hoặc optional theo phiên bản Pact cụ thể, phải xác nhận hành vi của matcher đó trong consumer test lẫn provider verification. Không thay bằng `stringType` rồi giả định `null` sẽ được chấp nhận.

## 5. Điểm dễ nhầm nhất: không đưa field vào Pact response không có nghĩa “phải vắng mặt”

Giả sử ta viết interaction với body:

```java
.body(new PactDslJsonBody()
    .stringValue("userId", "U-17"))
```

Body ví dụ của contract không chứa `displayName`. Điều đó **không tự động phát biểu**: “provider bị cấm trả thuộc tính `displayName`”.

Theo nguyên tắc thường thấy của Pact khi kiểm tra **response**, consumer chỉ ràng buộc những phần mà nó khai báo là cần; các field bổ sung ở provider thường được chấp nhận. Việc này có chủ đích để provider thêm dữ liệu mà không phá vỡ consumer vốn không dùng dữ liệu đó. Vì vậy, một provider trả:

```json
{
  "userId": "U-17",
  "displayName": null
}
```

vẫn **có thể vượt qua** interaction chỉ kỳ vọng `userId`, tùy loại matching rule và phiên bản/cấu hình. Đây là điểm cần nhớ:

> **Không khai báo field trong response Pact thường có nghĩa là consumer không đặt yêu cầu với field đó; nó không phải phép kiểm tra phủ định “field không được tồn tại”.**

Pact có sự khác biệt trong cách khớp request và response: request từ consumer thường được xác minh chặt chẽ hơn vì provider cần biết consumer sẽ gửi gì; response thường linh hoạt với trường dư. Không nên đem kết quả của một matcher request suy ra cho response hoặc ngược lại. Trong từng trường hợp cụ thể, phải dựa vào quy tắc matching của phiên bản Pact đang dùng.

### Khi sự vắng mặt là một yêu cầu thật sự

Ví dụ API công bố: trong response dành cho vai trò `viewer`, property `sensitiveComment` **không được có mặt** kể cả khi giá trị là null. Chỉ để trống field này trong Pact response không phải hàng rào đầy đủ.

Khi đó nên có một **provider-side test** kiểm tra JSON thực sau serialization bằng phép kiểm tra *không tồn tại khóa*. Contract test vẫn kiểm tra những trường mà consumer cần; test bên provider bổ sung quy tắc phủ định không được biểu diễn đủ chặt bằng Pact response matching thông thường.

Một ví dụ Spring MockMvc + Jackson:

```java
@Test
void viewerResponseMustOmitSensitiveComment() throws Exception {
    MvcResult result = mockMvc.perform(
            get("/api/users/U-17")
                .accept(MediaType.APPLICATION_JSON)
                .with(user("viewer-17").roles("VIEWER")))
        .andExpect(status().isOk())
        .andReturn();

    JsonNode body = objectMapper.readTree(
        result.getResponse().getContentAsString());

    assertFalse(body.has("sensitiveComment"));
}
```

Ví dụ này giả định dự án đã cấu hình Spring Security test support, `MockMvc`, `ObjectMapper` và các static imports tương ứng. Mục đích là minh họa phép kiểm tra sau khi Spring serialize JSON. `assertFalse(body.has("sensitiveComment"))` thất bại nếu property xuất hiện với **bất kỳ giá trị nào**, kể cả JSON null.

Đừng thay assertion bằng `body.get("sensitiveComment") == null` mà chưa hiểu sự khác biệt Jackson: việc gọi `get` trả Java `null` khi **thiếu khóa**, nhưng trả `NullNode` khi **có khóa và JSON null**.

## 6. Phân biệt chính xác bằng Jackson trong Java/Spring

Jackson cung cấp các phương thức để quan sát presence ở tầng cây JSON trước khi dữ liệu bị ánh xạ thành POJO.

```java
ObjectMapper mapper = new ObjectMapper();

JsonNode missing = mapper.readTree(
    "{\"userId\":\"U-17\"}");

JsonNode explicitNull = mapper.readTree(
    "{\"userId\":\"U-17\",\"displayName\":null}");

JsonNode actualValue = mapper.readTree(
    "{\"userId\":\"U-17\",\"displayName\":\"An\"}");

assertFalse(missing.has("displayName"));
assertTrue(explicitNull.has("displayName"));
assertTrue(explicitNull.get("displayName").isNull());
assertTrue(actualValue.hasNonNull("displayName"));
assertTrue(actualValue.get("displayName").isTextual());
```

Các phương thức dễ nhầm:

| Biểu thức | Thiếu khóa | Có khóa = null | Có khóa = `"An"` |
|---|---:|---:|---:|
| `node.has("displayName")` | `false` | `true` | `true` |
| `node.hasNonNull("displayName")` | `false` | `false` | `true` |
| `node.get("displayName") == null` | `true` | `false` | `false` |
| `node.path("displayName").isMissingNode()` | `true` | `false` | `false` |
| `node.path("displayName").isNull()` | `false` | `true` | `false` |

Lưu ý:

- `hasNonNull` không giúp phân biệt absent với explicit null vì cả hai đều trả `false`.
- `path` tránh trả Java `null` cho key thiếu, thay bằng `MissingNode`.
- `get` và `path` quan sát **node tại vị trí đang xét**; nếu kiểm tra đường dẫn lồng nhau, cần phân biệt parent vắng mặt, parent null, và leaf vắng mặt.
- Với `Map<String,Object>`, `map.get("displayName") == null` cũng không phân biệt thiếu key với key có giá trị null; hãy dùng `map.containsKey("displayName")`.

### Ví dụ với đối tượng lồng nhau

Hai JSON sau khác nhau:

```json
{"profile":null}
```

```json
{"profile":{}}
```

Ở ví dụ đầu, property `profile` có mặt nhưng mang giá trị null; ở ví dụ sau, `profile` là object rỗng. Với đường dẫn `/profile/displayName`, cả hai đều không có giá trị leaf, nhưng nguyên nhân khác nhau. Nếu hợp đồng yêu cầu `profile` phải là object, test cần kiểm tra parent trước khi xét leaf.

## 7. Serialization có thể biến null thành absent

Đây là nguồn lỗi phổ biến khi dùng Jackson trong Spring Boot.

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public record UserResponse(
    String userId,
    String displayName
) {}
```

Với record có `displayName == null`, cấu hình `NON_NULL` thường khiến Jackson **bỏ key `displayName`** khỏi JSON. Khi không dùng chế độ loại bỏ `null`, một cấu hình serializer khác có thể xuất field với `null`. Kết quả thực tế phụ thuộc annotation ở field/class, cấu hình ObjectMapper toàn cục và serializer tùy chỉnh.

Ví dụ hai kết quả trên wire:

```json
{"userId":"U-17"}
```

```json
{"userId":"U-17","displayName":null}
```

Sự khác biệt nằm ở **JSON thực**, không thể suy ra chắc chắn chỉ từ object Java.

Các cấu hình cần lưu ý:

- `JsonInclude.Include.NON_NULL`: có thể loại bỏ thuộc tính mang Java `null` khỏi output.
- `JsonInclude.Include.NON_ABSENT`: còn liên quan tới một số wrapper/giá trị biểu diễn *absent*, chẳng hạn `Optional.empty()` khi module phù hợp được cấu hình.
- `JsonInclude.Include.NON_EMPTY`: có thể loại bỏ thêm các giá trị “rỗng”, tùy kiểu dữ liệu và cấu hình.
- Jackson module, naming strategy, annotation getter/field và serializer custom: có thể thay đổi shape thực của output.

Không nên điều chỉnh global `ObjectMapper` chỉ để làm một contract test xanh mà chưa xem các API khác bị ảnh hưởng. Nếu wire contract bắt buộc hiện diện null, có thể sửa DTO/annotation ở ranh giới hoặc chính sách serialization phù hợp; provider test phải xác minh output thực.

### Một ví dụ về test provider

Nếu API yêu cầu field `displayName` **hiện diện và null** khi người dùng chưa đặt tên:

```java
@Test
void missingDisplayNameIsRepresentedAsExplicitNull() throws Exception {
    MvcResult result = mockMvc.perform(
            get("/api/users/U-17")
                .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andReturn();

    JsonNode body = objectMapper.readTree(
        result.getResponse().getContentAsString());

    assertTrue(body.has("displayName"));
    assertTrue(body.get("displayName").isNull());
}
```

Nếu chỉ viết `assertNull(dto.displayName())` sau deserialize, test có thể xanh cho **cả** absent và explicit null, nên không bảo vệ hợp đồng về presence.

## 8. Với request, absent và null có thể là hai mệnh lệnh khác nhau

Đối với API cập nhật từng phần, khác biệt có thể tác động trực tiếp đến dữ liệu.

Xét endpoint cập nhật tên hiển thị theo **JSON Merge Patch** (RFC 7396), với `Content-Type: application/merge-patch+json`:

**Không gửi property: giữ nguyên giá trị hiện có.**

```http
PATCH /api/users/U-17 HTTP/1.1
Content-Type: application/merge-patch+json

{}
```

**Gửi property mang JSON null: xóa property tương ứng theo ngữ nghĩa merge patch.**

```http
PATCH /api/users/U-17 HTTP/1.1
Content-Type: application/merge-patch+json

{"displayName":null}
```

**Gửi chuỗi: cập nhật thành giá trị mới.**

```http
PATCH /api/users/U-17 HTTP/1.1
Content-Type: application/merge-patch+json

{"displayName":"An"}
```

Đây là **quy ước của JSON Merge Patch**: `null` trong patch dùng để xóa thành phần đích theo cấu trúc JSON Merge Patch; nó không phải một lệnh chung cho mọi endpoint `PATCH` hay mọi API nhận JSON. Nếu API dùng `application/json` với định nghĩa riêng, ý nghĩa của absent/null phải được ghi trong hợp đồng của API đó. JSON Patch (RFC 6902) lại dùng các operation như `add`/`remove`/`replace` và có ngữ nghĩa khác.

### Lỗi thường gặp trong Java

Giả sử DTO:

```java
public record UpdateUserRequest(String displayName) {}
```

Nếu JSON request là `{}` hoặc `{"displayName":null}`, giá trị `displayName()` có thể đều là Java `null`. Handler chỉ kiểm tra record không thể biết client muốn *giữ nguyên* hay *xóa*.

Để bảo toàn ba trạng thái, có thể xử lý ở tầng `JsonNode`:

```java
public void applyDisplayNamePatch(JsonNode patch, User user) {
    if (!patch.has("displayName")) {
        return; // thiếu key: giữ nguyên
    }

    JsonNode value = patch.get("displayName");
    if (value.isNull()) {
        user.clearDisplayName(); // null: xóa
    } else if (value.isTextual()) {
        user.setDisplayName(value.asText()); // chuỗi: đặt mới
    } else {
        throw new IllegalArgumentException(
            "displayName must be a string or null");
    }
}
```

Đây là minh họa xử lý một field theo một chính sách patch đã quy định; endpoint thực còn cần xác thực, validation, error mapping, persistence và kiểm soát truy cập. Đối với DTO lớn, có thể dùng wrapper ba trạng thái (ví dụ `JsonNullable` khi thư viện phù hợp được cấu hình) để lưu khác biệt giữa *undefined* và *explicit null*, nhưng phải thử serialization/deserialization của wrapper đó trong hệ thống cụ thể.

### Contract test cần bao phủ gì?

Nếu consumer dùng cả ba nhánh, hãy tạo các tương tác/test riêng:

| Request consumer gửi | Định nghĩa kỳ vọng | Điểm cần xác minh |
|---|---|---|
| `{}` | Không cập nhật tên | Request wire không chứa `displayName` |
| `{"displayName":null}` | Xóa tên | Request wire có key và JSON null |
| `{"displayName":"An"}` | Đặt tên `An` | Request wire có chuỗi |

Ở phía consumer Pact test, client thực được gọi đến mock server và request được so với interaction. Việc khớp request có thể nghiêm ngặt hơn response, nhưng **không suy diễn rằng matcher chỉ có body `{}` bảo đảm mọi chi tiết nghiệp vụ của “không cập nhật”**: provider-side test vẫn phải xác minh handler giữ nguyên dữ liệu khi key thiếu và xóa khi key null.

## 9. Các tình huống Pact dễ sinh false confidence

### 9.1. Dùng kiểu dữ liệu để thay cho điều kiện present/nullable

Một interaction kỳ vọng:

```java
new PactDslJsonBody().stringType("displayName", "An")
```

nói rằng response có trường phù hợp với kiểu chuỗi; nó không hề kiểm tra nhánh field null. Ngược lại, một interaction sử dụng `nullValue` kiểm tra explicit null, không đại diện cho trường hợp chuỗi. Nếu API cho phép hai nhánh theo state, cần thiết kế đủ tình huống có ý nghĩa thay vì hy vọng một ví dụ bảo vệ tất cả.

### 9.2. Coi null là wildcard

Một lỗi phổ biến là viết ví dụ body có `"displayName": null` và nghĩ rằng điều đó cho phép bất kỳ kiểu nào, kể cả key bị thiếu. Null là một giá trị JSON cụ thể. Matcher mặc định và cách mô tả null của Pact phải được hiểu đúng: **null không tự trở thành “anything”**.

### 9.3. Tưởng “không đưa vào pact” nghĩa là kiểm tra vắng mặt

Với response Pact, các trường ngoài contract thường được chấp nhận. Vì vậy, bỏ key khỏi expected body không phải một assertion phủ định đáng tin cậy. Khi **bắt buộc key không tồn tại**, dùng kiểm tra presence ở provider response JSON thực hoặc validator/schema phù hợp, đồng thời giữ Pact để xác minh tương tác consumer.

### 9.4. Kiểm tra DB null rồi kết luận response chứa JSON null

Trạng thái database, object trong bộ nhớ và JSON trên wire là ba lớp khác nhau. DB column = SQL NULL không chứng minh HTTP response sẽ có `"field": null`; Jackson có thể bỏ key. Trong Pact provider verification, hãy để test đi qua đường serialization thực hoặc dùng cách tạo response sát runtime để thấy lỗi.

### 9.5. Sửa matcher quá lỏng để test xanh

Nếu contract thực sự yêu cầu `displayName` null nhưng provider bỏ key, sửa contract bằng cách bỏ luôn field có thể khiến provider verification xanh do matching response linh hoạt. Việc đó **thay đổi ràng buộc**, không sửa behavior của provider. Chỉ bỏ yêu cầu khi consumer thực tế không phụ thuộc trạng thái hiện diện nữa và thay đổi đã được thống nhất.

## 10. Hợp đồng message cũng có absent và null

Vấn đề này không chỉ thuộc HTTP. Với sự kiện Kafka, ví dụ:

```json
{
  "eventType": "UserUpdated",
  "userId": "U-17",
  "changes": {}
}
```

khác với:

```json
{
  "eventType": "UserUpdated",
  "userId": "U-17",
  "changes": {
    "displayName": null
  }
}
```

Nếu consumer hiểu `changes` là tập trường được thay đổi, sự vắng mặt của `displayName` có thể có nghĩa “không có thay đổi liên quan tên”; giá trị `null` có thể có nghĩa “tên bị xóa”. Đây là quy ước của **event schema** cần được công bố và xác minh rõ. Producer kiểm thử chỉ rằng “đã publish message” là chưa đủ.

Với Pact message contract:

- Consumer khai báo những thành phần payload/metadata mà nó cần từ producer.
- Producer/provider verification phải xác minh message thực sự tạo ra đáp ứng hợp đồng.
- Với yêu cầu **explicit null**, mô tả null tường minh trong payload kỳ vọng.
- Với yêu cầu **field tuyệt đối không được có**, đừng mặc định việc bỏ field khỏi Pact payload đã đủ để kiểm tra phủ định; bổ sung test producer kiểm tra JSON thực và điều kiện event.
- Test với broker thật vẫn cần thiết khi topic, key, headers, partition, retry hoặc thứ tự giao nhận là một phần hành vi hệ thống.

Nếu hệ thống dùng Avro, Protobuf hay JSON Schema, quy tắc “field optional”, “nullable”, default và missing có thể khác nhau giữa từng schema format. Không áp đặt quy tắc của JSON nguyên bản lên mọi dạng wire encoding. Khi các producer/consumer ở những phiên bản khác nhau cùng chạy, cần kiểm tra tương thích schema **và** nghĩa nghiệp vụ của event.

## 11. Thiết kế các provider state và test case tách biệt

Đối với `GET /api/users/{id}`, nên định nghĩa các state phản ánh dữ liệu thực:

| Provider state | JSON mà provider phải phát | Kỳ vọng của consumer |
|---|---|---|
| `user exists with a display name` | `"displayName":"An"` | Render tên thật |
| `user exists with an unknown display name` | `"displayName":null` | Hiển thị “Chưa đặt tên” |
| `viewer must not receive sensitiveComment` | Không có key `sensitiveComment` | Không lộ field; kiểm tra bằng provider test riêng |

Bài kiểm thử provider nên tự chuẩn bị dữ liệu cho từng state rồi xác minh **HTTP response thực**. Tránh dùng fixture tồn tại sẵn không ổn định hoặc thứ tự chạy test, vì một giá trị null bị Jackson bỏ key có thể chỉ lộ ra ở state không có tên.

Phân tách trách nhiệm:

```mermaid
flowchart TD
  A["Consumer Pact test: diễn tả yêu cầu có ý nghĩa"]
  B["Pact file / Pact Broker"]
  C["Provider verification: status, body và matching rules"]
  D["Provider test bổ sung: key thực sự phải vắng mặt"]
  E["CI/CD: đánh giá kết quả theo phiên bản"]
  A --> B --> C --> E
  D --> E
```

Trong Pact Broker, pact được publish kèm phiên bản consumer; verification result gắn với phiên bản provider. Kiểm tra khả năng triển khai (ví dụ `can-i-deploy`) chỉ có giá trị khi hai bên ghi nhận đúng version và trạng thái đã triển khai. Provider test bổ sung về absence cần được nối vào pipeline chất lượng của provider để việc Pact pass không che khuất quy tắc phủ định.

## 12. Checklist trước khi chốt một matching rule

Khi gặp một field có thể thiếu hoặc null, hãy đặt câu hỏi theo thứ tự:

1. **Field có bắt buộc xuất hiện không?** Đừng nhầm với việc field có cần non-null hay không.
2. **Nếu xuất hiện, null có hợp lệ không?** Có khác với chuỗi rỗng, mảng rỗng, 0 hoặc false không?
3. **Consumer dùng trạng thái này thế nào?** Hiển thị, cập nhật, xóa, giữ nguyên hay báo lỗi?
4. **Matcher Pact có diễn đạt đúng điều kiện cần không?** `nullValue` diễn đạt explicit null; `stringType` diễn đạt kiểu chuỗi; omission ở response không mặc định diễn đạt phải vắng mặt.
5. **Đã xem JSON trên wire chưa?** Đọc JSON tree/HTTP payload thay vì chỉ đọc DTO đã deserialize.
6. **Jackson có cấu hình bỏ null/empty không?** Kiểm tra annotation và serializer ở provider.
7. **Có tình huống cần kiểm tra phủ định không?** Dùng provider test bảo đảm key không tồn tại, nếu đây là yêu cầu bắt buộc.
8. **Đã thiết kế provider state cho từng nhánh chưa?** Dữ liệu phải tách biệt và lặp lại được.
9. **Thay đổi absent ↔ null có ảnh hưởng consumer cũ không?** Nếu có, xem đây là nguy cơ breaking change, kiểm tra contract ở các phiên bản đang hoạt động.
10. **Pipeline đã chạy và ghi nhận verification theo phiên bản chưa?** Pact file tồn tại nhưng chưa được provider verify chưa chứng minh tương thích.

## 13. Bài tập vận dụng

Giả sử API của `profile-service` quy định:

- Với người dùng `U-17` chưa có tên: response bắt buộc chứa `"displayName": null`.
- Với người dùng `U-18` đã có tên: response chứa chuỗi.
- Khi người dùng `viewer` truy cập, `privateComment` tuyệt đối không được có trong response.

Bạn nhận được ba response sau:

**A**

```json
{"userId":"U-17"}
```

**B**

```json
{"userId":"U-18","displayName":"An"}
```

**C**

```json
{"userId":"U-17","displayName":null,"privateComment":null}
```

**Câu hỏi 1.** Response A có đáp ứng hợp đồng của U-17 không?

Không. API yêu cầu `displayName` **hiện diện** với giá trị null, nhưng A thiếu key. DTO Java có thể vẫn có `displayName == null`, do đó cần kiểm tra trên JSON thực hoặc Pact interaction yêu cầu null.

**Câu hỏi 2.** Response B nên dùng matcher Pact nào cho `displayName`?

Nếu chỉ cần kiểu chuỗi, có thể dùng `stringType` và giá trị mẫu. Nếu giá trị rỗng không hợp lệ hoặc có ràng buộc định dạng, cần kiểm tra bổ sung; type matcher đơn thuần không diễn đạt đầy đủ điều kiện đó.

**Câu hỏi 3.** Response C có vi phạm yêu cầu của viewer không? Nếu hợp đồng Pact response chỉ không nhắc `privateComment`, Pact có chắc chắn phát hiện không?

C vi phạm vì key `privateComment` vẫn tồn tại, dù giá trị là null. Pact response matching thông thường có thể chấp nhận extra fields, vì vậy không nên trông chờ vào việc bỏ key khỏi body kỳ vọng. Cần provider test kiểm tra `!root.has("privateComment")` trên JSON thực.

**Câu hỏi 4.** Một người đề xuất thêm `@JsonInclude(NON_NULL)` toàn cục để giải quyết C. Có an toàn không?

Không đủ cơ sở. Cấu hình đó có thể loại bỏ `privateComment` null, nhưng cũng làm `displayName` null ở U-17 biến thành **absent**, tạo lỗi mới đối với yêu cầu bắt buộc của U-17. Cần thiết kế DTO/serializer theo đúng hợp đồng của từng field, kiểm tra phân quyền không dựa duy nhất vào giá trị null, và có test cho cả ba trạng thái.

## Kết luận

**Absent là không có khóa; explicit null là có khóa với giá trị JSON null.** Đây là hai điều kiện khác nhau và đôi khi mang ý nghĩa nghiệp vụ hoàn toàn khác nhau. Trong Pact, khai báo một field null có thể bảo vệ yêu cầu explicit null. Nhưng **bỏ field khỏi response body kỳ vọng thường không phải assertion rằng provider không được trả field đó**, vì matching response của Pact thường chấp nhận dữ liệu bổ sung.

Để có bằng chứng tương thích đáng tin cậy, hãy kết hợp Pact consumer/provider verification với việc kiểm tra JSON sau serialization bằng Jackson hoặc provider test thích hợp khi absence là quy tắc bắt buộc. Quản lý các tương tác theo provider state, gắn hợp đồng và kết quả xác minh với phiên bản trong Pact Broker, đồng thời xử lý thay đổi absent ↔ null như thay đổi có thể phá vỡ tích hợp nếu consumer còn phụ thuộc vào sự khác biệt đó.

