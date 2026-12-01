# Test XPath payload: kiểm thử dữ liệu không tin cậy có thể làm thay đổi biểu thức XPath/XQuery hay không

Một ứng dụng dùng XML để lưu tài khoản, cấu hình, tài liệu hoặc dữ liệu đối tác có thể cần chọn phần tử bằng **XPath**. Khi bộ lọc được tạo từ tên đăng nhập, mã hồ sơ, mã tenant hay trường tìm kiếm do người dùng cung cấp, lập trình viên thường có xu hướng nối chuỗi vào biểu thức XPath. Cách làm này có thể khiến dữ liệu thông thường trở thành **toán tử, điều kiện hoặc đường dẫn truy vấn**.

**Test XPath payload** là thực hành dùng các chuỗi kiểm thử có kiểm soát để xác định liệu input chỉ đóng vai trò **giá trị dữ liệu** hay đang được bộ phân tích XPath/XQuery diễn giải như **cú pháp thực thi**. Mục tiêu không chỉ là phát hiện lỗi dấu nháy: một truy vấn sai có thể trả thêm bản ghi ngoài phạm vi, bỏ qua ràng buộc quyền, phát sinh lỗi xử lý, hoặc tiêu thụ tài nguyên quá mức.

Bài học thuộc chương **XPath và XQuery** của module phòng chống injection. Các tình huống minh họa được thực hiện trên **XML fixture nhỏ trong môi trường kiểm thử được phép**. Không sử dụng chúng để dò dữ liệu thực, lấy bí mật hoặc làm quá tải hệ thống. Biện pháp chính là **biến XPath/XQuery được bind đúng bằng API của engine**, **allowlist cấu trúc**, **kiểm tra quyền**, **XML parser an toàn** và kiểm thử hồi quy ở điểm thực thi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả XPath injection và phân biệt nó với SQL injection, LDAP injection, XQuery injection và XML External Entity (XXE).
- Nhận diện source, trust boundary và sink khi ứng dụng ghép input vào XPath/XQuery.
- Thiết kế **test oracle**: kết quả nào được phép, kết quả nào cho thấy biểu thức đã bị điều khiển.
- Xây dựng bộ payload thử nghiệm không phá hoại cho dấu nháy, toán tử logic, đường dẫn, ký tự đặc biệt, kiểu dữ liệu và dữ liệu lồng nhau.
- Sử dụng **XPath variables** với Python lxml hoặc Java JAXP để ngăn input bị phân tích lại thành expression.
- Kiểm thử ranh giới tenant/owner, namespace, kiểu dữ liệu, lỗi truy vấn, thời gian xử lý và các biểu thức lưu trước.
- Lập ma trận kiểm thử và quy trình khắc phục có thể đưa vào CI mà không phụ thuộc vào một blacklist payload cố định.

## 2. XPath, XQuery và nơi dữ liệu đi vào cú pháp

XPath là ngôn ngữ biểu thức để lựa chọn hoặc tính toán trên mô hình dữ liệu XML. Một biểu thức đơn giản:

~~~xpath
/directory/account[@name='alice']
~~~

cho biết hệ thống chọn các phần tử **account** nằm dưới **directory**, có thuộc tính **name** bằng **alice**.

Một biểu thức có điều kiện tenant:

~~~xpath
/directory/account[@tenant='t-A' and @name='alice']
~~~

chọn những account thuộc **t-A** và có tên **alice**, nếu dữ liệu phù hợp.

Các ký hiệu trong biểu thức XPath có chức năng khác nhau:

