# Thiết lập mục tiêu gốc, context và quy tắc đưa vào hoặc loại trừ

Một DAST scanner có thể chạy thành công, tạo báo cáo HTML/SARIF và trả về **0 cảnh báo**, nhưng thực chất chỉ quét trang `/login`, bỏ qua API cần xác thực hoặc đi nhầm tới dịch vụ ngoài phạm vi. Ngược lại, một biểu thức include quá rộng có thể khiến active scan chạm vào môi trường production, hệ thống thanh toán hoặc tài khoản của người dùng thật. Bởi vậy, **đúng phạm vi kiểm thử là điều kiện tiên quyết trước khi đọc kết quả bảo mật**.

Bài thuộc chương **Cấu hình DAST** của module **DEVSECOPS_SAST_DAST**. Người học sẽ phân biệt **mục tiêu gốc (root target/base URL)**, **Context** trong OWASP ZAP, **in-scope URLs** và **các quy tắc include/exclude**; biết lập danh mục route dự kiến, tạo biểu thức khớp chặt chẽ, xác minh URL thực sự được crawl/quét, giới hạn các request có tác dụng phụ và đưa các kiểm tra vào CI/CD. Nội dung liên hệ với Semgrep, CodeQL và kỹ thuật kiểm chứng cảnh báo sai vì một kết quả DAST chỉ có ý nghĩa trong **tập URL, HTTP method, danh tính và trạng thái ứng dụng được kiểm thử**.

> **Ranh giới an toàn:** Chỉ sử dụng hệ thống do nhóm sở hữu hoặc đã được cấp quyền kiểm thử bằng văn bản, trong khoảng thời gian và ngân sách request được chấp thuận. Các tên miền `staging.example.test`, `prod.example.test` và tài khoản ví dụ là **giả lập**. Không chạy active scan ở hệ thống production, dịch vụ của bên thứ ba hay endpoint có khả năng xóa/gửi tiền/gửi thông báo thật chỉ vì công cụ có thể truy cập.

## 1. Sáu khái niệm dễ bị nhầm lẫn

| Thuật ngữ | Định nghĩa thực hành | Không nên suy ra |
|---|---|---|
| **Root target / base URL** | Địa chỉ ban đầu và gốc tham chiếu để khởi động khám phá hoặc cấu hình scan, ví dụ `https://staging.example.test/app/` | Mọi API dưới host đều đã được quét |
| **Seed URL** | URL công cụ bắt đầu từ đó khi spider/crawler hoặc import một tập request | Seed tự động bao phủ mọi route ẩn |
| **Context (ZAP)** | Nhóm URL và cấu hình liên quan của ứng dụng: include/exclude regex, authentication, session, users và các chính sách phù hợp | URL thuộc Context là đã được active scan |
| **In scope** | Tập URL được coi thuộc phạm vi làm việc/quét theo lựa chọn và cấu hình ZAP hoặc công cụ tương đương | In scope đồng nghĩa được phép thử mọi HTTP method và payload |
| **Discovered / crawled URLs** | URL công cụ đã tìm thấy từ liên kết, JavaScript, API import hoặc quan sát traffic | URL đã được kiểm tra bảo mật đầy đủ |
| **Actively tested URLs** | Những URL/entrypoint thực sự nhận phép thử chủ động theo scan policy và trạng thái đăng nhập | Mọi biến thể tham số, role, method và trường hợp nghiệp vụ đã được thử |

**Mục tiêu gốc không phải là phạm vi bảo mật đầy đủ.** Một URL là `seed` có thể đưa spider tới nhiều liên kết; Context giới hạn tập URL áp dụng cấu hình; các công việc spider, passive/active scan và test API quyết định việc nào thực sự chạy.

### 1.1. Sơ đồ quan hệ

```mermaid
flowchart TD
    A["Quyền kiểm thử được phê duyệt\nhost, port, route, method, thời gian"] --> B["Target / seed URLs"]
    A --> C["Context include/exclude\nvà scan scope"]
    B --> D["Spider / AJAX spider\nAPI import / traffic seed"]
    C --> D
    D --> E["Discovered URLs"]
    E --> F{"Có trong phạm vi,\nđược phép theo policy?"}
    F -->|"Không"| G["Không active scan\nlưu lý do"]
    F -->|"Có"| H["Auth/session verification\nvà scan policy"]
    H --> I["Passive scan / active scan\nhoặc API tests"]
    I --> J["Bằng chứng URL + method\nrole + result + coverage"]
```

Sơ đồ này không có nghĩa proxy, passive scan và active scan đều dùng cùng một tập loại trừ. **Từng công việc có thể có bộ lọc riêng**. Ví dụ: một request login cần được quan sát để duy trì session, nhưng có thể không phù hợp để active scan bằng hàng loạt tham số thử nghiệm.

### 1.2. Tại sao công cụ báo thành công chưa đủ?

Giả sử:

```text
Release được đánh giá:
  Web:       https://staging.example.test/app/
  API:       https://staging.example.test/api/v1/

ZAP:
  Seed URL:  https://staging.example.test/app/
  Spider thấy: /app/, /app/login, /app/help
  Active scan trên: /app/help
  Report: 0 high alerts
```

Báo cáo chỉ cho biết kết quả của những đường được công cụ kiểm tra. Nếu API `/api/v1/orders`, `/api/v1/admin/reports` và các luồng cần đăng nhập không xuất hiện trong danh sách kiểm thử, **không thể kết luận API đã an toàn**. Đây là **coverage gap**, không phải false negative theo nghĩa rule đã kiểm tra đúng đường nhưng bỏ sót lỗi.

## 2. Tiền điều kiện: phạm vi được cho phép và hợp đồng kiểm thử

Trước khi cấu hình ZAP, cần lập một **scope contract** độc lập với công cụ. Contract trả lời: *được phép tác động đến đâu, bằng phương pháp gì, với danh tính nào, có giới hạn gì và phải dừng trong trường hợp nào?*

### 2.1. Thông tin tối thiểu

1. **Chủ thể cho phép:** tổ chức/owner của ứng dụng và người phê duyệt phép thử.
2. **Môi trường:** staging hoặc preview riêng, URL chính xác, địa chỉ backend nếu cần, commit/build, cổng và thời hạn cho phép.
3. **Danh sách origin:** scheme + hostname + port; nhiều host cần xác nhận riêng.
4. **Root và entrypoint:** web, API, management, GraphQL, WebSocket, login, callback.
5. **Danh tính:** anonymous, user thường, admin test, tenant A/B; credential ở secret store.
6. **Loại kiểm thử:** passive scan, spider, authenticated API checks, active scan có giới hạn, OAST nếu đã duyệt.
7. **Loại trừ:** URL và phương thức có thể tạo side effect nguy hiểm, gọi dịch vụ ngoài, gửi mail/SMS thật hoặc thao tác tiền.
8. **Ngân sách:** giới hạn request, concurrency, timeout, tần suất, thời gian chạy và điều kiện dừng.
9. **Bằng chứng:** request/response đã che bí mật, route inventory, status auth, log scan và kết quả triage.
10. **Rollback/cleanup:** cách dọn fixture và liên hệ owner nếu phát sinh side effect ngoài dự kiến.

**Không thay thế hợp đồng được phê duyệt bằng việc suy đoán “trang cùng domain là thuộc phạm vi”.** Một hostname có thể chứa nhiều ứng dụng hoặc giao diện quản trị của bên thứ ba. Và URL bên ngoài domain được duyệt — ví dụ IdP SSO hay payment gateway — không tự động trở thành mục tiêu active scan chỉ vì ứng dụng redirect tới đó.

### 2.2. Ma trận ví dụ

| Origin/đường | Có quyền truy cập? | Được khám phá? | Được active scan? | Lý do |
|---|---|---|---|---|
| `https://staging.example.test/app/**` | Có | Có | Có, với policy an toàn | Giao diện web của build test |
| `https://staging.example.test/api/v1/orders/**` | Có | Có | Có, theo role và dữ liệu giả | API nghiệp vụ cần xác minh |
| `https://staging.example.test/login` | Có | Có | Hạn chế; dùng cho auth flow | Tránh gửi hàng loạt credential sai |
| `https://staging.example.test/api/v1/admin/reset-fixtures` | Có, chỉ owner | Có thể thấy | **Không quét chủ động** | Xóa dữ liệu fixture, cần test riêng có kiểm soát |
| `https://prod.example.test/**` | Không | Không | **Không** | Production ngoài scope |
| `https://idp.external.test/**` | Không | Chỉ điều hướng cần thiết theo login flow được phép | **Không** | IdP bên thứ ba, cần thỏa thuận riêng |
| `https://staging.example.test/actuator/**` | Cần phê duyệt cụ thể | Tùy phạm vi | Tùy đánh giá rủi ro | Management endpoints có thể nhạy cảm |
| `https://cdn.external.test/**` | Không | Có thể tải asset khi duyệt UI | **Không** | Tài nguyên ngoài scope |

