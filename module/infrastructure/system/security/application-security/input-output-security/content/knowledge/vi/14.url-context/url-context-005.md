# Phân biệt path, query, fragment và authority

URL là một cấu trúc gồm nhiều thành phần, mỗi thành phần có ý nghĩa và quy tắc bảo mật riêng. Khi ứng dụng nhận URL từ người dùng, xây liên kết, điều hướng, tải tài nguyên hoặc gọi dịch vụ khác, cần phân biệt **authority**, **path**, **query** và **fragment** trước khi kiểm tra policy. Nếu coi URL là một chuỗi duy nhất rồi dùng regex hoặc nối chuỗi để xử lý, ứng dụng dễ kiểm tra nhầm host, nhầm đường dẫn hoặc bỏ qua tham số có ảnh hưởng tới hành vi.

Một URL HTTPS thường có dạng:

~~~text
https://user@example.com:8443/products/item?id=42&view=full#details
\___/   \____________________/ \____________/ \____________/ \_____/
scheme        authority            path           query      fragment
~~~

Trong đó:

- **Authority** xác định đích mạng ở cấp host và port, có thể có user information.
- **Path** xác định đường dẫn tài nguyên trong origin hoặc hệ thống định tuyến.
- **Query** mang các tham số gắn với tài nguyên hoặc thao tác.
- **Fragment** xác định một phần của tài nguyên hoặc trạng thái phía client; với HTTP(S), fragment không được gửi trong request tới server.

Các thành phần có thể chứa ký tự cần percent-encode, nhưng cách encode và cách so sánh phụ thuộc vị trí. Hãy parse URL bằng thư viện chuẩn, kiểm tra từng thành phần theo policy và chỉ sau đó mới sử dụng URL.

## Kết quả học tập

Sau bài này, bạn có thể:

- Nhận diện scheme, authority, path, query và fragment trong URL.
- Giải thích vai trò của host, port, userinfo, path segment, query parameter và fragment identifier.
- Tránh nhầm lẫn giữa authority với chuỗi hostname xuất hiện ở vị trí khác trong URL.
- Xây dựng policy cho redirect, SSRF, route, query parameter và client-side routing.
- Encode từng thành phần URL bằng API phù hợp thay vì encode hoặc nối toàn bộ chuỗi.
- Phân biệt dữ liệu được gửi tới server với dữ liệu chỉ được trình duyệt xử lý.
- Kiểm thử URL tương đối, field lặp, percent-encoding, IPv6, userinfo và các trường hợp parser khác nhau.

## 1. Cấu trúc tổng thể của URL

Một URL có thể có cấu trúc tổng quát:

~~~text
scheme://[userinfo@]host[:port]/path?query#fragment
~~~

Không phải URL nào cũng có đủ mọi thành phần. URL tương đối có thể chỉ chứa path, query hoặc fragment. Một số URI có scheme không dùng authority theo dạng //host. Vì vậy, không nên tách URL bằng cách tìm dấu :, /, ? hoặc # trên chuỗi thô.

Ví dụ:

| URL | Authority | Path | Query | Fragment |
|---|---|---|---|---|
| https://shop.example/products/7?color=blue#reviews | shop.example | /products/7 | color=blue | reviews |
| https://api.example:8443/v1/items | api.example:8443 | /v1/items | Không có | Không có |
| https://example.com/search?q=security | example.com | /search | q=security | Không có |
| /account/settings?tab=privacy#password | Không có trong URL tương đối này | /account/settings | tab=privacy | password |
| ?sort=recent#top | Được kế thừa từ base URL | Được kế thừa từ base URL | sort=recent | top |
| #section-2 | Được kế thừa từ base URL | Được kế thừa từ base URL | Được kế thừa từ base URL | section-2 |

Một parser URL có thể trả về các thuộc tính đã phân tích và chuẩn hóa. Hãy dùng các thuộc tính đó thay vì tự cắt chuỗi. Với URL tương đối, phải resolve bằng base URL đáng tin cậy trước khi áp dụng policy yêu cầu origin hoặc authority.

