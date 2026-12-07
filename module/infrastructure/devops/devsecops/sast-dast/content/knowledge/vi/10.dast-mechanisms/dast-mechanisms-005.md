# Khám phá giao diện có JavaScript bằng trình duyệt tự động

Một ứng dụng web hiện đại có thể trả về gần như cùng một trang HTML tại mọi đường dẫn, rồi để JavaScript dựng giao diện, gọi API, mở tab, hiển thị modal và chuyển màn hình. Nếu DAST chỉ tải HTML ban đầu và đi theo các liên kết `<a href="...">` có sẵn, nó có thể **không bao giờ đi tới phần lớn chức năng cần kiểm thử**. Ví dụ: nút “Đơn hàng” chỉ xuất hiện sau đăng nhập; bộ lọc chỉ gọi API khi được chọn; một màn hình chi tiết được mở bằng `history.pushState()`; thao tác chỉnh sửa nằm trong một dialog chứ không có URL riêng.

Bài học thuộc chương **Cơ chế DAST** của module **DEVSECOPS_SAST_DAST**. Trọng tâm là **khám phá bề mặt tấn công của ứng dụng có JavaScript bằng trình duyệt tự động**, bao gồm SPA (*Single-Page Application*), ứng dụng render kết hợp server/client và giao diện dùng API không đồng bộ. Ta sẽ dùng cách tiếp cận browser-driven của **OWASP ZAP** và ví dụ hành trình với **Playwright**; sau đó chuyển kết quả khám phá thành phạm vi quét DAST, đối chiếu với kết quả SAST từ **Semgrep/CodeQL** và đưa các phép kiểm tra vào CI/CD.

**Sau bài này, bạn có thể:**

- Giải thích vì sao HTTP crawler truyền thống thường bỏ sót các route và trạng thái giao diện được JavaScript tạo ra.
- Phân biệt **khám phá** bằng browser automation, **thu thập HTTP/API traffic**, **passive scan** và **active scan**; chọn cơ chế phù hợp với từng rủi ro.
- Xác định **scope**, seed URL, user/role, dữ liệu thử nghiệm, hành động an toàn và điều kiện dừng trước khi crawler chạy.
- Thiết lập một hành trình kiểm thử có đăng nhập, navigation, lazy loading, bộ lọc, modal và API calls, đồng thời tránh thao tác gây tác dụng phụ ngoài ý muốn.
- Đánh giá coverage bằng route, trạng thái UI, vai trò và endpoint thực sự được chạm tới; xử lý các lý do thiếu coverage phổ biến.
- Ghi bằng chứng đủ để kiểm chứng kết quả DAST, kết hợp SAST và thiết lập CI/CD có kiểm soát.

> **Nguyên tắc an toàn:** Chỉ chạy crawler, browser automation và active scan trên ứng dụng/môi trường đã được cấp quyền, với dữ liệu giả và giới hạn hành động rõ ràng. Trình duyệt tự động **có thể bấm nút thật**, bao gồm nút xóa dữ liệu, gửi email, thanh toán hoặc phê duyệt. Không dùng cơ chế “tự bấm mọi phần tử” trên hệ thống có dữ liệu thật.

## 1. Vì sao ứng dụng có JavaScript khó được khám phá đầy đủ?

### Crawler chỉ đọc HTML nhìn thấy gì?

HTTP crawler thông thường tải một URL, phân tích HTML, lấy các liên kết và form đã được render, rồi tiếp tục truy cập những URL mới. Cách này vẫn hữu ích với ứng dụng render server-side, sitemap và liên kết tĩnh. Nhưng trên SPA:

- HTML ban đầu có thể chỉ chứa `<div id="app"></div>` và các script bundle; route thực tế được tạo sau khi bundle tải xong.
- Màn hình mới xuất hiện khi có **sự kiện click**, mở menu, đổi tab, cuộn đến cuối trang hoặc nhập giá trị vào bộ lọc.
- Dữ liệu được tải bằng `fetch()`, XMLHttpRequest, GraphQL hoặc WebSocket; các endpoint này không nhất thiết có trong thuộc tính `href`.
- Client-side router dùng `history.pushState`, `replaceState` hoặc hash routing; không phải mọi chuyển màn hình đều gây tải trang HTML mới.
- Một số nút chỉ có mặt sau đăng nhập, sau khi dữ liệu API trả về hoặc khi user có quyền nhất định.
- JavaScript có thể tải module khi cần (*lazy loading*) và thêm đường đi mới theo trạng thái nghiệp vụ.

Hãy hình dung một ứng dụng quản lý đơn hàng:

```text
GET /                  -> HTML shell
GET /assets/app.js     -> JavaScript bundle
GET /api/me            -> thông tin người dùng
GET /api/orders        -> tải danh sách khi click "Đơn hàng"
GET /api/orders/123    -> tải chi tiết khi click một dòng
GET /api/orders/123/events -> lịch sử khi mở tab "Hoạt động"
```

Crawler HTML chỉ truy cập `/` có thể thấy liên kết tĩnh ít ỏi, trong khi việc dùng giao diện thực tế tạo thêm nhiều **HTTP request và trạng thái UI**. Không được coi “đã lấy HTML 200 OK” là đã khám phá chức năng.

### Browser-driven crawler bổ sung điều gì?

Một trình duyệt tự động có **JavaScript engine, DOM, cookie/session và xử lý sự kiện**. Nó có thể:

1. Mở một seed URL trong browser thật hoặc headless browser.
2. Chờ HTML, script và dữ liệu cần thiết được render.
3. Tìm các phần tử có thể tương tác: link, button, tab, form, menu hoặc vùng click.
4. Thực hiện các tương tác được cho phép, chuyển đến trạng thái giao diện mới.
5. Thu thập URL, request/response, thay đổi DOM và những trạng thái đã thấy.
6. Lặp lại theo giới hạn **depth, thời gian, số trạng thái hoặc danh sách hành động**.

Tuy vậy, browser automation không phải phép màu. Một nút chỉ có thể xuất hiện sau khi tạo đơn hàng có trạng thái đặc biệt; nếu crawler không có fixture, không biết luồng đăng nhập hoặc không đi đúng đường, nó vẫn bỏ sót chức năng. Cơ chế có thể nhìn thấy phần tử click được nhưng không hiểu **ngữ nghĩa nghiệp vụ** (nút “Xác nhận thanh toán” không nên được thử như nút “Mở tab”).

## 2. Mô hình khám phá: từ URL sang trạng thái ứng dụng

Với ứng dụng JavaScript, một URL chưa đủ định nghĩa trang. Cùng `/orders` có thể chứa:

- Người chưa đăng nhập: trang đăng nhập hoặc lỗi `401`.
- Người dùng thường: đơn hàng của mình.
- Nhân viên hỗ trợ: bộ lọc và nút xử lý riêng.
- Admin tenant: danh sách nhiều người dùng nhưng giới hạn theo tenant.
- Bộ lọc “Đã giao”: API trả tập đơn khác.
- Modal “Chi tiết”: hiển thị các trường dữ liệu riêng trong overlay.

Vì thế, đơn vị khám phá hữu ích là **trạng thái**:

`State = (URL/route, identity/role, tenant, UI condition, business data, feature flags)`

Một **cạnh** trong đồ thị là tương tác làm thay đổi trạng thái: click, nhập form, đổi tab, cuộn, chuyển route, response từ API hoặc mở dialog.

```mermaid
flowchart TD
    A["/login: anonymous"] -->|Đăng nhập user test| B["/dashboard: buyer"]
    B -->|Click Đơn hàng| C["/orders: danh sách"]
    C -->|Chọn PENDING| D["/orders: đã lọc"]
    D -->|Click dòng 123| E["/orders/123: chi tiết"]
    E -->|Mở tab Hoạt động| F["/orders/123: tab lịch sử"]
    E -->|Click Hoàn tiền| G["Dialog yêu cầu hoàn tiền"]
    G -->|Chỉ quan sát, không gửi| H["Dừng ở ranh giới hành động ghi"]
```

**Phân biệt hai mục tiêu:**

- **Crawl/discovery coverage:** đã đi qua được các trạng thái và endpoint cần xem xét chưa?
- **Security test coverage:** đã kiểm tra được các yêu cầu bảo mật (authentication, authorization, injection, XSS, session, business logic...) ở những trạng thái đó chưa?

Có thể đạt nhiều trạng thái UI mà vẫn chưa kiểm thử quyền truy cập; cũng có thể gửi rất nhiều request kỹ thuật nhưng chưa đi qua hành trình nghiệp vụ quan trọng.

## 3. Các cơ chế khám phá và vị trí của ZAP

Trong thực hành DAST, các cơ chế thường bổ sung cho nhau:

| Cơ chế | Khám phá được | Điểm mù chính | Sử dụng phù hợp |
|---|---|---|---|
| **Traditional spider** | Liên kết và form từ HTML có thể phân tích, redirect | Giao diện cần chạy JavaScript, event-driven navigation | Bổ sung seed URLs, trang SSR, route tĩnh |
| **Browser-based/AJAX spider** | Trạng thái DOM và link/API sinh ra khi JS chạy; có thể kích hoạt một số thao tác | Không hiểu đầy đủ hành trình nghiệp vụ, role, các hành động ẩn, hoặc thao tác gây tác dụng phụ | SPA, dynamic forms, lazy-loaded navigation |
| **Guided browser journey** | Đường đi được định nghĩa bởi người kiểm thử bằng Playwright/Selenium/script | Chỉ bao phủ những hành trình đã viết | Luồng đăng nhập, menu động, trạng thái nghiệp vụ, kiểm thử hồi quy |
| **API definition import** | Các path, method, schema từ OpenAPI hoặc mô tả API được cấp | API không có trong tài liệu, runtime state, business logic | Bổ sung endpoint không thể xuất hiện qua UI |
| **Manual exploration qua proxy** | Request đặc thù, điều kiện ít gặp, hành trình phức tạp | Tốn công, phụ thuộc thao tác người thử | Điểm rủi ro cao và trường hợp crawler tự động bỏ sót |

**OWASP ZAP** có khả năng khám phá HTTP truyền thống, khám phá có điều khiển bằng browser (tên tính năng như **AJAX Spider** hoặc **Client Spider** tùy phiên bản/add-on) và quan sát traffic qua proxy. ZAP còn hỗ trợ passive scan và active scan, nhưng các bước đó có **mục đích và rủi ro khác nhau**. Một số tính năng cần trình duyệt và add-on tương ứng; cấu hình cụ thể phải được kiểm tra trên phiên bản ZAP đang sử dụng.

- **Spider / browser exploration** nhằm tìm tài nguyên, endpoint, form và các trạng thái truy cập được.
- **Passive scan** xem request/response đã được quan sát để đưa ra cảnh báo mà không chủ động gửi payload tấn công mới chỉ vì passive scanning.
- **Active scan** chủ động tạo request thử nghiệm có thể kích hoạt các hành vi không mong muốn; phải được cấp phép, giới hạn scope và chạy trên môi trường cô lập.
- **Manual/automation scripts** giúp điều hướng những phần crawler không thể suy ra, chẳng hạn đăng nhập, chuẩn bị đơn hàng, click tab và khôi phục trạng thái.

**Quan trọng:** Browser spider có thể *tạo ra request ghi* thông qua tương tác UI ngay cả khi bạn chỉ định “khám phá”; nhãn “spider” không bảo đảm hoạt động đọc-only. Phải xem policy form submission/clickability và giới hạn đường đi.

## 4. Xác định phạm vi trước khi chạy trình duyệt

### Định nghĩa điểm được phép truy cập

Một kế hoạch khám phá phải mô tả ít nhất:

| Trường | Ví dụ trong môi trường học tập | Cần tránh |
|---|---|---|
| Base URL | `https://staging.shop.example.test` | Nhập nhầm production URL |
| API origins | `https://api-staging.shop.example.test` (nếu được cấp phép riêng) | Tự động theo mọi request sang bên thứ ba |
| Seed routes | `/login`, `/dashboard`, `/orders` | Trông chờ crawler tự biết route ẩn |
| Tài khoản/role | `buyer_test`, `support_test` với dữ liệu giả | Dùng tài khoản người thật hoặc admin production |
| Allowed actions | Mở trang, filter, tìm kiếm bằng từ khóa test, xem chi tiết | Xóa đơn, thanh toán, gửi email, duyệt giao dịch |
| Excluded paths | `/logout`, `/delete`, `/checkout/submit`, webhook thật | Để crawler click mọi nút |
| Ngân sách chạy | Giới hạn thời gian, trạng thái, depth, rate/concurrency | Crawl vô hạn qua phân trang/lịch |
| Điều kiện dừng | Đạt route mục tiêu, lỗi auth, gặp nút có side effect, hết quota | Cố tiếp tục khi login hỏng và tạo request bừa |
| Dữ liệu bằng chứng | Route chuẩn hóa, trạng thái UI, status code, endpoint group | Lưu token, body chứa PII, cookie hoặc raw HAR không bảo vệ |

