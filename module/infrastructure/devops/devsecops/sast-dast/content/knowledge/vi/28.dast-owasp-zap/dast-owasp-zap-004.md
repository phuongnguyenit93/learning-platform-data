# Khám phá ứng dụng bằng spider và trình duyệt tự động khi phù hợp

## Mục tiêu và phạm vi bài học

Trong kiểm thử bảo mật động, một câu hỏi quan trọng xuất hiện **trước** khi đánh giá lỗ hổng: **“Công cụ đã nhìn thấy những trang, API, vai trò và trạng thái nào của ứng dụng?”** Nếu chỉ truy cập trang chủ, ZAP có thể bỏ sót API quản lý đơn hàng, luồng thanh toán, SPA routes hoặc những màn hình chỉ mở được khi đăng nhập. Ngược lại, mở spider không giới hạn cũng có thể kích hoạt thao tác ghi/xóa, tràn session, vượt phạm vi cho phép hoặc tạo kết quả sai do chỉ thấy trang login.

Bài học này thuộc chương **DAST với ZAP** của module **DEVSECOPS_SAST_DAST**, với định hướng **phân biệt SAST và DAST; phân tích mã nguồn và ứng dụng chạy; kết hợp Semgrep, CodeQL, ZAP trong CI/CD**. Chủ đề trực tiếp là **khám phá ứng dụng bằng spider truyền thống, crawler chạy qua trình duyệt và tự động hóa trình duyệt khi phù hợp**.

Sau bài này, người học có thể:

1. Giải thích **discovery/crawling** khác **passive scanning**, **active scanning** và **xác nhận lỗ hổng** như thế nào.
2. Phân biệt **traditional spider** với **AJAX Spider/crawling bằng browser**, và chỉ chọn browser automation khi có giá trị thực.
3. Thiết lập **URL scope, context, include/exclude, authentication, session, user và test fixtures** có kiểm soát.
4. Khám phá các routes/API trong **SPA, JavaScript-heavy UI, REST, GraphQL, form, WebSocket** với giới hạn được công bố.
5. Nhận diện lỗi crawl: session hết hạn, login redirect, WAF, rate limiting, dynamic URLs, bẫy lịch và workflows có side effects.
6. Đo **độ bao phủ ứng dụng** bằng route/role/state inventory và positive controls, không chỉ đếm URL.
7. Tích hợp bước discovery vào một **CI/CD DAST assessment** có provenance, báo cáo, quality gate, remediation và quyền truy cập phù hợp.

> **Quy tắc an toàn:** Mọi URL `*.example.test`, tài khoản A/B, routes, mã, báo cáo và bước kiểm tra là ví dụ tổng hợp. **Chỉ spider/duyệt trên ứng dụng hoặc môi trường staging được chủ sở hữu cho phép**, theo Rules of Engagement (ROE), có allowlist, rate budget, thời gian chạy, dữ liệu giả và kế hoạch cleanup. Crawler có thể kích hoạt thay đổi trạng thái ngay cả khi không bật Active Scan. Những tên menu/API/CLI/add-ons và tùy chọn ZAP thay đổi theo phiên bản; trước khi thực thi cần kiểm tra phiên bản ZAP và add-ons thực được cài.

## 1. Khám phá bề mặt tấn công đứng ở bước nào?

### 1.1. Từ một URL ban đầu đến một danh sách phép kiểm thử

Giả sử ứng dụng staging chỉ cung cấp:

~~~text
https://shop.example.test/
~~~

Nhưng bên trong có:

~~~text
/                         Trang chủ, không cần login
/login                    Luồng đăng nhập
/app/orders               SPA route sau đăng nhập
/app/orders/ORD-A101      Màn hình chi tiết đơn hàng
/api/v1/orders            REST endpoint dạng list
/api/v1/orders/ORD-A101   Object-specific API
/api/v1/profile           User-specific API
/api/v1/reports/export    Export job, có thể tạo side effect
/admin/audit              Chỉ quản trị viên, phải có quyền riêng
~~~

Một spider đơn giản có thể phát hiện `/login` và vài links HTML nhưng **không tự thấy** những XHR/fetch chỉ gọi sau khi nhấn vào `Orders` trong giao diện React/Vue/Angular. Cũng không thể tự chứng minh rằng user A không thể đọc order của user B. Vì vậy discovery là **xây bản đồ mục tiêu thử nghiệm**, không phải kết luận “bảo mật tốt/xấu”.

### 1.2. Bốn hoạt động khác nhau trong ZAP

| Hoạt động | Mục tiêu | Có thể gửi request? | Có thể tạo side effect? | Có tự chứng minh lỗ hổng? |
| --- | --- | --- | --- | --- |
| **Traditional Spider** | Tìm URL/links/forms từ response | Có | **Có thể**, tùy request/form/target | Không |
| **AJAX Spider/browser crawl** | Khám phá các DOM transitions/JS-rendered paths | Có, có thể nhiều | **Có thể**, click/JS actions | Không |
| **Passive Scan** | Phân tích các request/response đã đi qua ZAP | Thông thường không chủ động gửi payload tấn công để xác minh | Không do bản thân passive rule; traffic nguồn có thể thay đổi trạng thái | Chủ yếu là tín hiệu cần review |
| **Active Scan** | Gửi requests/payloads chủ đích để kiểm tra classes lỗi | Có | **Có nguy cơ cao hơn** | Vẫn cần triage/verification |

**“Chỉ chạy spider” không đồng nghĩa “read-only”**: một link `/delete?id=...` hoặc form submit có thể khiến ứng dụng ghi dữ liệu. Không dùng discovery như giấy phép để nhấp/thử tất cả controls.

### 1.3. Dòng công việc có kiểm tra phạm vi

~~~mermaid
flowchart TD
    A["ROE, staging, accounts/fixtures"] --> B["Define context + include/exclude + budget"]
    B --> C["Establish auth/session baseline"]
    C --> D{"Ứng dụng chủ yếu HTML hay SPA?"}
    D -->|HTML/server-rendered| E["Traditional Spider"]
    D -->|JS/SPA-heavy| F["Browser-based discovery / AJAX Spider"]
    D -->|Mixed| G["Traditional + Browser; dedup"]
    E --> H["Site tree + HTTP history + route inventory"]
    F --> H
    G --> H
    H --> I{"Đúng scope, đúng principal, đủ expected flows?"}
    I -->|Không| J["DISCOVERY_PARTIAL / AUTH_SETUP_FAILED"]
    I -->|Có| K["Passive analysis and approved targeted tests"]
    J --> L["Fix test setup, not report 'no findings'"]
    K --> M["Triage findings + coverage/provenance + CI decision"]
~~~

Sơ đồ dùng thuật ngữ **khái niệm**, không phải một plan ZAP có thể chạy nguyên văn. Điều kiện `đúng principal` và `đủ expected flows` quan trọng ngang số URL tìm được.

## 2. Hiểu đúng “route”, “request”, “state” và “coverage”

### 2.1. Cùng một URL có thể là nhiều chức năng

Xét:

~~~http
GET /api/v1/orders/ORD-A101 HTTP/1.1
Host: shop.example.test
Authorization: Bearer <TEST_A_TOKEN>
~~~

Và:

~~~http
PATCH /api/v1/orders/ORD-A101 HTTP/1.1
Host: shop.example.test
Authorization: Bearer <TEST_A_TOKEN>
Content-Type: application/json

{"note":"fixture-only"}
~~~

Hai request có **cùng path** nhưng khác **method, quyền, đầu vào và hậu quả**. Một crawler chủ yếu tìm URL có thể thấy path mà **không hề kiểm thử PATCH**, không biết policy kiểm tra tenant hoặc roles.

Một đơn vị inventory có ích hơn URL đơn thuần:

~~~text
routeKey = host + normalizedPath + method
            + role/context + relevant state
~~~

Đây là **khóa logic phục vụ quản trị coverage**, không phải fingerprint request cần hash toàn dữ liệu. Khi ghi routeKey, chuẩn hóa dynamic IDs, redact parameters nhạy cảm và tránh lưu bearer tokens.

### 2.2. Những tầng discovery khác nhau

| Tầng | Ví dụ | Cách khám phá phù hợp |
| --- | --- | --- |
| **Network hosts** | `shop.example.test`, `api.example.test` | Từ scope/architecture, không tự mở rộng subdomains |
| **HTML links** | `<a href="/help">` | Traditional Spider |
| **Forms** | `/search?q=...` | Traditional/Manual với form-safe fixtures |
| **JS route** | `/app/orders/ORD-A101` | Browser/AJAX Spider hoặc Playwright exploration |
| **XHR/fetch APIs** | `GET /api/v1/orders` | Browser proxy history, API spec/import |
| **GraphQL operations** | `POST /graphql` với operationName | API schema/testcases và controlled browser flow |
| **WebSocket messages** | `wss://.../updates` | Browser-driven flow + ZAP WebSocket support nếu có |
| **Protected flows** | Admin/report export | Authenticated context riêng, role/ROE cụ thể |
| **Async outcomes** | Export job URL xuất hiện sau polling | State-aware fixtures, bounded waits |

Nếu một URL chỉ xuất hiện trong JavaScript bundle **chưa được thực sự gọi**, cần phân biệt **discovered reference** với **runtime-observed request**. Hai loại evidence không ngang nhau.

### 2.3. “Không thấy” có nhiều nguyên nhân

- Chức năng không có thật trong build.
- Feature flag đã tắt.
- User chưa có permission.
- Session hết hạn hoặc ZAP chưa xác thực.
- Cần thao tác tương tác mà spider thường không mô phỏng.
- API dùng POST/GraphQL payload khó suy từ links.
- Route lazy-loaded hoặc có asynchronous wait.
- Scope/regex/host allowlist loại bỏ.
- WAF/rate limit chặn trước application handler.
- Crawler timeout/max depth/request budget.
- URL/route trùng do normalization.

Vì vậy **absence in Site Tree ≠ absence of feature**. Luôn so inventory với **test plan/route manifest**, không chỉ quan sát cây URL ZAP.

### 2.4. Một bản ghi discovery nên chứa gì?

~~~yaml
# Schema nội bộ, không phải ZAP native JSON.
discovered_surface:
  asset: "shop-staging"
  revision: "staging-R8"
  role: "customer-A"
  method: "GET"
  normalized_path: "/api/v1/orders/{orderId}"
  evidence_origin: "browser-observed-xhr"
  observed_status: 200
  auth_baseline: "PASS"
  handler_reached: true
  side_effect_class: "READ_ONLY_BY_APPLICATION_CONTRACT"
  test_case_ref: "DISC-ORD-04"
  evidence_ref: "restricted/discovery-run-041"
~~~

`handler_reached` chỉ được đánh true khi có **bằng chứng ứng dụng xử lý** (correlation ID/log/test fixture), không tự suy từ mọi HTTP 200 vì proxy/WAF/SSO cũng có thể trả 200.

## 3. Traditional Spider: phù hợp nội dung HTML và links có thể phân tích

### 3.1. Cách hoạt động ở mức khái niệm

Traditional Spider trong ZAP tìm liên kết, form, resource references và URL từ phản hồi, gửi tiếp requests theo cấu hình crawler; cách hoạt động chi tiết phụ thuộc **add-ons, parser và phiên bản**. Một mô hình đơn giản:

~~~text
Seed URL
  → GET page
  → parse discoverable links/forms
  → normalize/deduplicate candidates
  → apply scope/include/exclude policy
  → request allowed candidates under budget
  → add discovered nodes to Site Tree / HTTP history
~~~

Không nên mô tả truyền thống là “chỉ tải HTML không bao giờ chạy HTTP POST”: khả năng xử lý forms/requests phụ thuộc cấu hình. Điều cần bảo đảm là **ROE và application contract**, không phải một giả định “crawler luôn an toàn”.

### 3.2. Những ứng dụng phù hợp

- Website server-side rendered, điều hướng qua anchor `href`.
- Trang tài liệu/help hoặc catalogue tĩnh.
- API documentation có links HTML tới endpoints.
- Một phần ứng dụng mà scripts không quyết định cấu trúc navigation.
- Baseline nhanh trước khi đánh giá SPA-specific flows.

**Không bắt buộc dùng browser** để tìm `/about` hoặc `/help` nếu traditional spider đã phát hiện đầy đủ. Browser tốn thêm resources và thường tăng traffic.

### 3.3. Những gì traditional spider có thể bỏ sót

Ví dụ SPA:

~~~html
<button id="orders" onclick="openOrders()">Orders</button>
<div id="view"></div>
<script>
  async function openOrders() {
    const response = await fetch("/api/v1/orders");
    document.querySelector("#view").textContent =
      JSON.stringify(await response.json());
  }
</script>
~~~

HTML không có anchor `href="/api/v1/orders"`. Một spider chỉ parse links có thể **không gửi fetch**. Browser sau khi click `Orders` có thể tạo request và đưa endpoint vào ZAP History. Nhưng browser click cũng có thể gây side effect ở buttons khác: vì vậy cần **allowlist và workflow selection**.

### 3.4. Chạy traditional spider trong giao diện ZAP (mô hình thao tác)

Trên một phiên bản ZAP hỗ trợ, quy trình thường:

1. Mở ZAP với **session riêng cho staging**.
2. Kiểm tra proxy, target reachable, TLS và context scope.
3. Duyệt seed URL qua ZAP để xác nhận HTTP history.
4. Chọn **target/site/context** và thao tác Spider từ giao diện/automation được hỗ trợ.
5. Đặt **user/context** khi cần authenticated crawl; kiểm tra session có đúng principal.
6. Đặt giới hạn **depth, requests, duration, concurrency** khi phiên bản hỗ trợ.
7. Bảo đảm include/exclude và các thao tác có side effects được xử lý theo ROE.
8. Bắt đầu, theo dõi **progress, errors, redirects, 401/403/429/5xx**.
9. Kiểm tra Site Tree, History và các routes expected.
10. Dừng/khắc phục khi login/scope/traffic không hợp lệ, không tự tăng tốc.

**Không coi thứ tự menu và tên tùy chọn này là tuyệt đối**: UI, add-ons và API options đổi theo ZAP version. Nhiệm vụ của operator là đạt **đúng scope và valid evidence**, không phải nhấn nút “Spider” rồi rời đi.

### 3.5. Positive control cho traditional discovery

Trước spider, thêm một trang fixture:

~~~text
https://shop.example.test/discovery-fixture
 ├─ /help
 ├─ /catalog
 └─ /support/faq
~~~

Sau scan, xác nhận:

- `/help` và `/catalog` thực có trong History/Site Tree.
- Requests đi đến **staging host cho phép**, không phải external CDN domain.
- Site Tree không chỉ là `/login` hoặc trang lỗi.
- Không có state mutation ngoài test fixtures.
- Unknown paths được phân loại **OUT_OF_SCOPE / UNDISCOVERED / ERROR / NOT_REACHED**.

Nếu ngay các links fixture đơn giản cũng không xuất hiện, **đừng tăng độ phức tạp sang AJAX Spider trước khi sửa scope/session/proxy cơ bản**.

## 4. AJAX Spider và khám phá qua trình duyệt

### 4.1. Vì sao AJAX Spider khác traditional spider?

Trong ZAP, **AJAX Spider** là một cơ chế dùng browser/DOM interactions để khám phá nội dung động (các bản/tiện ích khác nhau có thể dùng engine tích hợp riêng, ví dụ Crawljax). Trình duyệt tải JavaScript, thay đổi DOM và gửi XHR/fetch khi tương tác, giúp thấy những đường đi một HTML parser thuần khó nhận diện.

Nó hữu ích khi:

- Navigation là các **buttons, client-side routes**, không phải anchors truyền thống.
- React/Vue/Angular render nội dung sau khi chạy JavaScript.
- Endpoint chỉ được gọi khi mở modal/tab, scroll hoặc chọn filter.
- Một phần route/path được tạo qua browser state.
- Một số headers/cookies được set theo client-side navigation.

**Giới hạn:** không phải AJAX Spider nào cũng tự biết ứng dụng có màn hình gì, cũng không tự vượt authentication, CAPTCHA/MFA, feature flag, deep interaction, shadow DOM/custom components hoặc business guards. Browser discovery là **tìm những gì automation thật sự có thể tới**, không phải bảo đảm completeness.

### 4.2. So sánh hai phương pháp

