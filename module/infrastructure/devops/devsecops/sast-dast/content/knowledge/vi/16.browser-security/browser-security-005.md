# CSRF trên thao tác thay đổi trạng thái

Một người dùng đang đăng nhập vào ứng dụng có thể đồng thời mở trang web khác trong cùng trình duyệt. Nếu trang bên ngoài khiến browser gửi request đến ứng dụng đã đăng nhập, một số **thông tin xác thực gắn tự động với request**, đặc biệt là cookie phiên theo chính sách trình duyệt, có thể được gửi theo. Nếu máy chủ chỉ kiểm tra “request này mang phiên hợp lệ” rồi thực hiện **thao tác thay đổi trạng thái** mà thiếu biện pháp chống giả mạo phù hợp, ứng dụng có thể mắc **Cross-Site Request Forgery (CSRF)**.

Đây là vấn đề về **nguồn gốc của hành động được yêu cầu**, không đơn thuần là xác thực danh tính. Người dùng A đã đăng nhập thật; server cũng nhìn thấy session A thật. Điểm yếu nằm ở việc server không đủ căn cứ phân biệt hành động do giao diện/luồng được phép của A khởi tạo với hành động bị một nguồn web khác dụ browser gửi.

Bài học thuộc chương **Bảo mật trình duyệt** của module **DEVSECOPS_SAST_DAST**. Nội dung kết hợp tư duy **SAST** khi đọc mã Spring Security hoặc JavaScript, **DAST** khi quan sát request trong trình duyệt và **OWASP ZAP**, rồi thực hành ghi bằng chứng, phân loại cảnh báo sai và thiết kế kiểm thử chống CSRF trong **CI/CD**. Các ví dụ chỉ dùng **lab/staging đã được cấp quyền**, tài khoản và dữ liệu giả; không thử thao tác thay đổi dữ liệu người dùng trên môi trường ngoài phạm vi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả **điều kiện cần** để một thao tác thay đổi trạng thái có nguy cơ CSRF và phân biệt CSRF với **XSS, CORS, authentication và authorization**.
2. Giải thích vì sao cookie/session có thể được browser tự gửi theo request, vai trò và giới hạn của `SameSite=Strict/Lax/None`, `Secure` và `HttpOnly`.
3. Nhận diện các thao tác nhạy cảm như cập nhật email, đổi cài đặt, chuyển trạng thái đơn, thêm phương thức thanh toán hoặc đăng xuất; hiểu vì sao **GET gây thay đổi dữ liệu** là dấu hiệu thiết kế nguy hiểm.
4. So sánh **synchronizer CSRF token**, **signed double-submit cookie**, kiểm tra `Origin/Referer` và **Fetch Metadata** như những lớp kiểm soát bổ sung.
5. Cấu hình/kiểm tra CSRF trong Spring Security và trong frontend dùng form hoặc `fetch()`.
6. Thiết kế **positive/negative controls** để chứng minh request hợp lệ được phép thực hiện, còn request thiếu/sai token được chặn khi phiên vẫn hợp lệ.
7. Đọc kết quả **ZAP**, **Semgrep** và **CodeQL** theo ngữ cảnh; phân biệt lỗ hổng xác nhận với trường hợp chưa bao phủ hoặc alert quá rộng.
8. Đưa test và bằng chứng vào CI/CD mà không làm hỏng dữ liệu, lộ cookie/token hoặc tuyên bố an toàn vượt quá phạm vi đã thử.

## 2. Cơ chế CSRF: browser, cookie và hành động thay đổi trạng thái

### 2.1. Mô hình request trong tình huống điển hình

Giả sử một ứng dụng lab tại `https://account.lab.example.test` sử dụng cookie phiên. Người dùng đã đăng nhập vào ứng dụng; một trang bên ngoài cùng trình duyệt có thể tạo yêu cầu điều hướng hoặc biểu mẫu gửi tới địa chỉ của ứng dụng. Browser quyết định có gửi cookie hay không theo **cookie scope, SameSite, loại điều hướng, phương thức, HTTPS và chính sách hiện tại**.

```mermaid
sequenceDiagram
    participant U as Người dùng thử nghiệm
    participant X as Trang khác trong lab
    participant B as Trình duyệt
    participant A as Ứng dụng có phiên
    U->>A: Đăng nhập hợp lệ
    A-->>B: Set-Cookie phiên theo chính sách
    U->>X: Mở trang khác
    X->>B: Tạo yêu cầu đến endpoint thay đổi trạng thái
    Note over B: Browser quyết định có gửi cookie hay không
    B->>A: Request có thể kèm cookie phiên
    A->>A: Kiểm tra session, origin/token và quyền
    alt Thiếu kiểm soát CSRF và đủ điều kiện cookie
        A-->>B: Thao tác có thể bị thực hiện
    else Có kiểm soát phù hợp
        A-->>B: Từ chối hoặc không thay đổi trạng thái
    end
```

Điểm đáng chú ý: trang ngoài **không cần đọc cookie phiên** để tạo yêu cầu. Trong một số ngữ cảnh, browser có thể tự gắn cookie nếu chính sách cho phép. Vì thế `HttpOnly` (chặn JavaScript đọc cookie) là biện pháp quan trọng đối với một số nguy cơ, **nhưng không tự thay thế kiểm soát CSRF**.

### 2.2. Bốn điều kiện cần phân tích

| Điều kiện | Câu hỏi cụ thể |
| --- | --- |
| **Thao tác có tác dụng phụ** | Endpoint có đổi email, lưu cài đặt, thay quyền, tạo/hủy đơn, chuyển tiền test hoặc xóa bản ghi không? |
| **Quyền được gắn tự động** | Cookie, HTTP authentication, client certificate hoặc cơ chế khác có được browser tự gửi trong bối cảnh này không? |
| **Nguồn bên ngoài có thể kích hoạt request** | Browser có thể tạo một navigation/form/request phù hợp method, media type và ràng buộc của endpoint không? |
| **Server thiếu rào chắn thích hợp** | Có token chống CSRF, xác minh Origin/Referer, Fetch Metadata và/hoặc bảo vệ khác phù hợp không? |

Nếu một điều kiện quyết định **được chứng minh không tồn tại**, giả thuyết CSRF cụ thể có thể không áp dụng. Nhưng cần kết luận **trong đúng cấu hình và luồng đã kiểm tra**, không dùng câu “API này không có CSRF” cho mọi client hoặc mọi cách xác thực.

### 2.3. Ví dụ thay đổi email trong môi trường test

Giả sử endpoint này dùng session cookie và chưa triển khai CSRF protection:

```http
POST /account/profile/email
Content-Type: application/x-www-form-urlencoded
Cookie: SESSION=<cookie do browser quản lý>

email=alice.new@example.test
```

Với tài khoản thử nghiệm `alice`, request trên thay đổi email hồ sơ. Nếu ứng dụng chỉ kiểm tra session và quyền sửa hồ sơ mà **không kiểm tra nguồn của thao tác hoặc CSRF token**, cần điều tra khả năng một trang khác khiến browser gửi một form tương tự. Khả năng thực sự được gửi kèm cookie còn phụ thuộc **SameSite và môi trường browser**, không nên kết luận từ mỗi đoạn controller.

Đối với mục đích học tập, hãy quan sát request và state trong **hai origin lab do bạn sở hữu**, tuyệt đối không thiết kế một trang thử nhắm tài khoản thật của người khác. Việc test chỉ để xác nhận hàng rào ở endpoint đã được cho phép.

## 3. CSRF không phải XSS, CORS hay lỗi phân quyền

| Cơ chế | Bản chất | Ví dụ kiểm soát đúng lớp |
| --- | --- | --- |
| **Authentication** | Xác định người gọi/phiên | Session, login, token hợp lệ |
| **Authorization/BOLA** | Xác định người đó được thao tác tài nguyên nào | Kiểm tra object owner, tenant, role ở server |
| **CSRF** | Ngăn nguồn web ngoài ý muốn lợi dụng quyền browser tự gửi | Token chống CSRF, kiểm tra nguồn gốc và cookie policy |
| **XSS** | Ngăn dữ liệu không tin cậy bị browser thực thi như mã | Output encoding/DOM API an toàn, sanitizer theo ngữ cảnh |
| **CORS** | Điều khiển quyền JavaScript của origin khác truy cập tài nguyên cross-origin theo giao thức CORS | CORS allowlist phù hợp, không mở credential cho nguồn tùy ý |
| **Clickjacking** | Ngăn giao diện bị nhúng/che phủ để lừa thao tác | `frame-ancestors` và kiểm soát UI phù hợp |

**Một request có session hợp lệ vẫn có thể là CSRF** nếu hành động không xuất phát từ ngữ cảnh mà server cho phép. **Một request có CSRF token hợp lệ vẫn có thể là BOLA** nếu server không kiểm tra quyền đối với tài nguyên. Hai loại test cần tách riêng.

### 3.1. Vì sao CORS không phải cơ chế chống CSRF toàn diện?

