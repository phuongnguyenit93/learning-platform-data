# XPath sau parse: bảo vệ truy vấn XML sau khi phân tích cú pháp an toàn

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **giai đoạn parse XML** với **giai đoạn đánh giá XPath** và nêu rõ tại sao chống **XML External Entity (XXE)** không đồng nghĩa chống **XPath injection**.
2. Nhận diện các nguồn XML không tin cậy từ HTTP, tệp tải lên, message queue, SOAP, SAML, cấu hình, database và tích hợp bên thứ ba.
3. Thiết lập parser theo chính sách **không xử lý DTD/external entities nếu nghiệp vụ không cần**, ngăn truy cập tài nguyên ngoài ý định và giới hạn kích thước/tài nguyên.
4. Giữ **XPath expression** do ứng dụng định nghĩa; truyền dữ liệu động qua **variable binding** hoặc lọc bằng API trên cây XML thay vì ghép chuỗi biểu thức.
5. Viết ví dụ Python với `defusedxml.ElementTree`, `lxml.etree.XPath` và Java với JAXP `DocumentBuilderFactory`, `XPathVariableResolver`.
6. Xử lý namespace, kiểu dữ liệu, sự khác biệt của XPath 1.0/2.0/3.x, các phần cấu trúc XPath phải dùng allowlist và giới hạn phạm vi truy vấn.
7. Kiểm soát **quyền trên tài liệu/nút XML**, tính duy nhất của kết quả, dữ liệu bí mật, cache, tài nguyên tính toán và xử lý lỗi.
8. Xây dựng ma trận kiểm thử gồm parser XXE, XPath predicate injection, namespace, dữ liệu đa tenant, kết quả bất thường và các chức năng hậu xử lý như XInclude/XSLT.

## 1. “XPath sau parse” nằm ở đâu trong luồng xử lý?

XML (*eXtensible Markup Language*) lưu trữ dữ liệu dưới dạng phần tử, thuộc tính và text có cấu trúc. Một ứng dụng có thể nhận XML, tạo cây DOM/ElementTree, sau đó dùng XPath để tìm nút hoặc kiểm tra một điều kiện.

Ví dụ đầu vào:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<directory>
  <users>
    <user id="u-101" tenant="a" active="true">
      <name>An</name>
    </user>
    <user id="u-102" tenant="b" active="true">
      <name>Bình</name>
    </user>
  </users>
</directory>
```

Ứng dụng muốn tìm một `user` theo `id`. Có hai bước diễn giải khác nhau:

```mermaid
flowchart TD
    A["HTTP / file / queue: XML bytes"] --> B["Giới hạn kích thước và loại nguồn"]
    B --> C["XML parser với policy chống DTD/XXE"]
    C --> D["Cây XML / DOM"]
    E["Client input: userId"] --> F["Parse kiểu, độ dài, kiểm tra quyền"]
    D --> G["XPath evaluator"]
    H["XPath source cố định của ứng dụng"] --> G
    F --> I["XPath variable binding"]
    I --> G
    G --> J["Node-set / scalar result"]
    J --> K["Kiểm tra số lượng, tenant, quyền và output"]
```

**Giai đoạn 1 — XML parse:** bytes được chuyển thành cây. Parser có thể gặp DTD, entity declarations, external references, namespace hoặc những đặc điểm XML khác.

**Giai đoạn 2 — XPath evaluation:** một **expression** được dùng để chọn dữ liệu trên cây đã parse. Nếu ứng dụng nối giá trị từ client vào expression, nó có thể vô tình cho client điều khiển cú pháp truy vấn.

Hai giai đoạn phải được bảo vệ **độc lập**:

- Parser an toàn với XXE **không tự** ngăn một XPath predicate bị chèn toán tử.
- XPath đã bind biến đúng cách **không tự** ngăn parser xử lý external entity trước đó.
- Cả hai điều trên cũng **không** kiểm tra quyền user với tài liệu/nút được truy xuất.

Đây là nội dung cốt lõi của bài **XPath sau parse** trong chương *XML và XXE* thuộc module phòng chống injection.

## 2. Bốn ranh giới tin cậy cần giữ

| Ranh giới | Dữ liệu đầu vào | Khi nào phát sinh rủi ro? | Phòng vệ trọng tâm |
| --- | --- | --- | --- |
| **XML bytes → parser** | XML từ request, file, service | DTD, entity, network/file resolution, resource abuse | Parser hardening, cấm DTD/XXE, giới hạn tài nguyên |
| **Application value → XPath source** | ID, username, điều kiện lọc | Nối chuỗi khiến value thành operator/predicate | XPath cố định + variable binding |
| **XPath result → tài nguyên nghiệp vụ** | Node-set, giá trị text | Trả nút khác tenant, nhiều kết quả, tiết lộ bí mật | Authorization, scope, cardinality và schema checks |
| **Result → sink tiếp theo** | Text/XML lấy từ tài liệu | Dữ liệu được ghép vào HTML, SQL, shell, template | Output encoding hoặc parameterization theo sink |

Một tính năng “đăng nhập bằng XML” còn có ranh giới riêng về xác thực mật khẩu. XPath tìm được một nút `user` không chứng minh người dùng đã đăng nhập hợp lệ. Bài này tập trung vào **đọc/đánh giá XPath**, không dùng XPath như phương tiện thay thế cơ chế xác thực hoặc phân quyền.

## 3. XXE xảy ra trước khi XPath chạy

Một tài liệu XML có thể chứa DTD và entity declarations. Tùy parser, cấu hình và ngữ cảnh, một external entity có thể được dùng để yêu cầu parser truy cập **tài nguyên cục bộ hoặc URL bên ngoài** khi xây cây XML.

Ví dụ cấu trúc DTD mang tính minh họa, không tham chiếu file thật:

```xml
<!DOCTYPE directory [
  <!ENTITY example "giá trị được định nghĩa trong DTD">
]>
<directory>
  <note>&example;</note>
</directory>
```

Ngay cả internal entity cũng nhắc chúng ta rằng parser có thể làm nhiều việc hơn việc tạo node từ tag. **XXE** nói riêng liên quan đến các entity/reference external và cách parser resolve chúng; entity expansion cực lớn còn có thể gây tiêu thụ tài nguyên. Nếu XML được dùng chỉ để trao đổi dữ liệu nghiệp vụ thông thường, cách an toàn nhất thường là **từ chối DTD**, tắt external entity resolution và không bật tính năng tự truy cập network/file.

Những cấu hình phải được rà soát bao gồm:

- **DOCTYPE/DTD:** có cần cho use case này không? Nếu không, từ chối.
- **External general và parameter entities:** không cho parser resolve nếu không có nhu cầu đặc biệt.
- **External DTD loading/validation:** không tự tải tài nguyên ngoài.
- **XInclude:** không tự theo include sang file/URL ngoài phạm vi.
- **Schema validation:** không tự tải remote schema từ `schemaLocation` nếu chưa có catalog/trust policy.
- **XSLT:** không cho stylesheet/user expressions tùy ý dùng hàm đọc tài liệu hoặc mở file/network.
- **Entity expansion / document depth:** giới hạn bytes, số node, độ sâu và thời gian xử lý.

**Lưu ý chính xác:** API tên `no_network=True` thường chỉ hạn chế network; nó **không phải bằng chứng độc lập** rằng mọi file cục bộ hoặc mọi resolver đều bị cấm. Cần phối hợp các cờ phù hợp, từ chối DTD khi không cần và kiểm thử chính parser/version đang triển khai.

## 4. XPath injection: lỗi xuất hiện ở query source, không phải XML bytes

Giả sử ứng dụng muốn chọn nút:

```xpath
/directory/users/user[@id='u-101']
```

Lập trình viên tạo expression bằng cách ghép `userId` vào chuỗi:

```python
# KHÔNG AN TOÀN: user_id có thể đến từ request.
expression = "/directory/users/user[@id='" + user_id + "']"
matches = xml_root.xpath(expression)
```

Với giá trị thông thường `u-101`, expression chọn đúng nút. Nhưng nếu input không phải ID hợp lệ mà chứa **dấu nháy và toán tử XPath**, cấu trúc predicate có thể bị thay đổi.

Ví dụ khái niệm chỉ minh họa sự thay đổi ngữ nghĩa:

```text
Input dự kiến:
  u-101

