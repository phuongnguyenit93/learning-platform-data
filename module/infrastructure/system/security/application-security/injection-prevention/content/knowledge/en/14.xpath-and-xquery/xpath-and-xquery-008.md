# Namespace handling trong XPath và XQuery: Truy vấn XML đúng ngữ nghĩa và an toàn trước injection

## 1. Vì sao namespace liên quan tới injection prevention?

**Namespace handling** là quá trình phân giải tên phần tử và thuộc tính XML dựa trên **namespace URI**, **local name** và ánh xạ **prefix → namespace URI** trong ngữ cảnh tài liệu hoặc ngôn ngữ truy vấn. Khi sử dụng XPath/XQuery, việc xử lý sai namespace có thể dẫn tới kết quả rỗng, chọn nhầm đối tượng, bỏ qua kiểm tra quyền hoặc vô tình mở rộng tập dữ liệu được truy vấn.

Namespace **không tự gây XPath/XQuery injection**. Injection xảy ra khi dữ liệu không tin cậy bị nối vào **biểu thức XPath/XQuery** và được interpreter xem là cú pháp có thể thực thi. Nhưng namespace là một phần của **ngữ nghĩa truy vấn**: nếu client kiểm soát prefix mapping, QName hoặc một đoạn đường dẫn, họ có thể làm truy vấn hướng đến loại node/tài nguyên khác với ý định nghiệp vụ dù biểu thức vẫn hợp lệ.

Bài này thuộc chương **XPath và XQuery** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, nghiên cứu các dạng injection khi dữ liệu không tin cậy được diễn giải như lệnh, truy vấn hay cú pháp thực thi. Bối cảnh module gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ đúng ngữ cảnh. Trong bài này, trọng tâm là **namespace resolution, static context, biến truy vấn, allowlist cấu trúc và phân quyền đối với XML**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **XML prefix**, **namespace URI**, **local name**, **expanded name** và **default namespace**.
- Giải thích vì sao XPath 1.0 thường không tìm thấy phần tử XML thuộc default namespace khi viết đường dẫn không có prefix.
- Cấu hình prefix mapping đúng trong XPath, kể cả khi prefix XML và prefix XPath khác nhau.
- Nhận diện nguy cơ khi client tự chọn prefix, URI, local name, QName hoặc biểu thức XPath/XQuery.
- Giữ giá trị tìm kiếm ở vai trò **variable binding**, còn tên node/namespace và query shape do server quyết định.
- Thiết kế kiểm thử có **namespace collision**, prefix rebind, attribute và tài liệu XML không tin cậy.
- Phân biệt lỗi namespace, XPath/XQuery injection, XXE và lỗi authorization.

## 2. XML namespace: prefix chỉ là bí danh, URI mới xác định tên

Ví dụ một tài liệu XML:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<dir:directory xmlns:dir="urn:example:directory:v1"
               xmlns:hr="urn:example:hr:v1">
  <dir:user id="u-100">
    <dir:login>alice</dir:login>
    <dir:email>alice@example.test</dir:email>
    <hr:role>employee</hr:role>
  </dir:user>
</dir:directory>
~~~

Phần tử `dir:user` được xác định bằng **expanded name**:

~~~text
namespace URI = urn:example:directory:v1
local name    = user
expanded name = {urn:example:directory:v1}user
~~~

Prefix `dir` là một **bí danh cú pháp** trong tài liệu. Nếu một tài liệu khác dùng prefix `p` nhưng ánh xạ tới cùng URI, thì `p:user` và `dir:user` có **cùng expanded name**.

~~~xml
<p:user xmlns:p="urn:example:directory:v1" id="u-100">
  <p:login>alice</p:login>
</p:user>
~~~

Ngược lại, hai phần tử cùng local name `user` nhưng thuộc **hai namespace URI khác nhau** là hai tên khác nhau:

~~~xml
<record xmlns:a="urn:example:directory:v1"
        xmlns:b="urn:example:admin:v1">
  <a:user id="public-user"/>
  <b:user id="admin-user"/>
</record>
~~~

Một ứng dụng chỉ kiểm tra `local-name() = 'user'` có thể lấy nhầm `b:user`, dù nghiệp vụ chỉ cho phép phần tử ở `urn:example:directory:v1`.

| Khái niệm | Ví dụ | Ý nghĩa bảo mật |
| --- | --- | --- |
| **Prefix** | `dir`, `p` | Bí danh cục bộ; không phải danh tính đáng tin của loại phần tử. |
| **Namespace URI** | `urn:example:directory:v1` | Phân biệt các namespace; thường được ứng dụng dùng như định danh, không nhất thiết là URL cần truy cập. |
| **Local name** | `user` | Chỉ tên cục bộ, có thể trùng giữa nhiều namespace. |
| **Expanded name** | `{urn:example:directory:v1}user` | Kết hợp namespace URI và local name để xác định node name. |
| **Namespace declaration** | `xmlns:dir="..."` | Thiết lập mapping trong scope XML, có thể thay đổi ở phần tử con. |
| **Query namespace mapping** | `{"p": "urn:example:directory:v1"}` | Static context của XPath/XQuery; cần được kiểm soát theo hợp đồng. |

**Namespace URI là định danh**, không phải lệnh phải truy cập địa chỉ trên mạng. Việc parser tự tải DTD/XSD hay tài nguyên ngoài phụ thuộc cấu hình khác; đó là một trust boundary riêng.

## 3. Default namespace: nguồn gốc nhiều lỗi chọn sai node

XML có thể sử dụng **default namespace** mà không gắn prefix vào từng element:

~~~xml
<directory xmlns="urn:example:directory:v1">
  <user id="u-100">
    <login>alice</login>
  </user>
</directory>
~~~

Mặc dù tên phần tử được viết `<user>`, **expanded name** của nó là:

~~~text
{urn:example:directory:v1}user
~~~

Nếu bạn dùng **XPath 1.0**, biểu thức:

~~~xpath
/directory/user
~~~

thường **không khớp** các phần tử trên, vì unprefixed element name test trong XPath 1.0 chọn phần tử **không có namespace**.

Cách viết với prefix do **bộ thực thi XPath định nghĩa**, không cần trùng prefix trong XML:

~~~xpath
/d:directory/d:user
~~~

với mapping:

~~~text
d -> urn:example:directory:v1
~~~

**Điểm quan trọng:** Tài liệu XML dùng default namespace **không tự động** khiến XPath 1.0 lấy cùng default namespace cho tên không prefix. Phải cấu hình namespace context khi viết biểu thức.

### 3.1. Đừng áp quy tắc XPath 1.0 cho mọi phiên bản XQuery/XPath

Trong **XPath 2.0 trở lên**, static context có khái niệm **default element/type namespace**, và XQuery hỗ trợ khai báo tương ứng. Nếu default element/type namespace được cấu hình, các tên phần tử không có prefix trong một số biểu thức có thể được phân giải vào namespace đó. Đây là **khác biệt quan trọng với XPath 1.0**.

Ví dụ XQuery:

~~~xquery
declare default element namespace "urn:example:directory:v1";

for $u in /directory/user
return $u/login
~~~

