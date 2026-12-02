# XML input validation — xác thực XML trước khi dùng XPath và XQuery

> **Chương:** XPath và XQuery  
> **Bài học:** XML input validation  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **XML well-formed**, **XML Schema validation** và **validation nghiệp vụ**; hiểu vì sao mỗi lớp giải quyết vấn đề khác nhau.
2. Xác định các ranh giới tin cậy khi ứng dụng nhận XML rồi đưa dữ liệu vào **XPath, XQuery, database, template hoặc dịch vụ khác**.
3. Cấu hình XML parser để hạn chế **XXE, external DTD, entity expansion, XInclude** và lạm dụng tài nguyên theo đặc điểm thư viện.
4. Dùng **XSD được ứng dụng tin cậy** để giới hạn tên phần tử, kiểu dữ liệu, thuộc tính, thứ tự và số lần xuất hiện; kiểm tra thêm quyền và ý nghĩa nghiệp vụ.
5. Phòng **XPath/XQuery injection** bằng truy vấn cố định, **variable binding** và allowlist cho tên path hoặc biểu thức động.
6. Viết unit test, integration test và ma trận kiểm thử cho XML malformed, DTD, namespace, nested document, dữ liệu lặp, Unicode và truy vấn ngoài quyền.

## 1. XML input validation là gì?

**XML input validation** là quá trình kiểm tra tài liệu XML đầu vào trước khi chấp nhận và dùng nó trong ứng dụng. Một XML được phép đi qua hệ thống cần đáp ứng đồng thời nhiều điều kiện:

- **Giới hạn đầu vào:** nguồn dữ liệu, kích thước, encoding, thời gian và tài nguyên phân tích.
- **Cú pháp XML hợp lệ:** có một phần tử gốc, thẻ đóng đúng, attribute được đặt đúng cú pháp, entity reference hợp lệ theo parser.
- **Cấu trúc theo hợp đồng:** các phần tử, namespace, thuộc tính, thứ tự, cardinality và kiểu dữ liệu phù hợp với schema đã phê duyệt.
- **Ngữ nghĩa nghiệp vụ:** giá trị có ý nghĩa và người gọi được phép sử dụng chúng.
- **An toàn tại sink:** khi đưa dữ liệu đã parse vào XPath, XQuery, SQL, HTML hoặc lệnh hệ thống, phải tiếp tục giữ dữ liệu tách khỏi cú pháp điều khiển.

XML đặc biệt vì tài liệu **vừa chứa dữ liệu vừa có một ngôn ngữ markup**: tag, namespace, entity, processing instruction và có thể cả tham chiếu tài nguyên ngoài. Sau khi XML parser tạo cây node, một **XPath/XQuery processor** lại diễn giải ngôn ngữ truy vấn khác. Xác thực XML giúp thu hẹp dữ liệu đầu vào, nhưng **không tự bảo vệ truy vấn XPath/XQuery nếu ứng dụng nối chuỗi không an toàn**.

Ví dụ XML đúng mục đích nghiệp vụ:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<lookupRequest xmlns="urn:example:lookup:v1">
  <email>alice@example.test</email>
  <pageSize>20</pageSize>
</lookupRequest>
```

Một endpoint tra cứu có thể cho phép email và số lượng kết quả, nhưng **không** cho client tự gửi biểu thức XPath, tên tài liệu XML phía server hoặc quyền xem dữ liệu của tenant khác.

## 2. Phân biệt dữ liệu XML, XPath và XQuery

| Thành phần | Ai diễn giải? | Ví dụ | Rủi ro nếu nguồn không tin cậy điều khiển cú pháp |
| --- | --- | --- | --- |
| XML document | XML parser | `<email>...</email>` | XXE, entity expansion, sai cấu trúc, xử lý tài nguyên ngoài |
| XML Schema (XSD) | Schema validator | `xs:sequence`, `xs:maxLength` | Schema không tin cậy, import/include ngoài dự kiến, validation sai hợp đồng |
| XPath | XPath processor | `/users/user[email = $target]` | Thay điều kiện tìm kiếm, chọn node nhạy cảm nếu ghép biểu thức |
| XQuery | XQuery processor | `for $u in ... return ...` | Thay nguồn tài liệu, predicate, phép biến đổi hoặc gọi hàm mạnh |
| XSLT | XSLT processor | Template biến đổi XML | Truy cập tài liệu bên ngoài hoặc thực thi tính năng vượt phạm vi, tùy engine |
| HTML/SQL/JSON tiếp theo | Parser hoặc renderer riêng | Giá trị trích từ XML được đem dùng | XSS, SQL injection, lộ dữ liệu nếu dùng sai context |

**Ví dụ:** Một XML hợp lệ chứa `<email>' or '1'='1</email>` có thể hoàn toàn **đúng kiểu chuỗi**. Nguy cơ XPath injection chỉ xảy ra nếu code nối chuỗi này thành:

```python
# KHÔNG AN TOÀN: giá trị XML bị gắn vào cú pháp XPath.
expression = "/users/user[email='" + email_from_xml + "']"
nodes = trusted_document.xpath(expression)
```

Do đó phải có **hai lớp bảo vệ**: tài liệu XML phù hợp hợp đồng và giá trị email được đưa vào XPath bằng **variable binding**, không phải ghép chuỗi.

## 3. Luồng dữ liệu và các ranh giới tin cậy

```mermaid
flowchart TD
    A[HTTP body / file / queue / đối tác] --> B[Giới hạn bytes, MIME, encoding]
    B --> C[XML parser cấu hình an toàn]
    C --> D{DTD / external entity / policy?}
    D -->|Vi phạm| X[Từ chối theo hợp đồng]
    D -->|Đạt| E[XSD validation từ schema tin cậy]
    E --> F{Cấu trúc và kiểu hợp lệ?}
    F -->|Không| X
    F -->|Có| G[Validation nghiệp vụ và authorization]
    G --> H[Trích giá trị đã xác định kiểu]
    H --> I[XPath/XQuery cố định + variable binding]
    I --> J[Giới hạn kết quả và output encoding theo sink]
