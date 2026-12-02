# XInclude: ngăn tài liệu XML chưa tin cậy điều khiển việc nạp tài nguyên bên ngoài

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **XML Inclusions (XInclude)** và cơ chế `xi:include` tham chiếu nội dung từ một tài nguyên khác vào cây XML.
2. Phân biệt **XInclude** với **XML External Entity (XXE)**, DTD, XML Schema import/include, XSLT `document()` và các bước đọc file của ứng dụng.
3. Nhận biết các thành phần quan trọng: namespace XInclude, `href`, `parse="xml"`, `parse="text"`, `xpointer`, `xi:fallback`, `xml:base` và bộ phân giải URI.
4. Phân tích rủi ro **đọc file không được phép, server-side request forgery (SSRF), lộ dữ liệu, thay đổi nội dung và tiêu tốn tài nguyên** nếu bộ xử lý XInclude được kích hoạt cho XML không tin cậy.
5. Phân biệt việc **parse XML** với việc **thực thi bước XInclude processing**; hiểu vì sao tắt external entities, DTD hoặc bật `no_network` không tự chứng minh XInclude an toàn.
6. Thiết lập ranh giới an toàn trong Python `lxml`/`xml.etree` và Java JAXP, ưu tiên **không xử lý XInclude** nếu tính năng không cần.
7. Khi nghiệp vụ bắt buộc ghép tài liệu, xây **resource registry/allowlist**, kiểm scheme/path/tenant/owner, giới hạn độ sâu và dung lượng; kiểm thử đường nạp thực tế thay vì chỉ kiểm một chuỗi XML.

Bài thuộc chương **XML và XXE** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu lỗ hổng injection khi dữ liệu chưa tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng các biện pháp tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trọng tâm tài liệu là **XInclude**: một cơ chế ghép tài liệu XML hợp lệ nhưng có thể trở thành ranh giới bảo mật nguy hiểm khi người gửi XML được quyền chỉ định file hoặc URL để hệ thống tải và chèn vào tài liệu.

## 1. XInclude giải quyết vấn đề gì?

Một tài liệu XML có thể được chia thành nhiều phần để tái sử dụng. Thay vì sao chép một phần nội dung vào từng tài liệu, bên tạo XML đặt một **include directive** chỉ tới một tài nguyên khác; bộ xử lý tương thích XInclude có thể tải nội dung và thay directive bằng kết quả.

Ví dụ tài liệu chính:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<manual xmlns:xi="http://www.w3.org/2001/XInclude">
  <title>Hướng dẫn sử dụng</title>
  <xi:include href="chapters/introduction.xml" parse="xml"/>
</manual>
~~~

