# JSON field naming, unknown field, missing field và null

## 1. Bối cảnh: HTTP thành công chưa chắc dữ liệu đã đúng hợp đồng

Bài thuộc chương **Hợp đồng và dữ liệu** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module hướng tới thiết kế HTTP client đáng tin cậy, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry, quản lý kết nối và kiểm thử lỗi mạng. Với API trao đổi JSON, ngoài tính sẵn sàng của kết nối, client còn cần hiểu chính xác **tên field, field không biết, field bị thiếu và giá trị null**.

Một REST API của đối tác có thể trả HTTP 200 nhưng đổi tên `customerId` thành `customer_id`, bỏ trường `creditLimit` hoặc bổ sung trường `riskScore`. Nếu DTO giải mã sai, ứng dụng có thể âm thầm nhận `null`, số 0 hoặc giá trị mặc định rồi ra quyết định nghiệp vụ không đúng. Ngược lại, một client từ chối mọi field mới cũng có thể làm hệ thống gãy khi server chỉ triển khai một thay đổi mở rộng tương thích.

Ví dụ một response:

```json
{
  "customer_id": "cus-17",
  "display_name": "An",
  "credit_limit_minor": null,
  "segment": "STANDARD",
  "risk_score": 37
}
```

Cần trả lời được:

- `customer_id` phải đi vào Java property nào?
- `risk_score` chưa có trong DTO thì bỏ qua, giữ lại hay coi là lỗi?
- `credit_limit_minor: null` có nghĩa “chưa biết”, “không áp dụng”, “xóa giá trị”, hay response không hợp lệ?
- Nếu `credit_limit_minor` **vắng mặt hoàn toàn**, có được coi giống `null` không?
- Khi PATCH một customer, bỏ `display_name` và gửi `"display_name": null` có phải hai hành động khác nhau?
- Một field bắt buộc bị thiếu, nhưng JSON parser vẫn tạo DTO với `null`, có nên gọi request là thành công?

**Mục tiêu:** hiểu các trạng thái của dữ liệu JSON ở ranh giới HTTP và biến chúng thành quy tắc kiểm tra hợp đồng, không chỉ thành các annotation để “deserialize cho chạy”.

Sau bài học, bạn có thể:

1. Ánh xạ chính xác camelCase, snake_case và tên field riêng bằng Jackson.
2. Dùng `@JsonProperty`, `@JsonNaming` và `@JsonAlias` đúng vai trò, hạn chế breaking changes khi đổi tên.
3. Chọn strict/tolerant handling cho **unknown fields** theo từng API và mức độ rủi ro.
4. Phân biệt **missing**, **explicit null**, **empty value** và **default value**.
5. Hiểu vì sao Java record/primitive/Optional đôi khi làm mất thông tin về presence.
6. Thiết kế CREATE/PUT/PATCH, đặc biệt JSON Merge Patch, mà không cập nhật nhầm dữ liệu.
7. Kết hợp Jackson với Spring RestClient, WebClient và JDK HttpClient có xử lý status, kích thước và lỗi rõ ràng.
8. Viết contract tests cho thay đổi schema, null và unknown properties.

**Phạm vi:** Java 17+, Spring Framework 6.x/Spring Boot 3.x và Jackson 2.x làm ví dụ. Cấu hình codec và hành vi mặc định có thể thay đổi theo Spring/Jackson version hoặc custom configuration của dự án; cần kiểm tra dependency/BOM cụ thể. Các đoạn code tập trung vào ý nghĩa hợp đồng, không thay thế xác thực và phân quyền của HTTP API.

## 2. JSON field naming là một phần của hợp đồng công khai

JSON object chứa các cặp **tên field → giá trị**; tên field là chuỗi và phân biệt hoa/thường. `"customerId"`, `"customer_id"` và `"CustomerId"` là ba tên khác nhau theo cú pháp JSON. Backend có thể cấu hình mapper linh hoạt, nhưng không nên coi chúng tự động tương đương.

Ví dụ:

```json
{
  "customerId": "cus-17",
  "createdAt": "2026-12-10T08:00:00Z",
  "accountStatus": "ACTIVE"
}
```

và:

```json
{
  "customer_id": "cus-17",
  "created_at": "2026-12-10T08:00:00Z",
  "account_status": "ACTIVE"
}
```

Hai payload có nội dung tương tự về nghĩa, nhưng **không phải cùng một JSON contract** nếu client/server chưa thỏa thuận alias hoặc naming policy.

### 2.1. Những kiểu đặt tên thường thấy

| Kiểu | Field ví dụ | Ghi chú |
|---|---|---|
| camelCase | `customerId`, `createdAt` | Phổ biến trong JavaScript và nhiều JSON API |
| snake_case | `customer_id`, `created_at` | Phổ biến trong nhiều REST API |
| PascalCase | `CustomerId`, `CreatedAt` | Có trong một số hệ sinh thái/legacy API |
| kebab-case | `customer-id`, `created-at` | Cần mapping cụ thể, không phải Java identifier |
| Tên công bố đặc biệt | `@type`, `X-Request-ID` | Thường cần `@JsonProperty` hoặc cấu hình riêng |

**Không suy field name từ tên biến nội bộ như một cam kết API lâu dài.** Nếu Java đổi tên property khi refactor, serialization mặc định có thể vô tình đổi JSON contract. Với dữ liệu trao đổi lâu dài, nên có API DTO và golden fixtures hoặc schema tests bảo vệ wire format.

### 2.2. Mặc định Java property và JSON property

Ví dụ Java record:

```java
public record CustomerDto(
        String customerId,
        String displayName,
        Long creditLimitMinor
) {}
```

Nếu mapper dùng naming mặc định tương ứng tên property, JSON sẽ dùng các tên như `customerId`, `displayName` và `creditLimitMinor`. Khi upstream trả `customer_id`, mapper không nhất thiết hiểu rằng nó là `customerId`. Tùy chế độ xử lý unknown field, dữ liệu có thể bị bỏ qua hoặc phát sinh lỗi, và field đích có thể là `null`.

**Một field bị map sai mà nhận null** là tình huống nguy hiểm: lỗi hợp đồng đã bị biến thành “dữ liệu không có”. Vì vậy DTO cho trường bắt buộc phải được validate sau khi deserialize, không chỉ dựa vào parser.

## 3. Jackson: @JsonProperty, @JsonNaming và @JsonAlias

Jackson cho phép tách tên property Java khỏi tên field JSON.

### 3.1. @JsonProperty: tên wire format tường minh

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public record CustomerDto(
        @JsonProperty("customer_id") String customerId,
        @JsonProperty("display_name") String displayName,
        @JsonProperty("credit_limit_minor") Long creditLimitMinor
) {}
```

Payload sau có thể được map đúng vào record:

```json
{
  "customer_id": "cus-17",
  "display_name": "An",
  "credit_limit_minor": 250000
}
```

Khi serialize lại, Jackson cũng thường dùng những tên được khai báo qua `@JsonProperty`. Điều này hữu ích khi external contract khác với naming convention của Java.

**Khi nào dùng:** API có ít field đặc biệt, một số tên không theo convention chung, hoặc cần khóa tên field công khai để refactor Java không làm đổi wire format.

### 3.2. @JsonNaming: áp dụng quy tắc toàn DTO

Nếu API nhất quán dùng snake_case, không cần gắn annotation trên mọi field:

```java
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.annotation.JsonNaming;

@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public record CustomerDto(
        String customerId,
        String displayName,
        Long creditLimitMinor
) {}
```

Với cấu hình này, tên JSON tương ứng là `customer_id`, `display_name` và `credit_limit_minor`.

**Cẩn thận với bất thường:** Một field API có tên `eTag`, `URLValue` hoặc tên riêng không tuân đúng snake_case dự kiến cần test JSON thực tế; naming strategy không thay thế contract specification. Nếu một property có `@JsonProperty("legacyCode")` tường minh, annotation có thể là tên công bố riêng, không nhất thiết bị chiến lược naming biến đổi theo mong muốn của người viết.

### 3.3. @JsonAlias: hỗ trợ tên cũ khi *đọc*

Giả sử upstream chuyển từ `displayName` sang `display_name`, và trong giai đoạn chuyển đổi có thể gửi cả hai kiểu.

```java
import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;