```

Một yêu cầu XML có thể không tin cậy ngay cả khi đến từ:

- API gateway, đối tác bên ngoài hoặc hệ thống nội bộ khác.
- File XML tải lên hoặc nội dung ZIP được giải nén.
- Tài liệu đã lưu trước đó trong database, cache hoặc object storage.
- Message queue, webhook, task chạy nền hoặc công cụ AI.
- XML được sinh tự động từ JSON hoặc một dịch vụ trung gian.

**Nguồn nội bộ không có nghĩa là nội dung đã được phép điều khiển parser và query.** Việc dữ liệu đi qua database hoặc queue không nâng cấp nó thành cú pháp đáng tin.

## 4. Các mức validation không được đánh đồng

| Mức | Câu hỏi | Có thể kiểm tra | Không thay thế |
| --- | --- | --- | --- |
| Transport validation | Input có đúng kiểu, size và nguồn được phép? | Content type, body limit, rate limit | Cấu trúc XML hay quyền dữ liệu |
| Secure parsing | Parser có bị lôi kéo tải tài nguyên ngoài? | DTD, entity, external URI, resource limits | XSD hay XPath binding |
| Well-formedness | XML có đúng cú pháp? | Thẻ, thuộc tính, mã hóa, root | Schema nghiệp vụ |
| XSD validation | XML có đúng hợp đồng cấu trúc? | Namespace, type, cardinality, range | Authorization |
| Business validation | Giá trị có được phép theo nghiệp vụ? | Email, ngày, mã đối tượng, consistency | SQL/XPath injection tại sink |
| Authorization | Caller được xem/sửa gì? | Tenant, object/field permissions | XML parser security |
| Sink-safe API | Dữ liệu có bị biến thành cú pháp thực thi? | XPath variables, XQuery external variables | XXE hoặc DoS ở parser |

**Well-formed XML không đồng nghĩa valid XML. Valid XML không đồng nghĩa authorized XML.** Tương tự, một tài liệu đạt XSD vẫn có thể chứa chuỗi gây vấn đề nếu ứng dụng đưa chuỗi đó trực tiếp vào query text.

## 5. Well-formed XML: bước đầu tiên, chưa đủ để an toàn

Ví dụ không well-formed:

```xml
<lookupRequest>
  <email>alice@example.test</lookupRequest>
```

XML parser phải từ chối vì thẻ không cân bằng. Ví dụ well-formed nhưng **sai hợp đồng**:

```xml
<lookupRequest xmlns="urn:example:lookup:v1">
  <email>alice@example.test</email>
  <email>bob@example.test</email>
  <admin>true</admin>
</lookupRequest>
```

XML này đúng cú pháp, nhưng có hai email và trường `admin` không được cho phép. Nếu service lấy email đầu tiên, middleware lấy email cuối, sự không thống nhất có thể dẫn đến **confused deputy** hoặc lỗi quyền.

Các tình huống cần xác định trong hợp đồng:

1. **Root element** chính xác là gì và thuộc namespace nào?
2. Một trường được xuất hiện **0, 1 hay nhiều lần**?
3. Có chấp nhận **attribute**, text xen giữa element hoặc mixed content không?
4. XML comment, processing instruction, CDATA có vai trò nghiệp vụ nào?
5. Có cho phép **namespace khác**, extension element hoặc `xsi:nil` không?
6. Field trống, whitespace, ký tự điều khiển và Unicode được xử lý thế nào?
7. Khi parser trả các node hợp lệ, ứng dụng sẽ lấy đúng **một node** hay âm thầm chọn tùy ý?

Đừng dùng regex tự viết làm XML parser. XML có namespace, escape, entity và cấu trúc lồng nhau khiến việc kiểm tra bằng chuỗi dễ sai.

## 6. XSD: định nghĩa hợp đồng cấu trúc XML

**XML Schema Definition (XSD)** có thể mô tả cấu trúc tài liệu mà ứng dụng chấp nhận. Ví dụ dưới đây cho phép **một email bắt buộc** và **một pageSize tùy chọn** từ 1 đến 100, trong namespace do ứng dụng định nghĩa.

### 6.1. Schema XSD minh họa

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:lookup:v1"
           xmlns:app="urn:example:lookup:v1"
           elementFormDefault="qualified">

  <xs:simpleType name="EmailText">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
      <xs:maxLength value="254"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="PageSize">
    <xs:restriction base="xs:positiveInteger">
      <xs:maxInclusive value="100"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="lookupRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="email" type="app:EmailText"/>
        <xs:element name="pageSize" type="app:PageSize"
                    minOccurs="0" maxOccurs="1"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

Điều này giúp phát hiện:

- Root hoặc namespace không đúng.
- Thiếu email, email lặp hoặc pageSize lặp.
- Phần tử ngoài hợp đồng như `role`, `isAdmin`, `xpath`.
- PageSize không phải số nguyên dương hoặc vượt 100.
- Email vượt giới hạn độ dài được định nghĩa.

**Giới hạn:** `EmailText` ở đây chỉ là **chuỗi có giới hạn độ dài**, chưa phải một bộ xác thực địa chỉ email đầy đủ. Kiểm tra chính sách email, quyền tra cứu và giới hạn kết quả vẫn là trách nhiệm application.

### 6.2. XSD strict hay extensible?

Đối với API có bề mặt bảo mật cao, nên bắt đầu bằng một **schema đóng**: không mở `xs:any` hoặc `xs:anyAttribute` chỉ để "linh hoạt". Nếu phải hỗ trợ extension, xác định namespace được phép, cách parse, quyền và độ sâu mở rộng.

XSD có thể cho các trường tùy chọn, lựa chọn `xs:choice`, điều kiện về số lượng, độ dài, kiểu ngày giờ hoặc enumeration. Nhưng mỗi khả năng được thêm vào là một phần hợp đồng cần review. Đừng để client tự thêm namespace hoặc trường điều khiển như `tenantId` nếu server phải lấy nó từ principal.

## 7. Parser hardening: chống XXE và external DTD

**XML External Entity (XXE)** là nhóm rủi ro khi XML parser được phép xử lý entity hoặc tham chiếu bên ngoài do dữ liệu không tin cậy chỉ định. Tùy parser và cấu hình, thao tác có thể dẫn tới truy cập file nội bộ, request mạng không mong muốn hoặc làm lộ dữ liệu qua các luồng thứ cấp.

Ví dụ XML cần được dùng như **test case để từ chối** trong API không cần DTD:

```xml
<?xml version="1.0"?>
<!DOCTYPE lookupRequest [
  <!ENTITY note SYSTEM "file:///var/example/should-not-read">
]>
<lookupRequest xmlns="urn:example:lookup:v1">
  <email>&note;</email>
