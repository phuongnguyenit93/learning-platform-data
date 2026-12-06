# Phân biệt truyền giá trị bằng biến với ghép biểu thức từ dữ liệu ngoài

## 1. Bối cảnh và mục tiêu

Khi ứng dụng tạo biểu thức XPath dựa trên dữ liệu người dùng hoặc dữ liệu bên ngoài, có hai cách thường bị nhầm lẫn:

- **Ghép chuỗi:** nối input vào chính văn bản biểu thức XPath.
- **Truyền biến:** giữ biểu thức cố định và cung cấp input như giá trị của một biến XPath.

Ghép chuỗi có thể làm dữ liệu đầu vào thay đổi cấu trúc biểu thức. Kẻ tấn công có thể chèn dấu nháy, toán tử hoặc predicate để mở rộng tập node được chọn. Lỗi này thường được gọi là XPath injection.

Với Java 5, JAXP cung cấp interface XPathVariableResolver để liên kết biến trong biểu thức XPath với giá trị Java. Biến được xử lý như dữ liệu, không được phân tích lại thành cú pháp XPath. Đây là cách phù hợp khi giá trị tìm kiếm, mã định danh, trạng thái hoặc tiêu chí lọc đến từ request.

Bài học tập trung vào XPath 1.0 và API javax.xml.xpath có từ Java 5. Nguyên tắc parameter binding vẫn áp dụng trong các ứng dụng Java hiện đại.

Sau bài học, bạn có thể:

- Nhận diện biểu thức dễ bị XPath injection do nối input.
- Dùng biến $name và XPathVariableResolver để truyền giá trị.
- Ánh xạ String, Boolean, Double và node value vào kiểu XPath.
- Xử lý biến chưa được bind, input null và namespace của biến.
- Hiểu giới hạn: biến thay thế giá trị, không thay thế tên node hoặc cú pháp đường dẫn.
- Dùng allowlist khi ứng dụng cần chọn động một phần cấu trúc XPath.
- Thiết kế kiểm thử cho input chứa dấu nháy, toán tử và payload injection.

## 2. XPath expression là chương trình, input là dữ liệu

Giả sử ứng dụng cần tìm sản phẩm theo tên trong XML:

~~~xml
<catalog>
  <product><name>Java Basics</name></product>
  <product><name>XPath Guide</name></product>
</catalog>
~~~

Biểu thức cố định:

~~~xpath
/catalog/product[name = 'Java Basics']
~~~

Ở đây, cú pháp /catalog/product[name = ...] do ứng dụng kiểm soát; chuỗi Java Basics là giá trị cần so sánh.

Khi giá trị tìm kiếm thay đổi theo request, không nên tạo một chương trình XPath mới bằng cách chèn văn bản request vào biểu thức. Hãy giữ phần cú pháp ổn định và bind giá trị qua biến:

~~~xpath
/catalog/product[name = $productName]
~~~

Biểu thức trên vẫn là cùng một truy vấn. Chỉ giá trị của $productName thay đổi giữa các request.

## 3. Ghép chuỗi không an toàn và XPath injection

Một cách triển khai dễ mắc lỗi:

~~~java
String userInput = request.getParameter("name");
String expression =
        "/catalog/product[name = '" + userInput + "']";

XPath xpath = XPathFactory.newInstance().newXPath();
NodeList result = (NodeList) xpath.evaluate(
        expression, document, XPathConstants.NODESET);
~~~

Với input bình thường Java Basics, biểu thức được tạo ra có vẻ hợp lệ:

~~~xpath
/catalog/product[name = 'Java Basics']
~~~

Nhưng input có thể chứa dấu nháy và toán tử XPath. Ví dụ input:

~~~text
x' or '1'='1
~~~

Khi nối trực tiếp, biểu thức trở thành:

~~~xpath
/catalog/product[name = 'x' or '1'='1']
~~~

Điều kiện or '1'='1' luôn đúng, nên truy vấn có thể trả về mọi product thay vì chỉ sản phẩm có tên được yêu cầu. Tùy biểu thức gốc, payload khác còn có thể thay đổi predicate, chọn thêm nhánh hoặc làm lộ node ngoài phạm vi dự kiến.

Vấn đề không nằm ở việc XPath không hỗ trợ dấu nháy. Vấn đề là input đã được đưa vào vị trí cú pháp và có thể thay đổi ý nghĩa biểu thức.

### 3.1. Escape thủ công không phải giải pháp tổng quát

