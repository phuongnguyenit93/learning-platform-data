# XPathExpressionException và lỗi đánh giá

## 1. Vì sao cần phân loại lỗi XPath?

JAXP XPath giúp ứng dụng chọn node và tính giá trị từ XML. Khi expression sai cú pháp, namespace không được ánh xạ, biến không có giá trị, kiểu kết quả không phù hợp hoặc XML đầu vào không hợp lệ, quá trình đánh giá có thể thất bại.

API `javax.xml.xpath` được đưa vào JAXP từ Java 5 và chuẩn JAXP này đánh giá XPath 1.0. Các exception trong bài vẫn là một phần của API hiện hành; ví dụ dùng cú pháp tương thích Java 5, đồng thời ghi chú riêng các cấu hình parser có mốc phiên bản mới hơn.

Java biểu diễn phần lớn lỗi compile/evaluate XPath bằng `XPathExpressionException`. Tuy nhiên, không phải mọi tình huống không có kết quả đều là exception. Một truy vấn hợp lệ có thể trả NodeList rỗng, Node null, chuỗi rỗng hoặc Boolean false.

Ứng dụng cần phân biệt:

- Expression không hợp lệ hoặc không thể đánh giá.
- XML không parse được.
- Provider XPath không khởi tạo hoặc cấu hình được.
- Expression chạy thành công nhưng không tìm thấy node.
- Expression trả kiểu khác với kiểu ứng dụng yêu cầu.
- Lỗi trong extension function hoặc resolver.

Nếu gom mọi trường hợp thành “không tìm thấy dữ liệu”, ứng dụng có thể che giấu lỗi cấu hình, lỗi bảo mật hoặc lỗi dữ liệu.

## 2. XPathExpressionException là gì?

`javax.xml.xpath.XPathExpressionException` là checked exception của JAXP, dùng khi một XPath expression không thể được compile hoặc evaluate theo API.

Các thao tác thường có thể ném exception này:

- `XPath.compile(String)`.
- `XPath.evaluate(String, Object, QName)`.
- `XPath.evaluate(String, InputSource, QName)`.
- `XPathExpression.evaluate(Object, QName)`.
- `XPathExpression.evaluate(InputSource, QName)`.

Lớp này kế thừa `XPathException`, cuối cùng là `Exception`. Vì là checked exception, code phải bắt hoặc khai báo throws.

~~~java
try {
    XPathExpression expression = xpath.compile("/catalog/book[");
} catch (XPathExpressionException e) {
    // Expression không thể được compile.
    System.err.println(e.getMessage());
}
~~~

Không bắt exception rồi âm thầm trả về kết quả rỗng. Lỗi compile là lỗi expression/configuration và cần được xử lý riêng với tình huống không có node phù hợp.

## 3. Compile-time failure và evaluation-time failure

Có thể chia lỗi theo giai đoạn:

| Giai đoạn | Ví dụ | Hành động phù hợp |
| --- | --- | --- |
| Tạo XPath engine | Không tìm được provider hoặc provider không khởi tạo | Kiểm tra runtime/deployment |
| Cấu hình XPath | Feature hoặc resolver không được hỗ trợ | Kiểm tra cấu hình/provider |
| Compile expression | Cú pháp XPath sai, prefix không hợp lệ | Sửa expression hoặc cấu hình namespace |
| Evaluate expression | Biến/hàm không resolve, lỗi chuyển kiểu | Kiểm tra context và resolver |
| Parse XML đầu vào | XML malformed hoặc I/O lỗi | Xử lý lỗi nguồn dữ liệu |
| Xử lý kết quả | Caller cast sai hoặc giả định có node | Kiểm tra QName và kết quả rỗng |

Compile expression trước khi xử lý request giúp phát hiện sớm lỗi cú pháp. Tuy nhiên, compile thành công không bảo đảm mọi lần evaluate đều thành công: context, resolver, dữ liệu và kiểu kết quả vẫn có thể gây lỗi ở runtime.

Một số provider có thể phát hiện một số vấn đề ở giai đoạn khác nhau. Không phụ thuộc vào việc mọi lỗi namespace hoặc resolver nhất thiết xảy ra ở đúng một giai đoạn; hãy xử lý exception ở cả compile và evaluate.

