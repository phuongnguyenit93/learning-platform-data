# Vô hiệu hóa external entity khi không cần

Bài học thuộc phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, trong chương **XML context**. Phạm vi này thiết kế kiểm soát cho dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát giúp phòng chống injection và XSS, xử lý tệp nguy hiểm, đồng thời hạn chế rò rỉ dữ liệu qua log, API và shell.

XML có các tính năng cho phép tài liệu tham chiếu tới entity và tài nguyên bên ngoài. Khi parser tự động phân giải external entity trong một tài liệu không tin cậy, ứng dụng có thể bị buộc đọc tài nguyên mà tiến trình có quyền truy cập, gửi request tới hệ thống khác hoặc tiêu tốn tài nguyên khi mở rộng nội dung. Nhóm rủi ro này thường được gọi là **XML External Entity (XXE)**.

Nếu chức năng không cần DTD hoặc external entity, lựa chọn an toàn là vô hiệu hóa DTD và việc phân giải external entity ngay trong parser. Không dựa vào việc kiểm tra chuỗi XML bằng regex, không chỉ lọc một số tên entity và không cho rằng parser mặc định của mọi thư viện đều có cùng cấu hình. Cấu hình phải được áp dụng cho đúng parser đang thực sự đọc dữ liệu, kiểm thử trên phiên bản thư viện triển khai và thất bại theo hướng từ chối nếu không thể thiết lập các tùy chọn bảo mật bắt buộc.

## 1. XML entity và external entity là gì?

XML entity là cơ chế cho phép một tên đại diện cho một đoạn nội dung. Entity có thể được khai báo trong DTD (Document Type Definition) và được parser thay thế khi đọc tài liệu. Một tài liệu XML cũng có thể tham chiếu DTD hoặc entity được định nghĩa ở một tài nguyên bên ngoài.

Ở mức khái quát, các loại liên quan gồm:

- **Internal general entity:** nội dung được khai báo ngay trong subset nội bộ của DTD.
- **External general entity:** nội dung được lấy từ một tài nguyên bên ngoài khi parser phân giải entity.
- **Parameter entity:** entity được dùng bên trong DTD; nó có thể được khai báo hoặc tham chiếu từ bên ngoài và ảnh hưởng tới cách DTD được xử lý.
- **External DTD subset:** định nghĩa DTD được lấy từ một tài nguyên bên ngoài tài liệu XML.
- **XInclude:** cơ chế XML cho phép một tài liệu đưa nội dung từ tài nguyên khác vào cây XML khi bộ xử lý XInclude được bật.

Không phải mọi tài liệu XML đều cần các tính năng này. Nhiều API chỉ cần đọc cấu trúc phần tử, thuộc tính và text; khi đó, DTD và external entity làm tăng bề mặt tấn công mà không đem lại lợi ích nghiệp vụ.

## 2. Vì sao cần vô hiệu hóa external entity?

Parser có thể chạy với quyền của tiến trình ứng dụng. Nếu parser tự phân giải tham chiếu bên ngoài, một tài liệu không tin cậy có thể khiến tiến trình cố truy cập tài nguyên mà người gửi không có quyền truy cập trực tiếp. Tác động phụ thuộc thư viện, giao thức được hỗ trợ, quyền hệ điều hành và cấu hình mạng.

Các hậu quả thường gặp:

| Rủi ro | Cách phát sinh | Tác động có thể có |
|---|---|---|
| Đọc tài nguyên cục bộ | Parser cố mở tài nguyên ngoài được tham chiếu trong XML | Rò rỉ tệp cấu hình, dữ liệu hoặc thông tin môi trường mà tiến trình đọc được |
| Server-Side Request Forgery (SSRF) | Parser tạo request tới tài nguyên mạng được tham chiếu | Truy cập dịch vụ nội bộ hoặc đích mạng không nên được ứng dụng gọi |
| Blind XXE | Kết quả phân giải không xuất hiện trực tiếp trong response nhưng gây tác động phụ | Khó phát hiện qua kiểm tra response đơn giản; có thể tạo request hoặc tín hiệu ngoài băng |
| Entity expansion / resource exhaustion | Parser mở rộng nhiều entity hoặc cấu trúc lồng nhau | Tăng CPU, bộ nhớ, độ sâu xử lý hoặc thời gian parse |
| External DTD retrieval | Parser tải DTD bên ngoài để tiếp tục parse | Tạo kết nối ngoài ý muốn, phụ thuộc nguồn bên ngoài và tăng độ phức tạp xử lý |

