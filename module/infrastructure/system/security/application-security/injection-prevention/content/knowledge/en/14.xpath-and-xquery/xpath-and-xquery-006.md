# XPath predicate injection: khi dữ liệu biến thành điều kiện truy vấn XML

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **XPath predicate** là gì, vì sao dấu ngoặc vuông `[...]` quyết định tập node được chọn và nơi xuất hiện **XPath injection**.
2. Nhận diện luồng dữ liệu từ HTTP, mobile app, file, database hoặc kết quả tích hợp bị ghép thành XPath expression thay vì được xử lý như một giá trị.
3. Mô tả những cách input làm thay đổi điều kiện so sánh, kết hợp `and`/`or`, lựa chọn node và ngữ nghĩa trả kết quả.
4. Viết XPath có **variable binding** bằng Python `lxml` và Java JAXP, đồng thời biết giới hạn của XPath 1.0/2.0 và từng thư viện.
5. Xử lý **đường dẫn và tên phần tử động** bằng lựa chọn/allowlist do server quản lý, không cố dùng biến giá trị để thay toàn bộ cú pháp.
6. Kết hợp kiểm soát XML parser (XXE), phân quyền đối tượng, giới hạn kết quả, logging và kiểm thử hồi quy khi phòng chống injection.

## 1. XPath và predicate trong một truy vấn XML

**XPath (XML Path Language)** chọn các node hoặc đánh giá biểu thức trên cây XML. Một XPath expression có thể chứa đường dẫn, bước chọn node, trục (*axis*), tên phần tử, thuộc tính, hàm và **predicate**.

Ví dụ dữ liệu XML của một hệ thống quản lý tài khoản nội bộ:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<directory>
  <account id="a-101">
    <username>alice</username>
    <tenant>tenant-a</tenant>
    <enabled>true</enabled>
    <role>reader</role>
  </account>
  <account id="b-202">
    <username>bob</username>
    <tenant>tenant-b</tenant>
    <enabled>true</enabled>
    <role>manager</role>
  </account>
  <account id="c-303">
    <username>charlie</username>
    <tenant>tenant-a</tenant>
    <enabled>false</enabled>
    <role>reader</role>
  </account>
