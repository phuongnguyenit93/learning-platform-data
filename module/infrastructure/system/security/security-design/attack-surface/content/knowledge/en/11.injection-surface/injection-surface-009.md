# XPath injection surface: bề mặt tấn công của biểu thức XPath

**XPath injection** xảy ra khi dữ liệu không tin cậy được ghép vào biểu thức XPath theo cách làm thay đổi cấu trúc hoặc ý nghĩa truy vấn. Ứng dụng có thể chỉ định tìm một phần tử XML theo mã người dùng, trạng thái hoặc thuộc tính; nhưng nếu nối trực tiếp giá trị đầu vào vào chuỗi XPath, ký tự trong dữ liệu có thể bị bộ phân tích hiểu thành cú pháp truy vấn. Kết quả có thể là truy vấn trả về bản ghi ngoài dự kiến, bỏ qua điều kiện lọc hoặc làm lộ dữ liệu XML.

XPath thường được dùng để tìm kiếm và chọn nút trong tài liệu XML. Nó có thể xuất hiện trong ứng dụng xử lý SOAP, cấu hình XML, tài liệu nghiệp vụ, danh mục, hệ thống danh tính, XSLT hoặc dịch vụ tích hợp cũ. Một ứng dụng web có thể không hiển thị XML cho người dùng nhưng vẫn dùng XPath trong backend để tìm hồ sơ, kiểm tra thuộc tính, lọc dữ liệu hoặc xác minh thông tin.

Trong quản lý bề mặt tấn công, cần xác định nguồn dữ liệu có thể ảnh hưởng đến biểu thức XPath, vị trí xây dựng và thực thi biểu thức, tài liệu XML được truy vấn, quyền của tiến trình và dữ liệu có thể được trả về. Cần kiểm kê cả query sink và XML data source; chỉ kiểm tra parser XML hoặc chỉ rà soát form đầu vào sẽ không cho thấy đầy đủ đường đi dữ liệu.

## XPath hoạt động như thế nào?

XPath là ngôn ngữ biểu thức để chọn nút hoặc tính toán giá trị trong tài liệu XML. Một biểu thức có thể chọn phần tử theo đường dẫn, thuộc tính, nội dung, vị trí, quan hệ cha-con hoặc điều kiện predicate.

Ví dụ, với tài liệu XML mô tả danh mục:

~~~xml
<catalog>
  <item sku="BK-104">
    <title>Security Engineering</title>
    <category>Books</category>
    <status>active</status>
  </item>
  <item sku="HW-208">
    <title>Network Adapter</title>
    <category>Hardware</category>
    <status>active</status>
  </item>
</catalog>
~~~

Biểu thức XPath sau chọn phần tử item có thuộc tính sku bằng một giá trị xác định:

~~~xpath
/catalog/item[@sku = 'BK-104']
~~~

Trong biểu thức trên:

- Đường dẫn xác định vị trí nút trong cây XML.
- Predicate trong ngoặc vuông lọc các nút phù hợp.
- Thuộc tính và nội dung phần tử có thể được so sánh với giá trị.
- Kết quả có thể là một hoặc nhiều nút, tùy tài liệu và biểu thức.

Khi ứng dụng tạo biểu thức từ dữ liệu động, cần giữ cấu trúc XPath cố định và truyền giá trị qua cơ chế biến của thư viện. Nếu dữ liệu được nối trực tiếp vào biểu thức, ứng dụng có thể vô tình biến giá trị thành một phần của cú pháp.

## XPath injection là gì?

Một ứng dụng có thể cần tìm sản phẩm theo mã SKU do người dùng chọn. Nếu ứng dụng tạo query bằng cách ghép chuỗi, dữ liệu đầu vào có thể thay đổi điều kiện predicate hoặc cấu trúc biểu thức. Khi đó, kết quả truy vấn có thể vượt khỏi bản ghi dự kiến.

Mẫu triển khai dễ lỗi:

~~~python
from lxml import etree

sku = request.args["sku"]
expression = "/catalog/item[@sku = '" + sku + "']"
matches = root.xpath(expression)
~~~

Ở đây, dữ liệu từ request được chèn trực tiếp vào cú pháp XPath. Nếu giá trị chứa ký tự có ý nghĩa trong biểu thức, ranh giới giữa dữ liệu và cú pháp không còn được bảo đảm. Không nên cố khắc phục bằng cách chỉ xóa dấu nháy hoặc một vài ký tự; cách xử lý đó dễ bỏ sót trường hợp và có thể làm hỏng dữ liệu hợp lệ.

XPath injection có thể gây ra:

- Mở rộng điều kiện tìm kiếm để trả về nhiều nút hơn dự kiến.
- Bỏ qua một điều kiện lọc hoặc kiểm tra nghiệp vụ.
- Đọc dữ liệu của người dùng, tenant hoặc nhóm khác nếu ứng dụng dựa vào kết quả XPath để phân quyền.
- Làm lộ cấu trúc hoặc nội dung tài liệu XML qua response, thông báo lỗi hoặc kênh quan sát.
- Tạo truy vấn tốn tài nguyên trên tài liệu lớn hoặc biểu thức phức tạp, ảnh hưởng tính sẵn sàng.
- Làm sai kết quả xác minh danh tính hoặc trạng thái nếu XPath được dùng trong luồng xác thực.

Tác động phụ thuộc vào dữ liệu XML mà ứng dụng có thể truy cập, quyền của caller, cách xử lý kết quả và mức độ chi tiết của phản hồi. Một truy vấn chỉ tìm danh mục công khai có tác động khác với truy vấn đọc hồ sơ nhân sự hoặc cấu hình danh tính.

## Phân biệt XPath injection với XXE và XSLT injection

Các rủi ro này có thể cùng xuất hiện trong hệ thống xử lý XML nhưng có nguyên nhân khác nhau.

| Loại rủi ro | Nguyên nhân | Điểm kiểm soát chính |
|---|---|---|
| XPath injection | Dữ liệu không tin cậy làm thay đổi biểu thức XPath | Bind biến, giữ cấu trúc query cố định, giới hạn quyền và kiểm tra kết quả |
| XML External Entity (XXE) | XML parser xử lý DTD hoặc external entity không an toàn | Tắt external entity/DTD khi không cần, secure parser và giới hạn truy cập tài nguyên |
| XSLT injection | Dữ liệu không tin cậy ảnh hưởng đến stylesheet hoặc biểu thức XSLT được thực thi | Dùng stylesheet tin cậy, không nội suy dữ liệu vào mã stylesheet và giới hạn extension |
| XML parser abuse | Tài liệu XML được thiết kế để tiêu thụ quá nhiều bộ nhớ, CPU hoặc độ sâu | Giới hạn kích thước, độ sâu, số nút và thời gian xử lý |

Tắt external entity giúp giảm XXE nhưng không tự ngăn XPath injection. Ngược lại, bind biến XPath không làm cho XML parser an toàn trước DTD hoặc entity nguy hiểm. Cần đánh giá từng lớp riêng.

## Nguồn dữ liệu có thể đi đến XPath expression

Nguồn dữ liệu không chỉ là một ô nhập liệu. Trong nhiều ứng dụng, giá trị có thể đi qua nhiều lớp trước khi được dùng để xây dựng biểu thức.

| Nguồn | Ví dụ | Điểm cần theo dõi |
|---|---|---|
| Form web | Mã hồ sơ, tên, mã sản phẩm, trạng thái | Giá trị người dùng gửi đến controller |
| API | Path/query parameter, JSON field, header | Endpoint chuyển dữ liệu đến service hoặc repository |
| SOAP request | Giá trị trong XML body hoặc SOAP header | Dữ liệu từ client hoặc đối tác được dùng trong truy vấn |
| Tệp XML tải lên | Metadata, tên phần tử, thuộc tính và nội dung | Nội dung tài liệu có thể được truy vấn sau khi lưu |
| Database | Giá trị nhập từ hệ thống khác hoặc người dùng trước đó | Dữ liệu lưu trữ vẫn có thể không đáng tin |
| Cấu hình | Tên phần tử, namespace, selector hoặc filter | Quyền sửa cấu hình và nguồn phát hành cấu hình |
| Tích hợp danh tính | Subject, group, role, attribute hoặc claim | XPath có thể được dùng để chọn node trong tài liệu danh tính |
| Queue và job | Mã tài nguyên, filter hoặc tham số tác vụ | Dữ liệu được xử lý trễ bởi worker |
| Pipeline và công cụ nội bộ | Tham số kiểm tra, tên artifact hoặc cấu hình build | Đầu vào có thể đến từ branch, pull request hoặc người vận hành |

Ví dụ, người dùng gửi mã hồ sơ qua API; service lưu yêu cầu vào queue; worker lấy giá trị rồi tìm một nút trong XML export. Nếu chỉ rà soát controller, đường dữ liệu đến XPath sink ở worker có thể bị bỏ sót. Cần lần theo cả luồng đồng bộ và bất đồng bộ.

## XPath sink và vị trí cần kiểm kê

**XPath sink** là vị trí ứng dụng biên dịch, đánh giá hoặc thực thi biểu thức XPath. Một số vị trí phổ biến:

- Hàm gọi XPath trong thư viện XML của ngôn ngữ lập trình.
- Thành phần repository hoặc service tạo query từ tham số request.
- Bộ lọc XML trong hệ thống SOAP hoặc cổng tích hợp.
- Logic chọn node trong SAML hoặc tài liệu danh tính.
- XPath expression trong XSLT stylesheet, cấu hình hoặc quy trình chuyển đổi.
- Worker xử lý XML upload, báo cáo, tài liệu hoặc message.
- Công cụ quản trị dùng XPath để lọc dữ liệu hoặc kiểm tra cấu hình.
- Thư viện wrapper nội bộ nhận chuỗi XPath do caller cung cấp.

Không chỉ tìm hàm có tên xpath. Một thư viện có thể ẩn việc biên dịch và thực thi XPath phía sau API tìm kiếm hoặc mapping. Cần xác minh code path, dependency, cách query được tạo và dữ liệu nào có thể ảnh hưởng đến expression.

## Mô hình source-to-sink và ranh giới tin cậy

Sơ đồ dưới đây minh họa đường đi từ request đến kết quả XPath:

~~~mermaid
flowchart LR
    USER[Người dùng / đối tác] --> INPUT[Form / API / SOAP / XML file]
    INPUT --> SERVICE[Controller / service]
    SERVICE --> STORE[Database / queue / XML document]
    STORE --> BUILD[XPath query construction]
    BUILD --> SINK[XPath compile / evaluate]
    SINK --> RESULT[Node selection / result handling]
    RESULT --> DATA[(Response / business decision)]
    VAR[XPath variable binding] -. giữ dữ liệu riêng khỏi query .-> SINK
    AUTHZ[Authorization và tenant check] -. kiểm soát truy cập .-> RESULT
    LIMIT[Query / document limits] -. giới hạn tài nguyên .-> SINK
    AUDIT[Audit và monitoring] -. quan sát .-> SERVICE
~~~

Ở mỗi ranh giới, cần xác định:

1. Ai có thể tạo hoặc sửa giá trị đầu vào?
2. Giá trị được lưu hoặc chuyển qua những thành phần nào?
3. Thành phần nào xây dựng biểu thức XPath?
4. Dữ liệu được bind như biến hay nối trực tiếp vào query?
5. Tài liệu XML nào được truy vấn và tài liệu đó có chứa dữ liệu nhạy cảm không?
6. Kết quả XPath được dùng để hiển thị, ra quyết định nghiệp vụ hay phân quyền?
7. Quyền của caller có được kiểm tra độc lập với điều kiện XPath không?
8. Có giới hạn kích thước tài liệu, độ phức tạp truy vấn và thời gian xử lý không?

Validation ở form không đủ nếu dữ liệu có thể thay đổi qua API, queue, database hoặc cấu hình. Cần bảo đảm tại sink rằng dữ liệu vẫn được xử lý như giá trị, không bị diễn giải thành cú pháp XPath.

## Các mẫu triển khai tạo ra rủi ro

### Ghép chuỗi vào biểu thức

Đây là mẫu phổ biến nhất: ứng dụng nối giá trị đầu vào vào chuỗi query. Việc thêm dấu nháy quanh giá trị không tạo ra bảo đảm an toàn nếu ứng dụng không xử lý đúng mọi ký tự và quy tắc XPath.

Giải pháp ưu tiên là dùng XPath variable binding. Biểu thức giữ nguyên cấu trúc và giá trị được truyền riêng qua API của thư viện.

### Cho caller cung cấp toàn bộ XPath expression

Một số công cụ quản trị hoặc API tìm kiếm cho phép caller gửi selector hoặc biểu thức XPath tự do. Điều này có thể biến ứng dụng thành bộ thực thi truy vấn tùy ý trên tài liệu mà tiến trình có quyền đọc.

Nếu nghiệp vụ thực sự cần bộ lọc linh hoạt, nên thiết kế một ngôn ngữ lọc có giới hạn hoặc schema filter riêng, rồi ánh xạ các lựa chọn được phép thành XPath cố định. Không nhận XPath tùy ý từ client trừ khi chức năng đó được thiết kế như một công cụ truy vấn đặc quyền với xác thực, phân quyền, giới hạn và kiểm toán riêng.

### Nội suy tên phần tử, thuộc tính hoặc namespace

XPath variable thường dùng để truyền giá trị, không thay thế trực tiếp cho tên phần tử, tên thuộc tính hoặc cấu trúc đường dẫn. Nếu tên node phải thay đổi theo nghiệp vụ, dùng allowlist ánh xạ lựa chọn sang fragment đã định nghĩa trước. Không chèn trực tiếp tên node hoặc namespace do người dùng cung cấp.

