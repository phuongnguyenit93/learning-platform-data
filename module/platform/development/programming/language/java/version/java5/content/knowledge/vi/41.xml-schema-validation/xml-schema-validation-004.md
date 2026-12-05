# Tạo Validator cho mỗi lần kiểm tra phù hợp

## 1. Tách schema đã biên dịch khỏi lần validation

JAXP XML Validation API cung cấp ba lớp trung tâm:

- `SchemaFactory`: tạo schema từ XSD.
- `Schema`: đại diện schema đã biên dịch.
- `Validator`: kiểm tra một nguồn XML theo schema.

Thiết kế nên tách hai giai đoạn. Giai đoạn khởi tạo đọc và biên dịch XSD thành một `Schema`; giai đoạn xử lý từng tài liệu tạo một `Validator` mới từ schema đó rồi thực hiện validation.

`Schema` có thể được tái sử dụng giữa các thread. `Validator` có trạng thái thay đổi trong quá trình chạy và không được bảo đảm thread-safe hoặc reentrant. Vì vậy, không chia sẻ một Validator cho nhiều request đồng thời; tạo một Validator riêng cho mỗi lần kiểm tra là cách quản lý vòng đời rõ ràng.

## 2. Vai trò của SchemaFactory, Schema và Validator

| Thành phần | Trách nhiệm | Vòng đời phù hợp |
| --- | --- | --- |
| `SchemaFactory` | Đọc và biên dịch XSD | Dùng trong giai đoạn nạp cấu hình; không chia sẻ đồng thời nếu chưa đồng bộ |
| `Schema` | Giữ schema đã biên dịch | Tái sử dụng lâu dài, kể cả giữa các thread |
| `Validator` | Kiểm tra một tài liệu XML | Tạo mới cho mỗi lần validation |

Ví dụ luồng:

~~~text
XSD files
   |
   v
SchemaFactory
   |
   v
Schema (compiled, reusable)
   |
   +---- newValidator() --> Validator A --> XML request A
   |
   +---- newValidator() --> Validator B --> XML request B
   |
   +---- newValidator() --> Validator C --> XML request C
~~~

Không biên dịch lại cùng một XSD cho mỗi request nếu schema không thay đổi. Việc biên dịch thường tốn công hơn tạo Validator; tái sử dụng Schema giúp tránh lặp lại công việc đó.

## 3. API XML Validation có từ Java 5

Các kiểu `javax.xml.validation.SchemaFactory`, `Schema` và `Validator` thuộc JAXP và có từ Java 5. Chúng vẫn là API chuẩn được dùng trong Java hiện đại.

Ví dụ khởi tạo factory cho W3C XML Schema:

~~~java
SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
~~~

Hằng `W3C_XML_SCHEMA_NS_URI` chọn ngôn ngữ XML Schema 1.0 theo JAXP provider. Không nhầm nó với namespace target của một XSD cụ thể; namespace URI này định danh ngôn ngữ schema mà factory xử lý.

JAXP API chuẩn không có nghĩa mọi provider đều có cùng tính năng mở rộng. Khi phụ thuộc vào feature hoặc property của provider, cần kiểm tra provider trên runtime mục tiêu.

Các đoạn mã là snippet tập trung vào phần API đang minh họa. Khi ghép thành lớp hoàn chỉnh, thêm import tương ứng, thường gồm `javax.xml.validation.*`, `javax.xml.XMLConstants`, `javax.xml.transform.*`, `javax.xml.transform.stream.StreamSource`, `org.xml.sax.*`, `org.xml.sax.helpers.*`, `javax.xml.parsers.*` và `java.io.*`.

## 4. Biên dịch XSD một lần thành Schema

Ví dụ nạp XSD từ file:

~~~java
File xsdFile = new File("schemas/order.xsd");
InputStream xsdInput = new FileInputStream(xsdFile);

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