## 2. Authority: xác định host và port

Authority nằm sau // của URL hierarchical và trước path, query hoặc fragment. Dạng thường gặp:

~~~text
[userinfo@]host[:port]
~~~

Các phần chính:

- **Userinfo:** thông tin người dùng tùy chọn, thường có dạng username:password@. Không nên dùng userinfo trong URL do người dùng nhập hoặc hiển thị, vì dễ gây nhầm lẫn và có thể làm lộ bí mật.
- **Host:** tên miền, địa chỉ IPv4 hoặc địa chỉ IPv6.
- **Port:** cổng dịch vụ tùy chọn. Nếu không ghi, URL parser và giao thức có thể xác định cổng mặc định.

Ví dụ:

~~~text
https://alice:secret@api.example.com:8443/v1/users
        \____________/ \_____________/ \__/
           userinfo          host      port
~~~

### Không kiểm tra host bằng cách tìm chuỗi trong URL

Một lỗi thường gặp là kiểm tra URL có chứa trusted.example hay không. Chuỗi hostname có thể xuất hiện trong userinfo, path hoặc query mà không phải host thật.

Ví dụ:

~~~text
https://trusted.example@evil.example/path
~~~

Trong URL này, trusted.example là userinfo; host thực tế là evil.example. Một phép kiểm tra kiểu includes("trusted.example") hoặc regex tìm chuỗi tên miền có thể đưa ra kết luận sai.

Hãy parse URL rồi so sánh thuộc tính hostname với allowlist đã chuẩn hóa. Nếu policy cho phép subdomain, kiểm tra ranh giới nhãn DNS:

~~~javascript
function isAllowedHost(hostname, allowedDomain) {
  return hostname === allowedDomain ||
    hostname.endsWith("." + allowedDomain);
}
~~~

Hàm minh họa này chỉ dùng sau khi hostname đã được parse và canonicalize theo cùng quy tắc. Không so sánh suffix trên chuỗi URL thô. Không cho phép example.com.attacker.invalid chỉ vì chuỗi chứa example.com.

### Hostname, IDNA và dấu chấm cuối

Hostname không phân biệt chữ hoa/thường theo quy tắc DNS. Tên miền quốc tế có thể được biểu diễn bằng Unicode hoặc dạng ASCII tương thích IDNA. Trước khi so sánh policy, dùng URL parser và quy tắc IDNA nhất quán, thường so sánh hostname ở dạng ASCII canonical.

Một hostname có thể có dấu chấm cuối, ví dụ example.com. DNS có thể xem đây là tên miền tuyệt đối tương đương example.com, nhưng ứng dụng cần quy định cách canonicalize và so sánh. Không tự bỏ dấu chấm hoặc chuẩn hóa theo phỏng đoán; áp dụng cùng quy tắc cho allowlist và request.

### IPv6 và dấu ngoặc vuông

IPv6 literal trong authority phải được đặt trong dấu ngoặc vuông:

~~~text
https://[2001:db8::10]:8443/status
~~~

Dấu : bên trong địa chỉ IPv6 không phải dấu phân cách port. Một parser URL chuẩn sẽ phân biệt phần địa chỉ với port. Không tách authority bằng cách lấy chuỗi sau dấu : cuối cùng hoặc dùng regex hostname đơn giản.

### Userinfo và hiển thị URL

Userinfo trong URL có thể khiến người xem nhầm host thực. Giao diện nên hiển thị host đã parse, không chỉ hiển thị chuỗi URL do client cung cấp. Tốt nhất là từ chối userinfo nếu tính năng không cần nó.

Không đưa username/password vào URL để truyền thông tin xác thực. URL có thể xuất hiện trong lịch sử trình duyệt, access log, telemetry, referrer hoặc ảnh chụp màn hình. Dùng header hoặc cơ chế xác thực chuyên dụng phù hợp.

### Authority và HTTP Host header

Authority của URL là thành phần trong định danh URL. HTTP request thường truyền thông tin host/port tương ứng qua Host hoặc :authority tùy phiên bản giao thức. Reverse proxy có thể chuyển tiếp hoặc viết lại thông tin này.