</directory>
```

Truy vấn ví dụ:

```xpath
/directory/account[username='alice' and enabled='true']
```

Biểu thức có các phần:

| Thành phần | Vai trò |
| --- | --- |
| `/directory/account` | Đường dẫn tới các phần tử `account` |
| `[ ... ]` | **Predicate**: chỉ giữ node thỏa điều kiện |
| `username`, `enabled` | Tên phần tử và phép định vị node tương đối |
| `=` và `and` | Toán tử, cấu trúc điều khiển điều kiện |
| `'alice'`, `'true'` | String literal trong cú pháp XPath |

Trong XPath 1.0, predicate có thể được đánh giá theo các quy tắc chuyển kiểu của XPath; biểu thức số còn có ngữ nghĩa vị trí (*position*), ví dụ `account[1]` chọn phần tử đầu theo ngữ cảnh. Ở bài này, ta tập trung vào **biểu thức logic trong predicate**, đặc biệt khi giá trị trong điều kiện đến từ người dùng.

### Phân biệt XPath với XML

XML là **dữ liệu dạng cây**, còn XPath là **ngôn ngữ truy vấn** trên cây đó. Ký tự nằm trong nội dung phần tử XML không tự động trở thành XPath. Rủi ro xuất hiện khi chương trình lấy chuỗi từ một nguồn không tin cậy và đưa vào **văn bản của XPath expression** được parser đánh giá.

Tương tự SQL injection, câu hỏi cốt lõi là: **giá trị người dùng có được coi là dữ liệu của một phép so sánh, hay được phép bổ sung cú pháp điều kiện và đường dẫn?**

## 2. XPath predicate injection xảy ra như thế nào?

Giả sử API tìm tài khoản đang hoạt động theo username bằng cách nối chuỗi:

```python
# KHÔNG AN TOÀN: input nằm giữa dấu nháy trong XPath text.
username = request_json["username"]
expression = (
    "/directory/account[username='" + username +
    "' and enabled='true']"
)
accounts = root.xpath(expression)
```

Request bình thường truyền `alice`, kết quả là XPath dự định:

```xpath
/directory/account[username='alice' and enabled='true']
```

Nhưng nếu input là:

```text
' or '1'='1
```

thì chuỗi được tạo thành:

```xpath
/directory/account[username='' or '1'='1' and enabled='true']
```

Trong XPath, `'1'='1'` là so sánh đúng. Vì `and` có độ ưu tiên cao hơn `or`, phần sau `or` có thể làm predicate trở thành đúng cho nhiều tài khoản đang hoạt động, thay vì chỉ tài khoản có username được yêu cầu. Với XML mẫu, truy vấn có thể chọn cả `alice` và `bob` mặc dù người gửi không nhập đúng username nào.

Đây là một minh họa **thay đổi cấu trúc điều kiện của XPath**. Hiệu quả của input cụ thể phụ thuộc chuỗi XPath gốc, phiên bản XPath, kiểu dữ liệu, XML và thư viện thực thi; không phải một payload dùng được cho mọi truy vấn.

**Lưu ý quan trọng:** Việc search trả thêm node không đồng nghĩa tự động đăng nhập hoặc vượt qua mật khẩu. Tác động thật sự tùy ứng dụng: một trang search có thể rò dữ liệu; một luồng authorization dùng `len(results)>0` có thể cho phép sai; một chức năng đăng nhập lấy node đầu tiên và coi đó là principal có thể gây chiếm quyền. Kiểm thử phải xác minh **hành vi nghiệp vụ cuối cùng**, không chỉ thấy XPath thay đổi.

## 3. Predicate là điểm nguy hiểm vì nó điều khiển tập kết quả

XPath predicate có thể chứa nhiều cấu trúc ngoài phép so sánh đơn giản:

```xpath
/directory/account[username='alice']
/directory/account[@id='a-101']
/directory/account[enabled='true' and tenant='tenant-a']
/directory/account[1]
/directory/account[contains(username, 'ali')]
```

Các ví dụ trên thể hiện những khả năng khác nhau:

- **Equality predicate**: khớp username, ID, tenant.
- **Boolean predicate**: nối điều kiện bằng `and`/`or`, áp dụng `not(...)`.
- **Positional predicate**: chọn theo vị trí; `[1]` không giống một thuộc tính có giá trị 1.
- **Function predicate**: `contains`, `starts-with`, `string-length` hoặc các hàm khác tùy phiên bản XPath.
- **Path expression**: truy vấn quan hệ cha/con, thuộc tính, trục `ancestor::`, `descendant::` và toán tử union `|` ở XPath 1.0.

Nếu người gọi điều khiển phần text của predicate, họ có thể ảnh hưởng **phép lọc** thay vì chỉ một **giá trị lọc**. Ứng dụng không được cho client gửi một XPath expression hoàn chỉnh nếu tính năng chỉ cần “tìm tài khoản theo tên”.

```mermaid
flowchart TD
    A["HTTP username không tin cậy"] --> B{"Cách đưa vào XPath?"}
    B --> C["Nối vào expression text"]
    C --> D["Parser diễn giải input là cú pháp"]
    D --> E["Nguy cơ: predicate/đường dẫn bị thay đổi"]
    B --> F["Variable binding đúng API"]
    F --> G["Expression cố định + giá trị độc lập"]
    G --> H["Input chỉ tham gia so sánh dữ liệu"]
```

### Tại sao lọc ký tự không phải giải pháp nền tảng?

Một số code cố chặn `'`, `"`, `[`, `]`, `|`, `@` hoặc chuỗi `or`. Cách này dễ bỏ sót biểu diễn dữ liệu, cách chuyển kiểu, cú pháp XPath 1.0/2.0 và những chuỗi hợp lệ có dấu nháy như tên `O'Brien`.

Kiểm tra định dạng username vẫn có giá trị nghiệp vụ; nhưng nguyên tắc chống injection là **không dựng một chương trình XPath bằng cách chèn dữ liệu vào text của chương trình**.

## 4. Phân tích ranh giới XPath syntax / value

Một kiến trúc nên phân rõ hai phần:

| Loại nội dung | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Expression template | `/directory/account[username=$name]` | Do code đáng tin định nghĩa |
| Tên element/attribute | `account`, `username`, `@id` | Không bind như literal; chọn bằng allowlist |
| Operator/hàm | `=`, `and`, `contains` | Chọn cấu trúc từ code, không nhận raw text |
| Username, ID, email | `alice`, `a-101` | **Variable binding** theo API của XPath engine |
| Tenant có quyền | `tenant-a` | Lấy từ authorization hoặc kiểm tra membership trước khi bind |
| Path tới file XML | Đường dẫn file cấu hình | Tài nguyên do server kiểm soát, kiểm tra quyền |
| Kết quả node-set | Các account khớp | Áp giới hạn số lượng, quyền và DTO dữ liệu đầu ra |

XPath variable thường có ký hiệu `$name`. Cần phân biệt:

```xpath
/directory/account[username=$name]
```

với:

```xpath
/directory/account[username='$name']
```

Biểu thức thứ hai so sánh username với **literal chứa dấu đô la và chữ name**, không phải tham chiếu tới biến. Một chương trình phải dùng **cơ chế binding thật sự của engine**, không tự `replace("$name", input)`.

### Chuyển kiểu và biểu thức boolean

XPath 1.0 có quy tắc chuyển kiểu giữa string, number, boolean và node-set. Ví dụ, `boolean(node-set)` là đúng khi node-set không rỗng; so sánh node-set với string được đánh giá theo quy tắc riêng. XPath 2.0/3.x dùng các khái niệm như sequence, atomization và *effective boolean value*, không hoàn toàn giống XPath 1.0.

Vì vậy, test phải xác nhận **kết quả expression trong engine đang dùng**, không suy luận máy móc từ SQL hay ngôn ngữ lập trình chủ. Đặc biệt tránh logic như “chỉ cần kết quả XPath truthy là được đăng nhập” nếu code chưa xác minh đúng identity và quyền.

## 5. Python lxml: dùng XPath variables thay vì nối chuỗi

Với `lxml.etree`, có thể truyền biến vào expression theo tham số keyword khi gọi `.xpath()`:

```python
from lxml import etree

