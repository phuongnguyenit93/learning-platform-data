# ValidatorHandler trong chuỗi xử lý SAX

javax.xml.validation.ValidatorHandler là thành phần JAXP dùng để kiểm tra XML theo XML Schema trong một luồng sự kiện SAX. Nó nhận các callback như startElement(), characters() và endElement() từ SAX parser, kiểm tra chúng theo Schema đã biên dịch, rồi có thể chuyển tiếp sự kiện tới ContentHandler tiếp theo.

Chuỗi xử lý điển hình:

```text
XML bytes / InputSource
        |
        v
     XMLReader
   (SAX parser)
        |
        | ContentHandler events
        v
  ValidatorHandler
   (XSD validation)
        |
        | validated SAX events
        v
  Application ContentHandler
```

ValidatorHandler có từ Java 5, cùng JAXP Validation API. Cách làm này phù hợp khi ứng dụng muốn xác thực và xử lý XML theo luồng, không cần tạo toàn bộ DOM. Bài tập trung vào API chuẩn còn dùng được hiện nay và nêu rõ những thuộc tính bảo vệ tài nguyên chỉ có từ Java 7.

## 1. ValidatorHandler giải quyết việc gì?

Một SAX parser kiểm tra cú pháp XML và phát sự kiện theo tài liệu. Nếu chỉ dùng SAX parser, ứng dụng biết tài liệu well-formed nhưng chưa chắc nội dung tuân thủ cấu trúc, kiểu dữ liệu và ràng buộc của XSD.

ValidatorHandler chèn bước validation vào giữa parser và handler nghiệp vụ:

- Parser đọc XML và phát SAX events.
- ValidatorHandler nhận các event, đối chiếu với schema đã biên dịch.
- Nếu hợp lệ, event được chuyển tiếp tới ContentHandler phía sau.
- Nếu vi phạm schema, validator báo lỗi qua ErrorHandler.

ValidatorHandler không tự đọc byte hoặc mở file XML. Nó cũng không tự tạo DOM. Nó là một SAX ContentHandler nằm trong pipeline.

## 2. Phân biệt well-formedness và schema validity

XML phải vượt qua hai lớp kiểm tra khác nhau:

| Lớp | Thành phần xử lý | Ví dụ lỗi |
| --- | --- | --- |
| Well-formedness | SAX parser / XMLReader | Tag mở không có tag đóng, thuộc tính trùng, cú pháp XML sai |
| Schema validity | ValidatorHandler | Thiếu phần tử bắt buộc, sai thứ tự, sai kiểu số, vi phạm min/max hoặc pattern |

Một tài liệu có thể well-formed nhưng không hợp lệ theo XSD:

```xml
<order>
  <id>ORD-10</id>
  <quantity>many</quantity>
</order>
```

Nếu schema yêu cầu quantity là xs:positiveInteger, XML trên vẫn có cú pháp hợp lệ nhưng giá trị many không hợp lệ theo schema.

Vì vậy nên đặt ErrorHandler ở cả XMLReader và ValidatorHandler. ErrorHandler của parser nhận lỗi phân tích cú pháp; ErrorHandler của ValidatorHandler nhận lỗi validation. Có thể dùng cùng một implementation nghiêm ngặt cho cả hai.

## 3. Tạo Schema từ XSD

SchemaFactory biên dịch XSD thành đối tượng Schema. Schema là mô hình schema đã biên dịch có thể được tái sử dụng cho nhiều lần validate:

```java
import java.io.StringReader;

import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

import org.xml.sax.SAXException;

static Schema createOrderSchema() throws SAXException {
    String xsd =
            "<xs:schema xmlns:xs='http://www.w3.org/2001/XMLSchema'>" +
            "  <xs:element name='order'>" +
            "    <xs:complexType>" +
            "      <xs:sequence>" +
            "        <xs:element name='id' type='xs:string'/>" +
            "        <xs:element name='quantity' " +
            "                    type='xs:positiveInteger'/>" +
            "      </xs:sequence>" +
            "      <xs:attribute name='status' type='xs:string' " +
            "                     default='new'/>" +
            "    </xs:complexType>" +
            "  </xs:element>" +
            "</xs:schema>";

    SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI);
    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);

    return factory.newSchema(
            new StreamSource(new StringReader(xsd)));
}
```

