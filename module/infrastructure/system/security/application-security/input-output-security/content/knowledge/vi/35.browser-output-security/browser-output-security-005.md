# Referrer và source map có thể lộ dữ liệu

Browser gửi nhiều metadata khi tải trang, điều hướng hoặc lấy tài nguyên. Hai nguồn rò rỉ thường bị bỏ qua là **referrer** và **source map**. Referrer có thể cho website đích hoặc dịch vụ bên thứ ba biết trang nào đã dẫn người dùng tới request hiện tại; nếu URL nguồn chứa query parameter nhạy cảm, một phần thông tin đó có thể bị truyền ra ngoài. Source map giúp debug JavaScript đã bundle/minify, nhưng file map được public có thể tiết lộ mã nguồn gốc, cấu trúc dự án, tên file, comment và thông tin nội bộ mà nhóm phát triển không định công khai.

**Referrer và source map có thể lộ dữ liệu** là vấn đề cần xử lý ở cả thiết kế URL, HTTP response headers, frontend build và quy trình release. Hãy chọn `Referrer-Policy` phù hợp, tránh đặt bí mật trong URL, kiểm soát từng request đi tới origin bên ngoài và quản lý source map như artifact nội bộ. Không dựa vào việc JavaScript đã minify hoặc file `.map` không được liên kết trực tiếp để kết luận nội dung đã được bảo vệ.

## 1. Referrer là gì và dữ liệu nào có thể bị gửi?

Khi browser thực hiện navigation hoặc request tài nguyên, nó có thể gửi HTTP request header `Referer` để cho biết URL của tài liệu đã khởi tạo request. Tên header được viết là `Referer` theo lịch sử của HTTP; chính sách kiểm soát được gọi là `Referrer-Policy`.

Referrer có thể xuất hiện trong:

- Request điều hướng từ trang này sang trang khác.
- Request tải ảnh, script, stylesheet, font hoặc tài nguyên khác.
- Request `fetch()`/XHR cross-origin hoặc same-origin, tùy policy và API.
- Một số request được tạo bởi link, form hoặc nội dung nhúng.
- `document.referrer` trong tài liệu đích, phản ánh referrer mà browser cung cấp cho trang đó.

Giá trị referrer thường là URL của document nguồn, nhưng browser loại bỏ userinfo và fragment trước khi gửi. Fragment bắt đầu bằng `#` không được gửi trong `Referer`; tuy nhiên path và query string có thể được gửi tùy policy. Vì vậy, URL như `/reset?token=...` hoặc `/account?email=...` có thể làm lộ dữ liệu nếu request tiếp theo gửi full URL làm referrer.

### 1.1. Referrer có thể tới đâu?

Referrer không chỉ được gửi về server của ứng dụng. Khi trang tải ảnh, script, analytics, font hoặc link từ một domain khác, browser có thể gửi referrer tới domain đó. Bên nhận có thể ghi URL nguồn vào access log, analytics hoặc hệ thống quan sát của họ.

Ví dụ, một trang nội bộ có URL:

```text
https://app.example.test/invite/accept?invite_token=SECRET_VALUE
```

Nếu trang tải tài nguyên từ `https://analytics.vendor.test`, một policy cho phép gửi full URL cross-origin có thể khiến query string xuất hiện trong `Referer` của request tới vendor. Dù fragment không được gửi, query parameter vẫn có thể bị lộ.

### 1.2. Không đặt bí mật trong URL

Biện pháp quan trọng nhất là không dùng URL để mang password, access token, session secret, reset token có quyền cao hoặc dữ liệu cá nhân không cần thiết. URL có thể xuất hiện trong browser history, bookmark, screenshot, analytics, server log, proxy log và referrer.

Với luồng reset hoặc xác minh tài khoản, nếu token phải nằm trong URL để người dùng mở link, hãy thiết kế token dùng một lần, thời hạn ngắn, giới hạn audience/action, không cấp quyền rộng và đổi token thành trạng thái server-side ngay khi được xác minh. Sau khi xử lý, chuyển người dùng tới URL sạch không còn token, đồng thời đặt policy referrer nghiêm ngặt trên trang nhạy cảm.

