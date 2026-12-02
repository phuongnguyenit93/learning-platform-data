# XML response

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xác định endpoint, service và consumer có tạo hoặc sử dụng XML response.
- Giải thích cấu trúc XML, namespace, encoding, escaping và serialization.
- Thiết kế phản hồi XML đúng schema, đúng MIME type và không làm lộ dữ liệu ngoài quyền.
- Đánh giá cách browser hiển thị XML và cách XSLT biến đổi XML thành HTML.
- Nhận diện XML injection, namespace ambiguity, XXE ở parser tiêu thụ và entity expansion.
- Bảo vệ parser, XPath, SOAP, XML Signature và các hệ thống tích hợp.
- Kiểm thử XML response trong phạm vi được phê duyệt và theo dõi thay đổi của hợp đồng API.

## 1. XML response là gì?

**XML response** là phản hồi HTTP hoặc thông điệp tích hợp có nội dung được biểu diễn theo định dạng Extensible Markup Language (XML). XML dùng element, attribute, namespace và cấu trúc lồng nhau để mô tả dữ liệu.

Ví dụ một API trả về thông tin đơn hàng:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<order xmlns="urn:example:orders:v1">
  <id>ORD-2048</id>
  <status>processing</status>
  <total currency="VND">250000</total>
</order>
~~~

XML thường xuất hiện trong API doanh nghiệp, SOAP web service, trao đổi dữ liệu giữa nền tảng, RSS/Atom, file export, báo cáo, cấu hình và hệ thống tích hợp.

XML không tự bảo đảm dữ liệu an toàn. Một response có thể hợp lệ về cú pháp nhưng vẫn tiết lộ dữ liệu không được phép, chứa nội dung bị diễn giải sai hoặc gây rủi ro cho parser phía nhận.

Cần xem XML response là một phần của output attack surface: dữ liệu được tạo ở backend, truyền qua HTTP hoặc hệ thống trung gian, rồi được browser hay consumer khác diễn giải.

## 2. XML response trong output và browser attack surface

Một luồng XML response điển hình gồm:

1. Client gửi yêu cầu.
2. API xác thực danh tính và kiểm tra quyền.
3. Service lấy dữ liệu từ database hoặc hệ thống phụ thuộc.
4. Serializer chuyển dữ liệu thành XML.
5. HTTP layer đặt Content-Type, encoding và các header liên quan.
6. Browser hoặc consumer nhận và xử lý response.
7. Nội dung có thể được lưu, chuyển tiếp, transform hoặc hiển thị.

~~~mermaid
flowchart TD
    A[Client request] --> B[Authentication]
    B --> C[Authorization và data selection]
    C --> D[Business service]
    D --> E[XML serializer]
    E --> F[HTTP response headers]
    F --> G[Browser hoặc API consumer]
    G --> H[XML parser]
    H --> I[DOM hoặc data model]
    I --> J[Display / transform / downstream action]
    E --> K[Logging và telemetry]
~~~

Mỗi bước có rủi ro riêng. Backend có thể chọn sai dữ liệu trước khi serialize; serializer có thể tạo XML sai cấu trúc; HTTP layer có thể khai báo sai MIME type; browser có thể áp dụng stylesheet; consumer có thể parse XML với cấu hình không an toàn.

### 2.1. Câu hỏi cần trả lời

- Endpoint nào trả XML và ai có thể gọi?
- XML được tạo bằng serializer hay ghép chuỗi?
- Schema, namespace và version nào được sử dụng?
- Dữ liệu nào được phép xuất hiện trong response?
- Content-Type và charset có chính xác không?
- Browser có render trực tiếp hoặc áp dụng stylesheet không?
- Consumer nào parse hoặc transform XML?
- Parser có cho phép DTD, external entity hoặc truy cập mạng không?
- Response có được cache, log hoặc chuyển tiếp không?
- Có thể truy vết request, phiên bản và consumer liên quan không?

## 3. Cấu trúc XML và các thành phần quan trọng

Một tài liệu XML well-formed cần tuân thủ cấu trúc cú pháp của XML.

### 3.1. XML declaration và root element

XML declaration có thể chỉ rõ phiên bản XML và encoding:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
~~~

Declaration phải khớp với encoding thực tế của byte response. Một tài liệu XML cần đúng một root element; các phần tử khác nằm bên trong root theo cấu trúc hợp lệ.

### 3.2. Element và attribute

Element biểu diễn dữ liệu có cấu trúc. Attribute bổ sung metadata cho element.

~~~xml
<user id="u-1042">
  <displayName>An</displayName>
  <active>true</active>
</user>
~~~

Không nên đưa dữ liệu nhạy cảm vào attribute hoặc element nếu consumer không cần. Vị trí biểu diễn không thay đổi yêu cầu phân quyền và bảo vệ dữ liệu.

### 3.3. Namespace

Namespace giúp phân biệt tên phần tử và thuộc tính đến từ các vocabularies khác nhau. Namespace được xác định bằng URI và có thể gắn với prefix.

