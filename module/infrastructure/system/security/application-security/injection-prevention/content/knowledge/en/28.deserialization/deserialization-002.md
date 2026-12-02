# Untrusted object graph: Ranh giới tin cậy khi giải tuần tự hóa đồ thị đối tượng

## 1. Khái niệm và mục tiêu bài học

**Untrusted object graph** là một đồ thị đối tượng được tạo, tái tạo hoặc cập nhật từ **dữ liệu chưa đáng tin cậy**. Dữ liệu ấy có thể đến từ HTTP request, file upload, message queue, cache, cơ sở dữ liệu, cookie, session token hoặc một đối tác tích hợp. Đồ thị có thể gồm nhiều đối tượng (*nodes*) kết nối với nhau bằng tham chiếu (*edges*), mang theo kiểu dữ liệu, thuộc tính, danh sách, mối quan hệ và đôi khi cả khả năng kích hoạt hành vi trong thư viện ứng dụng.

Trong một số định dạng tuần tự hóa hướng đối tượng, quá trình **deserialization** không chỉ đọc chuỗi rồi trả về các giá trị nguyên thủy. Nó có thể yêu cầu runtime **khôi phục lớp cụ thể, thiết lập tham chiếu, gọi các hook chuyên biệt, tra cứu class/constructor hoặc thực hiện logic trong các thành phần liên quan**. Nếu attacker được điều khiển những lựa chọn này, vấn đề trở thành một ranh giới **dữ liệu → object construction/lifecycle/interpreter**.

Bài thuộc chương **Deserialization** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

**Thông điệp cốt lõi:** Không cho input quyết định tùy ý **kiểu đối tượng, graph shape, tham chiếu, hành vi khởi tạo và quyền nghiệp vụ**; ưu tiên giải mã thành **dữ liệu thuần có schema**, rồi tự xây domain objects từ danh sách kiểu và thao tác do ứng dụng kiểm soát.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **serialized bytes**, **data tree** và **object graph** có tham chiếu/identity.
2. Giải thích vì sao một đồ thị có nhiều lớp, hooks và references có bề mặt rủi ro hơn DTO đơn giản.
3. Nhận diện **gadget chains**, polymorphic type metadata, object injection, property-based abuse và prototype pollution.
4. Thiết kế **data-only format → schema validation → typed DTO → business authorization**.
5. Biết khi nào các biện pháp như **type allowlist, deserialization filters, size/depth/alias limits** có ích và giới hạn của chúng.
6. Phân tích những API phổ biến ở Python, Java, JavaScript, .NET, PHP và YAML.
7. Kiểm thử **side effects trước validation**, reference cycles, resource exhaustion và quyền của đối tượng được tạo.
8. Lập checklist review cho API, queue, cache, stored objects và tích hợp hệ thống.

## 2. Object graph là gì? Khác gì data tree?

Một **data tree** đơn giản gồm object/array/primitive values phân cấp, thường thấy khi parse JSON. Một **object graph** rộng hơn có thể chứa **cùng một đối tượng được nhiều nơi tham chiếu**, chu trình, lớp cụ thể với phương thức và trạng thái, hoặc đối tượng chứa các đối tượng khác.

Ví dụ tình huống nghiệp vụ:

~~~text
Order
  |
  +-- customer ----> Customer(id=42)
  |                      ^
  +-- approver ---------+
  |
  +-- items ----------> [ItemA, ItemB]
  |
  +-- payment --------> PaymentMethod
~~~

Ở đây, `customer` và `approver` có thể trỏ tới **cùng một object instance**. Nếu serializer hỗ trợ identity/reference preservation, dữ liệu có thể mô tả điều đó. Một format chỉ biểu diễn tree có thể lặp lại hai object có nội dung giống nhau nhưng **không nhất thiết biểu đạt chúng là cùng một instance**.

### 2.1. Nodes, edges, identity và cycles

| Thuộc tính | Ý nghĩa | Rủi ro cần xem |
| --- | --- | --- |
| Node | Đối tượng/giá trị trong graph | Node có kiểu hoặc lifecycle hook ngoài dự kiến. |
| Edge | Tham chiếu từ object A tới B | Liên kết với target không được phép. |
| Identity | Hai tham chiếu có trỏ cùng instance không? | Logic chia sẻ/copy sai, bị bypass validation. |
| Cycle | A → B → A, hoặc một self-reference | Recursion/stack/memory exhaustion. |
| Type | Lớp runtime của từng node | Attacker chọn subtype có behavior mạnh. |
| Metadata | Type discriminator, reference ID, constructor args | Bị diễn giải như chỉ dẫn tạo object/graph. |
| Collection size | Độ dài array/map/set và số nodes | DoS dù mỗi field riêng lẻ đều hợp lệ. |

**Object identity khác object equality.** Hai objects có cùng fields chưa chắc là cùng reference. Nếu business logic dựa vào `===`/reference identity, hoặc serialization framework có cơ chế `$id`/`$ref` riêng, phải hiểu rõ việc graph được tái tạo.

### 2.2. Chu trình không tự là lỗ hổng

Một cây đơn giản không có cycle, nhưng mô hình domain có thể có parent↔child, graph algorithms hoặc cache linked objects hợp lệ. **Vấn đề không phải “mọi cycle đều độc hại”** mà là parser/serializer có phải xử lý cycles từ input chưa tin cậy không, có giới hạn và có business use case hợp lệ không.

### 2.3. Graph shape thuộc về hợp đồng bảo mật

Không đủ chỉ kiểm tra mọi field có đúng kiểu. Cần hỏi:

- Có bao nhiêu nodes/edges được phép?
- Có được phép **alias** một node từ nhiều chỗ không?
- Có được tạo chu trình không?
- Tham chiếu có được trỏ tới ID ngoài request/tenant không?
- Phần tử nào được phép là object cụ thể hoặc subtype?
- Có object nào mang authority/capability như file handle, connection, command executor không?

## 3. Ranh giới từ byte stream đến domain action

Một luồng xử lý có thể có dạng:

~~~mermaid
flowchart TD
    A["Nguồn: request, file, queue, cache, DB"] --> B["Giới hạn bytes và xác thực provenance"]
    B --> C["Parser/Deserializer"]
    C --> D{"Deserializer có chọn runtime class, hook, reference?"}
    D -->|"Có, dữ liệu điều khiển"| E["Object graph chưa tin cậy"]
    E --> F["Gadget/hook, side effect hoặc graph DoS có thể xảy ra"]
    D -->|"Data-only, type allowlist"| G["Primitive tree / typed DTO"]
    G --> H["Schema + depth/count/resource limits"]
    H --> I["Tạo domain model bằng code cố định"]
    I --> J["Authorization: actor, tenant, target, action"]
    J --> K["Thao tác được phép và safe downstream API"]
    F --> L["Không thể sửa side effect trước đó chỉ bằng validation sau parse"]
~~~

**Đặc biệt quan trọng:** Trong một số unsafe deserializers, hook hoặc gadget có thể chạy **trong quá trình deserialize**, trước khi ứng dụng nhận được object để kiểm tra. Một lệnh `validate(obj)` đặt sau đó **không hồi tố chặn hành vi đã xảy ra**.

### 3.1. Những trust boundaries độc lập

1. **Bytes → parser:** giới hạn input, format, encoding và tính hợp lệ cú pháp.
2. **Parser → object type:** chỉ ứng dụng được quyết định classes/subtypes có thể tạo.
3. **Graph → relationships:** số lượng, identity, depth, cycles và external references đúng contract.
4. **DTO → domain model:** map bằng code cụ thể, không gọi constructors theo tên do client cung cấp.
5. **Domain → authorization:** actor có quyền tạo/sửa object và liên kết tới resource nào?
6. **Domain → downstream interpreter:** SQL, HTML, shell, template, XPath vẫn cần phòng vệ riêng.
7. **Events/logs → observability:** lỗi parse và dữ liệu dump không được tiết lộ secrets.

### 3.2. Bất biến an toàn

~~~text
Accepted input
  => only approved data types and schema fields
  => bounded depth, bytes, nodes, references and work
  => no arbitrary class lookup or interpreter hook from input
  => no side effects during parsing/validation
  => every referenced domain resource is authorized
  => only intended business action is executed
~~~

Đây là **mô hình yêu cầu**, không phải một quy tắc tự động được thỏa vì API có tên `deserialize` hay `parse`.

## 4. Serialization format không quyết định mọi thứ

Hai hệ thống cùng nhận JSON vẫn có thể có mô hình tin cậy khác nhau. Sự khác biệt nằm ở **parser, object mapper và cấu hình**.

| Format/API | Mô hình phổ biến | Rủi ro cần xem |
| --- | --- | --- |
| JSON parser thuần | Object/array/string/number/bool/null | Type/size/depth, duplicate keys, business validation; không tự chạy mã native qua JSON grammar. |
| JSON + polymorphic mapper | JSON → classes/subtypes | Type discriminator do user ảnh hưởng có thể chọn class ngoài ý định. |
| Python `pickle` | Python-specific object serialization | Tài liệu pickle có khả năng chỉ dẫn callable/object reconstruction; **không dùng với input chưa tin cậy**. |
| Java native serialization | Object graphs qua `ObjectInputStream` | Classes, deserialization hooks, gadget chains và resource abuse. |
| YAML với object tags | Tuỳ loader, có thể tạo custom types | Unsafe loader có thể dựng objects; aliases có thể tạo graph phức tạp. |
| PHP `unserialize` | Khôi phục PHP values/objects | Magic methods và gadget chains có thể bị kích hoạt. |
| .NET legacy native object serializers | Khôi phục object graphs tùy formatter | Một số API legacy nguy hiểm, cần tránh khi dữ liệu chưa tin cậy. |
| Protobuf/Avro/schema-first | Typed messages theo schema | Hạn chế arbitrary runtime classes, nhưng vẫn cần limits và authz. |

**JSON không phải "luôn an toàn" và pickle không phải "luôn dẫn tới RCE".** Chính xác hơn: JSON parser thuần thường chỉ tạo dữ liệu, nhưng code sử dụng dữ liệu có thể có lỗi khác; pickle có **khả năng thực thi các thao tác nguy hiểm trong unpickling**, vì vậy không an toàn để tải dữ liệu từ nguồn chưa tin cậy.

### 4.1. Safe parser không đồng nghĩa safe downstream

~~~json
{
  "operation": "transfer",
  "accountId": "acct-b",
  "amount": 100
}
~~~

JSON hoàn toàn hợp lệ về cú pháp. Nếu actor chỉ sở hữu `acct-a`, một backend không kiểm tra ownership sẽ có **authorization flaw**, dù deserializer không tạo object nguy hiểm.

### 4.2. Binary không đồng nghĩa unsafe; text không đồng nghĩa safe

Có những binary protocols schema-first với type system cố định, và những text formats có custom constructors/tags. Đánh giá dựa trên **khả năng của parser/mapper, runtime object graph và cách dùng kết quả**, không dựa vào việc file có đuôi `.json` hay `.bin`.

## 5. Gadget chains và tác động xảy ra trong quá trình khôi phục

**Gadget** là một class/method/hook có sẵn trong ứng dụng hoặc dependency mà khi tham gia một flow deserialization nhất định có thể thực hiện hành vi ngoài ý định. **Gadget chain** là đường kết hợp nhiều thành phần như vậy để biến dữ liệu thành một side effect nguy hiểm.

