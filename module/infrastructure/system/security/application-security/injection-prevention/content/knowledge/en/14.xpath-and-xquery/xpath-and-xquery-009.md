# XPath error response: xử lý lỗi an toàn khi tìm kiếm XML bằng XPath và XQuery

> **Chương:** XPath và XQuery  
> **Bài học:** XPath error response  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — học về injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi. Phạm vi gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **lỗi cú pháp/biên dịch XPath**, **lỗi đánh giá biểu thức**, **kết quả không khớp** và **lỗi phân quyền**.
2. Giải thích vì sao thông báo XPath/XQuery quá chi tiết có thể giúp suy luận **cấu trúc truy vấn, tài liệu XML, namespace hoặc hành vi hệ thống**.
3. Nhận biết **error-based XPath injection** và phân biệt lỗi ứng dụng thông thường với bằng chứng thực sự của injection.
4. Thiết kế API trả lỗi **ổn định, tối thiểu, không lộ truy vấn và dữ liệu**, nhưng vẫn đủ thông tin cho vận hành nội bộ.
5. Dùng **biến XPath/XQuery có binding** hoặc API truy vấn có cấu trúc thay vì ghép text người dùng vào biểu thức.
6. Xây dựng test bao gồm input đặc biệt, lỗi parser, lỗi runtime, tình huống không có kết quả, timeout, phân quyền và giới hạn tài nguyên.

## 1. XPath error response là gì?

**XPath** là ngôn ngữ chọn và đánh giá các node/giá trị trong cấu trúc XML. **XQuery** là ngôn ngữ truy vấn và chuyển đổi dữ liệu XML rộng hơn, thường dùng XPath expressions trong cú pháp của nó. Những ngôn ngữ này được xử lý bởi parser và evaluator theo phiên bản/capability của từng thư viện.

Ví dụ một biểu thức XPath tìm user có username là `alice`:

```xpath
/directory/user[username = 'alice']
```

Khi dùng biểu thức trong chương trình, có thể xảy ra nhiều kết quả:

- **Thành công, có kết quả:** XPath hợp lệ và tìm được node.
- **Thành công, không có kết quả:** XPath hợp lệ nhưng không khớp node nào.
- **Lỗi cú pháp hoặc phân giải namespace:** biểu thức không hợp lệ theo grammar/không gian tên.
- **Lỗi đánh giá:** sai kiểu, thiếu ngữ cảnh, lỗi gọi hàm, thao tác tài nguyên hoặc lỗi runtime tùy XPath/XQuery engine.
- **Lỗi ứng dụng/ủy quyền:** người dùng không được phép đọc tài liệu, vùng dữ liệu hoặc đối tượng được truy vấn.
- **Lỗi vận hành:** timeout, dữ liệu XML hỏng, dịch vụ tài liệu không khả dụng hoặc tài nguyên bị giới hạn.

**XPath error response** là cách tầng XML engine, tầng ứng dụng và tầng HTTP/API **biểu diễn, phân loại và trả về những tình huống đó**. Đây là chủ đề bảo mật vì một ngoại lệ từ parser/evaluator có thể chứa biểu thức truy vấn, đường dẫn XML, tên node, hàm, stack trace hoặc chi tiết implementation mà client không cần biết.

Không phải mọi lỗi XPath đều là injection. Nhưng nếu đầu vào điều khiển **cú pháp được engine parse**, thông tin lỗi có thể đóng vai trò **kênh phản hồi** giúp người có ý đồ xấu hiểu query và điều chỉnh input.

## 2. Từ nguồn dữ liệu đến phản hồi lỗi: ranh giới tin cậy

```text
HTTP input / file / DB / queue / external XML
                       |
                       v
               Controller / service
                       |
             +---------+----------+
             |                    |
             v                    v
       Ghép input vào       Query cố định +
       XPath/XQuery text    bind biến giá trị
             |                    |
             v                    v
          XPath parser         XPath parser
             |                    |
             +---------+----------+
                       |
                       v
              XPath/XQuery evaluator
                       |
          +------------+-------------+
          |            |             |
          v            v             v
      Có kết quả    Không khớp    Exception/error
          |            |             |
          +------------+-------------+
                       |
                       v
                 API response
          - Có lộ expression?
          - Có lộ stack trace?
          - Có tạo error oracle?
          - Có giữ kiểm tra quyền?
```

Ba ranh giới cần bảo vệ độc lập:

1. **Input → ngôn ngữ truy vấn:** dữ liệu không được trở thành XPath/XQuery code ngoài hợp đồng.
2. **Engine exception → response công khai:** thông báo cho client không được lộ thông tin nội bộ ngoài nhu cầu.
3. **Kết quả truy vấn → tài nguyên thuộc quyền:** việc truy vấn hợp lệ và có kết quả không tự chứng minh caller được quyền xem dữ liệu.

Che thông báo lỗi chỉ giải quyết một phần ranh giới thứ hai; **không sửa injection tại ranh giới thứ nhất**. Tương tự, bind biến XPath vẫn không thay thế phân quyền tại ranh giới thứ ba.

## 3. Cơ chế XPath injection dẫn đến lỗi và phản hồi bất thường

Xét API tra cứu user trong XML bằng Python và `lxml`:

```xml
<directory>
  <user>
    <username>alice</username>
    <role>reader</role>
  </user>
  <user>
    <username>bob</username>
    <role>editor</role>
  </user>
</directory>
```

Cách viết có nguy cơ:

```python
def find_user_unsafe(tree, username):
    expression = (
        "/directory/user[username = '" + username + "']"
    )
    return tree.xpath(expression)
```

Với input `alice`, expression tạo thành:

```xpath
/directory/user[username = 'alice']
```

Nhưng đây là **nối chuỗi trực tiếp**. Nếu input chứa dấu nháy hoặc cấu trúc XPath khác, query có thể:

- **Trở nên sai cú pháp** và ném exception.
- **Vẫn hợp lệ nhưng đổi ý nghĩa điều kiện**.
- **Đánh giá một biểu thức ngoài ý định** của tác giả API.

Ví dụ minh họa giới hạn trên dữ liệu học tập, nếu input được tạo thành:

```text
' or '1'='1
```