~~~xml
<o:order xmlns:o="urn:example:orders:v1">
  <o:id>ORD-2048</o:id>
</o:order>
~~~

Prefix có thể thay đổi mà namespace URI vẫn giữ nguyên. Consumer nên xử lý theo namespace URI và local name thay vì giả định prefix cố định.

### 3.4. Comment, processing instruction và CDATA

XML có thể chứa comment, processing instruction (PI) và CDATA section.

- Comment không phải nơi lưu secret hoặc thông tin nội bộ.
- Processing instruction có thể ảnh hưởng cách consumer hoặc browser xử lý tài liệu.
- CDATA biểu diễn một vùng text mà không diễn giải markup bên trong vùng đó, nhưng không thay thế validation hoặc output handling ở ngữ cảnh khác.

## 4. Tạo XML response an toàn

### 4.1. Dùng XML serializer

Ưu tiên thư viện serializer được duy trì để tạo XML từ object hoặc data model. Serializer xử lý cấu trúc, escaping và encoding theo quy tắc XML.

Không tự ghép chuỗi XML từ dữ liệu người dùng hoặc database. Cách ghép chuỗi dễ tạo element lồng sai, attribute injection hoặc tài liệu không well-formed.

### 4.2. Tách dữ liệu khỏi cấu trúc

Dữ liệu nghiệp vụ phải được truyền cho serializer dưới dạng giá trị. Không để giá trị người dùng quyết định tên element, attribute hoặc cấu trúc XML trừ khi thiết kế có allowlist và lý do rõ ràng.

Ví dụ, tên người dùng nên là text content của element, không được ghép thành tên tag.

### 4.3. Không dùng dữ liệu đầu vào làm tên tag tùy ý

Nếu nghiệp vụ cần biểu diễn loại thuộc tính động, ánh xạ giá trị qua tập tên đã định nghĩa. Tránh cho client tự chọn tên element hoặc namespace vì điều đó làm phức tạp schema, quyền và cách consumer diễn giải.

### 4.4. Duy trì một đường serialize nhất quán

Không tạo một phần response bằng serializer rồi nối thêm đoạn XML tự do. Các đoạn được ghép có thể phá cấu trúc, bỏ qua escaping hoặc tạo phần tử không được schema cho phép.

### 4.5. Ví dụ tạo response bằng thư viện

Ví dụ C# minh họa tạo XML bằng serializer:

~~~csharp
using System.Xml.Serialization;

[XmlRoot("message")]
public sealed class MessageResponse
{
    [XmlElement("id")]
    public string Id { get; set; } = "";

    [XmlElement("body")]
    public string Body { get; set; } = "";
}

var response = new MessageResponse
{
    Id = "msg-2048",
    Body = userSuppliedText
};

var serializer = new XmlSerializer(typeof(MessageResponse));

var settings = new System.Xml.XmlWriterSettings
{
    Encoding = System.Text.Encoding.UTF8,
    OmitXmlDeclaration = false,
    Indent = true
};

using var writer = System.Xml.XmlWriter.Create(outputStream, settings);
serializer.Serialize(writer, response);
~~~

Ví dụ chỉ minh họa nguyên tắc serialize dữ liệu thành XML. Trong ứng dụng thực tế, cần xử lý exception, quản lý stream, cấu hình namespace và kiểm thử serializer theo framework đang sử dụng.

## 5. Escaping và xử lý ký tự đặc biệt

XML có các ký tự mang ý nghĩa cú pháp. Khi xuất dữ liệu vào text hoặc attribute, serializer phải escape phù hợp.

| Ký tự | Dạng escape thường dùng |
|---|---|
| & | &amp; |
| < | &lt; |
| > | &gt; |
| " trong attribute dùng dấu nháy kép | &quot; |
| ' trong attribute dùng dấu nháy đơn | &apos; |

Ví dụ nội dung người dùng nhập:

~~~text
A & B < Support
~~~

Khi serialize thành text node, XML có thể biểu diễn:

~~~xml
<subject>A &amp; B &lt; Support</subject>
~~~

### 5.1. Escaping phụ thuộc vị trí

Text node và attribute value có quy tắc khác nhau. XML serializer biết vị trí cần encode ký tự nào. Không nên tự thay thế chuỗi theo một danh sách ký tự đơn giản.

### 5.2. Ký tự không hợp lệ

Một số ký tự điều khiển hoặc code point không được phép trong phiên bản XML đang sử dụng. Dữ liệu đầu vào cần được kiểm tra theo quy tắc encoding, thay vì xóa ký tự tùy tiện mà không có chính sách.

### 5.3. CDATA không phải sanitizer

CDATA có thể chứa dấu < và & mà không bị parse như markup trong CDATA section. Tuy nhiên, CDATA không thể chứa nguyên trạng chuỗi kết thúc CDATA; serializer cần xử lý đúng.

Khi nội dung được lấy ra khỏi XML và đưa vào HTML, JavaScript hoặc template, vẫn phải áp dụng output encoding tương ứng. CDATA không làm dữ liệu trở thành an toàn trong mọi ngữ cảnh.