XMLConstants.W3C_XML_SCHEMA_NS_URI xác định ngôn ngữ XML Schema. FEATURE_SECURE_PROCESSING yêu cầu provider áp dụng các giới hạn xử lý an toàn. XSD ví dụ nằm trong chuỗi nội bộ và không import/include schema ngoài.

SchemaFactory thuộc JAXP từ Java 5. Khi schema có import/include, phải kiểm soát việc resolve tài nguyên đó bằng resolver và thuộc tính external access phù hợp; không để URI trong XSD quyết định tùy ý tài nguyên máy chủ sẽ tải.

## 4. Tạo ValidatorHandler và nối ContentHandler

Sau khi có Schema, gọi newValidatorHandler() để tạo validator cho một luồng SAX:

```java
Schema schema = createOrderSchema();
ValidatorHandler validatorHandler =
        schema.newValidatorHandler();

validatorHandler.setContentHandler(
        new DefaultHandler() {
            public void startElement(
                    String uri,
                    String localName,
                    String qName,
                    Attributes attributes) {
                System.out.println("Element: " + qName);
            }
        });
```

setContentHandler() đặt handler nhận sự kiện mà validator chuyển tiếp. Nếu không đặt handler phía sau, ứng dụng vẫn có thể dùng ValidatorHandler để kiểm tra nhưng không nhận các sự kiện đầu ra qua một handler nghiệp vụ.

Handler phía sau chỉ nhận SAX events; nó không nhận một đối tượng Document. Nếu cần DOM, có thể dùng pipeline khác hoặc xây dựng DOM từ event bằng thành phần phù hợp.

## 5. Nối XMLReader → ValidatorHandler → ContentHandler

Để đưa XML vào validator, đặt ValidatorHandler làm ContentHandler của XMLReader. Sau đó đặt handler nghiệp vụ làm ContentHandler của ValidatorHandler:

```java
SAXParserFactory parserFactory = SAXParserFactory.newInstance();
parserFactory.setNamespaceAware(true);

XMLReader reader = parserFactory
        .newSAXParser()
        .getXMLReader();

ValidatorHandler validatorHandler =
        schema.newValidatorHandler();
validatorHandler.setContentHandler(applicationHandler);

reader.setContentHandler(validatorHandler);
reader.parse(inputSource);
```

Hướng nối rất quan trọng:

- reader.setContentHandler(validatorHandler): parser gửi event vào validator.
- validatorHandler.setContentHandler(applicationHandler): validator gửi event đã kiểm tra xuống ứng dụng.

Nếu đặt applicationHandler trực tiếp lên reader, ứng dụng sẽ nhận event parser trước khi validator xử lý; khi đó handler nghiệp vụ có thể hoạt động trên dữ liệu chưa được xác thực.

## 6. Ví dụ hoàn chỉnh: xác thực order bằng SAX

Ví dụ sau dùng API Java 5, XSD nội bộ và SAX pipeline. Nó từ chối DOCTYPE/external entity trong parser, ném lỗi khi schema validation thất bại và chỉ báo thành công sau khi parse kết thúc bình thường:

```java
import java.io.IOException;
import java.io.StringReader;

import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.ValidatorHandler;

import org.xml.sax.Attributes;
import org.xml.sax.EntityResolver;
import org.xml.sax.ErrorHandler;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;
import org.xml.sax.XMLReader;
import org.xml.sax.helpers.DefaultHandler;

public final class SaxValidationExample {

    private SaxValidationExample() {
    }

    private static final ErrorHandler STRICT_ERRORS =
            new ErrorHandler() {
                public void warning(SAXParseException e)
                        throws SAXException {
                    System.err.println("XML warning: " + e.getMessage());
                }

                public void error(SAXParseException e)
                        throws SAXException {
                    throw e;
                }

                public void fatalError(SAXParseException e)
                        throws SAXException {
                    throw e;
                }
            };

    private static final EntityResolver DENY_EXTERNAL =
            new EntityResolver() {
                public InputSource resolveEntity(
                        String publicId, String systemId)
                        throws SAXException, IOException {
                    throw new SAXException(
                            "External entity resolution is disabled");
                }
            };

    private static Schema createSchema() throws SAXException {
        String xsd =
                "<xs:schema xmlns:xs='http://www.w3.org/2001/XMLSchema'>" +
                "  <xs:element name='order'>" +
                "    <xs:complexType>" +
                "      <xs:sequence>" +
                "        <xs:element name='id' type='xs:string'/>" +
                "        <xs:element name='quantity' " +
                "                    type='xs:positiveInteger'/>" +
                "      </xs:sequence>" +
                "      <xs:attribute name='status' type='xs:string' " +
                "                     default='new'/>" +
                "    </xs:complexType>" +
                "  </xs:element>" +
                "</xs:schema>";

        SchemaFactory factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);
        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        return factory.newSchema(
                new StreamSource(new StringReader(xsd)));
    }

    public static void validate(String xml) throws Exception {
        Schema schema = createSchema();
        ValidatorHandler validator = schema.newValidatorHandler();
        validator.setErrorHandler(STRICT_ERRORS);

        validator.setContentHandler(new DefaultHandler() {
            public void startElement(
                    String uri,
                    String localName,
                    String qName,
                    Attributes attributes) {
                System.out.println("Validated event: " + qName);
                if ("order".equals(localName)) {
                    System.out.println(
                            "status=" + attributes.getValue("status"));
                }
            }
        });

        SAXParserFactory parserFactory =
                SAXParserFactory.newInstance();
        parserFactory.setNamespaceAware(true);
        parserFactory.setXIncludeAware(false);
        parserFactory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        parserFactory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true);
        parserFactory.setFeature(
                "http://xml.org/sax/features/external-general-entities",
                false);
        parserFactory.setFeature(
                "http://xml.org/sax/features/external-parameter-entities",
                false);
        parserFactory.setFeature(
                "http://apache.org/xml/features/nonvalidating/load-external-dtd",
                false);

        XMLReader reader = parserFactory.newSAXParser().getXMLReader();
        reader.setEntityResolver(DENY_EXTERNAL);
        reader.setErrorHandler(STRICT_ERRORS);
        reader.setContentHandler(validator);

        reader.parse(new InputSource(new StringReader(xml)));
        System.out.println("Document is well-formed and schema-valid.");
    }

    public static void main(String[] args) throws Exception {
        String validXml =
                "<order>" +
                "  <id>ORD-10</id>" +
                "  <quantity>2</quantity>" +
                "</order>";

        validate(validXml);
    }
}
```

Các URI feature trong ví dụ là feature phổ biến của Xerces/JDK provider, không phải mọi SAX provider đều bắt buộc hỗ trợ. Nếu feature quan trọng không được hỗ trợ, việc khởi tạo phải thất bại theo chính sách fail-closed; không bỏ qua lỗi rồi parse XML không tin cậy bằng cấu hình mặc định.

Ví dụ minh họa thuộc tính status mặc định của XSD có thể được đưa vào Attributes mà validator chuyển tiếp. Nếu ứng dụng phụ thuộc vào thuộc tính mặc định, hãy kiểm thử provider và schema thực tế. Không dùng việc có/không có thuộc tính này làm cơ chế phân quyền.

## 7. ErrorHandler của parser và ValidatorHandler

Có hai nơi phát sinh lỗi:

| Nơi gắn ErrorHandler | Nhóm lỗi |
| --- | --- |
| XMLReader.setErrorHandler() | XML malformed, lỗi đọc nguồn, lỗi parser |
| ValidatorHandler.setErrorHandler() | Vi phạm XSD khi validator xử lý event |

Nếu chỉ gắn ErrorHandler vào XMLReader, không nên giả định mọi lỗi schema sẽ được xử lý qua handler đó. Hãy gắn rõ ràng vào ValidatorHandler.

Một ErrorHandler có thể:

- Ghi nhận warning để quan sát dữ liệu.
- Ném exception trong error() để dừng ngay khi vi phạm schema.
- Ném exception trong fatalError() khi parser không thể tiếp tục.

Nếu ứng dụng muốn thu thập nhiều lỗi validation, ErrorHandler có thể ghi lỗi vào danh sách và không ném ngay ở error(). Khi đó phải có cờ lỗi hoặc danh sách lỗi để đánh dấu kết quả không hợp lệ sau endDocument; không được coi parse kết thúc bình thường là bằng chứng duy nhất nếu handler đã chọn tiếp tục.

## 8. Streaming có thể chuyển tiếp event trước khi biết kết quả cuối

ValidatorHandler xử lý theo luồng. Một phần đầu tài liệu có thể hợp lệ và đã được chuyển tới ContentHandler phía sau trước khi parser gặp phần tử sai ở gần cuối.

Ví dụ:

```xml
<order>
  <id>ORD-10</id>
  <quantity>2</quantity>
  <unexpected>invalid</unexpected>
</order>
```

