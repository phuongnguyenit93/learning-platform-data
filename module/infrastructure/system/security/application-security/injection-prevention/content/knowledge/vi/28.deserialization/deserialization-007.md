# XML object mapping: biến tài liệu XML thành object mà không vượt ranh giới tin cậy

Khi một dịch vụ nhận XML qua SOAP, file upload, hệ thống tích hợp, message queue hoặc một định dạng tài liệu, ứng dụng thường không muốn xử lý mã XML thô mà muốn có **object** với các trường như mã đơn hàng, số lượng, khách hàng và trạng thái. Quá trình biến XML thành object thường được gọi là **XML object mapping**, **XML data binding** hoặc **XML deserialization**. Nó mang lại tiện ích, nhưng cũng tạo một ranh giới quan trọng: dữ liệu mà bên ngoài kiểm soát được **diễn giải** bởi XML parser và object mapper, sau đó có thể được gán thành các thuộc tính có ý nghĩa đối với nghiệp vụ.

Nếu một hệ thống dùng XML để quyết định lớp cần khởi tạo, gọi setter tùy ý, phục hồi đồ thị đối tượng phức tạp hoặc cập nhật thẳng domain entity, XML có thể kiểm soát nhiều hơn dữ liệu đơn thuần. Một số cơ chế object deserialization có thể mở rộng thành **insecure deserialization**, **type confusion**, **mass assignment**, **gadget execution** hoặc lỗi quyền. Đồng thời, tầng XML parser có những nguy cơ riêng như **XXE**, **DTD/entity expansion DoS** và external resource access. Những nhóm lỗi này liên quan nhưng **không đồng nhất**.

Bài thuộc chương **Deserialization** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Nội dung tiếp cận XML mapping dưới góc độ phòng injection: **không cho cú pháp/metadata do nguồn không tin cậy cung cấp quyết định loại object, tác vụ hoặc quyền vượt khỏi schema được server cho phép**. Phòng vệ ưu tiên là **parser an toàn**, **DTO chỉ chứa field cần nhận**, **schema/field allowlist**, **type mapping tường minh**, **giới hạn tài nguyên**, **validation và authorization độc lập**.

> **Nguyên tắc xuyên suốt:** Parse XML thành cấu trúc dữ liệu đã được kiểm soát, sau đó tạo business command bằng code của ứng dụng. Không dùng XML như một ngôn ngữ được quyền chọn class, constructor, method, callback hay trạng thái bảo mật. Không deserialize trực tiếp XML từ người dùng vào object nội bộ có trường đặc quyền.

Những ví dụ XML bên dưới là fixture nhỏ và an toàn dành cho môi trường kiểm thử. Mã nguồn minh họa các mẫu phòng thủ; tên thư viện và khả năng cấu hình cần được kiểm chứng với phiên bản runtime của sản phẩm.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa **XML parsing**, **XML object binding** và **business entity mapping**.
- Nhận diện trust boundary từ bytes của XML tới DOM/StAX/SAX, DTO và lệnh nghiệp vụ.
- Phân biệt **XXE/entity expansion**, **insecure polymorphic deserialization**, **mass assignment**, **type confusion** và **business authorization errors**.
- Biết vì sao XML có thể mang **attributes, elements, namespaces, xsi:type, xsi:nil, duplicate fields và extension elements**, ảnh hưởng đến kết quả mapping.
- Tạo **input DTO** chỉ chứa những trường được client phép cung cấp, không dùng domain entity để nhận trực tiếp.
- Cấm DTD/external entities khi không cần; giới hạn tài nguyên và xác minh cấu hình parser thực tế.
- Áp XML Schema (XSD) hoặc strict structural validation đúng trust boundary, không tự tin rằng annotation đơn lẻ sẽ chặn mọi unknown field.
- Hiểu các rủi ro riêng của **Java JAXB/Jakarta XML Binding, XMLDecoder, XStream, Jackson XML**, **.NET XmlSerializer/DataContractSerializer** và **Python XML mapping**.
- Viết ví dụ Python dùng **defusedxml** kết hợp mapping tường minh sang dataclass.
- Thiết kế validation về kiểu, miền giá trị, cardinality, root/namespace, duplicate và quyền.
- Áp giới hạn byte, element count, depth, expanded data và output; bảo vệ parser/mapper trước tài liệu độc hại.
- Xây dựng test matrix và checklist review cho XML mapping trong SOAP, API, queue, archive và hệ thống đa tenant.

## 2. XML parsing, object binding và business mapping khác nhau thế nào?

Một XML đơn giản:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

Ứng dụng có thể đi qua ba bước khác nhau.

**Bước 1 — XML parsing:** Chuyển bytes thành cú pháp XML hợp lệ, nhận diện elements, attributes, text và namespaces. Parser có thể dùng DOM, SAX, StAX, ElementTree hoặc các API khác.

**Bước 2 — XML object binding:** Ánh xạ elements/attributes thành fields của một class đã được biết trước, ví dụ **CreateOrderXml** có **itemCode** và **quantity**.

**Bước 3 — Business mapping:** Validate và tạo **CreateOrderCommand** hoặc đưa dữ liệu vào service. Trạng thái do server quản lý như **orderId**, **tenantId**, **createdBy**, **paid**, **role** và **approvalStatus** không lấy trực tiếp từ XML do client gửi.

~~~mermaid
flowchart TD
    A["Client / partner / file upload<br/>XML bytes chưa tin cậy"] --> B["Ingress: auth, size, rate limit"]
    B --> C["XML parser: no DTD/XXE,<br/>resource limits"]
    C --> D["Validate root, namespace,<br/>structure/XSD"]
    D --> E["Bind vào input DTO cố định<br/>allowlisted fields và types"]
    E --> F["Field validation:<br/>range, length, cardinality"]
    F --> G["Authorization + business policy"]
    G --> H["Tạo command/entity<br/>server-controlled fields"]
    H --> I["Lưu trữ / sự kiện / output<br/>được mã hóa theo sink"]
    X["DTD, xsi:type, unknown field,<br/>polymorphic type, object graph"] -.-> C
    X -.-> D
    J["Fail closed khi parser/mapper<br/>policy không được bảo đảm"] -.-> C
~~~

### 2.1. Mapper tiện lợi không đồng nghĩa mapper an toàn

Một thư viện object mapping có thể:

- Chọn class theo mapping configuration;
- Tạo object bằng constructor;
- Gọi setter hoặc gán field;
- Khôi phục graph/cycle/reference trong một số chế độ;
- Diễn giải thông tin subtype/polymorphism;
- Bỏ qua unknown elements hoặc dùng default;
- Cho phép annotations/extension hooks;
- Dùng parser XML riêng bên trong thư viện.

Nếu mapping chỉ chấp nhận một **DTO cố định** với vài kiểu đơn giản, bề mặt nhỏ hơn nhiều so với mapping vào **Object**, **interface**, **abstract class** hoặc arbitrary class do tài liệu quyết định.

### 2.2. Dữ liệu không tin cậy không chỉ ở phần text

Trong XML, đầu vào có thể kiểm soát nhiều vị trí:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<createOrder
    xmlns="urn:example:orders:v1"
    requestRef="external-client-label">
  <itemCode source="user">BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

Các phần không tin cậy gồm:

- **Element names**;
- **Attribute names và values**;
- **Text content**;
- **Namespace declarations**;
- **DOCTYPE/DTD và entity references** nếu parser cho phép;
- **xsi:type, xsi:nil** hoặc schema-instance metadata khi mapper/validator hỗ trợ;
- **Element ordering**, **duplicate/repeated children**;
- **IDs/references** và external links;
- **Processing instructions** hoặc extensions nếu pipeline dùng chúng.

Không nên giả định chỉ text node mới cần validation. Nếu server ghép một element name thành class name hoặc property path, đó đã là ranh giới quan trọng.

### 2.3. Khi nào XML trở thành nguy cơ injection?

XML không tự động là một ngôn ngữ thực thi mã. Nguy cơ xuất hiện khi **một interpreter hoặc mapper** cấp ý nghĩa có quyền cho cú pháp do bên ngoài điều khiển:

~~~text
XML bytes từ client
  -> XML parser có DTD/entity resolver
  -> mapper có polymorphic class loading
  -> constructor/setter/extension logic
  -> business entity chứa trường quyền cao
  -> DB, file, message hoặc API side effect
~~~

Không phải mọi mapper có các tính năng trên. Threat model phải xác định **thư viện/phiên bản/configuration cụ thể** và **những kiểu object được phép**.

## 3. Những nhóm rủi ro trong XML object mapping

| Nhóm | Cơ chế | Hậu quả | Phòng vệ ưu tiên |
| --- | --- | --- | --- |
| **XXE** | XML parser resolve external entities/DTD | File disclosure, SSRF, I/O DoS | Từ chối DTD, cấm external access |
| **Entity expansion** | DTD internal entities lồng nhau | CPU/RAM DoS | Từ chối DTD, parser limits |
| **Arbitrary type mapping** | Client quyết định class/subtype | Side effects hoặc gadget chain | Known DTO types, subtype allowlist |
| **Unsafe bean deserialization** | XML mô tả constructor/method/property operations | Logic ngoài dự kiến, có thể nghiêm trọng | Không dùng interpreter object-graph trên input |
| **Mass assignment** | XML được bind thẳng vào domain entity | Ghi field đặc quyền hoặc bất biến | Input DTO riêng, explicit business mapping |
| **Type confusion** | xsi:type, discriminators, aliases hoặc polymorphic mapping | Kiểu ngoài contract | Cấm/allowlist subtype, XSD strict |
| **Duplicate/ambiguous fields** | Cùng field xuất hiện nhiều lần | First/last wins, dữ liệu mất nhất quán | Cardinality và duplicate rejection |
| **Unknown extensions** | Elements/attributes lạ bị bỏ qua hoặc map bất ngờ | Validation gap, schema drift | Strict XSD/structural allowlist |
| **Default-value ambiguity** | Missing element trở thành 0/false/null | Quyết định nghiệp vụ sai | Required fields, explicit presence checks |
| **XML namespace confusion** | Cùng local name nhưng namespace khác | Map sai field/route | Exact namespace-aware validation |
| **Resource exhaustion** | XML quá lớn/sâu/nhiều nodes | CPU/RAM/time DoS | Input bytes, depth/count/time quotas |
| **Setter/constructor effects** | Binding gọi logic có side effect | Trạng thái thay đổi trước validation | DTO thuần dữ liệu, no-effect mapping |
| **Second-order injection** | Lưu string rồi dùng làm template/SQL/path/HTML | Injection ở bước sau | Parameterize/encode theo sink |
| **Insecure error logging** | Log raw XML/exception | Log forging/PII leak | Reason codes, redaction |
| **Cross-tenant data mutation** | Input chứa tenant/owner từ client | Bypass authorization | Server-derived identity/tenant |

### 3.1. XML object mapping không đồng nghĩa remote code execution

Một mapper bị cấu hình lỏng **không tự động dẫn tới RCE**. Kết quả phụ thuộc vào khả năng khởi tạo kiểu, phương thức được gọi, classpath, runtime permissions và side effects của application.

Tuy nhiên, các API XML được thiết kế để tạo object và gọi phương thức tùy ý từ tài liệu có thể rất nguy hiểm trên input không tin cậy. Cần tránh những API ấy thay vì chờ có một gadget exploit cụ thể.

### 3.2. Không đồng nhất lỗi parse với lỗi business authorization

Một XML có cú pháp hợp lệ, đúng XSD và bind được vào DTO vẫn có thể yêu cầu thao tác mà người gửi không có quyền. Schema validation kiểm tra **hình dạng và miền dữ liệu**, còn authorization kiểm tra **được phép làm gì với resource nào**.

Ví dụ **quantity=2** là số hợp lệ nhưng người gửi chưa chắc có quyền tạo đơn hàng trong tenant đó.

