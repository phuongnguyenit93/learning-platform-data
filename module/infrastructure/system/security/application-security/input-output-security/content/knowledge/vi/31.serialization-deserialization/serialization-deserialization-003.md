# Allowlist type và class khi bắt buộc hỗ trợ object

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **Serialization và deserialization**. Nội dung tập trung vào việc giới hạn kiểu dữ liệu và class mà một bộ deserializer được phép tạo khi hệ thống bắt buộc phải nhận object có cấu trúc đa hình. Object serialization có thể mang metadata chỉ định type cụ thể; nếu ứng dụng tin metadata đó và cho phép khởi tạo class tùy ý, dữ liệu không tin cậy có thể kích hoạt constructor, setter, callback hoặc gadget chain trong thư viện đang có mặt trên classpath.

Giải pháp ưu tiên là trao đổi dữ liệu thuần theo schema cố định, không để payload quyết định class cần khởi tạo. Nếu tính năng thực sự cần polymorphism, hãy dùng discriminator do ứng dụng định nghĩa và ánh xạ qua allowlist chính xác tới các DTO đã biết. Giới hạn object graph, độ sâu, số phần tử và kích thước; kiểm tra dữ liệu sau khi parse; không cho phép type name, package hoặc assembly tùy ý từ payload.

## 1. Vì sao type metadata làm tăng rủi ro?

Một định dạng dữ liệu có thể chứa type discriminator, class name hoặc metadata tương đương để deserializer biết cần tạo object nào. Điều này hữu ích cho hệ thống cần hỗ trợ nhiều biến thể của một hợp đồng, nhưng cũng mở ra một quyết định nhạy cảm: payload có thể tác động tới kiểu object được khởi tạo.

Ví dụ khái niệm:

~~~json
{
  "$type": "Some.Namespace.SpecialHandler, Some.Library",
  "name": "example",
  "enabled": true
}
~~~

Nếu framework diễn giải `$type` thành tên class và khởi tạo trực tiếp, người gửi có thể thử yêu cầu một kiểu không thuộc mô hình nghiệp vụ dự kiến. Một số class có hành vi trong constructor, setter, property getter, callback hoặc khi object graph được hoàn thiện. Một số thư viện còn có thể tạo chuỗi đối tượng (gadget chain) mà hành vi nguy hiểm xảy ra trong quá trình deserialize.

Rủi ro không chỉ nằm ở class do ứng dụng viết. Thư viện bên thứ ba có thể chứa class có hành vi phụ khi được tạo hoặc khi thuộc tính được gán. Nếu ứng dụng cho phép type metadata tùy ý, toàn bộ tập class có thể nạp vào runtime trở thành bề mặt tấn công tiềm năng.

Các hậu quả có thể gồm:

- Thực thi hành vi ngoài dự kiến trong tiến trình ứng dụng.
- Đọc/ghi file hoặc truy cập tài nguyên mà tiến trình có quyền sử dụng.
- Gọi network, khởi chạy process hoặc kích hoạt callback ngoài ý muốn.
- Gây tiêu thụ CPU, RAM hoặc tạo object graph quá lớn.
- Ghi đè thuộc tính, thay đổi trạng thái hoặc bỏ qua invariant của domain object.
- Làm sai dữ liệu được ghi vào database hoặc dùng trong authorization.

Không phải mọi deserializer đều có cùng cơ chế và mức rủi ro. Cần kiểm tra chính xác framework, phiên bản, cấu hình polymorphism và các type có thể được khởi tạo.

## 2. Ưu tiên schema dữ liệu cố định thay vì object graph tùy ý

Nếu API chỉ cần trao đổi dữ liệu, hãy dùng DTO hoặc record thuần có field đã định nghĩa. Tránh serialize trực tiếp domain object, service, repository, file handle, stream, exception hoặc object runtime phức tạp.

Một DTO phù hợp thường có:

- Field dữ liệu đơn giản: string, boolean, integer, decimal, date hoặc danh sách DTO.
- Không có constructor side effect.
- Không tự mở file, gọi network, truy vấn database hoặc thực thi command.
- Không chứa service reference, delegate, callback hay runtime type.
- Không cho client điều khiển tên class hoặc assembly.
- Có schema/version rõ ràng và giới hạn độ sâu, kích thước.

