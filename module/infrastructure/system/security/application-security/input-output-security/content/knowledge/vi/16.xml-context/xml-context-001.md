# Parse XML với cấu hình an toàn

XML là định dạng có cấu trúc, nhưng một tài liệu XML không chỉ chứa thẻ và văn bản. Nó có thể khai báo entity, tham chiếu tài nguyên bên ngoài, dùng DTD, XInclude hoặc schema để yêu cầu parser tải thêm nội dung. Nếu parser xử lý các tính năng này theo mặc định quá rộng, một request XML có thể khiến ứng dụng đọc tệp cục bộ, gửi request đến mạng nội bộ hoặc tiêu thụ CPU và bộ nhớ quá mức.

Vì vậy, khi nhận XML từ người dùng, đối tác, webhook, SOAP hoặc tệp tải lên, ứng dụng phải cấu hình parser theo nguyên tắc từ chối mặc định. Hãy tắt DTD và external entity nếu chức năng không cần; ngăn parser truy cập mạng hoặc filesystem; giới hạn kích thước, độ sâu và chi phí xử lý; đồng thời kiểm tra cấu trúc nghiệp vụ sau khi parse. Parse thành công chỉ có nghĩa tài liệu đúng cú pháp theo parser, không có nghĩa nội dung đáng tin cậy.

## 1. Rủi ro khi parse XML không an toàn

### XXE: XML External Entity

XML External Entity (XXE) xảy ra khi parser xử lý khai báo entity bên ngoài và truy xuất tài nguyên được tham chiếu. Tài nguyên có thể là tệp trên máy chủ hoặc URL mạng. Nếu ứng dụng parse XML không tin cậy với external entity được bật, kẻ tấn công có thể khiến server đọc dữ liệu ngoài phạm vi hoặc gửi request đến dịch vụ mà người dùng không truy cập trực tiếp được.

Ví dụ minh họa cấu trúc XML có external entity:

~~~xml
<!DOCTYPE profile [
  <!ENTITY external SYSTEM "file:///path/to/sensitive-file">
]>
<profile>
  <name>&external;</name>
</profile>
~~~

Nếu parser cho phép và resolve entity này, nội dung tài nguyên có thể được đưa vào cây XML hoặc lỗi parse. Tùy parser và cách ứng dụng trả kết quả, dữ liệu có thể bị lộ qua response, log hoặc kênh lỗi.

XXE còn có thể trở thành SSRF. Thay vì đọc file, entity có thể trỏ đến địa chỉ HTTP nội bộ, dịch vụ quản trị hoặc metadata endpoint. Việc chỉ chặn một vài scheme hoặc hostname trong nội dung XML không đủ; parser cần bị ngăn tự truy xuất tài nguyên bên ngoài.

### Entity expansion và XML bomb

DTD có thể định nghĩa entity tham chiếu entity khác. Một tài liệu nhỏ có thể tạo ra lượng văn bản rất lớn khi parser mở rộng các tham chiếu lặp hoặc lồng sâu. Kiểu tấn công thường được gọi là entity expansion hoặc Billion Laughs.

Hậu quả có thể là:

- CPU tăng cao do parser phải mở rộng và xử lý lượng tham chiếu lớn.
- Bộ nhớ tăng nhanh khi cây XML hoặc chuỗi kết quả phình to.
- Worker, thread hoặc request bị giữ lâu, làm giảm khả năng phục vụ người dùng hợp lệ.
- Nhiều request nhỏ đồng thời gây cạn tài nguyên toàn dịch vụ.

Tắt external entity không tự động giải quyết mọi dạng entity expansion nội bộ. Nếu không cần DTD, hãy cấm DTD hoàn toàn. Nếu nghiệp vụ bắt buộc dùng một phần DTD, phải giới hạn entity expansion và kích thước theo khả năng parser, rồi kiểm thử với cấu hình thực tế.

### Các cơ chế tải tài nguyên khác

Ngoài external entity, một số thư viện hoặc pipeline XML có thể tải tài nguyên qua:

- **XInclude:** chèn nội dung từ một tài liệu khác theo tham chiếu URI.
- **External DTD hoặc parameter entity:** tải định nghĩa từ tài nguyên bên ngoài.
- **Schema resolution:** tải XSD qua `schemaLocation`, `import` hoặc `include`.
- **XSLT:** stylesheet có thể đọc tài liệu hoặc tài nguyên khác tùy processor và cấu hình.
- **XML catalog hoặc resolver tùy chỉnh:** ánh xạ URI sang file hoặc nguồn dữ liệu khác.

