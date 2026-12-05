# NamespaceContext và ánh xạ tiền tố

## 1. Vì sao XPath cần NamespaceContext?

XML namespace cho phép nhiều vocabulary dùng chung một tài liệu mà không nhầm tên phần tử. Một tên có namespace được nhận diện bằng cặp **namespace URI + local name**; tiền tố chỉ là bí danh viết tắt cho URI đó.

Ví dụ:

```xml
<inv:invoice xmlns:inv="urn:example:invoice"
             xmlns:com="urn:example:common">
    <inv:line>
        <com:sku>BK-100</com:sku>
    </inv:line>
</inv:invoice>
```

Trong tài liệu này, `inv` là tiền tố của namespace `urn:example:invoice`, còn `com` là tiền tố của `urn:example:common`.

Khi viết XPath trong Java, expression cũng có thể dùng tiền tố:

```xpath
/inv:invoice/inv:line/com:sku
```

XPath engine cần biết mỗi tiền tố trong expression tương ứng với namespace URI nào. `NamespaceContext` cung cấp ánh xạ đó cho XPath. Nó không sửa XML, không thêm namespace declaration vào DOM và cũng không yêu cầu tiền tố trong expression phải giống tiền tố được dùng trong tài liệu nguồn.

## 2. Namespace URI mới là định danh; prefix chỉ là bí danh

Hai tài liệu sau có thể mô tả cùng một tên phần tử:

```xml
<inv:invoice xmlns:inv="urn:example:invoice"/>
<doc:invoice xmlns:doc="urn:example:invoice"/>
```

Tiền tố khác nhau nhưng namespace URI và local name giống nhau. Về mặt namespace, hai tên phần tử tương đương.

Ngược lại, hai URI khác nhau tạo thành hai namespace khác nhau dù dùng cùng một prefix:

```xml
<inv:invoice xmlns:inv="urn:example:invoice"/>
<inv:invoice xmlns:inv="urn:example:billing"/>
```

Không nên so khớp namespace bằng tên prefix hoặc bằng chuỗi tên hiển thị. Hãy dùng URI chính xác. Namespace URI được so sánh như một chuỗi định danh; chữ hoa/thường và dấu gạch chéo cuối URI đều có thể làm chúng khác nhau.

Trong XPath, tiền tố do expression sử dụng được ánh xạ độc lập:

```xpath
/invoice:invoice/invoice:line/common:sku
```

Expression trên vẫn có thể chọn phần tử trong ví dụ XML đầu nếu context ánh xạ:

| Prefix trong XPath | Namespace URI |
| --- | --- |
| `invoice` | `urn:example:invoice` |
| `common` | `urn:example:common` |

Tên prefix trong XPath là lựa chọn của người viết expression. Điều kiện là prefix phải được khai báo trong NamespaceContext trước khi compile XPath.

## 3. Hợp đồng của NamespaceContext

`javax.xml.namespace.NamespaceContext` có ba phương thức:

| Phương thức | Vai trò |
| --- | --- |
| `getNamespaceURI(String prefix)` | Tìm namespace URI ứng với prefix |
| `getPrefix(String namespaceURI)` | Trả về một prefix đại diện cho namespace URI |
| `getPrefixes(String namespaceURI)` | Trả về iterator của các prefix được ánh xạ tới URI |

Quy tắc quan trọng của hợp đồng:

- Truyền đối số `null` làm phát sinh `NullPointerException`.
- Prefix không được biết phải trả về `XMLConstants.NULL_NS_URI`, tức chuỗi rỗng.
- Namespace URI không được ánh xạ phải làm `getPrefix()` trả `null`.
- Namespace URI không được ánh xạ phải làm `getPrefixes()` trả iterator rỗng.
- `xml` luôn được ánh xạ tới `http://www.w3.org/XML/1998/namespace`.
- `xmlns` luôn được ánh xạ tới `http://www.w3.org/2000/xmlns/`.