Ví dụ schema dữ liệu:

~~~json
{
  "version": 1,
  "kind": "email-notice",
  "recipient": "user@example.test",
  "subject": "Thông báo",
  "body": "Nội dung thông báo"
}
~~~

Trường `kind` là discriminator nghiệp vụ do API định nghĩa. Ứng dụng tự ánh xạ `email-notice` tới DTO cụ thể; payload không được cung cấp tên class hay đường dẫn package. Cách này giữ quyền chọn kiểu ở phía server.

Không serialize toàn bộ entity ORM để gửi qua API. Entity có thể chứa lazy proxy, navigation property, reference vòng, field nội bộ hoặc dữ liệu không thuộc hợp đồng công khai. Tạo DTO chuyên biệt giúp kiểm soát cả type lẫn field được phép trao đổi.

## 3. Allowlist phải là danh sách type chính xác

Allowlist type/class là tập các kiểu cụ thể mà ứng dụng chủ động cho phép deserializer tạo. Danh sách nên nhỏ, ổn định và gắn với một use case cụ thể.

Một allowlist tốt có các đặc điểm:

- Liệt kê exact type hoặc discriminator đã định nghĩa; không cho phép wildcard.
- Chỉ gồm DTO cần thiết cho giao thức hiện tại.
- Không cho phép package/namespace rộng chỉ vì tiện cấu hình.
- Không cho phép mọi subclass của một base class nếu chưa rà soát từng subclass.
- Không cho phép type đến từ assembly/plugin tùy ý.
- Có owner và quy trình review khi thêm type mới.
- Được kiểm thử để mọi type ngoài danh sách đều bị từ chối.

Ví dụ mapping discriminator:

~~~ts
type Notice =
  | { kind: "email"; recipient: string; subject: string; body: string }
  | { kind: "sms"; phone: string; text: string };

function parseNotice(input: unknown): Notice {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    throw new Error("INVALID_NOTICE");
  }

  const value = input as Record<string, unknown>;

  switch (value.kind) {
    case "email":
      return validateEmailNotice(value);
    case "sms":
      return validateSmsNotice(value);
    default:
      throw new Error("UNSUPPORTED_NOTICE_KIND");
  }
}
~~~

Trong ví dụ, `kind` không được biến thành tên class. Mỗi nhánh tạo object theo cấu trúc đã biết và xác thực field riêng. Nếu cần object đa hình trong runtime, mapping vẫn nên do server quản lý.

Không dùng logic kiểu `Class.forName(payload.type)`, `Type.GetType(payload.type)`, import module theo tên từ payload hoặc `eval` để chọn class. Những cách này trao quyền quyết định kiểu cho người gửi.

## 4. Không dùng allowlist namespace hoặc package quá rộng

Allowlist một namespace lớn có thể vô tình cho phép class mới được thêm sau này mà không qua security review. Điều tương tự xảy ra khi cấu hình "mọi type trong assembly này", "mọi subclass của BaseMessage" hoặc "mọi class có attribute Serializable".

Hãy cân nhắc:

- Một thư viện mới thêm class gadget vào namespace đã được tin cậy.
- Một subclass mới được đăng ký tự động qua dependency injection hoặc plugin discovery.
- Một class vốn chỉ dùng nội bộ lại được framework tìm thấy trong quá trình deserialize.
- Một bản nâng cấp dependency thay đổi hành vi constructor hoặc setter.
- Một type được thêm cho tính năng khác nhưng vô tình nằm trong vùng allowlist cũ.

Allowlist chính xác giúp thay đổi class graph trở thành thay đổi có chủ đích. Khi thêm type, review cả code của type, dependency của nó, callback, setter, property, serialization hook và hành vi khi được tạo từ dữ liệu không tin cậy.

Không xem namespace của công ty hoặc assembly đã ký là bằng chứng type an toàn. Nguồn gốc code và hành vi của class là hai câu hỏi khác nhau.

## 5. Chỉ cho phép DTO dữ liệu, không cho phép object có hành vi

Type được allowlist vẫn có thể nguy hiểm nếu class có side effect hoặc quyền hạn quá rộng. Allowlist là lớp kiểm soát type selection, không phải chứng nhận mọi class được phép đều an toàn.

