# Khởi tạo phiên ZAP và cấu hình proxy cho ứng dụng thử nghiệm

Hãy hình dung một đội vừa cài OWASP ZAP và muốn thử bảo mật ứng dụng Java/Spring Boot trong môi trường staging. Developer mở trình duyệt, đăng nhập, truy cập API và nhìn thấy các màn hình hoạt động bình thường. Trong ZAP, bảng **History** lại trống. Người mới học có thể nghĩ “ứng dụng không có lỗ hổng”, nhưng thực tế chưa có HTTP request nào đi qua proxy. Nếu chuyển ngay sang chạy active scan, nhóm vừa có nguy cơ gây tác động lên ứng dụng, vừa không biết scanner có đang nhìn đúng host, phiên đăng nhập và dữ liệu thử hay không.

Bài học này giải quyết phần nền tảng đó: **khởi tạo một phiên ZAP, cấu hình luồng browser/application → ZAP proxy → ứng dụng thử nghiệm, xác minh request đi qua proxy và thiết lập phạm vi trước khi quét**. Trong chương **DAST với ZAP**, đây là thao tác đầu tiên để có thể thu thập bằng chứng runtime có giá trị.

Trong module **DEVSECOPS_SAST_DAST**, người học phân biệt **SAST** (phân tích mã nguồn) và **DAST** (kiểm tra ứng dụng đang chạy), đồng thời thực hành Semgrep, CodeQL, OWASP ZAP và tích hợp kiểm tra vào CI/CD. Semgrep/CodeQL có thể chỉ ra một đường dữ liệu đáng ngờ trong source; ZAP cho phép quan sát HTTP request/response của build đang chạy, nhưng chỉ khi proxy, target, context, session và quyền kiểm thử được cấu hình đúng. **ZAP không thay thế SAST; một lượt quét ZAP “0 alerts” không chứng minh ứng dụng không có lỗ hổng.**

**Ghi chú ngữ cảnh từ người giao việc:** bài học được giao trước đó đã được xác minh có trạng thái `WRITTEN` và Markdown không rỗng trên filesystem. Bài hiện tại là một bài mới, độc lập; hướng dẫn sau đây không chỉnh sửa hay suy đoán nội dung bài trước.

> **Phạm vi an toàn:** chỉ sử dụng ứng dụng lab/staging mà bạn được phép kiểm thử, tài khoản test riêng và dữ liệu giả. Không tự gắn proxy vào lưu lượng người dùng thật, không bắt cookie/token của người khác, không chạy active scan trên production hoặc host ngoài phạm vi. Ví dụ địa chỉ `*.example.test` chỉ là tên minh họa, không tự có DNS; ví dụ loopback cần chạy ứng dụng lab thật tại cổng được nêu.

## 1. Kết quả cần đạt

Hoàn thành bài này, bạn có thể:

1. Giải thích vai trò của **ZAP HTTP(S) proxy**, **ZAP session**, **Context** và **HTTP authentication session** mà không nhầm lẫn chúng.
2. Khởi chạy ZAP Desktop và chọn **phiên tạm hoặc phiên lưu trên đĩa** theo nhu cầu.
3. Kiểm tra địa chỉ/cổng proxy listener và tránh xung đột cổng với ứng dụng thử nghiệm.
4. Cho trình duyệt đi qua ZAP bằng **trình duyệt do ZAP khởi chạy** hoặc cấu hình proxy thủ công.
5. Xác minh HTTP và HTTPS có được quan sát trong **History/Sites**, biết xử lý vấn đề chứng chỉ lab và proxy bypass.
6. Tạo Context và giới hạn host/route đúng phạm vi; phân biệt **in scope** với việc chỉ vô tình xuất hiện trong History.
7. Kiểm tra phiên đăng nhập, role/tenant và positive control để tránh scanner chỉ quét trang login.
8. Dùng một lệnh cURL đi qua proxy để đối chiếu lưu lượng, trạng thái response và dữ liệu bảo mật cơ bản.
9. Lưu và bảo vệ ZAP session/report mà không phát tán cookie, token, dữ liệu cá nhân hoặc source nhạy cảm.
10. Nhận diện lỗi cấu hình thường gặp, dừng đúng khi ứng dụng không khỏe và chuẩn bị nền cho DAST trong CI/CD.

## 2. Hiểu đường đi của request trước khi cấu hình

### 2.1. Mô hình proxy trung gian

ZAP là một **intercepting HTTP(S) proxy** có thể nhận request của trình duyệt hoặc HTTP client, gửi tiếp đến ứng dụng đích và quan sát response. Trong lab cơ bản:

```mermaid
flowchart LR
    B["Browser / HTTP client trong lab"] -->|"HTTP(S) proxy 127.0.0.1:8080"| Z["OWASP ZAP"]
    Z -->|"Yêu cầu được chuyển tiếp"| A["Lab app 127.0.0.1:3000"]
    A -->|"HTTP response"| Z
    Z -->|"HTTP response tới client"| B
    Z -.-> H["History / Sites / Passive alerts"]
```

Hai cổng 8080 và 3000 là **ví dụ**. Cổng 8080 thường được dùng cho proxy ZAP cục bộ, nhưng phải đọc listener thực trong phiên của bạn; cổng 3000 chỉ hoạt động nếu ứng dụng lab có server đang lắng nghe tại đó.

ZAP chỉ nhìn thấy traffic **thực sự đi qua proxy**. Việc mở ZAP cùng lúc với browser không tự chuyển mọi request qua ZAP. Ngược lại, khi ZAP thấy một request, điều đó chỉ cho biết request đã được quan sát, **chưa xác nhận một chức năng đã được kiểm thử bảo mật đầy đủ**.

### 2.2. Bốn khái niệm dễ nhầm

| Khái niệm | Vai trò | Không nên nhầm với |
| --- | --- | --- |
| **ZAP session** | Dữ liệu làm việc của ZAP: Sites, History, alerts và một phần cấu hình/trạng thái liên quan theo phiên bản | Phiên đăng nhập của người dùng |
| **Proxy listener** | Host/port mà browser/client gửi HTTP(S) request qua ZAP | Host/port ứng dụng đích |
| **Context** | Tập các URL, công nghệ, authentication/users và chính sách áp dụng cho phạm vi app | Toàn bộ Sites tree hoặc “mọi URL đã thấy” |
| **HTTP auth/session** | Cookie/token/SSO state cho một người dùng test trên app | File session của ZAP |

Ví dụ: lưu một file ZAP session không bảo đảm cookie login còn hợp lệ ngày hôm sau. Ngược lại, browser vẫn có cookie hợp lệ không bảo đảm ZAP đã được cấu hình proxy hoặc Context đã nhận diện đúng role.

### 2.3. Passive scanning và active scanning

- **Passive scanning** phân tích request/response đã quan sát, thường không tự phát sinh các payload tấn công vào ứng dụng. Nó phù hợp để bắt đầu khám phá lab, nhưng vẫn thu dữ liệu nhạy cảm từ traffic.
- **Active scanning** chủ động gửi request kiểm tra các giả thuyết lỗ hổng. Hoạt động này có thể thay đổi dữ liệu, làm tăng tải hoặc gây lỗi, nên chỉ thực hiện sau khi có phê duyệt, scope, fixture, giới hạn rate/time và điều kiện dừng.
- **Crawling/spider/AJAX spider** có thể tự gửi request mới và có thể kích hoạt state-changing routes trong một số ứng dụng. Không xem nó tương đương việc chỉ quan sát thủ công.

**Ở bài học khởi tạo proxy, chưa cần active scan.** Mục tiêu kiểm tra ban đầu là có lưu lượng đúng và có khả năng xác minh điều kiện thử.

## 3. Chuẩn bị lab và nhận diện topology

### 3.1. Hai thành phần bắt buộc và một thành phần tùy chọn

Tối thiểu:

- **ZAP Desktop** trên máy lab hoặc một instance ZAP được phê duyệt, với listener cục bộ.
- **Ứng dụng thử nghiệm** đang chạy tại URL mà bạn được phép truy cập, ví dụ `http://127.0.0.1:3000`.
- **Trình duyệt hoặc HTTP client**: có thể dùng browser do ZAP khởi chạy, Firefox/Chromium cấu hình proxy thủ công hoặc cURL.

Ứng dụng có đăng nhập thì cần thêm tài khoản test, dữ liệu giả, role/tenant và cách reset fixture; không dùng credential thật của người dùng.

### 3.2. Bảng cấu hình mẫu

| Thành phần | Giá trị minh họa | Dùng để |
| --- | --- | --- |
| Ứng dụng lab | `http://127.0.0.1:3000` | HTTP target |
| ZAP proxy listener | `127.0.0.1:8080` | Điểm browser/client gửi qua |
| API kiểm tra sức khỏe | `GET /health` | Xác minh app còn sẵn sàng |
| API xác thực test | `GET /api/me` | Xác minh subject/role/tenant |
| Tên Context | `lab-orders-context` | Định nghĩa phạm vi thuộc app |
| Browser profile | Profile test riêng do ZAP quản lý hoặc profile tạm | Tránh mang cookie/cert thật |
| ZAP session | `orders-lab-session` trong vùng riêng tư | Lưu bằng chứng thực hành |

Các đường dẫn `/health` và `/api/me` chỉ dùng nếu ứng dụng thử nghiệm thực sự cung cấp. Nếu app khác, thay bằng endpoint an toàn có **oracle** tương ứng. Không tạo kết luận sức khỏe từ một endpoint không có trong app.

### 3.3. Kiểm tra quyền và an toàn trước khi mở ZAP

- Xác nhận **target host, network, method và dữ liệu** được owner cho phép.
- Kiểm tra cổng ứng dụng đã chạy và cổng proxy dự định không bị app khác sử dụng.
- Dùng sandbox tách khỏi production, với dữ liệu synthetic.
- Xác định những endpoint không được gọi: xóa dữ liệu thật, gửi email/webhook ngoài, tạo thanh toán, thay đổi quyền thật.
- Lập giới hạn request, thời gian, health và cách cleanup nếu định mở rộng sang scan tự động.
- Chọn vị trí lưu session/report có quyền truy cập hẹp.
- Không bật **API điều khiển ZAP** cho mạng công khai hoặc không được xác thực chỉ để tiện kết nối.

### 3.4. Loopback trên Docker và máy host là hai nơi khác nhau

Nếu ZAP chạy trong **container**, địa chỉ `127.0.0.1` trong container trỏ tới **chính container**, không tự trỏ tới ứng dụng chạy trên host. Nếu browser chạy trên host và proxy nằm trong container, cần xuất listener có giới hạn và dùng địa chỉ/port mapping phù hợp; nếu ứng dụng chạy container khác, dùng tên service/network mà ZAP container có thể truy cập.

Không mở rộng listener thành `0.0.0.0` không kiểm soát hoặc publish port ra mạng chung chỉ để xử lý sự cố loopback. Cần firewall, bind phù hợp, network segmentation và quyền. Bài này ưu tiên **ZAP Desktop trên cùng máy lab với browser** để giảm phức tạp topology.

## 4. Khởi tạo ZAP Desktop và phiên làm việc

### 4.1. Mở ZAP và kiểm tra môi trường

