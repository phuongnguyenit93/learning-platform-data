# Giới hạn truy cập tài nguyên ngoài khi xử lý XML

XML có thể tham chiếu tới tài nguyên bên ngoài thông qua DTD, entity, XML Schema và XSLT. Nếu parser tự tải các tham chiếu đó từ URI do tài liệu cung cấp, một XML không đáng tin cậy có thể khiến ứng dụng đọc file cục bộ, gửi request tới dịch vụ nội bộ hoặc tải dữ liệu lớn ngoài dự kiến. Các tình huống này thường liên quan tới **XXE (XML External Entity)**, **SSRF (Server-Side Request Forgery)** và từ chối dịch vụ do entity expansion.

JDK 27 cung cấp các External Access Properties (EAP) chuẩn trong **javax.xml.XMLConstants** để giới hạn protocol được phép truy cập. Ba thuộc tính quan trọng là **ACCESS_EXTERNAL_DTD**, **ACCESS_EXTERNAL_SCHEMA** và **ACCESS_EXTERNAL_STYLESHEET**. Có thể đặt chúng trực tiếp trên factory/parser, qua system property hoặc JAXP configuration file. Khi ứng dụng chỉ cần một tập DTD, schema hay stylesheet đã biết, nên kết hợp giới hạn EAP với resolver hoặc XML Catalog ở chế độ strict để ánh xạ URI đã duyệt sang file cục bộ.

Các thuộc tính này là API JAXP ổn định từ Java 7; không phải preview hoặc incubator. Bài dùng API Java SE 27 và hành vi của JDK 27. Không dựa vào giả định rằng bật secure processing mặc định đã chặn mọi kết nối ngoài.

## 1. Tài nguyên ngoài xuất hiện ở đâu trong XML?

XML, XML Schema và XSLT có nhiều cấu trúc cho phép tham chiếu tới URI bên ngoài. Parser hoặc processor có thể tự tải tài nguyên được tham chiếu trong lúc parse, validate hoặc transform.

| Loại tham chiếu | Ví dụ | Thuộc tính giới hạn |
|---|---|---|
| External DTD | DOCTYPE với SYSTEM hoặc PUBLIC identifier | ACCESS_EXTERNAL_DTD |
| External general entity | ENTITY trỏ tới file hoặc URL ngoài | ACCESS_EXTERNAL_DTD |
| External parameter entity | Entity tham số được nạp từ URI trong DTD | ACCESS_EXTERNAL_DTD |
| XSD import/include | xs:import và xs:include | ACCESS_EXTERNAL_SCHEMA |
| XSD location trong XML | xsi:schemaLocation trỏ tới schema ngoài | ACCESS_EXTERNAL_SCHEMA |
| XSLT import/include | xsl:import và xsl:include | ACCESS_EXTERNAL_STYLESHEET |
| XSLT document function | document("https://example.test/data.xml") | ACCESS_EXTERNAL_STYLESHEET |
| XML stylesheet processing instruction | xml-stylesheet href trỏ tới stylesheet | ACCESS_EXTERNAL_STYLESHEET |

Ví dụ một XML có thể khiến parser tìm external DTD:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE order SYSTEM "https://schemas.example.test/order.dtd">
<order>
    <id>O-1001</id>
</order>
~~~

Nếu ứng dụng parse tài liệu không đáng tin cậy mà không giới hạn external access, parser có thể kết nối tới URI đó. URI có thể trỏ tới máy chủ nội bộ, metadata endpoint, hoặc file mà tiến trình Java có quyền đọc.

### Các rủi ro thường gặp

- **XXE:** entity ngoài được mở rộng để đưa nội dung file hoặc response từ URI vào cây XML.
- **SSRF:** parser gửi request từ mạng của server tới địa chỉ do input kiểm soát.
- **Data exfiltration:** dữ liệu nhạy cảm bị đưa vào request gửi ra ngoài.
- **DoS:** entity expansion, DTD phức tạp, schema lớn hoặc cấu trúc XML quá sâu làm tiêu thụ CPU/bộ nhớ.
- **Dependency ngoài:** một tài liệu hợp lệ hôm nay có thể không parse được khi server DTD/schema bên ngoài thay đổi hoặc không còn truy cập được.

