# Biến XPath qua XPathVariableResolver

## 1. Vì sao cần XPathVariableResolver?

Một biểu thức XPath thường có phần cấu trúc cố định nhưng cần nhận dữ liệu thay đổi theo từng lần truy vấn. Ví dụ, ứng dụng tìm sách theo tiêu đề người dùng nhập hoặc lọc đơn hàng theo ngưỡng giá trị.

`XPathVariableResolver` là callback của JAXP để cung cấp giá trị cho biến xuất hiện trong biểu thức XPath. Thay vì ghép dữ liệu vào chuỗi biểu thức, ứng dụng viết biểu thức với biến như `$wantedTitle` hoặc `$minimumPrice` rồi để resolver trả về giá trị tương ứng.

Cách làm này đem lại ba lợi ích:

- Giữ biểu thức XPath ổn định, dễ đọc và có thể compile để dùng lại.
- Truyền dữ liệu như giá trị có kiểu, không biến dữ liệu thành cú pháp XPath.
- Giảm nguy cơ XPath injection do nối trực tiếp input vào expression.

`XPathVariableResolver` thuộc package `javax.xml.xpath`, được giới thiệu từ Java 5 và vẫn là API chuẩn trong JAXP hiện đại. Bài này tập trung vào cách ánh xạ tên biến, kiểu giá trị, vòng đời resolver, xử lý biến không tồn tại và giới hạn bảo mật. Các ví dụ dùng cú pháp Java 5.

## 2. Biến trong biểu thức XPath

Trong XPath 1.0, biến được viết với dấu dollar trước tên:

```text
$variableName
$minimumPrice
$q:customerId
```

Biến có thể xuất hiện trong predicate, phép so sánh, hàm và biểu thức logic:

```xpath
/catalog/book[price >= $minimumPrice]
/catalog/book[title = $wantedTitle]
/catalog/book[@id = $bookId]
/catalog/book[position() = $wantedPosition]
count(/catalog/book[price >= $minimumPrice])
```

Tên biến là một QName. Nếu có prefix, prefix phải được ánh xạ qua `NamespaceContext` giống cách XPath phân giải tên phần tử và thuộc tính.

Một biến không phải đoạn văn bản được chèn vào expression. Resolver trả về giá trị dữ liệu để XPath engine thực hiện phép so sánh hoặc chuyển đổi theo quy tắc XPath.

### 2.1. Biến khác với function và node name

Các cú pháp sau có ý nghĩa khác nhau:

| Cú pháp | Ý nghĩa |
| --- | --- |
| `$name` | Tham chiếu biến tên name |
| `name()` | Gọi function tên name |
| `/catalog/book` | Chọn các node book dưới catalog |
| `@id` | Chọn thuộc tính id |
| `contains(title, $keyword)` | Gọi function contains với giá trị biến |

Resolver chỉ cung cấp giá trị cho biến. Nó không thay thế tên phần tử, tên thuộc tính, toán tử, trục hoặc tên function trong cấu trúc biểu thức.

Nếu ứng dụng cần chọn một trường khác nhau theo yêu cầu, hãy ánh xạ lựa chọn đó qua allowlist các expression đã định nghĩa. Không lấy một đoạn XPath tùy ý từ request rồi coi variable resolver là cơ chế sandbox.

## 3. Vai trò và hợp đồng của XPathVariableResolver

Interface có một phương thức:

```java
public interface XPathVariableResolver {
    Object resolveVariable(QName variableName);
}
```

Khi XPath expression tham chiếu một biến, engine dùng resolver đã cấu hình để tìm giá trị theo `QName`.

Các điểm cần nhớ:

- `variableName` là tên đầy đủ của biến dưới dạng QName.
- Resolver trả về object đại diện cho giá trị biến.
- Trả về `null` nghĩa là biến không được phân giải; khi evaluate, JAXP ném `XPathExpressionException`.
- Giá trị biến phải không thay đổi trong suốt một lần đánh giá expression.
- Cùng một expression có thể được đánh giá nhiều lần với các giá trị biến khác nhau giữa các lần đánh giá.

`XPathVariableResolver` không có phương thức để đăng ký danh sách biến. Ứng dụng tự quyết định biến nào tồn tại và cách ánh xạ mỗi QName sang giá trị.

## 4. Cấu hình resolver trước khi compile

Tạo `XPath` từ `XPathFactory`, đặt resolver rồi mới compile expression:

```java
XPathFactory factory = XPathFactory.newInstance();
XPath xpath = factory.newXPath();

xpath.setXPathVariableResolver(
        new XPathVariableResolver() {
            public Object resolveVariable(QName variableName) {
                if ("minimumPrice".equals(
                        variableName.getLocalPart())) {
                    return Double.valueOf(30.0);
                }

                return null;
            }
        }
);

XPathExpression expression = xpath.compile(
        "/catalog/book[price >= $minimumPrice]"
);
```

`XPath.compile()` sử dụng resolver đang có hiệu lực tại thời điểm compile. Vì vậy, hãy cấu hình resolver trước khi compile expression có biến. Expression đã compile giữ cấu hình resolver gắn với thời điểm compile; thay resolver trên đối tượng XPath sau đó không phải cách đáng tin cậy để thay resolver của expression cũ.

Khi cần chính sách resolver khác, tạo và compile expression mới với cấu hình tương ứng.

### 4.1. Không có resolver hoặc biến không tồn tại

Nếu expression chứa biến nhưng XPath không có resolver, hoặc resolver trả `null` cho biến được yêu cầu, quá trình evaluate ném `XPathExpressionException`.

Ví dụ resolver không nhận ra biến:

```java
XPath xpath = XPathFactory.newInstance().newXPath();

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[price >= $minimumPrice]"
);

// evaluate sẽ thất bại vì resolver không cung cấp minimumPrice.
```

Không dùng `null` để biểu diễn chuỗi rỗng, số zero hoặc boolean false. Hãy trả về đúng giá trị:

- Chuỗi rỗng: `""`.
- Số zero: `Double.valueOf(0.0)`.
- Boolean false: `Boolean.FALSE`.
- Node-set rỗng: một `NodeList` rỗng phù hợp với object model.

Nếu biến bắt buộc bị thiếu, hãy để lỗi được thể hiện rõ và xử lý ở tầng gọi. Đừng tự thay bằng một giá trị mặc định có thể làm thay đổi ý nghĩa truy vấn.

## 5. QName: phân giải đúng tên biến

Tham số của `resolveVariable` là `QName`, không phải chuỗi tên biến đơn giản. Một QName có namespace URI, local part và có thể có prefix.

Với biến không namespace:

```java
QName minimumPriceName = new QName(
        "",
        "minimumPrice"
);
```

Có thể so sánh trực tiếp QName:

```java
private static final QName MINIMUM_PRICE =
        new QName("", "minimumPrice");

public Object resolveVariable(QName variableName) {
    if (MINIMUM_PRICE.equals(variableName)) {
        return Double.valueOf(30.0);
    }

    return null;
}
```

Nên so sánh bằng `QName.equals()` thay vì chỉ so local part. Hai biến có cùng local part nhưng namespace URI khác nhau là hai biến khác nhau.

### 5.1. Prefix là bí danh, namespace URI mới xác định tên

Giả sử expression dùng `$q:minimumPrice` và namespace context ánh xạ prefix `q` tới `urn:example:query`. Resolver nhận QName có namespace URI và local part tương ứng:

```java
QName minimumPriceName = new QName(
        "urn:example:query",
        "minimumPrice"
);
```

Resolver không nên phụ thuộc prefix viết trong expression. Hai prefix khác nhau cùng ánh xạ tới một namespace URI sẽ đại diện cho cùng expanded name.

### 5.2. Cấu hình NamespaceContext cho biến có prefix

```java
xpath.setNamespaceContext(new NamespaceContext() {
    public String getNamespaceURI(String prefix) {
        if ("q".equals(prefix)) {
            return "urn:example:query";
        }

        if (XMLConstants.XML_NS_PREFIX.equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }

        return XMLConstants.NULL_NS_URI;
    }

    public String getPrefix(String namespaceURI) {
        if ("urn:example:query".equals(namespaceURI)) {
            return "q";
        }
        return null;
    }

    public Iterator getPrefixes(String namespaceURI) {
        List prefixes = new ArrayList();

        if ("urn:example:query".equals(namespaceURI)) {
            prefixes.add("q");
        }

        return prefixes.iterator();
    }
});

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        QName expected = new QName(
                "urn:example:query",
                "minimumPrice"
        );

        if (expected.equals(variableName)) {
            return Double.valueOf(30.0);
        }

        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[price >= $q:minimumPrice]"
);
```

