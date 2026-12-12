# Giới hạn entity expansion và document size

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **XML context**. Nội dung hướng dẫn kiểm soát tài nguyên khi ứng dụng tiếp nhận và phân tích XML không tin cậy. Một tài liệu XML có thể nhỏ khi truyền nhưng tạo ra lượng dữ liệu lớn sau khi parser mở rộng entity; cũng có thể chứa cấu trúc rất sâu, quá nhiều node, thuộc tính hoặc văn bản dài khiến CPU, bộ nhớ và thời gian xử lý tăng mạnh.

Giới hạn cần được thực thi trong parser và trên luồng nhận dữ liệu, trước khi ứng dụng phải cấp phát tài nguyên lớn. Chính sách cần bao gồm entity expansion, kích thước đầu vào, kích thước văn bản sau giải mã/giải nén, độ sâu và số lượng cấu trúc XML, thời gian parse và tài nguyên của worker. Tắt external entity/DTD khi không cần là biện pháp nền tảng; chỉ đặt một ngưỡng kích thước file không đủ để ngăn mọi kiểu XML resource exhaustion.

## 1. Vì sao XML cần giới hạn riêng?

XML là định dạng có cấu trúc và có thể chứa khai báo kiểu tài liệu (DTD), entity, namespace, attribute, phần tử lồng nhau và tham chiếu tới tài nguyên bên ngoài. Parser có thể phải thực hiện nhiều công việc trước khi ứng dụng nhìn thấy cây DOM hoặc nhận được sự kiện từ parser.

Các rủi ro thường gặp:

- **Entity expansion:** một entity tham chiếu tới entity khác, khiến lượng văn bản sau mở rộng tăng theo cấp số nhân hoặc vượt xa kích thước tài liệu ban đầu.
- **External entity resolution:** parser truy cập file hoặc URL được khai báo trong XML, gây đọc tài nguyên nội bộ, SSRF hoặc làm chậm xử lý bằng I/O mạng.
- **Deep nesting:** phần tử lồng nhau quá sâu làm tăng bộ nhớ, chi phí đệ quy hoặc gây lỗi stack.
- **Excessive nodes/attributes:** tài liệu chứa quá nhiều phần tử, thuộc tính, namespace hoặc node nhỏ, tạo ra rất nhiều object trong DOM.
- **Huge text/attribute values:** một text node hoặc attribute có kích thước rất lớn làm parser và mã nghiệp vụ cấp phát bộ nhớ lớn.
- **Compressed XML:** payload nén nhỏ nhưng giải nén thành dữ liệu lớn trước khi parser xử lý.
- **Expensive validation/transformation:** schema, XSLT, XPath hoặc logic nghiệp vụ chạy trên tài liệu lớn và phức tạp có thể tiêu thụ CPU đáng kể.

Một XML có thể hợp lệ về cú pháp nhưng vẫn không phù hợp với ngân sách tài nguyên của endpoint. Validation theo schema chỉ kiểm tra cấu trúc và quy tắc dữ liệu; nó không tự động bảo đảm tài liệu có kích thước hoặc độ phức tạp an toàn.

## 2. Hiểu entity và entity expansion

Entity là cơ chế XML cho phép một tên đại diện cho một chuỗi hoặc một nội dung được định nghĩa. XML có predefined entities như &amp;, &lt;, &gt;, &quot; và &apos;. Tài liệu cũng có thể khai báo internal entity trong DTD, hoặc khai báo external entity tham chiếu tới tài nguyên bên ngoài.

Ví dụ internal entity đơn giản:

~~~xml
<!DOCTYPE note [
  <!ENTITY product "Sản phẩm mẫu">
]>
<note>
  <title>&product;</title>
</note>
~~~

Khi parser mở rộng entity, giá trị &product; được thay bằng nội dung đã khai báo. Với một entity đơn giản, chi phí nhỏ. Nhưng nếu các entity tham chiếu lồng nhau, một số khai báo có thể khiến số lượng ký tự sau mở rộng tăng rất nhanh.

Minh họa khái niệm:

~~~text
ENTITY_A -> "một chuỗi"
ENTITY_B -> ENTITY_A + ENTITY_A
ENTITY_C -> ENTITY_B + ENTITY_B
ENTITY_D -> ENTITY_C + ENTITY_C
...
~~~