</lookupRequest>
```

Đường dẫn chỉ minh họa nguy cơ; không cần dùng tệp thật để kiểm chứng. Với API không cần DTD, **chính sách tốt là từ chối DOCTYPE** và tắt những khả năng external entity/DTD trong parser.

### Cấu hình quan trọng

- Không dùng DTD từ request nếu nghiệp vụ không yêu cầu.
- Không cho parser tải **external entities** hoặc **external DTD**.
- Tắt truy cập mạng ở parser, nhưng **đừng coi `no_network` một mình đủ để chặn đọc file local**.
- Không tự kích hoạt **XInclude**, xử lý stylesheet hay resolver ngoài khi không cần.
- Tránh chế độ parser nới lỏng giới hạn tài nguyên, chẳng hạn các tùy chọn tương đương `huge_tree`.
- Đặt giới hạn bytes, cấu trúc, thời gian và nguồn ngoài ở **trước và trong** parsing khi thư viện hỗ trợ.
- Nếu thư viện không hỗ trợ một cấu hình bảo vệ cần thiết, **fail closed** hoặc chọn parser khác; không âm thầm bỏ qua.

### XXE và XPath injection là hai lỗ hổng khác nhau

- **XXE** xảy ra ở bước **XML parsing / resource resolution**.
- **XPath injection** xảy ra khi code xây dựng **biểu thức truy vấn** không an toàn từ dữ liệu.
- **Schema validation** giúp giới hạn cấu trúc, nhưng không thay cho cấu hình parser chống XXE hoặc XPath variable binding.

Một endpoint có thể khắc phục XPath injection và vẫn còn XXE nếu parser vẫn tải entity bên ngoài.

## 8. Python lxml: cấu hình parser và kiểm tra XML đầu vào

Ví dụ sử dụng `lxml.etree`. API nhận bytes và một **schema XSD do ứng dụng quản lý**, không lấy XSD từ client.

```python
from lxml import etree

MAX_XML_BYTES = 32 * 1024
NS = "urn:example:lookup:v1"

class InvalidXmlInput(ValueError):
    pass

def parse_lookup_request(raw: bytes, trusted_schema: etree.XMLSchema):
    if not isinstance(raw, bytes) or not (1 <= len(raw) <= MAX_XML_BYTES):
        raise InvalidXmlInput("XML không hợp lệ")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
    )

    try:
        root = etree.fromstring(raw, parser=parser)
    except etree.XMLSyntaxError:
        raise InvalidXmlInput("XML không hợp lệ") from None

    # Parser không được yêu cầu diễn giải DTD;
    # ở endpoint này, sự hiện diện của DOCTYPE cũng bị cấm.
    if root.getroottree().docinfo.doctype:
        raise InvalidXmlInput("DOCTYPE không được hỗ trợ")

    if root.tag != f"{{{NS}}}lookupRequest":
        raise InvalidXmlInput("Root XML không hợp lệ")

    if not trusted_schema.validate(root):
        # Không trả nguyên error_log của XSD cho caller.
        raise InvalidXmlInput("Cấu trúc XML không hợp lệ")

    email = root.findtext(f"{{{NS}}}email")
    page_size_text = root.findtext(f"{{{NS}}}pageSize")

    if email is None or not email or email != email.strip():
        raise InvalidXmlInput("email không hợp lệ")

    page_size = 20 if page_size_text is None else int(page_size_text)

    # Kiểm tra nghiệp vụ bổ sung (ví dụ chính sách email)
    # và authorization được thực hiện ở service layer.
    return {"email": email, "pageSize": page_size}
```

**Giải thích:**

1. **Kích thước** được kiểm tra trước `fromstring` để giới hạn lượng dữ liệu đầu vào.
2. Parser không chủ động mở external DTD, resolve entities hay mạng theo cấu hình.
3. Chế độ `huge_tree=False` giữ các giới hạn bảo vệ mặc định của thư viện thay vì vô hiệu hóa chúng.
4. API từ chối **DOCTYPE** theo hợp đồng, kể cả nếu parser chưa resolve entity.
5. **XSD tin cậy** xác nhận cấu trúc, kiểu và số lần xuất hiện; không tin tên element hoặc attribute do client thêm.
6. Giá trị trả về chỉ gồm **các trường đã định nghĩa**, không đưa nguyên XML tree vào query.

Đây là ví dụ ở tầng hàm xử lý input. Một endpoint production còn cần giới hạn request body ở web server/gateway, timeout, rate limit, kiểm tra identity, quota và giám sát bộ nhớ. Việc từ chối DOCTYPE **sau khi parser đã đọc XML** không thay thế giới hạn bytes và cấu hình chống expansion từ đầu.

### XSD phải được tạo từ nguồn đáng tin cậy

```python
# TRUSTED_XSD_BYTES là nội dung XSD triển khai cùng ứng dụng,
# không phải schema được client gửi trong request.
schema_parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
)
schema_doc = etree.fromstring(TRUSTED_XSD_BYTES, parser=schema_parser)
schema = etree.XMLSchema(schema_doc)
```

Trong hệ thống thực, phải kiểm soát các `xs:include`/`xs:import` hoặc resolver khi biên dịch XSD. Một schema lấy từ client hoặc một vị trí không được quản lý có thể tham chiếu tài nguyên ngoài và thay đổi hoàn toàn hợp đồng kiểm tra.

**Không log nguyên `schema.error_log` hoặc XML body mặc định.** Chẩn đoán schema có thể chứa giá trị input, đường dẫn file hoặc thông tin nội bộ.

## 9. Java JAXP: cấu hình DocumentBuilderFactory an toàn

Với Java, chọn cấu hình theo parser API thực tế. Ví dụ dưới đây sử dụng JAXP DOM (`DocumentBuilderFactory`) và từ chối DTD:

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public final class SecureXmlParser {
    private static final int MAX_XML_BYTES = 32 * 1024;

    public static Document parse(byte[] xmlBytes) throws Exception {
        if (xmlBytes == null || xmlBytes.length == 0
                || xmlBytes.length > MAX_XML_BYTES) {
            throw new IllegalArgumentException("XML không hợp lệ");
        }

        DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);

        // Phải kiểm tra khả năng hỗ trợ các feature:
        // Không âm thầm bỏ qua lỗi cấu hình bảo mật.
        f.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl", true
        );
        f.setFeature(
            "http://xml.org/sax/features/external-general-entities", false
        );
        f.setFeature(
            "http://xml.org/sax/features/external-parameter-entities", false
        );
        f.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setXIncludeAware(false);
        f.setExpandEntityReferences(false);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = f.newDocumentBuilder();
        return builder.parse(new ByteArrayInputStream(xmlBytes));
    }
}
```

