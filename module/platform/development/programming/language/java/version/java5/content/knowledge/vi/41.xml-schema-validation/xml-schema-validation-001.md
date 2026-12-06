# Vai trò của schema trong kiểm tra tính hợp lệ XML

## 1. XML well-formed và XML valid

Một tài liệu XML *well-formed* khi tuân thủ cú pháp XML: có đúng một root element, thẻ mở và đóng khớp nhau, attribute được đặt trong dấu nháy và cấu trúc lồng nhau hợp lệ. Một tài liệu well-formed vẫn có thể chứa dữ liệu sai so với hợp đồng mà ứng dụng mong đợi.

XML Schema (XSD) mô tả cấu trúc và kiểu dữ liệu mà một nhóm tài liệu XML được phép sử dụng. Khi kiểm tra tài liệu với schema, ứng dụng có thể phát hiện element thiếu, element thừa, thứ tự sai, attribute bắt buộc bị thiếu, giá trị không đúng kiểu hoặc nằm ngoài miền cho phép.

Trong Java, API chuẩn JAXP cung cấp package `javax.xml.validation` từ Java 5. Ba lớp cốt lõi là:

- `SchemaFactory`: tạo schema từ một hoặc nhiều nguồn schema.
- `Schema`: biểu diễn schema đã được biên dịch, có thể tái sử dụng.
- `Validator`: kiểm tra một tài liệu XML theo schema.

Các API này vẫn được dùng trong JDK hiện đại. Bài học tập trung vào XSD, cách tích hợp validation vào ứng dụng Java, chẩn đoán lỗi và cấu hình an toàn khi xử lý XML không tin cậy.

Sau bài học, bạn có thể:

1. Phân biệt well-formedness với schema validity.
2. Hiểu vai trò của XSD trong hợp đồng dữ liệu XML.
3. Tạo SchemaFactory, biên dịch Schema và chạy Validator.
4. Mô tả element, attribute, namespace, type và các facet cơ bản.
5. Kiểm tra XML từ file, stream hoặc DOM.
6. Đọc lỗi validation theo vị trí và nguyên nhân.
7. Tái sử dụng Schema an toàn trong ứng dụng đa luồng.
8. Giới hạn truy cập external DTD/schema và kiểm soát schema import/include.
9. Kết hợp schema validation với kiểm tra nghiệp vụ ở tầng ứng dụng.

## 2. Vai trò của XML Schema trong hợp đồng dữ liệu

XSD định nghĩa một tập quy tắc mà tài liệu XML phải tuân theo. Schema có thể quy định:

- Tên root element và namespace của tài liệu.
- Các element con được phép và thứ tự xuất hiện.
- Số lần một element có thể xuất hiện.
- Attribute bắt buộc, tùy chọn hoặc có giá trị cố định.
- Kiểu dữ liệu như chuỗi, số nguyên, số thập phân, ngày và boolean.
- Giới hạn giá trị, độ dài, pattern hoặc tập giá trị được phép.
- Quan hệ khóa và tham chiếu giữa các element.

Ví dụ, một hệ thống nhận thông điệp đơn hàng có thể yêu cầu mã đơn hàng là chuỗi không rỗng, số lượng sản phẩm là số nguyên dương và giá trị tiền là số thập phân không âm. XSD giúp kiểm tra những điều kiện có thể diễn đạt ở mức cấu trúc và kiểu dữ liệu trước khi logic nghiệp vụ xử lý thông điệp.

Schema cũng là một phần của contract giữa các hệ thống. Bên gửi có thể dùng schema để tạo dữ liệu; bên nhận dùng cùng phiên bản schema để kiểm tra đầu vào. Khi contract thay đổi, cần quản lý version schema và khả năng tương thích giữa producer/consumer.

XSD không thay thế mọi kiểm tra nghiệp vụ. Ví dụ, schema có thể kiểm tra ngày đúng kiểu và một trường bắt buộc có mặt, nhưng không nhất thiết xác định khách hàng có quyền đặt hàng hay sản phẩm còn tồn kho trong database.

