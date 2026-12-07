# Dữ liệu nhạy cảm trong bộ nhớ trình duyệt, URL và tài nguyên phía máy khách

## 1. Một lỗ hổng có thể nằm ngay sau khi API trả 200 OK

Giả sử một ứng dụng quản lý tài khoản có API xác thực trả access token và thông tin người dùng. Giao diện lấy token từ response, lưu nó vào `localStorage` để tiện sử dụng, đồng thời ghi object người dùng vào `console.log` lúc debug. Khi chuyển sang trang hồ sơ, ứng dụng gắn email và mã khôi phục vào query string của URL, rồi nhúng một script phân tích truy cập của bên thứ ba. Người dùng đăng xuất nhưng các bản ghi trong storage, cache hoặc đường dẫn từng mở vẫn chưa được xử lý theo chính sách.

Trong tình huống đó, **API có thể đã áp dụng HTTPS và xác thực đúng** mà dữ liệu vẫn có nguy cơ bị lộ **ở phía máy khách**. Đường rò rỉ không nhất thiết nằm trong một câu lệnh SQL hay HTTP response sai; nó có thể phát sinh khi **trình duyệt giữ, sao chép, đặt vào URL, hiển thị hoặc truyền tiếp dữ liệu nhạy cảm**.

Bài này thuộc chương **Bảo mật trình duyệt** của module **DEVSECOPS_SAST_DAST**. Module giúp phân biệt **SAST** (phân tích mã nguồn với Semgrep/CodeQL) và **DAST** (kiểm thử ứng dụng đang chạy bằng OWASP ZAP), đọc và xác minh findings, xử lý cảnh báo sai, đồng thời tích hợp các phép kiểm tra vào CI/CD. Với dữ liệu phía browser, SAST giúp tìm các thao tác lưu và truyền dữ liệu nguy hiểm; DAST cùng browser tests giúp quan sát **giá trị nào thực sự xuất hiện trong URL, network traffic, cookie, storage và tài nguyên tải về**.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân loại dữ liệu nhạy cảm và các vị trí mà browser có thể giữ lại: **JavaScript heap, DOM, Web Storage, IndexedDB, Cache Storage, HTTP cache, cookie, URL và lịch sử điều hướng**.
2. Giải thích vì sao **bộ nhớ tạm, sessionStorage, localStorage và HttpOnly cookie** có đặc tính bảo vệ khác nhau; không coi một nơi lưu bất kỳ là giải pháp tuyệt đối.
3. Nhận biết các đường lộ thông tin qua **query/path/fragment, Referer, link/redirect, analytics, tài nguyên tĩnh, source maps, Service Worker và third-party scripts**.
4. Thiết kế frontend/backend giảm thời gian tồn tại và số bản sao dữ liệu nhạy cảm, bảo vệ token và áp dụng cache policy phù hợp.
5. Xây dựng bài kiểm thử staging an toàn bằng browser developer tools, OWASP ZAP và kiểm thử tự động có dữ liệu giả.
6. Triage được **rò rỉ đã xác minh**, cảnh báo sai, thiếu coverage và những rủi ro nằm ngoài khả năng scanner tự động.
7. Đưa kiểm tra client-side exposure vào CI/CD, lưu báo cáo đã ẩn bí mật và tạo regression tests cho các trường hợp quan trọng.

## 2. Xác định dữ liệu nào cần được bảo vệ trong browser

Không phải mọi dữ liệu ở trình duyệt đều là bí mật. Độ nhạy phụ thuộc khả năng định danh, quyền truy cập, thời hạn hiệu lực, hợp đồng API và chính sách bảo vệ dữ liệu.

| Nhóm | Ví dụ | Nguy cơ nếu xuất hiện sai nơi |
|---|---|---|
**Credential và token** | Mật khẩu, OTP, access/refresh token, session ID, mã khôi phục, API key | Chiếm phiên/tài khoản hoặc sử dụng credential ngoài dự kiến. |
**Thông tin cá nhân** | Email, số điện thoại, địa chỉ, thông tin sức khỏe, số định danh | Lộ quyền riêng tư, theo dõi hoặc tái nhận diện. |
**Dữ liệu có kiểm soát quyền** | Hóa đơn, số dư, hồ sơ nhân sự, tài liệu tenant khác | Lộ dữ liệu ngoài role, object/tenant authorization. |
**Thông tin nội bộ** | URL admin, cấu hình private, stack trace, khóa cấu hình build | Giúp suy luận cấu trúc hệ thống hoặc lộ bí mật. |
**Dữ liệu suy ra được** | Mã đơn hàng gắn với người dùng, trạng thái điều trị, giá nội bộ | Có thể trở nên nhạy cảm khi kết hợp với dữ liệu khác. |
**Thông tin không nhạy cảm** | Theme, ngôn ngữ giao diện, chế độ hiển thị công khai | Có thể lưu ở client nếu chính sách cho phép; vẫn cần xét tính toàn vẹn. |

### 2.1. Nguồn dữ liệu không chỉ là trường nhập mật khẩu

Dữ liệu nhạy cảm có thể đến từ:

- Form login, đổi mật khẩu, xác thực hai yếu tố và form hồ sơ.
- Response JSON từ API sau xác thực, kể cả **trường mà giao diện không hiển thị**.
- URL callback sau login, link mời, password reset hoặc deep link.
- Token được SDK xác thực lưu/đổi mới.
- Dữ liệu được đưa qua `postMessage`, BroadcastChannel, Web Worker hoặc Service Worker.
- Script cấu hình runtime, HTML render sẵn dữ liệu (server-side rendering/hydration), static assets hoặc bundle JavaScript.
- Ứng dụng offline/PWA lưu các response, file hoặc thông điệp cũ.

SAST phải tìm **nguồn → biến đổi → vị trí lưu/truyền/hiển thị**. DAST phải kiểm chứng một đường chạy **thực sự có chứa giá trị nhạy cảm trong ngữ cảnh kiểm thử**.

## 3. Bản đồ các vùng dữ liệu phía client

```mermaid
flowchart TD
    A["Form / API response / auth callback"] --> B["JavaScript runtime và DOM"]
    B --> M["Biến, state, closure, heap"]
    B --> U["URL / history / navigation"]
    B --> W["localStorage / sessionStorage"]
    B --> I["IndexedDB / Cache Storage / Service Worker"]
    B --> C["Cookie / HTTP cache"]
    B --> S["Console / telemetry / third-party script"]
    U --> N["Log server, analytics, link, Referer theo chính sách"]
    I --> O["Offline resources và dữ liệu đã lưu"]
    C --> R["Request tiếp theo / cache"]
```

Sơ đồ thể hiện **những đường dữ liệu có thể đi qua**, không có nghĩa một ứng dụng tự động dùng tất cả chúng. Từng vị trí có vòng đời, scope và cơ chế kiểm soát khác nhau.

### 3.1. So sánh nơi lưu

| Nơi giữ dữ liệu | Vòng đời/đặc tính thường gặp | Rủi ro và giới hạn |
|---|---|---|
**Biến JavaScript/React state** | Trong heap khi trang/ứng dụng hoạt động; có thể tiếp tục tồn tại qua closure, component, cache thư viện. | Script đang chạy trong origin có thể đọc giá trị nếu code trao quyền; XSS có thể khai thác dữ liệu/khả năng gọi API. |
**DOM và HTML attributes** | Tồn tại khi node còn trong trang; có thể thấy trong Elements/DOM snapshot. | Dữ liệu đưa vào `data-*`, hidden input hoặc HTML render vẫn hiện diện trong client. |
**sessionStorage** | Gắn với origin và ngữ cảnh tab; thường tồn tại qua reload, có thể được khôi phục trong một số trường hợp. | JavaScript cùng origin đọc được; không bảo đảm mất hoàn toàn khi đóng tab hoặc logout. |
**localStorage** | Theo origin và có tính bền vững qua phiên trình duyệt nếu không bị xóa. | Dễ bị script cùng origin truy cập; lưu token lâu làm tăng thời gian phơi lộ. |
**IndexedDB** | Cơ sở dữ liệu trình duyệt có khả năng lưu object/blob tương đối lớn, tồn tại qua phiên. | Có thể lưu PII, file hoặc response cũ; cần lifecycle và xóa theo user. |
**Cache Storage API** | Cache do page/Service Worker quản lý; có thể lưu request/response. | Response JSON có dữ liệu riêng tư có thể được cache nếu code làm vậy. |
**HTTP cache** | Browser và các cache khác tuân theo HTTP caching directives, phụ thuộc loại response. | Response nhạy cảm có thể được giữ hoặc tải lại từ cache nếu policy không phù hợp. |
**Cookie** | Theo domain/path/expiry và thuộc tính bảo vệ, gửi theo quy tắc cookie. | Cookie không HttpOnly có thể đọc qua JS; cookie HttpOnly vẫn được browser gửi khi request phù hợp. |
**URL, history và referrer** | Có thể xuất hiện ở thanh địa chỉ, lịch sử, bookmark, log, analytics hoặc đường điều hướng. | Query/path dễ lan truyền tới nhiều hệ thống; fragment có tính chất khác nhưng không phải kho bí mật. |