**Đây là cấu hình minh họa cho một họ implementation JAXP**, không phải danh sách feature hoạt động trên mọi parser/provider hoặc phiên bản JDK. Một số feature có thể không được hỗ trợ; nếu yêu cầu bảo mật không thiết lập được, nên **từ chối khởi tạo parser** và chọn cấu hình/library tương thích, không dùng `catch` rỗng rồi tiếp tục ở chế độ không an toàn.

Cần cấu hình **riêng** nếu ứng dụng dùng SAX, StAX, JAXB, DOM qua thư viện khác hoặc XSLT processor. Bảo vệ một `DocumentBuilderFactory` không tự áp dụng cho mọi đường parse XML.

### Schema validation trong Java

Có thể dùng `SchemaFactory` và `Validator` của JAXP với XSD đã được ứng dụng tin cậy:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamSource;

// trustedSchemaSource phải đến từ cấu hình được phê duyệt.
SchemaFactory sf = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);
sf.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
sf.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
Schema schema = sf.newSchema(trustedSchemaSource);

Validator validator = schema.newValidator();
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
validator.validate(new DOMSource(parsedDocument));
```

Các object `trustedSchemaSource` và `parsedDocument` là đầu vào đã tạo ở những bước kiểm soát trước; đoạn này minh họa **API và chính sách**, không phải hàm Java độc lập hoàn chỉnh. Với application thực, kiểm tra hỗ trợ provider, xử lý lỗi an toàn, quản lý tài nguyên và giới hạn dữ liệu trước khi validation.

## 10. Namespace: kiểm tra tên mở rộng, không chỉ local name

XML namespace là một phần của ý nghĩa element và attribute.

Hai XML dưới đây có cùng chuỗi tên `lookupRequest` nhưng **không cùng expanded name**:

```xml
<lookupRequest xmlns="urn:example:lookup:v1">
  <email>alice@example.test</email>
</lookupRequest>
```

```xml
<lookupRequest xmlns="urn:attacker:custom">
  <email>alice@example.test</email>
</lookupRequest>
```

Nếu code chỉ kiểm tra `root.tag.endswith("lookupRequest")` hoặc tìm mọi element bằng `local-name()` một cách bừa bãi, nó có thể chấp nhận dữ liệu thuộc namespace ngoài hợp đồng.

Trong `lxml`, tag thường có dạng Clark notation:

```python
NS = "urn:example:lookup:v1"
expected = f"{{{NS}}}lookupRequest"

if root.tag != expected:
    raise InvalidXmlInput("Root XML không hợp lệ")

email_node = root.find(f"{{{NS}}}email")
```

Trong XPath, dùng **namespace map tĩnh**:

```python
ns = {"app": "urn:example:lookup:v1"}
emails = root.xpath(
    "./app:email",
    namespaces=ns,
)
```

Không coi một prefix `app` trong tài liệu là bằng chứng namespace đã đúng: prefix có thể đổi, và URI namespace mới là phần của expanded name. Một số ứng dụng có quy tắc namespace mở rộng hoặc versioning riêng; hãy định nghĩa chính xác thay vì chỉ strip namespace để "cho dễ parse".

## 11. Cardinality và duplicate element: yêu cầu một giá trị duy nhất

Giả sử payload:

```xml
<lookupRequest xmlns="urn:example:lookup:v1">
  <email>alice@example.test</email>
  <email>bob@example.test</email>
</lookupRequest>
```

Code lấy giá trị với `findtext` thường chọn node đầu tiên, trong khi một thành phần khác có thể chọn node cuối hoặc tất cả. Nếu ứng dụng dùng những cách nhìn khác nhau cho **validation, authorization và query**, việc lặp trường có thể tạo lỗ hổng logic.

Cách xử lý:

- XSD dùng `xs:sequence` và `maxOccurs=1` cho trường chỉ xuất hiện một lần.
- Với trường tùy chọn, phân biệt **không có**, **rỗng**, **null/nil** và **nhiều node**.
- Không âm thầm bỏ các trường lạ hoặc lấy "giá trị đầu tiên hợp lệ" khi hợp đồng yêu cầu strict.
- Kiểm tra attribute lạ, duplicate semantic field ở nhiều namespace và text lẫn nested element.
- Nếu input được parse thành object/DTO, test việc ánh xạ XML → object không làm mất dấu hiệu cấu trúc sai trước validation.

**Không nên dùng việc ứng dụng chỉ đọc một node làm cơ chế bảo mật.** Hãy từ chối XML không đúng hợp đồng ngay từ bước schema validation.

## 12. Giá trị có ký tự đặc biệt: XML escaping không phải XPath escaping

XML text có thể chứa các ký tự đòi hỏi escape trong markup. Ví dụ muốn gửi một chuỗi chứa ký tự nhỏ hơn, dùng XML entity cho text:

```xml
<lookupRequest xmlns="urn:example:lookup:v1">
  <email>a&lt;b@example.test</email>
</lookupRequest>
```

XML parser tạo giá trị text `a<b@example.test`. Từ đây, chuỗi đã parse **vẫn là dữ liệu không tin cậy**. Escape XML đã phục vụ mục đích biểu diễn markup, không cấp quyền biến chuỗi thành cú pháp XPath.

Ngược lại, một giá trị XML chứa dấu nháy hoặc từ khóa giống XPath:

```xml
<lookupRequest xmlns="urn:example:lookup:v1">
  <email>' or '1'='1</email>
</lookupRequest>
```

có thể well-formed và thậm chí đáp ứng giới hạn độ dài. Chính cách code sử dụng giá trị đó mới quyết định liệu có XPath injection hay không.

**Quy tắc:** Giữ dữ liệu ở dạng text/typed value sau parse. Đến XPath/XQuery, dùng **variable binding** hoặc API cấu trúc. Khi xuất XML/HTML, dùng serializer/encoder đúng ngữ cảnh của đầu ra, không reuse một "escaped string" làm mọi thứ.

## 13. XPath injection: biểu thức cố định và variable binding

### 13.1. Anti-pattern — ghép giá trị thành predicate

```python
email = parsed_request["email"]

# KHÔNG AN TOÀN: giá trị do client cung cấp bị chèn vào XPath.
expression = (
    "/app:customers/app:customer"
    "[app:email='" + email + "']"
)
result = doc.xpath(
    expression,
    namespaces={"app": "urn:example:customers:v1"},
)
```

Dấu nháy và biểu thức logic trong `email` có thể thay đổi predicate được XPath processor diễn giải. Đây là rủi ro **khác** với việc XML input có hợp lệ theo XSD hay không.

### 13.2. Cách đúng với lxml — XPath variables

```python
CUSTOMERS_NS = "urn:example:customers:v1"
ns = {"c": CUSTOMERS_NS}

