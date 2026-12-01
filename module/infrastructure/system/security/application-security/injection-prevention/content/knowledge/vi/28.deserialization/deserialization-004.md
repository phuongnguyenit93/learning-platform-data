# Polymorphic type risk: rủi ro chọn kiểu đối tượng khi deserialization

> **Chương:** Deserialization  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Chủ đề:** Polymorphic type risk — khi một định dạng dữ liệu cho phép đầu vào quyết định kiểu lớp (class/type) được tạo trong bộ nhớ. Bài tập trung vào ranh giới **dữ liệu → lựa chọn kiểu/capability → khởi tạo đối tượng**, khả năng lạm dụng các cơ chế type metadata, cách thiết kế danh sách kiểu cho phép, mapping sang DTO, kiểm soát side effects và kiểm thử theo ngữ cảnh.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt deserialization thành **dữ liệu thuần** với deserialization **đa hình (polymorphic)** có chọn subtype, tạo instance hoặc gọi constructor/setter.
2. Giải thích vì sao cho client chọn tên class qua trường như `@class`, `$type`, `__type` hay YAML tag có thể mở rộng quyền từ dữ liệu sang **tập class và hành vi runtime**.
3. Nhận diện các hậu quả khả dĩ: type confusion, phá business logic, gadget-chain side effects, truy cập tài nguyên, mất toàn vẹn dữ liệu và trong điều kiện cụ thể có thể có code execution.
4. Dùng **DTO, discriminator nhỏ và enum/registry allowlist** thay vì nhận tên class tự do hoặc bật global default typing.
5. Cấu hình an toàn các cơ chế liên quan trong **Java/Jackson**, **.NET Newtonsoft.Json**, **System.Text.Json**, **Python/PyYAML/Pydantic** và TypeScript.
6. Hiểu giới hạn của schema validation, type allowlist, sealed classes, chữ ký dữ liệu, sandbox và API authentication.
7. Xây bộ kiểm thử chứng minh **unknown type không được khởi tạo**, input không có tác dụng phụ trước authorization, dữ liệu cũ không buộc phải bật deserializer nguy hiểm.
8. Review được cả nguồn đầu vào gián tiếp như message queue, database, cache, job payload, audit record và file import.

## 1. Từ deserialize dữ liệu sang instantiate đối tượng

**Serialization** biến một giá trị/đối tượng thành JSON, YAML, XML, binary hoặc định dạng khác để lưu và truyền. **Deserialization** đọc biểu diễn đó trở lại thành giá trị trong runtime.

Một ví dụ JSON chỉ mang dữ liệu:

```json
{
  "orderId": "ord-1001",
  "amountCents": 250000,
  "currency": "VND"
}
```

Ứng dụng có thể parse nó thành map/dictionary rồi validate ba trường trên. Nhưng nhiều ngôn ngữ hỗ trợ đa hình: một base class/interface như `PaymentMethod` có nhiều subtype. Deserializer cần quyết định **đối tượng cụ thể nào** sẽ được tạo.

Ví dụ có discriminator dùng cho nghiệp vụ:

```json
{
  "kind": "bank_transfer",
  "reference": "TRX-1001"
}
```

Trường `kind` có thể được dùng như một **giá trị enum** để chọn một trong các biến thể dữ liệu được thiết kế từ trước. Đây là ứng dụng hợp pháp của polymorphism.

Rủi ro xuất hiện khi cùng vai trò đó được nâng lên thành **tên class bất kỳ hoặc yêu cầu tạo loại object có capability vượt khỏi nhu cầu API**:

```json
{
  "@class": "com.example.internal.SomePrivilegedProcessor",
  "properties": {
    "example": "demo"
  }
}
```

Payload này **chỉ minh họa khái niệm type metadata**, không phải exploit thực thi. Vấn đề nằm ở việc nếu một deserializer chấp nhận dữ liệu quyết định class tùy ý, nó có thể instantiate một class **không thuộc schema nghiệp vụ cho endpoint**.

### 1.1. Một trường dữ liệu trở thành quyền điều khiển runtime

```mermaid
flowchart TD
    A["HTTP/queue/file: JSON hoặc YAML chưa tin cậy"] --> B["Deserializer nhận type metadata"]
    B --> C{"Type được chọn thế nào?"}
    C -->|"Tên class tùy ý"| D["Class loading/constructor/setter/runtime hooks"]
    C -->|"Enum + allowlist nhỏ"| E["DTO subtype được duyệt"]
    D --> F["Gadget/side effect/logic đặc quyền ngoài ý định"]
    E --> G["Field schema + authorization + business logic"]
```

Đây là một **ranh giới capability**: dữ liệu bình thường chỉ nên cung cấp giá trị. Một trường type tự do có thể khiến hệ thống lựa chọn cả **mã ứng dụng và các side effects** sẽ chạy trong quá trình dựng đối tượng.

### 1.2. Không đồng nhất mọi polymorphism với lỗ hổng

Đa hình không tự nguy hiểm. Ví dụ một cấu trúc chỉ cho đúng hai biến thể `card` và `bank_transfer`, có kiểu trường tĩnh, giới hạn depth và không kích hoạt side effect khi parse, có thể được xây an toàn.

Lỗ hổng cần xét **quyền điều khiển của input**, **tập class có thể tạo**, **hành vi các class**, **quá trình instantiate** và **hành động downstream**. Nói “dùng interface” hoặc “có trường kind” không đủ để kết luận có hoặc không có rủi ro.

## 2. Polymorphic deserialization hoạt động qua những cơ chế nào?

Một số thư viện cho phép:

- **Discriminator/property:** đọc `kind` rồi chọn subtype đã khai báo.
- **Type metadata:** đọc tên class/assembly/module trong `@class`, `@type`, `$type` hoặc property tương tự.
- **Default typing:** tự thêm/đọc type information cho nhiều field khai báo `Object`, abstract class hoặc interface.
- **YAML tags/object constructors:** tag xác định constructor hoặc loại object cần tạo.
- **XML type hints:** thông tin kiểu trong `xsi:type` hoặc cơ chế known-type/resolver.
- **Binary object graphs:** định dạng chứa metadata về class, version và reference graph.
- **Framework-specific mappers:** rule động map một field thành class được tìm theo tên.

Cùng một JSON string có thể có cách xử lý **rất khác nhau** giữa `JSON.parse` (trả object dữ liệu thông thường) và một object mapper được bật cơ chế instantiate arbitrary classes. Không nên nhìn JSON rồi đoán rủi ro nếu chưa biết **parser/deserializer thực tế**.

### 2.1. Type metadata là dữ liệu hay lệnh?

`{"kind":"card"}` trong một DTO schema cố định là **dữ liệu**; code server quyết định các nhánh cho phép. `{"@class":"..." }` được dùng để tìm class qua reflection và instantiate bất kỳ class nào là một **chỉ thị cấu trúc thực thi**.

Ranh giới nguy hiểm thường xuất hiện trong code:

```text
deserialize(rawInput, Object.class)
  -> đọc class name từ rawInput
  -> tìm class trong classpath/assembly/module
  -> tạo instance + gọi setter/constructor/hook
  -> ứng dụng tin object đã tạo là dữ liệu hợp lệ
```

Sự nguy hiểm có thể xảy ra **trước** bước business validation cuối cùng, bởi quá trình tạo object đã được thực hiện.

### 2.2. Điểm dễ bỏ qua: kiểu khai báo quá rộng

Một field được khai báo `Object`, `Any`, `Serializable`, `interface` hoặc base class không đồng nghĩa luôn tồn tại lỗi. Nhưng những field quá rộng thường buộc deserializer phải có cơ chế **xác định concrete type**, dẫn đến việc bật polymorphic metadata toàn cục.

Ví dụ về mô hình không nên áp dụng cho request body:

```java
// KHÔNG NÊN cho request JSON chưa tin cậy:
public final class JobRequest {
    public Object payload;
}
```

Một DTO có thể khai báo rõ:

```java
public record PaymentRequest(
    String kind,
    String reference,
    long amountCents
) {}
```

Phần mapping sau đó chỉ chọn các action/subtype được server định nghĩa. Để xử lý đa hình phức tạp vẫn có thể dùng sealed hierarchy/known subtypes, nhưng không mở arbitrary runtime type resolution.

## 3. Threat model: những yếu tố làm rủi ro tăng

Rủi ro không đến từ một ký tự đặc biệt trong JSON; nó đến từ sự kết hợp **untrusted input + dynamic type construction + capability**.

