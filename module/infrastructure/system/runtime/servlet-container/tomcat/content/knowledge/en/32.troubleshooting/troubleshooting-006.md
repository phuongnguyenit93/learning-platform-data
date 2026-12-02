# 400 và lỗi phân tích request, mã hóa hoặc header

Một HTTP request có thể nhận **400 Bad Request** trước khi bất kỳ Servlet, Filter hay Controller nào của ứng dụng Java được gọi. Trên Apache Tomcat, Connector và bộ phân tích giao thức HTTP (Coyote) phải đọc request line, xác thực tên/giá trị header, phân tích request target và xác định ranh giới message. Nếu dữ liệu đầu vào không hợp lệ hoặc vượt giới hạn được áp dụng, Tomcat có thể từ chối ngay tại tầng giao thức. Ngược lại, một ứng dụng Spring MVC cũng có thể trả chính mã 400 khi JSON sai cú pháp hoặc dữ liệu không đạt validation. Cùng một mã trạng thái nhưng **nguồn gốc, bằng chứng và cách khắc phục hoàn toàn khác nhau**.

Bài thuộc chương **Chẩn đoán sự cố** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Phạm vi tập trung vào 400 khi Tomcat phục vụ ứng dụng Servlet/Jakarta, nhất là lỗi request target, URI percent-encoding, UTF-8/charset, header, Host, cookie, parameter parsing, request body và những trường hợp có reverse proxy hoặc HTTP/2. Kỹ năng liên quan tới kiến trúc Connector, Servlet, WAR, logging và xử lý sự cố production. Các ví dụ dùng Tomcat 10.1 và Java/Jakarta Servlet tương ứng để minh họa; **cấu hình và hành vi cần đối chiếu đúng phiên bản Tomcat, JDK, proxy và framework đang vận hành**. Không có SPECIAL_NOTE bổ sung.

**Mục tiêu:** người học có thể xác định tầng phát sinh 400, thu thập request bằng chứng an toàn, phân biệt **malformed bytes** với **mismatched encoding** và **business validation**, nhận diện các giới hạn Connector, khắc phục tại đúng tầng mà không nới lỏng parser một cách thiếu kiểm soát, và kiểm thử các biến thể HTTP/1.1, HTTP/2, proxy, Unicode, header lớn và multipart.

## 1. Ý nghĩa của HTTP 400 và điều nó không chứng minh

Theo HTTP Semantics (RFC 9110), **400 Bad Request** biểu thị server không thể hoặc không muốn xử lý request vì một vấn đề được coi là lỗi phía client, ví dụ request syntax không hợp lệ, message framing sai hoặc cách định tuyến request đáng ngờ. Trong thực tế, ứng dụng cũng thường dùng 400 cho validation hoặc JSON malformed.

Không thể suy ra từ riêng status 400 rằng:

- Request **đã vào** Servlet/Filter/Controller.
- Request body chắc chắn sai JSON.
- Tomcat chắc chắn là thành phần đã tạo response; reverse proxy, WAF hoặc API gateway cũng có thể trả 400.
- Hệ thống đã đọc body hoặc đã thực thi nghiệp vụ.
- Client là nguồn lỗi duy nhất: một proxy có thể tái ghi URL, Host hoặc header sai trước khi gửi tới Tomcat.
- Việc tăng giới hạn header hay bật relaxed URL characters sẽ chữa được nguyên nhân.

### So sánh với một số mã gần nhau

| Mã/triệu chứng | Ý nghĩa gợi ý | Cần phân biệt |
|---|---|---|
| 400 | Request bị coi là không hợp lệ/không thể xử lý | Parser, proxy, app validation |
| 401 | Cần xác thực, credential thiếu/không hợp lệ | Authentication challenge, WWW-Authenticate |
| 403 | Bị từ chối vì policy/quyền | Authorization, WAF, CSRF/CORS policy |
| 404 | Không tìm thấy resource/route | Context path, Servlet mapping, URI đã chuẩn hóa |
| 405 | Method không được phép cho resource | Method token hợp lệ nhưng route không hỗ trợ |
| 413 | Request content/payload vượt giới hạn được áp dụng | Proxy body limit, multipart/max request |
| 414 | Request target/URI quá dài | Request-line limits; behavior tùy server |
| 415 | Media type không được hỗ trợ | Content-Type và handler |
| 422 | Nội dung hợp cú pháp nhưng không xử lý được theo semantics | API contract và framework |
| 431 | Header fields quá lớn | Header size/count; một tầng vẫn có thể dùng 400 |
| 502/504 từ proxy | Upstream lỗi kết nối/timeout | Không nhầm với HTTP response 400 từ upstream |
| TLS handshake failure | Chưa hình thành HTTP request hợp lệ | Không phải HTTP 400 trừ khi một tầng khác tự trả response |

Mã trạng thái được chọn có thể khác theo **implementation và phiên bản**. Ví dụ header quá lớn có thể là 400 hoặc 431 ở các tầng khác nhau; phải xem log/status của từng hop. Không cố sửa một lỗi 400 bằng cách đổi nó thành 200 trong global exception handler.

## 2. Chuỗi xử lý request và ranh giới chịu trách nhiệm

~~~mermaid
flowchart TD
    C["Browser / mobile / Java HTTP client"] --> E["CDN / WAF / API gateway"]
    E --> P["Reverse proxy / ingress / LB"]
    P --> T["Tomcat Connector + Coyote HTTP parser"]
    T --> H["Catalina Engine / Host / Context"]
    H --> F["Valves / Filters / Framework"]
    F --> S["Servlet / Controller / downstream"]
    E --> EE["400 do edge tạo"]
    P --> PE["400 do proxy tạo"]
    T --> TE["400 do HTTP syntax / limits"]
    F --> FE["400 do security, parameters hoặc framework"]
    S --> SE["400 do validation / business policy"]
~~~

**Điểm quan trọng:** nếu request bị từ chối khi Coyote còn đang phân tích request line/header, code trong application Filter/Controller không thể nhìn thấy request đó. Không có log trong Filter không có nghĩa request không đến máy chủ; nó có thể đến socket Tomcat nhưng bị loại trước khi tạo một Servlet request hợp lệ.

| Tầng | Ví dụ nguồn 400 | Bằng chứng thường có |
|---|---|---|
| Client/SDK | Tạo URL với ký tự chưa encode, header sai, JSON thiếu dấu | Request-building code và HTTP wire format |
| CDN/WAF | Invalid URL/Host/header, policy chống malformed HTTP | Edge logs, request ID, rule ID |
| Proxy/ingress | Invalid request line/header, header buffer limit, Host rewrite | Access/error log, upstream status |
| Tomcat Connector | Invalid token ở HTTP method, bad request-target, header name/Host, parse limit | Catalina/Coyote logger và access logs theo connector |
| Servlet container/Filter | Parameter parsing failure, Multipart parser, security policy | Filter/container logs, request attributes |
| Spring MVC/app | Không deserialize được JSON, type conversion, Bean Validation, custom check | Exception resolver, structured application logs |
| Downstream | Upstream trả 400 và app relay/translate | Distributed trace và mapping của app |

### Cách xác định tầng trước tiên

Đặt câu hỏi theo thứ tự:

1. **Response thực do hop nào tạo?** Có edge/proxy request ID, server-specific body/header hoặc upstream status không?
2. **Proxy có chuyển request tới Tomcat không?** Xem access log upstream và connect/response fields, không chỉ status từ client.
3. **Tomcat có nhận và parse được request không?** Tìm parser warning đúng thời điểm/connector; kiểm tra access log (nếu có).
4. **Filter/Servlet có chạy không?** Tìm application request marker/trace, không cố gắng đọc lại malformed request trong Filter.
5. **Nếu Controller đã chạy, ai chủ động trả 400?** Exception handler, validation, business rule hay downstream mapping?

Không dựa vào một trang HTML có tiêu đề “Bad Request” để kết luận tầng phát sinh: error page có thể được proxy hoặc ứng dụng thay thế.

## 3. Request HTTP/1.1 được cấu tạo thế nào?

Một request HTTP/1.1 thông thường có **request line**, các **header fields**, dòng trống và phần **message body** tùy method:

~~~http
POST /api/orders?lang=vi HTTP/1.1
Host: shop.example.test
Content-Type: application/json; charset=UTF-8
Content-Length: 16

{"productId":12}
~~~

Đoạn trên chỉ nhằm minh họa hình thức; **Content-Length phải bằng số byte thực của body**, không phải số ký tự hoặc giá trị gõ đoán. Khi tạo request thử nghiệm hãy để HTTP client tính Content-Length, đặc biệt với Unicode. Trong ví dụ một request body có đúng byte length không khớp header, parser có thể tiếp tục chờ, cắt body hoặc xử lý như malformed framing.

Các ranh giới quan trọng:

- **Method token** (GET/POST/PUT/...) phải hợp lệ ở mức cú pháp. Method hợp lệ nhưng không được route hỗ trợ là vấn đề khác (thường 405).
- **Request target** thường là origin-form, ví dụ /orders?q=x; tuyệt đối không được giả định mọi raw character đều hợp lệ.
- **HTTP version** phải theo cú pháp của giao thức được sử dụng.
- **Host** là thông tin quan trọng khi định tuyến HTTP/1.1; mismatch hoặc Host không hợp lệ có thể bị từ chối.
- **Header field-name** phải là token hợp lệ; các ký tự điều khiển hoặc framing mơ hồ có thể bị reject.
- **Body framing** dựa vào Content-Length, Transfer-Encoding hoặc HTTP/2 frame structure; không thể chỉ “đọc cho tới khi Socket đóng”.

### Browser URL không đồng nghĩa bytes trên đường truyền

Thanh địa chỉ trình duyệt có thể hiện một URL Unicode thân thiện, nhưng browser chuyển nhiều ký tự thành **percent-encoded UTF-8 bytes** trước khi gửi. Một Java client, proxy hoặc ứng dụng tự nối URL có thể tạo wire format khác. So sánh **URI hiển thị, request target được gửi và giá trị sau decode**; đây là ba mức khác nhau.

## 4. Request line không hợp lệ: method, target và version

Tomcat HTTP/1.1 parser có thể trả 400 khi request line không theo grammar mà Connector chấp nhận. Dấu hiệu trong Coyote logs thường chứa cụm như:

~~~text
Invalid character found in method name
Invalid character found in the request target
Invalid character found in HTTP protocol
Error parsing HTTP request header
~~~

**Thông điệp chính xác tùy bản Tomcat** và có thể được rút gọn/suppressed sau lần đầu. Đừng xây automation chỉ match một chuỗi tiếng Anh cố định.

### Một số nguồn lỗi

