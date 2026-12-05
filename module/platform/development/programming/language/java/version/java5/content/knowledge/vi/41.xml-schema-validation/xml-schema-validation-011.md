# Giới hạn kích thước, độ phức tạp và quyền truy cập tài nguyên ngoài

## 1. Vì sao cần giới hạn khi xử lý XML?

XML là định dạng văn bản có cấu trúc. Một tài liệu nhỏ có thể chứa nhiều tầng element, rất nhiều attribute, nội dung văn bản dài, khai báo entity hoặc tham chiếu tới tài nguyên bên ngoài. Nếu ứng dụng parse và validate mọi đầu vào mà không đặt ngân sách, một request có thể tiêu thụ nhiều CPU, bộ nhớ, file descriptor hoặc kết nối mạng hơn dự kiến.

Trong Java, JAXP cung cấp API chuẩn để parse XML và kiểm tra XML Schema. Các thành phần thường gặp gồm `DocumentBuilderFactory`, `SAXParserFactory`, `SchemaFactory`, `Schema` và `Validator`. Những API này vẫn được sử dụng trong JDK hiện đại. Chúng cung cấp các điểm cấu hình bảo mật và giới hạn xử lý, nhưng không tự quyết định ngân sách tài nguyên phù hợp cho ứng dụng.

Bài học này tập trung vào ba nhóm kiểm soát:

- **Kích thước:** giới hạn số byte, kích thước sau giải nén, độ dài nội dung và số lượng dữ liệu đầu vào.
- **Độ phức tạp:** giới hạn độ sâu, entity expansion, số attribute, cấu trúc schema và mức xử lý đồng thời.
- **Tài nguyên bên ngoài:** ngăn XML hoặc XSD khiến ứng dụng tự ý đọc file, gọi URL, tải DTD hoặc truy cập schema ngoài.

Trong module `JAVA_VERSION_JAVA5`, nội dung ưu tiên JAXP và các thực hành còn áp dụng hiện nay. Mục tiêu là xây dựng pipeline validation có ngân sách rõ ràng, chẩn đoán được lỗi và đóng an toàn các đường truy cập không cần thiết.

Sau bài học, bạn có thể:

1. Xác định ngân sách byte, độ sâu, số node và thời gian xử lý.
2. Phân biệt giới hạn ở tầng HTTP, stream, parser và schema processor.
3. Bật secure processing và cấu hình giới hạn JAXP phù hợp.
4. Chặn DTD, external entity và truy cập external schema khi không cần.
5. Dùng resolver allowlist cho schema include/import hợp lệ.
6. Chọn StreamSource, SAX hoặc StAX thay vì luôn dựng DOM.
7. Giới hạn concurrency, output và thời gian chạy ở tầng ứng dụng.
8. Kiểm thử các trường hợp XML quá lớn, quá sâu, entity expansion và external access.

## 2. Các rủi ro tài nguyên thường gặp

Một pipeline XML có thể chịu nhiều kiểu tấn công hoặc lỗi vận hành:

| Rủi ro | Cơ chế | Tác động |
| --- | --- | --- |
| XML quá lớn | Body hoặc text node có kích thước bất thường | Tốn bộ nhớ, băng thông và thời gian parse |
| XML lồng quá sâu | Nhiều element lồng nhau | Tốn stack, CPU hoặc bộ nhớ; có thể gây lỗi parser |
| Quá nhiều element/attribute | Cây XML có số node lớn | Tốn bộ nhớ và thời gian validation |
| Entity expansion | Entity tham chiếu lồng nhau hoặc lặp nhiều lần | Khuếch đại dữ liệu và tiêu thụ CPU/bộ nhớ |
| External entity | Parser đọc file hoặc URL được tham chiếu | Lộ dữ liệu, SSRF hoặc truy cập mạng ngoài ý muốn |
| External schema | XSD import/include hoặc schema hint trỏ ra ngoài | Tải file/URL không được phép |
| Schema phức tạp | Nhiều type, choice, occurrence, pattern hoặc dependency | Tăng chi phí compile và validation |
| Request đồng thời | Nhiều tài liệu hợp lệ nhưng lớn cùng lúc | Cạn thread, heap, CPU hoặc kết nối |
| XML nén có tỷ lệ mở rộng cao | Dữ liệu nén nhỏ nhưng giải nén rất lớn | Vượt giới hạn sau khi giải nén |

Không phải mọi trường hợp đều được giải quyết bằng một property của JAXP. Giới hạn phải được đặt ở nhiều lớp: ingress, stream, parser, schema processor và runtime của ứng dụng.

