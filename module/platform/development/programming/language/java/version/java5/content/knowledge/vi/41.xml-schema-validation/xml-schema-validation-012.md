# Thiết kế kiểm thử cho XML hợp lệ, sai cấu trúc và có tài nguyên ngoài

Kiểm thử XML Schema cần phân biệt ba lớp vấn đề: tài liệu XML có đúng cú pháp hay không, cấu trúc và giá trị có thỏa mãn XSD hay không, và quá trình đọc schema/tài liệu có truy cập tài nguyên bên ngoài theo chính sách cho phép hay không. Một test chỉ kiểm tra “validate không ném exception” thường bỏ sót nhiều lỗi quan trọng như namespace sai, thứ tự phần tử sai, kiểu dữ liệu không hợp lệ, `xs:include` bị thiếu hoặc XML cố tải DTD từ bên ngoài.

Trong Java hiện đại, JAXP cung cấp `SchemaFactory`, `Schema`, `Validator` và các API SAX để biên dịch XSD, xác thực XML và kiểm soát cách parser truy cập tài nguyên. Bộ test tốt cần có dữ liệu hợp lệ, dữ liệu sai theo từng quy tắc, tài nguyên phụ trợ được phép, tài nguyên bị từ chối, cùng kiểm tra rằng không có kết nối ngoài ngoài dự kiến.

Bài thuộc chương **Kiểm tra XML Schema** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa các nền tảng Java 5 còn thiết thực trong Java hiện đại; bài tập trung vào thiết kế test có thể lặp lại, kiểm soát namespace và tài nguyên ngoài, thu thập chẩn đoán, cũng như bảo vệ ứng dụng khi xử lý XML không tin cậy.

## 1. Ba lớp cần kiểm thử riêng

Một bộ test XML/XSD nên phân loại kết quả theo ba lớp:

| Lớp | Câu hỏi | Ví dụ lỗi |
| --- | --- | --- |
| Well-formed XML | Parser có đọc được cú pháp XML không? | Thẻ không đóng, thuộc tính trùng, ký tự không hợp lệ |
| XSD validity | Tài liệu có tuân thủ schema đã chọn không? | Thiếu phần tử bắt buộc, sai thứ tự, sai kiểu hoặc namespace |
| Resource/security policy | Parser và schema loader có chỉ truy cập tài nguyên được phép không? | Tải DTD từ URL ngoài, include schema từ vị trí không tin cậy |

XML malformed không phải là XML well-formed nhưng schema-invalid. Hai trường hợp thường đều dẫn tới `SAXException`, nhưng cần phân biệt trong test và báo cáo để biết lỗi thuộc parser hay validator.

## 2. Luồng xử lý XSD trong Java

Quy trình thường gồm:

1. Nạp XSD gốc và các schema phụ thuộc.
2. Dùng `SchemaFactory` biên dịch thành `Schema`.
3. Tạo `Validator` từ `Schema`.
4. Nạp tài liệu XML qua `Source`.
5. Gọi `Validator.validate(source)`.
6. Thu thập lỗi, warning và thông tin vị trí nếu cần.

`Schema` là đối tượng đã biên dịch có thể được tái sử dụng. `Validator` giữ trạng thái của một lần validation và không nên chia sẻ đồng thời giữa nhiều thread; tạo validator mới cho mỗi lần kiểm tra hoặc quản lý pool có reset rõ ràng.

Các API `SchemaFactory`, `Schema` và `Validator` thuộc JAXP 1.3, được đưa vào Java 5. Đây là nền tảng phù hợp với chủ đề module và vẫn được dùng trong Java hiện đại.

## 3. Ví dụ XSD nhỏ để làm bộ dữ liệu kiểm thử

Giả sử ứng dụng nhận một đơn hàng có mã, khách hàng và danh sách mặt hàng:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders"
           xmlns:ord="urn:example:orders"
           elementFormDefault="qualified">
  <xs:element name="order">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="customer" type="xs:string"/>
        <xs:element name="items">
          <xs:complexType>
            <xs:sequence>
              <xs:element name="item" minOccurs="1" maxOccurs="unbounded">
                <xs:complexType>
                  <xs:sequence>
                    <xs:element name="sku" type="xs:string"/>
                    <xs:element name="quantity" type="xs:positiveInteger"/>
                  </xs:sequence>
                </xs:complexType>
              </xs:element>
            </xs:sequence>
          </xs:complexType>
        </xs:element>
      </xs:sequence>
      <xs:attribute name="currency" type="xs:string" use="required"/>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

