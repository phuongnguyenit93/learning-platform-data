# Kiểm thử route client và bundle production

Ứng dụng web dạng SPA thường điều hướng giữa các màn hình bằng client-side router. Khi người dùng mở một URL trực tiếp, tải lại trang hoặc theo một liên kết sâu, web server phải trả đúng ứng dụng và router phải xử lý đúng route. Cùng lúc đó, mã JavaScript, CSS và asset được build thành bundle production rồi gửi tới trình duyệt. Các route và bundle này là một phần của bề mặt bảo mật: chúng có thể nhận dữ liệu không tin cậy từ path, query, fragment, cấu hình công khai và API; đồng thời có thể vô tình để lộ mã nguồn, khóa bí mật hoặc thông tin nội bộ.

Kiểm thử trên môi trường development chưa đủ. Dev server thường có route fallback, source map, lỗi chi tiết và cấu hình khác production. Bundle production có thể được minify, chia chunk, tải lazy hoặc phục vụ từ CDN với base path và cache khác. Cần kiểm tra chính artifact sẽ được phát hành, cách server phục vụ route và hành vi thực tế của trình duyệt.

Bài học này thuộc phạm vi DOM security và kiểm soát dữ liệu đầu vào/đầu ra. Mục tiêu là kiểm thử client route, direct navigation, quyền truy cập, URL parameters, các sink DOM và bundle production để phát hiện injection, rò rỉ thông tin và cấu hình triển khai không an toàn.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Phân biệt client-side route matching với kiểm soát truy cập ở server.
- Kiểm thử direct navigation, reload, route không tồn tại và route có tham số.
- Xác thực path parameter, query parameter và redirect target trước khi sử dụng.
- Đảm bảo dữ liệu route không đi vào dangerous DOM sink.
- Kiểm tra route fallback không làm lộ file hoặc trả nhầm HTML cho API.
- Kiểm thử bundle production, dynamic chunk, asset path và cấu hình môi trường.
- Phát hiện secret, source map và thông tin debug bị đóng gói hoặc phát hành ngoài ý muốn.
- Kiểm tra CSP, security headers, MIME type, cache và tính toàn vẹn asset.
- Tạo smoke test và security test chạy trên artifact production trong CI/CD.

## 1. Client-side route là gì và ranh giới bảo mật nằm ở đâu

Trong SPA, router chạy trong trình duyệt và ánh xạ URL thành component hoặc view. Ví dụ:

| URL | Route | Dữ liệu cần kiểm tra |
|---|---|---|
| /profile | Trang hồ sơ | Danh tính hiện tại |
| /orders/12345 | Chi tiết đơn hàng | orderId và quyền đọc đơn |
| /search?q=security | Kết quả tìm kiếm | Query string |
| /admin/users | Trang quản trị | Vai trò và quyền quản trị |
| /invite/AbC123 | Chấp nhận lời mời | Token/identifier và trạng thái lời mời |

Router giúp điều hướng và hiển thị đúng giao diện. Route guard ở client có thể ẩn trang hoặc chuyển người dùng tới màn hình đăng nhập, nhưng không phải ranh giới authorization đáng tin cậy. Người dùng có thể gọi API trực tiếp, sửa JavaScript, thay state hoặc bỏ qua component guard.

Quy tắc:

- Client route guard phục vụ trải nghiệm và giảm điều hướng sai.
- Server/API phải kiểm tra authentication và authorization cho mọi thao tác dữ liệu.
- Server không được dựa vào việc route quản trị bị ẩn trên client.
- ID hợp lệ trong path không chứng minh caller có quyền truy cập tài nguyên.
- Không gửi dữ liệu nhạy cảm xuống bundle với giả định route guard sẽ che giấu nó.

### 1.1 Ví dụ route guard không đủ

Một route client có thể kiểm tra vai trò trước khi render:

~~~ts
function AdminRoute() {
  const user = useCurrentUser();

  if (!user) return <Navigate to="/login" replace />;
  if (!user.roles.includes("admin")) return <Navigate to="/forbidden" replace />;

  return <AdminDashboard />;
}
~~~

Đây là kiểm soát giao diện. Endpoint lấy danh sách người dùng vẫn phải kiểm tra quyền ở server:

~~~ts
app.get("/api/admin/users", requireAuthenticatedUser, requireAdmin, listUsers);
~~~

Nếu API chỉ tin client route guard, người dùng có thể gọi endpoint bằng HTTP client mà không cần mở trang quản trị.

## 2. Kiểm thử direct navigation và reload

Một SPA có thể hoạt động khi điều hướng bằng link nội bộ nhưng thất bại khi người dùng dán URL vào thanh địa chỉ hoặc reload ở route con. Cần kiểm tra cả hai đường đi.

Với route hợp lệ:

1. Mở trực tiếp URL route con trong tab mới.
2. Reload khi đang ở route con.
3. Mở link từ email hoặc ứng dụng khác.
4. Điều hướng tới route bằng client router.
5. Quay lại và tiến tới bằng browser history.
6. Mở URL có query string hoặc fragment.
7. Kiểm tra khi session hết hạn hoặc người dùng đã đăng xuất.

Web server phục vụ SPA thường cần fallback tới entry document cho các route frontend đã biết. Tuy nhiên, fallback phải được cấu hình có kiểm soát:

- Route frontend hợp lệ có thể trả index.html để router xử lý.
- API path phải trả response API, không trả index.html.
- Asset path không tồn tại phải trả 404, không trả HTML của SPA với status 200.
- File nhạy cảm hoặc đường dẫn ngoài vùng public không được phục vụ.
- Request có method không phù hợp không được biến thành trang ứng dụng một cách âm thầm.

Nếu mọi URL đều fallback về index.html, lỗi asset hoặc API có thể bị che giấu. Client nhận HTML ở nơi mong đợi JSON hoặc JavaScript, khiến lỗi khó phát hiện và tạo khác biệt giữa môi trường.

### 2.1 Bảng kiểm tra fallback

| Request | Kết quả mong đợi |
|---|---|
| GET /profile | Trả entry document cho SPA |
| GET /orders/12345 | Trả entry document, router xử lý route |
| GET /assets/app.hash.js | Trả JavaScript đúng MIME type |
| GET /assets/missing.js | 404, không trả index.html |
| GET /api/orders/12345 | Trả JSON/API status, không fallback HTML |
| GET /unknown-frontend-route | Trang 404 của ứng dụng hoặc status phù hợp theo kiến trúc |
| POST /profile | Không tự động trả entry document như thể thao tác thành công |
| GET /.env hoặc /server-config | Không được phục vụ file nội bộ |

Thiết kế status code và fallback tùy hosting stack, nhưng phải phân biệt rõ route frontend, API và static asset.

## 3. Kiểm thử route không tồn tại và lỗi định tuyến

Route không tồn tại cần có hành vi xác định. Không nên hiển thị một component bất kỳ, trả dữ liệu mặc định hoặc tiếp tục dùng tham số route trước đó.

Kiểm thử:

- Path không khớp route nào.
- Path gần giống route hợp lệ.
- Path có dấu gạch chéo kép hoặc dấu chấm.
- Path có ký tự percent-encoded.
- Path có Unicode hoặc ký tự điều khiển.
- Path có segment quá dài.
- Route có tham số thiếu hoặc thừa.
- Route thay đổi khi browser back/forward.

Đảm bảo route 404 không để lộ stack trace, tên component nội bộ, cấu trúc thư mục, biến môi trường hoặc dữ liệu cache của người dùng trước.

Nếu route không tồn tại gọi API để tìm tài nguyên, server phải trả 404/403 theo chính sách và không trả nội dung của tài nguyên khác.

## 4. Xác thực path parameter và query parameter

Mọi tham số trên URL đều có thể do người dùng sửa. Không sử dụng trực tiếp route parameter như ID đã tin cậy.

Ví dụ route có orderId:

~~~ts
const orderId = route.params.orderId;
const order = await api.getOrder(orderId);
~~~

Trước khi gọi API, kiểm tra định dạng và giới hạn:

~~~ts
function parseOrderId(raw: unknown): string {
  if (
    typeof raw !== "string" ||
    !/^[A-Z0-9]{8,20}$/.test(raw)
  ) {
    throw new Error("Invalid order identifier");
  }

  return raw;
}
~~~

