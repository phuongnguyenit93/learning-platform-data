# Type allowlist

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **type allowlist** (danh sách kiểu được phép) trong deserialization: chỉ chuyển dữ liệu bên ngoài thành các kiểu **được ứng dụng khai báo trước**, mặc định từ chối những kiểu còn lại.
- Phân biệt **data format**, **schema**, **type discriminator**, **class name**, **runtime object**, **object graph** và **gadget**; hiểu vì sao việc tự khôi phục đối tượng theo tên lớp từ client tạo ranh giới thực thi nguy hiểm.
- Thiết kế **fixed DTO**, mapping rõ từ tag nghiệp vụ sang một số kiểu cụ thể, và chính sách từ chối loại không nhận biết.
- Biết giới hạn của **denylist**, package-prefix allowlist, parser safe mode, custom deserializer và native serialization filter; không xem allowlist là thuốc chữa mọi lỗi.
- Đọc được ví dụ an toàn hơn trong Java/Jackson, Java native serialization, Python JSON/PyYAML/pickle, .NET và JavaScript mà không nhầm một cơ chế với cơ chế khác.
- Kiểm tra **nested types, collections, polymorphic fields, type aliases, schema versioning, recursion, payload size** cùng các nguồn dữ liệu gián tiếp như queue, cache, database và file.
- Xây test từ chối unknown type IDs, unexpected object graphs, malformed input, resource exhaustion và kiểm **authorization** sau parse.

Bài thuộc chương **Deserialization**, module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module khảo sát lỗi injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi (SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection). Ở đây ranh giới đặc biệt là **serialized data → runtime types/object graph**: khi một parser được phép chọn class, constructor, converter hoặc hook theo input, dữ liệu có thể được nâng thành hành vi. Không có SPECIAL_NOTE bổ sung.

## 1. Từ dữ liệu sang đối tượng: đâu là điểm rủi ro?

Giả sử một API nhận yêu cầu gửi thông báo:

~~~json
{
  "channel": "email",
  "recipient": "user@example.test",
  "message": "Xin chào"
}
~~~

Backend cần tạo **một lệnh nghiệp vụ đã được kiểm soát** như `EmailNotification`, không cần cho caller chọn class name của bất kỳ thư viện nào.

Thiết kế nguy hiểm khi input lại được dùng như:

~~~json
{
  "@class": "some.runtime.ClassName",
  "properties": {
    "arbitrary": "data"
  }
}
~~~

Nếu deserializer **tự động khởi tạo lớp được chỉ bởi tên trong payload**, nó có thể mở rộng tập đối tượng mà người gửi được phép làm xuất hiện trong runtime. Những lớp và cơ chế đặc biệt như constructor, setters, type converters, magic methods hoặc callback có thể tạo side effects tùy ngôn ngữ, thư viện và cấu hình.

Không phải mọi object được deserialize đều dẫn tới code execution. Nhưng để ngăn **quyền chọn runtime type**, ứng dụng cần câu trả lời rõ: **danh sách kiểu nào được phép hình thành từ một ranh giới không tin cậy?**

## 2. Khái niệm: type allowlist là gì?

**Type allowlist** là tập hữu hạn những kiểu mà một đường deserialize được phép tạo hoặc gắn vào một vị trí. Tập này do **code hoặc cấu hình tin cậy** xác định, không do payload tự bổ sung.

Ví dụ:

~~~text
Phần tử nghiệp vụ: NotificationCommand
Chỉ nhận:
  - email  → EmailNotificationDto
  - sms    → SmsNotificationDto

Không nhận:
  - arbitrary Java class name
  - unknown discriminator
  - arbitrary plugin implementation
  - bất kỳ subtype nào chỉ vì kế thừa base class
~~~

Nguyên tắc **default deny**:

1. Kiểu mong đợi được xác định trước.
2. Nếu cần đa hình, discriminator là **enum/tag nghiệp vụ ổn định**, không phải fully qualified class name.
3. Mỗi tag ánh xạ đến đúng **một DTO/converter được review**.
4. Loại không có mapping phải được từ chối, không fallback sang reflection, class loader hoặc type resolver tổng quát.
5. Sau khi parse được kiểu hợp lệ, vẫn kiểm **schema, giá trị, quyền hành động và resource limits**.

Allowlist giải quyết **tập kiểu có thể được tạo**, chứ không thay các lớp phòng vệ còn lại.

## 3. Vì sao đây là một dạng injection ở ranh giới type?

Một payload dữ liệu bình thường:

~~~text
Serialized string/bytes
     ↓
Parser đọc cú pháp JSON/XML/YAML/binary
     ↓
Object materializer tạo runtime value
     ↓
Business logic sử dụng value
~~~

Nếu caller có thể chọn runtime class:

~~~mermaid
flowchart TD
  U["Untrusted bytes / JSON / YAML / binary"] --> P["Parser"]
  P --> D{"Ai chọn runtime type?"}
  D -->|"Code định nghĩa fixed DTO"| F["Known DTO + schema validation"]
  D -->|"Payload điều khiển class name"| X["Dynamic class resolver"]
  X --> R["Arbitrary permitted classes / hooks / gadgets"]
  F --> B["Authorization + business logic"]
  R --> B
  B --> O["Side effects theo quyền ứng dụng"]
~~~

Ở nhánh nguy hiểm, người gửi **không chỉ chọn dữ liệu**, mà còn ảnh hưởng **thực thể/hành vi** mà runtime phải khởi tạo hoặc xử lý. Đó là trust-boundary violation tương tự tinh thần injection, dù cơ chế khác SQL hoặc shell.

Tên lớp trong payload không phải lúc nào cũng nguy hiểm nếu chỉ được đọc như text. Rủi ro phát sinh khi code **resolve và instantiate** nó hoặc giao tiếp với các hooks có side effects.

## 4. Những khái niệm dễ bị nhầm

| Khái niệm | Ý nghĩa | Có đủ để bảo vệ không? |
| --- | --- | --- |
| **Parser** | Đọc cú pháp input | Không, có thể chỉ tạo map hoặc vật thể phức tạp |
| **Fixed DTO** | Kiểu đầu ra do code chỉ định | Tốt để thu hẹp bề mặt, vẫn cần schema và quyền |
| **Type discriminator** | Tag như `kind:"email"` | Chỉ an toàn nếu mapping hữu hạn và tin cậy |
| **Class name** | Tên runtime như package + class | Không nên nhận từ bên ngoài làm quyền khởi tạo |
| **Type allowlist** | Tập kiểu được phép | Giảm bề mặt type, không chặn mọi side effect |
| **Value validation** | Kiểm range/format/enum | Cần bổ sung sau khi chọn type |
| **Object graph** | Toàn bộ các đối tượng lồng nhau | Phải xem cả nested types, không chỉ root |
| **Gadget** | Class/method có thể tạo side effect trong một chuỗi deserialization | Không thể chỉ suy an toàn từ tên lớp |
| **Authorization** | Kiểm principal được thực hiện action nào | Không thể thay bằng allowed type |
| **Resource limits** | Max bytes/depth/array/refs/time | Cần để chống DoS và parser abuse |

Ví dụ: một DTO `DeleteFileCommand` có thể nằm trong allowlist nhưng **người gọi chưa được phép xóa file đó**. Loại hợp lệ không chứng minh hành động hợp lệ.

## 5. Mô hình nguồn → trust boundary → sink

Nguồn không tin cậy gồm:

- JSON API, webhook, form hoặc multipart metadata.
- Queue messages do tenant khác, microservice khác hoặc producer bị compromise đưa tới.
- Cache entries, database records có thể do user hoặc đối tác chỉnh.
- YAML/JSON config được upload, backup/import files.
- Cookies/session data nếu client được sửa hoặc signature không được verify đúng.
- Object storage, archive contents, XML/SOAP, serialized binary blobs.
- Kết quả AI hoặc tool/agent được lấy từ văn bản không tin cậy.

