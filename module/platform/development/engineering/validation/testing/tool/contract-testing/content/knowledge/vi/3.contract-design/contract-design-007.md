# Phân biệt trường bị thiếu, giá trị null và giá trị rỗng

Trong kiểm thử hợp đồng, ba phản hồi JSON sau **không có cùng ý nghĩa**:

```json
{}
```

```json
{"deliveryNote": null}
```

```json
{"deliveryNote": ""}
```

Ở phản hồi đầu, thuộc tính `deliveryNote` **không tồn tại**. Ở phản hồi thứ hai, thuộc tính **tồn tại với giá trị JSON `null`**. Ở phản hồi thứ ba, thuộc tính tồn tại với **chuỗi có độ dài bằng 0**. Consumer có thể xử lý ba trường hợp theo ba nhánh khác nhau; nếu hợp đồng gom chúng thành một, thay đổi ở provider có thể phá vỡ tích hợp mà bài kiểm thử vẫn xanh.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, bài học thuộc chương **Thiết kế hợp đồng** và tập trung vào việc xác định, biểu diễn, kiểm thử sự khác nhau giữa **missing**, **null** và **empty** khi tự động hóa contract testing trong Java/Spring. Các ví dụ sử dụng Jackson, Pact, Pact Broker và Spring Cloud Contract; chúng liên hệ trực tiếp đến thiết kế interaction, cô lập dữ liệu xác minh và phát hiện thay đổi phá vỡ qua CI/CD.

## 1. Ba trạng thái không thể hoán đổi

Xét một đối tượng JSON mô tả ghi chú giao hàng của khách hàng:

| JSON | Thuộc tính có tồn tại? | Giá trị/kiểu JSON | Cách đọc đúng |
|---|---|---|---|
| `{}` | Không | Không có giá trị | **Missing**: không tìm thấy key |
| `{"deliveryNote": null}` | Có | `null` | **Explicit null**: key được gửi, value là null |
| `{"deliveryNote": ""}` | Có | Chuỗi rỗng | **Empty string**: value là string, độ dài 0 |
| `{"deliveryNote": []}` | Có | Mảng rỗng | **Empty array**: không có phần tử |
| `{"deliveryNote": {}}` | Có | Object rỗng | **Empty object**: không có thuộc tính con |
| `{"deliveryNote": " "}` | Có | Chuỗi chứa dấu cách | **Blank string**, không phải chuỗi rỗng |
| `{"deliveryNote": 0}` | Có | Số 0 | Có giá trị số, không phải missing/null/empty |
| `{"deliveryNote": false}` | Có | Boolean false | Có giá trị boolean, không phải missing/null/empty |

Thuộc tính `deliveryNote` về mặt nghiệp vụ thường là string, nên `[]` và `{}` ở bảng chỉ minh họa các dạng giá trị rỗng khác nhau; chúng có thể là **lỗi sai kiểu** trong hợp đồng của API đó.

Ba trục cần phân biệt khi thiết kế hợp đồng:

- **Presence (hiện diện):** key có xuất hiện trong object không?
- **Nullability (cho phép null):** nếu key xuất hiện, giá trị có được là JSON `null` không?
- **Emptiness (độ rỗng):** nếu giá trị thuộc một kiểu cụ thể, `""`, `[]` hoặc `{}` có hợp lệ không?

Một trường có thể *optional* (được phép thiếu) nhưng không *nullable* (nếu gửi thì không được null). Ngược lại, một trường có thể *required* (bắt buộc xuất hiện) nhưng *nullable* (được phép gửi null). “Required” và “non-null” là hai yêu cầu riêng biệt.

### Ý nghĩa nghiệp vụ phải được thỏa thuận

Không có quy tắc chung rằng mọi API đều diễn giải missing là “không thay đổi”, null là “xóa”, và empty là “xóa nội dung”. Ví dụ với `GET /customers/{id}/preferences`, một nhóm có thể quy ước:

- **Missing:** thuộc tính chưa được API phiên bản này cung cấp.
- **Null:** khách hàng chưa thiết lập ghi chú.
- **Empty string:** khách hàng chủ động để trống ghi chú.

Nhóm khác có thể quy ước missing và null tương đương. Khi hai trạng thái mang cùng ý nghĩa, consumer có thể chuẩn hóa chúng; nhưng cần ghi rõ giả định đó và kiểm tra các nhánh thực sự được ứng dụng sử dụng.

Ở API cập nhật, ý nghĩa còn phụ thuộc HTTP method và định dạng patch. Vì vậy, kiểm thử hợp đồng cần căn cứ vào **quy ước của từng endpoint**, không dựa vào suy diễn từ JSON đơn lẻ.

## 2. Trước tiên quan sát mã consumer, đừng đoán từ một ví dụ response

Giả sử `checkout-service` gọi `customer-profile-service` để lấy `deliveryNote` trước khi lập phiếu giao hàng. Mã xử lý muốn phân biệt:

1. Không có thuộc tính: dùng quy tắc mặc định của phiên bản API cũ.
2. Có thuộc tính nhưng `null`: ghi nhận khách hàng chưa cung cấp ghi chú.
3. Có chuỗi rỗng: khách hàng đã chủ động xóa nội dung ghi chú.
4. Có chuỗi không rỗng: in ghi chú lên phiếu.