Handler có thể đã nhận event order, id và quantity trước khi validator phát hiện phần tử unexpected không có trong schema.

Do đó:

- Không commit giao dịch hoặc phát lệnh không thể đảo ngược trong callback đầu tiên.
- Ghi dữ liệu vào staging/buffer trước.
- Chỉ commit khi reader.parse() kết thúc bình thường và không có lỗi validation.
- Nếu lỗi xảy ra, hủy staging và xử lý exception.

Đây là khác biệt vận hành quan trọng giữa streaming validation và việc xác thực xong một cây dữ liệu trước khi xử lý nghiệp vụ.

## 9. Namespace trong SAX validation

Nếu XSD và XML dùng namespace, parser phải namespace-aware để phát đúng namespace URI, local name và prefix mapping:

```xml
<o:order xmlns:o="urn:example:orders">
  <o:id>ORD-10</o:id>
  <o:quantity>2</o:quantity>
</o:order>
```

Schema tương ứng cần khai báo targetNamespace="urn:example:orders" và cấu hình elementFormDefault phù hợp. Khi dùng namespace:

- Gọi SAXParserFactory.setNamespaceAware(true).
- XSD phải khai báo đúng target namespace.
- ContentHandler nên dùng uri và localName để nhận diện phần tử.
- Không dựa riêng vào qName, vì prefix là alias có thể thay đổi.

Trong startElement(uri, localName, qName, attributes), uri là namespace URI; localName là local part. Dùng uri + localName để nhận diện phần tử ổn định qua các prefix khác nhau.

## 10. TypeInfoProvider trong callback

ValidatorHandler có thể cung cấp thông tin kiểu XSD qua TypeInfoProvider:

```java
ValidatorHandler validator = schema.newValidatorHandler();
final TypeInfoProvider typeInfo =
        validator.getTypeInfoProvider();

validator.setContentHandler(new DefaultHandler() {
    public void startElement(
            String uri,
            String localName,
            String qName,
            Attributes attributes) {
        TypeInfo elementType = typeInfo.getElementTypeInfo();
        System.out.println(
                "Element type: " + elementType.getTypeName());

        for (int i = 0; i < attributes.getLength(); i++) {
            if (typeInfo.isIdAttribute(i)) {
                System.out.println(
                        "ID attribute: " + attributes.getQName(i));
            }
        }
    }
});
```

Các import cần thiết gồm org.w3c.dom.TypeInfo và javax.xml.validation.TypeInfoProvider.

Các method của TypeInfoProvider chỉ hợp lệ trong callback tương ứng mà ValidatorHandler đang phát. Ví dụ, thông tin element type được truy vấn trong callback startElement/endElement; thông tin attribute được truy vấn trong startElement. Không gọi provider sau khi callback kết thúc hoặc từ một thread khác.

TypeInfoProvider hữu ích khi handler cần biết kiểu được schema xác định hoặc thuộc tính nào được xác định là ID. Nếu chỉ cần xác thực hợp lệ/không hợp lệ, không cần lấy type info.

## 11. ResourceResolver và schema import/include

Schema có thể tham chiếu tài nguyên khác bằng xs:include hoặc xs:import. Nếu SchemaFactory tự tải mọi system ID trong XSD, schema source có thể tạo truy cập file hoặc mạng ngoài ý muốn.

Đặt resolver trên SchemaFactory trước khi biên dịch schema:

```java
SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

factory.setResourceResolver(new LSResourceResolver() {
    public LSInput resolveResource(
            String type,
            String namespaceURI,
            String publicId,
            String systemId,
            String baseURI) {
        if ("https://schemas.example.test/common.xsd"
                .equals(systemId)) {
            return loadBundledCommonSchema();
        }
        throw new IllegalArgumentException(
                "Schema resource is not allowlisted");
    }
});
```

Đoạn minh họa cần import org.w3c.dom.ls.LSInput và org.w3c.dom.ls.LSResourceResolver. Trong code thực tế, loadBundledCommonSchema() phải trả về LSInput đọc từ resource đóng gói đã tin cậy. Chỉ so sánh systemId tuyệt đối là ví dụ đơn giản; allowlist thực tế nên kiểm tra cả namespace, base URI và danh tính resource.

Nếu resolver trả null, provider có thể tiếp tục cơ chế resolve mặc định. Với policy từ chối URI không biết, hãy ném lỗi hoặc trả một LSInput được kiểm soát theo hợp đồng provider, không mặc định trả null rồi cho phép fallback tải mạng.