Ứng dụng không nên tin một header Host tùy ý từ client để xây URL tuyệt đối, xác định tenant hoặc tạo link bảo mật. Chỉ dùng host từ cấu hình hoặc proxy được tin cậy và cấu hình rõ. Nếu ứng dụng hỗ trợ nhiều hostname, kiểm tra chúng bằng allowlist và mapping tenant ở server.

## 3. Path: đường dẫn tài nguyên

Path là phần nằm sau authority (nếu có) và trước query hoặc fragment. Ví dụ:

~~~text
https://files.example.com/downloads/2026/report.pdf?inline=false
                         \________________________/
                                    path
~~~

Path thường được router dùng để xác định endpoint hoặc tài nguyên. Nó có thể gồm nhiều segment ngăn cách bởi dấu /. Path có thể rỗng, bắt đầu bằng / hoặc là path tương đối tùy loại URL.

### Path segment không phải query parameter

Trong URL:

~~~text
/users/42/settings?tab=security
~~~

Path là /users/42/settings; query là tab=security. Router thường dùng path để chọn route và xác định tài nguyên, còn query được ứng dụng dùng để lọc, sắp xếp, phân trang hoặc điều khiển biểu diễn.

Không chuyển query parameter vào path hoặc ngược lại mà không có hợp đồng rõ ràng. Các thành phần có thể có quy tắc encoding, delimiter và authorization khác nhau.

### Percent-encoding trong path

Một path segment có thể chứa ký tự được percent-encode, ví dụ khoảng trắng hoặc ký tự Unicode. Dấu / là dấu phân cách segment trong nhiều URL và có thể được biểu diễn thành %2F trong một số request. Các proxy, router và framework không phải lúc nào cũng xử lý encoded slash giống nhau.

Quy tắc thực hành:

- Để URL parser/router xử lý lớp encoding theo giao thức.
- Không decode path lần thứ hai trong business logic.
- Không giả định %2F và / được xử lý giống nhau ở mọi tầng.
- Kiểm tra các quy tắc dot segment như . và .. bằng parser phù hợp.
- Nếu ID nằm trong một path segment, encode segment riêng bằng API URL chuẩn.
- Không dùng một chuỗi path thô làm đường dẫn filesystem.

### Path traversal và filesystem

Path URL và filesystem path là hai khái niệm khác nhau. Một path được parse trong URL không tự động là đường dẫn an toàn trên hệ điều hành. Nếu endpoint nhận tên tệp hoặc đường dẫn, hãy ánh xạ nó sang storage key do server quản lý thay vì ghép trực tiếp path từ URL vào filesystem.

Nếu nghiệp vụ bắt buộc nhận path tương đối, resolve theo thư mục gốc cố định, canonicalize theo semantics của filesystem và kiểm tra đường dẫn đã resolve nằm trong root. Cần tính tới symbolic link và race condition giữa kiểm tra với thao tác mở file.

Ví dụ URL:

~~~text
https://files.example.com/download/../private/secret.txt
~~~

Một URL parser có thể chuẩn hóa dot segment theo quy tắc URL trước khi request được gửi. Proxy hoặc backend cũng có thể có quy tắc khác. Hãy kiểm thử toàn bộ routing stack và bảo đảm authorization được áp dụng trên tài nguyên cuối cùng mà handler thực sự mở.

### Path có thể phân biệt hoa thường

URL path thường được server xử lý theo cấu hình ứng dụng và filesystem đích. Không giả định mọi path đều không phân biệt hoa thường. /Admin và /admin có thể là hai route khác nhau, hoặc có thể được framework ánh xạ cùng một tài nguyên.

Canonicalization path phải phù hợp với router và backend thực tế. Không tự lowercase path nếu ứng dụng hoặc filesystem xem hoa thường là khác nhau.

## 4. Query: tham số sau dấu hỏi

Query bắt đầu bằng ? và kết thúc trước # nếu fragment tồn tại. Ví dụ:

~~~text
https://shop.example/search?q=keyboard&page=2&sort=price
                         \____________________________/
                                      query