Schema dùng namespace `urn:example:orders`, yêu cầu thứ tự `orderId`, `customer`, `items`, ít nhất một `item`, `quantity` là số nguyên dương và thuộc tính `currency` bắt buộc.

## 4. Tài liệu XML hợp lệ

Tài liệu hợp lệ cần khai báo namespace đúng và tuân thủ thứ tự phần tử:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<order xmlns="urn:example:orders" currency="VND">
  <orderId>ORD-1001</orderId>
  <customer>Nguyen Van A</customer>
  <items>
    <item>
      <sku>SKU-01</sku>
      <quantity>2</quantity>
    </item>
  </items>
</order>
```

Đây là positive fixture cơ bản. Nên có thêm các fixture hợp lệ ở biên: nhiều mặt hàng, chuỗi rỗng nếu schema cho phép, giá trị Unicode, giá trị số lớn nhất trong miền nghiệp vụ và các thuộc tính optional.

## 5. Ví dụ biên dịch Schema bằng SchemaFactory

`SchemaFactory` tạo schema theo ngôn ngữ XSD:

```java
SchemaFactory factory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);

StreamSource xsdSource = new StreamSource(xsdInputStream);
xsdSource.setSystemId(xsdSystemId);
Schema schema = factory.newSchema(xsdSource);
```

`XMLConstants.W3C_XML_SCHEMA_NS_URI` chọn XML Schema 1.0 theo JAXP provider. Nếu ứng dụng cần tính năng của XSD 1.1, phải chọn provider có hỗ trợ rõ ràng; không giả định mọi JAXP provider mặc định đều hỗ trợ XSD 1.1.

Đặt system ID/base URI cho XSD gốc để các tham chiếu tương đối trong `xs:include` hoặc `xs:import` có cơ sở phân giải xác định. Trong test, ưu tiên base URI thuộc fixture nội bộ hoặc resolver catalog thay vì URL tùy ý.

Nên biên dịch schema một lần khi khởi tạo hoặc theo cache có khóa rõ ràng, sau đó tái sử dụng `Schema`. Khi XSD hoặc schema phụ thuộc thay đổi, cần tạo lại `Schema` để tránh dùng bản biên dịch cũ.

## 6. Validate một tài liệu XML

Từ `Schema`, tạo `Validator` và xác thực một nguồn XML:

```java
static void validate(Schema schema, String xml) throws SAXException, IOException {
    Validator validator = schema.newValidator();
    validator.validate(new StreamSource(new StringReader(xml)));
}
```

Nếu XML hợp lệ, method hoàn tất bình thường. Nếu XML không well-formed hoặc không thỏa XSD, validator thường ném `SAXException`. Trong test, không nên bắt exception rồi bỏ qua; hãy khẳng định rõ fixture nào phải thành công và fixture nào phải thất bại.

Đoạn helper này minh họa luồng cơ bản. Với XML không tin cậy hoặc có khả năng tham chiếu DTD/schema ngoài, phải áp dụng cấu hình bảo mật cho cả schema compilation và XML parsing như các mục sau.

## 7. Test positive: XML hợp lệ phải được chấp nhận

Một positive test nên kiểm tra tài liệu hợp lệ được chấp nhận:

```java
@Test
void acceptsValidOrder() throws Exception {
    String xml = """
        <order xmlns="urn:example:orders" currency="VND">
          <orderId>ORD-1001</orderId>
          <customer>Nguyen Van A</customer>
          <items>
            <item><sku>SKU-01</sku><quantity>2</quantity></item>
          </items>
        </order>
        """;

    assertDoesNotThrow(() -> validate(schema, xml));
}
```

Text block có từ Java 15. Nếu dự án dùng source level thấp hơn, dùng `String` ghép dòng hoặc fixture XML trong test resources. Nội dung test không phụ thuộc cú pháp text block.

`assertDoesNotThrow` là assertion của JUnit Jupiter (JUnit 5); với framework test khác, dùng assertion tương đương.

Positive test cần chứng minh schema cho phép dữ liệu đúng, không chỉ chứng minh validator khởi tạo được. Tạo nhiều fixture hợp lệ đại diện cho các nhánh optional và cardinality của XSD.

## 8. Test XML malformed: cú pháp không hợp lệ

Ví dụ thiếu thẻ đóng:

```xml
<order xmlns="urn:example:orders" currency="VND">
  <orderId>ORD-1001</orderId>
  <customer>Nguyen Van A</customer>
