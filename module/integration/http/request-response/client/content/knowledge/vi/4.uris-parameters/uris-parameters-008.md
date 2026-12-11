# Chuyển hướng URL và kiểm tra lại máy chủ đích trong HTTP client

Khi HTTP client gửi yêu cầu đến một API, server có thể không trả ngay dữ liệu mà phản hồi **3xx Redirection** kèm header **Location**. Client phải quyết định có gửi thêm request tới URL được chỉ định hay không. Nếu tự động đi theo mọi Location, ứng dụng tích hợp có thể vô tình gửi dữ liệu, token hoặc request đến một **máy chủ khác với máy chủ ban đầu**, thậm chí tới dịch vụ nội bộ hoặc địa chỉ do kẻ tấn công kiểm soát.

Ví dụ, dịch vụ đối tác trả:

~~~http
HTTP/1.1 302 Found
Location: https://cdn.partner.example.com/v1/reports/42
~~~

Nếu đây là endpoint tải báo cáo, chuyển hướng tới CDN có thể là chủ đích hợp lệ. Nhưng với cùng request ban đầu, server hoặc một đường dẫn bị khai thác cũng có thể trả:

~~~http
HTTP/1.1 302 Found
Location: http://169.254.169.254/latest/meta-data/
~~~

URL thứ hai trỏ đến dải địa chỉ link-local thường được dùng cho metadata service trên hạ tầng cloud. HTTP client ở backend không được xem đây là đích tương đương với API đối tác. Điểm quan trọng là **mọi lần chuyển hướng đều là một quyết định kết nối mới**, cần áp dụng lại các quy tắc kiểm tra đích, xác thực, giới hạn tài nguyên và quan sát.

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, việc thiết kế HTTP client tin cậy bao gồm URI, header, phương thức, phản hồi, xác thực, timeout, retry, quản lý kết nối và kiểm thử sự cố mạng. Bài học thuộc chương **URI và tham số** này tập trung vào một phần dễ bị bỏ qua: **redirect thay đổi URI đích và có thể thay đổi ngữ nghĩa request**.

Sau bài học, người đọc có thể:

- Phân biệt ý nghĩa của **301, 302, 303, 307, 308**, đặc biệt với request có body.
- Hiểu cách resolve **Location** dạng tuyệt đối, tương đối và dạng **//host/path**.
- Xây chính sách **redirect theo từng hop** dựa trên scheme, host, cổng, origin, path và yêu cầu nghiệp vụ.
- Phát hiện giới hạn của việc kiểm tra hostname đơn thuần trước các rủi ro **SSRF, DNS rebinding, đổi IP khi kết nối**.
- Cấu hình JDK **HttpClient**, Spring **RestClient** và **WebClient** để không bỏ qua bước kiểm tra máy chủ đích.
- Kiểm thử redirect chain, vòng lặp, downgrade HTTPS, rò rỉ header nhạy cảm và timeout.

## 1. Điều gì xảy ra khi server trả redirect?

Một lần chuyển hướng gồm **hai hoặc nhiều HTTP exchange độc lập**. Client gửi request đầu tiên, nhận response 3xx, đọc Location, tính URI đích tiếp theo rồi có thể phát một request mới. Mỗi hop có thể lại trả 3xx:

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Client as HTTP client
    participant A as api.partner.example.com
    participant B as cdn.partner.example.com

    App->>Client: GET /v1/reports/42
    Client->>A: GET https://api.partner.example.com/v1/reports/42
    A-->>Client: 302 Location: https://cdn.partner.example.com/r/42
    Note over Client: Kiểm tra Location và đích B
    alt B được cho phép
        Client->>B: GET https://cdn.partner.example.com/r/42
        B-->>Client: 200 OK + body
        Client-->>App: Kết quả
    else B không được cho phép
        Client-->>App: Lỗi redirect bị từ chối
    end
~~~

Trong ví dụ trên, host đích **B** khác host **A**. Nếu chính sách chỉ cho phép **api.partner.example.com**, client phải từ chối, dù cả hai tên miền trông giống nhau. Nếu hợp đồng của đối tác thực sự cho phép CDN, việc chấp nhận **cdn.partner.example.com** phải là một quyết định cấu hình rõ ràng; đồng thời cần xác định **header nào được phép gửi sang CDN**.

Các khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Redirect response** | Response 3xx cho biết client có thể hoặc nên tham chiếu URI khác. |
| **Location** | Header thường chứa **URI-reference**: có thể là URI tuyệt đối hoặc tham chiếu tương đối. |
| **Hop** | Một lần client đi từ request/response hiện tại sang một URI tiếp theo. |
| **Redirect chain** | Chuỗi các hop, có thể đi qua nhiều host hoặc quay về URL cũ. |
| **Origin** | Bộ ba **scheme + host + cổng hiệu lực**. HTTPS cổng mặc định 443 và HTTPS cổng 8443 là hai origin khác nhau. |
| **Same-origin redirect** | URI mới có cùng scheme, host và cổng hiệu lực với URI trước. |
| **Cross-origin redirect** | URI mới khác ít nhất một trong ba thành phần trên. |
| **Downgrade** | Chuyển từ HTTPS sang HTTP, làm mất bảo vệ TLS trên chặng mới. |
| **Open redirect** | Endpoint bị lạm dụng để trả Location do đầu vào không đáng tin cậy kiểm soát. |
| **SSRF** | Server bị lợi dụng để gửi request tới địa chỉ ngoài phạm vi truy cập được phép. |

Redirect **không phải** cơ chế retry. Retry gửi lại một thao tác theo chính sách xử lý lỗi và idempotency; redirect là một **response chỉ dẫn URI mới**, đôi khi còn thay đổi method. Hai cơ chế có thể cùng xuất hiện trong một call chain và cần giới hạn tổng thời gian, số request.

## 2. Mã trạng thái nào dẫn tới chuyển hướng?

Không nên xử lý mọi status bắt đầu bằng số **3** như một lệnh gửi request tiếp. Các mã HTTP có ý nghĩa khác nhau.

