# Kiểu kết quả qua XPathConstants

## 1. XPathConstants quyết định kiểu Java của kết quả XPath

Java cung cấp API XPath trong package `javax.xml.xpath` để đánh giá biểu thức trên tài liệu XML. Khi gọi `XPath.evaluate()` hoặc `XPathExpression.evaluate()`, ứng dụng có thể chỉ định kiểu kết quả mong muốn bằng các hằng số trong `XPathConstants`.

Năm kiểu kết quả thường dùng:

- `XPathConstants.STRING`: trả về `java.lang.String`.
- `XPathConstants.NUMBER`: trả về `java.lang.Double`.
- `XPathConstants.BOOLEAN`: trả về `java.lang.Boolean`.
- `XPathConstants.NODE`: trả về một DOM `org.w3c.dom.Node`.
- `XPathConstants.NODESET`: trả về DOM `org.w3c.dom.NodeList`.

Các hằng số này có kiểu `javax.xml.namespace.QName`. Chúng là bộ chọn kiểu kết quả cho API JAXP XPath, không phải tên hàm XPath và cũng không phải kiểu dữ liệu của XML.

Bài thuộc chương **XPath** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào ánh xạ kiểu kết quả, chuyển đổi dữ liệu theo XPath 1.0, cách chọn giữa NODE và NODESET, xử lý namespace, compile biểu thức, lỗi kiểu và cách áp dụng trong ứng dụng Java hiện đại.

## 2. Bảng ánh xạ XPathConstants sang kiểu Java

| Hằng số | Kiểu Java trả về | Dùng khi |
|---|---|---|
| `XPathConstants.STRING` | `String` | Cần nội dung dạng văn bản |
| `XPathConstants.NUMBER` | `Double` | Cần kết quả số |
| `XPathConstants.BOOLEAN` | `Boolean` | Cần điều kiện đúng/sai |
| `XPathConstants.NODE` | `Node` | Cần một node |
| `XPathConstants.NODESET` | `NodeList` | Cần nhiều node hoặc duyệt tập node |

Ví dụ:

~~~java
String title = (String) xpath.evaluate(
    "/catalog/book/title",
    document,
    XPathConstants.STRING
);

Double count = (Double) xpath.evaluate(
    "count(/catalog/book)",
    document,
    XPathConstants.NUMBER
);

Boolean exists = (Boolean) xpath.evaluate(
    "boolean(/catalog/book)",
    document,
    XPathConstants.BOOLEAN
);

Node firstBook = (Node) xpath.evaluate(
    "/catalog/book",
    document,
    XPathConstants.NODE
);

NodeList books = (NodeList) xpath.evaluate(
    "/catalog/book",
    document,
    XPathConstants.NODESET
);
~~~

Kiểu trả về là kiểu wrapper/object tương ứng, vì phương thức nhận kiểu kết quả trả về `Object`. Khi cần dùng như primitive, Java tự unbox `Double` hoặc `Boolean`; cần lưu ý nguy cơ `NullPointerException` nếu giá trị object là null trong các trường hợp API cho phép.

Không cast kết quả `NUMBER` sang `Integer`. XPath 1.0 biểu diễn số bằng number dạng IEEE 754 double, và JAXP ánh xạ kiểu này sang `Double`.

## 3. evaluate() không chỉ định return type mặc định trả String

API có overload:

~~~java
String value = xpath.evaluate(expression, document);
~~~

Overload này trả về `String`. Nó tương đương yêu cầu kiểu kết quả STRING, không tự suy ra kiểu Java theo nội dung biểu thức.

Ví dụ:

~~~java
String result = xpath.evaluate(
    "count(/catalog/book)",
    document
);

System.out.println(result); // "3"
~~~

Mặc dù biểu thức `count()` tạo kết quả số trong XPath, overload không có return type vẫn chuyển kết quả thành chuỗi.

Nếu cần số để tính toán hoặc so sánh, chỉ định NUMBER:

~~~java
Double result = (Double) xpath.evaluate(
    "count(/catalog/book)",
    document,
    XPathConstants.NUMBER
);

System.out.println(result); // 3.0
~~~

Tương tự, biểu thức kiểm tra điều kiện có thể trả chuỗi `"true"` nếu dùng overload mặc định. Hãy chọn BOOLEAN nếu code cần giá trị boolean thực sự.