```

Đây là XML không well-formed. Parser không thể tạo cấu trúc tài liệu hoàn chỉnh, vì vậy test nên xác nhận lỗi parse. Không gắn nhãn lỗi này là “vi phạm XSD”, bởi validator chưa có một cây XML hợp lệ để kiểm tra đầy đủ các ràng buộc schema.

## 9. Test schema-invalid: thiếu phần tử bắt buộc

Tài liệu dưới đây well-formed nhưng thiếu `customer`:

```xml
<order xmlns="urn:example:orders" currency="VND">
  <orderId>ORD-1001</orderId>
  <items>
    <item><sku>SKU-01</sku><quantity>2</quantity></item>
  </items>
</order>
```

Đây là negative fixture cho cardinality/required element. Test cần xác nhận validator báo lỗi schema, và diagnostic có thể chỉ ra phần tử thiếu hoặc vị trí nội dung không thỏa sequence.

## 10. Test sai thứ tự phần tử

Với `xs:sequence`, thứ tự phần tử có ý nghĩa. Tài liệu có đủ trường nhưng đổi vị trí:

```xml
<order xmlns="urn:example:orders" currency="VND">
  <customer>Nguyen Van A</customer>
  <orderId>ORD-1001</orderId>
  <items>
    <item><sku>SKU-01</sku><quantity>2</quantity></item>
  </items>
</order>
```

Tài liệu well-formed nhưng không tuân thủ sequence. Test riêng trường hợp này để phát hiện lỗi mapping hoặc thay đổi thứ tự khi serializer tạo XML.

## 11. Test sai kiểu dữ liệu và facet

`quantity` có kiểu `xs:positiveInteger`. Các fixture cần thử:

| Giá trị | Kỳ vọng |
| --- | --- |
| `1` | Hợp lệ |
| `25` | Hợp lệ |
| `0` | Không hợp lệ |
| `-1` | Không hợp lệ |
| `two` | Không hợp lệ |
| `1.5` | Không hợp lệ |

Ngoài kiểu dữ liệu, XSD có thể áp dụng `minLength`, `maxLength`, `pattern`, `enumeration`, `minInclusive`, `maxInclusive`, `totalDigits` và `fractionDigits`. Mỗi facet quan trọng nên có test hợp lệ, test đúng biên và test vượt biên.

## 12. Test namespace và qualified element

Namespace là một phần của tên mở rộng (expanded name) của phần tử. Hai phần tử có cùng local name nhưng namespace khác nhau không phải cùng một phần tử đối với XSD.

Các fixture nên bao gồm:

- Namespace đúng `urn:example:orders`.
- Không có namespace khi schema yêu cầu target namespace.
- Namespace sai nhưng local name giống nhau.
- Namespace prefix khác nhưng URI giống nhau (phải được chấp nhận).
- Namespace mặc định và prefix tường minh cùng trỏ tới URI hợp lệ.

Không kiểm thử namespace bằng cách so sánh prefix dạng chuỗi. Prefix chỉ là bí danh; URI namespace mới quyết định danh tính phần tử/thuộc tính.

## 13. Test thuộc tính required, optional và giá trị mặc định

Schema có thể yêu cầu thuộc tính `currency`, cho phép thuộc tính optional hoặc cung cấp `default`/`fixed`. Hãy thiết kế test cho:

- Thiếu thuộc tính `use="required"`.
- Giá trị thuộc tính không đúng kiểu.
- Giá trị ngoài `enumeration`.
- Thuộc tính optional bị bỏ qua.
- Giá trị khác với `fixed`.
- Giá trị được schema quy định `default` theo đúng semantics của validator.

Lưu ý: việc validator áp dụng default/fixed vào thông tin xác thực không đồng nghĩa mọi `Source` đầu vào đều được serialize lại với thuộc tính hoặc phần tử được thêm. Nếu ứng dụng cần XML đã được augment, hãy kiểm tra API/schema processing cụ thể thay vì giả định `validate()` sửa văn bản gốc.

## 14. Test cardinality và nội dung rỗng

Các ràng buộc `minOccurs` và `maxOccurs` cần có test ngay tại biên:

| Ràng buộc | Test nên có |
| --- | --- |
| `minOccurs="0"` | Không có phần tử và có một phần tử |
| `minOccurs="1"` | Thiếu phần tử và có đúng một phần tử |
| `maxOccurs="1"` | Một phần tử và hai phần tử |
| `maxOccurs="unbounded"` | Một, nhiều và số lượng lớn trong giới hạn test |

Phân biệt phần tử không xuất hiện, phần tử xuất hiện nhưng rỗng, và phần tử chứa whitespace. Các trạng thái này có thể khác nhau theo kiểu XSD, `nillable`, `minLength` và các facet.

## 15. Schema có xs:include và xs:import

XSD có thể chia thành nhiều tệp:

- `xs:include` đưa schema cùng target namespace hoặc schema không khai báo target namespace theo quy tắc chameleon include.
- `xs:import` tham chiếu schema của namespace khác.

Test schema compilation cần có:

1. Schema gốc cùng tất cả include/import hợp lệ.
2. Thiếu tệp include.
3. Import namespace không khớp.
4. Schema phụ thuộc sai cú pháp.
5. Vòng tham chiếu hoặc chuỗi phụ thuộc ngoài dự kiến.
6. Tài nguyên phụ thuộc được resolver ánh xạ đúng.

Đừng chỉ test XML instance. Nếu schema không biên dịch được vì dependency, test cần phân loại lỗi ở giai đoạn `SchemaFactory.newSchema()` thay vì ghi nhận nhầm là XML instance invalid.

## 16. Phân biệt tài nguyên schema và tài nguyên XML instance

Có hai thời điểm truy cập tài nguyên:

| Thời điểm | Tài nguyên có thể được tham chiếu |
| --- | --- |
| Biên dịch XSD | `xs:include`, `xs:import`, `xs:redefine`, schema location trong XSD |
| Parse/validate XML | External DTD, external entity, XInclude và các hint như `xsi:schemaLocation` tùy cấu hình/provider |

Chính sách bảo mật phải áp dụng cho cả hai giai đoạn. Chặn external DTD khi parse instance không tự động chứng minh schema compiler không tải XSD từ URL ngoài.

## 17. Tắt truy cập ngoài theo mặc định

Với XML/XSD không tin cậy, hãy bật secure processing và giới hạn external access. Ví dụ cấu hình schema factory:

```java
SchemaFactory factory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