Server vẫn cần xác minh caller có quyền đọc đơn hàng. Client validation chủ yếu cải thiện UX và giảm request sai định dạng; không thay thế server validation.

Với query parameter:

- Quy định field nào được phép.
- Giới hạn độ dài và số lượng giá trị.
- Xử lý rõ trường lặp lại, ví dụ nhiều giá trị sort hoặc filter.
- Kiểm tra kiểu, miền giá trị và enum.
- Không dùng query parameter làm tên property, tên hàm hoặc biểu thức tùy ý.
- Không phản chiếu query vào HTML bằng innerHTML.
- Không ghi token hoặc thông tin nhạy cảm vào URL.

### 4.1 Tham số lặp và parser differential

URL có thể chứa cùng một query key nhiều lần:

~~~text
/search?role=user&role=admin
~~~

Một thư viện có thể chọn giá trị đầu, thư viện khác chọn giá trị cuối hoặc trả về mảng. Nếu client và server diễn giải khác nhau, validation ở một phía có thể không khớp hành vi phía kia.

Với tham số nhạy cảm:

- Quy định có cho phép key lặp hay không.
- Dùng API đọc tất cả giá trị và từ chối khi có nhiều hơn số lượng cho phép.
- Đồng bộ cách diễn giải giữa gateway, server và client.
- Không dùng query parameter làm nguồn quyết định quyền hoặc tenant.

## 5. Open redirect qua route và return URL

Một số luồng đăng nhập, thanh toán hoặc xác nhận email có tham số returnTo, next, redirect hoặc continue. Nếu ứng dụng điều hướng tới URL do người dùng kiểm soát mà không kiểm tra, attacker có thể lợi dụng domain đáng tin cậy để chuyển người dùng sang website giả mạo.

Không dùng trực tiếp:

~~~ts
navigate(searchParams.get("returnTo") ?? "/");
~~~

Thay vào đó, giới hạn đích về route nội bộ đã biết:

~~~ts
const allowedDestinations = new Set([
  "/dashboard",
  "/profile",
  "/orders"
]);

function safeReturnPath(raw: string | null): string {
  if (!raw) return "/dashboard";

  const url = new URL(raw, window.location.origin);

  if (url.origin !== window.location.origin) {
    return "/dashboard";
  }

  const allowed = [...allowedDestinations].some(
    (path) => url.pathname === path || url.pathname.startsWith(path + "/")
  );

  return allowed ? url.pathname + url.search + url.hash : "/dashboard";
}
~~~

Đây là ví dụ allowlist route nội bộ. Trong production, cần tránh route prefix match quá rộng, kiểm tra encoded path và các route có side effect. Ưu tiên route name hoặc identifier do ứng dụng định nghĩa thay vì URL tùy ý.

## 6. Route data không được đi vào dangerous DOM sink

Route parameter, query string và fragment thường được dùng trong tiêu đề, breadcrumb, thông báo lỗi hoặc nội dung tìm kiếm. Những giá trị này vẫn không tin cậy.

Ví dụ không an toàn:

~~~ts
const query = new URLSearchParams(location.search).get("q") ?? "";
document.querySelector("#result-title")!.innerHTML =
  "Kết quả cho: " + query;
~~~

Dùng textContent:

~~~ts
const query = new URLSearchParams(location.search).get("q") ?? "";
document.querySelector("#result-title")!.textContent =
  "Kết quả cho: " + query;
~~~

Trong framework, dùng interpolation hoặc text binding mặc định. Không đưa route data vào:

- innerHTML, outerHTML, insertAdjacentHTML hoặc document.write.
- eval, Function hoặc string-based timer.
- Tên event handler.
- CSS string hoặc selector được ghép tùy ý.
- URL resource chưa được kiểm tra.

Nếu route thực sự chứa rich text, xử lý bằng sanitizer HTML có allowlist trước khi dùng sink HTML. Không dùng validation route như một cách sanitize nội dung.

## 7. Kiểm thử quyền truy cập theo route

Tạo ma trận route theo vai trò và trạng thái phiên:

| Trạng thái | Route công khai | Route người dùng | Route quản trị |
|---|---|---|---|
| Chưa đăng nhập | Cho phép | Chuyển login hoặc 401 theo UX | Chuyển login hoặc 401 |
| Người dùng thường | Cho phép | Chỉ tài nguyên được phép | 403 hoặc trang forbidden |
| Quản trị viên | Cho phép | Theo chính sách | Cho phép theo quyền |
| Session hết hạn | Cho phép | Yêu cầu xác thực lại | Yêu cầu xác thực lại |
| Tài khoản bị khóa | Theo chính sách công khai | Từ chối | Từ chối |
| Người dùng tenant A | Cho phép | Không truy cập dữ liệu tenant B | Chỉ theo quyền và phạm vi được cấp |

Kiểm thử cả giao diện và API:

- Route guard có chuyển hướng đúng không?
- API có từ chối truy cập trái quyền không?
- Người dùng có thể sửa ID trong URL để đọc tài nguyên của người khác không?
- Có dữ liệu nhạy cảm được tải trước khi guard chạy không?
- Cache hoặc state có giữ dữ liệu của phiên trước khi đăng xuất không?
- Back button có hiển thị dữ liệu đã cache sau khi quyền bị thu hồi không?

Không chỉ kiểm tra rằng component quản trị không hiển thị. Kiểm tra network request và response để chắc rằng server thực sự từ chối.

## 8. Kiểm thử production build, không chỉ dev server

Development build có thể khác production về:

- Minification và tree shaking.
- Chunk splitting và lazy loading.
- Environment variables được thay thế lúc build.
- Base path và public asset path.
- Source map và debug metadata.
- CSP compatibility.
- Compression và caching.
- Error handling và logging.
- Module preload và dynamic import.

Quy trình kiểm thử nên build đúng mode production, sau đó phục vụ thư mục artifact bằng server có cấu hình gần production. Không chỉ chạy dev server hoặc test component trong môi trường giả lập.

Ví dụ quy trình tổng quát:

~~~sh
npm ci
npm run build
npm run preview
~~~

Lệnh cụ thể phụ thuộc framework và package scripts. CI cần dùng lockfile, phiên bản runtime cố định và biến môi trường của môi trường build đã được quản lý. Không in secret ra log để debug build.

### 8.1 Kiểm tra artifact thực tế

Sau build, kiểm tra:

- Entry HTML tham chiếu đúng asset hashed.
- JavaScript và CSS chunk tồn tại.
- Dynamic import tải đúng đường dẫn.
- Không có asset trả 404.
- MIME type đúng cho JS, CSS, font, image và JSON.
- Base path đúng khi deploy ở subpath hoặc CDN.
- Không có dev server URL hoặc localhost endpoint bị đóng gói.
- Không có debug banner, test account hoặc fixture trong bundle.
- Bundle không chứa secret hoặc private configuration.
- Source map chỉ được phát hành theo chính sách.

Bundle minify hoặc obfuscate không phải cơ chế bảo mật. Mọi dữ liệu gửi tới browser đều có thể được người dùng tải và phân tích.

## 9. Secret và cấu hình công khai trong bundle

Biến môi trường được thay thế vào mã frontend trong quá trình build có thể xuất hiện nguyên văn trong JavaScript bundle. Các framework thường có quy ước prefix để phân biệt biến được phép công khai với biến chỉ dùng ở server. Tên prefix khác nhau theo công cụ; cần kiểm tra tài liệu của bundler đang dùng.

Không đưa vào frontend bundle:

- API private key.
- Database password hoặc connection string.
- Signing secret.
- Token quản trị hoặc service credential.
- Private endpoint có quyền cao.
- Thông tin xác thực của CI/CD.
- Secret dùng để mã hóa hoặc xác minh phía server.

Những giá trị thực sự công khai như public API base URL, public client ID hoặc feature flag không phải secret, nhưng vẫn cần kiểm tra chúng không tiết lộ endpoint nội bộ hoặc thông tin vận hành không cần thiết.

Quy tắc:

- Secret chỉ được đọc và dùng ở server hoặc secret manager.
- Client chỉ nhận dữ liệu tối thiểu cần cho giao diện.
- Không dựa vào minification để che credential.
- Không đưa secret vào source code, build argument hoặc file config được đóng gói.
- Dùng secret scanning trên source và artifact.
- Nếu secret đã xuất hiện trong bundle hoặc source map, xem như đã lộ và thực hiện rotation/revocation.

