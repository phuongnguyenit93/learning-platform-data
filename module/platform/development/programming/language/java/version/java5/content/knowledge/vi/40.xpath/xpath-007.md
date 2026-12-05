# Ngữ cảnh đánh giá và các dạng nguồn đầu vào

## 1. XPath luôn được đánh giá trong một ngữ cảnh

Một biểu thức XPath không chỉ phụ thuộc vào chuỗi expression. Kết quả còn phụ thuộc vào **ngữ cảnh đánh giá** mà ứng dụng truyền vào: node nào đang là điểm bắt đầu, namespace prefix được ánh xạ ra sao, biến có giá trị nào và hàm mở rộng nào được cung cấp.

Ví dụ, biểu thức tương đối `child/item` cho kết quả khác nhau nếu context node là Document hay một Element nằm giữa cây XML. Biểu thức `.` trả về chính context node; `..` đi lên parent; đường dẫn bắt đầu bằng `/` được tính từ document root.

Trong Java, package `javax.xml.xpath` cung cấp API XPath từ Java 5. API chuẩn của JAXP xử lý XPath 1.0. Khi học hoặc thiết kế truy vấn, cần tách rõ ba thành phần:

- Expression: quy tắc chọn node hoặc tính giá trị.
- Context: node và môi trường mà expression được đánh giá.
- Input source: dữ liệu XML được đưa vào để tạo context.

## 2. Context node là gì?

Context node là node hiện tại mà XPath dùng làm điểm tham chiếu cho biểu thức. Trong JAXP, ứng dụng thường truyền một DOM `Node` vào phương thức `evaluate`.

Ví dụ, với XML:

~~~xml
<catalog>
  <book id="b1"><title>Java</title></book>
  <book id="b2"><title>XML</title></book>
</catalog>
~~~

Nếu context là Document, expression `/catalog/book` chọn hai book. Nếu context là Element `book`, expression `title` chọn title con của book đó; expression `.` chọn chính book hiện tại.

Context không phải chuỗi XML và cũng không phải tên file. Nó là node cụ thể trong data model mà bộ máy XPath đang sử dụng.

## 3. Đường dẫn tương đối và tuyệt đối

Các biểu thức XPath phụ thuộc context:

| Expression | Ý nghĩa |
| --- | --- |
| `.` | Context node hiện tại |
| `..` | Parent của context node |
| `title` | Các phần tử title con trực tiếp của context |
| `@id` | Attribute id của context element |
| `book/title` | title bên dưới book con trực tiếp |
| `/catalog/book` | Đường dẫn từ document root |
| `//book` | Các book descendant được tìm từ document root; đây là đường dẫn tuyệt đối |

Dấu `/` ở đầu expression biểu thị đường dẫn tuyệt đối từ document root. Expression không có dấu đầu thường là tương đối với context node.

Không thay đổi context tùy tiện giữa các lần evaluate nếu muốn so sánh kết quả. Một expression tương đối có thể trả kết quả khác chỉ vì node đầu vào khác.

Lưu ý: `//book` bắt đầu từ document root do dấu `//` mở đầu một abbreviated absolute location path. Nếu muốn tìm descendant book tương đối từ Element hiện tại, dùng `descendant::book` hoặc `.//book`.

## 4. Chọn context node trong Java DOM

Ví dụ parse XML thành DOM rồi đánh giá expression trên Document hoặc Element:

~~~java
DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);

DocumentBuilder builder = factory.newDocumentBuilder();
Document document = builder.parse(inputStream);

XPath xpath = XPathFactory.newInstance().newXPath();

NodeList allBooks = (NodeList) xpath.evaluate(
        "/catalog/book",
        document,
        XPathConstants.NODESET);

Element firstBook = (Element) allBooks.item(0);

String title = (String) xpath.evaluate(
        "title",
        firstBook,
        XPathConstants.STRING);
~~~

Ở lần evaluate đầu, Document là context nên expression bắt đầu từ root. Ở lần thứ hai, Element book là context nên expression `title` tìm con trực tiếp của book đó.

