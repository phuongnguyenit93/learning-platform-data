# Biên dịch biểu thức để tái sử dụng

## 1. Vì sao nên biên dịch XPath một lần?

Khi một ứng dụng truy vấn XML lặp đi lặp lại bằng cùng một biểu thức, việc tạo XPath và phân tích cú pháp biểu thức ở mỗi lần gọi là công việc dư thừa. JAXP cung cấp `XPath.compile(String)` để biên dịch biểu thức thành một đối tượng `XPathExpression` có thể đánh giá nhiều lần.

Luồng xử lý thường dùng:

1. Tạo `XPathFactory` và `XPath`.
2. Cấu hình namespace, variable resolver hoặc function resolver cần thiết.
3. Gọi `compile(expression)` một lần.
4. Dùng `XPathExpression.evaluate(...)` nhiều lần trên các node hoặc tài liệu khác nhau.

`javax.xml.xpath` được đưa vào Java 5 và vẫn là API chuẩn trong Java hiện đại. API JAXP tích hợp của Java hỗ trợ XPath 1.0; nếu cần XPath 2.0 hoặc 3.1, cần một engine riêng có hỗ trợ phiên bản đó.

## 2. Phân biệt XPath, XPathExpression và XPathFactory

Ba kiểu chính có trách nhiệm khác nhau:

| Kiểu | Trách nhiệm |
|---|---|
| `XPathFactory` | Tạo đối tượng XPath cho một object model, thường là DOM |
| `XPath` | Giữ cấu hình namespace, variable resolver, function resolver và biên dịch biểu thức |
| `XPathExpression` | Biểu diễn biểu thức đã biên dịch và thực hiện evaluate |

Ví dụ tối thiểu:

```java
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;

XPath xpath = XPathFactory.newInstance().newXPath();

XPathExpression expression =
        xpath.compile("/catalog/book/title");
```

Sau khi compile thành công, có thể đánh giá biểu thức trên nhiều context node khác nhau mà không cần gọi compile lại.

## 3. Compile một lần, evaluate nhiều lần

Ví dụ có nhiều tài liệu XML cùng cấu trúc. Biểu thức lấy tiêu đề sách chỉ cần biên dịch một lần:

```java
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import javax.xml.xpath.XPathConstants;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

XPath xpath = XPathFactory.newInstance().newXPath();

XPathExpression titles =
        xpath.compile("/catalog/book/title");

for (Document document : documents) {
    NodeList nodes = (NodeList) titles.evaluate(
            document, XPathConstants.NODESET);

    for (int i = 0; i < nodes.getLength(); i++) {
        System.out.println(nodes.item(i).getTextContent());
    }
}
```

`documents` là tập các DOM Document được tạo từ nguồn XML của ứng dụng. Mỗi lần evaluate dùng một context khác nhưng tái sử dụng cùng biểu thức đã biên dịch.

Lợi ích chính là tránh phân tích cú pháp lại chuỗi XPath. Biểu thức vẫn được thực thi trên từng context; compile không lưu kết quả truy vấn và cũng không biến các DOM thành cache.

## 4. Compile và evaluate có chi phí khác nhau

Có thể tách chi phí theo các giai đoạn:

| Giai đoạn | Công việc |
|---|---|
| Tạo factory/XPath | Khởi tạo đối tượng và chọn provider |
| Compile | Phân tích cú pháp và chuẩn bị biểu thức |
| Evaluate | Duyệt context XML và tạo kết quả |
| Chuyển đổi kết quả | Chuyển sang NodeList, String, Number hoặc Boolean |

Tái sử dụng XPathExpression loại bỏ việc compile lặp lại, nhưng không loại bỏ chi phí duyệt DOM. Một biểu thức chọn nhiều node vẫn phải tìm các node phù hợp trong từng tài liệu.

Nếu truy vấn chỉ chạy đúng một lần, lợi ích compile một lần có thể không đáng kể. Với biểu thức cố định chạy trên nhiều tài liệu hoặc nhiều context node, việc tái sử dụng thường rõ ràng và hiệu quả hơn.

