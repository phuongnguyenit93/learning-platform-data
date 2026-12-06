# Kiểm soát external DTD, external schema và xử lý an toàn

## 1. Ranh giới bảo mật khi xử lý XML

XML parser, bộ biên dịch XSD và bộ validation có thể truy cập tài nguyên bên ngoài nếu cấu hình cho phép. Một tài liệu XML hoặc XSD không tin cậy có thể chứa tham chiếu tới file cục bộ, URL nội bộ, DTD, external entity hoặc schema import/include.

Các rủi ro thường gặp:

- XXE (XML External Entity): parser đọc external entity ngoài dự kiến.
- SSRF: parser truy cập HTTP endpoint hoặc dịch vụ nội bộ theo URI do dữ liệu điều khiển.
- Local file disclosure: nội dung file cục bộ bị đưa vào kết quả hoặc thông báo lỗi.
- Entity expansion: DTD tạo chuỗi entity mở rộng lớn, tiêu tốn CPU/bộ nhớ.
- External schema loading: tài liệu yêu cầu tải XSD từ URL hoặc vị trí do caller kiểm soát.
- XInclude hoặc cơ chế tham chiếu khác: parser mở thêm tài nguyên ngoài phạm vi dữ liệu đầu vào.

Cần bảo vệ ba giai đoạn riêng: parse XML instance, compile schema và validate instance. Bảo vệ một giai đoạn không tự động cấu hình an toàn cho các giai đoạn còn lại.

Các đoạn mã là snippet tập trung vào cấu hình đang giải thích. Khi ghép thành lớp hoàn chỉnh, thêm import phù hợp từ `javax.xml.*`, `javax.xml.parsers.*`, `javax.xml.stream.*`, `javax.xml.validation.*`, `javax.xml.transform.*`, `org.xml.sax.*`, `org.w3c.dom.*`, `org.w3c.dom.ls.*` và `java.io.*`.

## 2. External DTD, entity và external schema khác nhau thế nào?

| Thành phần | Vai trò | Rủi ro nếu không kiểm soát |
| --- | --- | --- |
| DTD | Khai báo cấu trúc và entity của XML | External subset, entity ngoài và entity expansion |
| General entity | Thay thế nội dung trong document | Đọc file/URL hoặc mở rộng dữ liệu |
| Parameter entity | Entity được dùng trong DTD | Tải thêm DTD hoặc tạo chuỗi mở rộng |
| XSD import/include | Nạp định nghĩa schema khác | Truy cập URL/file ngoài khi compile hoặc validate |
| xsi:schemaLocation | Gợi ý vị trí schema từ XML instance | Có thể khiến processor tìm schema theo dữ liệu không tin cậy |
| XInclude | Ghép tài nguyên XML khác vào tài liệu | Truy cập tài nguyên ngoài nếu được bật |

XML Schema không yêu cầu ứng dụng phải cho phép DTD. Với nhiều API hiện đại, chính sách phù hợp là từ chối DOCTYPE, chặn external entity và chỉ dùng schema đã được ứng dụng tin cậy chọn trước.

## 3. Nguyên tắc deny-by-default

Đối với XML đến từ người dùng, mặc định nên:

1. Từ chối DOCTYPE nếu nghiệp vụ không cần DTD.
2. Chặn external general entity và external parameter entity.
3. Chặn truy cập external DTD và external schema qua protocol.
4. Không tin schemaLocation do tài liệu gửi lên.
5. Chỉ cho phép schema import/include từ allow-list nội bộ.
6. Giới hạn kích thước đầu vào, thời gian xử lý và mức mở rộng entity.
7. Nếu cấu hình bảo mật bắt buộc không được provider hỗ trợ, dừng xử lý.

Không bật lại external access chỉ để làm một tài liệu lỗi vượt qua validation. Nếu hệ thống thực sự cần một DTD hoặc XSD phụ, ánh xạ nó tới tài nguyên tin cậy đã được quản lý.

## 4. FEATURE_SECURE_PROCESSING không thay thế mọi kiểm soát

JAXP có feature `XMLConstants.FEATURE_SECURE_PROCESSING` để yêu cầu implementation áp dụng các giới hạn xử lý an toàn. Feature này có từ Java 5.

Ví dụ:

~~~java
SchemaFactory schemaFactory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
schemaFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
~~~