### 5.4. Tránh double-escape

Nếu dữ liệu đã được escape thủ công rồi serializer escape lần nữa, consumer có thể nhận văn bản chứa chuỗi escape thay vì giá trị mong muốn. Hãy xác định rõ tầng chịu trách nhiệm serialize và chỉ thực hiện một lần.

## 6. Encoding và tính hợp lệ của XML

### 6.1. UTF-8

UTF-8 là lựa chọn phổ biến cho XML response. HTTP header, XML declaration và byte stream phải nhất quán.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/xml; charset=utf-8
X-Content-Type-Options: nosniff
~~~

### 6.2. XML declaration và HTTP charset

Nếu response có XML declaration, encoding trong declaration cần khớp với encoding byte. Charset trong Content-Type cũng phải tương thích.

Tránh trường hợp server gửi byte UTF-8 nhưng khai báo charset khác. Sai lệch có thể làm hỏng dữ liệu hoặc khiến các parser diễn giải khác nhau.

### 6.3. Unicode normalization

Hai chuỗi Unicode có thể trông giống nhau nhưng có biểu diễn code point khác nhau. Nếu dữ liệu được dùng làm định danh, khóa so sánh hoặc tên tài nguyên, cần xác định quy tắc normalization ở tầng nghiệp vụ.

Không tự chuẩn hóa mọi nội dung văn bản nếu điều đó làm thay đổi dữ liệu cần giữ nguyên. Phân biệt nội dung hiển thị với định danh dùng để tra cứu.

### 6.4. Giới hạn tài liệu

Giới hạn kích thước response, số element, độ sâu lồng nhau và độ dài text theo nhu cầu. XML hợp lệ vẫn có thể quá lớn hoặc quá phức tạp để consumer xử lý an toàn.

## 7. Content-Type và HTTP response headers

Browser và API consumer dựa vào header để hiểu response. Khai báo sai có thể khiến nội dung được xử lý theo cách không dự kiến.

### 7.1. Content-Type

Dùng MIME type phù hợp với hợp đồng API:

- application/xml cho XML tổng quát.
- text/xml có thể xuất hiện trong hệ thống cũ.
- application/soap+xml cho SOAP 1.2.
- MIME type chuyên biệt theo chuẩn tích hợp nếu hợp đồng yêu cầu.

Không khai báo XML là text/html chỉ để browser hiển thị theo cách khác. Content-Type cần phản ánh đúng định dạng byte được gửi.

### 7.2. X-Content-Type-Options

Có thể dùng:

~~~http
X-Content-Type-Options: nosniff
~~~

Header này giúp giảm nguy cơ browser tự suy đoán MIME type trong các ngữ cảnh hỗ trợ. Nó không thay thế Content-Type chính xác và không tự làm nội dung XML an toàn.

### 7.3. Content-Disposition

Nếu XML là file export hoặc tài liệu cần tải xuống, có thể dùng Content-Disposition attachment với filename được xử lý đúng chuẩn.

Nếu response cần được browser render trực tiếp, cần đánh giá rõ vì browser có thể hiển thị cây XML hoặc áp dụng stylesheet.

### 7.4. Cache-Control

Response chứa dữ liệu cá nhân, tài khoản hoặc tenant-specific cần chính sách cache phù hợp, ví dụ private hoặc no-store theo yêu cầu. Không để shared cache lưu response nhạy cảm rồi trả cho người dùng khác.

### 7.5. CORS

CORS chỉ nên cho phép origin cần thiết khi browser JavaScript cần đọc XML response cross-origin. Không kết hợp credentialed request với wildcard origin. Kiểm tra cả preflight và header thực tế trên response lỗi.

## 8. XML response khi được browser hiển thị

Browser có thể hiển thị XML như một cây tài liệu. Khi response có stylesheet hoặc được transform, nội dung có thể trở thành HTML.

### 8.1. Browser XML viewer

Nếu XML được mở trực tiếp, browser có thể hiển thị cấu trúc element, attribute và text. Dữ liệu nhạy cảm vẫn có thể bị người dùng có quyền truy cập hoặc extension đọc được.

Không coi việc browser hiển thị XML dưới dạng cây là một cơ chế bảo vệ dữ liệu.

### 8.2. XSLT stylesheet

XML có thể tham chiếu stylesheet bằng processing instruction:

~~~xml
<?xml-stylesheet type="text/xsl" href="/styles/report.xsl"?>
~~~

Stylesheet có thể biến đổi XML thành HTML hoặc định dạng khác. Cần kiểm soát nguồn stylesheet, quyền truy cập, cách xử lý URL và khả năng tải tài nguyên ngoài.

Không cho phép người dùng tự chọn stylesheet tùy ý để browser hoặc server transform. Nếu cần stylesheet, dùng tài nguyên cố định do ứng dụng quản lý và review.

### 8.3. Output sau transform

Kết quả XSLT có thể là HTML. Khi đó, phải áp dụng các kiểm soát browser output như output encoding, sanitizer phù hợp, CSP và kiểm thử XSS.