CORS thường quyết định **script từ origin khác có được truy cập response** và, với những request cần preflight, browser có cho gửi tiếp request đó hay không. Nhưng **form HTML bình thường hoặc các loại request “simple” có thể được browser gửi** mà không cần quyền đọc response. Vì vậy cấu hình CORS nghiêm ngặt không tự chứng minh ứng dụng chặn được CSRF.

Một ứng dụng chỉ nhận JSON với media type được kiểm tra nghiêm, không chấp nhận form/content-type đơn giản và không bật CORS credential tùy ý có thể làm một số kịch bản cross-origin khó xảy ra. Tuy nhiên, cần kiểm tra **thực tế parser, route và mọi cách nhập liệu**, không dùng câu “API là JSON nên chắc chắn không có CSRF” như một quy tắc chung.

### 3.2. XSS có thể làm mất ý nghĩa của nhiều kiểm soát CSRF

Nếu kẻ tấn công có thể chạy JavaScript **trong chính origin của ứng dụng** bằng XSS, mã đó thường có khả năng gọi API, đọc token có thể truy cập từ DOM hoặc thực hiện hành động như người dùng, tùy chính sách và quyền. Do đó **chống CSRF không thay thế chống XSS**; phải xử lý XSS và kiểm soát đầu ra như các lớp riêng.

### 3.3. Token CSRF không thay xác thực hoặc phân quyền

Token chống CSRF nên gắn với session/luồng phù hợp, nhưng **token hợp lệ không phải chứng cứ user được quyền đổi bản ghi người khác**. Dùng đồng thời authentication, authorization, CSRF protection, validation nghiệp vụ và audit đối với thao tác quan trọng.

## 4. Các phương thức HTTP và tác dụng phụ

### 4.1. GET được thiết kế là phương thức an toàn về ý nghĩa

Theo ngữ nghĩa HTTP, phương thức **safe** như GET chủ yếu để lấy thông tin, không nhằm yêu cầu thay đổi trạng thái ứng dụng. Một controller GET vô tình gửi email, hủy đơn hoặc cập nhật cài đặt khi được gọi là dấu hiệu cần rà soát; trình duyệt, crawler, prefetcher và các công cụ khác có thể kích hoạt URL mà người dùng không cố tình xác nhận hành động.

Ví dụ mô hình sai:

```java
@GetMapping("/orders/{id}/cancel")
public String cancel(@PathVariable long id, Principal principal) {
    orderService.cancelForUser(id, principal.getName());
    return "redirect:/orders";
}
```

Vấn đề không chỉ nằm ở **thiếu token**: **thiết kế GET để gây tác dụng phụ** đã làm tăng bề mặt kích hoạt ngoài ý muốn. Cần dùng một thao tác thay đổi trạng thái đúng method, có authorization, ràng buộc nghiệp vụ, CSRF protection nếu dùng quyền tự gắn, và test hồi quy.

### 4.2. POST/PUT/PATCH/DELETE cần bảo vệ theo ngữ cảnh

Trong ứng dụng web dùng session cookie, các phương thức như POST, PUT, PATCH và DELETE thường biểu diễn yêu cầu thay đổi trạng thái. Spring Security CSRF protection thường áp dụng mặc định với **các phương thức không thuộc nhóm safe**, khi bảo vệ này được bật.

Chuyển GET gây side effect thành POST **là cần thiết nhưng chưa đủ**. Một HTML form có thể gửi POST trong những trường hợp browser cho phép, do đó endpoint cookie-authenticated vẫn cần các rào chắn thích hợp. Tương tự, một API PUT/DELETE không miễn CSRF chỉ vì form HTML chuẩn không tự gửi trực tiếp phương thức ấy: có thể tồn tại method override hoặc cơ chế khác, phải xem cách route được gọi.

### 4.3. Redirect sau POST

Mẫu **Post/Redirect/Get** có thể giảm việc browser gửi lại form khi refresh; server xử lý POST rồi dùng redirect phù hợp về trang kết quả. Nhưng **redirect không tự bảo vệ CSRF**. Kiểm tra token/origin phải diễn ra **trước khi thực hiện tác dụng phụ**, không đặt sau lệnh lưu DB hoặc trước khi render kết quả.

### 4.4. Danh mục thao tác nhạy cảm

| Nhóm | Ví dụ | Bằng chứng cần tìm |
| --- | --- | --- |
| Hồ sơ | Đổi email/điện thoại/địa chỉ | Ai được sửa, session, CSRF token, audit |
| Tài khoản | Đổi mật khẩu, liên kết SSO, bật MFA | Re-auth khi cần và bảo vệ CSRF, không lộ secret |
| Nghiệp vụ | Tạo/hủy đơn, cập nhật giỏ, duyệt yêu cầu | Owner/tenant, trạng thái hợp lệ, side effects |
| Quản trị | Tạo người dùng, sửa quyền, đổi cấu hình | Role, xác nhận hành động, CSRF protection |
| Thanh toán | Thêm phương thức, khởi tạo/chốt giao dịch | Test sandbox, idempotency, xác nhận riêng |
| Phiên | Logout hoặc đổi trạng thái phiên | Chống logout CSRF theo yêu cầu sản phẩm |
| Upload/xóa | Tải lên, xóa tài liệu | Object authorization, CSRF, kiểm soát nội dung |

Một endpoint có thể **không ghi DB** nhưng vẫn tạo tác dụng phụ, ví dụ gửi email hoặc đẩy message vào queue. Khi lập danh mục CSRF, nên xem **hành vi nghiệp vụ thực** thay vì chỉ tìm `repository.save()`.

## 5. Hiểu cookie SameSite: một lớp giảm rủi ro, không phải bảo đảm tuyệt đối

### 5.1. Phân biệt origin và site

**Origin** gồm scheme, hostname và port. **Site** trong chính sách cookie hiện đại dựa trên scheme và miền có thể đăng ký theo cách browser xác định; hai subdomain có thể **khác origin nhưng cùng site**. Ví dụ:

```text
https://app.example.test       ↔ https://help.example.test
khác origin                    có thể cùng site

https://app.example.test       ↔ https://external.example.org
khác origin                    khác site
```

Vì thế, `SameSite` không phải một bộ lọc “chỉ cho đúng origin”. Nếu tổ chức có nhiều subdomain, một subdomain kém tin cậy hoặc do bên thứ ba quản lý cần được xem như yếu tố đe dọa **ngay cả khi cookie có SameSite=Lax/Strict**, tùy kiểu yêu cầu và kiểm soát server.

### 5.2. Ba giá trị SameSite cần biết

| Thuộc tính | Ý nghĩa khái quát | Lưu ý khi đánh giá CSRF |
| --- | --- | --- |
| `SameSite=Strict` | Cookie bị hạn chế mạnh với request cross-site | Có thể ảnh hưởng luồng điều hướng hoặc login từ site khác |
| `SameSite=Lax` | Cookie được gửi cho nhiều request same-site và một số **top-level cross-site navigation dùng phương thức safe** | Không đủ để biện minh cho thao tác thay đổi trạng thái bằng GET |
| `SameSite=None; Secure` | Cho phép cookie trong những ngữ cảnh cross-site phù hợp, chịu thêm chính sách browser; yêu cầu `Secure` trong browser hiện đại | Không tự giảm nguy cơ CSRF; cần kiểm soát ở server |

Chi tiết browser khác nhau theo phiên bản, đặc biệt khi cookie **không khai báo SameSite** và browser áp dụng mặc định Lax hoặc một số ngoại lệ chuyển tiếp trong trường hợp cụ thể. **Không suy từ mặc định rằng mọi cross-site POST chắc chắn bị chặn**; ghi rõ trình duyệt, chính sách cookie thực tế, hình thức điều hướng và kết quả quan sát.

### 5.3. Các thuộc tính cookie khác

- `Secure` giúp giới hạn gửi cookie trên kết nối HTTPS phù hợp; không tự xác minh nguồn thao tác.
- `HttpOnly` ngăn JavaScript truy cập trực tiếp giá trị cookie qua API như `document.cookie`; browser vẫn có thể tự gửi cookie khi chính sách cho phép.
- `Domain` và `Path` xác định phạm vi gửi cookie; không phải ranh giới authorization.
- Tên cookie với prefix hỗ trợ như `__Host-` có thể giúp ràng buộc phạm vi cookie khi dùng đúng điều kiện hỗ trợ, nhưng **không thay CSRF token**.
- Cookie của hệ thống OAuth/SSO có thể cần chính sách khác cookie phiên ứng dụng; phải kiểm tra luồng đăng nhập/callback được phép.

### 5.4. Cần kiểm tra cookie ở runtime

SAST đọc dòng `Set-Cookie` chưa chắc biết reverse proxy, gateway hoặc browser cuối cùng đã xử lý ra sao. DAST/browser test nên quan sát **cookie attributes, origin, đường redirect và request thực sự gửi cookie** trong lab; không đưa giá trị cookie vào tài liệu hay log công khai.

## 6. Biện pháp chống CSRF: kết hợp server-side và browser policy

### 6.1. Synchronizer token pattern

