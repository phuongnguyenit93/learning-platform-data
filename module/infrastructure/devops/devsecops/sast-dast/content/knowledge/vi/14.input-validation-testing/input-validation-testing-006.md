# XML external entity và xử lý XML không an toàn

XML vẫn xuất hiện trong nhiều hệ thống hiện đại: SOAP, trao đổi B2B, tài liệu văn phòng, SVG, SAML, cấu hình, nguồn tin RSS/Atom và các tệp import/export. Một API chỉ nhận XML có vẻ đơn giản nhưng có thể khiến ứng dụng đọc tài nguyên ngoài ý muốn nếu **XML parser cho phép DTD, external entity hoặc tải tài nguyên phụ** mà không có ranh giới tin cậy.

**XML External Entity (XXE)** là nhóm rủi ro khi bộ xử lý XML sử dụng **tham chiếu thực thể bên ngoài** trong tài liệu không đáng tin. Hậu quả có thể gồm **đọc tệp không được phép**, **gửi request từ server sang đích ngoài chính sách (SSRF)**, **lộ dữ liệu qua kênh ngoài băng** hoặc **tiêu hao tài nguyên**. Ngoài XXE, việc xử lý XML còn có những điểm nguy hiểm riêng như **entity expansion**, **XInclude**, **XSLT external document**, **schema import**, **XPath injection**, **quyền truy cập file đầu vào** và các giới hạn bộ nhớ/CPU.

Bài thuộc chương **Kiểm thử đầu vào** của mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun hướng tới phân biệt **SAST** (phân tích tĩnh mã nguồn) với **DAST** (kiểm thử ứng dụng đang chạy), lựa chọn kỹ thuật phát hiện rủi ro, đọc và xác minh finding, giảm false positive, tích hợp **Semgrep**, **CodeQL** và **OWASP ZAP** vào CI/CD. Ở đây, trọng tâm là **nhận diện XML parser không an toàn, thiết kế phép kiểm chứng có kiểm soát và cấu hình phòng vệ ở đúng lớp**.

**Mục tiêu học tập:**

- Giải thích XML entity, DTD, external identifier, internal/external entity và quan hệ của chúng với XXE.
- Xác định **source → XML-processing sink**, kể cả khi parser bị ẩn sau framework hoặc thư viện xử lý file.
- Phân biệt **XXE, entity expansion DoS, XPath injection, XSLT/XInclude external resource access** và những rủi ro không liên quan.
- Thiết kế ca thử an toàn cho **DOCTYPE rejection**, external resource blocking, lỗi parse, giới hạn kích thước và luồng bất đồng bộ.
- Cấu hình an toàn những API Java phổ biến: **DocumentBuilderFactory, SAXParserFactory, XMLInputFactory, TransformerFactory, SchemaFactory, Validator** và **Unmarshaller**.
- Hiểu ý nghĩa finding **CodeQL java/xxe** và ZAP **XML External Entity Attack (90023)**, cùng giới hạn về OAST và độ phủ.
- Kết hợp SAST, unit/integration tests và DAST trong CI/CD, phân loại false positive, false negative và coverage gap.

> **Phạm vi an toàn:** toàn bộ thử nghiệm XML trong bài dùng tệp/chuỗi giả, endpoint staging cô lập và HTTP stub do đội kiểm thử kiểm soát. Không truy vấn file mật, metadata thật, mạng nội bộ ngoài quyền hoặc dịch vụ Internet không thuộc phạm vi cấp phép. Một ví dụ XML có external reference chỉ được dùng trong fixture test đã chặn egress.

## 1. XML parser xử lý những gì?

XML là định dạng dữ liệu có cấu trúc dạng phần tử và thuộc tính. Ví dụ một đơn hàng được đưa vào API:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<order>
  <id>order-test-001</id>
  <customerId>customer-test-A</customerId>
  <quantity>2</quantity>
</order>
~~~

Nếu ứng dụng chỉ cần lấy **id**, **customerId** và **quantity**, nó không cần XML parser truy cập Internet hoặc mở bất kỳ file nào ngoài payload đã nhận. Đây là **threat model mặc định** nên áp dụng: XML đầu vào là dữ liệu, không được cấp thêm quyền tải tài nguyên.

### 1.1. Phần khai báo DOCTYPE và DTD

XML có thể chứa **Document Type Declaration (DOCTYPE)** trỏ tới **Document Type Definition (DTD)** hoặc định nghĩa entity. Trong những hệ thống cũ, DTD mô tả cấu trúc tài liệu và entity có thể phục vụ tái sử dụng nội dung.

~~~xml
<?xml version="1.0"?>
<!DOCTYPE order [
  <!ENTITY displayLabel "SAFE_TEST_LABEL">
]>
<order>
  <label>&displayLabel;</label>
</order>
~~~

Đây là **internal entity**: nội dung **SAFE_TEST_LABEL** được viết ngay trong tài liệu. Nó giúp hiểu cơ chế thay thế entity, nhưng **không phải external entity** và không tự chứng minh XXE.

XML cũng có thể dùng external identifier:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE order [
  <!ENTITY displayLabel SYSTEM "https://xml-stub.test/fixture/label.txt">
]>
<order>
  <label>&displayLabel;</label>
</order>
~~~

Địa chỉ **xml-stub.test** là tên minh họa cho một HTTP stub nằm trong sandbox kiểm thử. Nếu parser thực sự giải tham chiếu entity này, một request có thể được gửi **từ ứng dụng server** tới stub. Đây là loại hành vi cần chặn nếu ứng dụng không có lý do nghiệp vụ để tải external entities.

**Không sử dụng mẫu có external reference đối với hệ thống hoặc endpoint chưa được phê duyệt active testing.** Tốt nhất, test xác nhận DOCTYPE bị từ chối **trước khi có bất kỳ kết nối nào**.

### 1.2. Các dạng entity cần phân biệt

| Khái niệm | Chức năng | Tác động khi xử lý dữ liệu không đáng tin |
|---|---|---|
| **Predefined entity** | **&amp;**, **&lt;**, **&gt;**, **&quot;**, **&apos;** | Cần để biểu diễn ký tự bình thường; không phải tự thân XXE |
| **Internal general entity** | Giá trị định nghĩa trong DTD nội bộ | Có thể gây **entity expansion DoS** nếu cho mở rộng quá mức |
| **External general entity** | Giá trị được lấy qua một system identifier | Có thể dẫn tới mở file hoặc request mạng ngoài dự định |
| **External parameter entity** | Entity dùng trong cấu trúc DTD, có thể trỏ tới tài nguyên bên ngoài | Có thể được xử lý ngay khi parser đọc DTD, trước phần body chính |
| **External DTD** | DTD được tải bằng URL/tệp | Có thể tạo network/file access dù body không tham chiếu general entity |
| **XInclude** | Cơ chế chèn nội dung qua include | Có thể tải tài nguyên **độc lập** với việc xử lý DTD |
| **XSLT import/include/document** | Tải stylesheet hoặc tài liệu phụ trong biến đổi | Cần policy riêng ở Transformer/URIResolver |
| **XSD include/import** | Tải schema/tài nguyên phụ khi validate | Cần cấu hình SchemaFactory/Validator |

**Một quyết định “đã tắt external general entities” chưa đủ** nếu parser vẫn tải external parameter entities, DTD hoặc schema/stylesheet từ mạng. Phòng vệ phải phù hợp với **tất cả bước thực sự xử lý XML**.

## 2. XXE khác những lỗi XML lân cận thế nào?

### 2.1. XXE: giải tham chiếu bên ngoài

XXE liên quan tới **external resource** được parser truy xuất từ XML đầu vào chưa đáng tin. Một tình huống có rủi ro thường có:

1. Một nguồn XML do caller hoặc hệ thống bên ngoài chi phối.
2. Parser hoặc thành phần XML pipeline cho phép external entity/external DTD.
3. Parser đọc external reference tại một thời điểm xử lý.
4. Đích truy cập/giá trị trả về tạo tác động vượt quyền của người gửi XML.

Dữ liệu bên ngoài có thể được đưa vào DOM, giá trị thuộc tính hoặc luồng biến đổi, hoặc chỉ thể hiện qua một request outbound mà người kiểm thử có thể quan sát bằng **HTTP stub/egress log**.

### 2.2. Entity expansion DoS: có thể không cần truy cập mạng

Một số tài liệu XML dùng nhiều lớp internal entities khiến số ký tự được mở rộng tăng cực nhanh. Vấn đề ở đây là **CPU, memory và giới hạn mở rộng entity**, ngay cả khi parser không tải bất kỳ URL nào. Vì vậy:

- Từ chối DTD khi nghiệp vụ không cần.
- Đặt giới hạn kích thước XML, số entity, độ sâu, số lần mở rộng và thời gian xử lý theo parser/provider.
- Không xem việc chặn network là đủ chống **XML Entity Expansion (XEE)**.

Bài này không tạo payload khuếch đại tài nguyên. Có thể kiểm các giới hạn bằng fixture nhỏ, giới hạn thời gian và memory trong CI.

### 2.3. XPath injection: vấn đề ở câu truy vấn, không phải entity resolution

Giả sử ứng dụng ghép dữ liệu chưa tin cậy vào biểu thức XPath:

~~~java
String query = "//account[name='" + userName + "']";
String result = xpath.evaluate(query, document);
~~~

Rủi ro ở đây là **dữ liệu có thể thay đổi cú pháp biểu thức XPath**. Nó **khác XXE**, dù cùng sử dụng thư viện XML. Cần kiểm cách xây XPath, sử dụng tham số/biến hoặc ánh xạ selector đúng ngữ cảnh; khóa DTD không tự sửa XPath injection.

### 2.4. XML schema validation không phải “chống XXE”

XML có thể **hợp lệ theo XSD** nhưng parser hoặc validator vẫn tải external DTD/schema ngoài chính sách. Ngược lại, một tài liệu không hợp XSD có thể bị từ chối trước một số xử lý. Cần phân biệt:

- **Schema validation:** cấu trúc, kiểu và ràng buộc dữ liệu.
- **External resource controls:** parser có được đọc file, URL, external DTD/schema/stylesheet hay không.
- **Business validation:** giá trị có đúng quy tắc nghiệp vụ và quyền thao tác hay không.

**@Valid** trong Java/Spring không mặc định cấu hình an toàn **DocumentBuilderFactory** hoặc **XMLInputFactory**.

## 3. Các bề mặt đầu vào XML trong ứng dụng thật

| Nguồn | Ví dụ | Parser có thể nằm ở đâu? |
|---|---|---|
| API trực tiếp | POST **Content-Type: application/xml** | Controller, message converter, XML library |
| SOAP | SOAP Envelope chứa dữ liệu XML | SOAP runtime trước khi service method chạy |
| Tải tệp | XML, SVG, sitemap, RSS, Atom | Upload processor, importer, image/document library |
| Văn phòng | OOXML (DOCX/XLSX/PPTX) hoặc định dạng đóng gói XML | Parser thư viện bên thứ ba |
| SAML | XML assertion, metadata | Identity middleware hoặc SAML library |
| Job nền | XML từ queue, SFTP hoặc object storage | Worker parser và batch ETL |
| Database/cache | XML đã lưu từ trước | Second-order XXE khi worker đọc lại |
| XSLT/XSD | Stylesheet hoặc schema tùy chọn | TransformerFactory, SchemaFactory |
| XML-to-JSON bridge | Gateway nhận XML rồi chuyển định dạng | API gateway hoặc adapter |
| XML config | Tệp cấu hình được tải tại runtime | Framework bootstrap và plugin |

Một endpoint có thể nhận **JSON** nhưng thư viện ở dưới **tạo và parse XML** từ trường nội dung. Do đó, chỉ tìm **Content-Type: application/xml** là chưa đủ để đánh giá bề mặt.

### 3.1. Khi nào không nên gọi là XXE?

- Ứng dụng chỉ **lưu XML như chuỗi** và chưa hề parse hoặc chuyển đổi bằng bộ xử lý XML.
- Trình duyệt tải XML và xử lý hoàn toàn phía client, trong khi backend không có parser liên quan — cần threat model riêng cho client.
- Dữ liệu lỗi do **XPath injection**, không có external entity.
- Parser từ chối toàn bộ DOCTYPE trước mọi bước tải resource và không có đường XML processing khác.
- Response chứa **&amp;** hoặc **&lt;** — đó là XML escaping bình thường.

Nhưng nếu không thấy parser trong controller, **đừng vội coi XML không được parse**: framework và thư viện nhập tệp có thể xử lý ở tầng khác.

## 4. Phân tích theo source → parser → external resource

Trong SAST, cần xác định **đường dữ liệu**; trong DAST, cần xác minh **hành vi runtime**.

~~~mermaid
flowchart LR
    A["Source: HTTP/XML upload/queue"] --> B["Parse / converter / wrapper"]
    B --> C{"DTD, entity, include, external access?"}
    C -- "Đã chặn đúng" --> D["Chỉ dữ liệu XML nội bộ"]
    C -- "Cho phép hoặc chưa rõ" --> E["Parser / resolver / transformer"]
    E --> F["External file hoặc network resource"]
    F --> G["Đọc file, SSRF, rò rỉ hoặc side effect"]
    D --> H["Schema + business validation"]
~~~

**Các câu hỏi khi đọc finding:**

1. XML có thực sự chịu ảnh hưởng của user, đối tác hoặc file chưa tin cậy?
2. Source đi qua những helper hoặc message converter nào?
3. Dùng parser API nào: **DOM, SAX, StAX, JAXB, JDOM, dom4j, XSLT, XSD**?
4. Cấu hình tắt DTD/entity nằm **trước khi tạo parser/reader** hay không?
5. Có parser hoặc resolver thứ hai sau bước đã được bảo vệ không?
6. Parser đọc từ **InputStream đã giới hạn** hay nhận **String systemId/URL** để tự mở file/mạng?
7. Có validation, transformation hoặc include sau parse tạo lần truy cập ngoài khác không?
8. Bằng chứng runtime cho thấy không có request outbound hoặc mở file trái phép chưa?
9. Có thể thiếu source/sink model trong scanner không?
10. Runtime JDK, provider XML và cờ cấu hình có đúng với build phát hành không?

**Taint path không tự chứng minh khai thác được**, nhưng có thể chỉ ra đúng vị trí cần kiểm cấu hình parser và điều kiện luồng.

## 5. Các tác động cần hiểu mà không thử trên hệ thống thật

### 5.1. Đọc file không được phép

Một XML parser có quyền truy cập tài nguyên cục bộ có thể giải tham chiếu tới file hoặc resource mà caller không có quyền trực tiếp. Khi dữ liệu được đưa vào response hoặc log, sự khác biệt về quyền có thể tạo rủi ro.

**Phương pháp kiểm chứng:** dùng **fixture file vô hại** và parser unit test trong sandbox; không thử đọc file hệ điều hành, secret hoặc credential thật.

### 5.2. SSRF qua XML parser

Khi external reference được tải qua HTTP/HTTPS, request phát sinh **từ server**. Nó có thể chạm dịch vụ mà trình duyệt test không thấy được.

**Phương pháp kiểm chứng:** dùng **HTTP stub do đội kiểm thử kiểm soát** và chặn egress tới mọi đích ngoài sandbox; kiểm stub có nhận request hay không. Không sử dụng metadata endpoint của cloud hoặc mạng nội bộ thực.

### 5.3. Blind hoặc out-of-band XXE

Một endpoint có thể xử lý XML mà không trả dữ liệu entity trong response. Khi đó request/response inbound có thể hoàn toàn bình thường, dù parser đã gửi outbound request. Đây là lý do các phép kiểm **OAST** (out-of-band application security testing) thường được dùng trong môi trường kiểm thử được cấp phép.

**Không có callback chưa chắc an toàn**: service có thể chặn egress, resolver không dùng HTTP, callback không hoạt động, hoặc luồng code chưa được kích hoạt. Phải đọc code và server/egress logs.

### 5.4. DoS hoặc suy giảm chất lượng dịch vụ

Ngoài entity expansion, tài liệu XML quá lớn, độ sâu quá cao, quá nhiều thuộc tính, XSLT xử lý phức tạp hoặc schema validation không giới hạn có thể gây tải CPU/memory.

Trong CI, chỉ sử dụng **tệp nhỏ, giới hạn** để xác nhận policy và fail-fast; không sinh tài liệu bùng nổ tài nguyên trên staging hoặc production.

## 6. Môi trường kiểm chứng an toàn

Một bài test XML/XXE cần thiết kế **trước khi gửi request**. Tối thiểu có:

- **Ứng dụng giả hoặc staging cô lập** với API test, không có dữ liệu khách hàng.
- **HTTP stub** làm đích duy nhất có thể được giải tham chiếu nếu parser mắc lỗi.
- **Egress firewall** chặn DNS/IP/port ngoài mạng thử nghiệm.
- **Tệp XML hợp lệ** và một số fixture không hợp lệ/DTD.
- **Tài khoản test** với quyền truy cập endpoint được phê duyệt.
- **Log parser, outbound HTTP, và kết quả API** có correlation ID.
- **Rate limit, timeout, memory limit và rollback/reset** nếu cần.
- Quy tắc không ghi token, nội dung nhạy cảm vào report/HAR.

~~~mermaid
flowchart LR
    T["Unit/DAST test client"] --> A["Spring XML endpoint test"]
    A --> P{"Parser hardened?"}
    P -- "Có" --> R["Reject DOCTYPE hoặc parse dữ liệu hợp lệ"]
    P -- "Không" --> X["Có thể thử tải external resource"]
    X --> S["HTTP stub trong mạng test"]
    N["Egress policy"] -. "Chặn mọi đích ngoài sandbox" .-> A
    S --> E["Log số outbound requests"]
    R --> E
~~~

**Mục đích của HTTP stub là quan sát hành vi**, không thu dữ liệu nhạy cảm. Nếu test cấu hình đúng, **stub phải nhận 0 request** với XML chứa external reference đã được từ chối.

### 6.1. Đừng chỉ dựa vào status code

- API trả **400** có thể do XML sai cú pháp, thiếu header hoặc controller validation, chứ chưa chắc DTD bị chặn.
- API trả **200** không tự chứng minh parser đã tải external entity; có thể entity bị bỏ qua.
- API trả **500** không tự chứng minh XXE thành công; có thể là lỗi config hoặc exception.
- **Không có outbound request trong browser proxy** không đủ vì request từ backend không nhất thiết đi qua ZAP phía trình duyệt.

**Thu ít nhất hai lớp bằng chứng:** response/error **và** log parser/network của môi trường thử nghiệm.

## 7. Ma trận kiểm thử XML tối thiểu

Giả sử endpoint giả lập **POST /api/import/orders** nhận XML không đáng tin, nghiệp vụ chỉ cần các trường đơn hàng, hoàn toàn **không cần DTD**.

| Ca test | Input | Mong đợi | Bằng chứng cần thu |
|---|---|---|---|
| XML hợp lệ cơ bản | Order fixture không DOCTYPE | Được xử lý theo nghiệp vụ | Status, record test, parse result |
| XML không đóng tag | Cấu trúc sai | Từ chối có kiểm soát | 4xx theo contract, không có side effect |
| Không đúng schema | Thiếu quantity hoặc sai kiểu | Từ chối ở validation | Không lưu đơn không hợp lệ |
| Internal DOCTYPE nhỏ | Có internal entity vô hại | Từ chối DOCTYPE | Error cho DTD, không thay bằng entity |
| External reference tới stub | Entity SYSTEM trỏ stub test | Từ chối trước resolve | Stub nhận **0 request** |
| External DTD | DOCTYPE trỏ stub test | Từ chối trước tải DTD | Stub nhận **0 request** |
| XInclude | Phần tử include trỏ stub test | Không được tải nếu không dùng XInclude | Stub nhận **0 request** |
| XML quá kích thước | File lớn hơn giới hạn đã định, trong mức test an toàn | Từ chối sớm | Không cạn RAM; quota có hiệu lực |
| XML quá sâu (nhỏ) | Nested tags vượt giới hạn ứng dụng | Từ chối theo policy | Timeout/memory giới hạn; không có crash |
| Content-Type khác | JSON/text với XML body | Xử lý theo hợp đồng, không parse mơ hồ | Status và parser path được xác định |
| Auth role không hợp lệ | XML hợp lệ với user thiếu quyền | Từ chối trước side effect | Không tạo đơn |
| Queue/worker XML | Nội dung từ message giả | Cùng policy parser như HTTP | Worker không outbound trái quyền |

**Không cần gửi payload khuếch đại tài nguyên** hoặc truy cập file nhạy cảm để xác minh những đặc tính bảo vệ cơ bản.

### 7.1. Mẫu request cơ sở

~~~http
POST /api/import/orders HTTP/1.1
Host: xml-api.staging.example.test
Content-Type: application/xml; charset=UTF-8
Authorization: Bearer [TEST_TOKEN]
X-Request-ID: xxe-safe-001

<?xml version="1.0"?>
<order>
  <id>order-test-001</id>
  <quantity>2</quantity>
</order>
~~~

Đây là **request hợp lệ** để kiểm baseline. Tài khoản và token là giả; không chép token thật vào ví dụ hoặc báo cáo.

### 7.2. Mẫu thử DOCTYPE vô hại

~~~http
POST /api/import/orders HTTP/1.1
Host: xml-api.staging.example.test
Content-Type: application/xml; charset=UTF-8
Authorization: Bearer [TEST_TOKEN]
X-Request-ID: xxe-safe-002

<?xml version="1.0"?>
<!DOCTYPE order [
  <!ENTITY marker "SAFE_FIXTURE_ONLY">
]>
<order>
  <id>&marker;</id>
  <quantity>2</quantity>
</order>
~~~

**Đối với ứng dụng không cần DTD**, kỳ vọng là parser **từ chối DOCTYPE**, kể cả entity nội bộ vô hại. Cách kiểm này không tạo request mạng, phù hợp làm **regression test đầu tiên** trước khi cân nhắc external-reference test trong sandbox.

### 7.3. Mẫu kiểm external reference chỉ dành cho sandbox

~~~xml
<?xml version="1.0"?>
<!DOCTYPE order [
  <!ENTITY probe SYSTEM "https://xml-stub.test/fixtures/marker.txt">
]>
<order>
  <id>&probe;</id>
  <quantity>2</quantity>
</order>
~~~

**Không sử dụng mẫu này ngoài môi trường mà đội kiểm thử sở hữu HTTP stub, DNS và egress.** Với parser hardened đúng yêu cầu, document bị từ chối hoặc external resource bị vô hiệu hóa **trước khi gửi request**, stub nhận **0**. Nếu stub nhận request, cần ghi finding **external resource resolution occurred** và xem data flow để xác định tác động, không cần nâng thử nghiệm sang file nhạy cảm hay hệ thống khác.

## 8. Ví dụ Java không an toàn: parse input với cấu hình mặc định

Đoạn sau minh họa **mẫu cần review**, không phải kết luận rằng mọi JDK/provider mặc định đều có cùng hành vi XXE:

~~~java
import java.io.InputStream;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

class XmlImportService {
    Document importOrder(InputStream untrusted) throws Exception {
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        return factory.newDocumentBuilder().parse(untrusted);
    }
}
~~~

Vấn đề là code **không khẳng định được DTD/external access bị cấm** trước khi xử lý XML chưa đáng tin. Hành vi mặc định thay đổi theo JDK, XML provider, framework và cấu hình triển khai. Khi review, phải xác định parser implementation thực và chính sách của từng giai đoạn XML processing.

**Không xem kiểm định dạng ở controller là biện pháp chặn XXE** nếu bên dưới vẫn gọi parser có quyền giải tham chiếu entity.

### 8.1. Vì sao thay parse(String) bằng parse(InputStream) vẫn chưa đủ?

Một API parser nhận **String** có thể diễn giải nó như **system ID/file path/URL** để tự mở tài nguyên; bản thân việc truyền đường dẫn chưa đáng tin vào parser tạo rủi ro khác. Truyền **InputStream do ứng dụng đã mở và giới hạn** giúp quản lý tài nguyên đầu vào chính, **nhưng không tự cấm external entity** trong nội dung XML. Cần thực hiện **cả hai biện pháp**.

## 9. Hardening DOM: DocumentBuilderFactory

Với Java/JAXP hiện đại, **phương án ưu tiên là từ chối DOCTYPE** khi ứng dụng không cần DTD. Ví dụ dùng JDK 9+ và bộ xử lý JAXP của JDK:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public final class SafeDomXml {
    private SafeDomXml() {}

    public static Document parse(InputStream untrustedXml) throws Exception {
        // JDK 9+: ưu tiên built-in provider khi phù hợp với ứng dụng.
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newDefaultInstance();

        // Chặn DTD trước khi tạo DocumentBuilder.
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true
        );

        // Giới hạn xử lý; không dùng một mình để chặn external access.
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        // Ngăn truy cập bên ngoài ở các giai đoạn tương ứng.
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        factory.setXIncludeAware(false);
        // Giúp kiểm soát cách biểu diễn entity trong DOM;
        // KHÔNG phải cơ chế chống XXE chính.
        factory.setExpandEntityReferences(false);

        DocumentBuilder builder = factory.newDocumentBuilder();
        return builder.parse(untrustedXml);
    }
}
~~~

