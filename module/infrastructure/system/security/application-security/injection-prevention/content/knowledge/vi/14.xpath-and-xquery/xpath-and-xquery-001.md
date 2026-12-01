# XPath injection là gì? Cơ chế, tác động và cách phòng chống

## 1. Khái niệm XPath injection

**XPath injection** là một dạng lỗ hổng injection xảy ra khi ứng dụng lấy **dữ liệu không tin cậy** rồi ghép nó vào văn bản biểu thức **XPath** theo cách cho phép dữ liệu trở thành **cú pháp truy vấn**. Khi công cụ XPath phân tích biểu thức đã ghép, giá trị vốn chỉ dùng để tìm một nút XML có thể thay đổi điều kiện lọc, phạm vi tìm kiếm hoặc kết quả truy vấn.

XPath (*XML Path Language*) là ngôn ngữ chọn, duyệt và kiểm tra các nút trong tài liệu XML. XPath được dùng trong xử lý XML, hệ thống cấu hình, tích hợp doanh nghiệp, SOAP, định danh, kiểm tra dữ liệu và những bộ xử lý XQuery/XSLT. Nó có toán tử, biểu thức điều kiện, hàm và cú pháp riêng, tương tự nguyên lý việc SQL có cú pháp riêng, dù hai ngôn ngữ không giống nhau.

Ví dụ một ứng dụng cần tìm tài khoản có username do người dùng gửi:

~~~xml
<users>
  <user>
    <username>alice</username>
    <role>member</role>
  </user>
  <user>
    <username>bob</username>
    <role>admin</role>
  </user>
</users>
~~~

Biểu thức XPath cố định để tìm Alice có thể là:

~~~xpath
/users/user[username = 'alice']
~~~

Nhưng khi lập trình viên dùng phép nối chuỗi để thay thế `alice` bằng input bên ngoài, một giá trị chứa ký tự có ý nghĩa XPath có thể khiến ứng dụng đánh giá một **biểu thức khác** với ý định ban đầu.

Trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, nội dung xuyên suốt là phân biệt **dữ liệu** với **lệnh, truy vấn hoặc cú pháp được thực thi**, từ SQL/NoSQL, OS command, LDAP, XPath, template và XSS tới prompt injection. Bài **XPath injection là gì** thuộc chương **XPath và XQuery**, tập trung vào nhận diện lỗ hổng XPath, biện pháp **variable binding**, kiểm tra dữ liệu và quyền, mối liên hệ với XQuery cũng như cách kiểm thử đúng ngữ cảnh.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc được XPath cơ bản: đường dẫn, predicate, attribute, toán tử và biểu thức logic.
2. Xác định nguồn dữ liệu không tin cậy và vị trí nó bị ghép thành **XPath expression**.
3. Giải thích tại sao chuỗi có dấu nháy hoặc từ khóa logic có thể gây lỗi cú pháp hay thay đổi truy vấn.
4. Chọn cơ chế an toàn: **XPath variable binding** hoặc API expression/AST có hợp đồng rõ ràng.
5. Phân biệt **XPath injection**, **XQuery injection**, **XXE** và lỗi phân quyền XML.
6. Kiểm tra tìm kiếm, xác thực, tenant isolation và hành vi xử lý lỗi bằng dữ liệu giả.
7. Áp dụng checklist code review trước khi đưa chức năng XPath vào production.

## 2. XPath làm việc như thế nào?

Một tài liệu XML có cấu trúc cây gồm phần tử (*element*), thuộc tính (*attribute*), text và các loại node khác. XPath lựa chọn các node hoặc tính toán giá trị dựa trên cấu trúc đó.

Ví dụ:

~~~xml
<directory>
  <tenant id="a">
    <user id="101" active="true">
      <username>alice</username>
      <email>alice@example.test</email>
      <role>member</role>
    </user>
  </tenant>
  <tenant id="b">
    <user id="202" active="true">
      <username>alice</username>
      <email>alice.b@example.test</email>
      <role>admin</role>
    </user>
  </tenant>
</directory>
~~~

| Biểu thức XPath | Ý nghĩa khái quát |
| --- | --- |
| `/directory/tenant` | Lấy các tenant là con trực tiếp của root |
| `/directory/tenant/user` | Lấy tất cả user theo đường dẫn tuyệt đối |
| `//user` | Chọn các phần tử user từ mọi vị trí phù hợp |
| `/directory/tenant[@id='a']/user` | Chọn user thuộc tenant có attribute id bằng a |
| `//user[username='alice']` | Chọn user có phần tử con username khớp Alice |
| `//user[@active='true']` | Lọc theo attribute active |
| `//user[role='member' and username='alice']` | Kết hợp hai điều kiện bằng AND |
| `//user[role='member' or role='admin']` | Kết hợp bằng OR |
| `count(//user)` | Trả số lượng node user trong ngữ cảnh tìm kiếm |

**Lưu ý:** Ví dụ trên dùng cách diễn giải thông dụng của **XPath 1.0**. XPath 2.0/3.x có thêm kiểu dữ liệu, các toán tử và khả năng khác. Không thể mặc định mọi engine triển khai cùng một phiên bản hoặc cùng bộ hàm mở rộng; cần đọc docs của processor cụ thể.

### 2.1. Predicate là nơi dễ xuất hiện injection

Predicate được đặt trong dấu ngoặc vuông `[...]` để lọc node theo điều kiện:

~~~xpath
//user[username = 'alice' and role = 'member']
~~~

Đoạn `username = 'alice'` chỉ đúng khi ứng dụng muốn so sánh với giá trị Alice. Nếu ứng dụng tự ghép input vào giữa dấu nháy, dữ liệu có cơ hội ảnh hưởng đến cách parser nhận diện **literal, toán tử, hàm và ngoặc**.

### 2.2. XPath không chỉ tìm theo chuỗi

Một biểu thức XPath có thể:

- Truy cập các node và attribute theo đường dẫn tương đối/tuyệt đối.
- Lọc bằng điều kiện logic, so sánh, tính toán hoặc hàm.
- Trả **node set**, boolean, number hoặc string tùy engine/phiên bản.
- Sử dụng namespace, biến và hàm mở rộng khi processor hỗ trợ.
- Được lồng trong những công nghệ khác như XSLT, XQuery hoặc XPath-based routing.

Vì vậy một endpoint chỉ cần “tìm một user” vẫn có thể tạo hậu quả lớn nếu backend đánh giá một biểu thức XPath không được kiểm soát với tài liệu chứa thông tin nhạy cảm.