XPath 1.0 có string literal dùng dấu nháy đơn hoặc nháy kép. Không có một quy tắc escape đơn giản giống SQL để đặt mọi chuỗi tùy ý vào một literal cùng loại dấu nháy. Một giá trị có cả hai loại dấu nháy cần được biểu diễn bằng biểu thức như concat(...) hoặc xử lý riêng.

Tự viết hàm quote/escape dễ bỏ sót trường hợp biên, đặc biệt khi biểu thức có nhiều vị trí input. Ngay cả khi một hàm escape đúng cho một ngữ cảnh literal, nó không bảo vệ việc input được ghép vào tên hàm, đường dẫn, toán tử hoặc predicate khác.

Khi engine hỗ trợ biến XPath, hãy bind dữ liệu thay vì tự dựng literal.

## 4. Dùng XPathVariableResolver để bind giá trị

JAXP định nghĩa interface XPathVariableResolver với phương thức:

~~~java
Object resolveVariable(QName variableName);
~~~

Resolver nhận tên biến dạng QName và trả về giá trị Java tương ứng. Ví dụ dùng một biến không có namespace:

~~~java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathFactory;
import javax.xml.xpath.XPathVariableResolver;
import org.w3c.dom.NodeList;

final String requestedName = validateProductName(userInput);

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("productName".equals(name.getLocalPart())
                && name.getNamespaceURI().length() == 0) {
            return requestedName;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/catalog/product[name = $productName]");

NodeList products = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);
~~~

Biểu thức chỉ chứa tên biến $productName. Nội dung của requestedName được resolver trả về như một giá trị string. Nếu người dùng gửi chuỗi chứa dấu nháy hoặc đoạn or '1'='1, nó vẫn là dữ liệu được so sánh với text node; nó không được ghép vào biểu thức để trở thành toán tử.

Resolver được đăng ký trên đối tượng XPath trước khi compile/evaluate. Ví dụ dùng một resolver gắn với request hiện tại, giúp tránh chia sẻ trạng thái input giữa các request.

### 4.1. Resolver nhận tên biến dưới dạng QName

Tham số của resolveVariable là QName, gồm namespace URI, local part và prefix. Không nên chỉ so sánh chuỗi hiển thị nếu biểu thức dùng namespace. Với biến không namespace như $productName, local part là productName và namespace URI rỗng.

Nếu biểu thức dùng biến có prefix:

~~~xpath
/catalog/product[name = $q:productName]
~~~

resolver cần nhận diện QName theo namespace URI và local part. Prefix chỉ là bí danh trong biểu thức; namespace URI mới là định danh namespace có ý nghĩa.

Để biểu thức có prefix q được phân tích, đối tượng XPath còn phải được cấu hình NamespaceContext ánh xạ q sang namespace URI tương ứng trước khi compile. Resolver sau đó so khớp QName bằng namespace URI và local part; không dựa riêng vào prefix.

Nếu không có giá trị cho một biến, resolver trả null để báo biến không được phân giải. Không nên dùng null như giá trị input nghiệp vụ mơ hồ; hãy xác thực input trước và quyết định rõ null có được phép hay không.

## 5. Các kiểu giá trị có thể bind

XPath 1.0 có bốn kiểu dữ liệu cơ bản: node-set, boolean, number và string. JAXP ánh xạ các giá trị Java phổ biến:

| Kiểu Java được resolver trả về | Kiểu XPath tương ứng |
| --- | --- |
| String | string |
| Boolean | boolean |
| Double | number |
| Node | node-set chứa node đó |
| NodeList | node-set |

Đối với number, dùng Double theo hợp đồng JAXP. XPath 1.0 sử dụng mô hình số dấu phẩy động; không dùng number XPath làm kiểu tính tiền chính xác.

### 5.1. Bind chuỗi

~~~java
final String categoryValue = "book";

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("category".equals(name.getLocalPart())) {
            return categoryValue;
        }
        return null;
    }
});

XPathExpression byCategory = xpath.compile(
        "/catalog/product[category = $category]");
~~~

Chuỗi book được so sánh như một giá trị. Nếu chuỗi là book' or '1'='1, toàn bộ nội dung vẫn là string value.

### 5.2. Bind boolean

~~~java
final Boolean activeOnly = Boolean.TRUE;

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("activeOnly".equals(name.getLocalPart())) {
            return activeOnly;
        }
        return null;
    }
});

XPathExpression activeProducts = xpath.compile(
        "/catalog/product[boolean(@active = 'true') = $activeOnly]");
~~~

