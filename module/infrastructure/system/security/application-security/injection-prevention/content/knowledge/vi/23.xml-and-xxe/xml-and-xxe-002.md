# Disable external entities: vô hiệu hóa thực thể XML bên ngoài để ngăn XXE

## 1. Tại sao phải vô hiệu hóa external entities?

**XML (Extensible Markup Language)** được dùng trong API, SOAP, tài liệu văn phòng, file cấu hình, chứng từ, thông điệp tích hợp và nhiều hệ thống doanh nghiệp. XML parser không chỉ đọc các tag và thuộc tính: tùy cấu hình, nó còn có thể xử lý **Document Type Definition (DTD)**, khai báo **entity** và tham chiếu đến tài nguyên bên ngoài.

**XML External Entity (XXE)** là nhóm rủi ro xuất hiện khi parser xử lý một tài liệu XML không tin cậy và được phép truy xuất hoặc thay thế nội dung từ một **external entity**. Hậu quả có thể bao gồm đọc file ngoài quyền nghiệp vụ, yêu cầu mạng từ server (SSRF), rò rỉ dữ liệu qua thông báo lỗi hoặc kênh phụ, và tiêu thụ tài nguyên. Những kết quả cụ thể phụ thuộc parser, quyền của process, hệ điều hành, quyền mạng và cách ứng dụng dùng kết quả parse.

Ví dụ, một service nhận XML hợp đồng do đối tác gửi. Nếu service chỉ cần các phần tử như `<contract>`, `<id>` và `<amount>`, nó **không có lý do nghiệp vụ** để cho XML của đối tác yêu cầu parser tải file cục bộ hoặc truy cập một URL tùy ý.

**Quy tắc ưu tiên: nếu không cần DTD, hãy từ chối DTD và external entity resolution ngay tại XML parser.** Nếu bắt buộc có DTD, phải thiết kế một chính sách riêng về nguồn tài nguyên, entity resolver, giới hạn tài nguyên và kiểm thử tương thích; không chỉ bật một tùy chọn bất kỳ rồi coi là an toàn.

Bài **“Disable external entities”** thuộc chương **XML và XXE** của mô-đun **Injection Prevention**. Bản chất vấn đề giống SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection: dữ liệu không tin cậy vượt ranh giới và được diễn giải như **chỉ dẫn có tác động**. Với XML, chỉ dẫn ấy có thể nằm trong DTD, external entity, schema reference, stylesheet import hoặc cơ chế nạp tài nguyên khác.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt XML element/attribute, entity, DTD, external general entity và external parameter entity.
2. Hiểu vì sao vô hiệu hóa **external entity resolution** và từ chối **DOCTYPE/DTD** giúp giảm nguy cơ XXE.
3. Cấu hình Java JAXP DOM, SAX và StAX theo chính sách **fail closed** cho XML không tin cậy.
4. Nhận ra đường xử lý phụ qua XSLT, XSD/schema, XInclude, XPath, JAXB, SOAP và các thư viện wrap parser.
5. Biết giới hạn của `FEATURE_SECURE_PROCESSING`, `setExpandEntityReferences(false)` và biện pháp network-level.
6. Xây ma trận kiểm thử xác minh parser **không đọc file, không gửi request mạng, không mở rộng entity**.
7. Chọn một thiết kế phù hợp khi ứng dụng thật sự cần xử lý DTD hoặc tài liệu XML phức tạp.

## 2. Entity và DTD trong XML hoạt động như thế nào?

Một XML bình thường có thể chứa **predefined entities** như `&amp;` để biểu diễn ký tự `&` hoặc `&lt;` để biểu diễn `<`. Parser cần xử lý chúng để đọc văn bản XML hợp lệ. Các thực thể định nghĩa sẵn này **không đòi truy cập file hoặc mạng**.

XML cũng có thể khai báo entity trong DTD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE message [
  <!ENTITY greeting "Xin chào">
]>
<message>&greeting;</message>
```

Ở đây `greeting` là một **internal general entity** có giá trị literal. Nếu parser cho phép DTD và entity expansion, kết quả văn bản của `message` có thể là `Xin chào`.

Vấn đề lớn hơn là DTD cho phép một entity tham chiếu **nguồn ngoài**, tùy loại và cấu hình:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE message [
  <!ENTITY sample SYSTEM "file:///tmp/xxe-lab-canary.txt">
]>
<message>&sample;</message>
```

Đây là **mẫu thử minh họa trong phòng lab**: file giả `/tmp/xxe-lab-canary.txt` chỉ được tạo bởi người kiểm thử trong môi trường cô lập. Một parser không an toàn có thể thử đọc đường dẫn đó để thay thế `&sample;`. Parser được harden theo chính sách “không DTD” phải **từ chối tài liệu ngay khi gặp `DOCTYPE`**, trước khi đọc file.

Không dùng file nhạy cảm thật, metadata endpoint của hạ tầng hay hệ thống mạng ngoài phạm vi được cấp phép để “xác nhận XXE”. Một file canary riêng và fake HTTP endpoint trong test là đủ.

### Các khái niệm quan trọng

| Thành phần | Ý nghĩa | Mối liên hệ với XXE |
| --- | --- | --- |
| Element/attribute | Cấu trúc dữ liệu XML thông thường | Bản thân tag không đòi giải quyết external entity. |
| Predefined entity | Ví dụ `&amp;`, `&lt;`, `&quot;` | Cần cho XML bình thường, không phải external fetch. |
| Internal general entity | Entity định nghĩa trong DTD với chuỗi nội bộ | Có thể góp phần gây entity expansion DoS khi lồng/nhân rộng. |
| External general entity | Entity tham chiếu tài nguyên ngoài, có thể được dùng trong nội dung | Có thể dẫn tới file read/SSRF nếu parser cho phép. |
| External parameter entity | Entity sử dụng trong ngữ cảnh DTD, ký hiệu tham chiếu bằng `%...;` | Có thể khiến parser nạp thêm DTD hoặc tài nguyên liên quan. |
| External DTD | DTD được khai báo bằng `SYSTEM`/`PUBLIC` | Parser có thể tải tài nguyên ngoài trước hoặc trong lúc parse. |
| XInclude | Cơ chế `xi:include` theo xử lý XML riêng | Không phải entity trong DTD; cần policy/tùy chọn riêng. |
| XSD/XSLT import | Tham chiếu schema/stylesheet khác | Không phải external general entity; là bề mặt tải tài nguyên bổ sung. |