Nếu consumer thực sự phân nhánh theo bốn trường hợp này, thiết kế hợp đồng cần phản ánh các khác biệt đó. Nếu mã của consumer chỉ hiển thị `deliveryNote` khi có chữ và coi ba trạng thái đầu tương đương, một hợp đồng quá chi tiết có thể tạo ra phụ thuộc không cần thiết.

Một bảng truy vết tốt trước khi viết Pact:

| Nhánh mã consumer | Request liên quan | Kỳ vọng đối với JSON | Điều cần bảo vệ |
|---|---|---|---|
| API cũ không gửi note | `GET /api/customers/CUS-42/preferences` | Không có `deliveryNote` | Consumer xử lý missing đúng |
| Khách chưa thiết lập note | Cùng endpoint | `deliveryNote: null` | Consumer nhận diện explicit null |
| Khách đã xóa nội dung | Cùng endpoint | `deliveryNote: ""` | Consumer nhận diện chuỗi rỗng |
| Khách có ghi chú | Cùng endpoint | `deliveryNote: "Gọi trước khi tới"` | Consumer đọc chuỗi có nội dung |
| Provider trả sai kiểu | Cùng endpoint | `deliveryNote: []` | Consumer từ chối hoặc xử lý lỗi hợp lệ |

Các hàng là **kịch bản nghiệp vụ**, không phải năm contract mặc định cần viết cho mọi endpoint. Chỉ bổ sung kịch bản nếu consumer thật sự hỗ trợ hoặc phụ thuộc vào hành vi đó.

## 3. Jackson: đọc chính xác sự khác nhau trong Java

### 3.1. DTO thông thường có thể làm mất thông tin hiện diện

Xét một DTO:

```java
record CustomerPreferences(String deliveryNote) {}
```

Với cấu hình deserialization Jackson thông thường, cả hai response sau đều có thể tạo `deliveryNote() == null`:

```json
{}
```

```json
{"deliveryNote": null}
```

Sau khi chỉ ánh xạ thành một `String`, ta không thể suy ngược chắc chắn thuộc tính bị thiếu hay được gửi với null. Đây là đặc điểm cần cân nhắc nếu nghiệp vụ muốn phân biệt sự hiện diện.

Một bẫy tương tự xảy ra với kiểu nguyên thủy Java:

```java
record FeatureFlags(boolean enabled, int retryCount) {}
```

Nếu thiếu trường và cấu hình Jackson cho phép dùng giá trị mặc định, `enabled` có thể thành `false`, `retryCount` thành `0`. Chỉ nhìn giá trị của object không chứng minh được provider đã gửi `false` hoặc `0`. Cấu hình Jackson cho creator properties, null primitives hoặc validation có thể làm hành vi thay đổi; không nên suy từ một kiểu Java rằng các trường hợp sẽ tự động bị từ chối.

### 3.2. Dùng JsonNode khi cần phân biệt missing và explicit null

Jackson `JsonNode` giữ lại thông tin về cấu trúc JSON:

```java
ObjectMapper mapper = new ObjectMapper();

JsonNode missing = mapper.readTree("{}");
JsonNode explicitNull =
    mapper.readTree("{\"deliveryNote\":null}");
JsonNode emptyString =
    mapper.readTree("{\"deliveryNote\":\"\"}");

// Thuộc tính không có mặt.
assertFalse(missing.has("deliveryNote"));
assertNull(missing.get("deliveryNote"));
assertTrue(missing.path("deliveryNote").isMissingNode());

// Thuộc tính có mặt, giá trị JSON null.
assertTrue(explicitNull.has("deliveryNote"));
assertTrue(explicitNull.get("deliveryNote").isNull());
assertFalse(explicitNull.hasNonNull("deliveryNote"));

// Thuộc tính có mặt, giá trị là chuỗi rỗng.
assertTrue(emptyString.has("deliveryNote"));
assertTrue(emptyString.hasNonNull("deliveryNote"));
assertTrue(emptyString.get("deliveryNote").isTextual());
assertEquals("", emptyString.get("deliveryNote").textValue());
```

Những API dễ bị nhầm:

| Phép kiểm tra | Missing | Explicit null | Empty string |
|---|---|---|---|
| `root.has("deliveryNote")` | `false` | `true` | `true` |
| `root.hasNonNull("deliveryNote")` | `false` | `false` | `true` |
| `root.get("deliveryNote")` | Java `null` | `NullNode` | `TextNode` |
| `root.path("deliveryNote")` | `MissingNode` | `NullNode` | `TextNode` |
| `root.path("deliveryNote").isMissingNode()` | `true` | `false` | `false` |

`JsonNode.get()` có thể trả **tham chiếu Java null** nếu key không có. Trong khi đó, một JSON `null` hợp lệ thường được biểu diễn bằng object `NullNode`. Không gọi `.isNull()` trên kết quả `get()` trước khi kiểm tra tham chiếu Java null.

