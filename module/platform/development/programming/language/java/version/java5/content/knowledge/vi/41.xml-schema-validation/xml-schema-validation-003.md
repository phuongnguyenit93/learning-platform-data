# Biên dịch XSD thành Schema

## 1. Vì sao cần biên dịch XSD?

XML Schema Definition (XSD) mô tả cấu trúc và quy tắc dữ liệu hợp lệ của tài liệu XML: phần tử được phép xuất hiện, thứ tự và số lần xuất hiện, kiểu dữ liệu, thuộc tính bắt buộc, namespace, restriction và extension.

Trong Java, JAXP cung cấp API chuẩn để biên dịch một hoặc nhiều nguồn XSD thành đối tượng `Schema`. Đối tượng này giữ mô hình quy tắc đã được phân tích và có thể tạo `Validator` để kiểm tra nhiều tài liệu XML.

Quy trình có hai giai đoạn:

1. **Compile schema:** đọc XSD, phân giải `include`/`import`, kiểm tra tính hợp lệ của schema và tạo `Schema`.
2. **Validate instance:** dùng `Schema` tạo `Validator`, sau đó kiểm tra từng tài liệu XML theo các quy tắc đã biên dịch.

Biên dịch XSD một lần rồi tái sử dụng `Schema` thường hiệu quả hơn compile lại XSD cho mỗi XML. Lỗi cú pháp hoặc tham chiếu trong XSD thuộc giai đoạn compile; lỗi nội dung XML không tuân thủ XSD thuộc giai đoạn validate.

## 2. Các thành phần chính của JAXP

| Thành phần | Vai trò |
| --- | --- |
| `SchemaFactory` | Tạo bộ biên dịch cho một ngôn ngữ schema, chẳng hạn W3C XML Schema |
| `Source` | Cung cấp đầu vào XSD hoặc XML, ví dụ `StreamSource`, `SAXSource`, `DOMSource` |
| `Schema` | Đại diện cho schema đã biên dịch |
| `Validator` | Kiểm tra một tài liệu XML dựa trên `Schema` |
| `ErrorHandler` | Nhận warning, error và fatal error cùng vị trí lỗi |
| `LSResourceResolver` | Kiểm soát việc phân giải tài nguyên XSD được tham chiếu qua import/include |

Các API nằm trong module `java.xml` ở các JDK module-aware. `SchemaFactory`, `Schema` và `Validator` là API JAXP tiêu chuẩn, không gắn với một thư viện XML của vendor cụ thể.

## 3. Chọn ngôn ngữ schema

Để biên dịch W3C XML Schema, dùng hằng số `XMLConstants.W3C_XML_SCHEMA_NS_URI`:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
```

Chuỗi URI này xác định ngôn ngữ schema mà factory cần hỗ trợ. Không truyền đường dẫn file XSD vào `newInstance()`; đường dẫn file được cung cấp sau đó qua `Source` cho `newSchema()`.

JAXP tìm provider `SchemaFactory` theo cơ chế provider lookup. Trong JDK thông dụng, provider mặc định hỗ trợ W3C XML Schema 1.0. Nếu ứng dụng cần XSD 1.1, phải chọn provider có hỗ trợ XSD 1.1 một cách rõ ràng; không giả định mọi JDK đều hỗ trợ chỉ vì API là JAXP.

## 4. Ví dụ XSD đơn giản

Giả sử ứng dụng nhận tài liệu đơn hàng có mã đơn, ngày tạo và danh sách mặt hàng. XSD có thể định nghĩa kiểu và ràng buộc như sau:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders"
           xmlns:ord="urn:example:orders"
           elementFormDefault="qualified">
    <xs:element name="order">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderNumber" type="xs:string"/>
                <xs:element name="createdAt" type="xs:dateTime"/>
                <xs:element name="item" minOccurs="1" maxOccurs="unbounded">
                    <xs:complexType>
                        <xs:sequence>
                            <xs:element name="sku" type="xs:string"/>
                            <xs:element name="quantity" type="xs:positiveInteger"/>
                        </xs:sequence>
                    </xs:complexType>
                </xs:element>
            </xs:sequence>
            <xs:attribute name="source" type="xs:string" use="required"/>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Schema quy định `order` có các phần tử con theo đúng thứ tự, có ít nhất một `item`, `quantity` phải là số nguyên dương và thuộc tính `source` là bắt buộc. Vì `elementFormDefault="qualified"`, các phần tử local trong instance phải thuộc target namespace.

Tài liệu XML hợp lệ tương ứng:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ord:order xmlns:ord="urn:example:orders" source="web">
    <ord:orderNumber>ORD-1001</ord:orderNumber>
    <ord:createdAt>2026-12-05T09:30:00Z</ord:createdAt>
    <ord:item>
        <ord:sku>BK-100</ord:sku>
        <ord:quantity>2</ord:quantity>
    </ord:item>
</ord:order>
```