Trong ví dụ này, khai báo default element namespace giúp `directory`, `user` và `login` được hiểu thuộc namespace URI đã chỉ định, theo quy tắc static context của XQuery.

**Không suy luận** rằng bất kỳ engine nào cũng tự áp default namespace của tài liệu XML vào expression. Hãy xác định chính xác XPath/XQuery version, thư viện và cách cấu hình static context.

### 3.2. Default namespace không áp dụng cho unprefixed attribute trong XML

Xét:

~~~xml
<user xmlns="urn:example:directory:v1"
      id="u-100"
      xml:lang="vi"
      xmlns:sec="urn:example:security:v1"
      sec:level="normal"/>
~~~

- Element `user` thuộc `urn:example:directory:v1`.
- Unprefixed attribute `id` **không có namespace**.
- Attribute `xml:lang` thuộc XML namespace chuẩn `http://www.w3.org/XML/1998/namespace`.
- Attribute `sec:level` thuộc `urn:example:security:v1`.

XPath 1.0 thích hợp:

~~~xpath
/d:user/@id
/d:user/@xml:lang
/d:user/@sec:level
~~~

Với mapping `d` và `sec` đúng URI, còn prefix `xml` là prefix được chuẩn XML dành riêng. Đừng tự ý ánh xạ `xml` sang một URI khác.

## 4. Tại sao namespace handling là vấn đề bảo mật?

Có ba nhóm rủi ro nên tách riêng:

1. **XPath/XQuery injection:** user input trở thành cú pháp của XPath/XQuery do ghép chuỗi.
2. **Namespace confusion:** ứng dụng phân giải sai prefix/namespace URI, vô tình chọn node sai loại, bỏ qua phần tử hoặc chọn dữ liệu ngoài ý định.
3. **Authorization failure:** truy vấn đúng ngữ pháp và đúng namespace nhưng vẫn trả entry hoặc field ngoài quyền của người gọi.

Ví dụ ứng dụng cần đọc tên người dùng tại namespace `urn:example:directory:v1`. Một XML từ bên ngoài cố ý chứa hai node cùng local name:

~~~xml
<root xmlns:d="urn:example:directory:v1"
      xmlns:a="urn:example:admin:v1">
  <d:user><d:login>alice</d:login></d:user>
  <a:user><a:login>root</a:login></a:user>
</root>
~~~

Nếu code dùng:

~~~xpath
//*[local-name() = 'user']
~~~

nó có thể chọn **cả hai**. Đây là lỗi chọn node theo local name quá rộng, chưa chắc là XPath injection vì biểu thức có thể hoàn toàn cố định. **Khi có phân quyền theo loại node hoặc nguồn tài liệu, đây có thể làm sai ranh giới truy cập.**

Một truy vấn chính xác hơn chọn cả URI:

~~~xpath
//*[local-name() = 'user'
   and namespace-uri() = 'urn:example:directory:v1']
~~~

Nhưng nếu engine hỗ trợ namespace context, cách **đơn giản và rõ ràng hơn** là dùng QName đã cấu hình prefix:

~~~xpath
//d:user
~~~

với mapping server-side `d → urn:example:directory:v1`.

## 5. Cơ chế injection khi trộn giá trị với XPath expression

Giả sử API tra cứu người dùng theo login. Nếu lập trình viên ghép `login` vào expression:

~~~python
# KHÔNG AN TOÀN: login đến từ nguồn chưa tin cậy.
query = (
    "/d:directory/d:user[d:login='"
    + login
    + "']"
)

matches = root.xpath(query, namespaces={
    "d": "urn:example:directory:v1"
})
~~~

Giá trị `login` không được giữ riêng khỏi cú pháp XPath. Dấu nháy và các ký tự biểu thức do client gửi có thể làm thay đổi ý nghĩa predicate hoặc làm expression không hợp lệ.

**Khắc phục:** dùng **variable binding** qua API mà engine hỗ trợ, thay vì tự escape bằng phép thay chuỗi.

~~~python
matches = root.xpath(
    "/d:directory/d:user[d:login = $wanted]",
    namespaces={"d": "urn:example:directory:v1"},
    wanted=login,
)
~~~

Ở đây:

- Query shape cố định, do server viết.
- Prefix `d` được ánh xạ tới URI cố định do ứng dụng quy định.
- `$wanted` là biến XPath; `login` được truyền làm giá trị.
- Nếu `login` chứa dấu nháy đơn hoặc một đoạn trông giống XPath, nó vẫn là string value.

**Không nhầm:** variable binding bảo vệ **giá trị**, nhưng không tự cho phép dùng biến thay thế **tên element, attribute, axis hoặc operator**.

~~~mermaid
flowchart TD
    A["Input: login, field, namespace option"] --> B["Schema + authorization"]
    B --> C{"Cách dựng biểu thức?"}
    C -->|"Nối raw login"| D["Input vào XPath text"]
    D --> E["XPath parser có thể hiểu như biểu thức"]
    C -->|"Bind biến $wanted"| F["XPath text cố định"]
    F --> G["Chỉ value được truyền riêng"]
    B --> H{"Có field/namespace động?"}
    H -->|"Raw QName/URI"| I["Nguy cơ chọn sai node hoặc đổi query"]
    H -->|"Allowlist mapping"| J["Expanded name do server kiểm soát"]
    J --> F
~~~

## 6. Namespace mapping là cấu trúc truy vấn, không phải dữ liệu tùy ý

Trong XPath 1.0, expression chứa prefix `d` và engine cần một ánh xạ namespace. Cấu hình:

~~~python
NS = {"d": "urn:example:directory:v1"}
~~~

không phải một “biến giá trị” như `$wanted`. Nó **thay đổi cách expression được phân giải**: `d:user` sẽ có nghĩa khác nếu URI trong `NS` khác.

Ví dụ phản mẫu:

~~~python
# RỦI RO về phạm vi truy vấn: client điều khiển URI.
ns_uri = request_body["namespace"]
results = root.xpath(
    "//d:user",
    namespaces={"d": ns_uri},
)
~~~

Nếu client đổi `ns_uri` thành namespace khác có node tên `user`, kết quả sẽ khác, **dù không nối ký tự vào XPath text**.

Đây không nhất thiết là *XPath expression injection* theo nghĩa thay đổi cú pháp biểu thức, nhưng là **thao túng ngữ nghĩa/phạm vi truy vấn**. Nếu sự khác biệt namespace gắn với quyền, nó có thể là lỗi bảo mật nghiêm trọng.

### 6.1. Cố định namespace URI hoặc ánh xạ bằng allowlist

Nếu nghiệp vụ chỉ có một schema:

~~~python
DIRECTORY_NS = "urn:example:directory:v1"
NS = {"d": DIRECTORY_NS}

results = root.xpath(
    "//d:user[d:login = $wanted]",
    namespaces=NS,
    wanted=login,
)
~~~

Nếu hỗ trợ nhiều phiên bản schema, đừng nhận raw URI tùy ý. Cho client chọn một **khóa nghiệp vụ**:

~~~python
ALLOWED_SCHEMAS = {
    "directory-v1": "urn:example:directory:v1",
    "directory-v2": "urn:example:directory:v2",
}