~~~

Query thường chứa các cặp key/value, nhưng cú pháp và cách diễn giải cụ thể phụ thuộc ứng dụng. Với query dạng form URL-encoded, các tham số được phân tách bằng &, còn key và value thường được phân tách bằng =.

### Parse query bằng API chuyên dụng

Không tự tách query bằng split("&") và split("=") nếu không xử lý đầy đủ percent-encoding, dấu cộng, giá trị rỗng, field lặp và ký tự đặc biệt. Dùng API như URLSearchParams hoặc parser tương ứng của framework.

~~~javascript
const url = new URL(requestUrl);
const params = url.searchParams;

const pageValues = params.getAll("page");

if (pageValues.length !== 1) {
  throw new Error("Expected exactly one page parameter");
}

const pageText = pageValues[0];

if (!/^[1-9][0-9]*$/.test(pageText)) {
  throw new Error("Invalid page");
}

const page = Number(pageText);

if (!Number.isSafeInteger(page) || page > 1000) {
  throw new Error("Page out of range");
}
~~~

Ví dụ quy định page phải xuất hiện đúng một lần, là chuỗi số nguyên dương và không vượt giới hạn. Nếu API cho phép giá trị mặc định khi thiếu, hãy xử lý missing riêng thay vì coi nó như chuỗi rỗng.

### Field lặp và parameter pollution

Query có thể chứa cùng một key nhiều lần:

~~~text
?role=user&role=admin
~~~

Một parser có thể lấy giá trị đầu, parser khác lấy giá trị cuối hoặc trả về một mảng. Nếu gateway, cache và ứng dụng hiểu khác nhau, policy có thể được kiểm tra trên một giá trị nhưng handler dùng giá trị khác. Đây là một nguồn gây HTTP parameter pollution.

Với tham số nhạy cảm như redirect, tenant, role, accountId hoặc signature, hãy quy định rõ số lần xuất hiện. Nếu chỉ cho phép một giá trị, từ chối khi có nhiều hơn một. Với tham số dạng danh sách, dùng API lấy tất cả giá trị và validate từng phần tử.

### Dấu cộng và percent-encoding

Trong application/x-www-form-urlencoded, dấu + thường được diễn giải là khoảng trắng. Trong các ngữ cảnh URL khác, dấu cộng có thể là ký tự literal tùy thành phần và parser. Không tự thay mọi dấu cộng thành khoảng trắng hoặc tự decode một query đã được framework parse.

Dùng URLSearchParams để tạo query:

~~~javascript
const url = new URL("https://shop.example/search");
url.searchParams.set("q", userSearchText);
url.searchParams.set("page", "1");
~~~

API sẽ encode giá trị theo quy tắc query tương ứng. Không encode toàn bộ URL sau khi đã tạo vì có thể làm hỏng dấu phân cách cấu trúc.

### Query không mặc nhiên là dữ liệu vô hại

Query thường xuất hiện trong access log, analytics, browser history, monitoring và cache key. Không đưa token, password hoặc dữ liệu cá nhân nhạy cảm vào query nếu có cơ chế truyền an toàn hơn. Query cũng có thể ảnh hưởng tới cache behavior và authorization; hãy xác định rõ tham số nào thay đổi nội dung hoặc quyền truy cập.

## 5. Fragment: phần phía client sau dấu thăng

Fragment bắt đầu bằng # và kéo dài tới cuối URL. Ví dụ:

~~~text
https://docs.example/guide/security#input-validation
                                      \_______________/
                                          fragment
~~~

Fragment thường xác định vị trí trong tài liệu hoặc trạng thái điều hướng phía client. Với HTTP(S), fragment **không được gửi trong request HTTP tới server**. Browser xử lý nó sau khi nhận tài nguyên, hoặc JavaScript phía client đọc location.hash.

Ví dụ request tới server cho URL trên về cơ bản yêu cầu path /guide/security; fragment input-validation không nằm trong request target.

### Fragment vẫn là input không tin cậy