Tài nguyên được duyệt `chapters/introduction.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<chapter>
  <heading>Giới thiệu</heading>
  <paragraph>Nội dung từ tài liệu riêng.</paragraph>
</chapter>
~~~

Khi **một XInclude processor thực sự được bật** và có quyền truy cập file, kết quả có thể trở thành:

~~~xml
<manual>
  <title>Hướng dẫn sử dụng</title>
  <chapter>
    <heading>Giới thiệu</heading>
    <paragraph>Nội dung từ tài liệu riêng.</paragraph>
  </chapter>
</manual>
~~~

Đây là hành vi hợp lệ trong workflow biên soạn tài liệu tin cậy. **Vấn đề xuất hiện khi tài liệu chính, đường dẫn `href`, base URI hoặc tài nguyên được nạp lại do bên chưa tin cậy kiểm soát**, trong khi chương trình xử lý với quyền file/network của backend.

**Không phải XML parser nào cũng tự xử lý XInclude.** Tài liệu chứa `xi:include` chỉ là XML có phần tử trong một namespace đặc biệt cho tới khi một component gọi bước XInclude hoặc bật cấu hình tương ứng. Nhận diện đúng **bước xử lý** là điều kiện đầu tiên để xác định nguy cơ.

## 2. Ranh giới tin cậy trong chuỗi xử lý

~~~mermaid
flowchart TD
    A["HTTP/XML upload, queue, database, partner feed"] --> B["XML parser"]
    B --> C["Cây XML có các xi:include nodes"]
    C --> D{"Có xử lý XInclude?"}
    D -->|Không| E["Giữ như data / từ chối include theo policy"]
    D -->|Có| F["Resolve href + base URI + xpointer"]
    F --> G{"Resource có được cấp phép?"}
    G -->|Không| X["Fail closed"]
    G -->|Có| H["Đọc file / HTTP / tài nguyên khác"]
    H --> I["Parse XML hoặc nạp text"]
    I --> J["Chèn nội dung vào cây tài liệu"]
    J --> K["Business logic / transform / export"]
    E --> K
~~~

Mỗi bước có một câu hỏi bảo mật khác nhau:

| Bước | Câu hỏi |
|---|---|
| Nhận XML | Người gửi là ai? Có được chọn tài liệu và tác vụ này không? |
| Parse XML | DTD, external entities, entity expansion và giới hạn parser có được kiểm soát? |
| Quyết định XInclude | Có thực sự cần ghép file? Ai có quyền bật tính năng? |
| Resolve URI | `href` được hiểu theo base URI nào? Cho phép scheme và nguồn nào? |
| Đọc tài nguyên | Tài khoản backend có quyền OS/network gì? Resource thuộc tenant nào? |
| Ghép nội dung | Có giới hạn độ sâu, số include, dung lượng, thời gian và nesting không? |
| Sử dụng kết quả | Nội dung ghép có thể ảnh hưởng authorization, template, XPath, HTML hay output khác không? |

**Một input đi qua parser XML thành công không có nghĩa tài nguyên mà nó tham chiếu đã được cấp quyền.** Tương tự, một resource được phép đọc không tự bảo đảm nội dung của nó an toàn cho bước xử lý sau.

## 3. Namespace XInclude và cách nhận diện đúng

Namespace chuẩn của XInclude là:

~~~text
http://www.w3.org/2001/XInclude
~~~

Phần tử XInclude có **expanded name** là:

~~~text
{http://www.w3.org/2001/XInclude}include
~~~

Ví dụ:

~~~xml
<document xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include href="chapter.xml"/>
</document>
~~~

Đoạn sau vẫn có cùng ý nghĩa vì prefix có thể thay:

~~~xml
<document xmlns:load="http://www.w3.org/2001/XInclude">
  <load:include href="chapter.xml"/>
</document>
~~~

Vì thế, kiểm tra chuỗi raw XML chỉ bằng cách tìm `"<xi:include"` là **không đáng tin**. Attacker hoặc hệ thống bên ngoài có thể sử dụng namespace prefix khác mà vẫn biểu diễn cùng phần tử. Nên nhận diện **namespace URI và local name** sau khi parse XML an toàn.

### Không nhầm với phần tử có tên gần giống

~~~xml
<document>
  <include href="chapter.xml"/>
</document>
~~~

Nếu không nằm trong namespace XInclude, `include` trên chỉ là element XML thông thường đối với XInclude processor. Nó có thể được một **ứng dụng tùy biến** hiểu theo cách riêng, nên vẫn cần rà soát logic ứng dụng; nhưng không tự là XInclude chuẩn.

## 4. Các thuộc tính và phần tử quan trọng

| Thành phần | Vai trò trong XInclude | Câu hỏi bảo mật |
|---|---|---|
| `xi:include` | Yêu cầu chèn tài nguyên khác | Có được cho phép ở nguồn tài liệu này không? |
| `href` | URI reference của tài nguyên cần tải | Scheme/path/host và resource rights là gì? |
| `parse="xml"` | Đọc nội dung như XML và chèn cấu trúc XML | XML parser phụ có cấu hình bảo mật thế nào? |
| `parse="text"` | Đọc nội dung tài nguyên dưới dạng văn bản | Có thể đọc file text ngoài quyền hoặc làm lộ dữ liệu không? |
| `xpointer` | Chỉ định phần nội dung XML cần chọn; hỗ trợ tùy implementation | Có giới hạn biểu thức/cú pháp được sử dụng không? |
| `encoding` | Thông tin mã hóa khi tải text ở chế độ tương ứng | Có giới hạn decoding/size không? |
| `xi:fallback` | Nội dung thay thế khi include thất bại theo quy tắc bộ xử lý | Có che giấu lỗi hoặc chứa include lồng nhau không? |
| `xml:base` | Ảnh hưởng base URI dùng để resolve relative references | Có thể đổi đường dẫn/đích nạp không? |

**Không phải mọi thư viện triển khai tất cả tính năng hoặc xử lý lỗi giống nhau.** Cần kiểm tra API và hành vi của phiên bản thực tế, nhất là `xpointer`, URL schemes, fallback và custom resource resolvers.

## 5. parse="xml": chèn cấu trúc XML

Ví dụ:

~~~xml
<report xmlns:xi="http://www.w3.org/2001/XInclude">
  <title>Báo cáo quý</title>
  <xi:include href="approved/summary.xml" parse="xml"/>
</report>
~~~

Nếu `approved/summary.xml` chứa:

~~~xml
<summary>
  <status>approved</status>
</summary>
~~~

thì tài liệu sau include có thể xuất hiện một `summary` element thực sự. Điều này làm thay đổi **cấu trúc mà business logic và các bộ đọc XPath/DOM nhìn thấy**.

Rủi ro ngoài đọc file:

- Một element có thể thay đổi trường mà ứng dụng dùng để ra quyết định.
- Nếu hệ thống kiểm chữ ký số hoặc schema **trước** bước ghép nhưng xử lý dữ liệu **sau** bước ghép, đối tượng được phê duyệt có thể khác đối tượng được sử dụng.
- Một phần XML được tải có thể chứa thêm external references, DTD hoặc các cấu trúc mà parser phụ xử lý theo cách khác.
- Một cấu trúc XML đủ lớn hoặc sâu có thể gây chi phí parse/bộ nhớ đáng kể.

Không dùng XInclude như một cách hợp nhất dữ liệu XML từ người dùng khác mà không có resource authorization, schema, provenance và quy tắc thứ tự xử lý.

## 6. parse="text": đọc nội dung không phải XML

`parse="text"` cho phép ghép nội dung text vào tài liệu:

~~~xml
<manual xmlns:xi="http://www.w3.org/2001/XInclude">
  <note>
    <xi:include href="approved/notice.txt" parse="text"/>
  </note>
</manual>
~~~

Với một file `notice.txt` chứa:

~~~text
Thông báo cập nhật tài liệu.
~~~

Nội dung có thể được chèn thành text trong `note`. Tính năng này hữu ích cho dữ liệu thực sự được ủy quyền, nhưng cũng có thể làm **lộ nội dung của file text mà ứng dụng không được phép cung cấp cho người gửi** nếu `href` được chọn tùy ý.

Một điểm cần phân biệt: `parse="text"` **không biến nội dung file thành XML elements bằng cách tự phân tích markup XML** tại bước này. Tuy vậy, nếu sau đó một consumer đọc text đã ghép và đưa nó vào `innerHTML`, template engine, command string hay ngôn ngữ khác, có thể phát sinh **injection ở sink phía sau**.

### Không đánh đồng điều kiện đọc file và khả năng tiết lộ

Một include đọc thành công file không có nghĩa attacker tự nhận được nội dung. Tác động **information disclosure** cần thêm đường xuất dữ liệu, ví dụ backend trả XML sau ghép, đưa trường vào response, log, PDF hoặc một API quan sát được. Khi đánh giá nguy cơ, phải xác minh cả **khả năng đọc** và **đường đưa dữ liệu ra ngoài**.

## 7. XPointer: chọn phần của tài liệu XML được nạp

XInclude có thể sử dụng `xpointer` để chỉ định phần của một tài nguyên XML thay vì toàn bộ tài liệu.

Ví dụ **minh họa cú pháp tùy bộ xử lý hỗ trợ**:

~~~xml
<guide xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include
    href="chapters.xml"
    xpointer="element(/1/2)"
    parse="xml"/>
</guide>
~~~

Việc hỗ trợ XPointer/XPath subsets có thể khác giữa các thư viện. Đừng khẳng định một đoạn `xpointer` cụ thể sẽ hoạt động trên mọi XInclude processor mà không chạy thử với thư viện/version thật.

Tại sao cần quan tâm?

1. `xpointer` có thể làm thay đổi chính xác **đoạn dữ liệu** được ghép.
2. Một URI được phép truy cập **không đồng nghĩa mọi node bên trong tài liệu đều được phép tiết lộ**.
3. Một bộ xử lý XPointer có thể đánh giá biểu thức hoặc namespace references, tạo thêm ranh giới giữa **giá trị** và **cú pháp lựa chọn dữ liệu**.
4. Selector phức tạp hoặc tài liệu lớn có thể tiêu tốn tài nguyên.

Nếu tính năng không cần chọn mảnh tài liệu, hãy **từ chối `xpointer`** ở lớp policy và chỉ chấp nhận những include patterns đã được duyệt. Nếu cần chọn dữ liệu, ưu tiên backend ánh xạ **logical IDs/fields đã kiểm quyền** sang các phép chọn cố định thay vì nhận raw expression từ client.

## 8. xi:fallback và hành vi khi include thất bại

Ví dụ:

~~~xml
<manual xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include href="approved/optional.xml" parse="xml">
    <xi:fallback>
      <notice>Chưa có phần nội dung bổ sung.</notice>
    </xi:fallback>
  </xi:include>
</manual>
~~~

`xi:fallback` là cơ chế thay thế khi include không lấy được tài nguyên theo quy tắc của XInclude processor. Nó có ích cho tài liệu hợp lệ, nhưng không nên dựa vào fallback để xử lý policy:

- Không để việc kiểm quyền thất bại tự động biến thành “không sao, cứ lấy fallback” nếu API phải báo lỗi bảo mật.
- Không dùng fallback để che đi network/file accesses trái phép đã được thử.
- Nội dung fallback cũng có thể chứa các node cần được kiểm tra theo contract.
- Một số lỗi parse/pointer/nội dung không nhất thiết có cùng fallback behavior.

**Chính sách của ứng dụng phải quyết định trước việc include nào được phép**, không chỉ đợi processor thử truy cập rồi mới quan sát kết quả.

## 9. xml:base và giải quyết đường dẫn tương đối

Khi `href` là URI tương đối, bộ xử lý cần một **base URI** để xác định tài nguyên đích. Trong XML, `xml:base` có thể ảnh hưởng cơ chế này.

Ví dụ:

~~~xml
<manual
    xmlns:xi="http://www.w3.org/2001/XInclude"
    xml:base="https://docs.example.com/approved/">
  <xi:include href="chapter.xml" parse="xml"/>
</manual>
~~~

URI tương đối `chapter.xml` có thể được resolve thành một URL theo base URI. Một file được nạp từ disk cũng có thể có **system ID/base URL** do parser hoặc ứng dụng cấp; URL đó ảnh hưởng cách giải quyết các references tương đối.

Đường tấn công thiết kế thường gặp:

~~~text
Ứng dụng cho phép relative href = "chapter.xml"
  -> XML nhập có xml:base hoặc nguồn parse thay đổi base
  -> resolved URI không còn nằm trong vùng đã định
  -> XInclude processor truy cập file/host khác
~~~

Vì vậy:

1. **Kiểm URI cuối cùng sau resolve**, không chỉ raw `href`.
2. Không mặc định relative path là an toàn nếu base URI có thể thay.
3. Kiểm tra cơ chế percent-decoding, path normalization, dot segments và file URLs theo thư viện/OS.
4. Nếu cần file trong thư mục do server kiểm soát, dùng cơ chế lookup từ **resource ID** và kiểm ownership, không để user thay base path.
5. Đừng chỉ dùng string prefix `path.startsWith(root)` để kiểm thư mục; cần kiểm path components, symlink và khả năng thay đổi file sau kiểm tra.

Nếu ứng dụng **không hỗ trợ XInclude**, cả `href` và `xml:base` không nên tự kích hoạt đọc tài nguyên chỉ vì chúng xuất hiện trong tài liệu XML thông thường.

## 10. XInclude và XXE có giống nhau không?

Hai cơ chế có thể dẫn đến **đọc tài nguyên ngoài tài liệu**, nhưng dựa trên cú pháp và bộ xử lý khác nhau.

### XML External Entity (XXE)

Một XML parser hỗ trợ DTD/external entities có thể gặp khai báo:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE sample [
  <!ENTITY approvedNotice SYSTEM "file:///opt/demo/public-notice.txt">
]>
<sample>&approvedNotice;</sample>
~~~

Ở ví dụ minh họa, `&approvedNotice;` là **entity reference** trong ngữ pháp XML/DTD. Hành vi tải file phụ thuộc cấu hình parser, entity resolver, DTD processing và quyền filesystem; một parser bảo mật có thể từ chối hoặc không resolve external entity.

### XInclude

~~~xml
<?xml version="1.0"?>
<sample xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include
    href="file:///opt/demo/public-notice.txt"
    parse="text"/>
</sample>
~~~

Ví dụ XInclude **không cần `DOCTYPE` hoặc external entity declaration**. Việc đọc tài nguyên diễn ra nếu ứng dụng bật hoặc gọi XInclude processor và có resolver/quyền phù hợp.

| Khía cạnh | External entity / XXE | XInclude |
|---|---|---|
| Cú pháp kích hoạt | `DOCTYPE`, entity declarations và `&name;` | `xi:include` trong namespace XInclude |
| Bước xử lý | DTD/entity expansion của parser | XInclude processing, có thể là bước riêng |
| Cần DOCTYPE? | Thường có cho external entity definitions | **Không** |
| Có thể tham chiếu file/URL? | Tùy entity resolver/config | Tùy include resolver/config |
| Có thể dẫn tới đọc file/SSRF? | Có nếu cấu hình cho phép | Có nếu XInclude cho phép nguồn ngoài |
| Tắt external entities đã đủ? | Có thể chặn đường XXE tương ứng | **Không bảo đảm** chặn XInclude |
| Tắt XInclude đã đủ chặn XXE? | Không | Chặn đường include tương ứng |

Hai cơ chế có thể xuất hiện trong **cùng pipeline**. Một bản vá cho external entities không tự xử lý `xi:include`, và việc tắt XInclude cũng không thay thế cấu hình DTD/entity an toàn.

## 11. Đừng nhầm XInclude với các cơ chế tải tài nguyên XML khác

Hệ sinh thái XML có nhiều loại tham chiếu:

| Cơ chế | Ví dụ | Bước thực thi cần kiểm soát |
|---|---|---|
| XInclude | `<xi:include href="..."/>` | XInclude processor |
| External DTD/entity | `<!ENTITY ... SYSTEM "...">` | XML parser và entity resolver |
| XML Schema import/include | `xs:import`, `xs:include` | XSD/schema processor và resource resolver |
| XSLT import/include | `xsl:import`, `xsl:include` | XSLT stylesheet loader |
| XSLT `document()` | URI trong XSLT expression | XSLT runtime/document loader |
| XPath/XQuery doc functions | `doc("...")`, `collection(...)` | Query engine và URI resolver |
| Application fetch logic | Lấy `href` bằng HTTP/file API riêng | Business code/API client |

Chúng **không chia sẻ một cờ cấu hình universal**. Ví dụ trong JAXP, thuộc tính `ACCESS_EXTERNAL_DTD` hoặc `ACCESS_EXTERNAL_SCHEMA` liên quan đến DTD/schema access, nhưng không nên coi chúng là chính sách nguồn tài nguyên XInclude đầy đủ. Đối với XSLT, những thuộc tính và transformer settings có phạm vi khác.

Trong code review, phải xác định **thành phần nào thật sự đọc tài nguyên**. Chỉ nhìn một XML string rồi gắn nhãn chung “XXE” có thể bỏ sót sink như `tree.xinclude()` hoặc một custom include resolver.

## 12. Rủi ro 1: đọc file ngoài phạm vi nghiệp vụ

Giả sử một dịch vụ nhập XML để tạo báo cáo. Nó có quyền đọc một số tài liệu template nội bộ nhằm vận hành. Nếu người gửi được tạo XML có `xi:include`, bộ xử lý có thể được yêu cầu đọc một **file khác mà người gửi không có quyền xem**.

Ví dụ nghiên cứu chỉ sử dụng file fixture không nhạy cảm:

~~~xml
<report xmlns:xi="http://www.w3.org/2001/XInclude">
  <title>Kiểm thử include</title>
  <xi:include
    href="file:///opt/demo/fixture/notice.txt"
    parse="text"/>
</report>
~~~

Trong lab, `notice.txt` chỉ chứa:

~~~text
PUBLIC_FIXTURE_NOTICE
~~~

Nếu sau khi XInclude processing, ứng dụng trả XML mở rộng trong HTTP response, chuỗi fixture có thể xuất hiện ở response. Điều đó chứng minh **đường đọc file và đường xuất dữ liệu** tồn tại cho tài nguyên đã chọn. Không cần thử trên file cấu hình nhạy cảm hay server production để kiểm chứng lỗ hổng thiết kế.

### Tác động phụ thuộc quyền và đường phản hồi

- XInclude processor phải được kích hoạt.
- URI scheme/path phải được bộ nạp tài nguyên hỗ trợ.
- Process/service account phải có quyền đọc file.
- Ứng dụng phải dùng hoặc tiết lộ nội dung được ghép theo một đường quan sát được.
- Nếu cơ chế có sandbox/authorization chặn path từ đầu, việc gửi một `href` không đủ để khai thác.

**Thực thi process bằng quyền thấp** hạn chế tác động, nhưng không thay kiểm soát resource ID và quyền người dùng trong ứng dụng.

## 13. Rủi ro 2: SSRF và truy cập mạng qua include URI

Một `href` có thể trỏ tới URL nếu bộ xử lý và resource loader cho phép tải qua mạng:

~~~xml
<report xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include
    href="https://docs.example.com/approved/chapter.xml"
    parse="xml"/>
</report>
~~~

Đoạn trên minh họa chức năng hợp lệ nếu URL nằm trong danh mục đã duyệt. Nhưng một app cho phép user tự nhập **bất kỳ URL** nào có thể mở ra SSRF: backend thực hiện request với **quyền mạng của server**, có thể tiếp cận các dịch vụ mà browser/client không tới được.

Khi thiết kế network includes, cần kiểm:

1. **Scheme:** chỉ những giao thức cần thiết, thường là `https:` với hostname được duyệt.
2. **Host/port:** exact allowlist; không dùng so khớp suffix ngây thơ kiểu `endsWith("example.com")` mà bỏ qua ranh giới nhãn DNS.
3. **DNS/IP:** kiểm tra đích thực tế, chặn loopback/link-local/private/internal ranges ngoài hợp đồng và bảo vệ DNS rebinding.
4. **Redirect:** chính sách redirect phải được kiểm ở **mỗi chặng**, không chỉ URL đầu.
5. **Proxy và credentials:** không chuyển cookie, tokens hoặc headers nội bộ tới nguồn không được duyệt.
6. **Timeout, size, content type, redirect count:** tránh tải vô hạn, tốn RAM/CPU hoặc các phản hồi không phải XML được parse.
7. **Egress policy:** dùng network isolation/firewall để chặn đường truy cập ngoài danh sách.
8. **Request logging:** ghi tài nguyên logic, kết quả policy và correlation ID, không log secret/response content nhạy cảm.

Đặc biệt, **chỉ kiểm host trong string `href` mà để thư viện tự xử lý mọi redirect/DNS** có thể làm quy tắc ứng dụng không được thực thi tại địa chỉ thực.

### File URI và HTTP URL là hai nhóm chính sách khác nhau

`file:` hoặc relative filesystem path phải được xử lý bằng file-resource policy. `http:`/`https:` thuộc network-resource policy. Không đưa tất cả URI schemes vào một **generic URL opener** rồi kỳ vọng một phép kiểm hostname bảo vệ được cả đường filesystem.

Nếu ứng dụng không cần network includes, cách đơn giản hơn là **không cho bộ xử lý có khả năng gọi network fetch trong pipeline**; không cần tạo một policy SSRF phức tạp cho chức năng không tồn tại.

## 14. Rủi ro 3: thay đổi cấu trúc, nội dung và quyết định nghiệp vụ

XInclude không chỉ là đọc thêm bytes. Khi `parse="xml"`, nội dung được chèn có thể trở thành **các node mà ứng dụng coi là một phần tài liệu chính**.

Ví dụ một workflow kiểm tra:

~~~xml
<request>
  <userId>user-42</userId>
  <status>pending</status>
</request>
~~~

Nếu ứng dụng cho phép một include thêm những node như `status`, `role`, `approval` hoặc `filePath` trước khi business logic đọc, parser hoặc mapper có thể nhận dữ liệu khác với dữ liệu người gửi ban đầu.

### Không kiểm một tài liệu rồi xử lý tài liệu khác

Một mẫu lỗi:

~~~text
Validate/schema-check XML gốc
  -> XInclude expansion
  -> Business logic đọc XML sau khi ghép
~~~

Tài liệu sau expansion có thể chứa **các nodes mà validation ban đầu không nhìn thấy**. Nếu chức năng thật sự cần XInclude, cần xác định rõ:

- Schema/structural validation **sau khi đã ghép** trên tài liệu cuối cùng.
- Authorization đối với **mọi tài nguyên** được dùng, không chỉ tài liệu gốc.
- Chính sách nguồn gốc/provenance của nội dung được chèn.
- Thứ tự xác minh chữ ký số, canonicalization, validation và processing; việc ghép có thể làm thay đổi phạm vi dữ liệu được ký/xác minh.
- Quy tắc xử lý duplicates và thứ tự node để tránh ưu tiên một trường không đáng tin.

Không coi một bản XML được parse thành công hoặc một chữ ký trên phần khác của tài liệu như giấy phép nạp mọi resource.

## 15. Rủi ro 4: số lượng include, nesting và chi phí tài nguyên

Một tài liệu có thể tham chiếu một tài liệu khác, tài liệu đó lại chứa include, hoặc cùng một tài nguyên được tham chiếu nhiều lần.

~~~text
main.xml
  -> a.xml
      -> b.xml
          -> c.xml
  -> a.xml (lần thứ hai)
  -> a.xml (lần thứ ba)
~~~

Nếu không có giới hạn:

- Dung lượng dữ liệu ghép có thể tăng nhanh hơn kích thước XML ban đầu.
- Nhiều file/network requests có thể gây cạn descriptors, sockets hoặc time budget.
- Một chuỗi include lồng có thể vượt giới hạn stack/depth hoặc làm tăng kích thước DOM.
- Cycle có thể gây lỗi hoặc DoS nếu implementation không phát hiện và xử lý đúng.
- `parse="text"` có thể đưa vào một file rất lớn ngay cả khi XML ban đầu chỉ vài byte.
- Các bộ parser phụ có thể gặp thêm vấn đề với DTD/entity expansion nếu bị cấu hình không an toàn.

### Đặt budget rõ ràng

| Tài nguyên | Chính sách minh họa |
|---|---|
| Số lượng include | Giới hạn tổng số tham chiếu trên toàn graph |
| Độ sâu | Giới hạn nesting theo nghiệp vụ; có thể chỉ cho phép 1 cấp |
| Dung lượng mỗi resource | Giới hạn bytes trước khi parse |
| Tổng bytes đã đọc | Budget cộng dồn kể cả tải lặp |
| Tổng số nodes | Budget cho DOM/XML tree sau ghép |
| Thời gian | Deadline toàn tác vụ và timeout trên từng bước I/O |
| Network redirects | Từ chối hoặc giới hạn số chặng, kiểm lại từng đích |
| Concurrent jobs | Quota theo user/tenant và service |

Các con số cụ thể phụ thuộc sản phẩm. Một bộ xử lý có giới hạn đệ quy mặc định vẫn cần đánh giá **chi phí nội dung** và số resource được tải, không chỉ recursion depth.

## 16. Tắt external entities chưa đủ: tách hai tập cấu hình

Nhiều hướng dẫn XXE tập trung vào:

~~~text
disallow DOCTYPE
disable external general entities
disable external parameter entities
disable external DTD loading
set secure processing features
~~~

Đó là những lớp bảo vệ quan trọng cho **XML entity/DTD processing**, nhưng **XInclude là một feature khác**.

Ví dụ logic sai:

~~~text
Ứng dụng tắt external entities
  -> cho rằng mọi cơ chế đọc tài nguyên XML đã bị chặn
  -> tiếp tục gọi XInclude expansion trên XML từ client
~~~

Phải kiểm soát **cả hai đường**:

1. **XML parser configuration:** DTD, external entities, external resource access, size limits.
2. **XInclude processing policy:** có bật không, ai được chọn `href`, resource loader nào, kiểm quyền/allowlist/budget ra sao.

`FEATURE_SECURE_PROCESSING` trong Java hoặc `no_network=True` trong Python có phạm vi nhất định, không phải một cờ “chặn mọi dạng tài nguyên ngoài” ở mọi thư viện. Đặc biệt, **file access** và **network access** có thể dùng các cơ chế khác nhau.

## 17. Python lxml: XInclude không tự chạy chỉ vì parse XML

Với `lxml.etree`, có thể parse XML mà **không gọi XInclude expansion**. Ví dụ:

~~~python
from lxml import etree

xml_data = b'''<?xml version="1.0"?>
<manual xmlns:xi="http://www.w3.org/2001/XInclude">
  <title>Demo</title>
  <xi:include href="chapter.xml" parse="xml"/>
</manual>'''

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
)

root = etree.fromstring(xml_data, parser=parser)

# Vẫn là element mang namespace XInclude, chưa có bước expansion.
includes = root.findall(
    ".//{http://www.w3.org/2001/XInclude}include"
)
assert len(includes) == 1
~~~

Ở ví dụ này, `etree.fromstring` không mặc định tải `chapter.xml` vì xuất hiện `xi:include`. Phần tử include vẫn nằm trong cây XML cho tới khi một thành phần khác xử lý nó.

### API có thể kích hoạt bước include

~~~python
# CHỈ minh họa API, không chạy trên tài liệu từ user.
# tree = etree.ElementTree(root)
# tree.xinclude()
~~~

`ElementTree.xinclude()` là bước riêng có thể đọc và ghép các resources được tham chiếu, với quyền truy cập phụ thuộc libxml2/lxml, loader và môi trường. Không gọi nó trên XML chưa tin cậy mà không có một policy XInclude thật sự được thực thi.

### Về các cờ parser trong ví dụ

- `resolve_entities=False` hạn chế entity substitution, **không** trực tiếp là chính sách `href` của XInclude.
- `load_dtd=False` tránh tải DTD do cấu hình này, **không** ngăn API xinclude nếu sau đó được gọi.
- `no_network=True` hạn chế một số network accesses của parser/libxml2 trong ngữ cảnh được cấu hình; **không đồng nghĩa cấm local files** và không nên suy ra mọi custom resolver/XInclude loader đều tuân một chính sách giống nhau.
- `huge_tree=False` không yêu cầu nới giới hạn an toàn của libxml2; nó không thay budget I/O/độ sâu của một XInclude workflow phức tạp.

**Cách chắc chắn nhất khi tính năng không cần XInclude là không gọi bước expansion và từ chối các include directives nếu schema không cho phép.**

## 18. Python lxml: từ chối xi:include theo expanded name

Một dịch vụ chỉ nhận XML báo cáo tự chứa, không cần include. Có thể parse an toàn rồi từ chối phần tử `xi:include` trong cây:

~~~python
from lxml import etree

XI_NS = "http://www.w3.org/2001/XInclude"
XI_INCLUDE = f"{{{XI_NS}}}include"


def parse_self_contained_report(xml_bytes: bytes):
    if type(xml_bytes) is not bytes:
        raise TypeError("XML input must be bytes")
    if not xml_bytes or len(xml_bytes) > 256 * 1024:
        raise ValueError("XML payload size outside policy")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
    )

    root = etree.fromstring(xml_bytes, parser=parser)

    if any(element.tag == XI_INCLUDE for element in root.iter()):
        raise ValueError("XInclude is not supported")

    # Phải bổ sung XML Schema/structural validation và quyền nghiệp vụ.
    return root
~~~

Điểm mạnh của kiểm tra này:

1. Nhận diện **namespace URI + local name**, không phụ thuộc prefix `xi`.
2. Không cần regex scan raw XML với các biến thể namespace/whitespace/encoding.
3. Không có lời gọi `xinclude()` ở bất kỳ nhánh nào.
4. Giới hạn kích thước đầu vào trước khi parse.
5. Cấu hình entity/DTD và network được xem là **một lớp riêng**.

Giới hạn: hàm này chỉ phát hiện các `xi:include` elements hiện diện **ở cây vừa parse**. Nếu một thành phần khác sau đó nạp additional XML files rồi chạy XInclude, thành phần ấy cần policy riêng. Nếu schema cấm DTD, application có thể bổ sung từ chối `DOCTYPE` theo parser/API được hỗ trợ; `load_dtd=False` không có nghĩa mọi khai báo DOCTYPE đều bị cấm.

## 19. Python chuẩn: ElementTree và ElementInclude là hai công đoạn

Python standard library cung cấp `xml.etree.ElementTree` để parse XML và module `xml.etree.ElementInclude` cho một tập con tính năng XInclude.

~~~python
from xml.etree import ElementTree as ET

raw = b'''<document xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include href="parts/public.xml" parse="xml"/>
</document>'''

root = ET.fromstring(raw)
assert root[0].tag == (
    "{http://www.w3.org/2001/XInclude}include"
)

# Không gọi ElementInclude.include(...).
# Trong luồng này chưa tải "parts/public.xml".
~~~

Nếu ứng dụng sau đó gọi:

~~~python
from xml.etree import ElementInclude

# Chỉ dành cho tài liệu/trường hợp đã được policy duyệt:
# ElementInclude.include(root)
~~~

thì module XInclude sẽ xử lý references. **Default loader của ElementInclude có thể đọc file cục bộ** theo đường dẫn được đưa vào, tùy phiên bản/vùng xử lý; không dùng mặc định cho `href` từ XML người dùng cung cấp mà thiếu giới hạn tài nguyên.

`ElementInclude.include()` có các tham số như `loader`, `base_url`, `max_depth` trên những Python versions hiện đại. Một số khả năng XInclude nâng cao không được hỗ trợ đầy đủ như một implementation chuyên dụng; cần xác nhận những tính năng như fallback và xpointer theo thư viện đang dùng.

### Trường hợp thật sự cần ghép: injected loader chỉ chấp nhận resource IDs

Giả sử tất cả thành phần có thể include đều được **đóng gói trong ứng dụng**. Thay vì đọc file theo bất kỳ `href` nào, cung cấp loader có allowlist chính xác:

~~~python
from xml.etree import ElementTree as ET
from xml.etree import ElementInclude

# Bản demo: dữ liệu tĩnh, không lấy từ người gửi XML.
APPROVED_RESOURCES = {
    "parts/header.xml": (
        "xml",
        b"<header><title>Template được duyệt</title></header>",
    ),
    "parts/notice.txt": (
        "text",
        "Thông báo công khai",
    ),
}


def allowlisted_loader(href, parse, encoding=None):
    if type(href) is not str or href not in APPROVED_RESOURCES:
        raise ValueError("XInclude resource is not allowed")

    expected_parse, content = APPROVED_RESOURCES[href]
    if parse != expected_parse:
        raise ValueError("XInclude parse mode is not allowed")

    if parse == "xml":
        # Parse XML đã được ứng dụng đóng gói và phê duyệt.
        return ET.fromstring(content)

    # Với text, loader trả về chuỗi text, không đọc filesystem.
    if encoding not in (None, "utf-8", "UTF-8"):
        raise ValueError("Unsupported encoding")
    return content


TRUSTED_TEMPLATE = b'''<manual
    xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include href="parts/header.xml" parse="xml"/>
  <message>
    <xi:include href="parts/notice.txt" parse="text"/>
  </message>
</manual>'''

root = ET.fromstring(TRUSTED_TEMPLATE)
ElementInclude.include(
    root,
    loader=allowlisted_loader,
    max_depth=2,
)
~~~

Trong ví dụ:

1. XML đầu vào là **template do ứng dụng sở hữu**, không phải XML tùy ý từ Internet.
2. `href` phải trùng đúng key trong registry; `file:`, `http:`, `..` hoặc một URI biến đổi không được loader chấp nhận.
3. `parse` phải trùng mode mà từng entry cho phép.
4. Loader không gọi `open()`, HTTP client hoặc generic URL opener trên đường dẫn người dùng chọn.
5. `max_depth` giới hạn recursion theo khả năng API; vẫn cần giới hạn **tổng số include và số bytes**, đặc biệt nếu mở rộng để xử lý template lớn.
6. Nội dung thực tế được ghép có thể phải qua XML Schema/structural validation theo ứng dụng.

Nếu người dùng được quyền chọn một **fragment trong số các fragments do server quản lý**, nên để họ gửi logical fragment ID như `"public-notice"` rồi backend **tạo template include** hoặc hợp nhất DOM từ registry, thay vì cho họ gửi cả `xi:include` trực tiếp.

## 20. Vì sao kiểm path bằng tiền tố chuỗi dễ sai?

Một cách kiểm tra thường gặp:

~~~python
# SAI về bảo mật: không dùng prefix của raw string để cấp quyền.
if raw_href.startswith("/srv/app/approved"):
    return open(raw_href, "rb").read()
~~~

Vấn đề có thể gồm:

- `/srv/app/approved-other` cũng có prefix trùng nhưng không nằm trong thư mục `approved`.
- `..` và cách chuẩn hóa paths có thể dẫn ra ngoài.
- URI `file:` khác với raw filesystem path; percent encoding hoặc base URI có thể thay đổi đích.
- Symlink trong thư mục được duyệt có thể trỏ tới nơi khác.
- File/thư mục có thể bị thay giữa lúc kiểm tra và lúc mở (**TOCTOU**).
- Trên Windows còn có drive letters, UNC paths, alternate separators và case semantics khác Unix.

### Nếu bắt buộc xử lý local paths

Hướng triển khai phải:

1. Xác định một **thư mục gốc do server sở hữu**, quyền ghi hạn chế.
2. Chỉ nhận **relative path** theo schema hẹp hoặc, tốt hơn, **file ID**.
3. Chuẩn hóa và resolve bằng APIs path của hệ điều hành, kiểm tra ranh giới theo **path components**, không theo prefix raw text.
4. Kiểm quyền người gọi đối với tài nguyên đã resolve.
5. Giải quyết symlinks/file swaps bằng cơ chế có ràng buộc ở thời điểm mở file, hoặc dùng **filesystem sandbox** để process không thể đọc ngoài root.
6. Giới hạn file type, size, depth, count và quyền của account thực thi.

`Path.resolve()` hoặc `realpath()` có ích nhưng không tự loại bỏ race condition nếu người dùng còn có thể sửa các directories/links. Chính sách file access cần cùng với quyền OS và lifecycle của file.

### Tránh cho phép `file:` trong public XML API

Nếu một API chỉ cần ghép đoạn nội dung do chính ứng dụng sở hữu, không có lý do để công khai **file URI scheme** cho người gọi. Một mapping `fragmentId → server-managed resource` dễ kiểm soát hơn một bộ lọc tổng quát cho `file://`.

