# Kiểm tra polymorphic type và type confusion

Bài học thuộc phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, trong chương **Serialization và deserialization**. Phạm vi này thiết kế kiểm soát dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát giúp phòng chống injection, XSS, xử lý tệp nguy hiểm và rò rỉ dữ liệu qua log, API, shell.

Deserialization chuyển dữ liệu từ một representation như JSON, XML hoặc message format thành object trong ứng dụng. Khi dữ liệu mô tả một kiểu cụ thể hoặc một object thuộc một trong nhiều subtype, serializer có thể cần hỗ trợ **polymorphism**. Nếu ứng dụng để dữ liệu bên ngoài quyết định tùy ý class nào được khởi tạo, attacker có thể tạo type confusion, kích hoạt hành vi ngoài hợp đồng hoặc đưa object không mong muốn vào các tầng xử lý.

Nguyên tắc an toàn là **chỉ cho phép một tập subtype được ứng dụng khai báo trước, dùng discriminator ổn định và tường minh, từ chối type không nhận diện, rồi validate object sau khi deserialize**. Không dùng tên class, assembly name hoặc đường dẫn class do client gửi để tải và khởi tạo kiểu tùy ý. Không coi việc parse thành công là bằng chứng object hợp lệ hoặc người gửi có quyền sử dụng nó.

## 1. Polymorphic deserialization là gì?

Polymorphism cho phép một contract cơ sở đại diện cho nhiều kiểu cụ thể. Ví dụ, một API thanh toán có thể nhận một `PaymentRequest` với các subtype `CardPaymentRequest` và `BankTransferRequest`. Cả hai cùng có trường chung như mã đơn hàng, nhưng mỗi subtype có dữ liệu riêng.

Một JSON message có thể dùng discriminator để chỉ subtype:

~~~json
{
  "type": "card",
  "orderId": "order-opaque-id",
  "tokenRef": "payment-token-reference"
}
~~~

Giá trị `type` là một nhãn trong protocol, không phải tên class cần được nạp từ runtime. Ứng dụng ánh xạ `"card"` tới subtype đã đăng ký trong code. Nếu nhận `"unknown"`, `"System.SomeType"` hoặc một tên không nằm trong allowlist, deserialization phải thất bại theo chính sách.

Ví dụ contract:

~~~text
PaymentRequest
  ├── CardPaymentRequest
  └── BankTransferRequest
~~~

Một thiết kế an toàn có các đặc điểm:

- Contract cơ sở và các subtype được định nghĩa trong code đáng tin cậy.
- Discriminator là giá trị enum/string ổn định, không phải tên class tùy ý.
- Mỗi discriminator chỉ ánh xạ tới đúng một subtype đã được cho phép.
- Unknown discriminator, thiếu discriminator hoặc subtype không được phép bị từ chối.
- Object sau khi tạo được validate về trường, miền giá trị và bất biến nghiệp vụ.

## 2. Type confusion và rủi ro khi tin kiểu do input chỉ định

Type confusion xảy ra khi ứng dụng hiểu một giá trị hoặc object theo kiểu khác với kiểu mà contract, caller hoặc tầng xử lý mong đợi. Với deserialization, rủi ro tăng khi metadata trong payload có thể điều khiển trực tiếp class được khởi tạo.

Các hậu quả có thể gồm:

- **Khởi tạo kiểu ngoài dự kiến:** runtime nạp class mà API không định hỗ trợ.
- **Gadget chain hoặc side effect:** một số class có hành vi trong constructor, setter, callback hoặc hook deserialization; tổ hợp class không an toàn có thể gây thực thi hành vi ngoài ý muốn.
- **Bypass validation:** dữ liệu được deserialize thành subtype có quy tắc kiểm tra khác hoặc bỏ qua validator dự kiến.
- **Authorization confusion:** tầng sau tin rằng object thuộc một loại đã được xác thực trong khi payload đã khiến nó trở thành loại khác.
- **Mass assignment:** thuộc tính ngoài DTO được ánh xạ vào object có quyền hoặc trạng thái nhạy cảm.
- **Logic confusion:** một trường discriminator, role hoặc action bị hiểu khác nhau giữa gateway, service và domain layer.
- **Từ chối dịch vụ:** object graph lồng sâu, tham chiếu phức tạp hoặc subtype tốn tài nguyên làm tăng CPU/bộ nhớ.

Không phải mọi polymorphic deserialization đều nguy hiểm. Rủi ro nằm ở việc mở rộng tập type quá mức, dùng metadata do input điều khiển mà không có allowlist, hoặc tin object được tạo ra mà không kiểm tra các điều kiện sau deserialize.