Ví dụ tập trung vào context; trong ứng dụng thật cần xử lý exception parse, XPathExpressionException và đóng stream nguồn.

## 5. Context position và context size trong predicate

Trong predicate, XPath có thêm context position và context size:

- Context position là vị trí hiện tại trong tập node đang xét, bắt đầu từ 1.
- Context size là số node trong tập đang được predicate lọc.
- `position()` trả về vị trí hiện tại.
- `last()` trả về kích thước tập hiện tại.

Ví dụ:

~~~xpath
/catalog/book[1]
/catalog/book[position() = 1]
/catalog/book[last()]
/catalog/book[position() = last()]
~~~

Các expression trên lần lượt chọn book đầu tiên, book đầu tiên theo position tường minh, book cuối cùng và node ở vị trí cuối trong tập book con của catalog.

Predicate không dùng chỉ số zero-based như Java array. Phần tử đầu tiên trong XPath có position bằng 1.

## 6. Predicate lồng nhau có context riêng

Context position và context size được tính lại theo từng bước location path. Điều này giải thích khác biệt giữa:

~~~xpath
//book[1]
(//book)[1]
~~~

`//book[1]` chọn book đầu tiên trong từng nhóm book con theo mỗi parent phù hợp. `(//book)[1]` trước hết tạo tập tất cả book được tìm thấy, sau đó chọn phần tử đầu tiên trong tập tổng thể.

Khi cần một node duy nhất trên toàn document, dấu ngoặc có thể làm thay đổi semantics đáng kể. Hãy viết expression có chủ đích và kiểm thử với XML có nhiều parent chứa cùng loại node.

## 7. Namespace là một phần của ngữ cảnh

XPath so sánh tên phần tử theo namespace URI và local name, không dựa vào prefix được viết trong tài liệu XML. Vì vậy, tài liệu:

~~~xml
<catalog xmlns="urn:store">
  <book id="b1">Java</book>
</catalog>
~~~

không thể được truy vấn bằng `/catalog/book` nếu expression được đánh giá theo namespace-aware XPath. Các tên không prefix trong XPath 1.0 có nghĩa là tên không thuộc namespace, chứ không tự động tham chiếu default namespace trong XML.

Ứng dụng phải cung cấp ánh xạ prefix của expression sang namespace URI bằng `NamespaceContext`. Prefix trong expression có thể khác prefix trong tài liệu, miễn là cùng ánh xạ tới URI mong muốn.

## 8. Cài đặt NamespaceContext

Ví dụ ánh xạ prefix `s` sang namespace URI `urn:store`:

~~~java
final class StoreNamespaceContext implements NamespaceContext {
    public String getNamespaceURI(String prefix) {
        if (prefix == null) {
            throw new IllegalArgumentException("prefix is null");
        }
        if ("s".equals(prefix)) {
            return "urn:store";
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
        if ("urn:store".equals(namespaceURI)) {
            return "s";
        }
        return null;
    }

    public Iterator getPrefixes(String namespaceURI) {
        if ("urn:store".equals(namespaceURI)) {
            return Collections.singleton("s").iterator();
        }
        return Collections.emptyList().iterator();
    }
}
~~~

Cần import các kiểu trong `javax.xml.namespace` và `java.util`. Ví dụ dùng raw Iterator để tương thích cú pháp Java 5.

Gắn context vào XPath trước khi compile expression:

~~~java
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(new StoreNamespaceContext());

XPathExpression expression =
        xpath.compile("/s:catalog/s:book[@id='b1']");
~~~

Namespace URI mới là định danh thực. Đừng hard-code prefix XML đầu vào như `ns0` hoặc `x` vào expression nếu prefix đó có thể thay đổi.

## 9. Namespace-aware parser và NamespaceContext là hai việc riêng

Để DOM giữ thông tin namespace đúng, parser cần được cấu hình namespace-aware:

~~~java
DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
~~~

Thiết lập này ảnh hưởng cách DOM builder tạo node và lưu namespace URI/local name. `NamespaceContext` lại ảnh hưởng cách XPath expression diễn giải prefix của chính expression.

Bật namespace-aware trên parser không tự tạo ánh xạ prefix cho XPath. Ngược lại, cung cấp NamespaceContext cũng không thể sửa DOM đã parse sai namespace.

Nếu truy vấn XML có namespace, hãy cấu hình cả hai phía và kiểm thử với tài liệu có default namespace lẫn prefix tường minh.

## 10. Các dạng context node thường dùng

JAXP XPath nhận context object; với mô hình DOM chuẩn, context thường là một `Node`:

| DOM node | Cách dùng thường gặp |
| --- | --- |
| `Document` | Truy vấn từ document root |
| `Element` | Truy vấn tương đối từ một phần tử |
| `Attr` | Truy vấn từ attribute node khi biểu thức phù hợp |
| `Text` | Truy vấn từ text node; thường ít dùng làm context nghiệp vụ |
| `DocumentFragment` | Truy vấn trên fragment nếu implementation hỗ trợ node context tương ứng |

Trong các ứng dụng thông thường, Document và Element là lựa chọn rõ ràng nhất. Không truyền `NodeList` như thể nó là context node; nếu muốn xử lý nhiều node, lặp qua từng Node và evaluate trên mỗi node hoặc dùng expression trả NODESET.

Nếu context là một Element con, đường dẫn tuyệt đối vẫn được tính theo document tree mà node đó thuộc về; expression tương đối mới bắt đầu tại element đó.

## 11. InputSource là một dạng đầu vào cho overload evaluate

JAXP cung cấp overload nhận `org.xml.sax.InputSource`:

~~~java
XPath xpath = XPathFactory.newInstance().newXPath();

InputSource source = new InputSource(inputStream);
NodeList books = (NodeList) xpath.evaluate(
        "/catalog/book",
        source,
        XPathConstants.NODESET);
~~~

Với overload này, implementation XPath parse InputSource thành mô hình XML cần thiết để đánh giá expression. Đây là cách tiện lợi khi đầu vào là byte stream hoặc character stream và ứng dụng không cần tự giữ DOM.

Nếu cần kiểm soát parser, namespace, entity resolver hoặc chính sách bảo mật một cách rõ ràng, nên parse trước bằng parser đã cấu hình rồi truyền DOM Node vào overload context object.

## 12. InputStream và Reader trong InputSource

`InputSource` có thể nhận byte stream hoặc character stream:

~~~java
InputSource byteSource = new InputSource(inputStream);
InputSource charSource = new InputSource(reader);
~~~

Khác biệt quan trọng:

- Với byte stream, XML parser có thể xác định encoding từ BOM/XML declaration hoặc metadata encoding theo quy tắc XML.
- Với Reader, dữ liệu đã được giải mã thành ký tự; parser không còn quyết định encoding của byte gốc.
- Nếu truyền Reader, ứng dụng chịu trách nhiệm chọn charset đúng khi tạo Reader.
- Không cung cấp đồng thời byte stream và character stream nếu không có chủ đích rõ ràng; parser sẽ ưu tiên nguồn theo hợp đồng InputSource.

Với giao thức trao đổi XML, cần thống nhất encoding ở ranh giới nhận dữ liệu. Đừng giải mã UTF-8 bằng charset mặc định của máy.

## 13. SystemId và nguồn XML bên ngoài

`InputSource` có thể mang system identifier:

~~~java
InputSource source = new InputSource();
source.setSystemId("file:/data/catalog.xml");
~~~

SystemId thường dùng làm định danh nguồn và base URI để parser giải quyết tham chiếu tương đối, chẳng hạn external entity hoặc tài nguyên liên quan. Nó không chỉ là một nhãn vô hại: parser có thể truy cập tài nguyên được tham chiếu tùy cấu hình.

Không nhận systemId tùy ý từ người dùng rồi đưa thẳng vào parser. Điều đó có thể mở ra truy cập file cục bộ hoặc mạng ngoài dự kiến. Với dữ liệu không tin cậy, kiểm soát external entity/DTD và chỉ cho phép nguồn đã được ứng dụng phê duyệt.

## 14. DOM Node, InputSource và các kiểu Source khác nhau

Cần phân biệt các API đầu vào:

| Kiểu | Package | XPath.evaluate nhận trực tiếp? |
| --- | --- | --- |
| `org.w3c.dom.Node` | DOM | Có, qua overload context object |
| `org.xml.sax.InputSource` | SAX | Có, qua overload InputSource |
| `InputStream` | java.io | Không; bọc trong InputSource hoặc tự parse |
| `Reader` | java.io | Không; bọc trong InputSource hoặc tự parse |
| `DOMSource` | `javax.xml.transform.dom` | Không; lấy Node từ source |
| `StreamSource` | `javax.xml.transform.stream` | Không; chuyển thành InputSource hoặc tự parse |
| `SAXSource` | `javax.xml.transform.sax` | Không; lấy InputSource/reader và xử lý theo pipeline |

`XPath.evaluate` không nhận mọi đối tượng implement `javax.xml.transform.Source`. Các kiểu Source thuộc API transformation; chúng không tự động trở thành context object hợp lệ cho XPath.

Nếu đang có DOMSource, lấy node bằng `getNode()`. Với StreamSource, chuyển byte stream/Reader/systemId sang InputSource hoặc parse bằng pipeline có cấu hình bảo mật phù hợp. Không cast tùy tiện Source thành Node.

## 15. XPathConstants và kiểu kết quả

XPath 1.0 có bốn loại giá trị cơ bản: node-set, boolean, number và string. JAXP biểu diễn kiểu kết quả bằng các hằng trong `XPathConstants`:

| QName | Java result |
| --- | --- |
| `XPathConstants.NODESET` | `org.w3c.dom.NodeList` |
| `XPathConstants.NODE` | `org.w3c.dom.Node` |
| `XPathConstants.STRING` | `String` |
| `XPathConstants.NUMBER` | `Double` |
| `XPathConstants.BOOLEAN` | `Boolean` |

Ví dụ:

~~~java
String title = (String) xpath.evaluate(
        "string(/catalog/book[1]/title)",
        document,
        XPathConstants.STRING);

Double count = (Double) xpath.evaluate(
        "count(/catalog/book)",
        document,
        XPathConstants.NUMBER);

Boolean hasBook = (Boolean) xpath.evaluate(
        "boolean(/catalog/book)",
        document,
        XPathConstants.BOOLEAN);
~~~

Chọn QName khớp với kiểu Java mà ứng dụng muốn nhận. Overload `evaluate(expression, item)` không có return type mặc định trả String; nếu cần NodeList hoặc Boolean, dùng overload có QName tường minh.

## 16. NODE và NODESET có semantics khác nhau

Nếu cần một node, dùng `XPathConstants.NODE`. Nếu cần tất cả node phù hợp, dùng `XPathConstants.NODESET`.

~~~java
Node first = (Node) xpath.evaluate(
        "/catalog/book",
        document,
        XPathConstants.NODE);

NodeList all = (NodeList) xpath.evaluate(
        "/catalog/book",
        document,
        XPathConstants.NODESET);
~~~

NODE trả về một node theo thứ tự document khi có nhiều kết quả; nếu không có node phù hợp thì trả null. NODESET trả NodeList rỗng khi không có kết quả.

Không cast một Node thành NodeList hoặc ngược lại. Khi cần lấy tất cả kết quả, phải yêu cầu NODESET và duyệt NodeList bằng chỉ số từ 0.

## 17. Biến XPath và dữ liệu đầu vào

Không ghép dữ liệu người dùng trực tiếp vào expression:

~~~java
String expression =
        "/catalog/book[@id='" + userSuppliedId + "']";
~~~

Nếu dữ liệu có dấu nháy hoặc ký tự đặc biệt, expression có thể sai cú pháp hoặc bị thay đổi ý nghĩa. JAXP hỗ trợ `XPathVariableResolver` để cung cấp biến:

~~~java
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("id".equals(name.getLocalPart())
                && name.getNamespaceURI().length() == 0) {
            return userSuppliedId;
        }
        return null;
    }
});