## 5. Biên dịch XSD từ file thành Schema

Ví dụ cơ bản:

```java
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.transform.stream.StreamSource;

File xsdFile = new File("schemas/order.xsd");
StreamSource xsdSource = new StreamSource(xsdFile);
xsdSource.setSystemId(xsdFile.toURI().toString());

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

Schema schema = factory.newSchema(xsdSource);
```

`newSchema(Source)` đọc và biên dịch XSD, với lỗi phân tích hoặc lỗi đọc nguồn được báo qua `SAXException` (thường là `SAXParseException` có thông tin vị trí). Nếu schema không hợp lệ hoặc một import/include không thể được phân giải, quá trình compile thất bại.

Đặt `systemId` thành URI tuyệt đối của file XSD giúp processor biết base URI để giải quyết đường dẫn tương đối trong `xs:include` và `xs:import`. Nếu nguồn chỉ là byte stream mà thiếu system ID, tham chiếu tương đối có thể không được phân giải đúng.

Không cần tạo DOM cho XSD chỉ để biên dịch. `StreamSource` phù hợp khi XSD được đọc từ file hoặc stream; `DOMSource` và `SAXSource` hữu ích khi ứng dụng đã có cây DOM hoặc pipeline SAX.

## 6. Phân biệt compile schema và validate XML

Sau khi có `Schema`, tạo `Validator` để kiểm tra tài liệu:

```java
import java.io.File;
import javax.xml.validation.Schema;
import javax.xml.validation.Validator;
import javax.xml.transform.stream.StreamSource;

File xmlFile = new File("input/order.xml");
Validator validator = schema.newValidator();

StreamSource xmlSource = new StreamSource(xmlFile);
xmlSource.setSystemId(xmlFile.toURI().toString());

validator.validate(xmlSource);
```

Nếu `validate()` hoàn tất mà không ném lỗi validation, tài liệu đã thỏa mãn schema theo provider và cấu hình đang dùng. Nếu XML thiếu phần tử bắt buộc, sai thứ tự, sai kiểu hoặc sai namespace, validator báo lỗi.

Không compile XSD trong mỗi lần gọi `validate()`. Giữ `Schema` đã biên dịch và tạo `Validator` riêng cho mỗi lượt kiểm tra.

## 7. Schema có thể được tái sử dụng

`Schema` là đối tượng bất biến và được thiết kế để chia sẻ giữa nhiều thread. Có thể compile một lần khi ứng dụng khởi động hoặc khi cấu hình schema thay đổi:

```java
final class OrderXmlSchemas {
    private final Schema schema;

    OrderXmlSchemas(Schema schema) {
        this.schema = schema;
    }

    Validator newValidator() {
        return schema.newValidator();
    }
}
```

Mỗi tác vụ validation tạo một `Validator` riêng. Phân biệt khả năng chia sẻ:

| Đối tượng | Có nên dùng chung đồng thời? | Lý do |
| --- | --- | --- |
| `Schema` | Có | Thread-safe theo hợp đồng API |
| `Validator` | Không | Không thread-safe; giữ state, resolver, handler và cấu hình của lượt validate |
| `SchemaFactory` | Không | Không thread-safe và không reentrant |

