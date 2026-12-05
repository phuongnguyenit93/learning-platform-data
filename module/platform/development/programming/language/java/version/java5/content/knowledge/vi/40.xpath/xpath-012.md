# Hàm mở rộng qua XPathFunctionResolver

## 1. Khi nào cần hàm mở rộng XPath?

XPath 1.0 có các hàm chuẩn như `string()`, `contains()`, `starts-with()`, `normalize-space()` và `count()`. Khi ứng dụng cần một phép biến đổi riêng của miền nghiệp vụ, chẳng hạn chuẩn hóa mã sản phẩm hoặc kiểm tra định dạng nội bộ, có thể đăng ký hàm Java để biểu thức XPath gọi.

JAXP cung cấp hai interface:

- `XPathFunctionResolver` tìm hàm theo tên đầy đủ và số lượng tham số.
- `XPathFunction` thực thi hàm với danh sách đối số và trả kết quả.

Hai API thuộc `javax.xml.xpath` và có từ Java 5. Chúng vẫn là API chuẩn trong JDK hiện đại.

Sau bài học, bạn có thể đăng ký hàm mở rộng, ánh xạ QName và namespace, kiểm tra arity và kiểu đối số, trả kiểu dữ liệu phù hợp, đồng thời kiểm soát rủi ro khi biểu thức XPath có thể gọi mã Java.

## 2. Hai interface và trách nhiệm

`XPathFunctionResolver` là bộ tra cứu:

```java
public interface XPathFunctionResolver {
    XPathFunction resolveFunction(QName functionName, int arity);
}
```

`XPathFunction` đại diện cho phần thực thi:

```java
public interface XPathFunction {
    Object evaluate(List<?> args) throws XPathFunctionException;
}
```

Resolver chỉ chọn implementation. Đối tượng function mới kiểm tra đối số và chạy logic nghiệp vụ.

```text
XPath expression: ext:canonical-code(string(@code))
                 |
                 v
resolveFunction(QName, arity)
                 |
          +------+------+
          |             |
       function        null
          |
          v
   evaluate(args)
          |
          v
    XPath value
```

## 3. QName và arity xác định hàm

Hàm mở rộng được nhận diện bằng:

- **QName**: namespace URI và local name.
- **Arity**: số lượng đối số.

Với biểu thức `ext:canonical-code(string(@code))`, prefix là `ext`, local name là `canonical-code` và arity bằng 1.

```java
QName functionName = new QName(
        "urn:example:functions",
        "canonical-code");
```

QName không cần lưu prefix. Resolver nhận tên đã mở rộng thành namespace URI và local name. Hai prefix khác nhau nhưng cùng ánh xạ một URI vẫn xác định cùng một hàm nếu local name và arity giống nhau.

### 3.1. Chỉ hàm có prefix tường minh mới được resolver xử lý

Resolver dùng cho hàm mở rộng trong namespace khác, được gọi bằng prefix. Nó không thay thế hoặc ghi đè hàm XPath chuẩn:

| Lời gọi | Resolver xử lý? |
| --- | --- |
| `contains(title, 'Java')` | Không, đây là hàm chuẩn |
| `string(@code)` | Không, đây là hàm chuẩn |
| `ext:canonical-code(@code)` | Có thể, nếu QName và arity được đăng ký |
| `canonical-code(@code)` | Không có prefix namespace |

Không thể dùng `XPathFunctionResolver` để thêm hàm vào cùng namespace của các hàm built-in XPath 1.0.

## 4. NamespaceContext và function resolver phối hợp

Prefix trong biểu thức cần được ánh xạ bằng `NamespaceContext`:

```java
final String FUNCTION_NS = "urn:example:functions";

NamespaceContext namespaces = new NamespaceContext() {
    public String getNamespaceURI(String prefix) {
        if ("ext".equals(prefix)) {
            return FUNCTION_NS;
        }
        if ("xml".equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }
        return XMLConstants.NULL_NS_URI;
    }

    public String getPrefix(String namespaceURI) {
        if (FUNCTION_NS.equals(namespaceURI)) {
            return "ext";
        }
        if (XMLConstants.XML_NS_URI.equals(namespaceURI)) {
            return XMLConstants.XML_NS_PREFIX;
        }
        return null;
    }

    public Iterator<String> getPrefixes(String namespaceURI) {
        String prefix = getPrefix(namespaceURI);
        if (prefix == null) {
            return Collections.<String>emptyList().iterator();
        }
        return Collections.singleton(prefix).iterator();
    }
};
```

