# Chuyển hướng mở và thao túng đích điều hướng

## 1. Vấn đề và mục tiêu học tập

Trong ứng dụng web, chuyển hướng (redirect) giúp đưa người dùng từ một URL sang trang khác: sau đăng nhập về trang đang xem, sau gửi biểu mẫu đến màn hình kết quả, hoặc từ một địa chỉ cũ sang địa chỉ mới. Chuyển hướng **không tự động là lỗ hổng**. Rủi ro xuất hiện khi người gọi điều khiển được đích đến vượt ngoài giới hạn mà ứng dụng hoặc người dùng có thể tin cậy, ví dụ một URL trông như thuộc website hợp pháp lại đưa trình duyệt tới một trang bên ngoài không được cho phép.

Đó là vấn đề **open redirect** (chuyển hướng mở), thường gắn với lỗi kiểm soát đầu vào và ranh giới tin cậy. Chủ đề này thuộc chương **Kiểm thử đầu vào** của module **DEVSECOPS_SAST_DAST**: **DAST** như OWASP ZAP quan sát request, response, header **Location** và điều hướng trình duyệt; **SAST** như Semgrep hoặc CodeQL giúp tìm đường đi của dữ liệu từ tham số request đến các API chuyển hướng trong mã. Cần đọc, xác minh, giảm cảnh báo sai và đưa ca kiểm tra hồi quy vào CI/CD.

Kết thúc bài, người học có thể:

1. Phân biệt **server-side redirect**, **client-side navigation**, **internal forward**, **link ra ngoài** và **OAuth/OIDC redirect URI**.
2. Xác định **source** có thể điều khiển đích như **next**, **returnUrl**, **redirect**, **continue**, **callback**, **Host** và dữ liệu của proxy.
3. Hiểu cơ chế phân giải URL, đường dẫn tương đối, origin, scheme, host, port, encoding và chuẩn hóa.
4. Thiết kế phép kiểm chứng có đối chứng để xác nhận đích thực tế, không coi mọi response 3xx là open redirect.
5. Chọn giải pháp an toàn: **đích cố định, mã định danh route do server ánh xạ, chính sách allowlist chính xác**, và kiểm soát URL do client cung cấp.
6. Viết test lab với ZAP hoặc HTTP client; biết phân loại true positive/false positive/needs verification.
7. Tích hợp kiểm tra SAST/DAST và phép thử hồi quy vào CI/CD có giới hạn phạm vi.

**Giới hạn an toàn:** các host dạng **example.test**, tài khoản và URL trong bài chỉ là **minh họa**. Chỉ kiểm thử ứng dụng và đích nhận chuyển hướng **do nhóm sở hữu hoặc đã được cấp phép**. Không đặt trang giả mạo, thu thập mật khẩu/token của người khác, tự động gửi request qua website ngoài phạm vi, hoặc điều khiển người dùng thật truy cập URL thử.

## 2. Redirect thực chất là gì?

### 2.1. Chuyển hướng HTTP ở phía server

Ví dụ response hợp lệ:

~~~http
HTTP/1.1 303 See Other
Location: /account/overview
Cache-Control: no-store
Content-Length: 0
~~~

Trình duyệt nhận chỉ dẫn chuyển tới **/account/overview** thuộc cùng origin của request, sau đó có thể gửi một request mới. Header **Location** chứa *tham chiếu đến đích*; cần phân biệt giá trị tương đối với URL tuyệt đối.

Ví dụ response cần xem xét:

~~~http
HTTP/1.1 302 Found
Location: https://receiver.lab.example.test/landing
~~~

Nếu **receiver.lab.example.test** là đích bên ngoài được chính sách sản phẩm cho phép, đó có thể là redirect hợp lệ. Nếu người gọi tự chọn bất kỳ đích nào chỉ bằng tham số không được kiểm soát, đó có thể là **open redirect**. Kết luận phải dựa vào **hợp đồng của route và ranh giới tin cậy**, không chỉ nhìn tên miền có khác hay không.

### 2.2. Điều hướng phía client

Ứng dụng cũng có thể điều hướng bằng JavaScript:

~~~javascript
// Ví dụ cần xem xét: next đến từ query string.
const params = new URLSearchParams(window.location.search);
const next = params.get("next");
if (next) {
  window.location.assign(next);
}
~~~

Ở đây server có thể trả **HTTP 200** và **không có header Location**. Việc chuyển trang xảy ra trong browser sau khi script chạy; một công cụ chỉ xem status và Location có thể **bỏ sót**. DAST dùng browser có kiểm soát và SAST cho JavaScript/TypeScript sẽ hữu ích hơn.

### 2.3. Liên kết, forward và redirect không phải cùng một thứ

| Cơ chế | Dấu hiệu | Điều gì thay đổi? | Kiểm thử |
| --- | --- | --- | --- |
| **HTTP redirect** | 3xx + Location (hoặc cơ chế redirect được framework xử lý) | Browser/client tạo request mới đến đích | Xem Location và destination được giải quyết |
| **JavaScript navigation** | location.assign, location.replace, location.href; router navigation | Browser đổi trang sau khi chạy script | Quan sát DOM/browser và nơi giá trị được dùng |
| **HTML meta refresh** | Meta refresh chứa URL | Trình duyệt có thể điều hướng theo nội dung HTML | Xem HTML và hành vi trình duyệt thực tế |
| **HTML link** | Thẻ a có href | Người dùng phải kích hoạt hoặc script điều khiển | Xem cách tạo href và ý nghĩa trust |
| **Internal forward** | Framework chuyển xử lý nội bộ server | Thường không yêu cầu browser tới host mới | Kiểm tra authorization và route nội bộ; không gọi open redirect một cách máy móc |
| **HTTP proxy/rewriting** | Gateway chuyển request tới backend | Đích mạng nội bộ thay đổi dù browser không chuyển trang | Phân tích routing/gateway; có rủi ro khác redirect trình duyệt |

Một **internal forward** nguy hiểm có thể tạo lỗi phân quyền hoặc truy cập route không được phép, nhưng cần mô tả chính xác hành vi thay vì dùng nhãn “open redirect” cho mọi kiểu chuyển tiếp.

## 3. Ranh giới tin cậy trong một luồng điều hướng

~~~mermaid
flowchart LR
    A["Người gọi / URL bên ngoài"] -->|next / returnUrl| B["Controller / frontend"]
    B --> C{"Chính sách đích đến?"}
    C -->|Đích hợp lệ| D["Route được phép / partner approved"]
    C -->|Bị điều khiển vượt chính sách| E["Đích ngoài không được phép"]
    D --> F["Browser điều hướng"]
    E --> F
    G["Proxy: Host / Forwarded headers"] -.-> B
~~~

**Source** là dữ liệu xuất phát từ vùng không tin cậy hoặc ít tin cậy: query parameter, body, cookie, header, route variable, record do user kiểm soát, deep link hoặc callback parameter. **Sink** là nơi dữ liệu quyết định địa chỉ sẽ được gửi tới: header Location, URL của API redirect, browser navigation, một template link hoặc một phương thức điều hướng của framework.

Sơ đồ đường dữ liệu mẫu:

~~~text
GET /login?next=<giá trị client chọn>
  -> request.getParameter("next")              [source]
  -> LoginController / ReturnUrlService        [propagation]
  -> redirectTo(next) hoặc Location: next       [sink]
  -> browser rời origin ứng dụng nếu đích không hợp lệ
~~~

**Nguyên nhân gốc** không phải riêng việc đọc query string. Vấn đề là **giá trị chưa được giới hạn bởi chính sách** đã đi tới quyết định điều hướng. Nếu server ánh xạ tên route thành URL cố định, đầu vào có thể vẫn xuất hiện nhưng không còn quyền chọn đích tùy ý.

## 4. Những tình huống kinh doanh thường có redirect