## 3. Discriminator là nhãn protocol, không phải tên class

Một discriminator nên là một nhãn nhỏ, ổn định và có ý nghĩa nghiệp vụ:

| Discriminator | Subtype được ánh xạ trong ứng dụng |
|---|---|
| `card` | `CardPaymentRequest` |
| `bank_transfer` | `BankTransferRequest` |
| `refund` | `RefundRequest` |

Không nhận giá trị như:

- Tên đầy đủ của class hoặc package.
- Assembly-qualified type name hoặc tên module Python.
- Đường dẫn file hoặc tên thư viện.
- Một chuỗi tùy ý được đưa vào `Class.forName`, reflection, `Type.GetType`, import động hoặc cơ chế tương đương.

Mapping nên được khai báo tĩnh trong code hoặc registry được quản trị bởi ứng dụng:

~~~js
const requestTypes = new Map([
  ["card", CardPaymentRequest],
  ["bank_transfer", BankTransferRequest]
]);

function createRequest(payload) {
  if (
    payload === null ||
    typeof payload !== "object" ||
    Array.isArray(payload) ||
    typeof payload.type !== "string"
  ) {
    throw new Error("Invalid request type");
  }

  const RequestType = requestTypes.get(payload.type);
  if (!RequestType) {
    throw new Error("Unsupported request type");
  }

  return validateRequest(new RequestType(payload));
}
~~~

Đây là minh họa về allowlist; constructor không nên nhận object tùy ý rồi gán toàn bộ thuộc tính. Trong ứng dụng thực tế, parse từng trường đã biết, kiểm tra kiểu và miền giá trị, sau đó tạo object qua factory hoặc mapper có kiểm soát. Không dùng `Object.assign(instance, payload)` cho object có thuộc tính nhạy cảm hoặc setter.

## 4. Chỉ bật polymorphism ở những contract cần thiết

Không bật default typing hoặc auto-discovery subtype toàn cục chỉ để hỗ trợ một API. Cấu hình nên có phạm vi hẹp:

- Chỉ các base type cụ thể được phép polymorphic.
- Chỉ các subtype được đăng ký rõ ràng mới được deserialize.
- Dùng discriminator dạng tên logic thay vì class name.
- Unknown subtype phải bị từ chối; không fallback sang kiểu rộng như `Object`, `Any` hoặc base class nếu điều đó làm mất kiểm soát.
- Không dùng polymorphic deserialization cho session, authorization claim, cấu hình bảo mật hoặc dữ liệu nhạy cảm nếu không có nhu cầu rõ ràng.
- Với dữ liệu lưu trữ lâu dài, version hóa schema và có migration thay vì phụ thuộc tên class nội bộ.

Nếu chỉ cần JSON object thông thường, deserialize thành DTO cố định hoặc cấu trúc dữ liệu trung tính rồi map sang domain model. Không bật polymorphism chỉ vì serializer hỗ trợ tính năng đó.

## 5. Ví dụ an toàn với System.Text.Json trong .NET

Trong .NET 7 trở lên, `System.Text.Json` hỗ trợ khai báo subtype được phép bằng attribute. Ví dụ:

~~~csharp
using System.Text.Json.Serialization;

[JsonPolymorphic(TypeDiscriminatorPropertyName = "type")]
[JsonDerivedType(typeof(CardPaymentRequest), "card")]
[JsonDerivedType(typeof(BankTransferRequest), "bank_transfer")]
public abstract class PaymentRequest
{
    public required string OrderId { get; init; }
}

public sealed class CardPaymentRequest : PaymentRequest
{
    public required string TokenReference { get; init; }
}

public sealed class BankTransferRequest : PaymentRequest
{
    public required string BankAccountReference { get; init; }
}
~~~

Deserialize theo base contract:

~~~csharp
var options = new JsonSerializerOptions
{
    UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow
};

PaymentRequest request =
    JsonSerializer.Deserialize<PaymentRequest>(json, options)
    ?? throw new JsonException("Missing payment request");
~~~

Các discriminator `"card"` và `"bank_transfer"` được ánh xạ tường minh. Khi discriminator không được nhận diện, serializer mặc định từ chối nếu không cấu hình fallback xử lý khác. Không thêm fallback sang subtype rộng chỉ để chấp nhận mọi payload. `UnmappedMemberHandling.Disallow` là lựa chọn schema đóng khi phù hợp với protocol; nếu cần tương thích trường mở rộng, hãy định nghĩa rõ chính sách versioning thay vì bỏ qua tùy tiện.