**Không có một lựa chọn “luôn an toàn nhất” cho mọi loại dữ liệu.** Với credential phiên, kiến trúc BFF và cookie `HttpOnly` thường giảm nhu cầu giữ token trong JavaScript, nhưng vẫn phải bảo vệ CSRF, XSS và authorization tại server. Với dữ liệu offline có chủ đích, có thể cần IndexedDB/Cache Storage cùng chính sách lưu/xóa rõ ràng.

## 4. Dữ liệu nhạy cảm trong bộ nhớ JavaScript và DOM

### 4.1. “Chỉ giữ trong memory” giúp gì?

Một ứng dụng có thể chỉ giữ access token trong memory để tránh lưu token bền vững trên `localStorage`. Cách này **giảm các bản sao tồn tại lâu** và có thể giảm nguy cơ lấy token sau khi tab bị đóng, nhưng không tạo một vùng nhớ bí mật chống mọi script:

- JavaScript hợp lệ hoặc mã bị chèn bởi XSS chạy trong origin có thể khai thác API/DOM/state tùy quyền thực thi.
- Token có thể bị giữ qua closure, cache của state management, debugger hoặc đối tượng không được giải phóng ngay.
- Browser/tab có thể được khôi phục hoặc giữ trong **back-forward cache (BFCache)** theo quy tắc browser/phiên bản; không nên dựa vào điều hướng để xóa dữ liệu.
- JavaScript không bảo đảm xóa sạch byte khỏi mọi bản sao trong bộ nhớ; `variable = null` chỉ bỏ một tham chiếu theo ngữ nghĩa ngôn ngữ.

**Nguyên tắc:** giữ dữ liệu trong bộ nhớ **đúng nơi, đúng thời gian và đúng nhu cầu**, không tự gán nhãn memory-only là miễn nhiễm XSS.

### 4.2. Dữ liệu không cần hiển thị thì đừng đưa xuống browser

Một API trả:

```json
{
  "id": "user-test-17",
  "displayName": "Tài khoản thử",
  "email": "lab-user@example.test",
  "passwordHash": "<internal-value>",
  "resetToken": "<internal-value>"
}
```

Ngay cả khi frontend chỉ render `displayName`, **response đã truyền những trường khác tới client**. Sửa bằng DTO/response contract theo allowlist ở backend, không chỉ xóa trường khỏi UI hay dùng CSS ẩn.

Ví dụ response công khai tối thiểu:

```json
{
  "id": "user-test-17",
  "displayName": "Tài khoản thử"
}
```

Các giá trị trên là **dữ liệu giả**, không đại diện cho credential thật. Phải kết hợp quyền theo **object/tenant**: DTO ít trường không tự khắc phục việc API trả thông tin của sai người dùng.

### 4.3. Hidden input, DOM attribute và hydration data không phải nơi an toàn

```html
<!-- Ví dụ KHÔNG AN TOÀN: giá trị nhạy cảm vẫn ở DOM. -->
<input type="hidden" id="session-token" value="LAB_ONLY_TOKEN">
<div id="app" data-reset-code="LAB_ONLY_RESET_CODE"></div>
```

`type="hidden"` chỉ ẩn giao diện. Giá trị vẫn có thể bị đọc bởi JavaScript, DOM inspector, browser extension hoặc script bên thứ ba chạy trong page. Tương tự, JSON được nhúng trong script hydration của SSR/SPA vẫn là **dữ liệu client đã nhận**, dù không xuất hiện trên màn hình.

Biện pháp tốt hơn là **không render bí mật xuống HTML**, lấy dữ liệu công khai theo quyền hoặc thực hiện thao tác nhạy cảm qua backend đã xác thực.

### 4.4. `console.log` và công cụ phát hiện lỗi

```javascript
// Không an toàn: request object có thể chứa password, OTP hoặc token.
console.debug("login payload", loginRequest);
console.info("profile response", profileResponse);
// Một SDK telemetry có thể tự thu thập breadcrumbs hoặc HTTP traces.
```

Console log có thể xuất hiện trong browser DevTools, extension, remote debug hoặc được SDK ghi lại theo cấu hình. Tránh log nguyên object nhạy cảm. Structured logging **vẫn có thể làm lộ** nếu các field được gửi không qua allowlist. Mọi capture lỗi, replay phiên và analytics đều cần chính sách lọc dữ liệu.

## 5. Web Storage: localStorage và sessionStorage

### 5.1. Đặc tính kỹ thuật quan trọng

**`localStorage`** và **`sessionStorage`** thuộc Web Storage API, lưu chuỗi key/value mà JavaScript cùng origin có quyền truy cập theo chính sách trình duyệt. Chúng không tự mã hóa hay bảo vệ credential khỏi script đang chạy trong origin.

- `localStorage` thường tồn tại qua lần đóng/mở tab và phiên browser cho đến khi bị xóa hoặc browser áp chính sách dữ liệu.
- `sessionStorage` gắn với tab/ngữ cảnh trình duyệt và origin; reload thường không xóa nó; một số hành vi sao chép/khôi phục tab có thể ảnh hưởng tới kỳ vọng “đóng tab là mất”.
- Cả hai có thể bị đọc/ghi bởi JavaScript trong trang có quyền tương ứng; chúng không có cờ tương đương `HttpOnly`.
- Chúng có thể bị ảnh hưởng bởi private mode, storage partitioning, quota và chính sách người dùng; không dùng khác biệt đó làm biện pháp bảo mật duy nhất.

### 5.2. Mẫu rủi ro với token

```javascript
// Cố ý KHÔNG AN TOÀN: lưu access/refresh token bền vững.
localStorage.setItem("access_token", loginResult.accessToken);
localStorage.setItem("refresh_token", loginResult.refreshToken);

// Giá trị có thể được lấy bởi script cùng origin.
const token = localStorage.getItem("access_token");
```

Một XSS, dependency JavaScript bị xâm phạm hoặc script bên thứ ba được đưa vào trang có thể có **cơ hội tiếp cận** những giá trị này, tùy ngữ cảnh thực thi. Đổi tên key thành chuỗi ngẫu nhiên hoặc Base64/mã hóa bằng khóa cũng nằm trong JavaScript **không bảo đảm bí mật** trước code chạy cùng origin.

Giảm rủi ro bằng thiết kế: nếu phù hợp, dùng **Backend-for-Frontend (BFF) + cookie session HttpOnly**, hoặc giữ token ở nơi có vòng đời giới hạn với cơ chế bảo vệ phù hợp cho client type. Đánh giá token lifetime, rotation, CSP, XSS hardening và logout cùng nhau; không chỉ thay một API lưu trữ.

### 5.3. Khi nào Web Storage phù hợp?

Ví dụ với tùy chọn theme:

```javascript
// Dữ liệu không nhạy cảm, có thể lưu nếu policy ứng dụng cho phép.
localStorage.setItem("preferred-theme", "dark");
const theme = localStorage.getItem("preferred-theme") ?? "light";
```

Ngay với dữ liệu không nhạy cảm, **không tin tưởng giá trị lấy lại từ storage** để quyết định quyền hoặc cấu hình bảo mật: client có thể tự sửa. Backend phải xác định role, tenant và quyền dựa trên nguồn đã xác minh.

## 6. IndexedDB, Cache Storage, Service Worker và chế độ offline

### 6.1. IndexedDB dễ trở thành bản sao dữ liệu nghiệp vụ

Ứng dụng có thể lưu:

- Lịch sử tìm kiếm, hồ sơ người dùng hoặc tài liệu offline.
- Bản nháp biểu mẫu chưa gửi, có thể chứa PII.
- Response JSON được đồng bộ từ server và cập nhật sau khi mạng trở lại.
- Hàng đợi mutation được gửi lại sau reconnect.

Nếu A đăng xuất rồi B đăng nhập trên cùng profile, ứng dụng phải tránh để B đọc bản sao dữ liệu của A từ IndexedDB. Việc chỉ **xóa access token** không tự xóa tất cả object stores.

Thiết kế cần gắn dữ liệu cache theo **user/tenant và phiên bản schema**, giới hạn những loại dữ liệu được offline và thực hiện quy trình dọn phù hợp khi đổi tài khoản, logout hoặc thu hồi quyền. Với thiết bị dùng chung, nên cân nhắc không lưu offline dữ liệu nhạy cảm.

### 6.2. Cache Storage có thể giữ response HTTP

Một Service Worker có thể làm:

```javascript
// CỐ Ý RỦI RO: ví dụ không nên dùng cho response cá nhân.
self.addEventListener("fetch", event => {
  if (event.request.url.includes("/api/profile")) {
    event.respondWith(
      caches.open("app-cache").then(async cache => {
        const response = await fetch(event.request);
        await cache.put(event.request, response.clone());
        return response;
      })
    );
  }
});
```

Nếu response `/api/profile` chứa dữ liệu riêng của A, bản sao có thể tiếp tục nằm trong Cache Storage sau khi A logout nếu code không quản lý vòng đời. Việc sử dụng Service Worker và chiến lược offline cần xét **request credentials, URL key, user context và chính sách xóa**.