## 3. Well-formedness, validity và business validation

Ba lớp kiểm tra nên được phân biệt:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| XML well-formedness | Tài liệu có đúng cú pháp XML không? | Thẻ đóng khớp, attribute có dấu nháy |
| Schema validation | Tài liệu có tuân thủ cấu trúc và kiểu được XSD quy định không? | quantity là số nguyên dương |
| Business validation | Dữ liệu có hợp lệ theo trạng thái và quy tắc nghiệp vụ hiện tại không? | Tài khoản còn hoạt động, tồn kho đủ |

Parser XML phát hiện lỗi cú pháp khi đọc tài liệu. Validator đối chiếu cây hoặc stream XML với XSD. Ứng dụng tiếp tục kiểm tra các quy tắc nghiệp vụ mà XSD không thể biểu đạt hoặc không nên chịu trách nhiệm.

Không coi việc validation thành công là bằng chứng dữ liệu an toàn tuyệt đối. Một tài liệu hợp lệ theo XSD vẫn có thể chứa nội dung độc hại ở trường văn bản, URL hoặc dữ liệu sẽ được chuyển tới hệ thống khác. Mỗi lớp tiêu thụ dữ liệu vẫn cần kiểm tra theo ngữ cảnh của nó.

## 4. XSD cơ bản: element, type và occurrence

XSD thường dùng namespace chuẩn `http://www.w3.org/2001/XMLSchema` với prefix quy ước `xs`:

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
                <xs:element name="quantity" type="xs:positiveInteger"/>
                <xs:element name="total" type="xs:decimal"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Một số thành phần quan trọng:

- `xs:schema` là root của tài liệu schema.
- `targetNamespace` xác định namespace của các thành phần toàn cục được khai báo trong schema.
- `xs:element` khai báo element.
- `xs:complexType` mô tả element có cấu trúc con hoặc attribute.
- `xs:sequence` yêu cầu các element con xuất hiện theo thứ tự khai báo.
- `type` tham chiếu kiểu dữ liệu có sẵn hoặc kiểu do schema định nghĩa.
- `minOccurs` và `maxOccurs` kiểm soát số lần element xuất hiện.

Nếu không khai báo, `minOccurs` và `maxOccurs` mặc định là 1. Để cho phép một element tùy chọn, dùng `minOccurs="0"`. Để cho phép nhiều phần tử, có thể đặt `maxOccurs="unbounded"`.

### 4.1. Simple type và complex type

Simple type mô tả giá trị không có element con, ví dụ chuỗi, số, ngày hoặc kiểu được giới hạn từ kiểu cơ sở. Complex type mô tả element có cấu trúc con, attribute hoặc nội dung hỗn hợp.

```xml
<xs:element name="quantity" type="xs:positiveInteger"/>

<xs:element name="customer">
    <xs:complexType>
        <xs:sequence>
            <xs:element name="name" type="xs:string"/>
            <xs:element name="email" type="xs:string"/>
        </xs:sequence>
        <xs:attribute name="id" type="xs:string" use="required"/>
    </xs:complexType>
</xs:element>
```

Chọn kiểu theo ý nghĩa dữ liệu. Dùng kiểu số cho số lượng, decimal cho giá trị thập phân và kiểu ngày giờ tương ứng thay vì lưu mọi thứ dưới dạng chuỗi rồi tự parse ở nhiều nơi.

## 5. Namespace trong schema và XML instance

Khi schema có `targetNamespace`, tài liệu XML instance phải dùng đúng namespace cho element theo quy tắc schema.

Ví dụ schema ở phần trước khai báo namespace `urn:example:orders` và `elementFormDefault="qualified"`. XML instance tương ứng có thể là:

```xml
<order xmlns="urn:example:orders">
    <orderId>ORD-1001</orderId>
    <quantity>2</quantity>
    <total>149.50</total>
</order>
```

Nếu root hoặc element con thuộc namespace khác, validator có thể báo không tìm thấy declaration hoặc element không hợp lệ.

