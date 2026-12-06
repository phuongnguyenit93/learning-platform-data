# Hàm xử lý chuỗi, số và điều kiện trong XPath

## 1. Bối cảnh và mục tiêu

XPath là ngôn ngữ biểu thức để chọn node và tính giá trị từ cây XML. Ngoài đường dẫn như `/catalog/product`, XPath còn có các hàm xử lý chuỗi, số, boolean và các hàm phụ thuộc vị trí. Chúng thường được dùng trong predicate để lọc node theo nội dung, trạng thái hoặc điều kiện nghiệp vụ.

Trong Java 5, JAXP cung cấp API `javax.xml.xpath` để biên dịch và đánh giá biểu thức XPath. API chuẩn này hỗ trợ XPath 1.0 trong môi trường Java 5. Các hàm trong bài tập trung vào XPath 1.0 vì đây là phạm vi phù hợp với API nền tảng được đưa vào từ Java 5 và vẫn có mặt trong nhiều hệ thống tích hợp XML.

Một biểu thức XPath có thể:

- Chuẩn hóa khoảng trắng trước khi so sánh chuỗi.
- Tìm node có tên bắt đầu bằng tiền tố hoặc chứa từ khóa.
- Chuyển text thành số để so sánh, cộng tổng hoặc làm tròn.
- Kiểm tra thuộc tính, node tồn tại và trạng thái boolean.
- Lọc theo vị trí hiện tại hoặc node cuối trong tập kết quả.

Sau bài học, bạn có thể:

- Dùng các hàm chuỗi phổ biến trong XPath 1.0.
- Hiểu cách XPath chuyển đổi giữa string, number, boolean và node-set.
- Dùng hàm số và nhận diện giá trị NaN.
- Viết predicate kết hợp điều kiện and, or, not.
- Hiểu position() và last() trong ngữ cảnh lọc.
- Nhận biết khác biệt quan trọng khi so sánh node-set.
- Đánh giá biểu thức bằng JAXP XPath trong Java.
- Tránh dùng nhầm hàm chỉ có ở XPath 2.0 trở lên.

## 2. Dữ liệu XML dùng trong ví dụ

Các ví dụ dùng tài liệu catalog nhỏ:

~~~xml
<catalog>
  <product id="p-100" active="true">
    <name>  Java Fundamentals  </name>
    <category>book</category>
    <price>19.90</price>
    <stock>12</stock>
  </product>
  <product id="p-200" active="false">
    <name>XPath Pocket Guide</name>
    <category>book</category>
    <price>8.50</price>
    <stock>0</stock>
  </product>
  <product id="p-300" active="true">
    <name>XML Parser</name>
    <category>software</category>
    <price>49.95</price>
    <stock>5</stock>
  </product>
</catalog>
~~~

Đường dẫn /catalog/product chọn ba node product. Biểu thức có predicate đặt trong dấu ngoặc vuông để giữ lại các node thỏa điều kiện:

~~~xpath
/catalog/product[price >= 10]
~~~

Biểu thức trên chọn các product có price lớn hơn hoặc bằng 10. XPath tự chuyển nội dung text của node price sang number khi thực hiện phép so sánh số trong ngữ cảnh này.

## 3. Hàm chuỗi trong XPath 1.0

Hàm chuỗi nhận và trả string, hoặc chuyển giá trị khác sang string theo quy tắc XPath. Các hàm thường dùng:

| Hàm | Công dụng |
| --- | --- |
| `string(value)` | Chuyển giá trị sang chuỗi. |
| `concat(a, b, ...)` | Nối các chuỗi. |
| `starts-with(text, prefix)` | Kiểm tra chuỗi bắt đầu bằng tiền tố. |
| `contains(text, part)` | Kiểm tra chuỗi có chứa đoạn con. |
| `substring-before(text, marker)` | Lấy phần trước lần xuất hiện đầu tiên của marker. |
| `substring-after(text, marker)` | Lấy phần sau lần xuất hiện đầu tiên của marker. |
| `substring(text, start, length?)` | Lấy chuỗi con theo vị trí XPath. |
| `string-length(text?)` | Đếm số ký tự trong chuỗi. |
| `normalize-space(text?)` | Trim và gộp chuỗi khoảng trắng XML liên tiếp thành một dấu cách. |
| `translate(text, from, to)` | Thay từng ký tự theo bảng ánh xạ ký tự. |