| Thành phần | Ý nghĩa trong XPath | Rủi ro khi lấy từ input |
| --- | --- | --- |
| **/**, **//** | Duyệt nút theo đường dẫn | Có thể chọn vùng XML ngoài dự kiến |
| **[...]** | Predicate lọc node | Input có thể thêm hoặc đổi điều kiện |
| **@attribute** | Chọn một attribute | Có thể truy cập field ngoài phạm vi chức năng |
| **'...'** hoặc **"..."** | String literal | Dấu nháy có thể kết thúc literal nếu nối chuỗi |
| **and**, **or** | Phép logic | Có thể thay đổi quan hệ giữa các ràng buộc |
| **=**, **!=**, **<**, **>** | So sánh | Có thể thay đổi điều kiện lọc |
| **position()**, **last()** | Thao tác trên vị trí node | Có thể làm thay đổi tập kết quả |
| **count()**, **string()** | Hàm XPath | Có thể dẫn tới truy vấn không đúng mục đích |
| **$variable** | Giá trị biến XPath | Là cơ chế tách giá trị khỏi cấu trúc khi được bind đúng |

**XQuery** mở rộng khả năng truy vấn và xây dựng dữ liệu từ XML, bao gồm các biểu thức có cấu trúc phức tạp hơn như FLWOR (for, let, where, order by, return). Một chương trình cho client viết một phần XQuery tùy ý có thể trao quyền điều khiển cú pháp rộng hơn nhiều so với một giá trị tìm kiếm thông thường.

### 2.1. Các kiểu lỗi khác nhau

| Lỗi | Nơi dữ liệu bị diễn giải như cú pháp | Cách bảo vệ trọng tâm |
| --- | --- | --- |
| XPath injection | XPath predicate/path/function | Bind XPath variable, cấu trúc cố định |
| XQuery injection | XQuery text, FLWOR, dynamic expression | External variables, query template do server quản lý |
| SQL injection | SQL text | Prepared statement, parameter binding |
| LDAP injection | LDAP filter hoặc DN | Filter argument binding, DN/RDN API đúng ngữ cảnh |
| XXE | XML parser đọc DTD/external entity | Tắt external entity, DTD hoặc giới hạn resolver |
| XSS | Dữ liệu XML được render thành HTML/script | Output encoding/sanitization theo ngữ cảnh |

Không dùng hàm escape SQL hoặc LDAP cho XPath. Không xem việc XML parser xử lý an toàn là đã tự động phòng XPath injection: **XML parsing** và **XPath expression evaluation** là hai bước độc lập.

## 3. Trust boundary trong một chức năng tìm kiếm XML

~~~mermaid
flowchart TD
    A["HTTP JSON, form, webhook,<br/>saved filter hoặc queue"] --> B["Parse, kiểm tra schema<br/>kiểu, độ dài, enum, giới hạn"]
    B --> C["Authentication và authorization<br/>tenant, owner, thao tác"]
    C --> D["Chọn XPath template<br/>path/field từ allowlist"]
    D --> E["Bind XPath variable<br/>giữ input là giá trị"]
    E --> F["XPath/XQuery engine<br/>quyền và giới hạn"]
    F --> G["Đọc kết quả được phép<br/>và xuất đúng ngữ cảnh"]
    X["Nguy cơ: nối input<br/>vào expression string"] -.-> F
~~~

Đường cần kiểm tra:

1. **Source:** input từ request, dữ liệu đối tác, XML đã lưu hoặc cấu hình do người dùng tạo.
2. **Transform:** URL decode, JSON parse, Unicode normalization, ép kiểu hoặc ghép chuỗi.
3. **Sink:** API **XPath.evaluate()**, **lxml.etree.XPath()**, **Element.xpath()**, XQuery engine hoặc chức năng dynamic evaluation.
4. **Authorization:** điều kiện tenant/owner phải nằm trong cấu trúc do server kiểm soát và được áp dụng cho toàn bộ truy vấn.
5. **Output:** một kết quả tìm thấy không tự chứng minh quyền đọc hoặc hiển thị an toàn.

Nếu một giá trị chứa dấu nháy được đặt vào XPath variable, nó vẫn là dữ liệu. Nếu giá trị ấy được nối vào biểu thức nằm giữa dấu nháy, XPath parser có thể xem nó như cú pháp.

## 4. Ví dụ fixture XML để thử nghiệm không phá hoại

Sử dụng một cây dữ liệu nhỏ, hoàn toàn giả lập:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<directory>
  <account id="A1" tenant="t-A" name="alice" role="viewer"/>
  <account id="A2" tenant="t-A" name="bob" role="viewer"/>
  <account id="B1" tenant="t-B" name="carol" role="admin"/>
</directory>
~~~

Giả định API kiểm tra user thuộc tenant **t-A** và tìm theo attribute **name**. Với input:

~~~json
{"name": "alice"}
~~~

kết quả được phép là **A1**. Với một tên không tồn tại, kết quả được phép là **rỗng**. Dù người dùng gửi dữ liệu đặc biệt, API **không được trả B1** vì B1 thuộc tenant khác.

### 4.1. Cách dựng XPath dễ mắc lỗi

~~~python
# Ví dụ có lỗi, chỉ dùng để học trên XML fixture cô lập.
def vulnerable_xpath(tenant: str, name: str) -> str:
    return (
        "/directory/account[@tenant='" + tenant +
        "' and @name='" + name + "']"
    )
~~~

Khi **name = alice**, biểu thức có vẻ chính xác. Nhưng giá trị từ request được nối ngay vào XPath string literal. Nếu **name** chứa dấu nháy và cấu trúc XPath, chuỗi biểu thức cuối cùng có thể mang nghĩa khác.

Một chuỗi kiểm thử minh họa:

~~~text
' or '1'='1
~~~

Khi được nối vào biểu thức ở trên, phần predicate sẽ tương đương:

~~~xpath
/directory/account[@tenant='t-A' and @name='' or '1'='1']
~~~

Với quy tắc ưu tiên toán tử của XPath, phép **and** ràng buộc mạnh hơn **or**. Vì **'1'='1'** là điều kiện đúng, toàn bộ predicate có thể đúng cho cả **A1, A2 và B1**, không chỉ cho tenant t-A.

**Đây là minh họa nhận diện lỗi trên dữ liệu thử nghiệm**, không phải một payload nên đem chạy trên hệ thống không được cấp phép. Nó cho thấy kiểm tra tenant cũng có thể bị vô hiệu hóa nếu chính điều kiện quyền bị nối vào một chuỗi biểu thức dễ biến đổi.

### 4.2. Test oracle là gì?

Một payload không tự chứng minh có lỗ hổng. Bạn cần một **oracle**, tức tiêu chí định trước để đánh giá kết quả:

| Input thử nghiệm | Kết quả kỳ vọng của chức năng tìm literal | Kết quả gợi ý lỗi |
| --- | --- | --- |
| **alice** | Trả A1 | Trả bản ghi khác không phù hợp |
| **not-found** | Không trả bản ghi | Trả account bất kỳ |
| **O'Reilly** | Tìm đúng tên literal nếu có | XPath syntax error do dấu nháy bị nối |
| **' or '1'='1** | Tìm đúng chuỗi literal; với fixture này là rỗng | Trả nhiều bản ghi, đặc biệt B1 |
| **"]** hoặc ký tự đường dẫn | Tìm như văn bản hoặc bị từ chối theo schema | Làm đổi predicate/path |
| **Giá trị rất dài** | Từ chối theo giới hạn | Query chạy vô hạn hoặc lỗi tài nguyên không kiểm soát |

**Lưu ý quan trọng:** XPath syntax error có thể là dấu hiệu đường nối chuỗi không an toàn, nhưng **lỗi parse một mình chưa chứng minh đã đọc được dữ liệu ngoài quyền**. Cần kết hợp với hành vi truy vấn trên fixture, kiểm tra kết quả và phân tích code.

## 5. Thiết kế bộ test payload có mục tiêu

Không cần thử vô số chuỗi ngẫu nhiên trước khi hiểu cấu trúc XPath. Hãy chia input thành các nhóm và ghi rõ giả thuyết cho từng nhóm.

### 5.1. Nhóm A: chuỗi literal và dấu nháy

~~~text
alice
O'Reilly
He said "hello"
a'b"c
''
""
~~~

**Mục tiêu:** chứng minh các ký tự dấu nháy không làm kết thúc một literal do code tự ghép. Trong XPath 1.0, cú pháp string literal dùng một cặp dấu nháy đơn hoặc kép; không nên giả định **backslash** là cách escape dấu nháy như trong một số ngôn ngữ lập trình.

Nếu endpoint hỗ trợ tên chứa cả hai loại dấu nháy, một giải pháp tự ghép literal đúng trong XPath 1.0 sẽ phức tạp hơn và có thể cần **concat()**. Cách rõ ràng hơn là **bind XPath variable bằng API của thư viện**.

### 5.2. Nhóm B: ký tự có ý nghĩa trong path/predicate

~~~text
/
 //
..
@
[
]
(
)
*
|
:
~~~

**Mục tiêu:** phát hiện liệu một field lẽ ra là tên/từ khóa literal có thể biến thành bước đi trên cây XML, toán tử union, ký hiệu attribute hoặc predicate không.

Kết quả đúng phụ thuộc hợp đồng: nếu tên người cho phép những ký tự này, chúng phải được xử lý như dữ liệu; nếu là technical ID có pattern giới hạn, có thể bị từ chối bởi schema. Trong mọi trường hợp, dữ liệu **không được âm thầm thay đổi cấu trúc XPath**.

### 5.3. Nhóm C: điều kiện boolean trên fixture

~~~text
' or '1'='1
' and '1'='2
' or true() or 'x'='y
~~~

**Mục tiêu:** so sánh kết quả khi dùng các giá trị kiểm thử có ngữ nghĩa logic với giá trị literal thông thường. Các chuỗi chỉ nên được sử dụng trong môi trường kiểm thử được cấp phép, với XML giả lập.

Một engine đánh giá XPath biến đã bind sẽ coi toàn bộ chuỗi là **một giá trị string**, không phải toán tử **or**, **and** hoặc hàm **true()**. Ngược lại, nối chuỗi vào XPath expression có thể thay đổi cây biểu thức hoặc gây lỗi cú pháp.

### 5.4. Nhóm D: định dạng/kiểu dữ liệu

~~~text
""
" "
"0"
"false"
"null"
Chuỗi Unicode có dấu tiếng Việt
Chuỗi emoji
Chuỗi vượt ngưỡng độ dài
JSON object thay cho string
JSON array thay cho string
~~~

**Mục tiêu:** xác định ứng dụng có **ép kiểu** hay biến đổi dữ liệu trước lúc bind không. Ví dụ nếu schema cần string nhưng nhận JSON object, không nên tự chuyển object thành một XPath expression hay một chuỗi do framework diễn giải khó đoán.

XPath 1.0 và XPath 2.0/3.x có quy tắc kiểu, chuyển đổi và so sánh khác nhau. Test phải chạy trên **đúng engine và phiên bản** mà production sử dụng.

### 5.5. Nhóm E: field và operator động

Nếu API nhận JSON:

~~~json
{
  "field": "name",
  "operator": "equals",
  "value": "alice"
}
~~~

cần kiểm tra:

- **field** chỉ thuộc allowlist như **name** hoặc **department**;
- **operator** chỉ có những lựa chọn phù hợp với field;
- **value** được bind theo kiểu;
- client không thể gửi nguyên một XPath predicate;
- các field nhạy cảm, ví dụ **role** hoặc **secretNote**, không thể được chọn khi không có quyền.

Không chỉ kiểm tra payload trong **value** rồi bỏ qua việc client có thể điều khiển **field/path/operator**.

## 6. Ví dụ kiểm thử với Python lxml và XPath variables

Thư viện **lxml** hỗ trợ biến trong biểu thức XPath. Đây là một cách tách dữ liệu tìm kiếm khỏi cú pháp truy vấn.

### 6.1. Xây fixture và query an toàn

~~~python
from lxml import etree

XML = b"""
<directory>
  <account id="A1" tenant="t-A" name="alice" role="viewer"/>
  <account id="A2" tenant="t-A" name="bob" role="viewer"/>
  <account id="B1" tenant="t-B" name="carol" role="admin"/>
</directory>
"""

# Parser được cấu hình để không tải DTD/entity từ mạng hoặc file.
parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True
)
document = etree.fromstring(XML, parser=parser)

# Expression là hằng số do ứng dụng sở hữu.
QUERY = etree.XPath(
    "/directory/account[@tenant=$tenant and @name=$name]"
)

def find_accounts(tenant: str, name: str) -> list[str]:
    if not isinstance(tenant, str) or not isinstance(name, str):
        raise TypeError("tenant and name must be strings")
    if len(name) > 80:
        raise ValueError("name too long")

    results = QUERY(document, tenant=tenant, name=name)
    return [entry.get("id") for entry in results]

assert find_accounts("t-A", "alice") == ["A1"]
assert find_accounts("t-A", "not-found") == []
assert find_accounts("t-A", "' or '1'='1") == []
assert find_accounts("t-A", "O'Reilly") == []
assert find_accounts("t-A", "carol") == []
~~~

**Vì sao ví dụ an toàn hơn?**

- **QUERY** là biểu thức tĩnh, không nối **tenant** hoặc **name**.
- **$tenant** và **$name** là các variable XPath, được gán qua API thư viện khi evaluate.
- Input chứa dấu nháy hoặc toán tử logic vẫn là **giá trị string**.
- Ràng buộc tenant xuất hiện trong XPath cố định.

**Giới hạn của ví dụ:** Trong chương trình thật, **tenant** không được lấy trực tiếp từ body do client tự khai báo. Nó phải đến từ danh tính và quyết định authorization của server. Fixture chỉ nhằm minh họa binding và oracle; test cross-tenant thực tế phải mô phỏng ngữ cảnh xác thực chính xác.

### 6.2. Test phản ví dụ trong môi trường cô lập

Để kiểm chứng bộ test có khả năng phát hiện lỗi, có thể chạy **một hàm cố ý sai trên fixture**, không kết nối tới dữ liệu thật:

~~~python
def vulnerable_find(tenant: str, name: str) -> list[str]:
    xpath = (
        "/directory/account[@tenant='" + tenant
        + "' and @name='" + name + "']"
    )
    result = document.xpath(xpath)
    return [entry.get("id") for entry in result]

assert vulnerable_find("t-A", "alice") == ["A1"]

# Chuỗi thử nghiệm chỉ dùng trên XML fixture do test kiểm soát.
test_value = "' or '1'='1"

# Đây là biểu hiện lỗi của hàm cố ý vulnerable:
assert set(vulnerable_find("t-A", test_value)) == {"A1", "A2", "B1"}

# Cùng input phải là dữ liệu literal trong hàm an toàn:
assert find_accounts("t-A", test_value) == []
~~~

Cặp test này cho thấy oracle phân biệt **lỗi cú pháp có thể khai thác được trong fixture** với **hành vi an toàn của variable binding**. Trong CI production, không cần giữ hàm cố ý vulnerable; chỉ cần test đường ứng dụng thật và bất biến bảo mật tương ứng.

### 6.3. Ký tự đặc biệt không có nghĩa phải chặn người dùng

Một tên như **O'Reilly** có thể hoàn toàn hợp lệ. Không nên giải quyết vấn đề bằng cách cấm dấu nháy trên mọi input. Hãy xác định ngữ nghĩa nghiệp vụ, giới hạn độ dài/kiểu và truyền giá trị như một **XPath variable**.

Tuy nhiên, giá trị được bind đúng vẫn có thể khiến truy vấn nặng nếu nó được dùng trong hàm tính toán phức tạp do server thiết kế. Binding ngăn injection cú pháp, **không tự bảo đảm hiệu năng**.

## 7. Java JAXP: dùng XPathVariableResolver

Trong Java, API **javax.xml.xpath** có **XPathVariableResolver** để cung cấp giá trị cho các biến trong biểu thức XPath. Cách này tránh việc tự ghép input vào XPath string.

Giả định ứng dụng đã có **org.w3c.dom.Document** được parse bằng một XML parser cấu hình an toàn, đồng thời tenant được xác định từ ngữ cảnh xác thực:

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathFactory;

import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class AccountSearch {

    public NodeList findByName(
        Document document,
        String authenticatedTenantId,
        String name
    ) throws Exception {

        if (name == null || name.length() > 80) {
            throw new IllegalArgumentException("Invalid name");
        }

        // Tạo XPath mới cho mỗi lần thực thi hoặc dùng cơ chế
        // cô lập trạng thái phù hợp. Không chia sẻ resolver mutable.
        XPath xpath = XPathFactory.newInstance().newXPath();

        xpath.setXPathVariableResolver((QName variableName) -> {
            return switch (variableName.getLocalPart()) {
                case "tenant" -> authenticatedTenantId;
                case "name" -> name;
                default -> throw new IllegalArgumentException(
                    "Unknown XPath variable"
                );
            };
        });

        String expression =
            "/directory/account[@tenant=$tenant and @name=$name]";

        return (NodeList) xpath.evaluate(
            expression,
            document,
            XPathConstants.NODESET
        );
    }
}
~~~

**Điểm bảo mật chính:** biểu thức được viết cố định trong code; **name** và **authenticatedTenantId** đi qua resolver ở vai trò **giá trị**.

Cần chú ý:

- **XPathVariableResolver** có thể cho các biến nhiều kiểu dữ liệu; phải xác định kiểu và quy tắc chuyển đổi phù hợp với XPath engine.
- **XPath** và resolver có thể mang trạng thái; không chia sẻ mutable resolver qua nhiều request/tenant nếu API không cam kết thread safety.
- Không đăng ký **XPathFunctionResolver** hoặc các hàm mở rộng nguy hiểm nếu không cần; chức năng mở rộng có thể truy cập tài nguyên khác theo provider.
- Đừng coi việc tạo object XPath là lớp bảo vệ duy nhất; **expression** vẫn phải do server sở hữu.
- Java XPath mặc định thường tập trung vào XPath 1.0; provider thay thế hoặc các thư viện khác có thể hỗ trợ bản XPath khác. Cần test đúng provider/dialect.

### 7.1. XML parser an toàn là một vấn đề khác

Trước khi evaluate XPath, ứng dụng phải parse XML. Nếu XML đến từ nguồn không tin cậy, cần cấu hình để chặn những hành vi như truy cập external DTD/entity hoặc mạng, nếu không cần thiết.

Ví dụ Java DOM có thể cần các cấu hình tương đương:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();

factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl",
    true
);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
    "http://xml.org/sax/features/external-general-entities",
    false
);
factory.setFeature(
    "http://xml.org/sax/features/external-parameter-entities",
    false
);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);

factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

Hỗ trợ feature/attribute phụ thuộc parser và runtime; nếu một biện pháp bắt buộc không được hỗ trợ, **không được âm thầm bỏ qua và parse như bình thường**. Hãy dùng parser phù hợp và fail closed theo chính sách.

**Phân biệt:** XXE là rủi ro của **XML parsing và external resource resolution**. XPath injection là rủi ro khi **dữ liệu trở thành expression**. Có thể xảy ra độc lập hoặc cùng trong một luồng xử lý.

## 8. XPath 1.0 khác XPath 2.0/3.x khi kiểm thử

Một bộ test được viết với giả định của XPath 1.0 không nhất thiết phản ánh cách XPath 2.0, 3.0 hoặc 3.1 xử lý giá trị.

| Chủ đề | Vì sao cần test theo phiên bản/engine |
| --- | --- |
| String literal | XPath 1.0 có quy tắc quote khác với các phiên bản sau |
| Kiểu dữ liệu | XPath 1.0 có conversion giữa string/number/boolean/node-set |
| Sequence | XPath 2.0+ có mô hình sequence và kiểu mạnh hơn |
| Namespace | Prefix và QName cần được bind đúng qua API |
| Function library | Các hàm sẵn có khác nhau theo phiên bản/provider |
| External variable | API bind và kiểu của biến khác nhau |
| Extension functions | Có thể mở rộng khả năng truy cập dữ liệu hoặc tài nguyên |
| Error behavior | Syntax/type errors có thể xuất hiện ở thời điểm compile/evaluate |

Đừng dùng một regex blacklist đơn giản như chặn **or** hoặc **[** để suy đoán khả năng injection trên mọi engine. Cần kiểm tra chính xác **grammar mà engine thực thi** và ranh giới dữ liệu → expression.

### 8.1. XPath 1.0 không có cú pháp backslash escape string như JavaScript

Ví dụ một developer muốn tìm chuỗi chứa dấu nháy đơn, nhưng lại dùng cách nghĩ của JavaScript:

~~~text
Giá trị:
  O'Reilly

Dự định:
  [@name='O\'Reilly']
~~~

Trong XPath 1.0, backslash không được dùng để escape dấu nháy trong string literal theo cách đó. Biểu thức có thể không hợp lệ. Khi thực sự cần tạo literal XPath 1.0 từ một chuỗi chứa cả dấu nháy đơn và kép, người ta có thể phải dùng **concat()** để dựng biểu thức đúng, nhưng đó vẫn là một hoạt động serialization phức tạp.

**Ưu tiên sử dụng biến XPath**. Nếu engine không hỗ trợ binding, phải dùng một bộ tạo literal chuyên biệt cho đúng phiên bản XPath, được kiểm thử cẩn thận; không áp dụng bộ escape SQL, LDAP, HTML hoặc JSON như giải pháp thay thế.

### 8.2. Namespace và attribute path

Giả sử XML dùng namespace:

~~~xml
<d:directory xmlns:d="urn:example:directory">
  <d:account name="alice"/>
</d:directory>
~~~

Biểu thức **/directory/account** có thể không khớp node nào vì phần tử nằm trong namespace. Một test fail do namespace mismatch **không chứng minh input được bảo vệ khỏi injection**.