public record CustomerDto(
        @JsonProperty("customer_id") String customerId,
        @JsonProperty("display_name")
        @JsonAlias({"displayName", "name"})
        String displayName
) {}
```

Ở đây:

- Khi **deserialize**, `display_name`, `displayName` hoặc `name` đều có thể đi vào property `displayName`.
- Khi **serialize**, tên canonical được công bố là `display_name`. `@JsonAlias` không có nhiệm vụ phát nhiều tên ra JSON.
- `@JsonAlias` hỗ trợ migration, nhưng không tự kiểm tra nội dung hai alias có mâu thuẫn.

Nếu payload đồng thời chứa:

```json
{
  "display_name": "An",
  "displayName": "Binh"
}
```

thì client **không nên phụ thuộc vào “field xuất hiện cuối thắng”** để quyết định sự thật nghiệp vụ. Hợp đồng tốt nên cấm alias đồng thời hoặc kiểm tra chúng phải có cùng giá trị. Với đối tượng có ảnh hưởng quyền/tiền, reject payload mâu thuẫn thay vì đoán.

### 3.4. So sánh ba annotation

| Annotation | Vai trò chính | Ghi chú khi evolve API |
|---|---|---|
| `@JsonProperty("wire_name")` | Khóa tên property công bố | Có thể ảnh hưởng cả đọc và ghi |
| `@JsonNaming(...)` | Đặt naming strategy cho DTO | Tốt với contract đồng nhất theo convention |
| `@JsonAlias({...})` | Nhận tên khác khi đọc | Hữu ích cho migration, không đổi tên khi serialize |
| `@JsonIgnoreProperties(ignoreUnknown = true)` | Cho phép bỏ các field không được DTO khai báo | Chỉ nên bật khi hợp đồng cho phép mở rộng |

Không lạm dụng alias toàn cục và chế độ “case insensitive” để sửa mọi lỗi schema: chúng có thể che trường bị đặt nhầm tên và tạo ambiguity. Ưu tiên canonical name và compatibility window có hạn.

## 4. Unknown field: server biết nhưng client chưa biết

**Unknown field** là tên field có trong JSON nhưng DTO/schema consumer không nhận diện. Ví dụ client cũ hiểu:

```json
{
  "customer_id": "cus-17",
  "display_name": "An"
}
```

Server mới bổ sung `risk_score`:

```json
{
  "customer_id": "cus-17",
  "display_name": "An",
  "risk_score": 37
}
```

Đây có thể là **thay đổi mở rộng tương thích** nếu client được phép bỏ qua field mới và hai field cũ không đổi nghĩa. Nhưng nếu server đổi `display_name` thành `full_name` và bỏ tên cũ, việc client bỏ qua unknown field có thể khiến `displayName == null` — **không phải tương thích**.

### 4.1. Tolerant reader cho response mở rộng

Ví dụ Jackson:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonIgnoreProperties(ignoreUnknown = true)
public record CustomerResponse(
        @JsonProperty("customer_id") String customerId,
        @JsonProperty("display_name") String displayName
) {}
```

`risk_score` sẽ được bỏ qua với DTO này. Đây là lựa chọn phổ biến khi:

- API công bố rằng có thể bổ sung field mới không ảnh hưởng field cũ.
- Client chỉ dùng các field được định nghĩa và đã validate.
- Unknown field không phải tín hiệu thiếu quyền hoặc thay đổi semantics quan trọng.

**Đừng dùng `ignoreUnknown=true` để bỏ qua mọi lỗi dữ liệu.** Nếu field bắt buộc bị đổi tên và trở thành `null`, phải có validation ở tầng DTO/domain phát hiện.

### 4.2. Strict reader cho contract chặt hoặc input nhạy cảm

Jackson có cấu hình `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES`. Có thể bật cho một `ObjectReader` cụ thể:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;

ObjectMapper mapper = new ObjectMapper();

// DTO minh họa cho strict reader KHÔNG ignore unknown properties.
record StrictCustomer(String customerId) {}

ObjectReader strictReader = mapper
        .readerFor(StrictCustomer.class)
        .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

// Throws UnrecognizedPropertyException vì futureField không có trong DTO.
strictReader.readValue("{\"customerId\":\"cus-17\",\"futureField\":1}");
```

**Chú ý:** Nếu DTO đã gắn `@JsonIgnoreProperties(ignoreUnknown = true)`, annotation đó cho phép bỏ field lạ và cấu hình reader ở trên không phải cách cưỡng ép DTO trở thành strict. Để minh họa strict thật, dùng DTO **không** có annotation ignoreUnknown và kiểm thử một field lạ phải gây lỗi.

Khi chọn strict:

- Phù hợp với nội bộ giữa các dịch vụ có hợp đồng đóng, dữ liệu có khả năng ảnh hưởng an toàn hoặc cần phát hiện drift sớm.
- Có thể làm client gãy nếu phía server thêm một field không ảnh hưởng gì mà không phối hợp.
- Không thay thế schema validation, input allowlist hay authorization.

Tolerant và strict **không có một mặc định đúng cho mọi API**. Chọn ở ranh giới và ghi thành contract test.

### 4.3. Cẩn thận khi áp dụng ObjectMapper toàn cục

Trong Spring Boot, `ObjectMapper` và HTTP message converters/codecs có thể đã được framework hoặc ứng dụng cấu hình. Không tự tin đoán giá trị mặc định `FAIL_ON_UNKNOWN_PROPERTIES` trên một hệ thống đã custom.

Một thay đổi toàn cục có thể:

- Khiến một client upstream trở nên strict bất ngờ.
- Khiến một API nhận input user trở nên permissive ngoài ý muốn.
- Thay đổi cách map enum, datetime, Optional và null của mọi endpoint.

Nếu các upstream có chính sách khác nhau, tạo `ObjectReader`/`ObjectMapper` theo từng integration hoặc cấu hình codec riêng một cách có kiểm soát. `ObjectMapper` nên được cấu hình hoàn chỉnh **trước khi chia sẻ**, không bật/tắt feature trên singleton trong lúc nhiều requests đang chạy. `ObjectReader` là lựa chọn tái sử dụng bất biến theo operation/type.

### 4.4. Unknown field ở object lồng nhau

Payload:

```json
{
  "customer_id": "cus-17",
  "billing_address": {
    "city": "Da Nang",
    "country_code": "VN",
    "new_delivery_zone": "ZONE-3"
  }
}
```

Nếu field lạ nằm trong `billing_address`, strict/tolerant handling còn phụ thuộc cách DTO lồng nhau được khai báo. Annotation ở DTO cha không nhất thiết biến mọi type con thành permissive theo cách bạn kỳ vọng. Kiểm thử từng object lồng nhau có ý nghĩa nghiệp vụ, không chỉ root-level unknown fields.

### 4.5. Unknown field khác hoàn toàn “có quyền ghi field”

Đặc biệt với inbound JSON vào API do server sở hữu, để parser nhận thêm field rồi copy thẳng vào entity (mass assignment) có thể mở đường cho caller đặt `role`, `tenant_id`, `balance` hoặc `is_admin` trái phép.

- Dùng request DTO chỉ liệt kê field được phép nhập.
- Validate đúng loại dữ liệu và phạm vi quyền.
- Không bind thẳng input vào database entity chứa các trường nhạy cảm.
- Unknown field nên bị reject hoặc bỏ qua **theo chính sách rõ ràng**, không dùng làm đường đi để ghi những thuộc tính nội bộ.
- Xác thực/ủy quyền không dựa trên `tenant_id` hoặc `user_id` do JSON payload tự khai.

## 5. Missing, explicit null và giá trị bình thường là ba trạng thái khác nhau

Cùng một field `nickname` có thể xuất hiện dưới ba dạng:

```json
{}
```

```json
{"nickname": null}
```

```json
{"nickname": "An"}
```

Ở cấp JSON object:

| Trạng thái | JSON | Ý nghĩa có thể có theo contract |
|---|---|---|
| **Missing** | `{}` | Client không cung cấp field; server không công bố giá trị; hoặc field chưa có ở API version cũ |
| **Explicit null** | `{"nickname": null}` | Có chủ đích nói “không có giá trị”, “xóa”, “chưa biết” hoặc lỗi nếu field bắt buộc |
| **Present value** | `{"nickname": "An"}` | Có giá trị cụ thể cần kiểm tra type/constraints |

Ngoài ra còn có các giá trị **không phải null** nhưng dễ bị nhầm:

```json
{"nickname": ""}
{"tags": []}
{"active": false}
{"quantity": 0}
{"settings": {}}
```

Chuỗi rỗng, mảng rỗng, boolean false, số 0 và object rỗng là **các giá trị hiện diện**. Không tự coi chúng là missing hoặc null trừ khi contract có quy tắc chuyển đổi riêng.

### 5.1. Vì sao DTO Java thường làm mất sự khác biệt?

```java
public record CustomerInput(
        String nickname,
        Integer quantity
) {}
```

Khi Jackson deserialize JSON `{}` và `{"nickname": null}` vào record trên, `nickname` thường đều là `null` theo cấu hình mặc định tương ứng. Từ object kết quả, bạn **không còn biết field có được gửi hay không**.

Nếu chuyển `quantity` thành `int`:

```java
public record CustomerInput(String nickname, int quantity) {}
```

một field số **missing** có thể nhận giá trị mặc định `0`; explicit null cũng có thể bị chuyển thành default primitive theo cấu hình Jackson. Hành vi null với primitive có thể được làm nghiêm bằng `FAIL_ON_NULL_FOR_PRIMITIVES`, nhưng vấn đề missing vẫn cần kiểm tra presence/required.

**Không dùng primitive hoặc default value để chứng minh client thực sự gửi field.** Nếu quantity bắt buộc, dùng DTO và validation/JSON schema kiểm tra presence rõ ràng.

### 5.2. Ma trận hành vi cần phân biệt

| JSON đầu vào | Java field thường nhận | Điều bị mất nếu chỉ nhìn DTO |
|---|---|---|
| `{}` với `String nickname` | `null` | Không biết field thiếu hay explicit null |
| `{"nickname":null}` | `null` | Không biết caller đã có chủ ý gửi null |
| `{"nickname":""}` | `""` | Có field, nhưng có thể không hợp lệ theo domain |
| `{}` với `int quantity` | `0` | Không biết field thiếu hay thật sự bằng 0 |
| `{"quantity":0}` | `0` | Có giá trị hợp lệ hoặc không, tùy business |
| `{"tags":[]}` | List rỗng | Chủ ý không có phần tử, khác missing |
| `{"tags":null}` | `null` | Nếu nullable, vẫn khác list rỗng |
| `{"enabled":false}` | `false` / `Boolean.FALSE` | Không phải missing |

Jackson modules, constructors, builders, field initializers, custom deserializers và annotations có thể thay đổi các giá trị thực tế. **Đừng suy ra hợp đồng từ “DTO hiện tại deserializes ra gì”.** Thiết kế semantics trước rồi chọn mapping thích hợp.

## 6. JsonNode: quan sát trực tiếp presence trước khi map thành DTO

Khi cần phân biệt missing và explicit null, Jackson tree model là lựa chọn đơn giản và minh bạch:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

JsonNode a = mapper.readTree("{}");
JsonNode b = mapper.readTree("{\"nickname\":null}");
JsonNode c = mapper.readTree("{\"nickname\":\"An\"}");

System.out.println(a.has("nickname"));           // false
System.out.println(b.has("nickname"));           // true
System.out.println(b.hasNonNull("nickname"));    // false
System.out.println(b.get("nickname").isNull());  // true
System.out.println(c.get("nickname").asText());  // An
```