## 3. Thiết kế ngân sách xử lý theo tầng

Một chính sách thực tế nên quy định rõ từng ngân sách:

| Tầng | Ví dụ giới hạn | Mục đích |
| --- | --- | --- |
| HTTP/API ingress | Kích thước request tối đa | Từ chối body quá lớn trước khi parse |
| Giải nén | Kích thước sau giải nén và tỷ lệ mở rộng | Chặn compression bomb |
| Input stream | Tổng byte đọc tối đa | Bảo vệ cả khi Content-Length thiếu hoặc không đáng tin |
| XML parser | Độ sâu, entity, số attribute, tên XML | Giới hạn cấu trúc parser phải xử lý |
| Schema processor | Occurrence và chi phí compile | Hạn chế schema quá phức tạp |
| Ứng dụng | Thời hạn request, concurrency, queue | Ngăn nhiều tác vụ cùng làm cạn tài nguyên |
| Hệ điều hành/container | CPU, memory, process và network | Tạo giới hạn cứng cho workload cần cô lập |

Các con số phải dựa trên contract và đo đạc. Ví dụ một API chỉ nhận thông điệp giao dịch nhỏ có thể đặt giới hạn vài MB; hệ thống nhập dữ liệu hàng loạt có thể cần ngưỡng khác. Không có một bộ giá trị phù hợp cho mọi ứng dụng.

Hãy ghi rõ đơn vị, giá trị mặc định, giá trị tối đa và cách thay đổi giới hạn. Từ chối sớm khi vượt ngân sách để không tiếp tục cấp phát tài nguyên cho một tài liệu chắc chắn không được chấp nhận.

## 4. Giới hạn kích thước đầu vào ở tầng ingress và stream

Không nên chờ parser đọc hết tài liệu mới kiểm tra kích thước. Hãy đặt giới hạn request body tại HTTP server, API gateway hoặc upload handler. Nếu request có thể được truyền theo chunk, vẫn cần đếm byte thực đọc; không chỉ tin header Content-Length.

Khi dữ liệu được nén, áp dụng giới hạn cho cả:

- Kích thước payload nén nhận từ mạng.
- Kích thước dữ liệu sau giải nén.
- Tỷ lệ giữa dữ liệu giải nén và dữ liệu nén.
- Thời gian và CPU dành cho giải nén.

Giới hạn file trước khi mở có thể hữu ích với file staging bất biến, nhưng không thay thế giới hạn trong lúc đọc nếu file có thể bị thay đổi. Với stream, dùng một bounded/counting stream hoặc cơ chế giới hạn body của framework để dừng khi vượt số byte cho phép.

Ví dụ kiểm tra file staging trước khi validation:

```java
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Validator;

private static final long MAX_XML_BYTES = 5L * 1024L * 1024L;

public static void validateFile(
        File stagedXml,
        Validator validator) throws Exception {

    if (!stagedXml.isFile()) {
        throw new IllegalArgumentException("XML file is unavailable");
    }

    if (stagedXml.length() > MAX_XML_BYTES) {
        throw new IllegalArgumentException("XML input exceeds size limit");
    }

    InputStream input = new FileInputStream(stagedXml);
    try {
        StreamSource source = new StreamSource(input);
        source.setSystemId(stagedXml.toURI().toString());
        validator.validate(source);
    } finally {
        input.close();
    }
}
```

Ví dụ giả định file staging không bị sửa bởi tác nhân khác trong lúc xử lý. Với dữ liệu đến trực tiếp từ mạng, hãy giới hạn stream trong khi đọc thay vì chỉ kiểm tra kích thước đã biết trước. Nếu framework đã cung cấp giới hạn body và stream có giới hạn, không cần tự tạo thêm bản sao byte array toàn bộ tài liệu.

## 5. Giới hạn độ sâu và số lượng node

Một XML có thể rất nhỏ nhưng lồng nhiều tầng element. Một tài liệu khác có thể chỉ sâu vài tầng nhưng chứa hàng triệu element hoặc attribute. Hai dạng này cần kiểm soát khác nhau.

Các biện pháp nên kết hợp:

- Đặt giới hạn độ sâu tối đa phù hợp với schema.
- Giới hạn tổng byte và số lượng phần tử ở tầng parser hoặc event stream.
- Giới hạn số attribute trên một element.
- Giới hạn độ dài tên element/attribute.
- Giới hạn độ dài text node hoặc trường dữ liệu theo contract.
- Từ chối cấu trúc lặp hoặc lồng sâu không cần thiết.