Một namespace URI có thể có nhiều prefix. `getPrefix()` chỉ trả một prefix; không dựa vào việc nó luôn trả một bí danh cụ thể nếu có nhiều bí danh. Dùng `getPrefixes()` khi cần liệt kê tất cả.

Ví dụ:

```java
NamespaceContext context = ...;

String uri = context.getNamespaceURI("inv");
String onePrefix = context.getPrefix("urn:example:invoice");
Iterator<String> prefixes =
        context.getPrefixes("urn:example:invoice");
```

## 4. NamespaceContext không tự lấy prefix từ XML

Một nhầm lẫn phổ biến là cho rằng XPath tự đọc mọi khai báo namespace trong tài liệu rồi dùng những prefix đó trong expression. Với JAXP XPath, cần cung cấp NamespaceContext cho các prefix được viết trong XPath expression.

Ví dụ XML khai báo `inv` nhưng XPath dùng `i`:

```xml
<inv:invoice xmlns:inv="urn:example:invoice">
    <inv:number>INV-2026-001</inv:number>
</inv:invoice>
```

XPath vẫn có thể dùng bí danh khác:

```xpath
/i:invoice/i:number
```

Miễn là context ánh xạ `i` tới `urn:example:invoice`. Điều này làm expression ổn định ngay cả khi tài liệu đầu vào đổi prefix từ `inv` sang `doc`.

NamespaceContext cũng không làm DOM trở nên namespace-aware. Khi parse XML để dùng XPath, phải bật namespace awareness trên parser DOM:

```java
DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
```

Nếu DOM được tạo mà không bật namespace awareness, các node có thể không có namespace URI/local name theo cách XPath namespace cần; ánh xạ prefix riêng sẽ không khắc phục được việc parse sai mô hình namespace.

## 5. Namespace mặc định và tên không có prefix trong XPath

XML có thể khai báo namespace mặc định:

```xml
<invoice xmlns="urn:example:invoice">
    <line id="10">
        <sku>BK-100</sku>
    </line>
</invoice>
```

Trong XML này, các phần tử invoice, line và sku thuộc namespace `urn:example:invoice`. Tuy nhiên, trong XPath 1.0, QName không có prefix trong node test được hiểu là tên thuộc **không namespace**.

NamespaceContext vẫn có thể ánh xạ tiền tố mặc định (chuỗi rỗng) khi ứng dụng cần mô tả namespace mặc định của XML. Tuy nhiên, việc ánh xạ đó không làm QName không prefix trong XPath 1.0 tự động chọn namespace mặc định; hãy dùng một prefix tường minh trong expression.

Vì vậy expression sau thường không chọn được phần tử invoice ở trên:

```xpath
/invoice/line/sku
```

Hãy tự đặt prefix trong XPath và ánh xạ nó tới URI của namespace mặc định:

```xpath
/inv:invoice/inv:line/inv:sku
```

NamespaceContext không bắt buộc prefix `inv` phải xuất hiện trong XML; nó chỉ cần ánh xạ `inv` tới `urn:example:invoice`.

Một điểm khác: namespace mặc định áp dụng cho tên phần tử không prefix, nhưng không tự áp dụng cho tên thuộc tính không prefix. Trong ví dụ trên, `@id` là thuộc không namespace. Nếu thuộc tính được khai báo với prefix, XPath cũng phải dùng prefix tương ứng:

```xml
<invoice xmlns="urn:example:invoice"
         xmlns:meta="urn:example:metadata"
         meta:source="import">
    <line id="10"/>
</invoice>
```

`@id` không namespace; `@meta:source` thuộc namespace `urn:example:metadata`.

## 6. Tạo NamespaceContext bằng ánh xạ đơn giản

Nếu ứng dụng chỉ có một vài prefix cố định, có thể triển khai NamespaceContext từ hai bản đồ:

- Prefix → namespace URI để phục vụ `getNamespaceURI()`.
- Namespace URI → danh sách prefix để phục vụ `getPrefix()` và `getPrefixes()`.