`hasNonNull()` hữu ích khi chỉ cần biết “có giá trị khác null”; nhưng nó **không phân biệt missing với explicit null**. `path().asText(defaultValue)` và các phép chuyển kiểu tự động cũng có thể vô tình gom các trạng thái khác nhau thành cùng một giá trị; muốn giữ ngữ nghĩa thì kiểm tra node trước, chuyển đổi sau.

### 3.3. Viết decoder thể hiện từng nhánh rõ ràng

Ví dụ dùng Java 17 record để tránh đánh mất sự hiện diện:

```java
sealed interface DeliveryNoteState
    permits MissingNote, NullNote, EmptyNote, TextNote {}

record MissingNote() implements DeliveryNoteState {}
record NullNote() implements DeliveryNoteState {}
record EmptyNote() implements DeliveryNoteState {}
record TextNote(String text) implements DeliveryNoteState {}

final class DeliveryNoteDecoder {
    DeliveryNoteState decode(JsonNode response) {
        if (!response.isObject()) {
            throw new IllegalArgumentException("Expected JSON object");
        }

        if (!response.has("deliveryNote")) {
            return new MissingNote();
        }

        JsonNode note = response.get("deliveryNote");

        if (note.isNull()) {
            return new NullNote();
        }

        if (!note.isTextual()) {
            throw new IllegalArgumentException(
                "deliveryNote must be a string or null"
            );
        }

        String value = note.textValue();
        return value.isEmpty()
            ? new EmptyNote()
            : new TextNote(value);
    }
}
```

Với đoạn mã này, response `{"deliveryNote":" "}` tạo `TextNote(" ")` vì chuỗi có một ký tự dấu cách. Nếu nghiệp vụ muốn coi chuỗi chỉ gồm khoảng trắng là rỗng, phải **quyết định riêng** cách chuẩn hóa, ví dụ `value.isBlank()`; không tự áp dụng trim cho mọi hợp đồng.

Điểm quan trọng: chính mã consumer xác định mức phân biệt cần thiết. Nếu consumer có các nhánh độc lập như trên, interaction trong contract test phải mô phỏng đúng các trạng thái để kiểm tra mỗi nhánh.

## 4. Required, nullable và empty trong định nghĩa schema

JSON Schema có thể minh họa rõ ba yêu cầu này. Ví dụ dưới đây theo cú pháp JSON Schema hiện đại:

```json
{
  "type": "object",
  "properties": {
    "deliveryNote": {
      "type": "string",
      "minLength": 1
    }
  },
  "required": ["deliveryNote"]
}
```

Schema này yêu cầu:

- Thuộc tính `deliveryNote` **phải có mặt** vì nằm trong `required`.
- Giá trị **không được null** vì kiểu chỉ cho phép `string`.
- Chuỗi **không được rỗng** vì `minLength: 1`.
- Chuỗi `" "` vẫn hợp lệ về độ dài; muốn cấm whitespace-only phải thêm quy tắc phù hợp.

Một số biến thể:

| Mong muốn | Khai báo schema minh họa |
|---|---|
| Optional, non-null, cho phép `""` | Có `properties.deliveryNote.type = "string"`, không đưa vào `required`, không đặt `minLength` |
| Required, nullable | Đưa vào `required`; `type: ["string", "null"]` |
| Optional, nullable | Không đưa vào `required`; `type: ["string", "null"]` |
| Required, non-empty string | Đưa vào `required`; `type: "string"`, `minLength: 1` |
| Required, mảng không rỗng | Đưa vào `required`; `type: "array"`, `minItems: 1` |

Một trường nullable có thể vẫn bị giới hạn độ dài khi giá trị của nó là chuỗi:

```json
{
  "type": "object",
  "required": ["deliveryNote"],
  "properties": {
    "deliveryNote": {
      "type": ["string", "null"],
      "minLength": 1
    }
  }
}
```

Ở schema này, `null` hợp lệ, `"ghi chú"` hợp lệ, còn `""` không hợp lệ. Từ đó thấy `required`, `nullable`, `minLength` giải quyết ba câu hỏi khác nhau.

Đừng dùng schema như bằng chứng duy nhất về hành vi của một consumer: schema mô tả quy ước API, còn contract test consumer-driven cần bảo vệ các nhánh mà **mã consumer thực sự phụ thuộc**.

## 5. Biểu diễn khác biệt bằng Pact JVM

Pact mô tả interaction mà consumer kỳ vọng và cho phép tạo mock response để chạy mã consumer. Với ba trạng thái `deliveryNote`, hãy đặt tên từng scenario, viết consumer test chạy qua HTTP adapter thực tế và khai báo provider state cho mỗi trường hợp.

Ví dụ dùng DSL Java của Pact JVM; bỏ qua import và cấu hình dependency, cú pháp cụ thể cần tương ứng phiên bản Pact được dự án chọn.

### 5.1. Phản hồi có giá trị null rõ ràng

```java
@Pact(consumer = "checkout-service")
RequestResponsePact noteIsNull(PactDslWithProvider pact) {
    return pact
        .given("CUS-42 has an explicit null delivery note")
        .uponReceiving("checkout requests a null note")
        .path("/api/customers/CUS-42/preferences")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(new PactDslJsonBody()
            .stringValue("customerId", "CUS-42")
            .nullValue("deliveryNote"))
        .toPact();
}
```