## 10. Source map và thông tin debug

Source map giúp ánh xạ bundle đã minify về source code ban đầu. Nó hữu ích cho debugging nhưng có thể làm lộ:

- Tên file và cấu trúc thư mục.
- Tên biến, comment và logic nội bộ.
- Đường dẫn repository hoặc build environment.
- Đoạn mã không có trong bundle đã minify.
- Thông tin debug hoặc metadata build.

Source map không nhất thiết chứa secret, nhưng phải được quản lý như artifact có thể tiết lộ mã nguồn.

Các lựa chọn:

- Không phát hành source map công khai nếu không cần.
- Upload source map tới error monitoring riêng với quyền truy cập hạn chế.
- Cấu hình bundler để không tạo sourceMappingURL công khai trong bundle nếu source map được giữ riêng.
- Kiểm tra server/CDN không phục vụ file .map ngoài ý muốn.
- Nếu buộc phải công khai, đánh giá nội dung và loại bỏ metadata nhạy cảm trước.
- Xác định retention và quyền truy cập cho source map đã upload.

Kiểm thử bằng cách request trực tiếp URL source map, tìm sourceMappingURL trong bundle và kiểm tra manifest build. Không chỉ dựa vào việc file .map không xuất hiện trên trang.

## 11. Kiểm tra dynamic chunk và asset path

Ứng dụng có thể chia mã thành nhiều chunk để tải theo route. Một route chỉ hoạt động sau khi người dùng đã tải trang chính chưa đủ chứng minh production bundle đúng.

Kiểm thử:

- Mở trực tiếp route dùng lazy-loaded component.
- Điều hướng tới route lần đầu sau khi đăng nhập.
- Reload ở route lazy.
- Tải lại sau khi deploy phiên bản mới nhưng browser còn cache HTML cũ.
- Kiểm tra chunk path khi app chạy dưới subpath.
- Kiểm tra CDN prefix và asset base URL.
- Mô phỏng chunk 404 hoặc network failure.
- Kiểm tra lỗi tải chunk không làm lộ stack trace hoặc dữ liệu nhạy cảm.

Hash trong tên file giúp cache busting nhưng không tự đảm bảo tính toàn vẹn của toàn bộ triển khai. HTML, manifest và chunk phải được deploy đồng bộ. Dùng quy trình atomic hoặc versioned deployment để tránh HTML mới tham chiếu chunk chưa được phát hành.

### 11.1 Không fallback asset 404 thành HTML

Nếu server SPA fallback trả index.html cho một chunk JS không tồn tại, browser có thể báo lỗi MIME type hoặc lỗi cú pháp khó hiểu. Quan trọng hơn, lỗi deployment bị che giấu.

Static asset route phải trả đúng file hoặc 404. Không dùng fallback frontend cho thư mục assets, source maps hoặc API.

## 12. Kiểm tra security header của production

Route và bundle cần được phục vụ với header phù hợp. Tùy kiến trúc, kiểm tra:

| Header / chính sách | Mục đích |
|---|---|
| Content-Security-Policy | Giới hạn script, style, image, font, connect và các nguồn tài nguyên |
| X-Content-Type-Options: nosniff | Ngăn browser đoán MIME type ngoài khai báo |
| Strict-Transport-Security | Buộc trình duyệt dùng HTTPS sau khi đã thiết lập chính sách phù hợp |
| Referrer-Policy | Giới hạn thông tin referrer gửi sang nguồn khác |
| Permissions-Policy | Giới hạn một số browser feature |
| Cache-Control | Ngăn cache dữ liệu nhạy cảm hoặc kiểm soát cache của asset |
| Cross-Origin-Resource-Policy | Kiểm soát một số cách tài nguyên được tải cross-origin khi phù hợp |

CSP cần phù hợp với framework và cách build. Không thêm unsafe-inline hoặc unsafe-eval chỉ để làm bundle chạy. Dùng nonce hoặc hash theo thiết kế nếu cần inline script/style. Kiểm thử CSP trên production-like host và theo dõi violation report.

Đối với asset tĩnh có tên hash, cache dài hạn immutable thường phù hợp. HTML entry và dữ liệu cá nhân cần cache policy khác. Không cache response chứa thông tin người dùng trong shared cache nếu không có phân tách an toàn.