Cần đăng ký namespace prefix của expression theo cấu hình server, chẳng hạn dùng **NamespaceContext** trong JAXP hoặc map **namespaces** trong lxml. Không để client tự chọn namespace URI, hàm, path hoặc prefix có quyền truy cập ngoài chức năng.

## 9. XQuery injection và external variables

XQuery thường có khả năng xây dựng kết quả, sắp xếp, duyệt nhiều tài liệu hoặc gọi hàm phức tạp. Nếu developer ghép input vào chuỗi XQuery, hậu quả có thể không chỉ là chọn sai node.

Một thiết kế không an toàn về nguyên tắc:

~~~text
queryText =
  "for $a in /directory/account "
  + "where $a/@name = '" + userName + "' "
  + "return $a"
~~~

Giá trị **userName** đang được đưa vào literal của ngôn ngữ XQuery. Nếu có ký tự phá cấu trúc, XQuery parser sẽ nhìn thấy một expression khác.

### 9.1. Tách dữ liệu bằng external variables

Một mẫu XQuery 3.x minh họa:

~~~xquery
declare variable $tenant as xs:string external;
declare variable $name as xs:string external;

for $a in /directory/account
where $a/@tenant = $tenant
  and $a/@name = $name
return
  <account id="{data($a/@id)}"/>