| Luồng | Tham số/nguồn thường thấy | Nhu cầu hợp lệ | Rủi ro cần đánh giá |
| --- | --- | --- | --- |
| Login | next, returnUrl, continue | Quay lại trang cần xem | Đưa user từ trang đăng nhập hợp lệ đến host không mong muốn |
| Logout | postLogoutRedirect, returnTo | Trở lại trang công khai đã đăng ký | Chuyển sang site ngoài trái chính sách hoặc nhầm session |
| Đăng ký tài khoản | redirect, callback | Về trang hoàn tất | Lạm dụng link hợp pháp để chuyển trang |
| Email xác minh/đặt lại mật khẩu | continue, next | Dẫn tới màn hình xác nhận | Link trong email trở thành điểm điều hướng đến đích lạ |
| Thanh toán | successUrl, cancelUrl, merchantReturn | Trả user về merchant được cấu hình | Lạm dụng URL hoặc làm rò tham số nhạy cảm |
| OAuth/OIDC | redirect_uri, state, post-login route | Gửi authorization response tới client đã đăng ký | Đích callback chưa kiểm soát, nguy cơ rò token/code tùy flow |
| SAML SSO | RelayState, endpoint SP | Khôi phục ngữ cảnh sau SSO | RelayState được dùng trực tiếp như đích không được kiểm soát |
| Link rút gọn hoặc click tracking | destination/url | Điều hướng tới URL do sản phẩm cho phép | Có thể là tính năng chuyển hướng có chủ đích, cần chính sách riêng |
| Chuyển vùng/ngôn ngữ | locale, region, tenant | Sang route bản địa hóa | Có thể trỏ sai domain hoặc gây nhầm tenant |
| Deep link/SPA router | next, route, return | Quay về màn hình trong ứng dụng | Browser navigation bị điều khiển ra ngoài |

**Không đánh giá một hệ thống link rút gọn bằng chính sách của màn hình đăng nhập.** Một redirector công khai có thể là **tính năng dự kiến**; vẫn cần đánh giá hợp đồng, cảnh báo đích ngoài, lạm dụng phishing, việc dùng host uy tín làm trung gian, giới hạn scheme và kiểm soát liên quan. Trọng tâm là đích được chọn có **trái chính sách được công bố** hay không.

## 5. Mã trạng thái 3xx ảnh hưởng gì đến phép kiểm thử?

| Status | Ý nghĩa phổ biến | Lưu ý khi quan sát |
| --- | --- | --- |
| **301 Moved Permanently** | Chuyển hướng thường được coi dài hạn | Cache có thể làm tái hiện khó; không dùng status để suy ra đích an toàn |
| **302 Found** | Chuyển hướng tạm thời | Client/trình duyệt có thể chuyển POST thành GET theo hành vi lịch sử; xem behavior thật |
| **303 See Other** | Xem resource khác, thường bằng GET | Thích hợp pattern POST-redirect-GET khi app thiết kế như vậy |
| **307 Temporary Redirect** | Chuyển hướng tạm và **giữ method/body** theo HTTP semantics | Có nguy cơ gửi lại dữ liệu request tới đích nếu cấu hình điều hướng không đúng |
| **308 Permanent Redirect** | Chuyển hướng dài hạn và **giữ method/body** | Cần kiểm tra đặc biệt khi request mang payload nhạy cảm |

HTTP client khác nhau có thể tự động theo redirect, chặn redirect giữa các protocol hoặc thay đổi cách forward header. Khi kiểm tra, nên **tắt tự động follow redirect ở lượt đo đầu**, đọc Location; lượt test browser tiếp theo chỉ diễn ra khi đích đã được cấp phép.

**Rủi ro rò dữ liệu phụ thuộc điều kiện.** Việc redirect không tự động làm gửi **session cookie của origin A** sang origin B: cookie có quy tắc domain/path/SameSite và client có chính sách bảo vệ credential. Nhưng một URL có chứa token ở query, một client chuyển tiếp Authorization sai hoặc redirect 307/308 giữ request body có thể tạo rủi ro riêng. Không khẳng định mọi open redirect đều đánh cắp được session.

## 6. Thu thập đầu vào điều khiển đích chuyển hướng

Trong bước khám phá bề mặt, lập bảng **operation + nguồn đầu vào + nơi dùng + đích dự kiến**:

| Điểm vào | Tên giả định | Nguồn có thể dùng | Nơi cần xem |
| --- | --- | --- | --- |
| GET /login | next, returnUrl | Query | Redirect sau xác thực |
| POST /login | returnTo | Form/JSON body | Login success handler |
| GET /logout | afterLogout | Query/cookie | Logout success handler |
| GET /go/{slug} | slug | Path variable | Bản ghi ánh xạ destination |
| GET /continue | target | Query | Controller hoặc browser script |
| Response HTML | URL trong link/meta refresh | Template và dữ liệu user | Trình duyệt |
| Callback OIDC | redirect_uri | Authorization request / client registration | Authorization server / IdP |
| SAML relay | RelayState | Form/redirect binding | SP/IdP xử lý sau xác thực |
| API gateway | Host, Forwarded, X-Forwarded-Host | Request header/proxy | Tạo absolute URL hoặc redirect |
| Mobile deep link | redirect/return URI | URI scheme / app link | Mobile router và allowlist |

Các tên **next**, **returnUrl**, **continue** chỉ là gợi ý để tìm. Không có quy tắc nói mọi ứng dụng dùng cùng tên. Hãy đối chiếu **OpenAPI, Java/Spring controller, Python/Node handler, templates, JavaScript router, proxy config và traffic ZAP**, sau đó xác nhận endpoint thực sự hoạt động trên build đang kiểm thử.

### 6.1. Một tham số chỉ dùng để hiển thị không đồng nghĩa sink

~~~java
@GetMapping("/login")
public String loginPage(@RequestParam(required = false) String next,
                        Model model) {
    model.addAttribute("displayHint", next);
    return "login";
}
~~~

Nếu biến **next** chỉ được hiển thị sau output encoding đúng ngữ cảnh và không điều khiển link/redirect, **chưa có open redirect**. Nó vẫn có thể cần kiểm tra **XSS** nếu template xử lý sai. Reviewer cần lần đến **nơi giá trị được sử dụng cuối cùng**, không kết luận dựa vào tên tham số.

## 7. Phân giải URL: điểm cốt lõi của kiểm thử

### 7.1. URL tuyệt đối, tham chiếu tương đối và origin

| Dạng tham chiếu | Ví dụ minh họa | Cách hiểu cần kiểm tra |
| --- | --- | --- |
| Absolute HTTPS URL | https://partner.lab.example.test/complete | Chỉ tới origin có scheme/host/port cụ thể |
| Root-relative path | /account/overview | Thường dùng origin của trang hiện tại |
| Relative path | settings | Giải quyết dựa trên base URL hiện tại |
| Network-path reference | //receiver.lab.example.test/welcome | Có thể dùng scheme hiện tại nhưng **host mới** |
| Query-only reference | ?tab=profile | Giữ path hiện tại, thay query theo quy tắc URL |
| Fragment-only | #section | Thường thay vị trí trong tài liệu; có thể ảnh hưởng router SPA |
| Non-HTTP scheme | một URI với scheme tùy chỉnh | Không phải web page thông thường; chính sách client/platform quyết định |

**Không chấp nhận một giá trị chỉ vì nó bắt đầu bằng dấu “/”.** Dạng **//host/path** có thể là tham chiếu đổi authority, khác với **/account**. Nếu muốn chỉ cho phép route nội bộ, cách tốt hơn là **không nhận chuỗi URL tùy ý**.

### 7.2. URL được giải quyết trong ngữ cảnh nào?

Giả sử trang hiện tại là:

~~~text
https://app.lab.example.test/login
~~~

Một tham chiếu **/orders** trỏ tới root path của origin app; **profile** có thể được giải quyết tương đối theo đường dẫn hiện tại; **//receiver.lab.example.test/path** có thể trỏ tới host khác. Nhưng chính sách có thể phức tạp hơn khi có **base tag**, reverse proxy, URL rewrite hoặc trình điều hướng của framework.

Trong DAST:

1. Ghi request ban đầu và **Location nguyên bản** từ server.
2. Giải quyết tham chiếu theo **URL thực của request** và quy tắc client.
3. Kiểm tra **scheme + hostname + port** và route cuối cùng.
4. Nếu browser thực hiện nhiều hop, ghi từng hop được phép; **không tự follow đến host chưa cấp quyền**.
5. Phân biệt **URL xuất hiện trong HTML** với **URL đã được browser chuyển đến**.

### 7.3. Đừng dùng kiểm tra tiền tố chuỗi

Ví dụ kiểm tra không đủ chặt:

~~~java
// Ví dụ có rủi ro, KHÔNG dùng để xác minh origin.
if (candidate.startsWith("https://app.lab.example.test")) {
    return "redirect:" + candidate;
}
~~~

Kiểm tra prefix chuỗi không tương đương **so sánh URL đã parse**, vì hostname, user-info, subdomain và các phần URL khác có thể được ghép theo nhiều cách. Kể cả parser đúng, vẫn cần kiểm soát scheme, port, đường dẫn được phép và logic ứng dụng. **Ưu tiên server-side mapping tới route cố định** thay vì tự xây bộ kiểm tra URL cho chức năng không cần nhận URL tự do.

### 7.4. Encoding, chuẩn hóa và sự khác nhau giữa các tầng