Dữ liệu XML an toàn ở dạng text có thể trở thành HTML nguy hiểm nếu stylesheet đưa nội dung vào markup mà không encode.

### 8.4. Không dựa vào việc XML không phải HTML

Content-Type XML không bảo đảm browser không diễn giải nội dung thông qua stylesheet hoặc quy trình transform. Hãy kiểm tra hành vi thực tế trên các browser và phiên bản được hỗ trợ.

## 9. XML injection và lỗi cấu trúc

XML injection xảy ra khi dữ liệu không tin cậy được ghép vào cấu trúc XML mà không serialize đúng cách. Kẻ gửi có thể làm thay đổi cấu trúc element, attribute hoặc giá trị mà consumer nhận được.

### 9.1. Element injection

Nếu nội dung được nối trực tiếp vào XML, ký tự markup có thể kết thúc element hiện tại hoặc tạo element khác. Dùng serializer để dữ liệu luôn là text value theo schema.

### 9.2. Attribute injection

Ghép chuỗi vào attribute có thể cho phép phá vỡ dấu nháy hoặc thêm thuộc tính. Serializer cần quản lý quoting và escaping.

### 9.3. Namespace confusion

Consumer có thể diễn giải nhầm phần tử nếu namespace không được kiểm tra rõ. Dùng namespace URI đã định nghĩa và xác minh cấu trúc theo schema hoặc hợp đồng.

### 9.4. Duplicate element và ambiguity

Một số consumer lấy phần tử đầu tiên, phần tử cuối cùng hoặc một phần tử theo XPath. XML có thể hợp lệ về cú pháp nhưng mang nhiều trường cùng tên gây cách diễn giải không nhất quán.

Schema và business validation cần xác định phần tử nào được phép xuất hiện, số lần và vị trí.

### 9.5. Processing instruction và comment

Không đưa dữ liệu không tin cậy vào processing instruction hoặc comment bằng cách ghép chuỗi. Những vị trí này có thể ảnh hưởng consumer hoặc tiết lộ thông tin không cần thiết.

## 10. DTD, external entity và XXE ở hệ thống tiêu thụ

**XXE (XML External Entity)** là rủi ro xảy ra khi parser xử lý XML có khai báo entity bên ngoài và cho phép truy xuất tài nguyên ngoài dự kiến. Hậu quả có thể gồm đọc tệp cục bộ, truy cập mạng nội bộ, tiết lộ dữ liệu hoặc gây tiêu hao tài nguyên.

Cần phân biệt: XXE chủ yếu là vấn đề cấu hình parser khi một hệ thống phân tích XML. Một XML response được tạo ra có thể trở thành đầu vào cho parser phía sau. Vì vậy, producer và consumer đều cần có hợp đồng an toàn.

### 10.1. Không phát hành DTD hoặc external entity không cần thiết

XML response thông thường không cần DOCTYPE hoặc external entity. Tránh phát hành các khai báo này nếu nghiệp vụ không có yêu cầu chuẩn rõ ràng.

### 10.2. Cấu hình parser phía nhận

Với parser tiêu thụ XML:

- Tắt DTD nếu không cần.
- Tắt external general entity và external parameter entity.
- Không cho parser truy cập file hoặc mạng ngoài dự kiến.
- Tắt XInclude nếu không sử dụng.
- Bật secure processing và giới hạn entity expansion.
- Giới hạn kích thước, độ sâu, số node và thời gian xử lý.
- Cập nhật thư viện XML và runtime.

Tên cấu hình cụ thể phụ thuộc parser và ngôn ngữ. Cần xác minh bằng tài liệu của thư viện đang sử dụng và kiểm thử thực tế.

### 10.3. Entity expansion và tài nguyên

Ngay cả khi không đọc tệp bên ngoài, entity expansion hoặc cấu trúc XML quá sâu có thể làm tăng CPU, bộ nhớ và thời gian xử lý. Áp dụng giới hạn và timeout tại parser.

### 10.4. Không thử XXE trên hệ thống ngoài phạm vi

Kiểm tra parser bằng fixture và tài nguyên giả trong môi trường cô lập. Không dùng payload yêu cầu đọc file hệ thống, cloud metadata hoặc truy cập mạng nội bộ trên production.

## 11. XSLT và các rủi ro khi transform XML

XSLT biến đổi XML thành XML, HTML, text hoặc định dạng khác. Một bộ xử lý XSLT có thể hỗ trợ include, import, hàm mở rộng và truy xuất tài nguyên tùy cấu hình.

Các điểm cần xem xét:

- Stylesheet có đến từ nguồn tin cậy không?
- Processor có thể truy cập file hoặc URL bên ngoài không?
- Các hàm mở rộng có được bật không?
- Có giới hạn thời gian và tài nguyên không?
- Kết quả transform có được xem là HTML và xử lý an toàn không?
- Có kiểm soát quyền trên tài liệu XML đầu vào không?

Nếu không cần chức năng truy cập tài nguyên bên ngoài, hãy tắt hoặc giới hạn nó. Không cho người dùng gửi stylesheet tùy ý tới processor có quyền đọc file hoặc truy cập mạng.