def find_account(root, username: str):
    if not isinstance(username, str) or not (1 <= len(username) <= 128):
        raise ValueError("username không hợp lệ")

    nodes = root.xpath(
        "/directory/account[username=$login and enabled='true']",
        login=username,
    )
    if len(nodes) != 1:
        # Nếu nghiệp vụ yêu cầu một tài khoản duy nhất, fail closed.
        return None
    return nodes[0]
```

Trong code trên:

1. Cấu trúc XPath được khai báo **cố định** trong source.
2. `$login` đại diện cho giá trị, được engine nhận riêng qua `login=username`.
3. Chuỗi `' or '1'='1` đi vào biến **như một giá trị string**, không đóng dấu nháy và thêm nhánh `or`.
4. `len(nodes) != 1` ngăn việc vô tình lấy node đầu tiên khi kết quả có nhiều tài khoản; quy tắc duy nhất cần phù hợp dữ liệu thật.

Có thể biên dịch biểu thức để dùng lại:

```python
from lxml import etree

FIND_ACCOUNT = etree.XPath(
    "/directory/account[username=$login and enabled='true']"
)

def lookup_account(root, username: str):
    matches = FIND_ACCOUNT(root, login=username)
    return matches[0] if len(matches) == 1 else None
```

Nếu input dài hoặc chứa loại dữ liệu không hợp lệ, kiểm tra trước khi gọi XPath. Dữ liệu sau khi lấy về cần ánh xạ sang DTO/đối tượng nghiệp vụ, tránh tự động công bố toàn bộ XML subtree ra client.

### Tìm trong phạm vi tenant

Ví dụ bổ sung ràng buộc tenant:

```python
FIND_SCOPED_ACCOUNT = etree.XPath(
    "/directory/account[username=$login and tenant=$tenant "
    "and enabled='true']"
)

def find_scoped_account(root, username, authorized_tenant):
    return FIND_SCOPED_ACCOUNT(
        root, login=username, tenant=authorized_tenant
    )