Khởi động OWASP ZAP bằng bản đã được tổ chức/lab phê duyệt. Giao diện Desktop và tên menu có thể khác theo phiên bản, OS hoặc add-on. Các vùng thường gặp gồm:

1. **Sites**: cây host/URL mà ZAP đã nhận diện từ traffic.
2. **History**: những HTTP request/response được ZAP quan sát.
3. **Request/Response**: nội dung của mục được chọn.
4. **Alerts**: cảnh báo do passive/active rules tạo.
5. **Quick Start**: bắt đầu thao tác khám phá hoặc khởi chạy browser được hỗ trợ.
6. **Options**: cấu hình proxy listener, network, certificates, browser và những khả năng khác.

Không cần dùng mọi tab ngay. Chỉ cần nhìn thấy **History**, nhận biết **proxy listener** và có một **session** với tên/phạm vi rõ.

### 4.2. Chọn phiên tạm hay phiên được lưu

Khi ZAP hỏi về việc persist session hoặc cách lưu làm việc, lựa chọn phụ thuộc mục đích:

| Loại phiên | Phù hợp | Lưu ý |
| --- | --- | --- |
| **Temporary / không persist** | Bài thử nhanh, traffic không cần lưu lâu | Dữ liệu phiên có thể mất khi đóng ZAP |
| **Persisted / lưu trên đĩa** | Bài thực hành cần đối chiếu History/alerts, ghi bằng chứng | Chọn đường dẫn được bảo vệ, dung lượng có thể tăng |
| **Phiên đã lưu được mở lại** | Tiếp tục phân tích một run được phép | Phân biệt chứng cứ cũ với traffic mới |

Một phiên lưu có thể chứa URL nội bộ, cookie/session headers và request/response bodies. **Không commit file phiên vào repository** hoặc đính kèm vào ticket mở rộng quyền. Tên file phiên không bảo đảm dữ liệu đã được redact.

### 4.3. Đặt tên và ghi metadata

Ví dụ một phiếu ghi nhận, **không phải một file thực mà ZAP tự tạo**:

```yaml
lab_run_id: "zap-proxy-intro-001"
session_label: "orders-lab-session"
operator: "test-engineer"
environment: "isolated-local-lab"
target_base_url: "http://127.0.0.1:3000"
proxy_listener: "127.0.0.1:8080"
source_revision: "<commit-if-known>"
deployed_build_ref: "<build-if-known>"
allowed_actions: ["manual-browsing", "passive-observation"]
active_scan_approved: false
created_at_utc: "<actual-time>"
```

Metadata giúp phân biệt lần thử hôm nay với một file History của tuần trước. Nếu chưa có build digest, ghi **NOT_CAPTURED**; đừng đoán build từ tên nhánh.

### 4.4. Persist và mở lại session đúng mục đích

Khi muốn lưu, dùng thao tác lưu/persist session được ZAP Desktop cung cấp trong phiên bản đang chạy (thường trong luồng khởi tạo session hoặc menu File). Trước khi đóng:

1. Đảm bảo không còn thao tác scan đang chạy.
2. Xác nhận History không chứa dữ liệu người dùng thật.
3. Ghi run ID và vị trí lưu trong vùng có quyền.
4. Kiểm tra việc lưu thành công theo cách phiên bản ZAP hỗ trợ.
5. Nếu mở lại, ghi rõ phần nào là lịch sử cũ và phần nào là yêu cầu mới.

**Không nhầm lưu session với export sanitized report**: hai mục tiêu có yêu cầu quyền và retention khác nhau.

## 5. Thiết lập proxy listener của ZAP

### 5.1. Tìm nơi chỉnh listener

Trong ZAP Desktop, mở **Tools → Options** rồi tìm cấu hình **Network → Local Servers/Proxies** ở các phiên bản mới hoặc mục **Local Proxies** trong những giao diện cũ hơn. Tên và cách bố trí có thể khác; mục tiêu là tìm listener HTTP proxy thực, không phải cấu hình upstream proxy hay API key.

Trước tiên đọc cấu hình hiện tại. Một listener lab thông thường:

```text
Listener address: 127.0.0.1
Listener port: 8080
Enabled: true
Purpose: local browser/client HTTP(S) interception
```

Nếu đã có listener khác, không tự tạo listener trùng cổng. Cần **một endpoint proxy thực sự đang lắng nghe** và không xung đột với app.

### 5.2. Phân biệt ba địa chỉ quan trọng

| Loại địa chỉ | Ví dụ | Ai sử dụng |
| --- | --- | --- |
| **Proxy listener** | `127.0.0.1:8080` | Browser gửi request cho ZAP |
| **Target app** | `127.0.0.1:3000` | ZAP kết nối tới ứng dụng |
| **Upstream proxy (nếu có)** | Proxy tổ chức đã được phê duyệt | ZAP sử dụng khi cần đi ra mạng qua tầng khác |

Nếu cấu hình browser dùng `127.0.0.1:3000` làm proxy, có thể request lỗi vì ứng dụng không phải proxy. Nếu ZAP cấu hình listener trên 3000 và app cũng dùng 3000, một trong hai không thể bind đúng.

### 5.3. Vì sao nên bind loopback trong lab?

Bind trên `127.0.0.1` chỉ cho phép các client cục bộ tiếp cận listener theo cấu hình mạng thường gặp. Bind trên địa chỉ mọi interface có thể mở proxy ra host khác, biến nó thành **điểm trung chuyển có thể bị lạm dụng**, nhất là khi instance còn có API quản trị.

Trong nhóm dùng container/remote lab, đôi khi cần cho phép kết nối từ host khác. Khi ấy phải có **mạng cô lập, firewall, authentication/authorization của các điểm điều khiển khi có thể, access logs và scope**; không biến listener thành dịch vụ công khai.

### 5.4. Các nguyên nhân listener không chạy

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra tiếp |
| --- | --- | --- |
| ZAP báo port in use | App/proxy khác đã bind 8080 | Đổi listener sang cổng trống được phê duyệt |
| Browser báo proxy connection refused | ZAP chưa chạy, listener disabled hoặc sai host/port | Kiểm tra địa chỉ thực trong Options |
| Browser trên host không chạm ZAP container | Loopback trỏ tới sai network namespace | Kiểm tra container publish/network |
| ZAP có listener nhưng không tới target | App chưa chạy, DNS/firewall, upstream proxy sai | Test target direct từ nơi ZAP chạy |
| ZAP thấy traffic ngoài phạm vi | Browser profile dùng chung hoặc toàn hệ thống bị ép proxy | Tạo profile test, dừng browsing không liên quan |

Không tự disable firewall/anti-malware hoặc phơi proxy ra Internet để “sửa” lỗi kết nối. Hãy xác nhận đúng topology và quyền.

## 6. Cho trình duyệt đi qua proxy

### 6.1. Cách ưu tiên: trình duyệt được ZAP khởi chạy

Với ZAP Desktop có tích hợp browser được hỗ trợ, một cách ít lỗi là:

1. Mở tab **Quick Start**.
2. Chọn luồng **Manual Explore** (hoặc tên tương đương theo phiên bản).
3. Nhập URL **ứng dụng lab đã được cho phép**, ví dụ `http://127.0.0.1:3000`.
4. Chọn browser đã được cài và ZAP hỗ trợ.
5. Khởi chạy từ ZAP, **không phải một browser profile thường đang dùng cho tài khoản cá nhân**.
6. Truy cập một endpoint read-only có response dễ nhận diện.
7. Quan sát **History** có request và response tương ứng.

Cách này thường giúp ZAP cấu hình proxy và chứng chỉ cần thiết cho browser nó quản lý, giảm lỗi proxy bypass/certificate so với cấu hình thủ công. Tuy nhiên **vẫn phải xác minh bằng History**; đừng suy rằng bấm Launch nghĩa là toàn bộ traffic đã đi đúng đường.

Tùy phiên bản, hệ điều hành và add-ons, chức năng launch browser có thể không khả dụng hoặc yêu cầu setup webdriver/browser. Khi đó dùng phương án thủ công dưới đây.

### 6.2. Cách thủ công: browser dùng HTTP proxy ZAP

Trong browser/profile dành riêng cho lab, tìm phần **Network/Proxy Settings**. Đặt:

```text
HTTP proxy host: 127.0.0.1
HTTP proxy port: 8080
HTTPS/SSL proxy: same ZAP host and port, if browser asks separately
SOCKS proxy: not needed for this HTTP(S) lab
Bypass / No Proxy for: review carefully for the target
```

Firefox thường cung cấp cấu hình proxy ở phần Network Settings; browser Chromium có thể dựa vào proxy setting của hệ điều hành hoặc policy/browser launch options. Các giao diện thay đổi theo phiên bản; đừng coi một đường menu cứng là luôn đúng.

**Điểm dễ quên:** nhiều browser và môi trường có danh sách **proxy bypass cho localhost, 127.0.0.1, intranet hosts**. Nếu ứng dụng lab ở loopback và browser tự bypass proxy, ZAP sẽ không thấy request dù browser mở trang thành công. Cần xem setting tương ứng của **profile lab** hoặc dùng browser do ZAP khởi chạy; không làm thay đổi proxy toàn hệ thống một cách tùy tiện.

### 6.3. Tránh ảnh hưởng browsing cá nhân

Một số cấu hình proxy theo hệ điều hành áp dụng tới nhiều ứng dụng, không chỉ browser lab. Điều đó có thể làm ZAP vô tình thu email, SSO doanh nghiệp, URL quản trị hoặc traffic cá nhân, gây rủi ro dữ liệu.

Ưu tiên:

- browser profile **tạm, cô lập**, không có password manager/token thật;
- browser được ZAP launch tự cấu hình;
- chỉ mở target lab và các tài nguyên nằm trong quyền quan sát;
- tắt proxy sau thực hành và kiểm tra browser đã quay về cấu hình ban đầu;
- không lưu phiên chứa cookie thật khi không cần.

Nếu bắt buộc dùng cấu hình system proxy, cần hiểu chính xác các app bị ảnh hưởng, tránh sử dụng ngoài lab và có cách restore.

### 6.4. Một thử nghiệm HTTP đủ để xác minh kết nối

Giả sử lab app thực sự trả JSON cho:

```http
GET /health HTTP/1.1
Host: 127.0.0.1:3000
Accept: application/json
```

Khi đi qua proxy, ZAP **History** nên có một entry tương ứng, cho xem được request và response. Nếu app trả `404` vì không có route, đó không phải bằng chứng proxy lỗi; nhưng **không nên dùng 404 làm oracle sức khỏe**. Chọn một endpoint thật với expected status/schema.

Một kết quả kiểm chứng tốt là:

```text
Browser URL: http://127.0.0.1:3000/health
ZAP History: GET /health, host 127.0.0.1:3000
HTTP response: 200
Content-Type: application/json
Body: expected synthetic health data
Timestamp: within current lab run
```

Các giá trị giả định này chỉ đạt nếu ứng dụng có đúng endpoint. **Một status 200 từ trang login HTML hoặc một error page không chứng minh API đã chạy đúng.**

### 6.5. Cách xử lý khi browser mở được app nhưng ZAP trống

Chẩn đoán theo thứ tự:

1. ZAP listener có đúng `127.0.0.1:8080` và enabled?
2. Browser đang dùng đúng **profile** được cấu hình?
3. Có proxy bypass cho localhost/internal host?
4. Browser đang dùng PAC/system settings hoặc một proxy extension khác?
5. URL request có khác hostname/port bạn nghĩ?
6. Có VPN/network policy thay đổi routing?
7. Có service worker/cache trả response mà **không phát request network mới**?
8. Nếu gọi từ ứng dụng Node/mobile/CLI, **client đó** đã dùng proxy chưa hay chỉ browser dùng?

Dùng test với cURL ở phần sau để phân biệt vấn đề **browser proxy** với vấn đề **ZAP listener**. Không mặc định một browser tab hiển thị trang là bằng chứng ZAP đã quan sát được.

## 7. HTTPS: proxy, chứng chỉ CA và ranh giới tin cậy

### 7.1. Vì sao HTTPS khác HTTP?

Với HTTPS, browser thường tạo kết nối qua HTTP proxy bằng phương thức **CONNECT** tới host đích. Để xem request/response ở tầng HTTP của một kết nối TLS, ZAP có thể thực hiện **TLS interception** trong lab, trình bày một chứng chỉ cho browser. Browser phải tin **CA dành riêng cho ZAP** tương ứng thì traffic mới được quan sát mà không gặp cảnh báo trust.

Nếu browser không tin CA, bạn có thể thấy lỗi chứng chỉ thay vì trang chạy. Điều này **không có nghĩa ứng dụng HTTPS có lỗ hổng**; đó có thể là vấn đề cấu hình proxy/test trust.

### 7.2. Cách ít rủi ro hơn: browser do ZAP quản lý

Khi có thể, dùng browser được ZAP khởi chạy trong **profile test riêng** để ZAP thiết lập proxy và chứng chỉ phù hợp theo khả năng phiên bản. Kiểm tra HTTPS request xuất hiện trong History và response đúng target. Không cần import CA của ZAP vào kho chứng chỉ tin cậy toàn hệ điều hành chỉ để thực hành.

### 7.3. Khi cần cấu hình CA thủ công

Với browser lab riêng:

1. Tìm trong **Tools → Options** của ZAP phần quản lý **Server Certificates / Dynamic SSL Certificates** hoặc mục chứng chỉ tương ứng phiên bản.
2. Xuất **CA certificate** của instance ZAP mà bạn đang dùng.
3. Import vào **trust store của profile browser lab** theo hướng dẫn browser; chỉ chấp thuận chứng chỉ CA test trong môi trường cô lập.
4. Truy cập một HTTPS target **đã được cấp quyền** qua proxy.
5. Xác minh target/response thực trong ZAP History và browser.
6. Sau thực hành, gỡ CA khỏi profile test hoặc xóa profile test; không chia sẻ private key/CA materials cho người khác.

Không giải quyết lỗi certificate bằng cách **tắt toàn bộ xác minh TLS** của ứng dụng hoặc import CA không kiểm soát vào thiết bị làm việc chung. Thao tác tin một CA interception có thể cho phép giải mã traffic HTTPS của profile đó; phải giới hạn nơi tin cậy.

### 7.4. Các giới hạn HTTPS cần biết

| Tình huống | Triệu chứng | Hướng xử lý an toàn |
| --- | --- | --- |
| CA ZAP chưa được trust | Browser báo TLS/certificate error | Dùng browser do ZAP launch hoặc import CA vào profile test |
| Chứng chỉ cũ sau khi ZAP CA đổi | HTTPS từng chạy nay báo lỗi | Kiểm tra đúng CA của instance hiện tại, không bỏ verification |
| Certificate pinning ở client | Client từ chối interception | Dùng test build có quyền cấu hình hoặc phương pháp khác |
| Mutual TLS (mTLS) | Client/server auth đặc biệt, CONNECT lỗi | Kiểm tra chính sách client certificate và khả năng được hỗ trợ |
| HSTS và browser policy | Browser không cho bypass warning | Sửa trust setup, không cố ép bypass security |
| Proxy TLS tới target lỗi | ZAP thấy CONNECT nhưng không có HTTP bên trong | Kiểm tra TLS support, DNS, trust, policy |
| Browser/SPA có WebSocket | HTTP handshake thấy nhưng message chưa đủ bằng chứng | Dùng công cụ/tab tương ứng nếu được hỗ trợ, xác minh flow |

**Không hứa mọi TLS/mTLS/client pinning đều có thể bị ZAP giải mã**. Nếu không thể chặn hợp lệ, ghi giới hạn coverage và chọn phương pháp kiểm thử được cấp quyền khác.

### 7.5. Phân biệt target certificate và ZAP certificate

Khi browser đang dùng HTTPS interception, chứng chỉ mà browser trực tiếp thấy có thể do **ZAP trình bày trong lab**, trong khi ZAP kết nối TLS riêng tới target. Vì vậy khi đánh giá **cấu hình chứng chỉ của server thật**, không nên suy mọi thuộc tính từ chứng chỉ proxy hiển thị ở browser. Cần có bài kiểm tra TLS trực tiếp hoặc chứng cứ từ kết nối ZAP→server/kiểm tra chuyên biệt.

Tương tự, một browser có trust ZAP CA không làm cho CA đó trở thành CA công cộng của ứng dụng. Phân biệt đúng hai chặng TLS tránh kết luận sai về cấu hình server.

## 8. Kiểm tra traffic bằng cURL trước khi debug browser phức tạp

### 8.1. Lệnh mẫu qua proxy HTTP

Giả sử app lab đã chạy ở `127.0.0.1:3000` và ZAP listener ở `127.0.0.1:8080`. Trên môi trường có cURL:

```bash
curl --proxy http://127.0.0.1:8080 \
  --noproxy "" \
  --max-time 10 \
  --header "X-Lab-Trace: zap-intro-001" \
  --header "Accept: application/json" \
  --include \
  http://127.0.0.1:3000/health
```

Trên PowerShell, có thể dùng **curl.exe** để tránh nhầm với alias hoặc cmdlet ở một số cấu hình Windows:

```powershell
curl.exe --proxy http://127.0.0.1:8080 --noproxy "" --max-time 10 --include http://127.0.0.1:3000/health
```

Ý nghĩa:

- `--proxy` chỉ định endpoint ZAP.
- `--noproxy ""` yêu cầu cURL không bỏ qua proxy vì cấu hình bypass (đặc biệt đối với loopback; hành vi phụ thuộc phiên bản cURL).
- `--max-time` tránh treo vô hạn khi target/proxy lỗi.
- `X-Lab-Trace` là header lab giả giúp tìm request trong History, không chứa secret.
- `--include` hiển thị response headers để xem status và Content-Type.

Không thêm session token, password hoặc dữ liệu khách hàng vào lệnh mẫu. Dữ liệu trong command line có thể xuất hiện trong shell history hoặc logs.

### 8.2. Đối chiếu direct và proxied request

So sánh hai đường:

```bash
# Direct: kiểm tra app có thể truy cập được từ máy chạy client.
curl --noproxy "*" --max-time 10 --include http://127.0.0.1:3000/health

# Proxied: kiểm tra ZAP listener và ứng dụng cùng hoạt động.
curl --proxy http://127.0.0.1:8080 --noproxy "" \
  --max-time 10 --include http://127.0.0.1:3000/health
```

Kết quả diễn giải:

| Direct | Proxied | Kết luận sơ bộ |
| --- | --- | --- |
| Thành công | Thành công, ZAP History có request | Luồng proxy cơ bản đạt |
| Thành công | Connection refused ở proxy | Listener sai host/port/chưa chạy |
| Thành công | ZAP nhận request nhưng upstream fail | Kiểm tra ZAP→target/DNS/network |
| Thất bại | Thất bại | Kiểm tra ứng dụng trước, không đổ lỗi ZAP |
| Thành công | Thành công nhưng History trống | Kiểm tra đúng instance, bypass và timestamp/run |

Đây là chẩn đoán **khả năng định tuyến**, chưa phải bài test lỗ hổng. Nếu bạn thấy 200 nhưng body là login HTML, cần kiểm tra auth/fixture ở phần sau.

### 8.3. Kiểm tra HTTPS mà không làm yếu bảo mật

Nếu test HTTPS, hãy dùng browser lab có CA ZAP được trust đúng hoặc cURL có cơ chế CA được cấp quyền. **Không lấy cờ bỏ xác minh TLS (insecure/skip verify) làm giải pháp mặc định**; nó có thể che cấu hình chứng chỉ sai và làm sai giá trị kiểm thử.

Cũng không suy từ một HTTP response thành công rằng ZAP đã decrypt được HTTPS application traffic: kiểm tra entry trong History và request/response đã được quan sát đúng.

### 8.4. Tách lỗi client khỏi lỗi ứng dụng

Nếu cURL báo proxy refused, chưa gửi request vào ứng dụng; hãy kiểm tra listener. Nếu ZAP History có request với response 503, có thể ứng dụng hoặc upstream unhealthy. Nếu browser thành công mà cURL fail, khác biệt có thể do **cookie, certificate trust, DNS, proxy bypass hoặc headers**.

Để gỡ lỗi, so sánh **client, target URL, proxy host/port, thời điểm, network namespace và auth state**. Không đổi nhiều biến cùng lúc rồi kết luận một nguyên nhân.

## 9. Kiểm tra Sites và History theo một hành trình ứng dụng

### 9.1. Đừng chỉ mở homepage

Một ứng dụng web hiện đại có thể gồm HTML shell, JavaScript bundles, API, authentication redirects, background polling, GraphQL/WebSocket và các route thay đổi state. Truy cập homepage có thể chỉ khiến ZAP thấy vài asset công khai, trong khi API nhạy cảm nằm sau đăng nhập.

Một hành trình lab **chỉ đọc**, có thể gồm:

1. Mở root của lab app, xác nhận đúng host và build.
2. Gọi health/status endpoint được phép.
3. Đăng nhập bằng tài khoản test nếu lab có auth.
4. Gọi một API an toàn có expected JSON/schema và test fixture.
5. Mở một màn hình cần quyền đọc cụ thể.
6. Xem cả request thành công và request bị từ chối **có chủ đích**.
7. Kiểm tra History, Site tree và những alert passive đã xử lý.

Chỉ thực hiện các bước mà lab hỗ trợ và nằm trong scope. Không cố “thử hết nút” nếu màn hình có hành động xóa, đổi quyền hoặc tạo giao dịch ngoài fixture.

### 9.2. Những thông tin cần đọc từ một History entry

| Trường | Câu hỏi cần trả lời |
| --- | --- |
| Time / request ID | Request này thuộc run hiện tại hay session cũ? |
| Method, scheme, host, port | Đúng target host/protocol/method? |
| Path + query | Đúng endpoint và API version cần thử? |
| Request headers | Có Accept, Content-Type, auth context phù hợp? |
| Request body | Có fixture giả đúng schema, không lộ dữ liệu thật? |
| Response status | 200/302/401/403/404/429/5xx có đúng kỳ vọng? |
| Response Content-Type | API JSON hay bị chuyển về HTML login? |
| Response body/schema | Có response business đúng thay vì trang lỗi? |
| Redirect chain | Có chuyển sang IdP/host khác không? |
| Passive alerts | Rule nào phát hiện điều gì, độ tin cậy ra sao? |

