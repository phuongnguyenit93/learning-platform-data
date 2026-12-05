# Kiểm tra XML an toàn bằng XPath và Schema

## 1. Mục tiêu của capstone

Một ứng dụng Java thường nhận XML từ file cấu hình, hệ thống tích hợp, message broker hoặc dịch vụ bên ngoài. Trước khi sử dụng dữ liệu, ứng dụng cần xác định tài liệu có đúng cấu trúc, đúng kiểu dữ liệu và thỏa các quy tắc nghiệp vụ cần thiết hay không. XPath giúp truy vấn node trong XML; XML Schema (XSD) mô tả cấu trúc và ràng buộc dữ liệu.

Hai API này không tự làm cho XML an toàn. Parser vẫn có thể bị khai thác qua external entity, DTD, XInclude, entity expansion hoặc truy cập tài nguyên ngoài ý muốn. XPath có thể bị injection nếu ghép chuỗi đầu vào trực tiếp vào biểu thức. Schema cũng có thể kéo tài nguyên bên ngoài nếu ứng dụng cho phép import/include không kiểm soát.

Capstone xây dựng một pipeline có thể áp dụng trong Java hiện đại:

1. Nạp XSD tin cậy từ ứng dụng hoặc kho schema đã được kiểm duyệt.
2. Biên dịch schema với quyền truy cập tài nguyên ngoài bị giới hạn.
3. Tạo parser namespace-aware và bật các cấu hình chống XML external entity.
4. Parse và validate XML theo schema đã chọn.
5. Chỉ sau khi hợp lệ mới chạy XPath.
6. Dùng namespace context và XPath variables để truy vấn an toàn.
7. Xử lý lỗi, giới hạn kích thước đầu vào và kiểm thử các tình huống tấn công.

API JAXP cho Schema và XPath có từ Java 5 và vẫn là nền tảng chuẩn trong JDK hiện đại. Các thuộc tính chặn external access trong ví dụ cần JDK 7 trở lên; module system áp dụng từ JDK 9. Những tính năng phụ thuộc XML provider được đánh dấu riêng.

## 2. Vai trò của parser, Schema và XPath

Ba thành phần xử lý các lớp vấn đề khác nhau:

| Thành phần | Trách nhiệm | Không thay thế được |
| --- | --- | --- |
| XML parser | Đọc byte/character và tạo cấu trúc XML | Không tự quyết định dữ liệu có đúng nghiệp vụ |
| XML Schema | Kiểm tra element, attribute, namespace, kiểu và constraint | Không xác thực quyền truy cập hoặc mọi quy tắc nghiệp vụ |
| XPath | Chọn node hoặc giá trị từ XML đã parse | Không phải cơ chế validate hoặc sanitizer |

Parser quyết định XML được diễn giải như thế nào. Schema xác nhận tài liệu phù hợp hợp đồng cấu trúc. XPath tìm phần dữ liệu ứng dụng cần dùng. Thứ tự hợp lý là cấu hình parser an toàn, validate theo schema tin cậy, sau đó mới truy vấn.

Không dùng XPath để thay cho validation. Một truy vấn trả về node không chứng minh toàn bộ tài liệu hợp lệ. Tương tự, tài liệu hợp lệ theo XSD vẫn có thể chứa giá trị không được phép theo chính sách nghiệp vụ, chẳng hạn mã khách hàng không tồn tại hoặc tổng tiền vượt hạn mức.

## 3. Các rủi ro khi xử lý XML không tin cậy

XML có nhiều tính năng tham chiếu và mở rộng. Nếu parser được phép truy cập tài nguyên ngoài hoặc mở rộng entity không giới hạn, dữ liệu đầu vào có thể gây ra:

- XXE (XML External Entity): parser đọc file cục bộ hoặc truy cập URI bên ngoài theo khai báo entity.
- SSRF: parser bị lợi dụng để tạo request đến địa chỉ nội bộ hoặc dịch vụ metadata.
- Entity expansion: nội dung entity lồng nhau làm tăng CPU và bộ nhớ, ví dụ Billion Laughs.
- XInclude: parser nạp nội dung ngoài vào tài liệu.
- Schema resolution không kiểm soát: import/include schema từ file hoặc network không tin cậy.
- Resource exhaustion: XML quá lớn, quá sâu hoặc có quá nhiều node/attribute.
- XPath injection: đầu vào làm thay đổi ý nghĩa biểu thức XPath.

Không giả định XML đến từ đối tác đã được tin cậy hoàn toàn. Một message hợp lệ ở tầng transport vẫn có thể chứa XML độc hại. Mọi nguồn XML ngoài ranh giới tin cậy đều cần parser policy và giới hạn tài nguyên.

## 4. JAXP API còn áp dụng trong Java hiện đại

Các API chuẩn thường dùng:

- `DocumentBuilderFactory` và `DocumentBuilder`: cấu hình parser DOM và tạo cây node.
- `SchemaFactory` và `Schema`: biên dịch, giữ schema đã kiểm duyệt.
- `Validator`: validate một Source theo Schema.
- `XPathFactory`, `XPath` và `XPathExpression`: biên dịch và đánh giá XPath.
- `NamespaceContext`: ánh xạ prefix trong biểu thức XPath sang namespace URI.
- `XPathVariableResolver`: cung cấp giá trị biến cho biểu thức XPath.
- `XMLConstants`: chứa URI và thuộc tính chuẩn liên quan XML/JAXP.

Các package như `javax.xml.parsers`, `javax.xml.validation` và `javax.xml.xpath` là API Java SE. Từ JDK 9, chúng thuộc module `java.xml`. Không cần dùng lớp nội bộ của JDK hoặc parser API cũ không còn được khuyến nghị để thực hiện pipeline này.

## 5. Chọn schema tin cậy từ cấu hình ứng dụng

Ứng dụng nên quyết định schema cần dùng dựa trên loại message hoặc phiên bản hợp đồng đã được xác thực ở tầng ứng dụng. Không để XML không tin cậy tự chọn file schema tùy ý qua `xsi:schemaLocation`.

Ví dụ, một endpoint nhận order chỉ sử dụng schema đã đóng gói trong artifact ứng dụng:

~~~text
schemas/
  order-v1.xsd
  order-v2.xsd
~~~

Schema có thể được quản lý cùng source code hoặc artifact versioned, được review và phát hành theo quy trình. Nếu đối tác cần schema riêng, ánh xạ đối tác sang một schema ID trong allowlist; không nối chuỗi tên file hoặc URL do request gửi lên để mở tài nguyên tùy ý.

Khi schema thay đổi, cần version hợp đồng, kiểm thử tương thích và rollout có kiểm soát. Không tự động tải schema mới từ URL được khai báo trong XML nhận vào.

## 6. Ví dụ hợp đồng XML và XSD

Giả sử hệ thống nhận danh sách order. Tài liệu XML dùng namespace mặc định:

~~~xml
<orders xmlns="urn:example:orders">
  <order id="A-100">
    <status>PAID</status>
    <total>125.50</total>
  </order>
  <order id="A-101">
    <status>PENDING</status>
    <total>80.00</total>
  </order>
</orders>
~~~

Schema XSD 1.0 tương ứng:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders"
           xmlns:o="urn:example:orders"
           elementFormDefault="qualified">
  <xs:element name="orders">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="order" minOccurs="0" maxOccurs="unbounded">
          <xs:complexType>
            <xs:sequence>
              <xs:element name="status" type="xs:string"/>
              <xs:element name="total" type="xs:decimal"/>
            </xs:sequence>
            <xs:attribute name="id" type="xs:string" use="required"/>
          </xs:complexType>
        </xs:element>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

Schema yêu cầu root orders thuộc namespace đã định nghĩa, mỗi order có status và total theo thứ tự, cùng attribute id bắt buộc. Kiểu decimal cho phép parser/schema validator kiểm tra định dạng số; quy tắc như total phải lớn hơn zero hoặc order ID phải tồn tại vẫn thuộc validation nghiệp vụ.

Ví dụ không đưa schemaLocation vào XML. Ứng dụng chọn XSD đã tin cậy từ cấu hình riêng.

## 7. Biên dịch SchemaFactory với external access bị chặn

`SchemaFactory` tạo đối tượng `Schema` từ XSD. Schema nên được biên dịch từ nguồn tin cậy và tái sử dụng sau khi tạo thành công.

Ví dụ dưới đây dùng thuộc tính external access của JAXP, có từ JDK 7:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

public static Schema loadTrustedSchema(InputStream xsd)
        throws Exception {

    SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI);

    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);

    factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    StreamSource source = new StreamSource(xsd);
    return factory.newSchema(source);
}
~~~

Chuỗi rỗng có nghĩa không cho phép truy cập giao thức external tương ứng. Nếu provider không nhận diện hoặc không hỗ trợ thuộc tính bắt buộc, khởi tạo schema phải thất bại theo policy; không bắt exception rồi tiếp tục với cấu hình yếu hơn.

`XMLConstants.FEATURE_SECURE_PROCESSING` là biện pháp bổ sung, không thay thế việc chặn external DTD/schema. JAXP provider có thể khác nhau; kiểm tra cấu hình trên đúng JDK và provider triển khai.

## 8. Giới hạn schema import và include

XSD có thể dùng `xs:include` hoặc `xs:import` để tham chiếu schema khác. Khi chặn external schema bằng thuộc tính rỗng, những tham chiếu ngoài không nằm trong tài nguyên cho phép sẽ bị từ chối.

