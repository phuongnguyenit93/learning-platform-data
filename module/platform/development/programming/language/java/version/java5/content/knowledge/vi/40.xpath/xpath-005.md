# XPathFactory, XPath và XPathExpression

## 1. Ba thành phần trong API XPath của Java

Java cung cấp API chuẩn `javax.xml.xpath` để truy vấn dữ liệu XML bằng biểu thức XPath. Ba thành phần chính có vai trò khác nhau:

- `XPathFactory` tạo đối tượng `XPath` cho object model được hỗ trợ, thông thường là DOM.
- `XPath` cấu hình resolver và biên dịch hoặc đánh giá biểu thức XPath.
- `XPathExpression` là biểu thức đã biên dịch, có thể được đánh giá nhiều lần trên các node hoặc document phù hợp.

Luồng làm việc phổ biến:

1. Parse XML thành DOM bằng JAXP.
2. Tạo `XPathFactory`.
3. Tạo `XPath` từ factory.
4. Thiết lập namespace, variable hoặc function resolver nếu cần.
5. Compile biểu thức thành `XPathExpression`.
6. Evaluate biểu thức trên `Document` hoặc một node context.
7. Chuyển kết quả theo kiểu `QName` mong muốn.

API `javax.xml.xpath` được đưa vào từ Java 5 và vẫn là API chuẩn trong Java hiện đại. Ví dụ trong bài dùng cú pháp Java 5, không dựa vào lambda, try-with-resources hoặc các API XPath được bổ sung ở JDK mới hơn.

Bài thuộc chương **XPath** của module `JAVA_VERSION_JAVA5`. Module tập trung vào nền tảng Java 5 còn thiết thực hiện nay; vì vậy nội dung ưu tiên JAXP, DOM và XPath API chuẩn, đồng thời nêu rõ giới hạn XPath 1.0 và các điểm bảo mật khi xử lý XML không đáng tin cậy.

## 2. Chuẩn bị XML thành DOM

XPath đánh giá biểu thức trên một object model. Với JAXP tiêu chuẩn của Java, cách dùng phổ biến là parse XML thành DOM rồi truyền `Document` hoặc `Node` vào XPath.

Ví dụ XML:

```xml
<catalog>
    <book id="b-101">
        <title>Java Foundations</title>
        <price>29.50</price>
    </book>
    <book id="b-102">
        <title>XML Processing</title>
        <price>35.00</price>
    </book>
</catalog>
```

Parse thành DOM:

```java
String xml =
        "<catalog>"
        + "<book id='b-101'>"
        + "<title>Java Foundations</title>"
        + "<price>29.50</price>"
        + "</book>"
        + "<book id='b-102'>"
        + "<title>XML Processing</title>"
        + "<price>35.00</price>"
        + "</book>"
        + "</catalog>";

DocumentBuilderFactory documentFactory =
        DocumentBuilderFactory.newInstance();

documentFactory.setNamespaceAware(true);

DocumentBuilder documentBuilder =
        documentFactory.newDocumentBuilder();

Document document = documentBuilder.parse(
        new InputSource(new StringReader(xml))
);
```

Các import cần thiết trong một lớp Java đầy đủ:

```java
import java.io.StringReader;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;
```

`setNamespaceAware(true)` rất quan trọng khi XML có namespace. Nếu parser không namespace-aware, truy vấn theo namespace có thể không hoạt động như mong đợi.

### 2.1. Parse XML từ file hoặc stream

Trong ứng dụng, XML thường đến từ file, HTTP response hoặc message queue:

```java
Document document = documentBuilder.parse(
        new File("/srv/data/catalog.xml")
);
```

Hoặc từ stream:

```java
Document document = documentBuilder.parse(inputStream);
```

XPath không thay thế bước parse. Nếu parse thất bại vì XML malformed, lỗi xuất hiện ở parser trước khi biểu thức XPath được đánh giá.

### 2.2. Bảo vệ parser khi xử lý XML không đáng tin cậy

Rủi ro XXE và truy cập tài nguyên ngoài xuất phát từ cách parser xử lý DTD, entity và external resource. Việc dùng XPath không tự bảo vệ ứng dụng khỏi các rủi ro này.

Tối thiểu, bật secure processing:

```java
DocumentBuilderFactory documentFactory =
        DocumentBuilderFactory.newInstance();

documentFactory.setNamespaceAware(true);
documentFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING,
        true
);
```