## 21. Java JAXP DOM: tắt XInclude nếu không cần

Trong Java, `DocumentBuilderFactory` có API `setXIncludeAware(boolean)`. Đối với ứng dụng nhận XML chưa tin cậy và **không cần include**, hãy chủ động cấu hình `false`.

~~~java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class SecureXmlReports {
    private static final String XI_NS =
        "http://www.w3.org/2001/XInclude";

    public static Document parseSelfContained(byte[] xml)
            throws ParserConfigurationException, IOException, SAXException {

        if (xml == null || xml.length == 0 ||
                xml.length > 256 * 1024) {
            throw new IllegalArgumentException("Invalid XML size");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);

        // XInclude policy: không xử lý includes từ input.
        factory.setXIncludeAware(false);

        // Chính sách riêng cho external entities / DTD.
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );
        factory.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException("External entity is not allowed");
        });

        Document document =
            builder.parse(new ByteArrayInputStream(xml));

        // Schema của báo cáo không hỗ trợ directives XInclude.
        if (document.getElementsByTagNameNS(
                XI_NS, "include").getLength() > 0) {
            throw new IllegalArgumentException(
                "XInclude is not supported"
            );
        }

        // Bổ sung schema validation/authorization trước khi sử dụng.
        return document;
    }
}
~~~