### 3.1. string và concat

`string(value)` chuyển giá trị sang chuỗi theo kiểu XPath. Với node-set, nó lấy string-value của node đầu tiên theo document order; nó không nối text của mọi node trong tập.

~~~xpath
string(/catalog/product[1]/name)
~~~

Kết quả là text của name trong product đầu tiên, bao gồm khoảng trắng đầu/cuối nếu có. Dùng normalize-space nếu cần chuẩn hóa.

`concat` nối nhiều chuỗi:

~~~xpath
concat(normalize-space(/catalog/product[1]/name), ' (', /catalog/product[1]/@id, ')')
~~~

Kết quả:

~~~text
Java Fundamentals (p-100)
~~~

concat cần ít nhất hai đối số string. Nếu một đối số là node-set, XPath chuyển nó theo quy tắc string conversion.

### 3.2. starts-with và contains

`starts-with(text, prefix)` hữu ích khi lọc theo tiền tố:

~~~xpath
/catalog/product[starts-with(normalize-space(name), 'Java')]
~~~

`contains(text, part)` tìm đoạn con:

~~~xpath
/catalog/product[contains(normalize-space(name), 'Guide')]
~~~

Các phép kiểm tra này phân biệt chữ hoa/chữ thường. XPath 1.0 không có sẵn lower-case() hoặc upper-case(). Có thể dùng translate() cho bảng ký tự ASCII có giới hạn, hoặc chuẩn hóa dữ liệu ở tầng ứng dụng trước khi lưu XML.

### 3.3. substring-before và substring-after

Hai hàm này tách chuỗi theo marker đầu tiên:

~~~xpath
substring-before('user@example.com', '@')
substring-after('user@example.com', '@')
~~~

Kết quả lần lượt là user và example.com. Nếu marker không xuất hiện, kết quả là chuỗi rỗng.

Có thể dùng để lọc hoặc tách một phần mã:

~~~xpath
substring-before(/catalog/product[1]/@id, '-')
~~~

Kết quả là p. Với dữ liệu phức tạp, không nên xem các hàm này như parser định dạng đầy đủ; chúng chỉ tách theo chuỗi marker.

### 3.4. substring và chỉ số bắt đầu từ 1

XPath dùng vị trí chuỗi bắt đầu từ 1, khác với index bắt đầu từ 0 của Java:

~~~xpath
substring('12345', 2, 3)
~~~

Kết quả là 234. Đối số vị trí và độ dài được chuyển thành number và áp dụng quy tắc làm tròn của XPath. Khi viết biểu thức có vị trí động, hãy kiểm tra kỹ biên và giá trị âm.

### 3.5. string-length

~~~xpath
string-length(normalize-space(/catalog/product[1]/name))
~~~

Biểu thức đo độ dài tên sau khi chuẩn hóa khoảng trắng. Nếu bỏ normalize-space, khoảng trắng đầu/cuối cũng được tính.

### 3.6. normalize-space

normalize-space(text):

1. Loại bỏ khoảng trắng XML ở đầu chuỗi.
2. Loại bỏ khoảng trắng XML ở cuối chuỗi.
3. Gộp mỗi dãy khoảng trắng XML liên tiếp thành một dấu cách ASCII.

~~~xpath
normalize-space('  Java    Fundamentals  ')
~~~

Kết quả là Java Fundamentals. Khi không truyền đối số, hàm dùng string-value của context node hiện tại.

Hàm xử lý whitespace theo định nghĩa XML, không phải mọi ký tự Unicode được xem là khoảng trắng trong giao diện người dùng.

### 3.7. translate

translate(text, from, to) thay từng ký tự xuất hiện trong from bằng ký tự cùng vị trí trong to. Nếu ký tự có trong from nhưng không có vị trí tương ứng trong to, ký tự đó bị loại bỏ.

