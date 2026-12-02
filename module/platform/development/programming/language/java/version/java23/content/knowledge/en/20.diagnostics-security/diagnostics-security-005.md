# JAXP và cấu hình XML chặt chẽ cho dữ liệu không đáng tin cậy

XML không tự động an toàn chỉ vì được phân tích bằng thư viện chuẩn Java. XML có thể khai báo external entity, external DTD, XInclude, schema import/include hoặc stylesheet bên ngoài. Nếu parser tự tải và xử lý các tham chiếu đó, dữ liệu đầu vào có thể khiến ứng dụng đọc file cục bộ, truy cập dịch vụ nội bộ, gửi request ra ngoài hoặc tiêu thụ CPU/bộ nhớ quá mức.

JAXP (Java API for XML Processing) cung cấp các factory và processor để cấu hình việc phân tích, xác thực và biến đổi XML. Khi nhận XML/XSD/XSL từ người dùng, dịch vụ mạng, message queue hoặc file không tin cậy, hãy chủ động bật `XMLConstants.FEATURE_SECURE_PROCESSING`, khóa quyền truy cập tài nguyên bên ngoài bằng các `ACCESS_EXTERNAL_*` property, tắt DTD/entity nếu nghiệp vụ không cần, và kiểm tra provider thực sự áp dụng cấu hình.

Bài viết dùng API chuẩn theo tài liệu Java SE 27. Các API JAXP trong `java.xml` là API ổn định; không cần preview flag hay thư viện parser bên ngoài để cấu hình bảo mật cơ bản.

## 1. Những rủi ro khi xử lý XML không tin cậy

Các cấu trúc XML hợp lệ có thể tạo ra hành vi nguy hiểm nếu parser được phép tự giải quyết tham chiếu bên ngoài:

| Rủi ro | Cấu trúc XML | Hậu quả có thể xảy ra |
| --- | --- | --- |
| XXE (XML External Entity) | External general entity trỏ đến `file:`, `http:` hoặc URI khác | Đọc file của tiến trình, truy cập mạng nội bộ, làm lộ dữ liệu trong nội dung parse |
| External parameter entity | Entity tham số bên ngoài trong DTD | Nạp DTD từ xa hoặc xâu chuỗi nhiều tham chiếu bên ngoài |
| External DTD | `DOCTYPE ... SYSTEM "..."` | Parser tải DTD từ file hoặc mạng trước/khi phân tích nội dung |
| Billion Laughs / entity expansion | Entity nội bộ lồng nhau, mỗi entity mở rộng thành nhiều entity khác | Tốn CPU/bộ nhớ, có thể gây từ chối dịch vụ |
| XInclude | Phần tử `xi:include` | Đọc và ghép tài nguyên bên ngoài vào XML infoset |
| External XML Schema | `schemaLocation`, `xs:include`, `xs:import` | Tải schema từ URI do tài liệu hoặc schema khác chỉ định |
| External XSLT | `xsl:include`, `xsl:import`, `document()` hoặc `xml-stylesheet` | Đọc stylesheet/tài liệu bên ngoài trong quá trình transform |

Ví dụ XXE tối giản:

```xml
<?xml version="1.0"?>
<!DOCTYPE account [
  <!ENTITY secret SYSTEM "file:///path/to/private.txt">
]>
<account>
  <owner>&secret;</owner>
</account>
```

Nếu parser giải quyết `secret`, nội dung file có thể được chèn vào cây DOM, văn bản SAX hoặc dữ liệu ứng dụng. Một kiểu payload khác trỏ đến URL nội bộ có thể khiến máy chủ thực hiện request thay cho người gửi. Không cần có code Java gọi `Files.readString()` hoặc `HttpClient` thì các truy cập này vẫn có thể xảy ra: chính XML processor có thể thực hiện chúng.

## 2. Các lớp bảo vệ của JAXP

Không có một cờ đơn lẻ phù hợp cho mọi API JAXP. Hãy kết hợp các lớp bảo vệ theo loại processor:

| Cơ chế | Mục đích | Phạm vi |
| --- | --- | --- |
| `XMLConstants.FEATURE_SECURE_PROCESSING` (FSP) | Yêu cầu processor áp dụng các giới hạn và biện pháp xử lý an toàn | DOM, SAX, Schema validation, XSLT, XPath; StAX không hỗ trợ FSP |
| `XMLConstants.ACCESS_EXTERNAL_DTD` | Giới hạn protocol được phép dùng cho external DTD và external entity | DOM, SAX, StAX, Schema, XSLT và các processor liên quan |
| `XMLConstants.ACCESS_EXTERNAL_SCHEMA` | Giới hạn external schema từ `schemaLocation`, `import`, `include` | DOM/validation và `SchemaFactory`/`Validator` |
| `XMLConstants.ACCESS_EXTERNAL_STYLESHEET` | Giới hạn stylesheet PI, XSLT import/include và `document()` | `TransformerFactory`/XSLT |
| SAX entity features | Tắt external general entity, external parameter entity và external DTD loading | SAX và DOM parser dựa trên SAX feature của provider |
| DTD support | Tắt hoặc từ chối toàn bộ DTD | JDK-specific property hoặc cấu hình riêng DOM/SAX/StAX |
| Resolver/catalog | Chỉ ánh xạ URI đã biết sang tài nguyên cục bộ được cho phép | SAX, DOM, StAX, Schema và XSLT |