Schema schema;
try {
    StreamSource xsdSource = new StreamSource(xsdInput);
    xsdSource.setSystemId(xsdFile.toURI().toString());
    schema = factory.newSchema(xsdSource);
} finally {
    xsdInput.close();
}
~~~

`newSchema` phân tích và biên dịch schema. Nếu XSD sai cú pháp, sai cấu trúc hoặc không giải quyết được import/include bắt buộc, quá trình này có thể thất bại bằng `SAXException`.

Sau khi tạo Schema thành công, có thể lưu nó trong một service hoặc thành phần cấu hình dùng chung. Nếu XSD thay đổi, tạo Schema mới và thay thế phiên bản đang dùng theo cơ chế triển khai có kiểm soát.

## 5. Tạo Validator mới cho mỗi lần kiểm tra

Phương thức `Schema.newValidator()` tạo một Validator gắn với schema đã biên dịch:

~~~java
Validator validator = schema.newValidator();
validator.validate(new StreamSource(xmlInputStream));
~~~

Mỗi lần gọi nên có biến Validator cục bộ:

~~~java
public void validate(Schema schema, Source xml)
        throws SAXException, IOException {
    Validator validator = schema.newValidator();
    validator.validate(xml);
}
~~~

Khi request tiếp theo đến, gọi `schema.newValidator()` lần nữa. Mỗi Validator có thể giữ ErrorHandler, ResourceResolver, feature/property và trạng thái xử lý riêng của lần kiểm tra đó.

Không lưu Validator vào field singleton rồi dùng cho mọi request. Điều đó có thể làm trạng thái của request này ảnh hưởng request khác và tạo race khi nhiều thread gọi đồng thời.

## 6. Vì sao không dùng chung Validator?

Validator có các điểm cấu hình có thể thay đổi:

- ErrorHandler nhận warning/error/fatal error.
- ResourceResolver xử lý tài nguyên schema bên ngoài.
- Feature và property được đặt trên instance.
- Trạng thái thực thi trong khi validate một Source.

JAXP không cam kết Validator thread-safe hoặc reentrant. Một lần validate có thể đang đọc Source trong khi thread khác thay handler hoặc bắt đầu validation khác trên cùng object.

Hệ quả có thể là lỗi không ổn định, diagnostic gắn nhầm request hoặc hành vi phụ thuộc provider. Tạo Validator riêng loại bỏ kiểu chia sẻ trạng thái này ở tầng ứng dụng.

## 7. Schema có thể được tái sử dụng đồng thời

Schema là đối tượng đã biên dịch, được thiết kế để chia sẻ giữa nhiều lần validation. Một service có thể giữ Schema bất biến trong field final:

~~~java
public final class OrderXmlValidator {
    private final Schema schema;

    public OrderXmlValidator(Schema schema) {
        if (schema == null) {
            throw new IllegalArgumentException("schema is null");
        }
        this.schema = schema;
    }

    public void validate(Source source)
            throws SAXException, IOException {
        Validator validator = schema.newValidator();
        validator.validate(source);
    }
}
~~~

Mỗi lần gọi `validate` tạo một Validator mới, trong khi tất cả request dùng chung Schema.

Schema chỉ nên được thay thế khi ứng dụng chủ động nạp một phiên bản schema mới. Không thay đổi object schema theo request; nếu cấu hình schema thay đổi, tạo instance mới và công bố nó như một phiên bản cấu hình mới.

## 8. SchemaFactory cũng không phải đối tượng dùng chung tùy tiện

SchemaFactory có thể có cấu hình mutable như ErrorHandler, ResourceResolver và feature/property. API không bảo đảm SchemaFactory thread-safe hoặc reentrant.

Một quy trình đơn giản là tạo factory trong giai đoạn khởi tạo, cấu hình và biên dịch schema trên một thread, sau đó chỉ chia sẻ Schema đã tạo. Nếu cần biên dịch nhiều schema đồng thời, tạo factory riêng cho từng luồng công việc hoặc đồng bộ hóa việc sử dụng factory theo provider.