**Cách ưu tiên:** không cache response cá nhân trừ khi có yêu cầu offline được phê duyệt; dùng network-only cho endpoint nhạy cảm và kiểm thử lại khi đổi account. Không coi `Cache-Control: no-store` là công tắc tự xóa mọi mục được JavaScript chủ động ghi vào Cache Storage; lập trình viên có thể cần kiểm soát cache tại tầng Service Worker một cách riêng.

### 6.3. Các bước kiểm tra PWA/offline

1. Đăng nhập User A bằng fixture staging; truy cập màn hình chứa dữ liệu thử riêng.
2. Xác nhận tài nguyên nào được cache qua Application/Storage và Service Worker.
3. Đăng xuất; xem app có gỡ dữ liệu A khỏi các cache cần gỡ theo policy không.
4. Đăng nhập User B trong **cùng profile thử nghiệm**; thử mở các màn hình và chế độ offline được hỗ trợ.
5. Xác minh B không thấy dữ liệu riêng của A qua màn hình, cache hoặc request offline.
6. Đối chiếu log/traffic với state chuyển tài khoản, không suy luận từ “trang không hiện gì”.

Đừng xóa cache ứng dụng trong bước chuẩn bị nếu mục tiêu là phát hiện cache rò rỉ còn sót từ phiên trước.

## 7. Cookie phiên: HttpOnly, Secure và SameSite

### 7.1. Vì sao HttpOnly cookie khác với localStorage?

**HttpOnly** ngăn JavaScript trong trang đọc trực tiếp giá trị cookie thông qua các API như `document.cookie`. Nếu backend giữ token/phiên phía server và browser chỉ giữ cookie HttpOnly, các script trong page không cần tiếp cận raw session token để gọi API.

Ví dụ header từ backend:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<opaque-test-session-id>; Secure; HttpOnly; Path=/; SameSite=Lax
Cache-Control: no-store
```

Đây là **header minh họa**: tiền tố `__Host-` có các điều kiện riêng, gồm cookie Secure, Path=/ và không đặt Domain; server thực cần tuân thủ các quy tắc cookie của browser. Giá trị session phải được sinh/quản lý ngẫu nhiên theo thiết kế, không dùng chuỗi ví dụ.

| Thuộc tính | Ý nghĩa | Không tự giải quyết |
|---|---|---|
`HttpOnly` | JS page không đọc cookie qua `document.cookie`. | XSS vẫn có thể thực hiện thao tác thay user trong phiên hoặc đọc response mà script có quyền. |
`Secure` | Browser chỉ gửi cookie qua kênh được coi là an toàn theo quy tắc cookie. | Không tự bảo vệ khỏi XSS hay lộ dữ liệu qua response. |
`SameSite` | Kiểm soát gửi cookie trong các ngữ cảnh cross-site nhất định. | Không thay thế toàn bộ chống CSRF theo threat model. |
`Path` | Giới hạn phạm vi path mà cookie có thể được gửi. | Không phải ranh giới truy cập bảo mật giữa các ứng dụng cùng origin. |
`Domain` | Quyết định phạm vi host/subdomain cho cookie. | Domain quá rộng có thể tạo rủi ro chia sẻ cookie giữa subdomain. |
`Max-Age`/`Expires` | Thời hạn cookie ở browser. | Logout và invalidation ở server vẫn cần thiết. |

### 7.2. Cookie vẫn tự đính kèm vào request

HttpOnly **không làm browser ngừng gửi cookie**. Với thao tác thay đổi trạng thái dùng cookie-auth, cần bảo vệ CSRF phù hợp: ví dụ anti-CSRF token, xác minh Origin/Referer theo chính sách, SameSite, thiết kế method/endpoint và các biện pháp của framework. CORS **không thay thế** CSRF protection cho mọi request; một số request có thể được gửi từ origin khác dù script không đọc được response.

### 7.3. Logout: hủy cookie và trạng thái server

Đăng xuất đúng thường cần:

- Vô hiệu hóa session/token phía server theo chính sách, không chỉ xóa cookie ở client.
- Xóa/expire cookie với đúng các thuộc tính Path/Domain liên quan.
- Làm sạch state và dữ liệu cache thuộc về account cũ theo yêu cầu sản phẩm.
- Xem lại các thiết bị/phiên khác và token còn hiệu lực theo kiến trúc; access token tự chứa có thể vẫn hợp lệ tới expiry nếu không có cơ chế revocation tương ứng.

Nếu chỉ gọi `localStorage.clear()` hoặc `location.reload()`, việc đó không tự hủy session phía backend.

## 8. URL không phải nơi lưu bí mật

Một URL có thể được sao chép vào **history, bookmark, screenshot, browser sync, reverse proxy/server logs, công cụ analytics, báo cáo lỗi hoặc link gửi cho người khác**. Với phần path/query, URL còn có thể xuất hiện trong thông tin `Referer` khi browser điều hướng/tải tài nguyên, phụ thuộc **Referrer-Policy** và cơ chế browser.

### 8.1. So sánh path, query và fragment

| Vị trí | Ví dụ minh họa | Cần biết |
|---|---|---|
Path | `/accounts/email-test@example.test` | Được gửi trong request URL tới server; dễ xuất hiện trong log và route metrics. |
Query | `/reset?code=LAB_ONLY_CODE` | Được gửi tới server; có thể hiện trong history, logs và referrer theo policy. |
Fragment | `/callback#access_token=LAB_ONLY_TOKEN` | Fragment **không được gửi trong HTTP request target thông thường** và không được đưa vào Referer theo cơ chế referrer của browser; nhưng JavaScript trang, history, browser extensions và screenshot vẫn có thể truy cập/hiển thị. |
Userinfo | `https://user:pass@example.test/` | Tránh nhúng credential trong URL; hỗ trợ và xử lý khác nhau giữa client/browser. |

**Không khẳng định fragment sẽ tự gửi tới server hoặc có mặt trong HTTP Referer.** Ngược lại, cũng không coi fragment là kho bí mật: trang có thể đọc `location.hash`, script bên thứ ba chạy trên page cũng có khả năng đọc và ứng dụng có thể vô tình đưa giá trị đó vào telemetry.

### 8.2. Một URL lỗi thiết kế

```javascript
// Ví dụ KHÔNG AN TOÀN: đặt dữ liệu cá nhân/credential vào query.
const url = new URL("/reports/view", location.origin);
url.searchParams.set("email", currentUser.email);
url.searchParams.set("sessionToken", authToken);
location.assign(url.toString());
```

Ngay cả khi truy cập bằng HTTPS, query vẫn đi qua hệ thống server, proxy, logging và có thể được ghi nhận ở nhiều thành phần khác. HTTPS bảo vệ dữ liệu **trên đường truyền**, không xóa URL khỏi lịch sử/analytics hoặc log phía server.

### 8.3. Thiết kế URL thay thế

- Dùng **resource ID/slug không nhạy cảm** trong URL và server kiểm tra quyền theo user/object.
- Nếu cần thao tác chứa dữ liệu nhạy cảm, gửi body qua HTTPS ở operation phù hợp; tránh cache/log body nhạy cảm.
- Không nhúng password, session token, API key hoặc PII không cần thiết vào path/query.
- Với link mời/khôi phục bắt buộc mang token một lần, giới hạn thời hạn, phạm vi quyền và khả năng sử dụng lại; không lưu token ngoài nhu cầu và áp dụng referrer/cache/log policy chặt.
- Xem xét màn hình tiếp nhận link chuyển token một lần thành session/operation server-side, sau đó điều hướng về URL không chứa token.

Đổi `/user/email@example.test` thành `/user/12345` không tự làm API an toàn nếu ID đoán được và server không kiểm tra authorization.

### 8.4. Referrer-Policy và tải tài nguyên bên thứ ba

