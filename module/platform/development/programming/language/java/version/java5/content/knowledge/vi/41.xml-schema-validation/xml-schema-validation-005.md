# Đầu vào Source và đầu ra Result

## 1. Source và Result trong quy trình kiểm tra XML Schema

Trong JAXP, `Source` và `Result` là hai abstraction mô tả luồng dữ liệu XML:

- `Source` đại diện cho XML đầu vào mà `Validator` sẽ kiểm tra.
- `Result` đại diện cho nơi nhận tài liệu XML đầu ra sau khi validation hoàn tất.
- `Validator.validate(Source, Result)` kết nối hai phía và thực hiện kiểm tra theo `Schema` đã biên dịch.

Một quy trình phổ biến:

1. Tạo `SchemaFactory` cho XML Schema.
2. Đọc XSD qua một `Source`.
3. Tạo đối tượng `Schema`.
4. Tạo `Validator` từ Schema.
5. Chọn `Source` cho tài liệu XML cần kiểm tra.
6. Chọn `Result` tương thích nếu cần nhận XML đầu ra.
7. Gọi `validate(source, result)`.
8. Xử lý lỗi qua `ErrorHandler` và giải phóng tài nguyên stream.

Cần phân biệt hai mục tiêu:

- **Chỉ xác nhận XML hợp lệ:** truyền `null` cho Result hoặc gọi `validate(source)`.
- **Kiểm tra và nhận tài liệu đầu ra có thể được bổ sung thông tin validation:** truyền Result tương thích.

`Result` không phải object chứa danh sách lỗi. Lỗi và cảnh báo được gửi tới `ErrorHandler`; Result là kênh dữ liệu XML đầu ra.

Bài thuộc chương **Kiểm tra XML Schema** của module `JAVA_VERSION_JAVA5`. `javax.xml.validation`, `Source` và `Result` là API chuẩn đã có từ Java 5 và vẫn có giá trị trong Java hiện đại. Nội dung ưu tiên các kiểu Stream, SAX và DOM có trong Java 5; các kiểu StAX bổ sung ở Java 6 được đánh dấu riêng để phân biệt mốc phiên bản.

## 2. Source là gì?

`Source` thuộc package `javax.xml.transform`. Đây là interface mô tả nguồn XML cho các API JAXP như Transformer và Validator.

Một Source thường cung cấp một trong các dạng dữ liệu:

- Byte stream để parser tự nhận diện encoding từ BOM hoặc XML declaration.
- Character reader đã được giải mã thành ký tự.
- DOM node đã được parse.
- SAX event stream do XMLReader cung cấp.
- Một system identifier (URI) để implementation mở nguồn dữ liệu.

Source không phải nội dung XML đã được xác thực. Nó chỉ mô tả nơi và cách đọc XML đầu vào.

### 2.1. Các kiểu Source thông dụng

| Kiểu | Package | Cách cung cấp XML | Trường hợp dùng |
| --- | --- | --- | --- |
| `StreamSource` | `javax.xml.transform.stream` | File, InputStream, Reader hoặc systemId | Đọc XML từ file, stream hoặc text |
| `SAXSource` | `javax.xml.transform.sax` | XMLReader và InputSource | Kiểm soát parser hoặc xử lý theo SAX |
| `DOMSource` | `javax.xml.transform.dom` | DOM Node | XML đã được parse và đang ở dạng cây |
| `StAXSource` | `javax.xml.transform.stax` | StAX reader | Tích hợp XML streaming pull API |

`StreamSource`, `SAXSource` và `DOMSource` là các kiểu nền tảng phù hợp với ví dụ Java 5. `StAXSource` được bổ sung trong JAXP 1.4/Java 6; không dùng nó trong code yêu cầu compile trên Java 5.

### 2.2. StreamSource

`StreamSource` phù hợp khi XML nằm trong file, InputStream hoặc Reader:

```java
StreamSource fromFile = new StreamSource(
        new File("/srv/xml/order.xml")
);

StreamSource fromStream = new StreamSource(
        inputStream
);

StreamSource fromReader = new StreamSource(
        new StringReader(xmlText)
);
```

Constructor nhận File thường thiết lập systemId từ file. Với InputStream hoặc Reader tự tạo, ứng dụng nên đặt systemId nếu tài liệu có thể tham chiếu tài nguyên tương đối hoặc schema import/include.

`StreamSource` không parse XML ngay khi được tạo. Việc đọc và parse diễn ra khi Validator xử lý Source.

### 2.3. SAXSource

`SAXSource` kết hợp một `XMLReader` với `InputSource`. Nó hữu ích khi ứng dụng cần kiểm soát parser, feature, entity resolver hoặc luồng SAX.

```java
InputSource input = new InputSource(
        new FileInputStream("/srv/xml/order.xml")
);

input.setSystemId(
        new File("/srv/xml/order.xml").toURI().toString()
);

SAXParserFactory parserFactory = SAXParserFactory.newInstance();
parserFactory.setNamespaceAware(true);
XMLReader reader = parserFactory.newSAXParser().getXMLReader();

SAXSource source = new SAXSource(reader, input);
```