Expression:
  /directory/users/user[@id='u-101']

Input ngoài hợp đồng:
  nobody' or 'a'='a

Expression sau nối chuỗi:
  /directory/users/user[@id='nobody' or 'a'='a']
```

Trong XPath 1.0, vế `'a'='a'` là đúng, có thể khiến predicate chọn nhiều nút hơn ý định. Đây là **XPath injection**, dù XML parser đã được cấu hình chống XXE.

Không cần tạo shell command hay thay đổi XML bytes. Dữ liệu đã được dùng ở **sai vị trí ngữ pháp**: thay vì là string value so sánh với `@id`, nó trở thành một phần expression được parser XPath diễn giải.

### Bản chất lỗi

- `xml_root.xpath(...)` nhận **ngôn ngữ biểu thức**.
- `user_id` đáng lẽ chỉ là **giá trị**.
- Nối chuỗi cho phép `user_id` thay đổi cú pháp.
- XML parse an toàn chỉ bảo vệ giai đoạn trước; không kiểm tra expression là do ai quyết định.

**Không sửa bằng cách chỉ thay dấu nháy hoặc xóa vài ký tự.** XPath có literal, operator, function và nhiều cú pháp theo phiên bản; giải pháp chính là **binding**.

## 5. Nguyên tắc đúng: expression cố định, value được bind

Một truy vấn an toàn cần giữ nguyên phần source XPath:

```xpath
/directory/users/user[@id=$target_id]
```

Dữ liệu động được truyền riêng dưới tên biến `target_id`. Engine diễn giải **expression source do ứng dụng kiểm soát** rồi dùng giá trị biến để so sánh, không parse nội dung biến như XPath code.

```text
Application-owned XPath source:
  /directory/users/user[@id=$target_id]

Bound value:
  target_id = "nobody' or 'a'='a"

Meaning:
  Tìm @id có giá trị literal đúng bằng chuỗi trên,
  KHÔNG thêm toán tử or vào predicate.
```

Đây tương tự nguyên tắc **parameterized SQL**, nhưng **XPath và SQL có API, grammar và kiểu dữ liệu riêng**. Không thể dùng JDBC `PreparedStatement` để bind XPath; phải dùng **variable mechanism của XPath evaluator cụ thể** hoặc dùng một API duyệt cây mà không phải tạo expression động.

Nếu thư viện XPath đang dùng **không hỗ trợ bind variable**, lựa chọn tốt hơn là **truy vấn cố định và lọc giá trị bằng code**, hoặc đổi sang thư viện hỗ trợ binding; tránh tự viết một hàm “escapeXPath()” dùng ở mọi ngữ cảnh.

## 6. Python: parse an toàn rồi lọc bằng ElementTree

Khi chỉ cần đi qua một cây XML nhỏ và so sánh thuộc tính, không nhất thiết cần một XPath engine đầy đủ. Ví dụ dùng thư viện `defusedxml` để từ chối DTD/entity theo chính sách, sau đó dùng một **đường chọn nút cố định** và so sánh chuỗi bằng Python.

```python
from defusedxml import ElementTree as SafeET

MAX_XML_BYTES = 256 * 1024

def find_user_name(xml_bytes: bytes, user_id: str) -> str | None:
    if not isinstance(xml_bytes, bytes) or len(xml_bytes) > MAX_XML_BYTES:
        raise ValueError("XML không hợp lệ hoặc quá lớn")
    if not isinstance(user_id, str) or not (1 <= len(user_id) <= 64):
        raise ValueError("user_id không hợp lệ")

    # Mẫu này không cho phép DTD/entities vì nghiệp vụ không cần.
    root = SafeET.fromstring(
        xml_bytes,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True,
    )
    if root.tag != "directory":
        raise ValueError("Sai tài liệu XML")

    # Chuỗi XPath-like dưới đây là hằng ứng dụng; input không được ghép vào.
    users = root.findall("./users/user")
    matches = [node for node in users if node.get("id") == user_id]

    if len(matches) != 1:
        raise ValueError("Không tìm thấy hoặc không duy nhất")
    return matches[0].findtext("name")
```

**Vì sao mẫu này giảm injection?**

1. `fromstring` tạo cây từ XML bằng parser chống các tính năng DTD/entity bị cấm trong policy; không dùng parse thông thường rồi mới dựa vào XPath để “lọc XXE”.
2. `root.findall("./users/user")` sử dụng đường dẫn cố định; user không được chọn operator hoặc node name.
3. So sánh `node.get("id") == user_id` là **so sánh dữ liệu Python**, không diễn giải `user_id` như expression source.
4. Số lượng kết quả được kiểm tra; nếu tài liệu có hai `user` trùng ID, không lặng lẽ lấy nút đầu.
5. Kết quả là **text từ nguồn XML**; khi trả vào HTML vẫn phải output-encode đúng context.

`defusedxml.ElementTree` có phạm vi query hạn chế so với XPath engine đầy đủ. Nếu nghiệp vụ cần namespace/functions và variable binding đầy đủ, có thể dùng một engine như `lxml` với cấu hình parser được đánh giá cẩn thận. **Không parse một lần bằng thư viện an toàn rồi chuyển raw XML sang một parser không được cấu hình an toàn**.

**Giới hạn:** Ví dụ chưa có principal/tenant. Caller phải xác minh người dùng có quyền trên tài liệu và user record trước khi trả tên; chỉ kiểm tra `user_id` đúng định dạng không phải authorization.

## 7. Python lxml: parse XML với policy hạn chế

`lxml.etree` có XPath 1.0 và cơ chế truyền biến vào expression. Trước khi sử dụng XPath, cần cấu hình chính quá trình parse.

Ví dụ minh họa một tài liệu XML nghiệp vụ **không cần DTD, entity hoặc network**:

```python
from lxml import etree

MAX_XML_BYTES = 256 * 1024

def parse_directory(xml_bytes: bytes):
    if not isinstance(xml_bytes, bytes) or len(xml_bytes) > MAX_XML_BYTES:
        raise ValueError("XML sai kiểu hoặc vượt giới hạn")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        dtd_validation=False,
        attribute_defaults=False,
        no_network=True,
        huge_tree=False,
        recover=False,
    )
    root = etree.fromstring(xml_bytes, parser=parser)

    # Bài toán không cần DTD: reject toàn bộ tài liệu có DOCTYPE.
    if root.getroottree().docinfo.doctype:
        raise ValueError("DTD không được phép")
    if root.tag != "directory":
        raise ValueError("Sai root element")
    return root