Vô hiệu hóa external entity giúp loại bỏ một đường truy cập tài nguyên do parser thực hiện. Nó không thay thế giới hạn kích thước, độ sâu, số node, thời gian xử lý hoặc quyền tối thiểu. Một tài liệu XML lớn hoặc có cấu trúc phức tạp vẫn có thể gây quá tải nếu parser không có giới hạn phù hợp.

## 3. Chính sách parser theo nhu cầu thực tế

Trước khi cấu hình, xác định chức năng có thực sự cần DTD, external entity hoặc XInclude hay không. Với phần lớn API nhận XML từ client, webhook, đối tác hoặc tệp tải lên, câu trả lời thường là không.

| Nhu cầu | Chính sách nên chọn |
|---|---|
| Chỉ đọc element, attribute và text | Tắt DTD, external entity và XInclude |
| Cần kiểm tra cấu trúc XML bằng schema tin cậy | Dùng schema được ứng dụng cung cấp; cấm schema/DTD ngoài và giới hạn quyền truy cập tài nguyên |
| Cần một số khai báo nội bộ đã biết | Cân nhắc parser hoặc pipeline chỉ cho phép subset cần thiết; không bật external resolution |
| Nhận XML tùy ý từ người dùng hoặc đối tác | Tắt DTD/external entity; giới hạn kích thước, độ sâu, thời gian và số node |
| Xử lý tài liệu có XInclude | Chỉ bật khi yêu cầu nghiệp vụ rõ ràng; kiểm soát nguồn, đường dẫn, quyền và tài nguyên được phép đưa vào |

**Mặc định từ chối** là lựa chọn phù hợp khi parser không thể bảo đảm external resource resolution bị vô hiệu hóa. Nếu một thư viện không hỗ trợ cấu hình cần thiết, hãy thay bằng parser an toàn hơn hoặc cô lập quy trình xử lý; không âm thầm tiếp tục với mặc định không rõ ràng.

## 4. Cấu hình an toàn trong Java

Với Java DOM parser, cần cấu hình factory trước khi tạo builder và parse tài liệu. Ví dụ sau minh họa chính sách chặn DOCTYPE và external entity, tắt XInclude, không truy cập DTD/schema ngoài và bật secure processing:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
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
    throw new org.xml.sax.SAXException("External entity resolution is disabled");
});
~~~

Các feature URI phụ thuộc implementation/parser. Hãy xác minh chúng được hỗ trợ bởi provider đang triển khai. Nếu một feature hoặc attribute bảo mật bắt buộc không được hỗ trợ, ứng dụng nên dừng khởi tạo parser và báo lỗi cấu hình; không bỏ qua exception rồi tiếp tục với parser chưa được bảo vệ. Entity resolver từ chối là lớp bổ sung để không phân giải tài nguyên bên ngoài.

setExpandEntityReferences(false) và setXIncludeAware(false) hữu ích nhưng không thay thế việc vô hiệu hóa DTD/external entity và hạn chế truy cập ngoài. Cần giữ đầy đủ các kiểm soát theo chính sách parser, không chọn một tùy chọn đơn lẻ rồi coi như đã chống XXE.

Với SAX hoặc StAX, phải cấu hình parser tương ứng. Không giả định thiết lập cho DocumentBuilderFactory tự động áp dụng cho mọi parser trong ứng dụng. Với StAX, xem xét đặt các thuộc tính hỗ trợ DTD và external entity về false, đồng thời từ chối external resolver; nếu provider không hỗ trợ thuộc tính bắt buộc, fail closed.

## 5. Cấu hình trong .NET

Với .NET, dùng XmlReader cùng XmlReaderSettings tường minh khi đọc XML không tin cậy:

~~~csharp
using System.Xml;

var settings = new XmlReaderSettings
{
    DtdProcessing = DtdProcessing.Prohibit,
    XmlResolver = null,
    MaxCharactersInDocument = 1_000_000,
    MaxCharactersFromEntities = 1_024
};

using var reader = XmlReader.Create(inputStream, settings);
while (reader.Read())
{
    // Xử lý node theo schema và nghiệp vụ của ứng dụng.
}
~~~