Prefix trong XPath do ứng dụng chọn, không cần xuất hiện trong tài liệu XML. Namespace của hàm mở rộng cũng độc lập với namespace của phần tử XML.

Thiết lập resolver:

```java
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(namespaces);
xpath.setXPathFunctionResolver(functionResolver);
```

Nên cấu hình namespace context và function resolver trước khi compile hoặc evaluate biểu thức.

## 5. Đăng ký một hàm chuẩn hóa mã

Giả sử XML có mã sản phẩm chứa khoảng trắng:

```xml
<catalog>
    <book code=" bk-001 ">
        <title>Reliable Java Services</title>
    </book>
    <book code="BK-002">
        <title>XML Processing</title>
    </book>
</catalog>
```

Ứng dụng muốn bỏ khoảng trắng đầu/cuối và chuyển mã thành chữ hoa. Ta đăng ký hàm `ext:canonical-code()`:

```java
import java.util.List;
import java.util.Locale;
import javax.xml.namespace.QName;
import javax.xml.xpath.XPathFunction;
import javax.xml.xpath.XPathFunctionException;
import javax.xml.xpath.XPathFunctionResolver;

final QName CANONICAL_CODE = new QName(
        "urn:example:functions", "canonical-code");

XPathFunctionResolver resolver =
        new XPathFunctionResolver() {
            public XPathFunction resolveFunction(
                    QName name, int arity) {
                if (CANONICAL_CODE.equals(name) && arity == 1) {
                    return new XPathFunction() {
                        public Object evaluate(List<?> args)
                                throws XPathFunctionException {
                            if (args == null || args.size() != 1) {
                                throw new XPathFunctionException(
                                        "canonical-code expects one argument");
                            }
                            Object value = args.get(0);
                            if (!(value instanceof String)) {
                                throw new XPathFunctionException(
                                        "canonical-code expects a string");
                            }
                            String code = (String) value;
                            return code.trim().toUpperCase(Locale.ROOT);
                        }
                    };
                }
                return null;
            }
        };
```

Resolver chỉ trả về function khi QName và arity khớp. Hàm kiểm tra số lượng và kiểu đối số trước khi thực thi. `Locale.ROOT` giúp quy tắc chuyển chữ không phụ thuộc locale mặc định của máy; với mã định danh ASCII, cũng nên xác thực ký tự theo đặc tả mã.

## 6. Gọi hàm trong biểu thức XPath

Sau khi cấu hình namespace context và resolver:

```java
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(namespaces);
xpath.setXPathFunctionResolver(resolver);

XPathExpression expression = xpath.compile(
        "/catalog/book[ext:canonical-code(string(@code))"
        + " = 'BK-001']/title");

String title = expression.evaluate(document);
System.out.println(title);
```

Với phần tử đầu tiên, `string(@code)` chuyển thuộc tính thành XPath string. Hàm chuẩn hóa thành `BK-001`, sau đó predicate giữ lại cuốn sách phù hợp.

Nếu không có phần tử phù hợp, overload `evaluate()` trả String cho kết quả chuỗi rỗng. Nếu cần phân biệt rõ không có node, hãy yêu cầu `XPathConstants.NODE` và kiểm tra `null`.

## 7. Kiểu dữ liệu đối số và kết quả

`XPathFunction.evaluate()` nhận đối số trong một `List<?>`. Mỗi phần tử tương ứng một đối số theo đúng thứ tự xuất hiện trong biểu thức.

Với JDK XPath engine và XPath 1.0, các kiểu thường gặp:

| Giá trị XPath | Dạng Java thường gặp |
| --- | --- |
| Boolean | `Boolean` |
| Number | `Double` |
| String | `String` |
| Node-set | `NodeList` |