DOM giữ toàn bộ cây XML trong bộ nhớ. Vì vậy, chi phí heap thường lớn hơn kích thước file nguồn. Nếu chỉ cần kiểm tra cấu trúc hoặc xử lý tuần tự, SAX, StAX hoặc validation trực tiếp từ StreamSource có thể giảm nhu cầu giữ cây DOM.

Không có một property chuẩn duy nhất của JAXP đặt giới hạn tổng số node cho mọi provider. Nếu cần giới hạn số event, dùng SAX/StAX handler có bộ đếm hoặc cơ chế đếm ở tầng ứng dụng và dừng khi vượt ngưỡng.

## 6. Entity expansion và nguy cơ Billion Laughs

XML có thể khai báo entity trong DTD. Một entity có thể tham chiếu entity khác; cấu trúc lồng nhau có thể khiến lượng nội dung được mở rộng tăng rất nhanh so với tài liệu nguồn. Đây là một dạng XML denial of service thường được gọi là *Billion Laughs*.

Nếu ứng dụng không cần DTD hoặc entity tùy biến, chính sách an toàn là từ chối DOCTYPE và tắt external general/parameter entities. Việc chỉ đặt `setExpandEntityReferences(false)` không đủ để bảo vệ parser.

Nếu hệ thống có contract bắt buộc phải hỗ trợ entity, phải đặt giới hạn số lần expansion, tổng kích thước entity và kích thước từng entity theo tài liệu của parser provider. Chỉ bật tính năng cần thiết, dùng nguồn DTD tin cậy và kiểm thử trên đúng JDK/provider triển khai.

Đừng coi entity expansion limit là giới hạn kích thước toàn bộ XML. Nó chỉ kiểm soát một nhóm thao tác xử lý entity; body size, depth, node count và runtime vẫn cần ngân sách riêng.

## 7. Bật secure processing

JAXP định nghĩa feature `XMLConstants.FEATURE_SECURE_PROCESSING` để yêu cầu processor áp dụng chế độ xử lý an toàn. Có thể bật trên factory tương ứng trước khi tạo parser hoặc compile schema:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.validation.SchemaFactory;

DocumentBuilderFactory documentFactory =
        DocumentBuilderFactory.newInstance();
documentFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING,
        true);

SchemaFactory schemaFactory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
schemaFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING,
        true);
```

Secure processing là một lớp bảo vệ quan trọng, nhưng không thay thế giới hạn request và chính sách external access. Mức giới hạn cụ thể có thể phụ thuộc JAXP provider và JDK. Ứng dụng phải xác minh hành vi của runtime mục tiêu thay vì giả định feature này tự đặt mọi ngưỡng nghiệp vụ.

Bật feature trước khi tạo đối tượng xử lý. Với dữ liệu không tin cậy, cấu hình parser, schema factory và validator ở đúng giai đoạn; không chỉ bật trên một thành phần rồi cho rằng mọi thành phần còn lại đã được bảo vệ.

## 8. Các giới hạn JAXP trên JDK hiện đại

JDK có các thuộc tính giới hạn xử lý XML của implementation, thường dùng tiền tố `jdk.xml.`. Những thuộc tính này hữu ích để đặt ngưỡng cho parser và schema processor tích hợp của JDK.

| Thuộc tính | Kiểm soát |
| --- | --- |
| `jdk.xml.maxElementDepth` | Độ sâu tối đa của element |
| `jdk.xml.elementAttributeLimit` | Số attribute tối đa trên một element |
| `jdk.xml.maxXMLNameLimit` | Độ dài tên XML tối đa |
| `jdk.xml.entityExpansionLimit` | Số lần entity expansion |
| `jdk.xml.totalEntitySizeLimit` | Tổng kích thước entity |
| `jdk.xml.maxGeneralEntitySizeLimit` | Kích thước tối đa của một general entity |
| `jdk.xml.maxParameterEntitySizeLimit` | Kích thước tối đa của một parameter entity |
| `jdk.xml.entityReplacementLimit` | Số node được tạo trong quá trình thay thế entity |
| `jdk.xml.maxOccurLimit` | Giới hạn node phát sinh từ cấu trúc occurrence trong schema |

Tên, phạm vi áp dụng, giá trị mặc định và khả năng cấu hình của các thuộc tính này phụ thuộc JDK/provider. Chúng không phải một bộ API Java SE độc lập bảo đảm mọi implementation bên thứ ba có cùng hành vi.

Có thể cấu hình các thuộc tính hệ thống lúc khởi động JVM, ví dụ:

```text
-Djdk.xml.maxElementDepth=64
-Djdk.xml.elementAttributeLimit=128
-Djdk.xml.maxXMLNameLimit=256
-Djdk.xml.entityExpansionLimit=1000
-Djdk.xml.totalEntitySizeLimit=1000000
```

Các con số trên chỉ minh họa một chính sách giới hạn; cần điều chỉnh theo tài liệu hợp lệ thực tế và kiểm thử. Đặt property ở command line trước khi JAXP factory/parser được khởi tạo để cấu hình nhất quán cho tiến trình.

Một số property còn có thể được cấu hình qua API provider-specific trên factory/parser tương ứng. URI property và khả năng hỗ trợ phải tra theo tài liệu JAXP của JDK đang triển khai. Nếu property quan trọng bị từ chối, không âm thầm bỏ qua rồi tiếp tục xử lý dữ liệu không tin cậy bằng cấu hình yếu hơn.

## 9. Cấu hình parser DOM để chặn DTD và external entity

Khi thật sự cần DOM, cấu hình DocumentBuilderFactory trước khi tạo builder:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();

factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

// Không cho phép truy cập external DTD hoặc schema qua protocol.
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

// Các feature này được hỗ trợ bởi parser Xerces thường dùng trong OpenJDK.
factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true);
factory.setFeature(
        "http://xml.org/sax/features/external-general-entities",
        false);
factory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities",
        false);
factory.setFeature(
        "http://apache.org/xml/features/nonvalidating/load-external-dtd",
        false);

DocumentBuilder builder = factory.newDocumentBuilder();
```

