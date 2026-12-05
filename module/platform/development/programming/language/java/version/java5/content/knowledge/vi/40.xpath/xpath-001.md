# XPath trong JAXP và truy vấn tài liệu XML

## 1. XPath giải quyết vấn đề gì?

XPath là ngôn ngữ biểu thức dùng để định vị và truy vấn các nút trong tài liệu XML. Thay vì duyệt từng phần tử DOM bằng nhiều vòng lặp, chương trình có thể mô tả đường dẫn đến phần tử, thuộc tính hoặc nội dung cần lấy.

Trong Java, JAXP (Java API for XML Processing) cung cấp gói `javax.xml.xpath` để biên dịch và đánh giá biểu thức XPath trên cây XML, thường là DOM `Node`. API XPath chuẩn xuất hiện từ Java 5 và vẫn được dùng trong Java hiện đại.

Ví dụ, với XML có nhiều sách, XPath có thể chọn tất cả phần tử `book`, sách có thuộc tính `category` cụ thể, tiêu đề theo `id`, số lượng sách thỏa điều kiện hoặc giá trị của một nút.

XPath giúp tách tiêu chí truy vấn khỏi logic duyệt cây. Điều này hữu ích khi cấu trúc XML có nhiều cấp lồng nhau hoặc khi cùng một truy vấn được dùng nhiều lần.

Sau bài học, bạn có thể:

- Tạo `XPath` bằng `XPathFactory` và biên dịch biểu thức bằng `compile()`.
- Chọn kiểu kết quả phù hợp bằng `XPathConstants`.
- Đánh giá biểu thức trên `Document` hoặc `Node` làm context.
- Truy vấn XML có namespace bằng `NamespaceContext`.
- Truyền dữ liệu động qua `XPathVariableResolver` để tránh ghép chuỗi XPath.
- Phân biệt XPath với thao tác parse XML và cấu hình bảo mật parser.
- Quản lý vòng đời biểu thức và tránh chia sẻ đối tượng XPath không an toàn giữa nhiều luồng.

## 2. Vị trí của XPath trong JAXP

Quy trình thường gặp:

1. Parse XML thành cây DOM bằng `DocumentBuilder`.
2. Tạo `XPathFactory`, sau đó tạo đối tượng `XPath`.
3. Cấu hình namespace, biến hoặc hàm mở rộng nếu cần.
4. Biên dịch biểu thức thành `XPathExpression`.
5. Đánh giá biểu thức trên một `Node` và nhận kết quả theo kiểu mong muốn.

```text
XML bytes / InputStream
        |
        v
DocumentBuilderFactory
        |
        v
DocumentBuilder
        |
        v
DOM Document / Node
        |
        +--------------------------+
        |                          |
        v                          v
XPathFactory                  NamespaceContext
        |                          |
        v                          |
     XPath <-----------------------+
        |
        v
XPath.compile(expression)
        |
        v
XPathExpression
        |
        v
evaluate(contextNode, returnType)
        |
        v
Node / NodeList / String / Double / Boolean
```

XPath chỉ truy vấn cây XML đã có. Nó không thay thế parser, không tự bảo đảm XML đầu vào an toàn và không phải công cụ sửa đổi DOM.

## 3. Các lớp và interface chính

| API | Vai trò |
| --- | --- |
| `XPathFactory` | Tạo implementation của `XPath` |
| `XPath` | Cấu hình namespace, variable resolver, function resolver và biên dịch/đánh giá biểu thức |
| `XPathExpression` | Biểu thức đã biên dịch, có thể đánh giá nhiều lần |
| `XPathConstants` | Các kiểu kết quả chuẩn như `NODE`, `NODESET`, `STRING`, `NUMBER`, `BOOLEAN` |
| `NamespaceContext` | Ánh xạ prefix trong biểu thức sang namespace URI |
| `XPathVariableResolver` | Cung cấp giá trị cho biến xuất hiện trong biểu thức |
| `XPathFunctionResolver` | Cung cấp hàm mở rộng nếu implementation hỗ trợ |
| `XPathExpressionException` | Báo lỗi khi biên dịch hoặc đánh giá biểu thức |

Tạo XPath:

```java
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathFactory;

XPathFactory factory = XPathFactory.newInstance();
XPath xpath = factory.newXPath();
```

`newInstance()` tìm implementation theo cơ chế JAXP provider. Trong runtime Java thông thường, JDK cung cấp implementation mặc định. Không cần tự tạo một engine XPath nếu nhu cầu chỉ nằm trong phạm vi API JAXP chuẩn.

## 4. Ví dụ XML dùng trong bài

Giả sử ứng dụng nhận một tài liệu danh mục sách:

```xml
<catalog>
    <book id="b-101" category="fiction">
        <title>River and Stone</title>
        <price>18.50</price>
    </book>
    <book id="b-102" category="technology">
        <title>Reliable Java Services</title>
        <price>42.00</price>
    </book>
    <book id="b-103" category="fiction">
        <title>Quiet City</title>
        <price>21.00</price>
    </book>
</catalog>
```

Một biểu thức XPath có thể chọn tất cả sách thuộc thể loại fiction:

```text
/catalog/book[@category='fiction']
```

Giải thích:

- `/catalog` chọn phần tử `catalog` ở gốc tài liệu.
- `/book` chọn các phần tử `book` con trực tiếp.
- `[@category='fiction']` giữ lại những `book` có thuộc tính `category` bằng `fiction`.

XPath phân biệt chữ hoa và chữ thường trong tên phần tử, tên thuộc tính và giá trị chuỗi.

## 5. Biên dịch và đánh giá biểu thức

### 5.1. XPath.compile()

`XPath.compile(expression)` kiểm tra và biên dịch biểu thức thành `XPathExpression`. Khi một biểu thức được dùng nhiều lần, biên dịch một lần rồi đánh giá nhiều lần giúp tránh lặp công việc phân tích cú pháp biểu thức.

```java
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import javax.xml.xpath.XPathConstants;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

XPath xpath = XPathFactory.newInstance().newXPath();
XPathExpression expression = xpath.compile(
        "/catalog/book[@category='fiction']");

NodeList books = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);

for (int i = 0; i < books.getLength(); i++) {
    System.out.println(
            books.item(i).getTextContent());
}
```

Đối số đầu tiên của `evaluate()` là context item. Ở đây `document` là DOM `Document`, nên đường dẫn bắt đầu từ gốc tài liệu.

### 5.2. Đánh giá trực tiếp bằng XPath

Với biểu thức đơn giản chỉ dùng một lần, có thể gọi `XPath.evaluate()`:

```java
String title = xpath.evaluate(
        "/catalog/book[@id='b-102']/title",
        document);

System.out.println(title);
```

Overload hai tham số trả về `String`. Khi cần kiểu kết quả cụ thể hoặc tái sử dụng biểu thức, dùng overload nhận `QName` hoặc biên dịch thành `XPathExpression`.

### 5.3. Chọn context node

Context node quyết định vị trí bắt đầu đánh giá:

```java
Node book = document.getElementsByTagName("book").item(0);

String title = xpath.evaluate("title", book);
String id = xpath.evaluate("@id", book);
```

Ở đây `title` và `@id` được tìm tương đối với nút `book`. Nếu dùng biểu thức bắt đầu bằng `/`, XPath đi từ gốc tài liệu dù context node là nút con.

## 6. Các kiểu kết quả chuẩn

XPath có thể trả về nhiều loại kết quả. Cần yêu cầu kiểu phù hợp với biểu thức:

| Hằng số | Kiểu Java thường nhận | Ý nghĩa |
| --- | --- | --- |
| `XPathConstants.NODESET` | `NodeList` | Tập nút phù hợp |
| `XPathConstants.NODE` | `Node` | Một nút đầu tiên hoặc `null` nếu không có nút |
| `XPathConstants.STRING` | `String` | Giá trị chuỗi XPath |
| `XPathConstants.NUMBER` | `Double` | Giá trị số XPath |
| `XPathConstants.BOOLEAN` | `Boolean` | Kết quả đúng/sai |

Ví dụ:

```java
int count = ((Double) xpath.evaluate(
        "count(/catalog/book)",
        document,
        XPathConstants.NUMBER)).intValue();

boolean hasFiction = (Boolean) xpath.evaluate(
        "boolean(/catalog/book[@category='fiction'])",
        document,
        XPathConstants.BOOLEAN);

String firstTitle = (String) xpath.evaluate(
        "string((/catalog/book/title)[1])",
        document,
        XPathConstants.STRING);
```