~~~xpath
translate('JAVA', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')
~~~

Kết quả là java. Đây là ánh xạ ký tự đơn giản, không phải chuyển đổi Unicode case đầy đủ, không xử lý locale và không thay thế biểu thức chính quy.

## 4. Chuyển đổi kiểu trong XPath 1.0

XPath 1.0 có bốn kiểu giá trị cơ bản:

- node-set: tập node được chọn.
- string: chuỗi ký tự.
- number: số theo mô hình số của XPath 1.0.
- boolean: true hoặc false.

Các hàm chuyển đổi tường minh:

| Hàm | Chuyển đổi |
| --- | --- |
| string(value) | Sang string. |
| number(value) | Sang number. |
| boolean(value) | Sang boolean. |

XPath cũng tự chuyển kiểu trong nhiều phép toán và so sánh. Khi biểu thức có cả node-set, chuỗi và số, nên viết rõ hàm chuyển đổi để người đọc hiểu ý định.

### 4.1. Chuyển node text thành number

~~~xpath
number(/catalog/product[1]/price)
~~~

Kết quả là số 19.9. Giá trị text của node được chuyển thành number để có thể so sánh hoặc tính toán.

### 4.2. Chuyển giá trị thành boolean

Quy tắc chuyển đổi boolean quan trọng:

| Kiểu đầu vào | Giá trị false | Giá trị true |
| --- | --- | --- |
| string | Chuỗi rỗng | Chuỗi không rỗng |
| number | 0 hoặc NaN | Số khác 0 và không phải NaN |
| node-set | Tập rỗng | Tập có ít nhất một node |
| boolean | false | true |

Ví dụ:

~~~xpath
boolean(/catalog/product[@active='true'])
~~~

Biểu thức trả true nếu có ít nhất một product có thuộc tính active bằng chuỗi true.

Lưu ý: chuỗi false vẫn là chuỗi không rỗng nên boolean('false') trả true. Nếu XML lưu trạng thái dưới dạng text true/false, hãy so sánh nội dung:

~~~xpath
/catalog/product[@active = 'true']
~~~

Không dùng boolean(@active) để kiểm tra giá trị văn bản có bằng true hay không; biểu thức đó chỉ kiểm tra thuộc tính có tồn tại và có string-value không rỗng.

## 5. Hàm số trong XPath 1.0

Các hàm số phổ biến:

| Hàm | Công dụng |
| --- | --- |
| number(value?) | Chuyển sang number; không chuyển đổi được thì nhận NaN. |
| sum(node-set) | Cộng các giá trị số của string-value trong tập node. |
| floor(number) | Số nguyên lớn nhất không vượt quá giá trị đầu vào. |
| ceiling(number) | Số nguyên nhỏ nhất không nhỏ hơn giá trị đầu vào. |
| round(number) | Làm tròn đến số nguyên gần nhất theo quy tắc XPath 1.0. |

### 5.1. number và NaN

~~~xpath
number('19.95')
number('not-a-number')
~~~

Biểu thức đầu trả về 19.95. Biểu thức thứ hai trả về NaN (Not a Number), không ném exception XPath chỉ vì nội dung không phải số.

Các phép so sánh số với NaN thường không cho kết quả true. Ví dụ:

~~~xpath
number('abc') > 0
~~~

Kết quả là false. Vì thế, nếu dữ liệu XML có thể chứa text không phải số, không nên chỉ lọc price > 0 rồi cho rằng mọi node còn lại đã được xác thực số. Hãy xác thực dữ liệu ở tầng ứng dụng hoặc thiết kế điều kiện kiểm tra phù hợp.

### 5.2. sum

~~~xpath
sum(/catalog/product/price)
~~~

Kết quả là tổng giá trị số của các node price. Nếu string-value của một node không thể chuyển thành number, kết quả sum có thể là NaN.

Có thể dùng sum trong predicate hoặc khi evaluate kiểu NUMBER ở Java:

~~~xpath
sum(/catalog/product[category='book']/price)
~~~

### 5.3. floor, ceiling và round

~~~xpath
floor(3.8)
ceiling(3.2)
round(3.5)
round(-1.5)
~~~

Kết quả lần lượt là 3, 4, 4 và -1. Trong XPath 1.0, trường hợp đúng nửa được làm tròn về phía dương vô cùng; do đó round(-1.5) là -1.

Không nhầm round() của XPath với mọi API làm tròn trong Java hoặc quy tắc tiền tệ. Khi tính tiền trong Java, hãy dùng BigDecimal và RoundingMode theo chính sách nghiệp vụ; không dựa vào round() của XPath để quyết định số tiền ghi sổ.

## 6. Điều kiện và predicate

Predicate đặt trong dấu ngoặc vuông lọc node theo biểu thức boolean. Biểu thức có thể dùng:

- So sánh: =, !=, <, <=, >, >=.
- Kết hợp: and, or.
- Phủ định: not(expression).
- Hằng boolean: true(), false().
- Hàm kiểm tra: contains, starts-with, boolean, count, position, last.

Ví dụ chọn sách đang active:

~~~xpath
/catalog/product[category='book' and @active='true']
~~~

Chọn sản phẩm hết hàng:

~~~xpath
/catalog/product[number(stock)=0]
~~~

Chọn sản phẩm không có thuộc tính active:

~~~xpath
/catalog/product[not(@active)]
~~~

Predicate được đánh giá trong context của từng node đang xét. Trong predicate của product, đường dẫn tương đối price có nghĩa là node price con của product hiện tại.

### 6.1. and, or và not

~~~xpath
/catalog/product[
  @active='true'
  and number(price) >= 10
  and number(stock) > 0
]
~~~

Chọn sản phẩm active, có giá ít nhất 10 và còn hàng.

~~~xpath
/catalog/product[
  category='book' or category='software'
]
~~~

Chọn sách hoặc phần mềm.

~~~xpath
/catalog/product[not(category='book')]
~~~

Chọn product không có node category có giá trị bằng book. Nếu category có nhiều node con cùng tên, cần hiểu quy tắc node-set comparison ở phần sau.

### 6.2. Kiểm tra node tồn tại khác kiểm tra giá trị

~~~xpath
/catalog/product[stock]
~~~

Biểu thức kiểm tra có node stock hay không; nó không kiểm tra stock lớn hơn 0. Trong dữ liệu mẫu, product có stock bằng 0 vẫn thỏa predicate vì node tồn tại.

Muốn kiểm tra số lượng dương:

~~~xpath
/catalog/product[number(stock) > 0]
~~~

Muốn kiểm tra text không rỗng sau chuẩn hóa:

~~~xpath
/catalog/product[string-length(normalize-space(name)) > 0]
~~~

## 7. So sánh node-set có quy tắc riêng

Một node-set có thể chứa nhiều node. Trong XPath 1.0, so sánh node-set với string hoặc number thường mang ý nghĩa tồn tại: biểu thức đúng nếu có ít nhất một node thỏa phép so sánh sau chuyển kiểu.

Ví dụ:

~~~xpath
/catalog/product/price = '19.90'
~~~

Kết quả true nếu có ít nhất một node price có string-value bằng 19.90.

So sánh node-set với number:

~~~xpath
/catalog/product/price > 10
~~~

Kết quả true nếu có ít nhất một price khi chuyển sang number lớn hơn 10.

### 7.1. = và != không luôn là phủ định của nhau với node-set

Giả sử node-set có hai giá trị 10 và 20:

- price = 10 là true vì có một node bằng 10.
- price != 10 cũng là true vì có một node khác 10 (giá trị 20).

Do đó, cả hai biểu thức có thể cùng true khi node-set có nhiều node. Nếu muốn khẳng định không có node nào bằng 10, viết:

~~~xpath
not(price = 10)
~~~

Đây là khác biệt quan trọng khi XML có phần tử lặp hoặc đường dẫn trả về nhiều node. Đừng suy luận != luôn tương đương not(=) trong trường hợp node-set.

### 7.2. So sánh node-set với node-set

~~~xpath
/catalog/product/category = /catalog/filter/category
~~~

Phép so sánh trả true nếu tồn tại một cặp node từ hai node-set có string-value bằng nhau. Nó không so sánh hai tập như cấu trúc dữ liệu set trong Java và không yêu cầu các tập có cùng số phần tử.

Khi cần điều kiện phức tạp hơn, hãy diễn đạt rõ node nào cần tồn tại bằng predicate hoặc hàm count().

## 8. position() và last() trong predicate

position() trả vị trí của context node trong context node-set hiện tại; last() trả kích thước của context node-set đó. Hai hàm này thường dùng để lấy node đầu, node cuối hoặc một đoạn theo vị trí.

~~~xpath
/catalog/product[position() = 1]
/catalog/product[position() = last()]
/catalog/product[position() <= 2]
~~~

Các biểu thức lần lượt chọn product đầu tiên, product cuối cùng và hai product đầu tiên trong tập product con của catalog.

### 8.1. [1] và (path)[1] có thể khác nhau

~~~xpath
//product[1]
(//product)[1]
~~~

//product[1] chọn product là phần tử product đầu tiên trong context node-set của từng parent phù hợp; nếu có nhiều parent, có thể nhận nhiều node. (//product)[1] chọn node product đầu tiên trong toàn bộ kết quả của biểu thức //product.

Khi mục tiêu là lấy một node duy nhất trong toàn bộ kết quả, ngoặc quanh path giúp thể hiện rõ ý định.

### 8.2. position phụ thuộc context

Trong:

~~~xpath
/catalog/product[price > 10][position() = 1]
~~~

Predicate thứ hai được đánh giá trên tập node còn lại sau predicate thứ nhất. Vì vậy nó chọn product đầu tiên trong số các product có price lớn hơn 10, không nhất thiết là product đầu tiên ban đầu.

Thứ tự predicate và context có thể ảnh hưởng kết quả; hãy chia biểu thức dài thành các bước nhỏ khi cần debug.

## 9. Kết hợp hàm chuỗi, số và điều kiện

Một biểu thức có thể kết hợp nhiều nhóm hàm:

~~~xpath
/catalog/product[
  starts-with(normalize-space(name), 'Java')
  and category='book'
  and number(price) >= 10
  and number(stock) > 0
]
~~~

Biểu thức chọn sách có tên sau chuẩn hóa bắt đầu bằng Java, giá từ 10 trở lên và còn hàng.

Một ví dụ tìm sản phẩm có mã theo tiền tố:

~~~xpath
/catalog/product[
  starts-with(@id, 'p-')
  and string-length(@id) > 4
  and not(@archived='true')
]
~~~

Biểu thức kiểm tra tên không rỗng và giá nằm trong khoảng:

~~~xpath
/catalog/product[
  string-length(normalize-space(name)) > 0
  and number(price) >= 10
  and number(price) <= 50
]
~~~

Với dữ liệu số không đáng tin cậy, hãy nhớ number(price) có thể là NaN. Predicate so sánh số sẽ không chọn node đó, nhưng đây không thay thế validation schema hoặc kiểm tra dữ liệu ở tầng nhập.

## 10. Đánh giá XPath bằng JAXP trong Java 5

Java 5 cung cấp API javax.xml.xpath. Có thể compile biểu thức một lần rồi evaluate trên tài liệu XML:

~~~java
import java.io.StringReader;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;

String xml =
        "<catalog>"
      + "<product active='true'><name>Java Basics</name>"
      + "<category>book</category><price>19.90</price><stock>12</stock></product>"
      + "<product active='false'><name>XPath Guide</name>"
      + "<category>book</category><price>8.50</price><stock>0</stock></product>"
      + "</catalog>";

DocumentBuilderFactory dbf = DocumentBuilderFactory.newInstance();
DocumentBuilder db = dbf.newDocumentBuilder();
Document document = db.parse(
        new InputSource(new StringReader(xml)));

XPath xpath = XPathFactory.newInstance().newXPath();
XPathExpression expression = xpath.compile(
        "/catalog/product[normalize-space(name)='Java Basics'"
      + " and number(price) >= 10 and number(stock) > 0]/name");

NodeList names = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);

for (int i = 0; i < names.getLength(); i++) {
    System.out.println(names.item(i).getTextContent());
}
~~~

Ví dụ minh họa cách kết nối XPath 1.0 với DOM:

1. Parse XML thành DOM Document.
2. Tạo XPath từ XPathFactory.
3. Compile biểu thức thành XPathExpression.
4. Evaluate với kiểu kết quả NODESET.
5. Duyệt các node được chọn.

Đây là các API Java 5. Trong ứng dụng thực tế, cấu hình parser XML theo chính sách bảo mật của hệ thống, giới hạn nguồn XML và xử lý exception parse/compile/evaluate phù hợp. Ví dụ trên tập trung vào XPath, chưa phải cấu hình parser production.

### 10.1. Chọn kiểu kết quả khi evaluate

JAXP định nghĩa các kiểu kết quả thông dụng:

| XPathConstants | Kiểu Java nhận được |
| --- | --- |
| STRING | String |
| NUMBER | Double |
| BOOLEAN | Boolean |
| NODE | Node |
| NODESET | NodeList |

Ví dụ:

~~~java
String firstName = (String) xpath.evaluate(
        "normalize-space(/catalog/product[1]/name)",
        document, XPathConstants.STRING);

Double totalPrice = (Double) xpath.evaluate(
        "sum(/catalog/product/price)",
        document, XPathConstants.NUMBER);

Boolean hasActive = (Boolean) xpath.evaluate(
        "boolean(/catalog/product[@active='true'])",
        document, XPathConstants.BOOLEAN);
~~~

NUMBER được ánh xạ sang Double, không phải BigDecimal. Nếu giá trị dùng cho tiền tệ hoặc phép tính cần decimal chính xác, không lấy Double này làm nguồn tính toán tài chính; hãy đọc text phù hợp và chuyển sang BigDecimal trong Java với chính sách kiểm tra riêng.

### 10.2. Dùng biến XPath thay cho nối input vào biểu thức

Nếu một phần điều kiện đến từ input người dùng, không nối trực tiếp input vào chuỗi XPath. Việc nối chuỗi có thể làm thay đổi cấu trúc biểu thức và tạo XPath injection.

JAXP hỗ trợ variable resolver:

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPathVariableResolver;

final String requestedName = userSuppliedName;

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("productName".equals(name.getLocalPart())) {
            return requestedName;
        }
        return null;
    }
});