~~~

Ứng dụng phải bind **$tenant** và **$name** bằng API external-variable binding của XQuery engine đang dùng. Không gửi nguyên dữ liệu để thay chỗ text trong chuỗi query trước lúc compile.

**Lưu ý:** cách bind external variables khác nhau giữa BaseX, Saxon, eXist-db và các provider khác. Không giả định cú pháp hoặc API của engine này áp dụng nguyên trạng cho engine khác.

### 9.2. Chặn các đường mở rộng ngữ cảnh

Một XQuery engine có thể hỗ trợ hàm truy cập tài liệu, collection, extension functions hoặc update facilities tùy sản phẩm/cấu hình. Khi user được cung cấp **query text tùy ý**, một whitelist cho giá trị chưa đủ để giới hạn mọi hành vi của engine.

Phòng vệ gồm:

- Chỉ chạy **XQuery template được server quản lý**;
- Bind external variables thay vì ghép expression;
- Kiểm soát **document/collection URI**, namespace và module import;
- Không cấp quyền hoặc extension function không cần thiết;
- Chọn tài khoản database với quyền tối thiểu;
- Giới hạn thời gian, kết quả, bộ nhớ và số yêu cầu đồng thời.

Nếu sản phẩm có chức năng trình biên tập XQuery dành cho chuyên gia, phải xem đó là **ngôn ngữ được thực thi có quyền riêng**, không phải một text field bình thường.