| Yếu tố | Câu hỏi khi audit | Hậu quả có thể |
|---|---|---|
| Nguồn đầu vào | Có nguồn nào từ client, partner, queue, DB import, cache không? | Không thể xem dữ liệu là trusted theo vị trí lưu. |
| Thư viện | Có bật default typing/type name handling/object tags không? | Mở rộng tập type có thể tạo. |
| Type selector | Input chọn enum hay class name/module/assembly? | Arbitrary type selection hoặc bypass allowlist. |
| Classpath/assembly | Những class nào tồn tại trong runtime? | Gadget surface phụ thuộc dependencies. |
| Constructors/setters | Deserializer có chạy hook với side effect? | I/O, thực thi hành vi, tài nguyên bị thay đổi trước validate. |
| Downstream dispatch | Có gọi `process()`/`execute()` trên object do data chọn? | Dữ liệu chọn capability nghiệp vụ. |
| Quyền tiến trình | Service có quyền file/network/DB gì? | Tăng impact nếu xảy ra hành động ngoài ý định. |
| Authentication | Caller đã đăng nhập chưa? | Authenticated user vẫn có thể gửi input nguy hiểm. |
| Giới hạn tài nguyên | Có giới hạn bytes, object graph, depth, cycles không? | DoS/resource exhaustion. |
| Logging/errors | Có phản chiếu type name/classpath/stack trace không? | Lộ cấu trúc và hỗ trợ thăm dò. |

### 3.1. Gadget chain và tác dụng phụ

**Gadget** là một class/method có sẵn trong application hoặc dependency mà trong bối cảnh deserialization không an toàn có thể bị sử dụng để tạo hành vi ngoài ý định. Một **gadget chain** là sự kết hợp nhiều hành vi, trong những điều kiện đặc thù có thể gây ảnh hưởng lớn.

Không cần biết một payload khai thác cụ thể để nhận diện lỗi thiết kế: **khi input được phép chọn class không liên quan nghiệp vụ và gọi khởi tạo/hook của nó, surface đã rộng hơn hợp đồng API**.

Không phải mọi class đều là gadget, và không phải mọi deserialization của type metadata đều dẫn tới RCE. Hậu quả phải được đánh giá theo **thư viện/version, dependency graph, quyền và đường thực thi thực tế**.

### 3.2. Side effect có thể xảy ra trước business logic

```mermaid
flowchart LR
    A["Input JSON"] --> B["Type resolver"]
    B --> C["Constructor/setters/hook"]
    C --> D["Business validate()"]
    D --> E["Authorize + execute"]
    C --> F["Side effect trước khi kiểm tra?"]
```

Nếu side effect đã xảy ra ở C, một lỗi `validate()` ở D **không thu hồi được** hành động đó. Vì vậy phòng vệ cần đặt **trước type resolution/instantiation**.

### 3.3. Object-type confusion khác business authorization

Dù deserializer chỉ cho subtype hợp lệ, một biến thể có thể đại diện hành động nhạy cảm như hoàn tiền, xóa dữ liệu hay gửi thông báo. **Allowed subtype** không có nghĩa người gọi được cấp quyền thực hiện action.

Cần kiểm tra **authentication, object-level authorization, tenant, role, scope và trạng thái nghiệp vụ** sau khi parse thành dữ liệu thuần nhưng **trước khi thực hiện side effect**.

## 4. Dấu hiệu code/config cần kiểm tra

### 4.1. Arbitrary class name từ JSON

```json
{
  "@class": "com.example.jobs.InternalMaintenanceJob",
  "taskId": "demo"
}
```

Nếu framework coi `@class` là tên class cần tạo, đây là vùng nguy cơ. Nhưng nếu parser chỉ coi nó là một trường text không dùng đến hoặc bị schema từ chối, payload trên **không tự thực thi**.

### 4.2. Global type metadata

Các tên API/config thường đáng audit:

- Jackson `activateDefaultTyping(...)`, `enableDefaultTyping(...)` (API cũ), `@JsonTypeInfo(use = Id.CLASS)`.
- Newtonsoft.Json `TypeNameHandling` khác `None`, đặc biệt khi dùng input chưa tin cậy.
- YAML loaders có object tags/constructors rộng, khác với safe scalar/map loaders.
- Java native `ObjectInputStream`, Python `pickle.loads` và nhiều object serializers binary.
- Serialization binder/resolver tùy biến dùng reflection hoặc tên class do client cung cấp.
- XML serializers có dynamic type/known-type rules quá rộng hoặc extension points tạo đối tượng tùy ý.

**Đọc đúng đường deserialize thực tế.** Một codebase có thể dùng JSON parser an toàn ở HTTP layer nhưng sau đó worker/caching component lại deserialize thành object graph với type metadata.

### 4.3. Dữ liệu ở DB, queue hoặc cache không đồng nghĩa trusted

Ví dụ luồng:

```text
Request -> lưu raw job payload vào database
        -> job worker đọc payload sau nhiều giờ
        -> deserialize vào interface base
        -> type metadata chọn implementation
        -> worker chạy với quyền mạnh hơn HTTP server
```

Đây là dạng **second-order unsafe deserialization**. Dữ liệu đã lưu vẫn giữ nguồn gốc chưa tin cậy. Worker cần cùng chính sách input, thậm chí nghiêm hơn nếu có capability mạnh hơn.

## 5. Nguyên tắc phòng vệ: data-first, không class-first

### 5.1. Thiết kế input schema như dữ liệu

Ví dụ domain có hai loại lệnh hiển thị, không cần tạo executable class từ JSON:

```json
{
  "kind": "email",
  "targetId": "contact-1001",
  "templateId": "welcome",
  "parameters": {
    "displayName": "Mai"
  }
}
```

Ở đây `kind` chỉ có thể là một enum nhỏ, `targetId` phải là identifier, `templateId` phải được chọn từ template registry và `parameters` có schema/giới hạn. **Không cho raw input chọn class handler, tên method hoặc template source.**

### 5.2. Explicit mapping từ discriminator sang DTO

```text
1. Nhận bytes theo giới hạn.
2. Parse thành map/JSON tree không tự instantiate arbitrary classes.
3. Validate object root và discriminator: enum được phép.
4. Validate schema riêng cho mỗi variant.
5. Chuyển thành DTO không có side effect.
6. Kiểm tra quyền/hạn mức/trạng thái với identity hiện tại.
7. Dispatch tới handler do ứng dụng khai báo tĩnh.
8. Ghi audit/event sau khi transaction hợp lệ.
```

Điều này giúp kiểm toán được chính xác **bao nhiêu kiểu/hành vi** có thể đi qua API.

### 5.3. Deny unknown type; không “fallback class”

Nếu input chứa `kind` không biết, hãy trả lỗi theo hợp đồng, ví dụ `UNSUPPORTED_KIND`. Không tự động tìm một class cùng tên hoặc dùng một `defaultImpl` có quyền rộng hơn. Nếu cần versioning, dùng schema version/compatibility mapping rõ.

### 5.4. Không nhận tên class/assembly trực tiếp

Một allowlist dưới dạng `allowedPackages = ["com.myapp."]` có thể quá rộng khi package chứa cả các class đặc quyền. **Allowlist nên gắn với danh sách concrete DTO type và đúng hành vi nghiệp vụ**, không dùng một namespace lớn làm proxy cho độ tin cậy.

### 5.5. Tách “parse” khỏi “execute”

Không gọi job handler ngay khi deserializer tạo object. Đường xử lý an toàn nên có:

- **Parse**: lấy giá trị thuần, không I/O bất ngờ.
- **Validate**: kiểm tra schema, field limits, enum, subtype.
- **Authorize**: kiểm tra role, tenant, object-specific permission.
- **Execute**: handler do server sở hữu thực hiện hành động có log/quota.

Đây cũng là nguyên tắc chung cho injection prevention: data không được tự biến thành lệnh, query, code hoặc **capability chọn class**.

## 6. Phân biệt polymorphic type risk với các lỗi gần kề

| Vấn đề | Đặc trưng | Ví dụ |
|---|---|---|
| Polymorphic unsafe deserialization | Input quyết định concrete type/constructor hoặc chain | `@class`/`$type` quyết định class |
| Mass assignment | Input ghi các field ngoài ý định trên **object type đã chọn** | `isAdmin=true` hoặc `status=approved` |
| Type confusion | Hệ thống hiểu nhầm shape/type hoặc contract giữa các thành phần | Object bị xử lý như subtype sai |
| Command injection | Data trở thành shell syntax/command structure | Ghép raw string vào `sh -c` |
| Template injection | Data bị compile thành template expression | `render_template_string(user_input)` |
| JSON parser DoS | Tài liệu quá lớn/sâu hoặc cycles/objects quá nhiều | Nested arrays quá lớn |
| Business authorization bypass | Người dùng thao tác object/action ngoài quyền | `refund` cho giao dịch của tenant khác |

Những lỗi này có thể **đồng thời xảy ra**. Ví dụ một payload dùng type selector để tạo một action được phép về mặt schema nhưng đồng thời cố đặt field `isAdmin`. Cần kiểm soát cả **variant allowlist**, **field schema**, **quyền nghiệp vụ** và **side effects**.


## 7. Java/Jackson: không bật default typing cho JSON chưa tin cậy