**Không coi dữ liệu đáng tin chỉ vì nó đi qua database hoặc queue.** Nếu có actor khác điều khiển được bytes thì tại điểm deserialize nó vẫn là dữ liệu không đáng tin.

Các sink rủi ro:

- `ObjectInputStream.readObject()` trên serialized Java objects.
- Python `pickle.loads()` hoặc tương tự đối với untrusted data.
- Ruby `Marshal.load` hoặc PHP `unserialize` với object hooks nếu dùng tùy tiện.
- YAML loader cho phép instantiation of application-specific objects.
- JSON/XML library bật **polymorphic type resolution** từ type id/class name không kiểm soát.
- Dynamic reflection/plugin loading từ trường `type`, `class` hoặc `module`.
- Converter có logic tùy ý được tự chọn bằng data.

Một parser chỉ tạo string/list/map **không tự là gadget instantiator**, nhưng code nghiệp vụ vẫn có thể sai khi dùng kết quả để gọi dynamic methods, build expressions hoặc mutate object prototypes.

## 6. Nguyên tắc thiết kế: schema-first, type-second, action-last

~~~text
Input bytes
   ↓
Request size / content type / transport policy
   ↓
Syntax parser → JSON primitives / DTO cố định
   ↓
Type allowlist (chỉ khi thực sự cần union)
   ↓
Validate nested schema + enum + length + range
   ↓
Map sang domain command có kiểu do server định nghĩa
   ↓
Authenticate + authorize principal / resource / action
   ↓
Chạy business handler đã đăng ký cố định
~~~

Tách ba câu hỏi:

1. **Có phải dữ liệu thuộc kiểu được hỗ trợ không?**
2. **Giá trị của kiểu ấy có hợp lệ không?**
3. **Chủ thể hiện tại có quyền thực hiện hành động tương ứng không?**

Không dùng `type` field từ request để trực tiếp chọn tên method, bean, module, shell command hay runtime class. Không dùng deserialization như một **factory tổng quát** cho bất kỳ class được nạp trong tiến trình.

## 7. Cố định root DTO thường tốt hơn polymorphic deserialization

Nếu API chỉ nhận một cấu trúc:

~~~json
{
  "recipient": "user@example.test",
  "message": "Xin chào"
}
~~~

hãy parse thẳng vào DTO kiểu `EmailRequest`, không cần `@class`, `__type`, `$type` hay resolver đa hình.

Một thiết kế dữ liệu tốt:

~~~text
EmailRequest
  recipient: string
  message: string
  scheduleAt: ISO date-time (optional)
~~~

Sau khi parse:

- Validate email/length và loại ký tự không phù hợp.
- Kiểm account có quyền gửi thông báo đến recipient không.
- Áp quota/rate limit và chống spam.
- Xử lý side effects qua service đã cố định.
- Không cho client chọn implementation `EmailService`, `TemplateEngine` hoặc `FileWriter`.

**Nếu bài toán không thật sự cần subtype**, tránh bật polymorphic deserialization toàn cục. Giảm số lớp được phép thường hiệu quả hơn viết một allowlist rất lớn.

## 8. Khi cần đa hình: dùng tag nghiệp vụ thay vì class name

Một request có hai dạng:

~~~json
{
  "kind": "email",
  "recipient": "user@example.test",
  "message": "Xin chào"
}
~~~

hoặc:

~~~json
{
  "kind": "sms",
  "phone": "+84900000000",
  "message": "Nhắc lịch"
}
~~~

Một registry được code quản lý:

~~~text
email  → EmailRequestDto
sms    → SmsRequestDto
other  → reject
~~~

Ưu điểm:

- Wire protocol không phụ thuộc package/class names.
- Deploy refactor tên class không làm đổi contract API.
- Không thể chọn class ngoài registry bằng cách khai `@class`.
- Mỗi kind có schema riêng, quota và authorization riêng.
- Dễ test những tag không được hỗ trợ và tài liệu hóa version.

**Không dùng tag như một tên lớp gián tiếp:** gọi `Class.forName(kind)`, `import_module(kind)` hoặc truy tìm service name theo raw string vẫn giữ nguyên nguy cơ dynamic type selection.

## 9. JavaScript: JSON.parse không tự tạo class tùy ý

JavaScript có thể đọc JSON thành object thông thường:

~~~js
const raw = '{"kind":"email","recipient":"user@example.test","message":"Hi"}';
const data = JSON.parse(raw);
~~~

`JSON.parse` **không thực thi JavaScript** và không tự dựng một instance của application class chỉ vì object có thuộc tính `"kind"` hoặc `"@class"`.

Nhưng lỗi có thể xuất hiện nếu code tiếp tục:

~~~js
// KHÔNG NÊN: type field điều khiển dynamic module loading.
const Type = require("./types/" + data.kind);
const instance = new Type(data);
~~~

hoặc sử dụng tên method/constructor từ input mà không kiểm soát.

Một hướng có allowlist:

~~~js
const HANDLERS = Object.freeze({
  email: validateAndHandleEmail,
  sms: validateAndHandleSms
});

function dispatchMessage(input, principal) {
  if (!input || typeof input !== "object" ||
      Array.isArray(input) ||
      typeof input.kind !== "string" ||
      !Object.hasOwn(HANDLERS, input.kind)) {
    throw new Error("Unsupported message kind");
  }

  // Mỗi handler thực hiện schema validation và authorization.
  return HANDLERS[input.kind](input, principal);
}
~~~

Đoạn code giả định handlers là các hàm được developer viết, không phải dynamic module paths. Việc dùng `Object.hasOwn` giúp tránh truy vấn property kế thừa; với maps phức tạp có thể dùng `Map` với keys cố định.

## 10. JavaScript: phòng vệ type allowlist không thay prototype protection

Dữ liệu JSON có thể chứa các keys như:

~~~json
{
  "kind": "email",
  "__proto__": {"isAdmin": true},
  "message": "Hi"
}
~~~

Việc `JSON.parse` không tự thay `Object.prototype` có nghĩa bản thân cú parse chưa là prototype pollution. Nhưng code sau đó **deep merge không an toàn** vào object đích có thể gây lỗi tùy thư viện và phiên bản.

Hướng kiểm soát:

- Không merge raw object lên cấu hình, user/session hoặc instances có đặc quyền.
- Tạo DTO mới từ **known keys**, không copy tất cả fields.
- Từ chối unexpected properties theo contract nếu phù hợp.
- Nếu có arbitrary dictionary, định nghĩa rõ những key bị cấm hoặc dùng map không có prototype theo API.
- Không tin `kind`/`role`/`constructor` field là quyền nghiệp vụ.
- Cập nhật thư viện serialize/merge và test keys đặc biệt trong nested objects.

Type allowlist giải quyết **dynamic type selection**, còn prototype pollution liên quan **object property semantics**; cần bảo vệ đúng ranh giới.

## 11. Mapping explicit trong JavaScript: tạo DTO hẹp

~~~js
function expectPlainObject(v) {
  if (v === null || typeof v !== "object" ||
      Array.isArray(v)) {
    throw new Error("Expected object");
  }
  return v;
}

function requireText(v, min, max) {
  if (typeof v !== "string" ||
      v.length < min || v.length > max ||
      /[\u0000-\u001F\u007F]/u.test(v)) {
    throw new Error("Invalid text");
  }
  return v;
}