Ứng dụng tạo một **giá trị khó đoán** gắn với session hoặc ngữ cảnh xác thực phù hợp, đưa token vào form/trang/luồng frontend hợp lệ và kiểm tra token khi nhận request thay đổi trạng thái. Giá trị token không nên được chấp nhận chỉ vì nó “trông giống token”; cần xác minh liên kết và vòng đời tương ứng.

```mermaid
sequenceDiagram
    participant B as Browser người dùng test
    participant S as Server
    B->>S: GET form trong phiên hợp lệ
    S-->>B: Form kèm CSRF token
    B->>S: POST action + cookie phiên + CSRF token
    S->>S: Kiểm tra session, quyền, token và nghiệp vụ
    alt Token đúng, quyền hợp lệ
        S-->>B: Thực hiện hành động
    else Token thiếu hoặc không hợp lệ
        S-->>B: Từ chối trước khi đổi trạng thái
    end
```

**Cách thử đúng:** giữ session đang authenticated, so sánh một POST **có token hợp lệ** với một POST tương tự **thiếu hoặc sai token**, và kiểm tra bất biến dữ liệu. Nếu tất cả request đều 401 vì chưa đăng nhập, bạn **chưa kiểm thử được CSRF**.

### 6.2. Double-submit cookie và token có chữ ký

Trong một số thiết kế không lưu CSRF token trong server session, browser nhận một cookie CSRF và gửi cùng giá trị trong một trường/header riêng. Với mô hình double-submit, **không chỉ so sánh hai chuỗi ngẫu nhiên mà không ràng buộc**; cần cấu trúc khó giả mạo, thường là **signed double-submit token gắn với session** hoặc tương đương theo khuyến nghị và framework phù hợp.

Không nhầm cookie phiên với **cookie CSRF token**: một số frontend cần đọc token CSRF để đưa vào header, nên CSRF cookie có thể được cấu hình cho phép JavaScript đọc trong môi trường được phép. Quyết định đó **không có nghĩa** cookie xác thực nên bỏ `HttpOnly`.

### 6.3. Kiểm tra Origin và Referer

Server có thể so sánh `Origin` hoặc, trong một số điều kiện, `Referer` với danh sách origin được phép và cách thiết kế của ứng dụng. Đây là lớp phòng vệ hữu ích, đặc biệt cho endpoint thay đổi trạng thái, nhưng cần thiết kế xử lý:

- browser/client nào gửi header gì theo bối cảnh;
- reverse proxy/forwarded headers nào được tin cậy;
- origin có scheme, host và port nào được cho phép;
- tình huống header không có hoặc bị rút gọn do chính sách riêng tư;
- đường hợp lệ liên quan SSO, subdomain, mobile app hoặc API server-to-server.

Không nên coi việc header không tồn tại là “nguồn đáng tin” mặc định. Tuy nhiên, một chính sách từ chối toàn bộ request không có Origin **cũng cần được kiểm tra với client hợp lệ**. Phải xác định rule fail-closed nào phù hợp sản phẩm, không dùng regex khớp một phần hostname có thể bị hiểu nhầm.

### 6.4. Fetch Metadata

Các header như `Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest` cung cấp tín hiệu về ngữ cảnh browser gửi request. Chúng có thể giúp **chặn request cross-site không mong muốn** ở gateway/server theo policy.

Nhưng đây là **phòng vệ nhiều lớp**, không phải bằng chứng mọi browser/client đều gửi header hoặc một endpoint có thể bỏ CSRF token. Khi triển khai, cần tính đến browser hỗ trợ khác nhau, yêu cầu same-site khác origin và các client không phải browser; kiểm tra hành vi chứ không chỉ tìm sự tồn tại của header.

### 6.5. Những biện pháp không được xem là thay thế

| Biện pháp | Điều nó có thể làm | Vì sao chưa đủ |
| --- | --- | --- |
| Kiểm tra session | Biết ai đang được xác thực | Không chứng minh họ chủ động yêu cầu hành động |
| Kiểm tra role | Chặn hành động ngoài quyền | Một thao tác **trong quyền** của nạn nhân vẫn có thể bị giả mạo |
| `HttpOnly` | Bảo vệ cookie khỏi đọc trực tiếp bằng JS | Cookie vẫn có thể được browser gửi tự động |
| CORS nghiêm ngặt | Hạn chế việc script cross-origin đọc tài nguyên và một số request | HTML form/navigation vẫn có thể tạo request trong điều kiện cho phép |
| `SameSite` | Giảm một số đường tự gửi cookie cross-site | Không bảo vệ mọi bối cảnh, nhất là GET gây side effect và same-site khác origin |
| Kiểm tra `Content-Type` | Chặn request không đúng media type | Cần xem mọi route/client; không thay token khi cookie tự gửi |
| CAPTCHA hoặc modal | Bổ sung rào chắn cho một số thao tác | Không phải mô hình chống CSRF tổng quát |
| Chỉ kiểm tra `POST` | Nhận ra phương thức không safe | POST vẫn có thể là CSRF nếu thiếu rào chắn |

## 7. Kiểm tra CSRF trong Spring Security

### 7.1. Vai trò của SecurityFilterChain

Trong ứng dụng Spring Security sử dụng session cookie, CSRF protection thường được bật mặc định ở cấu hình web phù hợp; với ứng dụng có cấu hình bảo mật tùy chỉnh phải **xác minh filter chain thực tế và các đường bỏ qua**.

