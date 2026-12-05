# ErrorHandler và phân biệt cảnh báo, lỗi, lỗi nghiêm trọng

## 1. Vì sao cần ErrorHandler khi kiểm tra XML?

Khi kiểm tra tài liệu XML bằng XML Schema (XSD), ứng dụng cần biết tài liệu có hợp lệ hay không và vì sao tài liệu bị từ chối. Chỉ nhận một exception chung thường không đủ để hiển thị lỗi, ghi log có vị trí chính xác hoặc tổng hợp nhiều lỗi trong một lần kiểm tra.

JAXP sử dụng interface `org.xml.sax.ErrorHandler` để nhận ba mức chẩn đoán:

- **Warning**: cảnh báo; bộ xử lý có thể tiếp tục và tài liệu không nhất thiết sai cấu trúc hay sai schema.
- **Error**: lỗi có thể phục hồi; ví dụ phần tử hoặc giá trị vi phạm ràng buộc XSD. Bộ xử lý có thể tiếp tục nếu handler không yêu cầu dừng.
- **Fatal error**: lỗi nghiêm trọng; thường là vi phạm tính well-formed của XML khiến tài liệu không thể được tin cậy để tiếp tục xử lý.

Ba mức này có ý nghĩa khác nhau. Ứng dụng cần đặt chính sách rõ ràng: cảnh báo có được chấp nhận không, lỗi schema có cần thu thập tất cả không, và lỗi nghiêm trọng có phải dừng ngay không.

Trong Java, `ErrorHandler` là API SAX đã có từ trước Java 5. Quy trình XSD chuẩn với `SchemaFactory`, `Schema` và `Validator` được đưa vào JAXP từ Java 5 và vẫn được sử dụng trong Java hiện đại.

Sau bài học, bạn có thể:

- Cài đặt `ErrorHandler` và phân biệt `warning()`, `error()` với `fatalError()`.
- Lấy vị trí dòng, cột và nguồn XML từ `SAXParseException`.
- Gắn handler vào `SchemaFactory` khi biên dịch XSD và `Validator` khi kiểm tra XML.
- Chọn chính sách thu thập nhiều lỗi hoặc dừng ngay khi gặp lỗi.
- Phân biệt XML well-formed với XML hợp lệ theo schema.
- Trả kết quả validation rõ ràng thay vì chỉ dựa vào việc có exception hay không.

## 2. Hợp đồng của ErrorHandler

`ErrorHandler` có ba phương thức:

```java
public interface ErrorHandler {
    void warning(SAXParseException exception) throws SAXException;
    void error(SAXParseException exception) throws SAXException;
    void fatalError(SAXParseException exception) throws SAXException;
}
```

Mỗi callback nhận `SAXParseException`, chứa thông điệp và thông tin vị trí của vấn đề. Handler có thể ghi nhận, hiển thị, chuyển thành lỗi ứng dụng hoặc ném exception để yêu cầu dừng.

| Callback | Ý nghĩa | Chính sách thường dùng |
| --- | --- | --- |
| `warning()` | Điều kiện đáng chú ý nhưng chưa phải lỗi theo mức parser báo | Ghi nhận; quyết định có cảnh báo người dùng hay không |
| `error()` | Lỗi có thể phục hồi, thường là vi phạm validity constraint | Ghi nhận và tiếp tục để thu thập thêm, hoặc ném exception để fail-fast |
| `fatalError()` | Lỗi khiến tài liệu không còn đáng tin cậy để xử lý tiếp | Ghi nhận và ném exception để dừng |

Tên callback không phải ba cấp độ có thể thay thế tùy ý. Bộ phân tích XML quyết định loại sự kiện theo quy tắc XML và validation; handler quyết định ứng dụng phản ứng thế nào.

## 3. Phân biệt warning, error và fatalError

### 3.1. Warning — cảnh báo

`warning()` báo một tình huống đáng lưu ý nhưng không nhất thiết làm tài liệu không hợp lệ. Ví dụ, implementation có thể cảnh báo về điều kiện không chuẩn hoặc thông tin có thể ảnh hưởng đến cách xử lý.

Warning không tự động có nghĩa XML sai XSD. Ứng dụng thường ghi nhận warning và vẫn cho phép validation thành công, trừ khi chính sách nghiệp vụ quy định warning cũng phải được xử lý.

