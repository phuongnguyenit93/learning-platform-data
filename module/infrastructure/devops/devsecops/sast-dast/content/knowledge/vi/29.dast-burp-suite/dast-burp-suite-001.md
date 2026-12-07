# Cấu hình proxy và chứng thư trong trình duyệt kiểm thử riêng

## 1. Vì sao kiểm thử DAST cần một trình duyệt riêng?

Khi kiểm thử bảo mật web với **Burp Suite**, người kiểm thử muốn quan sát chính xác request/response giữa một trình duyệt và ứng dụng đang chạy: cookie phiên, header, redirect, JSON API, HTML, CSRF token và thay đổi state. Để làm được điều này, Burp thường đóng vai trò **intercepting HTTP(S) proxy**: browser gửi traffic tới một **proxy listener** do Burp quản lý, Burp chuyển tiếp kết nối tới target và có thể ghi **HTTP history** hoặc cho phép người kiểm thử tạm giữ/chỉnh một request trong phạm vi được cấp phép.

Với **HTTPS**, traffic cần bảo vệ bằng TLS; muốn xem nội dung HTTP trong proxy, trình duyệt thử nghiệm phải **tin tưởng chứng thư CA do Burp tạo** trong một phạm vi được kiểm soát. Nếu nhập CA vào browser chính hoặc kho tin cậy toàn hệ thống một cách tùy tiện, người dùng vô tình mở rộng quyền của một CA có khả năng chứng thực các kết nối mà proxy kiểm thử trung gian có thể đọc. Một **browser profile riêng, chỉ dùng cho kiểm thử**, giảm rủi ro lẫn dữ liệu, cookie và trust settings với trình duyệt cá nhân.

Trong chương **DAST với Burp Suite** của mô-đun **DEVSECOPS_SAST_DAST**, bài này tập trung vào **thiết lập Burp Proxy, trình duyệt test riêng và kiểm tra chuỗi tin cậy TLS**. Điều đó hỗ trợ mục tiêu lớn hơn của mô-đun: phân biệt **SAST** (Semgrep, CodeQL đọc code) với **DAST** (Burp, OWASP ZAP quan sát ứng dụng chạy), xác minh findings và đưa bằng chứng phù hợp vào CI/CD. Bài **không yêu cầu tấn công, brute force, khai thác lỗ hổng hoặc kiểm thử host ngoài phạm vi**.

**Kết quả cần đạt:** sau khi cấu hình, một request HTTP và một request HTTPS **tới staging được cấp phép** xuất hiện trong Burp HTTP history với đúng host/method/status; phiên test vẫn được TLS-verified theo **CA chỉ tin trong môi trường test**, và profile có thể được đóng/dọn sạch mà không ảnh hưởng browser dùng hằng ngày.

## 2. Mục tiêu học tập và ranh giới bài

Sau bài học, người đọc có thể:

1. Giải thích đường browser → Burp proxy → ứng dụng staging, phân biệt request interception với passive observation.
2. Kiểm tra **proxy listener** chạy trên loopback, host/port, và cách browser trỏ tới listener.
3. Biết khi nào dùng **Burp's browser** tích hợp và khi nào cần **Firefox profile riêng** hay một browser test khác.
4. Giải thích **HTTP CONNECT, TLS handshake, leaf certificate, Burp CA, trust store** mà không nhầm chúng với certificate thật của ứng dụng.
5. Thiết lập CA test theo nguyên tắc tối thiểu; không vô hiệu hóa TLS verification hoặc cài CA rộng hơn mức cần thiết.
6. Đọc và kiểm chứng traffic trong **Proxy → HTTP history**, cấu hình Intercept và Target scope.
7. Xử lý các tình huống: HTTP có nhưng HTTPS không, local proxy không kết nối, browser bypass, HSTS, HTTP/3, WebSocket, mTLS và certificate pinning.
8. Phân biệt lỗi cấu hình proxy/TLS với lỗi ứng dụng và với cảnh báo security thực sự.
9. Giữ **session, token, HAR, Burp project files** an toàn; thu hồi trust và xóa profile sau lab.
10. Tạo **positive/negative controls**, ghi evidence và nối kết quả DAST với Semgrep/CodeQL, OWASP ZAP và security gates ở CI/CD.

**Phạm vi:** đây là bài về **cấu hình và xác minh hạ tầng quan sát**. Các kỹ thuật như Scanner, Intruder, active testing, thay đổi request có side effect và truy cập chéo tenant chỉ được nhắc để hiểu giới hạn và cần phê duyệt riêng. Tên menu có thể thay theo **Burp Suite Community/Professional phiên bản hiện có**; mọi thao tác phải được xác minh trên bản cụ thể.

## 3. Phân biệt proxy thông thường, intercepting proxy và CA thử nghiệm

| Thành phần | Vai trò | Không nên hiểu nhầm |
|---|---|---|
| **Browser test** | Phát sinh request của một user/session thử nghiệm | Không được dùng browser cá nhân đăng nhập tài khoản thật |
| **HTTP proxy listener** | Nhận traffic browser và chuyển tiếp tới target | Không là endpoint đích của ứng dụng |
| **Burp Proxy** | Ghi history, có thể chặn/sửa requests theo thao tác có quyền | Việc bật Intercept không tự chứng minh lỗ hổng |
| **Burp CA certificate** | CA thử nghiệm để browser xác minh leaf cert mà Burp trình bày khi intercept HTTPS | Không phải public CA mà production sử dụng |
| **CA private key** | Bí mật liên quan khả năng ký chứng thư | Tuyệt đối không export/chia sẻ chỉ để cấu hình browser |
| **Target server certificate** | Chứng thư thật của ứng dụng, được Burp kiểm tra ở kết nối upstream | Không phải chứng thư browser luôn thấy khi intercept |
| **Browser trust store** | Nơi browser xác định CA nào được tin | Không phải mọi browser dùng cùng kho tin cậy |
| **Burp HTTP history** | Tập messages đã đi qua công cụ | Không phải inventory mọi endpoint tồn tại |

Một CA thử nghiệm được tạo/giữ trong **Burp project/installation context** theo cách sản phẩm quản lý. Khi browser tin CA này, browser có thể chấp nhận chứng thư do Burp tạo cho host test. **Điều kiện tin tưởng là nền tảng của việc đọc HTTPS traffic**, nên phải giới hạn **máy, profile, tài khoản và vòng đời**.

## 4. Kiến trúc luồng HTTPS qua Burp

```mermaid
sequenceDiagram
    autonumber
    participant B as Test Browser
    participant P as Burp Proxy (127.0.0.1:8080)
    participant S as HTTPS Staging Application
    B->>P: CONNECT staging.example.test:443
    P->>S: TLS connection đến server thật
    S-->>P: Server certificate/chain
    P->>B: TLS certificate cho host được Burp CA ký
    B->>B: Verify chain qua Burp CA trong test trust store
    B->>P: GET /api/profile qua TLS với Burp
    P->>P: Lưu thông điệp HTTP vào History
    P->>S: Forward HTTPS request qua TLS upstream
    S-->>P: HTTPS response
    P-->>B: Response tới test browser
```

**Đây là sơ đồ khái niệm của TLS interception**; thứ tự chi tiết của handshake, tunnel hoặc HTTP/2 representation thay đổi theo phiên bản/giao thức. Về bản chất có **hai liên kết bảo mật**: browser ↔ Burp và Burp ↔ server. Burp có thể đọc plaintext **ở giữa hai liên kết**. Nếu server certificate upstream có lỗi hoặc browser không tin Burp CA, phải điều tra **đúng phía** phát sinh lỗi.

### 4.1. Khác gì so với chạy browser không qua Burp?

Không có proxy, browser xác minh certificate của server hoặc edge trực tiếp. Khi traffic được intercept bởi Burp, browser có thể thấy **leaf certificate được ký bởi Burp CA**, còn Burp quan sát và kết nối upstream với target. Điều đó **không đồng nghĩa HTTPS bị “tắt”**: các liên kết vẫn dùng TLS nhưng **điểm kết thúc và hệ thống tin cậy đã thay đổi trong lab**.

### 4.2. Proxy phải nằm trong trust boundary có kiểm soát

Một Burp listener bind vào `0.0.0.0` hoặc IP mạng có thể nhận traffic của thiết bị khác nếu firewall cho phép. Với bài học chạy browser và Burp trên cùng máy, ưu tiên listener **loopback `127.0.0.1`**; chỉ mở network interface ngoài khi có thiết kế kiểm thử, hạn chế IP và phê duyệt rõ.

## 5. Quy tắc an toàn trước khi mở Burp

**Chỉ thực hiện** khi đã có phạm vi kiểm thử bằng văn bản hoặc quyền quản trị target, ví dụ:

| Ràng buộc | Ví dụ trong lab | Lý do |
|---|---|---|
| Target origin | `https://staging.example.test` | Không thu traffic production/third-party ngoài scope |
| Đường được phép | `/health`, `/login`, `/api/profile` | Tránh endpoint destructive |
| Actor | `alice-blue`, `carol-red` (tổng hợp) | Không dùng session thật |
| Environment | Staging cô lập, build digest đã biết | Có thể reset fixtures |
| Operation | Quan sát HTTP(S) và dùng request GET an toàn | Không bật active scanner tự ý |
| Thời gian/budget | Phiên ngắn, request rate có giới hạn | Không ảnh hưởng availability |
| Dữ liệu | Synthetic markers, token chỉ dùng test | Ngăn rò PII/secret |
| Lưu trữ | Local encrypted workspace hoặc approved vault | Burp project chứa raw messages |

**Kể cả khi chỉ “xem traffic”**, đăng nhập và duyệt ứng dụng vẫn gửi requests có thể làm thay đổi state. Không khẳng định một trình duyệt gắn proxy là hoàn toàn read-only. Tránh sử dụng dịch vụ công cộng hoặc tài khoản người thật để học.

## 6. Trạng thái đầu vào tối thiểu cần xác minh

Trước khi cấu hình:

1. **Burp Suite** đã được cài trong môi trường test có quyền, version/edition được ghi.
2. **Máy và trình duyệt thử nghiệm riêng** không chứa cookies, extensions hoặc saved passwords cá nhân.
3. **Target staging** được cấu hình HTTPS, có test endpoint an toàn và đang chạy đúng artifact.
4. **Proxy listener host/port** chưa bị service khác chiếm, không được mở public.
5. **Browser test proxy configuration** có thể chỉnh độc lập; browser chính không bị thay.
6. **CA trust** được giới hạn vào profile/truststore test khi làm bằng tay.
7. **Quy trình cleanup** được biết: profile isolation, token expiry, project files, cert trust removal.

Nếu thiếu điều kiện nào, ghi **BLOCKED** cho bài lab thay vì tùy tiện truy cập một website bất kỳ và ghi đó là kết quả đã đạt.

## 7. Hai cách cấu hình hợp lệ: Burp's browser hoặc browser bên ngoài

