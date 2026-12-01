# Deserialization injection: không để dữ liệu serialized quyết định đối tượng và hành vi thực thi

## 1. Deserialization injection là gì?

**Serialization** chuyển dữ liệu hoặc trạng thái đối tượng thành biểu diễn có thể lưu trữ và truyền tải, chẳng hạn JSON, XML, YAML hoặc định dạng object nhị phân. **Deserialization** thực hiện chiều ngược lại: đọc biểu diễn đó và tạo ra dữ liệu/đối tượng mà ứng dụng sử dụng.

**Deserialization injection** xuất hiện khi nguồn không tin cậy có thể tác động đến **cú pháp điều khiển việc tạo đối tượng**, ví dụ chỉ định kiểu runtime, cấu trúc object graph, tham chiếu, thuộc tính đặc biệt hoặc cơ chế khôi phục đối tượng; rồi thư viện deserializer thực hiện hành vi ngoài mục đích chỉ nhận dữ liệu. Ở các định dạng object-native nguy hiểm, tác động có thể xảy ra **ngay trong lúc deserialize**, trước khi code nghiệp vụ kịp kiểm tra kết quả.

Ví dụ: một dịch vụ chỉ cần nhận yêu cầu tạo báo cáo gồm `reportId` và `format`, nhưng lại nhận một chuỗi nhị phân do client kiểm soát rồi gọi API dựng lại **đối tượng runtime bất kỳ**. Khi đó client không còn chỉ chọn giá trị của báo cáo; nó có thể ảnh hưởng đến loại đối tượng và các phương thức mà runtime gọi trong quá trình dựng lại.

Bài **“Deserialization injection”** thuộc chương **Deserialization** của mô-đun **Injection Prevention**. Bài kết nối với nguyên tắc phòng vệ chung của SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection: **dữ liệu không tin cậy không được tự biến thành chỉ dẫn có quyền lực**. Ở đây ranh giới cần bảo vệ là **bytes → parser/object constructor → object graph → phương thức/hành vi**, không chỉ là ký tự đặc biệt trong một chuỗi.

### Mục tiêu học tập

Sau bài này, người đọc có thể:

1. Phân biệt định dạng dữ liệu thuần với định dạng có khả năng tạo **đối tượng runtime** và gọi hook.
2. Hiểu khái niệm **gadget chain**, type metadata, polymorphic deserialization và callback khi khôi phục trạng thái.
3. Nhận diện những API nguy hiểm khi xử lý dữ liệu không tin cậy: Java native serialization, Python `pickle`, PHP `unserialize`, .NET `BinaryFormatter` và cấu hình polymorphic/type binding thiếu kiểm soát.
4. Thiết kế API nhận **DTO/schema cố định**, không nhận arbitrary object graph.
5. Dùng allowlist kiểu và resource filters như **lớp bổ sung** trong hệ thống legacy, không coi chúng là bảo đảm tuyệt đối.
6. Phân biệt deserialization injection, mass assignment, prototype pollution, business authorization và DoS.
7. Kiểm thử các trường type confusion, unknown fields, object nesting, duplicate keys, polymorphic type và dependency changes.
8. Lập kế hoạch thay thế những định dạng serialization không phù hợp tại ranh giới không tin cậy.

## 2. Serialization là dữ liệu; deserialization có thể là hành vi

Một chuỗi JSON giản đơn:

```json
{
  "reportId": "rpt_42",
  "format": "pdf"
}
```

có thể được đọc thành một cấu trúc dữ liệu rồi kiểm tra field. **JSON.parse** hoặc parser JSON cơ bản không tự thực thi JavaScript chỉ vì một field chứa đoạn text trông giống mã. Nhưng điều đó **không có nghĩa** mọi thao tác sau parsing đều an toàn: ứng dụng có thể dùng field `type` để chọn lớp nguy hiểm, dùng `filePath` để mở file tùy ý hoặc trộn object vào trạng thái đặc quyền.

Một object serializer phong phú hơn có thể encode:

- Tên lớp/runtime type và thông tin assembly/module.
- Graph gồm nhiều đối tượng liên kết, tham chiếu và vòng lặp.
- Các member không được công khai qua API nghiệp vụ.
- Kiểu collection, generic hoặc proxy.
- Đối tượng có hook khôi phục trạng thái, constructor đặc biệt hoặc callback được runtime gọi.
- Dữ liệu phục vụ custom converter hay reflection.

Một deserializer tạo object với hành vi từ những tín hiệu này không còn giống thao tác parse JSON thuần.

### Bảng so sánh để chọn định dạng

| Định dạng/API | Đặc điểm | Ranh giới quan trọng |
| --- | --- | --- |
| JSON parser thành primitive/object dữ liệu | Tạo string, number, boolean, array, object | Schema, kích thước, type, duplicate keys, authorization và bước xử lý sau |
| JSON bind vào DTO cố định | Tạo một kiểu do ứng dụng chỉ định | Trường cho phép, converter, constructor, validation, polymorphism |
| JSON polymorphic với type metadata | Dữ liệu có thể ảnh hưởng kiểu cụ thể được khởi tạo | Chỉ cho phép tập subtype được định nghĩa trước |
| Java `ObjectInputStream` | Java native serialized object graph | Type graph, deserialization hooks, filters và gadget dependencies |
| Python `pickle` | Khôi phục Python objects theo pickle protocol | Có khả năng thực thi hành vi trong unpickling; không dành cho input không tin cậy |
| PHP `unserialize` | Phục hồi giá trị và objects PHP | Magic methods, class loading và object injection |
| .NET `BinaryFormatter` | Legacy binary object deserialization | API không an toàn với dữ liệu ngoài; cần di chuyển khỏi nó |
| YAML loader có khả năng tạo object | Một số tag/type constructors có semantics riêng | Chọn safe loader, kiểm soát tag, aliases, limits |
| XML deserializer/binder | Có thể tạo object từ XML, hoặc tải external resource tùy stack | Parser XML/XXE và object type-binding là hai biên riêng |

**Đừng kết luận “JSON luôn an toàn”** hoặc “mọi JSON deserialization đều thực thi mã”. Mức nguy hiểm phụ thuộc **thư viện, cấu hình, custom converters, classpath và việc ứng dụng dùng kết quả**.

## 3. Threat model: nguồn input và đối tượng được tạo

```mermaid
flowchart TD
    A["HTTP / queue / cache / database / file upload"] --> B{"Deserialization có schema cố định?"}
    B -->|"Không, kiểu/hook từ payload"| C["Type resolver / object graph / hooks"]
    C --> D["Gadget, side effect, DoS, type confusion"]
    B -->|"Có"| E["Bounded data parser"]
    E --> F["DTO có fields và kiểu cố định"]
    F --> G["Validate ngữ nghĩa và authorization"]
    G --> H["Service layer thực hiện hành động được phép"]
    A --> I["Giới hạn bytes, depth, thời gian"]
    I --> E
```

Nguồn ít tin cậy bao gồm:

- HTTP body, cookie, query param, mobile/web clients và webhook.
- Queue message do service khác hoặc tenant khác gửi.
- Session state lưu client-side và sau đó được phục hồi.
- File archive, document, backup hoặc cache được chia sẻ.
- Dữ liệu trong database do user từng tạo (**second-order deserialization**).
- Message từ plugin, extension, hệ thống tích hợp và output của LLM.
- Một “object snapshot” từ hệ thống cũ, dù transport đã được mã hóa.

