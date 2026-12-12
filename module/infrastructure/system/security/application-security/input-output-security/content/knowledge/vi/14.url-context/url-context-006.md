# Open redirect và link generation an toàn

Open redirect xảy ra khi ứng dụng chuyển hướng trình duyệt đến một URL do người dùng kiểm soát mà không xác minh đích đến. Kẻ tấn công có thể dùng một domain đáng tin cậy để tạo liên kết trông hợp lệ, sau đó đưa nạn nhân đến trang lừa đảo hoặc trang độc hại. Lỗ hổng thường xuất hiện trong tham số `next`, `returnUrl`, `redirect`, `continue`, callback đăng nhập hoặc endpoint rút gọn liên kết.

Link generation an toàn cũng cần kiểm soát dữ liệu không tin cậy. Ứng dụng phải tạo URL theo cấu trúc, kiểm tra scheme và origin theo mục đích, encode từng path/query component và xuất URL vào đúng HTML context. URL hợp lệ về cú pháp không đồng nghĩa đích đến được phép; HTML escaping cũng không thay thế URL validation.

## 1. Open redirect hình thành như thế nào?

Một endpoint chuyển hướng thường nhận một đích từ request rồi trả response `3xx` với header `Location`. Nếu ứng dụng đưa nguyên giá trị do client gửi vào `Location`, người dùng có thể yêu cầu chuyển hướng ra ngoài domain của ứng dụng.

Ví dụ thiết kế rủi ro:

~~~js
app.get('/login/complete', (req, res) => {
  res.redirect(req.query.next);
});
~~~

Người dùng có thể nhận một liên kết bắt đầu bằng domain hợp pháp của ứng dụng nhưng chứa tham số điều hướng đến website khác. Nạn nhân nhìn thấy domain quen thuộc trong thanh trạng thái hoặc tin nhắn, nhấp vào và bị chuyển đến đích ngoài dự kiến.

Open redirect có thể hỗ trợ:

- Phishing: che giấu đích độc hại sau một domain người dùng tin cậy.
- Lạm dụng luồng đăng nhập: chuyển người dùng hoặc dữ liệu callback đến một trang không được phép.
- Rò rỉ mã hoặc token: nếu luồng xác thực truyền thông tin nhạy cảm qua URL và cho phép redirect sai đích.
- Vượt qua allowlist yếu: tận dụng một domain được tin cậy làm bước trung gian đến domain khác.
- Lạm dụng thương hiệu và giảm khả năng phát hiện liên kết độc hại trong email, chat hoặc tài liệu.

Open redirect không tự động đồng nghĩa với chiếm quyền tài khoản. Tác động phụ thuộc dữ liệu được truyền trong luồng, cách xác thực và việc ứng dụng có đưa token hoặc thông tin nhạy cảm vào URL hay không. Dù vậy, đây là một điểm tin cậy nguy hiểm và cần được kiểm soát.

## 2. Thiết kế tốt nhất: chọn route bằng mã định danh

Nếu chức năng chỉ cần đưa người dùng đến một số trang đã biết, đừng nhận URL tùy ý. Hãy nhận một route key hoặc mã đích và ánh xạ nó sang đường dẫn cố định do ứng dụng quản lý.

~~~js
const destinations = new Map([
  ['dashboard', '/dashboard'],
  ['orders', '/account/orders'],
  ['help', '/help'],
]);

app.get('/continue', (req, res) => {
  const key = req.query.to;
  const path = typeof key === 'string' ? destinations.get(key) : undefined;

  if (!path) {
    return res.status(400).send('Invalid destination');
  }

  return res.redirect(303, path);
});
~~~

Client chỉ chọn một lựa chọn trong danh sách; server giữ quyền quyết định đích thực tế. Dùng `Map` hoặc object có cấu trúc kiểm soát để tránh lấy nhầm thuộc tính kế thừa khi tra cứu key. Không cho key trở thành một phần đường dẫn tùy ý nếu chưa có quy tắc riêng.

Với luồng đăng nhập, checkout hoặc hoàn tất biểu mẫu, route key thường đơn giản và an toàn hơn tham số `returnUrl`. Nếu cần giữ trạng thái điều hướng, lưu route key trong session phía server và chỉ gửi một mã tham chiếu ngẫu nhiên, ngắn hạn cho client.

## 3. Chỉ cho phép đường dẫn nội bộ khi không cần URL ngoài