| Cách | Phù hợp | Ưu điểm | Lưu ý |
|---|---|---|---|
| **Burp's browser** tích hợp | Lần học đầu hoặc kiểm thử thường ngày được phê duyệt | Burp thiết lập proxy/trust cho browser do công cụ quản lý, ít thay đổi hệ thống | Vẫn cần giữ session/project riêng, biết nơi dữ liệu lưu |
| **Firefox profile riêng** | Cần tái hiện hành vi Firefox và kiểm soát CA theo profile | Có kho CA riêng theo mô hình Firefox và proxy settings riêng | Tạo profile mới, import CA chỉ vào profile đó |
| **Chrome/Edge test instance** | Cần so behavior Chromium hoặc ứng dụng yêu cầu browser cụ thể | Tái hiện trải nghiệm mục tiêu | Trust store có thể phụ thuộc OS, khó cô lập CA bằng browser profile đơn thuần |
| **API client riêng** | Test API không cần UI | Reproducible requests và assertions | Proxy và CA phải cấu hình riêng cho client/runtime |

**Ưu tiên Burp's browser nếu môi trường hỗ trợ**: đây là đường ít thao tác và giảm nguy cơ cài nhầm CA vào browser chính. Khi muốn kiểm thử Firefox, vẫn có thể tạo **Firefox profile độc lập** thay vì thay browser người dùng.

### 7.1. Community và Professional không giống nhau

**Burp Suite Community Edition** cung cấp các khả năng thủ công như Proxy và Repeater theo phạm vi edition; **Burp Suite Professional** bổ sung các khả năng chuyên biệt như scanner tự động theo license/version. Cấu hình proxy và browser test của bài **không đòi mua Professional**. Không viết CI job giả định Community có đầy đủ khả năng tự động của sản phẩm/lựa chọn khác.

## 8. Khởi động Burp và chọn project riêng cho buổi test

Một số bản Burp có lựa chọn **temporary project** và các kiểu project lưu trên đĩa, kèm cách giữ cấu hình ở project hoặc mặc định. Trong lab:

1. Khởi chạy Burp đúng bản đã được cấp quyền.
2. Chọn **temporary project** nếu không cần lưu raw traffic sau phiên học; nếu phải giữ evidence, dùng project file trong nơi lưu trữ được bảo vệ.
3. Chọn defaults phù hợp hoặc load **cấu hình test đã được duyệt**, tránh import config mơ hồ có active-scan settings.
4. Kiểm trong khu vực **Proxy** rằng listener đang hoạt động và gắn địa chỉ loopback.
5. Xác minh **Proxy → Intercept** ở chế độ không giữ request khi bắt đầu quan sát đơn giản, thường là **Intercept off**.
6. Ghi version, project ID nội bộ, thời điểm và target trước khi mở browser.

**Burp project không phải file nhật ký vô hại.** Nó có thể lưu URLs, request/response bodies, cookie và authentication data. Không thêm vào repository Git, không gửi qua email công khai và không lưu plaintext trong folder backup chung.

## 9. Tìm Proxy listener và kiểm địa chỉ loopback

Tên mục có thể là **Proxy settings** hoặc vùng listener trong thiết lập tùy version. Các giá trị ví dụ:

```text
Proxy listener
  Bind address: 127.0.0.1
  Bind port:    8080
  Running:      true
  TLS:          Burp-managed interception
```

**Đây là cấu hình minh họa**, không phải ảnh chụp giao diện hoặc kết quả đo thật. Cần xác nhận listener chính xác trong Burp:

- `127.0.0.1` chỉ nhận kết nối từ môi trường loopback của cùng máy/network namespace.
- Port `8080` thường được dùng trong ví dụ; nếu đã bị chiếm, chọn port khác và cập nhật browser tương ứng.
- Không chuyển listener sang public bind chỉ vì test browser không kết nối — nguyên nhân có thể là proxy address hoặc cấu hình browser.
- Nếu Burp chạy trong VM/container, `127.0.0.1` của browser và Burp có thể **không là cùng network namespace**; phải dùng kiến trúc mạng test có quyền và firewall thích hợp.

### 9.1. Proxy listener khác Burp API/service port

Listener nhận HTTP(S) proxy traffic. Không nhầm nó với một API control endpoint, plugin service hoặc ứng dụng đang test. Một số môi trường CI hoặc proxy chain sử dụng nhiều cổng; giữ **network diagram** để tránh vô tình gửi credential test đến sai process.

## 10. Bật/tắt Intercept: quan sát khác chỉnh sửa

Burp Proxy có thể **tạm giữ request** để người kiểm thử đọc/chỉnh/forward hoặc drop, nhưng khi học cách cấu hình ban đầu nên **để Intercept off**. Lý do:

- Browser vẫn gửi requests và Burp vẫn có thể ghi **HTTP history**.
- Không làm trang đứng ở trạng thái chờ do một request bị giữ.
- Tránh vô tình thay payload ở endpoint thay state.
- Dễ phân biệt lỗi TLS/proxy với lỗi do người dùng chưa forward.

Khi đã xác minh đường proxy và có **permission** cho một thao tác cụ thể, mới bật Intercept nếu nhiệm vụ thật sự yêu cầu. Không dùng nút **Drop** hoặc sửa cookie/session trong phiên thực tế không có kế hoạch reset. Tên nút và vị trí có thể thay đổi theo Burp version.

### 10.1. Kiểm tra HTTP history ngay cả khi Intercept off

Chế độ **Intercept off** không phải “Burp bị tắt”. Mục tiêu kiểm chứng là **trình duyệt load trang bình thường** và raw request/response hiện trong history. Nếu browser vẫn hoạt động nhưng history hoàn toàn trống, cần kiểm **browser proxy settings/bypass/cache**, không kết luận mọi kết nối tự động đi qua Burp.

## 11. Mở Burp's browser: đường khuyến nghị cho lab

Trên những phiên bản có tích hợp, có thể mở **Burp's browser** từ khu vực Proxy (ví dụ nút **Open browser**) hoặc chức năng browser được hỗ trợ:

1. Chọn Burp project đúng môi trường test.
2. Đảm bảo listener hoạt động ở địa chỉ loopback và port xác định.
3. Mở browser do Burp quản lý, không sử dụng cửa sổ browser chính.
4. Mở **một URL trong scope** như `https://staging.example.test/health`.
5. Xác minh browser không báo lỗi TLS và có response đúng.
6. Kiểm **Proxy → HTTP history** để thấy host, method, status của request.
7. Tạm đóng browser, mở lại theo workflow hỗ trợ và kiểm session handling.

**Đặc điểm quan trọng:** browser tích hợp thường đã được cấu hình để hoạt động cùng Burp về proxy và CA, nên **không cần tự import Burp CA vào browser ngoài** chỉ để quan sát traffic từ browser này. Tuy nhiên, quyền lưu session, cookie policy, extension support và hành vi riêng tư vẫn cần xem theo Burp version/config.

### 11.1. Không chuyển từ browser tích hợp sang browser cá nhân giữa chừng

Nếu một request xuất hiện trong Burp's browser nhưng request tương tự không xuất hiện từ browser chính, điều này thường cho thấy **hai browser có proxy settings khác nhau**. Không cố sửa bằng cách cài CA toàn máy hoặc tắt TLS trên browser chính; thay vào đó dùng profile test hoặc xác minh client proxy có thực sự được thiết lập.

## 12. Tạo một Firefox profile mới để cấu hình thủ công

Khi có yêu cầu kiểm thử trên Firefox, nên tạo một profile riêng như `burp-lab-profile`, **không thay profile hằng ngày**. Có thể dùng trình quản lý profiles chính thức của Firefox theo phiên bản cài đặt (ví dụ `about:profiles` trong những bản hỗ trợ):

1. Tạo profile mới không import bookmarks, cookies, saved passwords hoặc extensions cá nhân.
2. Mở một cửa sổ Firefox dùng **đúng profile test**; xác nhận không đang vào tài khoản cá nhân.
3. Tắt sync cho profile test nếu nó có thể đẩy lịch sử/credentials lên tài khoản cá nhân.
4. Cấu hình proxy **trong Firefox test profile** tới Burp listener.
5. Chỉ import Burp CA vào certificate store của **profile test** sau khi xác nhận nguồn CA.
6. Không chỉnh Firefox chính hoặc bật trust rộng ở hệ điều hành khi không cần.

### 12.1. Vì sao Firefox là lựa chọn tốt để luyện cấu hình CA riêng?

Firefox hỗ trợ cơ chế quản lý certificates/trust riêng theo profile trong nhiều môi trường; người kiểm thử có thể cô lập test CA tốt hơn so với browser phụ thuộc OS root store. Tuy nhiên, **enterprise policies** có thể khiến Firefox đọc hệ thống certificates hoặc đặt trust theo chính sách. Trước lab, xác minh chính sách của máy; không mặc định mỗi profile độc lập tuyệt đối về mọi trust setting.

## 13. Cấu hình manual HTTP proxy trong Firefox profile test

Trên những bản Firefox có vùng **Settings → Network Settings → Settings**, chọn **Manual proxy configuration**:

```text
Manual proxy configuration:
  HTTP Proxy:   127.0.0.1
  Port:         8080
  HTTPS Proxy:  127.0.0.1
  Port:         8080
  SOCKS:        [not used]
  No proxy for: [review carefully]
```

Một số bản giao diện có lựa chọn **use this proxy for HTTPS** hoặc dùng cùng proxy cho các protocols. Thao tác cụ thể phải kiểm theo Firefox version, nhưng nguyên tắc bất biến: **HTTP và HTTPS traffic trong scope phải đi tới listener Burp**, và **host cần test không xuất hiện trong danh sách bypass**.

### 13.1. Không nhập `https://127.0.0.1:8080` nếu listener là HTTP proxy thường

Địa chỉ proxy thường được cấu hình theo **host và port**, không phải URL của target. `HTTPS website` vẫn có thể đi qua **HTTP proxy** bằng phương thức CONNECT rồi thiết lập TLS trong tunnel. Nhầm **scheme của proxy** với **scheme của target** có thể dẫn tới browser không kết nối.

### 13.2. Proxy bypass cho loopback và local domain

Firefox/Chromium/OS có thể có bypass rules cho `localhost` hoặc addresses trong mạng nội bộ. Nếu target của lab cũng là `localhost`, việc nó **không xuất hiện ở HTTP history** có thể do bypass, không phải Burp lỗi. Chỉ chỉnh bypass trong **test profile** theo quyền; không xóa bảo vệ toàn hệ thống.

## 14. Positive control đầu tiên: HTTP trước khi xử lý CA

Để tách lỗi proxy khỏi lỗi TLS, kiểm một **HTTP endpoint thử nghiệm thuộc sở hữu nhóm** nếu lab có sẵn (không gửi credential qua HTTP). Ví dụ:

```http
GET /health HTTP/1.1
Host: lab-http.example.test
Accept: text/plain

HTTP/1.1 200 OK
Content-Type: text/plain

synthetic-ok
```