### Dùng kết quả XPath làm quyết định phân quyền

Ứng dụng có thể dùng XPath để tìm một user hoặc record rồi kết luận caller có quyền truy cập. Nếu query bị mở rộng hoặc tài liệu chứa nhiều tenant, kết quả có thể bao gồm node không thuộc caller. Quyền phải được kiểm tra độc lập dựa trên principal đã xác thực, tenant và quan hệ sở hữu ở lớp nghiệp vụ.

### Hiển thị lỗi parser hoặc kết quả quá chi tiết

Thông báo lỗi XPath có thể tiết lộ cấu trúc tài liệu, tên node, đường dẫn nội bộ hoặc một phần biểu thức. Response khác nhau theo kết quả true/false cũng có thể tạo kênh suy luận dữ liệu. Client nên nhận lỗi tổng quát; log nội bộ giữ mã lỗi và ngữ cảnh cần thiết nhưng phải loại bỏ dữ liệu nhạy cảm.

### Query phức tạp trên tài liệu lớn

Biểu thức có nhiều bước tìm kiếm, predicate lồng nhau hoặc hàm xử lý chuỗi trên XML lớn có thể tiêu tốn CPU và bộ nhớ. Nếu caller có thể kiểm soát expression hoặc kích thước tài liệu, rủi ro từ chối dịch vụ tăng lên. Cần giới hạn kích thước XML, số nút, độ sâu, thời gian và cấu trúc query được phép.

## Phòng ngừa bằng XPath variable binding

Biện pháp cốt lõi là giữ cấu trúc XPath cố định và truyền dữ liệu qua biến. Khi thư viện hỗ trợ variable binding, giá trị được xử lý như dữ liệu thay vì được ghép thành cú pháp.

### Python với lxml

Mẫu dễ lỗi:

~~~python
from lxml import etree

sku = request.args["sku"]
expression = "/catalog/item[@sku = '" + sku + "']"
matches = root.xpath(expression)
~~~

Mẫu an toàn hơn:

~~~python
from lxml import etree

sku = request.args["sku"]
matches = root.xpath(
    "/catalog/item[@sku = $sku]",
    sku=sku
)
~~~

Trong ví dụ an toàn, expression được cố định; thư viện bind sku như một giá trị XPath. Chuỗi đầu vào không thể thay đổi cấu trúc predicate. Ứng dụng vẫn cần xác thực độ dài và định dạng SKU theo quy tắc nghiệp vụ, kiểm tra quyền truy cập bản ghi và giới hạn tài liệu.

### Java với JAXP

JAXP cho phép cung cấp giá trị biến thông qua XPathVariableResolver. Ví dụ:

~~~java
import java.util.List;
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathFactory;
import javax.xml.xpath.XPathVariableResolver;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

String sku = request.getParameter("sku");

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    @Override
    public Object resolveVariable(QName name) {
        if ("sku".equals(name.getLocalPart())) {
            return sku;
        }
        return null;
    }
});

NodeList matches = (NodeList) xpath.evaluate(
    "/catalog/item[@sku = $sku]",
    document,
    XPathConstants.NODESET
);
~~~

Ví dụ minh họa cách bind biến; trong ứng dụng thực tế cần quản lý resolver theo từng request hoặc expression để tránh dùng nhầm giá trị giữa các giao dịch đồng thời. Không chia sẻ một resolver có trạng thái mutable giữa các request nếu không có cơ chế đồng bộ và cô lập phù hợp.

### Khi cần chọn cấu trúc query

Variable binding phù hợp với giá trị như mã sản phẩm, tên người dùng hoặc trạng thái. Nó không dùng để thay tên node, tên thuộc tính hay đoạn cú pháp tùy ý. Với lựa chọn cấu trúc, dùng ánh xạ cố định:

~~~python
ALLOWED_FIELDS = {
    "sku": "@sku",
    "status": "status",
    "category": "category",
}

field = request.args["field"]
path = ALLOWED_FIELDS.get(field)
if path is None:
    raise ValueError("Unsupported field")

expression = f"/catalog/item[{path} = $value]"
matches = root.xpath(expression, value=request.args["value"])
~~~

Trong ví dụ này, fragment cấu trúc chỉ đến từ allowlist do ứng dụng kiểm soát; giá trị tìm kiếm vẫn được bind riêng. Không mở rộng allowlist bằng dữ liệu do caller tự gửi.