XPathExpression byName = xpath.compile(
        "/catalog/product[name = $productName]");
~~~

Biến được truyền như giá trị dữ liệu, không được diễn giải thành cú pháp XPath. Trong hệ thống có nhiều biểu thức hoặc nhiều bộ giá trị, quản lý resolver theo từng request hoặc từng evaluator để tránh dùng nhầm giá trị giữa các lần thực thi.

## 11. Giới hạn XPath 1.0 và các hàm không có sẵn

API javax.xml.xpath của Java 5 hướng tới XPath 1.0. Không mặc định các hàm trong XPath 2.0 hoặc 3.1 có sẵn:

| Hàm/cú pháp | XPath 1.0 chuẩn | Ghi chú |
| --- | --- | --- |
| contains, starts-with, normalize-space | Có | Dùng trực tiếp. |
| translate | Có | Ánh xạ ký tự đơn giản. |
| matches() | Không | Hàm regular expression của XPath 2.0+. |
| ends-with() | Không | XPath 2.0+. |
| lower-case(), upper-case() | Không | XPath 2.0+. |
| if (...) then ... else ... | Không | Conditional expression của XPath 2.0+. |
| distinct-values() | Không | XPath 2.0+. |
| Sequence và toán tử ! | Không | Cú pháp XPath 2.0/3.1. |