Một số điều cần ghi trong test plan:

- **Percent-encoding:** client, proxy và framework giải mã một hay nhiều lần? Có sự khác biệt ở input đã mã hóa không?
- **Backslash và slash:** browser, proxy và URL parser có thể xử lý khác nhau; không suy từ một parser đơn lẻ.
- **Unicode và IDN:** hostname có thể có cách biểu diễn Unicode/Punycode; so sánh tên miền cần canonicalization đáng tin.
- **Chữ hoa/thường:** scheme/host có tính chất so sánh khác với path tùy server.
- **Dấu chấm, dấu gạch chéo và dot segments:** đường dẫn được chuẩn hóa tại đâu?
- **Default port và cổng tùy chỉnh:** origin khác nhau khi scheme/host/port khác.
- **Userinfo và fragment:** có thể khiến con người đọc nhầm đích hoặc tạo rủi ro tùy client.
- **Double parsing:** gateway kiểm tra một biểu diễn nhưng backend hoặc browser hiểu biểu diễn khác.

Với tất cả biến thể, chỉ cần một **bộ dữ liệu thử nhỏ đã được phê duyệt** trên lab. Không sử dụng thử nghiệm URL parser làm phép dò hàng loạt trên website bên ngoài. Tài liệu kiểm thử cần lưu **giá trị đầu vào đã che an toàn, Location nguyên bản, URL giải quyết và browser behavior**.

## 8. Phân biệt open redirect và các loại vấn đề liên quan

| Trường hợp | Điều xảy ra | Cách phân loại phù hợp |
| --- | --- | --- |
| Server trả Location tới host ngoài theo tham số không được kiểm soát | Browser có thể rời website | Có khả năng **server-side open redirect** |
| JavaScript gán URL user nhập vào window.location | Browser điều hướng sau khi chạy JS | Có khả năng **client-side open redirect** |
| HTML render link tới website bất kỳ như tính năng chia sẻ | Người dùng bấm link ngoài theo ý thức | Có thể là chức năng hợp lệ; đánh giá labeling/safety policy |
| Backend dùng URL người dùng cung cấp để tải dữ liệu | **Server** thực hiện request mạng | Cần xét **SSRF**, không chỉ browser redirect |
| Internal forward tới handler có quyền cao | Browser không rời origin; backend đổi handler | Có thể là **authorization/forward bypass** |
| Host header làm app tạo URL reset password sai origin | Link trong email bị ảnh hưởng | Có thể là **host header poisoning / reset-link manipulation** |
| OAuth server trả authorization response đến callback sai | Thay đổi nơi nhận code/token theo flow | **OAuth/OIDC redirect URI validation** có rủi ro riêng |
| Browser thấy 3xx do gateway chuyển từ HTTP sang HTTPS | Chuyển sang HTTPS hợp lệ | Không phải open redirect nếu theo chính sách |

Một issue có thể thuộc nhiều nhóm, nhưng báo cáo cần xác định **bước vi phạm cụ thể**. Ví dụ một URL do client đưa vào khiến server **fetch** rồi gửi response redirect là hai hành vi khác nhau; chúng cần bằng chứng và cách sửa khác nhau.

## 9. Tác động bảo mật: điều gì có thể xảy ra, điều gì chưa được chứng minh?

**Tác động tiềm năng** của open redirect:

1. **Lạm dụng danh tiếng domain:** link bắt đầu bằng website hợp pháp có thể dẫn tới trang lừa đảo, làm người nhận nhầm nguồn.
2. **Che đích trong chuỗi chuyển hướng:** người dùng hoặc hệ thống khác có thể chỉ quan sát hop đầu.
3. **Ảnh hưởng logic đăng nhập/đăng xuất:** redirect không được giới hạn có thể phá kỳ vọng về điểm trở về sau xác thực.
4. **Rò giá trị nhạy cảm** khi ứng dụng đặt token/code/ID hoặc thông tin khác vào URL hay chuyển tiếp header/body sai cách; cần bằng chứng của chính luồng đó.
5. **Làm yếu các giả định về allowlist** nếu một hệ thống khác chỉ tin domain đầu mà không kiểm tra redirect chain.

Không được suy ra rằng chỉ cần một HTTP 302 sang host ngoài là **đã đánh cắp tài khoản**. Tác động thực tế phụ thuộc mã, dữ liệu đi kèm, cách user/client làm theo redirect, các biện pháp hiện có, đặc thù của flow OAuth và cách đích được sử dụng. Việc phân loại severity cần xét **bối cảnh và khả năng bị lạm dụng**, không dùng một mức cố định cho mọi open redirect.

### 9.1. Mức bằng chứng

| Bằng chứng | Có thể khẳng định | Chưa đủ để khẳng định |
| --- | --- | --- |
| Tham số tên **redirect** xuất hiện | Có bề mặt cần kiểm tra | Có open redirect |
| Response 302 về một path nội bộ hợp lệ | Đã có điều hướng | Có lỗi hoặc lạm dụng |
| Input thử từ client làm Location trỏ sang host lab ngoài allowlist dự kiến | Có khả năng điều khiển đích ngoài chính sách | Đã lộ token hoặc chiếm phiên |
| Browser lab thực sự theo URL tới receiver thử do nhóm sở hữu | Chứng minh điều hướng có thể xảy ra trong điều kiện test | Mọi browser/role đều bị ảnh hưởng |
| Log lab chứng minh token thử bị đặt trong URL ngoài trái chính sách | Có bằng chứng rò dữ liệu thử trong flow đã đo | Dữ liệu thật của production đã rò |

**Quan sát, suy luận và kết luận xác minh** nên được ghi riêng. Nếu không có hợp đồng đích cho phép, cần hỏi product/security owner trước khi gọi một redirect ra partner là bất hợp lệ.

## 10. Điểm đặc biệt của redirect sau đăng nhập

Luồng phổ biến:

~~~text
1. User muốn xem /orders.
2. Ứng dụng yêu cầu login.
3. Ứng dụng lưu ý định trở lại /orders.
4. Sau login thành công, ứng dụng chuyển đến /orders.
~~~

Rủi ro là ứng dụng thay **route được lưu và kiểm tra ở server** bằng **URL bất kỳ do client gửi**. Sau khi người dùng nhìn thấy trang login thật và đăng nhập thành công, họ có thể được đưa ra một đích bên ngoài không mong muốn.

### 10.1. Chỗ nào nên quyết định đích?

- **Giải pháp tốt:** server lưu return route đã xác minh, hoặc nhận **route ID có tập giá trị hữu hạn** rồi ánh xạ đến đường dẫn cố định.
- **Chấp nhận đường dẫn tương đối khi cần:** phải định nghĩa chính xác chỉ được phép route nào, xử lý chuẩn hóa, tránh network-path reference và mọi dạng parser mismatch; kiểm thử kỹ.
- **Tránh:** nhận một URL tuyệt đối tùy ý mà không ràng buộc rồi trả trực tiếp qua Location.
- **Không tin:** Referer, Origin hay Host như nguồn chứng minh đích đã an toàn; mỗi header có ý nghĩa riêng và có thể thiếu, sai hoặc chịu ảnh hưởng cấu hình proxy.

### 10.2. Logout và SSO

Ứng dụng có thể có **local logout**, **SSO logout**, hoặc **post-logout redirect**. Một giá trị returnTo được chấp nhận bởi ứng dụng không mặc nhiên là giá trị được IdP cho phép, và ngược lại. Kiểm tra **registered post-logout redirect URIs, session invalidation và trạng thái IdP** theo hợp đồng IdP test; không dùng kỹ thuật “đổi tham số để bỏ qua allowlist” trên IdP ngoài phạm vi.

## 11. OAuth/OIDC: redirect_uri không phải returnUrl thông thường

Trong **OpenID Connect/OAuth 2.0**, **redirect_uri** có thể quyết định nơi client nhận **authorization response**. Authorization server phải kiểm tra redirect URI theo **client registration** và quy định áp dụng cho loại client/flow. Cách kiểm tra cụ thể phải theo chuẩn/phiên bản giao thức, chính sách IdP và client tương ứng, **không chấp nhận tùy ý chỉ vì cùng domain cấp cao**.

~~~mermaid
sequenceDiagram
    actor U as User lab
    participant C as Client app
    participant I as IdP / authorization server
    U->>C: Truy cập tài nguyên
    C-->>U: Chuyển tới IdP với client_id, state, redirect_uri
    U->>I: Hoàn thành login/MFA của account test
    I->>I: Xác minh redirect_uri đã đăng ký và điều kiện flow
    I-->>C: Authorization response về redirect URI được phép
    C->>C: Xác minh state/nonce, trao đổi code theo flow
    C-->>U: Điều hướng nội bộ tới route app được phép