Ví dụ dùng API SAX có từ các phiên bản Java đầu tiên và vẫn còn áp dụng. Trong ứng dụng xử lý XML không tin cậy, phải cấu hình XMLReader để hạn chế external entities và truy cập tài nguyên ngoài trước khi đưa vào SAXSource.

Nếu không cần tùy biến parser, StreamSource thường ngắn gọn hơn.

### 2.4. DOMSource

`DOMSource` dùng một node DOM làm XML đầu vào:

```java
Document document = documentBuilder.parse(
        new File("/srv/xml/order.xml")
);

DOMSource source = new DOMSource(document);
```

Dùng DOMSource khi ứng dụng đã parse XML và muốn kiểm tra một Document hoặc Element mà không cần đọc lại từ file.

DOMSource không bảo vệ ứng dụng khỏi lỗi parser đã xảy ra ở bước tạo DOM. Cấu hình chống XXE phải được áp dụng cho DocumentBuilderFactory/DocumentBuilder trước khi parse.

### 2.5. SystemId và base URI

`Source.setSystemId(String)` cung cấp system identifier cho nguồn. Giá trị này có thể được dùng làm base URI để phân giải đường dẫn tương đối trong XML, XSD import/include hoặc external resource.

Ví dụ:

```java
StreamSource source = new StreamSource(
        new FileInputStream("/srv/xml/order.xml")
);

source.setSystemId(
        new File("/srv/xml/order.xml").toURI().toString()
);
```

Nếu XML Schema có:

```xml
<xs:include schemaLocation="common-types.xsd"/>
```

thì base URI giúp provider xác định vị trí tương đối của `common-types.xsd`. Khi Source chỉ có stream mà không có systemId, provider có thể không biết thư mục gốc để phân giải tài nguyên tương đối.

Không lấy systemId trực tiếp từ input người dùng nếu nó có thể khiến parser truy cập file hoặc URL ngoài phạm vi cho phép. Dùng URI đã được xác thực và resolver có allowlist.

## 3. Result là gì?

`Result` thuộc package `javax.xml.transform`. Nó mô tả nơi nhận XML đầu ra từ một hoạt động JAXP.

Trong validation, Result nhận tài liệu XML có thể được validator bổ sung thông tin dựa trên Schema. Cách bổ sung cụ thể phụ thuộc loại Result và implementation; không nên giả định Result luôn là bản sao byte-for-byte của Source.

Các kiểu Result phổ biến:

| Kiểu | Package | Nơi nhận XML | Trường hợp dùng |
| --- | --- | --- | --- |
| `StreamResult` | `javax.xml.transform.stream` | OutputStream, Writer hoặc systemId | Ghi XML ra file, stream hoặc chuỗi |
| `SAXResult` | `javax.xml.transform.sax` | ContentHandler | Đẩy sự kiện SAX đến thành phần tiếp theo |
| `DOMResult` | `javax.xml.transform.dom` | DOM Node | Nhận XML dưới dạng cây DOM |
| `StAXResult` | `javax.xml.transform.stax` | StAX writer | Ghi qua XML streaming pull API |

`StreamResult`, `SAXResult` và `DOMResult` thuộc phạm vi ví dụ Java 5. `StAXResult` được bổ sung trong Java 6.

### 3.1. StreamResult

`StreamResult` phù hợp khi muốn ghi kết quả ra OutputStream, Writer hoặc URI:

```java
FileOutputStream output =
        new FileOutputStream("/srv/xml/validated-order.xml");

StreamResult result = new StreamResult(output);
```

Hoặc ghi vào bộ nhớ:

```java
StringWriter writer = new StringWriter();

StreamResult result = new StreamResult(writer);
```

Sau khi validation hoàn tất, ứng dụng đọc nội dung từ Writer hoặc đóng stream theo quyền sở hữu tài nguyên đã xác định.

`StreamResult` không phải validator report. Nó là đích của tài liệu XML đầu ra.

### 3.2. DOMResult

`DOMResult` nhận kết quả dưới dạng DOM:

```java
DOMResult result = new DOMResult();

validator.validate(source, result);

Node validatedNode = result.getNode();
```

Node kết quả có thể là Document hoặc một node phù hợp với nội dung được tạo. Khi Source cũng là DOMSource, validator có thể dùng lại node nguồn, sao chép cây hoặc thay đổi node được cung cấp. Không giả định DOMResult luôn là một cây độc lập.

Nếu ứng dụng cần giữ nguyên DOM đầu vào, hãy clone/import node sang document khác trước khi validation có output DOM hoặc tránh truyền DOMResult khi chỉ cần kiểm tra.

### 3.3. SAXResult

`SAXResult` chuyển kết quả qua `ContentHandler`:

```java
ContentHandler handler = new DefaultHandler();

SAXResult result = new SAXResult(handler);

validator.validate(saxSource, result);
```

Cách này phù hợp khi thành phần phía sau đã làm việc theo sự kiện SAX. Ứng dụng có thể triển khai ContentHandler để xử lý các sự kiện startElement, characters và endElement.