Với JDK hiện đại, cấu hình thêm giới hạn truy cập external DTD và schema theo hỗ trợ của JAXP implementation:

```java
documentFactory.setAttribute(
        XMLConstants.ACCESS_EXTERNAL_DTD,
        ""
);

documentFactory.setAttribute(
        XMLConstants.ACCESS_EXTERNAL_SCHEMA,
        ""
);
```

Các hằng số giới hạn external access có từ Java 7. Nếu source cần compile bằng Java 5, không dùng đoạn cấu hình Java 7+ này; hãy dùng các feature bảo vệ tương thích với parser được triển khai và kiểm thử cấu hình trên đúng JAXP provider. Với ứng dụng mới, phải xác minh parser thực sự từ chối external entity theo chính sách của hệ thống, không chỉ giả định bật một cờ là đủ.

## 3. XPathFactory: tạo bộ máy XPath

`XPathFactory` là điểm khởi đầu để tạo `XPath`:

```java
XPathFactory factory = XPathFactory.newInstance();
XPath xpath = factory.newXPath();
```

`newInstance()` tìm implementation XPath phù hợp với object model mặc định. Với JAXP DOM, đây là lựa chọn thông dụng.

### 3.1. Kiểm tra object model được hỗ trợ

`XPathFactory` có thể kiểm tra một object model URI:

```java
String domUri = XPathFactory.DEFAULT_OBJECT_MODEL_URI;

XPathFactory factory = XPathFactory.newInstance();

if (!factory.isObjectModelSupported(domUri)) {
    throw new IllegalStateException(
            "DOM XPath object model is not supported"
    );
}
```

Hằng số `DEFAULT_OBJECT_MODEL_URI` biểu thị object model mặc định của API. Không nên tự tạo URI tùy ý nếu không có implementation hỗ trợ URI đó.

### 3.2. Lỗi khi tạo factory

`XPathFactory.newInstance()` có thể ném `XPathFactoryConfigurationException` nếu không tìm được hoặc không thể cấu hình implementation phù hợp.

Ví dụ chuyển lỗi cấu hình thành unchecked exception và vẫn giữ nguyên cause:

```java
try {
    factory = XPathFactory.newInstance();
} catch (XPathFactoryConfigurationException e) {
    IllegalStateException wrapped =
            new IllegalStateException(
                    "No XPath implementation is available"
            );
    wrapped.initCause(e);
    throw wrapped;
}
```

Trong ví dụ đơn giản, có thể khai báo phương thức gọi `newInstance()` ném `XPathFactoryConfigurationException` để tầng trên xử lý.

### 3.3. Provider lookup

`newInstance()` dùng cơ chế tìm implementation của JAXP. Kết quả có thể phụ thuộc cấu hình runtime và provider được cài đặt.

Trong ứng dụng thông thường, dùng provider mặc định giúp giảm phụ thuộc implementation. Chỉ chỉ định provider cụ thể khi có lý do rõ ràng, ví dụ ứng dụng cần một XPath engine có tính năng ngoài XPath 1.0 hoặc cần kiểm soát implementation trong môi trường triển khai.

Không hard-code tên class nội bộ của JDK làm hợp đồng lâu dài. Hãy phụ thuộc vào API chuẩn hoặc một provider bên ngoài được quản lý như dependency của ứng dụng.

## 4. XPath: cấu hình và đánh giá biểu thức

`XPath` cho phép biên dịch biểu thức, đánh giá biểu thức trực tiếp và cấu hình các resolver.

Tạo đối tượng:

```java
XPathFactory factory = XPathFactory.newInstance();
XPath xpath = factory.newXPath();
```

Đánh giá trực tiếp một biểu thức:

```java
String title = xpath.evaluate(
        "/catalog/book[1]/title",
        document
);

System.out.println(title);
```

Overload không chỉ định return type trả về kết quả dạng String. Nếu cần Node, NodeList, Boolean hoặc Number, hãy truyền QName return type tường minh.

### 4.1. evaluate với kiểu kết quả

Một số kiểu kết quả chuẩn trong `XPathConstants`:

| QName | Kiểu Java nhận được | Dùng cho |
| --- | --- | --- |
| `XPathConstants.STRING` | `String` | Giá trị chuỗi |
| `XPathConstants.NUMBER` | `Double` | Giá trị số |
| `XPathConstants.BOOLEAN` | `Boolean` | Điều kiện đúng/sai |
| `XPathConstants.NODE` | `Node` | Một node |
| `XPathConstants.NODESET` | `NodeList` | Tập node |