Ưu tiên DTO:

~~~csharp
public sealed class EmailNoticeDto
{
    public string? Recipient { get; init; }
    public string? Subject { get; init; }
    public string? Body { get; init; }
}
~~~

Không dùng một object mang hành vi như:

~~~csharp
public class ReportJob
{
    public string OutputPath { get; set; } = "";

    public void Execute()
    {
        // Mở file, truy cập database hoặc khởi chạy tiến trình.
    }
}
~~~

Nếu deserializer tạo trực tiếp object có hành vi từ input, các field do người gửi điều khiển có thể ảnh hưởng hành động sau đó. Thay vào đó, deserialize vào DTO thuần, validate, rồi gọi service bằng một lệnh nghiệp vụ được xây dựng từ các field đã được kiểm tra.

Không gọi method, event handler, callback hoặc service operation chỉ vì object vừa deserialize. Việc chuyển từ DTO sang domain command phải là bước rõ ràng sau authorization và validation.

## 6. Ràng buộc polymorphism bằng discriminator nghiệp vụ

Nếu hợp đồng cần nhiều loại object, dùng một discriminator có giá trị hữu hạn, ví dụ `kind`, `eventType` hoặc `messageType`. Mỗi giá trị ánh xạ tới một DTO đã biết.

Ví dụ:

| Discriminator | DTO được phép | Trường bắt buộc |
|---|---|---|
| `email` | `EmailNoticeDto` | recipient, subject, body |
| `sms` | `SmsNoticeDto` | phone, text |
| `push` | `PushNoticeDto` | deviceId, title, message |

Quy tắc:

1. Discriminator phải là string/enum trong tập allowlist.
2. Type không biết phải bị từ chối; không fallback sang type tổng quát có quyền rộng.
3. Mỗi DTO có schema và giới hạn field riêng.
4. Field không được phép cần bị từ chối hoặc bỏ qua theo contract rõ ràng.
5. Không dùng discriminator để chọn assembly, module, namespace hay arbitrary type.
6. Version của schema được xử lý riêng, không suy diễn type từ version.

Không cho client gửi tên type runtime rồi kiểm tra nó có "kết thúc bằng Dto" hoặc thuộc một namespace. Kiểm tra chuỗi như vậy không chứng minh class cụ thể an toàn.

## 7. Java native serialization: lọc class và object graph

Java native serialization có thể tái tạo object graph từ byte stream. Với dữ liệu không tin cậy, tránh dùng native serialization nếu có thể chuyển sang JSON/schema hoặc định dạng data-only. Nếu hệ thống cũ bắt buộc hỗ trợ, cần lọc class và giới hạn graph trước khi chấp nhận object.

`ObjectInputFilter` cho phép áp dụng policy khi đọc object graph. Policy nên:

- Chỉ cho phép exact class cần thiết và kiểu nền tảng tối thiểu.
- Từ chối class không nằm trong danh sách.
- Giới hạn depth, số reference, kích thước stream và độ dài array.
- Kiểm tra cả array component type.
- Không dựa vào tên package rộng nếu có thể liệt kê exact class.
- Áp dụng filter cho mọi đường đọc, không chỉ một endpoint.

Ví dụ minh họa filter allowlist theo class:

~~~java
ObjectInputFilter filter = info -> {
    if (info.depth() > 12) return ObjectInputFilter.Status.REJECTED;
    if (info.references() > 2000) return ObjectInputFilter.Status.REJECTED;
    if (info.streamBytes() > 1_000_000) return ObjectInputFilter.Status.REJECTED;
    if (info.arrayLength() >= 0 && info.arrayLength() > 10_000) {
        return ObjectInputFilter.Status.REJECTED;
    }

    Class<?> type = info.serialClass();
    if (type == null) return ObjectInputFilter.Status.UNDECIDED;

    if (type == NoticeEnvelope.class
            || type == EmailNoticeData.class
            || type == String.class
            || type == Integer.class) {
        return ObjectInputFilter.Status.ALLOWED;
    }

    return ObjectInputFilter.Status.REJECTED;
};
~~~