Đây là nguyên tắc quan trọng để tránh bug do parse chuỗi thủ công hoặc so sánh sai kiểu.

## 4. Chuẩn bị XPath và tài liệu XML

API XPath chuẩn được đưa vào JAXP từ Java 5. Cách tạo đối tượng cơ bản:

~~~java
XPathFactory factory = XPathFactory.newInstance();
XPath xpath = factory.newXPath();
~~~

`XPathFactory` tạo đối tượng `XPath`. Đối tượng XPath có thể compile biểu thức thành `XPathExpression` hoặc đánh giá trực tiếp bằng evaluate.

Một tài liệu XML thường được parse thành DOM `Document` trước:

~~~java
DocumentBuilderFactory documentFactory =
    DocumentBuilderFactory.newInstance();

DocumentBuilder documentBuilder =
    documentFactory.newDocumentBuilder();

Document document = documentBuilder.parse(
    new InputSource(new StringReader(xmlText))
);
~~~

`XPath.evaluate()` nhận context object; trong trường hợp DOM, context thường là `Document` hoặc một `Node` bên trong tài liệu.

Các import chính:

~~~java
import java.io.StringReader;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;
~~~

Trong ứng dụng nhận XML từ bên ngoài, cần cấu hình parser an toàn trước khi parse. Không bật external entity hoặc tải DTD ngoài một cách tùy tiện. Chính sách bảo vệ parser phải phù hợp với nguồn dữ liệu và runtime; lựa chọn XPathConstants không tự làm parser an toàn.

## 5. STRING: nhận kết quả văn bản

Dùng `XPathConstants.STRING` khi cần một giá trị văn bản:

~~~java
String name = (String) xpath.evaluate(
    "/catalog/book[1]/title",
    document,
    XPathConstants.STRING
);
~~~

Nếu biểu thức trả node-set, XPath 1.0 chuyển node-set thành string bằng string-value của node đầu tiên theo document order. Nếu node-set rỗng, kết quả là chuỗi rỗng.

Ví dụ:

~~~java
String title = (String) xpath.evaluate(
    "string(/catalog/book[1]/title)",
    document,
    XPathConstants.STRING
);
~~~

Hàm `string()` làm rõ ý định chuyển đổi ngay trong biểu thức XPath. Khi dùng node-set có nhiều node, STRING không ghép nội dung của tất cả node. Nó chỉ lấy string-value của node đầu tiên theo quy tắc XPath.

Giá trị string-value của element là nội dung text của các text node con trong cây, bao gồm text ở các descendant. Nó không đồng nghĩa với thuộc tính HTML hoặc một thuộc tính tên `text`.

Nếu cần mọi tiêu đề, hãy lấy NODESET rồi duyệt từng Node thay vì yêu cầu STRING.

## 6. NUMBER: nhận kết quả số dạng Double

Dùng `XPathConstants.NUMBER` cho phép đếm, phép toán và hàm số:

~~~java
Double bookCount = (Double) xpath.evaluate(
    "count(/catalog/book)",
    document,
    XPathConstants.NUMBER
);

Double totalPrice = (Double) xpath.evaluate(
    "sum(/catalog/book/price)",
    document,
    XPathConstants.NUMBER
);
~~~

XPath 1.0 dùng mô hình số dấu phẩy động double. Do đó, JAXP trả `Double`, không phải `Integer`, `Long` hay `BigDecimal`.

Các ví dụ thường gặp:

- `count(path)` trả số node trong node-set.
- `sum(path)` cộng các giá trị số lấy từ node-set.
- `number(expression)` chuyển biểu thức sang số.
- Các toán tử `+`, `-`, `*`, `div` và `mod` tạo kết quả số.

Nếu chuỗi không thể chuyển thành số theo quy tắc XPath, kết quả có thể là `Double.NaN`. Kiểm tra bằng `Double.isNaN(value)`, không so sánh bằng toán tử `==` với `Double.NaN`.

~~~java
Double price = (Double) xpath.evaluate(
    "number(/catalog/book[1]/price)",
    document,
    XPathConstants.NUMBER
);

if (price.isNaN()) {
    throw new IllegalArgumentException("Giá không phải số hợp lệ");
}
~~~

