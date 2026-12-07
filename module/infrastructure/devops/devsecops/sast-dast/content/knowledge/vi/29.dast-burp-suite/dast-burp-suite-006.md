# Chọn chức năng quét theo phiên bản và giấy phép được cấp

**Một nút “Scan” xuất hiện trong bài hướng dẫn hoặc một extension có tên “scanner” không đủ chứng minh công cụ đang được cấp quyền chạy Burp Scanner.** Một người dùng Burp Suite Community Edition có thể chặn bắt HTTP, chỉnh sửa request trong Repeater và tự kiểm hành vi ứng dụng. Người dùng Burp Suite Professional có thêm **Burp Scanner** để tự động crawl và audit. Một tổ chức sở hữu **Burp Suite DAST** có thể vận hành quét nhiều site/API, quản lý tài nguyên, dùng tài khoản API và tích hợp CI/CD. Những workflow này khác nhau về **license, quyền, năng lực thực thi, ảnh hưởng lên mục tiêu và bằng chứng**.

Bài thuộc chương **DAST với Burp Suite** của mô-đun **DEVSECOPS_SAST_DAST**. Mục tiêu của mô-đun là **phân biệt SAST và DAST; đọc, xác minh lỗ hổng và tích hợp Semgrep, CodeQL, OWASP ZAP với CI/CD**. Trong bài này, bạn học cách **chọn chức năng Burp đúng với phiên bản và giấy phép đã được cấp**, thay vì xem Community, Professional, DAST, legacy Enterprise và Burp AT là các gói tương đương.

**Tài liệu tham chiếu:** Hướng dẫn PortSwigger được đối chiếu đến **ngày 07/12/2026**, gồm các trang tài liệu cập nhật **02/12/2026**. PortSwigger thay đổi tên sản phẩm, tính năng, cài đặt và điều khoản license theo thời gian. Bảng so sánh ở đây là **điểm bắt đầu đánh giá**, không thay thế hợp đồng, trang tài khoản, licensing UI và thử nghiệm trên chính bản đang chạy.

**Kết quả học tập:** Sau bài, bạn có thể:

- Nhận diện chính xác **Community Edition, Professional, Burp Suite DAST Cloud/self-hosted**, và **Burp AT** là sản phẩm riêng.
- Phân biệt **Proxy, HTTP history, Repeater, Intruder, Decoder, Sequencer, Comparer, Collaborator, Burp Scanner, BChecks/BApps** theo công việc và entitlement.
- Chọn đúng tác vụ **manual interception, crawl, crawl-and-audit, audit selected items, live passive crawl/live audit, API-only scans**.
- Kiểm chứng **license activated, edition, version, scan concurrency, deployment type, extensions, API permissions** trước khi lên kế hoạch sử dụng.
- Thiết kế **test scan an toàn**, giới hạn scope, rate, destructive routes, account, session và dữ liệu kiểm thử.
- Đo **discovery/execution/validated endpoint coverage**, không kết luận 0 alerts = 0 vulnerabilities.
- Triển khai Burp Suite DAST **CI-driven scan** khi có server/license đúng; nếu chỉ có Community hoặc Professional, không tuyên bố có enterprise orchestration.
- Phân tích **false positives/false negatives, evidence quality, quality gates**; bổ sung Semgrep/CodeQL SAST, ZAP hoặc security integration tests theo mục tiêu.

> **Ranh giới sử dụng:** Chỉ chặn bắt, kiểm thử, replay hoặc quét những ứng dụng/tài khoản được chủ sở hữu ủy quyền. Active scanning có thể gửi payload, ghi/xóa dữ liệu, tạo tài khoản, tác động DB và dịch vụ phụ thuộc. Không quét production hoặc hệ thống bên thứ ba khi thiếu phê duyệt/scope rõ. Mọi ví dụ dùng tên miền **example.test**, dữ liệu giả, tài khoản tenant A/B và môi trường staging cô lập; không có lệnh tấn công thực tế nhằm mục tiêu công cộng. **Các lệnh và cấu hình minh họa trong bài chưa được chạy**.

## 1. Câu hỏi cốt lõi: “Được cấp phép” khác “chạy được” thế nào?

Có ít nhất **năm lớp** cần kiểm:

1. **Product:** Burp Suite Community, Professional, DAST hay Burp AT?
2. **Version/build:** phiên bản desktop/scanner/server hiện hành, hỗ trợ tính năng và cú pháp cấu hình?
3. **License/contract:** key Professional đã kích hoạt? DAST server đã active? Có đủ concurrent scans, các quyền mua thêm?
4. **Configuration/permission:** Burp Scanner được chọn, BCheck enabled, scan configuration có đúng scope, user có quyền tạo scan?
5. **Verified behavior:** scan thật được thực thi trong sandbox, phát hiện được case fixture hoặc ít nhất tạo đúng traffic/report với scan status hợp lệ?

Cần phân biệt các nhãn:

| Mức kết luận | Ý nghĩa | Bằng chứng |
|---|---|---|
| **DOCUMENTED** | Vendor mô tả khả năng trên sản phẩm/bản cụ thể | Link tài liệu chính thức, ngày cập nhật |
| **LICENSED** | Entitlement được cấp qua key/contract/license instance | Bản tóm tắt license được phép chia sẻ |
| **AVAILABLE** | UI/API có tính năng và quyền dùng | Version, user role, feature setting |
| **CONFIGURED** | Scope, scan profile, auth, checks, resources đã thiết lập | Snapshot config được loại secret |
| **VERIFIED** | Chạy thành công trên build và case đã định | Scan ID, traffic và report |
| **PARTIAL** | Chỉ đạt một phần protocol/role/method hoặc có giới hạn | Bảng gap và test evidence |
| **NOT_LICENSED** | Tính năng không nằm trong entitlement | Edition/license evidence |
| **NOT_SUPPORTED** | Chưa có trong version/product | Product docs/version-specific docs |
| **INCOMPLETE** | Chưa biết vì lỗi mạng/scan/login/resource | Error/status/log, không phải 0 issues |
| **NOT_TESTED** | Chưa chạy thử, không đủ bằng chứng | Backlog kiểm tra |

**Không đồng nhất NOT_LICENSED, NOT_SUPPORTED và INCOMPLETE.** Một request CI trả 401 có thể do thiếu API permission, không đủ để nói công ty không có license DAST.

### 1.1. Sơ đồ chọn chức năng

~~~mermaid
flowchart TD
    G["Mục tiêu kiểm thử"] --> E{"Product/edition đã xác minh?"}
    E -- "Community" --> C["Proxy, Repeater, Decoder, Intruder demo"]
    E -- "Professional" --> P["Manual toolkit + Burp Scanner + Collaborator"]
    E -- "Burp Suite DAST" --> D["Site/API scans, schedules, CI-driven scans, APIs"]
    E -- "Burp AT" --> AT["Agentic tests - license riêng, Cloud"]
    E -- "Chưa rõ" --> V["Xác minh version/license trước"]
    C --> R["Manual evidence + independent tests"]
    P --> S["Crawl/audit config + authenticated lab scan"]
    D --> S
    S --> T["Scope, consent, credentials, limits"]
    R --> F["Triage + coverage + CI policy"]
    T --> F
~~~

## 2. Dòng sản phẩm: Burp Suite không chỉ có “bản miễn phí và trả phí”

### 2.1. Burp Suite Community Edition

Bản Community cung cấp công cụ **manual testing** thiết yếu:

- **Proxy** chặn bắt HTTP(S), hỗ trợ WebSocket và history.
- **Repeater** gửi lại request có chủ đích.
- **Decoder**, **Sequencer**, **Comparer** theo chức năng hỗ trợ.
- **Intruder demo** với giới hạn so với Professional.
- Một số **extensions** nhưng có extension đòi Professional features/version hoặc runtime hỗ trợ.

**Không có Burp Scanner web vulnerability scanner đầy đủ của Professional**. Không thể gọi một chiến dịch manual Repeater là **automatic crawl-and-audit** chỉ vì operator đã quan sát nhiều request.

### 2.2. Burp Suite Professional

Professional có các tính năng Community, cộng thêm:

- **Burp Scanner**: crawl web app/API và audit vulnerabilities.
- **Automatic crawl/content discovery**, gồm browser-powered scans.
- **Intruder full version** và các lựa chọn scan liên quan.
- **Burp Collaborator** cho out-of-band (OAST) checks.
- **Project files**, report/scan workflow và **Pro-exclusive extensions**.
- Các **custom scan checks** như **BChecks** và Java/Montoya scripts theo phiên bản.

Professional thiên về **desktop-driven workflow** với một tester/nhóm sử dụng license phù hợp; **không tự đồng nghĩa đã có DAST server, central scheduling, API orchestration hoặc licensed concurrent scanning fleet**.

### 2.3. Burp Suite DAST

Tài liệu PortSwigger cuối 2026 dùng tên **Burp Suite DAST** cho sản phẩm scan ở quy mô tổ chức, thuộc **Burp Suite enterprise platform**. DAST có lựa chọn **Cloud và self-hosted** và cung cấp:

- Quản lý **Sites** (web applications, APIs), folders, scan configurations.
- Schedules, scan history, issues, reporting và team RBAC.
- Scanning resources/scanning machines và giới hạn concurrency.
- API users và **GraphQL API/REST API** theo entitlement/quyền.
- **CI-driven scans** chạy Burp Scanner trong Docker runner, gửi kết quả về DAST server.
- Integration với CI/CD, issue tracker và notification theo cấu hình.
- Các tính năng như API schema import, recorded logins, BApps/BChecks tùy support/version.

**DAST không chỉ là mở rộng một cửa sổ Burp Professional**. Nó cần instance, license, tài khoản/role, hạ tầng quét và quản trị dữ liệu riêng.

### 2.4. Burp AT là sản phẩm riêng

Năm 2026, tài liệu **Burp Suite enterprise platform** phân biệt **Burp Suite DAST** với **Burp AT** (agentic tests), được **mua riêng** và hiện mô tả là **Cloud-only**. Không suy rằng có DAST là có quyền dùng Burp AT hoặc tính năng agentic. Với mọi tính năng AI/agentic, cần kiểm **entitlement, data handling, access controls và safety policy** riêng.

### 2.5. Tài liệu cũ “Burp Suite Enterprise Edition”

Khi đọc blog, video hoặc tài liệu CI cũ có tên **Burp Suite Enterprise Edition**, đối chiếu với **Burp Suite DAST** đang sử dụng, phiên bản và phương án migration. Không sao chép API payload/CI plugin từ Enterprise legacy sang DAST mới mà không kiểm khả năng tương thích.

## 3. Ma trận chức năng theo sản phẩm

| Chức năng | Community | Professional | Burp Suite DAST | Burp AT |
|---|---|---|---|---|
| Proxy/HTTP history tương tác thủ công | Có | Có | Không thay desktop proxy | Không xem như manual toolkit |
| Repeater/Decoder/Comparer/Sequencer | Có theo công cụ desktop | Có | Không lấy làm giả định về dashboard | Quy trình riêng |
| Intruder | Demo/giới hạn | Full | Không mặc định là desktop Intruder | Agentic tests có thể sử dụng capability khác theo docs |
| Automatic **Burp Scanner** | **Không** | **Có** | **Có** để quét sites/API | Workflow độc lập |
| Crawl và audit trong desktop | Không | Có | Đặt site/scan ở DAST | Không phải desktop scanner |
| Live passive crawl/live audit | Không coi là Scanner automation | Có theo scan tasks/profile | Quản lý scan theo site | Không tương đương |
| API-only scans | Không có automated Burp Scanner | Có | Có | Khác workflow |
| Burp Collaborator/OAST | Không có full Pro support | Có | Scanner hỗ trợ checks theo config | Không tự suy |
| BChecks/custom scanner checks | Không có scanner để chạy đầy đủ | Có | Có trong scans khi được cấu hình | Kiểm riêng |
| BApp/extensions | Một phần | Có nhiều hơn, gồm Pro-only | DAST hỗ trợ extensions/BChecks theo deployment | Không suy cùng entitlement |
| Project files lưu state desktop | Hạn chế | Có | Site/scan database/report thay thế | Không tương đương |
| Scheduled scans toàn tổ chức | Không | Không tự có DAST server | Có | Có lịch/agentic workflow theo sản phẩm |
| CI-driven Docker scans của DAST | **Không** | Không chỉ dựa Professional key | Có, đòi DAST server | Không suy đồng bộ |
| GraphQL/REST quản lý DAST qua API user | Không | Không dùng DAST API theo desktop license | Có | API riêng nếu có |

**Chú giải:** “Có” = tài liệu mô tả chức năng ở sản phẩm, **không đảm bảo mọi version/platform/license vẫn chạy được**. Các ô “không” trong bảng không có nghĩa không thể tự viết script dùng công cụ bên ngoài; chúng nói **không được tuyên bố tính năng native của Burp Scanner/DAST được cấp phép**.

### 3.1. Không nhầm “Intruder” với “automated vulnerability scanner”

Intruder giúp lặp request và chèn tập giá trị vào insertion points; tester tự thiết kế payloads, rate, đo response và kết luận. Nó **không tự thay thế crawl→audit checks** của Burp Scanner. Community có Intruder dạng demo; Professional cung cấp full version. Cần tuân thủ scope/rate và tránh brute-force/account lockout trên hệ thống thật.

### 3.2. Không nhầm extension có tên Scanner với bản quyền Scanner

Một BApp có thể gửi request/đưa ra cảnh báo, nhưng việc cài extension **không cấp quyền Burp Scanner** nếu product không hỗ trợ. Một số BApps đòi Professional version hoặc API method; có thể không cài được trên Community. Xác minh support, quyền và mã extension trước khi dùng.

## 4. Lựa chọn dựa trên mục tiêu, không dựa tên phần mềm

| Câu hỏi của nhóm | Phép kiểm thích hợp | Điều kiện tối thiểu |
|---|---|---|
| “Ứng dụng gửi cookie và CSRF token thế nào?” | Proxy/HTTP history + Repeater | Community đủ cho manual review |
| “Thử một request với tham số hợp lệ và sai format?” | Repeater | Scope, test account, no destructive action |
| “So hai responses có lộ dữ liệu tenant B?” | Repeater + Comparer, integration tests | Fixture A/B và expected oracle |
| “Tìm pages/flows mới tự động?” | Burp Scanner Crawl | Professional/DAST và profile |
| “Tự động gửi checks đến nhiều insertion points?” | Burp Scanner Audit hoặc BChecks | Professional/DAST, active consent |
| “Theo dõi bug khi tester duyệt app?” | Live passive crawl / Live audit | Professional, config đúng |
| “Quét OpenAPI 3.1 API định kỳ?” | API-only scan / DAST API site | Professional/DAST, schema, auth |
| “Quét nightly 300 sites và phân công tài nguyên?” | Burp Suite DAST | License, concurrency, RBAC, fleet |
| “Trả JUnit XML cho CI?” | DAST CI-driven scans | DAST server, API user, Docker runner |
| “Phân tích source code tới SQL sink?” | Semgrep/CodeQL SAST | Không phải Burp Scanner |
| “Kiểm business BOLA qua owner A/B?” | API integration security test + Burp manual | Fixture, roles, state assertions |
| “Muốn agentic test có mục tiêu?” | Burp AT theo quyền mua riêng | Cloud & entitlement riêng |