Ở interaction này, `.nullValue("deliveryNote")` mô tả **key hiện diện với JSON null**. Nó khác với việc không khai báo key trong body.

### 5.2. Phản hồi có chuỗi rỗng

```java
@Pact(consumer = "checkout-service")
RequestResponsePact noteIsEmpty(PactDslWithProvider pact) {
    return pact
        .given("CUS-42 has a deliberately cleared note")
        .uponReceiving("checkout requests an empty note")
        .path("/api/customers/CUS-42/preferences")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(new PactDslJsonBody()
            .stringValue("customerId", "CUS-42")
            .stringValue("deliveryNote", ""))
        .toPact();
}
```

`.stringValue("deliveryNote", "")` thể hiện **chuỗi rỗng đúng giá trị**. Đừng đổi thành `.stringType("deliveryNote", "")` nếu consumer phụ thuộc vào việc chuỗi rỗng: type matcher chỉ kiểm tra kiểu string và có thể chấp nhận chuỗi không rỗng.

Khi consumer muốn nhận chuỗi bất kỳ, không phụ thuộc vào việc rỗng hay không, type matcher thường phù hợp hơn exact-value matcher.

### 5.3. Khi key bị thiếu: có một giới hạn cần hiểu

Có thể tạo mock response không chứa `deliveryNote` bằng cách chỉ mô tả `customerId`:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact noteIsOmitted(PactDslWithProvider pact) {
    return pact
        .given("CUS-42 uses the legacy preferences format")
        .uponReceiving("checkout requests legacy preferences")
        .path("/api/customers/CUS-42/preferences")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(new PactDslJsonBody()
            .stringValue("customerId", "CUS-42"))
        .toPact();
}
```

**Cảnh báo thiết kế quan trọng:** với cơ chế matching response JSON thông thường của Pact, một thuộc tính **không được khai báo trong body kỳ vọng** nhìn chung không bị yêu cầu phải vắng mặt ở response thực tế của provider. Provider có thể trả thêm `deliveryNote` mà verification vẫn qua, vì phía consumer thường chỉ ràng buộc những trường mình yêu cầu. Vì vậy:

- Interaction `noteIsOmitted` tạo dữ liệu mock để **kiểm tra consumer xử lý missing**.
- Riêng interaction đó **không đủ để chứng minh provider thật không gửi key**.
- Nếu “key bắt buộc phải vắng mặt” là một quy tắc hợp đồng có ý nghĩa, cần xác minh bằng cơ chế matching hỗ trợ yêu cầu phủ định hoặc bằng provider integration test kiểm tra rõ sự vắng mặt; không suy ra quy tắc này từ việc bỏ key khỏi pact.

Sự khác biệt giữa **“không yêu cầu field”** và **“yêu cầu field phải vắng mặt”** là một trong những bẫy phổ biến nhất khi thiết kế Pact response.

### 5.4. Consumer test cần đi qua mã production

Ví dụ về mục tiêu kiểm thử:

```java
@Test
@PactTestFor(pactMethod = "noteIsNull")
void detectsExplicitNull(MockServer server) {
    CustomerPreferencesClient client =
        new CustomerPreferencesClient(server.getUrl());

    DeliveryNoteState actual = client.loadNote("CUS-42");

    assertInstanceOf(NullNote.class, actual);
}
```

Trong dự án thực tế, `CustomerPreferencesClient` phải là adapter HTTP và decoder đang được checkout sử dụng; đoạn ví dụ giả định constructor nhận base URL, còn import và phần định nghĩa adapter được lược bỏ.

Tương tự, cần có test cho `MissingNote` và `EmptyNote` nếu các nhánh này là nhu cầu nghiệp vụ. Test trực tiếp chuỗi JSON giả trong unit test decoder vẫn hữu ích, nhưng không chứng minh HTTP client đang parse response theo đúng cấu hình production; contract test nên kiểm tra toàn tuyến từ mock server đến mã consumer.

## 6. Array rỗng, object rỗng và chuỗi trắng

“Giá trị rỗng” có nhiều dạng:

```json
{
  "items": [],
  "metadata": {},
  "comment": "",
  "label": " "
}
```

Các trạng thái này có thể mang ý nghĩa rất khác:

- `items: []`: một danh sách hợp lệ có **0 phần tử**.
- `items: null`: không có giá trị danh sách; code lặp mảng có thể ném exception.
- Không có `items`: key không được gửi; code có thể dùng default.
- `metadata: {}`: đối tượng có mặt nhưng không có thuộc tính con.
- `comment: ""`: chuỗi có đúng 0 ký tự.
- `label: " "`: chuỗi có 1 ký tự khoảng trắng, **không rỗng** về mặt độ dài.

Xét Java:

```java
JsonNode root = mapper.readTree(
    "{\"items\":[],\"comment\":\"\",\"label\":\" \"}"
);

assertTrue(root.get("items").isArray());
assertEquals(0, root.get("items").size());

