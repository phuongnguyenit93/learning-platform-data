# JSON type metadata: Kiểm soát thông tin kiểu khi deserialization để không biến dữ liệu thành quyền khởi tạo đối tượng

## 1. JSON type metadata là gì và vì sao có thể nguy hiểm?

Một API có thể nhận JSON để tạo thông báo, thực hiện thanh toán, xử lý tác vụ hoặc cấu hình workflow. JSON định nghĩa các kiểu dữ liệu như **object, array, string, number, boolean và null**. Bản thân định dạng JSON **không có cơ chế chuẩn bắt một trường mang tên `@class` hay `$type` phải trở thành một lớp trong chương trình**.

Ví dụ một JSON object bình thường:

```json
{
  "id": "N-42",
  "kind": "email",
  "recipient": "user@example.com",
  "subject": "Thông báo đơn hàng"
}
```

Trường `kind` là dữ liệu dạng chuỗi. Nhưng ứng dụng có thể dùng nó như một **type discriminator** để chọn một trong những kiểu nghiệp vụ đã định nghĩa, chẳng hạn `EmailNotification` hoặc `SmsNotification`.

Nguy cơ bắt đầu khi ứng dụng thay quyết định có giới hạn đó bằng quy tắc quá rộng:

> **“Nếu JSON nói nó thuộc kiểu nào, ta sẽ tìm và khởi tạo kiểu đó.”**

Một số cơ chế **polymorphic deserialization** có thể ghi thông tin kiểu dưới các tên như `@class`, `$type`, `__type` hoặc một field tùy chỉnh. Nếu thư viện được cấu hình tin giá trị này để chọn **class/type thực thi thực sự**, dữ liệu không tin cậy có thể ảnh hưởng tới:
- Lựa chọn class và constructor.
- Các setter, property accessors hoặc converter được gọi khi bind.
- Những phương thức khởi tạo lại đối tượng, lifecycle hooks hoặc logic hậu xử lý.
- Quan hệ kế thừa và subtype được chấp nhận.
- Quyền, tài nguyên và side effects do class hoặc thư viện đang có trong tiến trình thực hiện.

Đây là một bề mặt **unsafe deserialization**. Trong một số môi trường có **gadget classes/chains** và cấu hình dễ tổn thương, hậu quả có thể nghiêm trọng, từ thay đổi trạng thái, đọc dữ liệu, request mạng đến thực thi hành vi ngoài ý muốn. Nhưng **không phải mọi JSON chứa `$type` hoặc `@class` đều gây RCE**, và **JSON.parse thông thường không tự chạy constructor của class được nêu trong chuỗi**. Phải xem **deserializer, cấu hình, type hierarchy, classpath và các bước xử lý sau parse**.

Bài này thuộc chương **Deserialization** trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module tập trung vào các lỗ hổng khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi; bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Với chủ đề này, ranh giới cần bảo vệ là **JSON data → type resolver → object construction và business actions**.

### Mục tiêu học tập

Sau bài, người đọc có thể:

1. Phân biệt **JSON data**, **type discriminator**, **class-name metadata** và **polymorphic binding**.
2. Nhận diện đường đi khiến input điều khiển kiểu runtime trong Jackson, Json.NET hoặc custom deserializer.
3. Hiểu khái niệm **gadget/side effect**, nhưng không suy diễn rằng mọi subtype đều có khả năng thực thi mã.
4. Đánh giá tác dụng và giới hạn của `@JsonTypeInfo`, Jackson Default Typing, `PolymorphicTypeValidator`, Json.NET `TypeNameHandling` và .NET `System.Text.Json`.
5. Thiết kế **discriminator allowlist** với các tên nghiệp vụ ổn định như `"email"` và `"sms"` thay vì tên class do client chọn.
6. Dùng **data-only DTOs** và chỉ gọi business handlers sau authentication, authorization, validation và quota checks.
7. Xử lý unknown kinds, duplicate keys, nested metadata, subtype expansion và lỗi parse theo **fail-closed**.
8. Viết unit/integration tests về allowed/forbidden types, giới hạn tài nguyên và side-effect-free rejection.
9. Phân biệt unsafe deserialization với mass assignment, prototype pollution, prompt injection và JSON parsing thông thường.

## 2. JSON không có “class” như ngôn ngữ lập trình

JSON theo cú pháp chung có dạng:

```json
{
  "name": "Lan",
  "age": 27,
  "active": true,
  "tags": ["support", "vip"],
  "metadata": null
}
```

Các member names là chuỗi. JSON specification không nói rằng `name` là một trường Java, `age` là property C#, hay `tags` phải trở thành một implementation class cụ thể. Điều đó do **mã ứng dụng hoặc thư viện binding** quyết định.

So sánh:

| Tầng | Nó biết gì? | Nguy cơ khi trao quyền quá rộng |
| --- | --- | --- |
| **JSON parser** | Object, array, key, string, number, boolean, null | Parsing resource exhaustion, duplicate-key ambiguity |
| **Object binder** | Mapping JSON fields vào class/DTO | Mass assignment, validation bypass |
| **Type resolver** | Discriminator chọn subtype | User kiểm soát class/type ngoài allowlist |
| **Constructor/converter/hook** | Cách tạo hoặc khôi phục đối tượng | Side effects, gadget behavior nếu implementation có |
| **Business service** | Quyền, trạng thái, hành động | IDOR/BOLA, workflow abuse nếu thiếu authorization |
| **Serializer/output** | HTML/SQL/log/HTTP hoặc JSON response | Injection tại sink kế tiếp, information disclosure |

**Một dữ liệu có vẻ vô hại tại JSON parser có thể trở thành chỉ thị ở type resolver**. Đó là ranh giới tin cậy cần phân tích.

### 2.1. Tên trường “nhạy cảm” không tự động nguy hiểm

Các field như:

```json
{"@type": "Product"}
```

```json
{"$type": "Invoice"}
```

```json
{"__typename": "User"}
```

có thể chỉ là **business metadata**, JSON-LD annotation, GraphQL response information hoặc field thông thường. Chỉ khi một component **diễn giải các chuỗi ấy thành quyền lựa chọn runtime type**, khả năng unsafe deserialization mới hình thành.

Không được quét tìm chuỗi `$type` rồi kết luận một ứng dụng dễ bị RCE. Phải tìm **callsite dùng metadata, cấu hình deserializer và class được phép khởi tạo**.

### 2.2. Type discriminator hợp lệ không đồng nghĩa class-name metadata

Đây là một discriminator theo nghiệp vụ:

```json
{
  "kind": "sms",
  "phone": "+84123456789",
  "message": "Mã vận đơn đã cập nhật"
}
```

Ứng dụng có thể định nghĩa chính xác:

```text
"email" -> EmailNotificationDto
"sms"   -> SmsNotificationDto
```

Hai tên `"email"` và `"sms"` **không phải FQCN**, không được đưa vào `Class.forName`, `Type.GetType` hoặc dynamic module import. Mọi giá trị khác bị từ chối.

Ngược lại, kiểu metadata nguy hiểm thường là một **tên lớp đầy đủ hoặc định danh có thể được resolve động từ môi trường runtime**. Tính nguy hiểm không nằm ở dấu `@`/`$` mà ở **cơ chế resolution và mức quyền mà input được trao**.

## 3. Polymorphic deserialization giải quyết nhu cầu gì?

Một hệ thống có loại thông báo chung:

```text
Notification
  ├─ EmailNotification
  └─ SmsNotification
```

Mỗi subtype có field khác nhau:
- Email cần recipient email và subject.
- SMS cần phone number và message.
- Một loại webhook có URL và payload.
- Một loại push notification có device token và content.

Nếu API luôn bind vào `Notification` trừu tượng, deserializer cần biết subtype cụ thể để dựng object. Đây là một nhu cầu **hợp lệ**.

Vấn đề thiết kế là **ai được quyền quyết định subtype**:

**Thiết kế có kiểm soát:** server công bố một tập business kinds hữu hạn; client chỉ chọn trong tập đó; server ánh xạ tới DTO an toàn.

**Thiết kế nguy hiểm:** client nêu class/type name; framework tìm class ở mọi package/assembly có thể thấy và thử deserialize nó.

### 3.1. Vì sao nhiều framework cung cấp type metadata?

Các mục đích hợp pháp:
- Serialize/deserialize một collection chứa các subclass khác nhau.
- Ghi/đọc object graphs trong caching hoặc message bus.
- Hỗ trợ các plugin types trong hệ thống đã tin cậy.
- Lưu event payload với nhiều định dạng.
- Tương thích với legacy APIs dùng polymorphic object models.

Những tính năng này hữu ích khi **nguồn JSON đáng tin và tập subtype có kiểm soát**. Chúng trở nên rủi ro nếu cùng cấu hình được áp cho **request, webhook, user-controlled file hoặc queue message từ tenant ngoài**.

### 3.2. DTO và domain object khác nhau

DTO (*Data Transfer Object*) nên mang **dữ liệu thuần**, không thực hiện tác vụ như:
- Mở file trong constructor.
- Tạo request mạng khi setter chạy.
- Gửi email khi object được bind.
- Tạo process hoặc gọi shell command.
- Sửa database ngay khi deserialize.
- Giải mã secret hoặc khởi tạo privileged service.
- Cấu hình dependency container bằng một chuỗi class name.

Domain object và service object có thể có logic phong phú hơn. **Đừng deserialize trực tiếp JSON không tin cậy vào object graph đặc quyền** chỉ vì cấu trúc JSON trông giống cấu trúc class.

## 4. Đường tấn công: type metadata trở thành quyền khởi tạo class

```mermaid
flowchart TD
    A["HTTP request / webhook / message / upload"] --> B["JSON parser"]
    B --> C["Type metadata được đọc"]
    C --> D{"Type resolver chọn theo gì?"}
    D -->|"Tên class do client đưa"| E["Dynamic class lookup"]
    D -->|"Allowlist business kinds"| F["DTO subtype đã kiểm soát"]
    E --> G["Constructor / setter / converter / hooks"]
    G --> H{"Class có side effects/gadget?"}
    H -->|"Có"| I["Hành vi ngoài ý định"]
    H -->|"Không"| J["Vẫn cần kiểm tra type/field/rights"]
    F --> K["Schema + semantic validation"]
    K --> L["Authentication/authorization"]
    L --> M["Handler do server lựa chọn"]
```

Đường nguy hiểm cần nhiều điều kiện:

1. JSON đến từ nguồn **ít tin cậy**.
2. Deserializer đọc **metadata** để chọn type.
3. Resolver cho phép một tập type **quá rộng** hoặc không được kiểm soát.
4. Runtime có classes/converters/hooks với những hành vi đáng kể khi object được tạo, bind hoặc hậu xử lý.
5. Input hoặc môi trường kích hoạt được side effect/gadget tương ứng.

**Không đủ điều kiện** nếu parser chỉ tạo map/dictionary và bỏ qua `$type`, hoặc resolver chỉ nhận `"email"`/`"sms"` rồi dựng plain DTO đúng schema.

### 4.1. Gadget là gì?

Trong deserialization security, **gadget** thường là một class/method có sẵn trong ứng dụng hoặc dependency mà khi được gọi trong một chuỗi thao tác có thể tạo ra side effect ngoài ý định. Kết hợp nhiều class/method có thể tạo **gadget chain**.

Điểm quan trọng:
- Gadget không nhất thiết do attacker upload lên.
- Khả năng khai thác phụ thuộc classpath/assemblies và version.
- Không phải mọi class có constructor đều là gadget.
- Không phải mọi metadata hint đều dẫn tới constructor.
- Một framework có thể từ chối type đó từ trước.
- Tác động phải được kiểm chứng trong môi trường được phép; không suy từ tên CVE chung.

Bài tập phòng vệ chỉ cần dùng **một class giả/spy không gây hại** để bảo đảm type trái phép **không bao giờ được khởi tạo**. Không cần xây dựng gadget chain thực thi lệnh hay đọc secret.

## 5. Các dấu hiệu type metadata thường gặp

| Tên/biểu diễn | Nơi có thể gặp | Diễn giải an toàn cần kiểm chứng |
| --- | --- | --- |
| `@class` | Một số cấu hình Jackson default typing | Có được map sang Java class không? |
| `@type` | Một số công cụ JSON/Java hoặc metadata tùy chỉnh | Có được dùng làm type resolver không? |
| `$type` | Một số cấu hình .NET/Json.NET | `TypeNameHandling` là gì? |
| `__type` | Một số legacy serializers | Có dynamic class lookup không? |
| `kind` | Business discriminator | Có allowlist hữu hạn không? |
| `type` | Business field chung chung | Có tác động lên class hoặc handler không? |
| `__typename` | GraphQL response metadata | Thường là thông tin mô tả, không tự instantiate |
| `@type` trong JSON-LD | Semantic annotation | Không mặc nhiên là runtime class |
| `$schema`, `$ref` | Schema/reference context | Không đồng nghĩa polymorphic class selection |

Tập key này **không đầy đủ**. Thư viện có thể dùng wrapper array, external type-id field, property riêng hoặc custom converters. Ngược lại, một chuỗi trùng tên này không phải bằng chứng lỗi.

### 5.1. Wrapper-object và wrapper-array metadata

Một số serializers đặt type ID ngoài object dữ liệu:

```json
{
  "email": {
    "recipient": "user@example.com",
    "subject": "Đơn hàng mới"
  }
}
```

hoặc có thể dùng array chứa một type hint và dữ liệu theo quy ước nội bộ. Cách biểu diễn **không tự quyết định an toàn**. Cần xem giá trị hint có thuộc tập **business enum** hay có thể resolve thành class tùy ý.

### 5.2. Nested metadata

Một top-level DTO có thể an toàn nhưng chứa trường nested kiểu `Object`, `Any`, interface hoặc extension map. Nếu mapper bật polymorphic default typing rộng, dữ liệu bên trong một field nested có thể kích hoạt type resolution, ngay cả khi top-level route chỉ trông như “đọc NotificationDto”.

Vì vậy cần review **toàn bộ object graph**, không chỉ field `kind` ở root.

## 6. Những nguồn dữ liệu có thể mang metadata

- HTTP JSON body của REST API.
- Webhook từ đối tác chưa xác thực hoặc xác thực nhưng vẫn không đáng tin về nội dung.
- Message queue với nhiều publishers hoặc tenant.
- JSON nằm trong file upload/backup/import.
- JSON string trong database được đọc lại bởi background worker.
- Cached objects có nguồn từ request cũ.
- Configuration fragments do user/admin tải lên.
- Event payloads hoặc plugin manifests.
- JSON trong email attachment.
- Responses từ dịch vụ bên ngoài được bind vào class nội bộ.

Đây cũng là **second-order deserialization risk**: dữ liệu có thể được lưu an toàn vào database trước đó, rồi chỉ được deserialize thành object trong một worker ở thời điểm khác.

**Bảo vệ ở nơi dữ liệu được tiêu thụ**, kể cả khi nó đã ở “hệ thống nội bộ”.

## 7. Phân biệt JSON parsing, object binding và hành vi thực thi

Một câu dễ gây nhầm:

> “JSON có `@class` nên JSON parser sẽ chạy class ấy.”

Câu này **không đúng ở mức tổng quát**.

Trong nhiều runtime:

```javascript
const obj = JSON.parse('{"$type":"Example","value":42}');

// obj là plain JavaScript object theo semantics JSON.parse.
// Không có hành vi tự tìm class Example hoặc gọi constructor Example.
```

`JSON.parse` tự nó không diễn giải `"$type"` thành một runtime class. Nguy cơ phát sinh khi **mã ứng dụng** tiếp tục dùng `obj.$type` để chọn constructor/module/handler, hoặc khi có một deserializer đặc biệt được bật.

Trong Java, C# và các runtime có object-binding frameworks, thư viện có thể hỗ trợ type metadata. **Tính năng này phải được xét riêng theo thư viện/cấu hình**.

### 7.1. Không nhầm với prototype pollution

Trong JavaScript, dữ liệu JSON có key như `__proto__` hoặc `constructor` có thể tham gia một lỗi khác nếu code **merge object** hoặc gán properties theo cách nguy hiểm. Đây là **prototype pollution / unsafe object merge**, không mặc nhiên là polymorphic class instantiation.

Hai lỗi có thể cùng tồn tại nếu ứng dụng:
1. Parse JSON thành plain object.
2. Merge raw keys vào object đặc quyền.
3. Dùng một key để chọn class/handler động.

Nhưng **biện pháp chống type metadata không tự sửa prototype pollution**. Khi xử lý untrusted objects, cần allowlist field names, tránh merge vào object đặc quyền và kiểm tra thư viện merge.

### 7.2. Không nhầm với mass assignment

Mass assignment xảy ra khi binder gán cả field mà client không nên kiểm soát, chẳng hạn:

```json
{
  "displayName": "Lan",
  "isAdmin": true
}
```

Ngay cả khi không có type metadata, một mapper bind thẳng vào domain model có thuộc tính `isAdmin` có thể thay đổi trạng thái ngoài quyền.

**Unsafe polymorphic deserialization** là quyền chọn **class/subtype**; **mass assignment** là quyền điều khiển **field của object**. Cần phòng vệ cả hai: subtype allowlist, DTO fields allowlist và authorization.

## 8. Java/Jackson: nguy cơ khi bật default typing quá rộng

Jackson hỗ trợ cơ chế polymorphic deserialization. Một số chương trình legacy từng dùng default typing để serialize những object graph chứa nhiều subtype mà không cần annotate từng class.

Vấn đề là **nếu default typing được bật rộng và input không tin cậy được bind vào kiểu quá tổng quát**, type metadata từ JSON có thể ảnh hưởng tới lựa chọn class.

Ví dụ anti-pattern, chỉ nhằm chỉ ra cấu hình **không nên sử dụng với untrusted JSON**:

```java
import com.fasterxml.jackson.annotation.JsonTypeInfo;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.jsontype.impl.LaissezFaireSubTypeValidator;

ObjectMapper mapper = new ObjectMapper();

// KHÔNG NÊN cho untrusted JSON: gần như không ràng buộc subtype.
mapper.activateDefaultTyping(
    LaissezFaireSubTypeValidator.instance,
    ObjectMapper.DefaultTyping.NON_FINAL,
    JsonTypeInfo.As.PROPERTY
);

// KHÔNG NÊN: bind một payload untrusted vào Object.class
// khi global mapper đã bật default typing rộng.
Object result = mapper.readValue(untrustedJson, Object.class);
```

Đoạn mã nêu rủi ro **cấu hình**; không chứa payload khai thác. API cụ thể phụ thuộc phiên bản Jackson, và lớp `LaissezFaireSubTypeValidator` được gọi tên đúng vì nó thể hiện lựa chọn quá rộng.

**Không kết luận mọi lần gọi `readValue(json, Object.class)` đều nguy hiểm.** Rủi ro xuất hiện khi có cấu hình polymorphic/type resolution đặc biệt, subtype surface và môi trường phù hợp. Với mapper mặc định không bật risky polymorphism, xử lý `Object.class` có behavior khác.

### 8.1. Vì sao `DefaultTyping.NON_FINAL` cần được xem xét kỹ?

Trong một số cấu hình, nó có thể đưa type resolution vào nhiều vị trí có kiểu declared không final, như interface, abstract class hoặc các lớp khác. Nếu dùng trên object graph nhiều trường, phạm vi bị ảnh hưởng có thể rộng hơn một root object.

Khi cần polymorphism hợp lệ, tốt hơn **chỉ khai báo tại những điểm dữ liệu thực sự có nhiều loại** và giới hạn rõ subtype.

### 8.2. Các API default typing và lịch sử tương thích

Một số API Jackson default typing đời cũ đã bị deprecate/được thay đổi, và cơ chế subtype validation được bổ sung qua các phiên bản. Việc “đã nâng Jackson lên bản mới” có ích nhưng **không chứng minh cấu hình hiện tại đã an toàn**.

Cần kiểm tra:
- Mapper được tạo ở đâu và dùng chung cho những routes nào?
- Có module/plugin nào đăng ký subtype mới không?
- Có annotations `@JsonTypeInfo` ở base type không?
- Có dùng `Id.CLASS` hoặc `Id.MINIMAL_CLASS` không?
- Có bind vào `Object`, generic map, interface hoặc nested polymorphic field không?
- Có legacy code bypass mapper/validator không?
- Có dependency/serialization framework khác được dùng trong queue/cache không?

## 9. Jackson `@JsonTypeInfo`: chọn stable logical names, không chọn class name

Một polymorphic DTO có thể dùng **logical type IDs** do server xác định:

```java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(
        value = EmailNotificationDto.class,
        name = "email"
    ),
    @JsonSubTypes.Type(
        value = SmsNotificationDto.class,
        name = "sms"
    )
})
public sealed interface NotificationDto
    permits EmailNotificationDto, SmsNotificationDto {
}
```

Các DTO:

```java
public record EmailNotificationDto(
    String recipient,
    String subject
) implements NotificationDto {
}

public record SmsNotificationDto(
    String phone,
    String message
) implements NotificationDto {
}
```

JSON được chấp nhận theo hợp đồng:

```json
{
  "kind": "email",
  "recipient": "user@example.com",
  "subject": "Thông báo giao hàng"
}
```

**Khác biệt cốt lõi:**
- Client chọn `"email"` hoặc `"sms"`, **không chọn tên Java class**.
- Tập subtype do annotation/configuration của server quyết định.
- Một `kind` không nằm trong map phải **bị từ chối**.
- DTO là data containers, không có side effects trong constructor/setters.
- Không dùng `defaultImpl` âm thầm nuốt giá trị type không hợp lệ.
- Khi các modules khác có thể gọi `registerSubtypes`, phải review tập subtype thực tế — **annotation whitelist không đủ nếu cấu hình runtime tự mở rộng nó ngoài ý định**.

### 9.1. Vì sao tránh `JsonTypeInfo.Id.CLASS` với untrusted JSON?

`Id.CLASS` dùng thông tin lớp thực làm type ID. Nếu resolver có phạm vi quá rộng, metadata có thể khiến caller thử khởi tạo class theo tên mà client đưa vào.

Khi thiết kế public API, **type identity là hợp đồng nghiệp vụ**, không nên là tên class runtime. Một tên logic `"email"` có thể giữ ổn định khi refactor package, trong khi FQCN vô tình công bố và gắn API vào cấu trúc triển khai nội bộ.

### 9.2. Đừng quên validation sau khi chọn subtype

Ví dụ `EmailNotificationDto` được chọn hợp lệ nhưng có:
- `recipient` rỗng.
- `subject` quá dài.
- Email recipient không được phép.
- Field thừa như `adminOnly`.
- Một request chứa hàng triệu phần tử ở nested list.
- Quá nhiều thông báo cho quota của tenant.

Subtype allowlist **chỉ giới hạn lớp có thể được tạo**, không phải tính đúng đắn hoặc quyền của các giá trị.

Thứ tự phù hợp:
1. Giới hạn byte size, depth và input rate.
2. Parse type discriminator theo grammar.
3. Chọn DTO trong allowlist.
4. Validate kiểu/trường/giới hạn.
5. Kiểm tra principal/tenant/action/recipient.
6. Chọn handler do server sở hữu.
7. Chỉ sau đó tạo side effects như gửi email hoặc ghi DB.

## 10. Phòng vệ chắc hơn: dispatch tường minh trước khi bind

Khi một API không cần object polymorphism động ở mọi cấp, có thể **parse JSON tree trước, chọn một trong hai final DTOs và bind tường minh**.

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class NotificationParser {
    private final ObjectMapper mapper;

    public NotificationParser() {
        mapper = new ObjectMapper();
        mapper.enable(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
        );
        mapper.enable(JsonParser.Feature.STRICT_DUPLICATE_DETECTION);

        // Không kích hoạt default typing với mapper này.
    }

    public NotificationCommand parse(String raw) throws Exception {
        if (raw == null || raw.length() > 20_000) {
            throw new IllegalArgumentException("Request size invalid");
        }

        JsonNode root = mapper.readTree(raw);
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("Expected object");
        }

        JsonNode kind = root.get("kind");
        if (kind == null || !kind.isTextual()) {
            throw new IllegalArgumentException("Missing kind");
        }

        switch (kind.textValue()) {
            case "email":
                return mapper.treeToValue(
                    root, EmailCommand.class
                );
            case "sms":
                return mapper.treeToValue(
                    root, SmsCommand.class
                );
            default:
                throw new IllegalArgumentException(
                    "Unsupported notification kind"
                );
        }
    }
}
```

Trong ví dụ này, `NotificationCommand` là interface nghiệp vụ và `EmailCommand`/`SmsCommand` là **DTOs riêng** có thuộc tính `kind` phù hợp schema. Mỗi DTO nên là final/record data class, không mang constructor có side effects. Với các classes có annotations liên quan polymorphism, cần tránh đưa chúng vào reader ở bước cuối để không vô tình kích hoạt type resolver khác.

**Các điểm đáng chú ý:**
- `switch` là allowlist tường minh; không có reflection từ client string.
- `FAIL_ON_UNKNOWN_PROPERTIES` giúp từ chối field không thuộc DTO nếu cấu hình có hiệu lực trên các class đó.
- `STRICT_DUPLICATE_DETECTION` giúp phát hiện JSON object keys trùng lặp trong parser path.
- Không deserialize JSON vào một bean có setters đặc quyền.
- Không thực thi handler trước validation/authorization.

**Lưu ý kỹ thuật:** ví dụ minh họa kiến trúc. `EmailCommand`, `SmsCommand` và `NotificationCommand` phải được định nghĩa trong ứng dụng; controller thực tế còn phải kiểm tra JSON bytes sau charset decoding, nesting limits, constraint validation và business rules. Đối với một API public, dùng `byte[]`/stream có body limit ở transport layer sẽ rõ hơn chỉ kiểm tra `String.length()`.

### 10.1. Tại sao nên dùng DTO riêng thay vì entity database?

Database entity có thể chứa:
- `id`, `tenantId` và `ownerId`.
- `role`, `permissions` hoặc `isVerified`.
- Fields phục vụ migrations và domain invariants.
- ORM lazy proxies hoặc callbacks.
- Relations tới object graphs khác.

Nếu bind raw JSON trực tiếp vào entity, client có thể cố gán fields không được phép. Cách đúng hơn:

```text
Untrusted JSON
    -> typed DTO
    -> validate
    -> authorize
    -> service constructs/updates domain entity
    -> persist
```

Type metadata không nên trở thành đường tắt để bỏ qua service layer.

## 11. `PolymorphicTypeValidator`: lớp bảo vệ có ích nhưng không là giấy phép mở rộng

Jackson cung cấp cơ chế **PolymorphicTypeValidator (PTV)** để kiểm soát subtype resolution trong các chế độ polymorphic phù hợp.

Một allowlist theo một package hoặc base class có thể **giảm phạm vi** hơn việc chấp nhận mọi subtype. Nhưng cần phân biệt:

- **Allowlist package** có thể trở nên quá rộng khi dependency/module mới được thêm.
- **Allowlist một interface/base type** chỉ an toàn khi tất cả implementations thực sự được kiểm soát và không có side effects.
- Một validator quá lỏng hoặc một policy cho phép `Object` có thể mở rộng hơn dự kiến.
- Một mapper khác hoặc custom deserializer có thể dùng cơ chế khác, không chịu cùng policy.
- Kiểm soát subtype không thay thế **field validation và authorization**.

**Khuyến nghị kiến trúc:** cho public/untrusted JSON, ưu tiên **logical discriminator có map cụ thể hoặc explicit switch**, dùng PTV như **defense in depth** ở những nơi buộc phải hỗ trợ polymorphic class binding.

### 11.1. Fail-closed khi type không được nhận

Nếu client gửi một `kind` lạ:
- Không thử `Class.forName(kind)`.
- Không thử dò package dựa trên tên gần đúng.
- Không fallback sang `Object.class` có quyền rộng.
- Không thử một deserializer “legacy unsafe” sau khi mapper an toàn từ chối.
- Không log nguyên payload hoặc stack trace ra response.

Hệ thống trả lỗi input rõ ràng như `unsupported notification kind`, log event ID và metadata tối thiểu.

## 12. .NET Newtonsoft.Json/Json.NET: `TypeNameHandling` là điểm cần review

Trong hệ sinh thái .NET, **Json.NET (Newtonsoft.Json)** hỗ trợ type-name handling để khôi phục các subtype. Khi các tùy chọn như `TypeNameHandling.All`, `Auto` hoặc `Objects` được dùng với JSON chưa tin cậy, **type metadata có thể được framework tiêu thụ để resolve .NET runtime types** trong một số ngữ cảnh.

Anti-pattern minh họa:

```csharp
using Newtonsoft.Json;

var settings = new JsonSerializerSettings
{
    // KHÔNG NÊN với JSON không tin cậy.
    TypeNameHandling = TypeNameHandling.All
};

object? value = JsonConvert.DeserializeObject<object>(
    untrustedJson,
    settings
);
```

**Không cần gadget payload** để nhận ra ranh giới nguy hiểm: client có thể ảnh hưởng tới kiểu object thông qua metadata nếu cấu hình deserializer cho phép điều đó.

### 12.1. Chính sách an toàn hơn: `TypeNameHandling.None`

```csharp
using Newtonsoft.Json;

var settings = new JsonSerializerSettings
{
    TypeNameHandling = TypeNameHandling.None,
    MaxDepth = 32
};

// DTO là cấu trúc dữ liệu có kiểu rõ, không phải Object tổng quát.
EmailCommand? command =
    JsonConvert.DeserializeObject<EmailCommand>(
        untrustedJson,
        settings
    );
```

Điều này:
- Không cho Json.NET dùng type names trong JSON theo cơ chế `TypeNameHandling`.
- Giới hạn một lớp deserialization resource exhaustion bằng `MaxDepth`.
- Bind vào một DTO có kiểu cụ thể, được ứng dụng định nghĩa.

**Nhưng còn hai bước cần làm:** chọn DTO bằng một discriminator allowlist nếu API polymorphic; và validate fields/business authorization. `TypeNameHandling.None` có thể **bỏ qua** một field `$type` không nhận diện, thay vì chủ động báo lỗi; nếu hợp đồng yêu cầu reject metadata lạ, phải kiểm tra unknown properties/schema riêng.

### 12.2. `SerializationBinder` không nên dùng như “lọc tên class bằng prefix”

Với code legacy không thể loại bỏ type-name handling ngay, Json.NET có thể dùng `ISerializationBinder` để giới hạn type được giải quyết. Tuy nhiên, một binder dùng `typeName.StartsWith("MyCompany.")` có thể quá rộng, và package/assembly names không tự là security boundary.

Nếu buộc giữ:
1. Dùng **exact allowlist** của những DTO types an toàn.
2. Giới hạn cả **type và assembly identity** theo hợp đồng.
3. Không sử dụng dynamic assembly scanning/`Type.GetType` tùy ý.
4. Từ chối nested types ngoài allowlist, không chỉ root.
5. Không bind vào domain/services/ORM objects.
6. Có tests side-effect-free với metadata ngoài allowlist.
7. Lập kế hoạch loại bỏ type-name handling khỏi public input.

**Cách mạnh nhất vẫn là không giải quyết type names từ untrusted JSON.** Một binder chỉ là biện pháp giảm rủi ro có điều kiện, không phải proof không có gadget.

## 13. System.Text.Json: explicit polymorphism theo allowed derived types

`System.Text.Json` là thư viện JSON khác với Newtonsoft.Json. Mặc định, nó **không tự biến một JSON `$type` bất kỳ thành một CLR type thông qua dynamic class lookup** theo kiểu `TypeNameHandling.All` của Json.NET.

Từ .NET 7 trở đi, có thể định nghĩa polymorphism tường minh với attributes:

```csharp
using System.Text.Json.Serialization;