Nếu hệ thống cần schema modular, dùng `LSResourceResolver` để ánh xạ namespace/system ID đã biết sang tài nguyên local được kiểm duyệt. Resolver phải:

- Chỉ chấp nhận namespace hoặc system ID nằm trong allowlist.
- Đọc tài nguyên từ classpath hoặc kho schema nội bộ đã xác thực.
- Từ chối mọi URI không được khai báo.
- Không mở URL do tài liệu XML hoặc request cung cấp.
- Giữ external access restriction để provider không fallback ra network/file.

Không trả quyền truy cập rộng cho resolver chỉ để làm một import lỗi chạy được. Ghi log schema ID đã chọn và phiên bản hợp đồng, không log toàn bộ nội dung nhạy cảm.

## 9. Cấu hình DOM parser an toàn

XPath chuẩn của JAXP thường đánh giá trên DOM. Trước khi parse, cấu hình factory để parser nhận biết namespace, không xử lý XInclude và giới hạn truy cập external:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.validation.Schema;

public static DocumentBuilderFactory secureFactory(Schema schema)
        throws Exception {

    DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

    factory.setNamespaceAware(true);
    factory.setXIncludeAware(false);
    factory.setExpandEntityReferences(false);
    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
    factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true);

    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    factory.setSchema(schema);
    factory.setValidating(false);

    return factory;
}
~~~

Thuộc tính `ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` trong ví dụ cần JDK 7+. `setSchema` dùng schema đã biên dịch để validate theo XSD; `setValidating(false)` không tắt schema validation này, vì schema được gắn qua `setSchema` chứ không phải chế độ DTD validation cũ.

`setExpandEntityReferences(false)` không phải biện pháp chống XXE đầy đủ. Cấu hình external access và xử lý DOCTYPE phải được thực hiện riêng. Không bỏ qua lỗi khi provider không hỗ trợ một thiết lập bảo mật bắt buộc.

## 10. Từ chối DOCTYPE khi ứng dụng không cần DTD

Nếu hợp đồng không sử dụng DTD, chính sách an toàn thường là từ chối DOCTYPE hoàn toàn. Feature Xerces dưới đây đã được đặt trong hàm `secureFactory` ở phần trước:

~~~java
factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl",
    true);
~~~

Feature này là cấu hình phụ thuộc Xerces/provider, không phải hằng số portable được mọi XML parser bắt buộc hỗ trợ. Vì `secureFactory` dùng nó như một điều kiện bắt buộc, parser provider không hỗ trợ sẽ làm khởi tạo thất bại. Nếu chọn chính sách phải từ chối mọi DOCTYPE, hãy xác minh provider hỗ trợ feature này trong môi trường mục tiêu; nếu không, chọn provider có khả năng đáp ứng hoặc cấu hình biện pháp tương đương đã được kiểm thử.

Không thay feature trên bằng cách chỉ tắt external general entities rồi cho rằng mọi DTD đã bị loại bỏ. Internal entity declaration vẫn là một phần của DTD. Secure processing và các giới hạn entity là lớp bảo vệ bổ sung, không thay cho chính sách từ chối DTD nếu ứng dụng không cần nó.

## 11. Parse và validate trong cùng pipeline

Khi đã có Schema tin cậy, gắn nó vào DocumentBuilderFactory để parser tạo DOM và thực hiện XSD validation trong quá trình parse:

~~~java
import java.io.InputStream;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.ErrorHandler;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;
import javax.xml.validation.Schema;

public static Document parseValidated(
        InputStream xml, Schema schema) throws Exception {

    DocumentBuilderFactory factory = secureFactory(schema);
    DocumentBuilder builder = factory.newDocumentBuilder();

    builder.setErrorHandler(new ErrorHandler() {
        public void warning(SAXParseException e)
                throws SAXException {
            // Policy này không coi warning là validation failure.
        }

        public void error(SAXParseException e)
                throws SAXException {
            throw e;
        }

        public void fatalError(SAXParseException e)
                throws SAXException {
            throw e;
        }
    });

    return builder.parse(xml);
}
~~~

Ví dụ không coi warning là validation failure, còn validation error và fatal error làm parse thất bại. Ứng dụng có thể ghi nhận warning bằng log đã lọc hoặc chọn policy nghiêm ngặt hơn, nhưng phải nhất quán và không được tiếp tục xử lý tài liệu khi validation thất bại.

InputStream cần được quản lý bởi caller và đóng trong finally. Giới hạn byte đầu vào trước khi parse; không đọc XML kích thước tùy ý vào bộ nhớ chỉ vì parser có thể xử lý nó.

## 12. Đặt giới hạn cho dữ liệu đầu vào

Parser an toàn vẫn cần giới hạn tài nguyên ở tầng ứng dụng. Các giới hạn quan trọng gồm:

- Kích thước byte tối đa của một message hoặc file.
- Thời gian tối đa dành cho nhận và parse dữ liệu.
- Độ sâu element tối đa theo hợp đồng.
- Số node, attribute và text size hợp lý.
- Số lượng order/record trong một tài liệu.
- Kích thước tối đa của schema và số lượng schema import được phép.
- Giới hạn concurrency khi parse tài liệu lớn.

Có thể áp dụng giới hạn byte ngay tại HTTP request, message consumer hoặc file ingestion trước khi chuyển InputStream cho JAXP. Một số JDK/provider có thêm JAXP processing-limit properties như giới hạn entity expansion, element depth hoặc attribute count; tên, mặc định và khả năng hỗ trợ phụ thuộc runtime. Xem tài liệu của JDK/provider đang triển khai và coi đây là lớp phòng thủ bổ sung.

## 13. Dùng byte stream để parser nhận biết encoding

Khi nhận XML, ưu tiên truyền byte stream cho parser thay vì tự giải mã bằng charset mặc định rồi tạo String. XML có thể khai báo encoding trong prolog; parser cần đọc byte/BOM và declaration theo quy tắc XML.

Tránh mẫu:

~~~java
String xml = new String(bytes);
Document document = builder.parse(
        new InputSource(new StringReader(xml)));
~~~

Constructor String không chỉ định charset sử dụng default charset của runtime. Điều đó có thể làm nội dung bị biến đổi trước khi parser đọc XML declaration.

Thay vào đó, giữ dữ liệu dạng byte và truyền InputStream đã được giới hạn kích thước cho parser. Nếu ứng dụng bắt buộc nhận String từ một tầng khác, encoding phải được xác định và kiểm tra ở tầng chuyển đổi trước đó.

## 14. Namespace là một phần của tên XML

Tên element trong XML có namespace không chỉ là local name. Hai element cùng local name nhưng khác namespace URI là hai tên khác nhau. XPath phải dùng prefix để tham chiếu namespace; prefix trong XPath không bắt buộc trùng prefix trong tài liệu.

Trong XML mẫu, root có namespace mặc định urn:example:orders. XPath không thể viết /orders/order rồi mong tìm được element đó như element không namespace. Cần ánh xạ prefix do biểu thức XPath sử dụng sang URI.

Dùng NamespaceContext thay vì phụ thuộc prefix tình cờ do bên gửi chọn. Việc đổi prefix trong XML nhưng giữ nguyên namespace URI không nên làm hỏng truy vấn của ứng dụng.

## 15. Cấu hình NamespaceContext cho XPath

Ví dụ ánh xạ prefix o sang namespace của order:

~~~java
import java.util.Collections;
import java.util.Iterator;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;

public final class OrderNamespaces implements NamespaceContext {
    public String getNamespaceURI(String prefix) {
        if (prefix == null) {
            throw new IllegalArgumentException("prefix is null");
        }

        if ("o".equals(prefix)) {
            return "urn:example:orders";
        }

        if (XMLConstants.XML_NS_PREFIX.equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }

        return XMLConstants.NULL_NS_URI;
    }

    public String getPrefix(String namespaceURI) {
        if ("urn:example:orders".equals(namespaceURI)) {
            return "o";
        }

        if (XMLConstants.XML_NS_URI.equals(namespaceURI)) {
            return XMLConstants.XML_NS_PREFIX;
        }

        return null;
    }

    public Iterator getPrefixes(String namespaceURI) {
        String prefix = getPrefix(namespaceURI);

        if (prefix == null) {
            return Collections.EMPTY_LIST.iterator();
        }

        return Collections.singletonList(prefix).iterator();
    }
}
~~~

Ví dụ dùng cú pháp Java 5, vì NamespaceContext có từ JAXP 1.5. Với XML có nhiều namespace, mở rộng mapping theo URI và prefix của ứng dụng. Không lấy namespace URI từ dữ liệu đầu vào rồi tự động tin cậy nó như một danh tính nghiệp vụ.

## 16. Truy vấn XPath bằng biểu thức cố định

Sau khi document đã parse và validate, tạo XPath và compile biểu thức:

~~~java
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(new OrderNamespaces());

XPathExpression statusExpression = xpath.compile(
        "/o:orders/o:order[@id='A-100']/o:status/text()");

String status = (String) statusExpression.evaluate(
        document, XPathConstants.STRING);
~~~

Biểu thức dùng prefix o đã được NamespaceContext ánh xạ. Đường dẫn tuyệt đối thể hiện rõ cấu trúc mong muốn và thường dễ kiểm soát hơn truy vấn rộng bắt đầu từ mọi node.

Đối với dữ liệu có thể thay đổi theo request, không nối dữ liệu vào chuỗi XPath. Dùng XPath variable resolver để truyền giá trị riêng, như phần tiếp theo.