Chuỗi rỗng nghĩa là không cho phép protocol ngoài nào qua cơ chế truy cập external resource của JAXP. Nếu ứng dụng cần schema phụ thuộc, cung cấp chúng qua resolver được kiểm soát thay vì mở rộng quyền truy cập thành mọi URL hoặc mọi file.

Các property bảo mật có thể không được provider hỗ trợ giống nhau. Nếu không thể thiết lập chính sách bắt buộc, hãy fail closed hoặc chọn provider có hỗ trợ; không âm thầm bỏ qua lỗi cấu hình.

`XMLConstants.ACCESS_EXTERNAL_DTD` và `XMLConstants.ACCESS_EXTERNAL_SCHEMA` là các thuộc tính external-access của JAXP được bổ sung từ Java 7. Vì vậy, ví dụ bảo mật dùng các thuộc tính này yêu cầu runtime hiện đại; nếu hỗ trợ runtime cũ hơn, cần một parser/provider có cấu hình bảo vệ tương đương và phải kiểm thử rõ ràng.

## 18. Cấu hình parser SAX cho XML không tin cậy

Nếu cần kiểm soát rõ parser dùng để đọc instance XML, tạo `XMLReader` và truyền vào `SAXSource`:

```java
SAXParserFactory parserFactory = SAXParserFactory.newInstance();
parserFactory.setNamespaceAware(true);
parserFactory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
parserFactory.setXIncludeAware(false);

XMLReader reader = parserFactory.newSAXParser().getXMLReader();
reader.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
reader.setFeature("http://xml.org/sax/features/external-general-entities", false);
reader.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
reader.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
reader.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Validator validator = schema.newValidator();
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
validator.validate(new SAXSource(reader, new InputSource(xmlInputStream)));
```

Đây là cấu hình phòng vệ nhiều lớp: bật secure processing, từ chối DOCTYPE, tắt external general/parameter entities, tắt XInclude và giới hạn external access trên cả parser lẫn validator. Một số feature URI có thể phụ thuộc parser provider; ứng dụng phải xác nhận cấu hình được chấp nhận khi khởi động và fail closed nếu chính sách bắt buộc không thiết lập được.

Nếu nghiệp vụ cần DTD nội bộ hoặc XInclude, không bật lại một cách rộng rãi. Hãy xác định chính xác loại tài nguyên cần hỗ trợ, dùng resolver/catalog allowlist và kiểm thử hành vi trên provider thực tế.