**Điểm tin cậy cần xác định là ai có thể kiểm soát bytes ở thời điểm parser sử dụng**, không phải bytes nằm trong HTTP, DB hay file. Dữ liệu trong storage nội bộ vẫn không đáng tin nếu user có thể sửa nó hoặc một publisher bị xâm phạm.

## 4. Cơ chế: gadget chains và hooks khi khôi phục object

Một số thư viện object deserialization có thể gọi cơ chế khởi tạo hoặc hook để phục hồi trạng thái. Chẳng hạn, ở những hệ sinh thái khác nhau có:

- Java: `readObject`, `readResolve`, `Externalizable.readExternal` và xử lý đối tượng của thư viện liên quan.
- Python: pickle opcodes và các cơ chế khôi phục callable/object.
- PHP: các magic methods như `__wakeup` hoặc `__unserialize` trong lớp được phục hồi.
- .NET legacy serializers: cách khôi phục graph/callback phụ thuộc API và các lớp liên quan.

**Gadget** là một thành phần/lớp hiện có trong môi trường có hành vi hữu ích cho một chuỗi tác động ngoài ý định khi nó được dựng hoặc gọi theo cách không được thiết kế cho input đối kháng. **Gadget chain** là sự kết hợp các đối tượng và bước xử lý để dẫn đến một side effect không được phép. Không cần payload mang executable code trực tiếp nếu runtime đã có những lớp và hook phù hợp.

```text
Serialized bytes không tin cậy
     |
     v
Deserializer đọc type/graph
     |
     v
Khôi phục một số đối tượng
     |
     v
Callback, converter hoặc method được kích hoạt
     |
     v
Có thể có side effect ngoài ý định
```

**Rủi ro phụ thuộc môi trường:** cùng một payload có thể bị từ chối ở phiên bản khác, hoặc không tạo tác động nếu thiếu class/feature cần thiết. Ngược lại, việc không tái hiện được trên máy dev **không chứng minh** một API object deserialization tổng quát an toàn.

### Những hậu quả có thể gặp

| Nhóm hậu quả | Ví dụ về tác động | Điều kiện liên quan |
| --- | --- | --- |
| Thực thi hành vi ngoài dự định | Hook/converter/gadget thực hiện thao tác có quyền | Serializer cho khôi phục lớp nguy hiểm và dependency phù hợp |
| Tác động tới file/network | Side effect từ logic khởi tạo hoặc xử lý object | Quyền filesystem/network của process |
| Type confusion | Dữ liệu tạo kiểu khác hợp đồng service | Type metadata/converter không giới hạn |
| Thao túng nghiệp vụ | Khôi phục các field đặc quyền hoặc trạng thái nội bộ | Mapping trực tiếp và thiếu validation/authorization |
| Resource exhaustion | Graph cực sâu, collection lớn, tham chiếu hoặc parser chi phí cao | Thiếu quotas về bytes, depth, objects, CPU |
| Thông tin bị lộ | Errors, logs, output chứa class names, paths hoặc secrets | Exception handling, viewer và quyền log |

**Không phải mọi trường hợp deserialization injection đều dẫn đến RCE.** Bài toán chính là sự vượt ranh giới dữ liệu/cú pháp/hành vi; hậu quả phải đánh giá theo parser, thư viện, domain model và quyền của process.

## 5. Anti-pattern: nhận serialized object tùy ý từ client

### 5.1. Java native serialization

```java
import java.io.InputStream;
import java.io.ObjectInputStream;

public final class UnsafeExample {
    public static Object fromRequest(InputStream body)
            throws Exception {
        // KHÔNG AN TOÀN với bytes không tin cậy.
        try (ObjectInputStream in = new ObjectInputStream(body)) {
            return in.readObject();
        }
    }
}
```

`readObject` không chỉ phân tích một bảng key/value. Nó phục hồi một object graph theo Java serialization protocol, có thể khởi tạo lớp và xử lý hooks của những lớp hiện diện trong runtime.

**Không đưa API này ra HTTP/public queue chỉ vì server đã “xác thực người dùng”.** Một người dùng được phép gọi endpoint không có nghĩa họ được phép chọn các đối tượng mà server sẽ khôi phục.

### 5.2. Python pickle

```python
import pickle

def unsafe_parse_request(raw_body: bytes):
    # KHÔNG AN TOÀN nếu raw_body đến từ user/queue không tin cậy.
    return pickle.loads(raw_body)
```

Python `pickle` **không phải định dạng trao đổi dữ liệu an toàn cho nguồn không tin cậy**. Quá trình unpickle có thể thực hiện hành vi ngoài ý định theo protocol; không giải quyết bằng cách “thử parse rồi validate object sau”.

### 5.3. PHP unserialize

```php
<?php
// KHÔNG AN TOÀN với payload từ request.
$state = unserialize($_POST["state"]);
```

Rủi ro còn phụ thuộc lớp có thể nạp, magic methods và code của ứng dụng/dependencies. Với dữ liệu do client gửi, nên chuyển sang schema dữ liệu rõ ràng thay vì nhận object state tùy ý.

### 5.4. .NET legacy BinaryFormatter

```csharp
// Không dùng BinaryFormatter.Deserialize cho dữ liệu không tin cậy.
// Đây là định dạng object-native legacy có rủi ro thiết kế;
// không cung cấp payload hay cách gọi đầy đủ để khuyến khích sử dụng.
```

`BinaryFormatter` đã bị đánh dấu lỗi thời và bị hạn chế/loại bỏ trong các phiên bản .NET hiện đại. **Không cố “bật lại” để xử lý input từ request**; di chuyển sang serializer với kiểu và schema cố định. Khi nâng cấp .NET, cần kiểm tra chính xác thay đổi compatibility của phiên bản được triển khai.

## 6. Thiết kế an toàn: nhận DTO có schema cố định

Điểm thiết kế quan trọng nhất là **client không được gửi runtime type name hay object graph có quyền tùy ý**. Thay vào đó, chỉ cho phép một schema tối thiểu của hành động nghiệp vụ.

Ví dụ endpoint tạo hóa đơn nhận:

```json
{
  "customerId": "cus_42",
  "amountCents": 150000
}
```

Service nên tự quyết định:

- Dùng **CreateInvoiceRequest** hay data structure tương đương, không dùng tên lớp từ payload.
- Các field nào được phép xuất hiện và kiểu dữ liệu của chúng.
- Giá trị nào cần kiểm tra format/range.
- User/tenant có quyền tạo hóa đơn cho customer đó hay không.
- Số tiền có được client cung cấp hay phải được server tính từ order/price catalog.
- Constructor hoặc side effect nghiệp vụ nào chỉ được chạy **sau** khi validation và authorization thành công.

### Anti-pattern mass assignment

```json
{
  "customerId": "cus_42",
  "amountCents": 150000,
  "status": "PAID",
  "isAdmin": true,
  "tenantId": "other_tenant"
}
```

Dữ liệu trên là **JSON hợp lệ**. Một JSON parser cơ bản có thể parse mà không có code execution. Nhưng nếu ứng dụng bind mọi field vào entity nội bộ rồi lưu, caller có thể ảnh hưởng `status`, `isAdmin` hoặc `tenantId`. Đây thường được gọi là **mass assignment / over-posting**, có liên hệ với deserialization boundary nhưng khác gadget-based object injection.