thì biểu thức sau phép nối có dạng:

```xpath
/directory/user[username = '' or '1'='1']
```

Điều kiện phía sau dấu `or` là đúng, nên trong XPath 1.0 evaluator thông thường predicate có thể chọn mọi `user` thay vì đúng người được yêu cầu. Đây là ví dụ **thay đổi ngữ nghĩa biểu thức**, không nhất thiết phải gây lỗi parser.

Ngược lại, một giá trị chỉ chứa dấu nháy không cân bằng có thể làm biểu thức lỗi. Nếu ứng dụng trả nguyên văn thông báo lỗi, caller có thêm thông tin về cách input đã được chèn vào query.

**Kết luận:** lỗi parser hoặc kết quả bất thường có thể là dấu hiệu của một sink dễ bị injection; **phòng vệ gốc** vẫn là không nối dữ liệu vào expression. Không thể chỉ dựa vào việc ứng dụng trả thông báo lỗi ít chi tiết để kết luận đã an toàn.

## 4. Error-based XPath injection là gì?

**Error-based XPath injection** mô tả việc lợi dụng **khác biệt thông báo lỗi hoặc phản hồi thất bại** để suy luận về cú pháp query, cấu trúc XML hoặc hành vi của evaluator. Nó tương tự cách đánh giá kênh lỗi trong SQL injection, nhưng grammar và capabilities khác.

Một phản hồi quá chi tiết có thể tiết lộ:

- **Biểu thức XPath/XQuery hoàn chỉnh** mà ứng dụng đã tạo.
- **Tên element/attribute**, prefix namespace, đường dẫn và tên collection/tài liệu.
- **Loại hàm hoặc phiên bản engine** không được hỗ trợ, từ đó hé lộ implementation.
- **Thông tin vị trí ký tự lỗi** và đoạn token mà parser đang đọc.
- **Stack trace**, tên lớp/thư viện, đường dẫn file của application server.
- **Thông báo phân biệt dữ liệu hiện hữu và không hiện hữu**, nếu ứng dụng trả lỗi khác nhau theo kết quả.

Tuy nhiên, không phải engine nào cũng có hàm phát sinh lỗi chứa dữ liệu, và **một exception không tự động làm lộ nội dung XML**. Cần đánh giá **nội dung response thực tế**, đường dữ liệu và quyền truy cập.

### 4.1. Error oracle và boolean oracle khác nhau

Một *error oracle* là kênh quan sát cho biết query có rơi vào một lớp lỗi nhất định hay không. Nó có thể xuất hiện dù API không in nguyên thông báo parser, ví dụ:

- Query hợp lệ trả `200`, query lỗi cú pháp trả `500`.
- Hai loại lỗi khác nhau có mã, body hoặc độ dài phản hồi khác biệt.
- Một nhánh lỗi thực hiện redirect/logging khác nhau có thể tạo dấu hiệu quan sát được.

Một *boolean oracle* có thể chỉ dựa vào **có/không có kết quả**; một *timing oracle* dựa vào sự khác nhau về thời gian xử lý. **Ẩn stack trace không đồng nghĩa loại bỏ mọi kênh suy luận** nếu query construction vẫn cho dữ liệu đổi cú pháp hoặc điều kiện.

## 5. Phân loại lỗi để tránh xử lý nhầm

Một pipeline XML nên phân loại lỗi **ở đúng tầng** thay vì bắt tất cả exception và trả cùng một nội dung không kiểm soát.

| Tình huống | Ví dụ | Ý nghĩa | Xử lý khuyến nghị |
|---|---|---|---|
| **Input validation error** | Username ngoài độ dài, sai kiểu | Request không đúng hợp đồng | `400` với thông báo hợp đồng ngắn |
| **XPath syntax/static error** | Dấu ngoặc sai; namespace chưa khai báo trong biểu thức | Query/thiết lập không hợp lệ | Nếu query do server định nghĩa: lỗi nội bộ; không lộ expression |
| **XPath dynamic/evaluation error** | Lỗi kiểu hoặc lỗi ngữ cảnh khi đánh giá | Lỗi ở runtime evaluator | Log an toàn, xử lý như lỗi nội bộ |
| **XML parse error** | Tài liệu XML đầu vào không well-formed | Dữ liệu tài liệu không hợp lệ | Tách lỗi import/tài liệu, không trộn với injection |
| **No match** | XPath hợp lệ nhưng không có user | Kết quả nghiệp vụ bình thường | Empty result/`404`/`401` theo use case |
| **Authorization failure** | User không được đọc tài liệu/tenant | Không có quyền | `403` hoặc phản hồi không tiết lộ sự tồn tại |
| **Timeout/resource limit** | Truy vấn quá lâu, tài liệu quá lớn | Vấn đề tải hoặc giới hạn | Thất bại có kiểm soát, không retry vô hạn |
| **Engine/dependency failure** | XML DB không sẵn sàng | Lỗi vận hành | Phản hồi lỗi chung; correlation ID để điều tra |

Các mã HTTP trên là **gợi ý thiết kế**, không phải ánh xạ chuẩn của XPath. API cần hợp đồng nhất quán theo chức năng. Ví dụ ở màn hình đăng nhập, thường nên trả cùng một lỗi xác thực chung nếu không tìm thấy username hoặc mật khẩu sai, tránh tiết lộ sự tồn tại tài khoản.

Nếu biểu thức XPath là **hằng số do server kiểm soát**, một `XPathSyntaxError` phát sinh do chuỗi username có dấu nháy có thể cho thấy query đang bị dựng không đúng cách. Không nên coi đó là “input không hợp lệ, người dùng hãy bỏ dấu nháy” rồi giữ nguyên cơ chế nối chuỗi.

## 6. Lỗi tĩnh, lỗi động và phiên bản XPath/XQuery

Không nên cho rằng mọi XML engine hỗ trợ cùng một tập hàm và cú pháp.