## 10. Phân loại lỗi bằng phản hồi: đúng dữ liệu, lỗi parse hay rò rỉ quyền?

Khi thực hiện kiểm thử trên fixture, hãy phân biệt các kết quả:

| Quan sát | Giải thích có thể | Bước đánh giá |
| --- | --- | --- |
| Input đặc biệt trả rỗng | Có thể được bind đúng, hoặc không khớp | So sánh với input thường và code |
| Input dấu nháy gây syntax error | Có thể có nối chuỗi vào XPath literal | Kiểm tra expression builder và binding |
| Input logic trả thêm account | Có khả năng injection vào predicate | Kiểm tra output oracle và tenant |
| Input hợp lệ trả account tenant khác | Lỗi authorization/query scope | Kiểm tra predicate quyền |
| Input quá dài gây timeout | Vấn đề tài nguyên/chi phí | Hạn mức, profiler, query design |
| Cùng input khác kết quả giữa engine | Khác dialect, namespace hoặc kiểu | Test trên đúng provider/version |
| Parser XML truy cập URI ngoài | Rủi ro XXE hoặc external-resource resolution | Cấu hình XML parser/URI resolver |

Không nhất thiết phải tìm một chuỗi “khai thác thành công” mới xác định có lỗi: **code nối input không tin cậy thành expression** là dấu hiệu cần sửa ngay, kể cả khi fixture cụ thể chưa làm lộ dữ liệu.

### 10.1. Error handling không được trở thành kênh lộ dữ liệu

Không trả nguyên expression XPath/XQuery, XML nội bộ, stack trace hoặc cấu hình engine cho client. Log nên gồm request ID, loại validation error, mã lỗi, template query đã dùng và thời gian xử lý, có chính sách hạn chế PII/secret.

Trong test, có thể quan sát lỗi chi tiết ở môi trường cô lập; production nên map lỗi thành phản hồi an toàn và nhất quán.

## 11. Thêm kiểm tra quyền vào các test payload

Một query được bind đúng vẫn có thể thiếu ràng buộc tenant. Nếu đoạn code chỉ viết:

~~~xpath
/directory/account[@name=$name]
~~~

thì giá trị **carol** có thể tìm thấy entry tenant **t-B** dù user đang ở tenant **t-A**. Đây là **authorization bypass hoặc query-scope bug**, không nhất thiết là XPath injection.

Cần dùng:

~~~xpath
/directory/account[@tenant=$tenant and @name=$name]
~~~

và bảo đảm **tenant** đến từ ngữ cảnh đã xác thực.

### 11.1. Các bất biến cross-tenant cần kiểm tra

- Kết quả của user tenant A không chứa entry tenant B, dù input tên/ID nào.
- Việc thêm điều kiện OR không bỏ ràng buộc tenant.
- Khi filter tùy chọn vắng mặt, tenant vẫn được áp dụng.
- Khi user không có quyền trên attribute, API không trả giá trị attribute đó.
- Một saved XPath filter không thể tự tạo điều kiện truy cập tenant khác.
- Tài khoản/service chạy XPath/XQuery chỉ có quyền cần thiết trên tài liệu/collection.

### 11.2. Test cây điều kiện khi OR/AND kết hợp