`NUMBER` được ánh xạ sang `Double`, không phải `Integer` hay `BigDecimal`. Nếu nghiệp vụ cần số nguyên, hãy kiểm tra và chuyển đổi từ `Double` sau khi đánh giá. Không dùng XPath number cho phép tính tiền chính xác.

Kiểu trả về phải tương thích với biểu thức và `QName` được yêu cầu. Nếu yêu cầu `NODESET` cho một biểu thức trả về chuỗi hoặc số, implementation có thể ném `XPathExpressionException`.

## 7. Cú pháp XPath 1.0 thường dùng

JAXP XPath chuẩn trong JDK phổ biến hỗ trợ XPath 1.0. Những biểu thức sau xuất hiện thường xuyên trong ứng dụng:

| Biểu thức | Ý nghĩa |
| --- | --- |
| `/catalog/book` | Các `book` là con trực tiếp của `catalog` ở gốc |
| `//book` | Các phần tử `book` ở mọi cấp hậu duệ |
| `book/@id` | Thuộc tính `id` của `book` trong context hiện tại |
| `book/title/text()` | Các nút văn bản con trực tiếp của `title` |
| `book[@category='fiction']` | `book` có thuộc tính category bằng fiction |
| `book[price > 20]` | `book` có giá trị price lớn hơn 20 |
| `book[position() = 1]` | `book` ở vị trí đầu trong context hiện tại |
| `count(//book)` | Số phần tử book |
| `contains(title, 'Java')` | title có chứa chuỗi Java |
| `starts-with(title, 'Reliable')` | title bắt đầu bằng Reliable |
| `normalize-space(title)` | Chuẩn hóa khoảng trắng trong giá trị chuỗi |

Các hàm XPath 1.0 thông dụng gồm `count()`, `string()`, `number()`, `boolean()`, `not()`, `contains()`, `starts-with()`, `normalize-space()`, `position()` và `last()`.

### 7.1. Phân biệt text() với giá trị chuỗi của phần tử

`text()` chọn các nút văn bản con trực tiếp. Biểu thức `string(title)` lấy giá trị chuỗi của phần tử, bao gồm nội dung văn bản trong các phần tử con theo quy tắc XPath:

```xml
<title>Reliable <em>Java</em> Services</title>
```

Với ví dụ này, `title/text()` có thể trả về nhiều nút văn bản trực tiếp quanh phần tử `em`, còn `string(title)` cho giá trị chuỗi ghép nội dung văn bản của phần tử và hậu duệ.

Khi cần lấy toàn bộ nội dung văn bản của một phần tử có cấu trúc lồng nhau, hãy chọn cách lấy giá trị chuỗi phù hợp thay vì giả định `text()` luôn trả một nút duy nhất.

### 7.2. Predicate và vị trí

Predicate trong dấu ngoặc vuông lọc tập nút theo điều kiện. Vị trí được đánh số từ 1:

```text
/catalog/book[1]
(/catalog/book)[1]
//book[@category='fiction'][last()]
```

`/catalog/book[1]` chọn `book` đầu tiên trong các phần tử `book` con của `catalog`. `(/catalog/book)[1]` áp dụng vị trí lên toàn bộ node-set kết quả của đường dẫn trong ngoặc. Khi truy vấn phức tạp, đặt ngoặc rõ ràng để biểu đạt đúng ý định.

## 8. XML namespace và NamespaceContext

XML namespace phân biệt các phần tử có cùng local name nhưng thuộc URI khác nhau. Khi tài liệu có namespace, parser phải được cấu hình namespace-aware:

```java
DocumentBuilderFactory dbf =
        DocumentBuilderFactory.newInstance();
dbf.setNamespaceAware(true);
```

Ví dụ XML:

```xml
<catalog xmlns="urn:example:books">
    <book id="b-101">
        <title>River and Stone</title>
    </book>
</catalog>
```

Biểu thức `/catalog/book` không khớp các phần tử này vì trong XPath 1.0, tên không có prefix trong biểu thức chỉ đến phần tử không thuộc namespace. Cần gán một prefix trong biểu thức và ánh xạ prefix đó sang namespace URI:

```java
import java.util.Collections;
import java.util.Iterator;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;

final String BOOK_NS = "urn:example:books";

NamespaceContext namespaces = new NamespaceContext() {
    public String getNamespaceURI(String prefix) {
        if ("b".equals(prefix)) {
            return BOOK_NS;
        }
        if (XMLConstants.XML_NS_PREFIX.equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }
        if (XMLConstants.XMLNS_ATTRIBUTE.equals(prefix)) {
            return XMLConstants.XMLNS_ATTRIBUTE_NS_URI;
        }
        return XMLConstants.NULL_NS_URI;
    }

    public String getPrefix(String namespaceURI) {
        if (BOOK_NS.equals(namespaceURI)) {
            return "b";
        }
        if (XMLConstants.XML_NS_URI.equals(namespaceURI)) {
            return XMLConstants.XML_NS_PREFIX;
        }
        return null;
    }

    public Iterator<String> getPrefixes(String namespaceURI) {
        String prefix = getPrefix(namespaceURI);
        if (prefix == null) {
            return Collections.<String>emptyList().iterator();
        }
        return Collections.singleton(prefix).iterator();
    }
};

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(namespaces);

XPathExpression expression = xpath.compile(
        "/b:catalog/b:book/b:title");
```

Prefix `b` là tên do biểu thức XPath chọn. Nó không bắt buộc trùng với prefix trong tài liệu XML; điều quan trọng là URI mà prefix ánh xạ tới phải đúng.

### 8.1. Namespace mặc định không tự trở thành prefix XPath

Một tài liệu XML có namespace mặc định:

```xml
<catalog xmlns="urn:example:books">
    <book/>
</catalog>
```

vẫn cần biểu thức XPath có prefix, ví dụ `/b:catalog/b:book`. Namespace mặc định của XML không làm cho biểu thức `/catalog/book` tự khớp namespace URI đó.

Thuộc tính không có prefix thường không thuộc namespace mặc định của phần tử. Vì vậy, với `id` trong ví dụ, biểu thức `@id` vẫn đúng nếu thuộc tính không được khai báo prefix.

## 9. Truyền dữ liệu động bằng XPathVariableResolver

Không nên ghép dữ liệu do người dùng cung cấp trực tiếp vào chuỗi XPath:

```java
String category = userInput;
String expression =
        "/catalog/book[@category='" + category + "']";
XPathExpression compiled = xpath.compile(expression);
```

Nếu dữ liệu chứa dấu nháy hoặc cú pháp XPath, nó có thể làm thay đổi cấu trúc biểu thức. Đây là dạng XPath injection.

JAXP cung cấp `XPathVariableResolver` để đưa giá trị vào biểu thức dưới dạng biến:

```java
import java.util.HashMap;
import java.util.Map;
import javax.xml.namespace.QName;
import javax.xml.xpath.XPathVariableResolver;

final Map<QName, Object> variables =
        new HashMap<QName, Object>();
variables.put(new QName("category"), userInput);

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setXPathVariableResolver(
        new XPathVariableResolver() {
            public Object resolveVariable(QName name) {
                if (variables.containsKey(name)) {
                    return variables.get(name);
                }
                throw new IllegalArgumentException(
                        "Unknown XPath variable: " + name);
            }
        });

XPathExpression expression = xpath.compile(
        "/catalog/book[@category=$category]");
```

Khi đánh giá, resolver cung cấp giá trị của `$category` như một giá trị chuỗi. Nội dung người dùng không được ghép vào cú pháp XPath.

### 9.1. Cấu hình resolver trước khi compile

Namespace context, variable resolver và function resolver là cấu hình của đối tượng `XPath`. Hãy thiết lập chúng trước khi biên dịch biểu thức. `XPathExpression` đã biên dịch sử dụng cấu hình tại thời điểm compile.

Nếu biến được thay đổi giữa các lần evaluate, resolver có thể đọc từ một nguồn dữ liệu có kiểm soát. Cần bảo đảm cách cập nhật đó không tạo race condition khi biểu thức được dùng ở nhiều luồng; tốt nhất tạo resolver và biểu thức theo phạm vi request hoặc thread.

