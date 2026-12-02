# Schema validation: Xác thực cấu trúc XML mà không mở đường cho XXE

## 1. Tổng quan và mục tiêu

**Schema validation** trong XML là quá trình so sánh một tài liệu XML với **lược đồ (schema)** được định nghĩa trước, nhằm xác nhận phần tử, thuộc tính, namespace, thứ tự, kiểu dữ liệu và những ràng buộc cụ thể có phù hợp với **hợp đồng dữ liệu** hay không. Một XML document được gọi là *schema-valid* khi nó thỏa các quy tắc của lược đồ được sử dụng.

Trong bảo mật ứng dụng, schema validation giúp **giới hạn hình dạng dữ liệu đầu vào**: trường nào được xuất hiện, trường nào bắt buộc, có thể xuất hiện bao nhiêu lần, và các giá trị phải thuộc những kiểu hoặc miền nào. Tuy nhiên:

> **Schema-valid không đồng nghĩa với XML an toàn trước XXE, không chứng minh dữ liệu đáng tin, và không cấp quyền thực hiện hành động.**

Lỗ hổng **XML External Entity (XXE)** có thể xảy ra nếu XML parser hoặc những thành phần xử lý liên quan giải quyết external entities, đọc tài nguyên cục bộ hoặc mạng từ nội dung không tin cậy. Những hành động đó có thể xảy ra **trước hoặc trong quá trình** tạo tree và validate. Vì vậy, việc áp XSD sau một bước parse không an toàn **không thể hồi tố xóa tác động đã xảy ra**.

Bài thuộc chương **XML và XXE** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu các lỗi injection khi dữ liệu chưa tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; trọng tâm là phòng vệ đúng ngữ cảnh, tham số hóa, output encoding và kiểm thử. Với XML, ngữ cảnh quan trọng nhất là **parser/validator và resolver tài nguyên**, bên cạnh hợp đồng dữ liệu, authorization và giới hạn tài nguyên.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích schema validation làm được gì và **không** làm được gì đối với XXE.
2. Phân biệt **well-formed XML**, DTD validation, XSD validation, Relax NG và kiểm tra nghiệp vụ.
3. Xác định các trust boundary: **XML bytes → parser → resolver → schema validator → domain object → business action**.
4. Thiết kế XSD hẹp, có namespace rõ, kiểu dữ liệu, số lượng phần tử và ràng buộc giá trị.
5. Ngăn việc tài liệu XML tự chọn **schema hoặc external resource** ngoài chính sách server.
6. Cấu hình parser/validator an toàn theo môi trường; minh họa với **Python/lxml, Java/JAXP và .NET XmlReader**.
7. Kiểm thử DTD/external entity, schema imports/includes, parser limits, namespace, duplicate data và quyền truy cập.
8. Lập checklist review, vận hành và xử lý khi phát hiện XXE/schema bypass.

## 2. Well-formed, schema-valid, authorized: ba lớp khác nhau

Một tài liệu XML có thể **đúng cú pháp** nhưng **sai hợp đồng dữ liệu**; cũng có thể hợp lệ theo XSD nhưng yêu cầu thao tác mà actor không được phép thực hiện.

| Lớp | Câu hỏi kiểm tra | Ví dụ | Không đảm bảo |
| --- | --- | --- | --- |
| **Well-formed** | XML có đúng cú pháp, tag đóng/mở, quote và nesting không? | `<Order><Amount>10</Amount></Order>` | Không biết `Amount` có được phép hay không. |
| **Schema-valid** | Cấu trúc/kiểu/giới hạn có khớp XSD được chọn? | `Amount` phải là decimal lớn hơn 0. | Không biết actor có quyền tạo đơn hoặc tenant nào. |
| **Authorized/domain-valid** | Đối tượng, quan hệ và hành động có hợp lệ theo nghiệp vụ/quyền? | Account A chỉ tạo đơn trong tenant A. | Không thay yêu cầu parser ngăn XXE trước đó. |
| **Resource-safe** | Parser/validator có bị dùng để đọc file/network hoặc cạn CPU/RAM không? | Không resolve DTD/entity/schema URL từ input. | Không thay schema hoặc quyền nghiệp vụ. |

Ví dụ tài liệu đúng cú pháp nhưng sai loại dữ liệu:

~~~xml
<Order xmlns="urn:example:orders:v1">
  <OrderId>ORD-2026-001</OrderId>
  <Amount>not-a-number</Amount>
  <Currency>VND</Currency>
</Order>
~~~

Tài liệu này có thể **well-formed**, nhưng XSD yêu cầu `Amount` là decimal sẽ từ chối.

Ví dụ khác:

~~~xml
<Order xmlns="urn:example:orders:v1">
  <OrderId>ORD-2026-001</OrderId>
  <Amount>125.50</Amount>
  <Currency>VND</Currency>
</Order>
~~~

Tài liệu có thể hợp lệ theo XSD, nhưng nếu API nhận nó từ actor không có quyền tạo đơn, hoặc `OrderId` trùng với đơn thuộc tenant khác, **vẫn phải từ chối tại business/authorization layer**.

### 2.1. Schema validation không tự tạo tính toàn vẹn nguồn

XSD không phải chữ ký số, không xác minh nguồn gửi, không xác thực TLS và không kiểm tra ai đã tạo XML. Một tài liệu **do người gửi không đáng tin tạo** vẫn có thể là tài liệu **schema-valid**.

### 2.2. Validation không nên có side effect nghiệp vụ

Nên hoàn tất **parse an toàn → validate schema → map thành DTO → validate quyền/nghiệp vụ** trước khi ghi database, phát message hoặc gọi dịch vụ ngoài. Tránh vừa parse vừa cập nhật trạng thái để rồi chỉ sau đó mới phát hiện lỗi schema.

## 3. Các loại schema XML: DTD, XSD và Relax NG

XML có nhiều cơ chế mô tả và xác thực cấu trúc.

| Cơ chế | Đặc trưng | Cân nhắc bảo mật |
| --- | --- | --- |
| **DTD** | Quy tắc declaration element/attribute và entity; có thể khai báo trong hoặc ngoài XML. | **DTD liên quan trực tiếp tới entity handling**; nếu không cần, nên cấm DOCTYPE/DTD. |
| **XSD (XML Schema Definition)** | Ngôn ngữ schema bằng XML, hỗ trợ namespace, type, occurrence, facets, identity constraints. | Hữu ích để kiểm soát dữ liệu; **không tự vô hiệu external entities** hoặc external schema resolution. |
| **Relax NG** | Mô tả cấu trúc XML theo grammar; có XML hoặc compact syntax. | Cần vẫn cấu hình parser/resolver và giới hạn tài nguyên; validator không thay XXE defense. |
| **Schematron** | Kiểm tra các điều kiện/assertion trên XML, thường dựa XPath/XSLT trong quy trình triển khai. | Có thể có execution/resource capabilities tùy engine; cần cô lập, quản lý rules và không tin source tùy ý. |

Bài tập trung vào **XSD** vì nó thường được sử dụng trong các dịch vụ XML/SOAP và tích hợp dữ liệu doanh nghiệp. Nguyên tắc về resolver, quyền và dữ liệu chưa tin cậy cũng áp dụng khi dùng cơ chế validation khác.

### 3.1. DTD validation khác chính sách XXE

Một DTD có thể mô tả định dạng tài liệu, nhưng cũng có thể gắn với **entity declarations**. Việc dùng một **external DTD** hoặc bật entity expansion tùy parser có thể làm phát sinh truy cập filesystem/network. Nếu giao thức không bắt buộc DTD, phương án mạnh nhất thường là **từ chối DOCTYPE**.

Nếu một giao thức buộc phải hỗ trợ DTD, cần threat model và cách triển khai chuyên biệt: **chỉ DTD được đóng gói và phê duyệt, resolver allowlist, không tải tài nguyên không tin cậy, parser có giới hạn**. Không bật DTD cho mọi tài liệu chỉ để "schema validation hoạt động".

## 4. Luồng xử lý an toàn: parser đứng trước validator

Trong nhiều thư viện, XML cần được phân tích cú pháp thành một cấu trúc hoặc luồng sự kiện **trước khi schema validator có thể xác nhận nội dung**.

~~~mermaid
flowchart TD
    A["XML bytes từ HTTP / file / queue"] --> B["Giới hạn request bytes"]
    B --> C["XML parser với DTD/external resolution bị cấm"]
    C --> D{"Có DOCTYPE, parse error hoặc vượt quota?"}
    D -->|"Có"| R["Từ chối, ghi nhận lỗi an toàn"]
    D -->|"Không"| E["Schema validator dùng XSD đã được server phê duyệt"]
    E --> F{"Đúng cấu trúc và datatype?"}
    F -->|"Không"| R
    F -->|"Có"| G["Map sang domain DTO có kiểu"]
    G --> H["Business validation + actor/tenant authorization"]
    H --> I{"Đủ quyền và đúng nghiệp vụ?"}
    I -->|"Không"| R
    I -->|"Có"| J["Thực hiện thao tác có kiểm soát"]
~~~

**Điểm quan trọng:** Nếu parser đã truy cập file hoặc gọi URL trong bước C, validator ở bước E **không ngăn được side effect đã xảy ra**. Do đó, việc cấu hình an toàn phải bắt đầu **trước khi parse đầu vào chưa tin cậy**.

### 4.1. Các trust boundary cần kiểm tra

- **Network → XML bytes:** giới hạn kích thước, xác thực nguồn và loại nội dung theo hợp đồng.
- **XML bytes → parser:** không cho tài liệu bật DTD/external entities hoặc yêu cầu tài nguyên ngoài.
- **Parser → schema:** chỉ chọn schema đã được deploy và kiểm soát, không dùng URL từ XML làm nguồn tin cậy.
- **Schema → domain model:** chỉ map đúng phần tử/namespace/kiểu, không lấy object tùy ý.
- **Domain model → action:** kiểm tra quyền actor, tenant, số lượng và business invariants.
- **Errors/logs → người dùng:** không lộ nội dung file, network endpoint, stack trace hoặc dữ liệu nhạy cảm qua lỗi.