**Cấu hình phải fail closed.** Các feature URIs kiểu Apache/Xerces và một số attributes có thể không được provider XML parser trên JVM hỗ trợ; `setFeature`, `setAttribute` hoặc `setXIncludeAware` có thể ném exception. Đừng im lặng bắt exception rồi tiếp tục parse với factory chưa được bảo vệ. Với provider thực tế, phải kiểm thử đúng từng cờ và chính sách runtime.

### Những chi tiết quan trọng của Java

- `setNamespaceAware(true)` giúp nhận diện expanded names theo namespace URI, không phụ thuộc prefix `xi`.
- `setXIncludeAware(false)` kiểm soát **bước XInclude**, khác với cờ external entities.
- `disallow-doctype-decl` nhằm từ chối DOCTYPE ở các parser hỗ trợ feature; nếu không hỗ trợ, cần provider hoặc cách parse bảo mật khác, không giả định an toàn.
- `FEATURE_SECURE_PROCESSING` giúp áp đặt một số giới hạn theo provider, nhưng **không phải thay thế toàn bộ các hạn mức về tài nguyên và xử lý include**.
- `ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` giới hạn những loại external access tương ứng; chúng không biến một XInclude processor tùy ý thành an toàn.
- `setEntityResolver` là lớp chặn bổ sung cho DTD/entity lookup, không phải callback bảo đảm chặn mọi XInclude loader.
- Sau parse, `getElementsByTagNameNS` kiểm tra **cây XML**, khác với regex tìm literal `<xi:include`.

Nếu một library khác xử lý XInclude **sau** khi DOM được tạo hoặc tái parse nội dung, việc cấu hình `DocumentBuilderFactory` ở đây không tự áp dụng cho library đó. Phải theo dõi toàn bộ luồng.

## 22. Java SAX, StAX, validation và transformer: không giả định dùng chung cờ

Một hệ thống Java có thể có nhiều XML APIs:

~~~text
DocumentBuilderFactory / DOM
SAXParserFactory / SAX reader
XMLInputFactory / StAX
SchemaFactory / Validator
TransformerFactory / XSLT
DocumentBuilder from dependency
~~~

Mỗi API có **các cờ, resolver và đường tải tài nguyên riêng**. Ví dụ:

- `SAXParserFactory` có `setXIncludeAware` theo API của nó, nhưng hỗ trợ thực tế tùy parser provider.
- `XMLInputFactory` có các properties như external entities/DTD support, nhưng **không được suy ra** một flag XInclude giống hệt DOM.
- `SchemaFactory` hoặc `Validator` có thể xử lý `xs:include` và `xs:import`; đó không phải `xi:include`.
- `TransformerFactory` có các ranh giới XSLT stylesheet/import/`document()`, không tự được bảo vệ chỉ nhờ cấu hình một DOM builder khác.
- Một dependency có thể tự khởi tạo XML parser và bật include processing mà ứng dụng không trực tiếp nhìn thấy.

Khi review, xác định **instance/factory thực sự xử lý dữ liệu từ request**, cùng provider/version và runtime configuration. Không dựa vào “đã set secure flags ở một chỗ” để đảm bảo mọi parser trên toàn ứng dụng đều an toàn.

## 23. Node.js và các XML libraries: kiểm theo hành vi thực

Trong Node.js, các XML parsers phổ biến có cơ chế và API khác nhau. Một số thư viện chuyển XML thành JavaScript object; một số xây DOM; một số có plugin/feature riêng để include hoặc resolve resources.

Không có quy tắc chung rằng:

~~~text
parse XML in Node.js = tự động thực hiện XInclude
~~~

Cũng không có bảo đảm rằng:

~~~text
parse XML in Node.js = hoàn toàn không thể nạp tài nguyên ở bước sau
~~~

Để xác minh chính xác:

1. Xác định package/version và API parser đang được dùng.
2. Tìm xem **có lời gọi explicit inclusion, resolver hoặc post-processing** hay không.
3. Kiểm tra xem namespace `http://www.w3.org/2001/XInclude` có được đối xử như directives hay như data nodes.
4. Đánh giá các dependencies nạp file/URL và quyền của process.
5. Dùng fixture `xi:include` trỏ tới **tài nguyên test do bạn sở hữu**, xác nhận có hoặc không có request/file read.
6. Kiểm external entities/DTD, XML schema và XSLT **riêng**, không trộn với XInclude.

Không nêu tên một package rồi mặc định rằng mọi cấu hình/version đều có cùng khả năng XInclude. Điều cần bảo vệ là **đường thực thi trong code**.

## 24. Đừng tin một cờ no_network là resource allowlist

Trong một XML parsing pipeline, `no_network` có thể ngăn những request mạng qua parser mặc định nhưng vẫn còn:

- `file:` URLs hoặc file paths cục bộ.
- Custom resolvers có mã riêng dùng filesystem/HTTP client.
- Một bước XInclude xử lý sau parse với loader khác.
- Resource được nạp từ cache/storage nội bộ nhưng nằm ngoài quyền của user.
- Một XSLT transformer/validator dùng cấu hình riêng.

