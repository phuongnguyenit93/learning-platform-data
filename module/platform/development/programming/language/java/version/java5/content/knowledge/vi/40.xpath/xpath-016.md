# Kiểm soát phân tích XML, thực thể ngoài và truy cập tài nguyên

XPath chỉ truy vấn cây XML đã được tạo. Trước khi XPath đọc được node, parser phải phân tích nguồn XML; ở bước đó parser có thể gặp DTD, entity, XInclude hoặc tham chiếu schema và cố truy cập tệp hay mạng. Nếu parser tự động phân giải tài nguyên ngoài từ dữ liệu không tin cậy, ứng dụng có thể gặp XXE (XML External Entity), đọc tệp cục bộ, SSRF hoặc tiêu thụ tài nguyên quá mức.

Trong Java, JAXP cung cấp API chuẩn để cấu hình parser và kiểm soát quyền truy cập tài nguyên. Với DOM, cần harden đúng `DocumentBuilderFactory` được dùng để tạo `DocumentBuilder`; với SAX hoặc StAX phải cấu hình parser tương ứng. Cấu hình một factory không tự bảo vệ parser khác trong ứng dụng. Các ví dụ nền tảng trong bài tương thích Java 5; thuộc tính giới hạn truy cập ngoài được bổ sung từ Java 7 được đánh dấu riêng.

## 1. Ranh giới bảo mật nằm trước bước XPath

Một luồng xử lý XML thường gồm các bước:

1. Nhận byte hoặc ký tự XML từ request, file, message queue hay dịch vụ khác.
2. Parser phân tích cú pháp, xử lý entity và tạo DOM/SAX/StAX event.
3. Ứng dụng chạy XPath trên cây DOM hoặc xử lý event.
4. Ứng dụng chuyển kết quả thành dữ liệu nghiệp vụ.

Nếu bước 2 được phép tải tài nguyên ngoài, tác động có thể xảy ra trước khi biểu thức XPath được chạy. Vì vậy, giới hạn quyền truy cập phải được đặt tại parser và các thành phần XML có khả năng phân giải URI.

XPath 1.0 trong JAXP không tự tải external entity từ cây DOM đã parse. Tuy nhiên, dùng XPath sau một lần parse không an toàn vẫn có thể để lộ dữ liệu đã bị parser đọc vào cây. Hãy bảo vệ nguồn XML ngay từ bước parse, không dựa vào việc biểu thức XPath có lọc node nhạy cảm hay không.

## 2. Các rủi ro khi cho phép tài nguyên ngoài

XML có thể khai báo document type và entity:

```xml
<!DOCTYPE note [
  <!ENTITY company "Example">
]>
<note>&company;</note>
```

Entity nội bộ như trên có thể là một phần hợp lệ của XML. Rủi ro tăng lên khi entity trỏ tới tài nguyên bên ngoài hoặc lồng nhiều lần để mở rộng thành lượng dữ liệu rất lớn.

| Rủi ro | Cách xảy ra | Tác động có thể có |
| --- | --- | --- |
| XXE đọc tệp | External entity tham chiếu URI file | Nội dung file mà tiến trình được phép đọc có thể bị đưa vào kết quả |
| SSRF | External entity trỏ tới HTTP hoặc dịch vụ nội bộ | Parser tạo request từ mạng của máy chủ ứng dụng |
| External DTD | Parser tải DTD từ URI trong DOCTYPE | Truy cập mạng ngoài ý muốn, phụ thuộc nội dung bên ngoài |
| Entity expansion | Entity lồng nhau mở rộng thành lượng dữ liệu lớn | CPU, bộ nhớ hoặc thời gian parse tăng mạnh |
| XInclude | Parser xử lý chỉ thị include và lấy tài nguyên được tham chiếu | Đọc thêm nội dung ngoài tài liệu gốc |
| Schema import/include | Schema tham chiếu schema khác qua URI | Parser/schema compiler truy cập tài nguyên ngoài |
| XSLT import/document | Transformer tải stylesheet hoặc tài liệu khác | Đọc file, truy cập mạng hoặc tiêu thụ tài nguyên ngoài |