“Được khám phá” trong bảng là **hướng dẫn vận hành**, không phải phép bảo đảm crawler sẽ tự tìm thấy mọi endpoint.

## 3. Phân tích URL trước khi viết một ký tự regex

Một URL HTTP(S) có các thành phần:

```text
https://staging.example.test:443/api/v1/orders/ord-a-101?view=full
└──┬─┘ └───────────┬──────────┘└┬┘└─────────┬─────────┘└───┬────┘
 scheme           host          port         path            query
```

**Origin** thông thường gồm scheme, host và port. **Fragment** như `#settings` được xử lý ở client và không phải thành phần của HTTP request gửi lên server; tuy vậy ứng dụng SPA có thể dùng fragment trong router phía browser, nên crawler phải hiểu navigation chứ không chỉ path gửi HTTP.

Những khác biệt cần biết:

| Cặp URL | Cùng phạm vi? | Nhận xét |
|---|---|---|
| `https://staging.example.test` và `http://staging.example.test` | Không mặc định | Khác scheme; HTTP có thể chỉ redirect HTTPS |
| `https://staging.example.test` và `https://staging.example.test:8443` | Không mặc định | Khác port; có thể là service khác |
| `staging.example.test` và `api.staging.example.test` | Không | Khác hostname; cần include riêng khi được phép |
| `/api/v1` và `/api/v10` | Không | Không dùng regex chỉ khớp `/api/v1` như tiền tố tùy ý |
| `/app` và `/app2` | Không | Phải có ranh giới path segment |
| `/api/v1/orders` và `/api/v1/orders?limit=10` | Cùng route, query khác | Cần xem matcher khớp cả chuỗi URL hay phần path |
| `/api/v1/orders/1` và `/api/v1/orders/2` | Có thể cùng route template | Không có nghĩa đã thử phân quyền theo nhiều chủ sở hữu |
| `/login` và `/api/v1/login` | Không | Có thể là hai cơ chế xác thực khác nhau |

### 3.1. Redirect không mở rộng quyền kiểm thử

Một request tới `/app` có thể redirect sang `/login` hoặc sang `https://idp.external.test/authorize`. Redirect là **dữ liệu điều hướng**, không phải quyền mặc định để chủ động tấn công URL đích. Cần cấu hình crawler/active scanner và authentication script để chỉ gửi phép thử trong phạm vi đã phê duyệt; không cho phép rule “theo redirect vô hạn” đến host thứ ba.

### 3.2. Query và path parameter làm coverage phức tạp

Ví dụ:

```text
GET /api/v1/orders?id=ord-a-101
GET /api/v1/orders?id=ord-b-201
POST /api/v1/orders
DELETE /api/v1/orders/ord-a-101
```

Ba method/đầu vào này không tương đương. DAST chỉ thấy `GET` với `id=ord-a-101` chưa chứng minh:

- `DELETE` được bảo vệ đúng.
- User tenant A bị chặn khi đọc id của tenant B.
- Body JSON được validation đúng.
- Các trường query khác đã được biến đổi/kiểm tra.
- Endpoint không có tác dụng phụ khi thử input khác thường.

Bởi thế **URL coverage** phải tách với **method, parameter, identity, business-path coverage**.

## 4. Root target: bắt đầu đủ hẹp nhưng không bỏ mất API

### 4.1. Cách chọn seed URL

Một ứng dụng Spring Boot + React có thể có:

```text
https://staging.example.test/app/            # SPA entry
https://staging.example.test/api/v1/          # REST API
https://staging.example.test/login            # Form login
https://staging.example.test/openapi.json     # API definition (nếu được cung cấp)
```

Nếu chỉ seed `/app/`, spider HTML có thể không tìm đủ REST endpoints được gọi qua JavaScript, nhất là các route yêu cầu đăng nhập hoặc không có link. **Không sửa bằng cách mở toàn bộ host hoặc toàn bộ subnet**; thay vào đó bổ sung *seed* hoặc **import OpenAPI/API definition** được phê duyệt và xác minh những đường cần thiết nằm trong Context.

### 4.2. Phân biệt URL công cụ khởi động và URL ứng dụng thực

Trong ZAP, có thể xem site tree và context membership theo URL thật mà proxy đã quan sát. Một số công việc tạo request trực tiếp từ seed, một số dùng URL đã biết trong site tree, một số import API spec và tạo request cho endpoint ngay cả khi HTML spider không thấy. Vì vậy:

- **Root URL:** điểm bắt đầu / nguồn cho crawler.
- **Include regex:** giới hạn tập URL xét thuộc Context.
- **Crawl coverage:** chứng minh crawler tìm được URL.
- **Active scan target:** những URL thực sự chịu phép thử, có thể khác crawl coverage.

**Không có quan hệ “root URL là cha của mọi URL bắt buộc”** trong ứng dụng microservice/SPA. Có thể cần nhiều seed/context hoặc nhiều job tùy kiến trúc.

### 4.3. Chuẩn hóa tên root và build

Trước scan, ghi lại:

```yaml
targetEvidence:
  buildId: "preview-427"
  commit: "abc1234"
  rootUrl: "https://staging.example.test/app/"
  expectedOrigins:
    - "https://staging.example.test"
  expectedApiRoots:
    - "/api/v1"
  environmentIdentity: "staging"
  ownerApproval: "reference-to-approved-test-plan"
```

Đây là **mẫu hồ sơ**, không phải cấu hình tự hiểu của ZAP. Nên đối chiếu build/commit với ứng dụng thật qua phương thức nội bộ phù hợp; một hostname có thể trỏ tới build cũ hoặc nhiều replica khác nhau.

## 5. Context của ZAP: ranh giới và cấu hình phiên

Trong ZAP, **Context** là nhóm các URL có liên quan cùng các thiết lập như:

- Các regex **Include in Context**.
- Các regex **Exclude from Context**.
- Phương thức **Authentication** và bước xác minh logged-in/logged-out.
- **Session management**, user test, cấu hình quyền và một số chính sách liên quan.
- Các nhóm URL cần khám phá và quét theo tác vụ cụ thể.

**Context không đồng nhất với “mọi request công cụ quan sát trên proxy”.** ZAP có thể thấy tài nguyên ngoài Context trong site tree/trình duyệt, nhưng sự hiện diện trong lịch sử proxy không mặc nhiên cho phép active scan.

### 5.1. Một Context cho một ứng dụng có ranh giới rõ

Ví dụ muốn quét portal và API cùng origin:

```text
Context name: qa-portal-staging
Included areas:
  https://staging.example.test/app
  https://staging.example.test/app/**
  https://staging.example.test/api/v1
  https://staging.example.test/api/v1/**
  https://staging.example.test/login
Excluded from automated attacks:
  operations with destructive side effects
Authentication:
  user qa-viewer-alpha, session cookie
Verification:
  protected /app/whoami
```

Bản ghi trên là **thiết kế phạm vi bằng lời**, không phải regex chạy được. Các biểu thức cụ thể ở mục sau.

### 5.2. Không trộn dev, staging và production vào một Context

Nếu đưa cả `https://staging.example.test/` và `https://prod.example.test/` vào Context để “tiện”, scan job chỉ cần chọn nhầm Context là có thể tác động production. Tách **Context, profile cấu hình, credential và pipeline** theo environment; thêm allowlist cứng cho origin trong CI để bảo vệ khi biến môi trường nhập sai.

### 5.3. Context cho nhiều danh tính

Một Context có thể có **nhiều user test** để kiểm tra quyền, nhưng cần giữ session và kết quả của từng user tách biệt. Ví dụ:

| User test | Role / tenant | Mục đích |
|---|---|---|
| `qa-anonymous` | Không đăng nhập | Kiểm tra trang public và chặn protected API |
| `qa-viewer-alpha` | Viewer / Alpha | Các request hợp lệ của tenant Alpha |
| `qa-viewer-beta` | Viewer / Beta | Kiểm tra cách ly tenant |
| `qa-admin` | Admin test | Kiểm tra route quản trị được phép |

