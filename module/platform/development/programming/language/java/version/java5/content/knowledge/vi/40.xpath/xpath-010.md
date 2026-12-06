# Không gian tên mặc định của XML và tiền tố trong truy vấn

## 1. Vấn đề khi truy vấn XML có default namespace

XML thường khai báo namespace mặc định ngay trên phần tử gốc:

```xml
<catalog xmlns="urn:example:catalog">
    <book id="b-101">
        <title>Java Concurrency</title>
    </book>
</catalog>
```

Nhìn vào tài liệu, ta dễ viết XPath `/catalog/book/title` và mong nhận được phần tử title. Tuy nhiên, với XPath 1.0 được cung cấp bởi JAXP trong Java, tên phần tử không có tiền tố trong biểu thức XPath biểu thị phần tử thuộc namespace rỗng. Nó không tự động lấy namespace mặc định khai báo trong XML.

Vì vậy, biểu thức `/catalog/book/title` không khớp các phần tử trong ví dụ trên. Cách đúng là khai báo một tiền tố dành cho truy vấn, ánh xạ tiền tố đó tới namespace URI của tài liệu, rồi dùng tiền tố trong XPath:

```text
/c:catalog/c:book/c:title
```

Tiền tố `c` chỉ là tên do truy vấn lựa chọn. Nó không cần giống tên tiền tố trong XML và tài liệu XML thậm chí không cần khai báo tiền tố đó.

Java cung cấp API `javax.xml.xpath` từ Java 5 để biên dịch và đánh giá XPath. API này vẫn hữu ích trong JDK hiện đại; triển khai XPath chuẩn đi kèm JDK hỗ trợ XPath 1.0. Bài học tập trung vào namespace-aware DOM, `NamespaceContext`, cách chọn đúng namespace cho element và attribute, cùng các lỗi thường gặp khi truy vấn XML.

Sau bài học, bạn có thể:

1. Giải thích vì sao tên không tiền tố trong XPath 1.0 không tự dùng default namespace của XML.
2. Bật namespace-aware khi parse XML thành DOM.
3. Ánh xạ tiền tố truy vấn sang namespace URI bằng `NamespaceContext`.
4. Truy vấn tài liệu có default namespace, nhiều namespace và prefix khác nhau.
5. Phân biệt namespace của element với attribute không tiền tố.
6. Dùng XPath variable để đưa dữ liệu bên ngoài vào biểu thức mà không ghép chuỗi.
7. Xử lý namespace trong truy vấn, kiểm thử và bảo vệ quá trình parse XML.

## 2. Namespace trong XML là URI, không phải tên tiền tố

Namespace giúp phân biệt tên phần tử và thuộc tính có cùng local name nhưng thuộc các bộ từ vựng khác nhau. Một tên có namespace được xác định về mặt logic bởi cặp namespace URI và local name.

Ví dụ, hai phần tử sau có thể dùng hai prefix khác nhau nhưng cùng namespace:

```xml
<a:book xmlns:a="urn:example:catalog"/>
<c:book xmlns:c="urn:example:catalog"/>
```

Cả hai có cùng expanded name: namespace URI `urn:example:catalog` và local name `book`. Prefix chỉ là bí danh được khai báo trong phạm vi XML.

Ngược lại, hai phần tử có cùng local name nhưng namespace URI khác nhau là hai tên khác nhau:

```xml
<book xmlns="urn:example:catalog"/>
<book xmlns="urn:example:archive"/>
```

XPath namespace matching dựa trên namespace URI được ánh xạ cho prefix trong biểu thức. Không so khớp namespace bằng cách so sánh chuỗi prefix xuất hiện trong file XML.

### 2.1. URI namespace không nhất thiết là địa chỉ có thể truy cập

Namespace URI thường có dạng URI để định danh một bộ tên. Parser không cần tải nội dung từ URI đó chỉ để xác định namespace. Đừng coi namespace URI là URL mà ứng dụng phải gọi mạng.

Namespace URI là giá trị định danh và so khớp chính xác. Chữ hoa/chữ thường, dấu gạch, dấu slash cuối hoặc các khác biệt ký tự có thể tạo ra URI khác nhau. Hãy dùng đúng URI đã được contract XML quy định.