### Bật FSP tường minh

FSP được biểu diễn bằng:

```java
XMLConstants.FEATURE_SECURE_PROCESSING
```

Trên JDK, FSP đã bật mặc định cho DOM, SAX, validation và transformation factory. Tuy nhiên, **FSP bật mặc định không đồng nghĩa external connection đã bị khóa**. JDK 27 giữ giá trị mặc định của external access properties là `all` nếu ứng dụng không thiết lập hạn chế. Hãy gọi `setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true)` trực tiếp trên factory để yêu cầu chính sách bảo mật tường minh, sau đó đặt các external access properties cần thiết.

StAX (`XMLInputFactory`) không hỗ trợ FSP. Với StAX, phải tắt DTD/external entities và đặt external access property trực tiếp.

### Khóa external access bằng chuỗi rỗng

Các property chuẩn:

```java
XMLConstants.ACCESS_EXTERNAL_DTD
XMLConstants.ACCESS_EXTERNAL_SCHEMA
XMLConstants.ACCESS_EXTERNAL_STYLESHEET
```

Giá trị là danh sách protocol phân tách bằng dấu phẩy. Các ví dụ:

| Giá trị | Ý nghĩa |
| --- | --- |
| `""` | Không cho phép protocol bên ngoài nào |
| `"file"` | Chỉ cho phép protocol `file` |
| `"file, jar:file"` | Chỉ cho phép file và JAR chứa file |
| `"http, https"` | Cho phép HTTP và HTTPS |
| `"all"` | Cho phép mọi protocol; không phù hợp với XML không tin cậy |

Với XML đầu vào không tin cậy, chính sách mặc định an toàn là chuỗi rỗng cho cả ba property. Nếu nghiệp vụ cần schema hoặc stylesheet, hãy đưa tài nguyên tin cậy vào kho cục bộ và dùng catalog/resolver allowlist thay vì mở rộng quyền truy cập cho mọi URI trong XML.

## 3. Cấu hình DOM an toàn

DOM dùng `DocumentBuilderFactory` để tạo `DocumentBuilder`. Trên JDK 27, `newDefaultNSInstance()` tạo provider mặc định tích hợp của JDK và bật namespace awareness. Ví dụ dưới đây khóa DTD hoàn toàn, tắt các loại external entity, tắt XInclude và chặn external DTD/schema.

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;

public final class SecureDom {
    private static final String DISALLOW_DOCTYPE =
            "http://apache.org/xml/features/disallow-doctype-decl";
    private static final String EXTERNAL_GENERAL_ENTITIES =
            "http://xml.org/sax/features/external-general-entities";
    private static final String EXTERNAL_PARAMETER_ENTITIES =
            "http://xml.org/sax/features/external-parameter-entities";
    private static final String LOAD_EXTERNAL_DTD =
            "http://apache.org/xml/features/nonvalidating/load-external-dtd";

    public static DocumentBuilder newBuilder()
            throws ParserConfigurationException {
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newDefaultNSInstance();

        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature(DISALLOW_DOCTYPE, true);
        factory.setFeature(EXTERNAL_GENERAL_ENTITIES, false);
        factory.setFeature(EXTERNAL_PARAMETER_ENTITIES, false);
        factory.setFeature(LOAD_EXTERNAL_DTD, false);

        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        return factory.newDocumentBuilder();
    }
}
```

Các cài đặt có ý nghĩa khác nhau:

- `DISALLOW_DOCTYPE=true` từ chối tài liệu có `DOCTYPE`, kể cả DTD nội bộ. Đây là lựa chọn chặt nhất nếu định dạng ứng dụng không cần DTD.
- `EXTERNAL_GENERAL_ENTITIES=false` ngăn resolve external general entities.
- `EXTERNAL_PARAMETER_ENTITIES=false` ngăn resolve external parameter entities trong DTD.
- `LOAD_EXTERNAL_DTD=false` ngăn parser tải external DTD.
- `ACCESS_EXTERNAL_DTD=""` chặn các protocol bên ngoài cho DTD và entity references.
- `ACCESS_EXTERNAL_SCHEMA=""` chặn schema được tham chiếu từ XML.
- `setXIncludeAware(false)` ngăn parser tự ghép tài nguyên XInclude.
- `setExpandEntityReferences(false)` ảnh hưởng cách biểu diễn entity reference trong DOM; nó chỉ là thiết lập bổ sung, không thay thế việc tắt DTD và external access.

Nếu ứng dụng cần DTD nội bộ đã được kiểm soát, không thể dùng `DISALLOW_DOCTYPE=true` vì nó từ chối cả DTD nội bộ. Trong trường hợp đó, bỏ tính năng disallow DOCTYPE nhưng vẫn tắt external general/parameter entities, external DTD loading và đặt `ACCESS_EXTERNAL_DTD=""`; đồng thời giữ FSP và giới hạn xử lý entity. Chỉ cho phép DTD nội bộ khi định dạng và nghiệp vụ thực sự yêu cầu.

### Phân tích XML từ `String` hoặc `InputStream`

Không truyền URL do người dùng cung cấp trực tiếp vào `DocumentBuilder.parse(String)`, vì overload đó coi chuỗi là URI để parser mở tài nguyên. Với XML đã nhận từ request body, dùng `InputStream`/`InputSource` do ứng dụng kiểm soát:

```java
import java.io.StringReader;
import javax.xml.parsers.DocumentBuilder;
import org.xml.sax.InputSource;
import org.w3c.dom.Document;