### 4.1. Quy tắc lựa chọn khi budget hạn chế

Nếu chỉ có **Community**, đừng thử “mô phỏng Burp Scanner” bằng quét bừa và báo đây là tự động hóa được vendor hỗ trợ. Có thể triển khai **manual Proxy/Repeater** cho triage, dùng **OWASP ZAP** trong môi trường test cho DAST tự động, và **Semgrep/CodeQL** cho SAST. Sau đó đánh giá nhu cầu Professional/DAST dựa số lượng targets, scan budget, alert quality, session handling và vận hành.

## 5. Threat model cho thao tác quét: “licensed” không đồng nghĩa “authorized target”

Một giấy phép Professional/DAST cho quyền dùng tính năng phần mềm, **không cấp quyền quét bất kỳ website nào**. Một bài test hợp lệ cần:

- **Ủy quyền của chủ hệ thống** và mục tiêu trong phạm vi.
- Danh sách hostname, IP, scheme, port, paths được phép.
- Danh sách loại trừ: payment thực, delete, mail/SMS gửi ra ngoài, admin-only destructive routes.
- Account/test identities với roles và tenant IDs giả, không dùng khách hàng thật.
- Scan time window, CPU/request budget, rate throttling.
- Stop conditions: service error rate, latency, queue backlog, DB growth.
- Restore/cleanup plan và backup theo policy.
- Quy định về OAST callbacks, DNS, redirects, external IdP.
- Bảo vệ cookies, Authorization headers, scans và evidence sau quét.
- Người trực, liên hệ sự cố, audit và thời gian lưu artifacts.

**Burp Scanner có thể gây tác động** khi crawl forms hoặc audit requests. Không đánh dấu một scan là “passive” nếu công cụ vẫn tự **crawl bằng requests** hoặc chạy live audit.

### 5.1. Mẫu phê duyệt trước scan

~~~yaml
# Plan minh họa, không phải format cấu hình native Burp.
scanAuthorization:
  environment: isolated-staging
  owner: api-team
  authorizedBy: security-owner
  target: https://billing.example.test
  allowedSchemes: [https]
  includedPaths:
    - /api/v1/catalog
    - /api/v1/invoices
    - /ui
  excludedPaths:
    - /api/v1/payments/settle
    - /api/v1/admin/delete
    - /api/v1/exports/email
  permittedMethods: [GET, POST]
  testAccounts: [viewer-A, viewer-B, editor-A]
  maxRequestsPerSecond: 2
  maxDurationMinutes: 20
  oastPolicy: internal-approved-only
  stopOn:
    - persistent-5xx
    - db-fixture-unavailable
    - requests-outside-allowlist
  evidence: restricted-store
  cleanup: restore-test-fixtures
~~~

**Không copy nguyên mẫu này vào Burp UI và nghĩ scanner đã áp giới hạn.** Nó là chính sách để sau đó chuyển thành **Scope, Scan configuration, site login, network controls và harness assertions** cụ thể.

## 6. Kiểm phiên bản desktop và kích hoạt Professional license

Đối với **Burp Suite Community/Professional Desktop**, xác minh:

1. Trên ứng dụng mở **Help → About** hoặc vị trí tương đương phiên bản đang dùng để ghi build/version/edition. Kiểm hướng dẫn PortSwigger nếu menu đã đổi.
2. Đối với **Professional**, thông thường nhập **license key** tại startup/activation, có thể sử dụng proxy/manual activation theo docs.
3. Kiểm ứng dụng hiển thị edition thực đang chạy, không chỉ icon hoặc file installer có tên “pro”.
4. Mở **Dashboard → New scan** trong **test project**; xem chức năng **Crawl**, **Crawl and audit**, **API-only scan**, **Audit selected items** có sẵn.
5. Thử một **sandbox site** với scope cực hẹp, report scan và evidence thực.
6. Kiểm network/rate, engine failures, license expiry và update status.
7. Đối với BApp/Pro-only extension, xem extension compatibility/version và load result.

### 6.1. Unified installer không tự đổi edition

Tài liệu PortSwigger 2026 về **unified installer** giải thích thay đổi cách cài, **không thay đổi features Community hay active Professional license**. Đừng suy từ installer chung rằng Community đã có scanner; edition và kích hoạt thực vẫn quyết định.

### 6.2. Không chia sẻ key hoặc bypass license

Nếu Professional license key hết hạn, không active hoặc bị giới hạn theo contract, ghi **LICENSE_UNAVAILABLE**, nhờ admin/account owner xử lý. Không mượn key trái phép, không sửa binary hoặc cấu hình để mở feature, không sao chép key vào repository, screenshot, chat hoặc ticket.

### 6.3. Phân biệt lỗi license với lỗi scanner

| Triệu chứng | Khả năng | Kiểm |
|---|---|---|
| Không thấy New scan trong Community | Không có native Burp Scanner | Kiểm product/edition |
| Pro đang mở nhưng scan launcher disabled | License/config/version/sandbox issue | Xem license, update, logs |
| Scanner chạy nhưng login 401 | Auth/test credentials không đúng | Login status/scope |
| Scanner chỉ thấy public pages | Session/crawl limitations | Recorded login và auth trace |
| Audit không ra finding | Có thể không có lỗi hoặc coverage thấp | Scan profile, insertion points, evidence |
| BApp không cài | API/version/Pro-only dependency | Extension requirements |
| Không có report file | Scan chưa hoàn thành, lỗi export hoặc quyền ghi | Task status và output |
| Scan lỗi certificate | Trust/proxy/TLS environment | Chỉ trust test cert được cho phép |

## 7. Kiểm license và quota Burp Suite DAST

Đối với **Burp Suite DAST** mới, kiểm **Cloud vs self-hosted** và license model trước khi cấu hình fleet.

### 7.1. Kiểm giấy phép trên DAST instance

Trong UI DAST, mở **Settings → Licensing** (tên menu cập nhật theo version) để xem entitlement/status. Với self-hosted, tài liệu cho biết **một license cấp cho một DAST server instance**; **scanning machines** gắn với server đó **không cần license riêng**, nhưng **triển khai một DAST server thứ hai** có thể cần license mới. Không suy rằng mua một Professional seat cấp quyền cho DAST server.

### 7.2. Concurrent scans và scanning machines

Một license self-hosted **Classic** có thể đặt mức **concurrent scans**. Ngoài license còn có **machine resource cap**: một scanning machine có CPU/RAM hữu hạn; site/scan config có timeouts và limits. Tài liệu DAST cho biết khi cấu hình fixed scanning machine, **default concurrent scan limit là 1**; có thể tăng từ từ theo capacity. Kiểm contract thực tế: cloud licensing hoặc sản phẩm ở model khác không nhất thiết cùng công thức.

~~~text
Effective parallel scans may be limited by:
  licensed scan concurrency
  scanning machine CPU/RAM and machine scan limit
  scan pool scheduling
  site-level scan schedules and application stability
  organization operational policy
~~~

**Không khẳng định mua 10 scanners nghĩa là quét đồng thời vô hạn**; license và hạ tầng cần được xem riêng.

### 7.3. Additional servers và staging

Nếu muốn có **DAST production server** và **DAST staging server** riêng, tài liệu self-hosted nói server instance thứ hai cần license riêng. Một scanner container/worker gắn về server đã cấp quyền **không tự là server instance thứ hai**, nhưng phải tuân thủ contract và deployment docs.

### 7.4. License khác số site/scan budget

Tổ chức có thể sở hữu quyền dùng DAST nhưng:

- Scanning pool không thấy mạng staging.
- Không có user/API permission khởi tạo scan.
- Site chưa được định nghĩa và scope sai.
- Authentication không hoạt động.
- Scan config giới hạn quá sâu/rộng.
- Concurrent scans đã hết slots.
- Version API không tương thích.

Đây là **CONFIGURATION/RESOURCE/ACCESS GAP**, không phải cứ thấy nút New scan không hiện là license thiếu.

## 8. Phân loại các chế độ scan trước khi chọn

Một chiến dịch DAST có thể chia thành:

| Chế độ | Burp feature | Hành vi chính | Rủi ro |
|---|---|---|---|
| **Manual observation** | Proxy + HTTP history | Ghi traffic người dùng/tester | Vẫn gửi requests do browser |
| **Manual verification** | Repeater/Comparer | Gửi lại/chỉnh một request | Có thể ghi state |
| **Custom request tests** | Intruder | Nhiều requests biến thể theo template | Rate/lockout/side effects |
| **Crawl only** | Burp Scanner Crawl | Khám phá route, links, forms, login | Crawl gửi requests và có thể submit forms |
| **Crawl and audit** | Burp Scanner | Khám phá + active/passive checks | Có khả năng gây tác động |
| **Audit selected items** | Burp Scanner | Audit một hay vài requests đã chọn | Không tự khám phá routes khác |
| **Live passive crawl** | Live task | Cập nhật site map khi traffic đi qua | Không thay scan toàn site |
| **Live audit** | Live task | Quét những requests xuất hiện trong traffic | Có active probes tùy scan config |
| **API-only scan** | Burp Scanner | Import/scan API definition | Phải kiểm auth/schema/method state |
| **Scheduled enterprise scan** | Burp Suite DAST | Scan sites/API theo lịch và scan pool | Nhiều mục tiêu, quyền, concurrency |
| **CI-driven scan** | Burp Suite DAST | Docker scanner trên CI, gửi report về server | Runner/secrets/data governance |

**Crawl-only không phải “passive” theo nghĩa hoàn toàn không tương tác.** Còn **live passive crawl** nhận thông tin từ traffic có thể vẫn phát sinh từ người dùng/test harness; không tự tương đương passive vulnerability audit. Ghi rõ tên task khi báo coverage.

## 9. Community Edition: Proxy để hiểu request/response

**Proxy** là điểm bắt đầu có giá trị dù bạn chưa có Professional.

~~~mermaid
flowchart LR
    B["Browser/app trong lab"] --> P["Burp Proxy"]
    P --> T["Allowed test server"]
    T --> P
    P --> B
    P --> H["HTTP history"]
    H --> R["Repeater / Comparer"]
    R --> V["Manual security assertion"]
~~~

### 9.1. Nên dùng Proxy khi nào?

- Xem browser gửi **Cookie, Authorization, Content-Type, Origin, CSRF header**.
- Xác minh redirects, status, CORS responses và caching headers.
- Thu request mẫu hợp lệ cho Repeater.
- Quan sát SPA gọi API nào, không chỉ URL trên address bar.
- Hiểu protocol upgrades như WebSocket (message security cần test riêng).
- Phân biệt gateway/IdP response với application response thật.

### 9.2. Thiết lập an toàn

1. Khởi động Burp Community/Professional với temporary project; Professional có project files nếu cần lưu.
2. Dùng **Burp's browser** hoặc browser test profile riêng; tránh thay cấu hình proxy hệ thống.
3. Đặt **Target scope** theo scheme, host, port và paths; loại redirects ngoài phạm vi.
4. Đăng nhập bằng **test identities** của staging được cấp quyền.
5. Không tự thu traffic cá nhân/production trong HTTP history.
6. Chỉ export **redacted evidence**, giới hạn quyền truy cập và thời gian lưu.
7. Thu hồi token test và dọn fixtures sau thử nghiệm.

### 9.3. Ví dụ request vô hại

~~~http
GET /api/v1/me HTTP/1.1
Host: billing.example.test
Authorization: Bearer [TEST_TOKEN_A]
Accept: application/json
X-Test-Run: burp-poc-001
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"userId":"test-A","tenantId":"tenant-A","roles":["viewer"]}
~~~

Đây là fixture giả. Nếu request trả 302 về login hoặc 401, trước hết điều tra session/auth, không gọi /me đã được kiểm thành công dưới quyền viewer-A.

## 10. Repeater: xác minh từng request theo expected/observed

**Repeater** tái gửi request cụ thể và sửa một field có chủ đích. Phù hợp với validation, auth/session, CORS, headers và kiểm response không lộ dữ liệu tenant khác.

### 10.1. Ví dụ A/B authorization

Chuẩn bị **invoice-A1** thuộc tenant A và **invoice-B1** thuộc B:

| Test case | Identity | Resource | Kỳ vọng |
|---|---|---|---|
| AUTHZ-01 | viewer-A | invoice-A1 | 200, marker A_ONLY_TEST |
| AUTHZ-02 | viewer-B | invoice-B1 | 200, marker B_ONLY_TEST |
| AUTHZ-03 | viewer-A | invoice-B1 | 403/404 theo policy, không lộ B |
| AUTHZ-04 | viewer-B | invoice-A1 | 403/404 theo policy, không lộ A |

**Hai positive controls là điều kiện quan trọng.** Nếu B1 không tồn tại hoặc sessions hết hạn, 404/401 không chứng minh chống BOLA đúng.

### 10.2. Repeater không thay authenticated full scan

Replay /invoices/{id} với user A chỉ kiểm một **route-method-role-state scenario**. Không tự tìm hidden endpoints, không chạy mọi audit checks, không chứng minh các roles khác đều được bảo vệ.

### 10.3. Kiểm side effect khi dùng write method

Với PATCH/DELETE, chỉ dùng fixture được cấp quyền, đối chiếu DB/event/queue trước và sau. Response 403 chưa đủ nếu business handler đã đổi state trước khi kiểm quyền. Integration security tests thường có oracle chính xác hơn Repeater.

## 11. Intruder: tạo biến thể có kiểm soát, không brute-force bừa bãi

**Intruder** gửi nhiều requests được biến thể theo insertion points. **Community chỉ có Intruder demo**, còn **Professional có full Intruder**. Nó hỗ trợ repetitive manual tests, không tự là full application scan.

### 11.1. Phù hợp với

- Một tập nhỏ **boundary values** đã duyệt cho validation.
- So khi input empty/null/missing trong API.
- Kiểm vài enum options, parser combinations và headers ở lab.
- Đo error normalization khi input khác format.
- Kiểm rate limit trong **quota rất thấp** trên môi trường thử nghiệm.
- Tránh lockout, account enumeration và gây tải bất thường.

### 11.2. Không phù hợp với

- Danh sách mật khẩu thực hoặc brute-force account.
- Hàng nghìn requests vào production hay target ngoài scope.
- Lặp POST payment/DELETE export có side effects.
- Thay token/tenant ID không có quyền với tài nguyên khác.
- Gọi Intruder demo thành “Burp Scanner automated DAST”.

### 11.3. Một ma trận kiểm biến thể an toàn

| Input | Dữ liệu giả | Mục tiêu |
|---|---|---|
| Empty | Chuỗi rỗng | Required/optional validation |
| JSON null | Giá trị null | Nullability và deserialization |
| Unicode | Chữ tiếng Việt có dấu | Encoding consistency |
| Apostrophe | O'Reilly | SQL value binding/error handling |
| Long bounded | 256 ký tự trong quota lab | Length limit |
| Duplicate query | tag=a, tag=b | Parser semantics |
| Enum allowlisted | date, amount | Business validation |
| Unknown field | isAdmin=true trong object giả | Mass assignment policy |
| Expired token | Token test hết hạn | Session expiry |