**Điều kiện của ví dụ:**

- **InputStream** phải đến từ nguồn có giới hạn kích thước; quản lý đóng stream trong tầng gọi.
- **newDefaultInstance()** dùng JDK 9 trở lên; với Java 8 hoặc parser provider khác, dùng API tương ứng và xác nhận feature thực sự được hỗ trợ.
- Không được catch lỗi **ParserConfigurationException** hoặc lỗi setFeature/setAttribute rồi **tiếp tục parse bằng parser chưa được harden**. Nếu một security feature cần thiết không được hỗ trợ, ứng dụng nên **fail closed** hoặc chọn provider khác.
- **FEATURE_SECURE_PROCESSING** giúp giới hạn một số hoạt động, **không thay thế** cấu hình external-access.
- **setExpandEntityReferences(false)** ảnh hưởng representation/expansion trong DOM, **không phải bằng chứng parser không tải tài nguyên bên ngoài**.
- Đặt cấu hình trước **newDocumentBuilder()**; không sửa factory sau khi parser đã tạo rồi suy rằng parser cũ được bảo vệ.
- Nếu có **JAXB, XSLT, schema validation** hoặc parser khác ở bước sau, phải harden riêng từng thành phần.

### 9.1. Không bỏ qua lỗi cấu hình

Phản ví dụ:

~~~java
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
} catch (Exception ignored) {
    // Không làm như vậy rồi tiếp tục parse!
}
return factory.newDocumentBuilder().parse(untrustedXml);
~~~

Nếu parser không hiểu feature, code trên **tiếp tục chạy với chính sách chưa chắc an toàn**. Nguyên tắc: **bảo vệ không cấu hình được thì không xử lý XML chưa tin cậy**.

### 9.2. Hạn chế kích thước trước parse

Nếu controller đọc toàn bộ request body thành một mảng byte rồi mới kiểm **bytes.length**, thì ứng dụng **đã tiêu tốn bộ nhớ trước khi kiểm**. Bảo vệ cần ở nhiều lớp:

- Giới hạn Content-Length/request body tại reverse proxy/server.
- Nếu stream trực tiếp, dùng cơ chế đọc giới hạn số byte **trước khi chuyển cho parser**.
- Đặt timeout, entity/attribute/depth limits theo provider.
- Giới hạn kích thước tài liệu sau giải nén (đối với tệp archive hoặc nén).
- Cấu hình pool/bộ nhớ, giám sát và chính sách từ chối khi vượt quota.

Không dựa vào Content-Length phía client như nguồn sự thật tuyệt đối; cần giới hạn thực ở lớp nhận/đọc.

## 10. SAX, StAX và các parser khác

### 10.1. SAXParserFactory / XMLReader

SAX là mô hình đọc theo sự kiện. Đối với XML chưa tin cậy, từ chối DOCTYPE trên factory trước khi tạo reader:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.InputSource;
import org.xml.sax.XMLReader;
import org.xml.sax.helpers.DefaultHandler;

final class SafeSaxXml {
    static void parse(InputStream input, DefaultHandler handler)
            throws Exception {
        SAXParserFactory factory =
                SAXParserFactory.newDefaultInstance();
        factory.setNamespaceAware(true);
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true
        );
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        XMLReader reader = factory.newSAXParser().getXMLReader();
        reader.setContentHandler(handler);
        reader.parse(new InputSource(input));
    }
}
~~~

**Lưu ý:** Nếu ứng dụng thay reader hoặc xử lý thông qua một helper khác, kiểm cấu hình thực sự áp dụng cho reader đang parse. Khi không thể cấm DTD hoàn toàn, cần tắt **external general entities**, **external parameter entities** và **external DTD loading** bằng feature phù hợp; cài resolver từ chối những external references không được duyệt.

### 10.2. XMLInputFactory (StAX)

StAX đọc XML theo luồng; dùng hai thuộc tính có ý nghĩa khác nhau và một resolver fail closed:

~~~java
import java.io.InputStream;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

final class SafeStaxXml {
    static XMLStreamReader open(InputStream input)
            throws XMLStreamException {
        XMLInputFactory factory = XMLInputFactory.newDefaultFactory();

        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
                false
        );

        factory.setXMLResolver((publicId, systemId, baseURI, namespace) -> {
            throw new XMLStreamException(
                    "External XML references are disabled");
        });

        return factory.createXMLStreamReader(input);
    }
}
~~~

**Điểm quan trọng:** Tắt DTD processing trong StAX có thể khiến DOCTYPE không được xử lý, **không nhất thiết parser ném lỗi ngay khi gặp DOCTYPE**. Vì thế bài test nên kiểm **không external resource access**, không áp một status code “phải 400” cho mọi provider nếu hợp đồng nghiệp vụ không quy định reject.

StAX **không dùng FEATURE_SECURE_PROCESSING theo cùng cách DOM/SAX**. Khi DTD thật sự phải dùng, cần xem giới hạn processing của provider và chính sách resolver chi tiết.

### 10.3. So sánh DOM, SAX, StAX

| API | Cách hoạt động | Bảo vệ quan trọng |
|---|---|---|
| **DOM** | Dựng cây toàn bộ XML trong bộ nhớ | Cấm DOCTYPE, external access, XInclude; giới hạn kích thước |
| **SAX** | Bắn sự kiện khi đọc | Cấm DOCTYPE và external entity, reader/resolver đúng |
| **StAX** | Ứng dụng chủ động đọc stream events | SUPPORT_DTD=false, IS_SUPPORTING_EXTERNAL_ENTITIES=false, resolver chặn |
| **JAXB Unmarshaller** | Bind XML thành object Java | Dùng hardened parser/reader làm đầu vào, không tin mỗi annotation |
| **JDOM/dom4j** | Các parser thư viện khác | Kiểm API bảo mật/provider/version tương ứng |
| **XML parser trong dependency** | Có thể ẩn ở upload, SOAP, SAML, office/XML | Kiểm thư viện và đường dữ liệu thật |

**Không có một cấu hình static toàn cục nào bảo đảm mọi XML parser của dự án đều an toàn.** Mỗi tầng và mỗi thư viện phải được xác nhận.

## 11. XSLT, XSD, XInclude và JAXB: những đường tải tài nguyên phụ

Khóa external entities ở DOM không có nghĩa Transformer hoặc SchemaFactory không thể tải tài nguyên khác. Một pipeline có thể là:

~~~text
HTTP XML → DOM parser → schema validation → XSLT transform → JAXB → database
~~~

Mỗi bước có thể có chính sách external resource và các giới hạn khác nhau.

### 11.1. TransformerFactory và XSLT

**XSLT import/include/document()** có thể truy xuất stylesheet hoặc tài liệu bên ngoài, độc lập với external entity trong XML đầu vào.

Khi ứng dụng dùng **stylesheet do server sở hữu**, không cần tải thêm tài nguyên ngoài:

~~~java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.TransformerException;

final class SafeXslt {
    static TransformerFactory createFactory() throws Exception {
        TransformerFactory factory =
                TransformerFactory.newDefaultInstance();

        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

        factory.setURIResolver((href, base) -> {
            throw new TransformerException(
                    "External XSLT resources are disabled");
        });
        return factory;
    }
}
~~~

**Không cho người dùng tải lên XSLT và thực thi như chương trình biến đổi tùy ý** chỉ vì đã tắt external access. XSLT còn có các khả năng xử lý và extension functions phụ thuộc provider; ưu tiên stylesheet tin cậy, policy rõ, giới hạn tài nguyên.

### 11.2. SchemaFactory và Validator

XSD có thể dùng **include/import**; schema/validator có thể cố tải tài nguyên phụ từ URL. Cần:

- Chỉ dùng **schema được chủ ứng dụng phê duyệt**, ưu tiên local artifact.
- Đặt **ACCESS_EXTERNAL_DTD** và **ACCESS_EXTERNAL_SCHEMA** thành chuỗi rỗng trên **SchemaFactory** và khi cần trên **Validator**.
- Sử dụng **FEATURE_SECURE_PROCESSING** và giới hạn provider phù hợp.
- Nếu nghiệp vụ cần external references, dùng **XML Catalog** hoặc **LSResourceResolver có allowlist chính xác**, chặn resource khác.
- Không dựa vào URI scheme **https** làm allowlist host/tài nguyên cụ thể.
- Không trả **null** từ resolver cho reference bị cấm khi API cho phép cơ chế fallback tải mặc định.