Secure processing hữu ích để bật chế độ xử lý hạn chế theo implementation. Tuy nhiên, không nên coi nó là lệnh chặn tuyệt đối mọi external DTD/schema. Hãy cấu hình thêm external-access properties, parser features và resolver phù hợp.

Các giới hạn cụ thể như số lần mở rộng entity, kích thước entity hoặc độ sâu tài liệu có thể phụ thuộc JDK/provider. Kiểm thử trên đúng runtime triển khai, không dựa vào giả định rằng mọi provider dùng cùng ngưỡng.

## 5. ACCESS_EXTERNAL_DTD và ACCESS_EXTERNAL_SCHEMA

JAXP cung cấp hai property để giới hạn protocol được phép truy cập:

- `XMLConstants.ACCESS_EXTERNAL_DTD`: kiểm soát external DTD và external entity protocol.
- `XMLConstants.ACCESS_EXTERNAL_SCHEMA`: kiểm soát external schema, ví dụ schema import/include hoặc schema được tham chiếu từ instance.

Giá trị chuỗi rỗng `""` có nghĩa là không cho phép protocol external nào theo property đó. Có thể chỉ định protocol như `file`, `http` hoặc `https`, nhưng allow-list protocol rộng vẫn có thể mở quyền truy cập quá mức; ưu tiên resolver ánh xạ tới tài nguyên cụ thể.

Hai property này thuộc JAXP 1.5 và có trong Java 7 trở lên. Không dùng chúng trong code phải biên dịch trên Java 5/6; ở baseline cũ cần dựa vào parser feature/provider và resolver đã kiểm chứng.

## 6. Cấu hình SchemaFactory khi compile XSD

SchemaFactory có thể đọc DTD hoặc schema được XSD tham chiếu qua import/include. Cần đặt policy trước khi gọi `newSchema`:

~~~java
SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

// JAXP 1.5: Java 7+
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Schema schema = factory.newSchema(trustedXsdSource);
~~~

Nếu XSD có import/include hợp lệ, cấu hình resolver allow-list và cấp nội dung schema tin cậy qua resolver. Property external access rỗng ngăn processor tự mở tài nguyên theo protocol; tài nguyên do resolver cung cấp cần được kiểm tra theo chính sách riêng.

Không gọi `newSchema()` không tham số với XML instance không tin cậy nếu không muốn processor tự khám phá schema từ các gợi ý `xsi:schemaLocation`. Nên biên dịch schema được ứng dụng chọn trước rồi truyền Schema đó vào luồng validation.

## 7. Cấu hình Validator khi validate instance

Validator cũng có thể xử lý external DTD hoặc schema tùy Source và provider. Cấu hình policy trên từng Validator mới tạo:

~~~java
Validator validator = schema.newValidator();

validator.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);

// JAXP 1.5: Java 7+
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

validator.validate(xmlSource);
~~~

Không giả định property trên SchemaFactory tự động áp dụng cho Validator, hoặc property trên Validator tự động cấu hình parser đã được tạo trước. Mỗi object ở mỗi giai đoạn có ranh giới cấu hình riêng.

Nếu XML được parse thành DOM trước, parser tạo DOM cần được harden độc lập. Nếu Validator nhận SAXSource hoặc StAXSource, reader bên trong source cũng cần policy an toàn.

## 8. Hardening DocumentBuilderFactory cho DOM

Nếu dùng DOM, cấu hình DocumentBuilderFactory trước khi tạo DocumentBuilder và parse dữ liệu:

~~~java
DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl", true);
factory.setFeature(
        "http://xml.org/sax/features/external-general-entities", false);
factory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities", false);
factory.setFeature(
        "http://apache.org/xml/features/nonvalidating/load-external-dtd",
        false);

// JAXP 1.5: Java 7+
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

DocumentBuilder builder = factory.newDocumentBuilder();
Document document = builder.parse(untrustedInput);
~~~

Feature `disallow-doctype-decl` là feature phổ biến của Xerces, không phải mọi parser provider đều bắt buộc hỗ trợ. Nếu policy yêu cầu từ chối DOCTYPE nhưng provider không hỗ trợ feature này, không được bỏ qua lỗi cấu hình rồi tiếp tục parse.

`setXIncludeAware(false)` cũng có thể không được hỗ trợ bởi một số provider; nếu chính sách yêu cầu XInclude phải tắt, xử lý lỗi cấu hình như một lỗi khởi tạo bảo mật và không tiếp tục bằng cấu hình không xác định.