Mỗi cấp có thể nhân đôi lượng dữ liệu được tạo ra. Một tài liệu có kích thước nhỏ trên mạng có thể buộc parser tạo ra lượng văn bản rất lớn. Đây thường được gọi là entity expansion attack hoặc "Billion Laughs" khi mức khuếch đại cực lớn.

Không cần phải có entity expansion mới gây cạn kiệt tài nguyên. Một tài liệu có hàng triệu node nhỏ, hàng nghìn cấp lồng nhau hoặc một text node khổng lồ cũng có thể gây quá tải. Vì vậy, entity limit phải đi cùng document size limit và structural limits.

### Hai nhóm entity cần phân biệt

| Nhóm | Nguồn nội dung | Rủi ro chính |
|---|---|---|
| Internal entity | Nội dung được khai báo bên trong DTD của tài liệu. | Expansion lớn, đệ quy hoặc chuỗi tham chiếu phức tạp. |
| External entity | Tài nguyên bên ngoài được tham chiếu qua URI hoặc đường dẫn. | Truy cập file/mạng ngoài ý muốn, SSRF, rò rỉ dữ liệu và trì hoãn parse. |

External DTD và external parameter entity cũng có thể khiến parser tải thêm nội dung. Nếu ứng dụng không cần DTD hoặc external entity, hãy tắt chúng ở parser. Không dựa vào việc chỉ kiểm tra URL hoặc chặn một vài URI scheme trong nội dung XML.

## 3. Chính sách an toàn mặc định cho XML không tin cậy

Đối với API nhận XML từ người dùng hoặc hệ thống bên ngoài, hãy bắt đầu từ chính sách tối thiểu:

- Từ chối DTD nếu chức năng không cần DTD.
- Tắt external general entities và external parameter entities.
- Không cho parser tải external DTD hoặc resolve external schema từ URL do tài liệu cung cấp.
- Tắt XInclude nếu ứng dụng không sử dụng tính năng này.
- Bật secure processing và các giới hạn parser có hỗ trợ.
- Đặt giới hạn byte của request trước parser và giới hạn ký tự sau giải mã.
- Giới hạn entity expansion, độ sâu, số lượng node/attribute và kích thước từng giá trị.
- Ưu tiên parser streaming cho tài liệu lớn; tránh dựng DOM toàn bộ nếu không cần.
- Giới hạn thời gian, CPU, bộ nhớ và số tác vụ parse đồng thời.

Nếu sản phẩm bắt buộc cần DTD hoặc entity, hãy xác định chính xác mục đích, nguồn tài liệu tin cậy, tập khai báo cho phép và ngân sách mở rộng. Không bật DTD toàn cục chỉ để hỗ trợ một loại file hiếm. Có thể dùng cấu hình parser riêng cho luồng nghiệp vụ đặc biệt, với danh sách tài nguyên và giới hạn chặt chẽ.

Không xóa chuỗi DOCTYPE bằng regex để "vô hiệu hóa" DTD. XML có quy tắc lexical và encoding riêng; việc lọc chuỗi trước parse có thể bỏ sót dạng biểu diễn khác hoặc làm hỏng tài liệu. Hãy cấu hình parser để từ chối tính năng không được phép.

## 4. Các chiều giới hạn cần đặt

Một chính sách đầy đủ phải kiểm soát cả dữ liệu truyền vào, nội dung sau biến đổi và cấu trúc được parser tạo ra.

| Giới hạn | Đo lường | Mục đích |
|---|---|---|
| Request body bytes | Byte thực nhận từ HTTP stream. | Ngăn payload lớn chiếm băng thông, buffer và storage tạm. |
| Decompressed bytes | Byte sau giải nén gzip hoặc định dạng nén khác. | Ngăn compressed payload mở rộng quá lớn. |
| XML characters | Số ký tự sau giải mã theo encoding. | Kiểm soát lượng văn bản parser xử lý. |
| Entity expansion count | Số lần hoặc số entity được mở rộng, tùy parser. | Ngăn expansion quá nhiều. |
| Total entity expansion size | Tổng kích thước nội dung entity sau mở rộng. | Ngăn amplification vượt ngân sách. |
| Single entity size | Kích thước một entity hoặc giá trị được thay thế. | Ngăn một entity đơn lẻ quá lớn. |
| Element depth | Độ sâu lồng nhau lớn nhất. | Ngăn stack/memory tăng do nesting. |
| Element count | Tổng số element. | Giới hạn số node và chi phí duyệt. |
| Attribute count/size | Số attribute và độ dài từng giá trị. | Ngăn element có quá nhiều hoặc quá lớn thuộc tính. |
| Text node size | Kích thước từng text node và tổng văn bản. | Ngăn node khổng lồ hoặc lượng text tích lũy lớn. |
| Namespace count | Số namespace declaration hoặc prefix được dùng. | Kiểm soát metadata và độ phức tạp. |
| Parse time | Thời gian wall-clock và CPU. | Ngăn parser chiếm worker quá lâu. |
| Concurrent parses | Số tài liệu đang parse cùng lúc. | Bảo vệ tổng bộ nhớ và CPU của dịch vụ. |

