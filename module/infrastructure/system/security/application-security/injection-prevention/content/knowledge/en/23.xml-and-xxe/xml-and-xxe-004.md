# Secure XML parser — cấu hình bộ phân tích XML an toàn trước XXE và lạm dụng tài nguyên

> **Chương:** XML và XXE  
> **Bài học:** Secure XML parser  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **well-formed XML**, **DTD**, **entity**, **external entity**, **XML schema**, **namespace** và các tầng xử lý sau parse.
2. Giải thích vì sao một XML parser cấu hình sai có thể gây **XML External Entity (XXE)**, đọc tài nguyên ngoài ý định, SSRF và **entity-expansion denial of service**.
3. Thiết lập chính sách **không cho DTD/external entity** khi nghiệp vụ không cần, thay vì dựa vào lọc chuỗi hoặc network-only restrictions.
4. Cấu hình Java **JAXP DOM, SAX, StAX, JAXB, SchemaFactory, TransformerFactory** với các ranh giới phù hợp; hiểu khác biệt giữa API và bản triển khai parser.
5. Chọn các thư viện và cấu hình phòng vệ trong **Python**, **.NET**, **PHP** và **Go**, biết giới hạn của từng thư viện và đường parse.
6. Thiết kế pipeline **parse → validate → authorize → query/transform → output**, không để XPath/XQuery/XSLT, XInclude hoặc schema loading mở lại quyền truy cập tài nguyên.
7. Đặt giới hạn **byte input, độ sâu, số node, kích thước thuộc tính/text, entity expansion, CPU và memory**, đồng thời kiểm tra lỗi/log an toàn.
8. Viết unit/integration tests xác nhận parser từ chối DTD và external resource loading, chạy trên đúng runtime/version và không phát sinh truy cập file/network ngoài ý định.

## 1. Vì sao “chỉ đọc XML” cũng có thể nguy hiểm?

Nhiều ứng dụng nhận XML từ API, SOAP, SAML, cấu hình, manifest, tài liệu office, import/export, SVG, feed và đối tác tích hợp. XML nhìn giống dữ liệu dạng text, nhưng ngôn ngữ XML có những cơ chế **định nghĩa và tham chiếu entity**, **DTD**, **external subsets** và các tính năng xử lý liên quan.

Một ứng dụng có thể chỉ muốn lấy giá trị:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<invoice>
  <id>INV-481</id>
  <total currency="VND">150000</total>
</invoice>
```

Nếu parser được cấu hình để tự tải external entities/DTD hoặc tài nguyên qua resolver, XML từ bên ngoài có thể khiến parser **truy cập dữ liệu không thuộc ý định của API** ngay ở bước xây cây DOM/SAX events.

Điểm đáng chú ý: đoạn mã sau trông rất bình thường:

```java
DocumentBuilder builder = DocumentBuilderFactory
        .newInstance()
        .newDocumentBuilder();

Document document = builder.parse(inputStream);
```

Nhưng **khả năng thực tế** phụ thuộc JDK, XML provider, cấu hình factory, entity resolver và những API xử lý tiếp theo. Không nên kết luận an toàn chỉ vì một parser được cung cấp sẵn trong thư viện chuẩn.

**Secure XML parser** là một **chính sách được cấu hình và kiểm chứng**: parser chỉ chấp nhận cú pháp XML mà nghiệp vụ cần, không tự ý đọc file hoặc URL, không cấp khả năng thực thi ngoài nhu cầu và có giới hạn tài nguyên.

## 2. XXE, DTD và entity: khái niệm nền tảng

Trong XML, **entity** là một cơ chế đặt tên cho chuỗi hoặc nội dung được tham chiếu. Một số entity dựng sẵn như `&amp;` hay `&lt;` dùng để biểu diễn ký tự.

Một DTD nội bộ đơn giản có thể định nghĩa một entity:

```xml
<?xml version="1.0"?>
<!DOCTYPE note [
  <!ENTITY greeting "Xin chào">
]>
<note>&greeting;</note>
```

Parser có DTD/entity processing có thể biến tham chiếu `&greeting;` thành chuỗi `Xin chào`.

**External entity** là một entity tham chiếu tới tài nguyên khác, ví dụ file hoặc URL. Trong một fixture kiểm thử cô lập:

```xml
<?xml version="1.0"?>
<!DOCTYPE note [
  <!ENTITY external SYSTEM "file:///fixtures/marker.txt">
]>
<note>&external;</note>
```

Ví dụ trên chỉ minh họa cú pháp và **không yêu cầu truy cập file thật**. Nếu parser có quyền tải external entity, nó có thể cố mở đường dẫn đã nêu. Trong hệ thống thực, tài nguyên đích có thể là file nhạy cảm hoặc địa chỉ mạng không được phép.

### Phân biệt các thuật ngữ

| Thành phần | Vai trò | Liên hệ bảo mật |
| --- | --- | --- |
| XML document | Dữ liệu có element/attribute/text | Cần giới hạn kích thước, schema và nội dung |
| Internal entity | Entity định nghĩa giá trị trong tài liệu | Có thể gây entity expansion quá mức |
| External general entity | Entity tham chiếu tài nguyên ngoài | Có thể gây đọc file/SSRF nếu được resolve |
| External parameter entity | Entity dùng trong DTD | Có thể truy cập tài nguyên trong giai đoạn xử lý DTD |
| External DTD subset | DTD tải qua SYSTEM/PUBLIC identifier | Có thể tạo network/file I/O |
| XSD schema | Định nghĩa cấu trúc/kiểu XML | Có thể include/import schema nếu cho phép |
| XInclude | Cơ chế đưa tài liệu khác vào XML | Một tầng xử lý có thể tải file/URL |
| XSLT | Biến đổi XML | Có thể có quyền đọc thêm tài liệu qua engine |
| XPath/XQuery | Truy vấn/biểu thức trên XML | Rủi ro injection và resource access riêng |

**Không được nhầm “DTD không dùng trong nghiệp vụ” với “DTD an toàn vì parser chỉ dùng để validate”.** DTD cũng là một cơ chế nạp external resources và cần chính sách riêng.

## 3. Những tác động có thể xảy ra khi parser quá nhiều quyền

| Rủi ro | Điều kiện thường liên quan | Hậu quả cần xem xét |
| --- | --- | --- |
| Đọc file qua external entity | Parser có external entity/file resolution | Lộ cấu hình, token, thông tin nội bộ |
| SSRF | Parser hoặc resolver tải URL | Gọi dịch vụ nội bộ, cloud metadata, endpoint ngoài ý định |
| External DTD loading | Parser tải external subset | Network/file I/O trước khi ứng dụng kiểm tra nội dung |
| Entity expansion DoS | Có xử lý entity lặp/lồng, không giới hạn | CPU/memory tăng mạnh, request treo |
| Large XML / deep nesting | Không có size/depth/node limits | Tràn tài nguyên, stack, chậm xử lý |
| Schema/XInclude/XSLT loading | Tầng xử lý sau parse cho tải URI | Mở lại kênh đọc file/network |
| XPath/XQuery injection | Ghép input vào cú pháp query | Thay logic truy vấn/khả năng truy cập dữ liệu |
| Cross-tenant data exposure | Không phân quyền tài liệu/XML resource | Trả dữ liệu không thuộc principal |
| Error disclosure | Trả raw parser exception | Lộ đường dẫn, cấu trúc backend, schema |
| Unsafe XML-to-HTML output | Không encode theo sink | Có thể tạo XSS dù XML parse an toàn |

**Tác động không đồng nhất:** Một parser có thể từ chối external entities nhưng vẫn chấp nhận một XML rất lớn; một parser khác có thể giới hạn kích thước nhưng vẫn có resolver nạp tài nguyên. Cần phòng vệ theo nhiều tầng.

## 4. Luồng an toàn: từ request đến kết quả XML

```mermaid
flowchart TD
    A[HTTP / SOAP / queue / uploaded XML] --> B[Input byte limit và content policy]
    B --> C[Parser cấu hình an toàn]
    C --> D{DTD/external entity ngoài hợp đồng?}
    D -->|Có| X[Từ chối trước xử lý nghiệp vụ]
    D -->|Không| E[XML structure/namespace/schema validation]
    E --> F[Authorization và tenant scope]
    F --> G[Truy vấn XPath/transform qua API an toàn]
    G --> H[Output encode/serialize đúng sink]
    H --> I[Response + audit/quota]
    J[External file/network/schema resolver] --> K[Mặc định không cấp quyền]