## 4. Lỗi cú pháp expression

Expression XPath sai cú pháp thường bị phát hiện khi gọi `compile`:

~~~java
XPath xpath = XPathFactory.newInstance().newXPath();

try {
    xpath.compile("/catalog/book[");
} catch (XPathExpressionException e) {
    reportInvalidConfiguration("catalog-books", e);
}
~~~

Các lỗi thường gặp:

- Thiếu dấu ngoặc đóng.
- Predicate không hoàn chỉnh.
- Dùng toán tử sai vị trí.
- Literal string không đóng dấu nháy.
- Viết sai tên hàm hoặc cú pháp location path.
- Dùng cú pháp XPath 2.0+ trên engine JAXP XPath 1.0.

Không xây dựng expression bằng cách nối trực tiếp dữ liệu người dùng. Dùng biến XPath để truyền giá trị; cách này tránh lỗi quoting và giảm nguy cơ thay đổi cấu trúc expression.

## 5. Compile một lần để fail fast

Expression cố định nên được compile khi ứng dụng khởi tạo hoặc khi nạp cấu hình:

~~~java
private static XPathExpression compileBooks(XPath xpath)
        throws XPathExpressionException {
    return xpath.compile("/catalog/book[@active='true']");
}
~~~

Nếu compile thất bại, ứng dụng có thể từ chối khởi động hoặc đánh dấu cấu hình không hợp lệ thay vì đợi đến khi request đầu tiên chạy mới phát hiện lỗi.

Đối với expression do người dùng hoặc tenant cấu hình, không nên compile rồi thực thi mà thiếu kiểm soát. Cần giới hạn độ phức tạp, namespace, extension function và quyền truy cập dữ liệu; không coi compile thành công là kiểm tra an toàn.

## 6. Lỗi khi evaluate expression

Một expression hợp lệ vẫn có thể thất bại khi evaluate vì context hoặc dữ liệu runtime:

~~~java
try {
    NodeList nodes = (NodeList) expression.evaluate(
            document, XPathConstants.NODESET);
    process(nodes);
} catch (XPathExpressionException e) {
    handleEvaluationFailure(e);
}
~~~

Các nguyên nhân có thể gồm:

- Biến được tham chiếu nhưng resolver không cung cấp giá trị.
- Hàm mở rộng không tồn tại hoặc thực thi thất bại.
- Kiểu kết quả không thể chuyển sang QName mà caller yêu cầu.
- Provider không thể thực hiện một thao tác trong expression.
- Context object hoặc nguồn đầu vào không phù hợp với implementation.

Không giả định mọi lỗi evaluate đều là XML malformed. Phân loại theo giai đoạn và exception cause để xác định nơi cần sửa.

## 7. Không tìm thấy node không phải lỗi XPath

Expression hợp lệ có thể không khớp node nào. Với kết quả kiểu NODESET, đây là NodeList rỗng; với NODE, kết quả là null.

~~~java
NodeList nodes = (NodeList) xpath.evaluate(
        "/catalog/book[@id='missing']",
        document,
        XPathConstants.NODESET);

if (nodes.getLength() == 0) {
    // Truy vấn thành công nhưng không có node phù hợp.
}
~~~

Đây là kết quả hợp lệ, không phải `XPathExpressionException`. Tương tự, expression boolean có thể trả false; expression string có thể trả chuỗi rỗng.

Thiết kế API cần quyết định rõ “không có kết quả” là trạng thái nghiệp vụ bình thường hay vi phạm yêu cầu. Không chuyển một NodeList rỗng thành lỗi kỹ thuật nếu hợp đồng cho phép không có dữ liệu.

## 8. Phân biệt NODE null và NODESET rỗng

Hai QName thường dùng có kết quả khác nhau:

| Return type | Không có node phù hợp |
| --- | --- |
| `XPathConstants.NODE` | `null` |
| `XPathConstants.NODESET` | NodeList có `getLength() == 0` |

~~~java
Node one = (Node) xpath.evaluate(
        "/catalog/book[@id='missing']",
        document,
        XPathConstants.NODE);

