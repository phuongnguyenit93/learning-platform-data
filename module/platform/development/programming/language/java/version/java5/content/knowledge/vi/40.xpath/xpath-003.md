# Điều kiện lọc và vị trí phần tử trong biểu thức XPath

XPath là ngôn ngữ biểu thức để chọn node trong tài liệu XML. Một biểu thức có thể đi theo đường dẫn, lọc theo thuộc tính hoặc nội dung, rồi chọn phần tử ở vị trí cụ thể trong tập node hiện tại. Hai hàm `position()` và `last()` là nền tảng để diễn đạt các điều kiện như phần tử đầu tiên, phần tử cuối cùng, ba phần tử đầu hoặc phần tử ở vị trí lẻ.

Điểm quan trọng nhất khi viết predicate là vị trí luôn được tính trong **context node list** của predicate đang chạy. Vì vậy, `//book[1]` và `(//book)[1]` không giống nhau: biểu thức đầu lấy book đầu tiên trong mỗi nhóm anh em phù hợp, còn biểu thức sau lấy một book đầu tiên trong toàn bộ kết quả theo thứ tự tài liệu.

Trong Java, API chuẩn `javax.xml.xpath` có từ Java 5 và cung cấp XPath 1.0 thông qua JAXP. Các ví dụ dưới đây dùng API này cùng DOM; kiến thức về predicate và vị trí vẫn áp dụng trong các hệ thống XPath hiện đại.

## 1. Predicate là điều kiện lọc

Predicate là biểu thức đặt trong dấu ngoặc vuông `[...]` sau một bước đường dẫn hoặc một node-set. Predicate giữ lại những node thỏa điều kiện:

```xml
<library>
  <section id="north">
    <book id="n1" lang="vi"><title>Java</title><price>120</price></book>
    <book id="n2" lang="en"><title>XML</title><price>80</price></book>
    <book id="n3" lang="vi" archived="true"><title>XPath</title><price>150</price></book>
  </section>
  <section id="south">
    <book id="s1" lang="en"><title>Collections</title><price>95</price></book>
    <book id="s2" lang="vi"><title>Concurrency</title><price>210</price></book>
  </section>
</library>
```

Với XML trên, một số điều kiện thường gặp:

| XPath | Ý nghĩa |
| --- | --- |
| `//book[@lang='vi']` | Book có thuộc tính lang bằng vi |
| `//book[@id='n2']` | Book có id bằng n2 |
| `//book[title]` | Book có phần tử con title |
| `//book[not(@archived)]` | Book không có thuộc tính archived |
| `//book[number(price) > 100]` | Book có giá lớn hơn 100 |
| `//book[@lang='vi' and not(@archived)]` | Book tiếng Việt và chưa được đánh dấu archived |

Predicate có thể dùng thuộc tính, phần tử con, phép so sánh, hàm XPath và toán tử logic. Điều kiện được đánh giá theo context node hiện tại, nên cùng một biểu thức con có thể cho kết quả khác khi đặt ở bước đường dẫn khác nhau.

## 2. Context node, context position và context size

Khi XPath đánh giá một predicate, nó có một context gồm node đang xét và danh sách node mà vị trí được tính:

- **Context node:** node hiện tại đang được kiểm tra.
- **Context position:** vị trí của node hiện tại trong context node list, bắt đầu từ 1.
- **Context size:** tổng số node trong context node list.

Hai hàm XPath 1.0 đọc thông tin vị trí:

| Hàm | Giá trị trả về |
| --- | --- |
| `position()` | Vị trí hiện tại, bắt đầu từ 1 |
| `last()` | Số node trong context node list |

Ví dụ `/library/section/book[position() = 1]` lấy book đầu tiên trong từng section. Khi bước `book` được đánh giá cho section north, context list gồm n1, n2, n3; với section south, context list gồm s1, s2.

`position()` và `last()` không phải số thứ tự toàn cục của node trong tài liệu. Chúng chỉ có nghĩa trong context list của predicate đang xét.

## 3. Predicate số học là cách viết tắt cho vị trí

Trong XPath 1.0, predicate có kết quả là một số được hiểu là phép so sánh số đó với context position. Vì thế:

| Predicate | Cách hiểu |
| --- | --- |
| `book[1]` | `book[position() = 1]` |
| `book[2]` | `book[position() = 2]` |
| `book[last()]` | Book ở vị trí cuối |
| `book[position() = last()]` | Cùng ý nghĩa với `book[last()]` |
| `book[position() = 3]` | Book ở vị trí thứ ba |

Số thứ tự bắt đầu từ 1, không phải 0 như chỉ số mảng Java. `book[0]` không chọn phần tử đầu tiên; nó không khớp node nào vì không có context position bằng 0.

Predicate trả về boolean được giữ khi giá trị là true. Predicate trả về number được giữ khi số đó bằng context position. Đây là quy tắc XPath 1.0; không nên áp dụng cách hiểu chỉ số mảng của Java vào biểu thức XPath.

## 4. Chọn phần tử đầu tiên và cuối cùng

Các mẫu phổ biến:

```xpath
/library/section/book[1]
/library/section/book[last()]
/library/section/book[position() = 2]
/library/section/book[last() - 1]
```

Với XML mẫu:

- `/library/section/book[1]` chọn n1 và s1.
- `/library/section/book[last()]` chọn n3 và s2.
- `/library/section/book[2]` chọn n2 và s2.
- `/library/section/book[last() - 1]` chọn n2 và s1.

Lý do là mỗi section tạo context list riêng cho các book con trực tiếp của nó. XPath không gộp tất cả book trong tài liệu thành một danh sách ở bước này.

## 5. Phân biệt //book[1] và (//book)[1]

Đây là khác biệt rất quan trọng:

```xpath
//book[1]
(//book)[1]
```

`//book[1]` áp dụng predicate vào mỗi bước chọn book con trong quá trình mở rộng descendant-or-self. Kết quả là những book đứng đầu trong nhóm book anh em của parent tương ứng. Với XML mẫu, kết quả gồm n1 và s1.

`(//book)[1]` trước hết tạo node-set gồm tất cả book phù hợp trong tài liệu, sau đó filter expression bên ngoài chọn node đầu tiên theo thứ tự tài liệu. Kết quả chỉ gồm n1.

Tương tự:

| XPath | Kết quả theo XML mẫu |
| --- | --- |
| `//book[last()]` | n3 và s2: book cuối trong từng nhóm anh em |
| `(//book)[last()]` | s2: book cuối trong toàn bộ kết quả |
| `//book[position() <= 2]` | Hai book đầu trong mỗi section |
| `(//book)[position() <= 2]` | Hai book đầu trong toàn tài liệu |

Khi muốn giới hạn một kết quả toàn cục, dùng ngoặc để lọc node-set đã tạo. Khi muốn lọc theo từng parent, đặt predicate trực tiếp trên bước đường dẫn.

## 6. Predicate được áp dụng tuần tự

Nhiều predicate trên cùng một bước được áp dụng từ trái sang phải. Mỗi predicate sau nhận context list đã được lọc bởi predicate trước:

```xpath
//book[@lang='vi'][1]
//book[1][@lang='vi']
```

Hai biểu thức này khác nhau:

- `//book[@lang='vi'][1]`: lọc book tiếng Việt trước, rồi chọn book tiếng Việt đầu tiên trong từng nhóm anh em.
- `//book[1][@lang='vi']`: chọn book đầu tiên trong từng nhóm anh em trước, rồi chỉ giữ nó nếu có lang bằng vi.

Với XML mẫu, biểu thức đầu chọn n1 và s2. Biểu thức sau chỉ chọn n1 vì book đầu tiên của section south là s1, có lang bằng en.

Một ví dụ khác:

```xpath
//book[position() <= 3][last()]
```

Predicate thứ nhất giữ tối đa ba book đầu của mỗi context list. Predicate thứ hai chọn phần tử cuối trong danh sách đã lọc đó, tức book thứ ba nếu có ít nhất ba book, hoặc book cuối nếu nhóm có ít hơn ba.

Thứ tự predicate có thể thay đổi kết quả; hãy đọc biểu thức từ trái sang phải và xác định context size mới sau mỗi bước lọc.

## 7. Chọn phần tử theo vị trí lẻ, chẵn hoặc khoảng

XPath 1.0 hỗ trợ toán tử số học `mod`:

```xpath
//book[position() mod 2 = 1]
//book[position() mod 2 = 0]
//book[position() <= 3]
//book[position() >= 2 and position() <= 4]
```

Ý nghĩa:

- Vị trí lẻ: 1, 3, 5, ...
- Vị trí chẵn: 2, 4, 6, ...
- Ba phần tử đầu: position không lớn hơn 3.
- Từ phần tử thứ hai đến thứ tư: position nằm trong đoạn 2 đến 4.

Các vị trí vẫn được tính theo từng context list. Vì vậy `//book[position() mod 2 = 1]` chọn n1, n3 và s1, không phải các book ở vị trí lẻ trong một danh sách toàn cục duy nhất.

## 8. Lọc theo thuộc tính và nội dung trước khi chọn vị trí

Có thể kết hợp điều kiện dữ liệu với điều kiện vị trí:

```xpath
//book[@lang='vi'][1]
//book[number(price) > 100][last()]
//book[normalize-space(title) != ''][position() <= 2]
```

Ví dụ đầu chọn book tiếng Việt đầu tiên trong mỗi nhóm. Ví dụ thứ hai lọc các book có giá lớn hơn 100 rồi chọn book cuối trong mỗi nhóm đã lọc. Ví dụ thứ ba chỉ giữ book có title không rỗng sau khi chuẩn hóa khoảng trắng, rồi lấy tối đa hai book đầu.

Trong XPath 1.0:

- `@lang` tham chiếu thuộc tính lang của context node.
- `price` là node-set các phần tử price con trực tiếp.
- `number(price)` chuyển string-value của node thành số; nếu không chuyển được, kết quả là NaN.
- `normalize-space(title)` bỏ khoảng trắng đầu/cuối và gộp chuỗi khoảng trắng liên tiếp.
- `not(@archived)` kiểm tra thuộc tính archived không tồn tại hoặc node-set thuộc tính rỗng.

Nếu dữ liệu số có thể chứa dấu phẩy thập phân theo locale hoặc định dạng không phải XPath number, hãy chuẩn hóa XML trước khi truy vấn. XPath 1.0 không tự hiểu mọi định dạng số theo locale.

## 9. Trục xuôi và trục ngược ảnh hưởng đến position

XPath có các axis (trục) để điều hướng từ context node. Thứ tự vị trí phụ thuộc loại trục:

- **Forward axis:** node được xét theo thứ tự tài liệu.
- **Reverse axis:** node được xét theo thứ tự ngược với thứ tự tài liệu.

Ví dụ với các book là anh em trong cùng section:

```xpath
following-sibling::book[1]
preceding-sibling::book[1]
```

`following-sibling::book[1]` chọn book kế tiếp gần nhất sau node hiện tại. `preceding-sibling::book[1]` chọn book đứng ngay trước node hiện tại, vì preceding-sibling là reverse axis và vị trí 1 là node gần nhất theo hướng trục.

Một số reverse axis khác:

| Axis | Ví dụ predicate | Ý nghĩa của vị trí 1 |
| --- | --- | --- |
| `ancestor::` | `ancestor::section[1]` | Ancestor section gần nhất |
| `preceding::` | `preceding::book[1]` | Book gần nhất đứng trước context node |
| `preceding-sibling::` | `preceding-sibling::book[1]` | Book anh em gần nhất đứng trước |

Nếu cần node xa nhất trên reverse axis, có thể dùng `last()` trong context list của axis đó. Ví dụ `preceding-sibling::book[last()]` chọn book anh em xa nhất ở phía trước.

Ngoặc có thể làm thay đổi cách hiểu thứ tự khi chuyển từ axis step sang filter expression. `preceding-sibling::book[1]` áp dụng predicate trực tiếp trên reverse axis nên lấy node gần nhất. `(preceding-sibling::book)[1]` lọc node-set sau khi tạo biểu thức trong ngoặc theo thứ tự tài liệu, nên lấy node đứng sớm nhất trong các preceding sibling. Khi cần chọn node gần nhất, giữ predicate trực tiếp trên reverse axis.

## 10. Kết hợp nhiều điều kiện logic

Predicate hỗ trợ `and`, `or` và `not()`:

```xpath
//book[@lang='vi' and not(@archived)]
//book[@lang='vi' or @lang='en']
//book[number(price) >= 100 and position() <= 2]
```

Các điều kiện logic được đánh giá trong cùng context node. `position()` trong predicate kết hợp với điều kiện thuộc tính vẫn là vị trí của node trong context list tại bước hiện tại.

Không dùng cú pháp Java như `&&`, `||` hoặc `!` trong XPath. Toán tử XPath là từ khóa `and`, `or` và hàm `not()`.

## 11. Dùng XPath trong Java bằng JAXP

API `javax.xml.xpath` cung cấp cách compile và evaluate biểu thức. Ví dụ sau parse XML thành DOM rồi lấy tối đa hai book tiếng Việt đầu tiên trong mỗi section:

```java
import java.io.StringReader;

import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;

import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;

public class XPathPositionExample {
    public static void main(String[] args) throws Exception {
        String xml =
                "<library>" +
                "  <section id='north'>" +
                "    <book id='n1' lang='vi'><title>Java</title></book>" +
                "    <book id='n2' lang='en'><title>XML</title></book>" +
                "    <book id='n3' lang='vi'><title>XPath</title></book>" +
                "  </section>" +
                "  <section id='south'>" +
                "    <book id='s1' lang='en'><title>Collections</title></book>" +
                "    <book id='s2' lang='vi'><title>Concurrency</title></book>" +
                "  </section>" +
                "</library>";

        DocumentBuilderFactory dbf =
                DocumentBuilderFactory.newInstance();
        dbf.setNamespaceAware(true);
        DocumentBuilder builder = dbf.newDocumentBuilder();
        Document document = builder.parse(
                new InputSource(new StringReader(xml)));

        XPath xpath = XPathFactory.newInstance().newXPath();
        XPathExpression expression = xpath.compile(
                "/library/section/book[@lang='vi'][position() <= 2]");

        NodeList books = (NodeList) expression.evaluate(
                document, XPathConstants.NODESET);

        for (int i = 0; i < books.getLength(); i++) {
            Element book = (Element) books.item(i);
            System.out.println(book.getAttribute("id"));
        }
    }
}
```

Kết quả là n1, n3 và s2. Predicate đầu tiên lọc theo lang trong từng section; predicate thứ hai giữ tối đa hai phần tử trong danh sách tiếng Việt đã lọc. Trong ví dụ này section north có hai book tiếng Việt, section south có một.

`XPathFactory` tạo provider XPath, `XPath` compile biểu thức thành `XPathExpression`, còn `evaluate()` chạy biểu thức trên context node. Dùng `XPathConstants.NODESET` khi kết quả là nhiều node; cast sang `NodeList` để duyệt.

Các kiểu kết quả thường dùng:

| QName | Kiểu Java khi evaluate |
| --- | --- |
| `XPathConstants.NODESET` | `NodeList` |
| `XPathConstants.NODE` | `Node` |
| `XPathConstants.STRING` | `String` |
| `XPathConstants.NUMBER` | `Double` |
| `XPathConstants.BOOLEAN` | `Boolean` |

Ví dụ đếm số book:

```java
Double count = (Double) xpath.evaluate(
        "count(//book)", document, XPathConstants.NUMBER);
System.out.println(count);
```

Ví dụ kiểm tra có book tiếng Việt hay không:

```java
Boolean exists = (Boolean) xpath.evaluate(
        "//book[@lang='vi']",
        document,
        XPathConstants.BOOLEAN);
```

## 12. Namespace và tên phần tử trong XPath

Nếu XML dùng namespace mặc định, tên phần tử không namespace trong XPath sẽ không tự động khớp với namespace đó. Ví dụ:

```xml
<library xmlns="urn:books">
  <book lang="vi"><title>Java</title></book>
</library>
```

Biểu thức `//book` không chọn book trong ví dụ này vì XPath 1.0 xem tên không có prefix là tên thuộc no-namespace. Cần gán prefix trong `NamespaceContext`:

```java
xpath.setNamespaceContext(new NamespaceContext() {
    public String getNamespaceURI(String prefix) {
        if ("b".equals(prefix)) {
            return "urn:books";
        }
        return XMLConstants.NULL_NS_URI;
    }

    public String getPrefix(String namespaceURI) {
        if ("urn:books".equals(namespaceURI)) {
            return "b";
        }
        return null;
    }

    public Iterator getPrefixes(String namespaceURI) {
        if ("urn:books".equals(namespaceURI)) {
            return Collections.singleton("b").iterator();
        }
        return Collections.emptyList().iterator();
    }
});

XPathExpression expression = xpath.compile(
        "/b:library/b:book[@lang='vi'][1]");
```

Đoạn code cần các import `javax.xml.namespace.NamespaceContext`, `javax.xml.XMLConstants`, `java.util.Collections` và `java.util.Iterator`. Prefix b là alias do ứng dụng chọn; nó không cần giống prefix trong tài liệu XML, chỉ cần ánh xạ đúng namespace URI.

Hãy đặt `NamespaceContext` trước khi compile expression. Với biểu thức có namespace, predicate vẫn tính position trong nhóm node phù hợp sau khi bước tên phần tử đã được giải quyết qua namespace URI.

## 13. Truyền giá trị bằng XPathVariableResolver

Không ghép trực tiếp input người dùng vào chuỗi XPath. Nếu cần lọc theo giá trị động, dùng variable:

```java
final String requestedLanguage = "vi";

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName variableName) {
        if ("lang".equals(variableName.getLocalPart())) {
            return requestedLanguage;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "//book[@lang=$lang][position() <= 2]");
```

Ví dụ cần import `javax.xml.xpath.XPathVariableResolver` và `javax.xml.namespace.QName`. Biến `$lang` được resolver cung cấp khi biểu thức chạy. Cách này giữ giá trị dữ liệu tách khỏi cú pháp XPath, tránh lỗi quote và giảm nguy cơ XPath injection do nối chuỗi input vào expression.

Resolver phải trả kiểu Java phù hợp với giá trị XPath cần dùng. Nếu expression dùng biến không được resolver hỗ trợ, hãy xử lý rõ ràng thay vì trả dữ liệu mặc định có thể làm truy vấn sai.

## 14. Giới hạn XPath 1.0 và phiên bản Java

JAXP `javax.xml.xpath` chuẩn hóa XPath 1.0. Những ví dụ `position()`, `last()`, predicate, axis và phép toán trong bài đều thuộc XPath 1.0.

Một số điểm cần phân biệt:

- API JAXP XPath có từ Java 5 và vẫn tồn tại trong JDK hiện đại.
- XPath 2.0 và XPath 3.x không phải ngôn ngữ được API JAXP XPath chuẩn này cung cấp.
- Nếu ứng dụng cần tính năng XPath mới hơn như sequence, type system phong phú hoặc hàm nâng cao, cần chọn engine tương thích như Saxon và kiểm tra phiên bản, license, bảo trì của thư viện.
- Không trộn cú pháp XPath 2.0/3.x vào expression chạy bằng provider chỉ hỗ trợ XPath 1.0.

`javax.xml.xpath` không phải API legacy chỉ vì được giới thiệu từ Java 5. Nó vẫn là lựa chọn chuẩn khi nhu cầu phù hợp XPath 1.0 và JAXP.

## 15. Lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Nghĩ position bắt đầu từ 0 | XPath đánh số vị trí từ 1 | Dùng `[1]` cho phần tử đầu |
| Nghĩ `//book[1]` là book đầu tiên toàn tài liệu | Predicate chạy trong từng nhóm context phù hợp | Dùng `(//book)[1]` nếu cần một node đầu toàn cục |
| Nghĩ `//book[last()]` là book cuối toàn tài liệu | last() áp dụng trong từng context list | Dùng `(//book)[last()]` cho kết quả cuối toàn cục |
| Đảo thứ tự predicate tùy ý | Predicate sau dùng danh sách đã lọc trước đó | Xác định thứ tự lọc và position rõ ràng |
| Dùng `[0]` để lấy phần tử đầu | Không có context position 0 | Dùng `[1]` |
| Nhầm forward và reverse axis | `[1]` trên reverse axis lấy node gần nhất theo hướng ngược | Hiểu thứ tự trục trước khi dùng position |
| Dùng `&&` hoặc `||` | Không phải toán tử XPath | Dùng `and`, `or`, `not()` |
| Dùng tên phần tử không prefix với XML có default namespace | XPath 1.0 không tự áp namespace mặc định | Thiết lập NamespaceContext và dùng prefix |
| Ép kiểu evaluate sai | QName xác định kiểu kết quả Java | Dùng đúng XPathConstants và kiểu cast |
| Nối input vào XPath expression | Có thể lỗi quote hoặc XPath injection | Dùng XPathVariableResolver |
| Cho rằng JAXP cung cấp XPath 2.0/3.x | API chuẩn này định nghĩa XPath 1.0 | Chọn engine khác nếu cần ngôn ngữ mới hơn |