```

Giá trị `authorized_tenant` **không được lấy trực tiếp từ header tự khai**. Một user có thể gửi tenant ID hợp lệ của người khác; biến XPath giữ expression an toàn về cú pháp nhưng không chứng minh user được xem tenant đó.

## 6. Java JAXP: XPathVariableResolver và XPathExpression

Java JAXP có giao diện `javax.xml.xpath.XPath`, `XPathFactory` và `XPathVariableResolver` cho XPath 1.0. Một ví dụ khi `Document document` đã được tạo từ XML an toàn:

```java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import javax.xml.xpath.XPathVariableResolver;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class AccountLookup {
    public static NodeList findByUsername(Document document, String username)
            throws Exception {
        if (username == null || username.isBlank() || username.length() > 128) {
            throw new IllegalArgumentException("username không hợp lệ");
        }

        XPath xpath = XPathFactory.newInstance().newXPath();
        XPathVariableResolver resolver = name -> {
            if ("login".equals(name.getLocalPart())
                    && (name.getNamespaceURI() == null
                        || name.getNamespaceURI().isEmpty())) {
                return username;
            }
            throw new IllegalArgumentException("Biến XPath không hỗ trợ");
        };
        xpath.setXPathVariableResolver(resolver);

        XPathExpression expr = xpath.compile(
            "/directory/account[username=$login and enabled='true']"
        );
        return (NodeList) expr.evaluate(document, XPathConstants.NODESET);
    }
}
```

Mỗi lời gọi tạo một `XPath` cùng resolver gắn với giá trị của request hiện tại, giúp tránh chia sẻ **mutable resolver/request context** giữa các luồng xử lý. Nếu ứng dụng cache `XPathExpression`, cần kiểm tra hợp đồng thread-safety và resolver của **XPath provider cụ thể**; không mặc định mọi đối tượng XPath/JAXP có thể dùng đồng thời qua nhiều request.

Điểm bảo mật không nằm ở `compile()` riêng lẻ. Code kiểu sau vẫn có thể lỗi:

```java
// KHÔNG AN TOÀN: ghép username thành XPath trước khi compile.
String expression = "/directory/account[username='" + username + "']";
XPathExpression compiled = xpath.compile(expression);
```

Việc biên dịch **câu truy vấn đã nhiễm input** không sửa được đường đi dữ liệu. Cần giữ expression cố định và cung cấp giá trị qua resolver.

### Lưu ý về phiên bản XPath

JAXP `XPathFactory` phổ biến cung cấp XPath 1.0; `lxml` cũng dựa trên XPath 1.0 của libxml2 và một số extension. XPath 2.0/3.x và XQuery có biến, kiểu dữ liệu và tập hàm phong phú hơn nhưng cần engine tương ứng. Các ví dụ có `XPathVariableResolver` hoặc keyword variables ở trên không phải cú pháp API dùng chung cho mọi XQuery processor.

## 7. Khi expression có phần cấu trúc động

Trong một số nghiệp vụ, người dùng được chọn trường tìm kiếm: username, email hoặc ID. Developer có thể muốn dùng:

```python
# KHÔNG AN TOÀN: field là một mảnh XPath syntax.
expr = "/directory/account[" + field + "=$value]"
result = root.xpath(expr, value=search_value)
```

Dù `search_value` đã bind, `field` vẫn là **tên phần tử/cú pháp** do client kiểm soát.

Một cách an toàn là ánh xạ từ lựa chọn nghiệp vụ sang **các biểu thức cố định**:

```python
from lxml import etree

SEARCH_EXPRESSIONS = {
    "username": etree.XPath("/directory/account[username=$value]"),
    "id": etree.XPath("/directory/account[@id=$value]"),
}

def search_accounts(root, field_key: str, value: str):
    query = SEARCH_EXPRESSIONS.get(field_key)
    if query is None:
        raise ValueError("Trường tìm kiếm không được hỗ trợ")
    return query(root, value=value)
```

Trong ví dụ này:

- `field_key` chỉ được dùng để **chọn một trong các compiled expressions do code định nghĩa**.
- `value` vẫn được bind như dữ liệu.
- Không cho client trực tiếp thay tên phần tử, XPath axis, predicate hoặc phần `/`, `..`, `|`.
- Nếu thực sự hỗ trợ DSL tìm kiếm, phải định nghĩa grammar hạn chế, phân tích thành AST có kiểm soát và sinh expression từ cấu trúc cho phép; không nhận XPath raw.

### Predicate có thể chứa lựa chọn nghiệp vụ hợp lệ

Một bộ lọc trạng thái có thể cần logic tùy chọn:

```python
ACTIVE = etree.XPath(
    "/directory/account[tenant=$tenant and enabled='true']"
)
ALL_IN_TENANT = etree.XPath(
    "/directory/account[tenant=$tenant]"
)

def list_accounts(root, authorized_tenant, include_disabled: bool):
    query = ALL_IN_TENANT if include_disabled else ACTIVE
    return query(root, tenant=authorized_tenant)
```

Điều kiện `include_disabled` phải được xác minh **kiểu boolean và quyền xem tài khoản vô hiệu hóa**. Lựa chọn một expression cố định có thể an toàn khỏi injection nhưng vẫn sai authorization nếu mọi user được bật cờ xem dữ liệu nhạy cảm.

## 8. Biến và string literal trong XPath 1.0

Một số ứng dụng cũ không có API variable binding thuận tiện và tìm cách tự tạo XPath literal. Đây là phương án kém ưu tiên hơn, vì việc xử lý dấu nháy trong XPath khác SQL và khác HTML.

XPath 1.0 cho phép string literal đặt trong dấu nháy đơn hoặc nháy kép:

```xpath
/directory/account[username='alice']
/directory/account[username="alice"]
```

Nếu dữ liệu có cả hai loại nháy, cách đơn giản “đổi nháy đơn thành nháy kép” cũng không đủ. Có thể phải xây biểu thức bằng `concat(...)` hoặc API string-literal builder được kiểm chứng cho **đúng phiên bản XPath**.

Tuy nhiên, câu trả lời ưu tiên vẫn là **variable binding**. Không viết một hàm `escapeXPath()` rồi áp dụng cho mọi chỗ: bộ escape giá trị không cho phép thay tên node, toán tử, axis, đường dẫn hoặc một biểu thức XPath tự do.

Đồng thời, không dùng:

```python
# KHÔNG PHẢI BINDING: replace thủ công biến bằng chuỗi request.
expr = "/directory/account[username=$login]"
expr = expr.replace("$login", "'" + username + "'")
```

Ở đây dữ liệu lại được đưa vào source expression trước khi engine parse. Kỹ thuật thay thế chuỗi thủ công không có tính chất bảo mật của variable binding.

## 9. Namespace, XPath version và tính nhất quán ngữ nghĩa

XML có thể sử dụng namespace:

```xml
<d:directory xmlns:d="urn:example:directory">
  <d:account id="a-101">
    <d:username>alice</d:username>
  </d:account>