`elementFormDefault="qualified"` quy định local element declaration mặc định yêu cầu element instance có namespace mục tiêu. Giá trị mặc định của thuộc tính này là `unqualified`, nên cần hiểu rõ schema đang sử dụng cấu hình nào.

Attribute không prefix mặc định không thuộc namespace mặc định của XML. `attributeFormDefault` điều khiển quy tắc qualification cho local attribute declaration. Đừng suy luận namespace của attribute từ namespace của element cha.

Khi schema và XML được phát triển độc lập, hãy thống nhất target namespace, element form và attribute form trong contract. Namespace URI phải khớp chính xác; prefix có thể khác nhau.

## 6. Facet: giới hạn giá trị và hình dạng dữ liệu

XSD cho phép giới hạn simple type bằng facet. Các facet phổ biến:

| Facet | Vai trò | Ví dụ |
| --- | --- | --- |
| `minInclusive` / `maxInclusive` | Giới hạn bao gồm hai đầu | Tuổi từ 0 đến 150 |
| `minExclusive` / `maxExclusive` | Giới hạn không bao gồm đầu mút | Giá lớn hơn 0 |
| `minLength` / `maxLength` | Giới hạn độ dài | Mã dài 1–40 ký tự |
| `length` | Độ dài chính xác | Mã có độ dài cố định |
| `pattern` | Ràng buộc theo pattern | Mã theo grammar định trước |
| `enumeration` | Tập giá trị được phép | DRAFT, PAID, CANCELLED |
| `totalDigits` | Số chữ số tối đa | Số decimal có giới hạn chữ số |
| `fractionDigits` | Số chữ số phần lẻ tối đa | Tiền có tối đa hai chữ số lẻ |

Ví dụ kiểu mã đơn hàng:

```xml
<xs:simpleType name="OrderCode">
    <xs:restriction base="xs:string">
        <xs:minLength value="1"/>
        <xs:maxLength value="40"/>
        <xs:pattern value="[A-Z0-9-]+"/>
    </xs:restriction>
</xs:simpleType>
```

Ví dụ kiểu trạng thái:

```xml
<xs:simpleType name="OrderStatus">
    <xs:restriction base="xs:string">
        <xs:enumeration value="DRAFT"/>
        <xs:enumeration value="PAID"/>
        <xs:enumeration value="CANCELLED"/>
    </xs:restriction>
</xs:simpleType>
```

Pattern trong XSD có quy tắc riêng của XML Schema regex; không giả định nó giống hoàn toàn Java Pattern. Cần kiểm tra biểu thức trên schema processor mục tiêu.

## 7. Ràng buộc quan hệ: unique, key và keyref

Ngoài kiểu và cấu trúc, XSD hỗ trợ ràng buộc giữa các giá trị trong phạm vi được khai báo:

- `xs:unique` yêu cầu giá trị của tập field được chọn là duy nhất nếu có mặt.
- `xs:key` yêu cầu giá trị tồn tại và duy nhất.
- `xs:keyref` yêu cầu giá trị tham chiếu khớp một key hoặc unique constraint đã khai báo.

Ví dụ schema có danh sách sản phẩm:

```xml
<xs:element name="catalog">
    <xs:complexType>
        <xs:sequence>
            <xs:element name="product" maxOccurs="unbounded">
                <xs:complexType>
                    <xs:attribute name="id" type="xs:ID" use="required"/>
                </xs:complexType>
            </xs:element>
        </xs:sequence>
    </xs:complexType>
    <xs:key name="productKey">
        <xs:selector xpath="product"/>
        <xs:field xpath="@id"/>
    </xs:key>
</xs:element>
```

Các ràng buộc này hữu ích cho tính nhất quán nội bộ của một tài liệu XML. Chúng không thay thế foreign key hoặc transaction trong database, cũng không kiểm tra trạng thái của dữ liệu ngoài tài liệu đang validation.

## 8. JAXP validation API trong Java

API chuẩn nằm trong package `javax.xml.validation`:

| Lớp | Trách nhiệm |
| --- | --- |
| `SchemaFactory` | Tạo Schema từ XSD hoặc tập nguồn schema |
| `Schema` | Schema đã biên dịch, có thể tạo nhiều Validator |
| `Validator` | Thực hiện validation cho một Source |

Để tạo factory cho W3C XML Schema:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
```

URI `XMLConstants.W3C_XML_SCHEMA_NS_URI` xác định ngôn ngữ W3C XML Schema. Không truyền namespace của ứng dụng vào vị trí này; đây là URI định danh ngôn ngữ schema.

`SchemaFactory.newInstance(...)` sử dụng cơ chế provider của JAXP. Nếu triển khai cần processor cụ thể, có thể cấu hình provider theo cơ chế được JAXP hỗ trợ, nhưng cần kiểm soát dependency và phiên bản thay vì dựa vào provider ngẫu nhiên trên classpath.

## 9. Biên dịch XSD thành Schema

Ví dụ biên dịch một file XSD:

```java
import java.io.File;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

File xsdFile = new File("schemas/order.xsd");

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

StreamSource xsdSource =
        new StreamSource(xsdFile);

xsdSource.setSystemId(xsdFile.toURI().toString());

Schema schema = factory.newSchema(xsdSource);
```

`newSchema(Source)` đọc và biên dịch schema. Sau khi biên dịch thành công, ứng dụng có thể tạo Validator từ Schema để kiểm tra nhiều tài liệu.

Đặt system ID cho schema source là quan trọng khi XSD dùng relative URI trong `xs:include` hoặc `xs:import`. Base URI cho phép processor xác định vị trí tương đối. Trong production, chỉ dùng nguồn schema tin cậy và kiểm soát các dependency được tham chiếu.

Không biên dịch lại cùng một schema cho từng request nếu schema không thay đổi. Có thể biên dịch lúc khởi động, kiểm tra cấu hình thành công rồi tái sử dụng Schema.

## 10. Thực hiện validation với Validator

Sau khi có Schema, tạo Validator và đưa XML vào:

```java
import java.io.File;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Validator;

File xmlFile = new File("messages/order.xml");

Validator validator = schema.newValidator();
validator.validate(new StreamSource(xmlFile));
```

Nếu validation hoàn tất mà không ném exception, tài liệu đã vượt qua các ràng buộc XSD được áp dụng. Nếu XML sai cú pháp, có lỗi đọc I/O hoặc không tuân thủ schema, validation sẽ thất bại qua exception phù hợp.

Một ví dụ dùng stream và đóng tài nguyên tương thích với cú pháp Java trước try-with-resources:

```java
import java.io.FileInputStream;
import java.io.InputStream;
import java.io.IOException;
import javax.xml.transform.stream.StreamSource;

InputStream xmlInput = new FileInputStream(xmlFile);
try {
    StreamSource xmlSource = new StreamSource(xmlInput);
    xmlSource.setSystemId(xmlFile.toURI().toString());

    Validator validator = schema.newValidator();
    validator.validate(xmlSource);
} finally {
    try {
        xmlInput.close();
    } catch (IOException closeError) {
        // Ghi nhận lỗi đóng stream theo logging policy của ứng dụng.
    }
}
```

Trong code production hiện đại, có thể dùng try-with-resources để quản lý stream rõ ràng. Ví dụ trên giữ cú pháp gần với baseline Java 5 để làm nổi bật vòng đời tài nguyên.

## 11. Những loại Source thường dùng

`Validator.validate(Source)` làm việc với abstraction `Source`. Một số loại thường gặp:

| Source | Trường hợp dùng |
| --- | --- |
| `StreamSource` | Đọc XML từ InputStream, Reader hoặc system ID |
| `SAXSource` | Dùng SAX InputSource/XMLReader đã cấu hình |
| `DOMSource` | Validation một DOM tree đã được parse |
| `StAXSource` | Kết hợp luồng StAX trong JAXP hiện đại |

Ví dụ dùng DOM:

```java
import javax.xml.transform.dom.DOMSource;

