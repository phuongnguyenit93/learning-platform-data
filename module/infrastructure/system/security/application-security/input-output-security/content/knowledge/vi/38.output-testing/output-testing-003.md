# Test JSON, XML và Content-Type

API có thể trả về dữ liệu đúng về mặt nghiệp vụ nhưng vẫn không an toàn nếu representation trên wire sai định dạng, sai media type hoặc khiến client và server diễn giải cùng một byte theo những cách khác nhau. JSON có thể chứa field ngoài contract, kiểu dữ liệu sai hoặc cấu trúc quá sâu. XML có thể kích hoạt external entity nếu parser cấu hình yếu. Header Content-Type không khớp body có thể làm client chọn parser khác dự kiến; thiếu charset hoặc content sniffing cũng có thể gây lỗi tương thích và rủi ro bảo mật.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **Kiểm thử output** và tập trung vào kiểm thử JSON, XML và Content-Type ở ranh giới HTTP. Kiểm thử cần xác minh cả body sau serialization lẫn header thực tế trên response, đồng thời thử dữ liệu malformed, media type sai, charset, giới hạn tài nguyên và parser behavior. Không chỉ kiểm tra object trong controller hoặc DTO trước khi framework serialize; cần quan sát response bytes mà client thực sự nhận.

## 1. Kiểm thử representation trên wire

Một HTTP response có nhiều phần liên quan:

- Status code: kết quả xử lý và semantics của request.
- Content-Type: media type và các parameter như charset.
- Content-Encoding: cách body được nén trên đường truyền, ví dụ gzip hoặc br.
- Content-Length hoặc transfer framing: kích thước/framing của message theo HTTP version.
- Body bytes: representation thực tế được serialize.
- Các security header khác: X-Content-Type-Options, Cache-Control, Content-Disposition và CSP tùy use case.

Một unit test gọi controller method và so sánh DTO chỉ chứng minh logic trả về object. Nó chưa chứng minh serializer tạo JSON/XML đúng, header được cấu hình đúng hoặc reverse proxy không thay đổi response. Với API quan trọng, kiểm thử qua framework HTTP test client hoặc integration test tới server đang chạy.

### 1.1. Ma trận kiểm thử tối thiểu

| Thành phần | Điều cần xác minh |
|---|---|
| Status | Status code đúng với success, validation error, authorization failure và not found. |
| Content-Type | Đúng media type cho response body, không phụ thuộc vào tên file hoặc nội dung do client đoán. |
| Charset | Encoding thực tế khớp khai báo; dữ liệu Unicode được round-trip đúng. |
| JSON/XML syntax | Body parse được bằng parser độc lập và không có trailing garbage. |
| Schema/contract | Field, type, required/optional, nullability, enum và nesting đúng contract. |
| Field exposure | Không xuất secret, internal field hoặc property mà actor không được xem. |
| Resource limits | Body size, depth, element/token count và processing time nằm trong ngân sách. |
| Error response | Lỗi có format nhất quán, không lộ stack trace hoặc parser internals. |
| Security headers | Header phù hợp được trả ở đúng route và status. |
| Negotiation | Accept và Content-Type được xử lý theo quy tắc đã công bố. |

## 2. Content-Type và Accept không có cùng vai trò

Hai header thường bị nhầm:

- **Content-Type** mô tả media type của representation hiện tại. Với request, nó mô tả body client gửi; với response, nó mô tả body server trả.
- **Accept** cho biết client muốn nhận những media type nào trong response.

Ví dụ:

~~~http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
~~~

Request body được gửi dưới dạng JSON và client muốn response JSON. Server cần kiểm tra Content-Type của request theo endpoint contract; khi chọn response, server cần xử lý Accept theo content negotiation đã công bố.

Không dùng Accept để xác định parser cho request body. Không dùng Content-Type của request để quyết định response format nếu API contract không quy định như vậy. Nếu client gửi media type không được hỗ trợ, server có thể trả 415 Unsupported Media Type. Nếu client yêu cầu representation mà server không thể cung cấp, có thể trả 406 Not Acceptable theo semantics của API.

### 2.1. Media type cần được so sánh theo cấu trúc