Một trang nhạy cảm có thể đặt:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
```

`no-referrer` yêu cầu browser không gửi header `Referer` cho điều hướng/request từ ngữ cảnh đó. Có các policy khác, chẳng hạn `strict-origin-when-cross-origin`, với hành vi chia sẻ mức URL khác nhau; **phải kiểm tra policy đang áp dụng và browser thực tế**. Referrer-Policy **không xóa query khỏi log của chính máy chủ đích ban đầu**, không xóa browser history và không ngăn script chạy trên trang đọc `location.href`.

Trang dùng analytics, chat widget, font/CDN hoặc tracking pixel nên được review vì **request được gửi tới bên thứ ba** và **script bên thứ ba được chạy trong trang** là hai bề mặt dữ liệu khác nhau.

## 9. OIDC/OAuth callback và token trong URL

Trong đăng nhập OIDC dùng Authorization Code + PKCE, authorization server thường redirect về callback với **authorization code ngắn hạn** và `state`. Đây là một bước chuẩn của flow, **không đồng nghĩa mọi query chứa `code` đều là lỗi**. Tuy nhiên, code là dữ liệu nhạy cảm cần có vòng đời và logging phù hợp.

### 9.1. Ví dụ callback rút gọn

```http
HTTP/1.1 302 Found
Location: https://staging.example.test/auth/callback?code=<redacted-code>&state=<redacted-state>
Cache-Control: no-store
```

Client hoặc BFF phải xác minh `state`, xử lý code exchange đúng với PKCE và cơ chế client authentication áp dụng, tránh log code/token và không để tài nguyên bên thứ ba nhận URL callback đầy đủ.

Sau khi callback đã được xử lý và logic cho phép, ứng dụng có thể **điều hướng hoặc thay lịch sử URL** để không giữ code ở thanh địa chỉ:

```javascript
// Minh họa: chỉ sau khi callback đã xử lý và ràng buộc state đúng.
const cleanUrl = new URL("/app", window.location.origin);
window.history.replaceState(null, "", cleanUrl.pathname);
```

Việc gọi `replaceState` **không thu hồi code/token, không chắc xóa mọi bản log đã ghi trước đó và không thay cho PKCE/state validation**. Các IdP/client SDK có thể tự quản lý callback; không thêm đoạn này tùy tiện nếu làm hỏng logic của SDK.

### 9.2. Vì sao không nên dùng implicit-style access token trong fragment?

Access token đưa thẳng về browser trong URL fragment có thể bị JavaScript và các thành phần trong page tiếp cận, dù fragment không đi trong HTTP request thông thường. Với ứng dụng hiện đại, nên đánh giá kiến trúc đăng nhập theo **Authorization Code + PKCE**, phù hợp client type và hướng dẫn an toàn của identity provider, thay vì đưa token vào URL để “dễ đọc”.

**Không dùng ID token thay access token** để gọi API chỉ vì cả hai có thể có dạng JWT. Không lưu token trong query/string để truyền giữa các trang; cần thiết kế session/token theo boundary.

## 10. Dữ liệu đi qua script, iframe và các API giao tiếp của browser

### 10.1. Third-party script có quyền chạy trong page

Một script được nhúng:

```html
<!-- Minh họa vị trí tích hợp script; URL là tên miền ví dụ. -->
<script src="https://analytics.example.test/track.js"></script>
```

Nếu script được thực thi trong ngữ cảnh của trang, nó có thể tương tác với DOM và nhiều Web APIs mà page có quyền sử dụng, tùy các chính sách áp dụng. **CORS không biến script bên thứ ba đang thực thi trên trang thành một tiến trình không đáng tin không có quyền đọc dữ liệu page**. Chính sách cho phép script là một quyết định tin cậy quan trọng.

Biện pháp:

- Giảm số script ngoài, dùng dependency và nguồn tải đã được đánh giá.
- Áp CSP thực tế, hạn chế nguồn script, tránh inline script không cần thiết.
- Với script tĩnh phù hợp, có thể cân nhắc **Subresource Integrity (SRI)** cùng version pinning; SRI không tự quyết định script có đáng tin ở mức nghiệp vụ.
- Gỡ PII/credential khỏi DOM và global state nếu không cần.
- Giới hạn telemetry và session replay, cấu hình masking/consent/retention theo chính sách.
- Test chính xác request tới vendor nào được gửi và field nào xuất hiện, không dựa vào tuyên bố “analytics chỉ thu page view”.

### 10.2. `postMessage` cần kiểm soát origin và đối tượng nhận

```javascript
// KHÔNG AN TOÀN nếu message chứa dữ liệu nhạy cảm:
otherWindow.postMessage({ token: accessToken }, "*");
```

Với thông điệp cần trao đổi, hãy truyền **dữ liệu tối thiểu**, xác định `targetOrigin` cụ thể và phía nhận phải xác minh `event.origin` cùng `event.source` theo thiết kế:

```javascript
const trustedOrigin = "https://widget.staging.example.test";
otherWindow.postMessage({ event: "ready", version: 1 }, trustedOrigin);

window.addEventListener("message", event => {
  if (event.origin !== trustedOrigin || event.source !== otherWindow) {
    return;
  }
  // Chỉ xử lý schema thông điệp không chứa secret đã được cho phép.
  if (event.data?.event === "ready") {
    renderWidgetStatus();
  }
});
```

Code trên là **khung minh họa**; `otherWindow` và `renderWidgetStatus` cần được định nghĩa trong ứng dụng. Không dùng `*` làm target origin cho dữ liệu nhạy cảm. Việc kiểm tra `event.origin` đúng không tự bảo vệ nếu ứng dụng gửi token vào message hoặc target window không còn như mong đợi.

### 10.3. BroadcastChannel, Web Worker và iframe

Mọi cơ chế giao tiếp cần xét **ai có quyền tham gia kênh, principal nào đang đăng nhập và dữ liệu nào được truyền**. Một BroadcastChannel dùng tên chung có thể gây nhầm sự kiện chuyển account giữa nhiều tab trong cùng origin. Worker có thể giúp tách công việc xử lý nhưng không phải kho lưu credential tuyệt đối an toàn. Với iframe, cân nhắc `sandbox`, origin, `allow` và contract `postMessage`; không đưa token vào URL iframe.

### 10.4. XSS liên quan nhưng không đồng nghĩa lộ storage

XSS có thể đọc dữ liệu JS/DOM phù hợp với quyền của script, gửi request được xác thực hoặc quan sát response. **Chuyển token từ localStorage sang HttpOnly cookie giúp giảm một đường lấy raw token**, nhưng không làm XSS vô hại. Phòng vệ cần gồm output encoding, tránh DOM sinks nguy hiểm, framework safe templating, CSP theo threat model, dependency review và server-side authorization.

## 11. Tài nguyên phía client: JavaScript bundle, source map và file tĩnh

### 11.1. Bất kỳ thứ gì được gửi về browser đều có thể bị xem

Frontend bundle, HTML, CSS, image, manifest, JSON cấu hình và tài nguyên được tải bởi client đều là **tài nguyên mà người dùng/agent có thể truy cập**. Đừng đặt bí mật thực vào:

- Biến môi trường frontend được nhúng vào build.
- Object JavaScript `window.__APP_CONFIG__` hoặc HTML data/hydration.
- Comment trong JS, source map hoặc file debug được publish.
- Tài nguyên JSON công khai được coi là “ẩn vì không có link”.
- Tên file/đường dẫn chứa token hoặc mã khôi phục.

```javascript
// CỐ Ý SAI: bí mật backend không được đưa vào bundle frontend.
const paymentProviderSecret = "LAB_ONLY_NOT_A_REAL_SECRET";
const publicApiOrigin = "https://api.staging.example.test"; // Khác: public URL có thể hợp lệ.
```

**Public API URL không mặc nhiên là secret.** Nhưng credential, khóa ký, private API key hay token dài hạn **không thể được bảo vệ** bằng cách minify hoặc tree-shake nếu vẫn nằm trong artifact mà browser tải.

### 11.2. Source maps: phục vụ debug nhưng cần chính sách phát hành

Source maps có thể giúp ánh xạ mã build đã minify về nguồn để debug. Nếu được phát hành công khai, chúng có thể **tiết lộ cấu trúc, đường dẫn, tên hàm hoặc nội dung source** tùy cách sinh map. Điều đó không có nghĩa “source map = lỗ hổng” trong mọi dự án; rủi ro phụ thuộc nội dung và tính công khai.

Kiểm tra:

1. Build production/staging đang sinh source maps loại nào?
2. File `.map` có thể được tải từ public CDN/web server không?
3. Có chứa dữ liệu nội bộ, đường dẫn hoặc literal secret thật không?
4. Hệ thống báo lỗi có thể upload private source maps vào kho được kiểm soát thay vì public không?
5. Có guardrail chặn secret trong artifact trước khi deploy không?

**Ẩn source map không làm an toàn một secret đã được hardcode trong bundle**. Cần loại bí mật khỏi code client ngay từ thiết kế.

### 11.3. Manifest, Service Worker và precache list

PWA thường có asset manifest và precache list. Nếu cấu hình build vô tình đưa `/api/profile`, report JSON hoặc file user-specific vào danh sách precache, dữ liệu nhạy cảm có thể được lưu offline hoặc truy cập trái mong đợi. Review **file list và cache strategy**, không chỉ kiểm tra trang HTML chính.

### 11.4. Download, object URL và clipboard

Các luồng export CSV/PDF, `Blob`, `URL.createObjectURL`, copy-to-clipboard hoặc file download cũng có thể giữ dữ liệu sau khi tab đổi trang:

- Chỉ cho user tải tài liệu họ được phép; không để URL download không có kiểm soát quyền.
- Với object URL, gọi `URL.revokeObjectURL` khi không còn cần để giảm vòng đời tham chiếu; việc đó **không thu hồi file mà người dùng đã tải**.
- Không tự động copy token/mã khôi phục sang clipboard mà không có yêu cầu nghiệp vụ rõ.
- Kiểm soát tên file/metadata và quyền truy cập downloads trên thiết bị dùng chung.
- Không lưu file nhạy cảm vào thư mục công khai hoặc client cache chỉ để tiện debug.

## 12. HTTP cache và BFCache: giới hạn của một header

### 12.1. Response nhạy cảm nên có cache policy phù hợp

Với tài nguyên tài khoản riêng/response chứa dữ liệu nhạy cảm, ví dụ server có thể gửi:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Referrer-Policy: no-referrer
X-Content-Type-Options: nosniff

{"displayName":"Tài khoản thử","accountStatus":"active"}
```