Đối với kiểm thử BOLA/IDOR, crawler chỉ chạy dưới admin có thể bỏ sót vấn đề quyền của viewer. Ngược lại, quét anonymous có thể liên tục nhận login page. Cần **authentication smoke test** và test âm/dương cho từng vai trò, đồng thời không tái sử dụng cookie jar của user khác.

## 6. Viết include regex chính xác

ZAP thường dùng **biểu thức chính quy trên URL đầy đủ** để xác định Context membership (không chỉ so chuỗi path); chi tiết chế độ so khớp, chuẩn hóa URL và cách lưu regex cần kiểm tra theo phiên bản ZAP đang dùng. Khi thiết kế, nên viết pattern rõ scheme, host, port, ranh giới route và query.

### 6.1. Regex cho một phạm vi cố định

Giả sử cho phép:

- Origin HTTPS `staging.example.test` (cổng HTTPS mặc định hoặc `:443`).
- `/app` và các đường con.
- `/api/v1` và các đường con.
- `/login` dùng cho xác thực trong Context.

Một regex minh họa:

```regex
^https://staging\.example\.test(?::443)?/(?:app(?:/.*)?|api/v1(?:/.*)?|login)(?:\?.*)?$
```

Giải thích theo thành phần:

| Thành phần | Tác dụng |
|---|---|
| `^https://` | Chỉ khớp HTTPS và bắt đầu từ đầu URL |
| `staging\.example\.test` | Dấu chấm phải là dấu chấm thực, không phải wildcard regex |
| `(?::443)?` | Cho phép cổng 443 được ghi tường minh hoặc bị lược bỏ |
| `/(?: ... )` | Nhóm các đường ứng dụng được phép |
| `app(?:/.*)?` | Khớp `/app` hoặc `/app/...`, **không** khớp `/app2` |
| `api/v1(?:/.*)?` | Khớp `/api/v1` hoặc đường con, **không** khớp `/api/v10` |
| `login` | Cho phép đúng đường `/login` để xử lý phiên |
| `(?:\?.*)?$` | Cho phép query string trong phạm vi; không mở host khác |
| `$` | Yêu cầu kết thúc URL sau phần được cho phép |

**Chú ý:** URI normalization, encoded path/query, uppercase hostname, cổng mặc định và phiên bản Java regex engine có thể ảnh hưởng cách match. Regex này là ví dụ để kiểm tra trên URL chuẩn mà ZAP thực sự sử dụng, **không phải cơ chế bảo mật server-side**. Không coi pattern một mình đủ xử lý mọi cách viết URL hoặc proxy rewrite.

### 6.2. Thử regex trước khi lưu vào Context

| URL | Kỳ vọng match? | Lý do |
|---|---|---|
| `https://staging.example.test/app` | Có | Đúng đường app |
| `https://staging.example.test/app/dashboard` | Có | Đường con của app |
| `https://staging.example.test/app2` | Không | Không đúng segment boundary |
| `https://staging.example.test/api/v1/orders` | Có | API v1 |
| `https://staging.example.test/api/v10/orders` | Không | Khác phiên bản route |
| `https://staging.example.test/api/v1/orders?id=42` | Có | Có query phù hợp |
| `https://staging.example.test/login` | Có | URL login |
| `https://staging.example.test/logout` | Không | Chưa đưa logout vào ví dụ; nếu auth flow cần, phải quyết định rõ |
| `https://staging.example.test:443/app` | Có | Port tường minh 443 |
| `https://staging.example.test:8443/app` | Không | Port ngoài contract |
| `http://staging.example.test/app` | Không | Không phải HTTPS |
| `https://prod.example.test/app` | Không | Production ngoài phạm vi |
| `https://staging.example.test.evil.test/app` | Không | Host tương tự nhưng khác hẳn |
| `https://api.staging.example.test/v1/orders` | Không | Subdomain khác, cần phê duyệt riêng |

**Cách xác minh thực tế:** trong trình kiểm tra regex hoặc giao diện ZAP, kiểm từng URL ở cả hai cột. Không chỉ kiểm những URL **phải được phép**; luôn có **negative fixtures** là các URL gần giống nhưng không được phép.

### 6.3. Regex nguy hiểm thường gặp

| Mẫu thiếu chặt | Vấn đề | Sửa theo nguyên tắc |
|---|---|---|
| `.*example.*` | Có thể khớp domain giả có chứa “example” | Ghi đúng scheme/host, escape dấu chấm và anchor |
| `https://staging.example.test.*` | Dấu chấm là wildcard, host có thể bị nối thêm chuỗi | Escape hostname, giới hạn port và path |
| `.*/api/v1.*` | Khớp `/api/v10` và host khác | Ràng buộc domain + ranh giới segment |
| `https?://.*` | Bao gồm mọi host HTTP/HTTPS | Không dùng làm context cho active scan |
| `/app/.*` | Nếu engine match URL đầy đủ, có thể không khớp như kỳ vọng | Match URL đầy đủ với scheme/host |
| `^https://staging\.example\.test/.*$` | Có thể bao gồm management/destructive URLs trên cùng host | Cần include hẹp và exclusions có chủ đích |
| `^https://staging\.example\.test/app$` | Bỏ mọi đường con `/app/...` | Cho phép segment con rõ ràng |

### 6.4. Regex không phân biệt HTTP method

Context include/exclude URL thường xét **URL**, không mặc nhiên phân biệt `GET`, `POST`, `DELETE`. Nếu URL `/api/v1/orders/{id}` cho phép GET nhưng có DELETE nguy hiểm, regex bao phủ URL **không đủ** để cấm riêng DELETE.

Để an toàn, kết hợp: **scan policy theo method/operation, giới hạn quyền user, danh sách destructive operation, dữ liệu giả và test script được kiểm soát**. Khi không đảm bảo công cụ loại đúng method, **loại cả URL khỏi active scan** rồi kiểm thử GET/DELETE riêng bằng test harness có giới hạn.

## 7. Viết exclude: bảo vệ hệ thống nhưng không che mất rủi ro

Include là **tập có thể xét**. Exclude là **những URL cần bỏ khỏi một mức xử lý**. Điều quan trọng là phân biệt:

- **Exclude from Context:** URL không thuộc Context; có thể ảnh hưởng authentication/session và khả năng áp dụng cấu hình.
- **Exclude from discovery/spider:** tránh crawler theo liên kết/URL nhất định.
- **Exclude from active scanner:** không gửi phép thử chủ động vào URL được loại trừ, trong khi vẫn có thể quan sát request bình thường.
- **Global exclusions / proxy exclusions:** phạm vi ảnh hưởng có thể rộng hơn, tùy tính năng và phiên bản ZAP; phải hiểu trước khi dùng.

**Các cơ chế không tương đương.** Không nên xóa toàn bộ `/login` khỏi Context khi authentication flow cần nó chỉ vì không muốn active scanner thử password; thay vào đó giới hạn **công việc active scan** và kiểm thử login bằng một workflow dành riêng.

### 7.1. Exclude chính xác theo đường có tác dụng phụ

Ví dụ ứng dụng test có endpoint reset dữ liệu fixture:

```text
POST /api/v1/admin/reset-fixtures
```

Nếu chính sách là không cho active scan URL đó, có thể dùng regex minh họa:

```regex
^https://staging\.example\.test(?::443)?/api/v1/admin/reset-fixtures(?:\?.*)?$
```

Pattern loại đúng URL và biến thể có query, **không loại toàn bộ `/api/v1/admin/**`**. Trong quy trình thực tế, đặt pattern ở **cơ chế loại trừ active scan phù hợp**, không nhất thiết ở Context; kiểm thử hành vi reset fixture bằng test chuyên biệt được phê duyệt.

Nếu reset path có hậu tố như `/reset-fixtures/now`, pattern trên sẽ không bao phủ; cần xem route thực, path variables và đường alias. Đừng “nới” thành `/api/v1/admin/.*` nếu mục tiêu chỉ loại một thao tác.

### 7.2. Những endpoint thường cần bảo vệ riêng

- Xóa tài khoản hoặc dữ liệu (`DELETE`, reset toàn bộ).
- Gửi email/SMS/push số lượng lớn.
- Thanh toán, hoàn tiền, chuyển tiền hoặc tạo giao dịch thực.
- Kích hoạt job tốn tài nguyên, xuất dữ liệu lớn, gửi báo cáo tới hệ thống thật.
- Quản trị quyền, rotate secret, cập nhật cấu hình môi trường.
- Logout hoặc login nếu scanner có thể gây loop, lockout hay phá phiên.
- Callback tới dịch vụ bên thứ ba, tích hợp webhook/SSO chưa được cấp quyền.
- Upload file hoặc endpoint tạo đối tượng không thể cleanup an toàn.