[JsonPolymorphic(
    TypeDiscriminatorPropertyName = "kind",
    IgnoreUnrecognizedTypeDiscriminators = false
)]
[JsonDerivedType(typeof(EmailNotification), "email")]
[JsonDerivedType(typeof(SmsNotification), "sms")]
public abstract record Notification;

public sealed record EmailNotification(
    string Recipient,
    string Subject
) : Notification;

public sealed record SmsNotification(
    string Phone,
    string Message
) : Notification;
```

Đọc input:

```csharp
using System.Text.Json;
using System.Text.Json.Serialization;

var options = new JsonSerializerOptions
{
    PropertyNameCaseInsensitive = false,
    MaxDepth = 32,
    UnmappedMemberHandling =
        JsonUnmappedMemberHandling.Disallow
};

Notification? notification =
    JsonSerializer.Deserialize<Notification>(
        untrustedJson,
        options
    );
```

**Lưu ý version:** `JsonUnmappedMemberHandling` và option tương ứng có sẵn trong các phiên bản .NET hiện đại (ví dụ .NET 8+); phải kiểm tra target framework thực tế. Mẫu polymorphism attributes yêu cầu phiên bản hỗ trợ, và **cần test unknown type ID** bị từ chối đúng như hợp đồng.

**Nguyên lý:**
- Chỉ `"email"` và `"sms"` được ánh xạ.
- JSON không được cung cấp `typeof(SomeInternalService)` tùy ý.
- DTOs là data-only.
- Unknown discriminator không bị tự biến thành class khác.
- Unrecognized fields bị xử lý theo schema mà server chọn.
- Type mapping và converter options được review khi nâng framework.

### 13.1. Tính năng custom converter cần được xem riêng

Nếu ứng dụng tự viết `JsonConverter` và bên trong có:

```csharp
// KHÔNG NÊN: pseudocode dynamic type selection.
Type runtimeType = Type.GetType(inputTypeName, throwOnError: true)!;
// Deserialize vào runtimeType theo metadata từ client.
```

thì chính **custom converter** đã tạo lại rủi ro, dù `System.Text.Json` mặc định an toàn hơn về arbitrary type metadata.

**Không đánh đồng thư viện với toàn bộ cấu hình.** Một converter, callback hoặc reflection helper có thể phá ranh giới ngay cả khi serializer cơ bản không bật type name handling.

## 14. Python: discriminated unions và strict DTO validation

Python `json.loads` trả về `dict`/`list`/`str`/`int`... và không tự tạo một class có tên từ JSON field.

```python
import json

data = json.loads('{"kind": "email", "subject": "Hello"}')
assert type(data) is dict
assert data["kind"] == "email"
```

Nguy cơ xuất hiện khi ứng dụng viết code như:

```python
# KHÔNG NÊN: dữ liệu từ JSON chọn class tùy ý.
class_name = payload["class"]
target_class = lookup_any_class_by_name(class_name)
obj = target_class(**payload["params"])
```

Ở đây `lookup_any_class_by_name` là một abstraction mô tả code không an toàn, không phải hàm tiêu chuẩn. Nó có thể dùng import động, globals hoặc registry quá rộng. **Đừng để chuỗi untrusted chọn Python type tùy ý**.

### 14.1. Pydantic v2 discriminated union

Với Pydantic v2, một thiết kế rõ ràng dùng `Literal` và discriminator:

```python
from typing import Annotated, Literal, Union
import json
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
)

class EmailDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["email"]
    recipient: str
    subject: str

class SmsDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["sms"]
    phone: str
    message: str

NotificationDto = Annotated[
    Union[EmailDto, SmsDto],
    Field(discriminator="kind"),
]

adapter = TypeAdapter(NotificationDto)

def reject_duplicate_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result

def parse_notification(raw: bytes):
    if type(raw) is not bytes or len(raw) > 20_000:
        raise ValueError("Request too large")

    data = json.loads(
        raw,
        object_pairs_hook=reject_duplicate_pairs,
    )

    return adapter.validate_python(data)
```

Điểm mạnh:
- Tập kind chỉ có `"email"` và `"sms"`.
- `extra="forbid"` từ chối fields không nằm trong DTO.
- `object_pairs_hook` từ chối JSON keys trùng lặp trong các object được parser đọc.
- `TypeAdapter` chọn subtype theo discriminator do code định nghĩa, không dùng tên class từ input.
- Body có byte limit trước parsing.

Điểm còn thiếu để đưa vào production:
- Email/phone format, text length, Unicode và semantic constraints.
- Quota về nesting và số lượng object/nội dung.
- Authentication/tenant/recipient authorization.
- Input parser và exception mapping chuẩn cho response.
- Không tạo side effect trong validation hooks.
- Không dùng Pydantic models như service objects có network/file access.

**Pydantic v1 và v2 khác API**; không sao chép code trên vào version khác mà không kiểm tra.

## 15. JavaScript/Node.js: `JSON.parse` không tự khởi tạo class

Ví dụ:

```javascript
const input = '{"kind":"email","recipient":"user@example.com"}';
const data = JSON.parse(input);

console.log(data.kind); // "email"
```

Đây là một plain object. Rủi ro thường đến từ **logic tiếp theo**, chẳng hạn:

```javascript
// KHÔNG NÊN: typeName từ input bị đưa vào loader động.
const typeName = parsed.type;
const Constructor = dynamicResolveClass(typeName);
const object = new Constructor(parsed.options);
```

`dynamicResolveClass` chỉ là tên minh họa; vấn đề là **dynamic resolution** dựa trên giá trị bên ngoài.

### 15.1. Dùng allowlist handler rõ ràng

```javascript
const HANDLERS = new Map([
  ["email", handleEmail],
  ["sms", handleSms],
]);

function parseNotification(raw) {
  if (typeof raw !== "string" ||
      Buffer.byteLength(raw, "utf8") > 20_000) {
    throw new TypeError("Invalid JSON size");
  }

  const input = JSON.parse(raw);

  if (
    input === null ||
    Array.isArray(input) ||
    typeof input !== "object"
  ) {
    throw new TypeError("Expected JSON object");
  }

  const kind = input.kind;
  if (typeof kind !== "string" || !HANDLERS.has(kind)) {
    throw new TypeError("Unknown kind");
  }

  const allowedFields = kind === "email"
    ? new Set(["kind", "recipient", "subject"])
    : new Set(["kind", "phone", "message"]);

  for (const key of Object.keys(input)) {
    if (!allowedFields.has(key)) {
      throw new TypeError("Unexpected field");
    }
  }

  // Per-field checks và quyền sẽ được thực hiện trước handler.
  return input;
}

async function dispatch(raw, principal) {
  const dto = parseNotification(raw);
  validateFields(dto);
  await authorizeNotification(principal, dto);
  const handler = HANDLERS.get(dto.kind);
  return handler(dto);
}
```

`handleEmail`, `handleSms`, `validateFields` và `authorizeNotification` là functions do server định nghĩa. **Không cho client đăng ký handler mới hoặc quyết định tên module/class** qua JSON.

Cần lưu ý:
- `JSON.parse` thông thường không từ chối JSON duplicate keys; nếu hợp đồng không cho duplicates, chọn parser có duplicate detection.
- `Object.keys`/`Set` chỉ là một phần schema; phải kiểm tra loại và độ dài từng field.
- Không dùng `Object.assign(privilegedObject, input)` hoặc deep merge không an toàn.
- Không gọi handler nếu authorization thất bại.
- Không truyền toàn bộ raw JSON vào template/shell/SQL downstream.

## 16. Go `encoding/json`: chọn typed struct bằng discriminator

Go không có cơ chế tương đương “lấy chuỗi JSON rồi tự khởi tạo bất kỳ Java class” trong `encoding/json` mặc định. Nhưng application code vẫn có thể viết một registry factory tùy ý, hoặc xử lý untrusted metadata thành handler selection không được kiểm soát.

Một cách thiết kế rõ ràng:

```go
package notifications

import (
    "bytes"
    "encoding/json"
    "errors"
    "io"
)

type Envelope struct {
    Kind string `json:"kind"`
}

type Email struct {
    Kind      string `json:"kind"`
    Recipient string `json:"recipient"`
    Subject   string `json:"subject"`
}

type SMS struct {
    Kind    string `json:"kind"`
    Phone   string `json:"phone"`
    Message string `json:"message"`
}

func decodeStrict[T any](raw []byte, dest *T) error {
    decoder := json.NewDecoder(bytes.NewReader(raw))
    decoder.DisallowUnknownFields()

    if err := decoder.Decode(dest); err != nil {
        return err
    }

    // Không chấp nhận hai JSON values nối nhau.
    var extra any
    if err := decoder.Decode(&extra); !errors.Is(err, io.EOF) {
        return errors.New("unexpected trailing JSON")
    }
    return nil
}