</d:directory>
```

XPath `/directory/account` sẽ **không** tự động khớp node trong namespace `urn:example:directory`. Cần khai báo prefix/namespace bằng API engine, ví dụ trong `lxml`:

```python
ns = {"d": "urn:example:directory"}
result = root.xpath(
    "/d:directory/d:account[d:username=$login]",
    namespaces=ns,
    login=username,
)
```

**Namespace prefix và URI trong expression nên do server kiểm soát**, không trao một phần XPath path hoặc namespace mapping đặc quyền để client tự tạo nếu nghiệp vụ không cho phép.

Ngoài ra, cần kiểm tra:

- XPath 1.0 và XPath 2.0/3.x có thể khác nhau về quy tắc so sánh, hàm, sequence và lỗi chuyển kiểu.
- Unicode normalization và quy tắc chữ hoa/thường của ứng dụng phải nhất quán với dữ liệu XML; không tự coi `Alice` và `alice` tương đương nếu chưa có chính sách.
- Input sau URL decoding hoặc JSON parsing vẫn là dữ liệu chưa tin cậy; đừng kiểm tra biểu diễn này rồi lại đánh giá một biểu diễn khác.
- XML attribute và element text có thể cần cách truy vấn khác nhau. Không cho client quyết định raw predicate chỉ để “linh hoạt tìm kiếm”.
- Nếu dữ liệu XML được sửa sau khi xác thực, cần tính đến phiên bản, cache và nguồn tin cậy trước khi cấp quyền dựa vào các thuộc tính trong XML.

## 10. XPath injection khác với XXE: bảo vệ cả parser lẫn query

Khi XML do người dùng cung cấp được parse trước khi chạy XPath, còn một nhóm rủi ro khác là **XML External Entity (XXE)** và lạm dụng tài nguyên parser. Hai vấn đề có liên hệ qua pipeline XML nhưng khác cơ chế:

| Rủi ro | Nguồn và điểm gây lỗi | Phòng vệ |
| --- | --- | --- |
| XPath predicate injection | Input bị ghép vào **XPath expression text** | Variable binding; expression template cố định |
| XXE | XML parser xử lý external entity/DTD không tin cậy | Tắt external entity/DTD theo chính sách, network/file restrictions |
| XML resource exhaustion | XML cực lớn, đệ quy sâu hoặc entity expansion | Kích thước, độ sâu, timeout và cấu hình parser |
| XQuery code injection | Input bị ghép thành **XQuery source** | External variables/binding, giới hạn truy vấn, sandbox nếu cần |
| Authorization bypass | Query chọn node ngoài quyền người dùng | Principal/tenant policy và object scoping |
| XSS khi render kết quả | XML text được đặt vào HTML/DOM không đúng cách | Output encoding theo context, DOM `textContent` |

Ví dụ parser `lxml` có cấu hình chặt hơn khi xử lý XML không tin cậy:

```python
from lxml import etree

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
)

root = etree.fromstring(validated_xml_bytes, parser=parser)
```

Đây là cấu hình phòng thủ cơ bản, **không phải giải pháp đầy đủ cho mọi XML nguy hiểm**. Ứng dụng thật cần giới hạn số byte, độ sâu và CPU/RAM, chính sách từ chối DTD nếu không cần, tránh resolver tùy ý và kiểm tra hành vi parser theo phiên bản dùng. Nếu sản phẩm không cần DTD, chủ động từ chối tài liệu có DOCTYPE thay vì chỉ kỳ vọng tùy chọn parser tự loại bỏ mọi rủi ro.

Trong Java JAXP, nên cấu hình parser phù hợp để cấm DOCTYPE hoặc external entity, hạn chế external DTD/schema, tắt XInclude và fail closed nếu provider không hỗ trợ thiết lập bảo vệ cần thiết. **Không coi `XPathVariableResolver` là biện pháp phòng XXE**: dữ liệu XML có thể đã bị parser xử lý nguy hiểm trước khi đến bước XPath.

## 11. XQuery liên quan thế nào đến predicate injection?

XPath thường được dùng để chọn và so sánh node. **XQuery** là ngôn ngữ truy vấn và biến đổi XML phong phú hơn, thường có cú pháp `for`, `let`, `where`, `return` và có thể chứa các XPath expression.

Ví dụ XQuery có biểu thức lọc:

```xquery
for $a in /directory/account
where $a/enabled = "true"
return $a/username
```

Nếu ứng dụng nối `username` vào source của `where`, nó cũng có thể gây **query injection**. Đối với engine XQuery hỗ trợ **external variables**, ưu tiên khai báo biến và bind giá trị qua API của processor, thay vì nối chuỗi:

```xquery
declare variable $requestedUser external;

