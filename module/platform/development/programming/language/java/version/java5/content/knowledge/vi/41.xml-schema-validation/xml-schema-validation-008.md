# Schema có thể dùng chung và giới hạn chia sẻ Validator

## 1. Bối cảnh và mục tiêu

Khi một ứng dụng kiểm tra nhiều tài liệu XML theo cùng một bộ quy tắc XSD, việc biên dịch schema lặp lại cho từng tài liệu gây tốn thời gian và tài nguyên. JAXP tách quá trình này thành hai giai đoạn:

1. Dùng `SchemaFactory` biên dịch một hoặc nhiều nguồn XSD thành đối tượng `Schema`.
2. Tạo `Validator` từ `Schema` để kiểm tra từng tài liệu XML.

Ranh giới chia sẻ rất quan trọng trong ứng dụng đa luồng:

- `Schema` là đối tượng bất biến và thread-safe; có thể biên dịch một lần rồi chia sẻ cho nhiều luồng.
- `Validator` không thread-safe và không reentrant; không dùng chung một instance đồng thời cho nhiều lần validate.
- `SchemaFactory` không được bảo đảm thread-safe; nên dùng trong giai đoạn khởi tạo hoặc đồng bộ hóa việc biên dịch schema.

Vì vậy, mô hình phổ biến là giữ một `Schema` dùng chung và gọi `schema.newValidator()` để tạo `Validator` riêng cho mỗi lần kiểm tra. Đây là API `javax.xml.validation` có từ Java 5 và vẫn là cách tổ chức phù hợp trong ứng dụng Java hiện đại.

Sau bài học, bạn có thể:

- Phân biệt vai trò của `SchemaFactory`, `Schema` và `Validator`.
- Biên dịch XSD một lần và tái sử dụng `Schema`.
- Chia sẻ `Schema` giữa nhiều thread một cách an toàn.
- Tránh dùng chung `Validator` hoặc `SchemaFactory` đồng thời.
- Cấu hình `ErrorHandler` và resolver theo từng lần validate.
- Xử lý XSD import/include cùng system ID và base URI.
- Chọn `Source` phù hợp và thiết kế vòng đời tài nguyên.
- Thiết lập bảo vệ khi schema hoặc XML đến từ nguồn không tin cậy.

## 2. Ba đối tượng có vòng đời khác nhau

| Đối tượng | Vai trò | Cách quản lý |
| --- | --- | --- |
| `SchemaFactory` | Đọc và biên dịch XSD. | Dùng trong giai đoạn tạo/cập nhật schema; không chia sẻ đồng thời nếu chưa có đồng bộ. |
| `Schema` | Giữ bộ quy tắc đã biên dịch. | Bất biến, thread-safe; có thể dùng chung giữa nhiều request. |
| `Validator` | Kiểm tra một tài liệu theo Schema. | Có trạng thái cấu hình và xử lý; tạo riêng cho từng lần validate hoặc chỉ tái sử dụng tuần tự có kiểm soát. |

Có thể hình dung:

~~~text
XSD files
   |
   v
SchemaFactory -- compile once --> Schema (shared, immutable)
                                  |       |       |
                                  v       v       v
                              Validator Validator Validator
                                  |       |       |
                               XML A   XML B   XML C
~~~

`Schema` mô tả tập quy tắc đã biên dịch, không giữ trạng thái kết quả của từng tài liệu. `Validator` thực hiện một lần kiểm tra và có thể nhận `ErrorHandler`, `LSResourceResolver` cùng các thuộc tính riêng. Do đó, không nên để trạng thái của request này ảnh hưởng request khác bằng cách dùng chung một Validator.

## 3. Biên dịch Schema một lần

Với XML Schema 1.0, tạo factory bằng URI ngôn ngữ schema chuẩn:

~~~java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.transform.stream.StreamSource;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import org.xml.sax.SAXException;

public static Schema loadSchema(File xsdFile)
        throws SAXException, IOException {
    SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI);

    InputStream input = new FileInputStream(xsdFile);
    try {
        StreamSource source = new StreamSource(input);
        source.setSystemId(xsdFile.toURI().toString());

        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);

        return factory.newSchema(source);
    } finally {
        input.close();
    }
}
~~~