`setExpandEntityReferences(false)` không thay thế việc chặn external entity. Nó ảnh hưởng cách DOM biểu diễn entity reference; parser vẫn cần được cấu hình để không truy cập tài nguyên ngoài.

## 9. Hardening SAX XMLReader

Khi dùng SAXSource, cấu hình XMLReader trước rồi truyền reader đã harden vào Source:

~~~java
SAXParserFactory parserFactory = SAXParserFactory.newInstance();
parserFactory.setNamespaceAware(true);
parserFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);

XMLReader reader = parserFactory.newSAXParser().getXMLReader();
reader.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl", true);
reader.setFeature(
        "http://xml.org/sax/features/external-general-entities", false);
reader.setFeature(
        "http://xml.org/sax/features/external-parameter-entities", false);
reader.setFeature(
        "http://apache.org/xml/features/nonvalidating/load-external-dtd",
        false);

// JAXP 1.5: Java 7+
reader.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
reader.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

SAXSource source = new SAXSource(reader, inputSource);
Validator validator = schema.newValidator();
validator.validate(source);
~~~

Nếu XMLReader không nhận feature/property bắt buộc, việc cấu hình phải thất bại rõ ràng. Không catch rồi bỏ qua `SAXNotRecognizedException` hoặc `SAXNotSupportedException` mà vẫn xử lý XML không tin cậy.

Dùng SAXSource hữu ích khi muốn kiểm soát parser thay vì để Validator tự parse một StreamSource.

## 10. Kiểm soát StAX XMLInputFactory

Nếu dùng StAXSource, cần cấu hình XMLInputFactory trước khi tạo reader:

~~~java
XMLInputFactory inputFactory = XMLInputFactory.newFactory();
inputFactory.setProperty(XMLInputFactory.SUPPORT_DTD, Boolean.FALSE);
inputFactory.setProperty(
        "javax.xml.stream.isSupportingExternalEntities",
        Boolean.FALSE);
inputFactory.setXMLResolver(new XMLResolver() {
    public Object resolveEntity(String publicId,
                                String systemId,
                                String baseURI,
                                String namespace)
            throws XMLStreamException {
        throw new XMLStreamException("External XML resources are disabled");
    }
});

XMLStreamReader streamReader =
        inputFactory.createXMLStreamReader(untrustedInput);
StAXSource source = new StAXSource(streamReader);

Validator validator = schema.newValidator();
validator.validate(source);
~~~

StAX dùng property riêng để tắt DTD và external entity. Tên property external entities được dùng rộng rãi bởi StAX provider; phải kiểm tra provider thực tế và fail closed nếu policy yêu cầu nhưng property không được hỗ trợ.

Tắt entity replacement không đồng nghĩa chặn việc mở external resource. Cần tắt DTD/external entity và kiểm soát XMLResolver nếu có resolver được đăng ký.

## 11. XMLResolver và LSResourceResolver

Hai resolver xuất hiện ở hai lớp khác nhau:

| Resolver | API | Công việc |
| --- | --- | --- |
| `EntityResolver` / `EntityResolver2` | SAX | Giải quyết external entity/DTD |
| `XMLResolver` | StAX | Giải quyết tài nguyên XML bên ngoài |
| `LSResourceResolver` | DOM Load/Save và JAXP validation | Giải quyết XSD import/include hoặc resource schema |

Resolver không phải bộ lọc tự động an toàn. Nội dung callback cần kiểm tra namespace, publicId, systemId, baseURI và loại tài nguyên theo allow-list.

Chỉ trả tài nguyên đã được ứng dụng quản lý. Không tải URL bất kỳ chỉ vì XML hoặc XSD đưa ra một systemId hợp lệ về cú pháp.

## 12. Vì sao resolver trả null có thể không an toàn?

Với nhiều hợp đồng resolver XML, trả về `null` có nghĩa là resolver không xử lý tài nguyên và parser có thể tiếp tục cơ chế phân giải mặc định. Điều đó có thể cho phép truy cập file hoặc mạng theo systemId ban đầu.

Do đó, nếu policy là từ chối tài nguyên không được allow-list:

- Không dùng `return null` như cách biểu diễn deny.
- Trả nội dung đã được allow-list từ nguồn tin cậy.
- Với tài nguyên bị từ chối, ném lỗi phù hợp theo API resolver hoặc trả một nguồn rỗng được kiểm soát theo hợp đồng đã kiểm thử.
- Kiểm thử rằng provider không fallback ra network/file khi resolver từ chối.