**Phân biệt:** “disable external entities” không chỉ là thay thế `&file;` bằng chuỗi rỗng. Phải ngăn parser **thực hiện truy xuất ngoài** và không để một đường khác như external DTD/parameter entity tiếp tục hoạt động.

## 3. Luồng khai thác và ranh giới tin cậy

```mermaid
flowchart TD
    A["XML từ HTTP, queue, file upload, đối tác"] --> B{"Parser cho phép DTD / external access?"}
    B -->|"Có"| C["DTD / entity / resolver"]
    C --> D["Truy xuất file hoặc URL bên ngoài"]
    D --> E["SSRF, rò rỉ thông tin, tiêu thụ tài nguyên"]
    B -->|"Không: reject DOCTYPE + deny resolution"| F["Parse phần tử/thuộc tính hợp lệ"]
    F --> G["Validate schema + authorization"]
    G --> H["Xử lý nghiệp vụ với quota"]
    A --> I["Input-size limit và timeout"]
```

Có ba điểm cần tách biệt:

1. **Nguồn XML không tin cậy:** client, file được upload, database chứa XML do đối tác nhập, queue hoặc hệ thống tích hợp.
2. **Sink XML parser:** `DocumentBuilder`, `SAXParser`, `XMLInputFactory`, thư viện SOAP hoặc công cụ xử lý tài liệu dùng XML parser bên dưới.
3. **Quyền hiệu lực:** parser có quyền đọc file, truy cập network và tài nguyên của process chạy service. Parser không kiểm tra “người gửi XML có quyền đọc file này hay không” chỉ vì ứng dụng đã xác thực user.

Nếu service chạy với quyền rộng và được phép kết nối mạng nội bộ, XXE có thể vượt khỏi những thứ client được phép truy cập qua API. **Giảm quyền process và hạn chế egress** là phòng vệ chiều sâu, nhưng không thay được cấu hình parser.

## 4. Chính sách an toàn ưu tiên: từ chối DTD và chặn toàn bộ external resolution

Với API chỉ cần XML như dữ liệu, cấu hình nên đặt mục tiêu:

- **Không chấp nhận `DOCTYPE`/DTD** nếu nghiệp vụ không cần.
- **Không nạp external general entities**.
- **Không nạp external parameter entities**.
- **Không nạp external DTD**.
- **Không cho XInclude tự động đọc tài nguyên** nếu không cần.
- **Không cho schema/XSLT processor tự fetch tài nguyên bên ngoài** ngoài chính sách được duyệt.
- **Giới hạn độ lớn, độ sâu, số phần tử và thời gian xử lý** theo yêu cầu thực tế.
- **Fail closed** nếu parser hoặc phiên bản thư viện không hỗ trợ một tùy chọn bảo mật bắt buộc.

| Chính sách | Lợi ích | Ghi chú |
| --- | --- | --- |
| Reject DTD/DOCTYPE | Cắt đường khai báo entity tùy ý và nhiều loại entity expansion | Ưu tiên khi dữ liệu nghiệp vụ không cần DTD. |
| Disable external-general-entities | Giảm khả năng mở rộng external general entity | Không tự chặn mọi parameter entity/external DTD. |
| Disable external-parameter-entities | Giảm khả năng nạp external parameter entity trong DTD | Cần kết hợp bảo vệ DTD và external subset. |
| Disable load-external-dtd | Tránh nạp external DTD trong non-validating parse, nếu parser hỗ trợ | Không giải quyết mọi đường nạp tài nguyên. |
| Restrict ACCESS_EXTERNAL_DTD | Giới hạn giao thức được phép khi JAXP truy xuất DTD/entities | Chuỗi rỗng thường biểu thị không cho external protocol. |
| Disable XInclude | Không tự xử lý include từ document | Tùy chọn riêng, không giống DTD entity. |
| Secure processing + resource quotas | Giảm một số dạng tiêu thụ tài nguyên | Không thay thế từ chối external resolution. |

**Điều quan trọng:** tính năng có thể khác theo implementation, phiên bản Java/JAXP, runtime provider hoặc thư viện wrap. **Thiết lập một property rồi bỏ qua exception là anti-pattern.** Nếu bảo vệ bắt buộc không được áp dụng, hệ thống phải từ chối sử dụng parser đó hoặc chuyển qua parser đã được xác minh.

## 5. Java DOM: cấu hình DocumentBuilderFactory an toàn

Trong Java, nhiều code dùng `DocumentBuilderFactory` để nhận `Document` từ XML. Đây là một điểm cấu hình quan trọng.

### 5.1. Anti-pattern: parser mặc định cho XML không tin cậy

```java
// KHÔNG NÊN dùng mặc định không kiểm soát cho XML không tin cậy.
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
DocumentBuilder builder = factory.newDocumentBuilder();
Document doc = builder.parse(untrustedXmlInputStream);
```

Nhìn bề ngoài, code chỉ parse dữ liệu. Nhưng hành vi DTD, external entity, XInclude và giới hạn tài nguyên phụ thuộc provider/runtime. Không được **giả định an toàn** chỉ vì một máy dev chưa quan sát thấy request ngoài.

### 5.2. Mẫu fail-closed: cấm DOCTYPE và external entities

Ví dụ Java 17 dùng JAXP API, phù hợp khi ứng dụng **không cần DTD**:

```java
import java.io.IOException;
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;
import org.xml.sax.helpers.DefaultHandler;

public final class SafeDomXml {
    private SafeDomXml() {}

    private static DocumentBuilder newSafeBuilder() {
        try {
            DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();

            factory.setNamespaceAware(true);
            factory.setValidating(false);
            factory.setXIncludeAware(false);
            factory.setExpandEntityReferences(false);

            // Chặn DTD ngay từ đầu: chính sách quan trọng nhất
            // khi business XML không cần DOCTYPE.
            factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true
            );

            // Các lớp phụ, phòng trường hợp cấu hình/parser thay đổi.
            factory.setFeature(
                "http://xml.org/sax/features/external-general-entities",
                false
            );
            factory.setFeature(
                "http://xml.org/sax/features/external-parameter-entities",
                false
            );
            factory.setFeature(
                "http://apache.org/xml/features/nonvalidating/load-external-dtd",
                false
            );

            factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true
            );

            // JAXP: không cho external protocol truy cập DTD/schema.
            factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
            factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

            DocumentBuilder builder = factory.newDocumentBuilder();

            // Defense in depth: nếu parser cố resolve external ID,
            // chặn thay vì tự chọn file/network.
            builder.setEntityResolver((publicId, systemId) -> {
                throw new SAXException(
                    "External XML entity resolution denied"
                );
            });

            // Tránh lỗi parse bị in ra stderr theo mặc định;
            // xử lý lỗi nhất quán ở caller.
            builder.setErrorHandler(new DefaultHandler() {
                @Override
                public void fatalError(
                    org.xml.sax.SAXParseException error
                ) throws SAXException {
                    throw error;
                }
            });

            return builder;
        } catch (ParserConfigurationException
                 | IllegalArgumentException
                 | UnsupportedOperationException ex) {
            // Không âm thầm quay về parser không được harden.
            throw new IllegalStateException(
                "Secure XML parser configuration unavailable", ex
            );
        }
    }

    public static Document parse(InputStream xml)
            throws IOException, SAXException {
        if (xml == null) {
            throw new IllegalArgumentException("XML input missing");
        }
        // Caller phải giới hạn số byte và timeout trước khi tới đây.
        return newSafeBuilder().parse(xml);
    }
}
```

### 5.3. Vì sao cần nhiều tùy chọn?

| Cấu hình trong ví dụ | Mục đích |
| --- | --- |
| `disallow-doctype-decl = true` | Từ chối tài liệu có DOCTYPE, kể cả internal DTD vô hại theo nghiệp vụ. |
| `external-general-entities = false` | Không cho external general entity được xử lý theo cách mở rộng thông thường. |
| `external-parameter-entities = false` | Hạn chế external parameter entity trong DTD. |
| `load-external-dtd = false` | Tránh parser tự tải external DTD ở nhánh non-validating phù hợp. |
| `ACCESS_EXTERNAL_DTD = ""` | Không cho protocol bên ngoài khi truy cập DTD/entities qua JAXP. |
| `ACCESS_EXTERNAL_SCHEMA = ""` | Hạn chế truy cập external schema nếu đường parse liên quan. |
| `setXIncludeAware(false)` | Không bật xử lý XInclude tự động. |
| `setExpandEntityReferences(false)` | Điều khiển cách DOM thể hiện entity references ở một số parser; **không phải biện pháp chính chống XXE**. |
| `FEATURE_SECURE_PROCESSING` | Yêu cầu giới hạn/bảo vệ parser hỗ trợ; vẫn phải chặn DTD/external access rõ ràng. |
| `EntityResolver` từ chối | Phòng vệ chiều sâu nếu code cố resolve một public/system ID. |

**Không “tắt” một cấu hình đã thất bại.** Nếu `setFeature` hoặc `setAttribute` ném lỗi vì không hỗ trợ, không tiếp tục dùng `DocumentBuilderFactory.newInstance()` theo mặc định. Một provider không hỗ trợ chính sách của ứng dụng phải bị loại khỏi đường parse XML ít tin cậy.

### 5.4. Những giới hạn còn lại

- `setExpandEntityReferences(false)` không bảo đảm chặn parser đọc file/network trước khi xây DOM; đừng dùng riêng nó.
- `setValidating(false)` không đồng nghĩa “không nạp external DTD” trên mọi parser.
- `FEATURE_SECURE_PROCESSING` không phải cờ “XXE off” phổ quát; cần chính sách cho các external access properties.
- `InputStream` có thể rất lớn hoặc chậm; timeout/byte quota phải được áp trước/ngoài parser.
- Parser XML không xác thực người dùng có quyền đọc resource/record nghiệp vụ; authorization vẫn phải đặt ở service layer.
- Với ứng dụng có nhiều đường parse, một helper an toàn chỉ bảo vệ những callsite **thực sự sử dụng helper đó**.

## 6. Java SAX: chặn external access trong luồng sự kiện

**SAX (Simple API for XML)** là parser theo sự kiện, hữu ích khi không cần giữ toàn bộ DOM trong RAM. SAX không tự miễn nhiễm XXE: nếu parser vẫn xử lý DTD/external entity, luồng sự kiện vẫn có thể xuất phát từ dữ liệu đã được truy xuất ngoài.

Mẫu Java dùng chính sách từ chối DTD:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;
import org.xml.sax.XMLReader;
import org.xml.sax.helpers.DefaultHandler;

public final class SafeSaxXml {
    public static void parse(InputStream input) throws Exception {
        if (input == null) {
            throw new IllegalArgumentException("XML input missing");
        }
        SAXParserFactory factory = SAXParserFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setValidating(false);
        factory.setXIncludeAware(false);

        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );
        factory.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        XMLReader reader =
            factory.newSAXParser().getXMLReader();