EAP giới hạn việc truy cập tài nguyên ngoài theo protocol. Chúng là một lớp bảo vệ quan trọng, nhưng không thay thế giới hạn tài nguyên xử lý XML, resolver policy và kiểm soát nguồn đầu vào.

## 2. Ba External Access Properties

Các hằng được khai báo trong **javax.xml.XMLConstants**:

| Hằng API | System property | Phạm vi |
|---|---|---|
| ACCESS_EXTERNAL_DTD | javax.xml.accessExternalDTD | External DTD và external entity reference |
| ACCESS_EXTERNAL_SCHEMA | javax.xml.accessExternalSchema | External schema được tham chiếu bởi schemaLocation, import và include |
| ACCESS_EXTERNAL_STYLESHEET | javax.xml.accessExternalStylesheet | Stylesheet processing instruction, XSLT import/include và hàm document() |

Không tự viết URI property nếu có thể dùng hằng API. Hằng tương ứng với URI property name mà processor nhận; system property là tên ngắn hơn được dùng trong JVM hoặc file cấu hình.

### Giá trị của EAP

Giá trị là danh sách protocol scheme phân cách bằng dấu phẩy. Ví dụ:

| Giá trị | Ý nghĩa |
|---|---|
| Chuỗi rỗng | Không cho phép protocol nào |
| file | Cho phép URI có scheme file |
| file, jar:file | Cho phép file trực tiếp và tài nguyên file nằm trong JAR |
| http, https | Cho phép HTTP và HTTPS |
| all | Cho phép tất cả protocol |

Protocol không phân biệt hoa thường. Có thể dùng dạng JAR là jar:scheme, ví dụ jar:file. Các khoảng trắng trong danh sách được bỏ qua.

Ví dụ:

~~~java
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "file, jar:file");
~~~

Dòng đầu chặn mọi external DTD/entity qua protocol. Dòng sau cho phép schema được nạp qua file và file trong JAR.

**file không phải allowlist theo thư mục hoặc theo file cụ thể.** Nó cho phép mọi URI file mà tiến trình có thể mở. Tương tự, https cho phép nhiều host và endpoint khác nhau. Nếu chỉ muốn cho phép một số tài nguyên đã duyệt, hãy dùng Catalog hoặc resolver ánh xạ đúng URI sang file cục bộ, và từ chối mọi URI không có trong danh sách.

### Mặc định trên JDK 27

JAXP Security Guide của JDK 27 ghi nhận EAP mặc định của JDK là all nếu không có cấu hình hạn chế. Vì vậy không nên giả định XML parser mặc định sẽ chặn external DTD hoặc schema.

JDK bật FEATURE_SECURE_PROCESSING mặc định cho một số factory như DOM, SAX, validation và transformation. Tuy nhiên, **FSP mặc định không đồng nghĩa external entity resolution đã bị chặn**. Với cấu hình bảo mật, cần chủ động bật FSP qua API và cấu hình EAP theo nhu cầu. StAX không hỗ trợ FSP nên phải cấu hình thuộc tính riêng.

## 3. Đặt EAP ở đâu và thứ tự ưu tiên

Có ba nơi chính để cấu hình:

1. Trực tiếp trên factory hoặc processor bằng API.
2. System property khi khởi chạy JVM hoặc trước khi tạo factory.
3. JAXP configuration file.

Thứ tự ưu tiên từ cao xuống thấp:

| Thứ tự | Nguồn cấu hình | Phạm vi |
|---:|---|---|
| 1 | Factory/parser/processor API | Factory hoặc processor được cấu hình |
| 2 | System properties | Toàn bộ JVM invocation |
| 3 | User-defined JAXP configuration file | Các processor dùng file cấu hình đó |
| 4 | Default JAVA_HOME/conf/jaxp.properties | Mặc định của JDK |
| 5 | Giá trị mặc định | Phụ thuộc API/provider và FSP |

Factory API có ưu tiên cao nhất, vì vậy có thể đặt chính sách riêng cho một thành phần XML mà không phải thay đổi cấu hình toàn JVM. Đây thường là lựa chọn rõ ràng nhất cho code ứng dụng.