## 5. Chọn kiểu kết quả bằng XPathConstants

`XPathExpression.evaluate(Object, QName)` cho phép chỉ định kiểu kết quả. Các hằng số phổ biến nằm trong `XPathConstants`:

| Hằng số | Kiểu Java nhận được | Ý nghĩa |
|---|---|---|
| `XPathConstants.NODESET` | `NodeList` | Tập node |
| `XPathConstants.NODE` | `Node` | Một node hoặc null |
| `XPathConstants.STRING` | `String` | Giá trị chuỗi |
| `XPathConstants.NUMBER` | `Double` | Giá trị số XPath |
| `XPathConstants.BOOLEAN` | `Boolean` | Giá trị đúng/sai |

Ví dụ:

```java
XPathExpression expression = xpath.compile(
        "string(/catalog/book[1]/price)");

String priceText = (String) expression.evaluate(
        document, XPathConstants.STRING);

Double price = (Double) expression.evaluate(
        document, XPathConstants.NUMBER);

Boolean hasPrice = (Boolean) expression.evaluate(
        document, XPathConstants.BOOLEAN);
```

Kiểu kết quả được chọn tại lúc evaluate; không cần compile lại cùng biểu thức chỉ vì muốn lấy kết quả theo kiểu khác. Ví dụ trên dùng biểu thức trả về chuỗi giá: NUMBER chuyển chuỗi số thành Double, còn BOOLEAN kiểm tra chuỗi có rỗng hay không. Chọn kiểu trả về phù hợp với ý nghĩa của biểu thức; conversion không tự xác minh dữ liệu nghiệp vụ.

Với node-set, chuyển sang string thường lấy string-value của node đầu tiên theo thứ tự document.

## 6. Ví dụ dùng một biểu thức cho nhiều kiểu kết quả

Biểu thức cố định có thể được evaluate với các kiểu trả về khác nhau nếu conversion phù hợp. Ví dụ dưới đây giả định node text đầu tiên của stock chứa một chuỗi số hợp lệ:

```java
XPathExpression expression =
        XPathFactory.newInstance()
                .newXPath()
                .compile("/catalog/stock/text()");

NodeList stockNodes = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);

Double firstStockValue = (Double) expression.evaluate(
        document, XPathConstants.NUMBER);

Boolean hasStock = (Boolean) expression.evaluate(
        document, XPathConstants.BOOLEAN);
```

Với node-set, conversion sang NUMBER dùng string-value của node đầu tiên rồi chuyển thành số; conversion sang BOOLEAN kiểm tra node-set có rỗng hay không. `NODESET` vẫn là lựa chọn tự nhiên khi cần duyệt mọi node.

Trong code sản phẩm, nên chọn kiểu trả về phản ánh ý định để tránh ép kiểu sai hoặc mất thông tin.

## 7. Dùng evaluate(Object) khi cần chuỗi

Overload `evaluate(Object item)` trả về String và tương đương việc yêu cầu kiểu `XPathConstants.STRING`:

```java
XPathExpression title =
        xpath.compile("string(/catalog/book[1]/title)");

String value = title.evaluate(document);
```

Dùng dạng này khi biểu thức đã chủ động trả về string, ví dụ dùng hàm XPath `string(...)`. Nếu cần lấy node để đọc thuộc tính, parent hoặc các node con, hãy yêu cầu NODE hoặc NODESET.

Không nhầm String trả về với XML serialization của node. Đây là string-value theo quy tắc XPath.

## 8. Evaluate trên Document, Element hoặc Node

Tham số context của `evaluate(Object item, QName returnType)` có thể là DOM Node. Vì vậy có thể biên dịch biểu thức tương đối rồi dùng trên nhiều phần tử:

```java
XPathExpression code =
        xpath.compile("child::code/text()");

for (int i = 0; i < records.getLength(); i++) {
    Node record = records.item(i);

    String value = (String) code.evaluate(
            record, XPathConstants.STRING);

    System.out.println(value);
}
```