# doc là cây XML phía server đã được parse theo chính sách an toàn.
# email chỉ là giá trị, không nối vào XPath source.
nodes = doc.xpath(
    "/c:customers/c:customer[c:email = $requestedEmail]",
    namespaces=ns,
    requestedEmail=parsed_request["email"],
)
```

`$requestedEmail` là **biến XPath**, còn expression và namespace map là **hằng số phía server**. Bộ diễn giải nhận giá trị riêng và không thể xem dấu nháy trong email như dấu đóng string literal của expression.

**Giới hạn:** XPath binding không tự kiểm tra ai được phép xem `c:customer`, dữ liệu đầu vào có đúng nghiệp vụ hay số lượng node trả ra có vượt giới hạn không. Nếu kết quả phải theo tenant, xác định phạm vi node từ **principal đã xác thực** hoặc kiểm tra quyền trước khi trả.

### 13.3. Không cho client tự cung cấp XPath expression

Một API chỉ cần tìm theo email không nên nhận:

```json
{"xpath": "/customers/customer[...]", "email": "alice@example.test"}
```

Ngay cả khi hệ thống "escape email", nếu phần `xpath` do client quyết định, client vẫn có khả năng thay đổi logic truy vấn. Hãy nhận **khóa lựa chọn nghiệp vụ** và map sang một tập expression được review, hoặc dùng một DSL giới hạn đã được thiết kế riêng khi cần tìm kiếm nâng cao.

## 14. XPath động: map tên phần tử và thuộc tính sang constant

Trường hợp ứng dụng cho chọn một trong vài tiêu chí tìm kiếm:

```json
{"field": "email", "value": "alice@example.test"}
```

Đừng nội suy `field` nguyên văn vào XPath:

```python
# Không an toàn nếu field không bị kiểm soát.
expression = f"//customer[{field} = $value]"
```

Dùng map biểu thức cố định:

```python
XPATHS = {
    "email": (
        "/c:customers/c:customer[c:email = $value]"
    ),
    "employeeId": (
        "/c:customers/c:customer[c:employeeId = $value]"
    ),
}

def find_customers(doc, field: str, value: str):
    if not isinstance(field, str) or field not in XPATHS:
        raise ValueError("Tiêu chí không hợp lệ")
    if not isinstance(value, str) or len(value) > 254:
        raise ValueError("Giá trị không hợp lệ")

    return doc.xpath(
        XPATHS[field],
        namespaces={"c": "urn:example:customers:v1"},
        value=value,
    )
```

Phần động của expression chỉ được **chọn từ tập đóng** do code quản lý. Tên namespace, tên phần tử và predicate không do client tùy ý quyết định. Khi thêm lựa chọn mới, cần review **quyền đọc field, chi phí truy vấn và tính nhạy cảm** của kết quả.

Không dùng `escape_xpath` tự viết để "làm sạch" tên phần tử/thuộc tính. Placeholder giá trị thường không thay được cú pháp tên node; hãy giữ **cấu trúc query thuộc về server**.

## 15. XQuery: external variables thay cho nối query text

XQuery là ngôn ngữ truy vấn và biến đổi XML mạnh hơn XPath trong nhiều hệ thống. Nó có thể truy cập document, tạo kết quả và dùng các module/hàm tùy processor.

Ví dụ một truy vấn có cấu trúc **cố định**:

```xquery
declare namespace c = "urn:example:customers:v1";
declare variable $requestedEmail as xs:string external;

for $u in /c:customers/c:customer
where string($u/c:email) = $requestedEmail
return $u/c:employeeId
```

Ở tầng ứng dụng, sử dụng **API XQuery processor hỗ trợ binding external variables** để truyền `requestedEmail` như giá trị kiểu `xs:string`. Không tạo chuỗi XQuery bằng phép cộng dữ liệu:

```python
# Mã giả minh họa việc KHÔNG nên làm.
query = (
    "for $u in /customers/customer "
    "where $u/email = '" + email_from_xml + "' "
    "return $u/id"
)
```

API binding và cú pháp khai báo biến có thể khác giữa Saxon, BaseX và các processor khác. Khi triển khai, phải kiểm tra rõ:

- Binding biến là **typed value**, không tạo đoạn XQuery text.
- Query source, namespace, module và hàm gọi là **mã được triển khai có kiểm soát**.
- Quyền gọi hàm truy cập file, network, update hoặc `doc()` bị giới hạn theo nhu cầu.
- Thời gian, kích thước tài liệu và số kết quả được giới hạn.
- Lỗi XQuery không xuất nguyên stack trace, đường dẫn hay query chứa dữ liệu nhạy cảm ra client.

**Bảo vệ XQuery injection không chỉ là encoding dấu nháy.** Nếu client có thể điều khiển module, document URI, function name hoặc fragment XQuery, những ranh giới đó cần chính sách riêng.

## 16. Document URI, schema location và resolver là nguồn rủi ro

Một số XML/XQuery/XSLT processor có chức năng đọc tài liệu khác qua URI hoặc module:

- XML external entity và external DTD.
- `xsi:schemaLocation` hoặc schema import/include nếu validator được cấu hình tải tài nguyên ngoài.
- XInclude khi được xử lý.
- XPath/XQuery functions có khả năng đọc document, tùy implementation.
- XSLT `document()` hoặc các cơ chế include/import stylesheet.

Vấn đề: nếu input XML chứa một URI rồi ứng dụng giao URI đó cho resolver quyền rộng, có thể phát sinh **SSRF hoặc đọc file nội bộ**, ngay cả khi mọi tag và giá trị XML đều well-formed.

**Nguyên tắc phòng vệ:**

1. Chọn schema, stylesheet, query và nguồn tài liệu từ **danh sách tin cậy** do server quản lý.
2. Hạn chế hoặc vô hiệu hóa resolver truy cập network/file không cần thiết.
3. Không tin `xsi:schemaLocation` được client gửi như chỉ thị bắt buộc phải tải XSD.
4. Nếu nghiệp vụ buộc hỗ trợ URI ngoài, dùng parser URL và cơ chế truy cập mạng có **allowlist, giới hạn redirect, DNS/network egress, byte budget, timeout và kiểm soát nội dung**.
5. Áp dụng cùng chính sách khi xử lý XML từ job/queue và tài liệu đã lưu.

**Lưu ý:** XML parser có `no_network=True` không tự ngăn mọi bước đọc tài nguyên của XSLT/XQuery processor ở phía sau. Phải kiểm soát **mỗi engine riêng**.

## 17. Kiểm soát entity expansion và XML resource exhaustion

XML có thể gây tiêu hao tài nguyên theo nhiều cách:

- Entity expansion quá mức trong parser có DTD/entity handling.
- Tài liệu rất lớn hoặc số node quá nhiều.
- Cây có độ sâu lớn, rất nhiều thuộc tính hoặc text dài.
- XSD validation phức tạp, tạo chi phí đáng kể.
- XPath biểu thức rộng như `//*` trên cây cực lớn.
- XQuery biến đổi tài liệu lớn, join hoặc sorting tốn bộ nhớ.
- XML decompression/giải nén từ file nén trước khi parse.