`newSchema(Source)` đọc và biên dịch XSD; nếu schema không hợp lệ hoặc không thể xử lý, thao tác có thể ném `SAXException`. Việc biên dịch nên diễn ra khi ứng dụng khởi tạo hoặc khi phiên bản schema được cập nhật, không lặp lại trong từng request.

`setSystemId()` cung cấp base URI cho nguồn XSD. Điều này quan trọng nếu schema có `xs:include` hoặc `xs:import` dùng `schemaLocation` tương đối. Nếu bỏ system ID, provider có thể không xác định được vị trí tương đối để nạp schema phụ.

Ví dụ trên dùng API có từ Java 5. Trong code production, nên khai báo cụ thể các exception có thể xảy ra, quản lý nguồn XSD theo cấu hình tin cậy và không bắt `Exception` quá rộng.

### 3.1. Schema có nhiều file include/import

Một XSD có thể tham chiếu schema khác:

~~~xml
<xs:include schemaLocation="common-types.xsd"/>
<xs:import namespace="urn:catalog" schemaLocation="catalog-types.xsd"/>
~~~

- `xs:include` kết hợp schema cùng target namespace theo quy tắc XML Schema.
- `xs:import` tham chiếu schema thuộc namespace khác.
- `schemaLocation` tương đối được phân giải dựa trên base URI của schema nguồn.

Đặt system ID chính xác cho từng `StreamSource` giúp provider xác định vị trí các tài nguyên liên quan. Nếu schema được đóng gói trong classpath hoặc tải từ kho tài liệu, hãy cung cấp system ID phù hợp và một resolver có chính sách rõ ràng.

Không giả định mọi import đều nằm trên filesystem hiện tại. Một ứng dụng có thể cần `LSResourceResolver` để ánh xạ namespace/location sang tài nguyên đã được phê duyệt. Resolver cho quá trình biên dịch được cấu hình trên `SchemaFactory`:

~~~java
factory.setResourceResolver(trustedSchemaResolver);
Schema schema = factory.newSchema(rootSchemaSource);
~~~

Chỉ cho phép các schema phụ thuộc đã biết. Không tự động tải URL bất kỳ do tài liệu hoặc request gửi đến.

### 3.2. Biên dịch nhiều schema nguồn

JAXP cho phép truyền một mảng `Source` vào `newSchema(Source[])` khi cần biên dịch một tập schema liên quan. Các nguồn cần có system ID phù hợp để xử lý quan hệ include/import. Việc nhiều nguồn thuộc cùng một schema set phải tuân theo quy tắc namespace và composition của XML Schema; không ghép tùy ý các XSD không tương thích.

Với schema đơn giản, `newSchema(Source)` thường dễ hiểu hơn. Dùng overload nhiều nguồn khi mô hình schema và cách phân phối tài liệu yêu cầu rõ ràng.

## 4. Schema có thể chia sẻ giữa nhiều thread

Sau khi biên dịch thành công, `Schema` không cung cấp thao tác thay đổi bộ quy tắc. Tài liệu API xác định `Schema` là immutable và thread-safe; nhiều thread có thể cùng gọi `newValidator()` trên một instance.

Ví dụ một service giữ schema ở field final:

~~~java
import javax.xml.validation.Schema;
import javax.xml.validation.Validator;
import javax.xml.transform.Source;
import java.io.IOException;
import org.xml.sax.SAXException;

public final class XmlValidationService {
    private final Schema schema;

    public XmlValidationService(Schema schema) {
        if (schema == null) {
            throw new IllegalArgumentException("schema is required");
        }
        this.schema = schema;
    }

    public void validate(Source xml)
            throws SAXException, IOException {
        Validator validator = schema.newValidator();
        validator.validate(xml);
    }
}
~~~

Mỗi lần gọi `validate()` tạo một Validator mới. Nhiều thread có thể cùng gọi method này vì chúng chỉ đọc field `schema` và mỗi lần có instance Validator riêng.