NodeList many = (NodeList) xpath.evaluate(
        "/catalog/book[@id='missing']",
        document,
        XPathConstants.NODESET);

System.out.println(one == null);       // true
System.out.println(many.getLength());  // 0
~~~

Không gọi `getNodeName()` trên kết quả NODE trước khi kiểm tra null. Không truy cập `item(0)` mà chưa kiểm tra NodeList có phần tử.

Các kiểm tra này là xử lý kết quả bình thường, không phải bắt exception.

## 9. Sai kiểu kết quả là lỗi đánh giá

JAXP dùng `XPathConstants` để yêu cầu kiểu kết quả. Ví dụ expression `count(...)` trả number, nhưng nếu caller yêu cầu NODESET thì không thể chuyển đổi theo yêu cầu đó.

~~~java
try {
    NodeList result = (NodeList) xpath.evaluate(
            "count(/catalog/book)",
            document,
            XPathConstants.NODESET);
} catch (XPathExpressionException e) {
    // Kiểu kết quả không phù hợp với expression.
}
~~~

Các kiểu chuẩn:

| Hằng | Kiểu Java |
| --- | --- |
| `XPathConstants.NODE` | `Node` |
| `XPathConstants.NODESET` | `NodeList` |
| `XPathConstants.STRING` | `String` |
| `XPathConstants.NUMBER` | `Double` |
| `XPathConstants.BOOLEAN` | `Boolean` |

Chọn QName theo giá trị XPath 1.0 mà expression thực sự trả về. Không dựa vào cast Java để biến Node thành NodeList hoặc Double thành String; yêu cầu conversion đúng ngay tại API.

## 10. XPath 1.0 conversion có thể trả NaN hoặc chuỗi rỗng

Một số kết quả không phải exception:

- `number('abc')` trả NaN theo quy tắc XPath 1.0.
- `string(/catalog/missing)` có thể trả chuỗi rỗng.
- `boolean(/catalog/missing)` trả false.
- `count(/catalog/missing)` trả 0.

~~~java
Double number = (Double) xpath.evaluate(
        "number('abc')", document, XPathConstants.NUMBER);
String text = (String) xpath.evaluate(
        "string(/catalog/missing)", document, XPathConstants.STRING);
Boolean present = (Boolean) xpath.evaluate(
        "boolean(/catalog/missing)", document, XPathConstants.BOOLEAN);

System.out.println(number);  // NaN
System.out.println(text);    // chuỗi rỗng
System.out.println(present); // false
~~~

Ứng dụng phải kiểm tra NaN nếu số được dùng trong phép tính hoặc quyết định nghiệp vụ. Không coi NaN là exception tự động và cũng không mặc định đổi nó thành 0.

## 11. Biến XPath không resolve được

Nếu expression dùng biến như `$id`, ứng dụng cần cấu hình `XPathVariableResolver`. Resolver phải trả về một giá trị phù hợp; nếu trả null cho biến không biết, XPath processor sẽ báo lỗi đánh giá theo hợp đồng JAXP.

~~~java
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("id".equals(name.getLocalPart())
                && name.getNamespaceURI().length() == 0) {
            return requestedId;
        }
        return null;
    }
});
~~~

Các giá trị biến phổ biến gồm String, Boolean, Double, Node và NodeList. Chọn kiểu theo semantics expression.

Không trả null để biểu diễn “không có dữ liệu” nếu expression cần một giá trị biến. Hãy định nghĩa rõ hành vi: từ chối request, cung cấp giá trị mặc định hợp lệ hoặc thiết kế expression không tham chiếu biến trong trường hợp đó.

## 12. Hàm mở rộng và XPathFunctionException

JAXP cho phép đăng ký `XPathFunctionResolver`. Resolver trả về một `XPathFunction` cho QName và arity. Hàm có thể ném `XPathFunctionException` nếu không thể thực thi.

~~~java
XPathFunction function = new XPathFunction() {
    public Object evaluate(List args) throws XPathFunctionException {
        if (args.size() != 1) {
            throw new XPathFunctionException("Expected one argument");
        }
        return args.get(0).toString().trim();
    }
};
~~~