Do đó hãy phân biệt **chặn network**, **chặn file**, **chặn mọi external references** và **chỉ cho phép tài nguyên được chỉ định**.

| Mục tiêu | Hướng kiểm soát |
|---|---|
| Không dùng XInclude | Không gọi expansion; `setXIncludeAware(false)`; từ chối `xi:include` theo schema |
| Không tải từ network | Không cấp network resolver; network sandbox; cờ parser liên quan |
| Không đọc file tùy ý | Không dùng raw paths; file ID/allowlist; quyền OS |
| Chỉ ghép nội dung được duyệt | Registry nội bộ + custom loader bị ràng buộc |
| Hạn chế XInclude recursion | Max depth + max total includes + bytes + deadline |
| Ngăn DTD/entity XXE | Cấu hình parser DTD/entity **độc lập** |

**Quan trọng:** một file ngoài quyền nghiệp vụ vẫn có thể được đọc dưới dạng `parse="text"` ngay cả khi network bị chặn hoàn toàn, nếu file loader không được giới hạn.

## 25. Kiến trúc khuyến nghị khi không cần XInclude

Nhiều hệ thống chỉ cần nhận một **XML document tự chứa**. Khi đó, đừng đưa XInclude vào pipeline vì sự hiện diện của một phần tử `xi:include` trong request.

### Luồng an toàn

~~~text
HTTP/XML upload
  -> authn + giới hạn body size/content type
  -> XML parser với DTD/entities an toàn, không XInclude
  -> từ chối xi:include theo namespace nếu schema cấm
  -> kiểm schema/structural constraints
  -> kiểm tenant/resource authorization
  -> xử lý dữ liệu thuần
  -> output theo ngữ cảnh (XML/HTML/JSON/SQL...)
~~~

Ưu điểm:

- Không có `href` nào từ XML được quyền trực tiếp kích hoạt file/network access.
- Không cần hỗ trợ các schemes, redirect, xpointer, xml:base hay recursive includes.
- Schema XML đơn giản hơn: mọi node dùng trong business logic đều có mặt tại lúc parse/validation.
- Có thể audit rõ hơn: không có file hoặc network I/O do XInclude trong XML processing path.
- Giảm tác động của thay đổi thư viện nếu sau này parser thêm khả năng xử lý XML nâng cao theo cấu hình.

### Nên làm gì khi thấy xi:include?

Có hai chiến lược nhất quán:

1. **Reject:** trả lỗi schema như `XInclude not supported`; dễ phát hiện XML không đúng hợp đồng và phù hợp API nhận tài liệu tự chứa.
2. **Treat as ordinary data:** chỉ khi nghiệp vụ thực sự muốn lưu XML tổng quát, không bao giờ mở rộng XInclude trong bất kỳ downstream path nào. Cần bảo đảm component khác không âm thầm xử lý directive.

Với import pipeline xử lý tài liệu để làm báo cáo, **reject theo expanded namespace name** thường rõ ràng và có thể kiểm chứng tốt hơn.

## 26. Khi bắt buộc XInclude: tài liệu tin cậy và catalog tài nguyên

Nếu sản phẩm quản lý tài liệu nhiều chương, template có include là một tính năng hợp lệ. Nhưng tài liệu đầu vào và nguồn tài nguyên nên được **server kiểm soát**.

Thiết kế đề xuất:

~~~mermaid
flowchart TD
    A["Client gửi documentId + fragmentIds"] --> B["Validate schema và danh mục IDs"]
    B --> C["Kiểm quyền từng ID theo user/tenant"]
    C --> D["Server tạo document/template từ cấu trúc duyệt trước"]
    D --> E["Registry: fragmentId → resource đã phê duyệt"]
    E --> F["Resource loader chỉ nhận entries trong registry"]
    F --> G["Ghép XML với budgets về depth/bytes/count"]
    G --> H["Validate cây XML cuối cùng"]
    H --> I["Business logic / export"]
~~~

Ví dụ request:

~~~json
{
  "documentId": "manual-2026",
  "fragmentIds": [
    "public-introduction",
    "public-faq"
  ]
}
~~~

**Không** thiết kế request:

~~~json
{
  "xml": "<document>...</document>",
  "includeUrls": ["file:///any/path", "https://any-host.invalid/..."],
  "xpointer": "..."
}
~~~

trừ khi ứng dụng thực sự cần một tài liệu đánh dấu do người dùng điều khiển và đã thiết kế parser/resource sandbox đủ mạnh. Thông thường, logical IDs vừa đáp ứng yêu cầu ghép nội dung vừa giảm đáng kể attack surface.

### Quyền truy cập từng resource

Backend không chỉ xác nhận `fragmentIds` “trông hợp lệ”. Nó phải xác minh:

- ID tồn tại trong registry/tables được phép.
- Người dùng có quyền đọc hoặc chèn fragment.
- Fragment thuộc tenant/organization tương ứng.
- Fragment đang ở trạng thái được phép xuất bản.
- Fragment type và parse mode phù hợp chỗ sẽ được chèn.
- Quyền có được kiểm lại tại **thời điểm job chạy**, nhất là với scheduled exports.

Một fragment được quản trị viên tạo có thể được phép trong báo cáo nội bộ nhưng không được đưa vào tài liệu công khai. **Allowlist toàn cục không thay authorization từng user/resource.**

## 27. Thiết kế resource resolver theo nguyên tắc deny by default

Một resolver an toàn có thể hoạt động như một API **lookup logic**, không phải một generic URL fetcher:

~~~text
Input: fragment ID ("public-introduction")

Policy:
  authenticated principal được quyền include fragment?
  fragment ID có trong approved registry?
  resource version và tenant có hợp lệ?
  parse mode có được phép?

Output:
  approved bytes/parsed nodes

Không bao giờ:
  open(rawHref)
  urlopen(rawHref)
  fetch(rawHref)
  classpath:*, file:*, http:* theo request tùy ý
~~~

Nếu thư viện XInclude yêu cầu một `href` string, server có thể cấp một **synthetic URI/alias** chỉ dùng trong catalog:

~~~text
catalog://approved/public-introduction
catalog://approved/public-faq
~~~

Đây là **URI scheme minh họa nội bộ**, không phải một scheme chuẩn được mọi XInclude processor hỗ trợ. Muốn dùng nó, phải cung cấp một resolver **thật sự intercept** các references và từ chối mọi trường hợp không trùng catalog; không trông cậy library tự hiểu `catalog://`.

### Tránh default fallback gây mở lại I/O

Một custom resolver có thể có logic:

~~~text
if known(resource):
    return approved_data
else:
    return default_resolver(resource)
~~~

Nhánh `default_resolver` có thể vô hiệu hóa allowlist nếu nó đọc file/URL tùy ý. Với nguồn chưa tin cậy, **unknown resource phải fail closed**, không giao lại cho generic loader.

### Không chỉ kiểm trước rồi gọi loader khác

Ngay cả khi trước đó đã chạy `validateHref(href)`, bước mở file thật có thể được một thư viện khác xử lý với base URI, redirect, encoding hoặc symlink semantics khác. Thiết kế mạnh hơn là **resolver được cấp quyền trực tiếp thực hiện việc nạp**, thay vì chỉ cấp một boolean rồi để generic loader tự resolve.

## 28. Network includes cần một lớp SSRF policy đầy đủ

Nếu tổ chức thật sự có kho tài liệu XML ở nhiều hệ thống qua HTTPS, nên xem network include như một loại **server-side fetch** có quyền hạn riêng.

### Quy trình khuyến nghị

1. API chỉ nhận **document/resource ID**, không nhận URL trực tiếp.
2. Backend ánh xạ ID sang một origin được quản trị duyệt.
3. Các URL phải thuộc exact scheme/hostname/port policy.
4. DNS resolution và IP network ranges phải theo egress policy; tránh kết nối tới internal/loopback/link-local nếu không thuộc chức năng.
5. Không tự động gửi user cookies, service tokens hoặc authorization headers tới host ngoài danh sách.
6. Chặn hoặc kiểm từng redirect, không chỉ redirect đầu.
7. Giới hạn timeouts, response bytes, content type, encoding và số lần tải.
8. Xác minh TLS và hostname theo thư viện HTTP được hỗ trợ, không vô hiệu hóa certificate validation.
9. Cô lập process/network policy khi có thể; chỉ cho egress tới những tài nguyên thực sự cần.
10. Ghi audit theo resource ID, requester, kết quả quyết định policy; không log dữ liệu nhạy cảm.

Một URL có hostname `docs.example.com` không tự an toàn nếu DNS resolution đưa tới địa chỉ ngoài chính sách hoặc backend có cấu hình proxy đặc biệt. Không tự viết một SSRF filter chỉ dùng `hostname.endsWith(...)`.

Nếu không thể kiểm soát DNS/redirect và egress ở tầng loader đang dùng, cân nhắc **không bật XInclude qua network**. Thay bằng bước import tài nguyên đáng tin do backend chủ động xử lý trước.

## 29. Filesystem includes cần sandbox và quyền theo path

Một bộ xử lý XML có thể chạy với account được quyền đọc nhiều file trên server. Không nên cho người gửi XML tận dụng account này làm “file reader service”.

### Thiết kế local file includes

| Thành phần | Biện pháp |
|---|---|
| Resource ID | Khóa nghiệp vụ, không phải raw absolute path |
| File mapping | Chỉ ánh xạ tới file do server quản lý |
| Directory ownership | Ngăn user khác thay file hoặc symlink |
| Filesystem sandbox | Process không có quyền đọc ngoài vùng phục vụ |
| File types | XML/text theo catalog; không nhận arbitrary file mode |
| Size/time budget | Giới hạn đọc từng file và toàn tác vụ |
| Lifecycle | Không dùng file sau khi quyền/owner đã thay đổi mà chưa kiểm |
| Output | Không trả nguyên tài liệu có field nhạy cảm ngoài quyền |

Một **allowlist file name** là cần thiết, nhưng nếu directory có thể bị kẻ khác ghi đè hoặc thay symlink, các file được gọi bằng tên đã duyệt vẫn có thể dẫn tới dữ liệu khác. Cần kết hợp **quyền filesystem và cách mở file** với policy của ứng dụng.

### Quy tắc đối với parse="text"

Vì text mode có thể đọc cả nội dung không phải XML, không nên cho nó quyền mở mọi file. Với một tài liệu theo schema, hãy để từng fragment ID gắn sẵn `parse` mode trong registry, ví dụ `public-notice → text` và `chapter-one → xml`. Client không được tự đổi `parse` để vượt chính sách.

## 30. Validation sau expansion và ranh giới chữ ký số

Nếu một tài liệu cần chữ ký số hoặc được dùng làm đầu vào cho quyết định quan trọng, XInclude là một bước **biến đổi cấu trúc tài liệu**. Việc validate trước hay sau biến đổi phải được thiết kế rõ.

### Một mô hình sai

~~~text
Ứng dụng nhận XML
   -> Kiểm schema và signature trên tài liệu gốc
   -> Mở rộng XInclude từ URI do input quyết định
   -> Dùng tài liệu sau expansion để tính tiền/cấp quyền/xuất dữ liệu
~~~

Ở đây nội dung thực tế được xử lý có thể khác phạm vi được xác minh. Việc chữ ký có áp dụng cho tài liệu đã expand không phụ thuộc **đúng canonicalization, reference transforms và quy tắc chữ ký** của hệ thống. Không có quy tắc “XInclude luôn làm chữ ký sai” hay “chữ ký luôn bao phủ includes” cho mọi workflow.

