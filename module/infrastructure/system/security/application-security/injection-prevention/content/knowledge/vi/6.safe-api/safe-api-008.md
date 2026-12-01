# XML parser an toàn: xử lý XML không tin cậy mà không mở đường cho injection

> **Chương:** Safe API  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Trọng tâm:** Lựa chọn và cấu hình API parse XML để dữ liệu không tin cậy không bị diễn giải thành chỉ thị đọc tệp, truy cập mạng, mở rộng entity quá mức hoặc cú pháp thực thi ở các bước xử lý phía sau.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao XML parser nằm tại một **trust boundary** và vì sao XML hợp lệ về cú pháp vẫn có thể không an toàn.
2. Nhận diện các cơ chế XML có thể tạo rủi ro: **DOCTYPE/DTD**, external entity (XXE), entity expansion, **XInclude**, schema import, XSLT và XPath động.
3. Cấu hình parser theo hướng **fail closed**: cấm DTD/external entity mặc định, ngăn truy cập tài nguyên ngoài, đặt giới hạn tài nguyên và kiểm soát các tính năng mở rộng.
4. Áp dụng cấu hình minh họa với **Java JAXP** và **Python defusedxml**; biết điểm cần kiểm tra khi đổi thư viện hoặc runtime.
5. Kết hợp parse an toàn với kiểm tra schema, phân quyền, XPath có biến và API tạo XML bằng cấu trúc dữ liệu.
6. Thiết kế bộ kiểm thử xác minh parser thực sự ngăn đọc tệp, gọi mạng và làm cạn tài nguyên.

## 1. XML parser là ranh giới tin cậy

XML được dùng trong SOAP, SAML, tích hợp doanh nghiệp, RSS, cấu hình, thông điệp giữa dịch vụ và những định dạng tài liệu như SVG. Một request XML có thể chứa văn bản, phần tử, thuộc tính, namespace, khai báo entity và các thành phần điều khiển cách parser diễn giải tài liệu.

Ví dụ một tài liệu nhỏ:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<order>
  <customerId>c-102</customerId>
  <quantity>2</quantity>