Tắt một cờ external entity không đảm bảo mọi tính năng trên đều bị vô hiệu hóa. Hãy kiểm tra các bước tiếp theo sau parse, ví dụ gọi XInclude, validate schema hoặc transform XSLT, và cấu hình resolver cho từng thành phần.

## 2. Nguyên tắc cấu hình parser an toàn

Một cấu hình an toàn thường có các quyết định sau:

| Kiểm soát | Thiết lập khuyến nghị khi XML không cần tính năng nâng cao | Mục đích |
|---|---|---|
| DTD | Từ chối `DOCTYPE` | Loại bỏ nguồn khai báo entity và DTD bên ngoài |
| External general entities | Tắt | Ngăn resolve entity trỏ đến file hoặc URL |
| External parameter entities | Tắt | Ngăn DTD tải entity tham số từ bên ngoài |
| External DTD loading | Tắt | Không tải DTD theo `SYSTEM` hoặc `PUBLIC` identifier |
| XInclude | Không bật hoặc không gọi xử lý XInclude | Ngăn chèn tài liệu ngoài |
| Schema resolution | Chỉ dùng schema tin cậy được đóng gói/cấu hình sẵn | Tránh tải XSD từ URL do tài liệu điều khiển |
| External access | Chặn truy cập file và network của parser/transformer | Tạo ranh giới độc lập với nội dung XML |
| Secure processing | Bật nếu parser hỗ trợ | Áp dụng giới hạn xử lý an toàn của thư viện |
| Resource limits | Giới hạn byte, độ sâu, số node, text và thời gian | Chống DoS qua tài liệu lớn hoặc phức tạp |

Đặt cấu hình trước khi parse bất kỳ byte nào. Không parse trước rồi mới kiểm tra xem tài liệu có `DOCTYPE` hay entity hay không, vì parser có thể đã truy xuất tài nguyên hoặc tiêu thụ tài nguyên trong quá trình parse.

Nếu thư viện không hỗ trợ một tính năng bảo vệ bắt buộc hoặc không xác nhận được cấu hình, hãy fail closed: từ chối xử lý hoặc chuyển sang parser khác có khả năng kiểm soát rõ ràng. Không âm thầm bỏ qua lỗi cấu hình rồi tiếp tục parse.

## 3. Giới hạn tài nguyên và xác thực nội dung

Parser an toàn vẫn cần giới hạn kích thước. Một XML không có DTD hoặc external entity vẫn có thể chứa hàng triệu node, text node rất dài, độ sâu lồng nhau lớn hoặc thuộc tính quá nhiều.

Đặt giới hạn phù hợp cho:

- Tổng byte của request hoặc tệp XML trước khi parse.
- Số node, số phần tử, số thuộc tính và độ sâu lồng nhau.
- Độ dài text node, attribute value và tên phần tử nếu thư viện hỗ trợ.
- Thời gian parse, CPU, bộ nhớ và số request parse đồng thời.
- Kích thước schema, stylesheet hoặc tài liệu được tham chiếu nếu nghiệp vụ cho phép các nguồn này.

Đếm byte của input khi nhận stream; không chỉ đo độ dài chuỗi sau khi decode. Với upload, lưu vào vùng cách ly, áp dụng quota và chỉ chuyển sang xử lý tiếp sau khi vượt qua giới hạn. Nếu framework buffer toàn bộ body trước khi gọi XML parser, giới hạn cần được đặt ở HTTP server hoặc middleware đọc stream.

Sau khi parse, kiểm tra schema nghiệp vụ: root element mong đợi, namespace, field bắt buộc, kiểu dữ liệu, số lượng phần tử, độ dài và quan hệ giữa các trường. Không tin dữ liệu chỉ vì parser tạo được DOM. Nếu dùng XSD, lấy schema từ nguồn tin cậy do ứng dụng quản lý và chặn việc tài liệu tự chỉ định schema URL.

## 4. Ví dụ Java: DOM parser

