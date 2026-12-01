# XPath variable binding: tách giá trị khỏi biểu thức truy vấn XML

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **XPath variable binding** và lý do nó ngăn dữ liệu không tin cậy trở thành cú pháp XPath.
2. Phân biệt biểu thức XPath cố định, biến XPath, kiểu giá trị được bind, namespace và **cấu trúc đường dẫn** mà ứng dụng phải tự kiểm soát.
3. Viết truy vấn XML an toàn bằng **Python lxml** và **Java JAXP XPathVariableResolver** mà không nội suy trực tiếp chuỗi đầu vào vào biểu thức.
4. Nêu được điểm giống và khác giữa XPath variables với **XQuery external variables**, bao gồm các giới hạn về API, phiên bản và quyền truy cập nguồn XML.
5. Thiết kế allowlist khi cần chọn động element/attribute, chống injection qua XPath được lưu trước, đồng thời phân biệt XPath injection với XXE và XSS.
6. Kiểm thử rằng giá trị có dấu nháy, toán tử, Unicode hoặc dữ liệu sau giải mã vẫn chỉ được so sánh như **dữ liệu**, không làm thay đổi logic truy vấn hay quyền truy cập.

Bài thuộc chương **XPath và XQuery** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Phạm vi module là tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding và phòng vệ theo ngữ cảnh. Trọng tâm trực tiếp ở đây là **XPath variable binding**: giữ biểu thức truy vấn cố định và truyền **giá trị** qua cơ chế biến của bộ đánh giá XPath.

## 1. XPath là gì? Vì sao có injection?

**XPath** là ngôn ngữ biểu thức dùng để định vị và chọn các node trong dữ liệu XML. Nó thường xuất hiện trong trình xử lý XML, tích hợp SOAP, công cụ quản lý cấu hình, XML database, hệ thống tài liệu và một số thành phần kiểm tra dữ liệu. Một biểu thức XPath có thể chỉ đến node, kiểm tra predicate, so sánh chuỗi/số hoặc gọi các hàm mà engine hỗ trợ.

Giả sử dữ liệu thử nghiệm là:

~~~xml
<users>
  <user id="1" tenant="tenant-42">
    <name>alice</name>
    <role>reader</role>
  </user>
  <user id="2" tenant="tenant-42">
    <name>O'Neil</name>
    <role>editor</role>
  </user>
  <user id="3" tenant="tenant-99">
    <name>alice</name>
    <role>admin</role>
  </user>
</users>
~~~

Biểu thức XPath 1.0:

~~~xpath
/users/user[@tenant = 'tenant-42' and name = 'alice']
~~~

chọn `user` thỏa hai điều kiện: attribute `tenant` bằng chuỗi cố định và phần tử con `name` bằng `alice`.

Nếu một API nhận `name` từ client rồi lắp ghép vào XPath:

~~~python
# SAI: name được chèn trực tiếp vào mã XPath.
name = request_data["name"]
expression = "/users/user[name = '" + name + "']"
results = root.xpath(expression)
~~~

thì một tên hợp lệ như `O'Neil` cũng có thể phá cú pháp chuỗi. Các đoạn văn bản có dạng toán tử hoặc predicate còn có thể làm điều kiện XPath đổi nghĩa. Đây là **XPath injection**: dữ liệu không tin cậy được trình đánh giá XPath phân tích thành cú pháp, chứ không còn là giá trị đơn thuần.

### Hình dung ranh giới tin cậy

~~~mermaid
flowchart LR
    A["Form / HTTP / XML / database"] --> B["Parse và validate kiểu"]
    B --> C["Giá trị không tin cậy"]
    D["XPath expression cố định do code định nghĩa"] --> E["XPath evaluator"]
    C --> F["Variable binding API"]
    F --> E
    E --> G["Node kết quả trong phạm vi quyền"]
~~~

**Cú pháp** do ứng dụng kiểm soát; **giá trị biến** đến từ dữ liệu nhưng được truyền theo cơ chế mà engine hiểu là giá trị. Sơ đồ chưa bao gồm toàn bộ kiểm soát phân quyền: quyền đọc tài liệu XML và nguồn dữ liệu vẫn phải được kiểm tra riêng.

## 2. Cách XPath injection làm đổi ý nghĩa truy vấn

Giả sử lập trình viên xây:

~~~text
XPath template (không an toàn):
/users/user[name = '<giá trị client>']
~~~

Nếu đầu vào được chèn vào vị trí chuỗi, những ký tự có ý nghĩa trong XPath như `'`, `"`, `[`, `]`, `(`, `)`, `/`, `=` hoặc các từ khóa toán tử có thể được parser hiểu thành cú pháp mới tùy ngữ cảnh.

Ví dụ một giá trị thử nghiệm dùng để **kiểm tra khả năng mở rộng điều kiện**:

~~~text
x' or '1'='1
~~~

Khi bị nội suy không an toàn vào biểu thức có dấu nháy đơn, nó có thể tạo một predicate được hiểu tương đương:

~~~xpath
/users/user[name = 'x' or '1'='1']
~~~

Vì so sánh hằng chuỗi `'1'='1'` đúng, predicate này không còn lọc theo tên như ý định. Mức ảnh hưởng thực tế phụ thuộc biểu thức gốc, dữ liệu XML, engine và quyền của tiến trình đang thực thi.

Đây là một **ví dụ để học cách phát hiện lỗi**, không phải một chuỗi có tác dụng chung cho mọi biểu thức XPath. Đổi dấu nháy, vị trí biến, ngữ cảnh predicate hoặc phiên bản engine có thể làm ví dụ trên không còn phù hợp.

### Hậu quả có thể gặp

| Mục tiêu bị ảnh hưởng | Ví dụ tác động |
|---|---|
| Tính toàn vẹn của bộ lọc | Trả về nhiều node hơn điều kiện ban đầu |
| Xác thực/phân quyền sai | Bỏ qua một điều kiện tên, tenant hoặc vai trò nếu ứng dụng dựa vào XPath ghép chuỗi |
| Bảo mật dữ liệu | Chọn nhầm node, trường, nhánh XML không thuộc phạm vi người gọi |
| Độ sẵn sàng | Tạo biểu thức nặng hoặc làm phát sinh lỗi đánh giá liên tục |
| Thành phần phía sau | Đưa kết quả không mong đợi sang HTML, template, database hoặc tác vụ khác |