Khi dùng SAXResult, cặp Source/Result phải tương thích theo hợp đồng của Validator. Ví dụ SAXSource với SAXResult là cặp được hỗ trợ.

## 4. Ghép cặp Source và Result khi gọi Validator

`Validator.validate(Source, Result)` quy định kiểu Source và Result được chấp nhận theo từng cặp. Với các kiểu nền tảng, bảng sau là quy tắc quan trọng:

| Source đầu vào | Result = null | StreamResult | SAXResult | DOMResult |
| --- | --- | --- | --- | --- |
| `StreamSource` | Hỗ trợ | Hỗ trợ | Không hỗ trợ trực tiếp | Không hỗ trợ trực tiếp |
| `SAXSource` | Hỗ trợ | Không hỗ trợ trực tiếp | Hỗ trợ | Không hỗ trợ trực tiếp |
| `DOMSource` | Hỗ trợ | Không hỗ trợ trực tiếp | Không hỗ trợ trực tiếp | Hỗ trợ |

Từ Java 6, JAXP bổ sung StAXSource và StAXResult; cặp StAXSource với StAXResult được hỗ trợ trên implementation tương ứng.

Nếu truyền Result không tương thích với Source, Validator có thể ném `IllegalArgumentException`. Không giả định mọi Source có thể ghi sang mọi Result chỉ vì cả hai đều implement interface JAXP.

### 4.1. Vì sao các cặp được giới hạn?

Mỗi cặp có cơ chế đọc/ghi khác nhau:

- StreamSource được đọc theo luồng; StreamResult ghi theo luồng.
- SAXSource cung cấp SAX events; SAXResult nhận SAX events.
- DOMSource cung cấp cây DOM; DOMResult nhận cây DOM.

Cặp cùng mô hình cho phép Validator triển khai luồng validation phù hợp. Nếu cần chuyển đổi giữa mô hình khác nhau, hãy thêm bước chuyển đổi riêng được kiểm soát, thay vì giả định Validator tự chuyển mọi kiểu.

### 4.2. Chuyển đổi Source và Result khác loại

Identity Transformer của JAXP có thể chuyển đổi dữ liệu giữa các biểu diễn Source/Result. Đây là bước chuyển đổi dữ liệu; bản thân identity transformation không kiểm tra XML Schema và không thay thế Validator.

Một quy trình rõ ràng có thể là:

1. Dùng identity Transformer để chuyển XML sang dạng trung gian cần thiết nếu pipeline yêu cầu.
2. Tạo Source phù hợp từ dạng trung gian.
3. Gọi Validator để kiểm tra nội dung theo Schema.
4. Nếu cần đầu ra ở mô hình khác, chuyển đổi tài liệu sau validation bằng Transformer và ghi rõ bước nào là validation, bước nào là serialization/chuyển đổi.

Không gọi một identity transform đơn thuần rồi kết luận XML đã hợp lệ theo XSD. Chỉ Validator được cấu hình với Schema mới thực hiện bước validation.

## 5. validate(Source) và validate(Source, Result)

`Validator` có hai cách gọi:

```java
validator.validate(source);
```

và:

```java
validator.validate(source, result);
```

`validate(source)` là convenience method tương đương `validate(source, null)`. Nó phù hợp khi ứng dụng chỉ cần kiểm tra tài liệu và không quan tâm XML đầu ra.

### 5.1. Chỉ kiểm tra hợp lệ

```java
validator.validate(new StreamSource(
        new File("/srv/xml/order.xml")
));
```

Không cần tạo Result. Khi validation phát hiện lỗi, kết quả được báo theo ErrorHandler và exception contract của Validator.

### 5.2. Kiểm tra và nhận đầu ra

```java
StreamSource source = new StreamSource(
        new File("/srv/xml/order.xml")
);

StreamResult result = new StreamResult(
        new File("/srv/xml/validated-order.xml")
);

validator.validate(source, result);
```

Result nhận XML đầu ra có thể được bổ sung thông tin validation. Hãy xem đây là một output document do provider tạo; không dựa vào việc định dạng whitespace, thứ tự attribute hoặc byte encoding phải giống đầu vào.

### 5.3. Result không chứa trạng thái valid/invalid

Không kiểm tra kiểu như `result.isValid()` vì Result không có phương thức như vậy. Result chỉ là đích nhận XML.

Để xác định validation có lỗi hay không:

- Dùng ErrorHandler để nhận warning, error và fatalError.
- Quy định error nào làm tác vụ thất bại.
- Xử lý `SAXException` và `IOException` từ validate.
- Chỉ công bố tài liệu hợp lệ khi chính sách ErrorHandler và exception xác nhận điều đó.

Nếu ErrorHandler ghi nhận lỗi nhưng không ném exception, Validator có thể hoàn tất bình thường khi không có fatal error. Vì vậy, việc validate không ném exception chưa đủ để kết luận valid nếu ErrorHandler tùy chỉnh đã bỏ qua lỗi.

## 6. Tạo Schema và Validator