assertEquals(0, root.get("comment").textValue().length());
assertEquals(1, root.get("label").textValue().length());
assertTrue(root.get("label").textValue().isBlank());
```

Khi dùng Pact, việc muốn **chính xác mảng rỗng** khác với muốn **mảng các phần tử hợp lệ**. Các matcher dạng `arrayLike` hoặc `eachLike` thường dành cho cấu trúc phần tử, có điều kiện số lượng; không nên dùng matcher “ít nhất một phần tử” cho trường hợp provider được phép trả `[]`. Cần chọn quy tắc số lượng (`min`/`max` hoặc exact size theo DSL phù hợp) dựa trên điều code thực sự cần.

Nếu consumer gọi `items.get(0)`, mảng rỗng sẽ phá vỡ luồng. Nếu consumer chỉ tính tổng bằng stream, `[]` có thể là giá trị hợp lệ nhưng `null` vẫn có thể gây lỗi. Tập trung vào tác động trong mã thay vì gắn nhãn chung “empty”.

## 7. Request body: missing, null và empty có thể đổi cả hành động cập nhật

Sự khác biệt không chỉ nằm ở response. Khi consumer gửi `PATCH`, ba body có thể dẫn đến ba hành vi khác nhau, tùy quy ước API.

Giả sử endpoint cập nhật hồ sơ sử dụng **JSON Merge Patch (RFC 7396)** với media type `application/merge-patch+json`. Khi đó, về mặt thao tác merge:

```http
PATCH /api/customers/CUS-42
Content-Type: application/merge-patch+json

{}
```

Không nhắc đến `deliveryNote`, nên patch **không yêu cầu thay đổi** thuộc tính này.

```http
PATCH /api/customers/CUS-42
Content-Type: application/merge-patch+json

{"deliveryNote": null}
```

Theo JSON Merge Patch, `null` yêu cầu **loại bỏ** thành viên `deliveryNote` khỏi object đích, không đơn giản có nghĩa là “lưu giá trị null” trong mọi mô hình dữ liệu.

```http
PATCH /api/customers/CUS-42
Content-Type: application/merge-patch+json

{"deliveryNote": ""}
```

Patch này đặt `deliveryNote` thành một **chuỗi rỗng**.

| Request theo JSON Merge Patch | Thao tác mong muốn |
|---|---|
| `{}` | Giữ nguyên `deliveryNote` |
| `{"deliveryNote": null}` | Xóa thuộc tính |
| `{"deliveryNote": ""}` | Gán chuỗi rỗng |

Đây là quy tắc của **JSON Merge Patch**. Một API `PATCH` dùng JSON Patch (`application/json-patch+json`) có cấu trúc `op/path/value` khác; một API dùng `application/json` với quy ước riêng cũng có thể diễn giải `null` khác. Không áp dụng ngữ nghĩa Merge Patch tùy tiện cho `POST`, `PUT` hay mọi endpoint có tên PATCH.

Nếu một consumer dùng Merge Patch, contract test cần phân biệt request **không có key**, request có **null** và request có **empty string**, vì provider xử lý chúng khác nhau.

### 7.1. Jackson serialization có thể vô tình đổi yêu cầu

Ví dụ:

```java
record UpdateCustomerRequest(String deliveryNote) {}
```

Với DTO chỉ có một trường `String`, ứng dụng khó thể hiện đồng thời “không cập nhật” và “xóa” nếu cả hai đều được biểu diễn bằng Java `null`. Thêm vào đó, cấu hình Jackson quyết định body gửi đi:

- `@JsonInclude(JsonInclude.Include.ALWAYS)` có thể giữ giá trị null trong JSON.
- `@JsonInclude(JsonInclude.Include.NON_NULL)` bỏ qua thuộc tính có giá trị Java null.
- `@JsonInclude(JsonInclude.Include.NON_EMPTY)` thường bỏ qua cả chuỗi rỗng và collection rỗng, cùng với null, theo quy tắc của Jackson.
- Cấu hình `ObjectMapper`, annotation từng trường và serializer tùy biến có thể thay đổi hành vi trên.

Ví dụ ý tưởng:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
record UpdateCustomerRequest(String deliveryNote) {}
```

Nếu `deliveryNote == null`, request có thể được serialize thành `{}`, khiến thao tác mong muốn **xóa thuộc tính** biến thành **không thay đổi** trong JSON Merge Patch. Đó là lỗi giao tiếp cần được phát hiện bằng consumer contract test kiểm tra **request body thực sự được gửi**.

Để hỗ trợ ba trạng thái, nhóm có thể dùng một mô hình patch thể hiện rõ `Unspecified`, `ExplicitNull` và `Present(value)`, hoặc tạo `ObjectNode` có kiểm soát:

```java
ObjectMapper mapper = new ObjectMapper();

// Không cập nhật: không đặt key.
ObjectNode unchanged = mapper.createObjectNode();

// Xóa: đặt JSON null.
ObjectNode removed = mapper.createObjectNode();
removed.putNull("deliveryNote");

// Đặt chuỗi rỗng: key có mặt với string "".
ObjectNode cleared = mapper.createObjectNode();
cleared.put("deliveryNote", "");
```