String xml = "<order><id>ORD-100</id></order>";
DocumentBuilder builder = SecureDom.newBuilder();
Document document = builder.parse(new InputSource(new StringReader(xml)));
```

## 4. Cấu hình SAX an toàn

SAX dùng `SAXParserFactory` và `SAXParser`/`XMLReader`. Cần cấu hình factory trước khi tạo parser, sau đó đặt external access property trên parser và resolver từ chối tham chiếu không được cho phép.

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.ParserConfigurationException;
import javax.xml.parsers.SAXParser;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.SAXException;
import org.xml.sax.XMLReader;

public final class SecureSax {
    private static final String DISALLOW_DOCTYPE =
            "http://apache.org/xml/features/disallow-doctype-decl";
    private static final String EXTERNAL_GENERAL_ENTITIES =
            "http://xml.org/sax/features/external-general-entities";
    private static final String EXTERNAL_PARAMETER_ENTITIES =
            "http://xml.org/sax/features/external-parameter-entities";
    private static final String LOAD_EXTERNAL_DTD =
            "http://apache.org/xml/features/nonvalidating/load-external-dtd";

    public static XMLReader newReader()
            throws ParserConfigurationException, SAXException {
        SAXParserFactory factory = SAXParserFactory.newDefaultNSInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature(DISALLOW_DOCTYPE, true);
        factory.setFeature(EXTERNAL_GENERAL_ENTITIES, false);
        factory.setFeature(EXTERNAL_PARAMETER_ENTITIES, false);
        factory.setFeature(LOAD_EXTERNAL_DTD, false);
        factory.setXIncludeAware(false);

        SAXParser parser = factory.newSAXParser();
        parser.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");

        XMLReader reader = parser.getXMLReader();
        reader.setEntityResolver((publicId, systemId) -> {
            throw new SAXException("External XML resource is not allowed");
        });
        return reader;
    }
}
```

`EntityResolver` ở đây là lớp phòng vệ bổ sung. Nó từ chối mọi external resolution nếu parser đi đến bước resolve. Không dùng resolver trả về `null` với ý định “từ chối”: trong SAX, `null` thường yêu cầu parser tiếp tục cơ chế resolve mặc định. Nếu cần cho phép một số DTD tin cậy, resolver phải ánh xạ chính xác URI trong allowlist sang resource cục bộ; mọi URI khác phải bị từ chối.

`SAXParser.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "")` đặt giới hạn external DTD trên parser được tạo. Nếu chỉ cấu hình một factory rồi tạo parser khác ở nơi khác, cấu hình của parser đó có thể khác; hãy đóng gói việc tạo parser trong một factory/helper duy nhất và kiểm tra mọi điểm khởi tạo.

## 5. Cấu hình StAX an toàn

StAX dùng `XMLInputFactory` để tạo `XMLStreamReader` hoặc `XMLEventReader`. StAX không hỗ trợ `FEATURE_SECURE_PROCESSING`; không gọi `setProperty` với URI FSP và không giả định FSP đã bảo vệ StAX vì các parser khác đang dùng FSP.

```java
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import java.io.Reader;

public final class SecureStax {
    public static XMLInputFactory newFactory() {
        XMLInputFactory factory = XMLInputFactory.newDefaultFactory();

        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException(
                    "External XML resource is not allowed: " + systemId);
        });

        return factory;
    }

    public static XMLStreamReader newReader(Reader input)
            throws XMLStreamException {
        return newFactory().createXMLStreamReader(input);
    }
}
```

Các property quan trọng:

- `SUPPORT_DTD=false`: yêu cầu StAX không xử lý DTD.
- `IS_SUPPORTING_EXTERNAL_ENTITIES=false`: tắt resolve external parsed entities.
- `ACCESS_EXTERNAL_DTD=""`: chặn protocol external DTD/entity ở tầng JAXP.
- `XMLResolver`: từ chối tham chiếu ngoài nếu processor yêu cầu resolver.

Tài liệu Java SE yêu cầu các StAX implementation hỗ trợ `SUPPORT_DTD`, `IS_SUPPORTING_EXTERNAL_ENTITIES` và `ACCESS_EXTERNAL_DTD` theo hợp đồng JAXP tương ứng. Tuy nhiên, property không được hỗ trợ hoặc không nhận giá trị yêu cầu sẽ gây `IllegalArgumentException`. Không bắt exception đó rồi tiếp tục parse bằng cấu hình yếu hơn.

## 6. Cấu hình XML Schema và Validator

External schema có thể được nạp từ `xsi:schemaLocation`, `xs:include` hoặc `xs:import`. Nếu ứng dụng chỉ dùng schema đã đóng gói cùng ứng dụng, hãy chặn mọi external DTD/schema trong cả giai đoạn compile schema lẫn validation instance document.