### 3.2. Error — lỗi có thể phục hồi

`error()` thường được gọi khi tài liệu vi phạm một validity constraint nhưng parser hoặc validator vẫn có khả năng tiếp tục. Trong kiểm tra XSD, ví dụ thường gặp là:

- Thiếu phần tử bắt buộc.
- Giá trị phần tử không khớp kiểu dữ liệu khai báo.
- Thuộc tính có giá trị nằm ngoài enumeration được cho phép.
- Phần tử xuất hiện sai thứ tự theo content model.
- Số lần xuất hiện không thỏa `minOccurs` hoặc `maxOccurs`.

Nếu handler chỉ ghi nhận lỗi rồi trả về, validator có thể tiếp tục và báo thêm lỗi. Vì thế, `validate()` có thể hoàn tất mà không ném exception dù handler đã nhận một hoặc nhiều sự kiện `error()`. Ứng dụng phải kiểm tra danh sách lỗi sau khi validation kết thúc.

### 3.3. Fatal error — lỗi nghiêm trọng

`fatalError()` báo lỗi nghiêm trọng theo quy tắc XML, thường liên quan đến tài liệu không well-formed, chẳng hạn:

- Thẻ mở và thẻ đóng không khớp.
- Cấu trúc lồng nhau không hợp lệ.
- Thuộc tính bị khai báo lặp trên cùng phần tử.
- Tài liệu có cú pháp XML không thể phân tích.

Sau fatal error, ứng dụng phải xem tài liệu là không sử dụng được. Parser có thể dừng ngay hoặc không tiếp tục cung cấp các sự kiện khác. Handler thường ghi nhận rồi ném lại `SAXParseException` để dừng quy trình.

### 3.4. Well-formed và valid là hai điều kiện khác nhau

Một tài liệu cần well-formed trước khi có thể được kiểm tra theo XSD. Sau đó, nó còn phải thỏa các quy tắc schema:

| Tình huống | Kết quả thường thấy |
| --- | --- |
| XML đúng cú pháp, đúng XSD | Không có error/fatal error; có thể có warning |
| XML đúng cú pháp, sai XSD | Một hoặc nhiều `error()` |
| XML sai cú pháp | `fatalError()` và validation thường dừng |
| XSD sai cú pháp hoặc không thể biên dịch | Lỗi phát sinh khi tạo `Schema`, không phải lỗi hợp lệ của tài liệu XML đầu vào |

Không nhầm lỗi biên dịch schema với lỗi validation của instance document. Đây là hai giai đoạn khác nhau và có thể cần hai handler hoặc hai tập chẩn đoán riêng.

## 4. Thông tin vị trí trong SAXParseException

`SAXParseException` cung cấp các thông tin quan trọng:

| Phương thức | Ý nghĩa |
| --- | --- |
| `getMessage()` | Mô tả lỗi |
| `getPublicId()` | Public identifier của nguồn, nếu có |
| `getSystemId()` | System identifier hoặc URI nguồn, nếu có |
| `getLineNumber()` | Số dòng |
| `getColumnNumber()` | Vị trí cột |
| `getException()` | Exception gốc, nếu có |

Dòng và cột giúp chỉ ra vị trí cần sửa trong tệp XML. Tuy nhiên, system ID có thể là `null` nếu nguồn không cung cấp định danh; dòng/cột cũng có thể không khả dụng với một số nguồn hoặc provider.

Ví dụ định dạng thông báo:

```java
private String format(SAXParseException e) {
    String source = e.getSystemId();
    if (source == null) {
        source = "(unknown source)";
    }

    return source
            + ":" + e.getLineNumber()
            + ":" + e.getColumnNumber()
            + " " + e.getMessage();
}
```

Không chỉ ghi `getMessage()` nếu ứng dụng cần người dùng tìm được vị trí lỗi. Đồng thời, tránh ghi nội dung XML nhạy cảm hoặc toàn bộ payload vào log khi không cần thiết.

## 5. Cài đặt ErrorHandler để thu thập chẩn đoán

Một handler có thể giữ riêng danh sách cảnh báo, lỗi và lỗi nghiêm trọng:

```java
import java.util.ArrayList;
import java.util.List;
import org.xml.sax.ErrorHandler;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;

public class CollectingErrorHandler implements ErrorHandler {
    private final List<SAXParseException> warnings =
            new ArrayList<SAXParseException>();
    private final List<SAXParseException> errors =
            new ArrayList<SAXParseException>();
    private final List<SAXParseException> fatalErrors =
            new ArrayList<SAXParseException>();

    public void warning(SAXParseException exception)
            throws SAXException {
        warnings.add(exception);
    }

    public void error(SAXParseException exception)
            throws SAXException {
        errors.add(exception);
    }

    public void fatalError(SAXParseException exception)
            throws SAXException {
        fatalErrors.add(exception);
        throw exception;
    }

    public boolean hasValidationErrors() {
        return !errors.isEmpty() || !fatalErrors.isEmpty();
    }

    public List<SAXParseException> getWarnings() {
        return warnings;
    }

    public List<SAXParseException> getErrors() {
        return errors;
    }

    public List<SAXParseException> getFatalErrors() {
        return fatalErrors;
    }
}
```

Trong ví dụ:

- Warning được ghi nhận và không làm dừng validation.
- Error được ghi nhận và handler cho phép validator tiếp tục nếu có thể.
- Fatal error được ghi nhận rồi ném lại để dừng.

Đây là chính sách **collect-and-reject**: thu thập các lỗi có thể phục hồi, nhưng cuối cùng vẫn từ chối tài liệu nếu danh sách lỗi không rỗng.

Trong ứng dụng production, có thể trả về bản sao hoặc danh sách không sửa được thay vì để caller thay đổi trực tiếp các danh sách nội bộ. Handler trong ví dụ được tạo cho một lần validation; không chia sẻ instance có trạng thái giữa các request đồng thời.

## 6. Gắn ErrorHandler khi biên dịch XSD

`SchemaFactory` biên dịch tài liệu XSD thành `Schema`. Nếu schema có lỗi cú pháp hoặc cấu trúc, lỗi xuất hiện ở giai đoạn này:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

SchemaFactory schemaFactory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

CollectingErrorHandler schemaHandler =
        new CollectingErrorHandler();
schemaFactory.setErrorHandler(schemaHandler);

Schema schema = schemaFactory.newSchema(
        new StreamSource("catalog.xsd"));

if (schemaHandler.hasValidationErrors()) {
    throw new IllegalArgumentException(
            "The XML Schema contains errors");
}
```

Handler ở đây nhận chẩn đoán trong quá trình đọc/biên dịch schema. Nếu schema không thể biên dịch, `newSchema()` có thể ném `SAXException` hoặc exception liên quan; việc ghi nhận callback không thay thế xử lý exception.

Không dùng danh sách lỗi schema để kết luận instance XML sai. Nên tách riêng chẩn đoán của schema và chẩn đoán của từng tài liệu đầu vào.

## 7. Gắn ErrorHandler khi validate tài liệu XML

Sau khi có `Schema`, tạo `Validator` và đăng ký handler riêng cho tài liệu cần kiểm tra:

```java
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Validator;
import java.io.IOException;
import org.xml.sax.SAXException;

Validator validator = schema.newValidator();
CollectingErrorHandler documentHandler =
        new CollectingErrorHandler();

validator.setErrorHandler(documentHandler);

boolean validationInterrupted = false;
try {
    validator.validate(new StreamSource("catalog.xml"));
} catch (SAXException e) {
    validationInterrupted = true;
    System.err.println("Validation stopped: " + e.getMessage());
} catch (IOException e) {
    validationInterrupted = true;
    System.err.println("Could not read XML: " + e.getMessage());
}