Những phương thức cần hiểu:

- `node.has("x")`: true nếu object có property x, **kể cả giá trị là JSON null**.
- `node.hasNonNull("x")`: true nếu property tồn tại và không phải JSON null.
- `node.get("x")`: trả Java `null` khi field không tồn tại; trả `NullNode` khi JSON field tồn tại với giá trị `null`.
- `node.path("x")`: trả `MissingNode` nếu field không tồn tại; tránh gọi `isNull()` trên `MissingNode` rồi hiểu nhầm như explicit null.
- `node.isNull()` chỉ kiểm tra node là JSON null.
- `node.isMissingNode()` kiểm tra node biểu diễn trường không tồn tại.

**Kiểm tra type trước khi chuyển đổi.** Một số accessor như `asText()` hoặc `asInt()` có logic chuyển đổi và giá trị mặc định có thể che dữ liệu sai type. Với hợp đồng nghiêm, dùng `isTextual()`, `isNumber()`, `canConvertToLong()`… rồi mới lấy giá trị.

### 6.1. Hàm đọc three-state field cho PATCH

Ví dụ sau biểu diễn ba trạng thái một cách tường minh:

```java
import com.fasterxml.jackson.databind.JsonNode;

public final class PatchFields {

public record FieldChange<T>(boolean present, T value) {}

public static FieldChange<String> nicknameChange(JsonNode patch) {
    if (patch == null || !patch.isObject()) {
        throw new IllegalArgumentException("PATCH body must be an object");
    }

    JsonNode node = patch.get("nickname");

    if (node == null) {
        // Missing: không yêu cầu thay đổi nickname.
        return new FieldChange<>(false, null);
    }
    if (node.isNull()) {
        // Explicit null: người gọi yêu cầu xóa nickname.
        return new FieldChange<>(true, null);
    }
    if (!node.isTextual()) {
        throw new IllegalArgumentException(
                "nickname must be a string or null");
    }
    return new FieldChange<>(true, node.textValue());
}
}
```

Kết quả:

| Payload | `present` | `value` | Hành động minh họa |
|---|---|---|---|
| `{}` | false | null | Giữ nguyên nickname |
| `{"nickname":null}` | true | null | Xóa nickname nếu quyền/contract cho phép |
| `{"nickname":"An"}` | true | "An" | Cập nhật nickname |

Nếu business không cho xóa nickname, nhánh explicit null phải trả lỗi validation (ví dụ 422 theo API contract), **không tự âm thầm bỏ qua null**.

### 6.2. Missing ở object lồng nhau

```json
{"profile":{}}
```

khác với:

```json
{"profile":{"nickname":null}}
```

và:

```json
{"profile":null}
```

Đừng chỉ kiểm tra `root.path("profile").path("nickname")` rồi mặc định mọi `MissingNode` có cùng ý nghĩa. Với nested patch, cần phân biệt **parent object vắng mặt**, **parent null** và **child field vắng mặt**. Khi dùng JSON Merge Patch, parent null xóa cả member profile; child nickname null có thể chỉ xóa nickname.

## 7. Required field không đồng nghĩa non-null hay non-empty

Một field có thể được yêu cầu phải xuất hiện, nhưng vẫn cho phép null:

```json
{
  "type": "object",
  "properties": {
    "nickname": {
      "type": ["string", "null"]
    },
    "quantity": {
      "type": "integer",
      "minimum": 0
    }
  },
  "required": ["quantity"]
}
```

Trong JSON Schema, `required` kiểm tra **property có hiện diện trong object hay không**. `"type": "integer"` không chấp nhận null. Ngược lại, `nickname` ở trên không required nhưng khi xuất hiện có thể là string hoặc null.

| Quy tắc | Payload ví dụ | Hợp lệ? |
|---|---|---|
| `quantity` required, type integer | `{}` | Không: missing |
| `quantity` required, type integer | `{"quantity":null}` | Không: sai type |
| `quantity` required, type integer | `{"quantity":0}` | Có: số 0 là giá trị |
| `nickname` optional, string/null | `{}` | Có |
| `nickname` optional, string/null | `{"nickname":null}` | Có |
| `nickname` optional, string/null | `{"nickname":7}` | Không |

**Chú ý khi dùng Jackson:** `@JsonProperty(required = true)` và feature liên quan creator properties không tự đóng vai trò một hệ JSON Schema + business validation đầy đủ. Trên một số loại creator/record, annotation có thể khiến Jackson kiểm tra field thiếu; trên những kiểu property khác, hành vi khác nhau theo phiên bản/cấu hình. Ngay cả khi field **có mặt**, annotation này không tự bảo đảm giá trị khác null hoặc chuỗi không rỗng.

### 7.1. Jackson flags và annotations liên quan

| Công cụ | Vai trò | Giới hạn |
|---|---|---|
| `FAIL_ON_MISSING_CREATOR_PROPERTIES` | Báo lỗi với creator argument bị thiếu theo cấu hình | Không bao phủ mọi property của mọi DTO |
| `FAIL_ON_NULL_CREATOR_PROPERTIES` | Báo lỗi với creator argument null theo cấu hình | Không thay thế validation nghiệp vụ |
| `FAIL_ON_NULL_FOR_PRIMITIVES` | Không âm thầm map JSON null sang default của primitive | Không bảo đảm field primitive không bị missing |
| `@JsonSetter(nulls = Nulls.FAIL)` | Từ chối explicit null ở setter/property phù hợp | Không tự phát hiện field missing |
| `@JsonSetter(nulls = Nulls.SKIP)` | Bỏ qua setter khi gặp null | Có thể cố ý hoặc vô ý đồng nhất null với missing |
| `@JsonInclude(NON_NULL)` | Khi serialize, bỏ property Java null | Tác động **output**, không phải input required |
| `@NotNull` / `@NotBlank` | Bean Validation constraints | Cần chủ động tích hợp/chạy validation phù hợp |