</order>
```

Ứng dụng cần đọc `customerId` và `quantity` như **dữ liệu**. Tuy nhiên, tùy cấu hình, một XML parser cũng có thể được yêu cầu tải tài liệu DTD, mở rộng entity, giải quyết đường dẫn tệp hoặc liên hệ địa chỉ mạng. Đây là điểm nguy hiểm: **cú pháp điều khiển bên trong input có thể kích hoạt hành vi ngoài phạm vi dữ liệu mà ứng dụng định nhận**.

Do đó, nguyên tắc đầu tiên là:

> **Mọi XML nhận từ request, file upload, queue, webhook, API bên ngoài hoặc kho dữ liệu do người dùng kiểm soát đều không đáng tin cậy cho đến khi được xử lý qua một parser an toàn và các kiểm tra phù hợp.**

HTTPS, chữ ký request, nguồn nội bộ hoặc XML được tạo từ thư viện không tự bảo đảm rằng nội dung không có cấu trúc nguy hiểm. Parser còn có thể gặp dữ liệu đã lưu từ trước, hoặc dữ liệu của hệ thống đối tác bị xâm phạm.

### XML parsing có ba việc khác nhau

| Hoạt động | Câu hỏi | Ví dụ |
|---|---|---|
| **Parse** | Tài liệu có well-formed và có thể chuyển thành cây/sự kiện XML không? | Kiểm tra đóng thẻ, escape ký tự, cấu trúc hợp lệ về cú pháp. |
| **Kiểm soát parser** | Quá trình parse có truy cập mạng/tệp, mở rộng entity quá mức hoặc dùng extension không? | Tắt external entity, DTD và đặt giới hạn. |
| **Validate nghiệp vụ** | Nội dung có đúng schema, đúng kiểu, đúng quyền và được phép thực hiện không? | `quantity` là số nguyên dương; `customerId` thuộc người gọi. |

Một tài liệu *well-formed* không nhất thiết đúng schema; một tài liệu đúng XSD không nhất thiết được người gửi có quyền tác động. Cấu hình parser và validation giải quyết **những vấn đề độc lập**.

## 2. Những rủi ro chính của XML không tin cậy

### 2.1. XXE: XML External Entity

XML có cú pháp **DTD** cho phép khai báo entity. Trong một cấu hình nguy hiểm, parser có thể giải quyết **external entity** bằng cách truy cập đường dẫn tệp hoặc URL do tài liệu đề cập.

Mẫu minh họa để nhận diện cấu trúc, không cần chạy trên máy thật:

```xml
<?xml version="1.0"?>
<!DOCTYPE note [
  <!ENTITY source SYSTEM "file:///example/private.txt">
]>
<note>&source;</note>
```

Nếu parser cho phép truy cập external entity, giá trị `&source;` có thể được thay bằng nội dung tệp trước khi ứng dụng đọc `note`. Tác động có thể là **đọc dữ liệu cục bộ trái phép**, truy cập tài nguyên mạng nội bộ (một dạng SSRF), làm lộ thông tin qua nội dung được trả về hoặc qua các bước xử lý khác.

Khả năng khai thác phụ thuộc parser, quyền của tiến trình, môi trường triển khai và cách ứng dụng dùng kết quả. Việc tắt external entity và DTD khi không cần thiết là biện pháp phòng vệ trực tiếp.

### 2.2. Entity expansion: tiêu thụ tài nguyên

DTD còn có thể định nghĩa **internal entity** và entity lồng nhau:

```xml
<?xml version="1.0"?>
<!DOCTYPE root [
  <!ENTITY a "abc">
  <!ENTITY b "&a;&a;&a;">
]>
<root>&b;</root>
```

Ví dụ trên nhỏ và vô hại. Tuy nhiên, nếu mức lồng và số lần tham chiếu tăng rất lớn, quá trình mở rộng entity có thể dùng nhiều CPU và RAM hơn rất nhiều so với kích thước file nguồn. Những biến thể thường được gọi là **Billion Laughs** hoặc **XML entity expansion DoS**; nội dung dài được lặp lại cũng có thể tạo tình huống *quadratic blowup*.

Tắt DTD/entity expansion không cần thiết và áp dụng giới hạn tài nguyên là cách giảm rủi ro. **Giới hạn byte request đơn thuần không đủ** nếu parser có thể tạo cây dữ liệu lớn hơn rất nhiều sau mở rộng.

### 2.3. XInclude và tham chiếu tài liệu ngoài

**XInclude** có thể đưa nội dung tài liệu khác vào cây XML trong những hệ thống bật tính năng này. Các cơ chế khác như **XSLT `document()` / `xsl:include` / `xsl:import`**, hoặc **XSD `xs:include` / `xs:import`**, cũng có khả năng dẫn đến việc đọc tài nguyên ngoài.

Đây là điểm quan trọng: **tắt XXE ở XML parser chưa đủ nếu bước validate schema hoặc transform về sau lại được cấu hình truy cập mạng/tệp**.

### 2.4. XPath injection

Sau khi parse, ứng dụng có thể xây truy vấn XPath bằng cách nối giá trị từ người dùng:

```js
// Mẫu minh họa nguy hiểm: nối đầu vào thành cú pháp truy vấn.
const expression = "//user[@name='" + userName + "']";
```

Nếu `userName` được diễn giải như một phần của biểu thức XPath, dữ liệu không tin cậy có thể thay đổi logic truy vấn. Cách phòng vệ là dùng API có **biến/tham số XPath** hoặc biểu thức cố định với allowlist tên trường.

Đây là lỗi **ở bước truy vấn**, không phải XXE ở bước parse. Một parser XML an toàn **không tự chống XPath injection** nếu ứng dụng vẫn ghép chuỗi truy vấn.

### 2.5. XML không hợp lệ về ý nghĩa và xử lý dữ liệu sai mục đích

Parser có thể nhận một XML chứa số lượng âm, nhiều phần tử trùng ID, namespace không mong đợi, chuỗi dài hoặc tham chiếu đến tài khoản khác. Các vấn đề này không nhất thiết là injection, nhưng có thể tạo lỗi nghiệp vụ, phân quyền hoặc từ chối dịch vụ.

Nếu tích hợp **XML Signature**, cần còn xác minh ứng dụng xử lý **đúng phần tử đã được ký**, không chọn một phần tử khác có nội dung do đối phương thêm vào. Đây là nhóm vấn đề *XML Signature Wrapping* trong một số giao thức; nó cần kiểm tra theo đặc tả ký số và lựa chọn node, không giải quyết bằng việc tắt DTD đơn thuần.

## 3. Chiến lược an toàn mặc định cho XML parser

Khi ứng dụng chỉ cần dữ liệu XML cơ bản, áp dụng các nguyên tắc sau:

1. **Không hỗ trợ DTD nếu không có nhu cầu rõ ràng.** Từ chối `<!DOCTYPE ...>` thay vì cho phép parser tự tìm DTD.
2. **Vô hiệu hóa external general entity, external parameter entity và tải external DTD.** Với Java JAXP, thiết lập các tính năng liên quan thay vì chỉ một cờ.
3. **Tắt XInclude**, xử lý entity tùy ý và các tính năng mở rộng không dùng đến.
4. **Khóa quyền truy cập tài nguyên ngoài** khi parse, validate XSD và transform XSLT. Đối với những thành phần khác nhau, phải cấu hình riêng.
5. **Giới hạn kích thước và độ phức tạp.** Đặt giới hạn body/file, độ sâu, số node/attribute, tổng nội dung văn bản và thời gian xử lý theo API thực tế.
6. **Dùng thư viện được cập nhật, kiểm thử cấu hình trong runtime thật.** Cùng tên API có thể dùng provider/parser implementation khác nhau với hỗ trợ cấu hình khác nhau.
7. **Fail closed.** Nếu một thiết lập bảo mật bắt buộc không được hỗ trợ, trả lỗi khi khởi tạo hoặc ngừng chấp nhận XML tại endpoint đó; không tự bỏ qua lỗi cấu hình rồi chạy parser mặc định.
8. **Validate sau parse và kiểm tra quyền trước khi thực hiện nghiệp vụ.** Parser an toàn chỉ bảo vệ quá trình diễn giải XML.

```mermaid
flowchart TD
  A[XML không tin cậy] --> B[Giới hạn byte, media type, timeout]
  B --> C[Parser với DTD/XXE/XInclude bị tắt]
  C --> D[Kiểm tra cấu trúc, namespace, schema]
  D --> E[Kiểm tra kiểu, giới hạn và nghiệp vụ]
  E --> F[Xác thực và phân quyền]
  F --> G{Điểm sử dụng tiếp theo}
  G -->|XPath| H[Biến XPath / biểu thức cố định]
  G -->|SQL / NoSQL| I[Tham số hóa / query do server dựng]
  G -->|HTML / Template| J[Escape / render theo ngữ cảnh]
  G -->|Shell / URL / AI| K[API an toàn, hạn chế quyền và tham số]