Các URI feature cuối là feature của parser phổ biến, không phải mọi provider XML đều bắt buộc hỗ trợ. Hãy kiểm tra provider thực tế. Nếu một thiết lập bắt buộc không được hỗ trợ, xử lý như lỗi cấu hình và không tiếp tục bằng parser chưa được bảo vệ.

`ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` là thuộc tính JAXP giới hạn protocol được phép truy cập. Chuỗi rỗng nghĩa là không cho phép protocol external nào. `setExpandEntityReferences(false)` chỉ là thiết lập bổ sung, không thay thế việc chặn DOCTYPE và external entity.

## 10. Giới hạn external DTD và schema trong JAXP validation

Nếu ứng dụng dùng XSD, cần cấu hình cả SchemaFactory lúc compile và Validator lúc kiểm tra XML instance:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Schema schema = factory.newSchema(trustedSchemaSource);

Validator validator = schema.newValidator();
validator.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

Các thuộc tính external access của JAXP được bổ sung trong JAXP 1.5 (Java 7). Khi duy trì runtime cũ hơn, phải xác định rõ khả năng hỗ trợ; module này ưu tiên runtime Java hiện đại. Với provider không hỗ trợ thuộc tính bắt buộc, fail closed hoặc chọn provider đã được xác minh.

Khi không cần schema import/include bên ngoài, để giá trị rỗng là lựa chọn chặt chẽ. Nếu có dependency schema hợp lệ, dùng resolver allowlist thay vì mở toàn bộ protocol hoặc tin URL từ tài liệu đầu vào.

## 11. Schema include/import và LSResourceResolver allowlist

XSD có thể tham chiếu schema khác qua `xs:include` hoặc `xs:import`. Chặn external access có thể khiến schema hợp lệ không compile nếu dependency chưa được cung cấp. Cách giải quyết là đóng gói schema dependency hoặc dùng `LSResourceResolver` để ánh xạ identifier đã biết sang tài nguyên tin cậy.

Chính sách resolver nên:

1. Chỉ nhận namespace URI và system ID đã được đăng ký.
2. Ánh xạ identifier sang tài nguyên nằm trong classpath hoặc thư mục schema được bảo vệ.
3. Không mở URL tùy ý lấy từ XML hoặc XSD.
4. Từ chối identifier không nằm trong allowlist.
5. Không fallback về resolver mặc định cho identifier lạ.
6. Đặt system ID hợp lý cho resource được trả về nếu schema con có relative import/include.

Ví dụ khung resolver:

```java
import org.w3c.dom.ls.LSInput;
import org.w3c.dom.ls.LSResourceResolver;

public final class TrustedSchemaResolver
        implements LSResourceResolver {

    private final TrustedSchemaCatalog catalog;

    public TrustedSchemaResolver(TrustedSchemaCatalog catalog) {
        this.catalog = catalog;
    }

    public LSInput resolveResource(
            String type,
            String namespaceURI,
            String publicId,
            String systemId,
            String baseURI) {

        LSInput input = catalog.find(
                namespaceURI, systemId, baseURI);

        if (input == null) {
            throw new SecurityException(
                    "Schema resource is not in the trusted catalog");
        }
        return input;
    }
}
```

`TrustedSchemaCatalog` là thành phần của ứng dụng, chỉ tra cứu resource đã đóng gói hoặc đã được phê duyệt. Không triển khai nó bằng cách nối baseURI với systemId rồi gọi URL tùy ý. Cần kiểm tra URI, đường dẫn và quyền truy cập ở chính catalog.

Gắn resolver vào SchemaFactory trước khi compile. Nếu validator có thể cần resolve resource trong quá trình validation, cấu hình resolver trên Validator theo cùng chính sách. Không để `xsi:schemaLocation` trong XML instance tự quyết định schema nào được tải.

## 12. Không tin schemaLocation do XML gửi lên

XML instance có thể chứa attribute `xsi:schemaLocation` hoặc `xsi:noNamespaceSchemaLocation` gợi ý vị trí schema. Đây là dữ liệu do tài liệu cung cấp, không phải chỉ thị đáng tin cậy để ứng dụng tải URL.

Trong dịch vụ nhận XML:

- Chọn schema từ cấu hình ứng dụng, contract registry hoặc phiên bản đã đăng ký.
- Không tự động tải schema location từ request.
- Giới hạn external access trên Validator.
- Dùng resolver allowlist nếu contract cần dependency.
- Ghi nhận phiên bản schema đã dùng để chẩn đoán và tái hiện lỗi.

Schema là một phần của hợp đồng được quản lý. Người gửi XML không nên được quyền thay đổi chính quy tắc dùng để kiểm tra request bằng cách chèn một URL schema khác.

## 13. Chọn parser streaming hay DOM

DOM tạo cây đối tượng đại diện toàn bộ tài liệu. Cách này thuận tiện khi cần truy cập ngẫu nhiên, nhưng bộ nhớ tăng theo số lượng node và nội dung được giữ.

SAX và StAX cho phép xử lý theo luồng:

| Cách xử lý | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| DOM | Giữ cây tài liệu trong bộ nhớ | Tài liệu nhỏ, cần truy cập nhiều lần hoặc theo quan hệ node |
| SAX | Phát event tuần tự, không giữ toàn bộ cây | Xử lý tuần tự, đếm node, stream validation |
| StAX | Ứng dụng chủ động đọc event tuần tự | Pipeline pull-based, xử lý từng record |
| Validator với StreamSource | JAXP đọc XML từ stream để validation | Cần schema validation mà không cần tự dựng DOM |

Streaming giảm áp lực bộ nhớ nhưng không tự giới hạn kích thước hoặc thời gian. Vẫn cần giới hạn byte, depth, event count, entity và concurrency. Một số ràng buộc schema như identity constraint cũng có thể cần processor giữ trạng thái đáng kể.

Nếu cần đếm event, có thể dùng SAX handler hoặc StAX loop và dừng khi vượt số element, attribute hoặc text length đã quy định. Không tạo một DOM chỉ để đếm node nếu dữ liệu có thể lớn.

## 14. Giới hạn độ phức tạp của XSD

Không chỉ XML instance mới có thể tốn tài nguyên. XSD cũng là đầu vào cần quản lý, đặc biệt khi được tải từ nguồn ngoài hoặc do tenant tự cung cấp.

Các yếu tố làm schema phức tạp:

- Nhiều file import/include và dependency lồng nhau.
- Nhiều global element, type và substitution group.
- Content model có nhiều nhánh choice/sequence.
- Giá trị occurrence lớn hoặc cấu trúc lặp phức tạp.
- Nhiều identity constraint cần theo dõi key/keyref.
- Pattern và facet phức tạp.
- Recursive type hoặc dependency khó kiểm soát.

Chỉ compile schema tin cậy từ artifact đã review. Compile một lần khi khởi động hoặc khi phát hành phiên bản schema mới; không compile lại trên mỗi request.

Nếu nghiệp vụ thật sự cho phép người dùng gửi XSD, hãy coi schema đó là dữ liệu không tin cậy riêng biệt: giới hạn byte/depth/dependency, chặn external access, giới hạn compile time và thực hiện trong môi trường cô lập. Không để một request upload XSD làm thay đổi schema dùng chung cho toàn bộ tenant.