## 17. Ngăn XPath injection bằng biến

Không tạo biểu thức kiểu:

~~~java
String expression =
        "/o:orders/o:order[@id='" + userSuppliedId + "']";
XPathExpression compiled = xpath.compile(expression);
~~~

Nếu đầu vào chứa dấu nháy hoặc cú pháp XPath, biểu thức có thể bị thay đổi. Thay vào đó, giữ biểu thức cố định và dùng biến:

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import javax.xml.xpath.XPathVariableResolver;

final String requestedId = userSuppliedId;

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(new OrderNamespaces());
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if (name.getNamespaceURI().length() == 0
                && "id".equals(name.getLocalPart())) {
            return requestedId;
        }

        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/o:orders/o:order[@id=$id]/o:status/text()");

String status = (String) expression.evaluate(
        document, XPathConstants.STRING);
~~~

Dữ liệu requestedId được truyền như giá trị biến, không trở thành một phần cú pháp XPath. Resolver chỉ cung cấp biến được cho phép; không trả dữ liệu tùy ý từ request cho mọi QName. Nếu biến không tồn tại hoặc không hợp lệ, coi đó là lỗi truy vấn và không fallback sang biểu thức nối chuỗi.

## 18. Chọn kiểu kết quả XPath phù hợp

JAXP cung cấp các kiểu kết quả chuẩn:

| Hằng số | Kiểu Java trả về | Trường hợp sử dụng |
| --- | --- | --- |
| `XPathConstants.STRING` | String | Lấy text hoặc string value |
| `XPathConstants.NUMBER` | Double | Tính toán số trong XPath 1.0 |
| `XPathConstants.BOOLEAN` | Boolean | Kiểm tra điều kiện tồn tại |
| `XPathConstants.NODE` | Node | Lấy một node |
| `XPathConstants.NODESET` | NodeList | Lấy nhiều node |

Ví dụ lấy danh sách order:

~~~java
import org.w3c.dom.NodeList;

NodeList orders = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);

for (int i = 0; i < orders.getLength(); i++) {
    System.out.println(orders.item(i).getNodeName());
}
~~~

Kiểu trả về phải khớp với XPathConstants đã chọn. Nếu cast sai, ứng dụng có thể nhận ClassCastException. Kiểm tra node có tồn tại và xử lý trường hợp rỗng trước khi đọc attribute hoặc text.

## 19. XPath 1.0 và giới hạn của API chuẩn

JAXP XPath API chuẩn trong Java SE mô tả XPath 1.0. Nó đủ cho việc chọn node, kiểm tra predicate, đọc string/number/boolean và nhiều truy vấn XML ứng dụng phổ biến.

Nếu cần XPath 2.0 hoặc 3.1, schema-aware query hoặc function mở rộng, cần một engine bên ngoài tương thích yêu cầu. Đó là lựa chọn provider/thư viện riêng, không phải khả năng mặc định mà mọi JDK phải cung cấp.

Không import lớp nội bộ như `com.sun.org.apache.xpath.internal.*` hoặc phụ thuộc vào implementation class của JDK. Lớp nội bộ không phải API Java SE ổn định và có thể bị module encapsulation chặn. Giữ code trên `javax.xml.xpath` nếu yêu cầu chỉ là XPath 1.0 portable.

## 20. Schema validation không thay thế business validation

XSD có thể xác định:

- Element bắt buộc và thứ tự element.
- Attribute bắt buộc hoặc optional.
- Kiểu dữ liệu như string, decimal, date và boolean.
- Min/max occurrence.
- Enumeration, pattern, length và numeric facets.
- Namespace và cấu trúc lồng nhau.

Nhưng schema không tự kiểm tra mọi quy tắc nghiệp vụ. Ví dụ status có thể hợp lệ về kiểu string nhưng không được phép chuyển từ CANCELLED sang PAID; customerId có thể đúng pattern nhưng không tồn tại trong database.

Sau khi XML hợp lệ, chuyển dữ liệu sang model ứng dụng và kiểm tra domain rule bằng service layer. Không dùng XSD làm authorization policy hoặc bằng chứng người gửi được phép thực hiện hành động.

## 21. Dùng Validator khi cần validate một Source đã có

Ngoài việc gắn Schema vào DocumentBuilderFactory, có thể dùng `Validator` để kiểm tra một DOM đã được parse an toàn:

~~~java
import javax.xml.XMLConstants;
import javax.xml.transform.dom.DOMSource;
import javax.xml.validation.Validator;

Validator validator = schema.newValidator();
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

validator.validate(new DOMSource(document));
~~~