## 4. Thiết kế DTO: ngăn mass assignment từ XML

Một anti-pattern phổ biến là deserialize request vào domain entity có các thuộc tính nội bộ:

~~~java
// Minh họa thiết kế rủi ro: domain entity chứa nhiều field.
class OrderEntity {
    public String itemCode;
    public int quantity;
    public String tenantId;
    public String createdBy;
    public boolean approved;
    public String paymentStatus;
}
~~~

Nếu mapper expose cả các field đặc quyền, một tài liệu có thể cố gắng đưa thêm:

~~~xml
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
  <approved>true</approved>
  <paymentStatus>paid</paymentStatus>
</createOrder>
~~~

Đây là fixture minh họa trường **ngoài hợp đồng**. Ứng dụng **không được phép** để XML quyết định **approved** hoặc **paymentStatus**.

### 4.1. DTO chỉ chứa field client được quyền chọn

~~~text
Input DTO:
  itemCode: string
  quantity: integer

Server/business context:
  tenantId: authenticated tenant
  createdBy: authenticated principal
  approved: default false / workflow decision
  paymentStatus: payment subsystem decision
  orderId: server-generated identifier
~~~

Không có field **approved** trong input DTO thì nó không thể được gán qua mapping vào DTO đó. **Tuy nhiên, để bắt client tuân hợp đồng, cần reject unknown elements**, không chỉ âm thầm bỏ qua chúng.

### 4.2. Business command tách khỏi DTO

~~~text
XML input
  -> CreateOrderXmlInput
  -> validate itemCode, quantity
  -> authenticate principal
  -> authorize "order.create" trong tenant
  -> CreateOrderCommand(itemCode, quantity, tenantId, createdBy)
  -> service quyết định trạng thái ban đầu
~~~

Một business command là sản phẩm của **code và context đã xác thực**, không phải bản sao tự do của object từ client.

### 4.3. Trường hợp update: nguy cơ nghiêm trọng hơn create

Với cập nhật một record đang tồn tại, XML có thể chứa fields mà người dùng không được phép sửa dù họ được phép đọc record. Không dùng mapper gán tất cả XML fields lên entity hiện có.

Thay vào đó:

- Định nghĩa **UpdateOrderRequest** chỉ có field được sửa.
- Kiểm tra quyền sửa từng field nếu chính sách phân quyền theo trường.
- Tải entity theo tenant/owner từ DB bằng identifier được kiểm soát.
- Gán từng trường hợp lệ bằng service code.
- Không cho một XML attribute định nghĩa owner/role/approval status.
- Dùng transaction/optimistic locking nếu có concurrent updates.

**Mass assignment là lỗi về data binding và authorization**, không đòi hỏi DTD hay external entities.

## 5. Namespace, root, attribute, xsi:type và xsi:nil

XML có thể dùng namespaces. Hai elements cùng local name **createOrder** nhưng khác namespace không nhất thiết có cùng semantics.

Ví dụ contract:

~~~xml
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

Nếu một document khác dùng namespace:

~~~xml
<createOrder xmlns="urn:another:contract">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

nó không tự tuân đúng contract **urn:example:orders:v1**.

### 5.1. Không chỉ so local name

Nếu code lấy:

~~~text
localName == "createOrder"
~~~

mà không xét namespace, XML namespace lạ có thể được chấp nhận ngoài ý định. Dùng parser namespace-aware và kiểm tra **expanded name = namespace URI + local name**. Prefix cụ thể như **p:** chỉ là alias; cùng namespace URI có thể dùng prefix khác.

### 5.2. Elements và attributes là hai nguồn khác nhau

Một mapper có thể dùng:

- **@XmlElement** cho child element;
- **@XmlAttribute** cho attribute;
- XML schema rules cho required/optional;
- Default values hoặc constructors.

Không mặc định rằng attribute **role="admin"** và element **<role>admin</role>** được xử lý giống nhau. Chúng có thể thuộc hai ánh xạ khác nhau, hoặc một trong hai bị ignore.

Với security fields, tốt hơn **không có field tương ứng trong input DTO**, và dùng strict validation để từ chối mọi cấu trúc ngoài contract.

### 5.3. xsi:type và subtype selection

XML Schema Instance có một thuộc tính tiêu chuẩn **xsi:type**. Trong một số schema/binding context, nó cho biết dynamic type của element. Ví dụ mô tả hình dạng:

~~~xml
<request
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
  xsi:type="SomeDeclaredSubtype">
  ...
</request>
~~~

**Không phải mọi mapper đều dùng xsi:type để khởi tạo arbitrary class.** Nhưng nếu sản phẩm hỗ trợ polymorphic types, phải kiểm tra:

- Những subtype nào hợp lệ?
- Subtype có được ánh xạ tới class/hành vi có side effect không?
- Type discriminator có thuộc schema allowlist không?
- Mapper có cho phép loại runtime ngoài contract không?
- Có default typing hoặc cơ chế khai báo arbitrary class name không?
- Có phải type hierarchy được mở rộng khi thêm dependency/plugin không?

Nếu use case chỉ cần **CreateOrderXml**, không có lý do để XML được phép chọn một lớp service hay một object hoàn toàn khác.

### 5.4. xsi:nil, missing fields và default values

Một field có thể:

- Không xuất hiện;
- Có element rỗng;
- Chứa whitespace;
- Có **xsi:nil="true"** nếu mapper/schema cho phép;
- Có một giá trị hợp lệ;
- Xuất hiện nhiều lần.

Những trạng thái này không luôn tương đương. Ví dụ một **int** primitive trong một số binding class có thể mang giá trị default 0 khi thiếu element, gây nhầm **missing** với **quantity=0**. Dùng boxed/nullable type trong input DTO khi cần phân biệt presence, và áp required-field validation rõ.

Không cho XML dùng null/default để bỏ qua bước kiểm tra nghiệp vụ.

### 5.5. Duplicate element và cardinality

Nếu **quantity** xuất hiện hai lần:

~~~xml
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
  <quantity>999</quantity>
</createOrder>
~~~

một mapper có thể reject, lấy đầu tiên, lấy cuối cùng hoặc map thành collection tùy cấu hình. Ứng dụng không nên để security quyết định phụ thuộc vào sự khác biệt này.

**XSD maxOccurs=1 hoặc structural validator tường minh** phải từ chối duplicate khi contract chỉ cho một field. Tránh một bước validation lấy quantity đầu tiên nhưng bước business binding lại lấy giá trị cuối cùng.

### 5.6. Unknown extensions và “lax” schema

Các lựa chọn như **any**, **anyAttribute**, **processContents="lax"**, extension points hoặc “ignore unknown properties” hữu ích cho tương thích, nhưng cũng có thể biến input bất thường thành dữ liệu được chấp nhận im lặng.

Nếu một API nhạy cảm không cần mở rộng schema:

- Không khai báo extension elements tùy ý.
- Reject unknown attributes/elements.
- Không đọc unknown content vào arbitrary object graph.
- Không tạo XSD không có giới hạn cardinality.
- Khi tăng version contract, thay đổi schema có review.

Nếu cần extension metadata, đặt chúng trong một **subtree riêng có size/field count/type limits**, không cho ghi đè core security fields.

## 6. XXE, DTD và entity expansion xảy ra trước mapping

Một XML mapper thường gọi parser phía dưới hoặc tự tạo parser. Chính ở tầng này có thể xuất hiện **XML External Entity (XXE)** hoặc **entity expansion DoS**.

Ví dụ DTD có internal entity nhỏ, không gây quá tải:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE createOrder [
  <!ENTITY code "BOOK-42">
]>
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>&code;</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

Trong một use case không cần DTD, parser phải **reject tài liệu có DOCTYPE**, dù entity chỉ chứa 7 ký tự.

### 6.1. Internal entity và external entity không giống nhau

- **Internal entity:** giá trị nằm trong DTD của XML; nếu nested nhiều tầng có thể gây expansion DoS.
- **External entity:** parser có thể truy cập file/URL nếu resolver được phép, dẫn đến file disclosure/SSRF và I/O issues.
- **External DTD/schema:** parser/validator có thể truy cập thêm resource từ document context.

**Tắt network access không tự ngăn internal entity expansion.** Ngược lại, chặn internal expansion không tự bảo đảm external schema/stylesheet resolution đã bị cấm ở mọi API khác.

### 6.2. Parser có thể xử lý entity trước object mapper

Luồng:

~~~text
Raw XML bytes
  -> DOCTYPE/DTD/entity resolution
  -> XML events/DOM tree
  -> type/object mapping
  -> application validation
~~~

Nếu parser đã truy cập file hoặc cạn RAM trước khi mapper kiểm tra field, validation của object **đến quá muộn**. Vì vậy cần cấu hình XML parser tại **điểm parse thực sự**, không chỉ kiểm tra DTO sau đó.

### 6.3. Khi nghiệp vụ không cần DTD

Chính sách:

~~~text
Disallow DOCTYPE
Disable external general/parameter entities
Disable external DTD/schema access
Disable XInclude nếu không cần
Bound input bytes and parser complexity
Fail closed nếu hardening feature không được hỗ trợ
~~~

Không chỉ dùng regex tìm chuỗi **<!DOCTYPE** trong raw bytes. XML parser cần thực thi đúng grammar/encoding và từ chối DTD ở mức API có semantics rõ.

### 6.4. Parser đã chặn DTD vẫn có thể bị quá tải

Một tài liệu không có DTD nhưng chứa hàng triệu nodes, text rất dài hoặc element nesting quá sâu vẫn có thể tốn CPU/RAM. Hệ thống cần:

- Input body size limit;
- XML element/node/text/depth quotas nếu use case cần;
- Time/CPU/memory quotas;
- Concurrency/queue limits;
- Bounded output và downstream processing.

Không dùng “đã tắt XXE” để bỏ qua resource exhaustion.

## 7. Strict mapping và schema: chấp nhận đúng hợp đồng

Một API **createOrder** có contract tối thiểu:

| Thành phần | Quy tắc |
| --- | --- |
| Root | createOrder, namespace **urn:example:orders:v1** |
| itemCode | Chính xác một element, string 1–32 ký tự theo grammar |
| quantity | Chính xác một element, integer 1–100 |
| Attributes | Không cho additional attributes |
| Other elements | Không cho |
| DTD | Không cho |
| xsi:type | Không cần, reject nếu xuất hiện |
| xsi:nil | Không cho với required fields |
| Body bytes | Bounded |
| Element depth | Theo schema cố định, nhỏ |
| Business fields | tenant/creator/approval do server quyết định |

Một **XSD chặt** có thể mô tả root, namespace, field types, thứ tự, minOccurs và maxOccurs. Tuy nhiên cần phân biệt:

- **XSD validation** kiểm tra shape/type trong XML;
- **DTO validation** kiểm tra rules khác hoặc hỗ trợ mapping;
- **Authorization** kiểm tra quyền;
- **Parser security** cấm DTD/external entities.

### 7.1. Ví dụ XSD đóng theo contract

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
  xmlns:xs="http://www.w3.org/2001/XMLSchema"
  targetNamespace="urn:example:orders:v1"
  xmlns:o="urn:example:orders:v1"
  elementFormDefault="qualified">

  <xs:simpleType name="ItemCodeType">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
      <xs:maxLength value="32"/>
      <xs:pattern value="[A-Z0-9_-]+"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="createOrder">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="itemCode" type="o:ItemCodeType"
                    minOccurs="1" maxOccurs="1"/>
        <xs:element name="quantity" minOccurs="1" maxOccurs="1">
          <xs:simpleType>
            <xs:restriction base="xs:positiveInteger">
              <xs:maxInclusive value="100"/>
            </xs:restriction>
          </xs:simpleType>
        </xs:element>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

Đây là schema minh họa **không khai báo xs:any hoặc xs:anyAttribute**. Với element/attribute lạ, schema validation chặt sẽ reject.