Không cần biên dịch lại XSD trong method `validate()`. Nếu schema không thay đổi, hãy giữ nguyên instance `Schema` trong suốt vòng đời service.

## 5. Validator không thread-safe và không reentrant

`Validator` có trạng thái như `ErrorHandler`, `LSResourceResolver`, feature và property. API không bảo đảm một Validator có thể được nhiều thread sử dụng đồng thời; nó cũng không được thiết kế để gọi lồng nhau trên cùng instance.

Ví dụ nguy hiểm:

~~~java
// Không dùng chung instance này cho nhiều thread.
private final Validator sharedValidator = schema.newValidator();

public void validate(Source xml) throws Exception {
    sharedValidator.validate(xml);
}
~~~

Nếu hai request cùng gọi method, cả hai có thể thao tác trên cùng Validator. Trạng thái nội bộ và handler/resolver có thể xung đột; kết quả có thể không xác định hoặc lỗi phụ thuộc timing.

### 5.1. Cách đúng: tạo Validator cho mỗi lần kiểm tra

~~~java
public void validate(Source xml) throws SAXException, IOException {
    Validator validator = schema.newValidator();
    validator.validate(xml);
}
~~~

Đây là lựa chọn mặc định nên ưu tiên. Việc tạo Validator từ Schema đã biên dịch thường rẻ hơn nhiều so với biên dịch lại XSD, đồng thời giữ ranh giới trạng thái rõ ràng.

Nếu mỗi lần validate cần ErrorHandler riêng, cấu hình trên instance mới trước khi gọi validate:

~~~java
Validator validator = schema.newValidator();
validator.setErrorHandler(requestErrorHandler);
validator.validate(xml);
~~~

Không đổi handler trên một Validator dùng chung trong lúc request khác đang validate.

### 5.2. Không gọi validate lồng nhau trên cùng Validator

Không dùng callback hoặc ErrorHandler để gọi lại `validate()` trên chính Validator đang xử lý tài liệu hiện tại. Một Validator không reentrant; việc gọi lồng có thể phá trạng thái xử lý.

Nếu callback cần kiểm tra một tài liệu XML khác, tạo Validator mới từ cùng Schema và quản lý vòng đời riêng. Cách này cũng tránh trộn error state giữa hai tài liệu.

## 6. SchemaFactory cũng cần quản lý riêng

`SchemaFactory` là factory có cấu hình và trạng thái trong quá trình biên dịch. API không bảo đảm thread-safe. Không chia sẻ một factory mutable cho nhiều thread cùng lúc để gọi `newSchema()`, `setFeature()` hoặc `setResourceResolver()`.

Mô hình đơn giản:

- Tạo SchemaFactory trong bước khởi tạo schema.
- Cấu hình feature, property và resolver trước khi biên dịch.
- Biên dịch Schema.
- Giữ Schema để tái sử dụng.
- Không giữ SchemaFactory làm singleton dùng đồng thời cho các request.

Nếu hệ thống cần biên dịch lại schema theo phiên bản, tạo factory riêng cho tác vụ reload hoặc đồng bộ toàn bộ quá trình sử dụng factory. Không để request thông thường tự thay đổi cấu hình factory.

## 7. ErrorHandler và kết quả validation

`Validator.validate()` có thể ném `SAXException` nếu XML không hợp lệ theo schema hoặc lỗi xử lý XML, và `IOException` khi đọc nguồn gặp lỗi I/O. Để ghi nhận lỗi theo request, cài `ErrorHandler` trên Validator riêng:

~~~java
import org.xml.sax.ErrorHandler;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;

public final class FailFastErrorHandler implements ErrorHandler {
    public void warning(SAXParseException e) throws SAXException {
        // Có thể ghi nhận warning theo chính sách ứng dụng.
    }

    public void error(SAXParseException e) throws SAXException {
        throw e;
    }

    public void fatalError(SAXParseException e) throws SAXException {
        throw e;
    }
}
~~~

Ví dụ dùng:

~~~java
Validator validator = schema.newValidator();
validator.setErrorHandler(new FailFastErrorHandler());
validator.validate(xmlSource);
~~~

Handler trên fail-fast với error/fatal error. Một ứng dụng khác có thể thu thập nhiều lỗi thay vì ném ngay, nhưng cần xác định rõ khi nào tài liệu được xem là invalid. Không coi việc `validate()` kết thúc mà không có exception là đủ nếu custom handler đã nuốt lỗi validation.

ErrorHandler nên là instance riêng theo lần validate hoặc bất biến/thread-safe nếu có chia sẻ có chủ đích. Không ghi trạng thái lỗi request vào một collection dùng chung mà không đồng bộ.

## 8. ResourceResolver và tài nguyên schema phụ thuộc

`LSResourceResolver` được dùng để phân giải tài nguyên schema. Có hai giai đoạn cần phân biệt:

- Khi biên dịch XSD, cấu hình resolver trên `SchemaFactory` để xử lý import/include.
- Khi validate, có thể cấu hình resolver trên `Validator` nếu quá trình xác thực cần phân giải tài nguyên ngoài theo hợp đồng của provider và schema.

Resolver phải áp dụng allowlist namespace, system ID hoặc tài nguyên nội bộ đã biết. Không tải tài nguyên tùy ý từ URL trong XML không tin cậy; việc đó có thể tạo SSRF, đọc file cục bộ hoặc tải schema không được phép.

Nếu toàn bộ XSD được đóng gói trong ứng dụng, có thể ánh xạ system ID đã biết sang tài nguyên classpath hoặc kho nội bộ. Trả về `null` thường cho phép provider dùng cơ chế phân giải mặc định; chỉ làm vậy khi fallback đó đã được cân nhắc và được phép. Với tài nguyên không nằm trong allowlist, nên từ chối rõ ràng thay vì âm thầm cho phép truy cập ngoài.

## 9. Chọn Source và vòng đời stream

`Validator.validate(Source)` nhận các dạng Source phổ biến:

| Source | Khi phù hợp |
| --- | --- |
| `StreamSource` | Có InputStream, Reader hoặc system ID. |
| `SAXSource` | Ứng dụng cần cấu hình SAX parser và event pipeline. |
| `DOMSource` | XML đã được parse thành DOM. |

Với `StreamSource`, truyền InputStream/Reader do ứng dụng quản lý và đóng đúng lúc. Nếu nguồn có include/import hoặc đường dẫn tương đối, thiết lập system ID. Với `DOMSource`, tài liệu DOM nên được tạo bằng parser namespace-aware:

~~~java
DocumentBuilderFactory dbf = DocumentBuilderFactory.newInstance();
dbf.setNamespaceAware(true);
~~~

Đối với XML có namespace, parse DOM không namespace-aware có thể làm mất thông tin namespace cần thiết cho validation. Đừng dùng lại một DOM đang bị thread khác sửa trong lúc validate.

Ví dụ kiểm tra stream:

~~~java
StreamSource xmlSource = new StreamSource(xmlInputStream);
xmlSource.setSystemId(documentUri);

Validator validator = schema.newValidator();
validator.validate(xmlSource);
~~~

Quy định rõ ai sở hữu và đóng `xmlInputStream`. `Validator` không thay thế quản lý vòng đời stream của ứng dụng.

## 10. Bảo mật khi biên dịch và validate

Schema dùng chung không có nghĩa mọi schema hoặc XML đều đáng tin. Các điểm cần kiểm soát:

- Chỉ biên dịch XSD từ nguồn được phê duyệt.
- Bật `XMLConstants.FEATURE_SECURE_PROCESSING` khi provider hỗ trợ và kiểm tra lỗi cấu hình.
- Dùng resolver allowlist cho import/include.
- Cấu hình parser XML chống truy cập external entity và external DTD theo yêu cầu hệ thống.
- Giới hạn kích thước tài liệu, độ sâu và tài nguyên xử lý theo khả năng của parser/provider.
- Không cho XML đầu vào tùy ý quyết định schema bên ngoài mà validator được phép tải.

