# SchemaFactory và lựa chọn ngôn ngữ schema

## 1. SchemaFactory giải quyết bài toán nào?

Parse XML chỉ xác nhận tài liệu có cú pháp XML well-formed. Một tài liệu vẫn có thể parse thành công nhưng thiếu phần tử bắt buộc, dùng sai kiểu dữ liệu hoặc vi phạm ràng buộc nghiệp vụ đã công bố.

JAXP cung cấp `javax.xml.validation.SchemaFactory` để chọn ngôn ngữ schema và biên dịch schema thành một đối tượng `Schema`. Từ Schema, ứng dụng tạo `Validator` để kiểm tra từng tài liệu XML.

Quy trình thường dùng:

1. Chọn language identifier phù hợp với hợp đồng dữ liệu.
2. Tạo SchemaFactory cho ngôn ngữ đó.
3. Cấu hình provider, bảo mật, resolver và error handler.
4. Compile một hoặc nhiều nguồn schema thành Schema.
5. Tạo Validator và xác thực XML instance.

API `javax.xml.validation` được đưa vào Java 5 và vẫn là API chuẩn trong Java hiện đại. Bài này tập trung vào lựa chọn ngôn ngữ schema và provider, không giả định mọi engine hỗ trợ cùng một chuẩn.

## 2. Phân biệt parser, SchemaFactory, Schema và Validator

| Thành phần | Trách nhiệm |
|---|---|
| XML parser | Đọc XML và kiểm tra well-formedness |
| `SchemaFactory` | Chọn provider/ngôn ngữ và compile schema |
| `Schema` | Đại diện schema đã biên dịch, tạo Validator |
| `Validator` | Kiểm tra một nguồn XML theo Schema |
| `LSResourceResolver` | Kiểm soát import/include và tài nguyên schema |
| `ErrorHandler` | Nhận cảnh báo/lỗi compile hoặc validation |

XML có thể well-formed nhưng không hợp lệ theo XSD. Ví dụ, thẻ đóng đúng nhưng phần tử giá trị tiền tệ chứa chữ trong khi schema yêu cầu decimal.

SchemaFactory không tự quét thư mục để tìm mọi file có đuôi .xsd. Ứng dụng phải chọn language identifier và cung cấp schema source rõ ràng, hoặc chủ động sử dụng schema location hint với chính sách tin cậy phù hợp.

## 3. Language identifier của W3C XML Schema

Với W3C XML Schema, JAXP quy định language identifier là hằng số `XMLConstants.W3C_XML_SCHEMA_NS_URI`:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
```

Giá trị của hằng số là:

```text
http://www.w3.org/2001/XMLSchema
```

Đây là URI định danh ngôn ngữ schema, không phải URL để tải XSD hoặc đường dẫn tới file schema.

Cần phân biệt ba loại URI:

- Language identifier chọn ngôn ngữ cho SchemaFactory.
- Target namespace trong XSD định danh vocabulary XML mà schema mô tả.
- System ID của Source xác định base URI để resolve import/include tương đối.

Nhầm ba loại URI này thường dẫn đến lỗi provider discovery hoặc không resolve được schema dependency.

## 4. Tạo SchemaFactory cho XML Schema

Ví dụ tối thiểu:

```java
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

Schema schema = factory.newSchema(new File("schema.xsd"));
```

`newSchema(File)` là cách thuận tiện khi XSD nằm trong file. Có thể truyền `Source` để compile schema từ file, stream hoặc DOM.

Nếu không tìm thấy provider hỗ trợ language identifier, `newInstance` có thể ném `IllegalArgumentException`. Không nên bắt lỗi này rồi âm thầm bỏ qua validation; đó là lỗi cấu hình triển khai cần được phát hiện sớm.

## 5. Chọn ngôn ngữ schema theo hợp đồng dữ liệu

SchemaFactory được thiết kế theo cơ chế provider. JDK mặc định không hỗ trợ mọi ngôn ngữ schema.

| Ngôn ngữ | Language identifier thường dùng | Khả năng hỗ trợ |
|---|---|---|
| W3C XML Schema | `http://www.w3.org/2001/XMLSchema` | Provider JAXP của JDK hỗ trợ XSD 1.0 |
| RELAX NG XML syntax | `http://relaxng.org/ns/structure/1.0` | Cần provider có hỗ trợ RELAX NG |
| Schematron | Không có hỗ trợ mặc định trong SchemaFactory của JDK | Cần engine riêng |
| JSON Schema | Không phải ngôn ngữ schema XML | Dùng validator JSON Schema riêng |