### Nguyên tắc

- Xác định **đối tượng và bytes/nodes được ký**.
- Quy định rõ expansion xảy ra ở đâu so với canonicalization/validation.
- Không cho resource references sau verification biến đổi dữ liệu được dùng cho quyết định mà không được chính sách cho phép.
- Schema validation áp dụng cho **cây XML cuối cùng** nếu business logic dùng cây cuối.
- Kiểm provenance và quyền của mỗi nguồn được ghép.
- Với XML Signature/Encryption hoặc tài liệu pháp lý, đánh giá theo threat model và bộ thư viện thực tế, không dựa vào trực giác về thứ tự parse.

## 31. Cẩn trọng với output của XML đã ghép

Giả sử ứng dụng cho phép include file đã được duyệt, rồi tạo HTML dashboard từ nội dung XML:

~~~text
XML + XInclude
   -> expanded XML tree
   -> lấy <title> và <notice>
   -> HTML/template/DOM
~~~

Một đoạn text được ghép vào XML không tự an toàn khi được sử dụng ở ngữ cảnh khác. Ví dụ:

- Đưa title vào `element.textContent`: giữ vai trò text ở DOM sink đó.
- Ghép title vào raw `innerHTML`: mở nguy cơ XSS/HTML injection.
- Ghép một field vào SQL string: mở SQL injection nếu không parameterize.
- Dùng field làm XPath expression source: mở XPath injection nếu không binding.
- Dùng field làm tên file hoặc URL mới: mở thêm ranh giới path/SSRF.
- Truyền nội dung XML đã ghép cho LLM/agent: không để văn bản tài liệu tự quyết định tool permissions.

**XInclude policy không thay các biện pháp phòng vệ ở ngữ cảnh tiếp theo.** Đúng nguồn file không đồng nghĩa output được render an toàn hoặc được phép tiết lộ.

## 32. Second-order XInclude: tài liệu đã lưu được mở rộng về sau

Một API có thể lưu XML tài liệu mà **chưa bật include**:

~~~xml
<manual xmlns:xi="http://www.w3.org/2001/XInclude">
  <title>Bản nháp</title>
  <xi:include href="parts/approved.xml" parse="xml"/>
</manual>
~~~

Lần lưu có thể hoàn toàn an toàn về SQL injection vì dữ liệu được lưu dưới dạng parameter. Sau đó một background worker tạo PDF/HTML, lấy XML từ database và **gọi XInclude processor**.

Nếu validation/allowlist lúc lưu đã không xét đến include, lỗi có thể xuất hiện **nhiều ngày sau** trong quá trình export.

### Quy tắc cho scheduled jobs

1. Coi dữ liệu được đọc từ database, cache, queue, object storage là **vẫn có thể đến từ nguồn không tin cậy**.
2. Parse lại theo cấu hình XML an toàn và schema hiện hành.
3. Nếu không cần XInclude, không mở rộng và từ chối `xi:include`.
4. Nếu cho phép, resolve qua registry/loader được duyệt, không nhận raw `href`.
5. Kiểm lại quyền **ở thời điểm job chạy**, vì chủ sở hữu, tenant hoặc trạng thái resource có thể thay đổi.
6. Không fallback sang generic URL/file loader khi fragment ID không còn hợp lệ.
7. Áp dụng size/depth/deadline budgets và audit.

Đây là **second-order external-resource inclusion**: dữ liệu lúc đầu chỉ được lưu, nhưng sau đó được diễn giải như chỉ dẫn nạp tài nguyên.

## 33. Theo dõi, logging và xử lý lỗi

Những sự kiện quan trọng cần quan sát:

- Có yêu cầu XInclude trên một API không hỗ trợ hay không.
- Resource ID nào được giải quyết, thuộc version/tenant nào.
- Bao nhiêu tài nguyên đã đọc, tổng bytes, depth và thời gian.
- Có DNS/HTTP/file access nào bị chặn bởi policy hay không.
- Có fallback được sử dụng và vì lý do nào.
- Có lỗi schema/DTD/entity hoặc XInclude resolution nào không.
- Có bất thường về số lần gọi include hoặc failed references không.

**Không log nguyên nội dung file nhạy cảm** hoặc XML chứa credentials chỉ để điều tra. Ghi correlation ID, logical resource ID và trạng thái quyết định policy, hạn chế log raw path/URI nếu chúng có token hoặc thông tin riêng.

### Error handling

Một API an toàn nên:

1. Từ chối include không được phép **trước khi mở file hoặc gửi request**.
2. Trả lỗi ứng dụng ổn định như `Unsupported XInclude` hoặc `Resource not allowed`.
3. Không trả stack trace, local absolute paths, DNS/private IP, file contents hoặc headers nội bộ cho người gửi.
4. Phân biệt lỗi dữ liệu/authorization với lỗi hệ thống; không tự fallback qua cơ chế I/O ít kiểm soát hơn để “cố hoàn thành”.
5. Nếu có retry, vẫn giữ các giới hạn và không mở rộng quyền với mỗi lần thử.

Lỗi `include not found` có thể vô tình trở thành **oracle** kiểm tra sự tồn tại của file nội bộ nếu API phân biệt thông báo/quãng thời gian theo trạng thái file. Cần thiết kế lỗi và telemetry phù hợp, không phơi chi tiết không cần thiết.

## 34. Ma trận kiểm thử XInclude và XXE

Kiểm thử nên xác nhận **điều gì thực sự được tải, ghép và xuất ra**, không chỉ mã HTTP hoặc việc XML parser nhận input.

| Tình huống | Input/điều kiện | Kỳ vọng với API không hỗ trợ XInclude |
|---|---|---|
| XML tự chứa | Tài liệu không có `xi:include` | Parse thành công nếu schema/quyền hợp lệ |
| Include XML | `xi:include href="part.xml" parse="xml"` | Từ chối; không đọc `part.xml` |
| Include text | `xi:include href="notice.txt" parse="text"` | Từ chối; không đọc file text |
| Prefix khác | `p:include` với namespace URI XInclude | Từ chối như `xi:include` |
| Prefix không thuộc XInclude | `x:include` trong namespace khác | Theo XML schema, không gọi XInclude |
| Không có namespace | `<include>` | Theo XML schema, không tự coi là XInclude |
| Relative href | `href="chapter.xml"` | Không resolve/read |
| File URI | `href="file:///opt/demo/fixture/notice.txt"` | Không đọc |
| Network URL | `href="https://docs.example.com/a.xml"` | Không gọi network |
| `xml:base` thay đổi | Base URI khác tài liệu chính | Không resolve/read |
| XPointer | `xpointer="element(/1/2)"` | Không đánh giá XPointer |
| Fallback | `xi:fallback` trong include | Không xử lý include/fallback như chức năng XInclude |
| Include lồng | A chứa include B | Không mở rộng |
| Include vòng | A → B → A | Không đụng vòng tham chiếu |
| DTD external entity | DOCTYPE tham chiếu entity ngoài | Parser từ chối/không resolve theo policy riêng |
| DTD nội bộ | DOCTYPE có internal entity | Theo schema; ví dụ Java chặn DOCTYPE |
| DTD bị tắt nhưng XInclude được bật | XML có XInclude, không DOCTYPE | Test phát hiện XInclude path nếu bị cấu hình sai |
| XML dung lượng lớn | Input vượt limit | Từ chối trước parse |
| XML sâu | Nesting vượt budget | Từ chối theo parser/application limits |
| Tài liệu có chữ ký | Include làm thay đổi cây | Không đổi phạm vi được xác minh ngoài hợp đồng |
| Tài liệu được lưu | Job đọc bản XML từ DB | Không tự bật expansion trong job |
| XML export sang HTML | Text chứa ký tự HTML | Output encoding/DOM text, không XSS |

### Khi ứng dụng có hỗ trợ XInclude có kiểm soát

| Tình huống | Kỳ vọng |
|---|---|
| Logical fragment ID hợp lệ, đúng tenant | Resolver trả đúng resource đã duyệt |
| ID lạ | Fail closed; không fallback generic loader |
| ID hợp lệ nhưng user thiếu quyền | Từ chối trước I/O |
| `href` kiểu `file:`, `http:`, `https:` ngoài registry | Từ chối theo exact allowlist |
| `parse` mode trái entry catalog | Từ chối |
| XPointer không được tính năng hỗ trợ | Từ chối |
| Resource bị đổi nội dung không đúng provenance | Không sử dụng |
| File symlink thay đích | Không đọc ngoài sandbox/root |
| Network redirect sang host ngoài | Chặn trước kết nối đích ngoài |
| DNS/IP ngoài chính sách | Chặn theo egress policy |
| Nested include quá sâu | Chặn trước khi vượt depth budget |
| Nhiều includes cùng file | Tính vào total count/byte budget |
| Resource quá lớn | Chặn bằng byte budget |
| Job đã lưu nhưng quyền bị thu hồi | Từ chối tại thời điểm job chạy |
| Output sau ghép sai schema | Không chuyển cho business logic |

**Bằng chứng kiểm thử nên có:** xác nhận resource loader **không được gọi** với unapproved URI, file/network fixture **không bị truy cập**, và tài liệu đầu ra **không chứa** dữ liệu không được cấp quyền.

## 35. Unit tests Python: cấm xi:include dù prefix khác

Ví dụ dùng `unittest`, giả định hàm `parse_self_contained_report` từ mục 18 nằm trong một module được import vào test:

~~~python
import unittest

# from app.xml_processing import parse_self_contained_report


class SelfContainedXmlTests(unittest.TestCase):
    def test_plain_xml_is_accepted(self):
        xml = b"<report><status>ok</status></report>"
        root = parse_self_contained_report(xml)
        self.assertEqual(root.findtext("status"), "ok")

    def test_xinclude_xml_is_rejected(self):
        xml = b'''<report
            xmlns:xi="http://www.w3.org/2001/XInclude">
            <xi:include href="part.xml" parse="xml"/>
        </report>'''

        with self.assertRaisesRegex(
            ValueError, "XInclude is not supported"
        ):
            parse_self_contained_report(xml)

    def test_xinclude_text_is_rejected(self):
        xml = b'''<report
            xmlns:xi="http://www.w3.org/2001/XInclude">
            <xi:include href="file:///opt/demo/fixture/notice.txt"
                        parse="text"/>
        </report>'''

        with self.assertRaises(ValueError):
            parse_self_contained_report(xml)

    def test_different_prefix_same_namespace_is_rejected(self):
        xml = b'''<report
            xmlns:load="http://www.w3.org/2001/XInclude">
            <load:include href="part.xml"/>
        </report>'''

        with self.assertRaisesRegex(
            ValueError, "XInclude is not supported"
        ):
            parse_self_contained_report(xml)

    def test_oversized_input_is_rejected(self):
        xml = b"<report>" + b"x" * (256 * 1024) + b"</report>"
        with self.assertRaises(ValueError):
            parse_self_contained_report(xml)

    def test_wrong_input_type_is_rejected(self):
        with self.assertRaises(TypeError):
            parse_self_contained_report(
                "<report/>"  # str thay vì bytes.
            )


if __name__ == "__main__":
    unittest.main()
~~~

### Điểm mạnh và giới hạn

Các test trên xác nhận **input XML mà API nhận** không được phép chứa XInclude nodes. Chúng chưa tự chứng minh rằng mọi thư viện trong toàn hệ thống không có một XInclude loader khác. Cần kiểm thử **toàn bộ pipeline** và những đường xử lý lại tài liệu từ database hoặc queue.