Biến XPath dùng cho giá trị dữ liệu, không dùng để thay tên phần tử, tên thuộc tính, trục hoặc toán tử. Nếu cần chọn một trong nhiều đường dẫn, hãy chọn biểu thức từ allowlist cố định thay vì nối chuỗi tùy ý.

## 10. Parse XML an toàn trước khi chạy XPath

XPath không bảo vệ ứng dụng khỏi XML External Entity (XXE). Rủi ro nằm ở bước parser xử lý XML, trước khi XPath nhận được DOM. Nếu XML đến từ nguồn không tin cậy, cần cấu hình parser hạn chế DTD và truy cập tài nguyên ngoài.

Trên JDK hiện đại, có thể bật secure processing và chặn truy cập external DTD/schema:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory dbf =
        DocumentBuilderFactory.newInstance();
dbf.setNamespaceAware(true);
dbf.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

DocumentBuilder builder = dbf.newDocumentBuilder();
Document document = builder.parse(inputStream);
```

Các thuộc tính `ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` thuộc bộ hardening JAXP được bổ sung sau Java 5 (Java 7). API XPath cơ bản vẫn có từ Java 5; cấu hình parser an toàn trong ví dụ dành cho JDK hiện đại.

Nếu provider không hỗ trợ một thiết lập bảo mật bắt buộc, ứng dụng nên dừng xử lý và báo lỗi cấu hình thay vì âm thầm tiếp tục với parser không được bảo vệ. Với parser provider cụ thể, kiểm thử các feature được hỗ trợ và xác minh rằng external entity, DTD hoặc truy cập mạng bị chặn theo chính sách.

`setExpandEntityReferences(false)` một mình không phải biện pháp đầy đủ để ngăn XXE. Cũng không nên cho rằng chỉ bật `FEATURE_SECURE_PROCESSING` là đã thay thế mọi giới hạn truy cập external resource.

### 10.1. Tách trách nhiệm parser và XPath

| Công việc | API/biện pháp |
| --- | --- |
| Chặn truy cập external DTD/schema | Cấu hình `DocumentBuilderFactory` |
| Bật chế độ xử lý an toàn | `XMLConstants.FEATURE_SECURE_PROCESSING` |
| Parse XML thành cây | `DocumentBuilder.parse()` |
| Chọn phần tử hoặc thuộc tính | `XPath` / `XPathExpression` |
| Ngăn dữ liệu động làm thay đổi biểu thức | `XPathVariableResolver` |
| Giới hạn kích thước, độ sâu và thời gian xử lý | Chính sách ứng dụng và giới hạn parser/runtime phù hợp |

Không dùng XPath để cố gắng sửa một tài liệu XML đã được parse không an toàn. Parser phải được cấu hình đúng ngay từ đầu.

## 11. Biên dịch lại, tái sử dụng và hiệu năng

Khi cùng một biểu thức được áp dụng cho nhiều tài liệu:

- Tạo biểu thức một lần bằng `compile()`.
- Đánh giá lại biểu thức trên các context node khác nhau.
- Chỉ tạo `NodeList` khi thật sự cần tập nút; dùng `STRING`, `NUMBER` hoặc `BOOLEAN` cho kết quả scalar.
- Tránh biểu thức quá rộng như `//*` nếu chỉ cần một nhánh cụ thể.
- Dùng namespace và predicate rõ ràng để thu hẹp tập nút cần xét.

Ví dụ:

```java
XPath xpath = XPathFactory.newInstance().newXPath();
XPathExpression countBooks =
        xpath.compile("count(/catalog/book)");

double count1 = (Double) countBooks.evaluate(
        firstDocument, XPathConstants.NUMBER);
double count2 = (Double) countBooks.evaluate(
        secondDocument, XPathConstants.NUMBER);
```

Biểu thức được biên dịch một lần và đánh giá trên hai DOM khác nhau. Lợi ích thực tế phụ thuộc implementation, kích thước tài liệu và độ phức tạp biểu thức; cần đo trên dữ liệu đại diện nếu hiệu năng quan trọng.

## 12. Thread-safety và phạm vi sử dụng