if (!documentHandler.getFatalErrors().isEmpty()) {
    System.out.println("Document could not be validated");
} else if (!documentHandler.getErrors().isEmpty()) {
    System.out.println("Document is invalid");
} else if (validationInterrupted) {
    System.out.println("Document could not be validated");
} else {
    System.out.println("Document is valid");
}
```

Ví dụ minh họa luồng điều khiển. Trong ứng dụng thực tế, nên phân loại exception và giữ nguyên chẩn đoán để caller có thể trả kết quả phù hợp. Không nên coi việc `validate()` kết thúc bình thường là bằng chứng duy nhất rằng tài liệu hợp lệ, vì handler có thể đã ghi nhận `error()` nhưng không ném exception.

`Validator.validate()` cũng có thể ném `IOException` khi không đọc được nguồn. Lỗi I/O không phải warning/error/fatalError của nội dung XML; cần xử lý riêng với lỗi parse và lỗi validation.

## 8. Chính sách collect-and-reject và fail-fast

Có hai cách xử lý phổ biến cho callback `error()`:

| Chính sách | Cách triển khai | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| Collect-and-reject | Ghi nhận lỗi rồi trả về | Có thể báo nhiều lỗi trong một lần | Parser/validator phải tiếp tục xử lý; tài liệu cuối cùng vẫn phải bị từ chối |
| Fail-fast | Ghi nhận rồi ném `SAXParseException` | Dừng sớm, giảm công việc sau khi đã biết dữ liệu không hợp lệ | Người dùng chỉ nhận được một phần chẩn đoán |

Nếu chọn collect-and-reject, handler có thể viết:

```java
public void error(SAXParseException exception)
        throws SAXException {
    errors.add(exception);
    // Không throw: cho phép validator tiếp tục nếu có thể.
}
```

Nếu chọn fail-fast:

```java
public void error(SAXParseException exception)
        throws SAXException {
    errors.add(exception);
    throw exception;
}
```

Với `fatalError()`, nên dừng vì tài liệu không well-formed và không thể được tin cậy để đánh giá tiếp. Dù chính sách nào, kết quả cuối phải phản ánh mọi lỗi đã ghi nhận và exception phát sinh.

## 9. Ví dụ phân loại thông báo

Có thể viết một hàm định dạng dùng chung cho cả ba mức:

```java
private void printDiagnostic(
        String severity, SAXParseException exception) {
    String systemId = exception.getSystemId();
    if (systemId == null) {
        systemId = "(unknown source)";
    }

    System.out.println(
            severity
            + " " + systemId
            + ":" + exception.getLineNumber()
            + ":" + exception.getColumnNumber()
            + " " + exception.getMessage());
}

public void warning(SAXParseException exception)
        throws SAXException {
    printDiagnostic("WARNING", exception);
}

public void error(SAXParseException exception)
        throws SAXException {
    printDiagnostic("ERROR", exception);
}

public void fatalError(SAXParseException exception)
        throws SAXException {
    printDiagnostic("FATAL", exception);
    throw exception;
}
```

Không nên chỉ in ra console trong thư viện dùng chung. Tốt hơn là handler thu thập dữ liệu chẩn đoán có cấu trúc, còn tầng giao diện, API hoặc logging quyết định cách hiển thị.

## 10. Parse DOM riêng và đặt ErrorHandler cho parser

Nếu ứng dụng parse XML thành DOM trước rồi mới validate, parser DOM và validator là hai bước riêng:

1. `DocumentBuilder` đọc XML và tạo DOM.
2. `Validator` kiểm tra DOM thông qua `DOMSource`.

Trong trường hợp này, muốn nhận lỗi well-formed ở bước parse, cần đặt `ErrorHandler` trên `DocumentBuilder`:

```java
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.dom.DOMSource;
import org.w3c.dom.Document;

DocumentBuilderFactory dbf =
        DocumentBuilderFactory.newInstance();
dbf.setNamespaceAware(true);

DocumentBuilder builder = dbf.newDocumentBuilder();
CollectingErrorHandler parseHandler =
        new CollectingErrorHandler();
builder.setErrorHandler(parseHandler);

Document document = builder.parse("catalog.xml");

Validator validator = schema.newValidator();
CollectingErrorHandler validationHandler =
        new CollectingErrorHandler();
validator.setErrorHandler(validationHandler);
validator.validate(new DOMSource(document));
```

Nếu `builder.parse()` gặp fatal error và handler ném exception, DOM không được tạo đầy đủ và bước validation không được chạy. Nếu parse hoàn tất, validator có thể tiếp tục kiểm tra DOM theo XSD.

Khi dùng `StreamSource` trực tiếp với `Validator`, validator chịu trách nhiệm đọc nguồn và báo chẩn đoán trong quá trình validation. Khi dùng `DOMSource`, các lỗi parse đã xảy ra trước đó và thuộc handler của parser DOM.

## 11. Phân biệt lỗi XSD với lỗi cú pháp XML

Một ví dụ XML đúng cú pháp nhưng sai schema:

```xml
<catalog>
    <book>
        <title>Reliable Java Services</title>
        <price>not-a-number</price>
    </book>