## 5. XXE: Vì sao schema validation không đủ?

Một XML document có thể khai báo **DTD** và external entity. Ví dụ minh họa an toàn về mặt ý định học thuật, sử dụng một **đường dẫn giả định trong môi trường lab**:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE Order [
  <!ENTITY labText SYSTEM "file:///tmp/xxe-lab.txt">
]>
<Order xmlns="urn:example:orders:v1">
  <OrderId>&labText;</OrderId>
  <Amount>10.00</Amount>
  <Currency>VND</Currency>
</Order>
~~~

Nếu một parser được cấu hình **giải quyết external entity**, nó có thể tìm cách đọc tệp `/tmp/xxe-lab.txt` trong quá trình phân tích. Tệp này chỉ là ví dụ về ranh giới đọc file, **không cần tồn tại hoặc được đọc trong bài thực hành**. Mã bảo vệ phải từ chối XML có DOCTYPE/external entity trước khi chúng có cơ hội được xử lý.

Các tác động XXE có thể gồm:

- **Local file disclosure** khi parser có quyền đọc file và có đường rò dữ liệu phù hợp.
- **Server-side request** tới tài nguyên mạng khi resolver hỗ trợ và mạng cho phép.
- **Resource exhaustion** do entity expansion hoặc các cấu trúc xử lý phức tạp.
- Các biến thể khác phụ thuộc thư viện, giao thức, parser, resolver, outbound network policy và cách app dùng kết quả.

Không phải mọi payload hoặc mọi parser đều thực hiện những hành vi đó; phân tích rủi ro cần xem **cấu hình và phiên bản thực tế**.

### 5.1. Vì sao XSD có thể từ chối output nhưng vẫn quá muộn?

Giả sử entity trên được mở rộng thành một string không khớp pattern `OrderId`. XSD sẽ từ chối document. Nhưng nếu việc đọc file đã xảy ra trong lúc parse, kết quả "XSD invalid" **không chứng minh không có tác động bảo mật**.

### 5.2. Có thể chỉ chặn từ khóa ENTITY bằng regex không?

Không nên. XML có grammar riêng, internal/external DTD subsets, entity references, encoding, namespaces và parser behavior. Regex tìm vài token không thay được **cấu hình parser** hoặc bộ parse đúng XML.

**Phòng vệ ưu tiên:** cấm DOCTYPE/DTD khi không cần; vô hiệu external entities và external resource resolution; sử dụng XSD server-controlled; đặt limits/isolations.

## 6. XSD cho một hợp đồng XML nhỏ, có namespace rõ

Giả sử API nhận thông tin một đơn hàng. Hợp đồng yêu cầu:

- Root element là `Order` trong namespace `urn:example:orders:v1`.
- `OrderId` bắt buộc, chỉ chứa chữ in hoa, số và dấu gạch nối, tối đa 40 ký tự.
- `Amount` là decimal lớn hơn 0 và không quá 1.000.000; không quá hai chữ số thập phân.
- `Currency` chỉ là `VND` hoặc `USD`.
- Thứ tự element cố định: `OrderId`, `Amount`, `Currency`.
- Không có element hoặc attribute tùy ý ngoài schema.

### 6.1. XML hợp lệ theo hợp đồng

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Order xmlns="urn:example:orders:v1">
  <OrderId>ORD-2026-001</OrderId>
  <Amount>125.50</Amount>
  <Currency>VND</Currency>
</Order>
~~~

### 6.2. XSD minh họa

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:orders:v1"
    xmlns:ord="urn:example:orders:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="OrderIdType">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
      <xs:maxLength value="40"/>
      <xs:pattern value="[A-Z0-9-]+"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="AmountType">
    <xs:restriction base="xs:decimal">
      <xs:minExclusive value="0"/>
      <xs:maxInclusive value="1000000"/>
      <xs:fractionDigits value="2"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="CurrencyType">
    <xs:restriction base="xs:string">
      <xs:enumeration value="VND"/>
      <xs:enumeration value="USD"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="Order">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="OrderId" type="ord:OrderIdType"/>
        <xs:element name="Amount" type="ord:AmountType"/>
        <xs:element name="Currency" type="ord:CurrencyType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

**Cách XSD này giới hạn dữ liệu:**

- `xs:sequence` yêu cầu các phần tử xuất hiện đúng thứ tự.
- Các element không có `minOccurs/maxOccurs` riêng mặc định là **bắt buộc, xuất hiện đúng một lần** theo XSD.
- `xs:decimal` cùng các facets kiểm tra miền và độ chính xác theo **decimal lexical/value space** của XSD.
- `xs:enumeration` từ chối loại tiền tệ không được định nghĩa.
- `targetNamespace`/`elementFormDefault` giúp yêu cầu đúng namespace cho các phần tử.
- Không có `xs:any` hay `xs:anyAttribute` nên tài liệu không thể tự thêm element/attribute tùy ý ở những vị trí này.

**Chú ý:** Ví dụ giới hạn nội dung bài học, không phải schema thanh toán production hoàn chỉnh. Tiền tệ thật có quy tắc đơn vị/thập phân, rounding, business limit và fraud controls riêng; không giải quyết chỉ bằng `fractionDigits`.

### 6.3. Vì sao dùng decimal thay vì float cho tiền?

Các kiểu floating-point nhị phân có thể tạo sai số biểu diễn và so sánh. Nếu nghiệp vụ làm việc với tiền, nên map giá trị hợp lệ từ XSD sang **decimal chính xác hoặc integer minor units** theo chính sách tiền tệ, không tự động chuyển sang floating-point rồi sử dụng để thanh toán.

## 7. Những điều XSD kiểm tra được và không được

| Nhu cầu | XSD có thể làm? | Giới hạn thực tế |
| --- | --- | --- |
| Root element và namespace | Có | Phải validate bằng schema server-side đúng namespace/version. |
| Số lượng và thứ tự phần tử | Có qua occurrence/`xs:sequence`/`choice` | Cấu trúc schema rộng hoặc wildcard có thể làm yếu contract. |
| Kiểu dữ liệu | Có: string, decimal, integer, date, boolean... | Mapping sang ngôn ngữ host cần thận trọng kiểu/precision/timezone. |
| Length/pattern/enum/range | Có qua facets | Regex XSD khác regex một số ngôn ngữ; hạn chế tài nguyên. |
| Uniqueness/key/keyref trong phạm vi schema hỗ trợ | Có (`xs:unique`/`xs:key`/`xs:keyref`) | Không thay unique constraint trong database hoặc tenant authorization. |
| Giá trị hợp lệ theo business rules phức tạp | Một phần, tùy XSD version/engine | Cần business validation riêng. |
| Người dùng có quyền tạo/sửa đơn | Không | Server authorization. |
| DTD/external entity không được resolve | **Không** | Cấu hình parser/resolver trước và trong validation. |
| Không tải XSD từ URL người dùng | **Không tự động** | Chọn schema local/pinned; chặn remote import/include. |
| Không bị DoS/XML bomb | **Không** | Giới hạn bytes, depth, node/attributes, CPU/RAM/time. |
| Chữ ký số/tính toàn vẹn nguồn | Không | Signature/TLS/authentication theo giao thức. |
| Output HTML/SQL an toàn | Không | Contextual encoding/binding ở sink tiếp theo. |

### 7.1. XSD hợp lệ không chứng minh "input sạch"

Có thể XML được phép chứa ghi chú có chuỗi `<script>` dưới dạng text. Nếu XSD cho `xs:string`, giá trị này có thể hợp lệ. Nếu ứng dụng về sau đưa nó vào `innerHTML`, vẫn có thể có **XSS**. XSD giới hạn cấu trúc XML, **không tự encode cho HTML, SQL, shell hay template engine**.

## 8. Schema phải do server chọn, không theo gợi ý từ XML

Một XML document có thể chứa gợi ý namespace/schema:

~~~xml
<Order
  xmlns="urn:example:orders:v1"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
  xsi:schemaLocation="
    urn:example:orders:v1 https://schemas.example.test/order-v1.xsd">
  <OrderId>ORD-2026-001</OrderId>
  <Amount>125.50</Amount>
  <Currency>VND</Currency>
</Order>
~~~

`xsi:schemaLocation` là **gợi ý vị trí schema**, không phải quyền cho phép client chỉ định bất kỳ URL mà server phải truy cập. Tùy thư viện/validator, nếu bật các cơ chế tự tìm schema hoặc process location hints, một document không tin cậy có thể kích hoạt việc tải schema ngoài.

**Thiết kế an toàn:**

1. Server xác định **API endpoint/version → schema ID** bằng cấu hình tin cậy.
2. Schema được deploy như **artifact local** hoặc catalog đã phê duyệt, quản lý version/hash.
3. Validator không tự lấy schema từ `xsi:schemaLocation`, `xsi:noNamespaceSchemaLocation` hoặc request-provided URL.
4. External imports/includes từ schema cũng bị từ chối hoặc resolve qua **catalog allowlist không dùng mạng tùy ý**.
5. XML đầu vào vẫn cần DTD/entity restrictions và resource limits.

### 8.1. Tránh cho user upload XSD để tự validate

Nếu endpoint cho caller gửi cả XML và XSD rồi backend validate tùy ý, XSD đã trở thành **đầu vào điều khiển grammar và có thể ảnh hưởng resolver/chi phí**. Đây không phải mô hình API dữ liệu thông thường.