Đăng ký function bằng resolver trước khi compile/evaluate expression có gọi hàm đó:

~~~java
final XPathFunction trimFunction = function;
xpath.setXPathFunctionResolver(new XPathFunctionResolver() {
    public XPathFunction resolveFunction(QName name, int arity) {
        if ("urn:app".equals(name.getNamespaceURI())
                && "trim".equals(name.getLocalPart())
                && arity == 1) {
            return trimFunction;
        }
        return null;
    }
});
~~~

Expression cần gọi hàm với prefix được ánh xạ tới `urn:app`, ví dụ `app:trim($value)`. Resolver chỉ cấp hàm đúng namespace, local name và arity đã cho phép.

Nếu resolver không cung cấp function được yêu cầu, XPath processor có thể báo `XPathExpressionException`. Nếu function được gọi nhưng xử lý thất bại, `XPathFunctionException` cung cấp cách báo lỗi theo API.

Extension function làm tăng khả năng và bề mặt tấn công. Không cho expression không tin cậy gọi tùy ý chức năng hệ thống, file, mạng hoặc truy cập dữ liệu ngoài phạm vi.

## 13. Lỗi từ function resolver và variable resolver

Resolver là callback do ứng dụng triển khai. Chúng có thể gặp lỗi do cấu hình, dữ liệu hoặc code nội bộ.

Quy tắc thực tế:

- Trả đúng kiểu giá trị mà expression mong đợi.
- Không dùng null như một giá trị mặc định mơ hồ.
- Ném lỗi có thông điệp rõ khi không thể resolve.
- Không để resolver thực hiện side effect không cần thiết.
- Giới hạn namespace và tên hàm/biến được phép.
- Không log secret hoặc toàn bộ XML đầu vào trong exception message.

Nếu resolver ném RuntimeException, cách provider truyền lỗi ra ngoài có thể phụ thuộc implementation và điểm gọi. Không dựa vào một kiểu wrapping duy nhất; giữ nguyên cause khi chuyển lỗi qua lớp ứng dụng và kiểm tra trên provider mục tiêu.

## 14. Lỗi parse XML khác lỗi XPath expression

XML phải well-formed trước khi XPath có thể đánh giá trên cây dữ liệu. Nếu ứng dụng tự parse DOM, các exception thường gặp:

| Exception | Ý nghĩa |
| --- | --- |
| `ParserConfigurationException` | Không tạo được parser với cấu hình yêu cầu |
| `SAXException` | XML malformed hoặc parser gặp lỗi XML |
| `IOException` | Đọc nguồn XML thất bại |
| `XPathExpressionException` | Compile/evaluate XPath thất bại |

~~~java
Document document;
try {
    DocumentBuilder builder = factory.newDocumentBuilder();
    document = builder.parse(inputStream);
} catch (ParserConfigurationException e) {
    throw new IllegalStateException("Parser configuration failed", e);
} catch (SAXException e) {
    throw new IllegalArgumentException("Invalid XML input", e);
} catch (IOException e) {
    throw new IllegalStateException("Cannot read XML input", e);
}

NodeList nodes = (NodeList) xpath.evaluate(
        "/catalog/book", document, XPathConstants.NODESET);
~~~

Nếu dùng overload `evaluate(InputSource, ...)`, implementation chịu trách nhiệm parse nguồn và có thể biểu diễn lỗi qua `XPathExpressionException`. Nếu cần phân loại lỗi parse độc lập, parse tường minh bằng DocumentBuilder trước rồi mới evaluate.

## 15. Lỗi khởi tạo XPathFactory và cấu hình provider

`XPathFactory.newInstance()` tìm provider XPath phù hợp. Nếu provider không tồn tại hoặc không thể khởi tạo, API có thể ném `XPathFactoryConfigurationException`.

~~~java
XPathFactory factory;

try {
    factory = XPathFactory.newInstance();
} catch (XPathFactoryConfigurationException e) {
    throw new IllegalStateException(
            "No usable XPath provider is available", e);
}
~~~