## 3. Nguồn dữ liệu và ranh giới tin cậy

XPath injection có thể xuất hiện khi ứng dụng nhận:

- Username, email hoặc mã nhân viên từ biểu mẫu đăng nhập/tìm kiếm.
- Tham số truy vấn HTTP quyết định điều kiện lọc hoặc thứ tự tìm kiếm.
- XML/JSON từ webhook, nội dung file import, message queue hoặc kết quả API đối tác.
- Giá trị lưu trong database rồi được dùng để dựng biểu thức XPath sau đó (*second-order injection*).
- Một biểu thức lọc do người dùng, hệ thống báo cáo hoặc LLM/agent sinh ra.

Điểm gây lỗi nằm ở việc ứng dụng **chèn chuỗi input vào expression source trước khi processor parse**:

~~~mermaid
flowchart TD
    A["Input không tin cậy<br/>HTTP / file / webhook / LLM"] --> B["Parse + validate input contract"]
    B --> C{"Tạo XPath như thế nào?"}
    C --> D["Nối input vào XPath text"]
    C --> E["XPath cố định + variable binding"]
    D --> F["XPath parser nhận expression<br/>có cú pháp từ input"]
    E --> G["XPath parser nhận expression cố định<br/>input chỉ là value"]
    F --> H["Đánh giá trên XML tree"]
    G --> H
    I["Quyền, tenant, XML scope, resource limits"] -.-> H
~~~

Hãy đặt bốn câu hỏi khi review:

1. **Source:** ai kiểm soát giá trị được gửi đến?
2. **Transformation:** giá trị có được decode, normalize, nối chuỗi hoặc convert kiểu không?
3. **Sink:** phương thức `evaluate()`, `xpath()`, `XPath()` hay XQuery processor sẽ phân tích đoạn nào thành cú pháp?
4. **Authority:** XML tree chứa dữ liệu nào, processor có extension function, quyền truy cập file/network hay dữ liệu tenant khác không?

Một giá trị đã được lưu trong database hoặc đã ký bởi webhook **không tự trở thành một XPath expression đáng tin**. Xác thực nguồn và kiểm soát cú pháp truy vấn là hai yêu cầu riêng biệt.

## 4. Anti-pattern: nối input trực tiếp vào XPath

Một ứng dụng có thể tạo expression:

~~~python
# Ví dụ KHÔNG AN TOÀN: chỉ dùng để nhận diện lỗi.
def unsafe_find_user(xml_tree, raw_username):
    expression = (
        "/users/user[username = '" + raw_username + "']"
    )
    return xml_tree.xpath(expression)
~~~

Giả sử `raw_username = "alice"`, biểu thức được tạo ra như mong đợi:

~~~xpath
/users/user[username = 'alice']
~~~

Nhưng nếu giá trị chứa dấu nháy đơn, dấu ngoặc hoặc đoạn text giống toán tử XPath thì **câu XPath được tạo không còn chắc chắn là phép so sánh một literal**. Một chuỗi có thể làm biểu thức lỗi cú pháp; ở những kết hợp có cú pháp hợp lệ, nó có thể làm điều kiện logic trả thêm các node ngoài mong đợi.

Một ví dụ minh họa giá trị test không mang hành động phá hoại:

~~~text
Input giả lập để kiểm tra ranh giới:
  ' or '1'='1

Yêu cầu an toàn:
  Xem toàn bộ input trên như một username literal duy nhất.
  Nếu không có user mang đúng username đó, kết quả phải rỗng.
~~~

Đây là chuỗi mô phỏng biểu thức điều kiện, không phải chỉ dẫn để thử trên hệ thống thật. Không cần tác động dữ liệu thật hoặc truy cập trái phép để chứng minh nguyên tắc.

### 4.1. Vì sao lỗi xuất hiện?

Lỗi không phải do người dùng “nhập ký tự lạ”, mà do **developer dựng cú pháp truy vấn từ input**. Dấu nháy là ký tự hợp lệ trong nhiều loại dữ liệu, ví dụ tên `O'Brien`. Nếu phải cấm mọi ký tự có ý nghĩa cú pháp trong tất cả các trường, ứng dụng vừa khó dùng vừa vẫn có nguy cơ bị lỗi ở context khác.

### 4.2. Không thể lấy cách escape SQL áp dụng cho XPath

SQL parameter binding và XPath variable binding cùng có mục tiêu tách data/code, nhưng **cú pháp, literal grammar và API khác nhau**. Việc thay thế dấu nháy đơn kiểu SQL, URL-encode hoặc HTML-escape input không phải cách bảo vệ XPath dùng chung.

Trong XPath 1.0, biểu diễn một string literal tùy ý có cả dấu nháy đơn và nháy kép bằng nối text thường cần xây biểu thức `concat(...)`; cách này dễ viết sai và khó kiểm thử. **Variable binding tốt hơn** vì giá trị không cần được trình bày như một mảnh expression source.

## 5. Tác động của XPath injection

Tác động thực tế phụ thuộc vào tài liệu XML, engine và cách ứng dụng sử dụng kết quả:

| Hệ quả | Khi nào có thể xảy ra | Tại sao quan trọng |
| --- | --- | --- |
| **Trả sai tập kết quả** | Filter bị thay đổi điều kiện | Endpoint trả record không được yêu cầu |
| **Bypass logic xác thực** | Hệ thống dùng query hit như bằng chứng đăng nhập hoặc đưa sai điều kiện credential vào XPath | Nhầm định danh/kiểm tra credential |
| **Lộ dữ liệu** | Tài liệu chứa nhiều user, tenant hoặc thuộc tính nhạy cảm | Kết quả có thể vượt phạm vi user |
| **Nhầm group/quyền** | XPath tìm role hoặc membership và ứng dụng tin nhầm kết quả | Cấp quyền không đúng |
| **Lỗi và suy đoán thông tin** | Parse error, phản hồi khác nhau hoặc dữ liệu bị tiết lộ trong error | Có thể hỗ trợ enumeration |
| **Cạn kiệt tài nguyên** | Biểu thức hoặc tìm kiếm quá rộng, tài liệu rất lớn | Tăng CPU, bộ nhớ và latency |
| **Tác động mở rộng qua extension** | Processor có hàm mở rộng hoặc đường tới tài nguyên đặc quyền | Bề mặt tác động phụ thuộc cấu hình processor |