schema_key = request_body["schema"]
schema_uri = ALLOWED_SCHEMAS.get(schema_key)
if schema_uri is None:
    raise ValueError("Unsupported schema")

NS = {"d": schema_uri}
~~~

Đây là allowlist *trong phạm vi chức năng*. Nếu phiên bản v2 chứa dữ liệu nhạy cảm hơn hoặc thuộc tenant khác, vẫn phải xác minh **caller có quyền chọn schema đó**. Một URI có trong allowlist toàn hệ thống chưa chắc được phép dùng ở mọi endpoint.

### 6.2. Tên prefix trong expression có thể tùy chọn, URI không tùy tiện

Trong XML nguồn, prefix có thể là `a`:

~~~xml
<a:user xmlns:a="urn:example:directory:v1"/>
~~~

Nhưng XPath có thể dùng `d:user` nếu `d` được bind cùng URI. Không cần đọc prefix từ XML rồi chép vào expression. Cách **độc lập với prefix của tài liệu nguồn** giúp code ổn định trước các cách viết XML tương đương.

### 6.3. Prefix shadowing trong XML

Một prefix có thể được khai báo lại trên element con:

~~~xml
<root xmlns:p="urn:example:directory:v1">
  <p:user id="ordinary"/>
  <section xmlns:p="urn:example:admin:v1">
    <p:user id="admin"/>
  </section>
</root>
~~~

Hai element `p:user` trông tương tự về prefix nhưng **có expanded name khác nhau**. XPath với `{"d":"urn:example:directory:v1"}` và `//d:user` chỉ nhắm vào đúng namespace, không phụ thuộc việc XML đã dùng lại prefix `p`.

**Đừng so sánh tên node theo `element.prefix` hoặc chuỗi `"p:user"` rồi suy ra quyền.** Ưu tiên cặp namespace URI + local name.

## 7. Python lxml: parsing và XPath variables đúng cách

Thư viện `lxml` sử dụng XPath 1.0 trên nền libxml2 cho API `xpath`. Vì vậy, để truy vấn element ở default namespace hoặc namespace có prefix, cần mapping thích hợp.

### 7.1. Ví dụ an toàn, tự chứa

~~~python
from lxml import etree

DIRECTORY_URI = "urn:example:directory:v1"
NS = {"d": DIRECTORY_URI}

xml_bytes = b"""\
<directory xmlns="urn:example:directory:v1">
  <user id="u-100"><login>alice</login></user>
  <user id="u-101"><login>bob</login></user>
</directory>
"""

# Parser hạn chế tải DTD/entities qua mạng; xem phần parser hardening.
parser = etree.XMLParser(
    resolve_entities=False,
    no_network=True,
    load_dtd=False,
    huge_tree=False,
)
root = etree.fromstring(xml_bytes, parser=parser)

wanted_login = "alice"
users = root.xpath(
    "/d:directory/d:user[d:login = $wanted]",
    namespaces=NS,
    wanted=wanted_login,
)

assert len(users) == 1
assert users[0].get("id") == "u-100"
~~~

Ví dụ trên bảo vệ **đồng thời hai yếu tố**:

1. Tên node `directory`, `user`, `login` được phân giải bằng namespace URI cố định.
2. Giá trị `wanted_login` được bind qua biến XPath, không nối vào expression text.

`XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)` thể hiện chủ ý giảm bề mặt parser. Tuy nhiên, an toàn toàn diện với XML không tin cậy còn phụ thuộc phiên bản libxml2/lxml, cách tải XInclude/XSLT, cấp quyền và các API parser khác. Các option này không thay thế giới hạn tài nguyên và kiểm soát nguồn tài liệu.

### 7.2. Dùng compiled XPath khi gọi nhiều lần

~~~python
query = etree.XPath(
    "/d:directory/d:user[d:login = $wanted]",
    namespaces={"d": DIRECTORY_URI},
)

alice = query(root, wanted="alice")
bob = query(root, wanted="bob")

assert alice[0].get("id") == "u-100"
assert bob[0].get("id") == "u-101"
~~~

`etree.XPath` giúp tái sử dụng expression có **namespace context cố định**, đồng thời truyền giá trị riêng ở từng lần thực thi. Chỉ compile những expression do ứng dụng kiểm soát; compile một chuỗi XPath chưa tin cậy không làm nó tự an toàn.

### 7.3. Đừng cố gắn prefix rỗng cho default namespace trong XPath 1.0 lxml

Một lỗi dễ gặp là nghĩ có thể dùng namespace mapping dạng `{None: URI}` rồi viết `/directory/user` trong `root.xpath`. Với API XPath 1.0 của lxml, **không có default namespace cho unprefixed element name tests theo cách này**; hãy chọn prefix rõ ràng như `d` và viết `/d:directory/d:user`.

Đây là khác biệt với một số API thao tác cây XML như `ElementTree.findall`, nơi **Clark notation** có thể được dùng để biểu diễn expanded name.

## 8. Python ElementTree: Clark notation cho tên cố định

Với `xml.etree.ElementTree` trong Python, tên element sau parse có thể được biểu diễn dưới dạng `{URI}localname`:

~~~python
import xml.etree.ElementTree as ET

xml = """\
<directory xmlns="urn:example:directory:v1">
  <user><login>alice</login></user>
</directory>
"""
root = ET.fromstring(xml)

uri = "urn:example:directory:v1"
users = root.findall(f"{{{uri}}}user")
login = users[0].findtext(f"{{{uri}}}login")

assert login == "alice"
~~~

Đây là **ElementPath API**, chỉ hỗ trợ tập con cú pháp XPath, không đồng nhất với một XPath/XQuery interpreter đầy đủ. Ví dụ sử dụng URI do server định nghĩa. Không dùng format string với `uri` hoặc `localname` lấy tùy ý từ client để chọn node nhạy cảm. Nếu cần tìm theo giá trị từ người dùng, có thể tìm node qua đường dẫn **cố định** rồi so sánh value trong Python, hoặc dùng XPath API hỗ trợ variable binding.

### 8.1. Khi nào nên dùng Clark notation?

- Bạn cần truy cập node có **expanded name cố định** trong cấu trúc XML đã biết.
- Bạn sử dụng API tree traversal hỗ trợ dạng `{uri}local`.
- Bạn muốn tránh phụ thuộc prefix trong tài liệu nguồn.

Không coi Clark notation là cách escape mọi loại XPath string. Đây là **cách biểu diễn tên element**, không phải cơ chế bind giá trị vào một XPath expression tùy ý.

## 9. Java JAXP: NamespaceContext và XPathVariableResolver

Trong Java, `javax.xml.xpath.XPath` cung cấp `setNamespaceContext` để ánh xạ prefix dùng trong expression. Để giữ input ở vai trò dữ liệu, có thể sử dụng `setXPathVariableResolver` rồi đặt biến `$wanted` trong expression.

### 9.1. Thiết lập namespace context an toàn

~~~java
import java.util.Map;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;
import java.util.Iterator;
import java.util.Collections;

final Map<String, String> allowedNamespaces = Map.of(
    "d", "urn:example:directory:v1"
);

