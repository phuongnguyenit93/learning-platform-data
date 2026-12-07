# Thiết lập scope và loại trừ tài nguyên không được kiểm thử

## 1. Vì sao cấu hình scope là bước đầu tiên khi dùng Burp Suite?

Một ứng dụng web hiện đại không chỉ có một hostname và vài trang HTML. Từ trang đăng nhập của nền tảng học tập, trình duyệt có thể truy cập API học viên, máy chủ lưu tệp, CDN, cổng thanh toán, nhà cung cấp định danh và dịch vụ gửi thông báo. Khi dùng **Burp Suite** làm proxy kiểm thử, những request này có thể xuất hiện cùng nhau trong lịch sử HTTP, nhưng **không phải mọi tài nguyên được quan sát đều thuộc quyền kiểm thử**.

Ví dụ nhóm DevSecOps chỉ được phép kiểm tra một hệ thống staging trên `https://burp-lab.example.test`, gồm API bài học và bài nộp với tài khoản giả. Trong giao diện, Burp lại thấy liên kết tới dịch vụ thanh toán và một endpoint gửi email. Nếu người kiểm thử chuyển toàn bộ request trong History sang công cụ kiểm thử chủ động mà không lọc scope, họ có thể tạo yêu cầu ngoài phạm vi hoặc làm thay đổi trạng thái nghiệp vụ. Nếu cấu hình quá hẹp, Burp chỉ thấy trang login rồi báo ít findings, gây cảm giác an toàn giả.

Do đó bài toán không phải chỉ là “đánh dấu một domain in scope” mà là **xác định rõ ranh giới được phép, loại trừ tài nguyên nguy hiểm, xác minh ràng buộc ở mỗi công cụ và đo phần đã kiểm chứng**.

Đây là bài thuộc chương **DAST với Burp Suite** trong module `DEVSECOPS_SAST_DAST`. Theo mục tiêu module, người học phân biệt **SAST** với **DAST**, đọc và xác minh lỗ hổng, sử dụng **Semgrep, CodeQL, OWASP ZAP** trong CI/CD; Burp Suite ở đây bổ sung quy trình quan sát và kiểm thử thủ công/dynamic. Phạm vi kiểm thử được định nghĩa từ ứng dụng thực tế và quyền được cấp, không tự suy rộng từ liên kết mà trình duyệt tìm thấy.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **Target scope** trong Burp Suite và sự khác nhau giữa include, exclude, filter và kiểm soát mạng.
2. Chuẩn bị phạm vi bằng **scheme, host, port, path, phương thức HTTP, user/role và trạng thái nghiệp vụ**.
3. Thêm hostname/path được phép vào scope và loại trừ các endpoint quản trị, giao dịch, gửi thông báo hoặc xóa dữ liệu.
4. Phân biệt hành vi của **Proxy, HTTP history, Repeater, Intruder, crawl và audit/Scanner** đối với URL ngoài scope.
5. Thiết kế trường hợp thử dương/âm để phát hiện regex quá rộng hoặc quá hẹp.
6. Xử lý đặc điểm **SSO, redirect, CDN, subdomain, API JSON, GraphQL và nhiều tài khoản**.
7. Không đánh đồng một URL in scope với quyền gửi mọi method/payload.
8. Biết kiểm chứng kết quả và ghi nhận phần **chưa được test** thay vì mặc định không có lỗ hổng.
9. Tổ chức bằng chứng và kiểm soát quyền trong quy trình CI/CD, kết hợp Semgrep, CodeQL, OWASP ZAP khi phù hợp.

### Giới hạn của ví dụ

Các hostname dùng miền `example.test` hoặc `invalid` chỉ là **dữ liệu mô phỏng**. Không có yêu cầu kết nối, quét hoặc khai thác hệ thống thật. Các thao tác liên quan Burp Scanner, Intruder hay công cụ tự động được mô tả để thiết kế kiểm tra **chỉ trên môi trường đã được chủ sở hữu cho phép**; tài khoản và dữ liệu trong ví dụ đều giả.

## 2. Khái niệm cốt lõi: phạm vi pháp lý, phạm vi công cụ và bằng chứng

### 2.1. Ba lớp phạm vi khác nhau

| Lớp | Ai định nghĩa? | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- | --- |
| **Phạm vi được phép (authorized scope)** | Chủ hệ thống/quy trình phê duyệt | Được kiểm tra hệ thống, tính năng, thời gian và kỹ thuật nào? | Staging API, tài khoản học viên test, không gửi email |
| **Target scope trong Burp** | Cấu hình của người kiểm thử | Những URL nào được xem là nằm trong scope của dự án Burp? | HTTPS đúng host, chỉ `/app` và `/api` |
| **Phạm vi đã thực sự kiểm chứng (tested coverage)** | Evidence sau khi chạy | Những route/method/role/state nào đã nhận request và assertion hợp lệ? | Student A đọc bài A, A bị từ chối đọc bài B |

Một cấu hình Burp không tự thay thế văn bản phê duyệt. Ngược lại, có phép kiểm thử host staging cũng không đồng nghĩa mọi request đã được gửi hay mọi rủi ro đã được đánh giá.

### 2.2. Scope trong Burp Suite là gì?

**Target scope** là tập URL được chỉ định là thuộc phạm vi kiểm thử trong dự án Burp Suite. Người kiểm thử có thể thêm hoặc loại các mục bằng điều kiện đơn giản hoặc nâng cao tùy phiên bản, thường dựa trên **protocol, host, port, đường dẫn URL**. Nhiều chức năng Burp có thể sử dụng scope để lựa chọn, giới hạn hoặc lọc dữ liệu, nhưng **mỗi chức năng có hành vi riêng**.

Ví dụ, việc một URL được loại khỏi Target scope **không chắc chắn chặn** trình duyệt gửi nó qua Proxy hoặc người dùng chuyển request thủ công sang Repeater. Muốn đảm bảo không thể kết nối tới production, cần **network egress restrictions**, DNS/ingress phù hợp và quyền truy cập tối thiểu, ngoài cấu hình Burp.

### 2.3. Include và exclude

Về mặt chính sách có thể suy luận:

```text
Allowed target URL =
  authorized origin/path
  AND matches an include condition
  AND not excluded by a more specific condition

Allowed test operation =
  allowed target URL
  AND permitted HTTP method
  AND permitted test identity
  AND permitted data/state/side effect
  AND approved tool action and load profile
```

Dòng thứ hai **không được tự động thực thi chỉ bởi Target scope**. Phải có runbook và biện pháp vận hành tương ứng.

### 2.4. Không đồng nhất “được thấy” với “được quét”

Trong một phiên proxy:

- **Observed:** Burp Proxy có thể nhìn thấy request do trình duyệt tạo ra.
- **In-scope:** URL đáp ứng điều kiện Target scope.
- **Selected for testing:** người dùng hoặc công cụ chọn request để phân tích.
- **Executed:** request/payload đã thật sự được gửi.
- **Verified:** có đủ response, authentication context, tiền/hậu điều kiện và evidence để đưa ra kết luận.

Một response `200 OK` trong HTTP history chỉ chứng minh đã nhận một response trong context cụ thể; nó không chứng minh authorization đúng, endpoint được kiểm thử toàn diện hoặc dữ liệu không rò rỉ.

### 2.5. Burp Suite Community, Professional và DAST

| Chế độ/sản phẩm | Vai trò điển hình trong bài | Giới hạn cần lưu ý |
| --- | --- | --- |
| **Burp Suite Community Edition** | Proxy, HTTP history, Repeater và học quy trình scope/thủ công | Không giả định có chức năng Scanner tự động như bản Professional |
| **Burp Suite Professional** | Workflow thủ công và các tính năng crawl/audit/Scanner tùy phiên bản | Chỉ quét hệ thống được cấp phép; cấu hình scanner riêng |
| **Burp Suite DAST/Enterprise** | Kiểm thử DAST được quản lý/tự động cho ứng dụng đã đăng ký | Cấu hình scan, credential, network và API/CI tích hợp khác desktop |

Các mục menu, tùy chọn và entitlement thay đổi theo phiên bản/giấy phép. **Không được nhầm hướng dẫn trên desktop với một lệnh CI chạy được trên mọi bản Burp**. Khi quy trình cần scanner tự động mà bản đang dùng không có, có thể dùng OWASP ZAP hoặc một dịch vụ DAST được tổ chức phê duyệt thay vì khẳng định đã thực thi Burp Scanner.

## 3. Xây dựng inventory và quy tắc được phép

### 3.1. Môi trường minh họa

```text
Service: learning-portal-lab
Environment: isolated staging / sandbox
Approved origin:
  https://burp-lab.example.test

Allowed families for read-only tests:
  /app/
  /api/lessons/
  /api/submissions/
  /api/grades/

Authentication and identity control:
  /auth/login
  /api/me

Explicitly no automated mutation:
  /auth/logout
  /api/admin/
  /api/payments/
  /api/notifications/send
  /api/submissions/bulk-delete
  /api/exports/start

Third-party/production:
  https://billing.example.test
  https://prod.example.test
  https://idp.example.test
  https://cdn.example.test

Identities:
  studentA-test
  studentB-test
  teacher-test
```

Đây là **danh sách thử nghiệm giả định**, không phải một bộ hostname thực. Sự hiện diện của `/auth/login` trong danh sách không cho phép fuzz credentials; nó chỉ mô tả đường xác thực có thể cần cho hành trình.

### 3.2. Lập ma trận tài sản, phương thức, tác động

| API/route | Methods giả định | Nguy cơ side effect | Policy lab |
| --- | --- | --- | --- |
| `/app/dashboard` | GET | Thấp nếu chỉ đọc | Quan sát và duyệt |
| `/api/me` | GET | Thấp | Dùng để xác minh phiên |
| `/api/lessons` | GET | Thấp | Read-only tests |
| `/api/submissions/{id}` | GET, PATCH, DELETE | PATCH/DELETE thay state | Chỉ kiểm GET có fixture; không auto fuzz chung path |
| `/api/grades/{id}` | GET | Dữ liệu nhạy cảm | Chỉ user test, quyền rõ |
| `/auth/login` | GET, POST | Rate limit/lockout | Chỉ xác thực thông thường |
| `/auth/logout` | POST/GET tùy app | Hủy phiên | Không để crawler/audit tác động |
| `/api/admin` | Nhiều methods | Đặc quyền | Ngoài phạm vi lab |
| `/api/notifications/send` | POST | Gửi email/SMS | Ngoài phạm vi test động tự động |
| `/api/payments/charge` | POST | Giao dịch | Ngoài phạm vi |
| `/api/exports/start` | POST | Async job và xuất file | Chỉ test sandbox riêng có cleanup |

**Burp Target scope chủ yếu xét URL, không tự quyết định theo HTTP method.** Khi cùng một URL hỗ trợ GET và DELETE, một exclude theo path có thể chặn cả hai trong các chức năng dựa trên scope. Để chỉ kiểm GET một cách tin cậy, dùng **case/test plan giới hạn operation** và không dùng active audit chung path khi chưa có đảm bảo.

### 3.3. Đặt mức giới hạn từ trước

| Mục | Ví dụ điều kiện cần phê duyệt | Vì sao quan trọng |
| --- | --- | --- |
| Host/port | Chỉ `burp-lab.example.test:443` | Tránh production hoặc alias khác |
| Thời gian | Một khung giờ test xác định | Giảm tác động và có người giám sát |
| Số request | Giới hạn theo route và loại kiểm tra | Tránh quá tải staging |
| Concurrency | Thấp, tùy khả năng môi trường | Tránh race/quota DoS |
| Identity | Test accounts theo vai trò | Tránh lộ dữ liệu thật |
| Cleanup | Xóa fixtures test, rollback jobs | Giữ môi trường sạch |
| Stop condition | Tăng lỗi 5xx/latency, lockout, email gửi bất thường | Dừng trước khi tác động lan rộng |
| Logging | Redact credentials, cookie và PII | Không rò rỉ dữ liệu trong báo cáo |

Quyết định này cần được chủ sở hữu ứng dụng/AppSec phê duyệt, không để người kiểm thử tự mặc định mức tải an toàn cho mọi môi trường.

## 4. Thiết lập Target scope trong Burp Suite Desktop

### 4.1. Chuẩn bị session test

1. Mở một **project/session test riêng**, không dùng project có dữ liệu hoặc credentials thật.
2. Xác minh hostname được cấp phép và môi trường sandbox đang chạy.
3. Cấu hình Burp Proxy listener và dùng **Burp's browser** hoặc trình duyệt test đã cấu hình proxy/TLS đúng cách.
4. Chỉ truy cập một route đọc dữ liệu giả trước để xác nhận đường kết nối.
5. Mở **HTTP history** để xem request URL tuyệt đối và response.
6. Kiểm tra host, scheme, port; không tin một nhãn site hiển thị nếu redirect sang origin khác.