for $a in /directory/account
where $a/username = $requestedUser
return $a
```

Đoạn XQuery ở trên chỉ minh họa **cú pháp external variable**; cách bind `requestedUser` qua API Java/.NET/Python tùy XQuery engine (ví dụ Saxon, BaseX hoặc hệ quản trị XML). Không mặc định các API JAXP XPath 1.0 có thể chạy đoạn XQuery này.

Nếu XQuery có khả năng đọc file, truy cập collection, gọi extension hoặc cập nhật dữ liệu, cần thêm **giới hạn quyền và môi trường thực thi**. Binding bảo vệ value khỏi thay đổi cú pháp, nhưng không giới hạn các lệnh có sẵn trong một XQuery template vốn đã có đặc quyền.

## 12. Authentication và authorization: predicate đúng chưa đủ

Một trường hợp lỗi bảo mật thường gặp là ứng dụng coi kết quả XPath search như sự xác thực:

```python
# SAI về authentication nếu chỉ cần tìm thấy một node để đăng nhập.
nodes = root.xpath(expression_built_from_username)
if nodes:
    session["user"] = nodes[0].get("id")
```

Ngay cả khi `expression_built_from_username` đã được sửa sang variable binding, việc “tìm thấy account” **không xác minh password, MFA hay cơ chế đăng nhập phù hợp**. Bài toán authentication phải được giải quyết bởi một cơ chế kiểm chứng thông tin đăng nhập đáng tin cậy; XPath chỉ có thể hỗ trợ lookup.

Tương tự, query:

```xpath
/directory/account[@id=$accountId]
```

có thể an toàn trước injection nhưng vẫn trả account của tenant khác nếu caller biết `accountId` và service không kiểm tra quyền.

Luồng cần có các bước rõ ràng:

1. Lấy **principal** từ session hoặc token đã xác minh; không tin username/role/tenant do client tự khai.
2. Kiểm tra người gọi có quyền truy cập tenant và chức năng đang yêu cầu.
3. Bind cả giá trị tìm kiếm và tenant đã được **authorization** phê duyệt vào expression.
4. Chỉ công bố những thuộc tính/XML subtree mà caller được xem.
5. Với hành động thay đổi trạng thái, kiểm tra thêm quyền ghi, trạng thái hiện tại và tính đồng thời; XPath lookup không phải giấy phép sửa.

Không dùng tên hàm `safeXPathQuery` hoặc một boolean `authorized=true` từ request làm bằng chứng quyền. Phải kiểm tra nguồn và phạm vi của các biến thực tế.

## 13. Second-order injection và những sink XML lân cận

Trong ứng dụng thực tế, chuỗi không tin cậy có thể được lưu hợp lệ vào XML hoặc database trước khi xuất hiện ở XPath:

```text
Bước 1: HTTP nhận savedFilterValue và lưu vào database bằng API an toàn.
Bước 2: Background job đọc savedFilterValue.
Bước 3: Job nối savedFilterValue vào XPath predicate text rồi evaluate.
=> XPath injection xuất hiện ở lần sử dụng thứ hai.
```

Vì vậy, việc dữ liệu đến từ **database, XML, log, cache hoặc API nội bộ** không biến nó thành cú pháp XPath đáng tin. Phải giữ expression/variable boundary ở **mọi lần sử dụng**, không chỉ lúc lưu.

Các sink khác cũng cần phân biệt:

- Nếu giá trị XML được chèn vào **HTML** để hiển thị, bảo vệ bằng output encoding/DOM text; XPath binding không ngăn XSS.
- Nếu XPath chọn tên file hay URL cần tải, phải kiểm tra quyền tài nguyên, path traversal, redirect/SSRF; không để XML quyết định địa chỉ có quyền tùy ý.
- Nếu ứng dụng cho người dùng sửa XML chứa quyền `role`, không được tin rằng một truy vấn XPath đúng cú pháp làm dữ liệu `role` trở nên đáng tin.
- Nếu một engine hỗ trợ XPath extension functions hoặc XQuery external modules, các chức năng đặc quyền phải được giới hạn riêng.

## 14. Checklist review XPath predicate injection

| Câu hỏi kiểm toán | Điều cần chứng minh |
| --- | --- |
| Input nào đi vào XPath? | Tìm từ HTTP, file, dữ liệu đã lưu, job hoặc tích hợp |
| Expression có được tạo từ nối chuỗi không? | Không ghép input vào literal/predicate/path |
| Engine hỗ trợ variable binding như thế nào? | Dùng đúng API lxml/JAXP/XQuery processor |
| Có tự thay chuỗi placeholder không? | Không dùng `replace()`/format/f-string thay binding |
| Có tên node, axis, operator hoặc function động? | Chọn từ allowlist/các expression cố định |
| Có cần lọc tenant/owner không? | Scope từ ngữ cảnh authorization đáng tin |
| Có dùng `count>0` làm bằng chứng login? | Authentication thật, không chỉ search match |
| Có chọn `results[0]` không? | Xử lý trùng, rỗng và bất thường; không gán identity sai |
| XML có thể do client cung cấp không? | Parser chống XXE, size/depth/resource controls |
| Namespace và XPath version đã được xác định chưa? | Test đúng engine và namespace mapping |
| Dữ liệu được hiển thị hoặc dùng làm file/URL không? | Chống XSS, traversal, SSRF theo sink tiếp theo |
| Test có fixture nhiều tenant và nhiều node không? | Kiểm tra tập kết quả và quyền, không chỉ status HTTP |

Một số dấu hiệu nên tìm trong code review là `root.xpath(f"...{input}...")`, `xpath.compile("..." + value)`, `XPath.evaluate(dynamicExpression)`, `XPathFactory` cùng string concatenation, và các engine XQuery nhận query text tự tạo. Không phải mọi nối chuỗi đều sai, nhưng **nếu chuỗi đó trở thành XPath source**, cần xác minh nguồn và điểm đặt dữ liệu.

## 15. Bộ kiểm thử an toàn và chính xác của predicate

Tạo XML test với ít nhất hai principal và hai tenant, trong đó có cả account không hoạt động. Chỉ kiểm thử trên dữ liệu giả và môi trường được phép.

| Tình huống | Input hoặc thao tác | Kỳ vọng |
| --- | --- | --- |
| Username bình thường | `alice` | Chỉ chọn đúng account Alice |
| Dấu nháy đơn hợp lệ | `O'Brien` | Không lỗi cú pháp, được so sánh như string |
| Dấu nháy kép | `a"b` | Không phá cấu trúc expression |
| Predicate OR giả | `' or '1'='1` | Không thay đổi cấu trúc điều kiện |
| Ký tự XPath | `[`, `]`, `(`, `)`, `|` | Là dữ liệu bind, hoặc validation từ chối theo contract |
| Ký tự path | `../`, `@`, `//` | Không đổi đường dẫn tới node khác |
| Username là object | JSON object/array thay string | Bị từ chối tại runtime validation |
| Giá trị rỗng/không có | `""`, `null` | Hành vi theo hợp đồng; không chọn tất cả account |
| Cùng username nhiều node | Hai entry trùng username | Không tự lấy node đầu rồi gán sai identity |
| Tài khoản disabled | `charlie` trong dữ liệu mẫu | Không hiển thị nếu chức năng chỉ cho active |
| Tenant khác | Principal A tìm account B | Không trả tài khoản B dù input đúng kiểu |
| Trường tìm kiếm tùy ý | `field=role` khi chỉ cho username/id | Bị từ chối ngoài allowlist |
| Filter có lựa chọn logic | Cờ `includeDisabled` sai quyền | Không mở quyền xem account bị khóa |
| Namespace | XML có namespace và prefix khác | Query dùng mapping đúng, không fallback lỏng lẻo |
| XML có DTD/entity | Tài liệu thử nghiệm chứa DOCTYPE | Parser từ chối hoặc vô hiệu hóa theo chính sách |
| XML khổng lồ | Tài liệu vượt size/depth | Bị giới hạn tài nguyên |
| Kết quả tới HTML | Username chứa markup | Render bằng encoding/DOM text, không XSS |
| Dữ liệu filter đã lưu | Job nền đọc chuỗi có ký tự XPath | Vẫn dùng variable binding, không second-order injection |