JAXP được thiết kế độc lập với object model; cách chuyển đổi chi tiết có thể phụ thuộc implementation. Nếu function cần kiểu dữ liệu cụ thể, hãy chủ động chuyển đổi trong biểu thức bằng hàm XPath chuẩn, ví dụ `string(@code)`, hoặc kiểm tra kiểu Java nhận được.

Giá trị trả về cũng phải là kiểu XPath mà implementation hỗ trợ. Với JDK engine, nên dùng `String`, `Double`, `Boolean` hoặc `NodeList`. Không trả về service, stream, connection hay object nghiệp vụ tùy ý.

### 7.1. Hàm trả về Boolean

```java
XPathFunction isKnownCode = new XPathFunction() {
    public Object evaluate(List<?> args)
            throws XPathFunctionException {
        if (args == null || args.size() != 1
                || !(args.get(0) instanceof String)) {
            throw new XPathFunctionException(
                    "is-known-code expects one string");
        }

        String code = ((String) args.get(0)).trim();
        return "BK-001".equalsIgnoreCase(code)
                || "BK-002".equalsIgnoreCase(code);
    }
};
```

Biểu thức `/catalog/book[ext:is-known-code(string(@code))]` dùng kết quả Boolean làm predicate.

### 7.2. Hàm trả về Number

```java
XPathFunction textLength = new XPathFunction() {
    public Object evaluate(List<?> args)
            throws XPathFunctionException {
        if (args == null || args.size() != 1
                || !(args.get(0) instanceof String)) {
            throw new XPathFunctionException(
                    "text-length expects one string");
        }
        String value = (String) args.get(0);
        return Double.valueOf(value.length());
    }
};
```

Biểu thức `ext:text-length(string(title)) > 10` dùng giá trị số trong phép so sánh. XPath 1.0 number là kiểu double; không dùng cho phép tính tiền cần độ chính xác thập phân.

## 8. Resolver chọn hàm theo arity

Một QName có thể đăng ký các implementation theo số lượng tham số:

```java
public XPathFunction resolveFunction(QName name, int arity) {
    if (!FUNCTION_NS.equals(name.getNamespaceURI())) {
        return null;
    }
    if ("join-code".equals(name.getLocalPart()) && arity == 2) {
        return joinTwoCodes;
    }
    if ("join-code".equals(name.getLocalPart()) && arity == 3) {
        return joinThreeCodes;
    }
    return null;
}
```

Arity là số đối số, không phải số kiểu dữ liệu khác nhau. Resolver không nhận kiểu Java của từng đối số để overload theo kiểu. Nếu cần phân biệt, hãy kiểm tra kiểu trong `evaluate()` hoặc dùng tên hàm riêng.

Trả về `null` có nghĩa resolver không cung cấp function cho QName và arity đó. Nếu biểu thức thực sự gọi hàm chưa được resolve, đánh giá sẽ thất bại; `null` không phải kết quả XPath rỗng.

## 9. Xử lý lỗi bằng XPathFunctionException

Nếu đối số không hợp lệ hoặc không thể thực hiện phép tính, function nên ném `XPathFunctionException`:

```java
XPathFunction parsePriority = new XPathFunction() {
    public Object evaluate(List<?> args)
            throws XPathFunctionException {
        if (args == null || args.size() != 1) {
            throw new XPathFunctionException(
                    "priority expects one argument");
        }

        Object value = args.get(0);
        if (!(value instanceof String)) {
            throw new XPathFunctionException(
                    "priority expects a string");
        }

        String text = ((String) value).trim();
        if ("high".equalsIgnoreCase(text)) {
            return Double.valueOf(3);
        }
        if ("normal".equalsIgnoreCase(text)) {
            return Double.valueOf(2);
        }
        if ("low".equalsIgnoreCase(text)) {
            return Double.valueOf(1);
        }
        throw new XPathFunctionException("Unknown priority value");
    }
};
```

Lỗi trong function có thể được bọc hoặc truyền qua dưới dạng `XPathExpressionException` tùy điểm gọi và implementation. Xử lý exception tại ranh giới đánh giá XPath, ghi log đủ ngữ cảnh và tránh đưa dữ liệu nhạy cảm vào thông báo lỗi.