Ví dụ lấy danh sách title:

```java
NodeList titles = (NodeList) xpath.evaluate(
        "/catalog/book/title",
        document,
        XPathConstants.NODESET
);

for (int i = 0; i < titles.getLength(); i++) {
    System.out.println(titles.item(i).getTextContent());
}
```

`getTextContent()` thuộc DOM API và dùng được trong các JDK hiện đại. Nếu source phải chạy trên implementation DOM cũ, kiểm tra mức hỗ trợ DOM của môi trường triển khai.

### 4.2. Đánh giá boolean và number

Ví dụ kiểm tra có sách giá cao hơn 30:

```java
Boolean hasExpensiveBook = (Boolean) xpath.evaluate(
        "boolean(/catalog/book[price > 30])",
        document,
        XPathConstants.BOOLEAN
);

Double totalPrice = (Double) xpath.evaluate(
        "sum(/catalog/book/price)",
        document,
        XPathConstants.NUMBER
);

System.out.println(hasExpensiveBook);
System.out.println(totalPrice);
```

XPath 1.0 chuyển số trong node text thành number theo quy tắc của XPath. Dữ liệu không phải số có thể cho kết quả NaN; hãy kiểm tra dữ liệu đầu vào nếu phép tính có ý nghĩa nghiệp vụ.

### 4.3. Context node

Biểu thức XPath được đánh giá trong một context. Nếu truyền `Document`, đường dẫn tuyệt đối thường bắt đầu từ document root. Nếu truyền một `Node`, biểu thức tương đối được tính từ node đó.

```java
NodeList books = (NodeList) xpath.evaluate(
        "/catalog/book",
        document,
        XPathConstants.NODESET
);

Node firstBook = books.item(0);

String firstTitle = xpath.evaluate(
        "title",
        firstBook
);

System.out.println(firstTitle);
```

Dùng context node giúp truy vấn con trong từng phần tử mà không phải viết lại đường dẫn từ document root.

## 5. XPathExpression: compile một lần, evaluate nhiều lần

`XPathExpression` đại diện cho biểu thức XPath đã được biên dịch. Dùng `XPath.compile(String)` khi cùng một biểu thức sẽ được đánh giá nhiều lần.

Ví dụ:

```java
XPath xpath = XPathFactory.newInstance().newXPath();

XPathExpression titleExpression = xpath.compile(
        "/catalog/book/title"
);

NodeList titles1 = (NodeList) titleExpression.evaluate(
        document,
        XPathConstants.NODESET
);

NodeList titles2 = (NodeList) titleExpression.evaluate(
        anotherDocument,
        XPathConstants.NODESET
);
```

Compile một lần giúp tránh lặp lại bước phân tích cú pháp biểu thức. Nó đặc biệt hữu ích khi một truy vấn cố định được dùng cho nhiều document hoặc nhiều node context.

### 5.1. Compile có thể thất bại

`compile(String)` ném `XPathExpressionException` nếu biểu thức không hợp lệ hoặc không thể biên dịch.

```java
XPathExpression expression;

try {
    expression = xpath.compile(
            "/catalog/book[price >]"
    );
} catch (XPathExpressionException e) {
    System.err.println("Invalid XPath expression: " + e.getMessage());
    throw e;
}
```

Lỗi compile khác với kết quả rỗng. Biểu thức hợp lệ nhưng không tìm thấy node thường trả NodeList có độ dài zero; biểu thức sai cú pháp sẽ ném exception.

### 5.2. Evaluate có thể thất bại

Ngay cả khi compile thành công, evaluate vẫn có thể ném `XPathExpressionException` do lỗi trong quá trình đánh giá, resolver hoặc kiểu kết quả không tương thích.

Ví dụ:

```java
try {
    NodeList nodes = (NodeList) expression.evaluate(
            document,
            XPathConstants.NODESET
    );

    System.out.println(nodes.getLength());
} catch (XPathExpressionException e) {
    System.err.println("XPath evaluation failed: " + e.getMessage());
}
```

Không nuốt exception rồi giả định kết quả là danh sách rỗng. Cần phân biệt lỗi truy vấn với truy vấn hợp lệ không tìm thấy node.

### 5.3. Chọn evaluate hay compile

