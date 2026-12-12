# Allowlist scheme, host và port khi nhận URL

Một URL hợp lệ về cú pháp chưa chắc là URL mà ứng dụng được phép truy cập. Nếu một chức năng nhận URL từ người dùng để chuyển hướng, tải ảnh, gọi webhook hoặc lấy nội dung từ máy chủ khác, ứng dụng phải xác định rõ giao thức, hostname và port được phép. Chỉ kiểm tra URL có bắt đầu bằng `https://` hoặc chứa tên miền quen thuộc là không đủ.

Trong kiểm soát dữ liệu không tin cậy, URL cần được parse và canonicalize trước khi áp dụng allowlist. Chính sách phải so sánh các thành phần đã được parser chuẩn hóa, sau đó kiểm tra quyền truy cập và đích kết nối thực tế. Với server-side fetch, còn phải kiểm soát DNS, địa chỉ IP, redirect và đường mạng đi ra để tránh SSRF.

## 1. URL là một đích có cấu trúc

URL tuyệt đối thường có dạng:

~~~text
scheme://[userinfo@]host[:port]/path?query#fragment
~~~

| Thành phần | Ý nghĩa | Kiểm soát cần đặt |
|---|---|---|
| Scheme | Giao thức hoặc cách truy cập như `https`, `http`, `ftp`, `file` | Allowlist giao thức theo chức năng; thường chỉ cho `https:` khi truy cập dịch vụ web bên ngoài |
| Host | Tên miền hoặc địa chỉ IP của đích | So khớp hostname đã canonicalize với allowlist chính xác |
| Port | Cổng dịch vụ | Cho phép port cần thiết; không chấp nhận mọi port chỉ vì scheme là HTTPS |
| Userinfo | Thông tin đăng nhập nhúng trước dấu `@` | Thường từ chối để tránh nhầm lẫn và credential leakage |
| Path/query | Tài nguyên hoặc tham số ở host đã chọn | Kiểm tra theo hợp đồng endpoint nếu chức năng có giới hạn đường dẫn hoặc tham số |

Chính sách thường cần kiểm tra bộ ba scheme, host và port. Bộ ba này tạo thành origin trong mô hình web. Hai URL cùng hostname nhưng khác scheme hoặc port có thể đi đến dịch vụ khác nhau và chịu chính sách bảo mật khác nhau.

Ví dụ, `https://api.example.com/` và `http://api.example.com/` khác scheme; `https://api.example.com:8443/` khác port mặc định. Nếu ứng dụng chỉ cho gọi API công khai qua HTTPS ở cổng 443, chỉ hostname đúng là chưa đủ.

## 2. Parse trước, kiểm tra sau

Không dùng regex hoặc phép so khớp prefix trên URL thô để quyết định đích. Chuỗi URL có nhiều cách biểu diễn và delimiter có ý nghĩa riêng. Hãy dùng URL parser chuẩn của nền tảng, rồi đọc các thuộc tính `protocol`, `hostname`, `port`, `username` và `password` đã được parser tách.

Ví dụ không an toàn:

~~~js
if (input.startsWith('https://trusted.example.com')) {
  fetch(input);
}
~~~

Cách kiểm tra này có thể chấp nhận host như `trusted.example.com.attacker.invalid`, hoặc URL có userinfo khiến người đọc nhầm host. Nó cũng không xử lý chuẩn hóa hostname, port hay các dạng URL bất thường.

Hãy parse URL tuyệt đối bằng `new URL(input)` và từ chối lỗi parse. Nếu chức năng cho phép URL tương đối, resolve nó bằng base URL cố định do ứng dụng cấu hình; không dùng Host header hoặc base URL do người dùng kiểm soát làm gốc tin cậy. Sau khi resolve, vẫn kiểm tra origin cuối cùng.

## 3. Allowlist scheme

Scheme xác định cách thành phần gọi URL sẽ xử lý đích. Không nên cho phép mọi scheme mà parser nhận diện.

Với chức năng truy cập web thông thường, allowlist thường chỉ chứa `https:`. Chỉ thêm `http:` khi có nhu cầu nghiệp vụ rõ ràng và chấp nhận rủi ro truyền tải tương ứng. Từ chối các scheme không thuộc hợp đồng, đặc biệt các scheme có thể đọc tệp cục bộ, khởi chạy ứng dụng hoặc tạo hành vi đặc biệt trong trình duyệt.