XPath injection không đồng nghĩa lúc nào cũng thực thi được mã hệ điều hành; khả năng gọi hàm, truy cập tài nguyên hoặc gây tác động khác là **phụ thuộc engine và môi trường**. Không suy diễn một lỗi XPath chỉ có thể gây trả sai kết quả, cũng không mặc định nó có mọi quyền như ứng dụng.

## 3. XPath variable binding là gì?

Thay vì nhét input vào XPath source, hãy để XPath có **biến**:

~~~xpath
/users/user[@tenant = $tenant and name = $name]
~~~

Sau đó gọi API của XPath engine, truyền:

~~~text
tenant = "tenant-42"
name   = "O'Neil"
~~~

Khi thực hiện đúng qua API variable binding, `O'Neil` là một giá trị string để so sánh với `name`, không phải một phần của văn bản XPath. Một đầu vào trông như `x' or '1'='1` cũng chỉ là chuỗi cần tìm.

### Phân biệt giá trị và cấu trúc

| Thành phần | Vai trò | Có thể nhận tùy ý từ client không? |
|---|---|---|
| `/users/user` | Đường dẫn XML | Không; chọn bằng code/allowlist |
| `[@tenant = ...]` | Cấu trúc predicate | Không; do code quyết định |
| `$tenant` | Biến có tên trong XPath source | Tên biến do code định nghĩa |
| Giá trị của `$tenant` | Dữ liệu dùng để so sánh | Có thể đến từ context đã xác minh |
| `$name` | Biến có tên trong biểu thức | Tên biến do code định nghĩa |
| Giá trị của `$name` | Dữ liệu tìm kiếm | Có thể đến từ client sau validation |
| `and`, `or`, `contains()` | Toán tử/hàm XPath | Không chèn raw input vào cú pháp |
| Namespace prefix | Một phần cú pháp QName/path | Mapping do ứng dụng kiểm soát |

**Bind variable không phải thay chuỗi.** Một hàm tự viết để `replace("$name", userInput)` không được coi là variable binding. Nó có thể biến input thành cú pháp khi XPath được phân tích lần tiếp theo.

## 4. Ví dụ Python lxml: XPath với biến thực sự

Thư viện **lxml** hỗ trợ XPath variables qua keyword arguments khi đánh giá biểu thức. Ví dụ hoàn chỉnh với XML trong bộ nhớ:

~~~python
from lxml import etree

XML_DATA = b"""<users>
  <user id="1" tenant="tenant-42">
    <name>alice</name><role>reader</role>
  </user>
  <user id="2" tenant="tenant-42">
    <name>O'Neil</name><role>editor</role>
  </user>
  <user id="3" tenant="tenant-99">
    <name>alice</name><role>admin</role>
  </user>
</users>"""

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
)
root = etree.fromstring(XML_DATA, parser=parser)

# Biểu thức được lập trình viên định nghĩa, không nội suy user input.
find_by_name = etree.XPath(
    "/users/user[@tenant = $tenant and name = $name]"
)

tenant_from_auth = "tenant-42"  # Đã xác thực/quyết định ở backend.
name_from_request = "O'Neil"

matches = find_by_name(
    root,
    tenant=tenant_from_auth,
    name=name_from_request,
)

print([user.get("id") for user in matches])  # ['2']
~~~

Hai thông số `tenant` và `name` được truyền **riêng khỏi chuỗi XPath**. XPath source không cần thay đổi khi tên chứa dấu nháy đơn, toán tử hay khoảng trắng.

### Test trường hợp chuỗi giống cú pháp XPath

~~~python
suspected_expression = "x' or '1'='1"
matches = find_by_name(
    root,
    tenant="tenant-42",
    name=suspected_expression,
)

print(matches)  # [] với XML ví dụ vì không có tên nguyên văn này.
~~~

Tập kết quả rỗng không đến từ việc chặn ký tự `'` hoặc từ khóa `or`, mà vì **giá trị chuỗi không khớp** tên nào trong XML. Nếu dữ liệu thực có một tên đúng bằng chuỗi đó, kết quả hợp lệ sẽ chứa người có tên tương ứng.

### Sử dụng hàm contains() mà vẫn bind giá trị

~~~python
find_contains = etree.XPath(
    "/users/user[@tenant = $tenant and contains(name, $term)]"
)

matches = find_contains(
    root,
    tenant="tenant-42",
    term="Neil",
)
print([user.get("id") for user in matches])  # ['2']
~~~

`contains()` được viết trong XPath source do code quản lý; `term` chỉ là string dùng cho hàm. Không ghép `term` thành một literal trong biểu thức.

**Lưu ý:** đây là cú pháp và API của `lxml.etree.XPath`, không phải quy tắc áp dụng tự động cho mọi XPath implementation. Việc engine hỗ trợ variable binding, kiểu giá trị được bind và thời điểm biên dịch biểu thức phải được xác minh theo thư viện cụ thể.

## 5. Ví dụ Java JAXP: XPathVariableResolver

Java cung cấp API `javax.xml.xpath.XPath` và `XPathVariableResolver`. Ứng dụng có thể đặt một resolver để engine lấy **giá trị của biến** khi đánh giá XPath, thay vì chèn dữ liệu vào biểu thức.

Ví dụ dưới giả định `Document doc` đã được parse an toàn và chứa XML phù hợp:

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class UserLookup {
    public static NodeList findUsers(
            Document doc,
            String authenticatedTenant,
            String requestedName) throws Exception {

        if (authenticatedTenant == null || authenticatedTenant.isBlank()) {
            throw new IllegalArgumentException("Missing tenant");
        }
        if (requestedName == null || requestedName.length() > 100) {
            throw new IllegalArgumentException("Invalid name");
        }

        XPath xpath = XPathFactory.newInstance().newXPath();

        // Resolver là API được XPath engine sử dụng để nhận giá trị biến.
        xpath.setXPathVariableResolver((QName variable) -> {
            String namespace = variable.getNamespaceURI();
            if (!namespace.isEmpty()) {
                throw new IllegalArgumentException("Unknown variable namespace");
            }

            if ("tenant".equals(variable.getLocalPart())) {
                return authenticatedTenant;
            }
            if ("name".equals(variable.getLocalPart())) {
                return requestedName;
            }
            throw new IllegalArgumentException("Unknown XPath variable");
        });

        XPathExpression expression = xpath.compile(
            "/users/user[@tenant = $tenant and name = $name]"
        );

        return (NodeList) expression.evaluate(doc, XPathConstants.NODESET);
    }
}
~~~