Mức độ ảnh hưởng phụ thuộc quyền của tiến trình, cấu hình parser, resolver, network egress và cách ứng dụng trả lỗi hoặc kết quả cho người gọi.

## 3. External general entity và parameter entity

External general entity thường được tham chiếu trong nội dung XML. External parameter entity được dùng trong DTD và có thể kéo thêm khai báo từ một nguồn ngoài. Chỉ tắt một trong hai loại không đủ nếu parser vẫn xử lý loại còn lại.

Ví dụ minh họa một tài liệu không nên được parse với cấu hình cho phép external entity:

```xml
<!DOCTYPE data [
  <!ENTITY external SYSTEM "file:///path/to/sentinel.txt">
]>
<data>&external;</data>
```

Nếu parser phân giải entity này, nó có thể đọc tài nguyên theo quyền của tiến trình. Một URI HTTP thay cho URI file có thể khiến parser gửi request ra mạng.

Trong ứng dụng xử lý XML do người dùng cung cấp, chính sách an toàn thường là từ chối DOCTYPE hoàn toàn. Nếu nghiệp vụ bắt buộc dùng DTD, chỉ cho phép một tập tài nguyên đã kiểm soát bằng resolver allowlist; không bật tải URI tùy ý.

## 4. Nguyên tắc cấu hình an toàn

Một cấu hình parser phòng thủ nên thực hiện đồng thời các việc sau:

- Bật secure processing để yêu cầu provider áp dụng các giới hạn xử lý an toàn.
- Tắt external general entities và external parameter entities.
- Tắt tải external DTD.
- Từ chối DOCTYPE nếu ứng dụng không cần DTD.
- Tắt XInclude nếu không có yêu cầu nghiệp vụ rõ ràng.
- Cài EntityResolver từ chối hoặc ánh xạ tường minh tài nguyên được phép.
- Trên JAXP Java 7 trở lên, giới hạn protocol truy cập DTD/schema bằng các thuộc tính ACCESS_EXTERNAL.
- Giới hạn kích thước đầu vào và thời gian xử lý ở tầng ứng dụng.

`FEATURE_SECURE_PROCESSING` là một lớp bảo vệ, không phải công tắc duy nhất thay thế việc tắt external entity và external access. Mặc định của provider có thể khác nhau; cấu hình cần được đặt rõ ràng và kiểm thử trên provider thực tế.

## 5. Hardening DOM bằng API Java 5

`DocumentBuilderFactory` có thể cấu hình các feature trước khi tạo builder. Ví dụ sau dùng các URI feature phổ biến của JAXP/Xerces để từ chối DOCTYPE và tắt tải entity ngoài:

```java
import java.io.IOException;

import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;

import org.xml.sax.EntityResolver;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;

public final class SecureXml {

    private SecureXml() {
    }

    public static DocumentBuilder newSecureDocumentBuilder()
            throws ParserConfigurationException {
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);

        // Xerces feature: reject every DOCTYPE declaration.
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true);

        // Disable both kinds of external entities.
        factory.setFeature(
                "http://xml.org/sax/features/external-general-entities",
                false);
        factory.setFeature(
                "http://xml.org/sax/features/external-parameter-entities",
                false);

        // Do not fetch an external DTD.
        factory.setFeature(
                "http://apache.org/xml/features/nonvalidating/load-external-dtd",
                false);

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setEntityResolver(new EntityResolver() {
            public InputSource resolveEntity(
                    String publicId, String systemId)
                    throws SAXException, IOException {
                throw new SAXException(
                        "External entity resolution is disabled");
            }
        });
        return builder;
    }
}
```

Các feature URI của Xerces được nhiều JDK provider sử dụng, nhưng không phải mọi XML provider đều bắt buộc hỗ trợ mọi URI. Nếu feature quan trọng không được hỗ trợ, factory có thể ném `ParserConfigurationException` hoặc `IllegalArgumentException`; `setXIncludeAware()` cũng có thể ném `UnsupportedOperationException` nếu provider không hỗ trợ. Trong luồng xử lý dữ liệu không tin cậy, hãy fail closed: không tiếp tục parse bằng cấu hình mặc định sau khi hardening thất bại.