Jackson hỗ trợ polymorphic deserialization qua annotations, type identifiers, default typing và polymorphic type validators. Mục tiêu phòng vệ không chỉ “serializer có bảo mật”, mà là **không cho input chọn arbitrary classes trong classpath**.

### 7.1. Anti-pattern: global default typing

Mẫu cần tránh với request/queue input chưa tin cậy:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

// KHÔNG NÊN: bật default typing rộng cho dữ liệu ngoài.
// ObjectMapper mapper = new ObjectMapper();
// mapper.activateDefaultTyping(
//     permissivePolymorphicTypeValidator,
//     ObjectMapper.DefaultTyping.NON_FINAL
// );
// Object value = mapper.readValue(untrustedJson, Object.class);
```

Khi default typing cho phép type metadata chỉ định nhiều concrete classes, tập class có thể được instantiate sẽ tăng mạnh theo classpath/dependencies. Vấn đề không phải riêng tên method: **kiểu được cho phép và đối tượng sẽ được dựng** mới là ranh giới cần kiểm soát.

Jackson từng có API `enableDefaultTyping(...)` ở những bản cũ và API `activateDefaultTyping(...)` với `PolymorphicTypeValidator` ở các bản mới. Không nên đoán version và behavior từ ví dụ trên; phải audit config thực tế và documentation tương ứng khi triển khai.

### 7.2. Khi chỉ cần JSON DTO: không có type metadata

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

public record NotificationRequest(
    String kind,
    String contactId,
    String templateId
) {}

ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

// Input không được chọn class runtime; chỉ tạo đúng DTO.
NotificationRequest input =
    mapper.readValue(requestJson, NotificationRequest.class);
```

Trong bước tiếp theo:

- `kind` phải thuộc enum do server khai báo, ví dụ `email` hoặc `sms`.
- `contactId` là ID cần kiểm tra tồn tại và quyền, không cho phép tùy ý chọn người nhận.
- `templateId` phải lấy từ template registry được duyệt, không compile dữ liệu thành template source.
- Giới hạn độ dài các field, JSON bytes/depth và tốc độ request.
- Đảm bảo record constructors/custom deserializers không được dùng cho side effects; DTO nên là giá trị thuần.

**Lưu ý:** `FAIL_ON_UNKNOWN_PROPERTIES` từ chối các field dư theo hợp đồng, nhưng không tự ngăn arbitrary type loading nếu một mapper khác trong pipeline bật global default typing.

### 7.3. Khi thật sự cần polymorphism: explicit subtype allowlist

Ví dụ interface có đúng hai variants đã được ứng dụng định nghĩa:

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
        value = EmailInput.class, name = "email"
    ),
    @JsonSubTypes.Type(
        value = SmsInput.class, name = "sms"
    )
})
public sealed interface NotificationInput
    permits EmailInput, SmsInput {
}

public record EmailInput(
    String contactId,
    String templateId
) implements NotificationInput {
}

public record SmsInput(
    String contactId,
    String message
) implements NotificationInput {
}
```

Sử dụng một mapper **không bật default typing**:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
mapper.enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE);

NotificationInput input =
    mapper.readValue(requestJson, NotificationInput.class);
```

JSON:

```json
{
  "kind": "email",
  "contactId": "contact-1001",
  "templateId": "welcome"
}
```

Thiết kế này giúp type resolver chọn **chỉ các class đã đăng ký bằng tên nghiệp vụ**. Một JSON chứa `"kind":"com.example.internal.AdminJob"` sẽ không trở thành yêu cầu load class bằng tên: giá trị đó **không nằm trong tập discriminator được hỗ trợ**.

**Điểm quan trọng khi review:**

1. `Id.NAME` với subtype registration cụ thể khác với `Id.CLASS` hoặc `Id.MINIMAL_CLASS` vốn đưa tên class vào biểu diễn dữ liệu.
2. `@JsonSubTypes`/sealed hierarchy thu hẹp tập lựa chọn; **không tự xác minh** field value, tenant, role hoặc các downstream operations.
3. Không khai báo một subtype có constructor, setter hoặc custom deserializer thực hiện network/file/DB actions khi input còn chưa được validate/authorize.
4. Tập subtype phải **đủ nhỏ cho đúng endpoint**, không phải mọi class trong namespace ứng dụng.
5. Cần test unknown discriminator, missing discriminator, object shape mismatch, unknown fields và default implementation behavior.
6. Nếu polymorphic type xuất hiện ở nhiều API, hãy kiểm tra từng nơi sử dụng cùng base type; việc được phép ở một đường không có nghĩa được phép ở mọi đường.

### 7.4. Những cách cấu hình dễ làm mất allowlist

Các pattern nên cảnh giác:

- `@JsonTypeInfo(use = JsonTypeInfo.Id.CLASS)` với dữ liệu không tin cậy.
- `@JsonTypeInfo(use = JsonTypeInfo.Id.MINIMAL_CLASS)`, dù metadata ngắn hơn vẫn có thể liên quan tên class.
- Chuyển `Id.NAME` sang custom resolver phản chiếu mọi class hoặc tìm class từ tên input.
- Bật default typing globally rồi hy vọng annotations của một vài DTO chặn được tất cả.
- Đặt subtype `defaultImpl` quá rộng để “cứ parse được” khi gặp kind lạ.
- Đăng ký subtype có side-effecting constructor/setters.
- Dùng `PolymorphicTypeValidator` với regex/package prefix quá rộng và coi đó là tương đương danh sách type cụ thể.

### 7.5. Nếu legacy cần một số type metadata

Có hệ thống cũ đã lưu JSON kèm class type. Việc migrate an toàn có thể:

1. Xác định **đúng tập legacy types** đã từng được lưu.
2. Đọc dữ liệu bằng một migration parser có quyền hạn chế, không kết nối DB đặc quyền/network rộng.
3. Map **chính xác từng legacy discriminator** sang DTO mới theo bảng tĩnh.
4. Validate record trước khi chuyển đổi/ghi.
5. Ghi lại dưới schema version mới chứa discriminator nghiệp vụ, không chứa FQCN.
6. Sau migration, vô hiệu hóa general type name resolution.
7. Test payload có unknown type bị từ chối **trước khi instantiate bất kỳ class ngoài allowlist**.

Không nâng quyền deserializer production chỉ vì một số record cũ có type metadata.

## 8. Newtonsoft.Json (.NET): tránh `TypeNameHandling` trên dữ liệu ngoài

`Newtonsoft.Json` (Json.NET) có setting `TypeNameHandling` cho việc serialize/deserialize type metadata. Với input JSON không tin cậy, **tránh các chế độ khác `None` trừ khi đã có thiết kế giới hạn type rất chặt và được xác minh**.

### 8.1. Đường deserialize DTO đơn giản

```csharp
using Newtonsoft.Json;

public sealed class NotificationRequest
{
    public string Kind { get; set; } = "";
    public string ContactId { get; set; } = "";
    public string TemplateId { get; set; } = "";
}

var settings = new JsonSerializerSettings
{
    TypeNameHandling = TypeNameHandling.None,
    MissingMemberHandling = MissingMemberHandling.Error,
    MaxDepth = 32
};

NotificationRequest? value =
    JsonConvert.DeserializeObject<NotificationRequest>(
        requestJson, settings
    );

if (value is null)
{
    throw new ArgumentException("Invalid request");
}

// Phải validate enum, độ dài, object-level authorization.
```

`TypeNameHandling.None` ngăn cơ chế type-name metadata của Json.NET chọn arbitrary types trong thiết lập chung. Nhưng cần tiếp tục kiểm tra:

- Property-level settings hoặc attributes có thể override hành vi trong một số trường hợp.
- Custom converters/resolvers có thể tự lựa chọn type dựa trên input.
- DTO fields vẫn có thể bị mass assignment; `MissingMemberHandling.Error` chỉ là kiểm soát shape.
- Giới hạn bytes từ request trước khi parse; `MaxDepth` là giới hạn riêng của parser, không thay body limit.
- Deserializing vào một type cụ thể không thay business authorization.

### 8.2. Anti-pattern: bật `TypeNameHandling.All` cho convenience

```csharp
// KHÔNG NÊN dùng với request payload chưa tin cậy:
// var settings = new JsonSerializerSettings
// {
//     TypeNameHandling = TypeNameHandling.All
// };
// var obj = JsonConvert.DeserializeObject<object>(
//     incomingJson, settings
// );
```

Một serializer được phép resolve type theo `$type` có thể instantiate các class ngoài domain DTO nếu cấu hình không giới hạn nghiêm ngặt. Tùy class assembly và version, kết quả có thể nghiêm trọng.

### 8.3. Binder không phải vé thông hành cho arbitrary type resolution

Một `ISerializationBinder` custom có thể giúp map tên type metadata legacy sang một tập type được duyệt, nhưng phải:

- Chỉ trả về **exact class allowlist**, không tìm loại theo namespace prefix tùy ý.
- Không tự tải assembly/module theo input.
- Không áp `Type.GetType(userString)` kiểu tự do.
- Kiểm tra cả generic/nested types và subtype registration.
- Không cho các type được duyệt có side-effecting deserialization hooks.
- Test missing/unknown type, version mismatch và fallback behavior.