Với Java DOM, cần cấu hình `DocumentBuilderFactory` trước khi tạo builder. Ví dụ dưới đây cấm DTD, tắt external entity, tắt XInclude và chặn external DTD/schema access:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl", true);
factory.setFeature(
    "http://xml.org/sax/features/external-general-entities", false);
factory.setFeature(
    "http://xml.org/sax/features/external-parameter-entities", false);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

DocumentBuilder builder = factory.newDocumentBuilder();
builder.setEntityResolver((publicId, systemId) ->
    new org.xml.sax.InputSource(new java.io.StringReader("")));

try (InputStream input = requestBodyStream) {
    var document = builder.parse(input);
    // Tiếp tục kiểm tra root, namespace và schema nghiệp vụ.
}
~~~

Các feature và attribute trên phụ thuộc parser provider. Một provider không hỗ trợ thiết lập có thể ném exception. Với XML không tin cậy, không bắt exception rồi tiếp tục bằng factory mặc định; hãy từ chối request hoặc dùng provider có hỗ trợ cấu hình bắt buộc.

`setExpandEntityReferences(false)` không phải biện pháp duy nhất và không thay thế việc cấm DTD hoặc tắt external entity. Entity resolver ở ví dụ là lớp phòng vệ bổ sung; không cho resolver tùy ý tải URI. Cần kiểm thử cấu hình với parser provider thực tế trong môi trường triển khai.

## 5. Ví dụ Java: StAX streaming parser

StAX phù hợp khi muốn xử lý XML theo luồng mà không dựng toàn bộ DOM. Tuy vậy, streaming không tự động có nghĩa an toàn; phải tắt DTD và external entity:

~~~java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
    "javax.xml.stream.isSupportingExternalEntities", false);
factory.setXMLResolver((publicID, systemID, baseURI, namespace) -> {
    throw new XMLStreamException("External XML resource is disabled");
});

try (InputStream input = requestBodyStream) {
    var reader = factory.createXMLStreamReader(input);
    // Đọc event theo luồng và áp dụng giới hạn depth/node/text.
}
~~~

Nếu provider không hỗ trợ property bắt buộc, xử lý như lỗi cấu hình và không parse bằng thiết lập mặc định. Khi tự viết vòng lặp StAX, đếm độ sâu phần tử, tổng event, text length và thời gian xử lý. Streaming giảm nhu cầu giữ toàn bộ cây XML trong bộ nhớ nhưng không thay thế giới hạn tổng byte hoặc độ phức tạp.

## 6. Ví dụ Python: chọn parser an toàn

Với XML không tin cậy trong Python, có thể dùng `defusedxml` để chặn các cấu trúc nguy hiểm thường gặp:

~~~python
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

def parse_untrusted_xml(xml_bytes):
    if len(xml_bytes) > 1_000_000:
        raise ValueError("XML document is too large")

    try:
        root = ElementTree.fromstring(
            xml_bytes,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (DefusedXmlException, ElementTree.ParseError) as exc:
        raise ValueError("Invalid or unsafe XML") from exc

    if root.tag != "{urn:example:profile}profile":
        raise ValueError("Unexpected XML root element")

    return root
~~~

Ví dụ giả định ứng dụng đã cài đặt và cập nhật `defusedxml`. Kiểm tra `len(xml_bytes)` chỉ giới hạn byte nếu dữ liệu đầu vào đúng là bytes; nếu nhận stream, hãy đếm byte khi đọc thay vì buffer không giới hạn. Sau parse, tiếp tục giới hạn số node, độ sâu và kích thước field theo schema nghiệp vụ.

Nếu dùng `lxml`, cấu hình parser rõ ràng thay vì dựa vào mặc định:

~~~python
from lxml import etree

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
    recover=False,
)

root = etree.fromstring(xml_bytes, parser=parser)
~~~

Không bật `huge_tree` cho input không tin cậy vì tùy chọn này nới một số giới hạn bảo vệ. `no_network=True` không thay thế việc tắt entity resolution và DTD loading. Không gọi `tree.xinclude()` với tài liệu không tin cậy nếu chưa có chính sách riêng cho tài nguyên được include.

## 7. Ví dụ .NET: XmlReaderSettings

Trong .NET, hãy dùng `XmlReader` với DTD bị cấm, resolver null và giới hạn ký tự:

~~~csharp
var settings = new XmlReaderSettings
{
    DtdProcessing = DtdProcessing.Prohibit,
    XmlResolver = null,
    MaxCharactersInDocument = 1_000_000,
    MaxCharactersFromEntities = 10_000
};

using var reader = XmlReader.Create(inputStream, settings);
var document = new XmlDocument
{
    XmlResolver = null
};
document.Load(reader);
~~~

`DtdProcessing.Prohibit` khiến tài liệu có DTD bị từ chối; `XmlResolver = null` ngăn resolver tải tài nguyên ngoài. Giới hạn ký tự là lớp bổ sung cho tài liệu và entity. Cần điều chỉnh giá trị theo hợp đồng API, đồng thời đặt giới hạn byte ở tầng HTTP hoặc file trước khi tạo reader.

## 8. Schema validation, XInclude và XSLT

Validation bằng XSD có thể hữu ích để kiểm tra cấu trúc, nhưng schema cũng có thể tham chiếu schema khác qua `include` hoặc `import`. Không cho tài liệu XML tự quyết định nơi server tải schema. Cấu hình schema resolver để chỉ đọc từ tập schema tin cậy được đóng gói cùng ứng dụng hoặc từ kho nội bộ có kiểm soát.

XInclude là bước xử lý riêng; nếu không cần, không bật hoặc không gọi API xử lý XInclude. Nếu nghiệp vụ cần include, chỉ cho phép tài nguyên từ một tập nguồn cố định, kiểm tra đường dẫn sau canonicalization và không cho phép URI tùy ý.

XSLT cũng cần chính sách riêng. Tùy processor, stylesheet có thể đọc file, tải URL hoặc gọi extension function. Không chạy stylesheet do người dùng cung cấp bằng quyền của ứng dụng. Nếu cần transform, dùng stylesheet tin cậy, bật secure processing, chặn external document access và extension function không cần thiết.

## 9. XML namespace, XPath và dữ liệu sau parse

Namespace là một phần của tên mở rộng XML. Khi kiểm tra root hoặc phần tử quan trọng, so sánh namespace URI và local name theo hợp đồng, không chỉ so sánh prefix. Prefix có thể được thay đổi mà không làm thay đổi namespace URI.

Nếu ứng dụng tạo XPath từ input bằng cách nối chuỗi, có thể phát sinh XPath injection. Dùng variable binding nếu thư viện hỗ trợ; nếu không, ánh xạ lựa chọn người dùng qua allowlist và không ghép biểu thức tùy ý. XPath an toàn không thay thế XML parser an toàn: cả hai là hai lớp khác nhau.

Sau khi parse, coi mọi text và attribute value là dữ liệu không tin cậy. Không đưa chúng trực tiếp vào HTML, JavaScript, SQL hoặc shell. Khi trả XML, dùng XML serializer để escape text và attribute theo cú pháp XML; không nối chuỗi để tự tạo tag hoặc attribute. Khi chuyển sang JSON hoặc HTML, serialize/encode theo định dạng đích.

Không deserialize trực tiếp XML thành object có thể kích hoạt constructor, type metadata hoặc hành vi tùy ý nếu thư viện hỗ trợ polymorphic type resolution. Ánh xạ XML sang DTO hoặc cấu trúc dữ liệu giới hạn, rồi validate field và quyền nghiệp vụ.

## 10. Xử lý lỗi và vận hành

Khi XML không hợp lệ hoặc vi phạm giới hạn, trả lỗi chung đủ để client sửa request, ví dụ mã lỗi và vị trí field nếu có thể xác định an toàn. Không trả stack trace, đường dẫn file, system identifier, nội dung entity hoặc thông tin cấu hình parser ra client.

Log nên ghi endpoint, mã tương quan, loại lỗi parse, kích thước byte, thời gian xử lý và giới hạn bị vi phạm. Tránh ghi toàn bộ XML vì payload có thể chứa dữ liệu cá nhân, token hoặc nội dung nhạy cảm. Cần giới hạn quyền đọc log và thời gian lưu.

Theo dõi tỷ lệ parse lỗi, request bị từ chối do DTD/entity, thời gian parse, CPU, memory, kích thước tài liệu và số request parse đồng thời. Các chỉ số này giúp phát hiện tấn công tài nguyên và ngưỡng quá thấp gây ảnh hưởng request hợp lệ.