Đừng dựa vào JSON được viết bằng tay trong test; hãy gọi chính serializer/HTTP client của consumer để bảo vệ đúng dữ liệu mà ứng dụng gửi.

## 8. Provider verification: kiểm tra kết quả thực và cô lập dữ liệu

Provider test xác minh service Spring đang chạy có đáp ứng các interaction do consumer công bố hay không. Với các trạng thái có ý nghĩa khác nhau, đặt tên provider state rõ ràng:

| Provider state | Dữ liệu chuẩn bị | Response mục tiêu |
|---|---|---|
| `CUS-42 has no saved note` | Bản ghi chưa có ghi chú | `deliveryNote: null` nếu API quy ước vậy |
| `CUS-42 cleared the note` | Ghi chú là `""` | `deliveryNote: ""` |
| `CUS-42 uses legacy representation` | Cấu hình/phiên bản tạo response cũ | Không có key `deliveryNote` |
| `CUS-42 has a delivery note` | Ghi chú có nội dung | Chuỗi không rỗng |

Provider state là **điều kiện test**, không phải API production. Cần chuẩn bị dữ liệu trong đúng database hoặc mock dependency được application test sử dụng, dọn dẹp hoặc dùng transaction/cơ sở dữ liệu riêng để các interaction không ảnh hưởng lẫn nhau.

Một test riêng ở provider có thể kiểm tra **sự vắng mặt bắt buộc** của thuộc tính, ngoài verification mặc định của Pact:

```java
@Test
void legacyResponseMustOmitDeliveryNote() throws Exception {
    mockMvc.perform(
            get("/api/customers/CUS-42/preferences")
                .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andExpect(
            jsonPath("$.deliveryNote").doesNotExist());
}
```

Đây là ví dụ Spring MockMvc dành cho endpoint có quy ước **không được gửi** `deliveryNote`; test cần fixture hoặc setup dữ liệu legacy tương ứng. Với `jsonPath().doesNotExist()`, phải lưu ý matcher và cách nó xử lý null theo phiên bản thư viện. Nếu cần phân biệt một cách tuyệt đối giữa **key không tồn tại** và **key có mặt với null**, cách chắc chắn là đọc response thành `JsonNode` rồi kiểm tra `has("deliveryNote") == false`.

Ví dụ kiểm tra trực tiếp:

```java
String json = mockMvc.perform(
        get("/api/customers/CUS-42/preferences"))
    .andReturn()
    .getResponse()
    .getContentAsString();

JsonNode body = mapper.readTree(json);
assertFalse(body.has("deliveryNote"));
```

Không đánh đồng việc test consumer có mock response thiếu key với bằng chứng provider thật sẽ bỏ key. Hai bài test giải quyết hai câu hỏi khác nhau.

### Một lưu ý về dữ liệu trong database

Cột SQL `NULL`, chuỗi rỗng `''` và thuộc tính JSON không tồn tại là các khái niệm khác nhau. Nếu entity có `deliveryNote = null`, Jackson có thể serialize thành `{"deliveryNote":null}` hoặc bỏ key tùy `JsonInclude`. Nếu database lưu `""`, serializer có thể giữ hoặc bỏ key tùy cấu hình. Vì thế provider verification cần quan sát **HTTP response thực tế**, không chỉ assert giá trị trong entity.

## 9. Spring Cloud Contract: biểu diễn rõ body và sinh stub

Nếu nhóm dùng Spring Cloud Contract, có thể mô tả các trường hợp bằng các contract riêng để plugin sinh test cho provider và stub cho consumer. Ví dụ Groovy contract về null:

```groovy
Contract.make {
    description "Customer note is explicitly null"

    request {
        method 'GET'
        url '/api/customers/CUS-42/preferences'
    }

    response {
        status 200
        headers {
            contentType(applicationJson())
        }
        body('{"customerId":"CUS-42","deliveryNote":null}')
    }
}
```

Ví dụ body có chuỗi rỗng:

```groovy
Contract.make {
    description "Customer note has been cleared"

    request {
        method 'GET'
        url '/api/customers/CUS-42/preferences'
    }

    response {
        status 200
        headers {
            contentType(applicationJson())
        }
        body('{"customerId":"CUS-42","deliveryNote":""}')
    }
}
```

Cần chú ý cách Spring Cloud Contract xử lý matching JSON, sinh provider test và sinh WireMock stub trong **phiên bản cụ thể của dự án**. Việc ghi body không có `deliveryNote` trong contract chưa tự bảo đảm provider sẽ bị lỗi nếu trả thêm key, nếu cơ chế comparison đang cho phép trường ngoài dự kiến. Trường hợp “key phải vắng mặt” cần một assertion hoặc matcher kiểm tra vắng mặt rõ ràng, hoặc provider test bổ sung.

Các stub giúp consumer thử parser, nhưng không thay thế provider verification trên ứng dụng thật. Với các nhánh missing/null/empty, mỗi stub phải tạo đúng response mà nhánh consumer cần xử lý; tránh một stub quá tổng quát che khuất sự khác biệt.

## 10. Thiết kế test matrix theo hành vi nghiệp vụ