Ví dụ với SAX EntityResolver, có thể ném SAXException:

~~~java
public InputSource resolveEntity(String publicId, String systemId)
        throws SAXException, IOException {
    InputStream approved = lookupApprovedDtd(systemId);
    if (approved == null) {
        throw new SAXException("External DTD is not allowed");
    }

    InputSource source = new InputSource(approved);
    source.setPublicId(publicId);
    source.setSystemId(systemId);
    return source;
}
~~~

Đây là ví dụ minh họa allow-list. Hàm `lookupApprovedDtd` phải chỉ đọc từ registry hoặc resource nội bộ đã xác định; không được mở systemId do caller gửi.

Nếu policy cấm toàn bộ DOCTYPE, hãy bật feature từ chối DOCTYPE ở parser; resolver ở trên là lớp kiểm soát bổ sung khi một định dạng đầu vào được phép dùng DTD đã allow-list. Resolver không thay thế feature từ chối DOCTYPE.

## 13. Allow-list XSD import/include

Một XSD có thể tham chiếu schema khác bằng `xs:include` hoặc `xs:import`. Nếu các schema này là dependency hợp lệ, không cần bật quyền truy cập mọi URL.

Có thể ánh xạ cặp namespace/systemId đã biết tới resource đóng gói:

~~~java
public LSInput resolveResource(
        String type,
        String namespaceURI,
        String publicId,
        String systemId,
        String baseURI) {
    if ("urn:orders:common".equals(namespaceURI)
            && "common.xsd".equals(lastPathSegment(systemId))) {
        return loadClasspathSchema("/xsd/common.xsd", publicId,
                systemId, baseURI);
    }

    throw new LSException(
            LSException.PARSE_ERR,
            "Schema resource is not allow-listed");
}
~~~

`loadClasspathSchema` là helper của ứng dụng trả LSInput có byte stream, publicId, systemId và baseURI phù hợp. Ví dụ cần thêm import từ `org.w3c.dom.ls` và xử lý lỗi tải resource.

Đăng ký cùng một resolver bất biến trên factory lúc compile và trên Validator cho lần kiểm tra:

~~~java
LSResourceResolver resolver = new AllowListSchemaResolver(schemaRegistry);
factory.setResourceResolver(resolver);
Schema schema = factory.newSchema(trustedXsdSource);

Validator validator = schema.newValidator();
validator.setResourceResolver(resolver);
~~~

Nếu resolver có trạng thái theo request hoặc tenant, tạo instance riêng cho phạm vi đó. Không chia sẻ một resolver mutable giữa các request đồng thời nếu nó không thread-safe.

Không chỉ kiểm tra suffix như `common.xsd` nếu nhiều đường dẫn có thể trùng tên. Allow-list nên dựa trên định danh tài nguyên tin cậy đã chuẩn hóa, namespace URI và mapping do ứng dụng quản lý. Không nối baseURI với systemId rồi mở URL tùy ý.

## 14. External schema location do XML instance cung cấp

XML có thể chứa:

~~~xml
<order
    xmlns="urn:orders"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="urn:orders https://example.invalid/order.xsd">
  ...
</order>
~~~

`xsi:schemaLocation` là gợi ý vị trí schema. Nếu ứng dụng để processor tự chọn schema theo gợi ý của instance, tài liệu không tin cậy có thể điều khiển tài nguyên được tải.

Cách an toàn hơn:

1. Ứng dụng chọn schema đã được tin cậy theo loại tài liệu/endpoint.
2. Compile schema đó trước.
3. Tạo Validator từ Schema đã chọn.
4. Chặn external schema access mặc định.
5. Chỉ cấp schema import/include cần thiết qua resolver allow-list.

Không lấy URL schema từ XML instance rồi tải trực tiếp mà không kiểm tra quyền, protocol, host và nội dung.

## 15. XInclude cũng là một đường truy cập tài nguyên

XInclude cho phép XML tham chiếu và ghép nội dung từ tài nguyên khác. Nếu ứng dụng không cần XInclude, tắt nó trên DocumentBuilderFactory:

~~~java
DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
factory.setXIncludeAware(false);
~~~

Không giả định chặn external DTD tự động tắt XInclude. Đây là tính năng riêng của parser và cần policy riêng.