Tên miền `example.test` ở đây chỉ là ví dụ tài liệu; cần thay bằng môi trường được phép. **Same-origin** thường gồm scheme, hostname và port. API khác subdomain là **origin khác** và không được mặc nhiên đưa vào scope chỉ vì giao diện gọi đến. Các domain CDN, analytics, chat widget hay dịch vụ thanh toán ngoài phạm vi phải được loại khỏi quá trình thử nghiệm chủ động.

### Vì sao cần action allowlist?

Crawler tự tìm click target có thể gặp những phần tử sau:

- Nút “Thanh toán”, “Xác nhận hoàn tiền”, “Đặt hàng”.
- Link “Đăng xuất” làm mất phiên và khiến crawl quay về trang login.
- Nút xóa bản ghi, gửi invitation, gửi email hoặc tạo webhook.
- Nút chuyển quyền hoặc bật feature flag.
- Calendar/date picker hoặc phân trang vô hạn, gây nổ số trạng thái.

**Cách an toàn:** bắt đầu với **allowlist những hành động đọc-only đã được kiểm chứng**; chỉ cho phép thao tác tạo/sửa dữ liệu trong test riêng với fixture cô lập và cơ chế rollback/reset. Không kết luận GET luôn an toàn tuyệt đối: ứng dụng thiết kế sai có thể khiến một GET tạo side effect, nên phải xác minh semantics và giám sát.

## 5. Chuẩn bị xác thực, quyền và trạng thái dữ liệu

Browser không nhìn thấy cùng một ứng dụng khi dùng các danh tính khác nhau. Để có coverage đúng, ít nhất cần kiểm thử:

1. **Anonymous:** màn hình login, landing, route công khai; xác định các endpoint yêu cầu auth.
2. **Buyer test:** danh sách và chi tiết dữ liệu thuộc sở hữu, bộ lọc, tab, menu theo role.
3. **Support test:** màn hình hỗ trợ, dữ liệu được phân công, hành trình xử lý nhưng không thực thi bước phê duyệt thật trong crawl.
4. **Tenant admin test:** trang quản trị và export trên dữ liệu giả; kiểm tra ranh giới tenant bằng test quyền riêng.
5. **Session hết hạn:** UI chuyển sang login, API trả `401`, token refresh hoặc cảnh báo session.

Đây là **các danh tính riêng với session/cookie riêng**. Không trộn session giữa user và admin trong cùng browser context rồi đếm tất cả endpoint như thể một người có thể truy cập chúng.

### Thiết lập phiên đăng nhập tin cậy

Một flow phù hợp với công cụ của bạn có thể dùng browser login tự động bằng account staging, session state được cấp tạm thời hoặc tích hợp authentication script của ZAP. Khi cần MFA/SSO, dùng **cơ chế test được chủ hệ thống cấp phép**, không tìm cách vượt xác thực.

Các tín hiệu cho biết đã login thành công:

- Điều hướng tới route chỉ dành cho user.
- API `/me` hoặc cơ chế xác định session trả dữ liệu đúng danh tính.
- Giao diện hiển thị role/tenant mong đợi (không chỉ thấy một dòng chữ chung).
- Những API protected trả kết quả hợp lệ, không phải trang login bọc trong HTTP 200.

Cảnh báo: một app có thể trả HTTP 200 cho **trang login** sau khi session hết hạn. Crawler vẫn “thành công” về HTTP nhưng thực chất chỉ đi quanh login. Nên kiểm tra response/API và dấu hiệu UI để phát hiện mất auth.

### Dữ liệu fixture quan trọng ngang tài khoản

Không có đơn hàng, menu “Chi tiết” không xuất hiện. Không có file upload mẫu, chức năng xem lịch sử import có thể bị ẩn. Không có record ở trạng thái `DELIVERED`, nút yêu cầu hoàn tiền không tồn tại. Vì vậy cần fixture với nhiều trạng thái nghiệp vụ: `PENDING`, `SHIPPED`, `DELIVERED`, `CANCELED`; owner và tenant phân biệt; tài khoản có hoặc không được phân công.

Một bộ dữ liệu test tốt phải **tái tạo được**, có khả năng reset và không dựa vào dữ liệu production. Chạy nhiều worker song song cần dữ liệu tách biệt để tránh race condition. Tác vụ seed/reset là phần của **môi trường kiểm thử**, không phải một hành động tự ý thực thi trên hệ thống thật.

## 6. Quy trình browser-based discovery bằng ZAP

Các bước dưới đây là **quy trình khái niệm**; tên màn hình và tiện ích có thể thay đổi theo phiên bản ZAP và các add-on đã cài. Điều quan trọng là các điều kiện đạt/không đạt, không phải ghi nhớ vị trí menu.

### Bước 1 — Thiết lập phạm vi

Tạo session/context phù hợp với môi trường staging, thêm URL/application origins được phép vào scope, định nghĩa exclude paths và một khoảng crawl giới hạn. Nếu UI gọi API ở host khác, chỉ thêm host đó khi có quyền kiểm thử rõ ràng. Không cấu hình “cứ thấy link là follow” ra ngoài scope.

### Bước 2 — Chuẩn bị browser và proxy

Khởi chạy browser được ZAP quản lý hoặc cấu hình browser qua ZAP proxy để request/response của hành trình xuất hiện trong Sites/History. Nếu dùng TLS interception trên môi trường test, cấu hình CA tin cậy đúng cách **trong browser test**, không tắt kiểm tra chứng chỉ một cách rộng rãi trên hệ thống thật.

Kiểm tra bằng cách mở seed URL rồi đối chiếu một request cùng timestamp trong lịch sử proxy. Nếu giao diện tải được nhưng ZAP không thấy traffic, đừng tiếp tục và kết luận coverage đã đạt.

### Bước 3 — Cấu hình authentication và user

Thiết lập cách login/logout, session handling, authentication indicators, anti-CSRF tokens (nếu có) và user staging. Đăng nhập thử trong browser, kiểm tra route protected có được truy cập bằng đúng tài khoản. Với ứng dụng lưu access token trong JavaScript runtime, phải bảo đảm phiên được duy trì cho request của browser khi crawl; đừng nhầm token được đặt trong biến JS với cookie.

Khi login sử dụng external IdP, chỉ đưa domain tương ứng vào phạm vi nếu có cấp phép; việc thực hiện bước login có thể cần cấu hình riêng, không suy ra được từ một URL khởi đầu.

### Bước 4 — Khám phá URL tĩnh trước