**HTTP 500 chưa chứng minh SQLi hay XSS.** Cần kiểm lỗi, leak, status và impact; không báo finding dựa mỗi mã phản hồi.

## 12. Burp Scanner: Crawl và Audit là hai pha khác nhau

**Burp Scanner** là engine DAST thuộc Professional và Burp Suite DAST. Nó xử lý:

1. **Crawl:** theo links/forms/navigation/login/browser để tạo attack surface.
2. **Audit:** quan sát và gửi checks tại requests/insertion points nhằm nhận diện vulnerabilities.

~~~mermaid
flowchart LR
    S["Start URLs / API definition"] --> C["Crawl + login + browser"]
    C --> I["Requests + insertion points"]
    I --> A["Audit passive/active checks"]
    A --> E["Issues + evidence"]
    E --> T["Triage + retest"]
~~~

Trong full crawl-and-audit, các pha có thể **chạy song song** tùy configuration, không nhất thiết crawl xong toàn bộ trước khi audit.

### 12.1. Các loại scan trong Professional

| Loại | Tác vụ | Giới hạn coverage |
|---|---|---|
| **Crawl** | Khám phá routes/links/forms | Không tự là vulnerability audit |
| **Crawl and audit** | Khám phá + kiểm lỗ hổng | Phụ thuộc auth, scope và scan profile |
| **Audit selected items** | Audit request có sẵn | Không tự khám phá các routes khác |
| **API-only scan** | Import API definition và scan | Cần valid bodies, auth, states |

### 12.2. Chạy crawl-and-audit theo phiên bản desktop 2026

1. Mở **Dashboard → New scan**.
2. Chọn **Crawl and audit** (Professional feature).
3. Điền **Start URL(s)** của sandbox được cấp quyền.
4. Định nghĩa đúng **Target scope**, protocol settings và excludes.
5. Chọn **preset/custom scan configuration** theo ngân sách/rủi ro.
6. Đặt **Application login** khi cần và thử authentication.
7. Giới hạn crawl depth/time, concurrency và request throttling.
8. Loại các route thực hiện payment/admin destructive actions.
9. Chạy với người trực; xem 5xx, timeouts, rate và DB fixture.
10. Export report đã redacted và đánh giá executed coverage.

**Không ép bật active scan chỉ để đạt KPI**. Nếu target chưa đủ an toàn, dùng manual observation hoặc sandbox cô lập trước khi audit.

### 12.3. Crawler không có nghĩa đạt mọi endpoint

SPA có dynamic client routes; API có auth, feature flags và multi-step workflows. Burp có browser-powered scanner, nhưng vẫn cần session và preconditions phù hợp. Nếu chỉ thấy /login, kết quả 0 issues tại private API là **AUTH_COVERAGE_GAP**.

## 13. Live tasks: chọn live passive crawl hay live audit

Trong **Burp Suite Professional**, Live tasks xử lý traffic quan sát trong khi tester duyệt website, hoặc dùng Repeater/Intruder.

- **Live passive crawl:** cập nhật **Target site map** từ requests quan sát được.
- **Live audit:** chạy audit checks trên các requests thuộc scope đã đặt.

### 13.1. Rủi ro theo chế độ

| Live task | Hoạt động | Điều không được suy |
|---|---|---|
| Live passive crawl | Thêm site map items từ HTTP traffic | Không tự audit toàn site |
| Live audit | Chủ động chạy scan checks trên items khớp scope | Không có nghĩa chỉ phân tích thụ động |
| Passive issue analysis | Xem response/headers trong scan profile phù hợp | Không chứng minh SQLi runtime bằng active test |

**Live không có nghĩa passive.** Live nói task phản ứng với traffic theo thời gian, còn passive/active nói mức độ tạo requests và payload kiểm thử.

### 13.2. Live task có thể tác động bất ngờ

Một tester replay request POST bằng Repeater; live audit đang theo dõi Repeater traffic có thể tự chạy active checks vào request đó. Do vậy:

1. Kiểm **Tools scope**, **Target scope** và scan checks.
2. Không live audit route tạo đơn/payment thật.
3. Giới hạn rate và duration.
4. Kiểm issue provenance: live audit hay manual?
5. Tách account và state để không nhiễu test.
6. Ghi scanner task hoàn thành và queue empty khi xuất report.

**Community có thể xem Proxy traffic**, nhưng không vì thế mà được ghi đã chạy Professional live auditing.

## 14. Audit selected items: tập trung ở request có sẵn

Khi tester chọn một HTTP request từ Proxy/Target site map, **Audit selected items** trong Professional có thể audit đúng item đó.

~~~http
GET /api/v1/catalog?sort=date HTTP/1.1
Host: billing.example.test
Authorization: Bearer [TEST_TOKEN_A]
Accept: application/json
~~~

### 14.1. Trước khi audit

- Request/session hiện còn hợp lệ, identity đúng.
- Endpoint test thuộc allowlist và trạng thái business phù hợp.
- Biết audit checks nào được bật; biết chúng có thể làm gì.
- Scan profile có time/request limits.
- Có baseline response đủ để phân biệt 401/404 và handler success.
- Có user trực, stop conditions và sandbox fixtures.

### 14.2. Không tự thêm application login như full crawl

PortSwigger mô tả **application logins** được dùng trong **crawl**, nên **Audit selected items** không có cùng phương thức cấu hình application login trong scan launcher. Nếu selected request dùng token hết hạn, scanner có thể chỉ audit unauthorized response. Đừng gọi đó là 100% protected-endpoint coverage.

### 14.3. Phù hợp và giới hạn

**Ưu điểm:** tiết kiệm ngân sách, tập trung sâu vào một endpoint, dễ tái hiện findings.

**Giới hạn:** không tự tìm routes ẩn, không thay A/B multi-role test, không kiểm toàn API inventory.

## 15. API-only scan: import được definition chưa chứng minh test thành công

Theo tài liệu PortSwigger **API Scanning FAQs 02/12/2026**, Burp Scanner có thể dùng các định dạng sau trong **Professional** và **DAST**:

| Định dạng | Mức hỗ trợ docs | Ghi chú |
|---|---|---|
| **OpenAPI 3.0** | Có | JSON/YAML |
| **OpenAPI 3.1** | Có | JSON/YAML |
| **OpenAPI 3.2** | **Provisional** | Những constructs mới có thể chưa được hiểu hết |
| **Swagger 2.0** | Có | JSON/YAML |
| **Postman Collections 2.1.0** | Có | Variables/environment cần được giải đúng |
| **SOAP WSDL 1.1/1.2** | Có | Operations và schemas khác REST |
| **GraphQL** | Có | Introspection hoặc uploaded schema |
| **HAR/Burp XML captured traffic** | DAST import theo docs | Phụ thuộc phiên bản/định dạng |

### 15.1. Chọn API-only scan trong Professional

1. Mở **Dashboard → New scan**.
2. Chọn **API-only scan**.
3. Upload OpenAPI/Swagger/WSDL/Postman definition bằng file hoặc URL được phép.
4. Đối chiếu **servers/hosts/base URL** và variables, tránh URL production.
5. Kiểm list operations, methods, request bodies, required params.
6. Cấp test credentials, chọn scan config/scope/limits.
7. Exclude destructive mutations nếu không có fixture/approval.
8. Chạy scan và đối chiếu **request/response thực** theo từng method.
9. Kiểm result còn lỗi 400/401/415 hay đã reach handler.
10. Ghi **coverage gaps** với operations không được exercise hợp lệ.

### 15.2. GraphQL không chỉ là một URL

~~~graphql
query InvoiceById($id: ID!) {
  invoice(id: $id) {
    id
    amount
    status
  }
}
~~~

Một URL **/graphql** chứa nhiều queries, mutations và fields/resolvers. Đếm operations/field×role×tenant thay vì tuyên bố 100% coverage khi chỉ gửi một request đến /graphql. HTTP 200 với GraphQL **errors** không đồng nghĩa operation thành công.

### 15.3. Captured traffic vẫn cần inventory

Một HAR hoặc Burp XML có thể chỉ chứa requests mà tester đã duyệt một lần. Nó không tự tìm routes admin, feature flags hoặc tenant-specific operations. Cần một **denominator từ OpenAPI/route map/GraphQL schema** do team xác nhận.

### 15.4. Cảnh báo khi format chưa hỗ trợ đầy đủ

Ví dụ dùng OpenAPI 3.2 construct mới và Burp import một phần: ghi **PARTIAL / SCHEMA_GAP**; có thể cung cấp schema tương thích hoặc test harness phù hợp, nhưng không âm thầm xóa endpoints khỏi mẫu số coverage.

## 16. Xác thực: login thành công chưa có nghĩa scan có quyền

Burp Scanner hỗ trợ **simple login credentials** và **recorded login sequences** cho web application crawling. Theo docs hiện hành:

- Login username/password thường dành cho form đơn giản một bước.
- **Recorded login** hỗ trợ các flow nhiều bước và SSO phức tạp.
- Chỉ **một cơ chế login** được dùng trong một scan; nếu nhập cả simple credentials và recorded sequence, **recorded sequence** được ưu tiên.
- Recorded login có **status checker**, có thể giúp scanner biết đang authenticated, hỗ trợ pre-scan check trong DAST.
- Các flows như TOTP/WebAuthn có thể dùng với recorded logins theo docs, nhưng cần kiểm IdP/test environment; không suy mọi MFA/CAPTCHA đều được hỗ trợ.
- Recorded login có thể tạm đi qua URL ngoài scope để thực hiện login theo docs, **nhưng các URL đó không được crawl/audit như mục tiêu**. Vẫn cần phê duyệt IdP URLs và network access.

### 16.1. Thử trạng thái đăng nhập

~~~text
Given:
  test user A / B
  valid invoice A1 / B1
  identity endpoint /api/me

Before:
  login A -> /me returns A and tenant-A
  login B -> /me returns B and tenant-B

During:
  crawler hits protected route as intended identity
  session remains logged in or scanner successfully re-authenticates
  no A/B cookie contamination

After:
  own resources -> permitted
  cross-tenant resources -> denied
  no unauthorized write side effects
~~~

**Một test cần nhiều role/tenant** có thể đòi các scan profiles/identities riêng hoặc integration test harness. Không gộp hai sessions bằng cùng cookie store rồi kết luận BOLA.

### 16.2. Pre-scan check và status checker

Trong Burp Suite DAST, **recorded login pre-scan check** cho phép kiểm replay và xác thực trước khi scan. Nếu pre-scan check fail, không chạy active audit một cách mù quáng; phân loại **AUTH_INCOMPLETE**.

### 16.3. Login flow có hạn chế

Theo **Best practice for recorded logins**, recorded login cần browser-powered scan; không tự đăng ký user hoặc chạy deliberately failed login attacks. Một số MFA như TOTP/WebAuthn được tài liệu mô tả hỗ trợ; các dạng CAPTCHA hay 2FA khác có thể chưa phù hợp. Dùng **test realm và tài khoản hợp pháp**, không bypass MFA production. Ghi manual-assisted coverage khi cần.

### 16.4. Một recorded login cho site không tự bao phủ mọi role

Nếu scan dùng admin account, số endpoints được nhìn thấy tăng nhưng không chứng minh **viewer bị chặn đúng**. Authenticated DAST nên có positive/negative authorization oracles trên các identities khác nhau, hoặc kết hợp **API integration tests**.

## 17. Cấu hình xác thực API trong Burp Suite DAST

DAST API sites có authentication settings theo protocol được hỗ trợ. Tài liệu PortSwigger cập nhật 2026 mô tả các phương thức bao gồm **OAuth 2.0 client credentials** và **dynamic tokens**, với cấu hình token URL, client ID, secret, scopes và refresh interval phù hợp.

### 17.1. Những điểm cần xác minh

- API OAuth flow thực sự là **client credentials** hay Authorization Code/PKCE?
- Token URL thuộc **test identity provider** và trong policy không?
- Client ID/secret được đưa vào secret store, không xuất báo cáo?
- Scope/audience/roles phù hợp endpoint?
- Token TTL và refresh trong scan dài có hoạt động?
- Scanner có giữ đúng header Authorization khi mutation không?
- API gateway có trả 401/403 trước handler do scope sai?
- Có phân biệt API key, bearer token, cookie và mTLS không?
- Những operations POST/PATCH có CSRF/signature hoặc input schema gì?
- User A/B có test owner-state riêng hay không?

### 17.2. Mẫu yêu cầu auth smoke

~~~http
GET /api/v1/me HTTP/1.1
Host: billing.example.test
Authorization: Bearer [SHORT_LIVED_TEST_TOKEN]
X-Test-Run: dast-auth-smoke-001
~~~

~~~text
Expected:
  response status 200
  identity marker matches requested test user
  tenant/roles match scope
  no real token in logs or artifacts

Failure:
  401 after token expiry -> refresh/re-auth check
  403 due to missing scopes -> wrong test identity
  302 to production IdP -> scope misconfiguration; stop
~~~

### 17.3. Không biến auth failures thành false negatives của engine

Nếu 35 API operations được import mà 30 trả 401/415, thiếu findings chưa chứng minh checks kém: trước tiên **sửa auth và request body**, rồi mới đánh giá scanner recall. Ghi đúng **AUTH/REQUEST_COVERAGE_GAP**, không viết “full scan completed, no vulnerabilities”.

## 18. Scan profiles: preset nhanh hay deep phải chọn theo mục tiêu

Burp Scanner dùng **preset scan modes** và **custom configurations**; tài liệu DAST đề cập các preset như **Lightweight, Fast, Balanced, Deep** tùy use case. Tên/menu/default có thể thay theo version.

| Bối cảnh | Gợi ý scan | Vì sao |
|---|---|---|
| PR preview tồn tại ngắn | Lightweight/Fast có scope hẹp | Tránh vượt time budget, sớm có feedback |
| Một API quan trọng có fixtures tốt | Audit selected items hoặc API-only profile | Tập trung method và schema |
| Nightly isolated staging | Balanced/deeper scan có kiểm soát | Cho thêm thời gian/coverage |
| Monthly deep assurance | Deep và manual security regression | Rủi ro và tài nguyên được duyệt |
| SPA nhiều dynamic routes | Custom crawl strategy rộng và browser | Cần khám phá JS navigation |
| Legacy HTML đơn giản | Crawl strategy tiết kiệm | Giảm browser overhead |
| Target có rate limits | Request throttling, scan duration cap | Tránh lockout/DoS |
| Hệ thống chưa có permission active scan | Proxy/manual passive review | Chưa đủ ủy quyền cho active tests |

**Không giả định preset “Fast” chỉ gửi ít nhất một loại request hoặc “Deep” đảm bảo mọi issue.** Cần mở **Scan configuration** để xem các checks/limits thực và test trên app.

### 18.1. Những lựa chọn custom ảnh hưởng kết quả

- Max crawl depth/time và số requests.
- Browser crawl vs traditional link navigation.
- SPA fragment routing và JS execution.
- Audit insertion points (query, path, JSON, cookies...).
- Passive vs active checks và severity categories.
- Issue types included/excluded, custom BChecks.
- Request throttling, concurrency/timeout.
- Login sequence và session verification.
- Protocol options, excludes, scope inheritance.
- OAST collaborator usage và egress policy.