Sau deserialize, vẫn phải kiểm tra:

- `OrderId` có tồn tại và thuộc người gọi hay không.
- `TokenReference` hoặc `BankAccountReference` có định dạng và quyền sử dụng phù hợp.
- Subtype được phép trong trạng thái và endpoint hiện tại.
- Giá trị có nằm trong miền nghiệp vụ và giới hạn tài nguyên hay không.

Attribute polymorphism cần được kiểm thử theo phiên bản .NET thực tế. Không bật cơ chế default typing hoặc custom converter tự nạp kiểu từ payload. Nếu dùng custom converter, converter phải dùng mapping allowlist tương đương và từ chối discriminator không hợp lệ.

## 6. Ví dụ an toàn với Jackson trong Java

Với Jackson, dùng `JsonTypeInfo.Id.NAME` và danh sách subtype được khai báo rõ:

~~~java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "type"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPaymentRequest.class, name = "card"),
    @JsonSubTypes.Type(value = BankTransferRequest.class, name = "bank_transfer")
})
public abstract class PaymentRequest {
    public String orderId;
}
~~~

Đọc JSON theo base type:

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE);

PaymentRequest request =
    mapper.readValue(json, PaymentRequest.class);
~~~

Không dùng `JsonTypeInfo.Id.CLASS` hoặc `Id.MINIMAL_CLASS` cho dữ liệu không tin cậy vì chúng gắn metadata với tên class runtime. Tránh bật `activateDefaultTyping` rộng cho object graph đến từ client. Nếu hệ thống cũ buộc phải dùng default typing, cần một `PolymorphicTypeValidator` giới hạn chặt package/type được phép, nhưng ưu tiên chuyển sang discriminator theo tên logic và subtype allowlist.

Kiểm tra thêm cấu hình mix-in, module, custom deserializer và annotation từ dependency. Một cấu hình an toàn ở DTO chính không bảo đảm mọi nested property hoặc thư viện khác đều có cùng chính sách.

## 7. Python và các serializer không tự có type allowlist

Với JSON trong Python, cách đơn giản là parse thành kiểu dữ liệu cơ bản rồi ánh xạ discriminator qua registry cố định:

~~~python
import json

def parse_payment_request(raw: str):
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise ValueError("Expected an object")

    kind = payload.get("type")
    if kind == "card":
        return parse_card_request(payload)
    if kind == "bank_transfer":
        return parse_bank_transfer_request(payload)

    raise ValueError("Unsupported request type")
~~~

Mỗi hàm `parse_*` chỉ đọc các trường được định nghĩa, kiểm tra kiểu, độ dài và miền giá trị rồi tạo DTO tương ứng. Không dùng `globals()`, `getattr(module, user_value)`, `importlib` hoặc `eval` để tìm class theo chuỗi trong payload.

Đặc biệt, không deserialize dữ liệu không tin cậy bằng `pickle`. Pickle có thể gọi hành vi trong quá trình unpickle và không phải định dạng trao đổi an toàn cho dữ liệu do client hoặc đối tác gửi. Tương tự, tránh YAML loader có khả năng khởi tạo object tùy ý; dùng safe loader và schema rõ ràng nếu cần YAML.

JSON parser chuẩn thường chỉ tạo dictionary, list, string, number, boolean và null. Việc ánh xạ các cấu trúc này sang class nghiệp vụ nên là bước riêng có allowlist, validation và authorization.

## 8. Kiểm tra toàn bộ object graph, không chỉ discriminator ở root

Một object hợp lệ ở cấp root vẫn có thể chứa nested object hoặc collection với type không được phép. Kiểm tra:

- Mọi trường polymorphic lồng nhau.
- Phần tử trong list/map có subtype nào được chấp nhận.
- Độ sâu object graph, số node và số phần tử.
- Tham chiếu vòng hoặc cấu trúc lặp nếu định dạng và serializer hỗ trợ.
- Trường bổ sung và trường trùng lặp.
- Giá trị discriminator xuất hiện nhiều lần hoặc sai vị trí.
- Trạng thái của object sau callback, setter hoặc custom converter.

Đặt giới hạn kích thước request trước khi deserialize. Sau đó áp dụng giới hạn độ sâu, số phần tử và độ dài string phù hợp với contract. Nếu serializer hỗ trợ giới hạn depth, đặt giá trị tường minh; giới hạn ở reverse proxy hoặc HTTP server không thay thế giới hạn ở tầng object graph.

Không cho phép một nested property dùng `Object`, `object`, `Any` hoặc kiểu tổng quát nếu không có lý do. Kiểu càng rộng thì càng khó chứng minh những subtype nào có thể xuất hiện.