### Cấu hình trên command line

Nếu muốn chặn toàn bộ external DTD, schema và stylesheet trong một lần chạy:

~~~shell
java -Djavax.xml.accessExternalDTD="" -Djavax.xml.accessExternalSchema="" -Djavax.xml.accessExternalStylesheet="" -jar app.jar
~~~

Có thể đặt giá trị này trong JAXP configuration file:

~~~properties
javax.xml.accessExternalDTD=
javax.xml.accessExternalSchema=
javax.xml.accessExternalStylesheet=
~~~

JDK 27 có file mặc định JAVA_HOME/conf/jaxp.properties. Có thể chỉ định user-defined JAXP configuration file bằng system property java.xml.config.file. Ví dụ:

~~~shell
java -Djava.xml.config.file=/etc/myapp/jaxp-secure.properties -jar app.jar
~~~

System property và file cấu hình có phạm vi rộng hơn factory API. Nếu chỉ một parser cần đọc một schema cụ thể, nên cấu hình factory đó cùng resolver thay vì mở protocol cho toàn bộ ứng dụng.

## 4. Cấu hình DOM với DocumentBuilderFactory

DOM sử dụng **DocumentBuilderFactory** để tạo **DocumentBuilder**. Với XML không tin cậy, cấu hình EAP trước khi tạo builder và parse tài liệu:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

static Document parseXml(InputStream input) throws Exception {
    DocumentBuilderFactory factory =
            DocumentBuilderFactory.newDefaultNSInstance();

    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);

    factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, "");

    factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    DocumentBuilder builder = factory.newDocumentBuilder();

    return builder.parse(input);
}
~~~

Các bước có ý nghĩa:

- newDefaultNSInstance() tạo factory DOM mặc định có bật namespace awareness.
- Bật FSP để áp dụng các giới hạn xử lý XML.
- ACCESS_EXTERNAL_DTD rỗng chặn việc parser mở DTD/entity ngoài.
- ACCESS_EXTERNAL_SCHEMA rỗng chặn việc parser tải schema từ tham chiếu ngoài.
- Chỉ tạo DocumentBuilder sau khi factory đã được cấu hình.

Nếu ứng dụng không cần DTD, có thể cấm hoàn toàn DTD bằng system property jdk.xml.dtd.support=deny trước khi tạo JAXP factory. Cách này áp dụng cho nhiều parser/processor trong JVM. Nó cũng từ chối tài liệu có DOCTYPE, kể cả khi DTD nằm trong chính tài liệu; chỉ dùng khi yêu cầu nghiệp vụ không cần DTD.

Nếu vẫn cần DTD nội bộ hoặc một số DTD cục bộ, đừng bật chế độ deny toàn cục. Hãy dùng EAP cùng Catalog/resolver strict để chỉ cung cấp các tài nguyên đã duyệt.

## 5. Cấu hình SAX với SAXParserFactory và SAXParser

SAX dùng **SAXParserFactory** để tạo **SAXParser**. Khác DOM, EAP được đặt trên parser bằng setProperty sau khi tạo parser:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParser;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.helpers.DefaultHandler;

static void parseWithSax(
        InputStream input,
        DefaultHandler handler) throws Exception {

    SAXParserFactory factory = SAXParserFactory.newInstance();
    factory.setNamespaceAware(true);
    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);

    SAXParser parser = factory.newSAXParser();

    parser.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    parser.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    parser.parse(input, handler);
}
~~~

Có thể lấy XMLReader từ SAXParser rồi đặt property trên reader. Tuy nhiên, hãy bảo đảm cấu hình được đặt trên đúng parser/reader thực sự thực hiện parse.

SAXParserFactory không cung cấp method setAttribute giống DOM factory cho EAP. Với SAX, dùng SAXParser.setProperty hoặc XMLReader.setProperty. Đừng sao chép nguyên cấu hình DOM sang SAX mà không đổi đúng API.