Những điều cần hiểu:

1. `XPathVariableResolver` nhận **QName của biến** cần giải quyết; resolver trả đối tượng giá trị mà engine chuyển sang kiểu XPath phù hợp.
2. `$tenant` và `$name` là các tên biến trong **biểu thức cố định**; không phải tên field client tự chọn.
3. `requestedName` nằm trong giá trị trả từ resolver. Nó không được nội suy vào `xpath.compile(...)`.
4. `XPathConstants.NODESET` yêu cầu kết quả dạng tập node; phương thức xử lý tiếp theo phải bảo đảm kết quả thuộc phạm vi người gọi được phép xem.
5. `XPath` và resolver nên được tạo cho phạm vi lời gọi phù hợp; đừng dùng một resolver có mutable state dùng chung giữa các request nếu không có kiểm soát concurrency.
6. Ví dụ dùng `String.isBlank()`, phù hợp Java 11 trở lên. Với Java cũ cần cách validate khác.

### Parser XML an toàn là một ranh giới khác

Trước khi gọi `findUsers`, nếu XML đến từ nguồn không tin cậy, phải cấu hình **XML parser** an toàn. Ví dụ cấu hình JAXP hạn chế DTD và external access:

~~~java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public static Document parseXml(byte[] xmlBytes) throws Exception {
    DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
    factory.setNamespaceAware(true);
    factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
    factory.setXIncludeAware(false);
    factory.setExpandEntityReferences(false);

    return factory.newDocumentBuilder().parse(
        new ByteArrayInputStream(xmlBytes)
    );
}
~~~

Một số XML parser/provider cũ có thể không hỗ trợ một feature hoặc property. Khi đó **không bỏ qua lỗi cấu hình rồi tiếp tục parse XML không tin cậy**; cần dùng parser có cơ chế bảo vệ được xác minh, phù hợp với hệ thống đang chạy. Giới hạn kích thước XML, độ sâu và tài nguyên cũng cần được xử lý ở lớp nhận dữ liệu.

**Phân biệt:** variable binding chống **XPath injection** khi đánh giá biểu thức; các thuộc tính parser ở trên nhằm giảm nguy cơ **XXE, truy cập tài nguyên ngoài ý muốn và entity expansion**. Một cơ chế không tự thay thế cơ chế còn lại.

## 6. Tên biến, namespace và QName

Trong XPath, variable reference như `$name` là một phần của **cú pháp biểu thức**. Một QName có thể mang prefix/namespace tùy ngữ cảnh. Namespace của **node XML** và namespace của **biến XPath** là hai khái niệm liên quan nhưng không đồng nhất.

Ví dụ XML dùng default namespace:

~~~xml
<users xmlns="urn:example:users">
  <user tenant="tenant-42">
    <name>alice</name>
  </user>
</users>
~~~

Với XPath 1.0, biểu thức `/users/user` không tự khớp các element thuộc default namespace này. Cần gắn prefix do **ứng dụng** chọn vào namespace URI:

~~~python
from lxml import etree

namespaces = {"u": "urn:example:users"}
expression = etree.XPath(
    "/u:users/u:user[@tenant = $tenant and u:name = $name]",
    namespaces=namespaces,
)

results = expression(
    root,
    tenant="tenant-42",
    name="alice",
)
~~~

`root` trong ví dụ này phải là tree của **XML có namespace** vừa trình bày, không phải tree không namespace ở mục trước.

Những điểm cần nhớ:

- Prefix `u` chỉ là bí danh trong XPath source; URI `urn:example:users` mới là định danh namespace của element.
- Attribute không prefix như `tenant` thường **không nằm trong default namespace** của element, do đó `@tenant` có thể đúng trong ví dụ.
- Mapping `namespaces` do server quyết định. Không để client cung cấp tùy ý URI/prefix để thay đổi loại element được truy vấn nếu chức năng không cho phép.
- Variable `$name` vẫn được bind như giá trị. Không tạo tên biến động từ dữ liệu người dùng và không xem namespace resolver là một kiểu variable binding.

Trong Java JAXP, việc ánh xạ namespace prefix được thực hiện qua interface `NamespaceContext`, gán bằng `XPath.setNamespaceContext(...)`; việc này phục vụ **giải quyết prefix** trong biểu thức. `XPathVariableResolver` phục vụ **giá trị của biến**. Hai resolver giải quyết hai vấn đề khác nhau.

## 7. Bind được giá trị, không bind được cú pháp đường dẫn

Một sai lầm thường gặp:

~~~xpath
/users/user[$field = $value]
~~~

Trong ngữ cảnh này, `$field` được đánh giá như **giá trị của một biến** trong predicate, không trở thành tên element hay một phần đường dẫn. Thậm chí XPath có thể trả kết quả không như mong muốn vì quy tắc chuyển kiểu/boolean. Không dùng variable binding để “nhúng” một đoạn XPath động.

Ví dụ chức năng tìm người dùng theo `username`, `email` hoặc `employeeId`. Hãy ánh xạ **khóa API** sang các biểu thức cố định:

~~~python
from lxml import etree

ALLOWED_LOOKUPS = {
    "username": etree.XPath(
        "/users/user[@tenant = $tenant and username = $value]"
    ),
    "email": etree.XPath(
        "/users/user[@tenant = $tenant and email = $value]"
    ),
    "employeeId": etree.XPath(
        "/users/user[@tenant = $tenant and @id = $value]"
    ),
}

def search_users(root, tenant_from_auth, field, raw_value):
    if not isinstance(field, str) or field not in ALLOWED_LOOKUPS:
        raise ValueError("Unsupported search field")
    if not isinstance(raw_value, str) or len(raw_value) > 120:
        raise ValueError("Invalid search value")
    if not isinstance(tenant_from_auth, str) or not tenant_from_auth:
        raise ValueError("Invalid tenant context")

    query = ALLOWED_LOOKUPS[field]
    return query(
        root,
        tenant=tenant_from_auth,
        value=raw_value,
    )
~~~

Nếu một field chỉ được phép với vai trò đặc biệt, mapping còn phải được **giới hạn theo quyền của người gọi**. Ví dụ ứng dụng không nên cho một người không có quyền tìm theo `salary` hay `internalRiskScore` chỉ vì tên element có tồn tại trong XML.

### Cấu trúc động không phải lúc nào cũng sai