DOMSource source = new DOMSource(document);
Validator validator = schema.newValidator();
validator.validate(source);
```

Nếu XML đã được parse thành DOM trước đó, parser phải được cấu hình an toàn ngay từ bước parse. Validator không thể sửa lại việc một parser trước đó đã tải external entity hoặc truy cập tài nguyên không được phép.

Với dữ liệu lớn, stream-based validation có thể tránh phải giữ toàn bộ DOM trong bộ nhớ. Chọn Source theo kích thước tài liệu, yêu cầu truy cập ngẫu nhiên và kiến trúc xử lý.

## 12. Chẩn đoán lỗi bằng SAXParseException và ErrorHandler

Khi validation thất bại, exception thường chứa thông tin vị trí trong tài liệu. `SAXParseException` cung cấp:

- `getLineNumber()`: số dòng.
- `getColumnNumber()`: số cột.
- `getPublicId()` và `getSystemId()`: định danh nguồn nếu có.
- `getMessage()`: mô tả lỗi từ parser/validator.

Có thể bắt lỗi để trả thông báo hữu ích:

```java
import org.xml.sax.SAXParseException;
import org.xml.sax.SAXException;

try {
    validator.validate(xmlSource);
} catch (SAXParseException ex) {
    System.err.println(
            "Invalid XML at line " + ex.getLineNumber()
            + ", column " + ex.getColumnNumber()
            + ": " + ex.getMessage());
    throw ex;
} catch (SAXException ex) {
    System.err.println("XML validation failed: " + ex.getMessage());
    throw ex;
}
```

Đối với pipeline cần thu thập lỗi có cấu trúc, cấu hình `ErrorHandler`. Ví dụ sau dừng ngay khi có lỗi hoặc fatal error:

```java
import org.xml.sax.ErrorHandler;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;

validator.setErrorHandler(new ErrorHandler() {
    public void warning(SAXParseException exception)
            throws SAXException {
        // Có thể ghi warning theo chính sách của ứng dụng.
    }

    public void error(SAXParseException exception)
            throws SAXException {
        throw exception;
    }

    public void fatalError(SAXParseException exception)
            throws SAXException {
        throw exception;
    }
});
```

Nếu muốn thu thập nhiều lỗi trong một lần validation, ErrorHandler có thể ghi nhận lỗi rồi tiếp tục khi processor cho phép. Cần thiết kế rõ warning có làm validation thất bại hay chỉ được ghi log. Không đưa toàn bộ XML hoặc giá trị nhạy cảm vào log lỗi.

## 13. Tái sử dụng Schema và quản lý thread

`Schema` là đối tượng đã biên dịch, bất biến và thread-safe theo hợp đồng JAXP. Ứng dụng có thể tạo một Schema dùng chung cho nhiều request.

`Validator` là đối tượng mutable và không thread-safe, không dùng lại đồng thời cho nhiều request. Tạo Validator mới cho mỗi lần validation hoặc mỗi tác vụ độc lập:

```java
Schema schema = loadOrderSchemaOnce();