Nếu sản phẩm thực sự là dịch vụ "validate bất kỳ XML/XSD" cho người dùng, cần coi cả schema là untrusted: chạy trong sandbox/worker quyền thấp, hạn chế imports/includes/network/file, quota, phân loại lỗi và không dùng để tự động quyết định dữ liệu đã đáng tin cho nghiệp vụ khác.

### 8.2. External include/import trong schema

Một XSD có thể tham chiếu lược đồ khác bằng `xs:include`, `xs:import` hoặc cơ chế tham chiếu phù hợp. Dù **schema gốc nằm local**, nếu resolver cho phép đi ra internet hoặc filesystem không kiểm soát, chuỗi phụ thuộc vẫn có thể đọc ngoài policy.

Với schema được quản lý trong source code, một phương án thực tế là **đóng gói tất cả dependencies và chỉ định catalog/allowlist** theo định danh versioned. Nếu không cần schema dependencies, **từ chối hoàn toàn external resolution**.

## 9. Namespace: xác nhận bằng URI chứ không đoán qua prefix

XML namespaces giúp phân biệt các phần tử trùng tên ở hệ thống khác nhau.

Hai tài liệu dưới đây có thể diễn tả cùng expanded name:

~~~xml
<Order xmlns="urn:example:orders:v1">
  <OrderId>ORD-2026-001</OrderId>
  <Amount>125.50</Amount>
  <Currency>VND</Currency>
</Order>
~~~

~~~xml
<o:Order xmlns:o="urn:example:orders:v1">
  <o:OrderId>ORD-2026-001</o:OrderId>
  <o:Amount>125.50</o:Amount>
  <o:Currency>VND</o:Currency>
</o:Order>
~~~

Prefix `o` chỉ là bí danh cục bộ. Việc xác thực đúng cần dựa trên **namespace URI + local name**, không yêu cầu literal prefix giống nhau.

### 9.1. Tránh chỉ so sánh localName

Nếu code đọc “element có local name `Order`” mà bỏ qua namespace, một element thuộc namespace khác có thể bị hiểu nhầm. Trong nhiều tình huống, XSD đúng target namespace có thể từ chối tài liệu ấy. Khi map XML sang DTO, phải **tiếp tục tôn trọng namespace và thứ tự đã validate**.

### 9.2. Namespace URI không phải URL cần tự tải

Một namespace URI có thể trông giống URL HTTP, nhưng nó thường là **định danh logic**, không phải chỉ dẫn để parser fetch trang đó. Không viết code "tải namespace URI để kiểm tra hợp lệ" nếu giao thức không yêu cầu; điều đó tạo thêm một server-side resource boundary.

## 10. Thiết kế schema hẹp, fail closed

Một số tính năng XSD tạo ra sự linh hoạt, nhưng cũng có thể làm giảm hiệu quả validation nếu không được giới hạn.

### 10.1. Tránh wildcard quá rộng

~~~xml
<!-- Rộng hơn nhiều so với hợp đồng element cố định. -->
<xs:any minOccurs="0" maxOccurs="unbounded"
        processContents="skip"/>
~~~

`xs:any` có thể cho phép một tập phần tử mở rộng; `processContents="skip"` có thể tránh validate nội dung của các phần tử wildcard, còn `lax` có thể chấp nhận nội dung khi không có schema phù hợp. Chúng hữu ích cho extension points được thiết kế cẩn thận, **không nên dùng làm mặc định** cho API nhạy cảm.

Nếu cần extension:

- Định nghĩa namespace hoặc element scope cho extension.
- Giới hạn độ lớn/số lượng.
- Chỉ xử lý những extension được phép trong code.
- Không coi việc XSD bỏ qua extension là lý do để backend thực thi nó.

### 10.2. minOccurs/maxOccurs cần theo nghiệp vụ

Một trường `Amount` chỉ nên xuất hiện đúng một lần. Nếu khai báo `maxOccurs="unbounded"` không chủ đích, caller có thể gửi nhiều phần tử và các layer đọc "first"/"last" khác nhau, tạo **parser differential hoặc business-logic ambiguity**.

XSD nên thể hiện đúng: không có lựa chọn mơ hồ, trường bắt buộc đúng một lần, danh sách có **giới hạn hữu hạn** theo business use case.

### 10.3. xs:anyType và attribute wildcard

`xs:anyType` hoặc `xs:anyAttribute` có thể giúp chấp nhận dữ liệu mở rộng, nhưng nếu backend sau đó tự diễn giải các trường thêm như config, query, command, template hoặc class name, **schema không còn đảm bảo contract hẹp**. Chỉ dùng chúng ở vị trí có nhu cầu thật và xử lý thêm bằng allowlist.

### 10.4. Pattern không thay kiểu và quota

XSD `xs:pattern` kiểm soát giá trị lexical theo ngôn ngữ pattern của XML Schema. Không nên giả định nó hoàn toàn giống JavaScript/PCRE regex. Regex phức tạp có thể tạo vấn đề hiệu năng tùy implementation; giới hạn kích thước đầu vào và review pattern, không dựa vào "regex đủ chặt" để giải quyết mọi hành vi.

### 10.5. Schema versioning

Với hệ thống tích hợp lâu dài, cần quy định:

- Version nào được hỗ trợ tại endpoint nào.
- Bản schema nào là source of truth và có hash/version rõ.
- Dữ liệu version cũ được migrate/validate bằng cơ chế nào.
- Có cho phép unknown elements/attributes hay không.
- Khi triển khai schema mới, có ảnh hưởng đến parser, resolver, authorization hay domain DTO không.

**Fail closed:** nếu không xác định được schema version đã được phê duyệt, từ chối thay vì tải XSD từ URL của người gửi hoặc dùng `anyType` cho qua.

## 11. Mapping XML sang domain object: validate xong chưa phải kết thúc

Một XML document có thể đúng XSD nhưng khi map sang object, ứng dụng vẫn cần:

1. Chọn các phần tử và thuộc tính đúng **expanded QName**.
2. Chuyển kiểu không mất độ chính xác.
3. Kiểm tra giá trị liên hệ với dữ liệu ngoài (foreign keys, account ownership).
4. Bảo đảm tài nguyên thuộc tenant/actor hiện tại.
5. Xử lý transaction/idempotency đúng.
6. Không đưa raw XML text vào interpreter khác như SQL, HTML, shell hoặc XPath.

### 11.1. Ví dụ Amount

`<Amount>125.50</Amount>` thỏa XSD `xs:decimal`. Trong Python, nên map sang `Decimal("125.50")` và xử lý quy tắc tiền tệ, không tự động dùng `float` nếu nghiệp vụ đòi hỏi độ chính xác.

### 11.2. Ví dụ OrderId

`OrderId` đúng pattern `[A-Z0-9-]+` chỉ có nghĩa string phù hợp lexical contract. Nó **không bảo đảm** ID chưa tồn tại, không thuộc tenant khác hoặc actor có quyền xem/sửa đơn đó. Quyền phải kiểm tra bằng ngữ cảnh xác thực và query đã giới hạn.

### 11.3. XML Schema keyref không thay database constraints

XSD `xs:key` và `xs:keyref` có thể kiểm tra một số ràng buộc danh tính trong phạm vi tài liệu XML. Nhưng chúng không kiểm tra trạng thái toàn hệ thống, race condition hoặc quyền; vẫn cần database constraints và business transactions.

## 12. Từ chối DOCTYPE trước khi tin kết quả parse

Nếu protocol không hỗ trợ DTD, chính sách phải là **không cho DOCTYPE**, không chỉ "đừng mở rộng một số external entities".

### 12.1. Tại sao không chỉ xem XML tree sau khi parse?

Sau khi parse, tree có thể không giữ nguyên mọi chi tiết parser đã xử lý; nếu external access đã xảy ra, kiểm tra sau là quá muộn. Vì vậy cần cấu hình parser **trước khi nhận XML bytes** để cấm external access hoặc DOCTYPE ở đúng API, rồi có thể thêm post-parse check **như defense in depth**.

### 12.2. "Không network" chưa đủ nếu còn file resolver

Một cờ như `no_network=True` ở một thư viện có thể chặn truy cập mạng nhưng **không mặc định chặn mọi file URI hoặc relative local path**. Nếu ứng dụng không có lý do đọc external resources, hãy dùng **resolver từ chối mọi external resolution**, đồng thời cấm DTD/entities.

### 12.3. Không cấm XML comment hay entity chuẩn một cách mù quáng

XML có các character entity tham chiếu được định nghĩa sẵn như `&amp;`, `&lt;`, `&quot;`. Chúng là phần của cú pháp XML bình thường, không đồng nghĩa external entity. Một parser an toàn có thể xử lý chúng mà **không cho phép DTD hay external entity resolution**.

Đừng dùng phép thay thế chuỗi hoặc cấm mọi ký tự `&`; hãy xử lý đúng grammar XML và chính sách parser.

## 13. Python/lxml: parse an toàn rồi validate XSD cố định

**lxml** sử dụng libxml2/libxslt, có parser, XSD validator và resolver. Những tính năng này hữu ích nhưng cũng phải được cấu hình rõ trước khi đọc XML chưa tin cậy. Ví dụ dưới minh họa một endpoint chỉ nhận **tài liệu XML nhỏ, không DTD và không external references**, đối chiếu với một **XSD local cố định**.

### 13.1. Xác định chính sách trước khi viết code

- XML input không quá một giới hạn bytes cụ thể, ví dụ **64 KiB** (con số minh họa, phải điều chỉnh theo nghiệp vụ).
- Không có DOCTYPE/DTD, không mở rộng external entities và không tải resources qua network/file resolver.
- Không bật những tùy chọn bỏ giới hạn như `huge_tree=True` hoặc chế độ sửa lỗi ngầm `recover=True`.
- XSD là artifact đã được deploy, **không nhận schema URL/path từ client**.
- Trong ví dụ, XSD **không được chứa import/include/redefine**; nếu sản phẩm có dependencies thật, phải thay bằng catalog allowlist đã được review.
- Sau schema validation, chỉ map fields đã định nghĩa và kiểm tra authorization.