function parseNotification(input) {
  const root = expectPlainObject(input);

  if (root.kind === "email") {
    for (const key of Object.keys(root)) {
      if (!["kind", "recipient", "message"].includes(key)) {
        throw new Error("Unexpected field");
      }
    }

    return Object.freeze({
      kind: "email",
      recipient: requireText(root.recipient, 3, 254),
      message: requireText(root.message, 1, 500)
    });
  }

  if (root.kind === "sms") {
    for (const key of Object.keys(root)) {
      if (!["kind", "phone", "message"].includes(key)) {
        throw new Error("Unexpected field");
      }
    }

    return Object.freeze({
      kind: "sms",
      phone: requireText(root.phone, 8, 20),
      message: requireText(root.message, 1, 160)
    });
  }

  throw new Error("Unsupported kind");
}
~~~

Đây là **minh họa allowlist hai kiểu/shape**, không phải đầy đủ validator email/phone. Một object bất kỳ do input gửi **không** được dùng làm domain command trực tiếp; parser tạo object mới chỉ có fields được phê duyệt. Business handler còn cần xác minh principal, quota, recipient policy và side effects.

## 12. Type allowlist phải là “default deny”, không phải denylist

Một denylist thường trông như:

~~~text
Không cho class A
Không cho class B
Không cho class C
Mọi class khác đều được
~~~

Nó dễ thất bại vì:

- Dependency mới có thể thêm class có behavior nhạy cảm.
- Có nhiều alias, inner classes, proxies, arrays hoặc wrappers.
- Một class không nguy hiểm độc lập nhưng có thể tham gia **object graph** phức tạp.
- Type resolver có thể chuẩn hóa class name theo cách khác validator.
- Class loader/plugin có thể nạp class ở runtime.
- Security patch hoặc library upgrade có thể thay behavior.
- Rất khó liệt kê toàn bộ gadgets/hook paths.

Allowlist đúng:

~~~text
Từ bên ngoài, chỉ nhận:
  EmailRequestDto
  SmsRequestDto

Mọi type khác:
  Reject
~~~

**Tránh allowlist quá rộng** như `com.company.*` nếu package đó còn chứa service, config, helper, file/network handlers hoặc subtype tùy ý. “Thuộc package của mình” không chứng minh class an toàn để deserialize.

## 13. Java/Jackson: DTO cố định không cần dynamic class names

Đối với API JSON chỉ có một shape, ưu tiên định nghĩa record/DTO cố định:

~~~java
public record EmailRequest(
    String recipient,
    String message
) {}
~~~

Và deserialize trực tiếp:

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
mapper.configure(
    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, true
);

EmailRequest dto = mapper.readValue(jsonBytes, EmailRequest.class);
~~~

Trong ví dụ:

- Kiểu đích `EmailRequest.class` do code quyết định.
- Không cần trường `@class`, `$type` hay user-supplied fully qualified class name.
- Unknown fields bị từ chối theo cấu hình đã chọn.
- Sau parse vẫn phải validate non-null, email, độ dài, quota và quyền của người gọi.
- **Không bật default typing hoặc type resolver đa hình toàn cục** chỉ để deserialize DTO này.

Nếu API có authentication và nhiều loại lệnh, nên có các DTO cụ thể riêng cho từng endpoint; đừng để một generic deserialization endpoint tự tạo mọi domain service theo input.

## 14. Jackson: explicit mapping từ kind đến DTO

Nếu thật sự cần đa hình, có thể làm **hai giai đoạn**: đọc JSON tree rồi chọn từ registry của code.

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public record EmailDto(String kind, String recipient, String message) {}
public record SmsDto(String kind, String phone, String message) {}

public Object parseKnownNotification(byte[] jsonBytes) throws Exception {
    ObjectMapper mapper = new ObjectMapper()
        .configure(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
            true
        );

    JsonNode root = mapper.readTree(jsonBytes);
    if (root == null || !root.isObject()) {
        throw new IllegalArgumentException("Expected JSON object");
    }

    JsonNode tag = root.get("kind");
    if (tag == null || !tag.isTextual()) {
        throw new IllegalArgumentException("Missing kind");
    }

    return switch (tag.asText()) {
        case "email" -> mapper.treeToValue(root, EmailDto.class);
        case "sms"   -> mapper.treeToValue(root, SmsDto.class);
        default -> throw new IllegalArgumentException("Unknown kind");
    };
}
~~~

`Object` là return type của ví dụ để tập trung vào mapping; trong ứng dụng thật nên định nghĩa **interface/sealed domain result** và tách request DTO khỏi domain entity. Các DTO ở ví dụ dùng Java record và Jackson version có hỗ trợ record.

Yêu cầu bổ sung:

1. Cấp **input byte limit trước khi gọi `readTree`**.
2. Áp **nesting/number/length constraints** phù hợp với Jackson version.
3. Validate nội dung mỗi DTO: không đủ chỉ biết nó thuộc kiểu `EmailDto`.
4. Kiểm authorization ở handler tương ứng; `kind="sms"` không cấp quyền gửi SMS.
5. Mỗi trường hợp ngoài registry phải từ chối, không có fallback `Class.forName(tag)`.

Cách này cho code review thấy chính xác **hai kiểu có thể được tạo**.

## 15. Jackson polymorphism: chỉ đăng ký subtype cụ thể

Jackson hỗ trợ type discriminator dạng **tên nghiệp vụ**, không cần type id là tên class. Ví dụ:

~~~java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = EmailCommand.class, name = "email"),
    @JsonSubTypes.Type(value = SmsCommand.class, name = "sms")
})
public interface NotificationCommand {}

public record EmailCommand(String recipient, String message)
    implements NotificationCommand {}

public record SmsCommand(String phone, String message)
    implements NotificationCommand {}
~~~

Ở đây `kind` được ánh xạ theo **những tên định nghĩa trong code**. Nếu type id không được khai báo, deserializer phải **fail closed**; tránh cấu hình fallback sang một class mặc định quá rộng hoặc bỏ qua unknown subtype rồi coi đó là success.

Các nguyên tắc:

- Ưu tiên `JsonTypeInfo.Id.NAME` với **tập tên hữu hạn**, không chọn `Id.CLASS`/`Id.MINIMAL_CLASS` từ untrusted payload.
- Không gọi `activateDefaultTyping(...)` trên untrusted JSON chỉ vì cần hỗ trợ vài subtype.
- Không để classpath scanning/plugin registry tự đăng ký mọi subtype mà không review.
- Nếu dùng `PolymorphicTypeValidator`, hiểu chính xác nó kiểm kiểu nào, ở đâu; package prefix hoặc base-type predicate quá rộng có thể cho phép nhiều class ngoài dự định.
- Kiểm **nested polymorphic fields** và unknown type names bằng regression tests.
- Không coi annotation là đủ bảo mật dữ liệu: sau parse phải validate value và quyền.

## 16. Vì sao Jackson default typing cần được kiểm soát chặt?

Một codebase có thể bật global polymorphic typing để lưu/khôi phục object graph tiện lợi. Rủi ro lớn là dữ liệu ngoài có thể ảnh hưởng **runtime class name hoặc subtype** mà resolver lựa chọn.

Anti-pattern về thiết kế:

~~~text
Input JSON chứa type metadata
    ↓
Global polymorphic type resolution
    ↓
Tạo class dựa trên package/classpath rộng
    ↓
Deserialization hooks hoặc behavior không mong muốn
~~~

Giảm rủi ro bằng **không nhận arbitrary class names** và dùng DTO/union hữu hạn. Khi có legacy system buộc deserialize polymorphic objects, hãy:

1. Bóc tách thành endpoint/field có tập DTO nhỏ nhất có thể.
2. Dùng type tags do code định nghĩa, không tin raw class names.
3. Bật explicit subtype allowlist + validator cho library/version cụ thể.
4. Kiểm hiệu lực với array/list/map và nested objects, không chỉ root.
5. Giới hạn depth, token count, string length, numeric length, bytes.
6. Test unknown type id, class ngoài allowlist, version migration.
7. Theo dõi dependency vulnerabilities và tối thiểu hóa runtime classpath.

Không thể tuyên bố một string prefix như `com.company.safe` luôn bảo đảm an toàn: class con, proxy, subclass và dependency thay đổi có thể mở rộng object graph ngoài ý định.

## 17. Java native serialization: ObjectInputFilter là một lớp giảm rủi ro

Java `ObjectInputStream` có thể dựng **object graph** từ binary serialized stream. Đối với nguồn không tin cậy, ưu tiên **không dùng Java native serialization**; chọn JSON/CBOR/Protobuf với DTO/schema cố định.

Khi buộc hỗ trợ legacy stream, các bộ lọc như `ObjectInputFilter` (trên các Java versions hỗ trợ) có thể hạn chế class và độ phức tạp.

Mẫu minh họa về chính sách:

~~~java
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;
import java.util.Set;

final Set<Class<?>> allowedTypes = Set.of(
    SafeMessage.class,
    String.class,
    Integer.class
);

ObjectInputFilter filter = info -> {
    if (info.depth() > 20 ||
        info.references() > 1000 ||
        info.streamBytes() > 1_048_576 ||
        info.arrayLength() > 1000) {
        return ObjectInputFilter.Status.REJECTED;
    }

    Class<?> c = info.serialClass();
    if (c == null) {
        return ObjectInputFilter.Status.UNDECIDED;
    }

    while (c.isArray()) {
        c = c.getComponentType();
    }

    if (c.isPrimitive() || allowedTypes.contains(c)) {
        return ObjectInputFilter.Status.ALLOWED;
    }
    return ObjectInputFilter.Status.REJECTED;
};

try (ObjectInputStream in = new ObjectInputStream(inputStream)) {
    in.setObjectInputFilter(filter);
    Object value = in.readObject();
    // Vẫn xác minh root type, schema và quyền nghiệp vụ.
}
~~~

**Giới hạn cực kỳ quan trọng:**

- Đây là **ví dụ học thuật**, không phải bộ lọc production hoàn chỉnh cho arbitrary object graph. Class library, proxy, array, recursion, references và custom serialization hooks cần được phân tích theo từng stream thực.
- `serialClass()==null` hoặc primitive/array metadata phải được hiểu theo tài liệu JDK; `UNDECIDED` không đồng nghĩa với một chính sách allowlist tổng thể đủ chặt.
- Việc một type nằm trong allowlist **không bảo đảm `readObject`, `readResolve` hoặc các hooks liên quan là side-effect-free**.
- Lọc class và áp quota chỉ là **defense in depth** cho một định dạng vốn có bề mặt lớn; an toàn hơn là **chuyển giao thức khỏi Java native object serialization**.

Không tự dùng pattern package wildcard rộng chỉ vì dễ chạy test.

## 18. Python JSON: strict discriminator mapping

Python có thể dùng `json.loads` để đọc primitive structures, rồi chuyển thành dataclass được đăng ký.

~~~python
import json
from dataclasses import dataclass

@dataclass(frozen=True)
class EmailDto:
    recipient: str
    message: str

@dataclass(frozen=True)
class SmsDto:
    phone: str
    message: str

def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result

def parse_notification(raw: str):
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > 16_384:
        raise ValueError("Payload too large")

    data = json.loads(
        raw,
        object_pairs_hook=no_duplicate_keys,
        parse_constant=lambda _: (_ for _ in ()).throw(
            ValueError("Non-standard number")
        ),
    )

    if not isinstance(data, dict):
        raise ValueError("Expected object")

    kind = data.get("kind")

    if kind == "email":
        if set(data) != {"kind", "recipient", "message"}:
            raise ValueError("Unexpected fields")
        if not isinstance(data["recipient"], str):
            raise ValueError("Invalid recipient")
        if not isinstance(data["message"], str):
            raise ValueError("Invalid message")
        return EmailDto(data["recipient"], data["message"])

    if kind == "sms":
        if set(data) != {"kind", "phone", "message"}:
            raise ValueError("Unexpected fields")
        if not isinstance(data["phone"], str):
            raise ValueError("Invalid phone")
        if not isinstance(data["message"], str):
            raise ValueError("Invalid message")
        return SmsDto(data["phone"], data["message"])

    raise ValueError("Unknown kind")
~~~

Ví dụ ngăn unknown tags và unexpected fields, không cho input quyết định Python class theo `module.ClassName`.

**Chưa đủ cho production:** Cần kiểm email/phone format, message length, recursion/depth/time/resource constraints, server authorization và error handling. JSON có thể chứa cây nested lớn dù bytes đã giới hạn; không nên chỉ dựa vào `len` rồi bỏ mọi giới hạn còn lại. `parse_constant` trong ví dụ chỉ minh họa việc từ chối `NaN`/`Infinity` nonstandard thay vì âm thầm chấp nhận.

## 19. PyYAML: SafeLoader khác allowlist nghiệp vụ

YAML hỗ trợ nhiều biểu diễn phức tạp hơn JSON, bao gồm **tags, anchors và aliases**. Một số loaders có khả năng tạo các đối tượng Python tùy lớp/tag; không dùng loader tùy tiện cho YAML không tin cậy.

~~~python
import yaml

raw = """
kind: email
recipient: user@example.test
message: Hello
"""

data = yaml.safe_load(raw)
~~~

`safe_load` dùng loader hướng tới các YAML data types cơ bản, không có quyền tự instantiate arbitrary Python classes theo unsafe tags. Nhưng **nó chưa cho biết** `kind` có nằm trong allowlist nghiệp vụ hay không, message dài bao nhiêu, có key lặp hay không hoặc nested aliases có phù hợp quota hay không.

Đối với untrusted YAML:

1. Ưu tiên JSON nếu không cần tính năng YAML.
2. Dùng safe loader và cập nhật phiên bản thư viện.
3. Đặt giới hạn bytes, nesting, aliases, thời gian/bộ nhớ.
4. Từ chối application-specific object tags nếu contract không cho.
5. Sau khi tạo map/list/scalar, **chạy schema/type allowlist** như với JSON.
6. Không gọi dynamic imports hoặc class constructors dựa trên YAML tags.

**SafeLoader là hạn chế khả năng của parser**, không thay policy kiểu nghiệp vụ và quyền hành động.

## 20. Python pickle: không coi restricted class list là “safe pickle”

Python `pickle` là định dạng serialization có khả năng tái tạo object graph và gọi nhiều cơ chế của Python runtime. Dữ liệu pickle **không đáng tin không nên được đưa vào `pickle.loads`/`Unpickler.load`**.

Ví dụ cần tránh:

~~~python
import pickle

# KHÔNG AN TOÀN với dữ liệu từ request, đối tác, file không tin cậy.
object_from_client = pickle.loads(untrusted_bytes)
~~~

Với hệ thống legacy, đôi khi có đề xuất override `Unpickler.find_class` để chỉ cho phép vài globals. **Đừng tuyên bố đây là một sandbox tổng quát cho pickle từ nguồn ngoài**: nhiều loại object/hook, callable được cho phép, extension, graph complexity, semantics và dependency changes vẫn phải phân tích. Một class “được phép” có thể có behavior không thích hợp để tạo từ bytes do attacker chọn.

Ưu tiên:

- Từ chối pickle từ untrusted parties.
- Chuyển payload sang JSON/typed schema hoặc định dạng data-only phù hợp.
- Nếu cần migration legacy, xử lý trong môi trường được cách ly, dữ liệu có nguồn xác thực, quota và thủ tục kiểm chứng riêng.
- Không dùng chữ ký/secret như một lý do bỏ mọi kiểm tra về graph, version và resource policy.
- Với persisted pickle từ ổ đĩa nội bộ, vẫn cần phân tích ai có thể ghi file/cache/backup đó.