### Kiểm chứng biểu thức và bound values

Ví dụ kiểm thử ở cấp repository có thể xác minh:

```text
XPath expression cố định:
  /directory/account[username=$login and tenant=$tenant]

Bound variables:
  login  = "' or '1'='1"
  tenant = "tenant-a" (đã xác minh quyền)
```

Điều quan trọng là string đầu tiên không thay đổi giữa các request; chỉ giá trị của `login` thay đổi. Sau đó xác minh **tập node trả về** và thuộc tính chỉ nằm trong phạm vi được phép. Không chỉ kiểm tra HTTP `200` hoặc `400`; một lỗi predicate có thể trả nhiều node nhưng vẫn có status `200`.

## 16. Bài tập tình huống: tra cứu người dùng của một tổ chức

Một API nhận `tenantId`, `username`, `field` từ request và thực hiện:

```python
# KHÔNG AN TOÀN: chuỗi XPath do client ảnh hưởng.
tenant = request_json["tenantId"]
field = request_json["field"]
username = request_json["username"]

expr = (
    "/directory/account[tenant='" + tenant +
    "' and " + field + "='" + username + "']"
)
matches = root.xpath(expr)
return [serialize_account(x) for x in matches]
```

Giả sử người dùng đăng nhập ở tenant A, nhưng có thể tự gửi `tenantId=tenant-b`. XML chứa role và những thuộc tính nhạy cảm của người dùng.