Một số scheme cần được xem xét riêng:

- `javascript:` có thể thực thi mã khi được dùng ở một số sink điều hướng phía trình duyệt.
- `data:` có thể chứa nội dung nhúng và có ngữ nghĩa phụ thuộc nơi sử dụng.
- `file:` có thể trỏ đến tệp cục bộ trên máy thực hiện thao tác.
- `ftp:` và các scheme khác có thể kích hoạt handler hoặc giao thức ngoài phạm vi chức năng.

Không dựa vào việc chuỗi có tiền tố chữ thường `https://`. URL parser chuẩn hóa scheme, vì vậy hãy so sánh thuộc tính đã parse như `url.protocol === 'https:'`. Không tự decode hoặc sửa scheme trước khi parse theo những cách khác với parser thực tế.

## 4. Allowlist hostname chính xác

Hostname cần được so sánh theo ranh giới DNS, không theo chuỗi con tùy ý. Một allowlist host chính xác có thể chứa `api.example.com` và `files.example.com`. Nếu chỉ cho phép một host, so sánh bằng equality sau canonicalization.

Không dùng:

~~~js
url.hostname.endsWith('example.com')
~~~

Biểu thức trên có thể chấp nhận `notexample.com`. Nếu chính sách cho phép cả domain gốc và các subdomain, kiểm tra ranh giới dấu chấm:

~~~js
function isAllowedSubdomain(host, rootDomain) {
  return host === rootDomain || host.endsWith(`.${rootDomain}`);
}
~~~

Chỉ dùng wildcard subdomain khi chức năng thật sự cần nó. Cần xác định có cho phép domain gốc không, có cho phép mọi cấp subdomain không và liệu một subdomain có thể được tenant khác kiểm soát hay không. Nếu một subdomain có thể bị chiếm quyền hoặc trỏ sang hạ tầng bên ngoài, wildcard rộng có thể làm mất ý nghĩa của allowlist.

### Canonicalize hostname trước khi so sánh

Hostname có thể xuất hiện với chữ hoa/thường, Unicode hoặc dấu chấm cuối biểu thị tên miền tuyệt đối. URL parser WHATWG trên các runtime hiện đại thường chuẩn hóa hostname và chuyển tên miền Unicode sang dạng ASCII tương thích IDNA/Punycode. Hãy so sánh dạng parser trả về với allowlist được canonicalize theo cùng quy tắc.

Một chính sách có thể chọn từ chối hostname có dấu chấm cuối để tránh nhiều biểu diễn; chính sách khác có thể chuẩn hóa bỏ đúng một dấu chấm cuối trước khi so sánh. Điều quan trọng là proxy, ứng dụng, DNS resolver và thành phần HTTP client phải dùng cùng cách hiểu. Không tự xóa ký tự hoặc decode hostname bằng regex.

Không quên các dạng địa chỉ IP. Nếu chức năng chỉ chấp nhận tên miền đã duyệt, từ chối IP literal. Nếu cần IP, hãy dùng allowlist địa chỉ cụ thể và chuẩn hóa IPv4/IPv6 bằng thư viện mạng đáng tin cậy. Không so sánh IP bằng chuỗi tự viết vì có nhiều dạng biểu diễn và IPv4-mapped IPv6.

### Userinfo và hostname gây nhầm lẫn

Từ chối `username:password@host` nếu chức năng không cần credential trong URL. Ví dụ `https://trusted.example.com@attacker.invalid/` có phần trước `@` là userinfo; hostname thực tế là `attacker.invalid`.

Cũng tránh kiểm tra hostname bằng cách tìm chuỗi `trusted.example.com` ở bất kỳ vị trí nào. Hãy lấy `url.hostname` từ parser và so khớp toàn bộ hostname. Có thể từ chối URL chứa username/password để giảm nhầm lẫn và tránh ghi credential vào log.

## 5. Allowlist port và origin

Port quyết định dịch vụ đích trên host. HTTPS không có nghĩa port nào cũng đáng tin cậy. Một server có thể chạy dashboard quản trị, database gateway hoặc dịch vụ nội bộ trên port không chuẩn.

