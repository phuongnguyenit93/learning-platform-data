# Sử dụng credentials, cookie và chế độ truy cập tài nguyên

> **Trọng tâm bài học:** Tách lựa chọn credentials, điều kiện cookie và quyền đọc phản hồi khi thiết kế một lần đọc tài nguyên trong trình duyệt. **Nguyên tắc cốt lõi:** Chọn cấu hình tối thiểu theo hợp đồng, không suy phiên hợp lệ từ `include` và không dùng thay đổi mode để vượt qua giới hạn chia sẻ dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt quyết định về origin, credentials, cookie và quyền đọc phản hồi.
- Đọc đúng hai tùy chọn có cùng giá trị chữ `same-origin` nhưng khác vai trò.
- Chọn cấu hình tối thiểu cho danh mục công khai và nhận diện trường hợp thực sự cần phiên.
- Giải thích vì sao `include` không chứng minh cookie đã được gửi hoặc người dùng đã đăng nhập.
- Phân biệt phản hồi HTTP đọc được, lỗi truy cập và phản hồi opaque.
- Kiểm tra cấu hình bằng một phòng thực hành ngoại tuyến mà không đụng đến tài khoản hay cookie thật.

## Bối cảnh và phạm vi

Trong một trang học trực tuyến, danh mục công khai và hồ sơ cá nhân có thể cùng trả JSON nhưng không cần cùng một chính sách gửi thông tin phiên. Bài này giúp bạn lựa chọn cấu hình `Request` theo hợp đồng của tài nguyên, không bật thêm quyền chỉ vì một lần đọc thất bại.

Bạn cần biết `Promise`, `URL`, `Request`, `Response` và sự khác nhau giữa HTTP thành công với JSON hợp lệ. Bài chỉ xét việc đọc dữ liệu bằng JavaScript trong trình duyệt. Điều hướng trang, tài nguyên nhúng, WebSocket và cấu hình máy chủ sản xuất không dùng chung mọi mặc định của ví dụ này.

**Ranh giới thực hành:** mọi địa chỉ trong mã là dữ kiện cố định của mô hình. Không có lời gọi vận chuyển mạng, không đọc/ghi cookie, không đăng nhập và không lưu dữ liệu. Đừng thay một fixture bằng địa chỉ dịch vụ thật để thử chính sách truy cập.

## 1. Tách bốn câu hỏi trước khi chọn tùy chọn

Một nhóm đang xây trang danh mục khóa học. Họ cần trả lời bốn câu khác nhau:

| Câu hỏi | Đối tượng cần xem | Ví dụ trong thiết kế |
| --- | --- | --- |
| Đích có cùng origin với trang không? | Scheme, host và port của hai URL | Trang học và API ở hai subdomain khác nhau |
| Cấu hình có cho phép dùng credentials ở đích này không? | `Request.credentials` và quan hệ origin | Danh mục công khai dùng `omit` |
| Có cookie phù hợp được nền tảng cho phép dùng không? | Trạng thái phiên, phạm vi cookie, chính sách trình duyệt | Cookie vắng mặt hoặc bị chặn dù cấu hình cho phép |
| JavaScript có được đọc phản hồi không? | `mode`, CORS khi cần, và các ràng buộc nền tảng | API cho đúng origin đọc dữ liệu, hoặc không chia sẻ |

Bốn câu không thay thế nhau. Trong bài, nhãn “cookie đủ điều kiện” chỉ là một dữ kiện giả định cho sẵn; không phải kết quả kiểm tra kho cookie thật. Tương tự, nhãn “đọc được 401” nghĩa là mô hình cho nhìn thấy một phản hồi HTTP có mã 401, không phải một xác nhận đăng nhập.

Một lỗi thiết kế dễ gặp là nối bốn câu thành một suy luận ngắn: “API trả lỗi, vậy cần `include`”. Bạn chưa biết lỗi nằm ở lớp nào. Với một tài nguyên công khai, thêm phiên có thể làm hợp đồng phức tạp hơn mà không giải quyết nguyên nhân.

### Bản đồ quyết định trong mô hình

Sơ đồ dưới đi theo các nhánh của bộ thẻ cố định, không thay thế thuật toán Fetch hay mô phỏng kho cookie của trình duyệt. Hai đường kiểm tra cấu hình và khả năng đọc phản hồi có vai trò khác nhau.

```mermaid
flowchart TD
    A["Chọn thẻ danh mục cố định"] --> B["So sánh origin HTTPS giả định"]
    B --> C{"Khác origin và mode same-origin?"}
    C -->|Có| D["mode-stop: chưa xét cookie"]
    C -->|Không| E["Tính cổng credentials từ cấu hình"]
    E --> F{"Cổng credentials mở?"}
    F -->|Không| G["Loại ứng viên cookie theo cấu hình"]
    F -->|Có| H["Đọc nhãn cookie giả định, không đo cookie thật"]
    G --> I{"Quan hệ và mode của thẻ?"}
    H --> I
    I -->|Cùng origin| J["Phản hồi basic trong mô hình"]
    I -->|Khác origin, no-cors| K["Opaque: status 0, không có body đọc được"]
    I -->|Khác origin, cors| L{"Chính sách chia sẻ khớp mode credentials?"}
    L -->|Không| M["cors-blocked: không có status nhìn thấy"]
    L -->|Có| N["Phản hồi cors trong mô hình"]
    J --> O["Đọc status giả định; chưa xác nhận phiên hay schema"]
    N --> O
    D --> P["Ghi đúng giới hạn bằng chứng, không gửi mạng"]
    K --> P
    M --> P
    O --> P
```

## 2. Origin không đồng nghĩa với site hay tên miền nhìn giống nhau