func Parse(raw []byte) (any, error) {
    if len(raw) == 0 || len(raw) > 20_000 {
        return nil, errors.New("invalid size")
    }

    var envelope Envelope
    if err := json.Unmarshal(raw, &envelope); err != nil {
        return nil, err
    }

    switch envelope.Kind {
    case "email":
        var item Email
        if err := decodeStrict(raw, &item); err != nil {
            return nil, err
        }
        if item.Kind != "email" {
            return nil, errors.New("invalid kind")
        }
        return item, nil

    case "sms":
        var item SMS
        if err := decodeStrict(raw, &item); err != nil {
            return nil, err
        }
        if item.Kind != "sms" {
            return nil, errors.New("invalid kind")
        }
        return item, nil

    default:
        return nil, errors.New("unsupported kind")
    }
}
```

**Phạm vi ví dụ:**
- `switch` chỉ chọn trong hai kiểu do server khai báo.
- `DisallowUnknownFields` giúp từ chối field lạ ở lần bind cuối.
- `Decode` lần thứ hai giúp phát hiện dữ liệu JSON nối thêm sau object đầu.
- Chưa có validation email/phone/subject hoặc authorization.
- **`encoding/json` có thể chấp nhận duplicate member names và quy tắc matching field names**; `DisallowUnknownFields` không tự từ chối duplicates. Nếu đó là invariant bắt buộc, cần giải pháp parser/validation phù hợp.
- Việc `any` làm return type không có nghĩa client được khởi tạo một object ngoài switch; chỉ những structs cố định được code tạo.
- Giới hạn bytes không thay thế depth/memory/concurrency quota.

## 17. Vì sao nhiều ngôn ngữ vẫn có cùng trust boundary?

| Runtime | Cách biểu diễn input đơn giản | Điểm cần tránh | Hướng ưu tiên |
| --- | --- | --- | --- |
| Java/Jackson | `JsonNode` hoặc typed DTO | Default typing rộng, `Id.CLASS` ngoài ý định | `Id.NAME` + known subtypes hoặc explicit switch |
| .NET Json.NET | Typed DTO | `TypeNameHandling.All/Auto` trên untrusted JSON | `None` + explicit discriminator/binder giới hạn |
| .NET System.Text.Json | `JsonDocument`/typed record | Custom converter dùng `Type.GetType` tùy ý | `JsonDerivedType` allowlist |
| Python | `dict`/Pydantic model | Dynamic import/class lookup từ field JSON | Discriminated union với `Literal` |
| JavaScript | Plain object từ `JSON.parse` | Dynamic loader/constructor map/unsafe merge | Fixed handler map và schema |
| Go | Typed structs/maps | Untrusted registry lookup/handler mapping | `switch`/typed decode, strict schema |
| Other serializers | Tuỳ thư viện | Class metadata resolution, unsafe constructors | DTOs, stable logical IDs, deny unknown |

Một rule chung: **tách “người gửi chọn tác vụ nghiệp vụ trong API được công bố” khỏi “người gửi chọn implementation class chạy trong tiến trình”.**

## 18. Authentication và authorization không thể được nhúng trong type name

Giả sử một endpoint nhận:

```json
{
  "kind": "email",
  "recipient": "finance@example.com",
  "subject": "Báo cáo",
  "reportId": "R-42"
}
```

Ngay cả khi `"email"` được allowlist và DTO hợp lệ, người gửi vẫn **không tự có quyền gửi báo cáo R-42 tới một địa chỉ tùy ý**.

Cần kiểm tra:
1. Principal được xác thực.
2. Tenant/workspace/role của principal đến từ nguồn đáng tin.
3. Principal có quyền đọc báo cáo `R-42`.
4. Principal có quyền **send/share** nội dung cho recipient đó.
5. Recipient và outbound channel thuộc chính sách.
6. Rate/quota/consent/approval được kiểm tra.
7. Chỉ sau đó handler thực hiện gửi.

Một loại JSON hợp lệ không tự là **capability**.

### 18.1. Subtype allowlist khác action allowlist

Ứng dụng có thể cho phép `"email"` và `"sms"` về mặt schema, nhưng một tenant chỉ được quyền gửi email. **Type is valid** và **action is authorized** là hai quyết định riêng.

Nếu đưa role như `"admin"` hoặc `"internal"` vào JSON type metadata rồi tin nó, đó là authority confusion: input người dùng không được tự nâng quyền của handler.

## 19. Constructors, setters và deserialization hooks: làm ít việc nhất có thể

Một object được tạo khi deserialize có thể gọi constructor, property setter, converter, validator hook hoặc những callback khác theo framework.

Không nên thiết kế DTO có những hành vi như:

```java
// KHÔNG NÊN: minh họa side-effectful constructor.
public final class NotificationDto {
    public NotificationDto(String targetUrl) {
        // Không tạo network request trong constructor DTO.
        // networkClient.fetch(targetUrl);  // Pseudocode only.
    }
}
```

Lý do:
- Input chưa được kiểm tra xong khi constructor/hook có thể được gọi.
- Authorization có thể chưa diễn ra.
- Exception sau side effect không hoàn tác hành vi.
- Class có thể vô tình trở thành một phần của gadget surface.
- Unit tests kiểu “throw khi JSON sai” có thể bỏ sót side effect đã xảy ra trước throw.

**Mẫu tốt:** deserializer chỉ tạo data-only DTO; service layer validate/authorize rồi gọi hành vi có chủ đích.

### 19.1. Validate trước khi dùng, nhưng đừng quên bind-time behavior

Một lời khuyên “deserialize trước rồi validate ngay sau” **không đủ** nếu bản thân deserializer có thể instantiate class ngoài allowlist và kích hoạt side effect trong quá trình bind. Vì vậy cần:
1. Giới hạn type resolution **trước khi khởi tạo**.
2. Dùng DTO không có privileged behavior.
3. Không có custom hooks tạo network/file/process khi parse.
4. Sau bind, validate field và authorization **trước business handler**.

## 20. Duplicate keys và bất đồng giữa các bước parse

JSON text có thể chứa object member names trùng nhau. Một số parser chọn giá trị cuối, một số chọn giá trị đầu, một số báo lỗi; cách xử lý không phải lúc nào cũng giống nhau.

Ví dụ minh họa policy ambiguity:

```json
{
  "kind": "email",
  "kind": "sms",
  "message": "hello"
}
```

Nếu một gateway kiểm tra giá trị đầu, nhưng backend lấy giá trị cuối, policy decisions có thể không nhất quán.

**Khuyến nghị khi kiểm soát input nhạy cảm:**
- Dùng parser có khả năng reject duplicate keys, hoặc thực hiện bước validate đáng tin.
- Tránh parse JSON hai lần bằng **hai thư viện có semantics khác**.
- Không cho một schema validator đánh giá dữ liệu theo cách khác với object binder cuối.
- Test repeated keys ở root và nested objects.
- Không dựa vào thứ tự property khi hợp đồng không quy định.
- Nếu legacy format có duplicate keys, xử lý migration có kiểm soát.

**Chặn duplicate keys không thay thế subtype allowlist.** Nó chủ yếu giảm parsing ambiguity.

### 20.1. Case sensitivity và aliases

Một số binders hỗ trợ case-insensitive property matching, aliases hoặc naming policies. Input có `Kind`, `kind` hoặc tên field tương đương có thể được xử lý khác giữa validators.

Khi field type discriminator là security-sensitive:
- Chọn một tên canonical.
- Quy định case sensitivity rõ.
- Không chấp nhận nhiều aliases ngoài lý do tương thích.
- Kiểm thử các trường hợp property collision/casing.
- Đảm bảo mọi tầng dùng cùng quyết định về subtype.

## 21. Nested object graph và collections: nơi default typing có thể mở rộng quá mức

Một route có thể bind vào DTO an toàn:

```json
{
  "kind": "email",
  "metadata": {
    "campaign": "november"
  }
}
```

Nhưng nếu `metadata` được khai báo là `Object`/`Any` hoặc collection chứa generic objects, và global mapper bật type metadata resolution, **subobjects** có thể được deserialized theo runtime types từ dữ liệu ngoài.

Cần review:
- Polymorphic annotations trên fields nested.
- Collection elements declared as `Object` hoặc interface.
- Unwrapped/wrapped type IDs.
- Custom converters cho maps và nested values.
- Default typing trên shared mapper.
- Global modules đăng ký subtypes.
- Caching/queue serializer options khác với HTTP mapper.
- DTO có property nhận arbitrary object graph mà không có lý do nghiệp vụ.

**Thiết kế thay thế:** nếu metadata chỉ là dictionary của một số primitive values, khai báo `Map<String, String>` hoặc schema object cụ thể; đừng dùng “deserialize thành bất cứ thứ gì” chỉ để giữ linh hoạt.

## 22. Resource exhaustion vẫn có thể xảy ra khi không có gadget

Một payload JSON có thể gây vấn đề availability mà không cần class metadata:
- Body cực lớn.
- Object/array lồng sâu.
- Số lượng phần tử rất lớn.
- Chuỗi/number có độ dài bất thường.
- Repeated parsing hoặc deep copies.
- Type resolution/compilation/annotation inspection tốn chi phí.
- Recursive object mapping hoặc graph allocation lớn.
- Queue worker xử lý quá nhiều messages cùng lúc.

Vì vậy cần:
1. Body bytes limit **trước parse**.
2. Max nesting/depth theo parser.
3. Field length và collection cardinality theo schema.
4. Request/job concurrency và timeout.
5. Memory/CPU limits cho worker.
6. Giới hạn number precision/range.
7. Hạn số lần retries; dead-letter policy.
8. Metric về rejection, parse latency, memory và error rate.

**Một type allowlist tốt không phải DoS protection hoàn chỉnh.**

### 22.1. Không chỉ kiểm tra `string.length` sau khi đã buffer toàn bộ body

Nếu HTTP framework đã đọc toàn bộ request vào RAM rồi mới kiểm tra `raw.length`, service đã trả chi phí memory cho input lớn.

Dùng server/proxy limits hoặc bounded streaming reader trước khi tạo JSON string/object. Đặt cả **compressed và decompressed size limits** nếu hệ thống hỗ trợ request compression.

## 23. Field validation: chỉ nhận những giá trị cần thiết

Với `EmailNotificationDto`:
- `recipient` là email theo schema/domain policy.
- `subject` có maximum length và Unicode policy.
- `kind` đúng giá trị `"email"`.
- Không nhận `isAdmin`, `tenantId` do client tự khẳng định.
- Không nhận nested `handlerClass` hoặc `callbackType`.
- Không nhận unknown fields trừ khi có extension policy rõ.

Với `SmsNotificationDto`:
- `phone` phải được parse/normalize theo chính sách quốc gia.
- `message` có byte/character quota.
- Người gửi phải có quyền gửi tới số đó.
- Không cho payload chỉ định internal SMS provider class.

### 23.1. Tách dữ liệu về nghiệp vụ khỏi dữ liệu vận hành

Tránh để user gửi:

```json
{
  "kind": "email",
  "transportClass": "com.example.internal.FastMailTransport",
  "retryPolicyClass": "com.example.internal.NoLimit",
  "recipient": "user@example.com"
}
```

Ngay cả khi `transportClass` chỉ là string, nếu service sau đó dùng reflection để chọn implementation, ranh giới type selection đã bị chuyển đến tầng khác.

**Vận hành phải do server quyết định** qua policy/feature configuration đáng tin, không qua tùy chọn class name từ request.

## 24. Tên type có ý nghĩa thay đổi theo version

Một API publish FQCN như:

```text
com.company.notifications.EmailNotification
```

vô tình gắn client vào package/class name của server. Nếu refactor code, JSON messages cũ có thể hỏng; để tương thích, nhóm phát triển có thể bật fallback dynamic class resolution hoặc đăng ký quá nhiều legacy types.

Một giải pháp bền hơn là **logical versioned type ID**:

```json
{
  "schemaVersion": 2,
  "kind": "email",
  "recipient": "user@example.com",
  "subject": "Đơn hàng đã giao"
}
```

Ở server:

```text
schemaVersion 1, kind "email" -> EmailV1Dto
schemaVersion 2, kind "email" -> EmailV2Dto
schemaVersion 2, kind "sms"   -> SmsV2Dto
anything else                -> reject
```

**Version và type ID là dữ liệu hợp đồng**, không phải tên class, reflection hint hay yêu cầu load module mới.

### 24.1. Migration legacy JSON có `$type`

Nếu hệ thống trước đây lưu messages chứa class names:
1. Kiểm kê nguồn dữ liệu và những type IDs đang tồn tại.
2. Dựng **migration mapping tường minh** từ type names cũ sang logical IDs mới.
3. Chạy migration trong process giới hạn quyền, dùng data-only parser hoặc DTO mapping, không bật dynamic deserialization rộng để “đọc cho tiện”.
4. Từ chối entries lạ và đưa vào hàng chờ kiểm tra.
5. Chuyển consumers mới sang versioned DTO schemas.
6. Xóa fallback load-by-class-name sau migration deadline.
7. Có regression tests với samples hợp lệ và invalid metadata.

**Không biến dữ liệu lịch sử thành lý do bật global unsafe typing cho mọi HTTP request.**

## 25. Queues, caches và internal APIs: authenticated không đồng nghĩa trusted

Một producer nội bộ có thể tạo JSON event rồi gửi tới queue. Nhưng:
- Nhiều services có thể publish cùng topic.
- Tenant khác có thể tác động dữ liệu trong event.
- Event có thể được lưu lâu và replay sau khi code thay đổi.
- Một service compromised có thể gửi payload ngoài schema.
- Một cache có thể chứa records từ user input.
- Retry/dead-letter worker có thể dùng serializer khác với HTTP endpoint.

**Xác thực producer giúp xác định nguồn**, không có nghĩa producer được phép chọn runtime class tùy ý trong consumer.

### 25.1. Event envelopes có phiên bản và schema

```json
{
  "eventType": "notification.requested",
  "version": 1,
  "eventId": "EVT-42",
  "tenantId": "tenant-17",
  "payload": {
    "kind": "email",
    "recipient": "user@example.com",
    "subject": "Chào mừng"
  }
}
```

Consumer cần:
- Xác thực producer hoặc transport identity.
- Schema version và event type allowlist.
- Tenant provenance từ nguồn đáng tin, không chỉ field JSON.
- Parse payload vào DTO tương ứng.
- Authorization/ownership ở thời điểm hành động.
- Idempotency/replay protection.
- Rate/memory limits.
- Không global deserialize vào arbitrary object graph.
- Logs/metrics không chứa raw secret.

## 26. Cách đánh giá tác động bảo mật một cách chính xác

Một báo cáo thấy `@class` trong request có thể nêu **nghi vấn**, nhưng kết luận phải kiểm chứng:

1. **Deserializer nào** dùng input?
2. **Kiểu đích** là gì, có abstract/interface/`Object` không?
3. **Cấu hình polymorphism** nào đang bật?
4. **Type metadata được nhận tại đâu**, root hay nested?
5. **Class names có được client điều khiển** không?
6. **Tập class được resolver cho phép** là gì?
7. **Có side effects** khi khởi tạo/bind hoặc hậu xử lý không?
8. **Có permission/secret/network** nào trong tiến trình?
9. **Có sandbox, class allowlist hoặc version mitigations** không?
10. **Có thể tạo tác động không mong muốn** mà không cần giả định một gadget không tồn tại không?

Không dùng một ví dụ class tùy ý để tuyên bố RCE khi chưa chứng minh đường thực thi. Ngược lại, không bỏ qua lỗ hổng chỉ vì một payload mẫu không chạy: **đường class selection ngoài quyền** vẫn là vấn đề kiến trúc cần khắc phục.

### 26.1. Mức độ nghiêm trọng phụ thuộc môi trường

| Điều kiện | Ý nghĩa đánh giá |
| --- | --- |
| Chỉ plain JSON parse thành map | Không đủ chứng minh polymorphic deserialization |
| Explicit discriminator vào hai DTO | Kiểm soát subtype tốt, cần test nested/fields |
| Default typing rộng + untrusted JSON | Cần ưu tiên review vì type resolution rộng |
| Type resolver bị hạn bởi exact allowlist | Giảm bề mặt, vẫn review class behavior |
| Classpath có gadget liên quan | Có thể tăng impact, cần chứng minh điều kiện |
| Constructor/setter có privileged side effects | Không nên chạy trong DTO bind stage |
| Process có FS/network/secret quyền rộng | Blast radius lớn hơn |
| Server có least privilege và quotas | Giảm tác động, không thay sửa code |
| Unknown type bị reject trước instantiation | Tín hiệu kiểm soát fail-closed tốt |
| JSON nested fields có dynamic typing | Có thể tạo đường bypass top-level policy |

## 27. Kiểm thử: chứng minh type ngoài allowlist không được khởi tạo

Nguyên tắc kiểm thử:

> **Mọi type ID ngoài hợp đồng phải bị từ chối trước khi tạo object/side effect của bất kỳ class không được cấp phép nào.**

Không đủ để assert HTTP trả 400: một constructor có thể đã chạy rồi request mới bị từ chối ở bước validation. Với code có nguy cơ, cần **spy/indicator** không gây hại để kiểm tra các code paths không mong muốn không được gọi.

### 27.1. Bộ JSON test vô hại

**Hợp lệ:**

```json
{
  "kind": "email",
  "recipient": "user@example.com",
  "subject": "Hello"
}
```

**Unknown type:**

```json
{
  "kind": "unsupported_kind",
  "recipient": "user@example.com"
}
```

**Class-name metadata ngoài hợp đồng:**

```json
{
  "kind": "email",
  "@class": "example.test.UnregisteredDto",
  "recipient": "user@example.com",
  "subject": "Hello"
}
```

**Json.NET-style metadata không được khai báo:**

```json
{
  "$type": "Example.Test.UnregisteredDto",
  "kind": "email",
  "recipient": "user@example.com",
  "subject": "Hello"
}
```

**Trùng discriminator:**

```json
{
  "kind": "email",
  "kind": "sms",
  "message": "Hello"
}
```

**Nested metadata:**

```json
{
  "kind": "email",
  "recipient": "user@example.com",
  "subject": "Hello",
  "metadata": {
    "$type": "Example.Test.UnregisteredDto"
  }
}
```

Những ví dụ chỉ dùng **class names giả định**. Không cần payload gọi shell hoặc đọc filesystem để test chính sách.

### 27.2. Positive và negative phải đi cùng nhau

Nếu tất cả JSON đều bị reject, negative tests vẫn có thể pass dù cấu hình hỏng. Vì vậy luôn có:
- Positive test cho mỗi allowed kind.
- Negative test unknown kind.
- Negative test metadata class name.
- Negative test nested unexpected fields.
- Duplicate-key test.
- Oversized/deep JSON test.
- Authorization test.
- No-side-effect-before-validation test.

## 28. Unit tests Python/Pydantic

Dùng `parse_notification` ở mục 14:

```python
import json
import pytest
from pydantic import ValidationError