Với mỗi host, định nghĩa tập port được phép. Ví dụ một API công khai có thể chỉ dùng HTTPS port 443; một dịch vụ nội bộ có thể dùng 8443 theo cấu hình cụ thể. Không cho phép toàn bộ dải port chỉ để tránh lỗi cấu hình.

URL parser WHATWG có thể chuẩn hóa port mặc định thành chuỗi rỗng. Ví dụ `https://api.example.com:443` thường có `url.port === ''` và `url.origin` là `https://api.example.com`. Vì thế khi kiểm tra port, cần tính port hiệu lực theo scheme thay vì xem `url.port === ''` là thiếu hoặc là port 0.

Một cách kiểm tra là ánh xạ port mặc định:

~~~js
function effectivePort(url) {
  if (url.port !== '') return Number(url.port);
  if (url.protocol === 'https:') return 443;
  if (url.protocol === 'http:') return 80;
  return null;
}
~~~

Nếu chính sách dựa trên origin, hãy so sánh origin đã parse với danh sách origin được cấu hình sẵn. Origin bao gồm scheme, hostname và port hiệu lực. Với chính sách linh hoạt hơn, dùng cấu hình theo host để xác định port được phép; tránh tạo allowlist port toàn cục khiến host này vô tình được truy cập qua port dành cho host khác.

## 6. Ví dụ kiểm tra URL trong Node.js

Ví dụ sau chỉ cho phép hai hostname HTTPS cụ thể, mỗi host có danh sách port riêng. Ví dụ giả định chức năng không chấp nhận IP literal, URL userinfo hoặc URL tương đối:

~~~js
import { isIP } from 'node:net';

const allowedPortsByHost = new Map([
  ['api.example.com', new Set([443])],
  ['files.example.com', new Set([443, 8443])],
]);

function validateExternalUrl(input) {
  let url;
  try {
    url = new URL(input);
  } catch {
    throw new Error('Invalid absolute URL');
  }

  if (url.protocol !== 'https:') {
    throw new Error('URL scheme is not allowed');
  }

  if (url.username !== '' || url.password !== '') {
    throw new Error('URL userinfo is not allowed');
  }

  const host = url.hostname.toLowerCase();
  const ipLiteral = host.replace(/^\[|\]$/g, '');
  if (isIP(ipLiteral) !== 0) {
    throw new Error('IP literal is not allowed');
  }

  // Chính sách này từ chối dấu chấm cuối; cấu hình host dùng dạng ASCII/IDNA.
  if (host.endsWith('.')) {
    throw new Error('Trailing-dot hostname is not allowed');
  }

  const allowedPorts = allowedPortsByHost.get(host);
  if (!allowedPorts) {
    throw new Error('Hostname is not allowed');
  }

  const port = url.port === '' ? 443 : Number(url.port);
  if (!allowedPorts.has(port)) {
    throw new Error('Port is not allowed');
  }

  return url;
}
~~~

Đoạn code minh họa validation cú pháp và allowlist origin ở mức URL. Nó không tự chứng minh IP mà server sẽ kết nối là an toàn, không ngăn DNS rebinding và không xử lý redirect. Không dùng riêng hàm này như một giải pháp chống SSRF hoàn chỉnh.

Nếu ứng dụng có yêu cầu subdomain, thay equality bằng hàm kiểm tra suffix có ranh giới dấu chấm và kiểm thử các trường hợp `example.com`, `a.example.com`, `a.b.example.com`, `notexample.com` và `example.com.attacker.invalid`. Nếu host có thể do tenant tạo, cân nhắc allowlist từng host cụ thể thay vì wildcard.

## 7. URL redirect: kiểm tra từng đích

Open redirect xảy ra khi ứng dụng nhận URL hoặc đường dẫn chuyển hướng do người dùng kiểm soát rồi chuyển trình duyệt đến đích không được phép. Điều này có thể bị lợi dụng trong liên kết lừa đảo, luồng đăng nhập hoặc quy trình cấp token.

Nếu chỉ cần chuyển hướng trong cùng ứng dụng, cách đơn giản là nhận một path tương đối theo allowlist route hoặc resolve trên base URL cố định rồi xác nhận origin vẫn là origin ứng dụng. Không nhận URL tuyệt đối tùy ý.