### 11.3. XInclude

XInclude cho phép chèn nội dung ở cấp xử lý XML. Khi không cần, giữ **XInclude disabled**. Cấu hình tắt DTD **không tự ngăn mọi đường XInclude**, vì đó là cơ chế khác.

### 11.4. JAXB Unmarshaller

Một lời gọi **Unmarshaller.unmarshal(...)** có thể dùng parser do thư viện tạo hoặc provider lựa chọn. Với input chưa tin cậy, cân nhắc truyền **hardened XMLStreamReader** hoặc **SAXSource với XMLReader đã kiểm soát** theo API/JAXB implementation tương ứng. Không gắn nhãn “an toàn” cho toàn bộ JAXB chỉ vì code không gọi DocumentBuilderFactory trực tiếp.

### 11.5. Đầu vào tài nguyên ban đầu cũng cần policy

Nếu API nhận một **String systemId, URL hoặc file path** và tự đọc tài nguyên đó, việc tắt entity resolution **không tự cấm quyền truy cập ban đầu**. Dùng stream đã được server mở theo allowlist và giới hạn. Tránh biến URL do người dùng chọn thành quyền mở file/network.

## 12. Kiểm chứng bằng unit và integration tests có thể lặp lại

Một bộ test tốt chứng minh **parser không resolve external resource**, chứ không chỉ “không có exception”. Dùng hai loại fixture:

1. XML hợp lệ không DOCTYPE: **phải parse thành công**.
2. XML có DOCTYPE/internal entity: **phải bị từ chối** đối với ứng dụng không cần DTD.

Sau đó, ở sandbox cho phép, thêm fixture external reference trỏ HTTP stub để xác minh **0 outbound requests**.

### 12.1. JUnit 5 minh họa cho DOM hardening

Ví dụ sử dụng hàm **SafeDomXml.parse(InputStream)** ở mục 9:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class SafeDomXmlTest {
    private ByteArrayInputStream xml(String value) {
        return new ByteArrayInputStream(
                value.getBytes(StandardCharsets.UTF_8));
    }

    @Test
    void acceptsOrdinaryXml() throws Exception {
        String safe = "<order><id>order-test-001</id></order>";
        assertEquals("order",
                SafeDomXml.parse(xml(safe))
                        .getDocumentElement().getTagName());
    }

    @Test
    void rejectsDoctypeEvenWhenEntityIsHarmless() {
        String withDoctype =
                "<!DOCTYPE order ["
              + "<!ENTITY marker 'SAFE_FIXTURE'>"
              + "]>"
              + "<order><id>&marker;</id></order>";

        assertThrows(Exception.class,
                () -> SafeDomXml.parse(xml(withDoctype)));
    }
}
~~~

**Giới hạn của test:** **assertThrows(Exception.class)** minh họa “parser không chấp nhận tài liệu” nhưng chưa đủ phân biệt nguyên nhân. Test production nên assert **exception type/message/diagnostic ổn định của provider** để chắc lỗi do DOCTYPE bị cấm, không phải một lỗi ngẫu nhiên khác. Có thể dùng error handler hoặc test wrapper trả mã lỗi nghiệp vụ có kiểm soát.

### 12.2. Test external-reference bằng HTTP stub

Trong sandbox, chỉ sử dụng một host/IP/port do đội kiểm thử sở hữu. Kịch bản:

1. Reset bộ đếm request của HTTP stub về **0**.
2. Gửi XML fixture có **SYSTEM** tham chiếu **stub/fixture/marker**.
3. Gọi parser/server nhập XML.
4. Kiểm parser từ chối hoặc không resolve entity theo chính sách.
5. Kiểm stub **không nhận request nào**.
6. Kiểm egress log **không có kết nối trái policy**.
7. Ghi commit, JDK, XML provider, test ID và kết quả.

Tình huống DOCTYPE bị reject mà vẫn có request tới stub cần được điều tra ngay, vì ranh giới có thể đang nằm **sau** bước tải tài nguyên.

### 12.3. Test giới hạn tài nguyên

Không cần tạo “billion laughs” hoặc dữ liệu nổ kích thước. Dùng fixture nhỏ vượt giới hạn ứng dụng một cách an toàn:

- Kích thước byte lớn hơn ngưỡng test vài byte.
- Độ sâu phần tử vượt ngưỡng thiết kế.
- Danh sách phần tử/thuộc tính vượt một giới hạn nhỏ.
- Tài liệu lỗi/truncated stream.
- Input nén trong sandbox với uncompressed-size limit kiểm chứng.

Mục tiêu là chứng minh **rejection đúng, fail fast, không side effect**, không tìm cách làm cạn tài nguyên thực tế.

## 13. DAST với OWASP ZAP: XXE scanner làm gì?

ZAP có quy tắc **XML External Entity Attack**, **Alert ID 90023**, thuộc nhóm **Active Scan Rules**. Quy tắc này thử phát hiện khả năng xử lý external entity ở endpoint có XML. Theo tài liệu ZAP, rule **phụ thuộc OAST add-on có sẵn/hoạt động**, và nên xác nhận callback service thực sự có thể nhận kết nối từ hệ thống test.

**Điều này có những hệ quả quan trọng:**

- **ZAP Baseline Scan** chỉ spider và passive scanning, nên **không tự chạy rule active 90023**.
- **ZAP Full Scan/active scan** có thể chạy rule XXE nếu add-on, policy và target phù hợp, nhưng cần permission để thử input XML.
- Nếu **OAST add-on không sẵn sàng hoặc không được cấu hình**, rule XXE có thể **không chạy**.
- Nếu ứng dụng không thể kết nối callback do egress policy, có thể **không thấy callback** dù code parser chưa chắc hardened.
- Có endpoint không được crawler khám phá hoặc không có XML body hợp lệ thì rule không thể kiểm đúng đường đi.
- **Alert 90023** là tín hiệu cần triage; không nên tự suy dữ liệu mật đã bị đọc hoặc hệ thống đã bị khai thác.

### 13.1. Cấu hình ZAP an toàn cho XXE testing

Trước khi cho phép thử rule XML:

1. Xác nhận **host/path/method** và loại request XML được cấp quyền.
2. Dùng **staging cô lập** và identity/role test; không quét production.
3. Bảo đảm crawler/API import/test dẫn đến đúng **XML endpoint**.
4. Chuẩn bị **request XML baseline hợp lệ** và data fixture.
5. Dùng **OAST callback/stub do tổ chức kiểm soát**, không chuyển dữ liệu nhạy cảm.
6. Chỉ bật rule active XXE trong policy khi đã duyệt.
7. Giới hạn request rate, scan duration, concurrency và replay.
8. Theo dõi **outbound DNS/HTTP** từ server để có bằng chứng ngoài inbound ZAP.
9. Từ chối mọi redirect/host ngoài scope và chặn egress đến mạng không được phép.
10. Lưu report đã che cookie/token, correlation ID và trạng thái scanner/OAST.

**Không cần mở quyền truy cập từ staging tới Internet rộng** chỉ để “cho OAST chạy”. Nếu môi trường không cho callback ra ngoài, dùng **HTTP stub trong mạng test** và integration test tự quản lý, rồi ghi giới hạn của scan ZAP.

### 13.2. Cách đọc kết quả

| Kết quả | Ý nghĩa có thể | Cần kiểm thêm |
|---|---|---|
| Parser từ chối DOCTYPE, stub 0 request | Bằng chứng mạnh cho yêu cầu không DTD tại luồng này | Những parser/entry point khác |
| ZAP 90023 có callback từ staging | Có external resource access trên đường test | Kiểm cấu hình, impact; không tự thử dữ liệu nhạy cảm |
| ZAP không có alert nhưng OAST hỏng | **INCOMPLETE** | Sửa điều kiện quét, không cho PASS |
| API trả 400 với XML chứa DTD | Có thể do chính sách DTD hoặc XML parser lỗi | Log và unit test |
| API trả 200 nhưng stub 0 request | Chưa thấy external access | Có thể entity bị bỏ qua; đọc code/provider |
| Server trả 500 với XML | Có lỗi xử lý input | Không tự kết luận XXE; cần log |
| ZAP không thấy endpoint | Coverage gap / auth gap | Import spec hoặc test workflow hợp lệ |
| XXE bị chặn bởi egress | Network defense hoạt động trong môi trường test | Code parser có thể vẫn cấu hình chưa an toàn |

### 13.3. Vì sao không dùng active scan không kiểm soát?