        reader.setEntityResolver((publicId, systemId) -> {
            throw new SAXException(
                "External SAX entity denied"
            );
        });
        reader.setErrorHandler(new DefaultHandler() {
            @Override
            public void error(
                org.xml.sax.SAXParseException ex
            ) throws SAXException {
                throw ex;
            }

            @Override
            public void fatalError(
                org.xml.sax.SAXParseException ex
            ) throws SAXException {
                throw ex;
            }
        });
        reader.setContentHandler(new DefaultHandler());
        reader.parse(new InputSource(input));
    }
}
```

Ví dụ phục vụ **cấu hình parser**; `DefaultHandler` hiện không xử lý record nghiệp vụ. Trong ứng dụng thật, handler phải kiểm tra tag, thuộc tính, giới hạn số phần tử/độ sâu và chỉ tạo dữ liệu theo schema đã duyệt.

**Lưu ý triển khai:** `SAXParserFactory.setFeature(...)` có thể không được hỗ trợ bởi một provider. Đó phải là **lỗi cấu hình dừng xử lý**, không phải lý do để bỏ tùy chọn. Với stack SAX sử dụng `XMLReader` được tạo từ nơi khác, cần xác minh chính reader cuối cùng (và có thể đặt external access restrictions trên `SAXParser`/`XMLReader` khi implementation hỗ trợ), không chỉ factory đã tạo nhưng không được dùng.

## 7. Java StAX: đừng mặc định streaming là chống XXE

**StAX (Streaming API for XML)** cho phép ứng dụng đọc từng sự kiện hoặc token. Dù streaming tránh xây toàn bộ DOM, XML parser vẫn phải quyết định có đọc DTD/external entity hay không.

Các property quan trọng trong `XMLInputFactory`:

- `XMLInputFactory.SUPPORT_DTD`: đặt `false` khi ứng dụng không cần DTD.
- `XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES`: đặt `false` để chặn external entities.
- `XMLConstants.ACCESS_EXTERNAL_DTD`: khi provider hỗ trợ, đặt chuỗi rỗng để không cho external access protocol.
- `XMLResolver`: có thể đặt resolver chủ động từ chối việc nạp entity ngoài.

Ví dụ fail closed với một provider hỗ trợ các property cần thiết:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class SafeStaxXml {
    public static void parse(InputStream input)
            throws XMLStreamException {

        XMLInputFactory factory = XMLInputFactory.newFactory();

        try {
            factory.setProperty(
                XMLInputFactory.SUPPORT_DTD, Boolean.FALSE
            );
            factory.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
                Boolean.FALSE
            );
            factory.setProperty(
                XMLConstants.ACCESS_EXTERNAL_DTD, ""
            );
        } catch (IllegalArgumentException ex) {
            throw new IllegalStateException(
                "Secure StAX configuration not supported", ex
            );
        }

        factory.setXMLResolver(
            (publicId, systemId, baseURI, namespace) -> {
                throw new XMLStreamException(
                    "External StAX entity denied"
                );
            }
        );

        XMLStreamReader reader =
            factory.createXMLStreamReader(input);
        try {
            while (reader.hasNext()) {
                int event = reader.next();
                if (event == XMLStreamConstants.DTD) {
                    throw new XMLStreamException(
                        "DOCTYPE is not allowed"
                    );
                }
                // Xử lý các event START_ELEMENT, CHARACTERS...
                // với schema và giới hạn tài nguyên riêng.
            }
        } finally {
            reader.close();
        }
    }
}
```

**Cảnh báo tương thích:** không phải provider nào cũng hỗ trợ mọi property theo cùng cách, và `SUPPORT_DTD = false` không bảo đảm parser nào cũng phát ra event DTD để ứng dụng từ chối. Mã trên kiểm tra event khi có, nhưng **cần regression test với parser thực**: tài liệu có DOCTYPE phải được từ chối theo chính sách, hoặc ít nhất phải chắc chắn không external access/entity expansion nếu đó là chính sách chấp nhận. Nếu yêu cầu bắt buộc là “mọi DOCTYPE đều bị từ chối”, phải dùng parser/tiền xử lý có cơ chế từ chối DOCTYPE đã được xác minh; đừng chỉ tin hai property StAX.

Nếu parser không hỗ trợ `ACCESS_EXTERNAL_DTD` và service chủ trương fail closed, hãy thay provider/cấu hình hoặc chọn một parser khác đã được kiểm chứng; không đơn giản loại dòng cấu hình rồi tiếp tục.

## 8. XXE khác XPath injection như thế nào?

XML thường được parse rồi mới truy vấn bằng **XPath**. Hai lỗi nằm ở **hai trust boundary khác nhau**:

```text
Untrusted XML
    |
    v
[XML Parser] <-- XXE nếu DTD/external entities được bật
    |
    v
DOM / event model
    |
    v
[XPath engine] <-- XPath injection nếu raw input ghép thành expression
    |
    v
Business data / authorization
```

Một parser được harden chống XXE **không tự làm cho XPath expression được ghép chuỗi trở nên an toàn**. Ngược lại, một XPath expression dùng variable binding an toàn **không chặn parser trước đó đọc external DTD**.

Ví dụ anti-pattern ở giai đoạn XPath:

```java
// KHÔNG AN TOÀN nếu rawUserId đến từ client.
String xpath = "/users/user[@id='" + rawUserId + "']";
```

Hướng thay thế: giữ XPath expression cố định và dùng XPath variable resolver/parameter binding khi API cung cấp, hoặc thực hiện lọc trong Java trên DOM đã được parse an toàn. Đồng thời kiểm tra quyền truy cập record, không chỉ giá trị expression.

**Nguyên tắc:** với pipeline gồm parser, validator, XPath, XSLT và serializer, phải harden **từng parser/evaluator** đang có quyền xử lý dữ liệu không tin cậy.

## 9. XSLT và TransformerFactory: chặn import, include và document()

**XSLT (Extensible Stylesheet Language Transformations)** có thể biến XML thành HTML, text hoặc XML khác. Một stylesheet có thể tham chiếu stylesheet/tài nguyên khác thông qua `xsl:include`, `xsl:import` hoặc hàm `document()` tùy phiên bản và implementation. Đây là bề mặt truy xuất ngoài **không chỉ thuộc DTD entities**.

Khi ứng dụng dùng Java JAXP `TransformerFactory`, cần giới hạn giao thức external access:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.TransformerException;