Biểu thức `child::code/text()` được đánh giá tương đối từ từng record. Cách này hữu ích khi đã có NodeList cha và muốn áp dụng cùng một quy tắc cho từng phần tử.

Cần phân biệt context node với node được chọn trong biểu thức tuyệt đối. Biểu thức bắt đầu bằng dấu / thường đi từ root của tài liệu, còn biểu thức tương đối bắt đầu từ context node hiện tại.

## 9. Tái sử dụng biểu thức trên nhiều tài liệu

Một XPathExpression có thể evaluate trên nhiều DOM Document tuần tự:

```java
XPathExpression activeNames = xpath.compile(
        "/users/user[@active='true']/name/text()");

for (Document document : loadedDocuments) {
    NodeList names = (NodeList) activeNames.evaluate(
            document, XPathConstants.NODESET);

    for (int i = 0; i < names.getLength(); i++) {
        System.out.println(names.item(i).getNodeValue());
    }
}
```

Biểu thức chỉ mô tả cách truy vấn; mỗi lần evaluate vẫn sử dụng cây DOM được truyền vào. Thay đổi nội dung của một DOM có thể làm kết quả của lần evaluate kế tiếp thay đổi.

Không lưu NodeList từ tài liệu trước rồi dùng nó như kết quả của tài liệu sau. Mỗi lần evaluate trả kết quả gắn với context tương ứng.

## 10. Biểu thức tương đối giúp tái sử dụng theo context

Biểu thức tuyệt đối thường gắn với cấu trúc từ document root. Biểu thức tương đối có thể áp dụng cho nhiều loại node cùng vai trò:

```java
XPathExpression email =
        xpath.compile("contact/email/text()");

NodeList customers = (NodeList) xpath.compile(
        "/customers/customer")
        .evaluate(document, XPathConstants.NODESET);

for (int i = 0; i < customers.getLength(); i++) {
    String address = (String) email.evaluate(
            customers.item(i), XPathConstants.STRING);

    System.out.println(address);
}
```

Trong ví dụ này, biểu thức email có thể được dùng lại trên từng customer. Biểu thức chọn customer được compile ngay tại chỗ vì chỉ dùng một lần; nếu nó cũng được chạy lặp lại, hãy giữ một XPathExpression riêng.

Cần đảm bảo context node có cấu trúc phù hợp với biểu thức tương đối.

## 11. Namespace phải được cấu hình trước khi compile

Khi XML dùng namespace, biểu thức XPath phải tham chiếu namespace bằng prefix được ánh xạ qua `NamespaceContext`:

```xml
<catalog xmlns="urn:example:catalog">
    <book>
        <title>Java</title>
    </book>
</catalog>
```

Prefix trong XPath do ứng dụng tự chọn, không bắt buộc trùng prefix hoặc default namespace trong XML:

DOM cũng phải được parse ở chế độ namespace-aware. Nếu `DocumentBuilderFactory` không bật `setNamespaceAware(true)`, các node có thể không mang namespace URI cần thiết để biểu thức có prefix khớp đúng.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;

NamespaceContext namespaceContext = new NamespaceContext() {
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
        return null;
    }

    public Iterator getPrefixes(String namespaceURI) {
        List prefixes = new ArrayList();
        String prefix = getPrefix(namespaceURI);
        if (prefix != null) {
            prefixes.add(prefix);
        }
        return prefixes.iterator();
    }
};

xpath.setNamespaceContext(namespaceContext);

XPathExpression title = xpath.compile("/c:catalog/c:book/c:title");
```

Ví dụ NamespaceContext dùng raw collection để giữ cú pháp tương thích Java 5; code mới có thể dùng generic `Iterator<String>` và `List<String>`.

## 12. Default namespace của XML không tự áp dụng cho XPath

Một lỗi thường gặp là viết XPath không có prefix dù các phần tử XML thuộc default namespace:

```xml
<catalog xmlns="urn:example:catalog">
    <book/>