Dù không được gửi trong HTTP request thông thường, fragment có thể được đọc bởi JavaScript:

~~~javascript
const fragment = window.location.hash;
~~~

Nếu ứng dụng đưa fragment vào innerHTML, selector, template hoặc lệnh điều hướng mà không kiểm tra, vẫn có thể tạo DOM XSS, lỗi selector hoặc hành vi client-side ngoài ý muốn.

Dùng URL/hash parser và validate theo mục đích:

- Nếu fragment là ID của section, kiểm tra nó theo grammar identifier và tìm phần tử bằng API DOM an toàn.
- Nếu fragment là route của SPA, ánh xạ sang route đã đăng ký; không dùng nó để tải module hoặc thực thi mã tùy ý.
- Nếu fragment mang state, chỉ deserialize theo schema giới hạn và không tin các field về role/permission.
- Khi hiển thị fragment, dùng textContent; không dùng innerHTML.

### Fragment không phải nơi bí mật

Fragment thường không được gửi tới server đích trong HTTP request, nhưng vẫn có thể xuất hiện trong browser history, bookmark, clipboard, ảnh chụp màn hình, extension hoặc telemetry phía client. Script trên trang có thể đọc nó. Không đặt access token, session secret hoặc dữ liệu nhạy cảm vào fragment chỉ vì server không nhận nó trực tiếp.

Một số luồng OAuth lịch sử dùng fragment để trả token về client; thiết kế mới nên ưu tiên các flow và cơ chế truyền token hiện đại được tiêu chuẩn hóa, với PKCE, state và kiểm soát redirect phù hợp. Dù dùng cơ chế nào, token phải được bảo vệ khỏi script không tin cậy và không được ghi vào log.

## 6. URL tương đối và cách resolve với base URL

URL có thể là tuyệt đối hoặc tương đối:

| Dạng | Ví dụ | Cách resolve |
|---|---|---|
| Absolute URL | https://api.example/v1/items | Đã có scheme và authority |
| Network-path reference | //cdn.example/assets/app.css | Kế thừa scheme từ base URL |
| Absolute-path reference | /account/settings | Kế thừa scheme/authority từ base URL |
| Relative-path reference | images/logo.svg | Resolve tương đối với path của base URL |
| Query-only reference | ?page=2 | Giữ scheme/authority/path của base URL |
| Fragment-only reference | #section | Giữ các thành phần khác, thay fragment |

Nếu ứng dụng nhận URL tương đối, phải resolve bằng base URL do server hoặc ứng dụng kiểm soát:

~~~javascript
const baseUrl = new URL("https://app.example/account/");
const target = new URL(userProvidedReference, baseUrl);
~~~

Sau khi resolve, kiểm tra origin hoặc authority theo policy. Không dùng một base URL do client tự gửi, vì kết quả resolve có thể đi tới host khác. Đối với redirect nội bộ, một lựa chọn an toàn là chỉ cho phép path tương đối cùng origin và từ chối scheme/authority do client cung cấp.

## 7. Áp dụng policy theo từng thành phần

Không có một phép kiểm tra URL duy nhất phù hợp cho mọi mục đích. Hãy xác định ứng dụng sẽ làm gì với URL.

| Mục đích | Thành phần cần kiểm tra | Kiểm soát chính |
|---|---|---|
| Redirect | Scheme, authority/origin, path | Allowlist origin hoặc chỉ cho phép path tương đối; từ chối userinfo |
| Server fetch/SSRF | Scheme, host, port, DNS/IP, redirect chain | Allowlist đích, chặn IP không được phép, kiểm tra lại sau redirect và kiểm soát proxy |
| Routing ứng dụng | Path và path segment | Router chuẩn, parse ID, authorization trên tài nguyên cuối |
| Search/filter | Query | Schema từng tham số, field lặp, giới hạn độ dài và miền giá trị |
| SPA navigation | Fragment hoặc path phía client | Route allowlist, không thực thi nội dung từ hash |
| Link hiển thị | Authority và URL hoàn chỉnh | Hiển thị host đã parse, HTML attribute encoding và policy scheme |
| Tạo cache key | Scheme, authority, path, query theo hợp đồng cache | Canonicalize nhất quán, tránh bỏ sót tham số có ảnh hưởng nội dung |