Đây là ví dụ chính sách cần điều chỉnh theo graph thực tế. Một object graph có thể cần các kiểu collection/array cụ thể; chỉ thêm kiểu sau khi rà soát. Trạng thái `UNDECIDED` không nên được hiểu là allow vô điều kiện; cách kết hợp filter toàn cục và filter theo stream cần được kiểm tra theo phiên bản JDK.

Không dùng `ObjectInputStream` trên byte stream do client kiểm soát nếu có lựa chọn khác. Nếu buộc phải giữ tương thích, filter phải được cài trước khi `readObject`, và sau đó vẫn validate DTO, authorization và invariant nghiệp vụ.

## 8. .NET: tránh BinaryFormatter và kiểm soát polymorphic type

`BinaryFormatter` không an toàn cho dữ liệu không tin cậy và đã bị đánh dấu obsolete trong các nền tảng .NET hiện đại. Không bật lại hoặc tìm cách lách cảnh báo để xử lý payload từ client. Thay bằng định dạng dữ liệu có schema như JSON, protobuf hoặc một contract serialization an toàn hơn.

Với `System.Text.Json`, polymorphism nên khai báo các derived type được phép ngay trong model hoặc cấu hình rõ ràng. Ví dụ:

~~~csharp
[JsonPolymorphic(TypeDiscriminatorPropertyName = "kind")]
[JsonDerivedType(typeof(EmailNoticeDto), "email")]
[JsonDerivedType(typeof(SmsNoticeDto), "sms")]
public abstract class NoticeDto
{
}
~~~

Discriminator `email` và `sms` ánh xạ tới hai kiểu cụ thể. Không bật cơ chế nhận arbitrary CLR type name từ payload. Kiểm tra hành vi unknown discriminator theo phiên bản/configuration; mặc định an toàn là từ chối payload có type không được hỗ trợ.

Với thư viện khác, cần kiểm tra tính năng tương đương. Ví dụ Newtonsoft.Json có `TypeNameHandling`; không bật xử lý type metadata rộng cho dữ liệu không tin cậy. Nếu thật sự cần type metadata, dùng `ISerializationBinder` allowlist exact type và không cho phép resolve tùy ý theo assembly-qualified name. Dù dùng binder, vẫn cần DTO, validation và giới hạn tài nguyên.

## 9. Python và PHP: không biến payload thành object tùy ý

Python `pickle` có thể thực thi hành vi trong quá trình unpickle. Không unpickle dữ liệu do client hoặc nguồn không tin cậy gửi, kể cả khi payload được ký bởi một hệ thống không được xác thực đúng cách. HMAC chỉ hữu ích khi khóa được bảo vệ và xác minh trước khi unpickle; thiết kế vẫn cần xem xét replay, key rotation và nguồn phát hành. Với API, ưu tiên JSON và schema validation.

YAML cũng có các loader khác nhau. Dùng safe loader chỉ tạo các kiểu dữ liệu cơ bản mà thư viện cho phép; không dùng unsafe loader có thể khởi tạo object hoặc gọi constructor tùy ý cho nội dung không tin cậy. Sau parse, validate schema và giới hạn depth/size.

PHP `unserialize` có thể kích hoạt magic methods như `__wakeup` hoặc `__destruct` khi object được tái tạo hoặc giải phóng. Không dùng nó cho dữ liệu từ client. Nếu hệ thống legacy buộc phải dùng, tham số `allowed_classes` phải giới hạn exact class cần thiết; từ chối class khác và rà soát magic methods, autoloading cùng dependency. Cách tốt hơn vẫn là chuyển sang JSON hoặc format có schema.

Không cho phép class chỉ vì nó được khai báo trong ứng dụng. Một class có thể thực hiện I/O, gọi method hoặc chứa magic method ngoài dự kiến.

## 10. JSON polymorphism: discriminator không phải class name

JSON tự thân chỉ mô tả object, array và primitive. Polymorphism thường được framework bổ sung bằng discriminator. Hãy giữ discriminator trong miền nghiệp vụ, không dùng runtime type name.

Ví dụ payload hợp lệ:

~~~json
{
  "schemaVersion": 1,
  "kind": "sms",
  "phone": "+84000000000",
  "text": "Thông báo"
}
~~~