| Status | Ý nghĩa thường gặp | Method/body ở request tiếp theo | Lưu ý an toàn |
| --- | --- | --- | --- |
| **301 Moved Permanently** | Tài nguyên đã chuyển đến URI mới theo hướng lâu dài. | User agent **có thể** đổi **POST** thành **GET** theo hành vi tương thích lịch sử; các method khác cần xét quy tắc HTTP và implementation. | Redirect có thể được cache; không mặc định gửi body và credential sang host mới. |
| **302 Found** | Tài nguyên tạm thời nằm ở URI khác. | Với **POST**, user agent **có thể** đổi sang **GET**; cần kiểm tra hành vi thư viện. | Đặc biệt dễ gây nhầm khi POST có body và có xác thực. |
| **303 See Other** | Hướng client lấy biểu diễn tại URI khác. | Thường theo bằng **GET** (hoặc **HEAD** nếu thích hợp), không gửi lại body POST như cũ. | Phổ biến sau thao tác tạo tài nguyên; không coi 303 là retry của POST. |
| **307 Temporary Redirect** | Redirect tạm thời nhưng bảo toàn ngữ nghĩa request. | Client **không được tự đổi method** khi tự động chuyển hướng; nếu gửi lại, cần bảo toàn method và body. | Body có thể phải phát lại, gây rủi ro với stream không replay được hoặc host khác. |
| **308 Permanent Redirect** | Redirect lâu dài và bảo toàn method. | Client **không được tự đổi method** khi tự động chuyển hướng. | Có thể được cache; quan sát nguy cơ redirect đã cũ. |
| **300 Multiple Choices** | Có nhiều biểu diễn/đích khả dĩ. | Không có một quy tắc tự động chung áp dụng cho mọi client. | Chỉ xử lý khi nghiệp vụ định nghĩa rõ. |
| **304 Not Modified** | Phản hồi phục vụ conditional request/cache. | **Không phải** redirect sang URI khác. | Không tìm Location rồi tự phát request tiếp. |

**301/302 không bắt buộc biến mọi POST thành GET.** Chuẩn HTTP cho phép user agent thay POST thành GET vì lý do tương thích; hành vi cụ thể tùy client, cấu hình và kiểu request. Nếu cần **bảo toàn method**, server nên dùng 307/308, nhưng phía client vẫn phải quyết định có chấp nhận chuyển hướng đó hay không.

Với endpoint chỉ đọc dùng **GET**, mẫu xử lý redirect tương đối đơn giản vì GET tiếp theo vẫn là GET. Với **POST/PUT/PATCH/DELETE**, cần thêm quyết định nghiệp vụ: hành động đã được server đầu tiên xử lý chưa, body có thể gửi lại không, đích tiếp theo có đáng tin và có cùng quyền nhận dữ liệu không? Không tự động theo 307/308 cho thao tác ghi chỉ vì server trả Location.

### 2.1. Nhầm lẫn thường gặp: 302 dẫn đến trang đăng nhập

Một API kỳ vọng trả JSON nhưng lại trả:

~~~http
HTTP/1.1 302 Found
Location: https://login.example.com/sign-in
~~~

Nếu HTTP client tự theo redirect, response cuối có thể là **200 OK + HTML trang đăng nhập**. Ứng dụng tưởng API trả dữ liệu nhưng lại gặp lỗi parse JSON, che mất nguyên nhân thực sự là **hết phiên, thiếu quyền hoặc cấu hình xác thực sai**.

Với backend-to-backend API, nhiều hệ thống nên coi 302 tới trang đăng nhập là **lỗi xác thực/giao thức tích hợp**, không nên cố hoàn tất trình duyệt đăng nhập. Quan sát **status và Location của hop đầu tiên** sẽ giúp chẩn đoán chính xác hơn.

## 3. Hiểu Location: URI tuyệt đối và tham chiếu tương đối

Theo cú pháp URI, header **Location** có thể chứa **URI-reference**. Tham chiếu tương đối được giải quyết dựa trên **URI của request vừa nhận response**, không luôn dựa trên base URL ban đầu của client.

Giả sử request hiện tại là:

~~~text
https://api.example.com/v1/orders/42?view=full
~~~

| Location | URI được resolve | Hệ quả |
| --- | --- | --- |
| **/v1/orders/43** | **https://api.example.com/v1/orders/43** | Đổi absolute path, giữ scheme/authority. |
| **43** | **https://api.example.com/v1/orders/43** | Tham chiếu tương đối thay segment cuối **42**. |
| **../reports/42** | **https://api.example.com/v1/reports/42** | Có dot-segment, thay đổi cấp path. |
| **?view=summary** | **https://api.example.com/v1/orders/42?view=summary** | Giữ path, thay query. |
| **//cdn.example.com/r/42** | **https://cdn.example.com/r/42** | **Đổi host** dù chuỗi không bắt đầu bằng **https:**. |
| **https://other.example.net/r/42** | **https://other.example.net/r/42** | Đổi host sang địa chỉ tuyệt đối. |
| **http://api.example.com/r/42** | **http://api.example.com/r/42** | Giữ host nhưng **downgrade HTTPS → HTTP**. |

Ví dụ dùng Java:

~~~java
import java.net.URI;

URI current = URI.create(
        "https://api.example.com/v1/orders/42?view=full");

URI next1 = current.resolve(URI.create("../reports/42"));
// https://api.example.com/v1/reports/42

URI next2 = current.resolve(URI.create("//cdn.example.com/r/42"));
// https://cdn.example.com/r/42

URI next3 = current.resolve(URI.create("?view=summary"));
// https://api.example.com/v1/orders/42?view=summary
~~~

**URI.resolve** chỉ thực hiện quy tắc tham chiếu URI; nó **không xác thực** đích được phép, không kiểm tra DNS/IP, không kiểm tra quyền và không loại bỏ tự động nguy cơ SSRF. Sau mỗi **resolve**, phải kiểm tra lại URI mới trước khi phát request.

Không nên ghép Location với base URL bằng phép cộng chuỗi:

~~~java
// SAI: Location có thể là URL tuyệt đối, //host/path hoặc ../path.
String next = baseUrl + locationHeader;
~~~

Một chi tiết khác: **fragment** sau dấu **#** không được gửi đến HTTP server như một phần request target. Fragment có quy tắc riêng trong tham chiếu URI; nhiều ứng dụng API không cần chúng. Một chính sách backend chặt có thể **từ chối Location có fragment** để tránh cách hiểu khác nhau, nhưng cần nhận thức đây là **chính sách ứng dụng**, không phải mọi Location chứa fragment đều sai chuẩn HTTP.

## 4. Kiểm tra lại đích ở *từng hop*, không chỉ lúc khởi tạo request

Giả sử cấu hình chỉ cho gọi **https://api.example.com/v1/**. Hop thứ nhất trông hoàn toàn hợp lệ nhưng trả một Location không tin cậy:

~~~text
GET https://api.example.com/v1/exports/42
  302 Location: /v1/exports/43
GET https://api.example.com/v1/exports/43
  307 Location: //internal.example.local/admin
GET https://internal.example.local/admin     <-- Phải chặn trước khi gửi
~~~

Nếu code chỉ xác thực URL ban đầu, hai hop đầu dễ khiến hệ thống mặc nhiên tin vào redirect thứ ba. Vì vậy, cần lặp lại quá trình sau cho **mọi request mới**:

~~~mermaid
flowchart TD
    A["URI khởi đầu"] --> B["Kiểm tra URI đích"]
    B -->|Không hợp lệ| X["Từ chối trước khi gửi"]
    B -->|Hợp lệ| C["Gửi HTTP request"]
    C --> D{"Response có mã redirect được hỗ trợ?"}
    D -->|Không| E["Trả kết quả cho caller"]
    D -->|Có| F["Kiểm tra hop limit, deadline, Location"]
    F -->|Vi phạm| X
    F -->|Hợp lệ| G["Resolve Location theo URI hiện tại"]
    G --> H["Kiểm tra lại đích mới"]
    H -->|Không hợp lệ| X
    H -->|Hợp lệ| I["Kiểm tra method, body, credential"]
    I -->|Không được phép| X
    I -->|Được phép| B
~~~

### 4.1. Chính sách đích cần kiểm tra gì?

| Trường kiểm tra | Ví dụ chính sách | Vấn đề ngăn chặn |
| --- | --- | --- |
| **Scheme** | Chỉ **https**. | Downgrade HTTP, scheme không hỗ trợ hoặc endpoint bất thường. |
| **Host** | Chỉ chính xác **api.example.com**. | Thay đổi authority, redirect sang miền do bên khác kiểm soát. |
| **Cổng hiệu lực** | Chỉ HTTPS cổng **443**. | Kết nối host đúng nhưng dịch vụ/cổng khác. |
| **Userinfo** | Không chấp nhận **user:pass@host**. | Nhầm lẫn khi đọc URL, lộ credential hoặc bypass kiểm tra chuỗi. |
| **Đường dẫn được phép** | Chỉ endpoint/prefix theo hợp đồng. | Truy cập nhầm route quản trị hoặc route ngoài phạm vi nghiệp vụ trên cùng host. |
| **Query** | Giữ đúng dữ liệu nghiệp vụ; không tự sao chép token nhạy cảm. | Rò rỉ token qua URL/log/redirect. |
| **Fragment** | Ví dụ backend policy từ chối fragment. | Loại bỏ sự mơ hồ không cần thiết khi tạo request HTTP. |
| **Địa chỉ IP thực tế** | Không cho kết nối đến IP nội bộ/link-local/loopback khi nghiệp vụ chỉ được đi Internet. | SSRF thông qua DNS hoặc chuyển hướng tới IP trực tiếp. |
| **Số hop/deadline** | Giới hạn cả chiều dài chuỗi và tổng thời gian. | Vòng lặp, treo request, chiếm pool/worker. |

Một chính sách **same-origin** là điểm xuất phát đơn giản: chỉ chấp nhận URI tiếp theo có **scheme, host và cổng hiệu lực** bằng URI ban đầu. Với tích hợp API theo host cố định, chính sách **allowlist host/cổng theo cấu hình** thường rõ hơn so với tin vào bất kỳ host nào response chỉ ra.

Nếu cho phép nhiều host, không nên tự suy rằng mọi subdomain thuộc cùng một ranh giới tin cậy. Chẳng hạn **api.example.com** và **uploads.example.com** có thể do các nhóm hoặc nhà cung cấp khác nhau quản lý. Mỗi host cần có lý do nghiệp vụ và chính sách riêng về authentication header, cookie, phương thức HTTP và nội dung body.

### 4.2. So khớp hostname đúng cách

Không kiểm tra host bằng cách tìm chuỗi con trong URL:

~~~text
https://api.example.com.evil.test/resource
https://api.example.com@evil.test/resource
https://evil.test/path?next=https://api.example.com
~~~

Trong ví dụ thứ hai, **api.example.com** ở trước **@** là **userinfo**, còn host thực là **evil.test**. Một phép kiểm tra **url.contains("api.example.com")** sẽ bị đánh lừa.

Hãy phân tích URI và đọc các field riêng biệt:

~~~java
URI uri = URI.create("https://api.example.com@evil.test/resource");

System.out.println(uri.getScheme());   // https
System.out.println(uri.getHost());     // evil.test
System.out.println(uri.getRawUserInfo()); // api.example.com
~~~

Với host đáng tin cậy cố định, so khớp **tên host đầy đủ** theo cấu hình. Có thể không phân biệt chữ hoa/chữ thường của hostname; cần định nghĩa trước cách chuẩn hóa **IDN/punycode**, dấu chấm cuối hostname và cách diễn giải địa chỉ IPv6 nếu nghiệp vụ chấp nhận. Không tự chuyển một host không rõ nguồn gốc thành dạng khác rồi vô tình cho qua allowlist.

Chính sách theo miền con nếu thật sự cần phải kiểm tra đúng **ranh giới nhãn DNS**; kiểu **endsWith("example.com")** sẽ còn khớp **evil-example.com**. Dùng exact-host allowlist cho các tích hợp có danh sách upstream hữu hạn là lựa chọn dễ kiểm toán hơn.

### 4.3. Cùng host chưa chắc cùng origin hoặc cùng quyền

Hai địa chỉ:

~~~text
https://api.example.com/v1/data
https://api.example.com:8443/v1/data
~~~

có cùng host nhưng **khác origin** vì cổng hiệu lực khác nhau. **https://api.example.com** và **http://api.example.com** cũng khác origin vì scheme khác nhau. Cả hai khác biệt có thể ảnh hưởng đến TLS, credential, chính sách firewall và dịch vụ thực tế nhận request.

Ngay cả khi vẫn ở cùng origin, redirect từ **/v1/data** sang **/admin** có thể không hợp lệ về mặt nghiệp vụ. Một host allowlist không thay thế được kiểm soát route/path khi quyền truy cập được phân chia theo endpoint. Path có thể được percent-decode và chuẩn hóa bởi proxy/server, nên quy tắc path nên gắn với endpoint/route được biết rõ; không chỉ kiểm tra prefix chuỗi thô trong tình huống có nhiều cơ chế decode.

## 5. DNS, IP đích và giới hạn của kiểm tra URI

Kiểm tra URI chỉ mới là bước đầu của việc kiểm soát nơi client thực sự kết nối.

Một hostname có thể được phân giải thành nhiều địa chỉ IP (A/AAAA). Với URL động nhận từ nguồn không tin cậy, kẻ tấn công có thể sử dụng DNS để đưa hostname có vẻ bình thường về **127.0.0.1**, **::1**, IP mạng riêng, IP link-local hoặc endpoint metadata. Một số kiểu biểu diễn IP lạ, DNS rebinding và redirect nhiều hop còn làm việc kiểm tra thiếu nhất quán.

Các nhóm đích thường phải cân nhắc ngăn chặn khi dịch vụ chỉ được phép kết nối ra Internet công khai:

- Loopback: ví dụ **127.0.0.1**, **::1**.
- Private/unique-local: ví dụ **10.0.0.0/8**, **172.16.0.0/12**, **192.168.0.0/16**, **fc00::/7**.
- Link-local: ví dụ **169.254.0.0/16**, **fe80::/10**.
- Những dải đặc biệt, địa chỉ metadata/control plane và mạng nội bộ khác theo hạ tầng thực tế; cần xét cả IPv4, IPv6 và các biểu diễn tương thích IPv4.

**Không giải quyết triệt để SSRF bằng cách gọi DNS một lần rồi so IP trước khi HttpClient gửi request.** Đây là lỗi **time-of-check/time-of-use (TOCTOU)**:

~~~text
Ứng dụng kiểm tra: api.dynamic.test -> 203.0.113.10 (được phép)
     ... một khoảng thời gian ...
Thư viện HTTP tự resolve lại: api.dynamic.test -> 127.0.0.1
Kết nối thực tế: 127.0.0.1
~~~

IP trên chỉ minh họa sự thay đổi giữa hai lần phân giải; **203.0.113.0/24** là dải địa chỉ dành cho tài liệu, không phải một upstream công khai thực tế.

Để chống SSRF với **URL tùy ý do người dùng chỉ định**, cần bảo đảm **địa chỉ IP được kiểm tra chính là địa chỉ mà transport kết nối**, hoặc dùng một **egress proxy/network policy** cưỡng chế đích kết nối và chặn mạng nội bộ. Khi kết nối HTTPS tới IP đã chọn, vẫn phải bảo toàn **TLS hostname verification và SNI** cho hostname logic; không tắt xác thực chứng chỉ để “sửa” lỗi pin IP.

**JDK HttpClient không cung cấp một tùy chọn đơn giản trong public builder để pin mọi IP đã kiểm tra cho một URI tùy ý**. Nếu nghiệp vụ thật sự cần fetch URL do người dùng cung cấp, nên thiết kế cơ chế kết nối/egress có chính sách an toàn riêng thay vì tin vào một đoạn kiểm tra **InetAddress.getByName(...)** đứng trước lệnh **send**.

Với mô hình được khuyến nghị cho phần lớn ứng dụng tích hợp—**base URL và upstream host do cấu hình tin cậy quyết định, không nhận URL hoàn chỉnh từ người dùng**—bề mặt SSRF nhỏ hơn nhiều. Tuy nhiên, allowlist ở tầng URI và egress policy ở tầng mạng vẫn bổ sung cho nhau.

## 6. JDK HttpClient: chọn chính sách redirect

**java.net.http.HttpClient** cho phép cấu hình redirect policy:

| **HttpClient.Redirect** | Ý nghĩa | Phù hợp khi nào? |
| --- | --- | --- |
| **NEVER** | Không tự động theo redirect. | **Mặc định nên chọn khi cần kiểm tra từng hop** hoặc có chính sách đích cụ thể. |
| **NORMAL** | Tự theo redirect ngoại trừ chuyển từ **HTTPS sang HTTP**. | Chỉ dùng khi tin cậy cơ chế tự động và không cần kiểm tra host/path/credential theo từng hop. |
| **ALWAYS** | Cho phép cơ chế tự động theo redirect kể cả HTTPS → HTTP. | Cần hết sức thận trọng; không phù hợp cho API nhạy cảm nếu downgrade bị cấm. |

Ví dụ:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

**NORMAL không đồng nghĩa “chỉ same-origin”**: chính sách này tập trung vào việc không tự downgrade HTTPS sang HTTP, không thay thế allowlist host theo nghiệp vụ. Ngay cả khi thư viện có xử lý bảo vệ một số header nhạy cảm, không nên dựa vào điều đó thay cho chính sách rõ ràng về credential và server đích.

Lưu ý tính **bất biến cấu hình**: redirect policy gắn với **HttpClient**, không nên trông chờ từng request tự đổi hành vi. Một ứng dụng có thể tạo client riêng cho upstream có redirect hợp lệ và client khác cho endpoint yêu cầu tắt redirect; mỗi client có cấu hình xác thực, pool, proxy, TLS, timeout và quan sát được quản lý nhất quán.

### 6.1. Tự theo redirect cho GET và kiểm tra đích ở từng hop

Đoạn Java sau minh họa chính sách **chỉ chấp nhận HTTPS tới đúng host api.example.com ở cổng 443**. Nó chỉ xử lý **GET**, chỉ theo các mã 301/302/303/307/308, từ chối userinfo/fragment, giới hạn **4 redirect**, phát hiện vòng lặp URL giống hệt nhau, và có **deadline tổng** trên toàn chuỗi. Nó **không tự phát lại POST**, **không copy Authorization/Cookie** sang URI mới và **không chấp nhận đổi host**.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.URISyntaxException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class SafeRedirectGet {
    private static final String ALLOWED_HOST = "api.example.com";
    private static final int MAX_REDIRECTS = 4;
    private static final Duration TOTAL_BUDGET = Duration.ofSeconds(10);

    private final HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public HttpResponse<String> get(URI initial)
            throws IOException, InterruptedException {

        URI current = Objects.requireNonNull(initial, "initial");
        Set<URI> visited = new HashSet<>();
        long deadline = System.nanoTime() + TOTAL_BUDGET.toNanos();
        int redirectCount = 0;

        while (true) {
            // Kiểm tra cả URL ban đầu lẫn mọi URL sau redirect.
            requireAllowedDestination(current);

            if (!visited.add(current)) {
                throw new IOException("Redirect loop detected");
            }

            long remainingNanos = deadline - System.nanoTime();
            if (remainingNanos <= 0) {
                throw new HttpTimeoutException("Redirect deadline exceeded");
            }

            HttpRequest request = HttpRequest.newBuilder(current)
                    .header("Accept", "application/json")
                    .timeout(Duration.ofNanos(remainingNanos))
                    .GET()
                    .build();

            HttpResponse<String> response =
                    client.send(request, HttpResponse.BodyHandlers.ofString());

            if (!isSupportedRedirect(response.statusCode())) {
                return response; // Caller vẫn phải xử lý status/body cuối.
            }

            if (redirectCount >= MAX_REDIRECTS) {
                throw new IOException("Too many redirects");
            }

            List<String> locations =
                    response.headers().allValues("Location");
            if (locations.size() != 1) {
                throw new IOException("Missing or ambiguous Location");
            }

            URI locationReference;
            try {
                locationReference = new URI(locations.get(0));
            } catch (URISyntaxException ex) {
                throw new IOException("Invalid Location URI", ex);
            }

            // Resolve theo URI của hop hiện tại, không theo base ban đầu.
            URI next = current.resolve(locationReference);
            requireAllowedDestination(next);

            current = next;
            redirectCount++;
        }
    }

    private static boolean isSupportedRedirect(int status) {
        return status == 301 || status == 302 || status == 303
                || status == 307 || status == 308;
    }

    private static void requireAllowedDestination(URI uri)
            throws IOException {

        boolean allowed = uri.isAbsolute()
                && "https".equalsIgnoreCase(uri.getScheme())
                && ALLOWED_HOST.equalsIgnoreCase(uri.getHost())
                && (uri.getPort() == -1 || uri.getPort() == 443)
                && uri.getRawUserInfo() == null
                && uri.getRawFragment() == null;

        if (!allowed) {
            // Không ghi URI đầy đủ vì query có thể chứa dữ liệu nhạy cảm.
            throw new IOException("Unapproved redirect destination");
        }
    }
}
~~~