Không lưu một `Validator` duy nhất trong singleton rồi cho nhiều request gọi `validate()` đồng thời. Tạo mới theo request hoặc quản lý vòng đời riêng phù hợp với workload.

## 8. Biên dịch nhiều XSD và quan hệ import/include

Một schema có thể chia thành nhiều file:

- `xs:include` kết hợp schema có cùng target namespace hoặc schema không khai báo target namespace theo quy tắc chameleon include.
- `xs:import` tham chiếu thành phần thuộc namespace khác.

Ví dụ:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders"
           xmlns:common="urn:example:common">
    <xs:import namespace="urn:example:common"
               schemaLocation="common-types.xsd"/>
    <!-- Khai báo phần tử sử dụng kiểu của namespace common -->
</xs:schema>
```

`schemaLocation` tương đối được giải quyết dựa trên base URI của schema chứa tham chiếu. Vì vậy, khi tạo `StreamSource`, luôn đặt system ID có ý nghĩa.

Có thể biên dịch nhiều schema source cùng lúc bằng `newSchema(Source[])` khi chúng là các schema root phù hợp với cùng một bộ validation. Không gom file tùy tiện: phải hiểu target namespace, include/import và quan hệ giữa các thành phần toàn cục.

## 9. Kiểm soát import/include bằng LSResourceResolver

Nếu XSD tham chiếu schema khác, processor cần phân giải các tài nguyên đó. Mặc định, `schemaLocation` có thể khiến provider truy cập file hoặc URL bên ngoài. Với schema đến từ nguồn không tin cậy, đây là bề mặt tấn công và cũng có thể khiến build/runtime phụ thuộc mạng.

`LSResourceResolver` cho ứng dụng kiểm soát việc phân giải:

```java
import org.w3c.dom.ls.LSInput;
import org.w3c.dom.ls.LSResourceResolver;

public final class AllowlistedSchemaResolver
        implements LSResourceResolver {

    public LSInput resolveResource(
            String type,
            String namespaceURI,
            String publicId,
            String systemId,
            String baseURI) {

        // Tra systemId/namespaceURI trong catalog schema tin cậy.
        // Chỉ trả LSInput được tạo từ tài nguyên đã allowlist.
        // Nếu không được phép, fail closed; không trả null để
        // processor tự thử tải tài nguyên không được duyệt.
        return trustedCatalogLookup(namespaceURI, systemId, baseURI);
    }

    private LSInput trustedCatalogLookup(
            String namespaceURI, String systemId, String baseURI) {
        // Phần tra catalog và tạo LSInput phụ thuộc ứng dụng.
        throw new UnsupportedOperationException(
                "Implement with the application's trusted schema catalog");
    }
}
```

Đoạn code cho thấy điểm tích hợp; `trustedCatalogLookup` phải được triển khai bằng catalog do ứng dụng kiểm soát và trả về `LSInput` có byte stream, encoding và system ID phù hợp. Không lấy tùy ý URL từ XML rồi mở kết nối.

Gắn resolver trước khi compile:

```java
factory.setResourceResolver(new AllowlistedSchemaResolver());
Schema schema = factory.newSchema(xsdSource);
```

Resolver nên chỉ phục vụ schema đã được đóng gói hoặc nằm trong thư mục/catalog cho phép. Từ chối namespace, URI hoặc đường dẫn không nằm trong allowlist.

## 10. Cấu hình bảo mật khi compile XSD

XSD và XML có thể tham chiếu tài nguyên ngoài. Với dữ liệu không tin cậy, bật secure processing và chặn truy cập ngoài theo chính sách:

```java
factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

Các thuộc tính `ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` thuộc bộ JAXP security properties có từ các JDK hiện đại (JAXP 1.5 / Java 7 trở lên). Dùng giá trị rỗng để không cho phép protocol truy cập ngoài theo cơ chế mặc định.

Nếu schema cần import/include tài nguyên nội bộ, cấu hình resolver allowlist để trả về nguồn tin cậy. Không mở rộng `ACCESS_EXTERNAL_SCHEMA` thành `all` chỉ để làm cho import chạy được.