Không dùng NUMBER cho dữ liệu tiền tệ cần số thập phân chính xác. XPath 1.0 number là double; nếu cần quy tắc decimal chính xác, lấy chuỗi bằng STRING rồi parse bằng `BigDecimal` theo format domain.

## 7. BOOLEAN: nhận kết quả đúng/sai

Dùng `XPathConstants.BOOLEAN` khi cần kiểm tra điều kiện:

~~~java
Boolean hasBook = (Boolean) xpath.evaluate(
    "boolean(/catalog/book)",
    document,
    XPathConstants.BOOLEAN
);
~~~

XPath 1.0 có quy tắc chuyển boolean:

- Node-set rỗng chuyển thành false.
- Node-set có ít nhất một node chuyển thành true.
- Chuỗi rỗng chuyển thành false; chuỗi không rỗng chuyển thành true.
- Số 0 và NaN chuyển thành false; số khác 0 chuyển thành true.
- Boolean giữ nguyên giá trị.

Ví dụ kiểm tra có sách đang phát hành:

~~~java
Boolean available = (Boolean) xpath.evaluate(
    "boolean(/catalog/book[@status='available'])",
    document,
    XPathConstants.BOOLEAN
);
~~~

Một biểu thức như `/catalog/book[@status='available']` tự nó trả node-set. Khi yêu cầu BOOLEAN, XPath chuyển node-set đó thành true nếu có ít nhất một node. Viết tường minh `boolean(...)` giúp người đọc nhận ra ý định kiểm tra tồn tại.

Không dùng STRING rồi so sánh `"true"` nếu mục tiêu là điều kiện boolean. Kiểu BOOLEAN giúp code rõ ràng và tránh lỗi chữ hoa/thường hoặc chuỗi rỗng.

## 8. NODE: nhận một DOM Node

`XPathConstants.NODE` dùng khi ứng dụng chỉ cần một node:

~~~java
Node book = (Node) xpath.evaluate(
    "/catalog/book[@id='b2']",
    document,
    XPathConstants.NODE
);

if (book != null) {
    System.out.println(book.getNodeName());
}
~~~

Khi biểu thức chọn nhiều node, kiểu NODE chỉ trả về một node theo quy tắc kết quả XPath của provider, thông thường là node đầu tiên theo document order. Nếu không có node phù hợp, kết quả là null.

NODE phù hợp cho trường hợp:

- Lấy một element theo ID hoặc điều kiện duy nhất.
- Lấy node đầu tiên theo một XPath đã được thiết kế chỉ có một kết quả.
- Truy cập thuộc tính, text hoặc node cha từ một kết quả cụ thể.

Nếu nghiệp vụ yêu cầu mọi kết quả phù hợp, dùng NODESET. Không chọn NODE rồi giả định API trả về tất cả node.

Sau khi có Node, có thể gọi DOM API như `getNodeName()`, `getNodeType()`, `getTextContent()` hoặc duyệt các node con. `getTextContent()` có trên DOM Level 3 và phù hợp với các runtime Java hiện đại.

## 9. NODESET: nhận danh sách node

`XPathConstants.NODESET` trả về `NodeList`:

~~~java
NodeList books = (NodeList) xpath.evaluate(
    "/catalog/book",
    document,
    XPathConstants.NODESET
);

for (int i = 0; i < books.getLength(); i++) {
    Node book = books.item(i);
    System.out.println(book.getNodeName());
}
~~~

`NodeList.getLength()` cho số node. `item(index)` trả node ở vị trí đó; nếu index ngoài phạm vi, kết quả là null.

Khi danh sách rỗng, `getLength()` trả 0. Đây là kết quả hợp lệ, không phải lỗi XPath.

NODESET phù hợp với:

- Lấy nhiều element cùng loại.
- Duyệt danh sách thuộc tính hoặc phần tử phù hợp.
- Kiểm tra và xử lý từng node.
- Kết hợp XPath với DOM để sửa hoặc trích xuất dữ liệu.

Không cast NODESET thành `List<Node>`. Kiểu trả về của JAXP là `org.w3c.dom.NodeList`. Nếu ứng dụng cần collection Java, hãy tự chuyển NodeList sang List và xác định rõ việc snapshot hay giữ reference tới DOM Node.

## 10. Phân biệt NODE và NODESET

