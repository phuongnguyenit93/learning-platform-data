# Parameterized XPath: truyền giá trị qua biến thay vì ghép cú pháp truy vấn

> **Chương:** XPath và XQuery  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Trọng tâm:** Viết biểu thức XPath cố định, bind dữ liệu không tin cậy vào biến/tham số bằng API của XPath engine; bảo vệ thêm parser XML, quyền truy cập, namespace và những điểm dùng dữ liệu phía sau.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Mô tả XPath injection xảy ra khi **giá trị không tin cậy bị nối thành nguồn XPath**, và cách nó khác với XML External Entity (XXE).
2. Giải thích vì sao **variable binding/parameterized XPath** giữ nguyên cấu trúc truy vấn, kể cả giá trị chứa dấu nháy, toán tử hoặc dấu ngoặc.
3. Viết truy vấn an toàn bằng **Python lxml với XPath variables** và **Java JAXP với `XPathVariableResolver`**.
4. Biết xử lý trường hợp engine không hỗ trợ biến, trường hợp cần tên phần tử/thuộc tính động, và phân biệt **XPath 1.0** với **XPath 2.0/3.x, XQuery**.
5. Kiểm tra quyền, namespace, kiểu dữ liệu, XML parser, tài nguyên ngoài và số lượng node trước khi sử dụng kết quả.
6. Thiết kế kiểm thử về injection, truy vấn sai kiểu, phạm vi tenant, đầu vào Unicode và các bước xử lý XML kế tiếp.

## 1. XPath là gì và giá trị nào thường động?

**XPath (XML Path Language)** là ngôn ngữ chọn node hoặc tính biểu thức trên một tài liệu XML. XPath được sử dụng với XML trong DOM, cấu hình, SOAP, XML database, xử lý tài liệu và nhiều ứng dụng tích hợp.

Ví dụ tài liệu:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<directory>
  <user uid="mai" tenant="t-a" active="true">
    <displayName>Mai</displayName>
  </user>
  <user uid="nam" tenant="t-b" active="true">
    <displayName>Nam</displayName>
  </user>
</directory>
```

Nếu cần lấy người dùng có `uid` bằng `mai`, ứng dụng có thể dùng một biểu thức XPath:

```xpath
/directory/user[@uid='mai']
```

Các thành phần khác nhau về vai trò:

- `/directory/user` là **đường dẫn/cấu trúc** mà ứng dụng chọn.
- `@uid` là tên thuộc tính cố định.
- `=` và dấu ngoặc `[ ... ]` là cú pháp điều kiện XPath.
- `'mai'` là **literal value** trong biểu thức.

Với ứng dụng thực, người dùng có thể nhập một `uid` khác. Nhu cầu chính đáng là **thay giá trị so sánh**, không phải cho phép họ đổi phần đường dẫn, predicate hoặc operator.

**Parameterized XPath** giải quyết đúng ranh giới đó: biểu thức chứa **biến XPath** và giá trị được cung cấp riêng qua API, ví dụ:

```xpath
/directory/user[@uid = $wantedUid]
```

`$wantedUid` là một **variable reference trong ngôn ngữ XPath**, không phải chuỗi được thay thủ công bằng phép nối. Khi engine hỗ trợ bind biến, input được chuyển thành một **giá trị được định kiểu** cho biểu thức đã biên dịch.

## 2. XPath injection xảy ra ở đâu?

### 2.1. Mẫu nối chuỗi nguy hiểm

```python
# KHÔNG AN TOÀN: raw_uid đến từ request hoặc nguồn bên ngoài.
expression = "/directory/user[@uid='" + raw_uid + "']"
matches = root.xpath(expression)
```

Nếu `raw_uid` chứa ký tự có ý nghĩa với XPath, nó có thể phá ranh giới của string literal ban đầu.

Một ví dụ ngắn trong tài liệu kiểm thử được phép:

```text
raw_uid:        ' or '1'='1
XPath tạo ra:   /directory/user[@uid='' or '1'='1']
```

Biểu thức mới chứa điều kiện OR luôn đúng trong XPath 1.0, vì phép so sánh hai string literal `'1'='1'` là true. Khi áp dụng lên tài liệu mẫu, nó có thể chọn nhiều `user` thay vì chỉ một UID cụ thể.

**Lưu ý:** khả năng bị khai thác thực tế còn phụ thuộc cú pháp nối quanh input, engine XPath, dữ liệu, quyền và cách ứng dụng dùng node trả về. Đây là ví dụ giải thích nguyên nhân, không phải chứng minh rằng một payload duy nhất hoạt động ở mọi ứng dụng.

### 2.2. Tại sao lỗi có thể nghiêm trọng?

Nếu kết quả XPath được dùng để:

- Quyết định người dùng nào được đăng nhập.
- Chọn bản ghi XML đại diện cho đơn hàng, tài khoản hoặc chứng từ.
- Trích xuất field để ghi lại vào hệ thống khác.
- Kiểm tra một điều kiện phân quyền.
- Tính tổng số node/giá trị trong tài liệu nhạy cảm.

…thì một biểu thức bị sửa có thể dẫn đến **đọc sai node, bỏ qua điều kiện dự kiến, lộ dữ liệu hoặc xử lý sai quyền**.

Một ứng dụng đặc biệt nguy hiểm nếu làm như sau: “Nếu XPath tìm thấy ít nhất một node thì coi người gửi đã được xác thực”. Tìm thấy một entry XML không tương đương xác minh danh tính, mật khẩu, chứng thư hay token của người gọi.

### 2.3. XPath injection khác XXE

| Chủ đề | Điểm bị ảnh hưởng | Phòng vệ chính |
|---|---|---|
| **XPath injection** | Biểu thức truy vấn được dựng từ input | Bind biến XPath, biểu thức cố định, allowlist cấu trúc. |
| **XXE/entity expansion** | XML parser khi đọc tài liệu và giải quyết DTD/entity | Khóa DTD, external entity, tải tài nguyên ngoài, đặt giới hạn. |
| **XQuery injection** | Nguồn XQuery hoặc biểu thức XQuery động | Bind external variable; không ghép source XQuery. |
| **XSLT injection/unsafe transform** | Stylesheet/source hoặc extension/tài nguyên ngoài | Không tin stylesheet bên ngoài, hạn chế extension và quyền. |
| **Authorization** | Quyết định ai được dùng hoặc sửa node nào | Xác thực chủ thể và kiểm tra quyền theo tài nguyên. |

Một truy vấn XPath đã bind giá trị **không tự làm an toàn file XML được parse**, và một XML parser đã khóa XXE **không tự làm an toàn phép nối chuỗi XPath**. Cần xử lý cả hai ranh giới.

## 3. Nguyên tắc cốt lõi của parameterized XPath

Hãy so sánh hai luồng:

```mermaid
flowchart TD
  U["uid từ request"] --> V["Parse + validate theo hợp đồng"]
  V --> Q{"Xây XPath bằng cách nào?"}
  Q -->|Nối chuỗi uid| T["uid trở thành text trong nguồn XPath"]
  T --> I["Nguy cơ XPath injection"]
  Q -->|Bind biến| F["Nguồn XPath do ứng dụng định nghĩa"]
  V --> P["Giá trị bind có kiểu"]
  F --> E["XPath evaluator"]
  P --> E
  E --> R["Node/result theo expression cố định"]
  R --> A["Kiểm tra quyền và sử dụng an toàn"]