Thiết lập bảo mật có thể không được provider hỗ trợ hoặc có thể bị cấu hình sai. Với ứng dụng xử lý dữ liệu không tin cậy, không âm thầm bỏ qua lỗi khi thiết lập feature/property; hãy fail startup hoặc từ chối xử lý nếu không thể đạt chính sách bảo mật bắt buộc.

Khi validate XML, áp dụng giới hạn external access cho `Validator` nữa:

```java
Validator validator = schema.newValidator();
validator.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

`SchemaFactory` bảo vệ giai đoạn compile XSD; `Validator` bảo vệ giai đoạn xử lý instance XML. Cấu hình một giai đoạn không thay thế cấu hình giai đoạn còn lại.

## 11. Thu thập lỗi compile và validation

`ErrorHandler` nhận ba mức:

| Callback | Ý nghĩa |
| --- | --- |
| `warning()` | Cảnh báo; tùy chính sách có thể ghi log và tiếp tục |
| `error()` | Lỗi có thể phục hồi theo SAX; ứng dụng thường xem là schema/XML không hợp lệ |
| `fatalError()` | Lỗi nghiêm trọng; parser không thể tiếp tục an toàn |

Có thể tạo handler để dừng ngay khi gặp error/fatal error:

```java
import org.xml.sax.ErrorHandler;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;

public final class StrictErrorHandler implements ErrorHandler {
    public void warning(SAXParseException exception)
            throws SAXException {
        // Ghi log warning theo chính sách ứng dụng.
    }

    public void error(SAXParseException exception)
            throws SAXException {
        throw exception;
    }

    public void fatalError(SAXParseException exception)
            throws SAXException {
        throw exception;
    }
}
```

Gắn handler vào factory để nhận lỗi XSD:

```java
factory.setErrorHandler(new StrictErrorHandler());
Schema schema = factory.newSchema(xsdSource);
```

Và gắn handler vào validator để nhận lỗi của XML instance:

```java
Validator validator = schema.newValidator();
validator.setErrorHandler(new StrictErrorHandler());
validator.validate(xmlSource);
```

`SAXParseException` thường cung cấp `getSystemId()`, `getLineNumber()` và `getColumnNumber()`. Hãy ghi nhận các thông tin này cùng loại lỗi để người vận hành biết lỗi nằm trong XSD hay XML đầu vào.

## 12. Ví dụ compile và validate có cấu hình an toàn

Ví dụ dưới đây compile XSD từ file, cấu hình external access, sau đó validate một XML file. Nó giả định XSD không có import/include bên ngoài; nếu có, bổ sung resolver allowlist trước khi gọi `newSchema()`:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import javax.xml.transform.stream.StreamSource;

static Schema compileSchema(Path xsdPath)
        throws Exception {
    SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI);

    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
    factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
    factory.setErrorHandler(new StrictErrorHandler());

    StreamSource xsdSource = new StreamSource(xsdPath.toFile());
    xsdSource.setSystemId(xsdPath.toUri().toString());
    return factory.newSchema(xsdSource);
}

static void validateXml(Schema schema, Path xmlPath)
        throws Exception {
    Validator validator = schema.newValidator();
    validator.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
    validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
    validator.setErrorHandler(new StrictErrorHandler());

    try (InputStream input = Files.newInputStream(xmlPath)) {
        StreamSource xmlSource = new StreamSource(input);
        xmlSource.setSystemId(xmlPath.toUri().toString());
        validator.validate(xmlSource);
    }
}
```

Trong code production, nên khai báo exception cụ thể thay vì `throws Exception`, phân biệt lỗi cấu hình provider, lỗi đọc file và lỗi validation. `Path`/`Files` và try-with-resources có từ Java 7; các lớp `SchemaFactory`, `Schema` và `Validator` là API chuẩn của JAXP từ Java 5.

## 13. Các dạng Source có thể dùng

`SchemaFactory.newSchema()` và `Validator.validate()` nhận các implementation của `Source`:

| Source | Trường hợp phù hợp |
| --- | --- |
| `StreamSource` | File, InputStream hoặc Reader; đơn giản cho file lớn và luồng dữ liệu |
| `SAXSource` | Đã có SAX XMLReader hoặc cần kiểm soát pipeline SAX |
| `DOMSource` | Tài liệu đã được parse thành DOM |
| `StAXSource` | Tích hợp với luồng StAX khi provider hỗ trợ |

Khi dùng stream, quản lý vòng đời stream rõ ràng. Khi dùng nguồn có tham chiếu tương đối, đặt system ID/base URI chính xác. Khi dùng DOM đã parse, bảo đảm parser trước đó đã được cấu hình an toàn và namespace-aware nếu ứng dụng cần làm việc với namespace.

## 14. XSD 1.0 và XSD 1.1

W3C XML Schema 1.0 được hỗ trợ rộng rãi bởi các JAXP provider phổ biến. XSD 1.1 bổ sung khả năng như assertion và conditional type assignment, nhưng không phải provider mặc định nào cũng hỗ trợ.

Nếu XSD dùng tính năng 1.1:

- Chọn provider công bố hỗ trợ XSD 1.1.
- Kiểm tra phiên bản/provider trong môi trường triển khai.
- Chạy test với schema thật và các instance hợp lệ/không hợp lệ.
- Không âm thầm hạ schema về 1.0 hoặc bỏ qua assertion.
- Đưa provider và version vào dependency/runtime management có kiểm soát.

Không nên kết luận schema hợp lệ chỉ vì `SchemaFactory.newInstance()` tạo được factory. Khả năng hỗ trợ ngôn ngữ và feature chỉ được xác nhận khi compile schema thực tế.

## 15. Hiệu năng và quản lý vòng đời

Một mô hình triển khai thường dùng:

1. Nạp và compile XSD khi khởi động hoặc khi schema version thay đổi.
2. Lưu `Schema` theo phiên bản schema hoặc loại tài liệu.
3. Với mỗi request/job, tạo `Validator` mới.
4. Gắn `ErrorHandler`/resolver phù hợp cho lượt validate.
5. Validate stream và đóng tài nguyên đầu vào.

Không compile XSD lại cho mỗi XML. Compile thường tốn công hơn tạo validator từ `Schema` đã có.

Nếu có nhiều phiên bản schema, cache theo một khóa cấu hình rõ ràng (ví dụ schema ID + version + digest của nguồn tin cậy). Khi schema thay đổi, tạo `Schema` mới rồi thay reference theo cơ chế an toàn; không sửa object `Schema` đang được dùng.

Đối với XML rất lớn, cân nhắc `StreamSource` hoặc SAX pipeline thay vì parse toàn bộ thành DOM nếu nghiệp vụ không cần random access. Đo bộ nhớ và thời gian với dữ liệu đại diện trước khi chọn pipeline.

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `newInstance()` với đường dẫn file thay vì URI ngôn ngữ | Không chọn được schema language | Dùng `XMLConstants.W3C_XML_SCHEMA_NS_URI` |
| Nhầm compile XSD với validate XML | Khó xác định giai đoạn gây lỗi | Tách `newSchema()` và `Validator.validate()` |
| Compile XSD cho mọi XML | Tăng CPU và độ trễ | Tái sử dụng `Schema` |
| Chia sẻ một Validator giữa nhiều thread | Race condition và kết quả không ổn định | Tạo Validator riêng cho mỗi lượt validate |
| Không đặt systemId cho stream XSD | Import/include tương đối không phân giải đúng | Đặt base URI tuyệt đối |
| Cho phép tải mọi schemaLocation | Có thể truy cập file/network ngoài ý muốn | Chặn external access và dùng resolver allowlist |
| Chỉ harden SchemaFactory | XML instance vẫn có thể gây truy cập ngoài | Cấu hình Validator riêng |
| Resolver trả `null` cho tài nguyên không tin cậy | Provider có thể thử cơ chế resolve mặc định | Fail closed và chỉ trả LSInput tin cậy |
| Bỏ qua lỗi cấu hình security property | Ứng dụng chạy với chính sách yếu hơn dự kiến | Fail startup nếu provider không hỗ trợ chính sách bắt buộc |
| Không cài ErrorHandler | Log thiếu vị trí hoặc thông báo khó kiểm soát | Gắn handler cho cả compile và validate |
| Nghĩ mọi provider hỗ trợ XSD 1.1 | Compile thất bại hoặc thiếu assertion | Chọn và kiểm thử provider XSD 1.1 rõ ràng |
| Không đóng stream XML | Rò rỉ file descriptor | Dùng try-with-resources hoặc đóng trong finally |