| Nhu cầu | Kiểu kết quả |
|---|---|
| Lấy một node cụ thể | NODE |
| Lấy node đầu tiên khi chỉ cần một kết quả | NODE |
| Lấy tất cả node phù hợp | NODESET |
| Duyệt nhiều element | NODESET |
| Chỉ kiểm tra có node phù hợp không | BOOLEAN |
| Lấy string-value của node đầu tiên | STRING |

Ví dụ cùng một XPath:

~~~java
Node first = (Node) xpath.evaluate(
    "/catalog/book",
    document,
    XPathConstants.NODE
);

NodeList all = (NodeList) xpath.evaluate(
    "/catalog/book",
    document,
    XPathConstants.NODESET
);
~~~

`first` chỉ tham chiếu một node; `all` cho phép duyệt tất cả node được chọn. Không dùng NODESET chỉ để kiểm tra tồn tại nếu BOOLEAN đủ đáp ứng yêu cầu.

Nếu biểu thức có thể trả về nhiều node nhưng code lại cast thành Node, hãy xem lại mục tiêu nghiệp vụ. Chọn kiểu kết quả sao cho code thể hiện đúng cardinality mong muốn.

## 11. Ví dụ tổng hợp với một XML nhỏ

Giả sử XML:

~~~xml
<catalog>
    <book id="b1" status="available">
        <title>Java Basics</title>
        <price>25.50</price>
    </book>
    <book id="b2" status="out-of-stock">
        <title>XML Guide</title>
        <price>18.00</price>
    </book>
    <book id="b3" status="available">
        <title>XPath in Practice</title>
        <price>32.00</price>
    </book>
</catalog>
~~~

Có thể đánh giá các kiểu kết quả:

~~~java
String firstTitle = (String) xpath.evaluate(
    "string(/catalog/book[1]/title)",
    document,
    XPathConstants.STRING
);

Double count = (Double) xpath.evaluate(
    "count(/catalog/book)",
    document,
    XPathConstants.NUMBER
);

Boolean hasAvailable = (Boolean) xpath.evaluate(
    "boolean(/catalog/book[@status='available'])",
    document,
    XPathConstants.BOOLEAN
);

Node oneBook = (Node) xpath.evaluate(
    "/catalog/book[@id='b2']",
    document,
    XPathConstants.NODE
);

NodeList allBooks = (NodeList) xpath.evaluate(
    "/catalog/book",
    document,
    XPathConstants.NODESET
);
~~~

Kết quả mong đợi:

| Biến | Kiểu Java | Giá trị |
|---|---|---|
| `firstTitle` | String | `Java Basics` |
| `count` | Double | `3.0` |
| `hasAvailable` | Boolean | `true` |
| `oneBook` | Node | Element book có id b2 |
| `allBooks` | NodeList | 3 element book |

Ví dụ minh họa sự khác nhau giữa nội dung văn bản, số, boolean, một node và một node-set. Khi chạy thực tế, `document` phải là DOM Document đã parse từ XML tương ứng.

## 12. Compile XPathExpression và tái sử dụng

Nếu một biểu thức được đánh giá nhiều lần trên các tài liệu khác nhau, có thể compile một lần:

~~~java
XPathExpression countBooks = xpath.compile(
    "count(/catalog/book)"
);

Double count1 = (Double) countBooks.evaluate(
    document1,
    XPathConstants.NUMBER
);

Double count2 = (Double) countBooks.evaluate(
    document2,
    XPathConstants.NUMBER
);
~~~

`XPath.compile()` kiểm tra cú pháp và tạo `XPathExpression`. Lỗi cú pháp thường được báo dưới dạng `XPathExpressionException` khi compile.

Compile expression hữu ích khi cùng một biểu thức được dùng lặp lại. Nó không làm thay đổi kiểu kết quả; mỗi lần evaluate vẫn truyền XPathConstants để chỉ định return type.

Có thể compile riêng các expression cho STRING, NUMBER, BOOLEAN hoặc NODESET nếu ứng dụng cần nhiều phép truy vấn khác nhau. Không dùng một biểu thức trả STRING rồi parse lại cho mọi mục đích nếu XPath có thể trả đúng kiểu trực tiếp.

## 13. Namespace và NamespaceContext ảnh hưởng đến kết quả