```

**Bất biến cần có:** thay `uid` từ `mai` sang `O'Neil`, `"team (blue)"` hoặc một chuỗi giống cú pháp XPath **không làm thay đổi parse tree của biểu thức**. Chỉ giá trị mà biểu thức so sánh thay đổi.

Tương tự prepared statements ở SQL:

- Phần **cú pháp/đường dẫn/predicate** do application định nghĩa.
- Phần **giá trị bên ngoài** được bind qua API có hợp đồng rõ.
- Tên thuộc tính, namespace, axis, tên hàm hoặc cả một biểu thức không được xem là giá trị scalar có thể thay thế bằng bind parameter.

Một số engine cung cấp API bind biến trực tiếp, số khác chỉ hỗ trợ subset XPath hoặc hàm evaluate nhận nguyên biểu thức. **Không nên giả định mọi thư viện gọi là XPath đều có parameter binding.**

## 4. Python lxml: XPath variables trong biểu thức cố định

Thư viện `lxml.etree` hỗ trợ compiled XPath và truyền các biến bằng keyword arguments lúc đánh giá biểu thức.

Giả sử tài liệu XML **đã được parse an toàn** và ứng dụng cần tìm một entry có UID bằng giá trị request, thuộc tenant mà người gọi có quyền.

```python
from lxml import etree

FIND_USER = etree.XPath(
    "/directory/user[@uid = $wanted_uid "
    "and @tenant = $tenant "
    "and @active = 'true']"
)

def select_user(root, raw_uid: object, verified_tenant: str):
    if not isinstance(raw_uid, str):
        raise ValueError("uid must be a string")
    if not 1 <= len(raw_uid) <= 64:
        raise ValueError("uid length is outside policy")

    if not verified_tenant:
        raise ValueError("missing verified tenant context")

    matches = FIND_USER(
        root,
        wanted_uid=raw_uid,
        tenant=verified_tenant,
    )

    # Không tùy ý lấy node đầu nếu hợp đồng yêu cầu duy nhất một UID.
    if len(matches) != 1:
        return None

    return matches[0]
```

### Tại sao an toàn hơn nối chuỗi?

1. `FIND_USER` là **biểu thức cố định** được ứng dụng biên dịch. Input không đi vào source của biểu thức.
2. `wanted_uid=raw_uid` truyền một giá trị biến XPath; dấu nháy hoặc các ký tự khác trong UID không đóng/mở literal của biểu thức.
3. `tenant` cũng là biến, nhưng giá trị phải đến từ **ngữ cảnh đã được xác minh**, không tự lấy từ request body của người dùng.
4. `@active = 'true'` là quy tắc do server chọn, không phải một lựa chọn tùy ý của client.
5. Trường hợp kết quả không có node hoặc nhiều node được xử lý rõ; không mặc định “có một kết quả bất kỳ là đúng danh tính”.

**Giới hạn:** điều kiện tenant trong một XML document chỉ có giá trị bảo vệ nếu thuộc tính tenant của XML là dữ liệu đáng tin trong mô hình hệ thống. Nếu client được tự tạo file XML và gắn `tenant="t-a"`, điều kiện XPath đó không thay server-side authorization trên đối tượng thật.

### 4.1. Kiểm thử với dữ liệu có dấu nháy

```python
xml = b"""
<directory>
  <user uid="O'Neil" tenant="t-a" active="true"/>
  <user uid="mai" tenant="t-a" active="true"/>
</directory>
"""

# Mã minh họa cục bộ; với XML không tin cậy dùng parser bảo vệ ở mục 8.
root = etree.fromstring(xml)

assert len(FIND_USER(root, wanted_uid="O'Neil", tenant="t-a")) == 1
assert len(FIND_USER(root, wanted_uid="' or '1'='1", tenant="t-a")) == 0
```

Cùng một XPath source được dùng cho cả hai giá trị. Chuỗi trông giống mảnh biểu thức trong tham số thứ hai chỉ được so sánh như **string**, không thay phép so sánh thành OR.

### 4.2. Dùng root.xpath với biến