Nếu cần các khả năng này, phải chọn engine XPath có hỗ trợ phiên bản tương ứng và xác nhận hợp đồng triển khai. Không đưa biểu thức XPath 2.0 vào JAXP XPath 1.0 rồi kỳ vọng mọi JDK xử lý giống nhau.

## 12. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| string(node-set) nối text của mọi node. | Nó lấy string-value của node đầu tiên theo document order. |
| boolean('false') là false. | Chuỗi không rỗng luôn chuyển thành true. |
| boolean(@active) kiểm tra text bằng true. | Nó kiểm tra thuộc tính tồn tại và có chuỗi không rỗng; hãy so sánh @active='true'. |
| normalize-space loại mọi Unicode whitespace. | Nó xử lý whitespace theo định nghĩa XML. |
| substring dùng index bắt đầu từ 0. | XPath dùng vị trí chuỗi bắt đầu từ 1. |
| translate là regex replace hoặc Unicode case folding. | Nó ánh xạ từng ký tự theo hai chuỗi bảng. |
| number('abc') ném exception. | XPath trả NaN; các so sánh số thông thường với NaN không thành true. |
| sum bỏ qua text không phải số. | Giá trị không chuyển đổi được có thể làm tổng thành NaN. |
| round(-1.5) trả -2. | XPath 1.0 làm tròn trường hợp nửa về phía dương vô cùng, kết quả là -1. |
| node-set != value luôn là phủ định của node-set = value. | Với nhiều node, cả hai có thể true vì mỗi phép so sánh có thể tìm thấy node khác nhau. |
| [1] luôn là node đầu tiên trong toàn bộ kết quả //. | Context và vị trí predicate quyết định tập được đánh giá; (//x)[1] có nghĩa khác //x[1]. |
| XPathConstants.NUMBER trả BigDecimal. | JAXP trả Double; cần chuyển đổi có kiểm soát nếu nghiệp vụ yêu cầu decimal. |
| JAXP XPath 1.0 có matches hoặc lower-case. | Đây là hàm của XPath 2.0+; cần engine hỗ trợ phiên bản tương ứng. |
| Nối input vào chuỗi XPath là an toàn. | Input có thể thay đổi cú pháp; dùng variable resolver. |