| Tiêu chí | Traditional Spider | AJAX Spider / browser-assisted crawl |
| --- | --- | --- |
| Nguồn discovery chính | HTML links/forms/URLs | DOM, JS navigation, browser events |
| Có thực thi JavaScript frontend? | Không theo cách tương đương browser đầy đủ | Thường có, nhờ browser engine |
| Nhìn thấy XHR/fetch? | Chỉ khi endpoint xuất hiện từ nguồn parser hoặc traffic khác | Có thể khi browser kích hoạt flow |
| Chi phí CPU/RAM | Thường nhẹ hơn | Thường tốn browser resources |
| Độ lặp lại | Tương đối tốt với nội dung tĩnh | Nhạy với timing, session, async, layout |
| Cơ hội tạo side effects | Có | Có thể **cao hơn** khi click JS actions |
| GraphQL operation payload | Không tự suy đủ | Chỉ thấy các operations được UI gọi |
| BOLA/authorization proof | Không | Không; cần role/fixture assertions |
| Phù hợp | Server-rendered/static HTML | JS-heavy/SPA và interactive UI |
| Điều cần giám sát | Scope, URLs/forms, request budget | Thêm browser state, events, timeouts, popups |

Không có câu trả lời “AJAX Spider luôn tốt hơn”: nó có thể **đắt hơn nhưng vẫn bỏ sót luồng** không thể tự điều hướng. Nhiều dự án dùng **traditional trước, browser sau** cho vùng cần thiết.

### 4.3. Browser-state không đồng nghĩa HTTP-route-state

Một SPA có thể đổi:

~~~text
/app/orders             → DOM view list
/app/orders/ORD-A101    → DOM view details
/app/orders?status=open → filtered list
~~~

Nhưng browser có thể chỉ gọi:

~~~http
GET /api/v1/orders?status=open HTTP/1.1
GET /api/v1/orders/ORD-A101 HTTP/1.1
~~~

Một route trong address bar có thể không gửi request document tới server vì **client-side routing**. Khi thu inventory phải lưu:

- **UI route/DOM state** được thăm.
- **HTTP method/path** thực sự ghi ở ZAP History.
- **Principal/session** dùng cho request.
- **Application handler** có nhận request không.
- **Fixture/expected response**.

Nếu chỉ đếm 20 navigation states và gọi đó là “20 endpoints quét được”, coverage đã bị phóng đại.

### 4.4. Browser crawl với popup, tab, iframe và shadow DOM

| Giao diện | Rủi ro discovery | Phương án đánh giá |
| --- | --- | --- |
| Popup/new tab | Browser engine có thể không theo tab mới | Manual/Playwright targeted flow, xem HTTP history |
| Iframe cùng origin | Nội dung ở child frame có thể bị bỏ sót | Tạo case riêng nếu trong scope |
| Cross-origin iframe | Có thể ngoài scope/ROE | Không mở rộng ngoài host được phép |
| Shadow DOM | Element discovery phụ thuộc add-on/engine | Test trên fixture và script được kiểm soát |
| Infinite scroll | Không có điểm kết thúc tự nhiên | Bounded scroll/action budget |
| Client-side router | Không tạo full-page links | Browser navigation evidence + API calls |
| Delayed XHR | Tool kết thúc trước request | Bounded wait theo trạng thái/response |
| WebSocket stream | HTTP tree không phản ánh mọi frames | Kênh WebSocket analysis riêng khi được hỗ trợ |

Đừng dùng **disable CSP, bypass auth, bật mọi extension không review** làm cách chữa đầu tiên. Kiểm tra **scope, add-on version, browser compatibility và fixture** trước.

### 4.5. Khi nào dừng AJAX Spider?

Dừng hoặc tạm dừng khi:

- Browser logout, chỉ lặp lại login redirects.
- Request đi ra host không có trong allowlist.
- Thao tác click kích hoạt **Delete/Approve/Pay/Send** ngoài fixtures được duyệt.
- Target trả 429/503 hoặc hệ thống quan sát tăng lỗi đáng kể.
- Browser/crawler tạo URL vô hạn do calendar/search/pagination.
- Application test data bị thay đổi ngoài dự kiến.
- SSO/OTP/CAPTCHA dẫn tới hành vi không được phép.
- Crawler vượt budget time/request/CPU hoặc không đạt evidence quality.

Ghi lý do `STOPPED_DUE_TO_SCOPE_OR_SAFETY` thay vì báo “scan clean”. Một discovery run dừng sớm vẫn có observations hữu ích **trong phần đã tới**, nhưng không chứng minh các phần chưa kiểm tra.

## 5. Chọn traditional, AJAX hay browser automation có chủ đích

### 5.1. Cây quyết định gắn với loại ứng dụng

~~~mermaid
flowchart TD
    A["Có authorized scope và stable staging?"] -->|Không| B["Không chạy discovery; hoàn thiện ROE"]
    A -->|Có| C{"Giao diện chính là HTML/anchors?"}
    C -->|Có| D["Traditional spider with limits"]
    C -->|Không/SPA| E["Browser/AJAX Spider"]
    D --> F{"Expected routes/flows đủ?"}
    E --> F
    F -->|Có| G["Coverage inventory + passive analysis"]
    F -->|Không| H{"Bỏ sót do auth hay JS interactions?"}
    H -->|Auth| I["Fix session/auth baseline"]
    H -->|JS/UX| J["Controlled browser automation"]
    H -->|API không gắn UI| K["Import API contract/OpenAPI/GraphQL testcases"]
    I --> F
    J --> F
    K --> F
~~~

Mọi nhánh sử dụng **scope và budget**. Sơ đồ không khuyến nghị chạy nhiều crawler đồng thời không giới hạn chỉ để “tăng coverage”.

### 5.2. Ma trận chọn lựa theo mục tiêu

| Mục tiêu thực tế | Cách ưu tiên | Lý do |
| --- | --- | --- |
| Trang help/catalogue server-rendered | Traditional Spider | Lightweight và có discoverable links |
| React dashboard chỉ thấy sau click | AJAX Spider/browser | JS cần chạy để tạo API traffic |
| Login SSO với MFA do test account kiểm soát | Manual/approved browser auth setup + context | Spider tự giải MFA không phù hợp |
| API không có UI | OpenAPI/GraphQL contract import/testcase | Spider UI không bảo đảm thấy operations |
| BOLA giữa user A/B | Role-specific scripted requests/integration test | Cần chính sách object access, không chỉ route |
| Luồng Checkout/Pay | Scripted safe fixture, không blind crawl | Side effects/payments |
| Cần kiểm tra response headers | Browser/proxy visit + passive analysis | Không đòi AJAX Spider rộng |
| WebSocket update message | Browser flow + WS protocol observation | Không xuất hiện đủ qua HTTP paths |
| Site có infinite calendar | Seed URLs và giới hạn patterns | Tránh crawl trap |

### 5.3. Chiến lược kết hợp có kiểm soát

Một chuỗi có thể phù hợp:

~~~text
ROE → Context/Scope
    → Auth baseline test
    → Traditional Spider in safe read-only pages
    → Check expected URL inventory
    → AJAX Spider only within approved SPA views
    → Playwright/Selenium deterministic flows for missed states
    → Import OpenAPI/GraphQL contract for API-only paths
    → Deduplicate discovered route inventory
    → Passive scan + reviewed targeted tests
    → Coverage/quality gate
~~~

Đây là một **kiến trúc đề xuất**, không phải requirement tất cả dự án phải chạy đủ. Các bước sau chỉ chạy khi được **ủy quyền** và có evidence nhu cầu.

### 5.4. Browser automation không phải là “quét lỗ hổng”

Ví dụ Playwright mở UI `/app/orders`, click vào một tab rồi request `GET /api/v1/orders` được proxy ghi lại. Điều nó chứng minh:

- Flow tự động có thể truy cập UI state.
- Request được tạo, endpoint tồn tại hoặc trả một phản hồi quan sát được.
- ZAP thấy traffic qua proxy nếu tích hợp hoạt động.

Điều nó **không tự chứng minh**:

- Không có SQLi/XSS/BOLA.
- Tất cả roles/objects được bảo vệ đúng.
- Toàn bộ endpoints được thăm.
- Active scan đã chạy.
- Response không bị WAF/SSO/challenge thay ứng dụng.

**Phát hiện bề mặt là điều kiện đầu vào để kiểm thử sâu**, không thay thế threat modeling và testing assertions.

## 6. Scope và Rules of Engagement: nền tảng bắt buộc

### 6.1. Viết rõ hợp đồng trước khi gửi request

~~~yaml
# ROE minh họa, không phải file cấu hình ZAP.
authorization:
  target: "https://shop.example.test"
  environment: "isolated staging"
  approved_hosts:
    - "shop.example.test"
    - "api.shop.example.test"
  approved_accounts:
    - "fixture-customer-A"
    - "fixture-customer-B"
  allowed_methods_for_discovery:
    - "GET"
    - "HEAD"
  conditional_methods:
    - "POST only on reviewed synthetic forms"
  forbidden_actions:
    - "real payments"
    - "delete/approve/send invitations"
    - "password resets on real accounts"
    - "mass export/customer data"
  excluded_paths:
    - "/logout"
    - "/admin/destructive"
    - "/api/v1/reports/export"
  limits:
    max_duration_minutes: 15
    request_budget: 500
    concurrent_browsers: 1
  cleanup: "remove test fixtures and verify no unexpected mutations"
  owner: "AppSec + staging owner"
~~~

**Đây không phải cấu hình chạy được cho ZAP.** Thời lượng/500 requests chỉ là ví dụ giả định. Không được hiểu mọi `GET` là read-only hoặc mọi `POST` là unsafe; phải dựa trên **application contract** và **explicit permission**. Không có ROE đủ rõ thì **dừng**.

### 6.2. Context scope không giống domain allowlist toàn máy

Trong ZAP, **context** có thể nhóm các URLs, authentication, session, users và scope. Nhưng operator vẫn cần chắc chắn:

- Context include đúng **scheme/host/path** (không chỉ hostname giống nhau).
- URL bắt đầu từ seed thuộc context.
- Redirects tới identity provider hoặc CDN không tự thành mục tiêu quét.
- Query-specific/dynamic route có thể nằm ngoài regex nếu pattern sai.
- Exclude bao gồm logout/destructive actions/admin areas chưa duyệt.
- ZAP global scope và **context-based scope** không bị hiểu lẫn.
- Với subdomains, từng host cần được **cho phép riêng**, không suy wildcard.

**ZAP nhìn thấy traffic ngoài scope không cho phép spider/active scan ngoài scope.** Browser có thể tải CDN/SSO resources; chỉ nên ghi metadata cần thiết và tránh kiểm thử ngoài ROE.

### 6.3. Regex include/exclude: kiểm tra trên fixture

Ví dụ pattern khái niệm:

~~~text
Include:
  ^https://shop\\.example\\.test/(?:app|api/v1|help|catalog)(?:/|\\?|$).*

Exclude:
  ^https://shop\\.example\\.test/logout(?:/|\\?|$).*
  ^https://shop\\.example\\.test/api/v1/reports/export(?:/|\\?|$).*
~~~

**Đây chỉ là minh họa regex**; cú pháp matcher, anchoring và ZAP UI field semantics cần thử trên chính version. Dấu `.*` hoặc scope không anchored có thể vô tình nhận host gần giống `shop.example.test.evil.invalid`. Ngược lại, regex quá hẹp có thể bỏ `/api/v2` hoặc SPA fragment routes.

Kiểm tra tối thiểu:

| URL | Mong đợi |
| --- | --- |
| `https://shop.example.test/app/orders` | Include |
| `https://shop.example.test/api/v1/orders` | Include |
| `https://shop.example.test/logout` | Exclude |
| `https://shop.example.test/api/v1/reports/export` | Exclude |
| `https://billing.example.test/pay` | Out of scope nếu không được phép |
| `https://shop.example.test.attacker.invalid/app` | Out of scope |

**Không chỉ dựa vào text regex**: xem actual requests generated trong History/capture proxy để xác nhận scope enforcement.

### 6.4. Crawler traps và đường đi vô hạn

Các ví dụ:

~~~text
/calendar?date=2030-01-01
/calendar?date=2030-01-02
...
/search?q=random-000001
/search?q=random-000002
...
/catalog?page=1
/catalog?page=2
...
~~~

Một crawler chỉ cần thay một parameter để tạo hàng triệu URLs. Biện pháp:

- Giới hạn depth, duration, request count, concurrency.
- Normalize query parameters/IDs ở **coverage inventory**.
- Loại đường calendar/search có infinite traversal khi chưa có test budget.
- Seed một vài representative pages đã duyệt thay vì tự đuổi mọi combination.
- Đặt **error/429/5xx stop conditions**, giám sát server metrics nếu có.
- Không dùng “found 200k URLs” làm dấu hiệu coverage tốt.

### 6.5. Side effects ẩn trong UI

Một button tên `Preview invoice` có thể:

- Tạo invoice preview record.
- Cập nhật `lastViewedAt`.
- Gửi email/notification.
- Mở export job.
- Thay đổi trạng thái đơn hàng.

Không quyết định an toàn chỉ bằng chữ trên button. Trước browser automation, review **network calls và application contract**; với luồng có thể mutate, chỉ chạy **fixture với rollback** khi được phép, hoặc exclude.

### 6.6. Khi nào một discovery run cần bị xem là không hợp lệ?

| Điều kiện | Phân loại |
| --- | --- |
| Login không thành công | `AUTH_BASELINE_FAILED` |
| Crawler chỉ thấy trang đăng nhập | `AUTH_COVERAGE_NOT_ESTABLISHED` |
| Requests ra host không được phép | `SCOPE_VIOLATION_STOP` |
| Browser click gây side effect ngoài plan | `SAFETY_STOP_AND_INVESTIGATE` |
| API trả 429 kéo dài | `RATE_LIMITED/PARTIAL` |
| Context excludes một module bắt buộc | `COVERAGE_GAP` |
| Tool crash/timeout trước khi tới expected routes | `DISCOVERY_INCOMPLETE` |
| Site Tree có URL nhưng principal không được xác minh | `IDENTITY_UNVERIFIED` |

Đây là **nhãn quản trị do đội ngũ tự định nghĩa**, không phải enum native trong mọi phiên bản ZAP. Đừng cố biến thành “0 alerts = pass”.

## 7. Authentication, session và người dùng trong ZAP context

### 7.1. “Spider đã đăng nhập” phải là một mệnh đề có bằng chứng

Một browser có thể hiển thị thanh menu `Orders` nhưng mọi API request phía sau nhận:

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

Hoặc:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<h1>Sign in</h1>
~~~

Nếu chỉ xem HTTP `200` và Site Tree có `/api/v1/orders`, ta có thể **nhầm trang login trả 200 với dữ liệu đơn hàng**. Trước scan, phải có **positive control** xác nhận ứng dụng thực đã xử lý authenticated request bằng đúng user fixture.

### 7.2. AuthN, session, user và role khác nhau

| Khái niệm | Câu hỏi phải trả lời |
| --- | --- |
| Authentication | Principal đã được xác thực bằng cơ chế nào? |
| Session management | Cookie/token có được duy trì qua redirects, refresh, requests? |
| Authorization | Principal có quyền vào endpoint/object/action hay không? |
| Context | ZAP nhóm URLs, auth và user state theo phạm vi nào? |
| User | Identity fixture nào được sử dụng trong scan run này? |
| Role | User mang quyền customer/support/admin hay vai trò khác? |
| Tenant | Object và user thuộc ranh giới dữ liệu nào? |

Một authenticated crawl cho `customer-A` **không chứng minh** `support` hoặc `admin` đã được bao phủ; càng không chứng minh user B bị chặn khỏi dữ liệu của A.

### 7.3. Tài khoản và fixtures riêng biệt

Ví dụ bộ test an toàn:

~~~yaml
# Test fixture registry minh họa, không lưu password/token thật.
fixture_users:
  customer_A:
    principal: "fixture-A@example.test"
    tenant: "tenant-A"
    own_order: "ORD-A101"
  customer_B:
    principal: "fixture-B@example.test"
    tenant: "tenant-B"
    own_order: "ORD-B202"
  support:
    principal: "fixture-support@example.test"
    tenant_scope: "approved-test-tenants-only"
targets:
  staging: "https://shop.example.test"
  api: "https://api.shop.example.test"
secrets:
  source: "approved secret manager"
  export_to_report: false
~~~

**Không chèn credential vào source, Markdown, ZAP reports hoặc CI logs.** Nếu cần browser SSO, dùng test identity/secret manager đúng policy, tuyệt đối không hard-code production tokens.

### 7.4. Positive và negative controls cho session

Trước khi spider:

1. Login hợp lệ với `customer_A` trong browser/context A.
2. Gọi `GET /api/v1/profile`, kỳ vọng trả identity fixture A.
3. Gọi `GET /api/v1/orders/ORD-A101`, kỳ vọng fixture A được phép.
4. Gọi một endpoint chỉ cho support/admin và kiểm tra A bị từ chối như expected (nếu ROE cho phép).
5. Không lấy 401/403 làm “an toàn” trước khi xác minh request thực sự tới handler.
6. Test **session expiry behavior** để nhận biết lúc spider cần dừng/re-login.
7. Xác minh ZAP HTTP History thực ghi các requests, không bị browser proxy bypass.

Với user B, lặp lại **trong context/session hoàn toàn tách biệt**. Nếu cả hai dùng chung cookie jar, phép thử chéo role/tenant **vô giá trị**.

### 7.5. Authentication methods và phiên bản ZAP

Một môi trường có thể dùng:

- Form-based login.
- JSON/API authentication.
- Cookie/session-based state.
- Token/JWT bearer hoặc application-specific headers.
- OAuth/OIDC/SSO redirects.
- Browser-based authentication flows nếu ZAP/add-on/version hỗ trợ.
- Test-only login fixtures hoặc credential injection theo cơ chế được review.

**Không có một cấu hình login áp dụng cho mọi app**. Trong ZAP, auth/session management/users có các cơ chế theo version/context; browser-based authentication và Selenium integration có thể phụ thuộc add-on. Khi dùng MFA/SSO, chọn **test identity và phương thức đã được phép**, không đề xuất bypass CAPTCHA/MFA hoặc lấy session người dùng thật.

### 7.6. Xác định trạng thái authenticated từ response

Một kế hoạch:

~~~text
Logged-in indicator:
  GET /api/v1/profile returns fixture-specific principal identifier.
  Expected content type = application/json.
  Expected handler correlation = staging app.

Logged-out indicator:
  GET /api/v1/profile returns 401 or login redirect,
  validated against application contract.

Stop condition:
  repeated login redirects or principal mismatch.
~~~

Không dùng một regex quá rộng như `Welcome` hay chỉ status `200` để nhận login. Một WAF/captive portal cũng có thể trả HTML 200. Kiểm tra **content type, stable fixture value, handler/correlation ID** và session isolation.

### 7.7. CSRF và anti-automation không nên bị vô hiệu hóa để crawl

Trong form hoặc SPA:

- CSRF token có thể gắn với session/page state.
- Browser gửi cookies `SameSite` theo ngữ cảnh.
- Một API có thêm nonce/state parameters.
- Token rotation làm scripted replay từ history thất bại.
- CAPTCHA/MFA/challenge có thể chặn browser login.

Phương án tốt là **sử dụng luồng hợp lệ với tài khoản test**, quản lý session renewal theo cơ chế hỗ trợ và ghi `AUTH_SETUP_FAILED` nếu không thể thực hiện. **Không disable CSRF hay security controls trên production chỉ để làm cho scanner xanh**. Nếu staging dùng một test-only bypass có phê duyệt, phải ghi **nó thay đổi điều gì và kết quả không phản ánh đầy đủ production**.

### 7.8. Logout cần được loại khỏi discovery khi phù hợp

Một crawler click `Logout` ở đầu run có thể khiến phần lớn traffic sau đó chỉ là login page. Nếu ROE cho phép exclude:

~~~text
/logout
/signout
/session/revoke
/oauth/logout
~~~

Hãy thêm các endpoints có tác dụng tương đương vào **context-specific exclusion** dựa trên contract thực. Không loại tất cả đường có chữ `auth` nếu chúng chứa các API bắt buộc đánh giá. Một exclude rộng quá mức là **coverage gap**, không phải cải thiện bảo mật.

### 7.9. Phát hiện trộn session giữa users

Các tín hiệu:

| Bằng chứng | Ý nghĩa |
| --- | --- |
| Response profile cho A khi đang chạy B | Session context B không được tách |
| ZAP History ghi cookie A trong request B | Credential contamination |
| API customer B không thấy ORD-B202 | Có thể auth/permission/session fail |
| Browser có 2 tabs nhưng chung profile | Có thể chia sẻ cookie jar |
| User A/B dùng chung bearer token từ CI var | Test setup sai |

Kết luận đúng là `IDENTITY_BASELINE_FAILED`, **không** xác nhận BOLA hay authorization pass. Sửa fixture isolation rồi mới thử permission assertions.

## 8. Runbook traditional spider: một lần quét có kiểm soát

### Bước 1 — Chọn một target staging và scope đã phê duyệt

Ví dụ:

~~~text
Target: https://shop.example.test
Start URL: https://shop.example.test/help
Context: shop-staging-public
Include: /help, /catalog, /support/faq
Exclude: /logout, /admin, /api/v1/reports/export
Budget: according to ROE and staging capacity
~~~

Chỉ dùng host được phép; đừng đưa login provider/third-party domains vào context cho tiện.

### Bước 2 — Kiểm tra proxy/target health

Dùng ZAP/browser gửi một GET tới `/help`, đảm bảo:

- HTTPS/trust config phù hợp, không tắt TLS validation tràn lan.
- ZAP History hiển thị request/response của browser.
- Server trả đúng page fixture, không phải gateway login/WAF.
- Target revision/build đã được ghi.
- Không có redirect ngoài domain.

Nếu proxy bị bypass, browser automation có thể chạy và UI đẹp nhưng **ZAP không nhìn thấy request**.

### Bước 3 — Chụp route inventory trước khi chạy

~~~text
expected:
  GET /help
  GET /catalog
  GET /support/faq

forbidden:
  /logout
  /admin
  /api/v1/reports/export
~~~

Thử với inventory nhỏ, có **expected positives**, để xác minh spider và context đã hoạt động.

### Bước 4 — Thiết lập context và exclusions

Trong ZAP UI, xác định site context, include/exclude và, khi dùng account, user/session/auth. Kiểm tra bằng **match previews/tests** nếu hỗ trợ hoặc thủ công xác nhận những URL mẫu nằm trong/out scope.

### Bước 5 — Đặt budget và stop conditions

Giới hạn theo ROE: thời gian, request count, depth, concurrency, external hosts. Ghi cách dừng nếu:

- Rate limiting/429.
- 5xx tăng.
- Infinite path generation.
- Unexpected state changes.
- Out-of-scope request.

Không ép tăng threads để đạt thời lượng thấp hơn nếu gây tải bất thường cho staging.

### Bước 6 — Bắt đầu traditional Spider

Chọn Spider trong giao diện ZAP, seed URL hoặc context/user phù hợp tùy phiên bản. **Đây là chỉ dẫn khái niệm**: labels và API names thay đổi theo add-ons.

### Bước 7 — Quan sát tiến trình, không chờ đến cuối mới đọc

Theo dõi URLs discovered, requests, errors, redirect chains và response types. Nếu phát hiện `/logout` hoặc `/api/v1/reports/export` bị gửi ngoài ROE, **dừng và điều tra**, không coi đó là “coverage cộng thêm”.

### Bước 8 — Kiểm tra Site Tree và HTTP History

Tạo bảng:

| Path | Expected | Observed | Auth? | Within scope? | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| `/help` | Yes | Yes | Public | Yes | HTML page |
| `/catalog` | Yes | Yes | Public | Yes | HTML page |
| `/support/faq` | Yes | Yes | Public | Yes | Link found |
| `/api/v1/orders` | Not expected in public crawl | No | N/A | Protected | Separate run |
| `/admin` | Forbidden | No | N/A | Excluded | Expected absent |

Đừng tính `/admin` không thấy là lỗi discovery trong **run public** nếu được exclude có chủ ý.

### Bước 9 — Đối chiếu response thực

Một path có thể xuất hiện ở Site Tree chỉ do reference trong JavaScript, trong khi request thực trả 404/login. Đánh dấu:

- `REFERENCED_ONLY`
- `REQUESTED_AND_OBSERVED`
- `APP_HANDLER_REACHED`
- `AUTH_INVALID`
- `OUT_OF_SCOPE`

Chỉ phần **được đánh giá hợp lệ theo test plan** mới được tính coverage.

### Bước 10 — Xuất evidence và đóng run

Ghi run ID, ZAP version/add-ons, context/user, scope, seed URL, request budget, URL/route inventory, HTTP statuses, redirects/errors, stop reasons và evidence reference. Redact cookies, auth headers, PII trước khi chia sẻ report.

**Tuyệt đối không kết luận “DAST pass” chỉ vì traditional Spider hoàn thành.** Discovery tạo đầu vào cho passive rules và các phép thử mục tiêu đã được duyệt.

## 9. Runbook AJAX Spider/browser: thêm khả năng nhìn thấy SPA

### 9.1. Chuẩn bị browser và add-ons

Xác minh phiên bản ZAP có:

- **AJAX Spider** hoặc browser-driven discovery add-on phù hợp.
- Browser engine/driver/Selenium support tương thích hệ điều hành và runner.
- Cấu hình proxy đúng cho browser được launch.
- TLS trust cho test target mà không vô hiệu xác minh rộng.
- Headless/headed mode nếu có và phù hợp CI.
- Application scope/role/auth context đã xác minh.

Không mặc định mọi ZAP Docker image có sẵn Chromium/Firefox drivers và add-ons giống máy local. Một run không khởi động được browser là **setup failure**.

### 9.2. Chọn vùng cần browser discovery

Ví dụ:

~~~text
Approved:
  /app/orders
  /app/orders/ORD-A101
  /app/profile

Explicitly excluded:
  /app/admin/payments
  /app/orders/bulk-delete
  /app/reports/export
  /logout
~~~

Gắn role customer-A. Đừng bật “click all controls” khi app có các actions phá hủy hoặc gửi notification.

### 9.3. Kiểm tra authenticated browser trước khi crawl

1. Browser vào `/app/profile` qua ZAP.
2. `GET /api/v1/profile` trả principal A theo fixture.
3. ZAP History ghi request đúng host/headers.
4. Browser không dừng ở login/SSO page.
5. Session chưa hết hạn trong thời lượng PoC.
6. Một action `Orders` an toàn được phép và tạo API request expected.

**Nếu điều kiện này fail, chưa chạy AJAX Spider trên context ấy**. Sửa auth/session/browser proxy trước.

### 9.4. Giới hạn event interactions

Khi add-on hỗ trợ, cấu hình max duration, max states/visits, concurrency, depth, click elements hoặc exclusions theo khả năng phiên bản. Dùng app route fixtures để hạn chế:

~~~text
Allowed actions:
  click Orders tab
  open ORD-A101 detail
  filter list with static test condition

Disallowed:
  click Delete
  approve payment
  export customer data
  invite user
  logout
~~~

Nếu engine không hỗ trợ policy click đủ tinh, chọn **scripted browser journeys do người thiết kế** thay vì blind AJAX Spider.

### 9.5. Chạy và theo dõi

Kiểm tra các nhóm sự kiện:

- Client route changes.
- New XHR/fetch requests.
- Redirect chains.
- Browser console errors.
- 401/403/429/500 responses.
- New tabs/popups.
- Infinite scroll hoặc polling.
- Session/CSRF token state.

Khi thấy bất thường, dừng và ghi **reason**, không tiếp tục gửi requests chỉ vì crawler chưa đạt quota.

### 9.6. Đối chiếu UI state và network request

| UI action | Network request kỳ vọng | Đã thấy trong History? | Valid principal? |
| --- | --- | --- | --- |
| Login A | `GET /api/v1/profile` | Có | A |
| Open orders | `GET /api/v1/orders` | Có | A |
| Open ORD-A101 | `GET /api/v1/orders/ORD-A101` | Có | A |
| Filter open orders | `GET /api/v1/orders?status=open` | Có | A |
| Open admin (excluded) | Không request | Không | N/A |

Nếu browser chuyển UI state nhưng proxy History không có HTTP request, có thể là **client-side route** dùng cache, service worker hoặc browser bypass proxy. Không tự tính đã thử endpoint.

### 9.7. Kết thúc có kiểm soát

Sau run:

1. Lưu site tree/HTTP history/report được phép.
2. Ghi visited UI states và observed HTTP endpoints.
3. Kiểm tra trạng thái dữ liệu fixtures: không phát sinh mutation lạ.
4. Đánh dấu unmatched expected routes và nguyên nhân.
5. Ghi ZAP add-on/browser/driver versions.
6. Xóa/test accounts/session artifacts theo ROE.
7. Bàn giao inventory cho passive scan/targeted manual tests.

**AJAX Spider hoàn thành không tự bảo đảm mọi client route hoặc user role đã được khám phá.**

## 10. Browser automation có chủ đích khi AJAX Spider chưa đủ

### 10.1. Khi nào dùng Playwright/Selenium thay vì blind crawling?

Browser automation có thể hữu ích khi phải đi qua **một chuỗi UI được chỉ định**:

~~~text
Login with test identity A
  → open Orders
  → filter state=open
  → select fixture ORD-A101
  → open read-only detail
  → verify API responses in proxy history
  → stop before Approve/Export/Delete
~~~

So với AJAX Spider tự tìm hành động, script deterministic giúp:

- Kiểm soát **nút nào được nhấp và thứ tự**.
- Đợi chính xác một response/DOM state để giảm timing race.
- Xác minh **principal và fixture**.
- Dừng trước các controls có side effects.
- Tạo evidence lặp lại cho CI.
- Chia tests theo role/tenant mà không trộn sessions.

Đổi lại, script phải được **bảo trì theo UI selectors và state model**; nó không tự phát hiện những luồng chưa được viết kịch bản.

### 10.2. Proxy browser traffic qua ZAP

Một kiến trúc:

~~~mermaid
flowchart LR
    A["Playwright/Selenium test flow"] --> B["Test browser isolated context"]
    B --> C["ZAP proxy (approved local port)"]
    C --> D["Authorized staging app"]
    D --> C
    C --> E["HTTP History + passive alerts"]
    E --> F["Route/method/role inventory"]
    F --> G["Coverage validation and CI report"]
~~~

Nếu browser **không gửi traffic qua ZAP proxy**, UI tests vẫn có thể pass nhưng ZAP History sẽ thiếu dữ liệu. Hãy kiểm tra bằng **một positive control** trước khi chạy cả suite.

### 10.3. Playwright script minh họa cho hành trình chỉ đọc

~~~javascript
// HƯỚNG DẪN KHÁI NIỆM: chạy chỉ trong staging fixture được phép.
// Package, selectors và auth setup phải được cấu hình cho project thực.
const { chromium } = require("playwright");

(async () => {
  const browser = await chromium.launch({
    headless: true,
    proxy: { server: "http://127.0.0.1:8080" }
  });

  const context = await browser.newContext({
    // Prefer trusting the approved test CA rather than disabling TLS.
    // Use a dedicated browser context for fixture-customer-A.
  });
  const page = await context.newPage();

  try {
    await page.goto("https://shop.example.test/app/orders", {
      waitUntil: "domcontentloaded"
    });

    // A pre-established, approved test login must already be valid.
    // Never embed credentials or bypass MFA/security controls.
    const principal = await page.evaluate(async () => {
      const response = await fetch("/api/v1/profile", {
        credentials: "include"
      });
      if (!response.ok) throw new Error("AUTH_BASELINE_FAILED");
      return await response.json();
    });
    if (principal.fixtureId !== "customer-A") {
      throw new Error("PRINCIPAL_MISMATCH");
    }

    // Project-specific selectors and expected API calls.
    await page.locator('[data-testid="orders-tab"]').click();
    const [response] = await Promise.all([
      page.waitForResponse((r) =>
        r.url().includes("/api/v1/orders") &&
        r.request().method() === "GET"
      ),
      page.locator('[data-testid="load-orders"]').click()
    ]);
    if (response.status() !== 200) throw new Error("ORDERS_NOT_REACHED");

    // Do not click pay, delete, export or invite actions.
  } finally {
    await context.close();
    await browser.close();
  }
})();
~~~

**Điều kiện và giới hạn của ví dụ:**

1. `fetch` thực hiện từ browser page context, nhưng service workers, cache, proxy bypass hoặc browser settings vẫn có thể làm ZAP không nhận traffic. **Xác minh request xuất hiện trong ZAP History**, không chỉ tin callback JS.
2. Script **không tự thực hiện login**. Nếu không có pre-established fixture session, expected result phải là **AUTH_BASELINE_FAILED**, không phải “skip auth check”.
3. Nếu click `orders-tab` đã tự gửi API request, bước chờ `load-orders` ở ví dụ có thể không bắt đúng sự kiện. Với app thật, chỉ thiết lập **một hành động kích hoạt request đã biết** và đặt wait trước hành động bằng `Promise.all`.
4. Các selectors `data-testid` và field `fixtureId` là **fixtures tưởng tượng**, không phải API của một app có thật.
5. Browser trust CA phải cấu hình đúng; đừng bật `ignoreHTTPSErrors` một cách vô điều kiện cho production.
6. Đây là **mẫu ý tưởng**, không chạy/syntax-test trong bài; cần validate API và proxy behavior theo phiên bản Playwright/ZAP đang dùng.