Nếu thư viện không hỗ trợ biến, ưu tiên đổi thư viện hoặc dùng API có hỗ trợ. Tự viết hàm escape XPath literal dễ sai khi dữ liệu chứa cả dấu nháy đơn và dấu nháy kép hoặc khi có nhiều lớp xử lý. Chỉ dùng helper đã được kiểm chứng nếu không có lựa chọn khác và cần review riêng.

## Phân quyền và xử lý kết quả sau XPath

Bind biến ngăn dữ liệu thay đổi cú pháp truy vấn, nhưng không tự bảo đảm người dùng được phép xem kết quả. Ví dụ, query tìm hồ sơ theo mã nhân viên có thể trả về node hợp lệ về cú pháp nhưng vẫn thuộc phòng ban hoặc tenant khác.

Các lớp cần có:

- Xác thực principal trước khi thực hiện thao tác.
- Xác định tenant hoặc phạm vi dữ liệu từ ngữ cảnh tin cậy, không lấy quyền từ tham số tùy ý.
- Kiểm tra caller có quyền trên đối tượng được chọn hay không.
- Chỉ trả các trường và node cần thiết cho mục đích nghiệp vụ.
- Không để thông báo lỗi hoặc số lượng kết quả tiết lộ dữ liệu ngoài quyền.
- Ghi audit cho thao tác truy vấn dữ liệu nhạy cảm hoặc quản trị.

Nếu XPath dùng để chọn node trong tài liệu SAML hoặc tài liệu danh tính, cần tuân theo thư viện và profile xác minh chuẩn. Không tự viết logic XPath để chọn assertion hoặc subject theo vị trí tùy tiện. Phải xác minh chữ ký, issuer, audience, thời hạn, recipient và các điều kiện liên quan bằng thư viện phù hợp; XPath selection không thay thế xác minh chữ ký và chính sách tin cậy.

## Bảo vệ XML parser và giới hạn tài nguyên

XPath hoạt động trên cây XML đã được phân tích. Vì vậy, cần bảo vệ cả parser và quá trình đánh giá query:

- Tắt DTD và external entity khi ứng dụng không cần chúng.
- Dùng chế độ secure processing hoặc cấu hình parser an toàn theo thư viện.
- Không cho parser truy cập file hoặc mạng ngoài dự kiến.
- Giới hạn kích thước tài liệu, độ sâu cây, số lượng node và kích thước text node.
- Giới hạn thời gian xử lý và kích thước kết quả.
- Dùng schema validation khi phù hợp, nhưng không xem schema là biện pháp chống XPath injection.
- Tách tài liệu theo tenant hoặc phạm vi dữ liệu nếu có thể, thay vì truy vấn một XML lớn chứa dữ liệu của nhiều nhóm.
- Cập nhật thư viện parser và XPath engine theo quy trình quản lý dependency.

Parser hardening chủ yếu giảm XXE và XML resource exhaustion. XPath variable binding vẫn cần thiết để ngăn dữ liệu thay đổi cấu trúc biểu thức. Ngược lại, query được bind an toàn không có nghĩa một XML parser cho phép external entity là an toàn.

## Thiết kế bản ghi XPath inventory

Mỗi điểm thực thi XPath nên được ghi nhận để có thể theo dõi nguồn dữ liệu, query, tài liệu và quyền truy cập.

| Trường | Nội dung cần ghi |
|---|---|
| XPath sink ID | Định danh điểm compile/evaluate XPath |
| Application / service | Thành phần sử dụng XPath |
| Source | Form, API, SOAP, XML file, database, queue hoặc config |
| Dataflow | Đường đi từ nguồn đến query construction và sink |
| XML document | Loại tài liệu, nơi lưu, chủ sở hữu và mức nhạy cảm |
| Query purpose | Tìm kiếm, lọc, xác minh, mapping hoặc quyết định nghiệp vụ |
| Expression location | Mã nguồn, template, stylesheet hoặc cấu hình |
| Dynamic components | Giá trị, tên node, attribute hoặc fragment có thể thay đổi |
| Variable binding | Thư viện, biến và cách bind giá trị |
| Namespace handling | Prefix, namespace URI và nguồn cấu hình |
| Caller / principal | Ai hoặc workload nào có thể kích hoạt query |
| Authorization | Quyền trên document, node, tenant và hành động |
| Parser configuration | DTD, external entity, secure processing và giới hạn |
| Resource limits | Kích thước XML, độ sâu, thời gian và giới hạn kết quả |
| Error / logging | Hành vi lỗi, redaction và audit event |
| Owner / evidence | Nhóm chịu trách nhiệm, test, code reference và ngày xác minh |