```python
matches = root.xpath(
    "./user[@uid = $wanted_uid]",
    wanted_uid=raw_uid,
)
```

Đây cũng là cách dùng biến hợp lệ trong `lxml`. Với biểu thức được sử dụng lặp lại, compiled `etree.XPath` có thể giúp code rõ ràng, giảm nguy cơ mỗi nhánh tự xây chuỗi query theo cách khác nhau.

**Không áp dụng nguyên văn tham số keyword cho thư viện khác**: `xml.etree.ElementTree` chuẩn của Python chỉ hỗ trợ một tập con XPath và không cung cấp cùng API biến như lxml. Nếu chọn engine khác, cần xác nhận khả năng bind biến theo tài liệu chính thức của engine đó.

## 5. Java JAXP: `XPathVariableResolver`

Trong Java, API `javax.xml.xpath` hỗ trợ **`XPathVariableResolver`**. Thay vì đưa raw input vào nguồn expression, ứng dụng khai báo biến trong XPath rồi định nghĩa cách resolve biến khi đánh giá.

### 5.1. Mã Java minh họa đầy đủ

```java
import java.util.Map;
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathExpressionException;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class SafeXPathSearch {
    private SafeXPathSearch() {}

    public static NodeList findUser(
        Document safelyParsedDocument,
        String uid,
        String verifiedTenant
    ) throws XPathExpressionException {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }
        if (verifiedTenant == null || verifiedTenant.isBlank()) {
            throw new IllegalArgumentException("Unverified tenant");
        }

        Map<QName, Object> values = Map.of(
            new QName("wantedUid"), uid,
            new QName("tenant"), verifiedTenant
        );

        XPath xpath = XPathFactory.newInstance().newXPath();

        // Biến chỉ lấy từ map do code định nghĩa.
        xpath.setXPathVariableResolver(name -> {
            Object value = values.get(name);
            if (value == null) {
                throw new IllegalArgumentException(
                    "Unexpected XPath variable: " + name
                );
            }
            return value;
        });

        XPathExpression expression = xpath.compile(
            "/directory/user[@uid = $wantedUid " +
            "and @tenant = $tenant " +
            "and @active = 'true']"
        );

        return (NodeList) expression.evaluate(
            safelyParsedDocument,
            XPathConstants.NODESET
        );
    }
}
```

Ở đây, `new QName("wantedUid")` là tên biến XPath không có namespace. Với biểu thức sử dụng prefix/namespaced variables, tên biến và namespace resolver phải được định nghĩa tương ứng. `uid` được trả về dưới dạng Java `String` để XPath engine sử dụng như **giá trị string**.

**Lưu ý về vòng đời:** `XPath`, variable resolver, compiled expression và DOM có thể có trạng thái hoặc điều kiện thread safety phụ thuộc implementation. Không dùng chung một instance có resolver thay đổi qua nhiều request/thread nếu không có bảo đảm thread-safe rõ ràng; mẫu trên tạo phạm vi riêng cho mỗi lượt gọi.

### 5.2. Vì sao không tự thay `$wantedUid` trong string?

Sai lầm phổ biến:

```java
// KHÔNG AN TOÀN: đây là thay text thủ công, không phải bind.
String expression =
    "/directory/user[@uid='" + requestUid + "']";
```

Hoặc:

```java
// Sai ý tưởng: dùng String.replace rồi gọi compile.
String expression = TEMPLATE.replace(
    "$wantedUid", requestUid
);
```

Trong hai trường hợp, `requestUid` trở thành **nguồn biểu thức XPath** trước khi engine parse. API parameterization yêu cầu có **variable reference vẫn hiện diện trong expression** và resolver cung cấp giá trị ở bước evaluation.

### 5.3. Kết quả nhiều node, kiểu dữ liệu và quyền

JAXP `XPathConstants.NODESET` trả tập node, còn `XPathConstants.STRING`, `NUMBER`, `BOOLEAN` cho những kiểu kết quả khác. Chọn kiểu trả về phù hợp thay vì ép string tùy tiện.

Nếu nghiệp vụ mong đúng một user, hãy kiểm tra `NodeList.getLength() == 1`. XPath chọn node chỉ xác định **node nào khớp biểu thức**, không chứng minh người gọi có quyền đăng nhập, xem thuộc tính nhạy cảm hay cập nhật entity tương ứng.

## 6. XPath 1.0: biến không chỉ dùng cho chuỗi

XPath 1.0 có các kiểu dữ liệu cốt lõi: **node-set, boolean, number và string**. Khi engine hỗ trợ bind biến, giá trị biến được dùng theo quy tắc chuyển kiểu của ngôn ngữ.

Ví dụ:

```xpath
/directory/user[@age >= $minimumAge]
```

Biến `$minimumAge` cần được kiểm tra là số phù hợp trước khi bind. Nếu frontend gửi `"18"` là string nhưng backend mong number, cần parse/chuyển đổi rõ ràng tại boundary, tránh ngộ nhận rằng mọi engine chuyển kiểu giống hệt nhau.

Một số điều cần chú ý:

- XPath 1.0 dùng số kiểu double; các bài toán ID lớn hoặc tiền tệ có thể gặp vấn đề độ chính xác nếu xử lý như số floating point.
- So sánh node-set với scalar có ngữ nghĩa khác so sánh hai scalar; cần hiểu biểu thức thực sự làm gì, không chỉ quan sát vài kết quả test.
- Dấu `=` trong XPath 1.0 có ngữ nghĩa so sánh theo loại giá trị; không tự suy ra đây là phép so sánh chuỗi case-insensitive.
- Giới hạn số node, độ sâu, thời gian và dữ liệu được phép đọc vẫn quan trọng dù không có injection.

### Ví dụ Boolean filter cố định

```xpath
count(/directory/user[@active = 'true' and @tenant = $tenant]) > 0
```