**Quy tắc:** không bind request thẳng vào database entity hoặc object đặc quyền; dùng request DTO chỉ có field được phép, rồi map sang domain model trong service sau khi kiểm tra quyền.

## 7. Java và Jackson: đọc JSON thành DTO tường minh

Ví dụ Java dưới dùng Jackson `JsonNode`, sau đó tự xây một DTO bằng những field được phép. Đây là cách minh họa dễ nhìn thấy **đâu là dữ liệu, đâu là kiểu/field do server kiểm soát**.

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

record CreateInvoiceRequest(
    String customerId,
    long amountCents
) {}

public final class InvoiceRequestDecoder {
    private static final ObjectMapper MAPPER =
        createStrictMapper();

    private static ObjectMapper createStrictMapper() {
        JsonFactory factory = new JsonFactory();
        factory.enable(
            JsonParser.Feature.STRICT_DUPLICATE_DETECTION
        );
        return new ObjectMapper(factory).enable(
            DeserializationFeature.FAIL_ON_TRAILING_TOKENS
        );
    }

    public static CreateInvoiceRequest parse(byte[] body)
            throws Exception {
        if (body == null || body.length == 0 ||
            body.length > 16_384) {
            throw new IllegalArgumentException("INVALID_BODY_SIZE");
        }

        JsonNode root = MAPPER.readTree(body);
        if (root == null || !root.isObject() ||
            root.size() != 2) {
            throw new IllegalArgumentException("INVALID_SCHEMA");
        }

        JsonNode id = root.get("customerId");
        JsonNode amount = root.get("amountCents");

        if (id == null || !id.isTextual() ||
            !id.textValue().matches("cus_[A-Za-z0-9_-]{1,48}") ||
            amount == null || !amount.isIntegralNumber() ||
            !amount.canConvertToLong() ||
            amount.longValue() < 1 ||
            amount.longValue() > 1_000_000_000L) {
            throw new IllegalArgumentException("INVALID_FIELDS");
        }

        return new CreateInvoiceRequest(
            id.textValue(),
            amount.longValue()
        );
    }
}
```

### Phân tích

1. Kiểm tra kích thước body trước khi parse.
2. Parser chỉ tạo **JSON tree**, không nhận field `@class` hoặc tên lớp để tự khôi phục runtime object.
3. `root.size() == 2` và kiểm tra cả hai tên field giúp từ chối những trường ngoài hợp đồng trong ví dụ này; nếu client gửi hai tên khác, kiểm tra `get(...)` sẽ từ chối.
4. `isIntegralNumber` và `canConvertToLong` tránh ép kiểu không rõ cho số tiền.
5. `CreateInvoiceRequest` chỉ có hai field; không tồn tại chỗ để client đặt `isAdmin` hoặc `status=PAID`.
6. Bật kiểm tra **duplicate keys** và **trailing tokens** trong parser, không để hai thành phần hiểu cùng một JSON payload theo hai cách khác nhau.
7. **Authorization và tính toán giá** phải diễn ra ở service layer. DTO đúng cấu trúc không chứng minh khách hàng có quyền tạo hóa đơn hay cung cấp giá trị tiền chính xác.

### Một giới hạn cần chú ý: duplicate keys

Một số JSON parser có thể chấp nhận object có **trùng tên field**, và cách chọn giá trị đầu/cuối có thể khác nhau giữa gateway, validator và service. Ví dụ đã bật `STRICT_DUPLICATE_DETECTION` và `FAIL_ON_TRAILING_TOKENS`; cần kiểm thử đúng phiên bản parser triển khai.

Tùy phiên bản Jackson, API khác có thể dùng `StreamReadFeature.STRICT_DUPLICATE_DETECTION`. Không coi code minh họa là một parser strict với **mọi giới hạn tài nguyên**: cần thêm giới hạn depth, string length và số node theo API Jackson cụ thể đang triển khai. Trong một file Java thật, `CreateInvoiceRequest` và `InvoiceRequestDecoder` được đặt cùng package; đoạn minh họa để record ở mức package-private cho phép chúng cùng nằm trong một file ví dụ.

## 8. Java: polymorphic deserialization và type metadata

Một số API cần nhận **nhiều biến thể của một đối tượng**, ví dụ yêu cầu export dạng PDF hoặc CSV. Thiết kế rủi ro là để client gửi **tên lớp runtime** và deserializer tự tìm lớp qua reflection/classpath.

Ví dụ metadata không nên được chấp nhận làm quyền quyết định lớp:

```json
{
  "@class": "some.runtime.TypeName",
  "payload": {"option": "value"}
}
```

Đây chỉ là ví dụ minh họa cấu trúc type metadata, **không phải payload khai thác**. Những field như `@class` chỉ nguy hiểm theo cơ chế type binding cụ thể, chứ JSON chứa chuỗi `@class` không tự thực thi mã.

### Jackson và default typing

Với Jackson, những cấu hình polymorphic rộng như **default typing** không được bật tùy tiện cho input không tin cậy. Khi dùng cơ chế type validation, phải kiểm soát **tập subtype thực sự được phép** và tránh cho payload chọn một lớp ngoài mô hình nghiệp vụ. Một bộ `PolymorphicTypeValidator` dùng allowlist rộng theo package có thể vẫn chứa lớp nguy hiểm theo phiên bản dependency; cần review kỹ phạm vi.

**Thiết kế dễ kiểm chứng hơn:** dùng một **discriminator enum** do ứng dụng cho phép và ánh xạ sang hành vi/service cố định.

```java
public enum ExportFormat {
    PDF,
    CSV;

    public static ExportFormat parse(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing format");
        }
        return switch (raw) {
            case "pdf" -> PDF;
            case "csv" -> CSV;
            default -> throw new IllegalArgumentException(
                "Unsupported export format"
            );
        };
    }
}
```

Caller được chọn `pdf` hoặc `csv`, không được chọn tên class. Server chọn encoder đã triển khai, kiểm tra quyền xem dữ liệu, và giới hạn kích thước output.

### Khi thật sự cần polymorphic DTO

Nếu dùng `@JsonTypeInfo` và `@JsonSubTypes` hoặc cơ chế tương đương, hãy:

- Dùng type discriminator **nghiệp vụ**, không dùng class name tùy ý.
- Chỉ đăng ký subtype do ứng dụng xác định và cần cho contract.
- Đặt giới hạn depth/object count/size và kiểm tra unknown properties.
- Không để custom converter gọi script/template/URL/file do payload chỉ định.
- Kiểm tra version compatibility và regression khi thêm dependency hoặc subtype.
- Tách DTO bên ngoài khỏi entity nội bộ có hành vi/thuộc tính đặc quyền.

## 9. Java native serialization: ObjectInputFilter chỉ là biện pháp phụ

Khi hệ thống legacy **chưa thể xóa ngay** `ObjectInputStream`, Java có cơ chế **ObjectInputFilter** để giới hạn class và tài nguyên trong một số quá trình deserialization. Nó có thể giúp giảm bề mặt, nhưng **không khiến native serialization trở thành lựa chọn phù hợp với payload không tin cậy**.

Ví dụ minh họa **chỉ dành cho kênh legacy nội bộ đã xác thực**, với kiểu snapshot do ứng dụng kiểm soát:

```java
import java.io.InputStream;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;