Truyền một URI vào `newInstance` không có nghĩa JDK mặc định hỗ trợ ngôn ngữ tương ứng. Provider phải được cài đặt và đăng ký đúng cách.

Nếu sản phẩm chỉ dùng XSD, chọn XSD rõ ràng và kiểm tra provider khi khởi động. Nếu cần RELAX NG hoặc ngôn ngữ khác, xác nhận provider và phiên bản trên mọi môi trường.

## 6. Không chọn schema language dựa trên phần mở rộng file

Phần mở rộng chỉ là quy ước đặt tên. File có đuôi .xsd vẫn có thể sai cú pháp hoặc dùng tính năng không được provider hỗ trợ. Một file có tên khác vẫn có thể chứa schema hợp lệ.

Không suy ra ngôn ngữ chỉ từ tên file. Hãy để cấu hình ứng dụng xác định language identifier, còn provider kiểm tra nội dung khi compile.

Cách này giúp deployment không phụ thuộc extension và tránh tự động chọn nhầm validator khi hệ thống hỗ trợ nhiều loại schema.

## 7. Phân biệt XSD 1.0 và XSD 1.1

XSD 1.0 và XSD 1.1 dùng cùng language identifier W3C XML Schema. URI truyền vào `SchemaFactory.newInstance` không đủ để yêu cầu XSD 1.1.

Provider JAXP tích hợp trong JDK hỗ trợ XML Schema 1.0. Nếu schema dùng tính năng XSD 1.1 như assertion, cần provider ngoài có hỗ trợ XSD 1.1 và cần kiểm tra phiên bản/edition cụ thể.

Không suy luận rằng nâng Java lên bản mới tự động làm provider mặc định hỗ trợ XSD 1.1. Khả năng ngôn ngữ phụ thuộc implementation/provider.

Khi nhiều nhóm cùng cung cấp schema, hãy công bố version XSD được phép dùng và validate schema trong pipeline build/deployment.

## 8. Provider discovery và môi trường triển khai

`SchemaFactory.newInstance(language)` dùng cơ chế tìm provider JAXP. Provider có thể đến từ cấu hình runtime, service provider configuration hoặc implementation mặc định của nền tảng.

Điều này quan trọng khi chạy cùng ứng dụng ở nhiều môi trường:

- Classpath hoặc module path có thể chứa provider bổ sung.
- ClassLoader có thể ảnh hưởng provider được tìm thấy.
- Provider ngoài có thể hỗ trợ ngôn ngữ/version khác.
- Runtime production có thể khác máy phát triển nếu dependency không được đóng gói nhất quán.

Không giả định provider luôn giống nhau nếu classpath hoặc runtime image thay đổi. Có thể ghi nhận tên lớp factory được chọn và kiểm tra năng lực schema ở bước khởi động.

## 9. Chỉ định provider cụ thể khi cần

JAXP có overload cho phép chỉ định tên lớp provider và ClassLoader:

```java
SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI,
        "com.example.xml.CustomSchemaFactory",
        Thread.currentThread().getContextClassLoader());
```

Tên lớp trong ví dụ là placeholder cho provider thật được triển khai cùng ứng dụng. Provider phải có mặt và tương thích JAXP.

Overload này được bổ sung sau Java 5. Code cần chạy trên Java 5 chỉ nên dùng `newInstance(String)` và cơ chế provider tương ứng của runtime.