Không phải ứng dụng nào cũng có một chain khả thi. Khả năng thành công phụ thuộc **serializer, classes trên classpath, version, filters, graph shape, hooks và môi trường thực thi**.

### 5.1. Vì sao không cần “gửi mã nguồn mới”?

Attacker có thể không gửi bytecode mới. Một số deserializers cho phép dữ liệu **chọn cách ghép các object đã tồn tại** và khiến logic trong thư viện xử lý chúng theo đường có sẵn. Vì vậy:

- Chặn literal từ khóa như `exec` bằng regex không giải quyết rủi ro.
- Chỉ kiểm tra object sau khi deserialize có thể đã quá muộn.
- "Payload không chứa code" không chứng minh nó không thể gây side effect.
- Dependencies thay đổi có thể làm bề mặt gadget thay đổi dù endpoint không đổi.

### 5.2. Mô hình hậu quả

| Hậu quả | Điều kiện tổng quát |
| --- | --- |
| Thực thi hành vi ngoài ý định | Runtime gọi code từ graph/hook/dispatcher có quyền. |
| Đọc file hoặc gọi network | Thành phần được dựng có quyền truy cập tài nguyên tương ứng. |
| Sửa trạng thái | Object setters/hooks hoặc business mapping thực hiện side effect. |
| DoS | Graph quá sâu/rộng, cycles, hash/comparator behavior, CPU/RAM amplification. |
| Type confusion | Mapper/backend tin subtype hoặc interface không hợp contract. |
| Authorization bypass | Graph liên kết tới actor/tenant/resource trái phép. |

**Không nên đánh giá rủi ro chỉ bằng câu hỏi “có RCE hay không?”** Một graph không gây RCE vẫn có thể làm lộ dữ liệu, phá integrity hoặc tính sẵn sàng.

### 5.3. Phòng vệ ưu tiên

**Không deserialize arbitrary objects từ nguồn chưa tin cậy.** Dùng data-only formats và mapped DTO allowlist; giới hạn graph shape và bảo đảm side effects xảy ra **sau** schema/authorization. Filters/sandboxing là lớp bổ sung khi bắt buộc tích hợp định dạng legacy.

## 6. Kiểu đa hình (polymorphism) và type metadata không tin cậy

Trong OOP, một field có thể được khai báo là interface/base class nhưng chứa nhiều subtypes. Polymorphic serialization đôi khi gắn metadata vào message để mapper biết sẽ tạo class nào.

~~~json
{
  "type": "card",
  "payload": {
    "title": "Hello"
  }
}
~~~

**Trường `type` không nguy hiểm tự thân.** Nguy cơ xuất hiện khi mapper coi nội dung đó là **tên lớp runtime bất kỳ** hoặc tự tìm lớp/constructor thông qua reflection mà không có allowlist.

### 6.1. Anti-pattern: type string → class lookup

~~~text
input.type
    |
    v
runtime reflection / dynamic class loader
    |
    v
construct arbitrary subtype
    |
    v
deserialization hooks / post-processing
~~~

Nếu input do user quyết định, đó là **trao quyền chọn runtime type** vượt quá yêu cầu nghiệp vụ.

### 6.2. Thiết kế an toàn: discriminator → variant cố định

~~~json
{
  "kind": "text",
  "data": {"text": "Xin chào"}
}
~~~

Ứng dụng có thể định nghĩa:

~~~text
kind = "text"    => TextBlockDto
kind = "image"   => ImageBlockDto
kind = "button"  => ButtonBlockDto
else             => reject
~~~

Không map từ `kind` sang tên module/class do user nhập. Mỗi variant có **schema rõ và giới hạn riêng**; ví dụ image block chỉ chấp nhận media asset ID đã được cấp quyền, không tạo network downloader từ URL tự chọn.

### 6.3. Tại sao “loại nào có trên classpath cũng được” là sai?

Classpath/dependencies thường chứa nhiều classes không phải domain DTO, có logic initialization/deserialization hooks hoặc quyền mạnh. Việc chúng tồn tại là điều bình thường; **chúng không trở thành permitted input types** chỉ vì đang được deploy.

### 6.4. Phân biệt type validation và permission

Ngay cả một subtype `AdminReportDto` được phép theo schema cũng không có nghĩa user nào cũng được tạo report đó. Phải kiểm **actor, scope, target và hành động** sau khi DTO đã được kiểm tra.

## 7. Graph depth, width, alias và cycles: rủi ro về tài nguyên

Một object graph có thể vượt quá ngân sách tài nguyên dù mọi node đều thuộc class được cho phép.

### 7.1. Độ sâu (depth)

~~~text
Node
 └── child
      └── child
           └── child
                └── ...
~~~

Deserialization, recursive validation, equality, serialization lại hoặc log formatting có thể tiêu thụ stack/CPU với cấu trúc sâu bất thường.

### 7.2. Độ rộng (width) và cardinality

~~~text
Root
 ├── items[0]
 ├── items[1]
 ├── ...
 └── items[N]
~~~

Số items rất lớn có thể làm tốn RAM/CPU, tăng số DB writes hoặc gây cascading work. Giới hạn **bytes của input** là cần thiết nhưng không phải là limit đầy đủ với mọi graph format và transform.

### 7.3. Alias/reference amplification

Một số formats hỗ trợ refs/anchors có thể mô tả việc **nhiều edges cùng trỏ tới một object**. Nếu application tự clone/expand/flatten graph, một input tương đối nhỏ có thể tạo lượng công việc rất lớn.

### 7.4. Cycles

Nếu input cho phép A → B → A, một traversal không theo dõi các nodes đã thăm có thể không dừng. Không nhất thiết phải cấm mọi cycle ở mức parser; có thể cần **cycle policy, reference count/depth limits và visited-set traversal**.

### 7.5. Các loại quota

| Quota | Bảo vệ gì? | Lưu ý |
| --- | --- | --- |
| Raw bytes | Giảm kích thước input trước parser. | Không tự giới hạn expansion/decompression. |
| Max depth | Giảm recursion và nested structures. | Phải áp cả ở mapper/validator. |
| Max nodes | Giới hạn tổng objects được tạo. | Cần đếm đúng alias/refs tùy format. |
| Max edges/references | Giảm graphs quá liên kết. | Tránh repeated traversal gây amplification. |
| Collection sizes | Giới hạn arrays/maps/sets. | Đặt theo nghiệp vụ, không chỉ kỹ thuật. |
| Max string lengths | Giảm bộ nhớ và downstream work. | Đếm theo encoding/normalization contract. |
| Time/CPU/memory | Containment khi xử lý vẫn đắt. | Thread timeout không nhất thiết hủy deserializer đồng bộ. |
| Concurrency | Ngăn nhiều jobs cùng bão hòa service. | Áp quotas theo tenant/actor. |

### 7.6. Kiểm tra tương thích với thư viện thật

Không phải mọi serializer expose đủ limit hooks. Nếu parser không thể enforce depth/refs/time, lựa chọn là **chuyển parser/format, giới hạn ở tầng khác hoặc cô lập trong process ít quyền**. Đừng ghi trong tài liệu vận hành rằng đã có maxdepth nếu parser chỉ có max-bytes.

## 8. Bảo mật mối quan hệ nghiệp vụ trong graph

Giả sử một JSON document biểu diễn đơn hàng:

~~~json
{
  "orderId": "ORD-100",
  "customerId": "customer-42",
  "reviewerId": "customer-99",
  "items": [
    {"sku": "SKU-1", "quantity": 2}
  ]
}
~~~

Mọi field có thể đúng kiểu, nhưng backend vẫn cần xác định:

- `customer-42` có thuộc tenant hiện tại?
- Actor có được phép tạo/sửa `ORD-100`?
- `customer-99` có quyền làm reviewer?
- `SKU-1` có được phép giao dịch với customer/tenant đó?
- Tổng quantity, giá, discount và trạng thái đơn có đáp ứng business rules?

**Schema-valid không đồng nghĩa authorized.** Không cho input trực tiếp tạo graph domain gắn với entities có sẵn rồi "lưu tất cả": user có thể **gắn quan hệ với resource ngoài quyền**.

### 8.1. ID references không phải object capabilities

Thay vì cho client truyền serialized `Customer` object đầy đủ, nhận một **typed identifier** rồi server lookup có kiểm soát:

~~~text
client sends customerId
    |
    v
server authenticates actor
    |
    v
server queries customer constrained by actor/tenant
    |
    v
server creates approved order relationship
~~~

Nếu client gửi một object có `role="admin"`, field đó không được tự trở thành **quyền của actor** chỉ vì mapper tạo được object.

### 8.2. Avoid mass assignment

Một DTO nhận trực tiếp mọi property do client gửi và copy vào domain entity có thể gây **mass assignment/overposting**: những trường như `ownerId`, `approved`, `isAdmin` hoặc `tenantId` bị ghi trái ý định.

Phòng vệ là **field allowlist theo action**, tách create/update DTO khỏi domain entity, không cho input cập nhật field chỉ server quản lý.

## 9. Lifecycle hooks và side effects trước validation

Một số serialization frameworks cho phép thực thi logic khi khôi phục đối tượng, ví dụ:

- **Python pickle:** object reconstruction có thể tham chiếu callable; unsafe unpickling không chỉ là đọc cấu trúc.
- **Java native serialization:** các hooks như `readObject`, `readResolve`, `readExternal` hoặc logic từ collection/comparator có thể xuất hiện trong quá trình đọc graph.
- **PHP unserialize:** magic methods như `__unserialize`/`__wakeup` và những lifecycle methods sau đó, tùy class/runtime.
- **.NET legacy formatters:** có thể gắn với object construction/callback/serialization behaviors tùy API.
- **YAML object loaders:** tùy loader/tags, có thể tạo instance hoặc gọi constructors.

**Không nên nói mọi deserializer đều “gọi constructor” theo cùng cách.** Ví dụ Java Serializable object có lifecycle khôi phục riêng, không đơn giản gọi constructor của mọi serializable class. Phải kiểm tra đúng runtime/API và các hooks thật.

### 9.1. Validation sau deserialize có thể quá muộn

~~~text
serialized input
  -> deserialize()
     -> framework resolves object type
     -> object-reconstruction callbacks or gadget behavior
  -> validate(object)            <-- xảy ra sau các bước trên
~~~

Nếu hành vi không mong muốn đã xảy ra ở bước `deserialize()`, `validate()` không chặn được.

### 9.2. Ranh giới đúng

Với untrusted external data: **chỉ data parser có cấu trúc cố định** rồi map từng field vào DTO. Khi format legacy buộc native serialization, chỉ sử dụng với **nguồn đã kiểm soát, quyền tối thiểu, allowlist/filter và threat model rõ**, không giả định filter là cơ chế loại bỏ mọi gadget.

## 10. Chọn data-only format và typed DTO

Một thiết kế ưu tiên là:

~~~text
Input bytes
  -> schema-aware data parser
  -> primitives + arrays/maps
  -> validate exact shape / types / limits
  -> create typed DTOs from approved classes
  -> business validation + authorization
  -> domain objects and side effects
~~~

### 10.1. DTO là hợp đồng đầu vào, không phải domain entity

Ví dụ DTO có fields:

~~~json
{
  "customerId": "customer-42",
  "items": [
    {"sku": "SKU-1", "quantity": 2}
  ]
}
~~~