**Đây là exchange minh họa, không phải kết quả thực.** Nếu request xuất hiện trong Burp HTTP history và browser hiện nội dung, network proxy cơ bản đã hoạt động. Nếu không, kiểm **listener, browser proxy settings, PAC/bypass, firewall, hostname và cache** trước khi động tới CA/TLS.

### 14.1. Không tạo endpoint HTTP trên production để thử

Nếu staging chỉ hỗ trợ HTTPS, có thể dùng **HTTPS test route** và phân tích lần lượt lỗi proxy/TLS. Không hạ cấp production HTTPS xuống HTTP chỉ để debug. Không gửi token hoặc form đăng nhập qua HTTP trong lab.

## 15. HTTP CONNECT: browser nói gì với proxy cho một URL HTTPS?

Với HTTP proxy thông thường, browser có thể mở tunnel tới `staging.example.test:443` bằng:

```http
CONNECT staging.example.test:443 HTTP/1.1
Host: staging.example.test:443
Proxy-Connection: keep-alive
```

Sau đó có thể có:

```http
HTTP/1.1 200 Connection Established
```

**Hai khối này chỉ mô tả một dạng trao đổi CONNECT phổ biến**, không phải request API cuối cùng. Burp có thể chuyển tiếp traffic và thực hiện **TLS interception** để người kiểm thử xem HTTP messages như `GET /api/profile`. Tùy cấu hình và protocol negotiation, History có thể chủ yếu hiển thị **request bên trong HTTPS** chứ không nhất thiết là mọi dòng CONNECT thô.

### 15.1. Đừng nhầm status `200 Connection Established` với response của API

`200` của CONNECT chỉ là **proxy tunnel thành lập**. Muốn xác nhận API được quan sát, phải thấy **URL/path HTTP bên trong, status thực của `GET` và response body mong đợi**. Nếu CONNECT thành công nhưng browser báo chứng chỉ không tin cậy, lỗi nằm ở **TLS trust** tiếp theo, không phải thiếu listener.

## 16. Chứng thư CA của Burp và thứ browser thực sự xác minh

Một chuỗi kiểm chứng TLS cần các khái niệm:

- **CA (Certificate Authority):** thực thể dùng private key ký chứng thư.
- **Root CA certificate:** chứng thư tự ký/được tin theo trust store, chứa public key dùng để xác minh chuỗi.
- **Leaf/server certificate:** chứng thư cho tên host như `staging.example.test` mà browser thấy ở kết nối TLS.
- **SAN (Subject Alternative Name):** danh sách hostnames/IP identities hợp lệ của certificate.
- **Private key:** bí mật của CA/server, không được chia sẻ qua kênh test không kiểm soát.
- **Trust store:** tập CA certificate được browser hoặc runtime tin để kiểm chứng chuỗi.

Khi **Burp intercept HTTPS**, browser có thể được trình bày leaf certificate do **Burp CA ký**. Nếu browser profile test không tin Burp CA, nó sẽ báo **certificate authority unknown** hoặc một TLS error tương ứng. Khi import **đúng public CA certificate** vào profile test, browser có thể xác minh leaf này mà **không cần tắt kiểm tra TLS**.

### 16.1. Không nhầm hai chứng thư khác nhau

| Câu hỏi | Browser ↔ Burp | Burp ↔ Origin |
|---|---|---|
| Ai là TLS peer? | Burp proxy | App/reverse proxy/CDN của staging |
| Certificate browser thấy? | Leaf được Burp trình bày/ký theo test CA | Browser thường không trực tiếp thấy upstream cert |
| Trust policy kiểm ở đâu? | Test browser/profile trust store | Burp TLS configuration và upstream validation |
| Khi lỗi cần sửa gì? | Browser CA import/host/proxy config | Target certificate/CA chain/SNI/upstream policy |

**Cài Burp CA vào Firefox không sửa certificate hết hạn trên origin**. Ngược lại, origin có certificate hợp lệ từ public CA không khiến browser tự tin Burp CA.

## 17. Lấy **public CA certificate** từ chính Burp đang dùng

Có các đường phổ biến tùy phiên bản Burp:

1. Trong Burp, tìm vùng **Proxy settings → Import/export CA certificate** hoặc mục CA certificate tương đương; chọn **export CA certificate**, **không** export certificate **và private key**.
2. Hoặc, trong browser test **đã định tuyến qua Burp**, mở địa chỉ nội bộ do Burp cung cấp, thường là `http://burpsuite`, rồi tải certificate theo đường dẫn của giao diện (ví dụ `http://burpsuite/cert` ở phiên bản hỗ trợ).
3. Lưu public CA certificate vào một vị trí **tạm và có quyền truy cập giới hạn** trong môi trường test.
4. Xác minh certificate thực sự là **Burp CA của instance đang chạy** bằng giao diện Burp hoặc fingerprint đã được xác nhận qua kênh tin cậy; không lấy CA từ website bên thứ ba.
5. Import **public certificate** theo quy trình cho đúng browser test, không thay root store toàn hệ thống khi không cần.

**Tên menu và URL nội bộ thay đổi theo Burp version/edition**; kiểm trên instance thật thay vì kết luận URL luôn hoạt động. Nếu `http://burpsuite` không mở, có thể browser **không trỏ tới Burp proxy**; đó là dấu hiệu cần kiểm cấu hình trước khi cố tải certificate từ nguồn khác.

### 17.1. Định dạng DER/PEM

Public CA certificate có thể ở định dạng **DER** (nhị phân, ví dụ đuôi `.der`) hoặc **PEM** (text Base64 có phần header certificate). Một số browser/tools yêu cầu định dạng/cách chọn file khác nhau; **định dạng file không quyết định một certificate là đáng tin**. Đừng export/bàn giao CA private key chỉ vì tool import gặp lỗi định dạng.

## 18. Import Burp CA vào Firefox **profile kiểm thử riêng**

Một quy trình phổ biến trên Firefox desktop:

1. Xác nhận cửa sổ đang dùng profile `burp-lab-profile`, không phải profile cá nhân.
2. Mở **Settings → Privacy & Security → Certificates → View Certificates** (vị trí thực có thể khác).
3. Trong tab **Authorities**, chọn **Import** public CA certificate đã xác minh từ Burp.
4. Chỉ khi đây là test browser tách biệt, chọn quyền **tin CA này để nhận dạng websites** theo chính sách lab.
5. Kiểm CA đã xuất hiện đúng identity/fingerprint, không trùng chứng thư không rõ nguồn.
6. Mở `https://staging.example.test/health` qua proxy; xác minh **không có certificate warning**, response đúng và request hiện trong Burp History.
7. Ghi bước thu hồi/xóa CA hoặc xóa profile test ở cuối buổi.

### 18.1. Tại sao nên kiểm fingerprint CA?

Chứng thư Burp CA có thể được tạo mới khi reset cấu hình/cài lại Burp. Nếu browser vẫn tin CA cũ, nhưng Burp dùng CA mới, HTTPS interception sẽ lỗi dù browser “đã từng import CA”. So fingerprint CA hiện tại với certificate đã import trong **profile test** giúp tránh cài sai hoặc cài chồng nhiều CA không cần thiết.

### 18.2. Không bỏ qua cảnh báo certificate mismatch

Nếu browser báo lỗi **hostname mismatch, expired, untrusted issuer** hoặc **certificate pinning**, hãy xác định nguyên nhân. Không cố bấm “Proceed anyway” hay tắt verify hàng loạt vì như vậy có thể **che lỗi upstream thật** và làm kết quả kiểm thử thiếu tin cậy.

## 19. Chrome và Edge: một browser profile không luôn cô lập CA trust

Với Chrome/Edge, certificate verification và cách tin local root CA phụ thuộc hệ điều hành, phiên bản browser và chính sách quản trị. **Một Chrome profile mới không bảo đảm chỉ profile đó tin Burp CA**, vì nó có thể dùng cơ chế trust của hệ thống.

| Môi trường | Rủi ro khi cài CA | Cách ưu tiên |
|---|---|---|
| Windows | Import CA vào Current User root store có thể tác động ứng dụng cùng user | Burp's browser hoặc test OS user/VM |
| macOS | Trust trong Keychain có thể được nhiều clients dùng chung | Burp's browser hoặc test VM/account |
| Linux | NSS/browser/OS trust store thay đổi theo distribution | Test profile/VM và xác minh store thực |
| Máy doanh nghiệp | Enterprise policies có thể quản lý certificate/proxy | Xin test environment được IT/AppSec duyệt |

Không dùng các tùy chọn kiểu `--ignore-certificate-errors`, `--insecure` hoặc tắt TLS verification để “hết lỗi”. Làm vậy khiến người kiểm thử **mất bằng chứng về chuỗi tin cậy**, có thể che lỗi thật và tạo thói quen nguy hiểm. Nếu cần tái hiện Chromium mà không muốn sửa OS trust, bắt đầu bằng browser tích hợp Burp khi bản đang dùng hỗ trợ.

### 19.1. Vì sao behavior Firefox và Chromium có thể khác?

Chúng có thể có **CA stores, cookie policies, enterprise policies và extensions khác nhau**. Một kết quả trên Burp's browser không tự chứng minh browser mà người dùng sản phẩm thực sự sử dụng có hành vi y hệt; khi tìm bug browser-specific, ghi **browser name/version, profile, protocol và trust setup**.

## 20. Phân lập dữ liệu của trình duyệt kiểm thử

Browser test nên tách **cookies, localStorage, sessionStorage, IndexedDB, saved passwords, sync, autofill, extensions và downloads** khỏi browser hằng ngày. Ngoài ra cần quản lý:

- **Service workers/cache:** có thể trả response cũ và khiến History thiếu request.
- **TLS client certificates:** không vô tình đưa private key của người dùng thật vào profile test.
- **Corporate SSO:** không đồng bộ hoặc tự đăng nhập IdP ngoài phạm vi bằng tài khoản cá nhân.
- **CA trust:** chọn phạm vi profile/VM nhỏ nhất; tránh root store toàn hệ thống.
- **Proxy configuration:** không làm ứng dụng hoặc browser cá nhân bị buộc đi qua Burp.
- **Project files/HAR:** có thể chứa raw token, cookie và dữ liệu nhạy cảm.

### 20.1. Profile riêng không phải sandbox tuyệt đối

Một profile thường chia tách website storage, nhưng **không nhất thiết cô lập OS trust, process privileges, host network hoặc malware**. Với dữ liệu nhạy cảm hoặc yêu cầu audit cao, chọn **VM, test OS account hoặc máy kiểm thử riêng**. Không dùng browser chính với token production rồi giả định proxy “chỉ xem header”.

## 21. Bảo quản và thu hồi Burp CA sau bài lab

CA được tin ở client có thể giúp proxy trung gian trình bày certificates được chấp nhận trong phạm vi trust của client đó. Quy trình vòng đời:

1. Chỉ export **public CA certificate** từ Burp hiện tại, không export/copy CA private key.
2. Ghi fingerprint và nguồn certificate theo kênh đáng tin; không tải CA từ website ngẫu nhiên.
3. Import vào test profile hoặc test truststore nhỏ nhất.
4. Không đồng bộ profile test sang browser/cloud account cá nhân.
5. Sau lab, **remove CA trust khỏi nơi đã import**, hoặc xóa test profile/VM theo quy trình.
6. Xóa/bảo vệ Burp project, downloaded HAR, request/response dumps và test tokens.
7. Nếu CA private key có dấu hiệu bị lộ, quản lý như một sự cố credential: báo chủ sở hữu, rotate/revoke trust và đánh giá tác động.

**Xóa file `burp-ca.der` đã tải xuống không nhất thiết xóa trust anchor đã import.** Phải kiểm Authorities/OS trust store đúng nơi đã chỉnh. Nếu chỉ dùng Burp's browser tích hợp mà không import vào hệ thống, không tự vào OS store chỉnh sửa cho “chắc”.

## 22. Xác minh HTTPS interception với TLS verification vẫn bật

Không kết luận thành công chỉ vì browser mở được trang. Phải đối chiếu:

| Kiểm tra | Bằng chứng mong đợi | Nếu không thấy |
|---|---|---|
| URL staging | Đúng origin, path và test build | Xem scope/redirect |
| Browser TLS | Không có cảnh báo certificate và không dùng bypass | Kiểm chain, CA đúng profile |
| Certificate details | Leaf cho host test, issuer Burp CA khi bị intercept | Có thể đã đi trực tiếp ngoài proxy |
| Proxy HTTP history | `GET /health` đúng host, status và timestamp | Kiểm proxy/bypass/filter/cache |
| Response marker | `synthetic-health-ok` hoặc fixture xác định | Có thể là error/login/cached response |
| CA fingerprint | Khớp public CA từ Burp instance hiện tại | CA cũ hoặc nguồn không đáng tin |

**Biểu tượng ổ khóa không tự chứng minh request đã đi qua Burp**: browser trực tiếp đến server hợp lệ cũng có khóa. Một host xuất hiện từ trước trong Sites tree cũng không chứng minh **request vừa thực hiện** đã được quan sát. Đối chiếu timestamp, method và response marker.

### 22.1. Hai chặng TLS cần được kiểm riêng

Ở kết nối **browser ↔ Burp**, Firefox phải tin Burp CA. Ở kết nối **Burp ↔ target**, công cụ cần xác minh chứng thư server theo cấu hình. **Import Burp CA không sửa server certificate upstream hết hạn**. Khi đánh giá TLS production, cần phép kiểm độc lập không dùng certificate do Burp tạo làm bằng chứng issuer thật của target.

## 23. Kiểm proxy bằng một API client độc lập (tùy chọn)

Nếu muốn cô lập vấn đề browser, có thể dùng `curl` trên máy kiểm thử với **public Burp CA ở dạng PEM**. Ví dụ này chỉ gọi một endpoint sức khỏe giả định thuộc scope:

```bash
# Không dùng trên URL hoặc tài khoản nằm ngoài phạm vi được cấp phép.
# burp-ca.pem chứa PUBLIC certificate của Burp, không có private key.
curl --proxy http://127.0.0.1:8080 \
  --noproxy "" \
  --cacert ./burp-ca.pem \
  --fail-with-body \
  https://staging.example.test/health
```

`--fail-with-body` chỉ khả dụng trên các phiên bản curl hỗ trợ; có thể dùng tùy chọn/kiểm status tương đương ở phiên bản khác. `--cacert` thiết lập **trust đúng CA** chứ không tắt TLS; `--noproxy ""` giúp tránh một số environment bypass rules nhưng cần đối chiếu với client và network policy. Không thêm `-k` hoặc ghi token vào URL/log.

**Curl thành công chưa chứng minh Firefox đã cấu hình proxy hoặc CA**: hai clients dùng settings riêng. Kết quả bài học cần xác minh browser test và Burp History thực tế.

## 24. Session cookie và dữ liệu nhạy cảm đi qua proxy

Một response **giả định đã redact**:

```http
POST /auth/login HTTP/1.1
Host: staging.example.test
Content-Type: application/json

{"username":"alice-blue","password":"<REDACTED_SYNTHETIC_SECRET>"}

HTTP/1.1 200 OK
Set-Cookie: SESSION=<REDACTED>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"authenticated":true}
```

Burp có thể xem `Cookie` và `Set-Cookie` dù cookie đã đặt `HttpOnly`, bởi **HttpOnly giới hạn JavaScript phía browser chứ không che dữ liệu khỏi proxy được TLS terminate**. `Secure` cũng không cấm một intercepting proxy hợp lệ trong lab thấy HTTP plaintext. Vì vậy:

- Chỉ dùng **synthetic credentials** và user test được cấp quyền.
- Không xuất raw token/cookie trong screenshots hoặc ticket.
- Thiết lập access controls cho Burp project files và report exports.
- Đặt timeout/rotation cho test sessions và cleanup khi kết thúc.
- Kiểm login state bằng marker dữ liệu tổng hợp, không chỉ status `200`.

### 24.1. Positive control cho tài khoản đăng nhập

Nếu `GET /api/orders/order-a` trả `302 /login` hoặc `401`, Burp đang quan sát **luồng chưa xác thực**, không phải response của actor Alice. Phải xác minh test user nhận đúng marker `SYNTHETIC_ORDER_A` trước khi đánh giá findings ở endpoint có quyền.

## 25. Kiểm Proxy → HTTP history đúng cách

HTTP History là nơi đối chiếu **message đã đi qua proxy**:

| Trường | Cần đọc | Dấu hiệu sai |
|---|---|---|
| URL/Host | `staging.example.test` và path được phép | SSO/CDN ngoài scope |
| Method | GET/POST/PUT và side effects | Auto-submit ngoài kế hoạch |
| Status | `200`, `302`, `401`, `403` | Login redirect bị đếm như API success |
| Request headers | Origin, cookie, Authorization (redacted) | Session test thiếu/hết hạn |
| Response headers | Content-Type, Cache-Control, CSP, Set-Cookie | Gợi ý security policy cần review |
| Body | Synthetic marker hoặc error content | Response rỗng hoặc cached/sai actor |
| Time/length | Thời điểm của đúng request vừa mở | Record cũ từ run trước |
| Filter/scope | In/out-of-scope và các bộ lọc đang bật | Không thấy record vì đang bị filter |

**Intercept off vẫn có thể ghi History.** Nếu browser đang tải trang nhưng History không đổi, kiểm listener/proxy/browser bypass/cache trước khi nghĩ app không gửi requests. Trước khi tuyên một route chưa thấy, xem **history filters** có đang che static assets, methods hoặc out-of-scope hosts không.

## 26. Quan sát không đồng nghĩa thử nghiệm chủ động

Sau khi proxy/CA hoạt động, Burp có nhiều tính năng phục vụ các mục đích khác nhau:

| Tính năng | Hành vi | Mức thận trọng |
|---|---|---|
| Proxy HTTP history | Lưu các messages browser đã gửi/nhận | Bảo vệ dữ liệu và sessions |
| Intercept | Giữ một request/response để xem/chỉnh/forward | Có thể làm request thay đổi state |
| Repeater | Phát lại request theo lựa chọn người dùng | Có thể lặp giao dịch hoặc thay dữ liệu |
| Intruder | Sinh nhiều biến thể requests | Có thể tạo tải lớn; yêu cầu phê duyệt rõ |
| Scanner, khi edition hỗ trợ | Kiểm tra tự động bằng traffic/payload | Không bật ngoài scope/budget |
| Browser | Duyệt app theo tương tác | Click và form submit vẫn có side effects |

**Cấu hình Burp Proxy thành công chỉ chứng minh kênh quan sát, chưa phát hiện hay xác nhận SQL Injection, XSS hoặc BOLA.** Các kỹ thuật security testing sâu cần scope, tài khoản, dữ liệu, giới hạn và phương pháp xác minh riêng.

### 26.1. Vì sao Intercept off là thiết lập khởi đầu tốt?

Khi Intercept on, trang có thể quay liên tục do Burp đang giữ request mà reviewer chưa forward; điều đó dễ bị nhầm là ứng dụng hỏng hoặc TLS thất bại. Khi bài chỉ yêu cầu cấu hình, để Intercept off, xem History và tránh lặp thao tác thay state.

## 27. Scope: proxy thấy host bên thứ ba không có nghĩa được test host đó

Một trang có thể tải fonts, JavaScript, analytics, CDN hoặc redirect tới Identity Provider. Nếu browser đi qua Burp, các host ngoài scope có thể xuất hiện trong History.

**Nguyên tắc:**

1. Tạo **danh sách allowlist origins/path/method** được chủ sở hữu phê duyệt.
2. Dùng **Target scope** và History filters của Burp để nhận diện traffic cần quan sát.
3. Không chạy Repeater/Intruder/Scanner vào third-party hosts chỉ vì chúng xuất hiện ở Sites.
4. Không lưu/đọc token SSO ngoài phạm vi làm test evidence.
5. Ghi những phần không thuộc scope để không vô tình kết luận đã bao phủ toàn bộ ứng dụng.

```yaml
# Mô tả policy học tập, KHÔNG phải Burp import format.
engagement: burp-browser-lab
allowed_origins:
  - "https://staging.example.test"
allowed_paths: ["/health", "/login", "/api/orders/*"]
synthetic_actors: [alice-blue, carol-red]
permissions:
  observe_proxy_traffic: true
  active_scan: false
  destructive_replay: false
  credential_bruteforce: false
forbidden_origins: [production, external_sso_provider]
```

**Scope của giao diện không tự thay quyền pháp lý hoặc quyền truy cập**, và YAML mô tả trên không được Burp tự thực thi. Cần áp controls phù hợp với plan thực.

## 28. Localhost/loopback và danh sách bypass

Trường hợp thường gặp: app lab chạy tại `http://localhost:8081`, trang vẫn tải được nhưng Burp History trống. Nguyên nhân có thể là browser **bypass localhost** hoặc client và Burp không ở cùng network namespace.

| Tình huống | Khả năng cao | Xử lý |
|---|---|---|
| `localhost` không hiện trong History | Browser có no-proxy-for local hosts | Điều chỉnh trong **test profile** |
| `127.0.0.1` có nhưng `[::1]` không | Listener bind IPv4, client dùng IPv6 | Kiểm host family và bind address |
| Firefox profile đúng nhưng Chrome không thấy | Chỉ Firefox được cấu hình | Không sửa Chrome browser chính |
| App và Burp ở hai containers | Mỗi container có loopback riêng | Dùng authorized network/port mapping |
| Listener chỉ ở `127.0.0.1` của VM | Host browser không tới được VM loopback | Chạy browser trong VM hoặc dùng test bridge có firewall |