Nếu nghiệp vụ cần XInclude, chỉ cho phép nguồn đã được kiểm soát bằng resolver và giới hạn protocol/đường dẫn. Kiểm thử với cả file URI và HTTP URI để xác nhận không có truy cập ngoài allow-list.

## 16. Entity expansion và giới hạn tài nguyên

Ngay cả khi external access bị chặn, DTD/entity expansion nội bộ vẫn có thể tiêu tốn tài nguyên nếu parser cho phép. Một tài liệu nhỏ có thể tạo ra lượng nội dung mở rộng rất lớn.

Các biện pháp:

- Từ chối DOCTYPE nếu không cần DTD.
- Bật secure processing.
- Dùng giới hạn entity expansion và kích thước entity mà JDK/provider hỗ trợ.
- Giới hạn byte đầu vào trước khi parse.
- Giới hạn thời gian xử lý và số request đồng thời.
- Giới hạn độ sâu hoặc kích thước cấu trúc nếu parser cung cấp property tương ứng.

Các tên property giới hạn xử lý có thể khác theo JDK/provider. Ghi nhận phiên bản runtime và kiểm thử giới hạn trên đúng môi trường triển khai; không coi một con số cấu hình là bảo đảm portable cho mọi parser.

## 17. SchemaFactory, Validator và parser cần cùng một policy

Bảng sau cho thấy điểm cấu hình theo từng lớp:

| Lớp | Kiểm soát chính |
| --- | --- |
| DocumentBuilderFactory | DTD, entity, XInclude, external access khi parse DOM |
| SAXParserFactory/XMLReader | DTD, external entity, external access khi parse SAX |
| XMLInputFactory | DTD và external entity khi parse StAX |
| SchemaFactory | External DTD/schema khi compile XSD |
| Validator | External DTD/schema và resolver khi validate |

Một ứng dụng có thể dùng DOMSource, StreamSource, SAXSource hoặc StAXSource. Đường đi nào cũng cần biết parser nào thực sự đọc byte/character và object nào thực hiện external resolution.

Không cấu hình một DocumentBuilderFactory rồi cho rằng Validator nhận StreamSource cũng tự động dùng factory đó. Nếu muốn kiểm soát parser cụ thể, truyền DOMSource đã parse an toàn hoặc SAXSource/StAXSource với reader đã cấu hình.

## 18. Xử lý lỗi cấu hình theo nguyên tắc fail closed

Các API bảo mật có thể báo lỗi khi provider không nhận feature/property:

- `ParserConfigurationException` khi tạo parser không hỗ trợ cấu hình yêu cầu.
- `SAXNotRecognizedException` hoặc `SAXNotSupportedException` khi XMLReader không hỗ trợ feature/property.
- `SAXException` khi parse hoặc resolver từ chối tài nguyên.
- `SAXNotSupportedException`/cấu hình tương ứng khi SchemaFactory không hỗ trợ feature/property.
- `IllegalArgumentException` hoặc exception cấu hình từ provider khi attribute/property không được nhận.

Nếu yêu cầu bảo mật là bắt buộc, không catch rồi bỏ qua. Ghi rõ provider và property thất bại, không đưa XML vào xử lý tiếp.

Có thể phân biệt lỗi môi trường/cấu hình với XML không hợp lệ để trả thông báo phù hợp, nhưng cả hai đều không được dẫn đến xử lý dữ liệu khi policy bảo mật chưa được áp dụng.

## 19. Phiên bản Java và khả năng tương thích

| API/feature | Mốc phiên bản |
| --- | --- |
| JAXP `SchemaFactory`, `Schema`, `Validator` | Java 5 |
| `XMLConstants.FEATURE_SECURE_PROCESSING` | Java 5 |
| DOM/SAX parser features phổ biến | Phụ thuộc provider; kiểm tra trên runtime |
| `XMLConstants.ACCESS_EXTERNAL_DTD` | Java 7 |
| `XMLConstants.ACCESS_EXTERNAL_SCHEMA` | Java 7 |
| `StAXSource` và StAX API trong JAXP | Java 6 |
| `DocumentBuilderFactory.setAttribute` cho JAXP external-access properties | Java 7+ |

Với baseline Java 5/6, không gọi ACCESS_EXTERNAL_* vì các hằng này chưa có. Cần dùng parser/provider có feature chặn DOCTYPE/external entity, resolver allow-list và kiểm thử fail closed.