### 13.2. Ví dụ triển khai

Đoạn code minh họa sử dụng file `/srv/app/schemas/order-v1.xsd` do deployment quản lý, chứa XSD ở phần 6. Đường dẫn là ví dụ về **trusted local artifact**, không phải đường dẫn lấy từ request.

~~~python
from pathlib import Path
from decimal import Decimal, InvalidOperation
from lxml import etree

MAX_XML_BYTES = 64 * 1024
MAX_XSD_BYTES = 128 * 1024

SCHEMA_FILE = Path("/srv/app/schemas/order-v1.xsd")
XML_NS = "urn:example:orders:v1"
XSD_NS = "http://www.w3.org/2001/XMLSchema"

class DenyExternal(etree.Resolver):
    def resolve(self, url, pubid, context):
        # Fail closed: không cho parser tải file hoặc URL
        # khi được yêu cầu resolve một external reference.
        raise ValueError("External XML resource is not allowed")

def restricted_parser():
    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
        recover=False,
    )
    parser.resolvers.add(DenyExternal())
    return parser

def compile_trusted_schema():
    schema_bytes = SCHEMA_FILE.read_bytes()
    if not (0 < len(schema_bytes) <= MAX_XSD_BYTES):
        raise ValueError("Invalid schema artifact size")

    root = etree.fromstring(schema_bytes, parser=restricted_parser())
    if root.getroottree().docinfo.doctype:
        raise ValueError("DTD not allowed in schema artifact")

    # Bài toán này chủ ý dùng schema standalone.
    external_schema_nodes = root.xpath(
        ".//xs:include | .//xs:import | .//xs:redefine",
        namespaces={"xs": XSD_NS},
    )
    if external_schema_nodes:
        raise ValueError("Schema dependencies are not allowed")

    # Nếu schema không hợp lệ, thất bại tại startup.
    return etree.XMLSchema(root)

TRUSTED_SCHEMA = compile_trusted_schema()

def parse_order(xml_bytes: bytes):
    if type(xml_bytes) is not bytes:
        raise TypeError("Expected XML bytes")
    if not (0 < len(xml_bytes) <= MAX_XML_BYTES):
        raise ValueError("XML request size out of range")

    root = etree.fromstring(xml_bytes, parser=restricted_parser())

    # Phòng vệ bổ sung. Parser đã hạn chế resolver trước khi parse;
    # kiểm tra DOCTYPE sau parse không thay thế cấu hình đó.
    if root.getroottree().docinfo.doctype:
        raise ValueError("DOCTYPE is forbidden")

    if not TRUSTED_SCHEMA.validate(root):
        raise ValueError("XML does not match the approved schema")

    # XSD đã quy định namespace và thứ tự các phần tử.
    ns = "{" + XML_NS + "}"
    if root.tag != ns + "Order":
        raise ValueError("Unexpected root")

    order_id = root.findtext(ns + "OrderId")
    amount_text = root.findtext(ns + "Amount")
    currency = root.findtext(ns + "Currency")

    if not isinstance(order_id, str) or amount_text is None:
        raise ValueError("Missing validated values")

    try:
        amount = Decimal(amount_text)
    except InvalidOperation as exc:
        raise ValueError("Invalid amount") from exc

    return {
        "order_id": order_id,
        "amount": amount,
        "currency": currency,
    }
~~~

### 13.3. Những điểm mạnh của ví dụ

1. **Không để input chọn XSD:** đường dẫn schema được ứng dụng cấu hình cố định.
2. **Schema compile ở startup:** không biên dịch lại cho mỗi request và không dùng một URL do client gửi.
3. **Resolver deny-all:** nếu parser cố resolve một tài nguyên ngoài, hành động được từ chối.
4. **Không yêu cầu DTD:** `load_dtd=False` và `resolve_entities=False` làm giảm bề mặt entity; kiểm tra DOCTYPE giúp từ chối đầu vào không thuộc giao thức.
5. **Không mở rộng limits:** `huge_tree=False` và request-byte cap giúp giảm một số trường hợp lạm dụng tài nguyên.
6. **Không recovery mơ hồ:** `recover=False` không chấp nhận XML bị hỏng rồi âm thầm tạo tree khác dự kiến.
7. **Đúng namespace:** chỉ trích xuất field từ `urn:example:orders:v1`.
8. **Decimal mapping:** không chuyển số tiền sang floating-point nhị phân.

### 13.4. Những giới hạn vẫn phải xử lý trong production

- API nhận request body cần áp **byte cap từ HTTP layer**, không chỉ sau khi đã nạp toàn bộ request vào RAM.
- Custom resolver, giới hạn parser và XXE controls phải được kiểm chứng trên **đúng lxml/libxml2 version**.
- Không coi `no_network=True` là deny-all cho mọi file; resolver ở ví dụ được bổ sung để từ chối mọi external resolution.
- Nếu schema trong dự án dùng import/include hợp lệ, cần thiết kế **catalog resolver cụ thể**, không đơn giản xóa kiểm tra và bật file/network tự do.
- `TRUSTED_SCHEMA.validate` dùng chung cần xét thread/concurrency behavior theo tài liệu/version thư viện thực tế.
- Giới hạn 64 KiB không tự đảm bảo CPU/memory luôn thấp với mọi cú pháp XML; có thể cần **worker timeouts, depth/node/attribute limits và process isolation**.
- Các exception từ parser/validator có thể chứa path, schema snippets hoặc system identifiers; **không trả raw error log cho client**.
- Ví dụ `parse_order` chỉ tạo DTO, không thực hiện database writes, authorization hoặc kiểm tra idempotency.

### 13.5. Tại sao không dùng XPath trên input trước validation?

Một anti-pattern:

~~~python
# KHÔNG NÊN: parse input bằng parser mặc định chưa được đánh giá,
# rồi tìm XPath trước khi áp schema/điều kiện bảo mật.
root = etree.fromstring(request_body)
order_id = root.xpath("//OrderId/text()")
~~~

Ngoài cấu hình parser có thể không phù hợp, một XPath dùng `//OrderId` bỏ qua namespace, phạm vi và cấu trúc hợp đồng. Nếu biểu thức XPath được nối từ input user thì còn có rủi ro **XPath injection** riêng.

Hướng tốt hơn là parse an toàn, validate schema server-side, rồi chọn element bằng **QName/namespace cố định**, không cho client chọn truy vấn XPath tùy ý.

## 14. Java/JAXP: secure parser và SchemaFactory phải cùng được cấu hình

Trong Java, **JAXP** cung cấp nhiều API XML: `DocumentBuilderFactory`, `SAXParserFactory`, `SchemaFactory`, `TransformerFactory`, `XMLInputFactory` và các thư viện khác. Cấu hình bảo vệ cần áp dụng **đúng factory/parser được dùng**, không suy rằng thay đổi một factory toàn hệ thống sẽ tự bảo vệ mọi luồng XML.

### 14.1. Ví dụ DOM parser có XSD và cấm DOCTYPE

~~~java
import java.io.ByteArrayInputStream;
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;
import org.xml.sax.helpers.DefaultHandler;

public final class ApprovedXmlParser {
    private static final int MAX_XML_BYTES = 65536;

    public static Document parseOrder(byte[] xmlBytes)
            throws Exception {
        if (xmlBytes == null || xmlBytes.length == 0 ||
                xmlBytes.length > MAX_XML_BYTES) {
            throw new IllegalArgumentException("Invalid XML size");
        }

        SchemaFactory schemaFactory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI
        );

        schemaFactory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );
        schemaFactory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        schemaFactory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        // Chỉ file XSD được deploy bởi server, không phải URL từ input.
        Schema schema = schemaFactory.newSchema(
            new File("/srv/app/schemas/order-v1.xsd")
        );

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setValidating(false);
        factory.setSchema(schema);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );

        // Tính năng này phụ thuộc XML parser implementation.
        // Nếu không hỗ trợ, khởi tạo phải fail closed.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );

        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setErrorHandler(new DefaultHandler() {
            @Override
            public void error(SAXParseException ex)
                    throws SAXException {
                throw ex;
            }

            @Override
            public void fatalError(SAXParseException ex)
                    throws SAXException {
                throw ex;
            }
        });

        return builder.parse(
            new ByteArrayInputStream(xmlBytes)
        );
    }
}
~~~

**Ý nghĩa và điều kiện:**

- `disallow-doctype-decl` hướng tới việc từ chối DOCTYPE tại parser. Đây là **feature URI phụ thuộc implementation**; nếu không hỗ trợ, không silently ignore rồi tiếp tục parse.
- `setExpandEntityReferences(false)` **không đủ một mình** để chống mọi XXE. Cần cấm DTD/external access thực sự.
- `ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` được đặt chuỗi rỗng nhằm chặn external resource protocols qua JAXP mechanisms áp dụng.
- `SchemaFactory` cũng phải khóa **external DTD/schema access**; nếu chỉ khóa parser nhưng để validator tự tải imports/includes, còn đường resource resolution khác.
- `FEATURE_SECURE_PROCESSING` là **một lớp hỗ trợ giới hạn processing**, không thay cấm DOCTYPE/external access.
- `setNamespaceAware(true)` cần thiết cho việc validate đúng XML Schema namespace.
- `builder.setErrorHandler(...)` ném exception khi validation error thay vì âm thầm chỉ log và cho qua.
- Một `Schema` được build từ **trusted file**; XSD dependencies vẫn cần được pin/kiểm soát. Nếu ứng dụng không cần includes, có thể kiểm tra artifact lúc build.
- Đường dẫn `/srv/app/...` là ví dụ triển khai; trên Windows/container khác cần dùng config đáng tin.