XPathExpression expression =
        xpath.compile("/catalog/book[@id = $id]");

NodeList result = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);
~~~

Resolver trả giá trị biến theo QName. Dùng biến giúp tách expression khỏi dữ liệu, giảm lỗi quoting và tránh xây dựng expression từ chuỗi không tin cậy.

## 18. Hàm mở rộng và môi trường đánh giá

XPath 1.0 có các hàm chuẩn như `contains`, `starts-with`, `normalize-space`, `substring`, `count`, `string`, `number`, `boolean`, `position` và `last`.

JAXP cũng có `XPathFunctionResolver` để cung cấp extension function cho implementation hỗ trợ. Tuy nhiên, extension function không phải cách portable để mở rộng mọi XPath engine; khả năng gọi và cách đăng ký phụ thuộc implementation.

Không dùng extension function tùy ý để thực thi logic nhạy cảm trên expression do người dùng kiểm soát. Giữ tập hàm được phép nhỏ và cố định; nếu cần xử lý nghiệp vụ phức tạp, cân nhắc xử lý sau khi đã lấy node/value từ XPath.

## 19. Compile expression và tái sử dụng

Nếu expression được dùng nhiều lần, có thể compile một lần thành `XPathExpression`:

~~~java
XPath xpath = XPathFactory.newInstance().newXPath();
XPathExpression expression =
        xpath.compile("/catalog/book[@id = $id]");