DtdProcessing.Prohibit từ chối tài liệu có DTD; XmlResolver = null ngăn resolver lấy tài nguyên ngoài. Các giới hạn ký tự là ví dụ minh họa và phải được chọn theo hợp đồng dữ liệu, năng lực hệ thống và giới hạn ở các tầng khác. Nếu ứng dụng thật sự cần DTD, không chuyển sang chế độ parse tự do; cần thiết kế chính sách riêng, kiểm soát nguồn DTD tin cậy và giữ resolver ở phạm vi tối thiểu.

Không chỉ dựa vào giá trị mặc định của phiên bản runtime. Hãy tạo settings rõ ràng tại mọi điểm đọc XML, kể cả thư viện phụ trợ, xử lý SOAP, feed, cấu hình hoặc tài liệu tải lên.

## 6. Cấu hình trong Python với lxml

Nếu dùng lxml để parse XML không tin cậy, có thể cấu hình parser để không tải DTD, không phân giải entity và không truy cập mạng:

~~~python
from lxml import etree

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
    recover=False,
)

tree = etree.parse(untrusted_stream, parser)
~~~

Các tùy chọn cần được kiểm tra theo phiên bản lxml/libxml2 đang dùng. resolve_entities=False ngăn việc thay entity bằng nội dung phân giải; load_dtd=False không tải DTD; no_network=True chặn truy cập mạng; huge_tree=False giữ các giới hạn an toàn của parser; recover=False tránh tự phục hồi một tài liệu lỗi theo cách ứng dụng không dự đoán được.

Không coi no_network=True là đủ để ngăn mọi truy cập tài nguyên: cần tắt entity resolution và DTD loading theo yêu cầu. Nếu không cần giữ khai báo DTD, từ chối DOCTYPE ở lớp parser phù hợp. Không bật resolve_entities=True, load_dtd=True hoặc huge_tree=True chỉ để xử lý một đầu vào lỗi mà chưa đánh giá tác động.

Với ứng dụng Python chỉ cần thao tác XML đơn giản, cân nhắc thư viện được thiết kế để xử lý XML không tin cậy như defusedxml. Dù dùng thư viện nào, vẫn phải giới hạn kích thước đầu vào, thời gian, bộ nhớ và cấu trúc lồng.

## 7. Các lưu ý với PHP và libxml

Khi dùng PHP, hãy kiểm tra chính xác phiên bản PHP và libxml đang chạy vì hành vi mặc định và API đã thay đổi qua các phiên bản. Với dữ liệu không tin cậy, không bật các tùy chọn làm parser thay thế entity hoặc tải DTD bên ngoài nếu nghiệp vụ không cần. Tránh dùng các cờ như LIBXML_NOENT hoặc LIBXML_DTDLOAD một cách tùy tiện; chúng có thể kích hoạt entity substitution hoặc tải DTD.

Ưu tiên parser API cho phép cấu hình resolver an toàn, tắt tải tài nguyên ngoài và áp dụng giới hạn. Không dùng libxml_disable_entity_loader() như một lời giải phổ quát cho mọi phiên bản; API này đã bị deprecated trong các phiên bản PHP mới. Hãy theo tài liệu của runtime hiện tại, viết kiểm thử chứng minh external resource không được truy cập và fail closed nếu không thể cấu hình parser theo chính sách.

## 8. Khi nghiệp vụ cần DTD hoặc schema

Một số hệ thống cũ hoặc định dạng tích hợp có thể cần DTD, entity nội bộ hoặc XML schema. Khi đó, không nên bật mọi khả năng external resolution cho mọi tài liệu. Hãy giới hạn nhu cầu:

- Dùng DTD/schema được đóng gói cùng ứng dụng hoặc lấy từ kho tin cậy, có version và checksum được quản lý.
- Không cho tài liệu do người dùng chọn tùy ý systemId, URL hoặc đường dẫn schema.
- Dùng catalog/resolver allowlist ánh xạ identifier đã biết sang tài nguyên cục bộ được kiểm soát.
- Chặn truy cập mạng và filesystem ngoài thư mục tài nguyên được cho phép.
- Giới hạn kích thước DTD/schema, số entity, độ sâu, số node và thời gian parse.
- Tách parser cần quyền truy cập tài nguyên khỏi tiến trình web chính; cấp quyền tối thiểu và theo dõi hoạt động.

Nếu chỉ cần xác thực XML theo schema, cung cấp schema từ ứng dụng và cấu hình schema validator không tải schema bên ngoài theo chỉ dẫn trong tài liệu XML. Không cho người gửi điều khiển schema location mà parser sẽ tự truy cập. Kiểm tra cả parser chính và validator, vì validation có thể kích hoạt một cơ chế tải tài nguyên khác.