`jdk.xml.maxOccurLimit` có thể giới hạn một số cấu trúc occurrence khi dùng implementation JDK hỗ trợ property này. Đây không phải giới hạn tổng quát cho mọi dạng schema complexity; vẫn phải giới hạn kích thước schema và dependency.

## 15. Giới hạn thời gian, concurrency và bộ nhớ

JAXP không cung cấp một tham số chuẩn chung kiểu “timeout validation sau N mili giây” áp dụng cho mọi provider. Vì vậy, phải quản lý thời gian và concurrency ở tầng ứng dụng hoặc hệ điều hành.

Các biện pháp thường dùng:

- Đặt request deadline ở API gateway và service.
- Giới hạn số validation đang chạy đồng thời bằng bounded executor hoặc semaphore.
- Dùng bounded queue; từ chối hoặc back-pressure khi queue đầy.
- Giới hạn heap và CPU của process/container theo nền tảng triển khai.
- Tách xử lý XML không tin cậy sang worker process/container nếu cần hard timeout.
- Đặt giới hạn số lần retry và không retry vô hạn khi lỗi do payload.
- Dùng schema đã compile và tạo Validator riêng cho mỗi lần validation.

Không giả định gọi `Future.cancel(true)` luôn dừng ngay parser hoặc validator đang thực hiện công việc. Interruption có thể không được provider xử lý như một lệnh hủy tức thời. Khi cần giới hạn cứng với workload không tin cậy, process isolation và giới hạn tài nguyên của hệ điều hành đáng tin cậy hơn timeout mềm trong cùng JVM.

## 16. Phân biệt cấu hình parser, SchemaFactory và Validator

Mỗi đối tượng có phạm vi cấu hình riêng:

| Thành phần | Kiểm soát chính |
| --- | --- |
| DocumentBuilderFactory | Cách tạo DOM parser, namespace, DTD/entity và secure processing |
| SAXParserFactory/XMLReader | Cấu hình SAX parser và các feature/property của parser |
| SchemaFactory | Compile XSD, secure processing, external DTD/schema và resolver |
| Schema | Schema đã compile, có thể tái sử dụng |
| Validator | Validation instance, external access, resolver và ErrorHandler |
| HTTP/framework ingress | Request bytes, decompression và thời hạn nhận dữ liệu |
| Application runtime | Concurrency, queue, deadline và quota |

Cấu hình ở một tầng không tự động thay thế cấu hình ở tầng khác. Ví dụ, nếu ứng dụng parse DOM trước rồi truyền DOMSource cho Validator, XXE có thể đã xảy ra trong DocumentBuilder trước khi Validator nhận cây dữ liệu.

Hãy tạo một cấu hình bảo mật dùng chung theo từng provider, kiểm tra nó lúc startup và có test xác nhận hành vi. Không chỉ dựa vào một đoạn cấu hình được copy vào một factory mà quên parser khác trong cùng ứng dụng.

## 17. Chẩn đoán và ghi nhận khi vượt giới hạn

Khi XML vượt giới hạn, ứng dụng cần trả lỗi rõ ràng nhưng không tiết lộ thông tin nội bộ. Nên phân loại:

- Payload vượt byte limit.
- Độ sâu hoặc số lượng cấu trúc vượt ngưỡng.
- Entity expansion bị từ chối.
- External resource bị chặn.
- Schema không compile hoặc dependency không nằm trong allowlist.
- XML không hợp lệ theo schema.
- Lỗi I/O, timeout hoặc lỗi cấu hình provider.

Có thể ghi nhận các metric không chứa nội dung XML:

| Metric | Ý nghĩa |
| --- | --- |
| Số byte nhận/giải nén | Phát hiện request bất thường |
| Thời gian parse/validate | Theo dõi độ trễ và workload |
| Số lần vượt từng loại limit | Phát hiện pattern lạm dụng |
| Số validation đồng thời/queue depth | Theo dõi áp lực tài nguyên |
| Phiên bản schema | Tái hiện kết quả validation |
| Loại lỗi và vị trí dòng/cột | Hỗ trợ chẩn đoán |

Không log toàn bộ XML, secret, đường dẫn hệ thống hoặc URL nội bộ khi validation thất bại. Thông báo client có thể nêu trường hoặc dòng/cột sai; log nội bộ có thể giữ mã lỗi và correlation ID. Giới hạn độ dài message từ parser để tránh log injection hoặc log flooding.