Với API mới, lựa chọn đơn giản nhất vẫn là `TypeNameHandling.None` + DTO/explicit discriminator mapping.

## 9. System.Text.Json: polymorphism qua metadata được khai báo

`System.Text.Json` mặc định parse các object theo kiểu đích cụ thể và không tự chọn arbitrary CLR class chỉ vì JSON có một `$type` string. Ở các phiên bản .NET hỗ trợ các annotation polymorphism (chẳng hạn .NET 7+), có thể khai báo derived types cụ thể.

### 9.1. Ví dụ registry kiểu bằng attributes

```csharp
using System.Text.Json;
using System.Text.Json.Serialization;

[JsonPolymorphic(TypeDiscriminatorPropertyName = "kind")]
[JsonDerivedType(typeof(EmailNotification), "email")]
[JsonDerivedType(typeof(SmsNotification), "sms")]
public abstract class NotificationInput
{
    public string ContactId { get; set; } = "";
}

public sealed class EmailNotification : NotificationInput
{
    public string TemplateId { get; set; } = "";
}

public sealed class SmsNotification : NotificationInput
{
    public string Message { get; set; } = "";
}

var options = new JsonSerializerOptions
{
    PropertyNameCaseInsensitive = false,
    MaxDepth = 32
};

NotificationInput? item =
    JsonSerializer.Deserialize<NotificationInput>(
        requestJson, options
    );

if (item is null)
{
    throw new JsonException("Empty notification");
}
```

Đây là kiểu **known-subtype mapping**; `"kind":"email"` và `"kind":"sms"` tương ứng class được khai báo. Không có quy tắc tự động hiểu một giá trị bất kỳ là tên CLR class cần tìm.

**Lưu ý thực tế:**

- Hành vi discriminator unknown/missing, derived types không đăng ký và fallback có thể được tùy chỉnh qua options/attributes/converters; cần test **chính config và phiên bản** triển khai.
- Deserialize chỉ tạo DTO; không nên gửi email/SMS trong setter, constructor hoặc custom converter.
- Sau parse phải validate `ContactId`/`TemplateId`/`Message`; hạn chế length và kiểm tra đúng người nhận/tenant.
- Nếu một custom `JsonConverter` dùng reflection để khởi tạo arbitrary type theo `kind`, nó có thể **bỏ qua lợi ích** của known derived-type annotations.
- Giới hạn depth và request bytes, không coi typed deserialization là chống mọi DoS.

### 9.2. Với API ít variant, manual switch thường dễ kiểm toán

Một endpoint có đúng hai loại lệnh có thể parse `JsonDocument`/`JsonElement`, kiểm tra discriminator rồi deserialize vào **hai concrete DTO classes cố định**. Cách này giảm phụ thuộc reflection/polymorphic config phức tạp và cho phép định nghĩa chính xác schema của từng variant.

Không bắt buộc phải dùng polymorphic framework feature chỉ vì domain có base interface.

## 10. TypeScript/JavaScript: `JSON.parse` khác với dynamic class construction

`JSON.parse` thông thường trả về các object/array/primitive dữ liệu JavaScript. Một field `"className"` trong JSON **không tự tạo instance class đó**.

Rủi ro phát sinh khi code biến string thành lựa chọn constructor hoặc method:

```ts
// KHÔNG NÊN: user input quyết định class/constructor.
const value = JSON.parse(inputJson);
const Constructor = (globalThis as any)[value.className];
const task = new Constructor(value.options);
task.run();
```

Đoạn minh họa cho thấy **lựa chọn capability từ global object**, không phải `JSON.parse` tự gây code execution. Vấn đề còn bao gồm prototype pollution/mass assignment nếu sau đó code merge input tùy ý, nhưng đó là lớp rủi ro khác.

### 10.1. Parse JSON thành unknown, rồi validate

Trong TypeScript, viết `const value = JSON.parse(raw) as TrustedRequest` **không thực hiện runtime validation**. `as` chỉ tác động type checker, không kiểm soát bytes hay class.

Thiết kế đơn giản:

```ts
type EmailInput = {
  kind: "email";
  contactId: string;
  templateId: string;
};

type SmsInput = {
  kind: "sms";
  contactId: string;
  message: string;
};

type NotificationInput = EmailInput | SmsInput;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function parseNotification(rawJson: string): NotificationInput {
  const raw: unknown = JSON.parse(rawJson);

  if (!isRecord(raw)) {
    throw new Error("Invalid request");
  }

  if (typeof raw.contactId !== "string" ||
      raw.contactId.length < 1 ||
      raw.contactId.length > 80) {
    throw new Error("Invalid contact ID");
  }

  if (raw.kind === "email") {
    if (typeof raw.templateId !== "string" ||
        raw.templateId.length > 80 ||
        raw.templateId.length === 0) {
      throw new Error("Invalid template ID");
    }
    return {
      kind: "email",
      contactId: raw.contactId,
      templateId: raw.templateId,
    };
  }

  if (raw.kind === "sms") {
    if (typeof raw.message !== "string" ||
        raw.message.length > 500 ||
        raw.message.length === 0) {
      throw new Error("Invalid message");
    }
    return {
      kind: "sms",
      contactId: raw.contactId,
      message: raw.message,
    };
  }

  throw new Error("Unsupported kind");
}
```

### 10.2. Dispatch handler qua switch/registry cố định

```ts
async function executeNotification(
  input: NotificationInput,
  identity: Identity
): Promise<void> {
  // Kiểm tra actor và quyền với đúng contact trước side effect.
  const contact = await requireAuthorizedContact(
    identity,
    input.contactId
  );

  switch (input.kind) {
    case "email":
      await sendApprovedEmailTemplate(contact, input.templateId);
      return;
    case "sms":
      await sendMessageWithQuota(contact, input.message);
      return;
  }
}
```

`Identity` và các hàm `requireAuthorizedContact`/`sendApprovedEmailTemplate`/`sendMessageWithQuota` là abstractions để minh họa **validation → authorization → execute**, không phải code hoàn chỉnh có thể copy chạy ngay.

Lưu ý rằng `contactId` không phải bằng chứng quyền; dù `kind` nằm trong allowlist, backend vẫn phải kiểm tra quyền để tránh gửi thông báo tới contact của tenant khác.

### 10.3. Không truy cập `handlers[input.kind]` khi key chưa được validate

Một object registry với known keys thường hữu ích, nhưng JavaScript object/property lookup còn có prototype chain và một số key đặc biệt. Nếu dùng registry:

- Đảm bảo `kind` đã được kiểm tra **enum**.
- Dùng `switch` hoặc `Map` chứa key tĩnh; tránh tra constructor từ `globalThis`, `window` hoặc container DI.
- Không `Object.assign` raw JSON vào object có methods/capabilities.
- Không dùng `eval`, `new Function` hoặc dynamic import theo user type string.
- Không ghi nhớ rằng “đã parse JSON” như bằng chứng object đã được runtime validate.

## 11. Khả năng lựa chọn type cần gắn với phạm vi endpoint

Ngay cả khi toàn ứng dụng định nghĩa nhiều subtype, **mỗi endpoint có thể chỉ cho một tập nhỏ**.

Ví dụ các luồng:

| Luồng | Variant hợp lệ | Variant cần từ chối dù tồn tại trong codebase |
|---|---|---|
| User tự gửi notification | `email`, `sms` trong quota | `system_broadcast`, `admin_job` |
| Scheduled internal worker | Các task đã được ký và đăng ký | Class name từ raw queue payload |
| Import report | `csv`, `xlsx` theo permissions | Plugin loader hoặc executable job |
| Admin settings | Một tập settings DTO chuyên dụng | Arbitrary application service object |

Thiết kế một base class `Job` chung cho cả `UserNotification` và `PrivilegedMaintenance`, rồi cho mọi API deserialize vào `Job`, sẽ làm tăng blast radius. Một **allowlist subtype theo route/role/nguồn** dễ kiểm soát hơn một global registry chứa tất cả loại job.


## 12. Python: phân biệt dữ liệu YAML với object graphs

Python hỗ trợ các định dạng có khả năng dựng đối tượng tùy ý. Nguyên tắc quan trọng: **đầu vào bên ngoài chỉ nên trở thành giá trị dữ liệu được validate**, không phải instructions để khôi phục class/hook runtime.

### 12.1. `yaml.safe_load` và giới hạn của nó

```yaml
kind: email
contactId: contact-1001
templateId: welcome
```

Có thể parse thành mapping và kiểm tra schema:

```python
import yaml

VALID_KINDS = {"email", "sms"}

def parse_notification_yaml(text: str) -> dict:
    if not isinstance(text, str) or len(text) > 100_000:
        raise ValueError("Invalid input length")

    # Không dùng unsafe object-capable loader.
    data = yaml.safe_load(text)

    if not isinstance(data, dict):
        raise ValueError("Expected a mapping")
    if data.get("kind") not in VALID_KINDS:
        raise ValueError("Unsupported notification kind")
    return data
```