Active scan gửi request biến đổi có thể chạm API cập nhật/nhập tệp, tạo job mới hoặc gây tải trên parser. Các thử nghiệm OAST ngoài phạm vi có thể vô tình tiếp cận hạ tầng khác. Chỉ dùng trong chương trình kiểm thử được phê duyệt; nếu muốn kiểm nhanh chất lượng cấu hình, **unit test DOCTYPE rejection** và **SAST review** là lựa chọn ít tác động hơn.

## 14. Semgrep và CodeQL giúp phát hiện gì?

### 14.1. CodeQL java/xxe

CodeQL có truy vấn **java/xxe — Resolving XML external entity in user-controlled data**. Đây là **path-problem**: truy vấn cố gắng theo luồng XML từ nguồn không tin cậy tới API parse có cấu hình XXE yếu hoặc thiếu biện pháp tương ứng.

Khi xem alert:

- Xác nhận source XML và parser sink thật sự.
- Xem **đã cấm DOCTYPE/external access trước parse** hay chưa.
- Xác định JDK, XML provider và framework có dùng factory riêng không.
- Kiểm parser có ở **bước schema/XSLT/JAXB** khác không.
- Tìm guard ở helper, cấu hình bootstrap hoặc XMLResolver có thể bị query bỏ sót.
- Xem query version và scan/extraction scope.
- Lưu path và line source–sink cho triage.

Một CodeQL path **không phải bằng chứng parser đã truy cập file bí mật trong runtime**. Nhưng một cảnh báo có cơ sở đòi hỏi kiểm cấu hình và test regression, không được bác bỏ chỉ vì ZAP Baseline không báo.

### 14.2. Semgrep rule bước đầu để kiểm kê nơi tạo DOM parser

Ví dụ **rule tìm điểm cần review**, không phải detector khẳng định mọi điểm là XXE:

~~~yaml
rules:
  - id: java-xml-dom-factory-review
    languages: [java]
    severity: INFO
    message: >
      Review whether this XML factory forbids DTD, external entities,
      schema access and XInclude before parsing untrusted input.
    pattern-either:
      - pattern: DocumentBuilderFactory.newInstance()
      - pattern: DocumentBuilderFactory.newDefaultInstance()
~~~

Rule này **sẽ báo cả nơi đã harden đúng**, vì nó chỉ tìm cú pháp tạo factory. Ý nghĩa là **kiểm kê** các chỗ XML được xử lý, không tự gắn lỗ hổng. Để chính xác hơn, có thể dùng Semgrep ruleset chính thức về XXE hoặc custom taint rule cho luồng nhận XML tới parser sink, kèm test dương tính/âm tính.

### 14.3. Quy tắc Semgrep taint minh họa theo luồng

Nếu một dự án dùng Servlet **getInputStream()** rồi parse bằng DOM, có thể viết rule tối giản:

~~~yaml
rules:
  - id: java-servlet-xml-to-dom-parser-review
    languages: [java]
    severity: WARNING
    message: >
      Untrusted request XML reaches a DOM parser.
      Verify fail-closed XXE hardening of the actual parser.
    mode: taint
    pattern-sources:
      - pattern: $REQ.getInputStream()
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $BUILDER.parse($XML)
          - focus-metavariable: $XML
~~~

**Giới hạn:**

- Rule chỉ quan sát một dạng source và một dạng parser sink; không bao phủ toàn bộ **@RequestBody**, SOAP/JAXB, message queue, parser wrapper hoặc lưu trữ trung gian.
- Nó **có thể báo false positive** khi parser đã khóa DOCTYPE/external access đúng; triage phải xem cấu hình thực.
- Ngược lại, rule có thể bỏ sót XML do framework parse trước controller hoặc parser gọi trong thư viện phụ.
- Khả năng theo luồng liên hàm/liên tệp tùy engine và edition; không suy 0 alert nghĩa 0 XXE.
- Cần chạy **semgrep --validate** và **semgrep --test** với phiên bản dùng trong CI trước khi đặt quality gate.

### 14.4. Test cho rule

| Code fixture | Kỳ vọng kiểm kê | Đánh giá bảo mật |
|---|---|---|
| Servlet stream → DocumentBuilder.parse | Rule taint có thể báo | Đọc factory config |
| XML không tin cậy → hardened DOM parser | Có thể báo review | Không tự gắn confirmed XXE |
| XML literal tin cậy → parse | Có thể không báo taint | Xác nhận nguồn |
| Request XML → JAXB/Unmarshaller | Rule mẫu có thể bỏ sót | Coverage gap, cần model khác |
| XML từ queue → XSLT/SchemaFactory | Rule mẫu có thể bỏ sót | Review pipeline đầy đủ |
| Factory có setFeature nhưng exception bị nuốt | Rủi ro còn lại | Test fail closed |
| Factory hardened đúng nhưng sau đó dùng parser khác | Có thể còn rủi ro | Kiểm đường processing thứ hai |

**Một finding có giá trị khi nó dẫn tới hành động kiểm chứng cụ thể.** Một rule kiểm kê nên có severity phù hợp, không tự chặn mọi PR vì dự án sử dụng XML parser.

## 15. DAST và SAST bổ sung cho nhau thế nào với XML?

| Câu hỏi | SAST (Semgrep/CodeQL) | DAST/Integration tests |
|---|---|---|
| XML chưa tin cậy có đi tới parser không? | Theo source→sink/model | Gửi fixture đúng endpoint |
| Parser cấu hình an toàn không? | Đọc feature, resolver, factory | Xác nhận reject/0 outbound |
| XSLT/XSD có tải resource phụ không? | Tìm Transformer/SchemaFactory | HTTP stub/egress log |
| Runtime provider có hỗ trợ setting không? | Không luôn biết chính xác | Test trên JDK/provider deploy |
| Endpoint có cần auth không? | Xem code/security config | Test role/session |
| Có blind XXE không? | Có thể thấy code path | Callback/egress trong sandbox |
| Có entity expansion DoS không? | Kiểm cấu hình/limits | Test giới hạn nhỏ, có giám sát |
| Có false positive do helper đã harden không? | Đọc helper và control flow | Regression test |
| Có false negative do parser trong dependency? | Query/model có thể thiếu | Test tích hợp trên đường thực tế |

Đối chiếu kết quả dựa trên **build/commit, JDK/provider, request fixture và môi trường**. Một scan ZAP không có alert không bác bỏ một finding CodeQL nếu endpoint không được gọi hoặc OAST chưa hoạt động.

## 16. Triage false positive, false negative và khoảng trống độ phủ

### 16.1. False positive

Một alert SAST có thể báo vì thấy dữ liệu user đi tới DocumentBuilder.parse nhưng không nhận ra helper đã **cấm DOCTYPE, external DTD/schema và XInclude trước khi tạo parser**, và có test runtime chứng minh không outbound.

**Bằng chứng cần lưu:**

- Parser instance nào thực sự được dùng.
- Cấu hình security feature, giá trị và thứ tự áp dụng.
- Nếu config lỗi, có fail closed không.
- Version JDK/provider và external access policy.
- Test input có DOCTYPE bị từ chối và test hợp lệ vẫn parse.
- HTTP stub/egress log có **0 request**.

Đừng chỉ nói “có hàm sanitizeXml()” hoặc “framework tự làm sạch” mà không kiểm implementation.

### 16.2. False negative

Một lỗ hổng thật có thể không được tìm thấy vì:

- XML được parse bởi **SOAP/JAXB/library** thay vì API mà rule theo dõi.
- Source nằm ở file upload, queue, database hoặc XML bên trong archive.
- Parser được tạo trong factory/wrapper thuộc dependency khác.
- Cấu hình hardening bị **exception ignored**, overwritten hoặc chỉ chạy trong test profile.
- Có bước **XInclude/XSLT/XSD** tải resource ngoài mà rule XXE DOM không theo.
- DAST không vào đúng role/endpoint/state.
- ZAP active rule 90023/OAST chưa được bật hoặc không kết nối callback.
- Egress ngăn outbound trong staging nhưng bản triển khai khác không có lớp ấy.
- Scanner timeout, skipped file, thiếu schema/import hoặc scan policy tắt rule.

**Xử lý:** viết ca test tối thiểu tái hiện đường thiếu, xác định model bị đứt hoặc trạng thái chưa kiểm, bổ sung regression chứ không kết luận chỉ dựa vào số alert.

### 16.3. Nhãn triage rõ ràng