def test_email_kind_is_allowed():
    payload = b'''{
      "kind": "email",
      "recipient": "user@example.com",
      "subject": "Hello"
    }'''
    value = parse_notification(payload)
    assert isinstance(value, EmailDto)

def test_sms_kind_is_allowed():
    payload = b'''{
      "kind": "sms",
      "phone": "+84123456789",
      "message": "Hello"
    }'''
    value = parse_notification(payload)
    assert isinstance(value, SmsDto)

def test_unknown_kind_is_rejected():
    payload = b'{"kind":"unknown","value":"data"}'
    with pytest.raises(ValidationError):
        parse_notification(payload)

def test_class_metadata_is_not_allowed():
    payload = b'''{
      "kind": "email",
      "@class": "example.test.UnregisteredDto",
      "recipient": "user@example.com",
      "subject": "Hello"
    }'''
    with pytest.raises(ValidationError):
        parse_notification(payload)

def test_duplicate_kind_is_rejected():
    payload = b'{"kind":"email","kind":"sms"}'
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        parse_notification(payload)

def test_oversized_body_is_rejected():
    with pytest.raises(ValueError):
        parse_notification(b" " * 20_001)
```

Các tests này kiểm tra **tập subtype và cấu trúc DTO**. Chúng không kiểm tra tính hợp lệ thực tế của email hoặc quyền gửi. Những điều đó cần validators và authorization tests riêng.

### 28.1. Test không có side effect

Trong một notification service, hãy dùng fake mailer/SMS sender có counters:

```python
class FakeMailer:
    def __init__(self):
        self.sent = []

    def send(self, recipient, subject):
        self.sent.append((recipient, subject))

def test_invalid_kind_never_calls_mailer():
    mailer = FakeMailer()

    def dispatch_for_test(raw):
        dto = parse_notification(raw)
        # Ứng dụng thật phải authorize trước khi gọi mailer.
        if isinstance(dto, EmailDto):
            mailer.send(dto.recipient, dto.subject)

    with pytest.raises(ValidationError):
        dispatch_for_test(b'{"kind":"unsupported"}')

    assert mailer.sent == []
```

`dispatch_for_test` chỉ là bộ điều phối tối thiểu dành cho test; service thật phải kiểm tra authorization và quota trước khi gọi mailer. Bài test bắt **lỗi validation cụ thể**, đồng thời xác nhận mailer không được gọi khi loại JSON không hợp lệ. Tập trung vào bất biến: **không có action với dữ liệu bị reject**.

## 29. Unit tests Java/Jackson

Với DTOs dùng `@JsonTypeInfo(Id.NAME)` ở mục 9:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class NotificationTypeTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void acceptsEmailSubtype() throws Exception {
        String json = """
            {
              "kind":"email",
              "recipient":"user@example.com",
              "subject":"Hello"
            }
            """;

        NotificationDto dto =
            mapper.readValue(json, NotificationDto.class);
        assertInstanceOf(EmailNotificationDto.class, dto);
    }

    @Test
    void rejectsUnrecognizedKind() {
        String json = """
            {"kind":"unregistered","value":"data"}
            """;

        assertThrows(
            Exception.class,
            () -> mapper.readValue(json, NotificationDto.class)
        );
    }

    @Test
    void rejectsUnregisteredClassAsKind() {
        String json = """
            {"kind":"example.test.UnregisteredDto"}
            """;

        assertThrows(
            Exception.class,
            () -> mapper.readValue(json, NotificationDto.class)
        );
    }
}
```