`setXIncludeAware(false)` và `setExpandEntityReferences(false)` bổ sung kiểm soát, nhưng không thay thế việc tắt external entities và external DTD. Đặc biệt, `setExpandEntityReferences(false)` chỉ ảnh hưởng cách node entity được thể hiện trong DOM; không nên xem nó là biện pháp ngăn parser truy cập mạng hoặc file.

Resolver trong ví dụ từ chối mọi external entity bằng exception. Nếu tài liệu không có DOCTYPE, resolver không cần truy cập tài nguyên ngoài. Chính sách này phù hợp khi ứng dụng không có nhu cầu DTD.

## 6. Parse XML bằng builder đã harden

Sau khi cấu hình factory, chỉ dùng builder được tạo từ cấu hình đó:

```java
import java.io.StringReader;

import javax.xml.parsers.DocumentBuilder;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;

String xml = "<books><book id='b1'>Java</book></books>";

DocumentBuilder builder =
        SecureXml.newSecureDocumentBuilder();
Document document = builder.parse(
        new InputSource(new StringReader(xml)));
```

Nếu dùng `DocumentBuilderFactory.newInstance()` ở một nơi khác rồi parse bằng builder mới, cấu hình an toàn trong `SecureXml` không có tác dụng với builder khác đó. Tạo một đường đi rõ ràng để mọi nguồn XML không tin cậy đều đi qua parser đã harden.

Không tự gán system ID từ dữ liệu người dùng vào `InputSource` nếu không cần. System ID có thể được dùng để phân giải URI tương đối trong DTD, entity hoặc schema. Nếu cần base URI cho tài liệu hợp lệ, lấy nó từ nguồn đáng tin cậy và vẫn giữ chính sách resolver/ACCESS_EXTERNAL.

## 7. Thuộc tính ACCESS_EXTERNAL từ Java 7

JAXP 1.5 bổ sung các thuộc tính giới hạn protocol truy cập ngoài. Các hằng `XMLConstants.ACCESS_EXTERNAL_DTD` và `XMLConstants.ACCESS_EXTERNAL_SCHEMA` có từ Java 7; do đó đoạn code này cần Java 7 trở lên:

```java
DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();

factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

Giá trị chuỗi rỗng có nghĩa là không cho phép protocol ngoài nào được truy cập qua cơ chế tương ứng. Có thể liệt kê protocol như `file` hoặc `https`, nhưng cho phép cả một protocol không tương đương allowlist một file cụ thể. Với nhu cầu tài nguyên cục bộ xác định, resolver ánh xạ URI đã duyệt sang resource đóng gói thường an toàn và dễ kiểm soát hơn.

Provider không hỗ trợ thuộc tính có thể ném `IllegalArgumentException`. Không bỏ qua lỗi rồi tiếp tục với cấu hình yếu hơn khi parse dữ liệu không tin cậy. Hãy kiểm tra JDK/provider triển khai và xác nhận thuộc tính được áp dụng thành công.

Java 5 và Java 6 không có các hằng ACCESS_EXTERNAL trong `XMLConstants`. Với baseline đó, dùng feature tương thích, resolver từ chối, và chỉ chấp nhận parser/provider đã được kiểm thử. Khi chạy trên Java hiện đại, giữ thêm các thuộc tính ACCESS_EXTERNAL để có lớp kiểm soát protocol rõ ràng.

## 8. Nếu cần một số DTD hoặc schema đáng tin cậy

Một số ứng dụng phải đọc DTD hoặc schema đã được quản lý, chẳng hạn tài liệu XML nội bộ theo một phiên bản contract. Không cần mở toàn bộ quyền truy cập tài nguyên ngoài để đáp ứng trường hợp này.

Thiết kế resolver allowlist:

1. Chỉ chấp nhận các public ID hoặc system ID đã biết.
2. Ánh xạ từng ID sang resource đóng gói trong ứng dụng hoặc kho nội bộ được kiểm soát.
3. Từ chối mọi ID không nằm trong allowlist.
4. Không tải URI do tài liệu đầu vào tự cung cấp.
5. Kiểm thử cả ID hợp lệ và ID giả mạo.

Với DTD, dùng `EntityResolver` để trả về nội dung đã tin cậy hoặc ném `SAXException`. Với XML Schema, dùng `LSResourceResolver` trong `SchemaFactory`/`Validator` để ánh xạ import/include tới resource được duyệt. Resolver không nên chuyển tiếp URI đầu vào tới HTTP client hoặc mở file tùy ý.

Nếu ứng dụng không thật sự cần DTD, chính sách đơn giản nhất là từ chối DOCTYPE. Nếu chỉ cần XSD, compile schema từ nguồn đáng tin cậy trước, giới hạn external access và gắn `Schema` đã tạo vào parser thay vì cho tài liệu đầu vào tự chọn schema tùy ý.

## 9. Bảo vệ SAX parser riêng

`SAXParserFactory` tạo parser event-driven độc lập với `DocumentBuilderFactory`. Vì vậy, không thể giả định hardening DOM tự động áp dụng cho SAX. Cấu hình các feature tương tự trên đúng SAX factory và cài resolver trên `XMLReader`:

```java
SAXParserFactory factory = SAXParserFactory.newInstance();
factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true);
factory.setFeature(
        "http://xml.org/sax/features/external-general-entities",
        false);