</catalog>
```

Biểu thức `/catalog/book` không chọn các phần tử trong namespace trên theo quy tắc XPath 1.0. Tên không prefix trong XPath được hiểu là tên không namespace.

Cần ánh xạ prefix do ứng dụng chọn:

```java
xpath.setNamespaceContext(namespaceContext);

XPathExpression books =
        xpath.compile("/c:catalog/c:book");
```

Đây là một trong những lý do cấu hình namespace phải được thiết lập trước khi compile và được xem là một phần của cấu hình biểu thức.

## 13. Variable resolver giúp tái sử dụng biểu thức an toàn

Nếu cần lọc theo một giá trị, không nên nối chuỗi đầu vào vào XPath. Dùng biến XPath và `XPathVariableResolver`:

```java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPathVariableResolver;

final String requiredStatus = "active";

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("status".equals(name.getLocalPart())) {
            return requiredStatus;
        }
        throw new IllegalArgumentException("Unknown XPath variable: " + name);
    }
});

XPathExpression byStatus =
        xpath.compile("/users/user[@status=$status]");
```

Resolver trả về giá trị Java cho biến `$status` trong lúc evaluate. Giá trị được xem như dữ liệu, không được phân tích lại thành cú pháp XPath. Điều này giúp tránh XPath injection do nối chuỗi không tin cậy.

Resolver cần được cấu hình trước khi compile. Không thay resolver hoặc cấu hình namespace sau khi compile với kỳ vọng expression đã biên dịch sẽ cập nhật; hãy tạo XPath và compile expression mới khi static context thay đổi.

## 14. Biến động theo mỗi lần evaluate

JAXP XPath 1.0 không cung cấp tham số biến trực tiếp trên method `evaluate`. Giá trị biến được cung cấp qua resolver gắn với XPath khi biên dịch.

Nếu mỗi lần evaluate cần giá trị biến khác nhau, có thể thiết kế resolver có trạng thái được kiểm soát, nhưng phải tránh thay đổi trạng thái trong lúc một lần evaluate đang chạy. Vì XPathExpression không thread-safe, cách đơn giản và an toàn hơn thường là tạo resolver/XPathExpression riêng cho từng tác vụ hoặc từng cấu hình giá trị.

Không dùng cách nối giá trị vào biểu thức để giả lập parameter binding. Nếu thật sự cần một biểu thức có static context khác, compile một expression tương ứng và quản lý vòng đời/cache rõ ràng.

## 15. Function resolver và hàm mở rộng

`XPath.setXPathFunctionResolver` cho phép cung cấp hàm mở rộng cho namespace/hàm mà engine hỗ trợ:

```java
import java.util.List;
import javax.xml.namespace.QName;
import javax.xml.xpath.XPathFunction;
import javax.xml.xpath.XPathFunctionResolver;

xpath.setXPathFunctionResolver(new XPathFunctionResolver() {
    public XPathFunction resolveFunction(
            QName functionName, int arity) {
        if ("urn:example:catalog".equals(
                functionName.getNamespaceURI())
                && "trimCode".equals(
                        functionName.getLocalPart())
                && arity == 1) {
            return new XPathFunction() {
                public Object evaluate(List arguments) {
                    String value = String.valueOf(arguments.get(0));
                    return value.trim();
                }
            };
        }
        return null;
    }
});

xpath.setNamespaceContext(namespaceContext);

XPathExpression normalized =
        xpath.compile("c:trimCode(string(@code))");