- **XPath 1.0:** biểu thức node-set, string, number, boolean với các quy tắc chuyển kiểu riêng.
- **XPath 2.0/3.x:** có hệ kiểu và biểu thức mở rộng, tập hợp lỗi tĩnh/động phong phú hơn.
- **XQuery:** thêm binding biến, FLWOR, module và chức năng liên quan truy vấn XML; quyền truy cập collection/document tùy engine.
- **Processor riêng:** có extension functions, namespaces, collations, document lookup hoặc khả năng truy cập tài nguyên khác nhau.

Trong hệ sinh thái XPath/XQuery 2.0+, một số mã lỗi được chuẩn hóa, ví dụ:

| Ví dụ mã lỗi | Ý nghĩa thường gặp | Cần lưu ý |
|---|---|---|
| `XPST0003` | Lỗi cú pháp tĩnh | Không đồng nghĩa có injection; có thể do query code sai |
| `XPTY0004` | Lỗi kiểu trong ngữ cảnh đánh giá | Có thể do dữ liệu hoặc biểu thức không tương thích |
| `XPDY0002` | Dynamic context/giá trị ngữ cảnh chưa được cung cấp | Phụ thuộc expression và processor |
| Mã lỗi vendor-specific | Lỗi engine, function, truy cập tài liệu, timeout | Không nên lộ nguyên mã và diagnostic cho client mặc định |

Một số tên mã và thời điểm phát sinh có thể khác nhau giữa engine/phiên bản. **Không dùng mã lỗi làm cơ chế xác thực** hoặc giả định cùng mã lỗi chứng minh cùng nguyên nhân trên mọi thư viện.

Giá trị của phân loại là giúp **người vận hành debug** và **test xác nhận luồng lỗi** trong khi response công khai vẫn tối thiểu.

## 7. Mẫu phản hồi không an toàn: lộ biểu thức và đường dẫn

Một handler lỗi dạng sau dễ làm rò rỉ thông tin:

```python
try:
    nodes = tree.xpath(expression)
except Exception as exc:
    return {
        "error": str(exc),
        "xpath": expression,
        "xml_path": "/opt/app/private/users.xml",
        "internal_hint": "Check predicate near username"
    }, 500
```

Vấn đề:

1. `str(exc)` có thể chứa chi tiết parser hoặc engine.
2. `expression` tiết lộ query, cấu trúc XML, field và đôi khi literal chứa thông tin người dùng.
3. `xml_path` lộ vị trí file nội bộ.
4. Thông báo gợi ý vị trí predicate có thể làm dễ việc suy luận cách query được ghép.
5. `except Exception` không phân biệt lỗi lập trình, lỗi parser, lỗi IO và lỗi quyền.
6. Nếu client điều khiển `expression`, đưa nguyên chuỗi vào log/HTML response còn có thể tạo **log injection hoặc XSS ở sink tiếp theo**.

Đây là lỗi **information disclosure qua error response**. Ngay cả khi không có XPath injection, nó có thể làm lộ cấu trúc nội bộ không cần thiết.

## 8. Phản hồi API an toàn hơn: thông báo ổn định và mã tương quan

Ví dụ response chung cho lỗi XPath nội bộ:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json
Cache-Control: no-store

{
  "error": {
    "code": "INTERNAL_QUERY_ERROR",
    "message": "Không thể hoàn thành yêu cầu.",
    "requestId": "srv-opaque-8f31"
  }
}
```

`requestId` ở đây là ví dụ định danh **do server tạo** để người vận hành liên hệ log nội bộ; không dùng dữ liệu tự do từ client làm ID tin cậy hoặc nội dung log không escape.

Đối với **input sai hợp đồng**, có thể trả:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": {
    "code": "INVALID_SEARCH_INPUT",
    "message": "Giá trị tìm kiếm không đúng định dạng."
  }
}
```

Trong response công khai, tránh trả:

- Raw XPath/XQuery expression hoặc filter do server tạo.
- Tên file, đường dẫn filesystem, XPath library class hoặc stack trace.
- XML node, thuộc tính, document URI hoặc kết quả phân tích chứa dữ liệu nhạy cảm.
- Diagnostic chi tiết thể hiện predicate nào đúng/sai khi caller không có quyền biết.
- Nội dung mật khẩu/token, dữ liệu XML hoặc nguyên giá trị input nếu không cần.

**Nguyên tắc:** response thông báo điều gì đã xảy ra ở mức **hợp đồng API**, còn chi tiết engine nằm trong kênh vận hành có phân quyền.

## 9. Phòng vệ gốc: bind biến XPath thay vì ghép literal

Ẩn lỗi là cần thiết nhưng chưa đủ. Nếu API chỉ nhận username, giải pháp tốt nhất là **XPath expression cố định** và **bind username như một giá trị**.

### 9.1. Python lxml: biến XPath

```python
from lxml import etree

def find_user(tree: etree._ElementTree, username: str):
    if not isinstance(username, str):
        raise ValueError("Username must be a string")
    if not (1 <= len(username) <= 80):
        raise ValueError("Invalid username length")

    expression = "/directory/user[username = $wanted]"

    return tree.xpath(
        expression,
        wanted=username
    )
```

Trong `lxml`, biến `$wanted` được truyền qua keyword argument, không phải chèn vào source XPath bằng dấu nháy. Giá trị `"a'b"` hoặc `"a*b"` là **một string để so sánh**, không tạo thêm token trong expression.

Nếu cùng một XPath được sử dụng lặp lại, có thể **biên dịch expression cố định**:

```python
from lxml import etree

FIND_USER = etree.XPath("/directory/user[username = $wanted]")

def find_user_compiled(tree, username):
    if not isinstance(username, str) or not (1 <= len(username) <= 80):
        raise ValueError("Invalid username")
    return FIND_USER(tree, wanted=username)
```

Kiểm tra thread-safety/cách sử dụng compiled object và vòng đời tree theo tài liệu của engine đang dùng. Điểm bảo vệ là **source expression do ứng dụng định nghĩa**, còn `username` được bind tại nơi evaluator tiêu thụ.

### 9.2. Vì sao không tự quote bằng dấu nháy?

Một đoạn code như sau không có được thuộc tính an toàn của binding:

```python
expression = (
    "/directory/user[username = '" + username + "']"
)
```