Lỗi này khác với expression sai cú pháp. Nó thường liên quan deployment, classpath, service provider hoặc cấu hình runtime.

Nếu ứng dụng chọn provider cụ thể, kiểm tra dependency và classloader trên môi trường production. Không bắt lỗi rồi âm thầm chuyển sang parser/provider khác nếu thay đổi đó có thể ảnh hưởng bảo mật hoặc semantics.

## 16. Secure processing và lỗi cấu hình bảo mật

JAXP XPathFactory có thể được cấu hình feature secure processing:

~~~java
XPathFactory factory = XPathFactory.newInstance();

try {
    factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
} catch (XPathFactoryConfigurationException e) {
    throw new IllegalStateException(
            "XPath secure processing is unavailable", e);
}
~~~

Đây là cấu hình của XPath processor. Nó không thay thế cấu hình bảo mật XML parser. Nếu ứng dụng parse XML không tin cậy, cần cấu hình DocumentBuilderFactory/SAX parser để chặn external entities và external DTD theo chính sách.

Nếu feature bảo mật bắt buộc không được hỗ trợ, không bỏ qua exception rồi tiếp tục xử lý dữ liệu không tin cậy như thể đã an toàn. Fail closed hoặc chọn provider đã được kiểm chứng.

## 17. Phân tích cause và thông điệp exception

Khi bắt `XPathExpressionException`, hãy ghi nhận:

- Tên expression logic hoặc mã cấu hình.
- Giai đoạn compile/evaluate.
- Loại context (Document hay Element) nếu không chứa dữ liệu nhạy cảm.
- Provider/runtime version khi cần chẩn đoán.
- Exception cause và stack trace ở nơi log nội bộ phù hợp.

`getCause()` được kế thừa từ `Throwable`; giá trị có thể là null nếu provider không gắn cause. Khi có cause, giữ nó khi bọc exception để không mất thông tin gốc:

~~~java
catch (XPathExpressionException e) {
    Throwable cause = e.getCause();
    if (cause != null) {
        logger.error("Underlying XPath failure", cause);
    } else {
        logger.error("XPath failure without nested cause", e);
    }
    throw new DataAccessException("Cannot evaluate XML query", e);
}
~~~

~~~java
try {
    NodeList nodes = (NodeList) expression.evaluate(
            document, XPathConstants.NODESET);
    return nodes;
} catch (XPathExpressionException e) {
    logger.error("XPath evaluation failed for expressionId=books-by-id", e);
    throw new DataAccessException(
            "Cannot evaluate configured XML query", e);
}
~~~

Ví dụ dùng logger và DataAccessException như kiểu của ứng dụng; chúng không thuộc JAXP. Khi tạo exception ở tầng nghiệp vụ, truyền cause để không mất thông tin gốc.

Tránh log trực tiếp expression có chứa dữ liệu tenant hoặc giá trị nhạy cảm được nối vào chuỗi. Cách tốt hơn là expression cố định cộng variable resolver, log mã expression và metadata đã được phép.

## 18. Phân biệt exception với lỗi lập trình

Không phải mọi lỗi đều là `XPathExpressionException`:

- `NullPointerException` có thể xuất hiện khi code truyền null hoặc dùng kết quả null không kiểm tra.
- `ClassCastException` có thể xuất hiện khi caller cast sai kiểu trả về.
- `IllegalArgumentException` có thể xuất hiện với argument không hợp lệ theo API.
- `ParserConfigurationException`, `SAXException`, `IOException` thuộc bước tạo/parser XML.
- `XPathExpressionException` thuộc compile/evaluate XPath.

Không bắt `Exception` rộng ở mọi nơi rồi trả về empty list. Làm vậy biến lỗi lập trình, lỗi parser và lỗi XPath thành một kết quả nghiệp vụ giả.

Bắt exception gần nơi có đủ thông tin để xử lý; ở tầng cao hơn, chuyển thành lỗi domain có cause và thông điệp phù hợp.

## 19. XPath và thread-safety khi tái sử dụng