| Nhãn | Bằng chứng | Hành động |
|---|---|---|
| **Confirmed XXE / external resource access** | Có external resolve trái policy ở luồng test | Cấu hình parser, test lại |
| **Parser configured secure** | Đã xác minh hardening và runtime tests | Ghi evidence, có thể tinh chỉnh SAST |
| **Mitigated by egress** | Parser có thể tải nhưng mạng chặn | Không gọi code an toàn; xử lý gốc |
| **Needs investigation** | Chưa biết parser/provider/path thực | Giữ finding mở |
| **Coverage gap** | Chưa có test SOAP/worker/schema/role | Bổ sung kế hoạch |
| **Scanner incomplete** | OAST/tool/auth/scan lỗi | Không cho PASS giả |
| **Accepted risk** | Có rủi ro thật, ngoại lệ được phê duyệt | Owner, thời hạn, biện pháp bù trừ |

**Không biến “không có callback” thành false positive** nếu chưa chứng minh rule/OAST và network path hoạt động đúng.

## 17. Quy trình CI/CD kiểm soát xử lý XML

Một pipeline nên kiểm **trước khi deploy** (hardening/source) và **sau khi deploy staging** (hành vi thực tế).

~~~mermaid
flowchart TD
    A["Pull request / thay XML parser"] --> B["Compile, unit tests"]
    B --> C["SAST Semgrep + CodeQL java/xxe"]
    C --> D["Test DOCTYPE reject + valid XML"]
    D --> E{"Hardening tests PASS?"}
    E -- "Không" --> F["Sửa parser/config, fail closed"]
    F --> A
    E -- "Có" --> G["Deploy staging cô lập"]
    G --> H["Integration test: stub + egress log"]
    H --> I{"External resource bị tải?"}
    I -- "Có" --> F
    I -- "Không" --> J["DAST/ZAP có quyền + coverage check"]
    J --> K["Triage alerts, lưu evidence sạch"]
    K --> L["Release quality gate"]
~~~

### 17.1. Các cổng chất lượng nên tách biệt

| Gate | Điều kiểm | Trạng thái khi lỗi |
|---|---|---|
| **Parser hardening unit tests** | DOCTYPE bị reject; XML hợp lệ parse được | FAIL |
| **Resource policy tests** | Không có external DNS/HTTP/file access ngoài dự kiến | FAIL |
| **SAST scanner health** | Quét đúng version, đủ code, query/rule chạy thành công | INCOMPLETE nếu lỗi |
| **SAST finding triage** | Source→sink và config đã được review | REVIEW/FAIL theo mức độ |
| **Staging integration tests** | Stub 0 request, đúng role/endpoint/fixture | FAIL nếu external access |
| **ZAP active XXE scan** | Chỉ chạy nếu cấp quyền, OAST sẵn và target phù hợp | INCOMPLETE nếu thiếu OAST |
| **Coverage** | XML endpoint, SOAP, workers, transforms đã test theo policy | COVERAGE_GAP |
| **Release** | Có chủ xử lý, bằng chứng, ngoại lệ và test hồi quy | PASS/FAIL theo policy |

### 17.2. Lệnh SAST minh họa

Với môi trường đã có rule Semgrep riêng:

~~~bash
semgrep --validate --config rules/xml-parser-review.yml
semgrep --test rules/
semgrep scan --config rules/xml-parser-review.yml \
  --json --output semgrep-xml.json src/
~~~

**Lưu ý:** file ở đây chỉ là **tên ví dụ**, không tạo file mới ngoài phạm vi bài học. Exit code và output JSON phải được CI xử lý theo chính sách cụ thể. Một scanner chạy lỗi hoặc thiếu rule không được tính “không có XXE”.

Với CodeQL, xác nhận suite đang chạy có **java/xxe**, database chứa đúng Java code và build/extraction hoàn tất. Alert là đầu mối code review, không thay kết quả integration test.

### 17.3. DAST có trách nhiệm trong CI

- **PR:** ưu tiên unit test DOCTYPE reject, SAST và test parser nhỏ; không cần active scan mạng cho mọi commit.
- **Nightly staging:** integration tests dùng XML fixture, mock/HTTP stub và egress log; ZAP passive trên traffic hợp lệ nếu có.
- **Pre-release:** có thể chạy ZAP active XML rule/OAST theo approval, với scope, rate, thời gian, dữ liệu test và network controls.
- **Trước khi publish:** kiểm trạng thái scanner/OAST, coverage, chủ sở hữu finding, report đã che secret.

Không chạy **zap-full-scan.py** chỉ để kiểm XXE khi chưa phê duyệt active testing. Một **Baseline Scan** có passive rules không tương đương phép kiểm XXE active 90023.

### 17.4. Khi nâng JDK hoặc thư viện XML

Những thay đổi sau cần chạy lại test regression:

- Nâng JDK/JAXP provider.
- Thay DOM bằng SAX/StAX, hoặc JAXB provider.
- Cập nhật SOAP/SAML/Office/XML import library.
- Thay schema/XSLT hoặc bật XInclude.
- Chuyển parse stream sang parse URL/file path.
- Thay gateway/proxy hoặc egress policy.
- Bật parser feature trong môi trường mới.
- Thêm workflow nhập XML từ queue, DB hoặc storage.

Cấu hình hoạt động trên JDK cũ **không tự chứng minh** provider mới có cùng hành vi. Ngược lại, cảnh báo SAST mới xuất hiện sau nâng query pack không có nghĩa ứng dụng vừa mới phát sinh lỗi — cần kiểm model và thực tế.

## 18. Bài tập tình huống và hướng giải

### Bài A — Có @Valid là đủ?

Một API Spring nhận XML, bind thành DTO và dùng **@Valid** để kiểm **quantity > 0**, nhưng không biết XML message converter cấu hình parser ra sao.

**Hỏi:** đã có đủ bằng chứng chặn XXE chưa?

**Đáp án:** **Chưa.** @Valid xử lý ràng buộc dữ liệu/DTO, không tự ngăn external entities ở parser chạy trước. Cần xác định converter và parser thực tế, test DOCTYPE/external resource access.

### Bài B — XML body với internal entity

Unit test gửi internal DOCTYPE và parser bị từ chối.

**Hỏi:** có giá trị kiểm chứng gì?

**Đáp án:** Có bằng chứng parser **từ chối DTD** trên đường test. Đó là cơ chế mạnh để ngăn entity resolution khi nghiệp vụ không cần DTD. Vẫn cần kiểm các parser khác, XInclude/XSLT/schema và cấu hình runtime.

### Bài C — Không có callback OAST

ZAP chạy trên staging, không nhận callback nào, nhưng egress policy chặn toàn bộ Internet.

**Hỏi:** có thể nói không có XXE không?

**Đáp án:** **Không.** Không callback có thể do egress chặn. Kiểm app/provider, dùng stub nội bộ và phân loại kết quả ZAP theo điều kiện hoạt động của OAST.

### Bài D — DOM đã harden, TransformerFactory chưa

Code đọc XML với DOM cấm DOCTYPE rồi áp một XSLT do bên thứ ba cung cấp.

**Hỏi:** có an toàn không?

**Đáp án:** Chưa đủ bằng chứng. XSLT có thể tải stylesheet/tài liệu phụ độc lập với DTD. Cần TransformerFactory external access restrictions, resolver và chính sách stylesheet tin cậy.

### Bài E — Parser không dùng URL nhưng mở tài nguyên qua schema

Ứng dụng gọi SchemaFactory trên schema có **xs:include** trỏ URL ngoài.

**Hỏi:** chặn external entity ở DocumentBuilderFactory đã đủ chưa?

**Đáp án:** **Chưa.** SchemaFactory/Validator cần cấm external schema/DTD hoặc dùng local catalog/allowlisting resolver theo quyền.

### Bài F — Input XML lưu database rồi worker parse

Endpoint HTTP chỉ lưu XML dưới dạng chuỗi; hôm sau worker nhận dữ liệu đó và parse bằng SAX.

**Hỏi:** có thể bỏ qua XXE vì request HTTP không parse XML ngay không?

**Đáp án:** **Không.** Đây là đường **second-order**: nguồn dữ liệu ban đầu chưa tin cậy được đưa tới parser sau đó. Phải harden worker và test queue/DB flow.

### Bài G — Quét nhanh ZAP báo 0 alert

Công cụ chỉ chạy Baseline Scan và không có active scan/OAST.

**Hỏi:** kết quả có xác nhận chống XXE không?

**Đáp án:** **Không.** Baseline không chạy rule active XXE 90023; cần SAST, unit tests và integration tests phù hợp.

### Bài H — Đã dùng setExpandEntityReferences(false)