Không phải parser nào cũng cung cấp tất cả các giới hạn dưới dạng một thuộc tính cấu hình. Khi parser thiếu một giới hạn, hãy cân nhắc streaming parser với bộ đếm sự kiện, giới hạn request ở gateway, worker có quota hoặc từ chối định dạng/cấu trúc không cần thiết. Không giả định rằng một thuộc tính maxDocumentSize chung tồn tại trong mọi thư viện.

### Đặt giới hạn theo ngân sách tài nguyên

Ngưỡng thực tế phải dựa trên nghiệp vụ và hạ tầng. Ví dụ, endpoint nhận một XML metadata nhỏ có thể giới hạn chặt hơn endpoint nhập dữ liệu theo lô. Không lấy một giá trị mặc định áp dụng cho mọi loại tài liệu.

Một chính sách minh họa:

| Tham số | Ngưỡng giả định | Phạm vi |
|---|---:|---|
| MAX_REQUEST_BYTES | 2 MiB | HTTP body trước parse. |
| MAX_DECOMPRESSED_BYTES | 4 MiB | Payload sau giải nén. |
| MAX_XML_CHARACTERS | 2.000.000 | Ký tự XML sau giải mã. |
| MAX_ELEMENT_DEPTH | 64 | Độ sâu element tối đa. |
| MAX_ELEMENTS | 50.000 | Tổng số element. |
| MAX_ATTRIBUTES_PER_ELEMENT | 32 | Số attribute trên mỗi element. |
| MAX_ATTRIBUTE_CHARS | 8.192 | Độ dài một attribute value. |
| MAX_TOTAL_TEXT_CHARS | 1.000.000 | Tổng nội dung text. |
| MAX_ENTITY_EXPANSIONS | 0 khi DTD bị cấm | Entity expansion không được phép. |
| MAX_PARSE_SECONDS | 5 giây | Thời gian xử lý trong worker. |

Các con số trên chỉ là ví dụ để minh họa cách biểu diễn chính sách. Hãy đo tài liệu hợp lệ điển hình, đỉnh tải, mức tiêu thụ bộ nhớ của parser và yêu cầu nghiệp vụ trước khi chọn ngưỡng production. Ngưỡng cần được cấu hình tập trung, ghi rõ đơn vị và được kiểm thử tại ranh giới.

## 5. Giới hạn byte trước khi parse

Đặt giới hạn ở reverse proxy/API gateway và ứng dụng. Gateway có thể từ chối request body quá lớn trước khi nó tới ứng dụng; ứng dụng vẫn phải tự đếm byte thực nhận để không phụ thuộc hoàn toàn vào cấu hình của proxy.

Không chỉ tin Content-Length. Header có thể thiếu, không chính xác hoặc request có thể được truyền theo chunked transfer. Hãy đếm byte trong stream và dừng ngay khi vượt ngưỡng.

Pseudocode:

~~~js
async function readXmlBody(stream, maxBytes) {
  const chunks = [];
  let totalBytes = 0;

  for await (const chunk of stream) {
    totalBytes += chunk.byteLength;

    if (totalBytes > maxBytes) {
      throw new Error("XML_REQUEST_TOO_LARGE");
    }

    chunks.push(chunk);
  }

  return concatenateBytes(chunks, totalBytes);
}
~~~