Không trả về chuỗi rỗng hoặc false cho mọi lỗi. Cách đó khiến ứng dụng nhầm dữ liệu không hợp lệ với kết quả hợp lệ nhưng không khớp.

## 10. Thiết kế extension function an toàn

Extension function có thể thực thi mã Java trong tiến trình ứng dụng. Resolver vì thế là một ranh giới cấp quyền, không đơn thuần là tiện ích cú pháp.

### 10.1. Allowlist tên hàm và arity

Chỉ đăng ký QName và arity đã biết:

```java
if (CANONICAL_CODE.equals(name) && arity == 1) {
    return canonicalCodeFunction;
}
return null;
```

Không tạo function bằng cách dùng tên từ XML để nạp class tùy ý, dùng reflection gọi method bất kỳ, hoặc cho phép function truy cập file, mạng, process, database và secret store tùy ý.

### 10.2. Tránh side effect

JAXP không bảo đảm engine gọi extension function theo thứ tự cụ thể hoặc đúng một số lần cụ thể. Engine có thể đánh giá lại biểu thức trong quá trình xử lý.

Function nên có kết quả xác định từ đối số đầu vào, không ghi file, gửi request, thay đổi trạng thái ứng dụng, tăng counter nghiệp vụ hoặc sửa DOM đang được truy vấn. Hàm chuẩn hóa chuỗi, kiểm tra định dạng và tính một giá trị thuần thường phù hợp hơn hàm thực hiện hành động.

### 10.3. Giới hạn tài nguyên

Ngay cả function thuần cũng có thể bị lạm dụng nếu nhận chuỗi quá lớn hoặc chạy thuật toán tốn CPU. Giới hạn độ dài đầu vào, số phần tử xử lý và chi phí tính toán.

Không để extension function tự mở tài nguyên theo đường dẫn do XML cung cấp. Nếu nghiệp vụ cần tra cứu ngoài, hãy thực hiện ở tầng ứng dụng với authorization, timeout, quota và kiểm soát tài nguyên riêng.

## 11. Secure processing và extension function

JAXP có Feature for Secure Processing (FSP). Khi bật FSP cho `XPathFactory`, việc gọi extension function bị vô hiệu hóa trong JDK:

```java
XPathFactory factory = XPathFactory.newInstance();
factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING,
        true);

XPath xpath = factory.newXPath();
```

Đây là lựa chọn phù hợp khi xử lý biểu thức hoặc XML không tin cậy và không cần chạy mã mở rộng. Không tắt bảo vệ chỉ để làm một biểu thức không tin cậy chạy được.

Trên JDK hiện đại, thuộc tính `jdk.xml.enableExtensionFunctions` cũng điều khiển việc cho phép XPath/XSLT extension functions. Tài liệu bảo mật JDK 25 ghi nhận mặc định thuộc tính này là `false`; FSP cũng vô hiệu hóa extension functions. Đây là cấu hình của JDK/provider và cần kiểm tra theo runtime triển khai.

Nếu ứng dụng nội bộ cần extension function, chỉ cho phép khi biểu thức đến từ nguồn tin cậy hoặc allowlist cố định, resolver chỉ đăng ký hàm đã duyệt và function không có side effect nguy hiểm. Cấu hình bảo mật phải được lựa chọn có chủ đích và kiểm thử.

Với JDK hỗ trợ thuộc tính này, một ứng dụng nội bộ đã đánh giá rủi ro có thể bật tường minh trên đúng factory:

```java
XPathFactory factory = XPathFactory.newInstance();
factory.setFeature("jdk.xml.enableExtensionFunctions", true);
XPath xpath = factory.newXPath();
```

Đây là thiết lập riêng của JDK, không phải feature portable của mọi JAXP provider. Nó có thể ném `XPathFactoryConfigurationException` nếu provider không hỗ trợ. Không dùng cấu hình này cùng mục tiêu bảo vệ biểu thức không tin cậy; khi FSP được bật, JDK chủ động vô hiệu hóa extension functions.

Không bật extension functions toàn cục chỉ để hỗ trợ một truy vấn đơn lẻ. Resolver allowlist không thay thế parser hardening, kiểm soát đầu vào hoặc quyền truy cập của ứng dụng.