Một số ứng dụng cần quay lại trang trước đó hoặc mở một đường dẫn nội bộ được cung cấp qua query. Trong trường hợp này, chính sách nên chỉ cho phép path tương đối cùng origin.

Các quy tắc hữu ích:

- Chỉ nhận path bắt đầu bằng một dấu `/` đơn.
- Từ chối URL tuyệt đối, protocol-relative URL bắt đầu bằng `//`, backslash và ký tự điều khiển.
- Parse bằng URL API với base origin cố định do ứng dụng cấu hình.
- Sau parse, xác nhận `origin` vẫn bằng origin ứng dụng.
- Không dùng `Host`, `X-Forwarded-Host` hoặc `Referer` chưa được xác thực làm base URL.
- Nếu ứng dụng có router và danh sách route hữu hạn, ưu tiên allowlist route thay vì cho phép mọi path.

Ví dụ Node.js:

~~~js
const APP_ORIGIN = 'https://app.example.com';

function safeLocalRedirect(raw) {
  if (typeof raw !== 'string' || raw.length === 0) {
    throw new Error('Missing redirect path');
  }

  if (!raw.startsWith('/') || raw.startsWith('//') || raw.includes('\\')) {
    throw new Error('Only root-relative paths are allowed');
  }

  if (/[\u0000-\u001F\u007F]/.test(raw)) {
    throw new Error('Control characters are not allowed');
  }

  const base = new URL(APP_ORIGIN);
  const target = new URL(raw, base);

  if (target.origin !== base.origin || target.username || target.password) {
    throw new Error('Redirect must stay on this origin');
  }

  return target.pathname + target.search + target.hash;
}

app.get('/return', (req, res) => {
  try {
    return res.redirect(303, safeLocalRedirect(req.query.next));
  } catch {
    return res.redirect(303, '/');
  }
});
~~~

Đây là ví dụ minh họa; hãy điều chỉnh theo router và proxy thực tế. Với ứng dụng có nhiều hostname hợp lệ, dùng origin lấy từ cấu hình tin cậy cho từng deployment. Không tự ghép base URL từ header request trừ khi reverse proxy đã được cấu hình trusted proxy chính xác và ứng dụng có kiểm soát host.

Kiểm tra `origin` sau parse là quan trọng vì URL parser xử lý nhiều dạng biểu diễn. Chỉ kiểm tra chuỗi bắt đầu bằng `/` mà không từ chối `//` có thể cho phép protocol-relative URL dẫn đến host ngoài. Backslash cũng cần được xem xét vì một số parser xử lý nó như dấu phân cách đối với URL HTTP(S).

## 4. Redirect đến website ngoài: allowlist origin chính xác

Nếu chức năng phải đưa người dùng đến website đối tác, xác định danh sách origin được phép. Origin bao gồm scheme, hostname và port hiệu lực. So sánh origin sau khi parse, không so khớp chuỗi con hoặc prefix.

Ví dụ:

~~~js
const allowedOrigins = new Set([
  'https://docs.example.com',
  'https://support.example.com',
]);

function parseAllowedExternalUrl(raw) {
  let target;
  try {
    target = new URL(raw);
  } catch {
    throw new Error('Invalid absolute URL');
  }

  if (target.protocol !== 'https:') {
    throw new Error('Only HTTPS destinations are allowed');
  }

  if (target.username !== '' || target.password !== '') {
    throw new Error('URL userinfo is not allowed');
  }

  if (!allowedOrigins.has(target.origin)) {
    throw new Error('Destination origin is not allowed');
  }

  return target;
}
~~~

Allowlist origin chính xác tránh các lỗi như:

- `https://docs.example.com.attacker.invalid` bị chấp nhận vì chỉ kiểm tra prefix.
- `https://docs.example.com@attacker.invalid` bị hiểu nhầm do userinfo.
- `https://docs.example.com:8443` được chấp nhận dù port khác origin đã duyệt.
- `http://docs.example.com` được chấp nhận dù scheme không phải HTTPS.

Nếu phải hỗ trợ nhiều port, cấu hình origin cụ thể hoặc ánh xạ port theo từng hostname. Chỉ cho phép wildcard subdomain khi đã đánh giá quyền kiểm soát từng subdomain; một subdomain do người dùng hoặc tenant khác quản lý có thể làm yếu allowlist.