Theo hợp đồng API JAXP, `XPath` và `XPathExpression` không được bảo đảm thread-safe hoặc reentrant. Không nên dùng chung một instance giữa nhiều request đồng thời nếu không có cơ chế đồng bộ phù hợp.

Các cách tổ chức thường dùng:

- Tạo `XPath` và `XPathExpression` riêng cho từng request.
- Tạo instance theo từng thread bằng `ThreadLocal` nếu có lý do hiệu năng và quản lý vòng đời rõ ràng.
- Nếu bắt buộc chia sẻ một instance, đồng bộ toàn bộ thao tác liên quan và không gọi lồng/reentrant trên cùng đối tượng.

`NamespaceContext`, `XPathVariableResolver` và các object tùy chỉnh do ứng dụng viết cũng cần có trạng thái bất biến hoặc cơ chế đồng bộ nếu được chia sẻ.

Đừng mặc định rằng một `XPathExpression` đã compile thì tự động an toàn cho mọi thread. Biên dịch một lần chỉ giải quyết việc phân tích cú pháp lặp lại; nó không thay đổi hợp đồng thread-safety.

## 13. XPath 1.0 và giới hạn của JAXP chuẩn

API `javax.xml.xpath` tiêu chuẩn trong JDK tập trung vào XPath 1.0. Những cú pháp như sequence, `for` expression, `let`, `if` expression, type system hoặc các hàm XPath 2.0/3.1 không thuộc tập biểu thức XPath 1.0.

Nếu ứng dụng cần XPath 2.0 hoặc 3.1, cần chọn engine bên ngoài có hỗ trợ phiên bản đó và dùng API tương ứng của engine. Không đưa cú pháp XPath 2.0/3.1 vào biểu thức JAXP mặc định rồi kỳ vọng mọi JDK đều xử lý.

Giữ biểu thức ở phạm vi XPath 1.0 giúp mã dễ di chuyển hơn giữa các runtime JDK có implementation JAXP chuẩn.

## 14. Xử lý lỗi và kết quả rỗng

Các lỗi thường gặp:

- Biểu thức sai cú pháp làm `compile()` ném `XPathExpressionException`.
- Namespace prefix chưa được ánh xạ có thể làm biểu thức không chọn được nút mong muốn.
- Kiểu kết quả yêu cầu không tương thích với biểu thức có thể gây lỗi đánh giá.
- XPath hợp lệ nhưng không tìm thấy nút có thể trả `null`, `NodeList` rỗng, chuỗi rỗng hoặc giá trị boolean `false` tùy kiểu kết quả.

Ví dụ kiểm tra node:

```java
Node title = (Node) xpath.evaluate(
        "/catalog/book[@id='missing']/title",
        document,
        XPathConstants.NODE);

if (title == null) {
    System.out.println("No matching title");
} else {
    System.out.println(title.getTextContent());
}
```

Phân biệt “không có kết quả” với “biểu thức lỗi”. Không bắt mọi exception rồi trả về danh sách rỗng, vì cách đó che giấu lỗi cú pháp, cấu hình namespace hoặc lỗi parser.

## 15. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Duyệt DOM thủ công cho mọi truy vấn lồng sâu | Logic tìm kiếm dài và khó bảo trì | Dùng XPath cho tiêu chí định vị phù hợp |
| Gọi `evaluate()` với kiểu trả về sai | XPath expression trả kiểu khác | Chọn đúng `XPathConstants` |
| Dùng `/catalog/book` với XML có default namespace | XPath 1.0 không tự dùng default namespace của XML | Cấu hình `NamespaceContext` và dùng prefix trong expression |
| Nghĩ prefix XPath phải trùng prefix trong XML | Prefix chỉ là alias cho URI trong biểu thức | Ánh xạ prefix sang đúng namespace URI |
| Ghép dữ liệu vào chuỗi XPath | Có thể gây XPath injection | Dùng `XPathVariableResolver` |
| Dùng XPath để ngăn XXE | XXE xảy ra ở bước parse XML | Hardening `DocumentBuilderFactory` trước khi evaluate |
| Chỉ tắt entity expansion rồi xem là an toàn | Thiết lập đó không thay thế giới hạn external access | Chặn external DTD/schema và kiểm thử provider |
| Compile biểu thức trong mọi vòng lặp | Tốn chi phí phân tích lặp lại | Compile một lần và tái sử dụng trong phạm vi an toàn |
| Chia sẻ XPathExpression giữa nhiều thread | API không bảo đảm thread-safe/reentrant | Tạo instance riêng hoặc đồng bộ đúng cách |
| Dùng cú pháp XPath 2.0/3.1 với JAXP mặc định | API chuẩn JDK tập trung XPath 1.0 | Chọn engine hỗ trợ phiên bản cần thiết |
| Nhầm `text()` với toàn bộ nội dung phần tử | `text()` chỉ chọn text node con trực tiếp | Dùng `string(element)` hoặc cách lấy nội dung phù hợp |