NodeList first = (NodeList) expression.evaluate(
        documentOne, XPathConstants.NODESET);
NodeList second = (NodeList) expression.evaluate(
        documentTwo, XPathConstants.NODESET);
~~~

Compile giúp phát hiện lỗi cú pháp sớm và tránh compile lặp lại. NamespaceContext, variable resolver và function resolver nên được cấu hình trên XPath trước khi compile expression.

Không giả định XPath hoặc XPathExpression là thread-safe/reentrant. JAXP không cam kết các object này an toàn khi dùng đồng thời. Dùng instance riêng theo thread hoặc đồng bộ hóa quyền truy cập; không chia sẻ expression giữa các thread nếu chưa kiểm tra hợp đồng của implementation cụ thể.

## 20. Bảo mật parser khi đầu vào không đáng tin cậy

XPath là bộ đánh giá expression; XML parser mới là thành phần đọc bytes/characters và xây dựng cây XML. Khi dùng overload InputSource, implementation XPath có thể tự parse nguồn. Nếu cần bảo vệ chống XXE và truy cập tài nguyên ngoài, kiểm soát parser trước khi đưa dữ liệu vào XPath.

Một hướng an toàn là parse rõ ràng bằng DocumentBuilderFactory đã cấu hình, rồi evaluate trên Document:

~~~java
DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
        "http://xml.org/sax/features/external-general-entities", false);
factory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities", false);
factory.setFeature(
        "http://apache.org/xml/features/nonvalidating/load-external-dtd",
        false);

DocumentBuilder builder = factory.newDocumentBuilder();
Document document = builder.parse(untrustedInputStream);

XPath xpath = XPathFactory.newInstance().newXPath();
NodeList result = (NodeList) xpath.evaluate(
        "/catalog/book",
        document,
        XPathConstants.NODESET);
~~~

Các feature chống external entity phổ biến nhưng mức hỗ trợ có thể phụ thuộc parser provider. Nếu parser không hỗ trợ cấu hình bảo mật bắt buộc, không âm thầm bỏ qua lỗi rồi tiếp tục parse dữ liệu không tin cậy; hãy fail closed hoặc chọn provider được hỗ trợ.

`XMLConstants.FEATURE_SECURE_PROCESSING` có từ Java 5. Các thuộc tính JAXP `ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` có từ Java 7; với baseline mới hơn có thể đặt về chuỗi rỗng để chặn truy cập external protocol theo chính sách. Cần kiểm thử cấu hình trên parser thực tế của runtime.

## 21. InputSource trực tiếp hay parse DOM trước?

Chọn đường đi theo yêu cầu ứng dụng:

| Nhu cầu | Lựa chọn |
| --- | --- |
| Dữ liệu nhỏ, nguồn tin cậy, cần đánh giá nhanh | Overload InputSource có thể phù hợp |
| Cần cấu hình parser/XXE rõ ràng | Parse trước bằng DocumentBuilderFactory đã harden rồi truyền Node |
| Nhiều expression trên cùng một tài liệu | Parse một lần, tái sử dụng DOM và compile expression |
| Đầu vào đã là DOM | Truyền Node trực tiếp |
| Dữ liệu là binary stream | InputSource với byte stream |
| Dữ liệu đã giải mã thành ký tự | InputSource với Reader |
| Có Source từ transformation pipeline | Chuyển đổi sang Node hoặc InputSource phù hợp |

DOM giữ toàn bộ cây trong bộ nhớ nên không phù hợp với mọi tài liệu rất lớn. XPath 1.0 JAXP chuẩn thường làm việc trên data model cần truy cập cây; nếu tài liệu quá lớn, cân nhắc streaming pipeline hoặc công cụ XML khác phù hợp yêu cầu thay vì giả định XPath DOM có chi phí hằng.

## 22. Lỗi expression và lỗi đầu vào

`XPath.compile` và `evaluate` có thể ném `XPathExpressionException` khi expression sai cú pháp hoặc không thể đánh giá theo implementation. XML parse có thể ném SAXException hoặc IOException tùy nguồn.

Phân loại lỗi giúp ứng dụng phản hồi chính xác:

- Expression sai cú pháp: lỗi cấu hình hoặc lỗi đầu vào expression.
- NamespaceContext thiếu mapping: expression có thể không tìm được node như mong đợi.
- XML không well-formed: lỗi parse trước hoặc trong evaluate InputSource.
- Kết quả sai kiểu: lỗi cast do chọn QName không phù hợp.
- Node không tồn tại: kết quả NODE null hoặc NODESET rỗng, không nhất thiết là exception.

Không bắt mọi exception rồi trả về kết quả rỗng. Điều đó che giấu lỗi cấu hình và khiến ứng dụng nhầm giữa “không tìm thấy dữ liệu” với “không đánh giá được expression”.

## 23. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ expression độc lập với context | Relative path trả kết quả khác nhau | Truyền đúng Document/Element |
| Nhầm position bắt đầu từ 0 | Chọn sai node trong predicate | XPath position bắt đầu từ 1 |
| Dùng `//item[1]` thay cho `(//item)[1]` | Chọn item đầu mỗi nhóm thay vì item đầu toàn bộ | Hiểu context size của predicate |
| Bỏ qua default namespace | Expression không tìm thấy element | Bật namespace-aware và dùng prefix qua NamespaceContext |
| Nghĩ prefix XML phải trùng prefix XPath | Expression phụ thuộc cách serialize XML | Ánh xạ prefix expression theo namespace URI |
| Truyền InputStream trực tiếp vào evaluate | Không khớp overload API | Bọc bằng InputSource hoặc parse DOM |
| Truyền DOMSource/StreamSource trực tiếp | Source không phải context Node/InputSource | Lấy Node hoặc chuyển sang InputSource |
| Dùng Reader nhưng quên charset | Ký tự bị giải mã sai trước khi parse | Chọn charset rõ ràng |
| Dùng systemId tùy ý | Có thể mở truy cập file/mạng ngoài ý muốn | Giới hạn nguồn và harden parser |
| Ghép user input vào expression | Lỗi quoting hoặc thay đổi logic XPath | Dùng XPathVariableResolver |
| Chia sẻ XPathExpression giữa thread | Race hoặc hành vi không được bảo đảm | Dùng instance riêng hoặc đồng bộ |
| Chọn NODE khi cần nhiều kết quả | Chỉ nhận một node | Dùng NODESET |
| Coi node không tìm thấy là lỗi parse | Xử lý sai tình huống rỗng | Kiểm tra null/NodeList length riêng |
| Bỏ qua lỗi parser security feature | XML không tin cậy có thể kích hoạt external access | Fail closed và kiểm thử provider |