```java
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import org.xml.sax.SAXException;
import java.io.StringReader;

public final class SecureSchema {
    public static SchemaFactory newFactory() throws SAXException {
        SchemaFactory factory = SchemaFactory.newDefaultInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        return factory;
    }

    public static Schema compileTrustedSchema(String trustedXsd)
            throws SAXException {
        return newFactory().newSchema(
                new StreamSource(new StringReader(trustedXsd)));
    }

    public static Validator newValidator(Schema schema)
            throws SAXException {
        Validator validator = schema.newValidator();
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        return validator;
    }
}
```

Thiết lập trên `SchemaFactory` bảo vệ lúc đọc XSD, bao gồm các import/include. Thiết lập trên `Validator` bảo vệ lúc kiểm tra XML instance, nơi tài liệu có thể khai báo schema location. Nếu dùng `LSResourceResolver`, hãy giới hạn resolver theo danh sách schema tin cậy. Một resolver trả về `LSInput` khác `null` có thể tự cung cấp nội dung và bỏ qua external access restriction; resolver phải thực hiện allowlist riêng.

Nếu cần dùng schema cục bộ, không mở `ACCESS_EXTERNAL_SCHEMA` thành `"file"` cho mọi file trên máy. Dùng catalog hoặc resolver chỉ ánh xạ URI đã biết đến resource được đóng gói; việc cho phép protocol `file` rộng có thể biến một URI do người dùng điều khiển thành đường dẫn file tùy ý.

## 7. Cấu hình XSLT và TransformerFactory

Stylesheet XSLT có thể tải tài nguyên qua `xsl:include`, `xsl:import`, processing instruction `xml-stylesheet` hoặc hàm `document()`. `TransformerFactory` là composite processor và có thể tạo parser nội bộ để đọc XML/XSL. Bật FSP trên factory và chặn cả external DTD lẫn stylesheet:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerConfigurationException;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.TransformerException;
import javax.xml.transform.Transformer;

