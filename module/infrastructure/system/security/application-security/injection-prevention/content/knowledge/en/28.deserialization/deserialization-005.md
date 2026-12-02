# Gadget chain: chuỗi hành vi nguy hiểm khi deserialize dữ liệu không tin cậy

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **gadget**, **gadget chain**, **deserialization sink**, **object graph** và **trigger**; mô tả vì sao dữ liệu tuần tự hóa có thể làm chương trình thực thi hành vi ngoài ý định.
2. Phân biệt **unsafe deserialization** với việc parse JSON thành cấu trúc dữ liệu đơn giản, và với các kiểu injection khác như SQL, OS command, template hoặc prompt injection.
3. Phân tích các điểm kích hoạt trong vòng đời đối tượng như `readObject`/`readResolve`, callback trong collections, Python `pickle` hooks và PHP magic methods mà **không cần chế tạo payload khai thác**.
4. Hiểu vai trò của **classpath, dependencies, polymorphic type metadata, plugin/autoload và quyền process** trong việc hình thành hoặc khuếch đại chuỗi gadget.
5. Thiết kế giải pháp **loại bỏ native object deserialization từ nguồn chưa tin cậy** bằng dữ liệu có schema, DTO/record rõ kiểu và validation/authorization.
6. Dùng các biện pháp bổ sung như **Java ObjectInputFilter**, hạn chế class, hạn mức độ sâu/kích thước/tham chiếu, sandbox và network/file restrictions — hiểu vì sao chúng **không thay thế** thiết kế an toàn.
7. Phân biệt kiểm tra chữ ký/HMAC, dữ liệu đã được xác thực, quyền người dùng và tính an toàn của một object graph khi deserialize.
8. Viết ma trận kiểm thử cho callback không mong muốn, class/type ngoài policy, input quá lớn, dữ liệu chéo tenant, phụ thuộc thư viện và các sink xử lý tiếp.
9. Review luồng dữ liệu từ HTTP, cookie, queue, session, cache, file hoặc database đến deserializer và hệ quả trên hệ thống.

## 1. Khái niệm: “gadget chain” không phải một lệnh có sẵn trong payload

**Serialization** là chuyển dữ liệu/đối tượng sang biểu diễn có thể lưu trữ hoặc truyền đi. **Deserialization** là quá trình tái tạo cấu trúc/đối tượng từ biểu diễn đó.

Trong hệ thống lý tưởng, khi nhận một cấu hình dạng:

```json
{
  "theme": "dark",
  "notifications": true
}
```

ứng dụng chỉ muốn lấy hai **giá trị**: tên theme và cờ thông báo.

Nhưng một số cơ chế **native object deserialization** không chỉ đọc giá trị. Chúng có thể:

- Tạo instance thuộc một **class** mà stream chỉ định hoặc tác động đến việc chọn class.
- Tái tạo **object graph** với nhiều phần tử tham chiếu nhau.
- Gọi **lifecycle hooks/callbacks** do class hoặc serializer định nghĩa.
- Kích hoạt hành vi gián tiếp thông qua `hashCode`, `equals`, comparator, property accessor, lazy evaluation hoặc thư viện hỗ trợ — tùy runtime/đường xử lý.
- Sử dụng class hoặc dependency đã hiện diện trong process, thậm chí không cần nạp mã mới từ mạng.

**Gadget** là một đoạn hành vi có sẵn trong codebase hoặc dependency có thể bị lợi dụng trong một ngữ cảnh ngoài ý định. **Gadget chain** là **một chuỗi các lời gọi/tác động** nối những gadget lại để dẫn từ điểm khởi phát sang một tác dụng nhạy cảm.

Vấn đề không nằm ở việc stream nhất thiết chứa nguyên mã chương trình; nó có thể chỉ chứa **loại đối tượng và dữ liệu điều khiển**, khiến code đang tồn tại chạy theo một đường nguy hiểm.

**Định nghĩa dùng trong bài:** Một gadget chain là đường thực thi có thể được kích hoạt khi dữ liệu không tin cậy bị diễn giải thành **cấu trúc đối tượng/hành vi**, liên kết các gadget và đi tới **sink nhạy cảm**. Nó phụ thuộc engine, thư viện, phiên bản, quyền runtime và cấu hình thực tế; không có một chain tự động chạy trên mọi ứng dụng.

## 2. Ranh giới tin cậy: bytes → object graph → hành vi

```mermaid
flowchart TD
    A["HTTP / cookie / queue / cache / file / DB"] --> B["Bytes/serialized value"]
    B --> C{"Deserializer là gì?"}
    C -- "Native object deserialization" --> D["Class resolution + object graph"]
    D --> E["Lifecycle hook / callback / method dispatch"]
    E --> F["Gadget 1 → gadget 2 → ..."]
    F --> G["File / process / network / secret / business action"]
    C -- "Data-only schema parser" --> H["Primitive data / typed DTO"]
    H --> I["Schema validation + authz + resource limits"]
    I --> J["Business logic có kiểm soát"]
```

Ba câu hỏi phải kiểm tra độc lập:

1. **Ai kiểm soát serialized input?** Client, đối tác, tenant admin, cache writer, job queue hay chỉ producer được tin tưởng?
2. **Deserializer có năng lực gì?** Chỉ parse string/number/array/map, hay còn resolve class, tạo instance và gọi code?
3. **Kết quả có quyền gì?** Classpath, file, network, credentials, cloud metadata, tài nguyên tenant và các API nội bộ nào nằm trong phạm vi process?

Nếu một service có đủ quyền file/network/secret, tác động của gadget chain có thể lớn hơn nhiều so với một worker bị cô lập. Ngược lại, việc không có một dependency cụ thể có thể khiến **một chain đã biết** không hoạt động, nhưng không chứng minh mọi graph đều an toàn.

## 3. Từ entry point tới sink: năm mắt xích

Một cách phân tích đơn giản:

```text
Untrusted serialized bytes
  -> deserialization entry point
  -> trigger trong quá trình tái tạo đối tượng
  -> gadget(s) có sẵn trong classpath/dependencies
  -> privileged/side-effect sink
```

| Thành phần | Mô tả | Ví dụ khái niệm |
| --- | --- | --- |
| **Entry point** | API thực sự đọc serialized bytes | Java `ObjectInputStream.readObject`, Python `pickle.loads` |
| **Control surface** | Phần dữ liệu attacker có thể chi phối | Object type, properties, nested graph, references |
| **Trigger** | Sự kiện/lifecycle dẫn đến lời gọi code | `readObject`, callback trong reconstruction, magic method |
| **Gadget** | Hành vi có sẵn với dữ liệu/call path có thể bị lạm dụng | Comparator/transformer/adapter trong một thư viện |
| **Sink** | Tác dụng ngoài ý định hoặc nhạy cảm | Lệnh OS, HTTP request, file write, secret access, state mutation |

Không phải stream nào cũng đi qua đủ năm mắt xích để khai thác. Vấn đề là **một lớp dữ liệu được cho phép chọn/định hình việc gọi code** mà người gửi chưa được quyền điều khiển.

### Gadgets thường không cần được viết bởi attacker