Ứng dụng có thể cần đổi path theo nghiệp vụ, chẳng hạn danh mục `active` và `archived`. Cách đúng là chọn một biểu thức tĩnh đã kiểm soát hoặc xây AST/path bằng API chính thức nếu engine hỗ trợ. Đừng nối `request.query.path` trực tiếp vào XPath source.

Ngay cả khi client chỉ chọn tên node gồm chữ/số hợp lệ, **tên hợp lệ không đồng nghĩa có quyền** truy xuất node đó. Regex tên path không thay thế allowlist và authorization.

## 8. XPath 1.0: kiểu biến và những bẫy ngữ nghĩa

XPath 1.0 có các kiểu cơ bản như string, number, boolean và node-set. Các engine XPath phiên bản mới hỗ trợ mô hình kiểu phức tạp hơn; cách convert đối tượng từ ngôn ngữ gọi sang kiểu XPath phụ thuộc API cụ thể.

| Giá trị được bind | Điều cần kiểm soát |
|---|---|
| Chuỗi | Giới hạn độ dài, chuẩn hóa nếu hợp đồng yêu cầu, so sánh đúng collation/Unicode mong muốn |
| Số | Parse theo kiểu và miền giá trị; chú ý NaN, vô hạn, số thực và việc so sánh kiểu |
| Boolean | Không nhầm string `"false"` với boolean false |
| Node-set/sequence | Chỉ cho phép nguồn node và số lượng node mà caller có quyền dùng |
| URI hoặc đường dẫn tài liệu | Bind không tự kiểm tra quyền đọc file/network/XML database |

### Không dựa vào truthiness ngầm

Trong XPath 1.0, `boolean('false')` là **true** vì chuỗi không rỗng. Nếu ứng dụng bind string `"false"` nhưng biểu thức lại sử dụng biến như một điều kiện boolean, kết quả có thể trái với ý định nghiệp vụ.

~~~xpath
/users/user[$enabled]
~~~

Đúng hơn, API phải xác nhận kiểu boolean thực tế và bộ phận gọi truyền giá trị boolean đúng loại (nếu engine hỗ trợ). Hoặc dùng phép so sánh string rõ ràng khi dữ liệu và hợp đồng thực sự là string:

~~~xpath
/users/user[@enabled = $enabledText]
~~~

Trong ví dụ sau, `$enabledText` phải được validate là một trong những string mà schema XML quy định, chẳng hạn `"true"` hoặc `"false"`. Đừng nhầm với việc XML tự có kiểu boolean nếu chưa dùng schema/type-aware engine.

### Số, vị trí và count

XPath có các predicate vị trí như `[1]` và các hàm `position()`, `last()`. Một giá trị số có thể tạo ý nghĩa khác với string trong biểu thức. Nếu ứng dụng cho phép chọn số thứ tự hoặc giới hạn, validate số nguyên và phạm vi trước khi bind; không đưa raw numeric text vào XPath source.

~~~xpath
/users/user[position() = $position]
~~~

Chú ý API binding, cách đếm node trong XPath và khả năng biểu thức tương ứng với XPath version đang dùng. Kiểu đúng giúp ngăn bug nghiệp vụ; binding đúng giúp giá trị không biến thành cú pháp.

## 9. XQuery external variables: nguyên tắc tương tự, API khác nhau

**XQuery** là ngôn ngữ truy vấn XML rộng hơn XPath, có cấu trúc câu truy vấn, biến, FLWOR expressions và khả năng thao tác nguồn tài liệu tùy engine. Trong XQuery, biến có thể được **khai báo external**, rồi được host application bind trước khi thực thi.

Ví dụ XQuery:

~~~xquery
xquery version "3.1";

declare variable $tenant as xs:string external;
declare variable $username as xs:string external;

for $u in doc("users.xml")/users/user
where $u/@tenant = $tenant
  and $u/name = $username
return $u
~~~

Ở đây:

1. `$tenant` và `$username` được khai báo trong **query source do developer quản lý**.
2. Ứng dụng host phải dùng **API binding external variables** mà XQuery processor cung cấp, gán giá trị và kiểu tương thích.
3. Không sửa query source bằng phép thay text `"$username"` hay nối giá trị vào biểu thức `where`.
4. `doc("users.xml")` là URI nguồn tĩnh trong ví dụ. Trong hệ thống thực, quyền đọc tài liệu và resolver vẫn phải được kiểm soát.

Đây là ví dụ cú pháp XQuery, **không phải mã gọi một thư viện XQuery cụ thể**. Saxon, BaseX, eXist-db, MarkLogic hay một processor khác có API binding, kiểu dữ liệu, cập nhật và kiểm soát tài nguyên riêng. Không suy ra tên hàm hoặc cấu trúc parameter map của một processor từ ví dụ này.

### XPath variable và XQuery external variable

| Khía cạnh | XPath variable | XQuery external variable |
|---|---|---|
| Mục tiêu | Đưa giá trị vào biểu thức XPath qua binding/resolver | Đưa giá trị vào query XQuery có khai báo external |
| Cú pháp thường thấy | `$name` | `declare variable $name ... external;` |
| Nơi quyết định cấu trúc | XPath expression do ứng dụng định nghĩa | XQuery module/query source do ứng dụng định nghĩa |
| Cách bind | API của XPath engine, như lxml kwargs hoặc JAXP resolver | API external-variable binding của XQuery processor |
| Có tự giới hạn tài nguyên không? | Không | Không |
| Có thay kiểm soát quyền XML không? | Không | Không |

**Không có cú pháp hay API bind duy nhất cho mọi hệ thống.** Đừng dựa vào việc chuỗi có ký tự `$` để khẳng định dữ liệu thực sự được bind.

## 10. Những nơi variable binding không đủ để bảo vệ hệ thống

### 10.1 Nguồn XML/URI có thể trở thành quyền đọc tài nguyên

Trong XQuery, các hàm như `doc()` hoặc `collection()` (nếu được engine hỗ trợ) có thể truy cập tài liệu hoặc collection. Nếu client được chọn URI tự do, ví dụ `doc($requestedUri)`, thì dù URI được **bind dưới dạng string**, ứng dụng vẫn có thể đọc nguồn **không thuộc quyền người dùng**.

Đó là vấn đề **authorization/resource access**, không phải lỗi binding. Phải dùng một trong những chiến lược phù hợp:

- Chọn nguồn XML từ danh sách document ID mà backend đã kiểm quyền.
- Dùng resolver hoặc sandbox tài liệu có giới hạn những vị trí có thể truy cập.
- Vô hiệu hóa truy cập mạng/file hoặc các extension functions không cần thiết theo khả năng của processor.
- Không để người dùng tự chọn database, collection hoặc file path tùy ý chỉ vì giá trị đã được bind.

### 10.2 Hàm evaluate động

Một số engine/framework có tính năng đánh giá **chuỗi như một biểu thức mới**, chẳng hạn dynamic evaluation hoặc extension functions tùy sản phẩm. Nếu ứng dụng lấy nội dung người dùng đưa vào loại API này, nó tạo **một sink thực thi cú pháp mới**.

~~~text
Không an toàn về nguyên tắc:
  queryText = userProvidedExpression
  engine.dynamicEvaluate(queryText)

Hướng an toàn:
  selectedQuery = SERVER_APPROVED_QUERIES[userChoice]
  engine.evaluate(selectedQuery, boundVariables)
~~~

Binding ở một biểu thức XPath bên ngoài không làm một lời gọi dynamic evaluator bên trong tự an toàn. Cần review đúng API được dùng và hạn chế khả năng thực thi truy vấn tùy ý.

### 10.3 Quyền và tenant

Ví dụ XPath:

~~~xpath
/users/user[@tenant = $tenant and name = $name]
~~~

Chỉ đúng về authorization nếu `$tenant` đến từ **ngữ cảnh đã được xác thực**. Nếu client gửi `tenant = "tenant-99"` và backend bind nguyên giá trị đó, việc bind chỉ ngăn injection; nó **không ngăn người dùng chọn tenant khác**.

Tài liệu XML có thể chứa vai trò hoặc quyền khác nhau giữa người dùng. Nếu XPath dùng để xác thực tài khoản, cần có cơ chế bảo vệ mật khẩu và xác thực phù hợp; không dùng sự tồn tại của một node làm cơ chế đăng nhập thiếu kiểm soát.

### 10.4 XML source chưa được parse an toàn

XPath variable binding không ngăn **XML External Entity (XXE)** nếu bước parse XML cho phép giải quyết entity hoặc truy cập DTD ngoài ý muốn. Cũng không tự ngăn XML bomb và các lỗi tiêu tốn tài nguyên. Cần giới hạn kích thước, độ sâu, DTD/external resolution và quyền của XML resolver.

### 10.5 Kết quả sau truy vấn vẫn có thể gây XSS

XML text được tìm bằng XPath có thể chứa markup, entity đã được parse hoặc chuỗi bất kỳ. Nếu nội dung được đưa vào HTML, dùng **output encoding theo ngữ cảnh** hoặc DOM text API, không gán thẳng vào `innerHTML` chỉ vì XPath đã bind đúng.

## 11. So sánh XPath injection với các loại injection lân cận

| Kỹ thuật/nguy cơ | Bộ thông dịch có thể bị tác động | Cơ chế chính cần có |
|---|---|---|
| XPath injection | XPath evaluator | Variable binding/resolver; expression allowlist |
| XQuery injection | XQuery processor, đặc biệt query source động | External variables + giới hạn cú pháp/tài nguyên |
| XXE | XML parser và entity resolver | Vô hiệu external entities/DTD không cần, parser an toàn |
| SQL injection | SQL engine | Prepared statements và bind parameters |
| NoSQL query injection | Query object/selector engine | Schema chặt, query builder/operator allowlist |
| Template injection | Template compiler/evaluator | Template source đáng tin, biến dữ liệu không được compile |
| XSS | HTML/JavaScript parser ở browser | Output encoding, DOM API, sanitizer theo ngữ cảnh |
| Prompt injection | LLM hoặc agent nhận nội dung có chỉ dẫn | Tách quyền và kiểm soát thực thi tool ở backend |

Điểm chung là không để dữ liệu vượt qua ranh giới trở thành **cú pháp có thẩm quyền**. Nhưng mỗi ngôn ngữ và mỗi API có cơ chế binding/encoding khác nhau; không thể lấy cách escape XPath rồi dùng nguyên xi cho SQL, HTML, LDAP hay shell.

## 12. Second-order XPath injection

Một hệ thống có thể lưu tên tài liệu hoặc bộ lọc người dùng vào database bằng prepared statement an toàn. Về sau, một job đọc chuỗi đã lưu và ghép vào XPath:

~~~python
# Đầu vào đã được lưu trước đây, nhưng vẫn có thể do người dùng kiểm soát.
stored_name = row["name"]

# SAI: dữ liệu từ database lại biến thành cú pháp XPath.
expression = "/users/user[name = '" + stored_name + "']"
matches = root.xpath(expression)
~~~

Đây là dạng **second-order injection**. Việc lưu vào database an toàn không tự chứng minh nội dung đó an toàn khi đưa vào một ngôn ngữ khác:

~~~python
safe_query = etree.XPath(
    "/users/user[@tenant = $tenant and name = $name]"
)

matches = safe_query(
    root,
    tenant=job_authenticated_tenant,
    name=stored_name,
)
~~~

Nếu job đọc cấu hình `searchPath` hoặc `fieldName` đã lưu, những giá trị này không còn là **giá trị so sánh** đơn thuần. Cần chọn lại biểu thức từ allowlist hiện hành và kiểm tra quyền, không dùng string đã lưu như query source.

## 13. Alternate encoding và canonicalization

Một giá trị `O%27Neil` gửi bằng URL-encoded query string có thể trở thành `O'Neil` khi framework parse HTTP. JSON có thể mang ký tự nháy đơn dưới dạng escape Unicode như `"\u0027"`. XML có thể chứa entity reference biểu diễn ký tự theo quy tắc XML parser.

Điều cần bảo đảm:

1. **Parse đúng giao thức:** HTTP, JSON và XML có các quy tắc riêng; không lấy raw text làm nguồn xác thực cuối cùng nếu sau đó còn parse/resolve khác.
2. **Validate giá trị cuối cùng:** kiểu scalar, độ dài, miền enum/ID, Unicode và normalization nếu nghiệp vụ cần.
3. **Không decode bổ sung sau validation** trừ khi giao thức thiết kế rõ ràng yêu cầu; double decoding có thể tạo cách hiểu khác giữa các tầng.
4. **Bind giá trị sau parse:** `O'Neil` là dữ liệu được so sánh, không phải một đoạn string literal bị ghép vào XPath.
5. **Không tin XML text là code đáng tin:** giá trị đọc từ XML cũng cần binding ở lần đánh giá XPath mới nếu dùng lại.