Ví dụ cấu hình minh họa với Spring Security hiện đại:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class WebSecurityConfig {

    @Bean
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults());
        return http.build();
    }
}
```

Đoạn code chỉ mô tả một ứng dụng lab dùng form login và CSRF protection; trong dự án thật còn cần chính sách route, session, logout, error handling, phiên bản Spring Security và client phù hợp. **Không diễn giải nó là cấu hình bảo mật hoàn chỉnh**.

### 7.2. Tránh tắt CSRF cho toàn ứng dụng vì API trả JSON

Một mẫu cấu hình cần rà soát:

```java
// Chỉ là dấu hiệu để điều tra, không khuyến nghị sao chép.
http.csrf(csrf -> csrf.disable());
```

**Tắt CSRF không tự là lỗ hổng ở mọi kiến trúc.** Một API thật sự stateless, không dùng bất kỳ thông tin xác thực nào mà browser tự đính kèm và chỉ chấp nhận token được client gắn trong header theo luồng được kiểm soát có hồ sơ đe dọa khác ứng dụng cookie-session. Tuy nhiên, nếu cùng ứng dụng vẫn nhận cookie phiên cho các POST có tác dụng phụ, tắt CSRF toàn cục là dấu hiệu rủi ro cần kiểm chứng kỹ.

Đừng cho rằng `SessionCreationPolicy.STATELESS` tự làm trình duyệt ngừng gửi cookie hoặc xóa mọi hình thức xác thực tự động. Cần kiểm tra **filter chains, authentication mechanism, cookie behaviour và endpoint thực tế**.

### 7.3. Form Thymeleaf và token ẩn

Với ứng dụng Spring MVC/Thymeleaf, biểu mẫu thay đổi trạng thái cần gửi token theo cơ chế Spring Security đang dùng. Ví dụ một form mô tả cách truyền token nếu model có thuộc tính `_csrf`:

```html
<form method="post" th:action="@{/account/profile/email}">
  <label for="email">Email mới (tài khoản test)</label>
  <input id="email" name="email" type="email" required>
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Lưu</button>
</form>
```

Trong một số cấu hình tích hợp Spring MVC/Thymeleaf, token hidden có thể được framework chèn tự động. **Không chèn trùng một cách máy móc**; kiểm tra HTML thực tế và request qua DevTools/ZAP để bảo đảm token hợp lệ được gửi đúng tên. Cũng phải xem token có bị lộ trong log, URL hoặc nội dung chia sẻ công khai không.

### 7.4. Frontend SPA dùng fetch và CSRF token

Nếu ứng dụng dùng cookie-session và API JSON, frontend thường cần lấy token từ **nguồn được ứng dụng tin cậy** (ví dụ HTML/meta hoặc endpoint được thiết kế cho việc cung cấp token), rồi gửi trong header phù hợp:

```javascript
// Ví dụ minh họa: token đã được lấy qua luồng do server thiết kế.
async function updateEmail(newEmail, csrfToken) {
  const response = await fetch('/api/profile/email', {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRF-TOKEN': csrfToken
    },
    body: JSON.stringify({ email: newEmail })
  });
  if (!response.ok) {
    throw new Error('Request rejected or failed');
  }
  return response.json();
}
```

**Lưu ý:** tên header CSRF, nguồn token, thời điểm rotation, repository token và cách Spring Security giải mã/so sánh có thể khác giữa các cấu hình. Một số bản Spring Security có cơ chế token deferred hoặc xử lý token cho SPA cần cấu hình riêng. Không giả định chỉ thêm `X-CSRF-TOKEN` trong frontend sẽ tương thích mọi backend.

Nếu người học chọn `CookieCsrfTokenRepository.withHttpOnlyFalse()` cho SPA, phải hiểu nó cho phép JavaScript đọc **cookie CSRF**; không tự động coi đây là cấu hình tốt cho mọi ứng dụng, và **không dùng cách ấy cho session cookie xác thực**. Với XSS, token JS-accessible có thể bị lạm dụng, nên vẫn phải bảo vệ DOM và script.

### 7.5. Filter chain, route ngoại lệ và phương thức unsafe

Khi review source, hãy xác nhận:

- Có **nhiều SecurityFilterChain** hay không; chain nào khớp endpoint quan trọng?
- `csrf.disable()` hay danh sách `ignoringRequestMatchers(...)` áp dụng đến đường nào?
- Controller có side effect trên GET hoặc route method override không?
- Endpoint webhook server-to-server có cơ chế xác thực/chữ ký riêng không, được ngoại lệ có chủ đích và đủ hẹp không?
- Test servlet/MVC có chạy filter chain thật và dùng session/CSRF đúng không?
- Có dùng `permitAll()` khiến người rà soát hiểu nhầm? **Cho phép truy cập route không đồng nghĩa bỏ kiểm tra CSRF**.

**Đừng tắt CSRF cho mọi API chỉ để webhook POST hoạt động.** Nếu ngoại lệ thật sự cần cho request server-to-server, giới hạn matcher, xác minh cơ chế xác thực riêng và lưu bằng chứng phê duyệt.

## 8. Cách kiểm thử CSRF an toàn: positive và negative controls

### 8.1. Xây ma trận điều kiện

Đối với thao tác đổi email giả trong staging:

| Ca | Authentication | CSRF token | Dữ liệu/hành động | Kỳ vọng |
| --- | --- | --- | --- | --- |
| **P1 — Positive control** | Alice hợp lệ | Token đúng của phiên | Đổi email test A→A2 | Được phép nếu authorization và validation đạt |
| **N1 — Thiếu token** | **Cùng phiên Alice** | Không gửi | Đổi A2→A3 | Bị từ chối trước khi thay đổi trạng thái |
| **N2 — Token sai** | **Cùng phiên Alice** | Giá trị không hợp lệ | Đổi A2→A3 | Bị từ chối, state không đổi |
| **N3 — Guest** | Không có phiên | Không có | Đổi email | Bị từ chối, nhưng **không đủ một mình để kiểm chứng CSRF** |
| **N4 — Sai quyền** | Bob hợp lệ | Token Bob hợp lệ | Cố đổi dữ liệu Alice | Bị từ chối do authorization; kiểm tra BOLA riêng |
| **R1 — Hồi quy** | Alice hợp lệ | Token hợp lệ mới | Một lần cập nhật hợp lệ khác | Vẫn hoạt động sau khi bổ sung bảo vệ |

Mục tiêu là phân biệt rõ **cổng xác thực**, **cổng CSRF** và **cổng phân quyền**. Nếu N1 bị trả 401 vì session hết hạn, phải đánh dấu **AUTH_SETUP_FAILED**, không coi đó là bằng chứng chống CSRF đạt.

### 8.2. Giữ fixture và bất biến dữ liệu

Tất cả ca thử đều dùng tài khoản và email giả. Sau P1, kiểm tra DB/audit chỉ đúng một thay đổi hợp lệ. Với N1/N2, xác minh **không có tác dụng phụ**: không đổi email, không gửi email xác minh thật, không tạo job/queue sai dự kiến.

Đối với endpoint có tác động khó đảo ngược, dùng môi trường sandbox hoặc **test double có kiểm soát**. Không cần cố kích hoạt thanh toán, gửi SMS thật hay làm mất quyền tài khoản chỉ để xác minh CSRF.

### 8.3. Phải kiểm tra đúng response và đúng state

Không nên coi HTTP `403` một mình là PASS: có thể do CSRF, authorization, WAF, CSRF token sai, hoặc môi trường đã lỗi. Nên lưu:

```text
Run ID:
Build/commit:
Endpoint + method:
Test account/role/tenant:
Session canary result:
CSRF case (positive/missing/invalid):
HTTP status and response type:
State before and after:
Server evidence identifying rejection layer (if available):
Result: confirmed defense | missing control | setup failure | needs review
```

Một body hoặc log có thể chứa email, cookie, session ID hoặc CSRF token thật; báo cáo phải **che/loại giá trị bí mật**, dùng run ID và fixture label thay cho raw capture.

### 8.4. Kiểm thử chéo origin bằng hai trang lab

Để xác minh thuộc tính **browser tự gắn cookie theo SameSite**, dùng hai origin **đều được sở hữu và cho phép**, cùng browser profile thử nghiệm. Cho trang thứ hai thực hiện một **thao tác giả không gây thiệt hại** được thiết kế riêng trong lab, rồi đối chiếu:

1. Cookie có được gửi trong bối cảnh đó hay không?
2. Endpoint đã từ chối khi thiếu token/Origin không hợp lệ chưa?
3. Có thay đổi trạng thái ngoài expected test không?
4. Có redirect login, CORS failure, preflight hoặc browser restriction nào khiến request không được gửi?

Nếu request không tới backend vì cookie SameSite hoặc browser policy, đó là **bằng chứng về điều kiện browser đã kiểm tra**, không tự chứng minh server đã có CSRF token validation. Dùng thêm test N1/N2 trực tiếp bằng phiên hợp lệ để xác minh lớp server.

## 9. Kiểm tra CSRF bằng OWASP ZAP

ZAP quan sát request/response qua proxy và có chức năng hỗ trợ nhận diện/xử lý **anti-CSRF token** tùy phiên bản và add-on. Tuy nhiên, một báo cáo “không có CSRF alert” không tự chứng minh tất cả form và API thay đổi trạng thái đều được bảo vệ.

### 9.1. Quy trình phát hiện và xác minh bằng lưu lượng thật

1. **Xác định scope và quyền:** chỉ ứng dụng staging, endpoint, vai trò, dữ liệu giả và thao tác được phép. Loại payment thật, email thật, reset người dùng thật và hệ thống ngoài scope.
2. **Thiết lập browser qua proxy ZAP:** dùng một browser profile lab riêng, xác minh request đăng nhập và request nghiệp vụ xuất hiện trong **History** đúng host.
3. **Tạo positive control:** trong ứng dụng thật, đăng nhập và thực hiện một thao tác an toàn có thay đổi state test; quan sát request, phương thức và token anti-CSRF có được gửi không.
4. **Kiểm tra phiên:** canary ở server xác nhận đúng account/role/tenant và endpoint không bị đưa về login.
5. **Đối chiếu biện pháp:** xem cookie attributes, token trong form/header, Spring Security filter, chính sách Origin/Fetch Metadata và business authorization.
6. **Thử negative controls trong lab:** với **cùng phiên hợp lệ** và dữ liệu giả, gửi request tương đương mà **không có token** hoặc dùng token sai theo hợp đồng; xem response và state.
7. **Ghi kết quả có giới hạn:** nêu endpoint, method, vai trò, phiên, kiểm soát được xác minh, sự thay đổi trạng thái và phần chưa thử.
8. **Postflight:** cleanup fixture, thu hồi session, kiểm tra app vẫn khỏe và bảo vệ ZAP session/HAR khỏi lộ cookie/token.

Một request được ZAP ghi trong History **không chứng minh** chính nó đã được test CSRF. History chỉ chứng minh **request đi qua proxy**; phép thử an ninh cần có **đối chứng và kiểm tra state**.

### 9.2. Khi ZAP tự xử lý anti-CSRF token

Một số bộ công cụ có chức năng nhận diện token và **làm mới/đưa token hợp lệ** vào request để scanner có thể đi qua validation và tiếp cận logic phía sau. Điều này hữu ích khi quét các loại lỗi khác, nhưng tạo ra điểm cần lưu ý:

- Request được scanner tự thêm **token đúng** không phải một negative test “thiếu token”.
- Nếu công cụ không nhận diện được tên token/custom header, request có thể bị `403` trước controller; khi ấy phép quét injection phía sau **thiếu độ bao phủ**.
- Nếu mọi request test đều dùng token hết hạn, scanner có thể hiểu nhầm “ứng dụng chặn tất cả” với “CSRF protection đã kiểm chứng”.
- Token có thể rotate và gắn session; dùng token từ tài khoản A cho session B phải bị đánh giá đúng theo cơ chế của ứng dụng.

Phải phân biệt **cơ chế hỗ trợ giữ request hợp lệ cho các phép quét khác** với **kiểm thử cố ý thiếu/sai token để xác minh CSRF**. Đừng bật/tắt tùy chọn của tool mà không ghi lại ảnh hưởng tới test.

### 9.3. Không cho spider hoặc active scan tự gây tác động ngoài dự kiến

Khi lập danh mục state-changing routes, cần kiểm tra link GET có tác dụng phụ, form POST, upload, delete, webhook và nút quản trị. Spider/crawler có thể truy cập URL không an toàn do ứng dụng thiết kế sai; active scan cũng có thể tạo nhiều request khiến fixture bị đổi.

Trước khi quét:

- đưa các route có tác động nguy hiểm ngoài kế hoạch vào **exclusion** phù hợp;
- giới hạn method, rate, concurrency và số lượng request theo năng lực staging;
- dùng tài khoản test quyền tối thiểu và dữ liệu có thể reset;
- có **stop/abort policy** theo health, data integrity và host scope;
- không mở rộng scan sang IdP/SSO ngoài scope khi ứng dụng redirect.

Không nên suy “passive scanning không tác động” thành “mọi thao tác browser qua proxy đều vô hại”: hành động UI do người thử thực hiện vẫn có thể gửi request thay đổi trạng thái.

### 9.4. Ma trận evidence khi đọc báo cáo ZAP

| Tín hiệu ZAP | Giải thích đúng mức | Bước kiểm chứng |
| --- | --- | --- |
| Có POST kèm trường tên `_csrf` | Form có gửi một trường dạng token | Server thực sự kiểm tra tính hợp lệ và liên kết session không? |
| Có response 403 khi bỏ token | Có một lớp từ chối | Session vẫn hợp lệ? 403 do CSRF, quyền, CSRF filter hay WAF? |
| Không có token trong một request | Dấu hiệu đáng xem | Endpoint dùng cookie auth hay Bearer? Origin/Fetch Metadata/kiểm soát khác? |
| POST 200 khi có token | Luồng hợp lệ có thể hoạt động | State đúng? User/tenant/role nào? |
| POST 200 khi thiếu token | Nghi ngờ cần ưu tiên | Token có được gắn ở header/cookie khác? State có thực sự đổi không? |
| ZAP không có alert CSRF | Không có finding khớp trong phạm vi scanner đã thử | Có các negative controls và browser coverage chưa? |
| Scanner trả login 200 | Phiên có thể không hợp lệ | URL cuối, canary, response HTML và History |
| Không thấy state-changing route | Chưa có evidence runtime | Dùng API spec, UI journey hoặc test có fixture để khám phá |

## 10. Phân tích SAST: từ route thay đổi trạng thái đến lớp chống CSRF

**Semgrep** và **CodeQL** có thể giúp tìm một số dấu hiệu cấu hình hoặc đoạn code đáng rà soát. Nhưng CSRF có tính chất **liên kết browser + credential + request source + server policy**; chỉ nhìn một controller POST không thể kết luận ngay có lỗ hổng.

### 10.1. Source, hành động và kiểm soát cần lần theo

```text
Browser hoặc HTTP client gửi request
  ↓