## 9. Kiểm tra schema và bất biến sau deserialize

Deserialization chỉ chứng minh dữ liệu có thể được chuyển thành một object theo quy tắc serializer. Nó không chứng minh object đáp ứng hợp đồng API hoặc hợp lệ trong nghiệp vụ.

Validation sau deserialize nên kiểm tra:

1. **Cấu trúc:** trường bắt buộc, trường không nhận diện, nullability và nested shape.
2. **Kiểu:** string, integer, decimal, boolean, enum hoặc subtype cụ thể.
3. **Miền giá trị:** min/max, độ dài, số lượng, định dạng và precision.
4. **Quan hệ:** các trường liên quan phải nhất quán, ví dụ subtype `card` phải có token reference và không nhận bank account reference.
5. **Trạng thái:** hành động có hợp lệ ở trạng thái hiện tại của tài nguyên không.
6. **Authorization:** người gọi có quyền thực hiện action trên object và tài nguyên cụ thể không.

Không để constructor hoặc setter tự thực hiện side effect như ghi database, gửi email, gọi mạng hoặc thay đổi quyền trong lúc deserialize. Tạo DTO thuần dữ liệu trước; chỉ gọi service/domain action sau khi validation và authorization thành công.

## 10. Không deserialize trực tiếp thành domain entity hoặc object có quyền

DTO đầu vào nên tách khỏi domain entity, ORM model, security principal và cấu hình nội bộ. Nếu deserialize trực tiếp vào object có trường như `isAdmin`, `ownerId`, `status`, `balance` hoặc `permissions`, client có thể thử gán thuộc tính mà API không định cho phép.

Mẫu xử lý:

~~~text
Untrusted JSON
    ↓
Parser + subtype allowlist
    ↓
Transport DTO
    ↓
Schema and business validation
    ↓
Authorization
    ↓
Explicit mapping
    ↓
Domain command/service
~~~

Chỉ map các trường mà endpoint cho phép. Giá trị owner, actor, tenant hoặc role phải lấy từ security context đáng tin cậy và kiểm tra ở server, không lấy từ discriminator hay payload. Một subtype hợp lệ không có nghĩa người gọi có quyền thực hiện hành động tương ứng.

## 11. Versioning và tương thích schema

Discriminator và subtype là một phần của protocol bên ngoài; thay đổi chúng có thể ảnh hưởng client cũ, message queue và dữ liệu lưu trữ.

- Dùng nhãn ổn định, không phụ thuộc namespace hoặc tên class.
- Version hóa contract khi cấu trúc hoặc ngữ nghĩa thay đổi đáng kể.
- Quy định rõ hành vi với discriminator cũ, mới hoặc không biết.
- Từ chối unknown type theo mặc định; nếu cần tương thích, xử lý qua adapter version cụ thể có giới hạn.
- Không tự động fallback unknown type sang subtype mặc định nếu điều đó thay đổi ý nghĩa hoặc quyền.
- Khi đổi tên class nội bộ, không cần đổi discriminator nếu protocol không thay đổi.
- Có kế hoạch migrate dữ liệu đã lưu trước khi loại bỏ subtype cũ.

Đối với message queue, một consumer có thể nhận message được tạo bởi producer phiên bản mới hơn. Nên có dead-letter hoặc quarantine queue cho message không hỗ trợ; không thử deserialize lại bằng cấu hình permissive hơn. Ghi metadata version và reason code, không log raw payload.

## 12. Kiểm thử type confusion và unknown subtype

Test nên chứng minh serializer chỉ tạo các subtype trong allowlist, từ chối type lạ và không thực hiện side effect trước khi validation hoàn tất.

Ma trận kiểm thử:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Discriminator hợp lệ `card` | Tạo đúng `CardPaymentRequest` |
| Discriminator hợp lệ `bank_transfer` | Tạo đúng `BankTransferRequest` |
| Discriminator không nhận diện | Từ chối; không fallback sang kiểu rộng |
| Thiếu discriminator khi bắt buộc | Từ chối |
| Payload chứa tên class/assembly/module | Không nạp hoặc khởi tạo class theo chuỗi |
| Subtype hợp lệ nhưng thiếu field bắt buộc | Schema validation từ chối |
| Subtype hợp lệ nhưng field sai kiểu/ngoài miền | Validation từ chối |
| Nested object có discriminator lạ | Từ chối toàn bộ message |
| Trường quyền như `isAdmin` hoặc `ownerId` do client gửi | Bị bỏ qua hoặc từ chối theo schema; quyền lấy từ server |
| Trường bổ sung không được phép | Từ chối nếu contract dùng schema đóng |
| Object graph quá sâu hoặc quá lớn | Từ chối theo giới hạn trước khi cạn tài nguyên |
| Custom converter hoặc subtype registry thay đổi | Regression test xác nhận allowlist vẫn được giữ |
| Message phiên bản mới hơn consumer | Từ chối/quarantine theo protocol; không bật deserialization rộng |
| Validation/authorization thất bại | Không có side effect hoặc ghi dữ liệu |