## 19. Kiểm thử XXE và external DTD

XML có thể khai báo external entity trỏ tới file hoặc endpoint mạng. Nếu parser tự động phân giải entity, dữ liệu cục bộ hoặc dịch vụ nội bộ có thể bị đọc ngoài ý muốn.

Ví dụ payload kiểm thử:

```xml
<?xml version="1.0"?>
<!DOCTYPE order [
  <!ENTITY external SYSTEM "file:///path-that-must-not-be-read">
]>
<order xmlns="urn:example:orders" currency="VND">
  <orderId>&external;</orderId>
  <customer>Test</customer>
  <items><item><sku>A</sku><quantity>1</quantity></item></items>
</order>
```

Trong test, dùng một tài nguyên canary vô hại do test kiểm soát thay cho file nhạy cảm. Kỳ vọng là parser từ chối DOCTYPE hoặc từ chối external entity; test không được đọc nội dung canary. Với external DTD qua HTTP, dùng HTTP server cục bộ của test để đếm request và xác nhận parser không gửi request khi chính sách chặn.

Không dùng địa chỉ dịch vụ thật hoặc dữ liệu nhạy cảm để kiểm tra XXE. Mục tiêu là xác nhận không có truy cập ngoài dự kiến, không phải thử đọc tài nguyên hệ thống.

## 20. Test external schema và schemaLocation

Tài nguyên ngoài không chỉ xuất hiện trong DTD. XSD có thể tham chiếu schema khác qua `xs:include` hoặc `xs:import`; XML instance cũng có thể chứa `xsi:schemaLocation`.

Thiết kế test riêng cho:

- XSD include một schema từ URL ngoài.
- XSD import namespace có schemaLocation ngoài.
- Schema phụ thuộc được cấp qua resolver allowlist.
- Schema phụ thuộc không nằm trong allowlist.
- XML instance khai báo `xsi:schemaLocation` trỏ tới host không được phép.
- XML instance có `DOCTYPE` và external entity.

Đối với schema đã biên dịch trước và truyền trực tiếp vào `Validator`, test xác nhận validator dùng schema được cấp và không tự tải schema ngoài từ instance hint. Hành vi cụ thể cần được kiểm tra với JAXP provider đang triển khai; vẫn giữ `ACCESS_EXTERNAL_SCHEMA` bị giới hạn để bảo vệ các đường truy cập phụ.

## 21. Resolver và XML Catalog cho schema phụ thuộc hợp lệ

Có trường hợp ứng dụng cần `xs:include`/`xs:import` nhưng không muốn cho phép truy cập URL tùy ý. Khi đó dùng `LSResourceResolver` hoặc XML Catalog để ánh xạ system ID/namespace đã biết sang tài nguyên nội bộ được kiểm soát.

Resolver nên:

1. Chỉ nhận các namespace và system ID đã khai báo trong allowlist.
2. Trả về nội dung schema từ classpath, thư mục cấu hình tin cậy hoặc catalog nội bộ.
3. Từ chối tham chiếu không xác định.
4. Không fallback về tải mạng tùy ý.
5. Ghi nhận resource ID đã resolve để test có thể kiểm tra.

Gắn resolver vào bước biên dịch schema:

```java
RecordingResolver resolver = new RecordingResolver();
factory.setResourceResolver(resolver);
Schema schema = factory.newSchema(xsdSource);
```

Resolver được gọi khi schema compiler cần xử lý dependency. Nếu schema không tham chiếu tài nguyên phụ, resolver có thể không được gọi.

Lưu ý quan trọng: với `LSResourceResolver`, trả về `null` thường có nghĩa là để parser tiếp tục cơ chế phân giải mặc định. Nếu mục tiêu là deny unknown resource, không trả `null` rồi hy vọng parser tự từ chối; phải có resolver/catalog với hành vi fallback được kiểm soát và test xác nhận.

XML Catalog API chuẩn `javax.xml.catalog` có từ Java 9. Với runtime hoặc provider khác, có thể dùng resolver tương thích nhưng vẫn phải duy trì cùng nguyên tắc allowlist và từ chối fallback ngoài dự kiến.

## 22. Kiểm tra resolver bằng test

Một resolver test có thể ghi lại mọi yêu cầu tài nguyên để xác nhận đúng schema phụ thuộc được dùng:

```java
final class RecordingResolver implements LSResourceResolver {
    private final List<String> requested = new ArrayList<>();

    @Override
    public LSInput resolveResource(
            String type,
            String namespaceURI,
            String publicId,
            String systemId,
            String baseURI) {
        requested.add(namespaceURI + "|" + systemId);
        return resolveFromAllowlist(namespaceURI, systemId);
    }

    List<String> requestedResources() {
        return new ArrayList<>(requested);
    }
}
```

`resolveFromAllowlist()` ở đây đại diện cho hàm nội bộ trả về `LSInput` từ schema đã đóng gói. Trong test, assert rằng resource được yêu cầu nằm trong danh sách mong đợi và resource không được phép làm schema compilation thất bại. Đừng triển khai resolver production bằng cách mở URL tùy ý từ `systemId`.

## 23. Thu thập lỗi và vị trí dòng/cột

Thông báo lỗi mặc định có thể khác giữa provider, phiên bản hoặc locale. Nếu test cần phân loại lỗi rõ ràng, gắn `ErrorHandler` để thu thập `SAXParseException`:

```java
List<SAXParseException> errors = new ArrayList<>();
validator.setErrorHandler(new ErrorHandler() {
    @Override
    public void warning(SAXParseException e) {
        // Ghi warning nếu bài toán cần theo dõi.
    }

    @Override
    public void error(SAXParseException e) {
        errors.add(e);
    }

    @Override
    public void fatalError(SAXParseException e) throws SAXException {
        throw e;
    }
});

validator.validate(source);
assertFalse(errors.isEmpty());
```

`SAXParseException` cung cấp line number, column number, public ID và system ID. Dùng các trường này để tạo diagnostic có cấu trúc. Tránh assert toàn bộ câu chữ thông báo lỗi vì nội dung thường phụ thuộc provider và ngôn ngữ.

Nếu `ErrorHandler.error()` không ném exception, validator có thể tiếp tục thu thập nhiều lỗi. Với fatal error, thường nên ném lại để dừng parse vì tài liệu không còn xử lý tiếp an toàn.

## 24. Tách lỗi biên dịch schema khỏi lỗi validate instance

Schema compilation và instance validation là hai giai đoạn độc lập:

| Giai đoạn | Đầu vào | Kỳ vọng lỗi |
| --- | --- | --- |
| `SchemaFactory.newSchema()` | XSD malformed hoặc dependency không resolve | Lỗi schema compilation |
| `Validator.validate()` | XML malformed | Lỗi XML parsing |
| `Validator.validate()` | XML well-formed nhưng sai XSD | Lỗi schema validation |
| Resolver | system ID ngoài allowlist | Từ chối resource resolution |

Tổ chức test theo giai đoạn giúp lỗi không bị quy về một exception chung. Ví dụ XSD thiếu include phải fail khi tạo `Schema`, trước khi có bất kỳ XML instance nào được kiểm tra.

## 25. Ma trận test đề xuất

Một test suite có thể dùng ma trận sau làm checklist:

| Nhóm | Fixture | Kỳ vọng |
| --- | --- | --- |
| Positive | XML đúng cấu trúc, namespace và kiểu | Chấp nhận |
| Positive boundary | Cardinality/facet ở biên hợp lệ | Chấp nhận |
| Malformed | Thiếu thẻ đóng, XML syntax lỗi | Parse failure |
| Required | Thiếu element/attribute bắt buộc | Validation failure |
| Sequence | Phần tử sai thứ tự | Validation failure |
| Type | Số âm, chữ trong positiveInteger | Validation failure |
| Namespace | URI sai hoặc thiếu namespace | Validation failure |
| Cardinality | Quá ít/quá nhiều phần tử | Validation failure |
| Facet | Pattern, enumeration, length hoặc range sai | Validation failure |
| Schema dependency | Include/import hợp lệ từ catalog | Compile thành công |
| Schema dependency | Include/import không được phép | Compile failure, không fetch ngoài |
| XXE/DTD | DOCTYPE hoặc external entity | Bị từ chối theo policy |
| External hint | `xsi:schemaLocation` ngoài allowlist | Không truy cập ngoài |
| Resolver | Resource hợp lệ và resource không hợp lệ | Resolve đúng / deny |
| Diagnostics | XML invalid có line/column | Diagnostic có vị trí |

Không nhất thiết mọi ứng dụng cần tất cả hàng trong bảng. Chọn test theo XSD, loại XML đầu vào, chính sách tài nguyên và rủi ro thực tế của ứng dụng.