Parameterization không làm biến mất các ký tự đặc biệt; nó thay đổi **cách dữ liệu được truyền tới engine**. Vì vậy, blacklist dấu nháy đơn, `or`, `=` hoặc dấu ngoặc không phải phòng vệ chính.

## 14. Một số vấn đề riêng của XPath 1.0, XPath 2.0+ và XQuery

**XPath 1.0** có cú pháp/type system khác **XPath 2.0/3.x**. Một số engine chỉ hỗ trợ XPath 1.0; một số khác dùng XDM (sequence, atomic types, functions phức tạp). Các điểm sau cần kiểm tra trước khi chuyển mã giữa engines:

- Hàm nào được hỗ trợ, tên và namespace của hàm có khác nhau không?
- Biến có được bind ở runtime hay phải khai báo trong static context?
- Giá trị `None`/`null` từ ngôn ngữ host được chuyển thành gì? Có phải sequence rỗng hay là lỗi kiểu?
- Số nguyên và số thực có bị chuyển sang `double` hoặc kiểu atomic khác không?
- Node-set/node sequence có được truyền làm biến không, và có thể chứa node từ một XML document ngoài quyền không?
- So sánh `=` có quy tắc ép kiểu theo phiên bản XPath/XQuery thế nào?
- Engine có hỗ trợ extension functions, resolver, URI access hay query update không?

Không nên dựa vào việc “XPath đã compile được” để kết luận dữ liệu bind có **kiểu và ngữ nghĩa** đúng. Cần test cả kết quả hợp lệ, đầu vào sai kiểu và hành vi khi biến không được cung cấp.

## 15. Những API không có variable binding ở vị trí bạn cần

Không phải API XPath nào cũng có cơ chế bind variables. Ví dụ giao diện `document.evaluate()` của browser thường được sử dụng với một biểu thức XPath dạng string và tham số **namespaceResolver**, không có một đối số tương đương mapping biến như `lxml.etree.XPath`.

**Namespace resolver không phải variable resolver.** Nếu API không hỗ trợ biến:

- Ưu tiên **DOM traversal** hoặc API truy vấn khác có khả năng nhận **giá trị** riêng, khi yêu cầu đơn giản như tìm theo attribute/text.
- Dùng một engine hoặc thư viện XPath hỗ trợ binding thực sự nếu bắt buộc cần XPath expression động.
- Chọn một trong các XPath expression tĩnh đã cho phép, thay vì ghép input vào path.
- Nếu có giải pháp quoting literal bắt buộc theo API hạn chế, cần xử lý theo đúng ngữ pháp XPath và review kỹ ngữ cảnh; nó không mang ưu điểm ranh giới mạnh như variable binding.

Ví dụ trong browser, nếu mục tiêu chỉ là tìm các node `user` có attribute `data-name` bằng string nhận từ UI, có thể dùng DOM API để so sánh giá trị:

~~~javascript
const requestedName = userInput;
const users = Array.from(
  document.querySelectorAll("user[data-name]")
);

const matches = users.filter(
  (node) => node.getAttribute("data-name") === requestedName
);
~~~

Đây là ví dụ về **so sánh dữ liệu bằng API DOM**, không phải binding của XPath. Nếu source là XML với namespace hoặc cấu trúc riêng, cách chọn node cần phù hợp với dữ liệu/DOM thực tế; không sao chép selector này cho mọi XML document.

## 16. Kiểm thử variable binding với Python lxml

Một bộ test có giá trị nên dùng fixture có ít nhất hai tenant và nhiều user để phát hiện cả **XPath injection** lẫn **lỗi logic authorization**.

Ví dụ `unittest` tự chứa (cần cài lxml trong môi trường test):

~~~python
import unittest
from lxml import etree


XML_FIXTURE = b"""<users>
  <user id="1" tenant="tenant-42"><name>alice</name></user>
  <user id="2" tenant="tenant-42"><name>O'Neil</name></user>
  <user id="3" tenant="tenant-99"><name>alice</name></user>
</users>"""


class XPathVariableBindingTests(unittest.TestCase):
    def setUp(self):
        parser = etree.XMLParser(
            resolve_entities=False,
            load_dtd=False,
            no_network=True,
            huge_tree=False,
        )
        self.root = etree.fromstring(XML_FIXTURE, parser=parser)
        self.query = etree.XPath(
            "/users/user[@tenant = $tenant and name = $name]"
        )

    def find_ids(self, tenant, name):
        matches = self.query(
            self.root,
            tenant=tenant,
            name=name,
        )
        return [node.get("id") for node in matches]

    def test_ordinary_name(self):
        self.assertEqual(self.find_ids("tenant-42", "alice"), ["1"])

    def test_apostrophe_is_literal_data(self):
        self.assertEqual(self.find_ids("tenant-42", "O'Neil"), ["2"])

    def test_xpath_looking_input_does_not_broaden_results(self):
        self.assertEqual(
            self.find_ids("tenant-42", "x' or '1'='1"),
            [],
        )

    def test_tenant_boundary_is_part_of_expression(self):
        self.assertEqual(self.find_ids("tenant-99", "alice"), ["3"])
        self.assertEqual(self.find_ids("tenant-42", "alice"), ["1"])

    def test_no_cross_tenant_match(self):
        self.assertEqual(self.find_ids("tenant-99", "O'Neil"), [])

    def test_empty_value_is_still_a_value(self):
        self.assertEqual(self.find_ids("tenant-42", ""), [])


if __name__ == "__main__":
    unittest.main()
~~~

Các test trên minh họa nguyên tắc **giá trị không sửa XPath source** và điều kiện tenant tham gia biểu thức. Trong API thật, không được để client tự cung cấp `tenant` của test rồi coi nó là authorization: tenant phải được lấy từ context đã xác thực.

### Test riêng cho lớp API

Ngoài unit test của XPath expression, cần test:

- API từ chối `name` dạng object, array, null (nếu không được phép), hoặc quá dài.
- Tenant từ token/phiên đã được xác minh, không lấy từ body/query string.
- Quyền đọc XML document/collection được kiểm tra trước khi engine tải nguồn.
- Query builder dùng expression tĩnh; không gọi `root.xpath(rawInput)`.
- Nếu dùng search field động, mọi field đều nằm trong allowlist và có quyền tương ứng.
- XML parser từ chối DTD/external entities không được phép và kiểm soát XML quá lớn.
- Kết quả được render vào HTML qua encoding theo ngữ cảnh, không làm phát sinh XSS.