## 3. Default namespace áp dụng cho element không tiền tố

Trong XML Namespaces, khai báo `xmlns` không có prefix đặt namespace mặc định cho các element không có prefix trong phạm vi khai báo:

```xml
<catalog xmlns="urn:example:catalog">
    <book>
        <title>Java</title>
    </book>
</catalog>
```

Các element `catalog`, `book` và `title` đều thuộc namespace `urn:example:catalog`, dù tên viết trong XML không có prefix.

Khai báo mặc định có thể bị thay đổi hoặc hủy ở phần tử con:

```xml
<catalog xmlns="urn:example:catalog">
    <book>
        <title>In catalog namespace</title>
        <note xmlns="">No namespace</note>
    </book>
</catalog>
```

Phần tử `note` nằm trong namespace rỗng vì `xmlns=""` hủy default namespace trong phạm vi của nó. Khi truy vấn, phải phân biệt phần tử có namespace với phần tử không namespace.

## 4. Vì sao XPath 1.0 không tự dùng default namespace?

Trong XPath 1.0, một QName không có prefix trong node test được hiểu là tên thuộc namespace rỗng. Quy tắc này không tự tham chiếu default namespace khai báo trong tài liệu XML.

Với tài liệu có default namespace `urn:example:catalog`, biểu thức:

```text
/catalog/book/title
```

tìm các phần tử `catalog`, `book`, `title` không thuộc namespace. Nó không khớp cây DOM trên.

Cần dùng prefix trong biểu thức:

```text
/c:catalog/c:book/c:title
```

và ánh xạ prefix `c` thành `urn:example:catalog` thông qua `NamespaceContext`.

### 4.1. Prefix trong XPath không cần xuất hiện trong XML

Tài liệu XML có thể dùng default namespace, trong khi XPath dùng prefix `c`. Đây là cách hoàn toàn hợp lệ:

```xml
<catalog xmlns="urn:example:catalog">
    <book id="b-101"/>
</catalog>
```

```text
/c:catalog/c:book
```

Trong namespace context, `c` được ánh xạ tới `urn:example:catalog`. Prefix `c` thuộc về biểu thức XPath, không phải yêu cầu thay đổi XML đầu vào.

Nếu XML dùng prefix `x`, truy vấn vẫn có thể dùng `c` miễn là cả hai đại diện cùng namespace URI.

## 5. Parse DOM với namespace-aware

Trước khi đánh giá XPath trên DOM, phải yêu cầu parser nhận biết namespace:

```java
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();

factory.setNamespaceAware(true);

DocumentBuilder builder = factory.newDocumentBuilder();
Document document = builder.parse(inputStream);
```

`setNamespaceAware(true)` phải được gọi trước khi tạo `DocumentBuilder` và parse tài liệu. Nếu parse DOM khi namespace awareness đang tắt, thông tin namespace trong node có thể không được biểu diễn như ứng dụng mong đợi; thêm `NamespaceContext` vào XPath sau đó không thể khôi phục metadata đã không được parser ghi nhận.

Với DOM namespace-aware, có thể đọc:

- `Node.getNamespaceURI()` để lấy namespace URI.
- `Node.getLocalName()` để lấy local name.
- `Node.getPrefix()` để lấy prefix đang được dùng trong tài liệu, nếu có.

Không dựa vào `Node.getNodeName()` để so sánh namespace. Giá trị đó có thể chứa prefix tài liệu như `x:book`; prefix có thể thay đổi trong khi expanded name vẫn giống nhau.

## 6. Khai báo NamespaceContext cho XPath

`NamespaceContext` là giao diện JAXP để cung cấp ánh xạ prefix trong biểu thức XPath sang namespace URI. XPath engine dùng context này để giải quyết các QName có prefix.

Các method chính:

| Method | Vai trò |
| --- | --- |
| `getNamespaceURI(prefix)` | Trả namespace URI tương ứng với prefix |
| `getPrefix(namespaceURI)` | Trả một prefix đại diện cho namespace URI |
| `getPrefixes(namespaceURI)` | Trả iterator các prefix đại diện cho namespace URI |