Một unit test có thể dùng mock/spy để assert **không có lời gọi `tree.xinclude()` hoặc generic resource loader** trên đường XML chưa tin cậy. Với Python, thay vì monkey-patch thư viện bất kỳ, nên tổ chức code để mọi XML import đi qua một hàm kiểm soát duy nhất và test hành vi của chính hàm đó.

## 36. Unit tests Python: custom loader fail closed

Đối với trường hợp dùng allowlisted loader từ mục 19, có thể kiểm tra **quyết định của loader**:

~~~python
import unittest
from xml.etree import ElementTree as ET
from xml.etree import ElementInclude

# from app.safe_includes import allowlisted_loader, TRUSTED_TEMPLATE


class ApprovedXIncludeTests(unittest.TestCase):
    def test_known_xml_fragment_is_returned(self):
        node = allowlisted_loader(
            "parts/header.xml",
            "xml",
        )
        self.assertEqual(node.tag, "header")
        self.assertEqual(node.findtext("title"),
                         "Template được duyệt")

    def test_known_text_fragment_is_returned(self):
        result = allowlisted_loader(
            "parts/notice.txt",
            "text",
            "utf-8",
        )
        self.assertEqual(result, "Thông báo công khai")

    def test_unknown_local_path_is_rejected(self):
        with self.assertRaises(ValueError):
            allowlisted_loader(
                "../other-folder/notice.txt", "text"
            )

    def test_file_scheme_is_not_accepted(self):
        with self.assertRaises(ValueError):
            allowlisted_loader(
                "file:///opt/demo/fixture/notice.txt", "text"
            )

    def test_network_scheme_is_not_accepted(self):
        with self.assertRaises(ValueError):
            allowlisted_loader(
                "https://docs.example.com/unknown.xml", "xml"
            )

    def test_wrong_parse_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            allowlisted_loader(
                "parts/header.xml", "text"
            )

    def test_trusted_template_can_include_approved_parts(self):
        root = ET.fromstring(TRUSTED_TEMPLATE)
        ElementInclude.include(
            root,
            loader=allowlisted_loader,
            max_depth=2,
        )
        self.assertEqual(
            root.findtext("./header/title"),
            "Template được duyệt"
        )
        self.assertEqual(
            root.findtext("./message").strip(),
            "Thông báo công khai"
        )


if __name__ == "__main__":
    unittest.main()
~~~

Đây là test theo **resource catalog nội bộ**. Một registry từ database có thể cần authorization logic cho từng requester/tenant; unit test cần bổ sung case ID hợp lệ nhưng chưa được cấp quyền. Các test không được thực hiện trên file bí mật hoặc URL nội bộ thật.

### Test với một loader giả ghi nhận số lần gọi

~~~python
calls = []

def counting_loader(href, parse, encoding=None):
    calls.append((href, parse))
    return allowlisted_loader(href, parse, encoding)

root = ET.fromstring(TRUSTED_TEMPLATE)
ElementInclude.include(
    root,
    loader=counting_loader,
    max_depth=2,
)

assert calls == [
    ("parts/header.xml", "xml"),
    ("parts/notice.txt", "text"),
]
~~~

Trong một hệ thống thật, hãy kiểm cả **budget tổng** trong loader và parse pipeline. Với nested include hoặc repeated references, một loader có thể được gọi nhiều lần; budget phải cộng dồn, không reset riêng từng file.

## 37. JUnit: test Java DOM chặn XInclude và DTD

Ví dụ JUnit 5 cho `SecureXmlReports.parseSelfContained` ở mục 21:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.w3c.dom.Document;