**Không tự mở Burp listener ở `0.0.0.0` để sửa lỗi**: điều đó có thể cho máy khác gửi traffic vào proxy. Khi bắt buộc dùng network interface, phải có firewall, allowlist, test identity và phê duyệt.

## 29. Virtual machine/container: xác định network namespace trước

```mermaid
flowchart LR
    subgraph Host["Test host"]
      HB["Browser trên host"]
      HL["127.0.0.1 của host"]
    end
    subgraph Guest["Guest VM/container"]
      B["Browser test trong guest"]
      P["Burp listener tại guest loopback"]
    end
    HB -. "Không tự trỏ tới guest" .-> HL
    B --> P
    HB -- "Cần network route/port mapping được duyệt" --> P
    P --> T["Authorized staging origin"]
```

Tùy tổ chức, có thể đặt **browser và Burp cùng VM** để tránh nhầm loopback. Nếu tách:

1. Ghi IP/port thực ở nơi Burp lắng nghe.
2. Xác minh route từ browser test tới Burp bằng request không có credential.
3. Chặn các hosts ngoài phạm vi bằng network ACL/firewall.
4. Chỉ sau khi network OK mới import Burp CA vào đúng test browser.
5. Ghi sự khác biệt môi trường để tái hiện kết quả.

### 29.1. Lỗi tầng TCP khác lỗi CA

`Connection refused` hoặc timeout khi không kết nối được listener **không sửa được bằng việc import CA**. `Unknown issuer` sau khi proxy kết nối thì liên quan trust chain; `401` sau HTTPS thành công lại thường là **authentication của ứng dụng**. Đánh giá theo tầng để không sửa sai.

## 30. VPN, PAC, corporate proxy và DNS có thể đổi đường đi

Máy công ty có thể dùng **proxy auto-config (PAC)**, managed proxy settings, VPN, secure web gateway và split-horizon DNS. Điều này có thể khiến browser:

- Chọn proxy khác cho domain staging.
- Bypass proxy cho intranet/local host.
- Đi qua nhiều proxy layers trước khi đến origin.
- Không resolve target như Burp resolve trong network khác.
- Bị enterprise policy chặn thay proxy hoặc import CA.

**Không tắt enterprise policy để ép kết quả**. Hãy dùng test environment do IT/AppSec cho phép và ghi network path thực. Nếu browser trỏ Burp nhưng Burp không truy cập được upstream domain sau VPN, cần xử lý **DNS/proxy chain ở máy chạy Burp**, không kết luận Burp CA lỗi.

### 30.1. Có thể proxy phân giải hostname ở phía Burp

Với HTTP CONNECT và proxy chaining, hostname resolution có thể xảy ra ở nơi proxy kết nối upstream. Vì vậy **browser vào trực tiếp được target** không nhất thiết chứng minh **máy chạy Burp** có network/DNS path phù hợp. Kiểm scope và môi trường trước khi thử cách đi vòng firewall.

## 31. HTTP/2, HTTP/3/QUIC và browser transport

Browser và server hiện đại có thể dùng HTTP/2/HTTP/3. Hỗ trợ, biểu diễn traffic và khả năng intercept thay đổi theo **phiên bản Burp, browser và cách proxy được cấu hình**. Không mặc định mọi kết nối QUIC/UDP sẽ hiện như HTTP CONNECT thông thường hoặc không được hỗ trợ.

### 31.1. Kiểm chứng thay vì đoán

1. Mở một route bằng test browser và xác minh request có trong Burp History.
2. Nếu không thấy, xem DevTools Network của browser có dùng cache, service worker, QUIC/HTTP3 hoặc proxy bypass không.
3. Kiểm tài liệu/setting của Burp/browser version đang sử dụng về các protocol.
4. Nếu lab cần thay transport, **chỉ thay trong test profile/VM**, ghi rõ vì kết quả có thể khác production.
5. Với finding phụ thuộc HTTP semantics, xác minh lại ở protocol thực mà target phát hành.

**Không khẳng định “Burp luôn giải được mọi HTTP/3 traffic” hoặc “Burp không hỗ trợ HTTP/2”**. Điều có căn cứ là traffic cụ thể đã xuất hiện với đúng host/method/status trong run của bạn.

## 32. SPA, service worker và browser cache có thể làm History thiếu requests

Một ứng dụng SPA (React/Vue/Angular) có thể thay route mà không tải page mới; API requests chỉ phát sinh khi người dùng thực hiện một interaction. **Browser cache hoặc service worker Cache API** cũng có thể phục vụ tài nguyên mà không gửi request qua Burp ở thời điểm đó.

Để phân biệt, trong **test browser**:

1. Mở DevTools Network và quan sát request **thật sự gửi ra mạng**.
2. Kiểm response có được trả từ **memory/disk cache** hoặc service worker không.
3. Dùng profile mới hoặc làm sạch test state khi được phép, không xóa dữ liệu browser cá nhân.
4. Kiểm proxy listener và history filter với một **route health** có marker rõ.
5. Kích hoạt chỉ những UI flows nằm trong scope; không tự click các chức năng thanh toán/xóa.

**Không có record trong Burp** khi chuyển `/dashboard` sang `/orders` không có nghĩa API orders không tồn tại. Có thể thao tác đó chỉ thay client-side route và chưa gửi XHR/fetch.

### 32.1. “Disable cache” không bảo đảm dừng mọi cơ chế cache

Tùy browser, lựa chọn Disable cache trong DevTools thường giúp với HTTP cache khi DevTools mở, nhưng **không mặc định loại mọi service worker, application state hoặc bfcache**. Muốn đánh giá security headers/cache phải ghi trạng thái browser và xác minh request tới server thực.

## 33. WebSocket và luồng không giống HTTP request truyền thống

Một ứng dụng real-time có thể dùng **WebSocket** sau handshake HTTP (trường hợp nâng cấp điển hình có `101 Switching Protocols`). Burp có các khả năng quan sát WebSocket theo phiên bản và edition; frames không nhất thiết xuất hiện như các hàng HTTP GET bình thường.

| Cần kiểm | Bằng chứng có thể thu |
|---|---|
| Initial handshake | Origin, cookies, path và handshake response |
| Established channel | Có frames/messages khi user tương tác |
| Authorization | Có session/role/tenant đúng với channel không? |
| Browser coverage | Client đã thực sự kết nối hay chỉ tải JS bundle? |
| Tool capability | Burp view nào đã ghi frame theo version này? |

Một browser test mở trang chat nhưng **không thực sự kết nối channel** không có nghĩa WebSocket API an toàn. Không tự replay frames thay state nếu chưa được cấp phép; dùng test actors và synthetic content.

## 34. Mutual TLS (mTLS) khác việc import Burp CA

**mTLS** yêu cầu client trình bày **client certificate** để server xác thực; import **Burp CA** vào Firefox chỉ giúp Firefox tin **certificate phía proxy**, không cấp một client certificate cho Burp kết nối upstream.

Nếu target staging yêu cầu mTLS:

1. Xác định server có yêu cầu client certificate thật không (không nhầm lỗi certificate của browser).
2. Dùng **test client identity/certificate** do chủ sở hữu cấp, tuyệt đối không copy key production.
3. Kiểm khả năng cấu hình **upstream client TLS certificate** của Burp version, giữ private key trong secret store.
4. Chỉ import/chỉnh trust nơi được phê duyệt; không bypass server mTLS bằng cấu hình yếu.
5. Nếu quy định không cho TLS interception trên mTLS endpoint, dùng cách quan sát khác có quyền (test logs/trace/API client) và ghi **coverage gap**.

### 34.1. Một certificate error có thể đến từ hai hướng

**Browser không tin Burp CA** là lỗi browser↔Burp; **server yêu cầu client certificate từ Burp** là lỗi Burp↔server. Cả hai có thể hiện dưới tên “TLS handshake failed” ở client. Cần xem ngữ cảnh và log thích hợp, không thử hết các tùy chọn disable security.

## 35. Certificate pinning và TLS policies đặc thù

Một số ứng dụng/clients áp dụng **certificate pinning**, trust store riêng hoặc network policy không cho TLS interception. Khi đó việc import đúng Burp CA vào browser vẫn có thể không tạo một kết nối thành công.

**Cách làm có trách nhiệm:**

- Xác minh đây là test client hay production client có pinning.
- Thảo luận với chủ sở hữu về **test build/hook observability** được cấp quyền.
- Nếu không thể intercept mà vẫn tuân thủ policy, dùng **server-side test telemetry** hoặc API test có trust model riêng.
- Ghi rõ những routes/client behaviors **NOT_ASSESSED** trong Burp History thay vì coi chúng không có vấn đề.
- Không tự patch production binary, vô hiệu pinning hoặc thêm certificate giả vào thiết bị của người khác.

**Client từ chối certificate do Burp tạo** có thể là một kiểm soát đang hoạt động đúng, **không tự chứng minh TLS server yếu**. Ngược lại, upstream server cert lỗi cần đánh giá độc lập để không đổ lỗi sai cho client.

## 36. Troubleshooting có thứ tự: network → proxy → TLS → HTTP → session

| Triệu chứng | Giả thuyết đầu tiên | Cách xác minh/sửa |
|---|---|---|
| Browser không vào được cả HTTP test | Listener off, port không khớp, network lỗi | Kiểm listener, proxy settings, test route |
| HTTP tải nhưng History không đổi | Bypass/filter/cache | Kiểm test browser, History filters, network request |
| HTTPS báo unknown issuer | CA chưa import/CA cũ/sai profile | Export public CA mới, so fingerprint, import test profile |
| HTTPS báo hostname mismatch | SAN/SNI/proxy/URL không đúng | Kiểm leaf và upstream TLS, không bypass |
| TLS handshake failed | Proxy trust, upstream cert, mTLS, protocol | Tách hai chặng TLS để điều tra |
| Chỉ thấy CONNECT mà không có GET bên trong | TLS interception chưa thành công | Kiểm CA, certificate error và Burp log |
| `http://burpsuite` không mở | Browser chưa dùng Burp hoặc endpoint nội bộ khác version | Kiểm manual proxy; export CA từ Burp UI |
| Firefox đã import nhưng vẫn lỗi | Đang dùng profile khác hoặc CA đã rotate | Kiểm profile + certificate fingerprint |
| Chrome root CA ảnh hưởng browser khác | Trust store OS dùng chung | Chuyển Burp's browser hoặc VM/test user |
| Trình duyệt đứng yên khi load | Intercept on giữ request | Xem Intercept queue, không drop bừa |
| Mọi request protected trả `401` | Session/SSO/cookie không có | Làm login positive control với test user |
| App trên localhost không có trong History | Local bypass hoặc IPv6 | Kiểm bypass/loopback test namespace |
| Browser và Burp ở hai containers | `127.0.0.1` trỏ hai nơi khác nhau | Thiết kế port mapping và firewall |
| SPA route không phát request | Client-side router hoặc SW cache | DevTools Network và tương tác được phép |
| HTTP request có nhưng không đúng target digest | Staging drift | Ghi source SHA/image digest/config |
| History chứa token thật | Dùng nhầm account cá nhân | Dừng export, bảo vệ/rotate theo chính sách |