Ví dụ triển khai bất biến, phù hợp cho cấu hình namespace cố định:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;

public final class MapNamespaceContext implements NamespaceContext {
    private final Map<String, String> prefixToUri;
    private final Map<String, List<String>> uriToPrefixes;

    public MapNamespaceContext(Map<String, String> mappings) {
        if (mappings == null) {
            throw new NullPointerException("mappings");
        }

        Map<String, String> forward =
                new LinkedHashMap<String, String>();
        forward.put(XMLConstants.XML_NS_PREFIX, XMLConstants.XML_NS_URI);
        forward.put(XMLConstants.XMLNS_ATTRIBUTE,
                XMLConstants.XMLNS_ATTRIBUTE_NS_URI);

        for (Map.Entry<String, String> entry : mappings.entrySet()) {
            String prefix = entry.getKey();
            String uri = entry.getValue();
            if (prefix == null) {
                throw new NullPointerException("prefix");
            }
            if (uri == null) {
                throw new NullPointerException("namespace URI");
            }

            if (XMLConstants.XML_NS_PREFIX.equals(prefix)
                    && !XMLConstants.XML_NS_URI.equals(uri)) {
                throw new IllegalArgumentException(
                        "The xml prefix has a reserved namespace URI");
            }
            if (XMLConstants.XMLNS_ATTRIBUTE.equals(prefix)
                    && !XMLConstants.XMLNS_ATTRIBUTE_NS_URI.equals(uri)) {
                throw new IllegalArgumentException(
                        "The xmlns prefix has a reserved namespace URI");
            }
            if (XMLConstants.XML_NS_URI.equals(uri)
                    && !XMLConstants.XML_NS_PREFIX.equals(prefix)) {
                throw new IllegalArgumentException(
                        "The XML namespace URI must use the xml prefix");
            }
            if (XMLConstants.XMLNS_ATTRIBUTE_NS_URI.equals(uri)
                    && !XMLConstants.XMLNS_ATTRIBUTE.equals(prefix)) {
                throw new IllegalArgumentException(
                        "The XMLNS namespace URI must use the xmlns prefix");
            }

            forward.put(prefix, uri);
        }

        Map<String, List<String>> reverse =
                new LinkedHashMap<String, List<String>>();
        for (Map.Entry<String, String> entry : forward.entrySet()) {
            List<String> prefixes = reverse.get(entry.getValue());
            if (prefixes == null) {
                prefixes = new ArrayList<String>();
                reverse.put(entry.getValue(), prefixes);
            }
            prefixes.add(entry.getKey());
        }

        Map<String, List<String>> immutableReverse =
                new LinkedHashMap<String, List<String>>();
        for (Map.Entry<String, List<String>> entry : reverse.entrySet()) {
            immutableReverse.put(
                    entry.getKey(),
                    Collections.unmodifiableList(
                            new ArrayList<String>(entry.getValue())));
        }

        this.prefixToUri = Collections.unmodifiableMap(forward);
        this.uriToPrefixes =
                Collections.unmodifiableMap(immutableReverse);
    }

    public String getNamespaceURI(String prefix) {
        if (prefix == null) {
            throw new NullPointerException("prefix");
        }
        String uri = prefixToUri.get(prefix);
        return uri == null ? XMLConstants.NULL_NS_URI : uri;
    }

    public String getPrefix(String namespaceURI) {
        if (namespaceURI == null) {
            throw new NullPointerException("namespaceURI");
        }
        List<String> prefixes = uriToPrefixes.get(namespaceURI);
        return prefixes == null || prefixes.isEmpty()
                ? null : prefixes.get(0);
    }

