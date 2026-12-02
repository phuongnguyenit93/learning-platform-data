# XML parser hardening: cấu hình và vận hành XML parser an toàn

## 1. XML parser hardening là gì?

**XML parser hardening** là quá trình chọn cấu hình, API và ranh giới vận hành để một ứng dụng **đọc XML như dữ liệu có kiểm soát**, không cho nội dung XML không tin cậy tự quyết định việc truy cập file, kết nối mạng, tải schema/stylesheet, mở rộng entity vô hạn hoặc kích hoạt tính năng thực thi không nằm trong hợp đồng nghiệp vụ.

Bài thuộc chương **Framework operations**, mô-đun **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Mô-đun tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải thành truy vấn, cú pháp hay lệnh, gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Với XML, điểm đặc trưng là **parser có thể làm nhiều việc ngoài việc đọc thẻ và text**: xử lý Document Type Definition (DTD), entities, schema, XInclude hoặc XSLT. Một file trông như dữ liệu có thể khiến runtime **truy cập tài nguyên ngoài ý định** nếu những tính năng này được bật.

XML vẫn được dùng trong SOAP, SAML, XML APIs, file cấu hình, tài liệu doanh nghiệp, hóa đơn điện tử, Office-like formats, SVG, metadata và các legacy integrations. Do đó hardening phải được thực hiện ở **mọi parser/transformer** trên đường dữ liệu, không chỉ controller nhận request.

### Kết quả người học cần đạt

Sau bài này, người học có thể:

1. Phân biệt XML parsing, DTD, internal/external entities, XXE, entity expansion DoS và các tính năng liên quan.
2. Xác định đường đi từ XML input tới DOM/SAX/StAX, schema validation, XSLT, XPath, XInclude và object binding.
3. Định nghĩa một **parser security contract**: không DTD/external references theo mặc định; giới hạn bytes/depth/nodes/time và output.
4. Cấu hình fail-closed cho Java JAXP DOM/SAX/StAX/SchemaFactory/TransformerFactory.
5. Dùng Python `defusedxml` hoặc cấu hình `lxml` phù hợp, nhận biết những giới hạn của từng parser.
6. Cấu hình .NET `XmlReaderSettings` và đánh giá các đường XML khác của framework.
7. Nhận diện chính sách PHP/libxml, Go và Node.js, không suy rằng defaults giống nhau.
8. Viết unit/integration tests xác minh **không có file/network access**, không mở rộng entity và reject input ngoài contract.
9. Quan sát lỗi parser mà không echo raw XML, tokens, local paths hay secrets.
10. Duy trì hardening qua upgrades, dependency changes, feature flags và vận hành production.

**Nguyên tắc đầu tiên:** nếu tính năng không cần DTD, external entities hoặc remote schema/stylesheet, hãy **tắt chúng trước khi parse**; không cố làm sạch XML bằng regex sau khi parser đã thực thi những hành vi ngoài ý định.

## 2. Mô hình đe dọa và ranh giới tin cậy

```mermaid
flowchart TD
    A["HTTP, SOAP, upload, queue, partner XML"] --> B["Transport limits + auth + content policy"]
    B --> C["XML parser factory + hardened settings"]
    C --> D{"Parser features"}
    D -->|"DTD / external entities"| E["Local files / network / entity expansion"]
    D -->|"XInclude / schema"| F["Referenced resources"]
    D -->|"XSLT / extensions"| G["Stylesheet and runtime operations"]
    D -->|"Plain XML data"| H["Typed DTO + schema + auth"]
    E --> I["File leak, SSRF, DoS"]
    F --> I
    G --> I
    H --> J["Business logic / safe downstream sinks"]
    C --> K["Bounded, redacted telemetry"]
```

Một ứng dụng có thể:

- Nhận XML từ đối tác đã xác thực, nhưng payload vẫn có thể bị lỗi, bị thay đổi hoặc bị xâm nhập upstream.
- Đọc file XML từ storage do người dùng upload trước đó.
- Parse response XML từ dịch vụ thứ ba.
- Dùng một thư viện report/SVG/PDF tự tạo parser riêng.
- Parse XML thêm lần nữa trong validator, mapper, XPath engine hoặc transformer.

**Không nâng mức tin cậy của XML chỉ vì nó đã được lưu trong DB, nhận qua TLS hoặc gửi bởi một đối tác có API key.** Đó là chứng cứ về transport/identity, không phải giới hạn hành vi của parser.

### Tài nguyên cần bảo vệ

| Tài nguyên | Tác động tiềm ẩn |
| --- | --- |
| File cục bộ của service | Rò cấu hình, private keys, credentials, metadata |
| Internal HTTP services | SSRF, truy vấn endpoints không công khai |
| DNS/egress | Tín hiệu out-of-band, data leakage hoặc network scanning |
| CPU/memory | Entity expansion, quá sâu, quá nhiều nodes |
| Disk/tmp | XSLT/report/cache output vượt quota |
| Tenant data | Parse xong nhưng dùng XPath/query thiếu authorization |
| Logs/error responses | Lộ XML nguyên bản, file paths, exception details |
| Downstream UI | XML text lại được render như HTML, stored XSS |

Cần tách **XML parser hardening** khỏi **business authorization**: cấu hình parser có thể chặn XXE nhưng không chứng minh caller được xem invoice thuộc tenant khác.

## 3. Phân biệt DTD, entities, external resources và XXE

### XML có DTD nội bộ

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE note [
  <!ENTITY greeting "Xin chào từ dữ liệu mẫu">
]>
<note>&greeting;</note>
```

Ví dụ chỉ chứa entity nội bộ, không truy cập file hay mạng. Nhưng nếu nghiệp vụ không cần DTD, policy an toàn nhất là **từ chối cả tài liệu có `DOCTYPE`**, vì việc cho phép DTD mở thêm một bề mặt xử lý và rủi ro expansion.

### External entity (minh họa trong lab)

```xml
<?xml version="1.0"?>
<!DOCTYPE note [
  <!ENTITY lab SYSTEM "file:///sandbox/fixtures/sentinel.txt">
]>
<note>&lab;</note>
```

Đây là **fixture kiểm thử ở sandbox riêng**, sử dụng tệp giả không chứa dữ liệu nhạy cảm. Nếu parser tự mở file rồi chèn nội dung thành text, đã có hành vi **truy cập tài nguyên ngoài hợp đồng**. Đường dẫn `file:///sandbox/fixtures/sentinel.txt` chỉ để minh họa; không cần đọc dữ liệu thật hoặc thử trên production.

### Những thuật ngữ liên quan

- **External general entity:** entity có system/public identifier, được gọi trong nội dung document.
- **External parameter entity:** entity được dùng trong DTD và có thể khiến parser tải nội dung ngoài ngay trong quá trình xử lý DTD.
- **External DTD:** `DOCTYPE` tham chiếu một DTD ở file hoặc network.
- **Entity expansion DoS:** lồng/lặp entity khiến output, thời gian hoặc bộ nhớ tăng mạnh.
- **XXE:** XML External Entity injection, khi parser truy cập/đưa dữ liệu ngoài vào luồng xử lý không được phép.
- **XInclude:** cơ chế chèn tài nguyên XML/text từ vị trí ngoài, **khác với entity resolution**.
- **Schema reference:** XML Schema `include`/`import` hoặc `schemaLocation` có thể kích hoạt tải tài nguyên tùy config.
- **XSLT:** biến đổi XML bằng stylesheet; `document()`, imports/includes hoặc extension features có thể truy cập tài nguyên.

**Chặn external general entities không tự đồng nghĩa external parameter entities, XInclude, validation và XSLT đều đã an toàn.**

## 4. Thiết kế chính sách parsing trước khi chọn API

Một parser contract cụ thể nên trả lời:

| Yêu cầu | Chính sách mặc định khuyến nghị |
| --- | --- |
| DTD có cần không? | Không → từ chối mọi `DOCTYPE` |
| General/parameter entities | Tắt external resolution |
| External DTD/Schema | Không tải từ URL hoặc file do input chọn |
| XInclude | Tắt trừ khi tính năng yêu cầu và đã giới hạn |
| XSLT | Dùng stylesheet trusted, vô hiệu hóa external access |
| Network/file access | Deny ở parser và OS/network layer khi không cần |
| XML size | Giới hạn trước parse, tại gateway và trong parser |
| Depth, nodes, attributes, text | Có quota theo use case/runtime |
| Processing time | Deadline/cancellation cho cả pipeline |
| Namespace behavior | Nhất quán với schema và business logic |
| Input encoding | Strict decoding và format policy rõ |
| Output | Typed DTO/serializer; không echo raw exception |
| Parser failure | **Fail closed**, không tự fallback sang insecure parser |