Không nên tạo tổ hợp mọi kiểu giá trị cho mọi field; số trường hợp sẽ tăng rất nhanh và nhiều case không có ý nghĩa. Bắt đầu với những phân biệt mà consumer thật sự xử lý.

Ví dụ ma trận cho `deliveryNote`:

| Case | Dữ liệu mock/provider | Kỳ vọng ở consumer | Loại test phù hợp |
|---|---|---|---|
| M1 | Key missing | Dùng fallback cho API cũ | Consumer contract test với mock response thiếu key |
| M2 | Key có JSON null | Chọn `NullNote` | Consumer contract test + provider verification `nullValue` |
| M3 | Key có `""` | Chọn `EmptyNote` | Consumer contract test + provider verification giá trị rỗng chính xác |
| M4 | Key có nội dung | Chọn `TextNote` | Consumer contract test + matcher phù hợp |
| M5 | Key có `[]` | Báo dữ liệu sai kiểu | Unit/integration test decoder; contract test nếu đây là rủi ro tích hợp cần bảo vệ |
| M6 | Key missing phải thật sự không xuất hiện | Không nhận thêm key | Provider test kiểm tra absence rõ ràng |
| M7 | Request patch bỏ key | Không thay đổi ghi chú | Consumer request contract + provider integration test |
| M8 | Request patch có `null` | Xóa ghi chú theo Merge Patch | Consumer request contract + provider test |
| M9 | Request patch có `""` | Gán chuỗi rỗng | Consumer request contract + provider test |

Tách rõ ba tầng xác minh:

1. **Consumer unit test:** kiểm tra logic phân nhánh của decoder, mapper, business service bằng input cụ thể.
2. **Consumer contract test:** gọi HTTP client/adapter thật vào Pact mock server hoặc stub để kiểm tra request phát ra và cách consumer xử lý response.
3. **Provider verification / provider integration test:** kiểm tra provider thực trả được response kỳ vọng, xử lý request đúng; bổ sung assertion vắng mặt khi đó là yêu cầu bắt buộc.

Một ma trận tốt vừa bao phủ những khác biệt có ý nghĩa vừa giữ cho hợp đồng gọn và ổn định.

## 11. Những thay đổi phá vỡ và cách phát hiện trước triển khai