Ví dụ chỉ minh họa kiểm tra byte. Với tài liệu lớn, không nên tích lũy toàn bộ chunks vào RAM; hãy chuyển stream tới parser hoặc vùng tạm có quota. Nếu parser hỗ trợ incremental input, hãy kiểm tra giới hạn trong khi đọc. Nếu cần buffer toàn bộ tài liệu, ngân sách phải tính cả buffer, bản sao dữ liệu, object DOM và bộ nhớ của các bước sau.

### Encoding và character count

Byte count và character count là hai đại lượng khác nhau. Một ký tự Unicode có thể chiếm nhiều byte trong UTF-8. Parser cũng có thể nhận encoding được khai báo trong XML hoặc encoding được chỉ định bởi transport. Hãy quy định encoding được chấp nhận, xử lý BOM và từ chối byte sequence không hợp lệ theo hợp đồng.

Giới hạn byte cần được kiểm tra trước hoặc trong decode. Giới hạn ký tự được áp dụng sau khi giải mã theo encoding. Không đếm số code unit của một ngôn ngữ lập trình rồi coi đó luôn là số Unicode code point hoặc số ký tự hiển thị; chọn đơn vị phù hợp với giới hạn parser và giao diện.

## 6. Giới hạn dữ liệu sau giải nén

Nếu endpoint nhận XML nén, cần kiểm tra cả kích thước compressed input và decompressed output. Giới hạn file nén đơn lẻ không ngăn được một payload nhỏ mở rộng thành tài liệu XML rất lớn.

Quy trình nên có:

1. Giới hạn byte compressed body khi nhận.
2. Giải nén theo stream, đếm byte đầu ra và dừng khi vượt MAX_DECOMPRESSED_BYTES.
3. Giới hạn số lớp nén hoặc từ chối định dạng nén lồng nhau nếu nghiệp vụ không cần.
4. Chuyển stream đã giải nén sang parser có giới hạn XML riêng.
5. Áp dụng timeout và quota cho cả giải nén lẫn parse.

Không giải nén toàn bộ vào bộ nhớ rồi mới kiểm tra kích thước. Cần đếm output trong quá trình giải nén. Nếu có nhiều lớp nén, ngân sách tổng phải áp dụng xuyên suốt; không reset giới hạn ở mỗi lớp.

## 7. Giới hạn entity expansion và external entity

### Khi không cần DTD

Cấu hình parser từ chối DTD và không resolve external entity. Đây là lựa chọn đơn giản và an toàn cho phần lớn API XML chỉ cần dữ liệu element/attribute.

Khi DTD bị cấm, entity mở rộng tùy chỉnh trong DTD cũng không được chấp nhận. Các predefined entity và character reference chuẩn của XML vẫn được parser xử lý theo quy tắc định dạng.

### Khi buộc phải hỗ trợ entity

Nếu yêu cầu nghiệp vụ thực sự cần DTD hoặc entity, hãy áp dụng giới hạn ở nhiều lớp:

- Chỉ cho phép DTD hoặc entity từ nguồn tin cậy được kiểm soát.
- Tắt external general/parameter entities nếu không cần truy cập bên ngoài.
- Giới hạn số lần expansion, tổng kích thước expansion và kích thước mỗi entity.
- Giới hạn độ sâu tham chiếu hoặc phát hiện chu trình entity theo khả năng parser.
- Từ chối expansion vượt ngân sách trước khi tạo lượng nội dung lớn.
- Không cho phép parser truy cập filesystem hoặc mạng ngoài danh sách tài nguyên được phép.
- Ghi nhận loại giới hạn bị vượt mà không lưu toàn bộ tài liệu.

Không chỉ đặt ngưỡng số lần expansion. Một entity có thể chứa một chuỗi rất lớn; ngược lại, nhiều entity nhỏ có thể cộng dồn thành tổng lượng dữ liệu quá lớn. Cần giới hạn cả số lượng lẫn kích thước.

### External entity là một ranh giới mạng và filesystem

Nếu parser có thể resolve URI bên ngoài, XML không còn chỉ là dữ liệu. Nó có thể yêu cầu parser đọc file cục bộ hoặc truy cập URL. Điều này tạo nguy cơ XXE và SSRF. Hãy tắt resolver mặc định, từ chối external resource hoặc cung cấp resolver chỉ đọc từ một kho tài nguyên cố định, đã xác thực và có quota.