public final class SecureXslt {
    public static TransformerFactory newFactory() {
        TransformerFactory factory = TransformerFactory.newDefaultInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
        factory.setURIResolver((href, base) -> {
            throw new TransformerException(
                    "External stylesheet/document is not allowed: " + href);
        });
        return factory;
    }
}
```

Nếu dùng stylesheet tin cậy, có thể cấu hình resolver allowlist để ánh xạ import/include sang resource cục bộ. Không trả về `null` nếu mục đích là từ chối; `null` yêu cầu transformer thử cơ chế resolution mặc định. Giữ `ACCESS_EXTERNAL_STYLESHEET=""` để ngăn provider tự mở protocol ngoài danh sách cho phép.

Không bật `jdk.xml.enableExtensionFunctions=true` cho stylesheet không tin cậy. Extension function có thể gọi code Java hoặc code bên thứ ba; nếu thật sự cần, chỉ cho phép stylesheet tin cậy và đánh giá riêng các hàm được cung cấp.

## 8. Bảng cấu hình theo API

Không áp dụng một mẫu `setFeature` giống nhau cho mọi factory. Hãy cấu hình đúng API đang dùng:

| API | FSP | External DTD/entity | External schema | External stylesheet |
| --- | --- | --- | --- | --- |
| DOM `DocumentBuilderFactory` | `setFeature(FSP, true)` | `ACCESS_EXTERNAL_DTD=""`; tắt DOCTYPE/general/parameter/external DTD | `ACCESS_EXTERNAL_SCHEMA=""` | Không áp dụng trực tiếp |
| SAX `SAXParserFactory`/`SAXParser` | `setFeature(FSP, true)` | Tắt DOCTYPE/general/parameter/external DTD; parser property `ACCESS_EXTERNAL_DTD=""` | Khi validation qua schema, cấu hình `SchemaFactory`/`Validator` | Không áp dụng trực tiếp |
| StAX `XMLInputFactory` | Không hỗ trợ FSP | `SUPPORT_DTD=false`, `IS_SUPPORTING_EXTERNAL_ENTITIES=false`, `ACCESS_EXTERNAL_DTD=""` | Không có property schema riêng trong XMLInputFactory | Không áp dụng trực tiếp |
| `SchemaFactory`/`Validator` | `setFeature(FSP, true)` trên factory | `ACCESS_EXTERNAL_DTD=""` | `ACCESS_EXTERNAL_SCHEMA=""` | Không áp dụng trực tiếp |
| `TransformerFactory` | `setFeature(FSP, true)` | `ACCESS_EXTERNAL_DTD=""` | Không áp dụng trực tiếp | `ACCESS_EXTERNAL_STYLESHEET=""` |
| `XPathFactory` | `setFeature(FSP, true)` | Tùy parser nội bộ và nguồn đầu vào; giữ FSP, EAP và resolver chặt | Tùy processor nguồn | Tùy expression và extension functions |

Các cấu hình phải được đặt trước khi tạo processor (ví dụ `DocumentBuilder`, `SAXParser`, `Validator`, `Transformer`) để factory truyền chính sách xuống processor. Nếu có nhiều đường code tạo parser, hãy chuẩn hóa qua helper/factory dùng chung.

## 9. Provider JAXP và khác biệt implementation

JAXP được thiết kế để hỗ trợ nhiều provider. `newInstance()` hoặc `newFactory()` thường dùng JAXP lookup mechanism, có thể chịu ảnh hưởng của system property, `jaxp.properties`, service provider và class loader. Điều đó giúp thay provider nhưng cũng có nghĩa cấu hình bảo mật phụ thuộc implementation thực tế.

| Cách tạo factory | Hành vi |
| --- | --- |
| `DocumentBuilderFactory.newInstance()` | Dùng JAXP lookup mechanism để tìm provider |
| `DocumentBuilderFactory.newDefaultInstance()` | Dùng implementation mặc định tích hợp của JDK |
| `DocumentBuilderFactory.newDefaultNSInstance()` | Dùng implementation mặc định tích hợp của JDK và bật namespace awareness |
| `SAXParserFactory.newInstance()` | Dùng JAXP lookup mechanism |
| `SAXParserFactory.newDefaultNSInstance()` | Dùng implementation mặc định tích hợp của JDK, bật namespace awareness |
| `XMLInputFactory.newFactory()` / `newInstance()` | Dùng JAXP lookup mechanism |
| `XMLInputFactory.newDefaultFactory()` | Dùng implementation mặc định tích hợp của JDK |
| `SchemaFactory.newDefaultInstance()` | Dùng implementation mặc định tích hợp của JDK cho W3C XML Schema 1.0 |
| `TransformerFactory.newDefaultInstance()` | Dùng implementation mặc định tích hợp của JDK |

Với service xử lý XML không tin cậy, dùng `newDefaultInstance()`/`newDefaultNSInstance()`/`newDefaultFactory()` khi phù hợp giúp giảm sự thay đổi provider ngoài dự kiến. Nếu kiến trúc yêu cầu third-party provider, hãy:

1. Chỉ định provider và phiên bản một cách có kiểm soát.
2. Áp dụng đầy đủ feature/property mà provider đó hỗ trợ.
3. Kiểm tra giá trị sau khi set bằng `getFeature`, `getAttribute`, `getProperty` hoặc `isPropertySupported` khi API có cung cấp.
4. Chạy test bảo mật với chính provider và phiên bản được triển khai.
5. Từ chối khởi động hoặc từ chối xử lý XML nếu cấu hình bắt buộc không được chấp nhận.

Không bắt rồi bỏ qua `ParserConfigurationException`, `SAXNotRecognizedException`, `SAXNotSupportedException`, `IllegalArgumentException` hoặc `TransformerConfigurationException` trong quá trình cấu hình bảo mật. Một property không được provider nhận biết có nghĩa là ứng dụng chưa chứng minh được parser đang bị khóa theo yêu cầu.

JDK 27 còn có property `jdk.xml.overrideDefaultParser`. Mặc định `false`, JDK dùng parser mặc định tích hợp cho các parser nội bộ của Transformer, Validator và XPath, kể cả khi có parser bên thứ ba trên classpath. Chỉ đặt property này thành `true` khi chủ động muốn third-party parser thay thế parser mặc định và đã xác minh cấu hình bảo mật của nó.

## 10. Cấu hình tập trung bằng JAXP configuration file

JAXP cho phép thiết lập property tại factory, qua system property hoặc file cấu hình. Thứ tự ưu tiên từ cao xuống thấp là:

1. API của factory/processor.
2. System properties.
3. JAXP configuration file do ứng dụng chỉ định.
4. File mặc định `<java.home>/conf/jaxp.properties`.
5. Giá trị mặc định của implementation.

Ví dụ file `jaxp-strict.properties` cho ứng dụng không cần DTD hay tài nguyên ngoài:

```properties
jdk.xml.dtd.support=deny
javax.xml.accessExternalDTD=
javax.xml.accessExternalSchema=
javax.xml.accessExternalStylesheet=
```

Chạy ứng dụng với file cấu hình:

```bash
java -Djava.xml.config.file=/etc/myapp/jaxp-strict.properties -jar app.jar
```

Hoặc áp dụng DTD deny ở cấp JVM:

```bash
java -Djdk.xml.dtd.support=deny \
     -Djavax.xml.accessExternalDTD= \
     -Djavax.xml.accessExternalSchema= \
     -Djavax.xml.accessExternalStylesheet= \
     -jar app.jar