| Trường hợp | API phù hợp |
| --- | --- |
| Một biểu thức dùng một lần | `XPath.evaluate(...)` |
| Biểu thức cố định được dùng lặp lại | `XPath.compile(...)` rồi evaluate |
| Cần tái sử dụng cùng truy vấn cho nhiều document | `XPathExpression` |
| Biểu thức thay đổi theo từng input | Thiết kế lại bằng variable resolver hoặc truy vấn cố định nếu có thể |

Không compile biểu thức mới từ dữ liệu người dùng trong mỗi request nếu có thể dùng một expression cố định và biến được bind riêng.

## 6. NamespaceContext: truy vấn XML có namespace

XML namespace xác định tên phần tử bằng cặp namespace URI và local name. XPath dùng prefix trong biểu thức; prefix của XPath không bắt buộc giống prefix trong tài liệu XML, nhưng phải được ánh xạ đến đúng namespace URI.

Ví dụ XML:

```xml
<store xmlns="urn:example:store">
    <item>
        <name>Notebook</name>
        <price>12.50</price>
    </item>
</store>
```

Nếu viết `/store/item/name` mà không khai báo prefix, XPath 1.0 không tự hiểu các tên đó thuộc default namespace của XML. Kết quả có thể rỗng.

### 6.1. Cấu hình NamespaceContext

```java
xpath.setNamespaceContext(new NamespaceContext() {
    public String getNamespaceURI(String prefix) {
        if ("s".equals(prefix)) {
            return "urn:example:store";
        }

        if (XMLConstants.XML_NS_PREFIX.equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }

        return XMLConstants.NULL_NS_URI;
    }

    public String getPrefix(String namespaceURI) {
        if ("urn:example:store".equals(namespaceURI)) {
            return "s";
        }
        return null;
    }

    public Iterator getPrefixes(String namespaceURI) {
        List prefixes = new ArrayList();

        if ("urn:example:store".equals(namespaceURI)) {
            prefixes.add("s");
        }

        return prefixes.iterator();
    }
});
```

Trong lớp đầy đủ, thêm các import `javax.xml.namespace.NamespaceContext`, `javax.xml.XMLConstants`, `java.util.Iterator`, `java.util.List` và `java.util.ArrayList`. Ví dụ dùng raw collection để giữ cú pháp tương thích Java 5; có thể dùng generic khi khai báo đầy đủ kiểu.

### 6.2. Compile biểu thức có prefix

```java
XPathExpression expression = xpath.compile(
        "/s:store/s:item/s:name"
);

NodeList names = (NodeList) expression.evaluate(
        document,
        XPathConstants.NODESET
);
```

Prefix `s` chỉ là bí danh trong biểu thức XPath. Điều quan trọng là `NamespaceContext` ánh xạ nó tới URI `urn:example:store`.

### 6.3. NamespaceContext cần xử lý prefix chuẩn

Khi triển khai NamespaceContext, nên xử lý các prefix dành riêng của XML và trả về `XMLConstants.NULL_NS_URI` cho prefix không biết. Không trả null cho mọi prefix không nhận diện nếu có thể dùng hằng số URI rỗng theo hợp đồng API.

Nếu ứng dụng xử lý nhiều namespace, tạo một NamespaceContext rõ ràng từ cấu hình namespace thay vì viết nhiều điều kiện rải rác trong code.

## 7. XPathVariableResolver: truyền dữ liệu thay cho nối chuỗi

Không ghép dữ liệu người dùng trực tiếp vào biểu thức XPath. Cách đó dễ tạo lỗi cú pháp và XPath injection.

Dùng biến XPath:

```java
XPath xpath = XPathFactory.newInstance().newXPath();

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if ("minimumPrice".equals(variableName.getLocalPart())) {
            return Double.valueOf(20.0);
        }

        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[price >= $minimumPrice]"
);
```

Resolver trả về giá trị của biến theo `QName`. Đặt resolver trước khi compile expression để biểu thức sử dụng đúng cấu hình.

### 7.1. Giá trị biến phải có kiểu phù hợp

Tùy mục tiêu, resolver có thể trả về:

- `String` cho dữ liệu chuỗi.
- `Boolean` cho giá trị logic.
- `Double` cho giá trị số.
- `Node` hoặc `NodeList` cho node hoặc tập node phù hợp.

Ví dụ chuỗi:

```java
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if ("wantedTitle".equals(variableName.getLocalPart())) {
            return "XML Processing";
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[title = $wantedTitle]"
);
```