NamespaceContext ns = new NamespaceContext() {
    @Override
    public String getNamespaceURI(String prefix) {
        if (prefix == null) {
            throw new IllegalArgumentException("Null prefix");
        }
        if (XMLConstants.XML_NS_PREFIX.equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }
        if (XMLConstants.XMLNS_ATTRIBUTE.equals(prefix)) {
            return XMLConstants.XMLNS_ATTRIBUTE_NS_URI;
        }
        return allowedNamespaces.getOrDefault(
            prefix,
            XMLConstants.NULL_NS_URI
        );
    }

    @Override
    public String getPrefix(String namespaceURI) {
        return allowedNamespaces.entrySet().stream()
            .filter(e -> e.getValue().equals(namespaceURI))
            .map(Map.Entry::getKey)
            .findFirst()
            .orElse(null);
    }

    @Override
    public Iterator<String> getPrefixes(String namespaceURI) {
        String prefix = getPrefix(namespaceURI);
        return prefix == null
            ? Collections.emptyIterator()
            : Collections.singleton(prefix).iterator();
    }
};
~~~

Map `allowedNamespaces` được định nghĩa trong ứng dụng, **không copy từ request**. Những prefix reserved như `xml` có quy tắc riêng; ứng dụng không nên cho client tái định nghĩa chúng.

**Ghi chú:** Đây là ví dụ cách triển khai `NamespaceContext`. Trong ứng dụng thực, có thể dùng utility được kiểm chứng của framework, và xử lý các trường hợp namespace chuẩn, default namespace và multiple prefixes đầy đủ theo hợp đồng.

### 9.2. Bind variable thay vì nối XPath text

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

// doc là Document đã parse an toàn và namespace-aware.
final String wanted = requestedLogin;

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(ns);

xpath.setXPathVariableResolver(name -> {
    if (new QName("wanted").equals(name)) {
        return wanted;
    }
    throw new IllegalArgumentException("Unknown XPath variable");
});

String expression =
    "/d:directory/d:user[d:login = $wanted]";

NodeList result = (NodeList) xpath.evaluate(
    expression,
    doc,
    XPathConstants.NODESET
);
~~~

`NamespaceContext` dùng để phân giải `d:user` và `d:login`; `XPathVariableResolver` dùng cho **value** `$wanted`. Hai API giải quyết hai nhiệm vụ khác nhau. Nếu code phải hỗ trợ nhiều truy vấn song song, không chia sẻ một `XPath` mutable với resolver thay đổi giữa các request nếu chưa kiểm tra thread-safety của implementation.

Để tài liệu DOM có thông tin namespace đúng, parser phải được cấu hình **namespace-aware**. Việc xử lý external entities/DTD cần cấu hình bảo mật riêng, được bàn ở phần sau.

### 9.3. Kiểm tra parser là namespace-aware

~~~java
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);

// Trong môi trường thực, cần áp dụng cấu hình chống XXE phù hợp
// với parser provider/phiên bản trước khi parse XML chưa tin cậy.
~~~

Nếu parser không namespace-aware, các thao tác theo `getNamespaceURI()`/expanded name có thể không hoạt động như mong muốn, làm sai quy tắc kiểm tra node. `setNamespaceAware(true)` chỉ bật xử lý namespace, **không tự phòng XXE**.

## 10. XQuery: static namespace context và external variables

**XQuery** hỗ trợ khai báo namespace trong phần prolog. Các prefix này thuộc **static context** của query và được dùng để phân giải tên phần tử hoặc thuộc tính trong đường dẫn.

Ví dụ:

~~~xquery
xquery version "3.1";

declare namespace d = "urn:example:directory:v1";
declare variable $wanted as xs:string external;

for $user in /d:directory/d:user
where string($user/d:login) = $wanted
return
  <result>
    <login>{string($user/d:login)}</login>
  </result>
~~~

Ứng dụng cung cấp giá trị `$wanted` bằng **API external-variable binding** của XQuery engine đang sử dụng. Không nên tự lấy string bên ngoài rồi thay đoạn `$wanted` trong source query bằng phép nối chuỗi.

Trong ví dụ:

- Namespace `d` được khai báo ở query source do ứng dụng kiểm soát.
- Đường dẫn `/d:directory/d:user` chọn element thuộc đúng namespace URI.
- `$wanted` là **biến giá trị**, không phải một đoạn source XQuery được diễn giải lại.
- Element `<result>` và `<login>` được tạo bởi query ở namespace mặc định của **direct element constructor** trong static context; không nên nhầm namespace của output với namespace của input.

**Ghi chú về phiên bản:** cú pháp và API gắn biến từ host code có khác biệt giữa Saxon, BaseX, eXist-db và các engine XQuery khác. Dạng khai báo ở đây minh họa nguyên tắc query cố định và value binding. Hãy kiểm tra compiler/execution API của engine thực tế thay vì giả định một lời gọi chung áp dụng cho mọi sản phẩm.

### 10.1. Default element namespace và default function namespace

XQuery có thể khai báo:

~~~xquery
declare default element namespace "urn:example:directory:v1";
~~~

Với khai báo này, tên **element** không prefix trong đường dẫn có thể trỏ vào namespace trên theo quy tắc của static context. Điều đó **không đồng nghĩa** unprefixed attribute dùng cùng default namespace, và cũng **không đồng nghĩa** mọi tên hàm đều thuộc namespace đó.

XQuery còn có khái niệm **default function namespace**, được xử lý riêng với element/type namespace. Khi viết query có function do ứng dụng định nghĩa, hãy giữ prefix/namespace hàm rõ ràng, tránh nhập nhằng giữa hàm chuẩn và hàm tùy biến.

### 10.2. Không tạo namespace prolog từ request

Một anti-pattern:

~~~text
Client gửi:
  prefix = "d"
  namespaceUri = "urn:example:admin:v1"
  expression = "/d:directory/d:user"

Ứng dụng tạo source XQuery bằng cách ghép:
  declare namespace d = "<namespaceUri>";
  <expression>
~~~

Ở đây cả URI và expression đều có thể bị client thay đổi; nguy cơ bao gồm **thay đổi query structure, chọn sai namespace, hoặc truy cập tính năng mà XQuery engine cung cấp ngoài nghiệp vụ**.

Cách an toàn hơn:

1. Chọn một **query template cố định** dựa trên use case do server phê duyệt.
2. Chọn namespace schema từ **allowlist** khi cần hỗ trợ nhiều phiên bản.
3. Bind giá trị vào external variables.
4. Giới hạn các chức năng được dùng từ engine, đặc biệt những hàm/extension liên quan đọc tài liệu ngoài.
5. Kiểm tra authorization theo actor, tài liệu, node và thao tác trước khi trả kết quả.

### 10.3. Nếu cần dynamic QName

XQuery/XPath nâng cao có kiểu dữ liệu `xs:QName` hoặc hàm liên quan QName. **QName là tên có cấu trúc**, không phải lời bảo đảm rằng một tên do client chọn được phép sử dụng.

Ví dụ một mô hình cấu hình:

~~~json
{
  "schema": "directory-v1",
  "field": "email",
  "value": "alice@example.test"
}
~~~

Server có thể map:

~~~text
schema=directory-v1 -> namespace urn:example:directory:v1
field=email         -> local name email
field=login         -> local name login
~~~

Sau đó xây XPath/XQuery bằng một **nhánh được định nghĩa sẵn** hoặc API cấu trúc của engine. Nếu tính năng cho phép tạo tên phần tử động, phải xác minh cả **namespace URI và local name**, không chỉ kiểm tra tên có dạng QName hợp lệ. Tránh tự tạo một chuỗi `prefix:local` từ input rồi đưa vào expression.

## 11. Namespace URI và local-name(): tại sao wildcard fallback dễ sai?

Khi gặp XPath không khớp do default namespace, một bản vá vội vàng là bỏ qua namespace:

~~~xpath
//*[local-name() = 'user']
~~~

Đoạn này trả về mọi element có local name `user`, **bất kể namespace**. Trên tài liệu chỉ có một namespace, code có vẻ hoạt động. Nhưng khi có thêm phần tử cùng tên thuộc namespace khác, query có thể chọn nhầm đối tượng.

Ví dụ:

~~~xml
<root xmlns:directory="urn:example:directory:v1"
      xmlns:internal="urn:example:admin:v1">
  <directory:user>
    <directory:login>alice</directory:login>
  </directory:user>
  <internal:user>
    <internal:login>supervisor</internal:login>
  </internal:user>
</root>
~~~

**Sai phạm vi:**

~~~xpath
//*[local-name() = 'user']/*[local-name() = 'login']
~~~

**Ràng buộc cả local name và namespace:**