```

`jdk.xml.dtd.support` là property riêng của JDK, không phải JAXP API property chuẩn. Giá trị:

| Giá trị | Hành vi |
| --- | --- |
| `allow` | Cho phép parser xử lý DTD; đây là mặc định |
| `ignore` | Bỏ qua DTD |
| `deny` | Từ chối tài liệu có DTD và báo lỗi |

JDK 27 khuyến nghị `jdk.xml.dtd.support=deny` nếu ứng dụng không cần DTD. Nếu đã đặt feature `disallow-doctype-decl` cho DOM/SAX hoặc `SUPPORT_DTD=false` cho StAX, các cài đặt theo parser này sẽ điều khiển hành vi và property toàn cục `jdk.xml.dtd.support` không còn tác dụng với parser đó.

File JAXP configuration được đọc khi JAXP implementation khởi tạo; đừng thay nội dung file sau khi factory đầu tiên đã được tạo và kỳ vọng các factory đang chạy tự nạp lại. Cấu hình qua factory có phạm vi hẹp nhất và ưu tiên cao nhất, nên vẫn phù hợp để một thành phần cụ thể đặt chính sách chặt hơn cấu hình toàn JVM.

## 11. Resolver và Catalog: chỉ cho phép tài nguyên đã biết

Có ứng dụng cần DTD/XSD/XSLT dùng chung, nhưng không muốn cho XML tự chọn bất kỳ URI nào. Khi đó, resolver hoặc XML Catalog có thể ánh xạ một định danh logic sang resource cục bộ.

Các API resolver tương ứng:

| Processor | Resolver |
| --- | --- |
| DOM/SAX | `org.xml.sax.EntityResolver` |
| StAX | `javax.xml.stream.XMLResolver` |
| Schema validation | `org.w3c.dom.ls.LSResourceResolver` |
| XSLT | `javax.xml.transform.URIResolver` |

Quy tắc của resolver an toàn:

- So khớp URI hoặc public identifier với allowlist cụ thể.
- Chỉ trả về stream/resource cục bộ đã đóng gói hoặc được kiểm soát.
- Từ chối mọi URI không nhận biết; không trả `null` để parser tự resolve mặc định.
- Không cho phép resolver tự mở HTTP/HTTPS hoặc `file:` tùy ý theo dữ liệu XML.
- Giữ EAP ở mức chặt; EAP không giới hạn nguồn do resolver trả về khác `null`, vì resolver đã chủ động cung cấp resource.

JDK có XML Catalog API và catalog tích hợp cho một số DTD/XSD tiêu chuẩn. Catalog giúp tránh tải tài nguyên công khai từ mạng khi ứng dụng chỉ cần các định nghĩa đã biết. Tuy nhiên, catalog không phải lý do để mở toàn bộ external access; cấu hình `ACCESS_EXTERNAL_*` và chế độ resolve khi catalog không tìm thấy resource vẫn cần được kiểm soát.

## 12. Kiểm thử an toàn bằng XXE canary cục bộ

Không kiểm thử XXE bằng cách trỏ đến `/etc/passwd`, file bí mật thật hoặc endpoint nội bộ. Có thể tạo một file tạm chứa marker giả, sau đó gửi XML tham chiếu file đó. Nếu marker xuất hiện trong nội dung parse, parser đã đọc external entity và test phải thất bại.

Ví dụ dưới đây kiểm tra DOM và SAX từ chối `DOCTYPE`, đồng thời kiểm tra StAX không làm lộ marker. Test chỉ dùng file tạm cục bộ; không tạo request mạng.

```java
import java.io.StringReader;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import javax.xml.XMLConstants;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;
import org.xml.sax.XMLReader;

public class JaxpXxeSafetyTest {
    private static final String MARKER = "XXE_CANARY_DO_NOT_DISCLOSE";

    public static void main(String[] args) throws Exception {
        Path canary = Files.createTempFile("jaxp-xxe-canary", ".txt");
        try {
            Files.writeString(canary, MARKER);
            String xml = """
                    <?xml version="1.0"?>
                    <!DOCTYPE root [
                      <!ENTITY xxe SYSTEM "%s">
                    ]>
                    <root>&xxe;</root>
                    """.formatted(canary.toUri());

            testDomRejectsDoctype(xml);
            testSaxRejectsDoctype(xml);
            testStaxDoesNotExpandExternalEntity(xml);

            System.out.println("All XXE safety checks passed.");
        } finally {
            Files.deleteIfExists(canary);
        }
    }

    private static void testDomRejectsDoctype(String xml) throws Exception {
        DocumentBuilder builder = SecureDom.newBuilder();
        try {
            builder.parse(new InputSource(new StringReader(xml)));
            throw new AssertionError("DOM accepted a forbidden DOCTYPE");
        } catch (SAXException expected) {
            System.out.println("DOM rejected DOCTYPE");
        }
    }

    private static void testSaxRejectsDoctype(String xml) throws Exception {
        XMLReader reader = SecureSax.newReader();
        try {
            reader.parse(new InputSource(new StringReader(xml)));
            throw new AssertionError("SAX accepted a forbidden DOCTYPE");
        } catch (SAXException expected) {
            System.out.println("SAX rejected DOCTYPE");
        }
    }