Code có **DocumentBuilderFactory.setExpandEntityReferences(false)** nhưng không cấm DOCTYPE hoặc external DTD.

**Hỏi:** có thể coi là đã chống XXE không?

**Đáp án:** **Không.** Đây không phải thay thế cho **disallow-doctype-decl** và external access restrictions.

### Bài I — Input là XML file giả lập nhưng parser rất chậm

Một file XML lớn nhưng không có external entity gây chậm parse.

**Hỏi:** đây có chắc là XXE không?

**Đáp án:** Không. Có thể là **resource exhaustion** do kích thước/độ sâu/schema, hoặc entity expansion nếu có DTD. Cần xác định cơ chế, giới hạn đầu vào và tránh chạy payload phá tải thật.

### Bài J — Scanner báo XXE trong parser đã khóa

CodeQL chỉ đường XML từ user tới DocumentBuilder.parse, nhưng helper tạo parser với cấu hình cấm DTD và test trong JDK deploy chứng minh không outbound.

**Hỏi:** xử lý alert thế nào?

**Đáp án:** Kiểm lại factory/instance và tất cả call site; nếu đã có bằng chứng đủ, phân loại **false positive/mitigated by parser config** theo quy trình, thêm regression và có thể tinh chỉnh rule. Không tắt toàn bộ java/xxe vì một alert được xử lý.

## 19. Câu hỏi tự đánh giá

**Câu 1.** Vì sao DOCTYPE liên quan tới XXE?

**Đáp án:** DOCTYPE/DTD có thể khai báo external entities hoặc external DTD. Nếu parser cho giải tham chiếu dữ liệu chưa tin cậy, nó có thể tải tài nguyên ngoài.

**Câu 2.** Internal entity có tự tạo request mạng không?

**Đáp án:** Không nhất thiết. Internal entity chỉ chứa nội dung bên trong DTD; tuy vậy entity expansion có thể gây DoS nếu không giới hạn.

**Câu 3.** Vì sao setExpandEntityReferences(false) không đủ?

**Đáp án:** Nó không phải chính sách cấm parser truy cập external DTD/entity; cần disallow DOCTYPE và external access controls.

**Câu 4.** StAX cần kiểm những thuộc tính nào?

**Đáp án:** SUPPORT_DTD=false, IS_SUPPORTING_EXTERNAL_ENTITIES=false, resolver từ chối external references và giới hạn provider thích hợp.

**Câu 5.** Một application dùng DOM an toàn nhưng chạy XSLT. Có cần cấu hình thêm không?

**Đáp án:** Có. TransformerFactory và stylesheet có cơ chế load tài nguyên riêng; hạn chế external DTD/stylesheet và URIResolver.

**Câu 6.** ZAP Baseline có kiểm XXE chủ động không?

**Đáp án:** Không. Rule XXE 90023 là active scan rule, phụ thuộc OAST theo tài liệu ZAP.

**Câu 7.** Callback không tới stub, có thể khẳng định an toàn không?

**Đáp án:** Chưa. Cần biết parser đã vào nhánh cần test, stub/DNS/egress hoạt động, và kết hợp SAST/unit tests.

**Câu 8.** Cách kiểm chứng an toàn đầu tiên cho endpoint không cần DTD là gì?

**Đáp án:** Unit/integration test rằng XML thường parse được còn tài liệu có DOCTYPE vô hại bị từ chối, không tạo external request.

**Câu 9.** Vì sao XPath injection khác XXE?

**Đáp án:** XPath injection thay đổi cú pháp truy vấn XPath do ghép input; XXE là giải tham chiếu external resource trong XML processing.

**Câu 10.** Khi nào báo INCOMPLETE thay vì PASS?

**Đáp án:** Khi parser/config chưa được xác định, tool/OAST lỗi, thiếu endpoint/role, test không có network observation hoặc scan chưa hoàn tất.

## 20. Checklist kiểm thử và hardening XML

- [ ] Đã liệt kê mọi nguồn XML: HTTP, file upload, SOAP, SAML, queue, DB, office document.
- [ ] Đã tìm những parser thật được sử dụng, kể cả framework và thư viện phụ.
- [ ] Có threat model về file/network access, resource exhaustion và dữ liệu nhạy cảm.
- [ ] Đã chọn từ chối DOCTYPE khi ứng dụng không cần DTD.
- [ ] Đã tắt external general/parameter entities và external DTD loading khi DTD bắt buộc.
- [ ] Đã chặn XInclude nếu không dùng.
- [ ] Đã chặn external stylesheet/schema access ở TransformerFactory/SchemaFactory/Validator.
- [ ] Resolver chỉ trả tài nguyên được phép; không âm thầm fallback tới network.
- [ ] Mọi security feature được đặt trước khi tạo parser/transformer.
- [ ] Cấu hình không được hỗ trợ sẽ fail closed, không catch rồi tiếp tục.
- [ ] Dùng InputStream đã giới hạn, không trực tiếp cho user chọn URL/file systemId.
- [ ] Giới hạn body size, nesting, entity expansion, CPU/memory và thời gian.
- [ ] Đã test XML bình thường parse đúng, không chặn nhầm nghiệp vụ.
- [ ] Đã test internal DOCTYPE vô hại bị từ chối theo chính sách.
- [ ] Test external references chỉ diễn ra với stub và egress cô lập.
- [ ] Đã xác nhận stub nhận 0 request khi parser hardened.
- [ ] Đã kiểm cả luồng SOAP/JAXB/XSLT/XSD và worker XML.
- [ ] Đã xét XML từ archive/nested file và giới hạn giải nén.
- [ ] Đã đọc finding CodeQL java/xxe và các rule Semgrep phù hợp.
- [ ] Nếu dùng ZAP XXE 90023, có active testing permission và OAST sẵn sàng.
- [ ] Đã phân biệt false positive, false negative, scanner incomplete và coverage gap.
- [ ] Bằng chứng log/report đã che token, dữ liệu nhạy cảm và URL ngoài quyền.
- [ ] Kết quả gắn commit, runtime JDK, provider, ZAP/CodeQL/Semgrep version.
- [ ] Có regression tests và quality gate CI/CD.
- [ ] Không dùng quét chủ động để thử đọc file mật hoặc truy cập mạng không được cấp quyền.

## Tài liệu tham khảo

- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html) — hướng dẫn parser-specific, DOCTYPE, external access, XInclude, giới hạn tài nguyên.
- [OWASP Web Security Testing Guide — XML Injection](https://owasp.github.io/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/07-Injection/07-XML_Injection) — lập kế hoạch kiểm thử XML và review source.
- [MITRE CWE-611 — Improper Restriction of XML External Entity Reference](https://cwe.mitre.org/data/definitions/611.html) — định nghĩa lỗ hổng XXE.
- [MITRE CWE-776 — Improper Restriction of Recursive Entity References in DTDs](https://cwe.mitre.org/data/definitions/776.html) — rủi ro entity expansion.
- [Oracle — Java API for XML Processing (JAXP) Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html) — features, external access properties, processing limits và JAXP provider.
- [CodeQL — Resolving XML external entity in user-controlled data (java/xxe)](https://codeql.github.com/codeql-query-help/java/java-xxe/) — truy vấn Java XXE và giải thích path.
- [Semgrep — XML External Entity Prevention](https://semgrep.dev/docs/) — rule registry, YAML rules và data-flow/taint analysis.
- [OWASP ZAP — XML External Entity Attack (Alert 90023)](https://www.zaproxy.org/docs/alerts/90023/) — active scan rule XXE, Risk và CWE-611.
- [OWASP ZAP — Active Scan Rules](https://www.zaproxy.org/docs/desktop/addons/active-scan-rules/) — điều kiện OAST của XXE rule và giới hạn thử nghiệm.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — kiểm soát Context, Scope, scan policy và job trong CI/CD.

**Ghi nhớ:** với XML chưa đáng tin, **từ chối DOCTYPE khi không cần**, tắt external entities/DTD, hạn chế XInclude/XSLT/XSD dependencies và giới hạn tài nguyên ở mọi parser liên quan. **SAST** chỉ ra các đường XML tới parser có thể nguy hiểm; **DAST/integration tests** giúp xác nhận hành vi thực, nhất là bằng fixture vô hại và HTTP stub cô lập. Một báo cáo ZAP không có XXE alert **không phải bằng chứng an toàn** nếu endpoint, active rule/OAST hoặc luồng parser chưa được kiểm. Đảm bảo evidence, phạm vi, false positive/negative và coverage được quản lý rõ trước quality gate CI/CD.