Ví dụ ánh xạ đơn giản:

```java
import java.util.Collections;
import java.util.Iterator;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;

public final class CatalogNamespaceContext
        implements NamespaceContext {

    private static final String CATALOG_NS =
            "urn:example:catalog";

    public String getNamespaceURI(String prefix) {
        if (prefix == null) {
            throw new IllegalArgumentException("prefix must not be null");
        }
        if ("xml".equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }
        if ("xmlns".equals(prefix)) {
            return XMLConstants.XMLNS_ATTRIBUTE_NS_URI;
        }
        if ("c".equals(prefix)) {
            return CATALOG_NS;
        }
        return XMLConstants.NULL_NS_URI;
    }

    public String getPrefix(String namespaceURI) {
        if (namespaceURI == null) {
            throw new IllegalArgumentException(
                    "namespaceURI must not be null");
        }
        if (CATALOG_NS.equals(namespaceURI)) {
            return "c";
        }
        if (XMLConstants.XML_NS_URI.equals(namespaceURI)) {
            return "xml";
        }
        if (XMLConstants.XMLNS_ATTRIBUTE_NS_URI.equals(namespaceURI)) {
            return "xmlns";
        }
        return null;
    }

    public Iterator<String> getPrefixes(String namespaceURI) {
        String prefix = getPrefix(namespaceURI);
        if (prefix == null) {
            return Collections.<String>emptyList().iterator();
        }
        return Collections.singletonList(prefix).iterator();
    }
}
```

Các quy tắc cần nhớ:

- Prefix `xml` và `xmlns` có namespace URI được dành riêng theo chuẩn.
- Prefix không được biết trả về `XMLConstants.NULL_NS_URI`.
- Namespace URI không biết trong `getPrefix` có thể trả về `null`.
- Không trả namespace URI mặc định của XML cho prefix rỗng để kỳ vọng XPath 1.0 tự áp dụng nó.
- Prefix do XPath sử dụng phải được ánh xạ rõ ràng.

### 6.1. NamespaceContext tổng quát từ Map

Với ứng dụng có nhiều namespace, không nên viết một nhánh if cho từng prefix. Có thể xây dựng context từ map cấu hình:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;

public final class MapNamespaceContext
        implements NamespaceContext {

    private final Map<String, String> prefixToUri;

    public MapNamespaceContext(Map<String, String> mappings) {
        Map<String, String> copy =
                new HashMap<String, String>(mappings);

        copy.put("xml", XMLConstants.XML_NS_URI);
        copy.put("xmlns", XMLConstants.XMLNS_ATTRIBUTE_NS_URI);
        this.prefixToUri = Collections.unmodifiableMap(copy);
    }

    public String getNamespaceURI(String prefix) {
        if (prefix == null) {
            throw new IllegalArgumentException("prefix must not be null");
        }
        if (prefix.length() == 0) {
            return XMLConstants.NULL_NS_URI;
        }

        String uri = prefixToUri.get(prefix);
        return uri == null ? XMLConstants.NULL_NS_URI : uri;
    }

    public String getPrefix(String namespaceURI) {
        if (namespaceURI == null) {
            throw new IllegalArgumentException(
                    "namespaceURI must not be null");
        }

        for (Map.Entry<String, String> entry : prefixToUri.entrySet()) {
            if (namespaceURI.equals(entry.getValue())) {
                return entry.getKey();
            }
        }
        return null;
    }

    public Iterator<String> getPrefixes(String namespaceURI) {
        if (namespaceURI == null) {
            throw new IllegalArgumentException(
                    "namespaceURI must not be null");
        }

        List<String> result = new ArrayList<String>();
        for (Map.Entry<String, String> entry : prefixToUri.entrySet()) {
            if (namespaceURI.equals(entry.getValue())) {
                result.add(entry.getKey());
            }
        }
        return result.iterator();
    }
}
```

Khi dùng context tổng quát, cần validate map đầu vào: prefix không rỗng, không ghi đè prefix dành riêng, URI không null và không có hai cấu hình mâu thuẫn ngoài ý muốn. Ví dụ trên minh họa cách tra cứu; production code nên kiểm tra map ngay khi khởi tạo.

## 7. Truy vấn tài liệu có default namespace

Kết hợp DOM namespace-aware, XPath và NamespaceContext:

```java
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