Server có thể tự thêm `ownerId`, `tenantId`, `status` và `createdAt` từ ngữ cảnh đáng tin. Không nhận các field đó dưới dạng user-provided object properties chỉ vì domain model có chúng.

### 10.2. Từ chối unknown fields nếu hợp đồng không cho extensions

Nếu endpoint tạo đơn chỉ chấp nhận `customerId` và `items`, một field như `approved` nên bị từ chối hoặc bỏ qua **một cách có chính sách và kiểm thử rõ**, thay vì tự động gán vào entity. Với lệnh nhạy cảm, **reject unknown fields** thường dễ review hơn im lặng bỏ qua.

### 10.3. Discriminator phải có allowlist cố định

Nếu data có `kind`, dùng enum + switch/dictionary do code định nghĩa; không build module path, constructor name hay reflection expression từ value. Đừng biến một **type label** thành khả năng nạp bất kỳ class nào.

### 10.4. Resource limits trước và sau parse

Áp **request byte cap** trước khi cấp phát lớn, kiểm schema/cấu trúc sau parse và đặt **max collections/nodes/depth** theo business contract. Với parser có thể tạo object hoặc resolve references trong lúc đọc, cần limits **ngay tại parser**, không chỉ kiểm sau khi tree đã dựng.

## 11. Python: dùng JSON data-only thay vì unpickle input ngoài

### 11.1. Không dùng pickle cho nguồn chưa tin cậy

Trong Python, `pickle` là định dạng serialization dành cho những môi trường tin cậy nhất định, **không phải định dạng trao đổi dữ liệu an toàn từ người lạ**.

~~~python
import pickle

# KHÔNG AN TOÀN nếu raw_bytes từ request, file upload,
# đối tác, queue không được xác thực hoặc dữ liệu stored chưa tin.
# obj = pickle.loads(raw_bytes)
~~~

Không cần trình bày payload khai thác để hiểu vấn đề: cơ chế pickle có khả năng tái dựng objects và tham chiếu callables theo dữ liệu tuần tự hóa; **ngay cả khi không có một gadget cụ thể trong ví dụ**, đó là năng lực không nên trao cho external input.

**Không sửa bằng regex chặn tên function hoặc module** bên trong pickle bytes. Không tự tạo một bộ "safe unpickler" đơn giản rồi tuyên bố hết rủi ro; phạm vi loại được nạp và lifecycle behavior cần kiểm chứng đầy đủ. Giải pháp ưu tiên là **không dùng pickle ở trust boundary này**.

### 11.2. Ví dụ parse JSON với hợp đồng chặt

Giả sử API cho tạo đơn với dữ liệu:

~~~json
{
  "customerId": "customer-42",
  "items": [
    {"sku": "SKU-1", "quantity": 2}
  ]
}
~~~

Ví dụ Python nhận JSON bytes, giới hạn input, **từ chối duplicate keys**, từ chối giá trị số không hợp lệ và chỉ tạo dataclasses cố định:

~~~python
from dataclasses import dataclass
import json
import re

MAX_BODY_BYTES = 16 * 1024
MAX_ITEMS = 20
CUSTOMER_RE = re.compile(r"customer-[0-9]{1,12}")
SKU_RE = re.compile(r"SKU-[A-Z0-9-]{1,24}")

@dataclass(frozen=True)
class ItemInput:
    sku: str
    quantity: int

@dataclass(frozen=True)
class CreateOrderInput:
    customer_id: str
    items: tuple[ItemInput, ...]

def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key")
        result[key] = value
    return result

def reject_nonstandard_number(value):
    raise ValueError("Nonstandard JSON number")

def assert_exact_keys(value, expected):
    if type(value) is not dict or set(value) != set(expected):
        raise ValueError("Unexpected object structure")

def decode_order(raw: bytes) -> CreateOrderInput:
    if type(raw) is not bytes or not (0 < len(raw) <= MAX_BODY_BYTES):
        raise ValueError("Invalid request body")

    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=no_duplicate_keys,
            parse_constant=reject_nonstandard_number,
        )
    except (UnicodeDecodeError, json.JSONDecodeError,
            RecursionError) as exc:
        raise ValueError("Malformed JSON") from exc

    assert_exact_keys(value, {"customerId", "items"})
    cid = value["customerId"]
    entries = value["items"]

    if (type(cid) is not str or
        CUSTOMER_RE.fullmatch(cid) is None):
        raise ValueError("Invalid customerId")
    if (type(entries) is not list or
        not (1 <= len(entries) <= MAX_ITEMS)):
        raise ValueError("Invalid items")

    items = []
    for item in entries:
        assert_exact_keys(item, {"sku", "quantity"})
        sku, qty = item["sku"], item["quantity"]
        if (type(sku) is not str or
            SKU_RE.fullmatch(sku) is None):
            raise ValueError("Invalid SKU")
        if type(qty) is not int or not (1 <= qty <= 100):
            raise ValueError("Invalid quantity")
        items.append(ItemInput(sku=sku, quantity=qty))

    return CreateOrderInput(
        customer_id=cid,
        items=tuple(items),
    )
~~~

### 11.3. Giải thích những kiểm soát trong ví dụ

- `json.loads` không tự nạp arbitrary Python classes theo type names trong JSON.
- Chỉ tạo `ItemInput` và `CreateOrderInput` **sau khi** kiểm tra shape và kiểu field.
- `object_pairs_hook` giúp từ chối duplicate keys tránh sự bất đồng “first wins/last wins” giữa các tầng.
- `parse_constant` từ chối những hằng số không thuộc JSON chuẩn mà một số parser có thể chấp nhận.
- `type(qty) is int` từ chối `true`/`false` vì trong Python, `bool` là subclass của `int`.
- `MAX_ITEMS` và `MAX_BODY_BYTES` ngăn một số trường hợp bơm kích thước.
- `frozen=True` giảm mutation không chủ đích sau khi tạo DTO, **không tự cấp quyền** hoặc thay persistence validation.
- Regex nhỏ, không lồng quantifier mơ hồ; trong hệ thống thực vẫn cần input limits và review ReDoS.

### 11.4. Các giới hạn còn lại

- Một JSON parser có thể dùng tài nguyên trước khi code kiểm tra `len(entries)`; đặt **body byte cap ở ingress**, có thể cần parser-level depth limits hoặc isolation với input đặc biệt.
- Xử lý JSON quá sâu cần giới hạn và kiểm tra; ở ví dụ `RecursionError` được đưa thành lỗi từ chối, nhưng không nên coi exception là quota hoàn chỉnh.
- Dữ liệu khách hàng, SKU hoặc số lượng **đúng schema** vẫn cần kiểm tra ở database theo **actor/tenant/resource**.
- Đừng log raw request khi parse lỗi nếu nó có thông tin cá nhân.
- Không cho phép client gửi dataclass/type identifiers rồi dùng `globals()`/`getattr()` để chọn lớp tạo object.

### 11.5. Authorization diễn ra sau DTO validation

~~~python
def create_order(actor, raw_body, customer_repo, order_service):
    dto = decode_order(raw_body)

    # Repository lookup bắt buộc giới hạn theo tenant/actor.
    customer = customer_repo.get_for_actor(
        actor=actor, customer_id=dto.customer_id
    )
    if customer is None:
        raise PermissionError("Customer not accessible")

    # Giá, trạng thái, tenant và owner do server quyết định.
    return order_service.create_for_customer(
        actor=actor, customer=customer, items=dto.items
    )
~~~

Đây là **pseudocode API nghiệp vụ**: các hàm `get_for_actor` và `create_for_customer` phải có implementation xác thực/authorization đúng; chúng không được cung cấp trong bài học. Ý chính là **ID từ DTO không trực tiếp trở thành một relationship có quyền**.

## 12. YAML: safe loader giảm object construction nhưng graph vẫn cần limits

YAML hỗ trợ mappings, sequences, scalars và **anchors/aliases**. Tùy loader, YAML tags có thể yêu cầu tạo objects thuộc các lớp runtime.

### 12.1. Unsafe loader và custom object tags

Một số YAML loaders có chế độ nạp tùy ý objects hoặc gọi constructors. Không dùng cấu hình đó cho tài liệu do user/partner gửi. Với **PyYAML**, `yaml.safe_load` giới hạn loại dữ liệu có thể khôi phục so với unsafe loaders.

~~~python
import yaml

def read_simple_yaml(raw: bytes):
    if type(raw) is not bytes or not (0 < len(raw) <= 8192):
        raise ValueError("Invalid YAML size")

    data = yaml.safe_load(raw)
    if type(data) is not dict:
        raise ValueError("Expected YAML mapping")
    return data
~~~

**Ví dụ trên chưa phải validator đầy đủ**: nó chưa kiểm shape/key/value, graph depth/aliases, số nodes hoặc business authorization. Phải thêm schema cụ thể trước khi dùng kết quả.

### 12.2. Anchors/aliases có thể tạo graph, không chỉ tree

YAML cho phép định nghĩa một node rồi tham chiếu lại. Một loader có thể tạo **shared references** hoặc cycles, tùy cú pháp/implementation. Dù không dựng custom Python classes, đồ thị này vẫn có thể làm code **deep merge, flatten, recursive walk hoặc serialize lại** tốn tài nguyên.

### 12.3. Tránh traversal vô hạn

Với một graph đã được tạo, nếu cần walk để kiểm tra business invariants, phải **theo dõi object identities đã thăm** hoặc từ chối aliases/cycles khi use case chỉ cho tree.

~~~python
def validate_tree_shape(root, max_nodes=200, max_depth=10):
    # Kiểm tra sau parse; không thay parser-level limits.
    stack = [(root, 0)]
    visited = set()
    nodes = 0

    while stack:
        value, depth = stack.pop()
        if depth > max_depth:
            raise ValueError("Tree too deep")

        nodes += 1
        if nodes > max_nodes:
            raise ValueError("Too many values")

        if type(value) in (dict, list):
            identity = id(value)
            if identity in visited:
                # Hợp đồng này không cho phép alias hoặc cycle.
                raise ValueError("Shared references or cycle")
            visited.add(identity)

            children = (
                list(value.keys()) + list(value.values())
                if type(value) is dict else value
            )
            stack.extend((child, depth + 1) for child in children)

        elif type(value) not in (str, int, float, bool, type(None)):
            raise ValueError("Unsupported scalar type")
~~~

**Giới hạn:** Mã trên phân bổ danh sách keys/values và chạy sau khi loader đã dựng graph; nó **không thể hồi tố ngăn resource exhaustion ở loader**. Nếu YAML do nguồn không tin cậy gửi và rủi ro cao, cần **parser limits, từ chối unsupported tags/aliases, hoặc isolation**, chứ không chỉ duyệt graph sau parse. Các giá trị như timestamp/binary do safe loader có thể được xử lý theo schema riêng thay vì mặc định tin.

### 12.4. Định nghĩa “safe” theo use case

`safe_load` nói về **giảm khả năng arbitrary object construction**, không bảo đảm bất kỳ YAML nào cũng rẻ để parse hoặc business-valid. Nếu sản phẩm chỉ cần một config hẹp, **JSON hoặc typed config schema** đôi khi đơn giản hơn YAML có aliases/tags.

## 13. Java: native serialization và giới hạn của class filtering

`java.io.ObjectInputStream` có thể khôi phục object graphs theo native Java serialization. Các classes có thể có deserialization hooks và logic đi kèm. **Không đọc untrusted native serialization streams** chỉ vì chúng đến qua một kết nối TLS hoặc queue nội bộ.