## 12. XPath và truy vấn XML

XPath được dùng để chọn node trong tài liệu XML. Nếu ứng dụng ghép dữ liệu người dùng trực tiếp vào biểu thức XPath, đầu vào có thể thay đổi logic truy vấn.

### 12.1. Không ghép chuỗi XPath tùy tiện

Tránh tạo biểu thức truy vấn bằng cách nối trực tiếp tên người dùng, mã tài khoản hoặc dữ liệu tìm kiếm. Dùng variable binding hoặc API truy vấn có tham số nếu thư viện hỗ trợ.

### 12.2. Kiểm soát node được trả về

XPath phải giới hạn node theo namespace, cấu trúc và quyền. Một truy vấn trả về nhiều node hơn dự kiến có thể làm lộ dữ liệu hoặc gây nhầm lẫn trong logic nghiệp vụ.

### 12.3. Kiểm tra namespace

Khai báo namespace trong XPath context và ánh xạ tới URI được tin cậy. Không dựa vào prefix xuất hiện trong tài liệu vì prefix có thể thay đổi.

### 12.4. Kiểm thử truy vấn

Dùng XML fixture có node trùng tên ở namespace khác nhau, phần tử tùy chọn và dữ liệu biên để xác nhận truy vấn chọn đúng node.

## 13. XML Schema và kiểm tra hợp đồng

XML Schema Definition (XSD) mô tả cấu trúc và kiểu dữ liệu của XML. Schema giúp producer và consumer thống nhất hợp đồng.

### 13.1. Xác định schema

Schema nên mô tả:

- Root element và namespace.
- Element và attribute được phép.
- Kiểu dữ liệu, độ dài và miền giá trị.
- Phần tử bắt buộc và tùy chọn.
- Thứ tự phần tử khi có ý nghĩa.
- Số lần xuất hiện.
- Version và quy tắc tương thích.

### 13.2. Validate response trước khi phát hành

Với API quan trọng hoặc tích hợp nhiều bên, có thể kiểm tra response với schema trong test hoặc pipeline. Việc validate cần sử dụng schema tin cậy, không tải schema tùy ý từ URL trong tài liệu.

### 13.3. Schema không thay thế authorization

Response hợp lệ với XSD vẫn có thể chứa dữ liệu mà người gọi không được phép xem. Authorization và data minimization phải được thực hiện trước khi serialize.

### 13.4. Tương thích version

Thay đổi namespace, tên element, kiểu dữ liệu hoặc thứ tự có thể ảnh hưởng consumer. Quản lý version, changelog, contract test và thời gian chuyển đổi.

## 14. Bảo vệ dữ liệu trong XML response

### 14.1. Authorization trước serialization

Chọn dữ liệu theo user, tenant, role và resource trước khi tạo XML. Không serialize toàn bộ database object rồi trông chờ client bỏ qua trường nhạy cảm.

### 14.2. Data minimization

Chỉ xuất trường cần cho mục đích của endpoint. Tránh đưa password hash, token, secret, internal ID, debug metadata hoặc thông tin cá nhân không cần thiết vào response.

### 14.3. Field-level authorization

Một người dùng có thể được xem trạng thái đơn hàng nhưng không được xem thông tin thanh toán hoặc dữ liệu nội bộ. Kiểm tra quyền ở cấp trường khi nghiệp vụ yêu cầu.

### 14.4. Tenant isolation

Nếu XML chứa nhiều record, mỗi record cần thuộc phạm vi tenant mà caller được phép truy cập. Không dựa vào filter phía client để tách dữ liệu tenant.

### 14.5. Error response

Không trả stack trace, đường dẫn nội bộ, câu truy vấn, token hoặc thông tin cấu hình trong XML error. Dùng mã lỗi ổn định, thông điệp phù hợp và correlation ID để hỗ trợ điều tra.

## 15. SOAP response và XML Fault

SOAP là giao thức trao đổi thông điệp dựa trên XML. SOAP response có cấu trúc Envelope, Header tùy chọn và Body.

Ví dụ Fault minh họa:

~~~xml
<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope">
  <soap:Body>
    <soap:Fault>
      <soap:Code>
        <soap:Value>soap:Sender</soap:Value>
      </soap:Code>
      <soap:Reason>
        <soap:Text xml:lang="vi">Yêu cầu không hợp lệ.</soap:Text>
      </soap:Reason>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
~~~

Với SOAP, cần kiểm tra:

- SOAP version và Content-Type phù hợp.
- Namespace Envelope, Header và Body.
- Cấu trúc Fault và mã lỗi.
- WS-Security nếu được sử dụng.
- Xác minh chữ ký và timestamp khi có message security.
- Chống replay và kiểm tra danh tính message sender.
- Không tiết lộ thông tin nội bộ trong Fault detail.

Không trả exception hoặc stack trace đầy đủ trong SOAP Fault cho client công khai.

## 16. XML Signature và tính toàn vẹn thông điệp