## 26. Test tính ổn định và không phụ thuộc mạng

Test schema không nên phụ thuộc Internet công cộng. Nếu XSD hoặc fixture tham chiếu URL công khai, test có thể thất bại do DNS, proxy, firewall hoặc nội dung từ xa thay đổi.

Để test lặp lại:

- Đóng gói XSD và dependency được phép trong test resources.
- Dùng catalog hoặc resolver ánh xạ định danh logic sang fixture cố định.
- Dùng server loopback do test quản lý để quan sát request bị chặn.
- Đặt timeout cho test có thành phần mạng cục bộ.
- Ghi nhận rõ tài nguyên nào được phép truy cập.
- Chạy test trong môi trường không có quyền truy cập mạng ngoài khi phù hợp.

Một test pass khi mất Internet là bằng chứng hữu ích rằng schema compilation và validation không vô tình phụ thuộc dịch vụ ngoài.

## 27. Tái sử dụng Schema và an toàn đa luồng

`Schema` là đối tượng đã biên dịch và được thiết kế để dùng lại. `Validator` không thread-safe và không reentrant; không chia sẻ cùng một validator cho nhiều request đồng thời.

```java
final class OrderXmlValidator {
    private final Schema schema;

    OrderXmlValidator(Schema schema) {
        this.schema = schema;
    }

    void validate(String xml) throws SAXException, IOException {
        Validator validator = schema.newValidator();
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        validator.validate(new StreamSource(new StringReader(xml)));
    }
}
```

Mỗi lời gọi tạo validator riêng, vì vậy các request không ghi đè error handler hoặc resolver state của nhau. Nếu dùng resolver tùy chỉnh, gắn resolver tương ứng lên factory khi biên dịch schema; nếu resolver có state theo request, thiết kế riêng phạm vi và tính thread-safe của nó.

## 28. Kiểm thử cấu hình bảo mật phải fail closed

Không nên viết helper cấu hình bảo mật theo kiểu bắt exception rồi bỏ qua:

```java
try {
    factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
} catch (SAXNotRecognizedException | SAXNotSupportedException ignored) {
    // Không làm như vậy.
}
```

Nếu property bắt buộc không được nhận diện hoặc không hỗ trợ, test cần thất bại và ứng dụng không nên tiếp tục xử lý XML không tin cậy như thể đã an toàn. Ghi rõ provider, property/feature và lý do cấu hình không thành công để điều tra.

Các feature vendor-specific cũng cần được kiểm thử với provider thực tế. Không giả định URI feature của một parser được mọi parser khác hỗ trợ.

## 29. Kiểm thử thay đổi XSD và regression

Khi XSD thay đổi, không chỉ chạy lại một positive fixture. Một thay đổi nhỏ về `minOccurs`, namespace, type hoặc facet có thể vô tình làm dữ liệu cũ bị từ chối hoặc dữ liệu không hợp lệ được chấp nhận.

Một regression suite nên giữ:

- Positive fixtures đại diện cho dữ liệu production đã được ẩn danh.
- Negative fixtures cho từng ràng buộc quan trọng.
- Fixture biên cho min/max, length, range và enumeration.
- Fixture có namespace prefix khác nhưng URI đúng.
- Fixture cho include/import và catalog.
- Fixture tấn công DTD/entity/schema location.
- Snapshot hoặc assertion có cấu trúc cho diagnostic quan trọng.

Khi schema version thay đổi, ghi rõ test nào thay đổi kỳ vọng và lý do nghiệp vụ. Không cập nhật fixture chỉ để làm test pass nếu chưa xác nhận hợp đồng XML mới.

## 30. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gộp malformed XML và schema-invalid | Khó xác định tầng gây lỗi | Tách test parse và validation |
| Chỉ test một XML hợp lệ | Bỏ sót sequence, namespace, facet và cardinality | Dùng positive/negative matrix |
| So sánh prefix thay vì namespace URI | Từ chối XML hợp lệ có prefix khác | So sánh expanded name |
| Chỉ khóa external access ở Validator | SchemaFactory vẫn có thể tải dependency ngoài | Khóa cả schema compilation và instance parsing |
| Resolver trả null cho tài nguyên lạ | Parser có thể fallback sang truy cập mặc định | Từ chối unknown resource và kiểm thử |
| Bắt exception cấu hình bảo mật rồi bỏ qua | Ứng dụng chạy với chính sách yếu hơn dự kiến | Fail closed |
| Dùng URL công cộng trong test | Test phụ thuộc mạng và nội dung từ xa | Dùng fixture/catalog/server loopback |
| Assert nguyên văn thông báo lỗi | Test mong manh theo provider/locale | Assert loại lỗi và vị trí có cấu trúc |
| Chia sẻ Validator giữa nhiều thread | Race condition và kết quả không xác định | Tạo Validator mới cho mỗi lần validate |
| Giả định validate() sửa XML đầu vào | Ứng dụng đọc dữ liệu không được augment như kỳ vọng | Kiểm tra semantics của Source/Result/API |