Với Java hiện đại, vẫn nên cấu hình explicit policy thay vì phụ thuộc default của từng JDK/provider. Nâng JDK không thay thế việc xác định tài nguyên XML nào được phép truy cập.

## 20. Bộ kiểm thử bảo mật cần có

Một bộ regression test nên có các fixture riêng:

| Fixture | Kỳ vọng |
| --- | --- |
| XML hợp lệ, không DTD | Parse/validate thành công |
| XML có DOCTYPE | Bị từ chối nếu policy cấm DTD |
| External general entity trỏ file | Không đọc file |
| External entity trỏ HTTP | Không tạo request ra ngoài |
| External parameter entity | Bị chặn |
| Billion Laughs/entity expansion | Bị từ chối hoặc bị giới hạn tài nguyên |
| XSD import từ allow-list | Compile thành công |
| XSD import URL ngoài allow-list | Bị từ chối, không fallback |
| xsi:schemaLocation trỏ URL tùy ý | Không tự tải schema ngoài |
| XInclude trỏ file/HTTP | Bị tắt hoặc bị resolver policy chặn |
| XML rất sâu/rất lớn | Bị giới hạn theo resource policy |
| Provider không hỗ trợ property bắt buộc | Khởi tạo thất bại rõ ràng |

Không chỉ kiểm tra exception. Với test SSRF, dùng HTTP server giả hoặc bộ đếm request để xác minh parser không thực hiện kết nối. Với local file, dùng fixture không nhạy cảm và xác minh nội dung không xuất hiện trong kết quả/log.

## 21. Logging và phản hồi lỗi an toàn

Thông báo lỗi XML có thể chứa systemId, URL, tên file, line/column hoặc một phần dữ liệu đầu vào. Không trả stack trace hoặc đường dẫn nội bộ cho client.

Log nội bộ nên có:

- Mã loại tài liệu và mã request.
- Giai đoạn thất bại: parser, schema compile hay validation.
- Provider/JDK version khi cần chẩn đoán.
- Mã tài nguyên resolver đã allow-list hoặc bị từ chối.
- Line/column và loại lỗi, nếu không chứa dữ liệu nhạy cảm.

Không log toàn bộ XML, token, nội dung file được tham chiếu hoặc URL có query chứa credential. Redact systemId và thông tin nhạy cảm trước khi ghi log.

## 22. Quy trình triển khai an toàn

Một pipeline XML Schema validation có thể tổ chức như sau:

1. Nạp XSD từ resource tin cậy.
2. Cấu hình SchemaFactory với secure processing, external access policy và resolver allow-list.
3. Compile XSD thành Schema.
4. Khi nhận request, giới hạn kích thước đầu vào.
5. Parse bằng parser đã harden hoặc tạo Source từ reader đã harden.
6. Tạo Validator mới từ Schema.
7. Cấu hình external access, resolver và ErrorHandler cho Validator.
8. Validate XML.
9. Chuyển lỗi validation thành kết quả nghiệp vụ; lỗi cấu hình/security phải được ghi nhận riêng.
10. Đóng stream và tài nguyên theo đúng quyền sở hữu.

Schema có thể được tái sử dụng; Validator và parser có trạng thái nên tạo theo phạm vi sử dụng phù hợp. Không dùng object mutable chia sẻ giữa các request nếu API/provider không cam kết thread-safe.

## 23. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ bật FEATURE_SECURE_PROCESSING | External access có thể vẫn cần policy riêng | Đặt ACCESS_EXTERNAL_* và harden parser |
| Chỉ harden DocumentBuilderFactory nhưng validate StreamSource | Validator có thể tự parse bằng đường khác | Cấu hình Validator hoặc truyền hardened Source |
| Chỉ cấu hình SchemaFactory | XML instance vẫn có thể tham chiếu external resource | Cấu hình Validator và parser |
| Resolver trả null khi từ chối | Provider có thể fallback resolution mặc định | Ném lỗi hoặc trả nguồn deny đã kiểm thử |
| Tin xsi:schemaLocation | Client điều khiển schema được tải | Chọn Schema từ cấu hình tin cậy |
| Cho phép mọi HTTP/HTTPS schema | SSRF và tải nội dung ngoài | Chặn mặc định, allow-list resource cụ thể |
| Dùng setExpandEntityReferences(false) như biện pháp duy nhất | External entity vẫn có thể được truy cập | Tắt DOCTYPE/entity và external access |
| Không tắt XInclude | Parser có thể nạp tài nguyên ngoài qua cơ chế khác | Tắt hoặc resolver allow-list |
| Bỏ qua lỗi setFeature/setProperty | Runtime tiếp tục với policy yếu hơn dự kiến | Fail closed |
| Không giới hạn entity expansion/kích thước | DoS qua CPU hoặc memory | Processing limits và input quotas |
| Log raw XML hoặc systemId | Rò rỉ dữ liệu, file path, credential | Redact và log mã tài nguyên |
| Dùng ACCESS_EXTERNAL_* trong Java 5 | Không biên dịch | Ghi rõ Java 7+; baseline cũ dùng provider feature/resolver |