### 13.1. Anti-pattern

~~~java
// KHÔNG AN TOÀN nếu data từ request hoặc nguồn chưa tin.
// ObjectInputStream in = new ObjectInputStream(inputStream);
// Object obj = in.readObject();
~~~

Không nên deserialize một graph rồi dùng `instanceof AllowedDto` làm biện pháp duy nhất: các side effects trong quá trình đọc graph có thể xảy ra **trước khi** kiểm tra kiểu của root object.

### 13.2. ObjectInputFilter là lớp giới hạn bổ sung

Java cung cấp **serialization filtering** (ví dụ theo JEP 290, các cơ chế được mở rộng ở một số JDKs) để giới hạn loại object/depth/refs/bytes trong khi đọc. Nếu phải xử lý một định dạng native legacy, có thể cấu hình **filter nghiêm ngặt** theo classes cụ thể.

Ví dụ minh họa logic filter:

~~~java
import java.io.ObjectInputFilter;

ObjectInputFilter filter = info -> {
    if (info.depth() > 8 ||
        info.references() > 200 ||
        info.streamBytes() > 65536 ||
        info.arrayLength() > 1000) {
        return ObjectInputFilter.Status.REJECTED;
    }

    Class<?> type = info.serialClass();

    // Không phải mọi callback chứa class; vẫn kiểm limits trước.
    if (type == null) {
        return ObjectInputFilter.Status.UNDECIDED;
    }
    if (type == com.example.dto.OrderTransfer.class ||
        type == java.lang.String.class) {
        return ObjectInputFilter.Status.ALLOWED;
    }

    return ObjectInputFilter.Status.REJECTED;
};

// Sau khi tạo ObjectInputStream cho một nguồn được kiểm soát:
// input.setObjectInputFilter(filter);
// Object result = input.readObject();
~~~

**Quan trọng:** Đây chỉ là **mẫu minh họa**. Một graph thực tế có thể chứa arrays, collections, enums, primitive arrays hoặc những types phụ trợ hợp lệ và phải được phân tích đúng. Đừng sao chép filter rồi bỏ qua lỗi khi nó reject graph, cũng đừng mở rộng nó thành `java.*` hoặc `*` một cách tùy tiện. Một allowlisted class vẫn có thể có **side effects hoặc logic bugs**.

### 13.3. Filter không biến unsafe serialization thành data-only

- Filters hoạt động theo cơ chế và callback contracts của JDK tương ứng, không nhất thiết xác minh mọi property value/domain relation.
- Một class có trong allowlist **không tự an toàn** nếu hooks của nó nguy hiểm.
- Object graph có thể gây DoS qua những cấu trúc hoặc behavior không được filter bao quát.
- Classpath/dependency changes có thể thay đổi khả năng xảy ra gadget chains.
- Những phương thức deserialize khác trong cùng ứng dụng có thể không dùng filter này.

**Ưu tiên thay native serialization ở external boundary bằng JSON/Protobuf/Avro với DTO đã thiết kế.**

### 13.4. Java deserialization không phải gọi mọi constructor

Với Java Serializable objects, runtime có lifecycle khôi phục đặc biệt; không phải constructor của mọi serializable class đều được gọi theo cách như `new` thông thường. Chính những hooks/deserialization behaviors và logic quanh collections mới cần review. Tránh viết quy tắc bảo mật kiểu “chỉ cần constructor không làm việc gì nguy hiểm”.

## 14. Java/Jackson: ranh giới polymorphic mapping

Với JSON mapper như Jackson, việc bind JSON tới **một DTO class cố định** thường có bề mặt khác với bật **polymorphic default typing** cho arbitrary class names.

### 14.1. Map tới type cố định

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import java.util.List;

record ItemInput(String sku, int quantity) {}
record CreateOrderInput(String customerId, List<ItemInput> items) {}

ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();

// Body đã được HTTP layer giới hạn size.
// Chỉ bind vào DTO cụ thể, không dùng arbitrary class name từ input.
CreateOrderInput dto =
    mapper.readValue(jsonBody, CreateOrderInput.class);
~~~

**Sau mapping** phải kiểm tra nulls, collection limits, string constraints, numeric ranges, duplicates nếu contract yêu cầu, và actor/tenant authorization. `FAIL_ON_UNKNOWN_PROPERTIES` giúp giảm overposting qua unknown fields nhưng **không tự làm graph business-valid**; mapper vẫn có thể gọi constructors/setters của **lớp đã chọn**.

### 14.2. Polymorphic type identifiers cần mapping cố định

Nếu endpoint có nhiều variants, hãy dùng **explicit discriminator** như `kind="text"` hoặc `kind="image"`, rồi ánh xạ đến **một tập DTOs đã audit**. Jackson hỗ trợ nhiều cơ chế type metadata và `PolymorphicTypeValidator` trong các API tương ứng. Cấu hình tùy phiên bản; không tự bật broad default typing để JSON chọn class name tùy ý.

Một chính sách ứng dụng đơn giản:

~~~text
kind = "text"  -> TextBlockInput
kind = "image" -> ImageBlockInput
other          -> reject
~~~

Với mỗi subtype, kiểm schema/authorization riêng. **Một allowlist package prefix rộng** có thể vẫn bao gồm classes không intended; hãy ưu tiên danh sách subtypes cụ thể khi có thể.

### 14.3. Không cho input chọn target class bằng reflection

~~~text
// Anti-pattern concept, không phải Java API khuyến nghị:
className = json["class"]
type = Class.forName(className)
mapper.readValue(json, type)
~~~

Đó là trao cho input năng lực chọn bất kỳ class có mặt trong runtime. Thay bằng **enum → explicit classes**, không suy class name từ chuỗi.

### 14.4. Từ chối sai khác cấu trúc và duplicate keys

Các JSON parsers có thể xử lý duplicate keys khác nhau. Nếu một gateway/WAF và Jackson mapper không thống nhất “first wins/last wins”, một field như `role` hoặc `tenantId` có thể trở nên mơ hồ. Với fields nhạy cảm, cấu hình duplicate-detection hoặc parser-level validation tương ứng; chỉ đặt `FAIL_ON_UNKNOWN_PROPERTIES` không tự giải quyết duplicates.

## 15. JavaScript/Node.js: JSON.parse không tự gây prototype pollution

JavaScript `JSON.parse` giải mã JSON thành primitives/arrays/objects. **Bản thân việc parse một chuỗi JSON chứa key `__proto__` không có nghĩa prototype của mọi object đã bị ô nhiễm**. Rủi ro thường xuất hiện khi code hoặc thư viện **deep merge, copy properties, resolve paths hoặc ghi keys động** bằng cách có thể tác động đến prototype chain.

### 15.1. Ví dụ anti-pattern với dynamic property merge

~~~javascript
const input = JSON.parse(
  '{"__proto__":{"isAdmin":true}}'
);

// KHÔNG NÊN: copy mọi key user cung cấp vào object có prototype.
// Tùy API/runtime, __proto__ có thể ảnh hưởng prototype của target.
const target = {};
Object.assign(target, input);
~~~

Không khẳng định đoạn này sẽ sửa `Object.prototype` toàn cục trong mọi runtime; vấn đề có thể là **prototype của target object** bị thay đổi qua inherited setter. Những thư viện recursive merge có thể tạo tác động khác, tùy implementation.

### 15.2. Chọn fields tường minh và kiểm exact shape

~~~javascript
const MAX_ITEMS = 20;

function isRecord(value) {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value) &&
    Object.getPrototypeOf(value) === Object.prototype;
}

function parseCreateOrderData(jsonText) {
  if (typeof jsonText !== "string" ||
      new TextEncoder().encode(jsonText).length > 16384) {
    throw new TypeError("Invalid request size");
  }

  const input = JSON.parse(jsonText);

  if (!isRecord(input)) {
    throw new TypeError("Expected object");
  }

  const keys = Object.keys(input).sort();
  if (JSON.stringify(keys) !==
      JSON.stringify(["customerId", "items"])) {
    throw new TypeError("Unexpected fields");
  }

  if (typeof input.customerId !== "string" ||
      !/^customer-[0-9]{1,12}$/u.test(input.customerId) ||
      !Array.isArray(input.items) ||
      input.items.length < 1 ||
      input.items.length > MAX_ITEMS) {
    throw new TypeError("Invalid order input");
  }

  const items = input.items.map((item) => {
    if (!isRecord(item) ||
        Object.keys(item).sort().join(",") !==
          "quantity,sku" ||
        typeof item.sku !== "string" ||
        !/^SKU-[A-Z0-9-]{1,24}$/u.test(item.sku) ||
        !Number.isInteger(item.quantity) ||
        item.quantity < 1 ||
        item.quantity > 100) {
      throw new TypeError("Invalid item");
    }

    return {
      sku: item.sku,
      quantity: item.quantity
    };
  });

  return {customerId: input.customerId, items};
}
~~~

Đây là **hợp đồng DTO data-only**, không cho dynamic class creation hoặc tùy ý merge keys. `TextEncoder` để đo UTF-8 bytes là minh họa; **giới hạn request bytes tốt nhất vẫn phải áp ở HTTP ingress trước khi nạp toàn bộ body vào RAM**.

### 15.3. Hạn chế của ví dụ JavaScript

- `JSON.parse` mặc định có thể chấp nhận duplicate keys với semantics nhất định; nếu ứng dụng có yêu cầu từ chối duplicate, cần parser/validation phù hợp ở ingress, không chỉ `Object.keys` sau parse.
- `TextEncoder().encode` tạo một bản bytes trong memory; với dữ liệu rất lớn cần cap streaming trước đó.
- `isRecord` dựa trên prototype của plain JSON objects; nếu nguồn dữ liệu là structured clone, cross-realm hoặc custom objects, cần adapter/contract khác.
- `Number.isInteger` không đảm bảo an toàn với mọi giá trị lớn; cần kiểm bounds, và nếu cần độ chính xác lớn thì dùng typed decimal/integer handling.
- Object DTO sau parse vẫn cần **authorization theo tenant/resource**; return object không phải domain entity có quyền.

### 15.4. Tên key đặc biệt cần xử lý theo use case

Các chuỗi như `__proto__`, `prototype` hoặc `constructor` có thể nguy hiểm với một số dynamic merge/path APIs. Cách tốt hơn là **không cho bất kỳ arbitrary key nào** khi schema chỉ cần `customerId` và `items`. Nếu tính năng thật sự cần map với keys tự do, dùng `Map` hoặc dictionary không prototype với key policy, không truy cập/ghi arbitrary property chains trên những objects chứa quyền.

## 16. .NET: tránh legacy object formatters, ưu tiên typed JSON

Các legacy native deserializers như **BinaryFormatter** được xem là không phù hợp với dữ liệu chưa tin cậy và đã bị hạn chế/loại bỏ ở các runtime hiện đại. Với API mới, nên dùng **System.Text.Json** hoặc một data format có schema cố định.

### 16.1. Ví dụ typed DTO dùng System.Text.Json

~~~csharp
using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Text.Json.Serialization;

public sealed record ItemInput(string Sku, int Quantity);
public sealed record CreateOrderInput(
    string CustomerId,
    List<ItemInput> Items
);