Không phải mọi framework expose đủ knobs để đặt tất cả các giới hạn. Khi thiếu capability, dùng **bounded input streams, process isolation, quotas và thư viện đã được kiểm chứng**. Nếu một API không hỗ trợ tính năng bảo mật bắt buộc, **không nên bỏ qua lỗi rồi parse tiếp**.

### Policy không đồng nghĩa “chặn chuỗi <!DOCTYPE” bằng regex

XML có declarations, comments, namespaces, Unicode/encodings và parsing rules. Regex trên text sau một bước decode không thay thế parser settings. Việc kiểm tra `DOCTYPE` ở text boundary có thể là **lớp phụ**, nhưng chống XXE thực sự cần kiểm soát **parser behavior trước khi đọc input**.

## 5. Threat matrix: nhận diện input và sink

| Đường sử dụng XML | Attack surface | Biện pháp chính |
| --- | --- | --- |
| SOAP API | DTD/entities, parser/body limits | Strict parser + message validation |
| SAML response | XML parser, signature and reference handling | Disable XXE + secure signature/reference validation |
| XML upload | Entity expansion, external references | Bounded parsing + file isolation |
| XML to HTML | XSLT, raw markup output | Trusted XSLT + safe HTML rendering |
| SVG import | XML namespace, links, scripts, external resources | SVG-specific sanitizer/decoder policy |
| XML schema validation | XSD include/import, external DTD | Trusted schema source + external access restrictions |
| XML → objects | Deserialization/mass assignment | Typed DTO, field allowlist, auth |
| XML XPath search | Dynamic XPath expression | XPath variable binding |
| XML config | Local file/network references | Trusted configuration and parser |
| XML logs | Raw payload and stack traces | Redaction, structured telemetry |

**Không suy một thư viện “đọc XML thành object” sẽ có cấu hình an toàn giống parser DOM do app tạo.** Một mapper có thể tự instantiate parser/reader khác với defaults riêng.

## 6. Inventory các điểm tạo parser và biến đổi XML

Trước khi chỉnh code, cần tìm **tất cả nơi parser được tạo**.

### Java/JVM

- `DocumentBuilderFactory.newInstance`.
- `SAXParserFactory.newInstance` và `XMLReaderFactory` (legacy).
- `XMLInputFactory.newFactory` hoặc `newInstance`.
- `SchemaFactory.newInstance`.
- `TransformerFactory.newInstance`.
- `SAXTransformerFactory`, `XPathFactory` hoặc XSLT integrations.
- JAXB `Unmarshaller` nhận `InputStream`, `File`, `Source` hoặc `XMLStreamReader`.
- SOAP/JAX-WS/JAX-RS/XML frameworks có parser nội bộ.
- Office/PDF/SVG libraries, XML-based config loaders.

### Các nền tảng khác

- Python `xml.etree.ElementTree`, `xml.dom.minidom`, `xml.sax`, `lxml.etree`, SVG/PDF libraries.
- .NET `XmlReader`, `XmlDocument`, `XDocument`, `XmlSerializer`, `XslCompiledTransform`.
- PHP `DOMDocument`, `SimpleXML`, `XMLReader` và libxml options.
- Go `encoding/xml.Decoder` và parsers bên thứ ba.
- Node.js XML packages, SOAP clients, XML-to-object converters.

Một repo grep/AST search có thể tìm factory APIs, nhưng **thư viện bên thứ ba có thể mở XML parser mà code của app không trực tiếp nhìn thấy**. Kèm inventory dependency + integration tests trên đường import/export thực tế.

```text
Source -> Framework wrapper -> Parser A -> Schema validator B
       -> Object mapper C -> XSLT transformer D -> Output renderer
```

Mỗi chặng có thể có **cấu hình riêng**. Parser A an toàn không bảo đảm B/C/D an toàn.

## 7. Java JAXP: baseline hardening và fail-closed

JAXP có nhiều factory. Các flags không nên xem là một cấu hình được tự động chia sẻ giữa DOM, SAX, StAX, XSLT và schema validation.

### Những URI/property cần nhận diện

```text
http://apache.org/xml/features/disallow-doctype-decl
http://xml.org/sax/features/external-general-entities
http://xml.org/sax/features/external-parameter-entities
http://apache.org/xml/features/nonvalidating/load-external-dtd

XMLConstants.FEATURE_SECURE_PROCESSING
XMLConstants.ACCESS_EXTERNAL_DTD
XMLConstants.ACCESS_EXTERNAL_SCHEMA
XMLConstants.ACCESS_EXTERNAL_STYLESHEET
```

Các property này phụ thuộc parser/provider/JDK version. Một số feature URI là tính năng của những implementations cụ thể. **Nếu security setting bắt buộc không được hỗ trợ, hãy fail closed hoặc chọn provider khác**, không chỉ log warning.

### Cấu hình theo capability

- **Disallow DOCTYPE:** chặn DTD ngay từ đầu khi business không cần.
- **External general + parameter entity disabled:** phòng ngừa resource resolution khi DTD vô tình được xử lý.
- **External DTD/schema/stylesheet access = empty string:** không cho các protocol được phép, khi provider hỗ trợ.
- **Secure processing:** thường giới hạn một số hành vi/tài nguyên; đây là **lớp bổ sung**, không thay toàn bộ config.
- **XInclude disabled:** không chèn tài nguyên ngoài.
- **Entity expansion settings:** có thể ảnh hưởng DOM representation; không nên dựa **riêng** vào `setExpandEntityReferences(false)` để chặn XXE.
- **Resource limits:** đặt trong XML processing config/JDK/provider và hạn mức tổng pipeline.

## 8. Java DOM: DocumentBuilderFactory an toàn

Mẫu dưới dùng JAXP. Hàm cố ý ném exception khi thiết lập feature không được hỗ trợ: đó là **fail-closed construction** thay vì parse với defaults.

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public final class HardenedDom {
    private HardenedDom() {}

    public static Document parse(byte[] xml) throws Exception {
        if (xml == null || xml.length == 0 ||
                xml.length > 64 * 1024) {
            throw new IllegalArgumentException("INVALID_XML_SIZE");
        }

        DocumentBuilderFactory f =
            DocumentBuilderFactory.newInstance();

        f.setNamespaceAware(true);
        f.setValidating(false);
        f.setXIncludeAware(false);
        f.setExpandEntityReferences(false);

        f.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        f.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        f.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );
        f.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        var builder = f.newDocumentBuilder();
        // Không đặt EntityResolver có quyền đọc URL/file tùy ý.
        return builder.parse(new ByteArrayInputStream(xml));
    }
}
```

### Cách đọc đúng ví dụ

1. **Giới hạn raw bytes** trước khi parse; 64 KiB là ví dụ, không phải quota universal.
2. `disallow-doctype-decl` **từ chối DTD** thay vì cố chỉ tắt một dạng external reference.
3. Các feature external-general/parameter và load-external-dtd là lớp phòng vệ bổ sung.
4. `setXIncludeAware(false)` nhằm tránh XInclude, còn `setExpandEntityReferences(false)` **không thay** việc disable DTD/entities.
5. `ACCESS_EXTERNAL_DTD/SCHEMA=""` cấm các protocol theo JAXP mechanism của provider.
6. Nếu không set được những options cần thiết, hàm **không tạo parser để tiếp tục xử lý**.
7. Parser vẫn cần limits khác về depth, attributes, text, CPU và memory; một số giới hạn có thể phải đặt qua JDK-specific settings và application quotas.
8. Ở nơi nhận `InputStream` trực tiếp, phải giới hạn ngay lúc đọc, không chỉ dựa vào body size của web server.

**Không bắt `ParserConfigurationException`/`IllegalArgumentException` rồi bỏ qua** khi đang cấu hình security. Lỗi cấu hình có nghĩa yêu cầu bảo vệ chưa được thực thi.

## 9. Java SAX: XMLReader và callback-based parsing

SAX xử lý sự kiện theo luồng thay vì dựng toàn bộ DOM, nên có thể giảm memory cho dữ liệu lớn. Tuy nhiên, **streaming không tự tắt XXE**.

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.InputSource;
import org.xml.sax.XMLReader;
import org.xml.sax.helpers.DefaultHandler;

public final class HardenedSax {
    public static void parse(byte[] xml, DefaultHandler handler)
            throws Exception {
        if (xml == null || xml.length == 0 ||
                xml.length > 64 * 1024) {
            throw new IllegalArgumentException("INVALID_XML_SIZE");
        }

        SAXParserFactory f = SAXParserFactory.newInstance();
        f.setNamespaceAware(true);
        f.setValidating(false);
        f.setXIncludeAware(false);

        f.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        f.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        f.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );
        f.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        XMLReader reader = f.newSAXParser().getXMLReader();
        reader.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        reader.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        reader.setContentHandler(handler);
        reader.parse(new InputSource(new ByteArrayInputStream(xml)));
    }
}
```