### 36.1. Sơ đồ chẩn đoán quyết định

```mermaid
flowchart TD
    A["Test browser mở authorized staging route"] --> B{"HTTP qua Burp listener?"}
    B -- "Không" --> C["Listener/port, bypass, PAC, namespace"]
    B -- "Có" --> D{"TLS verified khi dùng HTTPS?"}
    D -- "Không" --> E["CA đúng profile, fingerprint, upstream, mTLS"]
    D -- "Có" --> F{"HTTP History có path/method/status?"}
    F -- "Không" --> G["Filters, cache, Intercept và transport"]
    F -- "Có" --> H{"Test actor nhận đúng synthetic marker?"}
    H -- "Không" --> I["Login state/cookies/redirect/SSO"]
    H -- "Có" --> J["SETUP VERIFIED cho phạm vi bài lab"]
```

**Đổi một biến mỗi lần** và giữ kết quả test trước/sau. Không giải lỗi bằng việc liên tục tắt các lớp bảo vệ cùng lúc; điều đó vừa nguy hiểm vừa làm mất khả năng quy nguyên nhân.

## 37. Lỗi cấu hình proxy/TLS không tự là lỗ hổng của target

Khi browser test báo “certificate not trusted”, có ba khả năng khác nhau:

- **Test setup error:** browser chưa tin CA do Burp phát hành trong lab.
- **Application/deployment issue:** upstream server cung cấp chain sai/hết hạn.
- **Security feature:** client pinning hoặc mTLS yêu cầu identity chưa đáp ứng.

Mỗi tình huống cần evidence khác. Nếu chỉ ghi “staging TLS vulnerable” vì browser chưa import Burp CA, đó là **false-positive report**. Nếu tắt certificate verification rồi tuyên mọi thứ an toàn, lại có **false negative** về TLS deployment.

### 37.1. Câu hỏi triage trước khi mở ticket

1. Truy cập **không qua Burp** trên một test client được phép có lỗi certificate không?
2. Khi **qua Burp**, browser certificate chain hiện issuer nào?
3. Burp có kết nối upstream thành công với target thật không?
4. Chứng thư được export là public CA hiện tại hay file cũ?
5. Có mTLS/pinning/enterprise policy làm kết quả khác?
6. Scope và release artifact có đúng phiên bản cần đánh giá không?

Đừng đính kèm CA private key, client private key, full session cookie hoặc access token vào issue. Ghi kết quả đã redact và fingerprint.

## 38. “Đã thấy URL” không đủ để kết luận authenticated DAST coverage

Burp HTTP history có thể ghi `GET /api/orders/order-a`, nhưng status chỉ là `302 /login`. Nếu target cần session của Alice, route đó **chưa được quan sát như authenticated customer**.

| Actor/route | Kết quả mong đợi | Quan sát minh họa | Coverage |
|---|---|---|---|
| Anonymous `GET /health` | `200`, `synthetic-health-ok` | `200` | Public endpoint observed |
| Alice `GET /api/orders/order-a` | `200`, marker A | `200` + `SYNTHETIC_ORDER_A` | Authenticated positive control |
| Alice `GET /api/orders/order-c` | Denied, no marker C | Chưa gọi | Cross-tenant negative test NOT_ASSESSED |
| Carol `GET /api/orders/order-c` | `200`, marker C | `302 /login` | Carol auth setup FAILED |
| Admin `GET /api/admin` | Theo policy | Ngoài scope | OUT_OF_SCOPE |

**Bài này không yêu cầu sửa request orderId để thử BOLA**; bảng chỉ làm rõ vì sao **khả năng quan sát không đồng nghĩa đã kiểm chính sách phân quyền**. Khi được phép thực hiện role/tenant testing, dùng kịch bản riêng với marker tổng hợp và cả response lẫn side-effect oracle.

## 39. Quản lý Burp project files, HTTP history và dữ liệu export

Khi Burp đã được cấu hình đúng, **quản trị dữ liệu quan sát** trở thành một nghĩa vụ bảo mật. Một project có thể lưu:

- Request/response URLs và query strings chứa định danh nội bộ.
- Cookie, authorization headers, JWT hoặc test credentials trong body.
- File uploads/downloads, response error details và nội dung riêng tư.
- Những host ngoài scope mà browser đã truy cập vô tình.
- Kết quả sửa/chỉnh requests nếu có sử dụng Repeater/Intercept.

### 39.1. Quy tắc lưu trữ

1. Chỉ lưu project file khi có mục đích cụ thể và nơi lưu được phê duyệt.
2. Dùng **temporary project** khi bài lab không cần giữ raw traffic sau khi kết thúc.
3. Khi cần ticket/audit, export **bản đã redact**, giữ raw evidence chỉ trong kho quyền hạn hẹp.
4. Hạn lưu và xóa dữ liệu theo data classification; tránh đồng bộ thư mục project lên cloud cá nhân.
5. Không commit project files, HAR, Burp CA private keys hoặc JWT vào repository.
6. Cẩn thận screenshots: URL, browser tabs, token/cookie và account name có thể lộ.
7. Nếu token thật bị ghi nhận, ngừng chia sẻ và báo người sở hữu để rotate/đánh giá tác động.

### 39.2. Một mẫu evidence tối thiểu đã làm sạch

```yaml
# Record nội bộ minh họa, KHÔNG phải Burp-native project/export schema.
observation_id: BURP-LAB-014
tool: Burp_Suite
tool_version: "<PINNED_BURP_VERSION>"
target_origin: "https://staging.example.test"
source_sha: "<FULL_SOURCE_SHA>"
artifact_digest: "sha256:<SYNTHETIC_DIGEST>"
browser:
  kind: firefox-test-profile
  proxy: "127.0.0.1:8080"
  burp_ca_fingerprint: "<VERIFIED_SHA256_FINGERPRINT>"
  tls_verification: enabled
test:
  method: GET
  path: /api/orders/order-a
  actor: alice-blue
  expected_marker: SYNTHETIC_ORDER_A
evidence:
  request_ref: "private-evidence/redacted-request-014"
  response_ref: "private-evidence/redacted-response-014"
  http_status: 200
  outcome: PROXY_AND_HTTPS_OBSERVED
scope:
  authorization: approved_test_target
  side_effects: none_expected
```

Đây là **dữ liệu giả lập**, không tuyên bố đã quan sát thật; các trường cần được điền từ một phiên kiểm thử được cấp quyền. Fingerprint của CA là evidence về trust identity trong lab, **không** thay bằng private key.

## 40. SAST và DAST: từ Burp History quay về nơi cấu hình trong mã

Burp cho thấy response có `Set-Cookie`, CSP, CORS, Cache-Control hoặc redirect như thế nào. **Semgrep** và **CodeQL** có thể tìm các nguồn code liên quan (tùy rules/model):

| Burp quan sát | Câu hỏi về mã nguồn | Công cụ bổ sung |
|---|---|---|
| Cookie `SESSION` thiếu `Secure` | Session configuration ở app/gateway nào? | Semgrep/code review/Spring Security config |
| Response riêng tư không có `no-store` | Filter/cache policy có áp cho đúng route? | Static config review + API regression |
| CSP thiếu ở HTML page | Reverse proxy hay app set header? | Code/config review, Semgrep khi rule phù hợp |
| Redirect động trong `Location` | URL input có được allowlist? | Semgrep/CodeQL dataflow + browser test |
| Untrusted HTML hiển thị | Template/DOM sink và contextual escaping? | CodeQL/taint analysis + browser checks |
| Cookie không được gửi | Domain/Path/SameSite/mTLS/HTTPS logic? | Browser devtools, server config, test logs |

**Burp thành công không loại bỏ nhu cầu SAST.** Proxy chỉ thấy những routes/states/browser interactions đã phát sinh traffic. Một CodeQL path từ HTTP input tới SQL sink có thể là rủi ro thật dù test browser chưa gọi route đó. Ngược lại, source code nhìn an toàn không bảo đảm reverse proxy production đang gửi header đúng.

## 41. Burp Suite và OWASP ZAP: cùng vai trò proxy, khác workflow

| Nội dung | Burp Suite | OWASP ZAP |
|---|---|---|
| Proxy interception | Có, tập trung workflows kiểm thử thủ công | Có, ghi HTTP History và passive scan |
| Browser hỗ trợ | Browser tích hợp theo Burp version | Browser launch/integration theo ZAP version |
| TLS test CA | Burp CA, import vào external test browser nếu cần | ZAP CA, import vào test browser nếu cần |
| Passive findings | Tùy edition/features/extensions, không mặc định tương đương ZAP rules | Passive scan rules phân tích messages đã quan sát |
| Manual replay | Repeater và các tools tương ứng | Request editor/replay theo workflow |
| Automated scanning | Theo edition/license/config | ZAP Automation Framework/Baseline/active jobs có giới hạn |
| Evidence | Proxy History, project/export và metadata | History/Alerts, JSON/HTML reports, metadata |

**Không import ZAP CA vào browser khi browser đang dùng Burp** rồi mong Burp HTTPS tự thành công: mỗi tool có CA riêng. Cũng không giả định Burp Community có cùng automated scan policy với ZAP Baseline. Bài tập **proxy và trust** có thể áp dụng tư duy tương tự, nhưng phải dùng **đúng tool CA và UI/version**.

### 41.1. Khi nào dùng tool nào?

Nếu mục tiêu là **quan sát một workflow/browser state thủ công**, Burp Proxy và browser test là lựa chọn thuận tiện. Nếu mục tiêu là **passive header checks có pipeline** trên staging, ZAP Baseline/Automation Framework có thể phù hợp theo điều kiện. Nếu mục tiêu là source-to-sink trong Java, CodeQL/taint hoặc Semgrep giúp xác định code path; không yêu cầu browser phải đoán vị trí mã lỗi.

## 42. Đưa bằng chứng Burp thủ công vào CI/CD thế nào cho đúng?

**Burp's browser và CA setup** có thể là một bước **manual or controlled DAST preflight** cho phiên staging, nhưng không nên ghi một checkbox “Burp scan PASS” nếu chưa có workflow tự động/số liệu rõ. Sử dụng contract:

```mermaid
flowchart TD
    A["PR source SHA + build artifact"] --> B["Deploy isolated staging"]
    B --> C["Check artifact digest, test actor và scope"]
    C --> D["Open dedicated browser + Burp proxy"]
    D --> E{"Proxy + TLS validated?"}
    E -- "Không" --> X["BLOCKED: network/CA/trust configuration"]
    E -- "Có" --> F["Observe approved HTTP/API workflow"]
    F --> G{"Route + session coverage đạt?"}
    G -- "Không" --> Y["NOT_ASSESSED / BLOCKED"]
    G -- "Có" --> H["Redact evidence + reviewer disposition"]
    H --> I["Combine Semgrep/CodeQL + ZAP/API tests"]
    I --> J["Release decision and audit"]
```