## 13. Kiểm tra dependency và nội dung bundle

Bundle production chứa code của ứng dụng và dependency. Lỗ hổng có thể đến từ thư viện, plugin hoặc package bị thay đổi.

Trước phát hành:

- Cài dependency theo lockfile và kiểm tra integrity.
- Chạy dependency audit/SCA theo chính sách tổ chức.
- Kiểm tra package mới, package bị bỏ bảo trì và package có quyền build script.
- Tạo SBOM nếu quy trình phát hành yêu cầu.
- Scan artifact để tìm secret, private key, token và endpoint nội bộ.
- Rà soát các API nguy hiểm như eval, Function, innerHTML và document.write trong bundle.
- Xác nhận debug/test code không được đóng gói.
- Kiểm tra license và nguồn artifact theo quy trình dự án.

Tree shaking có thể loại mã không dùng nhưng không phải bảo đảm rằng mọi code nhạy cảm đã biến mất. Không đặt logic authorization hoặc secret ở frontend rồi kỳ vọng bundler xóa nó khỏi bản phát hành.

## 14. Kiểm thử tự động bằng browser

Browser automation giúp kiểm tra hành vi route và asset trong môi trường production-like. Ví dụ Playwright:

~~~ts
import { test, expect } from "@playwright/test";

test("direct navigation to a client route works", async ({ page }) => {
  const response = await page.goto("/orders/ABCD1234");

  expect(response?.status()).toBe(200);
  await expect(page.getByRole("heading", { name: /order/i })).toBeVisible();
});

test("unknown route shows a not-found state", async ({ page }) => {
  await page.goto("/route-that-does-not-exist");

  await expect(page.getByRole("heading", { name: /not found/i })).toBeVisible();
});

test("route query is rendered as text", async ({ page }) => {
  await page.goto("/search?q=%3Cimg%20src%3Dx%20onerror%3Dalert(1)%3E");

  await expect(page.locator("#search-query")).toContainText("<img");
  await expect(page.locator("#search-query img")).toHaveCount(0);
});
~~~

Đây là ví dụ minh họa; selector và trạng thái trang cần khớp ứng dụng. Test route query cần kiểm tra DOM sau browser parse, không chỉ kiểm tra text trong response HTML.

Có thể thu thập response và request để phát hiện lỗi asset:

~~~ts
test("production route loads its assets without 404", async ({ page }) => {
  const failedAssets: string[] = [];

  page.on("response", (response) => {
    const type = response.request().resourceType();

    if (
      ["script", "stylesheet", "font", "image"].includes(type) &&
      response.status() >= 400
    ) {
      failedAssets.push(response.url());
    }
  });

  await page.goto("/profile");
  await page.waitForLoadState("networkidle");

  expect(failedAssets).toEqual([]);
});
~~~

Trong CI, chạy test trên đúng production artifact được build, không build lại một phiên bản khác giữa bước kiểm thử và phát hành.

## 15. Ma trận kiểm thử route và bundle

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Direct navigation | Mở URL route con trực tiếp | SPA tải và router xử lý đúng |
| Reload | Reload route con | Không 404 sai hoặc trả asset nhầm |
| Unknown route | Path không tồn tại | Trang 404, không lộ debug |
| API separation | API path không tồn tại | JSON/API 404, không trả index.html |
| Asset fallback | Chunk không tồn tại | 404 đúng, không trả HTML |
| Route auth | Chưa đăng nhập mở route riêng tư | UX yêu cầu đăng nhập; API từ chối |
| Authorization | Người dùng thường mở route quản trị | Server trả 403 hoặc từ chối |
| IDOR | Thay ID trong route | Không đọc tài nguyên người khác |
| Open redirect | returnTo trỏ domain ngoài | Bị từ chối hoặc fallback nội bộ |
| XSS | Query chứa markup | Hiển thị như text, không tạo node |
| Lazy chunk | Mở route lazy-loaded | Chunk tải đúng từ base path |
| Secret scan | Quét bundle và source map | Không có credential bí mật |
| Source map | Request file .map | Không công khai ngoài policy |
| CSP | Tải script/asset ngoài allowlist | Browser chặn và báo cáo đúng |
| MIME | Tải JS/CSS/font | Content-Type đúng, nosniff phù hợp |
| Cache | HTML và asset sau deploy | Không tham chiếu chunk cũ/mới sai |
| Dependency | Scan package và artifact | Không có lỗ hổng vượt ngưỡng policy |