```

Sơ đồ mô tả trách nhiệm. Thứ tự thực thi có thể thay đổi; chẳng hạn xác thực trước parse một body lớn để giảm rủi ro tài nguyên. Nhưng tại mọi điểm dữ liệu được diễn giải như truy vấn hoặc lệnh, vẫn phải có phòng vệ phù hợp.

## 4. Java: cấu hình DOM parser an toàn bằng JAXP

Java `DocumentBuilderFactory` thường được dùng để tạo DOM từ XML. Đoạn mã dưới đây **từ chối DTD**, khóa external entity/DTD và XInclude, bật xử lý an toàn của JAXP, đồng thời hạn chế truy cập tài nguyên ngoài. Cấu hình này phù hợp với endpoint **không có nhu cầu DTD**.

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class SafeXml {
    private SafeXml() {}

    public static Document parse(InputStream input) throws Exception {
        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );

        // Từ chối toàn bộ DOCTYPE khi không cần DTD.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );

        // Phòng vệ bổ sung khi provider có cơ chế xử lý entity.
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );
        factory.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );

        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        // JAXP External Access Properties:
        // Không cho parser truy cập tài nguyên DTD/Schema bên ngoài.
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        // Không nuốt lỗi cấu hình. Nếu provider không hỗ trợ,
        // khởi tạo/parse phải thất bại để tránh chạy parser thiếu bảo vệ.
        DocumentBuilder builder = factory.newDocumentBuilder();

        // Chặn mọi nỗ lực resolve external entity còn sót.
        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException("External entities are forbidden");
        });

        return builder.parse(input);
    }
}
```

**Điểm cần kiểm tra khi sử dụng:**

- Các URI feature như `disallow-doctype-decl` thường gắn với implementation Xerces/JAXP. Một provider khác có thể không hỗ trợ. **Không catch rồi bỏ qua** `ParserConfigurationException` hoặc lỗi cấu hình: hãy coi đó là lỗi thiết lập cần khắc phục.
- `FEATURE_SECURE_PROCESSING` hỗ trợ áp dụng giới hạn trong JAXP nhưng **không thay** việc cấm DTD/entity và các giới hạn tài nguyên của server.
- Các thuộc tính `ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` được hỗ trợ trong JAXP hiện đại; cần kiểm tra hành vi với JDK và provider triển khai thực tế. Giá trị rỗng nghĩa là không cho phép protocol truy cập tài nguyên ngoài qua thuộc tính đó.
- `setExpandEntityReferences(false)` không phải cơ chế chống XXE độc lập; mục tiêu chính vẫn là không chấp nhận DTD/external entity.
- Mẫu này chưa giới hạn số byte/độ sâu XML đầu vào, chưa validate schema và chưa xử lý lỗi HTTP. Các chính sách đó phải được cài ở những tầng thích hợp.
- Không dùng một `DocumentBuilder` chung cho nhiều request đồng thời; các đối tượng builder/parser thường không được bảo đảm thread-safe. Tạo builder theo request hoặc theo cơ chế quản lý được tài liệu hóa.