Nếu cần redirect đến một số website đối tác, parse URL và kiểm tra scheme, host, port bằng cùng chính sách allowlist trước khi trả `Location`. Không chỉ kiểm tra prefix hoặc domain bằng chuỗi con. Sau khi kiểm tra, hãy dùng URL đã parse/chuẩn hóa làm giá trị redirect.

Mỗi lần redirect tiếp theo từ dịch vụ đích cũng cần được kiểm tra nếu ứng dụng tự động follow redirect ở server-side. Không cho phép một host đã duyệt redirect sang địa chỉ nội bộ hoặc host khác ngoài allowlist.

## 8. Server-side fetch và SSRF: hostname được phép chưa đủ

Server-side request forgery (SSRF) xảy ra khi kẻ tấn công khiến server gửi request đến một đích mà họ không được quyền truy cập trực tiếp. Một hostname có trong allowlist vẫn có thể tạo rủi ro nếu DNS của nó trả về địa chỉ nội bộ, hoặc bản ghi DNS thay đổi giữa lúc kiểm tra và lúc kết nối.

Khi server thực hiện fetch, cần thêm các lớp kiểm soát:

1. Chỉ cho phép scheme và hostname theo allowlist; kiểm tra port theo dịch vụ đích.
2. Phân giải DNS bằng resolver đáng tin cậy và kiểm tra tất cả địa chỉ A/AAAA trả về.
3. Từ chối địa chỉ loopback, private, link-local, unspecified, multicast và các dải reserved không được phép; dùng thư viện phân loại IP được duy trì thay vì tự viết danh sách thiếu.
4. Nếu chức năng chỉ truy cập Internet công khai, từ chối cả hostname được duyệt nhưng phân giải về IP nội bộ hoặc IP đặc biệt.
5. Kết nối tới một địa chỉ IP đã kiểm tra (pin DNS result) trong khi vẫn xác minh TLS certificate và SNI theo hostname ban đầu.
6. Tắt tự động follow redirect hoặc kiểm tra lại scheme, host, port và DNS/IP ở từng hop; giới hạn số hop và phát hiện vòng lặp.
7. Đặt egress firewall hoặc proxy policy để chặn mạng nội bộ và metadata endpoint ở tầng mạng.

Không chỉ resolve hostname để kiểm tra rồi để HTTP client tự resolve lại. Kẻ tấn công có thể khai thác DNS rebinding: lần kiểm tra nhận IP công khai, lần kết nối sau nhận IP nội bộ. Cần dùng kết quả DNS đã kiểm tra cho kết nối thực tế hoặc có kiểm soát mạng tương đương.

Nếu dùng proxy outbound, xác minh proxy có resolve hostname ở phía nào và chính sách IP được thực thi ở đâu. Kiểm tra ở ứng dụng có thể mất tác dụng nếu proxy tự phân giải lại hoặc tự follow redirect mà không áp dụng cùng allowlist.

### Pseudocode cho server-side fetch

~~~text
parse URL
validate scheme + exact host + allowed port
reject userinfo and unsupported IP literals
resolve all A/AAAA records
reject any address outside the permitted IP policy
connect using a vetted/pinned address and verify TLS for original host
disable automatic redirects
for each redirect:
    resolve relative Location against current URL
    repeat URL and DNS/IP validation
stop after a small configured hop limit
~~~

Với một dịch vụ nội bộ được phép, không nên mở rộng thành allowlist toàn bộ private range. Hãy cho phép đúng hostname, port và IP/subnet của dịch vụ đó, đồng thời giới hạn route và quyền của tài khoản dịch vụ.

## 9. Canonicalization và parser differential

Allowlist chỉ đáng tin khi các tầng cùng hiểu URL theo một cách. Reverse proxy, WAF, framework, URL parser, DNS resolver và HTTP client có thể xử lý khác nhau đối với hostname Unicode, dấu chấm cuối, IPv4 dạng đặc biệt, backslash, percent encoding hoặc port mặc định.

Các nguyên tắc cần áp dụng:

- Parse bằng thư viện chuẩn; không tự tách URL bằng regex.
- So sánh hostname sau IDNA/canonicalization theo một quy tắc duy nhất.
- Quy định rõ xử lý trailing dot và IP literal.
- Dùng port hiệu lực sau khi tính port mặc định.
- Không decode hostname/path nhiều lần hoặc ở nhiều tầng không thống nhất.
- Từ chối dạng URL mơ hồ, sai cú pháp hoặc có thành phần không được hỗ trợ.
- Đảm bảo thành phần kết nối thực tế sử dụng đúng đích đã được kiểm tra.