Một số tích hợp dùng XML Signature để xác minh nguồn gốc và tính toàn vẹn của nội dung.

Nếu sử dụng XML Signature:

- Chỉ tin khóa hoặc chứng thư được cấu hình và xác minh.
- Kiểm tra chữ ký bao phủ đúng element mà ứng dụng sử dụng.
- Kiểm tra reference URI và ID không mơ hồ.
- Xác minh thuật toán và canonicalization theo policy.
- Tránh xử lý một node khác với node đã được ký.
- Kiểm tra timestamp, audience và replay theo hợp đồng.
- Quản lý rotation và thu hồi chứng thư.

XML Signature không tự động bảo đảm message được cấp quyền. Chữ ký hợp lệ chứng minh nội dung được ký không bị thay đổi theo cơ chế tương ứng; ứng dụng vẫn phải kiểm tra sender, audience, quyền và ngữ cảnh nghiệp vụ.

## 17. Cache, CORS và các thành phần trung gian

### 17.1. Shared cache

XML response có thể được lưu ở CDN, reverse proxy hoặc browser cache. Với nội dung riêng tư, cấu hình cache phải ngăn response của người dùng này được phục vụ cho người dùng khác.

### 17.2. Vary và cache key

Nếu response phụ thuộc header, locale hoặc danh tính, cần thiết kế cache key và Vary phù hợp. Không đưa token hoặc secret vào URL chỉ để điều khiển cache.

### 17.3. CORS

Chỉ cho phép origin cần thiết đọc XML response. Nếu dùng credentials, origin phải được chỉ định cụ thể và cần kiểm tra các header tương ứng.

### 17.4. Reverse proxy và gateway

Gateway có thể thay đổi Content-Type, charset, compression hoặc body. Kiểm tra response sau tất cả lớp trung gian để bảo đảm byte, header và nội dung nhất quán.

### 17.5. Compression

Nén giúp giảm băng thông nhưng cần giới hạn kích thước sau giải nén và tránh cấu hình khiến response tạo lượng dữ liệu lớn bất thường. Theo dõi cả kích thước truyền và kích thước xử lý.

## 18. Logging và giám sát XML response

Log giúp theo dõi hợp đồng API và điều tra lỗi nhưng có thể làm lộ dữ liệu nếu ghi toàn bộ XML body.

Nên ghi metadata:

- Request ID và endpoint.
- API version và schema version.
- Client/application ID.
- Status code và Content-Type.
- Kết quả serialization hoặc schema validation.
- Kích thước response và thời gian xử lý.
- Correlation ID và downstream consumer.
- Mã lỗi và kết quả authorization.

Tránh ghi toàn bộ response có dữ liệu cá nhân, token hoặc thông tin nhạy cảm. Nếu cần lưu mẫu XML để điều tra, hãy dùng dữ liệu giả hoặc masking, kho lưu trữ giới hạn quyền và retention phù hợp.

### 18.1. Tín hiệu cần theo dõi

- Response có Content-Type không khớp định dạng.
- Lỗi XML serialization hoặc schema validation tăng.
- Kích thước response tăng bất thường.
- Consumer từ chối namespace hoặc version mới.
- Browser yêu cầu stylesheet hoặc tài nguyên ngoài không dự kiến.
- Parser downstream phát sinh lỗi entity, depth hoặc timeout.
- Một client truy cập lượng lớn XML export.
- Response chứa trường nhạy cảm ngoài schema hoặc ngoài quyền.

## 19. Quy trình kiểm thử XML response có kiểm soát

### Bước 1: Xác nhận phạm vi

Ghi endpoint, môi trường, API version, tài khoản, tenant, consumer và loại dữ liệu được phép sử dụng. Không thử với dữ liệu thật của người dùng khác.

### Bước 2: Thu thập hợp đồng

Lấy schema/XSD, namespace, Content-Type, charset, quy tắc cache, CORS và hành vi browser được hỗ trợ.

### Bước 3: Kiểm tra response hợp lệ

Gửi request hợp lệ và xác nhận:

- XML well-formed.
- Root element và namespace đúng.
- Encoding thực tế khớp khai báo.
- Content-Type và header phù hợp.
- Các trường trả về đúng schema và quyền.

### Bước 4: Kiểm tra dữ liệu có ký tự đặc biệt

Dùng dữ liệu giả có dấu &, <, >, dấu nháy, Unicode và ký tự biên hợp lệ. Xác nhận serializer tạo XML hợp lệ và consumer nhận đúng giá trị gốc sau parse.

### Bước 5: Kiểm tra cấu trúc và schema

Kiểm tra trường thiếu, trường lạ, phần tử lặp, namespace sai, thứ tự và kiểu dữ liệu không hợp lệ. Xác nhận response được xử lý theo hợp đồng.

### Bước 6: Kiểm tra browser

Mở XML trong browser được hỗ trợ và xác minh không có stylesheet ngoài dự kiến, nội dung được render đúng và dữ liệu nhạy cảm không xuất hiện. Nếu transform thành HTML, kiểm tra output như một trang web.