Không cho phép tài liệu tự quyết định URL schema, DTD hoặc entity resolver. Nếu schema validation cần tài nguyên ngoài, hãy tải schema tin cậy từ cấu hình ứng dụng và dùng resolver đóng (closed resolver) không truy cập mạng tùy ý.

## 8. Giới hạn cấu trúc document

Document size limit cần đi cùng giới hạn cấu trúc vì DOM có overhead lớn hơn nhiều so với byte XML ban đầu. Một tài liệu có nhiều node nhỏ có thể tạo ra số lượng object và liên kết trong bộ nhớ rất lớn.

Nên kiểm soát:

- **Element depth:** độ sâu tối đa của cây.
- **Element count:** tổng số phần tử.
- **Attributes per element:** số attribute trên mỗi phần tử.
- **Attribute value length:** độ dài tối đa của một giá trị.
- **Total attribute characters:** tổng số ký tự attribute.
- **Text node length:** độ dài tối đa của một text node.
- **Total text characters:** tổng văn bản sau entity expansion.
- **Namespace declarations:** số lượng và độ dài prefix/URI.
- **Comment/processing instruction count:** nếu ứng dụng không cần, có thể giới hạn hoặc bỏ qua theo parser.
- **Name length:** giới hạn độ dài element/attribute name nếu parser hỗ trợ.

Giới hạn depth cần được thực thi ngay khi parser đi xuống cây, trước khi ứng dụng đệ quy duyệt DOM. Giới hạn element/attribute/text nên được đếm khi nhận sự kiện parser hoặc qua parser-level limits. Nếu chỉ duyệt DOM sau khi parse xong, phần lớn bộ nhớ đã được cấp phát.

Không dùng giới hạn node count thay cho giới hạn depth, hoặc ngược lại. Một tài liệu có ít node nhưng nesting rất sâu có thể gây lỗi stack; một tài liệu phẳng có hàng triệu node có thể tiêu thụ nhiều heap dù depth thấp.

## 9. DOM parser và streaming parser

DOM parser tạo cây tài liệu trong bộ nhớ. Cách này thuận tiện khi cần truy vấn nhiều vị trí hoặc chỉnh sửa tài liệu, nhưng có thể tạo nhiều object và giữ toàn bộ nội dung trong RAM.

Streaming parser như SAX, StAX hoặc XmlReader phát sự kiện theo tiến trình đọc. Ứng dụng có thể xử lý từng phần tử và giải phóng dữ liệu cũ, giảm nhu cầu giữ toàn bộ document. Tuy vậy, streaming parser không tự động an toàn nếu không giới hạn:

- Tổng byte/character vẫn có thể quá lớn.
- Số lượng sự kiện/node vẫn có thể quá nhiều.
- Một text node hoặc attribute vẫn có thể rất lớn.
- Entity expansion hoặc external resource vẫn cần được tắt/giới hạn.
- Handler ứng dụng có thể tích lũy mọi record vào một collection, làm mất lợi ích streaming.
- CPU có thể bị tiêu tốn bởi schema validation hoặc logic xử lý mỗi event.

Chọn DOM khi tài liệu nhỏ, có giới hạn chặt và ứng dụng thật sự cần random access. Chọn streaming khi dữ liệu có thể lớn hoặc xử lý tuần tự là đủ. Dù dùng loại parser nào, hãy áp dụng parser settings và resource limits ngay từ đầu.

## 10. Ví dụ cấu hình Java

Với Java JAXP, có thể cấu hình DocumentBuilderFactory để bật secure processing, từ chối DOCTYPE và chặn external access. Ví dụ sau minh họa một cấu hình DOM cho XML không cần DTD:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();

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

factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

DocumentBuilder builder = factory.newDocumentBuilder();
builder.setEntityResolver((publicId, systemId) -> {
    throw new org.xml.sax.SAXException("External entities are disabled");
});
~~~

Các feature URI và thuộc tính được hỗ trợ tùy parser implementation. Nếu cấu hình bảo mật quan trọng không được hỗ trợ, ứng dụng nên fail startup hoặc từ chối parse; không bỏ qua exception rồi tiếp tục với parser mặc định. setExpandEntityReferences(false) không nên được xem là biện pháp duy nhất để chặn XXE/entity expansion. Hãy giữ các thiết lập DTD/external access ở trạng thái đóng và kiểm thử với parser thực tế trong môi trường triển khai.