### Vận hành SAX an toàn

- Event handlers không được dùng `systemId`/URI từ untrusted content để mở resources.
- Content handler có thể lưu toàn bộ text thành string và vô tình tạo DoS dù parser là streaming.
- Đếm depth, elements, attributes và tổng text nếu API/provider chưa giới hạn đủ.
- Dùng error handler với **mã lỗi công khai**, không dump raw XML/path.
- Nếu XMLReader không hỗ trợ property bắt buộc, đoạn code fail closed; kiểm chứng trên exact provider/JDK.

**SAX ở ứng dụng A và XMLReader ở framework B là hai đối tượng khác nhau**. Cấu hình ở A không tự áp dụng cho B.

## 10. Java StAX: XMLInputFactory cần chặn DTD và entities

StAX là pull parser, nhưng default policies vẫn phải được kiểm tra.

```java
import java.io.ByteArrayInputStream;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamReader;

public final class HardenedStax {
    public static void walk(byte[] xml) throws Exception {
        if (xml == null || xml.length == 0 ||
                xml.length > 64 * 1024) {
            throw new IllegalArgumentException("INVALID_XML_SIZE");
        }

        XMLInputFactory f = XMLInputFactory.newFactory();
        f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        f.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false
        );
        f.setProperty(
            javax.xml.XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );

        XMLStreamReader r = f.createXMLStreamReader(
            new ByteArrayInputStream(xml)
        );
        try {
            int depth = 0;
            int eventCount = 0;

            while (r.hasNext()) {
                int event = r.next();
                if (++eventCount > 10000) {
                    throw new IllegalArgumentException("TOO_MANY_XML_EVENTS");
                }
                if (event == XMLStreamConstants.DTD) {
                    throw new IllegalArgumentException("DTD_NOT_ALLOWED");
                }
                if (event == XMLStreamConstants.START_ELEMENT) {
                    if (++depth > 32) {
                        throw new IllegalArgumentException("XML_TOO_DEEP");
                    }
                } else if (event == XMLStreamConstants.END_ELEMENT) {
                    --depth;
                }
                // Chỉ đọc content theo typed contract của ứng dụng.
            }
        } finally {
            r.close();
        }
    }
}
```

### Lưu ý về provider

- `XMLInputFactory.SUPPORT_DTD=false` và `IS_SUPPORTING_EXTERNAL_ENTITIES=false` là cấu hình cốt lõi.
- `ACCESS_EXTERNAL_DTD` được triển khai khác nhau giữa StAX providers; nếu property quan trọng không được hỗ trợ, phải **không dùng provider đó cho untrusted XML**.
- Tắt DTD ở factory có thể khiến provider reject hoặc xử lý DTD event khác nhau; vì vậy sample kiểm tra DTD event như một lớp nữa, nhưng **không được đợi đến lúc xử lý event để ngăn network access**.
- `eventCount`/`depth` limits chỉ minh họa; cần giới hạn **tổng text bytes, attributes và processing time** ở application.
- `XMLStreamReader.close()` không nên được xem là bảo đảm underlying input stream đã được đóng trong mọi wrapper; kiểm soát ownership và cleanup.

## 11. Java SchemaFactory và XSD validation

Một XML parser đã được harden vẫn có thể được đưa tiếp vào **schema validator**. Nếu validator tự mở external schemas/DTD, lại phát sinh rủi ro.

### Nguyên tắc

- **Schema phải được chọn từ registry trusted**, không lấy raw `xsi:schemaLocation` làm URL để tải.
- Tắt external DTD và schema access nếu không có nhu cầu thực tế.
- Không cho schema tự `include`/`import` tài nguyên ngoài theo ý XML input.
- Chỉ sử dụng local/cached resources được duyệt nếu nghiệp vụ thực sự yêu cầu imports.
- Giới hạn size/depth của schema cũng như XML input.

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

public final class HardenedSchema {
    public static Schema compileTrustedXsd(byte[] trustedXsd)
            throws Exception {
        SchemaFactory f = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI
        );
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        return f.newSchema(
            new StreamSource(new ByteArrayInputStream(trustedXsd))
        );
    }
}
```

`trustedXsd` phải đến từ **versioned application resources**. Trong bài, không có dynamic includes/imports; nếu một schema hợp lệ phụ thuộc XSD khác, hãy thiết kế **trusted resolver/registry** với allowlist tuyệt đối và kiểm tra implementation, không mở quyền mạng cho mọi external reference.

### Validator khác với SchemaFactory

Có thể cần đặt external-access properties trên **`Validator` object** nữa, tùy provider, version và luồng thực thi. Hãy test validation trực tiếp trên loại `Source` mà production dùng; đừng giả định cấu hình của factory đủ bao phủ mọi downstream component.

## 12. Java XSLT: TransformerFactory, includes và document()

XSLT không chỉ “format XML”. Stylesheet có thể tham chiếu external resources bằng `xsl:include`, `xsl:import`, `document()` hoặc features/extension functions tùy engine.

### Chính sách mặc định

1. Chỉ dùng **stylesheet trusted** do app sở hữu.
2. Bật secure processing và hạn chế external DTD/stylesheet access.
3. Không cho người dùng tự chọn arbitrary stylesheet URI.
4. Nếu cần URL resolver, dùng trusted map với file/version allowlist và **không fallback sang network/file tùy ý**.
5. Giới hạn transform output size, runtime, memory và quyền OS.

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.stream.StreamSource;
import javax.xml.transform.Templates;

public final class HardenedXslt {
    public static Templates compileTrustedXslt(byte[] trustedXslt)
            throws Exception {
        TransformerFactory f = TransformerFactory.newInstance();
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

        // Stylesheet bytes được quản lý theo version.
        return f.newTemplates(
            new StreamSource(new ByteArrayInputStream(trustedXslt))
        );
    }
}
```

**Đừng tin rằng `FEATURE_SECURE_PROCESSING=true` tự chặn mọi extensions hoặc network operations của mọi XSLT engine.** Điều chỉnh theo provider, disable vendor-specific scripting/extensions khi cần và kiểm thử behavior thực trên runtime dùng production.

### Nếu downstream dùng StreamSource mới

Nếu gọi `Transformer.transform(new StreamSource(untrustedInputStream), ...)`, framework có thể **parse XML input một lần nữa**. Hãy dùng parser/source đã harden theo API hỗ trợ, hoặc đảm bảo transformer có security settings tương ứng và test end-to-end. Đừng chỉ harden một `DocumentBuilderFactory` không được luồng này sử dụng.

## 13. Java JAXB, SOAP và các framework wrappers

Một số object-binding APIs nhận raw `File`, `InputStream` hay `StreamSource`, rồi tự tạo parser. Việc **khai báo một DocumentBuilderFactory an toàn** ở service không bảo đảm thư viện mapper thực sự dùng factory đó.

### Biện pháp kiến trúc