**Khi nào nên từ chối?** Với tài liệu chứa `<!DOCTYPE ...>`, parser an toàn theo chính sách này phải báo lỗi. Đó là hành vi dự kiến; không nên tự bật lại DTD chỉ để “cho file chạy được” mà chưa đánh giá mục đích và rủi ro.

### 4.1. Nếu dùng SAX hoặc StAX thì sao?

Java còn có **SAXParserFactory** (đọc theo sự kiện) và **XMLInputFactory** cho StAX (pull parser). Mỗi API có cơ chế cấu hình bảo mật riêng; việc đã khóa DOM parser **không tự áp dụng cho SAX/StAX**.

Ví dụ cấu hình cốt lõi cho StAX:

```java
import javax.xml.stream.XMLInputFactory;

XMLInputFactory factory = XMLInputFactory.newFactory();

// Hai property chuẩn của StAX; provider phải hỗ trợ đúng
// và việc thiết lập không được lặng lẽ bị bỏ qua.
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
    false
);
```

Các provider StAX có khác biệt về giới hạn entity hoặc khả năng truy cập tài nguyên ngoài. Kiểm thử request chứa DOCTYPE và external entity trên **chính provider được deploy** là bắt buộc. Khi schema hoặc transform XML được dùng thêm, tiếp tục cấu hình những bước đó.

### 4.2. Tại sao không chỉ dùng regex để chặn DOCTYPE?

Mã kiểu sau không đủ bảo vệ:

```java
// Không nên dùng làm lớp phòng vệ chính.
if (xmlText.contains("<!DOCTYPE")) {
    throw new IllegalArgumentException("Forbidden");
}
```

Một kiểm tra chuỗi không thay thế parser: encoding và cách diễn giải dữ liệu ở các tầng có thể khác nhau, còn một số cơ chế nguy hiểm nằm ở bước XSLT/XSD chứ không chỉ ở chuỗi DOCTYPE. **Cấu hình chính parser** để từ chối tính năng nguy hiểm đáng tin cậy hơn một blacklist ký tự.

## 5. Python: dùng defusedxml cho XML không tin cậy

Trong Python, thư viện chuẩn `xml.etree.ElementTree` rất tiện, nhưng với nội dung XML do bên ngoài kiểm soát, việc dùng thư viện **defusedxml** giúp từ chối các loại entity/DTD nguy hiểm theo cấu hình, thay vì phụ thuộc vào giả định về hành vi parser.

```python
from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

MAX_XML_BYTES = 64 * 1024

def parse_order(xml_bytes: bytes) -> dict:
    if not isinstance(xml_bytes, bytes):
        raise ValueError("XML input must be bytes")

    if len(xml_bytes) > MAX_XML_BYTES:
        raise ValueError("XML payload exceeds size limit")

    try:
        root = SafeET.fromstring(
            xml_bytes,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (ParseError, DefusedXmlException) as exc:
        # Trả lỗi chung cho client; log nguyên nhân có kiểm soát.
        raise ValueError("Invalid or disallowed XML") from exc

    if root.tag != "order":
        raise ValueError("Unexpected XML root")

    allowed_children = {"customerId", "quantity"}
    children = list(root)
    if len(children) != 2:
        raise ValueError("Unexpected number of XML fields")

    values = {}
    for child in children:
        if child.tag not in allowed_children:
            raise ValueError("Unknown XML field")
        if child.tag in values:
            raise ValueError("Duplicate XML field")
        if len(child) != 0 or child.attrib:
            raise ValueError("Nested elements/attributes are forbidden")
        values[child.tag] = child.text or ""

    if set(values) != allowed_children:
        raise ValueError("Missing XML field")

    customer_id = values["customerId"]
    if not (1 <= len(customer_id) <= 64):
        raise ValueError("Invalid customer ID")

    quantity_text = values["quantity"]
    if not quantity_text.isascii() or not quantity_text.isdecimal():
        raise ValueError("Quantity must contain decimal ASCII digits")

    quantity = int(quantity_text)
    if not 1 <= quantity <= 20:
        raise ValueError("Quantity out of allowed range")

    return {"customerId": customer_id, "quantity": quantity}
```