```

Mục đích của từng thiết lập:

| Thiết lập | Ý nghĩa | Giới hạn cần nhớ |
| --- | --- | --- |
| `resolve_entities=False` | Không tự thay entity references thành nội dung theo đường xử lý này | Không thay chính sách cấm DTD hoặc mọi resolver |
| `load_dtd=False` | Không yêu cầu tải DTD phục vụ parse | Không phải mọi tính năng external resource đều là DTD |
| `dtd_validation=False` | Không bật xác thực DTD | Cần cơ chế validation khác nếu nghiệp vụ đòi |
| `attribute_defaults=False` | Không lấy default attributes từ DTD | Không thay XML schema policy |
| `no_network=True` | Hạn chế truy cập mạng từ parser | **Không tự chặn truy cập file cục bộ** ở mọi đường |
| `huge_tree=False` | Không nới các giới hạn bảo vệ dành cho cây lớn | Vẫn cần byte/time/node quotas |
| `recover=False` | Không cố phục hồi XML lỗi theo cách làm mờ đầu vào | Không thay kiểm tra schema/authorization |
| Kiểm tra `doctype` | Từ chối tài liệu có DTD theo hợp đồng | Chỉ diễn ra sau parse; cần phối hợp parser hardening và limits |

**Thận trọng triển khai:** Parser/resolver behavior phụ thuộc phiên bản `lxml`/libxml2 và các extension được dùng. Nên kiểm tra tài liệu của version đang triển khai, test chặn DTD/external resource và tránh đăng ký custom resolver cho phép mở file/network. Nếu yêu cầu là **cấm DTD một cách nghiêm ngặt từ trước khi parse**, hãy cân nhắc một parser/API có hỗ trợ chế độ từ chối DTD ở tầng parse như ví dụ `defusedxml` hoặc cấu hình tương ứng được xác minh; kiểm tra `doctype` sau parse không tự loại bỏ mọi rủi ro tiêu thụ tài nguyên trong giai đoạn đầu.

## 8. Python lxml: XPath compiled với variable binding

Sau khi XML được parse theo chính sách, dùng XPath **hằng** và bind `user_id`:

```python
from lxml import etree

FIND_USER = etree.XPath(
    "/directory/users/user[@id=$target_id]",
    smart_strings=False,
)

def lookup_user(xml_bytes: bytes, user_id: str):
    if not isinstance(user_id, str) or not (1 <= len(user_id) <= 64):
        raise ValueError("user_id sai kiểu hoặc độ dài")

    root = parse_directory(xml_bytes)
    nodes = FIND_USER(root, target_id=user_id)

    if len(nodes) != 1:
        raise ValueError("User ID không tồn tại hoặc trùng lặp")
    node = nodes[0]
    return {
        "id": node.get("id"),
        "name": node.findtext("name"),
        "tenant": node.get("tenant"),
    }
```

**Điểm bảo vệ ở câu lệnh thực thi:**

- `FIND_USER` là XPath source cố định, được định nghĩa trong code.
- `$target_id` là **variable reference** trong expression.
- `target_id=user_id` đưa giá trị đến XPath evaluator qua binding; dấu nháy và toán tử trong chuỗi không trở thành cú pháp XPath.
- `smart_strings=False` là một lựa chọn về kiểu string result/lifecycle trong lxml, **không phải cơ chế chống injection**.
- `len(nodes) == 1` kiểm tra cardinality; “lấy phần tử đầu tiên” khi có nhiều kết quả có thể tạo nhầm đối tượng.

**Không kết luận hàm trên đã phân quyền.** Nó trả thuộc tính `tenant` như data; service phải kiểm tra caller có quyền với tài liệu và với bản ghi tương ứng trước khi trả. Một record thuộc tenant B không thể đọc chỉ vì XPath đã bind an toàn.

### Khi đầu vào cố ý giống XPath code

Giả sử `user_id = "nobody' or 'a'='a"`. Với code ghép chuỗi ở mục 4, nó có thể làm thay đổi predicate. Với `FIND_USER(..., target_id=user_id)`, engine tìm **một thuộc tính `@id` bằng đúng chuỗi literal** đó. Nếu không có user nào như vậy, kết quả rỗng.

Điều này minh họa **code/data separation** — không phải tuyên bố mọi đường truy vấn XPath trong ứng dụng đã được bảo vệ chỉ bởi một lần bind.

## 9. Java JAXP: làm cứng DocumentBuilderFactory

Trên JVM, `DocumentBuilderFactory` và các XML parser provider có thể hỗ trợ nhiều tính năng khác nhau. Với luồng XML nghiệp vụ không dùng DTD, một cấu hình phòng vệ điển hình:

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public final class SecureXmlInput {
    public static Document parse(byte[] xml) throws Exception {
        if (xml == null || xml.length > 256 * 1024) {
            throw new IllegalArgumentException("XML quá lớn hoặc rỗng");
        }

        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        // Từ chối DTD; các cờ còn lại là phòng vệ nhiều lớp.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl", true
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities", false
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities", false
        );
        factory.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        return builder.parse(new ByteArrayInputStream(xml));
    }
}
```

**Không sao chép code mà bỏ qua hành vi provider:** Một số feature/property có thể không được hỗ trợ bởi XML parser cụ thể. Với một yêu cầu bảo mật **bắt buộc**, nếu việc đặt tính năng bảo vệ thất bại, ứng dụng phải **fail closed**, không âm thầm bắt exception rồi parse bằng cấu hình mặc định.

Cũng cần:

- Giới hạn **bytes từ HTTP trước khi đưa vào parser**, không chỉ `byte[].length` nếu upstream đã đọc và buffer không giới hạn.
- Kiểm soát charset, content type, schema/shape và các trường được phép, không tin mọi XML well-formed là hợp lệ.
- Kiểm tra parser JAXP thực tế/đường dependency trong runtime; không tự suy luận mọi provider áp cùng default.
- Nếu sau này chạy `SchemaFactory`, `TransformerFactory`, SAX/StAX hoặc XInclude, **cấu hình bảo vệ riêng cho những bộ xử lý đó**; cờ ở `DocumentBuilderFactory` không tự lan sang tất cả.
- Không bật tính năng mở external resources chỉ để “chạy được dữ liệu cũ” mà chưa có threat model và catalog được kiểm soát.

## 10. Java JAXP: XPathVariableResolver giữ source cố định

Sau khi có một `Document` được tạo an toàn, JAXP `XPath` hỗ trợ **XPathVariableResolver** để cung cấp giá trị. Ví dụ đơn giản, không dùng global context có thể chia sẻ giữa request:

```java
import javax.xml.XMLConstants;
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class SecureXPathQuery {
    public static NodeList findById(Document doc, String userId)
            throws Exception {
        if (userId == null || userId.length() < 1 || userId.length() > 64) {
            throw new IllegalArgumentException("userId không hợp lệ");
        }

        XPathFactory factory = XPathFactory.newInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        XPath xpath = factory.newXPath();

        xpath.setXPathVariableResolver((QName name) -> {
            if (name.getNamespaceURI().isEmpty()
                    && name.getLocalPart().equals("targetId")) {
                return userId;
            }
            throw new IllegalArgumentException("XPath variable lạ");
        });

        XPathExpression expr = xpath.compile(
            "/directory/users/user[@id=$targetId]"
        );
        return (NodeList) expr.evaluate(doc, XPathConstants.NODESET);
    }
}
```

Các điểm cần kiểm chứng:

1. `"/directory/users/user[@id=$targetId]"` là source **do ứng dụng xác định**, không được nối `userId` vào.
2. Resolver trả về `String` cho biến `$targetId`, giữ input ở vai trò value.
3. `XPath`/resolver được tạo cho **một lời gọi**, giảm rủi ro rò dữ liệu giữa request/tenant và vấn đề thread-safety; không mặc định mọi provider thread-safe.
4. Feature secure processing là defense in depth, **không thay quyền truy cập tài liệu**, quy tắc kết quả hoặc kiểm soát các extension functions của provider.
5. Nếu `setFeature` không được hỗ trợ ở một runtime mà hệ thống yêu cầu, xử lý rõ và **không fallback sang nguồn expression không được kiểm soát**.
6. JAXP `javax.xml.xpath` thường phục vụ XPath 1.0; nếu hệ thống dùng Saxon/XPath 2.0/3.x, API binding, kiểu dữ liệu và extension cần được rà soát theo engine thực tế.

Service sử dụng kết quả phải kiểm tra `NodeList.getLength()`, ownership/tenant, trạng thái bản ghi và output. XPath expression đúng cú pháp không chứng minh authentication/authorization hợp lệ.

## 11. Điều gì xảy ra nếu XPath engine không hỗ trợ binding?

Không phải mọi wrapper XPath đều hỗ trợ variable binding hoặc hỗ trợ ở cùng API. Tránh giải pháp “bọc input trong dấu nháy và thay các dấu nháy xuất hiện bên trong” như một **chiến lược bảo vệ tổng quát**.

Các lựa chọn ưu tiên theo thứ tự:

1. **Không cần XPath động:** dùng phương thức duyệt cây và so sánh giá trị bằng code có kiểu.
2. **Chọn engine/API hỗ trợ binding:** dùng variable resolver hoặc API tương đương.
3. **Chọn expression từ registry hằng:** khi muốn đổi field, dùng enum/allowlist ánh xạ tới một trong những expression có sẵn.
4. **Nếu phải xây XPath động vì yêu cầu đặc biệt:** dùng builder/parser/AST phù hợp XPath version, giữ cấu trúc trong phần code tin cậy, có test bảo mật; không dùng sanitizer chung tự viết.

Ví dụ không cần expression động:

```python
def find_by_attribute(root, field: str, needle: str):
    # Cả tên thuộc tính và tập node đều từ allowlist ứng dụng.
    attribute_by_filter = {
        "id": "id",
        "tenant": "tenant",
    }
    if field not in attribute_by_filter:
        raise ValueError("Field không được hỗ trợ")

    attr_name = attribute_by_filter[field]
    return [
        node for node in root.findall("./users/user")
        if node.get(attr_name) == needle
    ]
```

Khi field là **cấu trúc** còn needle là **giá trị**, tách hai phần: chọn cấu trúc bằng allowlist, so sánh giá trị bằng phép toán trên dữ liệu.

## 12. XPath path, axis, function và predicate: những gì phải cố định

Một XPath expression có thể chứa nhiều thành phần cú pháp:

```xpath
/directory/users/user[@active='true' and @id=$target_id]/name/text()
```

| Thành phần | Ví dụ | Có cho client thay raw text? |
| --- | --- | --- |
| Root/path | `/directory/users/user` | Thông thường không; chọn từ registry hằng |
| Axis | `child::`, `descendant::`, `ancestor::` | Không, nếu chỉ cần lookup theo ID |
| Node test | `user`, `*`, `text()` | Không; wildcard có thể mở rộng scope |
| Predicate operator | `and`, `or`, `=` | Không; business chọn kiểu filter đã duyệt |
| Literal/variable | `$target_id` | Giá trị động qua binding |
| Function | `contains()`, `starts-with()`, `local-name()` | Chỉ dùng function mà nghiệp vụ cần |
| Namespace prefix | `d:user` | Registry prefix/URI do code xác định |
| Union | `|` | Không cho input thêm nhánh kết quả |
| Parent/descendant navigation | `..`, `//` | Không cho vượt phạm vi cây được phép |
| XPath extension functions | Provider-specific | Tắt/giới hạn khi source không tin cậy |

Một chuỗi **không có dấu nháy** vẫn có thể mang cú pháp XPath như operator, function hoặc path. Do đó, “cấm dấu nháy” không phải giải pháp tổng quát cho XPath injection.

Nếu API cần nhận loại truy vấn, dùng enum:

```json
{ "lookupBy": "id", "value": "u-101" }
```

Server map `id` tới một expression hằng `/directory/users/user[@id=$value]` và `email` tới một expression hằng khác nếu có. Đừng chấp nhận `lookupBy="/directory//user | //secret"` để tự chọn đường query.

## 13. Namespace: XML đúng nhưng XPath có thể trả rỗng

Một tài liệu XML có **default namespace**:

```xml
<?xml version="1.0"?>
<directory xmlns="urn:example:directory">
  <users>
    <user id="u-101"><name>An</name></user>
  </users>
</directory>
```

XPath:

```xpath
/directory/users/user[@id=$target_id]
```

thường **không** chọn các node đã được namespace-qualified, bởi vì trong XPath 1.0, unprefixed element name trong expression không tự động mang default namespace từ tài liệu XML.

Cách rõ ràng với `lxml` là bind **namespace prefix** do code chọn:

```python
from lxml import etree

NS = {"d": "urn:example:directory"}
FIND_NAMESPACED_USER = etree.XPath(
    "/d:directory/d:users/d:user[@id=$target_id]",
    namespaces=NS,
    smart_strings=False,
)

# root: một tài liệu đã được parse với chính sách an toàn.
nodes = FIND_NAMESPACED_USER(root, target_id="u-101")
```

**Điểm bảo mật:** Đừng phản ứng với lỗi namespace bằng cách tự đổi XPath thành `//*[local-name()='user']` trên toàn bộ tài liệu mà không đánh giá lại phạm vi. Cách viết quá rộng có thể chọn node cùng local name từ namespace khác, chẳng hạn một extension hoặc một vùng XML thuộc dữ liệu nhạy cảm.

Namespace URI/prefix cần được xác định theo **schema/hợp đồng dữ liệu tin cậy**, không nhận chuỗi namespace tùy ý do client chọn nếu điều đó mở rộng đối tượng truy vấn.

## 14. XPath 1.0, 2.0/3.x và kiểu dữ liệu

XPath có nhiều phiên bản và engine. Không phải cú pháp, kiểu dữ liệu hay cơ chế binding giống nhau ở tất cả:

- **XPath 1.0** phổ biến với DOM/JAXP và libxml2/lxml. Có node-set, boolean, number, string với các quy tắc chuyển kiểu riêng.
- **XPath 2.0/3.x** hỗ trợ hệ kiểu biểu thức và sequence phong phú hơn ở những engine tương ứng.
- Một số engine thêm **extension functions** và cách truy cập tài nguyên ngoài chuẩn; tác động phụ thuộc cấu hình.
- XQuery là ngôn ngữ liên quan nhưng có khả năng và API riêng, không mặc định giải pháp bind của XPath được áp dụng nguyên xi.

### Vì sao type validation vẫn quan trọng khi đã bind?

Giả sử ứng dụng muốn so sánh `@quantity` với một ngưỡng số. Nếu sử dụng XPath 1.0 và ép chuỗi/số không cẩn thận, kết quả có thể khác ý định vì XPath có **coercion semantics**. Truy vấn đã bind an toàn về **cú pháp** vẫn cần kiểm tra:

1. Field được so sánh là text hay number?
2. Input số có bị giới hạn độ dài, range, precision và format?
3. Schema XML quy định giá trị thuộc tính thế nào?
4. Có cần so sánh exact ID dạng string thay vì so sánh số?
5. Có xử lý NaN/Infinity, khoảng trắng, dạng số, kết quả rỗng hoặc nhiều node không?

Với các ID, ưu tiên **so sánh string exact** và format đã quy định. Không cho engine ép thành number chỉ để “tiện tìm”. Với tiền tệ, số lượng hoặc quyền hạn, có thể parse dữ liệu về kiểu domain đáng tin trước khi ra quyết định.

## 15. Phạm vi truy vấn: từ tài liệu XML tới đối tượng được cấp quyền

Một XPath có thể chọn node đúng cú pháp nhưng **sai phạm vi**.

Ví dụ backend giữ một tài liệu chứa dữ liệu của nhiều tenant:

```xml
<directory>
  <users>
    <user id="u-101" tenant="a"><name>An</name></user>
    <user id="u-102" tenant="b"><name>Bình</name></user>
  </users>
</directory>
```

Người gọi thuộc tenant A không được phép đọc dữ liệu B chỉ vì gửi `userId=u-102` qua một variable XPath an toàn.

Để phòng **Broken Object Level Authorization (BOLA/IDOR)**:

- Lấy principal và tenant membership từ authentication context đã xác minh.
- Không tin `tenantId` hoặc `X-Tenant-Id` do client tự gửi làm bằng chứng quyền.
- Xác minh người gọi có quyền trên **tài liệu**, và nếu cần, trên **từng node/record**.
- Nếu tài liệu chứa nhiều tenant, tốt nhất là phân vùng dữ liệu ở storage/query layer; đừng dựa vào UI chỉ hiện vài node.
- Bind hoặc so sánh **tenant scope do server xác minh**, không dùng tenant tùy ý từ request.
- Kiểm tra result cardinality: rỗng, một, nhiều — xử lý đúng hợp đồng.
- Không trả toàn bộ DOM node, attribute nội bộ hoặc XML fragment khi API chỉ cần một field.
- Kiểm soát cache kết quả theo tenant, principal, document version và quyền phù hợp.

Ví dụ kiểm tra sau lookup:

```python
def authorized_public_user(node, authorized_tenant: str):
    # authorized_tenant do authentication/authorization layer cấp.
    if node.get("tenant") != authorized_tenant:
        raise PermissionError("Không có quyền truy cập record")
    return {
        "id": node.get("id"),
        "name": node.findtext("name"),
    }
```

Ví dụ chỉ thể hiện **record-level check**; nó chưa thay authorization ở storage/document level. Nếu XML không có tenant attribute, metadata ngoài XML có thể là nguồn quyền đáng tin hơn.

## 16. Chọn một hay nhiều node: cardinality là một điều kiện bảo mật

Khi truy vấn trả về node-set, lập trình viên thường viết:

```python
# RỦI RO nếu API kỳ vọng đúng một user:
result = root.xpath(expression)
user = result[0] if result else None
```

Nếu predicate injection hoặc dữ liệu trùng ID khiến nhiều node được chọn, lấy `result[0]` có thể:

- Chọn sai user do thứ tự tài liệu.
- Chọn người dùng có quyền cao hơn.
- Trả một kết quả tình cờ thay vì báo dữ liệu lỗi.
- Che giấu sự kiện có nhiều bản ghi cùng định danh.
- Tạo sự khác biệt giữa môi trường parse/schema/namespace.

Đặt hợp đồng rõ:

| Mục tiêu | Cardinality hợp lệ | Khi khác kỳ vọng |
| --- | --- | --- |
| Lookup ID duy nhất | Chính xác 1 | Từ chối/not found hoặc báo dữ liệu trùng |
| Tìm danh sách | 0..N có giới hạn | Paging, size limits, auth per result |
| Kiểm tra điều kiện | Boolean | Đánh giá trên dữ liệu đã phân quyền |
| Đọc trường bắt buộc | Chính xác 1 scalar hợp lệ | Schema/data validation error |
| Đọc trường tùy chọn | 0 hoặc 1 | Không tự lấy từ node khác |

**Giới hạn kết quả** không thay authorization: lấy “5 kết quả đầu” vẫn có thể chứa record của tenant khác nếu điều kiện phạm vi thiếu.

Khi hành vi ứng dụng nhạy cảm như xác thực, quyết định quyền hay giao dịch tài chính, nên **không dùng XML/XPath tìm user như cơ chế xác thực chính**; dùng hệ thống identity/credential flow được thiết kế riêng.

## 17. Cấu trúc XML có thể không đáng tin dù XPath source cố định

Khi XML do đối tác hoặc user cung cấp, việc XPath expression cố định không làm nội dung tài liệu đáng tin.

Ví dụ một document có thể chứa:

- Hai phần tử cùng ID.
- Node bị lồng vào vị trí không mong đợi.
- Namespace hoặc tên phần tử ngoài hợp đồng.
- Thuộc tính thiếu, thừa hoặc sai kiểu.
- Giá trị text có ký tự đặc biệt cho HTML/log.
- Số lượng node hoặc độ sâu quá lớn.
- Tham chiếu nội bộ, ID/IDREF hoặc file path do đối tác khai báo.
- Trường “active”, “role”, “owner” tự khai dù không được quyền quyết định các thuộc tính đó.

Cần kết hợp **schema validation hoặc structural validation** được triển khai an toàn:

1. Xác định root namespace/name, thứ tự/loại phần tử khi nghiệp vụ yêu cầu.
2. Parse kiểu và ràng buộc dữ liệu sau parse.
3. Kiểm tra uniqueness của khóa, số node và giới hạn kích thước.
4. Không lấy role/tenant từ XML chưa được xác minh như một quyết định quyền.
5. Nếu dùng XSD, không để validator tự tìm remote schema ngoài policy; cấu hình `ACCESS_EXTERNAL_SCHEMA` hoặc resolver/catalog phù hợp.
6. Nếu nội dung có chữ ký số XML, thực hiện signature verification và **ràng buộc chính xác node đã xác minh với node được nghiệp vụ sử dụng**; tránh nhầm lẫn node/ID (XML signature wrapping).
7. Không đánh đồng “well-formed XML” với “trusted business object”.

**Một XPath đúng và một parser XXE-safe mới chỉ bảo vệ hai lớp cú pháp**, chưa chứng minh tính đúng đắn hay quyền của dữ liệu.

## 18. XPath extension functions và host object capabilities

Một XPath evaluator có thể có **extension functions** do thư viện hoặc ứng dụng đăng ký. Không phải tất cả engine đều chỉ đánh giá toán tử thuần trên cây XML.

Nếu ứng dụng cho phép các hàm tùy biến truy cập database, filesystem, network hoặc service nội bộ, một expression do user kiểm soát có thể mang nhiều tác dụng hơn việc chọn node.

Kiểm tra:

- Ai được tạo **expression source**? Có thực sự cần user tự soạn XPath?
- Namespace cho extension functions được cấu hình ra sao?
- Các hàm tùy biến có side effects hay trả về dữ liệu nhạy cảm không?
- Có resolver cho document/URI/module ngoài ý định không?
- Có đưa node từ nhiều document/tenant vào một evaluation context không?
- Có context hoặc compiled expression được tái sử dụng giữa request với variable resolver mutable không?
- Nếu engine là XPath 2.0/3.x hoặc XQuery, có cho phép function/module/URI resolution mở rộng không?