public final class LegacyObjectDecoder {
    public static LegacySnapshot readInternal(InputStream bytes)
            throws Exception {
        // Không gọi hàm này với HTTP body hoặc queue thiếu trust.
        try (ObjectInputStream in = new ObjectInputStream(bytes)) {
            ObjectInputFilter filter = info -> {
                if (info.depth() > 8 ||
                    info.references() > 128 ||
                    info.streamBytes() > 65_536) {
                    return ObjectInputFilter.Status.REJECTED;
                }

                Class<?> type = info.serialClass();
                if (type == null) {
                    return ObjectInputFilter.Status.UNDECIDED;
                }
                if (type == LegacySnapshot.class ||
                    type == String.class) {
                    return ObjectInputFilter.Status.ALLOWED;
                }
                return ObjectInputFilter.Status.REJECTED;
            };

            in.setObjectInputFilter(filter);

            Object value = in.readObject();
            if (!(value instanceof LegacySnapshot)) {
                throw new IllegalArgumentException(
                    "Unexpected serialized type"
                );
            }
            return (LegacySnapshot) value;
        }
    }
}
```

`LegacySnapshot` là một **kiểu minh họa do ứng dụng định nghĩa** với cấu trúc hạn chế; ví dụ cần được điều chỉnh theo lớp thực. Một Java serialization stream thực có thể chứa kiểu primitive, array, collection hoặc tham chiếu mà filter trên từ chối. **Đó là hành vi fail closed có chủ ý**, không phải lý do để nới cho tất cả `java.base.*`.

### Giới hạn của ObjectInputFilter

- Filter **không làm cho một lớp được allowlist trở nên vô hại** nếu chính lớp đó có deserialization hook tạo side effect.
- Một filter không kiểm tra tất cả byte hay tất cả object theo cùng cách; cần hiểu các trường hợp callback, string, reference và arrays của runtime.
- Các giới hạn depth/references/stream bytes là **phòng vệ phụ**, không thay thế HTTP message limit, CPU deadline hoặc isolation.
- Một global filter và một per-stream filter có thể có quy tắc kết hợp tùy JDK/config; phải kiểm tra behavior thực.
- Allowlist dựa trên package quá rộng có thể đưa gadget mới vào phạm vi khi dependency thay đổi.
- Nếu nguồn **thực sự không tin cậy**, ưu tiên **di chuyển sang JSON/Protocol Buffers/CBOR với schema cố định** phù hợp thay vì tiếp tục giữ native object stream.

**Quyết định kiến trúc:** không phát triển tính năng mới bằng native Java object deserialization trực tiếp từ request. Filter là hỗ trợ migration và defense in depth, không phải một hình thức “parameterized deserialization” phổ quát.

## 10. Python: tránh pickle, ưu tiên JSON và schema

### 10.1. Không deserialize pickle từ nguồn ngoài

Dữ liệu `pickle` chỉ nên được dùng trong môi trường có **trust cao với cả người tạo bytes và đường lưu trữ**. Một token của user không trở thành an toàn chỉ vì bị base64 encode hoặc nằm trong cookie đã nhận được.

```python
# KHÔNG AN TOÀN nếu raw đến từ request/queue ít tin cậy:
# value = pickle.loads(raw)

# Hướng đúng: nhận JSON rồi tạo domain data có schema.
```

### 10.2. Ví dụ Python JSON decoder strict cho một DTO

```python
import json
import re
from dataclasses import dataclass

@dataclass(frozen=True)
class ReportRequest:
    report_id: str
    output_format: str

def unique_object_pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("DUPLICATE_JSON_KEY")
        obj[key] = value
    return obj

def reject_non_json_constant(value):
    # Chặn các giá trị NaN/Infinity không thuộc JSON chuẩn.
    raise ValueError("INVALID_JSON_CONSTANT")

def parse_report_request(raw: bytes) -> ReportRequest:
    if not isinstance(raw, bytes) or not (1 <= len(raw) <= 8192):
        raise ValueError("INVALID_REQUEST_SIZE")

    value = json.loads(
        raw,
        object_pairs_hook=unique_object_pairs,
        parse_constant=reject_non_json_constant,
    )

    if not isinstance(value, dict) or set(value) != {
        "reportId", "format"
    }:
        raise ValueError("INVALID_REPORT_SCHEMA")

    report_id = value["reportId"]
    output_format = value["format"]

    if not isinstance(report_id, str) or not re.fullmatch(
        r"rpt_[A-Za-z0-9_-]{1,48}", report_id
    ):
        raise ValueError("INVALID_REPORT_ID")

    if output_format not in ("pdf", "csv"):
        raise ValueError("INVALID_FORMAT")

    return ReportRequest(report_id, output_format)
```

Hàm này:

- Không dùng `pickle.loads` hoặc khôi phục một Python class do payload chỉ định.
- Từ chối JSON object có duplicate keys.
- Từ chối `NaN`/`Infinity` là các hằng số không thuộc JSON chuẩn nhưng có thể được một số Python JSON decoder chấp nhận theo mặc định.
- Dùng một dataclass cố định để lưu hai field đã kiểm tra.
- Không có API cho caller gửi `typeName` hoặc cấu hình constructor runtime.

**Lưu ý:** đây là một ví dụ về contract hẹp, không phải parser chống mọi DoS. Dữ liệu rất sâu hoặc số lượng đối tượng lớn vẫn cần bounded parser hoặc quota khi xử lý ngoài JSON nhỏ. Nếu `reportId` là một ID nghiệp vụ thực, định dạng và authorization phải tuân theo database/service; logic ASCII minh họa không thay kiểm tra quyền.

### 10.3. Không dùng pickle chỉ vì đã ký dữ liệu

Một payload được ký bằng HMAC có thể giúp xác minh **toàn vẹn và nguồn phát**, nhưng không thay đổi ngữ nghĩa nguy hiểm của pickle. Nếu một service bị lộ khóa ký, một endpoint có chức năng ký dữ liệu tùy ý hoặc dữ liệu đến từ publisher không được phép chọn runtime object, rủi ro vẫn tồn tại.

**Chữ ký không phải bộ lọc gadget chain.** Với đầu vào đa nguồn, schema cố định dễ kiểm chứng hơn việc xây một ranh giới quyền dựa hoàn toàn vào chữ ký trên serialized objects.

## 11. Node.js: JSON.parse không phải code execution, nhưng merge có thể nguy hiểm

### 11.1. Phân biệt parser và hành vi sau parse

Trong JavaScript/Node.js, `JSON.parse(raw)` tạo object/array và primitive values theo cú pháp JSON. Nó **không thực thi text như `eval`**. Nhưng code sau đó có thể xử lý cấu trúc không tin cậy một cách nguy hiểm:

```js
// KHÔNG NÊN: chép toàn bộ field client vào object cấu hình đặc quyền.
const requestBody = JSON.parse(rawBody);
Object.assign(internalConfig, requestBody);
```

Hậu quả có thể là **mass assignment**, thay đổi `role`, `isAdmin` hoặc `approved`. Với một số kiểu merge/setter/deep-merge không an toàn, các key đặc biệt như `__proto__`, `constructor` và `prototype` còn liên quan tới **prototype pollution**, tùy cách thư viện áp dụng dữ liệu. **JSON.parse một mình không mặc định gây prototype pollution**.

### 11.2. Cố định field được chấp nhận

```js
const FORMATS = new Set(["pdf", "csv"]);