### 10.4. Sửa timing race trong browser script

Một ví dụ an toàn hơn cho request được kích hoạt **bởi chính click**:

~~~javascript
// Fragment minh họa, chạy sau khi page/context/auth đã được setup.
const [ordersResponse] = await Promise.all([
  page.waitForResponse((r) =>
    r.url().includes("/api/v1/orders") &&
    r.request().method() === "GET"
  ),
  page.locator('[data-testid="load-orders"]').click()
]);

if (ordersResponse.status() !== 200) {
  throw new Error("ORDERS_HANDLER_NOT_CONFIRMED");
}
~~~

**HTTP 200 vẫn cần ứng dụng identity/handler evidence**. Khi API có cache, service worker hoặc SSO response, kiểm tra nội dung fixture/correlation ID. Hạn chế `waitForTimeout(5000)` cố định: nó vừa chậm vừa có thể bỏ lỡ khi server/load biến động.

### 10.5. Không dùng browser automation để bypass AuthN/AuthZ

Không tự:

- Thiết lập giả mạo cookie của user khác.
- Bỏ qua MFA/CAPTCHA của ứng dụng thật.
- Tắt CSRF.
- Nạp production session cookies vào CI.
- Cài proxy certificate giả trên máy người dùng không liên quan.
- Dùng browser automation trên tài khoản không sở hữu.

Hãy tạo **test fixtures/accounts đã được duyệt**; nếu không thể đăng nhập theo flow hợp lệ, đánh **AUTH_SETUP_INCOMPLETE** và sửa cơ chế test, không đi vòng qua security controls.

### 10.6. Tách browser contexts theo role/tenant

Một test role-separated:

~~~text
Context A:
  isolated cookies/storage
  identity: customer-A
  expected: GET /api/v1/orders/ORD-A101 → allowed

Context B:
  isolated cookies/storage
  identity: customer-B
  expected: GET /api/v1/orders/ORD-B202 → allowed

Negative authorized test:
  identity: customer-B
  target fixture: ORD-A101
  expected: access denied by application policy
~~~

Không chạy negative request thật trên dữ liệu người khác. Với stateful endpoints, chuẩn bị **cleanup/rollback**. Đặc biệt **không tính một 403 từ WAF là đã xác nhận server AuthZ**; cần evidence handler/decision theo app contract.

## 11. SPA và API: những nơi spider có thể thiếu bề mặt

### 11.1. SPA routes khác REST endpoints

Một React app có thể vào:

~~~text
/app/orders
/app/orders/ORD-A101
/app/orders/ORD-A101/history
~~~

nhưng gọi các endpoints:

~~~text
GET /api/v1/orders?status=open
GET /api/v1/orders/ORD-A101
GET /api/v1/orders/ORD-A101/events
~~~

Ghi inventory theo **UI navigation và HTTP method/path** riêng. Traditional spider có thể thấy URL root HTML nhưng không thấy APIs; AJAX Spider có thể thấy API đã gọi, nhưng **không tự biết endpoint admin chưa từng được mở**.

### 11.2. OpenAPI import bổ sung browser discovery

Nếu đội API cung cấp OpenAPI contract đã review:

~~~yaml
# Một đoạn OpenAPI 3.x giả lập, không phải schema ứng dụng thật.
openapi: 3.0.3
info:
  title: Shop staging API
  version: "test-1"
paths:
  /api/v1/orders:
    get:
      operationId: listOrders
      responses:
        "200": { description: List of authorized orders }
  /api/v1/orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema: { type: string }
      responses:
        "200": { description: Authorized order detail }
        "403": { description: Forbidden by policy }
~~~

ZAP có các add-ons/importers cho OpenAPI/REST tùy version. Import spec vào context có thể giúp **lập danh sách endpoints/parameters**; nhưng **import thành công không chứng minh endpoint đã được gọi trong đúng role/session**. Một import có thể cần base URL và test data, nên kiểm tra contract vs deployed API.

### 11.3. GraphQL: một URL có nhiều operations

~~~http
POST /graphql HTTP/1.1
Host: api.shop.example.test
Content-Type: application/json
Authorization: Bearer <TEST_FIXTURE_TOKEN>

{"operationName":"OrderSummary","query":"query OrderSummary($id: ID!) { order(id: $id) { id status } }","variables":{"id":"ORD-A101"}}
~~~

Một Spider chỉ thấy `POST /graphql` **không đồng nghĩa** đã đánh giá các queries/mutations. Inventory nên ghi:

- Operation name/type (query/mutation/subscription).
- Variables types và fixtures.
- User/role/tenant.
- Response và handler evidence.
- Mutation side-effect classification.
- Introspection/schema import chỉ khi có quyền và app cho phép.

Không tự enumerate mutation names trên production nếu ngoài ROE. Một GraphQL mutation có thể gửi email, sửa dữ liệu hoặc tạo payment.

### 11.4. WebSocket: HTTP upgrade không phải toàn nội dung

Một browser có thể mở:

~~~text
wss://shop.example.test/ws/orders
~~~

ZAP HTTP History có thể ghi handshake/upgrade, nhưng các **messages/frames** diễn ra sau đó cần quan sát riêng bằng công cụ/add-on hỗ trợ WebSocket trong version đang dùng. Khi kiểm thử:

- Xác định WebSocket scope/host.
- Dùng account fixtures đã login hợp lệ.
- Không giả định 101 Switching Protocols nghĩa auth đúng với mọi subscription.
- Phân biệt subscribe/unsubscribe/read-only với messages thay đổi trạng thái.
- Không gửi frames tùy ý ngoài ROE.
- Chỉ đếm coverage khi operation và principal có evidence.

### 11.5. Hidden endpoints và path guessing

Không nên coi việc dự đoán/brute-force hàng nghìn đường dẫn là phần mặc định của Spider. Dictionary enumeration có thể gây:

- WAF/IDS alerts, rate limiting.
- Điều kiện vi phạm ROE.
- Rác log và tải staging.
- Đánh giá sai status (soft-404).

Nếu discovery cần kiểm tra một số endpoints **đã biết từ tài liệu/app inventory**, seed **đúng những paths được phép**, không quét cả domain bằng brute force.

### 11.6. Async jobs và download links

Một UI `Export` có thể:

~~~text
POST /api/v1/reports/export    creates job
GET  /api/v1/jobs/{jobId}     polls
GET  /api/v1/reports/{id}/download  returns file
~~~

**Không cho blind crawler click Export** nếu side effect không được phê duyệt. Dùng fixtures nhỏ, job quota và cleanup; có thể import những endpoints vào inventory **without executing**. Phân biệt **discovered contract** với **executed authorized testcase**.

### 11.7. API chỉ nhận JSON POST

Traditional spider thường không thể suy:

- JSON schema của body.
- Required headers/content type.
- CSRF/session flow.
- Multi-step object creation.
- Role-specific authorization.

ZAP API import/add-ons, recorded browser traffic hoặc scripted API testcases phù hợp hơn. Mục tiêu là **request hợp lệ trong scope** để passive/targeted tests có dữ liệu đáng tin, không spam malformed POSTs.

### 11.8. Client-side service workers và caching

SPA/PWA có thể:

- Cache API responses, không gửi network request mới.
- Chuyển DOM state mà không gọi backend.
- Dùng IndexedDB/localStorage để render data.
- Gửi background sync requests sau khi page đóng.

ZAP chỉ quan sát **traffic thực đi qua proxy**. Nếu UI hiện dữ liệu từ cache, **không đánh “handler reached”**. Trong staging, có thể dùng browser profile sạch/controlled cache settings nếu được phép; cần ghi việc đó thay đổi điều kiện so với người dùng thực.

## 12. Browser/crawler response phải được diễn giải đúng

### 12.1. Status HTTP không đủ để kết luận

| Response | Có thể nghĩa là | Kiểm tra thêm |
| --- | --- | --- |
| `200 HTML` | Trang thật, SSO/login HTML hoặc soft-404 | Content type, body marker, app handler |
| `200 JSON` | API result hoặc gateway mock | Expected fixture, principal, correlation |
| `301/302` | Canonical URL, login redirect, out-of-scope | Location chain, session |
| `401` | Chưa xác thực/hết session | Positive auth baseline |
| `403` | App authorization denied hoặc WAF/CDN | Handler reached, known identity |
| `404` | Resource không có hoặc deny-by-404 | Test fixture existence, policy |
| `429` | Rate limit | Stop/backoff theo ROE |
| `5xx` | Server error, overload, gateway | Stop condition, incident owner |
| `101` | WebSocket upgrade | Frames/scope/auth riêng |

Một `403` khi user B thử đọc order A chỉ chứng minh **app AuthZ hoạt động** nếu ta biết request dùng đúng user B, object A tồn tại, request tới handler và denial đúng policy. Spider discovery không tự cung cấp đủ các bằng chứng đó.

### 12.2. Soft-404 và error page có HTTP 200

Một app trả:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<title>Page not found</title>
~~~

Nếu crawler coi đây là endpoint hợp lệ, route count bị phồng. Cần phân biệt:

- Observed URL.
- HTTP response.
- **Business-valid route**.
- App handler reached.
- Known fixture matched.

Không loại mọi 200 error-looking page bằng regex đơn giản rồi tuyên bố đã xử lý hết; có thể có nội dung trùng kiểu “not found” nhưng thực tế hợp lệ. Dùng positive controls.

### 12.3. WAF, CDN và SSO challenge

Nếu browser chạy qua SSO hoặc WAF:

~~~text
GET /api/v1/orders → 403 WAF challenge
GET /api/v1/profile → 200 SSO login HTML
~~~

Đây là **chưa đánh giá ứng dụng** nếu requests chưa tới handler, không phải “orders endpoint an toàn”. Không bypass WAF/SSO; dùng authorized test configuration hoặc ghi gap và nhờ owner xử lý.

### 12.4. Redirect và scope drift

~~~text
shop.example.test
  → login.idp.example.invalid
  → shop.example.test/callback
~~~

IDP ở host khác **không tự thuộc ROE**. ZAP có thể thấy traffic trong browser nhưng không được spider/active scan IDP. Test login theo approved SSO flow, exclude IDP khỏi attack targets; phân biệt **auth redirect observed** với **IDP authorized for scanning**.

### 12.5. Session expiry trong lúc crawl

Một run có 120 requests:

~~~text
Requests 1–40: authenticated customer-A
Requests 41–120: redirected to /login
~~~

Không thể gọi toàn bộ 120 requests là **authenticated coverage**. Cần gắn **principal validity window**, chia observed routes theo trước/sau expiry và ghi `PARTIAL_AUTHENTICATED_COVERAGE`. Chạy lại đúng account/session sau khi sửa nếu trong ROE.

### 12.6. Ảnh hưởng của rate limit đến độ tin cậy

Nếu crawler gửi quá nhanh, 429/503 sẽ làm:

- Routes có vẻ “không tồn tại”.
- Auth session lockout.
- API backend không xử lý.
- Reports chỉ phản ánh WAF/rate limit.

Theo ROE, nên dừng hoặc giảm tốc/bounded backoff, không tăng concurrency. Khi đánh giá coverage, requests bị rate limited phải **không được tính là executed business handlers**.

## 13. Đo coverage khám phá bằng kế hoạch kiểm thử, không bằng URL count

### 13.1. Bốn loại coverage cần phân biệt

| Đơn vị | Ví dụ | Điều được chứng minh |
| --- | --- | --- |
| **Route discovery** | `GET /api/v1/orders` được quan sát | Một method/path được phát hiện |
| **Identity coverage** | Route đó được gọi bằng user A đúng | Authenticated context A có evidence |
| **State/operation coverage** | `status=open` và `status=closed` | Hai UI/API states được thực thi |
| **Security assertion coverage** | B không xem được object A | Có kiểm thử policy và verdict |

Một spider có thể đạt **100% route discovery** của 10 routes mà **0% cross-tenant authorization assertions**, vì chưa tạo fixtures A/B và chưa thử negative cases.

### 13.2. Công thức đơn giản có mẫu số đúng

Giả sử team phê duyệt 20 testcases discovery trong staging, 14 case được **đánh giá hợp lệ**:

\[
\text{Valid discovery coverage}
=\frac{\text{validly evaluated planned cases}}
{\text{total planned cases}}\times100\%
=\frac{14}{20}\times100\%=70\%.
\]

**Không đếm** 200 static JS links thành 200 routes đã được evaluate. Đối với mỗi testcase, cần evidence thực đã chạy và matched expected principal/state/handler.

### 13.3. Matrix mẫu theo role và operation

| ID | Role | Route/method | UI/action | Expected | Observed | Valid? |
| --- | --- | --- | --- | --- | --- | --- |
| D01 | Public | `GET /help` | Open link | 200 HTML | 200 HTML | Yes |
| D02 | Public | `GET /catalog` | Open link | 200 HTML | 200 HTML | Yes |
| D03 | Customer-A | `GET /api/v1/profile` | Login baseline | A profile JSON | A JSON | Yes |
| D04 | Customer-A | `GET /api/v1/orders` | Open Orders | A orders list | A list | Yes |
| D05 | Customer-A | `GET /api/v1/orders/ORD-A101` | Open detail | A101 | A101 | Yes |
| D06 | Customer-B | `GET /api/v1/profile` | Login baseline | B profile JSON | Login HTML | **No** |
| D07 | Customer-B | `GET /api/v1/orders` | Open Orders | B list | 302 login | **No** |
| D08 | Support | `GET /admin/audit` | Read-only scope | Authorized sample | Not run | **No** |

Nếu report chỉ ghi “8 URLs found” mà không có **role và observed/expected**, không thể biết D06–D08 thiếu coverage.

### 13.4. Positive controls chứng minh tool đang thấy phần cần thấy

Một **positive control** trong discovery là:

~~~text
Given: authenticated customer-A test fixture
When: open safe Orders UI route via approved browser
Then:
  - GET /api/v1/profile returns A identity
  - GET /api/v1/orders reaches application handler
  - ZAP History records request
  - output contains expected test-order marker
  - no out-of-scope/destructive request occurs
~~~

Nếu thiếu một điều kiện, **đừng đánh case PASS**. Một ZAP run trả 0 alerts trong khi positive control không hoạt động không có giá trị assurance.

### 13.5. Tách “discovered”, “tested” và “verified”

Ví dụ:

~~~yaml
# Internal inventory, không phải ZAP native schema.
endpoints:
  - id: "API-ORDERS-READ"
    method: "GET"
    route: "/api/v1/orders/{id}"
    known_from: "OpenAPI"
    discovery_state: "DISCOVERED_BY_CONTRACT"
    http_observed: true
    principal_validated: true
    authz_test_evaluated: false
    security_verdict: "NOT_ASSESSED"
~~~

`http_observed: true` chỉ chứng minh đã thấy request/response, không phải mọi role/tenant permutations đã được kiểm thử.

### 13.6. Tránh phép cộng coverage khác đơn vị

Không cộng:

~~~text
10 HTML links
+ 8 SPA routes
+ 12 API method/paths
+ 3 GraphQL operations
+ 20 security assertions
= "53/53, 100% secure"
~~~

Đó là **các đơn vị khác nhau**. Hãy báo từng tầng theo **planned vs validly evaluated**, kèm critical gaps. Một route thanh toán bị bỏ qua có thể nguy hiểm hơn việc 50 trang help đã được tìm thấy.

### 13.7. Confidence của discovery

| Bằng chứng | Confidence thường phù hợp |
| --- | --- |
| String URL xuất hiện trong JS bundle | **Reference only** |
| URL có trong OpenAPI spec | **Contract-defined** |
| Spider gửi request và nhận response | **Observed request** |
| Browser đi qua đúng UI state và nhận API fixture | **Flow-confirmed** |
| Request tới handler, principal xác nhận | **Authenticated handler-confirmed** |
| Positive/negative business assertion qua đúng fixture | **Policy-evaluated** |

Đây là **thang diễn đạt**, không phải công thức độ tin cậy thống kê. Nên báo `UNKNOWN` khi không biết request đã đến app handler.

### 13.8. Coverage report phải có exclusions và stop reason

Một mẫu:

~~~yaml
discovery_summary:
  assessment_id: "ZAP-DISC-041"
  target_revision: "staging-R8"
  tool_version: "pinned-zap-version"
  add_on_versions: "recorded"
  allowed_scope:
    - "https://shop.example.test/app/**"
    - "https://api.shop.example.test/api/v1/**"
  principal: "customer-A"
  planned_cases: 20
  evaluated_cases: 14
  excluded_by_roe: 3
  not_evaluated: 6
  coverage: "PARTIAL"
  stop_reason: "session_expired_at_request_42"
  passive_alerts_observed: 2
  confirmed_vulnerabilities: "not_determined_by_discovery"
~~~

Không lấy tổng `excluded_by_roe` cộng vào `evaluated_cases` chỉ để tăng coverage. Nếu một case không thuộc scope được phép, ghi `EXCLUDED_BY_ROE` và tính mẫu số theo **bộ planned hợp lệ đã được phê duyệt**.

## 14. Discovery, Passive Scan và Active Scan: không trộn lẫn

### 14.1. Passive scan phân tích traffic đã ghi nhận

Khi browser và spiders gửi traffic qua proxy, ZAP có thể áp **passive scan rules** trên request/response:

- HTTP security headers thiếu/không đúng.
- Cookies thiếu flags theo context.
- Thông tin tiết lộ trong response headers/body.
- Một số dấu hiệu cấu hình ứng dụng.

Passive result **là detection signal**: phải xác minh policy/context; việc thiếu header trong một response có thể là intentional static resource hoặc reverse proxy config tùy hệ thống. Một số rules phụ thuộc **có traffic**: route chưa được thăm thì passive scan **không thể đánh giá response của route ấy**.

### 14.2. Active scan gửi payloads chủ động

Active scan có thể:

- Thử input variations và payloads.
- Gửi lại request nhiều lần.
- Tác động session, rate limit, state.
- Có nguy cơ kích hoạt lỗi ứng dụng hoặc tạo data side effects.

**Không bật Active Scan mặc định trong bài discovery**, đặc biệt trên các routes có payment, mutation, admin, exports hoặc dữ liệu thật. Nếu cần, thực hiện **một bước riêng**, theo **ROE active-scan cụ thể**, có fixtures/rollback, người phê duyệt và stop conditions.

### 14.3. Sự khác nhau qua một tình huống

Giả sử:

~~~http
GET /api/v1/orders/ORD-A101 HTTP/1.1
Host: api.shop.example.test
Authorization: Bearer <TEST_A_TOKEN>
~~~

Crawler browser có thể khiến request này được gửi. Passive scan có thể quan sát headers/cookies và phân tích response. **Không có bước nào tự kiểm tra user B có bị chặn khỏi ORD-A101**. Muốn xác minh object-level authorization:

- Xác minh test fixture object A tồn tại.
- Dùng identity B đã được xác thực trong context riêng.
- Gửi testcase được phê duyệt, kiểm tra handler/policy.
- Đánh verdict đúng: allowed/denied/incomplete.
- Tránh truy cập dữ liệu thật hoặc vượt phạm vi.

### 14.4. Report DAST nên tách ít nhất năm trường

~~~text
Execution: COMPLETED / FAILED / CANCELLED
Discovery coverage: COMPLETE / PARTIAL / UNKNOWN
Passive scan: FINDINGS / NO_FINDINGS / NOT_EVALUATED
Active scan: NOT_SCHEDULED / APPROVED_AND_EXECUTED / FAILED
Security decision: REVIEW / BLOCK / ALLOW / WAIVER
~~~

Nếu active scan không được phép, ghi `NOT_SCHEDULED_BY_ROE`, **không** ghi `ACTIVE_SCAN_PASS`. Nếu passive scan có 0 alert nhưng crawler chưa vào các APIs protected, không ghi `DAST_CLEAN`.

### 14.5. Kết hợp SAST để biết còn thiếu gì

Semgrep hoặc CodeQL có thể tìm route handler, custom authorization helper hoặc unsafe sinks trong source. Nhưng:

- **SAST** không tự chứng minh route đang được deploy/reachable.
- **DAST** không tự chứng minh code path chưa được gọi an toàn.
- Source route inventory từ SAST/code review có thể làm **expected coverage manifest** cho ZAP.
- ZAP HTTP history giúp xem routes từ frontend có được gọi thật.
- Cả hai phải gắn **source commit/build/deployment revision** trước khi so sánh.

Không đánh mã nguồn của commit A với DAST của deployment B là cùng phiên bản nếu không có provenance mapping.

## 15. Bằng chứng, báo cáo và triage trong ZAP

### 15.1. Site Tree/History không tự là test report chất lượng

Một ZAP session có thể chứa rất nhiều traffic:

- CSS/JS/images/CDN.
- Login redirects/IdP.
- Repeated polling.
- Health checks.
- API requests của các roles khác nhau.
- Test data created/updated.

Nếu xuất thẳng toàn History thành “toàn bộ API đã đánh giá”, có thể lẫn outside scope, PII và trùng lặp. Trước báo cáo cần **normalize/deduplicate/annotate** theo test plan.

### 15.2. Các artifact nên giữ

| Artifact | Mục đích | Cần bảo vệ |
| --- | --- | --- |
| **Run manifest** | Revision, user, scope, tool/add-ons | Không chứa secrets |
| **Site Tree/URLs** | Bề mặt được phát hiện | Redact IDs/PII |
| **HTTP history subset** | Request/response thực theo scope | Redact cookies/bodies/headers |
| **Passive alerts** | Raw detection signals | Triage TP/FP |
| **AJAX/browser progress** | UI states/events/timing | Không ghi secret screenshots |
| **Coverage matrix** | Expected vs observed vs valid | Keep method/role/context |
| **Stop/errors logs** | Timeout, login failure, WAF/rate limit | Avoid sensitive logs |
| **Policy decision** | Vì sao scan complete/partial/block | Approval/owner/expiry |

Phải giữ original raw artifact ở nơi **hạn quyền** khi chính sách yêu cầu, trong khi PR summary chỉ nên chứa **metadata an toàn** và link tới restricted evidence.

### 15.3. Một record normalized cho từng observation

~~~json
{
  "assessmentId": "ZAP-DISC-041",
  "source": "browser-assisted-crawl",
  "target": {
    "host": "shop.example.test",
    "deployment": "staging-R8"
  },
  "principal": "fixture-customer-A",
  "request": {
    "method": "GET",
    "path": "/api/v1/orders/{orderId}"
  },
  "evidence": {
    "httpObserved": true,
    "handlerConfirmed": true,
    "fixtureMatched": true,
    "responseStatus": 200,
    "rawRef": "restricted/ZAP-DISC-041/route-17"
  },
  "discoveryVerdict": "EVALUATED_FOR_THIS_ROLE_AND_STATE",
  "securityVerdict": "NOT_YET_ASSESSED"
}
~~~

Đây là **schema minh họa tự xây**, không phải native ZAP JSON. Không đưa authorization bearer/token hoặc response body dữ liệu thật vào record.

### 15.4. Phân biệt các loại alert và issue

| Tình huống | Nhóm ticket phù hợp |
| --- | --- |
| Cookie thiếu `Secure` ở response đã xác minh | Potential security finding, triage |
| ZAP browser driver không khởi động | Scanner tooling incident |
| Session A hết hạn khiến protected APIs không tới được | Discovery coverage/auth setup issue |
| Scope regex loại `/api/v1/orders` | Config/coverage gap |
| Browser click action gây dữ liệu test thay đổi ngoài plan | Safety incident/cleanup |
| API BOLA được confirmed bằng test roles A/B | Application vulnerability |
| Report upload API 403 | Integration/permission issue |

Không tạo một ticket `Critical vulnerability` chỉ từ lỗi `ZAP không mở được Chrome`. Tuy nhiên tool outage có thể là **release blocker** nếu assessment bắt buộc.

### 15.5. Dấu hiệu false positive và false negative

**False positive**: passive scan báo missing header trên resource mà policy xác định không yêu cầu hoặc proxy thực set header tại một layer chưa phản ánh trong capture; cần reviewer/evidence.

**False negative**: scanner không thấy authz bug vì **không đăng nhập đúng user**, không tới endpoint hoặc không model business object. Có thể là **coverage failure** hơn là lỗi passive rule.

**Unknown**: báo cáo không đủ dữ liệu để kết luận, ví dụ response bị WAF block. Ghi `NEEDS_INVESTIGATION`, không tự gắn FP hoặc pass.

### 15.6. Không báo “fix verified” chỉ vì không thấy URL hoặc alert

Một finding cũ biến mất khỏi report khi:

- Route bị remove thật.
- Context include/exclude thay đổi.
- Login không còn hoạt động.
- Session hết hạn.
- Crawler timeout.
- Add-on/rule bị tắt.
- Staging build khác commit.
- Finding được sửa thật.

Muốn kết luận **FIXED_VERIFIED**, cần **đúng test fixture/role/route, tool/scope hợp lệ, bug reproduction negative sau fix và regression**, không chỉ “lần này ZAP không thấy”.

## 16. ZAP Automation Framework và packaged scans trong CI/CD

### 16.1. CI discovery khác việc cho browser quét bừa trên production

Một pipeline có thể thực hiện:

~~~text
Build staging image from commit X
  → Deploy isolated staging revision X
  → Provision synthetic data/users A/B
  → Validate app health and authenticated controls
  → Start ZAP with context/scope/ROE
  → Traditional Spider for public and safe HTML
  → AJAX Spider or scripted browser journeys for approved SPA flows
  → Wait for passive processing
  → Export raw report, HTTP inventory, tool diagnostics
  → Validate discovery coverage and session identity
  → Triage signals, apply CI quality/release policy
  → Cleanup test fixtures and revoke ephemeral credentials
~~~

Điều kiện cần: **đúng deployment artifact, scope được phê duyệt, thời gian/request budget và cách thu hồi dữ liệu**. Nếu staging chưa sẵn sàng, không tự chuyển sang production.

### 16.2. ZAP Automation Framework là gì?

ZAP có **Automation Framework** (khi add-on/version hỗ trợ), dùng **plan jobs** để mô tả các bước như context/environment, spider, browser/AJAX spider, passive scan wait, report và các checks phù hợp. Kết quả phụ thuộc:

- ZAP core/add-on versions.
- Job types và parameters được cài.
- Browser/driver availability.
- Context/auth/user configuration.
- Test target/network permissions.
- Tiêu chí exit/error của từng job và CI wrapper.

Không tự cho rằng một YAML plan chạy được trên mọi ZAP image hoặc rằng mọi job type tồn tại với cùng parameter names.

### 16.3. Pseudoplan theo cấu trúc công việc

~~~yaml
# MÔ HÌNH LOGIC, KHÔNG PHẢI ZAP Automation Framework YAML chạy được.
discovery_plan:
  target: "https://shop.example.test"
  context: "shop-staging"
  authorized_role: "customer-A"
  source_deployment: "staging-R8"
  scope:
    include:
      - "/app/**"
      - "/api/v1/**"
    exclude:
      - "/logout"
      - "/api/v1/reports/export"
      - "/admin/destructive"
  jobs:
    - name: "verify-auth-baseline"
      expected_principal: "fixture-customer-A"
    - name: "traditional-spider"
      budget_ref: "ROE-readonly"
    - name: "browser-scripted-journey"
      route_fixture_ref: "customer-A-safe-orders"
    - name: "passive-processing-wait"
    - name: "export-raw-and-coverage"
    - name: "validate-evidence-and-exit-policy"
  active_scan: "NOT_SCHEDULED_BY_ROE"
~~~

Trong hệ thống thật, phải chuyển từng bước sang **job type, parameters, custom scripts và evidence validator thực được hỗ trợ**. Không chạy pseudoplan như cấu hình native.

### 16.4. Baseline packaged scan

ZAP cung cấp những packaged scans/scripts khác nhau theo distribution, chẳng hạn **baseline scan**, **full scan**, **API scan**. Tên và flags phải tra theo **ZAP version/container image**; không được coi tất cả chỉ khác report format.

Ví dụ dạng lệnh minh họa trên staging công khai trong ROE:

~~~bash
# CHỈ MINH HỌA: cần ZAP packaged scripts/image đúng version,
# target cho phép crawling và artifact directory có quyền ghi.
zap-baseline.py \
  -t https://shop.example.test \
  -J zap-baseline.json \
  -r zap-baseline.html
~~~

Những lưu ý bắt buộc:

- **Baseline scan không có nghĩa bao phủ SPA authenticated flows** hoặc mọi API.
- Packaged baseline có thể chạy spider và passive rules; crawling **vẫn gửi HTTP requests** và có thể tác động dữ liệu nếu app thiết kế các state-changing GET/forms.
- Nếu bắt buộc AJAX/browser discovery, kiểm tra option/add-on support và quyền ROE thay vì mặc định baseline scan đã chạy.
- **Full Scan** hoặc active scan không phải lựa chọn mặc định cho bước discovery; có rủi ro lớn hơn và cần ROE riêng.
- CLI exit codes của packaged scans có thể biểu diễn warnings/failures/config errors theo flags, **không đồng nghĩa security verdict**.
- Report HTML/JSON có thể phụ thuộc format/template/version; cần kiểm tra validity và nguồn gốc.

### 16.5. Automation Framework qua CLI khi được hỗ trợ

Một số môi trường chạy plan qua ZAP command-line mode với option **`-autorun`** khi Automation Framework có sẵn. Một lệnh tham khảo:

~~~bash
# PLACEHOLDER: ./zap-automation.yaml phải là plan hợp lệ của version.
# Không thực thi nếu chưa có scope, add-ons, auth, time limits.
zap.sh -cmd -autorun ./zap-automation.yaml
~~~

Đường executable `zap.sh` là ví dụ phân phối Unix; trên Windows/container đường chạy khác. **Không tự giả định `-autorun` hoạt động nếu không có Automation Framework add-on**. Trước chạy phải test plan parse, hỗ trợ job types và exit semantics trong **runner có cấu hình thật**.

### 16.6. Phân biệt passive wait và discovery done

Sau spider/browser run, passive analyzer có thể còn đang xử lý History. Một báo cáo được xuất quá sớm có thể thiếu passive alerts dù endpoints đã được thăm.

~~~text
Spider complete: 12:00:00
AJAX/browser complete: 12:01:30
Passive rule queue complete: 12:02:10
Report exported: 12:02:15
~~~

Các thời điểm chỉ minh họa. Pipeline nên có **bounded wait hoặc completion signal theo add-on version**, không mặc định sleep 2 giây là đủ hoặc đợi vô hạn. Nếu passive queue chưa xong trước timeout, ghi `PASSIVE_ANALYSIS_INCOMPLETE`.

### 16.7. Một job có nhiều trạng thái độc lập

~~~yaml
# Normalized CI report, không phải ZAP native status enum.
zap_ci_assessment:
  ci_run_id: "ci-041"
  source_commit: "abc1234"
  deployed_image_digest_ref: "sha256:<verified>"
  zap_version: "approved-version"
  context_scope: "shop-staging"
  browser_driver: "verified"
  principal: "customer-A"
  execution: "COMPLETED"
  auth_baseline: "PASS"
  discovery:
    planned_cases: 20
    evaluated_cases: 14
    status: "PARTIAL"
  passive_processing: "COMPLETED"
  passive_alerts: 2
  active_scan: "NOT_SCHEDULED"
  report: "VALID"
  quality_gate: "REVIEW_REQUIRED"
  security_verdict: "NOT_YET_DETERMINED_FOR_FULL_SCOPE"
~~~

**Một run ZAP hoàn tất** không chứng minh toàn bộ 20 cases đã được đánh giá. Pipeline cần phản ánh **quality and security dimensions** thay vì một status boolean.

### 16.8. GitHub Actions/GitLab/Jenkins integration pattern

Không có một YAML chính xác cho mọi CI host. Các bước logic:

1. Deploy staging image **truy vết được commit**.
2. Cấp secrets thử nghiệm bằng secret manager, **không cho untrusted fork job quyền cao**.
3. Chạy container/runner ZAP có version/digest pin.
4. Chạy **ROE-approved discovery** với bounded resources.
5. Lưu raw report, HTTP inventory, browser/auth diagnostics.
6. Chạy **validator riêng** về scope, auth, handler, coverage, report integrity.
7. Chạy policy gate về confirmed issues, accepted risk và gaps.
8. Upload report/summary với redaction và quyền phù hợp.
9. Cleanup fixtures, rotate/revoke ephemeral credentials.

Một job archive artifacts chạy thành công **không chứng minh ZAP discovery hợp lệ**. Nếu original spider bị timeout nhưng wrapper dùng `continue-on-error`, required gate phải vẫn coi assessment là `PARTIAL/FAILED`.

### 16.9. Khi CI/CD không có browser

Nếu runner không có browser/driver:

- Traditional Spider vẫn có thể được thực hiện nếu **ROE và ZAP distribution** hỗ trợ.
- Scripted API tests có thể tạo traffic cho ZAP proxy/passive processing.
- SPA UI coverage phải đánh `NOT_EVALUATED_BY_BROWSER`.
- Có thể bổ sung một separate browser-enabled runner đã review.
- Không báo `AJAX_SPIDER_PASS` chỉ vì crawler job bị skipped.

Một hệ thống không thể cung cấp browser cần **lựa chọn thay thế có evidence**, không tự xem một CLI scan HTML là tương đương.

## 17. Quality gate của discovery và chính sách phát hành

### 17.1. Hai cổng kiểm soát độc lập

**Cổng A — Chất lượng assessment:**

- ROE/scope được áp.
- Đúng staging revision/artifact.
- ZAP/tool/add-ons/browser versions phù hợp.
- Target health/handler reachable.
- Authentication/role baseline đạt.
- Planned discovery cases được thực thi đúng budget.
- Passive processing/report integrity đạt theo policy.
- Không có safety stop hoặc out-of-scope traffic.

**Cổng B — Kết quả bảo mật:**

- Passive/active results được triage đúng mức độ.
- Confirmed findings vượt policy không còn mở trừ khi có exception hợp lệ.
- Urgent unknowns được xử lý theo release rules.
- Risk acceptance có approval/scope/expiry.
- Fix verification đúng artifact.

Nếu assessment quality fail, **không tự kết luận không có vulnerabilities**. Nếu findings thật tồn tại, **không xóa chúng chỉ vì discovery một phần bị lỗi**.

### 17.2. Bảng quyết định minh họa

| Discovery quality | Findings | Quyết định có thể phù hợp |
| --- | --- | --- |
| Complete trong approved scope | No actionable finding | `ALLOW_IN_EVALUATED_SCOPE` |
| Complete | Confirmed high issue open | `BLOCK_SECURITY` |
| Complete | Review-only alert chưa xác minh | `REVIEW_REQUIRED` |
| Partial vì session B hết hạn | 0 alerts | `BLOCK_QUALITY/REVIEW` theo policy |
| Partial vì scope thiếu endpoint thanh toán | 1 confirmed issue khác | `BLOCK_SECURITY_AND_QUALITY` |
| Failed vì browser driver | No usable results | `BLOCK_ASSESSMENT` |
| Complete nhưng report wrong deployment | Alerts bất kỳ | `BLOCK_PROVENANCE` |
| Not scheduled vì PR event không yêu cầu DAST | No report | `NOT_SCHEDULED_FOR_EVENT`, không gọi PASS |
| Failed nhưng có approved outage waiver | Unknown security status | `WAIVER_APPROVED_WITH_GAP`, không giả đánh clean |

Những status là **schema minh họa nội bộ**, không phải ZAP official exit codes. Policy cần được tổ chức phê duyệt và thực thi nhất quán.

### 17.3. Không lấy exit code packaged script làm phán quyết duy nhất

Một ZAP packaged scan có thể trả non-zero cho **warning policy**, cũng có thể trả non-zero vì tool/config/network failure tùy flags/version. Trong CI:

1. Lưu original process exit code.
2. Kiểm tra report/diagnostics có tồn tại/valid không.
3. Xác minh scope, auth baseline, request/route coverage.
4. Phân loại raw alert vs confirmed TP/FP.
5. Áp release policy độc lập.

**“Exit 0 ⇒ ứng dụng an toàn” là sai**; **“non-zero ⇒ chắc chắn có lỗ hổng” cũng sai**.

### 17.4. Một quality gate có nhiều lý do

~~~python
# Pseudocode khái niệm, không phải ZAP implementation thật.
def evaluate_discovery(run, policy):
    quality = []
    security = []

    if run["deployment"] != run["expected_deployment"]:
        quality.append("PROVENANCE_MISMATCH")
    if run["scope_status"] != "VALID":
        quality.append("SCOPE_INVALID")
    if run["auth_baseline"] != "PASS":
        quality.append("AUTH_BASELINE_FAILED")
    if run["coverage_status"] != "COMPLETE":
        quality.append("DISCOVERY_COVERAGE_INCOMPLETE")
    if run["report_integrity"] != "VALID":
        quality.append("REPORT_INVALID")

    for finding in run.get("triaged_findings", []):
        if (finding["verdict"] == "CONFIRMED"
                and policy.blocks(finding)
                and not policy.has_valid_exception(finding)):
            security.append(finding["id"])

    return {
        "quality_reasons": quality,
        "security_reasons": security,
        "decision": (
            "BLOCK" if quality or security
            else "REVIEW_REQUIRED" if run.get("urgent_unknowns")
            else "ALLOW_IN_EVALUATED_SCOPE"
        )
    }
~~~

Hàm dùng `policy.*` chưa triển khai và không tự đọc trực tiếp ZAP report; một hệ thống thật cần schema validation, artifact signatures, setup failure taxonomy, ROE/waiver handling, and reliable policy data. Nó minh họa việc **giữ đồng thời quality và security reasons**, không return sớm làm mất những findings khác.

### 17.5. Waiver không có nghĩa là scan đã hoàn thành

Khi browser driver không hoạt động nhưng có lý do cấp thiết để release, tổ chức có thể áp một **scanner outage waiver** nếu policy cho phép. Nó phải ghi:

- Affected routes/roles/states chưa đánh giá.
- Approver có thẩm quyền.
- Source/deployment và môi trường.
- Compensating controls, expiry và recovery plan.
- Điều kiện bắt buộc chạy lại.

**Không chuyển `NOT_EVALUATED` thành `PASS`**. Một waiver cho thiếu coverage cũng không tự chấp nhận một confirmed BOLA/SQL injection trong kết quả khác.

### 17.6. Tạo PR feedback không đồng nghĩa hiện inline vulnerabilities

Một GitHub/GitLab/Jenkins pipeline có thể báo:

~~~text
ZAP discovery: PARTIAL
Authentication: customer-A valid, customer-B not established
Routes: 14/20 planned cases valid
Passive alerts: 2 unverified
Active scan: NOT SCHEDULED
Quality gate: REVIEW_REQUIRED
Evidence: restricted CI artifact ZAP-DISC-041
~~~

Đây là **PR/check summary tự thiết kế**. Không gắn một SARIF report CodeQL vào ZAP DAST traffic rồi giả có line source. Với ZAP findings chủ yếu ở **HTTP URL/method/parameter**, dùng typed HTTP evidence và tracker/DAST report phù hợp.

## 18. Chẩn đoán lỗi khi spider/browser discovery không đạt

### 18.1. Cách phân loại thay vì thử mọi nút

| Triệu chứng | Nguyên nhân khả dĩ | Bước kế tiếp |
| --- | --- | --- |
| ZAP không thấy browser traffic | Proxy bypass, profile/client config | Positive control GET qua proxy |
| Spider chỉ thấy homepage | Links không discoverable, scope hẹp | Inspect HTML, try browser/contract |
| AJAX Spider không chạy | Browser driver/add-on thiếu hoặc không tương thích | Pin/check versions, approved runner |
| Browser chỉ thấy login page | Cookie/session/SSO/CSRF sai | Fix authenticated baseline |
| API responses là HTML 200 | Login/soft-404, reverse proxy | Check content type/fixture/handler |
| Browser click không thấy XHR | Cache/service worker hoặc wrong action | Compare browser network and ZAP History |
| Request 403 liên tục | App policy hoặc WAF | Determine handler, role, ROE |
| 429/503 tăng | Budget/quota vượt khả năng | Stop, reduce concurrency theo ROE |
| URL count tăng vô hạn | Calendar/query/pagination trap | Tighten scope, normalize, cap requests |
| Unexpected emails/payments/exports | Side effect từ browser event | Stop and incident/cleanup |
| Không phát hiện GraphQL operations | Chỉ nhìn path `/graphql` | Add approved operation-level cases |
| PR check xanh nhưng report thiếu | Wrapper/`continue-on-error` che lỗi | Independent quality gate |

Không giải quyết **401 authentication failure** bằng cách gửi hàng nghìn lần password; đây là **setup failure**, không phải bài brute force.

### 18.2. Một runbook 8 bước để điều tra

1. **Kiểm tra ROE:** scope, target, accounts, prohibited actions, stop criteria.
2. **Kiểm tra target:** đúng staging revision, health/response, có redirect/WAF.
3. **Kiểm tra proxy:** known GET hiển thị trong ZAP History.
4. **Kiểm tra identity:** profile JSON/correlation khớp principal fixture.
5. **Kiểm tra context:** include/exclude và seed URLs có đúng không.
6. **Kiểm tra tool/browser:** ZAP core/add-on/browser driver version, logs, timeout.
7. **Kiểm tra inventory:** expected route/role/state vs observed; phân loại gaps.
8. **Sửa nguyên nhân nhỏ nhất và retest:** không vô hiệu auth/CSRF hoặc mở rộng scope ngoài ROE.

### 18.3. Một sample incident record

~~~yaml
incident:
  assessment: "ZAP-DISC-041"
  component: "browser-discovery"
  target: "shop-staging-R8"
  principal: "fixture-customer-A"
  symptom: "AJAX Spider crawled only login page"
  observed:
    authenticated_profile_request: "302 /login"
    scope: "valid"
    proxy_visibility: "pass"
  root_cause_status: "AUTH_SETUP_FAILED"
  affected_planned_cases: 12
  security_conclusion: "NOT_EVALUATED_FOR_PROTECTED_SCOPE"
  owner: "QA automation and AppSec"
  evidence_ref: "restricted/incident/ZAP-DISC-041"
~~~

**Không đưa password, cookies, tokens hoặc response PII vào incident.** `302 /login` là bằng chứng chính xác hơn câu “ZAP không hoạt động”.

### 18.4. Lỗi con người: nhầm authentication với authorization

Một request nhận `403` có thể vì user **không có quyền vào admin** (đúng) hoặc vì browser **chưa login**, WAF chặn, CSRF thiếu, tenant context sai. Cần:

- Positive control A→A/B→B.
- Request identity đúng role.
- Target object thuộc fixture.
- Application handler/decision evidence.
- Expected result theo policy.

Chỉ sau đó mới phân loại negative permission test. **Spider không thể tự suy business ownership** từ một HTTP status.

### 18.5. Retry không chữa sai cấu hình

- Browser driver missing → cài/config đúng phiên bản.
- Scope regex sai → sửa include/exclude, test fixtures.
- Token expired → tái xác thực bằng flow được phép.
- API 429 → giảm request rate hoặc dừng theo ROE.
- ZAP report invalid → sửa exporter/format.
- UI route chưa được viết script → bổ sung deterministic journey.
- Static HTML link chưa được crawler thấy → kiểm tra seed/parser.

**Đừng chạy lại 100 lần cùng một config sai** hoặc tăng tốc độ khi server đã trả 429.

## 19. Kịch bản nhiều vai trò và trạng thái có kiểm soát

### 19.1. Tại sao cần tách các lượt discovery?

Một giao diện có thể khác nhau theo identity và role:

~~~text
Public:          /help, /catalog
Customer-A:      /app/orders, /app/profile
Customer-B:      /app/orders, /app/profile
Support:         /support/tickets, /support/customer-view
Admin:           /admin/audit, /admin/settings
~~~

Nếu AJAX Spider chỉ chạy với customer A, không thể suy ra UI của support/admin. Nhưng dùng một browser profile cho mọi roles có thể gây **session contamination**, còn quét admin chưa được phê duyệt có rủi ro lớn. **Mỗi role cần test plan, context/session riêng, chỉ khi thuộc ROE.**

### 19.2. Phân hoạch runs theo quyền

| Run | User | Scope | Hành động được phép | Cấm |
| --- | --- | --- | --- | --- |
| PUBLIC-01 | Anonymous | Public HTML | Đọc links | Mutations/checkout |
| CUSTOMER-A-01 | Fixture A | Orders/profile A | Read fixtures A | Delete/export/payment |
| CUSTOMER-B-01 | Fixture B | Orders/profile B | Read fixtures B | Delete/export/payment |
| SUPPORT-01 | Fixture support | Read-only support subset | View synthetic cases | Edit users |
| ADMIN-01 | Chỉ nếu ROE riêng | Limited audit routes | Approved read-only audit | Settings/keys change |

Không giả định phải chạy admin spider cho mọi app; việc này cần quyền và phê duyệt riêng.

### 19.3. Object-level authorization không tự được chứng minh bằng crawl

Sau khi browser discovery thấy route `GET /api/v1/orders/{orderId}`, lập:

| Principal | Object | Expected | Loại kiểm |
| --- | --- | --- | --- |
| Customer A | ORD-A101 | Allow | Positive baseline |
| Customer B | ORD-B202 | Allow | Positive baseline |
| Customer A | ORD-B202 | Deny by policy | Cross-tenant negative |
| Customer B | ORD-A101 | Deny by policy | Cross-tenant negative |
| Support | ORD-A101 | Theo ROE/policy | Role-specific |
| Anonymous | ORD-A101 | Unauthenticated denied | AuthN baseline |

Chỉ dùng **synthetic fixtures**, không enumeration ID thật. Một deny response chỉ phản ánh **server policy** nếu identity, object existence và handler được xác minh; WAF/SSO denial không đủ.

### 19.4. UI có control nhưng operator không được phép click

~~~text
Order details:
  view          → approved
  history       → approved
  cancel        → excluded
  refund        → excluded
  approve       → excluded
  export        → excluded
  delete        → excluded
~~~

Crawler có thể **phát hiện control** nhưng không được thực thi mutation trong discovery run. Một normalized record:

~~~yaml
operation:
  route: "/api/v1/orders/{orderId}/refund"
  method: "POST"
  discovery: "SEEN_IN_UI_CONTRACT"
  execution: "NOT_PERMITTED_FOR_THIS_RUN"
  security_test: "REQUIRES_SEPARATE_APPROVED_FIXTURE"
~~~

Không tính `SEEN_IN_UI_CONTRACT` thành `POST handler evaluated`.

### 19.5. Xác minh không có side effects bất ngờ

Trước và sau scan, kiểm tra counters/fixture state đã chọn:

~~~text
Before:
  test_orders: 3
  test_invoices: 0
  sent_test_notifications: 0

After:
  test_orders: 3
  test_invoices: 0
  sent_test_notifications: 0
~~~

Đây là **chỉ tiêu QA minh họa**, không phải cách duy nhất. Nếu có mutation ngoài dự kiến: **stop, investigate, cleanup, incident record**, không tiếp tục để tăng coverage.

### 19.6. Khi fixture bị thay bởi job khác

Một API có thể trả 404 vì fixture đã bị test song song sửa/xóa. Kết luận là `TEST_DATA_UNAVAILABLE`, không phải “authorization pass” hay “route biến mất”. Dùng namespace riêng cho mỗi run, giới hạn concurrent mutation và giữ fixture consistency.

### 19.7. Deep links trong SPA có preconditions

Route `/app/orders/ORD-A101` có thể hoạt động khi đi từ list nhưng thất bại khi mở tab mới do client router/server fallback hoặc cached state. Crawler nên ghi **preconditions và visited UI states**, không tự gán vulnerability cho mọi navigation fail. Nếu không thể gọi API expected, ghi **coverage gap**.

### 19.8. Kết luận đúng cho một run theo scope

~~~yaml
run:
  id: "CUSTOMER-A-01"
  target: "staging-R8"
  scope: "authorized customer-A read-only flows"
  authentication: "PASS"
  browser_visibility: "PASS"
  planned_cases: 8
  valid_cases: 8
  side_effect_check: "PASS"
  verdict: "COMPLETE_FOR_CUSTOMER_A_SCOPE"
  overall_application_security: "NOT_DETERMINED"
  other_roles:
    customer_B: "SEPARATE_RUN_REQUIRED"
    support: "OUTSIDE_THIS_RUN"
~~~

**Hoàn thành cho một role/scope** là kết luận hữu ích có giới hạn, không được nâng thành “DAST toàn ứng dụng đã hoàn thành”.

## 20. Case study: traditional spider thấy login, browser mới thấy API Orders

### 20.1. Bối cảnh giả định

Ứng dụng `shop.example.test` có React SPA, backend Java/Spring REST, hai test accounts A/B, và staging revision `R8`. ROE chỉ cho **read-only discovery**, không cho `POST /api/v1/reports/export` vì nó tạo job và dữ liệu. CI có ZAP và browser engine khi add-on/driver phù hợp.

Mục tiêu: **khám phá vùng Orders/Profile**, đo độ bao phủ có chứng cứ và đưa traffic cho passive scan, không chạy active scan hoặc thao tác thanh toán.

### 20.2. Planned testcase matrix