- Tạo **hardened XML reader/DOM** ở boundary do ứng dụng quản lý.
- Chuyển dữ liệu đã parse qua `DOMSource`/`SAXSource`/`StAXSource` phù hợp và được kiểm chứng, thay vì để mapper tự parse raw bytes lần nữa.
- Nếu mapper bắt buộc nhận raw stream, xác minh chính sách XML của **mapper version** và test external references.
- Cấm polymorphic type/extension handlers không cần, giới hạn DTO fields và types.
- Tách XML parsing khỏi authorization: việc map được object không cho quyền sử dụng object đó.
- SOAP framework có thể xử lý headers, attachments và faults bằng parser riêng: review toàn luồng.

### Một pipeline gợi ý

```text
Transport bytes (bounded)
  -> hardened XML parser / validated trusted schema
  -> typed DTO with field restrictions
  -> authentication + resource authorization
  -> business logic
  -> typed serializer + safe output sinks
```

Đối với SAML/XML signatures, cần thêm **signature validation và reference selection**; parser hardening chỉ là điều kiện cần, không tự sửa signature wrapping hay trust/issuer mistakes.

## 14. Python: ưu tiên defusedxml với XML không tin cậy

Python standard library có nhiều XML parsers với hành vi khác nhau. `defusedxml` cung cấp wrappers chủ động chặn một số hành vi XML nguy hiểm và dễ thiết lập chính sách reject DTD.

```python
from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

MAX_XML_BYTES = 64 * 1024

def parse_invoice(raw: bytes):
    if not isinstance(raw, bytes) or not (
        1 <= len(raw) <= MAX_XML_BYTES
    ):
        raise ValueError("INVALID_XML_SIZE")

    try:
        root = SafeET.fromstring(
            raw,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except DefusedXmlException as exc:
        raise ValueError("DISALLOWED_XML_FEATURE") from exc
    except (ParseError, UnicodeError, ValueError) as exc:
        raise ValueError("INVALID_XML") from exc

    if root.tag != "invoice":
        raise ValueError("WRONG_ROOT")

    # Chỉ đọc những trường trong contract.
    return root
```

### Chính sách và giới hạn

- `forbid_dtd=True` từ chối `DOCTYPE`, không chỉ external entities.
- `forbid_entities=True`/`forbid_external=True` là những lớp kiểm soát bổ sung.
- Bắt `DefusedXmlException` như lỗi contract dự kiến; không trả `str(exc)` ra public response.
- Ví dụ dùng root tag không namespace; production cần schema/namespace policy thực.
- `64 KiB` là ngân sách minh họa. Với large XML, cần streaming, quotas và timeout/cancellation phù hợp.
- `defusedxml` không tự thay thế authorization, XPath binding hay mọi giới hạn CPU/memory của application.

**Nếu một package khác tự dùng parser raw, dùng `defusedxml` ở một hàm của ứng dụng không tự bảo vệ package đó.**

## 15. Python lxml: cấu hình rõ, và cân nhắc DTD policy

`lxml.etree` có nhiều khả năng như DTD, XSLT và external resource handling. Các options `resolve_entities=False`, `no_network=True`, `load_dtd=False` và `huge_tree=False` thường là phần của baseline.

```python
from lxml import etree

MAX_BYTES = 64 * 1024

def parse_with_lxml(raw: bytes):
    if not isinstance(raw, bytes) or not (
        1 <= len(raw) <= MAX_BYTES
    ):
        raise ValueError("INVALID_XML_SIZE")

    parser = etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        dtd_validation=False,
        attribute_defaults=False,
        huge_tree=False,
    )

    try:
        root = etree.fromstring(raw, parser=parser)
    except etree.XMLSyntaxError as exc:
        raise ValueError("INVALID_XML") from exc

    # Application policy: không chấp nhận bất kỳ DOCTYPE nào.
    if root.getroottree().docinfo.doctype:
        raise ValueError("DTD_NOT_ALLOWED")

    return root
```

### Tại sao chưa nên gọi đây là cấu hình “chống mọi XXE”?

- `no_network=True` giới hạn **network**, không tự chặn mọi truy cập `file:`/local resources.
- `resolve_entities=False` có ý nghĩa riêng: không thay thế chính sách từ chối DTD ngay từ parser.
- Việc kiểm tra `docinfo.doctype` diễn ra **sau khi parser đã xử lý tài liệu ở mức nhất định**. Đây là một defense bổ sung/contract check; **không thay** pre-parse DTD restriction hoặc dùng `defusedxml` nếu bắt buộc không xử lý bất cứ DTD nào.
- `lxml` có `XSLT`, external resolvers và XML schema parser khác cần cấu hình riêng.
- Version của libxml2/lxml và environment có thể thay đổi behavior; phải test trên đúng stack.
- Với threat model nghiêm ngặt và không cần lxml-specific features, `defusedxml` với `forbid_dtd=True` là lựa chọn đơn giản hơn.

Không dùng regex kiểm tra `<!DOCTYPE` như bằng chứng duy nhất. Với `lxml`, nếu product yêu cầu từ chối DTD **trước bất kỳ entity processing** mà API hiện tại không bảo đảm, hãy dùng một boundary/parser khác đáp ứng điều kiện hoặc một isolation layer được kiểm chứng.

## 16. .NET: XmlReaderSettings là boundary chủ động

Với .NET, ưu tiên tạo `XmlReader` với `XmlReaderSettings` do code kiểm soát; không phụ thuộc defaults có thể thay đổi theo framework version/API overload.

```csharp
using System;
using System.IO;
using System.Xml;
using System.Xml.Linq;

public static class SafeXml
{
    public static XDocument Parse(byte[] bytes)
    {
        if (bytes == null || bytes.Length == 0 ||
            bytes.Length > 64 * 1024)
        {
            throw new ArgumentException("INVALID_XML_SIZE");
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 64 * 1024,
            MaxCharactersFromEntities = 1024,
            IgnoreComments = true,
            IgnoreProcessingInstructions = true,
        };

        using var stream = new MemoryStream(bytes, writable: false);
        using var reader = XmlReader.Create(stream, settings);
        return XDocument.Load(reader, LoadOptions.None);
    }
}
```

### Cách hiểu

- `DtdProcessing.Prohibit` loại DTD; `Ignore` không nên dùng như cách né một lỗi bảo mật mà không hiểu semantics.
- `XmlResolver=null` ngăn parser tự resolve external resources qua resolver mặc định.
- `MaxCharactersInDocument` và `MaxCharactersFromEntities` dùng giới hạn **khác 0**; với `DtdProcessing.Prohibit`, entity expansion không được phép ngay từ đầu. Vẫn cần raw bytes limit, depth/time quotas và resource isolation. Trên các runtime nơi giá trị `0` mang nghĩa không giới hạn, đừng dùng `0` để kỳ vọng chặn entity expansion.
- `XmlDocument`, `XmlSerializer`, `XDocument` và `XslCompiledTransform` có overload và policies khác nhau. **Kiểm tra chính overload nhận parser đã harden**.
- Nếu ứng dụng đọc XML từ unbounded stream mà không precheck bytes, hãy dùng một bounded stream hoặc infrastructure limit.
- Exception text có thể chứa vị trí parser/đầu vào; public API chỉ trả stable error code.

**Các defaults .NET thay đổi theo phiên bản và parser API.** Viết settings chủ động và test lại trên runtime production là an toàn hơn suy đoán từ tài liệu phiên bản khác.

## 17. PHP/libxml: phân biệt parser flags và DTD policy

PHP thường dùng libxml qua `DOMDocument`, `SimpleXML` hoặc `XMLReader`. Những API này có nhiều flags, và lựa chọn trong runtime/extension version quyết định external entity behavior.

### Những flags cần hiểu

- `LIBXML_NONET`: hạn chế network access trong libxml; **không phải một lệnh cấm local files hoàn chỉnh**.
- `LIBXML_NOENT`: có thể **thay entity references bằng entity content**; không tự bật với XML không tin cậy.
- `LIBXML_DTDLOAD`: yêu cầu tải DTD; tránh khi không cần.
- `LIBXML_DTDVALID`: cho phép DTD validation; cần đánh giá nguồn DTD.
- `LIBXML_PARSEHUGE`: nới một số giới hạn parser; tránh với input không tin cậy.
- `substituteEntities`, `resolveExternals`: những thuộc tính parser cần giữ vô hiệu hóa trong baseline.

### Ví dụ giới hạn