JAXP cũng có các giới hạn implementation-specific cho entity expansion, kích thước entity, tổng kích thước entity và độ sâu element. Có thể cấu hình các thuộc tính JAXP tương ứng theo phiên bản/runtime đang dùng, ví dụ nhóm thuộc tính jdk.xml.* hoặc thuộc tính tương đương của parser. Tên, cách đặt và giá trị mặc định có thể khác nhau; kiểm tra tài liệu của JDK và parser đang triển khai. Không coi một system property tùy chọn là thay thế cho giới hạn request body và structural limits ở ứng dụng.

## 11. Ví dụ cấu hình .NET XmlReader

Trong .NET, dùng XmlReaderSettings với DTD bị cấm, resolver tắt và giới hạn số ký tự. Ví dụ:

~~~csharp
using System.Xml;

var settings = new XmlReaderSettings
{
    DtdProcessing = DtdProcessing.Prohibit,
    XmlResolver = null,
    MaxCharactersInDocument = 2_000_000,
    MaxCharactersFromEntities = 10_000,
    CheckCharacters = true
};

using var reader = XmlReader.Create(inputStream, settings);

while (reader.Read())
{
    // Xử lý từng node; không tích lũy vô hạn vào bộ nhớ.
}
~~~

MaxCharactersInDocument giới hạn số ký tự tài liệu parser xử lý; MaxCharactersFromEntities giới hạn ký tự đến từ entity expansion. Khi DTD bị cấm, entity tùy chỉnh trong DTD không được xử lý. XmlResolver = null ngăn resolver truy cập tài nguyên ngoài. Hãy đặt thêm giới hạn byte của stream trước parser, timeout, giới hạn depth/node trong logic streaming và quota của worker.

Không nâng MaxCharactersInDocument chỉ để một file bất thường parse thành công. Nếu nghiệp vụ cần tài liệu lớn, thiết kế endpoint import riêng với streaming, quota và kiểm soát concurrency thay vì mở rộng ngưỡng cho mọi request.

## 12. Schema validation, XSLT và XPath cũng cần giới hạn

Một tài liệu có thể nhỏ nhưng việc xác thực hoặc chuyển đổi nó vẫn tốn tài nguyên. Schema và stylesheet cũng là đầu vào cần được tin cậy và quản lý.

- Chỉ dùng schema/XSLT do ứng dụng quản lý; không tải schema hoặc stylesheet tùy ý từ URL trong XML.
- Tắt external DTD/schema access và resolver không cần thiết.
- Giới hạn thời gian và bộ nhớ cho validation/transformation.
- Tránh XPath expression do người dùng cung cấp nếu không có sandbox, allowlist và giới hạn thực thi.
- Không chạy XSLT có quyền truy cập file/network hoặc extension function tùy ý trên tài liệu không tin cậy.
- Cache schema đã biên dịch và được kiểm tra thay vì biên dịch lại từ nguồn không tin cậy mỗi request.
- Đặt giới hạn số lần validation/transformation đồng thời.

Nếu một endpoint chỉ cần trích xuất một vài field, hãy cân nhắc streaming parser thay vì dựng DOM, validate toàn bộ schema và chạy XPath phức tạp. Dùng đúng mức xử lý mà nghiệp vụ yêu cầu.

## 13. Xử lý khi vượt giới hạn

Khi bất kỳ giới hạn nào bị vượt, dừng parse và từ chối toàn bộ tài liệu theo hợp đồng API. Không tiếp tục xử lý một phần document như thể nó đã hợp lệ.

Quy trình nên gồm:

1. Ngừng đọc stream hoặc dừng parser ngay khi phát hiện vượt ngưỡng.
2. Đóng stream, reader và parser theo API; hủy tác vụ nếu cần.
3. Xóa file tạm hoặc giải phóng buffer; không đưa document chưa hoàn chỉnh vào queue xử lý tiếp.
4. Giải phóng quota/reservation đã cấp và cập nhật trạng thái job.
5. Trả lỗi có cấu trúc, ví dụ 413 Payload Too Large cho request body quá lớn hoặc mã lỗi nghiệp vụ cho entity/depth/node limit.
6. Ghi mã lý do như XML_ENTITY_LIMIT, XML_DEPTH_LIMIT hoặc XML_DOCUMENT_TOO_LARGE.
7. Không ghi toàn bộ XML, secret, nội dung entity hoặc dữ liệu cá nhân vào log.