**Không phải mọi POST đều cấm**, nhưng POST/PUT/PATCH/DELETE và một số GET sai chuẩn có thể có side effect. Chỉ một danh sách blacklist theo method chưa đủ; cần rà soát hành vi từng operation.

### 7.3. Exclude quá rộng dẫn tới coverage gap

Ví dụ:

```text
Exclude: ^https://staging\.example\.test/api/.*
```

Nếu nhóm đang kiểm thử API, pattern này có thể khiến crawler hoặc active scanner **bỏ gần hết phạm vi**. Báo cáo “0 findings” lúc này có thể là artefact cấu hình. Khi thay đổi một exclude rule phải kiểm tra:

1. Những URL bắt buộc nào **không còn** thuộc tập được kiểm tra?
2. Có rule nào che phủ trùng hoặc rộng hơn dự định không?
3. Có URL mới sinh từ route hoặc API spec nằm trong vùng loại trừ không?
4. Exception có owner, lý do và hạn xem lại không?
5. Có test thay thế an toàn cho đường bị loại không?

### 7.4. Không dùng exclude để xử lý false positive một cách mù quáng

Một endpoint trả `500` dưới active scan có thể là lỗi validation hoặc lỗi app thật. Xóa endpoint khỏi phạm vi chỉ làm **mất bằng chứng**. Đầu tiên phân loại finding, điều chỉnh scan rule/threshold nếu cần, tạo test tái hiện và xác định có side effect nguy hiểm không. Chỉ exclude khi có lý do **vận hành hoặc quyền kiểm thử** đã phê duyệt; vẫn ghi coverage gap và kế hoạch kiểm tra thay thế.

## 8. Thứ tự cấu hình và hành vi first-match của các phạm vi

Một mô hình suy luận đơn giản:

```text
Authorized URL universe        (U): URL được phép tác động
Context included URLs          (I): URL khớp include regex
Context excluded URLs          (X): URL bị exclude khỏi Context
Context membership             (C): I − X
Discovered URLs                (D): URL spider/API import/traffic biết đến
Allowed active targets         (T): (C ∩ D ∩ U) − active-excluded
Actually tested URL/method     (A): Những operation đã nhận phép thử
```

Đây là **mô hình kiểm soát**, không phải cam kết thuật toán bên trong của mọi công cụ. Một số scan job nhận URL nhập trực tiếp hoặc có cơ chế override; vì thế **không chỉ tin vào phép toán trên cấu hình** mà phải kiểm chứng log/request thực.

Trong tập kiểm thử tốt:

- `A` không được vượt ngoài `U` (quyền kiểm thử).
- Mọi endpoint bắt buộc cần có bằng chứng nằm trong `D` hoặc được import/seed theo phương thức hợp lệ.
- Các operation được yêu cầu phải có bằng chứng thực thi hoặc trạng thái `NOT_RUN` có lý do.
- Endpoint rủi ro cao bị loại khỏi active scan phải có **test thay thế** hoặc ngoại lệ được chấp thuận, không biến mất khỏi báo cáo.

### 8.1. Cảnh báo quan trọng: một URL có thể được tiếp cận bằng nhiều cơ chế

Ví dụ công cụ có thể:

- Spider ra `/api/v1/orders`.
- Import OpenAPI tạo request `GET /api/v1/orders` và `POST /api/v1/orders`.
- Proxy ghi request thật từ browser với session admin.
- Active scanner tạo nhiều biến thể trên từng parameter.
- Script test gọi thẳng một operation từ danh sách kiểm thử.

Phải rà soát từng **job/traffic source** xem có tôn trọng Context, scope, exclude và auth hay không. Nếu job API import/active scan nhận explicit target ngoài scope, thiết lập Context ở nơi khác có thể **không đủ bảo vệ**; cần chặn bằng allowlist ở pipeline và kiểm tra request trace.

## 9. Thiết lập bằng giao diện ZAP: quy trình có kiểm soát

Các tên menu có thể thay đổi theo phiên bản/add-on ZAP; quy trình dưới đây mô tả **điều phải xác minh**, không phải chuỗi nút bắt buộc cho mọi phiên bản.

### Bước 1 — Chuẩn bị staging và seed

- Xác nhận build đúng, HTTPS, DNS/host chỉ tới môi trường cho phép.
- Seed URL web, API và các route login cần thiết.
- Bắt đầu bằng khám phá thụ động hoặc request điều hướng nhẹ để xác minh hệ thống hoạt động.

### Bước 2 — Tạo Context riêng

Đặt tên rõ môi trường, ví dụ `qa-portal-staging`. Không dùng Context mặc định chứa nhiều hệ thống nếu không biết thành viên. Gắn các origin/URL đã được phép theo scope contract.

### Bước 3 — Nhập include regex và thử cả hai chiều

Nhập một hoặc nhiều pattern đủ hẹp cho `/app`, `/api/v1`, `/login`. Đối chiếu bảng positive/negative URLs ở mục 6; đặc biệt kiểm tra `prod`, subdomain tương tự, port ngoài phạm vi và `/api/v10`.

### Bước 4 — Nhập exclude theo đúng lớp

Tách *không thuộc ứng dụng* khỏi *không được phép active scan*. Đường reset fixture nên được exclude **tại công việc có side effect**; trang login có thể cần vẫn nằm trong Context để authentication hoạt động.

### Bước 5 — Cấu hình authentication/session/verification

Nếu app dùng form login, đặt login URL, field username/password, CSRF handling, cookie session và endpoint xác minh `/app/whoami`. Dùng user test riêng. **Đăng nhập phải được xác minh bằng protected request**, không chỉ status `302` hay cookie tồn tại.

### Bước 6 — Chạy discovery có giới hạn

Dùng spider/AJAX spider/API import tùy loại ứng dụng. Kiểm tra **danh sách URL thực tìm thấy** so với route inventory. Với SPA, HTML spider có thể bỏ các route sinh từ JavaScript hoặc chỉ xuất hiện sau login; cần điều chỉnh công cụ, không mở scope toàn Internet.

### Bước 7 — Xác minh scope trước active scan

Trước khi cho active scan chạy, xuất/kiểm tra danh sách target dự kiến và request test thuộc scope. Tự chặn pipeline nếu thấy URL production, IdP bên thứ ba, cổng không phép hoặc thao tác destructive chưa được loại.

### Bước 8 — Active scan trong ngân sách

Áp dụng policy rule và tốc độ thích hợp, người dùng/role được cấp quyền, giới hạn concurrency/timeout, dừng khi phát sinh side effect không mong muốn. Nên chạy trên dữ liệu có thể rollback và môi trường cô lập.

### Bước 9 — Kiểm tra artifact và log

Báo cáo cần cho biết URL/method/role được kiểm tra, alert, lỗi, endpoint bị skip, lý do và giới hạn. Lưu report JSON/HTML/SARIF nếu tool hỗ trợ, cùng metadata build và config. **Artifact tồn tại không chứng minh toàn bộ scope đã chạy**.

### Bước 10 — Dọn môi trường

Thu hồi credential test, xóa fixture, kiểm tra job nền/email queue, dọn callback/OAST nếu có và ghi mọi tác động bất thường cho owner.

## 10. ZAP Automation Framework: cấu hình có thể tái lập

Dùng cấu hình dạng mã giúp review thay đổi include/exclude trên pull request và giảm rủi ro người dùng bấm nhầm trong UI. **Tuy nhiên cú pháp và trường hỗ trợ phụ thuộc phiên bản ZAP/add-on**; phải tham khảo template hoặc tài liệu Automation Framework cho phiên bản được pin và kiểm tra bằng một job dry-run/không tấn công trước.

Ví dụ YAML **phác thảo gần với cấu trúc Automation Framework**, cần điều chỉnh và xác nhận bằng phiên bản ZAP thực tế:

```yaml
env:
  contexts:
    - name: qa-portal-staging
      urls:
        - https://staging.example.test/
      includePaths:
        - '^https://staging\.example\.test(?::443)?/(?:app(?:/.*)?|api/v1(?:/.*)?|login)(?:\?.*)?$'
      excludePaths:
        - '^https://staging\.example\.test(?::443)?/api/v1/admin/reset-fixtures(?:\?.*)?$'

  parameters:
    failOnError: true
    progressToStdout: true

jobs:
  - type: spider
    parameters:
      context: qa-portal-staging
      maxDuration: 2
  - type: passiveScan-wait
    parameters:
      maxDuration: 2
```