Nếu không cần bất kỳ DTD nào, có thể dùng jdk.xml.dtd.support=deny. Với SAX/DOM, JDK cũng hỗ trợ feature http://apache.org/xml/features/disallow-doctype-decl đặt thành true để parser từ chối tài liệu có DOCTYPE. Khi dùng feature cụ thể theo parser, kiểm tra provider đang triển khai có hỗ trợ và không bỏ qua lỗi cấu hình.

## 6. Giới hạn schema khi tạo và validate XSD

XML Schema có thể tải tài nguyên ngoài qua:

- xs:include để đưa schema khác vào cùng schema.
- xs:import để tham chiếu schema namespace khác.
- xsi:schemaLocation trong XML instance để gợi ý schema cần dùng.

Cần cấu hình cả **SchemaFactory** khi biên dịch schema và **Validator** khi validate instance. Chỉ giới hạn parser DOM không tự động bảo vệ mọi lần gọi SchemaFactory/Validator độc lập.

~~~java
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

static Validator createSecureValidator(File localSchema)
        throws Exception {

    SchemaFactory schemaFactory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI);

    schemaFactory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);

    schemaFactory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, "");

    schemaFactory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    Schema schema = schemaFactory.newSchema(localSchema);

    Validator validator = schema.newValidator();

    validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, "");

    validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    return validator;
}
~~~

SchemaFactory dùng setProperty cho DTD và schema. Validator cũng có setProperty để giới hạn external DTD trong schema/source và external schema được tham chiếu khi validation.

Nếu XSD hợp lệ cần import/include schema cục bộ, giá trị EAP rỗng sẽ chặn việc processor tự mở file đó. Trong trường hợp này, dùng Catalog hoặc LSResourceResolver để ánh xạ chính xác URI schema đã duyệt sang nội dung local. Không mở file trên diện rộng chỉ để làm cho một schema import hoạt động.

## 7. Giới hạn stylesheet với TransformerFactory

XSLT có thể tham chiếu tài nguyên ngoài qua stylesheet processing instruction, xsl:import, xsl:include và hàm document(). Dùng **ACCESS_EXTERNAL_STYLESHEET** để giới hạn các tham chiếu đó; dùng thêm **ACCESS_EXTERNAL_DTD** nếu stylesheet hoặc XML source có DTD.

~~~java
import javax.xml.XMLConstants;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.stream.StreamSource;

static Transformer createSecureTransformer(StreamSource stylesheet)
        throws Exception {

    TransformerFactory factory = TransformerFactory.newInstance();

    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);

    factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, "");

    factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

    return factory.newTransformer(stylesheet);
}
~~~

TransformerFactory dùng setAttribute, không phải setProperty. Theo JDK 27 API, EAP stylesheet giới hạn external stylesheet được nêu trong processing instruction/import/include và external document qua XSLT document().

Nếu cần stylesheet dùng chung hoặc document XML đã duyệt, đăng ký URIResolver trên factory hoặc transformer. Resolver phải chỉ trả về tài nguyên từ allowlist và phải từ chối URI không được nhận diện.

## 8. StAX: không có FEATURE_SECURE_PROCESSING

StAX sử dụng **XMLInputFactory** để tạo XMLStreamReader hoặc XMLEventReader. JDK 27 JAXP Security Guide xác nhận **StAX không hỗ trợ FSP**. Do đó, cấu hình StAX bằng thuộc tính riêng:

~~~java
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;

static XMLInputFactory createSecureStaxFactory() {
    XMLInputFactory factory = XMLInputFactory.newFactory();

    factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
    factory.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);

    factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");

    return factory;
}
~~~

- SUPPORT_DTD=false yêu cầu parser không xử lý DTD.
- IS_SUPPORTING_EXTERNAL_ENTITIES=false tắt resolve external parsed entities.
- ACCESS_EXTERNAL_DTD rỗng chặn protocol ngoài cho external DTD/entity nếu tính năng tương ứng được sử dụng.

Nếu cần DTD hoặc entity cục bộ đã duyệt, có thể đặt XMLResolver để kiểm soát việc phân giải. Không bật external entity resolution rồi để resolver trả về null cho URI lạ; điều đó có thể cho phép cơ chế mặc định tiếp tục tìm tài nguyên. Hãy từ chối rõ ràng URI không có trong allowlist.