## 17. Ma trận kiểm thử theo ranh giới tin cậy

| Ca kiểm thử | Input hoặc tình huống | Bất biến cần xác nhận |
|---|---|---|
| Tên bình thường | `alice` | Khớp đúng node theo tenant |
| Dấu nháy đơn | `O'Neil` | Không phá XPath syntax; so sánh nguyên văn |
| Chuỗi giống biểu thức XPath | `x' or '1'='1` | Không mở rộng predicate |
| Ký tự ngoặc, slash và dấu bằng | Input chứa `/`, `[`, `]`, `=` | Chỉ là dữ liệu, không thành path/toán tử |
| Giá trị Unicode | Tên có dấu hoặc emoji | Không bị lỗi encoding khi bind |
| URL encoding | `O%27Neil` được parse đúng | Bind giá trị sau parse; không decode lặp |
| JSON Unicode escape | String có escape cho `'` | Không chuyển thành cú pháp |
| Sai kiểu | `name` là array/object | Validation từ chối |
| Tên biến thiếu | Không bind `$name` | API trả lỗi rõ ràng, không fallback ghép chuỗi |
| Tên biến không tồn tại | Client chọn `$unknown` | Cấu trúc biểu thức không chịu sự điều khiển của client |
| Chọn field trái phép | `field=salary` | Bị allowlist/quyền chặn |
| Namespace | XML có default namespace | Truy vấn resolve prefix đúng URI |
| Tenant khác | Cùng tên, khác tenant | Không trả kết quả ngoài tenant |
| Người dùng chọn URI | URI ngoài danh sách được phép | Không đọc file/network/collection trái quyền |
| Dynamic evaluator | Client gửi XPath expression tự do | Không được thực thi như mã truy vấn |
| Dữ liệu đã lưu | Tên lấy từ database/queue | Vẫn bind ở lần sử dụng mới |
| XML độc hại | DTD/external entity trong XML input | Parser policy từ chối hoặc chặn external access |
| Tài liệu rất lớn | XML sâu/quá kích thước | Giới hạn tài nguyên được áp dụng |
| Kết quả đưa vào HTML | XML text chứa markup | Output encoding đúng ngữ cảnh |
| XQuery external variable | Giá trị có nháy và toán tử | Query source không đổi, giá trị được bind theo processor |

Kiểm thử cần xác nhận **node thực sự được trả về** và quyền của người gọi, không chỉ kiểm tra XPath evaluator trả về mà không ném exception.

## 18. Debugging, hiệu năng và quan sát vận hành

Một biểu thức có variable binding đúng vẫn có thể tốn tài nguyên nếu truy vấn quá rộng, XML quá lớn hoặc engine được phép đi qua nhiều tài liệu. Những điểm cần chú ý:

1. **Giới hạn nguồn XML:** dung lượng, độ sâu, số node, DTD, external resolver và thời gian parse.
2. **Giới hạn độ phức tạp truy vấn:** dùng biểu thức tĩnh/allowlist; không cho client gửi path hay function tùy ý.
3. **Giới hạn kết quả:** page size, số node có thể xuất, quyền truy cập và cách render.
4. **Tối ưu theo engine:** lxml in-memory khác XML database; XML indexes, namespace, path axis và full-text functions có thể ảnh hưởng nhiều tới chi phí.
5. **Không log dữ liệu nhạy cảm:** ưu tiên query ID/tên mẫu, thời gian chạy, số node được trả, correlation ID và mã lỗi; tránh ghi token, dữ liệu cá nhân và toàn bộ XML.
6. **Kiểm tra lỗi:** syntax errors, unknown variable và sai kiểu cần được xử lý theo hợp đồng API mà không làm lộ XML schema hoặc đường dẫn nội bộ.

Nếu công cụ debug hiển thị một biểu thức XPath có giá trị đã được thay vào để dễ đọc, không nên kết luận ứng dụng có hay không có injection chỉ từ string log. Cần xem **API evaluator và cách variable binding được thực hiện**.

## 19. Những sai lầm thường gặp

| Cách làm | Vấn đề | Hướng sửa |
|---|---|---|
| Nối tên người dùng vào `//user[name='...']` | Giá trị trở thành XPath source | XPath variable binding |
| Tự `replace("$name", input)` | Thay chuỗi không phải binding | Resolver/API variables chính thức |
| Tin blacklist dấu nháy, `or` hoặc ngoặc | Dễ sai ngữ cảnh, làm hỏng dữ liệu hợp lệ | Cấu trúc tĩnh + bind values |
| Dùng biến làm tên element/path | Biến là giá trị, không phải cú pháp path | Allowlist expression |
| Truyền `tenant` từ client và gọi đó là phân quyền | Bind không tự kiểm tra quyền | Context đã xác thực và authorization |
| Nhầm namespace resolver với variable resolver | Hai API có mục đích khác nhau | Namespace mapping riêng; variable binding riêng |
| Cho client quyết định XQuery `doc()` URI | Có thể truy cập tài liệu ngoài quyền | Allowlist document ID, resolver hạn chế |
| Cho dynamic evaluator nhận raw expression | Chuỗi được thực thi như cú pháp | Vô hiệu hoặc giới hạn từ mã nguồn |
| Dùng parser XML mặc định với input không tin cậy | XXE/resource exhaustion có thể tồn tại | Cấu hình parser an toàn |
| Lưu dữ liệu an toàn rồi ghép vào XPath ở job | Second-order injection | Bind lại ở mọi lần tiêu thụ |
| Render XML text vào `innerHTML` | Stored XSS còn tồn tại | Output encoding/DOM text API |
| Dùng biến string `"false"` như boolean | Truthiness XPath 1.0 khác mong muốn | Parse kiểu và so sánh rõ ràng |

## 20. Quy trình code review

Khi kiểm tra một tính năng dùng XPath hoặc XQuery, hãy:

1. **Xác định engine và phiên bản:** XPath 1.0, XPath 2.0/3.x, XQuery processor nào? Có hỗ trợ variable binding ở API đang gọi không?
2. **Tìm nguồn dữ liệu:** form, query string, JSON, XML, database, file, queue, đầu ra hệ thống AI.
3. **Xác định sink:** `xpath()`, `XPath.compile`, `evaluate`, XQuery execution, dynamic-eval extension hoặc XML database query API.
4. **Tìm chỗ nối chuỗi:** f-string, `+`, string formatting, template interpolation, query source lấy trực tiếp từ request.
5. **Kiểm tra binding thực:** query source có placeholder và giá trị được đưa qua đúng resolver/binding API không?
6. **Kiểm tra path/identifier động:** field, attribute, axis, namespace, document source, URI và function đều phải do code/quyền kiểm soát.
7. **Kiểm tra kiểu và canonicalization:** string/number/boolean/node sequence; parser, Unicode, độ dài và dữ liệu sau parse.
8. **Kiểm tra authorization:** tenant, owner, ACL, quyền trên XML documents/collections và hành động truy cập.
9. **Kiểm tra XML parser:** DTD, external entities, network/file resolver, kích thước và độ sâu XML.
10. **Kiểm tra các consumer tiếp theo:** HTML output, template, SQL, job và cấu hình được lưu.
11. **Kiểm thử trên dữ liệu đại diện:** nhiều tenant, tên có dấu nháy, namespace, URI ngoài quyền, XML input không tin cậy và kết quả được render.

Kết luận review nên chỉ ra rõ **biểu thức nào do server quyết định**, **biến nào được bind**, **nguồn và kiểu của giá trị**, **tài nguyên nào được quyền truy cập** và **test chứng minh các bất biến ấy**.

## 21. Bài tập tình huống: tìm tài khoản trong XML nhiều tenant

Một dịch vụ lưu các tài khoản trong XML:

~~~xml
<directory xmlns="urn:example:directory">
  <account tenant="tenant-42" id="a1">
    <username>alice</username>
    <department>engineering</department>
    <status>active</status>
  </account>
  <account tenant="tenant-42" id="a2">
    <username>O'Neil</username>
    <department>support</department>
    <status>active</status>
  </account>
  <account tenant="tenant-99" id="b1">
    <username>alice</username>
    <department>finance</department>
    <status>active</status>
  </account>
</directory>
~~~

API nhận:

~~~json
{
  "searchField": "username",
  "value": "O'Neil",
  "onlyActive": true
}
~~~

Backend biết `tenantId` từ phiên đã xác thực. Yêu cầu:

1. Định nghĩa schema: `searchField` chỉ là `username` hoặc `department`, `value` là string giới hạn độ dài, `onlyActive` là boolean thực, không chấp nhận object hoặc XPath source từ client.
2. Tạo allowlist **hai biểu thức XPath cố định** cho username và department; mỗi biểu thức có prefix namespace `d` map tới `urn:example:directory`.
3. Dùng `$tenant`, `$value` và nếu cần `$status` làm biến có binding thật. Không ghép `searchField` hoặc `value` vào XPath text.
4. Đảm bảo `onlyActive` được xử lý thành nhánh truy vấn có kiểm soát hoặc boolean đúng kiểu; không coi string `"false"` là false một cách máy móc.
5. Test dữ liệu `O'Neil`, input `x' or '1'='1`, tìm cùng username ở hai tenant và một field ngoài allowlist.
6. Thêm yêu cầu export: chỉ xuất các account của tenant đã xác thực và chỉ các trường caller được cấp quyền đọc.
7. Nếu XML được upload từ client, cấu hình XML parser chặn DTD/external entities và giới hạn tài nguyên.

Một biểu thức gợi ý cho nhánh username:

~~~xpath
/d:directory/d:account[
    @tenant = $tenant
    and d:username = $value
    and d:status = $status
]
~~~

Hãy chứng minh bằng kiểm thử rằng query source **không đổi giữa các request**; chỉ mapping biến và các biểu thức được chọn từ allowlist mới thay đổi. Sau đó thử giả lập một job đọc lại cấu hình đã lưu và giải thích vì sao vẫn phải chọn biểu thức qua allowlist.

## 22. Câu hỏi tự kiểm tra

1. Vì sao input có dấu nháy đơn có thể làm lỗi biểu thức XPath được ghép chuỗi?
2. XPath variable binding khác `replace("$name", value)` thế nào?
3. Biến `$name` có phải một phần cú pháp cố định của XPath không? Ai quyết định tên biến?
4. Vì sao `/users/user[$field = $value]` không phải cách bind tên element động?
5. Trong lxml, làm sao truyền giá trị `O'Neil` mà không cần escape thủ công dấu nháy trong XPath source?
6. `XPathVariableResolver` trong JAXP có vai trò gì và khác `NamespaceContext` thế nào?
7. Vì sao `/users/user` có thể không chọn được element khi XML dùng default namespace?
8. Cơ chế external variables trong XQuery có giống hệt API của lxml/JAXP không?
9. Tại sao `doc($uri)` với URI đã bind vẫn có thể làm lộ dữ liệu ngoài quyền?
10. XPath 1.0 hiểu `boolean('false')` là true hay false, và điều này ảnh hưởng gì tới việc bind kiểu?
11. XPath variable binding có ngăn được XXE khi parse XML không?
12. Lưu dữ liệu bằng SQL prepared statement có khiến việc ghép dữ liệu đó vào XPath sau này an toàn không?
13. Nếu API không có variable binding, tại sao DOM API hoặc biểu thức allowlist có thể phù hợp hơn nối chuỗi?
14. Khi XPath trả XML text để hiển thị lên web, cơ chế nào còn cần áp dụng?
15. Bằng chứng kiểm thử nào cho thấy tên có ký tự giống XPath syntax được coi là dữ liệu và không vượt quyền tenant?

## Kết luận

**XPath variable binding** giữ ranh giới giữa **biểu thức truy vấn XML có cú pháp do ứng dụng quyết định** và **giá trị có thể đến từ nguồn không tin cậy**. Với engine hỗ trợ, hãy dùng variable resolver hoặc API bind thay vì ghép text: lxml truyền named variables khi đánh giá; JAXP sử dụng `XPathVariableResolver`; XQuery dùng external variables theo API riêng của processor. Tên element, đường dẫn, namespace, hàm và nguồn XML là phần cấu trúc hoặc phạm vi tài nguyên nên cần allowlist và authorization, không thể được bảo vệ chỉ bằng bind giá trị. Cùng lúc, parser XML phải chống XXE/tài nguyên quá mức, còn kết quả đem sang HTML hoặc bộ thông dịch khác phải được bảo vệ theo ngữ cảnh. **Chỉ khi dữ liệu giữ vai trò dữ liệu ở từng ranh giới và quyền truy cập được kiểm tra độc lập, hệ thống mới có phòng vệ injection đáng tin cậy.**