### 14.2. Không "nuốt" lỗi parser feature

Một anti-pattern là:

~~~java
// KHÔNG NÊN: nếu parser không hỗ trợ tính năng bảo vệ,
// code vẫn tiếp tục với cấu hình có thể không an toàn.
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
} catch (Exception ignored) {
    // Continue
}
~~~

Nếu feature ngăn DTD là bắt buộc của chính sách, **thất bại cấu hình phải khiến parser không được dùng**. Không báo "đã tắt XXE" khi API từ chối cấu hình.

### 14.3. Các JAXP API khác phải có policy tương ứng

| API Java | Trường hợp sử dụng | Điểm cần cấu hình |
| --- | --- | --- |
| `DocumentBuilderFactory` | DOM tree | DTD, external entities, schema, XInclude và secure processing. |
| `SAXParserFactory` | SAX events | DTD/entities và external features tại parser/XMLReader thực tế. |
| `XMLInputFactory` | StAX | `SUPPORT_DTD`, `IS_SUPPORTING_EXTERNAL_ENTITIES` và resolver tùy implementation. |
| `SchemaFactory` / `Validator` | XSD validation | Chặn external DTD/schema, resolver và schema dependencies. |
| `TransformerFactory` | XSLT/transform | Chặn external stylesheet/DTD, document loading và URI resolver theo use case. |
| `XPathFactory` / expression API | XPath queries | Variable binding, fixed expressions/allowlist và dữ liệu nguồn đã parse an toàn. |

**Không chép nguyên một vài feature URI sang tất cả factory mà không kiểm tra API contract.** Việc cấu hình đúng phụ thuộc JDK/JAXP provider và version. Hãy kiểm thử kết quả bằng **deny-all resolver, fixtures và quan sát external resource access**.

## 15. .NET XmlReader: DTD prohibition và schema set tin cậy

Trong .NET, có thể dùng `XmlReaderSettings` để cấu hình parsing, schema validation và giới hạn document. Hãy ưu tiên tạo `XmlReader` với settings rõ ràng thay vì dựa vào default của API khác.

### 15.1. Ví dụ C# với schema local cố định

~~~csharp
using System;
using System.IO;
using System.Xml;
using System.Xml.Schema;

public static class OrderXml
{
    public static void Validate(string xmlText)
    {
        if (xmlText == null || xmlText.Length > 65536)
            throw new ArgumentException("XML size out of range");

        // XSD do ứng dụng deploy; không lấy URL từ XML request.
        var schemas = new XmlSchemaSet
        {
            XmlResolver = null
        };
        schemas.Add(
            "urn:example:orders:v1",
            "/srv/app/schemas/order-v1.xsd"
        );
        schemas.Compile();

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            ValidationType = ValidationType.Schema,
            Schemas = schemas,
            MaxCharactersInDocument = 65536,
            MaxCharactersFromEntities = 0,
            ValidationFlags =
                XmlSchemaValidationFlags.ProcessIdentityConstraints
        };

        settings.ValidationEventHandler += (_, e) =>
        {
            throw e.Exception ??
                new XmlSchemaValidationException(e.Message);
        };

        using var input = new StringReader(xmlText);
        using var reader = XmlReader.Create(input, settings);

        // Đọc hết stream để mọi element đều được validate.
        while (reader.Read()) { }
    }
}
~~~

Đây là ví dụ hướng dẫn. Trong hệ thống thật, nên **giới hạn bytes ở lớp HTTP/request trước khi tạo string**, compile/cache schema khi khởi tạo ứng dụng, xử lý XML exceptions với log an toàn và kiểm chứng hành vi theo **đúng .NET runtime/version**.

### 15.2. Vì sao cần cả XmlResolver và DtdProcessing?

- `DtdProcessing.Prohibit` định nghĩa chính sách **không cho DTD**.
- `XmlResolver = null` hạn chế external resource resolution ở những đường xử lý tương ứng.
- `MaxCharactersInDocument` và `MaxCharactersFromEntities` hỗ trợ giới hạn tài nguyên.
- `ValidationType.Schema` áp validation theo schema được server cấp.
- `XmlSchemaSet.XmlResolver = null` hạn chế dependency resolution khi compile XSD.

Không chỉ bật `ValidationType.Schema` rồi bỏ mặc DTD/resolver defaults.

### 15.3. Không mặc định tin xsi:schemaLocation

Nếu muốn schema do server chọn, không bật các chế độ **process schema location hints** từ XML request. Với những workflow chuyên biệt có schemaLocation thật sự cần thiết, phải định nghĩa cơ chế mapping/catalog tin cậy, không tự tải mọi URL được gửi tới.

### 15.4. Validation lỗi phải fail closed

`ValidationEventHandler` không nên chỉ ghi log rồi cho phép request tiếp tục. Nếu hợp đồng yêu cầu XML hợp lệ, exception/validation decision phải **chặn business action**. Không nên trả raw stack trace hoặc đường dẫn file schema cho client.

## 16. Schema resource resolution: nơi cần policy độc lập

Một hệ thống có thể khóa external entities trong XML document nhưng lại cho validator **tải XSD external** do một thuộc tính hoặc schema dependency quyết định.

### 16.1. Các đường truy cập cần liệt kê

- `DOCTYPE SYSTEM/PUBLIC` và external DTD.
- External general/parameter entities nếu parser xử lý.
- `xsi:schemaLocation` và `xsi:noNamespaceSchemaLocation` nếu được bật.
- `xs:include` / `xs:import` / `xs:redefine` từ schema.
- XML catalog/URI resolver và fallback behavior.
- XInclude, XSLT `document()`/include/import và các processor được bật sau parsing.
- Các reference tới file/network từ thư viện chuyên biệt hoặc transform pipeline.

Không phải mọi mục trên là **XXE theo nghĩa hẹp**; nhưng tất cả đều có thể tạo **resource boundary** cần được xác định và kiểm soát.

### 16.2. Dùng catalog khi cần dependencies

Nếu XSD gồm nhiều file hợp lệ:

~~~text
orders-v1.xsd
  ├── common-types-v1.xsd
  └── currency-codes-v1.xsd
~~~

thì có thể triển khai **catalog/pinned resource resolver** map các identifiers đã được phê duyệt sang **file local trong bộ phát hành**. Cần:

1. Map **chính xác** những identifier được phép.
2. Không fallback sang network hoặc filesystem tùy ý.
3. Không nhận đường dẫn tuyệt đối, `../` hoặc symlink ngoài thư mục policy.
4. Đóng gói/kiểm tra hash hoặc chữ ký artifacts nếu quy trình yêu cầu.
5. Fail closed khi thiếu dependency hay schema mismatch.

**Đừng mở toàn bộ filesystem chỉ vì một XSD có include.** Việc dùng catalog làm giảm rủi ro mà vẫn giữ khả năng tái sử dụng schema hợp lệ.

### 16.3. URL trong XSD không phải tài liệu API được quyền truy cập

Các namespace URI hoặc schema location có thể trông giống domain của tổ chức, nhưng **hình thức URL không chứng minh quyền**. Chỉ sử dụng những resource do deployment/policy phê duyệt; không lấy URL từ document client và tự động fetch theo network của backend.

## 17. XML bombs và resource exhaustion dù schema đúng

Schema validation chủ yếu kiểm tra **hợp đồng cấu trúc**, không phải một bộ điều phối tài nguyên hoàn chỉnh.

### 17.1. Entity expansion

Nếu DTD/entity expansion được bật, những declarations lồng hoặc lặp có thể làm phình nội dung sau parse. Một XML document nhỏ về bytes có thể dẫn tới dùng nhiều CPU/RAM. **Cấm DTD khi không cần** là phòng vệ chính; limits của parser là lớp bổ sung.

### 17.2. XML không có DTD vẫn có thể gây áp lực

Các kiểu lạm dụng khác:

- Nesting quá sâu.
- Rất nhiều phần tử, thuộc tính hoặc namespace declarations.
- Text node/attribute value cực lớn.
- Lists hợp lệ theo schema nhưng vượt mức nghiệp vụ.
- XSD có expressions/patterns hoặc identity checks tốn tài nguyên.
- Schema dependencies/validation đồng thời làm tăng CPU/RAM.
- XML stream từ client kéo dài, không có timeout hoặc size limit.

### 17.3. Bộ giới hạn cần thiết

| Layer | Giới hạn gợi ý | Vì sao? |
| --- | --- | --- |
| HTTP gateway | Body size, content type, request timeout | Chặn đầu vào quá lớn ngay từ đầu. |
| XML parser | DTD disabled, no external resolver, depth/node/attribute constraints theo API | Tránh resource loading và cấu trúc lạm dụng. |
| Validator | Schema cố định, hạn chế dependencies và chi phí compile | Không cho client điều khiển grammar/URL. |
| Domain model | Max records, max strings/numbers, field counts | Không để một request tạo quá nhiều tác vụ. |
| Worker/process | CPU, memory, wall-clock, concurrency limits | Giảm DoS khi thư viện xử lý trường hợp bất thường. |
| Downstream | DB transactions, rate limit, quotas | Ngăn side effects ngoài yêu cầu. |

Các con số cụ thể phải theo workload/SLA và engine. **Không mặc định 64 KiB đủ cho mọi XML hay một timeout bên ngoài có thể hủy mọi parser đồng bộ trong cùng process**. Với đầu vào đối kháng phức tạp, cân nhắc worker tách tiến trình có thể dừng.

## 18. XInclude, XSLT và XPath là các parser/sink kế tiếp

Ngay cả khi XML đã được parse và XSD-validate an toàn, ứng dụng có thể thực hiện **bước xử lý mạnh hơn** sau đó.

### 18.1. XInclude