Trong mã này:

- `forbid_dtd=True` từ chối DOCTYPE, `forbid_entities=True` từ chối khai báo entity, `forbid_external=True` từ chối tham chiếu external entity.
- `len(xml_bytes)` giới hạn lượng dữ liệu được đưa vào parser. Khi đọc từ HTTP/socket/file lớn, cần giới hạn **ngay trong lúc đọc**, tránh đã nạp toàn bộ body vào RAM mới kiểm tra.
- Sau parse, code giới hạn **cấu trúc**, không để XML tùy ý tự biến thành một object cập nhật database.
- `customerId` vẫn phải được kiểm tra quyền sử dụng với danh tính người gọi trước khi đặt hàng. Parser an toàn không chứng minh người gửi sở hữu ID.
- Ví dụ dùng XML không namespace để dễ theo dõi. Với XML dùng namespace, cần định nghĩa namespace URI được phép và kiểm tra bằng chính mô hình namespace mà parser cung cấp; không đơn giản so tên tag có prefix bằng chuỗi.
- Đối với file XML rất lớn hoặc stream dài, cần thiết kế xử lý theo luồng, giới hạn số node/độ sâu và quota phù hợp. Chỉ giới hạn 64 KiB trong ví dụ không bao quát mọi sản phẩm.

**Không tự tin rằng mọi XML parser ở mọi runtime đều an toàn mặc định.** Kiểm tra rõ thư viện, phiên bản, API và cấu hình với test có chủ đích.

## 6. XML schema validation cũng phải được khóa tài nguyên ngoài

XSD giúp xác định cấu trúc được phép: root, namespace, kiểu dữ liệu, phần tử bắt buộc, số lần lặp và nhiều ràng buộc cú pháp. Nhưng schema validator có thể có cơ chế **import/include** schema khác. Nếu schema do client chỉ định hoặc validator tự tải file/URL tùy ý, bạn có thể tạo thêm một đường đọc tài nguyên ngoài dù parser đầu vào đã cấm XXE.

Với Java, nên dùng **XSD tin cậy do ứng dụng đóng gói** thay vì tin `xsi:schemaLocation` từ tài liệu đầu vào:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import javax.xml.transform.stream.StreamSource;

// trustedSchemaSource do ứng dụng kiểm soát, không lấy URL từ client.
SchemaFactory schemaFactory =
    SchemaFactory.newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI);

schemaFactory.setFeature(
    XMLConstants.FEATURE_SECURE_PROCESSING, true
);
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Schema trustedSchema =
    schemaFactory.newSchema(trustedSchemaSource);

Validator validator = trustedSchema.newValidator();
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

// Validate từ nguồn do ứng dụng quản lý theo pipeline an toàn.
// Nếu dùng DOMSource, Document đầu vào phải đã được parse an toàn.
validator.validate(new StreamSource(validatedInputStream));
```

Đoạn mã minh họa vị trí đặt chính sách, với `trustedSchemaSource` và `validatedInputStream` là giá trị do ứng dụng chuẩn bị. **Không diễn giải `validatedInputStream` là dữ liệu đã an toàn chỉ vì tên biến**: nếu validator đọc XML trực tiếp từ stream, phải xác minh cách validator và parser bên trong xử lý DTD/external entity. Một lựa chọn dễ kiểm soát hơn là parse an toàn bằng parser đã cấu hình, sau đó validate từ `DOMSource` của tài liệu đã parse, đồng thời khóa tài nguyên ngoài của `SchemaFactory` và `Validator`.

XSD không tự thực hiện authorization hay chống SQL/XPath injection. Sau validate schema, tiếp tục kiểm tra logic nghiệp vụ và sử dụng API an toàn tại điểm tiêu thụ.

## 7. XPath: tránh injection sau khi parse

Giả sử hệ thống cần chọn một `<item>` có thuộc tính `sku` trong XML:

```xml
<order>
  <item sku="P-01">Bàn</item>
  <item sku="P-02">Ghế</item>
</order>
```

Đừng tạo XPath bằng cách nối `sku` từ request:

```python
# Không an toàn: sku có thể làm thay đổi biểu thức XPath.
expression = "//item[@sku='" + sku + "']"
```

Nếu dùng một thư viện XPath hỗ trợ biến, hãy giữ biểu thức cố định và truyền giá trị vào biến:

```python
from lxml import etree