Không so sánh header bằng chuỗi con như kiểm tra có chứa chữ json hay không. Hãy parse media type theo grammar, xử lý case-insensitive cho type/subtype và parameter name, đồng thời áp dụng allowlist cụ thể.

Ví dụ các media type có thể được API hỗ trợ:

- application/json
- application/problem+json cho error representation theo contract
- application/xml nếu API có hỗ trợ XML
- application/vnd.example.order+json cho vendor-specific representation

Không mặc định chấp nhận mọi media type kết thúc bằng +json hoặc +xml nếu API chỉ hỗ trợ một tập loại cụ thể. Suffix cho biết cấu trúc họ định dạng, nhưng không tự cấp quyền dùng mọi schema hoặc handler.

### 2.2. Content-Type sai hoặc thiếu

Kiểm thử các trường hợp:

- Request có body JSON nhưng Content-Type là text/plain.
- Request có body XML nhưng Content-Type là application/json.
- Content-Type bị thiếu trong endpoint yêu cầu body.
- Content-Type có parameter không được hỗ trợ.
- Media type sai cú pháp hoặc có giá trị lặp/xung đột.
- Content-Type đúng nhưng body malformed hoặc không đúng schema.

Server cần phản hồi theo contract và không thử lần lượt nhiều parser một cách tùy tiện. Auto-detect body bằng cách thử JSON rồi XML có thể tạo parser differential, làm behavior khó dự đoán và mở thêm bề mặt tấn công. Nếu endpoint hỗ trợ nhiều format, chọn parser dựa trên media type đã parse và allowlist.

## 3. Kiểm thử JSON response

JSON là format phổ biến cho API. Kiểm thử nên xác minh syntax, schema, semantics và không rò rỉ dữ liệu:

- Body parse được như đúng một JSON value; không có prefix/suffix ngoài contract.
- Field name và casing đúng schema.
- Type không bị thay đổi ngoài ý muốn, ví dụ ID lớn bị chuyển thành floating-point number.
- Missing, null, empty và default được biểu diễn đúng semantics.
- Enum và timestamp đúng format.
- Array/object có số phần tử và độ sâu trong giới hạn.
- Không xuất field nội bộ, password hash, token, secret hoặc dữ liệu tenant khác.
- String chứa quote, backslash, control character và Unicode được serialize hợp lệ.

### 3.1. JSON serializer phải chịu trách nhiệm escaping

Không tự nối chuỗi để tạo JSON. Dùng Jackson hoặc serializer của framework:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
String body = mapper.writeValueAsString(responseDto);
~~~

Serializer xử lý JSON syntax như quote, backslash và control character. Nhưng serializer không quyết định field nào được phép công khai. Dùng response DTO rõ ràng thay vì serialize trực tiếp entity chứa field nội bộ hoặc lazy relationship.

Không HTML-escape JSON trước khi serialize. Không dùng output JSON như HTML fragment. Nếu JSON được nhúng vào HTML, cần bảo vệ thêm HTML parsing boundary; cách an toàn hơn thường là tải JSON qua endpoint riêng.

### 3.2. Test JSON parse và contract

Ví dụ kiểm thử body bằng Jackson:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class OrderResponseTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void responseHasExpectedShape() throws Exception {
        String body = """
            {
              "id": "ord-123",
              "status": "accepted",
              "items": []
            }
            """;

        JsonNode root = mapper.readTree(body);

        assertTrue(root.get("id").isTextual());
        assertEquals("accepted", root.get("status").asText());
        assertTrue(root.get("items").isArray());
        assertFalse(root.has("accessToken"));
        assertFalse(root.has("passwordHash"));
    }
}
~~~

Trong test endpoint, body nên lấy từ HTTP response thực tế thay vì hard-code như ví dụ. Test cần parse bằng mapper độc lập với serializer hoặc cấu hình khác khi có thể, rồi kiểm tra schema/contract. Nếu test dùng cùng một serializer và cùng một model ở cả hai phía, một lỗi cấu hình có thể được che khuất.

### 3.3. Duplicate JSON object keys

Một số parser chấp nhận JSON object có cùng key xuất hiện nhiều lần và chọn giá trị đầu, giá trị cuối hoặc hành vi phụ thuộc implementation. Điều này có thể tạo khác biệt giữa gateway, validator, logger và application.

