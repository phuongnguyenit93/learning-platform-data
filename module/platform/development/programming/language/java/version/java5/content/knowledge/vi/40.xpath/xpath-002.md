# Đường dẫn, trục, thuộc tính và lựa chọn nút XML

## 1. XPath dùng để chọn dữ liệu trong cây XML

XPath là ngôn ngữ biểu thức để định vị và chọn nút trong tài liệu XML. Thay vì duyệt từng phần tử bằng nhiều vòng lặp DOM, ta có thể mô tả vị trí cần tìm bằng một biểu thức như `/orders/order[@status='OPEN']` hoặc `//item[@sku='A-10']`.

Java cung cấp API chuẩn trong package `javax.xml.xpath` từ Java 5. API này cho phép tạo bộ đánh giá XPath, biên dịch biểu thức, chọn một nút hoặc tập nút, và chuyển kết quả thành chuỗi, số hoặc boolean. Provider XPath mặc định của Java SE triển khai XPath 1.0; cú pháp và hàm trong bài được giới hạn theo phiên bản này.

Các khái niệm chính:

- Location path xác định đường đi qua cây XML.
- Axis xác định hướng đi từ nút ngữ cảnh, như child, parent hoặc descendant.
- Node test chọn loại nút hoặc tên nút tại mỗi bước.
- Predicate lọc các nút theo thuộc tính, nội dung, vị trí hoặc điều kiện khác.
- Namespace context ánh xạ prefix trong biểu thức sang namespace URI.
- `XPathExpression` cho phép biên dịch biểu thức và đánh giá nhiều lần.

XPath 1.0 và JAXP vẫn hữu ích trong Java hiện đại khi làm việc với XML có cấu trúc. Nếu cần tính năng XPath 2.0/3.1, phải chọn một implementation bổ sung phù hợp; không giả định provider XPath mặc định của JDK hỗ trợ các phiên bản đó.

## 2. Ví dụ cây XML dùng trong bài

Xét tài liệu đơn hàng:

~~~xml
<orders>
  <order id="O-101" status="OPEN">
    <customer>
      <name>Lan</name>
    </customer>
    <item sku="KB-01" quantity="2">
      <name>Keyboard</name>
      <price>49.50</price>
    </item>
    <item sku="MS-02" quantity="1">
      <name>Mouse</name>
      <price>19.00</price>
    </item>
  </order>
  <order id="O-102" status="CLOSED">
    <customer>
      <name>Minh</name>
    </customer>
    <item sku="HD-03" quantity="1">
      <name>Headset</name>
      <price>79.00</price>
    </item>
  </order>
</orders>
~~~

Một số biểu thức XPath có thể áp dụng:

| Biểu thức | Kết quả mong muốn |
| --- | --- |
| `/orders` | Phần tử gốc `orders` |
| `/orders/order` | Các phần tử `order` trực tiếp |
| `//item` | Mọi phần tử `item` ở mọi độ sâu |
| `/orders/order/@id` | Các thuộc tính `id` của order |
| `//item[@sku='KB-01']` | Item có SKU KB-01 |
| `//order[@status='OPEN']/customer/name` | Tên khách của đơn OPEN |
| `count(//item)` | Số phần tử item |

XPath làm việc trên cây XML, không phải chuỗi văn bản thuần. Việc chọn nút phụ thuộc cấu trúc, tên phần tử, namespace và vị trí trong cây.

## 3. Location path tuyệt đối và tương đối

Một location path gồm một hoặc nhiều step nối với nhau bằng dấu `/`.

- Path bắt đầu bằng `/` là đường dẫn tuyệt đối, bắt đầu từ document node.
- Path không bắt đầu bằng `/` là đường dẫn tương đối, bắt đầu từ context node.
- `.` đại diện context node hiện tại.
- `..` chọn parent node.
- `//` là cú pháp viết tắt để đi qua các descendant ở mọi độ sâu.

~~~text
/orders/order
order/item
.
/..
 //item
~~~

Ví dụ:

- `/orders/order/item` chọn item là con trực tiếp của order dưới orders.
- `order/item` tìm đường dẫn tương đối từ context node.
- `//item` tìm mọi item ở mọi độ sâu bên dưới context node.
- `./item` chọn item con trực tiếp của context node.
- `../order` đi lên parent rồi chọn order con của parent đó.

`//` không có nghĩa "mọi nút có tên item ở bất kỳ nơi nào trong toàn bộ file" trong mọi ngữ cảnh. Nó bắt đầu từ context node hiện tại; với context là document node, `//item` thường được dùng để tìm item trên toàn tài liệu.

## 4. Các loại node trong XPath

XPath 1.0 mô hình hóa XML thành cây gồm nhiều loại node:

| Loại node | Ví dụ | Node test thường dùng |
| --- | --- | --- |
| Root/document node | Toàn bộ tài liệu XML | `/` |
| Element node | `<order>` | `order`, `*` |
| Attribute node | `id="O-101"` | `@id`, `@*` |
| Text node | Nội dung `Lan` | `text()` |
| Comment node | `<!-- note -->` | `comment()` |
| Processing instruction | `<?target data?>` | `processing-instruction()` |
| Bất kỳ node nào | Node thuộc nhiều loại | `node()` |

Root node và document element là hai khái niệm khác nhau. `/` chọn document node; `/orders` chọn phần tử gốc tên orders nằm bên trong document node.