~~~

Điểm cần tách:

| Thành phần | Mục đích | Kiểm tra |
| --- | --- | --- |
| **redirect_uri** | Nơi authorization server gửi response cho client | Khớp với đăng ký/chính sách; không làm URL tùy ý |
| **state** | Liên kết authorization response với yêu cầu và giảm rủi ro CSRF theo flow | Có tính ngẫu nhiên, gắn đúng session và được kiểm tra |
| **nonce** | Bảo vệ/ràng buộc ID token trong các luồng OIDC liên quan | Được tạo và xác minh theo flow |
| **PKCE** | Ràng buộc authorization code với client khởi tạo | Code verifier/challenge được sử dụng đúng |
| **returnUrl/next của ứng dụng** | Chọn trang người dùng xem sau khi app hoàn tất login | Đích nội bộ/allowlist riêng của app |

**state, nonce và PKCE không thay thế redirect URI validation.** Ngược lại, redirect URI khớp đăng ký chưa tự chứng minh state, token validation và phân quyền được thực hiện đúng. Nếu test app có IdP bên thứ ba, chỉ kiểm thử việc **ứng dụng sử dụng flow** trong phạm vi đã thỏa thuận; không active scan hạ tầng IdP production.

### 11.1. SAML RelayState

Trong **SAML SSO**, **RelayState** có thể giúp SP khôi phục ngữ cảnh điều hướng sau xác thực. Nếu implementation dùng RelayState như một URL do người dùng chọn và redirect trực tiếp sau ACS, cũng phải kiểm soát **đích sau đăng nhập**. Tuy nhiên, RelayState có thể chỉ là một **opaque reference** đến trạng thái lưu ở server; việc nó xuất hiện không tự chứng minh open redirect.

## 12. Header Host và thông tin reverse proxy

Không phải mọi đường dẫn redirect đều bắt nguồn từ tham số **next**. Một số framework tạo URL tuyệt đối từ:

- Header **Host** hoặc **:authority** của request.
- **Forwarded**, **X-Forwarded-Host**, **X-Forwarded-Proto** do proxy cung cấp.
- Base URL/config **publicOrigin** của ứng dụng.
- Thông tin tenant/domain lấy từ database.

Ví dụ về nhu cầu hợp lệ: email xác minh tài khoản chứa link tuyệt đối tới ứng dụng. Nếu code xây link từ một Host không đáng tin thay vì **configured public origin**, link có thể dùng sai tên miền.

**Ranh giới trusted proxy:** backend chỉ nên tin forwarded headers nếu hạ tầng bảo đảm chúng được **trusted proxy thiết lập/chuẩn hóa**, không phải nhận tùy tiện từ client. Cần xem cả việc backend có thể được truy cập trực tiếp ngoài gateway hay không.

Phép kiểm tra DAST nên:

1. Xem cấu hình public base URL và proxy; xác định ai tạo Location hoặc link.
2. Dùng **host thử được cấu hình hợp lệ trong lab** để quan sát nguồn dữ liệu.
3. Kiểm tra **link do server tạo** có dùng origin đã định hay chịu ảnh hưởng giá trị client không.
4. Không làm nhiễu DNS, không gửi email thật; dùng mail sink và domain test.
5. Ghi kết luận đúng loại: **host-header manipulation**, **absolute URL generation**, **open redirect** hoặc **không có vi phạm**.

Không kết luận có open redirect chỉ vì Host xuất hiện trong log. Cần chứng minh **giá trị đó đi đến sink quyết định đích và vượt chính sách**.

## 13. Mã không an toàn và cách khắc phục trong Java/Spring

### 13.1. Controller trả redirect từ đầu vào tùy ý

Ví dụ để nhận diện nguy cơ (không dùng làm bản mẫu production):

~~~java
@GetMapping("/continue")
public String continueFlow(@RequestParam("next") String next) {
    return "redirect:" + next; // next do client kiểm soát
}
~~~

Trong Spring MVC, giá trị **redirect:** có thể được framework diễn giải thành đích redirect. Nếu next không bị giới hạn, người gọi có thể chọn đích ngoài chính sách.

Một mẫu khác ở Servlet API:

~~~java
String next = request.getParameter("next");
response.sendRedirect(next);
~~~

Hai ví dụ chỉ ra **source → redirect sink**. Để xác định lỗ hổng trong dự án thật, phải xem có validation/allowlist ở service trung gian, cơ chế framework, proxy, và API có chủ đích cho phép redirect ngoài hay không.

### 13.2. Giải pháp ưu tiên: dùng route ID ánh xạ ở server

Thay vì nhận URL tự do, nhận một **giá trị lựa chọn**:

~~~java
@GetMapping("/continue")
public ResponseEntity<Void> continueFlow(
        @RequestParam(defaultValue = "home") String page) {

    String destination = switch (page) {
        case "orders" -> "/orders";
        case "profile" -> "/account/profile";
        case "help" -> "/help";
        default -> "/";
    };

    return ResponseEntity.status(HttpStatus.SEE_OTHER)
            .location(URI.create(destination))
            .build();
}
~~~

**Điều kiện ví dụ:** sử dụng Java version hỗ trợ switch expression, import các class Spring/URI cần thiết và ứng dụng có các route đã liệt kê. Trong một ứng dụng thật, không để client chọn route đặc quyền nếu chưa có authorization. Lợi ích chính: **input không thể tự tạo hostname, scheme hoặc đường dẫn tùy ý**; nó chỉ chọn một đích đã được định nghĩa.

Nếu ứng dụng yêu cầu **trả về trang vừa xem**, có thể lưu route đã kiểm tra ở **server-side session** rồi lấy lại sau đăng nhập; không nhất thiết đưa toàn bộ absolute URL vào query parameter.

### 13.3. Giải pháp cho partner bên ngoài

Nếu phải redirect tới một đối tác được cho phép, tốt nhất vẫn dùng **partner ID**:

~~~java
private static final Map<String, URI> PARTNER_URLS = Map.of(
    "docs", URI.create("https://docs.partner.lab.example.test/"),
    "support", URI.create("https://help.partner.lab.example.test/")
);

@GetMapping("/partner")
public ResponseEntity<Void> partner(@RequestParam String partnerId) {
    URI destination = PARTNER_URLS.get(partnerId);
    if (destination == null) {
        return ResponseEntity.badRequest().build();
    }
    return ResponseEntity.status(HttpStatus.SEE_OTHER)
            .location(destination)
            .build();
}
~~~

Đây là **ví dụ dành cho lab**, không đại diện registry đối tác thật. Danh sách ánh xạ phải do server/quản trị viên có quyền kiểm soát; không để người gọi tự thêm một URL vào registry mà không xét policy. Nếu đích được cấu hình qua database, cần quy trình duyệt, audit và bảo vệ quyền thay đổi cấu hình.

### 13.4. Khi bắt buộc nhận URL: các yêu cầu kiểm tra

Không phải bài toán nào cũng thay được URL bằng ID. Nếu một API thực sự phải chấp nhận URL:

1. **Xác định loại được phép:** chỉ route nội bộ, hay những origin HTTPS cụ thể, hay dịch vụ redirector công khai?
2. **Parse theo URL grammar đáng tin** trên chuỗi gốc, giới hạn độ dài/định dạng và xử lý lỗi parsing.
3. **Canonicalize** scheme, hostname (bao gồm IDN), port và đường dẫn theo đúng chính sách của client sẽ dùng.
4. **So sánh thành phần**, không so prefix chuỗi hoặc chứa substring.
5. **Từ chối scheme không được phép, user-info không được phép và các tham chiếu ambiguous**; với redirect web thông thường chỉ cho phép HTTPS hoặc path hợp lệ.
6. **Ràng buộc domain/origin chính xác:** không tự cho phép toàn bộ subdomain nếu policy chỉ có một host.
7. **Xem redirect chain tiếp theo** nếu đó là tính năng đặc thù cần chống lạm dụng danh tiếng; một allowlist host ban đầu không tự bảo đảm đích cuối an toàn.
8. **Kiểm soát quyền và confidentiality:** không tự đính token/PII vào query hoặc chuyển tiếp credential sang origin mới.
9. **Kiểm thử regression** cho dạng URL hợp lệ, URL không được phép, biến thể encoding và cấu hình proxy.

Không có một hàm **sanitizeUrl()** chung giải quyết mọi bối cảnh. Một URL an toàn cho hiển thị link có thể không an toàn để server fetch, để redirect sau đăng nhập hoặc dùng làm OAuth callback.