```

Tại mỗi bước, cần biết:

1. **Nguồn XML:** người dùng, đối tác, file upload, storage hoặc ứng dụng nội bộ?
2. **Parser/provider:** bản triển khai DOM/SAX/StAX nào đang chạy?
3. **Tính năng cần thiết:** có thật sự phải xử lý DTD, XInclude, schema imports không?
4. **Quyền file/network:** parser có thể đọc tài nguyên nào dưới OS identity của process?
5. **Tầng sau parse:** code có tạo parser/validator/transformer thứ hai không?
6. **Ngân sách:** có giới hạn dung lượng, thời gian và số document đồng thời?
7. **Kiểm thử:** có xác nhận parser không truy cập fixture file/server khi input chứa external reference?

Điểm phòng vệ hiệu quả nhất thường là **không cho parser nhận những khả năng không phục vụ nghiệp vụ ngay từ đầu**, không phải cố chặn từng payload sau khi parser đã tải tài nguyên.

## 5. Chính sách mặc định nên chọn: từ chối DTD

Với API chỉ cần trao đổi dữ liệu XML theo schema, **không cần DTD** là cấu hình đơn giản và dễ kiểm tra.

Một hợp đồng có thể yêu cầu:

- Dữ liệu là XML well-formed, UTF-8 hoặc encoding được cho phép rõ.
- Chỉ một root element thuộc namespace đã định.
- **Không có DOCTYPE**, internal/external DTD hoặc entity do tài liệu tự định nghĩa.
- Không tự tải tài nguyên ngoài trong lúc parse, schema validation hoặc transform.
- Có giới hạn byte/depth/node và field sizes.
- Không dùng XInclude/XSLT hoặc extension I/O ngoài nhu cầu.
- Phải kiểm tra schema, quyền đối tượng và tenant trước khi sử dụng.

**Lợi ích của việc từ chối DTD:** loại bỏ cả những external entities cần DTD và nhiều dạng entity expansion qua entity definitions. Khi DTD là tính năng được yêu cầu thật, không thể chỉ đặt `disallow-doctype-decl=true`; cần một thiết kế **cho phép DTD có giới hạn** với resolver đáng tin, nguồn được pin và hạn mức tài nguyên riêng.

### Hai mức chính sách

| Cấp độ | DTD | External entity/DTD | Khi nào dùng |
| --- | --- | --- | --- |
| **Strict XML data** | Từ chối | Không cho | API/JSON tương đương, SOAP/SAML nếu protocol không cần DTD |
| **Legacy DTD-compatible** | Chỉ khi cần và có kiểm soát | Resolver allowlist offline, không truy cập URL tùy ý | Định dạng cũ bắt buộc DTD |

Ưu tiên cấp độ đầu. Đừng mở chế độ thứ hai chỉ để một file XML không hợp lệ về hợp đồng "parse cho qua".

## 6. Các cờ bảo mật không thể hiểu theo tên chung

Trong Java và các thư viện XML khác, các tùy chọn có tên hoặc URI khác nhau. Cần phân biệt:

| Cờ/đặc tính | Ý nghĩa chính | Giới hạn |
| --- | --- | --- |
| Từ chối DOCTYPE | Không cho tài liệu khai báo DTD | Phụ thuộc parser/provider |
| Disable external general entities | Không resolve external general entities | Chưa chắc vô hiệu external parameter entities |
| Disable external parameter entities | Không tải external parameter entities | Chưa chắc chặn external DTD subset |
| Disable external DTD loading | Không tải DTD từ ngoài | Chưa chắc vô hiệu entity nội bộ |
| Disable entity expansion | Giảm/đổi cách expand entities | Không thay việc cấm DTD hoặc access controls |
| Secure processing | Giới hạn một số xử lý theo provider | Không mặc định đảm bảo chặn mọi file/network |
| Access external DTD/schema | Giới hạn protocols cho external resources | Cần áp tại đúng factory và validator |
| XInclude off | Không xử lý include qua parser | XInclude có thể được chạy ở tầng riêng |
| No-network mode | Chặn một số network fetch | Không tự ngăn local-file access |
| Resource/depth limits | Chặn lạm dụng tài nguyên | Không thay quyền truy cập tài nguyên |

**Không có một flag chung “safe=true”** bảo vệ mọi loại XML processing. Một cờ không được provider hỗ trợ **phải được phát hiện**, không lặng lẽ bỏ qua rồi tiếp tục parse bằng cấu hình yếu.

## 7. Java/JAXP DOM: cấu hình trước khi parse

Java cung cấp API DOM qua `DocumentBuilderFactory` và `DocumentBuilder`. Với dữ liệu XML không tin cậy, cấu hình factory **trước** khi xây parser và tuyệt đối không bỏ qua lỗi cấu hình.

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class SecureDomReader {
    public static Document parse(InputStream xml)
            throws Exception {
        DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);
        f.setValidating(false);
        f.setXIncludeAware(false);
        f.setExpandEntityReferences(false);

        // Với hợp đồng strict XML: từ chối mọi DOCTYPE.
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

        // Bất kỳ setFeature/setAttribute thất bại => không parse.
        DocumentBuilder builder = f.newDocumentBuilder();
        return builder.parse(xml);
    }
}
```

### Vì sao cấu hình nhiều lớp?

- `disallow-doctype-decl=true` là chính sách **từ chối DTD**.
- Các flags external-general/parameter và load-external-dtd giảm bề mặt trong những provider/hợp đồng khác.
- `ACCESS_EXTERNAL_DTD=""` và `ACCESS_EXTERNAL_SCHEMA=""` giới hạn khả năng truy cập tài nguyên ngoài theo JAXP.
- `setXIncludeAware(false)` chặn đường include nếu provider hỗ trợ.
- `FEATURE_SECURE_PROCESSING` áp những giới hạn bổ sung mà provider hỗ trợ.
- `setExpandEntityReferences(false)` **không phải** biện pháp chính ngăn XXE; không dựa vào cờ này một mình.

**Fail closed:** Nếu provider không hỗ trợ một feature/attribute bắt buộc, factory có thể ném exception. Hãy để request hoặc khởi tạo component **thất bại an toàn**, không bắt lỗi rồi tiếp tục dùng parser mặc định. Trong ứng dụng thực, nên dựng parser factory lúc khởi tạo dịch vụ, có health/startup tests và logging an toàn.

**Chưa đủ cho production:** Ví dụ giả định XML stream đã có **byte cap** ở ingress. DOM giữ cây XML trong bộ nhớ; còn cần size/depth/node limits và concurrency controls.

## 8. Java DOM: giới hạn bytes trước khi parser tạo cây

Kể cả khi DTD bị từ chối, một tài liệu XML hợp lệ rất lớn có thể làm DOM dùng nhiều bộ nhớ.

Một cách minh họa với Java 11+:

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;

public final class BoundedXmlInput {
    private static final int MAX_XML_BYTES = 1_000_000;

    public static ByteArrayInputStream readLimited(InputStream in)
            throws IOException {
        byte[] bytes = in.readNBytes(MAX_XML_BYTES + 1);

        if (bytes.length > MAX_XML_BYTES) {
            throw new IOException("XML vượt giới hạn");
        }
        return new ByteArrayInputStream(bytes);
    }
}
```

Luồng sử dụng:

```java
try (InputStream upload = getAuthorizedUploadStream()) {
    ByteArrayInputStream limited =
        BoundedXmlInput.readLimited(upload);
    Document xml = SecureDomReader.parse(limited);
    // Tiếp tục schema/namespace/authorization.
}
```

`getAuthorizedUploadStream()` là hàm minh họa của ứng dụng và phải được triển khai. Cần áp giới hạn cả ở HTTP gateway, decompression và tải file, để tránh đọc một nội dung nén khổng lồ trước khi đến `readLimited`.

**Byte cap không tự đặt giới hạn độ sâu hoặc độ phức tạp của DOM.** Cần test với tree sâu, nhiều attribute, nhiều text nodes và định dạng thực tế của bạn.

## 9. Java SAX: event-based parsing với external entities bị tắt

**SAX** tạo sự kiện khi đọc XML thay vì luôn xây DOM. Nó có thể giảm lượng bộ nhớ trong nhiều bài toán streaming, nhưng **không tự miễn nhiễm XXE**.

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import javax.xml.parsers.SAXParser;
import org.xml.sax.helpers.DefaultHandler;

public final class SecureSaxReader {
    public static void parse(
            InputStream xml, DefaultHandler handler) throws Exception {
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

        SAXParser parser = f.newSAXParser();
        parser.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        parser.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        parser.parse(xml, handler);
    }
}
```

**Giới hạn:** SAX parser factory/provider có thể không hỗ trợ một số flags/properties. Những trường hợp đó phải **báo cấu hình lỗi**, không fallback. Handler còn phải giới hạn số element, độ sâu, text/attribute size và trạng thái giữ trong bộ nhớ.

Một SAX handler tự tích lũy mọi chuỗi text vào `StringBuilder` không có giới hạn vẫn có thể bị DoS, dù parser không tạo DOM.

## 10. Java StAX: không dùng mặc định cho XML ngoài tin cậy

**StAX** (`XMLInputFactory`) là API đọc XML theo kiểu pull. Cấu hình XXE của StAX không giống DOM/SAX:

```java
import java.io.InputStream;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamReader;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.XMLConstants;

public final class SecureStaxReader {
    public static XMLStreamReader create(InputStream xml)
            throws Exception {
        XMLInputFactory f = XMLInputFactory.newFactory();

        // Từ chối/hạn chế xử lý DTD và external entities.
        f.setProperty(XMLInputFactory.SUPPORT_DTD, Boolean.FALSE);
        f.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
            Boolean.FALSE
        );
        f.setProperty(
            XMLInputFactory.IS_REPLACING_ENTITY_REFERENCES,
            Boolean.FALSE
        );
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");

        return f.createXMLStreamReader(xml);
    }
}
```

Cách dùng:

```java
XMLStreamReader reader = SecureStaxReader.create(stream);
try {
    while (reader.hasNext()) {
        int event = reader.next();

        // Phòng vệ bổ sung: không chấp nhận DTD event.
        if (event == XMLStreamConstants.DTD) {
            throw new IllegalArgumentException("Không hỗ trợ DTD");
        }
        // Đếm depth/nodes và xử lý schema nghiệp vụ.
    }
} finally {
    reader.close();
}
```

**Lưu ý theo provider:** Một số StAX implementations có khác biệt về việc phát ra DTD event hoặc từ chối ngay khi gặp DOCTYPE dù `SUPPORT_DTD=false`. Cần integration test chính provider được triển khai. `setProperty` không được hỗ trợ phải fail closed; không suy rằng JAXP DOM flags dùng nguyên xi cho StAX.

Nếu API trả về `XMLStreamReader` cho caller, người gọi phải giữ ownership/cleanup của input stream và reader rõ ràng. Việc parser không expand external entity vẫn cần test bằng fixture resource, không chỉ assert một property đã được set.

## 11. Java: XML Schema validation phải bảo vệ resolver riêng