**Không nên suy luận “XPath injection luôn đọc được file hệ thống hoặc thực thi lệnh”.** Khả năng đó không phải tính chất chung của XPath. Những tác động ngoài việc query XML phụ thuộc tính năng bổ sung của processor, XSLT/XQuery, extension functions hoặc quyền của ứng dụng.

### 5.1. XML authentication là ví dụ rủi ro nổi bật

Một ứng dụng cũ có thể lưu danh tính/role trong XML rồi tự tạo XPath kiểm tra username/password:

~~~python
# Anti-pattern: không dùng làm thiết kế authentication.
expression = (
    "/users/user[username='" + username
    + "' and password='" + password
    + "']"
)
matched = xml_tree.xpath(expression)
is_logged_in = bool(matched)
~~~

Có **hai vấn đề**:

1. Username/password bị nối vào cú pháp XPath, gây injection.
2. Bản thân việc lưu/so sánh mật khẩu dạng text trong XML là một thiết kế xác thực cần thay thế, độc lập với injection.

Một thiết kế tốt hơn dùng hệ thống identity đã được kiểm chứng, thuật toán băm mật khẩu phù hợp, rate limiting và kiểm soát phiên. Nếu buộc phải lookup XML, vẫn phải bind tham số và kiểm tra danh tính, nhưng **binding không biến một hệ thống xác thực yếu thành tốt**.

## 6. Phòng vệ cốt lõi: XPath variable binding

**Variable binding** cho phép câu XPath giữ cấu trúc do server định nghĩa và tham chiếu tới những **biến được truyền giá trị riêng**. Ví dụ:

~~~xpath
/users/user[username = $username]
~~~

Tại đây, `$username` là **variable reference trong XPath expression**, không phải một chuỗi raw đã nối vào giữa dấu nháy. Ứng dụng truyền giá trị cho biến theo API của processor.

So sánh:

| Cách làm | Query expression | Dữ liệu người dùng đi vào đâu? |
| --- | --- | --- |
| Nối chuỗi | `"...[username='" + input + "']"` | Đi vào văn bản XPath **trước** khi parse |
| Variable binding | `"...[username = $username]"` | Đi vào **giá trị biến** khi evaluate |
| AST/expression API được hỗ trợ | Cấu trúc node expression do server tạo | Value được biểu diễn như value node/binding |
| Denylist ký tự | Vẫn nối input sau khi chặn một số mẫu | Không đảm bảo tách data khỏi syntax |

Không phải mọi XPath library đều hỗ trợ binding biến cùng một cách. Cần **đọc tài liệu engine và phiên bản thực tế**, phân biệt API nhận **expression source** với API nhận **variable values**.

### 6.1. Quy tắc khi có cấu trúc động

Placeholder/variable dành cho **giá trị**; không thể mặc định truyền một tên element, attribute, namespace prefix, hàm hoặc đoạn XPath hoàn chỉnh rồi mong processor coi đó là cú pháp an toàn.

Ví dụ client được chọn field tìm kiếm: `username` hoặc `email`. Server nên có mapping:

~~~python
# Cấu trúc expression do server định nghĩa, không nhận raw XPath.
FIELD_EXPRESSIONS = {
    "username": "/directory/tenant/user[username = $value]",
    "email": "/directory/tenant/user[email = $value]",
}
~~~

Nếu có yêu cầu lọc theo tenant, cần ràng buộc thêm biến tenant hoặc lựa chọn **XML subtree đã được kiểm soát**; chỉ mapping field như trên **chưa giải quyết authorization**.

Một client yêu cầu `field="//user/role"` hoặc gửi nguyên một `xpath_filter` không nên được chuyển trực tiếp thành source của expression.

## 7. Ví dụ Python lxml: biểu thức cố định và biến

Thư viện `lxml.etree` hỗ trợ đánh giá XPath với biến. Ví dụ minh họa một chức năng **lookup**, không phải hệ thống đăng nhập.

### 7.1. Chuẩn bị XML và parser có kiểm soát

~~~python
from lxml import etree

# Fixture XML giả lập; không chứa dữ liệu thật.
xml_data = b"""
<directory>
  <tenant id="a">
    <user><username>alice</username><role>member</role></user>
    <user><username>O'Brien</username><role>member</role></user>
  </tenant>
  <tenant id="b">
    <user><username>alice</username><role>admin</role></user>
  </tenant>
</directory>
"""

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
)
root = etree.fromstring(xml_data, parser=parser)
~~~

Các cấu hình parser hướng đến giảm nguy cơ khi nhận XML không tin cậy. **Chúng không thay thế giới hạn kích thước/độ sâu input, quản lý tài nguyên hoặc khuyến cáo parser cho phiên bản đang dùng.** Nếu XML chỉ là dữ liệu do server quản lý, vẫn cần biết chính xác nguồn và vòng đời tài liệu.

### 7.2. Compile XPath một lần, truyền values riêng

~~~python
from lxml import etree

# Biểu thức do server định nghĩa. Hai biến chỉ ở vị trí value.
LOOKUP_USER = etree.XPath(
    "/directory/tenant[@id = $tenant_id]/user[username = $username]"
)

def find_user(root, authenticated_tenant_id, input_username):
    if type(authenticated_tenant_id) is not str:
        raise ValueError("Invalid tenant context")
    if type(input_username) is not str:
        raise ValueError("Expected username string")
    if not 1 <= len(input_username) <= 100:
        raise ValueError("Username out of range")

    matches = LOOKUP_USER(
        root,
        tenant_id=authenticated_tenant_id,
        username=input_username,
    )

    if len(matches) > 1:
        raise ValueError("Ambiguous user identity")
    return matches[0] if matches else None
~~~

**Vì sao tốt hơn nối chuỗi?**

- Expression `/directory/tenant[@id = $tenant_id]/user[username = $username]` **không thay đổi** theo ký tự trong username.
- `username` và `tenant_id` là những giá trị truyền cho XPath engine bằng variable binding.
- Điều kiện tenant nằm trong query; input username không thể được phép tự thay thế một nhánh khác.
- Kết quả nhiều hơn một entry được xem là bất thường theo contract lookup một user.

**Quan trọng:** `authenticated_tenant_id` phải được lấy từ **ngữ cảnh người gọi đã xác thực** và kiểm tra quyền, không lấy nguyên một tham số client tự khai. Với nhiều loại user có ACL phức tạp, cần thêm authorization ở cấp tài nguyên.