Các thuộc tính external access trong ví dụ cần JDK 7+. Đây là bước validation tách biệt. Nếu document đã được parse bằng parser có schema gắn sẵn thì không cần validate lần hai trừ khi kiến trúc có lý do rõ ràng. Nếu dùng Validator độc lập, vẫn phải đảm bảo parser tạo DOM đã được harden; validation sau parse không thể undo một truy cập external entity đã xảy ra trước đó.

Tạo Validator riêng cho mỗi lần xử lý hoặc thread. Không chia sẻ cùng một Validator mutable giữa nhiều request đồng thời.

## 22. Xử lý lỗi parse và validation

Các lỗi thường xuất hiện dưới dạng `SAXParseException`, `SAXException`, `ParserConfigurationException`, `IOException` hoặc exception khi provider không hỗ trợ feature/property.

Khi báo lỗi cho caller:

- Phân biệt malformed XML, schema validation failure và cấu hình parser không an toàn.
- Ghi line/column và mã lỗi nếu cần điều tra.
- Không trả raw stack trace hoặc toàn bộ XML cho client bên ngoài.
- Không log password, token hoặc nội dung XML có dữ liệu cá nhân.
- Không tiếp tục XPath nếu parse/validation chưa thành công.
- Không fallback sang parser không harden khi secure setting bị từ chối.

Lỗi cấu hình bảo mật là lỗi khởi động hoặc lỗi xử lý có thể quan sát được. Fail closed giúp tránh một deployment âm thầm giảm mức bảo vệ.

## 23. Khi nào DOM không phù hợp?

DOM tải toàn bộ XML thành cây object trong bộ nhớ. Cách này thuận tiện cho XPath nhưng có overhead lớn hơn kích thước byte đầu vào; mỗi element, attribute, text node và reference đều tạo cấu trúc runtime.

Với XML rất lớn hoặc stream liên tục, cân nhắc SAX hoặc StAX để xử lý tuần tự. Nếu cần XSD validation trong pipeline SAX, có thể dùng `Schema.newValidatorHandler()` và nối với SAX event pipeline. Khi đó không cần dựng toàn bộ DOM chỉ để kiểm tra schema.

XPath chuẩn JAXP thường cần cây node để truy vấn. Nếu ứng dụng cần truy vấn streaming, hãy thiết kế xử lý theo event hoặc chọn thư viện streaming phù hợp; không tạo DOM lớn chỉ vì XPath thuận tiện.

## 24. Quản lý vòng đời và thread safety

Các object JAXP không có cùng hợp đồng concurrency:

- `Schema` được thiết kế để tái sử dụng và an toàn cho nhiều thread theo hợp đồng JAXP.
- `SchemaFactory` và `Validator` không nên được chia sẻ đồng thời.
- `DocumentBuilderFactory` và `DocumentBuilder` không thread-safe.
- `XPath` không thread-safe và không reentrant.
- `XPathExpression` nên được giữ trong phạm vi một request/thread trừ khi provider công bố bảo đảm khác.

Một cách đơn giản là compile Schema một lần khi khởi động, sau đó tạo parser/validator/XPath object riêng theo lần xử lý hoặc theo thread confinement. Cache expression chỉ khi có cơ chế tạo instance an toàn cho từng thread và cache có giới hạn.

Không giữ DOM document lâu hơn cần thiết nếu nó chứa dữ liệu nhạy cảm hoặc chiếm nhiều heap. Sau khi chuyển sang model nghiệp vụ, bỏ reference đến DOM khi có thể.

## 25. Schema resolver và tài nguyên nội bộ

Một schema có thể import namespace khác. Nếu cần modular schema, xây dựng catalog mapping rõ ràng từ namespace/system ID sang tài nguyên đóng gói.

Ví dụ chính sách:

| Tài nguyên | Xử lý |
| --- | --- |
| Schema chính đã cấu hình | Cho phép đọc từ classpath tin cậy |
| Import namespace nằm trong catalog | Resolver trả về đúng tài nguyên local |
| URL HTTP/HTTPS bất kỳ | Từ chối |
| File path do request cung cấp | Từ chối |
| SchemaLocation trong XML không được tin cậy | Bỏ qua, dùng schema ứng dụng chọn |

Resolver không nên mở kết nối mạng trong callback. Nếu phải hỗ trợ schema bên ngoài, tải và kiểm duyệt trước qua quy trình riêng, xác minh nguồn và version, rồi đưa vào kho local tin cậy.

## 26. Kiểm thử bảo mật và tính đúng đắn

Một test suite cần kiểm tra cả dữ liệu hợp lệ và payload độc hại:

1. XML hợp lệ theo XSD được chấp nhận.
2. Thiếu element bắt buộc bị từ chối.
3. Sai kiểu decimal/date bị từ chối.
4. Namespace URI sai không được coi là cùng schema.
5. XML malformed bị từ chối.
6. DOCTYPE bị từ chối theo policy nếu provider-specific feature được bật.
7. External general entity không được đọc file local.
8. External DTD không được tạo request network.
9. XInclude không được nạp tài nguyên ngoài.
10. Entity expansion không làm parser tiêu thụ tài nguyên vô hạn.
11. Schema import không nằm trong allowlist bị từ chối.
12. XML quá lớn hoặc quá sâu bị giới hạn.
13. XPath input chứa quote hoặc cú pháp đặc biệt không làm thay đổi biểu thức.
14. XPath namespace prefix thay đổi nhưng namespace URI giữ nguyên vẫn truy vấn đúng.
15. XPath không tìm thấy node trả kết quả rỗng theo policy.
16. Provider thiếu security property bắt buộc làm test/deployment thất bại rõ ràng.
17. Validation error không cho phép application xử lý một phần document.
18. Dữ liệu XML nhạy cảm không xuất hiện trong log.

Với test XXE/SSRF, dùng file sentinel hoặc HTTP test endpoint do nhóm kiểm thử kiểm soát để xác nhận parser không truy cập. Không dùng endpoint nội bộ thật hoặc dữ liệu bí mật làm payload kiểm thử.

## 27. Tình huống capstone: nhận và xử lý Order XML

Một dịch vụ nhận order XML từ đối tác. Dịch vụ cần xác nhận cấu trúc theo schema đã đăng ký, tìm order theo ID và kiểm tra trạng thái trước khi tạo nghiệp vụ.

Pipeline đề xuất:

~~~mermaid
flowchart TD
    A[Receive bounded XML bytes] --> B[Select trusted schema by contract version]
    B --> C[Compile or reuse secure Schema]
    C --> D[Create hardened namespace-aware parser]
    D --> E[Parse and validate XSD]
    E --> F{XML valid?}
    F -->|No| X[Reject and record sanitized error]
    F -->|Yes| G[Create request-scoped XPath]
    G --> H[Resolve namespace and XPath variables]
    H --> I[Extract order fields]
    I --> J[Validate domain rules and authorization]
    J --> K[Execute business operation]
~~~

Ví dụ truy vấn trạng thái order phải dùng expression cố định và biến $id. Sau khi lấy được ID, trạng thái và tổng tiền, service layer tiếp tục kiểm tra order có thuộc đối tác đang xác thực, trạng thái có cho phép chuyển tiếp và tổng tiền có phù hợp chính sách.

Không để XPath trả về dữ liệu rồi trực tiếp thực hiện thanh toán mà bỏ qua authorization/domain validation. XML schema chỉ xác nhận hình dạng và kiểu dữ liệu.

## 28. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ bật secure processing | Vẫn thiếu policy external access rõ ràng | Chặn external DTD/schema và kiểm tra provider |
| Chỉ tắt expand entity references | Không đủ chống XXE | Hardening parser đầy đủ, từ chối DTD khi không cần |
| Tin `xsi:schemaLocation` từ request | Có thể tải schema ngoài ý muốn | Chọn schema từ allowlist ứng dụng |
| Nối input vào XPath | XPath injection | Dùng XPathVariableResolver |
| Bỏ namespace trong XPath | Không tìm thấy element hoặc chọn nhầm node | Dùng NamespaceContext |
| Nghĩ XSD kiểm tra nghiệp vụ | Chấp nhận dữ liệu sai domain | Kiểm tra domain sau validation |
| Bỏ qua lỗi parser feature | Parser chạy với cấu hình yếu | Fail closed |
| Dùng DOM cho file rất lớn | Tốn heap và GC | SAX/StAX hoặc streaming pipeline |
| Chia sẻ DocumentBuilder/XPath giữa thread | Race condition hoặc kết quả không xác định | Instance riêng hoặc thread confinement |
| Cho phép resolver truy cập URL bất kỳ | SSRF/schema poisoning | Resolver allowlist và external access rỗng |
| Log toàn bộ XML khi lỗi | Lộ dữ liệu nhạy cảm | Log mã lỗi, line/column và correlation ID |
| Dùng lớp XPath nội bộ của JDK | Phụ thuộc implementation | Dùng JAXP public API |

## 29. Mốc phiên bản và khả năng tương thích

Các mốc cần ghi nhận khi triển khai:

| API/tính năng | Mốc phiên bản | Ghi chú |
| --- | --- | --- |
| JAXP SchemaFactory/Validator | Java 5 | API chuẩn cho XML Schema validation |
| JAXP XPath API | Java 5 | XPath 1.0 trong API chuẩn |
| `XMLConstants.FEATURE_SECURE_PROCESSING` | Java 5 | Bật secure processing, vẫn cần external access policy |
| `ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` | JDK 7+ | Thuộc tính chuẩn chặn giao thức external |
| Module `java.xml` | JDK 9+ | Chứa API XML/JAXP trong module system |
| `disallow-doctype-decl` feature | Phụ thuộc Xerces/provider | Không phải feature portable của mọi parser |
| XSD 1.1 | Phụ thuộc provider | Không giả định JDK provider mặc định hỗ trợ |
| XPath 2.0/3.1 | Engine bên ngoài | Không thuộc JAXP XPath 1.0 chuẩn |