## 17. Bài tập tự kiểm tra

### Bài 1: Hai giai đoạn

`SchemaFactory.newSchema()` và `Validator.validate()` thực hiện hai nhiệm vụ gì?

**Đáp án:** `newSchema()` biên dịch XSD thành `Schema`; `validate()` kiểm tra một tài liệu XML cụ thể theo schema đã biên dịch.

### Bài 2: Tái sử dụng

Có thể dùng chung một `Schema` cho nhiều request đồng thời không?

**Đáp án:** Có. `Schema` thread-safe. Mỗi request nên tạo `Validator` riêng vì `Validator` không thread-safe.

### Bài 3: systemId

Vì sao cần đặt system ID khi biên dịch XSD từ stream?

**Đáp án:** Processor dùng base URI để phân giải `xs:include` và `xs:import` có đường dẫn tương đối.

### Bài 4: Namespace

`XMLConstants.W3C_XML_SCHEMA_NS_URI` dùng để làm gì?

**Đáp án:** Chọn ngôn ngữ W3C XML Schema khi tạo `SchemaFactory`.

### Bài 5: Resolver

Vì sao không nên trả `null` cho một schemaLocation không nằm trong allowlist?

**Đáp án:** `null` có thể cho phép processor tiếp tục cơ chế phân giải mặc định. Resolver nên fail closed và chỉ trả tài nguyên tin cậy.

### Bài 6: ErrorHandler

Làm sao biết lỗi nằm ở dòng nào của XML?

**Đáp án:** Bắt `SAXParseException` và đọc `getSystemId()`, `getLineNumber()` cùng `getColumnNumber()`.

### Bài 7: XSD 1.1

JAXP provider mặc định có chắc hỗ trợ mọi tính năng XSD 1.1 không?

**Đáp án:** Không. Phải chọn provider có hỗ trợ XSD 1.1 và kiểm thử schema thật.

### Bài 8: Bảo mật

Chỉ đặt `ACCESS_EXTERNAL_SCHEMA` trên `SchemaFactory` đã đủ cho cả compile và validate chưa?

**Đáp án:** Chưa. Cấu hình `Validator` riêng để kiểm soát external access trong giai đoạn xử lý XML instance.

## 18. Tài liệu đối chiếu

- [Java SE 25 API — SchemaFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/SchemaFactory.html): tạo factory, compile schema, resolver và error handler.
- [Java SE 25 API — Schema](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/Schema.html): schema đã biên dịch và tạo validator.
- [Java SE 25 API — Validator](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/Validator.html): validate Source, cấu hình property và error handler.
- [Java SE 25 API — LSResourceResolver](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/org/w3c/dom/ls/LSResourceResolver.html): kiểm soát phân giải tài nguyên schema.
- [Java SE 25 API — XMLConstants](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/XMLConstants.html): URI ngôn ngữ schema và các thuộc tính bảo mật JAXP.
- [W3C XML Schema](https://www.w3.org/XML/Schema): đặc tả XML Schema và các phiên bản.

**Ghi nhớ:** Compile XSD một lần thành `Schema`, sau đó tạo `Validator` riêng cho từng tài liệu. Đặt system ID để import/include tương đối hoạt động đúng; dùng `ErrorHandler` để lấy vị trí lỗi; kiểm soát external access và resolver ở cả giai đoạn compile lẫn validate. Kiểm tra provider cụ thể nếu cần XSD 1.1.