### 7.3. Kiểm tra với ký tự đặc biệt

~~~python
# Dấu nháy đơn trong username không phá cú pháp XPath.
person = find_user(root, "a", "O'Brien")
assert person is not None
assert person.findtext("username") == "O'Brien"

# Chuỗi giống biểu thức logic chỉ là literal username.
looks_like_expression = "' or '1'='1"
assert find_user(root, "a", looks_like_expression) is None

# Cùng username nhưng tenant khác là một entry khác.
person_a = find_user(root, "a", "alice")
person_b = find_user(root, "b", "alice")
assert person_a is not person_b
assert person_a.findtext("role") == "member"
assert person_b.findtext("role") == "admin"
~~~

Những assertions chỉ chứng minh hành vi của **một XPath và một XML fixture cụ thể**. Ứng dụng vẫn phải kiểm tra quyền của actor trên entry và việc không rò rỉ thông tin ra API response.

### 7.4. Nếu vẫn cần truy vấn động thì làm sao?

Nếu client có trường `lookup_by` với enum `username`/`email`, chọn hai compiled XPath **cố định**:

~~~python
XPATH_BY_FIELD = {
    "username": etree.XPath(
        "/directory/tenant[@id=$tenant]/user[username=$value]"
    ),
    "email": etree.XPath(
        "/directory/tenant[@id=$tenant]/user[email=$value]"
    ),
}

def lookup_by_field(root, field, tenant_id, value):
    expression = XPATH_BY_FIELD.get(field)
    if expression is None:
        raise ValueError("Unsupported lookup field")
    if type(value) is not str or len(value) > 320:
        raise ValueError("Invalid lookup value")

    return expression(root, tenant=tenant_id, value=value)
~~~

Cột/element được chọn từ **mapping do server quản lý**, value vẫn được bind. Nếu sản phẩm cần DSL truy vấn, hãy parse theo grammar hạn chế, kiểm soát số node/độ sâu, allowlist path và operator, rồi compile qua API hỗ trợ binding thay vì thực thi raw XPath từ client.

## 8. Java JAXP XPath: dùng XPathVariableResolver

Với Java JAXP, `javax.xml.xpath.XPath` hỗ trợ `XPathVariableResolver`. Resolver cung cấp giá trị khi processor đánh giá một biến XPath. Ví dụ dùng một `org.w3c.dom.Document` đã parse theo cấu hình bảo mật phù hợp:

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class UserSearch {
    public static NodeList findByUsername(Document document, String username)
            throws Exception {
        if (username == null || username.length() == 0
                || username.length() > 100) {
            throw new IllegalArgumentException("Invalid username");
        }

        XPath xpath = XPathFactory.newInstance().newXPath();

        xpath.setXPathVariableResolver((QName name) -> {
            if ("requested".equals(name.getLocalPart())
                    && (name.getNamespaceURI() == null
                        || name.getNamespaceURI().isEmpty())) {
                return username;
            }
            throw new IllegalArgumentException("Unexpected XPath variable");
        });

        // Expression không chứa username do user cung cấp.
        XPathExpression expression =
            xpath.compile("/directory/tenant/user[username = $requested]");

        return (NodeList) expression.evaluate(
            document, XPathConstants.NODESET
        );
    }
}
~~~

Ví dụ nhằm minh họa **variable resolver**, không phải trọn vẹn một hàm phân quyền. Trước khi sử dụng kết quả, phải xác minh tenant/ACL theo actor; ở Java code thực tế cần quản lý lifecycle và concurrency của processor/resolver theo API/version. Đặc biệt, **không chia sẻ một XPath instance có mutable resolver state giữa request** nếu thư viện không cam kết thread safety phù hợp.

### 8.1. Parser Java vẫn cần cấu hình riêng

Document được truyền vào `findByUsername` phải được parse đúng cách. Khi xử lý XML không tin cậy, cần đánh giá:

- Chế độ namespace-aware đúng schema và logic tìm kiếm.
- Cấu hình ngăn DTD/external entity nếu không có nhu cầu.
- Giới hạn kích thước file, số node, độ sâu, timeout và tài nguyên.
- Chặn external resource resolution khi không cần.
- Quy tắc xử lý parser error, encoding và conversion.

Cách cấu hình cụ thể của `DocumentBuilderFactory`, `SAXParserFactory`, StAX hoặc các XML library khác không giống nhau. **XPath variable binding không thay thế XML parser hardening** và không tự ngăn XXE.

## 9. XPath injection khác XXE thế nào?

**XPath injection** và **XML External Entity (XXE)** đều có thể xuất hiện trong một ứng dụng xử lý XML, nhưng điểm tin cậy bị vượt qua khác nhau:

| Đặc điểm | XPath injection | XXE / vấn đề parser XML |
| --- | --- | --- |
| Điểm vào | Dữ liệu bị ghép vào XPath **expression source** | XML do bên ngoài gửi chứa các cấu trúc entity/DTD mà parser có thể xử lý |
| Cơ chế | Dữ liệu thành predicate/path/operator/hàm XPath | Parser mở rộng entity hoặc truy cập tài nguyên ngoài tùy cấu hình |
| Tác động thường xét | Query sai node, vượt filter, lộ dữ liệu, tốn tài nguyên | Đọc resource ngoài ý định, SSRF/DoS tùy parser và quyền |
| Biện pháp chính | Variable binding; cấu trúc XPath do server kiểm soát | Parser hardening; chặn entity/resource không cần; resource limits |
| Có thay thế nhau không? | **Không** | **Không** |

Một ứng dụng có thể dùng parser an toàn trước XXE nhưng vẫn bị XPath injection nếu nối username vào XPath. Ngược lại, truy vấn XPath dùng binding đúng không bảo vệ XML parser được cấu hình cho phép entity từ tài liệu không tin cậy.

**XSLT** cũng là một ngữ cảnh riêng: stylesheet có thể chứa XPath và khả năng truy cập tài nguyên/hàm mở rộng tùy processor. Nếu cho người dùng cung cấp stylesheet tùy ý, bề mặt rủi ro không chỉ là injection vào một XPath expression. Cần chính sách tin cậy, sandbox và quyền riêng.

## 10. XPath và XQuery: giống nguyên nhân, khác khả năng