`Cache-Control: no-store` hướng dẫn cache tuân thủ HTTP không lưu response tương ứng. Nó **khác với `no-cache`**, vốn cho phép lưu nhưng yêu cầu tái xác nhận trước khi sử dụng. `private` chủ yếu giới hạn shared caches; nó không tương đương `no-store`.

Không dùng `no-store` một cách máy móc cho mọi tài nguyên tĩnh công khai: JS/CSS đã version hóa có thể được cache lâu theo thiết kế. Hãy phân loại **response chứa dữ liệu người dùng** với **asset công khai**.

### 12.2. Cache Storage và BFCache không thể kết luận chỉ từ HTTP headers

HTTP cache, Cache Storage API và BFCache là **các cơ chế khác nhau**. Một trang có `no-store` vẫn cần được đánh giá theo browser/version và cấu hình nếu muốn biết nó có thể được giữ/khôi phục trong lịch sử điều hướng hay không; chính sách BFCache hiện đại có những khác biệt và thay đổi theo trình duyệt. Đừng khẳng định “no-store luôn xóa mọi dữ liệu khi Back”.

Với nội dung riêng tư, cần:

- Áp server-side authorization khi thực hiện lại request.
- Không để UI hiển thị stale user A trong phiên B, kể cả sau Back/Forward.
- Lắng nghe lifecycle phù hợp và refresh/redact dữ liệu khi khôi phục nếu thiết kế yêu cầu.
- Test bằng browser thật trong các tình huống đổi account, logout, offline và BFCache, không chỉ nhìn response header.

### 12.3. Service Worker có thể sống lâu hơn tab

Service Worker có vòng đời và quyền quản lý cache riêng. Đóng tab hoặc reload không nhất thiết xóa registration/cache. Khi logout, chính sách dữ liệu có thể yêu cầu xóa dữ liệu user trong Cache Storage/IndexedDB, hủy subscription hoặc thay đổi namespace cache; tránh xóa asset công khai không cần thiết và làm hỏng offline behavior hợp lệ.

## 13. Kiến trúc giảm phơi lộ: ví dụ BFF và response theo allowlist

Một mô hình dành cho web app có backend tin cậy:

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant W as BFF / Web backend
    participant AS as Identity Provider
    participant API as Resource API
    B->>W: Bắt đầu đăng nhập
    W-->>B: Redirect tới AS (state, PKCE theo flow)
    B->>AS: Đăng nhập bằng tài khoản thử
    AS-->>B: Redirect authorization code
    B->>W: Callback code + state
    W->>AS: Đổi code lấy token qua back channel
    AS-->>W: Token theo policy
    W-->>B: Session cookie Secure + HttpOnly
    B->>W: GET /app/profile (cookie)
    W->>API: Gọi API với access token lưu phía backend
    API-->>W: Response có dữ liệu được cấp quyền
    W-->>B: DTO công khai tối thiểu, no-store khi cần
```

### 13.1. Ý nghĩa của thiết kế

- Browser không cần giữ raw access/refresh token trong localStorage nếu BFF quản lý chúng theo thiết kế.
- Web backend kiểm tra session; API/resource server vẫn phải kiểm tra token và authorization đúng object.
- Cookie HttpOnly giúp giảm khả năng JS đọc **giá trị cookie**, nhưng XSS/CSRF vẫn cần biện pháp riêng.
- BFF chọn response DTO theo quyền, không trả toàn bộ entity/claims nhạy cảm.
- Cache và URL không chứa bí mật ngoài những thông tin thật sự cần thiết.
- Logout hủy session backend, cập nhật client state và xử lý dữ liệu cache có quyền.

Không phải mọi ứng dụng đều phải dùng BFF. Mobile, SPA hoặc ứng dụng offline có threat model riêng; điều cần bảo đảm là **thiết kế token/session có ranh giới tin cậy rõ và kiểm thử được**.

### 13.2. Ví dụ gọi API qua session cookie

```javascript
// Ví dụ browser gọi BFF cùng origin bằng session cookie.
const response = await fetch("/api/me", {
  method: "GET",
  credentials: "same-origin",
  headers: { "Accept": "application/json" }
});

if (!response.ok) {
  throw new Error("Không thể tải thông tin công khai.");
}

const { displayName } = await response.json();
renderDisplayName(displayName); // Hàm giao diện giả định.
```

Đoạn trên **không tự thiết lập session hay chống CSRF**. Với request thay đổi trạng thái dùng cookie, cần cơ chế bảo vệ CSRF phù hợp; backend phải kiểm soát quyền và response fields. Đừng tự bật `credentials: "include"` cho mọi cross-origin request nếu không có yêu cầu và cấu hình đáng tin.

## 14. Phát hiện bằng SAST: Semgrep và CodeQL

### 14.1. Những đường cần tìm trong source frontend

| Source | Sink/lưu trữ cần review | Câu hỏi |
|---|---|---|
Access token từ login response | `localStorage.setItem`, `sessionStorage.setItem` | Có cần lưu token cho JS không? Vòng đời có phù hợp? |
Password/OTP từ form | Console, telemetry, DOM attribute | Có ghi/để lại giá trị rõ ở chỗ không cần? |
PII từ API | `location.href`, `URLSearchParams`, router params | Có đặt dữ liệu vào path/query hay analytics không? |
Object account/profile | IndexedDB, Cache Storage, offline queue | Có lưu nhiều trường hơn nhu cầu và xóa khi đổi account không? |
OAuth callback | Logs, error tracking, navigation URL | Code/state có bị ghi, truyền tiếp hoặc tồn tại không cần thiết? |
Build-time config | Bundle JS, source map, manifest | Có literal secret hoặc endpoint nội bộ không nên công khai? |
Thông điệp nhạy cảm | `postMessage(..., "*")` hoặc BroadcastChannel | Origin/ngữ cảnh và schema dữ liệu có được kiểm soát? |

SAST cho frontend còn cần xem **source build**, vì một biến môi trường chứa secret có thể bị thay trực tiếp vào bundle dù code chỉ nhắc tới tên biến.

### 14.2. Rule Semgrep minh họa cho việc lưu credential vào localStorage

```yaml
# Rule học tập để bắt mẫu hẹp; cần kiểm thử trước khi dùng CI gate.
rules:
  - id: demo.browser-sensitive-token-localstorage
    languages: [javascript, typescript]
    severity: WARNING
    message: "Review lưu access/refresh token trong localStorage."
    pattern-either:
      - pattern: localStorage.setItem("access_token", ...)
      - pattern: localStorage.setItem("refresh_token", ...)
      - pattern: window.localStorage.setItem("access_token", ...)
      - pattern: window.localStorage.setItem("refresh_token", ...)