Chỉ pin provider khi có lý do về version, tính năng hoặc khả năng tái lập. Cần kiểm tra license, lịch cập nhật bảo mật và compatibility trước khi đưa provider ngoài vào production.

## 10. Kiểm tra language identifier có provider hỗ trợ

Có thể kiểm tra khả năng hỗ trợ trước khi compile:

```java
String language = XMLConstants.W3C_XML_SCHEMA_NS_URI;

if (!SchemaFactory.isSchemaLanguageSupported(language)) {
    throw new IllegalStateException(
            "XML Schema provider is not available");
}

SchemaFactory factory = SchemaFactory.newInstance(language);
```

Kiểm tra này xác nhận có provider hỗ trợ language identifier. Nó không chứng minh schema cụ thể hợp lệ, provider hỗ trợ mọi feature hoặc XSD version mà ứng dụng yêu cầu.

Để xác nhận version, hãy compile schema đại diện có dùng tính năng của version đó và chạy kiểm thử trên đúng provider production.

## 11. Biên dịch schema từ Source

Khi schema đến từ nhiều nguồn hoặc cần gắn system ID, dùng `Source`:

```java
import java.io.File;
import javax.xml.transform.stream.StreamSource;

StreamSource source = new StreamSource(
        new File("schema/order.xsd"));

Schema schema = factory.newSchema(source);
```

`StreamSource(File)` thiết lập system ID từ file để các đường dẫn import/include tương đối có base URI.

Nếu tạo StreamSource từ Reader hoặc InputStream, hãy đặt system ID tường minh khi schema có dependency tương đối:

```java
StreamSource source = new StreamSource(reader);
source.setSystemId(
        "file:/opt/app/schema/order.xsd");

Schema schema = factory.newSchema(source);
```

Trong code thực tế, quản lý đóng Reader/InputStream bằng try-with-resources (Java 7+) hoặc finally theo mức Java mục tiêu. Nguồn phải còn khả dụng trong thời gian provider đọc và compile schema.

## 12. Nhiều schema source và schema composition

Có thể truyền nhiều Source vào `newSchema(Source[])` khi các schema tạo thành một tập hợp hợp lệ:

```java
import java.io.File;
import javax.xml.transform.Source;
import javax.xml.transform.stream.StreamSource;

Source[] sources = {
    new StreamSource(new File("schema/common.xsd")),
    new StreamSource(new File("schema/order.xsd")),
    new StreamSource(new File("schema/customer.xsd"))
};

Schema schema = factory.newSchema(sources);
```

Việc truyền nhiều Source không thay thế quy tắc target namespace và include/import của XSD.

Với XSD, `xs:include` thường kết hợp schema cùng target namespace (hoặc chameleon include), còn `xs:import` đưa schema namespace khác vào. Giữ đúng cấu trúc dependency thay vì gom file tùy tiện.

## 13. Resolve xs:include và xs:import

Khi compile XSD, provider có thể cần tải tài nguyên được tham chiếu qua include/import. `LSResourceResolver` cho phép ứng dụng kiểm soát việc tìm và cung cấp các tài nguyên đó.

Các tình huống thường gặp:

- Schema chính import namespace của schema dùng chung.
- Schema include file cùng thư mục.
- Schema được đóng gói trong classpath hoặc archive.
- Ứng dụng chỉ cho phép schema từ registry hoặc thư mục đã phê duyệt.

Không để schema không tin cậy tự do yêu cầu URL bên ngoài. Resolver có thể ánh xạ namespace/system ID sang tài nguyên đã kiểm soát, từ chối tài nguyên ngoài allowlist và trả lỗi rõ ràng.

Nếu không cần external schema, cấu hình chặn truy cập ngoài và không cung cấp resolver cho phép truy cập tùy ý.

## 14. Cấu hình LSResourceResolver

`SchemaFactory.setResourceResolver` nhận một `LSResourceResolver`. Ví dụ resolver từ chối tài nguyên ngoài bằng cách ném lỗi thay vì để provider tự resolve:

```java
import org.w3c.dom.ls.LSInput;
import org.w3c.dom.ls.LSException;
import org.w3c.dom.ls.LSResourceResolver;

factory.setResourceResolver(new LSResourceResolver() {
    public LSInput resolveResource(
            String type,
            String namespaceURI,
            String publicId,
            String systemId,
            String baseURI) {
        throw new LSException(
                LSException.PARSE_ERR,
                "External schema resource is not allowed");
    }
});
```

Trong API DOM LS, trả về `null` thường cho phép cơ chế resolution mặc định tiếp tục. Vì vậy, không trả null khi policy yêu cầu chặn tài nguyên ngoài.

Resolver production thường ánh xạ systemId/namespaceURI tới tài nguyên local đã xác thực, kiểm tra đường dẫn chống traversal và không cho phép URL tùy ý. Cần kết hợp external access restriction để có defense in depth.

## 15. ErrorHandler khi compile schema

`SchemaFactory.setErrorHandler` cho phép ứng dụng kiểm soát cảnh báo và lỗi khi đọc/biên dịch schema:

```java
import org.xml.sax.ErrorHandler;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;

factory.setErrorHandler(new ErrorHandler() {
    public void warning(SAXParseException e) throws SAXException {
        System.err.println("Schema warning: " + e.getMessage());
    }

    public void error(SAXParseException e) throws SAXException {
        throw e;
    }

    public void fatalError(SAXParseException e) throws SAXException {
        throw e;
    }
});
```

`SAXParseException` có thể cung cấp system ID, line number và column number để xác định vị trí lỗi. Không nên chỉ log thông báo chung "schema invalid" nếu cần chẩn đoán pipeline.

Cần phân biệt warning với error theo policy. Nếu warning cũng phải làm build thất bại, hãy áp dụng chính sách đó tường minh trong handler.

## 16. Biên dịch Schema và tạo Validator

Sau khi SchemaFactory tạo được Schema, dùng Schema để tạo Validator:

```java
import java.io.File;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.Validator;

Schema schema = factory.newSchema(new File("schema/order.xsd"));

Validator validator = schema.newValidator();
validator.validate(new StreamSource(new File("order.xml")));
```

Nếu XML không hợp lệ theo schema, validation thường ném `SAXException`. Lỗi đọc nguồn có thể ném `IOException`. Không biến cả hai thành một thông báo chung: IOException có thể do file không đọc được, còn SAXException có thể do dữ liệu sai hoặc lỗi parser/provider.

Schema có thể được dùng để tạo nhiều Validator cho các tài liệu khác nhau.

## 17. SchemaFactory, Schema và Validator có thread-safety khác nhau

Không được giả định mọi đối tượng trong API validation có cùng thread-safety:

| Đối tượng | Cách dùng |
|---|---|
| SchemaFactory | Không chia sẻ đồng thời; tạo riêng khi compile/configure |
| Schema | Thread-safe; có thể dùng chung để tạo Validator |
| Validator | Không thread-safe; tạo instance riêng cho mỗi lần validate hoặc worker |

Pattern phổ biến là compile schema một lần khi khởi động, giữ Schema dùng chung và tạo Validator mới cho từng lần validation.

Không giữ một Validator singleton để validate đồng thời nhiều request. Resolver, error handler và property gắn vào Validator cũng cần được cấu hình phù hợp với lần dùng đó.

## 18. Phân biệt lỗi chọn language, lỗi compile và lỗi validate

| Giai đoạn | Ví dụ lỗi | Cách xử lý |
|---|---|---|
| Chọn provider/language | Không tìm thấy provider hỗ trợ URI | Kiểm tra dependency, discovery và language identifier |
| Compile schema | XSD sai cú pháp, import không resolve, version không được hỗ trợ | Kiểm tra schema, system ID, resolver và provider |
| Validate instance | XML không thỏa content model, kiểu hoặc constraint | Trả lỗi validation cho dữ liệu đầu vào |
| Đọc nguồn | File thiếu quyền, stream lỗi | Xử lý IOException và nguồn dữ liệu |