Dùng seed URLs, links và các tài liệu API được cấp để dựng inventory sơ bộ. Traditional spider vẫn có ích để tìm HTML/static resources và các link rõ ràng, nhưng chưa đủ cho SPA. Ghi rõ kết quả của bước này làm **baseline**, sau đó đo các endpoint mới do browser-driven scan khám phá.

### Bước 5 — Chạy browser-based spider có giới hạn

Chọn cơ chế browser-based hiện có trên ZAP (ví dụ AJAX Spider/Client Spider khi được cung cấp), thiết lập URL bắt đầu, context/user, trình duyệt tương thích, max duration/depth và phạm vi khám phá. Dùng **hành động an toàn** để tránh ghi dữ liệu. Trong ứng dụng có dynamic navigation, có thể cần browser script hay Playwright để hoàn thành login và điều hướng trước hoặc song song với spider.

Theo dõi live traffic: nếu scanner bị kẹt ở login, calendar, logout hoặc loop phân trang, điều chỉnh seed, fixture và điều kiện dừng. **Không tăng crawl depth vô hạn** để bù việc thiếu kịch bản nghiệp vụ.

### Bước 6 — Đối chiếu các request và trạng thái thực sự phát sinh

Xem danh sách path, method, status code, response type và nguồn request (trang/role/hành động nào). Với SPA, quan tâm cả:

- `GET /api/orders` khi click menu.
- `GET /api/orders/{id}` khi mở chi tiết.
- `GET /api/orders/{id}/events` khi mở tab lịch sử.
- `POST /graphql` dùng nhiều operation khác nhau dù chỉ một URL.
- Request qua WebSocket hoặc API streaming nếu ứng dụng dùng; công cụ và mức quan sát có thể khác nhau.
- File/download endpoint hoặc URL có chữ ký, chỉ ghi metadata an toàn và kiểm tra quyền truy cập riêng.

**Không lấy số request làm số endpoint.** Nhiều request có thể chỉ là retry, polling, analytics, asset, health check hoặc một API có vô số ID. Chuẩn hóa route và gắn với kịch bản để tránh thống kê sai.

### Bước 7 — Chạy kiểm thử bảo mật sau khám phá

Khi đã có phạm vi có chứng cứ, thực hiện passive scan và các test API theo chính sách. Chỉ dùng active scan với mục tiêu/role/fixture được cho phép; cần dự tính tác động của form submission, payload thử nghiệm và giới hạn request. Với quyền theo đối tượng, cần **kịch bản nhiều tài khoản**; một browser session không chứng minh được lỗi BOLA/IDOR hay tenant isolation.

## 7. Thực hành dẫn đường giao diện bằng Playwright

Browser-driven spider không tự biết hành trình mà nhóm cần kiểm tra. **Playwright** có thể thực thi một tuyến điều hướng xác định và thu thập request phát sinh từ UI. Nó không thay thế ZAP; nó có thể bổ sung trạng thái/endpoint để đưa vào scope ZAP và kiểm thử API.

Giả sử giao diện staging có login, menu “Đơn hàng”, bộ lọc “Trạng thái” và trang “Chi tiết”. Các selector bên dưới **là giả định để minh họa**; cần sửa theo cấu trúc accessible name và component thực tế. Sử dụng tài khoản test chỉ có quyền đọc, **không click xác nhận mua/bán/xóa/hoàn tiền**.

```typescript
// tests/dast/discover-orders.spec.ts
import { test, expect } from '@playwright/test';

test('khám phá các trạng thái đọc-only của SPA', async ({ page }) => {
  const baseUrl = process.env.DAST_BASE_URL;
  const user = process.env.DAST_TEST_USER;
  const password = process.env.DAST_TEST_PASSWORD;

  if (!baseUrl || !user || !password) {
    throw new Error('Thiếu staging URL hoặc thông tin tài khoản test');
  }

  const allowedOrigin = new URL(baseUrl).origin;
  const observed = new Set<string>();

  // Không thu thập body, cookie, authorization header hoặc query values.
  page.on('request', (request) => {
    const url = new URL(request.url());
    if (url.origin !== allowedOrigin) return;
    if (!url.pathname.startsWith('/api/')) return;

    // Chuẩn hóa phần ID để tránh lưu dữ liệu bản ghi cụ thể.
    const pathTemplate = url.pathname
      .replace(/\/[0-9a-f]{8}-[0-9a-f-]{27,}(?=\/|$)/gi, '/{uuid}')
      .replace(/\/\d+(?=\/|$)/g, '/{id}');

    observed.add(request.method() + ' ' + pathTemplate);
  });

  await page.goto(baseUrl, { waitUntil: 'domcontentloaded' });
  await page.getByLabel('Email').fill(user);
  await page.getByLabel('Mật khẩu').fill(password);
  await page.getByRole('button', { name: 'Đăng nhập' }).click();

  await expect(page.getByRole('heading', { name: 'Tổng quan' }))
    .toBeVisible();

  await page.getByRole('link', { name: 'Đơn hàng' }).click();
  await expect(page.getByRole('heading', { name: 'Đơn hàng' }))
    .toBeVisible();

  await page.getByLabel('Trạng thái').selectOption('PENDING');
  await expect(page.getByText('Đang chờ xử lý').first()).toBeVisible();

  // Điều hướng đọc-only tới một chi tiết bằng dữ liệu giả.
  await page.getByRole('link', { name: 'Xem chi tiết' }).first().click();
  await expect(page.getByRole('heading', { name: 'Chi tiết đơn hàng' }))
    .toBeVisible();

  await page.getByRole('tab', { name: 'Hoạt động' }).click();
  await expect(page.getByRole('tabpanel', { name: 'Hoạt động' }))
    .toBeVisible();

  // Thông tin tổng hợp không chứa token, query string hay request body.
  console.log('API route templates observed:', [...observed].sort());
});
```

Chạy trên repository test đã chuẩn bị Playwright:

```bash
DAST_BASE_URL=https://staging.shop.example.test \
DAST_TEST_USER=buyer-test@example.test \
DAST_TEST_PASSWORD=SET_FROM_SECRET_STORE \
npx playwright test tests/dast/discover-orders.spec.ts
```

Lệnh trên mang tính minh họa trên shell kiểu Bash; trong CI, biến password phải được cấp từ **secret store**, không ghi mật khẩu thật trong file nguồn, shell history hoặc command logs. Khi dùng runner Windows/PowerShell, cú pháp đặt environment variables khác.

### Những giới hạn của ví dụ