DocumentBuilderFactory documentFactory =
        DocumentBuilderFactory.newInstance();
documentFactory.setNamespaceAware(true);

Document document =
        documentFactory.newDocumentBuilder().parse(inputStream);

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(new CatalogNamespaceContext());

String expression =
        "/c:catalog/c:book/c:title/text()";

NodeList titles = (NodeList) xpath.evaluate(
        expression,
        document,
        XPathConstants.NODESET
);

for (int i = 0; i < titles.getLength(); i++) {
    System.out.println(titles.item(i).getNodeValue());
}
```

Biểu thức dùng prefix `c` dù XML khai báo default namespace. NamespaceContext giải quyết prefix thành URI và XPath engine so khớp expanded name.

Kết quả `NODESET` là tập node phù hợp. Nếu không có node nào, `NodeList.getLength()` trả về 0; đó không phải lỗi cú pháp XPath.

## 8. Prefix trong XML và prefix trong XPath có thể khác nhau

Giả sử XML dùng prefix `x`:

```xml
<x:catalog xmlns:x="urn:example:catalog">
    <x:book>
        <x:title>Java</x:title>
    </x:book>
</x:catalog>
```

XPath có thể dùng prefix `c`:

```text
/c:catalog/c:book/c:title
```

Nếu `c` và `x` cùng đại diện `urn:example:catalog` trong ngữ cảnh tương ứng, truy vấn vẫn khớp. XPath không so sánh tên prefix được viết trong tài liệu; nó so sánh namespace URI và local name.

Điều này giúp truy vấn không phụ thuộc cách nhà cung cấp XML chọn prefix. Khi tài liệu đổi từ prefix `x` sang `doc` mà URI giữ nguyên, XPath dùng prefix truy vấn `c` vẫn hoạt động.

## 9. Tài liệu có nhiều namespace

Một XML có thể dùng namespace mặc định cho phần tử nghiệp vụ và namespace khác cho metadata:

```xml
<catalog xmlns="urn:example:catalog"
         xmlns:m="urn:example:metadata">
    <book id="b-101" m:status="published">
        <title>Java</title>
        <m:reviewed>true</m:reviewed>
    </book>
</catalog>
```

Khai báo hai prefix cho truy vấn:

```java
Map<String, String> mappings =
        new HashMap<String, String>();

mappings.put("c", "urn:example:catalog");
mappings.put("m", "urn:example:metadata");

xpath.setNamespaceContext(new MapNamespaceContext(mappings));
```

Sau đó truy vấn element ở catalog namespace và metadata namespace:

```text
/c:catalog/c:book[m:reviewed = 'true']/c:title
```

Prefix `c` và `m` là bí danh trong XPath. Chúng có thể khác prefix trong tài liệu XML nhưng URI phải khớp chính xác.

Nếu cùng một namespace URI được ánh xạ bằng nhiều prefix, các prefix đó đều đại diện cùng expanded name. Nên chọn tên prefix dễ đọc và thống nhất trong code để biểu thức dễ bảo trì.

## 10. Default namespace không áp dụng cho attribute không tiền tố

Một điểm dễ nhầm: default namespace trong XML áp dụng cho element không prefix, nhưng không áp dụng cho attribute không prefix.

Với XML:

```xml
<book xmlns="urn:example:catalog"
      xmlns:m="urn:example:metadata"
      id="b-101"
      m:status="published"/>
```

Các tên có namespace:

| Node | Namespace URI | Local name |
| --- | --- | --- |
| Element `book` | `urn:example:catalog` | `book` |
| Attribute `id` | Namespace rỗng | `id` |
| Attribute `m:status` | `urn:example:metadata` | `status` |

Vì vậy, XPath đúng để chọn attribute:

```text
/c:book/@id
/c:book/@m:status
```

`@id` không cần prefix vì attribute đó thuộc namespace rỗng. `@m:status` cần prefix vì attribute được khai báo có namespace URI.

Không viết `@c:id` chỉ vì element cha thuộc catalog namespace. Namespace của element không tự lan sang attribute.

## 11. Phần tử reset default namespace

XML có thể hủy namespace mặc định ở một nhánh con:

```xml
<catalog xmlns="urn:example:catalog">
    <book>
        <title>In catalog</title>
        <note xmlns="">Outside catalog namespace</note>
    </book>