**Yêu cầu:** xác định các ranh giới bị phá vỡ, viết lại truy vấn theo nguyên tắc an toàn và đề xuất tối thiểu năm ca kiểm thử.

**Gợi ý lời giải:**

1. `tenantId` và `username` đang được ghép vào **XPath literal**: phải chuyển sang **variable binding**.
2. `field` đang được ghép thành **tên element/cú pháp XPath**: không thể giải quyết bằng một biến value; dùng allowlist `username|id` để chọn hai compiled expressions do server khai báo.
3. Không nhận `tenantId` từ client làm bằng chứng quyền. Server phải kiểm tra principal có membership/role cho tenant đó rồi lấy `authorizedTenantId`.
4. Trả về DTO rõ ràng như ID, tên hiển thị; không serialize toàn bộ node nếu chứa role, secret hoặc thuộc tính chỉ dành cho admin.
5. Xác định số kết quả tối đa, paging và điều kiện account active theo yêu cầu; tránh trả toàn bộ danh sách nếu không có giới hạn.
6. Nếu XML có thể được import từ bên ngoài, parser phải chống XXE và resource exhaustion trước khi chạy XPath.
7. Test input có dấu nháy/`or`, field ngoài allowlist, tenant khác, username trùng, disabled account, XML có namespace/DTD và kết quả render ra HTML.

Phác thảo code cải tiến bằng `lxml`:

```python
from lxml import etree

QUERIES = {
    "username": etree.XPath(
        "/directory/account[tenant=$tenant "
        "and username=$value and enabled='true']"
    ),
    "id": etree.XPath(
        "/directory/account[tenant=$tenant "
        "and @id=$value and enabled='true']"
    ),
}

def search_directory(root, principal, requested_tenant, field, value):
    # require_access() phải kiểm tra membership và quyền thật.
    tenant = tenant_policy.require_access(
        principal, requested_tenant, "directory.read"
    )
    if not isinstance(value, str) or not (1 <= len(value) <= 128):
        raise ValueError("Giá trị tìm kiếm không hợp lệ")
    query = QUERIES.get(field)
    if query is None:
        raise ValueError("Trường tìm kiếm không hợp lệ")

    matches = query(root, tenant=tenant, value=value)
    return [to_allowed_dto(node) for node in matches[:50]]
```

Đoạn này là **pseudocode tích hợp**: `tenant_policy`, `to_allowed_dto` và bộ giới hạn hiệu năng chưa được định nghĩa. Việc dùng `matches[:50]` chỉ giới hạn số node **trả về**, không bảo đảm XPath engine không đã đánh giá hoặc materialize toàn bộ kết quả. Với tập XML lớn, nên thiết kế giới hạn kích thước/tổ chức dữ liệu và chiến lược truy vấn phù hợp thay vì coi cắt list là phương án chống DoS.

## Ghi nhớ

**XPath predicate injection là lỗi để dữ liệu thay đổi điều kiện hoặc đường dẫn XPath được thực thi.** Không tạo biểu thức bằng cách nối `username`, `tenant` hoặc input khác giữa dấu nháy; hãy giữ XPath template cố định và bind giá trị qua API của engine. Tên node, toán tử và lựa chọn truy vấn phải được giới hạn bằng allowlist, không coi chúng là string value. Đồng thời, an toàn cú pháp XPath **không thay** xác thực, phân quyền theo đối tượng/tenant, bảo vệ XML parser trước XXE, hạn chế tài nguyên và output encoding. Kiểm thử cả dữ liệu đặc biệt lẫn hành vi thực tế để bảo vệ ranh giới từ **XML → XPath predicate → kết quả → hành động nghiệp vụ**.