### Redirect

Không chỉ kiểm tra URL có chứa tên miền nội bộ. Parse URL, resolve relative reference bằng base tin cậy, rồi so sánh origin hoặc host/port theo policy. Nếu chỉ cho redirect nội bộ, xác nhận origin cuối cùng bằng origin của ứng dụng.

~~~javascript
const base = new URL("https://app.example/");
const target = new URL(userReturnPath, base);

if (target.origin !== base.origin || target.username || target.password) {
  throw new Error("Redirect target is not allowed");
}

return redirect(target.href);
~~~

Ví dụ này chỉ phù hợp khi policy là same-origin. Nếu cần redirect tới đối tác, dùng allowlist origin chính xác và kiểm soát scheme/port.

### SSRF và tải URL từ server

Khi server fetch URL do người dùng cung cấp, kiểm tra authority là bước quan trọng nhưng chưa đủ. Host có thể phân giải tới loopback, private network, link-local hoặc địa chỉ nội bộ. DNS có thể thay đổi giữa lúc kiểm tra và kết nối; redirect có thể chuyển sang host khác.

Thiết kế cần:

- Chỉ cho phép scheme cần thiết, thường là HTTPS.
- Parse hostname bằng thư viện URL chuẩn và canonicalize IDNA.
- Resolve DNS bằng resolver được kiểm soát và kiểm tra toàn bộ địa chỉ trả về theo policy mạng.
- Chặn loopback, private, link-local, multicast và các dải đặc biệt nếu không có nhu cầu rõ ràng.
- Kiểm tra lại địa chỉ đích khi kết nối và sau mỗi redirect; giới hạn số redirect.
- Kiểm soát proxy, DNS rebinding và thời gian/kích thước response.
- Không gửi credential hoặc header nội bộ tới host không tin cậy.

Không chỉ kiểm tra chuỗi hostname rồi tin rằng request chắc chắn tới IP đó. Cần bảo đảm kết nối thực tế tuân theo quyết định policy.

### Path và authorization

Path có thể chứa ID tài nguyên, nhưng ID hợp lệ không chứng minh actor có quyền truy cập. Sau khi router parse path segment, validate kiểu ID và kiểm tra quyền trên tài nguyên trong đúng tenant/owner scope. Không dựa vào việc path khó đoán hoặc URL được ký mà bỏ qua policy cần thiết.

### Query và business rules

Query parameter có thể điều khiển filter, sort, pagination hoặc trạng thái. Hãy ánh xạ tên sort sang cột cố định:

~~~javascript
const sortColumns = Object.freeze({
  newest: "created_at",
  name: "display_name",
  price: "price"
});

const sortKey = params.get("sort") || "newest";

if (!Object.hasOwn(sortColumns, sortKey)) {
  throw new Error("Unsupported sort");
}

const orderBy = sortColumns[sortKey];
~~~

Giá trị orderBy sau ánh xạ là identifier do server định nghĩa. Khi truy vấn database, tiếp tục dùng parameterized query cho các giá trị; không nối query input thô vào SQL.

## 8. Encode từng thành phần, không encode toàn bộ URL

URL encoding không phải một phép biến đổi duy nhất áp dụng cho toàn bộ chuỗi. Hãy dùng API đúng vị trí:

- Dùng URL constructor để parse và resolve URL.
- Dùng URLSearchParams để tạo query parameter.
- Dùng encodeURIComponent hoặc API path-segment tương đương cho một path segment độc lập.
- Dùng API tạo URL của framework để tránh nối chuỗi thủ công.
- Khi đặt URL vào HTML href hoặc src, tiếp tục dùng template auto-escaping hoặc HTML attribute encoding.
- Khi hiển thị URL như văn bản, dùng text node/textContent.

Ví dụ tạo URL từ path segment và query:

~~~javascript
const itemId = "item 42";
const url = new URL("https://shop.example");
url.pathname = "/items/" + encodeURIComponent(itemId);
url.searchParams.set("view", "full");
url.searchParams.set("q", "blue keyboard");
~~~

Ví dụ giả định itemId đã được kiểm tra theo schema ID của endpoint. encodeURIComponent mã hóa ký tự thuộc segment, nhưng không thay validation và không biến mọi chuỗi thành ID hợp lệ; đặc biệt, dấu chấm trong một số giá trị có thể mang ý nghĩa dot segment khi URL parser xử lý path.

Không encode toàn bộ URL bằng encodeURIComponent vì nó sẽ encode cả dấu :, /, ?, & và # vốn là dấu phân cách cấu trúc. Ngược lại, không encode một chuỗi không tin cậy rồi ghép vào URL mà chưa xác định nó thuộc path, query hay fragment.

### Encoding không phải validation

Percent-encoding chỉ biểu diễn ký tự trong một thành phần URL. Nó không xác nhận scheme, host hoặc giá trị có được phép hay không. Ví dụ, encode một URL có scheme không được phép không biến đích đó thành an toàn. Hãy parse và kiểm tra policy trước khi sử dụng.

Tương tự, URL hợp lệ về cú pháp vẫn có thể là open redirect hoặc SSRF target. Validation/policy và encoding có vai trò riêng.

## 9. URL trong HTML, JavaScript và JSON

Một URL có thể được chuyển qua nhiều ngữ cảnh. Sau khi parse và kiểm tra policy, vẫn cần bảo vệ điểm xuất:

- **HTML attribute:** Đặt URL vào href hoặc src qua template auto-escaping. Không nối chuỗi HTML thủ công.
- **HTML text:** Nếu chỉ hiển thị URL, dùng textContent; không dùng innerHTML.
- **JavaScript:** Tránh ghép URL vào inline script. Truyền dữ liệu qua JSON và dùng URL API ở client.
- **JSON:** Dùng JSON serializer chuẩn. Client vẫn phải kiểm tra URL trước khi điều hướng hoặc fetch.
- **CSS url():** Chỉ dùng URL đã được kiểm tra và giới hạn nguồn; CSS URL không phải sink an toàn mặc định.

Ví dụ hiển thị liên kết:

~~~javascript
const link = document.createElement("a");
link.href = validatedUrl.href;
link.textContent = "Mở tài liệu";
container.appendChild(link);
~~~

validatedUrl ở đây phải là URL đã được parse và chấp nhận theo policy. Gán href không thay thế kiểm tra scheme/host. Nếu hiển thị authority cho người dùng, nên hiển thị validatedUrl.hostname để tránh userinfo gây nhầm lẫn.

## 10. Ví dụ review một lỗi open redirect

Giả sử endpoint nhận query parameter returnUrl:

~~~text
/login?returnUrl=https://partner.example/complete
~~~

Một cách triển khai không an toàn là kiểm tra chuỗi có chứa partner.example, rồi chuyển hướng tới giá trị nguyên bản. URL có thể chứa host thật ở một thành phần khác hoặc dùng userinfo để làm người review nhầm lẫn.

Cách sửa:

1. Lấy đúng một giá trị returnUrl; từ chối nếu tham số lặp.
2. Parse và resolve URL tương đối bằng base URL đáng tin cậy.
3. Từ chối userinfo nếu không có yêu cầu.
4. Kiểm tra scheme HTTPS.
5. So sánh origin hoặc host/port với allowlist canonical.
6. Chỉ redirect tới URL đã parse và kiểm tra, không quay lại chuỗi thô.

Nếu tính năng chỉ cần redirect nội bộ, giới hạn same-origin đơn giản hơn và giảm diện policy. Thông báo lỗi không nên tiết lộ cấu hình host nội bộ.

## 11. Lỗi thường gặp và cách xử lý