Cách phòng vệ ưu tiên là **không cho user viết XPath source**. Nếu business thực sự cần expression tự do, hãy dùng **grammar/AST allowlist**, tập function nhỏ, data source đã phân quyền, giới hạn tài nguyên và execution isolation phù hợp threat model.

Không coi `secureProcessing=true` hoặc một flag “sandbox” là bằng chứng đầy đủ rằng engine không có đường gọi host function nào.

## 19. XInclude, schema, XSLT và XQuery là những bước xử lý độc lập

Một ứng dụng có thể parse XML an toàn rồi tiếp tục:

```text
XML parse
  -> XPath lookup
  -> XInclude expansion
  -> schema validation
  -> XSLT transformation
  -> serialize HTML/PDF
```

Bảo vệ ở bước đầu **không tự lan** sang các bước sau.

| Bước | Điểm cần rà soát | Ví dụ nguyên tắc |
| --- | --- | --- |
| **XInclude** | Có xử lý `xi:include` hoặc đọc file/URL không? | Tắt nếu không cần; resolver/allowlist |
| **XSD validation** | Schema có thể import/include tài nguyên ngoài không? | Local trusted schema catalog; chặn external access |
| **XSLT** | Stylesheet source, `document()`, extension functions, output | Stylesheet tin cậy, access controls, sandbox phù hợp |
| **XQuery** | Query source, external variables, modules/collections | Variable binding, source allowlist, resource resolver |
| **XML serialization** | Output được dùng trong HTML/script/attribute? | Encode đúng sink; không ghép text raw |
| **PDF/HTML rendering** | Có tải URL, file, font, ảnh từ nội dung không? | Network/file policy, worker limits |

Ví dụ không nên tin tưởng:

```python
# SAI VỀ MÔ HÌNH: dùng parser XML an toàn trước đó không bảo đảm
# query_source do client gửi trở thành an toàn cho engine phía sau.
query_source = request_json["query"]
result = privileged_xquery_engine.execute(query_source)
```

Tương tự, một XSLT stylesheet do user gửi phải được coi là **một chương trình diễn giải**, không phải “chỉ là định dạng trình bày”. Không bật resolver/file/network access chỉ vì input XML đã được parse qua lớp đầu an toàn.

## 20. Performance: XPath được bind vẫn có thể tốn tài nguyên

Kể cả không có injection, một truy vấn hợp lệ có thể tiêu tốn nhiều CPU/RAM nếu cây XML quá lớn hoặc expression phức tạp:

- XML input có hàng triệu node hoặc độ sâu rất lớn.
- XPath dùng descendant axis `//` trên cây lớn.
- Một rule phải tìm nhiều node và lặp lại evaluation cho từng record.
- Function như `contains()` được áp vào nhiều string dài.
- Node-set trả về quá lớn rồi được serialize toàn bộ.
- DOM giữ nhiều bản sao của cùng tài liệu trong memory.
- Query expressions được compile lại cho mỗi phần tử.
- Một extension function gọi DB/network nhiều lần.

Các biện pháp:

1. Giới hạn request body/XML bytes **trước** parser.
2. Giới hạn độ sâu, số node, thời gian parse và tài nguyên process khi threat model yêu cầu; dùng streaming SAX/StAX nếu không cần toàn bộ DOM.
3. Dùng XPath **hằng** và compile/caching có kiểm soát nếu engine hỗ trợ, không cache mutable request context.
4. Ưu tiên path hẹp và tài liệu/partition nhỏ thay vì quét mọi tenant.
5. Chặn truy vấn từ user có XPath source tùy ý; nếu được phép, cần grammar/quota riêng.
6. Giới hạn số kết quả, số lần query, kích thước text output và thời gian xử lý.
7. Xử lý timeout ở tầng có khả năng dừng tác vụ thực sự; HTTP timeout một mình có thể chỉ ngừng chờ.
8. Phân loại lỗi malformed XML, policy denial, XPath data mismatch, auth failure và resource limit trong telemetry mà không trả chi tiết nhạy cảm.

**Variable binding ngăn dữ liệu trở thành cú pháp XPath, không ngăn XPath cố định chạy quá lâu trên tài liệu khổng lồ.**

## 21. Log và lỗi: dữ liệu XML vẫn là dữ liệu không tin cậy

Khi XML hoặc XPath lỗi, ứng dụng có thể vô tình log:

- Toàn bộ XML chứa PII, credential, token hoặc nội dung tài liệu.
- Raw XPath expression/variable chứa dữ liệu riêng.
- Parser exception kèm đường dẫn file hoặc URI đã truy cập.
- Stack trace, classpath, schema directory và cấu hình nội bộ.
- Result node hoặc object của tenant khác.

Gợi ý audit event:

```json
{
  "event": "xml.xpath.lookup",
  "documentType": "directory",
  "tenantId": "tenant-a",
  "queryId": "find-user-by-id",
  "resultCount": 1,
  "outcome": "success",
  "correlationId": "req-204"
}
```

`tenantId`, `queryId` và `outcome` cần được **server xác định/xác minh**, không lấy từ field tự khai làm bằng chứng quyền. Không log raw XML hoặc XPath variable trong log chung chỉ để debug.

Với lỗi parser và validation:

- Trả mã lỗi ổn định cho client; tránh công khai file path, external URI và parser implementation details.
- Nếu tài liệu chứa thông tin bảo mật, giới hạn quyền xem log và thời gian lưu.
- Không “retry cho chạy” bằng một parser bật DTD hoặc một XPath expression ghép chuỗi khi bước an toàn bị lỗi.
- Không fallback sang query rộng hơn như `//*` khi expression scoped không có kết quả.
- Không chuyển lỗi “không có quyền” thành thông tin có thể liệt kê tài khoản hoặc tài liệu ngoài scope.

## 22. Những anti-pattern thường gặp

| Anti-pattern | Vì sao sai? | Phương án tốt hơn |
| --- | --- | --- |
| Chỉ tắt XXE rồi ghép `userId` vào XPath | Parser security khác XPath expression security | Biến XPath, expression cố định |
| Chỉ bind XPath rồi dùng parser XML mặc định | XXE/entity expansion có thể xảy ra **trước** XPath | Hardening parser/DTD/resource policy |
| Thay `'` hoặc `"` trong input | XPath có nhiều cú pháp; tự escape dễ sai theo version/context | Dùng XPath variable binding |
| Chọn node bằng `//user` khắp tài liệu | Vượt scope, có thể lấy node ngoài mục đích | Root/path hẹp, authorization |
| Lấy `results[0]` bất kể số lượng | Che dữ liệu trùng/nhầm user | Cardinality theo hợp đồng |
| Cho client gửi raw XPath | Trao quyền truy vấn cấu trúc/field không dự kiến | Lookup enum → expression registry |
| Dùng `local-name()` trên toàn cây để sửa namespace | Bỏ qua namespace và mở scope | Namespace mapping có URI tin cậy |
| Tin `no_network=True` chặn mọi truy cập file | Network và file resolver là hai vấn đề | Disable DTD/entity và resolver, test thực tế |
| Catch lỗi XML feature rồi parse mặc định | Fail open vào parser không an toàn | Fail closed |
| Dùng schema URL từ XML input | Validator có thể tải remote schema | Trusted local schema/catalog |
| Reparse XML đã an toàn bằng engine khác | Mở lại XXE/DTD ở parser thứ hai | Giữ tree/hoặc cấu hình từng parser |
| XPath result thành HTML raw | Tạo XSS ở sink tiếp theo | HTML output encoding |
| XPath input thuộc tenant B nhưng caller A | Binding không kiểm tra object ownership | Principal/tenant authorization |
| Cho extension XPath gọi DB/service | Mở host capabilities cho expression | Source allowlist, function permissions |
| Log toàn bộ XML khi lỗi | Rò PII/secret | Structured logs và redaction |
| Quét tài liệu khổng lồ bằng query hằng | Resource exhaustion vẫn tồn tại | Byte/node/time/result quotas |