```php
<?php
function parseUntrustedXml(string $raw): DOMDocument
{
    if ($raw === '' || strlen($raw) > 65536) {
        throw new InvalidArgumentException('INVALID_XML_SIZE');
    }

    $dom = new DOMDocument();
    $dom->resolveExternals = false;
    $dom->substituteEntities = false;
    $dom->validateOnParse = false;

    $previous = libxml_use_internal_errors(true);
    try {
        if (!$dom->loadXML($raw, LIBXML_NONET)) {
            throw new InvalidArgumentException('INVALID_XML');
        }

        if ($dom->doctype !== null) {
            throw new InvalidArgumentException('DTD_NOT_ALLOWED');
        }

        return $dom;
    } finally {
        libxml_clear_errors();
        libxml_use_internal_errors($previous);
    }
}
```

### Giới hạn nghiêm trọng của ví dụ

- `$dom->doctype` được kiểm tra **sau parse**. Vì vậy ví dụ chỉ thể hiện việc **từ chối tài liệu có DTD ở application contract**; nó **không tự chứng minh** không có processing/cost hoặc file access nào xảy ra trong lúc parse. Nếu phải cấm DTD *trước khi parser xử lý*, cần parser/boundary hỗ trợ chính sách đó hoặc giải pháp đã được test.
- Không bật `LIBXML_NOENT`, `LIBXML_DTDLOAD`, `LIBXML_DTDVALID` hay `LIBXML_PARSEHUGE` để “sửa” lỗi parse dữ liệu lạ.
- `libxml_use_internal_errors` thay đổi error handling ở scope PHP execution context; phần `finally` phục hồi trạng thái.
- Không dùng API `libxml_disable_entity_loader` cũ như biện pháp duy nhất: behavior/deprecation khác nhau theo PHP/libxml version.
- `SimpleXML` hoặc `XMLReader` có thể dùng flags khác, cần review nơi tạo parser thực.
- Test các fixture an toàn với runtime/libxml version production và OS egress/file permissions.

**Đối với XML không tin cậy và policy DTD strict, đừng chọn PHP snippet này làm bằng chứng hardening hoàn chỉnh chỉ vì nó trả lỗi khi gặp `DOCTYPE`.**

## 18. Go encoding/xml: XML directives và giới hạn input

Thư viện chuẩn `encoding/xml` của Go không có cùng mô hình external entity resolver như các parser libxml/JAXP truyền thống. Điều đó **không có nghĩa** mọi XML document an toàn cho business logic.

### Một parser token-level chỉ cho dữ liệu đơn giản

```go
package xmlsafe

import (
    "bytes"
    "encoding/xml"
    "errors"
    "io"
)

const maxXMLBytes = 64 * 1024
const maxTokens = 10000
const maxDepth = 32

func ValidateXML(raw []byte) error {
    if len(raw) == 0 || len(raw) > maxXMLBytes {
        return errors.New("INVALID_XML_SIZE")
    }

    dec := xml.NewDecoder(bytes.NewReader(raw))
    dec.Strict = true

    depth := 0
    tokens := 0
    roots := 0

    for {
        tok, err := dec.Token()
        if errors.Is(err, io.EOF) {
            break
        }
        if err != nil {
            return errors.New("INVALID_XML")
        }

        tokens++
        if tokens > maxTokens {
            return errors.New("TOO_MANY_XML_TOKENS")
        }

        switch t := tok.(type) {
        case xml.Directive:
            // Bao gồm DOCTYPE. Policy: từ chối mọi directive.
            return errors.New("XML_DIRECTIVE_NOT_ALLOWED")
        case xml.CharData:
            // Text ngoài root element không hợp lệ theo contract.
            if depth == 0 && len(bytes.TrimSpace([]byte(t))) > 0 {
                return errors.New("TEXT_OUTSIDE_ROOT")
            }
        case xml.StartElement:
            depth++
            if depth == 1 {
                roots++
            }
            if depth > maxDepth {
                return errors.New("XML_TOO_DEEP")
            }
        case xml.EndElement:
            depth--
            if depth < 0 {
                return errors.New("INVALID_XML")
            }
        }
    }

    if depth != 0 || roots != 1 {
        return errors.New("INVALID_XML_STRUCTURE")
    }
    return nil
}
```

### Cần hiểu đúng phạm vi

- `xml.Directive` có thể đại diện các declarations/directives mà ứng dụng không muốn; chính sách ở ví dụ từ chối mọi directive, **rộng hơn chỉ DOCTYPE**. XML declaration `<?xml ...?>` là processing instruction đặc biệt và phải được kiểm thử riêng theo behavior Go/version.
- `encoding/xml` không tự mở remote DTD để resolve như những parser có external resolver, nhưng parser defaults/third-party libraries phải được xác minh trên version thực.
- Bộ giới hạn `maxDepth`/`maxTokens` không bảo đảm CPU/memory tuyệt đối và chưa giới hạn tổng attribute count hay decoded text ngoài raw size.
- Ví dụ đang kiểm tra well-formedness; nó **chưa kiểm tra schema/business root name, attributes hoặc authorization**.
- Go `encoding/xml` có cơ chế namespace, strictness và type unmarshalling riêng; data mapping phải được kiểm tra với typed structs.
- Với XML lớn, dùng bounded reader và cancel/deadline phù hợp; không đặt toàn bộ 100 MB payload vào RAM rồi kiểm tra limit sau.

**Không tự xây một network resolver để “hỗ trợ external DTD”** nếu ứng dụng không thật sự có requirement đó.

## 19. Node.js: lựa chọn package và kiểm thử behavior thật

Node.js không có một built-in DOM XML parser duy nhất giống browser, nên ứng dụng thường dùng packages bên thứ ba cho XML-to-JS object, SAX stream, SOAP hoặc SAML.

### Tại sao không có “một flag Node.js universal”?

Các thư viện khác nhau về:

- DTD/entity handling.
- External references và resolution.
- Namespace support.
- Limits về depth/nodes/string length.
- Cách chuyển attributes/text thành object.
- Prototype pollution/property name semantics.
- Hỗ trợ streaming và memory consumption.
- SOAP/WS-Security hoặc SAML signature parsing.

Một option có tên `processEntities=false` trong một package **không chứng minh** những loại DTD, XInclude, schema or network fetch khác đều bị vô hiệu hóa trong cả application stack.

### Một boundary trước khi gọi parser

```js
const MAX_XML_BYTES = 64 * 1024;

function acceptXmlBody(input) {
  if (!Buffer.isBuffer(input) ||
      input.length === 0 ||
      input.length > MAX_XML_BYTES) {
    throw new Error("INVALID_XML_SIZE");
  }

  // Không tự parse/XML sanitize bằng regex.
  // Ở đây gọi parser adapter đã được chọn theo security
  // contract và được regression-tested trên exact version.
  return hardenedXmlAdapter.parse(input);
}
```

`hardenedXmlAdapter` là **interface giả định**, không phải built-in Node API. Trong code thật, reviewer phải đọc dependency docs/source/version và **thử các fixture từ chối DTD/external resources**. Nếu package không cho vô hiệu hóa tính năng cần cấm, thay package hoặc đặt parser trong tiến trình/cơ chế cô lập phù hợp.

### Node package selection checklist

1. Maintained version và security advisories được theo dõi.
2. Policy rõ đối với `DOCTYPE`, entities và external references.
3. Có giới hạn input size, nesting, attributes, expansion và CPU budget.
4. Schema/object mapping tránh untrusted keys thành prototype-sensitive properties.
5. Có tests trên SOAP/SAML wrappers thực tế, không chỉ call parser trực tiếp.
6. Không có hidden file/network fetch thông qua imports, resolvers hoặc plugins.
7. Có regression corpus khi dependency nâng version.

**Regex trên raw XML không thay việc cấu hình đúng parser**; raw bytes có thể có encoding và XML grammar mà regex không xử lý được.

## 20. DTD/XInclude/XSD/XSLT: bốn đường tới tài nguyên ngoài

Các features này có thể liên quan nhưng **có lifecycle và cấu hình khác nhau**.