**Ranh giới mạnh nhất là không giải mã native executable serialization từ người ngoài**, thay vì cố làm tất cả Python classes “an toàn” bằng một denylist.

## 21. .NET: System.Text.Json polymorphism khai báo subtype

Một ví dụ C# sử dụng explicit derived type metadata cho `System.Text.Json` trên các .NET versions hỗ trợ:

~~~csharp
using System.Text.Json;
using System.Text.Json.Serialization;

[JsonPolymorphic(TypeDiscriminatorPropertyName = "$kind")]
[JsonDerivedType(typeof(EmailDto), "email")]
[JsonDerivedType(typeof(SmsDto), "sms")]
public abstract record NotificationDto;

public sealed record EmailDto(string Recipient, string Message)
    : NotificationDto;

public sealed record SmsDto(string Phone, string Message)
    : NotificationDto;

// json phải nằm trong giới hạn size và schema.
NotificationDto? dto =
    JsonSerializer.Deserialize<NotificationDto>(json);
~~~

Các derived types được **đăng ký trong code**, thay vì lấy assembly/type name từ untrusted JSON. Cấu hình fallback/unknown discriminator handling có thể khác theo version/options: **test unknown `$kind` phải bị từ chối** trong chính cấu hình triển khai; không mở rộng registry tự động theo assembly scan.

Cần thêm:

- Kiểm field types, required fields, range/length và unknown keys.
- Giới hạn depth/bytes và quotas của request.
- Authorization theo principal và action sau khi biết kind.
- Không bật polymorphic deserialization cho tất cả domain entities chỉ vì một union request.
- Tránh trả toàn bộ exception/type names về client.

Nếu dùng **Newtonsoft.Json**, không bật `TypeNameHandling.All` hoặc các chế độ dynamic type metadata tương tự cho untrusted JSON. Custom serialization binder/known types chỉ là một phần của chính sách; ưu tiên DTO cố định và explicit mapping.

## 22. PHP, Ruby và các native object formats

Một số hệ sinh thái có native serialization gắn với object lifecycle:

- PHP `unserialize`: object instantiation và magic methods như `__wakeup`/`__destruct` có thể có side effects tùy lớp.
- Ruby `Marshal.load`: không nên gọi trên input không tin cậy.
- Java native `ObjectInputStream`: rộng hơn một schema dữ liệu cố định.
- Python pickle: không phải parser data-only.
- XML object serializer có khả năng tạo known/derived types theo cách cấu hình.

PHP có option như `allowed_classes`, nhưng điều này **không biến một native object format thành một sandbox chắc chắn** cho dữ liệu ngoài; magic methods, nested structures và resource exhaustion vẫn quan trọng.

Hướng ưu tiên xuyên ngôn ngữ: **JSON/CBOR/Protobuf hoặc format data-only + kiểu/schema cố định + validation + authorization**. Các format này cũng phải có limits và parser implementation được duy trì; “data-only” không miễn trừ DoS hay business logic abuse.

## 23. XML, SOAP và known types

Với XML serialization, ứng dụng có thể nhận một DTO cố định hoặc một **known-types collection**. Khi XML/schema cho phép type discriminator, đừng để raw class name/namespace từ client tự chọn mọi implementation.

Các điều cần phân biệt:

- **Type allowlist**: những class/contract nào có thể materialize?
- **XML parser policy**: có cho external entities/DTDs/XXE không?
- **Schema validation**: XML elements và attributes có đúng contract không?
- **Resource limits**: nesting, entity expansion, bytes và thời gian.
- **Authorization**: caller được phép làm gì sau khi parse?

Một XML serializer có known types vẫn không giải quyết **XXE** nếu XML parser trước đó được cấu hình không an toàn. Ngược lại, vô hiệu hóa XXE cũng không tự giới hạn type graph.

## 24. Nested polymorphism: allowlist tại root chưa đủ

Một payload có thể có shape hợp lệ ở top level:

~~~json
{
  "kind": "email",
  "recipient": "user@example.test",
  "message": "Hi",
  "attachments": [
    {"type": "file", "id": "f_123"}
  ]
}
~~~

Nếu `attachments` có thể chứa arbitrary objects và library dùng `List<Object>`, dynamic type metadata hoặc generic converter, allowlist root `EmailDto` **không bảo đảm nested types an toàn**.

Tại mỗi field:

- Có cần subtype không? Nếu không, dùng **concrete DTO**.
- Nếu có union, định nghĩa tag/value set cho union đó.
- Mọi list/map elements được parse theo schema cụ thể.
- Không cho object graph có arbitrary `Class`, `Object`, interface hoặc plugin type resolvers.
- Nested discriminators không tự có quyền từ root type; cần kiểm riêng.
- Kiểm tổng nodes, depth, list length và reference count khi format hỗ trợ graphs.

Một API “chỉ nhận EmailDto” nhưng để `options: Map<String,Object>` rồi load plugin dựa trên value vẫn có thể mở lại dynamic behavior ở downstream.

## 25. Object graph và các đường tạo side effects

Serialization không chỉ là lấy giá trị từng field. Một số runtime formats có thể dựng **object graph** gồm nhiều tham chiếu, subtype, collections, custom constructors và lifecycle hooks.

Ví dụ về vùng cần đánh giá:

~~~text
Root: MessageDto
 ├── recipient: String
 ├── context: ConfigDto
 │    ├── headers: Map<String, String>
 │    └── retryPolicy: RetryPolicyDto
 └── attachments: List<AttachmentDto>
      ├── FileAttachmentDto
      └── LinkAttachmentDto
~~~

Nếu library tạo nested object theo class name trong payload, một allowlist chỉ kiểm **root class** chưa chặn các subtype không mong muốn trong `context`, `retryPolicy` hoặc attachments.

**Kiểm từng node/field**:

1. Có đúng type dự kiến không?
2. Có thuộc set subtype đã được review không?
3. Có getter/setter/callback/constructor mang side effects không?
4. Có reference graph bất thường như cycles hoặc quá nhiều objects không?
5. Có thể tạo một capability như filesystem/network handle ngoài ý định không?
6. Có còn công cụ dùng reflection hoặc dynamic dispatch sau khi parse không?

Một class chỉ an toàn với đối tượng do code tạo không nhất thiết an toàn với **mọi trạng thái field do attacker kiểm soát**.

## 26. Tại sao package prefix và kế thừa base class có thể quá rộng?

Hai allowlist trông hợp lý nhưng có thể không chặt:

~~~text
Allow every class under com.example.application
Allow every subtype of BaseCommand
~~~

Trong cùng package/base type có thể tồn tại:

- Các subclass internal-only mà API không bao giờ được dùng.
- Class thử nghiệm hoặc backward-compatibility type còn nằm trên classpath.
- Proxy/adapters do framework tạo.
- Thực thể domain có lifecycle hooks, callbacks hoặc service references.
- Một kiểu mới được thêm khi nâng dependency nhưng chưa được threat-model review.

Một registry an toàn hơn:

~~~text
wire kind="email"  → com.example.api.EmailRequestDto
wire kind="sms"    → com.example.api.SmsRequestDto
wire kind khác     → REJECT
~~~

Nếu bắt buộc dùng subtype validator cấp runtime, kiểm chính xác **kiểu nào được phép**, không chỉ predicate kiểm có là subclass của một base class rất rộng. Với dynamic plugins, phân tách **quyền cài plugin** khỏi **quyền gửi dữ liệu**; dữ liệu client không thể tự thêm implementation mới vào allowlist.