Không giữ một SchemaFactory singleton rồi thay ResourceResolver cho từng tenant trong khi các thread khác đang compile schema. Resolver của tenant này có thể ảnh hưởng lần biên dịch của tenant khác nếu chia sẻ trạng thái.

## 9. Cấu hình ErrorHandler riêng cho mỗi Validator

ErrorHandler nhận các sự kiện:

- `warning`: cảnh báo, thường không làm validation thất bại.
- `error`: lỗi validation có thể phục hồi.
- `fatalError`: lỗi nghiêm trọng khiến parser/validator không thể tiếp tục.

Một handler fail-fast có thể ném lại lỗi error/fatal:

~~~java
final class FailFastErrorHandler implements ErrorHandler {
    public void warning(SAXParseException e) {
        // Ghi nhận cảnh báo theo policy.
    }

    public void error(SAXParseException e) throws SAXException {
        throw e;
    }

    public void fatalError(SAXParseException e) throws SAXException {
        throw e;
    }
}
~~~

Gắn handler vào Validator vừa tạo:

~~~java
Validator validator = schema.newValidator();
validator.setErrorHandler(new FailFastErrorHandler());
validator.validate(source);
~~~

Nếu handler không ném exception ở callback error, validator có thể tiếp tục và kết thúc mà ứng dụng vẫn phải kiểm tra danh sách lỗi đã thu thập. Đừng chỉ dựa vào việc `validate` không ném exception nếu handler của bạn chọn chế độ collect-all.

## 10. Thu thập nhiều lỗi hay fail-fast?

Có hai chính sách phổ biến:

| Chính sách | Hành vi | Phù hợp khi |
| --- | --- | --- |
| Fail-fast | Ném exception ngay ở error/fatalError | Request cần kết luận hợp lệ/không hợp lệ nhanh |
| Collect-all | Ghi nhận nhiều lỗi rồi trả kết quả tổng hợp | Công cụ kiểm tra tài liệu, báo lỗi cho người biên tập |

Với collect-all, handler lưu các `SAXParseException` vào collection riêng của lần validation. Sau khi validate, ứng dụng quyết định tài liệu hợp lệ khi không có error/fatal error được ghi nhận.

Không dùng chung một mutable error list giữa các Validator. Mỗi lần kiểm tra phải có danh sách lỗi riêng để tránh trộn diagnostic của nhiều tài liệu.

## 11. ResourceResolver theo từng lần kiểm tra

`LSResourceResolver` cho phép kiểm soát cách giải quyết schema resource như import/include. Có thể cấu hình resolver trên SchemaFactory trong giai đoạn compile và trên Validator cho các tham chiếu phát sinh trong quá trình validation.

~~~java
validator.setResourceResolver(resourceResolver);
~~~

Resolver nên chỉ trả về tài nguyên đã được ứng dụng cho phép, ví dụ schema nằm trong thư mục tin cậy hoặc registry nội bộ. Không tải URL tùy ý do XML hoặc XSD bên ngoài cung cấp.

Nếu mỗi tenant có schema import khác nhau, resolver phải được tạo hoặc cấu hình riêng theo tenant cho lần validation tương ứng. Validator mới giúp tránh việc resolver của request trước còn sót lại.

## 12. validate(Source) và các dạng Source

`Validator.validate` nhận một đối tượng `Source`. Những dạng thường gặp:

| Source | Dữ liệu |
| --- | --- |
| `StreamSource` | File, InputStream, Reader hoặc systemId |
| `SAXSource` | XMLReader và InputSource |
| `DOMSource` | DOM Node đã được parse |
| `StAXSource` | StAX XMLStreamReader hoặc XMLEventReader; có từ Java 6 |

Ví dụ với StreamSource:

~~~java
StreamSource source = new StreamSource(xmlInputStream);
source.setSystemId("file:/input/order.xml");

Validator validator = schema.newValidator();
validator.validate(source);
~~~