Một XML document có thể không có DTD nhưng yêu cầu **XSD validation**. XSD có cơ chế `include`/`import` và schema lookup. Đây là **một đường truy cập tài nguyên độc lập** với external entities ở document parser.

Nếu schema được developer triển khai cùng ứng dụng, chỉ nạp những schema đã phê duyệt và giới hạn external access:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

public final class SecureSchemaValidator {
    public static Schema compileTrustedSchema(InputStream trustedXsd)
            throws Exception {
        SchemaFactory f = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI
        );
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        // Schema source là tài nguyên được quản lý bởi deployment,
        // không lấy raw URL/path từ request.
        return f.newSchema(new StreamSource(trustedXsd));
    }

    public static void validate(
            Schema trustedSchema, InputStream alreadyBoundedXml)
            throws Exception {
        Validator v = trustedSchema.newValidator();
        v.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        v.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        v.validate(new StreamSource(alreadyBoundedXml));
    }
}
```

**Quan trọng:** Có thể xảy ra hai lần parse khác nhau nếu ứng dụng vừa parse DOM, vừa đưa stream vào validator. Khi dùng `Validator.validate(StreamSource)`, cần hiểu validator dùng parser nào và áp quyền external access phù hợp. Một pipeline đơn giản hơn có thể là:

1. Giới hạn bytes.
2. Parse bằng **secure parser** với DTD bị cấm.
3. Validate **DOMSource** bằng schema đã compile ở chế độ an toàn.
4. Kiểm tra namespace/root/cardinality/quyền trước khi sử dụng.

Ví dụ với DOM đã kiểm soát:

```java
import javax.xml.transform.dom.DOMSource;

Validator validator = trustedSchema.newValidator();
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
validator.validate(new DOMSource(secureDocument));
```

**Không tin `xsi:schemaLocation` trong tài liệu** như một chỉ thị tự cho phép fetch schema từ internet. Một tài liệu ngoài không nên được quyền chọn schema mà backend tải và thực thi validation. Nếu XSD có include/import hợp lệ, dùng **catalog/resolver offline do deployment quản lý**.

## 12. Java/JAXB: unmarshalling vẫn phụ thuộc tầng parse

JAXB chuyển XML thành object. Nó không tự bảo đảm external entity processing đã bị tắt trong mọi lối gọi.

Anti-pattern:

```java
// Không nên nhận raw InputStream nếu không biết parser/provider
// ở bên dưới sẽ xử lý DTD/external entities ra sao.
Object result = unmarshaller.unmarshal(untrustedInputStream);
```

Hướng rõ ràng hơn là tạo XML reader đã cấu hình rồi đưa vào JAXB:

```java
import javax.xml.bind.JAXBContext;
import javax.xml.bind.Unmarshaller;
import javax.xml.stream.XMLStreamReader;

JAXBContext context = JAXBContext.newInstance(Invoice.class);
Unmarshaller unmarshaller = context.createUnmarshaller();

XMLStreamReader safeReader =
    SecureStaxReader.create(alreadyBoundedInput);

try {
    Invoice invoice = (Invoice) unmarshaller.unmarshal(safeReader);
    // Kiểm tra schema, các field và quyền ở tầng nghiệp vụ.
} finally {
    safeReader.close();
}
```

`Invoice` là class dữ liệu giả định; nếu dùng Jakarta XML Binding ở các phiên bản mới, package có thể là `jakarta.xml.bind` thay vì `javax.xml.bind`.

**Điểm kiểm soát:** Cấu hình ở **đúng parser thực sự đọc bytes**, không chỉ ở mapper/unmarshaller. Tránh parser lại chuỗi XML hoặc một input stream khác ở phía sau bằng API có defaults yếu.

Khi mapping XML sang object, còn cần kiểm tra kiểu, giới hạn collection/cardinality và quyền field. XXE prevention không thay schema validation hoặc authorization.

## 13. Java XSLT: parser an toàn không tự khóa transformer

XSLT là ngôn ngữ biến đổi XML, có khả năng tham chiếu các tài nguyên liên quan tùy engine/extension. Một tài liệu đầu vào được parse an toàn **không chứng minh** quá trình transform không tải tài liệu hoặc stylesheet bên ngoài.

Mẫu cấu hình phòng vệ:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;

TransformerFactory f = TransformerFactory.newInstance();
f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
f.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

// Chỉ compile stylesheet do developer/deployment quản lý.
// Không nhận raw XSLT source hoặc stylesheet URL từ request.
```

Cần:

- XSLT source thuộc tập trusted templates/transformations.
- Không cho user tự chọn `document()` target hoặc loader tùy ý.
- Hạn chế external stylesheet/import/include.
- Không đăng ký extension functions có quyền file/network/DB ngoài nhu cầu.
- Kiểm tra output size, timeout và số lần transform đồng thời.
- Nếu dữ liệu được tiếp tục serialize thành HTML/JS/XML, cần **output encoding đúng sink**.

**Khác biệt quan trọng:** `ACCESS_EXTERNAL_STYLESHEET` được áp tại transformer factory, còn `ACCESS_EXTERNAL_SCHEMA` tại schema validation. Đặt một cờ ở DOM parser không tự áp cho tất cả các API sau đó.

## 14. Java: secure processing, entity limits và fail-closed startup

JAXP có `XMLConstants.FEATURE_SECURE_PROCESSING` và các cơ chế giới hạn xử lý XML tùy JDK/provider. Những property như giới hạn entity expansion, element depth, total entity size và tổng bộ nhớ có thể tồn tại theo phiên bản.

**Nguyên tắc cấu hình:**

1. Đặt **giới hạn input bytes** ở gateway/ứng dụng.
2. Từ chối DTD nếu hợp đồng không cần.
3. Tắt external entities/DTD/schema access ở **mọi factory dùng trong pipeline**.
4. Kích hoạt secure processing và các giới hạn mà runtime được kiểm chứng hỗ trợ.
5. Giới hạn depth/node/text ở tầng xử lý khi API không có cờ trực tiếp.
6. Giới hạn concurrency, timeout và memory process.
7. Nếu cờ bảo mật bắt buộc không hỗ trợ, **không silently ignore**.
8. Gắn cấu hình XML parser vào startup integration test và deployment review.

### Không bật fallback vô tình

```java
// KHÔNG AN TOÀN:
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl", true
    );
} catch (Exception ignored) {
    // Sau lỗi vẫn parse bằng defaults.
}
```

Thay bằng:

```java
// Để lỗi cấu hình ngăn việc sử dụng parser.
factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl", true
);
```

Nếu provider không hỗ trợ một cờ và hệ thống cần hỗ trợ provider đó, cần **thiết kế một đường thay thế được kiểm chứng**, không âm thầm nới chính sách.

## 15. Python: defusedxml cho XML không tin cậy

Trong Python, `defusedxml` là lựa chọn phòng vệ được sử dụng để xử lý các mối nguy liên quan entity/DTD khi phải đọc XML không tin cậy. Ví dụ với ElementTree:

```python
from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

MAX_XML_BYTES = 1_000_000

def parse_invoice_xml(xml_bytes: object):
    if not isinstance(xml_bytes, bytes):
        raise ValueError("Cần dữ liệu XML dạng bytes")
    if not (1 <= len(xml_bytes) <= MAX_XML_BYTES):
        raise ValueError("Kích thước XML không hợp lệ")

    try:
        root = SafeET.fromstring(
            xml_bytes,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (DefusedXmlException, ParseError):
        raise ValueError("XML không được hỗ trợ") from None

    if root.tag != "invoice":
        raise ValueError("Root XML không hợp lệ")

    return root
```

**Điểm bảo vệ:**

- `forbid_dtd=True`: từ chối DTD theo policy strict XML.
- `forbid_entities=True`: không cho entity definitions.
- `forbid_external=True`: từ chối external references.
- Byte cap ngăn input quá lớn ở tầng ứng dụng.
- Root element được kiểm tra theo hợp đồng.

**Giới hạn:** `defusedxml` không tự giới hạn mọi kiểu tài nguyên. Nếu tài liệu có hàng trăm nghìn element hoặc attribute, ứng dụng vẫn cần depth/node limits và quota. Việc dùng thư viện an toàn cũng không thay field-level validation hoặc authorization.

Ví dụ dùng XML không có namespace để dễ minh họa; nếu protocol định nghĩa namespace, phải kiểm tra **expanded name** chứ không so raw local name rồi bỏ qua namespace.

## 16. Python lxml: no_network không thay cấm DTD

Thư viện `lxml` (dựa trên libxml2) có cấu hình parser chi tiết. Với XML data thông thường, thiết lập:

```python
from lxml import etree

MAX_XML_BYTES = 1_000_000

def parse_untrusted_lxml(xml_bytes: object):
    if not isinstance(xml_bytes, bytes):
        raise ValueError("XML phải là bytes")
    if not (1 <= len(xml_bytes) <= MAX_XML_BYTES):
        raise ValueError("XML vượt giới hạn")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        dtd_validation=False,
        huge_tree=False,
        recover=False,
        remove_comments=False,
    )

    try:
        root = etree.fromstring(xml_bytes, parser=parser)
    except etree.XMLSyntaxError:
        raise ValueError("XML không hợp lệ") from None

    # Chính sách strict: không chấp nhận DOCTYPE dù parser đã
    # được đặt ở chế độ không tự resolve external entities.
    docinfo = root.getroottree().docinfo
    if docinfo.doctype:
        raise ValueError("DOCTYPE không được phép")

    return root
```

Cần hiểu đúng các cờ:

- `resolve_entities=False`: không expand entity references theo cơ chế thông thường.
- `load_dtd=False`: không chủ động tải DTD.
- `no_network=True`: hạn chế network access, **không tự chặn file system access**.
- `dtd_validation=False`: không yêu cầu DTD để validate.
- `huge_tree=False`: giữ các giới hạn bảo vệ của parser, không bật chế độ bỏ limits.
- `recover=False`: không cố tiếp tục với tài liệu lỗi như thể hợp lệ.
- Kiểm tra `docinfo.doctype` để áp policy không chấp nhận DTD.

**Giới hạn quan trọng:** Việc phát hiện DOCTYPE **sau** bước parse không phải chiến lược duy nhất để ngăn external access. Bảo vệ chính nằm ở việc **tắt mọi cơ chế resolve/load** trước parse và kiểm tra phiên bản libxml2/lxml, custom resolvers và các API xử lý tiếp. Nếu hệ thống yêu cầu từ chối DOCTYPE **trước mọi xử lý DTD**, hãy dùng parser/API có cơ chế disallow DTD được kiểm chứng.

Không dùng `no_network=True` làm lý do bật `resolve_entities=True` hoặc `load_dtd=True` với input user.

## 17. Python stdlib: không đánh đồng mọi XML API

Python có nhiều API XML trong standard library:

- `xml.etree.ElementTree`.
- `xml.dom.minidom`.
- `xml.sax` và các parser SAX.
- `xml.parsers.expat`.
- Những API khác có tích hợp parser/serializer riêng.

Chúng **không có cùng khả năng xử lý DTD/external entities** trong mọi phiên bản và runtime. Ví dụ, `ElementTree` của Python thường không expand external general entities giống một parser DTD đầy đủ, nhưng điều đó không chứng minh nó miễn nhiễm mọi dạng XML DoS hoặc input độc hại.

### Hướng review

1. Chỉ chọn **một parser/entrypoint đã được phê duyệt** cho input ngoài.
2. Dùng `defusedxml` hoặc cơ chế an toàn tương ứng nếu phù hợp.
3. Không tự bật SAX external entity features để “tương thích dữ liệu”.
4. Không chuyển một cây XML đã parse an toàn thành text rồi parse lại với một thư viện có defaults khác.
5. Kiểm tra phiên bản Python/Expat, package và dependency security updates.
6. Test trên môi trường production-like, không suy từ ví dụ của bản thư viện khác.

**Cảnh báo:** “Đến từ standard library” không phải cam kết rằng mọi XML input được xử lý an toàn trong mọi trường hợp.

## 18. .NET: XmlReaderSettings với DTD bị cấm

Trong .NET, `XmlReader` cho phép cấu hình xử lý DTD và resolver. Với XML dữ liệu thông thường:

```csharp
using System;
using System.IO;
using System.Xml;

public static class SecureXmlReader
{
    public static XmlDocument Parse(Stream xmlStream)
    {
        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 1_000_000,
            MaxCharactersFromEntities = 1_000,
            IgnoreComments = true,
            IgnoreProcessingInstructions = true
        };

        using var reader = XmlReader.Create(xmlStream, settings);

        var doc = new XmlDocument
        {
            XmlResolver = null
        };
        doc.Load(reader);

        if (doc.DocumentElement?.LocalName != "invoice" ||
            doc.DocumentElement.NamespaceURI != "")
        {
            throw new XmlException("Root XML không hợp lệ");
        }

        return doc;
    }
}
```

**Ý nghĩa:**

- `DtdProcessing.Prohibit` yêu cầu parser từ chối DTD.
- `XmlResolver = null` ngăn resolver tải external resources theo cơ chế này.
- `MaxCharactersInDocument` và `MaxCharactersFromEntities` cung cấp giới hạn bổ sung cho quá trình đọc.
- `XmlDocument.XmlResolver = null` phòng vệ bổ sung tại DOM document.
- Phải có byte cap/timeout ở request/file ingress; `MaxCharactersInDocument` không phải giới hạn kích thước compressed upload.
- Root name/namespace mới chỉ là bước đầu, còn schema/content/authorization.

Chính sách an toàn phụ thuộc **đúng version .NET và API sử dụng**. Không chỉ đặt `XmlResolver=null` rồi chuyển sang API khác có parser settings mặc định khác. Đặc biệt, nếu ứng dụng dùng XSLT/XPath, `XmlSchemaSet`, `XmlValidatingReader` legacy hoặc resolver tự viết, phải review riêng.

## 19. PHP/libxml: không bật entity substitution tùy tiện

PHP thường dùng DOMDocument/SimpleXML dựa trên libxml. Một số cờ libxml mở tính năng tải DTD hoặc expand entity, vì thế cấu hình phải phù hợp.

Một cách minh họa để xử lý XML từ request khi **không cần DTD**:

```php
<?php

function parseInvoiceXml(string $xml): DOMDocument
{
    if ($xml === '' || strlen($xml) > 1_000_000) {
        throw new InvalidArgumentException('XML khong hop le');
    }

    $doc = new DOMDocument();

    // LIBXML_NONET hạn chế network access, nhưng KHÔNG là
    // biện pháp duy nhất chống XXE hoặc local-file access.
    if (!$doc->loadXML($xml, LIBXML_NONET)) {
        throw new InvalidArgumentException('XML khong hop le');
    }

    // Hợp đồng ứng dụng không cho DOCTYPE.
    if ($doc->doctype !== null) {
        throw new InvalidArgumentException('DOCTYPE khong duoc phep');
    }

    if ($doc->documentElement?->localName !== 'invoice') {
        throw new InvalidArgumentException('Root XML khong hop le');
    }

    return $doc;
}
```

**Chú ý giới hạn của ví dụ PHP:**

- Không bật `LIBXML_NOENT`, `LIBXML_DTDLOAD`, `LIBXML_DTDVALID` hoặc các option nạp entity/DTD nếu không có nhu cầu được chứng minh.
- `LIBXML_NONET` chỉ hạn chế network; nó **không tự ngăn file URI**.
- Việc từ chối `doctype` sau parse cần đi cùng chính sách **không kích hoạt entity substitution hoặc external DTD loading** trước đó; phiên bản libxml/PHP và các option được bật ở nơi khác phải được kiểm chứng.
- Trên một số hệ thống, warning của parser có thể rò vào response hoặc log. Production cần gom lỗi bằng error handler phù hợp, không hiện nội dung hay local paths; tránh thay đổi global error state tùy tiện.
- DOM lớn/deep vẫn cần quota dù không có XXE.

Nếu nghiệp vụ yêu cầu một chính sách từ chối DTD **trước mọi xử lý**, ưu tiên một XML parser/entrypoint có thể được cấu hình và test để thực hiện điều đó rõ ràng, thay vì dựa duy nhất vào kiểm tra `$doc->doctype` sau parse.

## 20. Go encoding/xml: kiểm soát directives và giới hạn tài nguyên

Go package `encoding/xml` có parser khác với những engine hỗ trợ DTD đầy đủ; nó **không tự đi fetch external entities** như một XML resolver tổng quát. Tuy nhiên, điều này không thay giới hạn tài nguyên và chính sách đầu vào.

Ví dụ parser dạng token với chính sách **từ chối XML directives**, kiểm tra depth và số element:

```go
package securexml

import (
    "bytes"
    "encoding/xml"
    "errors"
    "io"
)

const (
    maxBytes = 1_000_000
    maxDepth = 32
    maxElements = 10_000
)

func ParseTokens(r io.Reader) error {
    data, err := io.ReadAll(io.LimitReader(r, maxBytes+1))
    if err != nil {
        return err
    }
    if len(data) == 0 || len(data) > maxBytes {
        return errors.New("XML size invalid")
    }

    decoder := xml.NewDecoder(bytes.NewReader(data))
    decoder.Strict = true

    depth := 0
    elements := 0

    for {
        token, err := decoder.Token()
        if err == io.EOF {
            if depth != 0 {
                return errors.New("XML unbalanced")
            }
            return nil
        }
        if err != nil {
            return errors.New("XML invalid")
        }

        switch token.(type) {
        case xml.Directive:
            // Từ chối DOCTYPE và các directives trong
            // hợp đồng không cần DTD.
            return errors.New("XML directive forbidden")

        case xml.StartElement:
            depth++
            elements++
            if depth > maxDepth || elements > maxElements {
                return errors.New("XML too complex")
            }

        case xml.EndElement:
            depth--
            if depth < 0 {
                return errors.New("XML unbalanced")
            }
        }
    }
}
```

**Giới hạn của ví dụ:**

- Tập trung vào size/depth/node/directive; ứng dụng cần thêm root/schema/namespace, attribute size, text size, content semantics và authorization.
- XML declaration là `xml.ProcInst`, không phải `xml.Directive`; code trên từ chối directives như DOCTYPE nhưng chưa áp chính sách riêng cho tất cả processing instructions.
- `encoding/xml` không tự động có đầy đủ XSD validation. Nếu chuyển XML sang thư viện schema khác hoặc C library, phải áp secure settings tại parser mới.
- Một `io.LimitReader` trước khi giải nén **không chặn zip bomb**: phải giới hạn dữ liệu sau decompression.
- Đừng thêm custom `Decoder.Entity` mapping từ dữ liệu chưa kiểm tra hoặc nạp tài nguyên ngoài để “khắc phục” XML sai chuẩn.

Với XML có size lớn nhưng được cho phép, có thể dùng streaming decoder có bộ đếm bytes và quota thay vì giữ `data` trong RAM; luôn ưu tiên **hợp đồng tài nguyên rõ ràng**.

## 21. JavaScript/Node và trình duyệt: biết parser nào thực sự chạy

Trong browser có `DOMParser`:

```javascript
const parser = new DOMParser();
const document = parser.parseFromString(xmlString, "application/xml");
```

Nó có hành vi khác `DocumentBuilderFactory` hoặc libxml2 ở server. Tuy vậy, **không được mặc định xem DOMParser là sanitizer**, hoặc cho rằng mọi URI/traversal trong document là đáng tin.