Không retry bằng một language identifier khác chỉ để bỏ qua lỗi. Chọn sai ngôn ngữ có thể khiến tài liệu được kiểm tra theo quy tắc hoàn toàn khác.

## 19. XML instance không nên tự quyết định schema tin cậy

XML có thể chứa `xsi:schemaLocation` và `xsi:noNamespaceSchemaLocation` để gợi ý vị trí schema. Đây là hint trong tài liệu, không phải nguồn tin cậy để ứng dụng tự động tải mọi URL.

Trong hệ thống có ranh giới bảo mật, ứng dụng nên chọn schema từ cấu hình hoặc registry đã kiểm soát. Không để dữ liệu đầu vào quyết định schema nào được tải và dùng để xác thực chính nó.

`SchemaFactory.newSchema()` không tham số có thể tạo Schema dùng schema location hints từ instance theo cơ chế JAXP. Chỉ sử dụng cách này khi chính sách tin cậy và resource resolution đã được thiết kế rõ ràng; dịch vụ thường nên compile schema được cấu hình tường minh rồi validate instance bằng Schema đó.

## 20. Bảo vệ quá trình compile schema

Schema có thể chứa include/import và tham chiếu ngoài. Khi compile schema không tin cậy, bật secure processing và giới hạn external access:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

// JAXP 1.5+ (Java 7+): chặn truy cập ngoài mặc định.
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

Các thuộc tính ACCESS_EXTERNAL_* thuộc JAXP 1.5, không có trong Java 5/6. Với ứng dụng cần chạy trên Java 5/6, dùng feature tương ứng của provider và resolver kiểm soát; kiểm thử cấu hình bảo mật trên provider thực tế.

Nếu schema cần import/include nội bộ, không mở toàn bộ giao thức mạng. Dùng resolver allowlist cung cấp tài nguyên đã được đóng gói hoặc phê duyệt.

## 21. Bảo vệ cả parser đọc XML instance

Bảo mật SchemaFactory không tự động bảo vệ mọi parser đọc XML instance. Nếu Validator nhận StreamSource, provider có thể tự tạo parser; nếu ứng dụng truyền SAXSource hoặc DOMSource, parser/DOM có thể đã được tạo trước đó.

Với XML không tin cậy, cần kiểm soát parser và nguồn đầu vào:

- Tắt DTD/external entities theo policy.
- Tắt XInclude nếu không cần.
- Bật secure processing.
- Giới hạn kích thước input, độ sâu và tài nguyên theo khả năng parser.
- Không để external entity truy cập file hoặc network.
- Kiểm thử payload XXE/entity expansion trên provider production.

Nếu tự tạo DOM, cấu hình DocumentBuilderFactory an toàn trước khi parse. Nếu dùng SAXSource, tạo XMLReader với feature bảo mật tương ứng rồi truyền vào Source. Validation schema và hardening parser là hai lớp cấu hình khác nhau.

## 22. Tạo Schema dùng chung trong ứng dụng

Vì Schema có thể được chia sẻ, một pattern phù hợp là compile lúc khởi tạo service:

```java
import java.io.File;
import java.io.IOException;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import org.xml.sax.SAXException;

public final class XmlValidationService {
    private final Schema schema;

    public XmlValidationService(File xsdFile)
            throws SAXException {
        SchemaFactory factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);

        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);

        this.schema = factory.newSchema(xsdFile);
    }

    public void validate(File xmlFile)
            throws IOException, SAXException {
        Validator validator = schema.newValidator();
        validator.validate(new StreamSource(xmlFile));
    }
}
```

Mỗi lần gọi validate tạo Validator riêng. Nếu cần error handler, resource resolver hoặc giới hạn external access cho từng Validator, cấu hình instance mới trước khi validate.