factory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities",
        false);

XMLReader reader = factory.newSAXParser().getXMLReader();
reader.setEntityResolver(denyExternalEntities);
```

Đoạn code minh họa dùng biến `denyExternalEntities` là EntityResolver từ chối external entity như phần DOM. Trong code thực tế cần import `javax.xml.parsers.SAXParserFactory`, `org.xml.sax.XMLReader` và xử lý các exception cấu hình/parser tương ứng.

Nếu dùng SAX trực tiếp qua `XMLReader` lấy từ thư viện khác, phải cấu hình đúng reader đó. Đừng cấu hình một factory rồi lại parse bằng parser được tạo từ một factory hoặc provider khác.

## 10. StAX và giới hạn theo phiên bản Java

StAX là API pull parsing, được đưa vào Java SE từ Java 6; nó không thuộc baseline Java 5. Nếu ứng dụng hiện đại dùng `XMLInputFactory`, phải cấu hình thuộc tính của StAX provider:

```java
XMLInputFactory factory = XMLInputFactory.newInstance();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, Boolean.FALSE);
factory.setProperty(
        "javax.xml.stream.isSupportingExternalEntities",
        Boolean.FALSE);
```

Hai thuộc tính trên tắt DTD và external entities trong provider StAX hỗ trợ chúng. Nếu provider không nhận thuộc tính, hãy coi đó là lỗi cấu hình và không parse dữ liệu không tin cậy. Có thể kết hợp `XMLConstants.ACCESS_EXTERNAL_DTD` trên JAXP 1.5/Java 7+ nếu provider hỗ trợ.

Không dùng đoạn StAX này trong source phải biên dịch trên Java 5. Chọn parser phù hợp baseline và xác minh toàn bộ feature bảo mật trên implementation thực tế.

## 11. Schema validation cũng có thể truy cập tài nguyên

Việc bật validation không tự làm XML an toàn. DTD validation có thể kích hoạt tải DTD; XSD có thể dùng import/include để tham chiếu schema khác. Hãy tạo `Schema` từ nguồn đáng tin cậy và giới hạn quyền truy cập ngoài trên `SchemaFactory`:

```java
SchemaFactory schemaFactory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

schemaFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);

// JAXP 1.5 properties: Java 7+
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Schema schema = schemaFactory.newSchema(trustedSchemaSource);
DocumentBuilderFactory documentFactory =
        DocumentBuilderFactory.newInstance();
documentFactory.setNamespaceAware(true);
documentFactory.setXIncludeAware(false);
documentFactory.setExpandEntityReferences(false);
documentFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
documentFactory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true);
documentFactory.setFeature(
        "http://xml.org/sax/features/external-general-entities",
        false);
documentFactory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities",
        false);