    public Iterator<String> getPrefixes(String namespaceURI) {
        if (namespaceURI == null) {
            throw new NullPointerException("namespaceURI");
        }
        List<String> prefixes = uriToPrefixes.get(namespaceURI);
        return prefixes == null
                ? Collections.<String>emptyList().iterator()
                : prefixes.iterator();
    }
}
```

Constructor sao chép dữ liệu đầu vào, xây dựng bản đồ ngược và đóng băng các map/list. Caller không thể sửa namespace mapping sau khi context đã được tạo. Điều này giúp XPath expression có hành vi ổn định và tránh việc thay đổi map trong khi ứng dụng đang dùng context.

Triển khai trên cũng giữ hai ánh xạ dành riêng `xml` và `xmlns`, từ chối gán lại chúng sang URI khác và không cho URI reserved được gán cho prefix tùy ý.

## 7. Cấu hình mapping và sử dụng với XPath

Sau khi có lớp context, tạo mapping cho expression:

```java
import java.util.LinkedHashMap;
import java.util.Map;
import javax.xml.namespace.NamespaceContext;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;

Map<String, String> mappings =
        new LinkedHashMap<String, String>();
mappings.put("inv", "urn:example:invoice");
mappings.put("common", "urn:example:common");

NamespaceContext context = new MapNamespaceContext(mappings);

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(context);

XPathExpression expression = xpath.compile(
        "/inv:invoice/inv:line/common:sku");
```

Thứ tự quan trọng:

1. Tạo mapping prefix → URI.
2. Gắn context bằng `setNamespaceContext()`.
3. Compile XPath expression có dùng các prefix đó.
4. Evaluate expression trên tài liệu.

Nên gắn context trước khi compile. XPathExpression đã compile không nên được kỳ vọng tự thay đổi namespace mapping nếu sau đó ứng dụng gọi `setNamespaceContext()` trên XPath object.

## 8. Ví dụ đầy đủ: parse DOM và truy vấn namespace

Ví dụ sau dùng prefix trong XPath khác với prefix trong XML. XML dùng `inv` và `c`; expression dùng `doc` và `common`:

```java
import java.io.StringReader;
import java.util.LinkedHashMap;
import java.util.Map;
import javax.xml.namespace.NamespaceContext;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;

String xml =
        "<inv:invoice xmlns:inv='urn:example:invoice' "
      + "xmlns:c='urn:example:common'>"
      + "  <inv:line><c:sku>BK-100</c:sku></inv:line>"
      + "  <inv:line><c:sku>BK-200</c:sku></inv:line>"
      + "</inv:invoice>";

DocumentBuilderFactory dbf =
        DocumentBuilderFactory.newInstance();
dbf.setNamespaceAware(true);
Document document = dbf.newDocumentBuilder().parse(
        new InputSource(new StringReader(xml)));

Map<String, String> mappings =
        new LinkedHashMap<String, String>();
mappings.put("doc", "urn:example:invoice");
mappings.put("common", "urn:example:common");

NamespaceContext context = new MapNamespaceContext(mappings);
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(context);

XPathExpression expression = xpath.compile(
        "/doc:invoice/doc:line/common:sku");

NodeList nodes = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);

for (int i = 0; i < nodes.getLength(); i++) {
    System.out.println(nodes.item(i).getTextContent());
}
```

Kết quả:

```text
BK-100
BK-200
```

XPath engine đối chiếu namespace URI được ánh xạ trong context với namespace URI của các DOM node. Prefix trong XML và prefix trong XPath có thể khác nhau mà truy vấn vẫn chính xác.

## 9. Nhiều prefix cùng ánh xạ một namespace URI

Một namespace URI có thể có nhiều bí danh:

```java
Map<String, String> mappings =
        new LinkedHashMap<String, String>();
mappings.put("inv", "urn:example:invoice");
mappings.put("invoice", "urn:example:invoice");
mappings.put("doc", "urn:example:invoice");
```

Khi đó:

- `getNamespaceURI("inv")`, `getNamespaceURI("invoice")` và `getNamespaceURI("doc")` cùng trả một URI.
- `getPrefix("urn:example:invoice")` trả về một trong các prefix đã đăng ký.
- `getPrefixes("urn:example:invoice")` trả về tất cả các prefix.

Không viết logic phụ thuộc thứ tự prefix được trả về bởi một implementation tùy ý. Nếu cần một prefix cụ thể cho output, quản lý lựa chọn đó ở cấu hình của ứng dụng thay vì dựa vào `getPrefix()`.

## 10. Namespace mặc định trong XML: ví dụ đầy đủ

Với XML:

```xml
<invoice xmlns="urn:example:invoice">
    <line id="10">A</line>