### Bước 7: Kiểm tra parser downstream

Dùng XML fixture trong môi trường cô lập để xác minh DTD/external entity bị vô hiệu hóa khi không cần, entity expansion có giới hạn và parser không truy cập file hoặc mạng ngoài dự kiến.

### Bước 8: Kiểm tra cache và CORS

Dùng hai tài khoản thử nghiệm và hai origin được kiểm soát để xác nhận response không bị chia sẻ sai và policy CORS đúng.

### Bước 9: Ghi bằng chứng và hồi quy

Ghi request ID, phiên bản, schema, header và kết quả. Không đưa dữ liệu nhạy cảm hoặc toàn bộ XML production vào báo cáo.

## 20. Ví dụ thực tế: API trả XML báo cáo khách hàng

Một nền tảng doanh nghiệp có endpoint xuất báo cáo khách hàng dưới dạng XML. Client nội bộ tải response rồi chuyển tiếp cho hệ thống kế toán. Một số người dùng cũng mở file XML trực tiếp trong browser.

Quy trình đánh giá:

1. **Lập bản đồ:** xác định endpoint, service, database, serializer, gateway, browser và hệ thống kế toán.
2. **Xác định quyền:** kiểm tra user và tenant trước khi chọn record đưa vào báo cáo.
3. **Xác định schema:** thống nhất root element, namespace, version, trường bắt buộc và kiểu dữ liệu.
4. **Kiểm tra serialization:** dùng serializer để escape dữ liệu text và attribute.
5. **Kiểm tra HTTP:** xác nhận application/xml, UTF-8, nosniff và cache policy phù hợp.
6. **Kiểm tra browser:** không tham chiếu stylesheet do người dùng kiểm soát; nội dung được hiển thị hoặc tải xuống theo mục đích.
7. **Kiểm tra consumer:** hệ thống kế toán dùng parser an toàn, không cho phép external entity không cần thiết và xác minh schema.
8. **Kiểm tra dữ liệu:** bảo đảm XML không chứa token, secret hoặc trường nội bộ ngoài hợp đồng.
9. **Kiểm tra log:** chỉ ghi request ID, client, version, kích thước và trạng thái; không ghi body nhạy cảm.
10. **Kiểm thử hồi quy:** xác nhận consumer cũ và mới đọc đúng namespace, encoding và version.

Ví dụ cho thấy XML response có thể đi qua nhiều ranh giới. Producer tạo XML hợp lệ vẫn cần bảo vệ browser và consumer phía sau.

## 21. Mẫu inventory cho XML response

| Trường | Nội dung |
|---|---|
| Response ID | Mã định danh response |
| Endpoint | API hoặc SOAP operation |
| Owner | Nhóm chịu trách nhiệm |
| API/schema version | Phiên bản hợp đồng |
| Root/namespace | Root element và namespace URI |
| Serializer | Thư viện và cấu hình |
| Content-Type | MIME type và charset |
| Data classification | Mức nhạy cảm của dữ liệu |
| Authorization | Quy tắc user, tenant và field |
| Browser behavior | Render trực tiếp, attachment hoặc transform |
| Stylesheet | Nguồn XSLT nếu có |
| Downstream consumers | Hệ thống parse hoặc transform |
| Parser policy | DTD, entity, XInclude và resource limits |
| Cache/CORS | Chính sách lưu và cross-origin |
| Logging | Metadata và masking |
| Evidence/review | Kết quả kiểm thử và ngày rà soát |

Ví dụ metadata minh họa:

~~~yaml
response_id: CUSTOMER-REPORT-XML
endpoint: GET /v2/reports/customer
format: xml
schema:
  version: "2"
  root: customerReport
  namespace: urn:example:customer-report:v2
serialization:
  library: approved_xml_serializer
  encoding: UTF-8
http:
  content_type: application/xml
  charset: utf-8
  nosniff: true
browser:
  stylesheet: none
  sensitive_response: true
  cache_control: no-store
consumers:
  - accounting-integration
parser_policy:
  dtd: disabled
  external_entities: disabled
  xinclude: disabled
authorization:
  tenant_scoped: true
  field_level: enforced
logging:
  response_body: false
owner: customer-platform
review_date: "2027-05-01"
~~~

Các giá trị chỉ mang tính minh họa. Inventory thực tế cần phản ánh cấu hình, consumer và policy đã được owner xác nhận.

## 22. Những sai lầm thường gặp

**Tự ghép chuỗi XML:** dễ tạo lỗi cấu trúc hoặc injection. Dùng serializer và data model.

**Cho rằng XML well-formed là an toàn:** cú pháp hợp lệ không chứng minh dữ liệu đúng quyền hoặc parser phía nhận an toàn.

**Escape bằng replace thủ công:** có thể bỏ sót vị trí attribute, encoding và trường hợp double-escape. Để serializer xử lý.

**Dùng CDATA như sanitizer:** CDATA chỉ thay đổi cách parser xử lý một vùng text trong XML, không làm dữ liệu an toàn khi render HTML.