## 9. XInclude, transformer và các đường xử lý XML khác

Vô hiệu hóa external entity trong DOM parser không tự động bảo vệ mọi thành phần xử lý XML. Hãy kiểm tra:

- SAX, DOM, StAX và parser streaming được sử dụng ở các module khác nhau.
- XInclude processor có thể đưa tài nguyên ngoài vào tài liệu sau bước parse.
- XSLT transformer có thể tải stylesheet hoặc document ngoài nếu resolver cho phép.
- Schema validator có thể tải schema được tham chiếu trong tài liệu.
- SOAP, SAML, RSS/Atom, cấu hình và thư viện tích hợp có thể tạo parser riêng.
- Công cụ chuyển đổi XML sang HTML, PDF hoặc object model có thể parse lại nội dung.

Áp dụng chính sách tương đương ở từng ranh giới. Tắt XInclude khi không cần; dùng resolver từ chối hoặc allowlist cho XSLT/schema; cấm truy cập mạng và file ngoài phạm vi. Nếu một thư viện ẩn parser bên trong, tìm cấu hình bảo mật chính thức của thư viện và xác minh bằng kiểm thử tích hợp thay vì chỉ cấu hình parser mà ứng dụng gọi trực tiếp.

## 10. Giới hạn tài nguyên và xử lý lỗi

Vô hiệu hóa external entity không đồng nghĩa parser miễn nhiễm với từ chối dịch vụ. XML có thể rất lớn, lồng sâu, có số lượng phần tử hoặc thuộc tính lớn, hoặc làm validator tiêu tốn nhiều CPU. Cần áp dụng thêm:

- Giới hạn byte đầu vào trước khi parse và giới hạn tổng kích thước sau giải nén nếu XML nằm trong archive.
- Giới hạn độ sâu element, số node, số attribute, độ dài text và số entity nếu entity nội bộ được cho phép.
- Đặt timeout/deadline và ngân sách CPU/bộ nhớ cho parser hoặc worker.
- Dùng streaming parser khi không cần giữ toàn bộ cây XML trong RAM.
- Hạn chế số request parse đồng thời và đặt giới hạn hàng đợi/backpressure.
- Chạy xử lý tài liệu phức tạp trong worker/process/container có quyền tối thiểu.

Khi gặp DOCTYPE hoặc external reference bị cấm, từ chối tài liệu theo hợp đồng API. Trả lỗi chung, có mã phân loại và không tiết lộ đường dẫn file, URL nội bộ, stack trace hoặc cấu hình resolver. Không thử lại cùng đầu vào với parser yếu hơn. Dọn tài nguyên tạm và đóng stream sau khi từ chối.

## 11. Kiểm thử để chứng minh external resolution đã bị vô hiệu hóa

Không chỉ kiểm tra cấu hình trong code. Cần kiểm thử hành vi parser thực tế của đúng phiên bản thư viện và runtime đang triển khai. Có thể tạo bộ XML thử nghiệm an toàn trong môi trường test với DTD hoặc tham chiếu bên ngoài trỏ tới một endpoint kiểm thử được kiểm soát; xác nhận parser từ chối tài liệu hoặc không tạo bất kỳ truy cập nào theo chính sách.

Ma trận kiểm thử:

| Trường hợp | Kết quả mong đợi |
|---|---|
| XML hợp lệ không có DTD | Parse thành công và dữ liệu nghiệp vụ được đọc đúng |
| XML có DOCTYPE khi chính sách cấm DTD | Bị từ chối rõ ràng; không tải DTD |
| External general entity | Không phân giải hoặc truy cập tài nguyên ngoài |
| External parameter entity | Không phân giải hoặc tải tài nguyên ngoài |
| External DTD subset | Không tạo request mạng hoặc đọc file ngoài |
| XInclude | Không đưa nội dung ngoài vào khi tính năng đã tắt |
| Schema location do input chỉ định | Không tự tải schema ngoài; chỉ dùng schema tin cậy đã cấu hình |
| XML quá lớn hoặc lồng sâu | Dừng theo giới hạn; không cạn CPU/bộ nhớ |
| Parser/provider không hỗ trợ tùy chọn bắt buộc | Khởi tạo thất bại theo hướng fail closed |
| Thư viện hoặc runtime được nâng cấp | Regression test xác nhận chính sách vẫn được giữ |