## 12. XPathFunctionResolver khác XPathVariableResolver

| API | Dùng để | Ví dụ |
| --- | --- | --- |
| `XPathVariableResolver` | Cung cấp giá trị dữ liệu cho biến | `$expectedCode` |
| `XPathFunctionResolver` | Cung cấp phép tính Java có tên | `ext:canonical-code(@code)` |

Nếu chỉ cần so sánh với một giá trị động, dùng biến:

```java
xpath.setXPathVariableResolver(
        new XPathVariableResolver() {
            public Object resolveVariable(QName name) {
                if (new QName("expectedCode").equals(name)) {
                    return "BK-001";
                }
                return null;
            }
        });

XPathExpression expression = xpath.compile(
        "/catalog/book[@code = $expectedCode]");
```

Nếu cần biến đổi dữ liệu theo quy tắc Java riêng, dùng extension function. Không tạo extension function chỉ để thay thế việc truyền biến.

## 13. Thread-safety và phạm vi sử dụng

`XPath` và `XPathExpression` không được bảo đảm thread-safe hoặc reentrant. Không chia sẻ cùng instance giữa nhiều request đồng thời nếu không có đồng bộ phù hợp.

Các đối tượng resolver và function do ứng dụng viết cũng cần được thiết kế cẩn thận:

- Ưu tiên function stateless, immutable.
- Không giữ tham chiếu tới request hoặc DOM có vòng đời ngắn trong function dùng chung.
- Nếu function giữ cache, dùng cấu trúc thread-safe và giới hạn dung lượng.
- Không lưu đối số hiện tại vào field rồi đọc ở lần gọi sau.
- Tạo XPath, resolver và expression theo request hoặc phạm vi thread nếu đơn giản và an toàn hơn.

Function bất biến không làm cho `XPathExpression` tự động thread-safe.

## 14. Kiểm thử extension function

**Kiểm thử function độc lập:**

- QName đúng và arity đúng.
- Tên hàm đúng nhưng arity sai.
- Namespace URI sai dù local name giống nhau.
- Đối số null, sai kiểu hoặc thiếu.
- Chuỗi rỗng, khoảng trắng và ký tự Unicode.
- Giá trị biên và chuỗi vượt giới hạn.
- Function ném `XPathFunctionException` khi dữ liệu không hợp lệ.

**Kiểm thử tích hợp XPath:**

- Biểu thức có prefix namespace đúng.
- Namespace prefix ánh xạ tới đúng URI.
- Function được gọi trong predicate và trả đúng kiểu.
- Function không được đăng ký phải gây lỗi đánh giá.
- Built-in XPath như `string()` và `contains()` giữ nguyên semantics.
- Hành vi khi secure processing hoặc extension functions bị tắt.
- Kết quả không phụ thuộc thứ tự hoặc số lần engine gọi function.

Ví dụ kiểm tra tính thuần:

```java
String first = (String) canonicalCodeFunction.evaluate(
        Collections.<Object>singletonList(" bk-001 "));
String second = (String) canonicalCodeFunction.evaluate(
        Collections.<Object>singletonList(" bk-001 "));

if (!first.equals(second)) {
    throw new AssertionError("Function must be deterministic");
}
```

Function nhận cùng dữ liệu phải trả cùng kết quả và không làm thay đổi trạng thái dùng chung.