XPath 1.0 không có cơ chế escape chuỗi literal giống mọi ngôn ngữ khác. Một số thư viện có hàm xây XPath literal an toàn (ví dụ dùng `concat(...)` khi nội dung chứa cả hai loại dấu nháy), nhưng rất dễ dùng sai ngữ cảnh.

**Ưu tiên variable binding** nếu engine hỗ trợ. Chỉ dùng literal builder được kiểm chứng nếu bắt buộc phải tạo expression động, và kiểm thử đúng phiên bản XPath/query processor; không thay thế bằng `replace("'", ...)` tự viết.

## 10. Java JAXP: XPathVariableResolver

Java JAXP cung cấp `XPathVariableResolver` để ánh xạ tên biến trong XPath sang giá trị do chương trình cung cấp. Đây không phải SQL prepared statement, nhưng đạt mục tiêu **không ghép dữ liệu người dùng vào source XPath**.

Ví dụ đơn giản, giả định `Document` đã được parse bằng XML parser cấu hình an toàn và đúng nguồn tài liệu:

```java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class DirectoryXPath {
    public static NodeList findUsers(
            Document document, String username) throws Exception {

        if (username == null || username.isEmpty() ||
            username.length() > 80) {
            throw new IllegalArgumentException("Invalid username");
        }

        XPath xpath = XPathFactory.newInstance().newXPath();
        QName expected = new QName("wanted");
        xpath.setXPathVariableResolver(name -> {
            if (!expected.equals(name)) {
                throw new IllegalArgumentException("Unknown XPath variable");
            }
            return username;
        });

        XPathExpression expr = xpath.compile(
            "/directory/user[username = $wanted]"
        );

        return (NodeList) expr.evaluate(
            document,
            XPathConstants.NODESET
        );
    }
}
```

Đặc điểm:

1. `expr` có cấu trúc cố định; `username` không được nối vào text.
2. Biến `$wanted` được resolver cung cấp như một **giá trị** tại lúc đánh giá.
3. Dữ liệu quá dài/null bị từ chối theo contract; dấu nháy trong username không phải lỗi cú pháp XPath.
4. Nếu XPath engine không hỗ trợ một tính năng/kiểu trả về, ứng dụng phải fail closed và log an toàn.
5. `XPath` và resolver không nên chia sẻ tùy tiện giữa request có username khác nhau; tránh state/race condition. Ví dụ tạo instance cục bộ cho mỗi lời gọi.
6. Code giả định XML `Document` là dữ liệu có quyền được tìm kiếm; việc parse XML và quyền trên tài liệu vẫn cần xử lý riêng.

Với JAXP, lỗi có thể được biểu diễn bằng `XPathExpressionException` hoặc exception liên quan provider. Không in `exception.getMessage()` nguyên văn vào HTTP response.

## 11. XQuery: external variables thay vì chèn chuỗi

Một XQuery engine hỗ trợ khai báo và **bind biến bên ngoài** có thể giữ query cố định:

```xquery
declare variable $wanted external;

for $u in /directory/user
where $u/username = $wanted
return $u
```

Ứng dụng truyền giá trị `wanted` bằng binding API của **processor cụ thể**. API này khác giữa Saxon, BaseX, eXist-db, XML database driver hoặc những engine khác; không có một lời gọi Java/Python duy nhất áp dụng cho tất cả.

Tránh xây query:

```text
"for $u in /directory/user where $u/username = '"
    + input +
"' return $u"
```

Bên cạnh binding, còn phải kiểm soát:

- Document/collection nào caller được quyền truy cập.
- URI resolver, extension function và khả năng truy cập file/network tùy engine.
- Namespace, module import, function được phép và execution limits.
- Nếu query sử dụng update extensions, đặc quyền sửa dữ liệu có được cấp đúng hay không.
- Trường hợp engine hỗ trợ dynamic evaluation từ string: **không nhận code/query string tùy ý từ client** khi sản phẩm chỉ cần một bộ lọc.

**Binding giá trị** giữ ranh giới cú pháp nhưng không tự động giới hạn quyền của engine hoặc dữ liệu được đưa vào context.

## 12. Nếu API cần biểu thức XPath động, dùng allowlist cấu trúc

Có sản phẩm cần cho người dùng chọn trường tìm kiếm, ví dụ `username` hoặc `department`. Không nhất thiết phải nhận **biểu thức XPath nguyên văn**.

Contract có thể là:

```json
{
  "field": "department",
  "value": "engineering"
}
```

Server map field sang một XPath expression **cố định**:

```python
from lxml import etree

ALLOWED_EXPRESSIONS = {
    "username": etree.XPath(
        "/directory/user[username = $wanted]"
    ),
    "department": etree.XPath(
        "/directory/user[department = $wanted]"
    ),
}

def search_users(tree, field, value):
    if type(field) is not str or field not in ALLOWED_EXPRESSIONS:
        raise ValueError("Unsupported search field")

    if not isinstance(value, str) or not (1 <= len(value) <= 80):
        raise ValueError("Invalid search value")

    return ALLOWED_EXPRESSIONS[field](tree, wanted=value)
```

Chỉ các expression do server định nghĩa mới được thực thi. Field không được phép (ví dụ `passwordHash`, `internalNote`) không trở thành cú pháp XPath dù tên XML element ấy tồn tại.

Nếu cần điều kiện phức tạp hơn, xây **DSL/AST có giới hạn** về field, operator, AND/OR, số node và độ sâu; sau đó ánh xạ sang query builder hoặc expression template có bind value. Không đưa trực tiếp `req.body.xpath` hoặc `queryExpression` từ client vào evaluator chỉ vì một XML parser “đã parse thành công”.

## 13. Không trộn validation error và XPath engine error

Một trong những lỗi vận hành phổ biến là biến mọi exception thành **HTTP 400** với message nguyên văn, khiến request có khả năng làm hỏng expression bị hiểu như “người dùng nhập sai”.

Phân loại thích hợp:

**Input validation (client error):**

- Sai kiểu, thiếu trường bắt buộc, độ dài vượt giới hạn.
- Field, operator, mode tìm kiếm nằm ngoài enum.
- Dữ liệu không đúng schema nghiệp vụ được công bố.

**XPath engine error (server error khi query do server kiểm soát):**