Giả sử phiên bản checkout đang chạy phụ thuộc vào explicit null để biểu thị “chưa có ghi chú”. Provider thay đổi serializer từ mặc định sang `NON_NULL`:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
record PreferencesResponse(
    String customerId,
    String deliveryNote
) {}
```

Trước thay đổi:

```json
{"customerId":"CUS-42","deliveryNote":null}
```

Sau thay đổi:

```json
{"customerId":"CUS-42"}
```

Với consumer phân biệt `NullNote` và `MissingNote`, đây là một **thay đổi phá vỡ về ngữ nghĩa** mặc dù HTTP status vẫn `200` và JSON vẫn hợp lệ. Nếu Pact có interaction kỳ vọng `.nullValue("deliveryNote")`, provider verification sẽ phát hiện việc thiếu field.

Một số thay đổi đáng kiểm tra:

| Thay đổi provider | Consumer nào có thể bị ảnh hưởng | Bằng chứng kiểm thử |
|---|---|---|
| `null` → missing | Consumer phân biệt null với absence | Pact interaction kỳ vọng explicit null |
| `""` → `null` | Consumer dùng chuỗi rỗng như trạng thái riêng | Pact interaction kỳ vọng exact empty string |
| `[]` → `null` | Consumer duyệt collection mà không kiểm tra null | Matcher và test kiểu array |
| Missing → field mới xuất hiện | Consumer phụ thuộc bắt buộc vào absence hoặc parser từ chối unknown fields | Provider test absence, consumer parser test |
| `" "` → `""` | Consumer có logic giữ nguyên whitespace | Matcher exact value hoặc unit test liên quan |
| Request `null` → request bỏ key | Provider dùng JSON Merge Patch | Consumer contract test kiểm tra request body |
| Response `0` → missing | Consumer coi 0 là giá trị nghiệp vụ | Matcher theo số và presence |

Những kết quả Pact pass/fail chỉ có ý nghĩa khi hợp đồng chứa các ràng buộc đúng. Một hợp đồng chỉ kiểm tra HTTP `200` có thể không thấy thay đổi null → missing; một hợp đồng chỉ dùng type matcher không bảo vệ được giá trị rỗng chính xác.

Khi tích hợp Pact Broker, consumer publish pact kèm phiên bản, provider publish verification tương ứng. Trước triển khai, pipeline có thể dùng `can-i-deploy` với thông tin môi trường để đánh giá phiên bản mới có tương thích với các consumer còn chạy không. Nếu chưa có interaction phản ánh khác biệt missing/null/empty, Broker không thể tự suy ra rủi ro nghiệp vụ này.

## 12. Lỗi thường gặp khi viết contract test

**Gọi `hasNonNull()` để phân biệt missing và null.** Cả hai cùng trả `false`. Dùng `has()` trước hoặc kiểm tra `get()` và `NullNode` đúng cách.

**Coi Java `null` là JSON `null`.** Java `null` trong DTO có thể bắt nguồn từ field thiếu hoặc explicit null; serialization còn có thể bỏ key.

**Dùng `stringType` để bảo vệ chuỗi rỗng.** Matcher kiểm tra kiểu không thay thế yêu cầu giá trị đúng bằng `""`.

**Bỏ field khỏi response pact rồi kết luận provider không thể trả field đó.** Với matching response thông thường, Pact cho phép những field bổ sung không được consumer ràng buộc.

**Cho rằng mọi `PATCH` dùng quy tắc null = xóa.** Chỉ đúng theo quy tắc thích hợp, chẳng hạn JSON Merge Patch; phải xác định media type và API contract cụ thể.

**Coi `[]` và `null` giống nhau.** Hai giá trị khác kiểu và có thể làm code consumer xử lý khác hẳn.

**Bỏ qua whitespace.** `""`, `" "` và `"\n"` không giống nhau. Chuẩn hóa chỉ khi nghiệp vụ yêu cầu.

**Chỉ test response được dựng thủ công.** Kiểm tra fixture không đủ nếu HTTP adapter hoặc Jackson config của ứng dụng tạo/đọc JSON khác. Hãy chạy test qua client thật.

**Không cô lập provider state.** Một interaction để lại giá trị rỗng trong database có thể ảnh hưởng interaction kế tiếp kỳ vọng null, khiến test không ổn định.

## 13. Bài tập thực hành và cách suy luận

Một ứng dụng đặt hàng gọi provider để đọc mã giảm giá:

```json
{"couponCode": null}
```

Code consumer có các quy tắc:

- Nếu không có `couponCode`, xem là response từ phiên bản API cũ và bỏ qua giảm giá.
- Nếu có `couponCode: null`, xem là chưa gắn mã giảm giá.
- Nếu `couponCode: ""`, hiển thị “Mã giảm giá đã được xóa”.
- Nếu có chuỗi `"SAVE10"`, yêu cầu hệ thống tính giảm giá theo mã đó.

Hãy tự trả lời:

1. Có bao nhiêu trạng thái khác nhau về mặt nghiệp vụ? Trạng thái nào yêu cầu kiểm tra sự **hiện diện**?
2. Nếu dùng `record CouponDto(String couponCode)`, có giữ được tất cả thông tin không?
3. Pact nên chọn matcher nào khi cần bảo vệ `couponCode: ""`?
4. Nếu response pact không khai báo `couponCode`, provider verification có tự bảo đảm key bị thiếu không?
5. Nếu provider đổi `null` thành missing nhưng giữ `200`, hợp đồng nào có thể phát hiện thay đổi?
6. Nếu consumer gửi `{"couponCode":null}` theo JSON Merge Patch, provider được yêu cầu làm gì?

**Gợi ý:** Bốn trạng thái được nêu là bốn nhánh nghiệp vụ. DTO chỉ dùng `String` thường gộp missing và null. Exact-value matcher giúp phân biệt chuỗi rỗng với chuỗi bất kỳ. Bỏ field khỏi expected JSON chưa tạo assertion bắt buộc vắng mặt. Interaction kỳ vọng explicit null giúp bắt thay đổi null → missing. Trong JSON Merge Patch, giá trị null dùng để xóa thành viên khỏi tài liệu đích.

## 14. Checklist trước khi chốt hợp đồng

- [ ] Đã xác định trường nào **bắt buộc xuất hiện** và trường nào có thể thiếu.
- [ ] Đã xác định trường nào **cho phép JSON null** và hệ quả nghiệp vụ của null.
- [ ] Đã phân biệt `""`, chuỗi chỉ chứa khoảng trắng, `[]`, `{}`, `0` và `false`.
- [ ] Đã kiểm tra cấu hình Jackson khi serialize/deserialize và cách DTO xử lý field thiếu.
- [ ] Đã truy vết những nhánh consumer thực sự dùng, thay vì sao chép toàn bộ API schema.
- [ ] Đã chọn matcher Pact đúng: exact value, type matcher, null matcher hoặc ràng buộc array.
- [ ] Đã hiểu rằng việc **không khai báo field** trong expected response thường không có nghĩa là **bắt buộc field phải vắng mặt**.
- [ ] Đã thêm test rõ về absence nếu đó là một quy tắc bắt buộc.
- [ ] Đã phân biệt phương thức cập nhật và media type, đặc biệt JSON Merge Patch.
- [ ] Đã chuẩn bị provider state riêng cho mỗi trường hợp dữ liệu.
- [ ] Đã xác minh provider thực tế và gắn kết quả với phiên bản hợp đồng trong pipeline.

Phân biệt **missing**, **null** và **empty** là quyết định thiết kế hợp đồng, không chỉ là chi tiết cú pháp JSON. Khi xác định chính xác điều mã consumer đang phụ thuộc, biểu diễn đúng bằng matcher hoặc assertion phù hợp, rồi xác minh trên ứng dụng provider thật, nhóm có thể phát hiện thay đổi phá vỡ tích hợp sớm mà vẫn giữ hợp đồng linh hoạt trước những thay đổi không ảnh hưởng đến consumer.