`Source` và `Result` được dùng tại bước validate; trước đó ứng dụng cần Schema.

Ví dụ tạo Schema từ XSD:

```java
SchemaFactory schemaFactory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI
);

StreamSource xsdSource = new StreamSource(
        new File("/srv/schema/order.xsd")
);

Schema schema = schemaFactory.newSchema(xsdSource);
Validator validator = schema.newValidator();
```

`SchemaFactory`, `Schema` và `Validator` thuộc `javax.xml.validation`, được giới thiệu trong Java 5.

### 6.1. XSD cũng là Source

XSD đầu vào của `SchemaFactory.newSchema(Source)` cũng được biểu diễn bằng Source. Ví dụ trên dùng StreamSource vì XSD nằm trong file.

Có thể dùng DOMSource hoặc SAXSource nếu schema đã được parse hoặc được cung cấp bởi SAX pipeline phù hợp. Cần đặt systemId cho schema source nếu XSD có import/include dùng đường dẫn tương đối.

### 6.2. Schema và Validator có vòng đời khác nhau

`Schema` là đối tượng đại diện schema đã biên dịch và có thể dùng để tạo nhiều Validator. `Validator` giữ cấu hình xử lý cho một lượt validation và không nên chia sẻ đồng thời giữa nhiều thread.

Một cách tổ chức thường dùng:

- Cache Schema đã biên dịch nếu schema được dùng lặp lại và chính sách cho phép.
- Tạo Validator mới cho mỗi tác vụ hoặc mỗi lần validation độc lập.
- Thiết lập ErrorHandler và LSResourceResolver theo từng Validator.
- Không thay đổi cấu hình Validator trong khi đang validate.

## 7. StreamSource: byte stream, character stream và encoding

Khi tạo StreamSource, cần hiểu khác biệt giữa byte stream và Reader.

### 7.1. Byte stream

```java
InputStream input = new FileInputStream(
        "/srv/xml/order.xml"
);

StreamSource source = new StreamSource(input);
source.setSystemId(
        new File("/srv/xml/order.xml").toURI().toString()
);
```

Parser đọc byte và có thể dùng BOM hoặc XML declaration để xác định encoding. Đây thường là lựa chọn phù hợp khi muốn parser tự xử lý encoding theo XML document.

### 7.2. Character stream

```java
Reader reader = new InputStreamReader(
        new FileInputStream("/srv/xml/order.xml"),
        "UTF-8"
);

StreamSource source = new StreamSource(reader);
```

Khi cung cấp Reader, ứng dụng đã quyết định cách giải mã byte thành ký tự. XML declaration không còn quyết định cách giải mã nguồn Reader đó.

Không dùng Reader với charset mặc định của máy nếu tài liệu có encoding xác định. Chọn charset tường minh để kết quả không phụ thuộc môi trường.

### 7.3. Đặt systemId cho stream

Nếu Source được tạo từ InputStream hoặc Reader, hãy đặt systemId khi cần base URI:

```java
StreamSource source = new StreamSource(input);
source.setSystemId(
        new File("/srv/xml/incoming/order.xml").toURI().toString()
);
```

SystemId không thay thế nội dung stream; nó cung cấp định danh nguồn. Không truyền một URI không đáng tin cậy có thể khiến resolver hoặc parser truy cập tài nguyên ngoài dự kiến.

## 8. SAXSource: kiểm soát XMLReader

`SAXSource` cho phép ứng dụng cung cấp parser cụ thể. Điều này hữu ích khi cần cấu hình namespace, entity resolver, error handler hoặc các feature bảo mật của SAX parser.

Ví dụ:

```java
SAXParserFactory parserFactory = SAXParserFactory.newInstance();
parserFactory.setNamespaceAware(true);
XMLReader reader = parserFactory.newSAXParser().getXMLReader();

InputSource input = new InputSource(
        new FileInputStream("/srv/xml/order.xml")
);

input.setSystemId(
        new File("/srv/xml/order.xml").toURI().toString()
);

SAXSource source = new SAXSource(reader, input);
```

Nếu tự tạo XMLReader, ứng dụng chịu trách nhiệm cấu hình parser. Không giả định Validator tự sửa cấu hình bảo mật của XMLReader đã được cung cấp.

### 8.1. Namespace-aware

Với XML có namespace, parser phải phát ra namespace information phù hợp. Hãy cấu hình namespace-aware trước khi tạo SAXSource hoặc DOMSource.

Tên phần tử có prefix không nên được so sánh như chuỗi đơn giản mà bỏ qua namespace URI. XSD cũng phân biệt namespace của element, attribute và type.

### 8.2. ErrorHandler ở parser và Validator

Có thể có lỗi ở bước parser đọc XML và lỗi ở bước Validator kiểm tra cấu trúc theo XSD. Hãy phân biệt nguồn lỗi:

- Parser phát hiện XML malformed hoặc lỗi đọc.
- Validator phát hiện nội dung well-formed nhưng vi phạm schema.
- ErrorHandler nhận diagnostic theo callback được cấu hình.