**Lưu ý chỉnh thuật ngữ:** “XML injection”, “XXE”, “XPath injection”, “XSLT injection” và “XML signature wrapping” là những vấn đề có thể liên quan nhưng **không đồng nghĩa**. Hãy mô tả chính xác nguồn dữ liệu và parser/evaluator của mỗi sink.

## 23. Checklist code review: XML trước, XPath sau

Trong một PR thêm xử lý XML và XPath, trả lời:

1. XML bytes đến từ đâu? HTTP body, file, DB, queue, SOAP/SAML hay service đã xác thực?
2. Đã giới hạn byte trước khi đọc vào memory và parser chưa?
3. Parser có cần DTD, external entities hoặc XInclude không? Nếu không, có **từ chối/tắt** rõ chưa?
4. Có cấm external DTD, external general/parameter entities, schema import/remote resource theo từng API cần thiết không?
5. Các cờ parser có thực sự được provider hỗ trợ? Lỗi cấu hình có fail closed không?
6. Có kiểm tra input XML đúng schema/namespace/structure và quy mô trước query không?
7. XPath source đến từ **hằng/registry code** hay ghép với request/DB value?
8. Dữ liệu động có dùng **variable binding** hoặc lọc bằng code sau parse không?
9. Nếu có field/operator/path động, nó có được chọn từ **allowlist của ứng dụng** không?
10. Có cấm hoặc giới hạn custom XPath extension functions và host object access không?
11. Namespace mapping được cấu hình theo schema tin cậy hay client tự khai?
12. Expression có path hẹp, root được định nghĩa rõ và tránh `//*` không cần thiết không?
13. Đã kiểm tra số lượng kết quả và uniqueness chưa?
14. Principal/tenant/object authorization có kiểm tra **trước và sau lookup khi cần** không?
15. Có phân quyền field/attribute trả về, không serialize raw DOM ngoài ý định không?
16. Kết quả XML có được encode/bind theo sink kế tiếp như HTML, SQL hoặc shell không?
17. Nếu chạy XSLT/XQuery/schema validation/XInclude, đã harden **từng bộ xử lý** chưa?
18. Có giới hạn depth, node count, total query count, CPU/time/output không?
19. Error handling có tránh fallback sang parser hoặc expression “dễ chạy hơn nhưng kém an toàn” không?
20. Test có chạy trên đúng XML parser, XPath engine, Java/Python runtime và dependency version không?

Một hàm tên `safeParseXml()` hoặc `secureXPath()` **không đủ bằng chứng**. Cần kiểm tra implementation, dataflow và ranh giới thực sự được áp dụng.

## 24. Ma trận kiểm thử: chứng minh hai ranh giới độc lập

Thiết lập dữ liệu giả và tài liệu XML nhỏ; thực hiện thử nghiệm trong môi trường được phép, không cấp quyền file/network/secret production cho XML worker.

| Ca kiểm thử | Điều kiện/input | Kết quả mong đợi |
| --- | --- | --- |
| XML hợp lệ | Directory XML có một user | Parse và chọn đúng node |
| XML sai cú pháp | Tag không đóng | Parser từ chối, không fallback |
| XML không đúng root | Root không phải `directory` | Từ chối |
| XML quá lớn | Payload vượt giới hạn bytes | Từ chối trước parser |
| DTD nội bộ | Tài liệu có `DOCTYPE` | Từ chối nếu policy không cần DTD |
| External entity | XML có external entity trỏ tài nguyên fixture được phép kiểm thử | Không truy cập file/network; parser từ chối |
| Parameter entity/DTD | DTD có cấu trúc external tham chiếu fixture | Không resolve nguồn ngoài |
| Entity expansion lớn | Entity expansion test trong sandbox | Không gây tiêu thụ ngoài hạn mức |
| XML sâu | Cây có nesting nhiều cấp | Parser/worker giới hạn theo policy |
| XInclude | Tài liệu chứa `xi:include` | Không tự resolve nếu không bật chức năng |
| Remote schema | XML có `schemaLocation` ngoài policy | Validator không tự tải |
| Query ID hợp lệ | `u-101` | Chọn đúng một user |
| Predicate-like input | `nobody' or 'a'='a` | Được bind như literal, không mở rộng node-set |
| Dấu ngoặc/toán tử | Input chứa `]`, `|`, `or` | Không thay source XPath |
| XPath path do client gửi | `//*` hoặc path tùy ý | API từ chối ngoài contract |
| Lookup field lạ | Field không nằm trong enum | Từ chối |
| Duplicate ID | Hai node cùng `id` | Không lấy tùy tiện node đầu |
| Không có kết quả | ID không tồn tại | Not found nhất quán |
| Namespace đúng | XML dùng default namespace hợp lệ | Query với prefix mapping chọn đúng |
| Namespace lạ | Tài liệu dùng URI khác contract | Không thay bằng wildcard query toàn cây |
| Tenant khác | Principal A yêu cầu user B | Từ chối authorization dù bind an toàn |
| Thuộc tính đặc quyền | XML chứa `role=admin` do client tự điền | Không dùng làm quyền đã xác minh |
| Kết quả text giống HTML | Name chứa ký tự markup | Output encoding đúng, không tạo XSS |
| Host function | Expression cố gọi extension không được phép | Không có capability đó trong policy |
| XPath quá tốn | Tài liệu lớn/lookup dày | Chặn bằng giới hạn tài nguyên |
| Reparse | XML an toàn được parse tiếp bởi lib khác | Mọi parser đều giữ policy, hoặc không reparse |
| XSLT/XQuery downstream | Tài liệu đi qua engine thứ hai | Engine có source/binding/resource policy độc lập |
| Cache giữa tenant | Hai tenant có ID user tương tự | Không dùng nhầm document/result |
| Logging | XML chứa fake secret | Secret không xuất hiện trong log/error |
| Test trên provider thật | Java parser/XPath engine khác provider | Cấu hình không được âm thầm bỏ qua |

### 24.1. Unit test chứng minh XPath variable binding

Với hàm `parse_directory` và `lookup_user` ở các mục trước:

```python
XML = b"""<directory>
  <users>
    <user id="u-101" tenant="a"><name>An</name></user>
  </users>
</directory>"""

def test_regular_lookup():
    result = lookup_user(XML, "u-101")
    assert result["name"] == "An"

def test_predicate_text_is_literal():
    try:
        lookup_user(XML, "nobody' or 'a'='a")
    except ValueError:
        pass
    else:
        raise AssertionError("Input không được mở rộng kết quả XPath")
```

Test này chứng minh **một trường hợp logic**: input giống cú pháp XPath không làm query trả user khác. Cần thêm tests ở cấp engine để đảm bảo source XPath bất biến và không có một code path khác ghép input vào expression.

### 24.2. Test parser XXE cần quan sát điều gì?

Không chỉ kiểm tra API trả HTTP 400. Trong môi trường cô lập, tạo **fixture tài nguyên giả** rồi xác minh:

- Parser không đọc file fixture nếu tài liệu chứa external entity.
- Parser không gửi request ra host thử nghiệm.
- Tài liệu có DTD bị từ chối theo hợp đồng.
- Parser không có fallback bật DTD khi gặp lỗi.
- Đầu ra, log và exception không chứa dữ liệu fixture.
- Giới hạn tài nguyên hoạt động khi có input sâu/lớn.

Không cần hoặc không nên dùng đường dẫn tới file nhạy cảm thật để chứng minh XXE. **Sử dụng tài nguyên giả trong môi trường được phép** đủ để xác nhận chính sách.

## 25. Tình huống thực hành: API tra cứu dữ liệu hồ sơ từ XML nhiều tenant

Một ứng dụng nhận XML đồng bộ từ bên thứ ba, lưu toàn bộ hồ sơ các tenant trong một document. Endpoint cho phép tìm user bằng `userId`:

```python
# KHÔNG AN TOÀN — minh họa hai nhóm lỗi trong cùng đoạn code.
from lxml import etree

def get_user(xml_bytes: bytes, user_id: str):
    root = etree.fromstring(xml_bytes)
    query = "/directory/users/user[@id='" + user_id + "']"
    nodes = root.xpath(query)
    return etree.tostring(nodes[0]).decode("utf-8") if nodes else None
```

HTTP request còn có `tenantId` do client tự gửi; backend không kiểm tra principal có quyền với tenant đó. Raw XML result được đưa vào HTML response ở một số route.

### 25.1. Phân tích các lỗi độc lập

1. **XML parser chưa được harden:** dùng `etree.fromstring` với cấu hình mặc định, chưa thể chứng minh đã cấm DTD/entity hay external resource theo policy; không nên phụ thuộc default của thư viện/version.
2. **Không giới hạn bytes và tài nguyên:** một XML lớn hoặc có cấu trúc bất thường có thể tiêu thụ RAM/CPU.
3. **XPath injection:** `user_id` bị nối vào source predicate; input có thể thay đổi logic expression.
4. **Không kiểm tra cardinality:** `nodes[0]` có thể chọn sai user nếu nhiều node khớp.
5. **Thiếu authorization:** `tenantId` tự khai và `userId` không chứng minh quyền; có thể chọn user của tenant khác.
6. **Lộ dư dữ liệu:** `etree.tostring(nodes[0])` trả toàn bộ XML node, có thể chứa attribute/field không được phép công khai.
7. **XSS/HTML context:** XML fragment sau serialize không nên được ghép raw vào HTML response; cần chọn field được phép và output encoding theo sink.
8. **Nguồn data không nhất thiết tin cậy:** XML từ đối tác vẫn cần kiểm tra schema, chính sách ID/tenant và cách xác thực bản ghi.
9. **Thiếu quan sát và fallback policy:** lỗi parser/XPath có thể kích hoạt đường code “sửa” bằng parser ít hạn chế hoặc query rộng hơn.

### 25.2. Thiết kế sửa

Thay contract:

```json
{
  "userId": "u-101"
}
```

Luồng đề xuất:

```text
HTTP / internal job
  -> authenticate principal
  -> authorize quyền directory.users.read
  -> nhận XML trong giới hạn byte và nguồn được xác minh
  -> parse XML với DTD/XXE policy fail closed
  -> validate root namespace, schema, số lượng và kiểu node
  -> compile/choose fixed XPath
  -> bind userId và scope từ principal
  -> kiểm tra cardinality = 1
  -> kiểm tra node thực tế thuộc tenant/owner đã được phép
  -> chọn DTO gồm field được phép
  -> encode output theo HTML/JSON sink
  -> audit event có scope và không log raw XML
```

Nếu cùng một tài liệu chứa nhiều tenant, có thể bind thêm tenant đã xác thực trong expression cố định:

```xpath
/directory/users/user[@id=$target_id and @tenant=$authorized_tenant]
```

Cả hai biến phải có nguồn rõ:

- `target_id` đến từ request được kiểm tra kiểu/độ dài.
- `authorized_tenant` đến từ authentication/authorization context, **không** lấy trực tiếp từ `request["tenantId"]`.

Bản thân predicate scoped vẫn cần object-level authorization và kiểm tra dữ liệu nhập; attribute `tenant` trong XML không được mặc định là sự thật đáng tin nếu nguồn XML có thể giả mạo.

### 25.3. Ví dụ code sửa ở lớp lookup

```python
from lxml import etree

SCOPED_USER = etree.XPath(
    "/directory/users/user[@id=$target_id and @tenant=$authorized_tenant]",
    smart_strings=False,
)

def lookup_scoped_user(xml_bytes, user_id, authorized_tenant):
    # Caller phải xác minh authorized_tenant từ principal và quyền document.
    if not isinstance(user_id, str) or not (1 <= len(user_id) <= 64):
        raise ValueError("user_id không hợp lệ")
    if not isinstance(authorized_tenant, str) or not authorized_tenant:
        raise ValueError("Thiếu tenant scope")

    root = parse_directory(xml_bytes)
    nodes = SCOPED_USER(
        root, target_id=user_id, authorized_tenant=authorized_tenant
    )
    if len(nodes) != 1:
        raise ValueError("Không có kết quả duy nhất trong phạm vi được phép")

    node = nodes[0]
    return {
        "id": node.get("id"),
        "name": node.findtext("name"),
    }
```

**Giới hạn minh họa:** Hàm không chứa hệ thống authentication, authorization và storage registry. Đừng cho client gọi trực tiếp hàm với `authorized_tenant` tự chọn rồi xem đó là đã phân quyền. Mô hình phù hợp là service lấy context đáng tin, kiểm tra quyền và chỉ khi đó mới gọi helper.

### 25.4. Những ca kiểm thử quyết định

- XML có DTD bị từ chối; không có external file/network access.
- Input chứa chuỗi giống predicate chỉ được so sánh như literal.
- ID trùng hoặc không tồn tại không trả một nút tùy tiện.
- Tenant A không đọc được user B dù biết ID.
- Namespace lạ không khiến ứng dụng fallback sang query wildcard.
- Kết quả trả DTO field allowlist, không serialize raw XML node.
- Chuỗi tên giống HTML được encode đúng khi hiển thị.
- XML quá lớn hoặc cây quá sâu bị giới hạn.
- Chạy test trên đúng parser/XPath engine/version triển khai.
- Nếu có XSLT, schema, XInclude hoặc PDF downstream, mỗi engine có policy riêng.

## 26. Ghi nhớ

**“XPath sau parse” có hai lớp bảo vệ bắt buộc và độc lập:** trước hết phải **parse XML an toàn** để không tự xử lý DTD/external entity hoặc tài nguyên ngoài ý định; sau đó phải **đánh giá XPath an toàn** với **expression cố định và variable binding**, không nối input vào path/predicate/source.

Một parser chống XXE không chữa XPath injection; XPath variable binding không chữa XXE. Với những phần XPath mang tính **cấu trúc** như field, axis, function hoặc namespace, dùng **allowlist/registry** thay vì raw input. Kiểm tra **kiểu dữ liệu, tính duy nhất của kết quả, phạm vi document/node, quyền tenant, schema, resource budget và output encoding** ở từng ranh giới. Nếu luồng còn có **XInclude, schema, XSLT, XQuery hoặc PDF/HTML renderer**, phải bảo vệ riêng mỗi bộ xử lý. Mục tiêu cuối cùng là giữ **XML bytes, XPath source, XPath values và quyền truy cập kết quả** ở đúng vai trò của chúng, không cho dữ liệu không tin cậy biến thành cú pháp có quyền.