SystemId cung cấp base URI hữu ích cho chẩn đoán và giải quyết tài nguyên tương đối. Không đặt systemId từ input không tin cậy nếu resolver/parser có thể dùng nó để truy cập file hoặc mạng ngoài dự kiến.

## 13. Quản lý quyền sở hữu Source và InputStream

Validator đọc dữ liệu từ Source, nhưng vòng đời stream đầu vào cần được quy định ở tầng gọi. Nếu ứng dụng mở InputStream, ứng dụng nên đóng nó trong finally hoặc try-with-resources khi baseline Java 7+.

Ví dụ tương thích Java 5:

~~~java
InputStream input = new FileInputStream(xmlFile);
try {
    StreamSource source = new StreamSource(input);
    source.setSystemId(xmlFile.toURI().toString());

    Validator validator = schema.newValidator();
    validator.validate(source);
} finally {
    input.close();
}
~~~

Không dựa vào Validator để tự đóng mọi stream do caller cung cấp. Đóng stream quá sớm trước khi validate hoàn tất sẽ gây IOException; không đóng sau khi xong sẽ làm rò rỉ file descriptor hoặc connection.

Với stream lấy từ HTTP request, xác định rõ tầng nào chịu trách nhiệm đóng body stream để tránh đóng hai lần hoặc để hở tài nguyên.

## 14. Validator mới không tự động làm XML parser an toàn

Tạo Validator riêng giúp cô lập trạng thái validation, nhưng không tự ngăn XXE hoặc truy cập tài nguyên ngoài. Nếu XML đến từ người dùng, cần kiểm soát parser và resolver.

Một lựa chọn là tạo SAXSource với XMLReader đã được harden, sau đó truyền source vào Validator:

~~~java
SAXParserFactory parserFactory = SAXParserFactory.newInstance();
parserFactory.setNamespaceAware(true);
parserFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
parserFactory.setFeature(
        "http://xml.org/sax/features/external-general-entities", false);
parserFactory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities", false);
parserFactory.setFeature(
        "http://apache.org/xml/features/nonvalidating/load-external-dtd",
        false);

XMLReader reader = parserFactory.newSAXParser().getXMLReader();
InputSource input = new InputSource(xmlInputStream);
SAXSource source = new SAXSource(reader, input);

Validator validator = schema.newValidator();
validator.validate(source);
~~~

Các feature có thể phụ thuộc parser provider. Nếu feature bảo mật bắt buộc không được hỗ trợ, không âm thầm bỏ qua lỗi rồi xử lý XML không tin cậy. Fail closed hoặc dùng parser đã được kiểm chứng.

## 15. Chặn truy cập external DTD và schema

Từ Java 7, JAXP cung cấp các property `XMLConstants.ACCESS_EXTERNAL_DTD` và `XMLConstants.ACCESS_EXTERNAL_SCHEMA` để giới hạn protocol bên ngoài. Có thể đặt chuỗi rỗng để chặn external access mặc định:

~~~java
SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

Validator cũng có API `setProperty`; cấu hình property tương ứng trên Validator khi policy yêu cầu kiểm soát tài nguyên trong lúc validate:

~~~java
Validator validator = schema.newValidator();
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

Nếu XSD cần import/include hợp lệ, thay vì mở toàn bộ external protocol, dùng `LSResourceResolver` để cung cấp các tài nguyên được allow-list. Kiểm thử trên provider thực tế vì việc hỗ trợ property có thể khác nhau.

## 16. Cấu hình bảo mật khi biên dịch schema

SchemaFactory cũng cần được cấu hình trước khi đọc XSD không tin cậy:

- Bật `XMLConstants.FEATURE_SECURE_PROCESSING`.
- Chặn external DTD/schema theo khả năng của runtime.
- Cung cấp resolver allow-list cho import/include được phép.
- Giới hạn nguồn schema và kích thước tài liệu.
- Không cho XSD do người dùng cung cấp tự ý đọc file hoặc URL nội bộ.