Validator validator = schema.newValidator();
validator.validate(source);
```

`SchemaFactory` cũng không được thiết kế để chia sẻ tùy tiện giữa các thread trong lúc cấu hình hoặc biên dịch. Thường tạo factory trong giai đoạn khởi tạo, compile schema rồi giữ Schema đã tạo.

Tách rõ vòng đời:

| Đối tượng | Chiến lược |
| --- | --- |
| SchemaFactory | Dùng trong giai đoạn khởi tạo/compile |
| Schema | Tái sử dụng, có thể chia sẻ giữa thread |
| Validator | Tạo riêng cho mỗi lần validation; không chia sẻ đồng thời |
| Source/InputStream | Thuộc về một lần đọc/validation, quản lý lifecycle riêng |

## 14. Bảo vệ schema và XML khỏi truy cập tài nguyên bên ngoài

XML và XSD có thể tham chiếu tài nguyên bên ngoài qua DTD, external entity, `xs:include`, `xs:import` hoặc schema location hint. Nếu cho phép resolver mặc định tải tài nguyên tùy ý, đầu vào có thể khiến ứng dụng truy cập file hoặc network ngoài dự kiến.

Khi xử lý dữ liệu không tin cậy, cần kiểm soát cả hai giai đoạn:

1. Biên dịch schema tin cậy.
2. Parse và validate XML instance.

Trên JDK hiện đại, có thể bật secure processing và giới hạn external access:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

// Sau khi compile Schema:
Validator validator = schema.newValidator();
validator.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

Giá trị rỗng cho các thuộc tính external access có nghĩa là không cho phép protocol bên ngoài. Đây là cấu hình chặt chẽ phù hợp khi schema đã được đóng gói hoặc quản lý cục bộ và không cần tải dependency tùy ý.

Các thuộc tính này phải được hỗ trợ bởi JAXP provider mục tiêu. Nếu cấu hình bảo mật quan trọng không được provider nhận diện hoặc hỗ trợ, ứng dụng nên fail closed và không tiếp tục validation theo cấu hình yếu hơn một cách âm thầm.

### 14.1. Bảo vệ parser nếu ứng dụng tạo DOM trước

Nếu ứng dụng parse XML thành DOM trước rồi mới dùng `DOMSource`, cần cấu hình `DocumentBuilderFactory` riêng: bật namespace awareness khi cần, bật secure processing, chặn external DTD/schema và external entity theo chính sách triển khai.

`setExpandEntityReferences(false)` một mình không đủ để ngăn XXE. Phải kiểm soát việc cho phép DOCTYPE, external general/parameter entities và quyền truy cập external resource.

Nếu dùng `StreamSource` trực tiếp với Validator, cấu hình external access trên Validator và kiểm thử hành vi của provider. Nếu dùng `SAXSource`, bảo đảm XMLReader được cấu hình an toàn; không để parser bên ngoài bỏ qua chính sách đã định.

## 15. Schema import/include và resolver tin cậy

Một schema có thể chia thành nhiều file qua `xs:include` hoặc kết hợp namespace khác qua `xs:import`. Khi đó, việc chặn external schema access cần được phối hợp với cơ chế cung cấp dependency tin cậy.

`LSResourceResolver` cho phép ứng dụng quyết định tài nguyên schema nào được cung cấp khi processor cần resolve một tham chiếu. Một chính sách an toàn thường:

- Ánh xạ namespace URI và system ID đã biết sang tài nguyên được đóng gói trong ứng dụng.
- Chỉ trả nội dung từ allowlist schema đã review.
- Từ chối hoặc không resolve các URI không được nhận diện.
- Không tải URL tùy ý do XML instance hoặc XSD không tin cậy cung cấp.
- Đặt system ID phù hợp cho tài nguyên trả về để relative reference được xử lý có chủ đích.

Có thể gắn resolver trong giai đoạn compile:

```java
SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

factory.setResourceResolver(trustedSchemaResolver);