Không lưu toàn bộ tài liệu XML hoặc dữ liệu nhạy cảm vào inventory nếu không cần. Ghi metadata, nguồn tham chiếu và phân loại dữ liệu; giới hạn quyền truy cập đến bản ghi inventory vì nó có thể mô tả cấu trúc và điểm truy cập nội bộ.

## Quy trình khám phá và đánh giá XPath injection surface

### 1. Xác định phạm vi

Liệt kê ứng dụng, API, SOAP service, worker, repository, tài liệu XML, môi trường và nhóm chủ sở hữu thuộc phạm vi. Xác định loại dữ liệu thử nghiệm, tài khoản và quyền được phép sử dụng. Ghi rõ các hệ thống đối tác hoặc IdP ngoài phạm vi.

### 2. Tìm XPath sink

Rà soát source code, dependency, cấu hình, stylesheet và wrapper để tìm nơi biên dịch hoặc đánh giá XPath. Kiểm tra cả code đồng bộ, worker, tác vụ định kỳ và tích hợp XML.

### 3. Lần theo nguồn dữ liệu

Với mỗi sink, xác định giá trị nào đến từ request, XML upload, database, queue, cấu hình hoặc hệ thống bên ngoài. Theo dõi qua các bước mapping, serialization, lưu trữ và xử lý nền. Ghi rõ nơi validation được thực hiện.

### 4. Kiểm tra cách xây dựng expression

Xác minh query có được ghép chuỗi hay không; giá trị có được bind bằng variable resolver hoặc API tương đương không; caller có thể kiểm soát toàn bộ expression, tên node hoặc fragment không. Kiểm tra namespace và cấu trúc query có lấy từ nguồn tin cậy không.

### 5. Đánh giá tài liệu và parser

Xác định dữ liệu XML chứa thông tin gì, phạm vi tenant ra sao, tài liệu được tạo bởi ai và parser được cấu hình thế nào. Kiểm tra DTD, external entity, giới hạn kích thước, độ sâu, số node và thời gian xử lý.

### 6. Đánh giá quyền và kết quả

Xác minh caller được phép truy vấn tài liệu và node nào; kết quả được dùng để hiển thị hay quyết định quyền; backend có kiểm tra object/tenant độc lập không; và response có tiết lộ dữ liệu ngoài phạm vi không.

### 7. Kiểm thử an toàn

Dùng XML và tài khoản thử nghiệm. Kiểm tra giá trị hợp lệ có dấu nháy, ký tự Unicode, chuỗi rỗng, giá trị quá dài và giá trị ngoài allowlist. Xác minh biến được bind như dữ liệu, cấu trúc query không thay đổi, người dùng không thể chọn node ngoài quyền và lỗi không tiết lộ nội dung tài liệu. Không thử trích xuất dữ liệu thật hoặc làm quá tải dịch vụ.

### 8. Ghi nhận và cập nhật inventory

Ghi sink, source, dataflow, expression, cơ chế binding, parser, document, principal, quyền, giới hạn, owner và bằng chứng. Theo dõi khắc phục, xác minh lại bằng test phù hợp và cập nhật khi thay đổi thư viện, query, schema hoặc nguồn dữ liệu.

## Ví dụ: tìm hồ sơ nhân viên trong XML

Một dịch vụ nội bộ lưu danh mục nhân viên ở XML và cung cấp API tìm hồ sơ theo mã nhân viên. Mỗi hồ sơ có mã, tên và phòng ban. API chỉ được phép trả hồ sơ thuộc phạm vi mà caller được truy cập.

Mẫu dễ lỗi:

~~~python
employee_id = request.args["employeeId"]
expression = "/directory/employee[@id = '" + employee_id + "']"
nodes = document.xpath(expression)
~~~

Mẫu an toàn hơn:

~~~python
employee_id = request.args["employeeId"]
nodes = document.xpath(
    "/directory/employee[@id = $employee_id]",
    employee_id=employee_id
)

if not nodes:
    return not_found()

employee = nodes[0]
if not authorization.can_view_employee(current_principal, employee):
    return forbidden()

return serialize_allowed_fields(employee)
~~~

Ở mẫu an toàn, giá trị employee_id được bind thành biến XPath; sau khi chọn node, ứng dụng vẫn kiểm tra quyền của principal đối với nhân viên đó và chỉ trả các trường được phép. Cần xử lý trường hợp có nhiều node trùng ID theo quy tắc dữ liệu, không tùy tiện chọn phần tử đầu tiên nếu tính duy nhất chưa được bảo đảm.