## 5. Canonicalization trước khi so sánh

URL có thể có nhiều dạng biểu diễn. Dùng URL parser chuẩn để phân tích và chuẩn hóa scheme, hostname, port mặc định, IDNA/Punycode và các thành phần URL trước khi áp dụng chính sách.

Các điểm cần chú ý:

- Scheme và hostname không phân biệt hoa/thường theo cú pháp URL; so sánh thuộc tính parser trả về.
- Hostname Unicode có thể được chuyển sang ASCII theo IDNA; allowlist phải dùng cùng quy tắc.
- Port mặc định có thể được parser loại khỏi `url.port`; `url.origin` giúp so sánh scheme, host và port hiệu lực.
- Từ chối userinfo nếu không có nhu cầu xác thực nhúng.
- Không decode URL nhiều lần hoặc tự thay `+`, `%2F`, backslash bằng regex.
- Với path/query, giữ nguyên semantics của ứng dụng; encode riêng từng component khi tạo URL mới.

Canonicalization chỉ thống nhất cách diễn giải. Một URL đã parse hợp lệ vẫn có thể trỏ đến origin không được phép. Validation và authorization vẫn phải chạy sau bước này.

## 6. Tạo URL an toàn bằng API cấu trúc

Khi tạo link, tránh nối chuỗi tùy ý. Dùng `URL` và `URLSearchParams` để tách base, path và query parameter:

~~~js
const target = new URL('/search', 'https://app.example.com');
target.searchParams.set('q', userSearchText);
target.searchParams.set('page', String(pageNumber));

const href = target.href;
~~~

`URLSearchParams` encode query value theo quy tắc form URL-encoded. Dữ liệu chứa `&`, `=`, `#` hoặc dấu cách không thể tự tạo thêm query parameter hay fragment ngoài ý muốn.

Nếu một giá trị được đặt vào path segment, encode riêng segment đó:

~~~js
function itemUrl(itemId) {
  if (typeof itemId !== 'string' || itemId.length === 0) {
    throw new Error('Invalid item id');
  }

  const url = new URL('/items/', 'https://app.example.com');
  url.pathname = `/items/${encodeURIComponent(itemId)}`;
  return url;
}
~~~

Trong hệ thống thực tế, kiểm tra ID theo schema nghiệp vụ, ví dụ UUID hoặc tập ký tự được phép. Encoding bảo vệ delimiter của URL component; nó không xác nhận ID tồn tại hoặc người gọi có quyền truy cập.

Không dùng `encodeURI` cho một query value hoặc path segment đơn lẻ. Không dùng `encodeURIComponent` cho toàn bộ URL vì sẽ encode cả delimiter cấu trúc. Sau khi tạo URL, vẫn kiểm tra origin nếu URL có thể được dùng làm đích điều hướng.

## 7. Link generation trong HTML

URL validation và HTML output encoding là hai bước riêng. Một URL được phép vẫn phải được đưa vào HTML đúng context; ngược lại, HTML attribute escaping không ngăn một URL dùng scheme không được phép.

Ở client, tạo anchor bằng DOM API:

~~~js
const link = document.createElement('a');
link.textContent = 'Open documentation';
link.href = parseAllowedExternalUrl(configuredDocsUrl).href;
link.target = '_blank';
link.rel = 'noopener noreferrer';
container.append(link);
~~~

Nếu mở tab mới bằng `target="_blank"`, đặt `rel="noopener noreferrer"` theo chính sách để trang đích không có quyền điều khiển cửa sổ mở nó qua `window.opener`; `noreferrer` còn hạn chế gửi referrer. Nếu cần referrer cho analytics, đánh giá riêng chính sách `noopener` và `Referrer-Policy`.

Ở server-side template, bật auto-escaping cho HTML attribute và đặt `href` trong dấu nháy. Không đánh dấu URL là raw HTML. URL vẫn cần được parse và kiểm tra trước khi render; template escaping chỉ giữ giá trị trong ranh giới thuộc tính.

Không tạo thẻ bằng cách nối chuỗi HTML:

~~~js
// Tránh cách này với dữ liệu động.
const html = `<a href="${userUrl}">${userLabel}</a>`;
container.innerHTML = html;
~~~

Dùng DOM API hoặc template auto-escaping. Với label, hiển thị bằng text node; với `href`, áp dụng URL policy trước khi gán.