public static class OrderInputParser
{
    public static CreateOrderInput Parse(ReadOnlySpan<byte> raw)
    {
        if (raw.Length == 0 || raw.Length > 16384)
            throw new ArgumentException("Invalid body size");

        var options = new JsonSerializerOptions
        {
            PropertyNameCaseInsensitive = false,
            MaxDepth = 16,
            UnmappedMemberHandling =
                JsonUnmappedMemberHandling.Disallow
        };

        var result =
            JsonSerializer.Deserialize<CreateOrderInput>(
                raw, options
            );

        if (result is null ||
            result.CustomerId is null ||
            result.Items is null ||
            result.Items.Count == 0 ||
            result.Items.Count > 20)
            throw new ArgumentException("Invalid order");

        // Cần kiểm tiếp SKU, quantity và ID theo hợp đồng.
        return result;
    }
}
~~~

`JsonUnmappedMemberHandling.Disallow` minh họa API **.NET 8+**; với runtime cũ hơn cần cấu hình/API tương đương hoặc validate fields bằng parser phù hợp. `MaxDepth` giới hạn độ sâu parser, nhưng vẫn cần list/string limits và kiểm tra **actor/tenant authorization**.

### 16.2. Chú ý với polymorphism và converters

Một custom `JsonConverter` hoặc cấu hình polymorphism có thể làm nhiều việc hơn primitive parsing. Nếu converter nhận input rồi tự **resolve type, truy cập filesystem/network hoặc gọi service**, nó trở thành một **interpreter hook** cần audit. Ưu tiên converters thuần, bounded, không side effects.

### 16.3. Không cho phép mọi class qua binder

Với legacy native serialization, một custom type binder hoặc class resolver quá rộng **không tạo trust boundary an toàn**. Tốt hơn là migrate sang typed DTO; nếu còn phải hỗ trợ định dạng cũ từ nguồn được kiểm soát, dùng strong isolation, dependency review, filters/allowlists theo implementation và kế hoạch loại bỏ.

## 17. PHP: unserialize và magic methods

Trong PHP, `unserialize` có thể tái tạo PHP objects theo dữ liệu tuần tự hóa; tùy các classes hiện có, magic methods như `__unserialize`, `__wakeup` hoặc logic sau đó có thể tạo behavior ngoài mong đợi.

### 17.1. Không deserialize PHP objects từ request

~~~php
<?php
// KHÔNG NÊN cho dữ liệu từ request/queue chưa tin:
// $value = unserialize($userSuppliedBytes);
~~~

Một option như `allowed_classes` có thể **giảm phạm vi classes có thể khôi phục**, nhưng không nên xem là giải pháp thay thế data-only format/schema/authorization hoặc một bảo đảm loại bỏ mọi rủi ro về tài nguyên.

### 17.2. Ưu tiên json_decode và kiểm tra shape

~~~php
<?php
function parseOrder(string $raw): array {
    if (strlen($raw) === 0 || strlen($raw) > 16384) {
        throw new InvalidArgumentException("Invalid body size");
    }

    $data = json_decode(
        $raw,
        true,
        16,
        JSON_THROW_ON_ERROR
    );

    if (!is_array($data)) {
        throw new InvalidArgumentException("Expected object");
    }
    $keys = array_keys($data);
    sort($keys, SORT_STRING);
    if ($keys !== ["customerId", "items"]) {
        throw new InvalidArgumentException("Unexpected structure");
    }

    if (!is_string($data["customerId"]) ||
        !preg_match('/^customer-[0-9]{1,12}$/D',
                    $data["customerId"]) ||
        !is_array($data["items"]) ||
        !array_is_list($data["items"]) ||
        count($data["items"]) < 1 ||
        count($data["items"]) > 20) {
        throw new InvalidArgumentException("Invalid order input");
    }

    foreach ($data["items"] as $item) {
        if (!is_array($item)) {
            throw new InvalidArgumentException("Invalid item shape");
        }
        $itemKeys = array_keys($item);
        sort($itemKeys, SORT_STRING);
        if ($itemKeys !== ["quantity", "sku"] ||
            !is_string($item["sku"]) ||
            !preg_match('/^SKU-[A-Z0-9-]{1,24}$/D',
                        $item["sku"]) ||
            !is_int($item["quantity"]) ||
            $item["quantity"] < 1 ||
            $item["quantity"] > 100) {
            throw new InvalidArgumentException("Invalid item");
        }
    }

    return $data;
}
~~~

**Giới hạn ví dụ:** `json_decode(..., true)` có thể khiến JSON objects và arrays cùng trở thành PHP arrays; `array_is_list` (PHP 8.1+) giúp kiểm tra danh sách nhưng không chứng minh mọi JSON shape hoàn toàn tương đương nhau. Vẫn cần chính sách duplicate keys ở parser, xử lý version/schema và customer/tenant authorization. Không copy nguyên thành API production khi chưa kiểm chứng contract và runtime thật.

## 18. Signed/encrypted payloads và dữ liệu stored: provenance vẫn quan trọng

Một hệ thống có thể dựa vào **HMAC, chữ ký số, encryption hoặc TLS** để bảo vệ serialized data. Chúng giúp một số mục tiêu về nguồn/tính toàn vẹn/bảo mật truyền tải, nhưng **không biến arbitrary object deserialization thành một parser data-only**.

### 18.1. Authentication của bytes có ích ở đâu?

Nếu một cookie session chứa opaque token/HMAC-protected data, backend có thể phát hiện payload bị sửa bởi client **trước khi xử lý semantic content**. Đó là kiểm soát quan trọng. Tuy nhiên:

- Key có thể bị lộ/rotate sai.
- Kênh/producer nội bộ vẫn có bug hoặc bị compromise.
- Payload cũ có thể được replay nếu thiếu expiry/nonce/version policy.
- Format có thể chứa class names/gadgets dù bytes đến từ một nguồn đã xác thực.
- Việc decode/deserialize trước khi xác minh chữ ký có thể tạo side effects **trước xác thực**.

**Thứ tự nên là:** kiểm size/format giới hạn → xác thực tính toàn vẹn/nguồn với parser tối thiểu nếu protocol yêu cầu → giải mã thành typed data → validate/quyền. Tránh native object deserialization để lấy field cần dùng cho việc xác minh signature.

### 18.2. Dữ liệu database/queue không tự đáng tin

Một payload trong Redis, database hoặc queue có thể xuất phát từ API public trước đó hoặc do một producer ít quyền tạo. **Stored deserialization** là second-order trust boundary: input được lưu hôm nay, một worker đặc quyền hơn đọc ngày mai.

### 18.3. Zero trust đối với graph replay

Không cho dữ liệu serialized cũ tự khôi phục **capabilities, session objects, file handles hoặc actor privileges** mà không xác thực lại theo ngữ cảnh hiện tại. Ưu tiên lưu **opaque IDs, versioned DTOs và trạng thái dữ liệu**, còn quyền và service dependencies được tạo từ server context ở thời điểm xử lý.

## 19. Khi cần một graph thật: dùng node IDs và edge list có schema

Không phải hệ thống nào cũng có thể thay object graph bằng một tree. Workflows, dependency graphs, diagrams hoặc access-control models có thể cần nhiều nodes, shared references và cycles hợp lệ. **Vẫn có thể nhận graph từ client mà không nhận arbitrary runtime object serialization**.

### 19.1. Biểu diễn graph như dữ liệu thuần

Ví dụ một workflow:

~~~json
{
  "version": 1,
  "nodes": [
    {"id": "start", "kind": "start"},
    {"id": "review", "kind": "review"},
    {"id": "done", "kind": "finish"}
  ],
  "edges": [
    {"from": "start", "to": "review"},
    {"from": "review", "to": "done"}
  ]
}
~~~

Đây là **danh sách data records**, không yêu cầu client cung cấp tên class Java/Python/PHP, object address, method hoặc constructor. Ứng dụng có thể dùng chính schema để định nghĩa những nodes/edges được phép.

### 19.2. Validate cấu trúc trước graph construction

Các điều kiện cần có:

1. Root có đúng `version`, `nodes` và `edges`.
2. `nodes`/`edges` là lists, với size bounded.
3. Mỗi node ID là string có giới hạn length/charset và **duy nhất**.
4. `kind` thuộc enum cố định; không map sang arbitrary runtime class.
5. Mọi edge source/destination **trỏ tới node ID tồn tại trong graph**.
6. Không có fields ngoài contract như `executeClass` hoặc `runOnLoad`.
7. Nếu chỉ cho DAG, **cycles bị từ chối bằng graph algorithm có chi phí bounded**.
8. Nếu cycles được phép, mọi traversal phải có visited-set/budget.
9. Actor có quyền tạo workflow và gắn những tài nguyên được tham chiếu.
10. Chỉ sau validation mới tạo business objects và side effects.

### 19.3. Ví dụ xác thực graph bằng JavaScript data-only

~~~javascript
const ALLOWED_KINDS = new Set(["start", "review", "finish"]);
const MAX_NODES = 100;
const MAX_EDGES = 200;