Một ứng dụng có thể chỉ gồm các class “bình thường”; tuy nhiên một thư viện dùng reflection, comparator hoặc expression evaluation có thể trở thành gadget nếu một graph không tin cậy tạo ra đường gọi phù hợp.

Điều này giải thích tại sao **thêm hoặc nâng cấp một dependency** có thể thay đổi bề mặt gadget mà không sửa đoạn code deserialization chính.

## 4. Trigger trong vòng đời đối tượng

Trong nhiều hệ sinh thái, deserialization có khả năng gọi logic do class hoặc runtime định nghĩa.

| Hệ sinh thái | Hook/đường gọi cần review | Lưu ý |
| --- | --- | --- |
| Java native serialization | `readObject`, `readResolve`, `readExternal`, validation callbacks, class resolution | Tùy class/format; không phải mọi class đều có hooks |
| Java collections | `hashCode`, `equals`, comparator hoặc collection reconstruction | Tùy cấu trúc, version và implementation |
| Python `pickle` | Object reconstruction, `__reduce__`/`__reduce_ex__`, `__setstate__` và callable được chọn | Pickle là định dạng dành cho môi trường tin cậy, không phải untrusted exchange |
| PHP `unserialize` | Magic methods như `__wakeup`/`__unserialize`, `__destruct` và code dùng object tiếp theo | Không phải mọi invocation xảy ra cùng thời điểm |
| .NET serializers nguy hiểm | Type resolution, special constructors/callbacks, object graphs | Tùy serializer, framework và thư viện hiện diện |
| Ruby Marshal/YAML unsafe loading | Class/object restoration và hooks tương ứng | Safe loaders và class policy phụ thuộc runtime |
| JavaScript libraries | Custom reviver, type hydrator, prototype assignment hoặc plugin lifecycle | `JSON.parse` mặc định khác hẳn việc instantiate arbitrary classes |

**Quan trọng:** Một đoạn code bị gọi khi deserialize **không tự động là lỗ hổng**. Nguy cơ phát sinh khi **người không có quyền** có thể chọn dữ liệu/cấu trúc làm hành vi nhạy cảm xảy ra mà hệ thống không dự kiến.

## 5. Object graph là gì và vì sao chain có thể đi qua nhiều class?

Một object graph gồm các đối tượng liên kết bằng references:

```text
RootObject
 ├── configuration
 ├── attributes
 └── handler
      ├── strategy
      └── dependency
           └── callable
```

Ở tầng dữ liệu, mục đích có thể chỉ là lưu một cấu hình. Nhưng khi cơ chế deserialization tạo lại từng node, **một lớp ở sâu trong graph** có thể chạy callback hoặc được một lớp khác gọi.

Ví dụ khái niệm, **không phải payload khai thác**:

```text
Object graph restoration
  -> class A thực hiện callback khôi phục trạng thái
  -> class A gọi class B để sắp xếp/tính toán lại
  -> B gọi một method trên object C
  -> C có side effect ngoài ý định
```

Một chain cần cả **đường gọi** và **dữ liệu đầu vào phù hợp**. Vì thế việc phát hiện một gadget nguy hiểm trong thư viện không đủ để kết luận nó khai thác được qua bất kỳ endpoint nào; cần xác minh dữ liệu có thể tới đúng class, trigger, version và sink hay không.

Ngược lại, việc payload thử nghiệm không làm gì **không phải bằng chứng** native deserialization an toàn với mọi serialized graph.

## 6. Gadget chain khác OS command injection ở điểm nào?

Cả hai đều có thể dẫn đến hành vi như chạy lệnh, nhưng **điểm chuyển dữ liệu thành quyền thực thi** khác nhau.

| Vấn đề | Entry point điển hình | Sai ranh giới | Phòng vệ chính |
| --- | --- | --- | --- |
| **OS command injection** | Shell command string | Input bị diễn giải thành shell syntax | Không shell interpolation; argv/allowlist |
| **SQL injection** | Query string | Input thay cú pháp SQL | Parameterized SQL |
| **Template injection** | Template source | Input thành template expression | Tách template/source và data, sandbox phù hợp |
| **Code injection** | Eval/compiler | Input thành code | Không eval input; typed dispatch |
| **Gadget chain deserialization** | Object deserializer | Input định hình loại/graph/callback dẫn tới code đã tồn tại | Không deserialize object không tin cậy; data-only schema |
| **Prototype pollution** | Object merge/assignment | Input sửa prototype/properties được dùng về sau | Key/schema allowlist, safe merge, null-prototype maps |

Gadget chain có thể **đi tới OS command sink**, nhưng lỗi ban đầu không nhất thiết có shell text do attacker viết. Nó bắt đầu từ việc **một deserializer gọi code/khôi phục object graph có năng lực quá lớn**.

Vì vậy, escape các ký tự `;`, `|` hoặc dấu nháy **không giải quyết được** bản chất unsafe deserialization. Phòng vệ cần thực hiện **trước khi graph có thể kích hoạt gadget**.

## 7. Java native serialization: ObjectInputStream là một ranh giới nhạy cảm

Một anti-pattern của Java:

```java
// KHÔNG AN TOÀN nếu bytes đến từ client, cookie, queue hoặc storage chưa tin cậy.
try (ObjectInputStream input = new ObjectInputStream(
        new ByteArrayInputStream(untrustedBytes))) {
    Object restored = input.readObject();
    // Có thể đã xảy ra callback/hành vi trước khi code này kiểm tra kiểu.
    if (!(restored instanceof ExpectedMessage)) {
        throw new IllegalArgumentException("Sai kiểu");
    }
}
```

Điểm đáng chú ý: **kiểm tra `instanceof` xảy ra sau `readObject()`**. Nếu khi đọc stream đã phát sinh class resolution, tạo graph hoặc callback thì việc kiểm tra kiểu của root object **quá muộn** để ngăn các side effects đó.

Không đủ để nói “ứng dụng chỉ cast sang `ExpectedMessage`”. Một input có thể khiến quá trình khôi phục graph thực thi công việc trước khi trả về object cuối cùng, tùy deserializer và các class được phép.

### Những hook đáng chú ý trong Java

- `private void readObject(ObjectInputStream stream)`: custom restoration logic.
- `readResolve`: logic thay thế đối tượng sau khôi phục.
- `readExternal` khi triển khai `Externalizable`: custom deserialization logic.
- Các callback/validation hooks theo Java serialization.
- Code của các thành phần phụ thuộc khi graph được tái xây dựng.

Bài này chỉ trình bày cơ chế nhận diện ranh giới. **Không cần dựng chain chạy lệnh để chứng minh rủi ro**; trong môi trường được cấp phép, có thể dùng một class giả chỉ ghi một sự kiện vào bộ nhớ để xác minh callback được gọi trong giai đoạn deserialize.

## 8. Vì sao classpath và dependencies quyết định bề mặt gadget?

Native object deserialization thường tương tác với những class đã có trong ứng dụng. Trong một Java service, tập class có thể đến từ:

- JDK/runtime và các API hiện diện.
- Dependencies trực tiếp của ứng dụng.
- **Transitive dependencies** được kéo vào từ framework.
- Plugin hoặc module nạp động.
- Thư viện cũ còn tồn tại dù feature tương ứng ít khi được gọi.
- Các class do ứng dụng tự định nghĩa.