function parseReportRequest(rawBody) {
  if (typeof rawBody !== "string" ||
      rawBody.length === 0 ||
      rawBody.length > 8192) {
    throw new Error("INVALID_BODY_SIZE");
  }

  const value = JSON.parse(rawBody);

  if (value === null || Array.isArray(value) ||
      typeof value !== "object") {
    throw new Error("INVALID_SCHEMA");
  }

  const keys = Object.keys(value);
  if (keys.length !== 2 ||
      !Object.hasOwn(value, "reportId") ||
      !Object.hasOwn(value, "format")) {
    throw new Error("INVALID_FIELDS");
  }

  const { reportId, format } = value;
  if (typeof reportId !== "string" ||
      !/^rpt_[A-Za-z0-9_-]{1,48}$/.test(reportId) ||
      typeof format !== "string" ||
      !FORMATS.has(format)) {
    throw new Error("INVALID_VALUES");
  }

  return Object.freeze({ reportId, format });
}
```

Đặc điểm:

- Không dùng payload như **tên class** hoặc prototype constructor.
- Không spread `...value` vào object nghiệp vụ có field đặc quyền.
- Chỉ tạo object mới với **hai field do code liệt kê**.
- `Object.hasOwn` kiểm tra field trực tiếp, không dựa vào prototype chain.
- Không tự nhận `isAdmin`, `tenantId` hoặc `type` làm những lệnh điều khiển.

### 11.3. Giới hạn còn lại

- Code trên chưa từ chối **duplicate keys** trong JSON text vì `JSON.parse` mặc định chấp nhận cấu trúc và chọn giá trị theo parser; nếu nhiều thành phần có cách hiểu khác nhau, cần bảo đảm contract JSON strict ở gateway/parser hoặc thư viện hỗ trợ kiểm tra duplicate.
- Kiểm tra chuỗi `rawBody.length` giới hạn UTF-16 code units; HTTP server nên giới hạn **bytes đầu vào** trước parse.
- Parser JSON rất sâu hoặc yêu cầu lặp nhiều lần vẫn cần resource quota và giới hạn concurrency.
- `Object.freeze` chỉ đóng băng bề mặt object này, **không kiểm tra quyền** hoặc làm sạch dữ liệu cho SQL/HTML/URL.
- Nếu callback sau đó dùng `reportId` trong đường dẫn file, vẫn phải dùng file ID mapping/authorization thay vì mở raw path.

## 12. .NET: không dùng BinaryFormatter cho input ít tin cậy

Ở .NET, các API nhị phân legacy có thể hỗ trợ object serialization quá mạnh cho dữ liệu từ client. `BinaryFormatter` là ví dụ điển hình cần loại khỏi các trust boundary không tin cậy; trong .NET hiện đại API này bị đánh dấu lỗi thời và có thay đổi hỗ trợ theo phiên bản runtime.

Một thay thế phù hợp cho JSON DTO là `System.Text.Json` với **kiểu đích cụ thể**. Ví dụ dưới dành cho môi trường .NET hỗ trợ `JsonUnmappedMemberHandling`:

```csharp
using System;
using System.Text.Json;
using System.Text.Json.Serialization;

public sealed record ReportRequest(
    string ReportId,
    string Format
);

public static class ReportJsonDecoder
{
    public static ReportRequest Parse(ReadOnlySpan<byte> raw)
    {
        if (raw.Length is < 1 or > 8192)
            throw new ArgumentException("INVALID_BODY_SIZE");

        var options = new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            PropertyNameCaseInsensitive = false,
            UnmappedMemberHandling =
                JsonUnmappedMemberHandling.Disallow,
            MaxDepth = 32
        };

        ReportRequest value =
            JsonSerializer.Deserialize<ReportRequest>(raw, options)
            ?? throw new ArgumentException("INVALID_BODY");

        if (value.ReportId is null ||
            !System.Text.RegularExpressions.Regex.IsMatch(
                value.ReportId, @"\Arpt_[A-Za-z0-9_-]{1,48}\z"
            ) ||
            value.Format is not ("pdf" or "csv"))
        {
            throw new ArgumentException("INVALID_FIELDS");
        }

        return value;
    }
}
```

**Giới hạn và điều kiện:**

- `ReportRequest` là **kiểu cố định do server chọn**, không phải tên type được client gửi.
- `UnmappedMemberHandling.Disallow` là tính năng của các phiên bản .NET hỗ trợ nó (chẳng hạn .NET 8+); cần xác minh dependency/runtime.
- `MaxDepth` giới hạn nesting khi parser xử lý, không thay quota byte/concurrency.
- Tùy loại DTO, nullability và constructor behavior cần test; C# nullable annotations **không tự đảm bảo** runtime JSON validation.
- Cần xem xét duplicate property names, number handling, enum converters và polymorphic configuration trên serializer thật.
- Nếu dùng Newtonsoft.Json, tránh các cấu hình rộng để payload chọn type như `TypeNameHandling.Auto`/`All` cho dữ liệu không tin cậy; chỉ nhận subtype được định nghĩa và xác minh khi có nhu cầu.

**Không mở lại BinaryFormatter trong production** chỉ để đọc dữ liệu session cũ; hãy có lộ trình chuyển đổi được cô lập, xác thực nguồn/định dạng và xóa định dạng legacy khỏi interface công khai.

## 13. YAML, XML và PHP: parser cấu trúc không giống object construction

### 13.1. YAML và custom tags

YAML có khả năng biểu diễn dữ liệu phong phú hơn JSON, và một số loaders có hỗ trợ **tag/constructor** dựng đối tượng runtime. Nếu nhận YAML từ user, ưu tiên **safe loader** chỉ tạo kiểu dữ liệu hạn chế, cộng thêm schema validation và quota.

Ví dụ Python:

```python
import yaml

def read_simple_config(raw: str) -> dict:
    if not isinstance(raw, str) or len(raw) > 8192:
        raise ValueError("INVALID_CONFIG_SIZE")

    config = yaml.safe_load(raw)

    if not isinstance(config, dict) or set(config) != {
        "theme", "density"
    }:
        raise ValueError("INVALID_CONFIG_SCHEMA")

    if config["theme"] not in ("light", "dark") or (
        config["density"] not in ("compact", "comfortable")
    ):
        raise ValueError("INVALID_CONFIG_VALUES")

    return {
        "theme": config["theme"],
        "density": config["density"],
    }
```

`yaml.safe_load` không phải lý do bỏ qua YAML **aliases, nesting, duplicate keys, non-string map keys** hoặc resource constraints. Tùy parser/version, cấu hình chặn aliases/size/depth có thể khác; test trên chính loader đang dùng. Không dùng loader có khả năng gọi Python constructors tùy ý đối với dữ liệu ngoài.

### 13.2. XML: XXE và object binding là hai mặt

Một XML parser có thể cho tải DTD/external entities (**XXE**) trước khi object binder tạo domain object. Ngược lại, chặn XXE không tự làm object binding an toàn nếu binder cho payload quyết định lớp hoặc map field đặc quyền.

```text
Untrusted XML
   -> XML parser: DTD / external entity policy
   -> XML-to-object binder: type / field allowlist
   -> DTO validation
   -> authorization / business action