Không đặt `Nulls.SKIP` cho PATCH nếu null phải có nghĩa “clear”. Nó sẽ làm request `{"nickname":null}` bị bỏ qua và có thể khiến người dùng không thể xóa dữ liệu.

### 7.2. Deserialization không tự chạy Bean Validation

Ví dụ:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PositiveOrZero;

public record CreateCustomerRequest(
        @NotBlank String displayName,
        @NotNull @PositiveOrZero Long creditLimitMinor
) {}
```

Các annotation này chỉ có hiệu lực khi Bean Validation được gọi, chẳng hạn `@Valid` ở Spring MVC controller có validation provider được cấu hình, hoặc khi client chủ động gọi `Validator.validate(dto)`. Gọi `ObjectMapper.readValue(...)` thuần túy **không tự động kích hoạt** Bean Validation.

Đối với outbound HTTP client, sau khi deserialize response, kiểm tra các invariants mà business cần: customer ID không rỗng, currency code hợp lệ, amount không âm, enum hợp lệ, tenant/audience nhất quán. Nếu response invalid, đó là **contract/data error** cần log và đo riêng, không phải giá trị mặc định để tiếp tục giao dịch.

## 8. CREATE, PUT và PATCH cần semantics khác nhau

Cùng một DTO có thể không phù hợp cho mọi HTTP method.

| Operation | Semantics dữ liệu thường gặp | Missing/null cần được định nghĩa |
|---|---|---|
| POST create | Tạo một resource với các trường đầu vào | Missing required bị reject; null chỉ được chấp nhận nếu nullable |
| PUT replace | Thay thế representation theo hợp đồng | Missing có thể mang nghĩa không tồn tại/reset ở representation mới; không mặc định “giữ nguyên” |
| PATCH partial | Áp các thay đổi cụ thể | Missing thường không thay đổi; explicit null tùy patch format có thể xóa member |
| GET response | Trả representation đã được server công bố | Missing có thể là field tùy chọn/version cũ; null là trạng thái riêng theo contract |
| Event payload | Gửi dữ liệu sự kiện/version | Thiếu field bắt buộc phải phân biệt với có mặt nhưng null |

**Không dùng “PATCH = deserialize DTO có null rồi chỉ cập nhật non-null fields” như quy tắc phổ quát.** Với cách đó, người dùng không thể diễn đạt “xóa nickname”. Nếu yêu cầu không cho xóa, hãy ghi rõ null bị reject; nếu có xóa, phải giữ được presence.

### 8.1. JSON Merge Patch: missing giữ nguyên, null xóa member

JSON Merge Patch (`application/merge-patch+json`, RFC 7396) có semantics cụ thể. Giả sử representation ban đầu:

```json
{
  "display_name": "An",
  "nickname": "Annie",
  "address": {
    "city": "Ha Noi",
    "postal_code": "100000"
  },
  "tags": ["retail", "priority"]
}
```

Request:

```http
PATCH /customers/cus-17 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "customer-v7"

{
  "nickname": null,
  "address": {
    "city": "Da Nang"
  },
  "tags": []
}
```

Kết quả Merge Patch theo cấu trúc:

```json
{
  "display_name": "An",
  "address": {
    "city": "Da Nang",
    "postal_code": "100000"
  },
  "tags": []
}
```

Ở đây:

- `display_name` **missing** trong patch nên giữ nguyên.
- `nickname: null` yêu cầu **xóa member nickname**, không phải lưu JSON null vào member đó theo semantics Merge Patch.
- `address.city` đổi; `address.postal_code` giữ nguyên.
- `tags: []` thay toàn bộ array bằng mảng rỗng; Merge Patch **không merge theo từng phần tử array**.
- `If-Match` có thể bảo vệ concurrent update nếu server hỗ trợ ETag/precondition. Nếu resource đã thay đổi, server có thể trả 412 thay vì ghi đè.

**Tùy domain, “xóa member” trong JSON representation có thể được ánh xạ thành null ở database**, nhưng đó là quyết định của ứng dụng. Nếu một field bắt buộc không được xóa, server phải validate và trả lỗi; không vì Merge Patch nói “remove” mà bỏ qua business rule.

### 8.2. JSON Patch là định dạng khác

JSON Patch (`application/json-patch+json`, RFC 6902) biểu diễn các operations như `add`, `remove` và `replace`:

```json
[
  {"op": "remove", "path": "/nickname"},
  {"op": "replace", "path": "/tags", "value": []}
]
```

Đừng nhầm `{"nickname": null}` thuộc Merge Patch với JSON Patch `{"op":"replace","path":"/nickname","value":null}`: một bên xóa member, bên kia có thể đặt giá trị JSON null nếu schema cho phép. Luôn dựa vào `Content-Type` và hợp đồng endpoint.

### 8.3. Optional không luôn là three-state container

`Optional<String>` đại diện có/không có giá trị, nhưng không tự mang đầy đủ ba trạng thái **missing / explicit null / value**. Khi Jackson dùng Jdk8Module hoặc thư viện tương ứng, missing và explicit null có thể cùng thành `Optional.empty()` tùy cấu hình.

Với PATCH cần three-state, cân nhắc:

- `JsonNode`/`ObjectNode` để kiểm tra presence;
- loại `FieldChange<T>`/`PatchField<T>` riêng có state missing/null/value và deserializer tương ứng;
- thư viện nullable wrapper của generated OpenAPI clients nếu đã kiểm tra semantics;
- một object lệnh domain có các operations tường minh thay vì null-overloading.

Không chọn một kiểu chỉ vì tên nó chứa “Nullable” mà chưa viết test cho cả missing và explicit null.

## 9. Khi serialize JSON, omission cũng là một quyết định hợp đồng

Giả sử response DTO có `nickname == null`. Jackson có thể được cấu hình để:

- Phát `"nickname": null`.
- Bỏ hẳn `nickname` bằng `@JsonInclude(JsonInclude.Include.NON_NULL)`.
- Áp các inclusion rules khác như `NON_ABSENT` cho Optional hoặc các reference types phù hợp.

```java
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record CustomerResponse(
        @JsonProperty("customer_id") String customerId,
        @JsonProperty("nickname") String nickname
) {}
```

Khi serialize `new CustomerResponse("cus-17", null)`, kết quả có thể là:

```json
{"customer_id":"cus-17"}
```

Kết quả này khác về JSON contract so với:

```json
{"customer_id":"cus-17","nickname":null}
```

Với API GET, bỏ field optional có thể phù hợp. Nhưng nếu một DTO được tái sử dụng làm PATCH payload, `NON_NULL` có thể làm mất khả năng gửi explicit null để xóa member.

**Tách DTO theo hướng sử dụng:** response representation, create request, full replace request và patch command thường có required/nullable semantics khác nhau. Đừng dùng một record duy nhất với nhiều annotation cố phục vụ tất cả.


## 10. HTTP status, body và JSON null là những tín hiệu khác nhau

JSON mapping bắt đầu **sau khi HTTP response đã được phân loại**. Không thể suy ra “không có giá trị” chỉ từ việc một DTO được deserializer trả `null`.

| HTTP response | Body | Cách diễn giải đúng |
|---|---|---|
| `200 OK` | `{"customer_id":"cus-17"}` | Có JSON object; validate schema và field cần dùng |
| `200 OK` | `{}` | JSON object rỗng; các field bắt buộc có thể missing |
| `200 OK` | `null` | JSON literal null; không hợp lệ nếu contract yêu cầu object |
| `200 OK` | `""` | JSON string rỗng, không phải object |
| `200 OK` | Byte stream rỗng | Không có JSON value; lỗi nếu endpoint luôn phải trả DTO |
| `204 No Content` | Không có body | Một outcome HTTP hợp lệ nhưng không có representation |
| `404 Not Found` | Có thể có JSON error | Không map error body thành Customer DTO |
| `422 Unprocessable Content` | JSON validation error | Request có lỗi về hợp đồng/semantics |
| `500/503` | JSON, HTML hoặc text | Phân loại HTTP server error, không coi là success DTO |

**Không đồng nhất HTTP 204, body rỗng và JSON literal `null`.** Một số decoder có thể biểu diễn body rỗng hoặc JSON literal null giống nhau ở tầng object. Nếu cần phân biệt, kiểm tra status và raw JSON node trước mapping.

### 10.1. Java null không nói rõ JSON ban đầu

Một getter Java trả `null` có thể do field missing, explicit null, decoder bỏ unknown field, tên property sai, custom default hoặc toàn body không có object. Vì vậy phải kết hợp **status, presence, schema và validation** trước khi đưa dữ liệu vào nghiệp vụ.

## 11. Spring RestClient: decode DTO và bảo vệ hợp đồng

Với Spring RestClient, cách thông dụng là:

```java
CustomerResponse customer = restClient.get()
        .uri("/customers/{id}", customerId)
        .retrieve()
        .body(CustomerResponse.class);