Nếu XML có namespace, XPath cần prefix được ánh xạ tới namespace URI. Prefix trong biểu thức XPath do ứng dụng chọn; nó không bắt buộc trùng prefix được viết trong tài liệu XML.

Ví dụ XML:

~~~xml
<catalog xmlns="urn:example:catalog">
    <book id="b1">
        <title>Java Basics</title>
    </book>
</catalog>
~~~

XPath `/catalog/book` không tự khớp với các element thuộc namespace mặc định. Hãy tạo NamespaceContext:

~~~java
final class CatalogNamespaceContext implements NamespaceContext {

    public String getNamespaceURI(String prefix) {
        if ("c".equals(prefix)) {
            return "urn:example:catalog";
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
        if ("urn:example:catalog".equals(namespaceURI)) {
            return "c";
        }

        if (XMLConstants.XML_NS_URI.equals(namespaceURI)) {
            return XMLConstants.XML_NS_PREFIX;
        }

        if (XMLConstants.XMLNS_ATTRIBUTE_NS_URI.equals(namespaceURI)) {
            return XMLConstants.XMLNS_ATTRIBUTE;
        }

        return null;
    }

    public Iterator getPrefixes(String namespaceURI) {
        if ("urn:example:catalog".equals(namespaceURI)) {
            return Collections.singleton("c").iterator();
        }

        if (XMLConstants.XML_NS_URI.equals(namespaceURI)) {
            return Collections.singleton(
                XMLConstants.XML_NS_PREFIX
            ).iterator();
        }

        if (XMLConstants.XMLNS_ATTRIBUTE_NS_URI.equals(namespaceURI)) {
            return Collections.singleton(
                XMLConstants.XMLNS_ATTRIBUTE
            ).iterator();
        }

        return Collections.<String>emptyList().iterator();
    }
}
~~~

Cấu hình và truy vấn:

~~~java
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(new CatalogNamespaceContext());

NodeList books = (NodeList) xpath.evaluate(
    "/c:catalog/c:book",
    document,
    XPathConstants.NODESET
);
~~~

Các import cần cho ví dụ namespace:

~~~java
import java.util.Collections;
import java.util.Iterator;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;
~~~

Ví dụ NamespaceContext rút gọn minh họa một namespace ứng dụng. Trong triển khai tổng quát, `getPrefix()` và `getPrefixes()` phải xử lý mọi namespace được hỗ trợ; iterator phải trả các prefix hợp lệ cho URI tương ứng.

Namespace sai thường khiến NODE/NODESET trả null hoặc danh sách rỗng dù XML có element. Khi gặp kết quả rỗng ngoài dự kiến, kiểm tra namespace URI và prefix trước khi đổi kiểu kết quả.

## 14. XPathConstants không thay đổi ngôn ngữ XPath

`XPathConstants` chỉ chọn kiểu Java để nhận kết quả. Nó không thay đổi cú pháp hay phiên bản ngôn ngữ XPath mà provider hỗ trợ.

API JAXP XPath truyền thống trong Java SE triển khai XPath 1.0. Các hàm như `count()`, `string()`, `number()`, `boolean()`, `contains()`, `starts-with()`, `normalize-space()` và các trục như `child::`, `parent::` là những thành phần thường dùng.

Không mặc định rằng XPath 2.0 hoặc XPath 3.x được hỗ trợ chỉ vì ứng dụng chạy trên JDK mới. Nếu cần tính năng của phiên bản XPath cao hơn, phải chọn provider phù hợp và kiểm tra hợp đồng triển khai; XPathConstants trong JAXP không tự nâng cấp engine.

Đối với biểu thức XPath 1.0, kiểu NUMBER vẫn là Double. Không kỳ vọng XPathConstants có các kiểu Java tùy chỉnh như BigDecimal, LocalDate hoặc enum.

## 15. XPathEvaluationResult trong Java 9+

Java 9 bổ sung API `XPath.evaluateExpression()` và `XPathEvaluationResult` để nhận kết quả có thông tin kiểu thông qua `XPathResultType`.

Ví dụ:

~~~java
XPathEvaluationResult<?> result =
    xpath.evaluateExpression(
        "count(/catalog/book)",
        document
    );

System.out.println(result.type());
System.out.println(result.value());
~~~

`XPathResultType` có các loại tương ứng như BOOLEAN, NUMBER, STRING, NODE, NODESET và ANY. API mới giúp đọc kiểu kết quả từ object trả về thay vì chỉ nhận `Object` từ overload evaluate có QName.

`XPathConstants` vẫn là API chuẩn và tiếp tục dùng được trong Java hiện đại. Khi code cần tương thích Java 5 hoặc Java 8, dùng overload evaluate với XPathConstants. Khi target Java 9+, có thể cân nhắc evaluateExpression nếu muốn API kết quả có type metadata.

Không trộn hai API trong cùng một ví dụ mà không nêu rõ runtime tối thiểu. `XPathEvaluationResult` không có trong Java 5.

## 16. Lỗi kiểu và XPathExpressionException

Một số lỗi thường gặp:

- Biểu thức XPath sai cú pháp.
- Prefix namespace không được ánh xạ đúng.
- Biểu thức không tạo loại dữ liệu tương thích với return type mà provider hỗ trợ.
- Caller cast object về kiểu Java sai.
- Context node không phải node mong đợi hoặc không thuộc tài liệu phù hợp.

`XPathExpressionException` được dùng cho lỗi trong compile/evaluate. `ClassCastException` có thể xuất hiện khi caller ép kiểu object trả về không đúng mapping.

Ví dụ cast đúng:

~~~java
Double count = (Double) xpath.evaluate(
    "count(/catalog/book)",
    document,
    XPathConstants.NUMBER
);
~~~

Cast sai:

~~~java
Integer count = (Integer) xpath.evaluate(
    "count(/catalog/book)",
    document,
    XPathConstants.NUMBER
);
~~~

Kết quả NUMBER được ánh xạ sang Double. Nếu muốn số nguyên trong code Java, nhận Double rồi kiểm tra miền và chuyển đổi tường minh:

~~~java
Double countValue = (Double) xpath.evaluate(
    "count(/catalog/book)",
    document,
    XPathConstants.NUMBER
);

int count = countValue.intValue();
~~~

Chỉ chuyển sang int khi biết kết quả nằm trong miền int và không cần phần lẻ. Không dùng phép chuyển đổi này cho một XPath NUMBER tùy ý có thể chứa NaN, infinity hoặc giá trị ngoài miền.

## 17. XPath và tính an toàn của XML đầu vào

XPathConstants không kiểm soát cách XML được parse. Nếu tài liệu đến từ người dùng hoặc hệ thống bên ngoài, cần cấu hình parser để giảm nguy cơ XXE (XML External Entity), tải DTD ngoài hoặc truy cập tài nguyên ngoài ý muốn.

Một số nguyên tắc:

- Bật secure processing nếu parser hỗ trợ.
- Tắt external general entities và external parameter entities khi ứng dụng không cần chúng.
- Không cho phép tải external DTD hoặc schema tùy tiện.
- Giới hạn kích thước và độ sâu dữ liệu XML theo yêu cầu hệ thống.
- Không ghép trực tiếp dữ liệu người dùng vào XPath expression; dùng biến XPath qua `XPathVariableResolver` để giữ dữ liệu tách khỏi cú pháp truy vấn.
- Không coi việc dùng NODESET hoặc STRING là một biện pháp bảo vệ dữ liệu.

Ví dụ dùng biến XPath thay vì nối ID do người dùng gửi vào chuỗi biểu thức:

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPathVariableResolver;

String inputBookId = userSuppliedBookId;
final String requestedBookId = inputBookId;

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("bookId".equals(name.getLocalPart())) {
            return requestedBookId;
        }