Attribute node không phải child node của element theo các trục child/descendant. Muốn chọn thuộc tính phải dùng axis attribute, thường viết tắt bằng `@`.

## 5. Chọn phần tử bằng tên và wildcard

Tên phần tử trong XPath 1.0 chọn các element node phù hợp ở bước hiện tại.

~~~text
/orders
/orders/order
/orders/order/item
/orders/*
/orders/order/*
~~~

- `order` chọn element có tên order.
- `*` chọn mọi element con ở bước hiện tại.
- `/orders/*` chọn mọi element con trực tiếp của orders.
- `/orders/order/*` chọn mọi element con trực tiếp của order.
- `node()` chọn mọi loại node con, gồm element, text, comment và processing instruction.

Wildcard `*` chỉ áp dụng cho element trong node test không có axis prefix. Với thuộc tính, dùng `@*`.

Không nhầm `/orders/*` với `//orders/*`: biểu thức thứ hai tìm mọi element con của bất kỳ element orders nào bên dưới context node.

## 6. Chọn thuộc tính bằng @

Dùng `@name` để chọn thuộc tính của element context:

~~~text
/orders/order/@id
//item/@sku
//order[@status='OPEN']
/orders/order/@*
~~~

Các cách dùng:

- `/orders/order/@id` trả về thuộc tính id của từng order.
- `//item/@sku` chọn thuộc tính sku của mọi item.
- `//order[@status='OPEN']` chọn order có thuộc tính status bằng OPEN.
- `/orders/order/@*` chọn tất cả thuộc tính của các order.

Để kiểm tra thuộc tính có tồn tại, dùng predicate `[@id]`. Điều kiện này kiểm tra node-set thuộc tính không rỗng; nó khác với `[@id='']`, vốn kiểm tra giá trị chuỗi của thuộc tính rỗng.

~~~text
//order[@id]
//order[not(@cancelled)]
//item[@quantity='2']
~~~

Thuộc tính XML luôn có giá trị dạng chuỗi. Nếu so sánh số lượng hoặc số đo, XPath 1.0 có thể chuyển chuỗi sang number; cần hiểu quy tắc chuyển kiểu và giới hạn độ chính xác của number trong XPath 1.0.

## 7. Predicate lọc node theo điều kiện

Predicate đặt trong dấu ngoặc vuông `[]` để lọc node được chọn ở step hiện tại.

~~~text
/orders/order[@status='OPEN']
/orders/order[@id='O-101']
/orders/order[item]
/orders/order[item/@sku='KB-01']
//item[price > 20]
~~~

Một predicate có thể kiểm tra:

- Giá trị thuộc tính: `[@status='OPEN']`.
- Sự tồn tại của node con: `[item]`.
- Thuộc tính của node con: `[item/@sku='KB-01']`.
- Giá trị số: `[price > 20]`.
- Kết hợp điều kiện: `[@status='OPEN' and item]`.
- Phủ định: `[not(@cancelled)]`.

Các toán tử logic XPath 1.0 gồm `and` và `or`; toán tử so sánh gồm `=`, `!=`, `<`, `<=`, `>` và `>=`. Dùng `&lt;` nếu viết biểu thức chứa dấu `<` trong XML attribute hoặc tài liệu XML; trong chuỗi XPath Java thông thường có thể dùng ký tự `<` theo cú pháp Java.

## 8. Vị trí với position() và last()

Predicate có thể chọn node theo vị trí trong context node-set:

~~~text
/orders/order[1]
/orders/order[last()]
//item[position()=2]
//item[position() <= 2]
/orders/order[item][1]
~~~

- `[1]` chọn node đầu tiên trong context node-set.
- `[last()]` chọn node cuối cùng.
- `position()` trả vị trí hiện tại, bắt đầu từ 1.
- `last()` trả số node trong context node-set.

Một điểm dễ nhầm:

- `//item[1]` chọn item là item đầu tiên trong danh sách item con của từng parent.
- `(//item)[1]` chọn item đầu tiên trong toàn bộ node-set được tạo bởi `//item`, theo document order.

Dấu ngoặc tròn thay đổi node-set mà predicate áp dụng. Khi cần "phần tử đầu tiên trên toàn tài liệu", thường dùng `(//item)[1]` để biểu đạt rõ ý định.

## 9. Các axis phổ biến

Axis xác định hướng đi từ context node. XPath 1.0 có các axis thường dùng sau:

| Axis | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `child` | Con trực tiếp | `child::item` |
| `parent` | Node cha | `parent::order` |
| `self` | Chính node hiện tại | `self::order` |
| `descendant` | Hậu duệ ở mọi độ sâu | `descendant::item` |
| `ancestor` | Tổ tiên ở mọi cấp | `ancestor::orders` |
| `descendant-or-self` | Chính node và hậu duệ | `descendant-or-self::node()` |
| `ancestor-or-self` | Chính node và tổ tiên | `ancestor-or-self::order` |
| `attribute` | Thuộc tính | `attribute::id` |
| `following-sibling` | Anh em phía sau | `following-sibling::item` |
| `preceding-sibling` | Anh em phía trước | `preceding-sibling::item` |
| `following` | Node sau context trong document order, trừ hậu duệ | `following::item` |
| `preceding` | Node trước context trong document order, trừ tổ tiên | `preceding::item` |

Các axis `ancestor`, `ancestor-or-self`, `preceding` và `preceding-sibling` là reverse axis. Những axis còn lại trong bảng là forward axis. Hướng axis ảnh hưởng cách diễn giải `position()` trong predicate.

Ví dụ, `preceding-sibling::item[1]` chọn item anh em gần nhất đứng trước context node vì preceding-sibling là reverse axis. Đừng giả định `[1]` luôn là node đứng trước nhất theo thứ tự tài liệu.

## 10. Viết tắt axis và đường dẫn dễ đọc

XPath có các cách viết tắt giúp biểu thức gọn:

| Cú pháp viết tắt | Dạng axis tương ứng |
| --- | --- |
| `item` | `child::item` |
| `@id` | `attribute::id` |
| `.` | `self::node()` |
| `..` | `parent::node()` |
| `//item` | `descendant-or-self::node()/child::item` |

Ví dụ:

~~~text
/orders/order[@status='OPEN']/item[@quantity='2']
/orders/order/child::item
/orders/order/@id
//item/ancestor::order
//item/parent::order
~~~

Dùng cú pháp viết tắt cho biểu thức thông thường; dùng axis đầy đủ khi cần làm rõ hướng duyệt hoặc khi biểu thức có nhiều quan hệ cấu trúc. Các tên axis và node test phân biệt chữ hoa/thường theo cú pháp XPath.

## 11. Chọn text node và giá trị chuỗi của element

`text()` chọn các text node con trực tiếp. Nó không đồng nghĩa với toàn bộ nội dung văn bản nằm sâu bên trong element.

~~~xml
<customer>
  <name>Lan <middle>Thi</middle> Nguyen</name>
</customer>
~~~

Với cấu trúc trên:

- `/customer/name/text()` chọn các text node con trực tiếp của name.
- `/customer/name/middle/text()` chọn text bên trong middle.
- `string(/customer/name)` lấy string-value của element name, kết hợp nội dung text descendant theo document order.

Trong XPath 1.0, string-value của element là phép nối các text node descendant của element theo document order. Vì vậy, `string(name)` có thể trả nội dung gồm cả phần text nằm trong element con.

Khi cần lấy giá trị một node trong Java, dùng `string(...)` trong biểu thức hoặc yêu cầu return type STRING. Nếu cần giữ cấu trúc markup con, hãy chọn Node thay vì chuyển toàn bộ element thành chuỗi.

## 12. Hàm XPath 1.0 thường dùng

XPath 1.0 cung cấp các hàm để kiểm tra node, chuỗi, số và vị trí.

| Nhóm | Hàm | Ý nghĩa |
| --- | --- | --- |
| Node-set | `count(node-set)` | Đếm node |
| Node-set | `name()`, `local-name()`, `namespace-uri()` | Đọc tên node và namespace |
| String | `string()`, `concat()` | Chuyển chuỗi và nối chuỗi |
| String | `contains()`, `starts-with()` | Kiểm tra chuỗi con/tiền tố |
| String | `normalize-space()` | Bỏ khoảng trắng đầu/cuối, gộp chuỗi whitespace |
| Number | `number()`, `sum()` | Chuyển/tính số |
| Boolean | `boolean()`, `not()` | Chuyển/đảo điều kiện |
| Context | `position()`, `last()` | Vị trí và kích thước context node-set |

Ví dụ:

~~~text
count(/orders/order)
/orders/order[starts-with(@id, 'O-')]
/orders/order[normalize-space(customer/name)='Lan']
string(/orders/order[1]/@status)
/orders/order[number(@priority) >= 2]
~~~

Các hàm chuỗi XPath 1.0 không phải bộ xử lý Unicode hoặc locale đầy đủ. `normalize-space()` chỉ xử lý nhóm whitespace theo quy tắc XPath; nó không thay thế chuẩn hóa Unicode NFC/NFD và không tự bỏ dấu hoặc so sánh không phân biệt hoa thường theo ngôn ngữ.

## 13. Kết hợp nhiều node-set bằng union

Toán tử `|` tạo hợp của hai node-set. Kết quả không chứa node trùng lặp và được sắp theo document order.

~~~text
/orders/order[@status='OPEN'] | /orders/order[@status='PENDING']
//item[@sku='KB-01'] | //item[@sku='MS-02']
~~~

Có thể dùng union khi cần chọn nhiều nhóm node có điều kiện khác nhau nhưng muốn xử lý chúng như một tập kết quả. Mỗi nhánh phải là biểu thức trả về node-set; không dùng union để nối chuỗi hoặc cộng số.

Ví dụ:

~~~java
XPathExpression expression = xpath.compile(
        "/orders/order[@status='OPEN']"
        + " | /orders/order[@status='PENDING']");

NodeList selected = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);
~~~

Kết quả là một NodeList có các order phù hợp theo thứ tự tài liệu XML. Nếu cùng một node được chọn bởi cả hai nhánh, node đó chỉ xuất hiện một lần.

## 14. Namespace ảnh hưởng trực tiếp đến việc chọn node

Tên phần tử XML có namespace gồm namespace URI và local name. Prefix trong tài liệu chỉ là bí danh gắn với URI; hai prefix khác nhau có thể trỏ đến cùng một namespace.

~~~xml
<s:orders xmlns:s="urn:shop" xmlns:p="urn:product">
  <s:order id="O-101" status="OPEN">
    <p:item sku="KB-01">
      <p:name>Keyboard</p:name>
    </p:item>
  </s:order>
</s:orders>
~~~

Trong XPath, biểu thức dùng prefix do ứng dụng khai báo qua NamespaceContext:

~~~text
/s:orders/s:order
/s:orders/s:order/p:item
//p:item[@sku='KB-01']
/s:orders/s:order/p:item/p:name
~~~

Prefix trong biểu thức không bắt buộc phải trùng prefix trong XML. Điều quan trọng là prefix trong XPath được ánh xạ đến đúng namespace URI.

Nếu parser không bật namespace-aware, DOM có thể không cung cấp namespace URI và local name như mong đợi. Hãy gọi `DocumentBuilderFactory.setNamespaceAware(true)` trước khi tạo parser và parse tài liệu.

## 15. NamespaceContext ánh xạ prefix trong XPath

`XPath.setNamespaceContext()` nhận một `NamespaceContext` để ánh xạ prefix trong biểu thức sang namespace URI.

~~~java
import java.util.Collections;
import java.util.Iterator;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;

xpath.setNamespaceContext(new NamespaceContext() {
    public String getNamespaceURI(String prefix) {
        if ("s".equals(prefix)) {
            return "urn:shop";
        }
        if ("p".equals(prefix)) {
            return "urn:product";
        }
        if ("xml".equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }
        return XMLConstants.NULL_NS_URI;
    }

    public String getPrefix(String namespaceURI) {
        if ("urn:shop".equals(namespaceURI)) {
            return "s";
        }
        if ("urn:product".equals(namespaceURI)) {
            return "p";
        }
        return null;
    }

    public Iterator<String> getPrefixes(String namespaceURI) {
        if ("urn:shop".equals(namespaceURI)) {
            return Collections.singleton("s").iterator();
        }
        if ("urn:product".equals(namespaceURI)) {
            return Collections.singleton("p").iterator();
        }
        return Collections.<String>emptyList().iterator();
    }
});
~~~

Sau khi cài namespace context, có thể compile biểu thức như `/s:orders/s:order/p:item`. NamespaceContext là cấu hình của đối tượng XPath; hãy thiết lập trước khi compile và evaluate biểu thức.

Trong ứng dụng thực tế, có thể tạo một lớp NamespaceContext tái sử dụng để ánh xạ nhiều prefix từ cấu hình. Khi nhận prefix không biết, trả `XMLConstants.NULL_NS_URI` thay vì tự đoán namespace.

## 16. Namespace mặc định trong XML không phải namespace mặc định của XPath

Một lỗi phổ biến là XML có default namespace nhưng XPath lại dùng tên phần tử không prefix.

~~~xml
<orders xmlns="urn:shop">
  <order id="O-101"/>
</orders>
~~~

Biểu thức `/orders/order` không chọn được các phần tử trên trong XPath 1.0, vì tên không prefix trong biểu thức XPath có namespace URI rỗng. Default namespace của XML không tự động được áp dụng cho tên không prefix trong XPath.

Hãy gán một prefix tùy chọn trong NamespaceContext, ví dụ `s` ánh xạ đến `urn:shop`, rồi viết:

~~~text
/s:orders/s:order
~~~

Prefix `s` chỉ tồn tại trong biểu thức XPath và namespace context của ứng dụng; XML không cần dùng cùng prefix đó. Cách làm này cũng áp dụng khi tài liệu XML dùng nhiều prefix khác nhau cho cùng namespace URI.

## 17. Parse XML và evaluate XPath trong Java

Ví dụ sau đọc XML thành DOM, compile biểu thức và lấy danh sách order đang mở:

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

public class XPathExample {
    public static void main(String[] args) throws Exception {
        String xml =
                "<orders>"
                + "<order id='O-101' status='OPEN'/>"
                + "<order id='O-102' status='CLOSED'/>"
                + "</orders>";

        DocumentBuilderFactory dbf =
                DocumentBuilderFactory.newInstance();
        dbf.setNamespaceAware(true);

        DocumentBuilder db = dbf.newDocumentBuilder();
        Document document = db.parse(
                new InputSource(new StringReader(xml)));

        XPath xpath = XPathFactory.newInstance().newXPath();
        XPathExpression expression = xpath.compile(
                "/orders/order[@status='OPEN']");

        NodeList orders = (NodeList) expression.evaluate(
                document, XPathConstants.NODESET);

        for (int i = 0; i < orders.getLength(); i++) {
            System.out.println(
                    orders.item(i).getAttributes()
                            .getNamedItem("id").getNodeValue());
        }
    }
}
~~~

Kết quả:

~~~text
O-101
~~~

`DocumentBuilderFactory` tạo parser DOM; `XPathFactory` tạo đối tượng XPath; `compile()` kiểm tra và biên dịch biểu thức. `evaluate()` thực hiện biểu thức trên document context và trả kết quả theo kiểu được yêu cầu.

Ví dụ rút gọn phần xử lý ngoại lệ để tập trung vào luồng chính. Trong ứng dụng, nên bắt các checked exception cụ thể và báo lỗi parse hoặc XPath với ngữ cảnh phù hợp.

## 18. Chọn kiểu kết quả bằng XPathConstants

`XPathConstants` định nghĩa các kiểu kết quả chuẩn:

| Hằng | Kiểu Java nhận được | Dùng khi |
| --- | --- | --- |
| `XPathConstants.NODESET` | `NodeList` | Cần nhiều node |
| `XPathConstants.NODE` | `Node` | Cần một node |
| `XPathConstants.STRING` | `String` | Cần string-value |
| `XPathConstants.NUMBER` | `Double` | Cần giá trị số XPath |
| `XPathConstants.BOOLEAN` | `Boolean` | Cần kết quả đúng/sai |

Ví dụ:

~~~java
String orderId = xpath.evaluate(
        "string(/orders/order[1]/@id)", document);

Boolean hasOpenOrder = (Boolean) xpath.evaluate(
        "boolean(/orders/order[@status='OPEN'])",
        document, XPathConstants.BOOLEAN);

Double itemCount = (Double) xpath.evaluate(
        "count(//item)", document, XPathConstants.NUMBER);
~~~

`XPath.evaluate(expression, item)` không truyền return type sẽ trả String. Khi cần Node, NodeList, Number hoặc Boolean, dùng overload nhận QName return type hoặc `XPathExpression.evaluate()` với hằng tương ứng.

XPath 1.0 number được biểu diễn theo số dấu phẩy động kiểu IEEE 754. Đừng dùng NUMBER để tính toán tài chính chính xác; hãy lấy chuỗi XML rồi chuyển sang BigDecimal trong Java nếu nghiệp vụ cần decimal exact.

## 19. Evaluate trên context node thay vì toàn document

Không bắt buộc mọi biểu thức đều bắt đầu từ document node. Có thể đánh giá một biểu thức tương đối trên từng node đã chọn:

~~~java
XPathExpression itemExpression =
        xpath.compile("item[@quantity='2']");

NodeList orders = (NodeList) xpath.evaluate(
        "/orders/order", document, XPathConstants.NODESET);

for (int i = 0; i < orders.getLength(); i++) {
    Node order = orders.item(i);

    NodeList matchingItems = (NodeList) itemExpression.evaluate(
            order, XPathConstants.NODESET);

    System.out.println(matchingItems.getLength());
}
~~~

Ở đây `item[@quantity='2']` được đánh giá tương đối từ từng order. Điều này hữu ích khi cần xử lý từng nhánh cây XML theo cùng một biểu thức.

Context node ảnh hưởng ý nghĩa của đường dẫn tương đối và biểu thức bắt đầu bằng `.` hoặc `//`. Đường dẫn tuyệt đối bắt đầu bằng `/` vẫn bắt đầu từ root của tài liệu, dù context node truyền vào là một element con.

## 20. Biến XPath và tránh nối dữ liệu không tin cậy vào biểu thức

Không ghép trực tiếp dữ liệu người dùng vào XPath string:

~~~java
String userStatus = inputFromUser;
String query = "/orders/order[@status='" + userStatus + "']";
XPathExpression expression = xpath.compile(query);
~~~

Nếu input chứa dấu nháy hoặc cấu trúc XPath, biểu thức có thể bị thay đổi ngoài ý muốn. Đây là dạng XPath injection.

Dùng `XPathVariableResolver` để truyền giá trị như một biến:

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPathVariableResolver;

final String wantedStatus = inputFromUser;

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("wantedStatus".equals(name.getLocalPart())) {
            return wantedStatus;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/orders/order[@status=$wantedStatus]");

NodeList matches = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);
~~~

Biến được phân giải thành giá trị chứ không được diễn giải như một phần cú pháp XPath. Hãy giới hạn biểu thức vào các mẫu do ứng dụng kiểm soát; không cho người dùng không tin cậy gửi toàn bộ XPath tùy ý nếu họ không được phép truy vấn mọi vùng dữ liệu.

## 21. Compile một lần, evaluate nhiều lần

`XPath.compile()` kiểm tra cú pháp và tạo `XPathExpression` có thể dùng để đánh giá nhiều tài liệu hoặc context node khác nhau.

~~~java
XPath xpath = XPathFactory.newInstance().newXPath();

XPathExpression openOrders = xpath.compile(
        "/orders/order[@status='OPEN']");

NodeList firstDocument = (NodeList) openOrders.evaluate(
        documentOne, XPathConstants.NODESET);

NodeList secondDocument = (NodeList) openOrders.evaluate(
        documentTwo, XPathConstants.NODESET);
~~~

Compile một lần giúp tránh lặp công việc phân tích cú pháp biểu thức khi cùng truy vấn được dùng nhiều lần. Nếu biểu thức chỉ chạy một lần, dùng `XPath.evaluate()` trực tiếp có thể đơn giản hơn.

Không chia sẻ `XPath` hoặc `XPathExpression` mutable giữa nhiều thread. API không bảo đảm các đối tượng này thread-safe hoặc reentrant. Tạo instance theo thread/request, hoặc đồng bộ hóa toàn bộ truy cập nếu có lý do cụ thể để dùng chung. Cũng cần quản lý DOM theo cách tránh thread đồng thời sửa cây trong lúc XPath đang evaluate.
## 22. Bảo vệ parser XML trước dữ liệu không tin cậy

XPath chỉ đánh giá cây XML đã được parse. Rủi ro đọc file hoặc truy cập mạng ngoài ý muốn thường nằm ở cấu hình XML parser, đặc biệt khi tài liệu chứa DTD hoặc external entity.

Với JAXP trên JDK hiện đại, hãy bật secure processing và giới hạn truy cập tài nguyên bên ngoài. Ví dụ sau dùng các thuộc tính external-access có trong JAXP 1.5 (các JDK hiện đại; không thuộc baseline Java 5):

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory dbf =
        DocumentBuilderFactory.newInstance();

dbf.setNamespaceAware(true);
dbf.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

// JAXP 1.5+ trên JDK hiện đại:
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

Các thuộc tính trên giới hạn việc parser truy cập DTD và schema bên ngoài. Provider XML có thể khác nhau về hỗ trợ tính năng; nếu cấu hình bảo mật bắt buộc mà provider không hỗ trợ, hãy dừng xử lý và sửa cấu hình thay vì âm thầm bỏ qua.

`FEATURE_SECURE_PROCESSING` là một lớp bảo vệ, không phải lời bảo đảm duy nhất rằng mọi external entity đều bị vô hiệu hóa trong mọi provider. Với runtime cũ hơn, cần cấu hình các feature chống DTD/external entity theo tài liệu của parser provider đang dùng và kiểm thử hành vi thực tế. Không dựa riêng vào `setExpandEntityReferences(false)` để chống XXE.

Không cho phép XML không tin cậy tự do truy cập file hoặc URL qua DTD/schema. XPath expression cũng cần được giới hạn; secure parser không ngăn người dùng gửi biểu thức XPath quá tốn tài nguyên hoặc truy vấn dữ liệu ngoài phạm vi nghiệp vụ.

## 23. Lỗi khi tạo, compile và evaluate XPath

Các bước có thể phát sinh những lỗi khác nhau:

| Giai đoạn | Exception thường gặp | Nguyên nhân |
| --- | --- | --- |
| Tạo XPathFactory | `XPathFactoryConfigurationException` | Không tìm được hoặc không cấu hình được provider |
| Compile biểu thức | `XPathExpressionException` | XPath sai cú pháp hoặc prefix chưa được phân giải |
| Evaluate | `XPathExpressionException` | Lỗi khi đánh giá biểu thức hoặc resolver |
| Tạo parser DOM | `ParserConfigurationException` | Parser không hỗ trợ cấu hình yêu cầu |
| Parse XML | `SAXException`, `IOException` | XML không hợp lệ hoặc lỗi đọc nguồn |

Nên tách lỗi parse XML khỏi lỗi XPath. Nếu XML không parse được, chưa có DOM để đánh giá. Nếu XPath sai cú pháp, lỗi xảy ra ở compile; nếu biểu thức hợp lệ nhưng không khớp node nào, kết quả có thể là NodeList rỗng chứ không phải exception.

~~~java
try {
    XPathExpression expression = xpath.compile(
            "/orders/order[@status='OPEN']");

    NodeList orders = (NodeList) expression.evaluate(
            document, XPathConstants.NODESET);

    System.out.println(orders.getLength());
} catch (XPathExpressionException e) {
    throw new IllegalArgumentException(
            "Invalid or failed XPath expression", e);
}
~~~

Không bắt `Exception` rồi trả về kết quả rỗng vì điều đó che giấu lỗi cấu hình, cú pháp hoặc dữ liệu. Nếu biểu thức do ứng dụng định nghĩa, nên compile khi khởi tạo component để phát hiện lỗi sớm.

## 24. Giới hạn của XPath 1.0 trong Java SE

API `javax.xml.xpath` chuẩn của Java SE dựa trên XPath 1.0. Vì vậy, các cú pháp như sequence, `for` expression, `let`, `if then else`, type constructor hoặc hàm `lower-case()` của XPath 2.0/3.1 không có trong provider XPath 1.0 mặc định.

Một số điểm cần nhớ:

- XPath 1.0 chỉ có các kiểu cơ bản node-set, string, number và boolean.
- Number của XPath 1.0 sử dụng IEEE 754 double, không phải decimal chính xác.
- Các hàm chuỗi không cung cấp đầy đủ xử lý Unicode/locale.
- Không có sequence type và expression syntax của XPath 2.0+.
- Namespace phải được ánh xạ rõ trong NamespaceContext.
- Provider thay thế có thể hỗ trợ phiên bản XPath khác, nhưng phải kiểm tra API, license, bảo trì và khả năng tương thích.

Nếu chỉ cần chọn node theo đường dẫn, thuộc tính, namespace và predicate, XPath 1.0 thường đủ. Nếu nghiệp vụ cần XPath 2.0/3.1, chọn implementation có hỗ trợ rõ ràng và viết test theo phiên bản XPath đó; không viết expression mới dựa vào cú pháp không có trong JAXP mặc định.

## 25. XPath number không thay thế BigDecimal

Trong XPath 1.0, phép chuyển đổi number dựa trên số dấu phẩy động binary64. Điều này phù hợp cho lọc đơn giản, nhưng không phù hợp để thực hiện phép tính tài chính cần decimal exact.

Ví dụ biểu thức:

~~~text
//item[number(price) > 20]
sum(//item/price)
~~~

có thể hữu ích để lọc hoặc thống kê nhanh. Nhưng nếu cần tính tổng tiền chính xác theo decimal, nên lấy các node giá trị rồi chuyển nội dung sang `BigDecimal`:

~~~java
NodeList prices = (NodeList) xpath.evaluate(
        "//item/price", document, XPathConstants.NODESET);

BigDecimal total = BigDecimal.ZERO;

for (int i = 0; i < prices.getLength(); i++) {
    String text = prices.item(i).getTextContent();
    total = total.add(new BigDecimal(text.trim()));
}
~~~

Ví dụ trên dùng `Node.getTextContent()`, có từ DOM Level 3 và Java 5. Nếu dữ liệu XML có nội dung phức tạp, hãy xác định rõ element nào được phép chứa text và validate định dạng trước khi tạo BigDecimal.

Không dùng `Double.parseDouble()` rồi chuyển sang BigDecimal nếu nguồn dữ liệu ban đầu là chuỗi decimal. Hãy tạo BigDecimal trực tiếp từ chuỗi để giữ chính xác các chữ số được truyền trong XML.

## 26. Chọn DOM, XPath hay parser streaming?

XPath thường được dùng cùng DOM vì DOM biểu diễn toàn bộ XML thành cây trong bộ nhớ. Cách này thuận tiện khi cần truy vấn nhiều vị trí hoặc đi qua lại giữa các node.

| Cách xử lý | Phù hợp khi | Giới hạn cần cân nhắc |
| --- | --- | --- |
| DOM + XPath | Tài liệu vừa phải, cần truy vấn nhiều đường dẫn | Giữ cây XML trong bộ nhớ |
| DOM traversal | Cấu trúc nhỏ, logic đơn giản và cố định | Nhiều vòng lặp thủ công nếu truy vấn phức tạp |
| SAX | Xử lý tuần tự theo event, ít cần giữ toàn bộ cây | Khó quay lại node đã đi qua |
| StAX | Đọc XML theo luồng và điều khiển tiến trình đọc | Không đánh giá XPath trực tiếp trên toàn cây |

SAX vẫn là API chuẩn được dùng cho xử lý event. StAX có trong Java từ phiên bản 6. Với XML rất lớn, có thể dùng streaming parser để chỉ giữ dữ liệu cần thiết; nếu cần XPath trên toàn bộ cây, DOM thường đơn giản hơn nhưng phải tính bộ nhớ.

Không chọn XPath chỉ vì biểu thức ngắn. Hãy cân nhắc kích thước tài liệu, số truy vấn, khả năng truy cập ngẫu nhiên và yêu cầu bộ nhớ.

## 27. Hiệu năng và khả năng bảo trì biểu thức

Một số nguyên tắc giúp truy vấn dễ hiểu và hiệu quả:

- Compile biểu thức dùng lặp lại, không compile lại trong mỗi vòng lặp nếu không cần.
- Giới hạn context node thay vì luôn truy vấn `//` trên toàn document khi đã biết nhánh cần tìm.
- Tránh lặp nhiều biểu thức tương tự; đặt biểu thức thành hằng hoặc cấu hình có tên.
- Dùng namespace prefix rõ ràng trong tài liệu có namespace.
- Tránh tạo XPath string bằng nối dữ liệu; dùng variable resolver.
- Kiểm tra kết quả rỗng trước khi truy cập `item(0)`.
- Đo hiệu năng với kích thước XML và provider thật của hệ thống.

Biểu thức `//item` có thể phải xét nhiều node. Nếu biết item chỉ nằm dưới `/orders/order`, viết đường dẫn cụ thể có thể giúp ý định rõ hơn và giảm phạm vi tìm kiếm.

Không tối ưu bằng cách viết XPath quá khó đọc. Một expression dễ kiểm tra, có test và có tên mô tả thường có giá trị bảo trì cao hơn một expression rút gọn nhưng khó hiểu.

## 28. Kiểm thử XPath theo cấu trúc và namespace

Một bộ test tốt nên kiểm tra cả biểu thức lẫn dữ liệu XML:

1. XML có một node khớp và nhiều node khớp.
2. Không có node khớp; NodeList phải rỗng.
3. Thuộc tính bị thiếu, rỗng và có giá trị.
4. Node lồng nhau nhiều cấp và quan hệ sibling.
5. Predicate vị trí `[1]`, `[last()]` và `(//item)[1]`.
6. Namespace prefix trong XML khác prefix dùng trong XPath.
7. XML dùng default namespace.
8. Text node xen giữa element con.
9. Giá trị có whitespace đầu/cuối và ký tự Unicode.
10. Biểu thức sai cú pháp phải báo lỗi compile.
11. Biến XPath chứa dấu nháy và chuỗi giống cú pháp XPath.
12. XML có DTD hoặc external entity phải tuân thủ cấu hình bảo mật.
13. XML lớn cần kiểm tra thời gian và bộ nhớ.
14. Provider XPath trên runtime triển khai phải hỗ trợ đúng phiên bản biểu thức.

Khi kiểm tra số lượng node, assert `NodeList.getLength()`. Khi kiểm tra một node, xác minh null trước khi đọc attribute hoặc text. Khi kiểm tra chuỗi, xác định rõ có trim whitespace hay không; XPath `string()` không tự trim.

## 29. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Dùng XPath như tìm kiếm chuỗi XML | Không hiểu cấu trúc cây | Viết location path theo node |
| Nhầm `/` với document element | Chọn sai context | `/` là document node; `/orders` là element |
| Dùng `//` không xét context | Truy vấn rộng hơn mong muốn | Chọn context node và path cụ thể |
| Dùng `@id` như child element | Không tìm thấy thuộc tính | Dùng attribute axis |
| Coi attribute là child node | Hiểu sai cây XPath | Attribute có axis riêng |
| Dùng `//item[1]` khi muốn node đầu toàn tài liệu | Nhận item đầu của từng parent | Dùng `(//item)[1]` |
| Bỏ qua namespace | Node có namespace không được chọn | Bật namespace-aware và đặt NamespaceContext |
| Nghĩ default namespace XML tự áp dụng vào XPath | Path không prefix trả rỗng | Dùng prefix tùy chọn ánh xạ URI |
| Ghép input vào XPath | XPath injection | Dùng XPathVariableResolver |
| Dùng XPath NUMBER cho tiền | Sai số do binary64 | Chuyển text sang BigDecimal |
| Nghĩ XPath mặc định hỗ trợ 2.0/3.1 | Compile thất bại | Dùng cú pháp XPath 1.0 hoặc provider phù hợp |
| Bỏ qua bảo mật parser | Rủi ro XXE/đọc tài nguyên ngoài | Cấu hình parser chống external access |
| Chia sẻ XPathExpression giữa thread | Truy cập không an toàn | Instance riêng hoặc đồng bộ hóa |
| Không phân biệt lỗi và kết quả rỗng | Che giấu lỗi parse/compile | Bắt exception đúng giai đoạn |

## 30. Bài tập thực hành

Một ứng dụng nhận XML đơn hàng có namespace và cần tìm các đơn đang mở, chọn item theo SKU, rồi tính tổng giá trị bằng BigDecimal.

**Câu hỏi:**

1. Viết XPath chọn tất cả order có status OPEN.
2. Viết XPath chọn item có SKU KB-01.
3. Vì sao cần NamespaceContext khi XML dùng namespace?
4. Nếu XML dùng default namespace, biểu thức `/orders/order` có chọn được không?
5. Viết biểu thức chọn item đầu tiên của từng order.
6. Viết biểu thức chọn item đầu tiên trên toàn tài liệu.
7. Hằng XPathConstants nào trả về NodeList?
8. Kiểu Java nào nhận kết quả XPath NUMBER?
9. Vì sao không nên tính tiền bằng XPath `sum()`?
10. Làm thế nào truyền status qua XPathVariableResolver?
11. Vì sao không được nối input trực tiếp vào XPath expression?
12. Cần cấu hình gì để hạn chế parser truy cập DTD/schema bên ngoài trên JDK hiện đại?
13. Khi nào nên chọn StAX thay cho DOM + XPath?
14. Vì sao XPathExpression không nên được chia sẻ tùy tiện giữa các thread?

### Đáp án định hướng

1. `/s:orders/s:order[@status='OPEN']` với prefix s được ánh xạ đúng namespace URI.
2. `//p:item[@sku='KB-01']` với prefix p được ánh xạ đến namespace sản phẩm.
3. XPath cần ánh xạ prefix biểu thức sang namespace URI để so khớp expanded name.
4. Không, tên không prefix trong XPath 1.0 có namespace URI rỗng.
5. `/s:orders/s:order/p:item[1]`.
6. `(//p:item)[1]`.
7. `XPathConstants.NODESET`.
8. `Double`.
9. XPath 1.0 number là IEEE 754 double, không phải decimal exact.
10. Cài XPathVariableResolver rồi dùng biến `$wantedStatus` trong biểu thức.
11. Input có thể thay đổi cú pháp truy vấn và gây XPath injection.
12. Bật FEATURE_SECURE_PROCESSING và giới hạn ACCESS_EXTERNAL_DTD/ACCESS_EXTERNAL_SCHEMA trên JAXP hiện đại; xác minh provider hỗ trợ.
13. Khi XML lớn và xử lý tuần tự, không cần giữ toàn bộ cây hoặc truy vấn ngẫu nhiên.
14. API không bảo đảm XPathExpression thread-safe/reentrant.

## 31. Checklist khi viết XPath trong Java

Trước khi đưa truy vấn vào ứng dụng, kiểm tra:

1. **Model:** XML đã được parse thành DOM với namespace-aware đúng chưa?
2. **Context:** biểu thức chạy từ document node hay context node nào?
3. **Path:** đường dẫn tuyệt đối/tương đối và `//` có đúng phạm vi không?
4. **Node type:** đang chọn element, attribute, text hay node khác?
5. **Axis:** child, descendant, parent hoặc sibling có đúng quan hệ không?
6. **Predicate:** điều kiện và vị trí `[1]`/`last()` có đúng ngữ nghĩa không?
7. **Namespace:** mọi prefix trong XPath đã được ánh xạ URI chưa?
8. **Return type:** NODE, NODESET, STRING, NUMBER hay BOOLEAN?
9. **Variables:** dữ liệu động có dùng XPathVariableResolver không?
10. **Errors:** compile/parse/evaluate có được xử lý riêng không?
11. **Security:** parser có chặn external access phù hợp runtime không?
12. **Version:** biểu thức có nằm trong XPath 1.0 nếu dùng provider mặc định không?
13. **Precision:** số tiền có được chuyển sang BigDecimal trong Java không?
14. **Concurrency:** XPathExpression và DOM có bị chia sẻ mutable giữa thread không?
15. **Performance:** có compile lại hoặc tìm `//` quá rộng không?
16. **Tests:** có test namespace, node rỗng, vị trí, Unicode và XML không tin cậy không?

XPath cung cấp cách mô tả đường đi, trục, thuộc tính và điều kiện chọn node trong cây XML. Trong Java, `javax.xml.xpath` cho phép compile và evaluate biểu thức XPath 1.0 trên DOM, đồng thời trả kết quả dưới dạng node, node-set, chuỗi, số hoặc boolean. Hãy xử lý namespace rõ ràng, truyền giá trị động bằng variable resolver, cấu hình parser an toàn và dùng BigDecimal khi nghiệp vụ cần decimal exact. Những kỹ năng này vẫn hữu ích khi tích hợp XML trong Java hiện đại.