Ứng dụng có thể bind `$tenant` làm string, nhưng kết quả `true` chỉ thể hiện có node phù hợp **trong tài liệu đó**. Nó không thay việc xác thực người dùng; nếu XML là file do bên ngoài gửi, đối phương có thể tự tạo dữ liệu khiến count dương.

## 7. Tên phần tử, thuộc tính và cấu trúc XPath động

**Variable binding chủ yếu bảo vệ các vị trí giá trị**, không cho phép biến tự động thay tên node, axis, predicate hoặc operator trong nguồn XPath.

Ví dụ không nên làm:

```python
# KHÔNG AN TOÀN: field/path do client điều khiển trở thành XPath.
expression = "/directory/user[@" + requested_field + "=$value]"
matches = root.xpath(expression, value=raw_value)
```

Dù `raw_value` đã được bind, `requested_field` vẫn trực tiếp ảnh hưởng cấu trúc XPath. Tùy tên field và cách ghép, đây có thể là injection hoặc ít nhất là quyền truy vấn field không được phép.

### Giải pháp: chọn giữa các biểu thức cố định

```python
from lxml import etree

LOOKUP = {
    "uid": etree.XPath("/directory/user[@uid=$needle]"),
    "email": etree.XPath("/directory/user[@mail=$needle]"),
}

def search(root, raw_field: object, raw_value: object):
    if not isinstance(raw_field, str) or raw_field not in LOOKUP:
        raise ValueError("Unsupported lookup field")
    if not isinstance(raw_value, str) or len(raw_value) > 128:
        raise ValueError("Invalid lookup value")

    return LOOKUP[raw_field](root, needle=raw_value)
```

`raw_field` chỉ chọn một key trong allowlist. Cả hai XPath expression được định nghĩa sẵn. Cách này đặc biệt phù hợp nếu số loại tra cứu ít và cấu trúc dữ liệu cố định.

Một lựa chọn khác là API duyệt XML/DOM hoặc builder tạo expression từ **các node cấu trúc đã kiểm tra**, nhưng phải chứng minh builder xử lý tên/namespace và dữ liệu đúng ngữ cảnh. Không tự ghép một expression phức tạp từ các mảnh tùy ý của client.

### 7.1. Chú ý namespace

Trong XML, namespace URI mới là phần quan trọng của tên phần tử, không phải prefix xuất hiện trong tài liệu. Ví dụ:

```xml
<d:directory xmlns:d="urn:example:directory">
  <d:user uid="mai" tenant="t-a"/>
</d:directory>
```

Dùng lxml với namespace mapping do ứng dụng quyết định:

```python
from lxml import etree

namespaces = {"d": "urn:example:directory"}
lookup = etree.XPath(
    "/d:directory/d:user[@uid=$wanted_uid]",
    namespaces=namespaces,
)

matches = lookup(root, wanted_uid="mai")
```

`uid` trong ví dụ là **attribute không có namespace**. Với XML default namespace, namespace mặc định áp dụng cho **tên phần tử**, không tự áp dụng cho attribute không có prefix. Kiểm tra chính xác schema và namespace URI của tài liệu.

Nếu client tự chọn prefix, namespace URI hoặc sử dụng `local-name()` để bỏ qua namespace một cách tùy tiện, ứng dụng có thể match sai phần tử trong những tài liệu có nhiều namespace. Namespace mapping trong biểu thức phải do code/schema đáng tin cậy xác định.

## 8. XML parser phải an toàn trước khi XPath được đánh giá

Parameterized XPath xử lý **biểu thức truy vấn**. Nếu tài liệu XML đến từ nguồn không tin cậy, parser lại là một ranh giới độc lập với nguy cơ **XXE, DTD, entity expansion, XInclude và DoS**.

### 8.1. Python lxml: parser hạn chế tính năng

```python
from lxml import etree

MAX_XML_BYTES = 64 * 1024

def parse_untrusted_directory(raw_xml: bytes):
    if not isinstance(raw_xml, bytes):
        raise ValueError("XML must be bytes")
    if len(raw_xml) > MAX_XML_BYTES:
        raise ValueError("XML exceeds policy limit")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
    )

    root = etree.fromstring(raw_xml, parser=parser)

    # Chính sách ứng dụng: hoàn toàn không nhận DOCTYPE.
    if root.getroottree().docinfo.doctype:
        raise ValueError("DOCTYPE is not allowed")

    return root
```

**Phạm vi bảo vệ cần hiểu đúng:**

- `resolve_entities=False` tránh parser tự thay entity reference thành nội dung đã mở rộng theo cách gây nguy hiểm.
- `load_dtd=False` không chủ động tải DTD; `no_network=True` hạn chế truy cập mạng từ parser.
- **Chỉ `no_network=True` không phải cơ chế ngăn mọi truy cập file cục bộ.** Các cài đặt phải được dùng cùng nhau và kiểm thử trên phiên bản thư viện thực tế.
- `huge_tree=False` tránh bật chế độ nới lỏng một số giới hạn bảo vệ parser.
- Đoạn code từ chối DOCTYPE sau khi parse bằng parser đã cấu hình hạn chế; nếu cần một chính sách bắt buộc từ chối trước parse với nhiều định dạng, cần thiết kế cơ chế kiểm tra chắc chắn của thư viện hoặc một parser/API có chế độ chặn DTD ngay tại thời điểm parse.
- Giới hạn byte trước `fromstring` chỉ có ý nghĩa khi tầng nhận request cũng giới hạn **trong lúc đọc**, không nạp file rất lớn vào RAM rồi mới kiểm tra.

XML đã parse vẫn phải được validate cấu trúc, kiểu dữ liệu, namespace, số node/độ sâu và quyền của nội dung trước khi dùng trong nghiệp vụ.