Cookie/session/Bearer được browser hay client gắn theo cơ chế cụ thể
  ↓
Spring Security filter chain / proxy / CSRF token verification
  ↓
Authentication + authorization
  ↓
@PostMapping / @PutMapping / @DeleteMapping controller
  ↓
Service tạo tác dụng phụ / DB / email / queue
```

Khi phân tích, phải trả lời: **đường nào yêu cầu token**, **đường nào được ngoại lệ**, **nguồn credential có tự gắn từ browser hay không**, và **thao tác nào thực sự đổi state**. Không được bỏ qua filter chain chỉ vì controller không gọi hàm `verifyCsrf()` trực tiếp.

### 10.2. Semgrep: quy tắc minh họa để tìm việc tắt CSRF

Ví dụ **rule tham khảo cần được kiểm thử bằng phiên bản Semgrep của dự án**:

```yaml
rules:
  - id: review.java.spring-csrf-disabled
    languages: [java]
    severity: WARNING
    message: >
      Rà soát nơi CSRF protection bị tắt; đối chiếu auth
      mechanism, filter chain và state-changing endpoints.
    pattern-either:
      - pattern: $HTTP.csrf().disable()
      - pattern: $HTTP.csrf($CSRF -> $CSRF.disable())
```

Đây là **bộ lọc tìm điểm cần review**, không phải máy chứng minh CSRF. Tác giả rule cần kiểm tra parser, phiên bản và các cấu trúc cấu hình thực tế; có thể bổ sung pattern khi code dùng custom security DSL hoặc method wrappers.

Nếu ứng dụng là API stateless chỉ dùng Bearer do client gắn thủ công, một finding ở `csrf.disable()` có thể không đại diện cho một lỗ hổng CSRF. Ngược lại, nếu có **nhiều SecurityFilterChain** và một chain xử lý cookie-authenticated POST lại bỏ qua CSRF, một rule chỉ nhìn toàn file có thể báo thiếu hoặc quá rộng.

### 10.3. Ngoại lệ CSRF cần được xem theo phạm vi

Ví dụ:

```java
// Mẫu cần rà soát: ngoại lệ ảnh hưởng những endpoint nào?
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/integrations/webhook"));
```

Đừng lập tức kết luận route webhook có CSRF vì thiếu token. Nếu webhook là **server-to-server** với chữ ký xác minh đúng, không dùng cookie auth và nằm trong phạm vi bảo vệ khác, ngoại lệ có thể được thiết kế có chủ đích. Nhưng nếu matcher quá rộng, vô tình bao cả các endpoint người dùng đổi trạng thái dựa trên session, nguy cơ có thể xuất hiện. Cần so **matcher**, **filter chain**, **credential thực tế** và **quy trình xác thực riêng của webhook**.

### 10.4. CodeQL và giới hạn của mô hình tĩnh

CodeQL có thể hỗ trợ phân tích cấu hình framework, lời gọi và luồng dữ liệu theo những query/library thực sự có trong môi trường. Tuy nhiên, không mặc định query pack đang dùng đã **chứng minh trạng thái CSRF của mọi route Spring**, hoặc đã mô hình đủ tất cả reverse proxy, browser policy, session và SSO.

Khi nhận một kết quả CodeQL:

1. Đọc **rule/query ID**, mức độ, path/call chain và mô tả giả thuyết.
2. Xem Spring Security filter chain, controller và route đã thực sự được trích xuất/phân tích chưa.
3. Kiểm tra authentication cookie hay Authorization header do client gửi.
4. Xác minh biện pháp server: token, Origin, Fetch Metadata hoặc ngoại lệ được thiết kế theo ngữ cảnh.
5. Đối chiếu hành vi trên staging có dữ liệu giả, không tự đóng finding vì một request guest bị 401.

Khi bộ quét không trích xuất được cấu hình security hoặc bỏ sót frontend, cần ghi **coverage gap**, không diễn giải “0 alerts” là bằng chứng không có CSRF.

### 10.5. Những biểu hiện dễ dẫn tới false negative từ SAST

| Code hoặc kiến trúc | Vì sao scanner có thể bỏ sót? | Cần bổ sung gì? |
| --- | --- | --- |
| Nhiều SecurityFilterChain và matcher động | Không xác định đúng chain cho route | Review matcher và integration test |
| Route GET thay đổi trạng thái ở service | Rule chỉ tìm `@PostMapping` | Phân tích side effects/service call |
| CSRF token kiểm tra ở gateway | SAST ứng dụng không nhìn được cấu hình gateway | Evidence từ gateway/test runtime |
| Ứng dụng dùng custom security filter | Tool không mô hình filter riêng | Code review và test session |
| Cookie auth phía frontend, backend controller stateless-looking | Không thấy browser tự gắn cookie | Kiểm tra response Set-Cookie và request runtime |
| Method override hoặc RPC action | URL/method ít phản ánh state change | Đọc contract và logic nghiệp vụ |

## 11. Token, cookie và API: những trường hợp phải phân loại kỹ

### 11.1. Cookie session trong SPA và backend REST

API JSON **vẫn có thể cần CSRF** nếu browser tự gắn cookie xác thực. CORS và JSON media type có thể tạo một số rào chắn bổ sung nhưng không nên được dùng làm cơ sở duy nhất để bỏ bảo vệ.

Nếu ứng dụng sử dụng cookie phiên cho cả HTML form và `fetch()`, hãy rà **cùng filter chain**, bảo đảm token đến được frontend theo luồng hợp lệ, gửi trong request thay đổi trạng thái, và test cả browser lẫn backend.

### 11.2. Bearer token do JavaScript chủ động thêm

Một kiến trúc dùng `Authorization: Bearer ...` mà JavaScript phải tự lấy và gắn token, không có cookie/session hoặc thông tin xác thực tự gửi nào được server chấp nhận, có **mô hình CSRF truyền thống khác**. Một trang khác không mặc nhiên được browser gắn header Authorization giống một cookie phiên. Tuy vậy, cần rà:

- liệu ứng dụng **còn chấp nhận cookie** ở một số endpoint không;
- CORS có cho phép origin ngoài dự kiến gửi header tùy chỉnh kèm credential không;
- token được lưu ở đâu và những nguy cơ **XSS/token theft** nào liên quan;
- phiên refresh token hoặc SSO có dựa vào cookie tự gửi không;
- route đăng xuất, đổi email, liên kết tài khoản có luồng đặc biệt không.

Không nên thay cookie-session bằng lưu token trong localStorage **chỉ để bỏ CSRF** rồi bỏ qua nguy cơ XSS. Đây là lựa chọn kiến trúc cần threat model và đánh giá đa rủi ro.

### 11.3. Basic authentication, client certificate và loại xác thực khác

Các cơ chế xác thực mà browser có thể gửi lại tự động trong một số bối cảnh cần được đánh giá khả năng CSRF theo hành vi thực tế. Không giả định “không có cookie thì không thể có CSRF” khi còn một cơ chế tự động gắn credential khác. Phải kiểm tra **browser, server, redirect, nguồn request và chính sách tương ứng**.

### 11.4. Webhook và máy khách server-to-server

Webhook không tự nhiên dùng CSRF token: hệ thống gửi webhook không hoạt động như browser có session người dùng. Thay vào đó, cần bảo vệ bằng chữ ký/HMAC hoặc cơ chế xác thực thích hợp, anti-replay, giới hạn mạng và validation. Một ngoại lệ CSRF quá rộng vẫn có thể gây hại, nhưng **thiếu CSRF token ở webhook không đủ để kết luận có CSRF**.

### 11.5. CSRF token không nên được đưa vào URL

Đưa CSRF token vào query string có thể làm nó xuất hiện trong browser history, access log, referrer hoặc công cụ quan sát. Với HTML form, dùng trường hidden theo framework; với API, dùng header hoặc cách mà backend đã thiết kế. Token phải đủ khó đoán và gắn với session đúng, đồng thời hạn chế lộ trong log/tracing.

## 12. Viết kiểm thử Spring MockMvc để xác minh biện pháp

Một bộ test có giá trị phải xác minh **một thao tác được phép thành công** và **cùng thao tác bị chặn khi CSRF token không hợp lệ** với authentication vẫn được giữ nguyên.

### 12.1. Mẫu controller lab

```java
@Controller
class ProfileController {