**XQuery** là ngôn ngữ truy vấn và biến đổi dữ liệu XML, có thể sử dụng XPath expressions trong các biểu thức lớn hơn. XQuery có cấu trúc điều kiện, biến, hàm, biểu thức `for`/`let`/`where`/`return`, và trong một số engine có khả năng đọc tài liệu hoặc gọi extension ngoài dữ liệu đầu vào.

Một biểu thức XQuery có biến ngoài minh họa:

~~~xquery
declare variable $requested as xs:string external;

for $u in /directory/tenant/user
where string($u/username) = $requested
return $u
~~~

**Điểm an toàn:** Ứng dụng phải **bind `$requested` qua API external-variable của XQuery processor**, không thực hiện `replace("$requested", raw_user_input)` trên text trước khi compile. Khả năng hỗ trợ external variables, cú pháp khai báo và cách nhận kiểu phụ thuộc engine (ví dụ Saxon, BaseX, eXist-db); phải đọc docs và version của processor đang dùng.

### 10.1. So sánh XPath và XQuery injection

| Khía cạnh | XPath | XQuery |
| --- | --- | --- |
| Mục đích thường gặp | Chọn/kiểm tra node trong XML | Truy vấn và biểu diễn/biến đổi kết quả phức tạp |
| Biểu thức có thể bị ghép sai | Path, predicate, hàm, literal | Biểu thức XPath, khai báo biến, FLWOR, hàm, module |
| Cách giữ input là data | Variable binding hoặc AST/API | External variable binding hoặc API truy vấn tham số |
| Cấu trúc động | Path/attribute/operator phải allowlist | Query module/function/collection/URI càng phải kiểm soát |
| Tác động nâng cao | Phụ thuộc engine và extension | Phụ thuộc processor, quyền, hàm/mô-đun và extension |

Không nên coi **XPath escaping** là “cách làm an toàn cho mọi XQuery”. Cùng giá trị string có thể nằm trong các ngữ cảnh khác nhau: literal value, QName, path, URI, XML constructor hoặc function argument. Với cả hai ngôn ngữ, **ưu tiên binding và cấu trúc do server kiểm soát**.

### 10.2. Hạn chế quyền của XQuery processor

Nếu processor có thể truy cập tài liệu ngoài, import module, gọi hàm mở rộng hay ghi tài nguyên, cần:

- Cấp quyền nhỏ nhất cho process và database.
- Giới hạn file/network access và tài nguyên được phép.
- Chỉ cho phép module/function được kiểm soát.
- Không coi query output từ AI hoặc người dùng là trusted query source.
- Áp dụng timeout, quota và audit cho truy vấn tốn tài nguyên.

Các kiểm soát này giảm tác động nếu có lỗi trong cách tạo truy vấn, nhưng không thay **variable binding**.

## 11. XPath 1.0, 2.0 và engine-specific behavior

Khác biệt giữa các engine có thể làm một ý tưởng lọc tưởng như đúng trở thành lỗi:

- **XPath 1.0** có mô hình node-set và chuyển đổi kiểu khi so sánh; một phép so sánh node-set với string có ngữ nghĩa riêng.
- **XPath 2.0/3.x** có sequence, kiểu dữ liệu XPath/XQuery, toán tử và các khả năng mới hơn; một số biểu thức không thể dùng trên engine XPath 1.0.
- **Hàm mở rộng** và namespace functions khác nhau theo processor.
- **XSLT processor** có thể truyền context node, variable/function resolver khác với một API XPath thuần.
- **Không gian tên XML** khiến một element mang namespace URI khác một element không namespace, dù local name trông giống nhau.
- **Quy tắc whitespace, Unicode, collation và numeric coercion** có thể ảnh hưởng đến kết quả so sánh.

Do đó, kết luận “đã bind giá trị” chỉ xử lý **cú pháp injection**. Ứng dụng còn phải định nghĩa **query semantics** đúng với schema XML, version XPath, yêu cầu identity và bảo mật.

### 11.1. Không nhầm string value với path name

Ngay cả nếu engine hỗ trợ biến chứa chuỗi `"email"`, một biểu thức như `/user/$field` không có nghĩa mọi engine sẽ đánh giá chuỗi đó như tên element. Nếu cần chọn field động, **mapping từ enum sang expression/path cố định** là cách dễ review.

### 11.2. Namespace cần được kiểm soát

Ví dụ XML sau có namespace:

~~~xml
<d:directory xmlns:d="urn:example:directory">
  <d:user>
    <d:username>alice</d:username>
  </d:user>
</d:directory>
~~~

Một XPath áp dụng prefix đã map có thể là:

~~~xpath
/d:directory/d:user[d:username = $requested]
~~~

Ứng dụng cần cấu hình namespace mapping trong processor, ví dụ mapping `d` → `urn:example:directory`. **Không lấy raw prefix hoặc namespace declaration từ user để ghép tùy ý vào XPath**, trừ khi đã định nghĩa một grammar và allowlist phù hợp.

### 11.3. Không dựa vào thông báo lỗi để nhận diện “không tồn tại”

Một expression parse error, variable resolver error hoặc XML parser error khác hoàn toàn kết quả “không khớp node nào”. Không nên xử lý mọi exception như đăng nhập thất bại bình thường rồi dùng fallback query rộng hơn. Trong vận hành, trả lỗi chung phù hợp ra client nhưng giữ mã lỗi và trace an toàn để điều tra.

## 12. Xác thực và phân quyền: một node khớp không đủ

Khi XPath được dùng để tra cứu danh tính, có ba bước độc lập:

1. **Lookup:** tìm entry/record phù hợp từ XML hoặc cơ sở dữ liệu.
2. **Authentication:** xác minh người dùng thực sự sở hữu credential, token, session hoặc identity đã được chấp nhận.
3. **Authorization:** xác định người dùng được truy cập tài nguyên, tenant và hành động nào.

Ví dụ một query:

~~~xpath
/directory/tenant[@id=$tenant]/user[username=$username]
~~~

có thể tìm đúng user nhưng **không chứng minh người gửi đã đăng nhập**. Nếu backend tin một result node rồi lập session mà không kiểm chứng credential, đó là lỗi logic xác thực. Nếu client được tự khai `tenant` mà không kiểm tra quyền, query vẫn có thể trả dữ liệu tenant khác dù `username` được bind.

### 12.1. Bảo vệ tenant scope

Một chương trình đa tenant có thể có hai user tên Alice. Nên:

- Sử dụng tenant từ **authenticated server context**.
- Ràng buộc node XML cần đọc vào subtree/collection được cho phép.
- Với tài liệu lớn, cân nhắc phân tách dữ liệu theo tenant và phân quyền từ lớp lưu trữ.
- Kiểm tra **đúng node ID và tenant ID**, không chỉ số lượng kết quả.
- Không trả toàn bộ XML subtree nếu API chỉ cần vài field.
- Đặt quyền trên endpoint/service; đừng trông chờ frontend chỉ ẩn nút truy cập.

### 12.2. AND/OR và dấu ngoặc vẫn có thể tạo lỗi quyền

Giả sử một expression kết hợp nhiều điều kiện trong predicate; nếu developer đặt một nhánh `or` có khả năng bỏ qua điều kiện tenant, truy vấn có thể trả dữ liệu ngoài phạm vi **mà không có injection**, vì cú pháp là do code server viết sai.

Giống các query language khác, **parameter binding ngăn input sửa expression source**, không bảo đảm expression source đó đã thể hiện chính xác quy tắc phân quyền.

## 13. Dynamic XPath: khi nào cần và thiết kế ra sao?

Một số màn hình muốn “lọc XML nâng cao”. Việc cho người dùng gửi nguyên XPath có thể dễ làm nhưng mở rộng đáng kể bề mặt tấn công:

~~~json
{
  "xpath": "//user[role='admin']"
}
~~~

Nếu hệ thống tự evaluate field này trên document chứa dữ liệu không công khai, người dùng đã được trao khả năng tạo một truy vấn theo ngôn ngữ có cú pháp đầy đủ. **Đó không nhất thiết là injection nếu sản phẩm chủ đích cung cấp XPath editor**, nhưng đây là **thiết kế quyền truy vấn** cần sandbox và giới hạn dữ liệu cực kỳ rõ. Một endpoint thông thường không nên làm vậy.

### 13.1. Tạo DSL hạn chế thay cho raw XPath

Thay vì nhận một chuỗi XPath:

~~~json
{
  "field": "username",
  "operation": "equals",
  "value": "alice"
}
~~~

Server có thể:

1. Allowlist field `username`/`email` với các XPath expressions cố định.
2. Allowlist operation `equals`, hoặc giới hạn `contains` nếu sản phẩm hỗ trợ.
3. Validate value theo kiểu/độ dài và encoding hợp đồng.
4. Bind value qua variable API.
5. Giới hạn số điều kiện, độ sâu và tập node được phép tìm kiếm.
6. Áp tenant/ACL độc lập và giới hạn kết quả.
7. Ghi audit metadata khi có truy vấn bất thường.

Trong trường hợp cần expression tree nhiều nhánh, nên dùng API/AST chính thức của engine nếu có, thay vì tự viết string parser hoặc khớp regex từng mảnh XPath.

### 13.2. Denylist không đủ

Chặn dấu nháy, dấu ngoặc hoặc từ `or` có thể gây false positive với tên người dùng và không bảo vệ các đường khác như path, function hoặc một giá trị đã được decode lại. **Không dùng denylist thay variable binding và kiểm soát cấu trúc truy vấn**.

## 14. Canonicalization và dữ liệu đi qua nhiều lớp

Input có thể trải qua URL decoding, JSON parsing, Unicode normalization, XML parsing và các bước chuyển đổi khác trước khi đến XPath engine. Nếu validator và sink nhìn thấy **hai biểu diễn khác nhau**, chương trình có thể đưa ra quyết định sai.

Các điểm cần kiểm tra:

- Input có được decode **một lần có chủ đích** theo giao thức đầu vào không?
- Có chỗ nào tự động decode thêm sau validation không?
- JSON field có đúng kiểu string, không nhận object/array bất ngờ không?
- Có chuẩn hóa Unicode/case theo **quy tắc định danh thực tế** không?
- Các giá trị dùng để so sánh có được giữ nguyên sau bước parse và trước khi bind không?
- XML parser có thay đổi whitespace/entity/namespace semantics làm kết quả khác dự kiến không?
- Một giá trị đã escape để in XML có đang bị xem nhầm là “an toàn để ghép XPath” không?

**Không có phép “sanitize một lần, dùng ở mọi nơi”**. XPath variable binding bảo vệ dữ liệu tại XPath sink; khi kết quả lại được đưa vào SQL, HTML, shell, LDAP hoặc prompt của agent, sink mới cần lớp bảo vệ tương ứng.

## 15. Kiểm thử XPath injection đúng bất biến

Đối với XPath injection, một bài test không nên chỉ kiểm tra “đầu vào xấu bị chặn”. Cần xác minh **dữ liệu ở vai trò dữ liệu, tập kết quả đúng và không vượt quyền**.

| Tình huống | Input/điều kiện | Kết quả kỳ vọng |
| --- | --- | --- |
| Tra cứu thông thường | `alice` | Trả đúng record được cho phép |
| Có dấu nháy đơn | `O'Brien` | Không lỗi parse; so sánh literal chính xác |
| Có dấu nháy kép | `Anh "B"` | Không đổi grammar; tìm đúng giá trị nếu tồn tại |
| Text giống biểu thức | `' or '1'='1` | Được coi là string literal, không mở rộng kết quả |
| Dấu ngoặc và slash | Giá trị chứa `[`, `]`, `/` | Không thay XPath path/predicate |
| Unicode | Tên tiếng Việt hoặc ký tự kết hợp | Được xử lý theo schema và canonicalization policy |
| Empty input | `""` | Từ chối hoặc tra cứu theo hợp đồng rõ ràng |
| Sai kiểu | Object/array thay string | Validator từ chối trước XPath |
| Multiple results | Hai entry cùng username trong scope | Từ chối mơ hồ, không lấy node đầu tiên |
| Cross-tenant | Cùng username ở hai tenant | Không trả record ngoài tenant |
| Dynamic field | Field ngoài allowlist | Không biến field thành raw XPath |
| XML không tin cậy | DTD/entity hoặc tài liệu quá lớn | Parser policy và resource limit được kiểm tra |
| Wrong namespace | XML có namespace khác | Không fallback sang truy vấn rộng để “tìm cho có” |
| Extension function | Processor hỗ trợ extension | Không cho input tự tạo lời gọi ngoài policy |
| Error handling | XPath parse/evaluate lỗi | Không trả dữ liệu nhạy cảm hoặc bypass logic |
| Second-order | Giá trị từ DB/webhook được truy vấn sau | Vẫn bind ở XPath sink mới |
| Performance | Query lặp, document lớn | Rate/time/memory limits có hiệu lực |