### 7.2. XSD cũng có đường external resource

Một schema có thể tham chiếu **xs:include**, **xs:import** hoặc những tài nguyên ngoài. Khi validate XML từ người dùng:

- Server chọn schema đã được **pin/version**;
- Không để client quyết định schema URL tùy ý;
- Tắt external DTD/schema fetching khi không cần;
- Dùng local trusted schema hoặc resolver allowlist;
- Giới hạn tài nguyên và xử lý errors fail closed;
- Không bật schema-location hints từ input như một source tự động đáng tin.

Nếu application cho client chọn XSD và tải tài nguyên ngoài, chính XSD validation đã trở thành bề mặt khác.

### 7.3. XSD không cấp quyền cho client

XSD có thể xác nhận quantity hợp lệ nhưng không biết:

- Người gửi có quyền order.create không;
- Tenant nào đang được xác thực;
- ItemCode có thuộc catalog mà user được phép mua không;
- Có đủ inventory không;
- Order có cần approval không;
- Thao tác có phải idempotent không.

Do đó, một XML hợp lệ về cấu trúc vẫn phải qua business validation và authorization.

## 8. Java/Jakarta XML Binding: tách XML parser khỏi object mapper

**Jakarta XML Binding** (trước đây phổ biến với tên **JAXB**) ánh xạ XML thành những Java classes đã biết. Dùng JAXB **không tự đồng nghĩa** deserialization nguy hiểm; rủi ro phụ thuộc class được phép bind, XML parser configuration và cách DTO được đưa vào business logic.

Một đường xử lý bảo thủ:

1. Giới hạn XML bytes ở ingress;
2. Parse bằng XML parser đã harden, cấm DOCTYPE/external entities;
3. Validate root/namespace và XSD nghiêm ngặt;
4. Bind từ DOM/SAX source đã kiểm soát vào DTO cố định;
5. Validate giá trị và business authorization;
6. Tạo business command; không deserialize trực tiếp vào entity có fields đặc quyền.

### 8.1. Java: parser an toàn và DTO cố định

Đoạn code sử dụng Jakarta XML Binding API/provider và DOM/JAXP. XML được giới hạn 16 KiB, phù hợp minh họa một API nhỏ.

~~~java
import java.io.ByteArrayInputStream;

import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.dom.DOMSource;

import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.JAXBElement;
import jakarta.xml.bind.Unmarshaller;
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlRootElement;

import org.w3c.dom.Document;
import org.w3c.dom.Element;

public final class SafeOrderXmlMapping {
    private static final int MAX_XML_BYTES = 16 * 1024;
    private static final String NS = "urn:example:orders:v1";

    @XmlRootElement(name = "createOrder", namespace = NS)
    @XmlAccessorType(XmlAccessType.FIELD)
    public static class CreateOrderXml {
        @XmlElement(name = "itemCode", namespace = NS, required = true)
        public String itemCode;

        @XmlElement(name = "quantity", namespace = NS, required = true)
        public Integer quantity;

        public CreateOrderXml() {}
    }

    public static final class CreateOrderCommand {
        public final String itemCode;
        public final int quantity;

        public CreateOrderCommand(String itemCode, int quantity) {
            this.itemCode = itemCode;
            this.quantity = quantity;
        }
    }

    public static CreateOrderCommand parse(byte[] xmlBytes)
            throws Exception {
        if (xmlBytes == null ||
            xmlBytes.length == 0 ||
            xmlBytes.length > MAX_XML_BYTES) {
            throw new IllegalArgumentException("Invalid XML size");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setValidating(false);
        factory.setXIncludeAware(false);

        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );

        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        // Không xem đây là thay thế cho disallow-doctype-decl.
        factory.setExpandEntityReferences(false);

        DocumentBuilder builder = factory.newDocumentBuilder();
        Document document = builder.parse(
            new ByteArrayInputStream(xmlBytes)
        );

        Element root = document.getDocumentElement();

        if (!NS.equals(root.getNamespaceURI()) ||
            !"createOrder".equals(root.getLocalName())) {
            throw new IllegalArgumentException("Invalid XML root");
        }

        // Production: chạy strict XSD validation ở mục 8.2
        // tại đây, trước khi unmarshal.

        JAXBContext context =
            JAXBContext.newInstance(CreateOrderXml.class);
        Unmarshaller unmarshaller = context.createUnmarshaller();

        JAXBElement<CreateOrderXml> result =
            unmarshaller.unmarshal(
                new DOMSource(document),
                CreateOrderXml.class
            );

        CreateOrderXml dto = result.getValue();

        if (dto.itemCode == null ||
            !dto.itemCode.matches("[A-Z0-9_-]{1,32}")) {
            throw new IllegalArgumentException("Invalid itemCode");
        }

        if (dto.quantity == null ||
            dto.quantity < 1 || dto.quantity > 100) {
            throw new IllegalArgumentException("Invalid quantity");
        }

        return new CreateOrderCommand(
            dto.itemCode, dto.quantity.intValue()
        );
    }
}
~~~

### 8.2. XSD strict validation từ schema do server sở hữu

Kết hợp với XSD ở mục 7, ví dụ dùng **SchemaFactory** để validate cây DOM đã parse bằng parser an toàn:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import org.w3c.dom.Document;

public final class LocalOrderSchema {
    private LocalOrderSchema() {}

    public static void validate(Document document)
            throws Exception {
        SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI
        );

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        try (InputStream xsd =
                 LocalOrderSchema.class.getResourceAsStream(
                     "/schemas/create-order-v1.xsd"
                 )) {
            if (xsd == null) {
                throw new IllegalStateException(
                    "Trusted local XSD not found"
                );
            }

            Schema schema = factory.newSchema(
                new StreamSource(xsd)
            );
            Validator validator = schema.newValidator();

            validator.setProperty(
                XMLConstants.ACCESS_EXTERNAL_DTD, ""
            );
            validator.setProperty(
                XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
            );

            validator.validate(new DOMSource(document));
        }
    }
}
~~~

Resource **/schemas/create-order-v1.xsd** phải được đóng gói thực tế trong ứng dụng và do server kiểm soát. Đoạn trên minh họa phần validation được gọi **trước** lệnh unmarshal; nếu không có XSD hoặc structural validator tương đương, code mục 8.1 **chưa đủ để từ chối mọi unknown/duplicate element**.

### 8.3. Tại sao truyền DOMSource thay cho raw InputStream?

Nếu gọi trực tiếp:

~~~java
unmarshaller.unmarshal(untrustedInputStream);
~~~

thì mapper có thể tự tạo parser theo implementation/provider. Không nên giả định parser đó đã được harden nếu chưa xác minh.

Khi truyền **DOMSource** từ **DocumentBuilder** đã được cấu hình:

- XML bytes đã đi qua policy DTD/XXE;
- Có thể kiểm tra root/namespace;
- Có thể validate XSD trên DOM;
- Binding không cần tự parse raw XML một lần nữa ở lời gọi này.

DOM phù hợp tài liệu nhỏ. Với XML lớn, cân nhắc streaming qua **SAXSource** và XMLReader được harden, với quotas phù hợp. Không dùng DOM cho tài liệu vô hạn kích thước.

### 8.4. required=true không phải runtime validator đầy đủ

Annotation **@XmlElement(required=true)** biểu đạt schema/contract nhưng không nên được coi là cơ chế tự động từ chối mọi thiếu field, unknown element hoặc duplicate trong runtime.

Khi strictness quan trọng, dùng XSD hoặc structural validation đã kiểm thử để:

- Reject missing required elements;
- Reject unknown attributes/elements;
- Reject duplicate elements;
- Kiểm tra root namespace chính xác;
- Giới hạn cardinality;
- Xử lý xsi:type/xsi:nil theo contract;
- Giới hạn length/numeric range.

Nếu mapper bỏ qua trường **approved** mà client gửi, DTO có thể không bị mass assignment nhưng contract vẫn không được tuân thủ chặt. Với các API có ảnh hưởng quyền, thường nên reject input ngoài schema.

### 8.5. Feature support và fail-closed

Các tên JAXP features/properties có thể phụ thuộc parser provider/JDK/runtime. Nếu gọi setFeature hoặc setProperty cho policy bắt buộc mà bị từ chối, không catch rồi tiếp tục bằng default parser.

Phân loại lỗi:

- **Configuration failure:** parser security feature không hỗ trợ, trusted XSD không có → fail closed.
- **Parser rejection:** malformed XML hoặc DOCTYPE forbidden → trả lỗi input có kiểm soát.
- **Schema rejection:** cấu trúc không đúng contract.
- **Field/business validation:** giá trị không hợp lệ.
- **Authorization denial:** caller không có quyền, dù XML hợp lệ.

Không coi JAXB deserialization thành công là chứng minh mọi lớp bảo vệ đã PASS.

## 9. Python: defusedxml và mapping tường minh sang dataclass

Python **ElementTree** chủ yếu parse XML thành cây elements; nó không tự khôi phục arbitrary Python objects theo class names trong tài liệu. Với một API nhỏ, ta có thể sử dụng **defusedxml** để chặn DTD/entity/external references, rồi ánh xạ fields tường minh tới một **frozen dataclass**.

Ví dụ dưới đây dùng đúng contract **createOrder** đã mô tả: chỉ hai child elements trong namespace yêu cầu, không có attributes, không có nesting và không có duplicate.

~~~python
from dataclasses import dataclass
import re

from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

NS = "{urn:example:orders:v1}"

ROOT = NS + "createOrder"
ITEM_CODE = NS + "itemCode"
QUANTITY = NS + "quantity"

MAX_XML_BYTES = 16 * 1024

@dataclass(frozen=True)
class CreateOrderCommand:
    item_code: str
    quantity: int