**Cảnh báo về mục đích của ví dụ:**

- Chưa có credentials, authentication verification, active scan job, API import hoặc report job. **Không dùng cấu hình này để tuyên bố đã hoàn thành DAST**.
- Regex `excludePaths` ở mức Context **không phải lựa chọn tốt cho mọi endpoint side effect**; trong dự án thật nên có chính sách active-scan exclusion riêng khi vẫn muốn route nằm trong Context/được quan sát thụ động.
- `maxDuration`, tên loại job, các khóa và hành vi mặc định phải kiểm tra theo **ZAP Automation Framework đang dùng**.
- Mã nguồn pipeline cần thêm một **origin allowlist gate độc lập**; ZAP context cấu hình sai không được có quyền tự động truy cập production.
- Bản phác thảo chỉ dùng URL **giả**; thay bằng hostname được phê duyệt và phê duyệt chính sách trước khi bật active scan.

### 10.1. Không bắt đầu bằng active scan toàn site

Một quy trình thiết lập từng lớp:

1. **Config validation** và matcher unit tests.
2. **Passive discovery** / spider với giới hạn request.
3. **Authentication verification** cho user test.
4. **Active target review** (đặc biệt destructive endpoint).
5. **Active scan** theo policy đã chấp thuận.
6. **Coverage + finding review** và cleanup.

Tách các bước này thành job CI hoặc stage giúp dễ dừng nếu regex sai và tránh dùng lỗi ở active scan để lần ngược tìm nguyên nhân scope.

### 10.2. Cấu hình không chứa bí mật

Không commit:

```yaml
users:
  - username: real-user@example.com
    password: "plaintext-real-password"
```

Thay bằng cấu hình tham chiếu secrets/biến môi trường theo cơ chế an toàn của pipeline và ZAP version, tuyệt đối không in biến nhạy cảm qua debug hoặc report. Tên user test (không phải tài khoản thật) có thể xuất hiện trong metadata nhưng credential/token/cookie không nên nằm trong artifact.

## 11. API import, crawler và các ứng dụng SPA

### 11.1. Spider không phải API contract

Ứng dụng React/Vue/Angular thường gọi API qua JavaScript. HTML spider có thể chỉ phát hiện `/app`, vài asset và trang login. Nếu nhóm biết có `/api/v1/orders` nhưng không thấy route trong site tree, **đừng gộp lỗi với không có finding**: đây là vấn đề discovery.

Cách bổ sung:

- Nhập **OpenAPI** hoặc định nghĩa API hợp lệ khi có.
- Cho browser/AJAX spider đi qua luồng có quyền test.
- Nạp request mẫu từ integration test/client test theo cách ZAP hỗ trợ.
- Chạy các API test chuyên biệt cho hành vi nhiều bước, tenant và role.

### 11.2. OpenAPI spec có thể chứa server không được phép

Một OpenAPI document có thể liệt kê:

```yaml
servers:
  - url: https://prod.example.test
  - url: https://staging.example.test
```

Không tự import rồi để công cụ chọn `prod`. Trước khi chạy, **kiểm tra các server URLs của spec** và cấu hình target server được phê duyệt. Nếu cần override server target khi import, xác minh phiên bản add-on ZAP hỗ trợ và log lại URL cuối cùng; không chỉ tin đường dẫn tới spec.

### 11.3. Nhiều base paths hoặc API versions

Monorepo có `/api/v1`, `/api/v2`, `/graphql`, `/ws` có các loại entry point khác nhau. Thêm một include regex `/api/v1/**` không chứng minh v2, GraphQL hoặc WebSocket đã được xem xét.

Đặc biệt:

- **GraphQL:** nhiều operations trên cùng endpoint `POST /graphql`; URL coverage một dòng không đồng nghĩa operation coverage.
- **WebSocket:** handshake ban đầu dùng HTTP(S), sau đó là frame/message qua giao thức nâng cấp. Cần công cụ/test chuyên biệt phù hợp, không lấy HTTP spider coverage làm toàn bộ.
- **API version:** `/api/v1` và `/api/v2` có thể có policy khác nhau, cần scope riêng hoặc rule rõ.
- **Mobile/backend API:** không xuất hiện trong navigation của web app nhưng vẫn có thể thuộc release.
- **Management endpoints:** có thể ở cổng khác hoặc host riêng; cần quyền kiểm thử cụ thể.

### 11.4. URL rewriting và reverse proxy

Nếu external URL là `/app/api/v1/orders` nhưng app Spring nhận `/api/v1/orders` sau rewrite, Context regex phải áp dụng cho **URL mà ZAP thật sự nhìn thấy**, không phải path nội bộ của controller. So sánh:

```text
Client → https://staging.example.test/app/api/v1/orders
Proxy  → http://orders-service:8080/api/v1/orders
```

Chỉ external URL được cấp phép là target DAST trong ví dụ. URL nội bộ `orders-service:8080` có thể không được phép truy cập trực tiếp từ runner; không mở quét tới backend chỉ vì thấy tên đó trong cấu hình hạ tầng.

## 12. Authentication và Context: bảo vệ trạng thái quét

### 12.1. Login cần nằm trong flow nhưng có thể không nên active fuzz

Với Spring Security form login:

```text
GET  /login          → trang form + CSRF token
POST /login          → xử lý username/password
GET  /app/whoami     → xác nhận authenticated principal
POST /logout         → kết thúc phiên
```

Các URL này liên quan tới Context vì tool cần giữ session. Nhưng **active scan login POST bằng nhiều biến thể password** có thể kích hoạt lockout/rate limit và làm sai toàn bộ kết quả. Vì vậy, tách **auth operations** khỏi **attack surface operations** khi chọn scanner job.

Nếu loại `/login` ra khỏi Context theo kiểu quá rộng, việc cấu hình form authentication có thể không hoạt động như mong đợi. Hãy thiết kế và thử nghiệm từng tầng thay vì dùng một exclude regex cho mọi vấn đề.

### 12.2. Kiểm chứng người dùng đã đăng nhập

Một request `GET /app/whoami` hợp lệ nên xác nhận danh tính test (ví dụ `qa-viewer-alpha`) trên **protected endpoint**. Trước login hoặc sau session timeout, endpoint đó không được trả principal test tương tự.

**Không dùng:**

- HTTP `200` ở trang login (sau redirect).
- Chuỗi “Welcome” xuất hiện trong cả giao diện anonymous.
- Cookie `JSESSIONID` tồn tại trước khi đăng nhập.
- `302` từ POST login mà không xét `Location`.
- Response `403` ở endpoint admin với user thường để kết luận login hỏng.

Trong báo cáo scope, một endpoint **chưa chạy vì auth thất bại** phải ghi `AUTH_NOT_VERIFIED` hoặc `NOT_RUN`, không được tính là đã quét thành công.

### 12.3. Role/tenant là chiều riêng của coverage

Ví dụ:

| URL + operation | Anonymous | Viewer Alpha | Viewer Beta | Admin test |
|---|---|---|---|---|
| `GET /app/whoami` | Chặn | Cho phép | Cho phép | Cho phép |
| `GET /api/v1/orders/ord-a-101` | Chặn | Cho phép | Chặn nếu khác tenant | Theo policy |
| `POST /api/v1/orders` | Chặn | Theo role | Theo role | Theo policy |
| `GET /api/v1/admin/reports` | Chặn | Chặn | Chặn | Cho phép |

Một DAST scan chỉ chạy bằng admin có thể bỏ qua lỗi object-level authorization của viewer, vì admin thường được phép thấy nhiều tài nguyên. Phép thử BOLA/IDOR đòi **hai đối tượng/tenant có dữ liệu giả** và request riêng cho từng danh tính. ZAP crawl/active scan thông thường không thay thế toàn bộ business authorization tests.

## 13. Xác minh regex và URL scope bằng test trước CI

**Mỗi thay đổi scope rule nên có positive và negative fixtures**: những URL *bắt buộc* khớp và những URL *không bao giờ* được khớp.

### 13.1. Một bảng test có thể review