## 18. Ví dụ pipeline validation có giới hạn và external access bị chặn

Ví dụ dưới đây minh họa cấu hình schema tin cậy một lần, sau đó tạo Validator riêng cho từng tài liệu. File XML là file staging đã được giới hạn kích thước và không cho tác nhân khác thay đổi trong lúc xử lý.

```java
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

public final class SafeXmlValidation {
    private static final long MAX_XML_BYTES =
            5L * 1024L * 1024L;

    private final Schema schema;

    public SafeXmlValidation(File trustedXsd) throws Exception {
        SchemaFactory factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);

        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        StreamSource xsdSource = new StreamSource(trustedXsd);
        xsdSource.setSystemId(trustedXsd.toURI().toString());

        this.schema = factory.newSchema(xsdSource);
    }

    public void validate(File stagedXml) throws Exception {
        if (!stagedXml.isFile()
                || stagedXml.length() > MAX_XML_BYTES) {
            throw new IllegalArgumentException(
                    "XML input is unavailable or too large");
        }

        Validator validator = schema.newValidator();
        validator.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        InputStream input = new FileInputStream(stagedXml);
        try {
            StreamSource source = new StreamSource(input);
            source.setSystemId(stagedXml.toURI().toString());
            validator.validate(source);
        } finally {
            input.close();
        }
    }
}
```

Ví dụ cần được bổ sung giới hạn stream tại ingress trong ứng dụng thực tế; kiểm tra `File.length()` chỉ phù hợp với file staging bất biến. Nếu schema có import/include hợp lệ, thay chính sách deny-all bằng resolver allowlist và chỉ cung cấp resource đã được phê duyệt. Các thuộc tính và feature bắt buộc phải được xác minh trên provider triển khai; nếu không hỗ trợ thì không tiếp tục với cấu hình yếu hơn.

## 19. Kiểm thử các giới hạn và đường truy cập

Không chỉ kiểm thử một XML hợp lệ và một XML sai schema. Cần kiểm tra cả ranh giới tài nguyên và chính sách external access.

| Trường hợp | Kỳ vọng |
| --- | --- |
| XML ngay dưới byte limit | Được đưa vào validation |
| XML vượt byte limit | Bị từ chối trước hoặc trong lúc đọc |
| Body chunked không có Content-Length đáng tin | Stream counter vẫn chặn khi vượt ngưỡng |
| XML sau giải nén vượt giới hạn | Bị từ chối sau giải nén |
| Element lồng quá sâu | Parser từ chối theo depth policy |
| Một element có quá nhiều attribute | Bị giới hạn hoặc bị từ chối |
| Entity expansion bất thường | DOCTYPE/entity bị chặn hoặc limit kích hoạt |
| External DTD trỏ tới file/URL | Không có truy cập ngoài chính sách |
| External schema trỏ tới URL tùy ý | Bị chặn |
| Import/include nằm trong catalog | Được resolve từ resource tin cậy |
| Import/include lạ | Resolver từ chối, không fallback mạng |
| Schema có occurrence quá lớn | Bị giới hạn theo provider policy |
| Nhiều request đồng thời | Concurrency/queue không vượt ngân sách |
| Provider không hỗ trợ property bắt buộc | Startup/configuration test thất bại rõ ràng |

Dùng test harness hoặc HTTP server giả lập để kiểm tra truy cập mạng ngoài. Không cần gọi một địa chỉ nội bộ thật để chứng minh SSRF bị chặn. Có thể dùng resolver ghi nhận identifier được yêu cầu và assert rằng chỉ catalog ID hợp lệ được phục vụ.

Kiểm thử với đúng JDK và JAXP provider production. Thay JDK/provider có thể làm khác giá trị mặc định hoặc hỗ trợ property; kiểm tra bảo mật phải là một phần của kiểm thử nâng cấp runtime.