documentFactory.setFeature(
        "http://apache.org/xml/features/nonvalidating/load-external-dtd",
        false);
documentFactory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
documentFactory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
documentFactory.setSchema(schema);
```

Các thuộc tính ACCESS_EXTERNAL trong ví dụ yêu cầu Java 7+. Factory parse instance vẫn phải được harden riêng, dù SchemaFactory đã được cấu hình; schema đã compile không tự làm parser an toàn. `SchemaFactory` và `DocumentBuilderFactory.setSchema()` thuộc JAXP có từ Java 5. Với Java 5/6, cần resolver chặt chẽ và provider đã kiểm thử; không bỏ kiểm soát chỉ vì các thuộc tính protocol chưa có.

Schema được cung cấp phải là nguồn tin cậy do ứng dụng quản lý. Không lấy schema location tùy ý từ XML đầu vào rồi tải trực tiếp. Nếu contract yêu cầu resolve import/include, dùng resolver ánh xạ URI đã duyệt tới schema cục bộ.

## 12. XSLT và external stylesheet là một ranh giới riêng

Nếu ứng dụng dùng XSLT, `TransformerFactory` cũng có thể tải stylesheet import/include hoặc tài liệu qua hàm mở rộng như `document()`. Hardening parser XML không tự khóa quyền truy cập của transformer.

Trên JAXP 1.5/Java 7+, giới hạn riêng:

```java
TransformerFactory factory =
        TransformerFactory.newInstance();
factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
```

Chỉ cho phép stylesheet và tài liệu ngoài qua resolver được kiểm soát khi thật sự cần. Không coi `ACCESS_EXTERNAL_DTD` trên DocumentBuilderFactory là thiết lập toàn cục cho mọi API XML trong process.

## 13. Liên hệ với XPath trong ứng dụng

Một quy trình an toàn nên tách rõ hai trách nhiệm:

- Parse XML bằng parser đã harden, có giới hạn truy cập tài nguyên.
- Compile và evaluate XPath trên DOM đã được tạo.

Ví dụ:

```java
Document document = SecureXml.newSecureDocumentBuilder()
        .parse(inputSource);

XPath xpath = XPathFactory.newInstance().newXPath();
XPathExpression expression =
        xpath.compile("/library/book[@status='active']");

NodeList result = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);
```

XPath ở đây chỉ đọc cây DOM. Nó không sửa được việc parser đã đọc file ngoài hoặc gửi request mạng trước đó. Nếu cần dữ liệu động trong predicate, dùng `XPathVariableResolver` thay vì ghép input vào biểu thức; đây là biện pháp bảo vệ cú pháp XPath riêng, bổ sung cho hardening XML parser.

Với XML không tin cậy, tránh gọi overload `XPath.evaluate(expression, InputSource, returnType)` nếu không kiểm soát được parser nội bộ mà provider XPath dùng để tạo cây. Hãy parse `InputSource` bằng `DocumentBuilder` đã harden, rồi evaluate trên đối tượng `Document` như ví dụ. Cách này làm rõ parser nào đang áp dụng chính sách bảo mật.

## 14. Giới hạn tài nguyên và xử lý lỗi

Tắt external entity không loại bỏ mọi nguy cơ từ XML lớn hoặc cấu trúc lồng sâu. Ứng dụng nên:

- Đặt giới hạn kích thước request/body trước khi parse.
- Giới hạn thời gian xử lý ở tầng request/job và có cơ chế hủy phù hợp.
- Dùng secure processing và các giới hạn entity/depth do provider hỗ trợ.
- Không giữ toàn bộ DOM nếu chỉ cần đọc tuần tự; cân nhắc SAX hoặc StAX đã harden.
- Không ghi toàn bộ XML nhạy cảm hoặc nội dung entity vào log.
- Không trả stack trace, đường dẫn file hoặc chi tiết parser nội bộ cho client.
- Theo dõi lỗi parse, thời gian parse, kích thước input và mức sử dụng bộ nhớ.

Một số giới hạn số lượng entity, độ sâu phần tử hoặc kích thước token là thuộc tính riêng của JDK/provider và có thể thay đổi theo phiên bản. Xác minh tài liệu của runtime đang triển khai; không dựa vào tên property không được provider hỗ trợ.

Nếu cấu hình bảo mật không áp dụng được, dừng parse và báo lỗi vận hành rõ ràng. Không bắt exception rồi tiếp tục bằng parser mặc định.

## 15. Kiểm thử cấu hình bảo mật

Kiểm thử phải xác nhận hành vi của parser thực tế, không chỉ xác nhận code gọi setFeature. Dùng test fixture có kiểm soát:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| XML hợp lệ, không có DOCTYPE | Parse thành công |
| XML có DOCTYPE khi chính sách cấm DTD | Parse bị từ chối |
| External general entity trỏ tới sentinel file | Không đọc nội dung file; parse bị từ chối hoặc entity không được phân giải theo policy |
| External parameter entity | Không tải DTD/entity ngoài |
| URI HTTP trong entity | Không phát sinh request mạng |
| XInclude tới URI ngoài | Không lấy nội dung được include |
| Schema import tới URI không allowlist | Không truy cập URI |
| Entity expansion lớn | Bị chặn bởi policy/giới hạn xử lý |
| Feature bảo mật không được provider hỗ trợ | Khởi tạo parser thất bại theo fail-closed |

Ví dụ fixture kiểm tra DOCTYPE bị từ chối:

```java
String xmlWithDoctype =
        "<!DOCTYPE data [<!ENTITY x 'blocked'>]>" +
        "<data>&x;</data>";