~~~java
SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

// Java 7+:
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Schema schema = factory.newSchema(xsdSource);
~~~

Nếu ứng dụng chỉ dùng XSD đóng gói cùng chương trình, có thể nạp từ classpath hoặc thư mục triển khai tin cậy. Nếu schema có import/include, resolver cần ánh xạ chính xác các namespace/location được phép thay vì bật truy cập mạng tùy ý.

## 17. Lỗi schema và lỗi instance XML khác nhau

Hai giai đoạn tạo ra hai nhóm lỗi:

| Giai đoạn | Ví dụ | Kết quả |
| --- | --- | --- |
| Compile XSD | XSD malformed, type/reference không hợp lệ | Không tạo được Schema |
| Validate XML | Element thiếu, sai thứ tự, attribute sai kiểu | Tài liệu không hợp lệ theo Schema |

Ví dụ compile:

~~~java
Schema schema = factory.newSchema(xsdSource);
~~~

Ví dụ validate:

~~~java
Validator validator = schema.newValidator();
validator.validate(xmlSource);
~~~

Compile XSD thành công chỉ chứng minh schema có thể được biên dịch. Nó không chứng minh mọi XML instance đều hợp lệ. Ngược lại, XML parse được chưa có nghĩa nó tuân thủ XSD.

Giữ lỗi compile schema ở giai đoạn cấu hình/deployment; giữ lỗi validation instance ở tầng xử lý tài liệu hoặc request.

## 18. Validator.validate và ngoại lệ

Phương thức `validate(Source)` có thể ném:

- `SAXException`: lỗi XML/schema validation hoặc lỗi từ ErrorHandler.
- `IOException`: không đọc được dữ liệu từ Source.

~~~java
Validator validator = schema.newValidator();
validator.setErrorHandler(new FailFastErrorHandler());

try {
    validator.validate(xmlSource);
    return true;
} catch (SAXException e) {
    return false;
} catch (IOException e) {
    throw new IllegalStateException("Cannot read XML input", e);
}
~~~

Ví dụ trên minh họa policy fail-fast; trong ứng dụng thật nên giữ diagnostic/cause để trả lỗi phù hợp. Không chuyển mọi IOException thành “XML không hợp lệ”: nguồn có thể mất kết nối hoặc file không đọc được, đây là lỗi I/O khác với lỗi nội dung.

Nếu ErrorHandler chọn collect-all thay vì ném lỗi, cần kiểm tra collection sau khi validate để quyết định hợp lệ hay không.

## 19. Không chia sẻ ErrorHandler hoặc resolver mutable

Ngay cả khi tạo Validator mới, vẫn có thể vô tình chia sẻ handler/resolver có trạng thái:

~~~java
// Tránh dùng chung một mutable collection giữa nhiều request.
final List errors = new ArrayList();
~~~

Nếu mỗi request dùng chung danh sách lỗi, diagnostic sẽ trộn lẫn và có thể phát sinh race. Tạo ErrorHandler cùng collection mới cho từng Validator.

Resolver cũng cần được thiết kế theo phạm vi request/tenant. Nếu resolver là immutable và thread-safe, có thể tái sử dụng; nếu nó chứa trạng thái hoặc quyền truy cập riêng, tạo instance riêng hoặc đồng bộ hóa rõ ràng.

Không lưu thông tin người dùng hoặc dữ liệu nhạy cảm vào object dùng chung chỉ vì Schema có thể được chia sẻ.

## 20. Có nên tái sử dụng Validator bằng reset hoặc pool?

JAXP cung cấp `Validator.reset()` để đưa Validator về trạng thái ban đầu theo hợp đồng của implementation. Tuy nhiên, reset không khiến Validator trở thành thread-safe và không cho phép hai validation chạy đồng thời trên cùng instance.

Tạo Validator mới cho mỗi lần kiểm tra là lựa chọn mặc định dễ hiểu và giảm nguy cơ rò rỉ cấu hình giữa request. Nếu hệ thống throughput rất cao và muốn pool:

- Mỗi Validator chỉ được một thread mượn tại một thời điểm.
- Reset hoặc cấu hình lại theo hợp đồng rõ ràng trước khi trả về pool.
- Không giữ ErrorHandler, resolver hoặc property của request trước.
- Kiểm thử với provider và workload thật.
- Đo hiệu năng trước khi thêm pool; không tối ưu dựa trên giả định.

Không dùng chung một Validator trong pool mà không có exclusive lease. Pool chỉ quản lý tái sử dụng tuần tự, không biến object thành concurrent-safe.

## 21. Mẫu service dùng chung Schema và Validator riêng

Ví dụ một service giữ Schema bất biến, tạo Validator mới và ErrorHandler riêng cho mỗi request:

~~~java
public final class XmlValidationService {
    private final Schema schema;

    public XmlValidationService(Schema schema) {
        if (schema == null) {
            throw new IllegalArgumentException("schema is null");
        }
        this.schema = schema;
    }

    public void validate(InputStream xml, String systemId)
            throws SAXException, IOException {
        Validator validator = schema.newValidator();
        validator.setErrorHandler(new FailFastErrorHandler());

        StreamSource source = new StreamSource(xml);
        source.setSystemId(systemId);

        validator.validate(source);
    }
}
~~~

Service có thể được dùng đồng thời nếu Schema đã được công bố an toàn và các dependency dùng chung khác cũng thread-safe. Mỗi lần gọi tạo Validator cục bộ nên không chia sẻ trạng thái validation.

Caller vẫn chịu trách nhiệm đóng InputStream. Nếu cần chống XXE mạnh, thay StreamSource bằng SAXSource chứa XMLReader đã harden hoặc dùng DOM đã parse an toàn.

## 22. Các mốc phiên bản API cần nhớ

| API/tính năng | Phiên bản Java |
| --- | --- |
| `javax.xml.validation.SchemaFactory`, `Schema`, `Validator` | Java 5 |
| `XMLConstants.FEATURE_SECURE_PROCESSING` | Java 5 |
| `StAXSource` | Java 6 |
| `XMLConstants.ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` | Java 7 |
| try-with-resources và `StandardCharsets` | Java 7 |

Nếu module cần code chạy trên Java 5, không dùng StAXSource, ACCESS_EXTERNAL_* hoặc try-with-resources trong snippet tương thích. Có thể dùng SAXSource với parser đã cấu hình, đóng stream bằng finally và resolver allow-list theo API sẵn có.

Đối với ứng dụng Java hiện đại, ưu tiên các property external-access của JAXP và kiểm tra parser/provider thực tế. Ghi rõ baseline JDK trong build để tránh dùng nhầm API không có ở runtime triển khai.

## 23. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Compile XSD cho mỗi request | Tốn chi phí lặp lại | Compile một lần và tái sử dụng Schema |
| Dùng chung Validator giữa các thread | Race và trạng thái bị trộn | Tạo Validator mới cho mỗi lần kiểm tra |
| Nghĩ Schema cũng không thread-safe | Tạo lại schema không cần thiết | Tái sử dụng Schema theo hợp đồng JAXP |
| Dùng chung SchemaFactory mutable | Resolver/feature của lần compile này ảnh hưởng lần khác | Tạo factory riêng hoặc đồng bộ lúc compile |
| Không cấu hình ErrorHandler | Bỏ sót hoặc xử lý lỗi không nhất quán | Đặt handler rõ ràng cho từng Validator |
| Dùng chung error list giữa request | Diagnostic bị trộn và race | Tạo collection riêng cho mỗi lần validation |
| Không đóng InputStream | Rò rỉ file descriptor/connection | Quy định caller sở hữu và đóng stream |
| Nghĩ Validator mới tự chống XXE | Parser vẫn có thể truy cập external resource | Harden parser và resolver |
| Mở external schema cho mọi URL | SSRF hoặc đọc file ngoài ý muốn | Chặn external access và dùng allow-list |
| Nhầm lỗi compile XSD với lỗi XML instance | Báo sai tầng và khó vận hành | Tách hai giai đoạn và hai loại lỗi |
| Pool Validator nhưng không exclusive lease | Nhiều request vẫn dùng chung object đồng thời | Mỗi instance chỉ một borrower tại một thời điểm |
| Dùng API Java 7 trong code Java 5 | Không biên dịch trên baseline cũ | Ghi rõ mốc phiên bản và chọn API tương thích |