Schema schema = factory.newSchema(trustedRootSchema);
```

Nếu validator cần resolve resource trong quá trình validation, cấu hình resolver trên chính `Validator` bằng `setResourceResolver`. Resolver nên tra cứu catalog nội bộ; không fallback sang network cho identifier lạ.

Không tin `xsi:schemaLocation` do người gửi XML cung cấp như một URL phải được tải. Trong dịch vụ nhận dữ liệu, schema tin cậy nên được chọn từ cấu hình của ứng dụng hoặc từ phiên bản contract đã đăng ký.

## 16. Quản lý schema version và tương thích

Schema là một phần của giao diện dữ liệu. Thay đổi XSD có thể làm producer cũ không còn gửi được tài liệu hợp lệ hoặc consumer mới từ chối dữ liệu trước đây.

Khi thay đổi schema, cần đánh giá:

- Thêm element tùy chọn có tương thích với consumer cũ hay không.
- Thêm element bắt buộc có làm producer cũ thất bại không.
- Đổi namespace URI có tạo contract mới hay không.
- Thu hẹp pattern hoặc enumeration có loại bỏ dữ liệu đang được gửi không.
- Đổi kiểu số hoặc giới hạn có làm mất khả năng biểu diễn dữ liệu cũ không.
- Thay đổi thứ tự `xs:sequence` có ảnh hưởng tài liệu đang phát sinh không.

Có thể version schema bằng namespace, tên resource hoặc metadata contract. Cách version phải nhất quán với cách producer và consumer chọn schema. Tránh sửa nội dung schema tại cùng một URL theo cách khiến các instance đang chạy không biết mình đã dùng phiên bản nào.

Nên có bộ test contract cho từng phiên bản XSD: XML hợp lệ phải tiếp tục được chấp nhận theo phiên bản tương ứng; XML không hợp lệ phải bị từ chối với chẩn đoán có thể hiểu được.

## 17. Giới hạn của XSD và lựa chọn schema language

JAXP chuẩn nhận diện ngôn ngữ W3C XML Schema qua `XMLConstants.W3C_XML_SCHEMA_NS_URI`. XSD 1.0 là lựa chọn phổ biến và được processor chuẩn đi kèm JDK hiện đại hỗ trợ.

XSD 1.1 bổ sung một số khả năng như assertion bằng XPath, nhưng không nên giả định provider JAXP mặc định trong mọi JDK hỗ trợ XSD 1.1. Nếu contract cần tính năng 1.1, chọn schema processor có công bố hỗ trợ rõ ràng, kiểm tra license/version và test bằng đúng runtime triển khai.

Không dùng XSD để thay thế quy tắc nghiệp vụ phụ thuộc database, quyền truy cập, trạng thái hệ thống hoặc dịch vụ ngoài. Những quy tắc đó thuộc tầng application/domain sau khi dữ liệu đã qua kiểm tra cấu trúc.

## 18. Kiểm thử validation

Một bộ test tốt có cả XML hợp lệ và XML sai theo từng nhóm constraint.

Ví dụ helper kiểm tra:

```java
import javax.xml.validation.Schema;
import javax.xml.validation.Validator;
import javax.xml.transform.stream.StreamSource;
import java.io.StringReader;