- Biểu thức được lập trình viên khai báo sai cú pháp.
- Namespace resolver thiếu prefix do cấu hình hoặc refactor.
- Expression tham chiếu function không được processor hỗ trợ.
- Dynamic context hoặc variable resolver được khởi tạo sai.
- Engine không thể đánh giá expression vì dữ liệu/tài nguyên nội bộ bất thường.

Nếu input chỉ là một biến string, việc nhận `O'Reilly` hoặc dấu ngoặc không nên làm expression **sai cú pháp**. Khi sự cố đó xảy ra, nên xem lại cách xây query, không chỉ đề nghị user đổi dữ liệu.

**Không có kết quả** lại là một tình huống thứ ba; nó có thể là kết quả bình thường của search chứ không phải lỗi cú pháp hay lỗi service.

## 14. Ví dụ Python: xử lý lỗi tập trung, không lộ nội bộ

Ví dụ dùng `lxml` kết hợp với một handler HTTP giả định. Các lớp `ClientInputError` và `ServiceQueryError` là exception ứng dụng do dự án tự định nghĩa.

```python
import logging
from lxml import etree

logger = logging.getLogger(__name__)

class ClientInputError(Exception):
    pass

class ServiceQueryError(Exception):
    pass

FIND_USER = etree.XPath("/directory/user[username = $wanted]")

def query_users(tree, username: str, request_id: str):
    if not isinstance(username, str) or not (1 <= len(username) <= 80):
        raise ClientInputError("Invalid username")

    try:
        return FIND_USER(tree, wanted=username)
    except (etree.XPathError, ValueError, TypeError) as exc:
        # Không log raw expression/username/exception message.
        logger.error(
            "xpath_query_failed request_id=%s exception_type=%s",
            request_id,
            type(exc).__name__
        )
        raise ServiceQueryError("Internal query failure") from None

def endpoint_search(tree, payload, request_id):
    try:
        username = payload.get("username")
        nodes = query_users(tree, username, request_id)
        return {"count": len(nodes)}, 200
    except ClientInputError:
        return {
            "error": {"code": "INVALID_SEARCH_INPUT"}
        }, 400
    except ServiceQueryError:
        return {
            "error": {
                "code": "INTERNAL_QUERY_ERROR",
                "requestId": request_id
            }
        }, 500
```

Trong ví dụ:

- Mã `request_id` phải do server sinh/kiểm soát; payload phải là object theo schema trước khi gọi `payload.get`.
- Query expression cố định; input là một biến.
- Khi engine lỗi, client không thấy `exc` hoặc `FIND_USER.path`.
- Log ghi loại lỗi và request ID; nếu hệ thống cần debug sâu hơn, kênh riêng phải có quyền truy cập, retention và masking thích hợp.
- Đoạn minh họa không tự hoàn thiện authentication, authorization, response schema hay timeout của framework thực tế.

**Chú ý:** `ValueError` có thể phát sinh do những code paths khác nhau; một ứng dụng thực tế nên bắt exception đủ hẹp theo boundary của engine và không nuốt mọi exception ngoài dự kiến. Dữ liệu nhạy cảm có thể xuất hiện cả ở traceback/debug collector, nên cần quản trị error monitoring phù hợp.

## 15. Lỗi parser XML khác lỗi XPath

Đôi khi một ứng dụng nhận **XML document** từ bên ngoài và truy vấn nó bằng XPath. Khi đó có **hai parser khác nhau**:

```text
XML bytes
   |
   v
XML parser (document structure / entities / DTD)
   |
   v
DOM / XML tree
   |
   v
XPath parser (expression)
   |
   v
XPath evaluator (tree + variables)
```

- **XML parse error:** XML không well-formed, encoding/DTD/entity không hợp lệ, tài liệu quá lớn.
- **XPath expression error:** string truy vấn XPath sai hoặc namespace/context không được cấu hình đúng.
- **No match:** expression hợp lệ nhưng không tìm ra node.

Không trả nguyên thông báo lỗi từ bất kỳ parser nào cho client khi nó chứa đường dẫn nội bộ hoặc snippet dữ liệu nhạy cảm.

### 15.1. Cấu hình XML parser an toàn khi input không tin cậy

Với `lxml`, có thể tạo parser hạn chế entity/network/DTD:

```python
from lxml import etree

parser = etree.XMLParser(
    resolve_entities=False,
    no_network=True,
    load_dtd=False,
    huge_tree=False
)

# Ví dụ; cần giới hạn kích thước bytes trước khi parse.
tree = etree.ElementTree(
    etree.fromstring(xml_bytes, parser=parser)
)
```

Cần áp **giới hạn byte, depth/nodes và timeout/tài nguyên** ở tầng phù hợp. Cấu hình chính xác phụ thuộc parser/phiên bản, và một số loại XML (ví dụ DTD processing) có chính sách khác. Với Java JAXP cũng phải cấu hình chống XXE và fail closed nếu XML parser không hỗ trợ tính năng bảo vệ bắt buộc.

**XXE (XML External Entity)** và **XPath injection** là hai lớp lỗi khác nhau. Vô hiệu hóa external entity không sửa biểu thức XPath đang ghép chuỗi; bind XPath variable cũng không tự chặn XXE nếu XML parser không an toàn.

## 16. Không có kết quả không phải lỗi, nhưng cũng có thể tiết lộ thông tin

Nếu endpoint có chức năng tìm user:

```xpath
/directory/user[username = $wanted]
```

thì tập node rỗng là **kết quả hợp lệ**. Tuy nhiên, việc công khai “user tồn tại” hoặc “không tồn tại” có thể không phù hợp với mọi chức năng.

Ví dụ:

- **Directory công khai:** kết quả rỗng có thể trả danh sách trống.
- **Trang quản lý tài khoản:** có thể trả `404` nếu quyền xem đối tượng đã được kiểm tra; một số ứng dụng cần che cả việc đối tượng có tồn tại hay không.
- **Màn hình đăng nhập:** thường dùng lỗi xác thực chung cho username không tồn tại hoặc mật khẩu sai, tránh user enumeration.
- **Khôi phục mật khẩu:** nên dùng thông báo trung lập như “Nếu thông tin phù hợp, hướng dẫn sẽ được gửi” và không lộ tồn tại tài khoản qua mã lỗi/metadata.