XInclude cho phép một tài liệu XML chỉ dẫn include tài nguyên khác ở một số processor. Một parser DOM cơ bản không nhất thiết xử lý XInclude tự động; tuy nhiên, nếu code gọi XInclude processor sau validation, **resource loading có thể xảy ra ở bước đó**.

Hướng an toàn: **không bật xử lý XInclude nếu nghiệp vụ không cần**; nếu cần, dùng catalog/resolver hẹp và quota riêng. Không nói "XSD valid nên include an toàn".

### 18.2. XSLT transformation

XSLT có thể hỗ trợ include/import stylesheet, truy cập tài liệu bên ngoài hoặc extension functions tùy processor/config. Nếu stylesheet hoặc XML source do user điều khiển, cần xem **XSLT engine như interpreter có quyền**, tách policy và giới hạn resource access. Đừng chỉ kiểm tra DTD trên parser mà bỏ qua resolver của transformer.

### 18.3. XPath injection

Sau khi XSD validation, một ứng dụng có thể lấy `OrderId` rồi nối vào XPath expression:

~~~python
# KHÔNG NÊN: data hợp lệ vẫn có thể trở thành cú pháp XPath
# nếu contract cho phép ký tự phù hợp với injection.
query = "//Order[Id='" + input_id + "']"
~~~

XSD chỉ giới hạn giá trị theo grammar đã đặt; nó **không biến mọi string thành fragment XPath an toàn**. Ưu tiên **XPath variable binding** hoặc expressions cố định với dữ liệu truyền riêng theo API.

### 18.4. HTML/SQL/shell output

Cũng tương tự, một field XML hợp lệ không được nối raw vào SQL, shell command hoặc HTML. Chọn **parameterized APIs, argv arrays, output encoding và safe DOM sinks** theo interpreter đích.

## 19. XML signatures và schema validation: hai bằng chứng khác nhau

Một số giao thức XML sử dụng XML Digital Signature, chữ ký SOAP hoặc tài liệu có metadata xác thực.

**Schema validation không thay signature verification**, và **signature đúng cũng không thay cấu hình parser an toàn**. Hơn nữa, những hệ thống xác minh chữ ký trên một node nhưng xử lý **node khác** có thể gặp **XML signature wrapping hoặc logic mismatch**.

Các nguyên tắc:

- Xác định chính xác element được ký và **đúng element được business logic sử dụng**.
- Tôn trọng namespace, ID attributes và reference targets.
- Không tự cho phép schema declarations hoặc transforms không đáng tin điều khiển resource resolution.
- Xác thực certificate/trust chain, signature algorithm và policy theo giao thức.
- Kiểm tra quyền nghiệp vụ **sau khi nhận diện identity và nội dung đã được xác thực**.

XML signatures là chủ đề riêng; ở đây mục đích là nhấn mạnh **XSD không xác nhận nguồn gửi, tính toàn vẹn hay quyền**.

## 20. Parser differential và canonicalization

Nếu một API đi qua gateway, WAF, XML parser A, validator B và business mapper C, các tầng có thể **hiểu XML khác nhau** nếu cấu hình không nhất quán.

### 20.1. Những sai khác phổ biến

- Một tầng xử lý namespace/prefix còn tầng khác chỉ đọc local name.
- Một tầng chọn element đầu, tầng khác chọn element cuối khi có duplicate field.
- Một tầng cho phép DTD/entity, tầng khác từ chối.
- Một tầng normalize whitespace/Unicode hoặc decimal khác tầng còn lại.
- Một tầng tự tải schemaLocation còn tầng khác sử dụng schema local.
- Một tầng chạy XInclude/XSLT sau validation, tạo thêm content ngoài tree đã kiểm tra.

**Thiết kế nhất quán:** parse một lần với **parser được cấu hình an toàn**, validate cùng semantic document, rồi map từ **đúng tree/stream đã được xác thực**. Tránh re-parse raw XML bằng một thư viện khác không cùng policy chỉ vì một bước downstream cần trích xuất field.

### 20.2. Canonicalization không phải XXE defense

XML canonicalization (C14N) dùng để chuẩn hóa một số biểu diễn XML, quan trọng trong chữ ký và so sánh. Nó **không vô hiệu external entities hoặc phân quyền**. Canonicalize sau một parse không an toàn vẫn có thể đã quá muộn; phải khóa resolver từ đầu.

### 20.3. Element và attribute order

Trong XML, **thứ tự của child elements** có thể quan trọng theo XSD `xs:sequence`; **thứ tự attribute** thường không mang cùng ý nghĩa nghiệp vụ. Không tự viết parser bằng regex theo vị trí tag/attribute. Đọc dữ liệu theo đúng cấu trúc và namespace của parser đã validate.

## 21. Tách lỗi cấu trúc khỏi lỗi quyền

Hệ thống thường trả HTTP 400 khi XML invalid và 403 khi actor không đủ quyền. Nhưng không nên để **thông báo lỗi** tiết lộ:

- Đường dẫn nội bộ của XSD, local DTD hoặc file.
- Nội dung external resource bị resolver tải.
- Stack trace có secrets hoặc thông tin hạ tầng.
- ID thuộc tenant khác hoặc sự tồn tại của dữ liệu không được phép tiết lộ.
- Toàn bộ XML request chứa PII, thông tin tài khoản hoặc credential.

### 21.1. Phân loại lỗi theo tầng

| Tình huống | Cách xử lý gợi ý |
| --- | --- |
| XML quá lớn hoặc body lỗi | Từ chối trước parser, log size và request ID. |
| DOCTYPE/DTD bị cấm | Từ chối theo policy XML. |
| Schema invalid | Trả mã lỗi cấu trúc rõ, không leak raw stack trace. |
| Unsupported schema version | Từ chối, không tự tải schema từ client. |
| Actor không đủ quyền | Từ chối theo authorization; không lộ record ngoài quyền. |
| Validator/resolver cố truy cập resource | Chặn truy cập và ghi security signal giới hạn thông tin. |
| Quá quota/timeout | Hủy hoặc cô lập job và thu dọn tài nguyên, hạn chế retry tự động. |

### 21.2. Không log raw XML mặc định

XML đầu vào có thể chứa PII/secrets hoặc file content nếu parser không an toàn. Audit nên lưu metadata như **request ID, schema ID/version, parser policy version, kết quả hợp lệ hay không, event type, size, tenant/actor đã được xác thực**; tránh ghi toàn bộ payload trong log thông thường.

## 22. Kiểm thử schema validation và XXE bằng ma trận

Kiểm thử nên chứng minh **hai thuộc tính độc lập**:

1. XML **không thể kích hoạt external resource resolution** hoặc vượt resource policy.
2. XML được chấp nhận **đúng hợp đồng XSD + quyền nghiệp vụ**.

### 22.1. Ma trận kiểm thử

| Ca thử | Input / điều kiện | Bất biến mong muốn |
| --- | --- | --- |
| Tài liệu hợp lệ | `OrderId`/`Amount`/`Currency` đúng XSD | Được parse và map sang DTO chính xác. |
| XML sai cú pháp | Tag không đóng/quote lỗi | Từ chối, không side effect. |
| Thiếu phần tử | Không có `Amount` | XSD từ chối. |
| Duplicate phần tử | Hai `Amount` | XSD từ chối khi schema chỉ cho một. |
| Sai thứ tự | `Currency` trước `Amount` | XSD `xs:sequence` từ chối. |
| Sai namespace | `Order` ở namespace khác | XSD từ chối; không fallback localName. |
| Prefix khác nhưng URI đúng | `o:Order` trong namespace hợp lệ | Chấp nhận nếu expanded QName giống nhau. |
| Sai kiểu số | `Amount=abc` | XSD từ chối. |
| Ngoài range | `Amount=0` hoặc quá giới hạn | XSD từ chối. |
| Sai enum | `Currency=ABC` | XSD từ chối. |
| Extra element | `AdminOverride` không thuộc schema | XSD từ chối. |
| Extra attribute | `role="admin"` khi schema không cho | XSD từ chối. |
| Internal DTD | Có `<!DOCTYPE ...>` | Từ chối theo policy, dù entities là internal. |
| External entity | DOCTYPE chứa external SYSTEM identifier | Resolver không truy cập file/network; input bị từ chối. |
| External DTD | DOCTYPE chỉ tới một địa chỉ lab giả | Không có outbound fetch. |
| `xsi:schemaLocation` không tin cậy | URL do client chọn | Validator không tải schema từ URL đó. |
| XSD import/include | Trusted schema artifact thử chứa dependency | Bị từ chối hoặc resolve qua catalog allowlist, không truy cập ngoài. |
| XInclude marker | XML chứa node/include syntax | Không xử lý include ngoài contract. |
| XSLT step | Pipeline có transformer | Resolver/stylesheet policy được kiểm tra độc lập. |
| Độ sâu lớn | XML lồng nhiều cấp | Bị parser/quota từ chối có kiểm soát. |
| Text dài | XML body/value vượt limit | Từ chối trước khi cạn RAM. |
| Entity expansion | XML có entity nesting trong fixture lab | Không mở rộng vì DTD bị cấm; đo không có external IO. |
| Giá trị tiền | Decimal hợp lệ như `125.50` | Mapping giữ precision, không chuyển float tùy ý. |
| Cross-tenant ID | XML hợp lệ dùng ID khác tenant | Business authorization từ chối. |
| Concurrent requests | Nhiều XML hợp lệ và không hợp lệ | Limits/concurrency và schema cache ổn định. |
| Log lỗi | Parser/schema trả exception | Không lộ path, file content hoặc PII. |

### 22.2. Unit test kiểm tra XSD với giá trị hợp lệ/không hợp lệ

Ví dụ dùng hàm `parse_order` ở phần 13 (test chỉ chạy khi deployment cung cấp trusted XSD đúng ví dụ).