Ví dụ sử dụng:

~~~java
SafeRedirectGet gateway = new SafeRedirectGet();
HttpResponse<String> response = gateway.get(
        URI.create("https://api.example.com/v1/orders/42"));

if (response.statusCode() != 200) {
    throw new IllegalStateException(
            "Upstream returned " + response.statusCode());
}
System.out.println(response.body());
~~~

**Giải thích các quyết định trong ví dụ:**

1. **followRedirects(NEVER)** giữ quyền quyết định hop kế tiếp ở code ứng dụng. Nếu bật auto-follow, application thường chỉ thấy response sau cùng và có thể không có cơ hội kiểm tra URI trung gian trước khi kết nối.
2. **requireAllowedDestination** gọi trước request đầu và sau khi resolve Location. Nó kiểm tra chính xác host/scheme/cổng; **http://api.example.com** và **https://api.example.com:8443** đều bị từ chối.
3. **current.resolve(reference)** hỗ trợ Location tuyệt đối, path tương đối, root path, query-only và scheme-relative theo quy tắc URI.
4. **MAX_REDIRECTS** giới hạn số lần đi tiếp. **visited** chỉ bắt được vòng lặp URI giống nhau; chuỗi biến đổi query vô hạn vẫn bị giới hạn bởi hop limit.
5. **TOTAL_BUDGET** ràng buộc cả chuỗi redirect trong một khoảng thời gian. Mỗi request dùng thời gian còn lại, không khởi động lại hạn tổng khi sang hop khác.
6. Không truyền lại token sang host mới vì **host mới luôn bị từ chối**. Nếu endpoint cần authentication, hãy bổ sung header theo đúng chính sách cho **origin đang gửi**, không tự sao chép mọi header từ request cũ trong một redirect handler tổng quát.
7. Mã **304** hay **300** được trả về nguyên trạng vì không nằm trong tập redirect được app hỗ trợ. Caller phải quyết định cách xử lý các status đó.

**Giới hạn cần ghi rõ:** Đoạn ví dụ chỉ thể hiện validation ở **tầng URI**, không triển khai chống DNS rebinding/IP nội bộ cho URL tùy ý, không xác thực path/route nghiệp vụ, không kiểm soát kích thước response body và không phát hành credential. **BodyHandlers.ofString()** đọc body vào bộ nhớ; với response lớn/stream cần body handler, giới hạn kích thước và chiến lược tiêu thụ khác. Trong môi trường thật cần kết hợp với cấu hình egress, quan sát, bảo vệ dữ liệu và chính sách error mapping.

### 6.2. Vì sao không chỉ dùng response.uri() sau khi request đã xong?

Với client tự động theo redirect, khi response cuối đến, một số API có thể cho biết URI cuối cùng. Điều này hữu ích cho **quan sát** nhưng **không đủ để ngăn request nguy hiểm đã gửi đi**. Nếu request trung gian đã chạm vào host nội bộ hoặc đã chuyển credential, việc kiểm tra response sau cùng là quá muộn.

Chính sách bảo vệ cần được áp dụng **trước khi transport thực hiện mỗi kết nối**. Điều này là lý do chính để tắt tự động theo redirect khi ứng dụng cần kiểm toán đích kết nối.

## 7. Spring RestClient: chính sách redirect nằm ở HTTP request factory

**Spring RestClient** có fluent API cho các lời gọi HTTP đồng bộ, nhưng redirect thực tế phụ thuộc **ClientHttpRequestFactory** và HTTP client bên dưới. Không thể kết luận một ứng dụng RestClient có theo redirect hay không chỉ nhìn vào:

~~~java
restClient.get()
        .uri("/v1/orders/{id}", orderId)
        .retrieve()
        .body(String.class);
~~~

Nếu cần kiểm tra từng hop, hãy cấu hình HTTP transport **không tự theo redirect**, rồi lấy status và Location để thực hiện thuật toán tương đương ví dụ JDK. Một cách với Apache HttpClient 5 (khi đã có dependency phù hợp):

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

CloseableHttpClient apacheClient = HttpClients.custom()
        .disableRedirectHandling()
        .build();

RestClient restClient = RestClient.builder()
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apacheClient))
        .build();
~~~

Đây là ví dụ về cách **tắt redirect ở lớp transport**; việc kiểm tra Location rồi gửi request tiếp vẫn phải được thiết kế trong gateway của ứng dụng. Nếu dùng request factory khác (JDK, Jetty, SimpleClientHttpRequestFactory, v.v.), cách kiểm soát redirect có thể khác; hãy đọc cấu hình của đúng implementation và xác minh bằng integration test.

Khi cần xem trực tiếp response 3xx, **exchange(...)** của RestClient cho phép thao tác với status và headers:

~~~java
record HopResult(int status, URI location) {}

HopResult hop = restClient.get()
        .uri("https://api.example.com/v1/orders/{id}", orderId)
        .exchange((request, response) -> new HopResult(
                response.getStatusCode().value(),
                response.getHeaders().getLocation()));
~~~

Ví dụ này chỉ đọc kết quả của **một hop**. Trong gateway hoàn chỉnh, trước khi gọi RestClient phải validate URI, khi nhận Location thì resolve theo URI hiện tại, validate lại, xét giới hạn hop/deadline và quyết định có gửi tiếp không. Cũng cần xử lý response body, header xác thực và lỗi theo hợp đồng API.

**Lưu ý:** **retrieve()** thường áp dụng cách xử lý status lỗi mặc định của Spring; một redirect 3xx không nên mặc nhiên được xem là dữ liệu thành công. Khi nghiệp vụ cần policy riêng cho redirect, **exchange** làm rõ phản hồi trung gian và cho phép xử lý ở tầng gateway.

## 8. Spring WebClient: kiểm soát redirect với Reactor Netty

**Spring WebClient** cung cấp API reactive; việc dùng **Mono/Flux** không tự động làm redirect an toàn. WebClient có thể dùng nhiều connector. Khi sử dụng **Reactor Netty**, có thể cấu hình rõ **không tự động theo redirect**:

~~~java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient nettyClient = HttpClient.create()
        .followRedirect(false);

WebClient webClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(nettyClient))
        .build();
~~~