## 14. Ví dụ phía trình duyệt: router an toàn hơn URL tự do

### 14.1. Đoạn code có nguy cơ

~~~javascript
const next = new URLSearchParams(window.location.search).get("next");
if (next) {
  window.location.href = next;
}
~~~

Nếu next đến từ URL và không được kiểm soát, script có thể đưa browser tới đích tùy ý. **Không có response 3xx** vẫn có thể có client-side open redirect.

### 14.2. Dùng ID chọn route nội bộ

~~~javascript
const pages = Object.freeze({
  orders: "/orders",
  profile: "/account/profile",
  home: "/"
});

const routeId =
  new URLSearchParams(window.location.search).get("page") || "home";
const destination =
  Object.prototype.hasOwnProperty.call(pages, routeId)
    ? pages[routeId]
    : pages.home;

window.location.assign(destination);
~~~

Người gọi chỉ được chọn **ID** trong một bảng route do ứng dụng định nghĩa; không tự chọn scheme/host/port. Trong SPA, vẫn cần **guard ở server/API** đối với dữ liệu và thao tác nhạy cảm: chặn điều hướng trong UI không thay thế authorization.

### 14.3. Cần kiểm tra cả link và meta refresh

~~~html
<!-- Ví dụ link có đích được kiểm soát ở template -->
<a href="/help">Trợ giúp</a>

<!-- Meta refresh có thể gây điều hướng; cần kiểm soát URL được tạo -->
<meta http-equiv="refresh" content="2; url=/account/overview">
~~~

Trong trình duyệt, **location.replace/assign**, router.navigate, meta refresh, iframe hoặc click handler có thể tạo điều hướng khác nhau. Nếu một tham số người dùng được đưa vào **href** hoặc **meta refresh**, cần kiểm tra bối cảnh và cách dùng; chỉ có chuỗi trong HTML chưa đủ kết luận browser thực sự chuyển đến đâu.

## 15. Thiết kế phép kiểm thử DAST có đối chứng

### 15.1. Thiết lập môi trường

Giả sử nhóm sở hữu:

~~~text
Ứng dụng: https://app.lab.example.test
Đích thử ngoài origin nhưng thuộc cùng lab:
           https://receiver.lab.example.test
Tài khoản: lab-user-a
Phạm vi chủ động: /login, /continue, /partner
Ngoài phạm vi: production, IdP bên thứ ba, hệ thống người dùng thật
~~~

Không cần tạo trang giả mạo để kiểm chứng redirect. **Receiver lab** chỉ cần ghi nhận request vô hại có marker không phải credential, hoặc test client chỉ cần đọc Location mà **không follow**.

### 15.2. Kiểm thử theo giả thuyết

Giả thuyết minh họa:

> Endpoint **/continue** chỉ được chuyển tới **các route nội bộ** đã duyệt.

Kịch bản có đối chứng:

| Ca | Input | Kỳ vọng | Bằng chứng cần ghi |
| --- | --- | --- | --- |
| Control 1 | page=orders | 303/Location: /orders | Chức năng hợp lệ hoạt động |
| Control 2 | page=profile | 303/Location: /account/profile | Một route hợp lệ khác |
| Negative 1 | page=unknown | Default / hoặc 400 theo hợp đồng | Không sinh URL tùy ý |
| Negative 2 | page là absolute URL đến receiver lab | Bị từ chối/default; không chuyển tới URL đưa vào | Location nguyên bản và origin được giải quyết |
| Negative 3 | page chứa tham chiếu network-path | Không được chọn làm đích | Kết quả parser + Location |
| Negative 4 | Giá trị input trống/thiếu | Điều hướng mặc định hợp lệ | Kết quả và mã status |

**Các kết quả là kỳ vọng của API có thiết kế route ID**, không phải yêu cầu chung rằng mọi redirector phải từ chối URL ngoài. Với một dịch vụ link redirect được phép đưa tới đối tác, phải dùng **chính sách đối tác** làm tiêu chuẩn.

### 15.3. Thay một biến để loại nhiễu

Giữ nguyên **build, phiên, role, method và trạng thái** khi thay giá trị điều khiển redirect. Trước và sau mỗi phép thử:

- Kiểm tra tài khoản test còn đăng nhập nếu flow yêu cầu auth.
- Xác nhận route kiểm thử có thật trên bản build hiện tại.
- Ghi Location của response đầu tiên **trước khi auto-follow**.
- Không cho công cụ truy cập đích ngoài allowlist.
- So hành vi browser nếu cần và chỉ với đích đã cấp quyền.
- Lặp lại vừa đủ để loại nhiễu do cache, redirect lưu lâu hoặc session drift.

Chỉ một lần nhìn thấy **HTTP 302** không cho biết có vi phạm. **Bằng chứng cần xác nhận input đã ảnh hưởng đến destination vượt chính sách**.

## 16. Kiểm chứng bằng HTTP client không tự follow redirect

### 16.1. Quan sát response với curl

Trên **server lab được cấp quyền**:

~~~bash
# Không dùng --location / -L: chỉ quan sát response đầu.
curl --silent --show-error --include \
  --url "https://app.lab.example.test/continue?page=orders"
~~~

Đọc **HTTP status** và **Location**, sau đó mới quyết định cần test browser không. Với endpoint đòi authentication, dùng **test account và secret store** theo chính sách; không chép token vào tài liệu/terminal history hoặc report chia sẻ.

### 16.2. Python requests: đọc đích và không rời scope

Ví dụ này **không có thao tác tấn công** và chỉ gửi request tới endpoint lab:

~~~python
from urllib.parse import urljoin, urlsplit
import requests

BASE = "https://app.lab.example.test"
ALLOWED_ORIGIN = ("https", "app.lab.example.test", None)

def inspect_redirect(page):
    response = requests.get(
        BASE + "/continue",
        params={"page": page},
        allow_redirects=False,   # KHÔNG follow sang host khác
        timeout=5,
    )
    location = response.headers.get("Location")
    resolved = urljoin(response.url, location) if location else None
    parsed = urlsplit(resolved) if resolved else None
    origin = (
        parsed.scheme,
        parsed.hostname,
        parsed.port,
    ) if parsed else None

    return {
        "status": response.status_code,
        "location": location,
        "resolved_origin": origin,
        "same_expected_origin": origin == ALLOWED_ORIGIN,
    }

result = inspect_redirect("orders")
assert result["status"] == 303
assert result["location"] == "/orders"
assert result["same_expected_origin"]
~~~

**Lưu ý:**

- Đây là **test harness minh họa**, chưa chạy trên một server thật. Nó giả định host HTTPS lab có cấu hình TLS hợp lệ và endpoint **/continue?page=orders** trả 303 + /orders.
- **urljoin** trong ví dụ dùng để **phân tích** đích, không phải allowlist validator tổng quát. Nếu Location chứa tham chiếu đổi host, urljoin có thể giải quyết sang origin khác; chương trình **không tự gửi request tới đó**.
- So origin ở đây giả định **port mặc định**; với dịch vụ có explicit/default port, chính sách phải chuẩn hóa đúng. Cách xử lý IPv6, IDN, URL không hợp lệ và client/browser khác có thể cần kiểm thử riêng.
- Không in URL/token nhạy cảm vào log. Nếu response chứa dữ liệu thật, phải redaction trước khi lưu.
- Nếu redirect dùng cookie sau login, cần dùng **requests.Session** hoặc test client phù hợp trong lab và xác minh danh tính, không dùng cookie production.

### 16.3. Kiểm thử hồi quy có negative case

~~~python
def test_known_route_is_internal():
    result = inspect_redirect("profile")
    assert result["status"] == 303
    assert result["location"] == "/account/profile"

def test_external_value_does_not_control_destination():
    # Receiver chỉ là địa chỉ được sở hữu trong lab.
    candidate = "https://receiver.lab.example.test/landing"
    result = inspect_redirect(candidate)
    assert result["resolved_origin"] != (
        "https", "receiver.lab.example.test", None
    )
~~~

Test này kỳ vọng policy **chỉ nội bộ** của route ID. Nếu API cho phép partner redirect theo hợp đồng, cần viết **test riêng cho danh sách đích được phép**. Không lấy kết luận chỉ từ status 3xx: kiểm tra **Location và origin**.

## 17. Dùng OWASP ZAP để xem luồng redirect

ZAP hỗ trợ **HTTP history, Sites tree, proxying browser, passive scan, active scan và scripts/add-ons** tùy phiên bản. Đối với open redirect, nên ưu tiên **đọc request/response và đối chiếu URL thực**, sau đó dùng phép kiểm tra chủ động nhỏ đã được phê duyệt.

### 17.1. Quy trình ZAP trong lab