~~~python
def build_order_xml(amount="125.50", currency="VND"):
    return (
        '<Order xmlns="urn:example:orders:v1">'
        '<OrderId>ORD-2026-001</OrderId>'
        f'<Amount>{amount}</Amount>'
        f'<Currency>{currency}</Currency>'
        '</Order>'
    ).encode("utf-8")

def test_valid_order():
    result = parse_order(build_order_xml())
    assert result["order_id"] == "ORD-2026-001"
    assert result["amount"] == Decimal("125.50")
    assert result["currency"] == "VND"

def test_invalid_amount():
    try:
        parse_order(build_order_xml(amount="not-a-number"))
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid amount accepted")

def test_invalid_currency():
    try:
        parse_order(build_order_xml(currency="INVALID"))
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid currency accepted")
~~~

Test này xác minh **schema behavior**, không đủ một mình chứng minh **XXE không tạo external IO**. Cần test parser/resolver ở môi trường cô lập.

### 22.3. Kiểm thử resolver không cần tải file thật

Một cách tốt là thay external resolver bằng **test double deny-all có khả năng đếm số lần resolve** và gửi XML có DOCTYPE/identifier giả định. Test cần khẳng định:

- Input bị từ chối theo policy.
- Parser không đọc file hoặc phát network request thực.
- Nếu test double ghi nhận một attempt resolve, không có thao tác nào đi qua boundary đó.
- Không có logs chứa nội dung resource.

Không cần cho parser đọc một secret thật hay truy cập internet để chứng minh rủi ro. Khi muốn test network blocking, dùng mock HTTP server trong mạng test tách biệt và cấu hình sandbox rõ, không dựa vào domain/tài nguyên bên ngoài.

### 22.4. Kiểm thử schema location không được tin

Một fixture XML có thể chứa `xsi:schemaLocation` chỉ đến một URL giả trong môi trường test. Kết quả mong muốn không nhất thiết là **từ chối mọi XML có thuộc tính này**: tùy contract, ứng dụng có thể bỏ qua hint. Bất biến quan trọng là **validator không fetch schema ngoài policy và vẫn sử dụng XSD local đã chọn**.

### 22.5. Kiểm thử parser khác nhau

Nếu service chạy nhiều môi trường như Java trên Linux và .NET trên Windows, phải xác minh **đúng runtime và XML library version** vì feature support/defaults có thể thay đổi. Test ma trận nên tái hiện cả schema validation, DTD rejection, resolver behavior, error handling và resource limits trên môi trường thực tế.

## 23. Quy trình code review của một API XML

Một reviewer có thể theo luồng:

~~~text
Request XML bytes
      |
      v
Byte/time limit + Content-Type policy
      |
      v
Parser explicitly configured:
  - no DOCTYPE/DTD
  - no external entity/resource resolver
  - depth/node/size/CPU constraints
      |
      v
Server-chosen pinned XSD:
  - no dynamic schemaLocation
  - no uncontrolled include/import
      |
      v
Schema validation (fail closed)
      |
      v
Typed DTO with namespace-aware fields
      |
      v
Business validation + tenant authorization
      |
      v
Controlled side effect + audit
~~~

### 23.1. Những câu hỏi bắt buộc

1. XML đến từ đâu? HTTP, SOAP, uploaded document, queue, database hay partner integration?
2. Parser dùng API/library/version nào? Default DTD/entities/resolver có an toàn **được kiểm chứng** không?
3. Có từ chối DOCTYPE khi không cần và khóa external resource resolution trước parse không?
4. Có XInclude/XSLT/XPath transform sau parse không? Mỗi bước có resolver riêng không?
5. Validator lấy schema từ đâu? Có xử lý `xsi:schemaLocation` từ document không?
6. XSD includes/imports có được pin và giới hạn file/network không?
7. XSD có đúng namespace, kiểu và occurrence limits, không dùng wildcard rộng tùy tiện?
8. Validation errors có thực sự **chặn business action** hay chỉ log?
9. Tài liệu XML có được parse lại bằng thư viện khác sau validation không?
10. Domain mapping có giữ precision/timezone và không bỏ namespace?
11. Server có xác minh actor/tenant/resource/action độc lập với XSD không?
12. Có request size, depth/node, CPU/RAM, timeout/concurrency limits không?
13. Có unit/integration tests chứng minh **không có external IO** không?
14. Error messages/audit có tránh log raw XML/secrets/schema paths không?
15. Khi update parser/libxml/JDK/.NET, test có được chạy lại không?

### 23.2. Không dùng "validate trước rồi parse" như một lời giải chung

Một số API hỗ trợ stream validation mà không xây DOM; một số API yêu cầu parse tree. Dù cách nào, **parser vẫn đang xử lý XML**. Không thể bỏ qua cấu hình DTD/entity/resolver chỉ vì API tên là `validate` và chạy trước mapper. Cần kiểm tra implementation cụ thể: nó có parse, resolve, include hay transform trong quá trình validation không?

## 24. Khi cần hỗ trợ XML extensions hợp lệ

Một API có thể cần thêm trường do đối tác cung cấp, hoặc hỗ trợ nhiều schema versions.

### 24.1. Không mở `xs:any processContents="skip"` để sửa lỗi tích hợp

Việc mở wildcard rộng có thể làm XML "đi qua" nhưng bỏ mất phần xác thực. Cách triển khai tốt hơn:

- Thêm một extension container có namespace được chỉ định rõ.
- Cấp schema và **capability riêng** cho extension.
- Giới hạn số lượng, độ sâu và size.
- Không để extension tự chọn class, hàm, URL hoặc business action.
- Viết parser/validator cho extension được phép, không dùng raw XML fragments như code.

### 24.2. Quản lý version qua endpoint hoặc message metadata đã kiểm tra

Ví dụ:

~~~text
POST /api/v1/orders/xml -> order-v1.xsd
POST /api/v2/orders/xml -> order-v2.xsd
~~~

Đây là ví dụ mapping **endpoint → local schema**. Trường version trong payload cũng có thể được hỗ trợ nếu contract quy định rõ và server map đến danh sách schema đã deploy; không bao giờ dùng version string để tạo arbitrary file path/URL không kiểm tra.

### 24.3. Deprecation và rollback

Khi ngừng hỗ trợ schema cũ, phải quản lý deadline và migration phù hợp. Nếu rollback version app, đừng vô tình khôi phục parser default từng bật DTD/external resolver. **Security parser policy** phải được coi là bất biến bảo mật trong lifecycle phát hành.

## 25. Defense in depth cho XML và schema validation

| Lớp | Kiểm soát | Vai trò |
| --- | --- | --- |
| **Protocol design** | Chỉ nhận XML khi thật sự cần, có version/content contract rõ | Giảm bề mặt parser không cần thiết. |
| **Parser configuration** | Cấm DTD/DOCTYPE, external entities và resource resolution | **Phòng vệ trực tiếp chống XXE**. |
| **Schema trust** | XSD local/pinned, không dùng schemaLocation từ client | Chặn việc nguồn ngoài chọn grammar/resource. |
| **Schema strictness** | Namespace, types, order, occurrence, ranges, enums | Kiểm soát đầu vào theo contract. |
| **Resource limits** | Body, depth, attributes, CPU/RAM, timeout/concurrency | Giảm DoS và tài nguyên bất thường. |
| **Domain mapping** | DTO hẹp, decimal/date handling đúng | Tránh các bug diễn giải giữa XML và code. |
| **Authorization** | Actor/tenant/resource/action | Ngăn thao tác trái quyền dù XML hợp lệ. |
| **Downstream injection prevention** | Parameterized SQL, XPath variables, safe DOM encoding | Giữ data ở vai trò data tại interpreter kế tiếp. |
| **Isolation** | Worker ít quyền, network/file ACLs | Giảm hậu quả nếu thư viện/resolver có lỗi. |
| **Audit/testing** | Test resolver, schema, error paths, side effects | Chứng minh policy và phát hiện regression. |

Nếu chỉ chọn một lớp như "XSD đã strict" nhưng parser vẫn tải external DTD, hệ thống còn rủi ro XXE. Nếu chỉ cấm DTD nhưng không validate các phần tử, hệ thống có thể gặp **type confusion, business-logic errors hoặc input ambiguity**.

## 26. Khi phát hiện XXE hoặc validation bypass

1. **Xác định entry point:** endpoint/file/queue nào nhận XML, parser và validator nào xử lý?
2. **Xác định external access:** DTD/entity, schemaLocation, include/import, XInclude/XSLT hoặc resolver nào có thể truy cập file/network?
3. **Đánh giá quyền process:** filesystem, credentials, internal services, network egress và nơi dữ liệu có thể bị rò.
4. **Khoanh vùng:** tạm hạn chế tính năng XML upload/import, chặn external resolver/egress hoặc disable feature nguy hiểm khi cần.
5. **Giữ evidence an toàn:** parser config, schema version, errors, resource access logs; không công khai XML chứa PII/secrets.
6. **Sửa root cause:** cấm DOCTYPE/DTD nếu không cần, resolver deny-all/catalog, schema local/pinned, giới hạn tài nguyên.
7. **Đối chiếu business logic:** các request từng được chấp nhận có vi phạm schema, tenant hoặc authorization không?
8. **Kiểm tra dependencies:** libxml, JAXP provider, .NET/XML processor và schema artifacts.
9. **Viết regression tests:** DTD/entity, schema hints, includes, invalid structure và resource exhaustion.
10. **Giám sát sau sửa:** không còn external IO, lỗi cấu trúc/phân quyền được xử lý nhất quán, không phát sinh retry storm.

Không kết luận tác động chỉ từ việc thấy một chuỗi `<!ENTITY` trong log. Cần kiểm chứng **parser đã xử lý ra sao, có resolve tài nguyên không, với quyền gì và có đường lộ dữ liệu không**.

## 27. Những ngộ nhận thường gặp