## 15. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Resolver không được gọi cho hàm không có prefix | Extension function cần namespace tường minh | Dùng prefix và ánh xạ namespace URI |
| So khớp chỉ theo local name | Hàm ở namespace khác có thể trùng tên | So khớp cả QName và arity |
| Trả function cho mọi arity | Hàm nhận số đối số không đúng hợp đồng | Kiểm tra arity trong resolver |
| Nghĩ resolver ghi đè `contains()` | Built-in không được resolver thay thế | Dùng tên hàm mở rộng trong namespace riêng |
| Dùng prefix khác rồi nghĩ đó là hàm khác | QName dựa vào URI và local name | So khớp URI, không dựa cách viết prefix |
| Ép kiểu đối số mà không kiểm tra | Provider có thể chuyển kiểu khác dự kiến | Chuyển kiểu trong XPath hoặc kiểm tra instanceof |
| Trả object nghiệp vụ tùy ý | XPath engine không biết chuyển object đó | Trả kiểu XPath phù hợp |
| Function ghi file hoặc gọi mạng | Engine không bảo đảm thứ tự/số lần gọi | Tránh side effect và tách I/O khỏi XPath |
| Ghép input thành tên hàm hoặc class | Mở rộng bề mặt gọi mã tùy ý | Dùng allowlist QName và arity |
| Extension function bị từ chối | FSP hoặc thuộc tính JAXP đang tắt | Kiểm tra chính sách; không vô hiệu hóa bảo vệ cho biểu thức không tin cậy |
| Chia sẻ function có trạng thái giữa request | Có thể tạo race condition hoặc rò dữ liệu | Dùng function stateless hoặc cô lập trạng thái |

## 16. Bài tập tự kiểm tra

1. Nêu vai trò khác nhau của `XPathFunctionResolver` và `XPathFunction`.
2. Vì sao extension function cần prefix namespace trong XPath?
3. `QName` xác định hàm bằng những thành phần nào?
4. Arity là gì và vì sao resolver phải kiểm tra arity?
5. Viết resolver chỉ đăng ký `ext:canonical-code()` có một đối số.
6. Viết function kiểm tra đối số là String và ném `XPathFunctionException` nếu sai kiểu.
7. Vì sao nên dùng `string(@code)` trước khi truyền thuộc tính vào function?
8. Nêu các kiểu Java thường gặp khi truyền XPath boolean, number, string và node-set.
9. Viết function trả Boolean để dùng trong predicate.
10. Vì sao extension function nên tránh side effect?
11. FSP ảnh hưởng thế nào tới việc gọi extension function trên JDK?
12. Phân biệt `XPathVariableResolver` với `XPathFunctionResolver`.
13. Vì sao không nên dùng reflection để gọi method tùy ý theo tên hàm từ XML?
14. Đề xuất các trường hợp kiểm thử arity, namespace và kiểu dữ liệu.

## 17. Nguyên tắc áp dụng trong Java hiện đại

- Dùng `XPathFunctionResolver` để đăng ký tập hàm mở rộng nhỏ, có tên và namespace riêng.
- So khớp QName cùng arity; không dựa riêng vào local name hoặc prefix.
- Chỉ xử lý hàm có prefix tường minh trong namespace mở rộng; giữ nguyên các hàm chuẩn XPath.
- Dùng `XPathFunction.evaluate()` để kiểm tra đối số và trả kiểu dữ liệu XPath phù hợp.
- Ưu tiên hàm thuần, xác định, không có side effect và không sửa DOM.
- Dùng biến XPath cho dữ liệu động; dùng extension function cho phép tính Java thật sự cần thiết.
- Không để XML hoặc biểu thức không tin cậy quyết định class, method hay tài nguyên mà function có thể truy cập.
- Hiểu FSP và cấu hình `jdk.xml.enableExtensionFunctions` trước khi triển khai trên JDK hiện đại.
- Không bật extension functions cho biểu thức không tin cậy; giữ allowlist và giới hạn tài nguyên.
- Cô lập resolver/function có trạng thái và không chia sẻ XPathExpression đồng thời khi API không bảo đảm thread-safe.

## Tài liệu tham khảo

- [Java SE 25 API – XPathFunctionResolver](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathFunctionResolver.html) — phân giải hàm theo QName và arity.
- [Java SE 25 API – XPathFunction](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathFunction.html) — hợp đồng đánh giá function, danh sách đối số và yêu cầu hạn chế side effect.
- [Java SE 25 API – XPath](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPath.html) — cấu hình function resolver cho môi trường XPath.
- [Java SE 25 API – NamespaceContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/namespace/NamespaceContext.html) — ánh xạ prefix sang namespace URI.
- [Java API for XML Processing (JAXP) Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html) — secure processing và kiểm soát extension functions.
- [W3C XPath 1.0 Recommendation](https://www.w3.org/TR/1999/REC-xpath-19991116/) — mô hình hàm và biểu thức XPath 1.0.