        return null;
    }
});

Node book = (Node) xpath.evaluate(
    "/catalog/book[@id = $bookId]",
    document,
    XPathConstants.NODE
);
~~~

Resolver ở ví dụ được cấu hình cho một biến có tên `bookId`. Trong ứng dụng thực tế, cần định nghĩa rõ các biến được phép và cách xử lý biến không biết; không trả dữ liệu tùy ý cho mọi tên biến.

Các thuộc tính giới hạn external DTD/schema được chuẩn hóa trong JAXP ở các phiên bản Java mới hơn Java 5. Khi cần hỗ trợ runtime cũ, phải xác định rõ khả năng parser đang dùng và cấu hình các feature được hỗ trợ; không nuốt lỗi cấu hình bảo mật rồi tiếp tục parse như thể đã an toàn.

## 18. Chia sẻ XPath và XPathExpression giữa các thread

`XPath` và `XPathExpression` không được bảo đảm thread-safe hoặc reentrant. Không nên dùng chung một instance giữa nhiều thread đồng thời nếu không có đồng bộ hóa rõ ràng.

Các cách triển khai an toàn thường gặp:

- Tạo XPath riêng cho mỗi request hoặc mỗi thread.
- Compile expression riêng theo thread khi cần hiệu năng.
- Đồng bộ truy cập nếu buộc phải chia sẻ một instance.
- Không chia sẻ mutable DOM Document giữa nhiều thread nếu ứng dụng không có cơ chế bảo vệ phù hợp.