Trong lớp đầy đủ, thêm import cho `NamespaceContext`, `XMLConstants`, `Iterator`, `List` và `ArrayList`. Ví dụ dùng raw collection trong phương thức `getPrefixes` để tương thích cú pháp Java 5; có thể khai báo generic khi muốn kiểm tra kiểu chặt hơn.

Default namespace của XML không tự áp dụng cho biến không prefix. Tên biến không prefix có namespace URI rỗng; tên biến có prefix phải được ánh xạ bằng namespace context của XPath.

## 6. Những kiểu giá trị thường trả về

Resolver trả về `Object`, nhưng giá trị phải phù hợp với object model và XPath engine. Với JAXP XPath 1.0 trên DOM, các kiểu thường dùng gồm:

| Kiểu Java | Vai trò trong XPath |
| --- | --- |
| `String` | Giá trị chuỗi |
| `Boolean` | Giá trị logic |
| `Double` | Giá trị số XPath |
| `Node` | Một node |
| `NodeList` | Tập node |

Dùng `Double` cho giá trị số thay vì mặc định trả về `Integer` hoặc `BigDecimal`. XPath 1.0 dùng kiểu number theo mô hình floating-point; các provider có thể từ chối object không thuộc kiểu được hỗ trợ.

`XPathConstants.STRING`, `NUMBER`, `BOOLEAN`, `NODE` và `NODESET` là các kiểu kết quả của lời gọi evaluate. Chúng không phải kiểu tên biến và không được truyền vào resolver.

### 6.1. Truyền chuỗi

```java
final String wantedTitle = "XML Processing";

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if ("wantedTitle".equals(variableName.getLocalPart())) {
            return wantedTitle;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[title = $wantedTitle]"
);
```

Giá trị chuỗi được giữ nguyên kể cả khi có dấu nháy đơn, nháy kép hoặc ký tự đặc biệt. XPath engine xử lý nó như một string value, không parse nó lại thành cú pháp expression.

### 6.2. Truyền số

```java
final Double minimumPrice = Double.valueOf(25.50);

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if ("minimumPrice".equals(variableName.getLocalPart())) {
            return minimumPrice;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[price >= $minimumPrice]"
);
```

Nếu nguồn dữ liệu là chuỗi, parse và xác thực số trước khi đưa vào resolver. Không để dữ liệu sai định dạng âm thầm biến thành một ngưỡng lọc không mong muốn.

### 6.3. Truyền boolean

```java
final Boolean includeArchived = Boolean.FALSE;

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if ("includeArchived".equals(variableName.getLocalPart())) {
            return includeArchived;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/records/record[not(@archived = 'true') or $includeArchived]"
);
```

Biến boolean được dùng như giá trị logic. Không truyền chuỗi `"false"` nếu ý định là boolean false, vì chuỗi và boolean là hai kiểu dữ liệu khác nhau.

### 6.4. Truyền Node hoặc NodeList

Trong ứng dụng DOM, resolver cũng có thể cung cấp một node hoặc tập node làm giá trị biến nếu provider hỗ trợ object model tương ứng.

Ví dụ khái niệm:

```java
final Node selectedCategory = categoryNode;

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if ("categoryNode".equals(variableName.getLocalPart())) {
            return selectedCategory;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[category = $categoryNode]"
);
```

Khi truyền node hoặc NodeList, phải bảo đảm chúng thuộc object model tương thích và không bị sửa đổi trong lúc expression đang được đánh giá. Nếu chỉ cần so sánh text, truyền String thường đơn giản và dễ kiểm soát hơn.

## 7. Ví dụ thực tế: tìm sách theo dữ liệu người dùng

Giả sử người dùng nhập tiêu đề có thể chứa dấu nháy. Không nên tạo expression bằng nối chuỗi:

```java
String userTitle = "O'Reilly XML";

String unsafeExpression =
        "/catalog/book[title = '" + userTitle + "']";
```

Cách ghép này có thể làm sai cú pháp khi dữ liệu chứa dấu nháy. Nếu input được tạo có chủ ý, nó còn có thể thay đổi cấu trúc điều kiện XPath.

Dùng biến:

```java
final String userTitle = "O'Reilly XML";

XPath xpath = XPathFactory.newInstance().newXPath();

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if ("title".equals(variableName.getLocalPart())) {
            return userTitle;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[title = $title]"
);

NodeList matches = (NodeList) expression.evaluate(
        document,
        XPathConstants.NODESET
);
```