### 8.2. Java DOM: cấu hình trước XPath

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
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
    "http://apache.org/xml/features/nonvalidating/load-external-dtd",
    false
);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

// Tạo builder rồi parse input có giới hạn kích thước.
// Không bỏ qua lỗi nếu tính năng bảo mật bắt buộc không được hỗ trợ.
```

Đoạn mã là phần cấu hình minh họa của `DocumentBuilderFactory`; provider khác có thể không hỗ trợ mọi feature URI. **Fail closed** khi không thiết lập được bảo vệ bắt buộc. Sau đó mới thực hiện XPath với variable resolver trên DOM đã được tạo an toàn.

Nếu quy trình còn dùng XSD, XSLT hoặc tài nguyên ngoài, những thành phần đó phải có chính sách truy cập riêng. Tắt XXE ở một parser **không tự khóa** URI resolver hoặc hàm mở tài liệu trong một engine khác.

## 9. XPath và XQuery: cùng nguyên tắc biến, ngôn ngữ khác nhau

**XPath** được dùng để chọn node và tính toán biểu thức; **XQuery** là ngôn ngữ truy vấn XML phong phú hơn, có các biểu thức xây dựng kết quả và `FLWOR` (`for`, `let`, `where`, `order by`, `return`). Nhiều XQuery engine hỗ trợ bind **external variable**.

Ví dụ XQuery:

```xquery
declare variable $wantedUid as xs:string external;
declare variable $tenant as xs:string external;

for $u in /directory/user
where $u/@uid = $wantedUid
  and $u/@tenant = $tenant
return $u
```

Nguồn XQuery này phải là **cấu trúc tĩnh do ứng dụng kiểm soát**. Engine (ví dụ một engine XQuery có API external-variable binding) nhận `$wantedUid` và `$tenant` như giá trị được bind. Không tạo source XQuery bằng cách chèn raw UID, raw tenant hay mảnh `where` từ request.

### 9.1. Không nhầm external variable với external resource

Một số engine XPath/XQuery có chức năng như `doc()`, `collection()` hoặc extension function; trong XSLT có `document()` và cơ chế include/import. Những tính năng này **có thể truy cập tài nguyên** tùy runtime/configuration.

Vì vậy:

- Kiểm soát **URI resolver**, tập nguồn tài liệu được phép, quyền truy cập file/mạng và những extension có thể gọi.
- Không cho user quyết định đường dẫn/URI tùy ý chỉ vì chúng được truyền qua **biến**. Variable binding ngăn query injection, nhưng **không tự ngăn SSRF hoặc đọc file** nếu câu XQuery cố định chủ động gọi `doc($userUri)`.
- Áp dụng quota, timeout, độ sâu/traversal và giới hạn kết quả.
- Phân quyền trên document/collection được chọn, không chỉ xác nhận URI có cú pháp hợp lệ.

**Điểm then chốt:** một giá trị có thể được bind đúng mà vẫn bị ứng dụng sử dụng cho một thao tác nguy hiểm khác. Phòng chống injection và kiểm soát quyền/tài nguyên là những lớp bổ sung.

### 9.2. XPath 1.0, XPath 2.0/3.1 không hoàn toàn giống nhau

- XPath 1.0 có tập kiểu đơn giản; XPath 2.0/3.1 dùng mô hình dữ liệu và hệ kiểu phong phú hơn.
- Hỗ trợ external variable, function, namespace và cách so sánh/sequence tùy engine.
- JAXP `javax.xml.xpath` chủ yếu biểu diễn mô hình XPath 1.0. Không dùng một ví dụ XPath 3.x rồi giả định chạy nguyên dạng trên JAXP mặc định.
- Trên engine XQuery/XPath phiên bản mới, cần bind giá trị với đúng kiểu (ví dụ `xs:string`, `xs:integer`, ngày giờ), không biến kiểu phức tạp thành chuỗi expression.
- Các extension function đôi khi cho phép thực thi code hoặc đọc tài nguyên; chỉ bật những tính năng có nhu cầu rõ ràng và quyền phù hợp.

## 10. Khi engine không hỗ trợ bind biến thì làm gì?

**Ưu tiên:** chuyển sang API hoặc engine có variable binding, hoặc duyệt cây DOM bằng API cấu trúc và so sánh giá trị bằng ngôn ngữ lập trình.

Ví dụ Python không cần XPath động:

```python
def find_uid_without_dynamic_xpath(root, wanted_uid: str):
    if not isinstance(wanted_uid, str):
        raise ValueError("uid must be string")

    return [
        node
        for node in root.findall("./user")
        if node.get("uid") == wanted_uid
    ]
```

`"./user"` là đường dẫn cố định. `wanted_uid` chỉ được so sánh như string trong Python. Với tài liệu lớn, cần lựa chọn streaming/index hoặc query phù hợp thay vì tải và duyệt toàn bộ mà không giới hạn.

### 10.1. Vì sao XPath không có một phép escape backslash chung?

Trong XPath 1.0, string literal có thể được bao bởi **dấu nháy đơn** hoặc **dấu nháy kép**. Dấu backslash không phải ký tự escape chuẩn như trong JavaScript hoặc nhiều ngữ cảnh lập trình khác.

Nếu giá trị chứa cả `'` lẫn `"`, bạn không thể bảo vệ nó đơn giản bằng cách thêm backslash trước dấu nháy như một bộ lọc chung. XPath 1.0 có thể dựng string literal tương đương bằng `concat()`, nhưng đây là phương án **fallback** khi engine không hỗ trợ bind biến và vẫn cần đánh giá bằng XPath.

### 10.2. Hàm tạo literal an toàn cho XPath 1.0 (fallback)