Không gộp hai nhóm thành một kết luận chung "schema invalid" nếu nguyên nhân thật là XML không parse được.

## 9. DOMSource và DOMResult: chú ý việc chia sẻ cây DOM

DOMSource giúp tái sử dụng Document đã parse:

```java
DOMSource source = new DOMSource(document);
DOMResult result = new DOMResult();

validator.validate(source, result);

Node outputNode = result.getNode();
```

Khi Source là DOMSource và Result là DOMResult, Validator có thể:

- Dùng lại node DOM nguồn.
- Sao chép cây DOM.
- Thay đổi node được cung cấp.

Do đó, không dựa vào giả định rằng output luôn là bản sao độc lập. Nếu dữ liệu đầu vào phải được giữ nguyên để audit hoặc xử lý tiếp, hãy clone/import node sang một Document khác trước khi đưa vào pipeline có thể chỉnh sửa DOM.

### 9.1. DOMResult rỗng

Khi tạo `new DOMResult()` mà chưa chỉ định node, Validator có thể tạo và gán node kết quả. Sau validate, đọc `getNode()` để lấy node.

Nếu truyền node có sẵn vào DOMResult, provider có thể ghi hoặc bổ sung vào node đó. Chọn rõ quyền sở hữu và vòng đời của Document.

### 9.2. Không dùng DOM cho tài liệu quá lớn nếu không cần

DOM giữ toàn bộ cây XML trong bộ nhớ. Với tài liệu lớn, StreamSource hoặc SAXSource thường phù hợp hơn nếu pipeline không cần thao tác random-access trên toàn cây.

Lựa chọn Source ảnh hưởng memory profile và cách ứng dụng kiểm soát parser; nó không thay đổi quy tắc XSD được dùng để validation.

## 10. ErrorHandler và kết quả validation

`Validator.setErrorHandler(ErrorHandler)` cấu hình nơi nhận diagnostic trong quá trình validate.

SAX ErrorHandler có ba callback:

- `warning(SAXParseException)`: cảnh báo.
- `error(SAXParseException)`: lỗi có thể phục hồi.
- `fatalError(SAXParseException)`: lỗi nghiêm trọng, parser/validator không thể tiếp tục bình thường.

Ví dụ ErrorHandler nghiêm ngặt:

```java
ErrorHandler strictHandler = new ErrorHandler() {
    public void warning(SAXParseException e)
            throws SAXException {
        System.err.println("Warning: " + e.getMessage());
    }

    public void error(SAXParseException e)
            throws SAXException {
        throw e;
    }

    public void fatalError(SAXParseException e)
            throws SAXException {
        throw e;
    }
};

validator.setErrorHandler(strictHandler);
```

Ví dụ này coi warning là diagnostic, còn error và fatal error làm validate thất bại bằng cách ném SAXException.

### 10.1. Ghi nhận vị trí lỗi

`SAXParseException` cung cấp:

- `getLineNumber()`.
- `getColumnNumber()`.
- `getSystemId()`.
- `getPublicId()`.
- `getMessage()`.

Dùng các trường này để tạo diagnostic có thể truy vết. Không phụ thuộc nguyên văn message để phân loại lỗi vì nội dung có thể khác giữa provider hoặc phiên bản JDK.

### 10.2. Return normally không phải lúc nào cũng nghĩa là valid

Nếu custom ErrorHandler chỉ ghi log rồi trả về từ `error()`, Validator có thể tiếp tục và return bình thường nếu không có fatal error. Vì vậy:

- Nếu mọi schema error đều phải làm tác vụ thất bại, ErrorHandler phải ném SAXException tại error.
- Nếu nghiệp vụ muốn thu thập nhiều lỗi, lưu chúng vào collection và kiểm tra collection sau validate.
- Chỉ xem tài liệu valid khi chính sách diagnostic không còn lỗi làm invalid.

Kết quả XML trong Result và trạng thái validation là hai thứ khác nhau.

## 11. Source/Result và xử lý tài nguyên

Source/Result có thể giữ tham chiếu tới stream do ứng dụng tạo. Ứng dụng cần xác định rõ ai mở và ai đóng stream.

### 11.1. Đóng stream do ứng dụng mở

Java 5 chưa có try-with-resources. Dùng try/finally:

```java
InputStream input = null;
OutputStream output = null;

try {
    input = new FileInputStream("/srv/xml/order.xml");
    output = new FileOutputStream(
            "/srv/xml/validated-order.xml"
    );

    StreamSource source = new StreamSource(input);
    source.setSystemId(
            new File("/srv/xml/order.xml").toURI().toString()
    );

    StreamResult result = new StreamResult(output);

    validator.validate(source, result);
} finally {
    if (output != null) {
        try {
            output.close();
        } catch (IOException ignored) {
            // Ghi nhận nếu chính sách ứng dụng yêu cầu.
        }
    }

    if (input != null) {
        try {
            input.close();
        } catch (IOException ignored) {
            // Ghi nhận nếu chính sách ứng dụng yêu cầu.
        }
    }
}
```