### 18.2. Nguyên tắc duy trì so sánh lịch sử

Nếu hôm nay scan Lightweight và tháng sau Deep, số findings tăng có thể do **coverage/scan profile thay đổi**, không nhất thiết code trở nên yếu hơn. Ghi profile/version/scope/identity/target SHA trong mỗi scan report; báo trend kèm sự thay đổi này.

## 19. SPA và ứng dụng hiện đại: khi cần browser-powered crawl

SPA tạo routes qua JavaScript, dùng XHR/fetch, lazy-loading components hoặc navigation state. Traditional link crawl có thể bỏ sót nhiều API requests.

### 19.1. Test case điển hình

~~~text
GET /ui                     -> HTML shell
JavaScript route /invoices  -> fetch GET /api/v1/invoices
Click "Details"              -> GET /api/v1/invoices/{id}
Click "Export"               -> POST /api/v1/exports
Role admin menu              -> GET /api/v1/admin/audit
~~~

Nếu chỉ đo URLs HTML, app có thể trông như có một route. Scan cần browser session và role phù hợp để thấy requests.

### 19.2. Chọn configuration

Theo PortSwigger DAST Best Practices 2026, với SPA có thể cần **Crawl strategy: Most complete**; nếu app dùng URL fragments (#) để routing, đặt **Application uses fragments for routing: Yes** trong custom config tương ứng. Đây là **gợi ý tuning từ vendor**, không là bắt buộc cho mọi SPA.

### 19.3. Khi đổi profile

- Ghi config version/baseline để so coverage.
- Giới hạn forms có POST/DELETE state.
- Kiểm browser engine có khởi động và xử lý SSO không.
- Dùng test account các role cụ thể.
- Có route/API inventory riêng, không lấy số site map items làm mẫu số.
- Nếu một API chỉ xuất hiện sau workflow thanh toán, tạo fixture mock hoặc API-only test, không thực hiện payment thật.

### 19.4. “Browser crawl” không thay toàn bộ manual logic review

Một crawler có thể làm theo menu, nhưng không biết chính sách user A phải bị chặn đọc invoice của B. **Business authorization** cần test oracle A/B; SAST Semgrep/CodeQL giúp tìm missing authorization checks trong source khi có rule/query phù hợp.

## 20. Burp Collaborator/OAST: phân biệt entitlement và ranh giới callback

**Burp Collaborator** hỗ trợ out-of-band checks qua tương tác DNS/HTTP hoặc kỹ thuật có liên quan. PortSwigger liệt kê **automatic và manual OAST** là tính năng Professional so với Community. Burp Scanner có thể dùng OAST làm evidence cho một số issue classes.

### 20.1. Khi nào có giá trị?

- Ứng dụng chấp nhận URL do user điều khiển và server thực hiện outbound request.
- Một số blind input handling mà response không trực tiếp cho biết execution.
- Callback đủ đặc thù để đối chiếu từng test attempt.

### 20.2. Phải được ủy quyền riêng

Không tự dùng public OAST server để nhận request chứa **token, hostnames nội bộ hoặc PII** nếu công ty chưa duyệt. Trong lab, ưu tiên **internal controlled callback sink** nếu yêu cầu data residency và network restrictions. Không xây test cố đọc metadata cloud hay file bí mật.

### 20.3. Kết quả âm tính không tự là an toàn

Không thấy Collaborator interaction có thể vì egress deny, DNS block, proxy lỗi, test path chưa reached, hoặc scanner không thực thi check. Ghi **INCONCLUSIVE/COVERAGE_GAP** nếu không có positive control.

### 20.4. Chọn theo license

| Product | Kết luận |
|---|---|
| Community | Không mặc định có full automatic/manual Collaborator capability |
| Professional | Docs so sánh liệt kê Collaborator hỗ trợ |
| DAST | OAST/scan behavior phụ thuộc scan config, deployment và policy |
| Burp AT | Không suy feature/endpoint từ Collaborator desktop |

## 21. BChecks: custom scan checks không phải “thêm license”

**BChecks** là định nghĩa custom check bằng ngôn ngữ BCheck, file thường có đuôi **.bcheck**; Burp Scanner có thể chạy chúng cùng built-in checks trong **Professional** hoặc **DAST** khi được cấu hình và product/version hỗ trợ.

### 21.1. Khi nào dùng BCheck?

- Kiểm một header/cookie misconfiguration đặc thù của tổ chức.
- Tìm response chứa marker **chỉ xuất hiện ở sandbox**, không phải PII thật.
- Bổ sung passive detector cho custom framework behavior.
- Viết check nhỏ có positive/negative fixtures và reviewer.

### 21.2. Phân loại passive và active

Một custom check **passive** có thể quan sát response đã có, trong khi **active** tạo request bổ sung để kiểm hành vi. PortSwigger documentation liệt kê các thuộc tính như **check type Active/Passive/Unspecified**, tần suất **per insertion point/per request/per host**. Không suy một BCheck tên “audit-helper” là passive.

### 21.3. Mẫu kế hoạch, không phải cú pháp BCheck

~~~yaml
# This is a review specification, NOT runnable .bcheck syntax.
customCheck:
  id: demo-missing-security-header
  intendedType: passive
  source: response-headers
  targetScope: isolated-staging-only
  assertion: "Response lacks an approved baseline header"
  allowedSideEffects: none
  positiveFixture: insecure-response-from-mock-server
  negativeFixture: compliant-response-from-mock-server
  author: appsec
  reviewedBy: service-owner
  resultFormat: burp-issue-with-redacted-evidence
~~~

**Không đem YAML này nhập vào BCheck editor.** Nó chỉ giúp team xác minh custom check sẽ làm gì trước khi viết bằng ngôn ngữ .bcheck theo docs.

### 21.4. Kiểm version và nguồn check

Một BCheck tải từ internet có thể cũ, không phù hợp syntax phiên bản hiện tại, false-positive nhiều hoặc gửi requests vượt scan scope nếu viết sai. Review source, test ở local lab, pin version, ghi license/author và bật theo policy. **Không đặt một extension/BCheck chưa review vào scan pool quét nhiều projects**.

## 22. BApp extensions, Montoya API và rủi ro supply chain

BApp Store có extensions do cộng đồng hoặc PortSwigger tạo; extensions có thể:

- Chỉnh requests/responses.
- Thêm tabs hoặc HTTP message analysis.
- Tích hợp các tools khác.
- Gửi requests bổ sung.
- Thêm scanner checks trong Professional/DAST.

**BApp không tự bảo đảm chính xác/an toàn**. PortSwigger có review BApp Store entries nhưng không bảo hành chúng phù hợp mọi ứng dụng; một số BApps đòi **Professional**, một số đòi version/API hoặc runtime tương thích.

### 22.1. Checklist trước khi cài BApp

- Tác giả, source code, license và last update?
- Có gửi dữ liệu/tokens ra domain ngoài?
- Có thực hiện HTTP requests hoặc auto-scan?
- Có đủ quyền/version/Pro-only API?
- Có dùng Jython/JRuby/Java/Montoya API cần runtime?
- Có ảnh hưởng memory/CPU và scan duration?
- Có khả năng sửa HTTP messages trước scanner?
- Có chạy cùng quyền với Burp process và có thể đọc project data?
- Có thể bật/tắt theo project, ghi logs và rollback?
- Có được AppSec/platform approval cho môi trường enterprise?

### 22.2. Không nhầm Burp desktop extension với enterprise DAST extension

Một extension chạy tốt trên Professional Desktop **không tự hoạt động như vậy trong Burp Suite DAST scanner container**. Kiểm tài liệu hỗ trợ extension deployment trong DAST, CI-driven scan config và target permissions. Nếu phụ thuộc GUI tương tác, có thể không phù hợp unattended scanning.

### 22.3. Extensions có thể làm evidence sai

Một extension thay Authorization header, thêm cookie hoặc tự rewrite response có thể khiến scanner quan sát khác target thật. Khi triage, ghi installed extensions/version và chạy **control scan không extension** nếu cần. Chỉ coi result reproducible khi request raw và environment được hiểu.

## 23. Burp Suite DAST: chọn giữa Cloud và self-hosted

Burp Suite DAST có cả **Cloud** và **self-hosted** deployments. Chọn mô hình theo dữ liệu, target network và vận hành.

| Tiêu chí | Cloud DAST | Self-hosted DAST |
|---|---|---|
| Vị trí control plane | Cloud service theo subscription | Server tổ chức triển khai |
| Scanning access tới private target | Cần connection/scanning connectivity được cấu hình | Có thể đặt scanner gần test network |
| Tài nguyên vận hành | Vendor quản trị phần nền tảng; vẫn cần policy | Tổ chức quản trị server, backups, upgrades, scanners |
| License/billing | Theo contract/plan hiện hành | License server instance/concurrent scans theo model |
| Data residency | Cần đối chiếu region/data transfer contract | Tự kiểm storage/logs/network theo policy |
| CI/CD | CI-driven workflow nếu được hỗ trợ theo deployment | CI-driven workflow gắn DAST server |
| RBAC/API users | Theo product/plan và org settings | Có theo DAST docs |
| Extensions/custom checks | Kiểm support từng deployment | Kiểm server/scanner compatibility |
| Môi trường không ra internet | Cần thiết kế connector/network phù hợp | Có thể phù hợp hơn nhưng activation/update cần kiểm |

**Không chọn Cloud chỉ vì muốn tránh cài server** nếu yêu cầu tuân thủ cấm upload raw traffic/PII. Ngược lại self-hosted đòi backup, availability, scanning pool, patching và lifecycle.

### 23.1. DAST Sites và Folders

Trong DAST, một **Site** đại diện web app/API mục tiêu; folders giúp phân nhóm và có **scan configuration inheritance**. Một cấu hình của folder có thể áp cho nhiều Sites: review blast radius trước khi bật active checks hoặc đổi request throttling.

### 23.2. Site configuration gồm những gì?

- Site type: web app hoặc API.
- Start URLs/definitions và deployment environment.
- Included/excluded URLs, schemes và redirect policy.
- Authentication: credentials/recorded login/API auth.
- Scan profile presets/custom.
- Scan schedule và notification.
- Scanning pool/network access.
- Authorization owner và destructive routes exclusions.
- Artifact retention và issue triage owner.

### 23.3. Khi thêm scan configuration mới

PortSwigger cảnh báo việc đổi scan configuration có thể làm **trend issue count/time estimates sai lệch**. Nếu muốn so cùng site với Deep vs Fast profile, ghi rõ scan profile và có thể tạo site entry test riêng theo docs, không trộn metrics không tương đồng.

## 24. DAST API users, GraphQL API và REST API

Burp Suite DAST có các API để tương tác với platform. Docs 2026 mô tả **GraphQL API** có phạm vi rộng và được khuyến nghị cho integrations mới, trong khi **REST API** hỗ trợ workflow/migration cụ thể.

### 24.1. Quyền API user

- Tạo **dedicated API user** với role/permissions tối thiểu.
- Cho phép thao tác cần dùng (xem Sites, start scan, đọc result) chứ không cấp admin tùy tiện.
- Lưu API key trong CI secret manager.
- Không in key qua logs hoặc dán vào file cấu hình project.
- Có rotation/revoke và audit.
- Kiểm API version/path từ docs của DAST instance.
- Không dùng desktop Professional license key làm DAST API key.

### 24.2. GraphQL endpoint minh họa

Tài liệu DAST 2026 mô tả GraphQL API public schema tại:

~~~text
POST https://[DAST-SERVER-URL]/graphql/v1
~~~

Dòng trên là **endpoint format minh họa**; không có actual hostname. Muốn dùng thật, cần xác minh schema, allowed operations và authorization trên instance, không tự dựng mutation từ tên thông thường.

### 24.3. Tại sao chọn GraphQL API không tự tạo scan?

Phải có DAST Site, authorization scope, scan config, user role, scanning resources và target reachability. API trả HTTP 200/accepted mutation nhưng scan có thể vẫn **queued, running, failed**. Cần poll/observe lifecycle và **report completed status**, không chỉ nhìn submit response.

### 24.4. DAST API GraphQL khác GraphQL target API

**/graphql/v1** quản lý Burp Suite DAST là **API của scanner platform**; **/graphql** ở một business application là **target** được quét. Không trộn credentials, scope hay permissions giữa hai lớp.

## 25. CI-driven scans: chỉ dùng khi có Burp Suite DAST server

PortSwigger ghi **CI-driven scans** cho DAST chạy **Burp Scanner trong Docker container của CI**, rồi gửi results về **DAST server**. Kết quả có thể được lưu/đọc dưới dạng **JUnit XML hoặc Burp XML** theo workflow và phiên bản.

### 25.1. Điều kiện tiên quyết

1. Có **Burp Suite DAST server** được cài/đăng ký với license hợp lệ.
2. Có **dedicated API user** với quyền **CI-driven scan initiator** tương ứng.
3. API key đặt trong CI secret store và available chỉ trong trusted job.
4. Runner hỗ trợ Docker/container theo docs, có tài nguyên và network access hợp lệ.
5. Target URL trỏ tới **ephemeral preview/isolated staging**, không production.
6. Có **config YAML theo schema vendor**, đặt start URLs, scope, scan configuration và site login.
7. Có restrictions cho outbound traffic/callbacks, tránh leaking.
8. Có policy xử lý scan failures, auth failures, report parse failures.
9. Có ownership của DAST server và scan quotas/concurrency.
10. Có artifact retention và cleanup theo project.

### 25.2. Kiến trúc

~~~mermaid
flowchart LR
    PR["Pull request build"] --> PRE["Isolated preview with fake data"]
    PR --> CI["CI runner with Docker"]
    CI --> SC["Burp Scanner CI-driven container"]
    SC --> PRE
    SC --> DAST["Licensed Burp Suite DAST server"]
    DAST --> ART["JUnit/Burp XML + issues"]
    ART --> GATE["Independent CI policy gate"]
    GATE --> FIX["Dev/AppSec triage"]
~~~

### 25.3. Đừng dùng Professional key giả lập DAST integration

Một Burp Suite Professional Desktop license **không tự cấp DAST server entitlement**. CI-driven Docker scan theo docs cần **Burp Suite DAST server/API key/config**, không chỉ cài Burp Suite Professional lên runner rồi tưởng có cùng API/orchestration.

### 25.4. Mẫu policy CI — không phải lệnh Docker native

~~~yaml
# This is a design illustration, NOT runnable Burp CI config.
job: burp-dast-ci-driven
prerequisites:
  serverLicense: VERIFIED
  apiUser: CI_SCANNER_ONLY
  target: PREVIEW_ONLY
  fixtures: SYNTHETIC
scan:
  configPath: security/burp-dast-sandbox.yml
  profile: FAST_APPROVED
  allowedHosts: [billing.example.test]
  timeoutMinutes: 20
  requireSuccessfulAuthentication: true
  requireExpectedRouteCoverage: true
outputs:
  - JUnitXml
  - BurpXml
  - RedactedEvidence
policy:
  ifNoReport: INCOMPLETE
  ifUnauthorizedRedirect: FAIL
  ifCoverageBelowThreshold: COVERAGE_GAP
  ifBlockingFinding: FAIL
  ifAllChecksPass: PASS_FOR_TESTED_SCOPE
~~~

**Không copy file này vào CI rồi xem nó là cú pháp Burp hợp lệ.** Để triển khai, lấy cấu hình chuẩn và container command **từ trang Integrating CI-driven scans đúng version**, điền secrets qua provider CI, review script bởi AppSec và test bằng sandbox. Tránh invent Docker image name hoặc hard-code API key.

### 25.5. CI/CD plugins legacy khác CI-driven

PortSwigger vẫn lưu docs cho một số **Jenkins/TeamCity plugins legacy**; chúng thường kích hoạt quét ở DAST environment, khác kiến trúc **Docker CI-driven scanner**. Đừng đọc docs cũ rồi suy CI job/scan container của bản mới có cùng options/permissions.

## 26. Scan reports, exports và triage permissions

Một scan có thể tạo nhiều alerts, nhưng **issue count không phải coverage**. Báo cáo nên gắn:

~~~text
product: Burp Suite Professional or Burp Suite DAST
version: exact client/scanner/server version
entitlement: verified at scan time
scanId: [record]
targetBuild: [SHA/image digest]
targetEnvironment: [isolated staging]
scanProfile: [version/config hash]
authContext: [viewer-A, etc.]
discovery: [route-method inventory matched]
execution: [requests sent with valid preconditions]
findings: [canonical issue IDs and evidence]
scanHealth: [complete/failed/partial]
dataHandling: [redacted, retention, ACL]
~~~

### 26.1. “Issue confidence” không tự thay triage

Burp issues có type, severity/confidence theo engine/report. Reviewer cần xem **request, response, evidence, reproduction, affected tenant/asset, control**. Một warning “possible vulnerability” không tự là exploit proof, một alert severity thấp có thể nghiêm trọng trong business context.

### 26.2. Khi cần issue suppression

Không xóa toàn bộ alert types chỉ vì một instance FP. Ghi **rule/check name, evidence, affected URL/method, scanner config** và scope của exception. Trong DAST platform, issue management rules có thể áp status/severity hàng loạt; cần có approval và audit vì chúng làm thay đổi dashboard/gate mà **không sửa ứng dụng**.

### 26.3. Những điều report không tự chứng minh

- Không có alert SQLi không đồng nghĩa JDBC đã parameterized.
- Không có alert BOLA không đồng nghĩa tenant A bị chặn đúng.
- 500 requests không đồng nghĩa 500 distinct endpoints.
- Có recorded login không chứng minh mọi request đều authenticated.
- DAST license active không đồng nghĩa API scanner đã import đúng schema.
- Burp XML export không đồng nghĩa CI policy gate đã đọc report mới nhất.

## 27. Quy trình xác minh tính năng trước khi đưa vào kế hoạch

Không xây bảng “product X supports feature Y” chỉ từ marketing. Sử dụng **các bước lặp lại được** sau.

### Bước 1 — Xác định sản phẩm

~~~text
Product:
  Community / Professional / Burp Suite DAST / Burp AT
Deployment:
  Desktop / Cloud / Self-hosted
Version:
  exact version and build date
Owner:
  approved license owner / platform administrator
~~~

### Bước 2 — Kiểm entitlement và activation

- **Community:** không có Professional/DAST scanning license; xác minh khả năng manual tools.
- **Professional:** ghi active subscription/key và edition trong desktop, không công khai key.
- **DAST self-hosted:** xem Settings → Licensing, server activation và concurrency theo model.
- **DAST Cloud:** kiểm subscription/plan/contract và quyền tổ chức.
- **Burp AT:** xác minh mua riêng, không suy từ DAST.
- **Extensions:** kiểm yêu cầu phiên bản và Pro-only API.

### Bước 3 — Kiểm cấu hình và user permissions

Chọn sandbox site được phép; xem scan launcher/site settings. Với DAST API, xác minh API user có quyền initiator và RBAC đúng. Với Professional, không nhầm license activated với browser proxy/OS trust đã cấu hình.

### Bước 4 — Smoke test an toàn

~~~text
Given: test app, GET /health, GET /me
1. Confirm initial response and build SHA.
2. Launch the intended scan mode with narrow scope.
3. Observe Burp task status and requests actually sent.
4. If auth required, verify /me identity during scan.
5. Confirm report generated and linked to same build.
6. Stop and clean up fixtures.
~~~

### Bước 5 — Ghi verdict

| Verdict | Điều kiện |
|---|---|
| VERIFIED | License, config, permission và smoke test đều đạt |
| LICENSED_NOT_CONFIGURED | Đã có quyền, thiếu scan profile/site/user |
| PARTIAL | Chạy nhưng thiếu role/API format/endpoint depth |
| NOT_ENTITLED | License/contract không cấp |
| NOT_SUPPORTED_IN_VERSION | Tài liệu cho biết bản đó chưa hỗ trợ |
| NOT_TESTED | Chưa thử, không kết luận |
| INCOMPLETE | Lỗi task, auth, network, report hoặc fixture |
| EXCLUDED_BY_POLICY | Không được phép quét, phải có alternative test |
| BLOCKED_BY_CAPACITY | Không đủ licensed/machine scan slots |

### 27.1. Hồ sơ capability một trường hợp

~~~yaml
# Internal evaluation record, NOT Burp API schema.
capabilityId: "DAST-CI-DRIVEN"
product: "Burp Suite DAST"
deployment: "self-hosted"
version: "RECORD_ACTUAL_VERSION"
license:
  active: "CHECK_IN_LICENSE_SETTINGS"
  scanConcurrency: "RECORD_CONTRACT_LIMIT"
permissions:
  apiUser: "CI_SCAN_INITIATOR_ROLE"
test:
  target: "https://billing.example.test"
  profile: "approved-fast-sandbox"
  expected: "scanner container runs, report reaches DAST server"
  observed: "RECORD_AFTER_TEST"
  scanId: "RECORD_ACTUAL_ID"
  sourceSha: "RECORD_SHA"
verdict: "NOT_TESTED"
reviewer: "platform-and-appsec"
reviewAgainOn:
  - "License renewal"
  - "Burp Scanner upgrade"
  - "CI runner change"
~~~

**Không giả giá trị thành VERIFIED trước khi quan sát thực**. Bản này tránh ghi license keys và test credentials.

## 28. Scorecard chức năng và license theo nhu cầu nhóm

Trước khi chấm điểm, chọn **hard gates**. Ví dụ:

- Chỉ dùng target có văn bản cho phép; có thể giới hạn scope/egress.
- Không gửi PII/secrets ra nền tảng không được duyệt.
- Scanner feature cần dùng **được cấp phép hợp lệ**.
- Có phương án auth/session, false positive review và báo cáo.
- CI phải nhận biết **scan failure/coverage gap**, không chỉ alert count.
- Active DAST phải có isolated test data, cleanup và impact controls.
- DAST workflow server/scan concurrency phù hợp quy mô mục tiêu.

**Không cộng điểm UI để bù một vi phạm license hoặc data privacy.**

### 28.1. Ví dụ thang điểm cho DAST stack

| Tiêu chí | Trọng số |
|---|---:|
| Function phù hợp với tác vụ và target protocols | 25% |
| Login/session/tenant coverage | 25% |
| Endpoint/parameter discovery và audit evidence | 20% |
| CI/CD, team roles và report governance | 15% |
| Safety, licensing và resource capacity | 15% |
| **Tổng** | **100%** |

Chấm 0–5 với bằng chứng:

- **0:** không hỗ trợ hoặc không licensed.
- **1:** manual workaround khó duy trì.
- **2:** partial, cần nhiều custom script.
- **3:** đa số tests đạt nhưng có known gaps.
- **4:** ổn định, có evidence và phù hợp vận hành.
- **5:** đáp ứng toàn bộ must-have cases trong PoC.

### 28.2. Ví dụ ba giải pháp giả định

| Tiêu chí | Trọng số | A: manual-heavy | B: Pro-focused | C: DAST fleet |
|---|---:|---:|---:|---:|
| Function/protocol | 25 | 2 | 4 | 4 |
| Auth/tenant coverage | 25 | 3 | 4 | 4 |
| Endpoint/evidence | 20 | 2 | 4 | 5 |
| CI/team reports | 15 | 1 | 2 | 5 |
| Safety/license/capacity | 15 | 5 | 4 | 4 |

~~~text
A = 25*2/5 + 25*3/5 + 20*2/5 + 15*1/5 + 15*5/5
  = 10 + 15 + 8 + 3 + 15 = 51/100

B = 25*4/5 + 25*4/5 + 20*4/5 + 15*2/5 + 15*4/5
  = 20 + 20 + 16 + 6 + 12 = 74/100

C = 25*4/5 + 25*4/5 + 20*5/5 + 15*5/5 + 15*4/5
  = 20 + 20 + 20 + 15 + 12 = 87/100
~~~

Đây là **số giả**, không phải đánh giá sản phẩm hoặc giá license thật. Với một team chỉ cần manual review 1–2 endpoints, giải pháp A có thể tối ưu chi phí dù điểm thấp; team có 200 sites và nightly pipelines có thể cần C. Nếu C không đáp ứng hard gate data residency, không chọn C dù 87.

### 28.3. Không chấm Community là “kém” cho nhiệm vụ thủ công

Nếu mục tiêu là kiểm một cookie và xác minh một request trong lab, Community **đủ chức năng**. Không đánh 0 cho Community chỉ vì không có Enterprise CI; hãy tạo scorecard theo **công việc cần làm**, không đòi mọi sản phẩm đạt tiêu chí ngoài phạm vi.

### 28.4. Licensing total cost không chỉ là giá mua

Chi phí vận hành gồm:

- Professional subscriptions theo nhân sự được cấp phép.
- DAST subscription/server instances/concurrency theo contract.
- Scanning machine CPU/RAM/storage và network costs.
- API auth/test identity/secret rotation.
- App fixture provisioning và cleanup.
- Custom BChecks/BApps maintenance.
- Số giờ triage FP và update scanner rules.
- CI runner/scan duration và scheduling.
- Data retention/ACL/audit, backup và disaster recovery.
- Cost của manual security testing còn phải làm vì business logic.

Không ghi giá cụ thể nếu chưa có quotation/contract hiện hành.

## 29. Đo endpoint coverage theo bốn mức

Không thể nói “scan 100% API” chỉ từ một danh sách URL dài.

~~~mermaid
flowchart LR
    I["Inventory từ OpenAPI/route map"] --> D["Discovered / imported"]
    D --> E["Exercised with valid request"]
    E --> V["Validated with security oracle"]
    V --> R["Coverage report + gaps"]
~~~

### 29.1. Định nghĩa

1. **INVENTORIED:** một route-method/GraphQL operation được đưa vào phạm vi với contract rõ.
2. **DISCOVERED/IMPORTED:** Burp nhận ra từ crawl, API schema hoặc captured traffic.
3. **EXERCISED:** request đã gửi tới đúng handler với method, identity và preconditions hợp lệ.
4. **VALIDATED:** đã có assertion về security behavior, response, ownership và side effect theo test plan.

~~~text
DiscoveryCoverage =
  discovered in-scope route-method operations / inventoried operations

MethodExecutionCoverage =
  validly exercised in-scope route-method operations / inventoried operations

ScenarioValidationCoverage =
  validated risk-based security scenarios / required scenarios
~~~

Tất cả mẫu số lấy từ một **inventory versioned**. Với GraphQL, đếm operations/fields; WebSocket, đếm message actions; async jobs, đếm state transitions nếu là yêu cầu.

### 29.2. Ví dụ định lượng

Giả sử API staging có **12 operations**:

~~~text
Inventoried operations: 12
Burp imported/discovered: 10       -> 83.3%
Actually exercised with valid auth/body: 8 -> 66.7%
Operations with security oracles: 5 -> 41.7%
~~~

Những tỷ lệ này là **số giả**. Không suy 41,7% operations được validate nghĩa là “41,7% vulnerabilities được phát hiện”. Một operation có thể cần nhiều scenarios; đánh giá riêng positive/negative cases.

### 29.3. Ma trận method/role

| Operation | Anonymous | Viewer-A own | Viewer-A other tenant | Editor-A own | Admin-A |
|---|---|---|---|---|---|
| GET /catalog | Allowed | Allowed | N/A | Allowed | Allowed |
| GET /invoices/{id} | Denied | Allowed | Denied | Allowed | Theo policy |
| PATCH /invoices/{id} | Denied | Denied | Denied | Allowed | Theo policy |
| DELETE /invoices/{id} | Denied | Denied | Denied | Theo policy | Allowed |
| POST /exports | Denied | Theo policy | N/A | Allowed | Allowed |

**Những ô “theo policy” phải được điền bởi product owner**, không tự đoán security outcome. Burp Scanner không thể tự suy mọi object ownership requirement, do đó cần API integration tests.

### 29.4. Loại trừ không đồng nghĩa bao phủ

Nếu DELETE /invoices/{id} không được quét vì nguy cơ side effects, ghi **EXCLUDED_BY_POLICY** và test thay thế ở isolated fixture/integration suite. Không âm thầm xóa khỏi mẫu số hệ thống để tăng coverage.

## 30. False positives, false negatives và khi nào scanner “im lặng”

| Triệu chứng | Khả năng | Quyết định |
|---|---|---|
| Scanner báo SQLi vì response có chữ SQL trong tutorial | Textual false positive | Kiểm source của response |
| Scanner báo cookie flag trên response không phải auth cookie | Context-dependent | Review cookie semantics |
| Scanner không thấy private routes | Login failed hoặc role thấp | AUTH_COVERAGE_GAP |
| API import nhiều nhưng 400/415 | Thiếu schema-compatible request | REQUEST_COVERAGE_GAP |
| DAST không thấy GraphQL mutations | Import/field/role gap | Protocol-aware test bổ sung |
| App trả 429 | Request rate quá cao | Điều chỉnh/throttle, không brute-force |
| Scan hết thời gian | Budget không đủ hoặc site lớn | INCOMPLETE/PARTIAL |
| Pro extension lỗi nhưng core Scanner chạy | Incompatible BApp/API | Disable/test extension |
| DAST API user thiếu quyền | RBAC | PERMISSION_GAP, không NOT_LICENSED |
| DAST slots đầy | Concurrency/capacity | QUEUED/BLOCKED_BY_CAPACITY |
| Collaborator không có callback | Egress/policy/path/engine | INCONCLUSIVE |
| 0 alerts trong Community | Không có Burp Scanner automated audit | NOT_TESTED_BY_TOOL |
| 0 alerts trong Professional nhưng auth 401 | Private APIs chưa được kiểm | AUTH_INCOMPLETE |
| DAST server key expired | License unavailable | TOOL_UNAVAILABLE |
| Same alert nhiều URLs với một root cause | Duplicates | Canonical triage |
| Status 403 nhưng DB đã đổi | Side effects thiếu oracle | Test integration/state |
| Header từ proxy khác với direct app | Ingress behavior | Chọn đúng boundary |
| Findings giảm sau đổi Deep→Fast | Scan profile giảm coverage | Không kết luận code tốt hơn |

### 30.1. Cách xác minh một finding

1. Đúng **target build**, run ID, version, login context?
2. Issue type/check và confidence nói gì?
3. Response/request evidence có phải runtime thực không?
4. Có reproducible trên **isolated staging** bằng Repeater?
5. Có side effects hoặc sensitive data exposure được xác minh?
6. Có guard/mitigation làm giảm impact?
7. Code/SAST Semgrep/CodeQL có path/trace liên quan không?
8. Có false positive do WAF, test data hoặc API parser không?
9. Sửa code/config nào giải quyết root cause?
10. Retest cả manual DAST và security regressions.

### 30.2. Xử lý false positive có scope hẹp

Không xóa cả vulnerability category vì một case FP. Ghi issue fingerprint/path/check, affected method/role, scanner version, code evidence, reviewer và lý do. Nếu dùng issue management rules trong DAST, kiểm tác động đến Sites khác và review định kỳ.

### 30.3. 0 issue khác 0 vulnerability

Một scan hoàn thành với 0 issue chỉ cho biết **không có checks đang bật phát hiện issue trong những requests đã được xử lý**. Nó không chứng minh:

- Mọi endpoint đã được khám phá.
- API bearer/SSO sessions hợp lệ.
- Scanner biết business permissions.
- Rate limits không chặn test probes.
- DAST version hỗ trợ mọi protocol.
- SAST đã rà soát code.
- Extension không sửa request làm sai outcome.

## 31. Phân biệt lỗi license, quyền, cấu hình và scan target

~~~mermaid
flowchart TD
    A["Tính năng không chạy"] --> B{"Product/edition đúng?"}
    B -- "No" --> E["NOT_ENTITLED or NOT_SUPPORTED"]
    B -- "Yes" --> C{"License active/capacity available?"}
    C -- "No" --> L["LICENSE / CAPACITY GAP"]
    C -- "Yes" --> D{"API user/UI permissions?"}
    D -- "No" --> P["PERMISSION GAP"]
    D -- "Yes" --> F{"Config, network, auth, target READY?"}
    F -- "No" --> G["CONFIG/ENV/AUTH GAP"]
    F -- "Yes" --> S{"Task complete + evidence?"}
    S -- "No" --> I["INCOMPLETE"]
    S -- "Yes" --> V["VERIFIED for test scope"]
~~~

### 31.1. Checklist chẩn đoán theo thứ tự

1. Kiểm product name chính xác, đừng nhầm Professional và DAST.
2. Kiểm version/build và docs matching.
3. Kiểm active license key/contract, không lộ key.
4. Kiểm concurrency/worker capacity nếu DAST.
5. Kiểm user roles/API key permissions.
6. Kiểm scan configuration actually assigned to Site.
7. Kiểm DNS, network routing, certificate trust và scope.
8. Kiểm target health, expected SHA và fake fixtures.
9. Kiểm login/recorded sequence/API auth và positive controls.
10. Kiểm job queued/running/failed/completed, report output.
11. Kiểm content/rule scope; có active checks được phép?
12. Chỉ sau đó mới chấm detector/capability.

### 31.2. Tránh chẩn đoán nhầm license từ lỗi CI

Nếu Burp Suite DAST API trả 403 khi CI user cố tạo scan, đó có thể là **role permission**; cần đối chiếu Licensing UI/admin. Không kết luận giấy phép không có chức năng chỉ từ HTTP status.

### 31.3. Tránh chẩn đoán nhầm permission từ license expired

Nếu contract hết hạn khiến scan initiation bị từ chối, cấp admin role rộng hơn cho user CI không giải quyết vấn đề, còn làm tăng blast radius. Nhờ license administrator giải quyết trước.

## 32. Upgrade/version drift: khi một check thay đổi theo release

Bản Burp mới có thể:

- Thêm scan checks hoặc BCheck syntax/new issues.
- Hỗ trợ thêm một schema version hoặc API construct.
- Thay scanner crawl strategy/browser engine.
- Cải thiện/cập nhật recorded login và session status checker.
- Thay đổi report format/GraphQL API schema.
- Thay scan resource UI, licensing model hoặc concurrency behavior.
- Ngừng hỗ trợ API cũ/CI plugin legacy.
- Làm một BApp/extension cũ không tương thích.
- Thay severity/confidence của một finding.
- Thay default preset hoặc timeout.

### 32.1. Trước nâng cấp

~~~text
Record:
  Community/Professional/DAST/AT product
  versions and deployment model
  active license status, concurrency model
  scanner profile IDs, scope, login sequences
  enabled custom checks/BApps and versions
  baseline API inventory and valid request coverage
  representative positive/negative test fixtures
  report schema and CI parser behavior
  scan failure rates, request budget, issues and triage
~~~

### 32.2. Sau nâng cấp

1. Xác nhận license/entitlement vẫn hoạt động.
2. Thử sandbox scan ngắn, không production.
3. Replay recorded login, xem status checker.
4. So route-method coverage với baseline.
5. Kiểm custom extensions/BChecks tương thích.
6. Kiểm DAST API/CI-driven flow gửi report và trả đúng statuses.
7. Đối chiếu detection trên fixture có known weakness.
8. Review changes về scan config/preset/engine.
9. Chạy lại CI parser/security policy gate.
10. Cập nhật documents và exception review triggers.

**Một alert mới do scanner update không nhất thiết là code regression**, nhưng cũng không được đánh FP chỉ vì source chưa đổi. Phải review evidence.

## 33. Case study: chọn Burp cho nhóm DevSecOps đa môi trường

### 33.1. Bối cảnh

Một team giả có:

~~~text
Product: Billing Portal
Backend: Java/Spring REST API
Frontend: TypeScript SPA
Identity: OIDC test realm + API bearer token
Data: PostgreSQL test DB
Tenants: A and B, test invoices A1/B1
Environments:
  local dev, ephemeral PR preview, nightly staging
Scanners already used:
  Semgrep, CodeQL, OWASP ZAP
Available Burp entitlements:
  5 Community users
  2 Professional seats
  1 self-hosted Burp Suite DAST server
  Burp AT: NOT_PURCHASED
Required outputs:
  PR feedback, nightly API DAST, A/B authorization evidence,
  security findings with correct build SHA and restricted artifacts
~~~

Đây là dữ liệu **giả định**. Team thật phải kiểm seats, instance, concurrent scans, data policy và scan budget qua license admin.

### 33.2. Chọn chức năng theo mục tiêu

| Nhu cầu | Lựa chọn | Vì sao |
|---|---|---|
| Developer hiểu login HTTP headers | Community Proxy | Manual inspection đủ |
| AppSec xác minh một JWT/session issue | Professional Repeater | Reproduce và compare bằng test identities |
| Analyst thử sáu boundary values | Intruder theo edition/giới hạn | Manual tests, không scan toàn site |
| Quét SPA staging định kỳ | Burp Suite DAST site/schedule | Có server, browser crawl và quản lý nhiều scans |
| Quét PR preview qua CI | DAST CI-driven scan | Server/license/API user đã xác minh |
| Xem dataflow Java/JS | Semgrep + CodeQL | SAST |
| Kiểm A→B invoice access | API security tests + Repeater | Business authorization oracle |
| Đối chiếu HTTP passive findings | ZAP/Burp Scanner được phép | DAST complementary evidence |
| Chạy agentic autonomous test | Không dùng Burp AT | Chưa mua license riêng |

### 33.3. Giai đoạn A: xác minh tính năng

1. Community dùng Proxy/Repeater trên **billing.example.test**.
2. Professional ghi version/license active và chạy **Crawl only** với narrow scope.
3. DAST admin xác minh active license, concurrency, API user role, scanning pool.
4. CI thử trigger DAST trên preview URL; report đúng JUnit/Burp XML theo docs.
5. Authentication smoke xác nhận đúng session A/B; không dùng admin cho mọi test.
6. OpenAPI 3.1 import kiểm route-methods, parameters, required bodies.
7. BChecks chỉ bật nếu đã code review và supported.
8. Burp AT vẫn ghi **NOT_ENTITLED**.
9. Từng phép thử lưu scan ID, scan config, SHA và reviewer.

### 33.4. Giai đoạn B: đo coverage

Giả sử inventory có 12 REST operations, kết quả giả:

~~~text
12 operations in approved inventory
10 discovered/imported
 8 exercised under valid test credentials
 5 validated against security expectations
 2 deliberately excluded by policy due to destructive side effects
~~~

- Discovered = **10/12 = 83,3%**.
- Exercised = **8/12 = 66,7%**.
- Operations có ít nhất một oracle = **5/12 = 41,7%**.
- Hai operations excluded không tự được xem là tested; cần alternative approved tests.

**Không so các tỷ lệ này với TP/FP/FN.** Chúng đo coverage, không đo detector recall.

### 33.5. Giai đoạn C: triage tìm được vấn đề

Giả sử Professional báo một cookie thiếu Secure ở local direct backend; DAST staging qua gateway thấy Secure. Kết luận không phải “một scanner sai”, mà cần xác định **deployment boundary** và cookie của target. Nếu production ingress sửa flags nhưng direct service không, đó có thể là kiểm soát bù; ghi edge config, trust và security test.

Giả sử CodeQL báo SSRF source→URL sink còn Burp OAST không thấy callback. Có thể do outbound egress deny; không tự gán CodeQL false positive. Kiểm app code, network control và internal test sink.

Giả sử integration test A→B invoice đọc lộ B_ONLY_TEST trong khi Burp không báo. Đây là **business authorization finding** cần chặn release theo policy; SonarQube/SAST/DAST alerts không thay quyền kiểm này.

### 33.6. Giai đoạn D: quyết định triển khai

~~~text
Community:
  Manual Proxy/Repeater for developers, restricted test sessions

Professional:
  AppSec exploratory crawl-and-audit, selected-item verification,
  dedicated scanner projects and evidence review

Burp Suite DAST:
  Nightly staging scan, approved CI-driven PR scan,
  narrow scan config, separate roles and authentication,
  license/concurrency monitoring, report retention

Burp AT:
  Not licensed, not included in required pipeline

Other:
  Semgrep and CodeQL for SAST
  ZAP as supplemental/baseline DAST where approved
  API integration tests for BOLA and business-state permissions
~~~

Tổ hợp minh họa này **không phải khuyến nghị mua sắm mặc định**. Nếu chỉ có hai manual endpoints hoặc yêu cầu dữ liệu không cho phép DAST cloud, lựa chọn khác có thể phù hợp. Tính năng phải được chứng minh bằng license và PoC, không qua tên sản phẩm.

## 34. Ma trận 40 ca kiểm thử product/edition/license và chức năng

Bộ test dùng **test accounts, fake data và sandbox target**. Không chủ ý vô hiệu hóa production license, thay quyền admin thật hoặc quét công cộng.

| ID | Tình huống thử | Kết quả/điểm cần xác minh |
|---|---|---|
| L01 | Community mở Proxy | Bắt HTTP request lab thành công |
| L02 | Community dùng Repeater | Reissue 1 request hợp lệ |
| L03 | Community dùng Intruder demo | Giới hạn được ghi nhận, không gọi full |
| L04 | Community thử automated Burp Scanner | NOT_ENTITLED |
| L05 | Professional license active | Đúng product/version và New scan available |
| L06 | Professional Crawl only | Discovered routes, không gọi audit |
| L07 | Professional Crawl and audit | Tasks hoàn tất, scope và findings |
| L08 | Professional Audit selected items | Chỉ requests chọn được audit |
| L09 | Professional Live passive crawl | Site map cập nhật, không gọi active audit |
| L10 | Professional Live audit | Scan checks và side effects được kiểm |
| L11 | Professional Intruder full | Feature/license được xác minh |
| L12 | Professional Burp Collaborator | OAST feature có và egress được phép |
| L13 | Community cài Pro-only BApp | Ghi requirement/version, không giả support |
| L14 | Pro custom BCheck passive | Check runs trên controlled response |
| L15 | Pro custom BCheck active | Chỉ chạy sau approval và request limits |
| L16 | DAST Cloud subscription | Entitlement và deployment verified |
| L17 | DAST self-hosted active license | Server instance entitlement verified |
| L18 | DAST scanning machine thứ hai | Kiểm có license server riêng hay không |
| L19 | DAST server thứ hai | Cần license riêng theo self-hosted docs |
| L20 | DAST concurrency đã đầy | QUEUED/BLOCKED_BY_CAPACITY |
| L21 | API user thiếu scan permission | PERMISSION_GAP, không suy NOT_LICENSED |
| L22 | CI-driven scan không có DAST server | BLOCKED_BY_PREREQUISITE |
| L23 | CI Docker scanner không có network tới preview | NETWORK_GAP/INCOMPLETE |
| L24 | CI-driven scan trả JUnit XML | Report thuộc đúng run/SHA, parsed |
| L25 | Legacy Jenkins plugin cấu hình theo docs cũ | Version/API compatibility phải xác minh |
| L26 | Burp AT không được mua | NOT_ENTITLED, không suy DAST có |
| A01 | Simple username/password login | Scanner vào đúng test user |
| A02 | Recorded SSO login | Status checker xác minh /me |
| A03 | Session expired giữa scan | Re-auth hoặc AUTH_INCOMPLETE |
| A04 | Recorded login chạy qua IdP khác scope | Chỉ approved login flow; không audit IdP |
| A05 | 2 roles dùng chung cookie jar | Invalid authorization evidence |
| A06 | API OAuth client credentials dynamic token | Scope/audience/refresh đúng |
| A07 | API definition OpenAPI 3.1 | Imported/exercised riêng |
| A08 | OpenAPI 3.2 construct mới | PARTIAL nếu parser bỏ field |
| A09 | GraphQL một URL nhiều operations | Denominator operations/fields |
| A10 | SOAP WSDL definition | Đúng operation/body semantics |
| A11 | SPA fragment routing | Browser config và API traffic observed |
| A12 | POST mutation bị exclude vì side effect | EXCLUDED_BY_POLICY, test thay thế |
| A13 | Active audit phát sinh 429 | Request throttle/stop theo policy |
| A14 | Scan 0 alerts nhưng toàn 401 | AUTH_COVERAGE_GAP |

### 34.1. Cách ghi kết quả từng ca

~~~yaml
# Test record, not native Burp XML/GraphQL format.
testCaseId: L07
product: "Burp Suite Professional"
version: "RECORD_ACTUAL"
licenseState: "ACTIVE_VERIFIED"
target: "https://billing.example.test"
scanType: "Crawl and audit"
scope: "/api/v1/catalog"
expected: "Only scoped requests, scan ends with report"
observed: "RECORD_AFTER_RUN"
status: "NOT_TESTED"
evidence: "restricted-evidence-ref"
owner: "appsec"
~~~

### 34.2. Trường hợp ngoài scope và thiếu entitlement

- **NOT_ENTITLED:** không được cấp feature theo license.
- **EXCLUDED_BY_POLICY:** có chức năng nhưng không được phép chạy trên target.
- **INCOMPLETE:** có chức năng nhưng scan gặp lỗi hạ tầng/auth.
- **PARTIAL:** chức năng chạy nhưng chỉ bao phủ subset formats/roles.
- **NOT_TESTED:** chưa thử, không có verdict.
- **VERIFIED:** mọi điều kiện có bằng chứng đạt.

Không đưa NOT_ENTITLED/EXCLUDED/INCOMPLETE vào nhóm “no vulnerabilities found”.

## 35. Bài tập tình huống có đáp án

### Bài 1 — Community có đủ để tìm SQLi tự động?

**Tình huống:** Nhóm có Community và muốn chạy Burp Scanner crawl-and-audit trên 100 URLs.

**Đáp án:** Community không có Burp Scanner automated scan. Có thể dùng Proxy/Repeater kiểm thủ công các requests được phép, hoặc dùng ZAP trong sandbox theo policy; muốn Burp Scanner cần Professional hoặc Burp Suite DAST với license phù hợp.

### Bài 2 — Nút Repeater có nghĩa Professional?

**Tình huống:** Developer thấy Repeater trên desktop và khẳng định đã mua Professional.

**Đáp án:** Repeater thuộc core manual toolkit của Community. Cần xem product edition và Professional license activated, không xác minh qua một nút chung.

### Bài 3 — Professional có giúp tự động scan CI hàng trăm services?

**Tình huống:** Có một Professional seat và muốn dùng CI-driven DAST Docker integration của PortSwigger.

**Đáp án:** CI-driven scan workflow trong docs đòi **Burp Suite DAST server và API user/license**. Professional có scanner desktop nhưng không đồng nghĩa server entitlement. Cần lựa chọn DAST hoặc giải pháp CI khác có quyền.

### Bài 4 — Có DAST nhưng không có Burp AT

**Tình huống:** Quản lý muốn bật agentic test vì đã mua DAST.

**Đáp án:** Burp AT được mua riêng, hiện có Cloud-only theo docs. Ghi NOT_ENTITLED trừ khi contract thực cho quyền; không tự kích hoạt.

### Bài 5 — Một BApp tên Scanner cài được trong Community

**Tình huống:** Nhóm nói BApp đó là Burp Scanner.

**Đáp án:** Không. Extension không cấp core Burp Scanner license; phải đọc chức năng thật, requests nó tạo, version/API/Pro-only requirements và test riêng.

### Bài 6 — Intruder demo và 20 tài khoản giả

**Tình huống:** QA muốn dùng Intruder demo kiểm password strength bằng 20 tài khoản test.

**Đáp án:** Không biến nó thành brute-force. Với auth security, dùng unit/integration tests và một số lượng nhỏ test cases đã được cấp quyền; Intruder demo không phải automated DAST scanner và có giới hạn.

### Bài 7 — Crawler không thấy /admin

**Tình huống:** Burp Professional crawl chỉ có /login và /catalog.

**Đáp án:** Kiểm site scope, user role, recorded login và browser navigation. Nếu admin không thuộc role, không tự nói admin đã kiểm. Đo coverage theo route inventory.

### Bài 8 — Audit selected items không nhận login

**Tình huống:** Tester chọn một request protected nhưng không thấy lựa chọn application login trong scan.

**Đáp án:** Audit selected items không crawl, do đó không thiết lập application login như full crawl scan. Phải kiểm request/session hợp lệ hoặc dùng crawl-and-audit với login configured.

### Bài 9 — Live audit “chạy nền” nên vô hại?

**Tình huống:** Reviewer bật live audit trên toàn bộ Repeater traffic của staging.

**Đáp án:** Live audit có thể gửi active checks; cần giới hạn scope, tools, request throttling và exclusions. Chữ live không có nghĩa passive.

### Bài 10 — API-only import 50 routes nhưng 401

**Tình huống:** Burp report có 50 imported operations nhưng 47 bị từ chối auth.

**Đáp án:** Discovery ≠ execution ≠ validated. Sửa API auth/requests, kiểm /me identity và positive controls trước khi tính protected coverage.

### Bài 11 — GraphQL một URL đã crawl

**Tình huống:** /graphql hiện trong site map, báo 100% API.

**Đáp án:** Sai denominator. Phải đo query/mutation/field/resolver operations và role/tenant scenarios.

### Bài 12 — OpenAPI 3.2 schema không parse một property

**Tình huống:** Docs mới chỉ hỗ trợ tạm một số constructs 3.2.

**Đáp án:** Ghi PARTIAL/SCHEMA_GAP, dùng spec tương thích hoặc integration tests, không xóa operation khỏi inventory để lấy 100% score.

### Bài 13 — Recorded login qua bên thứ ba

**Tình huống:** SSO flow redirect tới một test IdP domain ngoài target scope.

**Đáp án:** Burp có thể follow trong **login sequence** theo docs, nhưng không tự audit domain ấy; phải có authorization và routing rules. Nếu redirect tới production IdP ngoài policy, dừng và sửa test realm.

### Bài 14 — MFA không tự động

**Tình huống:** Login bằng CAPTCHA chỉ thực hiện được thủ công.

**Đáp án:** Không bypass protection production. Dùng test realm/provider, manual-assisted flow hoặc API contract tests được cấp quyền; ghi limitation auth automation.

### Bài 15 — Collaborator không có callback

**Tình huống:** Scanner thử một candidate SSRF trong lab và không thấy OAST event.

**Đáp án:** Có thể do network egress deny hoặc path không reached. Dùng internal sink và positive/negative controls, không tuyên bố absence of SSRF chỉ vì không có callback.

### Bài 16 — DAST concurrency đầy

**Tình huống:** Một API user tạo scan nhưng job nằm QUEUED.

**Đáp án:** Kiểm licensed concurrent scans, scanning machine limits và scheduling. Không đánh là “scanner không hỗ trợ API”, cũng không tăng scan threads bừa.

### Bài 17 — DAST server thứ hai không activation

**Tình huống:** Team clone một instance self-hosted để staging nhưng license không hợp lệ.

**Đáp án:** Docs nêu mỗi DAST server instance cần license riêng; scanning machines không cần license riêng. Phối hợp vendor/license admin theo contract; không sao chép key trái phép.

### Bài 18 — License active nhưng không có start scan button

**Tình huống:** DAST account của developer chỉ có quyền xem Sites.

**Đáp án:** Kiểm RBAC/API user permissions. Phân loại PERMISSION_GAP, không tự kết luận NOT_LICENSED.

### Bài 19 — JUnit report có 0 failures nhưng scanner login lỗi

**Tình huống:** CI cho PASS do JUnit XML không có failure, trong khi all private APIs trả 401.

**Đáp án:** Quality gate phải kiểm scan health, auth pre-scan, route-method coverage và result age/SHA. Nếu chưa quét private handlers, AUTH_INCOMPLETE.

### Bài 20 — BCheck tự tạo active requests

**Tình huống:** Team thêm custom check nhưng mô tả "passive" chưa được xác minh.

**Đáp án:** Review .bcheck source/declared type và test traffic; active checks cần permission, limits và fixtures. Không bật BCheck chưa review trên DAST fleet.

### Bài 21 — Proxy capture khác production

**Tình huống:** Local backend không có Secure cookie, production gateway thêm flag.

**Đáp án:** Chọn boundary test đúng; kiểm real ingress response, edge controls và risk. Không gán finding FP chỉ vì app trực tiếp khác gateway.

### Bài 22 — Số findings tăng sau nâng scanner

**Tình huống:** Code không đổi, Burp release mới thêm 10 issues.

**Đáp án:** Ghi scanner/check/profile update, review từng issue và test reproduction. Không tự gọi false positive hay regression khi chưa có evidence.

### Bài 23 — DAST GraphQL API trả HTTP 200

**Tình huống:** CI gửi start-scan GraphQL mutation đến DAST; HTTP response 200.

**Đáp án:** Cần xem GraphQL data/errors, scan ID/lifecycle, task completed và report result. HTTP 200 không chứng minh scan xong.

### Bài 24 — Test BOLA bằng một admin account

**Tình huống:** Scanner được login admin, mọi invoice trả 200, không có alerts.

**Đáp án:** Không chứng minh viewer A không đọc invoice B. Dùng A/B identities và fixture ownership, integration assertions/Repeater.

### Bài 25 — Một target ngoài scope xuất hiện qua redirect

**Tình huống:** Scanner follow redirect tới partner API bên ngoài.

**Đáp án:** Stop/report scope violation, review redirect and network allowlist. Product license không tạo authorization với partner.

### Bài 26 — Team chỉ có Community nhưng deadline rất gần

**Tình huống:** Cần đánh giá nhanh CORS và session cookie trên hai endpoints test.

**Đáp án:** Community Proxy + Repeater đủ cho những assertions thủ công này. Không nhất thiết mua Professional/DAST nếu phạm vi hẹp và không cần automated scanner; tiếp tục dùng existing ZAP/SAST theo policy.

## 36. Câu hỏi tự đánh giá

**Câu 1.** Sự khác biệt chính giữa Community và Professional trong tự động DAST?

**Đáp án:** Professional có Burp Scanner automated crawl/audit; Community là manual toolkit cơ bản, không có full scanner.

**Câu 2.** Professional có tự cấp Burp Suite DAST server license?

**Đáp án:** Không. Đây là entitlement/workflow riêng.

**Câu 3.** Burp AT được cấp kèm DAST mặc định không?

**Đáp án:** Không; PortSwigger mô tả Burp AT được mua riêng và hiện Cloud-only.

**Câu 4.** Repeater làm gì?

**Đáp án:** Tái gửi/chỉnh request thủ công; không khám phá toàn web app.

**Câu 5.** Community Intruder có tương đương full Professional Intruder?

**Đáp án:** Không. Community có demo/giới hạn.

**Câu 6.** Hai pha chính của Burp Scanner?

**Đáp án:** Crawl để khám phá ứng dụng và Audit để kiểm issues.

**Câu 7.** Crawl-only có tương đương passive security audit không?

**Đáp án:** Không. Crawl gửi requests, khám phá content; không tự chạy toàn bộ audit checks.

**Câu 8.** Live audit có là passive chỉ vì chạy nền?

**Đáp án:** Không; nó có thể gửi active checks theo scan config.

**Câu 9.** Tại sao Audit selected items không cấu hình application login như full crawl?

**Đáp án:** Nó không có pha crawl dùng application logins; cần selected request/session hợp lệ.

**Câu 10.** API-only scanning có được trên Community không?

**Đáp án:** Không có native automated Burp Scanner ở Community; Professional/DAST hỗ trợ API-only theo docs.

**Câu 11.** OpenAPI 3.2 được xem là hỗ trợ hoàn toàn?

**Đáp án:** Tài liệu 2026 gọi support provisional; cần kiểm những constructs dùng trong app.

**Câu 12.** GraphQL một URL có nghĩa một operation?

**Đáp án:** Không. Một URL có nhiều queries/mutations/fields, phải đo theo operations và roles.

**Câu 13.** Recorded login có lợi ích gì?

**Đáp án:** Tự replay nhiều bước/SSO và status checking, giúp scanner giữ authenticated coverage.

**Câu 14.** Scan login 401 cả thời gian có kết luận no vulnerabilities?

**Đáp án:** Không. AUTH_INCOMPLETE/COVERAGE_GAP.

**Câu 15.** Collaborator dùng cho loại evidence nào?

**Đáp án:** OAST/out-of-band interactions của một số vulnerabilities, theo scope được cấp phép.

**Câu 16.** BApp cài được là đã mua scanner license?

**Đáp án:** Không. Extension không nâng edition/entitlement.

**Câu 17.** Custom BChecks chạy khi nào?

**Đáp án:** Burp Scanner trong Professional/DAST khi check được enabled/supported; kiểm Active/Passive và scan profile.

**Câu 18.** DAST self-hosted cần license cho mỗi scanning machine không?

**Đáp án:** Docs nói scanning machines gắn DAST server không cần license riêng; mỗi server instance cần license riêng.

**Câu 19.** DAST effective concurrent scans phụ thuộc gì?

**Đáp án:** Licensed concurrency, scanning machine limits/resources, scheduler và operating policy.

**Câu 20.** CI-driven scans theo docs cần gì?

**Đáp án:** Burp Suite DAST server, API user/key, Docker-capable CI runner, config YAML, target connectivity và scan safety.

**Câu 21.** GraphQL API của DAST khác /graphql của application ra sao?

**Đáp án:** Một API quản lý scanner platform; một là target business API. Không trộn credentials/roles.

**Câu 22.** Có scan JUnit report là PASS chưa?

**Đáp án:** Chưa; cần scan completion, đúng SHA, auth coverage, policy và findings.

**Câu 23.** NOT_ENTITLED khác INCOMPLETE thế nào?

**Đáp án:** Không licensed là thiếu quyền theo contract; incomplete là không đủ evidence do lỗi tool/target/config.

**Câu 24.** 0 scanner alerts có đảm bảo BOLA không?

**Đáp án:** Không. Cần A/B object-owner security oracles.

**Câu 25.** Kịch bản nào nên dùng Community thay vì DAST?

**Đáp án:** Một số phép kiểm manual nhỏ như header/cookie/one-request validation, nếu scope và yêu cầu không đòi automation.

**Câu 26.** Cách cuối cùng để công nhận một tính năng VERIFIED?

**Đáp án:** Đúng product/version, license, permission, config và một smoke test trên target được phép có evidence.

## 37. Checklist chọn chức năng Burp theo phiên bản và license

### A. Product, version và quyền sử dụng

- [ ] Đã xác định rõ Community, Professional, DAST hay Burp AT.
- [ ] Nếu DAST, đã xác định Cloud hoặc self-hosted.
- [ ] Ghi exact version/build của Burp Desktop hoặc DAST Server.
- [ ] Tài liệu tham khảo đúng sản phẩm/version hiện hành.
- [ ] Community không bị mô tả có full Burp Scanner.
- [ ] Professional license active đã được xác minh từ ứng dụng/tài khoản.
- [ ] DAST server subscription/license active và đúng instance.
- [ ] Burp AT được ghi riêng, không suy từ DAST.
- [ ] License type và terms được license admin xác nhận.
- [ ] Không chia sẻ key qua code, report, screenshot hoặc ticket.
- [ ] Không dùng license trái contract hoặc tự mở khóa feature.
- [ ] Có owner phụ trách gia hạn và xử lý activation failure.
- [ ] Có đánh giá chi phí vận hành, không chỉ số tiền license.

### B. Desktop manual features

- [ ] Proxy interception chỉ trên traffic được cho phép.
- [ ] Browser profile/trust certificate tách khỏi production profile.
- [ ] HTTP history không vô tình thu PII/tokens thật.
- [ ] Repeater dùng request mẫu hợp lệ và session test.
- [ ] Comparer/Sequencer/Decoder được dùng đúng chức năng.
- [ ] Intruder giới hạn số requests, tốc độ và insertion points.
- [ ] Không thực hiện password spraying hoặc brute-force ngoài policy.
- [ ] Với Community, Intruder được ghi là demo/giới hạn.
- [ ] Manual Repeater không được ghi thành Burp Scanner full scan.
- [ ] Request/response evidence được redacted và có ACL.
- [ ] Có test identity/tenant rõ trước khi chỉnh Authorization headers.
- [ ] Có positive control khi xác minh unauthorized behavior.

### C. Burp Scanner và scan profiles

- [ ] Product/license thực sự hỗ trợ Burp Scanner.
- [ ] Chọn đúng Crawl, Crawl-and-audit, Audit selected items hoặc API-only.
- [ ] Không nhầm crawl-only với full vulnerability audit.
- [ ] Hiểu Live audit có thể gửi active probes.
- [ ] Live task tools scope và target scope được giới hạn.
- [ ] Scan config/preset hiện hành được ghi nhận và versioned.
- [ ] Có max crawl duration/depth và rate/throttling policy.
- [ ] Có exclusions cho payment, admin destructive routes và callbacks.
- [ ] Scope bao gồm scheme, host, port, paths và redirect policy.
- [ ] Có scan owner/approval và stop conditions rõ.
- [ ] Có fixture reset/rollback cho mutations trong staging.
- [ ] Request budget phù hợp với tài nguyên mục tiêu.
- [ ] Scanner logs không có unreviewed auth secrets.
- [ ] Có evidence task complete và scanner queue không bị lỗi.
- [ ] Nếu scan không đủ thời gian, ghi PARTIAL/INCOMPLETE.
- [ ] Không gọi no alerts khi chưa có active checks phù hợp là an toàn.

### D. API formats và authenticated coverage

- [ ] OpenAPI/Swagger/Postman/WSDL/GraphQL parser support đúng version.
- [ ] OpenAPI 3.2 provisional được ghi rõ nếu sử dụng.
- [ ] API definitions không trỏ production ngoài ý muốn.
- [ ] Đã so imported operations với route map inventory.
- [ ] Required JSON body fields và content types hợp schema.
- [ ] Có positive control với status/response đúng identity.
- [ ] Recorded login được replay và status checker hoạt động.
- [ ] Ứng dụng SSO/OIDC dùng test IdP được cấp quyền.
- [ ] MFA/CAPTCHA không bị bypass trên production để scan chạy.
- [ ] API OAuth client-credentials flow được xác định đúng.
- [ ] Short-lived test tokens có refresh policy và không bị log.
- [ ] Có tách role/tenant A/B sessions khi test BOLA.
- [ ] GraphQL operations/fields có scenario denominator riêng.
- [ ] API-only scan không coi imported = exercised.
- [ ] Audit selected items không bị tính như authenticated crawl toàn site.
- [ ] SPA browser navigation và fragment routes được kiểm.
- [ ] WebSocket/gRPC/async API gaps có test harness bổ trợ.
- [ ] 401/403/415 từ gateway không được tính positive handler coverage.
- [ ] Kiểm no-side-effect trên denied write requests.
- [ ] Excluded operations có alternative test hoặc risk owner.

### E. Collaborator, BChecks và BApps

- [ ] Collaborator/OAST chỉ chạy khi license và egress policy cho phép.
- [ ] Callback sink không nhận secrets/PII thật.
- [ ] OAST absence không bị hiểu sai là backend không có lỗi.
- [ ] BCheck được phân loại Active hoặc Passive bằng code review.
- [ ] Custom check dùng fixtures và bounded target/scope.
- [ ] BApp source, author, version và compatibility đã được kiểm.
- [ ] BApps có yêu cầu Professional API được phân biệt với Community.
- [ ] Extensions không thay đổi HTTP messages ngoài dự kiến.
- [ ] Có kiểm CPU/RAM/time impact của BApp trên scanner.
- [ ] Có quy trình tắt và rollback extension lỗi.
- [ ] Không cho custom active check chưa review chạy trên toàn enterprise fleet.
- [ ] Có baseline scan không extension khi triage request rewrites.
- [ ] Không gọi BApp extension thành license nâng cấp Burp Scanner.

### F. DAST fleet, Cloud và CI-driven

- [ ] DAST server instance và deployment model chính xác.
- [ ] DAST license server và concurrency được kiểm trong UI/contract.
- [ ] Scanning machine không bị nhầm là server thứ hai.
- [ ] Nếu triển khai thêm server, đã xác minh quyền license riêng.
- [ ] Scanning pool có network access tới sandbox targets.
- [ ] CPU/RAM/disk và maximum concurrent scan limits phù hợp.
- [ ] API user có role tối thiểu, không là system admin mặc định.
- [ ] API key trong secret manager, có rotation/revoke.
- [ ] Chọn GraphQL/REST DAST API theo version/docs, không đoán schema.
- [ ] GraphQL API quản lý DAST không bị nhầm target /graphql.
- [ ] CI-driven workflow chỉ bật sau khi DAST server entitlement verified.
- [ ] Docker runner có trusted image/version và network policy.
- [ ] CI config YAML dùng đúng vendor schema của bản cài.
- [ ] Tránh copy workflow plugin Jenkins/TeamCity legacy cho CI-driven model mới.
- [ ] Report XML thuộc đúng target source SHA và scan ID.
- [ ] CI biết scan queued/running/complete/failed, không chỉ submit 200.
- [ ] JUnit/Burp XML parsing failures không bị tự động coi PASS.
- [ ] Có ACL/retention cho issue details, raw HTTP và auth evidence.
- [ ] DAST site/folder configuration inheritance được review khi đổi preset.
- [ ] Không chạy CI Docker scan trên production từ untrusted PR scripts.
- [ ] Không dùng Professional key để giả DAST server/API capability.
- [ ] Nếu Burp AT chưa mua, ghi NOT_ENTITLED.

### G. Evidence, false positives và quality gates

- [ ] Có inventory route-method/operation trước scan.
- [ ] Báo riêng discovered, exercised và validated coverage.
- [ ] Mẫu số tính coverage không bị thổi phồng bởi query/ID variants.
- [ ] Có positive/negative fixtures cho API security assertions.
- [ ] Scan health, login, version, task state và scope được ghi.
- [ ] Scanner 0 alerts không được coi 0 vulnerabilities tuyệt đối.
- [ ] False positive cần response/code/context evidence.
- [ ] Confirmed findings có owner, severity và remediation ticket.
- [ ] Accepted risks có approver/expiry và residual risk record.
- [ ] Dedupe findings từ Burp, ZAP và SAST theo root cause, giữ provenance.
- [ ] Semgrep/CodeQL dùng cho source dataflow, không bị thay thế bằng Burp.
- [ ] ZAP/DAST tests trên runtime có permission, không tự là code review.
- [ ] Business BOLA kiểm bằng A/B tenant owners và side-effect oracle.
- [ ] Quét không thành công hoặc license hết hạn được đánh INCOMPLETE.
- [ ] Không hard-code missing scanner check thành zero findings.
- [ ] Rerun sau fix trên đúng build/source/config.
- [ ] Có lịch review lại BApps, scan profiles, language/API version và entitlement.
- [ ] Báo cáo cuối ghi **VERIFIED/PARTIAL/NOT_ENTITLED/INCOMPLETE** tách biệt.
- [ ] Người phê duyệt cuối dựa vào cả rủi ro, coverage và license, không chỉ alert count.

## 38. Mẫu biên bản quyết định chọn chức năng scan

~~~yaml
# Internal report template, NOT a Burp Suite native configuration.
assessmentId: "BURP-CAPABILITY-001"
date: "2026-12-07"
application:
  name: "Billing Sandbox"
  targetUrl: "https://billing.example.test"
  sourceSha: "RECORD_SOURCE_SHA"
  environment: "isolated-staging"
  owner: "api-team"
burp:
  product: "Community | Professional | Burp Suite DAST | Burp AT"
  deployment: "desktop | cloud | self-hosted"
  exactVersion: "RECORD_ACTUAL_VERSION"
  license:
    active: "RECORD_ACTUAL_STATE"
    serverOrSeat: "RECORD_ENTITLEMENT"
    concurrentScans: "RECORD_IF_APPLICABLE"
  userPermissions: "RECORD_ROLE"
plannedCapability:
  task: "manual-verify | crawl | audit | api-only | ci-driven"
  requiredFeature: "RECORD_FEATURE"
  licenseVerified: "YES | NO | UNKNOWN"
  configurationVerified: "YES | NO"
  evidenceStatus: "VERIFIED | PARTIAL | NOT_TESTED | INCOMPLETE"
scan:
  scanId: "RECORD_ACTUAL_ID"
  configVersion: "RECORD_CONFIG_HASH"
  authenticatedRole: "viewer-A"
  inventoryOperations: "COUNT"
  discoveredOperations: "COUNT"
  executedOperations: "COUNT"
  validatedScenarios: "COUNT"
  scannerHealth: "COMPLETE | INCOMPLETE"
  reportRef: "RESTRICTED_REF"
securityDecision:
  blockingFindings: "COUNT"
  falsePositivesReviewed: "COUNT"
  exceptionIds: "RESTRICTED_REFS"
  verdict: "PASS_FOR_TESTED_SCOPE | FAIL | REVIEW | INCOMPLETE"
  approver: "AUTHORIZED_ROLE"
  followUp: "RECORD_ACTION_AND_DATE"
~~~

**Bản mẫu này phải được điền từ hệ thống thật sau PoC**, không phải một giấy chứng nhận có sẵn. Tách **feature đã mua** khỏi **feature đã được sử dụng đúng trên target**. Một function có license nhưng không có auth/scope/coverage evidence vẫn chưa đạt VERIFIED.

## Tài liệu tham khảo chính thức

**Nhóm sản phẩm, version và license:**

- [PortSwigger — Burp Suite Community Edition vs Professional](https://portswigger.net/burp/communitydownload) — tính năng manual, Intruder demo, Scanner, Collaborator, Pro-only BApps.
- [PortSwigger — Installing Burp Community/Professional](https://portswigger.net/burp/documentation/desktop/getting-started/download-and-install) — installer và Professional key.
- [PortSwigger — Activating your Burp Suite license](https://portswigger.net/burp/documentation/desktop/getting-started/activating-burp-license) — license activation.
- [PortSwigger — Unified installer FAQs](https://portswigger.net/burp/documentation/desktop/getting-started/unified-installer-faqs) — không thay đổi entitlement.
- [PortSwigger — Burp Suite enterprise platform](https://portswigger.net/burp/documentation/platform) — phân biệt Burp Suite DAST và Burp AT.
- [PortSwigger — Burp Suite DAST overview](https://portswigger.net/burp/documentation/dast) — Cloud/self-hosted.
- [PortSwigger — DAST Licensing settings](https://portswigger.net/burp/documentation/dast/user-guide/reference/settings-menu) — điều hướng Licensing.
- [PortSwigger — Activating DAST license on Kubernetes](https://portswigger.net/burp/documentation/dast/setup/self-hosted/kubernetes/activate-license) — server/scanning machine license và concurrency.
- [PortSwigger — Unattended DAST installation](https://portswigger.net/burp/documentation/dast/user-guide/reference/unattended-installation) — yêu cầu license cho nhiều server instances.

**Nhóm scanner, scan types và APIs:**

- [PortSwigger — Burp Scanner](https://portswigger.net/burp/documentation/scanner) — crawl và audit.
- [PortSwigger — Running scans in manual workflow](https://portswigger.net/burp/documentation/desktop/running-scans) — scan options desktop.
- [PortSwigger — Full crawl and audit](https://portswigger.net/burp/documentation/desktop/running-scans/webapp-scans/full-crawl-and-audit) — thao tác scan launcher.
- [PortSwigger — Live tasks](https://portswigger.net/burp/documentation/desktop/running-scans/live-tasks) — live passive crawl vs live audit.
- [PortSwigger — API-only scans](https://portswigger.net/burp/documentation/desktop/running-scans/api-scans) — Professional API scan workflow.
- [PortSwigger — API scanning FAQs](https://portswigger.net/burp/documentation/scanner/api-scanning-faq) — OpenAPI/Swagger/Postman/WSDL/GraphQL formats.
- [PortSwigger — Requirements for API scanning](https://portswigger.net/burp/documentation/scanner/api-scanning-reqs) — API definition criteria.
- [PortSwigger — Authenticated scanning](https://portswigger.net/burp/documentation/scanner/authenticated-scanning) — login credentials và recorded sequences.
- [PortSwigger — Recorded login sequences](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-sequences) — session status checker, SSO, MFA.
- [PortSwigger — Best practices for recorded logins](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-best-practice) — limitations và browser behavior.
- [PortSwigger — Scan configurations](https://portswigger.net/burp/documentation/scanner/scan-configurations) — preset/custom.
- [PortSwigger — Best practices for scanning](https://portswigger.net/burp/documentation/dast/user-guide/working-with-scans/best-scanning-practices) — SPA, limits, rate và recorded login.
- [PortSwigger — Burp Intruder](https://portswigger.net/burp/documentation/desktop/tools/intruder) — tool intruder.

**Nhóm extensions, DAST API và CI:**

- [PortSwigger — Extending Burp](https://portswigger.net/burp/documentation/desktop/extend-burp) — extensions, Bambdas, custom checks.
- [PortSwigger — BCheck definitions](https://portswigger.net/burp/documentation/scanner/bchecks) — BCheck language và integration.
- [PortSwigger — Creating custom scan checks](https://portswigger.net/burp/documentation/desktop/extend-burp/custom-scan-checks/creating) — Java/Montoya và BChecks.
- [PortSwigger — BApp Store and extension security](https://portswigger.net/burp/documentation/desktop/extend-burp/extensions/installing/bapp-store) — provenance, compatibility và performance.
- [PortSwigger — DAST API overview](https://portswigger.net/burp/documentation/dast/user-guide/api-documentation) — GraphQL/REST API, RBAC/API users.
- [PortSwigger — DAST CI/CD integrations](https://portswigger.net/burp/documentation/dast/user-guide/ci-cd) — CI-driven and legacy plugins.
- [PortSwigger — DAST CI-driven scans](https://portswigger.net/burp/documentation/dast/user-guide/ci-cd/ci-driven-scans) — Docker scanner, YAML, JUnit/Burp XML.
- [PortSwigger — DAST scan limits](https://portswigger.net/burp/documentation/dast/user-guide/managing-scanning-resources/assigning-scan-limits) — concurrency/CPU.
- [PortSwigger — DAST API authentication](https://portswigger.net/burp/documentation/dast/user-guide/scanning-apis/configuring-api-authentication) — API auth và dynamic tokens.

**Đối chiếu DevSecOps:**

- [Semgrep Documentation](https://semgrep.dev/docs/) — SAST rule/taint model.
- [CodeQL Documentation](https://codeql.github.com/docs/) — source-to-sink code analysis.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — DAST scanner và CI testing bổ trợ.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — scope và phương pháp xác minh runtime.
- [OWASP API Security Project](https://owasp.org/API-Security/) — BOLA, broken authorization và API inventory.

**Tóm tắt thực hành:** Chọn **Community** cho những phép kiểm manual được cấp quyền, **Professional** khi cần Burp Scanner desktop với crawl/audit/Collaborator và custom checks, **Burp Suite DAST** khi cần orchestration, CI-driven Docker scans và quản trị nhiều sites/API với license server hợp lệ; **Burp AT** là sản phẩm riêng. Tên sản phẩm và giao diện không đủ: hãy xác minh **version → license → permissions → configuration → actual safe scan result**. Đưa **Semgrep/CodeQL** vào source analysis, **ZAP/Burp** vào runtime DAST và **integration security tests** vào business authorization. Không dùng report 0 alerts hoặc license active để thay thế bằng chứng coverage, triage và quyền kiểm thử.