Giả sử một tính năng hỗ trợ hai tên:

~~~xpath
/directory/account[@tenant=$tenant
                   and (@name=$name1 or @name=$name2)]
~~~

Ở đây tenant áp dụng cho toàn bộ nhóm OR. Nếu hệ thống tạo:

~~~xpath
/directory/account[(@tenant=$tenant and @name=$name1)
                   or @name=$name2]
~~~

thì nhánh **@name=$name2** có thể trả account tenant B. Cả hai biểu thức đều có thể được tạo với biến được bind an toàn; khác biệt là **lỗi logic phân quyền**.

Vì vậy, test payload phải đi kèm **test cấu trúc predicate** và **test quyền**, không chỉ kiểm tra ký tự đặc biệt.

## 12. Dynamic path, attribute và function: binding giá trị chưa đủ

Một API có thể nhận:

~~~json
{
  "field": "name",
  "operator": "equals",
  "value": "alice"
}
~~~

Nếu client được tự cung cấp một path như **//account/@role** hoặc một expression phức tạp, dữ liệu đã có khả năng điều khiển **cấu trúc truy vấn**.

### 12.1. Dùng allowlist field và operator

Một ánh xạ minh họa:

| Khóa API | XPath do server lựa chọn | Vai trò dữ liệu |
| --- | --- | --- |
| **name** | **@name = $value** | value được bind |
| **department** | **@department = $value** | value được bind |
| **createdBefore** | Biểu thức thời gian được code hỗ trợ | value được parse/bind theo kiểu |
| **role** | Không công bố trong API này | Từ chối |
| **rawXPath** | Không công bố | Từ chối |

Nếu phải dùng nhiều expression template, mỗi template do server định nghĩa và được review riêng. Không dùng một **path = req.body.path** rồi nối thẳng vào expression.

### 12.2. XPath variables không đại diện cho toàn bộ expression

Một variable thường đại diện cho **giá trị**, node hoặc sequence theo cơ chế engine, không phải một chuỗi được tự động phân tích lại thành một đoạn XPath syntax.

Nếu client yêu cầu lựa chọn field, server phải chọn một expression từ allowlist. Không có lý do để nội suy một đoạn **[@field=...]** do client viết chỉ vì phần còn lại dùng biến.

### 12.3. Không cho phép dynamic evaluation từ input

Một số XQuery/XPath provider cung cấp hàm hoặc extension để đánh giá một chuỗi như truy vấn mới. Nếu chuỗi này đến từ request hoặc saved configuration không tin cậy, rủi ro injection quay trở lại tại điểm **dynamic evaluation**, dù outer query đã bind giá trị đúng.

Khi review, cần tìm cả những đường **eval/execute/query-from-string** bên ngoài API evaluate ban đầu.

## 13. Hiệu năng và độ phức tạp biểu thức

XPath/XQuery có thể phải duyệt nhiều node, đánh giá nhiều predicate hoặc chạy function trên tập dữ liệu lớn. Khi người dùng kiểm soát grammar hoặc tập dữ liệu, có thể xuất hiện chi phí ngoài dự kiến.

Các lớp giới hạn cần xét:

| Nguồn chi phí | Ví dụ | Kiểm soát |
| --- | --- | --- |
| Input request | Chuỗi hoặc JSON quá lớn | Byte limit, schema, depth |
| Expression | Predicate dài, nhiều nhánh, recursion | Template cố định, DSL giới hạn |
| XML document | XML rất lớn, nhiều node | Giới hạn parse/memory, streaming khi phù hợp |
| External resources | DTD, URI resolver, document() | Tắt hoặc allowlist tài nguyên |
| XQuery features | Collection lookup, extension function | Quyền tối thiểu, giới hạn engine |
| Kết quả | Trả toàn bộ node/thuộc tính | Limit, projection, phân trang |
| Đồng thời | Nhiều request tìm kiếm | Rate limit, concurrency, timeout |

Với XPath 1.0 engine trong bộ nhớ, không phải thư viện nào cũng có cơ chế cancel/time limit an toàn. Nếu xử lý XML hoặc expression không tin cậy với khả năng tốn tài nguyên, cần kiến trúc cô lập, quota và giám sát phù hợp; **đừng hứa rằng chỉ đặt timeout ở HTTP layer sẽ ngắt mọi phép đánh giá CPU-intensive**.

Chương trình quản lý dữ liệu XML lớn có thể cần chuyển sang XPath/XQuery engine hỗ trợ giới hạn ở tầng truy vấn hoặc chọn chiến lược xử lý khác.

## 14. Ma trận test XPath payload cho QA

Dưới đây là bộ ca kiểm thử có thể đưa vào test suite. Trong mọi trường hợp, sử dụng **fixture và danh tính thử nghiệm do bạn kiểm soát**.

| ID | Nhóm | Input / tình huống | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| XP-01 | Happy path | name=alice, tenant=t-A | Trả duy nhất A1 |
| XP-02 | Không khớp | name=not-found | Trả danh sách rỗng |
| XP-03 | Dấu nháy đơn | name=O'Reilly | Được coi là literal, không lỗi XPath syntax |
| XP-04 | Dấu nháy kép | name=He said "hello" | Được coi là literal |
| XP-05 | Hai kiểu nháy | name=a'b"c | Không phá expression |
| XP-06 | Boolean payload | name=' or '1'='1 | Rỗng; không trả A2 hoặc B1 |
| XP-07 | Boolean false | name=' and '1'='2 | Không đổi ngữ nghĩa ngoài literal |
| XP-08 | XPath path | name chứa **//**, **..**, **@** | Không đổi path |
| XP-09 | Predicate chars | name chứa **[**, **]**, **(**, **)** | Không đổi predicate |
| XP-10 | Operator chars | name chứa **|**, **=**, **\*** | Không đổi operator |
| XP-11 | Input rỗng | name="" hoặc chỉ khoảng trắng | Theo contract: từ chối hoặc tìm literal có chủ đích |
| XP-12 | Sai kiểu | name là object/array/null | Schema xử lý đúng, không truyền nhầm vào expression |
| XP-13 | Unicode | Tiếng Việt, emoji, chuỗi kết hợp | Tìm theo policy Unicode đã công bố |
| XP-14 | Tên dài | Vượt giới hạn | Từ chối trước evaluation |
| XP-15 | Trường động | field=role hoặc rawXPath | Từ chối nếu ngoài allowlist |
| XP-16 | Cross-tenant | name=carol, tenant auth t-A | Không trả B1 |
| XP-17 | OR grouping | Hai name hợp lệ, một ở tenant B | Điều kiện tenant áp dụng cả hai nhánh |
| XP-18 | Namespace | XML có namespace và expression tương ứng | Query khớp đúng theo namespace map |
| XP-19 | Engine mismatch | XPath 1.0 vs engine 2.0/3.x | Test riêng theo engine, không suy luận chéo |
| XP-20 | XQuery external variable | name có dấu nháy/toán tử | Vẫn được bind như dữ liệu |
| XP-21 | Saved filter | Cấu hình lưu trước có expression field | Revalidate; không chạy raw expression |
| XP-22 | XML parser | XML chứa DTD/external entity | Chặn theo chính sách parser |
| XP-23 | Lỗi evaluate | Biểu thức bị lỗi do code/config | Không phơi lộ expression hoặc stack trace cho client |
| XP-24 | Nhiều request | Tải truy vấn liên tục | Rate limit, quota, timeout phù hợp |