Nếu source/result được tạo từ File hoặc systemId, implementation có thể tự mở resource theo URI. Với stream do ứng dụng mở và truyền vào, ứng dụng nên quản lý việc đóng stream một cách tường minh.

### 11.2. Không đóng stream trước khi validate

StreamSource giữ tham chiếu đến stream; Validator chỉ có thể đọc khi validate. Không đóng InputStream hoặc Reader trước khi gọi validate.

Vì StreamSource giữ một InputStream hoặc Reader bên trong, không tái sử dụng cùng một instance sau khi stream đã được đọc đến EOF hoặc đóng. Tạo Source mới cho mỗi lượt validation độc lập.

Tương tự, OutputStream hoặc Writer phải còn mở trong suốt thời gian Validator ghi Result.

### 11.3. Không ghi đè input khi chưa có chiến lược an toàn

Nếu cùng một file được dùng làm Source và Result, việc mở output có thể truncate file trước khi Validator đọc xong input. Hãy ghi sang file tạm hoặc file đích khác, kiểm tra kết quả rồi mới thay thế theo quy trình lưu trữ an toàn.

## 12. Bảo mật khi tạo Source và Result

Source có thể làm parser truy cập file, network hoặc external entity. Result có thể ghi dữ liệu ra vị trí nhạy cảm. Vì vậy, kiểm soát cả nguồn đọc và đích ghi.

### 12.1. Secure processing

Bật secure processing trên SchemaFactory:

```java
schemaFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING,
        true
);
```

Feature này có trong API JAXP từ Java 5. Tuy nhiên, ứng dụng vẫn cần cấu hình rõ quyền truy cập external DTD/schema và resolver theo chính sách triển khai.

### 12.2. Giới hạn truy cập external resource trên JDK mới

Các thuộc tính `XMLConstants.ACCESS_EXTERNAL_DTD` và `XMLConstants.ACCESS_EXTERNAL_SCHEMA` được chuẩn hóa từ Java 7/JAXP 1.5. Với JDK hiện đại, có thể giới hạn truy cập external resource:

```java
schemaFactory.setProperty(
        XMLConstants.ACCESS_EXTERNAL_DTD,
        ""
);

schemaFactory.setProperty(
        XMLConstants.ACCESS_EXTERNAL_SCHEMA,
        ""
);

validator.setProperty(
        XMLConstants.ACCESS_EXTERNAL_DTD,
        ""
);

validator.setProperty(
        XMLConstants.ACCESS_EXTERNAL_SCHEMA,
        ""
);
```

Các lời gọi này có thể ném SAXNotRecognizedException hoặc SAXNotSupportedException tùy provider. Hãy cấu hình và kiểm thử trên JAXP implementation thực tế.

Đây là phần cấu hình Java 7+; không đưa vào ví dụ phải compile bằng Java 5. Với runtime Java 5, dùng secure processing, parser feature và resolver phù hợp mà provider hỗ trợ, đồng thời kiểm tra thực tế rằng external entity và external schema access bị giới hạn.

### 12.3. Resolver và allowlist schema

Khi XSD dùng include/import, `LSResourceResolver` có thể kiểm soát cách tải schema phụ thuộc. Chỉ cho phép các schema đã được quản lý hoặc URI nằm trong allowlist.

Không cho XML hoặc XSD do người dùng gửi tự do tham chiếu file nội bộ, metadata cloud hoặc URL tùy ý. systemId là dữ liệu có ảnh hưởng tới việc phân giải resource và cần được kiểm soát.

### 12.4. Result cũng là ranh giới ghi dữ liệu

- Chỉ ghi vào thư mục được phép.
- Không lấy đường dẫn output trực tiếp từ input chưa xác thực.
- Dùng file tạm và giới hạn kích thước khi cần.
- Tránh trả nội dung XML có dữ liệu nhạy cảm vào log.
- Xác định quyền truy cập của tiến trình ứng dụng trên file đích.

## 13. Ví dụ hoàn chỉnh: StreamSource và StreamResult

Ví dụ dưới đây tạo Schema từ XSD trong bộ nhớ, validate XML đầu vào và ghi kết quả ra StringWriter. Source và Result cùng thuộc họ Stream.

```java
import java.io.StringReader;
import java.io.StringWriter;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import org.xml.sax.SAXException;

public class SourceResultValidationDemo {

    public static void main(String[] args) throws Exception {
        String xsd =
                "<xs:schema xmlns:xs='http://www.w3.org/2001/XMLSchema'>"
                + "<xs:element name='order'>"
                + "<xs:complexType>"
                + "<xs:sequence>"
                + "<xs:element name='id' type='xs:string'/>"
                + "<xs:element name='quantity' type='xs:positiveInteger'/>"
                + "</xs:sequence>"
                + "</xs:complexType>"
                + "</xs:element>"
                + "</xs:schema>";

        String xml =
                "<order>"
                + "<id>ORD-1001</id>"
                + "<quantity>3</quantity>"
                + "</order>";

        SchemaFactory schemaFactory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI
        );

        StreamSource schemaSource = new StreamSource(
                new StringReader(xsd)
        );

        Schema schema = schemaFactory.newSchema(schemaSource);
        Validator validator = schema.newValidator();

        StreamSource source = new StreamSource(
                new StringReader(xml)
        );

        StringWriter outputWriter = new StringWriter();
        StreamResult result = new StreamResult(outputWriter);

        validator.validate(source, result);

        System.out.println("Validation completed.");
        System.out.println(outputWriter.toString());
    }
}
```