`XPathFactory` cũng không nên được giả định thread-safe. Tạo factory/XPath theo phạm vi sử dụng rõ ràng, tránh giữ một instance toàn cục rồi gọi đồng thời mà không kiểm soát.

Tái sử dụng XPathExpression giúp tránh compile lại biểu thức, nhưng không đồng nghĩa có thể chia sẻ expression đó đồng thời giữa mọi thread. Hiệu năng và thread safety là hai vấn đề riêng.

## 19. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ evaluate không returnType tự suy ra kiểu | Nhận chuỗi thay vì số hoặc boolean | Truyền XPathConstants rõ ràng |
| Cast NUMBER sang Integer | ClassCastException | Cast Double rồi chuyển đổi có kiểm tra |
| Dùng STRING để đếm node | Phải parse chuỗi, dễ sai | Dùng NUMBER với count() |
| Dùng NODE khi cần mọi kết quả | Bỏ sót các node còn lại | Dùng NODESET |
| Dùng NODESET rồi cast sang List | ClassCastException | Nhận NodeList hoặc tự chuyển đổi |
| Nghĩ STRING ghép text của toàn node-set | Chỉ nhận string-value của node đầu tiên | Dùng NODESET và duyệt |
| Quên namespace | Kết quả rỗng dù XML có node | Cấu hình NamespaceContext |
| Nghĩ XPathConstants nâng cấp XPath lên 2.0 | Dùng biểu thức provider không hỗ trợ | Kiểm tra phiên bản XPath/provider |
| Nghĩ wait/parse result là cùng một bước | Bỏ qua lỗi parser hoặc expression | Phân biệt parse XML, compile và evaluate |
| Chia sẻ XPathExpression đồng thời | Hành vi không được bảo đảm | Tạo instance theo thread hoặc đồng bộ |
| Dùng XPath expression ghép input tùy tiện | Nguy cơ XPath injection hoặc truy vấn ngoài ý muốn | Dùng resolver/validate input |
| Nghĩ XPathConstants bảo vệ XML khỏi XXE | XML parser vẫn có thể tải external entity | Hardening parser độc lập |

## 20. Ví dụ thực hành: truy vấn catalog bằng nhiều kiểu kết quả

Ví dụ sau thể hiện cách dùng các hằng số trong cùng một luồng xử lý:

~~~java
import java.io.StringReader;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;

public final class XPathConstantsExample {

    public static void main(String[] args) throws Exception {
        String xml =
            "<catalog>"
          + "<book id='b1'><title>Java Basics</title><price>25.50</price></book>"
          + "<book id='b2'><title>XML Guide</title><price>18.00</price></book>"
          + "</catalog>";

        DocumentBuilderFactory documentFactory =
            DocumentBuilderFactory.newInstance();

        documentFactory.setNamespaceAware(true);

        DocumentBuilder documentBuilder =
            documentFactory.newDocumentBuilder();

        Document document = documentBuilder.parse(
            new InputSource(new StringReader(xml))
        );

        XPath xpath = XPathFactory.newInstance().newXPath();

        String title = (String) xpath.evaluate(
            "string(/catalog/book[1]/title)",
            document,
            XPathConstants.STRING
        );

        Double count = (Double) xpath.evaluate(
            "count(/catalog/book)",
            document,
            XPathConstants.NUMBER
        );

        Boolean hasBook = (Boolean) xpath.evaluate(
            "boolean(/catalog/book)",
            document,
            XPathConstants.BOOLEAN
        );

        Node firstBook = (Node) xpath.evaluate(
            "/catalog/book[1]",
            document,
            XPathConstants.NODE
        );

        NodeList allBooks = (NodeList) xpath.evaluate(
            "/catalog/book",
            document,
            XPathConstants.NODESET
        );

        System.out.println("title=" + title);
        System.out.println("count=" + count);
        System.out.println("hasBook=" + hasBook);
        System.out.println("first=" + firstBook.getNodeName());

        for (int i = 0; i < allBooks.getLength(); i++) {
            Node book = allBooks.item(i);
            System.out.println(book.getAttributes()
                .getNamedItem("id").getNodeValue());
        }
    }
}
~~~