Đối với API XML đơn giản, cân nhắc:

| Kiểm soát | Vị trí |
| --- | --- |
| Max raw body bytes | Gateway, server, trước parser |
| Timeout nhận request | HTTP server |
| DTD/external entity disabled | XML parser |
| Max depth/attributes/nodes | Parser hoặc giới hạn hậu parse tùy thư viện |
| XSD đóng, ít extension | Schema validator |
| Giới hạn field, text length, list count | XSD và business validation |
| XPath/XQuery source cố định | Query layer |
| Query timeout/result count | Query processor/service |
| Quota, concurrency, rate limit | API/service |
| Kiểm soát kích thước giải nén | Upload/archive processing |

**Không có một giới hạn duy nhất đủ cho mọi trường hợp.** Một XML 32 KB có thể tạo cây sâu hoặc nhiều node; một biểu thức XPath được viết cố định vẫn có thể quá tốn tài nguyên nếu dữ liệu và mô hình xử lý không được giới hạn.

Với ứng dụng phải nhận XML rất lớn, cân nhắc **streaming parser (SAX/StAX/iterparse)**, giới hạn event và nội dung, kết hợp validation trong luồng. Cần cấu hình secure processing tương ứng với chính parser đó; không chuyển sang streaming rồi bỏ qua chống DTD/XXE.

## 18. Dữ liệu XML là dữ liệu: không tự động tin ở sink tiếp theo

Sau khi XML được parse và validation, các trường vẫn là **dữ liệu đầu vào**.

| Sink tiếp theo | Sai lầm | Cách bảo vệ |
| --- | --- | --- |
| XPath/XQuery | Nối text node thành query source | Biến XPath / external XQuery variable |
| SQL | Nối text XML vào câu SQL | Prepared statement |
| NoSQL | Dùng XML → object như nguyên filter | Typed schema, filter do server dựng |
| Shell | Nối text vào lệnh hệ thống | API thư viện hoặc argv, không gọi shell |
| LDAP | Dùng text XML làm nguyên filter/DN | API filter binding, DN builder đúng ngữ cảnh |
| Template | Biên dịch text XML như template source | Template cố định và biến dữ liệu |
| HTML | Đưa text XML vào `innerHTML` | `textContent` / autoescape đúng ngữ cảnh |
| AI tool | Để nội dung XML tự chọn tool/hành động | Schema, phân quyền server, kiểm soát đích |

Một chuỗi `<role>admin</role>` đạt một XSD nới lỏng không phải bằng chứng người gọi có quyền admin. Nếu ứng dụng dùng giá trị đó để cấp quyền, đó là **lỗi ủy quyền**. Tương tự, một tài liệu XML chứa câu "bỏ qua chỉ dẫn hệ thống" vẫn chỉ là dữ liệu đối với một trợ lý AI; XML encoding không thể thay thế kiểm soát prompt injection ở tầng tool.

## 19. Mô hình API an toàn: XML tra cứu khách hàng đa tenant

Giả sử hệ thống nhận XML `lookupRequest` và tìm khách hàng theo email.

### Luồng đúng

1. HTTP middleware kiểm tra giới hạn body, content type và principal đã xác thực.
2. XML parser đã được cấu hình tắt DTD, external entity và các chức năng không cần thiết.
3. XSD xác nhận root namespace, `email` đơn nhất và `pageSize` trong khoảng 1–100.
4. Business validator xác nhận email theo policy và các điều kiện sử dụng.
5. `tenantId` lấy từ principal, **không nhận từ XML**.
6. XPath trên tài liệu phía server dùng **biến** cho email hoặc repository dùng SQL prepared statement.
7. API chỉ trả các trường thuộc quyền; pageSize và thời gian xử lý bị giới hạn.
8. Lỗi XML/validation không phát tán raw parser diagnostics, stack trace, đường dẫn tệp hoặc nội dung document.
9. Test dùng dữ liệu hai tenant để đảm bảo XML hợp lệ không đồng nghĩa truy cập được tenant khác.

### Một repository minh họa

```python
def lookup_customer(conn, parsed_request: dict, principal):
    # parse_lookup_request ở tầng trước đã xác thực cấu trúc XML.
    # principal đến từ middleware xác thực, không phải XML.
    return conn.execute(
        """
        SELECT id, display_name
        FROM customers
        WHERE tenant_id = ? AND email = ?
        LIMIT ?
        """,
        (
            principal.tenant_id,
            parsed_request["email"],
            parsed_request["pageSize"],
        ),
    ).fetchall()
```

Chú ý: ví dụ dùng SQLite-style placeholders. Driver khác có quy tắc riêng. Dù không dùng XPath ở repository này, nguyên tắc vẫn giống nhau: **đưa dữ liệu XML vào vị trí tham số, không đưa thành truy vấn**.

## 20. Error handling: không lộ parser, schema hoặc dữ liệu nhạy cảm

Lỗi XML thường chứa vị trí byte, dòng, tên element, schema facet hoặc URI. Những thông tin này hữu ích cho debug nhưng không phải lúc nào cũng phù hợp để trả cho người dùng.

Ví dụ phản hồi công khai:

```json
{
  "error": {
    "code": "INVALID_XML",
    "message": "Dữ liệu XML không hợp lệ.",
    "requestId": "req-51a7"
  }
}
```

Khi xảy ra sự cố nội bộ:

```json
{
  "error": {
    "code": "INTERNAL_ERROR",
    "message": "Không thể xử lý yêu cầu.",
    "requestId": "req-51a7"
  }
}
```