    private static void testStaxDoesNotExpandExternalEntity(String xml)
            throws Exception {
        XMLInputFactory factory = SecureStax.newFactory();
        StringBuilder text = new StringBuilder();

        try (StringReader source = new StringReader(xml)) {
            XMLStreamReader reader = null;
            try {
                reader = factory.createXMLStreamReader(source);
                while (reader.hasNext()) {
                    int event = reader.next();
                    if (event == XMLStreamConstants.CHARACTERS
                            || event == XMLStreamConstants.CDATA) {
                        text.append(reader.getText());
                    }
                }
            } catch (XMLStreamException expected) {
                // Provider có thể từ chối DTD/entity khi tạo reader hoặc khi đọc.
            } finally {
                if (reader != null) {
                    reader.close();
                }
            }
        }

        if (text.toString().contains(MARKER)) {
            throw new AssertionError("StAX expanded an external entity");
        }
        System.out.println("StAX did not expose external entity content");
    }
}
```

Các helper `SecureDom.newBuilder()` và `SecureSax.newReader()` là hai phương thức cấu hình ở phần trước. Trong cùng project, đặt các helper đó trong class riêng hoặc chuyển chúng thành method trong test class. `SecureStax.newFactory()` cũng là helper đã định nghĩa ở phần StAX.

Kết quả mong đợi:

```text
DOM rejected DOCTYPE
SAX rejected DOCTYPE
StAX did not expose external entity content
All XXE safety checks passed.
```

Test StAX không bắt buộc parser phải ném exception cho mọi provider: một provider có thể bỏ qua DTD/entity thay vì từ chối toàn bộ document. Điều kiện bảo mật cần kiểm tra là nội dung canary không được resolve và không xuất hiện trong kết quả.

### Kiểm tra external schema bị chặn

Tạo một schema bên ngoài hợp lệ để nếu được tải, nó có thể được include thành công. Khi `ACCESS_EXTERNAL_SCHEMA=""`, `SchemaFactory` phải từ chối việc đọc file schema đó:

```java
import java.io.StringReader;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.SchemaFactory;
import org.xml.sax.SAXException;

Path externalXsd = Files.createTempFile("external-schema", ".xsd");
try {
    String includedSchema = """
            <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
              <xs:simpleType name="LocalOnlyType">
                <xs:restriction base="xs:string"/>
              </xs:simpleType>
            </xs:schema>
            """;
    Files.writeString(externalXsd, includedSchema);

    String mainSchema = """
            <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
              <xs:include schemaLocation="%s"/>
            </xs:schema>
            """.formatted(externalXsd.toUri());

    SchemaFactory factory = SecureSchema.newFactory();
    try {
        factory.newSchema(new StreamSource(new StringReader(mainSchema)));
        throw new AssertionError("External schema access was not blocked");
    } catch (SAXException expected) {
        System.out.println("External schema access rejected");
    }
} finally {
    Files.deleteIfExists(externalXsd);
}
```

`SecureSchema.newFactory()` tương ứng với cấu hình `SchemaFactory` ở phần trước. Test tương tự có thể dùng XSLT stylesheet chứa `xsl:include` trỏ đến một file cục bộ để xác nhận `ACCESS_EXTERNAL_STYLESHEET=""` được áp dụng.

## 13. Kiểm tra cấu hình và xử lý lỗi provider

Một cấu hình chỉ có ý nghĩa nếu provider chấp nhận nó. Ví dụ, với StAX có thể kiểm tra property trước và đọc lại giá trị sau khi set:

```java
XMLInputFactory factory = XMLInputFactory.newDefaultFactory();

if (!factory.isPropertySupported(XMLInputFactory.SUPPORT_DTD)
        || !factory.isPropertySupported(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES)
        || !factory.isPropertySupported(XMLConstants.ACCESS_EXTERNAL_DTD)) {
    throw new IllegalStateException(
            "StAX provider lacks required XML security properties");
}

factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");