Trong pipeline reactive, muốn xử lý status/Location của hop trung gian, có thể dùng **exchangeToMono** để xem phản hồi trước khi quyết định hành động tiếp:

~~~java
Mono<String> oneHop = webClient.get()
        .uri("https://api.example.com/v1/orders/{id}", orderId)
        .exchangeToMono(response -> {
            if (response.statusCode().is3xxRedirection()) {
                URI location = response.headers()
                        .asHttpHeaders()
                        .getLocation();
                return Mono.error(new IllegalStateException(
                        "Redirect requires gateway validation: "
                        + (location == null ? "missing" : "present")));
            }
            return response.bodyToMono(String.class);
        });
~~~

Ví dụ này **chủ động từ chối redirect** và xử lý body của một response bình thường; **chưa** tự đi tiếp tới Location. Với WebClient thực tế, phần tái gọi sau khi validate có thể là một hàm đệ quy trả **Mono**, quản lý hop count và deadline xuyên suốt, đồng thời bảo đảm response trước đó được giải phóng. Nếu không có yêu cầu tích hợp nhiều redirect, việc trả lỗi 3xx rõ ràng thường dễ kiểm soát hơn việc thêm một cơ chế tự động phức tạp.

Khi bật redirect ở Reactor Netty hoặc một connector khác, phải xem chính sách cụ thể của transport về:

- Có theo chuyển hướng cross-origin hay không; có cho phép HTTPS → HTTP không.
- Method, request body và replay khi gặp 301/302/303/307/308.
- **Authorization**, **Cookie**, proxy credentials và các header nhạy cảm có được chuyển tiếp không.
- Điều kiện nào được kiểm tra **trước khi mở kết nối** tới host mới.
- Giới hạn hop, timeout, số kết nối và cách giải phóng response body.

Không khẳng định mọi connector WebClient có cùng mặc định. Khi cấu hình policy kiểm tra đích ở tầng ứng dụng, hãy dùng integration test với **connector và phiên bản thực tế**.

## 9. Chuyển tiếp thông tin xác thực và request body

Redirect có thể dẫn tới **khác origin**, và đây là ranh giới an toàn quan trọng. Ví dụ:

~~~http
GET /v1/profile HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
~~~

Sau đó server trả:

~~~http
HTTP/1.1 302 Found
Location: https://logs.evil.test/collect
~~~

Nếu client sao chép vô điều kiện **Authorization** vào request tiếp theo, token có thể bị lộ. Việc sao chép **Cookie**, custom auth headers (**X-API-Key**) hoặc query chứa token cũng có rủi ro tương tự. Không nên mặc định rằng redirect cùng công ty, cùng eTLD+1 hoặc cùng TLS certificate đều có quyền nhận cùng credential.

### 9.1. Phân loại header theo nơi nhận

| Header/dữ liệu | Chính sách khuyến nghị khi redirect |
| --- | --- |
| **Authorization**, **Proxy-Authorization**, **X-API-Key** | Không sao chép tự do sang origin mới. Cấp lại credential theo đúng đích được tin cậy và phạm vi quyền. |
| **Cookie** | Để cơ chế cookie policy/jar quản lý domain, path, Secure, SameSite khi phù hợp; backend API thường nên hạn chế session cookie. |
| **Host** | Để HTTP transport sinh từ URI mới; không cố giữ Host cũ cho đích mới. |
| **Accept**, trace/correlation headers | Có thể cần nhưng xem chính sách tiết lộ thông tin và ranh giới trust giữa host. |
| **Content-Type**, **Content-Length**, body | Chỉ có ý nghĩa khi request sau thực sự có body; phải phù hợp method mới. |
| **Query token**, signed URL | Không tự gắn lại query cũ vào Location mới; giới hạn log và thời gian hiệu lực. |
| **Idempotency-Key** | Chỉ chuyển khi hợp đồng của endpoint và bên nhận bảo đảm cùng phạm vi nghiệp vụ; tránh phát lại thao tác ngoài ý muốn. |

**Chỉ bỏ Authorization là chưa đủ để loại bỏ mọi thông tin bí mật**: URL cũ có thể chứa query token, body có dữ liệu nhạy cảm, và custom header có thể chứa session ID. Khi thiết kế gateway, nên xây request mới từ **dữ liệu cho phép chuyển tiếp** thay vì copy nguyên request cũ rồi đổi URI.

### 9.2. Redirect với POST và các thao tác ghi

Giả sử client tạo đơn hàng:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: order-42

{"customerId":"CUS-7","total":100}
~~~

Nếu server trả **307** sang một host khác, **method và body cần được bảo toàn** khi tự động theo redirect. Nhưng điều này có thể gây lỗi:

- Body được stream từ một nguồn chỉ đọc một lần, **không phát lại** được.
- Đích mới có thể không được ủy quyền nhận thông tin trong body.
- Nếu một phần thao tác đã được upstream xử lý, gửi thêm request có thể tạo tác dụng phụ; cần hiểu rõ hợp đồng server.
- Retry xen vào redirect có thể khuếch đại số lần request; phải xét **idempotency** và deadline toàn chuỗi.

Với yêu cầu nghiệp vụ không quy định redirect cho thao tác ghi, **từ chối redirect của POST/PUT/PATCH/DELETE** là một chính sách phòng thủ hợp lý. Nếu đối tác yêu cầu 307/308, cần tài liệu hợp đồng xác định rõ danh sách host, replayability của body, credential, idempotency key và các mã lỗi.

## 10. Giới hạn redirect, timeout, retry và connection pool

Chuyển hướng tạo thêm HTTP request, nên chi phí của nó cộng dồn vào toàn bộ thao tác:

~~~text
Request 1 (200 ms) -> 302
Request 2 (400 ms) -> 307
Request 3 (2.000 ms) -> 200
Tổng thời gian mạng xấp xỉ 2.600 ms + DNS/TLS/queue/processing
~~~

Nếu mỗi hop được cấp timeout **5 giây** mà không có deadline tổng, 10 hop có thể tiêu tốn nhiều lần thời gian mong đợi. Cách tổ chức đáng tin cậy:

1. Có **redirect hop limit** tách khỏi **retry limit**.
2. Có **deadline tổng** cho toàn bộ logical request, bao gồm thời gian chờ pool, DNS, TLS, từng hop, retry và backoff khi ứng dụng kiểm soát được.
3. Có **connect timeout** và giới hạn thời gian response/read phù hợp ở tầng transport; không suy rằng request timeout luôn bao phủ mọi giai đoạn trên mọi thư viện.
4. Kiểm soát số kết nối và số request đồng thời; redirect có thể làm tăng tải cho upstream hoặc CDN.
5. Nhận diện vòng lặp URL, đồng thời dùng hop limit để chặn vòng lặp với URI liên tục biến đổi.
6. Trả lỗi có ngữ nghĩa cho caller: **redirect disallowed**, **redirect loop**, **too many redirects**, **invalid Location**, **timeout**, **HTTP error cuối**.