Canonicalization không thay thế validation. URL parser có thể biến một chuỗi thành URL hợp lệ, nhưng scheme, host hoặc port của URL đó vẫn có thể không được phép.

## 10. Lỗi thiết kế thường gặp

| Cách làm sai | Rủi ro | Cách xử lý phù hợp |
|---|---|---|
| Chỉ kiểm tra URL bắt đầu bằng `https://` | Không kiểm soát hostname và port thực tế | Parse URL rồi kiểm tra từng component |
| Dùng `includes('trusted.example')` | Chấp nhận hostname giả mạo hoặc userinfo gây nhầm lẫn | So sánh toàn bộ `hostname` với allowlist |
| Dùng `endsWith('example.com')` | Có thể chấp nhận `notexample.com` | Dùng equality hoặc suffix có dấu chấm ranh giới |
| Chấp nhận mọi port trên HTTPS | Có thể truy cập dịch vụ không được phép trên host | Allowlist port theo từng host hoặc origin |
| Tin URL parser đồng nghĩa URL an toàn | URL hợp lệ vẫn có scheme/host/port nguy hiểm | Validation và authorization sau canonicalization |
| Cho phép URL userinfo | Gây nhầm host, rò rỉ credential trong log và UI | Từ chối username/password nếu không cần |
| Kiểm tra DNS rồi để client resolve lại | DNS rebinding có thể đổi IP ở lần kết nối | Pin địa chỉ đã kiểm tra hoặc áp dụng egress control |
| Follow redirect tự động | Host được duyệt có thể chuyển tiếp sang đích nội bộ | Tắt follow hoặc validate từng hop |
| Chỉ kiểm tra host, không kiểm tra IP | Host có thể resolve về loopback/private/link-local | Kiểm tra A/AAAA và IP đích thực tế |

## 11. Checklist triển khai và kiểm thử

- [ ] Xác định chức năng nhận URL là redirect phía client hay server-side fetch; hai trường hợp có rủi ro khác nhau.
- [ ] Parse URL bằng parser chuẩn và từ chối URL sai cú pháp hoặc URL tương đối ngoài hợp đồng.
- [ ] Allowlist scheme cụ thể; chỉ cho phép `https:` nếu đó là yêu cầu chức năng.
- [ ] So khớp hostname canonicalized bằng equality hoặc suffix có ranh giới DNS.
- [ ] Quy định cách xử lý IDNA/Punycode, trailing dot, hostname Unicode và IP literal.
- [ ] Từ chối userinfo nếu không có nhu cầu xác thực nhúng.
- [ ] Allowlist port theo từng host; xử lý đúng port mặc định của scheme.
- [ ] Với redirect, kiểm tra URL đích cuối cùng và mọi hop do server follow.
- [ ] Với SSRF, kiểm tra tất cả A/AAAA, chặn IP đặc biệt, pin DNS result và xác minh TLS theo hostname.
- [ ] Đặt outbound firewall/proxy policy để giới hạn truy cập mạng nội bộ và metadata service.
- [ ] Kiểm thử `http`, `https`, `javascript`, `data`, `file`, URL có userinfo, host giả mạo, subdomain, port lạ và port mặc định.
- [ ] Kiểm thử hostname Unicode, Punycode, trailing dot, IPv4/IPv6, IPv4-mapped IPv6 và DNS trả nhiều địa chỉ.
- [ ] Kiểm thử redirect sang host khác, redirect sang IP nội bộ, DNS thay đổi và redirect loop.
- [ ] Ghi log quyết định allow/deny và origin đã parse; không ghi credential hoặc token trong URL.

Allowlist scheme, host và port phải được áp dụng trên URL đã parse và canonicalize, với chính sách rõ cho từng chức năng. Với redirect, điều quan trọng là đích trình duyệt sẽ nhận; với server-side fetch, còn phải xác minh địa chỉ IP mà server thực sự kết nối và kiểm tra mọi redirect. Kết hợp allowlist theo component, DNS/IP validation và network egress control giúp ngăn URL không tin cậy trở thành đường truy cập vào dịch vụ ngoài dự kiến.