public static boolean isValid(Schema schema, String xml) {
    Validator validator = schema.newValidator();
    try {
        validator.validate(
                new StreamSource(new StringReader(xml)));
        return true;
    } catch (Exception ex) {
        return false;
    }
}
```

Đoạn helper minh họa ý tưởng; test production nên bắt đúng các exception dự kiến, ghi nhận lỗi validation và không nuốt lỗi cấu hình hoặc lỗi lập trình thành kết quả “XML không hợp lệ”.

Các nhóm test nên bao gồm:

- XML well-formed và tuân thủ schema.
- XML sai cú pháp.
- Thiếu element bắt buộc hoặc sai thứ tự `xs:sequence`.
- Sai kiểu dữ liệu hoặc sai facet.
- Namespace URI không khớp.
- Attribute bắt buộc bị thiếu.
- Giá trị trùng `xs:unique`/`xs:key` hoặc tham chiếu không khớp `xs:keyref`.
- Schema import/include ngoài allowlist.
- XML chứa DOCTYPE hoặc external entity.
- Tài liệu quá lớn hoặc lồng quá sâu theo giới hạn hệ thống.
- Nhiều request validation đồng thời dùng chung Schema nhưng Validator riêng.

Không chỉ assert rằng một exception xảy ra. Khi phù hợp, kiểm tra loại lỗi, vị trí dòng/cột và việc ứng dụng không truy cập network/file ngoài chính sách.

## 19. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ parse XML mà không validate XSD | Cấu trúc sai vẫn được xử lý | Dùng Schema và Validator |
| Nhầm well-formed với valid | Bỏ qua lỗi contract | Tách parser check, schema validation và business validation |
| Dùng `DocumentBuilderFactory.setValidating(true)` như cách cấu hình XSD hiện đại | Nhầm cơ chế validating parser/DTD với XSD API | Dùng `SchemaFactory` và `Validator` |
| Không thống nhất targetNamespace | Element không được nhận diện | Khớp namespace URI và form của schema/instance |
| Không đặt systemId cho schema có include/import tương đối | Không resolve được dependency | Đặt systemId và dùng resolver tin cậy |
| Compile schema trên mọi request | Tốn CPU và tăng latency | Compile lúc khởi động, tái sử dụng Schema |
| Dùng chung Validator giữa nhiều thread | Trạng thái mutable có thể xung đột | Tạo Validator riêng cho mỗi lần |
| Tin schemaLocation do client gửi | Có thể tải schema ngoài ý muốn | Chọn schema từ registry/cấu hình tin cậy |
| Cho phép external DTD/schema tùy ý | XXE, SSRF hoặc đọc file ngoài | Secure processing và giới hạn external access |
| Chỉ cấu hình Validator nhưng parse DOM trước bằng parser không an toàn | XXE xảy ra trước validation | Harden parser tại bước parse DOM |
| Nuốt mọi exception và trả “invalid” | Che giấu lỗi I/O hoặc lỗi cấu hình | Phân loại SAXException, IOException và lỗi setup |
| Nghĩ XSD thay thế business validation | Quy tắc nghiệp vụ động vẫn bị bỏ sót | Kiểm tra domain sau schema validation |
| Giả định JDK nào cũng hỗ trợ XSD 1.1 | Schema không compile trên runtime khác | Chọn provider có cam kết và test đúng phiên bản |

## 20. Checklist triển khai XML Schema validation

1. XSD có được quản lý theo phiên bản và nguồn tin cậy không?
2. XML có được kiểm tra well-formed trong quá trình validation không?
3. SchemaFactory có dùng đúng URI ngôn ngữ W3C XML Schema không?
4. targetNamespace, elementFormDefault và attributeFormDefault có thống nhất không?
5. Các kiểu, occurrence và facet có phản ánh contract thật không?
6. Schema có được compile một lần và tái sử dụng không?
7. Validator có được tạo riêng cho từng lần validation không?
8. Có đặt systemId cho schema source khi cần resolve relative include/import không?
9. External DTD và schema access có bị giới hạn theo chính sách không?
10. Schema resolver có chỉ cung cấp dependency nằm trong allowlist không?
11. Parser có được harden nếu DOM/SAX parse diễn ra trước validation không?
12. ErrorHandler có ghi nhận vị trí và phân loại lỗi phù hợp không?
13. Có giới hạn kích thước, độ sâu và tài nguyên xử lý XML không?
14. Business validation có được thực hiện sau schema validation không?
15. Test có bao phủ XML hợp lệ, sai cấu trúc, namespace, facet, key/keyref và XXE không?
16. Provider và mức XSD 1.0/1.1 có được xác minh trên runtime triển khai không?

## 21. Tài liệu tham khảo

- [Java SE 26 API — javax.xml.validation](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/validation/package-summary.html): SchemaFactory, Schema và Validator.
- [Java SE 26 API — SchemaFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/validation/SchemaFactory.html): tạo và cấu hình schema processor.
- [Java SE 26 API — Validator](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/validation/Validator.html): validate Source, ErrorHandler, ResourceResolver và external access properties.
- [W3C XML Schema 1.0 Structures](https://www.w3.org/TR/xmlschema-1/): cấu trúc schema, element, complex type và constraint.
- [W3C XML Schema 1.0 Datatypes](https://www.w3.org/TR/xmlschema-2/): kiểu dữ liệu và facet.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): bảo vệ parser khi xử lý XML không tin cậy.

**Ghi nhớ:** XML well-formed chỉ đúng cú pháp; XML valid còn phải tuân thủ XSD. Trong Java, dùng SchemaFactory để compile schema, tái sử dụng Schema và tạo Validator riêng cho mỗi lần kiểm tra. Quản lý namespace, chẩn đoán lỗi, giới hạn external resource và tiếp tục business validation sau khi schema hợp lệ.