Không dùng resolver để trả một đoạn cú pháp XPath do người dùng nhập. Biến là giá trị dữ liệu, không phải cách chèn code vào biểu thức.

## 8. XPathFunctionResolver: hàm mở rộng

`XPathFunctionResolver` cho phép cung cấp các hàm mở rộng theo QName. Đây là khả năng nâng cao, chỉ nên dùng khi biểu thức thật sự cần hàm nghiệp vụ riêng và implementation XPath hỗ trợ cơ chế đó.

Ví dụ khung resolver:

```java
xpath.setXPathFunctionResolver(new XPathFunctionResolver() {
    public XPathFunction resolveFunction(
            QName functionName,
            int arity) {

        if ("urn:example:functions".equals(
                functionName.getNamespaceURI())
                && "trimText".equals(functionName.getLocalPart())
                && arity == 1) {

            return new XPathFunction() {
                public Object evaluate(List arguments)
                        throws XPathFunctionException {

                    Object value = arguments.get(0);
                    return String.valueOf(value).trim();
                }
            };
        }

        return null;
    }
});
```

Ví dụ chỉ minh họa cấu trúc API. Nếu triển khai hàm mở rộng, cần xác định rõ kiểu đối số, kiểu trả về, xử lý null và lỗi. Không cung cấp hàm có quyền truy cập file, mạng hoặc dữ liệu nhạy cảm cho biểu thức không đáng tin cậy.

## 9. Kiểu kết quả và chuyển đổi dữ liệu

XPath API dùng `QName` để yêu cầu kiểu kết quả. Các kiểu được hỗ trợ phổ biến là STRING, NUMBER, BOOLEAN, NODE và NODESET.

Ví dụ lấy một node:

```java
Node titleNode = (Node) xpath.evaluate(
        "/catalog/book[1]/title",
        document,
        XPathConstants.NODE
);

if (titleNode != null) {
    System.out.println(titleNode.getTextContent());
}
```

Nếu không tìm thấy node đơn, kết quả NODE là null. Với NODESET, kết quả thường là NodeList rỗng thay vì null.

### 9.1. Chuyển đổi string và number

XPath 1.0 có quy tắc chuyển đổi kiểu riêng. Ví dụ `string(number(...))` có thể tạo chuỗi số theo quy tắc XPath, không nhất thiết là format tiền tệ của ứng dụng.

```java
Double price = (Double) xpath.evaluate(
        "number(/catalog/book[1]/price)",
        document,
        XPathConstants.NUMBER
);

if (price != null && !price.isNaN()) {
    System.out.println(price.doubleValue());
}
```

Nếu cần xử lý số tiền chính xác, hãy lấy text node rồi parse thành `BigDecimal` từ chuỗi thay vì dùng Double:

```java
String priceText = xpath.evaluate(
        "/catalog/book[1]/price",
        document
);

BigDecimal price = new BigDecimal(priceText.trim());
```

XPath number dùng floating-point; không dùng nó như cơ chế tính toán decimal chính xác cho nghiệp vụ tài chính.

### 9.2. NodeList và vòng đời DOM

`NodeList` là tập node do DOM cung cấp. Khi xử lý kết quả, hãy đọc node và giá trị cần thiết trước khi thay đổi DOM theo cách có thể ảnh hưởng danh sách.

`NodeList` có thể phản ánh thay đổi của DOM tùy loại collection và implementation. Nếu cần snapshot ổn định, sao chép các node hoặc giá trị cần dùng sang cấu trúc dữ liệu riêng trước khi chỉnh sửa document.

## 10. XPath 1.0 và giới hạn của API chuẩn

JAXP XPath API tiêu chuẩn của Java cung cấp ngôn ngữ XPath 1.0. Những cú pháp và hàm thuộc XPath 2.0 hoặc 3.x không mặc nhiên được hỗ trợ bởi implementation chuẩn.

Ví dụ các nhu cầu vượt XPath 1.0:

- Sequence và kiểu dữ liệu phong phú hơn.
- Toán tử và hàm chỉ có trong XPath 2.0/3.x.
- XQuery hoặc xử lý schema-aware.
- Xử lý XML nâng cao với yêu cầu tương thích một XPath processor cụ thể.