</catalog>
```

`c:catalog`, `c:book` và `c:title` thuộc catalog namespace. `note` không thuộc namespace nào.

Có thể chọn note bằng tên không prefix:

```text
/c:catalog/c:book/note
```

Hoặc kiểm tra namespace rõ ràng:

```text
/c:catalog/c:book/*[local-name() = 'note'
                    and namespace-uri() = '']
```

Không dùng tên không prefix để truy vấn phần tử trong default namespace; chỉ dùng khi phần tử thực sự thuộc namespace rỗng.

## 12. Dùng local-name() và namespace-uri()

Có thể viết XPath không cần prefix bằng cách kiểm tra local name và namespace URI:

```text
//*[local-name() = 'book'
   and namespace-uri() = 'urn:example:catalog']
```

Cách này có ích khi xử lý tài liệu không kiểm soát được prefix hoặc khi cần chẩn đoán cấu trúc namespace. Tuy nhiên, nó có nhược điểm:

- Biểu thức dài và khó đọc hơn.
- Dễ bỏ sót điều kiện namespace URI rồi vô tình chọn nhiều phần tử trùng local name.
- Khó bảo trì khi biểu thức có nhiều bước và nhiều namespace.
- Có thể làm XPath engine phải xét nhiều node hơn so với đường dẫn cụ thể.

Ưu tiên prefix cùng NamespaceContext khi namespace URI đã biết. Dùng `local-name()` và `namespace-uri()` khi thực sự cần truy vấn linh hoạt và luôn kiểm tra cả hai điều kiện.

## 13. Dùng XPathVariableResolver cho dữ liệu đầu vào

Không nối trực tiếp dữ liệu bên ngoài vào chuỗi XPath. Việc nối chuỗi có thể làm sai cú pháp, thay đổi ý nghĩa biểu thức hoặc tạo XPath injection.

Ví dụ không an toàn:

```java
String userId = request.getParameter("id");

String expression =
        "/c:catalog/c:book[@id='" + userId + "']";

Node node = (Node) xpath.evaluate(
        expression, document, XPathConstants.NODE);
```

Nếu giá trị chứa dấu nháy hoặc cú pháp XPath, biểu thức có thể bị thay đổi. JAXP cung cấp `XPathVariableResolver` để giải quyết biến trong biểu thức:

```java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPathVariableResolver;

final String requestedId = validatedId;

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if (new QName("bookId").equals(variableName)) {
            return requestedId;
        }
        return null;
    }
});

XPathExpression expression =
        xpath.compile("/c:catalog/c:book[@id = $bookId]");

Node selected = (Node) expression.evaluate(
        document, XPathConstants.NODE);
```

Biểu thức XPath được biên dịch với biến `$bookId`. Resolver cung cấp giá trị dữ liệu theo contract của API. Giá trị được truyền như dữ liệu thay vì ghép vào grammar XPath.

Cần lưu ý:

- Cấu hình resolver trước khi compile expression.
- Chỉ resolve các QName biến mà ứng dụng dự kiến.
- Kiểm tra null và kiểu dữ liệu biến.
- Variable thay thế giá trị, không thay thế tên element, tên attribute, toán tử hoặc đoạn cú pháp XPath.
- Nếu cần chọn tên node động, dùng allowlist QName hoặc xây dựng biểu thức từ cấu trúc đã kiểm soát.

## 14. Biên dịch và tái sử dụng XPathExpression

`XPath.compile(String)` biên dịch biểu thức thành `XPathExpression`. Khi một truy vấn được dùng nhiều lần, compile một lần có thể tránh việc phân tích cú pháp lặp lại:

```java
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(new CatalogNamespaceContext());

XPathExpression findTitles =
        xpath.compile("/c:catalog/c:book/c:title");

NodeList titles = (NodeList) findTitles.evaluate(
        document, XPathConstants.NODESET);
```

Có thể dùng cùng expression cho nhiều DOM document có cấu trúc namespace phù hợp. NamespaceContext là một phần của cấu hình XPath tại thời điểm compile; hãy tạo context đúng trước khi compile.

Không giả định mọi object XPath đều thread-safe. Các đối tượng `XPathFactory`, `XPath` và `XPathExpression` không được thiết kế để chia sẻ tùy tiện giữa các thread hoặc gọi lồng nhau đồng thời. Tạo instance theo request/thread hoặc đồng bộ hóa đúng cách nếu có lý do tái sử dụng. Không chia sẻ một XPath mutable toàn cục giữa nhiều request.

## 15. Chọn kiểu kết quả và xử lý trường hợp không có node

JAXP định nghĩa các kiểu kết quả phổ biến qua `XPathConstants`:

| Kiểu | Mục đích |
| --- | --- |
| `NODESET` | Tập node |
| `NODE` | Một node |
| `STRING` | Giá trị chuỗi |
| `NUMBER` | Giá trị số |
| `BOOLEAN` | Giá trị boolean |

Ví dụ kiểm tra có sách nào không:

```java
Boolean hasBook = (Boolean) xpath.evaluate(
        "/c:catalog/c:book",
        document,
        XPathConstants.BOOLEAN
);
```

Ví dụ lấy chuỗi:

```java
String firstTitle = xpath.evaluate(
        "string((/c:catalog/c:book/c:title)[1])",
        document
);
```

Với kết quả `NODE`, giá trị trả về có thể là `null` nếu không có node. Với `NODESET`, kiểm tra độ dài NodeList. Với `STRING`, chuỗi rỗng có thể là kết quả hợp lệ; không đồng nhất nó với lỗi cú pháp.

Chọn return type phù hợp với mục đích. Nếu chỉ cần kiểm tra tồn tại, kiểu boolean thường diễn đạt ý định rõ hơn lấy toàn bộ NodeList.

## 16. Bảo vệ XML parser trước khi chạy XPath

XPath chỉ đánh giá cây dữ liệu đã được parse. Rủi ro XML External Entity (XXE) và tải tài nguyên bên ngoài chủ yếu phát sinh trong quá trình parser đọc XML, trước khi XPath được đánh giá.

Với XML không tin cậy, cấu hình parser theo chính sách an toàn của ứng dụng. Ví dụ với JAXP trên JDK hiện đại:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();

factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

// Chặn truy cập external DTD và schema theo JAXP.
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

// Với parser hỗ trợ các feature này, từ chối DOCTYPE và external entities.
factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true);
factory.setFeature(
        "http://xml.org/sax/features/external-general-entities",
        false);
factory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities",
        false);
factory.setFeature(
        "http://apache.org/xml/features/nonvalidating/load-external-dtd",
        false);
```

Các URI feature cụ thể phụ thuộc parser provider; ứng dụng phải kiểm tra khả năng hỗ trợ và xử lý lỗi cấu hình theo chính sách fail closed. Không bỏ qua âm thầm một thiết lập bảo mật quan trọng khi parser không hỗ trợ.

`setExpandEntityReferences(false)` không phải biện pháp XXE đầy đủ nếu đứng một mình. Cần kiểm soát DOCTYPE, external entity và quyền truy cập external resource. Các thuộc tính `ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` thuộc các JAXP hiện đại; kiểm tra runtime mục tiêu nếu duy trì ứng dụng trên JDK cũ.

Không tắt bảo vệ chỉ để một tài liệu không tin cậy có thể tải DTD hoặc entity từ mạng. Nếu nghiệp vụ cần DTD, thiết kế allowlist resolver và nguồn tài nguyên tin cậy thay vì cho phép truy cập tùy ý.

## 17. Kiểm thử namespace và XPath

Test nên tạo các XML nhỏ bao phủ namespace mặc định, prefix thay đổi và nhiều namespace. Không chỉ test trên một file mẫu duy nhất.

Các trường hợp quan trọng:

| Trường hợp | Kỳ vọng |
| --- | --- |
| Element có default namespace | XPath cần prefix truy vấn được ánh xạ URI |
| Element không namespace | XPath name test không prefix có thể khớp |
| XML prefix đổi tên nhưng URI giữ nguyên | Truy vấn vẫn hoạt động |
| Namespace URI thay đổi | Truy vấn với mapping cũ không còn khớp |
| Attribute không prefix dưới default namespace | Attribute thuộc namespace rỗng |
| Attribute có prefix | Cần prefix ánh xạ URI tương ứng |
| Element con dùng `xmlns=""` | Element con thuộc namespace rỗng |
| Không có node phù hợp | NODESET rỗng hoặc NODE null |
| Biến XPath chứa dấu nháy | Giá trị được truyền như variable, không sửa grammar |
| XML có DOCTYPE/external entity | Parser từ chối hoặc xử lý theo chính sách bảo mật |

Ví dụ test đơn giản với XML string:

```java
String xml =
        "<catalog xmlns='urn:example:catalog'>" +
        "<book id='b-1'><title>Java</title></book>" +
        "</catalog>";

DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);

Document document = factory.newDocumentBuilder().parse(
        new org.xml.sax.InputSource(
                new java.io.StringReader(xml)));

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(new CatalogNamespaceContext());

Double count = (Double) xpath.evaluate(
        "count(/c:catalog/c:book)",
        document,
        XPathConstants.NUMBER
);

if (count.doubleValue() != 1.0d) {
    throw new AssertionError("Expected one book");
}
```

Trong test thực tế, dùng JUnit hoặc framework đang có của dự án. Test nên cố định namespace URI và kiểm tra kết quả theo expanded name, không dựa vào prefix tình cờ trong XML.

## 18. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `/catalog/book` với default namespace | Không chọn được element mong muốn | Đặt prefix trong XPath và ánh xạ URI |
| Nghĩ prefix XPath phải giống prefix XML | Truy vấn phụ thuộc cách viết tài liệu | Dùng prefix riêng, cùng URI |
| Quên `setNamespaceAware(true)` | DOM thiếu thông tin namespace như mong đợi | Bật trước khi parse |
| So sánh `getNodeName()` | Sai khi prefix tài liệu đổi | So sánh namespace URI và local name |
| Ánh xạ prefix tới sai URI | Node không được chọn | Kiểm tra URI chính xác |
| Cho rằng default namespace áp dụng cho attribute | Truy vấn sai attribute | Attribute không prefix thuộc namespace rỗng |
| Dùng prefix rỗng để map default namespace cho XPath 1.0 | Unprefixed name test vẫn không có namespace | Dùng prefix tường minh |
| Dùng `local-name()` mà bỏ `namespace-uri()` | Chọn nhầm node cùng local name ở namespace khác | Kiểm tra cả hai |
| Nối dữ liệu user vào XPath | XPath injection hoặc lỗi cú pháp | Dùng XPathVariableResolver |
| Dùng một XPath mutable toàn cục | Race hoặc hành vi không xác định khi truy cập đồng thời | Tạo instance riêng hoặc đồng bộ |
| Parse XML không tin cậy mà không harden parser | XXE hoặc truy cập tài nguyên ngoài | Cấu hình parser trước khi parse |
| Nghĩ XPath xử lý XXE sau khi parse | Bỏ sót rủi ro nằm ở parser | Bảo vệ DocumentBuilderFactory |
| Coi NODE null và NODESET rỗng là lỗi cú pháp | Xử lý sai kết quả hợp lệ | Kiểm tra return type và trường hợp không có node |

## 19. Bài tập tự đánh giá

### Bài 1. Default namespace

XML khai báo `xmlns="urn:shop"` trên root. XPath 1.0 `/shop` có chọn root không?

**Đáp án:** Không. Name test `shop` không prefix tìm phần tử thuộc namespace rỗng. Cần dùng prefix truy vấn như `s:shop` và ánh xạ `s` tới `urn:shop`.

### Bài 2. Prefix khác nhau

XML dùng `x:book` với URI `urn:book`. XPath dùng `b:book` có thể chọn node không?

**Đáp án:** Có, nếu NamespaceContext ánh xạ `b` tới đúng `urn:book`. Prefix không phải danh tính namespace.

### Bài 3. Attribute

Trong `<book xmlns="urn:book" id="1"/>`, attribute `id` thuộc namespace nào?

**Đáp án:** Namespace rỗng. Default namespace không áp dụng cho attribute không prefix.

### Bài 4. DOM

Cần gọi method nào trên DocumentBuilderFactory trước khi parse XML để DOM nhận biết namespace?

**Đáp án:** `setNamespaceAware(true)`.

### Bài 5. NamespaceContext

Method nào ánh xạ prefix truy vấn sang namespace URI?

**Đáp án:** `NamespaceContext.getNamespaceURI(String prefix)`.

### Bài 6. Dữ liệu đầu vào

Có nên nối user ID vào XPath literal không?

**Đáp án:** Không. Dùng biến XPath và `XPathVariableResolver` để truyền giá trị như dữ liệu.

### Bài 7. Không có kết quả

XPath evaluate với `XPathConstants.NODESET` không tìm thấy node thì xử lý thế nào?

**Đáp án:** Kiểm tra `NodeList.getLength()` bằng 0; đây là kết quả rỗng hợp lệ.

### Bài 8. Bảo mật XML

Vì sao cần harden parser trước khi chạy XPath?

**Đáp án:** External entity và truy cập DTD phát sinh khi parse XML. XPath đánh giá DOM sau đó nên không thay thế bảo vệ parser.

## 20. Checklist khi truy vấn XML có namespace

1. DocumentBuilderFactory có bật namespace-aware trước khi parse không?
2. Namespace URI có được xác định từ contract XML thay vì suy đoán từ prefix không?
3. XPath có dùng prefix tường minh cho element thuộc default namespace không?
4. NamespaceContext có ánh xạ đúng prefix truy vấn sang URI không?
5. Có xử lý đúng prefix xml/xmlns và prefix không xác định không?
6. Có phân biệt element và attribute không prefix không?
7. Có tính đến phần tử con reset namespace bằng `xmlns=""` không?
8. Có dùng URI cùng local name thay vì so sánh nodeName chứa prefix không?
9. Có dùng XPathVariableResolver thay vì ghép dữ liệu ngoài vào biểu thức không?
10. Có kiểm tra kiểu kết quả NODE/NODESET/STRING/BOOLEAN phù hợp không?
11. Có tránh chia sẻ XPath mutable không an toàn giữa các thread không?
12. Parser có được harden trước XML không tin cậy không?
13. Các feature bảo mật có được kiểm tra trên parser provider triển khai không?
14. Test có bao phủ default namespace, prefix đổi tên, attribute và namespace rỗng không?
15. Có xác nhận giới hạn XPath 1.0 của JAXP khi chọn biểu thức không?

## 21. Tài liệu tham khảo

- [Java SE 26 API — javax.xml.xpath](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/xpath/package-summary.html): API XPath của JAXP, XPathFactory, XPath, XPathExpression và resolver.
- [Java SE 26 API — NamespaceContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/namespace/NamespaceContext.html): hợp đồng ánh xạ prefix và namespace URI.
- [Java SE 26 API — DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html): namespace-aware, secure processing và cấu hình parser DOM.
- [W3C — XML Namespaces](https://www.w3.org/TR/xml-names/): namespace URI, prefix, default namespace và quy tắc namespace của attribute.
- [W3C — XML Path Language (XPath) Version 1.0](https://www.w3.org/TR/1999/REC-xpath-19991116/): QName, node test và namespace trong XPath 1.0.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): cấu hình parser an toàn khi xử lý XML không tin cậy.

**Ghi nhớ:** Default namespace trong XML áp dụng cho element không prefix, nhưng XPath 1.0 không tự lấy namespace đó cho name test không prefix. Bật namespace-aware khi parse DOM, ánh xạ một prefix truy vấn bất kỳ tới namespace URI bằng NamespaceContext, và dùng prefix đó trong XPath. Attribute không prefix vẫn thuộc namespace rỗng; dữ liệu bên ngoài nên truyền qua XPath variable thay vì ghép chuỗi.