### 14.1. Chọn oracle cho từng loại test

**Test tính đúng:** So sánh danh sách ID trả về với tập ID kỳ vọng từ fixture.

**Test injection:** Một giá trị có ý nghĩa logic trong XPath phải cho kết quả **như một chuỗi literal**, không phải thay đổi predicate. Nếu trả nhiều node hơn, điều tra ranh giới nối chuỗi.

**Test authorization:** Không trả entry hoặc attribute ngoài quyền của principal kiểm thử, bất kể payload.

**Test lỗi:** Parse/evaluate failure được xử lý nhất quán, không trả thông tin nhạy cảm.

**Test tài nguyên:** Đo thời gian, CPU, bộ nhớ và kích thước kết quả; tránh chạy payload nặng trong production.

### 14.2. Một số bất biến nên kiểm tra bằng property-based testing

Với các string hợp lệ ngẫu nhiên **s**:

- Kết quả truy vấn có binding phải là những node có attribute **name đúng bằng s** theo quy tắc so sánh của engine.
- Không node nào ngoài tenant được cấp quyền xuất hiện.
- Số kết quả không vượt giới hạn đã công bố.
- Không string nào làm xuất hiện operator/path/function mới trong biểu thức do server biên soạn.
- Tên thuộc tính và expression template được chọn chỉ từ allowlist.

Fuzzing rất hữu ích nhưng không thay thế việc xem lại source code của expression builder và tính đúng của authorization.

## 15. Quy trình thực hiện kiểm thử an toàn

### Bước 1: xác định phạm vi được phép

Chỉ kiểm thử trên XML fixture, cơ sở dữ liệu test hoặc hệ thống mà bạn có quyền đánh giá. Xác định rõ endpoint, data set, các quyền user thử nghiệm và giới hạn tài nguyên trước khi chạy payload.

### Bước 2: ghi nhận expected behavior

Ví dụ **tenant t-A + name alice → [A1]**, **tenant t-A + name carol → []**. Thiết lập oracle trước khi thay đổi input giúp tránh nhầm kết quả rộng do thiết kế nghiệp vụ với injection.

### Bước 3: kiểm tra schema và đường đi dữ liệu

Xác định request field có đúng kiểu string, length limit, enum, và có được bind ở sink không. Truy vết mọi bước transform như URL/JSON decode, Unicode normalization, saved filter load, expression formatting.

### Bước 4: dùng payload tối thiểu, không phá hoại

Bắt đầu bằng quote, path metacharacter và boolean test trên fixture nhỏ. Không dùng các biểu thức truy cập file/URI nội bộ hoặc các chức năng làm thay đổi dữ liệu để “chứng minh” lỗ hổng.

### Bước 5: so sánh hành vi với oracle

Ghi input, vai trò/tài khoản kiểm thử, XML fixture version, template query, engine/version, response và các số đo chi phí. Không lưu nguyên dữ liệu nhạy cảm vào log.

### Bước 6: khắc phục gốc

Đổi từ string concatenation sang **XPath/XQuery variables**, chuyển path/operator về allowlist của server, và giữ điều kiện tenant/owner độc lập với input. Cấu hình XML parser, resolver và quyền engine đúng phạm vi.

### Bước 7: bổ sung regression test

Giữ bộ test cho dấu nháy, toán tử, cross-tenant, null/sai kiểu, namespace và timeout trong CI. Khi đổi provider XPath/XQuery, chạy lại trên engine mới vì grammar và hành vi có thể khác.

## 16. Các sai lầm thường gặp

### “Chỉ cần cấm dấu nháy”

Không đủ và dễ chặn dữ liệu hợp lệ. Lỗi gốc là **nối dữ liệu thành biểu thức**. Biến XPath tách dữ liệu ra khỏi grammar đúng hơn.

### “XML đã được parse an toàn nên XPath cũng an toàn”

Sai. XXE và XPath injection nằm ở hai bước khác nhau. Parser an toàn không ngăn code ghép string vào XPath expression.

### “Biểu thức XPath không có quyền ghi nên không nguy hiểm”

Truy vấn chỉ đọc vẫn có thể làm lộ node/attribute, vượt tenant, tạo tải lớn hoặc trả thông tin lỗi. Một số XQuery engine còn có extension/update facility tùy cấu hình.

### “Chỉ thử payload phổ biến rồi kết luận đã chống injection”

Một bộ payload cố định có thể bỏ sót biến thể encoding, kiểu dữ liệu, namespace hoặc đường xử lý saved filter. Cần test **bất biến cấu trúc** và review code của sink.

### “Chỉ bind name, còn tenant lấy từ request”

Binding giữ giá trị là dữ liệu, nhưng không chứng minh tenant thuộc quyền người gọi. Tenant phải được xác lập và kiểm tra bằng identity đáng tin cậy.

### “Dùng escape SQL hoặc LDAP là xử lý được XPath”

Không đúng. Mỗi ngôn ngữ có grammar riêng. XPath 1.0 còn không dùng backslash để escape string literal theo cách một số ngôn ngữ khác làm.

### “Một syntax error chứng minh chắc chắn dữ liệu đã bị đánh cắp”

Không đúng. Syntax error chỉ là một quan sát. Cần fixture, oracle, kiểm tra data flow và xác nhận không có truy vấn ngoài quyền trước khi kết luận tác động.