Một response `200` với body là login page có thể làm scanner **hiểu nhầm đã vào API**, nhất là khi redirect được client tự theo. Với API bảo vệ, kiểm tra subject/role/tenant và content type/schema, không chỉ status.

### 9.3. Sites tree không phải “số lượng route đã test”

Sites tree có thể hiển thị host và những đường dẫn được ZAP nhận diện; nó không bảo đảm đã thử:

- đủ mọi HTTP method;
- đủ các request bodies và Content-Type;
- đủ user roles/tenants;
- từng API version;
- từng workflow state;
- response có authentication thật;
- business authorization invariants.

Một mục trong Sites tree chỉ là **quan sát/khám phá cấu trúc**, không phải proof of coverage của một security test.

### 9.4. Chờ passive scan hoàn thành trước khi báo cáo

Passive scan có thể xử lý các HTTP messages bất đồng bộ. Vì vậy ngay sau khi một request xuất hiện trong History, không nên kết luận “không có passive alert” nếu các tác vụ phân tích còn đang xử lý.

Trước khi lưu report, xem **tiến độ/trạng thái các tác vụ passive scanning** mà phiên bản ZAP hỗ trợ và ghi mốc thời gian. Dù queue đã xong và không có alert, kết luận đúng vẫn là **không có cảnh báo khớp với những rules/traffic đã quan sát**, không phải không có lỗ hổng.

### 9.5. Traffic bị lưu trong browser cache/service worker

Một SPA có thể trả nội dung từ cache hoặc service worker; việc bấm một màn hình không bảo đảm có request HTTP mới qua proxy. Để xác minh, quan sát network panel của browser test và History của ZAP, đồng thời dùng endpoint an toàn có response thay đổi/trace ID nếu app hỗ trợ.

Không xóa bừa dữ liệu ứng dụng thật hoặc tắt mọi cơ chế bảo mật browser để “ép có request”. Dùng một profile lab và thực hiện kiểm tra với hành vi dự kiến của app.

## 10. Tạo Context và giới hạn phạm vi được kiểm thử

### 10.1. Vì sao Context quan trọng?

Một browser vào app có thể tải CDN, identity provider, analytics endpoint hoặc favicon từ host ngoài. ZAP có thể nhìn thấy traffic ấy khi proxy đang hoạt động, nhưng **thấy được không có nghĩa được phép kiểm thử chủ động**.

Context giúp nhóm mô tả **những URL thuộc ứng dụng cần đánh giá**, loại trừ những URL không thuộc scope, và ở các cấu hình phù hợp quản lý authentication, users, technologies hoặc session handling. Đặt in-scope là bước bắt buộc trước khi cân nhắc scan chủ động.

### 10.2. Cách tạo Context thực hành

Trong ZAP Desktop, sau khi đã có một URL thuộc lab trong **Sites**, một số phiên bản hỗ trợ nhấp phải vào host/URL và chọn **Include in Context → New Context** (hoặc chỉnh Context Properties trong UI). Sau đó:

1. Đặt tên dễ nhận diện, ví dụ `lab-orders-context`.
2. Xem các URL patterns được thêm; đừng chỉ tin auto-generated pattern.
3. Chỉnh **include** chỉ chứa host/path được phép.
4. Thêm **exclude** cho đường ngoài scope và những hành động không được thử.
5. Kiểm tra context có nhận đúng API và app routes nhưng không bao trùm SSO/CDN ngoài quyền.
6. Đặt **in-scope** theo chức năng của phiên bản ZAP và xác nhận các URL thực được đánh dấu đúng.
7. Ghi lại scope trong run metadata.

Nếu phiên bản ZAP thay menu, vẫn cần đạt **cùng invariant**: URL đúng thuộc context; URL ngoài quyền không thuộc active scan scope.

### 10.3. Mẫu scope theo host và path

Giả sử ứng dụng staging giả có host `app.staging.example.test`, với cổng HTTPS chuẩn. Một regex minh họa cho **host đích**:

```regex
https://app\.staging\.example\.test(?::443)?(?:/|$).*
```

Và một số đường cần xem xét loại khỏi **active testing**, tùy hợp đồng/ứng dụng:

```text
POST /api/orders/{id}/capture-payment
DELETE /api/accounts/{id}
POST /admin/send-external-notification
GET  /logout
```

Các dòng thứ hai là **danh mục hành vi**, không phải regex có thể copy vào ZAP. Nếu đưa vào include/exclude thật, phải viết cú pháp đúng khả năng match của ZAP, kiểm tra các biến thể path/method và loại scan tác động phù hợp. **URL regex không nhất thiết giới hạn được HTTP method**, vì vậy cần thêm scan plan, quyền và test fixture. Không dựa vào một regex đơn lẻ để bảo đảm active scanning không gọi nhầm state-changing operations.

### 10.4. Vì sao không nên include toàn Internet?

Một cấu hình quá rộng, ví dụ match mọi host/URL, có thể đưa redirect tới IdP ngoài scope hoặc CDN của bên thứ ba vào danh sách test. Khi chạy spider/active scan, điều đó có thể vượt quyền, gây tải ngoài dự kiến hoặc thu dữ liệu nhạy cảm.

**Scope phải được cưỡng chế bởi nhiều lớp:** context/include-exclude, danh sách target được duyệt, network allowlist, test identity và scan profile. Thời gian/giới hạn rate không thay thế quyền kiểm thử.

### 10.5. SSO và host ngoài scope

Đăng nhập SSO có thể yêu cầu browser redirect đến identity provider. Có thể bạn **được phép đi qua IdP để xác thực tài khoản test**, nhưng không được phép scan chủ động IdP đó.

Cần tách rõ:

- **Traffic observed:** request có thể đi qua proxy để hoàn thành login.
- **Traffic allowed to test:** host/path có permission cho passive/active tests tương ứng.
- **Active scan target:** danh sách cụ thể đã được owner duyệt.
- **Sensitive data:** auth codes/tokens/cookies cần được bảo vệ, bất kể host.

Không tự thêm IdP bên thứ ba vào scope scan vì nó xuất hiện trong Sites tree.

### 10.6. Chế độ an toàn của ZAP

ZAP Desktop có những **Modes** như Safe, Protected, Standard hoặc Attack tùy bản/giao diện. Ở mức khái niệm:

- **Safe** hạn chế thao tác có khả năng nguy hiểm trong ZAP; thích hợp khi mục tiêu là quan sát.
- **Protected** liên hệ các thao tác có khả năng tác động với URL đã được đưa vào scope; vẫn cần xét quyền và loại công việc.
- **Standard/Attack** không phải một sự cho phép kiểm thử pháp lý hay vận hành.

Chọn chế độ bảo thủ khi bắt đầu, **không tự chạy active scan**. Dù UI hiển thị Safe/Protected, owner vẫn phải xác minh config, scope, trigger công việc và network boundary trước khi quét chủ động. Chế độ của ứng dụng không thay thế giấy phép kiểm thử.

## 11. Đăng nhập, session và kiểm tra positive control

### 11.1. Browser authenticated không đồng nghĩa scanner authenticated

Bạn có thể login trong browser nhưng một job ZAP khác không tái sử dụng đúng cookie/token hoặc mất session sau timeout. Thậm chí ZAP nhận rất nhiều request nhưng tất cả endpoint bảo vệ đều trả 302, 401 hoặc 200 login HTML.

Trước khi đánh giá route cần auth, đặt **auth canary**:

```text
Target deployment: orders-staging, digest D_lab
Test identity: alice-lab (role=customer, tenant=A)
Expected canary: GET /api/me
Expected: 200, application/json, subject=alice-lab, tenant=A
Negative control: bob-lab (tenant=B) cannot read ORDER-A
Fixture: ORDER-A belongs to tenant A and exists
```

Đây là mô hình một bài test, không phải API mặc định của mọi ứng dụng. Phải có test user/fixture thật trong lab và chọn endpoint có semantics rõ.

### 11.2. Bốn bước xác minh auth

1. Dùng browser/profile test đi qua ZAP và đăng nhập theo quy trình được phép.
2. Trong History, xác nhận request tới **target API** đã qua proxy.
3. Gọi canary trả thông tin identity/role/tenant và xác minh JSON/schema.
4. Kiểm tra một resource test **được phép** và một negative authorization control, rồi xác minh kết quả.

Không dùng email/password thật, không copy bearer token vào tài liệu, không chụp màn hình cookie value để đưa lên ticket rộng quyền. Có thể ghi **token present: true** và một request ID, thay vì chính token.

### 11.3. Các nguyên nhân auth canary thất bại

| Triệu chứng | Khả năng | Hành động |
| --- | --- | --- |
| GET API → 302 login | Session hết hạn/chưa login | Xem redirect chain, auth workflow |
| 200 HTML login thay cho JSON | Client auto-follow redirect | Xem Content-Type/body, không nhận PASS |
| 401 | Thiếu/sai token, cookie, audience | Kiểm tra cấu hình test identity |
| 403 | Role/tenant không được cấp phép hoặc CSRF policy | Xác minh expected behavior, không tự bypass |
| 404 | Fixture/route/version sai hoặc che existence | Kiểm tra resource giả và route plan |
| 429 | Rate limit hoặc WAF | Dừng/tune trong phạm vi, không tăng tốc bừa |
| 5xx | App/downstream unhealthy | Stop theo policy, hậu kiểm |
| 200 JSON nhưng subject sai | Login nhầm user/tenant, session contamination | INVALID_AUTH_CONTEXT; không quét protected path |

Một status 403 có thể chính là **kết quả security test đúng** trong negative control, nhưng là **thất bại của positive control** nếu người dùng được phép vẫn bị chặn. Ghi oracle cho từng trường hợp, không gộp tất cả non-200 thành lỗi.

### 11.4. ZAP Context authentication và users

ZAP có các khả năng cấu hình authentication, session management, users và forced user mode tùy phiên bản/add-on. Chỉ thêm users vào Context không bảo đảm scanner đăng nhập được; phải xác minh cơ chế login, logout, CSRF state, SSO redirect, token refresh và test account permissions.

Trong bài học này, hãy **ưu tiên manual explore với browser test và canary rõ ràng**. Việc chuyển sang authenticated spider/automation cần một bài kiểm thử riêng với job profile, fixtures, positive/negative control và log trạng thái, không tự suy từ cookie của một tab.

### 11.5. Đo coverage theo target chứ không theo số requests

Ví dụ ứng dụng có kế hoạch:

```text
12 planned targets:
  (method + normalized route + version + role + tenant + fixture)

9 targets:
  valid auth + positive baseline + intended check

3 targets:
  redirected to login or fixture missing
```

Kết luận: **9/12 targets có điều kiện kiểm tra hợp lệ** trong plan cụ thể, ba targets còn lại là COVERAGE_INCOMPLETE/NOT_TESTED. Không nói ứng dụng “75% an toàn”. Càng không thể nói “100% coverage” vì ZAP gửi 1.000 request đến homepage.

### 11.6. WebSocket, SPA và nền tảng không thuần HTTP

ZAP có thể quan sát một số luồng WebSocket hoặc traffic qua add-ons, nhưng không mặc định mọi message, service worker hay GraphQL operation đều được phân tích tự động. Với hệ thống dùng message queue hoặc background jobs không có HTTP ingress, phải bổ sung SAST/integration tests và ghi **HTTP DAST NOT_APPLICABLE** khi có căn cứ. Không ép ZAP HTTP làm phép thử cho đường không tồn tại.