</invoice>
```

Tạo context:

```java
Map<String, String> mappings =
        new LinkedHashMap<String, String>();
mappings.put("i", "urn:example:invoice");
NamespaceContext context = new MapNamespaceContext(mappings);

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(context);

XPathExpression expression =
        xpath.compile("/i:invoice/i:line[@id='10']");
```

Expression này chọn đúng phần tử line trong namespace mặc định. Điều kiện `@id` không có prefix vì thuộc tính id không namespace. Nếu thuộc tính thuộc namespace khác, phải khai báo prefix và viết node test có prefix cho thuộc tính.

Không cố dùng `setNamespaceContext` để khiến XPath hiểu tên không prefix là thuộc namespace mặc định của XML. Với XPath 1.0, cách rõ ràng và ổn định là gắn prefix tường minh trong expression.

## 11. Kiểm tra hợp đồng NamespaceContext

Có thể kiểm tra context trước khi dùng trong XPath:

```java
import javax.xml.XMLConstants;

NamespaceContext context = new MapNamespaceContext(mappings);

String invoiceUri = context.getNamespaceURI("inv");
if (!"urn:example:invoice".equals(invoiceUri)) {
    throw new IllegalStateException("Incorrect invoice namespace");
}

String unknown = context.getNamespaceURI("missing");
if (!XMLConstants.NULL_NS_URI.equals(unknown)) {
    throw new IllegalStateException("Unknown prefix must map to empty URI");
}

if (context.getPrefix("urn:example:unknown") != null) {
    throw new IllegalStateException("Unexpected namespace mapping");
}
```

Kiểm tra thêm các trường hợp:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Prefix đã khai báo | Trả đúng namespace URI |
| Prefix chưa khai báo | Trả `XMLConstants.NULL_NS_URI` |
| URI đã khai báo | Trả một prefix |
| URI chưa khai báo | `getPrefix()` trả `null` |
| URI có nhiều prefix | `getPrefixes()` liệt kê các prefix |
| Đối số null | Ném `NullPointerException` |
| Prefix `xml` | Luôn trả XML namespace URI |
| Prefix `xmlns` | Luôn trả XMLNS namespace URI |

Các kiểm tra này giúp phát hiện lỗi cấu hình namespace trước khi XPath trả về NodeList rỗng, vốn có thể bị nhầm với việc tài liệu không chứa dữ liệu.

## 12. Compile và tái sử dụng XPathExpression

Nếu cùng một truy vấn được chạy trên nhiều tài liệu có cùng cấu trúc namespace, có thể compile expression một lần rồi evaluate nhiều lần:

```java
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(context);

XPathExpression findSku =
        xpath.compile("/inv:invoice/inv:line/com:sku");

NodeList firstResult = (NodeList) findSku.evaluate(
        firstDocument, XPathConstants.NODESET);
NodeList secondResult = (NodeList) findSku.evaluate(
        secondDocument, XPathConstants.NODESET);