```

Đây là cơ chế mở rộng phụ thuộc provider và cấu hình. Không phải mọi engine hoặc môi trường đều hỗ trợ cùng tập hàm mở rộng. Resolver phải được cấu hình trước compile; chỉ bật hàm cần thiết và không để biểu thức không tin cậy gọi các hàm có quyền truy cập hệ thống.

## 16. Lỗi compile và lỗi evaluate là hai giai đoạn khác nhau

`XPath.compile(String)` có thể ném `XPathExpressionException` khi biểu thức sai cú pháp hoặc không thể biên dịch:

```java
try {
    XPathExpression expression = xpath.compile(
            "/catalog/book[");
} catch (XPathExpressionException e) {
    // Biểu thức XPath không hợp lệ.
}
```

Evaluate cũng có thể ném XPathExpressionException khi engine không thể thực thi biểu thức trên context hoặc resolver gặp lỗi. Vì vậy cần phân biệt:

- Lỗi compile: biểu thức không được chấp nhận.
- Lỗi evaluate: biểu thức đã biên dịch nhưng lần thực thi thất bại.
- Kết quả rỗng: biểu thức hợp lệ nhưng không tìm thấy node phù hợp.
- Giá trị scalar false/empty/zero: kết quả hợp lệ theo kiểu trả về, không phải lỗi compile.

Không bắt mọi exception rồi biến thành kết quả rỗng; điều đó che khuất lỗi cú pháp, lỗi dữ liệu và lỗi cấu hình.

## 17. Tái sử dụng không đồng nghĩa thread-safe

`XPath` và `XPathExpression` đều không được bảo đảm thread-safe hoặc reentrant theo hợp đồng JAXP. Không dùng đồng thời một instance để cấu hình, compile hoặc evaluate từ nhiều thread; đặc biệt không gọi evaluate đồng thời trên cùng một XPathExpression.

Một chiến lược đơn giản là mỗi thread giữ expression riêng:

```java
private static final ThreadLocal<XPathExpression> EXPRESSION =
        new ThreadLocal<XPathExpression>() {
            protected XPathExpression initialValue() {
                try {
                    XPath xpath = XPathFactory.newInstance().newXPath();
                    return xpath.compile("/catalog/book/title");
                } catch (XPathExpressionException e) {
                    throw new IllegalStateException(e);
                }
            }
        };

static String findTitle(Document document)
        throws XPathExpressionException {
    return (String) EXPRESSION.get().evaluate(
            document, XPathConstants.STRING);
}
```

Mẫu này biên dịch một lần cho mỗi thread và tái sử dụng tuần tự trong thread đó. Với executor có nhiều worker, số expression được tạo tương ứng số thread sử dụng ThreadLocal.

Cũng cần bảo đảm DOM Document không bị sửa đồng thời khi thread khác đang evaluate. Tính thread-safety của expression không làm cho DOM tự động thread-safe.

## 18. Tạo expression theo request hoặc theo worker

Các lựa chọn quản lý vòng đời thường gặp:

| Cách quản lý | Khi phù hợp | Lưu ý |
|---|---|---|
| Compile mỗi lần gọi | Ít truy vấn hoặc biểu thức thay đổi liên tục | Đơn giản nhưng tốn compile |
| Giữ một expression và evaluate tuần tự | Một thread sở hữu expression | Dễ tái sử dụng |
| ThreadLocal expression | Nhiều worker chạy song song | Mỗi thread có instance riêng |
| Pool expression | Có quản lý acquire/release rõ ràng | Phức tạp hơn; không chia sẻ đồng thời |
| Cache expression | Nhiều request dùng cùng cấu hình | Key phải bao gồm static context; cần giới hạn kích thước |

Không dùng một static XPathExpression duy nhất cho mọi request đồng thời chỉ vì expression không thay đổi.

Nếu dùng lock để tuần tự hóa evaluate trên một instance, cần cân nhắc contention. Tạo instance theo worker thường dễ kiểm soát hơn.

## 19. Cache biểu thức cần tính cả static context

Nếu cache chỉ dùng chuỗi XPath làm key, có thể trả nhầm expression được compile với namespace hoặc resolver khác.

Một cache đúng nghĩa cần tính tới ít nhất:

- Chuỗi biểu thức.
- Namespace mapping.
- Cấu hình variable resolver.
- Cấu hình function resolver.
- Provider/object model và các thiết lập ảnh hưởng compilation.

Resolver có trạng thái động làm cache khó kiểm soát hơn. Nên ưu tiên resolver bất biến và cache theo một cấu hình xác định. Cache cần có giới hạn kích thước hoặc eviction để tránh biểu thức động làm tăng bộ nhớ vô hạn.

Không cache đối tượng XPathExpression rồi chia sẻ giữa các thread. Có thể cache factory/configuration hoặc cache theo thread tùy yêu cầu và đặc tính provider, nhưng từng expression phải có chủ sở hữu rõ ràng.

## 20. Compile biểu thức cố định thành hằng số theo vòng đời phù hợp

Với ứng dụng một thread hoặc component chỉ xử lý tuần tự, có thể khởi tạo expression khi tạo component:

```java
public final class CatalogQueries {
    private final XPathExpression bookTitles;