`yaml.safe_load` tránh các Python-specific object constructors của loader không an toàn, nhưng **không tự** xác minh field schema, object-level authorization, giới hạn độ sâu/complexity hoặc logic downstream. Một YAML parser cũng có thể tiêu tốn tài nguyên khi gặp input sâu/lớn; cần quota và test.

### 12.2. Tránh object tags/constructors rộng

Một YAML tag có thể mô tả kiểu object thay vì một scalar/map dữ liệu:

```yaml
# Ví dụ cú pháp tag, không phải payload khai thác.
kind: !!python/name:example.module.SomeClass
```

Không dùng loader cho phép người gửi yêu cầu khởi tạo bất kỳ Python class. Với `yaml.load`, behavior phụ thuộc tham số `Loader` và phiên bản, nên phải audit **loader thực tế** chứ không đánh giá theo tên hàm. Nếu cần một YAML tag nghiệp vụ, map tag bằng registry **exact safe DTO types** và không thực hiện side effects khi parse.

### 12.3. `pickle` nguy hiểm hơn metadata trong JSON

`pickle` là Python object serialization protocol, không phải định dạng dữ liệu trao đổi an toàn với client. Unpickle bytes không tin cậy có thể thực thi các hook/hành vi ngoài ý định.

```python
import pickle

# KHÔNG NÊN:
# obj = pickle.loads(request_body)
```

Không có giải pháp phổ quát bằng regex xóa vài class names/opcodes khỏi pickle. Dùng JSON/Protobuf hoặc data protocol có schema cho dữ liệu ngoài, và hạn chế capabilities của worker. Một pickle từ DB/cache/queue cũng không tự trusted nếu source đã bị user hoặc producer khác kiểm soát.

### 12.4. Pydantic v2 discriminated unions

Một cách chọn hai data variants bằng `Literal` thay vì tên class từ input:

```python
from typing import Annotated, Literal, Union
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

class EmailInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["email"]
    contact_id: str = Field(min_length=1, max_length=80)
    template_id: str = Field(min_length=1, max_length=80)

class SmsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["sms"]
    contact_id: str = Field(min_length=1, max_length=80)
    message: str = Field(min_length=1, max_length=500)

Input = Annotated[
    Union[EmailInput, SmsInput],
    Field(discriminator="kind"),
]

validated = TypeAdapter(Input).validate_python({
    "kind": "email",
    "contact_id": "contact-1001",
    "template_id": "welcome",
})
```

Framework chọn các DTO developer khai báo, không tìm class theo raw user string. Tuy nhiên, validators và custom types vẫn chạy code; tránh truy cập network/DB hoặc gọi business actions trong validation, đặc biệt **trước khi xác thực quyền người gửi**.

## 13. XML, Java native và .NET binary serialization

### 13.1. XML `xsi:type` có ngữ nghĩa schema

```xml
<notification
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
  xsi:type="EmailNotification">
  <contactId>contact-1001</contactId>
</notification>
```

`xsi:type` có thể được XML schema/serializer dùng để xác định known derived type. Không phải XML parser nào cũng instantiate arbitrary runtime class từ giá trị này. Rủi ro phụ thuộc **known-type registry, custom type resolver, XML schema** và application code sau đó.

Kiểm tra cả hai ranh giới **độc lập**:

- **XXE/XML resource resolution:** DTD, external entities, XInclude/XSLT/XSD URI loading.
- **Polymorphic deserialization:** input chọn type/constructor/converter hoặc handler nào.

Tắt DTD không tự giới hạn `xsi:type`; giới hạn derived types không tự ngăn XXE.

### 13.2. Java native `ObjectInputStream`

Java object serialization có thể khôi phục object graphs, tham chiếu và callback/hook theo class. Không nên dùng `ObjectInputStream` trên bytes chưa tin cậy khi có thể chọn data protocol có schema.

Trong hệ thống legacy, `ObjectInputFilter` có thể giới hạn classes/depth/references/bytes nếu được cấu hình đúng; đây là một **lớp giảm rủi ro**, không phải lý do để cho arbitrary classes qua filter. Không dùng allowlist package rộng chỉ vì một số class cùng namespace.

### 13.3. .NET legacy object serializers

Một số binary serializers trong .NET cũ có khả năng dựng CLR object graph theo type metadata. `BinaryFormatter` là ví dụ công nghệ legacy không phù hợp với dữ liệu chưa tin cậy và đã bị .NET hiện đại hạn chế/loại bỏ tùy runtime. Đừng bật lại nó để sửa lỗi tương thích; cần migration sang JSON/Protobuf/data-only formats với schema và review bảo mật.

### 13.4. Protobuf, Avro và các schema-driven protocols

Một `oneof` trong Protobuf hoặc schema union có thể giới hạn lựa chọn **biến thể dữ liệu**. Điều này tốt hơn arbitrary class names, nhưng không thay:

- Authentication, object/tenant authorization.
- Validation field lengths/ranges.
- Rate, byte/depth/collection limits.
- Kiểm tra handler có side effects.
- Hạn chế dynamic type URL/registry nếu protocol hoặc code hỗ trợ.

Không nhầm “parse đúng schema” với “action được phép”.

## 14. Trust boundary qua queue, database, cache và SDK

Dữ liệu được lưu/đưa qua infrastructure không có nghĩa là hoàn toàn trusted. Một queue message có thể chứa content do API khác thu nhận, rồi được một worker có quyền mạnh hơn xử lý.

```mermaid
flowchart TD
    A["HTTP client chưa tin cậy"] --> B["Lưu raw payload"]
    B --> C["Database / queue / cache"]
    C --> D["Worker deserialize với type metadata"]
    D --> E{"Tập type được chọn?"}
    E -->|"Arbitrary class names"| F["Constructor/hook có capability"]
    E -->|"Schema + allowlist"| G["DTO, validate, authorize"]
    G --> H["Server-owned handler"]
```

### 14.1. Mỗi đường deserialize phải có policy riêng

- HTTP endpoint có thể parse JSON thành DTO nhưng worker lại bật default typing.
- Một cache loader có thể deserialize đối tượng theo tên class lưu trong record.
- Một SDK tích hợp có converter cho custom `type` hoặc `class` và tự tạo handler.
- Một plugin system có thể mở rộng registry khi plugin mới được cài; phải kiểm soát **ai được đăng ký type**.
- Log/event replay có thể dùng legacy serializers đã bị loại khỏi HTTP path.

Đừng kết luận hệ thống an toàn chỉ vì **một** `ObjectMapper` được cấu hình chặt. Cần kiểm kê mọi điểm parse object graph.

### 14.2. Chữ ký webhook/queue ACL chưa thay type allowlist

HMAC xác thực webhook có thể chứng minh payload do đối tác có khóa gửi và không bị sửa trên đường truyền; nó **không cấp quyền cho đối tác tạo arbitrary application objects**. Queue ACL cũng chỉ hạn chế người có thể publish, không tự kiểm soát subtype/capability trong payload.

### 14.3. Dead-letter thay vì fallback

Khi worker gặp unknown `kind`, không thử lại bằng một deserializer cho phép global type names. Đưa vào dead-letter queue với error code/schema version và metadata tối thiểu, không log raw content nhạy cảm hay retry vô hạn.

Một pipeline nên được thiết kế:

```text
Parse data-only event
  -> validate schema version + type discriminator
  -> reject unknown subtype
  -> recheck tenant / object permissions
  -> idempotency + quota
  -> execute known handler
  -> audit minimal metadata
```

### 14.4. Side effects của deserializer không được trả qua controller

Nếu constructor hoặc custom converter đã gửi network request khi deserialize, việc controller trả 400 sau đó không thu hồi side effect. **Không đặt business action trong object creation/validation hooks** và chạy serializer trong môi trường quyền hạn chế khi buộc xử lý dữ liệu legacy.

## 15. Versioning và migration mà không bật arbitrary class loading

### 15.1. Dùng schema version và discriminator nghiệp vụ

```json
{
  "schemaVersion": 2,
  "kind": "email",
  "contactId": "contact-1001",
  "templateId": "welcome"
}
```

`schemaVersion` và `kind` nên là các giá trị được server hỗ trợ, không phải FQCN. Class name/assembly names dễ thay đổi khi refactor code và tạo áp lực mở **fallback reflective resolver**.

### 15.2. Chuyển dữ liệu cũ qua mapping chính xác

Ví dụ legacy record:

```json
{
  "@class": "com.example.v1.EmailJob",
  "contactId": "contact-1001",
  "template": "welcome"
}
```

Không deserialize `com.example.v1.EmailJob` thành class. Hãy parse JSON tree/data thuần, rồi đối chiếu literal string với bảng mapping đã duyệt:

```text
"com.example.v1.EmailJob" -> { schemaVersion: 2, kind: "email" }
"com.example.v1.SmsJob"   -> { schemaVersion: 2, kind: "sms" }
mọi class name khác        -> reject/quarantine
```

Các trường data được validate lại và chuyển sang DTO mới. Tool migration nên được chạy với quyền file/network/DB tối thiểu, có audit, test unknown types, quota và rollback. **Mapping string không phải dynamic class loading**.

### 15.3. Unknown subtype phải có hành vi nhất quán

- HTTP API: 400/422 với code như `UNSUPPORTED_KIND`.
- Queue: dead-letter và alert metadata, không execute.
- Database migration: quarantine record, không tự instantiate class lạ.
- Cache: cache miss/invalidate an toàn, không đổi sang unsafe decoder.
- SDK: adapter từ chối type ngoài contract.

Không dùng `defaultImpl` hoặc handler fallback có quyền rộng để “chạy được hết dữ liệu cũ”.

### 15.4. Đổi thư viện là đổi boundary

Nâng version Jackson/Newtonsoft/Pydantic, thay serializer, thêm custom converter hoặc plugin có thể làm thay đổi tập subtype nhận được. Mỗi lần cập nhật phải xác minh:

1. Unknown type vẫn bị chặn.
2. Không có class name/assembly name chưa được khai báo trong public protocol.
3. Không xuất hiện default typing toàn cục không chủ đích.
4. Không làm validator/constructor mới có side effect.
5. Không tự mở thêm subtype ở endpoint có quyền yếu hơn.
6. Schema version và compatibility mapping đúng hợp đồng.


## 16. Case study: thông báo đa kênh do API nhận rồi đưa vào worker

Một ứng dụng có tính năng gửi thông báo cho contact thuộc cùng tenant. Endpoint nhận JSON và ghi job vào queue. Có hai loại job hợp lệ:

- `email`: dùng template ID thuộc allowlist.
- `sms`: dùng message text có giới hạn độ dài.

Hệ thống cũng có các class nội bộ như `AdminMaintenanceJob`, `ExportAllCustomersJob` và `WebhookSyncJob`, nhưng **đây không phải loại job mà user API được phép khởi chạy**.

### 16.1. Thiết kế nguy hiểm

```java
// Pseudocode không an toàn:
Object job = mapperWithBroadDefaultTyping.readValue(
    requestBody, Object.class
);
queue.send(job);
```

Worker:

```java
// Pseudocode không an toàn:
Object job = legacyDeserialize(messageBytes);
((Runnable) job).run();
```

Nếu type metadata từ request quyết định class và worker dùng quyền rộng hơn HTTP server, một user có thể tác động tới tập code được instantiate/dispatch. Ngay cả khi không có gadget chain dẫn đến RCE, việc chọn một **job class ngoài hợp đồng** vẫn có thể gây lỗi quyền và business integrity.

### 16.2. Đề xuất phân lớp an toàn

```mermaid
flowchart TD
    A["Request JSON + auth"] --> B["Body size/rate limit"]
    B --> C["Parse data-only JSON tree"]
    C --> D["Schema version + kind enum"]
    D --> E["Validate variant DTO"]
    E --> F["Authorize contact/template/tenant"]
    F --> G["Publish bounded data-only event"]
    G --> H["Worker validate schema + kind lại"]
    H --> I["Idempotency + rate quota"]
    I --> J["Handler registry cố định"]
    D --> X["Unknown type: 4xx không side effect"]
    H --> Y["Bad event: dead letter"]
```

Không serialize một class instance có thể mang DB connection, method, injected service hoặc các runtime hooks vào queue. Message nên chứa **chỉ các field dữ liệu cần thiết**.

### 16.3. Contract event được phép

```json
{
  "schemaVersion": 1,
  "kind": "email",
  "jobId": "job-1001",
  "tenantId": "tenant-42",
  "contactId": "contact-1001",
  "templateId": "welcome"
}
```

**Cảnh báo quyền:** `tenantId` trong event phải bắt nguồn từ identity/producer đáng tin đã được xác minh, không lấy nguyên từ request rồi tin luôn. Consumer cần xác thực producer/trust boundary và có thể kiểm tra lại scope quyền, đặc biệt nếu queue có nhiều producer.

### 16.4. Các rule trong DTO

| Variant | Field cho phép | Điều kiện validate |
|---|---|---|
| `email` | `kind`, `contactId`, `templateId` | `kind` literal; contact thuộc tenant; template ID allowlist; quota. |
| `sms` | `kind`, `contactId`, `message` | Text length/charset policy; contact thuộc tenant; quota. |
| Bất kỳ khác | Không | Từ chối; không tìm class theo tên. |

Phải phân biệt **trường `kind` hợp lệ về schema** với **quyền thực thi hành động**. Ví dụ user có quyền xem contact không chắc có quyền gửi SMS; handler vẫn phải enforce role/feature flag/quota.

### 16.5. Không bao giờ chạy side effect trong constructor

Một số code cố “tiện” để constructor tự gửi email:

```java
// KHÔNG NÊN trong DTO nhận từ deserializer:
public final class EmailCommand {
    public EmailCommand(String target, String template) {
        // Không gửi email ngay trong constructor.
        // mailService.send(target, template);
    }
}
```

Chỉ tạo data object trong parse. Hành động được thực hiện sau khi **field validation, authorization, idempotency, rate limits** hoàn tất. Một constructor side-effecting có thể chạy trước cả khi server biết subtype đó có hợp lệ hay không.

### 16.6. Lỗi và logging

Input chứa unknown type nên trả một public error:

```json
{
  "code": "UNSUPPORTED_NOTIFICATION_KIND",
  "message": "Loại thông báo không được hỗ trợ.",
  "requestId": "req-demo-001"
}
```

Không trả classpath, assembly names, danh sách “gadget” hoặc raw exception stack trace. Log/audit ở kênh có quyền có thể ghi `requestId`, schema version, actor ID, phase và code; không log nguyên payload có message text, token hoặc contact PII khi không cần.

## 17. Ma trận kiểm thử polymorphic type risk

Mục tiêu test là **unknown/unapproved type không được instantiate, không thực thi side effects, không làm mất ranh giới quyền và không tạo DoS**. Dùng các subtype giả vô hại trong test harness; không cần payload exploit thực thi hệ điều hành.

| Nhóm | Input hoặc cấu hình | Kỳ vọng |
|---|---|---|
| Valid email subtype | `kind=email` và schema hợp lệ | DTO email được tạo, chưa có side effect trước authz. |
| Valid SMS subtype | `kind=sms` và schema hợp lệ | DTO SMS được tạo, đúng giới hạn field. |
| Missing discriminator | Không có `kind` | 4xx/validation error; không default đặc quyền. |
| Unknown discriminator | `kind=admin_job` | Reject; không fallback/dynamic class lookup. |
| Fully qualified class name | `kind=com.example.AdminJob` | Không load class chỉ vì string này. |
| Jackson `@class` | Input chứa arbitrary `@class` | Không kích hoạt default typing ở API đã harden. |
| Newtonsoft `$type` | Field chỉ định CLR type ngoài contract | Không instantiate type từ metadata. |
| Nested type metadata | Một object lồng có `@class`/`$type` | Không được bypass ở nested field. |
| Extra fields | `isAdmin`, `overrideTenant` | Bị từ chối hoặc bỏ qua có kiểm soát; không mass assignment. |
| Wrong field type | Array thay string hoặc object thay ID | Parse/schema validation từ chối. |
| Null/empty | `null`, object rỗng, empty string | Không chạy default handler. |
| Duplicate discriminator | Hai property `kind` khác nhau | Parser/policy xử lý nhất quán, test trên thư viện đích. |
| Case variant | `Email`, `EMAIL` | Không vô ý nới allowlist vì case handling. |
| Numeric discriminator | `kind=1` | Chỉ nhận nếu contract định nghĩa rõ; tránh implicit coercion. |
| Version mismatch | `schemaVersion` không hỗ trợ | 4xx/dead-letter, không legacy unsafe fallback. |
| Constructor side effect | Test subtype có instrumentation | Counter I/O vẫn bằng 0 trước authorization. |
| Custom converter | Converter resolve type tùy ý | Chỉ exact DTO registry được phép. |
| Package-prefix allowlist | Một class mới được thêm vào package | Không tự trở thành subtype của user endpoint. |
| Worker queue | Dữ liệu đến từ producer khác | Consumer validate lại; không tin arbitrary type. |
| Cache record | Cache chứa object metadata lạ | Reject/invalidate; không unpickle/unsafe decode. |
| YAML tag | Object-tag ngoài `safe_load` | Không khởi tạo Python object. |
| Python pickle | Untrusted serialized bytes | Không gọi `pickle.loads` ở đường ngoài. |
| XML type hint | `xsi:type` ngoài known schema | Không tạo arbitrary class/type. |
| XML XXE | XML có DOCTYPE/entity ngoài | Resource policy độc lập, không resolve file/URL. |
| Oversized JSON/YAML | Bytes vượt limit | Từ chối trước parse, không buffer vô hạn. |
| Deep/large graph | Nhiều nested object/collection | Quota depth/nodes/CPU/RAM/timeout áp dụng. |
| Cross-tenant contact | Contact ID của tenant khác | Authorization từ chối, không gửi thông báo. |
| Unauthorized SMS | User chỉ có quyền email | Không dispatch SMS handler. |
| Double submit/replay | Cùng `jobId` nhiều lần | Idempotency và quota hoạt động. |
| Logging/error | Type metadata có path/PII | Public response không phản chiếu dữ liệu nhạy cảm. |