Một số class có method thực hiện reflection, conversion, sorting, lifecycle hoặc gọi dịch vụ nội bộ. Nếu deserializer có thể tạo và kết hợp chúng theo dữ liệu không tin cậy, đường đi tới một **sink nhạy cảm** có thể xuất hiện.

**Tính khả khai thác phụ thuộc version và reachability**, không chỉ dựa vào chuỗi tên thư viện. Khi cập nhật dependency, gadget có thể biến mất, thay đổi hoặc một đường mới có thể xuất hiện.

Tuy nhiên, chỉ **nâng cấp dependency** không phải chiến lược đủ: nếu tiếp tục nhận native serialized graphs từ client và cho tạo class rộng, bạn vẫn giữ một ranh giới thiết kế rủi ro cao.

## 9. Python pickle: dữ liệu khôi phục có thể yêu cầu gọi callable

Trong Python, `pickle` được thiết kế để serialize/deserialize các đối tượng Python trong những môi trường tin cậy. Định dạng này **không an toàn khi load từ nguồn không tin cậy**.

Anti-pattern:

```python
import pickle

def load_preferences(request_bytes: bytes):
    # KHÔNG AN TOÀN: không deserialize pickle từ HTTP request/cookie.
    return pickle.loads(request_bytes)
```

`pickle` không chỉ đọc dictionary/string/number. Nó có thể khôi phục đối tượng dựa trên những tham chiếu/cơ chế do giao thức hỗ trợ, liên quan đến `__reduce__`, `__reduce_ex__` và các hooks khác.

Một hiểu nhầm là “sau khi `pickle.loads` chạy xong, tôi sẽ kiểm tra kết quả có phải `dict` không”. Việc đó **không bảo vệ được hành vi xảy ra trong lúc load**.

### Có nên tự viết Unpickler chỉ cho một vài class?

Python cung cấp khả năng tùy biến class resolution trong `Unpickler`. Tuy vậy, tự viết allowlist không đơn giản thành việc kiểm tra root object: cần hiểu toàn bộ graph, builtins, nested types, constructor/restore behavior và mọi callable có thể được gọi.

Đối với dữ liệu đi từ client/partner vào API, giải pháp ưu tiên vẫn là **không dùng pickle**. Dùng JSON/CBOR/Protobuf với schema, explicit types và resource limits, đồng thời tránh các polymorphic loaders tùy tiện.

Đối với mô hình ML/job cache cần pickle nội bộ, phải coi file như **mã có đặc quyền**, kiểm soát nguồn/ACL/integrity và chạy trong môi trường phù hợp, không coi “có extension `.pkl`” là bằng chứng đáng tin.

## 10. PHP unserialize: magic methods và thời điểm phát sinh side effects

Trong PHP, `unserialize` có thể tạo lại object và liên quan đến các hooks như `__wakeup`, `__unserialize` và `__destruct`, tùy PHP version/class/lifecycle.

Ví dụ rủi ro:

```php
<?php
// KHÔNG AN TOÀN nếu payload đến từ cookie hoặc HTTP body.
$state = unserialize($requestBody);
?>
```

Rủi ro không phải lúc nào cũng nằm ở lệnh ngay sau `unserialize`. Một số hành vi có thể xảy ra **trong quá trình khôi phục**; một số hành vi khác phát sinh **sau đó khi code sử dụng hoặc hủy đối tượng**.

Một biện pháp phòng vệ phụ:

```php
<?php
// Chỉ là giới hạn bổ sung, không phải giải pháp deserialization an toàn tổng quát.
$data = unserialize($trustedLegacyBlob, [
    'allowed_classes' => false,
    'max_depth' => 32,
]);
?>
```

**Cảnh báo:**

- Chỉ dùng ví dụ này cho tình huống legacy có **nguồn dữ liệu đã xác thực/được kiểm soát** và đã đánh giá format.
- `allowed_classes => false` không tạo ra một “safe unserialize” chung. Vẫn có các rủi ro về cấu trúc, kiểu, logic, memory, version và những code paths khác.
- Giới hạn depth là lớp resource protection, không thay quyền và tính toàn vẹn.
- Nếu business chỉ cần mảng/cấu hình, **thay format** bằng `json_decode`, schema và kiểm tra từng trường sẽ dễ review hơn.

Không cho user chỉnh serialized PHP objects trong cookie chỉ vì dữ liệu được base64-encode. Base64 là **encoding**, không phải integrity hoặc authorization.

## 11. .NET: legacy serializers và type resolution

Trong .NET, các serializer cho phép khôi phục **đối tượng phong phú và type metadata** có lịch sử rủi ro cao. Đặc biệt **BinaryFormatter** không được coi là một lựa chọn an toàn cho input không tin cậy; các phiên bản .NET mới đã hạn chế hoặc loại bỏ khả năng sử dụng thông thường của nó.

Không nên xây API mới kiểu:

```csharp
// KHÔNG AN TOÀN và chỉ minh họa legacy pattern.
var formatter = new BinaryFormatter();
object result = formatter.Deserialize(untrustedStream);
```

Đoạn ví dụ trên **không phải khuyến nghị API hiện còn chạy được trên mọi .NET runtime**. Nó dùng để giúp nhận diện code cũ trong quá trình audit. Không giải quyết bằng cách “thêm vài class binder” rồi mặc định mọi graph an toàn.

Các lựa chọn tốt hơn tùy use case:

- `System.Text.Json` vào DTO có schema rõ.
- Protobuf hoặc các format có schema/contract mạnh.
- Explicit discriminators/registry khi cần nhiều biến thể thông điệp.
- Validation, size quotas và quyền trước khi gọi business logic.

Với thư viện JSON cho phép polymorphic type metadata, vẫn phải review cấu hình: **đổi từ BinaryFormatter sang JSON nhưng để client chọn arbitrary .NET type không phải là loại bỏ mọi rủi ro**.

## 12. YAML và JSON: tên định dạng không bảo đảm “data-only”

**JSON thông thường** có kiểu cơ bản: object, array, string, number, boolean, null. Tuy nhiên, một ứng dụng có thể thêm **polymorphic deserialization**, custom converters hoặc “type hints” để tự instantiate class theo metadata.

Ví dụ JSON có field kiểu:

```json
{
  "type": "some.runtime.ClassName",
  "data": { "value": "demo" }
}
```

Nếu một thư viện dùng `type` như chỉ dẫn nạp arbitrary class, ranh giới class instantiation có thể quay lại, **dù wire format là JSON**.

**YAML** cũng có khác biệt đáng kể giữa **safe loader** và unsafe object constructors:

```python
import yaml

# Chỉ đọc kiểu dữ liệu YAML thông thường, không bật custom object constructors tùy ý.
config = yaml.safe_load(user_yaml)
```

`yaml.safe_load` là lựa chọn phù hợp hơn `yaml.load` với unsafe loader cho cấu hình không tin cậy, nhưng vẫn cần **schema validation, size/depth limits, alias/anchor/resource policy và quyền**. Không mặc định mọi phiên bản/thư viện đều áp cùng hạn mức.

Tương tự, `json.loads` vào dictionary không tự chạy arbitrary class constructor, nhưng **custom object_hook**, type registry, ORM hydration hoặc business dispatch dựa trên key client gửi vẫn có thể tạo tác dụng ngoài hợp đồng.