- Client gửi plain HTTP vào **cổng HTTPS/TLS**: Tomcat HTTP parser có thể nhìn thấy những bytes không phải HTTP method, nếu giao thức/port bị cấu hình sai.
- Client gửi request target chứa khoảng trắng chưa encode: khoảng trắng có ý nghĩa phân tách request line.
- Chuỗi path/query chứa ký tự mà HTTP/1.1 grammar không cho phép ở dạng raw.
- HTTP client hoặc proxy tạo request line thiếu phần version, bị cắt, hoặc chứa control character.
- Client dùng một HTTP dialect/protocol khác với đầu vào mà Connector mong đợi.

Không sửa lỗi handshake/protocol mismatch bằng cách nới relaxedQueryChars. Nếu gửi HTTPS tới HTTP port, cần sửa **scheme, TLS termination và upstream protocol**.

### Ví dụ client xây request target

~~~text
Ý định của người dùng:   tìm "máy lạnh"
Query value cần encode:  m%C3%A1y%20l%E1%BA%A1nh  (UTF-8)
Request target hợp lệ:   /search?q=m%C3%A1y%20l%E1%BA%A1nh
~~~

Encoding ở đây là percent-encoding của UTF-8; **không tự nối raw user input vào request URL**. Dùng URI builder của HTTP client hoặc API encode đúng từng thành phần. Việc encode toàn bộ URL như một query value cũng sai vì sẽ làm thay đổi dấu phân tách path/query.

## 5. Quy tắc percent-encoding và những ký tự dễ gây 400

Trong URI, dấu phần trăm bắt đầu một escape theo dạng **%HH** với hai ký tự hex. Những ký tự dành riêng (reserved) như slash, dấu hỏi, ampersand, dấu bằng có thể mang **ý nghĩa cấu trúc**; không thể cứ thay toàn bộ hoặc decode tùy ý mà giữ nguyên semantics.

| Đầu vào/URL | Khả năng xảy ra | Hướng xử lý |
|---|---|---|
| /items/hello%20world | Khoảng trắng được percent-encode | Bình thường nếu route khớp |
| /search?q=%7B%22x%22%3A1%7D | JSON value được encode trong query | Tốt hơn dùng query builder hoặc POST JSON |
| /search?q={"x":1} | Có ký tự raw không hợp lệ theo parser | Encode query value, không nới parser đại trà |
| /items/%2F | Slash đã encode trong **path** | Phụ thuộc encodedSolidusHandling, có thể 400 |
| /items/%5C | Backslash đã encode | Phụ thuộc encodedReverseSolidusHandling và platform |
| /items/%ZZ | Escape không có hex hợp lệ | Từ chối trước hoặc trong URI decode |
| /items/%25 | Percent literal được encode | Cẩn thận double decode và normalization |
| /search?q=a%26b | Dấu & là dữ liệu query value | Không nhầm thành separator |
| /search?q=a+b | Dấu + có thể thành space khi xử lý form-style query | Xác nhận API và parser semantics |

Hai điểm thường bị nhầm:

1. **Raw character** và **percent-encoded character** không tương đương ở tầng HTTP parser.
2. **Path** và **query** có ranh giới giải mã khác nhau; %2F trong path nguy hiểm hơn slash như dữ liệu ở query do có thể thay đổi cấu trúc định tuyến.

### Double encoding

Ví dụ client encode phần trăm thêm lần nữa:

~~~text
Ý định:             /docs/a%2Fb  (có encoded slash)
Encode thêm lần:    /docs/a%252Fb
Decode lần một:     /docs/a%2Fb
Decode lần hai:     /docs/a/b
~~~

Nếu proxy giải mã một lần còn ứng dụng giải mã thêm lần nữa, hai tầng có thể hiểu resource path khác nhau. Điều này không chỉ tạo 400/404 mà còn liên quan tới **path traversal, authorization bypass và cache-key confusion**. Thiết kế một quy tắc decode/normalize nhất quán; tránh “chữa lỗi” bằng cách double decoding trong controller.

## 6. UTF-8, URIEncoding và useBodyEncodingForURI

Tomcat HTTP Connector có thuộc tính **URIEncoding** để chỉ charset dùng khi decode bytes của URI sau percent decoding. Trong tài liệu cấu hình Tomcat 10.1, giá trị mặc định là **UTF-8**. Điều này không có nghĩa mọi HTTP body hoặc file upload tự được decode bằng UTF-8.

~~~xml
<!-- Minh họa HTTP Connector; không phải cấu hình đầy đủ để public lên Internet. -->
<Connector port="8080"
           protocol="HTTP/1.1"
           URIEncoding="UTF-8" />
~~~

Thuộc tính **useBodyEncodingForURI** được Tomcat duy trì vì tương thích cũ. Nếu bật, charset từ request body/Request.setCharacterEncoding có thể được dùng cho **query parameters**, không phải cho path; mặc định của Tomcat 10.1 là false. Đa số ứng dụng hiện đại nên xác định rõ UTF-8 cho URI và **không bật compatibility mode chỉ vì thấy chữ tiếng Việt bị sai**.

### Khi chữ tiếng Việt trở thành ký tự lạ

Một lỗi phổ biến:

~~~text
Client gửi UTF-8 bytes của "Đà Nẵng"
Một tầng diễn giải bytes bằng charset khác
Kết quả ứng dụng thấy chuỗi bị mojibake
~~~

Tình trạng này thường là **giá trị bị giải mã sai**, không nhất thiết trả HTTP 400. Nếu bytes không hợp lệ theo charset/parser hoặc tham số có escape lỗi, server có thể reject hoặc đánh dấu parameter parsing failure. Phải tách bạch **400 do malformed syntax** với **200 nhưng dữ liệu sai chữ**.

### Không đổi encoding bằng cách sửa URL ở mọi tầng

Một giải pháp đúng thường gồm:

- Client dùng URI builder encode từng path segment và query parameter.
- Proxy chuyển request target theo một quy tắc thống nhất, không decode/encode lặp tùy ý.
- Connector dùng URIEncoding phù hợp với clients.
- Với form body, Spring/Servlet encoding filter được áp dụng **trước lần đầu gọi getParameter**.
- Với JSON, Content-Type và JSON library giải mã body đúng charset/API contract.
- Thử lại Unicode, emoji, percent literal, slash, backslash và invalid UTF-8 trong staging.

## 7. Path segment và query parameter phải được encode khác nhau

Một bản ghi có ID chứa slash hoặc dấu hỏi không nên được gắn thẳng vào route kiểu /items/{id}. Trong path, slash phân cách các segment; trong query, dấu hỏi hoặc ampersand có thể có nghĩa khác tùy vị trí.

Ví dụ:

~~~text
Sai ý định: GET /items/customer/42
Muốn ID:    customer/42  (một giá trị duy nhất)
Giải pháp:  dùng ID URL-safe hoặc truyền ID trong query/body khi phù hợp
~~~

Nếu nhất thiết cho encoded slash trong path, **phải đánh giá cùng nhau** proxy normalization, Tomcat encodedSolidusHandling và router/framework security rules. Tomcat 10.1 có encodedSolidusHandling với các lựa chọn như reject, decode hoặc passthrough, trong đó mặc định được tài liệu ghi là reject. Đổi sang decode có thể thay đổi ý nghĩa của đường URL và boundary authorization; **không đặt decode chỉ để một ca 400 biến mất**.

Đối với query chứa JSON, thường tốt hơn dùng POST với application/json nếu payload phức tạp. Nếu API bắt buộc dùng query, encode value bằng URL/URI builder; tránh yêu cầu toàn bộ client gửi literal braces và chỉ nới parser phía server.

## 8. Charset của form body và JSON không phải URIEncoding

Một POST có thể chứa:

- **application/x-www-form-urlencoded**: dữ liệu dạng key=value, thường dùng percent-encoding và quy tắc dấu cộng trong form encoding.
- **application/json**: dữ liệu JSON cần parser và charset phù hợp, thường là UTF-8 trong ứng dụng hiện đại.
- **multipart/form-data**: mỗi part có headers và content riêng; một phần dữ liệu có thể là file binary, một phần là form field.
- **application/octet-stream**: bytes thô do API định nghĩa, không mặc nhiên parse thành form fields.

URIEncoding giải quyết decode **URI và query** theo Tomcat Connector. Nó không tự sửa charset của mọi kiểu request body. Cần xác định lỗi xuất hiện ở **HTTP parsing**, **Servlet parameter parsing**, hay **framework message conversion**.

### Đặt request character encoding trước khi parse form

Ví dụ Servlet Filter (Jakarta API, phiên bản tương thích):

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.ServletException;
import java.io.IOException;

public final class Utf8RequestEncodingFilter implements Filter {
    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        request.setCharacterEncoding("UTF-8");
        chain.doFilter(request, response);
    }
}
~~~

Filter cần được **đăng ký ở đúng thứ tự**, trước bất kỳ Filter/Servlet nào gọi getParameter, getParameterMap hoặc kích hoạt việc decode form parameters. Trong Spring Boot, ưu tiên cấu hình encoding/filter do framework cung cấp để tránh trùng filter hoặc thứ tự khó kiểm soát. Nếu request đã được parser/Filter khác tiêu thụ body, việc đổi encoding ở phía sau thường quá muộn.

### Khi nào xuất hiện 400?

| Vấn đề | Dấu hiệu | Có chắc 400? |
|---|---|---|
| Form field tiếng Việt bị giải mã bằng charset khác | Mojibake trong getParameter | Không; thường vẫn parse thành công |
| Escape percent bị thiếu/sai cú pháp | Parameter parsing error | Có thể, tùy layer/filter |
| JSON không đóng dấu ngoặc | Message conversion exception trong app | Spring MVC thường trả 400 theo mặc định hoặc handler |
| JSON đúng nhưng trường tuổi sai kiểu | Jackson type conversion failure | Tùy Spring exception mapping |
| JSON hợp lệ nhưng business rule không cho phép | Validation/domain rule | Có thể 400/422/409 tùy API contract |
| multipart part bị cắt/truncated | Parse exception hoặc request body error | Có thể 400/413/500 tùy tầng |

**Không coi cứ thấy Unicode trong request là phải nới relaxedPathChars**. Sửa client encoding và charset ở đúng phần của HTTP message.

## 9. Header field-name, field-value và ký tự điều khiển

Trong HTTP/1.1, một header field-name phải là token theo HTTP grammar. Các tên có dấu cách, ký tự phân tách không hợp lệ hoặc control characters có thể bị parser từ chối. Field-value cũng bị ràng buộc về cú pháp/framing, và những ký tự như CR/LF tùy ngữ cảnh không thể chèn tùy tiện.

~~~http
GET /health HTTP/1.1
Host: api.example.test
Accept: application/json
X-Request-ID: 37b9f0

~~~

Request trên là ví dụ HTTP/1.1 hợp lệ về cấu trúc. Nếu client tự tạo raw headers, cần để HTTP library chuẩn hóa tên/giá trị và kiểm tra ký tự. Đặc biệt:

- **Newline injection** trong header có thể tạo nguy cơ HTTP response/request splitting.
- **Whitespace kỳ lạ** trước/sau dấu hai chấm có thể bị proxy/Tomcat xử lý khác nhau theo chuẩn và độ nghiêm ngặt.
- **Header folding dạng cũ** (obs-fold) không nên được phát sinh bởi client hiện đại.
- **Non-ASCII bytes** trong những header values nhất định phải dùng cơ chế biểu diễn chuẩn của header đó; không áp URIEncoding để decode tùy ý.

Tomcat 10.1 có Connector attribute **rejectIllegalHeader**, mặc định true theo tài liệu nhánh này: illegal header name/value có thể khiến request bị trả 400. Ở Tomcat 11, tùy chọn tương thích này được loại bỏ theo hướng kiểm tra nghiêm ngặt. **Không đặt rejectIllegalHeader=false như biện pháp mặc định** để chấp nhận input sai chuẩn; parser lenient ở các tầng khác nhau dễ tạo request desynchronization và vấn đề bảo mật.

### Header đặc biệt cần kiểm tra

| Header | Mục đích | Lỗi/điều cần so |
|---|---|---|
| Host | Chọn virtual host/authority của request | Missing/invalid/mismatch |
| Content-Type | Chỉ media type/charset và multipart boundary | Sai khi app parse body |
| Content-Length | Byte length của message body trong HTTP/1.1 | Trùng/mâu thuẫn với Transfer-Encoding hoặc body |
| Transfer-Encoding | Cơ chế truyền body, ví dụ chunked | Invalid framing, proxy desync |
| Cookie | Nhiều cặp name=value cho session/tracking | Header vượt giới hạn, malformed cookie |
| Authorization | Credential hoặc token | Thường dẫn 401/403, nhưng quá lớn có thể bị parser/edge reject |
| X-Forwarded-Host / Forwarded | Ngữ cảnh host/proto do proxy đáng tin cung cấp | Không nhầm với Host wire header; proxy trust |
| Expect | Ví dụ 100-continue | Client/body handling, timeout hoặc policy |

Không ghi nguyên Cookie, Authorization hoặc API keys để debug 400. Khi cần kích thước, chỉ ghi **số byte/count**, không phải giá trị.

## 10. Request headers quá lớn và cookie phình to

Tomcat HTTP/1.1 Connector có một số cấu hình giới hạn **khác nhau về ý nghĩa**. Trong tài liệu Tomcat 10.1 hiện hành, các tham số gồm:

| Thuộc tính | Giới hạn tác động | Ghi chú |
|---|---|---|
| maxHttpRequestHeaderSize | Kích thước bytes của **request line + headers** | Có thể kế thừa maxHttpHeaderSize |
| maxHttpHeaderSize | Giá trị chung dùng làm mặc định cho request/response size | Không thay thế mọi tham số khác |
| maxHeaderCount | Số trường header trong request | Count khác total bytes |
| maxCookieCount | Số cookies mà container cho phép ở request | Không đồng nghĩa giới hạn Cookie bytes |
| maxParameterCount | Số parameters (kể cả uploaded files theo cơ chế parse) | Không phải giới hạn kích thước HTTP header |
| maxPartCount / maxPartHeaderSize | Số multipart parts và header bytes/part | Có trong các bản/nhánh hỗ trợ |

Trong Tomcat 10.1, **maxHttpHeaderSize mặc định được tài liệu nêu là 8192 bytes** và maxHttpRequestHeaderSize kế thừa nếu chưa đặt riêng. Giá trị có thể bị override bởi server.xml, Spring Boot, environment hoặc một Connector khác; **không dùng mặc định trên tài liệu thay cho cấu hình đang chạy**.

### Vì sao một người dùng gặp 400 còn người khác không?

Một browser có thể gửi rất nhiều cookies từ nhiều phiên đăng nhập, A/B testing, analytics, tracking hoặc proxy rewriting, trong khi curl không gửi cookies nào. Tổng Cookie header cùng Authorization/Referer/User-Agent có thể vượt giới hạn của edge hoặc Tomcat.

Ví dụ tuyến xử lý:

~~~text
Browser:
  GET /dashboard
  Cookie: session=...; pref=...; tracking=... [nhiều dữ liệu]
  Authorization: Bearer ... [nếu có]
     |
     v
Nginx/CDN proxy -> có thể reject header quá lớn
     |
     v
Tomcat Connector -> có giới hạn header độc lập
~~~

### Cách xử lý bền vững

1. Xác định **hop nào** trả 400/431 và kích thước thực của request line + headers.
2. Tìm nguồn phình cookie/token: lặp cookie cùng tên khác Path/Domain, JWT quá dài, header debug tùy biến hoặc request target có query rất dài.
3. Sửa thiết kế session/cookie, giảm dữ liệu trong tokens/headers nếu phù hợp.
4. Nếu cần tăng limit, chọn **giá trị tối thiểu đủ cho workload**, kiểm tra memory/concurrency và proxy limits đồng bộ.
5. Đặt alert theo lỗi vượt limit thay vì bỏ giới hạn hoàn toàn.

Tài liệu Tomcat lưu ý maxHttpRequestHeaderSize cao làm tăng cấp phát bộ đệm cho request processors; có thể gây thêm memory footprint theo số request đồng thời và processor reuse. Tăng từ 8 KiB lên 1 MiB trên hàng nghìn kết nối **không phải thay đổi nhỏ**. Không đặt -1/tắt giới hạn một cách tùy tiện để “chữa 400”.

## 11. Parameter parsing: maxPostSize không phải max request body

Một ngộ nhận lớn là **maxPostSize giới hạn kích thước toàn bộ mọi POST body**. Với Tomcat 10.1, thuộc tính này giới hạn số byte body được **container chuyển thành request parameters** trong những tình huống như application/x-www-form-urlencoded hoặc phần dữ liệu form tương ứng của multipart. Một API đọc JSON qua request body không chịu cùng quy tắc theo cách hiểu tổng quát đó.

Các thuộc tính có liên quan nhưng khác mục đích:

| Thành phần | Ví dụ | Phạm vi |
|---|---|---|
| maxPostSize | Giới hạn bytes khi parse body thành parameters | Không phải mọi JSON/binary POST |
| maxParameterCount | Tổng số parameters được container parse | Có thể bỏ qua phần vượt hạn tùy semantics |
| maxPartCount | Số multipart parts cho phép | Multipart, không áp cho JSON đơn |
| maxPartHeaderSize | Header bytes tối đa của một multipart part | Không phải tổng HTTP request headers |
| Spring servlet multipart.max-file-size | Giới hạn một uploaded file | Phụ thuộc Spring Boot resolver/config |
| Proxy client_max_body_size hoặc tương đương | Giới hạn body ở proxy | Có thể từ chối trước Tomcat |

### Không phải lúc nào quá nhiều parameters cũng trả 400 ngay

Một số trường hợp parameter count vượt limit có thể dẫn tới **bị bỏ qua parameters** và request vẫn đi sâu hơn nếu không có cơ chế từ chối tương ứng. Tomcat có **FailedRequestFilter** để chủ động parse và reject request khi phát hiện parameter parsing failure hoặc limits; theo tài liệu có thể trả 400.

Ví dụ đăng ký Filter ở một web.xml phù hợp Jakarta Servlet:

~~~xml
<filter>
    <filter-name>FailedRequestFilter</filter-name>
    <filter-class>org.apache.catalina.filters.FailedRequestFilter</filter-class>