- Chỉ theo dõi request cùng `allowedOrigin` và bắt đầu bằng `/api/`; **API ở subdomain khác**, GraphQL, WebSocket hoặc asset đặc biệt sẽ không nằm trong tập này. Muốn mở rộng cần allowlist origin được cho phép và logic nhận diện riêng.
- Đường dẫn ID dạng số/UUID được chuẩn hóa, nhưng những path segment khác vẫn có thể chứa thông tin nhạy cảm. Trước khi lưu báo cáo thật, cần bổ sung **quy tắc redaction theo hệ thống** và kiểm tra không lưu token/PII trong path.
- Script kiểm tra **trạng thái UI** đã hiển thị và ghi nhận route API quan sát được, không khẳng định API có hay không có lỗ hổng bảo mật.
- Request có thể phát sinh từ polling/background refresh chứ không phải hành động vừa click; cần kết hợp timestamp/correlation với hành trình để biết nguyên nhân.
- Nếu route chi tiết phụ thuộc fixture, cần seed một đơn trạng thái `PENDING` đã biết; test có thể thất bại khi không có dữ liệu. **Fail vì fixture thiếu** không có nghĩa scanner đã kiểm tra xong.
- Browser automation và ZAP không nên tự tạo traffic vào production. Nếu cấu hình ZAP làm proxy cho browser, cần đảm bảo TLS trust và privacy cho session test, đồng thời tránh ghi raw HAR/trace có thông tin nhạy cảm.

### Vì sao dùng assertion thay cho sleep cố định?

Một SPA thường tải dữ liệu bất đồng bộ. Lệnh sleep `waitForTimeout(5000)` có thể quá ngắn trên CI chậm hoặc quá dài trên máy nhanh. Dùng `expect(...).toBeVisible()`, chờ response xác định hoặc locator ổn định sẽ tạo bằng chứng rằng **đã đi vào trạng thái mong muốn**, thay vì đoán thời gian.

Tuy nhiên, trạng thái hiển thị chỉ là một phần: nếu cần khẳng định API đã gọi endpoint đúng, thêm assertion cho response cụ thể và xác minh HTTP status. Một màn hình lỗi render thành công vẫn có thể vượt qua kiểm tra chỉ tìm heading.

## 8. Phân biệt route, request, API operation và trạng thái UI

Một báo cáo khám phá hữu ích cần lưu các đơn vị khác nhau:

| Loại | Ví dụ | Cách đo |
|---|---|---|
| Client route | `/orders`, `/orders/:id` | Pattern từ router hoặc URL thực quan sát |
| UI state | Trang đơn hàng + bộ lọc PENDING + role buyer | Trạng thái có ảnh chụp/locator được xác minh |
| HTTP endpoint | `GET /api/orders`, `GET /api/orders/{id}` | Method + path template |
| GraphQL operation | `POST /graphql` với operation `OrderHistory` | Operation name/schema field nếu được phép ghi nhận metadata |
| WebSocket interaction | Kênh kết nối và loại message | URL/kênh/message type theo phạm vi công cụ hỗ trợ |
| Business journey | Xem đơn → lọc → mở chi tiết → tab lịch sử | Chuỗi trạng thái và quyền với test fixture |
| Security test case | Buyer B bị từ chối xem đơn của buyer A | Thao tác, identity, expected và bằng chứng |

Đếm “đã crawl 500 URL” có thể gây ảo tưởng nếu 450 URL chỉ khác nhau ở query timestamp, ID hay phân trang. Ngược lại, một URL `/orders` có thể chứa 10 trạng thái khác nhau với nhiều API cần bảo vệ.

### Cách làm coverage có thể hành động

Bắt đầu bằng một **inventory kỳ vọng** lấy từ product team, app router, OpenAPI/documented API, feature owners và hành trình nghiệp vụ. Sau khi chạy browser exploration, đối chiếu:

`Coverage(route) = số route quan trọng đã xác minh / tổng route quan trọng trong phạm vi`

`Coverage(state) = số trạng thái UI ưu tiên đã đi qua / tổng trạng thái UI ưu tiên được lập danh mục`

`Coverage(API) = số operation quan trọng đã quan sát hoặc được test / tổng operation quan trọng trong phạm vi`

Các tỷ lệ chỉ có ý nghĩa khi **mẫu số được định nghĩa rõ**, không phải tự tính từ những gì crawler đã tìm thấy. “100% API được crawler tìm thấy đã scan” không chứng minh những API **chưa được tìm thấy** cũng đã được kiểm tra.

### Ma trận mẫu để đo coverage

| Route/trạng thái | Buyer | Support | Admin T1 | Ghi chú |
|---|---|---|---|---|
| `/dashboard` | Đã thấy | Đã thấy | Đã thấy | Mỗi role có widget khác nhau |
| `/orders`, bộ lọc PENDING | Đã thấy | Đã thấy | Đã thấy | Dữ liệu fixture khác nhau |
| `/orders/{id}` của chính mình | Đã thấy | Không áp dụng | Đã thấy | Phân biệt role với owner |
| `/orders/{id}` khác tenant | Cần test từ chối | Cần test từ chối | Cần test từ chối | Không phải trạng thái UI được phép |
| Modal hoàn tiền | Đã mở, chưa gửi | Chưa kiểm tra | Chưa kiểm tra | Hành động ghi được loại khỏi discovery |
| `/admin/export` | Không được phép | Không được phép | Chưa kiểm tra | Test export riêng trên dữ liệu giả |

**“Không được phép” khác “chưa kiểm tra”.** Một ô chưa thấy vì đúng chính sách phân quyền cần được **kiểm thử DENY** để xác minh; nó không phải một khoảng trống cần ép crawler truy cập bằng bất cứ giá nào.

## 9. Những nguyên nhân khiến browser-based discovery vẫn bỏ sót