Có thể dùng property-based test hoặc fuzzing với discriminator, nested structure và kiểu dữ liệu biên. Test phải chạy trong môi trường cô lập với fixture vô hại; không cần đưa gadget payload hoặc class nguy hiểm vào production. Quan sát cả kết quả deserialize, object type được tạo, log, response và side effect.

## 13. Sai lầm thường gặp

| Sai lầm | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| Bật default typing cho toàn bộ object graph | Input có thể chọn class runtime ngoài dự kiến | Chỉ bật polymorphism trên base type cần thiết và subtype allowlist |
| Dùng tên class làm discriminator | Gắn protocol với runtime và có thể kích hoạt nạp class tùy ý | Dùng nhãn logic ổn định như `card` |
| Cho unknown type fallback sang `Object`/`Any` | Mất contract và làm tầng sau hiểu sai dữ liệu | Từ chối hoặc quarantine |
| Chỉ kiểm tra root discriminator | Nested object vẫn có thể chứa subtype không được phép | Áp dụng allowlist ở mọi polymorphic boundary |
| Deserialize thẳng vào ORM/domain entity | Có thể mass assignment hoặc side effect | Dùng DTO và mapping tường minh |
| Tin parse thành công là hợp lệ | Serializer không kiểm tra đầy đủ bất biến nghiệp vụ | Schema, business validation và authorization sau deserialize |
| Dùng pickle cho input không tin cậy | Unpickle có thể thực thi hành vi | Dùng JSON/protocol dữ liệu an toàn với mapping tường minh |
| Bỏ qua unknown field mà không có policy | Che giấu sai lệch contract và lỗi tích hợp | Schema đóng hoặc versioning có chủ đích |
| Log toàn bộ payload khi lỗi | Có thể lộ PII, token và dữ liệu nhạy cảm | Log type label, version, reason code và correlation ID |

## 14. Checklist review

- [ ] Xác định rõ endpoint/message nào thực sự cần polymorphic deserialization.
- [ ] Contract cơ sở và subtype được khai báo trong code hoặc registry tin cậy.
- [ ] Discriminator là nhãn logic ổn định, không phải class/module/assembly name.
- [ ] Unknown, thiếu hoặc sai discriminator bị từ chối theo mặc định.
- [ ] Không bật default typing hoặc auto-discovery type toàn cục cho dữ liệu không tin cậy.
- [ ] Mọi nested polymorphic property đều có allowlist và schema riêng.
- [ ] Có giới hạn kích thước, độ sâu, số node, collection và thời gian xử lý.
- [ ] Object được deserialize vào DTO, không trực tiếp vào domain entity hoặc security principal.
- [ ] Validation cấu trúc, kiểu, miền và bất biến nghiệp vụ chạy trước side effect.
- [ ] Authorization dựa trên identity/session phía server, không dựa vào trường trong payload.
- [ ] Custom converter, mix-in, module và dependency không mở rộng type set ngoài dự kiến.
- [ ] Versioning và unknown-type handling có contract rõ.
- [ ] Không dùng pickle hoặc loader có khả năng khởi tạo object tùy ý cho input không tin cậy.
- [ ] Log/response không chứa raw payload hoặc exception nhạy cảm.
- [ ] Có regression test cho unknown type, nested type, type confusion và side effect.

## Kết luận

Polymorphic deserialization chỉ an toàn khi ứng dụng kiểm soát rõ subtype nào được phép xuất hiện. Dùng discriminator logic và allowlist tĩnh; từ chối unknown type; tránh class name, assembly name, default typing hoặc cơ chế nạp class theo input. Kiểm tra toàn bộ object graph, schema, miền giá trị và bất biến sau deserialize, rồi mới authorization và thực hiện side effect. Tách transport DTO khỏi domain entity, đặt giới hạn tài nguyên và kiểm thử cả subtype hợp lệ, subtype lạ, nested type và các trường quyền. Parse thành công chỉ là bước chuyển representation, không phải bằng chứng dữ liệu hoặc hành động đã được tin cậy.