Trong hệ thống nhiều request, có thể cache Schema theo phiên bản schema hoặc tenant policy. Không cache Validator dùng chung giữa các thread.

## 23. Schema versioning và tương thích dữ liệu

Chọn ngôn ngữ schema mới chỉ là bước đầu; schema còn thay đổi theo version. Ứng dụng cần xác định:

- Schema version nào được chấp nhận cho từng API/event.
- Cách chọn schema theo version contract.
- Thời gian hỗ trợ schema cũ trong migration.
- Quy tắc tương thích backward/forward.
- Cách xử lý tài liệu chưa khai báo version.
- Cách pin provider và language version trong build/deployment.

Không dùng một Schema chung để validate mọi phiên bản nếu content model khác nhau. Dùng registry hoặc map version → Schema đã compile, giới hạn cache và chỉ cho phép version đã công bố.

Khi thay đổi schema, chạy compatibility test trên dữ liệu thực tế và consumer trước khi rollout.

## 24. Benchmark và lựa chọn provider

Hiệu năng phụ thuộc kích thước schema, số import/include, kích thước XML, provider và workload. Không kết luận provider nào nhanh hơn chỉ từ một microbenchmark nhỏ.

Đo riêng:

- Thời gian discovery và tạo SchemaFactory.
- Thời gian compile schema.
- Thời gian validate một tài liệu.
- Chi phí tạo Validator.
- Bộ nhớ giữ Schema và cache.
- Thông lượng khi validate song song bằng Validator riêng.
- Hành vi khi schema invalid hoặc import dependency chậm.

Compile schema thường đắt hơn việc tạo Validator, vì vậy cache Schema theo cấu hình/version là lựa chọn phổ biến. Cache phải có giới hạn và invalidation khi schema hoặc provider config thay đổi.

## 25. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Truyền đường dẫn file thay cho language URI | Không tìm thấy provider | Dùng `XMLConstants.W3C_XML_SCHEMA_NS_URI` |
| Nhầm target namespace với language identifier | Chọn sai ngôn ngữ schema | Phân biệt URI ngôn ngữ và namespace nghiệp vụ |
| Chọn schema theo extension .xsd | Giả định sai nội dung/version | Chọn language từ cấu hình và compile schema |
| Giả định JDK mặc định hỗ trợ RELAX NG | newInstance thất bại | Cài provider tương ứng |
| Giả định URI phân biệt XSD 1.0 và 1.1 | Dùng provider không hỗ trợ feature | Kiểm tra version của provider |
| Cho XML instance tự chọn schema tin cậy | Tải schema ngoài ngoài ý muốn | Chọn schema từ registry/cấu hình |
| Không đặt system ID cho stream schema | Import/include tương đối không resolve | Đặt system ID ổn định |
| Mở external schema access rộng | SSRF hoặc đọc tài nguyên ngoài | Secure processing, access restriction và resolver allowlist |
| Chia sẻ SchemaFactory hoặc Validator đồng thời | Hành vi không thread-safe | Factory riêng khi compile, Validator riêng khi validate |
| Compile schema ở mỗi request | Tốn CPU và độ trễ | Cache Schema theo version/config |
| Bỏ qua ErrorHandler | Khó chẩn đoán vị trí schema sai | Ghi system ID, line và column |
| Xem parse XML là schema validation | XML sai cấu trúc nghiệp vụ vẫn được nhận | Chạy Validator |
| Xem SchemaFactory security là parser security | XML instance vẫn có thể gặp XXE | Hardening parser đọc instance riêng |
| Dùng XSD 1.1 với provider chỉ hỗ trợ 1.0 | Compile lỗi hoặc thiếu assertion | Chọn provider XSD 1.1 và test thực tế |

## 26. Bài thực hành

**Bối cảnh:** Một dịch vụ nhận XML order từ nhiều đối tác. Mỗi đối tác công bố schema và có thể nâng version theo hợp đồng.

### Bài A — Chọn language identifier