# 'root' phải có nguồn từ bước parse XML đã được cấu hình
# an toàn và đã được kiểm tra cho dữ liệu của ứng dụng.
lookup = etree.XPath(".//item[@sku=$wanted_sku]")
items = lookup(root, wanted_sku=sku)
```

Trong ví dụ, `sku` được dùng như **giá trị biến**, không trở thành toán tử hoặc dấu phân cách của XPath. Nếu API cho phép người dùng chọn **tên phần tử hoặc tên thuộc tính** (không bind trực tiếp như biến trong nhiều công cụ), hãy ánh xạ đầu vào sang một **allowlist tên cố định**.

**Chú ý:** sử dụng `lxml.etree.XPath` không tự làm an toàn bước parse. Khi nhận XML bên ngoài bằng lxml, cần parser cấu hình chặt (ví dụ `resolve_entities=False`, `load_dtd=False`, `no_network=True`, không bật `huge_tree`), giới hạn nguồn đầu vào và kiểm thử hành vi của thư viện. `no_network=True` chỉ xử lý truy cập mạng; riêng nó không ngăn mọi khả năng đọc tệp cục bộ. Nếu không cần lxml, có thể dùng parser an toàn khác và chỉ sử dụng những API chọn node phù hợp với nhu cầu.

### XPath khác XSLT

- **XPath** là ngôn ngữ chọn node/tính giá trị trong XML; rủi ro injection xuất hiện khi nối input vào biểu thức.
- **XSLT** là ngôn ngữ biến đổi XML, có cơ chế include/import, extension và truy cập tài nguyên tùy engine. Nếu ứng dụng nhận stylesheet do người dùng gửi hoặc cho phép hàm đọc tài liệu ngoài, phải đánh giá chính sách thực thi như đối với **mã không tin cậy**.

Một XPath cố định không thay việc kiểm tra quyền trên đối tượng tìm được. Ví dụ chọn được `orderId` trong XML không chứng minh người gọi được phép sửa đơn hàng đó.

## 8. Tạo XML đầu ra bằng API thay vì nối chuỗi

XML parser an toàn bảo vệ **đầu vào**. Khi **tạo XML** từ dữ liệu người dùng, nối chuỗi có thể làm dữ liệu tự trở thành tag, attribute hoặc các thành phần cú pháp XML khác.

Ví dụ lỗi:

```js
// Không an toàn: giá trị từ client được ghép thành XML markup.
const xml = "<message><text>" + userText + "</text></message>";
```

Nếu `userText` chứa ký tự `<`, `&` hoặc chuỗi thẻ đóng, XML đầu ra có thể sai cú pháp hoặc có cấu trúc khác dự kiến. Hãy dùng API tạo element/text node hoặc serializer chuẩn:

```java
import org.w3c.dom.Document;
import org.w3c.dom.Element;

Document doc = secureFactory.newDocumentBuilder().newDocument();

Element message = doc.createElement("message");
Element text = doc.createElement("text");

// setTextContent giữ giá trị là nội dung text node.
// Serializer XML sẽ escape ký tự đặc biệt khi xuất tài liệu.
text.setTextContent(userText);