1. Xác nhận **host app và receiver lab** được phép, không đưa IdP/host bên ngoài vào active scan.
2. Dùng browser lab đi qua ZAP proxy; nếu có login, hoàn tất bằng account test.
3. Truy cập một route hợp lệ, ví dụ **/continue?page=orders**, ghi lại status và Location.
4. Xem **HTTP history**, phân biệt request đầu với các request follow-up do browser tạo.
5. Ghi **source** (tham số/URL) và **sink** (Location hoặc browser navigation).
6. Dùng test value nằm trong allowlist lab để kiểm tra giả thuyết; không theo đích khác.
7. Nếu ZAP tạo alert, đọc **risk, confidence, evidence, attack, URL, parameter và rule ID**; không coi trường evidence là chứng minh lỗ hổng nếu thiếu đối chứng.
8. Chạy bản sửa và negative test, lưu bản ghi đã che cookie/token và thông tin định danh.

**Passive scan** chỉ đánh giá traffic đã có; nó không bảo đảm đã thử mọi giá trị returnUrl. **Active scan** có thể gửi nhiều request gây tác động và có thể tự follow redirect tùy cấu hình; không bật trên môi trường thực hoặc domain ngoài scope. **AJAX/browser exploration** cần đánh giá thao tác UI và side effect, không chạy mặc định trên login/checkout.

### 17.2. Khi response đổi theo trạng thái đăng nhập

Trên một URL **/login?next=...**, response trước login có thể là **200 login page**, còn sau khi xác thực mới redirect. Nếu scanner không hoàn tất MFA/SSO hoặc mất session giữa scan, nó có thể báo **no finding** dù code path không được thực thi. Cần kiểm tra:

- Authenticated identity/role của test account.
- Trang/endpoint sau login thực sự được chạy.
- Giá trị next được lấy từ request, session hay server-side state.
- Redirect xảy ra sau MFA/step-up hoặc sau callback từ IdP.
- Các kiểm soát state/nonce/CSRF vẫn được áp dụng.

Không bỏ qua MFA ở production để kiểm tra redirect; dùng staging và kịch bản đăng nhập được phê duyệt.

## 18. Semgrep: nhận diện điểm chuyển hướng từ source chưa kiểm soát

Ở SAST, mục tiêu là tìm **đường đi từ input không đáng tin tới API điều hướng**. Một rule pattern đơn giản có thể hữu ích để rà soát code, nhưng dễ bỏ sót wrapper hoặc tạo false positive nếu chưa mô hình validate.

Ví dụ khung Semgrep cho **Java Servlet**, chỉ tìm pattern trực tiếp:

~~~yaml
rules:
  - id: training.java.direct-request-redirect
    languages: [java]
    severity: WARNING
    message: "Review redirect destination derived from a request parameter"
    patterns:
      - pattern: $RESP.sendRedirect($REQ.getParameter(...))
~~~

Mẫu được xem xét:

~~~java
response.sendRedirect(request.getParameter("next"));
~~~