| Hiện tượng | Nguyên nhân có thể | Cách xác minh và xử lý |
|---|---|---|
| Chỉ thu được login và asset JS | Session hỏng, SSO redirect, login indicator sai | Kiểm tra user test, cookie/token, API protected và route sau login |
| Mở được UI nhưng ZAP không thấy API | Browser không dùng ZAP proxy, API khác origin, service worker/cache | Kiểm tra network path, proxy config, API origins được phép và cache ở môi trường test |
| Chỉ có `/dashboard` | Menu ẩn sau click, crawler không kích hoạt JS event | Thêm seed route, guided journey, browser-based spider phù hợp |
| Một tab không được khám phá | DOM state không đổi URL, crawler đánh đồng state | Dùng locator và explicit click tab; lưu UI state riêng |
| Không thấy nút xử lý đơn | Fixture sai trạng thái, role không đủ quyền, feature flag tắt | Seed đúng dữ liệu, xác nhận role và effective flag |
| Crawl bị kẹt hoặc chạy quá lâu | Phân trang/lịch vô hạn, polling, navigation loop | Đặt giới hạn thời gian/depth, action allowlist, normalize route |
| Endpoint có trong OpenAPI nhưng không thấy trên UI | Chức năng chạy nền, mobile-only, hiếm dùng hoặc không có seed | Import API definition và chạy test trực tiếp trong phạm vi được cấp phép |
| API có rất nhiều path khác nhau | ID, timestamp, token/path dynamic | Chuẩn hóa template, loại duplicate và kiểm tra không rò PII |
| Active scan báo lỗi nghiệp vụ do submit form | Crawler/scan gửi thao tác ghi | Dừng, review action policy, reset fixture, tách test thay đổi dữ liệu |
| 0 alert XSS/SQLi | Payload chưa tới sink, input bị ẩn, thiếu auth, test chưa chạy | Xác minh từng input/endpoint và kết hợp SAST/review |
| Browser test lúc đạt lúc lỗi | UI timing, CSS selector kém ổn định, background API, dữ liệu cạnh tranh | Dùng role/label locator, assertions theo state, fixture cố định, retry có phân tích |

### Các trường hợp khó hơn

**Lazy loading và infinite scroll:** Cần cuộn có giới hạn, nhận biết checkpoint cuối trang và bỏ qua dữ liệu không cần thiết. Cuộn đến hết mà không giới hạn có thể khiến hàng nghìn request và không tăng độ bao phủ logic.

**Service worker/offline cache:** Browser có thể hiển thị dữ liệu từ cache và không gửi HTTP request tương ứng; ZAP proxy thấy ít traffic. Kiểm tra service worker/network chế độ test có được cấu hình minh bạch không; tránh xóa cache trên môi trường người dùng thật.

**Shadow DOM và custom elements:** Crawler generic có thể khó tương tác với widget nội bộ. Guided Playwright locators (khi component hỗ trợ) hoặc selector được kiểm chứng có thể tiếp cận trạng thái đó, nhưng phải đo lại những API được phát sinh.

**Cross-origin frames:** Trình duyệt có sandbox/cross-origin restrictions và phạm vi kiểm thử riêng. Không xem việc iframe nằm trong trang của ứng dụng là quyền tự động quét domain của bên thứ ba.

**Client-side feature flags:** Cùng route nhưng các thành phần UI khác nhau theo role/tenant/rollout. Cần ghi effective flag và dùng account fixture thuộc nhóm rollout được phép, thay vì dựa vào default local.

**GraphQL:** Một endpoint `/graphql` có thể phục vụ nhiều operation. Đo coverage theo operation/field hoặc hành trình gọi, không chỉ theo URL. Đừng bật introspection ở môi trường thật nếu policy không cho phép.

**WebSocket:** Không phải mọi browser spider đều đánh giá nội dung message như HTTP request. Nếu ứng dụng có real-time notification hoặc state synchronization, cần inventory luồng message và công cụ hỗ trợ riêng, cùng chính sách scope.

## 10. Sau khám phá: kiểm thử các rủi ro thực sự

**Khám phá giao diện là bước đầu**, không phải kết thúc của DAST. Từ danh sách endpoint và trạng thái, hãy đặt câu hỏi bảo mật:

| Nhóm rủi ro | Đường đi được tìm qua browser | Kiểm thử tiếp theo |
|---|---|---|
| Authentication/session | Login, refresh, logout, route protected | Token hết hạn, logout invalidation, session fixation tùy công nghệ |
| Authorization | Chi tiết đơn, modal quản trị, export | BOLA/IDOR, BFLA, tenant isolation bằng **nhiều danh tính** |
| Injection | Form tìm kiếm, filter động, import file | Kiểm tra input đến sink và validation, chỉ dùng payload an toàn trong môi trường test |
| XSS/DOM XSS | Search result, rich text, dynamic DOM update | Đánh giá ngữ cảnh render, DOM sink và CSP; đối chiếu SAST |
| CSRF | Form thay đổi trạng thái nếu app dựa vào cookie authentication | SameSite/token/origin policy theo cơ chế auth, test an toàn |
| Upload/download | Trang đính kèm, export, preview | Kiểm tra loại tệp, quyền, filename/path, giới hạn dung lượng |
| Business logic | Hoàn tiền, hủy đơn, chuyển trạng thái | Điều kiện trước/sau, duplicate request, quyền và side effect |
| API không có trên UI | OpenAPI, mobile API, background tasks | Kiểm thử trực tiếp theo hợp đồng và quyền được cấp |

Nếu browser phát hiện `GET /api/orders/123`, chưa thể kết luận BOLA. Cần **dùng phiên của B truy cập ID đơn của A** trên staging, kiểm tra response/body và sự không tiết lộ dữ liệu. Nếu button hoàn tiền được tìm thấy, không tự bấm “Xác nhận” như một phần crawl; viết một bài test nghiệp vụ riêng, kiểm tra quyền, trạng thái và fixture có thể rollback.

### Đối chiếu với SAST

**Semgrep** có thể tìm đoạn mã xử lý `innerHTML`, SQL raw, URL truyền vào HTTP client, hoặc thiếu helper phân quyền theo rule phù hợp. **CodeQL** có thể cung cấp code flow trong nhiều trường hợp, nhưng khả năng theo dõi phụ thuộc ngôn ngữ, model và database coverage.

Browser discovery cung cấp **đường đi thực tế và những request có thể được tạo**; SAST cung cấp **đường mã, nguồn và điểm sử dụng dữ liệu**. Ví dụ:

- SAST thấy một route có lỗi ở `ReportController.search` nhưng ZAP chưa chạm route → bổ sung seed/hành trình, xác minh flag và authentication.
- ZAP quan sát API export bị gọi qua button admin nhưng SAST không báo → không suy diễn an toàn; kiểm tra quyền và dữ liệu trả về.
- SAST chỉ ra DOM sink trong JavaScript bundle → dùng browser journey đi tới state có sink, rồi kiểm tra bằng test DOM phù hợp.
- ZAP tìm lỗi header/cookie/runtime configuration → đó là tín hiệu DAST bổ sung, không cần gắn ép vào một rule SAST tương đương.

Khi triage, ghi nguồn bằng chứng nào hỗ trợ kết luận và nguồn nào còn chưa kiểm chứng. **Không đóng finding SAST chỉ vì crawler chưa thể mở UI**, cũng không coi mọi alert từ crawler là lỗ hổng đã được xác minh.

## 11. Tích hợp khám phá JavaScript vào CI/CD