Ví dụ payload không nên được chấp nhận nếu contract yêu cầu key duy nhất:

~~~json
{
  "role": "user",
  "role": "admin"
}
~~~

Kiểm thử parser configuration để phát hiện duplicate key và chọn chính sách từ chối rõ ràng ở ranh giới nhận dữ liệu. Không để một tầng validate giá trị đầu rồi tầng xử lý dùng giá trị cuối. Với output do server tạo, serializer chuẩn thường không phát duplicate property từ một DTO thông thường, nhưng vẫn nên có regression test khi dùng custom serializer hoặc map động.

### 3.4. JSON number và precision

JSON number không quy định giới hạn precision giống nhau cho mọi runtime. JavaScript Number không biểu diễn chính xác mọi integer rất lớn. Nếu API gửi database ID 64-bit hoặc số tiền có precision quan trọng, contract cần định nghĩa representation rõ:

- ID lớn có thể được serialize dưới dạng string theo contract.
- Tiền tệ nên có decimal semantics rõ, tránh tính toán qua binary floating point không phù hợp.
- Range và scale cần được validate trước serialization.
- Client và server cần test round-trip trên runtime được hỗ trợ.

Không đổi number thành string âm thầm trong một version hiện có; đó là thay đổi contract. Kiểm thử giá trị min/max, số âm nếu được phép, exponent notation và precision boundary.

## 4. Kiểm thử XML response

XML có cấu trúc element, attribute, namespace, encoding declaration và có thể có DTD/entity. Kiểm thử XML cần xác minh:

- Well-formedness: đúng một document element, tag đóng/mở hợp lệ và namespace hợp lệ.
- Schema: element/attribute đúng contract, order nếu schema yêu cầu, type và cardinality.
- Encoding declaration và byte encoding thống nhất.
- Không có field hoặc node nội bộ ngoài contract.
- Không phát DTD hoặc external entity không cần thiết.
- Serializer escape text/attribute đúng XML context.
- Không có processing instruction hoặc namespace bất ngờ do input điều khiển.
- Kích thước và độ sâu nằm trong ngân sách.

### 4.1. Dùng XML serializer thay vì nối chuỗi

Không tự tạo XML bằng nối string:

~~~java
// Tránh tạo XML bằng cách nối raw value.
String xml = "<name>" + userName + "</name>";
~~~

Ký tự như dấu ampersand hoặc dấu nhỏ hơn có thể làm document malformed; dữ liệu được chèn vào attribute còn có thể phá cấu trúc. Dùng XML library hoặc framework marshaller để tạo element, text node và attribute theo API.

Với Java, có thể dùng JAXB, Spring OXM hoặc XMLStreamWriter tùy kiến trúc. Khi dùng XMLStreamWriter, ghi dữ liệu bằng writeCharacters hoặc writeAttribute thay vì tự nối markup. Test body cuối bằng XML parser độc lập.

### 4.2. Ví dụ XMLStreamWriter

~~~java
import java.io.StringWriter;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamWriter;

String toXml(String displayName) throws Exception {
    StringWriter output = new StringWriter();
    XMLStreamWriter writer = XMLOutputFactory
        .newFactory()
        .createXMLStreamWriter(output);

    writer.writeStartDocument("UTF-8", "1.0");
    writer.writeStartElement("profile");
    writer.writeStartElement("displayName");
    writer.writeCharacters(displayName);
    writer.writeEndElement();
    writer.writeEndElement();
    writer.writeEndDocument();
    writer.close();

    return output.toString();
}
~~~

writeCharacters xử lý text theo XML rules; không thay thế validation nghiệp vụ hoặc output policy của một context khác. Trong ứng dụng thực tế, dùng byte output với encoding đã xác định và cấu hình response Content-Type tương ứng. Không dựa vào StringWriter để chứng minh byte charset vì StringWriter chỉ giữ ký tự.

## 5. XML parser hardening và XXE regression tests

Nếu API nhận XML, parser phải được cấu hình để không xử lý external entities hoặc tải DTD ngoài ý muốn. XML External Entity (XXE) có thể khiến parser truy cập file local, gọi URL nội bộ hoặc tiêu tốn tài nguyên tùy cấu hình và thư viện.