**Giới hạn:** rule này không khẳng định đây là lỗ hổng có thể khai thác. Nó có thể không bắt được khi giá trị đi qua biến, service, DTO hoặc một validation function, và có thể chưa ràng buộc đúng kiểu của **$RESP**/**$REQ**. Nên kiểm thử đúng version Semgrep với **positive/negative fixtures**, và nếu dùng taint mode thì mô hình **source, propagator, sanitizer/validator và sink** phù hợp framework.

### 18.1. Các sink và wrapper cần tìm

| Framework/stack | Ví dụ điểm cần review | Điểm khó |
| --- | --- | --- |
| Java Servlet | HttpServletResponse.sendRedirect | Giá trị đi qua service/helper trước sink |
| Spring MVC | redirect: view name, RedirectView, ResponseEntity Location | RedirectAttributes/route mapping và validation trong service |
| Spring Security | SuccessHandler, LogoutSuccessHandler | Logic lấy saved request và return URL |
| JavaScript/TypeScript | window.location.assign/replace/href | Input từ URLSearchParams, router hoặc DOM |
| Node/Express | res.redirect | Middleware/allowlist và custom redirect service |
| Python Flask/Django | redirect(...) và response Location | Framework URL resolver, request parameter, route IDs |
| Template/HTML | href/meta refresh từ dữ liệu | Context encoding và browser navigation |
| OAuth/OIDC | redirect_uri handling | Đúng spec/client registration và thư viện IdP |

Không gọi **mọi ResponseEntity.location(...)** là sink nguy hiểm nếu Location là hằng hoặc do server tạo từ route được duyệt. Đồng thời, một wrapper có tên **safeRedirect** không tự được coi là sanitizer nếu implementation vẫn chấp nhận URL tùy ý.

### 18.2. Kiểm thử rule

Trong **repository lab** có file rule và mã ví dụ:

~~~bash
semgrep scan --config security/semgrep/redirect-review.yml .
semgrep scan --config security/semgrep/redirect-review.yml \
  --json --output semgrep-redirect.json .
~~~

Đường dẫn rule là **giả định**, không phải tệp được tạo trong nhiệm vụ viết bài này. Với CI cần **pin phiên bản engine/ruleset**, kiểm tra file skipped, lỗi parsing và số lượng module được scan. Không dùng số alert ít đi làm bằng chứng an toàn nếu rule bị tắt hoặc scope giảm.

## 19. CodeQL: xem đường dữ liệu và điều kiện kiểm soát

CodeQL có thể sử dụng **dataflow/taint tracking** để phát hiện nơi dữ liệu từ request, header hoặc một API cụ thể đi đến sink điều hướng. Trong Java/Spring hoặc JavaScript, truy vấn và khả năng model hóa phụ thuộc query pack, library models, build scope và phiên bản đang dùng.

Quy trình đọc finding:

1. Xác minh **source**: next/returnUrl/Host/client state thực sự có thể bị người gọi ảnh hưởng?
2. Lần **propagation**: controller → service → redirect helper / success handler / template.
3. Xác định **sink cụ thể**: argument của sendRedirect, RedirectView, Location header hoặc browser location.
4. Mở **guard**: route ID mapping, exact-origin allowlist, lưu state phía server hay chỉ startsWith?
5. Kiểm tra **reachability**: route có chạy trong bản build/role/session đang thử không?
6. Đối chiếu DAST trong lab: request có khiến Location/browser chuyển tới origin ngoài chính sách không?
7. Ghi **TP, FP, needs verification hoặc coverage gap** cùng bằng chứng, không suy luận chỉ từ severity của rule.

Không khẳng định mọi query pack CodeQL đều phát hiện tất cả kiểu client-side redirect, HTTP Host poisoning hay SAML/OIDC flows. Nếu framework tùy chỉnh, có thể cần **model source/sink** và regression fixture riêng. Một trace CodeQL có giá trị nhưng không tự chứng minh exploit thành công khi ứng dụng chạy.

## 20. Trường hợp khó: sai khác giữa proxy, backend và browser

Một giá trị có thể được kiểm tra ở **gateway**, chuẩn hóa ở **backend** rồi được browser phân giải theo cách khác. Điều này đòi hỏi xác minh **ba bề mặt**:

| Tầng | Cần quan sát | Nguy cơ diễn giải sai |
| --- | --- | --- |
| **Gateway/proxy** | Request ban đầu, Host/Forwarded, rewrite, policy | Tin rằng value đã được sanitize khi backend nhận dạng khác |
| **Ứng dụng** | Request được parse, dữ liệu đã decode, logic allowlist, response Location | Không thấy chỗ wrapper thay đổi giá trị |
| **Browser/client** | URL cuối, scheme/host/port, redirect chain, history | Nhầm chuỗi trong header với đích thực sự đã mở |

**Double decoding** và khác biệt parser có thể gây bất nhất; chúng không tự là bằng chứng khai thác. Nên dựng các fixture có biến thể URL đã được review, giữ host ngoài scope bị chặn ở network và phân tích log/correlation ID. Không phóng to thành fuzzing không giới hạn trên môi trường có người dùng thật.

### 20.1. Các lớp giảm thiểu không thay thế validation đích

- **CSP:** có thể kiểm soát một số nguồn tài nguyên hoặc điều hướng trong những ngữ cảnh nhất định, nhưng không nên là giải pháp chính cho redirect sai.
- **SameSite/HttpOnly/Secure cookies:** bảo vệ một số thuộc tính phiên, không tự ngăn ứng dụng redirect tới host khác.
- **Referrer-Policy:** có thể hạn chế dữ liệu referrer được gửi, không làm Location do user kiểm soát trở nên hợp lệ.
- **WAF:** có thể chặn một số mẫu input, nhưng không phải bằng chứng server đã thực thi đúng chính sách destination.
- **Output encoding:** giải quyết XSS theo context, không bảo đảm một URL là đích điều hướng được phép.

**Validation phải dựa trên chính sách đích đến**, không dựa vào một tính năng phòng thủ không liên quan.

## 21. Báo cáo finding và phân loại cảnh báo sai

### 21.1. Mẫu báo cáo đầy đủ

| Trường | Ví dụ thông tin nên lưu |
| --- | --- |
| **Finding** | Đích điều hướng sau login có thể bị chọn ngoài route nội bộ |
| **Build/môi trường** | Staging commit/phiên bản app, thời điểm test |
| **Scope** | /continue hoặc /login, role test, host và receiver lab được phép |
| **Source** | Query parameter **next** |
| **Sink** | Response Location hoặc browser location.assign |
| **Policy expected** | Chỉ route nội bộ, hoặc tập partner được đăng ký |
| **Control case** | next=orders → /orders |
| **Negative case** | Đích receiver lab ngoài allowlist phải bị từ chối |
| **Observed** | Status, Location và origin đã giải quyết, đã che credential |
| **Verified** | Có/không vượt chính sách; nhánh đã chạy hợp lệ không? |
| **Limitations** | Role, MFA, client/browser, parser, route chưa được thử |
| **Risk/impact** | Mức có thể bị lạm dụng theo bối cảnh, không phóng đại |
| **Remediation** | Route ID/server mapping, allowlist chính xác hoặc sửa success handler |
| **Regression** | Positive route và negative external URL, chạy lại sau sửa |
| **Owner/status** | Team chịu trách nhiệm, TP/FP/needs verification |

**Tách ba phát biểu:**

1. **Quan sát:** “HTTP response chứa Location trỏ tới receiver lab.”
2. **Diễn giải:** “Giá trị từ query có khả năng quyết định host đích.”
3. **Kết luận xác minh:** “Endpoint cho phép đích ngoài trái hợp đồng nội bộ ở build, account và client đã thử” — chỉ viết khi có bằng chứng.

### 21.2. Phân loại true positive, false positive và chưa đủ bằng chứng

| Tình huống | Kết luận đúng |
| --- | --- |
| Query next được chấp nhận nhưng server ánh xạ tới /orders | Không phải open redirect theo bằng chứng hiện có |
| Input được đưa vào Location nhưng đã được kiểm soát bằng exact allowed-origin policy | Có thể là false positive của rule pattern; xác minh thêm parsing và policy |
| Redirect tới partner ngoài origin nhưng partner được đăng ký hợp lệ | Không tự là lỗ hổng; xem chính sách và ngữ cảnh |
| Scanner thấy 200 login page do session hết hạn | **Không kiểm chứng được redirect sau login** |
| ZAP báo alert vì Location có chuỗi đáng ngờ, nhưng browser không đi theo/không còn route | Needs verification hoặc FP có chứng cứ tùy nguyên nhân |
| User lab thay next làm browser chuyển tới receiver ngoài allowlist, đúng flow sau login | **Confirmed open redirect** trong phạm vi đã thử |
| Scanner không crawl được redirect path | **Coverage gap/scan failure**, không phải 0 findings đã được xác nhận |

Không gọi một finding là FP chỉ vì **khó tái hiện**. Hãy kiểm tra session, MFA, cache, browser redirect policy, Location, proxy, build và scope. Nếu thiếu quyền thử một nhánh, trạng thái **untested/needs verification** tốt hơn suy đoán.

### 21.3. Đánh giá mức ưu tiên

Không có một severity duy nhất cho mọi open redirect. Xem:

- Đích có thể được chọn **trước hay sau đăng nhập**, và người dùng có bị dẫn qua domain ứng dụng đáng tin?
- Redirect nằm trong **luồng email/reset password/SSO**, link công khai hay công cụ nội bộ?
- Có dữ liệu nhạy cảm nào thực sự xuất hiện trong URL, header hoặc body đi theo redirect không?
- Có lớp kiểm soát/cảnh báo destination ngoài không?
- Tần suất phơi lộ, vai trò bị ảnh hưởng và khả năng bị lạm dụng theo điều kiện thực tế?
- Redirect là chức năng có chủ đích theo hợp đồng hay vi phạm chính sách?

**Không thực hiện phishing thực tế để “chứng minh mức độ nghiêm trọng”.** Một đích lab do nhóm sở hữu và dữ liệu thử là đủ chứng minh quyền điều khiển đích chuyển hướng.

## 22. Xác minh bản sửa và tránh regression

Một bản sửa đạt yêu cầu khi:

1. **Route hợp lệ vẫn hoạt động:** /orders, /profile, partner đã duyệt nếu có.
2. **Đích ngoài không được phép bị chặn hoặc thay bằng default an toàn.**
3. **Mã nguồn không còn dùng tham số URL tự do làm redirect sink**, hoặc có guard đúng chính sách và kiểm thử.
4. **Login/logout/SSO vẫn hoàn thành đúng trạng thái**, không làm mất CSRF/state/nonce và authorization.
5. **Thử với cả HTTP response và browser navigation** nếu ứng dụng có cả server-side và client-side logic.
6. **Proxy và canonicalization** cho kết quả nhất quán ở các môi trường liên quan.
7. **Test negative có bằng chứng**, không chỉ thấy alert biến mất vì endpoint không còn trong scan scope.
8. **Không rò credential/log** khi thu thập bằng chứng, và test account được thu hồi/cleanup.

~~~mermaid
flowchart TD
    A["Open redirect alert / nghi vấn"] --> B["Xác định route và chính sách đích"]
    B --> C["Control + negative test trong lab"]
    C --> D{"Đích vượt chính sách?"}
    D -->|Không| E["Triage FP / needs verification"]
    D -->|Có| F["Fix: mapping/allowlist và guard"]
    F --> G["SAST rule regression"]
    G --> H["DAST response + browser regression"]
    H --> I["Coverage, evidence và đóng finding"]
~~~

## 23. Tích hợp SAST và DAST vào CI/CD

Một chương trình DevSecOps hiệu quả kết hợp **quét tĩnh**, **test tích hợp có đối chứng** và **DAST giới hạn scope**, không phụ thuộc độc nhất vào alert heuristic.

| Giai đoạn | Công việc | Điều kiện pass |
| --- | --- | --- |
| **PR: static analysis** | Semgrep/CodeQL kiểm tra redirect sinks và dữ liệu từ request | Rule hợp lệ, scan hoàn thành; finding mới được triage |
| **PR: unit tests** | Route ID mapping, policy allowlist, URL parsing, redirect status | Hợp lệ được nhận, không hợp lệ bị chặn đúng cách |
| **PR: auth integration** | Login/logout/OIDC/SAML callback của IdP lab | State/PKCE/nonce và đích sau login hợp đồng đúng |
| **Staging: DAST** | ZAP và test client quan sát Location/browser route | Host trong scope, session hợp lệ, không follow host ngoài |
| **Reporting** | SARIF/JSON, evidence, role và coverage | Không có secret; phân biệt TP/FP/scan failure |
| **Release gate** | Chặn theo policy khi có regression confirmed | Không đánh đồng 0 finding với scanner không chạy |

Ví dụ chính sách dạng **sơ đồ logic**, không phải file CI/ZAP có thể thực thi trực tiếp:

~~~yaml
open_redirect_checks:
  preflight:
    - verify_approved_staging_target
    - verify_lab_receiver_and_no_external_follow
    - verify_test_identity_if_login_required
  sast:
    - scan_redirect_sources_and_sinks
    - check_scan_health_and_coverage
  integration:
    - verify_internal_route_ids
    - verify_partner_allowlist_if_any
    - reject_unapproved_external_destination
    - verify_login_redirect_state
  dast:
    - inspect_location_without_following
    - run_browser_check_only_within_approved_hosts
    - collect_redacted_evidence
  gate:
    - fail_on_confirmed_policy_violation
    - fail_on_incomplete_required_checks
    - route_heuristic_alerts_to_triage
~~~

**Chính sách được mô tả bằng YAML không tự thực thi**: phải cấu hình allowlist tại CI runner, browser/ZAP, gateway và test harness. Không để runner có khả năng tự động theo Location ra Internet chỉ vì app staging trả redirect lạ. Bắt buộc ghi nhận **tool version, rulepack, build commit, account/role, số route đã thử và skipped cases**.

## 24. Bài thực hành: xác minh đích điều hướng trong lab

### 24.1. Bối cảnh

Một ứng dụng lab do nhóm sở hữu có các route:

~~~text
GET /continue?page=orders
GET /continue?page=profile
GET /continue?page=home
GET /login?next=/orders
GET /partner?partnerId=docs
~~~

**Hợp đồng giả định:**

- **/continue** chỉ dùng route ID để tới path nội bộ.
- **/login** chỉ trở lại các route trong ứng dụng sau khi xác thực hợp lệ.
- **/partner** chỉ đi đến đích đã đăng ký bằng partnerId.
- **receiver.lab.example.test** được nhóm sở hữu và chỉ dùng làm đích thử vô hại, **không có form login/thu thập thông tin**.
- Không có email, thanh toán hoặc người dùng thật.