Chuỗi được truyền như dữ liệu. Dấu nháy trong `userTitle` không thể đóng chuỗi literal của expression vì expression đã compile với tham chiếu biến riêng.

### 7.1. So sánh nhiều trường

Có thể dùng nhiều biến trong cùng một expression:

```java
final String wantedCategory = "technology";
final Double minimumPrice = Double.valueOf(20.0);

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        String localName = variableName.getLocalPart();

        if ("category".equals(localName)) {
            return wantedCategory;
        }

        if ("minimumPrice".equals(localName)) {
            return minimumPrice;
        }

        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[category = $category and price >= $minimumPrice]"
);
```

Resolver cần kiểm tra cả namespace URI nếu expression dùng namespace. Trong ví dụ không prefix, các biến thuộc namespace rỗng.

## 8. Giá trị thay đổi giữa các lần evaluate

Một expression đã compile có thể được đánh giá nhiều lần. Resolver có thể cung cấp giá trị khác nhau giữa các lần evaluate, miễn là giá trị của từng biến không thay đổi trong một lần evaluate.

Ví dụ resolver đọc một snapshot giá trị hiện tại:

```java
final Map<String, Object> currentValues =
        new HashMap<String, Object>();

currentValues.put("minimumPrice", Double.valueOf(20.0));

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        return currentValues.get(variableName.getLocalPart());
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/book[price >= $minimumPrice]"
);

// Trước lần evaluate thứ nhất, minimumPrice là 20.0.
NodeList firstResult = (NodeList) expression.evaluate(
        document,
        XPathConstants.NODESET
);

// Cập nhật giữa hai lần evaluate, không cập nhật trong lúc evaluate.
currentValues.put("minimumPrice", Double.valueOf(40.0));

NodeList secondResult = (NodeList) expression.evaluate(
        document,
        XPathConstants.NODESET
);
```

Đoạn ví dụ minh họa khả năng thay đổi giữa hai lần evaluate. Trong ứng dụng đa luồng, không dùng chung map mutable theo cách thiếu đồng bộ. Tốt hơn là tạo resolver gắn với snapshot bất biến của từng request hoặc bảo vệ toàn bộ chu kỳ cập nhật và evaluate bằng cơ chế đồng bộ thích hợp.

### 8.1. Không thay đổi giá trị trong một lần evaluate

JAXP yêu cầu giá trị của biến không thay đổi trong suốt một lần đánh giá expression. Resolver không nên trả các object mutable rồi thay đổi chúng giữa lúc engine đang đọc.

Cách an toàn:

- Tạo snapshot dữ liệu trước khi evaluate.
- Trả về String, Boolean hoặc Double bất biến khi có thể.
- Không chỉnh sửa DOM node được dùng làm biến trong lúc evaluate.
- Không đọc dữ liệu từ nguồn có thể thay đổi giữa các lần resolver được gọi trong cùng một evaluation.

## 9. Phạm vi cấu hình và vòng đời resolver

`XPathVariableResolver` được gắn vào một đối tượng `XPath` qua `setXPathVariableResolver`. Resolver có hiệu lực được dùng khi compile expression chứa biến.

Vì vậy, tổ chức vòng đời theo thứ tự:

1. Tạo XPath.
2. Thiết lập NamespaceContext nếu biến có prefix.
3. Thiết lập XPathVariableResolver.
4. Compile expression.
5. Evaluate expression.
6. Giữ cấu hình và dữ liệu resolver ổn định trong lần evaluate.
7. Tạo expression/resolver mới nếu cần cấu hình khác.

Không gọi `setXPathVariableResolver(null)` để xóa resolver; API ném `NullPointerException` khi truyền null. Nếu cần một cấu hình resolver khác, tạo một đối tượng XPath mới rồi thiết lập lại namespace context và resolver trước khi compile.

### 9.1. Phân biệt resolver với dữ liệu request

Resolver là cơ chế ánh xạ tên biến. Dữ liệu request là giá trị mà resolver cung cấp. Không nên biến resolver thành nơi đọc database, gọi HTTP hoặc thực hiện side effect trong lúc XPath engine đang evaluate.

Nên chuẩn bị dữ liệu, kiểm tra kiểu và quyền truy cập trước; resolver chỉ trả lại giá trị đã được quyết định.

## 10. Thread-safety và chia sẻ expression