Không cố tình tạo parser error cho trường hợp không có kết quả. Điều đó làm khó vận hành, làm sai contract và có thể tạo một error oracle mới.

Việc trả cùng body không bảo đảm các kênh khác (thời gian, email gửi, rate limit, redirect) hoàn toàn giống nhau; cần đánh giá threat model và test hành vi quan sát được.

## 17. Lỗi phân quyền: XPath đúng nhưng dữ liệu ngoài phạm vi

Một expression được bind đúng vẫn có thể truy vấn vào XML document chứa nhiều tenant:

```xml
<directory>
  <tenant id="a">
    <user><username>alice</username></user>
  </tenant>
  <tenant id="b">
    <user><username>bob</username></user>
  </tenant>
</directory>
```

Nếu ứng dụng chạy:

```xpath
/directory/tenant/user[username = $wanted]
```

nó có thể tìm entry của nhiều tenant nếu `tree` chứa toàn bộ dữ liệu. Đây không nhất thiết là injection; đó có thể là **lỗi thiếu giới hạn đối tượng**.

Một phương án là **chọn tài liệu/cây thuộc tenant đã xác thực** trước khi query hoặc bind một tenant ID **được lấy từ authorization context**, ví dụ:

```python
query = etree.XPath(
    "/directory/tenant[@id = $tenant]/user[username = $wanted]"
)

nodes = query(
    tree,
    tenant=authorized_tenant_id,
    wanted=username
)
```

Điều kiện tenant chỉ đúng nếu `authorized_tenant_id` được kiểm tra quyền và dữ liệu XML đó dùng cấu trúc tin cậy. Một user không được quyền không nên tự đặt `tenant` trong body rồi được ứng dụng tin.

Khi trả lỗi, không để `FORBIDDEN_DOCUMENT`, tên tenant hay đường dẫn tài liệu giúp caller suy luận nội dung mà họ không có quyền biết, nếu chính sách yêu cầu che sự tồn tại.

## 18. Resource errors và khả năng suy luận qua thời gian

Một query có cú pháp hợp lệ vẫn có thể tốn tài nguyên:

- Biểu thức tìm kiếm trên cây XML lớn.
- Các phép lọc và tìm kiếm lồng nhau.
- Nhiều lần evaluate hoặc chuyển kiểu dữ liệu.
- Extension function có chi phí cao, nếu engine cho phép.
- Tải tài liệu hoặc collection từ nguồn chậm.
- XQuery join, sequence construction hoặc thao tác collection lớn.

Một request khiến query chậm bất thường có thể gây **denial of service** hoặc tạo **timing side channel**. Không nên nhầm phản hồi chậm với bằng chứng chắc chắn của injection: dữ liệu, index/XML DB, network và cache cũng ảnh hưởng thời gian.

Phòng vệ:

1. Không nhận arbitrary XPath/XQuery source từ client nếu chức năng không cần.
2. Giới hạn query templates/DSL và số điều kiện.
3. Giới hạn kích thước tài liệu, số node và số kết quả trả về.
4. Dùng timeout ở engine nếu hỗ trợ và timeout ở request/network.
5. Đặt quota và rate limit phù hợp với tài khoản, tenant và endpoint.
6. Không retry tự động vô hạn khi evaluator lỗi hoặc quá thời gian.
7. Theo dõi latency, số lần evaluator exception và loại query template **bằng ID nội bộ**, không log raw input nhạy cảm.

Một thông báo timeout chung là lớp kiểm soát thông tin; nó không sửa nguyên nhân câu query có capability quá rộng.

## 19. Namespace và context errors có thể tiết lộ cấu trúc XML

XPath dùng namespace trong XML document. Một expression tham chiếu prefix chưa được đăng ký có thể làm evaluator báo lỗi, kể cả khi XML hoàn toàn hợp lệ.

Ví dụ tài liệu:

```xml
<d:directory xmlns:d="urn:example:directory">
  <d:user><d:username>alice</d:username></d:user>
</d:directory>
```

Biểu thức XPath cần resolver/namespace mapping:

```python
from lxml import etree

query = etree.XPath(
    "/d:directory/d:user[d:username = $wanted]",
    namespaces={"d": "urn:example:directory"}
)

nodes = query(tree, wanted="alice")
```

Nếu thiếu `namespaces`, engine có thể phát sinh exception kiểu prefix chưa xác định. Đây thường là **lỗi cấu hình/query của server**, không phải dữ liệu username bị injection.

Tránh gửi cho client thông báo gồm namespace URI nội bộ, expression hoặc danh sách prefix. Khi debug, giữ ánh xạ namespace trong cấu hình/version quản lý, test template trước khi triển khai, và log loại lỗi an toàn.

Không lấy namespace URI/prefix tùy ý từ request rồi tự đưa vào XPath nếu use case không yêu cầu; chính sách lựa chọn namespace là **quyền điều khiển cấu trúc**, khác với binding giá trị.

## 20. XQuery error response: thêm rủi ro từ truy cập tài nguyên

So với XPath thuần, một số XQuery engine có thể được triển khai cùng XML database, collection API, document lookup, module import hoặc extension functions. Điều này làm lỗi có khả năng chứa thêm thông tin:

- URI/tên collection hoặc tài liệu được truy cập.
- Tên module hoặc function namespace.
- Kiểu dữ liệu và lỗi truy cập index/storage.
- Quyền truy cập collection hoặc kết nối downstream.
- Chi tiết query plan và runtime, tùy processor/configuration.

Một phản hồi không an toàn có thể đưa nguyên exception vendor ra client. Cách an toàn:

- Chỉ expose **mã lỗi ứng dụng** được công bố.
- Cấu hình XQuery engine chạy bằng **principal ít quyền**, hạn chế module/resource resolver.
- Dùng external variables hoặc query builders, không evaluate query source do client tự viết.
- Bảo vệ XML document/collection theo quyền người dùng và tenant.
- Chỉ bật extension functions cần thiết và kiểm tra capability của engine.
- Phân loại lỗi nội bộ theo template/processor phiên bản đã biết, nhưng không đưa raw query text lên response.