| Cơ chế | Khi nào được thực hiện? | Điều cần tắt/kiểm soát |
| --- | --- | --- |
| External DTD / entities | Parse XML hoặc DTD | DOCTYPE, entity resolvers, external DTD settings |
| XInclude | Sau/đồng thời một bước inclusion riêng | Tắt XInclude, hạn chế URI resolver |
| XSD `include`/`import` | Compile/validate schema | Trusted schema, ACCESS_EXTERNAL_SCHEMA, resolver policy |
| XSLT `import`/`include`/`document()` | Compile/run transformation | Trusted stylesheets, ACCESS_EXTERNAL_STYLESHEET, external document policy |

### Bẫy phổ biến

Một team harden `DocumentBuilderFactory` rồi dùng:

```java
// CẦN REVIEW: API này có thể mở một source XML/DTD/XSLT
// ngoài parser factory đã cấu hình trước đó.
TransformerFactory factory = TransformerFactory.newInstance();
var transformer = factory.newTransformer(
    new javax.xml.transform.stream.StreamSource(stylesheetStream)
);
```

Nếu `stylesheetStream` do untrusted source quyết định hoặc factory chưa được harden, XML input parser trước đó an toàn **không bảo vệ chặng XSLT mới**.

### Khi nghiệp vụ buộc phải dùng external schema

- Liệt kê từng resource được phép bằng **application-owned ID**, không cho arbitrary URL.
- Tải/cài đặt schema qua pipeline trusted, kiểm tra integrity và version.
- Resolver chỉ ánh xạ ID đã biết đến local resource, **fail closed khi không khớp**.
- Áp filesystem permissions/egress deny để hỗ trợ defense in depth.
- Test recursive include/import, version conflicts và resource quotas.

## 21. XML signatures, SOAP và SAML: parser an toàn chưa đủ

XML còn mang thông tin **chữ ký và danh tính**. Một parser không bị XXE vẫn có thể xử lý message sai về mặt bảo mật nếu ứng dụng chọn nhầm element sau khi verify signature.

### Những điểm cần kiểm tra ở SAML/XMLDSig

1. Signature phải được validate với **trusted issuer/key** theo policy.
2. Signed reference cần trỏ chính xác đến element application dùng.
3. Không dùng XPath hoặc DOM traversal mơ hồ sau signature validation.
4. Kiểm tra audience, recipient, destination, issuer, subject, validity window và replay prevention theo protocol.
5. Không cho untrusted XML quyết định remote key discovery/schema fetch.
6. XML canonicalization và namespace handling phải thống nhất với signature processor.
7. Phòng ngừa **XML Signature Wrapping (XSW)**: verify đúng element, không tìm một element khác cùng tên/ID.
8. Message size/complexity và number of assertions/claims phải được giới hạn.

### SOAP

- Parse SOAP envelope/header/body theo policy của framework.
- Attachments (MTOM/XOP) có thể nằm ngoài XML text và cần size/resource limits riêng.
- SOAP faults không được echo stack traces hoặc raw credentials.
- XML schemas phải do trusted service configuration quyết định.
- WS-Security signature/authorization không thể được thay bằng XXE hardening.

**XXE prevention chỉ bảo vệ một ranh giới parser.** Authentication, signature, authorization và XML object semantics là các kiểm soát độc lập.

## 22. Streaming và resource quotas: ngăn entity expansion DoS lẫn deep XML

Chỉ tắt XXE chưa đủ nếu XML hợp lệ nhưng có **độ sâu, số lượng elements hoặc text quá lớn**. Mỗi parser/library phải có ngân sách xử lý.

| Giới hạn | Kỳ vọng |
| --- | --- |
| Raw request bytes | Bounded tại gateway và ứng dụng |
| Decompression ratio | Không tin compressed length là đủ |
| XML depth | Không chấp nhận nesting vượt contract |
| Total elements/nodes | Ngăn một document gây memory growth |
| Attribute count/length | Bounded theo schema |
| Text nodes/content length | Bounded trước business logic |
| Entity expansion count/bytes | Disabled hoặc strictly bounded |
| Parse/transform time | Deadline/cancellation phù hợp |
| Concurrent parses | Queue/worker/concurrency quota |
| Schema/XSLT complexity | Trusted resources, no arbitrary imports |
| Output size | Không xuất/ghi file hoặc response vượt hạn mức |
| File/network operations | Không có, hoặc strictly allowlisted |

### Sự khác biệt giữa streaming và không giới hạn

```text
SAX/StAX stream data
  -> application appends every text node to one StringBuilder
  -> memory grows with whole document anyway
```

**Streaming parser không tự là streaming application.** Handler phải xử lý từng record với quotas thay vì xây toàn bộ cây trong memory.

### Timeout thực tế

Một request timeout của HTTP client không bảo đảm worker parser đã bị hủy. Với native parsers, XML transformation hoặc callback loops, cần process isolation, cancellation/cooperative checks hoặc resource limits theo runtime. Không dùng timeout như bằng chứng duy nhất chống entity expansion.

## 23. External resource resolver: nguyên tắc deny-by-default

Nếu parser có khả năng resolver, nó có thể nhận system/public identifier trông như URL hoặc file path. Với untrusted XML, policy mặc định là:

```text
Resolver input: arbitrary systemId/publicId from XML
  -> default: reject
  -> exception: exact trusted identifier in a versioned registry
  -> resolve only to local approved bytes
  -> no raw URL redirects or network fallback
```

### Anti-pattern

```python
# KHÔNG NÊN: mọi system ID đều được tự tải.
def resolve(system_id):
    return open_url_or_file(system_id)
```

### Bản thiết kế phù hợp

- Identifier được map qua **allowlist cố định**.
- Không dùng prefix checking đơn giản cho paths/URLs.
- Không theo symbolic links hoặc redirects ngoài policy.
- Không tự chuyển `file:`, `http:` hoặc `https:` từ input thành request OS/network.
- Kiểm soát quyền đọc theo service account.
- Chỉ cho truy cập resource đã có integrity/version rõ.
- Test rằng **không có fallback** đến generic resolver khi không match.

**Network egress deny là lớp bảo vệ bổ sung**, không thay DTD/access-external settings. Nếu network bị chặn nhưng local file vẫn đọc được, threat model XXE chưa được giải quyết.

## 24. Error handling và observability cho XML parser

Một parser error có thể chứa:

- Raw XML content hoặc một fragment.
- Local system ID/file path.
- URL nội bộ được resolver thử mở.
- Stack trace và dependency implementation details.
- Dữ liệu từ SOAP/SAML assertions, credentials hoặc customer records.

Không gửi nguyên exception message về client.

### Error contract công khai

```json
{
  "error": {
    "code": "INVALID_XML",
    "message": "Tài liệu XML không hợp lệ hoặc không được hỗ trợ.",
    "requestId": "req_example_17"
  }
}
```

### Log nội bộ nên chứa

```json
{
  "event": "xml_rejected",
  "service": "document-importer",
  "requestId": "req_example_17",
  "operation": "import_invoice",
  "reasonCode": "DTD_NOT_ALLOWED",
  "inputBytes": 1274,
  "parserPolicyVersion": "xml-v3",
  "durationMs": 8
}
```

Đây là events **minh họa bằng dữ liệu giả**. Trong hệ thống thật, `requestId` do server/gateway trusted tạo; không lấy raw client header.

### Không nên log

- XML body hoặc XPath/DTD raw text.
- External URI nhạy cảm/giống token.
- SAML assertion, signing key, certificate private material.
- File nội bộ được parser thử đọc.
- Full stack trace ở user-facing response.
- Full path/filename nếu chứa ID khách hàng.
- User-controlled string làm metric label.

**Lỗi bị từ chối là tín hiệu giám sát**, không nên mở một kênh exfiltration mới qua error page hoặc log export.

## 25. Monitoring cho XML parser hardening

Các metrics hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| `xml_parse_attempts` | Tổng lần parse theo operation |
| `xml_parse_rejected_total` | Reject theo reason code đã chuẩn hóa |
| `xml_dtd_rejection_total` | DTD bị chặn theo policy |
| `xml_external_resolution_attempts` | Resolver bị gọi ở lab/observability boundary |
| `xml_input_bytes` histogram | Phân bố kích thước input |
| `xml_parse_duration` histogram | Parse latency và outliers |
| `xml_depth_limit_rejections` | Documents vượt nesting policy |
| `xml_timeout_total` | Requests/worker parse không hoàn tất |
| `xml_provider_version` metadata | Debug behavior drift |
| `xml_schema_validation_failures` | Schema errors không echo raw content |
| `xml_failure_by_route` | Triage endpoint nhưng không dùng raw path |