```

Rule này **chỉ bắt một số tên key và cú pháp trực tiếp**. Nó có thể bỏ sót key khác, wrapper `storageService.save`, IndexedDB, cookie JS-readable, state library hoặc token được truyền vào analytics; cũng có thể báo một testcase giả định không chứa secret thật.

Vì vậy:

- Chạy rule trên **corpus dương/âm** có mã frontend đại diện.
- Triage theo loại dữ liệu và ngữ cảnh, không coi mọi `localStorage.setItem` đều là vulnerability.
- Bổ sung rule/code review cho URL query, console logging, postMessage, cache và build assets.
- Pin phiên bản scanner/rule và ghi skip/parser errors để tránh false negative vì thiếu coverage.

Ví dụ chạy từ repository thực hành có file rule:

```bash
# rules/browser-data.yml là đường dẫn minh họa, bài không tạo file này.
semgrep scan --config rules/browser-data.yml --json --output browser-sast.json src
```

### 14.3. CodeQL hỗ trợ ở đâu?

CodeQL cho JavaScript/TypeScript có thể phân tích data flow và các mẫu API nguy hiểm **nếu query/model phù hợp**. Reviewer cần kiểm tra:

- Source có phải dữ liệu nhạy cảm hay chỉ là dữ liệu công khai?
- Có path đưa giá trị vào URL, DOM, logging, storage hoặc network sink không?
- Đường đi qua framework/router/helper có được model phân tích hỗ trợ không?
- Một “sanitizer” có làm mất tính nhạy cảm thật sự hay chỉ đổi định dạng?
- Build artifact hoặc Service Worker có nằm ngoài source roots/query coverage không?

Không khẳng định CodeQL query pack mặc định sẽ phát hiện mọi kiểu rò rỉ client-side, đặc biệt dữ liệu do plugin browser, third-party script, CDN config hoặc runtime analytics tạo ra. Kết hợp build artifact review và DAST.

## 15. DAST: quan sát dữ liệu ở browser cùng OWASP ZAP

### 15.1. Điểm mạnh và giới hạn của ZAP

ZAP thường quan sát **HTTP request/response** khi browser/API client đi qua proxy, hỗ trợ passive analysis và các kiểm tra khác theo phiên bản/add-on. Với browser exposure, nó có thể giúp xem URL, headers, cookie attributes và response data. Nhưng ZAP HTTP history **không tự cho biết** toàn bộ localStorage, IndexedDB, JS heap, BFCache hoặc clipboard.

**Cần kết hợp:** browser DevTools/Application/Storage, test automation, cấu hình CDN/Service Worker, SAST và ZAP traffic có xác thực.

| Bề mặt | Quan sát chính | Công cụ hữu ích |
|---|---|---|
Cookie flags | `Set-Cookie` từ public entry point. | ZAP History, browser Network/Application. |
URL nhạy cảm | Path/query/redirect và navigation. | Browser history, ZAP History, URL assertions. |
Referrer leak | Header `Referer` ở request phù hợp. | ZAP/Network với test URL giả và referrer policy. |
Storage | Key/value/đối tượng được giữ và vòng đời. | Browser Application tab, test automation; không export dữ liệu thật. |
JS heap/DOM | Giá trị xuất hiện ở component/attribute/state. | Code review, DevTools và tests với sentinel giả. |
Offline cache | Cached responses và lifecycle Service Worker. | Browser Storage/Service Worker và tests. |
Bundle/source map | File build có thể tải qua public origin/CDN. | Artifact scan, ZAP/browser Network và asset inventory. |
Third-party traffic | Network requests đi đến script/analytics/CDN. | Browser Network, ZAP với scope quan sát được phép. |

### 15.2. Scope và điều kiện trước khi thử

1. Chỉ dùng **staging** và tài khoản/dữ liệu giả, có phê duyệt rõ.
2. Xác định role/tenant và các màn hình/flow chứa dữ liệu cần kiểm tra.
3. Cấu hình browser test profile và ZAP proxy/trust certificate đúng, không tắt TLS validation.
4. **Không active scan** IdP, analytics domain hoặc nhà cung cấp thứ ba nếu không có quyền.
5. Thiết lập chế độ **không ghi session token/raw PII** vào report, HAR, screenshot hoặc console CI.
6. Có kế hoạch dừng scan và cleanup token, cache, downloaded files sau thử nghiệm.
7. Xác định baseline: browser đang dùng đúng tài khoản, đúng response và không bị redirect login/401 làm mất coverage.

### 15.3. Quy trình quan sát một lần đăng nhập

1. Mở browser profile sạch, đăng nhập account A bằng fixture.
2. Dùng ZAP/Network xem response login/callback và API sau xác thực; **không sao chép token vào báo cáo**.
3. Kiểm tra cookie names/flags, storage **keys và loại giá trị**, IndexedDB object stores, Cache Storage, registrations.
4. Mở màn hình có PII giả; kiểm tra URL, history và request tới analytics/third-party.
5. Chuyển route, reload, Back/Forward, mở tab mới và kiểm tra dữ liệu còn lưu theo policy.
6. Logout account A; xác minh session server bị vô hiệu hóa và dữ liệu riêng cần xóa không còn ở client.
7. Đăng nhập account B **trong cùng profile test**; xác minh không thấy dữ liệu A, kể cả khi offline/Back.
8. Ghi findings bằng sentinel/case ID, expected policy và bằng chứng đã redacted.

**Browser test profile sạch cho từng run** giúp tránh nhiễu. Nhưng ca kiểm tra rò rỉ khi đổi tài khoản phải cố ý dùng **cùng profile** qua A → logout → B, nếu không sẽ bỏ sót lỗi shared-device.

## 16. Kiểm thử tự động bằng Playwright: không phát tán token vào artifact

Các đoạn sau là **khung minh họa**, cần một dự án Playwright/Test Runner đã cài đặt và trang staging có fixture. Chúng không chạy độc lập trong tài liệu này và không tạo file phụ.

### 16.1. Kiểm tra tên key storage đáng ngờ

```typescript
import { test, expect } from "@playwright/test";

test("không dùng các key storage chứa token theo policy", async ({ page }) => {
  // Giả định fixture/login helper đã đăng nhập account test qua flow hợp lệ.
  await page.goto("https://staging.example.test/app");

  const storageKeys = await page.evaluate(() => ({
    local: Object.keys(localStorage),
    session: Object.keys(sessionStorage)
  }));

  expect(storageKeys.local).not.toContain("access_token");
  expect(storageKeys.local).not.toContain("refresh_token");
  expect(storageKeys.session).not.toContain("refresh_token");
});
```

Test này **chỉ kiểm tra tên key đã biết**, không chứng minh không có token dưới key khác, trong IndexedDB, cache hoặc trong memory. Hơn nữa, nếu app có policy cho phép token tạm trong sessionStorage, assertion cần phản ánh đúng threat model. **Không print storage values** để tránh lộ credential vào CI.

### 16.2. Kiểm tra URL không lộ trường nhạy cảm

```typescript
test("URL hồ sơ không chứa credential theo policy", async ({ page }) => {
  await page.goto("https://staging.example.test/app/profile");
  const current = new URL(page.url());

  // Không suy ra URL được an toàn chỉ từ một vài tên tham số.
  expect(current.searchParams.has("password")).toBe(false);
  expect(current.searchParams.has("access_token")).toBe(false);
  expect(current.searchParams.has("sessionToken")).toBe(false);
});
```

Đây là kiểm tra cụ thể cho một trang, không bao phủ mọi redirect hoặc path. Có thể mở rộng bằng **danh sách định danh/canary giả** và kiểm tra toàn bộ URL được quan sát trong browser test; nên ghi tên case và kết quả, không log URL thật có secret.

### 16.3. Kiểm tra response header và cookie thuộc tính

```typescript
test("response nhạy cảm có cache policy và cookie đúng", async ({
  page, context
}) => {
  // Giả định fixture đăng nhập đã được cấu hình.
  const response = await page.goto("https://staging.example.test/app/me");
  expect(response).not.toBeNull();

  const cacheControl = response!.headers()["cache-control"] ?? "";
  expect(cacheControl.toLowerCase()).toContain("no-store");

  const cookies = await context.cookies();
  const session = cookies.find(cookie => cookie.name === "__Host-session");
  expect(session).toBeDefined();
  expect(session?.httpOnly).toBe(true);
  expect(session?.secure).toBe(true);
  // Không in session.value hoặc toàn bộ cookie object vào log.
});
```

Test minh họa chỉ có ý nghĩa nếu response `/app/me` thực sự chứa dữ liệu nhạy cảm và cookie có tên tương ứng; ứng dụng khác có cấu hình khác. `page.goto` có thể nhận response từ HTML document chứ không phải XHR API, nên muốn kiểm tra JSON endpoint cụ thể cần bắt **đúng response** thay vì suy diễn từ trang.

### 16.4. Kiểm tra thay user với fixture và cache

Một flow E2E cần có:

- A đăng nhập → tải hồ sơ A → xác nhận dữ liệu A.
- A logout → test bằng cookie/phiên cũ không còn đọc được dữ liệu A theo policy.
- B đăng nhập cùng browser context → dữ liệu riêng A không xuất hiện trong UI, API response, IndexedDB/Cache Storage còn truy cập được.
- Back/Forward/offline → không hồi sinh nội dung A trái policy.

Đối với dữ liệu trong cache, dùng **sentinel giả** và assert thuộc tính cụ thể mà không in toàn bộ body. Browser automation có thể cần helper để đọc IndexedDB/Cache Storage theo schema của app; tránh viết test chỉ tìm key `token` rồi tuyên bố đã bao phủ mọi dữ liệu.

## 17. Ma trận kiểm thử theo vòng đời dữ liệu

| Case | Tình huống | Vị trí cần kiểm tra | Kỳ vọng |
|---|---|---|---|
C01 | Login bằng account test A. | URL callback, token/cookie, log/network. | Không truyền/lưu bí mật ngoài contract được phép. |
C02 | Load profile có dữ liệu giả. | Response body, DOM/HTML, state. | Không trả field nội bộ/ngoài quyền. |
C03 | Reload trang. | sessionStorage, localStorage, cache. | Vòng đời dữ liệu đúng chính sách. |
C04 | Đóng/mở tab hoặc khôi phục tab. | sessionStorage và UI. | Không giả định sessionStorage luôn mất; đánh giá behavior thực. |
C05 | Điều hướng tới tài nguyên bên thứ ba. | `Referer`, request URL/analytics. | Không gửi dữ liệu nhạy cảm qua URL hoặc telemetry. |
C06 | Truyền message tới iframe/widget. | `postMessage`, `event.origin`. | Chỉ gửi field cho phép tới origin đúng. |
C07 | Tắt mạng khi app có PWA. | IndexedDB, Cache Storage, Service Worker. | Không lộ dữ liệu ngoài user/tenant và offline policy. |
C08 | Logout A. | Cookie, server session, storage/cache. | Vô hiệu hóa quyền truy cập, dọn dữ liệu thuộc A cần dọn. |
C09 | Login B trong cùng profile. | UI, API, IndexedDB/cache/BFCache. | Không hiển thị dữ liệu riêng A. |
C10 | Back sau logout. | History/BFCache và quyền đọc server. | Không hiện/truy cập dữ liệu A trái policy. |
C11 | Download file test. | Object URL, file name, browser download. | Đúng quyền, không giữ link/file nhạy cảm ngoài chính sách. |
C12 | Build frontend staging. | Bundle, `.map`, manifest, config JSON. | Không có secret thật trong artifact client. |
C13 | API response riêng tư. | `Cache-Control`, browser/cache. | Cache policy phù hợp; không coi header là toàn bộ bằng chứng. |
C14 | Script analytics/session replay. | Network requests và SDK config. | Không nhận password/token/PII ngoài yêu cầu được phép. |
C15 | XSS test đã được phê duyệt (nếu có). | DOM sinks/CSP/session. | Không có script injection đã được xác minh; không dùng nó để thay kiểm tra data storage. |

Ma trận chỉ là **khung thiết kế**. Nên bổ sung `principal`, `tenant`, URL/operation, expected policy, thời điểm và build version trong test thật. Không phải mọi ứng dụng cần đủ C01–C15, nhưng **bỏ một cơ chế lưu trữ đang dùng phải được ghi rõ**.

## 18. Đọc finding: rò rỉ thật, cảnh báo sai hay chưa bao phủ?

### 18.1. Các tầng bằng chứng

Một finding có thể ở ba mức:

1. **Static indicator:** source có đoạn `localStorage.setItem("access_token", ...) `; cần xác minh giá trị/cấu hình thật.
2. **Runtime observation:** browser test cho thấy credential giả được lưu ở một storage hoặc xuất hiện trong URL/network sau hành động cụ thể.
3. **Policy violation confirmed:** đường dữ liệu trái chính sách đã được xác minh, có đối chiếu role, vòng đời, nơi nhận và tác động.

Ví dụ chỉ thấy key `access_token` trong localStorage chưa chứng minh một token còn hiệu lực đã bị đánh cắp. Nhưng đó là **mẫu rủi ro cần xem xét** nếu chính sách không cho phép JS-readable token storage. Trái lại, API trả reset token trong response công khai có thể nghiêm trọng ngay cả khi UI chưa lưu token.

### 18.2. Ví dụ triage

| Quan sát | Phân loại sơ bộ | Hành động |
|---|---|---|
SAST báo `localStorage.setItem("theme", "dark")` | Có thể FP của rule quá rộng. | Xác minh dữ liệu không nhạy cảm và sửa rule. |
SAST báo access token được lưu localStorage; app thật dùng key đó. | Rủi ro cần đánh giá theo policy. | Review kiến trúc token/XSS, TTL, auth flow và dữ liệu runtime. |
URL chứa password rõ sau submit form. | **Verified exposure** nếu tái hiện trong scope. | Xóa credential khỏi URL, sửa form/route và kiểm tra logs/history. |
Page gửi PII trong analytics request trái policy. | **Verified leak** nếu payload/receiver được xác nhận. | Sửa instrumentation/config, xử lý dữ liệu đã gửi. |
Sau logout A, B đọc cache hồ sơ A. | **Verified cross-user exposure**. | Cô lập cache per account, cleanup và test hồi quy. |
ZAP không thấy dữ liệu nhạy cảm nhưng localStorage có token. | **DAST HTTP-only coverage gap**. | Kiểm tra bằng browser storage/test automation. |
Scanner nhận 401 nên không vào được trang tài khoản. | **NOT_COVERED**. | Sửa auth test context, không gọi PASS. |
Source map public nhưng không chứa secret/chi tiết nhạy theo policy. | Cần review, có thể không phải lỗ hổng. | Xem mức độ công khai và chính sách build. |
Response no-store nhưng Service Worker chủ động lưu profile. | Có thể vẫn là **rủi ro cache**. | Kiểm tra Cache Storage strategy và policy logout. |

### 18.3. Phân biệt các trạng thái

- **VERIFIED_LEAK:** có bằng chứng dữ liệu nhạy cảm đi đến vị trí/người nhận không được phép.
- **POLICY_RISK:** có lưu/truyền dữ liệu ở chỗ dễ rủi ro nhưng chưa đủ bằng chứng về tác động cụ thể hoặc policy có ngoại lệ.
- **FALSE_POSITIVE:** scanner suy luận sai về dữ liệu/đường xử lý trong trường hợp đã xem xét.
- **FALSE_NEGATIVE:** lỗi đã được xác minh nhưng rule/test thuộc phạm vi đó không phát hiện.
- **NOT_COVERED:** chưa kiểm tra được do auth, browser version, storage mechanism, profile, route hoặc công cụ.
- **SCAN_ERROR:** proxy/TLS/runner/tool lỗi khiến kết quả không đáng tin.
- **RISK_ACCEPTED:** rủi ro thật được chấp nhận có thời hạn theo quy trình; khác false positive.

Một scan “0 findings” nhưng không có bước login, không inspect browser storage hoặc không build frontend **không thể chứng minh client-side data exposure đã được loại bỏ**.

## 19. Tích hợp bảo vệ dữ liệu client vào CI/CD

### 19.1. Các lớp kiểm tra

```mermaid
flowchart TD
    A["Pull request frontend/backend"] --> B["Semgrep/CodeQL + secret scan"]
    B --> C["Unit tests serializer, route, token lifecycle"]
    C --> D["Build artifact: bundles/maps/manifest review"]
    D --> E["Deploy staging với tài khoản và dữ liệu giả"]
    E --> F["Browser E2E: A login/logout/B login"]
    F --> G["ZAP passive + Network/Storage assertions"]
    G --> H["Triage findings, coverage và artifact redaction"]
    H --> I{"Policy đạt trong phạm vi đã kiểm tra?"}
    I -- "Có" --> J["Release decision + regression record"]
    I -- "Chưa" --> K["Sửa source, config, cache, test coverage"]
    K --> A