Với các URL HTTPS thông thường, so sánh origin dựa trên scheme, host và port. Path, query và fragment không tạo origin mới. HTML định nghĩa cả origin dạng tuple và opaque origin; phép so sánh chuỗi dưới đây chỉ dành cho các URL HTTPS cố định trong bài. [WHATWG HTML: Origins](https://html.spec.whatwg.org/multipage/browsers.html#origin).

Giả sử trang ứng dụng ở `https://learn.example.com`:

| Địa chỉ minh họa | Cùng origin? | Điểm cần nhìn |
| --- | --- | --- |
| `https://learn.example.com/catalog` | Có | Khác path không đổi origin |
| `https://learn.example.com:443/catalog` | Có | Port HTTPS mặc định được chuẩn hóa |
| `https://learn.example.com:8443/catalog` | Không | Port khác |
| `https://api.example.com/catalog` | Không | Host khác |
| `http://learn.example.com/catalog` | Không | Scheme khác |
| `https://catalog.example.org/catalog` | Không | Host khác |

Hai địa chỉ HTTPS `learn.example.com` và `api.example.com` có thể cùng site theo mô hình site dựa trên scheme và miền đăng ký, nhưng vẫn khác origin. Vì vậy, “cùng site” không biến `credentials: "same-origin"` thành quyền dùng phiên ở một origin khác. Việc tính site cho cookie còn có ngữ cảnh và public suffix; không tự viết thuật toán tổng quát bằng cách cắt hai nhãn cuối của hostname. [WHATWG HTML: Sites](https://html.spec.whatwg.org/multipage/browsers.html#sites).

Đoạn sau chỉ xử lý dữ kiện, không truy cập các địa chỉ:

```javascript
const app = new URL("https://learn.example.com");
const sibling = new URL("https://api.example.com/catalog");
const defaultPort = new URL("https://learn.example.com:443/catalog");

console.log(app.origin === sibling.origin);     // false
console.log(app.origin === defaultPort.origin); // true
```

Không dùng kết quả `location.origin` của tệp HTML mở bằng `file:` để suy luận về hai origin HTTPS minh họa. Phòng thực hành sẽ dùng một origin ứng dụng **giả định cố định**, độc lập với nơi bạn mở tệp.

## 3. `credentials`: lựa chọn của yêu cầu, không phải nội dung phiên

`Request.credentials` phản ánh tùy chọn đã chọn; các giá trị là `omit`, `same-origin` và `include`. `same-origin` là mặc định của API. Tùy chọn này liên quan cả credentials đi theo yêu cầu và việc xử lý credentials nhận về, chẳng hạn `Set-Cookie`. Trong phạm vi bài, ta tập trung vào cookie; khái niệm credentials của nền tảng rộng hơn cookie. [MDN: Request.credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials).

| Giá trị | Cách đọc khi thiết kế ứng dụng |
| --- | --- |
| `omit` | Không dùng credentials do cơ chế này quản lý cho lần đọc |
| `same-origin` | Chỉ cho phép trong quan hệ cùng origin |
| `include` | Cho phép cả khi khác origin; vẫn còn các điều kiện nền tảng khác |

Không có tùy chọn nào tự tạo một phiên hợp lệ. Chọn `include` khi kho cookie trống không tạo ra cookie mới để gửi. Một cookie đang tồn tại cũng chưa chắc phù hợp với URL, ngữ cảnh và chính sách hiện hành.

Có thể kiểm tra giá trị cấu hình mà chưa gửi yêu cầu:

```javascript
const endpoint = "https://catalog.example.org/catalog";
const publicDescription = new Request(endpoint, {
  method: "GET",
  mode: "cors",
  credentials: "omit"
});
const defaultDescription = new Request(endpoint);

console.log(publicDescription.credentials); // omit
console.log(defaultDescription.credentials); // same-origin
console.log(defaultDescription.mode); // cors
// Hai constructor phía trên không gửi yêu cầu.
```

Đọc thuộc tính không chứng minh điều kiện mạng đã được thỏa mãn. Đặc biệt, constructor có thể tạo được một `Request` chứa `mode: "same-origin"` và URL khác origin; việc chặn truy cập tương ứng thuộc quá trình fetch, không phải phép so sánh URL tự động trong constructor.

Trong thiết kế của phòng thực hành, mặc định hiển thị danh mục công khai là `omit`. Đây là lựa chọn tối thiểu của **bài**, không phải tuyên bố rằng mặc định chuẩn của trình duyệt cũng là `omit`.

## 4. Cookie có vòng đời và điều kiện riêng

### 4.1. Không suy phiên từ một nhãn cấu hình

Hãy tưởng tượng một thẻ dữ kiện ghi: “có cookie phù hợp”. Thẻ này chỉ nên được đánh dấu sau khi môi trường được phép kiểm tra thực sự đã xác định điều kiện liên quan. Nó không được suy ra từ `request.credentials`.

Các lớp cần phân biệt khi đọc hợp đồng cookie:

| Lớp | Ý nghĩa giới hạn |
| --- | --- |
| Domain/host và Path | Giới hạn phạm vi URL thích hợp |
| Thời hạn | Cookie có thể đã hết hạn hoặc bị loại bỏ |
| `Secure` | Giới hạn việc truyền qua kênh an toàn theo nền tảng |
| `HttpOnly` | Hạn chế truy cập từ API script; không đồng nghĩa không đi theo yêu cầu phù hợp |

RFC 6265 mô tả những thuộc tính này. Đừng dùng việc JavaScript không nhìn thấy một cookie làm bằng chứng cookie không tồn tại hoặc không thể được trình duyệt dùng. [RFC 6265, mục 4.1.2](https://www.rfc-editor.org/rfc/rfc6265.html#section-4.1.2).

### 4.2. SameSite và quyền riêng tư là lớp bổ sung

SameSite phân loại theo site, không theo đúng phép so sánh origin. `Strict`, `Lax` và `None` không có nghĩa “cấm/cho mọi fetch” một cách độc lập với ngữ cảnh. Đặc biệt, ngoại lệ điều hướng cấp cao của `Lax` không biến một lần đọc API cross-site thông thường thành điều hướng cấp cao. Tài liệu cookie hiện đại mô tả các điều kiện cụ thể; bản 6265bis được dẫn ở đây là tài liệu đang phát triển, không được gọi nhầm là RFC đã ban hành. [HTTP Working Group: SameSite](https://httpwg.org/http-extensions/draft-ietf-httpbis-rfc6265bis.html#name-the-samesite-attribute).

Ngoài thuộc tính cookie, người dùng và trình duyệt có thể áp chính sách quyền riêng tư. Bài không dự đoán một chính sách thống nhất cho mọi phiên bản. Vì vậy, fixture có hai trạng thái khác nhau là `absent` và `blocked`: cùng cho kết quả không có ứng viên cookie, nhưng không gán cùng nguyên nhân. Các trạng thái này được cho sẵn, không đo bằng script.

### 4.3. Không đọc `Set-Cookie` để xác nhận phiên ở frontend

Phản hồi mạng được trình duyệt phơi bày cho frontend không cho script đọc `Set-Cookie` như một header thông thường. `credentials` cho phép xử lý cookie không biến header này thành dữ liệu cho giao diện. Khi cần biết trạng thái đăng nhập, ứng dụng dùng hợp đồng trạng thái phiên được dịch vụ cho phép, không cố lấy giá trị cookie từ phản hồi. [MDN: Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie).

Phòng thực hành không tạo `Set-Cookie`, không gọi `document.cookie` và không chứa bí mật giả để khuyến khích sao chép vào dịch vụ thật. Nó chỉ lưu một nhãn trạng thái trong bộ nhớ.

## 5. `mode`: quan hệ truy cập, không phải công tắc đăng nhập

| Mode trong API script | Câu hỏi nó giải quyết |
| --- | --- |
| `same-origin` | Giới hạn lần truy cập vào cùng origin |
| `cors` | Dùng cơ chế CORS khi tài nguyên khác origin |
| `no-cors` | Chế độ bị giới hạn; phản hồi cross-origin thành công là opaque, không mở body/header cho script |

`Request` tạo bằng constructor mặc định có mode `cors`. Tên `same-origin` xuất hiện ở cả mode và credentials nhưng không cùng nghĩa: một bên giới hạn truy cập, một bên chọn cách dùng credentials. [MDN: Request.mode](https://developer.mozilla.org/en-US/docs/Web/API/Request/mode).

Một cấu hình chỉ để **mô tả** yêu cầu công khai có thể là:

```javascript
const description = new Request("https://catalog.example.org/catalog", {
  method: "GET",
  mode: "cors",
  credentials: "omit"
});

console.log(description.mode, description.credentials); // cors omit
// Không chuyển description cho một hàm vận chuyển trong bài này.
```

Không đổi sang `no-cors` để “sửa” một API JSON không được chia sẻ. Bạn sẽ không nhận quyền đọc JSON nhờ thay chữ đó. Trong mô hình của bài, nhánh opaque có `visibleStatus: 0`, `readableBody: false` và không chứa dữ liệu danh mục. Giá trị 0 không phải mã HTTP mà máy chủ đã gửi. Đặc tả định nghĩa riêng opaque filtered response. [WHATWG Fetch: filtered responses](https://fetch.spec.whatwg.org/#concept-filtered-response-opaque).

## 6. Hợp đồng chia sẻ phản hồi phải khớp cấu hình

Với một phản hồi cross-origin trong phạm vi GET đơn giản của bài:

- Cấu hình không dùng credentials mode `include` có thể đọc phản hồi được chia sẻ bằng origin phù hợp hoặc `*`.
- Với credentials mode `include`, cần origin cụ thể phù hợp và giá trị cho phép credentials là `true`; wildcard không thay cho origin đó.
- Quy tắc lựa chọn phụ thuộc vào mode đã chọn, không chỉ phụ thuộc việc hiện có cookie hay không.

Đây là phần thu hẹp từ CORS check và bảng kết hợp credentials của Fetch Standard; không phải toàn bộ thuật toán tải tài nguyên. [WHATWG Fetch: CORS protocol and credentials](https://fetch.spec.whatwg.org/#cors-protocol-and-credentials).

Chính sách chia sẻ do dịch vụ được phép quản lý quyết định. Không sửa một lỗi chia sẻ bằng cách nới tùy tiện phạm vi hay tắt cơ chế bảo vệ. CORS cũng không thay cho xác thực, phân quyền hay kiểm soát thao tác của ứng dụng. Khi một phản hồi không được script đọc, đừng suy rằng không có yêu cầu nào từng được phát ra. [MDN: CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).

Bài cố ý không triển khai preflight, redirect, cache, service worker hay mọi chính sách bảo mật khác. Các fixture chỉ mô tả GET cố định, không body và không header do người học tự cung cấp. Kết quả đọc được vẫn cần qua kiểm tra HTTP, kiểu nội dung, JSON và schema trong một ứng dụng thật.

## 7. Ví dụ hoàn chỉnh: bàn quyết định ngoại tuyến

### 7.1. Dữ kiện và kết quả cần quan sát

Ứng dụng giả định ở `https://learn.example.com`. Ba đích cố định là:

- `same`: `https://learn.example.com/catalog`.
- `sibling`: `https://api.example.com/catalog`.
- `external`: `https://catalog.example.org/catalog`.

Mỗi thẻ tình huống cho sẵn mode, credentials, trạng thái cookie và chính sách phản hồi giả định. Người học chỉ chọn thẻ, không nhập URL, origin, cookie hay header tùy ý. Hai mã HTTP 200/401 trong thẻ là **kết quả dịch vụ giả định được cho sẵn**, không phải suy đoán phổ quát rằng có cookie luôn được 200 hoặc không cookie luôn bị 401.

Luồng dữ liệu là: chọn thẻ → dựng bản mô tả `Request` → chạy hàm mô hình thuần → hiện báo cáo. Không có bước vận chuyển. Origin giả định được mô hình so sánh, không phải origin thực của tệp đang mở. CSP chặn kết nối là lớp bổ sung; bảo đảm chính vẫn là mã không gọi API gửi dữ liệu.

**Hành trình đầu-cuối để nghiệm thu mô hình:** mở tệp ở thẻ `public`, quan sát bản mô tả `cors/omit` và kết quả `visible`; chuyển sang `blocked-cookie` để thấy cấu hình cho phép nhưng ứng viên bị chặn, vẫn đọc được status giả định 401; chuyển sang `opaque` để thấy status 0 và không có body đọc được; cuối cùng chạy tự kiểm và đối chiếu `passed: 24`. Mọi kết quả đến từ thẻ dữ kiện, không từ máy chủ.

**Biên cần giữ nguyên:** chọn ID ngoài tập phải bị từ chối, không tìm profile qua thuộc tính kế thừa; môi trường thiếu `Request` vẫn chạy phần mô hình với `supported: false`. Không thử sửa cookie hoặc nới chính sách để làm một nhánh thất bại thành thành công.

### 7.2. Mã HTML hoàn chỉnh

Lưu nguyên khối thành một tệp HTML cục bộ và mở bằng trình duyệt có `URL` và `Request`. Không cần cài thư viện hoặc chạy máy chủ. Nếu không có `Request`, phần mô hình vẫn báo cáo và ghi rõ không có quan sát constructor. Không dùng tệp để kết luận trình duyệt đã thực thi CORS/cookie thật.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; form-action 'none'; base-uri 'none'">
  <title>Bàn quyết định credentials ngoại tuyến</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 66rem;
           margin: 2rem auto; padding: 0 1rem; }
    label, select { display: block; }
    select, button { font: inherit; padding: .5rem; margin: .4rem 0; }
    select { max-width: 100%; }
    button { margin-right: .5rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
          padding: 1rem; background: #f0f4f8; color: #142333; }
    :focus-visible { outline: 3px solid #164fbd; outline-offset: 3px; }
    .note { border-left: .3rem solid #164fbd; padding-left: 1rem; }
  </style>
</head>
<body>
  <h1>Bàn quyết định credentials ngoại tuyến</h1>
  <p class="note">Chỉ mô hình hóa. Không mạng, không đăng nhập,
    không đọc hay ghi cookie. Origin ứng dụng là dữ kiện giả định.</p>
  <form id="lab-form">
    <label for="profile">Tình huống cố định</label>
    <select id="profile" name="profile">
      <option value="public">1. Danh mục công khai, omit</option>
      <option value="same-session">2. Cùng origin, chính sách phiên mặc định</option>
      <option value="sibling-default">3. API cùng site nhưng khác origin</option>
      <option value="sibling-session">4. API khác origin, phiên phù hợp</option>
      <option value="blocked-cookie">5. Cho phép phiên nhưng cookie bị chặn</option>
      <option value="wildcard-include">6. include không khớp wildcard</option>
      <option value="missing-policy">7. Không có chính sách chia sẻ</option>
      <option value="same-origin-stop">8. Mode giới hạn cùng origin</option>
      <option value="opaque">9. no-cors không cho đọc danh mục</option>
      <option value="same-omit">10. Cùng origin nhưng chủ động omit</option>
    </select>
    <button type="submit">Xem mô hình</button>
    <button id="check" type="button">Chạy tự kiểm mô hình</button>
  </form>
  <p id="status" role="status" aria-live="polite"></p>
  <h2>Báo cáo tình huống</h2>
  <pre id="report"></pre>
  <h2>Kết quả tự kiểm</h2>
  <pre id="checks">Chưa chạy.</pre>
  <script>
    "use strict";

    const APP_ORIGIN = new URL("https://learn.example.com").origin;
    const TARGETS = Object.freeze({
      same: "https://learn.example.com/catalog",
      sibling: "https://api.example.com/catalog",
      external: "https://catalog.example.org/catalog"
    });

    // Chỉ là dữ kiện mô hình, không phải response header thật.
    const POLICIES = Object.freeze({
      none: Object.freeze({ allowOrigin: "", allowCredentials: false }),
      public: Object.freeze({ allowOrigin: "*", allowCredentials: false }),
      exact: Object.freeze({ allowOrigin: APP_ORIGIN, allowCredentials: false }),
      session: Object.freeze({ allowOrigin: APP_ORIGIN, allowCredentials: true }),
      wildcardSession: Object.freeze({ allowOrigin: "*", allowCredentials: true })
    });

    function profile(target, mode, credentials, cookieState, policy, httpStatus) {
      return Object.freeze({ target, mode, credentials, cookieState,
                             policy, httpStatus });
    }

    const PROFILES = Object.freeze({
      public: profile("external", "cors", "omit", "eligible", "public", 200),
      "same-session": profile("same", "cors", "same-origin", "eligible", "none", 200),
      "sibling-default": profile("sibling", "cors", "same-origin", "eligible", "exact", 200),
      "sibling-session": profile("sibling", "cors", "include", "eligible", "session", 200),
      "blocked-cookie": profile("sibling", "cors", "include", "blocked", "session", 401),
      "wildcard-include": profile("external", "cors", "include", "absent", "wildcardSession", 200),
      "missing-policy": profile("external", "cors", "omit", "absent", "none", 200),
      "same-origin-stop": profile("external", "same-origin", "omit", "absent", "public", 200),
      opaque: profile("external", "no-cors", "omit", "absent", "none", 200),
      "same-omit": profile("same", "cors", "omit", "eligible", "none", 200)
    });

    function getProfile(id) {
      if (typeof id !== "string" || !Object.hasOwn(PROFILES, id)) {
        throw new Error("Không tìm thấy tình huống cố định.");
      }
      return PROFILES[id];
    }

    function evaluate(id) {
      const p = getProfile(id);
      const sameOrigin = new URL(TARGETS[p.target]).origin === APP_ORIGIN;
      const policy = POLICIES[p.policy];
      const gate = p.credentials === "include" ||
        (p.credentials === "same-origin" && sameOrigin);
      const base = {
        evidence: "Mô hình thuần, không phải kết quả mạng",
        sameOrigin,
        credentialsGate: gate,
        cookieDecision: !gate ? "excluded-by-credentials" :
          p.cookieState === "eligible" ? "eligible-in-fixture" :
          p.cookieState === "blocked" ? "blocked-in-fixture" : "absent-in-fixture"
      };

      if (!sameOrigin && p.mode === "same-origin") {
        return { ...base, cookieDecision: "not-reached", outcome: "mode-stop",
          responseType: null, visibleStatus: null, readableBody: false,
          explanation: "Mode giới hạn cùng origin; mô hình dừng trước xét cookie." };
      }

      if (!sameOrigin && p.mode === "no-cors") {
        return { ...base, outcome: "opaque", responseType: "opaque",
          visibleStatus: 0, readableBody: false,
          explanation: "Không có quyền đọc JSON từ phản hồi opaque." };
      }

      if (!sameOrigin) {
        const originAllowed = policy.allowOrigin === APP_ORIGIN ||
          (policy.allowOrigin === "*" && p.credentials !== "include");
        const credentialsAllowed = p.credentials !== "include" ||
          policy.allowCredentials === true;
        if (!originAllowed || !credentialsAllowed) {
          return { ...base, outcome: "cors-blocked", responseType: null,
            visibleStatus: null, readableBody: false,
            explanation: "Mô hình không chia sẻ phản hồi; không kết luận yêu cầu chưa được gửi." };
        }
      }

      return { ...base, outcome: "visible",
        responseType: sameOrigin ? "basic" : "cors",
        visibleStatus: p.httpStatus, readableBody: true,
        explanation: p.httpStatus === 401
          ? "Đọc được HTTP 401 trong fixture; chưa có xác nhận phiên hợp lệ."
          : "Đọc được phản hồi fixture; vẫn chưa kiểm tra JSON/schema." };
    }

    function inspectRequest(id) {
      const p = getProfile(id);
      if (typeof Request !== "function") {
        return { supported: false, note: "Không có Request constructor." };
      }
      const request = new Request(TARGETS[p.target], {
        method: "GET", mode: p.mode, credentials: p.credentials
      });
      return { supported: true, method: request.method, url: request.url,
        mode: request.mode, credentials: request.credentials,
        note: "Chỉ quan sát constructor; chưa gửi, không kiểm chứng cookie/CORS." };
    }

    function makeReport(id) {
      const p = getProfile(id);
      return {
        profile: id,
        assumedAppOrigin: APP_ORIGIN,
        fixedFixture: { ...p, targetURL: TARGETS[p.target],
                        responsePolicy: POLICIES[p.policy] },
        requestDescription: inspectRequest(id),
        modelResult: evaluate(id),
        limits: "GET cố định; không preflight, redirect, cache, cookie jar hay chính sách trình duyệt đầy đủ."
      };
    }

    function runModelChecks() {
      let passed = 0;
      function check(condition, label) {
        if (!condition) throw new Error("Tự kiểm thất bại: " + label);
        passed += 1;
      }
      const a = evaluate("public");
      check(a.outcome === "visible", "danh mục công khai đọc được trong mô hình");
      check(a.responseType === "cors", "khác origin dùng kết quả cors");
      check(a.cookieDecision === "excluded-by-credentials", "omit loại cookie");
      const b = evaluate("same-session");
      check(b.sameOrigin && b.responseType === "basic", "cùng origin");
      check(b.cookieDecision === "eligible-in-fixture", "same-origin cho ứng viên phù hợp");
      const c = evaluate("sibling-default");
      check(!c.sameOrigin, "hai subdomain vẫn khác origin");
      check(!c.credentialsGate, "same-origin không mở phiên sang sibling");
      check(c.outcome === "visible", "không có phiên vẫn có thể đọc phản hồi công khai");
      const d = evaluate("sibling-session");
      check(d.credentialsGate && d.readableBody, "include cùng chính sách phù hợp");
      const e = evaluate("blocked-cookie");
      check(e.credentialsGate, "cổng cấu hình vẫn cho phép");
      check(e.cookieDecision === "blocked-in-fixture", "cookie có lớp điều kiện riêng");
      check(e.visibleStatus === 401 && e.outcome === "visible", "HTTP 401 vẫn đọc được");
      const f = evaluate("wildcard-include");
      check(f.cookieDecision === "absent-in-fixture", "không có cookie trong thẻ");
      check(f.outcome === "cors-blocked", "include không khớp wildcard dù không có cookie");
      check(evaluate("missing-policy").outcome === "cors-blocked", "thiếu chia sẻ");
      const g = evaluate("same-origin-stop");
      check(g.outcome === "mode-stop" && g.cookieDecision === "not-reached", "mode dừng");
      const h = evaluate("opaque");
      check(h.responseType === "opaque" && h.visibleStatus === 0, "bề mặt opaque");
      check(!h.readableBody, "opaque không chứa JSON cho script");
      check(evaluate("same-omit").cookieDecision === "excluded-by-credentials", "omit cả cùng origin");
      check(Object.keys(PROFILES).length === 10, "mười tình huống cố định");
      for (const id of ["", "toString", "__proto__", null]) {
        let rejected = false;
        try { evaluate(id); } catch { rejected = true; }
        check(rejected, "từ chối ID ngoài tập: " + String(id));
      }
      return { passed, scope: "Chỉ kiểm tra hàm mô hình, không kiểm tra mạng/cookie trình duyệt." };
    }

    const form = document.getElementById("lab-form");
    const select = document.getElementById("profile");
    const report = document.getElementById("report");
    const status = document.getElementById("status");
    const checks = document.getElementById("checks");

    function showCurrent() {
      try {
        report.textContent = JSON.stringify(makeReport(select.value), null, 2);
        status.textContent = "Đã tính mô hình tại chỗ. Không có yêu cầu mạng.";
      } catch (error) {
        report.textContent = "";
        status.textContent = "Không tạo được báo cáo: " + error.message;
      }
    }

    form.addEventListener("submit", event => {
      event.preventDefault();
      showCurrent();
    });
    document.getElementById("check").addEventListener("click", () => {
      try {
        checks.textContent = JSON.stringify(runModelChecks(), null, 2);
      } catch (error) {
        checks.textContent = error.message;
      }
    });
    showCurrent();
  </script>
</body>
</html>
```

### 7.3. Đọc kết quả đúng lớp

Với thẻ đầu tiên, báo cáo phải ghi `mode: "cors"`, `credentials: "omit"`, `cookieDecision: "excluded-by-credentials"` và `outcome: "visible"`. Cả URL lẫn các thuộc tính `Request` đều chỉ là bản mô tả. Không có một `Response` mạng nào được tạo hoặc đọc ở đây.

Ở thẻ “API cùng site nhưng khác origin”, `sameOrigin` phải là `false`. `credentialsGate` phải là `false` dù thẻ ghi cookie `eligible`. Nhãn `eligible` được hiểu là “nếu đi tới lớp xét cookie thì đã có ứng viên”; nó không vượt qua lựa chọn credentials của yêu cầu.

Ở thẻ cookie bị chặn, `credentialsGate` là `true`, nhưng `cookieDecision` là `blocked-in-fixture`. HTTP 401 vẫn nhìn được vì chính sách chia sẻ của fixture phù hợp. Không trộn `readableBody: true` với “nghiệp vụ thành công”; đọc được lỗi giúp ứng dụng xử lý lỗi đúng hợp đồng.

Ở thẻ wildcard/include, cookie cho sẵn là `absent`, nhưng kết quả vẫn `cors-blocked`. Mô hình cố ý tách “không có cookie thực tế” khỏi “đã chọn credentials mode include”. Đây là tình huống tự kiểm một suy luận, không phải công cụ tìm cách đọc một dịch vụ không cho phép.

### 7.4. Vì sao mã không phải một trình duyệt thu nhỏ?

Có bốn lựa chọn thiết kế đáng chú ý:

1. **Chỉ nhận ID của thẻ đã khai báo.** `getProfile` dùng `Object.hasOwn`, không nhận thuộc tính kế thừa như `toString`. Tập đích và tập chính sách đều cố định, không có ô dán URL hoặc header.
2. **Tách cấu hình khỏi quan sát.** `inspectRequest` chỉ lấy thuộc tính của constructor; `evaluate` tính mô hình bằng origin giả định. Không dùng việc constructor chạy được làm bằng chứng rằng URL được phép tải trong môi trường hiện tại.
3. **Giữ nguyên tình trạng không nhìn thấy.** Nhánh `cors-blocked` có `visibleStatus: null`; nhánh opaque có bề mặt 0 nhưng không cho body. Không nhét HTTP 200 bí mật của fixture vào trường trạng thái nhìn thấy.
4. **Giữ nguyên giới hạn bằng chứng.** `cookieState` và `httpStatus` là dữ kiện, không phải đo lường. Hàm trả plain object để người học đọc quyết định, không trả một `Response` giả rồi gọi nó là phản hồi trình duyệt.

Mã không có nhánh retry, không thực hiện ghi nghiệp vụ, không dùng `innerHTML` để hiện dữ kiện. Báo cáo dùng `textContent`. Tuy nhiên, việc có label, trạng thái và focus style không tự chứng minh trải nghiệm bàn phím hay công nghệ hỗ trợ đã đạt yêu cầu; cần thử trên trình duyệt và công cụ thật nếu đánh giá phần đó.

## 8. Kiểm thử và giới hạn kết luận

### 8.1. Trình tự đối chiếu

Mở tệp, chọn từng thẻ rồi bấm “Xem mô hình”. Không cần mở bảng mạng hay tương tác với dịch vụ nào. Bảng dưới là kỳ vọng của **hợp đồng mô hình**:

| Thẻ | credentials/cookie trong mô hình | Kết quả cần thấy |
| --- | --- | --- |
| 1. Public | Cổng đóng, cookie bị loại bởi cấu hình | `visible`, `cors`, status 200 |
| 2. Same-session | Cổng mở, ứng viên đủ điều kiện | `visible`, `basic`, status 200 |
| 3. Sibling-default | Khác origin nên cổng đóng | `visible`, `cors`, không có ứng viên phiên |
| 4. Sibling-session | Cổng mở, ứng viên đủ điều kiện | `visible`, `cors`, status 200 |
| 5. Blocked-cookie | Cổng mở nhưng cookie bị chặn | `visible`, status 401 |
| 6. Wildcard-include | Cookie vắng mặt không thay quy tắc mode | `cors-blocked`, status `null` |
| 7. Missing-policy | Không chia sẻ | `cors-blocked`, status `null` |
| 8. Same-origin-stop | Không tới lớp xét cookie | `mode-stop`, status `null` |
| 9. Opaque | Không có body cho script | `opaque`, status 0 |
| 10. Same-omit | Dù cùng origin, omit vẫn đóng cổng | `visible`, `basic`, status 200 |

Bấm “Chạy tự kiểm mô hình”. Hàm đã công bố kiểm tra 24 điều kiện, gồm các nhánh trên và bốn ID không hợp lệ. Kết quả dự kiến là `passed: 24`. Con số này chỉ mô tả kiểm tra code thuần của bài; không phải 24 lần trình duyệt thực thi cookie/CORS.

### 8.2. Ba mức bằng chứng không được tráo đổi

| Hoạt động | Chứng minh trong phạm vi nào? | Không chứng minh điều gì? |
| --- | --- | --- |
| Đọc `request.mode`/`credentials` | Constructor giữ cấu hình mong muốn | Cookie sẽ đi hay CORS sẽ cho đọc |
| Chạy `runModelChecks` | Các nhánh mô hình khớp thẻ dữ kiện | Thuật toán Fetch đầy đủ hoặc hành vi của browser |
| Kiểm thử tích hợp trong môi trường được phép | Hành vi cụ thể của tổ hợp app/dịch vụ/browser được thử | Mọi browser, tài khoản hay chính sách riêng tư khác |

Bài không cung cấp kiểm thử tích hợp mạng hoặc kết quả của browser thật. Không đổi sang `fetch` native để biến mô hình thành phép thử đối với endpoint bất kỳ. Trong công việc thực tế, kiểm thử tích hợp phải thuộc môi trường kiểm thử được cho phép, có dữ liệu tổng hợp và hợp đồng rõ ràng; không dùng tài khoản cá nhân để thử cấu hình.

### 8.3. Đọc lỗi mà không đoán quá mức

Một lỗi fetch ở frontend thường không tự cho biết toàn bộ nguyên nhân. Cần tách “không có Response đọc được” khỏi “có Response HTTP không thành công”. Không báo một thông điệp như “mật khẩu sai” chỉ từ một lỗi truy cập chung. Trong mô hình, các nhãn nguyên nhân rõ vì tác giả cho sẵn dữ kiện; ứng dụng thật không đương nhiên có cùng mức quan sát.

Mô hình cũng cố ý không ghi một nhãn `cookieSent: true`. Nhãn đó sẽ biến một dự đoán theo điều kiện thành khẳng định về sự kiện. `eligible-in-fixture` phù hợp hơn: ứng viên thỏa các giả định của bài, chưa có request mạng để quan sát.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Gọi hai subdomain cùng miền cha là cùng origin | Bỏ qua host; dễ kỳ vọng credentials đi theo `same-origin` ở thẻ sibling | So sánh scheme/host/port; `learn` và `api` khác host nên khác origin |
| Dùng `credentials: same-origin` như lệnh cấm mọi đích khác origin | Trộn điều kiện dùng phiên với mode; gán nhầm thẻ 3 thành mode-stop | Tách hai thuộc tính: thẻ 3 vẫn có thể đọc phản hồi công khai nhưng không mở cổng credentials |
| Báo đăng nhập thành công ngay khi chọn `include` | Cấu hình không tạo phiên; bỏ sót trạng thái cookie bị chặn hoặc hết hạn | Ghi “cấu hình cho phép”; chỉ xác nhận phiên bằng hợp đồng kết quả được phép |
| Coi include tương đương omit khi thẻ không có cookie | Bỏ qua quy tắc chia sẻ theo credentials mode; dự đoán sai thẻ 6 | Giữ `cors-blocked` ở thẻ wildcard/include dù cookie là absent |
| Đổi API JSON sang `no-cors` để cố đọc dữ liệu | Phản hồi opaque không cung cấp JSON cho script; đổi mode không cấp thêm quyền | Dừng ở giới hạn truy cập; chọn hợp đồng chia sẻ được bên quản lý cho phép thay vì tìm cách vượt giới hạn |
| Gộp HTTP 401 đọc được với lỗi CORS | Mất phân biệt có status nhìn thấy và không có Response đọc được | Đối chiếu thẻ 5 có 401 với thẻ 7 có status null; giữ thông báo theo đúng lớp |
| Ghi “máy chủ trả HTTP 0” cho opaque | Đọc nhầm bề mặt lọc thành mã HTTP thật; báo cáo nguyên nhân không có bằng chứng | Ghi response type opaque và status nhìn thấy 0, không suy mã nội bộ |
| Dùng việc frontend không thấy `Set-Cookie` để kết luận phiên không đổi | Header bị lọc không phải công cụ quan sát kho cookie; kết luận vượt quyền thấy dữ liệu | Dùng hợp đồng trạng thái phiên được phép; không đọc hay hiển thị giá trị cookie |
| Coi constructor thành công là lần truy cập thành công | `Request` chỉ mô tả cấu hình, chưa chạy quá trình tải; thẻ 8 bị suy sai | Tách quan sát constructor khỏi kết quả mô hình và khỏi kiểm thử tích hợp |
| Báo browser/cookie PASS từ hàm mô hình PASS | Mô hình không có transport hay cookie jar; dùng sai mức bằng chứng | Ghi rõ Node hoặc mô hình thuần; để native browser/CORS/cookie là chưa kiểm thử |

Cách sửa ở đây là sửa mô hình suy luận, không phải nới chính sách truy cập của một dịch vụ. Nếu một hợp đồng không cho frontend đọc dữ liệu, dừng ở kết luận đó và làm rõ thiết kế với bên quản lý được phép.

## Bài thực hành

Mỗi bài làm độc lập từ bản HTML gốc hoặc bằng bảng trên giấy. Không nối thêm dịch vụ, không thêm cookie, không nhập tài khoản thật.

### Bài 1. Hai ý nghĩa của cùng một chuỗi

Trang giả định vẫn là `https://learn.example.com`, đích là `https://api.example.com/catalog`.

- Cấu hình A: `mode: "cors"`, `credentials: "same-origin"`.
- Cấu hình B: `mode: "same-origin"`, `credentials: "omit"`.
- Phản hồi giả định cho phép origin ứng dụng đọc; dữ liệu công khai.

Hãy ghi quan hệ origin, khả năng dùng cookie theo credentials và điểm dừng của hai cấu hình. Không dùng một từ “bị chặn” chung cho cả hai.

### Bài 2. Chọn hợp đồng tối thiểu

Một danh mục có hai khóa học công khai, không cá nhân hóa và không cần trạng thái phiên. API được thiết kế để chia sẻ danh mục đó cho ứng dụng. Trong hai thẻ `public` và `sibling-session`, thẻ nào phù hợp hơn về nguyên tắc gửi thông tin tối thiểu? Nêu lý do mà không khẳng định một cấu hình đọc được sẽ luôn có JSON đúng schema.

### Bài 3. Phân loại bằng chứng

Bạn có ba mẩu thông tin:

1. Constructor trả `credentials === "include"`.
2. Mô hình trả `cookieDecision === "blocked-in-fixture"`.
3. Một báo cáo thử nghiệm được phép ghi browser đọc được HTTP 401, nhưng không ghi chi tiết cookie.

Với từng mẩu, nêu điều đã biết và một điều chưa thể kết luận. Không hợp nhất chúng thành kết luận về một lần truy cập duy nhất vì chưa có dữ kiện cho biết chúng thuộc cùng lần thử.

### Bài 4. Thêm kiểm tra thuần, không thêm truy cập

Trong `runModelChecks`, thêm một kiểm tra khẳng định thẻ `wildcard-include` có `visibleStatus === null` và một kiểm tra khẳng định `same-omit` vẫn có `responseType === "basic"`. Không đổi fixtures hoặc hàm `evaluate`. Kết quả `passed` mới phải là bao nhiêu? Tại sao hai kiểm tra này không kiểm tra CORS native?

### Bài 5. Viết lại thông báo giao diện

Một giao diện đang báo “Cookie đã gửi, đăng nhập thành công” ngay khi thấy `request.credentials === "include"`. Hãy viết hai thông báo ngắn phù hợp hơn:

- Một thông báo cho phòng thực hành chưa hề gửi yêu cầu.
- Một thông báo cho tình huống chỉ biết đọc được phản hồi HTTP 401.

Không đưa tên cookie, token, thông tin tài khoản hoặc lời khuyên tắt bảo vệ vào thông báo.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1:** Hai URL khác origin vì host khác. A không mở credentials sang đích khác origin nhưng mô hình vẫn có thể cho đọc phản hồi công khai qua CORS. B dừng theo giới hạn mode; đừng gọi nó là “thiếu cookie”.

**Bài 2:** Chọn nguyên tắc của `public`: `omit` khi dữ liệu công khai không cần phiên. Điều này không tự chứng minh HTTP, JSON hay schema đúng; hợp đồng dữ liệu vẫn cần được kiểm tra ở lớp đọc phản hồi.

**Bài 3:** (1) Biết cấu hình, chưa biết cookie thực tế hoặc phiên. (2) Biết kết quả mô hình theo dữ kiện giả định, chưa biết browser. (3) Biết phản hồi 401 đọc được trong lần thử đã báo, chưa biết nguyên nhân trạng thái phiên hay chi tiết cookie. Không chuyển bằng chứng giữa các lần thử.

**Bài 4:** Thêm trước dòng `return` trong hàm tự kiểm:

```javascript
check(evaluate("wildcard-include").visibleStatus === null,
      "không lộ status khi mô hình không chia sẻ");
check(evaluate("same-omit").responseType === "basic",
      "omit không đổi quan hệ cùng origin");
```

Kết quả tăng từ 24 lên 26 nếu giữ nguyên toàn bộ kiểm tra gốc. Hai điều kiện chỉ đọc plain object của mô hình; không thực hiện thuật toán CORS của trình duyệt hay dùng kho cookie.

**Bài 5:** Ví dụ thứ nhất: “Đã chọn cấu hình include; đây mới là mô tả, chưa có yêu cầu mạng.” Ví dụ thứ hai: “Đọc được HTTP 401; trạng thái phiên chưa được xác nhận.” Không thông báo thành công đăng nhập từ một lựa chọn cấu hình.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đổi path hoặc thêm port HTTPS mặc định không làm đổi origin, nhưng đổi sang port 8443 có thể làm đổi origin?
2. `HttpOnly` có nghĩa là cookie sẽ không đi theo một yêu cầu phù hợp hay không? Tại sao không nên suy điều này từ API script?
3. Ngoại lệ điều hướng cấp cao của SameSite Lax có tự áp dụng cho mọi lần đọc API bằng JavaScript không?
4. Với phản hồi cross-origin dùng credentials mode include, vì sao không được suy quyền đọc từ việc máy có hay không có cookie?
5. Cùng là chưa có JSON cho giao diện, `cors-blocked` và `opaque` khác nhau ở bề mặt status mà mô hình cho thấy như thế nào?
6. Nếu môi trường không có `Request`, phần nào của demo vẫn chạy, phần nào phải ghi không có bằng chứng?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Origin HTTPS thông thường dùng scheme, host và port đã chuẩn hóa, không dùng path. Port 443 là mặc định HTTPS nên được chuẩn hóa tương đương; 8443 là port khác nên không cùng origin với URL mặc định.
2. Không. HttpOnly hạn chế quyền đọc/ghi qua API script; nó không tự loại cookie khỏi yêu cầu mạng phù hợp. Bài chỉ bàn điều kiện và không quan sát cookie thật, nên không thể suy cookie được gửi từ việc script nhìn thấy hay không.
3. Không. Điều hướng cấp cao và lần đọc API là các ngữ cảnh khác nhau. Cần đọc điều kiện SameSite cùng ngữ cảnh cụ thể và chính sách nền tảng, không đổi tên một fetch thành điều hướng để áp ngoại lệ.
4. Quy tắc chia sẻ nhìn credentials mode đã chọn, còn sự tồn tại cookie là điều kiện khác. Cookie absent không biến include thành omit; thẻ 6 vì thế vẫn không chia sẻ theo hợp đồng mô hình.
5. Nhánh cors-blocked không tạo bề mặt Response đọc được trong mô hình nên status là null; nhánh opaque mô tả bề mặt lọc có status 0 và body không đọc được. Cả hai đều không cho suy mã HTTP nội bộ hay đọc JSON.
6. `evaluate` và bộ tự kiểm vẫn chạy bằng dữ kiện cố định; `inspectRequest` ghi `supported: false`. Không có quan sát constructor, và dù constructor có sẵn cũng chưa có bằng chứng về transport, CORS hay cookie native.

</details>

## Checklist trước khi xuất bản

- [ ] So sánh đúng origin HTTPS theo scheme/host/port, không gom hai subdomain thành cùng origin hoặc tự tính site bằng hai nhãn cuối.
- [ ] Phân biệt `mode: same-origin` với `credentials: same-origin` bằng kết quả khác nhau của thẻ sibling và thẻ mode-stop.
- [ ] Ghi rõ mặc định chuẩn credentials là same-origin, còn cấu hình công khai mặc định của demo là omit.
- [ ] Không thông báo đã gửi cookie hoặc đã đăng nhập chỉ từ thuộc tính Request hay nhãn eligible-in-fixture.
- [ ] Giữ tách biệt cookie absent/blocked, quyền dùng credentials và hợp đồng đọc phản hồi.
- [ ] Phân biệt phản hồi 401 đọc được, cors-blocked có status null và opaque có status nhìn thấy 0.
- [ ] Không đọc Set-Cookie ở frontend, không thêm cookie/token/tài khoản thật hoặc hàm vận chuyển vào demo.
- [ ] Chỉ nhận mười ID cố định; ID lạ bị từ chối, không biến trường chọn thành ô nhập URL hay header.
- [ ] Chạy tự kiểm mô hình và đối chiếu 24 điều kiện; bài 4 trên bản sao phải tăng riêng lên 26.
- [ ] Thử đường thiếu Request ở lớp mô hình có kiểm soát và báo supported false, không gọi đó là kiểm thử trình duyệt.
- [ ] Ghi native browser/CORS/cookie/keyboard/AT là chưa kiểm thử nếu chưa có bằng chứng thật; Mermaid chỉ là sơ đồ quyết định.
- [ ] Giữ tên nguồn, phạm vi trích dẫn và nhãn Internet-Draft của 6265bis; không biến bản dự thảo thành RFC đã ban hành.

## Kết luận

Khi chọn cấu hình, hãy viết ra điều tài nguyên cần trước: công khai hay cần phiên, cùng hay khác origin, frontend cần đọc loại dữ liệu gì. Sau đó tách quyền dùng credentials, điều kiện cookie và quyền đọc phản hồi. `include` không tự đăng nhập, `no-cors` không mở JSON và một bài kiểm tra mô hình không thay cho kiểm thử tích hợp có phạm vi.

Các nguồn đã dẫn là nơi đối chiếu ngữ nghĩa nền tảng; tập mười thẻ, tên trạng thái, giao diện và hợp đồng kiểm tra là thiết kế giảng dạy của bài. Phạm vi chủ ý nhỏ giúp bạn nhìn đúng quyết định mà không tạo thêm truy cập mạng hoặc động đến phiên thật.

## Tài liệu tham khảo

- [WHATWG Fetch — Requests và credentials mode](https://fetch.spec.whatwg.org/#concept-request-credentials-mode): tra ba giá trị credentials và vai trò của mode; phân biệt mô tả Request với quá trình fetch.
- [WHATWG Fetch — CORS protocol and credentials](https://fetch.spec.whatwg.org/#cors-protocol-and-credentials): đối chiếu quy tắc chia sẻ theo credentials mode, không suy từ cookie hiện có.
- [WHATWG HTML — Origins và Sites](https://html.spec.whatwg.org/multipage/browsers.html#origin): tra định nghĩa origin và liên kết sang mô hình site, không dùng miền cha như phép so sánh origin.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html#section-4.1.2): tra Domain/Path, Secure và HttpOnly; không phải nguồn cho mọi chính sách riêng tư trình duyệt hiện đại.
- [HTTP Working Group — bản dự thảo 6265bis, SameSite](https://httpwg.org/http-extensions/draft-ietf-httpbis-rfc6265bis.html#name-the-samesite-attribute): tra các ngữ cảnh SameSite; đây là Internet-Draft đang phát triển, không gọi là RFC đã xuất bản.

Các nguồn định nghĩa ngữ nghĩa nền tảng, không chứng nhận demo đã thử trên browser thật. Mười thẻ và hàm quyết định là mô hình thu hẹp của bài; nhánh thiếu hay bị lọc dữ liệu phải được giữ nguyên, không diễn giải thành lời mời tìm cách mở rộng truy cập.