## 9. Resolver: kiểm soát tài nguyên theo từng URI

EAP chỉ lọc theo protocol scheme. Khi ứng dụng cần đúng một vài DTD, XSD hoặc XSLT, resolver cho phép kiểm soát chi tiết hơn.

Các resolver trong JAXP:

| API | Dùng với | Mục đích |
|---|---|---|
| org.xml.sax.EntityResolver | DOM/SAX | Resolve DTD và external entity |
| javax.xml.stream.XMLResolver | StAX | Resolve external entity |
| org.w3c.dom.ls.LSResourceResolver | SchemaFactory/Validator | Resolve XSD import/include và schema resource |
| javax.xml.transform.URIResolver | TransformerFactory/Transformer | Resolve XSLT import/include và URI trong transformation |

Một resolver nên áp dụng chính sách:

1. Chuẩn hóa và xác định URI đầy đủ dựa trên base URI.
2. So khớp với danh sách URI hoặc public/system identifier đã duyệt.
3. Trả về nội dung local đã kiểm soát khi có match.
4. Ném lỗi hoặc trả về kết quả từ chối rõ ràng khi không match.
5. Ghi log định danh tài nguyên bị từ chối, tránh ghi nội dung nhạy cảm.

### Vì sao resolver không được trả về null cho URI lạ?

JAXP Security Guide nêu rõ EAP không có tác dụng đối với tham chiếu mà resolver đã xử lý và trả về một source khác null. Nếu resolver trả về null, processor có thể tiếp tục cơ chế phân giải mặc định; lúc đó EAP mới được áp dụng.

Do đó, resolver là một ranh giới bảo mật. Khi chính sách là allowlist, unknown URI phải bị từ chối. Không dùng quy tắc “không tìm thấy thì trả null” nếu điều đó cho phép processor tự tải tài nguyên ngoài.

## 10. Dùng XML Catalog cho allowlist tài nguyên cục bộ

JDK cung cấp XML Catalog API trong package javax.xml.catalog. Catalog ánh xạ public/system identifier hoặc URI đã biết sang tài nguyên cục bộ. **CatalogResolver** triển khai đồng thời EntityResolver, XMLResolver, LSResourceResolver và URIResolver nên có thể dùng chung cho DOM/SAX, StAX, validation và transformation.

Ví dụ catalog file:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog"
         prefer="public">
    <system
        systemId="https://schemas.example.test/order.dtd"
        uri="file:///opt/myapp/xml/order.dtd"/>

    <uri
        name="https://schemas.example.test/order.xsd"
        uri="file:///opt/myapp/xml/order.xsd"/>

    <uri
        name="https://schemas.example.test/common.xsd"
        uri="file:///opt/myapp/xml/common.xsd"/>

    <uri
        name="https://schemas.example.test/order.xsl"
        uri="file:///opt/myapp/xslt/order.xsl"/>
</catalog>
~~~

Tạo CatalogResolver với chế độ strict:

~~~java
import java.net.URI;
import javax.xml.catalog.CatalogFeatures;
import javax.xml.catalog.CatalogManager;
import javax.xml.catalog.CatalogResolver;

CatalogFeatures features = CatalogFeatures.builder()
        .with(CatalogFeatures.Feature.RESOLVE, "strict")
        .build();

CatalogResolver resolver = CatalogManager.catalogResolver(
        features,
        URI.create("file:///opt/myapp/xml/catalog.xml")
);
~~~

Với RESOLVE=strict, CatalogResolver ném CatalogException khi không tìm thấy mapping. Đây là hành vi fail-closed phù hợp cho allowlist: tài nguyên không được khai báo sẽ không được tải theo URI gốc.

Có thể gắn resolver vào các processor:

~~~java
// DOM
DocumentBuilder builder = dbf.newDocumentBuilder();
builder.setEntityResolver(resolver);

// Schema validation
schemaFactory.setResourceResolver(resolver);
validator.setResourceResolver(resolver);

// XSLT
transformerFactory.setURIResolver(resolver);

// StAX
xmlInputFactory.setXMLResolver(resolver);
~~~