message.appendChild(text);
doc.appendChild(message);
```

Giả định `secureFactory` đã được cấu hình theo chính sách của ứng dụng. Khi serializing/transforming ra XML/HTML, tiếp tục kiểm tra các cài đặt transformer và quyền truy cập tài nguyên ngoài; **XML escaping** khác **HTML output encoding** và khác **SQL parameterization**.

Nếu người dùng được phép soạn một phần XML có cấu trúc, hãy định nghĩa schema/phạm vi phần tử cho phép, parse đoạn đó bằng parser an toàn rồi ghép theo DOM/API đã kiểm soát. Không xem nó là string text thông thường rồi tự ghép thẳng vào một tài liệu lớn.

## 9. Cách chọn API parser theo bài toán

| Nhu cầu | API thường gặp | Điểm bảo mật cần chú ý |
|---|---|---|
| Tài liệu nhỏ, cần truy cập nhiều node | DOM (Java `DocumentBuilderFactory`, Python ElementTree) | Dễ thao tác cây; cần giới hạn kích thước/độ sâu vì toàn bộ cấu trúc ở RAM. |
| Dòng dữ liệu lớn, đọc sự kiện | SAX | Cần khóa external entity/DTD cho SAX factory và giới hạn trạng thái do handler tích lũy. |
| Đọc tuần tự, cần kiểm soát khi nào xử lý | StAX / pull parser | Cần kiểm tra `SUPPORT_DTD`, external entities, giới hạn và provider thực tế. |
| XML từ nguồn không tin cậy trong Python | `defusedxml` trên các parser được hỗ trợ | Đặt `forbid_dtd/entities/external` theo yêu cầu; kết hợp giới hạn tài nguyên/schema. |
| XML theo schema cố định | XSD validator với schema do ứng dụng kiểm soát | Khóa import/include và nguồn tài nguyên ngoài, validate sau parse an toàn. |
| Trích xuất node | XPath hoặc API duyệt DOM | Dùng biến để bind giá trị, allowlist trường truy vấn, kiểm tra quyền node kết quả. |
| Biến đổi nội dung | XSLT | Không nhận stylesheet tùy ý nếu không có sandbox/chính sách; khóa include/import/document và extension theo engine. |
| Gửi XML đi | DOM builder + serializer chuẩn | Tạo text/attribute bằng API thay vì nối chuỗi; bảo vệ riêng khi output vào HTML. |

**Một cấu hình “an toàn” không tự lan từ thành phần này sang thành phần khác.** Nếu pipeline gồm SAX → XSD → XSLT → XPath, từng thành phần phải được kiểm tra quyền và khả năng truy cập tài nguyên ngoài của riêng nó.

## 10. Kiểm thử parser ở runtime thật

Test nên chạy tại **điểm vào API** và cả tầng parser. Hãy dùng dữ liệu kiểm thử, tệp vô hại và dịch vụ đích được kiểm soát trong môi trường được phép. Mục tiêu là xác minh parser **từ chối hoặc vô hiệu hóa** tính năng nguy hiểm, không chỉ trả về thông báo lỗi chung.

| Nhóm test | Dữ liệu/điều kiện thử | Kỳ vọng |
|---|---|---|
| XML hợp lệ | Tài liệu đúng schema | Parse thành công, tạo đúng dữ liệu. |
| XML sai cú pháp | Thiếu thẻ đóng hoặc escape lỗi | Bị từ chối có kiểm soát, không lộ stack trace. |
| DOCTYPE | Input khai báo DTD nội bộ | Bị từ chối nếu chính sách cấm DTD. |
| External file entity | Entity tham chiếu tệp test nội bộ | Không đọc tệp, không đưa nội dung tệp vào kết quả. |
| External network entity | Entity tham chiếu endpoint test do nhóm kiểm soát | Không có request mạng từ parser. |
| External parameter entity | DTD dùng parameter entity ngoài | Không resolve hoặc tải tài nguyên. |
| Entity expansion | Entity lồng nhau với quy mô kiểm thử nhỏ | Parser từ chối DTD; không tiêu tốn tài nguyên bất thường. |
| XInclude | XML có XInclude reference | Không tự tải nội dung ngoài khi không bật tính năng. |
| XSD import/include | Schema tham chiếu file/URL không có trong allowlist | Validator không tự đọc tài nguyên ngoài. |
| XSLT import/document | Transform có cơ chế đọc tài nguyên ngoài | Bị cấm theo chính sách transformer. |
| XPath input | Giá trị tên có dấu nháy hoặc cú pháp XPath | Vẫn là giá trị biến, không đổi biểu thức truy vấn. |
| Namespace | Prefix khác nhưng URI đúng; URI lạ | Parse theo namespace URI và schema, không tin prefix đơn thuần. |
| Trùng phần tử | Hai `customerId` trong document | Schema/validation xử lý theo chính sách; không tự lấy ngẫu nhiên. |
| Tài liệu quá lớn/sâu | Body lớn, nhiều node/attribute | Giới hạn tài nguyên có hiệu lực, không treo tiến trình. |
| Quyền truy cập | XML đề cập ID của người khác | Bị từ chối ở tầng authorization. |

### Các điểm phải quan sát khi test

1. **Kết quả HTTP**: trả lỗi phù hợp (`400` cho XML sai cú pháp hoặc vi phạm hợp đồng, `413` cho body vượt giới hạn, `415` khi không hỗ trợ XML, hoặc mã nghiệp vụ thích hợp).
2. **Side effect**: không có tệp nào bị đọc/ghi trái phép, không có HTTP request ra ngoài do parser, không có bản ghi bị thay đổi trước khi validation hoàn tất.
3. **Tài nguyên**: thời gian parse, CPU, RAM và số lượng node có nằm trong giới hạn thực tế không.
4. **Log**: không ghi tràn toàn bộ XML có dữ liệu nhạy cảm; không trả đường dẫn file, nội dung tệp hoặc stack trace nội bộ cho client.
5. **Đường đi thực**: test có reverse proxy, framework, provider JAXP và những bước XSD/XSLT đúng như môi trường triển khai, bởi unit test parser riêng có thể bỏ sót khác biệt cấu hình.

## 11. Tình huống thực hành: API nhập đơn hàng XML

Một hệ thống nhận XML từ đối tác để tạo đơn hàng:

```xml
<?xml version="1.0"?>
<order>
  <accountId>account-999</accountId>
  <productId>p-123</productId>
  <quantity>2</quantity>
  <comment>Giao trước 17:00</comment>