public final class SafeXsltFactory {
    public static TransformerFactory newFactory() {
        TransformerFactory factory =
            TransformerFactory.newInstance();

        try {
            factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true
            );
            factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_DTD, ""
            );
            factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_STYLESHEET, ""
            );
        } catch (TransformerException
                 | IllegalArgumentException ex) {
            throw new IllegalStateException(
                "Secure XSLT configuration unavailable", ex
            );
        }

        factory.setURIResolver((href, base) -> {
            throw new TransformerException(
                "External stylesheet/document URI denied"
            );
        });
        return factory;
    }
}
```

**Không nhầm lẫn:** `ACCESS_EXTERNAL_STYLESHEET` hạn chế các giao thức được phép khi processor truy xuất stylesheet/document ngoài theo JAXP policy. `URIResolver` chủ động từ chối làm lớp bổ sung. Không xem tính năng của một XSLT engine là giống hệt engine khác; kiểm tra cả provider, version, extensions và cách stylesheet được tạo.

Nếu nguồn XML được đưa trực tiếp vào `StreamSource` để transformer parse, **transformer có thể tự thực hiện XML parsing**. Cần bảo đảm các hạn chế thực sự áp cho đường parse đó. Một lựa chọn rõ ràng là parse input thành **DOM qua `SafeDomXml`** rồi truyền `DOMSource` vào transformer, đồng thời dùng transformer đã harden để kiểm soát XSLT.

**Không cho user gửi raw XSLT stylesheet** vào backend có quyền cao chỉ vì external access đã bị cấm: chính XSLT là một ngôn ngữ có sức mạnh tính toán và khả năng mở rộng. Với stylesheet do người dùng viết, phải áp chính sách source, extension functions, quyền và resource limits riêng.

## 10. XSD / SchemaFactory: nguồn schema cũng có thể nạp tài nguyên

**XML Schema (XSD)** hỗ trợ `xs:include`, `xs:import` và những tham chiếu liên quan. Trong một hệ thống validate XML, schema được lấy từ file cấu hình hay URL có thể dẫn tới **network/file access** nếu không được giới hạn.

Java JAXP có `SchemaFactory`:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;
import org.xml.sax.SAXException;

public final class SafeXsdFactory {
    public static SchemaFactory newFactory() throws SAXException {
        SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI
        );

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );

        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        factory.setResourceResolver(
            (type, namespaceURI, publicId, systemId, baseURI) -> {
                throw new IllegalStateException(
                    "External schema resource denied"
                );
            }
        );

        return factory;
    }
}
```

Với một schema **cố định, đã được duyệt** do server lưu, ứng dụng có thể biên dịch schema từ file/resource nội bộ. Nếu schema cần import/include, hãy cân nhắc một **catalog hoặc resolver allowlist** chỉ ánh xạ những identifier đã duyệt sang tài nguyên local, không chấp nhận URL tùy ý.

Cần xét **validator** được tạo từ schema: `Validator`/`ValidatorHandler` có các property và resource resolver riêng trong JAXP. Không tự giả định các giới hạn trên `SchemaFactory` đủ cho mọi đường nạp tài nguyên ở giai đoạn validation. Nếu validation nhận XML dưới dạng `StreamSource` và parser được chọn ngầm, hãy kiểm tra/harden parser đó, hoặc cung cấp nguồn đã được parse an toàn.

Khi một tài liệu XML mang `xsi:schemaLocation`, **không** dùng URL trong tài liệu như chỉ thị được phép tải schema theo mặc định. Schema nào được dùng phải do ứng dụng quyết định theo loại dữ liệu và phiên bản đã duyệt.

## 11. XInclude, JAXB, SOAP và các wrapper: kiểm tra parser thực sự được gọi

Một hệ thống hiếm khi chỉ có một lời gọi `DocumentBuilder.parse`. XML cũng được đọc bởi:

- JAXB `Unmarshaller`, XML binding và data serialization framework.
- SOAP/SAML/XML security stack hoặc web-service client.
- SVG/document parser, công cụ xử lý file Office/XML, metadata extractor.
- XML-to-JSON converter, XPath/XQuery library, DOM traversal utilities.
- XSLT/Schema validation hoặc plugin nhận `StreamSource`, `SAXSource`, `DOMSource`.

Với **JAXB**, cấu hình của `Unmarshaller` không mặc nhiên kiểm soát mọi external fetch của parser mà nó tạo ngầm. Hướng dễ kiểm soát hơn là tạo một `XMLStreamReader` hoặc `SAXSource` đã được cấu hình an toàn rồi đưa vào unmarshaller, đồng thời xác minh thư viện/phiên bản và mọi bước validation/attachment processing của stack.

**XInclude** là cơ chế nạp tài nguyên độc lập với external entity DTD. Với DOM/SAX factory cần `setXIncludeAware(false)` khi không cần. Nếu một bộ xử lý khác tự hỗ trợ XInclude sau parse, chính bộ xử lý đó cũng phải có policy về include/resource resolution.

Một nguyên tắc review hữu ích:

> **Cấu hình bảo mật chỉ có hiệu lực trên parser/processor thực sự xử lý bytes hoặc source của request.**

Không đủ nếu code tạo một `SafeDomXml` rồi bỏ qua nó, để một thư viện bên thứ ba parse lại XML gốc theo cấu hình mặc định ở một giai đoạn khác.

## 12. Python và .NET: cùng nguyên tắc, API khác nhau

### 12.1. Python: dùng defusedxml cho XML không tin cậy

Python có nhiều XML parser và wrapper với hành vi khác nhau. Với XML ít tin cậy, `defusedxml` cung cấp các API thay thế phù hợp cho nhiều nhu cầu nhằm từ chối DTD/entity nguy hiểm.

Ví dụ dùng API `defusedxml.ElementTree`:

```python
from defusedxml.ElementTree import fromstring

def parse_partner_xml(raw_xml: bytes):
    if not isinstance(raw_xml, bytes):
        raise TypeError("XML body must be bytes")
    if len(raw_xml) > 1_000_000:
        raise ValueError("XML_TOO_LARGE")

    # Từ chối DTD, entity declarations và external references.
    return fromstring(
        raw_xml,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True,
    )
```

Đây không phải lý do để bỏ giới hạn đầu vào hoặc xác thực cấu trúc tài liệu. **Cần kiểm thử đúng phiên bản defusedxml và XML backend triển khai**; parse một tài liệu cực lớn hoặc quá sâu vẫn có thể gây tốn CPU/RAM ở các lớp xử lý khác.