def parse_order_xml(data: bytes) -> CreateOrderCommand:
    if not isinstance(data, bytes):
        raise ValueError("XML must be bytes")

    if len(data) == 0 or len(data) > MAX_XML_BYTES:
        raise ValueError("Invalid XML size")

    try:
        root = fromstring(
            data,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (DefusedXmlException, ParseError) as exc:
        raise ValueError("XML rejected by parser policy") from exc

    if root.tag != ROOT:
        raise ValueError("Unexpected root or namespace")

    if root.attrib:
        raise ValueError("Root attributes are forbidden")

    if root.text is not None and root.text.strip():
        raise ValueError("Unexpected text inside root")

    children = list(root)
    if len(children) != 2:
        raise ValueError("Expected exactly two child elements")

    # Thứ tự element là một phần hợp đồng ở ví dụ này.
    if [child.tag for child in children] != [
        ITEM_CODE, QUANTITY
    ]:
        raise ValueError("Unexpected elements or order")

    values: dict[str, str] = {}

    for child in children:
        if child.attrib:
            raise ValueError("Child attributes forbidden")

        if len(child) != 0:
            raise ValueError("Nested XML elements forbidden")

        if child.tail is not None and child.tail.strip():
            raise ValueError("Unexpected mixed content")

        values[child.tag] = (
            "" if child.text is None else child.text
        )

    item_code = values[ITEM_CODE]
    quantity_text = values[QUANTITY]

    if re.fullmatch(r"[A-Z0-9_-]{1,32}", item_code) is None:
        raise ValueError("Invalid itemCode")

    # Chỉ ASCII digits, không dùng int() trên chuỗi tùy ý.
    if re.fullmatch(r"[0-9]{1,3}", quantity_text) is None:
        raise ValueError("Invalid quantity syntax")

    quantity = int(quantity_text)
    if not 1 <= quantity <= 100:
        raise ValueError("Invalid quantity range")

    return CreateOrderCommand(
        item_code=item_code,
        quantity=quantity,
    )
~~~

### 9.1. Các lớp bảo vệ trong ví dụ

- Giới hạn **raw bytes** trước parser;
- Chặn **DTD, entities và external references**;
- Root và namespace chính xác;
- Không cho root/child attributes;
- Không cho unknown/repeated/nested elements;
- Kiểm tra element order theo XSD minh họa;
- Không chấp nhận mixed content bất ngờ;
- String grammar của itemCode cố định;
- Quantity là ASCII decimal và 1–100;
- DTO immutable chỉ có fields ứng dụng cho phép;
- Không có **tenantId**, **isAdmin**, **approved** hoặc **paymentStatus** trong DTO.

### 9.2. Giới hạn của ví dụ

- Không thực hiện authentication và authorization;
- Không thay application transaction management;
- Dù byte limit nhỏ, với XML lớn vẫn cần node/depth/time/memory limits phù hợp;
- **ElementTree** có thể bỏ qua XML comments hoặc processing instructions theo cấu hình mặc định; ví dụ này không cam kết reject mọi comment/PI syntax. Nếu contract yêu cầu cấm tuyệt đối, cần parser policy/test riêng;
- Nếu cần XSD đầy đủ, dùng một validation engine an toàn đã được cấu hình external access; manual mapping ở đây chỉ phục vụ grammar nhỏ;
- Không dùng **root.itertext()** để bỏ qua unknown child elements mà vẫn lấy text;
- Không thêm một bước normalize/decode sau validation làm đổi ý nghĩa fields.

### 9.3. Polymorphism với allowlist

Nếu XML có action type, không làm:

~~~python
# KHÔNG NÊN:
# importlib.import_module(xml_type).SomeClass(**xml_fields)
~~~

Thay bằng registry rõ:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class CreateOrder:
    item_code: str
    quantity: int

@dataclass(frozen=True)
class CancelOrder:
    order_ref: str

ALLOWED_ACTIONS = {
    "create": CreateOrder,
    "cancel": CancelOrder,
}

def choose_allowed_action(action_name: str):
    if action_name not in ALLOWED_ACTIONS:
        raise ValueError("Unsupported action")
    return ALLOWED_ACTIONS[action_name]
~~~

Đây chỉ là ví dụ **type allowlist**. Production còn phải validate fields riêng cho mỗi action, không truyền raw dictionary chưa biết field names vào constructor một cách mù quáng.

### 9.4. Không biến XML property names thành Python attributes tùy ý

Một anti-pattern:

~~~python
# KHÔNG AN TOÀN nếu keys do client tạo:
for name, value in untrusted_xml_fields.items():
    setattr(domain_entity, name, value)
~~~

Nó có thể sửa thuộc tính nhạy cảm, ghi đè các fields khác hoặc kích hoạt descriptor/property setters. Với Python, nên dùng frozen dataclass hoặc DTO có constructor fields tường minh và map tới domain entity qua service code.

## 10. .NET: XmlReaderSettings trước XmlSerializer

Trong .NET, **XmlSerializer** có thể bind XML vào type đã biết. Khi nhận XML chưa tin cậy, tạo **XmlReader** có security settings rõ, rồi đưa reader cho serializer của DTO. Mẫu dưới dùng cú pháp C# hiện đại (nullable reference types và record).

~~~csharp
using System;
using System.IO;
using System.Text.RegularExpressions;
using System.Xml;
using System.Xml.Serialization;

[XmlRoot("createOrder", Namespace = "urn:example:orders:v1")]
public sealed class CreateOrderXml
{
    [XmlElement("itemCode", Namespace = "urn:example:orders:v1")]
    public string? ItemCode { get; set; }

    [XmlElement("quantity", Namespace = "urn:example:orders:v1")]
    public string? Quantity { get; set; }
}

public sealed record CreateOrderCommand(
    string ItemCode,
    int Quantity
);

public static class SafeOrderXml
{
    private const int MaxXmlBytes = 16 * 1024;

    public static CreateOrderCommand Parse(byte[] xmlBytes)
    {
        if (xmlBytes is null ||
            xmlBytes.Length == 0 ||
            xmlBytes.Length > MaxXmlBytes)
        {
            throw new ArgumentException("Invalid XML size");
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = MaxXmlBytes,
            MaxCharactersFromEntities = 1024,
            IgnoreComments = true
        };

        using var stream = new MemoryStream(xmlBytes);
        using var reader = XmlReader.Create(stream, settings);

        // Chỉ deserialize vào input DTO được biết trước.
        var serializer = new XmlSerializer(typeof(CreateOrderXml));
        var dto = (CreateOrderXml?)serializer.Deserialize(reader);

        if (dto?.ItemCode is null ||
            !Regex.IsMatch(dto.ItemCode, @"\A[A-Z0-9_-]{1,32}\z"))
        {
            throw new ArgumentException("Invalid itemCode");
        }

        if (dto.Quantity is null ||
            !Regex.IsMatch(dto.Quantity, @"\A[0-9]{1,3}\z") ||
            !int.TryParse(dto.Quantity, out var quantity) ||
            quantity < 1 || quantity > 100)
        {
            throw new ArgumentException("Invalid quantity");
        }

        return new CreateOrderCommand(
            dto.ItemCode, quantity
        );
    }
}
~~~

### 10.1. Các setting quan trọng

- **DtdProcessing.Prohibit:** yêu cầu XmlReader từ chối DTD;
- **XmlResolver = null:** không cung cấp resolver cho external resources;
- **MaxCharactersInDocument:** giới hạn số ký tự theo ngữ nghĩa XmlReader;
- **MaxCharactersFromEntities:** thêm một limit nếu một code path khác có hỗ trợ entity expansion; trong ví dụ này DTD đã bị cấm;
- **XmlSerializer(typeof(CreateOrderXml)):** chọn một DTO cố định, không chọn arbitrary class theo XML.

Con số minh họa phù hợp tài liệu nhỏ và cần hiệu chỉnh. Kiểm tra ngữ nghĩa của các properties trên **runtime đang dùng**, đặc biệt nếu 0 được hiểu là không giới hạn.

### 10.2. Strictness chưa đầy đủ nếu thiếu XSD

Đoạn code trên chưa cài đặt XSD validation. Một số serializer có thể bỏ qua unknown elements/attributes hoặc có callback **UnknownElement**, **UnknownAttribute**. Callback để quan sát **không tự thay cho việc reject**.

Khi cần strict contract:

- Bật XML Schema validation với schema do server cung cấp;
- Không tự tải schemaLocation từ client;
- Bắt validation errors và reject;
- Test unknown/duplicate elements, wrong namespace, xsi:type và xsi:nil;
- Không deserialize thẳng XML vào class chứa business setter side effects.

### 10.3. XmlSerializer, DataContractSerializer và XmlDictionaryReader

| API | Mục đích | Lưu ý bảo mật |
| --- | --- | --- |
| **XmlSerializer** | Bind XML với class/annotations/schema | DTO cố định, safe XmlReader, strict contract |
| **DataContractSerializer** | Data contract và object graphs qua known types | Kiểm soát known types và graph size |
| **XmlReader** | Parse XML stream | DTD/external access và ký tự limits |
| **XmlDictionaryReader** | Reader với quotas trong một số API | MaxDepth, MaxStringContentLength, MaxArrayLength... |
| **NetDataContractSerializer** | Lưu thêm thông tin runtime CLR types | Không phù hợp arbitrary untrusted data |
| **XamlReader** | Parse XAML object markup | Không phải một generic safe XML DTO parser |

Nếu ứng dụng dùng **DataContractSerializer**, phải kiểm soát **known types**, các tùy chọn object graph, quotas và XML reader. **Không chọn một serializer khôi phục arbitrary runtime classes** chỉ vì đầu vào là text/XML dễ đọc.

### 10.4. Deserialization không tự cấp quyền

Dù DTO có quantity hợp lệ, một người dùng vẫn có thể không được phép tạo đơn hoặc thay đổi một resource khác tenant. Authorization và business policies luôn nằm **sau parsing/schema validation** và trước mutation.

## 11. Những API XML deserialization có bề mặt nguy hiểm

### 11.1. Java Beans XMLDecoder không phải XML data parser thông thường

**java.beans.XMLDecoder** hỗ trợ một định dạng XML có ngữ nghĩa tạo object, khởi tạo JavaBeans và thao tác qua các thuộc tính/phương thức theo thiết kế API. Nó không phải lựa chọn phù hợp để nhận XML business data từ nguồn không tin cậy.

**Không dùng XMLDecoder để parse tài liệu XML do client/partner/file upload cung cấp mà chưa được tin cậy.** Nếu hệ thống cần import cấu hình XML, dùng parser/mapper vào class DTO cố định với schema và known types thay vì trao cho tài liệu quyền diễn giải JavaBeans operations.

Không cần chứng minh một gadget cụ thể để nhận diện điểm yếu kiến trúc: XMLDecoder diễn giải ngữ nghĩa **object operations** mạnh hơn việc đọc element/text thuần.

### 11.2. XStream: object graph, aliases và type permissions

**XStream** có khả năng chuyển XML thành object graph, với aliases, converters và cơ chế permissions cho các loại object có thể khôi phục. Thiết lập mặc định và security API cần được kiểm tra theo phiên bản.

Các câu hỏi review:

- Chỉ những classes nào được phép deserialize?
- Có **type allowlist** hẹp hay wildcard rộng?
- Những converters/custom adapters có tạo side effects không?
- Có object fields kiểu interface/abstract/Object cho phép subtype tùy ý không?
- XML aliases hoặc class names có được input chọn ngoài contract không?
- Có references/cycles gây graph growth không?
- Có bảo vệ DTD/XXE và XML parser riêng không?
- Thư viện/version có advisory cần xử lý không?

Đừng mở quyền cho cả package chỉ vì DTO nằm trong package đó nếu package còn chứa business services, file/network types hoặc các class không cần thiết.

Một **known-type allowlist** là điều kiện quan trọng nhưng không tự thay field validation, quotas hay authorization. Nếu chức năng chỉ cần vài fields, mapping trực tiếp sang DTO thường dễ kiểm chứng hơn việc khôi phục arbitrary object graph.

### 11.3. Jackson XML và polymorphic type metadata

**Jackson XML** có thể bind XML vào POJO, với annotations và những cơ chế polymorphic type handling tương tự các bindings khác của Jackson. Nguy cơ liên quan:

- Bật **default typing** quá rộng;
- Cho input chứa arbitrary runtime class names;
- Chấp nhận subtype ngoài allowlist;
- Dùng custom deserializer có side effects;
- Mapper nhận class có fields đặc quyền;
- XML parser StAX/JAXP phía dưới cho DTD/entity ngoài policy.

Không kết luận rằng **mọi ứng dụng dùng Jackson XML đều có RCE**. Rủi ro phụ thuộc phiên bản, type configuration, converters, classpath và runtime permissions.

Nếu cần polymorphism, dùng **discriminator enum** và **allowlisted subtypes** đã được review, thay vì để XML chọn class bằng tên package đầy đủ.

### 11.4. SOAP frameworks, Spring OXM và dependency wrappers

Một application có thể harden DOM parser ở helper A, nhưng SOAP/OXM framework B lại tự tạo StAX parser và dùng một cấu hình khác. Vì thế phải tìm **đúng nơi raw bytes được parse**.

Cần biết:

- Thư viện nào chịu trách nhiệm XML parsing đầu tiên?
- Framework có hỗ trợ cấm DTD/XXE và resource limits không?
- Mapper dùng những classes nào, có dynamic type loading không?
- XSD validation được áp ở đâu?
- Có source XML bị parse lại bởi dependency không?
- SOAP envelope/header/body có những giới hạn nào?
- Có test DTD fixture nhỏ xuyên qua framework thật không?

**Một cờ bảo mật trên một parser không tự cấu hình mọi XML parser trong service.**

### 11.5. Không đồng nhất XML deserialization với JSON deserialization

XML có namespace, DTD/entity, attributes, schema-instance metadata và nhiều chế độ parsing. JSON theo chuẩn không có DTD/entity resolver.

Tuy vậy, cả XML và JSON đều có thể gặp:

- Mass assignment;
- Dynamic/polymorphic type restoration;
- Unknown field handling;
- Dangerous constructors/setters;
- Resource exhaustion từ object graphs;
- Authorization mistakes;
- Second-order injection khi data đi sang sink khác.

Cần phân biệt **nguy cơ của định dạng** và **nguy cơ của object binding layer**.

## 12. Những khác biệt mapping dễ bị bỏ qua

### 12.1. Missing, empty, null và default

Ba tài liệu có thể được mapper hiểu khác nhau:

~~~xml
<!-- Field bị thiếu -->
<createOrder xmlns="urn:example:orders:v1">
  <quantity>2</quantity>
</createOrder>
~~~

~~~xml
<!-- Element rỗng -->
<createOrder xmlns="urn:example:orders:v1">
  <itemCode/>
  <quantity>2</quantity>
</createOrder>
~~~

~~~xml
<!-- Text chỉ gồm whitespace -->
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>   </itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

Một kiểu primitive có thể mang default zero/false khi thiếu field, khiến application nhầm **missing** với **value=0**. Hãy dùng nullable/boxed fields trong input DTO khi cần phát hiện missing, đồng thời kiểm tra required fields.

### 12.2. Attribute và element có thể cho hai giá trị cạnh tranh

~~~xml
<createOrder xmlns="urn:example:orders:v1" quantity="999">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

Nếu một validator đọc quantity từ element nhưng mapper khác lại lấy attribute, có thể sinh sai khác. Strict XSD/structural policy nên chỉ cho một vị trí hợp lệ và reject phần còn lại.

### 12.3. Namespace prefix không phải namespace identity

Hai XML fragments:

~~~xml
<a:createOrder xmlns:a="urn:example:orders:v1"/>
<b:createOrder xmlns:b="urn:example:orders:v1"/>
~~~

có cùng **expanded name**, dù prefix khác. Kiểm tra **namespace URI và local name**, không dùng raw prefix string để quyết định hợp đồng.

### 12.4. Duplicate first-wins/last-wins

Một mapper có thể lấy giá trị đầu, cuối, mảng hoặc reject khi field lặp. Nếu schema dự kiến một quantity, phải dùng maxOccurs=1 hoặc structural check tương đương. Đừng để validator và business mapper chọn hai giá trị khác nhau.

### 12.5. XML ID/IDREF và graph references

Một số mô hình binding hỗ trợ IDs và references, có thể khôi phục object graph với vòng lặp hoặc shared references. Khi bật:

- Giới hạn object count, reference count, graph depth;
- Reject duplicate IDs/dangling references;
- Không tự resolve network/file URIs;
- Không coi object ID trong XML là quyền truy cập DB entity;
- Không cho graph reference bypass field validation;
- Không cho XML tham chiếu resource thuộc tenant khác chỉ bằng ID.

### 12.6. Mixed content và whitespace

XML cho phép text xen giữa child elements. Ví dụ:

~~~xml
<itemCode xmlns="urn:example:orders:v1">BOOK
  <extra>IGNORED</extra>
-42</itemCode>
~~~

Nếu contract yêu cầu itemCode chỉ là text, phải reject nested element. Không gọi một hàm thu thập toàn bộ descendant text rồi bỏ qua cấu trúc lạ.

### 12.7. xsi:type và extension points

Những schema có **xs:any**, **xs:anyAttribute**, permissive extensions hoặc runtime subtype mapping mở rộng bề mặt dữ liệu có thể điều khiển. Nếu thật sự cần:

- Cô lập extension subtree;
- Đặt size/field/depth limits;
- Chỉ cho subtype/aliases đã duyệt;
- Không để extension ghi đè core security fields;
- Có versioning và migration test;
- Kiểm tra behavior khi dependency classpath có thêm types.

### 12.8. XML attributes có thể chứa resource references

Các thuộc tính như **href**, **src**, **schemaLocation**, **xml:base** hoặc những URI theo application schema có thể chứa đường dẫn hoặc URL. Chúng không tự gây SSRF chỉ vì xuất hiện; rủi ro phụ thuộc **consumer** có tự resolve chúng hay không.

Không gọi network/file IO dựa trên raw URI mà chưa có allowlist, URL parser, scheme/host/IP policy và quyền phù hợp. Một mapper an toàn về object types vẫn có thể truyền URL untrusted sang downloader ở bước sau.

## 13. Giới hạn tài nguyên trước và sau object mapping

Một XML không có DTD và đúng cú pháp vẫn có thể là tài liệu rất lớn, nhiều nodes, attributes hoặc nested elements. Mỗi khi object mapper tạo class instance/collection, memory overhead có thể tăng.

| Kiểm soát | Tầng | Nguy cơ được giảm |
| --- | --- | --- |
| **Request body bytes** | Ingress | Payload quá lớn |
| **DTD/DOCTYPE rejection** | Parser | Entity definitions khi không cần |
| **External entity/DTD access denial** | Parser | XXE, file/network IO |
| **Entity replacement/size limits** | Parser | Internal entity amplification nếu có DTD |
| **Element depth** | Parser/validator | Cấu trúc lồng sâu |
| **Element/node count** | Parser/mapper | DOM/object graph quá lớn |
| **Attribute count/value length** | Parser/validator | Attribute explosion |
| **Max collection cardinality** | DTO/schema | List/array khổng lồ |
| **Object graph reference count** | Serializer | Graph cycles/references |
| **CPU/memory/time quota** | Worker | Tác động lên host |
| **Concurrency/bounded queue** | Service | Overload đồng thời |
| **Output/event size** | Downstream | Phát sinh output khổng lồ |
| **Archive expanded bytes** | Importer | ZIP/XML container bomb |

### 13.1. Byte limit không thay DOM/object count limit

Một XML có rất nhiều tags ngắn có thể tạo rất nhiều node/object. Dù raw bytes nằm dưới upload size limit, memory footprint của DOM hoặc bound objects có thể lớn hơn đáng kể. Cần quotas theo workload.

### 13.2. Streaming không mặc nhiên miễn nhiễm XML bomb

SAX/StAX có thể giảm peak memory vì không giữ DOM toàn bộ, nhưng vẫn có thể:

- Phát ra số lượng events lớn;
- Mở rộng entities nếu DTD được cho phép;
- Gây callback tạo vô hạn objects;
- Đọc external resources;
- Tốn CPU/time vì schema hoặc collection lớn.

Streaming phải đi với parser policy, counters, deadlines và bounded downstream mapping.

### 13.3. Timeout HTTP không đồng nghĩa parser ngừng

Một gateway trả timeout có thể chỉ ngừng chờ, trong khi background worker vẫn parse XML. Nếu workload rủi ro cao, áp parser limits trước, sau đó worker isolation (CPU/memory/time/process), bounded queue và cancellation/cleanup có kiểm chứng.

### 13.4. XML trong archive tạo nhiều lớp khuếch đại

Ví dụ import DOCX/EPUB/OOXML:

~~~text
File archive nhỏ
  -> ZIP extraction
  -> XML parts
  -> XML parsing
  -> object mapping
  -> rendering/output
~~~

Cần bảo vệ cả **archive entry paths**, **decompressed bytes**, **XML parser budgets**, **object count** và **renderer output**. Chặn XXE không tự chặn ZIP bomb hoặc path traversal.

## 14. Authorization và business-state mapping

Một XML hợp lệ chỉ chứng minh input thuộc contract. Nó không cấp quyền thực hiện thao tác.

~~~text
createOrder(itemCode="BOOK-42", quantity=2)
  -> parse XML an toàn
  -> strict schema validation
  -> DTO
  -> field validation
  -> authenticate principal
  -> authorize order.create cho tenant hiện tại
  -> kiểm tra item/catalog/quota/business rules
  -> tạo orderId do server sinh
  -> trạng thái approved=false theo workflow
  -> commit transaction
~~~

### 14.1. Không lấy actor/tenant từ XML

Nếu XML chứa những trường ngoài contract:

~~~xml
<tenantId>another-tenant</tenantId>
<createdBy>admin</createdBy>
<approved>true</approved>
~~~

thì phải **reject** nếu strict schema không cho. Không dùng chúng để thay đổi authenticated principal, current tenant hoặc approval state.

Nếu business cho phép người dùng chọn một target tenant/resource, đó phải là **tham số được authorize**, không tự trở thành tenant identity.

### 14.2. Update operations và per-field permissions

Một người dùng có thể được sửa **displayName** nhưng không được sửa **role** hoặc **billingStatus**. DTO cho update phải chứa đúng fields được sửa theo quyền, không lấy toàn bộ XML và tự set tất cả properties trên entity đã load.

Một đường xử lý phù hợp:

- Xác định resource ID qua route/contract;
- Tải entity trong tenant scope được phép;
- Kiểm tra quyền sửa resource và từng field;
- Apply các giá trị trong input DTO;
- Kiểm tra invariants;
- Commit transaction và audit kết quả.

### 14.3. Constructors và setters có side effects

Nếu một class có setter/constructor gửi message, ghi file hoặc gọi DB, XML mapper có thể kích hoạt side effect **trước khi business validation**.

DTO nhận input nên là **data-only**, không có methods thay đổi hệ thống khi mapper gán field. Side effects chỉ xảy ra sau parser, XSD, field validation, authorization và transaction boundary.

### 14.4. Mass assignment có thể xuất hiện ngoài XML mapper

Một handler có thể validate XML đúng nhưng sau đó merge thêm query/body/header map tùy ý vào entity. Do đó phải xem toàn bộ đường **từ input đến mutation**, không chỉ lời gọi JAXB/XmlSerializer.

## 15. Second-order injection và output sau XML mapping

Dữ liệu đã parse vào một DTO vẫn có thể được dùng ở sink khác:

| Sink | Lỗi có thể xuất hiện | Phòng vệ |
| --- | --- | --- |
| **SQL/NoSQL** | Ghép string thành query/filter | Parameters, structured query API |
| **Shell/OS command** | Ghép vào lệnh shell | Không dùng shell, argument arrays |
| **XPath/XQuery** | Ghép thành expression | Fixed expression + variable binding |
| **HTML/DOM** | Render field như markup | Text encoding/sanitization theo context |
| **Template** | Compile user text như template source | Data-only context, trusted template |
| **Filesystem path** | XML field làm relative/absolute path | Identifier mapping, path containment |
| **HTTP URL** | URL do XML cung cấp kích hoạt download | SSRF protections, allowlist |
| **CSV/spreadsheet** | Cell giống công thức | Spreadsheet-specific cell policy |
| **Log/SIEM** | CRLF hoặc query injection | Structured logging, safe query construction |
| **AI prompt** | XML chứa instruction giả mạo quyền | Treat as data, tool authority boundaries |

### 15.1. XML escaping không thay HTML output encoding

Một giá trị text trong XML đã được parse có thể chứa ký tự **<** hoặc **&**. Nếu đưa text vào HTML, phải **encode theo HTML context**, không coi nó an toàn vì đã nằm trong XML.

### 15.2. SQL parameterization và authorization vẫn cần thiết

Dù itemCode tuân regex, dữ liệu vẫn phải được sử dụng qua prepared statements/query builder phù hợp và kiểm tra quyền truy cập resource. Regex không thay parameterization hoặc tenant scoping.

### 15.3. Đừng lưu XML rồi deserialize lại bằng parser khác

Một hệ thống có thể nhận XML, validate bằng parser an toàn rồi lưu raw bytes. Sau đó một background worker đọc lại bằng thư viện khác với DTD/type settings yếu hơn. Đây là **second-order risk**.

Nếu phải lưu XML:

- Ghi provenance/validation version;
- Giới hạn size/retention;
- Bảo đảm mọi reader dùng parser policy tương đương;
- Không coi raw XML tự trusted chỉ vì từng đi qua API;
- Cân nhắc lưu **validated typed representation** thay raw XML khi phù hợp.

### 15.4. Logging rejected XML

Không ghi nguyên XML body vào log vì có thể chứa credential, PII, CRLF hoặc nội dung bị cố ý làm rối log viewer. Ghi **reason codes**, route ID, measured input bytes, policy version và correlation ID do server tạo.

Nếu cần forensic evidence, dùng kho riêng có encryption, access controls và retention, không default full-body logging.

## 16. Kiểm thử XML object mapping bằng fixture nhỏ, có oracle rõ

Để kiểm tra một XML mapper có được harden đúng không, không cần tạo payload phá hoại hoặc cố kích hoạt gadget thật. Hãy kiểm tra **bất biến bảo mật** bằng fixtures nhỏ, test DTO shape và quan sát xem có side effect ngoài dự kiến hay không.

Một **test oracle** là kết quả kỳ vọng đủ rõ để quyết định pass/fail. Với API **createOrder**, oracle có thể gồm:

~~~text
Accepted input:
  XML đúng namespace và XSD
  itemCode hợp lệ
  quantity nguyên 1..100
  không DTD, không unknown fields
  caller có quyền order.create

Rejected input:
  malformed / DOCTYPE / unknown elements
  duplicate quantity / invalid xsi:type
  input thiếu field hoặc quantity ngoài range
  dynamic type ngoài allowlist
  caller không có quyền

Invariants:
  XML không thể set approved, role, tenantId, paymentStatus
  XML không thể quyết định class/method/constructor tùy ý
  parser không gọi external resource resolver
  một rejected request không gây business side effects
  error logging không chứa raw secret/payload
~~~

### 16.1. Fixture hợp lệ

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

Kỳ vọng: parse, strict schema validation và DTO mapping thành công; business operation chỉ được thực hiện nếu authorization đã cho phép.

### 16.2. Fixture DOCTYPE nội bộ rất nhỏ

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE createOrder [
  <!ENTITY code "BOOK-42">
]>
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>&code;</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

Kỳ vọng cho use case không cần DTD: **reject DOCTYPE**, không chờ mở rộng lớn. Đây là test parser policy an toàn, không phải benchmark CPU exhaustion.

### 16.3. Unknown security field

~~~xml
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
  <approved>true</approved>
</createOrder>
~~~

Kỳ vọng:

- Strict schema/structural validator reject;
- Không tạo order đã approved;
- Không chèn field approved vào domain entity;
- Audit ghi reason code như **unknown_field** hoặc **schema_validation_failed**, không log toàn raw XML.

**Nếu mapper chỉ bỏ qua approved và DTO không nhận nó**, ứng dụng có thể tránh mass assignment nhưng vẫn nên đánh giá việc chấp nhận unknown fields có phù hợp API contract hay không.

### 16.4. Duplicate quantity

~~~xml
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
  <quantity>999</quantity>
</createOrder>
~~~

Kỳ vọng: reject duplicate/cardinality, không chọn first/last tùy mapper. Kiểm thử này quan trọng nếu một bước xác thực và bước business mapping dùng hai parser khác nhau.

### 16.5. Sai namespace

~~~xml
<createOrder xmlns="urn:another:contract">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

Kỳ vọng: reject do root namespace không đúng. Không chỉ so **createOrder** local name.

### 16.6. xsi:type không thuộc contract

~~~xml
<createOrder
  xmlns="urn:example:orders:v1"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
  xsi:type="UnexpectedSubtype">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

Kỳ vọng nếu schema không cho attribute/subtype: reject. Không cần sử dụng type name trỏ đến class thật hoặc kiểm tra exploit chain. Mục tiêu là chứng minh **input không được chọn arbitrary runtime type**.

### 16.7. xsi:nil, missing và empty

Các trường hợp:

~~~xml
<createOrder
  xmlns="urn:example:orders:v1"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <itemCode xsi:nil="true"/>
  <quantity>2</quantity>
</createOrder>
~~~

~~~xml
<createOrder xmlns="urn:example:orders:v1">
  <itemCode/>
  <quantity>2</quantity>
</createOrder>
~~~

~~~xml
<createOrder xmlns="urn:example:orders:v1">
  <quantity>2</quantity>
</createOrder>
~~~

Kỳ vọng: reject theo required-field, null/empty và XSD policy, không để missing biến thành giá trị mặc định được chấp nhận.

### 16.8. Resource quota với fixture có kiểm soát

Không tạo một XML có hàng triệu nodes để test parser. Trong test environment, hạ quota:

~~~text
MAX_XML_BYTES = 256
MAX_ELEMENTS = 8
MAX_DEPTH = 3
MAX_COLLECTION_ITEMS = 4
~~~

Sau đó dùng tài liệu chỉ **nhỉnh hơn** các giới hạn để kiểm tra rejection và cleanup. Nếu library không hỗ trợ node/depth quota trực tiếp, ứng dụng phải có validator/worker budget riêng thay vì giả định cờ parser vô hiệu hóa mọi DoS.

### 16.9. Unit test Python cho mapper tường minh

Ví dụ pytest, giả sử hàm **parse_order_xml** ở mục 9 đã được import:

~~~python
import pytest

def test_valid_xml_maps_to_data_only_command():
    xml = b"""<?xml version="1.0"?>
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>"""

    result = parse_order_xml(xml)
    assert result.item_code == "BOOK-42"
    assert result.quantity == 2
    assert not hasattr(result, "approved")
    assert not hasattr(result, "tenant_id")

def test_unknown_security_field_is_rejected():
    xml = b"""<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
  <approved>true</approved>
</createOrder>"""

    with pytest.raises(ValueError):
        parse_order_xml(xml)

def test_duplicate_quantity_is_rejected():
    xml = b"""<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
  <quantity>3</quantity>
</createOrder>"""

    with pytest.raises(ValueError):
        parse_order_xml(xml)

def test_small_dtd_is_rejected():
    xml = b"""<!DOCTYPE createOrder [
  <!ENTITY item "BOOK-42">
]>
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>&item;</itemCode>
  <quantity>2</quantity>
</createOrder>"""

    with pytest.raises(ValueError):
        parse_order_xml(xml)

def test_wrong_namespace_is_rejected():
    xml = b"""<createOrder xmlns="urn:wrong">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>"""

    with pytest.raises(ValueError):
        parse_order_xml(xml)
~~~

Đây là unit tests cho parser + mapper Python. Chúng **chưa chứng minh** authorization, persistence, gateway/queue handling hoặc logging an toàn; cần integration tests đúng pipeline.

### 16.10. Integration tests với side effects

Trong môi trường cô lập:

~~~text
Test request / SOAP / import fixture
  -> real HTTP/XML parser
  -> actual mapper
  -> schema validation
  -> authorization middleware
  -> business service
  -> test database / audit sink
~~~

Quan sát:

- DB không có order nếu input bị từ chối;
- Không có message/event gửi ra ngoài;
- Không thay role/tenant/approval;
- External resolver call count bằng 0;
- Một rejection tạo audit event đúng schema (nếu chính sách cần);
- Không có plaintext credential/raw XML trong log;
- Worker/queue slots được giải phóng khi parser lỗi.

Một test chỉ assert **HTTP 400** là chưa đủ nếu mapper đã tạo side effect trước khi phát hiện lỗi.

## 17. Ma trận kiểm thử bảo mật XML object mapping

| ID | Nhóm | Tình huống | Kỳ vọng |
| --- | --- | --- | --- |
| XM-01 | Baseline | XML hợp lệ đúng contract | Parse DTO đúng, không field đặc quyền |
| XM-02 | Encoding | XML UTF-8 Unicode hợp lệ | Hành vi theo schema |
| XM-03 | Syntax | XML malformed tags | Reject có kiểm soát |
| XM-04 | Syntax | Root thiếu hoặc nhiều roots | Reject |
| XM-05 | Root | Root local name sai | Reject |
| XM-06 | Namespace | Root URI sai | Reject |
| XM-07 | Namespace | Prefix khác nhưng cùng URI | Xử lý đúng expanded name |
| XM-08 | Namespace | Child URI sai | Reject |
| XM-09 | Attribute | Root có unknown attribute | Reject strict contract |
| XM-10 | Attribute | Child chứa unknown attribute | Reject |
| XM-11 | Required | Thiếu itemCode | Reject |
| XM-12 | Required | Thiếu quantity | Reject |
| XM-13 | Empty | itemCode rỗng | Reject |
| XM-14 | Whitespace | itemCode chỉ khoảng trắng | Reject |
| XM-15 | Numeric | quantity là chữ | Reject |
| XM-16 | Numeric | quantity=0 | Reject |
| XM-17 | Numeric | quantity vượt 100 | Reject |
| XM-18 | Numeric | quantity unicode digits ngoài policy | Reject nếu chỉ cho ASCII |
| XM-19 | Numeric | quantity có dấu cộng/whitespace | Reject nếu contract yêu cầu ASCII strict |
| XM-20 | Duplicate | Hai quantity elements | Reject |
| XM-21 | Duplicate | Hai itemCode elements | Reject |
| XM-22 | Order | Children đảo thứ tự | Reject nếu XSD sequence bắt buộc |
| XM-23 | Unknown | Extra element approved | Reject, không mass assign |
| XM-24 | Unknown | Extra attribute role | Reject |
| XM-25 | Polymorphism | xsi:type ngoài allowlist | Reject |
| XM-26 | Polymorphism | Arbitrary class name trong type hint | Không load class |
| XM-27 | Nil | xsi:nil khi field required/non-nillable | Reject |
| XM-28 | Mixed content | Nested element trong itemCode | Reject |
| XM-29 | Graph | Duplicate XML IDs | Reject nếu ID contract dùng |
| XM-30 | Graph | Unresolved references | Reject |
| XM-31 | Graph | Cyclic references vượt budget | Reject, không OOM |
| XM-32 | DTD | Internal DTD entity nhỏ | Reject khi không cần DTD |
| XM-33 | DTD | External DTD | Reject, không tải |
| XM-34 | XXE | External general entity | Không đọc file/network |
| XM-35 | XXE | External parameter entity | Không đọc file/network |
| XM-36 | Entity | Internal expansion fixture nhỏ | Parser policy reject |
| XM-37 | XInclude | XInclude reference khi không dùng | Không resolve tài nguyên |
| XM-38 | Schema | Client schemaLocation hint | Không tự tải schema URI |
| XM-39 | Schema | Trusted local XSD | Được sử dụng đúng version |
| XM-40 | Schema | Unknown xs:any extension | Không được chấp nhận nếu strict |
| XM-41 | Config | Parser secure feature unsupported | Fail closed |
| XM-42 | Java | JAXB via safe DOMSource | Reject DTD, bind known DTO |
| XM-43 | Java | JAXB required=true nhưng thiếu field | XSD/validation vẫn reject |
| XM-44 | Java | XMLDecoder với untrusted XML | Không có endpoint dùng API này |
| XM-45 | Java | XStream type không allowlisted | Reject |
| XM-46 | Java | Jackson XML default typing rộng | Bị cấm/giới hạn subtype |
| XM-47 | Python | defusedxml forbid DTD/entities | Reject |
| XM-48 | Python | Manual DTO mapping | Reject unknown/duplicates |
| XM-49 | Python | setattr từ raw XML keys | Không dùng lên domain entity |
| XM-50 | .NET | XmlReader DtdProcessing.Prohibit | Reject DTD |
| XM-51 | .NET | XmlSerializer known DTO | Không tạo arbitrary type |
| XM-52 | .NET | Unknown XmlSerializer element | Strict schema/handler reject |
| XM-53 | .NET | DataContract known type ngoài set | Reject |
| XM-54 | Size | XML vượt raw body bytes | Reject trước parse |
| XM-55 | Count | Node/element count vượt quota | Reject |
| XM-56 | Depth | XML lồng sâu vượt quota | Reject |
| XM-57 | Attribute | Quá nhiều attributes | Reject |
| XM-58 | Collection | Quá nhiều items | Reject |
| XM-59 | Time | Parse worker deadline hết | Không giữ task vô hạn |
| XM-60 | Memory | XML làm vượt worker quota | Không ảnh hưởng toàn host |
| XM-61 | Concurrency | Nhiều XML jobs đồng thời | Bounded queue |
| XM-62 | Domain | XML có tenantId khác | Không ghi đè trusted tenant |
| XM-63 | Domain | XML có approved=true | Không cấp approval từ client |
| XM-64 | Authz | User không có order.create permission | Deny, không side effect |
| XM-65 | Authz | User tham chiếu resource tenant khác | Deny |
| XM-66 | Setter | DTO constructor/setter có IO | Không có side effect trên deserialize |
| XM-67 | Second-order | XML string dùng trong SQL | Parameterization |
| XM-68 | Second-order | XML string dùng trong HTML | Output encoding |
| XM-69 | Second-order | XML URL dùng bởi downloader | SSRF policy |
| XM-70 | Second-order | XML path dùng ghi file | Path containment |
| XM-71 | Audit | Rejected XML có CRLF/PII | Reason code, không log raw |
| XM-72 | Retry | Cùng request được xử lý lại | Idempotency policy đúng |
| XM-73 | Transaction | Validation fail sau partial mutation | Rollback/audit state chính xác |
| XM-74 | Proxy | Gateway có XML parser khác | Cùng policy được test |
| XM-75 | SOAP | SOAP framework tự parse body | XXE/DTD policy áp thực tế |
| XM-76 | Queue | Stored XML parse lại bằng worker | Không dùng weaker parser |
| XM-77 | Archive | XML bên trong ZIP/OOXML | Có cả extraction và XML quotas |
| XM-78 | Upgrade | XML library/JDK/.NET version mới | Regression PASS |
| XM-79 | Privacy | Event log chứa token/credential | Không ghi secret |
| XM-80 | Output | XML-derived text được xuất CSV | Formula policy theo consumer |

### 17.1. Cách diễn giải ma trận

Không có một expected behavior chung cho mọi XML product:

- API chỉ nhận **createOrder** có thể reject mọi attributes/extensions.
- Một hệ thống SOAP chuẩn hóa có thể cần namespaces và header fields khác.
- Một công cụ đọc SVG/XML văn bản có thể cần mixed content theo schema.
- Một serializer hỗ trợ references có thể cần bounded object graph với kiểm tra ID.
- Một integration legacy buộc dùng DTD phải có ngoại lệ bảo mật riêng.

**Hãy xác định contract rồi viết oracle**, không thay đổi oracle chỉ vì parser mặc định đã cho qua một XML bất ngờ.

### 17.2. Test loại rủi ro, không thử payload gây hại thật

Đối với DTD, dùng internal entity nhỏ và assert reject. Đối với dynamic type, dùng **một tên subtype không nằm trong allowlist** và assert không được chọn; không cần class/gadget có side effects.

Đối với resource quota, hạ ngưỡng trong test environment rồi vượt nhẹ. Đối với file/network resolver, dùng fake resolver/mock để assert **0 requests** thay vì thực hiện truy vấn ra hệ thống thật.

### 17.3. Regression phải chạy trên implementation thật

Một test manual mapping Python pass không chứng minh SOAP service Java hoặc .NET serializer của sản phẩm an toàn. Cần kiểm thử đúng:

- Parser factory và XML binding library;
- Runtime version/provider;
- Schema resources;
- Framework middleware;
- Gateway và job worker;
- Collector/logging;
- Deployment permissions và resource limits.

Không nâng JDK/XML library rồi mặc định security configuration có cùng semantics nếu không có regression.

## 18. Tình huống thực tế và quyết định bảo vệ

### 18.1. SOAP endpoint chuyển XML thành Java object

Một SOAP gateway nhận request XML rồi bind body vào POJO trước khi gọi method của service.

**Rủi ro cần kiểm tra:**

- Gateway có DTD/external entity policy không?
- SOAP library tạo parser riêng hay dùng parser do application cấu hình?
- Có schema validation trước binding không?
- SOAP header chứa identity có được xác thực hay chỉ là dữ liệu do client điền?
- Một mapper có thể gọi service setter có side effects trước authz không?
- Request size và object graph quotas được áp ở hop nào?

**Hướng phòng vệ:** Hardening parser ở đúng SOAP framework, schema/DTO đóng, authentication và authorization trước nghiệp vụ, bounded resource usage và integration test qua endpoint test thật.

### 18.2. SAML assertions hoặc metadata

SAML dựa trên XML và có những nguy cơ riêng: XXE/resource exhaustion, XML signature wrapping, chọn nhầm node đã được ký, validation sai issuer/audience và replay.

**XML object mapping an toàn không tự giải quyết SAML signature security.** Một XML được bind thành object hợp lệ vẫn có thể không đáng tin nếu chữ ký được kiểm tra trên phần tử khác với phần tử được ứng dụng sử dụng.

Với SAML, nên dùng thư viện/protocol implementation đã được bảo trì và cấu hình đúng. Không tự dựng hệ thống SAML bằng cách bind XML vào POJO rồi đọc cờ **authenticated=true**.

### 18.3. XML import từ partner

Dữ liệu từ partner qua TLS hoặc mutual TLS vẫn có thể malformed, không đúng schema hoặc chứa extension fields bị xử lý ngoài dự kiến.

**Đối tác được xác thực** xác định provenance của kênh, không tự chứng minh mọi XML field có quyền điều khiển hệ thống.

Nên có:

- Versioned partner schema;
- Known DTO/subtype allowlist;
- DTD/external entity policy;
- Quotas và timeouts;
- Business/tenant authorization;
- Reject reason codes;
- Schema drift tests khi partner thay format.

### 18.4. XML stored trong database hoặc message queue

Một service nhận XML, kiểm tra một vài fields rồi lưu raw XML. Ngày hôm sau một background job dùng mapper mới với **dynamic typing** hoặc parser cho DTD để deserialize lại.

Đây là kiểu **second-order deserialization risk**: dữ liệu từng đi qua một lớp validation nhưng được diễn giải lại ở một trust boundary mới.

Phòng vệ:

- Mọi consumer áp parser policy tương đương;
- Không suy từ “đã nằm trong database” ra trusted;
- Lưu typed validated data khi có thể;
- Ghi schema/policy version;
- Không cho một migration job bật arbitrary XML object restoration;
- Test lại dữ liệu legacy trước khi đổi mapper.

### 18.5. XML dùng để cập nhật cấu hình hệ thống

Một API quản trị có thể nhận XML để thay đổi cấu hình. Nếu deserialize trực tiếp vào configuration object có setters liên quan file paths, URLs hoặc runtime flags, đầu vào có thể làm thay đổi hành vi nguy hiểm.

Nên:

- Chỉ cấp endpoint cho role phù hợp;
- DTO update riêng và field allowlist;
- Không cho user tự chọn class/type/plugin;
- Có allowlist path/URL và validation theo từng field;
- Có dry-run, approval hoặc change-review cho cấu hình rủi ro;
- Không cập nhật live object trước validation;
- Audit bản thay đổi metadata, không log secrets.

### 18.6. XML trong tài liệu văn phòng

Một importer có thể mở DOCX/XLSX/PPTX, giải nén ZIP, đọc nhiều XML parts rồi map thành objects hoặc preview.

Hệ thống cần bảo vệ:

~~~text
Archive size/entry path checks
  -> XML parser DTD/entity policy
  -> object mapping type/graph quotas
  -> media/image/renderer sandbox
  -> authorized artifact publish
~~~

Không đánh đồng một file XML hợp lệ với một tài liệu được phép chứa macro, external links hoặc active content.

### 18.7. API có plugin/extension types

Nếu một sản phẩm cho phép thêm plugins và dùng XML để mô tả dữ liệu plugin, tránh để input tự chọn arbitrary classes trong classpath.

Một thiết kế an toàn hơn:

- Plugin registry do server quản lý;
- Discriminator là enum/ID hữu hạn;
- Plugin type được phép theo tenant/role;
- Mỗi plugin có schema riêng và quotas;
- Extension data không ghi đè core fields;
- Không khởi tạo service object chỉ vì XML chứa tên lớp;
- Plugin execution xảy ra sau authorization, không ngay lúc deserialize.

### 18.8. Lỗi do default values

Một XML không chứa **quantity** có thể dẫn tới int default=0 ở một số binding class; một code path khác coi 0 là “unlimited” hoặc “không áp quota”. Đây là lỗi nghĩa vụ validation hơn là injection truyền thống, nhưng cùng bắt nguồn từ việc để input điều khiển semantics không được kiểm chứng.

Nên phân biệt **missing**, **explicit 0**, **null** và **valid range**, không sử dụng default của object serializer làm business policy.

## 19. Những sai lầm thường gặp

### “XML chỉ là text nên an toàn hơn binary deserialization”

Không hẳn. XML có thể là input của một object mapper hoặc XML interpreter với semantics phức tạp. Tính dễ đọc không bảo đảm an toàn về type, field, parser hay side effects.

### “Chỉ cần XML parse được thì có thể gọi business service”

Không. Parse đúng cú pháp không chứng minh schema, field values, authorization hoặc resource ownership hợp lệ.

### “JAXB/XmlSerializer tự reject unknown elements theo mọi cấu hình”

Không thể dựa vào giả định chung. Cần strict schema/structural validation và test trên đúng mapper/provider.

### “Annotation required=true tự bảo đảm không có missing fields”

Không nên coi annotation là toàn bộ runtime validator. Dùng XSD/explicit presence checks và test missing/empty/duplicate cases.

### “DTD đã bị tắt thì mọi lỗ hổng deserialization biến mất”

Không. Mass assignment, dynamic typing, unsafe converters, business authorization và resource exhaustion từ XML lớn vẫn có thể tồn tại.

### “Tắt network là ngăn Billion laughs”

Không. Internal DTD entity expansion có thể không cần network. Nếu không cần DTD, cấm DOCTYPE ở parser.

### “Dùng regex chặn DOCTYPE là đủ”

Không. XML có cú pháp/encoding cần parser xử lý. Cấm DTD tại XML parser và fail closed nếu feature không hỗ trợ.

### “Cho phép arbitrary xsi:type giúp dễ tương thích schema”

Nó có thể mở type surface và semantics không mong muốn trong các mapper hỗ trợ dynamic types. Giới hạn subtype theo allowlist; nếu contract không cần thì reject.

### “Dùng DomainEntity làm input DTO đỡ phải map thêm”

Đây là một nguồn mass assignment rõ rệt: entity chứa server-controlled fields như tenant, role, approval hoặc payment state. Dùng DTO riêng cho create/update.

### “Setter của object mapping có thể gọi DB để validate”

Đó là side effect xảy ra trước khi hoàn tất schema/authorization. DTO nên data-only; business service mới tạo IO sau validation.

### “Dùng Object hoặc interface cho mọi field sẽ linh hoạt và an toàn”

Một mapper có thể phải chọn runtime subtype để tạo object. Nếu type allowlist không chặt, bề mặt deserialization lớn hơn nhiều. Chỉ dùng polymorphism khi có nhu cầu thật và test type permissions.

### “XMLDecoder là một XML parser tiện lợi”

Không. Java Beans XMLDecoder có semantics object creation/method invocation, không phù hợp untrusted business XML.

### “Một XSD có xs:any sẽ tự bảo vệ extension fields”

Không. Extension openness là quyết định schema, cần giới hạn depth/count/type và ngăn override core fields.

### “Namespace prefix phải đúng y như mẫu thì XML mới an toàn”

Không. Expanded name dựa trên namespace URI + local name; prefix là alias. Kiểm tra đúng namespace URI.

### “Hai quantity elements thì mapper sẽ tự chọn đúng cái cần dùng”

Không có behavior universal. Validator và mapper khác nhau có thể chọn first/last hoặc reject. Strict cardinality tránh ambiguity.

### “Nếu XmlSerializer đã nhận kiểu DTO cố định thì không cần kiểm tra type/range”

Không đúng. DTO chỉ hạn chế field surface; nó không bảo đảm quantity 1–100, itemCode hợp lệ hay caller có quyền.

### “Sử dụng XML Schema do client cung cấp giúp validation linh hoạt”

Một schema URL hoặc import do client chỉ định có thể mở đường external access và contract confusion. Schema cần thuộc server hoặc trusted allowlist.

### “Không có XXE nghĩa là XML không thể DoS”

Không. XML rất lớn/nhiều nodes/depth vẫn có thể gây memory/CPU exhaustion. Phải có quotas độc lập.

### “XML đã được kiểm tra một lần nên có thể parse lại bằng library khác”

Không. Raw bytes khi được parse lại tạo ranh giới mới; library thứ hai có thể có DTD/type/extension defaults khác.

### “Một XML hợp lệ đã cấp quyền sửa tenant hoặc approved”

Không. XML chỉ là request data. Actor/tenant/approval được xác định bởi authenticated context và business workflow.

### “Đã XML escape đúng thì HTML/SQL/XPath sau đó tự an toàn”

Không. Mỗi sink có grammar và phòng vệ khác nhau: parameterization, output encoding, URL/path policy, fixed templates.

### “Test parser bằng một XML bomb thật trên production mới biết an toàn”

Không. Với policy cấm DTD, một fixture internal entity nhỏ đủ chứng minh rejection. Resource tests dùng quotas thấp trong môi trường cô lập.

## 20. Checklist review pull request

- [ ] Xác định nguồn XML và trust level: API, SOAP, partner, queue, upload, archive.
- [ ] Có HTTP/file body byte limit trước parser.
- [ ] Dùng XML parser/reader được cấu hình an toàn ở đúng entry point.
- [ ] Khi không cần DTD, parser từ chối DOCTYPE.
- [ ] External general/parameter entities bị tắt khi không cần.
- [ ] External DTD/schema/stylesheet access bị giới hạn.
- [ ] Không xem no_network hoặc input bytes là đủ chống Billion laughs.
- [ ] Parser feature không hỗ trợ gây fail closed.
- [ ] Không dùng Java Beans XMLDecoder cho untrusted XML.
- [ ] Không deserialize arbitrary class names/runtime type hints từ client.
- [ ] XStream/Jackson XML/DataContract known types được allowlist theo use case.
- [ ] Các custom converters/constructors/setters không có side effects trước validation.
- [ ] DTO tách khỏi domain entity và chỉ có các fields client được phép cung cấp.
- [ ] Không có server-only fields như role, tenant, owner, paid, approved trong input DTO.
- [ ] Unknown elements và attributes được reject nếu strict contract yêu cầu.
- [ ] Root expanded name và namespace được xác minh.
- [ ] xsi:type/xsi:nil được xử lý theo schema policy.
- [ ] Duplicate elements và cardinality được validate.
- [ ] Missing, empty, whitespace, null và default semantics được kiểm thử.
- [ ] XSD schema được server quản lý/pin version, không tự lấy từ client URI.
- [ ] XSD include/import resolver bị giới hạn theo policy.
- [ ] Không coi @XmlElement(required=true) là thay thế strict XSD validation.
- [ ] Không dùng field names XML làm arbitrary class/property names.
- [ ] Collections và object references có depth/count/size limits.
- [ ] Có resource quotas: bytes, nodes, depth, CPU, memory, time, concurrency.
- [ ] Streaming parser không làm downstream tích lũy objects vô hạn.
- [ ] Mapping không tạo file/network/DB side effect trước authorization.
- [ ] Tạo business command/entity bằng explicit field assignment.
- [ ] Actor và tenant lấy từ trusted authentication/authorization context.
- [ ] Field-level authorization được áp cho update APIs.
- [ ] SQL/NoSQL/XPath/OS/HTML/template/URL/path sinks được bảo vệ riêng.
- [ ] Nếu lưu raw XML, mọi re-parser downstream có policy tương đương.
- [ ] Rejected XML được audit qua reason codes, không log full payload/secret.
- [ ] SOAP/OXM framework parser và dependency parsers được inventory.
- [ ] Archive container có extraction path/size limits trước XML parse.
- [ ] Có unit tests cho root, namespace, missing, duplicate, unknown, xsi:type.
- [ ] Có test fixture DTD nhỏ bị reject và external resolver không được gọi.
- [ ] Có test known types và không khởi tạo subtype ngoài allowlist.
- [ ] Có integration tests xác minh no business side effect khi input bị reject.
- [ ] Có tenant isolation, authorization, transaction/rollback tests.
- [ ] Có limits/concurrency/backpressure và cleanup khi parser lỗi.
- [ ] Khi nâng JDK/.NET/Python/framework/XML library, regression vẫn PASS.
- [ ] Step 4 write/readback và QA chuyên môn Step 6 được phân biệt đúng quy trình.

## 21. Câu hỏi tự đánh giá

**Câu 1.** XML parsing và XML object mapping khác nhau thế nào?

**Trả lời:** Parsing đọc cú pháp XML thành nodes/events, còn object mapping ánh xạ cấu trúc đã parse vào các class/fields theo configuration. Sau đó business mapping mới quyết định thao tác với entity.

**Câu 2.** Vì sao cần input DTO riêng thay vì dùng domain entity?

**Trả lời:** Domain entity thường có fields nội bộ như role, tenantId, approved hoặc paymentStatus; bind trực tiếp có thể tạo mass assignment. Input DTO chỉ chứa fields client được phép chọn.

**Câu 3.** Nếu XML hợp lệ theo XSD, đã đủ quyền để tạo đơn hàng chưa?

**Trả lời:** Chưa. XSD kiểm tra shape/type, còn authentication/authorization và business policy quyết định quyền thao tác.

**Câu 4.** Vì sao DTD/XXE phải được bảo vệ trước object mapping?

**Trả lời:** XML parser có thể resolve resources hoặc expand entities trước khi mapper/validator đọc fields. Validation của DTO đến quá muộn để chặn hoạt động parser đó.

**Câu 5.** Tại sao tắt external entities chưa chắc ngăn internal Billion laughs?

**Trả lời:** Internal entity expansion nằm trong DTD của tài liệu, không cần tải tài nguyên ngoài. Khi không cần DTD, cấm DOCTYPE.

**Câu 6.** Có nên cho client đưa arbitrary Java class name trong xsi:type không?

**Trả lời:** Không. Chỉ cho subtype/aliases được định nghĩa trong contract. Nếu không cần polymorphism thì từ chối type hint.

**Câu 7.** Vì sao JAXB @XmlElement(required=true) không đủ cho strict validation?

**Trả lời:** Annotation không bảo đảm mọi thiếu/duplicate/unknown element đều bị từ chối trong mọi runtime. Dùng XSD hoặc structural validator được kiểm chứng.

**Câu 8.** XMLDecoder khác JAXB ở điểm quan trọng nào?

**Trả lời:** Java Beans XMLDecoder có semantics object operations/method invocation, không phù hợp cho untrusted business XML. JAXB có thể bind dữ liệu vào known DTO types theo contract, nhưng vẫn cần parser hardening và validation.

**Câu 9.** Vì sao một XML có hai quantity elements nên bị reject?

**Trả lời:** Mapper/validator có thể xử lý duplicate khác nhau và gây ambiguity. Cardinality policy cần rõ, thường maxOccurs=1.

**Câu 10.** Prefix a và b có cùng namespace URI nhưng khác tên prefix thì sao?

**Trả lời:** Chúng có cùng expanded element name nếu local name như nhau. Security policy nên so namespace URI + local name, không so prefix raw.

**Câu 11.** defusedxml giúp gì và chưa làm gì?

**Trả lời:** Nó giúp hạn chế DTD/entity/external references trong XML parser. Nó không thay authorization, XSD/business validation hay resource limits cho XML lớn.

**Câu 12.** Một XmlSerializer nhận DTO cố định đã tự reject unknown elements chưa?

**Trả lời:** Không nên giả định. Cần schema validation hoặc cơ chế strict handling và test thực tế.

**Câu 13.** Vì sao setter có side effects nguy hiểm trong XML binding?

**Trả lời:** Mapper có thể gọi setter khi object chưa qua validation/authorization, tạo tác động tới file/DB/network quá sớm. Input DTO nên thuần dữ liệu.

**Câu 14.** XML đã parse và lưu DB có trở thành trusted XML không?

**Trả lời:** Không tự động. Nếu được parse lại ở worker/library khác, trust boundary mới xuất hiện và parser/type policy phải được áp lại.

**Câu 15.** Input XML hợp lệ chứa callback URL có thể gây SSRF không?

**Trả lời:** Có thể, nếu downstream downloader dùng URL đó không kiểm soát. XML binding không phải SSRF defense; cần URL/scheme/host/IP allowlist và quyền truy cập phù hợp.

**Câu 16.** Vì sao cần kiểm tra resource quotas ngoài byte limit?

**Trả lời:** Một XML tương đối nhỏ vẫn có thể tạo nhiều nodes/object allocations, hoặc có internal entity amplification nếu DTD được bật. Cần node/depth/CPU/memory/time quotas.

**Câu 17.** Làm sao test parser DTD policy an toàn?

**Trả lời:** Dùng fixture DTD entity rất nhỏ và assert bị reject, không cần payload khổng lồ hoặc chạy OOM trên production.

**Câu 18.** Một test chỉ thấy HTTP 400 đủ chứng minh không có side effect không?

**Trả lời:** Chưa. Cần kiểm tra DB, messages, file writes và audit state, vì mapper có thể kích hoạt side effect trước khi trả lỗi.

**Câu 19.** Khi nào nên dùng XSD và khi nào mapping tường minh đủ?

**Trả lời:** Với contract lớn/phức tạp, XSD strict giúp kiểm soát root, namespace, cardinality và types. Với grammar rất nhỏ, mapping tường minh và structural validator đã kiểm thử có thể đủ; cả hai vẫn cần safe parser và authorization.

**Câu 20.** Nguyên tắc tổng quát để tránh XML deserialization injection?

**Trả lời:** Giữ XML là dữ liệu: parser an toàn, DTO/known types và schema allowlist, không arbitrary class/method execution, giới hạn resources, validate và authorize trước side effects, encode/parameterize ở mọi downstream sink.

## Kết luận

**XML object mapping là một bước chuyển đổi dữ liệu, không phải một quyền điều khiển object graph hay nghiệp vụ.** XML từ nguồn không tin cậy có thể chứa DTD/entity, namespaces, type hints, duplicate elements, unknown fields và giá trị làm sai lệch logic. Một số thư viện có khả năng phục hồi object hoặc gọi operations mạnh hơn mapping dữ liệu thuần, nên lựa chọn API và cấu hình có ý nghĩa bảo mật trực tiếp.

Một quy trình đáng tin cậy phải **giới hạn và parse XML bằng parser an toàn, dùng strict schema/structural validation, chỉ bind vào input DTO cố định, giới hạn subtypes và tài nguyên, rồi mới validate nghiệp vụ và authorization trước khi tạo side effects**. Không đưa raw XML vào Java XMLDecoder hoặc những cơ chế khôi phục arbitrary runtime types; không cho XML kiểm soát tenant, role, approval hay fields đặc quyền. Cuối cùng, luôn kiểm tra mọi sink sau mapping và kiểm thử đúng framework/worker/collector thực tế. Mục tiêu là để XML **chỉ cung cấp những giá trị dữ liệu mà contract cho phép**, không có khả năng lựa chọn class, vượt quyền hoặc thay đổi hành vi hệ thống ngoài ý định.