## 13. Bài tập tự kiểm tra

**Câu 1.** Hàm nào loại khoảng trắng đầu/cuối và gộp chuỗi whitespace XML liên tiếp?

**Đáp án:** normalize-space().

**Câu 2.** boolean('false') trả về gì?

**Đáp án:** true, vì string không rỗng được chuyển thành true.

**Câu 3.** number('abc') trả về gì trong XPath 1.0?

**Đáp án:** NaN, không phải exception chỉ vì chuỗi không phải số.

**Câu 4.** Vì sao price != 10 có thể cùng true với price = 10?

**Đáp án:** Nếu node-set có nhiều node, một node có thể bằng 10 và một node khác không bằng 10; hai phép so sánh đều đúng theo quy tắc tồn tại.

**Câu 5.** substring('12345', 2, 3) trả về gì?

**Đáp án:** 234; vị trí XPath bắt đầu từ 1.

**Câu 6.** round(-1.5) trả về gì theo XPath 1.0?

**Đáp án:** -1, vì trường hợp đúng nửa được làm tròn về phía dương vô cùng.

**Câu 7.** JAXP XPathConstants.NUMBER trả kiểu Java nào?

**Đáp án:** Double.

**Câu 8.** Vì sao nên dùng XPath variable thay vì nối input người dùng vào biểu thức?