## 27. Kiểu có trong allowlist không có nghĩa object có quyền

Giả sử hai command types đều được cho phép:

~~~text
CreateReportDto
DeleteReportDto
~~~

Một người dùng thường có thể được phép tạo báo cáo nhưng **không được xóa** báo cáo của người khác.

Sau deserialization:

~~~mermaid
flowchart TD
  A["Known DTO type"] --> B["Validate data and resource IDs"]
  B --> C{"Caller có quyền action này?"}
  C -->|"Không"| D["Reject / audit safe metadata"]
  C -->|"Có"| E["Execute fixed business handler"]
~~~

Phòng vệ cần:

- Authenticate request hoặc xác minh producer identity.
- Authorize theo `principal + tenant + resource + action`.
- Không lấy role/owner từ input rồi tin là server authority.
- Không dùng giá trị class/tag hợp lệ làm bằng chứng user có capability.
- Không để DTO gọi side effects trong constructor; handler sau authorization mới thực hiện.
- Áp rate limits và quota theo hành động.

**Type allowlist hạn chế lớp đối tượng được tạo, không phải danh sách lệnh mà mọi người đều được thực hiện.**

## 28. Mass assignment, unknown fields và nullable values

Một DTO type hợp lệ vẫn có thể chứa các fields không nên cho client sửa:

~~~json
{
  "kind": "email",
  "recipient": "user@example.test",
  "message": "Hello",
  "ownerId": "other-user",
  "approved": true
}
~~~

Nếu deserializer đổ toàn bộ fields vào **domain entity** rồi lưu database, đây có thể là **mass assignment/overposting**, không phải chỉ type injection.

Phòng vệ:

1. **Request DTO khác domain entity**; chỉ ánh xạ các fields có thể được sửa.
2. Từ chối hoặc bỏ qua unknown fields theo contract có chủ đích; với security-sensitive APIs, fail closed thường dễ audit hơn.
3. Kiểm required fields, `null`, empty string, enum, numeric range.
4. Không tin client-supplied `ownerId`, `role`, `permissions`, `approved`.
5. Các trường server-managed chỉ được tính sau authentication/authorization.
6. Kiểm nested objects, không chỉ root fields.

Một allowlist có thể rất ngắn nhưng vẫn có logic mass-assignment nguy hiểm nếu DTO chứa các trường đặc quyền không được kiểm.

## 29. Duplicate keys, aliases và type discriminator ambiguity

Các JSON parsers có thể có chính sách khác nhau với **duplicate keys**:

~~~json
{
  "kind": "email",
  "kind": "sms",
  "message": "Hello"
}
~~~

Nếu gateway, validator, logger và deserializer chọn **giá trị khác nhau** cho cùng key, có thể tạo bất nhất giữa phần đã kiểm và phần sẽ thực thi.

Chính sách nên xác định:

- Reject duplicate keys ở parser khi input không đáng tin và contract yêu cầu unique keys.
- Discriminator `kind` chỉ có **một representation chính thức**.
- Enum values có case sensitivity rõ; không auto-trim/normalize ở bước sau khi kiểm.
- Không tin aliases lỏng lẻo như `type`, `$type`, `@class`, `class` nếu không thuộc protocol.
- Không có fallback từ unknown kind sang một concrete class “gần giống”.
- Nếu dùng JSON Schema hoặc Protobuf `oneof`, kiểm chính sách với **unknown fields/variants** và version thật.

**Cùng một byte stream phải được các lớp bảo vệ hiểu theo cùng một semantics.**

## 30. Versioning: thay đổi allowlist theo API contract

Một API có thể hỗ trợ:

~~~json
{"schemaVersion": 1, "kind": "email", "recipient": "...", "message": "..."}
~~~

Sau đó thêm subtype mới:

~~~json
{"schemaVersion": 2, "kind": "push", "deviceId": "...", "message": "..."}
~~~

Không nên tự mở quyền nhận mọi class khi xuất hiện phiên bản mới. Quy trình an toàn:

1. Tài liệu hóa **version → kind → DTO schema**.
2. Chỉ thêm type mới sau code review, security review, owner và tests.
3. Nếu API v1 không nhận `push`, tiếp tục reject trong v1.
4. Không dùng `defaultImpl` rộng để “hỗ trợ mọi kiểu tương lai”.
5. Với producer/consumer khác version, có migration logic rõ và fail closed ở nơi chưa hiểu.
6. Sunset kiểu cũ sau thời gian tương thích, loại khỏi allowlist khi không dùng.
7. Log unknown tag bằng **mã lỗi và loại dữ liệu có giới hạn**, không dump payload nhạy cảm.

Type alias ổn định giúp refactor class nội bộ mà không buộc public payload mang tên package/class.

## 31. Resource limits: allowlist không ngăn deserialization DoS

Ngay cả object hợp lệ có thể tiêu thụ tài nguyên lớn:

~~~json
{
  "kind": "email",
  "recipient": "user@example.test",
  "message": "rất nhiều ký tự..."
}
~~~

Các trường hợp cần xét:

- Payload bytes quá lớn hoặc JSON nesting sâu.
- Danh sách có hàng triệu elements dù element type hợp lệ.
- References/cycles trong native object graph.
- YAML aliases/anchors tạo cấu trúc khó xử lý.
- Strings/numbers quá dài, regex validation có chi phí cao.
- Recursive schema hoặc custom validators không có depth limit.
- Nhiều requests song song dẫn tới memory/CPU exhaustion.
- Compression/decompression trước parse gây kích thước nở lớn.

Một chính sách có nhiều lớp:

| Lớp | Giới hạn ví dụ |
| --- | --- |
| Gateway/HTTP | Content-Length/body bytes/timeouts |
| Parser | Depth, token count, string/number length |
| Deserializer | Array length, node/ref count, allowed types |
| DTO validator | Field max length, item count, regex complexity |
| Business handler | Rate limit, quota, processing time |
| Queue consumer | Message size, retry budget, dead-letter policy |
| Logs | Không ghi raw payload/tokens, giới hạn độ dài |

Các con số phải phù hợp nghiệp vụ và infrastructure, không copy một giá trị cố định cho mọi API. **Reject sớm** trước khi cấp phát đối tượng lớn nếu có thể.

## 32. Serialization format và chữ ký dữ liệu

Payload có chữ ký/HMAC hoặc được vận chuyển qua TLS có thể bảo vệ **origin/integrity** ở một số ranh giới, nhưng không tự đảm bảo:

- Kiểu nằm trong allowlist.
- Người gửi được phép thực hiện action đó.
- Nội dung hợp lệ với schema version hiện tại.
- Object graph không gây resource exhaustion.
- Library/dependency không có vulnerability.
- Replay message được ngăn nếu nghiệp vụ yêu cầu.

Khi một microservice tin cậy nhưng bị compromise, chữ ký service identity vẫn không biến mọi serialized object thành an toàn. Type allowlist nên gắn với **contract của người nhận**, không chỉ niềm tin vào kênh truyền.

Với dữ liệu từ user trực tiếp, không cần cố dùng native serialization kèm chữ ký để thay API JSON đơn giản. **Tránh capability-rich formats là một lựa chọn kiến trúc**, không chỉ một bộ lọc.

## 33. Queue, cache và stored deserialization: rủi ro second-order

Một chuỗi dễ bị bỏ sót:

~~~text
User-controlled JSON
   ↓
API validate tương đối rộng
   ↓
Message queue / DB / cache / object storage
   ↓
Worker sử dụng generic deserializer
   ↓
Worker có quyền filesystem/network rộng hơn API
~~~

Dữ liệu được lưu ở giữa **không trở thành trusted**. Với từng consumer:

- Xác định schema và allowlist **riêng cho message type mà consumer nhận**.
- Không deserialize binary objects từ queue do nhiều tenant/producer cùng ghi.
- Authenticate producer nếu có; vẫn áp schema/permission ở consumer.
- Tách worker quyền cao khỏi parsing dữ liệu ngoài bằng kiến trúc phù hợp.
- Không dùng `kind` field làm tên job class/module import trực tiếp.
- Có retry budget, quarantine/dead-letter queue cho unknown types, malformed messages.
- Khi schema nâng version, deploy/migration theo kế hoạch; không mở wildcard types để tránh lỗi queue.

Đây là một ví dụ **injection ở bước sau**, không phải chỉ lỗi request handler đầu tiên.

## 34. Failure mode: parser lỗi phải fail closed

Một implementation không nên:

~~~text
Unknown type
    ↓
Fallback to Object / any
    ↓
Try reflection / instantiate by name
    ↓
Proceed anyway
~~~

Hướng rõ ràng hơn:

~~~text
Unknown kind / invalid schema / resource limit
    ↓
Reject request or quarantine message
    ↓
Return generic error
    ↓
Log bounded metadata and correlate trace
    ↓
No object side effects, no partial business action
~~~

Trong ứng dụng thật:

- Exception deserialization không trả raw stack trace/class names cho client.
- Không log toàn bộ payload chứa PII, secrets hoặc malicious data.
- Không retry vô hạn message schema sai.
- Nếu có transaction, rollback state/side effects nếu lỗi validation.
- Với batch, định nghĩa rõ reject cả batch hay từng record; tránh partial processing im lặng.
- Không coi `null`, default-constructed instance hoặc unknown enum là một command hợp lệ.

## 35. Đánh giá package/plugin registry khi nâng dependency

Khi thêm thư viện hoặc plugin:

1. Có đăng ký thêm subtype hoặc type alias tự động không?
2. Có thay đổi default typing, deserializer hooks, module discovery không?
3. Base class được allowlist có thêm concrete subclasses không?
4. Có lớp chứa file/network/process/reflective side effects xuất hiện trong graph không?
5. JSON/YAML/XML/parser dependency có advisory cần cập nhật không?
6. ObjectInputFilter hoặc custom converter có còn được áp ở tất cả code paths không?
7. Có bypass khi chuyển sang array/map/nullable field?
8. Dữ liệu cũ có version migration làm mở fallback kiểu lạ không?
9. Worker khác có đọc cùng payload bằng thư viện cấu hình khác không?
10. Test unknown type vẫn reject trên runtime version triển khai không?

**Type allowlist là một hợp đồng cần được bảo trì**, không phải một danh sách được viết một lần rồi tự an toàn vĩnh viễn.

## 36. Unit test JavaScript: chỉ hai kiểu được nhận

Với `parseNotification` ở mục 11:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("nhận đúng hai kinds đã đăng ký", () => {
  const email = JSON.parse(
    '{"kind":"email","recipient":"u@example.test","message":"Hi"}'
  );

  assert.deepEqual(parseNotification(email), {
    kind: "email",
    recipient: "u@example.test",
    message: "Hi"
  });

  const sms = JSON.parse(
    '{"kind":"sms","phone":"+84900000000","message":"Hello"}'
  );

  assert.deepEqual(parseNotification(sms), {
    kind: "sms",
    phone: "+84900000000",
    message: "Hello"
  });
});

test("từ chối unknown kind", () => {
  for (const kind of [
    "", "file", "process", "Email", "EMAIL", "../plugin"
  ]) {
    assert.throws(() =>
      parseNotification({kind, recipient: "x", message: "Hi"})
    );
  }
});

test("từ chối non-object và wrong field types", () => {
  for (const input of [
    null,
    [],
    "email",
    {kind: "email", recipient: 123, message: "Hi"},
    {kind: "sms", phone: {}, message: "Hi"}
  ]) {
    assert.throws(() => parseNotification(input));
  }
});

test("từ chối extra fields", () => {
  assert.throws(() => parseNotification({
    kind: "email",
    recipient: "u@example.test",
    message: "Hi",
    approved: true
  }));
});
~~~

Đây là test **shape/type allowlist**. Trong production còn cần tests về email/phone validation, authorization, quota và dữ liệu rất lớn hoặc nested.

## 37. Regression test: class-like metadata và prototype keys

Các test nên bảo đảm input không kích hoạt dynamic type lookup:

~~~js
test("không tin tên class trong payload", () => {
  const input = JSON.parse(
    '{"kind":"email","recipient":"u@example.test",' +
    '"message":"Hi","@class":"other.Class"}'
  );
  assert.throws(() => parseNotification(input));
});

test("không nhận unexpected prototype-like keys", () => {
  const input = JSON.parse(
    '{"kind":"email","recipient":"u@example.test",' +
    '"message":"Hi","__proto__":{"isAdmin":true}}'
  );
  assert.throws(() => parseNotification(input));
});

test("không tự dynamic-import unknown kinds", () => {
  const input = {
    kind: "../internal",
    recipient: "u@example.test",
    message: "Hi"
  };
  assert.throws(() => parseNotification(input));
});
~~~

Tại đây string `@class` chỉ là trường dữ liệu; nguy hiểm bắt đầu nếu code giao quyền resolve/instantiate theo trường đó. Không cần sử dụng class gadget hoặc payload nguy hiểm thật để kiểm chứng logic từ chối.

Với Java/Python/.NET, cần một bộ test tương đương dựa trên **serializer/deserializer đang chạy thật**, thay vì suy từ test JavaScript.

## 38. Ma trận kiểm thử type allowlist

| Nhóm | Đầu vào / điều kiện | Kỳ vọng |
| --- | --- | --- |
| Fixed DTO | JSON đúng schema | Chỉ tạo DTO mong đợi |
| Known tag | `kind=email` | Chỉ tạo Email DTO |
| Known tag | `kind=sms` | Chỉ tạo SMS DTO |
| Unknown tag | `kind=file` | Reject |
| Type case | `Email` khác `email` | Không tự alias nếu contract không cho |
| Class metadata | `@class=other.Class` | Không resolve class tùy ý |
| Class metadata | `$type=other.Assembly` | Không dynamic instantiate |
| Fallback | Unknown subtype | Reject, không `Object/any` |
| Nested type | Known root, unknown attachment type | Reject |
| Collection | List item sai type | Reject |
| Unexpected fields | `isAdmin`, `approved`, `ownerId` | Không mass-assign |
| Wrong fields | Object thay string | Reject |
| Null | Missing/nullable fields | Áp required/optional contract |
| Duplicate keys | Hai trường `kind` | Reject hoặc policy nhất quán |
| Prototype keys | `__proto__`, `constructor` | Không merge gây prototype pollution |
| Unknown enum | Giá trị chưa hỗ trợ | Reject |
| Bytes | Payload quá lớn | Reject trước parse |
| Depth | Nested quá sâu | Bị giới hạn |
| Array length | Danh sách quá dài | Reject |
| Graph refs | Quá nhiều references/cycles | Bị giới hạn nếu format hỗ trợ |
| Native serialization | Class ngoài allowlist | Reject hoặc không deserialize format |
| YAML | Unsafe object tags | Không instantiate arbitrary object |
| Versioning | Tag v2 trên API v1 | Reject hoặc explicit migration |
| Queue | Unknown type trong message | Quarantine/dead-letter, không retry vô hạn |
| Authorization | User thiếu quyền với known command | Reject action |
| Library update | Registry/typing thay đổi | Regression tests PASS |

Bảng này cho thấy **type allowlist chỉ là một cột trong nhiều ranh giới**. Kiểm đúng kiểu mà bỏ quyền, quota hoặc nested data vẫn để lại lỗ hổng.