```

| Giai đoạn | Điều kiểm tra | Bằng chứng cần có |
|---|---|---|
PR/SAST | Logging token, storage key, URL/DOM sinks, postMessage. | Rule ID, source/sink, false positive triage. |
Backend unit/API tests | DTO allowlist, no token/PII trong URL/body ngoài policy, cache headers. | Assertion status/schema/response fields. |
Build | Bundle/source map/config/manifest không chứa secret thật. | Artifact version, secret scan và file exposure review. |
Browser E2E | Account A→logout→B, reload, Back/Forward, offline theo feature. | Kết quả các case với sentinel giả, không in secret. |
DAST/ZAP | HTTP headers, cookie, referrer/redirect, third-party network. | Request/response đã redacted và origin đích. |
Observability/privacy | Analytics, replay, logs và artifact lifecycle. | Danh sách field thu thập, policy retention và owner. |
Release | Verified leaks, gaps, risk acceptance. | Gate tách riêng “passed” và “not covered”. |

### 19.2. Các trạng thái pipeline mẫu

```text
SOURCE_SAST_PASS       Rules đã chạy đủ source roots được định nghĩa
BUILD_SECRET_FOUND     Có dấu hiệu secret trong bundle/map/config
STORAGE_POLICY_PASS    Tests storage theo contract đạt
STORAGE_POLICY_FAIL    Dữ liệu nhạy cảm nằm ngoài vị trí/lifetime cho phép
URL_EXPOSURE_FOUND     Dữ liệu nhạy cảm xuất hiện trong URL/network theo test
CACHE_ISOLATION_FAIL  Account B thấy dữ liệu cache của A
BROWSER_NOT_COVERED    Flow/storage/browser không được kiểm tra
DAST_AUTH_ERROR        Không vào được flow protected
SCAN_ERROR             Lỗi tool, DNS, TLS hoặc artifact
NEEDS_TRIAGE           Cảnh báo chưa đủ bằng chứng
```

Đây là **nhãn minh họa do nhóm tự định nghĩa**, không phải enum chuẩn của ZAP/Semgrep/CodeQL. Nên lưu **build ID, browser version, test case, account type và feature flags** khi so kết quả. Một pipeline không được chuyển tự động từ `BROWSER_NOT_COVERED` sang PASS.

### 19.3. Bảo vệ chính công cụ kiểm thử

Browser trace, HAR, screenshot, video phiên, HTML/JSON report ZAP và CI logs **có thể lưu dữ liệu nhạy cảm**. Vì vậy:

- Dùng test accounts/token thời hạn ngắn, dữ liệu giả và role tối thiểu.
- Không lưu raw cookies, token response, authorization code hoặc tài liệu khách hàng thật trong artifact.
- Giới hạn quyền xem, thời hạn lưu và có redaction khi chia sẻ ticket.
- Không bật request/response body logging tràn lan trên production để phục vụ test.
- Thu hồi credential thử nghiệm, đóng browser profile và xóa dữ liệu tạm theo policy.
- Nếu lỡ xuất token thật trong report, xử lý như **sự cố lộ credential** theo quy trình, cân nhắc rotate/revoke phù hợp.

## 20. Bài thực hành: dữ liệu A còn ở browser khi B đăng nhập

### 20.1. Tình huống

Một ứng dụng staging giả định có các hành vi:

1. Login trả JSON chứa `accessToken`, `displayName`, `email`.
2. Frontend lưu `accessToken` ở localStorage dưới key `session`.
3. Trang `/app/profile` đặt email vào query `?email=...` để analytics nhận biết màn hình.
4. Service Worker lưu response của `/api/me` trong cache `profile-v1`.
5. Khi logout, frontend chỉ gọi `localStorage.removeItem("session")` và điều hướng về `/login`.
6. Account B đăng nhập trên cùng browser profile; khi offline hoặc dùng Back, một phần nội dung profile A còn được hiển thị.

Các giá trị là **mô phỏng với dữ liệu thử**, không phải sự kiện trên ứng dụng thật.

### 20.2. Nhiệm vụ

1. Xác định **ít nhất bốn vị trí** có thể chứa dữ liệu nhạy cảm trong tình huống.
2. Tại sao đổi tên key `session` không ngăn XSS/script cùng origin đọc token?
3. Tại sao token đã xóa khỏi localStorage nhưng dữ liệu A vẫn có thể tồn tại ở cache?
4. Email trong `?email=` có những đường lan truyền nào? Referrer-Policy có ngăn mọi đường không?
5. Nêu cách tách cache theo user/tenant hoặc tránh cache response cá nhân.
6. Đề xuất một kiến trúc session ít phơi lộ raw token hơn cho web app có backend tin cậy.
7. Viết test A → logout → B kiểm tra dữ liệu A không còn hiện ở UI/offline/cache theo policy.
8. Nếu ZAP không cảnh báo, kết luận nào đúng về localStorage/Cache Storage?
9. Nếu source map public nhưng không chứa secret, cần đánh giá gì trước khi coi là finding?
10. Nêu một biện pháp bảo vệ chính báo cáo DAST và browser test artifacts.

### 20.3. Gợi ý đối chiếu

| Bề mặt | Vấn đề | Hướng khắc phục |
|---|---|---|
localStorage `session` | Token JS-readable và có thể tồn tại qua phiên. | Xem lại token/session architecture; cân nhắc BFF + HttpOnly cookie. |
URL query `email` | PII trong history, logs, analytics/referrer theo policy. | Dùng route không chứa PII, chỉ gửi metric được phép. |
Cache Storage `profile-v1` | Response cá nhân vẫn tồn tại khi đổi user. | Network-only hoặc cache theo chính sách với isolation/cleanup. |
UI/BFCache | Có thể khôi phục nội dung A dù phiên đã đổi. | Refresh/redact UI và server authorization khi cần. |
Logout | Chỉ xóa một key, chưa bảo đảm session/backend/cache đã được xử lý. | Hủy session theo policy và cleanup các storage liên quan. |
ZAP chỉ thấy HTTP traffic | Không tự kiểm tra đủ IndexedDB, memory, offline cache. | Browser automation + storage inspection + SAST. |

### 20.4. Phiếu báo cáo một phát hiện

```yaml
# Ví dụ schema học tập, không phải file cấu hình ZAP.
finding:
  id: BROWSER-DATA-010
  environment: staging
  build_id: build-demo-17
  principal_before: user-A-test
  principal_after: user-B-test
  surface: "Service Worker Cache Storage"
  expected: "B không được xem profile riêng của A"
  observed: "UI offline hiển thị dữ liệu sentinel của A"
  evidence: "case ID, browser trace đã redacted, cache inspection"
  classification: "verified cross-user exposure"
  remediation: "cache isolation/cleanup and response policy"
  owner: team-web