| ID | Role | Method/path | Bước | Expected |
| --- | --- | --- | --- | --- |
| C01 | Public | `GET /` | Open homepage | 200 HTML |
| C02 | Public | `GET /help` | Follow link | 200 HTML |
| C03 | Public | `GET /catalog` | Follow link | 200 HTML |
| C04 | A | `GET /api/v1/profile` | Auth baseline | A principal |
| C05 | A | `GET /api/v1/orders` | Click Orders | A orders |
| C06 | A | `GET /api/v1/orders/ORD-A101` | Open detail | A101 |
| C07 | B | `GET /api/v1/profile` | Auth baseline | B principal |
| C08 | B | `GET /api/v1/orders` | Click Orders | B orders |
| C09 | B | `GET /api/v1/orders/ORD-B202` | Open detail | B202 |
| C10 | A | `GET /api/v1/orders/ORD-B202` | Separate authorized policy test | Deny at app |
| C11 | B | `GET /api/v1/orders/ORD-A101` | Separate authorized policy test | Deny at app |
| C12 | Any | `POST /api/v1/reports/export` | **Do not execute** | Excluded by ROE |

**Lưu ý:** C10/C11 là **authorization tests sau discovery**, không phải tests mà AJAX Spider tự tạo được đáng tin. C12 phải **không chạy** trong cả public và authenticated crawl.

### 20.3. Traditional Spider lần đầu

Crawler bắt đầu tại `/` và thấy:

~~~text
GET /            → 200 HTML
GET /help        → 200 HTML
GET /catalog     → 200 HTML
GET /login       → 200 HTML
~~~

Không thấy `/api/v1/orders`. Lý do khả dĩ: frontend Orders dùng JavaScript + browser state, không có static anchor. **Kết luận:** public HTML scope đạt, nhưng **protected SPA coverage chưa thiết lập**, không phải “0 API findings”.

### 20.4. Browser crawl lần hai mất session

AJAX Spider mở Orders nhưng request:

~~~http
GET /api/v1/orders HTTP/1.1
Host: shop.example.test
Cookie: <expired-test-session>
~~~

Nhận:

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

Site Tree có thể chứa route Orders, nhưng principal A **không hợp lệ**, handler Orders **không được đánh giá**. Phân loại `AUTH_BASELINE_FAILED`, C04–C06 `NOT_EVALUATED`, không tăng valid coverage count.

### 20.5. Sửa cấu hình mà không vô hiệu cơ chế bảo vệ

Team thực hiện:

1. Login qua **approved test account A**.
2. Thiết lập ZAP context/session/browser mechanism theo version.
3. Xác nhận `GET /api/v1/profile` trả fixture A.
4. Xác nhận request/response xuất hiện trong ZAP History.
5. Giữ CSRF/SSO đúng chức năng, không bypass production controls.
6. Dùng scripted browser journey mở Orders và ORD-A101.
7. Giữ exclude `/reports/export` và tất cả mutation buttons.

Không dùng token thật hoặc brute force credentials để chữa login flow.

### 20.6. Browser hoạt động đúng cho A

~~~text
GET /api/v1/profile          → 200 JSON, fixture A
GET /api/v1/orders           → 200 JSON, A orders
GET /api/v1/orders/ORD-A101  → 200 JSON, A101
~~~

**200 chưa đủ**: team phải xác minh response fixture và handler/correlation ID. ZAP History chỉ là một lớp evidence.

### 20.7. B cần session riêng

Khi chạy test B, một browser profile vô tình tái sử dụng cookie A:

~~~text
Requested: customer-B baseline
Observed:  profile.fixtureId = customer-A
Verdict:   IDENTITY_MISMATCH / INVALID_B_RUN
~~~

Không lấy response A làm bằng chứng “B đã truy cập dữ liệu A”; đây là **test setup sai**. Tạo isolated browser context/session B, xác minh B→B rồi mới thực hiện B→A negative testcase với ROE riêng.

### 20.8. Passive findings là ứng viên

Sau discovery hợp lệ, ZAP có thể báo:

~~~yaml
# Sample observations, không phải ZAP native output.
passive_observations:
  - id: "ZAP-PASSIVE-01"
    category: "missing response security header"
    route: "/app/orders"
    verdict: "NEEDS_REVIEW"
  - id: "ZAP-PASSIVE-02"
    category: "cookie attribute"
    route: "/login"
    verdict: "NEEDS_REVIEW"
~~~

Chưa có TP/FP. **Không coi passive alerts là bằng chứng BOLA** vì BOLA cần kiểm thử policy với test identities/fixtures.

### 20.9. Coverage cuối run

Giả sử team đo:

| Nhóm | Planned | Valid | Diễn giải |
| --- | ---: | ---: | --- |
| Public C01–C03 | 3 | 3 | Traditional Spider đủ |
| Customer A C04–C06 | 3 | 3 | Browser flow hợp lệ |
| Customer B C07–C09 | 3 | 2 | Một case timeout |
| Cross-user C10–C11 | 2 | 0 | Chưa chạy test riêng |
| Export C12 | Excluded | 0 | Không thuộc ROE |

Các cases C01–C11 là 11 planned in-scope items, trong đó 8 valid:

\[
\frac{8}{11}\times100\%\approx72{,}7\%.
\]

**72,7% không có nghĩa “72,7% ứng dụng an toàn”**; chỉ là **tỷ lệ planned cases có evidence hợp lệ**. C12 không được thực thi và được ghi excluded, không cộng vào mẫu số.

### 20.10. Báo cáo gate có giới hạn

~~~yaml
# Internal summary minh họa.
assessment:
  id: "ZAP-DISC-042"
  deployment: "staging-R8"
  traditional_spider: "COMPLETE_FOR_PUBLIC_SCOPE"
  browser_spider: "PARTIAL_FOR_AUTHENTICATED_SCOPE"
  planned_in_scope_cases: 11
  valid_cases: 8
  excluded_by_roe: ["C12_EXPORT"]
  passive_alerts: "TWO_NEED_REVIEW"
  active_scan: "NOT_SCHEDULED"
  security_testing_missing:
    - "customer-B route"
    - "cross-user authorization C10/C11"
  release_assessment: "REVIEW_REQUIRED_BY_EXAMPLE_POLICY"
  owners: ["QA automation", "API authz owner", "AppSec"]
~~~

**Không báo “ZAP PASS” chung chung**. Public discovery có thể đủ, authenticated coverage vẫn partial, và authorization assertions còn thiếu.

### 20.11. Bài học rút ra

- Traditional spider phù hợp links HTML, nhưng có thể bỏ lỡ SPA interactions.
- Browser crawl giúp quan sát XHR/fetch, không tự bảo đảm authentication.
- URL discovered/HTTP 200 không đủ để tính coverage theo role/handler.
- Excluded destructive operations **không được vô tình chạy**.
- Passive findings phải triage; AuthZ cần cases riêng.
- CI giữ cả **valid observations và gaps**, không tạo false clean khi scan partial.

## 21. PoC 10 bước: chứng minh spider và browser discovery thật sự có ích

### Bước 1 — Ghi mục tiêu và điều cấm trước khi chạy

~~~yaml
# PoC manifest minh họa, không phải ZAP Automation Framework file.
purpose: "Compare traditional and browser-assisted discovery"
target: "https://shop.example.test"
deployment: "staging-R8"
authorization: "owner-approved staging ROE"
accounts: ["fixture-customer-A", "fixture-customer-B"]
allowed:
  - "safe read-only HTML navigation"
  - "approved customer orders UI"
  - "authorized synthetic A/B testcases"
forbidden:
  - "real users/customer data"
  - "destructive admin actions"
  - "bulk exports or actual payments"
  - "active scan without separate approval"
budget: "specified in approved ROE"
output: "route-role inventory + redacted ZAP evidence + coverage"
~~~

Nếu thiếu ROE hoặc target không phải staging được duyệt, không chạy. **Không bắt đầu từ một domain không rõ chủ sở hữu**.

### Bước 2 — Lập inventory có ground truth

Tạo danh sách expected routes/UI states trước khi xem ZAP output:

~~~text
GET /help                Public HTML
GET /catalog             Public HTML
GET /api/v1/profile      Auth baseline per user
GET /api/v1/orders       Authenticated list
GET /api/v1/orders/{id}  Object detail for fixture
POST /graphql            Only approved query operations
GET /app/orders          SPA UI navigation
POST /api/v1/reports/export  explicitly excluded (not executed)
~~~

Các paths/methods phải phản ánh **application contract của fixture**, không phải tự đoán. Tách **required planned cases**, **optional** và **excluded by ROE**.

### Bước 3 — Pin công cụ và môi trường

Ghi:

~~~text
ZAP core version:
Spider add-on version:
AJAX Spider add-on version:
Selenium/browser driver version:
Browser name/version:
Runner/container digest:
Application deployment digest:
Target host/scheme:
Context name and include/exclude:
User fixture/secrets reference:
Request/duration/concurrency budget:
Date and responsible owner:
~~~

Nếu muốn so traditional với AJAX, nên dùng **same deployed artifact/scope/identity**, nhưng có thể khác engine/driver cost. Khi thiếu một add-on ở runner, đánh **NOT_AVAILABLE**, không tự coi test passed.

### Bước 4 — Kiểm tra connectivity và basic scope

- Mở `GET /help` qua ZAP proxy bằng browser.
- Xác nhận History có request đúng target.
- Xác nhận response là nội dung fixture thật, không phải login/WAF/soft-404.
- Test include/exclude với vài URLs ngoài scope.
- Chốt stop conditions.

Nếu ngay positive public route không hiện History, cần **sửa proxy/network/TLS** trước khi chạy crawler.

### Bước 5 — Traditional spider public fixture

Chạy trên `/help` và `/catalog` với budget nhỏ; ghi:

- Seed, context, depth/duration/request count.
- URLs discovered/observed.
- Unexpected redirects/errors.
- Out-of-scope requests (mong đợi: không).
- So expected public route inventory.

**Không đánh traditional FAIL chỉ vì nó không chạy được JavaScript-heavy SPA** nếu use case/trọng số ban đầu là public HTML discovery; ghi limitation.

### Bước 6 — Auth baseline customer A và B

Đăng nhập hợp lệ vào account A trong browser context riêng; xác minh `GET /api/v1/profile` và fixture A-owned order. Làm tương tự cho B trong context B độc lập.

Nếu browser B mang principal A, đánh `IDENTITY_SETUP_FAILED`. Không chạy cross-user negative assertions khi chưa có valid positive baselines.

### Bước 7 — AJAX Spider/browser journey cho SPA

Chọn một trong:

- AJAX Spider khi engine có khả năng kiểm soát actions đủ chặt theo ROE.
- Playwright/Selenium scripted journey khi phải tránh mutation controls.

Quan sát:

- SPA routes visited.
- GET requests do browser tạo.
- HTTP history và content type.
- Authenticated principal.
- Timing/JS console errors.
- Out-of-scope traffic và side effects.

Đừng tự tăng browser concurrency khi staging trả 429 hoặc có unexpected mutations.

### Bước 8 — Đối chiếu OpenAPI/GraphQL/WS gaps

Nếu inventory có REST endpoint không gắn UI:

- Import/đọc contract OpenAPI bằng cách được phép và supported ZAP add-on.
- Ghi `DISCOVERED_BY_CONTRACT` khác `REQUESTED_AND_OBSERVED`.
- Với GraphQL, chỉ thực hiện **approved query operations** trên fixtures, không chạy mutations bị cấm.
- Với WebSocket, ghi handshake/frames khi add-on hỗ trợ và theo ROE.
- Không brute-force hidden paths.

Tạo coverage matrix theo **method+route+role+state**, không theo tổng URLs.

### Bước 9 — Inject failure paths an toàn

| Test ID | Injection trên fixture/runner | Expected |
| --- | --- | --- |
| P01 | Browser proxy bypass | `TRAFFIC_NOT_OBSERVED` |
| P02 | Session fixture expired | `AUTH_BASELINE_FAILED` |
| P03 | ZAP context regex loại API | `COVERAGE_GAP` |
| P04 | AJAX driver unavailable | `BROWSER_SETUP_FAILED` |
| P05 | Calendar infinite path | Request cap/stop |
| P06 | 429 from mock staging | Backoff/stop, partial |
| P07 | UI click thử nút mutation giả | Action blocked by approved flow |
| P08 | ZAP report deliberately truncated | `REPORT_INVALID` |
| P09 | Wrong deployment revision | `PROVENANCE_MISMATCH` |
| P10 | Passive processing incomplete | `PASSIVE_INCOMPLETE` |
| P11 | Browser principal A reused for B | `IDENTITY_MISMATCH` |
| P12 | API-only route absent UI | `KNOWN_NOT_EXECUTED` |

Tất cả injections **chỉ trên synthetic environment/mocks**, không làm hỏng production, chặn user thật hoặc vượt ROE.

### Bước 10 — Chốt PoC và quyết định ứng dụng

~~~text
PoC target/revision:
Approved scope and exclusions:
ZAP core/add-ons/browser versions:
Traditional spider expected/observed:
AJAX/browser expected/observed:
Authentication/principal validity:
REST/GraphQL/WebSocket known gaps:
Planned vs valid cases:
Safety/side-effect results:
Passive processing and alerts:
Active scan status: NOT_SCHEDULED unless explicitly approved
Raw report integrity and restricted refs:
Failure-path test outcomes:
Performance/request budget:
Result: PASS_FOR_SCOPE / PARTIAL / FAIL / NEEDS_REVIEW
Owners and next actions:
~~~

Một PoC có `PARTIAL` là kết quả trung thực khi browser chưa vào một route bắt buộc. Không cần ép tuyên bố PASS bằng cách bỏ case khỏi planned set sau khi thấy kết quả.

## 22. Bài tập tình huống và gợi ý đáp án

Mỗi tình huống sau là **giả định để luyện kỹ năng**, không yêu cầu thử trên ứng dụng thật. Hãy xác định: **phương pháp discovery phù hợp, tình trạng evidence và hành động tiếp theo**.

### Tình huống A — Traditional Spider chỉ thấy trang chủ

SPA có nút `Orders` dùng JavaScript. ZAP traditional spider tìm 3 HTML links và không thấy `/api/v1/orders`.

**Gợi ý:** Đây có thể là limitation của traditional crawler, không chứng minh API không tồn tại. Dùng AJAX Spider hoặc scripted browser journey được phép, xác nhận HTTP traffic và handler.

### Tình huống B — AJAX Spider chạy nhưng không có browser driver

CI log báo browser launch failed; pipeline vẫn xuất một JSON rỗng.

**Gợi ý:** `BROWSER_SETUP_FAILED`, không phải zero findings. Kiểm tra ZAP/add-on/driver versions và image, không tự ghi SPA coverage complete.

### Tình huống C — Browser mở được UI nhưng ZAP History không có request

Playwright chạy xanh, page hiển thị Orders, trong ZAP không có traffic.

**Gợi ý:** Kiểm tra browser proxy, service worker/cache và positive control. `UI_AUTOMATION_PASS` khác `ZAP_TRAFFIC_OBSERVED`. Không tính backend route evaluated.

### Tình huống D — Profile API trả 200 trang login

`GET /api/v1/profile` trả 200 HTML với chữ “Sign in”.

**Gợi ý:** Auth baseline thất bại; không kết luận user authenticated bằng status 200. Xác minh content-type, expected JSON fixture ID, handler/correlation.

### Tình huống E — Crawler click Logout

Sau 15 requests, spider click `/logout` rồi các routes còn lại redirect login.

**Gợi ý:** Exclude logout theo ROE, xác thực lại fixture và chạy lại. Coverage sau logout không tính authenticated; không gọi scan clean.

### Tình huống F — Hai browser tabs dùng chung cookie jar

Team thử user A và B trên hai tabs cùng profile. Request B thực tế mang identity A.

**Gợi ý:** `IDENTITY_MISMATCH/SETUP_INVALID`. Dùng isolated contexts, profile baselines A/A và B/B trước khi xét B→A policy.

### Tình huống G — Crawler thấy 403 nên báo “AuthZ PASS”

User B truy cập ORD-A101, nhận 403 từ WAF ở edge.

**Gợi ý:** WAF denial không chứng minh application object-level policy. Cần handler reached, principal B, fixture object A tồn tại và approved policy assertion.

### Tình huống H — Calendar tạo 100.000 URLs

Spider đi từ `/calendar?date=...` tới mỗi ngày tiếp theo không dừng.

**Gợi ý:** Crawl trap. Dừng theo budget, thêm exclusions/canonicalization và representative seed dates. URL count lớn không là evidence coverage lớn.