Vì XQuery implementations rất khác nhau, phải xác minh API binding, các chức năng IO, error codes và security configuration theo đúng **engine/phiên bản thực tế**. Không suy một ví dụ Saxon, BaseX hoặc eXist-db là mặc nhiên chạy giống nhau trên engine khác.

## 21. Kiểm thử error response có hệ thống

Bộ test nên đo **hành vi thực tế của API** chứ không chỉ assert một exception đã bị catch.

### 21.1. Ma trận kiểm thử

| Test case | Kỳ vọng an toàn |
|---|---|
| Username string hợp lệ có kết quả | Tìm đúng node trong phạm vi quyền |
| Username hợp lệ nhưng không có kết quả | Trả trạng thái nghiệp vụ, không phải XPath syntax error |
| Username chứa dấu nháy đơn | Biểu thức cố định không đổi; giá trị được bind |
| Username chứa dấu nháy kép | Không thay cú pháp XPath; được so sánh như string |
| Username chứa `[`, `]`, `(`, `)`, `/` | Không tự tạo predicate/path mới |
| Username là string trông giống XPath | Không được evaluator hiểu như source code |
| Username quá dài/sai kiểu/null | `400` hoặc lỗi validation có mã ổn định |
| Field tìm kiếm ngoài allowlist | Bị từ chối trước khi evaluate |
| Expression cố định có lỗi cú pháp do regression | Lỗi nội bộ được log an toàn; response không lộ expression |
| Prefix namespace trong query chưa đăng ký | Không lộ namespace URI/stack trace cho client |
| Tree XML không well-formed khi import | Xử lý theo luồng lỗi XML parse riêng |
| Parser XML nhận external entity | Bị từ chối/không resolve theo chính sách XXE |
| Query hợp lệ nhưng truy cập dữ liệu tenant khác | Không lộ dữ liệu ngoài quyền |
| Engine timeout hoặc tài liệu quá lớn | Thất bại có kiểm soát, không retry vô hạn |
| XQuery extension/module bất hợp lệ | Không lộ tài nguyên/tên file nội bộ |
| Hai lỗi engine khác nhau | Không trả diagnostic quá chi tiết hoặc khác biệt không cần thiết |
| Cấu hình query từ DB/queue được đọc lại | Không dùng raw XPath/XQuery string không tin cậy |
| Log/monitoring nhận input có xuống dòng hoặc markup | Không có log injection/XSS; dữ liệu được cấu trúc và giới hạn |
| Login tìm username không tồn tại | Không vô tình tiết lộ tài khoản qua thông báo lỗi |
| Error response có correlation ID | ID do server kiểm soát, có thể tìm trong log được phép |

### 21.2. Unit test: bind value chứ không dựng lại expression

```python
from lxml import etree

TREE = etree.ElementTree(etree.XML(b"""
<directory>
  <user><username>alice</username></user>
  <user><username>bob</username></user>
</directory>
"""))

QUERY = etree.XPath("/directory/user[username = $wanted]")

def search(username):
    return QUERY(TREE, wanted=username)

def test_value_is_not_xpath_source():
    assert len(search("alice")) == 1
    assert len(search("bob")) == 1
    assert search("O'Reilly") == []
    assert search("' or '1'='1") == []
    assert search("a[b]/c") == []

def test_no_match_is_not_parser_failure():
    assert len(search("does-not-exist")) == 0
```

Test xác minh các string có ký tự XPath được xử lý như **giá trị tìm kiếm**, không làm expression đổi nghĩa hoặc lỗi cú pháp.

Không xem bộ test nhỏ này thay thế kiểm thử với XML schema, namespace, evaluator, dữ liệu thật và quyền thực tế.

### 21.3. Test HTTP error contract

Với một server có endpoint tìm user, cần test:

- Nếu input sai kiểu, response có status/mã lỗi đúng nhưng **không chứa** raw expression, stack trace, file path hoặc XML content.
- Nếu cố tình đưa template XPath sai trong test/staging, response thuộc lớp lỗi nội bộ, có request ID và log tương quan.
- Không có nhánh “khi bind lỗi thì nối string rồi thử lại”.
- Một người dùng không được phép không thể phân biệt dữ liệu nhạy cảm bằng thông báo chi tiết ngoài chính sách.
- Thời gian phản hồi và kích thước body không tạo khác biệt không cần thiết trong những luồng nhạy cảm.

Trong production, không cố tình gửi payload phá hoại hoặc stress test hệ thống khi chưa được cấp phép; dùng môi trường test và quota phù hợp.

## 22. Quy trình điều tra lỗi XPath/XQuery trong codebase

Khi một endpoint xuất hiện lỗi XPath lạ, có thể theo trình tự:

1. **Xác định source:** request path/query/body, import XML, DB, message queue, external feed hay kết quả agent.
2. **Xác định sink:** `tree.xpath(expr)`, `etree.XPath(expr)`, `XPath.compile(expr)`, `XPath.evaluate`, XQuery evaluator hoặc XML DB query API.
3. **Đọc cách tạo expression:** hằng cố định, variable binding, AST/builder hay phép nối/interpolation text đầu vào?
4. **Phân loại lỗi:** XML parse, XPath static/evaluation, no match, authorization, dependency hoặc resource exhaustion.
5. **Xem response và log:** có raw query, snippet XML, namespace, path, lỗi vendor hoặc secret bị lộ ra client không?
6. **Kiểm tra quyền:** tài liệu/collection/tenant có đúng phạm vi người gọi không? Engine được chạy với quyền nào?
7. **Sửa gốc:** bind biến hoặc chuyển sang expression template/DSL hữu hạn, bỏ nhánh ghép chuỗi.
8. **Sửa kênh lỗi:** công bố mã ứng dụng ổn định, log có request ID, hạn chế dữ liệu nhạy cảm và quyền xem.
9. **Thêm test hồi quy:** input đặc biệt, query invalid do server, no match, wrong tenant, namespace và timeout.
10. **Quan sát sau triển khai:** tỷ lệ XPath parser exception cần giảm; nếu tăng, phân tích bằng kênh nội bộ mà không khôi phục debug response công khai.