Khi XML phải được đọc ở frontend:

- Không dùng kết quả parse để tạo raw HTML bằng `innerHTML` nếu chứa text chưa tin cậy.
- Giới hạn input bytes/chars và kiểm tra parser errors theo browser.
- Không xử lý XInclude/XSLT/transformer hoặc external resources nếu ứng dụng không yêu cầu.
- Không dùng client-side checks thay cho server authorization.
- Nếu chuyển DOM XML sang API khác có thể nạp URL, phải review sink đó.

Ở **Node.js**, các thư viện XML khác nhau (SAX-like, DOM implementations, libxml wrappers) có chính sách DTD/entity khác nhau. Cần:

1. Xác định package và version.
2. Đọc chính sách entity resolution/external DTD của package.
3. Tắt external resolution và các feature ngoài nhu cầu.
4. Giới hạn kích thước/depth/CPU.
5. Test file/network access trên đúng package, không chỉ test syntax.
6. Tránh parser chain từ package A an toàn sang package B có defaults khác.

**Không áp đặt một câu “JavaScript XML parser mặc định an toàn”** cho mọi thư viện Node/browser, vì chúng không dùng cùng engine hay khả năng.

## 22. Schema, namespace và root: parser an toàn chưa xác nhận nội dung

**Secure parsing** chỉ đảm bảo XML được đọc theo một tập tính năng được phép. Một tài liệu XML vẫn có thể well-formed nhưng **không đúng hợp đồng nghiệp vụ**.

Ví dụ cùng tên local `invoice` nhưng khác namespace:

```xml
<invoice xmlns="urn:example:invoices:v1">
  <id>INV-481</id>
  <total>150000</total>
</invoice>
```

```xml
<invoice xmlns="urn:untrusted:format">
  <id>INV-481</id>
  <total>150000</total>
</invoice>
```

Nếu ứng dụng chỉ so chuỗi `"invoice"` mà bỏ namespace, nó có thể chấp nhận nhầm tài liệu từ giao thức khác.

Cần kiểm tra:

- **Root expanded name:** namespace URI + local name.
- Phiên bản schema, element/attribute bắt buộc.
- Kiểu dữ liệu, enum, pattern, length và range.
- Số lượng `id`, `total`, `lineItem`, các element lặp.
- Thứ tự hoặc lựa chọn element khi schema quy định.
- Các namespace được phép và xử lý prefix đúng cách.
- Không dùng một XPath tìm node “đầu tiên trùng tên” rồi bỏ qua node còn lại.
- Giới hạn collection và nested depth ngay cả khi XML đúng schema.

Ví dụ Python kiểm tra expanded name:

```python
EXPECTED_ROOT = "{urn:example:invoices:v1}invoice"

def verify_invoice_root(root):
    if root.tag != EXPECTED_ROOT:
        raise ValueError("Sai namespace hoặc root XML")
```

Cần **tài liệu XSD do server sở hữu** nếu dùng schema validation; không để input XML tự yêu cầu tải `schemaLocation` tùy ý.

### Không suy ra quyền từ XML đã hợp lệ

Một XML đúng schema có thể khai báo `tenantId` hoặc `invoiceId` của người khác. Chính sách quyền phải lấy principal/tenant từ ngữ cảnh đã xác thực, không từ những trường client có thể tự khai.

## 23. Entity expansion DoS không nhất thiết cần tải network

XXE thường làm người học chú ý đến file URI và HTTP URL. Tuy nhiên XML entity còn có thể tạo **độ phức tạp khi expand nội dung**.

Một entity nội bộ nhỏ:

```xml
<?xml version="1.0"?>
<!DOCTYPE greeting [
  <!ENTITY word "Xin chào">
]>
<greeting>&word;</greeting>
```

Khi engine cho phép nhiều entity lồng/nhân rộng, lượng text mà parser phải xử lý có thể lớn hơn input ban đầu rất nhiều. Nhóm vấn đề này thường được gọi là **XML entity expansion bomb**.

**Không cần thực hiện thử nghiệm phá tài nguyên** để hiểu cơ chế. Trong hệ thống kiểm thử, chỉ cần fixture nhỏ có DTD để xác nhận policy strict XML **từ chối ngay DOCTYPE**.

### Vì sao chặn network không đủ?

- Internal entities không cần request network.
- External entities có thể tham chiếu **local files**.
- XML hợp lệ không DTD vẫn có thể rất sâu/rộng.
- Schema validation hoặc XSLT có thể tiêu tốn CPU/RAM mà không cần external resource.

Do đó nên kết hợp **DTD forbidden**, external access disabled, byte limit, depth/node/text caps, time budgets và OS/process quotas.

## 24. XInclude: tầng include riêng có thể mở lại rủi ro

**XInclude** là cơ chế đưa nội dung từ tài liệu khác vào XML. Một parser có thể không xử lý nó, nhưng một bước xử lý phía sau lại có thể bật tính năng include.

Ví dụ đánh dấu XInclude:

```xml
<report xmlns:xi="http://www.w3.org/2001/XInclude">
  <title>Tháng 11</title>
  <xi:include href="relative-report.xml" parse="xml"/>
</report>
```

Một XML parser đã tắt external entities **không có nghĩa** một bộ XInclude processor riêng sẽ không tải `relative-report.xml`.

Chính sách nên là:

1. **Không dùng XInclude** nếu dữ liệu nghiệp vụ không cần.
2. Tắt XInclude ở XML parser nếu hỗ trợ.
3. Không gọi bước `xinclude()`/include processor trên XML user nếu chưa có threat model.
4. Nếu thật sự cần, kiểm soát resource resolver, nguồn được phép, file root, symlink, depth, number of includes và tổng bytes.
5. Không cấp parser quyền network hoặc file ngoài phạm vi.
6. Test rằng tài liệu chứa `xi:include` **không được tải** khi policy nói không hỗ trợ.

**Entity resolution và XInclude là hai cơ chế khác nhau.** Không dùng một cờ external entity để kết luận tất cả cơ chế include đã bị vô hiệu.

## 25. XPath/XQuery: query injection là vấn đề sau parse

Sau khi đọc XML an toàn, ứng dụng có thể dùng XPath hoặc XQuery để chọn dữ liệu.

Anti-pattern:

```python
# KHÔNG AN TOÀN nếu userId được nội suy vào XPath source.
expression = "//user[@id='" + user_id + "']"
matches = root.xpath(expression)
```

Điểm lỗi ở đây không phải DTD mà là **dữ liệu trở thành cú pháp XPath**. Parser XML an toàn không khắc phục query injection trong tầng biểu thức.

Với lxml, dùng XPath variable binding:

```python
from lxml import etree

xpath = etree.XPath(
    "//u:user[@id=$requested_id]",
    namespaces={"u": "urn:example:users:v1"}
)

matches = xpath(root, requested_id=user_id)
```

**Lưu ý:** XPath expression hằng số và variable binding không thay kiểm tra quyền đối với người dùng hoặc XML document được chọn. Khi XML dùng nhiều namespace, phải bind namespace URI đúng; không dựa vào string prefix bên ngoài để quyết định danh tính node.

Đối với XQuery, tìm API **external variable binding** của engine, không ghép raw text vào query source. Nếu expression engine có `doc()` hoặc resolver truy cập URI, cần policy resource access riêng.

## 26. XSLT và transform: trusted stylesheet không phải tài liệu dữ liệu

XSLT có thể biến đổi XML thành XML, HTML hoặc text. Những stylesheet phức tạp có thể chứa include/import, function, document loading hoặc extension do runtime hỗ trợ.

Các nguyên tắc:

- Template/stylesheet **được developer triển khai và review**, không do người dùng thường gửi.
- Không tự chọn stylesheet URL/path bằng raw input.
- Tắt external DTD/stylesheet access trên `TransformerFactory`.
- Nếu transformer nhận XML đầu vào chưa parse, **dùng secure XML parser ở đầu vào đó**.
- Không expose extension functions có quyền file/network/DB không cần thiết.
- Giới hạn độ lớn output, số template invocation và thời gian.
- Nếu đầu ra là HTML, áp dụng **output encoding và XSS policy** theo sink browser.

### Tại sao cần review toàn bộ pipeline?

```text
XML upload
   ↓
Secure DOM parser           [DTD/external entities off]
   ↓
XSD validation              [schema import resolver riêng]
   ↓
XSLT transformation         [stylesheet/document access riêng]
   ↓
Serialize HTML
   ↓
Browser DOM                  [HTML/JS sinks riêng]
```

Một bước có cấu hình an toàn không làm các **interpreter phía sau** tự an toàn. Tất cả những nơi có khả năng đọc URI hoặc diễn giải cú pháp đều cần policy đúng ngữ cảnh.

## 27. XML signature, SAML và tài liệu có chữ ký

Các giao thức như **SAML** và **XML Digital Signature** sử dụng chữ ký số trên cấu trúc XML. Với các giao thức này, cấu hình parser an toàn là điều kiện cần nhưng không phải toàn bộ quy trình xác thực.

Cần thêm:

- Xác thực chữ ký và chuỗi tin cậy của key/certificate theo đúng protocol.
- Kiểm tra **node nào thực sự được ký** và **node nào ứng dụng sử dụng**.
- Đảm bảo ID references/attributes được giải quyết không mơ hồ; không dùng node đầu tiên trùng tag trong một tài liệu có nhiều node tương tự.
- Xác thực issuer, audience, destination, thời gian, replay và điều kiện giao thức.
- Cấm DTD/external entity/resource loading nếu protocol không cần.
- Giới hạn kích thước, depth và số lượng các đối tượng ký/claim.
- Không tin toàn bộ tài liệu chỉ vì **một phần** có chữ ký hợp lệ.