Trong ví dụ này, vế trái là kết quả boolean của phép so sánh text @active = 'true', nên biến Boolean được so sánh với một giá trị boolean. Nếu muốn so sánh text chính xác bằng biến, hãy bind String "true" và dùng @active = $activeText.

### 5.3. Bind số

~~~java
final Double minimumPrice = Double.valueOf(10.0);

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("minimumPrice".equals(name.getLocalPart())) {
            return minimumPrice;
        }
        return null;
    }
});

XPathExpression expensiveProducts = xpath.compile(
        "/catalog/product[number(price) >= $minimumPrice]");
~~~

Input số cần được parse và validate ở Java trước khi bind. Nếu input không phải số hợp lệ, trả lỗi validation thay vì truyền một giá trị không xác định vào biểu thức.

XPath 1.0 biểu diễn number bằng số dấu phẩy động. Với giá trị tiền tệ, không dựa vào Double để bảo đảm decimal chính xác; hãy lấy nội dung XML và xử lý bằng BigDecimal theo chính sách tiền tệ của ứng dụng.

### 5.4. Bind node hoặc node-set

JAXP cũng cho phép resolver trả về Node hoặc NodeList khi cần so sánh với node hay tập node khác. Đây là dữ liệu node trong mô hình XML, không phải một đoạn XPath để thực thi.

Chỉ bind node được lấy từ tài liệu và phạm vi mà ứng dụng cho phép. Không biến input text thành đường dẫn XPath rồi evaluate để tìm node; nếu cần chọn node theo điều kiện, hãy viết expression cố định và bind giá trị.

## 6. Biểu thức cố định, giá trị thay đổi

Ví dụ lọc theo tên và category:

~~~xpath
/catalog/product[
  name = $productName
  and category = $category
]
~~~

Resolver cung cấp cả hai giá trị:

~~~java
final String productName = userName;
final String category = userCategory;

xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("productName".equals(name.getLocalPart())) {
            return productName;
        }
        if ("category".equals(name.getLocalPart())) {
            return category;
        }
        return null;
    }
});
~~~

Khi input thay đổi, expression vẫn không đổi. Điều này giúp:

- Giữ cú pháp XPath nằm trong code được review.
- Ngăn input trở thành toán tử hoặc predicate mới.
- Giảm lỗi quoting và escaping.
- Dễ kiểm thử riêng biểu thức và dữ liệu.
- Dễ quan sát, log tên expression hoặc mã truy vấn mà không cần ghi raw input nhạy cảm.

## 7. Biến không thể thay thế tên node hoặc cú pháp

Biến XPath thay thế một giá trị trong biểu thức. Nó không phải macro để thay bất kỳ đoạn văn bản XPath nào.

Ví dụ không hợp lệ về ý tưởng:

~~~xpath
/catalog/product/$elementName
~~~

$elementName không thể đóng vai trò một tên bước đường dẫn như name hoặc price. Tương tự, không thể bind một biến để thay tên hàm, toán tử, trục hoặc toàn bộ predicate.

Nếu người dùng được phép chọn trường lọc, hãy dùng allowlist ánh xạ lựa chọn sang các expression cố định:

~~~java
Map<String, String> allowedFields =
        new HashMap<String, String>();
allowedFields.put("name", "name");
allowedFields.put("category", "category");
allowedFields.put("sku", "@id");

String selectedField = allowedFields.get(requestedField);
if (selectedField == null) {
    throw new IllegalArgumentException("Unsupported search field");
}

String expressionText =
        "/catalog/product[" + selectedField + " = $searchValue]";
~~~

Trong ví dụ này, phần được ghép là một fragment lấy từ allowlist do ứng dụng định nghĩa, không phải raw input. Giá trị tìm kiếm vẫn được bind bằng biến. Allowlist cần chứa các tên/path cố định đã được kiểm tra; không đưa trực tiếp requestedField vào expression.

Nếu có nhiều cấu trúc truy vấn, có thể ánh xạ một key nghiệp vụ sang toàn bộ expression đã định nghĩa sẵn, rồi bind các giá trị tương ứng. Không cho client gửi tùy ý một đoạn XPath để server evaluate nếu client không phải nguồn tin cậy và được cấp quyền rõ ràng.

## 8. Kiểm tra null, rỗng và giới hạn input

Binding ngăn input trở thành cú pháp, nhưng không thay thế validation nghiệp vụ. Trước khi evaluate:

- Kiểm tra input bắt buộc không null.
- Xác định chuỗi rỗng hoặc chỉ có khoảng trắng có được chấp nhận không.
- Giới hạn độ dài để tránh request quá lớn.
- Chuẩn hóa Unicode hoặc whitespace nếu hợp đồng yêu cầu.
- Parse và kiểm tra số trước khi bind kiểu Double.
- Xác thực quyền truy cập của caller với tài liệu và tập kết quả.

Ví dụ:

~~~java
public static String validateProductName(String value) {
    if (value == null) {
        throw new IllegalArgumentException("Product name is required");
    }
    if (value.length() == 0) {
        throw new IllegalArgumentException("Product name is empty");
    }
    if (value.length() > 200) {
        throw new IllegalArgumentException("Product name is too long");
    }
    return value;
}
~~~

Không tự động trim hoặc đổi casing nếu điều đó làm thay đổi ý nghĩa tìm kiếm. Quy tắc chuẩn hóa phải được thống nhất với cách dữ liệu XML được tạo.

## 9. Không chia sẻ resolver mutable giữa các request

Một resolver giữ giá trị input trong field mutable có thể tạo lỗi rò dữ liệu giữa request nếu dùng chung cho nhiều thread:

~~~java
// Thiết kế nguy hiểm nếu nhiều request cùng sửa currentName.
class MutableResolver implements XPathVariableResolver {
    private String currentName;

    public void setCurrentName(String value) {
        currentName = value;
    }

    public Object resolveVariable(QName name) {
        if ("productName".equals(name.getLocalPart())) {
            return currentName;
        }
        return null;
    }
}
~~~

Nếu request A đặt tên A, rồi request B ghi đè tên B trước lúc A evaluate, truy vấn A có thể dùng nhầm giá trị của B.

Các lựa chọn an toàn hơn:

- Tạo XPath và resolver riêng cho mỗi request.
- Dùng resolver bất biến gắn với một bộ giá trị cố định.
- Nếu phải tái sử dụng object có trạng thái, đồng bộ toàn bộ quá trình cập nhật và evaluate, đồng thời xem xét thread-safety của XPath/XPathExpression theo provider.

Đừng giả định các object XPath hoặc resolver tùy biến tự động thread-safe. Tách instance theo request thường đơn giản và dễ kiểm soát hơn.

## 10. Variable binding không giải quyết mọi vấn đề XML

Bind biến bảo vệ ranh giới giữa cú pháp XPath và giá trị đầu vào. Nó không tự động:

- Xác thực người dùng có quyền xem node được chọn hay không.
- Giới hạn kích thước tài liệu XML hoặc chi phí của một expression quá rộng.
- Bảo vệ XML parser khỏi XXE hoặc entity expansion.
- Làm sạch dữ liệu đầu vào theo quy tắc nghiệp vụ.
- Xác thực schema hoặc kiểu dữ liệu của nội dung XML.
- Chuyển XPath 1.0 thành XPath 2.0/3.1.

Parser XML phải được cấu hình theo yêu cầu bảo mật riêng khi xử lý tài liệu không tin cậy. Sau khi XPath trả kết quả, ứng dụng vẫn cần kiểm tra authorization trên tài nguyên thực tế.

## 11. Kiểm thử chống XPath injection

Nên kiểm thử ít nhất các nhóm input sau:

| Input | Mục tiêu kiểm thử |
| --- | --- |
| Java Basics | Giá trị hợp lệ thông thường. |
| Chuỗi rỗng | Quy tắc input bắt buộc/rỗng. |
| O'Reilly | Dấu nháy đơn vẫn được coi là dữ liệu. |
| A "quoted" name | Dấu nháy kép vẫn được coi là dữ liệu. |
| x' or '1'='1 | Payload không được thay đổi predicate. |
| x'] \| /catalog/product \| /catalog/product[name='x | Payload không được mở rộng path hoặc union. |
| Chuỗi Unicode | Xử lý encoding và normalization theo hợp đồng. |
| Chuỗi vượt giới hạn | Validation từ chối trước evaluate. |
| Giá trị null | Lỗi validation rõ ràng, không bind như giá trị không xác định. |

Với truy vấn an toàn, test cần xác nhận input x' or '1'='1 chỉ tìm node có text đúng bằng toàn bộ chuỗi đó; nó không trả về mọi product. Đây là kiểm tra quan trọng để chứng minh input không được diễn giải thành cú pháp.

Một test nên so sánh tập node trả về với kết quả mong đợi, không chỉ kiểm tra rằng evaluate không ném exception. Injection có thể thành công mà không tạo lỗi cú pháp.