`XPath` không thread-safe và không reentrant. `XPathExpression` cũng không thread-safe và không reentrant. Vì resolver gắn với quá trình đánh giá, việc dùng chung resolver mutable còn có thể làm lẫn giá trị giữa các request.

Các lựa chọn thường dùng:

- Tạo XPath, resolver và expression theo từng request.
- Tạo một bộ riêng theo từng thread nếu vòng đời và dữ liệu được quản lý rõ.
- Nếu buộc phải chia sẻ, đồng bộ hóa toàn bộ thao tác trên XPathExpression và trạng thái resolver, không chỉ đồng bộ map riêng lẻ.

Không dùng một resolver singleton chứa biến hiện tại của user A rồi cập nhật sang user B trong khi expression của A có thể còn đang chạy. Đây là lỗi rò rỉ dữ liệu giữa request, không chỉ là vấn đề hiệu năng.

## 11. Bảo mật: variable binding không phải sandbox

Dùng biến giúp ngăn dữ liệu đầu vào bị hiểu thành cú pháp XPath khi expression do ứng dụng kiểm soát. Tuy nhiên, variable resolver không phải sandbox cho expression không đáng tin cậy.

Cần giữ các ranh giới sau:

- Expression nên do ứng dụng định nghĩa hoặc chọn từ allowlist.
- Không cho người dùng gửi nguyên expression tùy ý nếu không có mô hình quyền riêng.
- Chỉ cung cấp các biến mà expression được phép truy cập.
- Không trả dữ liệu bí mật hoặc object có thể mở rộng quyền truy cập.
- Không đăng ký extension function có side effect cho expression không tin cậy.
- Cấu hình XML parser riêng để chống XXE; variable resolver không xử lý rủi ro parser.

Nếu người dùng được phép chọn tiêu chí, hãy cho họ chọn một mã trường đã được allowlist rồi ánh xạ sang expression cố định. Không nối tên field, operator hoặc axis tùy ý vào expression.

### 11.1. Variable không thay thế kiểm tra quyền

Ví dụ resolver có thể trả về mã khách hàng đang đăng nhập. Điều đó không tự bảo đảm truy vấn chỉ đọc được dữ liệu của khách hàng đó. Ứng dụng vẫn phải kiểm tra quyền ở tầng nghiệp vụ và bảo đảm document context không chứa dữ liệu vượt phạm vi người dùng được phép truy cập.

## 12. Lỗi thường gặp và cách xử lý

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nối input vào chuỗi XPath | Lỗi quote hoặc XPath injection | Dùng biến và resolver |
| Quên cấu hình resolver | Evaluate expression có biến thất bại | Thiết lập resolver trước compile |
| Trả null cho biến bắt buộc | JAXP ném XPathExpressionException | Kiểm tra biến và cung cấp giá trị |
| Dùng null cho chuỗi rỗng | Biến bị coi là không phân giải được | Trả chuỗi rỗng |
| Chỉ so localPart | Nhầm biến ở namespace khác nhau | So sánh QName đầy đủ |
| Dùng prefix nhưng không cấu hình NamespaceContext | QName trong expression không được phân giải đúng | Ánh xạ prefix sang namespace URI |
| Trả Integer hoặc BigDecimal mà không kiểm tra provider | Kiểu biến có thể không được hỗ trợ | Dùng Double cho XPath number |
| Nghĩ XPathConstants.NUMBER là kiểu biến | Nhầm kiểu kết quả với giá trị resolver | Dùng Double làm giá trị số |
| Thay resolver sau compile và mong expression cũ đổi theo | Expression vẫn gắn resolver lúc compile | Compile expression mới với resolver mới |
| Thay đổi giá trị giữa một lần evaluate | Vi phạm hợp đồng biến ổn định | Dùng snapshot bất biến |
| Chia sẻ XPathExpression giữa các thread | Race condition và kết quả không ổn định | Tạo riêng hoặc đồng bộ hóa |
| Coi variable resolver là sandbox | Expression không tin cậy vẫn có thể truy vấn dữ liệu ngoài ý muốn | Giới hạn expression và quyền truy cập |
| Đưa side effect vào resolver | Evaluate khó dự đoán, lặp gọi có thể gây tác dụng phụ | Chuẩn bị dữ liệu trước và resolver chỉ tra cứu |
| Dùng XPath number cho tiền chính xác | Mất độ chính xác decimal | Đọc text và xử lý bằng BigDecimal ở tầng nghiệp vụ |

## 13. Ví dụ hoàn chỉnh: tìm sách bằng hai biến