Server ánh xạ `kind = sms` tới DTO SMS. Nếu nhận `kind = admin-command`, `kind` không biết hoặc field type metadata không nằm trong schema, từ chối request. Không tìm class bằng reflection theo giá trị `kind`.

Không cho phép một DTO có field `type`, `class`, `assembly`, `module` hoặc `constructor` để điều khiển runtime trừ khi đó là dữ liệu nghiệp vụ vô hại và được kiểm soát rõ. Tên field giống metadata không nhất thiết nguy hiểm, nhưng không nên để nó được framework hiểu như type instruction.

## 11. Allowlist không thay thế validation field

Sau khi type được chọn, từng field vẫn là input không tin cậy. Một object thuộc class được allowlist có thể chứa:

- String vượt độ dài hoặc có encoding bất thường.
- Số âm, overflow hoặc giá trị ngoài range.
- Enum không hỗ trợ.
- ID của tenant hoặc user khác.
- Path, URL hoặc command parameter không hợp lệ.
- Collection quá lớn hoặc nested object quá sâu.
- Field không tương thích với schema version.

Validate sau deserialize theo schema và quy tắc nghiệp vụ. Với field quan trọng, kiểm tra kiểu chặt và tạo object chuẩn mới thay vì giữ nguyên object graph từ parser.

Ví dụ:

~~~ts
function validateEmailNotice(value: Record<string, unknown>) {
  if (typeof value.recipient !== "string" || value.recipient.length > 254) {
    throw new Error("INVALID_RECIPIENT");
  }
  if (typeof value.subject !== "string" || value.subject.length > 160) {
    throw new Error("INVALID_SUBJECT");
  }
  if (typeof value.body !== "string" || value.body.length > 8000) {
    throw new Error("INVALID_BODY");
  }

  return {
    kind: "email" as const,
    recipient: validateEmailAddress(value.recipient),
    subject: value.subject,
    body: value.body
  };
}
~~~

Ví dụ chỉ minh họa validation shape và length; `validateEmailAddress` phải theo quy tắc sản phẩm. Nếu DTO chứa `tenantId`, `ownerId` hoặc `role`, không tin các giá trị này để quyết định quyền. Server phải lấy identity từ phiên đã xác thực và kiểm tra authorization độc lập.

## 12. Giới hạn kích thước và độ phức tạp object graph

Một payload chỉ gồm các class được allowlist vẫn có thể gây denial of service. Nested collection, reference vòng, string lớn hoặc array rất dài có thể tiêu thụ RAM/CPU trong parse, allocation và validation.

Áp dụng nhiều lớp giới hạn:

- Giới hạn byte của request trước khi deserialize.
- Giới hạn depth và số object/reference.
- Giới hạn array length, collection item count và string length.
- Giới hạn tổng field/object và kích thước JSON.
- Timeout cho parse và validation nếu runtime hỗ trợ.
- Giới hạn số tác vụ deserialize đồng thời.
- Dùng streaming parser khi phù hợp để tránh giữ toàn bộ payload trong RAM.
- Từ chối cấu trúc vòng nếu schema chỉ cho phép cây dữ liệu.

Không chỉ kiểm tra kích thước sau khi object graph đã được tạo. Khi đó tài nguyên có thể đã bị tiêu thụ. Ưu tiên parser/filter có khả năng enforce giới hạn trong lúc đọc.

## 13. Schema versioning và tương thích ngược

Khi payload cần sống qua nhiều phiên bản ứng dụng, version schema phải là dữ liệu rõ ràng. Không dùng assembly version hoặc tên class runtime làm phiên bản hợp đồng.

Ví dụ:

~~~json
{
  "schemaVersion": 2,
  "kind": "email",
  "recipient": "user@example.test",
  "subject": "Hello",
  "body": "Message"
}
~~~

Quy tắc versioning:

- Mỗi version có schema cụ thể và danh sách type/discriminator được phép.
- Không tự động chấp nhận field mới chỉ vì deserializer bỏ qua unknown property.
- Quy định rõ unknown field bị từ chối hay bỏ qua; với trường bảo mật nên ưu tiên từ chối.
- Migration từ version cũ phải là code có kiểm soát, không gọi type cũ tùy ý.
- Không downgrade payload không tương thích thành type mặc định có quyền rộng.
- Ghi metric về version không còn hỗ trợ để có kế hoạch loại bỏ.