class SecureXmlReportsTest {
    private static byte[] xmlBytes(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    @Test
    void acceptsSelfContainedDocument() throws Exception {
        Document document = SecureXmlReports.parseSelfContained(
            xmlBytes("<report><status>ok</status></report>")
        );
        assertEquals(
            "ok",
            document.getDocumentElement()
                .getElementsByTagName("status")
                .item(0)
                .getTextContent()
        );
    }

    @Test
    void rejectsXIncludeWithOrdinaryPrefix() {
        String xml =
            "<report xmlns:xi='http://www.w3.org/2001/XInclude'>" +
            "<xi:include href='part.xml' parse='xml'/>" +
            "</report>";

        assertThrows(
            IllegalArgumentException.class,
            () -> SecureXmlReports.parseSelfContained(xmlBytes(xml))
        );
    }

    @Test
    void rejectsXIncludeWithDifferentNamespacePrefix() {
        String xml =
            "<report xmlns:p='http://www.w3.org/2001/XInclude'>" +
            "<p:include href='part.xml'/>" +
            "</report>";

        assertThrows(
            IllegalArgumentException.class,
            () -> SecureXmlReports.parseSelfContained(xmlBytes(xml))
        );
    }

    @Test
    void rejectsDoctypeIndependentlyFromXInclude() {
        String xml =
            "<!DOCTYPE report [<!ENTITY x 'demo'>]>" +
            "<report>&x;</report>";

        assertThrows(
            org.xml.sax.SAXException.class,
            () -> SecureXmlReports.parseSelfContained(xmlBytes(xml))
        );
    }
}
~~~

Các tests được thiết kế cho provider đã hỗ trợ tất cả secure configuration flags dùng trong `SecureXmlReports`. Nếu provider không hỗ trợ và bước khởi tạo thất bại, đó là **một lỗi cấu hình cần giải quyết**, không phải lý do bỏ qua cờ rồi tiếp tục với parser không an toàn.

### Đừng chỉ kiểm IOException

Một XInclude bị chặn có thể không sinh network/file error vì **bộ xử lý không hề chạy**. Đây mới là hành vi mong muốn cho API không cần include. Kiểm rằng parser không thực hiện I/O bằng fixture/spy khi cần, thay vì mong mọi input có URI lạ đều gây kết nối thất bại.

## 38. Integration tests: chứng minh không có file/network access trái phép

Một bài test bảo mật chỉ gửi chuỗi XInclude rồi quan sát response `400` chưa đủ để chứng minh mọi đường I/O đã bị chặn. Có thể application đã thử tải tài nguyên trước khi phát hiện lỗi ở giai đoạn sau. Test tích hợp nên có **bằng chứng từ loader, filesystem/network isolation hoặc mock HTTP server**.

### Tình huống A — API không hỗ trợ XInclude

1. Tạo một file fixture công khai tại vùng test, ví dụ `/opt/demo/fixture/notice.txt`, với nội dung `PUBLIC_FIXTURE_NOTICE`.
2. Gửi XML có `xi:include` trỏ tới fixture đó.
3. API phải từ chối **do policy** và không kích hoạt bước XInclude.
4. Kiểm không có lần gọi file loader do XML chỉ định; nếu có instrumentation filesystem hoặc mock resolver, số lần gọi tương ứng phải bằng 0.
5. Kiểm response không chứa `PUBLIC_FIXTURE_NOTICE`.
6. Lặp lại với `parse="xml"`, `parse="text"`, namespace prefix khác và `xml:base`.

Test này không cần đọc file nhạy cảm. Dùng **tài nguyên đã được cấp phép cho môi trường test** là đủ chứng minh ranh giới source-to-sink.

### Tình huống B — ứng dụng chỉ hỗ trợ catalog nội bộ

1. Cấu hình hai logical resources `public-introduction` và `private-staff-note`.
2. User A được quyền chọn resource thứ nhất nhưng không được quyền chọn resource thứ hai.
3. User A gửi request tạo tài liệu chỉ với ID thứ nhất: expansion thành công và đúng nội dung.
4. User A gửi ID thứ hai: authorization từ chối trước khi loader đọc dữ liệu.
5. User A gửi một URI `file:` hoặc `https:` thay ID: validation từ chối; không có fallback.
6. Vô hiệu hóa hoặc thu hồi resource đã lưu, chạy job sau đó: worker không được dùng policy cũ.
7. Test nested/repeated resource graph vượt budget: chặn ở giới hạn đã định.
8. Kiểm kết quả cuối được validate theo schema và business rules.

### Tình huống C — network include được cho phép theo chính sách

Nếu sản phẩm thật sự có network include, dùng **HTTP server test nội bộ do nhóm kiểm thử quản lý**. Cho một URL trong allowlist phản hồi XML fixture, một URL không được duyệt và một redirect tới đích bị cấm. Dùng network interception hoặc egress sandbox để đảm bảo:

- Chỉ host/port đã duyệt được kết nối.
- Redirect không thoát policy.
- DNS/IP resolution phù hợp rule.
- Không gửi service secrets tới đích ngoài.
- Response quá lớn hoặc quá chậm bị giới hạn.
- Không có request ngoài dự kiến khi include bị từ chối.

Không cần quét mạng nội bộ hoặc truy cập các endpoint nhạy cảm thật để xác nhận thiếu kiểm soát; dùng test endpoints/counters do nhóm sở hữu.

## 39. Các lỗi triển khai thường gặp

| Sai lầm | Vì sao không đúng | Hướng sửa |
|---|---|---|
| “Đã tắt DTD là chặn mọi include” | XInclude không cần DOCTYPE | Tắt/kiểm soát bước XInclude riêng |
| “XML parser parse thành công nên an toàn” | I/O có thể diễn ra ở post-processing | Truy dấu `xinclude()` và resolver |
| “no_network ngăn tất cả tài nguyên ngoài” | File và custom loaders có cơ chế khác | Resource policy theo file/network |
| “Chỉ chặn chuỗi `<xi:include`” | Prefix namespace có thể thay | Kiểm expanded name URI + local name |
| “Relative href luôn an toàn” | Base URI/xml:base và path normalization | Kiểm final resolved URI/registry |
| “`startswith(approvedDir)` đủ” | Traversal, prefix collision, symlink/TOCTOU | Canonical paths + sandbox hoặc resource IDs |
| “Chỉ cần chặn `file:`” | Network resource/SSRF vẫn có thể còn | Exact resource catalog, không generic URL loader |
| “Chỉ cần chặn `http:`” | `https:` và các schemes khác tùy loader | Chính sách schemes và destinations rõ |
| “Kiểm hostname trước redirect là đủ” | Đích cuối có thể thay | Kiểm lại từng redirect và egress |
| “parse=text vô hại vì không có XML” | Vẫn có thể đọc file text nhạy cảm | Phân quyền và mode allowlist |
| “Chỉ kiểm URL, không cần nội dung” | `parse=xml` đưa nodes vào business tree | Validate final XML và quyền dữ liệu |
| “Chữ ký trên XML gốc đủ cho XML đã ghép” | Phạm vi/biến đổi cần được xác định | Signature/transform order rõ |
| “Fallback sẽ xử lý lỗi bảo mật” | Fallback không phải authorization | Từ chối trước I/O |
| “Đã dùng custom resolver nên mọi URI bị chặn” | Resolver có thể fallback default loader | Deny by default, không fallback |
| “Có recursion limit nên không thể DoS” | Repetition/large text/network vẫn tiêu tài nguyên | Total byte/count/time budgets |
| “Dữ liệu từ database đã đáng tin” | Có thể là XML do người dùng lưu trước | Revalidate khi job đọc |
| “DTD/XInclude là một loại setting JAXP” | Factories/transformers có cờ riêng | Cấu hình đúng component/provider |
| “Kiểm schema trước XInclude là xong” | Cây sau expansion có thể thay | Validate dữ liệu cuối cùng |
| “File được đọc nghĩa là chắc chắn lộ” | Còn cần đường output/observable effect | Xác minh source và exfiltration path |
| “Kiểm thử chỉ cần HTTP 400” | I/O có thể xảy ra trước khi trả lỗi | Spy loader/network, assert không đọc |

## 40. Checklist code review XInclude

1. API có thật sự cần nhận XML với `xi:include` không?
2. Nơi nào bật `setXIncludeAware(true)`, gọi `tree.xinclude()`, `ElementInclude.include()` hoặc một include processor tùy biến?
3. Có dependency/framework nào tự thực hiện expansion sau parse XML không?
4. Có phân biệt XInclude với DTD/external entities, schema import và XSLT references không?
5. Nếu không cần include, có **tắt processing và từ chối directive theo namespace URI** không?
6. Nếu cần, XML template/include directives có thuộc nguồn đáng tin hoặc registry bị giới hạn không?
7. Client có được gửi raw `href`, `xml:base`, `xpointer`, `parse` mode hoặc URL/file path tùy ý không?
8. Có exact allowlist/authorization cho từng logical resource ID không?
9. Resolver có được thiết kế deny by default, không fallback generic loader không?
10. Resource có được xác minh theo user, tenant, owner, version và trạng thái tại thời điểm dùng không?
11. Với relative href, base URI và `xml:base` có được giải quyết/kiểm tra đúng không?
12. Với file path, có chống traversal, symlink swap, prefix collision và TOCTOU trong mô hình đe dọa không?
13. Với URL, có kiểm scheme, host, port, DNS/IP, redirect, credentials và egress policy không?
14. Network I/O có timeout, byte cap, content-type/encoding policy và redirect limits không?
15. Có phân biệt `parse="xml"` và `parse="text"` theo resource không?
16. Có từ chối `xpointer` khi không cần, và kiểm phiên bản hỗ trợ nếu cần không?
17. Có giới hạn tổng số include, depth, bytes, nodes, time và concurrency không?
18. XML parser cho cả tài liệu chính và tài nguyên phụ có chặn external entities/DTD theo policy không?
19. Có xác minh feature flags trên parser provider thực tế và **fail closed** khi unsupported không?
20. Schema validation và authorization có áp dụng cho cây sau expansion nếu business logic dùng cây đó không?
21. Nếu có XML signature, thứ tự signature verification, canonicalization, expansion và consumption có được đặc tả không?
22. Có xử lý dữ liệu từ database/cache/queue như nguồn vẫn chưa đáng tin khi job chạy lại không?
23. Mọi output HTML/SQL/XPath/template có phòng vệ riêng sau bước ghép không?
24. Error messages có tránh lộ absolute paths, private endpoints và file contents không?
25. Test có chứng minh include không được phép **không gây I/O**, không chỉ báo HTTP lỗi không?
26. Có case namespace prefix khác, `xml:base`, fallback, xpointer, file URL, network URL và nested include không?
27. Có test quyền tenant/resource và quyền bị thu hồi cho scheduled jobs không?
28. Có đo network/file access và budget khi chạy integration tests trên thư viện/version thực tế không?

## 41. Bài tập tình huống: nhập tài liệu XML và xuất PDF cho nhiều tenant

Một nền tảng cung cấp API xuất PDF từ tài liệu XML. Người dùng được phép chọn những chương tài liệu đã xuất bản để ghép vào một báo cáo.

### Nghiệp vụ

- Mỗi tenant có kho tài liệu riêng.
- Tài liệu `public-introduction` được dùng chung trong tổ chức.
- Tài liệu `private-audit` chỉ dành cho quản trị viên.
- Hệ thống có tính năng lưu bản nháp và chạy export theo lịch.
- Bản PDF có nội dung sau khi XML được ghép; một số trường còn được hiển thị trong HTML preview.

Input được đề xuất:

~~~json
{
  "tenantReportId": "rpt-2048",
  "sections": [
    "public-introduction",
    "public-faq"
  ],
  "output": "pdf"
}
~~~

Không cần cho người dùng gửi:

~~~xml
<report xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include href="file:///arbitrary/path" parse="text"/>
</report>
~~~

### Thiết kế cần thực hiện

1. **API schema:** `tenantReportId` là resource ID, `sections` là array có giới hạn số lượng, mỗi phần tử thuộc danh mục IDs hợp lệ; `output` là enum `pdf`.
2. **Authorization:** kiểm tenant membership, quyền đọc report, quyền include từng section và quyền export. Người dùng không được thêm `private-audit` chỉ vì đoán được tên ID.
3. **Nguồn dữ liệu:** backend tạo XML/template có cấu trúc từ những section IDs đã duyệt, không lấy raw `href` từ request.
4. **Resource loader:** chỉ cho catalog `section ID → XML bytes/nodes` đã kiểm, không dùng filesystem path/URL tùy ý.
5. **XML parser:** chặn DTD/entity access ngoài hợp đồng, không tự kích hoạt XInclude trên XML chưa tin cậy.
6. **XInclude:** nếu thực sự dùng library expansion, dùng loader giới hạn, depth/byte/count budgets và từ chối references không thuộc catalog; nếu có thể, ghép các DOM nodes trực tiếp từ registry còn rõ hơn.
7. **Validation:** kiểm schema trước và/hoặc sau theo kiến trúc, đặc biệt phải validate **tài liệu cuối mà PDF generator nhận**.
8. **Output:** encode HTML preview theo ngữ cảnh, tránh `innerHTML` với các text fields đã ghép.
9. **Scheduled job:** quyền của chủ sở hữu và trạng thái publication của section phải được kiểm lại lúc chạy, không dùng quyền cũ khi đặt lịch.
10. **Observability:** ghi resource IDs, number of includes, bytes, deadline, user/tenant/correlation ID; không log nội dung riêng tư.

### Bộ dữ liệu kiểm thử gợi ý

~~~text
Tenant A:
  public-introduction -> có quyền
  public-faq          -> có quyền
  private-audit       -> chỉ quản trị viên

Tenant B:
  public-introduction -> không phải cùng resource với Tenant A
  public-faq          -> quyền khác Tenant A
~~~

Kiểm các trường hợp:

1. User A được quyền chọn `public-introduction`, export thành công.
2. User A gửi `private-audit`, hệ thống từ chối trước khi đọc bytes.
3. User A gửi `file:` hoặc `https:` thay section ID, API từ chối.
4. Một section chứa nested include ngoài policy, loader từ chối.
5. Một section lặp nhiều lần vượt budget, job dừng có kiểm soát.
6. Section đã bị thu hồi sau khi đặt lịch, job không sử dụng lúc export.
7. HTML preview có text chứa `<b>demo</b>`, browser hiển thị như text nếu contract là plain text.
8. Các test xác nhận không có request tới host ngoài danh mục và không mở file ngoài sandbox.

### Thảo luận

Nếu nhóm phát triển cho rằng `no_network=True` đã đủ vì mọi include chỉ dùng local files, hãy giải thích vì sao **người dùng vẫn có thể không được phép đọc một file mà service account đọc được**. Chỉ rõ sự khác nhau giữa **quyền OS**, **quyền nghiệp vụ theo tenant** và **khả năng XInclude resolver thực hiện file I/O**.

Một lời giải tốt phải xác định rõ **trust boundary và loader policy**, thay vì chỉ đề xuất “sanitize XML string” bằng regex.

## 42. Câu hỏi tự kiểm tra

1. XInclude là gì? Tại sao một `xi:include` không mặc định được xử lý chỉ vì XML parser nhìn thấy nó?
2. Namespace URI chuẩn của XInclude là gì?
3. Vì sao tìm chuỗi `<xi:include` không đủ phát hiện mọi include directives?
4. `parse="xml"` khác `parse="text"` ở kết quả ghép vào cây XML thế nào?
5. Dữ liệu text được include có thể gây injection ở đâu sau đó?
6. `xpointer` có vai trò gì và vì sao phải kiểm theo implementation?
7. `xi:fallback` có thay authorization cho `href` không?
8. `xml:base` có thể thay đổi đích của relative href bằng cách nào?
9. XInclude và external DTD/entity khác nhau ở cú pháp và bước xử lý nào?
10. Tắt DOCTYPE hoặc external entities có tự chặn XInclude không?
11. Tắt XInclude có tự chặn XML Schema imports hoặc XSLT `document()` không?
12. Trong Python lxml, điều gì có thể xảy ra khi gọi `ElementTree.xinclude()`?
13. Tại sao `resolve_entities=False` và `no_network=True` chưa phải chính sách allowlist cho XInclude?
14. Python `xml.etree.ElementInclude.include` cần một loader thế nào khi xử lý template có references?
15. Vì sao custom loader không được fallback sang generic URL/file opener?
16. Trong Java DOM, `setXIncludeAware(false)` và `setFeature(disallow-doctype-decl, true)` bảo vệ hai điều gì khác nhau?
17. Vì sao một JAXP feature không hỗ trợ phải fail closed thay vì bỏ qua?
18. Với `file:` URLs, những rủi ro nào liên quan symlink, path traversal và TOCTOU?
19. Với `https:` URLs, tại sao phải kiểm DNS/IP và redirects chứ không chỉ hostname ban đầu?
20. Khi include quá nhiều files hoặc text lớn, cần những resource budgets nào?
21. Một file có thể bị đọc nhưng không lộ ra response ngay; cần kiểm thêm đường nào?
22. Vì sao schema validation trước XInclude có thể không còn đủ sau expansion?
23. Khi có XML digital signature, cần làm rõ thứ tự xử lý những bước nào?
24. Tại sao một XML đã lưu trong database vẫn cần kiểm lại trước export theo lịch?
25. Một tài liệu được include có thể làm phát sinh XSS trong HTML preview không? Phòng vệ ở đâu?
26. Một logical resource ID nằm trong allowlist có chứng minh user có quyền đọc fragment đó không?
27. Tại sao không nên dùng string prefix cho đường dẫn filesystem?
28. Khi kiểm thử, vì sao cần assert loader **không đọc tài nguyên** thay vì chỉ kiểm HTTP status?
29. Có thể sử dụng XInclude an toàn cho nội dung tin cậy không? Điều kiện nào cần thỏa?
30. Nếu nghiệp vụ không thật sự cần include, cách thiết kế đơn giản và mạnh nhất là gì?

## Kết luận

**XInclude** là cơ chế hợp lệ để ghép tài nguyên vào tài liệu XML, nhưng nó tạo một ranh giới rõ ràng: từ **dữ liệu XML** sang **khả năng đọc file, truy cập URL và thay đổi cây nội dung** dưới quyền của bộ xử lý. `xi:include` không phải DTD hay external entity; vì thế **tắt XXE qua DTD không tự chặn XInclude**. Khi ứng dụng không cần include, hãy **không kích hoạt expansion** và từ chối XInclude directives theo namespace. Khi chức năng thực sự cần ghép tài liệu, hãy dùng **resource IDs, registry/loader deny by default, authorization theo tenant/tài nguyên, sandbox và giới hạn depth/bytes/count/time** thay vì nhận `href` tùy ý. Từng bước XInclude, XML Schema, XSLT, XPath, HTML output và truy cập tài nguyên tiếp theo đều phải có chính sách riêng. Xác minh giải pháp bằng test cho **cả việc không xảy ra I/O trái phép lẫn nội dung XML cuối được phép xử lý**. Giữ nguồn tham chiếu và quyền nạp tài nguyên ở phía backend là cách ngăn rủi ro XInclude và những biến thể liên quan đến XXE một cách bền vững.