## 16. Bài tập tự kiểm tra

1. Tạo `XPath` từ `XPathFactory` và biên dịch biểu thức chọn tất cả `book`.
2. Dùng `XPathConstants.NODESET` để lấy danh sách kết quả.
3. Viết biểu thức đếm số phần tử `book` bằng `count()`.
4. Chọn `title` theo thuộc tính `id` và trả kết quả kiểu `STRING`.
5. Giải thích khác biệt giữa context node và đường dẫn bắt đầu bằng `/`.
6. Truy vấn XML có namespace mặc định bằng `NamespaceContext`.
7. Vì sao prefix trong biểu thức XPath không cần giống prefix trong XML?
8. Dùng `XPathVariableResolver` truyền giá trị category thay cho nối chuỗi.
9. Giải thích XPath injection và vì sao biến XPath giảm rủi ro này.
10. Cấu hình parser hiện đại để chặn external DTD và schema trước khi chạy XPath.
11. Vì sao `setExpandEntityReferences(false)` không đủ để bảo vệ parser?
12. Vì sao không nên chia sẻ một `XPathExpression` cho nhiều thread đồng thời?
13. Nêu khác biệt giữa XPath 1.0 và các tính năng của XPath 2.0/3.1.
14. Phân biệt biểu thức không có kết quả với biểu thức sai cú pháp.

## 17. Nguyên tắc áp dụng trong Java hiện đại

- Dùng JAXP `XPathFactory`, `XPath` và `XPathExpression` cho truy vấn XPath 1.0 trên DOM.
- Compile biểu thức khi cần tái sử dụng; chọn kiểu trả về cụ thể qua `XPathConstants`.
- Bật namespace-aware khi parse XML có namespace và cấu hình `NamespaceContext` cho prefix trong XPath.
- Dùng `XPathVariableResolver` cho dữ liệu động; không nối input không tin cậy vào biểu thức.
- Cấu hình parser chống XXE trước khi tạo DOM; XPath không thay thế bảo mật parser.
- Giới hạn external DTD/schema bằng thuộc tính JAXP trên JDK hiện đại và fail closed nếu thiết lập bắt buộc không được hỗ trợ.
- Không chia sẻ `XPath` hoặc `XPathExpression` đồng thời giữa các thread nếu không có đồng bộ phù hợp.
- Giữ biểu thức tương thích XPath 1.0 nếu dùng implementation JAXP mặc định; chọn engine khác nếu cần XPath 2.0/3.1.
- Kiểm tra kiểu kết quả, trường hợp không có nút và exception riêng biệt.
- Chỉ dùng XPath khi truy vấn theo cấu trúc XML làm mã rõ ràng hơn; không biến mọi thao tác DOM đơn giản thành biểu thức khó đọc.

## Tài liệu tham khảo

- [Java SE 25 API – javax.xml.xpath](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/package-summary.html) — các lớp và interface XPath trong JAXP.
- [Java SE 25 API – XPath](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPath.html) — tạo, cấu hình và đánh giá biểu thức.
- [Java SE 25 API – XPathExpression](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathExpression.html) — compile và evaluate biểu thức.
- [Java SE 25 API – DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html) — cấu hình parser DOM và các giới hạn truy cập ngoài.
- [W3C XPath 1.0 Recommendation](https://www.w3.org/TR/1999/REC-xpath-19991116/) — cú pháp, mô hình dữ liệu và hàm chuẩn XPath 1.0.
- [OWASP XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html) — hướng dẫn giảm rủi ro XXE khi parse XML.