```

Phải cấu hình **cả parser XML lẫn binder/serializer**, đặc biệt với SOAP/JAXB, XML-to-object library hoặc framework parse ngầm. Nếu không cần polymorphism thì không cho XML document quyết định runtime subtype.

### 13.3. PHP unserialize và allowed_classes

PHP hỗ trợ option `allowed_classes` cho `unserialize` để giới hạn việc khởi tạo đối tượng trong một số trường hợp. Nhưng **`allowed_classes => false` không biến dữ liệu serialized từ user thành một định dạng trao đổi được khuyến nghị** và không thay thế giới hạn kích thước, xử lý array/graph hoặc kiểm soát business logic.

Với API thông thường, nên dùng `json_decode` (cùng kiểm tra lỗi, schema và field allowlist) thay vì `unserialize` cho request. Các magic methods và class autoload trong ecosystem vẫn cần được xem xét khi xử lý serialized state legacy.

## 14. “Dữ liệu đã được ký/mã hóa” có làm deserialization an toàn?

Chữ ký số hoặc HMAC giúp phát hiện **sửa đổi** và xác minh nguồn dữ liệu theo mô hình khóa. Mã hóa giúp bảo vệ **tính bí mật** (và có thể tính toàn vẹn nếu dùng chế độ AEAD đúng), nhưng không giới hạn các kiểu runtime hay hooks mà deserializer hỗ trợ.

### Những trường hợp cần phân biệt

| Cơ chế | Có thể bảo vệ | Không tự bảo vệ |
| --- | --- | --- |
| HMAC trên payload | Integrity/authenticity giữa bên giữ khóa | Gadget hooks, constructor side effects, schema/authorization |
| Chữ ký số | Xác minh bên ký và dữ liệu không bị sửa | Bên ký có quyền lựa chọn arbitrary object hay không |
| Mã hóa thông thường | Nội dung khỏi người không có khóa | Nội dung sau giải mã có thể vẫn không tin cậy |
| AEAD | Confidentiality và integrity khi dùng đúng | Việc parse thành object với semantics mạnh |
| Base64 | Biểu diễn binary thành text | Không cung cấp tính bảo mật hoặc xác thực |
| TLS | Bảo vệ kênh truyền | Peer được xác thực có quyền chỉ định runtime type không |
| JSON schema | Giới hạn kiểu/trường/shape ở boundary | Không tự xác minh chủ sở hữu tài nguyên |
| ObjectInputFilter | Giới hạn một số kiểu/độ sâu/refs | Không chứng minh tất cả allowed classes an toàn |

**Một payload được ký không đồng nghĩa là “trusted code”.** Nếu endpoint ký cả dữ liệu do client tự tạo, hoặc dịch vụ ký bị lạm dụng, attacker vẫn có thể có bản serialized payload hợp lệ về chữ ký. Cách tránh rủi ro thiết kế là không dùng loại object deserialization có thể thực thi hành vi ngoài ý định tại ranh giới này.

## 15. Deserialization injection khác những vấn đề liên quan ra sao?

| Chủ đề | Ranh giới | Phòng vệ trọng tâm |
| --- | --- | --- |
| Deserialization injection | Bytes chọn kiểu/object graph/hook hoặc hành vi | Không deserialize arbitrary objects; DTO/schema cố định |
| Mass assignment | JSON/DTO field ảnh hưởng entity/privileged state | Request DTO chỉ có field được phép, explicit mapping |
| Prototype pollution | Object keys bị áp sai vào prototype/shared objects | Safe merge, key allowlist, không tin object graph ngoài |
| XXE | XML parser đọc external DTD/entities | Cấm external resolution/DTD, harden XML parser |
| SQL/NoSQL injection | Input thành cú pháp query | Parameterized query, typed query builder |
| Template injection | Input thành source template/expression | Template trusted, data binding đúng ngữ cảnh |
| Path traversal | Input thành filesystem path ngoài scope | File ID mapping, canonicalization, no-follow/authorization |
| ReDoS | Regex pattern/input gây backtracking/tốn tài nguyên | Mẫu an toàn, input limits, timeout/non-backtracking |
| Resource-exhaustion deserialization | Input/graph quá lớn/sâu hoặc phức tạp | Byte/depth/object/time/concurrency quotas |

Những vấn đề này **có thể xuất hiện liên tiếp**: JSON parse hợp lệ → mass assignment tạo `filePath` do client chọn → file open ngoài root. Sửa parser JSON không thay thế kiểm soát file. Hoặc XML có XXE trước khi binder xử lý kiểu. Review phải theo **data flow tới sink cuối**, không chỉ tên thư viện.

## 16. Quotas: deserialization an toàn kiểu vẫn có thể bị DoS

Ngay cả JSON/YAML parser chỉ tạo kiểu dữ liệu thuần cũng có thể chịu áp lực lớn vì input cực dài, nesting sâu, arrays/maps lớn hoặc số lần parse quá nhiều.

### Các loại quota cần xem xét

| Ngân sách | Vì sao cần? | Cách áp dụng |
| --- | --- | --- |
| Request bytes | Chặn payload quá lớn trước parse | HTTP body/upload limits, stream quota |
| Nesting depth | Giảm stack/heap usage từ dữ liệu lồng sâu | Parser depth limit, schema constraints |
| Số phần tử object/array | Ngăn graph quá rộng | Giới hạn số key/items theo DTO |
| String length | Tránh field dài bất thường | Schema maxlength và UTF-8 byte limits |
| Numeric range | Tránh overflow hoặc tính toán sai | Kiểm tra integer bounds, decimal precision |
| Reference/alias count | Bảo vệ object/YAML graph có tham chiếu | Parser-specific graph limits |
| CPU/wall time | Tránh parser/validator giữ worker quá lâu | Deadline, cancellation, isolation |
| Concurrent parses | Ngăn cạn worker/connection pool | Rate limit, queue bound, backpressure |
| Decompressed size | Input nén nhỏ có thể phình to | Giới hạn **sau giải nén**, không chỉ compressed bytes |
| Logging/error size | Tránh leak/DoS qua phản hồi lỗi | Generic errors, bounded structured logs |

Không giả định **`maxDepth`** tự giải quyết **breadth** hoặc số lượng objects. Một array rất phẳng nhưng có hàng triệu phần tử vẫn có thể làm cạn RAM. Không cho parser đọc toàn body không giới hạn chỉ vì sau đó bạn sẽ kiểm tra `body.length`.

### Thứ tự phòng vệ hợp lý

```text
HTTP/transport byte quota
  -> decompression limit (nếu có)
  -> parser configured with depth/size limits
  -> DTO/schema validation
  -> business value limits + authorization
  -> downstream operations với timeout/quota riêng