Trong môi trường kiểm thử, có thể theo dõi request tới endpoint giả lập và kiểm tra filesystem sandbox để xác nhận không có truy cập ngoài ý muốn. Không dùng tài nguyên nội bộ thật hoặc dữ liệu bí mật làm mục tiêu kiểm thử. Kiểm tra log để bảo đảm không ghi toàn bộ XML nhạy cảm hoặc thông tin tài nguyên nội bộ.

## 12. Sai lầm thường gặp

| Sai lầm | Vì sao không đủ | Cách xử lý |
|---|---|---|
| Chỉ xóa chuỗi DOCTYPE bằng regex | XML có cú pháp, encoding và quy tắc parse phức tạp; lọc chuỗi không đồng bộ với parser | Cấu hình parser tắt DTD/external entity |
| Chỉ tắt external general entity | Parameter entity, external DTD hoặc resolver khác vẫn có thể còn hoạt động | Tắt toàn bộ external resolution không cần thiết và kiểm tra resolver |
| Chỉ đặt resolver về null nhưng vẫn bật DTD không kiểm soát | Tùy parser, các tính năng khác vẫn có thể mở rộng hoặc tải tài nguyên theo cơ chế riêng | Cấu hình DTD, entity, XInclude, schema và transformer tường minh |
| Chỉ bật secure processing | Đây là lớp giới hạn bổ sung; không phải mọi provider đều mặc định cấm external access | Đặt các feature/property cụ thể và kiểm thử |
| Cho rằng no_network chặn cả file local | Cấm mạng không đồng nghĩa cấm mọi resolver hoặc file access | Tắt entity/DTD resolution và kiểm soát resolver/file access |
| Parse bằng một thư viện rồi validate bằng thư viện khác không cấu hình | Validator có thể tự tạo parser và tải tài nguyên | Cấu hình từng thành phần và test end-to-end |
| Chỉ kiểm tra response không chứa nội dung lạ | Blind XXE có thể không đưa kết quả vào response | Theo dõi network/file side effects trong môi trường test |
| Vô hiệu hóa entity nhưng bỏ qua giới hạn kích thước | XML lớn hoặc sâu vẫn có thể gây resource exhaustion | Giới hạn byte, depth, node, time, memory và concurrency |

## 13. Checklist review

- [ ] Đã xác định XML parser, provider, phiên bản và mọi thư viện parse/validate/chuyển đổi XML.
- [ ] Nếu không cần DTD, parser từ chối DOCTYPE.
- [ ] External general entity và external parameter entity bị vô hiệu hóa.
- [ ] External DTD loading và truy cập DTD/schema ngoài bị chặn.
- [ ] XInclude bị tắt nếu không có yêu cầu nghiệp vụ.
- [ ] Resolver không thể tự do truy cập mạng hoặc filesystem.
- [ ] Schema và stylesheet cần thiết đến từ nguồn tin cậy, được quản lý version.
- [ ] Cấu hình bảo mật không được hỗ trợ sẽ làm khởi tạo thất bại (fail closed).
- [ ] Có giới hạn kích thước, độ sâu, số node, thời gian, bộ nhớ và concurrency.
- [ ] Có kiểm thử chứng minh không phát sinh network/file access ngoài ý muốn.
- [ ] Mọi parser ẩn trong SOAP, SAML, feed, upload và transformer được rà soát.
- [ ] Log không làm lộ nội dung XML nhạy cảm, đường dẫn hoặc thông tin nội bộ.

## Kết luận

External entity là tính năng XML có thể khiến parser truy cập tài nguyên ngoài tài liệu. Với XML không tin cậy, nếu nghiệp vụ không cần DTD hoặc external entity, hãy tắt chúng ngay trong parser, vô hiệu hóa XInclude và chặn resolver truy cập mạng/filesystem. Nếu cần schema hoặc DTD, chỉ cho phép tài nguyên tin cậy qua allowlist/resolver được kiểm soát và giới hạn quyền. Cấu hình phải áp dụng cho mọi parser, validator và transformer, thất bại theo hướng từ chối khi không thể thiết lập tùy chọn bảo mật, đồng thời được xác minh bằng kiểm thử tích hợp. Kết hợp các biện pháp này với giới hạn kích thước, độ sâu và thời gian để giảm cả XXE lẫn nguy cơ cạn kiệt tài nguyên.