Nếu cùng một discriminator thay đổi ý nghĩa giữa các version, tách mapping theo version. Tránh deserialize vào class hiện tại rồi giả định payload cũ vẫn có semantics giống trước.

## 14. Chữ ký, nguồn gửi và tính toàn vẹn

Chữ ký số hoặc HMAC có thể giúp xác minh nguồn phát hành và phát hiện payload bị sửa. Tuy nhiên, chữ ký không biến một deserializer nguy hiểm thành an toàn.

Nếu dùng signed payload:

1. Xác minh chữ ký/MAC trên bytes hoặc canonical representation trước khi deserialize.
2. Chọn thuật toán và key từ cấu hình tin cậy, không từ metadata tùy ý trong payload.
3. Quản lý key rotation, expiration và replay protection.
4. Giới hạn kích thước và số lần xử lý trước khi parse.
5. Vẫn dùng allowlist type, parser an toàn và schema validation.

Không xác minh chữ ký bằng cách deserialize trước rồi đọc field signature từ object, vì code deserialization có thể đã chạy. Cũng không tin một payload chỉ vì nó đến từ queue hoặc cache nội bộ; dữ liệu có thể đã bị ghi bởi producer khác hoặc bị sửa ở storage.

## 15. Không để type selection trở thành authorization

Allowlist chỉ xác định kiểu object được phép tạo. Nó không xác nhận người gửi có quyền dùng chức năng mà object đại diện.

Ví dụ, `kind = refund-request` có thể là một DTO hợp lệ, nhưng người dùng hiện tại chưa chắc được hoàn tiền. Sau khi deserialize và validate, service phải:

- Xác thực identity từ session/token đã kiểm tra.
- Kiểm tra quyền trên resource và tenant.
- Kiểm tra trạng thái hiện tại và business invariant.
- Áp dụng CSRF hoặc request integrity control khi phù hợp.
- Ghi audit cho hành động nhạy cảm.

Không cho client gửi object `AdminCommand`, `RoleChange` hoặc `FileAccessGrant` rồi coi class đã nằm trong allowlist là đủ. Nếu thao tác đặc quyền cần thiết, tạo command nội bộ sau khi authorization thành công.

## 16. Cấu hình và rà soát dependency

Rủi ro deserialization phụ thuộc phiên bản runtime, framework, serializer và dependency graph. Cần duy trì inventory:

- Serializer và phiên bản.
- Tính năng polymorphism/type metadata đang bật.
- Các type được allowlist và lý do cần thiết.
- Dependency có class được deserialize.
- Filter/limit đang áp dụng.
- Nơi nhận payload: HTTP, queue, cache, file, database hoặc inter-service.
- Chủ sở hữu và thời điểm review gần nhất.

Khi nâng dependency, rà soát thay đổi ở constructor, setter, serialization hook, type resolver và default behavior. Không để plugin scan tự đăng ký mọi class vào deserializer. Bật cảnh báo static analysis hoặc code review rule cho các API nguy hiểm như Java `ObjectInputStream`, .NET `BinaryFormatter`, Python `pickle.loads`, PHP `unserialize` và unsafe YAML loader.

## 17. Kiểm thử allowlist type/class

Bộ test cần chứng minh type hợp lệ được chấp nhận và mọi type ngoài policy bị từ chối trước khi hành vi không mong muốn xảy ra.

| Test | Input | Kết quả mong đợi |
|---|---|---|
| Type được phép | Discriminator `email` đã đăng ký | Tạo đúng EmailNotice DTO và validate field. |
| Type không biết | Discriminator lạ | Từ chối với lỗi schema ổn định. |
| Runtime class name | Payload chứa tên class/assembly tùy ý | Không resolve hoặc instantiate type từ payload. |
| Subclass ngoài danh sách | Class mới kế thừa base DTO | Bị từ chối nếu chưa được đăng ký exact. |
| Field thừa | Field điều khiển nội bộ không thuộc schema | Từ chối hoặc xử lý theo contract rõ ràng. |
| Object graph sâu | Nested object vượt depth | Parser/filter từ chối trong lúc đọc. |
| Collection lớn | Array/reference vượt giới hạn | Từ chối trước khi tiêu thụ quá quota. |
| Class có side effect | DTO thử nghiệm có constructor/callback | Không được gọi nếu type không nằm trong danh sách; DTO hợp lệ không có side effect. |
| Schema cũ | Version còn được hỗ trợ | Chạy migration đã định nghĩa rồi validate. |
| Schema mới | Version chưa hỗ trợ | Từ chối rõ ràng, không fallback nguy hiểm. |
| Payload bị sửa | HMAC/signature không hợp lệ | Từ chối trước deserialize nếu giao thức dùng chữ ký. |