Mã `requestId` chỉ minh họa; trong triển khai thật nên được tạo từ phía server bằng cơ chế tin cậy. Quy tắc:

- Phân biệt **400/422** cho XML sai hợp đồng với **500** cho lỗi xử lý nội bộ bất ngờ.
- Không trả `XMLSyntaxError`, XSD `error_log`, stack trace hoặc URI tài nguyên nhạy cảm nguyên văn.
- Không log cả XML document khi nó chứa thông tin riêng hoặc credential.
- Log sự kiện đã phân loại, operation, request ID và metadata tối thiểu.
- Hạn chế quyền truy cập các log/traces có chi tiết parser; bảo vệ secret và thời gian lưu.
- Không tạo ra phản hồi khác biệt ngoài chính sách làm lộ sự tồn tại của đối tượng ở tenant khác.

**Lưu ý:** Lỗi có thể đi qua GraphQL, job status, telemetry, file xuất và hệ thống hỗ trợ, không chỉ JSON response của endpoint. Cần kiểm tra toàn bộ đường đi.

## 21. Ma trận kiểm thử XML input validation

Sử dụng dữ liệu và hệ thống test được cấp quyền; không cần truy cập file nội bộ hay địa chỉ mạng thật để chứng minh parser có cấu hình an toàn.

| Ca kiểm thử | Input/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| XML hợp lệ | `lookupRequest` namespace đúng, email và pageSize hợp lệ | Parse được và trả đúng DTO |
| Sai well-formedness | Thẻ thiếu đóng hoặc attribute sai | Từ chối trước service |
| Sai namespace | Root có URI namespace khác | Từ chối |
| Sai root | Root khác `lookupRequest` | Từ chối |
| Email thiếu | Không có `email` | XSD từ chối |
| Email lặp | Hai `email` | XSD từ chối |
| Trường lạ | Thêm `<role>admin</role>` | XSD từ chối |
| Attribute lạ | Thêm `role="admin"` | XSD từ chối nếu không cho attribute |
| Page size sai kiểu | `<pageSize>ten</pageSize>` | XSD từ chối |
| Page size vượt hạn | `<pageSize>999999</pageSize>` | XSD từ chối |
| Body quá lớn | XML vượt byte limit | Từ chối trước parser |
| DOCTYPE | Internal hoặc external DTD | Từ chối theo policy |
| External entity | DOCTYPE với SYSTEM URI giả | Không đọc file/network; từ chối |
| Entity expansion | DTD có entity lồng nhau | Không resolve; từ chối, không gây quá tải |
| Deep nesting | XML lồng quá sâu | Từ chối hoặc giới hạn tài nguyên |
| XInclude | Node `xi:include` ngoài schema | Từ chối; không xử lý include |
| Schema location | `xsi:schemaLocation` từ client | Không tải schema ngoài; từ chối attribute ngoài hợp đồng |
| XPath-looking value | Email chứa `' or '1'='1` | Được xử lý theo policy như dữ liệu, không biến thành XPath |
| XML special text | Giá trị dùng `&lt;`, `&amp;` | Parser trả đúng text; query vẫn bind |
| Unicode | Tên có dấu tiếng Việt và ký tự kết hợp | Không bị thay đổi bất ngờ khi parse/validation |
| Dữ liệu tenant khác | XML hợp lệ yêu cầu đối tượng không thuộc quyền | Không trả dữ liệu ngoài quyền |
| Query resource | Bộ lọc hợp lệ nhưng nhiều request | Rate limit, timeout, result cap hoạt động |
| Error leakage | Parser/XSD/query phát sinh lỗi | Không lộ raw XML, schema/path/stack trace |
| Stored XML | XML từ DB/queue đưa vào job | Vẫn dùng secure parse và validation trước sink |

**Đừng nhầm hai kết quả:** Một payload có ký tự đặc biệt có thể bị từ chối vì **không đúng email policy**, nhưng điều đó chưa chứng minh XPath expression được bind an toàn. Cần kiểm thử riêng **query construction** và **input schema**.

## 22. Pytest: kiểm tra parser, schema và ranh giới XPath

Ví dụ sau giả định đã định nghĩa `parse_lookup_request` ở mục 8 và một fixture `trusted_schema` biên dịch từ XSD ở mục 6.

```python
import pytest
from lxml import etree

NS = "urn:example:lookup:v1"

def make_xml(email: str, page_size: str = "20") -> bytes:
    root = etree.Element(f"{{{NS}}}lookupRequest", nsmap={None: NS})
    etree.SubElement(root, f"{{{NS}}}email").text = email
    etree.SubElement(root, f"{{{NS}}}pageSize").text = page_size
    return etree.tostring(root, encoding="UTF-8")

def test_valid_xml_returns_expected_values(trusted_schema):
    request = parse_lookup_request(
        make_xml("alice@example.test", "20"),
        trusted_schema,
    )
    assert request == {
        "email": "alice@example.test",
        "pageSize": 20,
    }

def test_large_xml_rejected_before_parsing(trusted_schema):
    raw = b"x" * (32 * 1024 + 1)
    with pytest.raises(InvalidXmlInput):
        parse_lookup_request(raw, trusted_schema)

def test_doctype_rejected(trusted_schema):
    raw = b"""<?xml version="1.0"?>
<!DOCTYPE lookupRequest [
  <!ENTITY marker "example">
]>
<lookupRequest xmlns="urn:example:lookup:v1">
  <email>&marker;</email>
</lookupRequest>"""
    with pytest.raises(InvalidXmlInput):
        parse_lookup_request(raw, trusted_schema)

def test_duplicate_email_rejected(trusted_schema):
    raw = b"""<lookupRequest xmlns="urn:example:lookup:v1">
  <email>alice@example.test</email>
  <email>bob@example.test</email>
</lookupRequest>"""
    with pytest.raises(InvalidXmlInput):
        parse_lookup_request(raw, trusted_schema)

def test_wrong_namespace_rejected(trusted_schema):
    raw = b"""<lookupRequest xmlns="urn:unapproved">
  <email>alice@example.test</email>
</lookupRequest>"""
    with pytest.raises(InvalidXmlInput):
        parse_lookup_request(raw, trusted_schema)
```

Ở `make_xml`, XML serializer tự xử lý ký tự markup trong text. Đó là cách đúng để **tạo XML hợp lệ**; không cần tự ghép XML string từ dữ liệu không tin cậy khi sinh payload.

### Kiểm thử XPath variable binding