**Chú ý:** `assertThrows(Exception.class)` chỉ minh họa acceptance criterion tổng quát. Trong bộ test sản phẩm, assert **loại lỗi deserialization cụ thể** và có positive test chứng minh mapper hoạt động. Nếu ứng dụng có global modules/`registerSubtypes`, test phải khởi tạo **đúng mapper production** thay vì `new ObjectMapper()` sạch như ví dụ.

### 29.1. Nested type và metadata lạ

Kiểm tra:
- `kind` hợp lệ nhưng có `@class` hoặc `$type` ngoài schema.
- Nested map chứa type hint.
- Một collection khai báo phần tử `Object`.
- Một subtype có thêm fields như `ownerId`, `isAdmin`.
- Duplicate `kind` với hai giá trị khác nhau.
- Invalid enum/casing.
- Type ID ngoài allowlist sau khi dependency đăng ký modules.
- Unknown type bị reject trước bất kỳ constructor/hook có side effect.

Không chỉ test hai DTOs đơn giản trong môi trường mapper không có cùng options/modules như runtime.

## 30. Integration tests: toàn tuyến HTTP, queue và worker

Ma trận kiểm thử:

| Tình huống | Ranh giới | Kỳ vọng |
| --- | --- | --- |
| `kind=email` hợp lệ | HTTP parse/dispatch | Bind đúng EmailDto |
| `kind=sms` hợp lệ | HTTP parse/dispatch | Bind đúng SmsDto |
| Missing `kind` | Schema | Reject |
| `kind` là number/array | Type validation | Reject |
| Unknown `kind` | Type allowlist | Reject |
| `kind` là Java/.NET class name | Type resolver | Reject |
| JSON có `@class` lạ | Unknown field policy | Reject nếu hợp đồng cấm |
| JSON có `$type` lạ | Unknown field policy | Reject nếu hợp đồng cấm |
| Duplicate `kind` | JSON parsing | Reject hoặc behavior được chứng minh |
| Mixed-case `Kind` | Field naming policy | Nhất quán, không bypass |
| Nested type metadata | Nested object graph | Không instantiate unapproved type |
| Polymorphic collection | Element type policy | Chỉ allowlist DTOs |
| Mapper default typing bị bật | Config regression | Tests phát hiện cấu hình sai |
| External module đăng ký subtype | Runtime config | Tập allowed types không tăng lén |
| Json.NET `TypeNameHandling.All` | Config check | Không dùng với input ngoài |
| System.Text.Json custom converter | Type resolution | Không gọi reflection tùy ý |
| Python dynamic import từ kind | Application logic | Không tồn tại đường này |
| JS dynamic constructor registry | Application logic | Chỉ Map allowlist |
| DTO có setter side effect | Construction stage | Không dùng hoặc test không xảy ra |
| Unknown JSON fields | Schema | Reject nếu contract chặt |
| Oversized body | Transport/parse budget | Reject trước parse |
| JSON quá sâu | Parser depth | Reject |
| Danh sách quá nhiều items | Resource budget | Reject |
| User A gửi tenant B | Authorization | Reject |
| Recipient ngoài chính sách | Business authorization | Reject |
| Queue message cũ có FQCN | Migration | Mapping tường minh hoặc quarantine |
| Retry event không idempotent | Worker behavior | Không gửi lặp ngoài ý định |
| Log raw payload có secret | Observability | Không ghi secret |
| Framework nâng cấp | Regression | Tests pass với mapper thật |

### 30.1. Bằng chứng kiểm thử mạnh hơn một HTTP 400

Một 400 có thể đến từ:
- Cấu hình parser sai làm **mọi request thất bại**.
- JSON malformed trước khi đến type resolver.
- Một constructor chạy side effect rồi binder mới throw.
- Middleware từ chối field trước khi mapper được dùng.
- Authorization layer được gọi quá muộn.

Do đó:
1. Có positive test với allowed kind.
2. Ghi nhận handler/constructor spy counters.
3. Kiểm tra không có unauthorized network/file/db action.
4. Sử dụng đúng mapper/options/modules production.
5. So sánh behavior HTTP, queue, cache và background workers.
6. Không chạy gadget exploit payload thật trong môi trường sản xuất.

## 31. Logging, errors và vận hành

Một unsafe deserialization attempt có thể làm phát sinh:
- Tên lớp/assembly lạ.
- Exception stack trace.
- Input cực lớn hoặc nested object.
- Nhiều lỗi lặp theo tenant/IP.
- Worker crash hoặc OOM.
- Request latency tăng.
- Dữ liệu nhạy cảm nằm trong JSON.

Nên ghi **metadata tối thiểu**:
- Correlation/request ID do hệ thống xác định.
- Endpoint/operation.
- Schema version.
- Giá trị `kind` đã được rút gọn/allowlist hoặc event reason, không raw payload.
- Body length bucket.
- Mapper/config version.
- Rejection reason code.
- Tenant/principal ID theo policy.
- Thời gian parse và tỷ lệ reject.

Không ghi toàn bộ JSON nếu chứa email, token, API key hoặc PII. Không trả stack trace, classpath, assembly names hay file path cho client.

### 31.1. Metrics và cảnh báo

| Chỉ số | Tại sao cần | Giới hạn diễn giải |
| --- | --- | --- |
| Unknown type ID rejects | Phát hiện input ngoài contract | Cũng có thể là client lỗi version |
| Duplicate-key rejects | Nhận diện ambiguity | Không đồng nghĩa exploit |
| Parse latency | Phát hiện chi phí cao | Có thể do body lớn hoặc CPU |
| Max-depth/size rejects | Resource protection | Cần điều chỉnh theo workload |
| Unexpected constructor errors | Gợi ý mapping/config problem | Không tự chứng minh gadget |
| Queue DLQ/retries | Phát hiện poison messages | Xem idempotency và config |
| Unauthorized action attempts | Business policy | Tách khỏi schema errors |
| Type registration changes | Phát hiện mở rộng subtype | Cần review intentional changes |

Một tỷ lệ reject tăng cần được điều tra theo logs an toàn; không tự động trả lại raw JSON làm debug response.

## 32. Least privilege và cô lập process

Dù ứng dụng đã giới hạn DTOs, vẫn nên:
- Không cấp file system hoặc network access không cần thiết cho parser/worker.
- Không đặt secrets trong global object registry mà converter có thể đọc.
- Giới hạn quyền của queue consumer theo tác vụ.
- Hạn chế process execution/shell access cho data ingestion components.
- Dùng least-privileged database credentials.
- Tách các converters/legacy parsers có rủi ro thành process riêng nếu chưa loại bỏ được.
- Bảo đảm retry/timeout/memory quotas.
- Cập nhật thư viện serialization và rà soát cấu hình sau nâng cấp.

**Sandbox/least privilege giảm thiểu tác động, nhưng không thay thế sửa type resolver**. Cấm attacker chọn arbitrary class vẫn là biện pháp cốt lõi.

## 33. Tình huống thực tế: hệ thống gửi thông báo nhiều kênh

Giả sử một nền tảng thương mại có endpoint:

```text
POST /notifications
```

Client gửi thông báo email hoặc SMS. API cũ có một field `className` để backend khởi tạo mọi `NotificationHandler` bằng reflection.

### 33.1. Thiết kế cũ

```java
// KHÔNG NÊN: pseudocode minh họa.
String className = incoming.get("className");
Class<?> type = Class.forName(className);
Object handler = type.getDeclaredConstructor().newInstance();
handlerService.execute(handler, incoming);
```

Các vấn đề:
1. Client có thể đề xuất runtime class name.
2. Scope của class lookup không phải hợp đồng public API.
3. Object được tạo trước khi business constraints được kiểm tra đầy đủ.
4. Một dependency có thể làm tập class hiện diện thay đổi.
5. Có thể bypass sự phân biệt roles/tenants/kênh gửi.
6. Class names bị lộ và gắn API vào implementation.
7. Không có schema riêng cho từng channel.
8. Một loại handler mới có side effect có thể vô tình thành bề mặt đầu vào.
9. Queue worker có thể dùng lại chính logic reflection.
10. Không có kiểm thử type allowlist rõ ràng.

### 33.2. Thiết kế đề xuất

**Bước 1 — tách API khỏi runtime class:**

```json
{
  "kind": "email",
  "recipient": "user@example.com",
  "subject": "Đơn hàng đã xác nhận"
}
```

**Bước 2 — DTO allowlist:**

```text
"email" -> EmailNotificationDto
"sms"   -> SmsNotificationDto
other   -> 400 unsupported kind
```

**Bước 3 — schema validation:**
- Email và SMS có field riêng.
- Không chấp nhận unknown fields.
- Text, recipient, metadata và collection có limits.
- Duplicate keys bị reject khi có thể.
- Nested values không chứa arbitrary type metadata.

**Bước 4 — authorization:**
- Principal có quyền gửi kênh nào?
- Recipient thuộc scope được phép?
- Có được đính kèm tài liệu/đơn hàng đó?
- Đã thỏa consent/rate/replay/idempotency policy?

**Bước 5 — service dispatch do server kiểm soát:**
- Handler là dependency do server đăng ký, không phải class do JSON chọn.
- Không có network/file side effect trong constructor của DTO.
- Lệnh gửi được gọi sau validation và authorization.
- Logs chỉ ghi metadata an toàn.

**Bước 6 — kiểm thử và vận hành:**
- Positive email/SMS.
- Unknown kind, class-name metadata, nested metadata, duplicate keys.
- Không có mail/SMS gửi khi request bị reject.
- Queue/worker dùng cùng DTO mapping.
- Có thể vô hiệu hóa channel/handler khi rủi ro.
- Thư viện mapper được cập nhật và kiểm tra regression.

### 33.3. Sơ đồ luồng an toàn

```mermaid
flowchart TD
    A["Client gửi JSON"] --> B["Byte/depth limit + JSON parse"]
    B --> C["Explicit discriminator allowlist"]
    C --> D["Typed DTO chỉ chứa dữ liệu"]
    D --> E["Schema + semantic validation"]
    E --> F["Authentication + authorization + quotas"]
    F --> G{"Channel được phép?"}
    G -->|"Không"| H["Reject, audit tối thiểu"]
    G -->|"Có"| I["Server-managed email/SMS service"]
    I --> J["Idempotent job + bounded processing"]
    K["Không dynamic Class.forName / Type.GetType"] --- C
```