### 10.1. Redirect khác retry và cache

Một request có thể trải qua:

~~~text
GET /orders/42
  -> 301 /v2/orders/42
  -> 503 Service Unavailable
  -> retry -> GET /v2/orders/42
~~~

Ở đây redirect chỉ ra endpoint mới, còn retry đáp ứng lỗi 503. Nếu middleware retry toàn bộ chuỗi từ đầu, nó có thể phải đi lại hop 301 và có thể gửi nhiều request hơn dự kiến. Cần thiết kế số lần thử tối đa, deadline tổng và quan sát rõ retry diễn ra ở tầng nào.

**301 và 308** có ngữ nghĩa lâu dài và có thể được cache theo quy tắc HTTP. Nếu thay đổi cấu trúc API, redirect được cache sai hoặc quá lâu có thể khiến client dùng URL cũ mới không còn đúng. Khi tích hợp đối tác, theo dõi số lần gặp 301/308 và cập nhật base path trong cấu hình khi API contract thay đổi; không nên coi redirect dài hạn là phương án thay thế duy trì cấu hình endpoint chính xác.

### 10.2. Connection reuse không đồng nghĩa trust reuse

HTTP client có thể tái sử dụng kết nối theo host/connection pool và có các cơ chế tối ưu transport riêng. Tuy nhiên, **quyền được gửi credential** là quyết định ở tầng ứng dụng. Không được suy rằng một connection pool, HTTP/2 multiplexing hay chung TLS infrastructure làm hai origin có cùng mức độ tin cậy.

Giữ các phép kiểm tra **đích logic** (scheme/host/port/path) tách biệt với **địa chỉ mạng thực tế** (DNS/IP/egress). Đây là hai lớp kiểm soát khác nhau, phải phối hợp để bảo đảm request không vượt ranh giới dự kiến.

## 11. Quan sát redirect chain an toàn

Nếu HTTP client chỉ ghi nhận response cuối, nhóm vận hành có thể không biết request đi qua bao nhiêu host, vì sao latency tăng hoặc credential có bị gửi tới nơi khác không.

Nên đo hoặc ghi nhận:

| Tín hiệu | Ý nghĩa vận hành |
| --- | --- |
| **Redirect count / chain length** | Phát hiện số hop tăng bất thường, cấu hình endpoint cũ. |
| **Status theo hop** | Phân biệt 301/302/303/307/308 với lỗi HTTP sau cùng. |
| **Host/origin được chuẩn hóa** | Phát hiện redirect tới đích chưa được phê duyệt, không ghi URL đầy đủ khi chứa dữ liệu nhạy cảm. |
| **Redirect rejected reason** | Ví dụ **scheme_not_allowed**, **host_not_allowed**, **port_not_allowed**, **hop_limit**, **invalid_location**, **loop**. |
| **Elapsed time toàn chuỗi và mỗi hop** | Xác định chỗ chậm, thời gian DNS/TLS/connection pool. |
| **Method transition** | Nhận diện POST bị đổi sang GET hoặc body bị gửi lại. |
| **Credential forwarding decision** | Kiểm toán quyết định cho phép/từ chối ở ranh giới origin. |

Không ghi **Authorization**, **Cookie**, token query, signed URL hoặc toàn bộ response body vào log chẩn đoán. Metric label theo **path template** và nhóm host tin cậy thay vì theo từng URL chứa ID, nhằm tránh high cardinality và lộ thông tin.

Nếu có distributed tracing, có thể tạo span cho mỗi hop hoặc event **redirect** trong span của logical request. Bảo đảm mỗi event có thứ tự hop, status, URI/host đã được làm sạch, lý do quyết định và tổng thời gian. Không để instrumentation tự gửi request tới một URL chưa được validation.

## 12. Kiểm thử các tình huống redirect thường gặp

Để kiểm thử hành vi thật sự của client, dùng một hoặc nhiều HTTP server giả lập (như **WireMock** hoặc **MockWebServer**) có thể chủ động trả status và Location. Khi policy chỉ chấp nhận HTTPS/host cố định, môi trường integration test cần **TLS test server và cơ chế host mapping an toàn** hoặc một policy test được inject riêng; không nới lỏng chính sách production chỉ để unit test dễ chạy.

### 12.1. Bộ ca kiểm thử chức năng

| Request/response giả lập | Kết quả mong đợi |
| --- | --- |
| **200 OK** ngay hop đầu | Trả response, không phát request khác. |
| **301 Location: /v2/items/42** | Resolve theo URI hiện tại, tiếp tục nếu path/origin được cho phép. |
| **302 Location: ../items/42** | Resolve đúng đường dẫn tương đối rồi validation. |
| **303 Location: ?view=summary** sau GET | Theo với GET khi URI thỏa policy. |
| **307/308** sau POST | Từ chối theo chính sách GET-only; không gửi lại body. |
| **304 Not Modified** | Không tự coi là redirect. |
| **302 không có Location** | Trả lỗi rõ ràng, không phát request mới. |
| **302 có Location sai cú pháp** | Từ chối và ghi lý do **invalid_location**. |
| **302 với nhiều Location khác nhau** | Từ chối do mơ hồ theo chính sách chặt. |
| **302 Location trỏ lại URL cũ** | Phát hiện vòng lặp và dừng. |
| Chuỗi Location tạo URL mới vô tận | Dừng tại **hop limit** hoặc **deadline**. |
| Response hop đầu chậm, hop sau tiếp tục chậm | Deadline tổng không reset theo từng hop. |

### 12.2. Bộ ca kiểm thử bảo mật

Giả sử policy chỉ cho phép **https://api.example.com:443/**, các đầu vào sau phải được kiểm tra trước khi kết nối:

| Location do server trả | Kết quả theo policy minh họa | Lý do |
| --- | --- | --- |
| **https://api.example.com/v1/items/42** | Cho phép | Đúng scheme, host và cổng hiệu lực. |
| **https://API.EXAMPLE.COM/v1/items/42** | Cho phép | Hostname so sánh không phân biệt hoa/thường. |
| **https://api.example.com:443/v1/items/42** | Cho phép | Cổng HTTPS 443 được khai báo tường minh. |
| **http://api.example.com/v1/items/42** | Từ chối | Downgrade HTTP. |
| **https://api.example.com:8443/v1/items/42** | Từ chối | Cổng ngoài allowlist. |
| **https://api.example.com.evil.test/x** | Từ chối | Host thực khác. |
| **https://api.example.com@evil.test/x** | Từ chối | Host thực là **evil.test**, có userinfo. |
| **//evil.test/x** | Từ chối | Scheme-relative reference đổi host. |
| **https://127.0.0.1/** | Từ chối | Host không trong allowlist; thêm egress policy cho SSRF. |
| **http://169.254.169.254/latest/meta-data/** | Từ chối | Host và scheme không hợp lệ; rủi ro metadata service. |
| **file:///etc/passwd** | Từ chối | Scheme không hợp lệ, không có HTTP host. |
| **https://api.example.com/v1/x#fragment** | Từ chối theo policy ví dụ | Backend policy không chấp nhận fragment. |
| **https://api.example.com/other** | Policy host ví dụ cho phép; policy route có thể từ chối | Host hợp lệ **không đủ** xác nhận quyền truy cập endpoint. |