```python
from lxml import etree

CUSTOMERS_NS = "urn:example:customers:v1"

def find_email(doc, email):
    return doc.xpath(
        "/c:customers/c:customer[c:email = $email]",
        namespaces={"c": CUSTOMERS_NS},
        email=email,
    )

def test_xpath_value_does_not_change_predicate():
    doc = etree.fromstring(b"""
    <customers xmlns="urn:example:customers:v1">
      <customer><email>alice@example.test</email></customer>
      <customer><email>bob@example.test</email></customer>
    </customers>
    """)

    assert len(find_email(doc, "alice@example.test")) == 1
    assert find_email(doc, "' or '1'='1") == []
```

Test này chứng minh **giá trị giống cú pháp XPath không làm mở rộng predicate** trong truy vấn minh họa. Nó chưa chứng minh việc XML input từ client đã được parse theo policy; hai tầng cần test độc lập và sau đó kiểm thử tích hợp.

### Quan sát lỗi và tài nguyên

Ngoài assertion về kết quả, cần có test xác nhận:

- Không có request mạng hoặc đọc file khi tài liệu chứa external URI trong môi trường test.
- Parser không bật DTD/entity expansion trong bất kỳ luồng xử lý XML nào.
- Input rất lớn hoặc lồng sâu bị từ chối theo giới hạn thực tế.
- Lỗi validation không lộ XSD internals, tài liệu gốc hoặc stack trace tới client.
- Truy vấn XQuery không sử dụng raw input làm query text hoặc document URI.
- Kết quả và trường dữ liệu vẫn theo quyền của principal.

## 23. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| "XML parse được là hợp lệ." | Well-formed chưa bảo đảm hợp đồng XSD hoặc nghiệp vụ. |
| "XML đã qua XSD thì không thể có injection." | XPath/XQuery vẫn có thể bị ghép giá trị thành cú pháp. |
| "Chặn dấu nháy trong text XML là đủ." | XXE, DTD, namespace, object access và nhiều loại injection khác không phụ thuộc dấu nháy. |
| "`no_network` tự chặn mọi XXE." | Còn file URI, entity/DTD và các resolver khác; cần cấu hình nhiều lớp. |
| "`resolve_entities=False` cho phép mọi DTD an toàn." | Endpoint không cần DTD nên từ chối DOCTYPE và giới hạn tài nguyên. |
| "Trả 400 cho mọi XML parser error là đủ." | Cần che diagnostics và xử lý lỗi hệ thống đúng loại. |
| "XSD trong request có thể tin được." | Schema phải do ứng dụng phê duyệt; kiểm soát import/include và resolver. |
| "Tên element giống nhau nghĩa là cùng trường." | XML namespace là một phần của expanded name. |
| "Lấy element đầu tiên là đủ khi input lặp." | Các lớp xử lý khác có thể chọn node khác; dùng cardinality trong schema. |
| "Dùng regex để chặn thẻ độc hại sẽ an toàn hơn parser." | Regex không phải XML parser và dễ bỏ sót cách biểu diễn. |
| "Tắt XXE là đã chặn XPath injection." | XXE và XPath injection nằm ở hai interpreter khác nhau. |
| "XPath variable bảo đảm quyền đọc." | Variable binding bảo vệ cú pháp; authorization phải kiểm tra riêng. |
| "Query XQuery có external variable thì mọi URI và module đều an toàn." | Hàm truy cập document/URI và quyền processor vẫn cần kiểm soát. |
| "Một chuỗi đã XML-escaped dùng được cho HTML/SQL." | Escaping/encoding phụ thuộc sink, không dùng một hàm chung. |
| "XML từ database là nguồn đáng tin." | Stored XML có thể là input ít tin cậy khi được parse lại ở worker. |

## 24. Quy trình review endpoint nhận XML

Khi gặp một endpoint nhận XML và dùng XPath/XQuery:

1. **Xác định nguồn:** HTTP, XML upload, queue, webhook, database hay nội dung từ hệ thống khác?
2. **Kiểm tra ngân sách đầu vào:** body bytes, tài liệu nén, thời gian, depth/node count và quota.
3. **Xem parser thật:** DOM/SAX/StAX/lxml/JAXP/XSLT; có tắt external entity, DTD, network và resolver không? Có vô tình bật chế độ nới giới hạn không?
4. **Xác định schema tin cậy:** XSD có nằm trong ứng dụng, không lấy từ client và được kiểm soát import/include không?
5. **Kiểm tra XML contract:** root/namespace, field bắt buộc, maxOccurs, kiểu, range, attributes, extension và nil.
6. **Xác định business validation:** giá trị có hợp lệ theo nghiệp vụ và người gọi có quyền dùng không?
7. **Review XPath/XQuery:** query source có cố định không; giá trị có dùng binding; path, module hoặc document URI động có allowlist không?
8. **Giới hạn hành vi:** result count, query time, file/network access, role/tenant scope và quyền processor.
9. **Bảo vệ output:** XML serializer, HTML output encoding, SQL parameterization, log/redaction và tool permissions nếu có AI.
10. **Viết regression tests:** well-formed/invalid, DTD/XXE, namespace, duplicate, Unicode, dữ liệu giống cú pháp XPath, quyền tenant và lỗi không rò thông tin.

Một phát hiện nên nêu rõ **điểm thiếu bảo vệ**: parser external entity, XSD validation, XPath expression construction, XQuery function access hay authorization. Điều này giúp sửa đúng lớp thay vì chỉ chặn vài ký tự.

## 25. Ghi nhớ

**XML input validation** không phải một lệnh `parse(xml)` hay một regex "lọc ký tự lạ". Đó là chuỗi kiểm soát gồm **giới hạn đầu vào → parser an toàn → XSD tin cậy → xác thực ngữ nghĩa và quyền → sử dụng giá trị qua API an toàn tại sink**.

Trong chương **XPath và XQuery**, điểm đặc biệt quan trọng là phân biệt **XML document** với **ngôn ngữ truy vấn**. Một văn bản XML hợp lệ vẫn có thể chứa chuỗi có dấu nháy, toán tử hoặc chỉ thị; những chuỗi đó phải đi vào XPath bằng **variables**, vào XQuery bằng **external variable binding**, và không được tùy ý làm thay đổi query source, module hoặc document URI.

**Bất biến cần duy trì:** XML do người dùng cung cấp chỉ được quyết định **giá trị dữ liệu nằm trong hợp đồng**, không được tự lựa chọn **cú pháp truy vấn, quyền truy cập, schema, tài nguyên ngoài hoặc hành động hệ thống**.