Không phản hồi chi tiết cấu hình parser hoặc đường dẫn tài nguyên nội bộ cho client. Thông báo bên ngoài có thể tổng quát; log nội bộ ghi mã giới hạn, request ID, số liệu đã quan sát và phiên bản parser.

Nếu parser timeout hoặc worker bị hủy, xác minh tài nguyên đã được giải phóng. Nếu xử lý theo batch, xác định rõ batch nguyên tử hay từng record độc lập; không để một document bị từ chối nhưng một phần record vẫn được commit ngoài ý muốn.

## 14. Kiểm thử entity expansion và document size

Kiểm thử phải chạy với đúng parser, phiên bản runtime và cấu hình production. Một test chỉ kiểm tra regex hoặc chuỗi đầu vào không đủ chứng minh parser thực thi giới hạn.

### Kiểm thử entity

- Tài liệu không có DTD và chỉ dùng predefined entity hợp lệ.
- Tài liệu có DOCTYPE khi chính sách cấm DTD; parser phải từ chối.
- Internal entity đơn giản nếu use case cho phép; xác minh giới hạn expansion.
- Chuỗi entity tham chiếu lồng nhau; xác minh parser dừng trước khi vượt ngân sách.
- External general entity và external parameter entity; xác minh không có file/network access.
- External DTD và schema URI; xác minh resolver không truy cập tài nguyên ngoài.
- Entity không hợp lệ, tham chiếu không tồn tại hoặc khai báo đệ quy; xác minh lỗi được xử lý an toàn.

### Kiểm thử kích thước và cấu trúc

- Body ngay dưới, đúng bằng và vượt MAX_REQUEST_BYTES.
- Compressed payload nhỏ nhưng decompressed output vượt ngưỡng.
- XML ngay dưới, đúng bằng và vượt character limit.
- Element depth tại ngưỡng và sâu hơn một cấp.
- Tổng element/node, attribute count và tổng text tại/vượt ngưỡng.
- Một attribute hoặc text node rất dài.
- Nhiều namespace declaration, comment hoặc processing instruction nếu parser xử lý chúng.
- Encoding UTF-8 hợp lệ, BOM, encoding được hỗ trợ và byte sequence lỗi.
- Tài liệu có cấu trúc phẳng với nhiều node so với tài liệu ít node nhưng lồng sâu.

### Kiểm thử vận hành

- Nhiều request parse đồng thời để xác minh concurrency limit.
- Request truyền chậm hoặc bị ngắt giữa chừng.
- Parser timeout hoặc worker bị hủy.
- Schema validation/XSLT chậm hoặc nguồn schema ngoài bị chặn.
- Cleanup file tạm, buffer, quota và queue sau lỗi.
- Log chỉ ghi metadata cần thiết, không ghi raw XML hoặc dữ liệu nhạy cảm.

Mỗi test cần xác minh cả kết quả và mức tài nguyên: thời gian parse, heap/RAM, CPU, số node được xử lý và trạng thái cleanup. Đặt timeout cho test để trường hợp regression không làm treo pipeline CI.

## 15. Quan sát và vận hành

Theo dõi các chỉ số theo loại endpoint và parser:

- Số request XML được nhận, từ chối và parse thành công.
- Số lần từ chối theo từng giới hạn: bytes, entity, depth, nodes, text và timeout.
- Kích thước body trung vị, percentile cao và kích thước sau giải nén.
- Thời gian parse và validation.
- Mức heap/RAM, CPU và số parser đang chạy đồng thời.
- Số lần external resource resolution bị chặn.
- Số tác vụ bị hủy, timeout hoặc cleanup thất bại.

Log nên lưu parser implementation/version, cấu hình policy version, request ID, tenant/principal đã giảm định danh, mã lỗi và số liệu giới hạn. Tránh ghi nội dung XML thô hoặc URI có thể chứa token/secret. Nếu cần lưu mẫu để điều tra, phải có quy trình redaction, kiểm soát truy cập và retention phù hợp.