### 15.1. Unit test cho cùng expression, đổi values

Với hàm `find_user` ở mục 7, một số assertions quan trọng:

~~~python
# Tất cả các lệnh dùng cùng compiled XPath object.
assert find_user(root, "a", "alice") is not None
assert find_user(root, "a", "O'Brien") is not None
assert find_user(root, "a", "' or '1'='1") is None

# Tenant không thể mở rộng qua input username.
assert find_user(root, "c", "alice") is None

# Các chuỗi không hợp lệ theo contract bị từ chối trước XPath.
try:
    find_user(root, "a", ["alice"])
except ValueError:
    pass
else:
    raise AssertionError("Unexpected input type accepted")
~~~

Test này minh họa **boundary**, không kiểm chứng toàn bộ XML parser configuration hoặc ứng dụng xác thực. Với production, kiểm thử phải dùng engine, XML schema, namespace, role và policy thật trong môi trường cô lập.

### 15.2. Integration test với XML thật hoặc dịch vụ XML database

Quy trình gợi ý:

1. Tạo XML fixture riêng với ít nhất hai tenant và dữ liệu giả.
2. Khởi tạo parser theo cấu hình giống production, vô hiệu tính năng không cần.
3. Gọi API ứng dụng bằng dữ liệu có dấu nháy, text giống biểu thức và Unicode.
4. Đối chiếu **ID/tenant của node**, không chỉ số node.
5. Kiểm tra không có dữ liệu ngoài quyền được serialize vào response.
6. Kích hoạt các nhánh filter động được phép và chứng minh cấu trúc chỉ đến từ mapping server.
7. Giới hạn kích thước/tốc độ xử lý và xác nhận timeout/error handling.
8. Kiểm tra log không in bí mật, XML nhạy cảm hoặc exception chi tiết ra client.

Một testcase trả 200 hoặc XPath đánh giá “không ném exception” **chưa chứng minh không có injection**. Phải assert tập kết quả và các bất biến quyền.

## 16. Case study: endpoint tra cứu hồ sơ nhân viên XML

Giả sử một hệ thống tích hợp cũ lưu hồ sơ nhân viên ở XML và có endpoint:

~~~text
GET /api/employees?username=<input>
~~~

### 16.1. Thiết kế ban đầu

~~~python
def employee_lookup_bad(tree, username):
    xpath_expression = (
        "//employee[username='" + username + "']"
    )
    return tree.xpath(xpath_expression)[0]
~~~

Những vấn đề có thể gặp:

- Username bị nối vào XPath expression, tạo điểm injection.
- `//employee` có thể tìm mọi vị trí trong tài liệu, không giới hạn tenant.
- Lấy `[0]` không kiểm tra **0, nhiều hơn một** hay quyền của record.
- Exception từ XPath parser hoặc index có thể lộ cấu trúc hệ thống.
- Nếu XML có attribute nhạy cảm, trả toàn bộ node có thể vượt response contract.

### 16.2. Thiết kế cải tiến

~~~python
from lxml import etree

EMPLOYEE_QUERY = etree.XPath(
    "/directory/tenant[@id=$tenant]/employee[username=$username]"
)

def employee_lookup(root, actor, raw_username):
    if type(raw_username) is not str:
        raise ValueError("Invalid username")
    if not 1 <= len(raw_username) <= 100:
        raise ValueError("Invalid username length")

    # Giả định helper ứng dụng xác thực tenant của actor.
    tenant = authorized_tenant_for_actor(actor)

    found = EMPLOYEE_QUERY(
        root,
        tenant=tenant,
        username=raw_username,
    )
    if len(found) != 1:
        return None

    employee = found[0]
    authorize_read_employee(actor, employee)
    return serialize_public_employee_fields(employee)
~~~

**Ba hàm helper** `authorized_tenant_for_actor`, `authorize_read_employee` và `serialize_public_employee_fields` là **pseudocode tích hợp nghiệp vụ**, không phải API của `lxml`. Chúng thể hiện rõ những kiểm soát mà variable binding không thể tự đảm nhận.

### 16.3. Kỳ vọng kiểm thử

- Username có dấu nháy chỉ được xem là một giá trị, không đổi query grammar.
- Alice ở tenant A không bị nhầm với Alice tenant B.
- Khi nhiều employee có cùng username trong scope, API xử lý mơ hồ theo contract.
- Người gọi không được xem profile ngoài quyền của mình dù biết username.
- Response không chứa thuộc tính nhạy cảm hoặc nguyên XML tree ngoài nhu cầu.
- Error từ parser/evaluator không làm fallback sang `//employee` không ràng buộc.

## 17. Quan hệ với SQL/NoSQL, LDAP, template và prompt injection

Dù mỗi công nghệ có cú pháp riêng, rủi ro chung là **dữ liệu không tin cậy được trao khả năng điều khiển interpreter**.

| Ngữ cảnh | Điểm dễ sai | Biện pháp chính |
| --- | --- | --- |
| SQL | Nối input vào query text | Prepared statements/parameter binding; allowlist identifier |
| NoSQL | Nhận filter/operator object từ client | Server-controlled query structure, schema validation |
| LDAP | Nối input vào LDAP filter hoặc DN | Filter-value escaping/API binding; DN builder đúng ngữ cảnh |
| XPath | Nối input vào XPath predicate/path | **XPath variables** và expression allowlist |
| XQuery | Nối input vào query module/expression | External variables, query policy và processor privilege |
| OS command | Nối input thành shell command | Argument array, không qua shell khi không cần |
| Template/XSS | Dữ liệu thành template source hoặc HTML/JS | Trusted templates, context-specific output encoding |
| Prompt injection | Văn bản ngoài thành chỉ dẫn của AI agent | Tool authorization, provenance, kiểm soát quyền ở server |

Dữ liệu được XPath trả về vẫn có thể chứa HTML, đoạn văn mạo danh hướng dẫn cho AI hoặc chuỗi nguy hiểm với SQL nếu lại bị nối vào những sink ấy. Một cơ chế “an toàn” chỉ có ý nghĩa **trong ngữ cảnh mà nó được thiết kế để bảo vệ**.

## 18. Những hiểu nhầm phổ biến

**“XML đã parse hợp lệ thì XPath không thể injection.”** Sai. Parser XML đọc dữ liệu nguồn, còn XPath expression là ngôn ngữ riêng. Một expression vẫn có thể bị lắp từ input không tin cậy.