## 2. `Referrer-Policy` điều khiển việc gửi referrer

`Referrer-Policy` xác định mức thông tin URL nguồn mà browser được phép gửi trong các request được khởi tạo từ document. Server có thể đặt policy bằng HTTP response header; HTML cũng có thể đặt bằng thẻ `meta` hoặc thuộc tính `referrerpolicy` trên một số element/API.

Các policy phổ biến:

| Policy | Cùng origin | Cross-origin | HTTPS xuống HTTP |
|---|---|---|---|
| `no-referrer` | Không gửi | Không gửi | Không gửi |
| `same-origin` | Gửi full URL (không gồm fragment/userinfo) | Không gửi | Không gửi |
| `origin` | Chỉ gửi origin | Chỉ gửi origin | Vẫn gửi origin |
| `strict-origin` | Chỉ gửi origin | Chỉ gửi origin | Không gửi |
| `origin-when-cross-origin` | Gửi full URL | Chỉ gửi origin | Chỉ gửi origin |
| `strict-origin-when-cross-origin` | Gửi full URL | Chỉ gửi origin | Không gửi |
| `no-referrer-when-downgrade` | Gửi full URL | Gửi full URL | Không gửi |
| `unsafe-url` | Gửi full URL | Gửi full URL | Gửi full URL |

Trong các browser hiện đại, `strict-origin-when-cross-origin` là default phổ biến nếu website không đặt policy khác. Tuy nhiên, không nên dựa vào default ngầm định: browser, embedded webview, request context và cấu hình có thể khác nhau. Hãy đặt policy tường minh theo yêu cầu riêng tư của ứng dụng.

### 2.1. Chọn policy theo mức độ nhạy cảm

- `no-referrer`: phù hợp khi không cần thông tin trang nguồn ở bất kỳ request nào.
- `same-origin`: giữ referrer chi tiết trong nội bộ origin nhưng không gửi sang origin khác.
- `strict-origin-when-cross-origin`: giữ full URL cho request cùng origin, chỉ gửi origin khi đi cross-origin và không gửi khi downgrade HTTPS xuống HTTP. Đây là lựa chọn cân bằng thường dùng.
- `strict-origin`: chỉ gửi origin, kể cả cùng origin; hữu ích khi không muốn lộ path/query ngay cả trong nội bộ.
- Tránh `unsafe-url` cho ứng dụng có URL chứa identifier hoặc query nhạy cảm vì nó có thể gửi full URL tới origin khác và cả khi downgrade.

Nếu ứng dụng có trang chứa token trong query, trang quản trị, dữ liệu cá nhân hoặc URL có search term nhạy cảm, hãy cân nhắc `no-referrer` hoặc `same-origin` ở những route đó, đồng thời loại bỏ bí mật khỏi URL.

### 2.2. Đặt policy bằng HTTP response header

Đặt policy ở server/CDN thường dễ quản lý và áp dụng nhất quán cho document:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Với trang nhạy cảm cần tránh gửi referrer:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
```

`Cache-Control: no-store` là ví dụ cho response có nội dung nhạy cảm; nó không thay thế `Referrer-Policy` và cũng không xóa dữ liệu đã lưu ở nơi khác. Cấu hình header tại reverse proxy, web server hoặc framework response middleware để mọi đường trả HTML đều áp dụng, bao gồm response lỗi hoặc redirect nếu phù hợp.

### 2.3. Đặt policy bằng HTML meta

Nếu không thể cấu hình response header, có thể đặt trong phần `head` của document trước các element tải tài nguyên:

```html
<meta name="referrer" content="strict-origin-when-cross-origin">
```

HTTP response header thường là nơi quản lý chính sách tốt hơn vì browser nhận được trước khi parse HTML. Không để một script bên thứ ba hoặc markup đến muộn quyết định policy cho toàn trang.

### 2.4. Ghi đè cho từng link hoặc request

Một số element hỗ trợ thuộc tính `referrerpolicy`; ví dụ:

```html
<a href="https://partner.example.test/help"
   referrerpolicy="no-referrer">
  Mở tài liệu đối tác