Khi nâng cấp JDK, .NET runtime hoặc XML parser, chạy lại test suite giới hạn vì mặc định và hành vi bảo mật có thể thay đổi. Cấu hình cần được kiểm tra trong môi trường khởi động thực tế; một feature không được hỗ trợ không được âm thầm làm giảm bảo vệ.

## 16. Sai lầm thường gặp

- **Chỉ giới hạn kích thước file:** entity expansion hoặc cấu trúc nhiều node có thể tạo chi phí lớn hơn kích thước đầu vào.
- **Chỉ tắt external entity:** internal entity expansion vẫn cần bị cấm hoặc giới hạn nếu DTD được hỗ trợ.
- **Chỉ giới hạn số entity:** một entity lớn hoặc tổng expansion lớn vẫn có thể vượt ngân sách.
- **Chỉ kiểm tra sau khi tạo DOM:** bộ nhớ đã bị tiêu thụ trước khi ứng dụng đếm node/depth.
- **Tin Content-Length:** stream thực nhận có thể khác hoặc header có thể không tồn tại.
- **Giới hạn compressed bytes nhưng quên decompressed bytes:** payload nén có thể mở rộng mạnh.
- **Dùng streaming nhưng tích lũy toàn bộ node vào collection:** ứng dụng tự tạo lại vấn đề bộ nhớ mà streaming đáng lẽ giảm.
- **Dùng regex để xóa DOCTYPE:** lọc văn bản không thay thế cấu hình parser đúng chuẩn.
- **Bỏ qua lỗi cấu hình parser:** ứng dụng tiếp tục với mặc định không an toàn khi feature bảo vệ không được hỗ trợ.
- **Tin schema validation là giới hạn tài nguyên:** validation và transformation cũng có thể tốn CPU/bộ nhớ.
- **Không cleanup khi parser lỗi:** file tạm, quota và worker có thể bị giữ lại.
- **Log raw XML để debug:** log có thể trở thành nơi rò rỉ dữ liệu nhạy cảm hoặc chứa nội dung gây hại cho hệ thống quan sát.

## 17. Checklist triển khai

- [ ] Đã xác định XML nào được nhận và parser nào xử lý từng loại.
- [ ] DTD, external general entity, external parameter entity và external resource bị tắt nếu không cần.
- [ ] Nếu bắt buộc hỗ trợ entity, có giới hạn số lần, kích thước từng entity và tổng expansion.
- [ ] Có request body byte limit và đếm byte thực nhận từ stream.
- [ ] Có giới hạn decompressed bytes nếu endpoint hỗ trợ payload nén.
- [ ] Có character/document size limit trong parser.
- [ ] Có giới hạn element depth, element count, attribute count/size, text size và namespace.
- [ ] Parser được cấu hình secure processing; feature quan trọng không hỗ trợ sẽ khiến xử lý thất bại an toàn.
- [ ] External DTD/schema/XInclude và resolver mạng/file bị chặn hoặc giới hạn bằng nguồn tin cậy.
- [ ] DOM chỉ được dùng khi tài liệu nhỏ và có giới hạn; tài liệu lớn được xử lý streaming.
- [ ] Schema validation, XPath và XSLT có giới hạn tài nguyên và nguồn đầu vào tin cậy.
- [ ] Có timeout, CPU/memory budget, concurrency limit và queue quota.
- [ ] Khi vượt ngưỡng, parser dừng, stream đóng, file tạm và quota được cleanup.
- [ ] Test có trường hợp dưới ngưỡng, tại ngưỡng, vượt ngưỡng, entity expansion, nesting sâu và payload nén.
- [ ] Log/metric có lý do từ chối và số liệu cần thiết, không chứa raw XML hoặc secret.

## 18. Kết luận

Giới hạn entity expansion và document size là kiểm soát tài nguyên bắt buộc khi xử lý XML không tin cậy. Hãy tắt DTD và external entity nếu không cần; nếu phải hỗ trợ entity, giới hạn số lần và tổng kích thước mở rộng. Đồng thời kiểm soát byte thực nhận, dữ liệu sau giải nén, số ký tự, độ sâu, node, attribute, text, thời gian và concurrency ngay trong parser/stream. DOM thuận tiện cho tài liệu nhỏ có giới hạn; streaming phù hợp hơn với tài liệu lớn nhưng vẫn cần bộ đếm và quota. Khi vượt ngưỡng, dừng parse, cleanup và trả lỗi rõ ràng.