```

XPathExpression giữ biểu thức đã compile cùng static context tại thời điểm compile. Khi namespace mapping thay đổi, compile expression mới với context mới.

Không chia sẻ tùy tiện cùng đối tượng XPath hoặc XPathExpression giữa nhiều thread. JAXP không đưa ra bảo đảm thread-safe chung cho các đối tượng này; tạo instance riêng theo tác vụ/thread hoặc đồng bộ theo thiết kế ứng dụng.

Nếu chỉ thay đổi tài liệu nguồn mà namespace mapping và expression giữ nguyên, tái sử dụng expression có thể giảm chi phí parse expression. Hãy đo hiệu năng trong workload thực tế trước khi thêm cache phức tạp.

## 13. Chẩn đoán XPath trả về rỗng

Khi expression hợp lệ nhưng không chọn được node, kiểm tra theo thứ tự:

1. DOM parser đã bật `setNamespaceAware(true)` chưa?
2. Namespace URI trong NamespaceContext có chính xác tuyệt đối không?
3. Prefix xuất hiện trong XPath expression đã được đăng ký chưa?
4. Có nhầm namespace mặc định của XML với tên không prefix trong XPath không?
5. Thuộc tính đang truy vấn có thực sự thuộc namespace không?
6. Namespace URI có dấu gạch chéo cuối hoặc khác chữ hoa/thường so với cấu hình không?
7. Expression có dùng nhầm namespace của phần tử cha hoặc con không?

Để quan sát node, có thể kiểm tra:

```java
System.out.println(node.getNodeName());
System.out.println(node.getLocalName());
System.out.println(node.getNamespaceURI());
```

`getNodeName()` thường gồm prefix trong tên hiển thị; `getLocalName()` và `getNamespaceURI()` giúp xác định expanded name khi DOM được parse namespace-aware.

Tránh chữa lỗi bằng cách bỏ namespace khỏi expression hoặc chỉ so khớp local-name() cho mọi node. Cách đó có thể vô tình chọn phần tử cùng local name nhưng thuộc vocabulary khác.

## 14. Bảo mật và dữ liệu namespace không tin cậy

NamespaceContext là cấu hình phân giải tên của XPath, không phải cơ chế bảo mật XML. Khi xử lý XML không tin cậy:

- Cấu hình parser DOM để hạn chế external entity và external DTD theo chính sách bảo mật ứng dụng.
- Chỉ cho phép namespace URI và prefix nằm trong bộ vocabulary mà ứng dụng hỗ trợ.
- Không lấy namespace URI từ input rồi tự động tải URL tương ứng; namespace URI là định danh, không mặc nhiên là địa chỉ cần truy cập.
- Không ghép dữ liệu người dùng trực tiếp vào XPath expression; dùng biến XPath nếu API/provider hỗ trợ hoặc validate dữ liệu theo ngữ cảnh.
- Giới hạn kích thước XML, độ sâu và thời gian xử lý nếu dữ liệu có thể lớn hoặc do bên ngoài kiểm soát.

Nếu namespace mapping được lấy từ cấu hình ngoài, validate prefix/URI và giữ context bất biến sau khi tạo. Không cho request thay đổi mapping dùng chung giữa các request.

## 15. Các lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Dùng prefix của XML trực tiếp trong XPath mà không cấu hình context | XPath engine không biết prefix đó | Gắn NamespaceContext trước khi compile |
| Nghĩ prefix phải giống nhau ở XML và XPath | Prefix chỉ là bí danh | Ánh xạ prefix expression tới đúng URI |
| So sánh theo prefix thay vì URI | Prefix có thể đổi giữa tài liệu | Dùng namespace URI + local name |
| Dùng `/invoice/line` với XML có default namespace | XPath 1.0 hiểu tên không prefix là no-namespace | Tạo prefix riêng trong XPath |
| Nghĩ thuộc tính không prefix thuộc default namespace | Default namespace không áp dụng cho unprefixed attribute | Truy vấn `@id` không prefix nếu attribute không namespace |
| Quên bật namespace awareness khi parse DOM | DOM node thiếu namespace metadata cần thiết | Gọi `setNamespaceAware(true)` |
| Trả `null` cho prefix không biết trong getNamespaceURI | Sai hợp đồng NamespaceContext | Trả `XMLConstants.NULL_NS_URI` |
| Trả chuỗi rỗng cho getPrefix khi URI không biết | Sai hợp đồng | Trả `null` |
| Chỉ trả một prefix khi caller cần tất cả | URI có thể có nhiều bí danh | Cài đặt getPrefixes đầy đủ |
| Sửa mapping sau khi compile XPath | Expression đã giữ static context khi compile | Tạo context và compile expression mới |
| Dùng local-name() cho mọi truy vấn | Có thể trộn node thuộc namespace khác nhau | Dùng prefix mapping chính xác |
| Nghĩ NamespaceContext ngăn XXE | Nó chỉ ánh xạ prefix, không cấu hình parser | Hardening XML parser riêng |

## 16. Bài tập tự kiểm tra

### Bài 1: Prefix khác nhau

XML dùng prefix `inv`, XPath dùng prefix `i`. Điều kiện nào giúp expression vẫn chọn đúng node?

**Đáp án:** NamespaceContext phải ánh xạ `i` tới đúng URI mà phần tử `inv` trong XML đang sử dụng. Prefix không cần giống nhau.

### Bài 2: Namespace mặc định

XML khai báo `<invoice xmlns="urn:example:invoice">`. Vì sao XPath `/invoice` không chọn phần tử này trong XPath 1.0?

**Đáp án:** QName không prefix trong XPath 1.0 thuộc không namespace. Hãy khai báo prefix trong NamespaceContext rồi dùng `/i:invoice`.

### Bài 3: Thuộc tính không prefix

Trong `<line xmlns="urn:example:invoice" id="10"/>`, thuộc tính `id` có namespace URI nào?

**Đáp án:** Không có namespace URI. Default namespace không áp dụng cho tên thuộc tính không prefix.

### Bài 4: Prefix không tồn tại

`getNamespaceURI("unknown")` phải trả về gì?

**Đáp án:** `XMLConstants.NULL_NS_URI`, tức chuỗi rỗng, không phải `null`.

### Bài 5: Nhiều prefix

Một URI có ba prefix. `getPrefix(uri)` có phải trả về cả ba không?

**Đáp án:** Không. Nó trả một prefix; `getPrefixes(uri)` trả iterator liệt kê tất cả.

### Bài 6: DOM namespace-aware

NamespaceContext đã cấu hình đúng nhưng XPath vẫn không tìm thấy node. Một cấu hình parser quan trọng cần kiểm tra là gì?

**Đáp án:** `DocumentBuilderFactory.setNamespaceAware(true)` phải được bật trước khi parse XML.

### Bài 7: Namespace URI

`urn:example:invoice` và `urn:example:invoice/` có được xem là cùng URI không?

**Đáp án:** Không. URI được so sánh chính xác; dấu gạch chéo cuối làm chuỗi định danh khác nhau.

### Bài 8: Thay mapping

Sau khi compile XPathExpression, ứng dụng đổi NamespaceContext trên XPath object. Expression đã compile có tự dùng mapping mới không?

**Đáp án:** Không nên kỳ vọng như vậy. Static context được dùng khi compile; tạo và compile expression mới với mapping mới.

## 17. Tài liệu đối chiếu

- [Java SE 25 API — NamespaceContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/namespace/NamespaceContext.html): hợp đồng ánh xạ prefix và namespace URI.
- [Java SE 25 API — XMLConstants](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/XMLConstants.html): namespace URI reserved cho `xml`, `xmlns` và giá trị namespace rỗng.
- [Java SE 25 API — XPath](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPath.html): cấu hình NamespaceContext, compile và evaluate XPath.
- [Java SE 25 API — XPathExpression](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathExpression.html): biểu thức XPath đã compile.
- [Java SE 25 API — DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html): bật namespace awareness khi parse DOM.
- [W3C — Namespaces in XML](https://www.w3.org/TR/xml-names/): namespace URI, prefix, default namespace và expanded name.

**Ghi nhớ:** XPath so khớp tên theo namespace URI và local name; prefix chỉ là bí danh. Dùng NamespaceContext để ánh xạ prefix trong XPath tới URI chính xác, kể cả khi XML dùng prefix khác hoặc default namespace. Bật namespace awareness khi parse DOM, tuân thủ hợp đồng getNamespaceURI/getPrefix/getPrefixes và tạo expression mới khi mapping thay đổi.