Một pipeline có thể phân tầng như sau:

```mermaid
flowchart LR
    A["Pull request"] --> B["Semgrep / CodeQL SAST"]
    B --> C["Build + unit/API tests"]
    C --> D["Deploy staging + seed fixtures"]
    D --> E["Guided Playwright journeys"]
    E --> F["ZAP browser-based discovery + passive scan"]
    F --> G["API inventory + coverage diff"]
    G --> H{"Đạt gate?"}
    H -->|Không| I["Sửa auth, scope, fixture hoặc lỗi"]
    I --> D
    H -->|Có| J["Active scans có phép / review release"]
```

### Giai đoạn 1 — Kiểm tra sớm

Ở PR, SAST tìm các mẫu mã nguy hiểm trong source và những thay đổi route/JS có khả năng ảnh hưởng bề mặt tấn công. Build và unit/integration tests xác minh app hoạt động. Những thay đổi trong router, feature flags và auth guard cần cập nhật inventory hoặc journey tests.

### Giai đoạn 2 — Khởi động ứng dụng test

Triển khai **artifact ứng viên** vào staging cô lập, ghi commit/image digest và active feature flags, tạo test accounts/fixtures. Kiểm tra readiness và route login thực sự. Chỉ khi login và dữ liệu mẫu đạt mới bắt đầu browser exploration.

### Giai đoạn 3 — Browser journeys và ZAP

Chạy các script định hướng hành trình đọc-only cho từng role, thu thập request/response metadata đã giảm thiểu dữ liệu nhạy cảm. Sau đó chạy browser-based spider và passive scan trong scope. Với môi trường hỗ trợ, có thể dùng ZAP Automation Framework hoặc pipeline tooling tương ứng để tái lập việc chạy; cấu hình add-on, browser và login cần khớp phiên bản đang dùng.

Các test **ghi dữ liệu** phải được tổ chức riêng, có rollback, giới hạn request và phê duyệt phạm vi; active scan thường cần chính sách và môi trường cô lập riêng hơn nữa.

### Giai đoạn 4 — Coverage và quality gate

| Tình huống | Kết luận / xử lý |
|---|---|
| Login không thành công hoặc toàn bộ traffic là `401` | **Scan chưa hoàn tất**; sửa auth, không công bố “0 lỗ hổng” |
| Các route/API quan trọng chưa được chạm tới | Ghi gap và owner; thêm seed, fixture hoặc test API |
| Crawler theo nhầm URL ngoài scope | Dừng, kiểm tra cấu hình scope và nguồn request |
| Browser journey thay đổi dữ liệu ngoài kế hoạch | Dừng, điều tra tác dụng phụ, reset fixture và sửa allowlist |
| Mọi journey đạt nhưng SAST có finding mới nghiêm trọng | Vẫn phải triage SAST; coverage browser không phủ nhận rủi ro mã nguồn |
| DAST có finding đã xác minh | Tạo issue có request/evidence đã redacted, tác động và bản sửa |
| Quét hoàn tất, coverage đạt ngưỡng, không có finding chưa xử lý theo policy | Tiếp tục theo quy trình; không gọi đó là chứng nhận an toàn tuyệt đối |

Một quality gate trưởng thành nên xét **sức khỏe scanner**, **độ bao phủ**, **kết quả security tests**, **mức rủi ro của finding đã xác minh** và **ngoại lệ có thời hạn**. Không lấy số URL thu được làm chỉ tiêu duy nhất.

### Quản lý artifacts và secrets

Báo cáo ZAP, HAR, Playwright trace, video, screenshot, console/network logs có thể chứa session cookie, access token, query chứa PII, email hoặc dữ liệu nội bộ. Cần:

- Chỉ thu thập thông tin thật sự cần cho bằng chứng và **redact ở nguồn** nếu có thể.
- Giới hạn quyền đọc và thời gian lưu artifact; mã hóa nơi lưu theo chính sách.
- Dùng tài khoản test quyền tối thiểu, secret store của CI và phiên sống ngắn.
- Không nhúng password, token vào file test hay repository; không print header/body chứa credential.
- Không dùng trạng thái đăng nhập của người thật hoặc bộ nhớ browser production.
- Đối với report gửi bên ngoài nhóm, thay ID thực bằng placeholder và kiểm tra lại đường dẫn có thể chứa token.

**Cảnh báo riêng:** Playwright tracing/recording và raw HAR thuận tiện cho debug nhưng có thể giữ toàn bộ dữ liệu xác thực. Nếu chưa có chính sách bảo mật artifact, ưu tiên tắt trace/screenshot mặc định và chỉ bật trong môi trường test với quyền truy cập đã kiểm soát.

## 12. Bài thực hành: lập kế hoạch khám phá một SPA quản lý đơn hàng

**Bối cảnh:** Staging của một ứng dụng Spring/Node.js phục vụ frontend SPA. Trang đầu trả HTML shell và bundle JS. Tài khoản `buyer_test` có hai đơn ở trạng thái `PENDING` và `DELIVERED`; tài khoản `support_test` có một đơn được phân công. Có các màn hình `/dashboard`, `/orders`, `/orders/{id}`, tab “Hoạt động” và modal “Hoàn tiền”. Chỉ được phép đọc dữ liệu trong phần discovery.

### Nhiệm vụ 1 — Viết scope an toàn

Ghi base URL, API origins được phép, tài khoản, role, fixtures và excluded actions. Phải loại khỏi auto-click các thao tác “Thanh toán”, “Xác nhận hoàn tiền”, “Xóa đơn”, “Gửi email”, “Đăng xuất”. Đặt giới hạn trạng thái/thời gian và tiêu chí dừng nếu login thất bại.

### Nhiệm vụ 2 — So traditional spider với browser-based spider

Chạy traditional spider chỉ trên seed public và ghi route/API tìm được. Sau đó dùng ZAP browser-driven mechanism trong phạm vi staging đã cấu hình, login bằng user test, ghi route/API mới được quan sát. Đừng chỉ so số URL; chỉ ra **trạng thái nào** xuất hiện nhờ JS.

### Nhiệm vụ 3 — Viết guided journey

Dùng Playwright:

1. Đăng nhập buyer bằng secret của môi trường test.
2. Mở menu “Đơn hàng” và xác nhận danh sách xuất hiện.
3. Chọn bộ lọc PENDING và xác minh state.
4. Mở chi tiết đơn `PENDING` và tab “Hoạt động”.
5. Quan sát modal “Hoàn tiền” nếu role/trạng thái cho phép, nhưng **không gửi** yêu cầu.
6. Ghi method + path template cho các API thuộc phạm vi được phép; không lưu query/body có PII.