Nếu đang dùng `lxml` hoặc một XML library khác, không giả định các tham số của `defusedxml` có thể dùng nguyên xi. Xác minh rõ `resolve_entities`, `no_network`, `load_dtd`, validation và resolver theo tài liệu của parser thật. Chỉ bật `no_network` không tự có nghĩa đã chặn mọi file cục bộ.

### 12.2. .NET: XmlReaderSettings với DTD bị cấm

Ví dụ C# cho một XML document không cần DTD:

```csharp
using System;
using System.IO;
using System.Xml;

public static class SafeXmlRead
{
    public static void Parse(string xml)
    {
        if (xml is null || xml.Length > 1_000_000)
            throw new ArgumentException("Invalid XML size");

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 1_000_000,
            MaxCharactersFromEntities = 10_000
        };

        using var reader = XmlReader.Create(
            new StringReader(xml), settings
        );

        while (reader.Read())
        {
            // Đọc hoặc xây dữ liệu nghiệp vụ có giới hạn.
        }
    }
}
```

`DtdProcessing.Prohibit` từ chối DTD theo chính sách. `XmlResolver = null` loại khả năng resolver tự truy cập tài nguyên ngoài trong ngữ cảnh này. Các hạn mức `MaxCharactersInDocument` và `MaxCharactersFromEntities` giúp giảm rủi ro resource exhaustion nhưng không thay thế việc cấm DTD.

Hành vi mặc định khác nhau tùy API/.NET version; **cấu hình rõ ràng và kiểm thử** đáng tin hơn việc viện dẫn mặc định của một runtime bất kỳ. Nếu dùng `XmlDocument`, `XDocument`, XSLT hoặc một API wrapper, cần xem đường đọc XML thực sự; có thể truyền `XmlReader` được cấu hình an toàn vào API tương ứng.

## 13. Giới hạn tài nguyên: chặn entity expansion chưa phải hết DoS

XXE thường được nhắc tới cùng **entity expansion attacks**. Một XML document chứa internal entities lồng nhau, hoặc một cấu trúc XML cực lớn, có thể gây tốn CPU/RAM ngay cả khi không tải file/network.

Nếu **từ chối DTD hoàn toàn**, nhiều kỹ thuật entity expansion dựa trên DTD sẽ không hoạt động. Tuy nhiên, hệ thống vẫn phải xét những yếu tố khác:

| Tài nguyên | Rủi ro | Cơ chế bảo vệ |
| --- | --- | --- |
| Số byte XML | Request/file quá lớn | Giới hạn upload/request body/stream trước parser. |
| Độ sâu element | DOM/logic nghiệp vụ tiêu thụ stack/RAM | Giới hạn độ sâu trong parser/handler hoặc validator. |
| Số node/attribute | Cấu trúc nhiều đối tượng | Giới hạn tổng node/attribute và số record. |
| Entity expansion | Nhân rộng nội dung trong DTD | Reject DTD; nếu bắt buộc dùng DTD thì quota expansion. |
| External entity fetch | Truy xuất file/mạng ngoài | Deny resolution; network egress policy phụ trợ. |
| Thời gian parse | Tài liệu phức tạp hoặc slow stream | Timeout, cancellation, worker quota. |
| Schema/XSLT processing | Import, recursion, transform phức tạp | Chỉ nguồn trusted, quotas và deadline. |
| Concurrency | Nhiều tác vụ parse đồng thời | Rate limit, queue/worker limits. |
| Log/exception | Error output phình to hoặc rò rỉ path | Log có giới hạn và redaction. |

**Không có một cờ duy nhất** giải quyết toàn bộ DoS XML. Giảm quyền, quotas và quan sát ở service/infra là phòng vệ chiều sâu. Nếu XML đặc biệt phức tạp hoặc đến từ nguồn đối kháng, có thể cần worker process/container cách ly với hạn mức CPU, memory, file descriptor và network.

### Đặt giới hạn trước và sau parser

- **Trước:** HTTP body/upload max size, read deadline, content type/schema hợp lệ, định tuyến tới đúng XML parser đã harden.
- **Trong:** chặn DTD, external access, entity expansion; giới hạn số event/element/depth và tốc độ xử lý theo library.
- **Sau:** xác thực cấu trúc dữ liệu/giá trị nghiệp vụ và quyền trên record; không tin mọi field vừa parse là được phép.
- **Ở hạ tầng:** hạn chế egress/network, file permissions, CPU/memory/concurrency và audit khi lỗi parse tăng đột biến.

## 14. Nếu nghiệp vụ thật sự cần DTD thì sao?

Một số hệ thống cũ dùng DTD để kiểm tra tài liệu hoặc hỗ trợ entity nội bộ. Khi đó chính sách “cấm mọi DTD” có thể không áp dụng trực tiếp, nhưng **không nên bật mặc định mọi external entity** để ứng dụng chạy lại.

Hướng xử lý theo thứ tự ưu tiên:

1. **Thiết kế lại hợp đồng** nếu có thể: chuyển sang XML Schema/JSON Schema do server quản lý, thay entity trong tài liệu bằng dữ liệu rõ ràng hoặc bản định dạng mới.
2. Nếu cần internal DTD/entity, đánh giá parser có hỗ trợ cho phép một tập rất hẹp nhưng **không truy cập external** và áp giới hạn entity expansion hay không. Không mặc định bỏ cấm DOCTYPE mà thiếu kiểm thử.
3. Nếu cần external DTD/XSD **đáng tin**, dùng catalog/resolver allowlist ánh xạ một số identifier cụ thể tới tài nguyên local được phát hành cùng ứng dụng.
4. Không nhận URL `SYSTEM`/`PUBLIC` từ tài liệu user rồi tự fetch ngoài.
5. Áp quota độ lớn DTD, số entity, recursion, depth, CPU/RAM và timeout; tách xử lý vào worker ít quyền khi cần.
6. Ghi nhận người quản trị nào được thay DTD/catalog và pipeline cập nhật dependency; bảo vệ file khỏi upload/ghi đè bởi user.
7. Test cả trường hợp hợp lệ và trường hợp bị từ chối trên đúng provider/version; không suy luận từ môi trường dev.