## 8. Không tin Referer, Host hoặc URL từ proxy một cách mặc định

Một số ứng dụng lấy URL quay lại từ `Referer`, `Host` hoặc `X-Forwarded-Host`. Các header này có thể thiếu, bị giả mạo hoặc được proxy chuyển tiếp không đúng cấu hình.

Nguyên tắc:

- Dùng base origin cố định từ cấu hình deployment khi tạo URL tuyệt đối.
- Nếu cần nhận forwarded header, chỉ tin header từ proxy được khai báo rõ trong cấu hình trusted proxy.
- Không dùng `Referer` làm đích redirect mặc định; header có thể bị bỏ, bị thay đổi hoặc chứa URL ngoài.
- Không ghép `Host` vào URL reset password, email xác thực hoặc callback nếu host chưa được xác thực theo danh sách domain hợp lệ.
- Với link trong email, dùng canonical public origin từ cấu hình, không dùng host của request hiện tại.

Đặc biệt với link reset password, invitation hoặc xác thực email, việc tạo link từ Host header không tin cậy có thể khiến email hợp lệ chứa hostname do kẻ tấn công kiểm soát. Token có thể bị gửi đến domain ngoài nếu người dùng nhấp vào.

## 9. OAuth và callback URL

Luồng OAuth/OIDC thường dùng `redirect_uri` để đưa trình duyệt quay lại ứng dụng sau xác thực. Không cho client hoặc người dùng đăng ký một URI tùy ý ở mỗi lần đăng nhập.

Các biện pháp cần có:

- Đăng ký trước redirect URI chính xác cho từng client và environment.
- So sánh URI theo quy tắc của giao thức và nhà cung cấp; không dùng wildcard rộng hoặc prefix matching.
- Giữ scheme HTTPS trong môi trường production; chỉ cho loopback exception theo quy tắc dành riêng cho native app development khi tiêu chuẩn cho phép.
- Gắn `state` để liên kết callback với phiên khởi tạo và chống CSRF; dùng PKCE cho authorization code flow theo yêu cầu giao thức.
- Không đưa access token hoặc secret vào query string của URL redirect.
- Kiểm tra redirect URI ở authorization server và client; không dựa vào việc client tự kiểm tra sau khi nhận callback.

`state` và PKCE bảo vệ những khía cạnh khác của luồng OAuth; chúng không thay thế allowlist redirect URI và không tự sửa được open redirect trong endpoint của ứng dụng.

## 10. Nếu cần dịch vụ chuyển tiếp link

Một số sản phẩm có trang cảnh báo trước khi rời website hoặc dịch vụ rút gọn link. Đây là chức năng có chủ đích nhưng cần thiết kế riêng:

- Chỉ lưu đích sau khi parse, kiểm tra scheme và áp dụng chính sách domain.
- Hiển thị hostname đích đã parse rõ ràng cho người dùng; không chỉ hiển thị URL rút gọn.
- Không tự động chuyển hướng đến mọi URL chỉ vì người dùng đã bấm một nút chung chung.
- Không cho URL chứa credential; loại bỏ hoặc che query có thể chứa token trong log và trang cảnh báo.
- Với link do người dùng tạo, có thể giới hạn scheme vào HTTPS và áp dụng kiểm tra chống malware/phishing theo yêu cầu sản phẩm.
- Dùng mã link ngẫu nhiên, khó đoán và có thể thu hồi; tránh để ID tuần tự làm lộ dữ liệu quản trị.

Một trang cảnh báo không phải biện pháp thay thế allowlist trong luồng nhạy cảm như OAuth callback, reset password hoặc điều hướng nội bộ.

## 11. Lỗi thiết kế thường gặp