**“Đã encode XML entity hoặc HTML nên có thể ghép XPath.”** Sai. XML/HTML escaping không có hợp đồng bảo vệ XPath expression grammar. Ưu tiên variable binding.

**“XPath chỉ đọc dữ liệu nên không gây tác động.”** Query có thể làm lộ dữ liệu, nhầm quyền, gây quá tải hoặc bị sử dụng trong logic xác thực. Processor có extension có thể có bề mặt khác.

**“Chặn dấu nháy đơn là đủ.”** Denylist không bao phủ mọi grammar, type coercion, dynamic path và phiên bản engine; còn làm hỏng dữ liệu hợp lệ.

**“Một XPath query compile thành công tức là đã an toàn.”** Compile chỉ chứng minh expression hợp lệ cú pháp, không chứng minh input không chi phối expression hoặc quyền tìm kiếm đúng.

**“Biến XPath có thể thay mọi tên node và toán tử.”** Variable thường là **giá trị**, không phải tên path/operator. Dùng mapping server-controlled cho phần cấu trúc.

**“Variable binding giải quyết cả XXE.”** Không. XXE là vấn đề xử lý XML entity/resource của parser, cần parser hardening độc lập.

**“Đã bind username thì người dùng không thể đọc tenant khác.”** Binding chỉ giữ query grammar; tenant/ACL phải được xác thực và kiểm tra độc lập.

**“Dữ liệu lấy từ database hoặc AI đã đủ tin cậy để thành XPath.”** Không. Tại XPath sink, dữ liệu ngoài vẫn phải được coi là giá trị, không thành expression source.

## 19. Checklist review một tính năng XPath

1. **Source:** giá trị đến từ HTTP, XML, webhook, DB đã lưu hay LLM?
2. **Sink:** code có gọi `evaluate`, `xpath`, `XPath`, XQuery processor hoặc một thư viện dùng XPath nội bộ không?
3. **Expression source:** có nối chuỗi/interpolation trước khi compile/evaluate không?
4. **Variable binding:** literal values có được truyền qua API biến của processor đúng phiên bản không?
5. **Dynamic structure:** element/attribute/path/function có đến từ allowlist/AST do server kiểm soát không?
6. **Input contract:** type, độ dài, Unicode, null/empty và encoding được quy định chưa?
7. **Parser safety:** XML có DTD/external entities/resource access không cần thiết đã bị hạn chế chưa?
8. **Namespaces:** URI/prefix được cấu hình đúng; có tránh fallback tìm kiếm toàn cây không?
9. **Identity/authorization:** tenant, ACL, group/role và danh tính có được xác minh độc lập chưa?
10. **Return semantics:** 0, 1 và nhiều kết quả được xử lý đúng; node-set/boolean/string có bị nhầm không?
11. **Error handling:** parse/evaluation error có làm lộ thông tin hoặc mở rộng query khi fallback không?
12. **Least privilege:** processor/XML DB có giới hạn file/network/extension/collection access không?
13. **Resource limits:** kích thước XML, độ sâu, số lượng kết quả, timeout và request rate có giới hạn?
14. **Test:** có quote, Unicode, text giống biểu thức, dynamic field, cross-tenant, error và second-order cases?
15. **Downstream sinks:** dữ liệu XML ra HTML/SQL/shell/agent có được bảo vệ theo context mới không?

## 20. Bài tập tự kiểm tra

### Bài 1 — Nhận diện điểm injection

~~~python
expr = "/users/user[email='" + request_email + "']"
result = xml_tree.xpath(expr)
~~~

**Yêu cầu:** xác định ranh giới tin cậy, giải thích vì sao email có dấu nháy có thể thay expression và viết lại bằng variable binding theo engine đang dùng.

### Bài 2 — XML parser và XPath

Ứng dụng tắt external entity resolution khi parse XML, nhưng vẫn tạo XPath bằng nối chuỗi từ username.

**Câu hỏi:** đã ngăn XPath injection chưa? Vì sao hardening XML parser và XPath variable binding là hai biện pháp khác nhau?

### Bài 3 — Query theo field do người dùng chọn

API nhận `{"field":"username","value":"alice"}` và cho phép `username` hoặc `email`. Hãy thiết kế mapping expression cố định, không ghép raw field vào XPath; giải thích vì sao parameter/value binding không tự thay tên element.

### Bài 4 — Tenant và quyền

Trong XML có hai tenant cùng username Alice. Một query dùng variable binding đúng nhưng chỉ tìm `//user[username=$name]`.

**Câu hỏi:** truy vấn đã an toàn đầy đủ chưa? Cần thêm điều kiện gì để một actor chỉ xem được bản ghi có quyền?

### Bài 5 — XQuery

Một đội kỹ thuật dùng XQuery để xuất báo cáo XML và nhận giá trị filter từ API. Họ xây query bằng string replacement vào đoạn `where`.

**Yêu cầu:** nêu hướng sửa bằng **external variable binding**, allowlist những thành phần cấu trúc động và kiểm soát quyền của XQuery processor.

## 21. Tổng kết

**XPath injection là lỗi biến dữ liệu bên ngoài thành cú pháp của một XPath expression**, thường do ghép raw input vào predicate hoặc path trước khi parser XPath chạy. Lỗ hổng có thể làm thay đổi tập kết quả, gây lỗi, lộ dữ liệu hoặc ảnh hưởng logic xác thực/phân quyền; hậu quả cụ thể phụ thuộc engine, tài liệu XML và quyền ứng dụng.

Biện pháp trọng tâm là **dùng expression do server kiểm soát và truyền input như giá trị thông qua XPath variable binding**, kết hợp validation đúng hợp đồng, allowlist phần cấu trúc động, giới hạn phạm vi XML/tenant và kiểm thử kết quả thực tế. Bên cạnh đó cần hardening XML parser để xử lý XXE/entity riêng biệt, giới hạn quyền và tài nguyên của XPath/XQuery processor, kiểm tra danh tính/ACL và bảo vệ mọi sink tiếp theo.

Khi thiết kế hoặc review, luôn đặt câu hỏi: **“Giá trị người dùng đang được dùng làm dữ liệu để so sánh, hay đã bị lắp thành một phần ngôn ngữ truy vấn?”** Trả lời đúng câu hỏi đó là nền tảng của phòng chống XPath injection.