## 24. Bài tập thực hành

**Bài tập 1 — Compile một lần.** Nạp một XSD thành Schema khi khởi tạo service. Gọi validate nhiều lần và xác minh không compile lại schema cho từng XML.

**Bài tập 2 — Validator riêng.** Viết service giữ một Schema final. Mỗi request gọi newValidator(), gắn ErrorHandler riêng và validate một Source.

**Bài tập 3 — Chạy đồng thời.** Gửi nhiều XML hợp lệ/không hợp lệ qua service từ nhiều thread. Xác minh mỗi request có Validator và danh sách lỗi riêng.

**Bài tập 4 — ErrorHandler.** Viết fail-fast handler và collect-all handler. So sánh số lỗi ghi nhận và semantics khi validate kết thúc.

**Bài tập 5 — Resolver.** Tạo XSD có include/import. Viết LSResourceResolver chỉ cho phép namespace/location trong allow-list; từ chối URL ngoài.

**Bài tập 6 — Source ownership.** Validate từ File, InputStream, SAXSource và DOMSource. Ghi rõ ai mở và ai đóng tài nguyên ở từng trường hợp.

**Bài tập 7 — XXE.** Tạo XML tham chiếu external entity. Harden XMLReader và xác minh parser không đọc file hoặc URL ngoài.

**Bài tập 8 — Version compatibility.** Biên dịch ví dụ theo baseline Java 5 và so sánh với cấu hình Java 7+ dùng ACCESS_EXTERNAL_DTD/SCHEMA. Ghi rõ feature nào không có ở baseline cũ.

**Bài tập 9 — Đánh giá pool.** Đo chi phí tạo Validator mới so với pool độc quyền. Chỉ chọn pool nếu có số liệu và test chứng minh reset/configuration không rò rỉ trạng thái.

## 25. Ghi nhớ

- Biên dịch XSD thành Schema một lần khi cấu hình; tái sử dụng Schema cho nhiều lần kiểm tra.
- Tạo Validator mới cho mỗi lần validation để cô lập ErrorHandler, ResourceResolver và trạng thái xử lý.
- Schema có thể được chia sẻ đồng thời; Validator không thread-safe hoặc reentrant.
- SchemaFactory cũng không được bảo đảm thread-safe; tránh thay đổi resolver/feature trên một factory đang được dùng đồng thời.
- Đặt ErrorHandler rõ ràng để quyết định fail-fast hay collect-all; mỗi request có diagnostic riêng.
- `validate(Source)` có thể ném SAXException và IOException; phân biệt XML không hợp lệ với lỗi đọc nguồn.
- StreamSource, SAXSource và DOMSource là các lựa chọn đầu vào; StAXSource có từ Java 6.
- Caller phải quản lý vòng đời InputStream/Reader do mình mở.
- Tạo Validator mới không thay thế bảo vệ XXE; harden parser, kiểm soát resolver và chặn external access theo policy.
- FEATURE_SECURE_PROCESSING có từ Java 5; ACCESS_EXTERNAL_DTD/SCHEMA có từ Java 7.
- Pool Validator chỉ phù hợp khi mỗi instance được mượn độc quyền, reset/cấu hình lại đúng và có benchmark chứng minh lợi ích.
- Tách lỗi compile schema khỏi lỗi validation instance để vận hành và chẩn đoán chính xác.