JAXP không bảo đảm `XPath` và `XPathExpression` thread-safe hoặc reentrant. Chia sẻ cùng một instance giữa nhiều request đồng thời có thể tạo hành vi không được bảo đảm, nhất là khi resolver hoặc namespace context có trạng thái.

Các lựa chọn:

- Tạo XPath/XPathExpression riêng theo thread hoặc request.
- Giữ expression bất biến nhưng dùng instance riêng nếu implementation không cam kết an toàn.
- Đồng bộ hóa quyền truy cập nếu bắt buộc chia sẻ.
- Không thay resolver/context trong khi expression đang được sử dụng.

Lỗi do truy cập đồng thời có thể không xuất hiện như XPathExpressionException; có thể là race, kết quả không ổn định hoặc lỗi từ implementation. Thiết kế vòng đời object an toàn thay vì chỉ bắt exception để chữa triệu chứng.

## 20. Mẫu xử lý lỗi theo giai đoạn

Một cấu trúc đơn giản tách compile, parse và evaluate:

~~~java
XPathExpression expression;
try {
    expression = xpath.compile("/catalog/book[@id = $id]");
} catch (XPathExpressionException e) {
    throw new IllegalStateException("Invalid XPath configuration", e);
}

Document document;
try {
    document = builder.parse(inputStream);
} catch (SAXException e) {
    throw new IllegalArgumentException("Malformed XML", e);
} catch (IOException e) {
    throw new IllegalStateException("XML input unavailable", e);
}

try {
    NodeList result = (NodeList) expression.evaluate(
            document, XPathConstants.NODESET);
    if (result.getLength() == 0) {
        return Collections.emptyList();
    }
    return mapNodes(result);
} catch (XPathExpressionException e) {
    throw new IllegalStateException("XPath evaluation failed", e);
}
~~~

Ví dụ là skeleton để minh họa ranh giới exception; `builder`, `xpath`, `mapNodes` và các exception domain thuộc ứng dụng. Trong code thật, cần quản lý đóng stream và kiểm tra lỗi parse/configuration đầy đủ.

Điểm quan trọng: XML malformed được phân loại riêng; expression compile/evaluate được phân loại riêng; kết quả rỗng vẫn là thành công nếu nghiệp vụ cho phép.

## 21. Kiểm thử lỗi XPath có chủ đích

Bộ test nên bao gồm:

| Tình huống | Kỳ vọng |
| --- | --- |
| Expression sai cú pháp | Compile/evaluate báo XPathExpressionException |
| Prefix namespace chưa được ánh xạ | Không đánh giá được hoặc không khớp theo cấu hình; kiểm tra provider |
| Biến không resolve | XPathExpressionException |
| Extension function không có | Lỗi resolve/evaluate |
| Function ném XPathFunctionException | Lỗi đánh giá được giữ cause |
| XML malformed khi parse DOM | SAXException |
| Nguồn XML không đọc được | IOException |
| NODE không có kết quả | null, không phải exception |
| NODESET không có kết quả | NodeList rỗng, không phải exception |
| NUMBER nhận NaN | Thành công về kiểu; ứng dụng kiểm tra NaN |
| Yêu cầu NODESET cho biểu thức number | Lỗi chuyển kiểu XPath |
| Provider/feature không hỗ trợ | XPathFactoryConfigurationException hoặc lỗi cấu hình tương ứng |

Không viết test chỉ kiểm tra “có exception”. Hãy xác minh đúng giai đoạn, loại exception, cause và trạng thái tài nguyên sau lỗi.