</order>
```

Giả định API được phép nhận XML từ những đối tác có tài khoản được cấp quyền.

**Hãy phân tích:**

1. Nếu đối tác gửi thêm DTD có external entity, parser phải làm gì?
2. Có thể tin `accountId` trong XML để quyết định chủ sở hữu đơn hàng hay không?
3. Nếu `comment` chứa `<` dưới dạng entity XML, parser có nên từ chối mọi ký tự `<` trong nội dung nghiệp vụ không?
4. Nếu service dùng `productId` để truy vấn SQL, cần biện pháp chống injection nào?
5. Nếu hiển thị `comment` trong trang quản trị, ứng dụng phải làm gì để không gây XSS?
6. Nếu hệ thống yêu cầu đối tác ký số XML, có thể chỉ cần chữ ký hợp lệ để cho phép ghi bất kỳ `accountId` nào không?
7. Nếu XSD được gửi kèm URL do đối tác đề xuất, có nên cho server tự truy xuất URL schema đó không?

**Gợi ý trả lời:** từ chối DTD/entity theo chính sách; xác minh danh tính đối tác và ánh xạ/quyền của account ở backend; text XML hợp lệ có thể chứa các ký tự đặc biệt sau khi parse, nhưng cần output encoding khi hiển thị; dùng parameterized SQL; không đưa comment trực tiếp vào HTML markup; kiểm tra chữ ký theo đúng giao thức và đúng phần tử được sử dụng nhưng vẫn phải phân quyền; dùng XSD được quản lý/kiểm soát tại server thay vì tự tải schema ngoài.

## 12. Checklist review API nhận XML

- [ ] Xác định XML đến từ đâu, endpoint nào nhận và giới hạn byte/thời gian cụ thể.
- [ ] Có parser API/thư viện được duy trì; cấu hình trên đúng provider/runtime thực.
- [ ] Cấm DOCTYPE/DTD khi không cần; vô hiệu hóa external general/parameter entities và external DTD.
- [ ] Tắt XInclude và các tính năng mở rộng không dùng; không bật lại chỉ để vượt qua lỗi parse.
- [ ] Khóa truy cập tài nguyên ngoài của parser, validator XSD và transformer XSLT theo từng thành phần.
- [ ] Lỗi không hỗ trợ thiết lập bảo mật khiến pipeline thất bại an toàn (fail closed).
- [ ] Có giới hạn kích thước/độ sâu/số node hoặc cơ chế streaming khi phù hợp.
- [ ] Schema và namespace được kiểm tra theo hợp đồng; chống field trùng, field lạ và dữ liệu sai kiểu.
- [ ] Identity và authorization được xác minh độc lập với XML nhận vào.
- [ ] XPath dùng biến hoặc cấu trúc cố định; XML output được tạo bằng builder/serializer thay cho nối chuỗi.
- [ ] SQL/NoSQL, shell, LDAP/XPath, template, HTML/XSS và prompt AI được bảo vệ tại từng sink nếu dữ liệu XML được dùng ở đó.
- [ ] Test có DTD, XXE file/network, entity expansion, XInclude, XSD/XSLT external resource, XPath injection và giới hạn tài nguyên.
- [ ] Kiểm tra log và side effect, đặc biệt trong pipeline XML nhiều bước và ứng dụng có chữ ký XML.

## Ghi nhớ

**XML parser an toàn là API được cấu hình để đọc dữ liệu XML trong giới hạn, không tự thực hiện các hành động mà dữ liệu không tin cậy yêu cầu.** Mặc định hãy cấm DTD/entity ngoài, tắt cơ chế lấy tài nguyên không cần thiết, kiểm soát tài nguyên và xác minh cấu hình trên runtime thật. Sau khi parse, XML vẫn là **dữ liệu chưa được tin cậy về nghiệp vụ và quyền truy cập**: phải validate schema, kiểm tra authorization, dùng XPath có biến, query tham số hóa và output encoding đúng ngữ cảnh. Đây là cách giữ nội dung XML ở vai trò dữ liệu thay vì để nó trở thành nguồn lệnh, truy vấn hoặc cú pháp thực thi không mong muốn.