### 33.4. Câu hỏi đánh giá tình huống

- Tại sao `kind="email"` là một lựa chọn API hợp lệ nhưng `className="..."` không nên là API public?
- Nếu JSON chứa `@class` nhưng mapper không dùng nó, còn cần phản hồi như thế nào theo schema?
- Một subtype đã allowlist có thể vẫn gây lỗi gì nếu DTO constructor có side effects?
- Tại sao `TypeNameHandling.None` chưa tự giải quyết recipient authorization?
- Với queue worker, vì sao cần cùng chính sách dù producer đã được xác thực?
- Có thể dùng XSS/SQL escaping để chống runtime type resolution không?
- Nếu thêm một subtype mới, test/regression nào cần chạy?
- Nếu xảy ra parse error sau khi gửi email, hệ thống đã sai ở boundary nào?
- Nếu bộ mapper hỗ trợ alias/case-insensitive field matching, cần test gì?
- Vì sao một 400 response không chứng minh chưa có side effects?

## 34. Những anti-pattern cần tránh

| Anti-pattern | Vì sao sai? | Thay thế |
| --- | --- | --- |
| Bật Jackson default typing rộng | Untrusted metadata có thể quyết định class | Explicit DTOs và logical IDs |
| Dùng `LaissezFaireSubTypeValidator` cho input ngoài | Subtype policy quá rộng | Exact allowlist/không dùng class metadata |
| `@JsonTypeInfo(Id.CLASS)` trên public DTO graph | Runtime FQCN thành input contract | `Id.NAME`/explicit switch |
| Json.NET `TypeNameHandling.All` trên request | Type names có thể được resolve | `TypeNameHandling.None` |
| Binder chỉ kiểm tra package prefix | Phạm vi lớp có thể nở theo dependency | Exact type map và data-only DTO |
| Custom converter dùng `Type.GetType` | User string ảnh hưởng runtime type | Fixed discriminator switch |
| JavaScript dynamic require/constructor | Input quyết định code path/class | Static Map of trusted handlers |
| Python dynamic import từ `type` | Input chọn arbitrary class | `Literal` discriminated union |
| Dùng domain entity làm request DTO | Mass assignment và hooks | Dedicated DTO + service |
| Validate sau object side-effectful bind | Hành vi có thể đã xảy ra | Restrict types trước bind; data-only objects |
| Bỏ qua unknown kind rồi fallback | Fail-open | Reject |
| Chấp nhận unknown fields vô hạn | Field escalation/nested metadata | Strict schema |
| Đoạn root an toàn nhưng nested `Object` | Subtype resolution ở field con | Explicit nested DTO schemas |
| Tin dữ liệu DB/queue là trusted | Stored untrusted content | Validate at deserialization sink |
| Dùng tên class làm schema version | Leaks internals, migration khó | Stable logical versioned type ID |
| Coi `@class` tự là RCE | Thiếu bằng chứng mapper/gadget | Review actual resolver and effects |
| Chỉ dựa vào denylist gadget names | Không bao phủ bề mặt classpath | Remove unsafe class-name resolution |
| Chỉ giới hạn body sau parse | RAM đã tiêu tốn | Transport/body bounds trước parse |
| Chỉ kiểm tra JSON schema, không authz | Loại hợp lệ vẫn trái quyền | Principal/action/resource checks |
| Log raw JSON khi lỗi | Lộ PII/secret, log amplification | Minimal structured logs |
| Dựa vào HTTP timeout để ngắt worker | Có thể không hủy parse/job thực | Resource quotas và cancellation thực |

## 35. Checklist code review: JSON type metadata

Khi review một endpoint/worker deserialize JSON, hãy trả lời:

1. **Input source** là HTTP, webhook, queue, cache, DB, upload hay config?
2. **Trust level** và authentication của producer ra sao? Có user-controlled fields không?
3. **JSON parser** có áp body/depth/number/collection limits trước khi cấp phát không?
4. **Deserializer** là Jackson, Json.NET, System.Text.Json, Gson, Fastjson, custom hay framework khác?
5. Có **global default typing** hoặc type-name handling đang bật không?
6. Có annotation/config `@JsonTypeInfo`, `JsonDerivedType` hoặc custom converter liên quan không?
7. **Type IDs** là stable logical names hay runtime class/assembly names?
8. Client có thể điều khiển **subtype resolution** ngoài tập types được duyệt không?
9. **Allowlist** có chính xác và không bị modules/plugins vô tình mở rộng không?
10. Có **nested polymorphic Object/Any/interface fields** không?
11. Có custom **Class.forName**, `Type.GetType`, dynamic import hoặc reflection factory từ JSON không?
12. Những classes được bind có **constructor/setter/hook** mang side effects không?
13. Có DTO dành riêng cho request, không dùng domain/entity/service object không?
14. Unknown type/field có **reject fail-closed** hay fallback?
15. Duplicate keys và mixed-case aliases có thể gây policy disagreement không?
16. Có schema/type/length/cardinality validation cho từng subtype không?
17. Có **authentication, tenant/owner/action/recipient authorization** sau khi bind và trước side effect không?
18. Có kiểm soát mass assignment và forbidden fields như `role`, `isAdmin`, `ownerId` không?
19. Có outbound URL/file/script fields tiếp tục đi vào những sink khác không?
20. Có rate, CPU/RAM, queue retry/idempotency limits không?
21. Có đảm bảo side-effect-free rejection trong unit/integration tests không?
22. Có tests cho unregistered class-name metadata, nested metadata và unknown discriminator không?
23. HTTP mapper và background worker mapper có cùng policy không?
24. Khi nâng dependency có review type registration và gadget surface không?
25. Có loại bỏ fallback unsafe legacy deserialization không?
26. Logs/errors có tránh raw payload, classpath, secret và stack trace không?
27. Có metrics unknown-type rejects, parse latency, queue failures và policy changes không?
28. Có tài liệu **schema versioning** không phụ thuộc runtime class names không?

**Đừng kết luận “safe” chỉ vì JSON hợp lệ và đã pass schema bước đầu.** Cần biết *ai được chọn runtime type*, *class nào được phép khởi tạo*, *khi nào side effect xảy ra* và *quyền gì được dùng*.

## 36. Câu hỏi tự đánh giá

1. JSON specification có định nghĩa field `$type` làm class loader không?
2. `JSON.parse` trong JavaScript có tự tìm class theo `@class` không?
3. Type discriminator theo logical kind khác FQCN ở điểm nào?
4. Vì sao polymorphic deserialization là một tính năng hợp lệ nhưng cần allowlist?
5. Mô hình “fixed type vs class-name metadata” thay đổi security boundary như thế nào?
6. Gadget là gì, và vì sao không phải mọi type metadata đều tạo RCE?
7. Jackson Default Typing khác `@JsonTypeInfo(Id.NAME)` giới hạn ở đâu?
8. Vì sao `LaissezFaireSubTypeValidator` không phù hợp cho untrusted JSON?
9. `PolymorphicTypeValidator` có thay authorization không?
10. Json.NET `TypeNameHandling.None` giúp gì, và chưa tự giải quyết vấn đề gì?
11. System.Text.Json mặc định có giống Json.NET `TypeNameHandling.All` không?
12. Một custom converter dùng `Type.GetType` có thể đưa rủi ro quay lại như thế nào?
13. Tại sao Python discriminated union với `Literal` giúp hạn subtype?
14. Nếu Go dùng `switch` trên `kind`, attacker có chọn arbitrary struct không?
15. Tại sao duplicate `kind` keys có thể gây bất đồng giữa gateway và backend?
16. Vì sao nested `Object` field cần review dù top-level DTO đã an toàn?
17. DTO constructor có side effects gây vấn đề gì nếu validation chạy sau bind?
18. Type ID hợp lệ có cấp quyền gửi email hoặc xem báo cáo của tenant khác không?
19. Type metadata liên quan mass assignment nhưng khác nhau ở điểm nào?
20. Tại sao một lỗi parse 400 không đủ chứng minh không có gadget side effect?
21. Khi migrate legacy FQCN JSON, tại sao nên dùng mapping tường minh?
22. Vì sao input đã nằm trong database hoặc queue vẫn có thể không đáng tin?
23. Giới hạn request body sau khi buffer toàn bộ có bảo vệ memory tốt không?
24. Nếu một thư viện đổi mapper defaults khi nâng cấp, những tests nào cần chạy?
25. Để chặn arbitrary class selection, regex blacklist class names có đủ không?
26. Nếu business handler nhận URL từ DTO, còn phải kiểm soát rủi ro nào?
27. Có thể dùng SQL parameterization hoặc HTML escaping để ngăn type resolution không?
28. Trong code review, đâu là bằng chứng mạnh cho biết **unknown type không được instantiate**?

## 37. Tổng kết

**JSON type metadata** là thông tin một ứng dụng hoặc serializer có thể dùng để phân biệt các loại dữ liệu và thực hiện **polymorphic deserialization**. **JSON thuần không tự khởi tạo class**, nhưng một object binder được cấu hình quá rộng có thể chuyển chuỗi từ client thành **quyền lựa chọn runtime type**. Khi runtime classes, converters hoặc hooks có side effects, ranh giới đó có thể tạo ra unsafe deserialization với hậu quả phụ thuộc cấu hình và môi trường.

Biện pháp cốt lõi là **không cho input không tin cậy chọn class/assembly name tùy ý**. Với public APIs và worker xử lý dữ liệu ngoài, ưu tiên **logical discriminator được allowlist, data-only DTOs, strict schema, reject unknown kinds/fields và tách business handlers ra khỏi deserialization**. Review rõ Jackson default typing/`@JsonTypeInfo`, Json.NET `TypeNameHandling`, System.Text.Json converters và các factory dùng reflection. Cần test cả nested object graphs và các đường queue/cache/legacy migration.

Và cũng như những chủ đề injection khác trong module, **deserialization safety không thay thế authorization, resource limits, output encoding và secret hygiene**. Một `kind` hợp lệ vẫn có thể yêu cầu hành động không được phép, còn một object được bind đúng kiểu vẫn có thể chứa dữ liệu nguy hiểm cho SQL, shell, URL, HTML hay prompt sink ở bước sau.

Câu hỏi quan trọng nhất khi review: **“Khi JSON khai báo một loại dữ liệu, nó chỉ chọn một *biến thể DTO đã được server công bố* hay đang có quyền khiến runtime *tìm và khởi tạo lớp do người gửi chỉ định* — và chúng ta đã chứng minh class ngoài allowlist không thể được tạo hoặc tạo side effect hay chưa?”**