### 24.2. Các bước thực hiện

1. **Lập inventory:** phương thức, route, input, nguồn, sink, policy đích, yêu cầu đăng nhập và owner.
2. **Vẽ source-to-sink:** lần từ **page/next/partnerId** qua controller/service tới Location hoặc JavaScript navigation.
3. **Chạy control:** quan sát /continue?page=orders trả Location trong ứng dụng bằng curl hoặc test client không follow.
4. **Chạy negative:** dùng một URL receiver được phép ở tham số lẽ ra chỉ nhận route ID; ghi lại response đầu và origin.
5. **Thử nhánh login:** bằng tài khoản và MFA test nếu được phê duyệt, xác minh sau login đúng identity rồi mới xem redirect; không chủ động quét IdP.
6. **Kiểm thử client-side:** mở SPA trong browser lab, xác nhận không có JavaScript đưa người dùng tới host ngoài policy.
7. **Sửa code:** thay raw URL bằng route ID mapping; nếu có partner ngoài, dùng bảng đối tác được quản lý phía server.
8. **Viết regression tests:** ít nhất hai positive, ba negative; ghi expected/observed destination.
9. **Chạy SAST:** kiểm tra Semgrep/CodeQL theo stack, ghi chỗ rule bỏ sót như custom redirect wrapper.
10. **Tổng hợp:** phân loại TP/FP/needs verification, mức tác động và coverage; redact toàn bộ session/token.

### 24.3. Bảng nghiệm thu

| Tiêu chí | Bằng chứng cần có |
| --- | --- |
| Scope hợp lệ | Host app/receiver, role, mục tiêu và quyền kiểm thử |
| Mô hình ranh giới | Sơ đồ input → guard → redirect sink |
| HTTP evidence | Request, status, Location nguyên bản đã làm sạch |
| Browser evidence | Origin cuối nếu test browser được phép |
| Có đối chứng | Route ID hợp lệ và input đích ngoài |
| Chính sách chính xác | Định nghĩa route/partner nào thực sự được phép |
| Bản sửa | Route mapping hoặc destination validation phù hợp |
| Regression | Positive/negative tests và build version |
| SAST/DAST | Rule/query, findings, giới hạn scope và scan health |
| An toàn | Không phishing, không tiết lộ token, không follow host ngoài |

## 25. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu chính xác |
| --- | --- |
| “Mọi 302 tới domain khác đều là lỗ hổng.” | Redirect tới domain ngoài có thể là chức năng hợp lệ được phê duyệt. |
| “Chỉ cho URL bắt đầu bằng / là an toàn.” | Dạng network-path **//host** có thể đổi origin; parser/encoding còn phức tạp. |
| “startsWith(domain tốt) tương đương allowlist origin.” | So prefix chuỗi khác với kiểm tra scheme, host và port sau parsing chuẩn. |
| “Không có Location thì không có open redirect.” | Điều hướng có thể xảy ra bằng JavaScript, router hoặc meta refresh. |
| “Đã login hợp lệ nghĩa returnUrl nào cũng an toàn.” | MFA/SSO không thay thế validation đích hoặc authorization. |
| “OAuth state/PKCE sửa được mọi redirect_uri lỗi.” | Chúng có vai trò khác; callback validation vẫn cần đúng. |
| “Có redirect là token/cookie tự bị gửi ra ngoài.” | Phải chứng minh dữ liệu nào thực sự bị chuyển đi theo client/flow. |
| “Có Host header nghĩa host poisoning đã được xác nhận.” | Phải thấy tác động đến URL/decision nhạy cảm vượt chính sách. |
| “Rule Semgrep báo sendRedirect là chắc chắn có lỗ hổng.” | Có thể là redirect hằng hoặc đã qua allowlist; cần review path. |
| “ZAP 0 alerts nghĩa mọi redirect đã được kiểm thử.” | Có thể thiếu auth, SPA navigation, route hoặc rule; đo coverage thực. |

## 26. Câu hỏi tự đánh giá

**Câu 1.** Nếu **GET /continue?page=orders** trả Location: /orders, đó có phải open redirect?

**Câu 2.** Vì sao chấp nhận mọi URL bắt đầu bằng dấu slash chưa đủ để bảo đảm cùng origin?

**Câu 3.** Một trang login chỉ trả HTTP 200 và script **window.location.assign(next)**. Tại sao DAST chỉ xem header Location có thể bỏ sót lỗi?

**Câu 4.** Một ứng dụng redirect tới trang đối tác đã đăng ký qua partnerId. Đó có mặc nhiên là lỗ hổng?

**Câu 5.** Vì sao **state**, **nonce** và **PKCE** không thay thế kiểm tra redirect_uri ở OAuth/OIDC?

**Câu 6.** Sau khi đổi Host trong request lab, server đưa host đó vào email reset link giả. Cần kết luận gì và chưa kết luận gì?

**Câu 7.** Khi test 307/308, cần lưu ý gì về HTTP method và body?

**Câu 8.** Một finding SAST thấy request parameter đi tới **sendRedirect** qua wrapper có tên safeRedirect. Có thể coi wrapper là sanitizer theo tên không?

**Câu 9.** ZAP không phát hiện vấn đề vì account test chưa hoàn tất MFA và endpoint sau login chưa được thực thi. Kết luận ra sao?

**Câu 10.** Một test client tự theo redirect sang host ngoài scope. Thiết kế an toàn hơn là gì?

**Câu 11.** Vì sao **Location trỏ tới host lab** là bằng chứng điều khiển đích nhưng chưa phải bằng chứng bị chiếm tài khoản?

**Câu 12.** Giải pháp nào thường đơn giản và đáng tin hơn cho màn hình “trở về sau đăng nhập”: URL do client nhập hay server route ID?

### Gợi ý đáp án

1. Không. Đó là điều hướng nội bộ phù hợp nếu route được phép; cần xem input có thể chọn đích ngoài không.
2. Network-path reference bắt đầu bằng hai slash có thể thay đổi authority/host; còn encoding và parser mismatch cần được xử lý.
3. Script chạy trong browser có thể đổi location dù server không trả 3xx; cần browser test/SAST JavaScript.
4. Không. Đích ngoài được đăng ký có thể là chức năng theo hợp đồng; xác minh registry và kiểm soát quyền.
5. Các cơ chế đó ràng buộc/bảo vệ các phần khác của flow; redirect_uri vẫn phải theo danh sách/chính sách URI được đăng ký.
6. Có dấu hiệu **host header manipulation / link generation sai origin** trong lab; chưa được kết luận có lộ token thật hoặc tấn công thành công trên production.
7. Các status này giữ method/body theo HTTP semantics; client có thể chuyển tiếp dữ liệu request, nên cần kiểm soát origin và chỉ test lab.
8. Không. Phải mở implementation để xem wrapper có validation đúng origin/route theo policy không.
9. Ghi **untested/coverage gap**, không gọi không có alert là an toàn.
10. Dùng **allow_redirects=False**, xem Location nguyên bản, kiểm tra origin trước khi browser/client follow, chặn egress ngoài allowlist.
11. Nó chứng minh khả năng điều khiển đích ở điều kiện thử, không tự chứng minh người dùng nhập thông tin hay dữ liệu nhạy cảm đã bị lấy.
12. Route ID do server ánh xạ tới đường dẫn cố định; hạn chế quyền chọn hostname/scheme và đơn giản hóa regression.

**Ghi nhớ:** để kiểm thử **chuyển hướng mở và thao túng đích điều hướng**, hãy xác định **source → quyết định đích → redirect/navigation sink → origin cuối cùng**, so sánh với **chính sách được phép** và kiểm chứng bằng request có đối chứng trong lab. Ưu tiên **route mapping phía server hoặc allowlist origin chính xác**, không dựa vào tên biến, prefix chuỗi hay status 3xx đơn thuần. Kết hợp **Semgrep/CodeQL** với **ZAP và browser test được giới hạn**, ghi rõ TP/FP, phạm vi, mức tác động và những nhánh chưa kiểm thử trước khi đưa kết quả vào CI/CD.