```

Đoạn này chỉ đủ khi DTO, converter, error handling và giới hạn response đã được cấu hình đúng. Việc `body(CustomerResponse.class)` chạy không chứng minh các field bắt buộc có mặt. Sau decode, hãy kiểm tra invariants:

```java
static CustomerResponse requireValid(CustomerResponse dto) {
    if (dto == null) {
        throw new ContractViolationException("Customer body is absent");
    }
    if (dto.customerId() == null || dto.customerId().isBlank()) {
        throw new ContractViolationException(
                "customer_id missing or blank");
    }
    return dto;
}
```

`ContractViolationException` là exception domain ứng dụng tự định nghĩa. Với tiền, currency, tenant, permission hoặc trạng thái nghiệp vụ, cần validation bổ sung theo hợp đồng.

### 11.1. Kiểm tra raw JSON presence trước khi deserialize

Khi cần phân biệt missing và null hoặc từ chối body quá lớn, dùng `exchange` để tự xử lý HTTP status và body. Ví dụ:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.InputStream;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class BoundedCustomerGateway {
    private static final int MAX_JSON_BYTES = 64 * 1024;

    private final RestClient client;
    private final ObjectMapper mapper;

    public BoundedCustomerGateway(
            RestClient client, ObjectMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    public CustomerResponse getCustomer(String customerId) {
        return client.get()
                .uri("/customers/{id}", customerId)
                .exchange((request, response) -> {
                    int status = response.getStatusCode().value();

                    if (status == 204) {
                        throw new ContractViolationException(
                                "Customer endpoint returned 204");
                    }
                    if (!response.getStatusCode().is2xxSuccessful()) {
                        throw new PartnerStatusException(status);
                    }

                    MediaType mediaType =
                            response.getHeaders().getContentType();

                    if (mediaType == null ||
                            !(MediaType.APPLICATION_JSON
                                    .isCompatibleWith(mediaType)
                              || mediaType.getSubtype().endsWith("+json"))) {
                        throw new ContractViolationException(
                                "Unexpected response Content-Type");
                    }

                    byte[] bytes;
                    try (InputStream input = response.getBody()) {
                        bytes = input.readNBytes(MAX_JSON_BYTES + 1);
                    }

                    if (bytes.length > MAX_JSON_BYTES) {
                        throw new ContractViolationException(
                                "JSON response exceeds byte limit");
                    }

                    JsonNode root = mapper.readTree(bytes);
                    if (root == null || !root.isObject()) {
                        throw new ContractViolationException(
                                "Expected a JSON object");
                    }

                    JsonNode id = root.get("customer_id");
                    if (id == null || !id.isTextual()
                            || id.textValue().isBlank()) {
                        throw new ContractViolationException(
                                "Required customer_id missing or invalid");
                    }

                    CustomerResponse dto =
                            mapper.treeToValue(root, CustomerResponse.class);

                    return requireValid(dto);
                });
    }

    private static CustomerResponse requireValid(CustomerResponse dto) {
        if (dto == null || dto.customerId() == null
                || dto.customerId().isBlank()) {
            throw new ContractViolationException("Invalid customer ID");
        }
        return dto;
    }
}
```

Ở đây `CustomerResponse`, `ContractViolationException` và `PartnerStatusException` là những type cần có trong ứng dụng. `readNBytes` áp một giới hạn kích thước rõ ràng tại điểm đọc; nếu transport đã giải nén response, giới hạn áp vào bytes sau transform này.

**Điểm quan trọng:**

- `exchange` cho phép ứng dụng tự xử lý status; không giả định default status handlers của `retrieve()` vẫn được áp dụng.
- Body được xử lý/đóng trong callback; không trả `InputStream` ra ngoài vòng đời response.
- `customer_id` được kiểm tra ở `JsonNode` để missing/null/name mismatch không biến thành ID mặc định.
- Không log raw body, access token hay thông tin nhận dạng khách hàng khi báo lỗi hợp đồng.
- Giới hạn bytes này không thay thế giới hạn ở tầng proxy/HTTP parser, JSON nesting depth và số items.
- Mapper phải được cấu hình hoàn chỉnh trước khi dùng chung giữa threads.
- Các vendor JSON media types có suffix `+json` có thể cần được chấp nhận theo contract.
- Với response Content-Encoding, kiểm tra connector thực tế xử lý giải nén và limits ở tầng nào.

### 11.2. Chính sách strict/tolerant theo upstream

Giả sử Partner A cam kết JSON response có thể mở rộng, còn Partner B có schema đóng. Dùng type và `ObjectReader` tương ứng:

```java
ObjectReader tolerantReader = mapper.readerFor(
        ExtensiblePartnerResponse.class);

ObjectReader strictReader = mapper
        .readerFor(StrictPartnerResponse.class)
        .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

`ExtensiblePartnerResponse` có thể gắn `@JsonIgnoreProperties(ignoreUnknown=true)`; `StrictPartnerResponse` không được ignore unknown nếu cần enforce strictness. Không bật/tắt config trên shared `ObjectMapper` theo mỗi request. Spring Boot, RestClient, WebClient, Feign và các SDK có thể dùng **mapper/codec khác nhau**; cần kiểm chứng chính sách trên từng integration.

## 12. WebClient: response rỗng, field thiếu và lỗi decoder

Ví dụ reactive client:

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class CustomerReactiveGateway {
    private final WebClient client;

    public CustomerReactiveGateway(WebClient client) {
        this.client = client;
    }

    public Mono<CustomerResponse> getCustomer(String id) {
        return client.get()
                .uri("/customers/{id}", id)
                .retrieve()
                .bodyToMono(CustomerResponse.class)
                .switchIfEmpty(Mono.error(
                        new ContractViolationException(
                                "Customer response has no body")))
                .map(dto -> {
                    if (dto.customerId() == null
                            || dto.customerId().isBlank()) {
                        throw new ContractViolationException(
                                "Invalid customer ID");
                    }
                    return dto;
                });
    }
}
```

`switchIfEmpty` kiểm tra publisher không phát giá trị, thường gặp với body rỗng hoặc 204. Nếu cần phân biệt **204 với JSON literal null**, dùng `exchangeToMono` để kiểm tra status và đọc JSON theo policy tường minh. Lỗi status HTTP với `retrieve()` thường được phát dưới dạng `WebClientResponseException`; lỗi network có nhánh riêng.

### 12.1. Giới hạn bộ nhớ JSON decoder

`bodyToMono(CustomerResponse.class)` thường cần aggregate JSON document thành object. Với page lớn hoặc field chứa blob, cần giới hạn dung lượng:

```java
WebClient partnerClient = injectedWebClientBuilder
        .baseUrl("https://partner.example.com")
        .codecs(configurer -> configurer
                .defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();
```

`injectedWebClientBuilder` là Spring builder đã có cấu hình TLS/transport/observability phù hợp. 256 KiB chỉ là giá trị minh họa; số thực phải dựa trên payload. Khi cần stream file/NDJSON, chọn streaming decoder với giới hạn bytes/thời gian thích hợp.

`DataBufferLimitException` hoặc lỗi decoding khi response quá lớn không nên kích hoạt retry vô hạn với cùng cấu hình.

### 12.2. Lỗi decoder khác lỗi mạng

Trong WebClient/Reactor, phân biệt:

- `WebClientResponseException`: HTTP status lỗi theo `retrieve()`.
- `WebClientRequestException`: lỗi I/O/transport trước khi có response hoàn chỉnh.
- `DecodingException` hoặc Jackson mapping error: HTTP thành công nhưng body không đúng JSON contract.
- `ContractViolationException`: JSON đọc được nhưng field bắt buộc hoặc invariant sai.

Một lỗi field naming/nullability thường **không biến mất khi retry tức thời**. Với POST có side effect, schema error trong response không chứng minh server chưa xử lý; không retry trừ khi có idempotency/status lookup rõ.

## 13. JDK HttpClient: HTTP transport không tự map JSON

JDK `HttpClient` không tự chuyển JSON thành DTO. Caller chọn body handler rồi dùng Jackson:

```java
import com.fasterxml.jackson.databind.JsonNode;
import java.io.InputStream;
import java.net.http.HttpResponse;

HttpResponse<InputStream> response = httpClient.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream input = response.body()) {
    int status = response.statusCode();
    if (status != 200) {
        throw new PartnerStatusException(status);
    }

    byte[] bytes = input.readNBytes(MAX_JSON_BYTES + 1);
    if (bytes.length > MAX_JSON_BYTES) {
        throw new ContractViolationException("Response too large");
    }

    JsonNode root = objectMapper.readTree(bytes);
    if (root == null || !root.isObject()) {
        throw new ContractViolationException("Expected JSON object");
    }

    JsonNode id = root.get("customer_id");
    if (id == null || !id.isTextual()) {
        throw new ContractViolationException(
                "Missing/invalid customer_id");
    }

    CustomerResponse customer =
            objectMapper.treeToValue(root, CustomerResponse.class);
}
```

Đoạn mã giả định `httpClient`, `request`, `objectMapper`, `MAX_JSON_BYTES` đã được cấu hình tại tầng ứng dụng. Try-with-resources đóng body khi lỗi mapping hoặc khi success. Nếu dùng `BodyHandlers.ofString()`, toàn response có thể đã nằm trong heap trước khi kiểm tra size; với body lớn/không đáng tin, cần đọc stream có giới hạn. `InputStream.available()` không nói tổng số bytes còn lại hay body đã hoàn tất.

## 14. Các thay đổi schema dễ nhầm với unknown field

| Thay đổi phía server | Tác động đến consumer cũ | Chính sách phù hợp |
|---|---|---|
| Thêm field optional | Unknown field | Tolerant reader có thể bỏ qua theo contract |
| Bỏ field required | DTO null/default hoặc validation fail | Breaking change, cần migration |
| Đổi `customerId` thành `customer_id` | Tên cũ missing, tên mới unknown | Alias trong compatibility window |
| Đổi string thành number | Mapping/coercion error hoặc ép kiểu âm thầm | Kiểm tra type/schema |
| Field non-null trở thành nullable | Có thể gây NPE/domain error | Breaking change cho consumer không hỗ trợ null |
| Bổ sung enum `PENDING_REVIEW` | Enum decoder fail/null/UNKNOWN | Policy cho enum mới, không coi UNKNOWN là approved |
| Đổi đơn vị tiền mà vẫn giữ number | Jackson parse thành công nhưng business sai | Breaking semantic change, cần version/unit |
| Đổi timezone hoặc precision timestamp | Sort, checkpoint, expiry có thể sai | Contract tests với timestamp |
| Đổi absent thành empty array | Business “unknown” biến thành “không có items” | Định nghĩa semantics rõ |
| Đổi root từ object sang array | Decode fail | Versioned API/migration |

**JSON type đúng không có nghĩa business semantics đúng.** `{"amount":100}` có thể là 100 đồng hoặc 100 xu; Jackson vẫn parse được nhưng kết quả tiền sai.

### 14.1. Unknown enum value không phải unknown field

Một field `status` có thể mang giá trị mới. `@JsonIgnoreProperties(ignoreUnknown=true)` không tự làm enum value mới hợp lệ.

```java
import com.fasterxml.jackson.annotation.JsonEnumDefaultValue;

public enum CustomerStatus {
    ACTIVE,
    SUSPENDED,
    CLOSED,
    @JsonEnumDefaultValue UNKNOWN
}
```

Có thể bật `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE` theo version Jackson đang dùng để map status mới sang `UNKNOWN`. Nếu chọn cách này, UI có thể hiển thị “Trạng thái chưa được hỗ trợ”, nhưng **không coi UNKNOWN là ACTIVE hoặc cấp quyền**. Feature `READ_UNKNOWN_ENUM_VALUES_AS_NULL` có thể che unknown enum bằng null, dễ lẫn với missing/explicit null.

### 14.2. Number và type coercion

```json
{"quantity":12}
{"quantity":"12"}
{"quantity":null}
{"quantity":0}
{"enabled":false}
{"enabled":"false"}
```

Jackson có thể được cấu hình cho phép hoặc từ chối coercion string → number/boolean. Coercion có thể hỗ trợ legacy API, nhưng cũng che breaking change. Với tiền, ưu tiên minor-unit integer có giới hạn hoặc `BigDecimal` với scale/currency rõ ràng; kiểm tra overflow và precision, không dùng `double` làm đại diện tiền quan trọng.

### 14.3. Duplicate property name và alias conflict

Payload có cùng tên field lặp:

```json
{
  "role": "USER",
  "role": "ADMIN"
}
```

Một số parser có thể dùng giá trị cuối hoặc xử lý khác nhau. Với dữ liệu nhạy cảm, cần phát hiện duplicate thay vì để gateway/validator/application hiểu khác nhau. Jackson hỗ trợ strict duplicate detection:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();

ObjectMapper strictMapper = new ObjectMapper(factory);
```

Đây là cấu hình factory Jackson 2.x minh họa; khi dùng trong Spring Boot, phải giữ modules, naming settings và các tính năng khác của mapper chính. Không tự thay mapper production đầy đủ bằng `new ObjectMapper(factory)` rồi quên JavaTime/Jdk8 modules.

Hai alias khác tên nhưng cùng map vào một Java property **không phải duplicate raw JSON key**, nên duplicate detection chưa đủ. Nếu payload chứa `display_name` và `displayName` với hai giá trị khác nhau, policy ở tầng contract phải phát hiện/reject thay vì dựa vào thứ tự xuất hiện.


## 15. OpenAPI/JSON Schema: contract phải mô tả required và nullable độc lập

“Field có thể không xuất hiện” và “field có thể nhận JSON null” là **hai chiều khác nhau**:

| | Không cho null nếu hiện diện | Cho null nếu hiện diện |
|---|---|---|
| **Required** | Phải có giá trị khác null và đúng type | Field phải có, nhưng giá trị có thể null |
| **Optional** | Có thể missing; nếu hiện diện phải khác null | Missing, null hoặc giá trị đều hợp lệ |

Với OpenAPI 3.0 và 3.1, cách biểu diễn nullable trong schema khác nhau (ví dụ `nullable` so với union type theo JSON Schema). Hãy kiểm tra **version OpenAPI và dialect** mà provider dùng. Không copy syntax từ ví dụ 3.1 sang 3.0 rồi cho rằng mọi code generator đều diễn giải giống nhau.

Một schema tốt cho mỗi field nên nói rõ:

- Tên canonical, alias/deprecation và quy tắc case-sensitive.
- Type, format, enum, range, precision, đơn vị đo và encoding.
- Required hay optional.
- Nullable hay non-null.
- Missing/null/empty/default có ý nghĩa gì trong GET, CREATE, PUT và PATCH.
- Default do **server chủ động áp dụng** hay client nên hiển thị; default có được xem là business data không.
- Unknown fields được cho phép hay bị reject, bao gồm objects lồng nhau.
- Cách thay đổi field qua API versions và mã lỗi nếu vi phạm.

### 15.1. Thay tên field không phá consumer cũ

Giả sử chuyển `displayName` thành `display_name`:

1. Định nghĩa tên mới là canonical và tên cũ là alias chuyển tiếp.
2. Bổ sung consumer tests cho cả old/new.
3. Client được cập nhật để đọc cả hai, đồng thời reject khi hai tên mang giá trị mâu thuẫn nếu dữ liệu nhạy cảm.
4. Trong giai đoạn chuyển đổi, server giữ response cũ hoặc áp versioned representation để consumers chưa nâng cấp không mất field required.
5. Triển khai consumers trước hoặc điều phối theo API version.
6. Theo dõi clients còn sử dụng phiên bản cũ, sau đó deprecate có kế hoạch.

**Không dùng `ignoreUnknown=true` thay cho migration.** Nó có thể làm tên mới bị bỏ qua, còn tên cũ biến mất khiến client đọc ra null mà không ai phát hiện.

### 15.2. Contract fixtures nên phủ nhiều hơn một payload “happy path”

Một bộ fixture logic có thể gồm:

```text
customer-normal-snake-case
customer-legacy-camel-case
customer-additional-optional-field
customer-required-field-missing
customer-required-field-explicit-null
customer-optional-field-explicit-null
customer-empty-string
customer-zero-and-false
customer-wrong-type
customer-unknown-enum
customer-conflicting-aliases
customer-duplicate-property-name
customer-nested-unknown-field
customer-malformed-json
```

Mỗi fixture phải có **expected DTO hoặc expected error category**. Với field có semantics nghiệp vụ, assert dữ liệu sau mapping, không chỉ assert parser không ném exception.

## 16. Phân loại lỗi: contract error khác network error

Một client vững chắc không gộp mọi lỗi vào một `IOException` hay `"retryable"`.

```mermaid
flowchart TD
    A[HTTP outbound call] --> B{Nhận response hoàn chỉnh?}
    B -->|Không| C[Transport timeout / reset / TLS]
    B -->|Có| D{HTTP status hợp lệ?}
    D -->|Không| E[HTTP error 4xx/5xx]
    D -->|Có| F{JSON syntax hợp lệ?}
    F -->|Không| G[Malformed JSON / decoding]
    F -->|Có| H{Schema và presence/nullability hợp lệ?}
    H -->|Không| I[Contract violation]
    H -->|Có| J{Domain invariant hợp lệ?}
    J -->|Không| K[Business data violation]
    J -->|Có| L[Usable result]