Một loại lỗi khác được gọi là **XML Signature Wrapping** có thể xuất hiện khi bộ kiểm tra chữ ký xác nhận node A nhưng logic nghiệp vụ đọc node B. **Chặn XXE không tự ngăn lỗi này**; cần kiểm tra cấu trúc/ID và binding giữa verified node với dữ liệu được sử dụng.

Không tự triển khai giao thức xác thực/chữ ký từ parser XML cấp thấp nếu có thư viện được duy trì và tuân thủ chuẩn. Dù dùng thư viện, vẫn cần kiểm tra security settings, replay prevention và quyền.

## 28. DTD legacy bắt buộc: resolver offline theo allowlist

Một số định dạng cũ yêu cầu DTD. Trong trường hợp này, chính sách “từ chối mọi DOCTYPE” có thể không áp dụng được, nhưng **cho phép parser tải bất kỳ DTD nào qua SYSTEM ID** là một mở rộng nguy hiểm.

Thiết kế thay thế:

1. Chỉ chấp nhận **một định dạng nghiệp vụ cụ thể** đã được review.
2. Map `PUBLIC ID`/`SYSTEM ID` thuộc allowlist sang **DTD local được đóng gói cùng ứng dụng**.
3. Resolver không được truy cập mạng, file tùy ý hoặc search path do client cung cấp.
4. Khi ID không khớp allowlist, **ném lỗi và fail closed**.
5. Đặt giới hạn entity count, expansion size, nesting và bytes.
6. Hạn chế version và nguồn DTD; có hash/packaging review phù hợp.
7. Test với DTD hợp lệ, ID lạ, external general/parameter entities và nested includes.
8. Cân nhắc chuyển định dạng legacy sang schema/XML data không cần DTD nếu có thể.

Pseudocode minh họa, **không phải API của một thư viện cụ thể**:

```text
resolveExternal(publicId, systemId):
    if (publicId, systemId) == TRUSTED_LEGACY_DTD_ID:
        return bundledResource("dtd/trusted-format-v1.dtd")
    else:
        raise UnsupportedExternalResource
```

**Mấu chốt:** Resolver không “trả null để parser tự thử mạng”. Với nhiều API, trả null có thể dẫn đến fallback mặc định. Phải hiểu contract của resolver và chọn **chặn rõ ràng** khi URI không được phê duyệt.

Ngay cả khi parser bật một phần DTD processing vì legacy, nó **không được cấp quyền nạp external entities tùy ý**. Thiết kế này cần review chuyên sâu và kiểm thử đúng provider.

## 29. XML catalog và schema resolver: pin tài nguyên đáng tin

**XML Catalog** có thể map public/system identifiers hoặc schema locations tới tài nguyên local được quản lý, giảm sự phụ thuộc vào network.

Ví dụ về định hướng:

```text
Public/System ID do định dạng cho phép
       |
       v
Catalog do deployment sở hữu
       |
       +--- identifier X -> /app/resources/dtd/x-v1.dtd
       +--- namespace Y  -> /app/resources/schema/y-v2.xsd
       |
       +--- identifier khác -> REJECT
```

Lưu ý:

- Không cho client tự sửa catalog hoặc map identifier → file path.
- Chỉ cung cấp tài nguyên cần thiết, không mở toàn bộ thư mục ứng dụng.
- Khi catalog không có bản ghi, không fallback network nếu policy nói offline.
- Schema import/include phải được duyệt và version hóa.
- Kiểm tra quyền ghi lên file DTD/XSD được đóng gói.
- Log mã tài nguyên/phiên bản, tránh lộ absolute path trong public error.
- Test khi catalog bị lỗi/missing và khi parser/provider không hỗ trợ cờ cấu hình cần thiết.

**Catalog không tự thay XML size limits hoặc authorization**, và không bảo đảm an toàn nếu resolver được cấu hình cho phép fallback ra filesystem/network.

## 30. Kích thước, nén và các giai đoạn trước parse

XML có thể đến dưới dạng:

- Raw HTTP request body.
- Multipart upload.
- ZIP chứa một hoặc nhiều tệp XML.
- SOAP message có attachment.
- Tài liệu Office/OpenXML hoặc định dạng đóng gói.
- GZIP-compressed feed.
- Object storage do worker tải về.
- Webhook hoặc message queue.

Một byte cap áp vào **compressed bytes** không giới hạn **decompressed XML bytes**. Nếu ứng dụng giải nén trước parser, cần bảo vệ cả bước giải nén.

### Ngân sách tài nguyên đề xuất

| Tầng | Kiểm soát |
| --- | --- |
| HTTP/gateway | Max request bytes, rate limit, request timeout |
| Upload/storage | File type, quota per principal/tenant, phần mở rộng không phải nguồn tin |
| Decompression | Tổng bytes giải nén, số tệp, depth archive, tỷ lệ nén, CPU/time |
| XML input | Size bytes sau giải nén, encoding, well-formedness |
| Parser | DTD/entity access off, depth, elements, attributes, text budget |
| Validation | XSD size, schema resolution, cardinality/field limits |
| Business logic | Tenant scope, field permissions, số bản ghi import |
| Transformation | Time/resource cap, output bytes, external access off |
| Job orchestration | Concurrency, cancellation, idempotency, cleanup |
| Output/log | No secret leak, safe encoding, retention |

**Một XML không có DOCTYPE vẫn có thể gây DoS** nếu nó chứa quá nhiều node/thuộc tính/chuỗi hoặc kích hoạt các truy vấn hậu xử lý rất đắt.

## 31. Streaming parser, depth và bảo vệ memory

DOM thường cần giữ toàn bộ cây XML, phù hợp với tài liệu có kích thước được giới hạn. SAX/StAX/Go token decoders có thể hỗ trợ **streaming**, nhưng code xử lý sự kiện vẫn phải giới hạn state.

Một SAX-like handler có thể đếm:

```text
onStartElement:
    depth += 1
    elementCount += 1
    if depth > MAX_DEPTH: reject
    if elementCount > MAX_ELEMENTS: reject

onCharacters:
    totalText += length
    if totalText > MAX_TOTAL_TEXT: reject

onEndElement:
    depth -= 1
```

Ngoài ra cần giới hạn:

- Số attribute trên mỗi element.
- Chiều dài tên element/attribute.
- Chiều dài giá trị attribute.
- Số phần tử lặp trong collection nghiệp vụ.
- Kích thước text node và tổng text.
- Số namespace declarations nếu parser có thể chấp nhận rất nhiều.
- Độ sâu nested object khi map XML thành model.
- Số document cùng lúc và số lần validate.

**Streaming không đồng nghĩa tự có quota.** Nếu handler gom toàn bộ text hoặc lưu tất cả events vào RAM, nó có thể tái tạo DoS theo cách khác.

## 32. Encoding, XML declarations và parsing từ bytes