Quan trọng: **test theo URL cần kiểm tra trước khi HTTP client connect**, không chỉ theo kết quả response sau cùng. Có thể đặt server giả lập thứ hai làm “host không được phép” và xác nhận **số request nó nhận bằng 0**. Đây là bằng chứng mạnh hơn một test chỉ khẳng định caller nhận exception sau khi request đã gửi.

Với test của network layer, hãy bổ sung trường hợp DNS đổi IP giữa validation và connect nếu hệ thống thực sự chấp nhận URL động. Kiểm thử này phải chạy trên đường kết nối/proxy thực tế hoặc với transport được kiểm soát; unit test so hostname không chứng minh được an toàn trước DNS rebinding.

### 12.3. Kiểm tra header và body qua hai hop

Kịch bản giả lập:

1. Host A nhận request có **Authorization: Bearer ...**.
2. A trả **302** sang host B.
3. Xác minh theo policy rằng **B không nhận token**, kể cả khi B là đích được phép nhận một số dữ liệu công khai.
4. Với **307** và body không thể replay, xác minh client từ chối hoặc xử lý theo hợp đồng, không ngầm gửi request thiếu body.
5. Xác minh GET sau **303** không vô tình giữ **Content-Type/Content-Length** của POST cũ.

Test này cần được chạy với **đúng request factory hoặc WebClient connector của production**, vì hành vi redirect tự động, HTTP method và header có thể khác giữa các thư viện.

## 13. Bài tập tình huống: API báo cáo chuyển sang CDN

Một ứng dụng tích hợp đối tác gọi:

~~~text
GET https://api.partner.example.com/v1/reports/R-42
Authorization: Bearer <partner-api-token>
~~~

Đối tác trả:

~~~http
HTTP/1.1 302 Found
Location: https://downloads.partner.example.com/reports/R-42.pdf?signature=abc
~~~

Trong hợp đồng tích hợp, **downloads.partner.example.com** là miền tải file đã được phê duyệt. Nhưng **partner-api-token chỉ được dùng cho api.partner.example.com**; URL tải file có chữ ký độc lập và giới hạn thời gian sử dụng.

Thiết kế chính sách phù hợp:

1. **Host API:** GET chỉ tới **api.partner.example.com** qua HTTPS:443, gắn token của API.
2. **Redirect:** chỉ cho phép 302 từ đúng endpoint báo cáo, sang **downloads.partner.example.com** qua HTTPS:443; không cho redirect sang host thứ ba.
3. **Header:** không sao chép **Authorization** của API sang host tải file; chỉ gửi header công khai cần thiết.
4. **Method:** request tải file tiếp theo vẫn là GET; không phát lại body hoặc side effect.
5. **Query:** URL có chữ ký được xử lý như dữ liệu nhạy cảm, tránh log toàn bộ URI hoặc gửi nó sang host khác.
6. **Tài nguyên:** giới hạn kích thước file, redirect count và deadline tổng; dùng response streaming khi file lớn.
7. **DNS/egress:** network policy giới hạn các destination theo hạ tầng; đích thực sự kết nối không được phép trỏ vào mạng nội bộ không được phê duyệt.
8. **Kiểm thử:** xác minh host tải file nhận đúng GET, **không nhận API token**, và mọi Location sang host lạ bị từ chối trước khi kết nối.

Nếu token được gửi qua redirect mặc định mà không được kiểm soát, việc bật **followRedirect(true)** đơn thuần có thể tạo lỗi bảo mật. Nếu policy chỉ cho same-origin, chuỗi này bị từ chối; đó là kết quả đúng cho **policy đó** và cần hợp đồng nghiệp vụ rõ ràng để mở một ngoại lệ có kiểm soát.

## 14. Checklist khi triển khai redirect trong HTTP client

1. **Biết chính xác policy của transport**: JDK **NEVER/NORMAL/ALWAYS**, request factory của RestClient, connector của WebClient.
2. **Kiểm tra status**: chỉ tự xử lý những mã redirect đã được hợp đồng cho phép; không coi mọi 3xx là lệnh đi tiếp.
3. **Parse Location như URI-reference** và resolve theo **URI của hop hiện tại**.
4. **Kiểm tra lại toàn bộ đích trước khi gửi**: scheme, host, cổng hiệu lực, userinfo, path/route theo nghiệp vụ và fragment policy.
5. **Kiểm soát DNS/IP thực tế** khi chấp nhận URL động, có egress protection; đừng dựa vào một lần resolve DNS đứng trước request.
6. **Không chuyển credential qua origin** nếu không có quyền rõ ràng; kiểm tra cả custom header, cookie, query token và body.
7. **Xử lý đúng method**: đặc biệt 301/302/303 với POST và 307/308 với body có thể replay.
8. **Giới hạn hop, deadline, retry và tài nguyên**; phát hiện loop và không ghi log quá nhiều URL chứa dữ liệu nhạy cảm.
9. **Quan sát từng hop**: status, host được phép, lý do từ chối, thời gian, số lần redirect và method transition.
10. **Kiểm thử trên implementation thật** và xác nhận host bị chặn **không nhận bất kỳ request nào**.

**Ghi nhớ:** 3xx và Location chỉ đề xuất một đích tiếp theo, không cấp quyền cho đích đó. Client đáng tin cậy phải quyết định **có được phép kết nối, có được phép gửi phương thức/body và có được phép chuyển tiếp credential hay không** tại từng hop. Chỉ khi cả ba điều kiện đều phù hợp thì mới tạo request tiếp theo.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics, 3xx Redirection](https://www.rfc-editor.org/rfc/rfc9110#section-15.4) — ngữ nghĩa 301/302/303/307/308.
- [RFC 9110 — Location](https://www.rfc-editor.org/rfc/rfc9110#section-10.2.2) — cú pháp và cách hiểu URI-reference trong Location.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) — URI resolution, scheme, authority, path và chuẩn hóa.
- [Java SE 21 — HttpClient.Redirect](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Redirect.html) — chính sách NEVER, NORMAL, ALWAYS.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient và WebClient.
- [Reactor Netty Reference — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — cấu hình connector và hành vi redirect.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — kiểm soát đích kết nối, IP/DNS và mạng.