    private final ProfileService profileService;

    ProfileController(ProfileService profileService) {
        this.profileService = profileService;
    }

    @PostMapping("/account/profile/email")
    String changeEmail(@RequestParam String email, Principal principal) {
        profileService.updateEmail(principal.getName(), email);
        return "redirect:/account/profile";
    }
}
```

Ví dụ chỉ mô tả đường xử lý; `ProfileService` phải kiểm tra chính sách và dữ liệu nghiệp vụ thật. Để test CSRF, cần Spring Security filter chain được dùng trong test context.

### 12.2. Test dương với token đúng

```java
@SpringBootTest
@AutoConfigureMockMvc
class ProfileCsrfTest {

    @Autowired
    MockMvc mvc;

    @Test
    void validCsrfAllowsAuthorizedUpdate() throws Exception {
        mvc.perform(post("/account/profile/email")
                .with(user("alice"))
                .with(csrf())
                .param("email", "alice2@example.test"))
           .andExpect(status().is3xxRedirection());
    }
}
```

Các import JUnit, MockMvc và Spring Security Test được lược bớt để tập trung vào ý tưởng; cần dependency `spring-security-test`, ứng dụng test chạy được và fixture `alice`/service phù hợp. `with(csrf())` cung cấp token phục vụ kiểm thử trong MockMvc, **không đại diện cho một browser cross-site thực**.

### 12.3. Test âm với token thiếu hoặc sai

```java
@Test
void missingCsrfRejectsUpdate() throws Exception {
    mvc.perform(post("/account/profile/email")
            .with(user("alice"))
            .param("email", "alice3@example.test"))
       .andExpect(status().isForbidden());
}

@Test
void invalidCsrfRejectsUpdate() throws Exception {
    mvc.perform(post("/account/profile/email")
            .with(user("alice"))
            .with(csrf().useInvalidToken())
            .param("email", "alice3@example.test"))
       .andExpect(status().isForbidden());
}
```

Đây là các phương thức/hàm hỗ trợ từ môi trường kiểm thử Spring Security tương ứng. Khi áp dụng phải kiểm tra **đúng security chain, không tắt filter trong MockMvc**, và đảm bảo không có 403 do nguyên nhân khác. Bài test tốt hơn còn xác minh **service không bị gọi** hoặc **DB/test fixture không đổi** ở hai ca âm.

### 12.4. Một 403 không tự chứng minh CSRF

Trong test, nếu `with(user("alice"))` bị cấu hình sai, route cần một role khác hoặc ứng dụng đang ở trạng thái không cho phép thao tác, response 403 có thể không phải từ CSRF filter. Cần:

1. positive control có token đúng **thành công với cùng account và fixture**;
2. negative control chỉ thay token nhưng **không thay identity hoặc dữ liệu**;
3. kiểm tra state không đổi khi token sai/thiếu;
4. kiểm tra security filter chain đang có hiệu lực;
5. khi cần, đối chiếu log/test double cho vị trí từ chối.

Không cho rằng một MockMvc test tự kiểm tra `SameSite`: cookie policy là **hành vi của browser**, cần browser test riêng trong lab.

## 13. Lập bản đồ CSRF theo vai trò, origin và trạng thái

### 13.1. Ma trận bao phủ mẫu

| Endpoint / thao tác | Credential | Kiểm tra phiên | Positive control | CSRF negative | Kiểm tra browser cross-site |
| --- | --- | --- | --- | --- | --- |
| `POST /account/profile/email` | Session cookie | Alice đúng role | Có, dữ liệu giả | Thiếu/sai token bị chặn | Có, lab hai origin |
| `POST /orders/{id}/cancel` | Session cookie | Owner của ORDER-A | Chỉ state CREATED | Token thiếu bị chặn | Có, tránh route thật |
| `POST /admin/users` | Cookie admin test | Role admin riêng | Tạo user giả | Sai/thiếu token bị chặn | Chỉ khi được phép |
| `POST /api/cart/items` | Cookie SPA | Customer | Thêm item giả | Header token sai | Có, xem credentials/CORS |
| `POST /integrations/webhook` | Signature server-to-server | Không dùng cookie user | Webhook sandbox hợp lệ | CSRF token không phải oracle chính | Kiểm tra signature/anti-replay riêng |
| `GET /account/logout` | Cookie | Cần đánh giá thiết kế | Không nên gây side effect theo GET | Cần sửa thiết kế nếu logout qua GET | Cần kiểm tra navigation |

Không gọi tất cả các dòng “CSRF tested” chỉ vì quét được URL. Cần phân biệt **route observed**, **phiên xác minh**, **token negative kiểm thử**, **state integrity xác nhận** và **browser SameSite behavior đã quan sát**.

### 13.2. Các trạng thái làm kiểm thử bị vô hiệu

Một request thử CSRF có thể bị chặn trước CSRF vì:

- token/session hết hạn làm server trả 401 hoặc 302→200 login;
- tài nguyên không tồn tại/không thuộc user test;
- trạng thái nghiệp vụ không còn cho phép thay đổi;
- thiếu CSRF token nhưng **cùng lúc** thiếu field validation, nên không phân biệt được nguyên nhân;
- WAF/rate limit trả block page;
- test không đi qua proxy ZAP, bị mock hoặc cache;
- browser chặn cookie do SameSite, khiến server nhận request như guest.

Khi đó phải sửa fixture/test setup và **phân loại NOT_TESTED/INCOMPLETE**, không lập tức ghi “đã chống CSRF”.

### 13.3. Coverage nhiều chiều

Một con số ví dụ “8/10 endpoint đổi state có test thiếu token” chỉ có nghĩa nếu 10 endpoint là **tập được định nghĩa** theo scope, method và role; trong 8 endpoint đã test phải có **positive control thành công**, cùng phiên hợp lệ, negative control và kiểm tra không có side effect.

```text
Scope: 10 thao tác thay đổi trạng thái có cookie authentication
Validated baseline: 9/10
Valid missing/invalid-CSRF negative tests: 8/10
Cross-origin browser behavior observed: 5/10
Untested: 1 thiếu fixture, 1 thiếu authenticated session
Confirmed weaknesses: báo riêng theo evidence
Overall: PARTIAL COVERAGE, không phải "ứng dụng an toàn 80%"
```

Đừng biến tỷ lệ coverage thành “mức độ an toàn”. Những endpoint thiếu test có thể quan trọng hơn số lượng lớn route ít rủi ro đã thử.

## 14. Đọc finding và xử lý cảnh báo sai, cảnh báo bị bỏ sót

### 14.1. Finding: “Form thiếu CSRF token”

Một rule SAST hoặc DAST quan sát form POST không thấy hidden token. Đừng chốt ngay:

- Form có thể gửi token bằng **header** do frontend gắn.
- Một số integration tự thêm token ở runtime hoặc DOM.
- Endpoint có thể không dựa vào credential tự gắn.
- Gateway/other filter có thể thực hiện kiểm soát nguồn.
- Token có mặt nhưng scanner không nhận diện tên tùy chỉnh.

Để kết luận, phải kiểm tra request thật, cơ chế credential, filter chain và các **negative controls**. Nếu request cookie-authenticated thiếu token vẫn thực hiện side effect từ nguồn ngoài được phép thử, lúc ấy có bằng chứng đáng tin hơn về điểm yếu.

### 14.2. Finding: “CSRF protection bị disable”

SAST có thể báo `http.csrf(csrf -> csrf.disable())`. Cần trả lời:

| Câu hỏi | Nếu chưa trả lời, kết luận nào đúng? |
| --- | --- |
| Chain này khớp endpoint nào? | Chưa xác định scope của cấu hình |
| Endpoint có state change? | Chưa xác định tác dụng phụ |
| Browser có tự gắn credential được server chấp nhận? | Chưa xác định mô hình CSRF |
| Có kiểm tra Origin/Fetch Metadata/token ở tầng khác? | Chưa xác minh barrier |
| Có thể gửi request với context hợp lệ trong staging không? | Runtime chưa kiểm chứng |

Một API stateless thực sự có thể khiến rule là **false positive đối với giả thuyết CSRF cụ thể**, nhưng phải có bằng chứng kiến trúc và request. Ngược lại, báo false positive chỉ vì một POST guest nhận 401 là **không có cơ sở**.

### 14.3. False negative: CSRF không xuất hiện trong report

Nguyên nhân thường gặp:

- scanner chỉ khám phá `GET` và không có form/POST thay đổi state;
- ZAP chỉ thấy trang login vì thiếu user/session;
- công cụ tự gắn token hợp lệ nên chưa thử request thiếu token;
- state-changing action nằm sau SPA event hoặc bước workflow;
- tool không mô hình cookie/SameSite hoặc custom Origin policy;
- route GET gây side effect bị bỏ qua vì tool giả định mọi GET đều read-only;
- form tạo động hoặc có dữ liệu/role không nằm trong fixture.

**Không có alert ≠ không có CSRF**. Cần ghi **coverage gap** và bổ sung kiểm thử theo đúng đường đã được phép.

### 14.4. Bằng chứng nào đủ để tăng confidence?

Một kết luận về khả năng bị CSRF có thể có độ tin cậy cao hơn khi:

1. **Positive control** của endpoint cookie-authenticated thực sự thay đổi state test.
2. Với **cùng phiên và điều kiện nghiệp vụ**, request thiếu/sai token được xử lý thế nào đã xác minh.
3. Header Origin/Fetch Metadata và gateway rules đã được đối chiếu trong ngữ cảnh.
4. Browser trong lab, với chính sách SameSite quan sát được, đã gửi request theo mô hình cross-site tương ứng.
5. State trước/sau cho thấy có hay không có side effect; request ID/trace giúp giải thích.
6. Đã loại trừ trường hợp chính sách khác từ chối trước endpoint hoặc đang dùng mock/fixture sai.

Confidence về **biện pháp token có được kiểm tra** khác confidence về **đường khai thác cross-site trong browser**. Một bài test MockMvc thiếu token bị 403 cho thấy lớp server hoạt động trong cấu hình ấy; nó chưa tự chứng minh mọi trình duyệt/route hoặc mọi trường hợp SameSite.

### 14.5. Báo cáo finding nên ghi gì?

```text
Finding ID / CWE (nếu dùng):
Route, method, source/action và tác dụng phụ:
Commit / artifact / environment:
Client authentication (cookie/auto credentials/Bearer):
Role, tenant, fixture và workflow state:
Cookie SameSite/Secure/Domain/Path observed:
Server CSRF/token/Origin/Fetch Metadata policy:
Positive control result:
Missing-token and invalid-token controls:
Cross-origin browser observation (nếu có):
Response status/content type và state before/after:
Semgrep/CodeQL rule IDs, ZAP history reference:
Confirmed observations:
Assumptions / untested contexts:
Confidence (lý do riêng) / severity / priority:
Fix owner / regression test / retest:
Secrets: redacted or not collected
```

Không cần đưa raw CSRF token, session cookie hoặc mật khẩu vào ticket. Với ZAP History/HAR, chỉ chia sẻ artifact đã xử lý theo ACL và thời hạn lưu dữ liệu phù hợp.

## 15. Tích hợp chống CSRF vào CI/CD và DAST có kiểm soát

### 15.1. Những lớp kiểm tra bổ trợ nhau

```mermaid
flowchart TD
    A[Pull request / commit] --> B[SAST: Semgrep / CodeQL]
    A --> C[Spring Security unit / MockMvc tests]
    B --> D[Review filter chain, exclusions, state-changing routes]
    C --> E{Positive & negative controls đạt?}
    E -->|Không| F[Fail test / sửa security config]
    E -->|Có| G[Deploy staging có dữ liệu giả]
    G --> H[Browser login & auth canary]
    H --> I[Observe cookie, SameSite, origin]
    I --> J[ZAP passive + targeted authorized validation]
    J --> K[State integrity / health / coverage checks]
    K --> L[Triage, report, retest]
    D --> L