Các biến dbf, schemaFactory, validator, transformerFactory và xmlInputFactory là các factory/processor đã được tạo và cấu hình EAP trước đó. CatalogResolver phải được đăng ký trên đúng thành phần thực hiện việc resolve.

### Kết hợp Catalog với EAP

Một cấu hình allowlist có thể dùng EAP rỗng để chặn fallback theo protocol và dùng CatalogResolver strict để trả về các file local đã duyệt:

- URI nằm trong Catalog được ánh xạ tới file local; resolver trả về source khác null.
- URI không nằm trong Catalog bị strict resolver từ chối.
- Nếu resolver không xử lý một tham chiếu và trả về null, EAP rỗng chặn processor tự tải qua protocol.

Không coi việc chỉ đặt ACCESS_EXTERNAL_DTD="file" là allowlist. Nó mở quyền đọc mọi file phù hợp với URI file mà tiến trình có thể truy cập. Catalog cho phép giới hạn tới từng định danh tài nguyên.

### Built-in catalog và catalog ứng dụng

JDK có built-in catalog cho một số DTD/XSD của Java platform và W3C. Cơ chế fallback của built-in catalog có thuộc tính riêng jdk.xml.jdkcatalog.resolve; mặc định là continue nếu không tìm thấy mapping. Khi ứng dụng dựa vào built-in catalog và cần fail-closed, hãy đặt:

~~~shell
-Djdk.xml.jdkcatalog.resolve=strict
~~~

Không nhầm thuộc tính này với CatalogFeatures.Feature.RESOLVE của CatalogResolver do ứng dụng tạo. Với catalog ứng dụng, cấu hình RESOLVE=strict trực tiếp giúp chính sách rõ ràng và độc lập hơn với fallback của built-in catalog.

## 11. FEATURE_SECURE_PROCESSING và giới hạn xử lý XML

XMLConstants.FEATURE_SECURE_PROCESSING (FSP) bật các biện pháp hạn chế xử lý XML như giới hạn entity expansion và một số cấu trúc có thể tiêu tốn nhiều tài nguyên. FSP là lớp bảo vệ nền tảng, nhưng cần hiểu phạm vi:

- JDK bật FSP mặc định cho DOM, SAX, validation và transformation factories.
- Cấu hình FSP mặc định vẫn không chặn external entity resolution.
- Chủ động gọi setFeature(FEATURE_SECURE_PROCESSING, true) để yêu cầu chính sách secure processing rõ ràng.
- StAX không hỗ trợ FSP; cấu hình DTD, external entity, EAP và resolver trực tiếp.

Nếu ứng dụng không cần DTD, cân nhắc jdk.xml.dtd.support=deny. JDK 27 hỗ trợ các giá trị allow, ignore và deny. deny từ chối tài liệu có DTD; ignore bỏ qua DTD; allow tiếp tục xử lý DTD. Thuộc tính này có thể đặt bằng system property hoặc JAXP configuration file.

FSP và EAP không thay thế các processing limits. Với XML không tin cậy, cần đánh giá thêm giới hạn entity expansion, tổng kích thước entity, độ sâu phần tử, số attribute và các giới hạn schema phù hợp workload. Đặt ngưỡng theo tài liệu hợp lệ lớn nhất mà ứng dụng cần hỗ trợ.

## 12. Xử lý lỗi khi provider không hỗ trợ thuộc tính

JAXP cho phép lựa chọn implementation khác thông qua factory lookup. Vì vậy, không nên giả định mọi third-party provider hỗ trợ mọi thuộc tính như JDK provider.

Các lỗi thường gặp khi đặt cấu hình:

| API | Lỗi có thể gặp |
|---|---|
| DocumentBuilderFactory.setAttribute | IllegalArgumentException nếu attribute không được nhận diện |
| SAXParser.setProperty | SAXNotRecognizedException hoặc SAXNotSupportedException |
| SchemaFactory.setProperty | SAXNotRecognizedException hoặc SAXNotSupportedException |
| Validator.setProperty | SAXNotRecognizedException hoặc SAXNotSupportedException |
| TransformerFactory.setAttribute | IllegalArgumentException nếu attribute không được nhận diện |
| XMLInputFactory.setProperty | IllegalArgumentException nếu property không được hỗ trợ |