`XMLConstants.FEATURE_SECURE_PROCESSING` thuộc JAXP và có trong Java 5. Các thuộc tính JAXP `ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` được bổ sung ở JAXP 1.5/Java 7; không đưa chúng vào code yêu cầu chạy Java 5. Trên runtime hiện đại, cấu hình các thuộc tính external-access này theo allowlist hoặc chuỗi rỗng nếu ứng dụng không cần truy cập ngoài, đồng thời kiểm tra provider có hỗ trợ.

Không bỏ qua exception khi bật feature bảo mật. Nếu môi trường yêu cầu giới hạn external access nhưng provider không hỗ trợ cấu hình cần thiết, hãy fail closed hoặc dùng parser/provider được hỗ trợ; không âm thầm tiếp tục với cấu hình yếu hơn.

## 11. Tái sử dụng Validator tuần tự và pooling

Tạo Validator mới cho mỗi lần validate thường là phương án dễ kiểm soát nhất. Nếu đo đạc cho thấy chi phí tạo Validator đáng kể, có thể cân nhắc pool Validator, nhưng mỗi instance phải được một thread mượn độc quyền trong suốt lần validate và được trả lại sau khi hoàn tất.

Pool cần:

- Không bao giờ cấp cùng một Validator cho hai request đồng thời.
- Xử lý exception và trạng thái lỗi trước khi trả instance.
- Đặt lại hoặc cấu hình lại handler/resolver/property theo request.
- Không trả lại instance nếu không thể xác định trạng thái sau lỗi.
- Có giới hạn kích thước pool và chính sách chờ rõ ràng.

`Validator.reset()` có thể khôi phục cấu hình về trạng thái ban đầu của implementation, nhưng không nên giả định nó giữ lại các handler/resolver tùy chỉnh. Nếu dùng pool, hãy đọc hợp đồng API của runtime mục tiêu và cấu hình lại toàn bộ phần cần thiết sau reset. Không pool chỉ vì suy đoán rằng tạo Validator chậm.

Không dùng `ThreadLocal<Validator>` như một cách mặc định để tránh chia sẻ. Thread-local có thể giữ tài nguyên lâu, gây rò trạng thái giữa các request tuần tự trên cùng thread và khó quản lý khi ứng dụng có thread pool. Nếu thật sự cần tái sử dụng, pool có lease độc quyền thường làm rõ vòng đời hơn.

## 12. Cập nhật phiên bản Schema

Schema đã biên dịch là bất biến. Khi XSD thay đổi, tạo một Schema mới rồi công bố phiên bản mới cho request tiếp theo; không cố sửa Schema cũ.

Một service có thể giữ tham chiếu Schema hiện tại và thay thế tham chiếu sau khi compile thành công. Chỉ publish schema mới sau khi biên dịch và kiểm tra hoàn tất; request đang chạy có thể tiếp tục dùng instance cũ, request mới dùng instance mới. Nếu nhiều phiên bản nghiệp vụ cùng tồn tại, quản lý Schema theo version key và không ghi đè nhầm cache.

Không xóa hoặc đóng một Schema đang được request sử dụng; Schema không có vòng đời close như stream. Việc giải phóng phụ thuộc tham chiếu và garbage collection sau khi không còn request giữ object.