try {
    SecureXml.newSecureDocumentBuilder().parse(
            new InputSource(new StringReader(xmlWithDoctype)));
    throw new AssertionError("DOCTYPE should have been rejected");
} catch (SAXException expected) {
    // Policy worked: parser rejected the document.
}
```

Test fixture external file nên trỏ tới một file sentinel vô hại do test tự tạo, không dùng file cấu hình hoặc bí mật thật. Test SSRF nên dùng server giả lập trong môi trường test và xác nhận không có request đến. Không cần gửi request tới dịch vụ thật để kiểm tra policy.

## 16. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ bật FEATURE_SECURE_PROCESSING | Provider vẫn có thể cho phép một số external access | Tắt entity/DTD, giới hạn ACCESS_EXTERNAL và kiểm thử |
| Chỉ gọi setExpandEntityReferences(false) | Không bảo đảm parser không tải external entity | Cấu hình feature external entity và resolver |
| Chỉ tắt external general entity | Parameter entity hoặc external DTD vẫn có thể được xử lý | Tắt cả general, parameter và external DTD |
| Cấu hình DOM nhưng dùng SAX/StAX khác | Parser thực tế vẫn có thể truy cập tài nguyên | Hardening từng factory/reader được sử dụng |
| Bắt lỗi feature không hỗ trợ rồi bỏ qua | Parser tiếp tục với cấu hình không rõ ràng | Fail closed hoặc chọn provider đã kiểm thử |
| Cho phép mọi URI file vì schema nằm trên đĩa | XML có thể yêu cầu đọc file khác trong quyền tiến trình | Resolver allowlist resource cụ thể |
| Tin rằng XInclude tắt external entity | Hai cơ chế có đường xử lý riêng | Tắt và kiểm thử cả hai |
| Bật schema validation mà không giới hạn import/include | Schema compiler có thể truy cập URI ngoài | SchemaFactory property và LSResourceResolver |
| Chỉ harden parser, bỏ qua XSLT | Transformer vẫn có thể tải stylesheet/document ngoài | Cấu hình TransformerFactory riêng |
| Parse XML trước rồi mới chạy XPath filter | Tài nguyên ngoài có thể đã được đọc khi parse | Bảo vệ parser trước khi tạo DOM |
| Cho phép XML không giới hạn kích thước | Có thể gây cạn CPU/bộ nhớ dù XXE đã tắt | Giới hạn input, thời gian, độ sâu và entity |
| Dùng systemId do người dùng kiểm soát | URI tương đối có thể phân giải ngoài dự kiến | Chỉ đặt base URI đáng tin cậy và dùng resolver |

## 17. Bài tập thực hành

### Bài 1 — Xác định đúng ranh giới

Ứng dụng parse XML thành DOM rồi chạy XPath. Khi nào cần cấu hình chống XXE?

**Đáp án:** trước khi parse, tại DocumentBuilderFactory/DocumentBuilder tạo DOM. XPath chạy sau đó không thể hoàn tác việc parser đã đọc external entity.

### Bài 2 — External entity

Vì sao chỉ tắt external general entities vẫn chưa đủ?

**Đáp án:** parser còn có thể xử lý external parameter entities hoặc external DTD. Cần tắt tất cả đường phân giải ngoài và áp dụng resolver/policy phù hợp.

### Bài 3 — DOCTYPE

Một API không cần DTD. Chính sách parser nên làm gì?

**Đáp án:** từ chối DOCTYPE bằng feature disallow-doctype-decl của provider đã kiểm thử; đồng thời tắt external entity/DTD và cài resolver từ chối.

### Bài 4 — ACCESS_EXTERNAL

Các hằng ACCESS_EXTERNAL_DTD và ACCESS_EXTERNAL_SCHEMA có từ phiên bản Java nào?

**Đáp án:** JAXP 1.5, có trong Java 7 trở lên. Java 5/6 cần dùng feature tương thích và resolver được kiểm soát.

### Bài 5 — Schema import

Một XSD tin cậy cần import một schema cục bộ. Có nên mở toàn bộ protocol file không?

**Đáp án:** không. Dùng LSResourceResolver ánh xạ đúng schema được allowlist; tránh cấp quyền file rộng cho mọi URI trong XML/schema.

### Bài 6 — Nhiều parser

Đã harden DocumentBuilderFactory nhưng ứng dụng còn parse bằng SAX. Cần làm gì?

**Đáp án:** cấu hình riêng SAXParserFactory/XMLReader và EntityResolver. Mỗi parser thực tế phải được kiểm soát.

### Bài 7 — Kiểm thử fail-closed

Provider không hỗ trợ feature disallow-doctype-decl. Ứng dụng nên bỏ qua lỗi và tiếp tục không?

**Đáp án:** không với dữ liệu không tin cậy. Dừng khởi tạo parser hoặc chuyển sang provider đã được kiểm thử với policy tương đương.

### Bài 8 — Java và StAX

Có thể dùng XMLInputFactory trong source baseline Java 5 không?

**Đáp án:** không. StAX thuộc Java 6 trở lên; nếu dùng trên runtime phù hợp, tắt SUPPORT_DTD và external entities trên đúng StAX provider.

## Ghi nhớ

- Rủi ro external entity xảy ra trong lúc parser phân tích XML, trước khi XPath chạy trên DOM.
- XXE có thể dẫn tới đọc file, SSRF hoặc truy cập tài nguyên ngoài; entity expansion có thể gây DoS.
- Với DOM, cấu hình DocumentBuilderFactory trước khi tạo builder: secure processing, tắt external general/parameter entities, tắt tải external DTD và XInclude.
- Nếu không cần DTD, từ chối DOCTYPE; dùng EntityResolver từ chối mọi external entity và fail closed khi feature quan trọng không được hỗ trợ.
- setExpandEntityReferences(false) không thay thế việc tắt external entity hoặc DTD.
- ACCESS_EXTERNAL_DTD/SCHEMA/STYLESHEET thuộc JAXP 1.5, có từ Java 7; Java 5/6 cần feature và resolver tương thích.
- Hardening DOM không tự bảo vệ SAX, StAX, SchemaFactory hoặc TransformerFactory; cấu hình từng parser/processor thực tế.
- Schema import/include và XSLT document/import cũng là đường truy cập tài nguyên; dùng resolver allowlist và giới hạn protocol.
- Giới hạn kích thước, độ sâu, thời gian và kiểm thử parser trên đúng JDK/provider triển khai.
- Chỉ chạy XPath sau khi nguồn XML đã được parse bằng cấu hình an toàn; dùng XPathVariableResolver cho giá trị động.