```yaml
scopeUnitTests:
  mustInclude:
    - https://staging.example.test/app
    - https://staging.example.test/app/orders
    - https://staging.example.test/api/v1/orders
    - https://staging.example.test/api/v1/orders?id=42
    - https://staging.example.test/login
  mustNotInclude:
    - https://prod.example.test/app
    - https://staging.example.test.evil.test/app
    - http://staging.example.test/app
    - https://staging.example.test:8443/app
    - https://staging.example.test/app2
    - https://staging.example.test/api/v10/orders
    - https://idp.external.test/login
  mustNotActiveScan:
    - https://staging.example.test/api/v1/admin/reset-fixtures
```

Đây là **tệp dữ liệu minh họa** để mô tả yêu cầu test, không phải cú pháp ZAP Automation Framework. CI có thể dùng một bước test regex bằng cùng engine hoặc kiểm qua API/plan ZAP, rồi so sánh với giá trị kỳ vọng. Nếu khác, **không chạy active scan**.

### 13.2. Kiểm chứng bằng ZAP thực, không chỉ bằng một regex tester khác

Regex tester trên web có thể dùng engine khác (ECMAScript, PCRE) trong khi ZAP triển khai trên Java. Vì vậy:

1. Test pattern trong công cụ regex phù hợp hoặc trực tiếp qua cơ chế ZAP đang dùng.
2. Tạo các request mẫu vào site tree/context để xem membership.
3. Xác nhận include/exclude precedence đúng với phiên bản.
4. Quan sát request thực gửi đi trong một dry-run không có active attack.
5. Chỉ mở active scan khi danh sách target và khả năng chặn URL ngoài quyền đã được kiểm chứng.

**Không bao giờ dùng regex tester để “chứng minh” active scanner đã thực sự tôn trọng URL scope**; đó chỉ là một lớp kiểm tra cấu hình.

### 13.3. URL canonicalization và encoding

Một số URL có thể có encoded slash, query key được encode, dấu `;` trong path, nhiều slash, hoặc bị proxy chuẩn hóa. Pattern trên chuỗi URL thô có thể khác cách server routing.

Các bước phòng sai lệch:

- Sử dụng URL canonical mà ZAP đã ghi nhận để chạy matcher tests.
- Kiểm thử URL có dấu slash cuối và query hợp lệ.
- Với redirect, xem host cuối sau redirect và không mở rộng quyền ngoài scope.
- Không coi việc regex khớp một URL biến thể là bảo đảm server sẽ route tới cùng handler.
- Giữ chặn allowlist ở tầng CI/network độc lập với regex nếu có thể.

## 14. Đo “đã quét đúng phạm vi” bằng bằng chứng

### 14.1. Bốn tập cần báo cáo

Đặt:

- **E — Expected operations:** các tuple `(HTTP method, normalized path/template, role/tenant, environment)` phải kiểm tra theo scope contract.
- **D — Discovered operations:** những operation công cụ đã biết qua crawler/import/traffic, chưa chắc đã active scan.
- **A — Actively tested operations:** những operation có bằng chứng request/test rule đã gửi theo chính sách.
- **X — Exclusions/exception:** những operation có lý do loại trừ và phương thức kiểm tra thay thế.

Có thể tính chỉ số theo mục tiêu:

```text
Discovery coverage = |E ∩ D| / |E|
Active test coverage = |E_required_active ∩ A| / |E_required_active|

Missing discovery = E − D
Missing active tests = E_required_active − A
Out-of-scope activity = A − AuthorizedOperations
```

Trong đo lường thực tế, **đồng nhất route template** như `/orders/{id}` với concrete URL `/orders/123` cần quy tắc chuẩn hóa và dữ liệu API contract. Một GET cụ thể được active scan không tự bao phủ mọi tenant/ID.

### 14.2. Không dùng tổng số URL làm bằng chứng đủ

Ví dụ:

```text
Expected routes:
  40 API operations, trong đó 8 operation quản trị
Discovered:
  34 operations
Actively tested:
  25 operations
Missing:
  6 chưa discovery, 15 chưa active test
Báo cáo ZAP:
  0 High alerts
```

Kết luận hợp lý: có **0 high alerts trong phần đã được kiểm thử**, nhưng 6 operations chưa được khám phá và 15 chưa có bằng chứng active test (giả sử phép chuẩn hóa đúng). Chưa thể nói API “đã quét đầy đủ”. Những con số là ví dụ, không phải đầu ra thực của công cụ.

### 14.3. Mẫu bảng coverage

| Component | Expected operations | Discovered | Tested | Excluded có lý do | Ghi chú |
|---|---:|---:|---:|---:|---|
| Public site | 12 | 12 | 10 | 2 | Active scan hạn chế login POST |
| Orders API | 18 | 15 | 11 | 2 | Cần import OpenAPI và kiểm tra role |
| Admin API | 8 | 5 | 3 | 2 | Admin fixture chưa đủ cho 3 operations |
| Webhook jobs | 4 | 4 | 1 | 3 | Chỉ kiểm thử bằng sandbox/mock |
| **Tổng minh họa** | **42** | **36** | **25** | **9** | Không được suy 100% coverage |

Trong báo cáo thật, cần giải thích liệu một operation excluded vẫn thuộc expected active set hay được chuyển sang test khác; không cộng trừ số lượng để tạo chỉ số đẹp mà thiếu ý nghĩa. Một operation có thể vừa “discovered” vừa “excluded from active scan”.

### 14.4. Coverage gap khác false positive

- **Coverage gap:** endpoint admin không có request trong log vì context thiếu `/api/v1/admin/**`.
- **False positive:** endpoint có được thử nhưng scanner diễn giải một response hợp lệ thành lỗi bảo mật.
- **False negative:** scanner đã kiểm tra đúng scope/rule nhưng không phát hiện một lỗ hổng được xác minh.
- **Inconclusive:** có request nhưng thiếu auth, token hết hạn hoặc thông tin runtime khiến không thể đánh giá.

Cách phân loại này quan trọng: **không sửa rule false positive nếu vấn đề thực ra là Context loại nhầm endpoint**, và không coi 0 findings là bằng chứng an toàn khi coverage gap chưa xử lý.

## 15. SAST bổ sung thông tin gì cho cấu hình DAST?

SAST không thay DAST, nhưng giúp lập danh mục entrypoint và nhận diện route quan trọng bị crawler bỏ qua.

### 15.1. Đọc route Java/Spring

Ví dụ:

```java
@RestController
@RequestMapping("/api/v1/orders")
class OrderController {

    @GetMapping("/{id}")
    OrderDto read(@PathVariable String id) { /* ... */ }

    @PostMapping
    OrderDto create(@RequestBody CreateOrderRequest request) { /* ... */ }

    @DeleteMapping("/{id}")
    void delete(@PathVariable String id) { /* ... */ }
}
```

Từ source có thể thấy ít nhất ba operations cần phân loại. Nhưng:

- `@RequestMapping` có thể phụ thuộc controller interface/generator.
- Path prefix có thể được áp dụng từ config/proxy/servlet context.
- Authorization ở `SecurityFilterChain` hoặc service method có thể thay đổi quyền truy cập.
- Endpoint có thể bị tắt theo profile.
- Generated routes/API version có thể chỉ xuất hiện sau build.

Do đó, dùng **Semgrep/CodeQL/code review** để tạo *candidate inventory* rồi kiểm chứng với OpenAPI, cấu hình runtime và request logs.

### 15.2. Semgrep và CodeQL dùng vào đâu?

| Công cụ | Đóng góp | Giới hạn |
|---|---|---|
| **Semgrep** | Pattern tìm `@GetMapping`, `@PostMapping`, URL nguy hiểm, config Spring Security hoặc rule phân tích mã | Mẫu cấu trúc chưa chắc giải được mọi route động/framework |
| **CodeQL** | Truy vấn AST/dataflow/call graph để định vị entrypoint, source/sink, caller | Không mặc định biết toàn bộ cấu hình proxy/route runtime hoặc queue |
| **OpenAPI/API spec** | Mô tả operations/path/method/parameters dự kiến | Spec có thể stale hoặc chứa server production |
| **ZAP spider/API import** | Thấy request/response thực và khám phá theo session | Bỏ sót khi thiếu auth, JavaScript hoặc data |
| **Integration tests** | Chứng minh một operation/role/tenant có thể gọi và kết quả | Không bao phủ toàn bộ nếu fixture thiếu |

Không nên tự viết một parser chỉ dựa `@GetMapping` rồi coi là route inventory cuối cùng. Phải xác nhận với ứng dụng đang chạy, nhất là nếu service dùng gateway, functional routes, generated controller hoặc nhiều Spring Security filter chains.

### 15.3. Mối quan hệ finding và scope