| Thành phần | Rủi ro | Kiểm soát |
|---|---|---|
| API parameter | Giá trị có thể thay đổi biểu thức | Kiểm tra định dạng và bind biến |
| XML document | Có thể chứa dữ liệu nhiều phòng ban | Phân loại dữ liệu và giới hạn quyền truy cập |
| XPath expression | Ghép chuỗi làm thay đổi predicate | Cấu trúc query cố định |
| Query result | Có thể trả node ngoài phạm vi caller | Authorization độc lập theo principal và object |
| Error response | Có thể tiết lộ cấu trúc XML | Thông báo tổng quát và log đã redaction |

## Ưu tiên rủi ro XPath injection

Các yếu tố nên được xem xét khi xếp hạng:

- Nguồn dữ liệu có thể bị người dùng Internet, đối tác hoặc người dùng đã xác thực kiểm soát.
- Expression được ghép chuỗi hay nhận toàn bộ từ caller.
- XPath có truy vấn tài liệu chứa dữ liệu cá nhân, tài chính, danh tính hoặc bí mật không.
- Kết quả có được dùng để xác thực, phân quyền hoặc quyết định nghiệp vụ không.
- Tài liệu có chứa dữ liệu của nhiều tenant hoặc nhiều nhóm không.
- Caller có thể truy vấn nhiều node, expression phức tạp hoặc tài liệu lớn không.
- Lỗi và response có thể tiết lộ thông tin về cấu trúc hoặc nội dung XML không.
- Parser và XPath engine có giới hạn tài nguyên, logging và giám sát phù hợp không.

| Mức ưu tiên | Dấu hiệu gợi ý | Hành động |
|---|---|---|
| Khẩn cấp | Expression từ Internet/đối tác được ghép trực tiếp và có thể truy cập tài liệu nhạy cảm hoặc ảnh hưởng quyết định xác thực | Giới hạn đường truy cập, khắc phục query construction và xác minh phạm vi dữ liệu |
| Cao | XPath động trên dữ liệu người dùng, thiếu variable binding hoặc thiếu kiểm tra quyền trên kết quả | Ưu tiên bind biến, cố định query và bổ sung authorization |
| Trung bình | Query đã bind nhưng parser, giới hạn tài nguyên, lỗi hoặc logging chưa đầy đủ | Bổ sung hardening và kiểm thử theo thời hạn |
| Thấp | Expression cố định, biến được bind, quyền được kiểm tra và tài liệu có giới hạn phù hợp | Duy trì giám sát và rà soát theo chu kỳ |

Đây là khung tham khảo. Cần điều chỉnh theo độ nhạy dữ liệu, mức phơi lộ, tác động nghiệp vụ và độ tin cậy của bằng chứng.

## Kiểm thử và xác minh sau khắc phục

Kiểm thử nên tập trung xác nhận dữ liệu được xử lý như giá trị và quyền được áp dụng độc lập:

- Dùng chuỗi hợp lệ có dấu nháy đơn, dấu nháy kép hoặc ký tự Unicode để xác minh variable binding.
- Xác minh expression giữ nguyên cấu trúc khi giá trị đầu vào thay đổi.
- Kiểm tra giá trị ngoài allowlist bị từ chối trước khi chọn node.
- Xác minh caller không thể gửi toàn bộ XPath expression hoặc thay đổi tên node/fragment ngoài danh sách được phép.
- Dùng hai tài khoản hoặc tenant thử nghiệm để kiểm tra không thể xem node thuộc phạm vi khác.
- Kiểm tra kết quả rỗng, nhiều kết quả, node thiếu thuộc tính và dữ liệu sai schema.
- Kiểm tra giới hạn kích thước XML, độ sâu, số node và thời gian query.
- Xác minh lỗi không tiết lộ expression, đường dẫn nội bộ hoặc nội dung XML.
- Kiểm tra parser không truy cập external entity hoặc tài nguyên ngoài dự kiến.
- Xác minh log có đủ sự kiện nhưng không chứa tài liệu, credential hoặc dữ liệu nhạy cảm không cần thiết.

Không cần dùng payload khai thác trên dữ liệu thật để xác minh biện pháp. Có thể dùng fixture XML, mock repository và test unit để chứng minh query structure không thay đổi. Kiểm thử runtime phải nằm trong môi trường và phạm vi được phê duyệt.

## Duy trì inventory khi hệ thống thay đổi

XPath surface thay đổi khi ứng dụng thêm endpoint XML, thay parser, thêm tài liệu, sửa query hoặc chuyển thư viện. Cần cập nhật inventory khi:

- Thêm hoặc thay biểu thức XPath, XSLT hoặc wrapper query.
- Thêm nguồn dữ liệu mới từ API, SOAP, upload, queue hoặc đối tác.
- Thay đổi tài liệu XML, schema, namespace hoặc phạm vi tenant.
- Thay thư viện parser, XPath engine hoặc cấu hình secure processing.
- Thay cách xác thực, phân quyền hoặc sử dụng kết quả query.
- Thêm tính năng lọc động, tìm kiếm nâng cao hoặc cho phép người dùng chọn trường.
- Phát hiện query được ghép chuỗi, lỗi parser tiết lộ dữ liệu hoặc truy vấn tiêu thụ tài nguyên bất thường.

Có thể đưa rà soát XPath sink vào code review, SAST, kiểm tra dependency và quy trình thiết kế tích hợp XML. Công cụ tự động có thể phát hiện các vị trí tạo XPath từ chuỗi động, nhưng cần xác minh dataflow và khả năng kiểm soát thực tế. Không coi mọi XPath expression là lỗ hổng; query cố định với biến được bind và quyền phù hợp là cách dùng bình thường.

Các chỉ số hữu ích gồm số XPath sink đã kiểm kê, tỷ lệ sink dùng variable binding, số query nhận expression từ caller, số sink truy cập XML nhạy cảm, tỷ lệ tài liệu có giới hạn parser, số phát hiện thiếu authorization và thời gian xử lý sink chưa có owner.

## Những nhầm lẫn thường gặp

- **Chỉ XML upload mới có XPath injection.** API, SOAP, database, queue, cấu hình và tài liệu nội bộ cũng có thể cung cấp dữ liệu ảnh hưởng query.
- **Escape dấu nháy là đủ.** XPath có nhiều ngữ cảnh và thư viện khác nhau; variable binding đáng tin cậy hơn tự escape.
- **Bind biến tự động giải quyết phân quyền.** Nó ngăn thay đổi cấu trúc query nhưng không quyết định caller được xem node nào.
- **Tắt DTD là đã ngăn XPath injection.** Đây là biện pháp chính cho một số rủi ro XML parser/XXE, không thay thế bind biến.
- **XPath injection và XXE là cùng một lỗi.** Một lỗi ở query construction, một lỗi ở cách parser xử lý external entity.
- **Chỉ cần kiểm tra endpoint, không cần worker.** Dữ liệu có thể đi qua database hoặc queue rồi mới đến XPath sink.
- **Không có lỗi parser nghĩa là query an toàn.** Biểu thức vẫn có thể trả về dữ liệu ngoài dự kiến mà không phát sinh lỗi.
- **Caller được đăng nhập có thể truy vấn mọi node.** Xác thực không thay thế quyền trên document, object và tenant.
- **Có thể cho người dùng gửi XPath tùy ý để tăng tính linh hoạt.** Điều này biến ứng dụng thành bộ thực thi truy vấn đặc quyền và cần thiết kế kiểm soát riêng.
- **Tài liệu XML nhỏ thì không cần giới hạn.** Nhiều request hoặc biểu thức phức tạp vẫn có thể tiêu thụ tài nguyên đáng kể.

## Tự kiểm tra

1. XPath injection xảy ra khi dữ liệu đầu vào tác động đến biểu thức như thế nào?
2. Phân biệt XPath injection, XXE và XSLT injection.
3. Vì sao variable binding an toàn hơn ghép chuỗi hoặc tự escape XPath literal?
4. Variable binding không giải quyết những vấn đề phân quyền nào?
5. Những nguồn dữ liệu nào có thể đi qua queue hoặc database trước khi đến XPath sink?
6. Vì sao cần kiểm kê cả XML parser và XPath engine?
7. Những trường nào cần ghi trong XPath inventory để theo dõi source, sink, document và quyền?

## Kết luận

XPath injection surface gồm các nguồn dữ liệu có thể ảnh hưởng đến biểu thức XPath, các điểm biên dịch/đánh giá query và tài liệu XML mà query có thể truy cập. Kiểm kê hiệu quả cần lần theo dataflow từ form, API, SOAP, XML file, database và queue đến XPath sink; xác định query construction, variable binding, parser, quyền và giới hạn tài nguyên. Giữ cấu trúc query cố định, bind giá trị qua biến, kiểm tra quyền độc lập trên kết quả và harden XML parser giúp giảm nguy cơ thay đổi truy vấn, lộ dữ liệu và cạn kiệt tài nguyên. Khi các sink được ghi nhận, kiểm thử bằng dữ liệu giả lập và cập nhật cùng thay đổi hệ thống, tổ chức có thể kiểm soát tốt hơn các điểm xử lý XML trong bề mặt tấn công.