if (!Boolean.FALSE.equals(
        factory.getProperty(XMLInputFactory.SUPPORT_DTD))) {
    throw new IllegalStateException("StAX DTD support is still enabled");
}
```

Với DOM/SAX, các API `getFeature()` và `getAttribute()` có thể dùng để xác minh lại giá trị. Một số feature vendor-specific không có bảo đảm tương thích giữa các provider. Nếu feature bắt buộc không được nhận biết hoặc không thể đặt, hãy dừng xử lý XML đầu vào; không bỏ qua lỗi rồi tiếp tục.

Các lỗi cấu hình thường gặp:

| API | Lỗi khi cấu hình không được hỗ trợ |
| --- | --- |
| `DocumentBuilderFactory.setFeature` | `ParserConfigurationException` |
| `DocumentBuilderFactory.setAttribute` | `IllegalArgumentException` |
| `SAXParserFactory.setFeature` | `ParserConfigurationException`, `SAXNotRecognizedException`, `SAXNotSupportedException` |
| `SAXParser.setProperty` | `SAXNotRecognizedException`, `SAXNotSupportedException` |
| `XMLInputFactory.setProperty` | `IllegalArgumentException` |
| `SchemaFactory.setFeature/setProperty` | `SAXNotRecognizedException`, `SAXNotSupportedException` |
| `TransformerFactory.setFeature` | `TransformerConfigurationException` |
| `TransformerFactory.setAttribute` | `IllegalArgumentException` |

Không dùng `catch (Exception ignored) {}` quanh đoạn cấu hình. Đây là lỗi khởi tạo bảo mật, không phải lỗi dữ liệu XML thông thường.

## 14. Giới hạn xử lý và chống XML bomb

Tắt external entity giúp phòng XXE và SSRF, nhưng không tự loại bỏ mọi tấn công từ chối dịch vụ. XML có thể chứa entity nội bộ lồng sâu, quá nhiều attribute, cấu trúc phần tử quá sâu hoặc schema phức tạp.

FSP kích hoạt giới hạn xử lý của JDK. JDK XML parser cũng có các giới hạn như:

- `jdk.xml.entityExpansionLimit`: số lần entity được mở rộng.
- `jdk.xml.entityReplacementLimit`: số node được tạo bởi entity replacement.
- `jdk.xml.totalEntitySizeLimit`: tổng kích thước entity.
- `jdk.xml.maxGeneralEntitySizeLimit`: kích thước một general entity.
- `jdk.xml.maxParameterEntitySizeLimit`: kích thước parameter entity.
- `jdk.xml.maxElementDepth`: độ sâu tối đa của phần tử.
- `jdk.xml.elementAttributeLimit`: số attribute tối đa của một phần tử.

Các giá trị mặc định được JDK định nghĩa và có thể thay đổi theo phiên bản. Hãy điều chỉnh theo kích thước XML hợp lệ lớn nhất của ứng dụng; không đặt giá trị `0` nếu mục đích là giới hạn, vì với các processing limit này giá trị không dương biểu thị không giới hạn.

Đừng dùng một giới hạn rất lớn chỉ để làm test XML bomb “chạy được”. Nếu định dạng đầu vào không cần DTD, từ chối DTD hoàn toàn bằng `jdk.xml.dtd.support=deny` hoặc feature tương ứng sẽ loại bỏ một lớp tấn công lớn hơn việc chỉ tăng giới hạn entity.

## 15. Quy trình lựa chọn chính sách cho dữ liệu không tin cậy

1. **Xác định API thực sự dùng:** DOM, SAX, StAX, Schema validation, XSLT hay XPath. Mỗi API có property riêng; StAX không hỗ trợ FSP.
2. **Chọn provider có kiểm soát:** ưu tiên built-in default factory khi không cần provider ngoài; nếu dùng provider khác, test đầy đủ feature/property trên đúng phiên bản triển khai.
3. **Bật FSP tường minh:** gọi `setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true)` trên DOM/SAX/Schema/Transformer/XPath factory.
4. **Khóa external access:** đặt DTD, schema và stylesheet access về chuỗi rỗng; chỉ mở URI cần thiết thông qua resolver/catalog allowlist.
5. **Tắt DTD/entity nếu không cần:** dùng `jdk.xml.dtd.support=deny` toàn cục hoặc disallow DOCTYPE/SUPPORT_DTD=false theo API.
6. **Tắt XInclude và external entity:** không dựa vào `setExpandEntityReferences(false)` làm biện pháp duy nhất.
7. **Đặt giới hạn tài nguyên:** giữ FSP và điều chỉnh processing limits phù hợp với dữ liệu hợp lệ lớn nhất.
8. **Kiểm thử canary:** dùng file tạm để xác nhận external entity/schema/stylesheet không bị đọc; không gọi endpoint mạng nội bộ trong bài test.
9. **Fail closed:** nếu provider từ chối property bắt buộc, từ chối xử lý XML hoặc dừng khởi động thành phần đó.
10. **Theo dõi thay đổi cấu hình:** kiểm thử lại khi đổi JDK, provider, thư viện XML, class loader hoặc JAXP configuration file.

## 16. Trạng thái API và tài liệu tham khảo Java SE 27

| Thành phần | Trạng thái |
| --- | --- |
| `XMLConstants.FEATURE_SECURE_PROCESSING` và `ACCESS_EXTERNAL_*` | API chuẩn JAXP, không phải preview |
| DOM/SAX/StAX/Schema/XSLT factory APIs | API chuẩn trong module `java.xml` |
| `jdk.xml.dtd.support` và `jdk.xml.*` processing limits | Property riêng của JDK, không phải API chuẩn đa provider |
| `newDefaultInstance()` / `newDefaultNSInstance()` / `newDefaultFactory()` | API chuẩn để chọn implementation mặc định tích hợp từ JDK 9/13 tùy factory |

- [Java API for XML Processing (JAXP) Security Guide — Java SE 27](https://docs.oracle.com/en/java/javase/27/security/java-api-xml-processing-jaxp-security-guide.html) — XXE, FSP, EAP, DTD, resolver/catalog và processing limits.
- [XMLConstants — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/XMLConstants.html) — `FEATURE_SECURE_PROCESSING`, `ACCESS_EXTERNAL_DTD`, `ACCESS_EXTERNAL_SCHEMA`, `ACCESS_EXTERNAL_STYLESHEET`.
- [DocumentBuilderFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html) — DOM factory, feature, attribute và default provider.
- [SAXParserFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/parsers/SAXParserFactory.html) — SAX factory, feature và provider lookup.
- [SAXParser — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/parsers/SAXParser.html) — parser property và XMLReader.
- [XMLInputFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html) — StAX properties, DTD, external entities, resolver và provider.
- [SchemaFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/validation/SchemaFactory.html) — schema compilation và external access restrictions.
- [Validator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/validation/Validator.html) — property và resource resolver trong validation.
- [TransformerFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/transform/TransformerFactory.html) — FSP, external DTD/stylesheet access và URIResolver.
- [Transformer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/transform/Transformer.html) — transform source/result và URIResolver.

Với dữ liệu XML không tin cậy, cấu hình bảo mật phải đi cùng processor thực sự phân tích dữ liệu. Bật FSP tường minh, khóa external DTD/schema/stylesheet, tắt DTD và external entities khi không cần, quản lý resolver theo allowlist và kiểm thử bằng canary cục bộ. Nếu provider không chấp nhận các giới hạn bắt buộc, hãy từ chối xử lý thay vì âm thầm hạ mức bảo vệ.