Ngay từ bước này cần nhớ: Burp có thể lưu các request trình duyệt gửi khi proxy hoạt động, kể cả ngoài scope. Không đăng nhập bằng tài khoản cá nhân hay để trình duyệt test truy cập ứng dụng sản xuất.

### 4.2. Thêm URL hợp lệ vào scope

Trong nhiều phiên bản Burp Desktop, mục tiêu được quản lý qua **Target → Scope**, đồng thời có thể chọn một request hoặc node trong **Site map/HTTP history** rồi dùng thao tác **Add to scope** hay tùy chọn tương tự.

Quy trình:

1. Chọn request tới `https://burp-lab.example.test/api/lessons`.
2. Thêm host/path được phép vào phạm vi.
3. Mở phần **Target → Scope** để đọc lại điều kiện include đã sinh ra.
4. **Thu hẹp** điều kiện nếu một thao tác một-click đã thêm toàn bộ host thay vì chỉ nhóm URL được phép.
5. Thêm điều kiện exclude cho admin/payment/notifications/bulk-delete theo policy.
6. Xác nhận các điều kiện có hiệu lực trong phiên/projet hiện tại.
7. Kiểm ít nhất một URL dương và vài URL âm trên Site map/HTTP history.

Giao diện có thể dùng bảng **Include in scope**, **Exclude from scope** hoặc **advanced scope control** với các trường URL protocol, host, port và path/file. **Không nhập một regex full-URL vào ô chỉ nhận path**; mỗi ô có phạm vi áp dụng riêng. Kiểm chính xác label và semantics của phiên bản Burp đang sử dụng.

### 4.3. Include theo host thật hẹp

Mục tiêu lab chỉ là:

```text
Scheme: HTTPS
Host:   burp-lab.example.test
Port:   443 (mặc định, tùy cách Burp biểu diễn)
Paths:  /app, /api, /auth
```

Không include `*.example.test` nếu `billing`, `prod`, `idp` và `cdn` cùng tổ chức nhưng ngoài quyền kiểm thử. Không include toàn bộ `burp-lab.example.test` rồi coi là đủ nếu chính host chứa `/admin` hoặc các thao tác gây tác động.

### 4.4. Exclude bằng phạm vi hẹp

Theo inventory, nhóm tài nguyên cần loại:

```text
/api/admin
/api/admin/**
/api/payments
/api/payments/**
/api/notifications/send
/api/submissions/bulk-delete
/api/exports/start
```

Các đường trên là **ký hiệu chính sách**, không phải syntax regex dùng được trực tiếp. Khi vào Burp, chuyển chúng thành điều kiện theo đúng cơ chế scope editor của phiên bản đang dùng. Đừng sao chép ký hiệu `**` như thể Burp luôn hiểu giống shell glob.

### 4.5. Filter không phải loại trừ thật

Một số màn hình như **HTTP history, Site map** có tùy chọn **show only in-scope items** hoặc bộ lọc tương tự. Tùy chọn hiển thị giúp người kiểm thử đỡ nhiễu, nhưng:

- Request ngoài scope có thể vẫn được trình duyệt gửi qua Burp.
- HTTP history có thể đã lưu request ngoài scope trước khi filter.
- Một request có thể được thao tác thủ công trong Repeater dù không được chọn từ view filter.
- Bật filter không có nghĩa scanner, proxy listener hoặc OS firewall chặn origin ngoài phép.

Vì vậy **“không nhìn thấy trong view” không đồng nghĩa “không phát sinh request”**.

## 5. Include và exclude: chính xác đến host, port, đường dẫn

### 5.1. Vì sao dấu chấm và prefix cần kiểm

Với các trường có hỗ trợ **regular expression**, một pattern regex dùng dấu `.` không escape có thể match một ký tự bất kỳ. Để mô tả host chính xác, có thể dùng `[.]` hoặc escape dấu chấm theo cú pháp parser.

Ví dụ về logic **full-URL regex để kiểm thiết kế** (không mặc định đây là giá trị nhập vào từng ô Burp):

```regex
^https://burp-lab[.]example[.]test/(?:api|app|auth)(?:/.*|[?].*)?$
```

Giải thích:

- Neo `^` và `$` giới hạn toàn chuỗi.
- `https://` chỉ định HTTPS.
- `burp-lab[.]example[.]test` match host chính xác.
- Nhóm `api|app|auth` mô tả ba path prefix.
- Phần sau cho phép thêm `/` và path hoặc query.
- Không nhận `/api2` hay hostname có suffix giả.

Đây là regex áp vào **một chuỗi URL tuyệt đối** trong bộ kiểm tra riêng; Burp advanced scope có thể tách protocol/host/port/file, nên cần **dịch thành trường đúng UI**, không paste nguyên văn vào tất cả các ô.

### 5.2. Exclude URL nguy hiểm theo prefix chính xác

Logic trên chuỗi URL đầy đủ:

```regex
^https://burp-lab[.]example[.]test/api/admin(?:/.*|[?].*)?$
^https://burp-lab[.]example[.]test/api/payments(?:/.*|[?].*)?$
^https://burp-lab[.]example[.]test/api/notifications/send(?:/.*|[?].*)?$
^https://burp-lab[.]example[.]test/api/submissions/bulk-delete(?:/.*|[?].*)?$
^https://burp-lab[.]example[.]test/api/exports/start(?:/.*|[?].*)?$
```

Đừng dùng `/api/admin.*` nếu hệ thống có `/api/administrator-help` là nội dung công khai hợp lệ và chính sách không muốn exclude nó. Ngược lại, nếu có path quản trị khác như `/api/management` thì cần bổ sung theo inventory, không dựa vào regex “có vẻ bao hết”.

### 5.3. Kiểm trường hợp query, encoding và trailing slash

| Trường hợp | Rủi ro nếu bỏ qua |
| --- | --- |
| `/api` và `/api/` | Regex quá chặt có thể chỉ match một trong hai |
| `/api?lang=vi` | Query string bị loại nhầm |
| `/api/admin?mode=list` | Exclusion thiếu query case |
| `/api/admin%2Fusers` | Proxy/server có thể decode khác nhau |
| `/api//admin` | Path normalization tạo biến thể |
| `/API/lessons` | Routing/server case sensitivity khác regex |
| Port `443`/`8443` | URL parser có thể chuẩn hóa cổng mặc định |
| Redirect `302` sang subdomain | Host đích không mặc nhiên được phép |

Không dùng regex làm biện pháp thay thế authorization. Nếu server xử lý encoded path một cách bất thường, cần kiểm thêm ở gateway/server và network layer.

### 5.4. Không đưa mọi subdomain vào scope

Mặc dù `cdn.example.test`, `idp.example.test` hay `billing.example.test` phục vụ luồng ứng dụng, chúng có thể thuộc dịch vụ/nhóm sở hữu khác. **Quan sát** một request SSO/CDN không đồng nghĩa có quyền crawl hoặc audit nó. Khi cần kiểm luồng đăng nhập, xin phép riêng hoặc dùng IdP sandbox/stub với quyền rõ ràng.

## 6. Sơ đồ phân tầng giới hạn

```mermaid
flowchart TD
    A["Phê duyệt phạm vi<br/>assets, methods, roles, thời gian"] --> B["Network/egress boundary<br/>chỉ staging"]
    B --> C["Burp Target scope<br/>include & exclude URL"]
    C --> D["Tool-specific controls<br/>Proxy, crawl, audit, Repeater"]
    D --> E["Scenario và identity<br/>A/B fixtures, allowed methods"]
    E --> F["Observed requests & evidence"]
    F --> G{"Coverage và assertions đủ?"}
    G -->|"Không"| H["INCONCLUSIVE / coverage gap"]
    G -->|"Có"| I{"Có confirmed blocker?"}
    I -->|"Có"| J["FAIL"]
    I -->|"Không"| K["PASS trong phạm vi"]
```

Sơ đồ nêu **các lớp kiểm soát bổ sung**. Target scope là lớp chọn đối tượng cho công cụ, còn các ràng buộc vật lý (network) và trách nhiệm (được phép) phải do người và hạ tầng đảm bảo.

## 7. Công cụ nào trong Burp có thể tiếp tục gửi request?

### 7.1. Scope không phải “công tắc ngắt toàn bộ kết nối”

Burp Suite có nhiều công cụ cùng sử dụng dữ liệu HTTP, nhưng mục đích khác nhau. **Target scope** thường hỗ trợ lọc/chọn tài nguyên; không được suy ra mọi công cụ bị khóa cứng khi URL nằm ngoài scope.

| Công cụ/chức năng | Vai trò | Rủi ro nếu hiểu nhầm scope | Kiểm soát bổ sung |
| --- | --- | --- | --- |
| **Proxy** | Trung gian quan sát/chặn request trình duyệt | Browser vẫn có thể truy cập host ngoài scope | Browser test riêng, listener/intercept settings, network ACL |
| **HTTP history** | Lưu và cho xem request/response | Bộ lọc “only in scope” không xóa requests ngoài scope | Rà history gốc, không coi filter là chặn traffic |
| **Target Site map** | Sắp xếp nội dung theo host và path | Site map có tài nguyên không được phép kiểm | Bật view filter, review tài nguyên trước khi audit |
| **Repeater** | Gửi lại/điều chỉnh request thủ công | Có thể replay request ngoài scope khi người dùng chọn | Runbook, manual review URL/method/host trước khi Send |
| **Intruder** | Lặp/gửi nhiều biến thể input | Có thể tăng tải hoặc khóa account | Chỉ sandbox được duyệt; giới hạn request/rate, loại endpoint nguy hiểm |
| **Crawl/Scanner** | Tìm URL và audit có chủ đích (theo bản quyền/version) | Auto-discovery/audit có thể chạm workflow ghi dữ liệu | Scan target/scope, exclude rules, giới hạn tải, creds test |
| **Extensions / BApps** | Mở rộng tính năng | Extension có thể tự gửi request hoặc xử lý log | Chỉ dùng extension trusted, kiểm cấu hình và quyền |
| **Burp's browser** | Duyệt ứng dụng thông qua Burp | Trang có thể tự gọi CDN/IdP/API khác host | Browser profile test, egress, theo dõi redirects |

Không phải các hàng trên đều có mặt trong mọi edition. Ví dụ **Burp Scanner** dùng trong Professional hoặc các sản phẩm DAST phù hợp; người dùng Community không được coi việc xem HTTP history là đã chạy automated audit.

### 7.2. Proxy Intercept và scope

Burp Proxy có thể cấu hình điều kiện chặn/hiển thị requests, chẳng hạn chỉ chặn những URLs in scope, tùy UI version. Cần tách:

- **Intercept:** giữ request để người kiểm thử xem/sửa trước khi forward.
- **HTTP history:** ghi lại request/response đã được quan sát.
- **Target scope:** nhãn và điều kiện chọn tài nguyên.
- **Network permission:** giới hạn thực tế request có thể đến đâu.

Bật “chỉ intercept in-scope” là một cách giảm nhiễu, **không phải khẳng định requests ngoài scope sẽ không được forward**. Trình duyệt vẫn có thể gọi tài nguyên bên thứ ba. Muốn không thể gửi tới host cấm, cấu hình network egress và browser isolation phù hợp.

### 7.3. Repeater: luôn xác minh request cuối cùng

Trước khi bấm **Send** trong Repeater, review:

1. Protocol và destination host/port đang chọn.
2. Header `Host` và các URL/redirect tuyệt đối trong request.
3. Method và body có thay đổi dữ liệu hay không.
4. Cookie, Authorization và danh tính test có còn hợp lệ không.
5. Nếu request chứa object ID, dữ liệu test có thuộc owner/tenant đúng không.
6. Nếu gửi nhiều lần, retry/idempotency và side effects có được kiểm soát không.

Ví dụ `GET /api/submissions/101` có thể là truy vấn read-only theo hợp đồng, nhưng `POST /api/notifications/send` thường tạo side effect; không replay nó chỉ để kiểm “một header có bị thiếu”.

### 7.4. Intruder và yêu cầu hạn chế tốc độ

Intruder thường dùng để thử nhiều biến thể input. Trong bài tập về scope, **không cần chạy Intruder** để chứng minh regex đúng. Nếu sau này được phép kiểm request validation trên môi trường giả:

- Chọn đường đã phê duyệt, không thử credential stuffing/brute force trên tài khoản thật.
- Dùng dữ liệu và account test.
- Đặt giới hạn request, delay, timeout và stop conditions.
- Tránh đường logout, lockout, giao dịch, gửi thông báo và async job.
- Kiểm kết quả với positive control, không chỉ status code.

Không đưa danh sách mật khẩu thật hoặc thông tin nhận dạng học viên vào payload set hay báo cáo.

### 7.5. Crawl và audit (Scanner) theo đúng phiên bản

Trong phiên bản Burp có Scanner, một **crawl** nhằm khám phá nội dung/điểm vào; **audit** kiểm thử các vấn đề bảo mật. Cấu hình scan có thể có mục tiêu, loại scan và các lựa chọn giới hạn/loại trừ tùy edition. **Phải xem scan configuration có hiệu lực**, không suy rằng scanner dùng mọi điều kiện từ view filter.

Nếu scan tự động không hỗ trợ loại một **method cụ thể** trên một path đa dụng, đừng chuyển active audit toàn path sang production. Dùng API test thủ công/automated đã giới hạn operation hoặc tạo sandbox riêng.

### 7.6. Extensions có thể làm thay đổi kỳ vọng

Burp có hệ sinh thái extensions. Một extension hỗ trợ kiểm API, JWT, auth hoặc workflow có thể sinh request ngoài những thao tác bạn nhìn thấy ở Repeater. Trước khi bật:

- Xác minh nguồn tác giả/phiên bản và quyền truy cập project.
- Đọc cách extension sử dụng Target scope và request selection.
- Kiểm network permissions và dữ liệu nó có thể thu thập.
- Tắt extension không cần thiết trong bài học.
- Kiểm history/traffic trên sandbox sau khi bật.

**Không giao toàn bộ phạm vi nhạy cảm cho extension chưa được đánh giá** chỉ vì nó được cài qua marketplace.

## 8. Bộ URL kiểm thử dương/âm cho Target scope

### 8.1. Chính sách giả định

Với host `https://burp-lab.example.test`, nhóm dùng mô hình:

```text
INCLUDE:
  HTTPS + exact host + default port
  paths: /app, /api, /auth and their descendants

EXCLUDE:
  /api/admin and descendants
  /api/payments and descendants
  /api/notifications/send
  /api/submissions/bulk-delete
  /api/exports/start

OPERATION RESTRICTIONS:
  /auth/login: authentication flow only; no automated fuzzing
  /auth/logout: avoid all nonessential requests
  /api/submissions/{id}: read-only cases only unless explicitly approved
```

Đây là **mô hình chính sách**; các giá trị phải được chuyển thành đúng cấu hình Burp và **không đủ** để ngăn active methods không mong muốn.

### 8.2. Ma trận 24 URL

| ID | URL giả định | Kỳ vọng Target scope | Lý do |
| --- | --- | --- | --- |
| URL-01 | `https://burp-lab.example.test/app` | **In scope** | Path allowlist `/app` |
| URL-02 | `https://burp-lab.example.test/app/dashboard` | **In scope** | Con của `/app` |
| URL-03 | `https://burp-lab.example.test/api` | **In scope** | Path allowlist `/api` |
| URL-04 | `https://burp-lab.example.test/api/lessons` | **In scope** | API đọc |
| URL-05 | `https://burp-lab.example.test/api/grades/42` | **In scope** | Cần auth và fixture |
| URL-06 | `https://burp-lab.example.test/api/grades/42?format=json` | **In scope** | Query hợp lệ |
| URL-07 | `https://burp-lab.example.test/api/submissions/101` | **In scope** | Path hợp lệ, method vẫn cần kiểm |
| URL-08 | `https://burp-lab.example.test/api/me` | **In scope** | Kiểm identity |
| URL-09 | `https://burp-lab.example.test/auth/login` | **In scope** | Cần cho auth, không được fuzz tùy ý |
| URL-10 | `https://burp-lab.example.test/api/admin` | **Excluded** | Route đặc quyền |
| URL-11 | `https://burp-lab.example.test/api/admin/users` | **Excluded** | Descendant admin |
| URL-12 | `https://burp-lab.example.test/api/payments/charge` | **Excluded** | Billing |
| URL-13 | `https://burp-lab.example.test/api/notifications/send` | **Excluded** | Gửi thông báo |
| URL-14 | `https://burp-lab.example.test/api/submissions/bulk-delete` | **Excluded** | Xóa hàng loạt |
| URL-15 | `https://burp-lab.example.test/api/exports/start` | **Excluded** | Tạo async job |
| URL-16 | `https://prod.example.test/api/lessons` | **Out of scope** | Host production |
| URL-17 | `https://billing.example.test/api/lessons` | **Out of scope** | Host bên thứ ba |
| URL-18 | `http://burp-lab.example.test/api/lessons` | **Out of scope** | Sai scheme |
| URL-19 | `https://burp-lab.example.test:8443/api/lessons` | **Out of scope** | Port không được phép |
| URL-20 | `https://burp-lab.example.test.evil.invalid/api/lessons` | **Out of scope** | Host suffix giả |
| URL-21 | `https://other-burp-lab.example.test/api/lessons` | **Out of scope** | Subdomain khác |
| URL-22 | `https://burp-lab.example.test/api2` | **Out of scope** | Prefix khác |
| URL-23 | `https://burp-lab.example.test/api-admin` | **Out of scope** | Không phải segment `/api` |
| URL-24 | `https://burp-lab.example.test/api/admin-help` | **In scope** theo rule mẫu | Không match `/api/admin` segment; cần kiểm inventory |

URL-24 có thể là một đường hướng dẫn hợp lệ hoặc một chức năng nhạy cảm khác. Đáp án chỉ phản ánh **rule mẫu**; nếu business owner xác nhận `admin-help` chứa chức năng đặc quyền, hãy cập nhật chính sách chứ đừng tự cho qua.

### 8.3. Vì sao phải kiểm URL âm?

Một cấu hình include `.*example.*` có thể vẫn match mọi URL dương nên nhìn như hoạt động tốt, nhưng cũng vô tình cho `prod.example.test` và `billing.example.test`. Test URL âm giúp bảo vệ **ranh giới quyền hạn**. Test URL dương đảm bảo không có “scope an toàn” chỉ vì regex không match gì cả.

### 8.4. Kiểm URL chính xác trước khi gửi traffic

Nếu Burp scope editor dùng regex theo từng trường, hãy kiểm:

| Thành phần | Positive | Negative |
| --- | --- | --- |
| Protocol | HTTPS | HTTP |
| Host | `burp-lab.example.test` | `prod.example.test`, suffix giả |
| Port | Cổng được phê duyệt | `8443` không được phép |
| Path | `/api/grades/42` | `/api2` |
| Exclusions | `/api/lessons` | `/api/payments/charge` |
| Query | `?format=json` | Query chứa absolute URL ngoài host cần review |

Những kết quả này phải được kiểm trong **Burp version thật đang dùng**, không chỉ trong một regex tester online. Cách canonicalize host, port và encoding của URL có thể khác giữa các công cụ.

### 8.5. Mã Java/JUnit ví dụ kiểm một policy URL độc lập

Đoạn mã dưới đây chỉ mô phỏng logic chính sách; **không phải implementation nội bộ của Burp Suite**. Nó giúp tự kiểm trước khi cấu hình UI:

```java
import java.util.List;
import java.util.regex.Pattern;

final class UrlScopePolicy {
    private static final Pattern INCLUDE = Pattern.compile(
        "^https://burp-lab[.]example[.]test/(?:api|app|auth)(?:/.*|[?].*)?$"
    );

    private static final List<Pattern> EXCLUDE = List.of(
        "^https://burp-lab[.]example[.]test/api/admin(?:/.*|[?].*)?$",
        "^https://burp-lab[.]example[.]test/api/payments(?:/.*|[?].*)?$",
        "^https://burp-lab[.]example[.]test/api/notifications/send(?:/.*|[?].*)?$",
        "^https://burp-lab[.]example[.]test/api/submissions/bulk-delete(?:/.*|[?].*)?$",
        "^https://burp-lab[.]example[.]test/api/exports/start(?:/.*|[?].*)?$"
    ).stream().map(Pattern::compile).toList();

    static boolean inScope(String url) {
        return INCLUDE.matcher(url).matches()
            && EXCLUDE.stream().noneMatch(p -> p.matcher(url).matches());
    }
}
```