**Khai báo sai Content-Type hoặc charset:** browser và consumer có thể diễn giải response không nhất quán.

**Cho phép stylesheet tùy ý:** XSLT có thể transform sang HTML và tùy processor có thể truy cập tài nguyên ngoài.

**Bỏ qua parser phía nhận:** XML response thường được chuyển tiếp tới service khác; parser có thể gặp rủi ro DTD, XXE hoặc entity expansion.

**Validate XSD rồi bỏ qua authorization:** schema không kiểm tra người gọi có được phép xem record hay trường dữ liệu.

**Ghi toàn bộ XML vào log:** tạo thêm bản sao dữ liệu nhạy cảm và mở rộng phạm vi rò rỉ.

**Cache response riêng tư trong shared cache:** có thể làm lộ dữ liệu giữa người dùng hoặc tenant.

**Tin XML Signature mà không kiểm tra node được sử dụng:** chữ ký cần bao phủ đúng nội dung mà ứng dụng tiêu thụ và vẫn phải kiểm tra quyền.

## 23. Checklist rà soát XML response

- [ ] Đã kiểm kê endpoint và consumer tạo hoặc nhận XML.
- [ ] API version, schema, root element và namespace được định nghĩa.
- [ ] XML được tạo bằng serializer được duy trì.
- [ ] Dữ liệu không tin cậy được serialize như text/attribute, không ghép cấu trúc.
- [ ] Ký tự XML và Unicode được xử lý đúng.
- [ ] XML declaration, byte encoding và HTTP charset nhất quán.
- [ ] Content-Type phản ánh đúng định dạng response.
- [ ] X-Content-Type-Options được cân nhắc và cấu hình phù hợp.
- [ ] Content-Disposition phù hợp với mục đích render hoặc download.
- [ ] Browser không tải stylesheet hoặc tài nguyên ngoài không được phép.
- [ ] Nếu transform thành HTML, output được kiểm soát như browser content.
- [ ] Không phát hành DTD hoặc external entity không cần thiết.
- [ ] Parser downstream tắt external entity/DTD khi không cần và có resource limits.
- [ ] XSLT processor bị giới hạn truy cập file, mạng và extension.
- [ ] XPath dùng variable binding hoặc truy vấn an toàn.
- [ ] Namespace và phần tử trùng được xử lý không mơ hồ.
- [ ] Authorization và data minimization thực hiện trước serialization.
- [ ] Error response không tiết lộ stack trace hoặc secret.
- [ ] SOAP Fault và XML Signature được xác minh theo profile nếu có.
- [ ] Cache và CORS không làm lộ response giữa người dùng hoặc origin.
- [ ] Log chỉ lưu metadata cần thiết và masking dữ liệu nhạy cảm.
- [ ] Có contract test, schema validation và kiểm thử browser/consumer.
- [ ] Có owner, bằng chứng và lịch rà soát.

## 24. Kết luận

XML response là một dạng output có cấu trúc, thường được tiêu thụ bởi browser, API client và hệ thống tích hợp. Rủi ro có thể phát sinh ở bước chọn dữ liệu, serialization, encoding, HTTP headers, browser transform hoặc parser phía nhận. XML well-formed chỉ xác nhận cú pháp; nó không thay thế authorization, data minimization hay cấu hình parser an toàn.

Thiết kế tốt cần dùng serializer, quản lý schema và namespace, khai báo MIME type/charset chính xác, kiểm soát stylesheet và XSLT, giới hạn DTD/external entity ở parser tiêu thụ, bảo vệ cache/CORS và tránh ghi dữ liệu nhạy cảm vào log. Kiểm thử phải bao phủ cả response gốc lẫn cách browser và consumer thực sự xử lý nó.

## Thuật ngữ cần nhớ

- **XML response:** phản hồi hoặc thông điệp có cấu trúc XML.
- **Well-formed XML:** tài liệu tuân thủ cú pháp XML.
- **XML serializer:** thư viện chuyển object hoặc dữ liệu thành XML hợp lệ.
- **Escaping:** biểu diễn ký tự đặc biệt để chúng không bị hiểu là cú pháp XML.
- **Namespace:** cơ chế phân biệt tên element và attribute bằng URI.
- **XSD:** XML Schema Definition, đặc tả cấu trúc và kiểu dữ liệu XML.
- **DTD:** Document Type Definition, khai báo cấu trúc và entity của XML.
- **XXE:** XML External Entity, rủi ro parser truy xuất entity bên ngoài không an toàn.
- **Entity expansion:** mở rộng entity có thể làm tăng tài nguyên xử lý.
- **XSLT:** ngôn ngữ biến đổi tài liệu XML sang XML, HTML hoặc định dạng khác.
- **XPath:** ngôn ngữ truy vấn để chọn node trong tài liệu XML.
- **XML Signature:** cơ chế chữ ký số cho dữ liệu XML.
- **Content-Type:** HTTP header khai báo định dạng nội dung response.
- **Data minimization:** chỉ trả về dữ liệu cần thiết cho mục đích và quyền của caller.