**Không dùng `EntityResolver` trả về `null` để “từ chối” external reference** nếu API đó xem `null` là tín hiệu cho parser tiếp tục resolution mặc định. Khi cần fail closed, resolver nên ném lỗi rõ ràng hoặc trả một nguồn an toàn được kiểm soát theo hợp đồng, và các access properties vẫn phải hạn chế bên dưới.

## 15. Ma trận kiểm thử chống XXE và external entity resolution

Nên kiểm thử bằng tài liệu XML tối thiểu trong một **môi trường QA cô lập**, có file canary và fake HTTP server do nhóm kiểm thử sở hữu. Không thử truy cập file hệ thống thật, tài nguyên metadata cloud hoặc URL nội bộ ngoài phạm vi được cấp phép.

| Ca kiểm thử | XML/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| XML hợp lệ không DTD | `<order><id>42</id></order>` | Parse và validate nghiệp vụ thành công. |
| Predefined entity | `<name>A &amp; B</name>` | Parser đọc đúng text `A & B`. |
| Internal DOCTYPE | DTD khai báo entity literal | **Bị từ chối** nếu policy không cho DTD. |
| External general entity | `SYSTEM` trỏ file canary giả | Reject; file **không** được đọc. |
| External parameter entity | DTD có reference tới fake resource | Reject; không nạp resource. |
| External DTD | DOCTYPE trỏ fake HTTP server | Reject; server không ghi nhận request. |
| File URI | `file:///tmp/xxe-lab-canary.txt` | Không mở file; path không hiện ở response. |
| HTTP URI | URL fake endpoint test | Không phát sinh DNS/network request. |
| URL dùng host gần giống | Test DTD system ID hợp lệ cú pháp | Vẫn reject, không dựa vào allowlist string mơ hồ. |
| `PUBLIC` external ID | DOCTYPE với public/system identifiers | Không resolve. |
| Entity expansion lồng nhau | DTD có nhiều internal entities | Reject DTD trước expansion. |
| XML không đóng tag | XML malformed | Lỗi parse có kiểm soát, không leak file/path. |
| XML sâu nhiều tầng | Nhiều element lồng | Bị quota depth chặn, không làm treo service. |
| Số node/attribute lớn | XML phình to | Bị size/node limits chặn. |
| Kích thước body quá lớn | Vượt max byte | Bị từ chối trước hoặc trong streaming. |
| Slow request stream | Gửi từng byte rất chậm | Bị timeout/read deadline chặn. |
| XInclude | Tài liệu có `xi:include` | Không tự tải include theo policy. |
| External XSD import | Schema cố tải fake HTTP resource | Không fetch; validation fail closed. |
| `xsi:schemaLocation` | Caller gợi ý schema URL ngoài | Parser/validator không dùng ngoài registry. |
| XSLT include/import | Stylesheet tham chiếu remote file | Bị `ACCESS_EXTERNAL_STYLESHEET`/resolver chặn. |
| XSLT document() | Stylesheet cố đọc fake resource | Không truy xuất ngoài theo policy. |
| SAX pipeline | Cùng file XML qua SAX | Chính parser SAX chặn, không chỉ DOM. |
| StAX provider | Cùng DOCTYPE qua StAX | Không external access/expansion; reject DTD nếu policy yêu cầu. |
| JAXB/serialization | XML đi qua wrapper | Không có parser mặc định không được harden. |
| Parser provider khác | Đổi runtime/classpath provider | Test xác nhận features và properties bắt buộc được áp. |
| Unsupported security property | Mock provider báo không hỗ trợ | Service fail closed, không dùng parser mặc định. |
| Dữ liệu đã lưu trong DB | XML do client gửi trước đó | Vẫn untrusted khi được parse lần sau. |
| XSD hợp lệ offline | Trusted schema trong registry | Validate thành công, không network. |
| Dữ liệu ngoài tenant | XML có ID của tenant khác | Authorization từ chối dù XML parse an toàn. |
| Concurrent parse | Nhiều tài liệu XML cùng lúc | Hạn mức queue/concurrency hoạt động. |
| Logging | Payload DTD chứa đường dẫn giả | Không phản hồi stack trace hoặc path nhạy cảm. |

### 15.1. Unit test cho DOM parser

Ví dụ sử dụng JUnit 5 để xác nhận tài liệu bình thường chạy, còn DOCTYPE bị từ chối. Đây là test **không cần truy cập mạng hoặc file**:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.xml.sax.SAXException;

class SafeDomXmlTest {
    private ByteArrayInputStream bytes(String xml) {
        return new ByteArrayInputStream(
            xml.getBytes(StandardCharsets.UTF_8)
        );
    }

    @Test
    void acceptsNormalXml() throws Exception {
        var doc = SafeDomXml.parse(
            bytes("<order><id>42</id></order>")
        );
        assertEquals(
            "42",
            doc.getElementsByTagName("id")
               .item(0).getTextContent()
        );
    }