```

Nếu dùng background workers để parse, phải bảo đảm timeout từ HTTP request **không để lại worker tiếp tục chiếm CPU/RAM**. Khi định dạng hoặc thư viện có rủi ro cao, cân nhắc process/container tách biệt và không cấp quyền file/network quá rộng.

## 17. Testing: xác minh data không chọn được lớp hoặc field có quyền

Một bài test tốt cần khẳng định **đúng đường parse production**, không tạo một JSON parser an toàn riêng trong test rồi kết luận service an toàn khi endpoint thật vẫn dùng native serializer.

### 17.1. Ma trận kiểm thử

| Test case | Input/điều kiện | Kỳ vọng |
| --- | --- | --- |
| DTO hợp lệ | JSON đúng hai field | Parse và validate thành công |
| Unknown field | Thêm `isAdmin` hoặc `status` | Bị từ chối hoặc bỏ theo policy, không đổi state đặc quyền |
| Runtime type hint | Thêm `@class`/`$type` hoặc tên assembly | Không được dùng chọn class |
| Type mismatch | `amountCents` là string/object | Bị từ chối theo schema |
| Integer overflow | Số vượt phạm vi kiểu/miền nghiệp vụ | Bị từ chối |
| Null không hợp lệ | Field bắt buộc bằng `null` | Bị từ chối |
| Missing field | Thiếu `customerId` | Bị từ chối |
| Duplicate keys | Hai giá trị cùng tên field | Từ chối nếu contract yêu cầu unique keys |
| Extra nested object | Object sâu thay vì string | Bị schema/parser chặn |
| Array quá rộng | Nhiều phần tử vượt quota | Bị giới hạn, không cạn RAM |
| String quá dài | Field vượt limit | Bị từ chối trước side effect |
| Nonstandard constant | `NaN` / `Infinity` ở JSON decoder tương ứng | Bị từ chối |
| Gửi serialized Java object | Bytes native trên endpoint JSON | Không chạm `ObjectInputStream` |
| Gửi pickle-like bytes | Input binary không phải JSON | Không gọi `pickle.loads` |
| YAML custom object tag | Tag muốn dựng Python/runtime object | Safe loader từ chối |
| YAML aliases sâu | Graph tham chiếu/alias vượt quota | Bị từ chối theo parser limits |
| Polymorphic subtype lạ | Discriminator nằm ngoài enum | Không tạo lớp mới |
| Allowed subtype | `pdf`/`csv` hợp lệ | Chọn handler trusted đã kiểm tra |
| Gadget side effect | Fixture test an toàn có hook được instrument | Không bị gọi từ input ngoài |
| Hệ thống có legacy serializer | Provider/filter bị thiếu hoặc sai | Fail closed, không fallback |
| Object graph rất sâu | Đầu vào gần/vượt depth limit | Bị chặn và thu hồi tài nguyên |
| Compression expansion | Compressed input phình vượt quota | Bị giới hạn sau giải nén |
| Tenant khác | Customer/report ID thuộc tenant B | Authorization từ chối |
| Second-order | Blob lưu trước đó được job nền đọc lại | Dùng same safe policy/DTO |
| Library upgrade | Đổi Jackson/.NET/YAML/runtime | Chạy regression của type binding/converter |
| Logging | Parse error chứa raw class/path | Không leak secret hoặc stack trace |
| High concurrency | Nhiều requests cùng parse | Bounded workers và memory budget |

### 17.2. Unit test Java cho DTO JSON

Ví dụ JUnit 5 dựa trên `InvoiceRequestDecoder` ở mục 7:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class InvoiceRequestDecoderTest {
    private byte[] bytes(String json) {
        return json.getBytes(StandardCharsets.UTF_8);
    }

    @Test
    void acceptsMinimalDto() throws Exception {
        var dto = InvoiceRequestDecoder.parse(bytes(
            "{\"customerId\":\"cus_42\",\"amountCents\":150000}"
        ));

        assertEquals("cus_42", dto.customerId());
        assertEquals(150000L, dto.amountCents());
    }

    @Test
    void rejectsPrivilegedField() {
        assertThrows(IllegalArgumentException.class, () ->
            InvoiceRequestDecoder.parse(bytes(
                "{\"customerId\":\"cus_42\"," +
                "\"amountCents\":150000,\"isAdmin\":true}"
            ))
        );
    }

    @Test
    void rejectsTypeMismatch() {
        assertThrows(IllegalArgumentException.class, () ->
            InvoiceRequestDecoder.parse(bytes(
                "{\"customerId\":\"cus_42\"," +
                "\"amountCents\":\"150000\"}"
            ))
        );
    }
}
```

**Chú ý:** code ví dụ vẫn cần kiểm thử duplicate keys theo Jackson config triển khai, và exception có thể phụ thuộc cấu hình parser. Trong production, test phải nối đến request handling path thật và kiểm tra không có side effect khi một DTO bị từ chối.

### 17.3. Pytest cho parser JSON có schema

```python
import json
import pytest

def test_valid_report_request():
    result = parse_report_request(
        b'{"reportId":"rpt_42","format":"pdf"}'
    )
    assert result.report_id == "rpt_42"
    assert result.output_format == "pdf"

def test_duplicate_keys_rejected():
    raw = b'{"reportId":"rpt_1","format":"pdf","format":"csv"}'
    with pytest.raises(ValueError, match="DUPLICATE_JSON_KEY"):
        parse_report_request(raw)

def test_unknown_field_rejected():
    raw = b'{"reportId":"rpt_1","format":"pdf","isAdmin":true}'
    with pytest.raises(ValueError, match="INVALID_REPORT_SCHEMA"):
        parse_report_request(raw)

def test_non_json_constant_rejected():
    raw = b'{"reportId":"rpt_1","format":NaN}'
    with pytest.raises(ValueError, match="INVALID_JSON_CONSTANT"):
        parse_report_request(raw)
```

Ví dụ kiểm tra **schema và parser behavior**; không có nhu cầu chạy một object gadget thật. Với hệ thống legacy, có thể dùng một **class fixture vô hại** chỉ tăng counter trong hook (nếu phù hợp) để xác nhận endpoint **không** đi vào object deserializer ngoài dự định. Việc cần chứng minh là **không có bước khôi phục đối tượng có thể tạo side effect**, không phải khả năng thực thi một payload có hại.

### 17.4. Integration tests cho toàn đường dữ liệu

- HTTP/queue route thật phải gọi đúng DTO parser, không có fallback sang native deserialize.
- Cache/session parser khi đọc dữ liệu client-writable phải theo cùng quy tắc.
- Nếu có file upload YAML/XML, kiểm tra processor phụ không tạo runtime object hoặc đọc tài nguyên ngoài.
- Nếu có polymorphic DTO, test discriminator ngoài allowlist và converter bất thường.
- Nếu dùng message signing, test nguồn/publisher có được phép phát đúng loại message hay không.
- Nếu một bản ghi được lưu rồi job nền parse lại, test đúng **second-order data flow**.
- Kiểm tra error/log không lộ classpath, stack trace, credential hoặc raw serialized bytes.
- Đo parser memory/time dưới quota và đánh dấu test skipped/inconclusive đúng thực tế.

## 18. Quy trình rà soát và di chuyển khỏi serializer nguy hiểm

### Bước 1 — Lập danh sách đường deserialization

Tìm các callsite có thể xử lý serialized data từ request/queue/database/file/cache:

```text
Java: ObjectInputStream.readObject, unsafe polymorphic typing
Python: pickle.loads, unsafe YAML loaders
PHP: unserialize
.NET: BinaryFormatter, broad runtime type binding
JavaScript: eval hoặc custom revive/merge sau JSON.parse
Framework: XML/YAML/JSON mappers, converters, serializers
```

Không kết luận lỗi chỉ từ một tên API: cần xem **nguồn bytes, trust boundary, options và lớp mà parser dựng**. Ví dụ một `JSON.parse` thông thường không có cùng khả năng gadget như `pickle.loads`.

### Bước 2 — Đánh dấu nguồn và quyền

Với mỗi luồng, ghi:

- Ai tạo bytes? Có thể là user/tenant hoặc upstream partner không?
- Bytes được lưu ở đâu? Ai có quyền sửa/ghi đè?
- Thành phần nào đọc? Nó có quyền file/network nào?
- Deserialize diễn ra trước hay sau authentication, authorization, schema validation?
- Có custom type resolver, converters, hooks hoặc framework callbacks không?