Nếu ứng dụng cần các tính năng đó, hãy chọn một XPath processor chuyên dụng được quản lý như dependency, chẳng hạn một implementation hỗ trợ XPath 2.0/3.x. Không viết biểu thức theo cú pháp mới rồi giả định `XPathFactory.newInstance()` mặc định hiểu được.

### 10.1. Đừng nhầm JAXP với mọi tính năng của XPath

`XPathFactory` là điểm mở rộng để chọn implementation; API không bảo đảm mọi provider đều hỗ trợ cùng một ngôn ngữ mở rộng hoặc extension function. Ghi rõ yêu cầu phiên bản XPath và kiểm thử trên provider triển khai thực tế.

## 11. Thread-safety và vòng đời đối tượng

Các đối tượng `XPathFactory`, `XPath` và `XPathExpression` không được thiết kế để chia sẻ đồng thời tùy tiện giữa nhiều thread; API mô tả chúng là không thread-safe và không reentrant.

Cách tổ chức an toàn:

- Tạo factory/XPath/expression theo từng thread hoặc từng tác vụ.
- Hoặc bảo vệ việc sử dụng bằng đồng bộ hóa nếu thật sự cần chia sẻ.
- Không để nhiều thread đồng thời thay đổi resolver hoặc namespace context trên cùng một XPath.
- Không chia sẻ một XPathExpression cho nhiều thread nếu không có bảo đảm đồng bộ do ứng dụng cung cấp.

Ví dụ đơn giản tạo XPath trong từng tác vụ:

```java
static String findTitle(Document document)
        throws XPathExpressionException,
               XPathFactoryConfigurationException {

    XPath xpath = XPathFactory.newInstance().newXPath();

    XPathExpression expression = xpath.compile(
            "/catalog/book[1]/title"
    );

    return expression.evaluate(document);
}
```

Với workload lớn, có thể dùng object theo thread hoặc một pool được thiết kế rõ ràng. Không tạo một singleton XPathExpression rồi dùng đồng thời từ mọi request mà không xem xét hợp đồng thread-safety.

## 12. Hiệu năng và khả năng bảo trì

Một số nguyên tắc giúp truy vấn dễ bảo trì và giảm chi phí không cần thiết:

1. Compile biểu thức cố định một lần trong phạm vi sử dụng phù hợp.
2. Truy vấn trên context node nhỏ hơn khi đã xác định được vùng cần đọc.
3. Tránh dùng descendant search quá rộng nếu có thể dùng đường dẫn cụ thể.
4. Yêu cầu đúng kiểu kết quả thay vì lấy chuỗi rồi parse lại không cần thiết.
5. Dùng variable resolver thay cho nối giá trị vào expression.
6. Tạo NamespaceContext từ cấu hình thống nhất.
7. Đo trên document có kích thước và cấu trúc đại diện.
8. Không cache expression vô hạn theo input người dùng; giới hạn cache và số biểu thức.

Ví dụ thay vì đánh giá lại một chuỗi biểu thức trong vòng lặp:

```java
XPath xpath = XPathFactory.newInstance().newXPath();

XPathExpression priceExpression = xpath.compile("price");

NodeList books = (NodeList) xpath.evaluate(
        "/catalog/book",
        document,
        XPathConstants.NODESET
);

for (int i = 0; i < books.getLength(); i++) {
    String price = priceExpression.evaluate(books.item(i));
    System.out.println(price);
}
```

Biểu thức `price` được compile một lần và đánh giá trên từng book node. Đây là ví dụ dễ hiểu; với document rất lớn, cần đo thời gian parse, compile, evaluate và chi phí DOM trong toàn pipeline.

## 13. Ví dụ hoàn chỉnh: truy vấn danh sách sách

Ví dụ dưới đây parse XML, tạo XPathFactory, compile expression và đọc các trường cần thiết:

```java
import java.io.StringReader;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;

public class XPathBookDemo {

    public static void main(String[] args) throws Exception {
        String xml =
                "<catalog>"
                + "<book id='b-101'>"
                + "<title>Java Foundations</title>"
                + "<price>29.50</price>"
                + "</book>"
                + "<book id='b-102'>"
                + "<title>XML Processing</title>"
                + "<price>35.00</price>"
                + "</book>"
                + "</catalog>";

        DocumentBuilderFactory documentFactory =
                DocumentBuilderFactory.newInstance();

        documentFactory.setNamespaceAware(true);

        DocumentBuilder documentBuilder =
                documentFactory.newDocumentBuilder();

        Document document = documentBuilder.parse(
                new InputSource(new StringReader(xml))
        );

        XPathFactory xpathFactory = XPathFactory.newInstance();
        XPath xpath = xpathFactory.newXPath();

        XPathExpression booksExpression = xpath.compile(
                "/catalog/book"
        );

        NodeList books = (NodeList) booksExpression.evaluate(
                document,
                XPathConstants.NODESET
        );

        XPathExpression titleExpression = xpath.compile("title");
        XPathExpression priceExpression = xpath.compile("price");

        for (int i = 0; i < books.getLength(); i++) {
            Node book = books.item(i);

            String title = titleExpression.evaluate(book);
            String price = priceExpression.evaluate(book);

            System.out.println(title + " : " + price);
        }
    }
}
```

Ví dụ minh họa compile biểu thức danh sách một lần, sau đó dùng expression tương đối trên từng book node. Trong ứng dụng thực tế, thêm xử lý lỗi parse, cấu hình parser an toàn và kiểm tra dữ liệu thiếu hoặc sai kiểu.

## 14. Xử lý lỗi theo từng giai đoạn

Không gom mọi lỗi XML/XPath thành một thông báo "query failed". Mỗi giai đoạn có exception khác nhau:

| Giai đoạn | Exception thường gặp | Ý nghĩa |
| --- | --- | --- |
| Tạo parser | `ParserConfigurationException` | Parser không thể được cấu hình |
| Parse XML | `SAXException` | XML sai cấu trúc hoặc parser từ chối nội dung |
| Đọc nguồn XML | `IOException` | Lỗi đọc file hoặc stream |
| Tạo XPath factory | `XPathFactoryConfigurationException` | Không tìm thấy hoặc không cấu hình được provider |
| Compile expression | `XPathExpressionException` | XPath expression không hợp lệ |
| Evaluate expression | `XPathExpressionException` | Lỗi trong quá trình đánh giá |

Thông báo lỗi nên có giai đoạn, mã tác vụ và nguồn dữ liệu đã được làm sạch. Không đưa toàn bộ XML hoặc dữ liệu nhạy cảm vào log chỉ để chẩn đoán.

## 15. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nhầm XPathFactory với XPathExpression | Không hiểu vòng đời compile/evaluate | Factory tạo XPath; XPath compile expression |
| Compile lại cùng biểu thức trong vòng lặp | Tăng chi phí không cần thiết | Tái sử dụng expression trong phạm vi thread phù hợp |
| Dùng XPath không namespace-aware | Không truy vấn đúng XML có namespace | Bật namespace-aware khi parse |
| Dùng tên không prefix cho default namespace | XPath 1.0 không tự lấy default namespace XML | Cấu hình NamespaceContext |
| Nối input người dùng vào XPath | XPath injection hoặc lỗi cú pháp | Dùng XPathVariableResolver |
| Chia sẻ XPathExpression giữa thread | Race condition hoặc kết quả không ổn định | Tạo theo thread hoặc đồng bộ hóa |
| Giả định XPath chuẩn hỗ trợ XPath 2.0/3.x | Biểu thức không compile | Dùng processor hỗ trợ phiên bản cần thiết |
| Dùng NUMBER cho tiền tệ chính xác | Nhận Double với sai số binary | Lấy text rồi parse BigDecimal |
| Xem NodeList rỗng là lỗi compile | Phân loại sai tình huống | Tách lỗi expression và kết quả không có node |
| Không giới hạn external entity khi parse XML | Nguy cơ XXE và truy cập tài nguyên ngoài | Cấu hình parser an toàn |
| Chỉ bắt XPathExpressionException rồi bỏ qua | Mất nguyên nhân và tạo kết quả giả | Ghi nhận lỗi theo giai đoạn |
| Dùng expression động làm cache key vô hạn | Tăng bộ nhớ và nguy cơ DoS | Giới hạn cache và dùng expression cố định |

## 16. Checklist trước khi dùng XPath trong ứng dụng