```

SAST làm nổi bật nơi cấu hình CSRF bị tắt hoặc route có side effect. Unit/MockMvc xác minh token check ở tầng server. Browser + ZAP giúp quan sát cookie, trạng thái phiên, request và origin thực. Cần giữ ba loại evidence **tách biệt** khi báo cáo.

### 15.2. Mẫu workflow định hướng

Các script là tên công việc **giả định**, không phải những tệp được tạo sẵn:

```yaml
# Pseudocode; cần điều chỉnh cho hệ thống CI và ZAP đang dùng.
steps:
  - name: Build and run Java security checks
    run: ./ci/run-security-tests.sh
  - name: Run SAST rules and CodeQL analysis
    run: ./ci/run-sast.sh
  - name: Deploy isolated staging
    run: ./ci/deploy-security-lab.sh
  - name: Seed test users and safe state-changing fixtures
    run: ./ci/seed-csrf-fixtures.sh
  - name: Verify guest and authenticated canaries
    run: ./ci/check-auth-context.sh
  - name: Run browser cookie and origin assertions
    run: ./ci/test-browser-csrf-context.sh
  - name: Run scoped ZAP discovery and approved CSRF checks
    run: ./ci/run-scoped-zap.sh
  - name: Assert protected state unchanged after negative cases
    run: ./ci/check-csrf-state-integrity.sh
  - name: Publish redacted coverage and findings
    run: ./ci/publish-security-report.sh
  - name: Cleanup sessions/fixtures even on failure
    run: ./ci/cleanup-security-lab.sh
```

CI thực tế cần cơ chế **always-run teardown/finalizer** để cleanup khi các bước trước thất bại. Không để một PR chưa tin cậy thay đổi target DAST thành host ngoài scope hoặc lấy production secret; chỉ dùng account lab hạn chế và session ngắn hạn.

### 15.3. Quality gate: kiểm tra hợp lệ trước khi diễn giải 0 alerts

| Tình huống | Kết luận CI/report nên ghi |
| --- | --- |
| MockMvc positive control thất bại | **TEST_SETUP/BUSINESS_FAILURE**, chưa thể kết luận CSRF |
| Positive đúng, missing-token POST vẫn đổi state ngoài dự kiến | **SECURITY_FINDING**, điều tra/khắc phục theo policy |
| Guest bị 401 nhưng chưa có authenticated negative test | **COVERAGE_INCOMPLETE** |
| ZAP bị redirect về login trong lúc kiểm thử | **AUTH_FAILURE/PARTIAL_COVERAGE** |
| Cookie SameSite không như kỳ vọng | **CONFIGURATION_REVIEW**, xem browser và deployment |
| Test thiếu token trả 403, DB không đổi, đúng filter chain | **SERVER-CSRF-CHECK PASSED** trong scope được thử |
| Tool 0 alerts nhưng không thấy POST route | **NOT_TESTED**, cần thêm journey/fixture |
| Có finding SAST ở CSRF disable và test chưa giải thích ngoại lệ | **NEEDS_REVIEW**, không tự suppress |
| Kết quả hợp lệ với các route đã xét, không có alert | **NO MATCHING FINDINGS IN TESTED SCOPE**, không phải ứng dụng an toàn tuyệt đối |

### 15.4. Đưa finding thành test hồi quy

Khi một route thật sự thiếu CSRF protection và được sửa, bài kiểm thử nên giữ:

- request hợp lệ có token đúng vẫn hoạt động;
- request cùng session thiếu/sai token bị chặn;
- state không đổi ở các ca bị chặn;
- authorization không bị bỏ qua;
- cấu hình cookie/SameSite/Origin được kiểm chứng trong staging;
- ZAP đi tới đúng endpoint bằng user được cấp quyền;
- không gây ảnh hưởng ngoài scope hoặc để lại dữ liệu giả.

**Chỉ bổ sung `csrf()` vào mọi test cho xanh không đủ**, vì có thể che mất thực tế endpoint đang thiếu kiểm tra: test âm phải chủ động xác minh hành vi khi **không cung cấp token**.

## 16. Bài tập thực hành và đáp án

### Bài 1. Cookie HttpOnly có ngăn CSRF không?

Một API dùng cookie phiên có `HttpOnly; Secure; SameSite=None`. Endpoint `POST /account/profile/email` nhận form-urlencoded, dựa vào session và cập nhật email, không có token hoặc kiểm tra origin được xác nhận.

**Câu hỏi:** có thể bỏ qua nghi vấn CSRF vì cookie HttpOnly?

**Đáp án:** không. HttpOnly ngăn JavaScript đọc cookie trực tiếp nhưng **không tự ngăn browser gửi cookie** trong những điều kiện chính sách cho phép. Cần xác minh source có thể khiến browser gửi request, filter chain/Origin/Fetch Metadata có hoạt động không và state có thay đổi trong lab hay không.

### Bài 2. Guest POST trả 403

Scanner gửi POST không cookie và không token; server trả 403. Người rà soát ghi “CSRF secured”.

**Đáp án:** chưa đủ. 403 có thể do thiếu authentication, authorization, WAF hoặc CSRF. Cần positive control với **session đúng** và token hợp lệ; sau đó negative control **cùng session** nhưng thiếu/sai token, kiểm tra state.

### Bài 3. Form có hidden _csrf nhưng vẫn có rủi ro?

HTML có:

```html
<form method="post" action="/account/profile/email">
  <input type="hidden" name="_csrf" value="TOKEN_FROM_TEST_SERVER">
  <input type="email" name="email">
  <button type="submit">Save</button>