## 12. Chuẩn bị scan an toàn và hiểu giới hạn từ phiên đầu tiên

### 12.1. Tại sao không bấm Active Scan ngay khi thấy Sites?

Active testing có thể gửi input bất thường, thay đổi state, gây tải hoặc gọi những endpoint không intended. Một chức năng **GET** cũng có thể có side effects nếu app thiết kế sai. Chỉ vì host trong Sites tree không đủ để khẳng định được phép tấn công nó.

Trước bất kỳ active scan nào, cần:

1. **Phê duyệt bằng văn bản/quy trình** cho host/route/method/môi trường.
2. Build/deployment identity được xác minh.
3. Scope và exclusions được test với URL patterns.
4. Health/readiness baseline và stop conditions.
5. Test account, roles, fixtures và cleanup/rollback.
6. Rate/concurrency/time limits phù hợp.
7. API/browser positive controls và auth canary.
8. Người trực giám sát, kênh dừng scan và ghi incident.
9. Không có luồng thanh toán/email/webhook thật bị kích hoạt.
10. Postflight health, queue/DB state và test data integrity được xác minh.

Nếu một điều kiện bắt buộc chưa đạt, gắn **NO-GO/INCOMPLETE**, chưa thực hiện active testing.

### 12.2. Passive observation cũng cần quản lý dữ liệu

ZAP History có thể lưu:

- URL với query chứa thông tin cá nhân;
- Authorization header, cookie và CSRF token;
- request body JSON/Form, file upload;
- response body chứa dữ liệu cá nhân;
- redirect/SSO authorization code;
- lỗi ứng dụng lộ stack trace/config.

Ngay cả khi không tấn công chủ động, **việc thu thập traffic vẫn có thể tạo rủi ro dữ liệu**. Dùng user/fixture giả, hạn chế raw retention, che dữ liệu trong report chia sẻ và không gửi raw session ra kênh công khai.

### 12.3. Dùng passive scan làm bước kiểm chứng đầu tiên

Sau khi browser proxy hoạt động, trong môi trường được phép:

- đi qua một số route đã được phê duyệt bằng thao tác thủ công;
- xem response headers/cookies/content type trong History;
- đợi các tác vụ passive scan kết thúc;
- xem Alerts với rule và evidence;
- đối chiếu những observations với security policy và việc ứng dụng đang chạy đúng build.

Ví dụ thiếu một security header có thể là finding ở tầng ingress; cần xác minh **proxy, deployment và ứng dụng thực** trước khi quy trách nhiệm. Alert của tool là hypothesis, không phải verdict không cần kiểm chứng.

### 12.4. Không nhầm “không có cảnh báo” với “chưa thử”

| Tình trạng | Cách báo cáo |
| --- | --- |
| Proxy chưa cấu hình, History trống | NOT_OBSERVED / SETUP_INCOMPLETE |
| Có HTTP nhưng chỉ trang login | AUTH_COVERAGE_INCOMPLETE |
| Có đúng API, passive queue chưa xong | PROCESSING / REPORT_PENDING |
| Có API đúng role nhưng chỉ một method | PARTIAL_COVERAGE |
| Có alert passive đã xác minh | FINDING_NEEDS_TRIAGE hoặc CONFIRMED |
| Có traffic hợp lệ, passive checks không tạo alert | NO_MATCHING_ALERTS_IN_TESTED_TRAFFIC |

Trạng thái cuối **không phải chứng nhận “ứng dụng an toàn tuyệt đối”**. DAST không quan sát source không thể kích hoạt, code paths chưa được gọi hoặc vulnerability classes không thuộc checks đã chạy.

## 13. Gỡ lỗi khi proxy, browser và ZAP không khớp

### 13.1. Quy trình chẩn đoán ít thay đổi nhất

Một lỗi phổ biến trong lab là thử thay **proxy port, browser, CA, DNS, auth và target cùng lúc**. Khi luồng cuối cùng chạy, bạn không biết thay đổi nào đã sửa và không thể viết runbook. Thay vào đó:

```mermaid
flowchart TD
    A["Không thấy request hợp lệ"] --> B{"Direct target hoạt động?"}
    B -->|"Không"| C["Sửa app/host/network/health"]
    B -->|"Có"| D{"cURL qua ZAP listener được?"}
    D -->|"Không"| E["Kiểm tra host/port/listener/Docker namespace"]
    D -->|"Có"| F{"History thấy cURL request?"}
    F -->|"Không"| G["Sai instance/bypass/config/history filter"]
    F -->|"Có"| H{"Browser request cũng xuất hiện?"}
    H -->|"Không"| I["Browser proxy/profile/bypass/cache"]
    H -->|"Có"| J{"HTTPS/auth/route oracle hợp lệ?"}
    J -->|"Không"| K["CA/TLS, login, fixture, schema"]
    J -->|"Có"| L["Proxy preflight PASS; sẵn sàng khám phá thụ động"]
```

Mỗi bước dùng một **positive control đã biết expected result**. Không cần một payload tấn công để chứng minh proxy đã được cấu hình.

### 13.2. Bảng lỗi theo triệu chứng

| Triệu chứng | Nguyên nhân cần xét | Kiểm tra/khắc phục |
| --- | --- | --- |
| Browser báo proxy refused | ZAP chưa chạy hoặc listener sai | Đọc Options, port và trạng thái instance |
| Browser xem được lab, History trống | Browser không đi qua proxy hoặc bypass loopback | Launch browser từ ZAP, kiểm tra proxy/no-proxy list |
| cURL proxied được, browser không | Profile, system proxy, extension, cache hoặc CA | Dùng profile lab sạch và kiểm tra network panel |
| ZAP thấy CONNECT nhưng HTTPS không có HTTP | CA/trust/TLS/mTLS hoặc proxy upstream | Kiểm tra trust lab và TLS state, không tắt xác minh |
| HTTPS chỉ lỗi trên một hostname | Cert/SNI/HSTS/pinning hoặc DNS đích | Kiểm tra tên host/cert và điều kiện đã được cấp quyền |
| Request treo trong browser | Breakpoint/intercept đang chờ thao tác hoặc app timeout | Xem trạng thái Break/Continue trong ZAP và logs |
| ZAP nhìn thấy CDN/IdP | Browser đã tải host bên ngoài | Đánh dấu ngoài scope; không active test |
| Sites tree không có API | Browser chưa phát request API thật | Mở một journey có fixture và kiểm tra network |
| API trả 200 HTML | Redirect tới login theo browser | Kiểm tra Location, body, Content-Type, auth canary |
| API trả 401/403 | Thiếu auth hoặc policy quyền đúng | So positive/negative oracle, role và session |
| Mọi API trả 404 | Route/version/host/fixture sai hoặc gateway | Xác minh path và deployed artifact |
| Response 429 | Rate limiting/WAF | Giảm/dừng thử theo policy, không tăng tải |
| Response 5xx tăng khi duyệt | App/downstream không khỏe | Dừng; ghi incident và postflight |
| History lẫn traffic cũ | Mở persisted session hoặc không đặt run marker | Phân biệt timestamp/run ID; không xóa evidence tùy tiện |
| Passive alerts chưa hiện | Queue còn xử lý hoặc rule không khớp | Xem scan progress/rule coverage |
| Lưu session không được | Quyền file/dung lượng/dữ liệu phiên lớn | Chọn restricted path và kiểm tra filesystem/quyền |

### 13.3. Breakpoint khiến browser “đứng”

ZAP có khả năng **intercept/break** request hoặc response để người kiểm thử xem/sửa traffic. Nếu vô tình bật Break, browser có thể chờ vì request đang bị giữ tại proxy. Hãy kiểm tra thanh công cụ Break/Continue hoặc tab trạng thái tương ứng và chỉ tiếp tục request **an toàn trong phạm vi**.

Không cố giải quyết bằng cách restart app hoặc xóa cookie khi nguyên nhân là request bị giữ ở proxy. Cũng không chỉnh sửa request có thể thay đổi dữ liệu thật nếu chưa được phép.

### 13.4. Các lỗi không phải lỗi proxy

Một HTTP 404 từ app lab có thể phản ánh route không tồn tại, không phải lỗi proxy. Một 403 ở negative authorization test có thể là kết quả mong đợi. Một certificate warning với browser đang MITM qua ZAP có thể là trust setup lỗi. Một CORS error trong JavaScript có thể xảy ra trong browser dù network request đã xuất hiện trong History.

Do đó cần lưu **expected vs actual response** và phân biệt các lớp:

```text
Network/proxy: request có qua ZAP?
TLS: trình duyệt và ZAP có thiết lập được kết nối hợp lệ?
HTTP: status/headers/body là gì?
Authentication: đúng subject/role/session?
Application: route/fixture có đạt oracle?
Security test: hypothesis nào đã được kiểm tra?
```

Một vấn đề ở lớp trước có thể làm **mọi kết luận ở lớp sau không hợp lệ**. Tránh phân tích SQL injection từ một phản hồi login page.

### 13.5. So sánh môi trường cục bộ với container

| Client | ZAP | App | Những địa chỉ cần đặc biệt chú ý |
| --- | --- | --- | --- |
| Browser host | ZAP Desktop host | App host | 127.0.0.1 có thể dùng cho cả listener/app nếu cổng khác |
| Browser host | ZAP container | App host | Browser dùng published listener; container tới app qua network phù hợp |
| Browser container | ZAP container khác | App container | Dùng service DNS/network, không giả định chung loopback |
| CI runner | Remote ZAP service | Remote staging | Proxy và target phải được phép qua firewall/DNS |

Trước khi đổi config ZAP vì lỗi container, hãy trả lời **127.0.0.1 đang trỏ tới process ở máy/container nào**. Đây là bước gỡ lỗi hiệu quả nhất cho rất nhiều trường hợp “proxy đã mở nhưng không bắt traffic”.

## 14. Lưu, phân loại và bảo vệ dữ liệu của ZAP session

### 14.1. Tại sao session file có thể nhạy cảm?

ZAP có thể lưu HTTP messages và những dữ liệu cấu hình dùng trong quá trình khám phá. Tùy version, loại session và tính năng được bật, dữ liệu làm việc có thể bao gồm:

- URL/path nội bộ, query parameters và API versions;
- cookies, bearer/session tokens và CSRF values;
- request bodies chứa fixture/PII;
- response bodies hoặc stack traces;
- lịch sử đăng nhập, redirect và test-user identity;
- cảnh báo cùng request/response evidence.

Một file session không nên được coi là log “vô hại”. Không gửi nguyên file vào email/PR comment hoặc gắn vào wiki mở cho cả công ty.

### 14.2. Tách session gốc và report đã xử lý

| Loại bằng chứng | Mục đích | Quyền truy cập |
| --- | --- | --- |
| **ZAP session/raw history** | Phân tích chi tiết, đối chiếu request/response | Restricted, theo dự án/role |
| **Raw alerts/report** | Truy vết rule, evidence và tool version | Restricted hoặc phân loại tương ứng |
| **Sanitized summary** | Chia sẻ finding, hướng sửa, độ bao phủ | Nhóm developer/release owner theo quyền |
| **Run manifest** | Gắn run ID, build, scan mode, status, file digest | Theo audit policy |
| **Decision/triage event** | Ghi reviewer, false positive, fix/exception | Workflow có xác thực |