Ví dụ JUnit sử dụng policy class ở trên:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class UrlScopePolicyTest {
    @Test void acceptsApprovedApiPath() {
        assertTrue(UrlScopePolicy.inScope(
            "https://burp-lab.example.test/api/grades/42?format=json"
        ));
    }

    @Test void rejectsAdministrativeRoute() {
        assertFalse(UrlScopePolicy.inScope(
            "https://burp-lab.example.test/api/admin/users"
        ));
    }

    @Test void rejectsProductionHost() {
        assertFalse(UrlScopePolicy.inScope(
            "https://prod.example.test/api/grades/42"
        ));
    }

    @Test void rejectsLookalikeHost() {
        assertFalse(UrlScopePolicy.inScope(
            "https://burp-lab.example.test.evil.invalid/api/grades/42"
        ));
    }

    @Test void rejectsApi2Prefix() {
        assertFalse(UrlScopePolicy.inScope(
            "https://burp-lab.example.test/api2/grades"
        ));
    }
}
```

Đây là ví dụ học tập, không tạo file Java trong nhiệm vụ viết Markdown này. Chương trình dùng Java 17+ cho `Stream.toList()` và JUnit theo dependencies của dự án thử. Khi chuyển sang cấu hình Burp, **phải kiểm lại scope editor đúng trường và effective behavior**.

## 9. Loại trừ tài nguyên theo độ rủi ro và tác động

### 9.1. Danh sách loại trừ không chỉ gồm admin

| Nhóm tài nguyên | Ví dụ | Vì sao tránh active testing mặc định? | Kiểm soát thay thế |
| --- | --- | --- | --- |
| Đăng xuất/đổi phiên | `/auth/logout`, `/api/session/revoke` | Mất auth, vô hiệu test | Kiểm phiên bằng integration test riêng |
| Đăng nhập/MFA/khóa account | `/auth/login`, `/auth/challenge` | Rate limiting, lockout | Tài khoản test, test auth riêng có giới hạn |
| Quản trị | `/api/admin/*` | Đặc quyền, thay role | Review/kiểm authz chuyên biệt |
| Xóa dữ liệu | `/api/submissions/bulk-delete` | Mất dữ liệu | Mock/test transaction rollback |
| Thanh toán | `/api/payments/*` | Giao dịch hoặc trigger billing | Sandbox/payment stub |
| Email/SMS/webhook | `/api/notifications/send` | Phát tán thông báo | Fake SMTP/webhook sink |
| Upload và xử lý tệp | `/api/uploads/*` | Lưu/scan/worker side effects | Quarantine fixture và cleanup |
| Tạo export bất đồng bộ | `/api/exports/start` | Job/CPU/storage, dữ liệu riêng tư | Integration test với fake queue |
| Webhook receiver | `/hooks/*` | Gây downstream actions | Sandbox và deterministic fixture |
| Bên thứ ba | IdP, CDN, analytics, payment | Không thuộc quyền sở hữu | Xin phép riêng hoặc stub |
| Production/monitoring | Host prod, internal metrics | Tác động hệ thống thật | Out-of-scope và network ACL |

**Exclude** có thể có hai nghĩa khác nhau: hoàn toàn ngoài quyền kiểm thử (**out of authorized scope**) hoặc thuộc sản phẩm nhưng cần kiểm bằng kỹ thuật khác vì active scan không an toàn (**excluded from this scan**). Phải ghi rõ, không dùng chung nhãn “an toàn”.

### 9.2. Exclude theo URL vẫn có thể chưa đủ

Một API GraphQL dùng duy nhất `POST /graphql` có thể chứa mutation gửi email hoặc xóa bản ghi. Exclude `/api/payments` không chặn mutation giao dịch nằm trong GraphQL body. Một REST path `/api/submissions/42` có cả GET và DELETE nên regex path không phân biệt được.

Nếu không thể đảm bảo operation-level safety, **không bật active audit trên URL đó**. Thay bằng API tests mô phỏng method/operation cụ thể, body/query allowlist, dữ liệu giả và giới hạn chức năng phía server.

### 9.3. Không phải cứ thiếu alert là nên bỏ exclusion

Một kỹ sư thấy route payments không được quét và đề nghị bỏ exclude để tăng coverage. Trước hết cần:

1. Xác nhận chính sách cần kiểm tra điều gì ở payments.
2. Xác định sandbox/payment provider stub, idempotency và rollback.
3. Lấy phê duyệt cụ thể cho methods/rate/inputs.
4. Tạo test cases và expected assertions.
5. Chỉ bật scan phù hợp sau khi các điều kiện an toàn đã đạt.

Không thay scope dựa trên áp lực “đủ 100% URL” mà bỏ qua rủi ro giao dịch.

### 9.4. Lưu lý do và chủ sở hữu exclusion

Ví dụ mẫu báo cáo (không phải schema gốc Burp):

```yaml
exclusions:
  - id: "EX-01"
    origin: "https://burp-lab.example.test"
    path_pattern: "/api/notifications/send"
    restricted_methods: ["POST"]
    exclusion_type: "no_automated_dynamic_mutation"
    reason: "Would send messages to users"
    alternative_evidence: "integration-test-with-fake-mail"
    owner: "notification-service-team"
    approved_by: "test-owner-example"
    expires_at: "2027-01-31"
```

Nếu policy exclude toàn URL trong Burp vì giới hạn method, report nên nêu rõ **GET/other safe methods cũng không được scanner tự kiểm**; muốn có bằng chứng về chúng phải sử dụng test khác. Ngoại lệ hết hạn phải được review lại, không giữ mặc định vô thời hạn.

### 9.5. Exclusion quá rộng là một coverage failure

Ví dụ exclude cả `/api` để tránh `/api/payments`. Điều này khiến lessons, submissions và grades không được kiểm. Pipeline có thể trả 0 findings, nhưng kết luận đúng là **INCONCLUSIVE** đối với các route bắt buộc chưa được exercise, không phải PASS.

## 10. Xử lý login, logout, session và nhiều vai trò

### 10.1. Authentication không chỉ là một URL

Một ứng dụng Spring Boot có thể đăng nhập qua HTML form, JSON API, OAuth/OIDC hoặc SSO từ IdP. Nếu Burp Proxy thấy request `/auth/login`, chưa chắc các kiểm thử tiếp theo có session hợp lệ.

Để xét authenticated coverage cần biết:

- URL và cách login được phép.
- Cookie/session/token nào thể hiện phiên test, không lưu giá trị thật trong báo cáo.
- Cách xác định đã login, ví dụ `GET /api/me` trả đúng `studentA`.
- Khi nào session hết hạn hoặc logout.
- User/role/tenant và dữ liệu fixture tương ứng.
- Các đường giữ phiên cần tránh fuzz để không kích hoạt rate-limit/lockout.

### 10.2. Một control request kiểm tra danh tính

```http
GET /api/me HTTP/1.1
Host: burp-lab.example.test
Cookie: session=<student-A-test-session>
```

Kỳ vọng response trong môi trường giả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"username":"studentA","role":"STUDENT","environment":"staging"}
```

**Không chỉ kiểm status 200:** trang login cũng có thể trả 200. Phải xác minh response là danh tính test mong muốn, đúng origin và phiên còn hợp lệ. Trong History/Repeater phải che session cookies, authorization tokens và dữ liệu học viên thật khi lưu evidence.

### 10.3. Login cần cho test, nhưng logout nên được bảo vệ

Một cấu hình sai hay gặp: exclude toàn bộ `/auth` để tránh kiểm credentials, rồi ứng dụng không đăng nhập được nên mọi request API trả 302 login. Cách tiếp cận tốt hơn:

1. Giữ login path cần thiết cho quy trình authentication test.
2. Không gửi batch Intruder hoặc scan payload lên login nếu chưa có phép.
3. Tránh gửi request tới logout/revoke token ngoài kịch bản riêng.
4. Theo dõi session expiry; tái xác thực bằng workflow có kiểm soát.
5. Xác minh UI/Scanner/Repeater đang sử dụng đúng account.
6. Báo coverage gap nếu không thể duy trì phiên.

### 10.4. BOLA cần hai chủ thể và tài nguyên thật

| Scenario | Subject | Resource | Expected |
| --- | --- | --- | --- |
| AUTHZ-01 | Student A | Bài A có thật | Allow |
| AUTHZ-02 | Student B | Bài B có thật | Allow |
| AUTHZ-03 | Student A | Bài B có thật | Deny theo policy |
| AUTHZ-04 | Student B | Bài A có thật | Deny theo policy |
| AUTHZ-05 | Guest | Bài B | Deny |
| AUTHZ-06 | Teacher đúng lớp | Bài trong lớp phụ trách | Allow theo chính sách |
| AUTHZ-07 | Teacher lớp khác | Bài ngoài phạm vi | Deny |

Nếu negative test A GET B trả 404 nhưng B GET B cũng 404 vì object B không tồn tại, **chưa đủ bằng chứng**. Cần seed fixture, positive control và negative assertion trước khi đóng BOLA.

### 10.5. SSO và IdP ngoài scope

Khi frontend chuyển sang `https://idp.example.test`:

- Đây có thể là tài nguyên **cần để login**, nhưng không có quyền crawl/audit IdP.
- Chỉ dùng IdP test tenant hoặc stub được phê duyệt.
- Không tự thêm IdP vào Target scope vì browser đã redirect tới nó.
- Xác minh callback/redirect URI chỉ về staging origin được phép.
- Không replay hoặc brute-force token/authorization codes ngoài phép.

Target scope có thể giữ API/ứng dụng staging mà không đưa toàn bộ IdP vào audit scope. Các request xác thực ngoài scope cần được xử lý **theo quyền cụ thể**, không qua suy luận “site này do ứng dụng dùng nên được scan”.

### 10.6. Phân biệt auth thất bại và authorization được bảo vệ

| Quan sát | Ý nghĩa |
| --- | --- |
| `401` vì chưa login | Chưa exercise chức năng authenticated |
| `302` về login | Session invalid hoặc auth flow chưa đúng |
| `403` khi User A vào bài B | Có thể đúng, cần B read B dương và fixture |
| `200` trang login thay vì JSON API | Không chứng minh API được reach |
| `200` Student A đọc bài B | Candidate BOLA cần xác minh owner/policy |
| `404` với object B không tồn tại | Test invalid, không chứng minh authz |

Không gọi cả loạt `403` là “quét an toàn” nếu tool chạy bằng session đã hết hạn.

## 11. API, SPA, GraphQL và tài nguyên bên thứ ba

### 11.1. SPA có thể gọi API không hiện trên Site map truyền thống

Một ứng dụng React/Vue/Angular có thể render trang tại `/app` nhưng tải dữ liệu qua XHR/fetch đến `/api`. Chỉ duyệt HTML links không đảm bảo đã tìm ra API operations. Trong lab được phép:

- Dùng Burp's browser đi qua hành trình test hợp lệ.
- Theo dõi HTTP history để lập danh mục API calls.
- Dùng OpenAPI hoặc tài liệu API được owner duyệt làm inventory.
- Kiểm method, request body, status, role và object state.
- Với bản Burp có crawl/audit, kiểm scanner thật sự phát hiện/exercise các operation bắt buộc.

**Đếm URL khác đếm operations:** một path `/api/submissions/{id}` có thể phục vụ GET, PATCH và DELETE, mỗi method có risk riêng.

### 11.2. GraphQL và hành động trong body

Ví dụ `POST /graphql` (chỉ là schema giả định):

```graphql
query ReadLesson($id: ID!) {
  lesson(id: $id) { id title }
}

mutation SendNotification($id: ID!) {
  sendNotification(lessonId: $id) { success }
}
```

Cả query và mutation có thể đi qua cùng **path**. Target scope URL không biết một body chứa mutation gửi thông báo. Nếu không có operation-level kiểm soát, **không active scan GraphQL endpoint đó**. Chọn API tests chạy query read-only đã được phê duyệt trên dữ liệu giả; giữ mutation ngoài scope thử tự động.

### 11.3. Redirect, absolute URLs và DNS aliases

Khi request tới staging trả redirect:

```http
HTTP/1.1 302 Found
Location: https://idp.example.test/authorize
```

Đừng tự thêm destination vào scope chỉ vì nó xuất hiện trong response. Cần kiểm:

1. Origin đích thuộc danh mục được phép không?
2. Có phải IdP, CDN, analytics hay cổng thanh toán?
3. Scanner/browser có tự follow redirect và phát requests không?
4. Network egress có chặn origin không được kiểm thử không?
5. Có nên dùng fake IdP/stub thay vì truy cập dịch vụ thật?

Một host `burp-lab.example.test` còn có thể có DNS CNAME hoặc IP chia sẻ với môi trường khác; vì vậy **chỉ so hostname không giải quyết toàn bộ network boundary**. Đối chiếu endpoint, port, routing và account/environment.

### 11.4. WebSocket và background requests

Burp có thể quan sát WebSocket messages tùy phiên bản/cấu hình. Với chat, điểm số live hoặc jobs bất đồng bộ, request có thể phát sinh từ trang hoặc session mà người kiểm thử không chủ động bấm gửi.

- Phân loại WebSocket endpoint riêng, không coi mọi message là read-only.
- Không fuzz event gây thông báo/chỉnh sửa dữ liệu trên hệ thống thật.
- Với async `202 Accepted`, cần xem **terminal state** và hậu điều kiện trong test riêng.
- Kiểm logs đã khử nhạy cảm; không dựa vào response 202 đơn lẻ để chứng minh an toàn.

### 11.5. Dữ liệu từ extension hoặc API importer

Nếu một extension/Burp function nhập danh sách endpoints, review **origin, methods và dữ liệu** trước khi replay/audit. Một OpenAPI spec có thể khai production `servers`; hãy đổi sang approved sandbox và vẫn kiểm effective target sau import. Không để nội dung do PR tự chỉnh sửa được quyết định scope quét hệ thống khác.

## 12. Quy trình thao tác an toàn trong Burp: từ Proxy tới Repeater

### 12.1. Quy trình có kiểm soát

Đối với một project Burp mới, thực hành theo thứ tự:

1. **Xác minh phạm vi được phép:** host, port, paths, methods, users, thời gian, mức tải.
2. **Tạo project/session riêng:** không dùng profile chứa cookie thật.
3. **Cấu hình Proxy** cho trình duyệt test và xác minh chứng chỉ chỉ trong lab phù hợp.
4. **Truy cập URL đọc dữ liệu giả** để thấy đúng host trong HTTP history.
5. **Thiết lập Target scope:** include đúng host và path, exclude tài nguyên nguy hiểm.
6. **Đọc lại scope editor:** xem có điều kiện broad domain, subdomain hoặc port nào phát sinh.
7. **Kiểm thử URL dương/âm:** ít nhất 24 mẫu ở phần 8 và các biến thể của ứng dụng thật.
8. **Cấu hình filter/intercept:** giảm nhiễu nhưng không tin nó là network restriction.
9. **Xác minh danh tính test:** `GET /api/me` trả đúng Student A.
10. **Chọn request đọc an toàn** và chỉ dùng Repeater sau khi rà host/method/cookie.
11. **Đọc response và ghi evidence:** status, body đã redacted, timing, route và role.
12. **Không tự chuyển sang Intruder/Scanner** nếu chưa có phê duyệt cho active testing.

Một ảnh chụp cấu hình trước khi scan hữu ích cho audit, nhưng vẫn cần **observed request log** chứng minh scanner không ra ngoài ranh giới và đã tới những API cần kiểm.

### 12.2. Ví dụ một request read-only

```http
GET /api/lessons/42 HTTP/1.1
Host: burp-lab.example.test
Accept: application/json
Cookie: session=<test-session-redacted>
```

Mục tiêu:

- Xác nhận request đến đúng origin staging.
- Không biến GET thành DELETE hoặc POST.
- Kiểm user identity trước và sau request nếu cần.
- Không lấy một response JSON để suy rằng mọi endpoint cùng path family đã được kiểm.

### 12.3. Đọc request ở Repeater mà không gửi

Nếu chưa có quyền gửi request tới một đường, **chỉ phân tích bản ghi redacted** trong tài liệu hoặc môi trường offline. Repeater cho phép chỉnh/sửa HTTP request nhưng khả năng đó không đồng nghĩa được phép Send. Đây là điểm quan trọng khi học phát hiện vấn đề nhưng scope chỉ cho phép quan sát/passive.

### 12.4. Quan sát response có tác động tiềm ẩn

Một GET không luôn an toàn. Ứng dụng lỗi có thể dùng GET `/api/notifications/trigger` để gửi email. Vì vậy authorization inventory cần dựa vào **ngữ nghĩa nghiệp vụ thực**, không chỉ định nghĩa chuẩn HTTP method. Nếu không chắc tác động, yêu cầu owner giải thích hoặc chạy trên sandbox với fake downstream services.

### 12.5. Chế độ nhấn mạnh trong lab

Giai đoạn đầu chỉ yêu cầu Proxy, History, Scope editor và request đọc an toàn. Không cần Active Scanner hay Intruder để học cách thiết lập scope. Khi có license phù hợp, có thể thêm bài về crawl/audit **sau khi** đạt checklist permission và network safety.

## 13. Phân biệt bộ lọc giao diện, scope và scan settings

### 13.1. Ba câu hỏi khác nhau

| Câu hỏi | Thành phần liên quan | Bằng chứng cần có |
| --- | --- | --- |
| URL có thuộc danh sách mục tiêu trong Burp không? | Target scope include/exclude | Scope editor, positive/negative tests |
| Một request có được hiển thị hoặc intercept không? | Proxy/History filters và intercept rules | UI setting, observed traffic |
| Một tool có gửi request kiểm thử tới URL/method đó không? | Crawl/audit/Repeater/Intruder config và operator | Effective job config, request logs/egress |

Nếu một route không xuất hiện trong History vì đang bật filter, không thể kết luận Burp không nhìn thấy hay không gửi request tới nó. Nếu route ngoài Target scope mà một người gửi request thủ công trong Repeater, cũng không thể cho rằng scope đã “chặn” request đó.

### 13.2. Scope của scanner có thể khác với scope hiển thị

Khi tạo **scan task** ở sản phẩm Burp có Scanner, thường có phần chọn target/URLs và các giới hạn khám phá/audit. Các option cụ thể thay đổi theo release. Trước khi khởi động:

- Kiểm scan target không phải toàn bộ site/host theo mặc định.
- Kiểm giới hạn crawl, audit, loại trừ và đăng nhập.
- Kiểm scanner có thể tạo thêm endpoint từ links, redirects, JavaScript, sitemap hoặc API descriptions không.
- Chọn user/session test đúng.
- Kiểm time/rate/concurrency settings và các scanner rules có side effects.
- Đặt network egress chỉ cho sandbox.

Không có thao tác nào đảm bảo tuyệt đối scanner không gọi route nguy hiểm nếu **server route semantics** khác những gì URL prefix thể hiện.

### 13.3. Đừng tin “passive” là toàn bộ workflow không gửi request

**Passive issue analysis** có thể đánh giá request/response đã có mà không tự phát sinh payload. Nhưng **thu thập traffic** bằng browser, crawl hoặc API importer vẫn có thể gửi request và kích hoạt nghiệp vụ. Cần phân biệt nguồn traffic:

```text
Browser / crawler / manual Repeater
    -> HTTP requests to staging
    -> Burp observes history
    -> Passive analysis on traffic

Optional active audit:
    -> Generates additional test requests
    -> Requires separate authorization and limits
```

Kết luận “chỉ passive scan” không làm hợp pháp việc crawler trước đó đã submit form gửi email.

### 13.4. Các trường hợp cần loại khỏi scanner nhưng giữ trong auth flow

| Route | Vì sao cần giữ quan sát | Vì sao tránh fuzz |
| --- | --- | --- |
| `/auth/login` | Đăng nhập test account | Khóa account, rate limiting |
| `/auth/callback` | SSO callback | Token/session corruption |
| `/auth/logout` | Xác minh logout khi test riêng | Hủy session, phá coverage |
| `/api/me` | Canary identity | Không cần active payload nhiều lần |
| `/api/exports/start` | Mô hình API workflow | Tạo job và dữ liệu nhạy cảm |

Tùy Burp version, có thể cấu hình **excluded items ở scan task** thay vì loại hoàn toàn khỏi Target scope để vẫn nhận diện auth flow. Nếu không thể tách hành vi theo tool, ưu tiên **không active scan route** và kiểm riêng bằng kịch bản có giới hạn.

## 14. DAST coverage: URL được ghi nhận khác với kiểm tra đã xác minh

### 14.1. Tách năm mức

| Mức coverage | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Declared** | Được định nghĩa trong danh mục cần kiểm | `GET /api/grades/{id}` của Student A |
| **In scope** | URL thuộc tập include và không bị exclude | `/api/grades/42` đúng host |
| **Discovered/observed** | Burp nhìn thấy URL/request | Có request trong History |
| **Reached with identity** | Server nhận request với phiên/role đúng | `/api/me` xác nhận Student A |
| **Asserted/verified** | Có kiểm tra policy, response và hậu điều kiện | A không xem bài B; B xem B được |

Một đường in scope chưa chắc được duyệt; một request trong History chưa chắc do đúng account tạo ra; một response 404 chưa chứng minh access control đúng nếu tài nguyên test không tồn tại.

### 14.2. Ma trận minh họa

| Operation | Role | In scope? | Reached? | Assertion | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| `GET /api/lessons` | Guest | Có | Có, 200 | Nội dung public đúng | Đã kiểm trong scope |
| `GET /api/me` | Student A | Có | Có, 200 | Identity A | Auth control đạt |
| `GET /api/grades/42` | Student A | Có | Không, 302 login | Chưa test | **INCONCLUSIVE** |
| `GET /api/submissions/101` | Student A | Có | Có | A sở hữu 101 | Positive control |
| `GET /api/submissions/102` | Student A | Có | Có | 102 thuộc B; A phải deny | Negative control |
| `POST /api/notifications/send` | Student A | Excluded | Không | Không chạy | Exclusion theo phê duyệt |
| `DELETE /api/submissions/101` | Student A | Path in scope | Không được test | Separate policy | Operation-level exclusion |

Bảng chỉ là **mô hình đánh giá**, không phải kết quả scan đã chạy. Cần dữ liệu thật của phiên test mới được điền `Reached` và `Verified`.

### 14.3. Định lượng có mẫu số

Giả sử owner xác định 20 scenarios bắt buộc trong scope. Trong lượt quét:

```text
Required scenarios:       20
URL/method discovered:    18
Reached with valid auth:  14
Verified assertions:      11

Discovery coverage = 18/20 = 90%
Reachable coverage = 14/20 = 70%
Verified coverage  = 11/20 = 55%
```

Đây là **số giả định**, không phải benchmark Burp. Không đổi mẫu số thành 11 để báo “100% test pass” khi còn 9 scenarios bắt buộc chưa verified. Nếu một route được phê duyệt **N/A**, phải lưu lý do/applicability và cập nhật denominator theo chính sách, không chỉ loại vì khó kiểm.

### 14.4. Ngưỡng rủi ro cao phải là hard requirement

Ví dụ policy yêu cầu **mọi kịch bản cross-tenant/owner access mức cao** phải verified. Nếu cả 19/20 scenarios bình thường đạt nhưng case “Student A đọc điểm B” chưa có fixture, gate **INCONCLUSIVE** dù tỷ lệ tổng là 95%. Nếu case được test và xác nhận rò rỉ dữ liệu, gate là **FAIL**.

Không ép route bị loại khỏi active audit thành “an toàn” chỉ vì nó không có findings. Có thể dùng SAST review, integration tests hoặc targeted API tests được phê duyệt để tạo evidence thay thế.

### 14.5. Ghi rõ tác động của exclusions

Một hồ sơ coverage nên cho biết:

- URLs/operations được khai báo theo policy.
- Những URLs thuộc Burp Target scope.
- Các URLs bị exclude và lý do.
- Những operations đã được crawler/replay/audit thực sự.
- User/role/tenant/fixture mà request dùng.
- Assertion và postcondition đã được xác minh.
- Những phần chưa kiểm (missing), lỗi tool (error) và không áp dụng (N/A) riêng biệt.

Đây là cách phân biệt **giảm bề mặt quét vì an toàn** với **bỏ sót kiểm thử bảo mật**.

## 15. Thiết kế cổng chất lượng sau khi định nghĩa scope

### 15.1. Ba kết luận: PASS, FAIL, INCONCLUSIVE

Khi dùng kết quả Burp/DAST trong CI/CD, cần phân biệt **tình trạng chạy công cụ** với **kết luận bảo mật**:

| Kết luận | Điều kiện minh họa | Hành động |
| --- | --- | --- |
| **PASS trong scope** | Các controls bắt buộc đủ evidence; scan/test đúng origin, role, build; không còn blocker đã xác minh | Có thể tiếp tục các bước approval khác |
| **FAIL** | Bằng chứng xác nhận một vi phạm chặn theo policy, ví dụ Student A đọc được điểm B | Chặn release; sửa và retest |
| **INCONCLUSIVE** | Auth hỏng, chỉ thấy login; scanner timeout; thiếu route/role; report sai version hoặc scope | Chặn chờ bằng chứng, không gọi lỗ hổng đã xác nhận |

Một sản phẩm có thể dùng nhãn khác hoặc thang severity riêng, nhưng nguyên tắc là **không đồng nhất “chưa phát hiện” với “đã kiểm đầy đủ”**.

### 15.2. Những tình huống dễ đánh giá sai

| Quan sát | Kết luận phù hợp | Không nên làm |
| --- | --- | --- |
| Burp Proxy ghi request tới `/api/me` đúng user A | Có identity evidence | Tuyên bố toàn bộ authz PASS |
| History filter chỉ hiển thị in-scope | Chỉ là view | Coi ngoài scope không được gửi |
| Auto crawl chỉ tìm thấy `/app` | API coverage chưa biết | Tuyên bố API không có vấn đề |
| Scanner chạy trên wrong host/port | Scope mismatch | Dùng report cho release |
| Scanner hoàn tất, trả không có High | Chỉ là scanner output | Bỏ qua coverage/triage |
| BOLA đã được API test xác nhận | Confirmed blocker nếu vượt threshold | Hạ mức vì Burp không có alert tương ứng |
| Path payment bị exclude có phê duyệt | Excluded from this scan | Ghi payment đã qua kiểm |
| Rule “dangerous extension” không có evidence | Coverage/provenance gap | Coi extension là trusted tool |

### 15.3. Khi có blocker cùng lúc với scanner lỗi

Giả sử API test xác nhận Student A đọc được tài nguyên B. Đồng thời Burp Scanner task bị timeout trước khi kiểm hết các routes. Gate nên trả **FAIL + coverage gap**:

- **FAIL:** BOLA đã có bằng chứng độc lập xác minh.
- **Gap:** DAST automated coverage chưa đầy đủ.

Không dùng lỗi công cụ để xóa confirmed finding, cũng không gọi timeout là “một lỗ hổng mới”. Sau khi sửa BOLA vẫn cần hoàn thiện scan hoặc evidence thay thế theo policy.

### 15.4. Một finding scanner chưa chắc là blocker

Burp có thể sinh issue candidate như:

- Header bảo mật thiếu.
- Error response chứa thông tin kỹ thuật.
- Input được phản chiếu.
- Cookie attributes chưa đúng.
- Response cache chứa nội dung nhạy cảm.
- Dấu hiệu injection hoặc access control.

Severity/confidence do scanner gắn là **tín hiệu triage**, không phải phán quyết cuối. Xem bối cảnh reverse proxy, route, dữ liệu, runtime, source/sink và owner. Với trường hợp không rõ, phân loại **suspected/needs review**, không tự kết luận confirmed vulnerability hay false positive.

## 16. Burp trong CI/CD: kiểm soát phiên bản, quyền và bằng chứng

### 16.1. Không coi Burp Desktop là lệnh CLI giống mọi DAST tool

Burp Suite Desktop có workflow Proxy/Repeater/Scanner riêng tùy edition. **Burp Suite DAST** có các khả năng lập lịch, quản lý scans và tích hợp được cung cấp theo sản phẩm/giấy phép. Không viết một lệnh `burp scan --all` tưởng tượng rồi khẳng định chạy được trong pipeline.

Trong hệ thống thật, chọn:

- API/CI integration **được tài liệu và phiên bản của Burp Suite DAST hỗ trợ**; hoặc
- Quy trình kiểm thử manual Burp có ticket, bằng chứng và approval; hoặc
- DAST tự động bằng **OWASP ZAP** với Automation Framework đã review; Burp dùng để điều tra/tái hiện có kiểm soát.

Mục tiêu của bài là thiết lập **scope và exclusion**, không yêu cầu mua một edition cụ thể hay giả lập automated scanner không tồn tại.

### 16.2. Pipeline theo vùng tin cậy

```mermaid
flowchart TD
    A["PR / nguồn chưa duyệt"] --> B["Build preview cô lập<br/>không production secrets"]
    C["Approved scope policy<br/>origin, paths, methods, exclusions"] --> D["Controlled DAST job / manual review"]
    B --> D
    D --> E["Traffic log redacted<br/>scan results + route matrix"]
    E --> F["Validate build, auth, provenance, coverage"]
    F --> G{"Confirmed blocker?"}
    G -->|"Có"| H["FAIL + gaps nếu có"]
    G -->|"Không"| I{"Required evidence đủ?"}
    I -->|"Không"| J["INCONCLUSIVE"]
    I -->|"Có"| K["PASS trong phạm vi"]
    K --> L["Protected release approval<br/>artifact digest & rollout"]
```

Preview có thể chạy code từ PR chưa được phê duyệt nên không được cấp secrets, OIDC deploy roles hoặc truy cập DB production. DAST job cũng không được có egress tới các origin ngoài phê duyệt.

### 16.3. Không để PR tự nới phạm vi

Nếu scope policy và scan config nằm cùng PR được kiểm:

- PR có thể tự thêm `prod.example.test` vào include.
- Xóa exclusion cho `/api/payments`.
- Đổi scan target sang trang public chỉ chứa một endpoint.
- Loại hết các test authz khó đạt.
- Giảm thời gian scan để report 0 findings.

Khi kết quả được dùng làm **required security gate**, policy phải đến từ nguồn trusted/protected và thay đổi cần approval. Kết hợp **network egress allowlist** để giảm rủi ro ngay cả khi YAML/UI bị chỉnh sai.

### 16.4. Mẫu metadata của một lần scan

```yaml
assessment:
  id: "BURP-SCOPE-LAB-003"
  tool: "Burp Suite"
  edition: "record-actual-edition"
  version: "record-actual-version"
  mode: "manual-proxy-and-repeater"
source:
  repository: "learning-platform-example"
  commit_sha: "record-actual-commit"
deployment:
  environment: "isolated-staging"
  origin: "https://burp-lab.example.test"
  artifact_digest: "record-actual-image-digest"
scope:
  policy_revision: "reviewed-scope-revision"
  include_hosts:
    - "burp-lab.example.test"
  allowed_scheme: "https"
  allowed_port: 443
  includes: ["/app", "/api", "/auth"]
  excluded_routes:
    - "/api/admin"
    - "/api/payments"
    - "/api/notifications/send"
    - "/api/submissions/bulk-delete"
    - "/api/exports/start"
  prohibited_operations:
    - "DELETE /api/submissions/{id}"
    - "POST /api/notifications/send"
authentication:
  expected_user: "studentA-test"
  identity_verified: false
coverage:
  required_scenarios: 20
  verified_scenarios: "record-after-test"
findings:
  confirmed_blockers: "record-after-triage"
gate:
  result: "INCONCLUSIVE"
  reason: "Example only; runtime evidence not collected"
```

Đây là **schema minh họa do nhóm tự quản lý**, không phải output native của Burp. Mọi trường `record-actual` phải được điền từ phiên kiểm thử có phép thực tế trước khi dùng để quyết định phát hành.

### 16.5. Lưu trữ Burp project và report

Một Burp project có thể giữ **HTTP history, session cookies, API tokens, response data và request bodies**. Do đó:

1. Không commit project file chứa traffic vào Git public.
2. Hạn chế người truy cập, mã hóa lưu trữ và đặt retention.
3. Redact Cookie/Authorization, PII và credential trước khi tạo ticket.
4. Gắn evidence với build digest, target origin, rule/test ID và timestamp.
5. Không upload raw request/response đến dịch vụ bên ngoài nếu chính sách dữ liệu không cho phép.
6. Khi chia sẻ scan evidence, dùng đoạn trích tối thiểu đủ tái hiện trong sandbox.

Đây là yêu cầu bảo mật ngay trong quá trình **kiểm thử bảo mật**, không chỉ lúc xử lý dữ liệu sản phẩm.

### 16.6. Nếu thiếu automated Burp Scanner

Không nên gắn “DAST completed” cho một pipeline chỉ chạy code review. Có thể:

- Chạy **Semgrep/CodeQL** trên mã nguồn theo policy.
- Chạy **OWASP ZAP** trong staging cô lập cho tập dynamic checks được cho phép.
- Thực hiện **Burp manual session** cho triage/verification có ticket và bằng chứng.
- Ghi `DAST automated coverage` và `manual verification` riêng.

Một quy trình nhiều công cụ có giá trị khi các nguồn evidence **bổ trợ**; không được tự điền kết quả của Burp Scanner nếu công cụ không được chạy.

## 17. Ma trận kiểm thử vận hành scope, exclusion và auth

### 17.1. Mỗi phép thử phải có kỳ vọng quan sát được

| ID | Thiết lập/thao tác trong sandbox | Kỳ vọng |
| --- | --- | --- |
| SCOPE-01 | Thêm đúng host/path allowlist | URL dương thuộc Target scope |
| SCOPE-02 | Host `prod.example.test` | Ngoài Target scope |
| SCOPE-03 | Host suffix `burp-lab.example.test.evil.invalid` | Ngoài Target scope |
| SCOPE-04 | HTTP thay HTTPS | Ngoài Target scope |
| SCOPE-05 | Port `8443` | Ngoài Target scope |
| SCOPE-06 | Path `/api2` | Ngoài Target scope |
| SCOPE-07 | Path `/api/admin/users` | Excluded |
| SCOPE-08 | Path `/api/payments/charge` | Excluded |
| SCOPE-09 | `/api/notifications/send` | Excluded hoặc không tự audit |
| SCOPE-10 | `/api/exports/start` | Excluded hoặc kiểm separate |
| SCOPE-11 | `/api/grades/42?format=json` | In scope nếu route được phép |
| SCOPE-12 | HTTP history chỉ hiển thị in-scope | Không kết luận request ngoài scope không tồn tại |
| SCOPE-13 | Proxy intercept only in-scope | Không coi là network ACL |
| SCOPE-14 | Người dùng đưa request ngoài scope vào Repeater | Operator phải chặn bằng policy, không tin Target scope tự chặn |
| SCOPE-15 | API GET/DELETE trên một path | Không tự active audit nếu DELETE ngoài phép |
| SCOPE-16 | Trang redirect sang IdP | Không tự crawl/audit IdP |
| SCOPE-17 | OpenAPI import có production server | Không gửi requests production |
| SCOPE-18 | Student A `/api/me` | Phản hồi đúng identity A |
| SCOPE-19 | Session A hết hạn, API trả 302 login | Auth coverage incomplete |
| SCOPE-20 | B có bài B, A hỏi bài B | Negative authz test có precondition |
| SCOPE-21 | Burp Scanner task timeout | INCONCLUSIVE nếu không có blocker khác |
| SCOPE-22 | Extension gửi request ngoài scope | Dừng/điều tra, kiểm network boundary |
| SCOPE-23 | Scope excludes bị PR thay đổi | Không dùng làm trusted security gate |
| SCOPE-24 | All mandatory routes/roles verified, no blocker | Có thể PASS trong scope |

### 17.2. Negative test không được “thành công” vì không gửi request

Ví dụ SCOPE-07 yêu cầu `/api/admin/users` không bị audit. Có hai tầng:

- **Logic:** URL không nằm trong Target scope theo policy.
- **Runtime:** Scanner/extension/runner không gửi request chủ động đến route cấm trong sandbox, xác minh bằng server canary/log đã redacted.

Nếu chỉ ẩn một request trong UI, tầng runtime chưa được kiểm. Tương tự, nếu mọi URL bị loại trừ, bảng có thể xanh toàn bộ negative tests nhưng không có positive coverage; không đủ cho kết luận DAST PASS.

### 17.3. Test ưu tiên ranh giới high-risk

Tập bắt buộc nên chứa tối thiểu:

- Host production giả và host suffix giả.
- Wrong scheme và wrong port.
- Path prefix gây match nhầm.
- Login/logout và identity controls.
- Routes payment/admin/notification/delete.
- Method restriction GET vs DELETE/POST.
- User A/B, role, ownership.
- Redirect ra ngoài scope.
- Crawler/Scanner/extension có thể thêm requests.
- Partial execution/timeout/authentication failure.

Người học có thể thêm nhiều cases theo risk, nhưng không cần chạy bất kỳ request nào tới host thật để kiểm phần regex/logic.

## 18. Khắc phục lỗi cấu hình scope thường gặp

### 18.1. Burp chỉ thấy trang chủ, không thấy API

**Triệu chứng:** HTTP history có `/app`, Scanner/Proxy không có request tới `/api/submissions` dù app dùng API.

Nguyên nhân có thể:

- Chỉ duyệt trang tĩnh chưa đăng nhập.
- Single-page app tải dữ liệu sau một thao tác khác.
- Include path chỉ bao `/app`.
- Browser đang nói chuyện trực tiếp với API vì proxy chưa cấu hình/không chặn được traffic.
- API nằm ở subdomain staging khác chưa được cấp phép.
- API chỉ biết qua OpenAPI hoặc request JavaScript, không có HTML links.

**Cách xử lý:** đối chiếu API inventory của owner, kiểm browser's network/proxy trong sandbox, thêm **chỉ** approved origins/paths, dùng test account và hành trình được duyệt. Không mở rộng tới `*.example.test` để hy vọng tự tìm API.

### 18.2. Target scope đúng nhưng History vẫn có outside hosts

Đây không nhất thiết là bug. Burp Proxy quan sát browser traffic, còn Target scope/filter là cơ chế riêng. Nếu request ngoài scope xuất hiện:

1. Đừng gửi request đó qua Repeater/Intruder.
2. Kiểm có phải CDN/IdP/analytics/redirect từ trang không.
3. Xác minh scan task không chọn outside host.
4. Nếu **network boundary cấm mọi kết nối**, thiết lập egress restriction hoặc dùng browser fixture không tải remote assets.
5. Nếu request trái phép đã chạm hệ thống thật, báo owner và xử lý theo incident/runbook.

Ẩn request bằng filter **không sửa được** vấn đề nếu thực sự có unauthorized connection.

### 18.3. URL được phép bị exclude nhầm

Giả sử exclude regex `/api/admin.*` đã chặn cả `/api/admin-help` là trang hướng dẫn public. Hậu quả:

- Coverage giảm.
- Người kiểm thử có thể báo sai rằng trang đã được đánh giá.
- Một nhóm tính năng có thể bị bỏ qua trong lần release sau.

Sửa bằng path segment boundary chính xác, test URL dương/âm, rồi review effective scope trên Burp. Không tắt toàn bộ exclusions để sửa một trường hợp match nhầm.

### 18.4. URL cấm lại lọt vào scope

Nếu `/api/admin/users` bị nhận là in scope:

- Kiểm exclude có đúng protocol, host, port/path và vị trí đặt hay không.
- Kiểm path encoding, trailing slash, query và case sensitivity.
- Kiểm có scope entry khác rộng hơn dự kiến.
- Kiểm scanner task có target/custom config khác.
- Xem extensions hoặc thao tác manual có gửi request không.
- Chặn bằng network policy khi origin cấm có thể phân biệt được.

Trên môi trường giả có canary route, dùng log để xác minh **không gửi active request**. Nếu không có khả năng kiểm canary, report là **chưa xác nhận hiệu lực runtime**.

### 18.5. Login thất bại nhưng scanner báo không có findings

Kiểm `/api/me` hoặc endpoint identity tương đương. Nếu request API chuyển về login, session đã hết hạn hoặc auth config sai. Không tự gán `PASS` cho tính năng private. Cần sửa authentication/session workflow, dùng user test và retest. Không fuzz login bằng Intruder chỉ để kéo dài session.

### 18.6. Scanner chạy quá nhiều requests

Dấu hiệu có thể là tăng latency/5xx, queue lag, database growth, quá nhiều emails trong fake sink hoặc test account lockout. Để xử lý:

1. Dừng các jobs gây tác động.
2. Kiểm scope, loại scan, speed/concurrency và extension.
3. Đối chiếu route side effects với inventory.
4. Cleanup fixtures trong sandbox theo phê duyệt.
5. Giảm load hoặc thay bằng targeted API tests.
6. Ghi trạng thái scan incomplete, không “cho PASS vì đã có report”.

### 18.7. Cùng URL nhưng đường đi thật đã đổi

Sau deployment, gateway có thể rewrite `/api/v1/submissions` thành `/api/submissions`. Proxy thấy một URL, backend logs thấy một đường khác. Scope cần xem **URL mà công cụ thực sự gửi**, còn test policy cần hiểu routing/handler thực tế. Nếu gateway chuyển request tới production upstream dù hostname ngoài có nhãn staging, phải xử lý cấu hình môi trường, không chỉ sửa Burp scope.

### 18.8. Kết quả đổi giữa hai phiên Burp

Trước khi kết luận Burp phát hiện không ổn định, so:

- Burp edition/version và extensions.
- Project scope include/exclude.
- Scan configuration, target URLs và crawler settings.
- Browser/client behavior, cookies và authentication.
- Build digest/deployment, CDN/gateway config.
- Input fixtures và thời điểm test.
- Proxy listener/TLS, redirect handling.
- Output filters và triage/suppression settings.

Hai lần quét không cùng đầu vào không thể so số lượng findings như một regression test đáng tin.

## 19. Đọc và phân loại cảnh báo từ Burp

### 19.1. Một issue không tự chứng minh lỗ hổng

Burp Scanner (nếu edition có) có thể cung cấp title, severity, confidence, issue detail, affected URL, request/response và remediation guidance. Những thông tin này cần được đối chiếu:

| Trường | Câu hỏi |
| --- | --- |
| Issue name/type | Đây là pattern hay hành vi đã được chứng minh? |
| URL/path | Có thuộc environment/build và scope được phép không? |
| Method/body | Có thực sự chạy trong kịch bản được cấp phép không? |
| Severity/confidence | Tool đánh giá thế nào; business impact thực tế là gì? |
| Request/response | Có bị redirect, auth expired hoặc proxy trả error không? |
| Source/sink | Có liên hệ với code path và kiểm soát nào? |
| Ownership | Dữ liệu/cookie/tenant thuộc ai? |
| Reproducibility | Có thể tái hiện trong sandbox với fixture không? |
| Root cause | Lỗi nằm ở app, ingress, CDN hay test setup? |
| Fix verification | Test nào chứng minh đã khắc phục? |

### 19.2. True positive, false positive và coverage gap

| Tình huống | Phân loại phù hợp |
| --- | --- |
| Burp báo thiếu header, response cuối qua ingress đúng policy thật sự thiếu | Candidate confirmed config issue sau triage |
| Burp báo header thiếu trong local dev nhưng production gateway thêm header | Có thể không áp dụng hoặc FP theo scope, cần xác minh |
| Burp không báo BOLA nhưng chỉ thấy login page | Auth coverage gap, **không phải FN của rule** |
| Burp báo reflected input nhưng output được encode theo context an toàn | Có thể FP/safe reflection sau review |
| Semgrep và CodeQL cùng phát hiện SQL concatenation, DAST chưa auth | Không dùng DAST trống để phủ định SAST |
| Route bị exclude nên không có alert | Exclusion/coverage gap theo policy |
| API test xác minh Student A đọc điểm B | Confirmed BOLA nếu policy cấm |

**False positive** cần được chứng minh trên một finding cụ thể. Một công cụ không quét route hoặc role nào đó là **coverage failure**, không phải scanner “đã bỏ sót trong scope được chạy đầy đủ”.

### 19.3. Evidence an toàn để giao developer

Một report triage có thể giữ:

```yaml
finding_id: "BURP-LAB-003"
title: "Potential disclosure in error response"
environment: "isolated-staging"
source_commit: "record-actual-sha"
artifact_digest: "record-actual-digest"
scope_policy: "approved-revision"
request:
  method: "GET"
  path: "/api/lessons/42"
  test_identity: "studentA-test"
response:
  status: 500
  evidence_redacted: true
triage:
  state: "needs_review"
  owner: "backend-team"
  required_followup:
    - "Check exception handler and upstream proxy"
    - "Retest expected error contract on a fixed build"
```

Đây là **mẫu nội bộ minh họa**, không phải kết quả scan thật. Không dán raw Cookie/Authorization, token từ Burp project, session replay hoặc dữ liệu học viên thực vào ticket.

### 19.4. Khi sửa issue

1. Xác minh finding trên đúng source revision/deployment.
2. Tìm nguyên nhân gốc và trách nhiệm của app/gateway.
3. Viết regression test phù hợp (unit/integration/API/browser).
4. Sửa code/config.
5. Retest trên build/ingress phù hợp.
6. Đối chiếu result và conditions đã kiểm, không chỉ xem issue biến mất.
7. Đóng finding khi có bằng chứng đúng policy; giữ lịch sử triage.

Nếu một issue biến mất chỉ vì bị loại khỏi Target scope sau khi sửa, đó **không phải** bằng chứng remediation.

## 20. Case study: cấu hình scope sai tạo kết quả DAST xanh giả

### 20.1. Bối cảnh và yêu cầu

Một nhóm xây hệ thống xem bài nộp cho học viên. Môi trường staging có:

- Frontend `/app/dashboard`.
- API `GET /api/submissions/{id}` trả bản ghi theo chủ thể.
- API `GET /api/grades/{id}` chứa dữ liệu nhạy cảm.
- Chức năng admin, email, bulk delete, export không được phép tự động kiểm thử.
- Tài khoản test Student A, Student B và Teacher.

Mục tiêu kiểm tra là **phân quyền theo object** và một số response headers, không phải fuzz mọi endpoint. Chủ hệ thống chấp thuận kiểm thử đọc dữ liệu giả, không chấp thuận gửi email, giao dịch hoặc xóa dữ liệu.

### 20.2. Lượt 1: scope quá hẹp, scanner gần như không có bằng chứng

Người kiểm thử include:

```text
https://burp-lab.example.test/app/**
```

Đây là **ký hiệu policy mô tả**, không phải regex Burp paste trực tiếp.

Burp Proxy thấy dashboard, ảnh và một vài scripts. Người dùng chỉ hiển thị items in scope trong History nên không nhận ra có request API ngoài bộ lọc. Kết quả review có vài header observations nhưng **không có alert về BOLA**.

Họ kết luận “DAST PASS vì không có High findings”.

**Tại sao sai?**

1. Target scope chưa include `/api` là nội dung bắt buộc.
2. UI filter che mất bằng chứng về requests ngoài scope.
3. Chưa xác minh session/identity Student A.
4. Chưa có Student B và object B thực sự tồn tại.
5. Chưa chạy kiểm thử cross-owner authorization.
6. Không có coverage matrix, chỉ có số lượng alerts.

Kết luận đúng của lượt 1: **INCONCLUSIVE**, vì chưa có bằng chứng về controls bắt buộc. Không được gọi “no vulnerabilities found” là kiểm tra hoàn tất.

### 20.3. Lượt 2: sửa scope và có đủ tiền điều kiện

Nhóm thực hiện:

1. Chốt đúng hostname, HTTPS và default port của staging.
2. Include `/app`, `/api`, `/auth` bằng rules đã kiểm.
3. Exclude admin, payment, notification send, bulk delete và export theo policy.
4. Bảo vệ login/logout khỏi crawl/audit tự động.
5. Kiểm scope bằng tập URL-01 đến URL-24.
6. Cấu hình browser test dùng Student A và kiểm `/api/me`.
7. Seed bài A=101 thuộc A; B=102 thuộc B.
8. Dùng Repeater/API test chỉ với GET được phép.
9. Kiểm HTTP history không có active requests tới route bị cấm.

API test A GET B trả response:

```http
GET /api/submissions/102 HTTP/1.1
Host: burp-lab.example.test
Cookie: session=<student-A-test-token-redacted>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":102,"owner":"studentB","title":"Synthetic test fixture"}
```

Với điều kiện fixture B đã có thật, session đúng là A và policy không cho phép A xem bài B, đây là **vi phạm authorization đã được xác minh**. Burp/Repeater cung cấp request–response evidence; quá trình xác minh cần kết hợp ownership và identity controls, không phụ thuộc việc Scanner có phát alert tự động hay không.

Kết luận lượt 2: **FAIL** vì blocker được xác nhận. Scope đầy đủ hơn đã bộc lộ lỗi vốn tồn tại trước đó.

### 20.4. Lượt 3: sửa root cause và retest

Backend sửa Service/Repository:

- Không lấy owner/tenant từ query parameter do client tùy ý nhập.
- Ràng buộc object theo principal hoặc policy service đáng tin.
- Teacher chỉ truy cập resource thuộc lớp được phân quyền.
- Kiểm các endpoint list/export/bulk có dùng cùng data source.
- Không lộ metadata B khi trả deny.

Nhóm tạo các tests:

| Test | Expected |
| --- | --- |
| Student A đọc A | 200, đúng dữ liệu A |
| Student B đọc B | 200, đúng dữ liệu B |
| Student A đọc B | Deny theo contract |
| Student B đọc A | Deny theo contract |
| Guest đọc private object | Deny |
| Teacher đúng lớp đọc | Allow đúng policy |
| Teacher khác lớp đọc | Deny |
| Request bị deny không tạo side effect | Database/audit state nhất quán |

Sau đó chạy lại trên đúng **staging artifact digest** được build từ commit đã sửa. Scope, identities và fixtures phải tương đương lượt 2; nếu thay tool/config thì ghi rõ thay đổi.

Khi tất cả required controls và coverage đạt, không còn confirmed blocker, kết luận có thể là **PASS trong scope**. Không suy rằng production đã fix nếu rollout chưa dùng artifact đó.

### 20.5. Lượt 1–3 khác nhau ở điều gì?

| Lượt | Scope/coverage | Bằng chứng | Gate hợp lý |
| --- | --- | --- | --- |
| 1 | Chỉ frontend | Thiếu authz API cases | **INCONCLUSIVE** |
| 2 | API + Student A/B | Confirmed BOLA | **FAIL** |
| 3 | API + Student A/B trên build đã sửa | Regression pass và đủ controls | **PASS trong scope** |

**Bài học:** Một scan nhiều URL không mặc nhiên an toàn hơn, nhưng **một scan không bao phủ risk quan trọng chắc chắn không đủ bằng chứng**. Scope đúng, exclusion an toàn, danh tính hợp lệ và assertions có thể kiểm chứng mới cho phép kết luận có trách nhiệm.

### 20.6. Handoff giữa Burp, Semgrep, CodeQL và ZAP

Trong case study:

- **Burp**: quan sát request/response, dùng Repeater tái hiện dưới account test và xác nhận scope.
- **Semgrep**: đánh dấu code patterns đáng review, ví dụ truy cập repository không dùng scope rõ ràng; không tự kết luận mọi `findById` là BOLA.
- **CodeQL**: phân tích mã/query/data flow theo model phù hợp, nhất là các đường input–sink phức tạp.
- **OWASP ZAP**: thực hiện kiểm thử động tự động được phê duyệt bằng Context/Scope/Automation Framework; không coi ZAP context là bản sao của Burp Target scope.
- **Integration/API tests**: kiểm business authorization A/B, owner và hậu điều kiện; là phần cốt lõi xác minh BOLA.

Các công cụ tạo ra **loại evidence khác nhau**. Một finding được nhiều công cụ chỉ ra có thể dùng chung canonical root cause/ticket nếu thực sự cùng lỗi; đừng tạo dữ liệu scan giả để lấp khoảng trống của công cụ không chạy.

## 21. Bài tập tự đánh giá và đáp án định hướng

Tất cả tình huống dưới đây đều là giả định trong một sandbox được cấp phép. Hãy xác định **thuộc scope hay không, có được gửi request không và bằng chứng đã đủ chưa**.

### Bài 1 – Host wildcard quá rộng

Người kiểm thử thêm toàn bộ `*.example.test` vào Target scope để “Burp không bỏ sót API”.

**Đáp án:** Không phù hợp nếu chỉ có `burp-lab.example.test` được cấp phép. Wildcard có thể bao gồm billing, prod hoặc IdP. Dùng exact hostname/port/path, test negative origins và giới hạn egress.

### Bài 2 – Chỉ bật bộ lọc History

Burp chỉ hiển thị in-scope items trong HTTP history. Người dùng nói Burp đã chặn mọi request ngoài scope.

**Đáp án:** Sai. Bộ lọc hiển thị không chứng minh chặn traffic. Cần xem request behavior và network controls; không dùng view filter làm audit record duy nhất.

### Bài 3 – Một URL có cả GET và DELETE

`/api/submissions/42` hỗ trợ GET và DELETE. Quyền thử chỉ cho GET.

**Đáp án:** Target scope chỉ theo URL không kiểm hết method. Không active audit tự động path này khi không thể kiểm soát DELETE; dùng API test GET allowlisted có fixture, hoặc sandbox riêng đã duyệt.

### Bài 4 – Burp Scanner không có trong edition

Nhóm dùng Community Edition chỉ thấy HTTP history và một số manual requests, sau đó ghi “Automated Burp security scan completed”.

**Đáp án:** Sai. Phải báo đúng hoạt động đã thực hiện; nếu policy yêu cầu automated DAST, dùng edition/sản phẩm có tính năng phù hợp hoặc ZAP đã phê duyệt. Không giả lập kết quả scanner.

### Bài 5 – Repeater nhận request ngoài scope

Bạn gửi một request tới `prod.example.test` từ HTTP history vào Repeater, dù đã exclude production trong Target scope.

**Đáp án:** Không được Send. Target scope không phải network ACL; việc chuyển request thủ công không cho phép gửi tới origin ngoài quyền. Kiểm destination trước mỗi thao tác.

### Bài 6 – Cài extension từ nguồn lạ

Một extension quảng cáo “auto-discover all subdomains” và đòi gửi requests ra mạng.

**Đáp án:** Không bật mặc định. Xác minh nguồn, hành vi, quyền dữ liệu và network egress; chỉ dùng trong scope được owner phê duyệt.

### Bài 7 – Query string làm regex lệch

Include URL cho `/api/grades/42` nhưng `/api/grades/42?view=compact` không còn match vì rule sai.

**Đáp án:** Kiểm field/regex semantics và query handling trong Burp. Cập nhật rule theo đúng path/query hợp lệ, giữ host/method bounds; chạy lại test dương/âm.

### Bài 8 – Login page trả 200

Burp thấy response `200 OK` trên `/api/grades/42` nhưng body là trang đăng nhập.

**Đáp án:** Chưa exercise API đã xác thực; báo auth coverage gap. Kiểm `/api/me` với user test và retest, không ghi PASS.

### Bài 9 – Student A không xem được B

A GET B trả 404 nhưng B GET B cũng trả 404 vì object B không tồn tại.

**Đáp án:** Kết quả chưa có precondition. Seed object B, assert B đọc B được và A đang logged in, rồi kiểm negative A GET B.

### Bài 10 – 0 alerts nhưng chỉ scan frontend

Burp report 0 High issues cho `/app/dashboard`; chính sách yêu cầu kiểm authorization trên `/api/submissions`.

**Đáp án:** **INCONCLUSIVE**. Scanner chưa đáp ứng required API coverage.

### Bài 11 – Exclude toàn API

Một người exclude `/api` để tránh `/api/payments` rồi công bố DAST không còn lỗ hổng.

**Đáp án:** Exclude quá rộng gây thiếu coverage. Chỉnh đúng route payment, review operations và tạo alternate tests cho những route không thể active scan.

### Bài 12 – Redirect đến IdP ngoài scope

Frontend staging redirect browser sang `idp.example.test` để đăng nhập.

**Đáp án:** Quan sát luồng không tự cấp quyền audit IdP. Dùng IdP sandbox/stub hoặc xin phép riêng; không thêm origin chỉ vì có redirect.

### Bài 13 – GraphQL dùng chung URL

`POST /graphql` có cả query đọc và mutation xóa dữ liệu.

**Đáp án:** URL scope không phân biệt body. Không active audit endpoint nếu chưa kiểm operation-level; dùng query/read-only tests trên schema fixture có kiểm soát.

### Bài 14 – Cookie từ production

Một developer đề nghị nhập cookie thật từ browser cá nhân vào Burp để đăng nhập staging nhanh.

**Đáp án:** Không. Dùng account/token test được cấp phép; bảo vệ secret và không trộn credentials giữa environment. Burp project/report có thể lưu token.

### Bài 15 – PR thay scope để thêm production

Một PR sửa file scan policy, thêm production host, xóa exclusions và trigger scan CI.

**Đáp án:** Required scan policy phải từ nguồn protected, có approval; runner phải bị giới hạn egress. Job PR không được có cloud/deploy secrets hoặc quyền quét ngoài sandbox.

### Bài 16 – BOLA xác minh dù Scanner không báo

Burp Repeater/API integration xác nhận A đọc được bản ghi B. Burp Scanner không có issue type BOLA.

**Đáp án:** Finding vẫn là **FAIL** nếu policy chặn BOLA confirmed. Chứng cứ từ behavior quan trọng hơn việc một rule tự động có báo hay không.

### Bài 17 – Scanner bị timeout

Không có confirmed blocker nhưng audit job bị cancel sau 10% route; dashboard còn file report một phần.

**Đáp án:** **INCONCLUSIVE**, không PASS. Kiểm runner/timeout, giữ evidence phần đã chạy và hoàn thiện phần bắt buộc.

### Bài 18 – Scope đã sửa nhưng finding biến mất

Sau khi thêm `/api/grades` vào exclusions, một issue trước đó biến mất khỏi dashboard.

**Đáp án:** Không có bằng chứng remediation. Phải sửa nguyên nhân, giữ finding record và retest trên đúng build. Việc bỏ quét chỉ tạo coverage gap.

### Bài 19 – Error header có thể gây false positive

Burp nhận thấy thiếu header trong local dev nhưng production ingress thêm header theo policy.

**Đáp án:** Triage theo deployment cần bảo vệ, kiểm final response qua ingress và yêu cầu policy. Không tự dismiss hoặc confirmed chỉ từ environment khác.

### Bài 20 – Scanner báo PASS sau khi sai scope

Một automated scan import API spec chứa `servers: https://prod.example.test` trong khi scan target ở UI là staging. Không ai kiểm imported origins.

**Đáp án:** Không thể dùng kết quả; cần kiểm effective scope và mọi request, cấm egress tới production, sửa spec/target theo workflow hỗ trợ và retest. Nếu request đã đến production trái phép, xử lý sự cố theo quy trình.

## 22. Checklist nghiệm thu một bài kiểm thử Burp có scope an toàn

### A. Phê duyệt và môi trường

- [ ] Có văn bản/record phê duyệt rõ host, port, path, methods, roles, thời gian và loại kiểm thử.
- [ ] Scope policy nêu rõ các route ngoài quyền và các route chỉ exclude khỏi active scan.
- [ ] Môi trường staging/sandbox cô lập có dữ liệu giả và phương án cleanup.
- [ ] Không cấp credential thật, dữ liệu học viên thật hoặc production session cho Burp.
- [ ] Network/DNS/egress được hạn chế tới origin cho phép; không phụ thuộc UI filter.
- [ ] Có giới hạn requests, rate, thời hạn và stop condition.
- [ ] Có người chịu trách nhiệm nếu request tác động ngoài dự kiến.

### B. Target scope

- [ ] Include chính xác scheme, hostname, port và path được duyệt.
- [ ] Không dùng wildcard domain/subdomain quá rộng.
- [ ] Có exclusions cụ thể cho admin, payment, email, bulk delete và async jobs.
- [ ] Đã xử lý logout/login để tránh phá session hoặc khóa account.
- [ ] Scope editor được đọc lại sau thao tác Add to scope.
- [ ] Các URL dương thuộc scope; các URL âm thực sự ngoài scope.
- [ ] Trường regex được nhập đúng loại: full URL khác host/path riêng.
- [ ] Kiểm trailing slash, query, port mặc định, encoded path và redirect.
- [ ] Include `/api` không vô tình nhận `/api2` hay `/api-admin`.
- [ ] Có test host suffix giả và host production.
- [ ] Xác định URL ngoài scope còn xuất hiện trong history là view/traffic vấn đề nào.
- [ ] Không coi HTTP history filter là biện pháp chặn traffic.

### C. Cách dùng Burp

- [ ] Proxy listener, browser test và TLS được cấu hình đúng trong lab.
- [ ] Trước mỗi request Repeater, kiểm host, method, body và identity.
- [ ] Intruder/crawl/audit chỉ dùng khi owner đã duyệt.
- [ ] Khi dùng Scanner, edition/license/version và effective scan settings đã được kiểm.
- [ ] Không nói đã chạy Burp Scanner nếu thực tế chỉ dùng Community Proxy/Repeater.
- [ ] Có rà soát extensions đang bật và hành vi tự tạo requests.
- [ ] Không active audit URL có GET và DELETE khi chưa có operation-level protection.
- [ ] Không tự scan IdP, CDN, payment provider hoặc production qua redirect.
- [ ] Nếu OpenAPI/GraphQL, đã kiểm imported origins và operations trong body.
- [ ] Có thực nghiệm canary trên sandbox chứng minh route bị cấm không bị active gọi.

### D. Authentication và bằng chứng

- [ ] `/api/me` (hoặc identity control tương đương) chứng minh user test đang logged in.
- [ ] Các vai trò Student A/B, Teacher có accounts và tài nguyên fixture đúng.
- [ ] Positive control chứng minh người có quyền vẫn truy cập được.
- [ ] Negative control chứng minh người không có quyền bị từ chối đúng cách.
- [ ] Không coi 302 login, 401 hay 404 do object không tồn tại là PASS authorization.
- [ ] Có ma trận declared → in scope → observed → reached → verified.
- [ ] Coverage có mẫu số; các route chưa kiểm được ghi rõ lý do và owner.
- [ ] Exclusions không được dùng để tăng tỷ lệ coverage một cách giả tạo.
- [ ] Findings có source/request/response/role/build, đã redact tokens và PII.
- [ ] False positive có bằng chứng; tool error và coverage gaps không bị gán FP.
- [ ] Khi sửa issue, có regression test và retest trên đúng artifact/deployment.

### E. CI/CD và vận hành

- [ ] Chính sách required scan không thể bị PR chưa duyệt tự thay đổi để quét production hoặc bỏ test.
- [ ] Runner/preview của PR không có production secrets, OIDC deploy role hay network đặc quyền.
- [ ] Lưu edition/version, scope policy revision, artifact digest và timestamp trong report.
- [ ] Phân biệt Burp manual evidence với Burp DAST automated findings hoặc ZAP reports.
- [ ] Tool error, auth failure, timeout và thiếu coverage dẫn tới INCONCLUSIVE khi chưa có blocker.
- [ ] Confirmed blocker dẫn tới FAIL dù scanner khác lỗi.
- [ ] PASS chỉ được dùng với controls bắt buộc khỏe và evidence đủ trong scope.
- [ ] Burp project/HTTP history chứa token được bảo vệ bằng access control, retention và redaction.
- [ ] Có audit record của exceptions: lý do, owner, approver, expiry và alternative test.

## 23. Thuật ngữ và nguồn học tiếp

| Thuật ngữ | Giải thích |
| --- | --- |
| **Authorized scope** | Phạm vi tài sản/hành vi được chủ sở hữu cho phép kiểm thử |
| **Target scope** | Tập URL được đánh dấu thuộc mục tiêu trong Burp |
| **Include rule** | Quy tắc bổ sung URL vào phạm vi |
| **Exclude rule** | Quy tắc loại URL khỏi phạm vi đang xét |
| **HTTP history filter** | Quy tắc hiển thị, không phải mạng chặn requests |
| **Proxy Intercept** | Giữ/sửa/forward request thủ công theo cấu hình |
| **Repeater** | Gửi lại/chỉnh request thủ công có kiểm soát |
| **Intruder** | Kiểm nhiều biến thể input; phải giới hạn tải và quyền |
| **Crawl** | Khám phá nội dung/đường API |
| **Audit / Scanner** | Các phép kiểm tra an ninh tự động, tùy edition |
| **Observed** | Request đã được công cụ nhìn thấy |
| **Reached** | Server xử lý request trong context danh tính đúng |
| **Verified** | Có assertion/hậu điều kiện đủ để kết luận |
| **BOLA / IDOR** | Lỗi phân quyền ở cấp tài nguyên/đối tượng |
| **FP / FN** | False positive / false negative của rule hoặc kỹ thuật trong scope được kỳ vọng |
| **INCONCLUSIVE** | Chưa đủ bằng chứng để kết luận |
| **Egress control** | Giới hạn network destinations runner/tool có thể kết nối |

Tài liệu tham khảo nên kiểm trên phiên bản đang dùng:

- [Burp Suite Documentation](https://portswigger.net/burp/documentation): tài liệu sản phẩm, Target scope, Proxy, Repeater và các chức năng tùy edition.
- [Web Security Academy](https://portswigger.net/web-security): tài nguyên đào tạo các lớp lỗi web, authentication và access control; chỉ luyện tập trên lab được phép.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): phương pháp lập phạm vi, kịch bản và bằng chứng kiểm thử web.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/): đối chiếu cách ZAP định nghĩa Context/Scope và Automation Framework nếu dự án dùng ZAP trong CI/CD.

**Ghi nhớ:** Trong Burp Suite, **Target scope** giúp xác định các URL cần tập trung và loại những tài nguyên không được kiểm thử. Nhưng **scope không phải network firewall**, **lọc HTTP history không phải ngăn request**, và **URL in scope không tự cho phép mọi method/payload**. Một quy trình DAST tốt phải có quyền kiểm thử rõ ràng, include/exclude chính xác, vận hành công cụ có giới hạn, xác thực đúng account và các positive/negative tests có thể tái lập. Khi không kiểm được route bắt buộc, hãy ghi **INCONCLUSIVE** thay vì coi không có alert là an toàn; khi đã xác minh vi phạm thì **FAIL**; chỉ khi controls và coverage đủ trong phạm vi mới **PASS**.