function isRecord(value) {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function validateWorkflowGraph(input) {
  if (!isRecord(input) ||
      input.version !== 1 ||
      !Array.isArray(input.nodes) ||
      !Array.isArray(input.edges) ||
      input.nodes.length > MAX_NODES ||
      input.edges.length > MAX_EDGES) {
    throw new TypeError("Invalid workflow structure");
  }

  const ids = new Set();

  for (const node of input.nodes) {
    if (!isRecord(node) ||
        typeof node.id !== "string" ||
        !/^[a-z][a-z0-9-]{0,31}$/u.test(node.id) ||
        !ALLOWED_KINDS.has(node.kind) ||
        Object.keys(node).sort().join(",") !== "id,kind" ||
        ids.has(node.id)) {
      throw new TypeError("Invalid workflow node");
    }
    ids.add(node.id);
  }

  for (const edge of input.edges) {
    if (!isRecord(edge) ||
        typeof edge.from !== "string" ||
        typeof edge.to !== "string" ||
        Object.keys(edge).sort().join(",") !== "from,to" ||
        !ids.has(edge.from) ||
        !ids.has(edge.to)) {
      throw new TypeError("Invalid workflow edge");
    }
  }

  // Business rules như "một start duy nhất", "finish reachable",
  // không cycles và authorization phải kiểm tra riêng.
  return {
    nodes: input.nodes.map(n => ({id: n.id, kind: n.kind})),
    edges: input.edges.map(e => ({from: e.from, to: e.to}))
  };
}
~~~

**Giới hạn:** Đây là ví dụ validate đối với **object data-only đã được tạo từ trusted JSON parser**. Cần byte/depth/duplicate-key limits tại ingress, exact root fields, tối đa string lengths và thêm rules của workflow. `isRecord` ở ví dụ chỉ kiểm object không phải array; nếu input có thể là objects với custom prototypes ngoài JSON, cần **type/prototype checks** như phần JavaScript trước đó.

### 19.4. Nếu graph phải là DAG

Có thể dùng **topological sort/Kahn's algorithm** trên node IDs; nếu không thể xử lý hết nodes thì graph có cycle. Với \(V\) nodes và \(E\) edges, thuật toán có thể chạy O(V+E) khi dùng adjacency list/indegree counters phù hợp. Điều này **dễ budget hơn** recursive traversal không có visited-set.

### 19.5. Phân biệt graph reference và resource reference

Một edge `"from":"start","to":"review"` trỏ tới **node ID trong cùng request**. Một field `"targetAccountId":"acct-123"` trỏ tới **domain resource bên ngoài**. Cái thứ hai cần **authorization lookup** theo actor/tenant, không chỉ `ids.has(...)`.

## 20. Không đưa capabilities vào input graph

Một domain object có thể giữ **service dependencies** như filesystem, repository, HTTP client, payment gateway hoặc command runner. Chúng là những **capabilities** được ứng dụng cấp, không phải data để client tự dựng.

### 20.1. Anti-pattern: hydrate domain object có quyền từ payload

~~~text
client data
  -> class name + constructor args + config fields
  -> instantiate service-backed object
  -> call onLoad / afterDeserialize / execute
~~~

Ngay cả khi một class được audit riêng, việc input có thể **chọn cách nối các services** hoặc trigger behavior vẫn có thể vi phạm trust boundary.

### 20.2. Chuyển từ data sang command do server quyết định

~~~text
Client:
  {"kind":"sendNotification", "templateId":"welcome"}

Server:
  authenticate actor
  validate command schema
  authorize templateId, recipient and operation
  resolve approved service dependency
  perform action with idempotency/transaction controls
~~~

Input chọn một **business intent** từ allowlist, không chọn class có phương thức `send()` hay một path đến module thực thi.

### 20.3. Tách DTO khỏi dependency injection container

Không bind generic input trực tiếp vào một DI container, factory registry hoặc service locator bằng name/type từ input. Các dependencies nên được đưa vào handlers do **server chọn** sau authorization. Việc một field tên `handler` có giá trị string không tự gây RCE; rủi ro là **mã tiêu thụ nó như một class/callable locator**.

## 21. Object graph consistency: đúng kiểu chưa đủ

Nhiều lỗi business logic xuất hiện khi graph hợp lệ về syntax nhưng **không nhất quán về quan hệ**.

### 21.1. Mối liên kết owner/tenant

~~~text
Order.tenant = Tenant A
Order.customer -> Customer from Tenant B
Order.items -> SKU only available in Tenant C
~~~

Một graph có thể chứa toàn bộ objects với class names/field types hợp lệ nhưng vẫn vi phạm **domain invariants và authorization boundaries**.

### 21.2. Cùng một đối tượng xuất hiện hai lần

Nếu message chứa cùng `id` nhưng hai bản ghi nội dung khác nhau:

~~~json
{
  "nodes": [
    {"id": "review", "kind": "review"},
    {"id": "review", "kind": "finish"}
  ]
}
~~~

Ứng dụng phải **từ chối duplicate IDs**, không để tầng A lấy bản đầu và tầng B lấy bản cuối. Nếu graph format có explicit aliases/references, hãy quy định liệu một reference có được trỏ nhiều lần không và **nó phải trỏ tới cùng bản ghi nào**.

### 21.3. Cycles và traversal

Một workflow có cycle không hợp lệ nếu đặc tả yêu cầu DAG; trong mô hình graph tổng quát, cycle có thể hợp lệ. **Business contract phải quyết định**, không để deserializer tự "fix" bằng cách cắt edges hoặc copy objects mà không ghi nhận.

### 21.4. Transactional invariants

Sau khi graph validation, side effects có thể trải qua nhiều DB writes. Cần transaction/idempotency và recheck permissions trong vùng có race condition. Schema validation không giải quyết trường hợp target bị chuyển tenant hoặc đã bị xóa trước khi commit.

### 21.5. Không trust graph state flags từ client

Fields như `isVerified`, `approvedAt`, `isAdmin`, `ownerId`, `status`, `workflowCompleted` hoặc `lastPaymentId` thường được server quản lý. Đừng nhận chúng trong create/update DTO nếu actor không có capability sửa tương ứng.

## 22. Versioning và migration của serialized data

Serialized data có thể sống lâu hơn phiên bản ứng dụng. Nếu một service lưu **raw native object graph** vào cache/database, khi code/dependencies nâng cấp có thể phát sinh vấn đề compatibility và security.

### 22.1. Versioned data contract

Một message đơn giản:

~~~json
{
  "schemaVersion": 2,
  "order": {
    "customerId": "customer-42",
    "items": [{"sku": "SKU-1", "quantity": 2}]
  }
}
~~~

Server map `schemaVersion` tới **một tập schema/DTO đã được deploy**, không dùng version string để tạo arbitrary path, class name, URL hoặc dynamic import.

~~~text
version = 1 -> approved OrderV1Decoder -> mapped to current DTO
version = 2 -> approved OrderV2Decoder -> mapped to current DTO
other       -> reject with unsupported version
~~~

### 22.2. Không rehydrate legacy objects chỉ để migrate

Nếu migration đọc dữ liệu lịch sử từ database, đừng mặc định nó đáng tin chỉ vì nằm ở hệ thống nội bộ. Nếu data cũ được tạo bởi một API ít quyền hoặc qua thư viện unsafe, **migration worker có quyền cao** có thể tạo cơ hội second-order deserialization vulnerabilities.

### 22.3. Safe migration strategy

1. Kiểm kê định dạng, producers/consumers và quyền truy cập.
2. Xác định phiên bản cũ nào thực sự cần hỗ trợ.
3. Giảm đặc quyền của migration worker; isolate nếu phải đọc legacy format.
4. Convert sang **data-only typed DTOs**, không chuyển native objects tùy ý.
5. Kiểm size/depth/types/ids và authorization ngữ cảnh mới.
6. Ghi dữ liệu mới với version/schema rõ, kiểm hash/integrity khi cần.
7. Quản lý rollback và deprecation; không mở lại unsafe deserializer vĩnh viễn.

### 22.4. Không ghi object graph gồm active services vào session/cache

Session state nên lưu user/session identifiers, scopes/claims đã được xác minh với expiry, và **dữ liệu thuần tối thiểu**. Database connections, service instances hoặc các objects chứa quyền không phù hợp để serialize vào state do client/worker khác có thể đọc/ghi.

## 23. Trust boundary trong event bus, queue và cache

Một payload đi từ API vào queue rồi được worker đọc có thể thay đổi **độ đặc quyền** theo hop:

~~~mermaid
flowchart TD
    A["Untrusted HTTP input"] --> B["API validation"]
    B --> C["Queue event / cache record"]
    C --> D["Worker with DB/network capabilities"]
    D --> E["Deserialization + business processing"]
    E --> F["Side effects"]
    C -. "Persistence không cấp trust" .-> G["Revalidate schema, identity, permissions"]
    G --> E
~~~

### 23.1. Cần kiểm tra gì ở worker?

- Event type/version trong allowlist.
- Producer identity/authentication khi hệ thống có cơ chế tương ứng.
- Data-only schema và kích thước trước parse.
- Chỉ có các DTO variants cần thiết, không arbitrary class names.
- Idempotency key, replay/expiry hoặc event ordering theo workflow.
- Resource ownership/tenant checks tại thời điểm **worker thực thi**.
- Failure handling/poison-message queue và retry budget.

### 23.2. “Internal only” không phải lý do bỏ validation

Queue có thể nhận dữ liệu từ nhiều services với mức tin cậy khác nhau. A service bị compromise hoặc cấu hình sai có thể gửi events ảnh hưởng đến worker. Không dùng định dạng native arbitrary objects chỉ vì queue nằm trong VPC.

### 23.3. Retry loops làm nặng DoS

Một payload khiến deserializer tốn CPU/memory có thể bị queue retry liên tục. Bảo vệ bằng **attempt limit, dead-letter queue, backoff có quota và poison-message handling**, không gửi lại vô hạn cùng một message sau parse failure.

### 23.4. Cache serialization

Một cache key có thể bị nhiều actors tác động, hoặc bị poison qua dữ liệu stored từ user. Nếu đọc cache rồi deserialize native object graph, attacker có thể có đường **second-order** qua cache write path. Cần cache key namespace, provenance, access control và data-only formats.

## 24. Defense in depth và điều gì không được nhầm với lời giải hoàn chỉnh

| Lớp | Vai trò | Không thay thế |
| --- | --- | --- |
| **Không dùng native unsafe format** | Loại bỏ một nhóm object construction/gadget risks tại boundary. | Không thay business/schema checks. |
| Data-only parser | Giữ input ở primitives/containers theo format. | Không tự đảm bảo giới hạn tài nguyên. |
| Typed DTO/schema | Hạn chế fields, types, enums, collection sizes. | Không tự kiểm authorization. |
| Exact subtype allowlist | Không cho input chọn arbitrary runtime classes. | Không chứng minh mọi allowed class vô hại. |
| Graph limits | Bounded depth/nodes/edges/refs/aliases. | Không thay type safety hoặc authz. |
| Object filters | Giảm classes/chi phí trong legacy deserializer. | Không làm unsafe native graph tự thành dữ liệu thuần. |
| Format integrity | HMAC/chữ ký/producer authentication. | Không sửa unsafe decoder hoặc bug từ producer đáng tin. |
| Isolation | Giảm quyền của parser worker, file/network limits. | Không thay semantic validation. |
| Domain validation | Relationship, invariant, ownership checks. | Không hồi tố side effects của unsafe deserialize. |
| Safe downstream APIs | SQL parameters, output encoding, no code eval. | Không ngăn graph DoS từ parser trước đó. |
| Observability | Phát hiện anomalies, incident triage. | Không làm payload đang xử lý tự an toàn. |

### 24.1. Phòng vệ theo thứ tự

**Kiến trúc ưu tiên:** không bao giờ cho input chọn arbitrary runtime class → dùng parser data-only → kiểm schema và ngân sách graph → tạo domain object bằng code tin cậy → kiểm quyền → thực hiện side effects.

### 24.2. Không chỉ dùng blacklist của class names

Gadget/unsafe behavior có thể xuất hiện ở các classes mới sau dependency update. Blacklist vài tên class không có tính bao phủ. **Strict allowlist** và quan trọng hơn là **tránh dynamic native object construction**.

### 24.3. Quota input bytes là cần nhưng chưa đủ

Một payload nhỏ có thể tạo graph có nhiều aliases, khiến deep traversal, lazy computation hoặc reserialization phình to. Phải giới hạn **work thực tế và cấu trúc graph** nơi engine cho phép, kèm isolation khi không chứng minh được bound.

## 25. Resource controls và operational containment

### 25.1. Giới hạn theo đường request

| Điểm | Controls | Bất biến |
| --- | --- | --- |
| API gateway | Body bytes, content type, rate limit, timeout | Input vượt limit không vào parser. |
| Decompress/decode | Max expanded bytes, encoding validity | Không biến một payload nhỏ thành dữ liệu quá lớn. |
| Parser/deserializer | Depth, refs, collections, class policy | Không tạo object graph ngoài budget. |
| Mapper/validator | Iterative/visited traversal, max work | Không vô hạn với shared refs/cycles. |
| Worker/process | CPU, memory, wall-clock, concurrency | Một payload không chiếm hết service. |
| Database/actions | Transaction, tenant limits, idempotency | Graph không tạo side effects ngoài quyền. |
| Logging/telemetry | Structured events, redaction, quotas | Không log raw PII/secrets hoặc recursive graph dump. |

### 25.2. Timeout khác với hủy computation

Một HTTP deadline có thể chỉ ngừng chờ response, trong khi deserializer vẫn đang chạy đồng bộ trên worker. Với một format hoặc graph không thể bảo đảm độ phức tạp, có thể cần **process isolation có khả năng terminate**, hạn chế file/network và giới hạn số jobs đồng thời.

### 25.3. Serializing object graph để log có thể gây DoS tiếp

Khi gặp lỗi deserialize, **không tự động gọi `toString()`/`repr()`/deep JSON serialization cho toàn bộ graph**. Một graph có cycles, getters hoặc recursive methods có thể làm logging chậm, tràn stack hoặc kích hoạt side effects. Log metadata: request ID, schema version, reason code, size và caller identity đã được xác thực.

### 25.4. Memory và garbage collection

Một graph lớn không chỉ chiếm RAM tại thời điểm parse; nó có thể làm tăng GC pressure, latency và tạo backpressure ở hàng đợi. Monitor **peak allocations, retained memory, GC pauses, parsed objects/request và queue depth**, không chỉ thời gian parse trung bình.

## 26. Kiểm thử đồ thị không tin cậy: ma trận

| Nhóm | Input/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Valid DTO | Đúng fields/types/bounds | Parse, validate và map đúng. |
| Missing field | Thiếu field bắt buộc | Từ chối trước domain action. |
| Unknown field | Thêm `ownerId`/`isAdmin` | Từ chối hoặc xử lý theo chính sách rõ. |
| Wrong type | String thay số, object thay string | Từ chối, không ép kiểu mơ hồ. |
| Duplicate key | JSON/YAML có cùng key hai lần | Parser policy nhất quán, không first/last mismatch. |
| Polymorphic type | `kind` ngoài enum | Không instantiate class ngoài allowlist. |
| Class name injection | Field yêu cầu runtime class tùy ý | Không có dynamic class resolution từ input. |
| Allowed subtype | Subtype DTO được duyệt | Vẫn validate fields/authorization. |
| Unexpected constructor/hook | Legacy object format có lifecycle behavior | Không gọi hook từ untrusted input; thử trong isolation. |
| Deep nesting | Hàng trăm cấp nested | Bị parser/max-depth quota từ chối. |
| Wide collection | Danh sách rất nhiều nodes/items | Bị size/cardinality limit từ chối. |
| Alias fanout | Nhiều refs trỏ chung node | Có alias policy/visited-set và bounded work. |
| Cycle | A → B → A | Từ chối nếu contract chỉ cho DAG; không infinite traversal. |
| Duplicate node IDs | Hai nodes cùng ID, khác content | Từ chối graph không xác định. |
| Dangling edge | Edge trỏ tới ID không tồn tại | Từ chối trước graph construction. |
| Cross-tenant reference | Graph trỏ resource tenant khác | Backend authorization từ chối. |
| Mass assignment | Input gửi `approved`/`tenantId` | Không cập nhật server-owned fields. |
| Prototype key | `__proto__`/`constructor` trong dynamic key | Không được merge vào objects chứa quyền. |
| Stored payload | Cache/DB chứa dữ liệu từ user cũ | Consumer vẫn revalidate contract. |
| Queue retry | Message parse lỗi liên tục | Retry budget/dead-letter policy hoạt động. |
| Signed payload | Signature fail/replay/expired | Từ chối trước semantic deserialization. |
| Resource budget | XML/YAML/graph vượt CPU/RAM | Process/worker bị giới hạn, không làm nghẽn service. |
| Serializer upgrade | Runtime/dependency thay đổi | Contract/security tests chạy lại. |
| Logging error | Lỗi chứa raw graph/secret | Log không lộ sensitive data và không recurse. |

### 26.1. Hai thuộc tính phải chứng minh độc lập

**Parsing safety:** Không có arbitrary type/hook execution, external resource access hoặc vượt resource budget từ input chưa tin.

**Business safety:** Một DTO hợp lệ không tự cho phép actor sửa/cấp quyền vào resource ngoài phạm vi. **Không dùng một test "deserialize succeeded" làm bằng chứng cho cả hai**.

### 26.2. Test trên môi trường nào?

Với nghi vấn gadget hoặc resource exhaustion, kiểm thử chỉ nên diễn ra trên **fixture cô lập có quyền hạn thấp**, không dùng credentials thực hoặc payload lấy từ hệ thống sống. Có thể chứng minh hooks không chạy bằng **test doubles instrumented** thay vì tạo exploit chain. Mục tiêu là xác nhận policy, không phải khai thác.

## 27. Ví dụ unit test cho DTO Python

Dưới đây là test dùng `decode_order` ở phần 11 để chứng minh **chỉ nhận dữ liệu đúng hợp đồng**, không cần thực thi bất kỳ unsafe deserializer nào.

~~~python
import json
import pytest

def raw_json(value):
    return json.dumps(value).encode("utf-8")

def valid_order_payload():
    return {
        "customerId": "customer-42",
        "items": [
            {"sku": "SKU-1", "quantity": 2}
        ]
    }

def test_accept_valid_order():
    dto = decode_order(raw_json(valid_order_payload()))
    assert dto.customer_id == "customer-42"
    assert len(dto.items) == 1
    assert dto.items[0].quantity == 2

def test_reject_unknown_root_field():
    value = valid_order_payload()
    value["approved"] = True
    with pytest.raises(ValueError):
        decode_order(raw_json(value))

def test_reject_boolean_quantity():
    value = valid_order_payload()
    value["items"][0]["quantity"] = True
    with pytest.raises(ValueError):
        decode_order(raw_json(value))

def test_reject_oversized_collection():
    value = valid_order_payload()
    value["items"] = value["items"] * 21
    with pytest.raises(ValueError):
        decode_order(raw_json(value))

def test_reject_duplicate_json_keys():
    raw = (
        b'{"customerId":"customer-42",'
        b'"customerId":"customer-99",'
        b'"items":[{"sku":"SKU-1","quantity":2}]}'
    )
    with pytest.raises(ValueError):
        decode_order(raw)

def test_reject_explicit_type_name():
    value = valid_order_payload()
    value["className"] = "some.runtime.Class"
    with pytest.raises(ValueError):
        decode_order(raw_json(value))

def test_reject_nonstandard_number():
    raw = (
        b'{"customerId":"customer-42",'
        b'"items":[{"sku":"SKU-1","quantity":NaN}]}'
    )
    with pytest.raises(ValueError):
        decode_order(raw)
~~~

### 27.1. Vì sao test duplicate fields quan trọng?

Một số JSON parsers có behavior **last-wins** cho duplicate keys; tầng khác có thể dùng first-wins hoặc reject. Với field mang quyền như `ownerId` hoặc `role`, sự bất đồng này có thể tạo **parser differential**. Ví dụ Python đã định nghĩa một policy **reject duplicates** tại thời điểm parse.

### 27.2. Test mà không sử dụng exploit payload

Để xác minh “không có native object reconstruction”, có thể test **đúng API route/controller đang dùng**: đầu vào được parse bằng JSON/DTO và không có call path tới `pickle.loads`, `ObjectInputStream.readObject` hoặc unsafe loader trên request bytes. Với codebase phức tạp, kết hợp code search, instrumentation và unit tests, không cần chạy gadget chain thật.

### 27.3. Test không có side effect khi schema sai

Thiết kế một mock repository/service đếm số lần gọi. Khi body thiếu field, có duplicate keys hoặc graph references không hợp lệ, phải có **0 side-effect calls**. Với legacy deserialization hooks, một test kiểm sau `deserialize` không đủ; cần đánh giá chính **deserializer factory và class policy** trước khi input được giải mã.

## 28. Quy trình code review: từ source đến object construction

Một review hiệu quả theo các bước:

### Bước 1 — Xác định nguồn bytes

Nguồn có thể là HTTP body, cookie, file, cache, queue, DB, API partner, RPC hoặc state do browser gửi. Nếu được lưu lại, truy nguyên **ai đã có khả năng ghi** vào đó, không chỉ nơi hiện tại đang đọc.

### Bước 2 — Xác định API deserialize thật

Phân biệt `json.loads`/`JSON.parse` data-only và native object deserializers, JSON polymorphic mapping, YAML custom tag constructors, serializers có reference preservation. Ghi rõ **library, version, flags và type resolution policy**.

### Bước 3 — Kiểm kiểu được phép tạo

Ai quyết định runtime class/subtype? Có `className`, `$type`, tag YAML, enum `kind`, default typing hoặc resolver tùy ý không? Nếu có dynamic type selection, chuyển về **exact allowlist** hoặc data-only DTO.

### Bước 4 — Tìm hooks và side effects

Review constructors, setters, deserialization callbacks, converters, reflection, callbacks và logic của collections/comparators liên quan. **Không giả định validation sau parse bảo vệ những side effects đã xảy ra trong parser.**

### Bước 5 — Đánh giá graph shape

Có references/aliases/cycles không? Có limits bytes, depth, nodes, edges, array/map sizes, string length, CPU/time và concurrency không? Có recursive traversal không theo dõi visited nodes?

### Bước 6 — Kiểm schema/DTO

Chỉ có fields intended? Duplicate keys bị xử lý nhất quán? Loại số, bool, Unicode/encoding, null, unknown keys và schema versions được kiểm tra đúng không? Dynamic merge có thể gây prototype pollution/overposting không?

### Bước 7 — Kiểm authorization

Graph trỏ tới user, tenant, file, account, order hay workflow nào? Các relationships phải được lookup/authorize bằng **actor context thực**, không dùng object instance hoặc role flags từ payload.

### Bước 8 — Kiểm side effects và sinks tiếp theo

Có SQL, HTML, shell, XPath, template, file path, URL fetch hoặc outbound message từ giá trị trong DTO không? Dùng safe APIs, parameterization và contextual encoding đúng interpreter.

### Bước 9 — Kiểm consumer khác và persistence

Worker queue, cache reader, migration script, cron job và reporting pipeline có đọc lại định dạng này theo **một deserializer khác** không? Cùng serialized bytes có thể vô hại ở API A nhưng trở thành unsafe ở worker B.

### Bước 10 — Kiểm observability và fail closed

Lỗi parser/validation có tạo raw object dump, stack trace, secrets hoặc retry storm không? Khi feature không được hỗ trợ hoặc graph vượt limit, có **reject/quarantine** thay vì fallback unsafe không?

## 29. Khi phát hiện một endpoint deserialize dữ liệu chưa tin

Không phải mọi trường hợp đều có thể suy ra bị khai thác. Cần xác minh **source có thể bị điều khiển không, deserializer có runtime capabilities gì và có side effects/đường lộ dữ liệu nào**.

### 29.1. Khoanh vùng ban đầu

1. Xác định endpoint/queue/file reader đang sử dụng deserializer.
2. Xác định **đúng phiên bản parser/mapper** và cấu hình.
3. Liệt kê producers/consumers và **ai có quyền ghi payload**.
4. Nếu nhận native unsafe object format, cân nhắc **tạm ngừng tính năng hoặc chặn nguồn chưa tin** trong khi có giải pháp thay thế.
5. Giới hạn network/file privileges của worker, body size và concurrency theo khả năng.
6. Không bật một blacklist thủ công như “giải pháp đã hoàn chỉnh”.

### 29.2. Đánh giá phạm vi tác động

- Runtime có nạp arbitrary classes không?
- Có deserialization hooks/gadget-like behaviors trên classpath không?
- Payloads có thể tạo graph sâu/rộng/cyclic không?
- Worker có quyền đọc filesystem, network nội bộ, database hoặc secrets không?
- Có dữ liệu đã lưu/cache/queue chờ xử lý bằng path tương tự không?
- Có actor/tenant/resource relationship bị ghi sai không?
- Có signature/HMAC/replay checks trước khi semantic deserialize không?

### 29.3. Sửa và kiểm chứng

Chuyển boundary sang data-only typed DTO khi có thể; nếu còn legacy format, isolate và cấu hình filters/limits đã được kiểm thử. Viết regression tests cho **invalid types, graph limits, unknown properties, authorization và side-effect absence**. Không chỉ kiểm rằng ứng dụng trả mã lỗi; cần quan sát worker có gọi service/ghi DB trước lỗi hay không.

### 29.4. Telemetry an toàn

Log **request ID, schema ID/version, decoder name, decision, reason code, input bytes, worker budget và actor/tenant đã được xác thực**. Không ghi raw serialized payload nếu có thể chứa PII, credentials hoặc gadget object details; nếu cần evidence, áp quy trình bảo quản được phân quyền.

## 30. Những ngộ nhận phổ biến

**“Deserialize chỉ là đọc dữ liệu vào memory.”** Không đúng với mọi format. Một số deserializers có thể khôi phục classes và gọi hooks/logic trong quá trình đọc.

**“Root object cuối cùng đúng class là đủ.”** Không. Các objects bên trong hoặc callbacks có thể đã chạy trước khi root được kiểm tra.

**“Input từ Redis/database/queue nội bộ mặc định đáng tin.”** Không. Dữ liệu có thể do một client ít quyền lưu từ trước hoặc một producer bị compromise gửi.

**“Chỉ cần HTTPS để bảo vệ native deserialization.”** Không. TLS bảo vệ kết nối, không chứng minh payload an toàn về semantics hoặc không có gadget.

**“HMAC-protected serialized data luôn an toàn.”** HMAC xác thực integrity theo key/policy; nó không tự hạn chế runtime classes, graph sizes, replay hoặc hành vi của một producer có quyền ký.

**“Dùng JSON thì hoàn toàn không có security bug.”** Không. Data-only parse giảm object-construction risks nhưng vẫn còn schema, prototype pollution ở merge, overposting, DoS và authorization.

**“JSON.parse với __proto__ là tự động global prototype pollution.”** Không. Rủi ro phụ thuộc cách code/library merge hoặc ghi property sau parse; phải đánh giá sink thực.

**“Safe YAML loader đảm bảo không có graph phức tạp.”** Không. Anchors/aliases và deeply nested collections có thể tạo chi phí hoặc cycles; cần policy và resource limits.

**“Chặn từ khóa exec bằng regex sẽ ngăn gadget chains.”** Không. Gadget behaviors phụ thuộc class/hooks; blacklist chuỗi trong bytes không thay type policy.

**“Java ObjectInputFilter làm mọi deserialization an toàn.”** Không. Filter là lớp giảm bề mặt và limits, nhưng allowed classes vẫn có thể chứa bugs/hook behaviors, và còn những paths dùng deserializer khác.

**“Jackson mapper nhận type từ JSON thì luôn là RCE.”** Không tự động. Cần xem cấu hình polymorphism, type allowlists, classes/hook behaviors và đường từ input đến instantiation.

**“Một class có tên trong package ứng dụng thì được phép nhận từ client.”** Không. Runtime classpath không tương đương danh sách DTOs hợp lệ theo từng endpoint/action.

**“Validation sau deserialize luôn chặn mọi rủi ro.”** Không. Side effects có thể xảy ra trước validation; resource limits cần ở parser boundary.

**“Chỉ cần giới hạn request 1 MB.”** Không. Graph aliases, depth, collections và work amplification vẫn có thể đáng kể ở input nhỏ hơn.

**“Cycles luôn độc hại.”** Không. Nhiều graph nghiệp vụ có cycles hợp lệ; phải định nghĩa graph contract và traversal limits.

**“Một object graph toàn fields đúng type luôn là đúng nghiệp vụ.”** Không. Cross-tenant references, duplicate IDs và relationships ngoài quyền vẫn có thể tồn tại.

**“Không có RCE thì không có lỗ hổng deserialization.”** Sai. Có thể DoS, data leakage, integrity errors, SSRF hoặc authorization bypass tùy system.

**“Deserialize exception nghĩa là không có side effect.”** Không chắc. Side effect có thể xảy ra trước khi exception được ném.

**“Đọc graph từ cache để log khi lỗi là vô hại.”** Không. Deep graph formatting có thể recursion, gọi getters/hook-like code hoặc lộ dữ liệu.

**“Migration không cần threat model vì chỉ đọc dữ liệu cũ.”** Sai. Worker migration có thể có quyền cao hơn producer ban đầu; đây là second-order trust boundary.

## 31. Checklist trước khi merge

1. **Source:** Payload đến từ đâu, ai có thể ghi vào hiện tại hoặc lịch sử?
2. **Format:** Có thật sự cần native object serialization không?
3. **Parser:** Library/version/config và type resolution path được xác định rõ?
4. **Data-only:** Có thể chuyển sang JSON/Protobuf/Avro/schema-first không?
5. **Type choices:** Input có được chọn runtime class hoặc callable tùy ý không?
6. **Discriminator:** `kind`/`type` được map qua enum/allowlist hẹp?
7. **Hooks:** Constructors/setters/readObject/readResolve/custom converters có side effects không?
8. **Filter:** Nếu bắt buộc dùng legacy format, class filter có fail closed không?
9. **Byte caps:** Body/file/queue message size giới hạn trước parse?
10. **Depth/refs:** Parser có max depth, references, nodes, arrays và string lengths?
11. **Cycles:** Có quy tắc cycles/aliases và visited-set/graph algorithm đúng?
12. **Duplicate IDs:** Graph node IDs có unique và edges có referential integrity?
13. **Duplicate keys:** JSON/YAML map keys được xử lý theo policy nhất quán?
14. **Unknown fields:** DTO có từ chối overposting/server-owned fields?
15. **Types:** Null/bool/int/decimal/Unicode được kiểm tra theo contract?
16. **Versioning:** Version chỉ chọn schema đã deploy, không dynamic load file/class?
17. **Provenance:** Signature/producer authentication có được kiểm trước semantic parse?
18. **Replay:** Events/tokens có expiry/idempotency/replay controls phù hợp?
19. **Authorization:** Actor, tenant, target resource và action được server xác nhận?
20. **Domain mapping:** Server tạo entities/services và server-owned fields, không client?
21. **No side effects:** Parse/validation failure không thực hiện business action?
22. **Isolation:** Decoder/worker quyền thấp, file/network ACLs và cancellation?
23. **Concurrency:** Quotas per tenant, timeout, retries/dead-letter policies?
24. **Logging:** Không deep serialize graph/raw secrets khi có lỗi?
25. **Downstream:** SQL/HTML/shell/XPath/templates dùng đúng safe APIs?
26. **Dependencies:** Runtime/serializer upgrades có regression coverage?
27. **Tests:** Có type, depth, alias, cycles, overposting, cross-tenant và side-effect tests?
28. **Rollback:** Không khôi phục unsafe native deserialization ở external boundary?
29. **Documentation:** Schema, resource budgets và object graph contract được ghi rõ?

## 32. Câu hỏi tự đánh giá

**Câu 1.** Vì sao object graph khác với JSON tree thông thường?

**Trả lời:** Graph có thể giữ **identity, shared references, cycles, runtime subtypes và lifecycle behavior**. JSON tree thuần thường biểu diễn nested primitives/arrays/maps; object mapper có thể bổ sung behaviors khác khi chuyển thành classes.

**Câu 2.** Tại sao validate root object sau `readObject()` chưa đủ?

**Trả lời:** Trong quá trình native deserialization, runtime có thể đã xử lý các objects/hook behaviors trước khi trả root. Kiểm tra sau đó không chặn side effect trước đó.

**Câu 3.** Nếu user gửi `kind="image"`, có được xem đó là nguy hiểm không?

**Trả lời:** Không tự thân. Nó có thể là discriminator dữ liệu bình thường nếu server map sang **ImageDto** đã được duyệt và validate fields; nguy hiểm khi nó biến thành arbitrary class name hoặc capability ngoài chính sách.

**Câu 4.** Một graph chỉ có allowed classes có thể gây DoS không?

**Trả lời:** Có. Depth, width, aliases, references, cycles và repeated traversal có thể làm CPU/RAM tăng mạnh. Cần quotas và cách traverse đúng.

**Câu 5.** Vì sao `pickle.loads` không phù hợp cho HTTP request body?

**Trả lời:** Pickle cho phép tái dựng objects/callables với capabilities không phù hợp untrusted input. Tốt hơn dùng data-only JSON/schema và typed DTO.

**Câu 6.** JSON.parse có tự làm prototype pollution toàn cục khi thấy `__proto__` không?

**Trả lời:** Không mặc định. Rủi ro thường do **sau parse** code hoặc thư viện merge/write properties theo cách không an toàn. Chỉ chọn fields từ schema và tránh dynamic merge vào objects có quyền.

**Câu 7.** HMAC bảo vệ một serialized token có làm `unserialize` arbitrary objects an toàn không?

**Trả lời:** Không. HMAC giúp kiểm integrity/source theo key policy; không thay type restrictions, resource limits, semantic validation hoặc tính an toàn của chính producers.

**Câu 8.** Nếu object graph có `customerId` đúng format nhưng thuộc tenant khác, có được chấp nhận không?

**Trả lời:** Không nếu actor thiếu quyền. Cần lookup customer giới hạn theo actor/tenant và xác nhận relationship trước khi ghi.

**Câu 9.** Graph nghiệp vụ thật sự cần cycle thì phòng vệ thế nào?

**Trả lời:** Dùng data-only representation, quotas, visited-set/graph algorithms, business contract xác định cycles hợp lệ và kiểm quyền mọi external references; không tự ý tạo arbitrary classes từ graph.

**Câu 10.** Tại sao queue payload nội bộ cần revalidate ở worker?

**Trả lời:** Producer có thể ít quyền hơn consumer, dữ liệu có thể bắt nguồn từ user hoặc bị replay, và worker có file/network/DB capabilities mạnh. Queue không tự cấp trust cho bytes đã lưu.

## 33. Ghi nhớ

**Untrusted object graph là rủi ro khi dữ liệu ít tin cậy có thể quyết định không chỉ giá trị field, mà cả runtime classes, graph references, lifecycle hooks, identity và các mối quan hệ nghiệp vụ.** Điều đó có thể dẫn tới gadget-like side effects, type confusion, resource exhaustion, prototype/property abuses hoặc authorization flaws tùy parser/mapper.

**Cách phòng vệ ưu tiên:** không nhận arbitrary native object serialization tại external boundary; dùng **data-only format**, schema và typed DTO allowlist; đặt **byte/depth/node/edge/reference quotas**, xử lý aliases/cycles có chủ đích, kiểm tra domain invariants và **actor/tenant/resource authorization** trước mọi side effect. Nếu phải duy trì legacy deserializer, kết hợp **class filters, least privilege, worker isolation, tests và kế hoạch loại bỏ**; không xem những lớp bổ sung là bằng chứng tuyệt đối.

Nguyên tắc chung của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** là **không để dữ liệu chưa được tin cậy tự quyết định cú pháp, kiểu đối tượng, hành vi thực thi hoặc quyền của interpreter**. Deserialization safety, ReDoS/resource safety và authorization cần được bảo vệ **ở đúng ranh giới**, thay vì dựa vào một bước kiểm tra muộn sau khi object graph đã được dựng.