Nếu thuộc tính bảo mật bắt buộc mà provider không hỗ trợ, không được bỏ qua exception rồi tiếp tục parse XML không tin cậy. Hãy fail khi khởi tạo pipeline, chọn provider tương thích hoặc thay đổi cách xử lý. Một cảnh báo log nhưng ứng dụng vẫn parse không giới hạn sẽ làm mất ý nghĩa của cấu hình bảo mật.

## 13. Ví dụ cấu hình chính sách theo nhu cầu

| Nhu cầu | EAP và resolver nên dùng |
|---|---|
| XML không cần DTD/schema ngoài | DTD và schema EAP rỗng; cân nhắc jdk.xml.dtd.support=deny |
| Chỉ cần một DTD nội bộ đã duyệt | EAP DTD rỗng + Catalog/EntityResolver strict |
| XSD có import/include local | EAP schema rỗng + Catalog/LSResourceResolver strict |
| XSLT dùng stylesheet local | EAP stylesheet rỗng + Catalog/URIResolver strict |
| Cho phép một số HTTP schema đã kiểm soát | EAP có thể cho phép https, nhưng vẫn cần resolver/catalog nếu cần giới hạn host và URI cụ thể |
| StAX đọc XML không tin cậy | Tắt DTD/external entities, EAP DTD rỗng và XMLResolver strict nếu có resource allowlist |

Nếu một ứng dụng có nhiều pipeline XML khác nhau, hãy áp dụng cấu hình trên từng factory/processor thay vì chỉ bảo vệ một parser đầu tiên. Ví dụ, DOM parser có thể được cấu hình đúng nhưng sau đó dữ liệu được đưa sang TransformerFactory khác chưa có EAP; pipeline vẫn có đường truy cập ngoài.

## 14. Checklist review XML external access

- [ ] Xác định XML có thể chứa DTD, external entity, schemaLocation, XSLT import/include hoặc document() hay không.
- [ ] Chọn rõ tài nguyên ngoài nào thực sự cần thiết.
- [ ] Đặt ACCESS_EXTERNAL_DTD, ACCESS_EXTERNAL_SCHEMA và ACCESS_EXTERNAL_STYLESHEET phù hợp.
- [ ] Dùng chuỗi rỗng để deny tất cả protocol khi không cần tài nguyên ngoài.
- [ ] Không coi file hoặc https là allowlist theo từng file/host.
- [ ] Bật FSP tường minh trên DOM, SAX, validation và transformation factory.
- [ ] Với StAX, tắt DTD và external entity; không dựa vào FSP.
- [ ] Cấu hình SchemaFactory và Validator riêng, không chỉ parser.
- [ ] Cấu hình TransformerFactory cho external DTD và stylesheet.
- [ ] Dùng Catalog/resolver strict cho tài nguyên local được duyệt.
- [ ] Không để resolver trả về null cho URI không nằm trong allowlist nếu fallback có thể mở tài nguyên ngoài.
- [ ] Kiểm tra provider hỗ trợ thuộc tính bảo mật; fail khi cấu hình bắt buộc không được chấp nhận.
- [ ] Bổ sung processing limits để giảm rủi ro entity expansion và XML bomb.
- [ ] Kiểm thử cả trường hợp URI được phép và URI bị từ chối.

## Tài liệu tham khảo

- [Java API for XML Processing (JAXP) Security Guide — Java SE 27](https://docs.oracle.com/en/java/javase/27/security/java-api-xml-processing-jaxp-security-guide.html)
- [XMLConstants — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/XMLConstants.html)
- [DocumentBuilderFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html)
- [SAXParserFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/parsers/SAXParserFactory.html)
- [SchemaFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/validation/SchemaFactory.html)
- [Validator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/validation/Validator.html)
- [TransformerFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/transform/TransformerFactory.html)
- [XMLInputFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html)
- [CatalogFeatures — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/catalog/CatalogFeatures.html)
- [CatalogManager — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/catalog/CatalogManager.html)
- [CatalogResolver — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/catalog/CatalogResolver.html)