```

| Loại lỗi | Ví dụ | Retry tự động? |
|---|---|---|
| Transport | Timeout khi đang đọc, DNS/connection reset | Có điều kiện theo method/idempotency và deadline |
| HTTP rate-limit | 429/503 | Backoff+jitter, Retry-After và retry budget |
| Authentication/authorization | 401/403 | OAuth refresh theo flow hoặc sửa quyền; không retry mù quáng |
| Malformed JSON | Dấu ngoặc sai, response bị cắt | Phân biệt body truncated vs server serialization bug |
| Missing required field | `customer_id` vắng mặt | Không retry để “thử JSON khác” nếu provider đang lỗi schema |
| Explicit null bị cấm | `amount_minor:null` | Contract violation |
| Wrong type/unknown enum | `quantity:"abc"`, `status:"NEW"` | Sửa contract/version; không cho default nhạy cảm |
| Domain invariant | Giá tiền âm, sai tenant | Fail closed, quarantine/reconciliation theo business |

Một POST có thể **đã tạo side effect** nhưng response JSON sai schema. Không tự POST lại chỉ vì Jackson không deserialize được: dùng operation ID, idempotency key và status lookup/reconciliation khi cần.

### 16.1. Anti-pattern: fallback mặc định cho mọi lỗi

```java
// KHÔNG LÀM: nuốt mọi lỗi, tạo customer giả.
try {
    return fetchCustomer();
} catch (Exception ignored) {
    return new CustomerResponse("unknown", null);
}
```

Code này trộn timeout, 401, 503, invalid JSON và missing ID. Nếu downstream dùng customer để phân quyền hoặc tính tiền, dữ liệu giả có thể gây lỗi nghiêm trọng. Nên có outcome phân biệt `SUCCESS`, `NOT_FOUND`, `AUTH_ERROR`, `TRANSIENT_FAILURE`, `CONTRACT_VIOLATION` và xử lý từng loại theo nghiệp vụ.

## 17. Bảo mật khi map JSON không tin cậy

JSON deserializer không phải công cụ cấp quyền. Các ranh giới cần giữ:

1. **Allowlist trường input:** request DTO chỉ có field caller được phép ghi; không trực tiếp bind vào persistence entity có `role`, `balance` hoặc `tenantId`.
2. **Fail closed với identity:** `tenant_id`, `user_id`, `permissions` missing/null không được fallback sang tenant hoặc principal quyền rộng.
3. **Kiểm tra response scope:** response HTTP 200 và JSON hợp lệ vẫn phải thuộc đúng tenant/principal mà request được phép đọc.
4. **Kiểm tra duplicate keys/aliases:** tránh hai thành phần xử lý khác nhau hiểu trái ngược cùng một payload.
5. **Không bật unrestricted polymorphic default typing:** dùng allowlist subtype nếu hợp đồng cần polymorphism.
6. **Chặn body quá lớn/sâu:** giới hạn bytes, nesting depth, items, string length và total processing budget.
7. **Redact logs:** không ghi Authorization, cookie, refresh token, PII hoặc raw JSON nhạy cảm khi mapping error.
8. **Kiểm soát target host/audience:** JSON hợp lệ không thay thế TLS, SSRF guards hoặc redirect policy.
9. **Unknown field chứa dữ liệu nhạy cảm:** một field không dùng trong DTO vẫn có thể chứa secret; không dump raw response chỉ để debug.
10. **Không nới lỏng cú pháp vô điều kiện:** comments, trailing commas và duplicate field names cần policy rõ nếu provider không dùng JSON chuẩn.

### 17.1. Business default khác authentication default

Với `nickname` missing, UI có thể hiển thị “Chưa đặt”. Nhưng `tenantId` missing không thể tự chọn “tenant đầu tiên” hoặc “public” nếu điều này thay đổi quyền truy cập. **Default phải được quyết định theo ý nghĩa từng field**, không áp một rule `null -> default` trên toàn DTO.

## 18. Kiểm thử rõ từng trạng thái, không chỉ deserialize không lỗi

### 18.1. Unit test: missing khác explicit null

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class JsonPresenceTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void distinguishesMissingFromExplicitNull() throws Exception {
        JsonNode missing = mapper.readTree("{}");
        JsonNode explicitNull =
                mapper.readTree("{\"nickname\":null}");
        JsonNode value =
                mapper.readTree("{\"nickname\":\"An\"}");

        assertFalse(missing.has("nickname"));
        assertNull(missing.get("nickname"));

        assertTrue(explicitNull.has("nickname"));
        assertTrue(explicitNull.get("nickname").isNull());
        assertFalse(explicitNull.hasNonNull("nickname"));

        assertTrue(value.hasNonNull("nickname"));
        assertEquals("An", value.get("nickname").textValue());
    }
}
```

### 18.2. Unit test: unknown field tolerant và strict

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.exc.UnrecognizedPropertyException;
import org.junit.jupiter.api.Test;

class UnknownFieldTest {

    @JsonIgnoreProperties(ignoreUnknown = true)
    record TolerantCustomer(String customerId) {}

    record StrictCustomer(String customerId) {}

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void tolerantReaderAcceptsNewField() throws Exception {
        TolerantCustomer c = mapper.readValue(
                "{\"customerId\":\"cus-17\",\"futureField\":1}",
                TolerantCustomer.class);
        assertEquals("cus-17", c.customerId());
    }