**Thông điệp:** Format là một lớp; **cấu hình deserializer và cách ứng dụng dùng kết quả** mới quyết định liệu dữ liệu có trở thành quyền tạo object/thi hành code hay không.

## 13. Polymorphic deserialization: quyền chọn type không nên trao tự do cho client

Một số API nhận nhiều loại sự kiện:

```json
{
  "eventType": "order.created",
  "data": { "orderId": "ord_101" }
}
```

Nhu cầu đó là chính đáng, nhưng không nên suy ra rằng client phải được gửi **tên class đầy đủ** để framework tự tạo instance.

Thiết kế phù hợp:

```text
eventType = "order.created"
   -> server registry tra event type đã được phép
   -> parser có schema cố định cho OrderCreatedDto
   -> validate / authorize
   -> dispatch vào handler đã review
```

Tránh:

```text
eventType / @type / className từ request
   -> reflection: load class bất kỳ
   -> instantiate đối tượng với graph không kiểm soát
   -> callback / lifecycle methods ngoài ý định
```

Với **Jackson** trong Java, những cấu hình polymorphic default typing rộng trên dữ liệu không tin cậy từng là nguồn rủi ro đáng chú ý. Không bật chế độ kiểu **arbitrary class name từ JSON** để tiết kiệm viết dispatch code. Nếu business thật sự cần polymorphism, dùng **tập subtype cố định, discriminator enum, schema riêng và permission checks**.

Không phải mọi JSON polymorphism đều là gadget chain. Cần xem **các class được phép, constructor/callbacks, custom deserializer, type resolver, version và nơi đối tượng được sử dụng tiếp**.

## 14. Vì sao kiểm tra root object sau khi load chưa đủ?

Anti-pattern ở nhiều ngôn ngữ:

```text
obj = dangerousDeserialize(untrustedBytes)

if type(obj) != ExpectedType:
    reject
```

Việc kiểm tra ở dòng thứ hai có thể hợp lý để validate result, nhưng không thể thu hồi các side effects đã xảy ra **ở dòng đầu**.

Cũng tương tự với các cách “bảo vệ” chưa đủ:

- Chỉ kiểm tra byte prefix/magic number cho đúng format.
- Chỉ xác nhận object root tên `Preferences` hoặc `Session`.
- Chỉ thử bắt exception rồi coi lỗi là an toàn.
- Chỉ quét stream để loại một số class names bằng substring.
- Chỉ đổi extension file hoặc base64 encode dữ liệu.
- Chỉ kiểm tra một gadget chain đã biết không hoạt động.

**Phòng vệ phải nằm trước hoặc ngay trong deserialization boundary**, và tốt nhất là **loại bỏ khả năng deserialize arbitrary object graph từ đầu**.

## 15. Gadget chain và dependency upgrades: thay classpath có thể đổi rủi ro

Một bản cập nhật thư viện có thể:

1. Loại bỏ một gadget đã biết hoặc thay đổi lifecycle callback.
2. Đổi visibility/serialization support của một class.
3. Thêm dependency transitively chứa các class mới.
4. Thay cách deserialize type metadata.
5. Thay collection/readResolve behavior giữa runtime versions.
6. Bổ sung các cờ/filter mới, nhưng code ứng dụng chưa bật.
7. Làm một test gadget cũ không còn tái hiện, trong khi sink native deserialize vẫn hiện diện.

Vì vậy, **SCA/CVE scanning và dependency upgrades là cần thiết nhưng chưa đủ**. Chúng hỗ trợ xử lý các chain đã biết, không chứng minh ứng dụng an toàn với mọi serialized graph.

Kiểm soát ưu tiên:

- **Inventory** mọi native deserialization sink.
- Kiểm tra **reachability** của dữ liệu không tin cậy tới sink.
- Thay bằng data-only schema khi có thể.
- Nếu legacy bắt buộc giữ, hạn chế class graph, resource, process capabilities và migration deadline.
- Chạy regression sau update với các **benign callback probes**, dữ liệu không hợp lệ và resource-limits tests.

## 16. Các hậu quả có thể xuất hiện ở cuối chain

Một gadget chain có thể dẫn đến nhiều nhóm tác động, tùy code hiện diện:

| Sink/hậu quả | Ví dụ mức khái niệm | Phòng vệ liên quan |
| --- | --- | --- |
| **Code execution** | Một callback cuối có thể gọi API thực thi code/process | Loại unsafe deserialization, least privilege |
| **File access** | Đọc/ghi đường dẫn bằng quyền service | Filesystem sandbox, mount read-only |
| **Network/SSRF** | Tạo request HTTP tới địa chỉ ngoài policy | Egress restrictions, URL policy, network isolation |
| **Secrets access** | Đọc credentials mà process nhìn thấy | Secret minimization, environment isolation |
| **Data mutation** | Gọi service/ORM operation sai quy trình | Authorization, transactional policy |
| **Denial of service** | Tạo graph rất sâu, nhiều references, callback tốn CPU | Byte/depth/reference/time quotas |
| **Authentication bypass** | Khôi phục session/user object mà không xác thực tính hợp lệ | Server-side session/claims validation |
| **Logging/telemetry** | Dữ liệu làm sai log, xuất CSV nguy hiểm | Structured logs, spreadsheet-aware output |

Không nên chỉ đặt tiêu chí “có chạy shell command hay không”. Một endpoint deserialize cookie rồi ghi sai tenant state, gửi HTTP tới internal service hoặc làm cạn RAM **cũng có thể là lỗi nghiêm trọng**.

## 17. Những nguồn serialized input thường bị xem nhầm là tin cậy

| Nguồn | Vì sao có thể không tin cậy? | Kiểm soát |
| --- | --- | --- |
| HTTP body/query | Client chủ động điều khiển | Data-only format, schema |
| Cookie/session token | Browser có thể sửa nếu không có integrity; kể cả ký đúng vẫn cần đánh giá | Server-side session, signed claims có schema |
| File upload | Người gửi kiểm soát bytes | MIME/type inspection, không native deserialize |
| Message queue | Producer khác/tenant/job có thể ghi hoặc replay | Producer auth, schema, message ACL |
| Database | Trường được user hoặc plugin ghi trước đó | Trace provenance, validate tại điểm dùng |
| Cache/Redis | Cache key hoặc payload có thể bị poisoning/misconfiguration | ACL, scoped keys, typed payload |
| Third-party integration | Đối tác có thể lỗi, bị xâm nhập hoặc không cùng trust level | Contract, verification, validation |
| CI artifact/ML model | Artifact có thể chứa serialized object/code | Provenance, signing, isolated builds/runs |
| RPC/session replication | Một node hoặc network hop có thể không đáng tin tuyệt đối | mTLS, authorization, versioned schema |

**Dữ liệu đã được lưu vào DB không tự trở nên an toàn.** Một tác nhân có thể điều chỉnh giá trị ở thời điểm A, rồi background job có nhiều quyền hơn deserialize ở thời điểm B — đây là đường **second-order deserialization**.

## 18. Chữ ký, HMAC và mã hóa: kiểm tra tính toàn vẹn không thay deserializer an toàn

Một hệ thống có thể muốn ký serialized bytes bằng HMAC trước khi dùng lại:

```text
serialized data
  + MAC/signature
  -> storage / cookie / queue
  -> verify MAC
  -> deserialize
```

**Verify chữ ký/MAC trước khi xử lý** là kiểm soát quan trọng đối với tính toàn vẹn và nguồn gửi, nhưng chưa phải chứng minh object graph an toàn:

1. Key bị lộ hoặc producer được cấp quyền quá rộng có thể tạo payload hợp lệ về chữ ký.
2. Một producer **được xác thực** vẫn có thể không có quyền quyết định class graph hoặc gọi hành vi của consumer.
3. Dữ liệu ký trước đây có thể trở nên nguy hiểm khi dependency/runtime thay đổi.
4. Replay hoặc token cũ có thể còn chữ ký hợp lệ nhưng đã hết quyền/ngữ nghĩa.
5. Mã hóa giữ bí mật bytes, không chứng minh dữ liệu có schema đúng.
6. Một chữ ký không thay phân quyền tenant/field/action khi consumer sử dụng kết quả.

Nếu buộc nhận một artifact thực sự được xây bởi producer đáng tin, cần hợp đồng về **producer identity, object types, version, expiry, replay, capability của consumer và resource limits**. Phần lớn luồng client-facing vẫn nên sử dụng **data-only format** chứ không chọn native object serialization.

## 19. Thiết kế thay thế: dữ liệu có schema, không phải object graph tùy ý

Với một API cần nhận **cài đặt hiển thị**, lựa chọn an toàn hơn là:

```json
{
  "schemaVersion": 1,
  "theme": "dark",
  "notifications": true
}
```

Luồng mong muốn:

```text
Request bytes
  -> size/encoding/content-type limit
  -> data-only JSON parser
  -> validate keys, types, enum, length
  -> authenticate/authorize action và resource
  -> tạo immutable DTO/domain value
  -> business logic theo flow đã review
```

Một DTO không phải “gadget-free” chỉ vì nó đến từ JSON; điều quan trọng là **đường parse không tự instantiate arbitrary class và không kích hoạt callbacks tùy ý từ metadata do client điều khiển**.

Nếu có nhiều loại sự kiện, dùng discriminator **enum/registry do code sở hữu**:

| Event ID | DTO cố định | Quyền cần có |
| --- | --- | --- |
| `profile.theme.changed` | `ThemeChangedDto` | Quyền sửa profile |
| `order.note.added` | `OrderNoteDto` | Quyền trên order |
| `notification.read` | `ReadNotificationDto` | Chủ sở hữu notification |

Không cần cho client gửi một chuỗi như `"class":"com.vendor.AnyObject"` để framework tự tạo type tương ứng.

### Validation khác authorization

Một `theme` có giá trị `dark` đúng schema nhưng user A không được cập nhật profile của user B. Phải kiểm tra **ai có quyền tác động đến object**. Parsing thành công không chứng minh quyền.

## 20. Python: JSON và dataclass thay pickle từ request

Ví dụ parser chỉ nhận ba trường:

```python
import json
from dataclasses import dataclass

MAX_BYTES = 4096

@dataclass(frozen=True)
class Preferences:
    schema_version: int
    theme: str
    notifications: bool

def reject_duplicate_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("JSON có key lặp")
        result[key] = value
    return result

def reject_nonfinite(value):
    raise ValueError("JSON number không hợp lệ")

def parse_preferences(raw: bytes) -> Preferences:
    if type(raw) is not bytes or len(raw) > MAX_BYTES:
        raise ValueError("Payload sai kiểu hoặc quá lớn")

    obj = json.loads(
        raw,
        object_pairs_hook=reject_duplicate_pairs,
        parse_constant=reject_nonfinite,
    )

    if type(obj) is not dict or set(obj) != {
        "schemaVersion", "theme", "notifications"
    }:
        raise ValueError("Schema không hợp lệ")

    # bool là subclass của int trong Python, nên dùng type(...) is int.
    if type(obj["schemaVersion"]) is not int or obj["schemaVersion"] != 1:
        raise ValueError("Schema version không hỗ trợ")

    theme = obj["theme"]
    notifications = obj["notifications"]
    if type(theme) is not str or theme not in {"light", "dark"}:
        raise ValueError("Theme không hợp lệ")
    if type(notifications) is not bool:
        raise ValueError("notifications phải là boolean")

    return Preferences(1, theme, notifications)
```

Tính chất bảo vệ:

1. Input chỉ là **JSON data**, không dùng `pickle.loads`.
2. Giới hạn bytes trước khi parse.
3. Duplicate keys bị từ chối, tránh hai hệ thống diễn giải object khác nhau.
4. Fields, types và enum được kiểm tra tường minh.
5. `dataclass(frozen=True)` mô tả contract; không phải cơ chế authorization.
6. Không có field chọn class hoặc callable từ client.

**Giới hạn:** Payload nhỏ và có byte cap làm giảm nguy cơ tài nguyên, nhưng JSON parser vẫn cần resource budgets phù hợp nếu áp dụng cho tài liệu phức tạp hơn. Service phải xác minh **principal và quyền trên profile** riêng.

## 21. Java: typed DTO/record và Jackson không bật arbitrary typing

Một mô hình Java nhận JSON thành DTO cụ thể:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Set;

public final class PreferenceInput {
    private static final ObjectMapper MAPPER = new ObjectMapper()
        .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    public record Preferences(String theme, Boolean notifications) {
        public Preferences {
            if (!Set.of("light", "dark").contains(theme)) {
                throw new IllegalArgumentException("Theme không hợp lệ");
            }
            if (notifications == null) {
                throw new IllegalArgumentException("Thiếu notifications");
            }
        }
    }

    public static Preferences read(byte[] raw) throws Exception {
        if (raw == null || raw.length > 4096) {
            throw new IllegalArgumentException("JSON quá lớn");
        }
        return MAPPER.readValue(raw, Preferences.class);
    }
}
```

Ở đây `Preferences.class` được server cố định. Không bật broad polymorphic default typing để client chọn class bất kỳ. Unknown fields bị từ chối; record constructor validate các giá trị.

**Điều cần bổ sung khi triển khai:** version/schema, duplicate keys, required fields, JSON nesting depth, charsets và authorization theo use case; cách cấu hình các giới hạn phụ thuộc phiên bản thư viện. Một DTO có constructor hoặc custom deserializer làm I/O vẫn có thể mang side effect, vì vậy **DTO nhận dữ liệu ngoài nên đơn giản và không thực hiện I/O khi parse**.

## 22. Java ObjectInputFilter: chỉ là phòng vệ phụ cho legacy

Nếu một hệ thống cũ bắt buộc còn dùng Java native serialization, `ObjectInputFilter` có thể hạn chế class và độ phức tạp stream **trong khi deserialize**, thay vì chỉ kiểm tra root object sau đó.

Ví dụ skeleton cho nguồn **nội bộ đã kiểm soát**, với class minh họa `ApprovedEnvelope`:

```java
import java.io.ByteArrayInputStream;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;

public final class LegacyReader {
    private static final int MAX_BYTES = 64 * 1024;