## 12. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| Chỉ cần thay dấu nháy là chống được XPath injection. | Ghép chuỗi vẫn dễ sai ở các loại quote và vị trí cú pháp khác; bind biến là ranh giới rõ hơn. |
| XPathVariableResolver trả về một đoạn XPath để chạy. | Resolver trả giá trị; dữ liệu không được parse lại thành cú pháp expression. |
| Có thể bind biến làm tên element hoặc toán tử. | Biến XPath thay giá trị, không thay NameTest, axis, function hay operator. |
| boolean('false') là false. | Chuỗi không rỗng là true; bind Boolean hoặc so sánh String theo ý định. |
| Giá trị number nên trả về Integer hoặc BigDecimal tùy ý. | JAXP XPath 1.0 dùng Double cho kiểu number; xử lý tiền tệ bằng BigDecimal riêng. |
| Resolver không tìm thấy biến có thể trả một giá trị mặc định bất kỳ. | Biến không được bind phải được xử lý rõ; trả null biểu thị không phân giải được, không giả vờ có giá trị. |
| Dùng một resolver mutable chung là an toàn. | Nhiều request có thể ghi đè dữ liệu của nhau; dùng resolver/instance riêng hoặc đồng bộ đúng cách. |
| Bind biến thay thế validation và authorization. | Nó chỉ ngăn input trở thành cú pháp; quyền truy cập và validation vẫn cần thực hiện. |
| XPath binding ngăn XXE. | XXE là vấn đề cấu hình XML parser, độc lập với XPath injection. |
| Có thể cho client gửi raw XPath để linh hoạt. | Raw expression có thể truy cập node ngoài dự kiến hoặc tiêu tốn tài nguyên; dùng expression cố định và allowlist. |

## 13. Bài tập tự kiểm tra

**Câu 1.** Khác biệt cốt lõi giữa ghép input vào XPath và bind biến là gì?

**Đáp án:** Ghép chuỗi đưa input vào cú pháp expression; bind biến truyền input như một giá trị dữ liệu trong expression cố định.

**Câu 2.** Payload x' or '1'='1 có thể gây gì khi ghép chuỗi?

**Đáp án:** Nó có thể đóng string literal và thêm điều kiện luôn đúng, làm predicate trả về nhiều node ngoài ý định.

**Câu 3.** JAXP dùng interface nào để cung cấp giá trị cho biến XPath?

**Đáp án:** XPathVariableResolver.

**Câu 4.** Resolver nhận tên biến kiểu gì?

**Đáp án:** QName, gồm namespace URI, local part và prefix.

**Câu 5.** Có thể bind $fieldName để thay tên element trong path không?

**Đáp án:** Không. Biến thay giá trị; tên node hoặc cấu trúc path phải do expression cố định hoặc allowlist kiểm soát.

**Câu 6.** Vì sao không nên chia sẻ resolver mutable giữa các request đồng thời?

**Đáp án:** Giá trị request này có thể ghi đè giá trị request khác trước khi evaluate, dẫn tới truy vấn sai hoặc rò dữ liệu.

**Câu 7.** Bind biến có ngăn XXE không?

**Đáp án:** Không. XXE thuộc cấu hình XML parser, cần biện pháp riêng.

## Ghi nhớ

Không nối dữ liệu ngoài vào văn bản XPath. Hãy giữ expression cố định và dùng XPathVariableResolver để bind String, Boolean, Double hoặc node value theo kiểu XPath phù hợp. Biến thay thế giá trị, không thay tên element, toán tử hay cấu trúc path; nếu cần lựa chọn cấu trúc động, dùng allowlist của expression/path cố định. Validate null, độ dài, kiểu và quyền truy cập trước/sau evaluate. Resolver và XPath có trạng thái cần được quản lý theo request hoặc đồng bộ rõ ràng. Binding chống XPath injection nhưng không thay thế bảo mật XML parser, authorization hay validation nghiệp vụ.

### Tài liệu tham khảo

- [Java SE API — XPathVariableResolver](https://docs.oracle.com/javase/8/docs/api/javax/xml/xpath/XPathVariableResolver.html): hợp đồng phân giải biến XPath.
- [Java SE API — XPath](https://docs.oracle.com/javase/8/docs/api/javax/xml/xpath/XPath.html): thiết lập variable resolver, compile và evaluate biểu thức.
- [W3C XPath 1.0 Recommendation](https://www.w3.org/TR/1999/REC-xpath-19991116/): variable reference, kiểu dữ liệu và ngữ nghĩa expression XPath 1.0.