</filter>
<filter-mapping>
    <filter-name>FailedRequestFilter</filter-name>
    <url-pattern>/*</url-pattern>
</filter-mapping>
~~~

**Cần kiểm tra khả năng classloading, Filter order và phạm vi áp dụng theo deployment thực tế.** Tomcat lưu ý FailedRequestFilter kích hoạt việc đọc parameters, có thể tiêu thụ body với một số media types; ứng dụng gọi request.getInputStream hoặc getReader trực tiếp cần đánh giá tương tác. Nếu dùng CharacterEncodingFilter, đặt nó trước FailedRequestFilter để charset được thiết lập trước lần parse parameters đầu tiên.

### Những attributes hỗ trợ chẩn đoán

Tomcat có thể đặt request attributes như:

~~~text
org.apache.catalina.parameter_parse_failed
org.apache.catalina.parameter_parse_failed_reason
~~~

Chúng chỉ hữu ích khi request đã đi đến phạm vi Servlet mà attributes tồn tại. **Không sử dụng chúng để chẩn đoán một request đã bị Coyote loại bỏ ngay ở request line**. Tên/giá trị attributes và danh sách reason phải theo tài liệu đúng phiên bản.

## 12. Body framing: Content-Length, Transfer-Encoding và chunked

Một lỗi 400 có thể xuất phát từ **HTTP message framing**, không phải ký tự URI hay kích thước header. HTTP/1.1 có quy tắc xác định độ dài body; các tổ hợp mâu thuẫn hoặc sai định dạng có thể làm các tầng hiểu ranh giới request khác nhau.

Ví dụ những nhóm tình huống cần nghĩ đến:

- Content-Length không hợp lệ hoặc nhiều giá trị mâu thuẫn.
- Transfer-Encoding dùng cách biểu diễn không hợp lệ.
- Chunked body có chunk size/terminator sai.
- Header/body bị cắt giữa chừng do client hoặc proxy.
- Một proxy đã sửa body nhưng không điều chỉnh framing tương ứng.
- Hai tầng proxy và backend có cách phân tích request khác nhau, tạo nguy cơ **HTTP request smuggling/desynchronization**.

**Không đưa ví dụ crafted payload để khai thác request smuggling trên môi trường production.** Nếu nghi ngờ desync, giữ giới hạn parser chặt, cập nhật các tầng và thực hiện kiểm thử bảo mật trong staging được cấp phép bằng công cụ phù hợp.

### Body đã được gửi hết chưa?

Để phân biệt body framing và body content:

1. Đọc error log ở reverse proxy/Tomcat về truncated request hoặc invalid framing.
2. Đối chiếu request headers (đã redaction), expected Content-Length **theo bytes** và số bytes thực nhận.
3. Kiểm tra client streaming library, retries và connection reuse.
4. Nếu lỗi chỉ ở file lớn, kiểm tra proxy body limit, multipart config, timeout và maxSwallowSize đúng phạm vi.
5. Nếu lỗi sau nhiều requests trên cùng keep-alive connection, cân nhắc framing/desync thay vì chỉ một JSON validation error.

Tomcat **maxSwallowSize** liên quan lượng body container cố đọc bỏ đi khi một upload/request bị abort theo điều kiện của Connector; nó không phải general upload size limit. Đặt quá nhỏ có thể khiến client không đọc được response theo một số tình huống; đặt vô hạn cũng có nguy cơ đọc lượng data lớn. Không tăng vô hạn khi chưa hiểu client/proxy behavior.

## 13. Host, absolute-form request target và reverse proxy

Một HTTP/1.1 request thường có Host header. Proxy có thể thay Host/authority theo route nội bộ, sử dụng SNI của TLS hoặc forward thông tin host gốc bằng X-Forwarded-Host/Forwarded.

~~~text
Public client:  https://shop.example.test/orders
Edge:           Host: shop.example.test
Internal proxy: upstream http://tomcat:8080
Tomcat:         nhận Host được proxy cấu hình chuyển tiếp
~~~

Một số request có **absolute-form target** (ví dụ khi client nói chuyện với forward proxy). Nếu host trong request line khác Host header, Tomcat 10.1 có kiểm tra về mismatch; thuộc tính **allowHostHeaderMismatch** mặc định false trong tài liệu nhánh này. Tính tương thích đã được thắt chặt ở các nhánh mới. Không bật allowHostHeaderMismatch=true để che proxy rewrite lỗi mà chưa đánh giá nguy cơ host routing và request smuggling.

### Host header có nhiều vai trò khác nhau

- Tomcat dùng authority/host để định tuyến virtual Host.
- Servlet/web framework có thể dùng server name/scheme để tạo absolute URLs.
- Reverse proxy có thể dùng Host để xác định upstream.
- App có thể dùng forwarded headers từ **trusted proxy**, không phải tin mọi header do client tự gửi.
- TLS SNI được xử lý ở handshake/TLS layer; **SNI mismatch không tự tương đương HTTP 400**.

### Khi 400 chỉ xuất hiện qua proxy

So sánh:

1. URL, method, Host/authority client gửi vào edge.
2. Proxy upstream request target và Host header thực gửi Tomcat.
3. Tomcat Connector protocol/port và parser warning.
4. Framework forwarded-header configuration nếu app đã vào Controller.

**Không bypass WAF/ingress cho Internet client như một workaround.** Direct-to-backend test chỉ làm trong mạng/test được cấp phép, không mở public port mới để “kiểm tra cho nhanh”.

## 14. HTTP/2: pseudo-headers, header names và lỗi stream

Với HTTP/2, requests không được gửi nguyên dạng HTTP/1.1 request line bằng text. Thay vào đó là frames và **pseudo-header fields** như :method, :scheme, :authority, :path, cùng header regular theo quy tắc HTTP/2.

Những vấn đề có thể gặp:

- Header names không hợp lệ hoặc sử dụng uppercase khi protocol yêu cầu lowercase.
- Pseudo-header thiếu, trùng hoặc xuất hiện sai vị trí.
- :authority/:path không hợp lệ hoặc host/authority có mâu thuẫn.
- Request header count/size vượt giới hạn HTTP/2 Connector.
- Client, proxy và Tomcat chuyển từ HTTP/2 sang HTTP/1.1 sai cách.
- HTTP/2 frame/protocol error khiến **stream reset hoặc connection error**, không nhất thiết trả response status 400.

Tomcat HTTP/2 UpgradeProtocol có các giới hạn riêng và **kế thừa một số thuộc tính** từ HTTP Connector, ví dụ maxHttpRequestHeaderSize, maxParameterCount và multipart-related settings theo tài liệu phiên bản. Đừng áp nguyên mô hình raw HTTP/1.1 header bytes cho một HTTP/2 HPACK flow (HTTP/3 mới dùng QPACK); giá trị báo cáo ở tầng HTTP/2 có thể liên quan dạng đã giải nén và cấu trúc stream.

### So sánh giao thức để cô lập lỗi

~~~bash
# Trong staging, nếu curl được build với HTTP/2:
curl --http1.1 -sv -o /dev/null https://api.example.test/health
curl --http2   -sv -o /dev/null https://api.example.test/health
~~~

Nếu HTTP/1.1 thành công còn HTTP/2 thất bại, kiểm tra ALPN, TLS termination, ingress HTTP/2 config, pseudo-headers và proxy bridging. Không kết luận Tomcat có lỗi chỉ vì browser dùng HTTP/2 còn một curl mặc định dùng HTTP/1.1; có thể **hai đường đi hoặc hai protocol stacks khác nhau**.

Nếu TLS handshake thất bại trước khi HTTP request hình thành, không nên gán kết quả đó thành 400; xem certificate, TLS version, ALPN và upstream scheme riêng.

## 15. Multipart/form-data: boundary, part headers và limit

Một multipart request có **Content-Type: multipart/form-data; boundary=...** và body chứa nhiều parts. Mỗi part có thể có Content-Disposition, Content-Type, filename và bytes của file. Khi boundary sai hoặc body bị cắt, multipart parser có thể thất bại **sau khi** Tomcat đã chấp nhận HTTP request line/header.

Các nhóm lỗi phổ biến:

- Client tự đặt Content-Type: multipart/form-data nhưng **quên boundary**.
- Client gửi boundary trong header nhưng body sử dụng marker khác.
- Client tự đặt Content-Length không tương ứng bytes thực.
- Proxy cắt/giới hạn request trước Tomcat.
- Số parts vượt giới hạn hoặc header của một part quá lớn.
- Multipart size limit của Spring Boot/Servlet thấp hơn kích thước upload.
- Multipart resolver, Filter hoặc app cố đọc request body nhiều lần.

### Để HTTP client tự dựng boundary

~~~bash
# Chỉ gửi file thử nghiệm không nhạy cảm vào staging được cấp quyền.
curl -i \
  -F "name=sample" \
  -F "file=@./sample.txt;type=text/plain" \
  http://127.0.0.1:8080/upload
~~~

curl với -F sẽ tự tạo multipart boundary. **Không** bổ sung thủ công Content-Type: multipart/form-data vào lệnh trên, vì có thể làm mất phần boundary do curl cần thiết lập. Nếu framework trả 400, đọc exception và xác minh actual Content-Type, số parts, size, thư mục temp và app-specific validation.

### Giới hạn độc lập

Tomcat có maxParameterCount, maxPartCount, maxPartHeaderSize và maxPostSize với phạm vi khác nhau; Spring Boot có các multipart options như max-file-size, max-request-size và file-size-threshold theo phiên bản. Ingress cũng có request body max size. Không tăng tất cả các tham số để chữa một ca 400; **xác định tên limit đã bị chạm**.

Nếu số parts hoặc parameters bị bỏ qua theo một số đường parse, FailedRequestFilter hoặc validation ở application có thể cần để bảo đảm request bị từ chối thay vì silently thiếu dữ liệu. Hãy xem cả memory impact khi tăng parts/part header sizes và connection concurrency.

## 16. Spring MVC và application trả 400 dù HTTP request hoàn toàn hợp lệ

Khi request line/headers/body framing đã hợp lệ, Spring MVC có thể nhận request và trả 400 vì:

- Request body JSON sai cú pháp (ví dụ dấu phẩy cuối theo parser không hỗ trợ).
- JSON đúng cú pháp nhưng không map được sang DTO vì type mismatch.
- Thiếu required request parameter, path variable hoặc header mà handler yêu cầu.
- Bean Validation không đạt điều kiện @NotNull, @Size, @Min, v.v.
- Một converter không đọc được media type/content phù hợp, hoặc custom exception handler map thành 400.
- Business validation được ứng dụng chủ động thiết kế trả 400.

Ví dụ endpoint:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

record CreateOrderRequest(
    @NotBlank String sku,
    @Min(1) int quantity) {}

@RestController
public final class OrderController {
    @PostMapping("/api/orders")
    public ResponseEntity<Void> create(
            @Valid @RequestBody CreateOrderRequest input) {
        // Lưu đơn hàng trong service thực, không phải ví dụ này.
        return ResponseEntity.accepted().build();
    }
}
~~~

Đây là ví dụ cho Spring Boot nhánh Jakarta (ví dụ Boot 3.x) và cần dependency validation tương thích. Method trả 202 vì bài minh họa luồng nhận input, không phải một API orders production. Khi DTO không hợp lệ, lỗi có thể được Spring xử lý thành 400, **nhưng đây là application-layer 400 chứ không phải Coyote parser 400**.

### Hai dạng request lỗi cần tách biệt

~~~text
Case A: GET /items?filter={"x":1}  (raw request target không hợp lệ)
  -> Có thể bị Connector từ chối
  -> Controller/ExceptionHandler không chạy

Case B: POST /api/orders với JSON {"quantity": "wrong"}
  -> HTTP parsing thành công
  -> Spring MVC body conversion/validation thất bại
  -> Controller method có thể chưa được gọi, nhưng framework có log exception
~~~

Trong Case B, một servlet Filter có thể thấy request, nhưng Controller method chưa chắc được thực thi vì argument conversion xảy ra trước khi method được gọi.

### Tránh log dữ liệu bí mật để tìm lỗi JSON

Structured error nên bao gồm **request ID, safe field name, error code và client guidance**, không trả stack trace hoặc raw body có password. Một global exception handler có thể chuyển lỗi thành Problem Details theo chuẩn API, nhưng không được **nuốt lỗi parser ở Connector** vì những requests đó chưa vào Spring.

## 17. CORS, CSRF, auth và route mismatch thường bị gắn nhầm là 400

Không nên mặc định mọi thất bại khi frontend gọi API là invalid request parsing. Ví dụ:

| Tình huống | Thường thể hiện | Kiểm tra |
|---|---|---|
| Browser preflight OPTIONS không được phép | CORS error trong browser, đôi khi 403/4xx | Origin, allowed methods/headers, proxy OPTIONS |
| CSRF token thiếu hoặc sai | Thường 403 theo security config | CSRF policy, session/cookies |
| Authentication token thiếu/hết hạn | 401 hoặc redirect tùy stack | WWW-Authenticate, login filter |
| Authorization không đủ | 403 | Role/scope/tenant/object policy |
| Context path hoặc Servlet mapping sai | 404 hoặc application routing error | Host/Context/Servlet mapping |
| JSON không deserialize được | Thường 400 từ MVC | Exception resolver, DTO |
| Proxy trả HTML 400 | Có thể edge parser/WAF | Proxy logs, upstream status |

Một JavaScript client có thể in **CORS error** ngay cả khi underlying response là 400 do proxy và response thiếu Access-Control-Allow-Origin. Khi đó có **hai vấn đề**: nguồn 400 và lỗi trình duyệt không cho script đọc response. Xem network tab và proxy logs, không chỉ thông điệp “blocked by CORS”.

## 18. Tomcat logging: parser error có thể bị giới hạn tần suất

Khi Coyote thấy malformed request line hoặc header, log thường xuất hiện ở các logger thuộc **org.apache.coyote.http11** hoặc các lớp parsing liên quan. Để hạn chế log flooding từ malformed requests trên Internet, Tomcat có cơ chế **UserDataHelper** điều chỉnh cách log/suppression của một số lỗi do dữ liệu không hợp lệ.

Ví dụ log minh họa (không phải output bắt buộc của một bản Tomcat):

~~~text
WARN ... Error parsing HTTP request header
java.lang.IllegalArgumentException:
  Invalid character found in the request target
Note: further occurrences ... may be logged at DEBUG
~~~

**Không dựa vào việc một lỗi chỉ xuất hiện một lần để kết luận nó chỉ xảy ra một lần**; log có thể suppress/sampling. Tomcat có system properties liên quan org.apache.juli.logging.UserDataHelper.* tùy version, nhưng bật verbose logging trong production có thể gây log flood và ghi thông tin request nhạy cảm.

### Các nguồn tín hiệu nên kết hợp

- Proxy/access log: response status, upstream status, request time, upstream address và request ID.
- Tomcat AccessLogValve: status/request processing theo điều kiện logging thực tế.
- Coyote parser logs: reason invalid method/target/header, header limit hoặc Host.
- Container/framework logs: parameter parsing, multipart, Spring HttpMessageNotReadableException, validation exception.
- Metrics: tỉ lệ 400 trên từng instance/protocol/route, số header-limit errors và mốc deploy/proxy change.

**Nếu Coyote từ chối request trước Servlet**, một Filter tự thêm correlation ID không thể chạy; tạo ID tin cậy sớm ở edge/proxy, kết hợp thời gian, source socket và instance identity để truy dấu. Tránh tin request ID do client tự cung cấp mà không kiểm tra độ dài/ký tự để chống log injection.

### Vì sao AccessLogValve không luôn có request URI?

Access log của container có thể ghi lỗi nhận được ở mức Connector, nhưng request target có thể chưa parse xong hoặc một trường log không có giá trị đáng tin. Hơn nữa, một request bị WAF/proxy từ chối **không hề đến Tomcat** nên AccessLogValve sẽ không ghi. Không suy “không có URI ở Tomcat” thành “client không gửi request”.

## 19. Thiết kế log cho điều tra 400 mà không rò rỉ dữ liệu

Các trường tối thiểu hữu ích:

~~~text
timestamp_utc
edge_request_id / proxy_request_id
instance_id / pod_name / connector_port
client_protocol / upstream_protocol
method
safe_route_label (nếu biết)
status (client-facing) / upstream_status
request_line_length / header_bytes / header_count (nếu thu thập được)
parser_error_category (không chứa raw credential)
duration / upstream_connect_time
app_trace_present = true/false
~~~

Các tên trên là **schema gợi ý**, không phải metrics tự có ở mọi Tomcat/ingress. Đặc biệt, parser_error_category có thể chỉ có trong server logs và không được hiển thị qua request object.

### Bảo vệ dữ liệu trong logs

- **Không** log đầy đủ Authorization, Cookie, session IDs, private query values hoặc multipart payload.
- URL path/query cũng có thể chứa PII: chỉ ghi route template và hashed/safe sampled value khi phù hợp.
- Không bật connector debug vô thời hạn cho toàn bộ traffic.
- Đặt retention, ACL, masking/redaction và sampling cho log của WAF/proxy/Tomcat.
- Nếu raw packet capture thực sự cần thiết, chỉ thực hiện trong môi trường được cấp quyền; TLS sẽ mã hóa payload trên wire, và decrypted captures có rủi ro dữ liệu cao.

Mục tiêu là đủ bằng chứng để biết **hop, loại lỗi, giới hạn và thời điểm**, không phải lưu toàn bộ nội dung của request bị lỗi.

## 20. Reproduce 400 an toàn bằng curl

Các lệnh sau giả định **một môi trường staging/localhost do bạn sở hữu**, endpoint thực có thể khác. Chúng chủ yếu xác minh client encoding và vị trí lỗi; không cố gửi những request giả lập tấn công vào production.

### A. Gửi query value Unicode hoặc JSON đã encode

~~~bash
curl -sv --get \
  --data-urlencode 'q={"city":"Đà Nẵng"}' \
  'http://127.0.0.1:8080/search'
~~~

Tùy chọn --data-urlencode encode query parameter value thay vì tự ghép JSON raw vào URL. Nếu app trả 404 vì không có /search, đó là chuyện routing của demo, không chứng minh parser lỗi. Đối chiếu request target qua verbose output ở môi trường test và application value sau decode.

### B. Kiểm tra path encoding mà không để client tự chuẩn hóa mất dấu vết

~~~bash
curl -sv --path-as-is \
  'http://127.0.0.1:8080/items/a%2Fb'
~~~

Tùy chọn --path-as-is yêu cầu curl không tự loại bỏ một số dot segments như thường lệ; nó **không vô hiệu hóa toàn bộ URL validation/escaping của curl** và không bảo đảm mọi ký tự raw được gửi nguyên vẹn. Request encoded slash có thể bị Tomcat reject theo policy, hoặc được proxy xử lý trước; phải xem cùng route ở các tầng.

### C. Gửi JSON body để xác định lỗi framework

~~~bash
curl -si \
  -H 'Content-Type: application/json' \
  --data-binary '{"sku":"A-123","quantity":2}' \
  'http://127.0.0.1:8080/api/orders'
~~~

Nếu JSON hợp lệ được xử lý, tiếp theo có thể thử **DTO validation** bằng giá trị không hợp lệ trên staging và xem exception resolver. Đừng tự sửa Content-Length hoặc Transfer-Encoding khi gửi request từ curl; để HTTP client tạo framing chuẩn.

### D. So sánh có cookie và không cookie

~~~bash
# Không có session cookie:
curl -sv 'http://127.0.0.1:8080/dashboard'

# Cookie thử nghiệm, không phải credential thực:
curl -sv -H 'Cookie: test_session=example' \
  'http://127.0.0.1:8080/dashboard'
~~~

Không copy cookie thật từ browser vào terminal logs hoặc ticket. Nếu chỉ browser lỗi 400, đo **kích thước Cookie header tại edge** bằng phương pháp instrumentation an toàn; một cookie thử nghiệm nhỏ chưa tái hiện được oversized Cookie header.

### E. Chỉ dùng chế độ trace khi kiểm soát dữ liệu

~~~bash
# Trên staging, trace có thể chứa request headers và payload.
curl --trace-ascii /tmp/request-trace.txt \
  --get --data-urlencode 'q=demo' \
  'http://127.0.0.1:8080/search'
~~~

Trace file cần được bảo vệ và xóa đúng retention; **không dùng lệnh này với login token, cookie thật hoặc dữ liệu cá nhân**. Với HTTPS, curl trace có thể chứa request đã giải mã ở phía client; không coi nó an toàn chỉ vì kết nối TLS được mã hóa khi đi qua mạng.

## 21. Cách xác nhận proxy hay Tomcat trả 400

Đối với Nginx/ingress hoặc reverse proxy tương tự, một access log có thể cung cấp:

~~~text
client_status=400
upstream_status=-
upstream_addr=-
~~~

Các trường trên là **ví dụ minh họa schema**, không phải format sẵn có ở mọi proxy. Giá trị upstream_status rỗng/gạch ngang thường gợi ý proxy chưa nhận response HTTP từ upstream; cần xem proxy version, failure cases và error log trước khi kết luận tuyệt đối.

So sánh với:

~~~text
client_status=400
upstream_status=400
upstream_addr=10.2.0.17:8080
~~~

Điều này gợi ý upstream đã gửi 400, nhưng upstream có thể là thêm một gateway khác, không nhất thiết Tomcat. Truy dấu **toàn bộ chuỗi hop**, nhất là hệ thống có CDN → WAF → ingress → service mesh → Tomcat.

### Cách đối chiếu đúng

1. Lấy cùng một request ID/timestamp và public URL.
2. Tìm edge/proxy log, client status và upstream status/address.
3. Tìm log của **đúng Tomcat instance** mà proxy đã gọi; không grep một Pod khác.
4. Nếu Tomcat có parser warning, kiểm tra loại lỗi và connector port/protocol.
5. Nếu ứng dụng có request trace, kiểm tra validation/exception resolver.
6. So sánh request target/Host/headers giữa hop theo **mô hình redacted**, không truyền raw credential.
7. Thử request tương đương trên staging ở các tầng được phép, không làm bypass security policy trên production.

Nếu edge trả 400 và không forward, thay server.xml trên Tomcat sẽ **không có tác dụng**. Nếu Tomcat từ chối trước Filter, sửa @ControllerAdvice cũng **không có tác dụng**. Đây là nguyên tắc tiết kiệm thời gian nhất trong điều tra 400.

## 22. Các giới hạn Tomcat nên đọc trước khi sửa cấu hình

Đọc đúng **Connector đang phục vụ request**. Một Tomcat instance có thể có Connector HTTP/1.1 8080, HTTPS 8443, AJP hoặc HTTP/2 integration; cấu hình của một Connector không thay thế mọi Connector khác. Với Spring Boot embedded Tomcat, các properties/customizers có thể ghi đè cấu hình gốc.

| Nhóm | Thuộc tính cần kiểm tra | Điều phải xác minh |
|---|---|---|
| Parser và URL | relaxedPathChars, relaxedQueryChars | Có character nào đang được cho phép ngoài chuẩn? |
| URI decoding | URIEncoding, useBodyEncodingForURI | Decode đúng path/query/form? |
| Encoded separators | encodedSolidusHandling, encodedReverseSolidusHandling | Policy cho %2F, %5C và proxy normalization |
| Header syntax | rejectIllegalHeader (nhánh có hỗ trợ) | Đầu vào illegal bị reject/ignore theo version |
| Host | allowHostHeaderMismatch (nhánh có hỗ trợ) | Proxy đã sửa Host/authority đúng chưa? |
| Header size | maxHttpRequestHeaderSize, maxHttpHeaderSize | Byte limit thực và memory impact |
| Header count | maxHeaderCount, maxCookieCount | Số field/cookies, không phải chỉ bytes |
| Parameters | maxParameterCount, maxPostSize | Parameter parsing và chính sách FailedRequestFilter |
| Multipart | maxPartCount, maxPartHeaderSize, MultipartConfig | Part count/header/size, resolver và quota |
| Body framing | maxSwallowSize, request upload timeout | Tình huống aborted upload, không nhầm JSON body limit |
| Protocol | HTTP/2 UpgradeProtocol, TLS/ALPN | Có mismatch ở ingress/proxy hay không? |

### Ví dụ external Tomcat Connector có giới hạn cụ thể

~~~xml
<!-- server.xml ví dụ cho HTTP/1.1 nội bộ, phải đánh giá trước production. -->
<Connector port="8080"
           protocol="HTTP/1.1"
           URIEncoding="UTF-8"
           encodedSolidusHandling="reject"
           maxHttpRequestHeaderSize="16384"
           maxHeaderCount="100"
           maxParameterCount="10000" />
~~~

Những con số chỉ minh họa: tăng header limit từ mặc định làm tăng memory overhead; **không đặt các giá trị trên chỉ vì người dùng báo 400**. Proxy vẫn có thể giới hạn 8 KiB và từ chối trước, nên chỉ sửa Tomcat không thay đổi hành vi client-facing.

### Khi nào cân nhắc relaxedQueryChars?

Tomcat 10.1 hỗ trợ relaxedQueryChars/relaxedPathChars cho một tập ký tự raw nhất định, ví dụ bracket, brace và dấu pipe; không phải cơ chế cho phép mọi ký tự hoặc bytes tùy ý. Nếu bạn phải hỗ trợ legacy clients không thể sửa ngay, có thể cân nhắc **allowlist tối thiểu ở query và thử nghiệm bảo mật đầy đủ**. Vẫn nên ưu tiên sửa client gửi percent-encoding đúng chuẩn.

**Không** dùng relaxedPathChars để cho phép các ký tự nguy hiểm vượt qua normalization và route authorization. Không thể nới parser ở Tomcat rồi mặc định WAF, proxy, cache và framework sẽ hiểu URL theo cùng cách.

## 23. Tình huống A: query chứa JSON raw, Connector trả 400

**Bối cảnh:** Một client legacy gửi filter JSON như một chuỗi raw trong query, ví dụ:

~~~text
GET /search?filter={"status":"NEW"} HTTP/1.1
Host: api.example.test
~~~

Sau khi nâng cấp Tomcat hoặc thêm proxy chặt hơn, endpoint trả 400, trong khi request dùng query đơn giản vẫn thành công.

**Các giả thuyết phải phân biệt:**

- Ký tự raw như brace/quote không hợp lệ theo HTTP request target grammar được Connector chấp nhận.
- Proxy đã reject request trước Tomcat.
- Client mới đang encode khác client cũ.
- Server trả application-level 400 vì filter JSON không đúng format, **nếu request đã qua parser**.

**Bằng chứng:** nếu Coyote log “Invalid character found in the request target” đúng instance/timestamp và application trace không xuất hiện, 400 nhiều khả năng đến từ Tomcat parser. Nếu edge upstream_status trống, có thể do proxy.

**Hướng xử lý:**

1. Thử query bằng URI builder hoặc curl --data-urlencode trên staging.
2. So sánh request target trước và sau proxy, không log nguyên filter của người dùng.
3. Sửa SDK/browser code để encode query parameter value.
4. Với payload phức tạp, thiết kế POST application/json nếu API contract cho phép.
5. Chỉ cân nhắc relaxedQueryChars tối thiểu như **biện pháp tương thích có hạn**, đi kèm security review và kế hoạch bỏ.

**Không** bật relaxedPathChars và relaxedQueryChars rộng cùng lúc chỉ vì một JSON query. Ký tự raw được nới có thể thay đổi cách proxy và Tomcat normalize request.

## 24. Tình huống B: encoded slash trong path ID

**Bối cảnh:** API GET /documents/{id} dùng một ID do hệ thống khác sinh, đôi lúc chứa slash. Client encode thành /documents/a%2Fb, nhưng một số request nhận 400 sau khi nâng bản Tomcat hoặc thay ingress.

**Quan sát giả định:**

~~~text
/documents/abc       -> 200
/documents/a%2Fb     -> 400 tại một số node
/documents/a%252Fb   -> route khác hoặc 404
~~~

**Giải thích:** encodedSolidusHandling của Tomcat có thể reject %2F theo chính sách, còn proxy có thể decode/rewrite trước. Double encoding có thể tạo path không khớp hoặc an ninh không nhất quán giữa các tầng.

**Cách xử lý:**

1. Đọc chính xác public URL và upstream request target (redacted).
2. Kiểm tra encodedSolidusHandling, ingress normalization và HTTP/2/HTTP/1.1 conversion.
3. Xác định liệu ID có thực sự cần chứa path separator.
4. Ưu tiên **URL-safe opaque identifier** (ví dụ base64url/UUID) hoặc query parameter có encoding rõ ràng.
5. Nếu policy cho phép encoded slash, đánh giá threat model và route authorization cùng proxy; kiểm thử dot segments, backslash, double encoding và cache.

Chuyển sang encodedSolidusHandling=decode có thể biến một segment thành hai segments sau normalization; **đó không phải sửa lỗi thuần túy về hiển thị chữ**, mà là thay đổi ranh giới định tuyến và quyền truy cập.

## 25. Tình huống C: dữ liệu Unicode sai nhưng không phải parser 400

**Bối cảnh:** Khách hàng tìm “Đà Nẵng”. Request có %C4%90%C3%A0%20N%E1%BA%B5ng trong query, response 200 nhưng database nhận chuỗi lỗi hiển thị; một số clients khác nhận 400 khi dùng percent escapes không hoàn chỉnh.

Có **hai lỗi khác nhau**:

1. **Mojibake:** URI/form body được decode bằng charset sai ở một tầng, request vẫn hợp cú pháp.
2. **Malformed encoding:** một escape %HH sai hoặc byte sequence bị parser từ chối; có thể dẫn tới 400 hoặc parameter parsing failure.

**Khắc phục:**

- Đối chiếu bytes của URI query đã encode và giá trị sau decode trong ứng dụng test.
- Kiểm tra URIEncoding ở đúng Connector và useBodyEncodingForURI nếu đang dùng compatibility mode.
- Với POST form, đặt request encoding trước lần getParameter đầu tiên.
- Với JSON body, xác minh Content-Type và JSON converter, không đổi URIEncoding để sửa request body.
- Đặt regression tests cho tiếng Việt, emoji, dấu phần trăm literal và trường hợp invalid percent-encoding.

**Bài học:** nếu response vẫn 200 nhưng ký tự sai, đổi relaxedQueryChars hoặc tăng header limit không giải quyết. Nếu request trả 400 trước Controller, xem malformed URI/header thay vì chỉ dữ liệu tiếng Việt.

## 26. Tình huống D: browser có nhiều Cookie, curl thì thành công

**Bối cảnh:** Một nhóm người dùng sau vài tháng sử dụng gặp 400 khi vào dashboard. Mở tab ẩn danh hoặc dùng curl không gửi cookie thì bình thường. Nginx có thể báo header quá lớn, hoặc Tomcat Coyote log “Request header is too large”.

**Khả năng gây lỗi:** Cookie header phình to do nhiều cookies cùng tên khác Domain/Path, tracking, session persistence không đúng hoặc auth token dài. Tổng request-line/headers vượt limit ở một tầng.

**Cách điều tra:**

1. Xác định proxy hay Tomcat tạo 400/431 qua upstream status.
2. Đo tổng header bytes, số cookies và tên cookie loại nào đang lặp **không thu thập giá trị**.
3. Kiểm tra Set-Cookie của ứng dụng và domain/path, Max-Age, SameSite, expiration.
4. Đảm bảo không lưu trạng thái lớn trong cookie hay lặp phiên mới không xóa phiên cũ.
5. Nếu điều chỉnh maxHttpRequestHeaderSize hoặc proxy buffers, tính memory footprint và đặt giới hạn hợp lý.
6. Test nhiều browser profiles và các trường hợp Cookie vắng mặt, nhỏ, sát ngưỡng và vượt ngưỡng.

**Đừng trả lời người dùng rằng họ chỉ cần xóa cookie** rồi kết luận incident đã được xử lý. Xóa cookie là bước khoanh vùng, nhưng **nguồn tạo cookie phình to** cần được sửa để lỗi không tái diễn.

## 27. Tình huống E: Host header mismatch sau thay ingress

**Bối cảnh:** Một dịch vụ trả 400 chỉ khi đi qua ingress mới. Cùng route request trực tiếp trong mạng staging tới backend hoạt động. Ingress chuyển absolute-form request target hoặc sửa Host khác authority của target.

**Khả năng:** proxy rewrite chưa đúng; Tomcat reject khi Host trong request target không khớp Host header theo kiểm tra cấu hình, hoặc ingress tự trả 400 vì Host sai.

**Cách xử lý:**

1. Xác minh scheme/port/public Host và upstream Host theo cấu hình ingress.
2. Phân biệt request target origin-form, absolute-form và HTTP/2 :authority.
3. Kiểm tra proxy forwarding/rewriting, virtual Host mapping, X-Forwarded-Host/Forwarded trust.
4. Xác định hop trả 400 bằng proxy upstream status và Coyote logs.
5. Sửa Host/authority ở đúng proxy; không mặc định dùng allowHostHeaderMismatch=true.
6. Thử host hợp lệ/sai, redirect URL, cookies Domain/Secure và multi-tenant host routing.

**Cảnh báo:** Cho phép client kiểm soát Host hoặc forwarded headers không đáng tin có thể gây host-header injection, redirect poisoning, cache-key confusion và cross-tenant route issues. Không hạ tiêu chuẩn chỉ để làm một test thành công.

## 28. Tình huống F: Tomcat access log có 400, nhưng Controller không bắt được

**Bối cảnh:** Developer thêm @ControllerAdvice và Filter logging để tìm lỗi JSON. Họ thấy browser nhận 400, application trace không có, nhưng một Tomcat instance có Coyote log invalid method/target.

**Nguyên nhân:** request bị loại ở **HTTP parser trước khi Servlet application được gọi**, nên ControllerAdvice hoặc @ExceptionHandler của Spring MVC không nhận exception.

**Quy trình điều tra:**

1. Tìm edge/proxy request ID, upstream server và status.
2. Xem Tomcat Connector log, chú ý malformed request line/headers.
3. Phân loại lỗi theo Host, target, method, header size, encoded slash hoặc protocol mismatch.
4. Kiểm tra URL/client builder, scheme/port, ingress rewrite và SDK version.
5. Sửa ở client/proxy/Connector đúng tầng; viết test để request hợp lệ đi qua parser.

Ngược lại, nếu log Spring có **HttpMessageNotReadableException** hoặc method argument validation và Filter request marker xuất hiện, đây là app/framework 400; thay maxHttpRequestHeaderSize thường không giúp gì.

## 29. Tình huống G: multipart form nhiều parts bị từ chối

**Bối cảnh:** Upload một file hoạt động, nhưng upload nhiều ảnh kèm metadata theo form parts trả 400/413 hoặc thiếu một số parameters. Dữ liệu vẫn dưới tổng file-size limit.

**Giả thuyết:** đã chạm maxParameterCount/maxPartCount/maxPartHeaderSize hoặc multipart resolver limitation, không nhất thiết tổng body bytes. Một số tổ hợp có thể bỏ qua vượt ngưỡng mà không trả 400 trừ khi có FailedRequestFilter hoặc validation.

**Cách xử lý:**

1. Ghi số parts, số fields, tổng body bytes và từng file size trong môi trường test.
2. Đối chiếu Tomcat Connector limits, Servlet MultipartConfig, Spring multipart config và proxy body limits.
3. Đọc failure reason từ container/framework, không chỉ status cuối.
4. Để HTTP client tự tạo Content-Type boundary và Content-Length.
5. Nếu tăng limits, tính memory/disk footprint: many parts × part header sizes × concurrency.
6. Đặt giới hạn nghiệp vụ về số file trong một request và kiểm tra không bỏ sót fields.

Tham số maxPostSize không phải general size cap cho mọi binary upload. **Không dùng một cấu hình maxPostSize=-1 như nút “bật upload không giới hạn”**; nó bỏ một rào chắn và có thể không giải quyết nguồn 400.

## 30. Tình huống H: HTTP/2 thất bại, HTTP/1.1 vẫn thành công

**Bối cảnh:** Browser và mobile SDK dùng HTTP/2 qua TLS; curl --http1.1 tới cùng hostname thành công, còn một số HTTP/2 requests bị reset hoặc trả 400 qua ingress.

**Giả thuyết cần phân biệt:**

- Pseudo-headers của HTTP/2 không hợp lệ hoặc :authority sai.
- Proxy h2 → h1 chuyển Host hoặc request path khác dự kiến.
- Header name/value/count/size chạm giới hạn tại HTTP/2 stack.
- HTTP/2 stream protocol error chứ không phải HTTP 400 response.
- TLS/ALPN hoặc proxy connection reuse gây lỗi độc lập.

**Kiểm tra:**

1. Xác nhận protocol thực qua logs/ALPN; không suy từ browser icon.
2. Chạy cùng một request an toàn bằng curl --http1.1 và --http2 nếu client hỗ trợ.
3. Đối chiếu edge ingress HTTP/2 errors, upstream HTTP protocol và Tomcat logs.
4. So sánh Host/:authority và các header values đã redaction.
5. Kiểm tra h2 limits và HTTP/1.1 Connector tương ứng; cập nhật component cần thiết.
6. Test lại cả HTTP/2 và HTTP/1.1 với request trên/sát giới hạn.

Đừng ép toàn bộ client về HTTP/1.1 vĩnh viễn chỉ để che lỗi ở một proxy mới; đó có thể là mitigation tạm có đánh giá rủi ro, không phải sửa nguyên nhân.

## 31. Tình huống I: một client dùng sai cổng HTTP/HTTPS

**Bối cảnh:** Có log Coyote “Invalid character found in method name” lặp lại, đôi khi bắt đầu bằng bytes không giống một HTTP method, ngay sau khi đổi proxy backend port.

**Khả năng:** một health checker, load balancer hoặc client đang **gửi TLS handshake bytes tới cổng HTTP plaintext**, hoặc gửi HTTP plaintext tới cổng HTTPS. Trường hợp đầu có thể khiến HTTP parser từ chối bytes; trường hợp sau thường là lỗi TLS protocol/handshake, không nhất thiết có response HTTP 400.

**Các bước:**

1. Xác nhận port của Tomcat Connector, TLS termination, upstream scheme và SNI/ALPN nếu cần.
2. So sánh proxy config trước/sau deploy và actual backend protocol.
3. Kiểm tra request đến từ health checker/service mesh hay public client.
4. Dùng curl http:// và https:// đúng cổng **trên staging có quyền**, xem TLS/HTTP negotiation.
5. Sửa upstream protocol, không nới method token validation.

**Bài học:** thông điệp “invalid method” không phải lúc nào do một client gõ nhầm GET. Nó còn là tín hiệu **giao thức không khớp tầng**, đặc biệt sau thay đổi ingress/proxy/TLS.

## 32. Runbook production: xử lý 400 theo lớp trong 15 phút đầu

### Bước 1 — Tập hợp thông tin tối thiểu

Ghi thời gian UTC, public URL dạng đã redaction, method, client type/version, request ID, status, domain, region, cluster/Pod hoặc VM instance, protocol (HTTP/1.1 hay HTTP/2), mốc deployment gần nhất và tỷ lệ lỗi 400.

Tìm phạm vi:

- Một user hay mọi user?
- Chỉ browser có cookies hay cả curl/mobile?
- Chỉ query có ký tự đặc biệt hay mọi query?
- Chỉ một route, một host/ingress, một Connector hoặc một phiên bản client?
- Lỗi bắt đầu sau thay đổi proxy, WAF rules, Tomcat version, encoding config hoặc application DTO?

Không cần raw Authorization/Cookie/body để làm các bước đầu tiên. **Thu thập bằng chứng tối thiểu trước khi tái hiện bằng request nhạy cảm.**

### Bước 2 — Xác định hop tạo 400

~~~mermaid
flowchart TD
    A["Client nhận 400"] --> B{"Edge/proxy có upstream HTTP response?"}
    B -->|Không| P["Kiểm tra parser, WAF, header/URI limit tại edge"]
    B -->|Có| C{"Có Coyote error trên đúng Tomcat?"}
    C -->|Có| T["Kiểm tra method, request target, Host, headers, framing"]
    C -->|Không| D{"Application trace/Filter marker có xuất hiện?"}
    D -->|Có| F["Kiểm tra parameters, multipart, JSON conversion, validation"]
    D -->|Không| E["Kiểm tra access logs, suppression, middle hop, correlation"]
    P --> R["Sửa đúng tầng; kiểm thử lại từ client"]
    T --> R
    F --> R
    E --> R
~~~

Sơ đồ là **decision support**, không phải phép chứng minh tuyệt đối: log có thể sampling/suppression, request ID có thể bị mất, một response upstream có thể do service mesh chứ không phải Tomcat. Dùng thêm error logs và packet/protocol evidence được cấp phép nếu cần.

### Bước 3 — Phân nhóm dấu hiệu, không sửa trước khi phân loại

| Dấu hiệu | Điều tra trước |
|---|---|
| Invalid character in request target | Raw reserved chars, percent encoding, proxy rewrite |
| Invalid method name | Plaintext/TLS mismatch, malformed method, protocol/port |
| Request header is too large | Cookie, Authorization token, request line length, limit từng hop |
| Illegal header name/value | Client HTTP library, header injection, proxy transform |
| Invalid Host/mismatch | Host/authority, absolute-form, virtual host, proxy config |
| Parameter parse failed | maxParameterCount, malformed form/query, charset |
| Boundary missing or multipart exception | Content-Type, client library, part count/size, truncated body |
| HttpMessageNotReadableException | Spring MVC JSON body/conversion |
| 400 chỉ HTTP/2 | Pseudo-headers, ALPN/ingress h2 handling, limits |
| HTTP status không có nhưng connection reset | TLS/protocol/framing/network; chưa chắc HTTP 400 |

### Bước 4 — Kiểm tra config có hiệu lực

Đọc **đúng Connector đang chạy** và phiên bản Tomcat/Boot/ingress hiện tại. Với standalone Tomcat, server.xml có thể định nghĩa nhiều Connectors; với embedded Tomcat, cấu hình có thể được framework customizer override. Đừng suy rằng sửa một file XML không được runtime đọc sẽ có hiệu lực.

Đối chiếu: URIEncoding, useBodyEncodingForURI, encodedSolidusHandling, relaxedQueryChars, maxHttpRequestHeaderSize, maxHeaderCount, maxParameterCount, maxPartCount, Host policies, body/request size limits. Giữ copy cấu hình trước thay đổi theo change management, **không mở rộng parser và security restrictions cùng lúc**.

### Bước 5 — Mitigate có kiểm soát

- Nếu client gửi raw JSON query, cập nhật SDK/URI builder và kiểm chứng backward compatibility.
- Nếu proxy sai Host/scheme, sửa route/forwarding trước, không disable Tomcat validation.
- Nếu cookie phình bất thường, sửa cookie lifecycle; dùng clear-cookie có chủ đích nếu cần.
- Nếu giới hạn hợp lý thấp hơn workload đã xác minh, tăng **vừa đủ** tại đúng hop, đo memory/security impact.
- Nếu app JSON validation lỗi, sửa API contract, input hoặc exception mapping; không chỉnh Connector.
- Nếu lỗi do protocol mismatch, sửa upstream scheme/port/TLS termination.
- Nếu lỗi xuất hiện sau một rollout, rollback có kiểm soát khi ảnh hưởng nghiêm trọng và đã lưu bằng chứng.

### Bước 6 — Xác nhận và lưu bài học

Kiểm tra tỉ lệ 400/431/413 theo instance, route, protocol và client sau thay đổi. So sánh error logs và request trace, xác nhận người dùng không phải **giảm cơ chế bảo mật** để gọi API. Ghi lại test case làm regression, root cause, thay đổi áp dụng, owner và thời hạn xóa workaround.

## 33. Ma trận kiểm thử hồi quy cho request parser và encoding

Một bộ kiểm thử tốt phải thực hiện trên **artifact và proxy/Connector version thật**, không chỉ gọi Controller bằng mock framework. MockMvc/unit test giúp kiểm tra JSON validation nhưng có thể **không kích hoạt HTTP parser Coyote**; integration test qua cổng Tomcat thật mới kiểm chứng được request line/header parsing.

| Nhóm test | Request cần thử | Kết quả cần xác minh |
|---|---|---|
| Baseline | GET /health với Host hợp lệ | Request được route và phản hồi theo API |
| Query Unicode | Tiếng Việt, emoji được encode UTF-8 đúng | Chuỗi sau decode khớp input |
| Raw reserved characters | Client cố gửi braces/brackets raw theo policy | Rejection/allowlist đúng, không bất đồng giữa hop |
| Percent escape | %20, %25, malformed % escape | Không decode lặp, lỗi được phát hiện |
| Encoded separators | %2F, %5C trong path | Policy đồng nhất giữa proxy/Tomcat/app |
| Double encoding | %252F, các chuỗi encode hai lần | Không bypass route/authorization |
| Form charset | application/x-www-form-urlencoded UTF-8 | Request parameters đúng sau filter |
| JSON converter | JSON hợp lệ, malformed và DTO sai kiểu | Phân biệt application 400 với parser 400 |
| Host | Host hợp lệ, sai authority hoặc thiếu theo protocol | Reject/route theo policy, không host injection |
| Header field syntax | Header hợp lệ và không hợp lệ trong staging | Từ chối input nguy hiểm theo version |
| Header size | Dưới, sát và vượt limit | Status và limit tại đúng hop, không OOM |
| Cookie count/size | Ít/nhiều cookies, token dài | Không silent failure, policy rõ |
| Parameter count | Dưới/sát/vượt maxParameterCount | Không mất dữ liệu âm thầm; filter nếu yêu cầu |
| Multipart | Một/nhiều parts, boundary đúng/sai | Parser error, quota và cleanup |
| Body framing | Client có framing đúng; test sai chỉ trong lab | Không desync giữa proxy/Connector |
| HTTP/1.1 vs HTTP/2 | Cùng endpoint/value qua hai giao thức | Giải mã/route nhất quán hoặc policy có giải thích |
| TLS termination | HTTP và HTTPS đúng port/scheme | Không gửi nhầm bytes giao thức |
| Security negative | Traversal, encoded slash, CRLF trong lab | Không vượt normalization/authorization |

### Đừng kiểm thử malformed framing trên production

Những case request smuggling/desync, control characters hoặc HTTP/2 protocol violations có thể gây ảnh hưởng tới connection pools của proxy và người dùng khác. Chỉ thử trên **staging/lab cô lập được cấp phép**, có rate/size caps và giám sát; không dùng payload không rõ tác động trên public endpoint.

### Chỉ số đạt

1. **Valid requests được xử lý đúng**, bao gồm Unicode, cookies và header trong contract.
2. **Malformed requests bị reject có dự đoán**, không lọt qua authorization hoặc gây HTTP desync.
3. **Response status và error code có thể truy vết** về hop và reason.
4. **Không rò rỉ dữ liệu** vào error page/log/traces khi input chứa credential.
5. Thay đổi header/parameter limits **không gây memory hoặc CPU spike bất thường** dưới concurrency test.
6. Những bản app/proxy Tomcat khác nhau trong cụm **không có policy diverge** ngoài thay đổi đã được quản lý.

## 34. Chính sách sửa lỗi mà không làm yếu lớp bảo vệ HTTP

Khi production đang có 400 tăng, giải pháp nhanh nhất dễ bị chọn là **nới mọi giới hạn** hoặc **bỏ kiểm tra**. Đây là những lựa chọn có rủi ro:

| Cách sửa dễ gây phản tác dụng | Tại sao nguy hiểm | Hướng phù hợp hơn |
|---|---|---|
| maxHttpRequestHeaderSize đặt rất lớn | Cấp phát memory trên request processors tăng theo concurrency | Sửa cookie/token, tăng vừa đủ nếu có bằng chứng |
| relaxedPathChars với nhiều raw characters | Proxy và app có thể hiểu path khác nhau, khó kiểm soát auth | Encode đúng từng segment hoặc redesign ID |
| encodedSolidusHandling=decode không đánh giá | Có thể thay đổi routing và authorization | URL-safe IDs hoặc policy nhất quán toàn chuỗi |
| rejectIllegalHeader=false | Chấp nhận header lỗi và tăng rủi ro parser discrepancy | Sửa client/library, giữ strict parser |
| allowHostHeaderMismatch=true | Host/authority mismatch có thể gây routing ambiguity | Sửa proxy Host/absolute URI generation |
| maxParameterCount rất lớn hoặc -1 | CPU/memory abuse khi có quá nhiều parameters | Giới hạn theo API contract + FailedRequestFilter |
| maxSwallowSize vô hạn | Có thể đọc bỏ body rất lớn dưới tải | Chọn giới hạn theo aborted upload behavior |
| Bỏ WAF/ingress để gọi thẳng backend | Vượt qua kiểm soát bảo mật/network | Test direct trong staging được cấp phép |
| Global exception handler đổi mọi lỗi thành 200 | Che lỗi thật, mất semantics và observability | Phân loại rõ parser/framework/validation |
| Log toàn request headers/body | Có thể lộ token/cookie/PII, gây log flood | Redacted structured metadata và sampling |

Khi cần một workaround tương thích tạm thời, ghi rõ **nguyên nhân, phạm vi client/route, thay đổi từng tầng, security review, rollback plan và ngày bỏ workaround**. Không xem việc 400 giảm về 0 là thành công nếu cùng lúc các malformed requests trước đây bị reject nay được chấp nhận mà thiếu validation.

## 35. Checklist chẩn đoán HTTP 400 trong Tomcat production

1. Ghi nhận request ID, timestamp UTC, client type/version, protocol và instance/Pod/Connector.
2. Xem tỷ lệ 400 và phân bố theo thời điểm triển khai, host, route, region và user cohort.
3. Phân biệt status 400 **HTTP response thật** với TLS handshake failure, reset hoặc client-side URL parsing error.
4. Xác định edge/proxy/ingress có tạo 400 hay đã chuyển upstream.
5. Nếu qua nhiều hops, truy toàn bộ chuỗi CDN/WAF → ingress → Tomcat → application.
6. So status client-facing với upstream status và source của response; không suy từ HTML error page.
7. Đọc Coyote/parser logs ở đúng Tomcat, lưu ý UserDataHelper có thể suppress repeated errors.
8. Kiểm tra request có vào Servlet Filter, framework resolver hoặc Controller hay chưa.
9. Nếu không vào app, kiểm tra method token, request target, HTTP version và framing.
10. Xác định URL query đang gửi raw reserved characters hay percent-encoded values.
11. Kiểm tra percent escapes %HH, invalid bytes và khả năng double-encoding.
12. Phân biệt path segment, query parameter và form body; encode mỗi thành phần đúng cách.
13. Xác nhận URIEncoding và useBodyEncodingForURI theo đúng Connector/version.
14. Nếu form fields sai chữ, kiểm tra charset và filter order trước getParameter.
15. Nếu JSON body lỗi, kiểm tra Content-Type, Jackson/message converter và DTO validation.
16. Nếu encoded slash/backslash xuất hiện, kiểm tra policy Tomcat + normalization của proxy/app.
17. Kiểm tra Host/authority, absolute-form request target và X-Forwarded-Host trust.
18. Kiểm tra rejectIllegalHeader hoặc strict header validation theo version; không vô cớ tắt.
19. Đo request-line/header total bytes, header count, Cookie bytes và số cookies.
20. Phân biệt maxHttpRequestHeaderSize, maxHeaderCount và maxCookieCount.
21. Nếu chỉ một browser lỗi, kiểm tra Cookie Domain/Path và token lifecycle, không chỉ xóa cookie.
22. Kiểm tra maxParameterCount/maxPostSize đúng semantics; xem FailedRequestFilter nếu cần reject parse errors.
23. Với multipart, kiểm tra boundary, part count/part headers, file/request size và temp storage.
24. Với body framing, kiểm tra Content-Length, Transfer-Encoding và sự đồng nhất giữa proxy/Connector.
25. Nếu lỗi riêng HTTP/2, kiểm tra ALPN, pseudo-headers, h2 limits và proxy conversion.
26. Nếu invalid method xuất hiện sau đổi cổng, kiểm tra HTTP/TLS scheme/protocol mismatch.
27. Không bật raw HTTP debug hoặc packet capture trên production khi chưa có quy trình bảo vệ PII/credential.
28. Reproduce an toàn bằng curl/HTTP client trên staging, để thư viện tạo Content-Length và multipart boundary.
29. Xác định chính xác Connector và config runtime; tránh sửa file không được ứng dụng đọc.
30. Sửa nguyên nhân ở tầng phát sinh thay vì tăng mọi limits hoặc thay global exception handler.
31. Nếu tăng header/parameter limits, kiểm tra memory/CPU impact dưới concurrency.
32. Bảo toàn các ranh giới chống traversal, host injection và request smuggling khi chỉnh parser.
33. Kiểm thử cả HTTP/1.1, HTTP/2, Unicode, cookie lớn, multipart và request malformed trong lab.
34. Xác minh tỉ lệ 400 giảm **mà không làm tăng 5xx, memory pressure hoặc security regressions**.
35. Ghi root cause, thay đổi, validation evidence, rollback plan và owner để tránh lặp sự cố.

## 36. Tài liệu tham khảo

- HTTP Semantics, RFC 9110 (400/4xx và status code semantics): https://www.rfc-editor.org/rfc/rfc9110
- HTTP/1.1, RFC 9112 (request line, header framing): https://www.rfc-editor.org/rfc/rfc9112
- HTTP/2, RFC 9113 (pseudo-headers và stream semantics): https://www.rfc-editor.org/rfc/rfc9113
- URI Generic Syntax, RFC 3986: https://www.rfc-editor.org/rfc/rfc3986
- UTF-8, RFC 3629: https://www.rfc-editor.org/rfc/rfc3629
- JSON, RFC 8259 (encoding và cú pháp JSON): https://www.rfc-editor.org/rfc/rfc8259
- Apache Tomcat 10.1 — HTTP Connector (URIEncoding, encoded slash, relaxed chars, header/parameter limits): https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — HTTP/2 UpgradeProtocol: https://tomcat.apache.org/tomcat-10.1-doc/config/http2.html
- Apache Tomcat 10.1 — Container Provided Filters (FailedRequestFilter, SetCharacterEncodingFilter): https://tomcat.apache.org/tomcat-10.1-doc/config/filter.html
- Apache Tomcat 10.1 — Runtime Attributes (parameter_parse_failed): https://tomcat.apache.org/tomcat-10.1-doc/config/runtime-attributes.html
- Apache Tomcat 10.1 — System Properties (UserDataHelper logging): https://tomcat.apache.org/tomcat-10.1-doc/config/systemprops.html
- Apache Tomcat 10.1 — Logging: https://tomcat.apache.org/tomcat-10.1-doc/logging.html
- Jakarta Servlet specification (request parameters, Servlet filtering, multipart): https://jakarta.ee/specifications/servlet/
- Spring Framework Reference — Spring MVC HTTP message conversion/validation: https://docs.spring.io/spring-framework/reference/web/webmvc.html
- Spring Boot Reference — Embedded Web Servers: https://docs.spring.io/spring-boot/reference/web/servlet.html
- curl documentation — URL options, traces and multipart forms: https://curl.se/docs/

Các tài liệu trên dùng để **đối chiếu bản triển khai thực**. Giá trị mặc định và attributes của Tomcat 9, 10.1, 11 có thể khác; Tomcat 9 dùng javax.servlet trong khi nhánh Jakarta tương ứng dùng jakarta.servlet. Spring Boot, ingress controller, WAF, CDN và JDK cũng có phiên bản/config khác nhau. Không sao chép một limit từ tài liệu của bản mới vào bản cũ rồi khẳng định kết quả tương đương.

## Kết luận

**400 Bad Request là một triệu chứng, không phải vị trí xảy ra lỗi.** Một request có thể bị loại tại CDN/WAF/proxy, Tomcat Connector/Coyote, Servlet parameter/multipart parsing hoặc Spring MVC validation. Cách giải quyết đúng là xác định **hop tạo response** trước, rồi đối chiếu request bytes/cú pháp, charset/percent-encoding, Host/authority, header length/count, body framing và application contract.

Đối với URL, ưu tiên **encode đúng path segment và query value ở client**, sử dụng UTF-8 nhất quán và tránh decode hai lần. Đối với headers, quản lý Cookie/token lifecycle, giới hạn theo workload đã đo và giữ strict parser để ngăn host/header injection hoặc request desync. Đối với form/JSON/multipart, kiểm tra bộ parser và size/count limits riêng, không đánh đồng với header limit. Với HTTP/2 và proxy, điều tra các đường chuyển giao giao thức trước khi chỉnh Connector.

Một quy trình production đáng tin cậy phải có **correlation giữa các tầng, logs đã redaction, khả năng tái hiện an toàn trên staging, kiểm thử cả valid/malformed requests và kế hoạch rollback**. Thành công không chỉ là giảm số lần trả 400, mà còn bảo đảm rằng **request hợp lệ được xử lý đúng, request không hợp lệ vẫn bị từ chối an toàn, và các tầng HTTP hiểu nhất quán cùng một request**.