    public CatalogQueries() {
        try {
            XPath xpath = XPathFactory.newInstance().newXPath();
            bookTitles = xpath.compile("/catalog/book/title/text()");
        } catch (XPathExpressionException e) {
            throw new IllegalStateException(
                    "Cannot compile catalog XPath", e);
        }
    }

    public NodeList findTitles(Document document)
            throws XPathExpressionException {
        return (NodeList) bookTitles.evaluate(
                document, XPathConstants.NODESET);
    }
}
```

Class này chỉ phù hợp nếu instance được dùng tuần tự. Nếu CatalogQueries được chia sẻ giữa nhiều thread, cần tạo expression riêng theo thread/request hoặc đồng bộ hóa truy cập.

Việc compile ở constructor giúp phát hiện lỗi biểu thức sớm khi component được khởi tạo, thay vì đợi tới request đầu tiên.

## 21. XPathExpression không cache kết quả và không đóng băng DOM

Compile expression chỉ chuẩn bị cách đánh giá biểu thức. Nó không lưu snapshot của tài liệu và không giữ kết quả truy vấn trước.

Ví dụ:

```java
XPathExpression names =
        xpath.compile("/users/user/name/text()");

NodeList before = (NodeList) names.evaluate(
        document, XPathConstants.NODESET);

// Ứng dụng thêm một user vào DOM tại đây.

NodeList after = (NodeList) names.evaluate(
        document, XPathConstants.NODESET);
```

Lần evaluate sau truy vấn cây DOM tại thời điểm đó. Kết quả có thể khác nếu DOM đã thay đổi.

Không nhầm XPathExpression với compiled query cache kết quả. Nếu cần cache kết quả, ứng dụng phải tự xác định key, invalidation và tính nhất quán khi dữ liệu XML thay đổi.

## 22. Bảo vệ XML đầu vào trước khi chạy XPath

XPath đánh giá trên XML đã được parse. Rủi ro XXE và entity expansion chủ yếu nằm ở parser tạo DOM, không được giải quyết chỉ bằng compile XPath hoặc secure processing của XPath engine.

Khi parse XML không tin cậy, cấu hình parser để tắt DTD/external entities theo khả năng provider và fail closed nếu yêu cầu bảo mật không được hỗ trợ:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;

static DocumentBuilderFactory secureFactory()
        throws ParserConfigurationException {
    DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

    factory.setNamespaceAware(true);
    factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
    factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl", true);
    factory.setFeature(
            "http://xml.org/sax/features/external-general-entities", false);
    factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities", false);
    factory.setXIncludeAware(false);
    factory.setExpandEntityReferences(false);

    return factory;
}
```

Một số feature URI phụ thuộc parser/provider; `setXIncludeAware(false)` cũng có thể không được provider hỗ trợ. Nếu cấu hình bắt buộc ném ParserConfigurationException hoặc UnsupportedOperationException, không âm thầm bỏ qua khi xử lý dữ liệu không tin cậy. Kiểm tra tài liệu parser đang triển khai.

Sau khi parse an toàn, dùng XPathExpression trên DOM. Không xem XPath compile là hàng rào thay thế XML parser hardening.

## 23. Tránh XPath injection và biểu thức không tin cậy

Không ghép input trực tiếp vào chuỗi biểu thức:

```java
// Không an toàn khi userInput chứa dấu nháy hoặc cú pháp XPath.
String query = "/users/user[name='" + userInput + "']";
XPathExpression expression = xpath.compile(query);
```