Khi redact raw thành summary, giữ liên kết **derived_from** tới raw reference. Không sửa raw file để xóa finding sau khi reviewer kết luận false positive. Một report sanitized vẫn có thể chứa URL nhạy cảm hoặc code snippets; cần kiểm tra bằng policy.

### 14.3. Redaction không chỉ là thay giá trị của Authorization

Ví dụ một dòng log đã vệ sinh:

```text
GET /api/orders/{id}
Authorization: Bearer [REDACTED]
Cookie: SESSION=[REDACTED]
X-CSRF-TOKEN: [REDACTED]
role=customer-test, tenant=tenant-a-test
response_status=403
request_id=zap-lab-001-req-04
```

Không chỉ token trong header mới nhạy cảm; có thể có token trong query, body, redirect Location, cookies, nested JSON, multipart hoặc response. Một regex redaction đơn giản thường không đủ; với dữ liệu thật cần **schema-aware redaction, secret scanning và review theo rủi ro**.

### 14.4. Lưu manifest theo run

```yaml
schema_version: "zap-session-evidence-demo-v1"
run_id: "zap-proxy-intro-001"
tool: "OWASP ZAP"
tool_version: "<captured-version>"
target_environment: "isolated-local-lab"
target_build_digest: "<captured-if-available>"
proxy_listener: "127.0.0.1:8080"
session_ref: "<restricted-session-reference>"
raw_report_ref: "<restricted-raw-report-reference>"
summary_ref: "<internal-redacted-summary-reference>"
session_sha256: "<actual-file-sha256>"
session_size_bytes: "<actual-size>"
http_history_validated: true
authentication_validation: "NOT_APPLICABLE_OR_VERIFIED"
active_scan_performed: false
end_at_utc: "<actual-time>"
```

Đây là **mẫu nội bộ**, không phải cấu trúc do ZAP luôn tự xuất. Trong tệp thật, kích thước cần là số và SHA-256 phải được tính từ bytes thực. Hash giúp đối chiếu file với **tham chiếu tin cậy**, không tự chứng minh nhà sản xuất hay nguồn phát hành khi một actor có thể sửa cả file và hash.

### 14.5. Không giữ session mãi mãi

Chọn retention dựa trên mức nhạy cảm, mục đích audit, quy định tổ chức và nghĩa vụ pháp lý. Khi đến hạn, xử lý bản sao trên CI artifact store, cache, backup, drive và nơi được chia sẻ theo policy.

Sau buổi lab:

1. Dừng mọi proxy/scan operation không còn cần.
2. Thoát browser profile test và xóa/thu hồi test tokens khi thích hợp.
3. Reset fixture, kiểm tra app health/state.
4. Lưu report cần thiết ở nơi restricted, với redacted summary riêng.
5. Đóng ZAP đúng cách; nếu session tạm, hiểu rằng History không được giữ lâu dài.
6. Gỡ trust CA của ZAP khỏi browser profile test nếu không cần nữa.
7. Khôi phục browser/system proxy settings.

Không hứa có thể xóa được mọi log trong môi trường thật sau khi dữ liệu đã bị chia sẻ; vì thế **giảm thu ngay từ nguồn** vẫn tốt hơn cố redact sau.

## 15. Từ manual ZAP proxy tới CI/CD có bằng chứng

### 15.1. Manual explore là bước khám phá và thiết lập oracle

Ở giai đoạn học, bạn quan sát request bằng browser và xác minh:

- host/URL thực sự đi qua ZAP;
- session/certificate hoạt động;
- đúng deployed build;
- auth canary/fixture đúng;
- Context giới hạn host/route;
- response/schema được kiểm chứng;
- scan mode phù hợp, passive queue xử lý xong;
- có raw/status/evidence và giới hạn chưa kiểm tra.

Đây là **đầu vào để xây automation plan**. Không nên copy một cú pháp automation ZAP chưa xác minh rồi coi việc job kết thúc là đã kiểm thử an toàn.

### 15.2. Mô hình pipeline đề xuất

```mermaid
flowchart TD
    A["Build approved artifact"] --> B["Deploy isolated staging"]
    B --> C["Verify digest + health + fixtures"]
    C --> D["Verify allowed target and proxy reachability"]
    D --> E["Authentication/role canary"]
    E --> F{"Preflight valid?"}
    F -->|"No"| X["NO-GO / INCOMPLETE + diagnostics"]
    F -->|"Yes"| G["Replay approved journey via ZAP"]
    G --> H["Passive analysis + optionally approved active checks"]
    H --> I["Wait / capture outputs and coverage"]
    I --> J["Postflight health and cleanup"]
    J --> K["Validate evidence + policy gate"]
```

Không nối mặc định tất cả các route ngoài phạm vi vào một active plan. Mỗi workflow cần test fixture, role, scan type, time/rate limits, stop policy và approval phù hợp.

### 15.3. Lệnh khởi chạy automation chỉ mang tính định hướng

Một số triển khai ZAP hỗ trợ **Automation Framework** và command-line runner nhận một plan. Mô hình invocation thường gặp:

```bash
# Chạy khi đã có ZAP tương thích và plan được review.
# Đường dẫn/launcher là minh họa; không có file sẵn mặc định.
zap.sh -cmd -autorun /zap/wrk/lab-approved-plan.yaml
```

**Đừng copy lệnh như một pipeline production hoàn chỉnh.** Tùy phiên bản/image/OS, launcher, options, report jobs và plan schema có thể khác. Phải kiểm tra tài liệu của bản được pin, file plan thực và test trong lab.

Plan cần mô tả **Context, approved URLs, auth setup, loại job, export reports, timeout/stop và phạm vi** theo các cấu trúc được phiên bản đó hỗ trợ. Nếu ứng dụng chỉ là HTTP lab cục bộ, phải xem ZAP instance chạy ở đâu trước khi dùng localhost.

### 15.4. Bảng trạng thái CI không được thiếu

| Mục | Trạng thái cần có | Lý do |
| --- | --- | --- |
| Scanner execution | COMPLETED/FAILED/TIMEOUT/CANCELLED | Phân biệt quá trình chạy và findings |
| Target identity | MATCH/MISMATCH/UNKNOWN | Đúng build hay sai staging |
| Proxy/traffic | OBSERVED/NOT_OBSERVED | Request có qua ZAP? |
| Auth canary | PASS/FAIL/N/A | Đúng user/role/tenant? |
| Planned coverage | Đơn vị target và tỷ lệ hợp lệ | Không đếm request thay security checks |
| Analysis status | VALID/PARTIAL/INVALID | Report đủ điều kiện đánh giá? |
| Alerts/findings | Raw alerts + triage status | Có hypothesis nào cần xử lý? |
| Evidence status | STORED/FAILED/REDACTED | Có thể truy vết và chia sẻ an toàn? |
| Final policy decision | PASS/WARN/BLOCK/INCOMPLETE | Hành động phát hành theo policy |

Ví dụ ZAP hoàn tất và báo 0 alerts nhưng auth canary thất bại: **Execution=COMPLETED, Validity=PARTIAL/INVALID cho protected routes, Gate=INCOMPLETE**, không gọi “DAST PASS”.

### 15.5. Kết hợp SAST và DAST đúng vai trò

Giả sử Semgrep hoặc CodeQL phát hiện khả năng thiếu object-level authorization trong controller. ZAP/browser tests có thể kiểm tra bằng hai test users trong lab:

```text
User A, tenant A:
  GET /api/orders/ORDER-A
  Expected: own fixture data

User B, tenant B:
  GET /api/orders/ORDER-A
  Expected: access denied; no tenant A data
```

Đây là **một oracle runtime** có giá trị nếu đúng build, roles và fixture. ZAP không tự chứng minh toàn bộ authorization coverage chỉ vì request nằm trong History; cần đối chiếu assertion. Ngược lại, DAST chưa tới được route không bác bỏ finding của SAST.

### 15.6. Không che lỗi scanner bằng “continue-on-error”

Trong CI, có thể cho job collect/upload diagnostic chạy tiếp khi ZAP process fail. Nhưng phải lưu **original scanner exit, missing/partial output, auth/coverage status** và khiến final gate đánh giá đúng. Không tạo file report rỗng để giả “0 alerts”, không tự coi exit code 0 là không có finding.

Nếu runner chết đột ngột, các bước cuối trong process có thể không chạy. Cần observer/control-plane status và TTL cho fixture/test credentials; không hứa shell cleanup luôn chạy sau hủy cưỡng chế.

## 16. Lab thực hành: một HTTP app giả lập đi qua ZAP

Phần này đưa ra **một đường thử từ đầu đến cuối**, không cần lỗ hổng thật và không yêu cầu active scan. Chỉ thực hiện trên máy hoặc môi trường lab được quyền quản lý.

### 16.1. Kết quả mong đợi

Sau lab, bạn có thể chỉ ra đồng thời:

1. HTTP app lab đang chạy trên một cổng xác định.
2. ZAP listener đang chạy trên một cổng **khác**.
3. Một browser/cURL request được ZAP History ghi nhận.
4. Target host/path, response status, Content-Type và test marker phù hợp kỳ vọng.
5. Context chỉ bao gồm host lab.
6. ZAP session được bảo vệ hoặc cố ý dùng dạng tạm.
7. Không có active scan ngoài plan.

### 16.2. Tạo ứng dụng lab chỉ đọc bằng Node.js (tùy chọn)

Nếu bạn **đã có ứng dụng lab chạy thật**, bỏ qua đoạn tạo mock này. Nếu có Node.js trên máy lab, ví dụ dưới đây là một HTTP server đơn giản chỉ trả dữ liệu giả. Đây là mã học tập, **không có authentication và không được đưa lên mạng công khai**.

```javascript
// Đặt trong file lab-app.mjs của một workspace lab riêng.
import http from "node:http";

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1:3000");
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.setHeader("Cache-Control", "no-store");

  if (req.method === "GET" && url.pathname === "/health") {
    res.writeHead(200);
    res.end(JSON.stringify({ status: "ok", fixture: "zap-lab-only" }));
    return;
  }

  if (req.method === "GET" && url.pathname === "/api/demo") {
    res.writeHead(200);
    res.end(JSON.stringify({ id: "TEST-001", owner: "synthetic" }));
    return;
  }

  res.writeHead(404);
  res.end(JSON.stringify({ error: "not found" }));
});

server.listen(3000, "127.0.0.1", () => {
  process.stdout.write("Lab app listening on 127.0.0.1:3000\n");
});
```

Chạy trong môi trường lab:

```bash
node lab-app.mjs
```

Ứng dụng mẫu dùng port 3000; nếu đã bị chiếm, đổi cả server port lẫn target URL trong phần tiếp theo. Giữ server ở loopback. Không thêm endpoint login thật hoặc API thay đổi dữ liệu vào ví dụ chỉ để sinh traffic.

### 16.3. Bước 1 — Test ứng dụng trực tiếp

Trước khi mở ZAP, xác minh:

```bash
curl --noproxy "*" --max-time 10 --include http://127.0.0.1:3000/health
```