    @Test
    void rejectsEvenInternalDoctype() {
        String xml = """
            <!DOCTYPE order [
              <!ENTITY demo "OK">
            ]>
            <order>&demo;</order>
            """;

        assertThrows(
            SAXException.class,
            () -> SafeDomXml.parse(bytes(xml))
        );
    }
}
```

Test này chứng minh **DOCTYPE bị từ chối** với parser được dùng, nhưng chưa chứng minh toàn bộ hệ thống không truy xuất mạng. Cần bổ sung integration test với fake network endpoint và kiểm tra **không có request**, cũng như file canary trong workspace QA không bị mở.

### 15.2. Đặt test ở đúng lớp

Đừng chỉ test helper DOM mà bỏ qua các code path:

- SAX/StAX parser do ứng dụng dùng cho upload hoặc message queue.
- Validator/XSD compiler, transformer/XSLT, XInclude processor.
- JAXB, SOAP, framework XML deserializer, XML-to-JSON converter.
- Đường lưu XML vào DB rồi job nền đọc và parse lại.
- Parser mới được nạp do nâng cấp dependency, Java runtime hoặc library provider.

**Nếu một integration test phát hiện network request không mong muốn**, đó là bằng chứng đường XXE hoặc external-resource access chưa được kiểm soát, dù unit test parser an toàn đang pass.

## 16. Những hiểu lầm thường gặp

- **“Tắt validation là tắt XXE.”** Non-validating parser vẫn có thể xử lý external DTD/entities tùy cấu hình.
- **“`setExpandEntityReferences(false)` chặn mọi file/network access.”** Không; nó không phải ranh giới chặn resolution đáng tin.
- **“`FEATURE_SECURE_PROCESSING` là nút chống XXE duy nhất.”** Không; phải thiết lập DTD/entity/external access phù hợp.
- **“Chỉ tắt external general entity là đủ.”** External parameter entity và external DTD cần xử lý riêng.
- **“StAX/streaming parser không bao giờ có XXE.”** Streaming không quyết định quyền tải tài nguyên.
- **“Đã cấu hình DocumentBuilderFactory thì mọi XML trong ứng dụng an toàn.”** Các thư viện wrapper có thể tự tạo parser khác.
- **“Đã chặn DTD thì XSLT/XSD/XInclude tự an toàn.”** Những cơ chế này có đường nạp tài nguyên riêng.
- **“XML hợp lệ nghĩa là XML an toàn.”** Parser/validator xác nhận cú pháp và schema, không kiểm tra quyền truy xuất hệ thống.
- **“Khi EntityResolver trả null, parser sẽ không làm gì.”** Nhiều API coi null là dùng cách resolve mặc định.
- **“`XmlResolver=null` hoặc `no_network=true` đủ cho mọi XML library.”** Phải xem parser thực, external file access và loại tài nguyên khác.
- **“Đã chặn HTTP nên không còn XXE.”** File URI và giao thức khác vẫn cần policy; quyền OS/network vẫn là phòng vệ chiều sâu.
- **“Data từ DB hoặc partner trusted tuyệt đối.”** Trust boundary phụ thuộc quyền chỉnh sửa và cách dữ liệu đi vào sink.
- **“Cấm chuỗi `<!DOCTYPE` bằng regex là đủ.”** XML grammar/encoding/parser khác nhau; cấu hình parser là ranh giới đúng.
- **“Timeout giải quyết entity expansion.”** Resource exhaustion có thể xảy ra trước deadline; cần quota.
- **“Lỗi parse chỉ có tác động tới chức năng.”** Error message/log có thể làm lộ thông tin nhạy cảm hoặc tạo DoS.
- **“Chặn XXE là chặn XPath injection.”** XPath expression là một ngôn ngữ và trust boundary khác.

## 17. Checklist triển khai và code review

1. Dữ liệu XML có thể đến từ HTTP, SOAP, file upload, DB, queue, đối tác hoặc plugin nào?
2. Có thể **loại bỏ hẳn yêu cầu DTD** trong hợp đồng nghiệp vụ không?
3. Mọi parser xử lý XML ít tin cậy có **từ chối DOCTYPE** hoặc ít nhất chặn triệt để external resolution theo policy không?
4. Với DOM/SAX Java, đã kiểm tra `disallow-doctype-decl`, external general/parameter entities, external DTD và `ACCESS_EXTERNAL_DTD` chưa?
5. `setExpandEntityReferences(false)`, `setValidating(false)` hay `FEATURE_SECURE_PROCESSING` có bị hiểu nhầm là đủ chống XXE không?
6. Với StAX, đã đặt `SUPPORT_DTD=false`, `IS_SUPPORTING_EXTERNAL_ENTITIES=false` và xác minh provider không tải tài nguyên ngoài chưa?
7. Với XSLT, có giới hạn `ACCESS_EXTERNAL_STYLESHEET`/`ACCESS_EXTERNAL_DTD`, URI resolver và extension functions không?
8. Với XSD, có `ACCESS_EXTERNAL_SCHEMA`, catalog/allowlist cho imports và validator resource policy không?
9. XInclude, JAXB, SOAP, XML binding, XML-to-JSON và thư viện parse gián tiếp có sử dụng parser được harden thực sự không?
10. Nếu parser/provider không hỗ trợ security feature, code có **fail closed** chứ không fallback mặc định không?
11. Có giới hạn kích thước bytes, depth, số node, số entity, CPU/RAM, deadline, concurrency và output/log không?
12. Process chạy parser có quyền file/network tối thiểu, egress policy và không có secret không cần thiết không?
13. Nếu nghiệp vụ cần DTD, có resolver allowlist, catalog offline, kiểm soát quyền sửa nguồn, quotas và bộ test tương thích không?
14. Test đã xác nhận external general/parameter entities, external DTD, fake network, file canary, internal DTD và entity expansion bị chặn chưa?
15. Có test qua chính các callsite thực của DOM, SAX, StAX, XSLT, XSD và wrapper, không chỉ một helper độc lập không?
16. Mọi ID/tài nguyên trong XML có được xác thực quyền user/tenant sau parse, không coi XML schema validation là authorization không?
17. Các thay đổi về Java runtime, parser provider hoặc dependency có kích hoạt regression test XML security không?
18. Error response, log, metrics có tránh lộ đường dẫn nội bộ, source XML nhạy cảm hoặc nội dung entity không?

**Nguyên tắc cốt lõi:** **XML là dữ liệu nghiệp vụ, không phải giấy phép cho parser truy xuất file và URL do người gửi chỉ định.** Với nguồn XML không tin cậy, hãy ưu tiên **từ chối DTD/DOCTYPE, vô hiệu hóa external general/parameter entities, chặn external DTD và mọi external-resource access không cần thiết**, đồng thời fail closed khi cấu hình bảo mật không được hỗ trợ. Hãy bảo vệ cả các processor phụ như XSLT/XSD/XInclude, áp giới hạn tài nguyên và kiểm thử **không có file/network access thực sự** trên đúng stack triển khai.