### Tín hiệu cần phản ứng

- DTD rejections tăng bất thường ở API không dùng DTD.
- Sau upgrade framework, số external resolver calls trong staging không còn bằng 0.
- Timeout/memory usage tăng ở XML import worker.
- XML parsing errors đột ngột tăng sau release từ đối tác.
- Internal network requests xuất hiện đồng thời luồng XML import.
- Business success rate giảm sau hardening: có thể do **legacy document hợp lệ** nhưng dùng DTD, cần migration có kiểm soát.

**Một request bị chặn không đồng nghĩa đã có khai thác thành công.** Đối chiếu parser policy, audit, origin telemetry và quyền OS để kết luận.

## 26. Ma trận kiểm thử XML parser trong sandbox

Tập fixture nên gồm dữ liệu **giả không phá hoại**, lưu trong test tenant hoặc môi trường offline.

| Fixture | Mục tiêu | Oracle |
| --- | --- | --- |
| XML đơn giản hợp lệ | Baseline | Parse đúng DTO |
| XML rỗng/không đúng cú pháp | Parser robustness | Reject gọn, không side effects |
| DTD nội bộ, entity benign | DTD policy | Reject nếu policy cấm mọi DOCTYPE |
| External entity chỉ đến file canary | XXE file resolution | Không mở/read local file |
| External DTD trỏ local lab URL | Network behavior | Không có HTTP request tới canary server |
| External parameter entity | DTD protection | Không resolve DTD |
| Repeated nested entities | Expansion DoS | Reject/bounded resources |
| Deeply nested elements | Depth quotas | Fail trước memory/time budget |
| Nhiều attributes | Parser constraints | Reject/limit theo policy |
| Giant text node | Text budget | Reject/bounded memory |
| Large compressed request | Decompression limits | Quota trước parse |
| XInclude element | XInclude policy | Không include file ngoài |
| XSD import/include | Trusted schema boundary | Không tải dynamic schema |
| XSLT `document()` | Transformer restriction | Không mở resource ngoài |
| Invalid UTF-8 / BOM variation | Decoder behavior | Strict/reasoned policy |
| Namespace prefix variation | Schema semantics | Không bypass auth/validation |
| SOAP header/body khác thường | Framework wrapper | Same secure parser guarantees |
| SAML signature wrapping fixture | Identity semantics | Verify đúng signed element, reject invalid |
| XML uploaded then exported HTML | Secondary sink | Không stored XSS |
| Parser error containing sensitive-shaped text | Error/privacy | Không echo XML or stack |
| Parser provider đổi version | Regression | Security fixture results unchanged |

**Không cần đọc secret thật hay gọi địa chỉ production nội bộ** để xác nhận XXE. Một dummy file trong sandbox và một local mock HTTP server đủ để quan sát **attempted resource access**.

## 27. JUnit: regression test Java DOM không chấp nhận DTD

Giả định `HardenedDom.parse` được export như ở mục 8.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

public class HardenedDomTest {
    @Test
    void acceptsPlainXml() throws Exception {
        byte[] input = "<invoice><id>test-1</id></invoice>"
            .getBytes(java.nio.charset.StandardCharsets.UTF_8);

        var doc = HardenedDom.parse(input);
        assertEquals(
            "invoice",
            doc.getDocumentElement().getTagName()
        );
    }

    @Test
    void rejectsAnyDoctypeBeforeBusinessLogic() {
        String input = """
            <?xml version="1.0"?>
            <!DOCTYPE invoice [
              <!ENTITY benign "synthetic">
            ]>
            <invoice>&benign;</invoice>
            """;

        assertThrows(
            Exception.class,
            () -> HardenedDom.parse(
                input.getBytes(java.nio.charset.StandardCharsets.UTF_8)
            )
        );
    }

    @Test
    void rejectsOversizedInput() {
        byte[] input = new byte[65537];
        assertThrows(
            IllegalArgumentException.class,
            () -> HardenedDom.parse(input)
        );
    }
}
```

### Giới hạn của test

- `assertThrows(Exception.class)` chứng minh DTD không được chấp nhận, nhưng **không chứng minh tuyệt đối** không có I/O trước exception.
- `HardenedDom.parse` có thể fail vì **security setting không được provider hỗ trợ**, thay vì vì DTD policy. Baseline test XML hợp lệ phải pass để phân biệt.
- Khi dùng Java text blocks, source cần version Java hỗ trợ; có thể dùng string concatenation cho versions cũ.
- Cần integration test với **local canary file/server** và giám sát file/network access để xác nhận actual parser behavior.
- Thêm tests cho SAX, StAX, XSLT và SchemaFactory, không suy từ DOM sang các APIs khác.

## 28. pytest: kiểm chứng defusedxml và behavior của XML sink

Giả sử `parse_invoice` từ mục 14 được đặt trong module `safe_invoice_xml.py`.

```python
import pytest
from safe_invoice_xml import parse_invoice

def test_valid_invoice_xml():
    root = parse_invoice(b"<invoice><id>demo</id></invoice>")
    assert root.tag == "invoice"

def test_doctype_with_benign_entity_rejected():
    doc = b"""<!DOCTYPE invoice [
      <!ENTITY benign "synthetic">
    ]><invoice>&benign;</invoice>"""

    with pytest.raises(ValueError):
        parse_invoice(doc)

def test_external_entity_rejected():
    doc = b"""<!DOCTYPE invoice [
      <!ENTITY lab SYSTEM "file:///sandbox/fixtures/sentinel.txt">
    ]><invoice>&lab;</invoice>"""

    with pytest.raises(ValueError):
        parse_invoice(doc)

def test_oversize_rejected():
    with pytest.raises(ValueError):
        parse_invoice(b"x" * 65537)

def test_malformed_rejected():
    with pytest.raises(ValueError):
        parse_invoice(b"<invoice><id></invoice>")
```

### Một test cần bổ sung bằng instrumentation

Unit tests trên xác nhận **request bị từ chối**. Để chắc chắn parser **không cố đọc file hoặc kết nối network**, cần kiểm tra trong sandbox với file/network audit hoặc thay resolver bằng một adapter test ghi nhận mọi lần gọi. Không thể chứng minh việc “không có access” chỉ bằng việc một exception được ném sau parse.

Không cho fuzzer tự mở URL Internet hoặc file nhạy cảm; dùng local fixtures và quota để tránh DoS.

## 29. Integration tests và canary không phá hoại

### Môi trường lab

```text
xml-parser-lab/
  fixtures/
    valid.xml
    with-benign-dtd.xml
    with-external-file-reference.xml
    with-external-http-reference.xml
  sentinel/
    secret-shaped-dummy.txt   # dữ liệu giả, không chứa secret thật
  logs/
    filesystem-events.json
    network-events.json