### Tình huống I — React route đổi nhưng không có network request

Browser vào `/app/orders/ORD-A101` nhưng data lấy từ service worker cache.

**Gợi ý:** UI state visited, **backend request not observed**. Kiểm tra network/cache/handler trước khi ghi route evaluated; dùng profile sạch trong staging nếu được phép.

### Tình huống J — GraphQL chỉ hiện một URL

Site Tree thấy `POST /graphql`, product có 30 operations.

**Gợi ý:** Một path không là 30 operation coverage. Dùng approved GraphQL schema/operation fixtures, lưu operation name/type/role và mutation side effects.

### Tình huống K — WebSocket upgrade 101 được tính “toàn bộ socket an toàn”

ZAP ghi `101 Switching Protocols` cho `/ws/orders`, không ghi messages.

**Gợi ý:** Chỉ chứng minh handshake, chưa có frame/subscription/security assertions. Dùng WebSocket inspection khi được add-on/ROE cho phép, phân biệt message types.

### Tình huống L — OpenAPI import có 40 endpoints

Đội ngũ nói ZAP đã “thử 40 endpoints” vì importer hiển thị 40 paths.

**Gợi ý:** `DISCOVERED_BY_CONTRACT` khác `REQUESTED_AND_HANDLER_EVALUATED`. Cần requests hợp lệ theo method/role, so response với fixtures.

### Tình huống M — HTTP 200 “Page not found”

SPA fallback trả HTML 200 cho mọi đường sai và ZAP báo hàng nghìn discovered pages.

**Gợi ý:** Soft-404; normalize/dedup và phân biệt referenced/observed/valid business route. Không tăng coverage vì status 200.

### Tình huống N — Browser click Delete trong discovery

Một UI button tên “Remove test order” xóa fixture dù run chỉ được duyệt read-only.

**Gợi ý:** Stop ngay, kiểm tra side effects/cleanup, ghi safety incident. Chọn deterministic automation, tránh blind click, review ROE trước run tiếp.

### Tình huống O — Crawler click “Preview” tạo export job

Preview invoice trông read-only nhưng backend tạo async export.

**Gợi ý:** UI label không chứng minh an toàn. Review HTTP/action contract, exclude hoặc dùng fixture và quota/rollback nếu được phê duyệt; không click tự do.

### Tình huống P — ZAP baseline không thấy API protected

Packaged baseline scan trên homepage tạo một report không alerts; protected dashboard yêu cầu login.

**Gợi ý:** Baseline public không bao phủ auth APIs. Cần context/user hoặc scripted browser flow được phép; báo `PROTECTED_SCOPE_NOT_EVALUATED`.

### Tình huống Q — Session hết hạn nửa chừng

Request 1–30 authenticated; 31–100 redirect login.

**Gợi ý:** Coverage authenticated chỉ tính các cases thực được xử lý trước expiry; đánh `PARTIAL`, sửa session renewal và rerun đúng scope. Không nói 100 requests đều là protected coverage.

### Tình huống R — CDN/SSO ngoài scope

Crawler theo redirect tới identity provider rồi liệt kê URLs của IDP.

**Gợi ý:** Không mở rộng ROE sang third-party. Dừng crawler trên host ngoài scope, cấu hình context và login flow an toàn; chỉ test app đã được cấp phép.

### Tình huống S — Rate limit 429 tăng đột ngột

AJAX Spider tạo nhiều concurrent requests; API trả 429 hàng loạt.

**Gợi ý:** Dừng hoặc giảm tốc trong request budget, không tăng concurrency. Ghi `RATE_LIMITED_PARTIAL`, không tính 429 là app handler security verdict.

### Tình huống T — Passive scan chưa xử lý xong

Spider job hoàn tất; automation xuất report ngay khi passive queue vẫn còn.

**Gợi ý:** `PASSIVE_ANALYSIS_INCOMPLETE`; cần bounded wait/completion signal và evidence. Discovery done khác passive done.

### Tình huống U — Report sai deployment

CodeQL quét commit B; ZAP browser crawl staging chạy image từ commit A.

**Gợi ý:** Provenance mismatch. Liên kết source→build/image digest→deployment→ZAP run trước khi kết luận release B đã được đánh giá.

### Tình huống V — Token xuất hiện trong HTTP report

ZAP full HTTP history chứa bearer token và session cookies; bot đính lên PR public.

**Gợi ý:** Security/privacy blocker. Ngưng chia sẻ, redact, restricted storage, rotate nếu credential thật đã lộ, review access/retention và update exporter.

### Tình huống W — SPA flow thành công nhưng BOLA vẫn tồn tại

User A mở đơn A và ZAP thấy requests đúng. Đội nói “API authz secure”.

**Gợi ý:** A→A positive không kiểm tra B→A negative. Cần approved A/B fixtures, separate session contexts và server AuthZ assertions. Spider không tự xác minh BOLA.

### Tình huống X — Không thấy URL sau khi thêm exclude

Finding cũ ở `/api/v1/orders` biến mất sau khi context regex bị thu hẹp.

**Gợi ý:** Coverage/config drift, không phải fix. Không đóng ticket; khôi phục scope/verify và retest đúng deployment.

### Tình huống Y — Team coi active scan là “thêm discovery an toàn”

Vì AJAX Spider ít paths, team định bật active scan trên staging có thao tác thanh toán thật.

**Gợi ý:** Không. Active scan có payloads và side effects, cần ROE riêng. Để tăng discovery, xem auth/JS/API contract/scripted journeys trong scope đã duyệt.

### Tình huống Z — CI báo PASS dù browser bị skipped

Runner không cài browser, AJAX job skipped, nhưng publisher chỉ kiểm tra report file từ traditional Spider có tồn tại.

**Gợi ý:** `BROWSER_DISCOVERY_NOT_EVALUATED` nếu SPA scope bắt buộc. Required gate phải kiểm tra stage skipped/cancelled, planned cases, auth và artifact validity, không chỉ file tồn tại.

## 23. Checklist trước, trong và sau khi khám phá ứng dụng

### 23.1. Phạm vi và an toàn

- [ ] Target và staging revision do chủ sở hữu cho phép, không nhầm production.
- [ ] ROE ghi rõ hosts, paths, accounts, actions, giờ chạy và request budget.
- [ ] Có người chịu trách nhiệm, kênh báo sự cố và stop conditions.
- [ ] Context include/exclude và host allowlist được test bằng URL fixtures.
- [ ] Logout, destructive/admin/payment/export routes được loại nếu không được phép.
- [ ] Không xem mọi GET là read-only hoặc click “Preview” là an toàn.
- [ ] Có cleanup/rollback với test data và đối chiếu state trước/sau.
- [ ] Không vô hiệu MFA/CSRF/WAF trên production để crawl.
- [ ] Không dùng customer IDs, production credentials hoặc data thật.
- [ ] Out-of-scope redirects/CDN/SSO không được spider/active scan.
- [ ] Không chạy active scan nếu chỉ có ROE cho discovery.

### 23.2. Chuẩn bị ZAP và browser

- [ ] Ghi ZAP core/add-on versions, browser/driver và runner image digest.
- [ ] Traditional Spider/AJAX Spider/Automation Framework features có thật ở version đã pin.
- [ ] Browser/proxy/TLS được cấu hình và kiểm tra bằng positive fixture.
- [ ] Target health và app handler được xác nhận, không chỉ thấy SSO/login page.
- [ ] Auth/user/session/context phù hợp với môi trường.
- [ ] Các user/roles chạy trong browser contexts cô lập.
- [ ] CSRF/session renewal được thực hiện theo flow hợp lệ khi cần.
- [ ] Có route inventory và expected cases trước khi xem tool output.
- [ ] Browser-only execution có positive control trong ZAP History.
- [ ] Cấu hình request duration, depth, concurrency và crawler trap protections.
- [ ] Biết cách dừng khi 429/5xx, out-of-scope hoặc side effects.

### 23.3. Traditional Spider

- [ ] Seed URL đúng domain, path và context.
- [ ] HTML links/forms được khám phá theo expectation của fixture.
- [ ] URLs không nằm trong ROE không bị gửi request.
- [ ] Site Tree được đối chiếu với HTTP History.
- [ ] Không tính static link reference thành handler-executed testcase.
- [ ] Không coi trang `/login` là protected API coverage.
- [ ] Không tự kết luận SPA coverage từ public homepage crawl.
- [ ] Error/redirects, status codes và request counts được ghi.
- [ ] Không coi nhiều duplicate/calendar URLs là coverage tăng.

### 23.4. AJAX Spider và automation

- [ ] Có bằng chứng ứng dụng thực cần JS/browser discovery.
- [ ] Browser engine/driver/add-ons tương thích.
- [ ] Client navigation routes và XHR/fetch APIs được ghi riêng.
- [ ] Authenticated principal khớp fixture, không dùng chung cookie giữa A/B.
- [ ] Actions có mutation được exclude hoặc test riêng với ROE/rollback.
- [ ] Popups, iframe, shadow DOM và infinite scroll được đánh giá theo khả năng tool.
- [ ] Dùng deterministic Playwright/Selenium flow khi blind crawling không kiểm soát clicks.
- [ ] Wait đồng bộ với response/DOM state, không dùng fixed sleeps như evidence.
- [ ] Service worker/cache không khiến route được tính giả.
- [ ] Browser console/timing/network errors được ghi với redaction.
- [ ] SPA state visited khác backend handler reached được phân biệt.

### 23.5. APIs và protected flows

- [ ] OpenAPI contract/import hỗ trợ bổ sung routes không có UI.
- [ ] Contract-discovered khác runtime-observed được đánh dấu riêng.
- [ ] GraphQL inventory có operation/method/variables/role, không chỉ `/graphql`.
- [ ] WebSocket handshake khác message/authorization coverage.
- [ ] JSON POST/body requirements được mô hình hóa qua approved testcases.
- [ ] A→A và B→B positive controls đạt trước cross-user negative.
- [ ] 401/403/404/429 được diễn giải với đúng auth/handler context.
- [ ] BOLA, role/tenant policies được test bằng fixtures, không chỉ spider URLs.
- [ ] Async exports/payment/approval không được trigger ngoài ROE.
- [ ] Test cases được gắn đúng deployed artifact/revision.

### 23.6. Kết quả và báo cáo

- [ ] Report tách **execution, discovery coverage, passive results, active status và security verdict**.
- [ ] Planned vs valid cases có cùng đơn vị và mẫu số được giải thích.
- [ ] Roles/states/HTTP methods được đưa vào coverage matrix.
- [ ] STOPPED/PARTIAL/AUTH_FAILED không bị đổi thành `NO_FINDINGS`.
- [ ] Có source/target/proxy/tool/role manifest và evidence refs.
- [ ] Raw traffic và reports được redacted/limited by ACL/retention.
- [ ] Alerts là raw signals đến khi reviewer xác minh TP/FP.
- [ ] Finding không bị auto-close chỉ vì lần sau crawler không tới route.
- [ ] Passive scan queue hoàn tất hoặc ghi `INCOMPLETE` rõ.
- [ ] Active scan không được báo PASS nếu không scheduled.
- [ ] CI upload/report success không thay coverage validity checks.
- [ ] Có owner xử lý scanner/tooling lỗi, app vulnerability và integration lỗi riêng.
- [ ] Mọi risk acceptance/waiver có approver, scope, expiry và lý do.

### 23.7. CI/CD và vận hành

- [ ] CI chỉ target môi trường cho phép; không auto fallback production.
- [ ] ZAP/container/driver versions được pin và ghi lại.
- [ ] Tokens/test credentials từ secret manager, không lộ trên untrusted fork.
- [ ] Automation Framework/CLI job options đã được kiểm chứng theo version.
- [ ] Jobs skipped/cancelled, browser launch fail, report missing đều có gate xử lý.
- [ ] Request/rate/CPU/memory budgets có giá trị theo ROE.
- [ ] Có retry hữu hạn cho lỗi transient, không retry để vượt rate limit.
- [ ] Có dashboard theo dõi valid coverage rate, proxy visibility và auth failures.
- [ ] Có incident runbook và cleanup sau unexpected mutations.
- [ ] Scheduled DAST results được gắn đúng image digest/deployment.
- [ ] SAST CodeQL/Semgrep findings và ZAP runtime evidence không bị nhập nhằng.
- [ ] Release summary nêu **đã kiểm tra gì, chưa kiểm tra gì, và quyết định dựa trên bằng chứng nào**.

## 24. Tài liệu tham khảo và lưu ý theo phiên bản

Các nguồn chính thức sau cung cấp chi tiết cần **đối chiếu trước khi dùng trên môi trường thật**. Bài này không kiểm chứng lệnh/add-on trực tiếp và không chạy ZAP hay browser automation:

1. [ZAP Documentation](https://www.zaproxy.org/docs/) — tài liệu chung về ứng dụng, add-ons, packaged scans, proxy, automation.
2. [ZAP Desktop — Spider](https://www.zaproxy.org/docs/desktop/addons/spider/) — cơ chế traditional Spider, options và UI/API tùy phiên bản.
3. [ZAP Desktop — AJAX Spider](https://www.zaproxy.org/docs/desktop/addons/ajax-spider/) — browser-driven discovery và các giới hạn.
4. [ZAP Desktop — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — job plan cấu hình, supported types/parameters.
5. [ZAP Desktop — Selenium](https://www.zaproxy.org/docs/desktop/addons/selenium/) — browser integration và driver requirements.
6. [ZAP API documentation](https://www.zaproxy.org/docs/api/) — API điều khiển và các giới hạn add-on/endpoint.
7. [ZAP Docker / packaged scans](https://www.zaproxy.org/docs/docker/) — CLI scripts, container deployment, scan/report modes.
8. [ZAP Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — hành vi packaged baseline và ví dụ cờ; phải đọc version.
9. [ZAP OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) — import REST API descriptions khi add-on hỗ trợ.
10. [ZAP GraphQL Support](https://www.zaproxy.org/docs/desktop/addons/graphql-support/) — import/khám phá GraphQL theo capabilities.
11. [ZAP WebSockets](https://www.zaproxy.org/docs/desktop/addons/websockets/) — hỗ trợ quan sát traffic WebSocket khi có add-on.
12. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — mục tiêu kiểm thử web, session và authorization.
13. [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — nguồn yêu cầu security assertions.
14. [Playwright Documentation](https://playwright.dev/docs/intro) — browser automation, contexts, proxy và đồng bộ requests.
15. [Selenium Documentation](https://www.selenium.dev/documentation/) — webdriver/browser automation alternatives.
16. [NIST Secure Software Development Framework, SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) — quản trị validation evidence và secure development.

**Cảnh báo áp dụng:** ZAP add-ons, menu labels, browser launch requirements, Automation Framework job schemas, `zap-baseline.py` flags và output formats **không nhất thiết giống nhau ở mọi phiên bản/container image**. Trước triển khai hãy lưu **tool/add-on version, URL tài liệu và ngày kiểm chứng**, chạy PoC nhỏ trên **authorized staging fixtures**, và chỉ ghi `SUPPORTED` khi đã quan sát được hành vi thật. Một tính năng không có trong image/mode đang dùng cần ghi `NOT_AVAILABLE/NOT_TESTED`, không tự chọn workaround vượt ROE.

## 25. Ghi nhớ

**Khám phá ứng dụng bằng ZAP là xây dựng bề mặt kiểm thử có chứng cứ, không phải tự động chứng minh ứng dụng an toàn.** Dùng **Traditional Spider** cho HTML/links có thể phân tích; dùng **AJAX Spider/browser** khi client-side JavaScript hoặc SPA interactions thực sự tạo những routes/XHR mà traditional bỏ sót; dùng **scripted Playwright/Selenium journeys** khi cần kiểm soát actions và tránh side effects. Luôn khởi đầu từ **ROE, scope/context, account fixtures, session/principal validation và request budget**, không để crawler truy cập hosts/actions ngoài quyền. Phân biệt **UI state được thăm, path được biết từ contract, HTTP request được ZAP ghi, application handler được xử lý, authorization policy thực được test**. Khi crawler gặp login redirect, WAF, rate limit, timeout hoặc browser driver lỗi, hãy báo **PARTIAL/NOT_EVALUATED** thay vì “0 findings”. **Passive Scan phân tích traffic đã thấy; Active Scan cần sự cho phép riêng; kiểm thử BOLA/role/tenant cần positive/negative assertions theo fixtures**, không chỉ HTTP status. Trong CI/CD, giữ **target build identity, ZAP/add-ons versions, raw evidence an toàn, coverage matrix, diagnostics và quality gate độc lập với security verdict** để mọi quyết định allow, block hoặc review đều có căn cứ.