</form>
```

**Đáp án:** có trường hidden chưa đủ. Phải xác minh token **khó đoán, gắn với session và được server kiểm tra** trước khi làm side effect. Nếu server không đối chiếu hoặc token cố định dùng chung mọi user, control có thể vô hiệu. Hạn chế lưu token thật trong báo cáo.

### Bài 4. REST JSON và Authorization header

Một API chỉ chấp nhận `Authorization: Bearer` được script cùng origin gắn thủ công, không chấp nhận cookie, Basic auth hoặc credential tự động nào. SAST thấy `csrf.disable()`.

**Đáp án:** đây **chưa đủ** để kết luận có CSRF. Cần kiểm tra kiến trúc thật, các filter chains/endpoint ngoại lệ, nguồn token, CORS và luồng refresh. Nếu giả định “không có credential tự gắn” đúng trên toàn bộ route cần xét, có thể đánh giá cảnh báo CSRF cụ thể là không áp dụng/false positive có bằng chứng. Vẫn phải đánh giá XSS/token storage và authorization riêng.

### Bài 5. GET hủy đơn

Ứng dụng có `GET /orders/ORDER-A/cancel`, dùng session cookie và có side effect hủy đơn. Nhà phát triển cho rằng `SameSite=Lax` là đủ.

**Đáp án:** cần **sửa thiết kế hành động**, không yêu cầu GET thay đổi trạng thái; dùng phương thức phù hợp, authorization, kiểm tra state và CSRF protection cho ngữ cảnh cookie-authenticated. Lax vẫn cho gửi cookie ở một số top-level cross-site navigation dùng phương thức safe; không được dựa vào nó để bảo vệ GET gây side effect.

### Bài 6. Negative test thất bại vì token rotation

Test đầu tiên có token đúng và thành công; sau đó token cũ được gửi lại và nhận 403. Người rà soát kết luận đã chặn CSRF.

**Đáp án:** cần biết **token rotation/lifetime** của ứng dụng. Một token cũ bị từ chối có thể đúng, nhưng để chứng minh thiếu-token protection phải có phép thử **cùng phiên hợp lệ**, baseline hiện tại với token hợp lệ và negative control thực sự không có token hoặc sai token, không phải chỉ dùng token hết hạn. Test phải ghi server identity/fixture để phân biệt mất phiên.

### Bài 7. ZAP không tìm thấy lỗ hổng

ZAP có 0 CSRF alerts; History chỉ chứa `GET /login`, `GET /assets/app.js` và một request API bị 401.

**Đáp án:** **authenticated coverage chưa đạt**. Cần hoàn tất login test, cấu hình Context/user, tạo hành trình thay đổi state test, đối chứng cùng phiên và kiểm tra ZAP History. Không dùng 0 alerts để bác bỏ Semgrep/CodeQL phát hiện CSRF disable trong code.

### Bài 8. Thiết kế hồ sơ finding

Hãy điền biểu mẫu sau cho một endpoint lab bạn được phép kiểm tra:

```text
Endpoint / method / state-changing effect:
Credential automatically attached by browser?:
Cookie attributes and browser context:
Authentication canary, user/role/tenant:
Positive control with valid CSRF:
Missing-token negative control:
Invalid-token negative control:
Same-site vs cross-site observation (if tested):
State before/after each case:
Server-side filter/Origin/Fetch Metadata evidence:
SAST/DAST rule IDs and exact scan scope:
Conclusion, confidence, severity, assumptions:
Owner, fix, retest, sanitized artifact links:
```

Mục tiêu không phải “chứng minh lỗ hổng cho bằng được”, mà là **đưa ra kết luận có bằng chứng và giới hạn**, kể cả khi chưa đủ điều kiện thử.

## 17. Checklist kiểm tra CSRF trên thao tác thay đổi trạng thái

### Nhận diện nguy cơ

- [ ] Đã liệt kê các endpoint **thực sự có side effect**, kể cả GET/logout và job queue?
- [ ] Biết request dùng session cookie, Basic auth, client certificate, Bearer chủ động hay cơ chế khác?
- [ ] Đã kiểm tra browser có **tự đính kèm credential** trong ngữ cảnh đang đánh giá không?
- [ ] Đã phân biệt **site, origin, subdomain**, bối cảnh top-level navigation và form/Fetch?
- [ ] Có kiểm tra `SameSite/HttpOnly/Secure/Domain/Path` thực tế thay vì suy từ source?

### Biện pháp server và framework

- [ ] CSRF token có khó đoán, liên kết đúng session/ngữ cảnh và được verify **trước side effect**?
- [ ] Spring Security CSRF protection thực sự bật trên **filter chain khớp route**?
- [ ] Đã xem `csrf.disable()` và `ignoringRequestMatchers(...)` theo đúng phạm vi?
- [ ] Có kiểm tra Origin/Referer/Fetch Metadata và xử lý header thiếu phù hợp với client được hỗ trợ?
- [ ] Những ngoại lệ webhook/server-to-server có authentication/chữ ký riêng, scope hẹp và được review?
- [ ] Đã tách **authentication**, **authorization**, **CSRF**, **validation** và **XSS** thành những kiểm soát khác nhau?
- [ ] Các thao tác đổi trạng thái không dùng GET tùy tiện?

### Kiểm thử và bằng chứng

- [ ] Có **positive control** đúng session/role/fixture và state change hợp lệ?
- [ ] Có negative controls thiếu token và token sai với **cùng session đang hợp lệ**?
- [ ] Các negative controls có **state integrity assertion**, không chỉ nhìn status?
- [ ] Có kiểm tra riêng guest và sai quyền để không nhầm 401/403 với CSRF?
- [ ] Nếu cần, đã kiểm tra trên browser lab **hai origin được cấp quyền** và quan sát cookie/SameSite?
- [ ] ZAP History cho thấy request đến đúng endpoint, không chỉ trang login hoặc tài nguyên tĩnh?
- [ ] Đã ghi rõ chức năng ZAP tự thêm/làm mới token có ảnh hưởng tới negative test không?
- [ ] Với false positive, có bằng chứng bác bỏ **giả thuyết cụ thể** và không suppress quá rộng?
- [ ] Với “0 alerts”, đã nêu **route/method/role/state** chưa được kiểm thử?

### CI/CD và an toàn

- [ ] CI có chạy MockMvc/integration tests cho bảo vệ server, kể cả test âm?
- [ ] Có xác minh browser cookie/Origin/Fetch Metadata ở staging khi liên quan?
- [ ] Quét chủ động chỉ chạy trên host được phép, có rate limit/stop condition và fixture giả?
- [ ] Test account, session, cookie và CSRF token không bị xuất lên log/SARIF/HAR công khai?
- [ ] Cleanup/teardown thực hiện kể cả khi job thất bại?
- [ ] Report phân biệt **CONFIRMED**, **NEEDS_REVIEW**, **FALSE_POSITIVE**, **NOT_TESTED** và **COVERAGE_INCOMPLETE**?
- [ ] Kết luận có commit, framework config, context, confidence, severity, owner và bằng chứng retest?

## 18. Kết luận

**CSRF trên thao tác thay đổi trạng thái** xuất hiện khi một nguồn web ngoài ý muốn có thể khiến browser thực hiện request mang quyền của người dùng đã xác thực, trong khi server **không kiểm chứng đủ nguồn gốc hành động**. Để đánh giá đúng, cần hiểu **loại credential được browser tự gửi, chính sách cookie SameSite, phương thức HTTP, filter chain và tác dụng phụ nghiệp vụ**, chứ không chỉ tìm token trong HTML hoặc đếm HTTP 403.

Với ứng dụng session-cookie, cách tiếp cận bền vững là **kiểm tra quyền và nghiệp vụ ở server, dùng CSRF token được xác minh đúng, bổ sung Origin/Fetch Metadata và cookie policy**, đồng thời tránh GET gây thay đổi trạng thái. Semgrep/CodeQL hỗ trợ tìm những cấu hình hoặc đường code đáng ngờ; ZAP và browser test cung cấp bằng chứng request thực; MockMvc/integration tests chứng minh **positive request hoạt động còn request thiếu/sai token không làm đổi state**. Khi các lớp ấy được kiểm tra bằng fixture an toàn, ghi rõ mức bao phủ và đưa vào CI/CD, nhóm DevSecOps có thể giảm cảnh báo sai mà vẫn tránh bỏ sót CSRF ở các thao tác quan trọng.