Kết quả dự kiến:

~~~text
title=Java Basics
count=2.0
hasBook=true
first=book
b1
b2
~~~

Ví dụ sử dụng API XPath có từ Java 5. Trong ứng dụng production, cần harden parser theo nguồn XML, xử lý exception cụ thể và không dùng tài liệu không tin cậy mà chưa có giới hạn tài nguyên.

## 21. Bài tập tự kiểm tra

### Bài 1 — NUMBER

Biểu thức `count(/catalog/book)` khi đánh giá với `XPathConstants.NUMBER` trả về kiểu Java nào?

**Đáp án:** `Double`.

### Bài 2 — evaluate mặc định

`xpath.evaluate("count(/catalog/book)", document)` trả về String hay Double?

**Đáp án:** String. Muốn nhận Double phải truyền `XPathConstants.NUMBER`.

### Bài 3 — BOOLEAN

Muốn kiểm tra node-set có phần tử hay không, chọn kiểu nào?

**Đáp án:** `XPathConstants.BOOLEAN`; có thể viết biểu thức tường minh bằng `boolean(path)`.

### Bài 4 — NODE và NODESET

Muốn duyệt mọi phần tử book, chọn kiểu nào?

**Đáp án:** `XPathConstants.NODESET`, nhận `NodeList`.

### Bài 5 — STRING

Nếu biểu thức trả node-set có ba title và yêu cầu STRING, XPath có ghép cả ba title không?

**Đáp án:** Không. XPath 1.0 chuyển string-value của node đầu tiên theo document order; nếu node-set rỗng thì trả chuỗi rỗng.

### Bài 6 — NUMBER không hợp lệ

Nếu chuỗi không chuyển được thành số theo quy tắc XPath 1.0, kết quả NUMBER có thể là gì?

**Đáp án:** `Double.NaN`. Kiểm tra bằng `Double.isNaN()`.

### Bài 7 — Namespace

Vì sao `/catalog/book` có thể không tìm thấy element khi XML dùng default namespace?

**Đáp án:** XPath không tự áp default namespace của XML vào tên không prefix. Cần ánh xạ prefix trong NamespaceContext và dùng prefix đó trong expression.

### Bài 8 — Java 9+

API nào bổ sung XPathEvaluationResult để đánh giá biểu thức với metadata kiểu?

**Đáp án:** `XPath.evaluateExpression()`, được bổ sung từ Java 9. XPathConstants vẫn dùng được.

## 22. Ghi nhớ khi áp dụng trong Java hiện đại

**XPathConstants là hợp đồng ánh xạ giữa kiểu kết quả XPath và kiểu object Java.** STRING trả String, NUMBER trả Double, BOOLEAN trả Boolean, NODE trả Node và NODESET trả NodeList. Overload evaluate không có return type mặc định trả String, vì vậy hãy chỉ định hằng số khi cần số, boolean hoặc node.

Chọn NODE khi chỉ cần một node; chọn NODESET khi cần duyệt nhiều node; chọn BOOLEAN khi chỉ cần kiểm tra tồn tại. XPath 1.0 chuyển node-set sang string bằng string-value của node đầu tiên và dùng Double cho số. NamespaceContext phải được cấu hình nếu XML có namespace.

API XPathConstants có từ Java 5 và vẫn được hỗ trợ. Java 9 bổ sung evaluateExpression cùng XPathEvaluationResult; đây là lựa chọn mới hơn khi cần metadata kiểu. Dù dùng API nào, vẫn phải xử lý lỗi parse/compile/evaluate, harden XML parser và quản lý XPath/XPathExpression theo thread an toàn.