## 16. Các lỗi triển khai thường gặp

- **Coi route guard là authorization:** API vẫn có thể bị gọi trực tiếp.
- **Chỉ test điều hướng nội bộ:** bỏ sót direct navigation và reload.
- **Fallback mọi request về index.html:** che lỗi API và asset 404.
- **Không validate route/query parameter:** dữ liệu có thể đi vào sink hoặc truy vấn sai.
- **Dùng returnTo tùy ý:** tạo open redirect.
- **Cho rằng ID trên route là quyền truy cập:** cần authorization ở server.
- **Chỉ kiểm tra dev build:** bỏ sót khác biệt production.
- **Đưa secret vào biến frontend:** giá trị bị đóng gói trong bundle.
- **Nghĩ minification che giấu mã:** bundle vẫn tải được và có thể phân tích.
- **Phát hành source map không kiểm soát:** lộ source và metadata.
- **Không kiểm tra lazy chunk:** route có thể lỗi sau deploy hoặc ở subpath.
- **Cache HTML và asset cùng chính sách:** có thể gây stale chunk hoặc lộ dữ liệu người dùng.
- **CSP quá rộng:** wildcard, unsafe-inline hoặc unsafe-eval làm giảm hiệu quả.
- **Không scan dependency/artifact:** mã bên thứ ba có thể đưa sink nguy hiểm vào bundle.
- **Test bundle khác với bundle phát hành:** kết quả CI không đại diện artifact thật.

## 17. Checklist trước khi phát hành

- [ ] Client route guard chỉ phục vụ UX; server/API kiểm tra quyền độc lập.
- [ ] Direct navigation, reload và browser history hoạt động đúng.
- [ ] Route không tồn tại có trạng thái 404 rõ ràng.
- [ ] API, frontend route và static asset có quy tắc fallback riêng.
- [ ] Path/query parameter được validate theo schema và giới hạn.
- [ ] Query key lặp được xử lý nhất quán.
- [ ] returnTo/redirect chỉ cho phép route nội bộ đã định nghĩa.
- [ ] Route data chỉ được render bằng text binding hoặc sink an toàn.
- [ ] Không có dữ liệu nhạy cảm tải trước khi authorization hoàn tất.
- [ ] Build production dùng lockfile và biến môi trường được quản lý.
- [ ] Test chạy trên đúng artifact được phát hành.
- [ ] Base path, CDN path và dynamic chunk được kiểm thử.
- [ ] Không có secret, token, private key hoặc endpoint nội bộ trong bundle.
- [ ] Source map được giữ riêng hoặc phát hành theo policy đã duyệt.
- [ ] Bundle không chứa debug/test code và sink nguy hiểm ngoài dự kiến.
- [ ] Dependency và artifact được scan; provenance/integrity được kiểm soát.
- [ ] CSP và security headers được kiểm tra trên production-like host.
- [ ] MIME type, nosniff, HSTS, Referrer-Policy và Cache-Control phù hợp.
- [ ] HTML entry và asset hash có chiến lược cache/deploy đồng bộ.
- [ ] Browser tests kiểm tra DOM, network request, route auth và asset lỗi.
- [ ] Không có fallback asset/API 404 thành HTML SPA.

## Kết luận

Kiểm thử client route và bundle production phải xác nhận cả cách trình duyệt điều hướng lẫn những gì thực sự được phát hành. Direct navigation, reload, route 404, query parameter, open redirect và quyền truy cập đều cần được kiểm tra; route guard không thay thế authorization ở server. Với bundle, hãy scan đúng artifact production để tìm secret, source map, debug code, dependency rủi ro và sink DOM nguy hiểm. Kiểm tra dynamic chunk, base path, CSP, MIME type, cache và route fallback trên môi trường gần production. Khi CI kiểm thử chính artifact sẽ phát hành, nhóm phát triển có thể phát hiện sớm lỗi định tuyến, injection và rò rỉ thông tin trước khi người dùng nhận bản build.