Trên Java 7 trở lên, có thể giới hạn protocol ngoài khi biên dịch schema:

```java
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

Hai thuộc tính này thuộc JAXP 1.5/Java 7+. Java 5/6 cần resolver và provider đã được kiểm thử; không dùng thuộc tính chưa có trong baseline source Java 5.

## 12. ValidatorHandler và Validator khác nhau thế nào?

JAXP cung cấp cả Validator và ValidatorHandler:

| Thành phần | Cách dùng | Phù hợp khi |
| --- | --- | --- |
| Validator | Gọi validate(Source) hoặc overload tương ứng | Muốn xác thực một Source hoàn chỉnh bằng API gọn |
| ValidatorHandler | Nối vào SAX ContentHandler pipeline | Muốn xử lý event theo luồng hoặc chèn validation giữa các SAX handler |

Validator có thể nhận StreamSource, SAXSource hoặc DOMSource. ValidatorHandler không có phương thức parse Source; parser khác phải gửi SAX events vào nó.

Nếu cần chuyển tiếp event tới handler nghiệp vụ, lọc, thống kê hoặc tạo đầu ra theo luồng, ValidatorHandler phù hợp hơn. Nếu chỉ cần câu trả lời hợp lệ/không hợp lệ cho một nguồn, Validator.validate() thường đơn giản hơn.

## 13. Lifecycle và sử dụng đồng thời

Schema đã biên dịch là immutable và thread-safe, có thể được chia sẻ giữa các request. SchemaFactory, Validator và ValidatorHandler không nên được dùng đồng thời hoặc tái nhập giữa nhiều luồng.

Thực hành:

- Compile Schema một lần khi khởi tạo ứng dụng nếu schema ổn định.
- Tạo ValidatorHandler mới cho mỗi lần parse hoặc mỗi luồng xử lý độc lập.
- Không lưu ValidatorHandler dùng chung trong singleton phục vụ nhiều request đồng thời.
- Cài ContentHandler, ErrorHandler và ResourceResolver cho từng handler trước khi parse.
- Sau khi kết thúc parse, bỏ handler; không tái sử dụng nếu không có lifecycle reset được đặc tả rõ.

Tách Schema khỏi ValidatorHandler giúp vừa tái sử dụng schema, vừa tránh chia sẻ trạng thái validation giữa các tài liệu.

## 14. Giới hạn tài nguyên và bảo mật parser

ValidatorHandler kiểm tra schema, nhưng không thay thế bảo vệ parser đầu vào. XMLReader vẫn có thể phân tích DTD/entity hoặc XInclude nếu được cấu hình cho phép.

Với XML không tin cậy:

- Tắt external general entities và external parameter entities.
- Tắt tải external DTD.
- Từ chối DOCTYPE nếu ứng dụng không cần DTD.
- Tắt XInclude nếu không có yêu cầu.
- Cài EntityResolver từ chối hoặc allowlist resource.
- Dùng FEATURE_SECURE_PROCESSING và giới hạn kích thước/độ sâu/thời gian.
- Trên Java 7+, giới hạn ACCESS_EXTERNAL_DTD và ACCESS_EXTERNAL_SCHEMA.

Không coi FEATURE_SECURE_PROCESSING là biện pháp duy nhất. Feature URI của parser có thể phụ thuộc provider; nếu cấu hình quan trọng không được hỗ trợ, dừng khởi tạo và không parse bằng mặc định yếu hơn.

## 15. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Đặt application handler trực tiếp trên XMLReader | Handler nhận event trước bước validation | Nối XMLReader → ValidatorHandler → application handler |
| Nghĩ ValidatorHandler tự đọc file XML | Không có parser gửi event vào validator | Dùng XMLReader/SAX parser để parse và phát event |
| Chỉ gắn ErrorHandler lên parser | Lỗi schema không được xử lý theo policy mong muốn | Gắn ErrorHandler riêng lên ValidatorHandler |
| Coi parse kết thúc bình thường luôn đồng nghĩa hợp lệ | ErrorHandler có thể đã chọn bỏ qua lỗi validation | Dùng handler nghiêm ngặt hoặc kiểm tra danh sách lỗi |
| Commit dữ liệu trong startElement | Tài liệu có thể lỗi ở phần cuối sau khi side effect đã xảy ra | Staging và commit sau khi parse/validation hoàn tất |
| Tái sử dụng ValidatorHandler giữa các request | Trạng thái callback và resolver có thể bị tranh chấp | Tạo handler mới cho mỗi lần parse |
| Dùng qName thay cho namespace URI/localName | Prefix khác nhau làm logic nhận diện sai | Dùng uri + localName |
| Cho SchemaFactory tải mọi import/include | Schema có thể truy cập tài nguyên ngoài | Resolver allowlist và ACCESS_EXTERNAL |
| Chỉ harden ValidatorHandler, bỏ qua XMLReader | Parser vẫn có thể xử lý external entity trước validator | Hardening parser đầu vào riêng |
| Dùng ACCESS_EXTERNAL trong source Java 5 | Không tương thích baseline | Chỉ dùng từ Java 7; Java 5/6 dùng resolver/provider đã kiểm thử |
| Chia sẻ một ValidatorHandler cho nhiều luồng | Race condition hoặc kết quả validation không xác định | Chia sẻ Schema, tạo handler riêng |

## 16. Bài tập thực hành

### Bài 1 — Vai trò của ValidatorHandler

ValidatorHandler nhận dữ liệu XML dạng byte hay nhận gì?

**Đáp án:** nó nhận SAX events qua ContentHandler; XMLReader mới đọc nguồn và phát các event.

### Bài 2 — Thứ tự pipeline

Thứ tự đúng để handler nghiệp vụ chỉ nhận event sau validation là gì?

**Đáp án:** XMLReader.setContentHandler(validatorHandler), rồi validatorHandler.setContentHandler(applicationHandler).

### Bài 3 — Hai loại lỗi

Tag XML không đóng thuộc lỗi parser hay lỗi XSD?

**Đáp án:** lỗi well-formedness của parser. Giá trị quantity chứa chữ khi XSD yêu cầu positiveInteger là lỗi validation.

### Bài 4 — ErrorHandler

Vì sao nên gắn ErrorHandler vào cả XMLReader và ValidatorHandler?

**Đáp án:** hai thành phần báo các nhóm lỗi khác nhau; parser báo lỗi cú pháp/đọc nguồn, validator báo vi phạm schema.

### Bài 5 — Streaming side effect

Vì sao không nên ghi database ngay trong startElement?

**Đáp án:** phần đầu tài liệu có thể đã được chuyển tiếp trước khi lỗi schema xuất hiện ở cuối. Hãy staging và commit sau khi parse kết thúc hợp lệ.

### Bài 6 — TypeInfoProvider

Có thể gọi TypeInfoProvider sau khi startElement callback kết thúc không?

**Đáp án:** không. Các thông tin type chỉ hợp lệ trong callback tương ứng của ValidatorHandler.

### Bài 7 — Chia sẻ giữa thread

Đối tượng nào có thể chia sẻ giữa các request: Schema hay ValidatorHandler?

**Đáp án:** Schema immutable/thread-safe có thể chia sẻ; tạo ValidatorHandler riêng cho từng lần xử lý.

### Bài 8 — Phiên bản Java

ACCESS_EXTERNAL_SCHEMA có trong Java 5 không?

**Đáp án:** không. Thuộc tính JAXP 1.5 này có từ Java 7; Java 5/6 cần resolver và provider đã được kiểm thử.

## Ghi nhớ

- ValidatorHandler là SAX ContentHandler dùng để validate event stream theo Schema; nó không tự parse byte và không tạo DOM.
- Pipeline đúng là XMLReader → ValidatorHandler → application ContentHandler.
- XMLReader kiểm tra well-formedness; ValidatorHandler kiểm tra ràng buộc XSD. Gắn ErrorHandler ở cả hai nơi.
- ValidatorHandler có từ Java 5; SchemaFactory, Schema và JAXP Validation API thuộc nền tảng Java 5.
- Streaming có thể chuyển tiếp event trước khi lỗi xuất hiện ở cuối tài liệu; staging và chỉ commit sau khi parse/validation hoàn tất.
- Dùng TypeInfoProvider trong callback tương ứng nếu cần đọc kiểu phần tử, thuộc tính ID hoặc trạng thái specified.
- Schema có thể chia sẻ; tạo ValidatorHandler riêng cho từng lần parse và không dùng đồng thời một handler.
- Hardening XMLReader và SchemaFactory riêng; resolver allowlist và ACCESS_EXTERNAL từ Java 7 kiểm soát schema import/include.
- Dùng Validator.validate(Source) cho luồng xác thực đơn giản; dùng ValidatorHandler khi cần nối validation vào SAX pipeline.