**Bài lab này không tự tạo automated Burp job.** Burp Suite editions, CI integrations và scanner capabilities thay đổi; nếu tổ chức dùng Burp DAST/Enterprise hoặc Professional features, phải xây pipeline theo tài liệu và license đúng phiên bản, tách **tool health**, **report completeness**, **policy findings** và **artifact identity**.

### 42.1. Không chuyển “không thu được traffic” thành “zero vulnerabilities”

Nếu không có history vì Firefox chưa dùng proxy, verdict phải là **BLOCKED/NOT_ASSESSED**, không phải PASS. Nếu history chỉ có `302 /login`, verdict cho authenticated endpoints vẫn thiếu coverage. Nếu proxy/CA hoạt động và đã xem đúng route nhưng chưa thực hiện security tests, chỉ được kết luận **setup VERIFIED**, không được kết luận “không có SQLi”.

## 43. Mẫu rubric xác minh proxy/CA có thể kiểm toán

| Tiêu chí | PASS khi | FAIL/BLOCKED khi |
|---|---|---|
| Listener | Burp listener hoạt động tại host/port approved | Port sai/off hoặc network không tới |
| Browser isolation | Dedicated browser/profile không chứa user data thật | Dùng browser/session cá nhân |
| HTTP traffic | Request test xuất hiện trong History | Browser bypass, filter hoặc chưa gửi request |
| HTTPS certificate | Valid Burp-signed cert được browser test tin, không bypass | Certificate warning bị bỏ qua |
| Correct target | Origin/path và build identity đúng | Redirect sang host ngoài scope hoặc stale build |
| Login state | Positive synthetic marker của actor đúng | Chỉ có `401`/`302`/login page |
| Data protection | Evidence đã redact, trust/key chỉ trong lab | HAR/log rò session token/CA key |
| End-of-test cleanup | Xóa test CA/profile/session theo policy | OS root CA vẫn được trust vô thời hạn |

**Bộ tiêu chí trên đánh giá khả năng quan sát có kiểm soát**, không đánh giá toàn bộ mức độ an toàn ứng dụng. Đánh giá các lỗ hổng như BOLA, XSS, SQLi, SSRF cần acceptance criteria và phương pháp riêng sau khi setup đạt.

## 44. Đo false positive/false negative của quy trình quan sát

**False positive ở tầng hạ tầng test:** kết luận server có TLS misconfiguration vì browser test không import Burp CA. **False negative ở tầng coverage:** báo `0 findings` vì browser đi trực tiếp và proxy History trống.

| Tình huống | Kết luận sai | Kết luận đúng |
|---|---|---|
| Unknown CA trong Firefox test | Target HTTPS không an toàn | Cần kiểm Burp CA/trust chain trong profile |
| History có host từ hôm qua | Hôm nay đã intercept đúng traffic | Cần request hiện tại đúng timestamp/marker |
| Browser vào `/orders` nhưng không có XHR | Không tồn tại API orders | Client-side router/cache có thể chưa gọi |
| `302 /login` ở order API | API đã được kiểm authenticated | Authenticated flow chưa đạt |
| Certificate issuer là public CA trong browser đang test | Burp đã intercept HTTPS | Có thể proxy bypass/direct path |
| CA được tin ở OS store | Browser profile đã cô lập CA | Trust có thể ảnh hưởng apps khác |
| ZAP CA import vào Firefox dùng Burp | HTTPS đã trust Burp CA | Phải import đúng public Burp CA |

### 44.1. Không được bịa positive evidence

Nếu Burp instance, browser và staging không thực sự được chạy trong bài tạo tài liệu, các bước chỉ là **hướng dẫn và kịch bản minh họa**. Không viết “Burp đã ghi được 12 requests” hay “đã kiểm chứng CA pinning” nếu chưa thực hiện. Khi học viên làm bài, yêu cầu họ ghi bằng chứng thật **trong lab được cấp phép**.

## 45. Dọn môi trường: thao tác cuối cùng cũng quan trọng

Khi một buổi quan sát kết thúc:

1. Đóng tabs/thu hồi sessions và token test theo quy trình.
2. Xóa hoặc bảo vệ Burp project files/exports; không lưu trong repository.
3. Xóa browser test profile hoặc clear test data theo chính sách.
4. Nếu đã import public Burp CA **vào Firefox profile**, xóa CA khỏi Authorities hoặc xóa toàn profile.
5. Nếu quy trình có nhập CA vào **OS/user trust store**, thu hồi ở đó và xác nhận ảnh hưởng lên các ứng dụng khác.
6. Xác nhận browser chính không còn trỏ tới proxy test; không để network setting cưỡng bức khiến traffic cá nhân chảy qua Burp.
7. Đóng listener nếu không dùng; đặc biệt bảo đảm không còn bind public IP ngoài scope.
8. Ghi kết quả cleanup, exceptions cần giữ và người phê duyệt.

### 45.1. CA test và browser state cần lifecycle rõ ràng

Một CA public certificate tải về không phải secret, nhưng **sự tin cậy** mà client cấp cho CA lại có tác động bảo mật. Không dùng lý do “public certificate không bí mật” để bỏ qua yêu cầu xóa trust. Nếu còn dự án test dài hạn, phải có owner và ngày xem lại thay vì tin CA vô thời hạn.

## 46. Lab A: cấu hình Burp's browser và kiểm hai request cơ bản

**Bối cảnh:** đội AppSec có một ứng dụng staging **được cấp phép** tại `https://staging.example.test`, cung cấp `GET /health`, có test account và không lưu dữ liệu cá nhân thật. Burp Suite đã cài trên test host.

### 46.1. Chuẩn bị

1. Xác minh scope chỉ bao gồm origin staging và route health/test API đã được phép.
2. Tạo **temporary Burp project** hoặc project bảo vệ quyền; lưu phiên bản Burp.
3. Xem listener `127.0.0.1:8080` (hoặc port được chọn), trạng thái running.
4. Đặt **Intercept off** để các request không bị giữ.
5. Mở **Burp's browser**, không mở browser cá nhân.
6. Xác nhận staging đang chạy đúng build digest/commit được lab chỉ định.

### 46.2. Thực hiện

1. Mở route `/health` qua HTTPS trong browser tích hợp.
2. Xác nhận trang tải thành công, browser không báo TLS warning.
3. Mở Burp **Proxy → HTTP history**, tìm record có host/method/path đúng và status từ target.
4. Đối chiếu marker `synthetic-health-ok` hoặc giá trị health response do lab quy định.
5. Nếu có HTTP route test riêng, thực hiện một request không chứa secret và so với HTTPS traffic.
6. Lưu **chỉ thông tin đã redact**: host/path/method/status/timestamp, browser version và listener config.

### 46.3. Tiêu chí PASS

| Tiêu chí | Kỳ vọng |
|---|---|
| Trình duyệt | Browser test riêng do Burp quản lý |
| HTTPS | TLS verification không bị bypass, trang tải được |
| Proxy | Listener đúng loopback/port và có History record mới |
| Response | Đúng marker, không phải error/login page |
| Scope | Không đụng host ngoài quyền |
| Evidence | Không lộ cookie/token/CA private key |

**Nếu browser tải được trang nhưng History không có record**, kết quả lab là **INCOMPLETE**, chưa PASS. Nếu certificate warning bị người dùng bỏ qua, không được tính là TLS validation thành công.

## 47. Lab B: cấu hình Firefox profile và Burp CA thủ công

Lab này dành cho trường hợp cần xác minh Firefox behavior. **Không sửa Firefox chính**.

### 47.1. Các bước

1. Tạo Firefox profile `burp-lab-profile` không có cookies/passwords cá nhân.
2. Cấu hình manual proxy `127.0.0.1:8080` cho HTTP và HTTPS theo UI version.
3. Kiểm tra listener và browser proxy bằng `http://burpsuite` nếu endpoint nội bộ được hỗ trợ; nếu không, dùng export CA từ Burp UI.
4. Export **public CA certificate** của Burp instance đang chạy, ghi fingerprint.
5. Trong Firefox test profile, vào quản lý **Authorities** và import đúng public CA.
6. Tin CA cho mục đích xác thực websites **chỉ trong test profile**, không dùng OS-wide trust khi không cần.
7. Mở HTTPS staging route và xác minh không có warning, certificate issuer/fingerprint phù hợp với Burp CA trong phiên intercept.
8. Kiểm một request trong HTTP history với status/body marker.
9. Đóng browser, xóa trust/profile theo kế hoạch và kiểm browser thường không bị thay proxy/CA.

### 47.2. Ba kiểm soát âm tính quan trọng

| Negative control | Mong đợi | Ý nghĩa |
|---|---|---|
| Firefox profile không dùng proxy | Request không xuất hiện trong Burp History | Đường proxy là điều kiện quan sát |
| Firefox test chưa tin Burp CA | Có lỗi certificate khi cố intercept HTTPS, nếu chưa có trust khác | CA trust thực sự được sử dụng |
| Đăng nhập test user chưa hợp lệ | Protected API trả login/`401` theo thiết kế | Không được tính authenticated route coverage |

Chỉ thực hiện các negative controls trong **test VM/profile có quyền**; đừng để một browser có CA không tin bị dùng tiếp cho giao dịch thật. Mục đích là hiểu **điều kiện nào tạo bằng chứng**, không chủ ý làm yếu cơ chế bảo vệ.

## 48. Case study: “Burp thấy CONNECT nhưng không thấy JSON API”

**Tình huống giả định:**

```text
Browser: Firefox profile 'burp-lab'
Proxy:   127.0.0.1:8080
Target:  https://staging.example.test/api/profile

Symptoms:
  - Burp listener running
  - CONNECT staging.example.test:443 observed in a diagnostic view
  - Browser shows certificate authority not trusted
  - GET /api/profile is absent from HTTP history
  - Reviewer concludes "API is blocked by WAF"
```

### 48.1. Vì sao kết luận WAF là quá sớm?

Browser chưa thiết lập được **TLS trust với Burp**, nên có thể **chưa gửi HTTP request bên trong tunnel**. Không có bằng chứng target WAF đã nhận hoặc chặn `GET /api/profile`. Cần xác minh public Burp CA được import **đúng Firefox profile**, certificate có đúng fingerprint, proxy endpoint có phải Burp instance hiện tại, và không có upstream TLS error riêng.

### 48.2. Quy trình chẩn đoán

1. **Network:** xác minh browser kết nối listener `127.0.0.1:8080`.
2. **Burp CA:** export public CA từ Burp UI, xác minh fingerprint.
3. **Firefox Authorities:** đối chiếu profile và CA đã import; không nhập lại vào OS root bừa bãi.
4. **TLS:** mở target HTTPS; không bypass certificate warning.
5. **HTTP:** sau TLS thành công, tìm request `GET /api/profile` với timestamp hiện tại.
6. **Session:** nếu API trả `401`, xử lý auth test riêng, không quay lại sửa CA vô cớ.