Dùng biến XPath:

```java
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("name".equals(name.getLocalPart())) {
            return userInput;
        }
        throw new IllegalArgumentException("Unknown XPath variable: " + name);
    }
});

XPathExpression expression =
        xpath.compile("/users/user[name=$name]");
```

Resolver biến giá trị đầu vào thành dữ liệu của biểu thức, không phải cú pháp. Tuy nhiên, người dùng không nên được phép gửi toàn bộ XPath tùy ý nếu ứng dụng không muốn họ truy vấn những phần dữ liệu ngoài phạm vi. Hãy giới hạn biểu thức và context theo quyền truy cập.

## 24. Giới hạn của XPath JAXP tích hợp

API `javax.xml.xpath` trong JDK cung cấp mô hình XPath 1.0. Không nên mặc định rằng một biểu thức XPath 2.0/3.1 hoặc tính năng của một thư viện cụ thể sẽ chạy được trên provider JAXP mặc định.

Một số khác biệt cần biết:

- XPath 1.0 có các kiểu node-set, string, number và boolean.
- Các hàm và cú pháp của XPath 2.0/3.1 không mặc nhiên có sẵn.
- Extension function phụ thuộc provider.
- NamespaceContext và resolver phải được cấu hình theo API JAXP.
- Hành vi tối ưu nội bộ của engine có thể khác giữa provider.

Nếu yêu cầu sản phẩm vượt XPath 1.0, chọn engine có hỗ trợ phiên bản mong muốn, kiểm tra license, bảo trì và khả năng tích hợp JAXP. Không giả định nâng JDK tự động nâng ngôn ngữ XPath mặc định.

## 25. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Compile lại cùng biểu thức trong vòng lặp | Lặp chi phí parse/compile | Compile một lần rồi evaluate nhiều lần |
| Dùng cùng XPathExpression đồng thời nhiều thread | Race condition hoặc hành vi không xác định | Instance riêng theo thread/request |
| Chỉ cache theo chuỗi expression | Dùng nhầm namespace/resolver context | Cache key bao gồm static context |
| Cấu hình namespace sau compile | Expression đã compile không dùng cấu hình mới như mong đợi | Cấu hình trước compile |
| Dùng tên không prefix với default namespace XML | Không tìm thấy element | Đăng ký prefix trong NamespaceContext |
| Nối input vào XPath | XPath injection hoặc lỗi quote | Dùng XPathVariableResolver |
| Nhầm compile với cache kết quả | Kỳ vọng kết quả cũ tự được tái sử dụng | Evaluate lại trên context hiện tại |
| Đọc NODESET rồi ép sang Node | ClassCastException | Chọn đúng XPathConstants |
| Dùng String để kỳ vọng XML serialization | Nhận string-value thay vì markup | Lấy Node/NodeList và serialize riêng |
| Bỏ qua XPathExpressionException | Che lỗi cú pháp hoặc evaluate | Xử lý compile/evaluate riêng |
| Dùng XPath để bảo vệ XML khỏi XXE | XML parser vẫn có thể tải external entity | Hardening DocumentBuilderFactory |
| Giả định JDK có XPath 2.0/3.1 | Compile lỗi hoặc thiếu hàm | Chọn engine có hỗ trợ rõ ràng |
| Dùng expression compile một lần như singleton đa luồng | Vi phạm giới hạn thread-safety | ThreadLocal, pool hoặc instance riêng |

## 26. Bài thực hành

**Bối cảnh:** Một dịch vụ nhận nhiều tài liệu XML cùng schema và thường xuyên truy vấn mã khách hàng, trạng thái đơn hàng và danh sách sản phẩm.

### Bài A — Compile và reuse

1. Tạo XPathFactory và XPath.
2. Compile một biểu thức lấy mã đơn hàng.
3. Evaluate biểu thức trên nhiều Document.
4. Đếm số lần compile và evaluate.
5. Giải thích phần công việc nào được tái sử dụng và phần nào vẫn chạy lại.