| Lỗi | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| Tìm hostname bằng includes() | Host có thể nằm trong userinfo, path hoặc query | Parse URL và so sánh hostname/origin |
| Dùng regex để tách authority | IPv6, userinfo và port có grammar riêng | Dùng URL parser chuẩn |
| Tin userinfo hoặc chỉ nhìn chuỗi trước @ | Host thực có thể nằm sau @ | Từ chối userinfo hoặc hiển thị host đã parse |
| So sánh domain bằng suffix thô | Có thể chấp nhận example.com.attacker.invalid | So sánh hostname chính xác hoặc ranh giới nhãn |
| Decode path nhiều lần | Giá trị có thể thay đổi sau khi kiểm tra | Một tầng chịu trách nhiệm cho mỗi lớp encoding |
| Ghép path vào filesystem | URL path không phải filesystem path an toàn | Storage key hoặc resolve/canonicalize theo filesystem |
| Lấy query bằng split() | Bỏ sót field lặp, encoding và giá trị rỗng | URLSearchParams/framework parser |
| Không quy định field lặp | Proxy và backend có thể chọn giá trị khác nhau | Từ chối duplicate cho field nhạy cảm |
| Cho rằng fragment được server kiểm tra | Fragment không được gửi trong HTTP request | Validate ở client nếu JavaScript sử dụng fragment |
| Đặt token trong query/fragment | Có thể lộ qua history, log, telemetry hoặc script | Dùng cơ chế token/header an toàn và hạn chế lưu vết |
| Encode toàn bộ URL | Làm hỏng dấu phân cách cấu trúc | Encode từng component bằng API tương ứng |
| Dùng URL hợp lệ mà bỏ qua authorization | ID/path hợp lệ không cấp quyền truy cập | Kiểm tra quyền trên tài nguyên cụ thể |

## 12. Checklist thiết kế và code review

- [ ] URL được parse bằng thư viện chuẩn, không tách bằng regex hoặc chuỗi con.
- [ ] Scheme được kiểm tra theo mục đích sử dụng.
- [ ] Authority được phân tích đúng thành userinfo, hostname và port.
- [ ] Userinfo bị từ chối nếu tính năng không cần; giao diện hiển thị host đã parse.
- [ ] Hostname được canonicalize theo quy tắc IDNA/case và so sánh với allowlist cùng quy tắc.
- [ ] Subdomain allowlist kiểm tra ranh giới nhãn DNS, không dùng suffix tùy tiện.
- [ ] IPv6 literal và port được xử lý bằng URL parser.
- [ ] Path được router/parser xử lý nhất quán; không decode lần hai.
- [ ] Path URL không được dùng trực tiếp làm filesystem path.
- [ ] Query được parse bằng API chuyên dụng; field lặp, giá trị rỗng và kiểu dữ liệu có policy rõ.
- [ ] Fragment được xem là input không tin cậy nếu JavaScript đọc nó; không đặt secret vào fragment.
- [ ] URL tương đối được resolve bằng base URL đáng tin cậy rồi kiểm tra origin.
- [ ] Redirect và SSRF có policy riêng cho scheme, host, port, DNS/IP và redirect chain.
- [ ] Mỗi path segment/query value được encode riêng; không encode toàn bộ URL.
- [ ] URL xuất vào HTML/JavaScript/JSON/CSS được xử lý thêm theo đúng sink.
- [ ] Authorization được kiểm tra trên tài nguyên cuối cùng, không dựa vào ID hoặc URL khó đoán.
- [ ] Có test cho userinfo, domain suffix, IPv6, encoded slash, dot segment, duplicate query, fragment và URL tương đối.

## Kết luận

Authority, path, query và fragment có vai trò khác nhau trong URL và cần được parse, kiểm tra theo policy riêng. Authority quyết định host/port; path định tuyến tài nguyên; query truyền tham số; fragment thường được xử lý phía client và không đi trong HTTP request. Hãy dùng URL parser chuẩn, canonicalize host và path theo đúng semantics, quy định field lặp, kiểm tra redirect/SSRF theo đích thực tế và encode từng thành phần bằng API tương ứng. URL hợp lệ về cú pháp không tự chứng minh đích an toàn hoặc người gọi có quyền truy cập; authorization và output encoding tại từng sink vẫn cần được thực hiện riêng.