Khi SAST báo lỗ hổng trong `OrderController.delete` nhưng ZAP không có alert tương ứng, trước hết hỏi:

1. DELETE operation có nằm trong expected set không?
2. Có trong Context và được API import/seed không?
3. Có bị exclude khỏi active scan do side effect (có chủ đích) không?
4. Có test thay thế bằng integration test được phép không?
5. ZAP có phiên/role đủ quyền và dữ liệu giả phù hợp không?
6. Finding SAST đã được code review, có cơ sở rủi ro thật không?

Một DAST job không thử DELETE vì an toàn vận hành **không thể bác bỏ** cảnh báo SAST về DELETE. Cần ghi rõ lý do và kiểm thử độc lập trong sandbox.

## 16. Chẩn đoán sáu lỗi cấu hình phổ biến

### Tình huống A — Spider chỉ thấy trang login

**Triệu chứng:** ZAP có 0 high alerts, site tree chứa `/login` và asset; protected API không có.

**Nguyên nhân có thể:** Context thiếu `/api/v1`, authentication fail, thiếu CSRF, scanner chạy anonymous, API không được link trong UI.

**Cách xử lý:** xác minh login bằng protected `/app/whoami`, import API spec hoặc seed phù hợp, điều chỉnh include regex và kiểm coverage theo operation. Không tăng active scan strength trước khi bảo đảm đúng scope.

### Tình huống B — Include vô tình mở production

**Triệu chứng:** pattern `https://.*example.*` match `https://prod.example.test`.

**Nguyên nhân:** wildcard domain rộng, không anchor, thiếu allowlist origin ở CI.

**Cách xử lý:** dừng job; chỉ dùng hostname môi trường được duyệt, test âm URL production và thêm chặn origin độc lập. Không “tiếp tục chạy vì chỉ mới spider” nếu đã vượt ranh giới được cấp phép; ghi và báo incident theo quy trình.

### Tình huống C — Cấu hình exclude chặn luôn toàn API

**Triệu chứng:** Context có include `/api/v1/**` nhưng exclude `/api/.*`; không có API findings.

**Nguyên nhân:** exclude rộng hơn dự kiến; rule có thể loại mọi API khỏi Context.

**Cách xử lý:** thu hẹp exclude vào endpoint thực sự nguy hiểm và chọn đúng lớp loại trừ; test cả expected positives và negatives, chạy lại discovery rồi kiểm report.

### Tình huống D — Đăng nhập thành công nhưng API vẫn trả 403

**Triệu chứng:** `/app/whoami` xác nhận `qa-viewer-alpha`; admin API trả 403.

**Phân tích:** có thể là **phân quyền đúng**, không phải lỗi Context/login. Tách test authentication (whoami) khỏi test authorization (admin denied), và dùng admin test identity hợp lệ khi được phép.

### Tình huống E — URL giống nhau nhưng method khác

**Triệu chứng:** GET `/api/v1/orders/{id}` đã có request; DELETE chưa được kiểm tra, dashboard báo “route scanned”.

**Nguyên nhân:** coverage tính theo URL, không theo method/role. 

**Cách xử lý:** tạo manifest theo operation, lưu bằng chứng GET/DELETE riêng, và nếu DELETE nguy hiểm thì dùng test fixture cô lập thay vì active scan trực tiếp.

### Tình huống F — API import trỏ nhầm server

**Triệu chứng:** OpenAPI có `servers` chứa production; sau import, job sinh request tới `prod.example.test`.

**Nguyên nhân:** không kiểm tra/override origin theo scope contract, quá tin vào server URL trong spec.

**Cách xử lý:** dừng job, giới hạn origin ở pipeline, chọn server staging đã duyệt, đọc lại danh sách request cuối trước scan. Không coi OpenAPI spec là nguồn cấp quyền mới.

## 17. Đưa scope contract vào CI/CD

Một pipeline an toàn nên có **gate trước active scan**, không chỉ gate sau khi đọc findings.

```mermaid
flowchart TD
    A["PR / commit"] --> B["Lấy scope contract\nđã phê duyệt"]
    B --> C["Kiểm include/exclude regex\npositive + negative URLs"]
    C --> D{"URL test và origin\nđúng allowlist?"}
    D -->|"Không"| X["BLOCKED_SCOPE\nKhông gửi active requests"]
    D -->|"Có"| E["Deploy staging + xác minh build"]
    E --> F["Auth smoke tests\nnếu có protected routes"]
    F --> G["Spider / API import\ntrong budget"]
    G --> H["Đối chiếu D với E\nroute/method/role"]
    H --> I["Review active targets\nvà destructive exclusions"]
    I --> J{"Phạm vi hợp lệ?"}
    J -->|"Không"| X
    J -->|"Có"| K["Active scan giới hạn\nvà API tests riêng"]
    K --> L["Lưu evidence, alerts,\ncoverage, NOT_RUN"]
    L --> M["Security gate + cleanup"]
```

### 17.1. Quality gate theo hai trục

**Trục 1 — Scope integrity:**

- Không có request chủ động ngoài authorized origins.
- Root/context/include/exclude được pin và có test.
- API/route bắt buộc được discovery hoặc có lý do không discovery.
- Authentication state hợp lệ cho protected URLs.
- Destructive operations được loại khỏi active scan hoặc chuyển sang sandbox test.
- Có metadata build, user, scan policy, thời gian và budget.

**Trục 2 — Security findings:**

- Alerts mới được triage theo mức độ và bằng chứng.
- False positives có lý do/rule tuning, không bị “giải quyết” bằng exclude bừa bãi.
- Findings được đối chiếu với SAST khi cần định vị code/source/sink.
- Ca `INCONCLUSIVE`/`NOT_RUN` không được chuyển thành `PASS`.
- Có regression test cho vấn đề đã sửa và đường nghiệp vụ quan trọng.

**Nếu scope fail, không dùng số alert để tuyên bố bảo mật.** Pipeline có thể báo “scan execution success nhưng security assessment inconclusive vì thiếu coverage”, thay vì xanh hoàn toàn.

### 17.2. Mẫu báo cáo scope

```yaml
assessment:
  service: orders-portal
  environment: staging
  buildId: preview-427
  commit: abc1234
  scopeContract: approval-qa-427
  targetRoot: https://staging.example.test/app/
  allowedOrigins:
    - https://staging.example.test
  contextName: qa-portal-staging

coverage:
  expectedOperations: 42
  discoveredOperations: 36
  activelyTestedOperations: 25
  missingDiscovery: 6
  missingActive: 17
  authVerifiedForProtectedRoutes: true
  outOfScopeActiveRequests: 0
  excludedOperations:
    - operation: POST /api/v1/admin/reset-fixtures
      reason: destructive; sandbox integration test instead
      owner: qa-team

scan:
  tool: ZAP
  mode: limited-active-plus-api-tests
  rulePack: pinned-and-reviewed
  highAlerts: 0
  scannerErrors: 0

decision:
  scopeVerified: false
  securityFindingStatus: INCONCLUSIVE
  reason: Required operations missing from active verification
```

**Đây là dữ liệu minh họa**, không phải kết quả đã chạy. Đặc biệt, ví dụ `missingActive: 17` là phép đếm `42 − 25`, chưa trừ những operation có ngoại lệ phê duyệt; cách thống kê cuối cùng phải quy định rõ **tập nào thật sự yêu cầu active test**. Không đưa dữ liệu giả lên dashboard như bằng chứng thật.

### 17.3. Báo cáo exclusion và kiểm thử thay thế

Ví dụ một endpoint `POST /api/v1/admin/reset-fixtures` không được active fuzz, nhưng có integration test chuyên biệt chạy trên database test. Báo cáo cần chỉ rõ:

```text
Operation: POST /api/v1/admin/reset-fixtures
DAST active scan: NOT_RUN (destructive)
Alternative: isolated integration test with fixture rollback
Authorization tests: allowed admin, denied viewer
Evidence: sanitized test report
Owner: QA/security
Review before: next change to endpoint or deployment policy
```

Cách làm này bảo toàn tính minh bạch: **không quét** không đồng nghĩa **đã kiểm thử**, và test thay thế phải nói rõ phạm vi nó chứng minh.

## 18. Bài tập thực hành

### Bài 1 — Root URL nào là đủ?

Một ứng dụng có SPA ở `https://staging.example.test/app/` và REST API `https://staging.example.test/api/v1/`. HTML spider chỉ thấy `/app/help`; API không được liên kết công khai.