</a>
```

Với Fetch API:

```ts
const response = await fetch('https://api.partner.example.test/status', {
  method: 'GET',
  referrerPolicy: 'no-referrer'
});
```

Giá trị thuộc tính/API chỉ áp dụng cho request tương ứng. Nó không thay thế policy tổng thể cho các request khác do document khởi tạo. Kiểm tra browser support và hành vi của element/API cụ thể trước khi dựa vào override.

### 2.5. `rel="noreferrer"` cho liên kết

Nếu một liên kết không cần gửi referrer, có thể dùng:

```html
<a href="https://external.example.test/" rel="noreferrer">
  Mở website bên ngoài
</a>
```

`noreferrer` yêu cầu browser không gửi referrer cho navigation đó. Khi mở liên kết trong tab mới, cũng cần đánh giá hành vi opener; browser hiện đại có bảo vệ `noopener` cho nhiều trường hợp `target="_blank"`, nhưng có thể khai báo rõ `rel="noopener noreferrer"` để thể hiện ý định tương thích.

## 3. Referrer, redirect và third-party resource

Policy của trang nguồn ảnh hưởng đến referrer được gửi trong các request do trang đó khởi tạo. Vì vậy, kiểm tra không chỉ link điều hướng mà còn tài nguyên bên thứ ba.

### 3.1. Analytics, pixel và script bên ngoài

Các script analytics, advertising pixel, font, image beacon hoặc widget bên thứ ba có thể nhận referrer. Nếu chúng chạy trên trang có path/query nhạy cảm, URL có thể bị truyền tới nhà cung cấp. Rà soát danh sách third-party origin, xác định tài nguyên nào thực sự cần và áp dụng policy đủ chặt.

Không giả định script bên thứ ba chỉ nhận dữ liệu qua API JavaScript của nó. Browser có thể gửi request tự động với `Referer`, cookie phù hợp và metadata network khác. CSP có thể giới hạn nguồn tải tài nguyên, nhưng không thay thế việc giảm dữ liệu trong referrer.

### 3.2. Redirect không xóa dữ liệu nhạy cảm tự động

Redirect từ URL chứa token sang URL sạch có thể giảm thời gian token hiện diện trong thanh địa chỉ, nhưng request ban đầu, log, browser history hoặc hệ thống quan sát có thể đã ghi nhận URL cũ. Nếu response redirect hoặc trang trung gian tải tài nguyên, cần kiểm soát referrer policy ở từng bước.

Thiết kế tốt hơn là xác minh token ngay tại endpoint, vô hiệu hóa token sau khi dùng, tạo session/state an toàn và chuyển sang URL không còn secret. Không dựa vào một redirect đơn lẻ để làm sạch mọi nơi đã ghi nhận URL.

### 3.3. Referrer không phải CSRF token

Header `Referer` và `Origin` có thể được dùng như tín hiệu trong một số kiểm tra request, nhưng không phải bí mật xác thực. Client không phải browser có thể tự tạo header; proxy có thể loại bỏ; privacy policy có thể rút gọn hoặc không gửi. Không dùng `Referer` làm bằng chứng duy nhất cho authentication, authorization hoặc chống CSRF.

## 4. Source map là gì?

Frontend build thường gộp, transpile, tree-shake và minify JavaScript/CSS để trình duyệt tải nhanh hơn. Source map là file metadata ánh xạ vị trí trong file đã build về file nguồn và vị trí tương ứng, giúp debugger hiển thị mã gốc khi chạy production bundle.

JavaScript bundle có thể chứa chỉ thị trỏ tới source map:

```js
//# sourceMappingURL=app.8f31c2.js.map
```

File `.map` thường là JSON có các trường như `version`, `file`, `sourceRoot`, `sources`, `names` và `mappings`; tùy build tool, nó có thể có `sourcesContent` chứa nội dung file nguồn gốc.

### 4.1. Source map có thể tiết lộ gì?

Source map được public có thể làm lộ:

- Mã nguồn gốc trước khi minify/transpile, gồm tên hàm, tên biến và cấu trúc module.
- Comment nội bộ, TODO, feature flag, endpoint hoặc logic nghiệp vụ chưa muốn công khai.
- Đường dẫn thư mục, tên repository, tên package và cấu trúc workspace từ `sources`/`sourceRoot`.
- Nội dung file nguồn khi `sourcesContent` được nhúng.
- Tên symbol hoặc metadata giúp attacker hiểu cách ứng dụng hoạt động và xác định điểm yếu.

Source map không tự tạo ra secret nếu bundle không có secret; nhưng nếu source code hoặc bundle đã chứa API key, token hoặc credential, dữ liệu đó vốn đã có thể bị lấy từ client artifact. Không xem việc ẩn `.map` là cách bảo vệ secret trong frontend.

### 4.2. `sourcesContent` và đường dẫn source

`sourcesContent` có thể chứa nội dung gốc của từng source file. Nếu field này có mặt trong map công khai, người truy cập có thể đọc source mà không cần repository. Ngay cả khi `sourcesContent` không có, `sources` và `mappings` vẫn tiết lộ tên file, cấu trúc module và vị trí mã.

Đường dẫn trong source map có thể chứa tên user, đường dẫn máy build, tên project hoặc cấu trúc monorepo. Dùng build path ổn định, tương đối và không chứa thông tin cá nhân hoặc đường dẫn tuyệt đối của máy developer. Đây là giảm rò rỉ metadata; nó không thay thế việc giữ source map ở nơi riêng tư.

### 4.3. Minification không phải kiểm soát bảo mật

Minify/obfuscate làm mã khó đọc hơn nhưng không ngăn người dùng tải và phân tích JavaScript. Mọi logic, endpoint, public configuration và dữ liệu trong bundle phải được xem là công khai. Authorization và kiểm tra quyền phải ở server.

Nếu source map bị public, attacker có thể khôi phục source dễ hơn. Tuy nhiên, ngay cả khi không có source map, bundle vẫn có thể được reverse engineer. Không đặt private key, client secret, database credential hoặc dữ liệu mà người dùng không được phép xem trong frontend code.

## 5. Quản lý source map trong production

Source map rất hữu ích cho debugging và error monitoring, vì vậy không nhất thiết phải xóa khỏi toàn bộ quy trình. Cách an toàn là tạo map trong build pipeline, upload tới hệ thống observability có kiểm soát truy cập và không publish map như static asset công khai nếu không có lý do sản phẩm.

### 5.1. Upload riêng cho error monitoring

Một quy trình thường dùng:

1. Build bundle và source map từ cùng một commit/build ID.
2. Upload map lên error monitoring hoặc artifact store riêng qua pipeline có xác thực.
3. Gắn release/version/debug ID để hệ thống map stack trace đúng bundle.
4. Không copy `.map` vào thư mục public deploy hoặc CDN public.
5. Giữ quyền truy cập theo vai trò, audit việc tải và đặt retention phù hợp.
6. Kiểm thử production bundle và CDN để bảo đảm map không thể tải ẩn danh.

Nếu cần hỗ trợ debug production, hệ thống monitoring có thể symbolicate stack trace bằng map đã upload riêng. Người dùng browser không cần quyền tải source map để ứng dụng chạy bình thường.

### 5.2. Hidden source map không đồng nghĩa private source map

Một số build tool có chế độ hidden source map: file `.map` vẫn được tạo nhưng bundle không có comment `sourceMappingURL` trỏ tới nó. Điều này chỉ loại bỏ liên kết tự động trong bundle; nếu file `.map` vẫn được copy lên public directory hoặc CDN, người khác có thể truy cập khi biết hoặc đoán URL.

Do đó, kiểm soát cả hai việc:

- Bundle không chứa `sourceMappingURL` public nếu policy yêu cầu ẩn map.
- Deploy artifact không chứa file `.map` trong public origin/CDN.

Không dựa vào URL khó đoán, tên hash hoặc robots.txt để bảo vệ file map. Nếu source map đã public, hãy coi đó là disclosure và xử lý theo quy trình incident phù hợp.

### 5.3. Nếu bắt buộc public source map

Một số sản phẩm chủ động public source map để hỗ trợ cộng đồng hoặc debug. Khi đó:

- Review source map như một phần của public release.
- Loại `sourcesContent` nếu không muốn phân phối source đầy đủ, nhưng hiểu rằng mappings/paths vẫn tiết lộ metadata.
- Không để source map chứa secret, private endpoint hoặc comment nội bộ.
- Dùng `sources` path ổn định, không chứa tên user, máy build hoặc đường dẫn nhạy cảm.
- Đảm bảo mã nguồn được public thực sự được phép công khai và không có license/IP restriction.

Tắt `sourcesContent` không làm source map vô hại; mapping vẫn có thể hỗ trợ khôi phục cấu trúc mã. Hãy ra quyết định public dựa trên threat model và yêu cầu sản phẩm.

## 6. Kiểm soát trong build và deploy pipeline

Quản lý source map phải được thực thi tự động, không chỉ dựa vào checklist release thủ công.

### 6.1. Tách artifact public và private

Tạo hai nhóm artifact:

| Artifact | Nơi lưu | Quyền truy cập |
|---|---|---|
| HTML/CSS/JS public | CDN hoặc static web origin | Người dùng ứng dụng |
| Source map production | Error monitoring hoặc private artifact store | Developer/SRE có quyền |
| Source archive/repository | Source control/build artifact store | Nhóm được cấp quyền theo vai trò |
| Build manifest/SBOM | Hệ thống release/security tooling | Nhóm vận hành và bảo mật theo policy |

Đừng để bước deploy đồng bộ toàn bộ thư mục build sang public bucket nếu thư mục đó chứa `.map`, debug dump hoặc file metadata nội bộ. Dùng allowlist artifact được phép publish.

### 6.2. Kiểm tra `sourceMappingURL` và file map

Trong CI/CD, kiểm tra:

- Bundle public có comment `sourceMappingURL` hay không.
- Các file `.map` có nằm trong thư mục hoặc manifest public hay không.
- CDN/origin có trả file `.map` cho request ẩn danh hay không.
- Source map có `sourcesContent` và nội dung có được phép phân phối không.
- `sources`/`sourceRoot` có chứa absolute path, username, hostname hoặc tên project nội bộ không.
- Bundle và source map có cùng commit/release ID để tránh symbolicate sai.

Một kiểm tra filesystem chỉ chứng minh artifact ở build directory; cần kiểm thử URL trên deployment thực tế vì CDN có thể giữ file cũ hoặc origin có quy tắc rewrite riêng.

### 6.3. Không để secret trong frontend artifact

Các biến môi trường có prefix public của framework thường được thay thế vào bundle tại build time. Bất kỳ giá trị nào được nhúng vào HTML/JS/CSS hoặc source map đều có thể bị người dùng tải xuống. Tên biến `SECRET`, `PRIVATE` hoặc `INTERNAL` không tạo bảo vệ nếu pipeline vẫn đưa giá trị vào client bundle.

Giữ secret ở server-side configuration/secret manager. Frontend chỉ nhận public configuration tối thiểu như public API base URL hoặc public analytics ID theo đúng thiết kế. Nếu lỡ publish secret, cần rotate/revoke; xóa source map không thu hồi secret đã bị lộ.

## 7. Kết hợp Referrer-Policy với CSP và các header khác

`Referrer-Policy` xử lý dữ liệu URL được gửi trong referrer. Content Security Policy (CSP) kiểm soát nguồn script, style, image, connect và các tài nguyên khác. Hai cơ chế bổ sung cho nhau:

- `Referrer-Policy` giới hạn thông tin nguồn gửi trong header `Referer`.
- CSP `script-src`, `img-src`, `connect-src` và directive liên quan giới hạn nơi browser có thể tải/gửi request.
- `Cache-Control` giúp kiểm soát cache nội dung nhạy cảm nhưng không xóa referrer đã gửi.
- `Permissions-Policy` và các header khác giải quyết capability riêng, không thay thế referrer policy.

Ví dụ response header có thể bao gồm:

```http
Referrer-Policy: strict-origin-when-cross-origin
Content-Security-Policy: default-src 'self'; script-src 'self'; img-src 'self' data:; connect-src 'self' https://api.example.test
X-Content-Type-Options: nosniff
```

Đây chỉ là ví dụ baseline; CSP thực tế phải phù hợp tài nguyên ứng dụng, nonce/hash và các integration cần thiết. Không sao chép policy này mà chưa kiểm tra các script, API và asset đang dùng.

## 8. Kiểm thử rò rỉ referrer và source map

Kiểm thử cần bao phủ cả request browser và artifact đã triển khai. Một unit test cho header không đủ để chứng minh browser không gửi URL nhạy cảm.

### 8.1. Referrer test matrix

| Tình huống | Policy/điều kiện | Kết quả mong đợi |
|---|---|---|
| Same-origin navigation | `strict-origin-when-cross-origin` | Referrer có full URL nguồn, không có fragment/userinfo |
| Cross-origin navigation | `strict-origin-when-cross-origin` | Chỉ gửi origin, không gửi path/query |
| HTTPS xuống HTTP | `strict-origin-when-cross-origin` | Không gửi referrer |
| Trang nhạy cảm | `no-referrer` | Không có `Referer` trên request phát sinh |
| Link riêng lẻ | `rel="noreferrer"` | Navigation đó không gửi referrer |
| Fetch riêng lẻ | `referrerPolicy: 'no-referrer'` | Request fetch không gửi referrer |
| Third-party asset | Trang có query nhạy cảm | Vendor không nhận full path/query theo policy |
| Redirect chain | URL ban đầu có token | Token không xuất hiện ở request tiếp theo; token đã được xử lý/thu hồi |

Trong browser automation, tạo trang nguồn có path/query thử nghiệm, request tới origin khác do test server kiểm soát và kiểm tra header `Referer` tại server nhận. Không dùng token thật hoặc dữ liệu cá nhân trong test.

### 8.2. Source map test matrix

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Tìm `sourceMappingURL` trong public JS | Không có nếu production policy yêu cầu hidden map |
| Liệt kê public deploy artifacts | Không có `.map` nếu map phải private |
| Request trực tiếp URL `.map` trên CDN/origin | Không truy cập được khi không có quyền |
| Kiểm tra `sourcesContent` | Không chứa source không được phép public |
| Kiểm tra `sources` và `sourceRoot` | Không lộ absolute path, username hoặc workspace nội bộ |
| Secret scanning bundle và map | Không có credential/private key/token; secret lỡ publish phải rotate |
| Error monitoring symbolication | Stack trace map đúng release/build ID bằng map private |
| Cache/CDN | Không còn map cũ public sau deploy hoặc purge |

### 8.3. Ví dụ kiểm tra source map trong CI

Pseudocode shell:

```sh
# Kiểm tra bundle public không tham chiếu source map.
if grep -R -n 'sourceMappingURL=' dist/assets; then
  echo 'Unexpected sourceMappingURL in public assets' >&2
  exit 1