**“Dùng XSD là tự động chống XXE.”** Sai. XXE liên quan parser/resolver/DTD và có thể xảy ra trước khi schema validation từ chối XML.

**“XML không hợp XSD thì chắc chắn không có file nào bị đọc.”** Không. External entity có thể được resolve trong lúc parse trước khi validation báo lỗi.

**“Chỉ cần xóa chuỗi <!DOCTYPE bằng regex.”** Không đáng tin. Cần cấu hình parser theo grammar XML và từ chối DTD tại đúng API.

**“no_network nghĩa là không thể đọc file.”** Không mặc định. Kiểm tra semantics của parser và dùng resolver deny-all nếu không cần external resources.

**“disable entity expansion là đủ, còn DOCTYPE vẫn để mở.”** Không nên suy từ một cờ duy nhất. Nếu không cần DTD, cấm DOCTYPE và external access, kiểm chứng trên runtime thật.

**“SchemaLocation là URL từ cơ quan uy tín nên cứ tải.”** Một giá trị do document gửi là **hint chưa tin cậy**, không phải giấy phép cho backend truy cập mạng.

**“Schema local thì includes/imports chắc chắn chỉ local.”** Không đúng nếu resolver có thể tải dependencies ngoài allowlist. Quản lý chuỗi XSD dependencies.

**“Namespace URI là địa chỉ phải fetch để validate.”** Không. Namespace URI thường chỉ là identifier, không tự là chỉ thị network request.

**“Đúng tên tag là đủ, không cần namespace.”** Sai với dữ liệu namespace-aware. Phải kiểm tra expanded QName để tránh nhầm loại element.

**“XSD cho minOccurs=0/maxOccurs=unbounded cũng không sao.”** Có thể gây optional/multiple fields ngoài hợp đồng và tốn tài nguyên, cần constraints theo nghiệp vụ.

**“xs:any/processContents=skip giúp tương thích và luôn an toàn.”** Nó có thể cho qua nội dung chưa được validate. Nếu mở extension points, cần scope/policy riêng.

**“XML parser error chỉ là log, có thể tiếp tục lưu dữ liệu.”** Nếu schema là yêu cầu bắt buộc, lỗi phải fail closed trước side effects.

**“XSD strict làm sạch string để đưa vào HTML/SQL.”** Không. Một string hợp lệ theo XSD vẫn cần output encoding, parameter binding và đúng sink context.

**“Schema validation bảo đảm actor được phép sửa OrderId đó.”** Không. Authorization là ranh giới riêng, cần server kiểm tra tenant/resource/action.

**“Sử dụng XML signature thì không cần cấu hình XXE.”** Không. Signature verification và XXE defense là hai lớp khác nhau; còn cần bảo đảm node được xử lý chính là node đã xác thực.

**“Chỉ kiểm thử XML malformed là đủ.”** Không. Cần test external entity/resolver, schema location, namespace, duplicate fields, limits và side effects.

**“Bật secure processing của JAXP là đủ mọi XXE.”** Không. Cần cấu hình DTD/external access trên từng factory/validator và kiểm thử provider/version thực tế.

## 28. Checklist trước khi merge

1. **Source:** XML đến từ HTTP, upload, queue, database, SOAP hay đối tác nào?
2. **Necessity:** Giao thức có thực sự cần XML/DTD hay có thể dùng dữ liệu có schema đơn giản hơn?
3. **Size:** Có giới hạn request bytes sớm và quota cho depth/nodes/attributes?
4. **Parser:** Có cấu hình parser rõ, không phụ thuộc defaults thay đổi theo version?
5. **DTD:** Nếu không cần, có từ chối DOCTYPE/DTD?
6. **External resources:** Có chặn external entities, file/network resolver và fallback không?
7. **Schema choice:** XSD được chọn bởi server, không bị client quyết định qua URL/path?
8. **Schema location:** Validator có bỏ qua/kiểm soát `xsi:schemaLocation` và tương đương?
9. **Dependencies:** `xs:include/import/redefine` có pinned catalog hoặc deny-all?
10. **Namespace:** Có validate target namespace và map fields theo expanded QName?
11. **Cardinality:** Có max/minOccurs theo hợp đồng, không wildcard rộng ngoài mục đích?
12. **Types:** Có decimal, enum, range, length, pattern và date/time rules phù hợp?
13. **Version:** Có versioned schema và mapping endpoint → schema đã phê duyệt?
14. **Failure:** Parser/schema error có chặn thao tác và trả lỗi không lộ secrets?
15. **Typed DTO:** Có map từ tree đã validate, không re-parse bằng parser khác thiếu policy?
16. **Authorization:** Actor, tenant, record và action được kiểm tra độc lập XSD?
17. **Resource quotas:** Có CPU/RAM/time/concurrency limits và worker isolation khi cần?
18. **Downstream:** XPath, XSLT, XInclude, SQL, shell, HTML output có policy riêng?
19. **Logging:** Không log raw XML chứa PII/secrets hoặc nội dung resource ngoài?
20. **Tests:** Có schema-positive/negative, DOCTYPE, entity, schemaLocation, namespace, limits, tenant tests?
21. **Resolver tests:** Có chứng minh file/network access bị chặn, không chỉ "XML invalid"?
22. **Providers:** Parser/XSD validator features có được xác thực trên đúng version/runtime?
23. **Code review:** Có tránh cờ bảo vệ bị ignore khi không hỗ trợ, fail closed khi init lỗi?
24. **Operations:** Có audit schema/parser-policy versions và xử lý khi cập nhật dependency?

## 29. Câu hỏi tự đánh giá

**Câu 1.** Vì sao XML đúng XSD vẫn có thể gây XXE?

**Trả lời:** Vì schema validation kiểm tra contract của cấu trúc và giá trị, còn XXE liên quan **parser/resolver có thể xử lý external entity trước hoặc trong validation**. Cần khóa DTD/external resolution trước parse và dùng schema do server chọn.

**Câu 2.** Parser đọc file thông qua external entity rồi XSD báo OrderId sai pattern. Hệ thống đã được bảo vệ chưa?

**Trả lời:** Chưa. Validation báo lỗi không hồi tố hành động đọc file đã xảy ra. Phải ngăn external resolution ngay tại parser.

**Câu 3.** Có nên cho XML request trỏ trực tiếp tới XSD bằng `xsi:schemaLocation`?

**Trả lời:** Không mặc định. Đó là hint do nguồn chưa tin cậy gửi; server nên chọn XSD local/pinned theo endpoint/version và không fetch ngoài policy.

**Câu 4.** Nếu cấm network nhưng parser vẫn được mở `file:` resource, đã ngăn mọi XXE chưa?

**Trả lời:** Chưa. Cần kiểm tra library resolver semantics và chặn local file resolution cùng những external references không cần thiết.

**Câu 5.** Một tài liệu dùng prefix `o` thay vì default namespace, nhưng URI namespace giống nhau. Có nên từ chối chỉ vì prefix khác?

**Trả lời:** Không. XML namespace identity dựa trên URI và local name; prefix là bí danh cục bộ. XSD với target namespace phù hợp có thể chấp nhận cả hai.

**Câu 6.** `xs:any processContents="skip"` có ích gì và vì sao cần thận trọng?

**Trả lời:** Nó cho phép một số phần tử mở rộng mà không cần validate nội dung theo schema trong trường hợp phù hợp. Nếu mở quá rộng, có thể cho qua dữ liệu ngoài contract hoặc được backend diễn giải như hành động; cần scope và kiểm tra riêng.

**Câu 7.** Khi xử lý tiền, vì sao không nên map mọi `xs:decimal` thành `float`?

**Trả lời:** Vì floating-point nhị phân có thể không biểu diễn chính xác một số giá trị thập phân. Nên dùng decimal hoặc integer minor units theo domain rules, bên cạnh XSD validation.

**Câu 8.** DTD đã cấm, có cần kiểm tra XML lớn và lồng quá sâu không?

**Trả lời:** Có. Không dùng DTD vẫn có thể có cấu trúc sâu/rộng, text lớn và chi phí schema validation cao. Cần body limits, parser limits và resource quotas.

**Câu 9.** Tài liệu hợp lệ XSD chứa OrderId của tenant B, actor thuộc tenant A. Có được chấp nhận không?

**Trả lời:** Không nếu actor thiếu quyền. XSD chỉ kiểm tra lexical structure; backend phải xác minh actor/tenant/record/action trước thay đổi dữ liệu.

**Câu 10.** Một XSD local dùng `xs:include` tới URL bên ngoài. Chỉ chọn XSD local đã đủ chưa?

**Trả lời:** Chưa. Resolver của schema validator có thể tải dependencies ngoài policy. Cần đóng gói/catalog dependencies đã được phê duyệt hoặc từ chối includes/imports.

## 30. Ghi nhớ

**Schema validation với XSD là biện pháp quan trọng để bảo đảm XML đúng cấu trúc, namespace, kiểu dữ liệu và miền giá trị**, nhưng **không phải lớp chống XXE trực tiếp**. Không được dùng "đã schema-valid" làm bằng chứng parser chưa đọc file, chưa gọi mạng hoặc người gửi có quyền thực hiện thao tác.

**Chuỗi phòng vệ đúng là giới hạn input → cấu hình XML parser từ chối DTD/external entities/resources → validate bằng XSD local đã được server phê duyệt → map sang DTO có kiểu → kiểm tra nghiệp vụ và authorization → thực hiện hành động có giới hạn.** Giám sát schema dependencies, XInclude/XSLT/XPath processing, quota CPU/RAM, errors và side effects; kiểm thử **không có external resource access**, chứ không chỉ test XML hợp lệ/không hợp lệ. Cốt lõi của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** là **không cho nguồn dữ liệu có độ tin cậy thấp tự quyết định cú pháp, tài nguyên hoặc quyền của interpreter**.