Các kiểm soát thường cần:

- Tắt DOCTYPE nếu use case không cần DTD.
- Tắt external general entities và external parameter entities.
- Tắt external DTD loading.
- Không cho phép XInclude nếu không cần.
- Giới hạn entity expansion, document size, depth và processing time.
- Cấu hình XML resolver để từ chối external resource.
- Dùng thư viện XML được cập nhật và kiểm tra cấu hình ở đúng parser thực sự được framework sử dụng.

Ví dụ cấu hình JAXP cần được kiểm tra theo provider và phiên bản Java:

~~~java
import javax.xml.XMLConstants;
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
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

Đây là mẫu cấu hình cần xác minh trên parser provider thực tế; một số provider có thể không hỗ trợ feature/property và ném exception. Không bỏ qua exception cấu hình rồi tiếp tục parse như thể đã harden. Nếu framework tự tạo parser, cấu hình factory ở đúng integration point mà framework sử dụng.

### 5.1. Test XXE và external access

Test nên chạy trong môi trường cô lập với một endpoint/file marker vô hại do test kiểm soát. Xác minh parser từ chối DTD/external entity hoặc không thực hiện bất kỳ network/file access nào theo policy. Không dùng địa chỉ metadata production, file bí mật hoặc dịch vụ nội bộ thật làm mục tiêu test.

Ngoài XXE, test entity expansion/deep nesting để xác minh parser dừng theo giới hạn và không tiêu tốn CPU/memory quá ngân sách. Đừng chỉ assert HTTP 400; kiểm tra không có outbound request hoặc file access ngoài dự kiến.

## 6. Content-Type, charset và byte encoding

Content-Type có thể chứa parameter charset. Với JSON trên hệ thống hiện đại, UTF-8 là lựa chọn mặc định interoperable; không nên phụ thuộc vào charset tùy ý nếu contract không hỗ trợ. XML có encoding declaration và byte-order mark behavior cần được xử lý nhất quán.

Kiểm thử:

- Response JSON có Content-Type application/json đúng như contract.
- Response XML có Content-Type application/xml hoặc vendor media type đã công bố.
- Charset khai báo khớp byte encoding thực tế.
- Unicode tiếng Việt, ký tự ngoài BMP, combining mark và ký tự đặc biệt round-trip chính xác.
- Byte sequence malformed không được âm thầm thay thế thành ký tự khác nếu điều đó làm thay đổi semantics.
- Không có double encoding hoặc decode theo charset mặc định của host.
- Content-Encoding và Content-Length/framing hợp lệ khi response được nén hoặc stream.

Không suy charset từ header nếu body đã được framework serialize thành bytes theo một encoding khác. Đoạn test phải kiểm tra raw bytes hoặc decode bằng charset khai báo, không chỉ lấy String mà HTTP test client đã tự decode.

## 7. Content-Type sniffing và X-Content-Type-Options

Browser đôi khi có thể suy đoán kiểu nội dung trong một số context. Với response chứa dữ liệu hoặc file do người dùng kiểm soát, không nên dựa vào sniffing để browser quyết định cách diễn giải. Header X-Content-Type-Options: nosniff yêu cầu browser không sniff một số loại response theo các quy tắc áp dụng, đặc biệt với script/style request.

Kiểm thử:

- API JSON trả đúng application/json.
- API XML trả đúng application/xml nếu endpoint hỗ trợ XML.
- File tải xuống có Content-Type phù hợp hoặc application/octet-stream khi không thể xác định an toàn.
- X-Content-Type-Options: nosniff có mặt ở các response cần bảo vệ.
- Content-Disposition attachment được dùng khi file không nên render inline.
- Static asset và API response không bị proxy đổi Content-Type ngoài contract.

nosniff không phải bộ lọc nội dung và không thay validation, sanitizer hoặc output encoding. Nó cũng không đảm bảo mọi loại navigation/file đều không thể được browser hiển thị; cần quyết định Content-Disposition, origin và CSP theo loại tài nguyên.

## 8. Accept negotiation và response variants

Nếu endpoint hỗ trợ JSON và XML, test content negotiation:

- Accept chỉ application/json.
- Accept chỉ application/xml.
- Accept gồm nhiều media type với q-value khác nhau.
- Accept wildcard như application/* hoặc */*.
- Accept không có media type được hỗ trợ.
- Accept malformed hoặc có parameter không hợp lệ.
- Client gửi Accept trùng lặp hoặc giá trị xung đột theo cách proxy/framework có thể diễn giải khác nhau.

Server cần chọn representation theo contract và trả Content-Type tương ứng. Nếu response có thể thay đổi theo Accept, cache cần xử lý Vary: Accept phù hợp để không phục vụ representation JSON cho client yêu cầu XML hoặc ngược lại.

Không chọn format dựa trên User-Agent hoặc query parameter không được công bố. Nếu endpoint chỉ hỗ trợ JSON, ghi rõ trong contract và trả response nhất quán; không cần tạo XML chỉ vì client gửi Accept application/xml.

## 9. Header và body phải nhất quán

Kiểm thử body parse được chưa đủ. Body JSON nhưng Content-Type là text/html có thể bị client xử lý khác; XML body với JSON media type có thể làm client parse sai. Reverse proxy, API gateway hoặc middleware có thể sửa header sau khi application tạo response.

Với mỗi response:

1. Xác định serializer và media type theo endpoint/negotiation.
2. Serialize body đúng format.
3. Set Content-Type bằng framework response API.
4. Kiểm tra charset và Content-Encoding.
5. Xác minh security headers.
6. Test response qua gateway/proxy nếu có.

Không tự set Content-Length dựa trên số ký tự String; độ dài cần tính theo byte representation thực tế và thường nên để server/container quản lý. Không tạo header bằng cách nối dữ liệu người dùng. Content-Type là metadata do server quyết định từ handler/representation đã chọn, không lấy trực tiếp từ filename hoặc request body.

## 10. Kiểm thử error response và parser failure

Lỗi parse JSON/XML cần có response ổn định, không tiết lộ parser internals:

- Trả status và error code theo contract.
- Không trả stack trace, class name nội bộ, file path hoặc parser implementation detail.
- Không phản chiếu toàn bộ malformed payload vào response.
- Không log raw body không giới hạn; dùng request ID và vị trí lỗi đã giới hạn.
- Không trả khác biệt quá chi tiết làm lộ thông tin schema nhạy cảm nếu threat model yêu cầu.
- Đảm bảo error response cũng có Content-Type đúng và schema ổn định.

Ví dụ error representation JSON:

~~~json
{
  "error": {
    "code": "INVALID_REQUEST_BODY",
    "message": "Nội dung request không hợp lệ.",
    "requestId": "req-7f2a"
  }
}
~~~

Nếu request yêu cầu XML nhưng body malformed, API có thể vẫn trả error dưới dạng JSON hoặc XML theo contract; quy tắc này phải được công bố và kiểm thử. Không để exception handler trả HTML error page mặc định cho API endpoint nếu client kỳ vọng JSON/XML.

## 11. Java integration tests với Spring MockMvc

MockMvc có thể kiểm tra status, header và body response sau khi Spring MVC thực hiện content negotiation và serialization:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

mockMvc.perform(get("/api/v1/orders/ord-123")
        .accept("application/json"))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith("application/json"))
    .andExpect(jsonPath("$.id").value("ord-123"))
    .andExpect(jsonPath("$.accessToken").doesNotExist());
~~~

Test này kiểm tra một số thuộc tính của response. Bổ sung assertion cho charset, security headers, schema và các field không được phép. contentTypeCompatibleWith kiểm tra media type tương thích; nếu contract yêu cầu parameter cụ thể, kiểm tra header đầy đủ bằng parser media type hoặc assertion rõ ràng.

Với request sai media type:

~~~java
mockMvc.perform(post("/api/v1/orders")
        .contentType("text/plain")
        .content("{\"quantity\":1}"))
    .andExpect(status().isUnsupportedMediaType());
~~~

Đoạn test minh họa endpoint chỉ nhận JSON. Nếu ứng dụng có exception advice tùy chỉnh, kiểm tra cả error body và Content-Type của error response. Với XML, dùng contentTypeCompatibleWith application/xml và parse body bằng XML parser đã harden trong test.

MockMvc không đi qua network stack, reverse proxy hoặc CDN. Với header rewriting, compression, TLS termination và cache behavior, cần thêm integration test tới server/gateway thực tế.