### 17.1. Test unknown type với Jackson (JUnit)

Giả sử `NotificationInput` chỉ có `email` và `sms` được khai báo như mục 7:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.exc.InvalidTypeIdException;

class NotificationTypeTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void unknownDiscriminatorIsRejected() {
        String json = """
            {
              "kind": "admin_job",
              "contactId": "contact-1001"
            }
            """;

        assertThrows(
            InvalidTypeIdException.class,
            () -> mapper.readValue(json, NotificationInput.class)
        );
    }
}
```

Test này xác nhận một hành vi của mapper/annotations đã chọn. Nó **không chứng minh** một mapper khác bật default typing không tồn tại, và không xác nhận side effects của subtype constructors hoặc worker pipeline. Cần test chính application integration.

### 17.2. Test TypeScript về không thực thi handler

```ts
import assert from "node:assert/strict";

let executed = 0;

function dispatchForTest(raw: string) {
  const value = parseNotification(raw); // data-only validator

  switch (value.kind) {
    case "email":
    case "sms":
      executed += 1;
      break;
  }
}

assert.throws(() => {
  dispatchForTest(JSON.stringify({
    kind: "admin_job",
    className: "ExamplePrivilegedClass",
    contactId: "contact-1001"
  }));
});

assert.equal(executed, 0);
```

Nếu test thực tế phải dùng queue hoặc network, hãy mock/expose counters cho **constructor, DB writes, HTTP calls, email/SMS sends**. Chỉ test HTTP status 400 chưa đủ khi side effects có thể xảy ra sớm.

### 17.3. Những test riêng của thư viện và version

- **Jackson:** check `Id.CLASS`/default typing không bật ở request mapper, unknown discriminator, nested type metadata, subtype set khi thêm dependency.
- **Json.NET:** check `TypeNameHandling.None` cả global và per-property settings, custom converters/binders, `$type` trong nested object.
- **System.Text.Json:** check unknown discriminator, type registry, behavior khi thiếu `kind` và custom converters.
- **PyYAML:** test `safe_load` từ chối object tags không được hỗ trợ; không chạy unsafe loaders.
- **Pydantic:** unknown `Literal`, wrong field types, extra fields bị cấm, validators không I/O.
- **Java/Python native object formats:** đường input ngoài **không được gọi** object deserializers nguy hiểm.

Đừng viết một test chỉ khẳng định “JSON field `$type` có tồn tại” rồi suy ra nó đã load class. Cần test **behavior của deserializer thực tế**.

## 18. Kiểm thử side effects, quotas và phân quyền

### 18.1. Thử nghiệm trong sandbox được phép

Một môi trường test có thể cung cấp fake service cho file/network/DB/email. Khi gửi unknown type:

1. Request bị từ chối tại schema/type boundary.
2. Không có constructor ngoài DTO allowlist được gọi.
3. Không có network/file/DB side effect trước authorization.
4. Không có queue job được publish hoặc worker action được dispatch.
5. Không có raw type/path/stack trace trong public response.
6. Nếu có event audit, chỉ metadata được phép xuất hiện.

### 18.2. Quota về dữ liệu

Một subtype allowlist **không tự giải quyết DoS**. JSON/YAML/XML có thể chứa nhiều list items, nested objects, long strings hoặc các tham chiếu object/alias tùy định dạng.

Các giới hạn cần xem xét:

| Bề mặt | Kiểm soát |
|---|---|
| HTTP body bytes | Reverse proxy/framework/request streaming cap. |
| Nesting depth | Parser depth limit và schema. |
| Collections | Số item tối đa; reject oversized arrays/maps. |
| Strings | Length và Unicode/format policy từng field. |
| Type metadata | Số discriminator/field, reject unknown/duplicate theo policy. |
| CPU/memory | Request/job limits và concurrency. |
| Queue messages | Max message bytes, max retries, dead-letter. |
| Version/schema | Supported versions fixed, không tự load schema URL/assembly. |
| Downstream actions | Rate limit, idempotency, transaction/outbox. |

Nếu parser không cung cấp một quota cần thiết, phải cân nhắc wrapper/streaming validation, giới hạn ở tầng khác hoặc thay thư viện. Một parser có type registry an toàn vẫn có thể bị quá tải khi input rất lớn.

### 18.3. Test đồng thời quyền và loại job

Tạo hai identities trong sandbox:

- User A chỉ được gửi email tới contact của tenant A.
- User B có một số quyền khác và contact thuộc tenant B.

Các ca quan trọng:

- A gửi `kind=email` tới contact B: từ chối.
- A gửi `kind=sms` khi không có SMS permission: từ chối.
- A gửi `kind=admin_job` dù class tồn tại: từ chối ngay tại type boundary.
- A gửi `kind=email` với template ID ngoài allowlist: từ chối.
- A gửi lại cùng job ID nhiều lần: không gửi trùng khi idempotency được yêu cầu.

**Allowed type ≠ allowed operation ≠ allowed object.** Cả ba phải đúng mới được thực hiện hành động.

## 19. Bài tập tự đánh giá

### Bài A — Tên class từ `@class`

Một JSON API chấp nhận:

```json
{
  "@class": "com.example.internal.MaintenanceTask",
  "taskId": "demo"
}
```

Sau đó deserializer dùng `@class` tìm Java class trên classpath.

**Câu hỏi:** đây là lỗi gì và cách sửa ưu tiên?

**Đáp án:** nguy cơ polymorphic unsafe deserialization vì dữ liệu được quyền chọn runtime class. Sửa bằng DTO cụ thể/`kind` enum với explicit subtype allowlist; không dùng `Id.CLASS` hoặc global default typing cho untrusted input.

### Bài B — Đã dùng `Id.NAME` là chắc chắn an toàn?

Jackson dùng `@JsonTypeInfo(use=Id.NAME)` nhưng registry gồm cả `EmailInput` và `PrivilegedMaintenance`.

**Đáp án:** chưa. Một tên ngắn không tự bảo đảm quyền. Registry phải **theo scope endpoint** và chỉ gồm DTO data-only phù hợp; kiểm tra quyền hành động, object/tenant và side effects.

### Bài C — Json.NET `TypeNameHandling.All` để tương thích dữ liệu cũ

Một ứng dụng muốn bật `TypeNameHandling.All` trên toàn bộ HTTP API vì DB có một số record cũ chứa `$type`.

**Đáp án:** không mở rộng serializer của API. Migration parse data-only JSON tree, map **exact legacy type values** sang DTO mới và quarantine unknown types; chạy migration dưới quyền hạn chế.

### Bài D — Pydantic discriminated union có đủ không?

Pydantic validator xác nhận `kind="sms"`, nhưng sau đó service gửi SMS tới bất kỳ `contact_id` nào.

**Đáp án:** không. Discriminator và schema kiểm soát type/shape. Backend còn phải kiểm tra identity, tenant, quyền gửi, rate limit, opt-in/business rules và idempotency.

### Bài E — Queue nội bộ có tin cậy không?

HTTP frontend đã validate JSON trước khi ghi queue; worker cho rằng queue trusted nên dùng object serializer với dynamic classes.

**Đáp án:** không nên. Queue có thể có producer khác, record cũ hoặc dữ liệu bị thay; worker cần parse DTO allowlist theo schema version và giới hạn capability.

### Bài F — YAML đã `safe_load`

Một YAML được `safe_load` thành mapping. Code lấy `data["kind"]` rồi chạy `getattr(module, kind)(data)`.

**Đáp án:** `safe_load` không tạo arbitrary object nhưng **code downstream đã chuyển string thành dynamic constructor**. Dùng enum/switch hoặc exact data-only registry, không reflection theo user string.

### Bài G — DTO có constructor tự gửi email

Một subtype chỉ được đăng ký dưới `kind="email"` nhưng constructor đã gửi thư trước khi service kiểm tra quyền.

**Đáp án:** dù subtype nằm trong allowlist, side effect quá sớm. Constructor/validator phải không làm I/O; authorize trước rồi mới gọi handler.


## 20. Checklist code review: Polymorphic type risk

### Nguồn dữ liệu và cách dựng đối tượng

- [ ] Đã kiểm kê mọi nơi deserialize HTTP JSON/YAML/XML, queue, cache, database, file import, webhook và SDK.
- [ ] Đã xác định **đúng serializer/provider/version và cấu hình thực tế** của từng luồng, không suy từ tên định dạng.
- [ ] Không nhận tên class/assembly/module từ input như một yêu cầu tạo object tùy ý.
- [ ] Jackson không bật default typing rộng ở request/worker, không dùng `Id.CLASS`/`Id.MINIMAL_CLASS` với dữ liệu chưa tin cậy.
- [ ] Json.NET không bật `TypeNameHandling` rộng trên input ngoài; kiểm tra cả settings, per-property attributes, converters/binders.
- [ ] System.Text.Json dùng known subtype mapping với behavior unknown discriminator được test.
- [ ] Python YAML dùng safe loader cho input ngoài, không dùng unsafe object tags hoặc `pickle.loads` trên untrusted bytes.
- [ ] Java native object serialization và legacy binary serializers không nằm trên đường input ngoài khi có thể dùng typed data protocols.
- [ ] Không tự chuyển `kind`/`className` thành dynamic constructor, method name, `eval`, reflection hoặc dynamic import.

### Schema và type allowlist

- [ ] `kind`/`type` là **enum/discriminator nghiệp vụ**, không phải tên class trong public contract.
- [ ] Tập subtype explicit, nhỏ, gắn với **scope từng endpoint/actor**, không dùng package-prefix allowlist rộng.
- [ ] Unknown/missing/duplicate discriminator có hành vi fail closed; không fallback sang default implementation đặc quyền.
- [ ] Cấu trúc/field name/unknown property/type/length/cardinality được validate theo variant.
- [ ] Không mass-assign raw input vào objects có field quyền hoặc capability nhạy cảm.
- [ ] DTO constructors, setters, custom converters, validators không tạo network/file/DB side effects trước authorization.
- [ ] Nested object polymorphism và container types không mở một kênh type selection ngoài ý định.
- [ ] Schema versions được hỗ trợ rõ; legacy migration dùng exact mapping chứ không load class names.

### Quyền và giới hạn

- [ ] Authentication và object-level authorization độc lập với subtype allowlist.
- [ ] Với mỗi action, có kiểm tra role, tenant, resource ID, quota, feature flag và trạng thái nghiệp vụ phù hợp.
- [ ] Handlers được ứng dụng đăng ký tĩnh; không dispatch tùy ý theo input.
- [ ] Worker consumer xác minh nguồn/contract và schema, không mặc định tin queue/database/cache.
- [ ] Process và SDK xử lý dữ liệu có quyền file/network/DB tối thiểu.
- [ ] Có input byte/depth/collection length/time/concurrency quotas, chống resource exhaustion.
- [ ] Request/job có idempotency/transaction hoặc outbox khi nghiệp vụ cần.
- [ ] Không leak classpath, assembly/module names, raw type metadata hoặc stack trace trong public error.
- [ ] Log chỉ ghi metadata tối thiểu; không tự đưa raw payload chứa PII/secret vào SIEM, dashboard hoặc prompt AI.

### Kiểm thử và vận hành

- [ ] Test loại hợp lệ, loại không hợp lệ, loại không khai báo, dữ liệu sai kiểu và unknown fields.
- [ ] Test type metadata qua các property như `@class`, `$type`, nested lists/objects và package/assembly names.
- [ ] Test constructors/custom converters không có side effect ngoài ý định trước validation và authorization.
- [ ] Test class có quyền đặc biệt tồn tại trong classpath nhưng **không thể được user endpoint chọn**.
- [ ] Test cross-tenant resources, role khác nhau, quota và duplicate requests.
- [ ] Test negative cases trên **runtime/library thật**, không chỉ mock serializer.
- [ ] Test queue worker/dead-letter, cache invalidation, schema evolution và migration.
- [ ] Test không có legacy unsafe fallback khi unknown type hoặc version mismatch.
- [ ] Khi thêm dependency/plugin/subtype mới, verify allowlist không tự mở rộng ngoài chính sách.
- [ ] Lỗi từ parser/validator được phân loại, response ổn định và không vô tình làm hệ thống hạ policy.

## 21. Bảng quyết định thiết kế nhanh

| Nhu cầu thực tế | Lựa chọn nên cân nhắc | Tránh |
|---|---|---|
| API nhận một loại request cụ thể | Deserialize thành một DTO cố định + validation | `Object`/`Any` + global default typing |
| API nhận vài loại request | Enum `kind` + switch hoặc known subtype registry | Raw FQCN làm discriminator |
| Java/Jackson polymorphism | `Id.NAME` + exact `@JsonSubTypes` + không default typing | `Id.CLASS` hoặc package wildcard |
| Json.NET | `TypeNameHandling.None` + DTO + validator | `TypeNameHandling.All` trên input ngoài |
| System.Text.Json | Explicit `JsonDerivedType`/bounded converter | Custom resolver tìm arbitrary CLR types |
| Python YAML | `safe_load` + schema validate | Unsafe object constructors |
| Python object cache từ nguồn không rõ | Data protocol như JSON/Protobuf | `pickle.loads` dữ liệu có thể bị sửa |
| Legacy serialized payload | Offline migration theo literal type map | Bật unrestricted deserializer trong production |
| Queue job nhiều variant | Data-only events, known handlers, consumer validation | Serialize trực tiếp service/job instances |
| Type có side effects | DTO riêng, authorize trước khi execute | Constructor/validator tự gọi I/O |
| Xử lý message lạ | Reject/dead-letter + metadata | Fallback dynamic class loading |
| Nhiều team/plugin đăng ký type | Scoped registry có review và ownership | Tất cả module/class được tự động nhận |
| Runtime với nhiều dependency | Least privilege, quota và exact allowlist | Cho rằng classpath mới không làm tăng rủi ro |

## 22. Liên hệ với nguyên tắc Injection Prevention

Polymorphic deserialization có một điểm chung với SQL/NoSQL, OS command, LDAP, XPath, template và XSS: **một giá trị dữ liệu bị trao quyền ảnh hưởng đến cú pháp, hành vi hoặc capability mà chương trình sử dụng**.

Tuy vậy, biện pháp phòng vệ cần đúng ngữ cảnh:

| Ranh giới | Dữ liệu bị diễn giải thành gì? | Biện pháp chính |
|---|---|---|
| SQL/NoSQL | Query structure, operators hoặc expressions | Query parameterization, allowlist structure, schema |
| OS command | Executable, argv/options hoặc shell syntax | Không dùng shell string, executable/args cố định |
| LDAP/XPath | Filter/expression syntax | Context-safe binding/encoding, static structure |
| Template/XSS | Template/HTML/JS source | Không compile input thành source; context output encoding |
| **Polymorphic deserialization** | Concrete runtime types, object graph, constructors/hooks | DTO + known subtype registry; không arbitrary type metadata |
| Path traversal | Filesystem resource selection | Opaque IDs, path containment, handle APIs |
| Prompt/tool injection | Tool actions/assistant instructions | Tách data/instruction, allowlisted tools + authorization |

**Không thể dùng output encoding để sửa một deserializer cho phép tạo arbitrary class.** Tương tự, một subtype allowlist tốt không tự parameterize SQL hoặc ngăn XSS nếu text từ object được đưa sang một sink khác.

Ví dụ: sau khi deserialize thành `EmailInput` hợp lệ, `templateId` vẫn phải đi qua **template allowlist**, `contactId` vẫn phải được kiểm tra tenant, và message text khi được render vào HTML vẫn phải **output-encode**.

## Ghi nhớ

**Polymorphic type risk xuất hiện khi dữ liệu chưa tin cậy được quyền chọn concrete class, constructor hoặc hành vi của deserializer vượt quá những biến thể mà ứng dụng thực sự cần.** Những property như `@class` hay `$type` không tự gây khai thác; rủi ro phụ thuộc việc serializer **dùng chúng để load/instantiate object nào**, các hooks có side effects hay không và quyền của process.

Thiết kế ưu tiên là **data-first**: parse dữ liệu thuần, validate schema và `kind` enum, chọn từ **allowlist subtype cụ thể theo scope**, rồi mới kiểm tra authorization và gọi handler do server định nghĩa. Tránh global default typing, unrestricted class names, unsafe YAML/pickle/object serializers và fallback legacy khi input bị từ chối.

Những yếu tố như type allowlist, schema validation, authentication, object-level authorization, resource limits và least privilege là **những lớp bảo vệ độc lập**. Một input thuộc subtype hợp lệ vẫn có thể yêu cầu hành động ngoài quyền; một object graph nhỏ vẫn có thể có constructor độc hại nếu cho tạo type ngoài chính sách.

**Bất biến cần kiểm chứng:** không một giá trị `kind`, `@class`, `$type` hay type tag nào từ nguồn chưa tin cậy được tự quyết định **mã/class có quyền thực thi**, truy cập tài nguyên hoặc gây side effect trước khi chương trình đã xác minh schema, quyền và hành động được phép.