### Bài B — Kiểu kết quả

1. Dùng NODESET để lấy danh sách order.
2. Dùng STRING để lấy một mã.
3. Dùng NUMBER để đếm hoặc chuyển đổi số.
4. Dùng BOOLEAN để kiểm tra điều kiện.
5. So sánh evaluate(Object) với evaluate(Object, XPathConstants.STRING).

### Bài C — Namespace và variable

1. Tạo XML có default namespace.
2. Cấu hình NamespaceContext với prefix do ứng dụng chọn.
3. Compile biểu thức có prefix.
4. Cấu hình XPathVariableResolver và lọc theo trạng thái.
5. Thử input chứa dấu nháy để xác minh không nối chuỗi XPath.

### Bài D — Thread safety và cache

1. Thử evaluate tuần tự trên một expression.
2. Tạo expression riêng cho từng worker.
3. Không chia sẻ expression đồng thời giữa các thread.
4. Thiết kế cache có namespace mapping trong key.
5. Đo compile/evaluate với số tài liệu đại diện.

### Bài E — XML an toàn và lỗi

1. Parse XML với DTD/external entities bị vô hiệu hóa.
2. Thử XML có DOCTYPE và xác minh parser từ chối theo policy.
3. Thử biểu thức sai cú pháp để bắt lỗi compile.
4. Thử biểu thức hợp lệ nhưng không tìm thấy node.
5. Phân biệt lỗi parser, lỗi compile, lỗi evaluate và kết quả rỗng.

**Tiêu chí hoàn thành:** biên dịch XPath một lần và tái sử dụng tuần tự đúng cách, chọn đúng return type, cấu hình namespace/variable trước compile, tránh chia sẻ expression đồng thời, hiểu giới hạn XPath 1.0 và bảo vệ parser XML đầu vào.

## 27. Ghi nhớ trọng tâm

- `XPath.compile(String)` biên dịch biểu thức thành `XPathExpression` để tái sử dụng.
- Compile một lần giúp tránh parse lại biểu thức; mỗi lần evaluate vẫn chạy trên context XML được truyền vào.
- `XPathExpression.evaluate(Object, QName)` hỗ trợ NODESET, NODE, STRING, NUMBER và BOOLEAN.
- `evaluate(Object)` trả String; đây là string-value XPath, không phải XML serialization.
- Tái sử dụng expression trên nhiều Document hoặc Node tuần tự được hỗ trợ.
- Cấu hình NamespaceContext, XPathVariableResolver và XPathFunctionResolver trước khi compile.
- XPath prefix do ứng dụng chọn; default namespace của XML không tự áp dụng cho tên XPath không prefix.
- Dùng biến XPath thay vì nối dữ liệu người dùng vào expression.
- XPathExpression không được bảo đảm thread-safe hoặc reentrant; tạo instance riêng theo thread/request hoặc tuần tự hóa truy cập.
- DOM được truyền vào cũng cần được quản lý an toàn nếu nhiều thread cùng truy cập hoặc sửa.
- Cache expression cần tính cả static context và có giới hạn kích thước.
- Compile không cache kết quả và không đóng băng DOM.
- Hardening XML parser để chống XXE; XPath không thay thế bảo mật parser.
- JAXP XPath tích hợp trong Java cung cấp XPath 1.0; XPath 2.0/3.1 cần engine riêng.
- `javax.xml.xpath` là API từ Java 5 và vẫn áp dụng trong Java hiện đại.

### Tài liệu tham khảo chuẩn

- [Java SE API — XPath](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPath.html)
- [Java SE API — XPathExpression](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathExpression.html)
- [Java SE API — XPathFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathFactory.html)
- [Java SE API — XPathConstants](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathConstants.html)
- [Java SE API — NamespaceContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/namespace/NamespaceContext.html)
- [Java SE API — DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html)
- [W3C — XML Path Language (XPath) 1.0](https://www.w3.org/TR/1999/REC-xpath-19991116/)