    public static ApprovedEnvelope read(byte[] bytes) throws Exception {
        if (bytes == null || bytes.length > MAX_BYTES) {
            throw new IllegalArgumentException("Stream quá lớn");
        }

        ObjectInputFilter filter = info -> {
            if (info.depth() > 8 || info.references() > 128 ||
                info.streamBytes() > MAX_BYTES ||
                (info.arrayLength() >= 0 && info.arrayLength() > 256)) {
                return ObjectInputFilter.Status.REJECTED;
            }

            Class<?> candidate = info.serialClass();
            if (candidate == null) {
                return ObjectInputFilter.Status.UNDECIDED;
            }
            if (candidate == ApprovedEnvelope.class ||
                candidate == String.class) {
                return ObjectInputFilter.Status.ALLOWED;
            }
            return ObjectInputFilter.Status.REJECTED;
        };

        try (ObjectInputStream in = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {
            in.setObjectInputFilter(filter);
            Object result = in.readObject();
            if (!(result instanceof ApprovedEnvelope envelope)) {
                throw new IllegalArgumentException("Sai kiểu");
            }
            return envelope;
        }
    }
}
```

**Chỉ minh họa khái niệm:** `ApprovedEnvelope` phải được định nghĩa và review. Bộ lọc trên có thể từ chối dữ liệu hợp lệ nếu graph chứa class/array ngoài danh sách. Kiểm thử trên **JDK và object graph thực tế**, không sao chép như một lớp bảo đảm phổ quát.

Giới hạn:

1. Filter không bảo đảm mọi loại data/class đều được báo qua cùng cách.
2. `serialClass() == null` và `UNDECIDED` không có nghĩa được chứng minh an toàn.
3. Một class allowlisted vẫn có thể chứa `readObject` hoặc callback nguy hiểm.
4. Phải áp filter **trước `readObject`**, và tất cả entry points phải có policy tương thích.
5. `maxdepth`/references/bytes/array limits không thay CPU, RAM hoặc side effect budgets.
6. Không mở wildcard lớn như toàn bộ Java runtime/dependencies để giải quyết false rejects mà chưa review graph.
7. Không dùng filter như lý do để nhận arbitrary serialized bytes **từ Internet**; ưu tiên chuyển sang DTO có schema.

## 23. PHP: thay unserialize bằng JSON và validation

Với cấu hình giao diện, tránh nhận PHP serialized objects:

```php
<?php
function parsePreferences(string $json): array {
    if (strlen($json) > 4096) {
        throw new InvalidArgumentException("Input quá lớn");
    }

    // Decode thành object để phân biệt JSON object với JSON array.
    $obj = json_decode($json, false, 16, JSON_THROW_ON_ERROR);
    if (!is_object($obj)) {
        throw new InvalidArgumentException("Root phải là JSON object");
    }

    $keys = array_keys(get_object_vars($obj));
    sort($keys);
    if ($keys !== ['notifications', 'theme']) {
        throw new InvalidArgumentException("Trường không hợp lệ");
    }

    if (!in_array($obj->theme, ['light', 'dark'], true) ||
        !is_bool($obj->notifications)) {
        throw new InvalidArgumentException("Sai kiểu hoặc giá trị");
    }

    return [
        'theme' => $obj->theme,
        'notifications' => $obj->notifications,
    ];
}
?>
```

Đây là ví dụ **data-only**, có giới hạn độ sâu JSON và schema. Khi triển khai production, vẫn phải xử lý duplicate keys, UTF-8, schema version, resource limits và authorization. Việc đổi sang JSON chỉ hữu ích khi không tự thêm class loader/custom constructor từ metadata.

## 24. Các định dạng không có cùng năng lực

| Định dạng/cơ chế | Tính chất cơ bản | Cần rà soát |
| --- | --- | --- |
| JSON data-only | Map/array/string/number/bool/null | Polymorphism, reviver, input size và quyền |
| Protobuf/Avro | Typed fields và schema | Dynamic type registry, decode limits |
| CBOR/MessagePack | Binary data structures | Extensions/custom object types, quotas |
| XML | Document tree | XXE/DTD, XSLT/XInclude, object binding |
| YAML | Config, tags, aliases | Unsafe constructors và alias/resource explosion |
| Python pickle | Python object reconstruction | Không load untrusted data |
| Java native serialization | Object graph và lifecycle hooks | Không `readObject` từ client |
| PHP unserialize | PHP object + magic methods | Không `unserialize` trên untrusted data |
| Legacy .NET BinaryFormatter | Object graph/type resolution | Không dùng cho untrusted data, migrate |
| Cache snapshot/model artifact | Runtime objects/state | Provenance, trusted producer, sandbox |

JSON hoặc Protobuf không tự bảo đảm an toàn nếu ứng dụng cho client định nghĩa **class metadata, polymorphic dispatch hoặc behavior của downstream processor**. Điều quyết định là **contract có kiểu và cấu hình parser**.

## 25. Vì sao class allowlist chưa đủ?

Một class allowlist là biện pháp hữu ích để hạn chế reachable types, nhưng không trả lời:

- Class trong allowlist có `readObject`, `readResolve` hoặc custom callbacks không?
- Collections được phép có dùng comparator/`hashCode`/`equals` khi restore không?
- Constructor hoặc setter của DTO có gọi file/network/DB không?
- Field như URL/path/command có được một code path khác dùng sau đó không?
- Có subtype/wildcard làm mở rộng tập class không?
- Type metadata có thể ảnh hưởng dispatch ngoài phạm vi business không?
- Dependency version mới đã được review lại chưa?

Một **class được phép không đồng nghĩa hành vi của nó vô hại**. Loại bỏ side effects trong restoration, dùng schema, giới hạn quyền runtime và migration away from native formats vẫn là hướng bền vững.

## 26. Resource limits, process isolation và quyền tối thiểu

Unsafe deserialization còn có thể gây DoS do object graph quá sâu, nhiều references, arrays lớn, recursive callbacks hoặc nhiều jobs đồng thời.

| Tầng | Cơ chế |
| --- | --- |
| HTTP/queue/file | Byte limit, content type, provenance, rate limits |
| Deserializer | Graph depth, ref count, array/string size, class filter |
| Worker | CPU/RAM/time/concurrency quotas, khả năng kill |
| Filesystem | Read-only, mount giới hạn, không ghi source/config |
| Network | Egress deny-by-default hoặc allowlist tối thiểu |
| Secrets | Không cấp credentials không cần thiết |
| Business | Object/tenant/action authorization |
| Output | Max DTO, file/network effects và result size |
| Retry | Bounded attempts, idempotency và dead-letter queue |
| Logging | Không in raw serialized bytes/secret |

Nếu một luồng legacy chưa bỏ được, hãy đưa nó vào **worker process/container** quyền thấp; kết quả gửi ra bằng **data-only DTO**. Đây là phòng vệ chiều sâu, không làm native deserialization trở thành thiết kế phù hợp cho input từ Internet.

**Không fail open** bằng cách thử deserializer khác ít hạn chế hơn khi strict parser báo lỗi. Với dữ liệu cũ, migration cần là quy trình riêng, có provenance và isolation.

## 27. Kiểm thử gadget chain an toàn bằng callback vô hại

Không cần dựng payload thực thi lệnh để chứng minh một trust boundary sai. Có thể dùng:

- Test class chỉ tăng **counter trong bộ nhớ** khi hook restore được gọi.
- Fake network/file service ghi nhận **số lần invocation**, không thực hiện I/O bên ngoài.
- Serialized graph giả vượt depth/reference limits.
- Type/class name ngoài registry.
- Dữ liệu của tenant A/B bằng fixture, không dùng secret thật.
- Malformed input và retry/fallback behavior.
- Dependency update làm thay đổi class graph.

Một unit test chỉ thấy `deserialize` ném exception là chưa đủ: side effects có thể xảy ra **trước exception**. Cần quan sát rằng **không có callback/DB mutation/HTTP request/job** ngoài ý định trong toàn bộ lần xử lý.

## 28. Test parser data-only trong Python

Dùng `parse_preferences` ở mục 20:

```python
import pytest

def test_valid_preferences():
    raw = b'{"schemaVersion":1,"theme":"dark","notifications":true}'
    prefs = parse_preferences(raw)
    assert prefs.theme == "dark"
    assert prefs.notifications is True

@pytest.mark.parametrize("raw", [
    b'{"schemaVersion":1,"theme":"unknown","notifications":true}',
    b'{"schemaVersion":1,"theme":"dark","notifications":"yes"}',
    b'{"schemaVersion":1,"theme":"dark","notifications":true,"type":"x"}',
    b'{"schemaVersion":true,"theme":"dark","notifications":true}',
    b'{"schemaVersion":1,"theme":"dark","theme":"light","notifications":true}',
    b'[]',
])
def test_reject_invalid_data(raw):
    with pytest.raises(ValueError):
        parse_preferences(raw)
```

Test chứng minh một **schema contract nhỏ**, không phải mọi deserialization sink trong service đã an toàn. Cần thêm integration tests ở API, cookies, session, queue, cache và jobs; kiểm tra không có native deserializer được gọi khi input không hợp lệ.

## 29. Ma trận kiểm thử cho gadget chains và dữ liệu có kiểu

| Ca | Input/điều kiện | Kỳ vọng |
| --- | --- | --- |
| Typed JSON hợp lệ | Đúng schema | Parse DTO |
| Unknown metadata | Có `@type`/`class`/`handler` | Không instantiate arbitrary object |
| Callback probe | Test class in-memory marker | Không được gọi qua data-only API |
| Native object bytes | Input từ client | Endpoint không hỗ trợ/từ chối |
| Root type khác | Graph chứa type lạ | Không có side effect trước reject |
| Nested graph | Vượt depth cap | Bị giới hạn |
| Nhiều references | Vượt ref count | Bị giới hạn |
| Array lớn | Vượt size quota | Từ chối |
| JSON duplicate keys | Một field hai giá trị | Từ chối hoặc canonical policy rõ |
| Filter class | Class ngoài allowlist | Bị từ chối trong Java legacy |
| Deep nested class | Root hợp lệ, node sâu ngoài policy | Không chỉ check root |
| Allowed class có callback | Test-only callback | Đánh giá side effects, không coi allowlist là đủ |
| Python pickle | Bytes từ API | Không đi vào `pickle.loads` |
| PHP object blob | Dữ liệu không tin cậy | Không đi vào `unserialize` |
| YAML object tag | Tag constructor ngoài policy | Safe loader từ chối |
| .NET legacy serializer | Arbitrary type | Không dùng BinaryFormatter |
| HMAC sai | Blob bị sửa | Bị chặn trước deserialize |
| HMAC hợp lệ sai tenant | Token signed scope khác | Authorization từ chối |
| Cookie hết hạn | Token cũ/đã thu hồi | Không dùng |
| Queue producer lạ | Message không đúng ACL | Consumer từ chối |
| Cross-tenant cache | Trùng key cục bộ A/B | Không lẫn dữ liệu |
| Dependency upgrade | Classpath thay version | Regression pass |
| File/network side effect | Mock client | Không có invocation ngoài policy |
| Resource exhaustion | Input sâu/lớn/nhiều jobs | Quotas hiệu lực |
| Error fallback | Strict decode lỗi | Không gọi unsafe deserialize |
| HTML/SQL downstream | DTO chứa text đặc biệt | Contextual encoding/parameter binding |
| Logs | Payload chứa fake secret | Không in raw secret |

### Kỹ thuật quan sát side effects

1. Hook test chỉ ghi counter trong bộ nhớ.
2. Mock/fake filesystem và network clients.
3. Assert không có mutation hoặc job được enqueue khi parse fail.
4. Kiểm tra thời gian và giới hạn CPU/RAM của worker.
5. Assert DTO không chứa class/type/field ngoài schema.
6. Chạy test trên đúng runtime và thư viện deserializer triển khai.

Không thử gadget RCE trên service thật khi không được cấp phép; một benign callback probe đủ để chứng minh **deserializer có thể gọi code mà business không chủ ý**.

## 30. Quy trình ứng phó khi phát hiện unsafe deserialization

Nếu audit phát hiện một endpoint đọc serialized objects từ nguồn chưa tin cậy:

1. Xác định entry point, format và provenance của bytes.
2. Đánh giá endpoint public/internal, quyền của consumer process và producer.
3. Inventory dependency/classpath và những class có callbacks hoặc capabilities.
4. Khi cần, tạm thời chặn input format hoặc tắt feature rủi ro cao.
5. Không chỉ thêm blacklist vài class names rồi đóng incident.
6. Thiết kế contract typed DTO/data-only và lộ trình migration.
7. Với legacy chưa bỏ ngay, dùng filters, quotas, least privilege, sandbox, monitoring.
8. Kiểm tra telemetry về parse failures, unexpected file/network/process activity, nhưng không kết luận compromise nếu chưa có evidence.
9. Review secrets và dependencies theo quy trình incident nếu có dấu hiệu truy cập trái phép.
10. Chạy lại test malformed/deep graph/authorization và xác nhận không fallback.
11. Lưu owner và deadline loại bỏ native object deserialization.

Không replay payload lạ vào production để “xem có chạy không”; điều tra trong lab tách biệt, có quyền.

## 31. Case study: cookie trạng thái chứa object graph

Một web app cũ lưu `UserContext` thành native serialized object, rồi base64-encode vào cookie:

```text
Browser cookie:
  Base64(native-serialized UserContext)

Backend:
  decode cookie
  -> native object deserialization
  -> cast UserContext
  -> đọc role/theme/tenant
  -> render dashboard
```

Process còn có nhiều thư viện trong classpath và có quyền gọi service nội bộ. User tenant A có thể chỉnh cookie của mình.

### 31.1. Lỗi độc lập

1. Base64 là encoding, **không phải integrity**.
2. Deserializer có thể gọi hooks trước khi cast `UserContext`.
3. Gadget reachability thay đổi theo dependencies và version.
4. `role`/`tenant` trong cookie tự khai không chứng minh authorization.
5. Cookie cũ có thể replay sau khi quyền thay đổi.
6. Graph sâu/lớn có thể gây resource exhaustion.
7. Process có credentials/network nên hệ quả side effects có thể nghiêm trọng.
8. Cookie hoặc serialized state lưu lại trong DB/queue vẫn có thể là nguồn second-order.
9. Log raw cookie có thể làm lộ session data.
10. Chuyển sang JSON nhưng cho arbitrary `@class` vẫn giữ type-resolution risk.

### 31.2. Thiết kế mới

Dùng một session identifier ngẫu nhiên và **server-side session state**:

```text
Browser:
  Session ID cookie, Secure/HttpOnly/SameSite theo flow

Server:
  session lookup
  -> authenticate principal
  -> authorize tenant/action/object
  -> load preferences as typed DTO
  -> render dashboard
```

Nếu cần stateless signed token, dùng **claims tối thiểu có schema**, verify signature/algorithm/issuer/audience/expiry, có revocation/rotation theo yêu cầu và không nhúng arbitrary object graph. Chữ ký hợp lệ vẫn không thay scope/authorization.

Với preferences, JSON typed DTO:

```json
{
  "schemaVersion": 1,
  "theme": "dark",
  "notifications": true
}
```

Không lấy `role`/`isAdmin`/`tenantOwner` từ preferences của client để cấp quyền.

### 31.3. Migrate mà không fallback sang unsafe parser

Tránh:

```text
try parse new JSON token
catch -> deserialize old native cookie
```

Vì cách đó giữ entry point nguy hiểm. Có thể buộc user login lại và phát cookie mới, hoặc chuyển đổi **artifact trusted** qua một migration job riêng với sandbox/provenance/expiry, không nhận raw graph từ client.

### 31.4. Tiêu chí hoàn thành

- Public endpoints không native deserialize cookie/body.
- Client chỉ giữ random session ID hoặc primitive claims có schema.
- Không có arbitrary class name/type metadata trong user data.
- Role/tenant từ trusted identity/authorization service.
- Input sâu/lớn/sai schema bị từ chối.
- Cookie legacy không được deserialize qua fallback.
- Test callback probe không được kích hoạt.
- Không có unexpected file/network/process operations.
- Logs không chứa raw cookie/secret.
- Dependency upgrade không mở lại entry point.
- Session expiry/revocation và object authorization được kiểm tra.

## 32. Những ngộ nhận cần tránh

| Ngộ nhận | Vì sao sai? |
| --- | --- |
| “Deserializer chỉ đọc data nên không thể gọi code” | Native object restoration có thể kích hoạt hooks/callbacks |
| “Kiểm tra `instanceof` sau load đủ an toàn” | Side effects có thể xảy ra **trước** kiểm tra |
| “Payload không chứa command thì không thể RCE” | Chain tận dụng code đã có trong process |
| “Chỉ cần xóa một vài class name” | Blacklist bỏ sót graph/version/gadget |
| “Không có gadget X thì an toàn” | Custom code và các graph khác vẫn có thể nguy hiểm |
| “Update dependency chữa mọi deserialization bug” | Native deserializer còn mở trust boundary |
| “Java ObjectInputFilter cho phép class là bảo đảm an toàn” | Class được phép vẫn có side effects |
| “Blob có HMAC thì object graph vô hại” | Key, producer, replay, quyền và graph semantics vẫn cần review |
| “Mã hóa serialized blob chữa injection” | Confidentiality khác integrity/execution safety |
| “Base64 cookie không sửa được” | Base64 chỉ là encoding |
| “JSON tự động an toàn” | Arbitrary polymorphic type/custom converters có thể mở lại type resolution |
| “JSON schema kiểm tra quyền tenant” | Schema validity khác object authorization |
| “Pickle cache nội bộ luôn trusted” | Cache/producer/file có thể bị chi phối |
| “PHP allowed_classes=false là tuyệt đối an toàn” | Chỉ là lớp phụ, còn resource/format/logic risks |
| “Firewall chặn gadget chain” | Process vẫn có file, secret, internal network capabilities |
| “Một test gadget thất bại là hết lỗ hổng” | Reachability phụ thuộc environment/version và chain |

## 33. Checklist code review gadget chains

1. Serialized bytes đến từ đâu; ai được ghi/chỉnh chúng?
2. Có client/cookie/queue/import điều khiển object type/class graph không?
3. Có `ObjectInputStream.readObject`, `pickle.loads`, `unserialize`, `BinaryFormatter` hoặc unsafe YAML loader không?
4. Có custom `readObject`, `readResolve`, magic methods, constructors hoặc callbacks khi restore không?
5. Classpath/dependencies có comparator, transformer, reflection hoặc adapter với side effects không?
6. Kiểm tra type đang xảy ra **trước hay sau** các callback có thể thực thi?
7. Có thể thay native format bằng JSON/Protobuf/CBOR **data-only schema** không?
8. DTO có ít field, immutable và không thực hiện I/O khi parse không?
9. Type discriminator có là enum/registry hằng không?
10. Schema có kiểm tra version, unknown/duplicate keys, enum, length và types không?
11. Có size/depth/reference/array/CPU/RAM/time/concurrency limits không?
12. Nếu legacy, Java filter/class policy có được áp **trước readObject** không?
13. Filter có được áp trên mọi deserialization path/framework integration không?
14. Class được cho phép có callbacks cần review lại không?
15. Process có network/filesystem isolation và quyền tối thiểu không?
16. Có secret không cần thiết mà worker vẫn nhìn thấy không?
17. Có verify producer/integrity, expiry, replay khi cần không?
18. Có nhầm chữ ký hợp lệ thành quyền user/tenant không?
19. Có authentication và object/action/tenant authorization riêng không?
20. Có nguồn second-order từ DB/cache/queue/session/legacy artifacts không?
21. Có fallback sang unsafe loader sau khi typed parser lỗi không?
22. Test có callback probes, unknown types, deep graphs, malformed data và resource quotas không?
23. Test có cross-tenant/data leakage và downstream HTML/SQL/CLI/URL/log sinks không?
24. Dependency update có thay class graph, filter behavior hoặc serializer configuration không?
25. Có migration owner/deadline thay vì giữ denylist vĩnh viễn không?

## 34. Ghi nhớ

**Gadget chain** là chuỗi hành vi tận dụng **code đã tồn tại** trong runtime hoặc dependencies. Nó có thể bắt đầu khi dữ liệu chưa tin cậy được dùng để khôi phục **object graph**, kích hoạt lifecycle hooks/callbacks rồi đi tới file, network, process, secret hoặc business action. Không cần mã lệnh xuất hiện nguyên văn trong serialized bytes.

Phòng vệ chính là **không deserialize arbitrary native object graphs từ HTTP, cookie, queue hay file chưa tin cậy**. Thay bằng **data-only format + schema + DTO đơn giản + type registry rõ**, rồi validation, authentication, object/tenant authorization và quotas. Với hệ thống legacy không thể bỏ ngay, dùng class/resource filtering, worker isolation, network/file restrictions và benign callback tests — chỉ là **lớp bổ sung có thời hạn**.

Base64, encryption, HMAC, root-type check sau load, blacklist class names hoặc update một dependency **không tự làm untrusted object deserialization an toàn**. Và ngay cả khi đã parse thành DTO đúng schema, những giá trị đi tới HTML, SQL, shell, URL hay log vẫn cần bảo vệ theo từng sink.

Giữ ranh giới rõ ràng: **bytes chưa tin cậy → parser chỉ đọc data → DTO có kiểu → authorization → nghiệp vụ có quyền**, thay vì để bytes quyết định **class graph → callback → gadget chain → side effects ngoài ý định**.