Kỳ vọng từ **mock Node.js ở trên**:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

{"status":"ok","fixture":"zap-lab-only"}
```

Headers thực có thể có thêm trường khác; điều cần chứng minh là **HTTP 200, JSON đúng fixture và URL đúng**. Nếu lệnh thất bại, hãy sửa app trước khi cấu hình proxy. Mọi kết luận sau dựa trên một app chưa chạy đều không đáng tin.

### 16.4. Bước 2 — Mở ZAP và chọn session

Khởi động ZAP Desktop; dùng **temporary session** cho thực hành nhanh hoặc persist session vào vùng private nếu cần học cách xem lại report. Ghi session label `zap-proxy-intro-001` và phạm vi manual/passive only.

Kiểm tra listener ở `127.0.0.1:8080`. Nếu port có xung đột, chọn cổng khác và cập nhật cấu hình cURL/browser cho nhất quán.

### 16.5. Bước 3 — Thử cURL đi qua proxy

```bash
curl --proxy http://127.0.0.1:8080 \
  --noproxy "" \
  --max-time 10 \
  --header "X-Lab-Trace: zap-proxy-intro-001" \
  --include \
  http://127.0.0.1:3000/api/demo
```

Trong ZAP History, chọn đúng request có path `/api/demo`, xem:

- method GET và host/port lab;
- header `X-Lab-Trace` chứa marker giả;
- response 200, `application/json`;
- body chứa `TEST-001`;
- thời điểm thuộc phiên hiện tại.

Không cần bật Break hoặc Active Scan để làm được bước này.

### 16.6. Bước 4 — Khởi chạy browser thông qua ZAP

Chọn **Quick Start → Manual Explore → Launch Browser** theo UI được hỗ trợ, nhập `http://127.0.0.1:3000/health`. Kiểm tra History có request mới và ứng dụng trả JSON. Nếu tính năng Launch Browser không khả dụng, cấu hình proxy thủ công trên profile lab theo phần 6 rồi xác minh.

Nếu browser hiển thị đúng nhưng ZAP không có request mới, kiểm tra bypass localhost/cache, profile đang dùng và ZAP instance. Không đánh dấu proxy PASS chỉ từ hình ảnh browser.

### 16.7. Bước 5 — Tạo Context hạn chế host

Sau khi Sites tree có host `127.0.0.1:3000`, đưa host đó vào Context `zap-lab-context` theo UI phiên bản. Xem URL patterns và bảo đảm **không có host ngoài lab** được include; không đưa CDN/IdP lạ vào scope.

Với bài tập chỉ đọc, không cần active scanning. Nếu bạn muốn tập thêm regex, dùng URL `http://127.0.0.1:3000` có port cụ thể trong pattern; kiểm tra trên vài URL thuộc/không thuộc phạm vi. Lưu ý **Context là phạm vi URL, không tự xác thực quyền gọi mọi HTTP method**.

### 16.8. Bước 6 — Đọc History, Passive Alerts và lưu bằng chứng

Sau khi các request được xử lý:

1. Kiểm tra passive tasks đã xử lý xong nếu định xuất alert summary.
2. Chọn request/response ở History; ghi method, path, status và schema.
3. Xem Alerts, không kết luận lỗi chỉ từ label tool; cần evidence.
4. Ghi scanner version, thời điểm, listener, target, Context, số request kiểm chứng hợp lệ.
5. Nếu lưu session, chọn nơi restricted; nếu chỉ làm lab tạm, tránh giữ cookie hoặc dữ liệu không cần thiết.
6. Dừng app Node và browser lab sau khi đã ghi nhận kết quả.

**Không diễn giải kết quả “0 alerts” trên mock JSON app là bảo mật toàn diện**: mock không chứa route login, role, database, business workflows hay đường vulnerability thật.

### 16.9. Mẫu biên bản nghiệm thu lab

```markdown
# ZAP proxy setup validation — lab

Run ID: zap-proxy-intro-001
Operator/team: <authorized-test-operator>
ZAP version: <captured-version>
Target: http://127.0.0.1:3000
Proxy listener: 127.0.0.1:8080
Session type: temporary / persisted-in-restricted-store
Context: zap-lab-context
Scope: local lab host only
Browser launch/proxy: <actual-method>

Health direct: PASS / FAIL
cURL through proxy: PASS / FAIL
History contains X-Lab-Trace request: YES / NO
HTTP status and Content-Type: <observed>
HTTPS inspection attempted: NO (HTTP-only lab)
Authentication: NOT_APPLICABLE (mock has no login)
Active scan: NOT_PERFORMED
Passive analysis state: <observed>

Evidence: <restricted-run-reference>
Known limitations: no auth/roles/real business routes tested
Cleanup: app stopped, proxy/profile restored
Final setup decision: PASS / INCOMPLETE
```

Các placeholder phải được thay bằng dữ liệu **thật của run** trước khi dùng làm biên bản. Không viết “HTTP proxy PASS” nếu chỉ thấy direct cURL thành công mà không có request History.

### 16.10. Mở rộng lab sang HTTPS/auth có kiểm soát

Khi lab HTTP cơ bản đạt, có thể chọn **ứng dụng staging được phép** có HTTPS và tài khoản test riêng:

- sử dụng browser do ZAP launch hoặc CA ZAP được trust **chỉ trong profile lab**;
- xác minh request được ZAP decrypt và target certificate/tên host đúng;
- thiết lập Context in-scope cho host staging;
- đăng nhập test user, gọi `/api/me` hoặc canary tương đương;
- xác minh role/tenant, positive fixture và negative authorization control;
- lưu kết quả coverage theo từng route/role;
- dừng nếu mất session, health suy giảm hoặc chưa đủ quyền cho active test.

Đây là bước mở rộng tùy chọn, không phải yêu cầu dùng tài khoản thật hoặc quét host ngoài quyền.

## 17. Bài tập tình huống có đáp án

Với mỗi bài, hãy nêu **lớp xảy ra lỗi, bằng chứng cần thu và hành động tiếp theo**. Mọi tình huống chỉ áp dụng cho lab/staging có quyền; không cần thử trên production.

### Bài 1 — Browser chạy nhưng ZAP History trống

Bạn khởi động ZAP, mở `http://127.0.0.1:3000/health` bằng browser đang dùng thường ngày, thấy JSON. ZAP không có entry nào.

**Đáp án:** chưa thể nói proxy hoạt động. Kiểm tra browser có dùng ZAP listener, proxy bypass loopback, profile và cache. Dùng cURL với `--proxy`/`--noproxy ""` để kiểm chứng listener; thử browser do ZAP launch. Gate setup là **NOT_OBSERVED/INCOMPLETE** cho đến khi History có request thật.

### Bài 2 — Cấu hình nhầm app port làm proxy

Ứng dụng lab ở 3000, ZAP listener ở 8080. Browser được đặt HTTP proxy `127.0.0.1:3000` và báo lỗi proxy.

**Đáp án:** sai loại địa chỉ. Browser phải trỏ proxy tới **ZAP listener 8080**, còn URL đích vẫn là app port 3000. Đổi cấu hình trong profile test, không thay port app nếu không cần.

### Bài 3 — Trình duyệt ZAP-managed hoạt động, Firefox thường không

Quick Start → Manual Explore mở app và History có request. Firefox profile cá nhân mở app được nhưng History không thay đổi.

**Đáp án:** instance ZAP hoạt động. Khác biệt nằm ở **proxy settings/profile/bypass/cache** của Firefox thường. Không nên chỉnh profile cá nhân chứa cookie thật; dùng profile test hoặc browser do ZAP quản lý.

### Bài 4 — HTTPS báo certificate error

Browser đã proxy qua ZAP nhưng mở HTTPS staging gặp lỗi trust, trong khi HTTP lab chạy tốt.

**Đáp án:** kiểm tra **CA chứng chỉ của ZAP dành cho lab**, browser profile trust store và đúng instance. Ưu tiên browser ZAP-managed hoặc import CA vào profile test theo quyền. Không tắt xác minh TLS toàn hệ thống hoặc coi lỗi này là lỗ hổng của server.

### Bài 5 — ZAP thấy CONNECT nhưng không đọc request HTTPS

Trong History/log có CONNECT tới target, nhưng không có GET/API response đã giải mã.

**Đáp án:** proxy có thể đã thấy **đường hầm TLS** nhưng chưa chứng minh interception thành công. Kiểm tra trust, TLS/mTLS/pinning, proxy chain và phiên bản. Ghi HTTPS coverage là **INCOMPLETE** cho mục tiêu inspection cho tới khi có request/response hợp lệ.

### Bài 6 — ZAP và app đều định dùng cổng 8080

ZAP không khởi tạo listener vì app Java đã chiếm 8080.

**Đáp án:** cần chọn một cổng proxy khác còn trống hoặc đổi cổng app theo quyền, và cập nhật browser/cURL cho khớp. Không chạy hai listener trên cùng địa chỉ/cổng; đừng expose proxy ra mạng công cộng để tránh conflict.

### Bài 7 — Browser bị treo dù app khỏe

Direct cURL đến app thành công, proxied cURL hoặc browser đứng chờ. Trong ZAP biểu tượng Break đang bật.

**Đáp án:** ZAP có thể đang **giữ request để intercept**. Xem tab Break/Continue, chỉ tiếp tục những request an toàn đã được cho phép, sau đó xác minh History. Không restart app khi lỗi là breakpoint.

### Bài 8 — 200 HTML bị xem là API PASS

Scanner gọi API bảo vệ và nhận 200. Nhưng History cho thấy redirect tới login, Content-Type HTML; body có form đăng nhập.

**Đáp án:** **AUTH_COVERAGE_INCOMPLETE**. Phải có subject/role/tenant canary và expected JSON/schema. HTTP 200 sau redirect không chứng minh API đã được test.

### Bài 9 — ZAP quét nhầm build staging cũ

Developer đẩy bản fix ở commit mới, nhưng staging gateway vẫn trỏ image digest cũ. ZAP quan sát 200 JSON và 0 alerts.

**Đáp án:** target identity **MISMATCH**, không thể xác minh fix mới. Đối chiếu build/replicas/deployment digest, deploy đúng artifact và chạy lại. Một request thành công không xác nhận version.

### Bài 10 — Context tự động bao gồm IdP ngoài tổ chức

Trong lúc login, browser redirect sang IdP của nhà cung cấp. Người học định include toàn bộ host ấy vào active scan vì nó có mặt trong Sites tree.

**Đáp án:** thấy được traffic không đồng nghĩa có quyền active test. Chỉ sử dụng IdP như phần được phép của login flow; giữ active scope ở host/path lab được duyệt và bảo vệ auth codes/tokens. Kiểm tra URL patterns và network allowlist.

### Bài 11 — Regex Context không chặn DELETE

Context include toàn bộ đường `/api/*`. Một endpoint DELETE xóa fixture được ZAP gửi request trong quá trình thử nghiệm.

**Đáp án:** regex URL **không bảo đảm giới hạn method hoặc side effects**. Cần approved method/action matrix, scan plan, stop policy và fixtures; điều tra side effect, cleanup và điều chỉnh scope. Không coi Context URL là đủ để đảm bảo an toàn.

### Bài 12 — 1.000 request nhưng chỉ một route public