## 20. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra Content-Length | Bỏ sót chunked body hoặc header không đáng tin | Đếm byte thực đọc |
| Chỉ giới hạn file nén | Payload giải nén có thể rất lớn | Giới hạn cả compressed và decompressed bytes |
| Dùng DOM cho tài liệu rất lớn | Heap tăng theo số node | Dùng streaming khi phù hợp và đặt byte/event limits |
| Chỉ bật secure processing | Không có ngân sách nghiệp vụ đầy đủ | Kết hợp parser limits, ingress limits và runtime quotas |
| Chỉ đặt entityExpansionLimit | Bỏ sót depth, bytes và external access | Đặt nhiều giới hạn độc lập |
| Chỉ dùng setExpandEntityReferences(false) | Không đủ ngăn XXE | Chặn DOCTYPE/external entity và external protocols |
| Cho phép mọi external schema | Có thể SSRF hoặc đọc file | Deny-by-default và resolver allowlist |
| Tin xsi:schemaLocation từ client | Client chọn schema được tải | Chọn schema từ registry/cấu hình tin cậy |
| Compile XSD mỗi request | Tốn CPU và tăng latency | Compile trusted Schema một lần, tái sử dụng |
| Chấp nhận XSD do user gửi vào process chính | Schema độc hại có thể tiêu thụ tài nguyên | Giới hạn và cô lập compile |
| Cho concurrency không giới hạn | Nhiều request hợp lệ vẫn làm cạn heap/CPU | Bounded executor, queue và back-pressure |
| Dựa vào Future.cancel để dừng parser tức thì | Provider có thể không dừng ngay | Dùng process isolation cho hard timeout |
| Nuốt lỗi property không hỗ trợ | Parser chạy với cấu hình yếu hơn dự kiến | Fail closed và kiểm tra provider |
| Log toàn bộ XML khi lỗi | Rò rỉ dữ liệu và log flooding | Log mã lỗi, correlation ID và vị trí có giới hạn |

## 21. Checklist triển khai production

1. Request body có giới hạn byte tại ingress không?
2. Stream có đếm byte thực đọc thay vì chỉ tin Content-Length không?
3. Payload nén có giới hạn cả kích thước sau giải nén và tỷ lệ mở rộng không?
4. Độ sâu element, số attribute, độ dài tên và số event có ngân sách không?
5. XML không cần DTD có bị từ chối DOCTYPE không?
6. External general/parameter entities có bị tắt khi không cần không?
7. FEATURE_SECURE_PROCESSING có được bật trên parser và schema processor liên quan không?
8. ACCESS_EXTERNAL_DTD và ACCESS_EXTERNAL_SCHEMA có được giới hạn theo chính sách không?
9. Các JAXP implementation limits có được cấu hình và xác minh trên JDK/provider thật không?
10. XSD có được lấy từ nguồn tin cậy và compile một lần không?
11. Include/import có resolver allowlist và không fallback tới URL tùy ý không?
12. XML instance có bị ngăn tự chọn schema bằng schemaLocation không?
13. DOM có được dùng chỉ khi kích thước phù hợp không?
14. Concurrency, queue, CPU, memory và deadline có được giới hạn không?
15. Có process isolation nếu cần hard timeout cho dữ liệu không tin cậy không?
16. Error message và log có tránh chứa XML/secret/URL nội bộ không?
17. Test có bao phủ payload quá lớn, quá sâu, entity expansion, external access và provider không hỗ trợ property không?
18. Chính sách limit có được xem xét lại khi schema hoặc workload thay đổi không?

## 22. Tài liệu tham khảo

- [Java SE 26 API — DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html): cấu hình DOM parser, feature, attribute và namespace awareness.
- [Java SE 26 API — SchemaFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/validation/SchemaFactory.html): compile schema, secure processing, external access và resource resolver.
- [Java SE 26 API — Validator](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/validation/Validator.html): validation, ErrorHandler, ResourceResolver và external access properties.
- [Java SE 26 API — XMLConstants](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/XMLConstants.html): FEATURE_SECURE_PROCESSING, ACCESS_EXTERNAL_DTD và ACCESS_EXTERNAL_SCHEMA.
- [Java XML Processing (JAXP) Security Guide](https://docs.oracle.com/en/java/javase/26/security/java-api-xml-processing-jaxp-security-guide.html): JAXP security properties, processing limits và cấu hình secure processing của JDK.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): ngăn XXE và kiểm soát external entities.
- [W3C XML Schema 1.0 Structures](https://www.w3.org/TR/xmlschema-1/): cấu trúc XSD và các ràng buộc schema.

**Ghi nhớ:** Bảo vệ XML cần ngân sách ở nhiều tầng. Giới hạn byte và dữ liệu sau giải nén ở ingress/stream; giới hạn depth, entity và cấu trúc ở parser; chặn external DTD/schema; chỉ resolve import/include từ catalog tin cậy; giới hạn concurrency và runtime ở ứng dụng. Secure processing là lớp nền, còn chính sách cụ thể phải được kiểm thử trên JDK/provider triển khai.