Đoạn TypeScript sau chỉ tạo **một biểu thức string literal** từ giá trị đã validate; nó không tự kiểm soát các phần khác của XPath.

```ts
function xpathStringLiteral(value: string): string {
  if (typeof value !== "string") {
    throw new TypeError("Expected a string");
  }

  if (!value.includes("'")) {
    return "'" + value + "'";
  }

  if (!value.includes('"')) {
    return '"' + value + '"';
  }

  // Với cả hai dấu nháy: chia theo apostrophe, nối lại
  // bằng string literal dùng double quotes cho dấu '.
  return "concat('" + value.split("'").join("', \"'\", '") + "')";
}

const value = "O'Neil \"Team\"";
const literal = xpathStringLiteral(value);

const expression =
  "/directory/user[@uid = " + literal + "]";
```

**Phải phân biệt:** đây là **cách tạo literal XPath 1.0 trong một bối cảnh hẹp**, không tương đương ưu tiên variable binding. Đoạn `expression` chỉ an toàn nếu **toàn bộ phần còn lại** của câu XPath là cú pháp cố định của server; các tên thuộc tính, path hay operator động vẫn là rủi ro.

Không dùng hàm này cho SQL, LDAP filter, XPath 2+ với yêu cầu khác, shell, HTML hoặc tên element. Ngoài ra, các trường hợp Unicode bất thường, null byte, độ dài lớn, kiểu dữ liệu sai vẫn cần validation và test theo engine thực tế.

### 10.3. Unit test cho hàm fallback

```ts
import { strict as assert } from "node:assert";

assert.equal(xpathStringLiteral("mai"), "'mai'");
assert.equal(xpathStringLiteral("O'Neil"), '"O\'Neil"');
assert.equal(xpathStringLiteral('A"B'), "'A\"B'");
assert.equal(
  xpathStringLiteral('A\'B"C'),
  "concat('A', \"'\", 'B\"C')"
);
```

Các test kiểm tra output đúng cú pháp ở mức string. Để khẳng định an toàn, cần thực thi biểu thức với các trường hợp có dấu nháy trên engine XPath thật và kiểm tra **node được chọn**, không chỉ so sánh chuỗi tạo ra.

## 11. Authorization: XPath chọn node không tự cấp quyền

Ví dụ code đã bind biến:

```xpath
/directory/user[@uid=$wantedUid]
```

Nhưng nếu ứng dụng đưa XML của toàn công ty vào một document rồi cho mọi người dùng tìm theo mọi UID, tính đúng đắn của parameter binding **không giới hạn người được phép xem**.

Các quyền phải rõ:

- **Identity:** ai đang gửi request? Có được xác thực thật không?
- **Scope:** được xem những phòng ban, tenant, hồ sơ, tài liệu nào?
- **Action:** chỉ đọc, hay được sửa/xóa/xuất dữ liệu?
- **Fields:** có được xem email cá nhân, vai trò, số điện thoại, thông tin tài chính không?
- **Source trust:** XML đang truy vấn được server quản lý hay do client tự cung cấp? Nếu do client gửi, các trường owner/tenant có thể bị tự khai giả.

Nếu lọc scope bằng XPath, input của tenant/owner phải đến từ ngữ cảnh quyền đã xác minh. Đối với quyền quan trọng, nên **lọc từ nguồn dữ liệu có quyền bảo đảm**, không xem một node XML do client gửi là bằng chứng.

Cũng cần tránh trường hợp API lấy `matches[0]` hoặc `NodeList.item(0)` và coi nó là “người dùng hiện tại” khi có nhiều node khớp. Phải định nghĩa số lượng kết quả mong đợi và hành vi với trùng định danh.

## 12. Dữ liệu được lưu trước đó vẫn cần bind khi sử dụng lại

Một ứng dụng có thể lưu bộ lọc dưới dạng JSON trong database:

```json
{
  "name": "Tra cứu mã người dùng",
  "field": "uid",
  "value": "O'Neil",
  "scope": "active"
}
```

Nếu sau này backend lấy `savedSearch.value` rồi nối vào XPath, nó vẫn là **dữ liệu có nguồn gốc bên ngoài**. Đây là một tình huống **second-order XPath injection**: payload được đưa vào từ một phiên làm việc trước và chỉ trở thành cú pháp truy vấn khi được tái sử dụng.

Không lưu nguyên nguồn XPath hoặc XQuery từ client để chạy tùy ý, trừ khi sản phẩm thực sự được thiết kế như **một query workbench có cơ chế phân quyền/sandbox riêng**. Với tính năng lọc nghiệp vụ:

1. Lưu **field enum**, **giá trị scalar** và lựa chọn scope được phép.
2. Validate lại saved configuration tại thời điểm chạy theo schema hiện hành.
3. Kiểm tra quyền sở hữu saved filter và quyền đọc tài liệu nguồn **hiện tại**.
4. Chọn một XPath expression cố định từ allowlist.
5. Bind giá trị bằng engine và giới hạn số node kết quả.

Dữ liệu “đã nằm trong database” không biến thành chỉ thị đáng tin. Nguyên tắc này cũng áp dụng cho SQL, HQL, NoSQL, LDAP và template.

## 13. Những lỗi phổ biến trong Parameterized XPath

### 13.1. “Đã kiểm tra dấu nháy thì an toàn”

Chặn `'` và `"` có thể loại bỏ những tên hợp lệ như `O'Neil`; đồng thời không chứng minh phần path, operator và kiểu dữ liệu khác được kiểm soát. Dùng binding thay vì blacklist ký tự.

### 13.2. “Dùng XML parser an toàn là chống được XPath injection”

Cấu hình parser xử lý XXE/DTD. Nếu backend vẫn nối input vào XPath expression thì truy vấn vẫn có nguy cơ injection.