Kết luận hợp lý ban đầu là **TLS interception setup incomplete**; chỉ khi có evidence phía upstream mới xem xét WAF/server issue.

## 49. Case study: trình duyệt có vẻ hoạt động nhưng proxy không ghi traffic

**Bối cảnh giả định:** Burp's browser đã mở, người học dùng Firefox profile khác để vào `http://localhost:8081`. Trang hiển thị dữ liệu test nhưng Burp History không tăng.

| Giả thuyết | Cách kiểm có quyền |
|---|---|
| Firefox không trỏ Burp | Xem Network Settings của **đúng profile** |
| Localhost bị bypass | Xem no-proxy-for `localhost`/`127.0.0.1` |
| Burp listener ở namespace khác | Xem network diagram host/VM/container |
| Cache/service worker trả data | Dùng DevTools Network và fresh profile |
| History filter đang che record | Xem filters/in-scope status |
| Browser thấy dữ liệu từ source khác | Kiểm URL thực, response marker và build |

### 49.1. Vì sao “tải trang được” chưa đủ?

Browser có thể đi **trực tiếp tới localhost server** hoặc dùng cache; Burp không quan sát exchange đó. Việc người học bấm thêm nút trên ứng dụng để “tạo nhiều requests” có thể làm thay đổi state mà vẫn không giải quyết proxy. Hãy kiểm **routing trước**, chỉ tạo request không có side effects sau khi có bằng chứng network đi qua Burp.

## 50. Gherkin: tiêu chí nghiệm thu cấu hình proxy và chứng thư

```gherkin
Feature: Cấu hình Burp Proxy và HTTPS trong browser kiểm thử riêng

  Scenario: Listener chỉ mở trên loopback khi browser và Burp cùng máy
    Given Burp Suite chạy trong môi trường test đã được phê duyệt
    And browser test nằm cùng network namespace với Burp
    When người học cấu hình proxy listener
    Then listener được bind vào 127.0.0.1 và port được ghi rõ
    And không mặc định mở proxy listener cho mạng công cộng

  Scenario: Browser tích hợp ghi request HTTPS có TLS verification
    Given Burp's browser được mở từ test project
    And staging origin hợp lệ trong scope
    When browser gọi GET /health
    Then Burp HTTP history có request mới với đúng method và host
    And response marker đúng với fixture
    And browser không bỏ qua certificate warning

  Scenario: Firefox profile riêng sử dụng đúng Burp CA
    Given một Firefox profile test không chứa dữ liệu cá nhân
    And Firefox dùng manual proxy trỏ tới Burp listener
    And public Burp CA hiện tại được xác minh fingerprint
    When người học import CA vào Authorities của test profile
    Then Firefox có thể xác minh certificate khi HTTPS đi qua Burp
    And browser chính không bị thay trust settings

  Scenario: Không tắt TLS verification để làm lab thành công
    Given browser test báo unknown issuer trên staging HTTPS qua Burp
    When người học xử lý vấn đề certificate
    Then người học kiểm đúng CA, profile và TLS chain
    And không bật insecure mode hoặc ignore-certificate-errors

  Scenario: CONNECT thành công không đồng nghĩa API đã chạy
    Given Burp thấy một CONNECT tới staging host
    And browser chưa hoàn tất TLS handshake
    When reviewer tìm GET /api/profile
    Then reviewer không tự coi GET /api/profile đã được quan sát
    And ghi trạng thái TLS_SETUP_INCOMPLETE

  Scenario: Authenticated route cần response từ đúng test actor
    Given browser test dùng session của alice-blue
    And order-a có marker SYNTHETIC_ORDER_A
    When browser gọi GET /api/orders/order-a
    Then response có expected marker thuộc quyền Alice
    And route không được coi là đã kiểm nếu chỉ thấy 302 /login

  Scenario: Browser profile không đồng nghĩa OS CA được cô lập
    Given Chrome test profile sử dụng kho root CA của hệ điều hành
    When một người học định import Burp CA vào OS root store
    Then người học chuyển sang browser tích hợp hoặc VM/test account được duyệt
    And không ảnh hưởng chứng thư của browser cá nhân

  Scenario: Không coi history rỗng là scan không có lỗ hổng
    Given ứng dụng có một authenticated route bắt buộc
    And Burp History không có response của route đó
    When pipeline thu kết quả manual DAST preflight
    Then route được đánh dấu NOT_ASSESSED hoặc BLOCKED
    And không có kết luận zero vulnerabilities từ kết quả đó

  Scenario: Thu hồi trust sau khi hoàn thành bài lab
    Given Firefox profile test đã import Burp public CA
    When buổi lab kết thúc
    Then CA trust được xóa hoặc profile test bị hủy theo chính sách
    And Burp project/session chứa test credentials được xử lý an toàn
```

Đây là **yêu cầu nghiệm thu ở dạng Gherkin**, không tự thực thi được nếu chưa có test browser, Burp setup, step definitions, fixture response và checklist evidence. Không khẳng định đã chạy Burp thật chỉ vì viết được acceptance scenarios.

## 51. Checklist hoàn chỉnh trước và sau kiểm thử

### 51.1. Trước khi mở trình duyệt

- [ ] Target staging, host/path/method, actor và thời gian được chủ sở hữu phê duyệt.
- [ ] Không dùng production user/session hoặc dữ liệu khách hàng thật.
- [ ] Burp Suite version/edition được biết; project tạm hoặc lưu bảo mật.
- [ ] Proxy listener được cấu hình ở loopback/port phù hợp.
- [ ] Không mặc định mở listener ra internet/mạng doanh nghiệp.
- [ ] Intercept off khi đang thiết lập và chỉ cần quan sát.
- [ ] Chọn Burp's browser hoặc một browser/profile test tách biệt.
- [ ] Không import cookies, saved passwords, extensions cá nhân vào test profile.
- [ ] Test browser có proxy settings phù hợp cho HTTP và HTTPS.
- [ ] Không có bypass/PAC/VPN conflict chưa được giải quyết.
- [ ] Có public Burp CA certificate đúng instance và fingerprint được xác minh.
- [ ] Không có Burp CA private key bị export/copy vào report.
- [ ] CA trust chỉ mở trong profile/VM/test store được phê duyệt.
- [ ] Không tắt certificate verification hoặc dùng insecure browser flags.
- [ ] Có kế hoạch dọn trust, sessions và project files sau buổi học.

### 51.2. Khi xác minh luồng HTTPS

- [ ] Một request an toàn xuất hiện trong Burp HTTP history ở timestamp hiện tại.
- [ ] Host, method, path và status đúng với target.
- [ ] Certificate details của test browser phản ánh Burp interception khi dự kiến.
- [ ] TLS không có warning đã bị bỏ qua.
- [ ] Phân biệt browser↔Burp trust với Burp↔upstream server certificate.
- [ ] Không nhầm `CONNECT 200` với response `GET` của ứng dụng.
- [ ] HTTP History filters không che dữ liệu cần xem.
- [ ] Browser cache/service worker/SPA state không làm báo coverage sai.
- [ ] Nếu local target, loopback bypass và IPv4/IPv6 được kiểm tra.
- [ ] Nếu chạy VM/container, proxy network endpoint và firewall được xác minh.
- [ ] Nếu dùng mTLS/pinning, ghi thiết kế test hợp lệ và coverage limitations.
- [ ] Có positive control bằng synthetic marker khi cần authenticated response.
- [ ] HTTP request không chứa credentials thật hoặc request thay state ngoài kế hoạch.
- [ ] Những routes chưa quan sát được ghi `NOT_ASSESSED`, không gắn safe.

### 51.3. Khi hoàn tất và bàn giao

- [ ] Evidence có origin, browser version/profile, Burp version, proxy host/port.
- [ ] Evidence có source SHA/build digest của target khi liên quan remediation.
- [ ] Không có bearer token, session cookie hoặc private key trong ticket/repo.
- [ ] Mỗi kết luận phân biệt setup status với vulnerability findings.
- [ ] Nếu gặp TLS warning, đã triage đúng chặng, không tự khẳng định lỗ hổng target.
- [ ] Không dùng Burp's browser capture để suy toàn bộ browser/OS policies.
- [ ] Có owner và hành động tiếp theo cho vấn đề proxy/CA thật sự chưa giải quyết.
- [ ] Đã đóng phiên test/revoke synthetic tokens nếu cần.
- [ ] Đã xóa hoặc bảo vệ project/history/export theo retention policy.
- [ ] Đã remove Burp CA trust khỏi test profile/OS trust store từng chỉnh.
- [ ] Browser cá nhân không bị đổi proxy/CA/trust settings.
- [ ] CI/CD nhận `PASS` chỉ cho **khả năng quan sát đúng phạm vi**, không suy DAST toàn diện.
- [ ] Những security tests cần thêm được ghi rõ: Semgrep, CodeQL, ZAP hoặc API/browser tests.

## 52. Tổng kết

**Cấu hình proxy và chứng thư trong trình duyệt kiểm thử riêng** là bước đầu tiên để có một bằng chứng DAST đáng tin với **Burp Suite**. Trình duyệt phát sinh HTTP(S) traffic, **Burp Proxy listener** nhận và chuyển tiếp các request, còn **HTTP history** giúp người kiểm thử đọc method, URL, headers, cookie và response đã quan sát. Với HTTPS, browser cần **tin đúng public CA certificate của Burp trong môi trường test** để xác minh chứng thư do proxy trình bày — **không tắt TLS verification, không xuất private key và không cài trust rộng hơn cần thiết**.

Thực hành tốt nhất là bắt đầu với **Burp's browser tích hợp** nếu có, hoặc tạo **Firefox profile riêng** khi cần cấu hình thủ công; với Chrome/Edge phải xem nguy cơ OS-wide trust. Khắc phục sự cố theo chuỗi **listener/network → proxy routing → TLS trust → HTTP History → authenticated coverage** và kết thúc bằng **thu hồi CA/session/project artifacts**. **Browser tải trang được chưa đủ; chỉ một request đã xuất hiện trong Burp History với đúng response marker và TLS hợp lệ mới chứng minh kênh quan sát đạt mục tiêu lab.**

Trong **DEVSECOPS_SAST_DAST**, bước thiết lập này giúp Burp cung cấp dữ liệu DAST của ứng dụng đang chạy, để nhóm kết hợp với **Semgrep/CodeQL** nhằm tìm nguyên nhân từ code và với **OWASP ZAP/API regression tests** khi cần đánh giá hành vi/quality gate trong CI/CD. **Một môi trường kiểm thử riêng và một chuỗi chứng thư được quản lý đúng sẽ cho kết quả đáng tin hơn việc vượt qua cảnh báo certificate bằng bất kỳ giá nào.**