```

Không đưa token, email thật hoặc nội dung cá nhân vào mẫu báo cáo.

## 21. Những ngộ nhận thường gặp

**“HTTPS làm URL và browser storage trở nên bí mật.”** Sai. HTTPS bảo vệ dữ liệu trên đường truyền; history, logs, analytics và script có quyền vẫn có thể thấy dữ liệu được đưa vào.

**“sessionStorage an toàn hơn vì đóng tab là mất hết.”** Không đúng trong mọi trường hợp. Nó vẫn JS-readable, tồn tại qua reload và việc khôi phục tab có thể thay đổi kỳ vọng.

**“Chỉ giữ token trong memory thì XSS không thể lợi dụng.”** Sai. Script chạy trong page có thể sử dụng khả năng truy cập hoặc thực hiện request trong phiên.

**“HttpOnly cookie làm XSS vô hại.”** Sai. Nó giảm đường đọc raw cookie, không ngăn XSS gọi API hoặc tiếp cận DOM/response trong quyền script.

**“CORS là cơ chế chống CSRF đầy đủ.”** Sai. CORS chủ yếu kiểm soát việc script cross-origin đọc response và một số loại request; chống CSRF đòi hỏi threat model riêng.

**“URL fragment tự gửi tới server và nằm trong Referer.”** Sai. Fragment không được gửi trong HTTP request target thông thường và được loại khỏi referrer; nhưng page script/history vẫn có thể thấy.

**“Chuyển token từ query sang fragment thì đã hết rủi ro.”** Sai. Script/extension hoặc analytics page vẫn có thể thấy fragment, và kiến trúc token có các rủi ro khác.

**“Dùng no-store là browser sẽ xóa mọi dữ liệu sau logout.”** Sai. HTTP cache, Service Worker Cache Storage, IndexedDB, BFCache và server session là các cơ chế khác nhau.

**“Đã ẩn nút hoặc dữ liệu khỏi UI nên client không nhận được.”** Sai. API response/DOM/hydration có thể vẫn chứa những trường không render.

**“Minify bundle hoặc ẩn source map bảo vệ API key.”** Sai. Bí mật được đưa xuống client phải được xem là có thể bị đọc; không có kỹ thuật che mã JS đáng tin để giữ private key.

**“ZAP có 0 alert thì localStorage và IndexedDB an toàn.”** Sai. HTTP proxy không tự biết toàn bộ bộ nhớ/storage browser.

**“Logout chỉ cần xóa một key.”** Sai. Phải kiểm tra session backend, token lifecycle, cache, UI, nhiều tab và dữ liệu theo user/tenant.

## 22. Checklist trước khi kết luận

| Hạng mục | Câu hỏi |
|---|---|
Data inventory | Đã liệt kê token, PII, bí mật và dữ liệu theo quyền chưa? |
Frontend responses | API có trả thừa trường dù UI không render không? |
JS/DOM | Có dữ liệu nhạy cảm trong global state, hidden input, hydration hoặc console không? |
Web Storage | localStorage/sessionStorage có credential hoặc dữ liệu vượt policy không? |
IndexedDB/PWA | Dữ liệu riêng có thể tồn tại qua logout/đổi account không? |
Cache Storage/HTTP cache | Policy với response cá nhân và Service Worker có phù hợp không? |
Cookie | Secure/HttpOnly/SameSite/Domain/Path và session invalidation có đúng không? |
URL | Path/query/fragment có mang PII hoặc token trái policy không? |
Referrer và analytics | Đã kiểm tra thực tế request tới bên thứ ba và `Referer` chưa? |
Script/iframe | CSP, third-party scripts, postMessage target/source/origin có được review không? |
Client artifacts | Bundle, map, manifest, config và downloads có chứa bí mật không? |
Logout/back/restore | A → logout → B có thể nhìn thấy dữ liệu A trong UI/cache không? |
SAST | Semgrep/CodeQL đã chạy đúng source roots, rule và build artifact scope chưa? |
DAST | ZAP và browser tests có đúng account, browser, flow, scope và phiên không? |
Evidence | Đã redact token, cookie, PII khỏi HAR, trace, screenshot, logs chưa? |
Coverage | Mọi cơ chế đang dùng đã kiểm tra hoặc có lý do NOT_COVERED chưa? |
CI/CD | Regression tests và owner/khả năng rollback, risk acceptance đã rõ chưa? |

## 23. Tổng kết

**Dữ liệu nhạy cảm ở phía browser không chỉ tồn tại trong HTTP response.** Nó có thể tiếp tục ở JavaScript state, DOM, Web Storage, IndexedDB, Cache Storage, cookie, URL, lịch sử, Service Worker, file download hoặc các tài nguyên JavaScript/source map đã phát hành. Mỗi nơi có **vòng đời và ranh giới tin cậy riêng**; cần đánh giá toàn đường đi từ nguồn dữ liệu đến nơi lưu, nơi nhận và thời điểm hết quyền.

Thiết kế phòng vệ hiệu quả thường bắt đầu từ **không gửi dữ liệu không cần thiết xuống client**, tránh đưa credential/PII vào URL, chọn session/token architecture phù hợp, dùng cookie và cache policy đúng mục đích, hạn chế script bên thứ ba và quản lý dọn dữ liệu khi logout/đổi tài khoản. **HttpOnly, CSP, SameSite hay no-store chỉ là những lớp bảo vệ**, không thay thế authorization, chống XSS/CSRF hoặc quản lý dữ liệu theo user.

Trong **DEVSECOPS_SAST_DAST**, **Semgrep/CodeQL** giúp tìm các storage/URL/DOM sinks ngay ở mã nguồn, còn **OWASP ZAP cùng browser tests** giúp kiểm tra behavior runtime, network, cookie, URL và cache có ngữ cảnh. Kết luận đáng tin phải ghi rõ **chính sách dữ liệu, ca thử thực tế, bằng chứng đã ẩn bí mật, false positive/false negative và những vùng chưa được bao phủ**. Khi đưa các ca này vào CI/CD, đội phát triển có thể giảm rò rỉ thông tin phía máy khách mà vẫn giữ đúng chức năng đăng nhập, offline và trải nghiệm người dùng.