## 12. Kiểm thử JSON/XML bằng dữ liệu biên

Tạo test data có chủ đích:

| Nhóm | JSON | XML | Kết quả mong đợi |
|---|---|---|---|
| Syntax | Thiếu dấu ngoặc, trailing comma, trailing garbage | Tag không đóng, nhiều root element | Từ chối theo error contract. |
| Encoding | UTF-8 hợp lệ, malformed byte sequence | Declaration không khớp byte encoding, BOM bất thường | Không diễn giải sai hoặc thay thế âm thầm. |
| Unicode | Tiếng Việt, emoji, combining mark, surrogate edge cases | Text/attribute có Unicode và entity | Round-trip đúng theo contract. |
| Duplicate field | Duplicate object key | Attribute trùng hoặc element lặp ngoài schema | Từ chối hoặc xử lý đúng schema; không có parser differential. |
| Type | String thay integer, null thay object | Element sai type theo XSD | Validation failure có kiểm soát. |
| Range | Number vượt min/max, precision lớn | Giá trị số vượt range/scale | Từ chối trước business side effect. |
| Structure | Object sâu, array lớn, nhiều property | Element sâu, nhiều node/attribute | Dừng theo depth/count budget. |
| Size | Body sát ngưỡng và vượt ngưỡng | Body sát ngưỡng và vượt ngưỡng | Boundary chính xác; không cạn tài nguyên. |
| External reference | Không áp dụng entity theo JSON | DOCTYPE, external entity, XInclude | Không truy cập file/network ngoài policy. |
| Schema | Unknown field, enum mới | Namespace/schema location lạ | Xử lý theo contract; không tải schema từ URL tùy ý. |
| Content mismatch | JSON body với XML Content-Type | XML body với JSON Content-Type | Không thử parser tùy tiện; trả lỗi đúng. |

Kiểm thử boundary cần có giá trị ngay dưới, đúng bằng và vượt ngưỡng. Kiểm tra cả request bị từ chối trước khi tạo side effect. Với response, xác minh dữ liệu không bị truncate âm thầm và header vẫn phản ánh đúng representation.

## 13. Kiểm thử Content-Type và security headers theo endpoint

Tạo ma trận endpoint x media type:

| Endpoint | Request Content-Type | Accept | Kết quả mong đợi |
|---|---|---|---|
| JSON-only API | application/json | application/json | Xử lý request, response JSON. |
| JSON-only API | text/plain | application/json | 415 hoặc lỗi contract tương ứng; không auto-parse. |
| JSON-only API | application/json | application/xml | 406 hoặc response JSON theo policy đã công bố. |
| XML-enabled API | application/xml | application/xml | Parse XML an toàn, response XML. |
| XML-enabled API | application/xml | application/json | Parse XML, response JSON nếu negotiation hỗ trợ. |
| Read-only API không có body | Không có body | application/json | Response JSON; không yêu cầu Content-Type vô cớ. |
| File download | Không áp dụng hoặc request theo contract | */* | Content-Type/Disposition đúng và nosniff phù hợp. |

Đừng áp dụng máy móc 415 cho request không có body. Endpoint GET không nhận body có thể không cần Content-Type. Ngược lại, endpoint POST yêu cầu JSON body cần từ chối media type không được hỗ trợ.

Kiểm tra các header liên quan:

- X-Content-Type-Options: nosniff trên response phù hợp.
- Cache-Control phù hợp với dữ liệu nhạy cảm.
- Content-Disposition attachment cho file không nên render inline.
- Content-Security-Policy cho trang HTML hoặc preview document nếu use case cần.
- Vary: Accept khi response representation thay đổi theo Accept.

Không thêm CSP vào mọi JSON response như một thay thế cho Content-Type. Chọn header theo loại representation và cách browser sử dụng response.

## 14. Fuzzing và property-based tests

Parser là bề mặt xử lý input phức tạp. Ngoài fixture cố định, có thể dùng fuzzing/property-based test để tạo:

- Chuỗi Unicode, control character và malformed encoding.
- JSON object/array lồng sâu hoặc nhiều property.
- XML namespace, entity, attribute và element combinations.
- Media type có parameter lạ, whitespace, case variation hoặc duplicate.
- Payload gần giới hạn size/token/depth.
- Chuỗi số lớn, exponent, decimal precision và boundary values.

Mục tiêu không phải chỉ tìm crash. Test phải xác minh parser từ chối an toàn, không thực hiện outbound request ngoài ý muốn, không tạo side effect trước validation và không làm worker tiêu tốn tài nguyên vượt ngân sách. Đặt timeout, memory limit và seed reproducible cho fuzzing; không chạy fuzz vô hạn trong CI thông thường.

## 15. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ test DTO, không test HTTP response | Không phát hiện serializer hoặc header sai. | Kiểm tra wire response qua HTTP test client. |
| So sánh Content-Type bằng substring | Có thể chấp nhận media type không được hỗ trợ. | Parse media type và dùng allowlist. |
| Dùng Accept để chọn request parser | Chọn sai parser cho body. | Dùng Content-Type cho request representation. |
| Auto-detect JSON/XML bằng cách thử nhiều parser | Parser differential và behavior khó dự đoán. | Chọn parser theo media type đã xác minh. |
| Tự nối JSON/XML | Escape và syntax dễ sai. | Dùng serializer/marshaller chuẩn. |
| Chỉ kiểm tra XML well-formed | XXE hoặc external resource access vẫn có thể xảy ra. | Hardening parser, tắt external entity/DTD và test outbound access. |
| Chỉ giới hạn compressed size | Payload bung ra rất lớn. | Giới hạn decoded bytes, depth, node count và thời gian. |
| Bỏ qua charset | Unicode bị hỏng hoặc parser diễn giải khác nhau. | Quy định encoding và test raw bytes. |
| Không kiểm tra duplicate JSON key | Gateway và application có thể dùng giá trị khác nhau. | Từ chối duplicate key theo policy. |
| Tin nosniff là sanitizer | Nội dung nguy hiểm vẫn có thể được trả và xử lý ở context khác. | Validation, sanitizer/encoding và media type đúng. |
| Error handler trả HTML cho API | Client nhận representation ngoài contract; có thể lộ debug page. | Error DTO và Content-Type nhất quán. |
| Không test qua proxy/CDN | Header hoặc compression có thể đổi sau application. | Integration test qua đường triển khai thực tế. |

## 16. Checklist thiết kế và review

1. Test lấy response bytes qua HTTP layer hay chỉ gọi controller/serializer trực tiếp?
2. Content-Type có đúng media type và parameter theo endpoint contract không?
3. Accept negotiation có xử lý wildcard, q-value, unsupported type và Vary: Accept không?
4. Request parser được chọn từ Content-Type đã parse và allowlist, không auto-detect tùy tiện không?
5. JSON có parse được, đúng schema/type/nullability và không lộ field nội bộ không?
6. Duplicate JSON key có được phát hiện hoặc từ chối nhất quán không?
7. Number precision, Unicode, string length, depth, token và array count có boundary test không?
8. XML serializer/parser có được harden; DTD, external entity, XInclude và external schema access có bị kiểm soát không?
9. Charset khai báo có khớp raw bytes; test có bao phủ Unicode và malformed encoding không?
10. X-Content-Type-Options, Cache-Control, Content-Disposition và CSP có được áp dụng đúng loại response không?
11. Error response có giữ Content-Type/schema ổn định và tránh stack trace/parser detail không?
12. Test có xác minh không có outbound file/network access từ XML parser không?
13. Có integration test qua gateway/proxy/CDN cho header, compression và content negotiation không?
14. Fuzz/property-based test có timeout và resource budget phù hợp không?

Kiểm thử JSON, XML và Content-Type phải xác minh representation mà client thực sự nhận: body parse được, schema đúng, byte encoding nhất quán và header mô tả chính xác body. JSON cần kiểm tra duplicate key, precision, Unicode và giới hạn cấu trúc; XML cần parser hardening chống XXE và external resource access. Content-Type và Accept phải được xử lý theo vai trò riêng, còn nosniff và các security header bổ sung bảo vệ cách browser sử dụng response. Kiểm tra cả error path và đường đi qua proxy để bảo đảm không có tầng nào làm thay đổi representation ngoài contract.