| Cách làm sai | Rủi ro | Cách xử lý phù hợp |
|---|---|---|
| `res.redirect(req.query.next)` | Người dùng điều khiển đích ngoài domain | Ánh xạ route key hoặc kiểm tra local path/origin |
| Kiểm tra `startsWith('https://trusted')` | Host giả mạo hoặc userinfo có thể vượt qua | Parse URL và so sánh origin chính xác |
| Chấp nhận URL bắt đầu bằng `/` mà không kiểm tra `//` | Protocol-relative URL có thể trỏ sang host ngoài | Từ chối `//`, backslash và xác nhận origin sau parse |
| Dùng `Referer` làm URL quay lại | Header thiếu hoặc không đáng tin | Dùng route key hoặc session state phía server |
| Dùng Host header tạo link email | Host header injection tạo link giả mạo | Dùng public origin từ cấu hình tin cậy |
| HTML-escape URL rồi cho rằng URL an toàn | Scheme hoặc origin vẫn có thể không được phép | URL validation trước, HTML attribute escaping khi xuất |
| Nối chuỗi để tạo query | `&`, `=`, `#` có thể thay đổi cấu trúc | `URL` và `URLSearchParams` |
| Dùng wildcard subdomain không kiểm soát | Subdomain tenant hoặc bị chiếm quyền có thể được chấp nhận | Allowlist origin cụ thể hoặc quản lý ownership chặt |
| Chỉ dựa vào `state` hoặc PKCE cho OAuth | Không xác minh callback destination | Đăng ký và so khớp redirect URI chính xác |

## 12. Kiểm thử open redirect và link generation

Kiểm thử nên bao phủ cả giá trị được chấp nhận lẫn giá trị phải từ chối. Đừng chỉ kiểm tra status code; xác minh header `Location`, URL cuối cùng sau parse và hành vi của trình duyệt.

Các trường hợp nên có:

- Path nội bộ hợp lệ như `/dashboard` và `/account/orders`.
- URL tuyệt đối ngoài origin, protocol-relative `//attacker.invalid/path` và URL có scheme không được phép.
- URL có userinfo như `https://trusted.example@attacker.invalid/`.
- Host giả mạo như `trusted.example.invalid`, `trusted.invalid.attacker.invalid` và hostname có dấu chấm cuối.
- Port khác port đã allowlist, scheme HTTP thay cho HTTPS và port mặc định được biểu diễn tường minh.
- Backslash, percent encoding, dấu chấm `.`/`..`, query key lặp và ký tự điều khiển.
- URL tương đối khi base origin thay đổi giữa local, staging và production.
- Host header hoặc forwarded header bị thay đổi khi tạo link email/reset password.
- OAuth callback có redirect URI không đăng ký, wildcard và sai scheme.
- Link mở tab mới phải có `rel` theo chính sách và label phải hiển thị đúng như text.

Với mỗi ca, xác nhận server không trả `Location` ngoài allowlist, không phản chiếu input vào HTML raw, không rò rỉ token trong query/log và không chuyển hướng qua nhiều hop để thoát khỏi chính sách.

## 13. Checklist triển khai

- [ ] Ưu tiên route key hoặc mã đích ánh xạ sang route cố định do server kiểm soát.
- [ ] Nếu nhận local path, chỉ chấp nhận dạng tương đối cùng origin; từ chối absolute URL, `//`, backslash và control characters.
- [ ] Parse URL bằng API chuẩn; không dùng regex, prefix hoặc substring để xác định host.
- [ ] Với external redirect, allowlist origin chính xác gồm scheme, hostname và port.
- [ ] Canonicalize hostname/port theo cùng quy tắc với parser và thành phần sử dụng.
- [ ] Từ chối userinfo và scheme không cần thiết.
- [ ] Không lấy base origin từ Host, Referer hoặc forwarded header chưa xác thực.
- [ ] Dùng `URL`/`URLSearchParams` và encode riêng path segment khi tạo link.
- [ ] Kiểm tra URL trước khi gán `href`; dùng text node cho link label và auto-escaping cho HTML attribute.
- [ ] Đặt `rel="noopener noreferrer"` khi mở tab mới theo chính sách.
- [ ] Dùng redirect URI đăng ký chính xác trong OAuth/OIDC; kết hợp `state` và PKCE theo giao thức.
- [ ] Kiểm thử bypass qua userinfo, subdomain giả, protocol-relative URL, port, encoding, backslash và header giả mạo.
- [ ] Log quyết định allow/deny và route key; không ghi credential hoặc token trong URL.

Link generation an toàn bắt đầu từ việc để ứng dụng kiểm soát cấu trúc URL và đích đến. Với điều hướng nội bộ, ưu tiên route key hoặc local path đã xác minh cùng origin; với website ngoài, dùng allowlist origin chính xác. Sau đó tạo URL bằng API cấu trúc và xuất nó bằng DOM/template an toàn. Cách làm này giữ dữ liệu URL tách khỏi cú pháp và ngăn một tham số tiện ích trở thành đường chuyển hướng ngoài dự kiến.