ZAP History có 1.000 request tới homepage/CDN. Mười route authenticated chưa được chạm đến. Team ghi 100% coverage.

**Đáp án:** sai mẫu số. Coverage cần **method+route+version+role+fixture+check**. Các route protected là **NOT_TESTED**, không được dùng số request để thay security test coverage.

### Bài 13 — API 403 trong một negative test

User B/tenant B thử đọc ORDER-A của tenant A và nhận 403. Developer báo ZAP setup failed vì không có 200.

**Đáp án:** nếu đây là **negative authorization control** có fixture và oracle rõ, 403 có thể là kết quả mong đợi. Phải có positive control chứng minh user A đọc được ORDER-A; cùng status 403 ở positive control lại có thể chỉ ra auth/fixture lỗi.

### Bài 14 — Mất session giữa scan

Đầu phiên authenticated canary PASS, sau đó session hết hạn. 6/12 target protected bị redirect về login; ZAP report 0 alerts.

**Đáp án:** chỉ những observations có điều kiện hợp lệ mới có thể sử dụng trong phạm vi đó; toàn run là **PARTIAL/COVERAGE_INCOMPLETE**. Sửa session refresh/auth setup và rerun phần thiếu. Không gọi “0 alerts = PASS”.

### Bài 15 — ZAP session bị commit vào repository

Một bạn lưu phiên ZAP vào folder project và commit cùng source, chứa cookie tài khoản test và HTTP response nội bộ.

**Đáp án:** đây là sự cố **data handling**. Hạn chế quyền, thu hồi/rotate test token theo policy, kiểm tra phạm vi đã chia sẻ và xử lý bản sao/commit history theo quy trình. Di chuyển raw session sang restricted store, chỉ chia sanitized summary. File phiên không phải source code bình thường.

### Bài 16 — Không có cảnh báo passive ngay khi request xuất hiện

Bạn gọi một request, thấy History entry và lập tức ghi “Passive 0 alerts”.

**Đáp án:** cần xem **passive scan processing** đã hoàn tất cho traffic đó chưa; sau khi hoàn tất cũng chỉ được kết luận trong phạm vi rules/traffic đã quan sát. Không dùng một request làm chứng nhận không có lỗ hổng.

### Bài 17 — Container ZAP không vào được app ở host

Browser trên máy host mở được `127.0.0.1:3000`. ZAP nằm trong Docker container; ZAP báo không kết nối tới URL đó.

**Đáp án:** loopback trong container không phải loopback host. Thiết kế Docker networking/service address được cấp quyền hoặc chạy ZAP Desktop trên host để học. Không mở `0.0.0.0` công khai thiếu firewall chỉ để xử lý.

### Bài 18 — 429 xuất hiện khi scan tự động

Một profile ZAP gửi request quá nhanh, app trả 429 và queue lag. Team muốn tăng concurrency để scan xong.

**Đáp án:** thực hiện **stop/slowdown policy** đã duyệt, ghi health/error/partial coverage và hậu kiểm fixture. Tăng concurrency khi app suy giảm có thể gây tác động lớn hơn. Chỉ rerun trong cửa sổ/giới hạn an toàn.

### Bài 19 — Batch worker không có HTTP endpoint

Một job đọc queue và ghi file được yêu cầu “ZAP proxy phải thấy ít nhất 100 requests” trước release.

**Đáp án:** HTTP DAST có thể **NOT_APPLICABLE** cho job không có ingress. Dùng SAST, integration/contract tests cho source/sink và quyền truy cập queue/file; ghi lý do. Không tạo giả request để đạt KPI.

### Bài 20 — Thiết kế phiên ZAP đầu tiên cho lab của bạn

Điền các mục sau và làm bằng chứng trong phạm vi được phép:

```text
Run ID / operator / permission reference:
Target URL, owner and deployed build:
ZAP engine version and browser client:
Proxy listener host/port and topology:
Session type and restricted storage path:
Manual Explore or manual proxy configuration:
HTTP direct positive control:
HTTP proxied positive control and History request ID:
HTTPS CA trust setup (if HTTPS is in scope):
Context name / include / exclude / authorized methods:
Authentication/role canary if applicable:
Expected status, Content-Type and fixture:
Passive processing state:
Active scan approval: NO unless separately documented
Error/coverage gaps:
Evidence classification and retention:
Postflight health, cleanup and proxy/CA restoration:
Final setup decision: PASS / INCOMPLETE with reason:
```

**Tiêu chí đạt:** một người khác có quyền phù hợp có thể tái hiện **browser/client → ZAP listener → đúng app/build**, xác nhận History chứa request đúng, giải thích scope và các giới hạn bảo mật mà không cần xem cookie/token thật.

## 18. Checklist khởi tạo phiên ZAP và cấu hình proxy

### Quyền, môi trường và an toàn

- [ ] Chỉ kiểm thử host/môi trường đã có quyền và ghi owner/phạm vi?
- [ ] Đã phân biệt lab/staging với production và không dùng tài khoản người dùng thật?
- [ ] Có test fixtures synthetic, đường reset và giới hạn hoạt động?
- [ ] Những endpoint xóa/thay đổi quyền/thanh toán/gửi external notification đã được nhận diện?
- [ ] Active scan, spider hay replay state-changing chưa chạy nếu chưa được duyệt?
- [ ] Có cách dừng và hậu kiểm nếu app unhealthy, 429/5xx hoặc side effects xuất hiện?
- [ ] Quyền đọc ZAP session/raw History và policy retention đã rõ?

### Khởi động ZAP và session

- [ ] ZAP Desktop/instance đang chạy, version thực đã ghi?
- [ ] Đã nhận biết Sites, History, Request/Response, Alerts và Quick Start?
- [ ] Đã chọn temporary hoặc persisted session theo mục đích?
- [ ] Nếu persist, vị trí lưu session có quyền hạn chế và không nằm trong repo public?
- [ ] Tên run/session và thời điểm giúp phân biệt dữ liệu cũ với traffic mới?
- [ ] Không nhầm ZAP session với HTTP login session?

### Proxy listener và topology

- [ ] Proxy listener đang enabled và có host/port thực được xác minh?
- [ ] Browser/client trỏ tới **ZAP listener**, không phải port app?
- [ ] Target app chạy ở URL thực và direct health/control đạt?
- [ ] Proxy/app port không bị xung đột?
- [ ] Listener không bị phơi rộng ra Internet hoặc mạng không được phép?
- [ ] Đã phân biệt loopback host, container và remote CI runner?
- [ ] Nếu dùng upstream proxy, quyền và đường mạng đã được kiểm tra?

### Trình duyệt và HTTPS

- [ ] Đã thử browser do ZAP khởi chạy hoặc cấu hình profile lab thủ công?
- [ ] Đã kiểm tra proxy bypass cho localhost/intranet/DNS?
- [ ] History ghi nhận request browser **thuộc run hiện tại**?
- [ ] Nếu HTTPS, CA ZAP chỉ được trust đúng **profile test** và được xác minh?
- [ ] Không tắt TLS verification toàn cục hoặc import CA vào toàn hệ thống không cần thiết?
- [ ] Đã phân biệt chứng chỉ browser nhận từ ZAP và chứng chỉ thật của target?
- [ ] Với mTLS/pinning hoặc browser policy, limitation đã được ghi rõ?
- [ ] Breakpoint/intercept không vô tình giữ request khiến browser chờ?

### Request/response và bằng chứng

- [ ] cURL direct và cURL proxied có expected result đúng?
- [ ] Với cURL loopback, cấu hình no-proxy/bypass đã được kiểm tra?
- [ ] ZAP History có đúng method, scheme, host, port và path?
- [ ] Request ID/trace marker, thời điểm và response status khớp?
- [ ] Content-Type/body/schema đúng business oracle, không chỉ HTTP 200?
- [ ] Passive processing đã hoàn tất nếu kết luận về passive alerts?
- [ ] Raw report có run ID/version/scope và được phân loại đúng độ nhạy cảm?
- [ ] Không gọi “0 alerts” là “0 vulnerabilities” hoặc “mọi route đã test”?

### Context, authentication và coverage

- [ ] Context include chỉ chứa host/URL được phép?
- [ ] Context exclude và active scan plan không nhắm IdP/CDN ngoài quyền?
- [ ] Scope được kiểm tra bằng vài URL positive/negative thay vì tin một regex chưa thử?
- [ ] Có phân biệt method/action permissions với URL pattern?
- [ ] Đã chọn Safe/Protected mode phù hợp nhưng không dựa vào mode thay giấy phép kiểm thử?
- [ ] Nếu app có auth, canary trả đúng identity, role, tenant và expected schema?
- [ ] Có positive fixture và negative authorization control cho các route quan trọng?
- [ ] Route/method/role/fixture chưa được kiểm tra ghi NOT_TESTED hoặc INCOMPLETE?
- [ ] Có phân biệt logged-in browser với authenticated scan job thực?

### Kết thúc lab và chuẩn bị CI/CD

- [ ] Đã ghi execution status, analysis validity, coverage và policy decision riêng?
- [ ] Session/raw traffic không bị đính kèm vào ticket/PR công khai?
- [ ] Sanitized report đã bỏ token, cookie, PII và URL/query nhạy cảm theo policy?
- [ ] Đã kiểm tra scan mode, approved plan, time/rate limits trước khi tự động hóa?
- [ ] Nếu scanner/collector fail, final gate không tự biến thành PASS?
- [ ] Có postflight health, fixture cleanup và thu hồi test tokens?
- [ ] Đã đóng browser lab, khôi phục proxy settings và xử lý CA test sau buổi học?
- [ ] Có biên bản PASS/INCOMPLETE với bằng chứng và giới hạn rõ ràng?

## 19. Kết luận

**Khởi tạo phiên ZAP và cấu hình proxy cho ứng dụng thử nghiệm** là bước thiết yếu để một lượt DAST có thể quan sát được đúng ứng dụng đang chạy. Trước khi xem cảnh báo, người thực hành cần phân biệt **ZAP session**, **proxy listener**, **Context** và **phiên đăng nhập của ứng dụng**; thiết lập browser hoặc cURL đi qua listener; kiểm tra HTTPS/CA ở phạm vi lab; xác nhận request và response thực xuất hiện trong **History**.

Thiết lập thành công không dừng ở việc browser mở được trang. Cần có **direct và proxied positive controls**, đúng target build/route/method, đúng status và Content-Type, Context giới hạn host được phép, cùng auth/role/fixture canary khi ứng dụng có bảo vệ. Nếu ZAP chỉ thấy login, traffic không đi qua proxy hoặc scanner chạy sai environment, kết luận phải là **NOT_OBSERVED/INCOMPLETE**, chứ không phải “0 alerts = an toàn”.

Sau khi luồng proxy được xác minh, nhóm mới nên thu thập passive evidence, bảo vệ session/report và chuẩn bị các phép kiểm tra có scope cho CI/CD. Active scanning chỉ phù hợp khi có **phê duyệt, dữ liệu giả, health/stop policy, limits và cleanup**. Kết hợp những bằng chứng DAST này với phân tích SAST từ Semgrep/CodeQL giúp reviewer kiểm chứng giả thuyết trên **đúng mã nguồn và đúng bản ứng dụng đang chạy**, tránh cả cảnh báo sai lẫn khoảng trống kiểm thử.