### Bước 3 — Chọn thay thế theo nhu cầu

| Nhu cầu | Hướng thay thế |
| --- | --- |
| HTTP request/response | JSON DTO/schema rõ ràng |
| High-throughput RPC/message | Protocol Buffers/Avro/CBOR với schema và giới hạn |
| Session state | Opaque server session ID; server lưu state trusted với TTL |
| Cache | Typed cache DTO hoặc primitive values; giới hạn ai có thể ghi |
| Config | JSON/YAML safe loader + schema/allowlist |
| Legacy object snapshot | Migration job cô lập, input đã xác minh và chuyển sang format dữ liệu mới |

### Bước 4 — Triển khai theo giai đoạn

1. Tạo parser DTO mới có giới hạn bytes/depth và schema validation.
2. Chuyển consumer ưu tiên đọc định dạng mới; test feature parity.
3. Nếu phải đọc dữ liệu cũ, chạy conversion job **cô lập, ít quyền**, chỉ nhận source đã được xác minh, có class/resource filters và audit; tránh expose converter thành API public.
4. Chuyển dần producer sang format mới và kiểm tra versioning/rollout.
5. Xóa đường fallback native deserialize ở request boundary.
6. Gỡ dependency/cấu hình polymorphic nguy hiểm khi không còn cần.
7. Kiểm tra rollback/migration data và test sau khi nâng runtime.

**Lưu ý:** nếu một endpoint chấp nhận cả JSON lẫn serialized object “để tương thích”, attacker thường sẽ tìm đường yếu hơn. Không coi hỗ trợ song song là trạng thái bảo mật tương đương nếu một nhánh vẫn khôi phục arbitrary objects.

## 19. Những hiểu lầm thường gặp

- **“Đã deserialize xong rồi validate thì sẽ an toàn.”** Một hook hoặc constructor có side effect có thể chạy **trước** validation.
- **“JSON là code execution.”** JSON parser thông thường không thực thi code; rủi ro phụ thuộc mapper, converter và code sử dụng kết quả.
- **“JSON không thể gây vấn đề bảo mật.”** Mass assignment, type confusion, prototype pollution ở bước merge và DoS vẫn có thể xảy ra.
- **“Dữ liệu nằm trong DB nên trusted.”** Nếu user từng có quyền sửa bytes, khi worker đọc lại chúng vẫn là nguồn ít tin cậy.
- **“Thêm allowlist class là đủ.”** Class được cho phép vẫn có thể có hooks/hành vi nguy hiểm; allowlist rộng thay đổi khi dependency thay đổi.
- **“ObjectInputFilter bảo đảm Java native deserialize an toàn.”** Đây chỉ là biện pháp phụ với các giới hạn rõ ràng.
- **“Pickle được base64 encode nên vô hại.”** Base64 không thay đổi semantics của pickle.
- **“Một token đã ký có thể chứa bất kỳ serialized object nào.”** Chữ ký xác thực nguồn/toàn vẹn, không kiểm tra gadget semantics.
- **“TLS đã bảo vệ bytes, nên không cần schema.”** Peer hợp lệ vẫn không được quyết định runtime type tùy ý.
- **“Không có payload chứa code nghĩa là không có RCE.”** Gadget chains tận dụng hành vi đã có trong runtime.
- **“Cấm một vài class name trong chuỗi là đủ.”** Cơ chế binder/type resolver phức tạp hơn blacklist string.
- **“Tắt reflection ở một chỗ bảo vệ mọi converter.”** Framework và custom hooks có thể tạo object ở đường khác.
- **“Unknown fields nên được âm thầm copy sang domain model.”** Đây là nguyên nhân over-posting và state manipulation.
- **“Typed DTO có nghĩa đã phân quyền.”** DTO chỉ xác định dữ liệu hợp lệ về shape; authorization là ranh giới khác.
- **“Giới hạn bytes chặn mọi deserialization DoS.”** Nesting, references, breadth, CPU và số lượng request vẫn quan trọng.
- **“Không tái hiện RCE trong dev nghĩa là bản vá đã hoàn tất.”** Dependency/runtime khác có thể có gadget/behavior khác.
- **“Đọc YAML an toàn đồng nghĩa không cần quota.”** Aliases, depth và size vẫn có thể gây resource exhaustion.
- **“Kiểm thử một helper là đủ.”** Worker nền, cache, session và framework wrapper có thể có deserializer riêng.

## 20. Checklist code review: Deserialization injection

1. Có thống kê mọi nơi deserialize bytes từ HTTP, queue, cache, DB, session, file hoặc plugin không?
2. Với các đường không tin cậy, đã loại bỏ native object deserialization như `ObjectInputStream`, `pickle.loads`, `unserialize` và `BinaryFormatter` chưa?
3. Có chọn **DTO cố định/schema** thay vì class name/type metadata do client cung cấp không?
4. Các type discriminator cần thiết có được map từ enum nghiệp vụ sang subtype được duyệt không?
5. Có tránh polymorphic typing rộng, dynamic constructors, magic hooks và reflection dựa trên input không?
6. Có kiểm soát custom converters/deserializers và side effects của các lớp được phép khởi tạo không?
7. Request DTO có chỉ chứa field client được phép gửi, không bind thẳng vào domain/database entity không?
8. Có từ chối hoặc xử lý rõ duplicate keys, unknown fields, null, type mismatch, numeric overflow và giá trị ngoài range không?
9. Có giới hạn bytes **trước parse**, depth, collection size, alias/reference count và tài nguyên sau giải nén không?
10. Nếu còn legacy serializer, filter có fail closed, giới hạn class/graph/quota và có kế hoạch loại bỏ không?
11. Phần input đã ký/mã hóa có được đánh giá **nguồn phát và quyền tạo payload**, không bị xem là trusted tự động không?
12. YAML có dùng safe loader và kiểm tra tag/alias/size; XML có harden external resolution và type-binding riêng không?
13. Code JavaScript/Node có tránh spread/deep merge raw JSON vào privileged state/prototype không?
14. .NET/Jackson/Newtonsoft có tránh bật type-name binding rộng cho payload ngoài không?
15. Các trường ID, owner/tenant, price, role, path, URL và status có được kiểm tra quyền/ngữ nghĩa sau parse không?
16. Có dùng cùng chính sách ở endpoint, background job, cache/session và các đường second-order không?
17. Process parse có tối thiểu quyền file/network và có quota concurrency/CPU/RAM phù hợp không?
18. Test có chứng minh unknown type/field không kích hoạt hook/side effect, không chỉ kiểm tra status code không?
19. Sau nâng runtime, parser, dependency hoặc thêm subtype, có chạy lại regression tests về type binding và resource limits không?
20. Error/log có tránh lộ classpath, raw bytes, stack trace, secrets và vẫn đủ thông tin audit không?

**Nguyên tắc cốt lõi:** **deserialization chỉ nên tạo dữ liệu theo hợp đồng, không trao quyền cho payload chọn lớp, object graph hoặc hành vi của runtime**. Với nguồn không tin cậy, ưu tiên định dạng dữ liệu và **DTO/schema cố định**, kiểm soát kiểu/trường/giới hạn tài nguyên, tách validation với authorization và không khôi phục arbitrary objects. Những bộ lọc class, chữ ký, mã hóa hoặc quota là **phòng vệ bổ sung**, không thay thế quyết định kiến trúc loại bỏ những deserializer có khả năng thực thi hành vi từ input ngoài.