## 24. Bài tập thực hành

**Bài tập 1 — Tắt DOCTYPE.** Cấu hình DOM parser từ chối tài liệu có DOCTYPE. Kiểm tra cả XML hợp lệ không DTD và XML có external entity.

**Bài tập 2 — Chặn external DTD.** Tạo XML tham chiếu external DTD bằng file URI và HTTP URI. Xác minh parser không đọc file hoặc tạo HTTP request.

**Bài tập 3 — Bảo vệ compile XSD.** Đặt ACCESS_EXTERNAL_DTD và ACCESS_EXTERNAL_SCHEMA trên SchemaFactory ở Java 7+. Thử XSD import URL ngoài allow-list.

**Bài tập 4 — Resolver allow-list.** Tạo XSD chính import một schema nội bộ. Viết LSResourceResolver chỉ trả resource đóng gói; khi gặp systemId khác, ném lỗi thay vì trả null.

**Bài tập 5 — Bảo vệ Validator.** Tạo Validator mới và đặt external-access properties. So sánh validation từ StreamSource với SAXSource có XMLReader đã harden.

**Bài tập 6 — StAX.** Tắt SUPPORT_DTD và external entities trên XMLInputFactory. Kiểm tra hành vi của provider khi property không được hỗ trợ.

**Bài tập 7 — Entity expansion.** Dùng fixture entity expansion trong môi trường test cô lập. Xác minh parser từ chối DOCTYPE hoặc áp dụng resource limit trước khi tiêu thụ quá nhiều tài nguyên.

**Bài tập 8 — Schema location.** Gửi XML có xsi:schemaLocation trỏ tới URL giả. Xác minh ứng dụng vẫn dùng Schema đã chọn trước và không truy cập URL đó.

**Bài tập 9 — Fail closed.** Mô phỏng provider không hỗ trợ một feature bảo mật bắt buộc. Đảm bảo ứng dụng không tiếp tục parse/validate với cấu hình yếu hơn.

**Bài tập 10 — Regression SSRF.** Dùng HTTP listener cục bộ trong test và một external entity trỏ đến listener. Assertion phải xác minh listener không nhận request.

## 25. Ghi nhớ

- XML parser, SchemaFactory và Validator là ba ranh giới cần cấu hình bảo mật riêng.
- FEATURE_SECURE_PROCESSING hữu ích nhưng không thay thế external-access policy và resolver.
- ACCESS_EXTERNAL_DTD chặn protocol external DTD/entity; ACCESS_EXTERNAL_SCHEMA kiểm soát external schema. Hai property này có từ Java 7.
- Từ chối DOCTYPE nếu nghiệp vụ không cần DTD; tắt external general/parameter entities và XInclude theo policy.
- setExpandEntityReferences(false) không tự chặn parser truy cập external entity.
- Schema import/include cần allow-list resource cụ thể; resolver trả null có thể cho phép fallback mặc định.
- Không tin xsi:schemaLocation do XML instance gửi lên; chọn Schema từ cấu hình tin cậy.
- Hardening phải áp dụng đúng parser thực sự đọc dữ liệu: DOM, SAX hoặc StAX.
- Giới hạn kích thước đầu vào, entity expansion, độ sâu và thời gian xử lý để giảm rủi ro DoS.
- Nếu feature/property bắt buộc không được hỗ trợ, fail closed thay vì bỏ qua exception.
- Kiểm thử cả file access, HTTP SSRF, external DTD/schema, entity expansion, XInclude và hành vi resolver.
- Với Java 5/6, dùng provider feature và resolver đã kiểm chứng; không gọi ACCESS_EXTERNAL_* vốn chỉ có từ Java 7.