1. Tạo SchemaFactory với `XMLConstants.W3C_XML_SCHEMA_NS_URI`.
2. Xác nhận provider được chọn ở môi trường chạy.
3. Thử một language identifier không được hỗ trợ.
4. Giải thích vì sao .xsd không phải language identifier.
5. Phân biệt language URI, target namespace và system ID.

### Bài B — Compile và validate

1. Compile một XSD thành Schema.
2. Tạo Validator từ Schema.
3. Validate XML hợp lệ.
4. Validate XML sai kiểu dữ liệu hoặc thiếu phần tử bắt buộc.
5. Phân biệt SAXException và IOException.

### Bài C — XSD version và provider

1. Xác định provider hỗ trợ XSD 1.0 hay 1.1.
2. Thử schema có assertion XSD 1.1 nếu provider cho phép.
3. Xác nhận cùng language URI không tự chọn version.
4. Pin provider khi môi trường cần implementation cụ thể.
5. Ghi lại provider/version trong deployment.

### Bài D — Import/include và bảo mật

1. Tạo schema chính import schema common.
2. Đặt system ID để resolve tương đối.
3. Cấu hình LSResourceResolver allowlist.
4. Bật secure processing và giới hạn external access.
5. Thử schema tham chiếu URL ngoài và xác minh bị chặn.

### Bài E — Tái sử dụng và đồng thời

1. Compile Schema một lần khi service khởi tạo.
2. Validate nhiều XML bằng Validator riêng.
3. Chạy nhiều request đồng thời.
4. Không chia sẻ Validator giữa các thread.
5. Đo thời gian compile, tạo Validator và validate.

**Tiêu chí hoàn thành:** chọn đúng language identifier/provider, phân biệt XSD version, compile schema đúng cách, resolve dependency có kiểm soát, validate bằng Validator riêng và bảo vệ cả schema lẫn XML instance.

## 27. Ghi nhớ trọng tâm

- `SchemaFactory` chọn provider/ngôn ngữ schema và compile schema thành `Schema`.
- W3C XML Schema dùng language identifier `XMLConstants.W3C_XML_SCHEMA_NS_URI`.
- Language identifier khác target namespace và system ID của Source.
- Extension .xsd không tự xác định language hoặc version.
- Provider JDK tích hợp hỗ trợ XSD 1.0; XSD 1.1 cần provider có hỗ trợ cụ thể.
- RELAX NG cần provider phù hợp; Schematron và JSON Schema không mặc nhiên được SchemaFactory tích hợp hỗ trợ.
- Dùng `SchemaFactory.newInstance(String)` để discovery provider; pin provider khi deployment cần implementation cố định.
- Đặt system ID cho Source nếu schema có include/import tương đối.
- Dùng `LSResourceResolver` để kiểm soát schema dependency; không cho tài liệu không tin cậy tự tải URL tùy ý.
- `Schema` có thể được chia sẻ; tạo `Validator` riêng cho mỗi lần validation/thread.
- Phân biệt lỗi provider/language, compile schema, validate instance và lỗi I/O.
- Bật secure processing và giới hạn external access; hardening parser XML instance là lớp cấu hình riêng.
- Cache Schema theo version/configuration, không cache Validator dùng chung.
- `javax.xml.validation` là API từ Java 5 và vẫn áp dụng trong Java hiện đại.

### Tài liệu tham khảo chuẩn

- [Java SE API — SchemaFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/SchemaFactory.html)
- [Java SE API — Schema](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/Schema.html)
- [Java SE API — Validator](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/Validator.html)
- [Java SE API — LSResourceResolver](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/org/w3c/dom/ls/LSResourceResolver.html)
- [Java SE API — XMLConstants](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/XMLConstants.html)
- [W3C — XML Schema 1.0](https://www.w3.org/TR/xmlschema-1/)
- [W3C — XML Schema 1.1](https://www.w3.org/TR/xmlschema11-1/)
- [JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html)