Ví dụ tập trung vào hợp đồng Source/Result. Trong ứng dụng thực tế, thêm ErrorHandler nghiêm ngặt, systemId nếu XSD có import/include, cấu hình parser an toàn cho XML không tin cậy và giới hạn kích thước input/output.

### 13.1. Chỉ validation, không cần output

Nếu không cần tài liệu đầu ra:

```java
StreamSource source = new StreamSource(
        new StringReader(xml)
);

validator.validate(source);
```

Đây là cách gọi tương đương `validator.validate(source, null)`. Không tạo StringWriter hoặc StreamResult khi ứng dụng chỉ cần kiểm tra hợp lệ.

### 13.2. Validation từ DOM và nhận DOM

Khi đã có Document:

```java
DOMSource source = new DOMSource(document);
DOMResult result = new DOMResult();

validator.validate(source, result);

Node validated = result.getNode();
```

Đây là cặp DOMSource/DOMResult. Nếu cần giữ DOM gốc, hãy bảo vệ hoặc sao chép cây trước khi validation tạo output.

## 14. Xử lý lỗi theo từng giai đoạn

| Giai đoạn | Exception/diagnostic | Ý nghĩa |
| --- | --- | --- |
| Tạo SchemaFactory | `SchemaFactoryConfigurationError` | Không tìm thấy provider phù hợp |
| Đọc/compile XSD | `SAXException`, `IOException` | Schema sai hoặc lỗi đọc nguồn |
| Tạo Source | Exception từ việc mở file/stream | Không tạo được đầu vào |
| Gọi validate | `SAXException` | XML không hợp lệ theo ErrorHandler hoặc có fatal error |
| Gọi validate | `IOException` | Lỗi I/O trong quá trình xử lý Source |
| Ghép Source/Result sai kiểu | `IllegalArgumentException` | Cặp không được Validator hỗ trợ |
| Source null | `NullPointerException` | Không có XML đầu vào |
| Ghi Result | `IOException` hoặc lỗi SAX tùy pipeline | Đích đầu ra không ghi được |

Không gom mọi exception thành "XSD invalid". Ví dụ, permission denied khi ghi StreamResult là lỗi output; XML malformed là lỗi parse; XML well-formed nhưng sai kiểu positiveInteger là lỗi schema validation.

## 15. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ Source là XML đã được validate | Bỏ qua bước Validator | Source chỉ mô tả đầu vào |
| Nghĩ Result chứa trạng thái valid/invalid | Đọc sai API | Dùng ErrorHandler và exception |
| Truyền StreamSource cùng DOMResult | Validator có thể ném IllegalArgumentException | Dùng cặp cùng loại hoặc chuyển đổi riêng |
| Nghĩ validate(Source) tạo output | Không nhận được tài liệu kết quả | Truyền Result tương thích |
| Coi return bình thường luôn là valid | ErrorHandler có thể đã bỏ qua error | Ném hoặc ghi nhận error theo chính sách |
| Không đặt systemId cho stream | Không resolve được include/import tương đối | Đặt base URI phù hợp |
| Dùng Reader nhưng mong XML declaration chọn encoding | Encoding đã được quyết định trước khi tạo Reader | Dùng byte stream hoặc Reader với charset tường minh |
| Đóng stream trước validate | Validator không đọc/ghi được dữ liệu | Giữ stream mở đến khi validate xong |
| Ghi input và output vào cùng file ngay lập tức | Có thể truncate nguồn | Ghi file tạm hoặc file khác |
| Giả định DOMResult luôn độc lập với DOMSource | Có thể sửa cây DOM đầu vào | Clone/import khi cần giữ bản gốc |
| Đưa XMLReader chưa harden vào SAXSource | Có nguy cơ XXE | Cấu hình parser trước khi dùng |
| Mở external schema tùy ý | Có thể đọc file hoặc truy cập mạng ngoài dự kiến | Resolver và allowlist |
| Dùng StAXSource trong code Java 5 | Không compile trên Java 5 | Chỉ dùng từ Java 6 trở lên |
| Dùng ACCESS_EXTERNAL_* trong code Java 5 | Không compile trên baseline Java 5 | Đánh dấu Java 7+ và cấu hình theo runtime |

## 16. Checklist trước khi gọi validate(Source, Result)