~~~xpath
//*[local-name() = 'user'
   and namespace-uri() = 'urn:example:directory:v1']
 /*[local-name() = 'login'
    and namespace-uri() = 'urn:example:directory:v1']
~~~

**Ưu tiên khi engine hỗ trợ prefix mapping:**

~~~xpath
//d:user/d:login
~~~

Điều kiện namespace là cần thiết nhưng **chưa đủ** nếu hệ thống có nhiều đường dẫn, tenant hoặc loại tài liệu cùng sử dụng namespace. Cần chọn đúng cấu trúc document và kiểm tra quyền trên node cuối cùng.

### 11.1. Các wildcard trong XPath cũng là lựa chọn cấu trúc

| Name test | Ý nghĩa | Rủi ro khi dùng thiếu suy nghĩ |
| --- | --- | --- |
| `d:user` | Element `user` trong namespace bind tới `d` | Chỉ đúng nếu mapping `d` được kiểm soát. |
| `*:user` | Element `user` trong nhiều namespace ở XPath hỗ trợ wildcard này | Có thể mở rộng sang namespace ngoài chức năng. |
| `d:*` | Mọi element thuộc namespace `d` | Có thể lấy nhiều field hơn cần thiết. |
| `*` | Mọi element phù hợp axis | Quá rộng nếu thay thế một đường dẫn chính xác. |
| `local-name() = 'user'` | Chỉ kiểm tra local name | Không phân biệt namespace URI. |
| `namespace-uri() = 'urn:...'` | Kiểm tra URI | Nên đi kèm local name và đường dẫn phù hợp. |

**Lưu ý phiên bản:** `*:user` là syntax theo các phiên bản XPath/XQuery hỗ trợ wildcard name test dạng này, không phải cú pháp XPath 1.0 tổng quát. Không sao chép cú pháp giữa engines mà chưa xác minh phiên bản.

### 11.2. Khi không nhận diện được schema, fail closed

Nếu nhận tài liệu không thuộc namespace được hỗ trợ, đừng âm thầm chuyển từ query chính xác `//d:user` sang `//*[local-name()='user']` để “lấy cho có”. Tốt hơn:

- Xác định namespace gốc và phiên bản schema được ứng dụng hỗ trợ.
- Từ chối tài liệu có namespace ngoài allowlist hoặc route sang parser tương ứng đã định nghĩa.
- Log mã lỗi có kiểm soát, không log toàn bộ XML chứa PII/secrets.
- Đảm bảo kết quả rỗng không vô tình được diễn giải là “đã xác thực/đủ quyền”.

## 12. Phân biệt namespace XML với tên attribute, ID và type

### 12.1. Unprefixed attribute vẫn không có namespace

Trong:

~~~xml
<d:user xmlns:d="urn:example:directory:v1"
        id="u-100"
        d:status="active"/>
~~~

XPath:

~~~xpath
//d:user/@id
//d:user/@d:status
~~~

`@id` và `@d:status` **không cùng namespace**. Nếu ứng dụng dùng truy vấn `@d:id` để tìm attribute `id` không prefix, nó có thể nhận rỗng và gây quyết định sai.

### 12.2. Namespace của xsi:type và xml:lang

Một số XML dùng những attribute có namespace chuẩn:

~~~xml
<d:user xmlns:d="urn:example:directory:v1"
        xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:type="d:Employee"
        xml:lang="vi"/>
~~~

- `xsi:type` là attribute trong namespace `http://www.w3.org/2001/XMLSchema-instance`.
- `xml:lang` là attribute trong XML namespace đã định nghĩa.
- Giá trị của `xsi:type` là một **lexical QName** mà việc phân giải còn phụ thuộc namespace context hiện tại.

Nếu ứng dụng dùng thông tin type/role từ XML để cấp quyền, không nên tin một attribute do nguồn chưa tin cậy tự khai là bằng chứng authorization. **Attribute có tên namespace hợp lệ không đồng nghĩa dữ liệu bên trong được xác thực**. Schema validation và XML signature validation (nếu được áp dụng) là những cơ chế riêng, có giới hạn và yêu cầu thiết kế của chúng.

### 12.3. Namespace declaration không phải business attribute

`xmlns` và `xmlns:prefix` là các khai báo namespace; chúng có vai trò riêng trong XML data model, không nên coi là một field profile tùy ý. Nếu ứng dụng kiểm tra một chuỗi attribute name giống `xmlns` để ra quyết định nghiệp vụ, khả năng cao đang nhầm giữa cú pháp tài liệu và dữ liệu.

## 13. Namespace mapping, dynamic field và authorization

Có trường hợp API cần hỗ trợ tìm theo `login`, `email` hoặc `status` trong XML. Không nên tạo expression theo công thức:

~~~python
# KHÔNG AN TOÀN: raw field đi thẳng vào XPath text.
xpath_expr = "//d:user/d:" + request_body["field"]
~~~

Dù đã cố định `d`, người gọi vẫn được chèn một đoạn cú pháp hoặc chọn field ngoài hợp đồng.

### 13.1. Ánh xạ field nghiệp vụ sang expression cố định

~~~python
FIELDS = {
    "login": "./d:login",
    "email": "./d:email",
    "status": "./d:status",
}

key = request_body["field"]
path = FIELDS.get(key)
if path is None:
    raise ValueError("Unsupported field")

# path chỉ là chuỗi hằng do ứng dụng khai báo.
nodes = user_element.xpath(
    path,
    namespaces={"d": "urn:example:directory:v1"},
)
~~~

Ánh xạ này cần được **giới hạn theo endpoint và role**, không nên công khai một allowlist toàn bộ XML schema rồi để mọi API truy xuất mọi trường.

### 13.2. Có thể dùng một template query cố định với nhiều điều kiện

Ví dụ tìm user theo login và email:

~~~python
matched = root.xpath(
    (
        "/d:directory/d:user"
        "[d:login = $login and d:email = $email]"
    ),
    namespaces={"d": "urn:example:directory:v1"},
    login=requested_login,
    email=requested_email,
)
~~~

Điều kiện `and`, các node test và namespace URI đều do server kiểm soát; chỉ **giá trị** được bind. Nếu có optional filters, ứng dụng có thể chọn một trong số các expression hằng hoặc dùng query-building API có cấu trúc. Không nối nguyên một predicate do client tự tạo.

### 13.3. Tránh nhầm “query đúng namespace” với “query đúng quyền”

Một query có thể vừa **không bị XPath injection**, vừa **đúng expanded name**, nhưng vẫn trả bản ghi của tenant khác. Ví dụ tài liệu chứa nhiều user `d:user`, code cần thêm ràng buộc tenant được lấy từ ngữ cảnh xác thực, không phải từ yêu cầu tự khai.

~~~python
matched = root.xpath(
    (
        "/d:directory/d:user"
        "[d:tenantId = $tenant and d:login = $login]"
    ),
    namespaces={"d": "urn:example:directory:v1"},
    tenant=authenticated_tenant_id,
    login=requested_login,
)
~~~

Nếu danh tính tenant nằm ngoài XML hoặc cần quan hệ khác, có thể phải kiểm tra lại permission tại service. **Variable binding không tự làm dữ liệu có quyền**, cũng như correct namespace resolution không tự xác thực nguồn dữ liệu.

## 14. XML parser hardening: namespace-aware khác với XXE prevention

**Namespace handling** được cấu hình ở parser hoặc XPath engine. Nhưng XML parser còn có các tính năng xử lý **DOCTYPE, external entities, external DTD, XInclude, schema resolution** và giới hạn tài nguyên. Nếu ứng dụng nhận XML chưa tin cậy, các tính năng mở rộng tài liệu có thể tạo rủi ro **XXE**, đọc tài nguyên ngoài hoặc cạn kiệt tài nguyên tùy môi trường.

Phải phân biệt:

| Vấn đề | Nguyên nhân | Phòng vệ chính |
| --- | --- | --- |
| XPath/XQuery injection | Giá trị trở thành expression source | Variable binding, query cố định. |
| Namespace confusion | Prefix/URI/local name phân giải sai hoặc query quá rộng | Namespace context cố định, expanded-name checks, schema allowlist. |
| XXE / external resource access | Parser/engine cho phép tham chiếu hoặc truy xuất tài nguyên ngoài không kiểm soát | Tắt/tách quyền external DTD/entities, resolver policy, network/file restrictions. |
| XML resource exhaustion | Input quá lớn/sâu, entity expansion, query tốn tài nguyên | Size/depth/time limits, parser hardening, query limits. |
| Broken authorization | Dùng query đúng nhưng chọn tài nguyên ngoài quyền | Tenant/actor/target/action authorization. |

### 14.1. Java DOM parser cần cả namespace-aware và bảo vệ XML

Ví dụ dưới đây minh họa cấu hình khi ứng dụng **không cần DTD/external entity**:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);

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
    XMLConstants.FEATURE_SECURE_PROCESSING,
    true
);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

**Quan trọng:** Các feature có thể không được hỗ trợ bởi mọi parser provider hoặc JAXP version. Đừng âm thầm bắt lỗi cấu hình rồi parse dữ liệu không tin cậy với thiết lập mặc định; **fail closed** hoặc thay parser có hỗ trợ chính sách mong muốn. Kiểm tra toàn bộ đường xử lý XML, kể cả parse thứ hai, XSLT transform hoặc schema validator.

### 14.2. XQuery và các hàm truy cập tài liệu ngoài

Một XQuery engine có thể hỗ trợ hàm `fn:doc()`, `fn:collection()`, `fn:unparsed-text()` hoặc extension/module tùy triển khai. Nếu client được gửi XQuery source tùy ý hoặc URI tài nguyên, câu chuyện không còn chỉ là injection tại một value: ứng dụng đang trao quyền **truy vấn/chọn tài nguyên** cho người gọi.

Cần:

- Không thực thi raw XQuery expression do client cung cấp khi không phải chức năng quản trị có kiểm soát.
- Cấu hình resolver/resource access, sandbox và quyền filesystem/network theo engine.
- Cấp database identity ít quyền cho các collection/tài liệu mà query có thể truy cập.
- Dùng query template đã duyệt và external-variable binding cho input.
- Giới hạn thời gian, bộ nhớ, kích thước tài liệu và số kết quả.

Việc một namespace URI có dạng `https://example.test/schema` **không tự có nghĩa** XQuery sẽ tải URL đó. External resource access chỉ xảy ra khi parser/engine dùng một tính năng hoặc resolver có khả năng truy xuất tài nguyên.

## 15. Second-order injection qua XML lưu trữ và dịch vụ trung gian

Giả sử hệ thống nhận XML từ đối tác, lưu vào database, rồi một batch job tìm kiếm user theo trường được cấu hình trong metadata của bản ghi. Dữ liệu lúc này đi qua:

~~~text
Partner XML / HTTP request
        |
        v
Parse XML -> lưu XML + metadata
        |
        v
Queue / database / cache
        |
        v
Batch job xây XPath/XQuery
        |
        v
XPath interpreter -> kết quả hoặc thay đổi
~~~

Một record đã lưu không tự trở nên đáng tin. Các rủi ro có thể gồm:

- Field lookup do record bên ngoài cung cấp được nối thành XPath axis/path.
- Namespace mapping đọc từ metadata bên ngoài khiến `d:user` trỏ đến namespace khác.
- Giá trị tìm kiếm được nối vào predicate thay vì bind.
- Job không kiểm tra tenant/permission vì cho rằng dữ liệu đến từ workflow nội bộ.
- Output được render sang HTML mà không output encoding, gây XSS ở một interpreter khác.

Biện pháp: lưu **khóa nghiệp vụ** như `schema=directory-v1` và `field=login`, map chúng sang namespace/path **do ứng dụng kiểm soát** ở thời điểm sử dụng, bind value vào query, và kiểm tra quyền tại service thực thi.

## 16. Namespace collision và kiểm thử bằng dữ liệu đối chứng

Một bộ test tốt phải chứa **hai node có cùng local name nhưng khác namespace URI**. Nếu chỉ test một XML có duy nhất một namespace, lỗi chọn theo `local-name()` dễ bị bỏ qua.

### 16.1. Ví dụ test với lxml

~~~python
from lxml import etree

DOCUMENT = b"""\
<root xmlns:pub="urn:example:directory:v1"
      xmlns:adm="urn:example:admin:v1">
  <pub:user id="public">
    <pub:login>alice</pub:login>
  </pub:user>
  <adm:user id="private">
    <adm:login>alice</adm:login>
  </adm:user>
</root>
"""

root = etree.fromstring(
    DOCUMENT,
    parser=etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        huge_tree=False,
    ),
)

selected = root.xpath(
    "//d:user[d:login = $wanted]",
    namespaces={"d": "urn:example:directory:v1"},
    wanted="alice",
)

assert [node.get("id") for node in selected] == ["public"]

# Phản chứng: local-name() không phân biệt namespace.
too_broad = root.xpath("//*[local-name() = 'user']")
assert len(too_broad) == 2
~~~

Ở đây test cho thấy prefix `d` trong XPath không cần xuất hiện trong XML; nó chỉ cần map tới cùng URI với `pub`.

### 16.2. Test một giá trị có ký tự giống XPath

~~~python
user_controlled_value = "x' or '1'='1"

selected = root.xpath(
    "//d:user[d:login = $wanted]",
    namespaces={"d": "urn:example:directory:v1"},
    wanted=user_controlled_value,
)

# Giá trị khác "alice", nên không chọn cả hai node.
assert selected == []
~~~

Ví dụ dùng một chuỗi biểu thức **chỉ để kiểm thử ranh giới dữ liệu/cú pháp trong môi trường cho phép**. Không dùng giá trị này như XPath source. Kết quả cho thấy biến được diễn giải như literal string, không như predicate bổ sung.

### 16.3. Test prefix shadowing

~~~python
SHADOWED = b"""\
<root xmlns:p="urn:example:directory:v1">
  <p:user id="public"/>
  <section xmlns:p="urn:example:admin:v1">
    <p:user id="private"/>
  </section>
</root>
"""

root2 = etree.fromstring(SHADOWED)
selected2 = root2.xpath(
    "//d:user",
    namespaces={"d": "urn:example:directory:v1"},
)
assert [node.get("id") for node in selected2] == ["public"]
~~~

Kết quả phải phụ thuộc **expanded name**, không phụ thuộc chuỗi prefix mà tài liệu nguồn sử dụng.

## 17. Ma trận kiểm thử cho namespace handling

| Ca thử | Dữ liệu/điều kiện | Kết quả an toàn mong đợi |
| --- | --- | --- |
| Default namespace | XML dùng `xmlns="urn:example:directory:v1"` | XPath 1.0 dùng prefix mapping, chọn đúng node. |
| Prefix bất kỳ | XML dùng `pub:`, query dùng `d:` cùng URI | Query vẫn đúng theo expanded name. |
| Prefix rebind | `p` trỏ sang URI khác ở node con | Không chọn node ngoài namespace cho phép. |
| Cùng local name | `user` xuất hiện trong directory và admin namespace | Không trộn tập node giữa hai namespace. |
| Unknown namespace URI | Root hoặc schema URI ngoài allowlist | Từ chối hoặc xử lý theo nhánh đã định, không fallback rộng. |
| Client đổi namespace mapping | URI do client tự khai | Không chấp nhận raw URI; kiểm tra schema key/role. |
| Client đổi local name/path | `field`, `path` hoặc `axis` tùy ý | Chỉ dùng mapping/nhánh query do server định nghĩa. |
| XPath value có dấu nháy | Login string chứa `'`, `"`, ký tự toán tử | Không đổi predicate/query shape; dùng variable binding. |
| Attribute không prefix | `id="u-100"` trong element thuộc default namespace | `@id` khớp, không nhầm `@d:id`. |
| Attribute có prefix | `xml:lang`, `sec:level` | Phân giải đúng URI dành riêng và URI ứng dụng. |
| XPath/XQuery version | XPath 1.0 so với XQuery có default element namespace | Không dựa vào giả định default namespace chung. |
| Scope authorization | Tài liệu chứa node của tenant A và B | Không trả node B khi caller chỉ có quyền A. |
| XML parser XXE | XML thử có DOCTYPE/external entity | Bị chặn theo chính sách parser, không truy xuất tài nguyên ngoài. |
| Resource exhaustion | XML quá lớn/sâu hoặc query đắt đỏ | Có giới hạn và lỗi được kiểm soát. |
| Stored XML/second-order | Prefix URI và field được đọc từ queue/database | Mapping và quyền được kiểm tra lại trước query. |
| Multiple query engines | Một pipeline dùng XPath và XQuery ở các bước khác nhau | Static context/namespace/variable binding được kiểm chứng ở mỗi engine. |

### 17.1. Kiểm tra statement shape và side effect

Đừng chỉ xác nhận rằng một XPath trả về danh sách rỗng. Với nghiệp vụ bảo mật, cần biết:

- Truy vấn có **chọn sai namespace** nhưng trả rỗng, khiến code rơi vào nhánh “không có policy ⇒ cho phép” hay không?
- Một request bị từ chối có tạo side effect trước khi authorization hoàn tất không?
- XML payload có làm parser truy cập file/network ngoài dự kiến không?
- Một query có trả lại **node hoặc thuộc tính không được quyền xuất** dù path đúng không?
- Test có chạy đúng **phiên bản interpreter và parser** như production không?

Nếu code dùng XPath để chọn policy hoặc role, nên đặt nguyên tắc **fail closed** khi không giải quyết được namespace/schema hoặc khi thiếu thông tin quyền.

## 18. Quy trình review đường dữ liệu XML/XPath/XQuery

Một cách rà soát thực tế:

1. **Nguồn dữ liệu:** liệt kê XML/JSON/HTTP/DB/queue có thể ảnh hưởng query hoặc namespace mapping.
2. **Parser:** xác định parser nào, có namespace-aware không, có tải DTD/entity/URI ngoài không và giới hạn tài nguyên thế nào.
3. **Static context:** liệt kê prefix, namespace URI, default element namespace và phiên bản XPath/XQuery.
4. **Query shape:** tìm nơi nối chuỗi vào expression, dynamic path, QName hoặc XQuery prolog.
5. **Value binding:** bảo đảm các scalar do người dùng cung cấp được truyền qua API biến mà engine hỗ trợ.
6. **Structural allowlist:** giới hạn schema version, URI, local name, attribute, axis, field và sort lựa chọn từ bên ngoài.
7. **Expanded-name checks:** kiểm tra nhầm prefix/local-name và khả năng cùng local name ở namespace khác.
8. **Authorization:** xác minh actor, document, node, tenant, action và output projection.
9. **External resource access:** kiểm tra XQuery document functions, schema resolver, XInclude/XSLT và quyền file/network.
10. **Observability/tests:** test namespace collision, prefix rebind, giá trị có dấu nháy, XML không hợp lệ và side effect.

Các câu hỏi này áp dụng cả với query chạy trong API request và worker/batch job xử lý XML đã lưu.

## 19. Những hiểu nhầm thường gặp

**“XML prefix là danh tính của node.”** Không. Prefix có thể thay đổi hoặc được khai báo lại; expanded name dựa trên namespace URI và local name.

**“XML dùng default namespace nên XPath không prefix sẽ tự nhận ra.”** Không đúng với XPath 1.0 name test; cần prefix mapping rõ ràng. XPath 2+/XQuery có default element/type namespace tùy static context nên phải phân biệt phiên bản.

**“Chỉ cần dùng local-name() để tránh vấn đề namespace.”** Query có thể chọn node cùng tên ở namespace khác, gây sai phạm vi. Ưu tiên ràng buộc namespace URI và đường dẫn cụ thể.

**“Variable binding cho login làm mọi thứ an toàn.”** Nó tách **giá trị**, nhưng tên node, namespace mapping, axis hoặc document URI do client quyết định vẫn có thể vượt phạm vi cho phép.

**“Có QName hợp lệ là được chọn.”** QName đúng ngữ pháp không đồng nghĩa node/field thuộc chức năng hoặc được quyền truy cập; cần allowlist và authorization.

**“Prefix trong XPath phải trùng prefix trong XML.”** Không. Hai prefix khác nhau vẫn trỏ cùng expanded name nếu được bind cùng namespace URI.

**“Default namespace áp dụng cho cả attribute không prefix.”** Không. Unprefixed attribute trong XML không tự được gán default namespace.

**“Namespace URI là URL nên XML parser luôn phải tải nó.”** Không. Namespace URI là định danh; tải tài nguyên ngoài là hành vi riêng của parser/engine/resolver.

**“Bật namespace-aware đồng nghĩa đã chống XXE.”** Không. Namespace processing và external entity/DTD policy là hai cấu hình độc lập.

**“XML đúng schema thì đã có quyền truy cập.”** Schema validation kiểm tra cấu trúc/kiểu theo hợp đồng; authorization của caller là lớp riêng.

**“Dữ liệu XML trong DB đã đáng tin.”** Nó có thể bắt nguồn từ client/đối tác và bị diễn giải ở XPath/XQuery sink sau này; phải bind và chọn namespace/path an toàn mỗi lần.

**“Chỉ cần lọc dấu nháy đơn là hết XPath injection.”** Lọc ký tự có thể phá dữ liệu hợp lệ và không xử lý mọi ngữ cảnh. Dùng variable binding và tránh raw query source.

## 20. Checklist triển khai

1. **Namespace identity:** Code so sánh theo expanded name, không dựa vào prefix raw?
2. **XPath version:** Đã biết XPath 1.0/2.0/3.x và XQuery version, default element namespace áp dụng ra sao?
3. **Namespace mapping:** Các URI/prefix quan trọng do server định nghĩa hoặc được allowlist theo schema/role?
4. **Default namespace:** Truy vấn XPath 1.0 có prefix rõ ràng cho element nằm trong default namespace?
5. **Attribute:** Có phân biệt `@id` với namespaced attribute như `@d:id`?
6. **Binding:** Mọi input scalar đi qua XPath variable hoặc XQuery external variable API, không nối chuỗi?
7. **Dynamic structure:** Element/attribute path, axis, sort key, QName có mapping/nhánh cố định?
8. **Wildcard:** Có tránh dùng `local-name()` hoặc `*` làm fallback bỏ qua namespace/authorization?
9. **Schema version:** Tài liệu có namespace ngoài allowlist bị từ chối hoặc route theo một kế hoạch rõ?
10. **Parser:** Namespace-aware được bật khi cần; DTD/entities/network/resource resolver được khóa theo policy?
11. **XQuery resources:** Các hàm đọc tài liệu ngoài và module/extension được hạn chế theo quyền?
12. **Authorization:** Actor/tenant/document/node/field/action được xác minh độc lập với XPath correctness?
13. **Second-order:** Namespace metadata và field lưu ở DB/queue được kiểm tra lại khi tái sử dụng?
14. **Tests:** Có default namespace, prefix alias, prefix rebind, URI collision, attribute và payload giá trị đặc biệt?
15. **Monitoring:** Lỗi parser/query và truy cập bất thường được ghi nhận mà không lộ XML chứa secrets?

## 21. Câu hỏi tự đánh giá

**Câu 1.** XML có `<directory xmlns="urn:example:directory:v1">`. Vì sao XPath 1.0 `/directory/user` không tìm được phần tử `user`?

**Trả lời:** Phần tử `user` thuộc default namespace URI, trong khi unprefixed name test của XPath 1.0 khớp phần tử không có namespace. Phải bind một prefix như `d` vào URI và dùng `/d:directory/d:user`.

**Câu 2.** XML dùng prefix `pub`, còn XPath dùng prefix `d`. Có sai không?

**Trả lời:** Không. Prefix trong query và XML không cần trùng; nếu cả hai cùng chỉ `urn:example:directory:v1` thì expanded name được phân giải đúng.

**Câu 3.** Hai element đều có local name `user`, một thuộc namespace directory và một thuộc namespace admin. Có thể dùng `//*[local-name()='user']` để chọn user công khai không?

**Trả lời:** Không nên. Biểu thức đó bỏ qua namespace nên có thể chọn cả hai. Dùng QName với prefix mapping cố định hoặc kiểm tra đồng thời local name, namespace URI và phạm vi đường dẫn.

**Câu 4.** Bind `$login` rồi nhưng cho client tùy ý đổi mapping `d → namespace URI`. Đã an toàn chưa?

**Trả lời:** Chưa. Binding bảo vệ value, còn namespace mapping quyết định node `d:user` nghĩa là gì. Cần URI allowlist và authorization theo schema/tài liệu.

**Câu 5.** Một element thuộc default namespace có attribute `id` không prefix. XPath `@d:id` có đúng không?

**Trả lời:** Không nếu attribute thực sự là `id` không prefix. Default namespace của XML áp dụng cho element, không tự áp cho unprefixed attribute. Phải dùng `@id`.

**Câu 6.** Lúc parser không chọn được node, có nên tự chuyển XPath sang `local-name()` để tránh lỗi không?

**Trả lời:** Không mặc định. Cách này có thể mở rộng truy vấn sang namespace nhạy cảm. Nên xác minh schema/namespace, xử lý tài liệu ngoài hợp đồng theo chính sách fail closed và test dữ liệu có cùng local name ở nhiều namespace.

**Câu 7.** Namespace-aware và chống XXE có phải cùng một cấu hình không?

**Trả lời:** Không. Namespace-aware giúp parser gán đúng namespace URI/local name. Chống XXE liên quan DOCTYPE, entities, resolvers và truy cập file/network; phải được xử lý độc lập.

## 22. Ghi nhớ

**Namespace handling đúng nghĩa là phân giải tên XML theo namespace URI và local name, không dựa vào prefix bề mặt.** Trong XPath 1.0, element thuộc default namespace cần được truy vấn với prefix mapping rõ ràng; XQuery/XPath các phiên bản sau có static context cho default element/type namespace và cần hiểu đúng ngữ nghĩa của engine. Các prefix trong XML và XPath có thể khác nhau mà vẫn chỉ cùng expanded name.

**Chống XPath/XQuery injection cần giữ đồng thời hai ranh giới:** giá trị chưa tin cậy phải truyền qua **variable binding**, còn **query shape, namespace mapping, QName/field và tài nguyên được truy vấn** phải do ứng dụng kiểm soát hoặc được chọn qua allowlist có phân quyền. Kết hợp namespace-aware parsing, parser/XXE hardening, kiểm tra actor/tenant/node, giới hạn tài nguyên và bộ test có namespace collision để tránh cả injection lẫn chọn sai dữ liệu. Đây là một ứng dụng cụ thể của nguyên tắc chung trong module: **không để dữ liệu từ trust boundary thấp tự quyết định cú pháp hay quyền của interpreter**.