XML có cơ chế khai báo encoding:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<message>Xin chào</message>
```

Nếu ứng dụng nhận bytes, một parser XML chuẩn thường có khả năng xử lý XML declaration/BOM theo quy tắc của thư viện. Tránh **tự decode/encode nhiều lần một cách mơ hồ**.

Các vấn đề cần kiểm tra:

1. Chính sách hỗ trợ UTF-8 hay nhiều encoding?
2. HTTP `Content-Type`/charset có được đối chiếu với XML declaration theo quy tắc đúng?
3. Dữ liệu có BOM, Unicode không hợp lệ hoặc control chars?
4. Có chuyển bytes thành string trước khi XML parser phân tích, làm mất thông tin declaration?
5. Một lớp frontend/backend có **normalize khác nhau** không?
6. Log có ghi cả XML chứa secrets hoặc thông tin cá nhân?
7. Có áp byte cap **trước parse** và sau decompression?
8. Nếu XML tiếp tục chuyển sang XPath/SQL/HTML, có thêm lớp validation/encoding riêng?

**Không sửa XML sai bằng cách xóa tùy tiện những ký tự bất thường.** Điều đó có thể khiến hai tầng hiểu nội dung khác nhau. Hãy từ chối input sai hoặc có một quá trình chuẩn hóa được đặc tả rõ.

## 33. Tạo “safe XML parser” thành một component tập trung

Một lỗi kiến trúc thường gặp là mỗi team/route tự gọi parser với defaults khác nhau:

```text
/api/invoices   -> secure DocumentBuilder
/api/saml       -> library default parser
/jobs/import    -> different SAX parser
/email/preview  -> XML-to-HTML library
```

Dù một endpoint an toàn, endpoint khác vẫn có thể gặp XXE hoặc XML DoS.

Hướng tổ chức:

1. Xây **component parser factory** chung theo **loại input**.
2. Cấu hình policy trước khi parser được tạo; fail closed.
3. Gắn size/depth/complexity limits vào entrypoint.
4. Không cấp trực tiếp raw parser cho những nơi không cần.
5. Dùng separate policy khi protocol cần XSD hoặc legacy DTD.
6. Có version/owner cho policy, review trước khi nới.
7. Viết integration test cho từng **thư viện/entrypoint** thực tế.
8. Inventory tất cả API parse XML trong codebase và các thư viện bên thứ ba.

**Component chung không đồng nghĩa một cấu hình áp dụng mù quáng cho mọi protocol.** Mỗi use case cần profile rõ, ví dụ `strictDataXml`, `trustedSchemaXml`, `legacyOfflineDtdXml`, với quyền khác nhau và được kiểm thử riêng.

## 34. Lỗi parser và logging: tránh tiết lộ thông tin

Một parser có thể báo lỗi chứa:

- Absolute file paths, SYSTEM ID, schema location.
- Dòng/cột và trích đoạn nội dung XML.
- Tên element/namespace nội bộ.
- Stack trace và class/provider implementation.
- URL được thử truy cập hoặc thông báo network.
- Dữ liệu cá nhân trong XML request.

Public API nên trả lỗi đơn giản:

```json
{
  "error": {
    "code": "INVALID_XML",
    "message": "Tài liệu XML không hợp lệ hoặc không được hỗ trợ.",
    "requestId": "req-7e42"
  }
}
```

Với lỗi thực thi tạm thời:

```json
{
  "error": {
    "code": "XML_PROCESSING_FAILED",
    "message": "Không thể xử lý tài liệu.",
    "requestId": "req-7e42"
  }
}
```

Trong log nội bộ:

- Ghi request/job ID, parser profile, phiên bản/nguồn logic, kết quả và duration.
- Không log toàn bộ XML nếu có PII, tokens hoặc secrets.
- Tránh ghi nguyên systemId/external URI do user gửi nếu có nguy cơ lộ secret qua URL.
- Phân quyền, retention và redaction phù hợp.
- Có metric cho DTD bị từ chối, parser errors và resource-limit violations.
- Không trả raw exception/stack trace ra client.

**Che lỗi không sửa XXE.** Một parser có thể truy cập tài nguyên bên ngoài mà vẫn parse thành công, nên cần bảo vệ từ factory và test side effects.

## 35. Test matrix: kiểm tra tính năng đúng và khả năng bị cấm

| Input hoặc tình huống | Kỳ vọng |
| --- | --- |
| XML đơn giản, đúng root/namespace | Parse và validate thành công |
| XML sai well-formedness | Từ chối |
| XML có DOCTYPE nội bộ | Từ chối với policy strict |
| XML có external general entity | Từ chối, không đọc file/network |
| XML có external parameter entity | Từ chối, không đọc file/network |
| XML có external DTD subset | Từ chối, không fetch URI |
| XML có entity references không khai báo | Từ chối |
| XML có nested entity definitions | Từ chối trước expansion |
| XML chứa nhiều element/depth lớn | Từ chối theo resource cap |
| XML rất dài, nhiều text/attributes | Từ chối theo quota |
| Input bị nén thành gói nhỏ nhưng giải nén quá lớn | Từ chối theo decompression cap |
| XML dùng encoding ngoài policy | Từ chối |
| Root cùng local name nhưng sai namespace | Từ chối |
| Số element bắt buộc bằng 0 hoặc quá 1 | Từ chối theo schema/cardinality |
| Field số sai kiểu/range | Từ chối |
| `xsi:schemaLocation` trỏ network | Không tự fetch schema ngoài |
| XSD có import ngoài allowlist | Compile/validate thất bại an toàn |
| `xi:include` trong XML | Không nạp nếu XInclude off |
| XSLT stylesheet ngoài allowlist | Không compile/truy cập |
| XPath input chứa ký tự quote/operator | Giữ như variable, không đổi query |
| XML của tenant khác | Không được đọc/xử lý ngoài quyền |
| Parser/provider không hỗ trợ secure feature | Startup/request fail closed |
| Error có file URI hoặc path | Không hiện thông tin nhạy cảm cho client |
| Concurrent heavy XML requests | Rate/concurrency/memory limits hoạt động |
| Dependency hoặc JDK/XML provider upgrade | Chạy regression đầy đủ |

**Test phải xác minh hành vi thực**. Chỉ assert code đã gọi `setFeature` không chứng minh không có file/network I/O, vì parser provider hoặc một tầng xử lý tiếp có thể có đường truy cập khác.

## 36. JUnit: test DOM parser từ chối DTD trước khi đọc nội dung

Với `SecureDomReader.parse` ở mục 7, một test JUnit 5 có thể kiểm tra XML thường được parse và DOCTYPE bị từ chối.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;

class SecureDomReaderTest {
    private ByteArrayInputStream xml(String source) {
        return new ByteArrayInputStream(
            source.getBytes(StandardCharsets.UTF_8)
        );
    }

    @Test
    void acceptsSimpleXmlWithoutDtd() throws Exception {
        var doc = SecureDomReader.parse(
            xml("<invoice><id>INV-481</id></invoice>")
        );
        assertEquals(
            "invoice",
            doc.getDocumentElement().getTagName()
        );
    }

    @Test
    void rejectsInternalDoctype() {
        String source =
            "<!DOCTYPE invoice [<!ENTITY word 'hello'>]>" +
            "<invoice>&word;</invoice>";

        assertThrows(
            Exception.class,
            () -> SecureDomReader.parse(xml(source))
        );
    }

    @Test
    void rejectsExternalEntityDocument() {
        // Fixture chỉ tham chiếu tài nguyên kiểm thử giả định.
        String source =
            "<!DOCTYPE invoice [" +
            "<!ENTITY external SYSTEM 'file:///fixtures/marker.txt'>" +
            "]><invoice>&external;</invoice>";

        assertThrows(
            Exception.class,
            () -> SecureDomReader.parse(xml(source))
        );
    }
}
```

**Ý nghĩa của test:** Xác nhận parser **từ chối DOCTYPE** ở mức chức năng. Để kiểm thử việc **không truy cập file/network**, cần thêm fixture/resolver spy/test server cô lập và theo dõi side effects. Không chạy payload truy cập file nhạy cảm của máy thật.

Một regression suite nên test thêm SAX/StAX/JAXB/XSD/XSLT entrypoints thực sự đang dùng và provider khác nếu deployment hỗ trợ nhiều JDK/XML implementations.

## 37. Pytest: từ chối DOCTYPE và giữ XML dữ liệu hợp lệ

Với `parse_invoice_xml` dùng `defusedxml` ở mục 15:

```python
import pytest

def test_accepts_simple_invoice():
    xml_bytes = b"<invoice><id>INV-481</id></invoice>"
    root = parse_invoice_xml(xml_bytes)

    assert root.tag == "invoice"
    assert root.findtext("id") == "INV-481"

@pytest.mark.parametrize("xml_bytes", [
    b"<!DOCTYPE invoice><invoice/>",
    b"<!DOCTYPE invoice [<!ENTITY x 'hi'>]>"
    b"<invoice>&x;</invoice>",
    b"<!DOCTYPE invoice ["
    b"<!ENTITY x SYSTEM 'file:///fixtures/marker.txt'>"
    b"]><invoice>&x;</invoice>",
])
def test_rejects_doctype(xml_bytes):
    with pytest.raises(ValueError):
        parse_invoice_xml(xml_bytes)

def test_rejects_document_over_byte_limit():
    large = b"<invoice>" + b"a" * 1_000_000 + b"</invoice>"
    with pytest.raises(ValueError):
        parse_invoice_xml(large)

def test_rejects_wrong_root():
    with pytest.raises(ValueError):
        parse_invoice_xml(b"<config/>")
```

**Giới hạn của test:** Đoạn này xác minh chính sách `forbid_dtd` và size/root check, chưa kiểm tra namespace/cardinality/authorization. Với `lxml`, cần test riêng parse config và xác nhận external resources không được đọc kể cả qua custom resolver hoặc bước XSLT/XInclude.

### Test không phát sinh network/file access

Trong integration test, có thể sử dụng:

- **HTTP server fixture** chỉ chạy trên loopback được phép trong môi trường test.
- Spy/mock resolver có bộ đếm lần gọi.
- File fixture tạm với nội dung marker không nhạy cảm.
- Network policy test chặn egress ngoài các fixture.
- Assert số lần resolver/file/network được sử dụng **bằng 0** khi strict XML profile nhận external reference.

Không cần đọc thông tin hệ thống thật để chứng minh XXE prevention.

## 38. .NET và PHP: hướng kiểm thử tương ứng

### .NET xUnit (phác họa)

```csharp
using System;
using System.IO;
using System.Text;
using Xunit;

public class SecureXmlReaderTests
{
    [Fact]
    public void RejectsDtd()
    {
        string xml =
            "<!DOCTYPE invoice [<!ENTITY x 'hello'>]>" +
            "<invoice>&x;</invoice>";

        using var stream = new MemoryStream(
            Encoding.UTF8.GetBytes(xml)
        );

        Assert.ThrowsAny<Exception>(() =>
            SecureXmlReader.Parse(stream));
    }
}
```

### PHP (pseudocode kiểm thử)

```text
test("plain XML accepted"):
    parseInvoiceXml("<invoice/>") == DOMDocument

test("DOCTYPE forbidden"):
    parseInvoiceXml("<!DOCTYPE invoice><invoice/>") throws

test("input too large"):
    parseInvoiceXml(oversized fixture) throws

test("no external resource side effect"):
    no file/network resolver invocation occurs
```

**Test trên runtime thật:** Với PHP, test phiên bản PHP/libxml, flags được truyền ở mọi call site và cách lỗi/warnings được xử lý. Với .NET, test đúng `XmlReaderSettings` và DOM API mà code production sử dụng.

## 39. Integration test: phải kiểm tra network, file và parser chain

Một unit test chỉ kiểm tra exception từ một parser chưa đủ để chứng minh toàn bộ pipeline an toàn. Một bài integration test nên đi hết đường:

```text
HTTP upload
  ↓
decompression + byte limit
  ↓
DOM/SAX/StAX/etc. secure parser
  ↓
XSD validator
  ↓
XPath/XSLT hoặc mapping
  ↓
DB/API/output
```

Kiểm tra:

1. **Không có network I/O ngoài policy** trong parse/schema/include/transform.
2. Không có file access ngoài tập được cấp.
3. Input có DTD/external URI bị từ chối trước hoạt động nghiệp vụ.
4. File quá lớn/deep bị từ chối đúng quota và tài nguyên được giải phóng.
5. Dữ liệu sai namespace/cardinality/schema bị từ chối.
6. Dữ liệu thuộc tenant khác bị chặn bởi authorization.
7. XSD/DTD được lấy từ catalog đã pin nếu protocol thực sự cần.
8. Parser profile hoạt động tương tự sau restart hoặc thay provider.
9. Public response/log không tiết lộ local paths, schema internals hoặc secrets.
10. Concurrent uploads không vượt memory/process quotas và không làm nhiễm dữ liệu giữa request.