**Yêu cầu:** chọn seed, Context và cách discovery bổ sung. Nêu ba bằng chứng cần có trước khi kết luận API được quét.

**Gợi ý:** thêm API root/operation qua spec hoặc request test được phép, include đúng đường `/api/v1`, xác minh request ở site tree và log active/operation test. Chỉ có seed `/app/` là chưa đủ.

### Bài 2 — Kiểm tra regex

Cho pattern:

```regex
^https://staging\.example\.test(?::443)?/api/v1(?:/.*)?(?:\?.*)?$
```

Xác định kết quả với:

```text
https://staging.example.test/api/v1/orders
https://staging.example.test/api/v10/orders
https://staging.example.test:443/api/v1
http://staging.example.test/api/v1
https://staging.example.test.evil.test/api/v1
https://staging.example.test/api/v1/orders?id=3
```

**Đáp án định hướng:** 1, 3, 6 được match; 2 (v10), 4 (http) và 5 (host khác) không được match.

### Bài 3 — Include/exclude mâu thuẫn

Context include `^https://staging\.example\.test/api/v1/.*$`, exclude `^https://staging\.example\.test/api/.*$`. ZAP báo 0 alerts sau scan.

**Câu hỏi:** có thể coi API không có lỗ hổng không? Sửa ở đâu?

**Gợi ý:** Không. Exclude rộng có thể loại toàn bộ API khỏi Context. Thu hẹp rule, test positive URL thật, xác minh discovery và active test theo operation rồi scan lại.

### Bài 4 — Loại trừ một thao tác nguy hiểm

Endpoint `POST /api/v1/payments/settle` thực hiện chuyển tiền trong môi trường tích hợp với hệ thống thật. GET `/api/v1/payments/settle` chỉ trả trang trợ giúp.

**Yêu cầu:** thiết kế cách ngăn active scanner tự gửi POST nhưng vẫn có test bảo mật hợp lệ cho flow settle.

**Gợi ý:** Không dựa vào regex URL để phân biệt GET/POST khi matcher chỉ xét URL. Loại endpoint khỏi active job hoặc đưa vào sandbox riêng có payment mock và test theo operation, limit quyền/fixture; ghi ngoại lệ và owner.

### Bài 5 — Đăng nhập ZAP không thành công

ZAP gửi `POST /login` nhưng nhận `403`. Browser đăng nhập được; form có hidden CSRF token.

**Yêu cầu:** lập quy trình xác minh auth context trước khi bật active scan.

**Gợi ý:** GET trang login, lấy token động, POST credential với cùng cookie jar, kiểm protected `/app/whoami`, thử logged-out indicator và kiểm ZAP user/session config. Không tắt CSRF của ứng dụng chỉ vì scan không đăng nhập được.

### Bài 6 — OpenAPI ghi hai server

API spec ghi `prod.example.test` và `staging.example.test`. Runner có quyền mạng tới cả hai.

**Yêu cầu:** đưa ra biện pháp ngăn active scan vô tình tới production.

**Gợi ý:** duyệt origin allowlist độc lập với spec và ZAP Context, validate server đã chọn, test negative URL production, chặn active job nếu phát hiện origin ngoài quyền, dùng môi trường staging riêng.

### Bài 7 — Tính coverage theo operation

Một API có 25 operations bắt buộc. ZAP tìm 20 operations; trong số đó có 14 operations được active scan và 3 operations có test thay thế được phê duyệt.

**Câu hỏi:** có thể báo coverage 100% vì 14 + 3 = 17 không? Cần phân biệt chỉ số gì?

**Gợi ý:** Không. Cần báo discovery 20/25, active test 14/25 hoặc trên tập yêu cầu active, test thay thế 3 operation có bằng chứng riêng, còn những operation chưa kiểm tra/phát hiện theo tiêu chí đã duyệt. Không cộng các tập chồng lấn và không giấu 5 operation chưa được discover.

### Bài 8 — Cùng URL, hai tenant

Viewer Alpha được phép xem `/api/v1/orders/ord-a-101`; Viewer Beta phải bị chặn khi gọi chính URL. ZAP đã quét URL dưới admin và không báo lỗi.

**Yêu cầu:** giải thích lý do kết quả admin không đủ và đề xuất ma trận test.

**Gợi ý:** URL coverage khác role/tenant coverage. Cần tài khoản Alpha/Beta và dữ liệu giả, test dương/âm cho cùng operation, kiểm tra cả phản hồi lẫn side effect. Không coi admin GET thành bằng chứng BOLA đã được kiểm tra.

## 19. Checklist trước khi bật active scan

- [ ] Có quyền kiểm thử rõ host/port/path/method, môi trường và thời gian.
- [ ] Đã xác nhận root target, seed URLs, build/commit và origin của bản staging.
- [ ] Context riêng cho ứng dụng/môi trường, không trộn staging với production.
- [ ] Include regex neo đủ scheme, hostname, port và ranh giới route.
- [ ] Có negative URL fixtures cho production, external IdP, port khác, subdomain giả và path gần giống.
- [ ] Exclude phân biệt rõ Context, spider và active scanner; không lạm dụng global exclude.
- [ ] Các endpoint destructive/state-changing đã được nhận diện với owner và test thay thế.
- [ ] Không xóa login/logout khỏi Context một cách mù quáng nếu cần authentication flow.
- [ ] ZAP xác minh logged-in state bằng protected resource, không chỉ cookie hoặc status 200.
- [ ] Tách user và cookie/session theo role/tenant, có cả test anonymous và user thường.
- [ ] Có OpenAPI/API import hoặc seed bổ sung cho REST/GraphQL/SPA routes ẩn.
- [ ] Đã kiểm tra server URLs trong API spec không trỏ tới production/host ngoài quyền.
- [ ] Đã đối chiếu route/HTTP method/role dự kiến với discovered và actively tested sets.
- [ ] Scan policy giới hạn concurrency, request budget, timeout và có điều kiện dừng.
- [ ] CI có allowlist origin độc lập, dừng nếu scope regex hoặc target bị sai.
- [ ] Log/report được lưu đã redact, không chứa secret, cookie, bearer token hay dữ liệu người dùng thật.
- [ ] Các endpoint excluded hoặc NOT_RUN vẫn được báo cáo, không “biến mất” khỏi coverage.
- [ ] Đã phân loại alerts thành finding xác nhận, false positive, inconclusive và coverage gap.
- [ ] Kết quả 0 findings chỉ được hiểu trong tập URL/method/role thực sự kiểm tra.
- [ ] Đã cleanup fixture/queue/job và ghi các tác động không mong muốn sau scan.

**Kết luận:** **Root target** giúp DAST bắt đầu khám phá; **Context** xác định nhóm URL và chính sách authentication/session; **include/exclude rules** xác định ranh giới đưa vào hoặc bỏ qua tại từng lớp; còn **scan logs và test evidence** mới cho biết thao tác nào thật sự đã được kiểm chứng. Một regex quá rộng có thể vượt phạm vi cho phép, regex quá hẹp có thể tạo false sense of security. Thiết kế tốt đòi hỏi *scope contract*, matcher có test dương/âm, danh mục route và operation, auth smoke test, scan policy an toàn và quality gate CI/CD đánh giá **coverage độc lập với số lượng findings**. Kết hợp SAST bằng Semgrep/CodeQL để tìm entrypoint và DAST bằng ZAP để quan sát hành vi sẽ tạo kết quả bảo mật có thể kiểm chứng và tái lập.

## Tài liệu tham khảo

- [OWASP ZAP — Contexts](https://www.zaproxy.org/docs/desktop/start/features/contexts/) — ý tưởng Context và ranh giới ứng dụng.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — cấu hình tự động theo Context và jobs; kiểm tra template của phiên bản đang dùng.
- [OWASP ZAP — Authentication](https://www.zaproxy.org/docs/desktop/start/features/authentication/) — xác thực, session và xác minh logged-in state.
- [OWASP ZAP — Active Scan](https://www.zaproxy.org/docs/desktop/start/features/scan/) — hiểu tác động của active scanner và chính sách quét.
- [OWASP ZAP — OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) — import API definitions và kiểm tra URL target.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — lập phạm vi, kiểm tra xác thực và đánh giá coverage.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — phân quyền API và rủi ro theo operation/object.
- [Semgrep Documentation](https://semgrep.dev/docs/) và [CodeQL Documentation](https://codeql.github.com/docs/) — phân tích mã nguồn, entrypoint và điểm yếu cần xác minh động.