### 13.3. “Có dấu `$` trong string là parameterization”

Viết `"$wantedUid"` trong source rồi `replace` bằng input trước khi evaluate chỉ là **thay văn bản**, không phải bind biến. Phải dùng API variable resolver/external variable.

### 13.4. “Đã bind value thì cứ cho client chọn XPath path”

Tên node, attribute, namespace, axis và predicate là **cấu trúc truy vấn**. Chỉ những lựa chọn nằm trong allowlist hoặc DSL được kiểm soát mới được phép quyết định chúng.

### 13.5. “Escape dấu nháy bằng backslash như JavaScript”

XPath 1.0 không dùng quy tắc escape backslash cho string literal như JavaScript. Nếu phải tạo literal, dùng cách quote/`concat()` được kiểm chứng; tốt nhất là bind biến.

### 13.6. “Tìm được node là xác thực thành công”

Một node tồn tại trong XML không chứng minh người gọi có credential hợp lệ hay quyền. Cần hệ thống xác thực/authorization độc lập.

### 13.7. “Dùng local-name() thì khỏi lo namespace”

Bỏ qua namespace tùy tiện có thể khiến ứng dụng match node thuộc URI khác mong đợi. Namespace phải được so khớp theo hợp đồng dữ liệu.

### 13.8. “Engine sẽ luôn giữ thread safety”

Nếu `XPathVariableResolver` đọc trạng thái request trong một object được dùng chung, hai request có thể ảnh hưởng nhau hoặc rò ngữ cảnh. Đảm bảo phạm vi resolver và XPath instance phù hợp với concurrency của implementation.

### 13.9. “Dùng variable cho URI nên không thể có SSRF”

Nếu một XQuery expression **cố định** gọi `doc($uri)`, biến URI được bind vẫn có thể yêu cầu mở tài nguyên ngoài. Injection đã được ngăn nhưng **quyền truy cập URI và network/file** còn phải bị kiểm soát riêng.

### 13.10. “XQuery, XSLT và XPath dùng chung một API”

Các engine và phiên bản có sự khác biệt về kiểu dữ liệu, extension functions, URI resolver và variable binding. Xác minh API cụ thể và test trên môi trường triển khai.

## 14. Ma trận kiểm thử Parameterized XPath

| Nhóm | Dữ liệu/điều kiện thử | Kỳ vọng |
|---|---|---|
| Giá trị bình thường | `uid="mai"` | Chọn đúng một node được phép. |
| Dấu nháy đơn | `uid="O'Neil"` | Vẫn là string được bind, không lỗi cú pháp. |
| Dấu nháy kép | `uid='A"B'` | Không làm thay expression. |
| Cả hai dấu nháy | Chuỗi chứa `'` và `"` | Giá trị được so sánh nguyên vẹn. |
| Chuỗi giống XPath | `' or '1'='1` | Không thay cấu trúc predicate, chỉ so sánh như dữ liệu. |
| Dấu ngoặc, slash, pipe | `(`, `)`, `/`, `|` | Không trở thành operator/axis. |
| Dấu sao và ký tự đặc biệt | `*`, `@`, `[`, `]` | Không thay path/predicate khi bind. |
| Unicode tiếng Việt | `Đặng`, `Hòa` | Xử lý đúng UTF-8/Unicode theo engine. |
| Empty/null/object | `""`, `null`, array/object | Validator áp dụng chính sách rõ, không tự chuyển kiểu sai. |
| UID quá dài | Vượt ngưỡng | Từ chối trước khi evaluate. |
| Nhiều node cùng UID | Tài liệu có duplicate | Không chọn tùy tiện node đầu nếu hợp đồng yêu cầu unique. |
| Namespace khác | Prefix khác, URI đúng hoặc URI lạ | Chọn theo URI đã định nghĩa, không match nhầm namespace. |
| Field động | Tên field/path ngoài allowlist | Bị từ chối, không tạo XPath tùy ý. |
| Cross-tenant | UID tồn tại ở tenant khác | Không trả dữ liệu ngoài scope thực sự được cấp. |
| XML có DTD/XXE | DOCTYPE, external entity test | Parser từ chối/không truy cập tài nguyên ngoài. |
| XQuery doc URI | URI ngoài danh sách cho phép | Engine/policy không mở URL/file trái quyền. |
| Saved search cũ | Value chứa cú pháp XPath | Validate lại, chỉ bind vào expression được chọn. |
| Kết quả lớn | Tài liệu nhiều node, truy vấn rộng | Có giới hạn độ sâu, kích thước, timeout và kết quả. |
| Output downstream | Text node đưa ra HTML/SQL | Áp dụng encoding/bind ở sink mới. |

### Quan sát gì trong integration test?

1. Gửi request qua **HTTP parser thực tế**, kiểm tra kiểu sau parse và các key lặp.
2. Quan sát biểu thức XPath source: với cùng use case, nó **không chứa giá trị raw từ client** và không thay đổi ngoài những lựa chọn allowlist.
3. Kiểm tra node được trả và **quyền trên dữ liệu**; một HTTP 200 hoặc 400 không đủ chứng minh không có rò dữ liệu.
4. Kiểm tra file/URL **không bị mở ngoài chính sách** khi parse XML và khi evaluate XQuery/XSLT có external-resource function.
5. Với Java, test chính `XPathFactory` provider được deploy; với Python, test phiên bản `lxml/libxml2` cụ thể.
6. Theo dõi CPU/RAM/thời gian khi XML lớn, XPath có phạm vi rộng hoặc nhiều phép toán.
7. Không ghi XML nhạy cảm, credentials hoặc toàn bộ node dữ liệu vào production log chỉ để debug.

### Unit test ý nghĩa của binding