**Đáp án:** Variable giữ input như dữ liệu, tránh để input thay đổi cấu trúc biểu thức và giảm nguy cơ XPath injection.

## Ghi nhớ

XPath 1.0 cung cấp hàm chuỗi như normalize-space, contains, starts-with, substring và translate; hàm số như number, sum, floor, ceiling, round; cùng chuyển đổi boolean và predicate với and, or, not, position, last. Cần hiểu rõ chuyển đổi kiểu, NaN và quy tắc so sánh node-set. Trong Java 5, JAXP javax.xml.xpath đánh giá XPath và ánh xạ kết quả sang String, Double, Boolean, Node hoặc NodeList. Dùng variable resolver cho input động và không giả định các hàm XPath 2.0+ có sẵn trong engine XPath 1.0.

### Tài liệu tham khảo

- [Java SE API — javax.xml.xpath](https://docs.oracle.com/javase/8/docs/api/javax/xml/xpath/package-summary.html): API JAXP để compile và evaluate XPath.
- [Java SE API — XPathConstants](https://docs.oracle.com/javase/8/docs/api/javax/xml/xpath/XPathConstants.html): các kiểu kết quả STRING, NUMBER, BOOLEAN, NODE và NODESET.
- [W3C XPath 1.0 Recommendation](https://www.w3.org/TR/1999/REC-xpath-19991116/): kiểu dữ liệu, hàm chuỗi, hàm số, boolean, predicate và quy tắc so sánh.