Cập nhật parser và thư viện XML thường xuyên. Hành vi mặc định có thể thay đổi giữa phiên bản hoặc provider; cấu hình bảo mật cần được kiểm thử lại sau nâng cấp. Tốt nhất có bài kiểm thử tự động chứng minh parser không truy cập file/network và từ chối DTD/entity ngoài chính sách.

## 11. Lỗi cấu hình thường gặp

| Cách làm sai | Rủi ro | Cách xử lý phù hợp |
|---|---|---|
| Dùng parser mặc định với XML không tin cậy | External entity hoặc DTD có thể được xử lý ngoài ý muốn | Cấu hình rõ DTD, entity và resolver trước khi parse |
| Chỉ tắt external general entity | Parameter entity hoặc DTD loading vẫn có thể hoạt động | Tắt DTD và mọi external entity; chặn external access |
| Chỉ đặt `no_network` | Có thể chưa chặn truy cập file hoặc entity expansion nội bộ | Kết hợp tắt entity/DTD, resolver và resource limits |
| Chỉ tắt entity expansion | Parser vẫn có thể tải external resource hoặc xử lý cấu trúc tốn tài nguyên | Tắt DTD, external access và giới hạn kích thước/độ sâu |
| Bắt lỗi cấu hình rồi tiếp tục bằng default | Parser có thể chạy với thiết lập yếu hơn dự kiến | Fail closed nếu không áp dụng được feature bắt buộc |
| Tin streaming parser tự an toàn | Input vẫn có thể chứa DTD, entity hoặc quá nhiều event | Cấu hình parser và đếm byte, depth, event, thời gian |
| Tin XSD do tài liệu gửi kèm | Parser có thể tải schema từ URL do người dùng điều khiển | Chỉ dùng schema tin cậy, resolver giới hạn |
| Tắt XXE nhưng gọi XInclude/XSLT tự do | Bước xử lý sau parse vẫn có thể tải tài nguyên | Cấu hình riêng XInclude, schema và transformer |

## 12. Checklist parse XML an toàn

- [ ] Xác định nguồn XML và coi nội dung là không tin cậy, kể cả khi đến từ đối tác hoặc kho dữ liệu nội bộ.
- [ ] Đặt byte limit và timeout trước khi parser nhận toàn bộ input.
- [ ] Từ chối DTD nếu chức năng không cần DTD.
- [ ] Tắt external general entity, external parameter entity và external DTD loading.
- [ ] Chặn parser truy cập filesystem và network; cấu hình resolver từ chối hoặc chỉ ánh xạ nguồn tin cậy.
- [ ] Không bật XInclude; nếu cần, áp dụng allowlist nguồn include riêng.
- [ ] Dùng schema tin cậy; chặn schema import/include từ URL không được phép.
- [ ] Cấu hình XSLT riêng, chặn external document access và extension function không cần thiết.
- [ ] Bật secure processing và giữ các giới hạn mặc định an toàn; không bật chế độ nới giới hạn cho input không tin cậy.
- [ ] Giới hạn độ sâu, số node/event, attribute, text length, CPU, memory và concurrency.
- [ ] Fail closed nếu parser không hỗ trợ feature bảo vệ bắt buộc.
- [ ] Validate root, namespace, schema nghiệp vụ, field và quyền sau parse.
- [ ] Dùng XML serializer khi xuất; encode lại theo context nếu chuyển sang HTML, JSON, SQL hoặc shell.
- [ ] Kiểm thử XXE file/network, external parameter entity, entity expansion, XInclude, schema fetch, tài liệu sâu/lớn và parser upgrade.
- [ ] Không trả hoặc log payload XML, entity content, credential hay stack trace không cần thiết.

Parse XML an toàn là sự kết hợp giữa cấu hình parser, giới hạn tài nguyên và validation nghiệp vụ. Tắt DTD/external entity và chặn resolver giúp ngăn XML điều khiển server truy xuất tài nguyên; giới hạn byte, độ sâu và thời gian giúp chống cạn tài nguyên; kiểm tra schema và quyền giúp bảo đảm dữ liệu sau parse đúng với chức năng. Hãy xác minh các kiểm soát này trên đúng parser provider và phiên bản đang chạy, vì một cờ cấu hình không thể thay thế việc hiểu toàn bộ pipeline xử lý XML.