</catalog>
```

Nếu XSD khai báo `price` là `xs:decimal`, giá trị `not-a-number` là lỗi validation. Validator thường báo `error()` và có thể tiếp tục để tìm lỗi khác.

Một ví dụ XML sai cú pháp:

```xml
<catalog>
    <book>
        <title>Reliable Java Services</book>
    </catalog>
```

Thẻ `title` không được đóng đúng trước `</book>`. Đây là lỗi well-formedness; parser thường báo `fatalError()` và không thể xem tài liệu là một DOM đáng tin cậy.

Không sửa lỗi XSD bằng cách thay đổi cách xử lý fatal error. Hai vấn đề cần được chẩn đoán và khắc phục ở đúng tầng.

## 12. Bảo mật parser và ErrorHandler là hai trách nhiệm riêng

`ErrorHandler` nhận thông báo lỗi. Nó không tự ngăn XML External Entity (XXE), truy cập file ngoài hoặc tải schema từ mạng.

Với XML không tin cậy, phải cấu hình parser và JAXP resource access theo chính sách bảo mật. Trên JDK hiện đại, ví dụ:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory dbf =
        DocumentBuilderFactory.newInstance();
dbf.setNamespaceAware(true);
dbf.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

`XMLConstants.FEATURE_SECURE_PROCESSING` thuộc JAXP từ Java 5. Các thuộc tính `ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` được bổ sung sau Java 5 (Java 7). Nếu cần tương thích Java 5, không thể dùng hai thuộc tính này như API có sẵn; cần áp dụng các feature parser được runtime hỗ trợ và kiểm tra cấu hình thực tế.

Nếu một thiết lập bảo mật bắt buộc không được provider hỗ trợ, ứng dụng nên dừng xử lý thay vì âm thầm tiếp tục với parser không đáp ứng chính sách. Việc ghi nhận `fatalError()` không thay thế hardening parser.

## 13. Xử lý exception và kết quả validation

Không phải mọi lỗi đều đi qua callback theo cùng một cách. Các tình huống có thể phát sinh:

- `SAXParseException` được chuyển đến `warning()`, `error()` hoặc `fatalError()`.
- Handler chủ động ném `SAXException` để yêu cầu dừng.
- `Validator.validate()` ném `SAXException` khi validation không thể tiếp tục hoặc khi handler ném exception.
- `IOException` xảy ra khi nguồn không thể đọc.
- `SchemaFactory.newSchema()` ném exception khi schema không thể biên dịch hoặc không thể tải.

Kết quả nên phân biệt ít nhất:

| Trạng thái | Ý nghĩa |
| --- | --- |
| VALID | Không có error/fatal error và không có exception làm gián đoạn validation |
| INVALID | Có một hoặc nhiều lỗi validation có thể phục hồi |
| NOT_VALIDATED | Validation không hoàn tất do fatal error, I/O hoặc lỗi xử lý |

Warning có thể được đính kèm vào kết quả VALID để người dùng biết. Nếu chính sách sản phẩm coi warning là điều kiện không chấp nhận, hãy thể hiện đó là quy tắc nghiệp vụ riêng, không đổi nghĩa callback SAX.

## 14. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Coi warning là lỗi làm tài liệu invalid | Nhầm mức chẩn đoán với chính sách nghiệp vụ | Ghi warning riêng và quyết định theo quy tắc ứng dụng |
| Ghi nhận `error()` nhưng vẫn báo valid | Handler không ném exception nên validation có thể kết thúc bình thường | Kiểm tra danh sách error sau `validate()` |
| Bỏ qua `fatalError()` | Tài liệu có thể không well-formed | Dừng và đánh dấu NOT_VALIDATED |
| Chỉ catch exception và bỏ qua callback | Có thể mất nhiều lỗi có thể phục hồi | Thu thập lỗi trong handler rồi xử lý exception riêng |
| Dùng chung handler cho schema và mọi tài liệu | Trộn lỗi XSD với lỗi của instance XML | Tạo handler/tập chẩn đoán riêng cho từng giai đoạn |
| Không ghi line/column/systemId | Khó xác định vị trí cần sửa | Lưu thông tin từ `SAXParseException` |
| Nghĩ ErrorHandler chống được XXE | Handler chỉ nhận chẩn đoán | Hardening parser và giới hạn external access |
| Cho parser tiếp tục sau fatal error | DOM/tài liệu có thể không đáng tin cậy | Ném lại exception ở `fatalError()` |
| Coi IOException là lỗi schema | Nhầm lỗi đọc nguồn với lỗi nội dung | Phân loại I/O riêng |
| Chia sẻ handler có danh sách mutable giữa request | Có thể trộn kết quả và tạo race condition | Tạo handler riêng cho từng lần validation |
| Bật thuộc tính Java 7 trong mã phải chạy Java 5 | API chưa có trong Java 5 | Phân biệt rõ phiên bản runtime và cấu hình theo khả năng hỗ trợ |

## 15. Bài tập tự kiểm tra

1. Nêu chữ ký và vai trò của ba phương thức trong `ErrorHandler`.
2. Phân biệt warning, error và fatal error theo SAX.
3. Vì sao một lỗi XSD có thể được báo qua `error()` mà không làm `validate()` ném exception?
4. Vì sao handler thường ném lại exception trong `fatalError()`?
5. Liệt kê thông tin vị trí có thể lấy từ `SAXParseException`.
6. Viết `CollectingErrorHandler` lưu riêng ba loại chẩn đoán.
7. Đăng ký handler cho `SchemaFactory` khi biên dịch XSD.
8. Đăng ký handler cho `Validator` khi kiểm tra một XML.
9. Phân biệt lỗi biên dịch XSD với lỗi validation của XML đầu vào.
10. So sánh collect-and-reject và fail-fast.
11. Khi parse DOM trước, tại sao cần đặt handler trên `DocumentBuilder`?
12. Vì sao ErrorHandler không thay thế cấu hình chống XXE?
13. Phân biệt INVALID với NOT_VALIDATED trong kết quả ứng dụng.
14. Thiết kế kết quả validation có danh sách warning và error để trả về API.

## 16. Nguyên tắc áp dụng trong Java hiện đại

- Đăng ký `ErrorHandler` tường minh cho `SchemaFactory`, `Validator` hoặc parser tương ứng.
- Giữ warning, error và fatal error ở các nhóm riêng.
- Dùng `SAXParseException` để lưu message, system ID, line và column.
- Với error có thể phục hồi, chọn collect-and-reject hoặc fail-fast theo nhu cầu sản phẩm.
- Với fatal error, xem tài liệu là không sử dụng được và dừng xử lý.
- Không kết luận XML valid chỉ vì `validate()` không ném exception; kiểm tra các lỗi handler đã ghi nhận.
- Tách lỗi biên dịch schema, lỗi parse XML, lỗi validation và lỗi I/O.
- Nếu parse DOM trước, đặt handler trên `DocumentBuilder`; nếu validate trực tiếp `StreamSource`, đặt handler trên `Validator`.
- Tạo handler riêng cho từng lần xử lý và không chia sẻ trạng thái mutable giữa các request.
- Hardening parser và giới hạn external resource riêng; ErrorHandler chỉ là kênh chẩn đoán.
- Ghi rõ khác biệt phiên bản: API validation có từ Java 5, còn các thuộc tính external-access phổ biến được bổ sung từ Java 7.

## Tài liệu tham khảo

- [Java SE 25 API – ErrorHandler](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/org/xml/sax/ErrorHandler.html) — hợp đồng warning, error và fatalError.
- [Java SE 25 API – SAXParseException](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/org/xml/sax/SAXParseException.html) — thông tin vị trí và nguồn của lỗi parse.
- [Java SE 25 API – SchemaFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/SchemaFactory.html) — biên dịch XML Schema và cài đặt ErrorHandler.
- [Java SE 25 API – Validator](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/Validator.html) — validate tài liệu và nhận chẩn đoán.
- [Java SE 25 API – DocumentBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/parsers/DocumentBuilder.html) — parse DOM và cấu hình ErrorHandler.
- [W3C XML 1.0](https://www.w3.org/TR/xml/) — well-formedness và định nghĩa fatal error.
- [W3C XML Schema 1.1](https://www.w3.org/TR/xmlschema11-1/) — cấu trúc schema và validity constraints.