Một regex tìm `xpath(` hoặc `compile(` chỉ giúp **khởi đầu review**. Wrapper/helper và stored XPath expressions có thể giấu sink; ngược lại, việc dùng XPath với expression hằng và binding đúng không phải lỗ hổng chỉ vì có lời gọi evaluator.

## 23. Case study: API tra cứu XML cho hệ thống đa tenant

### Bối cảnh

Một dịch vụ lưu thông tin hồ sơ trong XML, cho user tìm tài khoản theo `username`. Phiên bản cũ ghép username vào XPath; khi có dấu nháy, evaluator ném lỗi. HTTP handler trả thẳng `str(exception)` và raw expression ra client.

### Điểm yếu

```text
username từ client
     |
     v
Ghép vào predicate của XPath
     |
     +----> Query hợp lệ nhưng bị đổi ý nghĩa
     |
     +----> Query sai cú pháp
                     |
                     v
          Exception chứa chi tiết parser
                     |
                     v
          API trả raw XPath và diagnostic
```

Một caller có thể quan sát loại lỗi để hiểu cách expression được hình thành. Nếu XML tree chứa nhiều tenant, còn có rủi ro đọc nhầm phạm vi.

### Thay đổi thiết kế

1. **Hợp đồng API:** chỉ nhận username string, có giới hạn độ dài; không nhận raw XPath.
2. **Query cố định:** `/directory/tenant[@id=$tenant]/user[username=$wanted]`.
3. **Bind biến:** `tenant` từ authorization context, `wanted` từ input đã được kiểm tra kiểu.
4. **Quyền:** XML tree/document được xác định theo tenant; không để caller tự quyết định collection hay file path ngoài scope.
5. **Error handling:** trả `INVALID_SEARCH_INPUT` cho sai hợp đồng, `INTERNAL_QUERY_ERROR` cho lỗi evaluator do server; không trả raw expression.
6. **Observability:** log template ID, exception class, request ID; không log username/đường dẫn XML nhạy cảm nếu không có cơ sở quyền và nhu cầu rõ.
7. **Giới hạn:** size/time limit, projection dữ liệu cần thiết, timeout và rate limit.
8. **Test:** username có dấu nháy, biểu thức trông giống XPath, username không tồn tại, tenant khác, query template sai, XML parser error và engine timeout.

### Kết quả mong muốn

- Giá trị đặc biệt không biến thành cú pháp XPath.
- Không có parser error chỉ vì username chứa dấu nháy hợp lệ.
- Lỗi engine nội bộ không phơi bày query/XML.
- Truy vấn đúng phạm vi tenant và kết quả phù hợp hợp đồng.
- Người vận hành vẫn đủ thông tin để gắn response với log nội bộ.

Đây là ví dụ phân tách **ba mục tiêu bảo mật**: tránh injection, kiểm soát thông tin qua error response và giới hạn quyền dữ liệu.

## 24. Checklist triển khai XPath error response an toàn

- [ ] Đã xác định nơi XPath/XQuery source được biên dịch và đánh giá trong ứng dụng.
- [ ] Input người dùng không được ghép vào expression string; dùng XPath variable binding hoặc query builder/DSL có giới hạn.
- [ ] Nếu có field/operator/path động, chỉ dùng expression template/allowlist do server định nghĩa.
- [ ] Kiểm tra kiểu, độ dài, schema, giá trị null/missing trước khi truy vấn.
- [ ] Phân biệt rõ **no match**, **validation error**, **XPath/XQuery engine error**, **XML parse error** và **authorization error**.
- [ ] Không trả raw query, namespace URI nhạy cảm, file path, XML node, stack trace hay exception message vendor ra response công khai.
- [ ] Error response có mã ổn định, thông báo ngắn và request ID do server quản lý khi cần.
- [ ] Error logging không chứa secret/raw XML; có kiểm soát access, retention và output encoding ở log viewer.
- [ ] Không fallback sang nối chuỗi khi XPath variable binding hoặc parser lỗi.
- [ ] XML parser xử lý dữ liệu không tin cậy có cấu hình chống XXE và giới hạn tài nguyên phù hợp.
- [ ] Dữ liệu/tài liệu/collection được lọc theo quyền caller/tenant, không dựa vào tính hợp lệ của biểu thức.
- [ ] Các nhánh login/khôi phục tài khoản không tiết lộ sự tồn tại của user qua lỗi hoặc metadata không cần thiết.
- [ ] Engine có giới hạn thời gian, kích thước XML, số node và số kết quả; timeout có xử lý hợp đồng.
- [ ] XQuery extension functions/module import/resource resolution bị hạn chế theo quyền thực tế.
- [ ] Có test input với dấu nháy, ngoặc, ký tự path, Unicode, expression-like string và namespace.
- [ ] Có integration test parser/evaluator và XML/XQuery engine/phiên bản tương ứng production.
- [ ] Test lỗi server không lộ thông tin và không nhầm lỗi syntax do code với validation của người dùng.
- [ ] Review cả source dữ liệu đã lưu trong DB, job, queue, cấu hình nhập từ hệ thống khác và nội dung do AI tạo.

## 25. Tổng kết

**XPath error response** là điểm giao giữa cách ứng dụng chạy XPath/XQuery và cách nó công khai lỗi cho caller. Một lỗi cú pháp có thể chỉ là sai cấu hình, nhưng nếu dữ liệu ngoài được ghép vào expression thì phản hồi lỗi có thể trở thành **error oracle** hoặc làm lộ biểu thức, cấu trúc XML và thông tin triển khai.

Phòng vệ bền vững gồm **không ghép dữ liệu thành XPath/XQuery**, bind biến hoặc dùng expression có cấu trúc do server kiểm soát; **phân loại no match, validation, engine error và authorization**; trả thông báo công khai tối thiểu, đồng thời log an toàn có correlation ID. Cuối cùng, XML parser, resource limits, quyền trên tài liệu/tenant và kiểm thử integration cần được xử lý độc lập. Một API không an toàn chỉ vì nó ẩn stack trace; nó an toàn hơn khi **dữ liệu không thể trở thành truy vấn tùy ý, lỗi không tiết lộ nội bộ và kết quả không vượt quyền người gọi**.