## 31. Bài thực hành

### Bài 1: Phân loại lỗi

Một XML thiếu thẻ đóng. Đây là lỗi well-formedness hay lỗi XSD?

**Đáp án:** Lỗi cú pháp XML. Parser không thể tạo tài liệu well-formed để kiểm tra schema đầy đủ.

### Bài 2: Thiếu phần tử bắt buộc

XML có cú pháp đúng nhưng thiếu `customer` theo `xs:sequence`.

**Đáp án:** XML well-formed nhưng schema-invalid.

### Bài 3: Namespace prefix

Hai tài liệu dùng prefix `ord` và `o`, nhưng cả hai đều ánh xạ tới cùng URI `urn:example:orders`.

**Đáp án:** Cả hai dùng cùng namespace; prefix khác nhau không làm thay đổi danh tính phần tử.

### Bài 4: External schema

XSD import schema qua URL không nằm trong allowlist.

**Đáp án:** Schema compilation phải từ chối resource; test xác nhận resolver không fallback ra mạng.

### Bài 5: Validator đa luồng

Một singleton lưu `Validator` rồi dùng chung cho nhiều request.

**Đáp án:** Không an toàn vì Validator không thread-safe. Giữ Schema dùng chung và tạo Validator mới cho mỗi lần kiểm tra.

### Bài 6: Test bảo mật

Property `ACCESS_EXTERNAL_DTD` không được parser provider hỗ trợ.

**Đáp án:** Nếu property đó thuộc chính sách bắt buộc, khởi tạo/test phải thất bại hoặc chuyển sang provider đáp ứng yêu cầu; không bỏ qua exception.

## 32. Quy tắc áp dụng trong Java hiện đại

1. Tách kiểm thử XML well-formed, XSD validity và resource/security policy.
2. Biên dịch schema riêng, validate instance riêng và phân loại lỗi theo giai đoạn.
3. Dùng positive fixtures, negative fixtures và test đúng biên cho từng ràng buộc XSD.
4. Kiểm tra namespace theo URI, không theo prefix.
5. Test `xs:include`, `xs:import`, external DTD, entity và `xsi:schemaLocation` theo chính sách tài nguyên.
6. Bật secure processing và giới hạn `ACCESS_EXTERNAL_DTD`/`ACCESS_EXTERNAL_SCHEMA` ở các thành phần liên quan.
7. Dùng resolver hoặc XML Catalog allowlist cho schema phụ thuộc cần thiết; từ chối tài nguyên không xác định.
8. Không để resolver fallback mặc định ra mạng ngoài khi resource không được phép.
9. Kiểm tra line/column và loại lỗi thay vì phụ thuộc toàn bộ thông báo provider.
10. Dùng Schema tái sử dụng, tạo Validator mới cho từng lần kiểm tra.
11. Làm cho test độc lập mạng và xác nhận không có request ngoài dự kiến.
12. Khi thay đổi XSD, chạy regression suite và xác nhận thay đổi hợp đồng dữ liệu.

Thiết kế test XML Schema tốt cần chứng minh cả dữ liệu đúng được chấp nhận, dữ liệu sai bị từ chối và quá trình xử lý chỉ truy cập tài nguyên được phép. Kết hợp test theo từng ràng buộc XSD, cấu hình JAXP an toàn, resolver có allowlist và fixture độc lập mạng giúp ứng dụng Java kiểm soát được tính hợp lệ cũng như rủi ro khi nhận XML từ hệ thống khác.

## Tài liệu API tham khảo

- [SchemaFactory — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/SchemaFactory.html)
- [Validator — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/Validator.html)
- [XMLConstants — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/XMLConstants.html)
- [LSResourceResolver — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/org/w3c/dom/ls/LSResourceResolver.html)
- [XML Catalog API — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/catalog/package-summary.html)