## 13. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| Schema và Validator đều có thể dùng chung đồng thời. | Schema thread-safe; Validator không thread-safe và không reentrant. |
| Mỗi XML phải biên dịch lại XSD. | Biên dịch Schema một lần rồi tạo Validator mới cho mỗi lần kiểm tra. |
| SchemaFactory thread-safe vì là factory. | API không bảo đảm; không dùng chung factory mutable đồng thời. |
| Có thể đổi ErrorHandler trên Validator dùng chung theo request. | Trạng thái handler có thể xung đột; tạo Validator riêng. |
| Gọi validate lồng nhau trên cùng Validator là an toàn. | Validator không reentrant; tạo instance khác cho lần kiểm tra lồng. |
| Schema import/include luôn tìm được file tương đối. | Cần base URI/system ID và resolver phù hợp. |
| Schema dùng chung tự bảo vệ khỏi XSD độc hại. | Nguồn schema, external access và resolver vẫn phải được kiểm soát. |
| Resolver không ảnh hưởng bảo mật. | Resolver có thể mở truy cập file/network; dùng allowlist và cấu hình parser. |
| Validator tự đóng mọi InputStream do ứng dụng cấp. | Ứng dụng cần quy định và thực hiện quyền sở hữu/đóng stream. |
| Pool Validator luôn nhanh hơn. | Chỉ cân nhắc sau đo đạc; cần lease độc quyền, reset và cấu hình lại. |
| ACCESS_EXTERNAL_SCHEMA có sẵn trong Java 5. | Thuộc JAXP 1.5/Java 7; ghi rõ ranh giới phiên bản. |

## 14. Bài tập tự kiểm tra

**Câu 1.** Đối tượng nào nên được biên dịch một lần và chia sẻ giữa nhiều thread?

**Đáp án:** `Schema`, vì đối tượng này bất biến và thread-safe.

**Câu 2.** Vì sao không dùng chung một Validator cho nhiều request đồng thời?

**Đáp án:** Validator không thread-safe; trạng thái xử lý, handler và resolver có thể xung đột.

**Câu 3.** Có nên chia sẻ SchemaFactory như singleton để compile XSD song song không?

**Đáp án:** Không mặc định. SchemaFactory không được bảo đảm thread-safe; tạo riêng hoặc đồng bộ quá trình compile.

**Câu 4.** Vì sao phải đặt system ID cho StreamSource XSD?

**Đáp án:** Để provider có base URI phân giải schemaLocation tương đối trong xs:include và xs:import.

**Câu 5.** Khi nào cần ErrorHandler riêng cho mỗi Validator?

**Đáp án:** Khi cần thu thập hoặc chuyển đổi lỗi theo request; cấu hình handler trên Validator riêng tránh rò trạng thái.

**Câu 6.** Có nên pool Validator không?

**Đáp án:** Chỉ sau khi đo đạc chứng minh có lợi; mỗi instance phải được mượn độc quyền và reset/cấu hình lại đúng cách.

**Câu 7.** ACCESS_EXTERNAL_SCHEMA có dùng được trong Java 5 không?

**Đáp án:** Không. Thuộc JAXP 1.5/Java 7; Java 5 cần các biện pháp bảo vệ tương thích khác và provider phù hợp.

## Ghi nhớ

Biên dịch XSD bằng SchemaFactory một lần thành Schema rồi chia sẻ Schema giữa các thread. Schema bất biến và thread-safe; Validator không thread-safe, không reentrant, vì vậy tạo Validator riêng cho mỗi lần validate. SchemaFactory cũng không được bảo đảm thread-safe và nên giới hạn trong giai đoạn khởi tạo/reload. Cấu hình ErrorHandler, resolver và Source theo từng tác vụ; đặt system ID cho schema có import/include; kiểm soát external resource và parser theo phiên bản JAXP. Chỉ pooling Validator sau khi đo đạc và bảo đảm mượn độc quyền.

### Tài liệu tham khảo

- [Java SE API — Schema](https://docs.oracle.com/javase/8/docs/api/javax/xml/validation/Schema.html): tính bất biến, thread-safety và tạo Validator.
- [Java SE API — Validator](https://docs.oracle.com/javase/8/docs/api/javax/xml/validation/Validator.html): giới hạn thread-safety/reentrancy, validate, resolver và reset.
- [Java SE API — SchemaFactory](https://docs.oracle.com/javase/8/docs/api/javax/xml/validation/SchemaFactory.html): biên dịch schema, feature, property và resource resolver.
- [Java SE API — XMLConstants](https://docs.oracle.com/javase/8/docs/api/javax/xml/XMLConstants.html): namespace URI, secure processing và external-access properties.
- [W3C XML Schema](https://www.w3.org/XML/Schema): đặc tả XML Schema và quan hệ include/import.