Dùng test fixture an toàn, không đưa gadget payload nguy hiểm vào môi trường production. Kiểm tra cả đường HTTP, queue consumer, background job và file import; cùng một serializer có thể được gọi từ nhiều entry point.

## 18. Sai lầm thường gặp

- **Cho phép mọi class trong một package:** dependency mới có thể mở rộng allowlist ngoài ý muốn.
- **Dùng tên class từ payload với reflection:** cho người gửi quyền chọn type runtime.
- **Cho phép mọi subclass của base class:** subclass có thể chứa hành vi hoặc field ngoài dự kiến.
- **Tin rằng DTO allowlist là đủ:** field vẫn cần validation và authorization.
- **Dùng class domain/service để deserialize:** object có thể có side effect hoặc quyền truy cập quá rộng.
- **Bật type metadata mặc định:** payload có thể chọn type mà API không định hỗ trợ.
- **Chỉ validate sau khi deserialize:** gadget/constructor có thể đã chạy trước validation.
- **Chỉ giới hạn kích thước sau parse:** object graph đã tiêu thụ tài nguyên.
- **Dùng chữ ký như biện pháp thay thế allowlist:** payload được ký vẫn có thể nguy hiểm nếu producer hoặc key bị lạm dụng.
- **Cho plugin tự đăng ký type:** làm mất kiểm soát thay đổi class graph.
- **Bỏ qua unknown discriminator:** có thể tạo fallback semantics không an toàn.
- **Không rà soát dependency khi nâng phiên bản:** hành vi deserialize có thể thay đổi.

## 19. Checklist triển khai

- [ ] Ưu tiên format data-only và schema cố định thay cho native object deserialization.
- [ ] Nếu cần polymorphism, dùng discriminator nghiệp vụ có tập giá trị hữu hạn.
- [ ] Ánh xạ discriminator tới exact DTO/class do server quản lý.
- [ ] Không resolve class, package, module hoặc assembly từ raw payload.
- [ ] Không allowlist namespace/package rộng hoặc mọi subclass.
- [ ] DTO không có constructor, setter, callback hoặc hook tạo side effect.
- [ ] Không deserialize trực tiếp domain entity, service, repository, stream hoặc exception.
- [ ] Cấu hình type filter/binder trước khi object graph được tạo.
- [ ] Từ chối type/discriminator không biết; không fallback sang type có quyền rộng.
- [ ] Validate field, schema version, miền giá trị và authorization sau parse.
- [ ] Giới hạn request bytes, depth, references, array/collection length và string length trong lúc đọc.
- [ ] Chỉ xử lý signed payload sau khi xác minh chữ ký/MAC trước deserialize.
- [ ] Kiểm tra mọi entry point: HTTP, queue, cache, file import và inter-service.
- [ ] Rà soát dependency, serializer config và type graph khi nâng phiên bản.
- [ ] Có test type ngoài allowlist, subclass, side effect, graph limits và schema version.

## 20. Kết luận

Khi bắt buộc hỗ trợ object polymorphic, quyền chọn kiểu phải nằm ở ứng dụng. Dùng discriminator nghiệp vụ và allowlist exact type/class đã được review; không resolve tên class hoặc package từ payload. Chỉ deserialize DTO thuần, không có side effect, rồi validate schema, field, quyền và invariant trước khi thực hiện hành động. Cấu hình filter/binder để từ chối type ngoài danh sách và giới hạn object graph ngay trong lúc đọc. Chữ ký, schema version và parameter limits là lớp bổ sung; chúng không thay thế allowlist và thiết kế data-only.