Trong named module từ JDK 9, module sử dụng JAXP có thể khai báo:

~~~java
module example.xmlapp {
    requires java.xml;
}
~~~

Nếu ứng dụng chạy trên classpath, không cần module descriptor chỉ để dùng JAXP. Khi chuyển JDK hoặc đổi XML provider, chạy lại security test để xác minh feature/property thật sự được hỗ trợ và có hiệu lực.

## 30. Bài tập thực hành và đáp án định hướng

**Bài tập:** Xây dựng một hàm nhận InputStream XML order và trả về order ID cùng status. Hàm phải validate bằng XSD tin cậy, parse an toàn và truy vấn bằng XPath. Không cho phép XML chọn schema từ URL và không nối ID vào biểu thức XPath.

**Yêu cầu:**

1. Biên dịch schema từ tài nguyên tin cậy.
2. Chặn external DTD và external schema.
3. Tắt XInclude.
4. Từ chối DOCTYPE nếu provider mục tiêu hỗ trợ feature tương ứng.
5. Giới hạn byte đầu vào trước khi parse.
6. Validate toàn bộ XML trước khi xử lý.
7. Dùng namespace prefix do ứng dụng định nghĩa.
8. Dùng XPath variable cho order ID.
9. Xử lý trường hợp không có order.
10. Kiểm tra domain rule và authorization sau XPath.
11. Không log raw XML.
12. Viết test cho XXE, XPath injection và schema mismatch.

**Đáp án định hướng:**

- SchemaFactory compile XSD tin cậy với secure processing và external access rỗng.
- DocumentBuilderFactory namespace-aware, XInclude disabled, external DTD/schema blocked và Schema đã chọn được gắn vào factory.
- Parser/provider không hỗ trợ thiết lập bảo mật bắt buộc thì từ chối khởi động hoặc từ chối xử lý.
- Parse byte stream có giới hạn; ErrorHandler làm validation error thất bại.
- XPath dùng NamespaceContext và expression cố định có biến $id.
- Không tìm thấy node là kết quả nghiệp vụ cần xử lý rõ, không được giả định luôn có node.
- Authorization và domain validation diễn ra sau khi dữ liệu đã hợp lệ theo XSD.

## 31. Checklist đưa pipeline vào production

Trước khi triển khai, xác nhận:

1. **Schema source:** XSD được chọn từ allowlist tin cậy?
2. **Schema version:** contract version được xác định rõ và tương thích đối tác?
3. **External access:** SchemaFactory và parser chặn external DTD/schema?
4. **DOCTYPE:** policy có từ chối DTD khi không cần?
5. **XInclude:** XInclude bị tắt?
6. **Provider:** feature/property bắt buộc được kiểm tra trên JDK/provider mục tiêu?
7. **Input limits:** byte size, depth, node count và timeout được giới hạn?
8. **Encoding:** parser nhận byte stream và xử lý XML declaration đúng?
9. **Namespace:** XPath dùng NamespaceContext theo URI ổn định?
10. **Injection:** input đi qua XPathVariableResolver, không nối vào expression?
11. **Validation:** XPath chỉ chạy sau khi parse và schema validation thành công?
12. **Business rules:** domain validation và authorization được thực hiện riêng?
13. **Thread safety:** builder, validator và XPath state không bị chia sẻ đồng thời?
14. **Memory:** DOM chỉ dùng khi kích thước tài liệu phù hợp?
15. **Resolver:** import/include chỉ lấy tài nguyên từ catalog?
16. **Errors:** lỗi có line/column và correlation ID nhưng không lộ XML?
17. **Tests:** có test XXE, SSRF, entity expansion, schema mismatch và XPath injection?
18. **Version:** JDK, XML provider, JAXP property và module dependency được ghi nhận?

Kiểm tra XML an toàn đòi hỏi phối hợp parser, schema và XPath theo đúng vai trò. Hãy dùng XSD tin cậy, chặn truy cập external, giới hạn tài nguyên, parse và validate trước khi truy vấn, đồng thời truyền dữ liệu XPath qua biến thay vì nối chuỗi. JAXP Schema và XPath vẫn là API chuẩn trong Java hiện đại; các thuộc tính bảo mật JDK 7+, module JDK 9+ và feature phụ thuộc provider phải được xác minh trên runtime thực tế. Sau validation, ứng dụng vẫn cần kiểm tra domain rule và authorization trước khi thực hiện nghiệp vụ.