## 39. Những anti-pattern cần phát hiện

| Anti-pattern | Rủi ro |
| --- | --- |
| `Class.forName(request.type)` | Raw input điều khiển runtime class |
| `import_module(payload.module)` | Dynamic import theo dữ liệu |
| `pickle.loads(untrusted)` | Native object graph/hook execution risk |
| `ObjectInputStream.readObject()` từ request | Java native serialization untrusted |
| Jackson default typing toàn cục | Mở class selection ngoài vài DTO cần thiết |
| Newtonsoft `TypeNameHandling.All` với JSON ngoài | Dynamic type metadata |
| YAML unsafe loader trên input ngoài | Object tag instantiation |
| Allowlist `com.company.*` | Quá nhiều class được phép |
| Chấp nhận mọi subclass của base rộng | Có thể cho các subtype ngoài business contract |
| Chỉ kiểm root type | Nested polymorphic types còn bị bỏ qua |
| Unknown kind fallback sang default class | Không fail closed |
| Domain entity trực tiếp làm request DTO | Mass assignment |
| Cho phép user-supplied `ownerId` | Authorization bypass |
| Không kiểm depth/bytes | Resource exhaustion |
| Producer signed nên bỏ schema validation | Kênh tin cậy không xác minh data semantics |
| Parse unknown type rồi chỉ log warning | Có thể đã tạo side effects trước khi reject |
| Khi lỗi chuyển sang generic reflection factory | Mất default-deny |

## 40. Các tình huống tự phân tích

**Tình huống A — API chỉ cần EmailRequest nhưng bật global default typing.** 

*Phân tích:* Không cần quyền chọn subtype; deserialize vào fixed DTO, tắt dynamic type resolver và validate values.

**Tình huống B — Kind được dùng làm package/class name.**

*Phân tích:* Dù tag “trông như enum”, dynamic `Class.forName` vẫn để input chọn type. Dùng mapping hữu hạn `email → EmailDto`, `sms → SmsDto`.

**Tình huống C — Chỉ allowlist `BaseCommand`.**

*Phân tích:* Có thể vô tình cho mọi subclass, kể cả nội bộ; cần exact approved concrete types theo API contract.

**Tình huống D — Root DTO hợp lệ nhưng nested `options` là arbitrary object.**

*Phân tích:* Object graph còn polymorphism hoặc dynamic dispatch ở field lồng. Kiểm nested schema/type allowlist.

**Tình huống E — Python pickle đến từ cache.**

*Phân tích:* Cache có thể bị người khác ghi hoặc bị compromise. Đừng coi storage location là bằng chứng payload có thể deserialize an toàn; ưu tiên data-only format.

**Tình huống F — YAML safe_load thành dict chứa `kind=delete`.**

*Phân tích:* Safe loader hạn chế Python object tags, không chặn business command không được cấp quyền. Dùng schema + type allowlist + authorization.

**Tình huống G — Jackson `@JsonSubTypes` đã khóa hai tags, nhưng người dùng gửi SMS không được phép.**

*Phân tích:* Type hợp lệ, action không hợp lệ. Backend phải kiểm principal/recipient/quota.

**Tình huống H — Signed message từ partner.**

*Phân tích:* Chữ ký xác thực nguồn nhưng consumer vẫn cần schema, allowlist, version, permissions và resource limits.

**Tình huống I — Phần mềm được nâng version và có subtype mới.**

*Phân tích:* Registry không tự mở rộng nếu chưa review; chạy regression unknown-type tests, cập nhật mapping có chủ đích.

**Tình huống J — Duplicate `kind` keys.**

*Phân tích:* Parser/validator có thể hiểu khác nhau. Reject duplicates hoặc dùng một canonical parse result làm nguồn validation/execution.

**Tình huống K — Payload có 200 tầng nested objects đều thuộc type hợp lệ.**

*Phân tích:* Allowlist không chặn DoS. Cần depth, bytes, nodes, array length, timeouts.

**Tình huống L — Deserialize xong rồi gán tất cả fields vào User entity.**

*Phân tích:* Đây là mass assignment. Map từ DTO được review, giữ các fields đặc quyền server-managed.

## 41. Checklist triển khai và review

- [ ] Tách data input khỏi quyền khởi tạo runtime class.
- [ ] Nếu chỉ có một shape, dùng **fixed DTO** và không bật polymorphic typing.
- [ ] Nếu cần union, type discriminator là **stable enum tag**, không phải class name.
- [ ] Allowlist chứa **exact approved concrete types**, mặc định reject unknown.
- [ ] Không cho untrusted input nạp module/class/plugin hoặc chọn constructor.
- [ ] Không dùng denylist hoặc package-prefix rộng thay allowlist.
- [ ] Kiểm mọi nested polymorphic fields, arrays, maps và references.
- [ ] Unknown tag, wrong case, alias không khai báo, nullable sai đều fail closed.
- [ ] Schema xác định required/optional fields, unknown keys, duplicate keys, length và range.
- [ ] Request DTO tách domain entities; không mass-assign role/owner/permissions.
- [ ] Có byte/depth/node/ref/array limits và quota theo action.
- [ ] Native object formats như pickle, Java ObjectInputStream, PHP unserialize không được dùng cho untrusted data nếu có thể tránh.
- [ ] Nếu legacy bắt buộc dùng native object format, filter là **defense in depth**, cần isolation, class graph review và migration plan.
- [ ] Safe YAML/XML parser được cấu hình đúng, nhưng business type allowlist vẫn riêng.
- [ ] .NET/Java/Python/JS serializers có registry/known types theo API contract.
- [ ] Khi nâng dependency, kiểm subtype discovery, type metadata và default typing.
- [ ] Không tin queue/cache/DB/partner/AI output chỉ vì nằm trong hạ tầng nội bộ.
- [ ] Verify producer identity/signature khi liên quan, không bỏ schema/permission.
- [ ] Backend kiểm principal, tenant, resource và action **sau khi parse**.
- [ ] Handlers có side effects chỉ chạy sau validation/authorization.
- [ ] Test known types, unknown types, nested unknowns, class-like metadata, mass assignment.
- [ ] Test duplicate tags, nonstandard numbers, null, control characters, Unicode.
- [ ] Test resource exhaustion, malformed input và failure không có side effects.
- [ ] Log lỗi theo metadata có giới hạn, không dump raw secrets/payload.
- [ ] Có versioning/migration rõ, không fallback wildcard để tương thích.
- [ ] Có regression tests trên serializer/runtime/framework versions sản xuất.

## 42. Ghi nhớ

- **Type allowlist trong deserialization** là tập **kiểu được phép tạo từ dữ liệu ngoài** do code kiểm soát, không phải danh sách “class trông an toàn” do payload gợi ý.
- **Ưu tiên fixed DTO.** Nếu thật sự cần polymorphism, dùng **discriminator nghiệp vụ → exact approved subtype**, unknown type phải bị từ chối.
- **Denylist, package prefix và base-class predicate rộng không đủ**: nested graph, class mới, hooks và dependency updates có thể vượt mục đích allowlist.
- **Không dùng native executable serialization cho untrusted bytes** nếu có lựa chọn data-only format; các class filters là defense in depth, không phải sandbox.
- **Type đúng chưa đủ**: tiếp tục kiểm schema, required fields, unknown fields, quotas, principal, resource và authorization.
- **Parser, type resolver, object graph, business handler và transport** là các ranh giới riêng. Bảo vệ phải được áp **đúng nơi dữ liệu được diễn giải**.
- **Tập kiểu cho phép phải được kiểm thử và bảo trì** khi API version, thư viện, plugin, queue consumer hoặc domain model thay đổi.