    @Test
    void strictReaderRejectsNewField() {
        var reader = mapper.readerFor(StrictCustomer.class)
                .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

        assertThrows(UnrecognizedPropertyException.class, () ->
                reader.readValue(
                        "{\"customerId\":\"cus-17\",\"futureField\":1}"));
    }
}
```

Test này tạo reader strict rõ ràng, không suy đoán default của ObjectMapper trong Spring Boot production. Nếu API công bố mở rộng optional, không ép tất cả clients reject các field mới mà không có lý do nghiệp vụ.

### 18.3. Test alias migration và canonical serialization

Payload legacy:

```json
{"customer_id":"cus-17","displayName":"An"}
```

Assert:

- DTO nhận được display name qua `@JsonAlias`.
- Khi serialize, tên canonical là `display_name`, không phát alias cũ.
- Nếu cả `display_name` và `displayName` xuất hiện khác nhau, custom conflict policy phải reject; không mặc định last-wins.
- Khi server bỏ `customer_id` required và chỉ gửi `customer_key`, validation phải phát hiện missing ID.

### 18.4. Test JSON Merge Patch

| Patch | State trước | Kết quả mong đợi |
|---|---|---|
| `{}` | nickname = "Annie" | Giữ nguyên |
| `{"nickname":null}` | nickname = "Annie" | Remove member nếu policy cho phép |
| `{"nickname":"An"}` | nickname = "Annie" | Đổi thành "An" |
| `{"nickname":""}` | nickname = "Annie" | Empty string là value, có thể reject theo domain |
| `{"tags":[]}` | tags = ["vip"] | Thay bằng mảng rỗng |
| `{"address":{"city":"Hue"}}` | address có city và postal | Chỉ đổi city, giữ postal |
| `{"address":null}` | address là object | Remove address nếu được phép |
| `{"limit":null}` | limit required/non-null | Validation error |
| `{"tenant_id":"other"}` | Caller thuộc tenant hiện tại | Reject unauthorised field update |
| `{"nickname":false}` | nickname type string | Type error, không silently coerce |

Cần assert cả database state, version/ETag, audit và giá trị trả về. HTTP 200 đơn độc không chứng minh server áp PATCH đúng semantics.

### 18.5. Integration tests qua HTTP client thật

Dùng WireMock, MockWebServer hoặc local test server điều khiển response, rồi kiểm tra **RestClient/WebClient thực tế đã cấu hình**:

1. HTTP 200 + JSON snake_case: các field vào DTO chính xác.
2. Thêm unknown optional field: tolerant/strict behavior đúng policy.
3. Bỏ required `customer_id`: contract violation.
4. `customer_id: null`: reject khác với missing nếu cần phân biệt.
5. `customer_id` là number/array: type error thay vì cast.
6. HTTP 204, HTTP 200 body rỗng và HTTP 200 JSON literal null: xử lý theo ba trường hợp.
7. HTTP 404 với error JSON: không map thành success DTO.
8. Response vượt byte cap hoặc JSON bị cắt: cleanup body/connection, không OOM.
9. HTTP 429/503 rồi hồi phục: retry theo deadline, không retry do unknown field.
10. Hai clients hoặc tenants dùng mapper policy khác nhau: không thay global mutable config giữa threads.
11. Redirect sai host: không phát tán Authorization, không dùng JSON parsing thay cho SSRF policy.
12. Record/enum version mới: unknown enum state được xử lý fail-safe.

### 18.6. Ma trận test nhanh

| Tình huống | Điều cần xác minh |
|---|---|
| camelCase vs snake_case | Mapping đúng hoặc lỗi rõ |
| `ID` vs `id` | Không tự coi giống nhau nếu contract case-sensitive |
| Unknown root/nested field | Tolerant ignore hoặc strict reject đúng scope |
| Required field missing | Không silently default |
| Required field explicit null | Không silently accept nếu non-null |
| Optional field missing/null | Phân biệt khi business cần |
| Empty string/list, zero, false | Không nhầm missing |
| Alias cũ và mới cùng xuất hiện | Phát hiện conflict nếu policy yêu cầu |
| Unknown enum value | Default UNKNOWN có kiểm soát hoặc reject |
| Duplicate member name | Reject nếu security-sensitive |
| Number quá lớn, string cho number | Không mất precision/overflow |
| HTTP 204 vs body literal null | Phân loại theo contract |
| PATCH nested/array | Đúng media type/RFC/domain |
| Body truncated/invalid JSON | Báo lỗi + cleanup, không trả DTO partial |
| Multi-tenant response | Không tự chọn tenant mặc định có quyền rộng |

## 19. Bài thực hành: Customer API đổi naming và nullability

**Bối cảnh:** Order Service gọi Customer API qua Spring RestClient và WebClient. API v1 dùng camelCase; API v2 dùng snake_case và bổ sung `risk_score`. `customer_id` bắt buộc, non-null; `nickname` tùy chọn và có thể được xóa bằng JSON Merge Patch. `credit_limit_minor` là số nguyên không âm. Trong rolling deployment, có thể gặp cả hai phiên bản response.

**Yêu cầu:**

1. Lập bảng contract: canonical name, alias, type, required, nullable, range, semantics missing/null trong GET/POST/PATCH.
2. Tạo `CustomerResponse` với `@JsonProperty` hoặc `@JsonNaming` và `@JsonAlias` cho tên cũ, không che required field bị thiếu.
3. Chọn unknown-field policy: response cho phép mở rộng nếu contract quy định; inbound input có allowlist/validation.
4. Dùng `JsonNode` kiểm tra `customer_id` presence, đúng type và nonblank trước khi chuyển sang domain object.
5. Thiết kế PATCH command phân biệt `nickname` missing/null/string, và `tags:[]` khác null.
6. Validate `credit_limit_minor >= 0`, enum state, currency và tenant nếu áp dụng.
7. Phân loại HTTP 200 object, 200 null, 204, 404, 422, 429, 503 và malformed JSON.
8. Cấu hình RestClient/WebClient với TLS, đúng token audience, deadline, response byte cap và codec/mapper đã khóa.
9. Không log PII/tokens trong raw JSON; thêm metrics contract violation có labels cardinality thấp.
10. Viết contract tests cho old/new naming, aliases, unknown, missing/null, enum mới và body truncated.
11. Với PATCH, dùng ETag/If-Match hoặc resource version để tránh ghi đè concurrent updates nếu upstream hỗ trợ.
12. Diễn tập triển khai: server bổ sung field, client cập nhật alias, sau đó deprecate tên cũ bằng versioning.

**Tiêu chí đạt:** Client không nhầm missing và explicit null; required field không âm thầm thành default; alias migration có test; unknown-field policy rõ; lỗi HTTP và JSON contract được phân loại; không làm hỏng dữ liệu hoặc lặp side effect do retry.

## 20. Những sai lầm thường gặp

- **“JSON field naming chỉ là style.”** Sai: tên wire property thuộc hợp đồng API.
- **“Java camelCase tự đọc được snake_case.”** Chỉ khi mapper/annotation/alias được cấu hình.
- **“ignoreUnknown cho mọi DTO làm API luôn forward-compatible.”** Nó có thể che required field bị đổi tên.
- **“FAIL_ON_UNKNOWN_PROPERTIES luôn tốt.”** Nó có thể phá tương thích khi server thêm optional fields đã được cho phép.
- **“@JsonAlias phát cả tên cũ và mới khi serialize.”** Sai: alias phục vụ deserialize.
- **“Hai alias mâu thuẫn thì mapper tự chọn giá trị đúng.”** Không có bảo đảm như vậy.
- **“Một Java String null chứng minh JSON explicit null.”** Field có thể missing hoặc mapping sai.
- **“quantity=0 tức field không được gửi.”** 0 là giá trị hiện diện.
- **“Empty string, empty array và null giống nhau.”** Khác nhau về cú pháp và semantics.
- **“Optional<String> luôn biểu diễn missing/null/value.”** Có thể gộp missing và explicit null.
- **“@JsonProperty(required=true) thay toàn bộ JSON Schema.”** Cần validation riêng.
- **“@NotNull chạy tự động trong ObjectMapper.readValue.”** Sai: cần Bean Validation integration.
- **“@JsonSetter(nulls=SKIP) luôn an toàn cho PATCH.”** Sai khi null có nghĩa remove/clear.
- **“PATCH và PUT đều bỏ qua field không gửi.”** Phải tuân media type và contract.
- **“JSON Merge Patch null lưu JSON null.”** Theo Merge Patch, null yêu cầu remove member.
- **“204 giống 200 body null.”** Status và representation khác nhau.
- **“Unknown enum value là unknown field.”** Tên field biết nhưng value mới.
- **“Coercion string thành number nghĩa contract không đổi.”** Có thể che breaking change.
- **“Response JSON decode lỗi thì retry POST.”** Server có thể đã thực thi side effect.
- **“Thay ObjectMapper toàn cục ở runtime theo từng request.”** Shared config có thể tạo race.
- **“tenant_id null thì chọn tenant mặc định.”** Có thể gây rò dữ liệu/nâng quyền.
- **“Chỉ test HTTP 200 là đủ.”** Phải assert naming, type, required, nullable, value và domain invariants.

## 21. Tổng kết và câu hỏi tự kiểm tra

Một hợp đồng JSON không chỉ là cấu trúc DTO. Nó cần **tên field canonical**, chính sách đối với field mới, required/optional, nullable/non-null và ý nghĩa của missing/null/empty/default theo từng HTTP operation.

Jackson hỗ trợ `@JsonProperty`, `@JsonNaming`, `@JsonAlias`, `JsonNode` và deserialization features. Nhưng annotation không thay schema validation, business authorization hay kiểm tra response status. Với RestClient, WebClient và JDK HttpClient, cần giới hạn body, phân loại lỗi và validate dữ liệu trước khi sử dụng.

**Câu hỏi tự kiểm tra:**

1. Vì sao `customerId` và `customer_id` là hai JSON property names khác nhau? Khi nào nên dùng `@JsonProperty` thay vì `@JsonNaming`?
2. `@JsonAlias` hỗ trợ đổi tên field như thế nào? Nếu tên cũ/mới cùng xuất hiện với giá trị khác nhau thì sao?
3. Vì sao `@JsonIgnoreProperties(ignoreUnknown=true)` vừa giúp tương thích, vừa có thể che breaking change?
4. `JsonNode.has("nickname")` trả gì khi body có `"nickname":null`? `get` và `path` khác nhau thế nào?
5. Vì sao JSON `{}` và `{"nickname":null}` có thể cùng thành một record với `nickname == null`?
6. `@NotNull` và `@JsonProperty(required=true)` khác nhau ở đâu? Bean Validation được kích hoạt khi nào?
7. Trong Merge Patch, `{"nickname":null}` khác `{}` và `{"tags":[]}` thế nào?
8. HTTP 204, HTTP 200 body rỗng và HTTP 200 literal null khác nhau ra sao?
9. Enum value mới có được xử lý nhờ ignoreUnknown không? Nếu map thành UNKNOWN, có được coi là ACTIVE không?
10. Nếu POST thực hiện thành công nhưng response JSON sai schema, vì sao không nên retry tự động?
11. Jackson có phát hiện việc `amount_minor` đổi đơn vị từ xu sang đồng khi JSON vẫn là number không?
12. Những trường nào phải reject missing/null thay vì gán business default vì lý do bảo mật?