## 16. Bài tập thực hành

### Bài 1 — Vị trí bắt đầu từ đâu?

Trong XPath, biểu thức `/library/section/book[1]` chọn phần tử ở vị trí nào?

**Đáp án:** book đầu tiên trong từng section, vì position bắt đầu từ 1 và context list được tạo riêng cho mỗi section.

### Bài 2 — Một phần tử đầu toàn cục

Muốn lấy một book đầu tiên trong toàn bộ tài liệu, dùng `//book[1]` hay `(//book)[1]`?

**Đáp án:** dùng `(//book)[1]`. Biểu thức không có ngoặc chọn book đầu tiên trong từng nhóm anh em.

### Bài 3 — Predicate tuần tự

Với XML mẫu, kết quả của `//book[@lang='vi'][1]` và `//book[1][@lang='vi']` khác nhau thế nào?

**Đáp án:** biểu thức đầu chọn n1 và s2; biểu thức sau chỉ chọn n1 vì book đầu tiên của section south là s1 có lang=en.

### Bài 4 — Chọn phần tử cuối

Khác biệt giữa `//book[last()]` và `(//book)[last()]` là gì?

**Đáp án:** biểu thức đầu chọn book cuối trong từng nhóm anh em (n3, s2); biểu thức sau chọn book cuối toàn bộ kết quả (s2).

### Bài 5 — Reverse axis

Tại sao `preceding-sibling::book[1]` lấy book gần nhất đứng trước node hiện tại?

**Đáp án:** preceding-sibling là reverse axis, nên context position 1 là node gần nhất theo hướng trục.

### Bài 6 — Lọc theo vị trí lẻ

Viết XPath chọn các book ở vị trí lẻ trong từng section.

**Đáp án:** `/library/section/book[position() mod 2 = 1]`.

### Bài 7 — Java evaluate

Khi expression trả về nhiều phần tử, nên dùng XPathConstants nào và cast sang kiểu gì?

**Đáp án:** dùng `XPathConstants.NODESET` và cast kết quả thành `NodeList`.

### Bài 8 — Giá trị động

Vì sao nên dùng XPathVariableResolver khi lọc theo ngôn ngữ do người dùng chọn?

**Đáp án:** resolver truyền giá trị như dữ liệu riêng, không ghép vào cú pháp expression; nhờ đó tránh lỗi quote và giảm nguy cơ XPath injection.

## Ghi nhớ

- Predicate `[...]` lọc node theo điều kiện; `position()` là vị trí hiện tại và `last()` là kích thước context list, đều bắt đầu từ 1.
- `book[1]` là cách viết ngắn của `book[position() = 1]`; `book[0]` không chọn node nào.
- Predicate được áp dụng tuần tự từ trái sang phải; predicate sau dùng context list đã lọc.
- `//book[1]` chọn book đầu trong từng nhóm anh em; `(//book)[1]` chọn book đầu toàn bộ kết quả.
- `last()` cũng phụ thuộc context: `//book[last()]` theo từng nhóm, `(//book)[last()]` toàn cục.
- Trên reverse axis như `preceding-sibling::` và `ancestor::`, position 1 là node gần nhất theo hướng trục.
- JAXP `javax.xml.xpath` có từ Java 5 và chuẩn hóa XPath 1.0; dùng NamespaceContext cho XML có namespace.
- Dùng XPathVariableResolver cho giá trị động, không nối input người dùng trực tiếp vào expression.
- Nếu cần XPath 2.0/3.x, chọn engine hỗ trợ riêng; không giả định provider JAXP XPath 1.0 có cú pháp đó.