### Chú ý với byte count và file stream

Trong test, nếu parser đọc từ stream đã dùng trước đó, phải đảm bảo vị trí stream và ownership đúng. Không được “thử parse một lần an toàn” rồi vô tình **parse lại raw input bằng parser mặc định** trong bước mapping tiếp theo.

## 40. Case study: import hóa đơn XML từ đối tác

Một dịch vụ cho đối tác gửi hóa đơn XML qua API, lưu kết quả vào database và tạo PDF.

### Hợp đồng nghiệp vụ

- Đối tác gửi XML theo namespace/schema v1 đã triển khai.
- Không chấp nhận DTD hoặc XInclude.
- Chỉ nhận tối đa số dòng hóa đơn và dung lượng đã công bố.
- Hóa đơn thuộc đúng tenant/partner sau khi xác thực.
- PDF được tạo từ dữ liệu đã validate, không chạy raw XSLT do đối tác gửi.
- Các URL trong XML được dùng như dữ liệu, không tự phát request ra ngoài.

### Pipeline đề xuất

1. **Authentication:** xác định đối tác, tenant và quyền import.
2. **Ingress:** giới hạn request bytes, tốc độ và số job đồng thời.
3. **Secure parser:** DTD forbidden, external general/parameter entities disabled, XInclude off, external access properties empty.
4. **Schema:** validate bằng XSD tin cậy, schema include/import offline qua catalog nếu cần.
5. **Data validation:** root/namespace/version, unique invoice ID, kiểu tiền, số dòng, field lengths và mapping hẹp.
6. **Authorization:** đối chiếu đối tác với tenant và quyền import; không tin tenant ID do XML tự khai.
7. **Persistence:** transaction/idempotency, quota và error boundary.
8. **PDF:** dùng template/stylesheet cố định; không cho external resource access và giới hạn output.
9. **Audit:** record ID, principal, result code, duration; không log raw XML/credentials.
10. **Tests:** DTD, external marker URI, deep XML, wrong namespace, schema import, tenant mismatch, PDF transformation và concurrency.

```mermaid
flowchart LR
    A[Partner XML] --> B[AuthN + byte limits]
    B --> C[Secure XML parser]
    C --> D[Trusted XSD validation]
    D --> E[Field/namespace/cardinality checks]
    E --> F[Tenant AuthZ]
    F --> G[Data-only invoice DTO]
    G --> H[DB + trusted PDF template]
    H --> I[Output + audit]
    J[DTD / external entity / include] --> K[Reject]
```

**Bài học:** Parser là lớp đầu tiên ngăn XML sử dụng capability ngoài ý định, nhưng **schema, authorization và các interpreter sau parse** mới bảo đảm đầu ra đúng nghiệp vụ và đúng quyền.

## 41. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “XML chỉ là văn bản nên không thể injection.” | DTD/entity/schema/XInclude/XSLT có các khả năng diễn giải và tải tài nguyên. |
| “Parser mặc định trong thư viện chuẩn luôn an toàn.” | Phụ thuộc provider, version, flags và entrypoint. |
| “Chỉ cần bật secure processing.” | Còn external access, DTD policy, limits và các API khác. |
| “Không cho external general entities là đủ.” | Còn parameter entities, external DTD, schema/include/transform. |
| “Tắt network là ngăn mọi XXE.” | Local file URI hoặc internal entity expansion vẫn tồn tại. |
| “`setExpandEntityReferences(false)` là biện pháp ngăn XXE chính.” | Cần chặn DOCTYPE/external resource từ factory trước parse. |
| “XML parse không lỗi thì an toàn.” | Có thể đúng XML nhưng sai schema/quyền hoặc resource quá lớn. |
| “DTD nội bộ luôn an toàn vì không có URL.” | Entity expansion vẫn có thể gây DoS. |
| “JAXB/XPath/XSLT tự kế thừa security flags của DOM.” | Mỗi API/parser/resolver cần policy riêng. |
| “XSD từ `schemaLocation` của client là đáng tin.” | Schema loading là một nguồn external access riêng. |
| “No-network của lxml cũng chặn local file.” | Chế độ no-network không phải filesystem sandbox. |
| “Một byte limit giải quyết mọi XML DoS.” | Còn depth/node/text/attributes và decompression/transform cost. |
| “Streaming SAX/StAX tự có giới hạn memory.” | Handler vẫn có thể tích lũy state không giới hạn. |
| “Validator từ chối schema sai là đã phân quyền.” | Authorization theo principal/tenant là kiểm tra riêng. |
| “XML có chữ ký hợp lệ thì mọi node đều đáng tin.” | Cần xác định đúng node đã ký và được sử dụng. |
| “Lỗi parser bị che là đã sửa XXE.” | External access có thể xảy ra mà không hiện lỗi. |
| “XML trong database là trusted.” | Stored XML có thể thành second-order injection khi parse lại. |
| “Một test DOM parser đủ cho toàn ứng dụng.” | SAX/StAX/JAXB/schema/XSLT và thư viện khác có đường parse riêng. |

## 42. Checklist review Secure XML parser

- [ ] Đã inventory mọi nơi nhận/parse XML: HTTP, SOAP/SAML, file upload, queue, DB, XSLT, PDF, thư viện bên thứ ba?
- [ ] Có chọn một **parser profile theo use case** và quản lý tập trung?
- [ ] Nếu nghiệp vụ không dùng DTD, parser có **từ chối DOCTYPE** không?
- [ ] External general entities và external parameter entities có bị vô hiệu hóa?
- [ ] External DTD loading có bị chặn?
- [ ] Có giới hạn `ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` hoặc cơ chế tương đương tại đúng factory?
- [ ] XInclude có bị tắt nếu không cần?
- [ ] Secure processing và các hạn mức parser/provider có được kích hoạt và kiểm thử?
- [ ] Cấu hình không được hỗ trợ có **fail closed** thay vì fallback?
- [ ] XML input có byte cap tại ingress và sau decompression?
- [ ] Có giới hạn depth, node count, attributes, text, schema complexity và concurrency?
- [ ] Nếu dùng DOM, có đánh giá memory footprint và khả năng streaming?
- [ ] Java DOM/SAX/StAX/JAXB có dùng đúng secure reader và cleanup đúng vòng đời?
- [ ] SchemaFactory/Validator có chỉ dùng trusted XSD và resolver offline khi cần?
- [ ] XSLT TransformerFactory có chặn external stylesheet/document access và extension functions ngoài nhu cầu?
- [ ] XML Catalog/EntityResolver khi legacy DTD có allowlist và **không fallback**?
- [ ] Python defusedxml/lxml có tắt DTD/external entities và đặt `huge_tree=False` khi phù hợp?
- [ ] .NET XmlReaderSettings có DTD policy, XmlResolver và character limits rõ?
- [ ] PHP/libxml không bật NOENT/DTDLOAD/DTDVALID tùy tiện và không chỉ dựa vào NONET?
- [ ] Go/Node/browser parser có đúng chính sách của package/version đang chạy?
- [ ] Có kiểm tra expanded root name, namespace, schema, cardinality, field type/range?
- [ ] Có bảo vệ XPath/XQuery bằng biến thay vì nối raw expression?
- [ ] XML Signature/SAML có xác thực đúng signed node, claims, audience và replay?
- [ ] Có kiểm tra quyền principal/tenant/field trước khi dùng dữ liệu?
- [ ] Có ngăn đường file/network I/O ở các tầng include/schema/transform/HTTP client?
- [ ] Có test DTD nội bộ, external entity, parameter entity, external DTD, no file/network side effects?
- [ ] Có test XML lớn, deep nesting, compressed content và concurrent requests?
- [ ] Có regression sau khi nâng JDK/.NET/PHP/libxml/Python/Expat/package XML?
- [ ] Error/log/APM có tránh rò raw XML, đường dẫn, URL và secrets?
- [ ] Nếu output XML chuyển thành HTML/JS/SQL/template, đã áp dụng phòng vệ riêng cho sink đó?

## 43. Ghi nhớ

**Secure XML parser** là bộ đọc XML được thiết kế theo **least privilege**: chỉ nhận loại XML cần cho nghiệp vụ, không tự ý resolve **DTD/external entities**, không tải **file/network** hoặc tài nguyên ngoài hợp đồng, và có giới hạn tài nguyên.

Với XML dữ liệu thông thường, cách đơn giản nhất là **từ chối DTD**, tắt external entity/DTD access, không xử lý XInclude, đặt byte/depth/node/resource caps và kiểm tra schema/namespace. Với Java, phải kiểm soát riêng **DOM, SAX, StAX, SchemaFactory, Validator, JAXB và XSLT** theo đúng parser provider. Với Python/.NET/PHP/Go và các package khác, dùng cấu hình/thư viện thích hợp và **kiểm thử hành vi thực**.

XXE prevention không thay **XPath/XQuery variable binding**, **XSD validation**, **XML signature verification**, **authorization**, **SSRF egress control** hay **output encoding**. Một pipeline an toàn phải giữ ranh giới dữ liệu/cú pháp và quyền truy cập ở **mọi bước**, không chỉ ở hàm parse đầu tiên.

**Bất biến quan trọng:** **XML từ nguồn chưa tin cậy chỉ được mô tả dữ liệu theo hợp đồng; nó không được tự quyết định parser sẽ đọc tài nguyên ngoài, đánh giá thêm ngôn ngữ hay sử dụng quyền của process vượt khỏi chức năng được phép.**