## 22. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi NodeList rỗng là exception | Báo lỗi sai cho truy vấn hợp lệ | Kiểm tra getLength riêng |
| Bắt XPathExpressionException rồi trả empty list | Che giấu lỗi cấu hình/runtime | Chuyển lỗi có cause |
| Chỉ compile mà không test evaluate | Bỏ sót lỗi biến/context/kiểu kết quả | Test cả hai giai đoạn |
| Ghép user input vào expression | Lỗi quoting hoặc XPath injection | Dùng XPathVariableResolver |
| Trả null cho biến chưa biết | Processor báo lỗi khi evaluate | Xác thực biến và trả giá trị có chủ đích |
| Yêu cầu NODESET cho expression number | Lỗi chuyển kiểu | Dùng XPathConstants.NUMBER |
| Nhầm SAXException với XPathExpressionException | Phân loại sai tầng lỗi | Parse DOM riêng khi cần phân loại |
| Bỏ qua lỗi secure-processing | Tiếp tục xử lý XML không tin cậy không an toàn | Fail closed |
| Log toàn bộ XML hoặc expression chứa secret | Rò rỉ dữ liệu nhạy cảm | Log expression ID và cause đã kiểm soát |
| Chia sẻ XPathExpression giữa thread | Race hoặc kết quả không xác định | Instance riêng hoặc đồng bộ hóa |
| Bắt Exception tổng quát | Che giấu lỗi lập trình | Bắt đúng exception theo giai đoạn |
| Coi NaN là exception XPath | Sai semantics XPath 1.0 | Kiểm tra giá trị NUMBER sau evaluate |

## 23. Bài tập thực hành

**Bài tập 1 — Lỗi cú pháp.** Compile expression thiếu dấu ngoặc. Bắt XPathExpressionException, ghi nhận giai đoạn và cause.

**Bài tập 2 — Empty result.** Evaluate NODE và NODESET với ID không tồn tại. Chứng minh null/NodeList rỗng là kết quả thành công.

**Bài tập 3 — Sai kiểu.** Evaluate `count(/catalog/book)` bằng NODESET rồi bằng NUMBER. So sánh kết quả và exception.

**Bài tập 4 — Biến chưa resolve.** Dùng XPathVariableResolver trả null cho một biến. Kiểm tra lỗi evaluate và sửa resolver để trả String hợp lệ.

**Bài tập 5 — Function lỗi.** Đăng ký XPathFunction ném XPathFunctionException. Kiểm tra cách lỗi được truyền qua provider mục tiêu và giữ cause.

**Bài tập 6 — XML malformed.** Parse tài liệu XML thiếu closing tag bằng DocumentBuilder. Phân biệt SAXException với XPathExpressionException.

**Bài tập 7 — Provider/feature.** Cấu hình secure processing cho XPathFactory và parser. Mô phỏng feature không hỗ trợ; xác định policy fail closed.

**Bài tập 8 — Thread safety.** Tạo nhiều request dùng chung XPathExpression và so sánh với instance riêng. Không giả định kết quả an toàn nếu implementation không cam kết.

**Bài tập 9 — Error contract.** Thiết kế lớp repository phân biệt malformed XML, XPath configuration error, evaluation error và no-match. Đảm bảo lỗi kỹ thuật không bị chuyển thành empty result.

## 24. Ghi nhớ

- `XPathExpressionException` là checked exception cho lỗi compile/evaluate XPath trong JAXP.
- Compile expression sớm để phát hiện lỗi cấu hình; evaluate vẫn có thể lỗi do context, biến, function hoặc kiểu kết quả.
- Không có node phù hợp thường trả NODE null hoặc NODESET rỗng; đây không phải exception.
- XPath 1.0 có thể trả NaN, chuỗi rỗng hoặc false một cách hợp lệ; ứng dụng kiểm tra semantics sau evaluate.
- Dùng XPathConstants khớp với kiểu kết quả thực tế; không dựa vào cast Java để đổi kiểu.
- Variable/function resolver cần có hợp đồng rõ; lỗi extension function có thể dùng XPathFunctionException.
- Parse XML và evaluate XPath là hai giai đoạn; SAXException/IOException khác XPathExpressionException.
- Provider hoặc feature configuration có thể thất bại bằng XPathFactoryConfigurationException; không âm thầm bỏ qua bảo mật.
- Ghi nhận cause và giai đoạn lỗi; tránh log XML hoặc expression chứa dữ liệu nhạy cảm.
- Không giả định XPath/XPathExpression thread-safe; quản lý instance riêng hoặc đồng bộ hóa.
- Không bắt lỗi kỹ thuật rồi trả kết quả rỗng; phân biệt lỗi với no-match.
- JAXP XPath 1.0 và các exception trên vẫn áp dụng trong Java hiện đại; không cần dùng API legacy để xử lý chúng.