fi

# Kiểm tra public deploy directory không chứa source map.
if find dist/public -type f -name '*.map' | grep -q .; then
  echo 'Source maps must not be deployed publicly' >&2
  exit 1
fi
```

Đường dẫn `dist/assets` và `dist/public` là ví dụ, cần thay bằng output thực của build. Nếu policy cho phép public map, thay kiểm tra cấm bằng review/secret scan nội dung map. Bổ sung smoke test HTTP tới CDN sau deploy để phát hiện artifact cũ hoặc quy tắc routing khiến map vẫn truy cập được.

## 9. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng `unsafe-url` toàn site | Full URL có thể tới origin bên ngoài và downgrade | Chọn policy chặt như `strict-origin-when-cross-origin` hoặc `no-referrer` theo route |
| Đặt token trong query string | Token có thể vào history, log và referrer | Dùng luồng token dùng một lần, ngắn hạn; làm sạch URL sau xác minh |
| Chỉ dựa vào browser default | Policy có thể khác giữa môi trường/browser | Đặt `Referrer-Policy` tường minh |
| Nghĩ fragment được gửi trong Referer | Đánh giá sai dữ liệu có thể rò rỉ | Nhớ browser loại fragment/userinfo; vẫn bảo vệ query/path |
| Chỉ ẩn comment `sourceMappingURL` | File `.map` vẫn có thể public bằng URL trực tiếp | Không deploy map vào public origin/CDN |
| Tắt `sourcesContent` rồi xem map là an toàn | Mapping và source path vẫn tiết lộ metadata | Giữ map private hoặc review kỹ nếu public |
| Minify để bảo vệ mã nguồn | Bundle vẫn có thể reverse engineer | Không đặt secret hoặc logic authorization ở client |
| Upload map lên error monitoring nhưng public deploy vẫn chứa map | Người dùng có thể tải map từ CDN | Tách artifact và kiểm tra deployment |
| Chỉ kiểm tra build folder | CDN có thể còn file map cũ | Smoke test URL sau deploy và purge cache |
| Không rotate secret sau disclosure | Credential đã lộ vẫn có thể dùng | Revoke/rotate và điều tra phạm vi truy cập |

## 10. Checklist triển khai

- [ ] Không đặt password, token, session secret hoặc dữ liệu cá nhân nhạy cảm trong URL.
- [ ] Đặt `Referrer-Policy` tường minh ở HTTP response header.
- [ ] Chọn policy theo route; cân nhắc `no-referrer` hoặc `same-origin` cho trang nhạy cảm.
- [ ] Không dùng `unsafe-url` nếu không có nhu cầu đã đánh giá.
- [ ] Kiểm soát referrer cho link và Fetch request riêng lẻ khi cần.
- [ ] Rà soát third-party scripts, analytics, pixels, fonts và resource requests.
- [ ] Không dùng `Referer` làm credential hoặc bằng chứng authorization/CSRF duy nhất.
- [ ] Tạo source map trong build nhưng lưu ở private artifact store/error monitoring nếu không định public.
- [ ] Không deploy `.map` vào public origin/CDN; hidden source map chỉ là một phần của kiểm soát.
- [ ] Kiểm tra `sourceMappingURL`, `sourcesContent`, `sources` và `sourceRoot`.
- [ ] Không đưa secret vào frontend bundle; rotate/revoke nếu đã publish.
- [ ] Giới hạn quyền truy cập, audit và retention của source map private.
- [ ] CI kiểm tra artifact và smoke test URL `.map` sau deploy.
- [ ] Browser test xác minh referrer thực tế với same-origin, cross-origin, downgrade và redirect.
- [ ] Kết hợp CSP, cache policy và kiểm soát build/deploy theo threat model.

Referrer và source map là hai đường rò rỉ khác nhau: referrer có thể truyền path/query của URL nguồn qua request browser, còn source map có thể công khai mã nguồn và metadata build. Hãy giảm dữ liệu nhạy cảm trong URL, đặt `Referrer-Policy` phù hợp, rà soát third-party requests và giữ source map production ở nơi riêng tư có kiểm soát. Minification, hidden `sourceMappingURL` hoặc việc xóa một file khỏi thư mục build chưa đủ; cần kiểm tra artifact và URL thực tế sau deploy.