## 24. Bài tập thực hành

**Bài tập 1 — Context Document và Element.** Parse một catalog thành DOM. Đánh giá `/catalog/book` trên Document và `title` trên một Element book; giải thích vì sao kết quả khác nhau.

**Bài tập 2 — Predicate position.** So sánh `//book[1]` với `(//book)[1]` trên XML có nhiều catalog section. Ghi rõ context position và context size trong mỗi predicate.

**Bài tập 3 — Namespace.** Tạo XML có default namespace. Viết NamespaceContext ánh xạ prefix `s`, bật namespace-aware parser và truy vấn `/s:catalog/s:book`.

**Bài tập 4 — InputSource.** Đọc cùng một XML từ InputStream và Reader. Thiết lập encoding cho Reader và so sánh với parser tự đọc byte stream.

**Bài tập 5 — Các kiểu Source.** Nhận DOMSource và StreamSource. Chuyển chúng sang Node hoặc InputSource hợp lệ trước khi đánh giá XPath.

**Bài tập 6 — Kết quả QName.** Dùng NODE, NODESET, STRING, NUMBER và BOOLEAN trên các expression tương ứng. Kiểm tra null và NodeList rỗng khi không có kết quả.

**Bài tập 7 — Biến XPath.** Thay việc nối chuỗi user ID vào expression bằng XPathVariableResolver. Test giá trị chứa dấu nháy và ký tự Unicode.

**Bài tập 8 — Parser an toàn.** Cấu hình DocumentBuilderFactory chống external entity. Dùng một XML test tham chiếu external DTD/entity và xác minh parser không truy cập tài nguyên ngoài.

**Bài tập 9 — Tái sử dụng expression.** Compile expression một lần và evaluate trên nhiều Document. Thiết kế cách quản lý instance riêng cho mỗi thread.

## 25. Ghi nhớ

- XPath được đánh giá trong context; cùng expression có thể trả kết quả khác khi context node thay đổi.
- Trong predicate, position bắt đầu từ 1 và size là số node trong tập hiện tại; `//item[1]` khác `(//item)[1]`.
- JAXP `javax.xml.xpath` cung cấp XPath 1.0 từ Java 5; cấu hình namespace, variable và function resolver là một phần của môi trường đánh giá.
- DOM `Node` và SAX `InputSource` là hai dạng đầu vào được XPath.evaluate hỗ trợ trực tiếp; InputStream/Reader cần được bọc hoặc parse.
- DOMSource, StreamSource và SAXSource thuộc transformation API, không được truyền thẳng vào XPath.evaluate.
- InputSource có byte stream, character stream và systemId; Reader đã được decode, còn byte stream để parser xác định encoding.
- Dùng NamespaceContext theo namespace URI; XPath 1.0 không tự gắn unprefixed name với default namespace XML.
- Chọn XPathConstants phù hợp với Node, NodeList, String, Double hoặc Boolean.
- Dùng XPathVariableResolver để truyền dữ liệu thay vì nối input vào expression.
- Compile expression giúp phát hiện cú pháp sớm; không giả định XPath/XPathExpression thread-safe.
- XPath không thay thế parser security. Với XML không tin cậy, harden parser, chặn external entity/DTD theo chính sách và fail closed nếu feature bắt buộc không được hỗ trợ.
- Ghi rõ baseline JDK: FEATURE_SECURE_PROCESSING từ Java 5; ACCESS_EXTERNAL_DTD/SCHEMA từ Java 7; tránh dùng API mới trong code phải chạy trên Java 5.