Ví dụ sau tạo XML trong bộ nhớ, parse thành DOM, thiết lập resolver cho tên thể loại và giá tối thiểu, compile expression rồi lấy các node phù hợp.

```java
import java.io.StringReader;
import javax.xml.namespace.QName;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import javax.xml.xpath.XPathVariableResolver;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;

public class XPathVariableDemo {

    public static void main(String[] args) throws Exception {
        String xml =
                "<catalog>"
                + "<book>"
                + "<title>Java Basics</title>"
                + "<category>technology</category>"
                + "<price>29.50</price>"
                + "</book>"
                + "<book>"
                + "<title>XML Guide</title>"
                + "<category>technology</category>"
                + "<price>18.00</price>"
                + "</book>"
                + "<book>"
                + "<title>History Notes</title>"
                + "<category>history</category>"
                + "<price>45.00</price>"
                + "</book>"
                + "</catalog>";

        DocumentBuilderFactory documentFactory =
                DocumentBuilderFactory.newInstance();

        DocumentBuilder documentBuilder =
                documentFactory.newDocumentBuilder();

        Document document = documentBuilder.parse(
                new InputSource(new StringReader(xml))
        );

        final String wantedCategory = "technology";
        final Double minimumPrice = Double.valueOf(20.0);

        XPath xpath = XPathFactory.newInstance().newXPath();

        xpath.setXPathVariableResolver(
                new XPathVariableResolver() {
                    public Object resolveVariable(QName variableName) {
                        String localName = variableName.getLocalPart();

                        if ("category".equals(localName)) {
                            return wantedCategory;
                        }

                        if ("minimumPrice".equals(localName)) {
                            return minimumPrice;
                        }

                        return null;
                    }
                }
        );

        XPathExpression expression = xpath.compile(
                "/catalog/book[category = $category"
                + " and price >= $minimumPrice]"
        );

        NodeList matches = (NodeList) expression.evaluate(
                document,
                XPathConstants.NODESET
        );

        for (int i = 0; i < matches.getLength(); i++) {
            String title = xpath.evaluate(
                    "title",
                    matches.item(i)
            );

            System.out.println(title);
        }
    }
}
```

Kết quả là sách thuộc thể loại technology có giá từ 20 trở lên. Biểu thức chỉ compile một lần; dữ liệu category và minimumPrice được resolver cung cấp theo tên biến.

Ví dụ dùng XML nội bộ để minh họa biến. Khi parse XML từ nguồn bên ngoài, phải cấu hình parser an toàn theo chính sách JAXP của ứng dụng.

## 14. Kiểm thử XPathVariableResolver

Nên kiểm tra cả trường hợp hợp lệ và lỗi:

1. Biến String có giá trị thông thường.
2. Chuỗi chứa dấu nháy đơn, dấu nháy kép và ký tự đặc biệt.
3. Biến Double có giá trị zero, âm và dương.
4. Biến Boolean true và false.
5. Biến không tồn tại khiến evaluate báo lỗi.
6. Resolver trả null cho biến được tham chiếu.
7. Hai QName cùng local part nhưng khác namespace URI.
8. Prefix khác nhau nhưng cùng namespace URI.
9. Giá trị thay đổi giữa hai lần evaluate.
10. Giá trị không thay đổi trong một lần evaluate.
11. Nhiều request chạy đồng thời không dùng chung trạng thái mutable.
12. Expression cố định không bị thay bằng input người dùng.

Không chỉ kiểm tra kết quả của một expression; cần xác nhận resolver không vô tình trả cùng một biến cho các QName khác namespace.

## 15. Checklist trước khi triển khai

- Expression có được ứng dụng kiểm soát hoặc chọn từ allowlist không?
- Input động có được truyền qua biến thay vì nối chuỗi không?
- Resolver đã được thiết lập trước compile chưa?
- Mọi biến được tham chiếu có giá trị khác null không?
- Resolver có so sánh QName đầy đủ khi dùng namespace không?
- Giá trị trả về có kiểu phù hợp với XPath object model không?
- Giá trị biến có ổn định trong một lần evaluate không?
- Dữ liệu request có được cô lập giữa các lần evaluate không?
- XPath và XPathExpression có bị chia sẻ đồng thời không an toàn không?
- Resolver có side effect hoặc truy cập tài nguyên không cần thiết không?
- Quyền truy cập dữ liệu có được kiểm tra ngoài resolver không?
- XML parser có được cấu hình bảo mật riêng không?
- Giá trị tiền hoặc decimal chính xác có được xử lý ngoài XPath number không?
- Có test các chuỗi chứa quote và QName khác namespace không?