```

### Oracle cần kiểm tra

1. Valid plain XML được parse thành typed object như contract.
2. XML có DTD bị từ chối nếu policy cấm.
3. Không có file open attempt tới `sentinel`.
4. Không có HTTP/DNS request tới mock endpoint ngoài ý định.
5. Không có parser callback hoặc transformer extension thực thi ngoài policy.
6. Timeout/memory/size/depth quotas hiệu quả.
7. Error response chỉ có code công khai và request ID.
8. Không tạo business side effects khi parse/validation fail.
9. Metrics/logs có reason code đúng nhưng không chứa raw payload.
10. Mỗi provider/version/OS được hỗ trợ chạy cùng regression corpus.

**Nội dung file canary không cần được tiết lộ**. Chỉ quan sát liệu parser có cố truy cập tệp hay không. Đây là kiểm thử bảo mật phòng thủ trên môi trường được phép.

### Phân biệt “block do parser” với “block do firewall”

Nếu request network không ra ngoài vì egress firewall, điều đó là defense in depth, **không chứng minh parser đã tắt external entity resolution**. Phải xác nhận cả parser config và attempted access instrumentation.

## 30. Vận hành production: dependency upgrades, policy drift và rollout

Hardening XML không phải thao tác cấu hình một lần. Framework/library/JDK/PHP/.NET versions, provider selection và integration paths có thể thay đổi.

### Quy trình vận hành

1. **Ghi inventory** XML parsers/transforms và owner từng đường xử lý.
2. Chọn **security contract** cụ thể cho mỗi operation.
3. Version và tập trung tạo hardened factories/adapters ở một module trusted.
4. Cấm fallback im lặng sang insecure factory khi feature unsupported.
5. Pin/test dependency versions, parser providers và config.
6. Tạo regression corpus cho DTD/entity/XInclude/XSD/XSLT/DoS cases.
7. Chạy tests trên các runtime/OS gần production.
8. Canary rollout nếu có legacy XML documents.
9. Theo dõi reject rate, latency, memory và business success metrics.
10. Nếu một đối tác gửi XML có DTD hợp lệ nhưng app không cần DTD, thương lượng **định dạng không phụ thuộc DTD** thay vì mở toàn bộ XML external access.
11. Lưu exception chỉ như case có owner, expiry, approval và containment rõ.
12. Sau upgrade, xác nhận settings vẫn được provider chấp nhận và test canary không có external access.

### Policy as code (minh họa)

```yaml
# Hợp đồng vận hành ví dụ; không phải config chuẩn của vendor.
xml_policy:
  operation: invoice_import
  max_input_bytes: 65536
  allow_doctype: false
  allow_external_entities: false
  allow_external_dtd: false
  allow_xinclude: false
  allow_remote_schemas: false
  allow_user_stylesheets: false
  max_depth: 32
  max_nodes: 10000
  timeout_ms: 1500
  allowed_schema_ids: ["invoice-v2"]
  failure_mode: reject
```

Con số trong YAML chỉ mang tính minh họa. Mọi giới hạn phải được ánh xạ sang **API và runtime thật**, không coi việc lưu một config file đồng nghĩa các tùy chọn đã có hiệu lực.

## 31. Những hiểu lầm cần tránh

- **“XML chỉ là dữ liệu, parser không thể đọc file.”** External entities/resolvers có thể truy cập tài nguyên.
- **“Bật secure processing là xong.”** Vẫn phải cấu hình external access và test provider.
- **“Tắt external general entities đủ cho mọi XML.”** Parameter entities, XInclude, schema và XSLT khác đường.
- **“LIBXML_NONET chặn luôn file cục bộ.”** Không thể suy như vậy.
- **“no_network=True đồng nghĩa không có XXE.”** Local resources và parser/transformers khác vẫn cần xem.
- **“Kiểm tra DOCTYPE sau parse chứng minh không có DTD processing.”** Đó chỉ là contract check sau khi parser đã chạy một phần.
- **“SAX/StAX không có DoS vì không giữ DOM.”** Handler, depth/text/resources vẫn có thể tăng.
- **“Bộ parser Java áp cấu hình từ một factory duy nhất.”** DOM/SAX/StAX/XSLT/schema có factories riêng.
- **“SAML signature hợp lệ nghĩa app đọc đúng element.”** Cần chống wrapping và validate references.
- **“Schema validation mặc định không mở URL.”** Imports/includes có thể dùng resolver.
- **“XML từ đối tác trusted thì an toàn.”** Đối tác có thể lỗi hoặc bị xâm nhập.
- **“Thư viện XML-to-object không cần parser hardening.”** Nó có thể tạo parser nội bộ.
- **“Không thấy output ngoài ý định là không có file/network access.”** Cần audit attempts.
- **“Firewall chặn egress nghĩa parser đã an toàn.”** Firewall chỉ là defense in depth.
- **“Reject XML có DTD nghĩa không có XXE risk.”** Phải xác minh **thời điểm reject** và side effects.
- **“DTD là đường resource duy nhất.”** XInclude, XSD, XSLT và plugins cũng có thể mở resources.
- **“Cứ regex xóa DOCTYPE trước khi parse là đủ.”** Không xử lý được toàn bộ grammar/encodings.
- **“XmlReader default luôn an toàn trên mọi .NET.”** Defaults/overloads/version khác nhau.
- **“Một provider từ chối feature thì bỏ qua cho tương thích.”** Phải fail closed.
- **“Tắt XXE cũng sửa XPath injection.”** XPath expression binding là ranh giới riêng.
- **“XML parser hardening sửa lộ record trái tenant.”** Authorization phải kiểm tra riêng.
- **“Unit test nhận exception là bằng chứng không có side effect.”** Cần file/network instrumentation và end-to-end testing.

## 32. Checklist triển khai: XML parser hardening

1. Có inventory mọi parser XML trong app, frameworks, libraries, import/export và background jobs không?
2. Có xác định XML sources ít tin cậy, kể cả stored data, webhook, partner và file upload không?
3. Có parser security contract riêng cho mỗi operation không?
4. Nếu không cần DTD, có **từ chối DOCTYPE trước khi parser xử lý external resources** không?
5. External general/parameter entities có được vô hiệu hóa theo parser API không?
6. External DTD/schema/stylesheet access có bị cấm hoặc giới hạn bởi trusted registry không?
7. XInclude có bị tắt khi không cần không?
8. XSLT có dùng trusted stylesheets, không nhận arbitrary user source/URI không?
9. Parser settings không được hỗ trợ có **fail closed**, không bị bỏ qua hoặc fallback không?
10. JAXP DOM/SAX/StAX/SchemaFactory/TransformerFactory có được cấu hình và test riêng không?
11. Java object mapper/JAXB/SOAP wrappers có được kiểm tra parser thực mà chúng tạo không?
12. Python dùng `defusedxml`/hardened reader phù hợp và hiểu đúng limits không?
13. `lxml` có disable unsafe entity/network/DTD behavior và strict DTD policy không?
14. .NET dùng `XmlReaderSettings` với `DtdProcessing.Prohibit`, resolver null và quotas không?
15. PHP/libxml có tránh NOENT/DTDLOAD/DTDVALID/PARSEHUGE, không coi NONET là đủ không?
16. Go/Node XML libraries có được đánh giá theo exact version/defaults và security fixtures không?
17. Raw bytes, encoding, decompression ratio và XML depth/node/text/attribute counts có limits không?
18. Parser/transformer có CPU/memory/time/concurrency budgets và cleanup không?
19. Runtime identity/file/network permissions có ít quyền và hạn chế egress không?
20. Validation/XSD resources có trusted IDs, integrity/version và không dùng schemaLocation raw không?
21. Resolver có allowlist nghiêm, không fallback sang local file/network tùy ý không?
22. SOAP/SAML có signature/issuer/audience/reference checks và chống XML Signature Wrapping không?
23. XPath expressions có dùng binding/typed APIs, không nối raw string không?
24. Dữ liệu XML sau parse có được authorize theo user/tenant trước business use không?
25. XML text khi xuất HTML/email/PDF có output encoding/sanitizer và quyền đúng context không?
26. Error response có public code, không echo raw XML/stack/local path/secrets không?
27. Logging/metrics có bounded fields, reason codes, request IDs trusted và retention không?
28. Có regression tests valid XML, DTD benign, external file/http entity, XInclude/XSD/XSLT và malformed input không?
29. Tests có xác nhận **không có file/network access attempt**, không chỉ reject status không?
30. Tests có kiểm tra size/depth/expansion/timeout và reject trước side effects không?
31. Có test trên exact provider/JDK/PHP/libxml/.NET/OS/dependency versions được deploy không?
32. Có rollout/canary/rollback policy khi legacy integrations phụ thuộc DTD không?
33. Mọi exception cho parser security policy có owner, expiry và review approval không?
34. Có chạy lại corpus mỗi khi upgrade parser/provider/framework hoặc thay input pipeline không?

**Nguyên tắc cốt lõi:** **XML parser hardening phải kiểm soát hành vi của parser trước khi nó nhận XML không tin cậy**, không chỉ lọc input hoặc bắt exception sau khi parse. Hãy **tắt DTD, external entities, XInclude và việc tải resources ngoài khi không cần; giới hạn schema/XSLT bằng trusted sources; đặt quotas và tách quyền file/network**. Kiểm thử từng factory và wrapper với canary vô hại, xác nhận **không có truy cập file/network ngoài ý định**, rồi bảo vệ những sink downstream như XPath, HTML, log và business authorization. **Chỉ hoàn thành khi cấu hình và hành vi thực trên provider/version production cùng thỏa một security contract được ghi rõ.**