```python
from lxml import etree

root = etree.XML(
    b'<directory>'
    b'<user uid="mai"/>'
    b'<user uid="O\'Neil"/>'
    b'</directory>'
)

query = etree.XPath("/directory/user[@uid=$uid]")

assert len(query(root, uid="mai")) == 1
assert len(query(root, uid="O'Neil")) == 1
assert len(query(root, uid="' or '1'='1")) == 0
```

Unit test giúp khẳng định dữ liệu không thay source biểu thức. Nó **không thay** kiểm thử parser, namespace, quyền, hiệu năng và các code path dùng XPath khác.

## 15. Bài thực hành: tra cứu người dùng từ XML

Một ứng dụng nhận UID qua API và dùng XML để tìm tài khoản:

```xml
<directory>
  <user uid="mai" tenant="a" status="active"/>
  <user uid="nam" tenant="b" status="active"/>
</directory>
```

Code hiện tại:

```python
uid = request.json["uid"]
tenant = request.json["tenant"]

expression = (
    "/directory/user[@uid='" + uid +
    "' and @tenant='" + tenant +
    "' and @status='active']"
)

matches = xml_root.xpath(expression)
if matches:
    return {"user": matches[0].get("uid")}
```

**Câu hỏi:**

1. Hai trường nào là giá trị không tin cậy bị nối vào XPath?
2. Có thể dùng biến như thế nào để giữ expression cố định?
3. Vì sao bind `tenant` từ body có thể **vẫn không đủ** để bảo vệ quyền?
4. Nếu file XML cũng do client gửi, thuộc tính `tenant` trong XML có phải bằng chứng quyền không?
5. Nếu có hai node cùng UID, việc lấy `matches[0]` có vấn đề gì?
6. Nếu XML có DOCTYPE/external entity, cần lớp bảo vệ nào trước khi evaluate XPath?
7. Nếu frontend cho phép chọn field `uid`/`email`, nên thiết kế lựa chọn đó ra sao?
8. Nếu thông tin tên người dùng được đưa lên HTML page, cơ chế chống XSS nào còn cần thiết?

**Gợi ý giải:**

- Thay câu query bằng `"/directory/user[@uid=$uid and @tenant=$tenant and @status='active']"`; bind UID và tenant qua API XPath variables.
- `tenant` phải đến từ session/token hoặc quyết định đã được backend xác minh; dữ liệu client tự khai không cấp quyền.
- XML nguồn ngoài không thể tự chứng minh owner/tenant; cần đối chiếu với hệ thống authoritative.
- Kiểm tra kết quả duy nhất khi nghiệp vụ yêu cầu; không chọn node đầu tùy ý.
- Parse XML với DTD/external entity bị vô hiệu hóa, giới hạn byte/nodes, validate schema.
- Field tìm kiếm là enum ánh xạ đến expression cố định; output vào HTML phải được render như text hoặc encode đúng context.

## 16. Checklist code review

- [ ] Không nối dữ liệu request, file, queue, kết quả dịch vụ hoặc saved search thành XPath/XQuery source.
- [ ] Với XPath engine hỗ trợ, dùng **variable binding/parameterization** thực sự (ví dụ lxml keyword variables, Java `XPathVariableResolver`).
- [ ] Tất cả expression, function, axis, tên node, attribute và toán tử do server chọn hoặc đi qua allowlist/DSL giới hạn.
- [ ] Tên namespace và URI mapping đúng schema; không bỏ qua namespace vì tiện.
- [ ] Giá trị được kiểm tra kiểu, độ dài, Unicode/format và miền giá trị trước khi bind.
- [ ] Không “escape dấu nháy bằng backslash” theo cú pháp của JavaScript rồi coi là XPath an toàn.
- [ ] Khi không thể bind, ưu tiên duyệt DOM bằng API cố định; chỉ dùng XPath literal builder đã được kiểm chứng trong phạm vi hẹp.
- [ ] Không chuyển giá trị thành source expression bằng `replace` sau khi đã định nghĩa variable reference.
- [ ] XML parser được cấu hình chống DTD/XXE/entity expansion; input bị giới hạn tài nguyên và schema.
- [ ] XQuery/XSLT extension functions, `doc()`, `collection()`, URI resolver và truy cập file/mạng bị kiểm soát riêng.
- [ ] Session/tenant/user identity và quyền đối tượng được xác minh độc lập; XPath không thay authorization.
- [ ] Khi mong duy nhất một node, kiểm tra số lượng kết quả và xử lý duplicate rõ ràng.
- [ ] Không chia sẻ mutable variable resolver sai cách giữa các request/thread.
- [ ] Saved filter được validate lại và chỉ cung cấp giá trị, không điều khiển source XPath tùy ý.
- [ ] Có test dấu nháy, payload giống XPath, namespace, kiểu sai, large XML, XXE, cross-tenant và nguồn URI ngoài.
- [ ] Kết quả chuyển sang SQL/NoSQL, LDAP, shell, template, HTML hoặc AI vẫn dùng phòng vệ **đúng ngữ cảnh của sink mới**.

## Ghi nhớ

**Parameterized XPath là cách tách cấu trúc biểu thức XPath khỏi giá trị không tin cậy bằng variable binding.** Biến như `$wantedUid` phải được truyền qua API evaluator, **không phải thay text thủ công** trước khi compile. Với phần cấu trúc XPath động như field, namespace, operator hay path, hãy chọn trong allowlist những expression do ứng dụng định nghĩa. Đồng thời parse XML an toàn, khóa tài nguyên ngoài khi cần, xác minh tenant/owner/quyền và kiểm thử trên chính engine được triển khai. Một giá trị được bind đúng vẫn là dữ liệu chưa tin cậy ở các điểm sử dụng khác: hãy áp dụng output encoding, parameterization và kiểm soát quyền phù hợp với từng ngữ cảnh.