### “Đã dùng variable resolver thì có thể cho client chọn XPath function”

Không nên. Variable resolver bảo vệ **giá trị**, không kiểm soát toàn bộ grammar. Nếu client chọn function/path/operator, cần allowlist và quyền tương ứng.

### “Một query trong database là trusted vì đã lưu từ trước”

Saved XPath/XQuery expression có thể do user hoặc partner tạo. Nếu consumer sau này biên dịch lại chuỗi đó, đây là rủi ro second-order injection. Phải revalidate và biên dịch từ cấu trúc do server sở hữu.

## 17. Checklist review và kiểm thử

- [ ] Mỗi chức năng có XML fixture và expected result rõ ràng.
- [ ] Các giá trị đầu vào đi qua schema: kiểu, NULL, độ dài, enum và format.
- [ ] Không nối input không tin cậy vào XPath/XQuery expression string.
- [ ] Dùng XPath variables hoặc XQuery external variables theo API engine thực tế.
- [ ] Tên node/attribute, path, operator, function và query template thuộc allowlist.
- [ ] Tenant/owner/role lấy từ ngữ cảnh đã xác thực, không tin request tự khai báo.
- [ ] Điều kiện quyền áp dụng cho toàn bộ cây predicate, kể cả nhánh OR.
- [ ] XML parser chặn external DTD/entity hoặc resolver không cần thiết.
- [ ] Namespace, type coercion và literal semantics được kiểm tra trên đúng XPath/XQuery engine.
- [ ] Dynamic evaluation, extension functions và truy cập document/collection được giới hạn.
- [ ] Có hạn mức XML size, kết quả, thời gian, CPU/bộ nhớ và concurrency phù hợp.
- [ ] Error handling không làm lộ XML, biểu thức, filesystem path hay stack trace.
- [ ] Có test dấu nháy, boolean predicate, path metacharacter, sai kiểu và Unicode.
- [ ] Có test cross-tenant, saved expression và side effect khi XQuery có update extension.
- [ ] Regression test chạy lại khi nâng cấp parser, XPath provider hoặc XQuery engine.

## 18. Câu hỏi tự đánh giá

**Câu 1.** Vì sao một chuỗi JSON hợp lệ như **O'Reilly** vẫn có thể làm lỗi XPath?

**Trả lời:** JSON parser chỉ bảo đảm chuỗi JSON hợp lệ. Nếu ứng dụng nối chuỗi đã parse vào XPath literal dùng dấu nháy đơn, dấu nháy trong giá trị có thể kết thúc literal của XPath. Dùng XPath variable thay vì nội suy string.

**Câu 2.** Một payload boolean khiến query từ một kết quả chuyển thành nhiều account trên XML fixture. Điều gì cần kiểm tra tiếp?

**Trả lời:** Kiểm tra expression builder có nối input không, so sánh ID với oracle, xác định tenant restriction có bị phá, rồi sửa bằng variable binding và kiểm thử lại. Không tự suy luận đã khai thác dữ liệu production từ một lỗi trên fixture.

**Câu 3.** Vì sao dùng XPathVariableResolver không tự sửa lỗi thiếu tenant predicate?

**Trả lời:** Variable resolver chỉ giữ input ở vai trò dữ liệu. Nó không tự thêm điều kiện authorization. Query vẫn phải chứa ràng buộc tenant/owner do server quyết định.

**Câu 4.** Khi API cho client chọn field **role** hoặc truyền nguyên XPath path, rủi ro còn lại dù value đã được bind là gì?

**Trả lời:** Client có thể điều khiển cấu trúc truy vấn hoặc chọn field nhạy cảm. Cần map field/operator/path sang một tập được phép, kiểm tra quyền và giới hạn độ phức tạp.

**Câu 5.** XPath injection khác XXE như thế nào?

**Trả lời:** XPath injection xảy ra khi dữ liệu trở thành cú pháp biểu thức truy vấn. XXE xảy ra khi parser xử lý external entity/DTD và có thể truy cập tài nguyên ngoài ý định. Chúng cần những biện pháp bảo vệ độc lập.

**Câu 6.** Vì sao không nên chỉ test XPath bằng một engine khác với production?

**Trả lời:** XPath 1.0, 2.0 và 3.x có khác biệt về grammar, kiểu dữ liệu, hàm và cách xử lý lỗi. Provider cũng có extensions riêng. Kết quả phải được xác nhận ở môi trường thực thi tương ứng.

**Câu 7.** Một saved XQuery filter được lưu bằng prepared statement ở database. Khi job sau đọc ra và compile trực tiếp, còn rủi ro không?

**Trả lời:** Có. Lưu dữ liệu an toàn không khiến chuỗi expression trở thành trusted source. Việc compile lần sau có thể tạo second-order injection; cần bind variables, dùng template/DSL có kiểm soát và áp dụng quyền.

**Câu 8.** Có phải chuỗi chứa dấu nháy hoặc ký tự XPath đặc biệt luôn phải bị chặn?

**Trả lời:** Không. Chúng có thể là dữ liệu hợp lệ. Nếu nghiệp vụ cho phép, hãy nhận đúng kiểu và bind như giá trị. Chỉ từ chối khi vi phạm hợp đồng nghiệp vụ, không phải vì đơn thuần là ký tự cú pháp.

**Câu 9.** Vì sao một query được bind hoàn toàn vẫn cần giới hạn tài nguyên?

**Trả lời:** Bind ngăn input thay đổi grammar, nhưng XML lớn, cấu trúc truy vấn phức tạp hoặc lượng kết quả lớn vẫn có thể tiêu hao CPU/bộ nhớ. Cần thiết kế query phù hợp và áp dụng limit/quota theo engine.

## Kết luận

**Test XPath payload nhằm chứng minh dữ liệu không tin cậy không được diễn giải thành cú pháp XPath/XQuery và không thể phá ràng buộc quyền.** Kiểm thử hiệu quả cần fixture nhỏ, oracle rõ, ca kiểm tra dấu nháy/toán tử/path, kết quả cross-tenant và test trên đúng engine thực thi. Cách khắc phục gốc là dùng **XPath variables/XQuery external variables**, giữ path/function/operator trong allowlist của server và tách validation, authorization, XML parser security cùng giới hạn tài nguyên thành các lớp độc lập.