- Schema đã được compile từ XSD tin cậy chưa?
- Source có phải tài liệu XML hoặc element phù hợp không?
- Source type có phù hợp với cách cung cấp dữ liệu không?
- Result type có cùng họ với Source theo hợp đồng Validator không?
- Nếu chỉ cần kiểm tra, đã truyền null hoặc dùng validate(Source) chưa?
- SystemId có base URI đúng khi schema dùng import/include không?
- Byte stream và Reader có được chọn theo chính sách encoding không?
- Stream do ứng dụng mở có còn mở trong suốt validate không?
- ErrorHandler có chính sách rõ cho warning, error và fatalError không?
- Có phân biệt return normally với validation valid không?
- DOMSource/DOMResult có thể chia sẻ hoặc sửa cùng cây DOM không?
- Parser/SchemaFactory/Validator có được cấu hình hạn chế external resource không?
- Result có ghi ra đúng thư mục và không ghi đè input ngoài ý muốn không?
- Có phân biệt lỗi parse, lỗi schema, lỗi I/O và lỗi ghép cặp không?
- Có giới hạn kích thước và thời gian xử lý XML không?

## 17. Bài tập tự kiểm tra

1. Source trong JAXP đại diện cho điều gì?
2. Result trong Validator đại diện cho điều gì?
3. Ba kiểu Source nền tảng có trong Java 5 là gì?
4. Ba kiểu Result nền tảng có trong Java 5 là gì?
5. Khi nào nên dùng StreamSource?
6. Khi nào nên dùng SAXSource?
7. Khi nào nên dùng DOMSource?
8. SystemId có vai trò gì khi XSD dùng include/import?
9. Vì sao byte stream và Reader có quy tắc encoding khác nhau?
10. Cặp Source/Result nào được hỗ trợ cho Stream, SAX và DOM?
11. Điều gì xảy ra nếu ghép StreamSource với DOMResult?
12. validate(Source) tương đương lời gọi nào?
13. Result có chứa boolean valid không?
14. Lỗi validation được gửi qua cơ chế nào?
15. Vì sao return bình thường chưa chắc nghĩa là valid khi dùng custom ErrorHandler?
16. Vì sao DOMResult có thể làm thay đổi cây DOM nguồn?
17. Vì sao không nên ghi output vào cùng file input ngay khi mở?
18. StAXSource và StAXResult có từ Java mấy?
19. ACCESS_EXTERNAL_DTD và ACCESS_EXTERNAL_SCHEMA được chuẩn hóa từ Java mấy?
20. Identity Transformer có thay thế bước validation không?

**Gợi ý đáp án:**

1. Mô tả nguồn XML đầu vào.
2. Mô tả nơi nhận XML đầu ra có thể được bổ sung sau validation.
3. StreamSource, SAXSource và DOMSource.
4. StreamResult, SAXResult và DOMResult.
5. Khi XML đến từ file, InputStream, Reader hoặc systemId.
6. Khi cần kiểm soát XMLReader và SAX pipeline.
7. Khi XML đã ở dạng DOM tree.
8. Là base URI để resolve đường dẫn tương đối.
9. Reader đã giải mã byte thành ký tự; byte stream để parser xử lý encoding từ XML.
10. StreamSource/StreamResult, SAXSource/SAXResult, DOMSource/DOMResult; Result null được chấp nhận cho các Source này.
11. Validator có thể ném IllegalArgumentException vì cặp không tương thích.
12. validate(source, null).
13. Không. Result là output XML, không phải validation status.
14. ErrorHandler và exception từ validate.
15. Vì handler có thể ghi nhận nhưng không ném exception cho error không fatal.
16. Validator có thể dùng lại, sao chép hoặc thay đổi node DOM.
17. Mở output có thể truncate input trước khi đọc.
18. Java 6.
19. Java 7/JAXP 1.5.
20. Không. Identity Transformer chỉ chuyển đổi biểu diễn; Validator vẫn phải kiểm tra theo Schema.

## 18. Tài liệu tham khảo

- [Java SE API — Validator](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/Validator.html): validate(Source), validate(Source, Result), cặp kiểu được hỗ trợ và ErrorHandler.
- [Java SE API — Source](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/transform/Source.html): abstraction đầu vào và systemId.
- [Java SE API — Result](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/transform/Result.html): abstraction đầu ra và systemId.
- [Java SE API — StreamSource](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/transform/stream/StreamSource.html): byte stream, Reader và system identifier.
- [Java SE API — StreamResult](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/transform/stream/StreamResult.html): OutputStream, Writer và system identifier.
- [Java SE API — SAXSource](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/transform/sax/SAXSource.html): XMLReader và InputSource.
- [Java SE API — DOMSource](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/transform/dom/DOMSource.html): DOM node làm nguồn XML.
- [Java SE API — SchemaFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/SchemaFactory.html): tạo Schema và cấu hình provider.

**Ghi nhớ:** Source mô tả XML đầu vào; Result nhận XML đầu ra có thể được validator bổ sung. Validator yêu cầu các cặp cùng mô hình như StreamSource/StreamResult, SAXSource/SAXResult và DOMSource/DOMResult; truyền null Result khi chỉ cần validation. Dùng ErrorHandler để quyết định lỗi nào làm tác vụ thất bại, đặt systemId khi cần base URI, quản lý stream rõ ràng và cấu hình parser/resolver an toàn.