### Nhiệm vụ 4 — Lập ma trận coverage

Lập bảng theo buyer/support/anonymous và các trạng thái. Đánh dấu **Đã thấy / Chưa kiểm tra / Không được phép**. Đối chiếu các API thực quan sát với OpenAPI hoặc danh mục endpoint được người phụ trách cung cấp. Bổ sung fixture hoặc guided journey cho gap chưa được bao phủ.

### Nhiệm vụ 5 — Chuyển thành test security

Chọn ba ca:

- Buyer A đọc chi tiết đơn thuộc A: trường hợp ALLOW.
- Buyer B truy cập cùng ID đơn của A: trường hợp DENY (BOLA/IDOR).
- User không có quyền gửi yêu cầu hoàn tiền: phải bị từ chối, không đổi trạng thái hoặc tạo giao dịch.

Chạy test trên staging có dữ liệu giả và quyền kiểm thử. Không dùng auto-spider để thực hiện hành động ghi.

### Nhiệm vụ 6 — Báo cáo và gate

Báo cáo: URL/route và API inventory, browser/role đã dùng, login health, fixture, các trạng thái đạt được, những gap, kết quả SAST/DAST và tình trạng phát hiện đã xác minh. Đề xuất fail pipeline nếu login fail, scope bị vi phạm, route quan trọng bị mất coverage hoặc security test quan trọng fail.

### Đáp án định hướng

- Nếu traditional spider chỉ thấy `/` và `/login`, còn browser-driven test quan sát `GET /api/orders` và `GET /api/orders/{id}`, phần tăng coverage là **API phát sinh từ JS và trạng thái sau đăng nhập**, không nhất thiết là hai “trang HTML mới”.
- Modal hoàn tiền có thể không đổi URL. Vẫn phải ghi nó là **trạng thái UI**, nhưng không mở rộng sang thao tác submit trong discovery.
- Một buyer không thấy `/admin/export` có thể là **đúng phân quyền**; để đánh giá bảo mật, cần test DENY thay vì ép crawler với buyer vào màn hình đó.
- Nếu login hết hạn và ứng dụng trở về `/login`, hàng trăm request sau đó không còn là bằng chứng đã crawl các route authenticated.
- ZAP/Playwright thấy request với ID đơn hàng không chứng minh quyền theo đối tượng; phải dùng phiên khác và xác minh response/side effect.
- Script Playwright điều hướng có chủ đích; spider có thể khám phá thêm state, nhưng cả hai cần inventory kỳ vọng để đo khoảng trống.

### Câu hỏi tự kiểm tra

1. **SPA đã trả HTTP 200 ở `/orders`; có chắc mọi nút và API được khám phá?** Không. Giao diện có thể yêu cầu login, dữ liệu, click hoặc lazy loading.
2. **Browser spider tự mở được 200 trạng thái, vậy DAST đã kiểm thử 200 lỗ hổng?** Không. Discovery và security tests là các hoạt động khác nhau.
3. **Khi một URL có ba tab khác nhau, nên đếm coverage thế nào?** Theo state/operation có ý nghĩa, không chỉ URL.
4. **Bật active scan ngay sau khi login là luôn an toàn?** Không. Active scan và cả browser click có thể kích hoạt thao tác ghi; phải giới hạn scope, dữ liệu và tác động.
5. **Cùng endpoint GraphQL phục vụ 20 operation, crawler thấy một URL. Có thể coi API coverage 100%?** Không. Cần inventory theo operation/field hoặc hành trình.
6. **Tại sao cần nhiều account/role?** Vì UI và API được truy cập khác nhau theo quyền, owner, tenant và trạng thái.
7. **Vì sao không lưu raw HAR vào artifact công khai?** HAR có thể chứa token, cookie, query, body và PII.
8. **Semgrep có finding ở route nhưng browser không đến được route đó. Được đóng finding không?** Không. Cần kiểm tra configuration/reachability, coverage và bằng chứng về đường mã; không thể suy từ failure của crawler.

## 13. Checklist trước khi xác nhận hoàn tất discovery

- [ ] Có phạm vi staging được cấp phép, URL origins, excluded paths và hành động đọc-only được phê duyệt.
- [ ] Đã xác minh browser thật sự đi qua proxy khi cần và request API thuộc scope được quan sát.
- [ ] Có seed URL, script login/role, fixtures và điều kiện xác nhận đã đăng nhập thành công.
- [ ] Đã đi qua các đường JavaScript cần thiết: navigation, tab, modal, bộ lọc, lazy loading và route động.
- [ ] Không để spider tự submit thanh toán, hoàn tiền, email, xóa hoặc thao tác ghi trên dữ liệu thật.
- [ ] Inventory ghi **route + state + role + endpoint operation**, không chỉ số URL.
- [ ] Đã chuẩn hóa ID, loại request lặp và đánh dấu API thuộc origin khác scope.
- [ ] Đã xác định các gap do login, data fixture, role, feature flag, service worker hoặc GraphQL/WebSocket.
- [ ] Có test quyền riêng cho các trường hợp ALLOW/DENY, không dùng browser exploration thay kiểm thử bảo mật.
- [ ] SAST và DAST được đối chiếu theo code path, artifact và hành trình, không dựa vào sự im lặng của scanner.
- [ ] Scanner lỗi, thiếu auth, scope sai và coverage thiếu được báo rõ, không gộp thành “0 finding”.
- [ ] Report, HAR, screenshot và trace được giảm thiểu dữ liệu nhạy cảm, phân quyền và giới hạn lưu trữ.
- [ ] Pipeline có điều kiện dừng, các quality gate hợp lý và khả năng chạy lại sau thay đổi UI/route/feature flag.

**Kết luận:** Đối với giao diện giàu JavaScript, DAST không chỉ là gửi request đến các URL lấy từ HTML. Cần **thực thi ứng dụng bằng browser**, đi qua các trạng thái UI, theo dõi API thực phát sinh và so độ bao phủ với một inventory nghiệp vụ đã xác định. ZAP giúp quan sát traffic và khám phá bề mặt tấn công; Playwright hoặc hành trình có định hướng giúp đến những trạng thái crawler generic bỏ sót; Semgrep/CodeQL bổ sung góc nhìn mã nguồn. Khi có ranh giới an toàn, dữ liệu test, nhiều vai trò và CI/CD kiểm chứng coverage rõ ràng, nhóm có thể biến việc khám phá SPA thành nền tảng đáng tin cậy cho các phép kiểm thử bảo mật tiếp theo.