## 16. Bài tập tự kiểm tra

1. Vai trò của XPathVariableResolver là gì?
2. Biến XPath được viết với ký hiệu nào?
3. resolveVariable nhận tham số kiểu gì?
4. Vì sao resolver trả Object thay vì String?
5. Vì sao phải thiết lập resolver trước khi compile?
6. Expression đã compile dùng resolver nào?
7. JAXP xử lý thế nào nếu resolver không tồn tại?
8. Điều gì xảy ra nếu resolver trả null cho biến được tham chiếu?
9. Vì sao null không thể dùng để biểu diễn chuỗi rỗng?
10. QName chứa những thông tin nào?
11. Vì sao không chỉ so localPart khi có namespace?
12. Prefix trong biến XPath được phân giải qua đối tượng nào?
13. Vì sao truyền dữ liệu bằng biến giảm XPath injection?
14. Biến có thể thay thế tên phần tử hoặc toán tử XPath không?
15. Giá trị biến có thể thay đổi giữa các lần evaluate không?
16. Giá trị biến có được thay đổi trong một lần evaluate không?
17. Vì sao XPathExpression không nên được chia sẻ tùy tiện giữa nhiều thread?
18. XPathVariableResolver có phải sandbox cho expression do người dùng nhập không?
19. Kiểu Java nào thường dùng để truyền number cho XPath 1.0?
20. Vì sao không dùng XPath number cho tiền tệ cần decimal chính xác?

**Gợi ý đáp án:**

1. Cung cấp giá trị cho các biến được tham chiếu trong expression.
2. Dấu dollar, ví dụ `$minimumPrice`.
3. QName.
4. Vì biến có thể là chuỗi, boolean, số hoặc node tùy object model.
5. Expression compile sử dụng resolver đang có hiệu lực tại thời điểm compile.
6. Resolver có hiệu lực khi compile expression đó.
7. Evaluate ném XPathExpressionException nếu expression tham chiếu biến mà không có resolver.
8. Evaluate ném XPathExpressionException.
9. Null có nghĩa biến không được phân giải; chuỗi rỗng là giá trị String hợp lệ.
10. Namespace URI, local part và prefix tùy chọn.
11. Vì cùng local part ở namespace khác nhau là hai biến khác nhau.
12. NamespaceContext.
13. Giá trị được truyền như dữ liệu, không được parse lại thành cú pháp XPath.
14. Không. Biến chỉ cung cấp giá trị; cấu trúc expression phải được kiểm soát riêng.
15. Có, giữa các lần evaluate nếu resolver cung cấp snapshot mới.
16. Không. Giá trị phải ổn định trong một lần evaluate.
17. Vì XPathExpression không thread-safe và resolver mutable có thể làm lẫn dữ liệu request.
18. Không. Phải giới hạn expression, resolver và quyền truy cập dữ liệu.
19. Double.
20. XPath 1.0 number dùng floating-point; xử lý decimal chính xác bằng BigDecimal ở tầng nghiệp vụ.

## 17. Tài liệu tham khảo

- [Java SE API — XPathVariableResolver](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/xpath/XPathVariableResolver.html): hợp đồng resolve QName và giá trị biến.
- [Java SE API — XPath](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/xpath/XPath.html): cấu hình resolver, compile expression và quy tắc phân giải biến.
- [Java SE API — XPathExpression](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/xpath/XPathExpression.html): đánh giá expression đã compile và yêu cầu ổn định giá trị biến.
- [Java SE API — QName](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/namespace/QName.html): expanded name, namespace URI và local part.
- [XML Path Language (XPath) 1.0 — W3C](https://www.w3.org/TR/1999/REC-xpath-19991116/): cú pháp biến, biểu thức và quy tắc kiểu dữ liệu XPath 1.0.

**Ghi nhớ:** XPathVariableResolver ánh xạ QName của biến sang giá trị có kiểu. Hãy cấu hình resolver trước compile, trả về giá trị khác null cho mọi biến được tham chiếu và giữ giá trị ổn định trong từng lần evaluate. Variable binding giúp truyền dữ liệu an toàn vào expression cố định; nó không thay thế allowlist expression, kiểm tra quyền hoặc bảo vệ XML parser.