- XML đã được parse bằng parser có cấu hình bảo mật phù hợp chưa?
- Parser có bật namespace-aware khi tài liệu dùng namespace không?
- XPathFactory có provider phù hợp với object model không?
- Biểu thức có đúng phiên bản XPath mà provider hỗ trợ không?
- Biểu thức cố định có được compile và tái sử dụng phù hợp không?
- Return type có đúng với mục tiêu truy vấn không?
- NamespaceContext đã ánh xạ prefix đến URI đúng chưa?
- Dữ liệu người dùng đã được bind qua variable resolver thay vì nối chuỗi chưa?
- Resolver và extension function có giới hạn quyền không?
- XPath/XPathExpression có bị chia sẻ đồng thời không an toàn không?
- Lỗi parse, compile và evaluate có được phân biệt không?
- Kết quả số có cần BigDecimal thay cho Double không?
- Document lớn có cần giới hạn kích thước và thời gian xử lý không?
- Cache expression có giới hạn dung lượng và tuổi thọ không?

## 17. Bài tập tự kiểm tra

1. Vai trò của XPathFactory là gì?
2. XPath khác XPathExpression ở điểm nào?
3. Khi nào nên gọi XPath.compile()?
4. XPathExpression.evaluate() có thể nhận context là loại đối tượng nào?
5. XPathConstants.NODESET trả về kiểu Java nào?
6. Vì sao cần bật namespace-aware khi parse XML?
7. NamespaceContext ánh xạ prefix theo thông tin nào?
8. Vì sao unprefixed XPath name không tự khớp default namespace của XML?
9. XPathVariableResolver giải quyết vấn đề gì?
10. Vì sao không nên nối input người dùng vào XPath expression?
11. XPath 1.0 API chuẩn khác XPath 2.0/3.x ở điểm nào?
12. Vì sao XPathFactory, XPath và XPathExpression không nên chia sẻ đồng thời tùy tiện?
13. Compile lỗi và evaluate không tìm thấy node khác nhau như thế nào?
14. XPathConstants.NUMBER thường trả về kiểu Java nào?
15. Vì sao không nên dùng Double làm số tiền chính xác?
16. Rủi ro XXE được xử lý ở bước nào?
17. Khi nào nên dùng XPathFunctionResolver?
18. Vì sao phải giới hạn cache expression động?

**Gợi ý đáp án:**

1. Tạo XPath cho object model được hỗ trợ.
2. XPath cấu hình và compile/evaluate; XPathExpression là biểu thức đã biên dịch.
3. Khi biểu thức cố định được dùng lặp lại.
4. Document hoặc Node context phù hợp.
5. NodeList.
6. Để parser nhận diện namespace URI và local name.
7. Prefix trong XPath được ánh xạ tới namespace URI.
8. XPath 1.0 yêu cầu prefix trong expression để truy vấn tên thuộc namespace.
9. Truyền giá trị dữ liệu vào expression mà không nối chuỗi.
10. Để tránh XPath injection và lỗi cú pháp.
11. JAXP XPath chuẩn cung cấp XPath 1.0; cú pháp mới cần processor phù hợp.
12. Vì các đối tượng này không thread-safe và không reentrant.
13. Compile lỗi ném XPathExpressionException; truy vấn hợp lệ không tìm thấy node trả kết quả rỗng/null tùy kiểu.
14. Double.
15. Vì Double là binary floating-point; dùng BigDecimal từ chuỗi decimal cho nghiệp vụ tiền.
16. Ở bước parse XML và cấu hình parser, không phải chỉ ở XPath.
17. Khi cần hàm mở rộng được kiểm soát và provider hỗ trợ.
18. Để tránh tiêu thụ bộ nhớ không giới hạn và DoS.

## 18. Tài liệu tham khảo

- [Java SE API — XPathFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathFactory.html): tạo XPath và lựa chọn object model.
- [Java SE API — XPath](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPath.html): compile, evaluate và resolver.
- [Java SE API — XPathExpression](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathExpression.html): đánh giá biểu thức đã biên dịch.
- [Java SE API — XPathConstants](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathConstants.html): kiểu kết quả XPath chuẩn.
- [Java SE API — NamespaceContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/namespace/NamespaceContext.html): ánh xạ prefix và namespace URI.
- [Java SE API — DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html): cấu hình parser DOM và secure processing.

**Ghi nhớ:** XPathFactory tạo XPath; XPath cấu hình namespace/resolver và compile; XPathExpression đánh giá biểu thức đã biên dịch trên document hoặc node. Dùng QName để chọn kiểu kết quả, NamespaceContext cho XML có namespace và variable resolver để truyền dữ liệu an toàn. JAXP XPath chuẩn tập trung vào XPath 1.0; parse XML phải có cấu hình bảo mật riêng, và các đối tượng XPath không nên được chia sẻ đồng thời giữa nhiều thread.
